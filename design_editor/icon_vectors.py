"""Convert sanitized SVG glyphs to independently editable Bézier contours."""
from functools import lru_cache
from math import ceil
import xml.etree.ElementTree as ET

from svgpathtools import Arc, CubicBezier, QuadraticBezier, parse_path
from .asset_format import geometry_path, sanitize


def point(z):
    return {'x':z.real/24, 'y':z.imag/24}


def node(z):
    return dict(point(z), type='corner', incoming=None, outgoing=None)


@lru_cache(maxsize=256)
def contours(source):
    root=ET.fromstring('<svg>'+sanitize('<svg>'+source+'</svg>')+'</svg>')
    result=[]
    for element in root:
        filled=element.attrib.pop('fill',None)=='currentColor'
        data=geometry_path(ET.tostring(element,encoding='unicode'))
        if not data:
            continue
        for subpath in parse_path(data).continuous_subpaths():
            if not subpath:
                continue
            closed=subpath.isclosed()
            nodes=[node(subpath.start)]
            segments=[]
            for s in subpath:
                if isinstance(s,Arc):
                    segments.extend(s.as_cubic_curves(max(1,ceil(abs(s.delta)/45))))
                elif isinstance(s,QuadraticBezier):
                    segments.append(CubicBezier(s.start,s.start+(s.control-s.start)*2/3,s.end+(s.control-s.end)*2/3,s.end))
                else:
                    segments.append(s)
            for i,s in enumerate(segments):
                last=nodes[-1]
                target=nodes[0] if closed and i==len(segments)-1 else node(s.end)
                if isinstance(s,CubicBezier):
                    last['outgoing']=point(s.control1)
                    target['incoming']=point(s.control2)
                if target is not nodes[0]:
                    nodes.append(target)
            if len(nodes)>=2:
                result.append(dict(filled=filled,vector=dict(nodes=nodes,closed=closed)))
    return result
