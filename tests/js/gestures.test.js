// Characterization tests for design_editor/gestures.js (Step 10).
// vm-realm objects are JSON round-tripped before structural comparison.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('gestures.js');
const plain = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

test('box: plain drag (0,0) -> (10,10)', () => {
  assert.deepStrictEqual(plain(g.box(0, 0, 10, 10, 1, 1, false, false)), { sx: 0, sy: 0, sw: 10, sh: 10 });
});

test('box: reverse drag (10,10) -> (0,0) yields the same box', () => {
  assert.deepStrictEqual(plain(g.box(10, 10, 0, 0, 1, 1, false, false)), { sx: 0, sy: 0, sw: 10, sh: 10 });
});

test('box: center drag keeps origin at x-|dx| and doubles the size', () => {
  // x=5, dx=10 -> sx = 5-10, sw = 2*10; dy=0 -> sh floors at .001
  assert.deepStrictEqual(plain(g.box(5, 5, 15, 5, 1, 1, true, false)), { sx: -5, sy: 5, sw: 20, sh: 0.001 });
});

test('box: zero-size drag floors sw/sh at .001', () => {
  assert.deepStrictEqual(plain(g.box(3, 4, 3, 4, 1, 1, false, false)), { sx: 3, sy: 4, sw: 0.001, sh: 0.001 });
});

test('box: square drag scales by the source aspect formula', () => {
  // edge = max(|dx|*w, |dy|*h) = max(10*2, 5*1) = 20 -> dx = 20/2 = 10, dy = 20/1 = 20
  assert.deepStrictEqual(plain(g.box(0, 0, 10, 5, 2, 1, false, true)), { sx: 0, sy: 0, sw: 10, sh: 20 });
});

test('distance: perpendicular foot and projection beyond endpoints', () => {
  assert.strictEqual(g.distance([5, 1], [0, 0], [10, 0]), 1);   // perpendicular foot
  assert.strictEqual(g.distance([15, 0], [0, 0], [10, 0]), 5);   // past b -> |p-b|
  assert.strictEqual(g.distance([-3, 0], [0, 0], [10, 0]), 3);   // before a -> |p-a|
});

test('contains: ray-cast square interior/outside/on-edge', () => {
  const poly = g.rectPolygon({ sx: 0, sy: 0, sw: 10, sh: 10 });
  assert.strictEqual(g.contains(poly, [5, 5]), true);    // interior
  assert.strictEqual(g.contains(poly, [20, 20]), false); // outside
  assert.strictEqual(g.contains(poly, [0, 5]), true);    // on edge (onEdge short-circuit)
  assert.strictEqual(g.contains(poly, [10, 10]), true);  // corner
});

test('simplify: collinear points collapse, short inputs unchanged', () => {
  const collinear = [[0, 0], [5, 0], [10, 0]];
  assert.deepStrictEqual(plain(g.simplify(collinear, 1)), [[0, 0], [10, 0]]);
  const two = [[0, 0], [10, 0]];
  assert.strictEqual(g.simplify(two, 1), two); // length < 3 returned as-is
  const bent = [[0, 0], [5, 5], [10, 0]];
  assert.deepStrictEqual(plain(g.simplify(bent, 0.5)), bent); // deviation 5 > eps keeps it
});

test('path: normalized points in [0,1] and box matches extremes', () => {
  const r = g.path([[100, 200], [300, 250], [300, 200]], false);
  assert.strictEqual(r.sx, 100);
  assert.strictEqual(r.sy, 200);
  assert.strictEqual(r.sw, 200);
  assert.strictEqual(r.sh, 50);
  assert.strictEqual(r.closed, false);
  const pts = JSON.parse(r.points);
  assert.strictEqual(pts.length, 3);
  for (const p of pts) for (const c of p) assert.ok(c >= 0 && c <= 1, `coord ${c} in [0,1]`);
  assert.deepStrictEqual(pts, [[0, 0, 0, 0], [1, 1, 0, 0], [1, 0, 0, 0]]);
});
