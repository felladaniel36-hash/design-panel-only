"""Shared fixtures/factories for the export pipeline tests."""

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CATALOG_JS = REPO_ROOT / 'design_editor' / 'catalog.js'

# A node with every field the exporter reads, so tests exercise the real shape
# rather than a minimal stub that hides missing-key bugs.
FULL_NODE = {
    'uid': 'n1', 'kind': 'Text', 'type': 'heading', 'text': 'Hello',
    'sx': 0.0, 'sy': 0.0, 'sw': 0.5, 'sh': 0.2,
    'tint': '#111111', 'caption': '', 'padding': 8, 'label': 'Heading',
    'flow': 'Column', 'semantic': 'Auto', 'fill': 'Solid',
    'secondary': '#20b7a0', 'direction': 90, 'stroke': 1,
    'outline': '#000000', 'shadow': 0, 'fontSize': 16, 'weight': 400,
    'leading': 120, 'alignment': 'Left', 'family': 'sans-serif', 'corner': 0,
    'angle': 0, 'skew': 0, 'skewY': 0, 'flipX': False, 'flipY': False,
    'gap': 8, 'columns': 3, 'curve': 50, 'sides': 5,
    'mobileFlow': 'Inherit', 'mobileGap': 0, 'mobileHidden': False,
    'locked': False, 'hidden': False, 'parentUid': '', 'groupUid': '',
    'clipL': 0, 'clipT': 0, 'clipR': 0, 'clipB': 0, 'crop': 0,
    'iconInset': 0, 'iconSide': '', 'textStroke': 0, 'textCurve': 0,
    'textTracking': 0, 'autoText': False, 'paragraphText': False,
    'italic': False, 'ellipseMode': 'Ellipse', 'arcStart': 0, 'arcSweep': 90,
    'canvasHidden': False, 'uiType': '', 'uiLabel': '', 'uiFill': '',
    'assetSvg': '', 'assetName': '', 'assetProvider': '', 'fontSource': '',
    'event': {}, 'behaviour': {}, 'handoff': {}, 'motionPreset': '',
    'vector': '', 'points': '[]', 'closed': False,
    'templateNode': False, 'templateUid': '', 'companionUid': '',
}


def catalog_entries():
    """Parse the 131-entry ``catalog.js`` array.

    The file is a QML ``.pragma library`` script, not JSON, so locate the
    ``var entries`` array and bracket-match it rather than regex-slicing.
    """
    src = CATALOG_JS.read_text(encoding='utf-8')
    marker = src.index('var entries')
    start = src.index('[', marker)
    depth = 0
    for i in range(start, len(src)):
        ch = src[i]
        if ch == '[':
            depth += 1
        elif ch == ']':
            depth -= 1
            if depth == 0:
                return json.loads(src[start:i + 1])
    raise AssertionError('catalog.js entries array not terminated')


def design(stack='HTML + CSS + JavaScript', mobile=False, nodes=None,
           page_name='Home', page_width=1440, page_height=810):
    """A source-payload design dict, matching Panel.sourcePayload()."""
    return {
        'mobile': mobile,
        'height': page_height,
        'stack': stack,
        'placement': 'canvas',
        'items': [],
        'assets': [],
        'projectDirectory': None,
        'pages': [{
            'id': 'p1', 'name': page_name,
            'width': page_width, 'height': page_height,
            'nodes': [dict(FULL_NODE, **(nodes or {}))],
        }],
    }
