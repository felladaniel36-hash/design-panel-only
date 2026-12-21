// Step 19 (R8): segment-scene cache — design_editor/segment_cache.js.
// The first test replicates the PRE-FIX hover branch (gesture null during
// hover → segmentScene() every mousemove) to measure the before count; the
// rest pin the cache contract: prewarm + queries → 1 build, one mutation →
// exactly one rebuild that reflects the new geometry, drop → rebuild.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('segment_cache.js');

test('before-logic: the old ungated branch built the scene on every hover move', () => {
  // Verbatim pre-fix selection: const scene = gesture ? gesture.scene : segmentScene()
  // with gesture null while hovering (cleared at release/cancel/tool change).
  let builds = 0;
  const segmentScene = () => ({ id: ++builds });
  let gesture = null;
  for (let move = 0; move < 20; move++) {
    const scene = gesture ? gesture.scene : segmentScene();
    assert.ok(scene);
  }
  assert.strictEqual(builds, 20);          // BEFORE: 20 moves → 20 builds
});

test('prewarm + 20 hover queries → exactly 1 build', () => {
  const cache = g.create();
  let builds = 0;
  const build = () => ({ n: ++builds });
  g.get(cache, 'v1', build);               // prewarm on VSD activation
  for (let i = 0; i < 20; i++) {
    assert.strictEqual(g.get(cache, 'v1', build).n, 1);  // hover only queries
  }
  assert.strictEqual(cache.builds, 1);
  assert.strictEqual(builds, 1);           // AFTER: 20 moves → 1 build
});

test('one shape mutation (new key) → exactly one rebuild, scene reflects it', () => {
  const cache = g.create();
  let geometry = { sx: 0.4 };
  const build = () => ({ sx: geometry.sx });
  g.get(cache, 'snapshot-1', build);
  geometry = { sx: 0.7 };                  // shape moved → snapshot key changes
  const scene = g.get(cache, 'snapshot-2', build);
  assert.strictEqual(cache.builds, 2);     // rebuild happened once
  assert.strictEqual(scene.sx, 0.7);       // no stale highlight: new position
  g.get(cache, 'snapshot-2', build);       // unchanged content → no rebuild
  assert.strictEqual(cache.builds, 2);
});

test('stale-cache floor: same key serves the old scene, changed data never leaks', () => {
  const cache = g.create();
  let data = 'before';
  const build = () => data;
  assert.strictEqual(g.get(cache, 'k', build), 'before');
  data = 'after';                          // data changed WITHOUT a key change:
  assert.strictEqual(g.get(cache, 'k', build), 'before'); // pinned: key drives rebuilds
  // The QML key is the scene's full input state (snapshot|layoutMode|between-
  // nodes), so a real mutation always changes it — asserted in the guards.
  assert.strictEqual(g.get(cache, 'k2', build), 'after');
  assert.strictEqual(cache.builds, 2);
});

test('drop forces the next query to rebuild (tool switch away/back)', () => {
  const cache = g.create();
  let builds = 0;
  const build = () => ({ n: ++builds });
  g.get(cache, 'v1', build);
  g.drop(cache);
  assert.strictEqual(cache.scene, null);
  g.get(cache, 'v1', build);               // same key, but cache was dropped
  assert.strictEqual(cache.builds, 2);
});
