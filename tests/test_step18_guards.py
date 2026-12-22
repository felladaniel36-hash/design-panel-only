"""Step 18 regression guards: R5 rotation-aware bounds wiring, R6 create gating.

R5: the drag branch and the template clamp must consume Footprint.* (fails if
either falls back to axis-aligned math). R6: the generic creator must be armed
at press and spawned only after the shared drag threshold is crossed; shapes
stay threshold-gated while Text click restores click-to-create (Step 24 —
click = auto-width, drag ≥3 px = sized box, no undo anomalies); the angled
stage-2 path must stay unreachable (press always called with angled=false).
The Step-16 model-array assert lives in tests/test_tool_removal.py and stays
untouched.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PANEL_QML = ROOT / 'design_editor' / 'Panel.qml'


def _panel():
    return PANEL_QML.read_text(encoding='utf-8')


def _slice(src, start, end):
    i = src.index(start)
    j = src.index(end, i)
    assert i < j, f'markers out of order: {start!r} before {end!r}'
    return src[i:j]


# --------------------------------------------------------------------- R5

def test_r5_drag_branch_clamps_via_rotation_footprint():
    """Select moving branch feeds Footprint.visualBox into Drawing.place."""
    move = _slice(_panel(), 'onPositionChanged: function(mouse) {',
                  'readonly property var draft')
    assert 'Footprint.visualBox(primary.sw,primary.sh,originalAngle)' in move
    assert 'Drawing.place(originX+dx+fp.dx,fp.vw,gx)-fp.dx-originX' in move
    assert 'Drawing.place(originY+dy+fp.dy,fp.vh,gy)-fp.dy-originY' in move
    # The press captures the rotation used at drag time.
    press = _slice(_panel(), 'onPressed: function(mouse) {',
                   'onPositionChanged: function(mouse) {')
    assert 'originalAngle=o.angle' in press
    assert re.search(r'property real originalAngle', _panel())


def test_r5_template_clamp_uses_rotation_footprint():
    """cloneLayers per-axis lo/hi comes from Footprint.boxExtent (θ=0 identity)."""
    clone = _slice(_panel(), 'function cloneLayers(data,offset,selectCopies) {',
                   'function pasteObjects')
    assert 'Footprint.boxExtent(o.sx,o.sy,o.sw,o.sh,o.angle)' in clone
    assert 'Footprint' in _slice(_panel(), 'import "footprint.js"',
                                 'Window {')


# --------------------------------------------------------------------- R6

def test_r6_generic_creator_is_armed_not_fired_on_press():
    """Press arms pendingCreate; the press block itself appends nothing."""
    press = _slice(_panel(), 'onPressed: function(mouse) {',
                   'onPositionChanged: function(mouse) {')
    assert 'pendingCreate=false' in press          # reset every press
    assert 'pendingCreate=true' in press           # generic else arms it
    assert 'shapes.append' not in press            # no press-create anywhere
    assert 'panel.selectedShape=-1' in press       # no stale selection to resize


def test_r6_creation_happens_only_after_threshold_crossing():
    """The move handler spawns inside if(moved&&pendingCreate) — sharing the
    existing moved-predicate (single drag-threshold source, no new constant)."""
    move = _slice(_panel(), 'onPositionChanged: function(mouse) {',
                  'readonly property var draft')
    assert 'if(Math.hypot(dx*width,dy*height)*panel.zoom>=3){moved=true' in move
    block = _slice(move, 'if(moved&&pendingCreate){', 'const i=panel.selectedShape')
    assert 'shapes.append' in block
    assert 'zoom>3' not in block and 'zoom>=3' not in block  # threshold not duplicated


def test_r6_text_empty_canvas_spawn_is_threshold_gated(qapp):
    """Shapes stay threshold-gated (press arms, move spawns past 3 px);
    Text empty-canvas spawn is click-or-drag (Step 24 restored click-to-
    create — auto-width on click, sized box on drag ≥3 px), and both paths
    must leave no undo-entry anomaly. Behavioral pins boot the panel via
    the shared helper in tests/test_step24_regressions.py."""
    src = _panel()
    # Shapes: armed at press, spawned only in the threshold move arm.
    press = _slice(src, 'onPressed: function(mouse) {',
                   'onPositionChanged: function(mouse) {')
    assert 'pendingCreate=false' in press
    assert 'pendingCreate=true' in press
    assert 'shapes.append' not in press
    move = _slice(src, 'onPositionChanged: function(mouse) {',
                  'readonly property var draft')
    block = _slice(move, 'if(moved&&pendingCreate){',
                   'const i=panel.selectedShape')
    assert 'shapes.append' in block
    assert 'zoom>3' not in block and 'zoom>=3' not in block
    # Text: click restores spawn; the host insert branch stays hit-gated.
    release = _slice(src, 'onReleased: function(mouse) {', 'onCanceled:')
    assert 'else panel.newText(startX,startY,activeBox)' in release
    assert 'else if(moved)panel.newText' not in release
    assert 'else if(!moved&&textHost>=0)' in release
    # Behavioral: click spawns (autoText), drag ≥3 px creates a sized box,
    # record happens exactly once on a persisted finish, discard records
    # nothing (no phantom undo entries).
    from test_step24_regressions import text_click_drag_behavior
    text_click_drag_behavior(qapp)


def test_r6_angled_stage2_path_is_unreachable():
    """rectangleController.press is only ever called with angled=false, so the
    obsolete angled stage-2 side-finding (rectangle_tool.py) can never arm."""
    src = _panel()
    assert 'rectangleController.press' in src
    assert not re.search(r'rectangleController\.press\([^)]*true', src)
