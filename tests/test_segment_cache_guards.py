"""Step 19 regression guards: R8 segment-scene cache wiring (prewarm,
invalidation registry, cached hover/press queries).

The registry is the cache key: snapshot() (nodes + page height/width) plus
layoutMode (feeds frameWidth when framePreset is unset) and the between-nodes
mode — together the full input state of segmentScene(), so any mutation path
 rebuilds exactly once. Zoom/pan are excluded on purpose: Phase 1 established
the scene is page-space (mapToItem cancels shared zoom ancestors). Cut/join
semantics and segment_curves are untouched by construction (no test needed).
"""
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


def test_prewarm_on_activation_and_drop_on_switch_away():
    """VSD activation prewarms the scene; every other tool switch drops it."""
    src = _panel()
    assert 'import "segment_cache.js" as SegmentCache' in src
    handler = _slice(src, 'onToolChanged: {', '\n')
    assert 'if(tool==="Virtual Segment Delete")design.prewarmSegmentScene()' in handler
    assert 'else design.dropSegmentScene()' in handler


def test_hover_and_press_query_the_cache_not_a_bare_build():
    """Both call sites consume segmentSceneCached(); the raw build is only the
    cache's build callback — no ungated rebuild path survives."""
    src = _panel()
    query = _slice(src, 'function segmentQuery(x,y,drag,free,apply) {',
                   'function trimmedLayers')
    assert 'gesture?gesture.scene:segmentSceneCached()' in query
    assert 'gesture?gesture.scene:segmentScene()' not in query
    press = _slice(src, 'onPressed:function(event){', 'onDoubleClicked:')
    assert 'scene:design.segmentSceneCached()' in press
    assert 'scene:design.segmentScene()' not in press


def test_invalidation_registry_key_covers_full_scene_input_state():
    """Key = snapshot (nodes + height/width) + layoutMode + between-nodes —
    every scene dependency; no other input reaches segmentScene()."""
    key = _slice(_panel(), 'function segmentSceneKey(){', '}')
    assert 'panel.snapshot()' in key
    assert 'panel.layoutMode' in key
    assert 'panel.segmentBetweenNodes' in key
    # The key feeds the cache on every hover/press query.
    cached = _slice(_panel(), 'function segmentSceneCached(){', '}')
    assert 'SegmentCache.get(segmentCache, segmentSceneKey(), segmentScene)' in cached


def test_zoom_and_pan_are_not_invalidation_triggers():
    """Phase 1: the scene is page-space — zoom only affects the per-request
    tolerance inside segmentQuery, which is recomputed every call."""
    src = _panel()
    scene = _slice(src, 'function segmentScene() {', 'function segmentQuery(')
    assert 'panel.zoom' not in scene          # build never reads the view
    assert 'panX' not in scene and 'panY' not in scene
    query = _slice(src, 'function segmentQuery(x,y,drag,free,apply) {',
                   'function trimmedLayers')
    assert 'panel.zoom' in query              # tolerance stays per-request
