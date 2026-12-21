// Characterization tests for design_editor/vector.js (Step 10).
// Objects built inside the vm realm have different prototypes, so structural
// assertions go through plain() (JSON round-trip) to land in this realm.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const g = loadQmlLib('vector.js');
const plain = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));

test('read: o.vector JSON wins verbatim', () => {
  const raw = { closed: true, nodes: [{ x: 0.25, y: 0.75, type: 'smooth', incoming: { x: 0.1, y: 0.7 }, outgoing: null }] };
  const v = g.read({ vector: JSON.stringify(raw) });
  assert.deepStrictEqual(plain(v), raw);
});

test('read: points [x,y,dx,dy] become symmetrical nodes', () => {
  const v = g.read({ points: '[[10,20,3,4]]' });
  assert.strictEqual(v.closed, false);
  assert.strictEqual(v.nodes.length, 1);
  const n = plain(v.nodes[0]);
  assert.strictEqual(n.x, 10);
  assert.strictEqual(n.y, 20);
  assert.deepStrictEqual(n.incoming, { x: 7, y: 16 });   // (x-dx, y-dy)
  assert.deepStrictEqual(n.outgoing, { x: 13, y: 24 });  // (x+dx, y+dy)
  assert.strictEqual(n.type, 'symmetrical');
});

test('read: zero dx/dy yields a corner node with null handles', () => {
  const n = plain(g.read({ points: '[[5,6]]' }).nodes[0]);
  assert.strictEqual(n.type, 'corner');
  assert.strictEqual(n.incoming, null);
  assert.strictEqual(n.outgoing, null);
});

test('read: missing points yields {closed:false, nodes:[]}', () => {
  assert.deepStrictEqual(plain(g.read({})), { closed: false, nodes: [] });
});

test('commands: closed triangle starts M, ends Z, contains L', () => {
  const v = { closed: true, nodes: [g.node(0, 0), g.node(10, 0), g.node(0, 10)] };
  const ops = plain(g.commands(v));
  assert.deepStrictEqual(ops[0], ['M', 0, 0]);
  assert.deepStrictEqual(ops[ops.length - 1], ['Z']);
  assert.ok(ops.some((op) => op[0] === 'L'));
  assert.strictEqual(ops.length, 5); // M + 3 L + Z
});

test('commands: open path has no Z', () => {
  const v = { closed: false, nodes: [g.node(0, 0), g.node(10, 0), g.node(10, 10)] };
  const ops = plain(g.commands(v));
  assert.ok(!ops.some((op) => op[0] === 'Z'));
  assert.deepStrictEqual(ops[0], ['M', 0, 0]);
  assert.strictEqual(ops.length, 3); // M + 2 L
});

test('handle: moving a symmetrical incoming scales outgoing to the same length', () => {
  const n = g.node(10, 10, 8, 10, 12, 10, 'symmetrical'); // both handles length 2
  g.handle(n, 'incoming', 10, 7, false);                   // drag to length 3
  assert.deepStrictEqual(plain(n.incoming), { x: 10, y: 7 });
  assert.deepStrictEqual(plain(n.outgoing), { x: 10, y: 13 }); // opposite, length 3
  assert.strictEqual(n.type, 'symmetrical');
});

test('handle: independent drag makes the node a corner', () => {
  const n = g.node(0, 0, -1, 0, 1, 0, 'symmetrical');
  g.handle(n, 'incoming', 0, -2, true);
  assert.strictEqual(n.type, 'corner');
  assert.deepStrictEqual(plain(n.incoming), { x: 0, y: -2 });
  assert.deepStrictEqual(plain(n.outgoing), { x: 1, y: 0 }); // untouched
});

test('bounds: straight line and corner square, empty returns null', () => {
  const line = { closed: false, nodes: [g.node(0, 0), g.node(10, 0)] };
  assert.deepStrictEqual(plain(g.bounds(line)), { l: 0, t: 0, r: 10, b: 0 });
  const square = { closed: true, nodes: [g.node(0, 0), g.node(10, 0), g.node(10, 10), g.node(0, 10)] };
  assert.deepStrictEqual(plain(g.bounds(square)), { l: 0, t: 0, r: 10, b: 10 });
  assert.strictEqual(g.bounds({ closed: false, nodes: [] }), null);
});

test('fitBox: recenters a unit-scale path into the object box; identity fit is null', () => {
  const fit = g.fitBox({ kind: 'Path', points: '[[0,0],[10,0],[10,10],[0,10]]', sx: 100, sy: 50, sw: 2, sh: 2 });
  assert.strictEqual(fit.sx, 100);
  assert.strictEqual(fit.sy, 50);
  assert.strictEqual(fit.sw, 20);
  assert.strictEqual(fit.sh, 20);
  assert.strictEqual(fit.closed, false);
  const vec = JSON.parse(fit.vector);
  assert.strictEqual(vec.nodes.length, 4);
  assert.deepStrictEqual(plain(vec.nodes[2]), { x: 1, y: 1, incoming: null, outgoing: null, type: 'corner' });
  // Already unit-scaled with sw=sh=1: nothing to move.
  assert.strictEqual(g.fitBox({ kind: 'Path', points: '[[0,0],[1,0],[1,1]]', sx: 0, sy: 0, sw: 1, sh: 1 }), null);
});
