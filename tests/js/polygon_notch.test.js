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

// Step-25 owner override: Step 20's conservative 0.45 read-clamp is
// superseded by the no-hard-stop spec — readNotches clamps to [0, 0.99] so
// stored == rendered everywhere and the grip rides the rendered geometry.
test('readNotches clamps to [0, 0.99] and tolerates bad input', () => {
  assert.deepEqual(plainArr(V.readNotches({ notches: '[0.9,-1,0.2]' })),
                   [0.9, 0, 0.2]);
  assert.deepEqual(plainArr(V.readNotches({ notches: '[2]' })), [0.99]);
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

// Fix 0 (Step 25): the grip (Panel.qml: mid + (center - mid) * notchT, with
// notchT = the stored max entry) must sit exactly on the rendered notch
// vertex at every t the drag can produce — no more 0.45 render ceiling.
test('grip position == rendered notch vertex at t = 0.5 / 0.7 / 0.95', () => {
  for (const t of [0.5, 0.7, 0.95]) {
    const notches = `[${t},0,0,0,0,0]`;
    const mid = plainArr(V.polygonMidpoints({ sides: 6, notches: '' }));
    // grip formula from Panel.qml notchGrip (unit space, center = 0.5,0.5)
    const grip = [mid[0][0] + (0.5 - mid[0][0]) * t,
                  mid[0][1] + (0.5 - mid[0][1]) * t];
    // rendered handle (polygonHandles) and rendered vertex (convert) agree
    const handle = plainArr(V.polygonHandles({ sides: 6, notches }))[0];
    assert.ok(Math.abs(handle[0] - grip[0]) < 1e-12, `t=${t} handle x`);
    assert.ok(Math.abs(handle[1] - grip[1]) < 1e-12, `t=${t} handle y`);
    const rendered = plain(6, notches).nodes[1];
    assert.ok(Math.abs(rendered.x - grip[0]) < 1e-12, `t=${t} render x`);
    assert.ok(Math.abs(rendered.y - grip[1]) < 1e-12, `t=${t} render y`);
  }
});
