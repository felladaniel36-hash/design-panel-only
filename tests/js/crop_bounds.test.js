// Step 21 (R4 + R10): single source of truth for post-crop chrome bounds.
// The math must mirror VectorShapeItem's clipper exactly so the outline,
// grips and crop frame can never disagree with the paint.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'

const here = dirname(fileURLToPath(import.meta.url))
const src = readFileSync(join(here, '..', '..', 'design_editor', 'crop_bounds.js'), 'utf8')
const CropBounds = new Function(`${src}
return { visibleRect: visibleRect, outlineRect: outlineRect }`)()

// Pill geometry used throughout: 100 x 40 box, rounded path (ink == box).
const pill = { kind: 'Path', crop: 0, clipL: 0, clipT: 0, clipR: 0, clipB: 0 }
const W = 100
const H = 40

test('uncropped node returns the full box (byte-identical chrome)', () => {
  const v = CropBounds.visibleRect(pill, W, H)
  assert.deepEqual(v, { l: 0, t: 0, r: 100, b: 40 })
  const o = CropBounds.outlineRect({ x: 0, y: 0, width: W, height: H }, pill, W, H)
  assert.deepEqual(o, { l: 0, t: 0, r: 100, b: 40 })
})

test('cropped pill visibleRect equals the exact clip rectangle', () => {
  // Mirrors VectorShapeItem: inset = min(w,h)*crop/100 (crop 0 here),
  // l = inset + clipL*w, t = inset + clipT*h, r = w - (inset + clipR*w)...
  const node = { ...pill, clipL: 0.15, clipT: 0.2, clipR: 0, clipB: 0 }
  const v = CropBounds.visibleRect(node, W, H)
  assert.deepEqual(v, { l: 15, t: 8, r: 100, b: 40 })
})

test('crop inset (rounded crop border) is applied like the paint clipper', () => {
  const node = { ...pill, crop: 10, clipL: 0, clipT: 0, clipR: 0, clipB: 0 }
  const inset = Math.min(W, H) * 10 / 100 // 4
  const v = CropBounds.visibleRect(node, W, H)
  assert.deepEqual(v, { l: inset, t: inset, r: W - inset, b: H - inset })
})

test('R10: outline of a cropped rounded pill is exactly the crop rect (no corner deviation)', () => {
  // The rounded-left pill: ink is the path bbox (the full box); the outline
  // must collapse to the crop rectangle — the top-left corner is the crop
  // corner, NOT the path's rounded corner.
  const node = { ...pill, clipL: 0.15, clipT: 0.2, clipR: 0, clipB: 0 }
  const ink = { x: 0, y: 0, width: W, height: H }
  const o = CropBounds.outlineRect(ink, node, W, H)
  assert.deepEqual(o, { l: 15, t: 8, r: 100, b: 40 })
  // bbox of the outline == crop rect exactly (pure test: no deviation)
  assert.equal(o.l, 15)
  assert.equal(o.t, 8)
  assert.equal(o.r, W - 0)
  assert.equal(o.b, H - 0)
})

test('outline input smaller than the crop rect is preserved (intersection)', () => {
  const node = { ...pill, clipL: 0.1, clipT: 0, clipR: 0.1, clipB: 0 }
  const ink = { x: 20, y: 5, width: 50, height: 30 }
  const o = CropBounds.outlineRect(ink, node, W, H)
  // visible = [10..90] x [0..40]; ink = [20..70] x [5..35] -> ink wins
  assert.deepEqual(o, { l: 20, t: 5, r: 70, b: 35 })
})

test('Text / Icon / Design Section always return the full box (they ignore clip fields)', () => {
  const text = { kind: 'Text', clipL: 0.5, clipT: 0.5, clipR: 0.5, clipB: 0.5 }
  assert.deepEqual(CropBounds.visibleRect(text, W, H), { l: 0, t: 0, r: 100, b: 40 })
  const icon = { kind: 'Icon', crop: 50 }
  assert.deepEqual(CropBounds.visibleRect(icon, W, H), { l: 0, t: 0, r: 100, b: 40 })
  const section = { kind: 'Design Section', clipL: 0.9 }
  assert.deepEqual(CropBounds.visibleRect(section, W, H), { l: 0, t: 0, r: 100, b: 40 })
})

test('degenerate clip never yields negative extents', () => {
  const node = { ...pill, clipL: 0.8, clipR: 0.8 }
  const v = CropBounds.visibleRect(node, W, H)
  assert.ok(v.r >= v.l)
  assert.ok(v.b >= v.t)
  const o = CropBounds.outlineRect({ x: 0, y: 0, width: W, height: H }, node, W, H)
  assert.ok(o.r >= o.l)
  assert.ok(o.b >= o.t)
})

test('crop_bounds exposes exactly the two chrome entry points', () => {
  assert.deepEqual(Object.keys(CropBounds).sort(), ['outlineRect', 'visibleRect'])
})

// Step 38c (T8): Out mode — chrome hugs the full box (D2); In unchanged.
test('Out mode ignores clip fields and returns the full box (D2)', () => {
  const out = { ...pill, cropMode: 'Out', clipL: 0.15, clipT: 0.2, clipR: 0.1, clipB: 0.1, crop: 10 }
  assert.deepEqual(CropBounds.visibleRect(out, W, H), { l: 0, t: 0, r: 100, b: 40 })
})

test('Out mode outline hugs the full node box (handles never dip into the hole)', () => {
  const out = { ...pill, cropMode: 'Out', clipL: 0.3, clipT: 0.3, clipR: 0.3, clipB: 0.3 }
  const o = CropBounds.outlineRect({ x: 0, y: 0, width: W, height: H }, out, W, H)
  assert.deepEqual(o, { l: 0, t: 0, r: 100, b: 40 })
})

test('In-mode nodes (cropMode "In") still crop exactly as before', () => {
  const inNode = { ...pill, cropMode: 'In', clipL: 0.15, clipT: 0.2, clipR: 0, clipB: 0 }
  assert.deepEqual(CropBounds.visibleRect(inNode, W, H), { l: 15, t: 8, r: 100, b: 40 })
})
