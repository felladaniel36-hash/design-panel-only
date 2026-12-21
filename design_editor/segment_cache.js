// R8 (Step 19): segment-scene cache — build once per content version, reuse
// across hover queries; rebuild only when the key changes or the cache is
// dropped. Shared by Panel.qml (imported as `SegmentCache`) and node --test
// (tests/js/segment_cache.test.js). `builds` counts rebuilds for the tests.

.pragma library

function create() {
    return { key: null, scene: null, builds: 0 }
}

// Return the cached scene for `key`, calling `build()` at most once per key.
function get(cache, key, build) {
    if (cache.scene === null || key !== cache.key) {
        cache.scene = build()
        cache.key = key
        cache.builds = cache.builds + 1
    }
    return cache.scene
}

// Explicit invalidation (tool switch away, forced refresh).
function drop(cache) {
    cache.key = null
    cache.scene = null
}
