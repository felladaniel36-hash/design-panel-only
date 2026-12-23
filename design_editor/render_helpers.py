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


def clip_path_style(obj):
    """The node's crop/clip value — ``inset(...)`` / ``polygon(evenodd, ...)``
    — or ``''`` when the node carries no crop.

    Step 39 (D4): the single source shared by the HTML page renderer
    (render_node.emit_node) and the stack IR (design_ir.build_ir) so the two
    can never diverge. In → ``inset(T% R% B% L%)`` from the clip fractions
    (the same source the canvas paint clipper uses), Out → the evenodd ring
    with the four inner coords, legacy ``crop``% → ``inset(crop%)``.
    Polygon-kind nodes keep render's precedence (their geometry clip wins;
    crop never applies), mirroring render_node's if/elif chain exactly.
    """
    if str(obj.get('kind', '')).lower() == 'polygon':
        return ''

    def number(key, default=0):
        return float(obj.get(key, default))

    if any(number(k) for k in ('clipT', 'clipR', 'clipB', 'clipL')):
        if obj.get('cropMode') == 'Out':
            cl, ct, cr, cb = (f'{100*number(k):.5f}%' for k in
                             ('clipL', 'clipT', 'clipR', 'clipB'))
            return (f'polygon(evenodd, 0 0, 100% 0, 100% 100%, 0 100%, '
                    f'{cl} {ct}, {cr} {ct}, {cr} {cb}, {cl} {cb})')
        return ('inset(' +
                ' '.join(f'{100*number(k):.5f}%' for k in
                         ('clipT', 'clipR', 'clipB', 'clipL')) + ')')
    if number('crop'):
        return f'inset({number("crop")}%)'
    return ''


# B1 (Step 27): circular-arc text bending. The circle through (0,0)-
# (span,0) with sagitta h has radius R = (span^2/4 + h^2) / (2|h|); the
# bulge direction (and the SVG sweep flag) carries the sign of h. |h|
# below the epsilon is the R->infinity straight-line limit. For |h| >
# span/2 the arc exceeds a semicircle (it overhangs the chord ends), so
# samples are walked by ANGLE around the centre — uniform in arc length,
# valid for both the minor and the major arc — and the SVG large-arc
# flag flips with |h| > span/2.
ARC_EPS = 1e-9


def arc_radius(span, h):
    """Circle radius through the chord ends with sagitta ``h``.

    Positive radius, or ``None`` in the flat limit (h ~ 0 / degenerate
    span). Sign of h selects the bulge side, never the radius.
    """
    if span <= 0 or abs(h) < ARC_EPS:
        return None
    return (span * span / 4.0 + h * h) / (2.0 * abs(h))


def _arc_frame(span, h):
    """(cx, cy, R, phi0, total, dirn): centre, radius, start angle (y-down
    atan2), total sweep and direction (+1 ccw / -1 cw) of the arc that
    passes through the apex. None in the flat limit."""
    R = arc_radius(span, h)
    if R is None:
        return None
    sign = 1.0 if h > 0 else -1.0
    cx = span / 2.0
    cy = h - sign * R                       # centre: minor side for
                                            # |h| <= span/2, apex side
                                            # (major arc) beyond it
    phi0 = math.atan2(0.0 - cy, 0.0 - cx)
    phi1 = math.atan2(0.0 - cy, span - cx)
    phia = math.atan2(h - cy, 0.0)          # apex sits at +-pi/2
    tau = 2.0 * math.pi
    ccw = (phi1 - phi0) % tau
    da = (phia - phi0) % tau
    if da <= ccw:
        return cx, cy, R, phi0, ccw, 1.0
    return cx, cy, R, phi0, tau - ccw, -1.0


def arc_points(span, h, n=128):
    """``n+1`` samples walking the circle by angle (uniform arc length).

    Endpoints and apex are exact; the flat limit is y = 0; |h| > span/2
    (major arc, x-overhang) is covered because the walk is angular.
    """
    if span <= 0:
        return [(0.0, 0.0)]
    fr = _arc_frame(span, h)
    if fr is None:
        return [(span * j / n, 0.0) for j in range(n + 1)]
    cx, cy, R, phi0, total, dirn = fr
    return [(cx + R * math.cos(phi0 + dirn * total * (j / n)),
             cy + R * math.sin(phi0 + dirn * total * (j / n)))
            for j in range(n + 1)]


def arc_tangent_deg(span, h, t):
    """Tangent angle (degrees, screen y-down) at arc fraction ``t``."""
    fr = _arc_frame(span, h)
    if fr is None:
        return 0.0
    cx, cy, R, phi0, total, dirn = fr
    phi = phi0 + dirn * total * t
    # d/dphi (cos, sin) = (-sin, cos), oriented by the walk direction
    vx, vy = -dirn * math.sin(phi), dirn * math.cos(phi)
    return math.degrees(math.atan2(vy, vx))


def arc_svg_d(x0, y, span, h):
    """SVG path through (x0,y)-(x0+span,y) bulging by h (y-down coords).

    `A R R 0 large sweep`: sweep flips with the sign of h (h > 0 bulges
    toward +y -> sweep 0); large-arc is 1 iff |h| > span/2 (the arc
    exceeds a semicircle). Flat limit emits a straight `L`.
    """
    x1 = x0 + span
    R = arc_radius(span, h)
    if R is None:
        return f'M{x0:.3f} {y:.3f} L{x1:.3f} {y:.3f}'
    sweep = 0 if h > 0 else 1
    large = 1 if abs(h) > span / 2 else 0
    return (f'M{x0:.3f} {y:.3f} A{R:.3f} {R:.3f} 0 {large} {sweep} '
            f'{x1:.3f} {y:.3f}')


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
        path_defs.append(f'<path id="{key}" d="{arc_svg_d(x0, y, x1 - x0, bend)}"/>')
        content.append(f'<text text-anchor="middle" xml:space="preserve"><textPath href="#{key}" startOffset="50%">{html.escape(line)}</textPath></text>')
    label=html.escape(obj.get('caption',''),quote=True)
    return (f'<svg class="curved-live-text" data-curve="{x0},{x1},{baseline},{line_height},{bend},{alignment}" viewBox="0 0 {box_w:.3f} {box_h:.3f}" role="img" aria-label="{label}" '
            f'style="width:100%;height:100%;overflow:visible;fill:{tint};stroke:{outline};stroke-width:{stroke};paint-order:stroke fill;'
            f'letter-spacing:{float(obj.get("textTracking",0))}px;font-family:{family};font-size:{font}px;font-weight:{float(obj.get("weight",400))};font-style:{"italic" if obj.get("italic") else "normal"}">'
            + '<defs>'+''.join(path_defs)+'</defs>'+''.join(content)+'</svg>')
