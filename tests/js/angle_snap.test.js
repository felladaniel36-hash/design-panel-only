// R9 (Step 20): Pen 45-degree angle constraint — angleSnap.
const test = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('angle_snap.js');

function snap(x, y, bx, by, enabled, w, h) {
  return g.angleSnap(x, y, bx, by, w === undefined ? 1000 : w,
                     h === undefined ? 1000 : h, Math.PI / 4, enabled);
}
// Screen-space angle (degrees) and length (px) of base -> point.
function deg(x, y, bx, by) {
  return Math.atan2((y - by) * 1000, (x - bx) * 1000) * 180 / Math.PI;
}
function len(x, y, bx, by) {
  return Math.hypot((x - bx) * 1000, (y - by) * 1000);
}
// Candidate at `angleDeg` with screen length `L` from base.
function pointAt(bx, by, angleDeg, L) {
  const a = angleDeg * Math.PI / 180;
  return [bx + L * Math.cos(a) / 1000, by + L * Math.sin(a) / 1000];
}

test('exact 0 degrees stays put', () => {
  const out = snap(0.3, 0.5, 0.1, 0.5, true);
  assert.equal(out[0], 0.3);  // on-grid input returned untouched
  assert.equal(out[1], 0.5);
});

test('exact 45 degrees stays put', () => {
  const out = snap(0.3, 0.3, 0.1, 0.1, true);
  assert.equal(out[0], 0.3);
  assert.equal(out[1], 0.3);
});

test('exact 90 degrees stays put', () => {
  const out = snap(0.5, 0.3, 0.5, 0.1, true);
  assert.equal(out[0], 0.5);
  assert.equal(out[1], 0.3);
});

test('44 degrees snaps to 45, length preserved', () => {
  const [bx, by, L] = [0.4, 0.4, 100];
  const [x, y] = pointAt(bx, by, 44, L);
  const out = snap(x, y, bx, by, true);
  assert.ok(Math.abs(deg(out[0], out[1], bx, by) - 45) < 1e-9,
            `got ${deg(out[0], out[1], bx, by)}`);
  assert.ok(Math.abs(len(out[0], out[1], bx, by) - L) < 1e-9);
});

test('46 degrees snaps to 45, length preserved', () => {
  const [bx, by, L] = [0.4, 0.4, 100];
  const [x, y] = pointAt(bx, by, 46, L);
  const out = snap(x, y, bx, by, true);
  assert.ok(Math.abs(deg(out[0], out[1], bx, by) - 45) < 1e-9);
  assert.ok(Math.abs(len(out[0], out[1], bx, by) - L) < 1e-9);
});

test('134 degrees snaps to 135, length preserved', () => {
  const [bx, by, L] = [0.4, 0.4, 100];
  const [x, y] = pointAt(bx, by, 134, L);
  const out = snap(x, y, bx, by, true);
  assert.ok(Math.abs(deg(out[0], out[1], bx, by) - 135) < 1e-9,
            `got ${deg(out[0], out[1], bx, by)}`);
  assert.ok(Math.abs(len(out[0], out[1], bx, by) - L) < 1e-9);
});

test('no-Shift path returns the input unchanged', () => {
  const [x, y] = pointAt(0.4, 0.4, 44, 100);
  const out = snap(x, y, 0.4, 0.4, false);
  assert.equal(out[0], x);
  assert.equal(out[1], y);
});

test('zero-length segment returns the input unchanged', () => {
  const out = snap(0.2, 0.2, 0.2, 0.2, true);
  assert.equal(out[0], 0.2);
  assert.equal(out[1], 0.2);
});
