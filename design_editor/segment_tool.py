"""Virtual Segment Delete: remove outline intervals bounded by contacts."""
from math import hypot

from shapely.geometry import LineString, Point, box
from shapely.ops import linemerge, nearest_points, substring
from shapely.strtree import STRtree
from .segment_curves import CurveOutline

EPS = 1e-6
ENDPOINT_TOLERANCE = 0.30  # Document px; only for ends of open paths.


def contact_points(geometry):
    if geometry.is_empty:
        return
    if geometry.geom_type == 'Point':
        yield geometry
    elif geometry.geom_type == 'LineString':
        yield Point(geometry.coords[0])
        yield Point(geometry.coords[-1])
    else:
        for part in getattr(geometry, 'geoms', []):
            yield from contact_points(part)


def unique(values):
    result = []
    for value in sorted(values):
        if not result or value - result[-1] > EPS:
            result.append(value)
    return result


def arc(line, start, end):
    if end <= line.length + EPS:
        return list(substring(line, start, min(end,line.length)).coords)
    return list(substring(line,start,line.length).coords) + list(substring(line,0,end-line.length).coords)[1:]


def stroke_radius(entry):
    return min(100, max(0, entry.get('stroke',0) or 0)/2)


def tangent_contacts(line, other, exact, clearance):
    """One closest contact per local stroke-touch patch, not per tessellation edge."""
    if not clearance or line.distance(other)>clearance+ENDPOINT_TOLERANCE:
        return []
    band = line.intersection(other.buffer(clearance+ENDPOINT_TOLERANCE))
    if band.geom_type=='MultiLineString':
        band=linemerge(band)
    contacts=[]
    for part in getattr(band,'geoms',(band,)):
        if part.is_empty or any(part.distance(p)<EPS for p in exact):
            continue
        p,_=nearest_points(part,other)
        gap=p.distance(other)
        if gap>clearance+ENDPOINT_TOLERANCE or gap<EPS:
            continue
        if part.geom_type=='LineString' and part.length>ENDPOINT_TOLERANCE:
            ends=[Point(part.coords[i]).distance(other) for i in (0,-1)]
            middle=part.interpolate(.5,normalized=True).distance(other)
            # A constant-distance run is parallel, not an isolated touch.
            if max(*ends,middle)-gap<1e-5:
                continue
        contacts.append(p)
    return contacts


class EdgeIndex:
    """Map every contact to all visits on an outline, including self-crossings."""
    def __init__(self, line):
        coords = list(line.coords)
        self.edges = []
        self.starts = []
        distance = 0
        for a,b in zip(coords,coords[1:]):
            length = hypot(b[0]-a[0],b[1]-a[1])
            if not length:
                continue
            self.edges.append(LineString([a,b]))
            self.starts.append(distance)
            distance += length
        self.tree = STRtree(self.edges)

    def positions(self, point):
        for i in self.tree.query(point.buffer(EPS)):
            edge = self.edges[i]
            if edge.distance(point) <= EPS:
                yield self.starts[i]+edge.project(point)

    def crossings(self, closed):
        count = len(self.edges)
        for i,edge in enumerate(self.edges):
            for j in self.tree.query(edge,predicate='intersects'):
                if j <= i+1 or (closed and i==0 and j==count-1):
                    continue
                other = self.edges[j]
                for p in contact_points(edge.intersection(other)):
                    yield self.starts[i]+edge.project(p)
                    yield self.starts[j]+other.project(p)


