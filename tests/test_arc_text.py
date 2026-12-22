"""Step 27 (B1): curved text bends along a true circular arc.

Owner spec — the parabola y = 4·bend·t(1−t) is replaced by the circle
through (0,0)-(span,0) with sagitta h = textCurve:

    R = (span²/4 + h²) / (2|h|)      (R -> ∞ straight limit, eps-guarded)

- canvas glyphs (`curved_text.build`) sample the circle and rotate by the
  circle tangent; the canvas guide (Panel PathSvg), the static export path
  (`curved_text_svg`) and the runtime re-fit (`CURVE_SCRIPT`) all emit
  `A R R 0 0 sweep` with sweep flipping with the sign of h.
- drag feel unchanged: textCurve still means apex height (dy -> h mapping
  pinned here); letter-spacing drag untouched.
- unbent text output byte-identical (render gate untouched; the render
  golden regen changes only pages carrying the bent node).
"""
import math
import re
from pathlib import Path

from design_editor import render_helpers as rh
from design_editor import render_assets

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- arc math
def test_arc_radius_spot_values():
    assert rh.arc_radius(100, 10) == 130.0          # (2500+100)/20
    assert rh.arc_radius(100, -10) == 130.0         # sign never in R
    assert rh.arc_radius(2, 1) == 1.0               # semicircle: R = span/2
    assert rh.arc_radius(100, 0) is None            # flat limit
    assert rh.arc_radius(100, 1e-12) is None        # epsilon guard, no NaN
    assert rh.arc_radius(0, 10) is None
    s, h = 60.0, 4.5
    assert abs(rh.arc_radius(s, h) - (s * s / 4 + h * h) / (2 * h)) < 1e-12


def test_arc_points_satisfy_circle_equation():
    for span, h in ((100.0, 10.0), (100.0, -10.0), (60.0, 40.0), (240.0, 4.5)):
        R = rh.arc_radius(span, h)
        sign = 1.0 if h > 0 else -1.0
        cx, cy = span / 2.0, sign * (abs(h) - R)    # centre (y-down)
        pts = rh.arc_points(span, h, 256)
        for x, y in pts:
            assert abs(math.hypot(x - cx, y - cy) - R) < 1e-8 * max(1.0, R), \
                (span, h, x, y)


def test_arc_endpoints_apex_and_negative_mirror():
    for span, h in ((100.0, 10.0), (60.0, 40.0), (240.0, 4.5),
                    (60.0, -40.0)):     # 40 > span/2: major arc overhang
        pts = rh.arc_points(span, h, 128)
        assert abs(pts[0][0]) < 1e-9 and abs(pts[0][1]) < 1e-9
        assert abs(pts[-1][0] - span) < 1e-9 and abs(pts[-1][1]) < 1e-9
        apex = pts[64]
        assert abs(apex[0] - span / 2) < 1e-9
        assert abs(apex[1] - h) < 1e-9, f'apex {apex[1]} != {h}'
        # negative h mirrors pointwise (angular walk mirrors exactly)
        neg = rh.arc_points(span, -h, 128)
        for (x1, y1), (x2, y2) in zip(pts, neg):
            assert abs(x1 - x2) < 1e-9 and abs(y1 + y2) < 1e-9


def test_flat_limit_is_straight_everywhere():
    assert rh.arc_points(100, 0, 8) == [(100 * j / 8, 0.0) for j in range(9)]
    assert rh.arc_points(100, 1e-12, 4) == [(0.0, 0.0), (25.0, 0.0),
                                            (50.0, 0.0), (75.0, 0.0),
                                            (100.0, 0.0)]
    for t in (0.0, 0.3, 0.5, 1.0):
        assert rh.arc_tangent_deg(100, 0, t) == 0.0
        assert rh.arc_tangent_deg(100, 1e-12, t) == 0.0
    d = rh.arc_svg_d(0.0, 50.0, 100.0, 0.0)
    assert 'L' in d and 'A' not in d
    # degenerate-span guard too
    assert 'A' not in rh.arc_svg_d(0.0, 50.0, 0.0, 10.0)


