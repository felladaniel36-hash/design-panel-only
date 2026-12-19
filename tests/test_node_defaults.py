"""The Python default table must match ``tools.js``.

``tests/test_node_defaults.py`` is the parity gate for the canvas defaults:
``tools.js`` ``defaults`` is the source of truth for QML, and
``node_defaults.DEFAULTS`` is what the exporters apply. A drift means a node
field behaves differently on the canvas and in the export.
"""

import ast
import re
from pathlib import Path

from design_editor import node_defaults

TOOLS_JS = Path(__file__).resolve().parent.parent / 'design_editor' / 'tools.js'


def _js_object_to_python(text):
    """Convert the simple JS object literal in tools.js to a Python dict."""
    text = re.sub(r'\btrue\b', 'True', text)
    text = re.sub(r'\bfalse\b', 'False', text)
    text = re.sub(r'\bnull\b', 'None', text)
    # Single-quoted strings -> double-quoted.
    text = re.sub(r"'([^'\\]*)'", lambda m: json_quote(m.group(1)), text)
    # Bare keys -> quoted keys.
    text = re.sub(r'([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)(\s*:)', r'\1"\2"\3', text)
    return ast.literal_eval(text)


def json_quote(value):
    import json
    return json.dumps(value)


def _tools_defaults():
    source = TOOLS_JS.read_text(encoding='utf-8')
    match = re.search(r'var defaults = (\{.*?\});', source, re.S)
    assert match, 'defaults object not found in tools.js'
    return _js_object_to_python(match.group(1))


def test_defaults_match_tools_js():
    js = _tools_defaults()
    assert js == node_defaults.DEFAULTS, (
        'tools.js defaults drifted from node_defaults.DEFAULTS; '
        'run scripts/gen_node_defaults.js')


def test_with_defaults_fills_missing_fields():
    out = node_defaults.with_defaults({'uid': 'n1', 'kind': 'Text'})
    assert out['padding'] == 0
    assert out['caption'] == ''
    assert out['fill'] == 'Solid'
    assert out['uid'] == 'n1'


def test_with_defaults_preserves_explicit_values():
    out = node_defaults.with_defaults({'padding': 12, 'fill': 'None', 'caption': 'Hi'})
    assert out['padding'] == 12
    assert out['fill'] == 'None'
    assert out['caption'] == 'Hi'


def test_minimal_node_renders_without_keyerror():
    """A project node saved by an older build must still export."""
    from design_editor import export_design
    design = {'mobile': False, 'height': 810, 'placement': 'canvas',
              'items': [], 'assets': [], 'stack': 'HTML + CSS + JavaScript'}
    page = {'id': 'p1', 'name': 'Home', 'width': 1440, 'height': 810,
            'nodes': [{'uid': 'n1', 'kind': 'Text', 'sx': 0.0, 'sy': 0.0,
                       'sw': 0.5, 'sh': 0.2}]}
    html = export_design.page_document('Demo', design, page)
    assert '<!doctype html>' in html