class SegmentScene:
    def __init__(self, objects, between_nodes=False):
        lines, entries, outlines = [], [], []
        for entry in objects:
            outline = CurveOutline(entry['commands'],entry['closed'])
            points = outline.points
            if len(points)<2:
                continue
            if entry['closed'] and points[0]!=points[-1]:
                points.append(points[0])
            line = LineString(points)
            if line.length>EPS:
                lines.append(line)
                entries.append(entry)
                outlines.append(outline)
        self.sources = {}
        self.intervals = []
        self.radii = {}
        tree = STRtree(lines)
        radii = [stroke_radius(entry) for entry in entries]
        max_radius = max(radii, default=0)
        for i,(entry,line) in enumerate(zip(entries,lines)):
            if not entry['editable']:
                continue
            closed = entry['closed']
            edges = EdgeIndex(line) if not line.is_simple else None
            distances = list(edges.crossings(closed)) if edges else []
            for j in tree.query(line,predicate='dwithin',distance=max_radius+radii[i]+ENDPOINT_TOLERANCE):
                if i==j:
                    continue
                other = lines[j]
                exact=list(contact_points(line.intersection(other)))
                touches=tangent_contacts(line,other,exact,radii[i]+radii[j])
                for p in exact+touches:
                    distances.extend(edges.positions(p) if edges else [line.project(p)])
                # After a cubic trim, re-tessellating the neighboring curve may
                # leave the committed contact a fraction of a pixel off its
                # sampled line. Recover it only at open endpoints, not between
                # disjoint closed outlines or along near-parallel edges.
                if not entries[j]['closed']:
                    for xy in (other.coords[0],other.coords[-1]):
                        p=Point(xy)
                        if EPS<p.distance(line)<=ENDPOINT_TOLERANCE:
                            distances.append(line.project(p))
                if not closed:
                    for d,xy in ((0,line.coords[0]),(line.length,line.coords[-1])):
                        p=Point(xy)
                        if EPS<p.distance(other)<=ENDPOINT_TOLERANCE:
                            distances.append(d)
            if between_nodes:
                distances.extend([0,*outlines[i].ends])
            if closed:
                distances = [0 if line.length-d<EPS else d for d in distances]
            contacts = unique(distances)
            if closed:
                if len(contacts)<2:
                    continue
                limits = contacts+[contacts[0]+line.length]
            else:
                limits = unique([0,*contacts,line.length])
                if not between_nodes and len(limits)<3 and len(contacts)<2:
                    continue
            key = entry['index']
            self.radii[key] = radii[i]
            self.sources[key] = line, limits, closed, outlines[i]
            for k,(a,b) in enumerate(zip(limits,limits[1:])):
                self.intervals.append((key,k,LineString(arc(line,a,b))))
        self.tree = STRtree([interval[2] for interval in self.intervals])

    def query(self, point=None, region=None, trace=None, tolerance=6, apply=False, targets=None):
        if targets is not None:
            indices = [i for i in targets if type(i) is int and 0<=i<len(self.intervals)]
            shape = None
        elif region:
            x,y,r,b = region
            shape = LineString([(x,y),(r,b)]) if x==r or y==b else box(*region)
        elif trace and len(trace)>1:
            shape = LineString(trace)
        elif point:
            p = Point(point)
            candidates = self.tree.query(p.buffer(tolerance))
            hits = [(geom.distance(p),-key,int(i)) for i in candidates
                    for key,_,geom in [self.intervals[i]] if geom.distance(p)<=tolerance]
            indices = [min(hits)[2]] if hits else []
            shape = None
        else:
            return {'paths':[], 'edits':[], 'targets':[]}
        if shape is not None:
            # Match the visible stroke, not just its mathematical centerline.
            radius = max(self.radii.values(), default=0)
            candidates = self.tree.query(shape,predicate='dwithin',distance=radius) if radius else self.tree.query(shape,predicate='intersects')
            indices = [i for i in candidates if shape.distance(self.intervals[i][2])<=self.radii[self.intervals[i][0]]+EPS]
        removed, paths = {}, []
        for i in indices:
            key,k,geom = self.intervals[i]
            removed.setdefault(key,set()).add(k)
            paths.append(list(geom.coords))
        edits = []
        if apply:
            for key, drops in removed.items():
                line,limits,closed,outline = self.sources[key]
                count = len(limits)-1
                if len(drops)==count:
                    edits.append(dict(index=key,pieces=[]))
                    continue
                order = list(range(count))
                if closed:
                    # Start on a removed interval so retained arcs join across the original seam.
                    first = min(drops)
                    order = order[first:]+order[:first]
                pieces, curves, current, intervals = [], [], [], []

                def finish():
                    if current:
                        pieces.append(current.copy())
                        curves.append(outline.path(intervals,current[0],current[-1]))
                        current.clear();intervals.clear()

                for k in order:
                    if k in drops:
                        finish()
                    else:
                        interval = (limits[k],limits[k+1])
                        coords = arc(line,*interval)
                        current.extend(coords[1:] if current else coords)
                        if intervals and abs(intervals[-1][1]-interval[0])<EPS:
                            intervals[-1]=(intervals[-1][0],interval[1])
                        else:
                            intervals.append(interval)
                finish()
                edits.append(dict(index=key,pieces=pieces,curves=curves))
        return {'paths':paths, 'edits':edits, 'targets':[int(i) for i in indices]}
