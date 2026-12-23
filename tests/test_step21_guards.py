"""Step 21 guards: R4/R10 chrome reads exactly one post-crop source.

- crop_bounds.js is the single visible-bounds implementation; Panel.qml
  calls outlineRect once (selectionBox) and visibleRect for chrome.
- objectSelection grips/edges and handleDrag's grip box consume
  selectionBox — no pre-crop textInkBounds remains in those builders.
- The Shape-tool nodeOverlay draws the crop rectangle when cropped
  (overlayClipped branch), never the pre-crop path silhouette outside it.
- The crop frame defaults to selectionCropBox (R10a); applyCrop still
  reads pendingCrop only (content behavior byte-identical).
- VectorShapeItem has no zoom token (R4 static pin) and crop_bounds.js
  mirrors its clip formula.
"""

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PANEL = (REPO / 'design_editor' / 'Panel.qml').read_text(encoding='utf-8')
VSI = (REPO / 'design_editor' / 'VectorShapeItem.qml').read_text(
    encoding='utf-8')
CROP_BOUNDS = (REPO / 'design_editor' / 'crop_bounds.js').read_text(
    encoding='utf-8')


def _slice(text, start, end):
    i = text.index(start)
    j = text.index(end, i + len(start))
    return text[i:j]


def test_panel_imports_crop_bounds():
    assert 'import "crop_bounds.js" as CropBounds' in PANEL


def test_single_source_properties_defined_once():
    # exactly one outlineRect call site and one visibleRect-driven chrome
    # property pair in Panel.qml — the single source of truth
    assert PANEL.count('CropBounds.outlineRect(') == 1
    assert PANEL.count('CropBounds.visibleRect(') == 2  # visibleBox + overlayBox
    assert 'selectionBox: CropBounds.outlineRect(' in PANEL
    assert 'visibleBox: CropBounds.visibleRect(' in PANEL


def test_object_selection_consumes_selection_box_not_pre_crop_ink():
    block = _slice(PANEL, 'id:objectSelection', 'function objectPolygon')
    assert 'obj.selectionBox' in block
    assert 'textInkBounds' not in block, (
        'objectSelection outline still reads pre-crop textInkBounds (R10)')
    assert 'objectName:"object-selection"' in block


def test_handle_grip_box_consumes_selection_box_not_pre_crop_ink():
    block = _slice(PANEL, 'readonly property var box: {', 'VectorGlyph {')
    assert 'item.selectionBox' in block
    assert 'textInkBounds' not in block, (
        'grip box still reads pre-crop textInkBounds (R10)')


def test_node_overlay_clips_to_visible_rect_when_cropped():
    block = _slice(PANEL, 'readonly property var nodeOverlay',
                   'id:objectSelection')
    # properties exposing the post-crop rect
    assert 'overlayBox' in block and 'overlayClipped' in block
    # dashed path falls back to the crop rectangle when cropped
    assert 'if(!obj.overlayClipped)return Vector.svgData' in block
    assert '"M"+v.l+" "+v.t+" L"+v.r+" "+v.t' in block
    # corner-radius companion guide never draws outside the crop
    assert '!obj.overlayClipped' in block
    # anchor markers filtered to the visible rect
    assert 'obj.overlayClipped ? obj.nodeOverlay.nodes.filter' in block


def test_crop_frame_defaults_to_selection_bounds():
    block = _slice(PANEL, 'objectName:"crop-frame"',
                   'VS.Shape {\n                    visible:pointer.pressed')
    assert 'panel.selectionCropBox()' in block
    fn = _slice(PANEL, 'function selectionCropBox()', 'function arrangeSelection')
    assert 'panel.tool!=="Crop"' in fn
    assert 'item.selectionBox' in fn
    assert 'mapToItem(pointer' in fn


def test_apply_crop_body_byte_pinned():
    body = _slice(PANEL, 'function applyCrop()', 'function selectionCropBox()')
    # content behavior must stay byte-identical (guards: chrome only)
    assert 'if(!pendingCrop)return' in body
    assert 'const box=pendingCrop,before=snapshot();pendingCrop=null' in body
    assert ('const l=Math.max(o.sx+o.clipL*o.sw,box.sx),'
            't=Math.max(o.sy+o.clipT*o.sh,box.sy)') in body
    assert ('const r=Math.min(o.sx+(1-o.clipR)*o.sw,box.sx+box.sw),'
            'b=Math.min(o.sy+(1-o.clipB)*o.sh,box.sy+box.sh)') in body
    assert ('if(r>l&&b>t)shapes.set(i,{clipL:(l-o.sx)/o.sw,'
            'clipT:(t-o.sy)/o.sh,clipR:(o.sx+o.sw-r)/o.sw,'
            'clipB:(o.sy+o.sh-b)/o.sh})') in body
    assert 'record(before)' in body
    # the default frame never feeds applyCrop
    assert 'selectionCropBox' not in body
    assert 'CropBounds' not in body


def test_crop_bounds_mirrors_vector_shape_item_clipper():
    # same formula tokens on both sides of the mirror
    assert 'Math.min(w, h) * crop / 100' in CROP_BOUNDS
    assert 'clipL * w' in CROP_BOUNDS and 'clipB * h' in CROP_BOUNDS
    assert 'Math.min(width,height)*styleData.crop/100' in VSI.replace(' ', '')
    assert 'styleData.clipL*width' in VSI.replace(' ', '')
    # non-clip kinds always full box
    for kind in ('Text', 'Icon', 'Design Section'):
        assert kind in CROP_BOUNDS
    # Step 38c (T8): Out-mode tokens ride on both sides too — full-box
    # chrome for Out in crop_bounds.js, the four-strip mask in VSI.
    assert "node.cropMode === 'Out'" in CROP_BOUNDS
    assert 'styleData.cropMode==="Out"' in VSI.replace(' ', '')
    assert 'outStrips' in VSI.replace(' ', '')
    assert 'stripRects' in VSI.replace(' ', '')


def test_vector_shape_item_has_no_zoom_token():
    # R4 static pin: the paint path must never read panel zoom
    assert 'zoom' not in VSI


def test_chrome_object_names_present():
    # behavioral tests (test_r4_r10_chrome.py) rely on these
    assert 'objectName:"object-selection"' in PANEL
    assert 'objectName:"crop-frame"' in PANEL
    assert 'objectName:"pick-grip-"+' in PANEL
