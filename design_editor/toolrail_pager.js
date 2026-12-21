// Tool-rail pagination math (R2, Step 17): pure offset/step/clamp helpers
// shared by Panel.qml (imported as `Pager`) and node --test
// (tests/js/toolrail_pager.test.js). The rail keeps a single clamped state:
// offset within [0, maxOffset]; one click steps by one viewport page.
// direction: +1 toward the bottom of the list (▼), -1 back toward the top (▲).

.pragma library

function maxOffset(contentHeight, viewHeight) {
    return Math.max(0, contentHeight - viewHeight)
}

function clampOffset(offset, maxOffset) {
    return Math.max(0, Math.min(offset, maxOffset))
}

function stepOffset(offset, maxOffset, page, direction) {
    return clampOffset(offset + direction * page, maxOffset)
}

// Arrow visibility: ▼ while there is more content below, ▲ once stepped away
// from the top; with no overflow neither predicate is true (no arrows).
function canPageDown(offset, maxOffset) {
    return offset < maxOffset
}

function canPageUp(offset) {
    return offset > 0
}
