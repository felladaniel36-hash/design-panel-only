# -*- coding: utf-8 -*-
"""Step 39 — crop parity for stack exports (owner D4 fix).

Phase-A survey (report): every stack's page body is rendered by
``export_design.page_document`` -> ``render_node.emit_node`` from RAW node
fields, and the IR (``design_ir.build_ir``) feeds ``design-manifest.json``
plus tokens/interactions — no emitter consumes IR for per-node styles
(zero geometry/clipPath consumers in stack_export/stack_markup/stack_templates).
The fix therefore follows the computed-clipPath precedent
(``design_ir.py:168``, value-only key) by sharing ONE helper —
``render_helpers.clip_path_style`` — between the HTML page renderer and the
IR, so the two can never diverge. Emitter byte-identity is guarded by the
untouched render/export goldens.

Tests:
  1. In-cropped node  -> IR ``clipPath`` == the page's clip-path value
  2. Out-cropped node -> evenodd ring identical in IR and page
  3. legacy crop%     -> inset(crop%) identical in IR and page
  4. uncropped        -> no IR key, no node crop clip in the page
  5. shared-helper source pin (both sides call render_helpers.clip_path_style)
  6. round-trip: Out node -> write_folder -> design-manifest.json carries the
     ring clip; design.json still strips cropMode only when In (38c contract)
  7. Polygon-kind precedence parity (render's polygon branch wins)
"""
import json
import re
from pathlib import Path

from design_editor import design_ir, export_design, stack_export
from design_editor.render_helpers import clip_path_style

from tests.helpers import design

ROOT = Path(__file__).resolve().parents[1]

IN_VALUE = 'inset(10.00000% 0.00000% 0.00000% 25.00000%)'
OUT_VALUE = ('polygon(evenodd, 0 0, 100% 0, 100% 100%, 0 100%, '
             '25.00000% 10.00000%, 0.00000% 10.00000%, '
             '0.00000% 0.00000%, 25.00000% 0.00000%)')
LEGACY_VALUE = 'inset(10.0%)'


def _node(uid, **over):
    n = {'uid': uid, 'kind': 'Rectangle', 'sx': 0.1, 'sy': 0.1,
         'sw': 0.4, 'sh': 0.3, 'label': uid}
    n.update(over)
    return n


def _design(nodes):
    d = design()
    d['pages'][0]['nodes'] = nodes
    d['items'] = nodes
    return d


def _page_html(nodes):
    d = _design(nodes)
    return export_design.page_document('Step39', d, d['pages'][0])


def _ir_items(nodes):
    d = _design(nodes)
    ir = design_ir.build_ir('Step39', d)
    return {e['uid']: e for e in ir['items']}


def _page_clip_values(html):
    return re.findall(r'clip-path:([^;"}]+)', html)


# ---------------------------------------------------- 1-3 shared-string parity
def test_in_clip_ir_matches_html_page():
    node = _node('n1', clipL=0.25, clipT=0.1, clipR=0.0, clipB=0.0)
    entry = _ir_items([node])['n1']
    assert entry.get('clipPath') == IN_VALUE, entry.get('clipPath')
    html = _page_html([node])
    assert IN_VALUE in _page_clip_values(html), \
        'HTML page must carry the exact same In inset string'
    # the two sides are literally the helper's output
    assert clip_path_style(node) == entry['clipPath']
    assert f'clip-path:{entry["clipPath"]}' in html


def test_out_ring_ir_matches_html_page():
    node = _node('n1', clipL=0.25, clipT=0.1, clipR=0.0, clipB=0.0,
                 cropMode='Out')
    entry = _ir_items([node])['n1']
    assert entry.get('clipPath') == OUT_VALUE, entry.get('clipPath')
    html = _page_html([node])
    assert OUT_VALUE in _page_clip_values(html), \
        'HTML page must carry the exact same Out ring string'
    assert clip_path_style(node) == entry['clipPath']
    assert f'clip-path:{entry["clipPath"]}' in html


def test_legacy_crop_ir_matches_html_page():
    node = _node('n1', crop=10)
    entry = _ir_items([node])['n1']
    assert entry.get('clipPath') == LEGACY_VALUE, entry.get('clipPath')
    html = _page_html([node])
    assert LEGACY_VALUE in _page_clip_values(html)
    assert clip_path_style(node) == entry['clipPath']


# ------------------------------------------------------------------ 4 uncropped
def test_uncropped_node_has_no_clip_key_and_no_crop_clip():
    node = _node('n1')
    entry = _ir_items([node])['n1']
    assert 'clipPath' not in entry, \
        'uncropped IR must gain no key (no manifest/hash churn)'
    html = _page_html([node])
    values = _page_clip_values(html)
    assert not any(v.startswith(('inset(10.', 'inset(0.', 'polygon(evenodd'))
                   for v in values), values
    # byte-identity for uncropped output is guarded by the untouched
    # render/export goldens (both green in the battery)


# ------------------------------------------------------------- 5 source pin
def test_shared_helper_single_source():
    rn = (ROOT / 'design_editor' / 'render_node.py').read_text()
    di = (ROOT / 'design_editor' / 'design_ir.py').read_text()
    rh = (ROOT / 'design_editor' / 'render_helpers.py').read_text()
    assert 'def clip_path_style' in rh, 'helper must live in render_helpers'
    assert 'from .render_helpers import' in rn and 'clip_path_style' in rn, \
        'render_node must consume the shared helper'
    assert 'from .render_helpers import clip_path_style' in di, \
        'design_ir must consume the shared helper'
    assert 'clip_path_style(obj)' in rn, 'render_node must call the helper'
    assert 'clip_path_style(node)' in di, 'design_ir must call the helper'


# ------------------------------------------------------------- 6 round-trip
def test_export_manifest_carries_out_ring(tmp_path):
    nodes = [_node('n1', clipL=0.25, clipT=0.1, cropMode='Out'),
             _node('n2')]
    d = _design(nodes)
    stack_export.write_folder(tmp_path, 'Step39', d)
    manifest = json.loads(
        (tmp_path / 'step39' / 'design-manifest.json').read_text())
    by_uid = {i['uid']: i for i in manifest['items']}
    assert by_uid['n1'].get('clipPath') == OUT_VALUE, \
        'manifest (documented IR view) must carry the Out ring'
    assert 'clipPath' not in by_uid['n2'], 'uncropped item stays clean'
    # 38c design.json contract untouched: Out rides, In stays stripped.
    # (design.json duplicates each node in `items` AND `pages`, so the one
    # Out node's key appears twice; the In node n2 contributes none.)
    text = (tmp_path / 'step39' / 'design.json').read_text()
    assert text.count('"cropMode"') == 2, text.count('"cropMode"')
    assert text.count('"cropMode": "Out"') == 2


# ------------------------------------------------------ 7 polygon precedence
def test_polygon_kind_keeps_render_precedence():
    node = _node('n1', kind='Polygon', sides=4, stroke=0,
                 clipL=0.25, clipT=0.1, cropMode='Out')
    assert clip_path_style(node) == '', \
        'Polygon kind: render’s geometry clip wins, crop never applies'
    entry = _ir_items([node])['n1']
    assert 'clipPath' not in entry, \
        'IR must mirror render’s precedence (no divergence)'
    html = _page_html([node])
    values = _page_clip_values(html)
    assert not any('evenodd' in v or v.startswith('inset(10.') for v in values)
