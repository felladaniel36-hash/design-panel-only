"""Step 17 regression guards (R1 header anchors, R2 tool-rail pagination).

R1: the File/Edit menu bar keeps its own top row — anchored, natural height —
and quickBar anchors below it; fails if the overlap returns (absolute y: or a
forced height: band on mainMenu). R2: the toolbox carries the pagination state,
the shared toolrail_pager.js import, and both edge arrows; fails if the rail
falls back to a plain ScrollView or loses its arrows. The Step-16 model-array
assert lives in tests/test_tool_removal.py and stays untouched.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'


def _panel():
    return PANEL_QML.read_text(encoding='utf-8')


def _between(src, start, end):
    """Slice src from the first `start` marker to the next `end` marker."""
    i = src.index(start)
    j = src.index(end, i)
    assert i < j, f'markers out of order: {start!r} before {end!r}'
    return src[i:j]


def test_r1_menu_bar_is_anchored_top_with_natural_height():
    """mainMenu owns the top row: anchored, no absolute y:, no forced height:."""
    menu_band = _between(_panel(), 'id: mainMenu', 'id:quickBar')
    assert re.search(r'anchors\.top:\s*parent\.top', menu_band)
    # Strip // comments so prose mentioning the old hack doesn't trip the guard.
    code = re.sub(r'//.*', '', menu_band)
    assert not re.search(r'\by\s*:', code), \
        'mainMenu must not use absolute y: (R1 overlap returns)'
    assert not re.search(r'\bheight\s*:', code), \
        'mainMenu must keep its natural height (forced band clips File/Edit)'


def test_r1_quick_bar_anchors_below_the_menu_bar():
    """quickBar re-anchors under the menu bar so the rows stack, not overlap."""
    src = _panel()
    assert re.search(r'id:\s*quickBar\s*\n\s*anchors\.top:\s*mainMenu\.bottom', src), \
        'quickBar must anchor to mainMenu.bottom (R1 overlap returns)'


def test_r2_toolbox_has_pagination_state_and_edge_arrows():
    """The rail pages with a clamped offset, the shared JS module, and ▲/▼."""
    src = _panel()
    box = _between(src, 'id: toolbox', 'TemplatesDock {')
    assert 'import "toolrail_pager.js" as Pager' in src
    assert 'property real railOffset' in box          # clamped state [0, railMax]
    assert 'Pager.maxOffset' in box                   # overflow math
    assert 'Pager.stepOffset' in box                  # page stepping
    assert 'clip:true' in box                         # content is clipped, not scrolled
    assert 'ScrollView' not in box                    # scrollbar replaced by arrows
    assert 'objectName:"toolRailPageDown"' in box     # ▼ at the bottom edge
    assert 'objectName:"toolRailPageUp"' in box       # ▲ at the top edge
