"""Sanitize stroke-based Lucide geometry for embedding and styling."""
import re
import xml.etree.ElementTree as ET
from html import escape

ATTRS = {'path': {'d'}, 'circle': {'cx','cy','r'}, 'ellipse': {'cx','cy','rx','ry'},
         'rect': {'x','y','width','height','rx','ry'}, 'line': {'x1','y1','x2','y2'},
         'polyline': {'points'}, 'polygon': {'points'}}


def sanitize(source):
    if len(source)>32000 or '<!' in source: raise ValueError('Invalid icon document')
    root=ET.fromstring(source)
    if root.tag.rsplit('}',1)[-1]!='svg': raise ValueError('Expected SVG')
    out=[]
    for child in root:
        tag=child.tag.rsplit('}',1)[-1]
        if tag not in ATTRS or len(child): raise ValueError('Unsupported icon geometry')
        parts=[]
        for key,value in child.attrib.items():
            if tag in ('circle','path') and key=='fill' and value=='currentColor':
                parts.append('fill="currentColor"')
                continue
            if key not in ATTRS[tag] or not re.fullmatch(r'[0-9eE.,+\-\sMmLlHhVvCcSsQqTtAaZz]+',value):
                raise ValueError('Unsupported icon attribute')
            parts.append(f'{key}="{escape(value,quote=True)}"')
        out.append(f'<{tag} {" ".join(parts)}/>')
    if not out: raise ValueError('Empty icon')
    return ''.join(out)


def svg_icon(source, color, stroke):
    shapes=sanitize('<svg>'+source+'</svg>')
    color=color if re.fullmatch(r'#[0-9a-fA-F]{6}', color) else '#000000'
    stroke=max(0,min(144,float(stroke)))
    shapes=re.sub(r'<path(?=[^>]* fill="currentColor")', '<path stroke="none"', shapes)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" color="{color}" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{shapes}</svg>'


def geometry_path(source, filled_only=False, stroked_only=False):
    """Convert the allowlisted SVG primitives into one scalable path."""
    root=ET.fromstring('<svg>'+sanitize('<svg>'+source+'</svg>')+'</svg>')
    out=[]
    for el in root:
        if filled_only and el.get("fill") != "currentColor": continue
        if stroked_only and el.tag=="path" and el.get("fill")=="currentColor": continue
        def n(key, default=0): return float(el.get(key,default))
        tag=el.tag
        if tag=='path':
            path=el.get('d','').strip()
            # Every SVG element starts from a fresh origin. A merged PathSvg
            # otherwise interprets an initial relative move from the prior path.
            if path.startswith('m'):
                number=r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
                first=re.match(r'm\s*('+number+r')[\s,]*('+number+r')',path)
                if first:
                    tail=path[first.end():].lstrip(' ,\t\n\r')
                    path='M'+first[1]+' '+first[2]+((' l' if re.match(r'[+\-.0-9]',tail) else ' ')+tail if tail else '')
            out.append(path)
        elif tag in ('circle','ellipse'):
            x,y=n('cx'),n('cy');rx=n('r') if tag=='circle' else n('rx');ry=n('r') if tag=='circle' else n('ry')
            out.append(f'M{x-rx} {y} A{rx} {ry} 0 1 0 {x+rx} {y} A{rx} {ry} 0 1 0 {x-rx} {y} Z')
        elif tag=='line':out.append(f'M{n("x1")} {n("y1")} L{n("x2")} {n("y2")}')
        elif tag in ('polyline','polygon'):
            nums=[float(t) for t in re.split(r'[\s,]+',el.get('points','').strip()) if t]
            coords=list(zip(nums[::2],nums[1::2]))
            if coords:out.append('M'+' L'.join(f'{x} {y}' for x,y in coords)+(' Z' if tag=='polygon' else ''))
        elif tag=='rect':
            x,y,w,h=n('x'),n('y'),n('width'),n('height'); rx=min(w/2,n('rx',n('ry')));ry=min(h/2,n('ry',n('rx')))
            if rx and ry:out.append(f'M{x+rx} {y} H{x+w-rx} Q{x+w} {y} {x+w} {y+ry} V{y+h-ry} Q{x+w} {y+h} {x+w-rx} {y+h} H{x+rx} Q{x} {y+h} {x} {y+h-ry} V{y+ry} Q{x} {y} {x+rx} {y} Z')
            else:out.append(f'M{x} {y} H{x+w} V{y+h} H{x} Z')
    return ' '.join(out)
