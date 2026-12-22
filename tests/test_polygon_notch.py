"""R7 (Step 20): dual-path polygon parity — canvas JS == exporter Python.

The notch geometry must exist in both renderers with identical output:
`design_editor/vector.js` (canvas) and `design_editor/vector_geometry.
polygon_points` (export). All-zero notches must be byte-identical to the
pre-notch vertices (zero golden/fixture churn).
"""
import json
import math
import re
import subprocess
from pathlib import Path

import pytest

from design_editor import export_design
from design_editor.design_ir import item_geometry
from design_editor.vector_geometry import polygon_points, read_notches
from helpers import FULL_NODE

REPO = Path(__file__).resolve().parent.parent

JS_POINTS = '''
const { loadQmlLib } = require('./tests/js/qmlib');
const V = loadQmlLib('vector.js');
const o = JSON.parse(process.argv[1]);
const v = V.convert({ kind: 'Polygon', sides: o.sides, notches: o.notches }, 100, 100);
console.log(JSON.stringify(v.nodes.map(n => [n.x * 100, n.y * 100])));
'''


def js_points(sides, notches=''):
    """Canvas-side percent points for (sides, notches), via node."""
    payload = json.dumps({'sides': sides, 'notches': notches})
    proc = subprocess.run(['node', '-e', JS_POINTS, payload], cwd=REPO,
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


PARITY_COMBOS = [
    (3, ''),
    (5, ''),
    (6, ''),
    (5, '[0,0,0,0,0]'),
    (6, '[0.3,0,0,0,0,0]'),
    (8, '[0.1,0.2,0,0.45,0,0,0,0]'),
    (7, '[0.25,0.1]'),
    (24, '[' + ','.join(['0.45'] * 24) + ']'),
    # Fix 0 (Step 25): values above the old 0.45 read-clamp stay intact
    (6, '[0.7,0,0,0,0,0]'),
    (6, '[0.95,0.5,0,0,0,0]'),
]


@pytest.mark.parametrize('sides,notches', PARITY_COMBOS)
def test_js_points_match_python_points(sides, notches):
    js = js_points(sides, notches)
    py = polygon_points(sides, notches)
    assert len(js) == len(py)
    for (jx, jy), (px, py_) in zip(js, py):
        assert jx == pytest.approx(px, abs=1e-9)
        assert jy == pytest.approx(py_, abs=1e-9)


def test_all_zero_is_byte_identical_to_the_pre_notch_expression():
    for sides in (3, 5, 6, 24):
        zeros = '[' + ','.join(['0'] * sides) + ']'
        assert polygon_points(sides, '') == polygon_points(sides, zeros)
        # the exact pre-notch expression, bit for bit
        expected = [(50 + 50 * math.sin(i * math.tau / sides),
                     50 - 50 * math.cos(i * math.tau / sides))
                    for i in range(sides)]
        assert polygon_points(sides, '') == expected


def test_side_change_preserves_notch_values_positionally():
    notches = '[0.3,0.2,0,0]'
    six = polygon_points(6, notches)
    eight = polygon_points(8, notches)
    # two positive notches insert two vertices regardless of the side count
    assert len(six) == 6 + 2
    assert len(eight) == 8 + 2
    # edge 0 keeps t = 0.3 in the 8-gon (new edges 4..7 have no notch value)
    pts8 = [(50 + 50 * math.sin(i * math.tau / 8),
             50 - 50 * math.cos(i * math.tau / 8)) for i in range(8)]
    mx = (pts8[0][0] + pts8[1][0]) / 2
    my = (pts8[0][1] + pts8[1][1]) / 2
    expect = (mx + (50 - mx) * 0.3, my + (50 - my) * 0.3)
    assert eight[1] == pytest.approx(expect)


def test_read_notches_clamps_and_tolerates_bad_input():
    # Step-25 owner override: the [0, 0.99] ceiling supersedes Step 20's
    # conservative 0.45 clamp (no-hard-stop spec; stored == rendered).
    assert read_notches('') == []
    assert read_notches(None) == []
    assert read_notches('garbage') == []
    assert read_notches('{"a":1}') == []
    assert read_notches('[0.9,-1,"x"]') == pytest.approx([0.9, 0.0, 0.0])
    assert read_notches('[2,-1]') == pytest.approx([0.99, 0.0])


def _base_polygon(sides):
    return [(50 + 50 * math.sin(i * math.tau / sides),
             50 - 50 * math.cos(i * math.tau / sides)) for i in range(sides)]


def test_drag_to_0_7_renders_0_7_in_both_paths():
    """Fix 0: a drag to t=0.7 must render at 0.7, not stop at the old 0.45."""
    t = 0.7
    notches = json.dumps([t, 0, 0, 0, 0, 0])
    base = _base_polygon(6)
    mx, my = (base[0][0] + base[1][0]) / 2, (base[0][1] + base[1][1]) / 2
    expect = (mx + (50 - mx) * t, my + (50 - my) * t)
    py = polygon_points(6, notches)
    js = js_points(6, notches)
    assert py[1] == pytest.approx(expect, abs=1e-9)   # Python exporter
    assert js[1] == pytest.approx(expect, abs=1e-9)   # JS canvas — both match
    assert py[1] != pytest.approx((mx + (50 - mx) * 0.45,
                                   my + (50 - my) * 0.45), abs=1e-6)


def test_grip_equals_rendered_notch_at_drag_targets():
    """Fix 0: grip (mid + (center-mid)*t) sits on the rendered vertex at each t."""
    for t in (0.5, 0.7, 0.95):
        notches = json.dumps([t, 0, 0, 0, 0, 0])
        base = _base_polygon(6)
        mx, my = (base[0][0] + base[1][0]) / 2, (base[0][1] + base[1][1]) / 2
        grip = (mx + (50 - mx) * t, my + (50 - my) * t)
        assert polygon_points(6, notches)[1] == pytest.approx(grip, abs=1e-9)
        assert js_points(6, notches)[1] == pytest.approx(grip, abs=1e-9)


def _polygon_html(notches, stroke):
    node = dict(FULL_NODE, uid='p1', kind='Polygon', sides=6,
                notches=notches, stroke=stroke, fill='Solid',
                sx=0.1, sy=0.1, sw=0.3, sh=0.3)
    design = {'mobile': False, 'height': 810, 'placement': 'canvas',
              'items': [], 'assets': [], 'stack': 'HTML + CSS + JavaScript'}
    page = {'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
            'nodes': [node]}
    return export_design.page_document('Demo', design, page)


def test_export_carries_indented_geometry():
    notched = '[0.3,0,0,0,0,0]'
    # stroke = 0 exports a clip-path polygon
    html = _polygon_html(notched, stroke=0)
    match = re.search(r'clip-path:polygon\(([^)]+)\)', html)
    assert match, 'clip-path polygon missing'
    coords = [c.strip() for c in match.group(1).split(',')]
    assert len(coords) == 7  # 6 sides + 1 indented edge
    plain_html = _polygon_html('', stroke=0)
    plain_coords = re.search(r'clip-path:polygon\(([^)]+)\)', plain_html)
    assert len(plain_coords.group(1).split(',')) == 6
    assert html != plain_html
    # the inserted vertex is the edge-0 midpoint pulled 0.3 toward (50, 50)
    expected = polygon_points(6, notched)[1]
    got = coords[1].replace('%', '').split()
    assert float(got[0]) == pytest.approx(expected[0], abs=1e-3)
    assert float(got[1]) == pytest.approx(expected[1], abs=1e-3)
    # stroke > 0 exports the same points as an <svg><polygon>
    svg_html = _polygon_html(notched, stroke=1)
    points = re.search(r'<polygon points="([^"]+)"', svg_html)
    assert points, 'svg polygon missing'
    assert len(points.group(1).split(',')) == 7


def test_canonicalize_node_preserves_notches_for_save_load():
    from design_editor.project_io import canonicalize_node
    node = canonicalize_node({'uid': 'n1', 'kind': 'Polygon', 'sx': 0.1,
                              'sy': 0.1, 'sw': 0.2, 'sh': 0.2,
                              'notches': '[0.3,0,0,0,0,0]'},
                             1440, 810, 0.2, 0.2)
    assert node['notches'] == '[0.3,0,0,0,0,0]'


def test_item_geometry_carries_notches_only_when_positive():
    plain = item_geometry({'kind': 'Polygon', 'sides': 6})
    assert plain == {'type': 'polygon', 'sides': 6}
    notched = item_geometry({'kind': 'Polygon', 'sides': 6,
                             'notches': '[0.3,0,0,0,0,0]'})
    assert notched['type'] == 'polygon'
    assert notched['sides'] == 6
    assert notched['notches'] == pytest.approx([0.3, 0.0, 0.0, 0.0, 0.0, 0.0])