def test_tangent_matches_finite_difference():
    for h in (10.0, -10.0, 4.5, 80.0):   # 80 > span/2: major arc too
        pts = rh.arc_points(100.0, h, 4096)
        for frac in (0.1, 0.25, 0.5, 0.75, 0.9):
            i = int(round(frac * 4096))
            t = i / 4096.0          # exact sample fraction (rounding)
            # symmetric secant of a circle is parallel to the tangent at
            # its midpoint — exact for angle-uniform samples (atan2 keeps
            # the quadrant where the major arc overhangs)
            dy = pts[i + 1][1] - pts[i - 1][1]
            dx = pts[i + 1][0] - pts[i - 1][0]
            expected = math.degrees(math.atan2(dy, dx))
            got = rh.arc_tangent_deg(100.0, h, t)
            assert abs(got - expected) < 1e-6, (h, t, got, expected)
    # left end of a downward bulge points down (+y), mirrors for h<0
    assert rh.arc_tangent_deg(100, 10, 0.0) > 0
    assert rh.arc_tangent_deg(100, -10, 0.0) < 0
    assert abs(rh.arc_tangent_deg(100, 10, 0.5)) < 1e-9


def test_small_h_converges_to_old_parabola():
    """Drag feel continuity: as h -> 0 the circle approaches 4h·t(1−t)."""
    span, h = 100.0, 0.01
    for t in (0.1, 0.25, 0.5, 0.75, 0.9):
        circ = rh.arc_points(span, h, 1000)[int(t * 1000)][1]
        para = 4 * h * t * (1 - t)
        assert abs(circ - para) < 1e-6, (t, circ, para)


# ---------------------------------------------------------------- parity
def _svg_arc_geometry(d):
    """Reconstruct (x0, y, x1, R, centre, large, sweep) from `M … A …`."""
    m = re.fullmatch(r'M([\d.]+) ([\d.]+) A([\d.]+) ([\d.]+) 0 (\d) (\d) '
                     r'([\d.]+) ([\d.]+)', d)
    assert m, f'not an arc path: {d}'
    (x0, y0, rx, ry, large, sweep, x1, y1) = (float(m.group(i))
                                              for i in range(1, 9))
    assert rx == ry
    # equal-y endpoints: centre candidates (mid, y0 ± sqrt(R^2-(dx/2)^2));
    # W3C picks the sign: -1 when fA == fS, +1 otherwise (y1' = 0, so
    # c' = sign·(0, off) for our left→right paths).
    dxh = (x1 - x0) / 2.0
    off = math.sqrt(max(0.0, rx * rx - dxh * dxh))
    sign = -1.0 if int(large) == int(sweep) else 1.0
    cx = (x0 + x1) / 2.0
    cy = y0 + (sign * off if dxh > 0 else -sign * off)
    return x0, y0, x1, rx, (cx, cy), int(large), int(sweep)


def test_svg_arc_matches_canvas_samples():
    """Export path (curved_text_svg) reconstructs the canvas arc exactly:
    same centre, radius, endpoints, apex and tangent-bearing walk — for
    minor and major arcs, both bulge signs."""
    for span, h in ((720.0, 40.0), (720.0, -40.0), (720.0, 4.5),
                    (72.0, 40.0), (72.0, -40.0), (100.0, 100.0)):
        obj = {'sw': span / 1440.0, 'sh': 0.1, 'caption': 'arc parity',
               'textCurve': h, 'fontSize': 16}
        out = rh.curved_text_svg(obj, 1440, 810, 'pv')
        d = re.search(r'<path id="pv-0" d="([^"]+)"', out).group(1)
        x0, y0, x1, R, (cx, cy), large, sweep = _svg_arc_geometry(d)
        assert abs(x1 - x0 - span) < 1e-6
        assert abs(R - rh.arc_radius(span, h)) < 1e-6
        assert sweep == (0 if h > 0 else 1)
        assert large == (1 if abs(h) > span / 2 else 0)
        # centre from the SVG flags must equal the canvas frame centre
        fr = rh._arc_frame(span, h)
        fcx, fcy, fR, phi0, total, dirn = fr
        assert abs(cx - (x0 + fcx)) < 1e-6 and abs(cy - (y0 + fcy)) < 1e-6
        assert abs(R - fR) < 1e-6
        # walk the SVG circle with the same through-apex rule and compare
        # point-by-point against the canvas samples
        sphi0 = math.atan2(y0 - cy, x0 - cx)
        sphi1 = math.atan2(y0 - cy, x1 - cx)
        sphia = math.atan2(y0 + h - cy, (x0 + x1) / 2 - cx)
        tau = 2 * math.pi
        ccw = (sphi1 - sphi0) % tau
        da = (sphia - sphi0) % tau
        if da <= ccw:
            stotal, sdirn = ccw, 1.0
        else:
            stotal, sdirn = tau - ccw, -1.0
        canvas = rh.arc_points(span, h, 128)
        for j in (0, 32, 64, 96, 128):
            phi = sphi0 + sdirn * stotal * (j / 128.0)
            sx = cx + R * math.cos(phi)
            sy = cy + R * math.sin(phi)
            assert abs(sx - (x0 + canvas[j][0])) < 1e-6, (span, h, j, 'x')
            assert abs(sy - (y0 + canvas[j][1])) < 1e-6, (span, h, j, 'y')
        # tangent: canvas angle at t equals the SVG-walk tangent
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            phi = sphi0 + sdirn * stotal * t
            vx, vy = -sdirn * math.sin(phi), sdirn * math.cos(phi)
            assert abs(rh.arc_tangent_deg(span, h, t)
                       - math.degrees(math.atan2(vy, vx))) < 1e-9


