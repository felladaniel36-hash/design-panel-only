// Step 25 (B4): notch drag soft limit — 1:1 to 0.95, 0.1x resistance to the
// 0.99 geometric max, floor 0 outward. Pure math, no hard stop.
const test = require('node:test');
const assert = require('node:assert');
const { loadQmlLib } = require('./qmlib');

const V = loadQmlLib('vector.js');

test('notchDragT: 1:1 follow through the whole [0, 0.95] zone', () => {
  assert.strictEqual(V.notchDragT(0), 0);
  assert.strictEqual(V.notchDragT(0.3), 0.3);
  assert.strictEqual(V.notchDragT(0.45), 0.45);
  assert.strictEqual(V.notchDragT(0.95), 0.95);
});

test('notchDragT: resistance zone runs at 0.1x rate up to the 0.99 cap', () => {
  // 0.95 + (1.0 - 0.95) * 0.1 = 0.955
  assert.strictEqual(V.notchDragT(1.0), 0.955);
  // 0.95 + (1.2 - 0.95) * 0.1 = 0.975
  assert.strictEqual(V.notchDragT(1.2), 0.975);
  // raw = 1.35 reaches exactly 0.99
  assert.strictEqual(V.notchDragT(1.35), 0.99);
  // beyond the geometric max it pins — never dead-ends, never overshoots
  assert.strictEqual(V.notchDragT(2.5), 0.99);
  assert.strictEqual(V.notchDragT(50), 0.99);
});

test('notchDragT: outward floors at 0, garbage reads as 0', () => {
  assert.strictEqual(V.notchDragT(-0.2), 0);
  assert.strictEqual(V.notchDragT(-10), 0);
  assert.strictEqual(V.notchDragT(NaN), 0);
  assert.strictEqual(V.notchDragT(Infinity), 0);
  assert.strictEqual(V.notchDragT(undefined), 0);
});
