// Rotation-aware node footprint (R5, Step 18): the true visual extents of a
// rotated box about its center, shared by Panel.qml's drag clamp (imported as
// `Footprint`) and node --test (tests/js/footprint.test.js).
//
//   hw' = |w/2·cosθ| + |h/2·sinθ|      hh' = |w/2·sinθ| + |h/2·cosθ|
//
// θ is in degrees (the node's `angle` field). At θ=0 every helper returns the
// axis-aligned numbers exactly, so existing axis-aligned behavior is unchanged.

.pragma library

function halfExtents(w, h, angleDeg) {
    var t = (angleDeg || 0) * Math.PI / 180
    var c = Math.abs(Math.cos(t)), s = Math.abs(Math.sin(t))
    return { hw: Math.abs(w / 2) * c + Math.abs(h / 2) * s,
             hh: Math.abs(w / 2) * s + Math.abs(h / 2) * c }
}

// Per-axis [lo, hi] of the rotated node in data space — the template-insert
// clamp site. At θ=0: xLo=sx, xHi=sx+w, yLo=sy, yHi=sy+h (old math).
function boxExtent(sx, sy, w, h, angleDeg) {
    var e = halfExtents(w, h, angleDeg)
    return { xLo: sx + w / 2 - e.hw, xHi: sx + w / 2 + e.hw,
             yLo: sy + h / 2 - e.hh, yHi: sy + h / 2 + e.hh }
}

// Visual top-left offset from the stored origin plus the visual spans — the
// drag site shifts place()'s value/size so it snaps and clamps the VISUAL box.
// At θ=0: dx=dy=0, vw=w, vh=h, so the composed expression is byte-identical
// to the old Drawing.place(origin+delta, w, guides)-origin.
function visualBox(w, h, angleDeg) {
    var e = halfExtents(w, h, angleDeg)
    return { dx: w / 2 - e.hw, dy: h / 2 - e.hh, vw: 2 * e.hw, vh: 2 * e.hh }
}
