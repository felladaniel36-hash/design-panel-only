// R4 + R10 (Step 21): single source of truth for a node's VISIBLE
// (post-crop) bounds. The math mirrors VectorShapeItem's clipper exactly
// (cropInset + clip fractions), so selection chrome — grips, selection
// outline, crop overlay, Shape-tool silhouette — can never disagree with
// the paint again. Shared by Panel.qml (imported as `CropBounds`) and
// node --test (tests/js/crop_bounds.test.js).

// Visible rect of `node` in local box pixels {l, t, r, b}.
// Uncropped nodes return the full box. Text / Icon / Design Section are not
// painted through the clipper (they ignore clip fields), so they always
// return the full box too.
function visibleRect(node, w, h) {
    var full = {l: 0, t: 0, r: w, b: h}
    if (!node) return full
    var kind = node.kind
    if (kind === 'Text' || kind === 'Icon' || kind === 'Design Section') return full
    // Step 38c (D2): Out keeps the region OUTSIDE the marquee — the extent
    // (and thus the chrome frame/grips/outline) is the full node box.
    if (node.cropMode === 'Out') return full
    var crop = Number(node.crop) || 0
    var clipL = Number(node.clipL) || 0
    var clipT = Number(node.clipT) || 0
    var clipR = Number(node.clipR) || 0
    var clipB = Number(node.clipB) || 0
    if (!(crop || clipL || clipT || clipR || clipB)) return full
    var inset = Math.min(w, h) * crop / 100
    var l = inset + clipL * w
    var t = inset + clipT * h
    var r = w - (inset + clipR * w)
    var b = h - (inset + clipB * h)
    return {l: l, t: t, r: Math.max(l, r), b: Math.max(t, b)}
}

// The chrome outline rect {l, t, r, b}: the node's ink rect
// (textInkBounds in {x, y, width, height} form — path bounds for an
// uncropped path, full box otherwise) intersected with the visible rect.
// For an uncropped node this is exactly the ink rect (byte-identical
// chrome); for a cropped node it is exactly the crop rectangle, with no
// rounded-corner deviation.
function outlineRect(ink, node, w, h) {
    var v = visibleRect(node, w, h)
    var l = Math.max(ink.x, v.l)
    var t = Math.max(ink.y, v.t)
    var r = Math.min(ink.x + ink.width, v.r)
    var b = Math.min(ink.y + ink.height, v.b)
    if (r < l) { r = l }
    if (b < t) { b = t }
    return {l: l, t: t, r: r, b: b}
}
