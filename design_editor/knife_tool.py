"""Finite vector knife. Coordinates and tolerances are in document pixels."""
from math import hypot

from shapely import constrained_delaunay_triangles, line_merge, union_all
from shapely.errors import GEOSException
from shapely.geometry import LineString, Polygon
from shapely.ops import split


def flatten(commands, tolerance=0.20):
    points = []

    def midpoint(a, b):
        return ((a[0]+b[0])/2, (a[1]+b[1])/2)

    def curve(a, b, c, d, depth=0):
        chord = hypot(d[0]-a[0], d[1]-a[1])
        length = sum(hypot(q[0]-p[0], q[1]-p[1]) for p,q in zip((a,b,c),(b,c,d)))
        if depth >= 12 or length-chord <= tolerance and (chord < tolerance or
                max(abs((d[0]-a[0])*(p[1]-a[1])-(d[1]-a[1])*(p[0]-a[0])) for p in (b,c)) <= tolerance*chord):
            points.append(d)
            return
        e,f,g = midpoint(a,b),midpoint(b,c),midpoint(c,d)
        h,i = midpoint(e,f),midpoint(f,g)
        j = midpoint(h,i)
        curve(a,e,h,j,depth+1)
        curve(j,i,g,d,depth+1)

    for kind,*xy in commands:
        if kind in ('M','L'):
            points.append(tuple(xy))
        elif kind == 'C':
            curve(points[-1],tuple(xy[:2]),tuple(xy[2:4]),tuple(xy[4:]))
    return points


def parts(geometry, kind):
    if geometry.is_empty:
        return []
    if geometry.geom_type == kind:
        return [geometry]
    return [p for g in getattr(geometry,'geoms',()) for p in parts(g,kind)]


def cut(commands, closed, knife, smooth=0, span='None', distance=0, auto_close=True, outline=0):
    points = flatten(commands)
    if len(points)<2 or len(knife)<2:
        return []
    blade = LineString(knife).simplify(smooth,preserve_topology=False) if smooth else LineString(knife)
    if blade.is_empty or blade.length<.01 or not blade.is_simple:
        return []
    width = max(0,distance)/2
    corridor = blade.buffer(width,cap_style='flat') if width and span!='None' else None
    source = Polygon(points) if closed and len(points)>=3 else LineString(points)
    if not source.is_valid or not source.intersects(blade):
        return []
    try:
        def divide(geometry, kind):
            base = parts(split(geometry,blade),kind)
            measure = 'area' if kind=='Polygon' else 'length'
            base = [g for g in base if getattr(g,measure)>1e-5]
            if len(base)<2:
                return []
            if corridor is not None and span=='Gap':
                return parts(geometry.difference(corridor),kind)
            if corridor is not None and span=='Overlap':
                return [g.union(g.buffer(width+1e-8).intersection(corridor).intersection(geometry)) for g in base]
            return base

        kind = 'Polygon' if closed else 'LineString'
        # A closed object only splits when a finite blade actually separates it.
        result = divide(source,kind)
        if not result:
            return []
        output = []

        def emit(geometry, face, paint):
            if not face:
                geometry = line_merge(union_all(parts(geometry,'LineString')))
            for g in parts(geometry,'Polygon' if face else 'LineString'):
                if face and g.interiors:
                    for triangle in constrained_delaunay_triangles(g).geoms:
                        emit(triangle,True,paint)
                    continue
                coordinates = list(g.exterior.coords)[:-1] if face else list(g.coords)
                if len(coordinates)>=(3 if face else 2):
                    output.append(dict(points=coordinates,closed=face,paint=paint))

        if closed:
            for g in result:
                if auto_close:
                    emit(g,True,'fill' if outline else 'keep')
                elif not outline:
                    emit(source.boundary.intersection(g),False,'keep')
        elif not outline:
            for g in result:
                emit(g,False,'keep')
        if outline:
            band = (source.boundary if closed else source).buffer(outline/2,quad_segs=8)
            # Convert the *original* outline only, not the freshly cut edges.
            for p in parts(band,'Polygon'):
                for g in divide(p,'Polygon') or [p]:
                    emit(g,True,'outline')
        return output
    except (GEOSException, ValueError):
        # Coincident cuts and malformed source paths are non-destructive.
        return []
