// Characterization tests for design_editor/canvas.js (Step 10).
// vm-realm objects are JSON round-tripped before structural comparison.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('canvas.js');
const plain = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

test('grid: 1440 desktop gets 12 cols and gutter clamped to 32', () => {
  const r = g.grid(false, undefined, 1440);
  assert.strictEqual(r.cols, 12);
  assert.strictEqual(r.gutter, 32); // clamp(12 + 0.015*1440 = 33.6, 16, 32)
  assert.strictEqual(r.unit, 4);
  assert.strictEqual(r.w, 1440);
});

test('grid: 800 -> 8 cols, 500 -> 4 cols', () => {
  assert.strictEqual(g.grid(false, undefined, 800).cols, 8);
  assert.strictEqual(g.grid(false, undefined, 500).cols, 4);
  assert.strictEqual(g.grid(false, undefined, 800).gutter, 24); // 12 + 0.015*800
});

test('grid: x has cols*2 monotonic values in (0,1); y[0] is pad/h', () => {
  const r = g.grid(false, undefined, 1440);
  assert.strictEqual(r.x.length, r.cols * 2);
  for (let i = 1; i < r.x.length; i++) assert.ok(r.x[i] > r.x[i - 1], 'x increasing');
  for (const v of r.x) assert.ok(v > 0 && v < 1, `x ${v} in (0,1)`);
  assert.strictEqual(r.y[0], 32 / 810); // pad = ceil(32/4)*4 = 32, h = 810
});

test('screen: desktop centers the frame with y=62 and w <= width-24', () => {
  const r = g.screen(1920, 1080, 'Desktop');
  assert.strictEqual(r.mobile, false);
  assert.strictEqual(r.y, 62);
  assert.ok(r.w <= 1920 - 24);
  assert.strictEqual(r.x, Math.floor((1920 - r.w) / 2));
  assert.strictEqual(r.x, 80); // floor((1920 - 989*1440/810)/2)
  assert.ok(r.h > 0 && r.fold > 0);
});

test('screen: frameWidth=390 switches to mobile mode', () => {
  const r = g.screen(800, 600, 'Web', undefined, 390);
  assert.strictEqual(r.mobile, true);
  assert.ok(r.w <= 800 - 24);
  assert.ok(r.w > 0);
});

test('clamp: at, below and above the bounds', () => {
  assert.strictEqual(g.clamp(5, 0, 10), 5);
  assert.strictEqual(g.clamp(-3, 0, 10), 0);
  assert.strictEqual(g.clamp(99, 0, 10), 10);
});

test('nearest and span: closest guides, tie keeps first, same guide walks one step', () => {
  assert.strictEqual(g.nearest(7, [0, 10, 6.5]), 6.5);
  assert.strictEqual(g.nearest(5, [0, 10]), 0); // tie -> first guide wins
  assert.deepStrictEqual(plain(g.span(9, 1, [0, 5, 10])), [0, 10]);
  // both ends snap to 5 -> walk one guide forward (direction = end >= start)
  assert.deepStrictEqual(plain(g.span(4.9, 5.1, [0, 5, 10])), [5, 5]);
});

test('place: nearest edge placement clamped into [low, high-size]', () => {
  assert.strictEqual(g.place(95, 10, [0, 100]), 90); // high - size
  assert.strictEqual(g.place(5, 10, [0, 100]), 0);   // low
});

test('smartSnap: best start/center/end alignment within tolerance', () => {
  // origin 10, size 20 -> sample points 10, 20, 30; guide 30 aligns with the end exactly
  assert.deepStrictEqual(plain(g.smartSnap(10, 20, [0, 30, 100], 5)), { delta: 0, guide: 30 });
  // origin 0, size 10 -> samples 0, 5, 10; end 10 vs guide 9 -> delta -1 (best within 5)
  assert.deepStrictEqual(plain(g.smartSnap(0, 10, [9, 50], 5)), { delta: -1, guide: 9 });
});
