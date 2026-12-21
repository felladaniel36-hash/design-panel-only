// Pen angle constraint (R9, Step 20): while a Pen point is being placed with
// Shift held, the candidate point snaps the segment from the previous anchor
// to the nearest multiple of `step` radians, keeping the screen-space length
// (classic pen-tool constraint). Without Shift (`enabled` false) the input
// point is returned unchanged, so the no-Shift path is exactly today's
// behavior. Shared by Panel.qml (imported as `AngleSnap`) and node --test
// (tests/js/angle_snap.test.js).

// x, y          candidate point (page-normalized [0, 1])
// baseX, baseY  previous anchor (page-normalized)
// width, height page size in px — the snap is computed in screen space
// step          snap increment in radians (Math.PI/4 for 45 degrees)
// enabled       Shift held: false returns [x, y] untouched
function angleSnap(x, y, baseX, baseY, width, height, step, enabled) {
    if (!enabled) return [x, y]
    var dx = (x - baseX) * width
    var dy = (y - baseY) * height
    var length = Math.sqrt(dx * dx + dy * dy)
    if (!length) return [x, y]
    var angle = Math.atan2(dy, dx)
    var snapped = Math.round(angle / step) * step
    // Already on the grid: return the input untouched (bit-identical).
    if (snapped === angle) return [x, y]
    return [baseX + length * Math.cos(snapped) / width,
            baseY + length * Math.sin(snapped) / height]
}
