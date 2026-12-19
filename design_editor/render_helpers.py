"""Pure helpers the page renderer calls for one node: SVG icons, curved text,
Lucide template symbols, and element-id attributes. No Qt, no page-level state."""
import html
import math
import re

from .asset_format import svg_icon
from .google_assets import template_symbols


def _template_svg(name, color='#334155', stroke=2):
    source=template_symbols().get(name,'')
    return svg_icon(source,color,stroke) if source else ''


def _content_id_attr(uid, id_map, attrs, seen_ids=None):
    """Content-identity and DOM-id attributes for one element.

    ``data-section-hash`` always carries the full content hash, so identical
    elements share it. The DOM ``id`` is the ``sec-…`` id, suffixed ``-2``,
    ``-3`` … when identical content repeats on the same page, so DOM ids stay
    unique. It is omitted when the element already has an id (main-content,
    toc and offcanvas ids).
    """
    record = id_map.get(uid) if uid else None
    if not record:
        return ''
    parts = []
    hash_ = record.get('hash') or ''
    if hash_:
        parts.append(f' data-section-hash="{html.escape(hash_, quote=True)}"')
    cid = record.get('id') or ''
    if cid and ' id="' not in attrs:
        if seen_ids is None:
            dom_id = cid
        else:
            count = seen_ids.get(cid, 0) + 1
            seen_ids[cid] = count
            dom_id = cid if count == 1 else f'{cid}-{count}'
        parts.append(f' id="{html.escape(dom_id, quote=True)}"')
    return ''.join(parts)


def visual_transform(obj, width, height):
    fx,fy=(-1 if obj.get(k) else 1 for k in ('flipX','flipY'))
    kx,ky=(float(obj.get(k,0)) for k in ('skew','skewY'))
    bw,bh=float(obj.get('sw',0))*width,float(obj.get('sh',0))*height
    # Match Qt: rotation around the center, skew from the local origin,
    # then reflection about the object's center.
    tx=50*fx*math.tan(math.radians(kx))*bh/bw if bw else 0
    ty=50*fy*math.tan(math.radians(ky))*bw/bh if bh else 0
    return f'translate({tx:.8f}%,{ty:.8f}%) scale({fx},{fy}) skew({kx}deg,{ky}deg) rotate({float(obj.get("angle",0))}deg)'


def curved_text_svg(obj, width, height, path_id):
    box_w=max(1,float(obj.get('sw',0))*width)
    box_h=max(1,float(obj.get('sh',0))*height)
    pad=max(0,float(obj.get('padding',0)))
    inset=max(0,float(obj.get('iconInset',0)))
    x0=pad if obj.get('iconSide')!='start' else inset
    x1=max(x0+1,box_w-(inset if obj.get('iconSide')=='end' else pad))
    font=max(1,float(obj.get('fontSize',16)))
    line_height=font*float(obj.get('leading',100))/100*1.15
    lines=obj.get('caption','').split('\n')
    baseline=pad+font*.92
    if obj.get('templateNode'):
        baseline=max(baseline,(box_h-line_height*len(lines))/2+font*.92)
    bend=float(obj.get('textCurve',0))
    family=re.sub(r'[^a-zA-Z0-9 ,_-]', '',obj.get('family','sans-serif')) or 'sans-serif'
    alignment={'Center':0.5,'Right':1}.get(obj.get('alignment'),0)
    tint=obj.get('tint','#000000');outline=obj.get('outline','#000000')
    tint=tint if re.fullmatch(r'#[0-9a-fA-F]{6}',tint) else '#000000'
    outline=outline if re.fullmatch(r'#[0-9a-fA-F]{6}',outline) else '#000000'
    stroke=max(0,float(obj.get('textStroke',0)))
    path_defs=[];content=[]
    for i,line in enumerate(lines):
        y=baseline+line_height*i
        key=f'{path_id}-{i}'
        path_defs.append(f'<path id="{key}" d="M{x0:.3f} {y:.3f} Q{(x0+x1)/2:.3f} {y+2*bend:.3f} {x1:.3f} {y:.3f}"/>')
        content.append(f'<text text-anchor="middle" xml:space="preserve"><textPath href="#{key}" startOffset="50%">{html.escape(line)}</textPath></text>')
    label=html.escape(obj.get('caption',''),quote=True)
    return (f'<svg class="curved-live-text" data-curve="{x0},{x1},{baseline},{line_height},{bend},{alignment}" viewBox="0 0 {box_w:.3f} {box_h:.3f}" role="img" aria-label="{label}" '
            f'style="width:100%;height:100%;overflow:visible;fill:{tint};stroke:{outline};stroke-width:{stroke};paint-order:stroke fill;'
            f'letter-spacing:{float(obj.get("textTracking",0))}px;font-family:{family};font-size:{font}px;font-weight:{float(obj.get("weight",400))};font-style:{"italic" if obj.get("italic") else "normal"}">'
            + '<defs>'+''.join(path_defs)+'</defs>'+''.join(content)+'</svg>')