def test_runtime_script_and_guide_use_same_formula():
    """CURVE_SCRIPT (export runtime) and the Panel guide emit the arc with
    the identical R/sweep/epsilon formulas."""
    js = render_assets.CURVE_SCRIPT
    assert '((span*span)/4+bend*bend)/(2*Math.abs(bend))' in js
    assert 'A${R} ${R} 0 ${large} ${sweep}' in js
    assert 'bend>0?0:1' in js
    assert 'large=Math.abs(bend)>span/2?1:0' in js
    assert '1e-9' in js
    panel = (ROOT / 'design_editor' / 'Panel.qml').read_text(encoding='utf-8')
    assert '" A"+obj.curveRadius+" "+obj.curveRadius+" 0 "+obj.curveLarge+" "+obj.curveSweep' in panel
    assert 'curveRadius:Math.abs(bend)<1e-9?0:(curveSpan*curveSpan/4+bend*bend)/(2*Math.abs(bend))' in panel
    assert 'curveSweep:bend>0?0:1' in panel
    assert 'curveLarge:Math.abs(bend)>curveSpan/2?1:0' in panel
    assert 'A${R} ${R} 0 ${large} ${sweep}' in js
    assert 'large=Math.abs(bend)>span/2?1:0' in js
    # old parabola emitters are gone
    assert '4*bend*(1-2*t)' not in (ROOT / 'design_editor' / 'curved_text.py').read_text(encoding='utf-8')
    assert '2*obj.bend' not in panel


def test_drag_mapping_dy_to_h_unchanged():
    """textCurve keeps meaning apex height: dy/unit -> bend, dead-zone and
    clamp untouched; the letter-spacing half of the drag untouched."""
    panel = (ROOT / 'design_editor' / 'Panel.qml').read_text(encoding='utf-8')
    drag = 'panel.adjustTextCurve(shapeIndex,shapeBox.textCurve+(p.y-shapeTextStart.y)/item.unit'
    assert drag in panel
    dead = 'Math.abs(bend)<.5?0:bend'
    assert dead in panel
    clamp = 'Drawing.clamp(value,-400,400)'
    assert clamp in panel
    # horizontal (letter-spacing) term still present and separate
    assert 'adjustTextCurve(index,startBend+(p.y-start.y)/obj.unit,startTracking+(p.x-start.x)/(12*obj.unit))' in panel


def test_canvas_glyphs_shift_with_arc_apex(qapp):
    """Behavioral canvas check: a centre-aligned single glyph sits on the
    apex — bending down moves it down by ~h, bending up mirrors it."""
    from design_editor.curved_text import CurvedTextLayout

    def box_for(bend):
        payload = {'text': 'I', 'width': 200, 'bend': bend, 'tracking': 0,
                   'x': 0, 'baseline': 40, 'fontSize': 32,
                   'family': 'sans-serif', 'weight': 400, 'italic': False,
                   'leading': 37, 'align': 'Center', 'stroke': 0,
                   'wrap': False}
        import json
        out = json.loads(CurvedTextLayout._geometry(json.dumps(payload)))
        x, y, w, h = out['box']
        return x + w / 2, y + h / 2

    _, c0 = box_for(0.0)
    _, cd = box_for(20.0)
    _, cu = box_for(-20.0)
    assert 0 < (cd - c0) <= 20.0 + 1e-6, 'glyph must drop onto the apex'
    assert abs((cd - c0) + (cu - c0)) < 1e-6, 'up/down bends must mirror'
