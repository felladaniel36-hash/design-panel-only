// R7 (Step 20): polygon side notches — the JS half of the dual-path contract.
const test = require('node:test');
const assert = require('node:assert/strict');
const { loadQmlLib } = require('./qmlib');

const V = loadQmlLib('vector.js');

function plain(sides, notches) {
  const o = { kind: 'Polygon', sides: sides };
  if (notches !== undefined) o.notches = notches;
  return V.convert(o, 100, 100);
}
function stringify(v) { return JSON.stringify(v); }
function plainArr(a) { return JSON.parse(JSON.stringify(a)); }

test('all-zero notches are byte-identical to no notches', () => {
  assert.equal(stringify(plain(6, '[0,0,0,0,0,0]')), stringify(plain(6)));
  assert.equal(stringify(plain(5, '[]')), stringify(plain(5)));
  assert.equal(stringify(plain(24, '[' + Array(24).fill(0).join(',') + ']')),
               stringify(plain(24)));
});

test('one positive notch inserts exactly one indented vertex', () => {
  const v = plain(6, '[0.3,0,0,0,0,0]');
  assert.equal(v.nodes.length, 7);
  const base = plain(6).nodes;
  // inserted vertex = edge-0 midpoint pulled 0.3 toward the center (0.5, 0.5)
  const mx = (base[0].x + base[1].x) / 2;
  const my = (base[0].y + base[1].y) / 2;
  const expect = [mx + (0.5 - mx) * 0.3, my + (0.5 - my) * 0.3];
  assert.ok(Math.abs(v.nodes[1].x - expect[0]) < 1e-12);
  assert.ok(Math.abs(v.nodes[1].y - expect[1]) < 1e-12);
  // untouched edges keep their original vertices in place
  for (let i = 2; i < 7; i++) assert.equal(v.nodes[i].x, base[i - 1].x);
});

test('readNotches clamps to [0, 0.45] and tolerates bad input', () => {
  assert.deepEqual(plainArr(V.readNotches({ notches: '[0.9,-1,0.2]' })),
                   [0.45, 0, 0.2]);
  assert.deepEqual(plainArr(V.readNotches({ notches: 'garbage' })), []);
  assert.deepEqual(plainArr(V.readNotches({})), []);
  assert.deepEqual(plainArr(V.readNotches({ notches: '{"a":1}' })), []);
});

test('polygonMidpoints returns one midpoint per edge', () => {
  const m = plainArr(V.polygonMidpoints({ sides: 5 }));
  assert.equal(m.length, 5);
  const base = plain(5).nodes;
  for (let e = 0; e < 5; e++) {
    const next = base[(e + 1) % 5];
    assert.ok(Math.abs(m[e][0] - (base[e].x + next.x) / 2) < 1e-12);
    assert.ok(Math.abs(m[e][1] - (base[e].y + next.y) / 2) < 1e-12);
  }
});

test('polygonHandles: zero notch sits on the midpoint, positive pulls inward', () => {
  const mid = plainArr(V.polygonMidpoints({ sides: 6, notches: '' }));
  const zero = plainArr(V.polygonHandles({ sides: 6, notches: '[0,0,0,0,0,0]' }));
  assert.deepEqual(zero, mid);
  const notched = plainArr(V.polygonHandles({ sides: 6, notches: '[0.45,0,0,0,0,0]' }));
  // edge 0 handle moved from the midpoint exactly 45% toward the center
  const expect = [mid[0][0] + (0.5 - mid[0][0]) * 0.45,
                  mid[0][1] + (0.5 - mid[0][1]) * 0.45];
  assert.ok(Math.abs(notched[0][0] - expect[0]) < 1e-12);
  assert.ok(Math.abs(notched[0][1] - expect[1]) < 1e-12);
  // closer to the center than the raw midpoint
  const d0 = Math.hypot(notched[0][0] - 0.5, notched[0][1] - 0.5);
  const d1 = Math.hypot(mid[0][0] - 0.5, mid[0][1] - 0.5);
  assert.ok(d0 < d1);
  // other edges untouched
  assert.deepEqual(notched.slice(1), mid.slice(1));
});
