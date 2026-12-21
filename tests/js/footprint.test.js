// Step 18 (R5): rotation-aware footprint math — design_editor/footprint.js.
// The drag site composes Footprint.visualBox with the real Drawing.place from
// canvas.js (value shifted by the origin offset), so these tests exercise the
// exact production expression: place(origin+dx+fp.dx, fp.vw, guides)-fp.dx-origin.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('footprint.js');
const canvas = loadQmlLib('canvas.js');
const close = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) <= eps, `${a} !~ ${b}`);

// Production drag expression for one axis (Panel.qml Select moving branch).
const dragStep = (origin, delta, fp, keyO, keyV, guides) =>
  canvas.place(origin + delta + fp[keyO], fp[keyV], guides) - fp[keyO] - origin;

test('halfExtents: θ=0 is the axis-aligned box (byte-identical bounds)', () => {
  const e = g.halfExtents(0.3, 0.1, 0);
  close(e.hw, 0.15);
  close(e.hh, 0.05);
});

test('visualBox: θ=0 → dx=dy=0, vw=w, vh=h (old drag expression unchanged)', () => {
  const b = g.visualBox(0.3, 0.1, 0);
  assert.strictEqual(b.dx, 0);
  assert.strictEqual(b.dy, 0);
  assert.strictEqual(b.vw, 0.3);
  assert.strictEqual(b.vh, 0.1);
  // Composed drag equals the old Drawing.place(origin+dx, w, guides)-origin.
  const guides = [0, 0.25, 0.5, 0.75, 1];
  for (const [o, d] of [[0.05, 0.2], [0.6, -0.3], [0.4, 1.5]]) {
    close(dragStep(o, d, b, 'dx', 'vw', guides), canvas.place(o + d, 0.3, guides) - o);
  }
});

test('90°: extents swap to (h, w) — full extent in both axes', () => {
  const b = g.visualBox(0.3, 0.1, 90);
  close(b.vw, 0.1);   // visual width is the stored height
  close(b.vh, 0.3);   // visual height is the stored width
  close(b.dx, 0.1);   // visual top-left sits 0.1 right of the stored origin
  close(b.dy, -0.1);  // and 0.1 above it
  const guides = [0, 1];
  // Rightward drag: the visual right edge reaches exactly 1.0 (the old math
  // stopped at 0.9 because it reserved the unrotated 0.3 width).
  const o = 0.05, step = dragStep(o, 5, b, 'dx', 'vw', guides);
  close(o + step + b.dx + b.vw, 1.0);
  // Leftward drag: the visual left edge reaches exactly 0.0.
  const stepBack = dragStep(o + step, -5, b, 'dx', 'vw', guides);
  close(o + step + stepBack + b.dx, 0.0);
  // Vertical: visual bottom reaches exactly 1.0, then back to top 0.0.
  const oy = 0.05, down = dragStep(oy, 5, b, 'dy', 'vh', guides);
  close(oy + down + b.dy + b.vh, 1.0);
  const up = dragStep(oy + down, -5, b, 'dy', 'vh', guides);
  close(oy + down + up + b.dy, 0.0);
});

test('45°: diagonal extent (|w·cos|+|h·sin|) on both axes', () => {
  const b = g.visualBox(0.3, 0.1, 45);
  const d = (0.3 + 0.1) / Math.SQRT2;
  close(b.vw, d);
  close(b.vh, d);
});

test('boxExtent: θ=0 equals the old s…s+size bounds (template clamp identity)', () => {
  const e = g.boxExtent(0.85, 0.2, 0.3, 0.1, 0);
  close(e.xLo, 0.85);
  close(e.xHi, 0.85 + 0.3);
  close(e.yLo, 0.2);
  close(e.yHi, 0.2 + 0.1);
});

test('boxExtent: 90° template node clamps at its true footprint edges', () => {
  const e = g.boxExtent(0.85, 0.2, 0.3, 0.1, 90);
  // Visual box [0.95, 1.05] × [0.1, 0.4] — swapped extents about the center.
  close(e.xLo, 0.95); close(e.xHi, 1.05);
  close(e.yLo, 0.1);  close(e.yHi, 0.4);
  // Clamp range lets the visual box reach exactly the page edges [0, 1].
  const dxMax = 1 - e.xHi, dxMin = 0 - e.xLo;
  close(e.xHi + dxMax, 1.0);
  close(e.xLo + dxMin, 0.0);
});
