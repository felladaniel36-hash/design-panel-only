// Step 17 (R2): tool-rail pagination math — design_editor/toolrail_pager.js.
// The QML rail keeps the offset state; these tests pin the shared step/clamp
// math: page stepping, clamping to [0, maxOffset], and arrow visibility.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('toolrail_pager.js');

test('maxOffset: content fitting the view has no overflow', () => {
  assert.strictEqual(g.maxOffset(400, 400), 0);
  assert.strictEqual(g.maxOffset(300, 400), 0);
});

test('maxOffset: overflow is the beyond-view remainder', () => {
  assert.strictEqual(g.maxOffset(500, 400), 100);
});

test('clampOffset: state stays within [0, max]', () => {
  assert.strictEqual(g.clampOffset(-10, 100), 0);
  assert.strictEqual(g.clampOffset(50, 100), 50);
  assert.strictEqual(g.clampOffset(150, 100), 100);
});

test('stepOffset: down step is one viewport page, clamped at max', () => {
  assert.strictEqual(g.stepOffset(0, 100, 400, 1), 100);   // overflow < page → clamp
  assert.strictEqual(g.stepOffset(0, 900, 400, 1), 400);
  assert.strictEqual(g.stepOffset(400, 900, 400, 1), 800);
  assert.strictEqual(g.stepOffset(800, 900, 400, 1), 900);
});

test('stepOffset: up step is one viewport page, clamped at 0', () => {
  assert.strictEqual(g.stepOffset(100, 100, 400, -1), 0);
  assert.strictEqual(g.stepOffset(800, 900, 400, -1), 400);
  assert.strictEqual(g.stepOffset(400, 900, 400, -1), 0);
});

test('arrow visibility: no overflow → no arrows; flip at the ends', () => {
  assert.equal(g.canPageDown(0, 0), false);     // no overflow → no ▼
  assert.equal(g.canPageDown(0, 100), true);    // overflow → ▼ at the top
  assert.equal(g.canPageDown(100, 100), false); // fully stepped → ▼ flips out
  assert.equal(g.canPageUp(0), false);          // at the top → no ▲
  assert.equal(g.canPageUp(50), true);          // stepped → ▲ returns
});

test('reachability: every stepped position walks down and back to the top', () => {
  const page = 400, max = 1000;
  const seen = new Set([0]);
  let off = 0;
  while (g.canPageDown(off, max)) { off = g.stepOffset(off, max, page, 1); seen.add(off); }
  assert.strictEqual(off, max);                 // clamped at the bottom
  while (g.canPageUp(off)) { off = g.stepOffset(off, max, page, -1); seen.add(off); }
  assert.strictEqual(off, 0);                   // and all the way back
  assert.deepStrictEqual([...seen].sort((a, b) => a - b), [0, 200, 400, 600, 800, 1000]);
});
