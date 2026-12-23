# QA Retest Checklist — Tools Phase (R1–R10)

One entry per report from `docs/qa_tools_diagnosis.md`: what was fixed, the QA
retest steps from that step's report, pass criteria, and the fixing commit.
The phase runs commit-only (never pushed). Run the battery first; retest only
on a green battery.

## Battery (expected counts: 389 / 71 / silent / 124)

```bash
python -m pyflakes design_editor tests scripts     # expect: silent, exit 0
python -m pytest tests/                            # expect: 389 passed
node --test tests/js/                              # expect: 71 pass, 0 fail
timeout 10 env QT_QPA_PLATFORM=offscreen ./start.sh > /tmp/start.log 2>&1; echo $?
                                                   # expect: 124, no QML errors/warnings in /tmp/start.log
git diff --stat && git status --short              # expect: in-scope files only, no golden/fixture changes
```

---

## R1 — EditorMenuBar vs quickBar (anchors/z-order)

- **Fixed in:** `907d0a7` (Step 17)
- **What was fixed:** the header's one unanchored link — the menu bar is now
  anchored to the top with natural height and the quick bar anchors below it,
  so the two header rows stack instead of overlapping.
- **Retest:**
  1. Launch → two clean header rows: menu row on top, quick bar directly
     beneath, no overlap or misalignment at any window width.
  2. Open the File menu → popup opens below the bar (never through the quick
     bar).
  3. View menu → toggle navigation off, then on → menu bar and quick bar
     collapse and restore together.
  4. Resize the window (width and height) → rows stay anchored: no gap, no
     overlap, no clipping of menu items.
- **Pass criteria:** no row overlap at any size; File menu drops below the
  bar; navigation toggle collapses both rows together;
  `test_layout_guards.py::test_r1_menu_bar_is_anchored_top_with_natural_height`
  and `::test_r1_quick_bar_anchors_below_the_menu_bar` green; smoke warning
  gate green.

## R2 — Toolbox overflow / pagination

- **Fixed in:** `907d0a7` (Step 17)
- **What was fixed:** tool rail gained arrow pagination
  (`toolrail_pager.js`, `toolRailPageUp`/`toolRailPageDown`) so every family
  row is reachable on short windows instead of wheel-only overflow.
- **Retest:**
  1. Shrink the window height until the rail overflows → up/down arrows are
     visible at the rail edge.
  2. Click down → rows page; the last family row (`[Zoom, Hand]`) is
     reachable by click alone, no wheel needed.
  3. First page: up arrow inert/hidden; last page: down arrow inert/hidden.
  4. Open a family flyout while paged → flyout opens correctly.
  5. Grow the window again → pagination resets to page 0 with all rows
     visible.
- **Pass criteria:** all five family rows reachable via arrows without the
  wheel; arrows respect page bounds; flyouts unaffected;
  `test_layout_guards.py::test_r2_toolbox_has_pagination_state_and_edge_arrows`
  green; startup warning-free.

## R3 — `templatesOpen:true` at startup

- **Fixed in:** `0e702a2` (Step 16)
- **What was fixed:** `templatesOpen` now defaults to `false` — the Templates
  dock no longer sits open over the canvas at startup.
- **Retest:**
  1. Fresh launch → Templates dock closed; canvas and toolbars undisturbed.
  2. Click the Templates button → dock opens; close it via its close button →
     closes; repeat a few times → no stuck state.
  3. Reload/open a project → dock still starts closed.
- **Pass criteria:** dock hidden at startup and toggleable both ways;
  `test_tool_removal.py::test_templates_open_defaults_false` green; smoke
  warning gate green.

## R4 — VectorShapeItem stroke/fill (black flood / lost outline)

- **Fixed in:** `9c92ca7` (Step 21)
- **What was fixed:** paint was proven zoom-invariant (every zoom-path
  candidate eliminated by probe) — the "black" is dark fill data rendering
  and the lost outline/flip-flop impression was stale pre-crop chrome, now
  fed by the single-source `crop_bounds.js` bounds.
- **Retest:**
  1. Add a pill (Pen path), Shape tool → Inspector: fill Solid, dark tint
     (or default) → zoom in → fill renders as its data color — not a black
     flood of the whole silhouette; the blue dashed selection silhouette
     hugs the *visible* (cropped) shape.
  2. Repeat with other tools (Select, Path, Rectangle) → same result.
  3. Zoom in → out → in repeatedly → no flip-flop; outline stays visible
     and correctly positioned at every zoom.
- **Pass criteria:** fill = data color at all zooms; outline visible and
  hugging the visible silhouette; no flip-flop across repeated zooms;
  `test_r4_r10_chrome.py::test_r4_fill_and_stroke_stable_across_zoom_with_shape_tool`
  (fill/stroke properties + blue pixel paint at zoom 1→6→1 with Shape tool
  active) and `test_step21_guards.py` green.
- **Watch item:** if the fill *still* appears black, record the node's
  fill/tint values before filing anything — data note ⑦: defaults are
  `fill:'Solid'` + tint `#111111`, and Inspector.qml's fill combo sets
  `fill` without a primary tint field. The Inspector tint field is a
  **separate follow-up, not a regression**.

## R5 — Pointer-move clamp / rotation-aware AABB

- **Fixed in:** `b26d212` (Step 18)
- **What was fixed:** drag-move and template insertion now clamp by the
  node's true rotated footprint (`footprint.js`) instead of the axis-aligned
  box that let rotated corners escape the page.
- **Retest:**
  1. Rotate a rectangle ~45° → drag it toward each canvas edge → it stops
     with its true corners inside the page (the old AABB let a corner cut
     through the edge).
  2. Hold Alt while dragging → free-drag bypass still works (modifier
     behavior unchanged).
  3. Insert a template while a rotated node exists → clamp uses the rotated
     extents; the template lands fully on the page.
  4. Unrotated nodes clamp exactly as before (θ=0 identity — no behavior
     change for axis-aligned shapes).
- **Pass criteria:** no rotated corner escapes the page on drag or template
  insert; Alt bypass intact; unrotated behavior byte-identical;
  `tests/js/footprint.test.js` (6) and the R5 tests in
  `test_step18_guards.py` green; smoke green.

## R6 — Pointerup zero-delta acceptance + drag threshold

- **Fixed in:** `b26d212` (Step 18); Text click restored by Step 24
- **What was fixed:** ungated creators (Ellipse, Polygon, …) now create only
  after the 3 px drag threshold is crossed — a plain click leaves no
  degenerate 0.001 node or undo entry; the angled-Rectangle stage-2 tiny
  click no longer sticks. **Wording split (Step 24):** the 3 px threshold
  applies to **shapes only**; **Text click creates text** (auto-width node
  at the point), and a Text drag ≥3 px creates a sized box — both without
  undo-entry anomalies (record only on a persisted finish; an empty
  untyped session discards without recording).
- **Retest:**
  1. Ellipse tool → single click (no drag) → nothing created, no undo entry.
  2. Drag less than the 3 px threshold, release → nothing created.
  3. Drag past the threshold → shape created normally.
  4. Rectangle with a 1 px drag → still rejected (existing min-size guard
     unchanged).
  5. Angled Rectangle: reach stage 2, then tiny-click → the next press works
     (no stuck stage, Escape not required).
  6. **Shapes:** click on empty canvas → nothing created (unchanged).
     **Text:** click on empty canvas → an auto-width text node appears at
     the point (edit session opens); type + switch tool → text persists
     with exactly one undo entry; Text drag ≥3 px → sized box (not
     auto-width); leaving either untyped discards it with **no** undo
     entry.
- **Pass criteria:** shapes: click = no node, threshold crossing creates;
  Text: click creates, drag creates a sized box, undo behaves (one entry
  in, one entry out); no stuck angled stage; R6 tests in
  `test_step18_guards.py` (`…armed_not_fired_on_press`,
  `…only_after_threshold_crossing`, `…spawn_is_threshold_gated` — now also
  boots the behavioral pins — and `…stage2_path_is_unreachable`) plus
  `test_step24_regressions.py::test_text_click_spawns_and_drag_creates_sized_box`
  green; smoke green.

## R7 — Polygon inward midpoint handles + side count

- **Fixed in:** `93df703` (Step 20)
- **What was fixed:** Polygon gains a recorded side-count SpinBox and
  per-edge inward notch midpoint handles — `node.notches` JSON string
  (`""` = all-zero), depth `t∈[0,0.99]` clamped (Step 26 raised the read/render clamp from the
  original 0.45 — grip and rendered geometry agree at every t), handle
  `p_k = m_k + t_k(c − m_k)`, vertex only when `t>0`, zero-notch path
  byte-identical to pre-notch geometry, JS/Python/export parity.
- **Retest:**
  1. Polygon → Shape tool → side-count SpinBox changes the side count (the
     change is recorded in undo).
  2. Selected polygon shows one midpoint handle per edge → drag a handle
     inward → the edge gains a notch (indent toward the center); drag it
     back to the edge → notch removed.
  3. Notches survive save/load and side-count changes (values preserved
     positionally per edge).
  4. Export/IR carries notches only when positive; a zero-notch polygon is
     byte-identical to the pre-notch geometry.
  5. Copy/move a notched node → notches ride along (`copy()` passthrough).
- **Pass criteria:** handle drag matches the documented geometry; side count
  recorded; parity holds across JS/Python/export;
  `tests/js/polygon_notch.test.js` (5), `test_polygon_notch.py` (14), and
  the R7 tests in `test_step20_guards.py` green; goldens unchanged.

## R8 — Virtual Segment Delete activation lag

- **Fixed in:** `a3bbd86` (Step 19)
- **What was fixed:** the VSD scene is prewarmed on activation and cached
  under a full-input-state key (invalidated on any edit) — hover/press query
  the cache instead of rebuilding the whole scene every move; zoom/pan are
  not invalidation triggers.
- **Retest:**
  1. Switch to Virtual Segment Delete → the first hover already answers
     instantly (prewarm on activation).
  2. Sweep the pointer across shapes → smooth, no hitching (cached queries).
  3. Edit any shape (move/add/delete) → the very next hover reflects the
     change (full-state invalidation).
  4. Zoom and pan → cache is *not* invalidated: no rebuild flash, hover
     status stays consistent.
  5. Switch tools away and back → cache dropped on leave, rebuilt once on
     return.
- **Pass criteria:** instant first hover; edits always visible on the next
  hover; zoom/pan never rebuild;
  `tests/js/segment_cache.test.js` (5) and `test_segment_cache_guards.py`
  (4: prewarm, cache-not-rebuild, key coverage, zoom/pan not triggers) green;
  `test_segment_curves` still green; smoke green.

## R9 — Pen Shift 45°/90° snap

- **Fixed in:** `93df703` (Step 20)
- **What was fixed:** Pen point-add with Shift snaps the segment being
  placed to the nearest 45° (Shift+Ctrl → 15°) via shared
  `angle_snap.js` — close-check runs first, the first point is never
  snapped, and the Shift-conflict shortcut surface is pinned unchanged.
- **Retest:**
  1. Pen → place the first point → no snap applies (first point unsnapped).
  2. Hold Shift and move → the preview segment locks to 45° multiples with
     length following the cursor; release Shift → free placement returns.
  3. Shift+Ctrl → 15° steps.
  4. Move back within the 10 px close radius of the first point → the path
     closes (close-check wins over snap).
  5. Exact 0°/45°/90° stay put; 44° → 45° and 46° → 45° with length
     preserved; zero-length segment returns input unchanged.
  6. Conflicts unchanged: Shift+Left/Right/Up/Down/A/Z still perform their
     existing jobs while Pen is active.
- **Pass criteria:** snap geometry as in 5; close precedence as in 4;
  conflict surface exactly the pinned set;
  `tests/js/angle_snap.test.js` (8) and the R9 tests in
  `test_step20_guards.py` (`…consumes_angle_snap`, preview test,
  `…surface_is_only_nudges_and_known_combos`) green; smoke green.

## R10 — Crop overlay bounds vs pre-crop geometry

- **Fixed in:** `9c92ca7` (Step 21)
- **What was fixed:** one single source of truth (`crop_bounds.js`
  `outlineRect`/`visibleRect`, mirroring the paint clipper) now feeds the
  crop frame (`selectionCropBox()` default — no drag needed for a frame),
  the grips, the selection outline and the Shape-tool silhouette, so chrome
  can never disagree with the paint's crop rect; `applyCrop` untouched
  (byte-pinned).
- **Retest:**
  1. Crop tool + a selected (already cropped or fresh) shape → the full
     crop rectangle frame appears **immediately**, before any drag; drag a
     new box → the frame follows `activeBox`; `pendingCrop` still wins while
     applying.
  2. Crop a rounded-left pill → Select tool → the 8 grips, center × and
     thin outline form **one clean rectangle exactly equal to the painted
     crop region** — no rounded-corner bulge, outline and handles cannot
     disagree.
  3. Uncropped shapes → selection chrome identical to before (full box,
     byte-for-byte visually).
  4. Apply a crop → content behavior unchanged (compounding clips, undo
     restores) — chrome-only change.
- **Pass criteria:** frame immediate and selection-derived; outline ==
  grips == paint crop rect; uncropped chrome unchanged; applyCrop content
  behavior unchanged;
  `tests/js/crop_bounds.test.js` (8), `test_step21_guards.py` (10) and
  `test_r4_r10_chrome.py` (4 — the R10 pair must fail on the pre-fix tree)
  green; goldens/fixtures untouched.

## Step 24 — Regression fixes (VSD query slot, Crop selection wipe, Text click)

- **Fixed in:** this commit (Step 24, tools phase)
- **What was fixed:**
  1. **VSD query dead (every hover):** Step 16's knife deletion also removed
     `segments`' own `@Slot(str, str, result=str)` line, leaving knife's
     1-arg `@Slot(str, result=str)` above `def segments(self, scene,
     gesture)` — QML's 2-arg call raised `TypeError: CanvasController
     .segments() missing 1 required positional argument: 'gesture'` on every
     query. Decorator restored (plus a full decorator-arity audit — no other
     mismatch found).
  2. **Crop dead after a Text session:** the empty-Text discard branch of
     `finishTextEdit` reassigned `selectedShape=-1` unconditionally after
     `restore()` (which also wipes the selection), so text-drag → reselect →
     switch to Crop left no selection: no crop frame, crop drag no-op. The
     discard now keeps the user's live selection unless the discarded text
     node is part of it, and never leaves a dangling index.
  3. **Text click:** restored click-to-create (auto-width at the point);
     shapes keep the 3 px drag threshold (see R6 wording split above).
- **QA environment note (pre-existing):** a project whose `mode` is empty
  leaves `layoutMode=""`, which hides the `navigation` ToolBar — and that
  binding gates the **entire** canvas (pointer, menu/quick/property bars,
  toolbox). If *everything* is dead (not just Text/Crop/VSD), check the
  project mode first; this gate is unchanged since `93c6cb4`.
- **Retest (VSD hover-highlight):**
  1. Draw two shapes that **cross each other** (VSD trims segments bounded
     by intersections — a single lone closed shape has no trim candidates
     and correctly previews nothing unless Nodes/between-nodes mode is on).
  2. Pick Virtual Segment Delete → move the cursor onto a crossing edge →
     the trimmed-segment preview path highlights under the cursor with no
     console `TypeError` (pre-fix: every hover logged the segments arity
     error and no preview ever appeared).
  3. Drag across an edge → region preview shows the candidate segments;
     release → the segment is removed and undo restores it.
- **Retest (Crop after Text-session — Sequence A):**
  1. Draw a pill (or any shape), select it.
  2. Text tool → drag a text box on empty canvas → **do not type**.
  3. Click the pill again to reselect it (selection = pill).
  4. Switch to Crop → **the crop frame appears immediately** (selection
     survived the empty-text discard), selectedShape still points at the
     pill.
  5. Drag a crop box → `pendingCrop` set, frame follows, apply works.
     Pre-fix: no frame and the crop drag did nothing.
  6. Variant (Sequence B): with the *text node itself* selected, switch
     tools → the empty text is discarded and the selection clears cleanly
     (no dangling index); with pill+text selected, the pill stays selected.
- **Pass criteria:** zero TypeErrors on VSD hover, preview appears at
  crossings; Sequence A keeps selection + frame + pendingCrop; Text click
  creates / drag creates a sized box / no undo anomalies;
  `test_step24_regressions.py` (5) and the updated R6 test green; battery
  342 / 67 / silent / 124; goldens/fixtures untouched.

## Step 25 B4 — Polygon midpoint grips: uniform drag + Shape-tool gating

- **Fixed in:** this commit (Step 25, Workstream A)
- **What was fixed:** the owner overrode the Step-20 per-edge notch design.
  Grabbing **any** midpoint now moves **all** midpoints together (every
  `notches` entry written equal; grips read the max entry, so legacy partial
  arrays display at their largest notch). Grips render **only** under the
  Shape tool with a single Polygon selected — under Select/Pick they are
  gone (rotation/snapping grips unchanged). The drag has no hard stop: 1:1
  follow for t ∈ [0, 0.95], then 0.1× resistance to the 0.99 geometric max
  (floor 0 outward) — `Vector.notchDragT`. Storage keeps the per-edge array
  transport and both renderers byte-identical (parity/identity tests
  untouched); undo uses the existing `record()` pattern.
- **Retest:**
  1. Polygon tool → drag out a polygon → switch to Shape → one grip per
     edge appears (5 grips on a pentagon).
  2. Drag any grip inward → **every** notch deepens together in real time;
     keep pulling past the old 0.45 point → the drag keeps following with
     visible resistance and never sticks (stops only just shy of center at
     0.99); drag back out → all return together to 0.
  3. Switch to Select → notch grips disappear; rotation/resize grips behave
     exactly as before; Polygon-creator tool (pre-Shape) shows no grips.
  4. Undo after a drag → notches return to the pre-drag state in one step.
  5. ~~Legacy note: rendered notch depth clamps at 0.45~~ — **superseded by
     Step 26**: the read/render clamp is now 0.99 in both paths, so the grip
     follows the rendered vertex at every t (drag → 0.7 renders 0.7; grip
     == rendered notch at t = 0.5 / 0.7 / 0.95). The Step-20 clamp pins were
     updated as the owner-spec override.
- **Pass criteria:** uniform array after any grip drag; grips Shape-only;
  soft-limit zones respected (1:1 ≤ 0.95, resistance to 0.99); one undo
  entry per drag; `tests/test_step25_b4.py` (3) and
  `tests/js/notch_drag.test.js` (3) green; all Step-20 notch tests green
  unchanged; battery 345 / 70 / silent / 124.

## Step 26 — B4 completion (0.99 clamp) + B3 Shape selection/flip + B5 Pen straight

- **Fixed in:** this commit (Step 26)
- **What was fixed:**
  1. **B4 completion (Fix 0):** the notch read/render clamp rose from 0.45
     to 0.99 in **both** paths (`vector.js readNotches`,
     `vector_geometry.py read_notches`) — stored == rendered at all t, no
     visual stop at 0.45, the grip rides the rendered geometry (Step-20
     clamp pins updated as owner-spec override; all-zero fixtures stay
     byte-identical).
  2. **B3 (Fix 1):** the Shape tool **hit-tests the press first** — landing
     on a non-selected shape switches `selectedShape`/`selection` to it and
     editing begins (no Pick round-trip); an empty press keeps the marquee,
     a press on the current selection is unchanged. `flipX`/`flipY` left the
     early-return guard: the edit path is flip-aware (`localShape`
     inverse-maps the press into unflipped local space; round-corner deltas
     mirror per axis), so handles land on the pressed corner, corner drags
     move the visually correct edge and add-point inserts under the cursor.
     angle/skew/skewY stay guarded (source-pinned).
  3. **B5 (Fix 2):** Pen points store `[x, y, 0, 0]` regardless of
     press→release jitter (jacket delta no longer feeds `vector.js read()`'s
     symmetrical-handle branch), and pen-built nodes force `curve:0` (the
     Shape-tool `curve:50` default in tools.js is untouched) — the Pen
     renders a strict straight polyline (`M/L` commands only).
- **Retest:**
  1. B4: polygon → Shape → drag a grip to ~0.7 → the notch visibly deepens
     to 0.7 (no stop at 0.45); grip sits exactly on the rendered vertex at
     0.5 / 0.7 / 0.95; save/load round-trip preserves the value.
  2. B3: with shape B selected, Shape-tool click **on shape A** → A becomes
     selected and its edge/segment handles appear immediately (no marquee);
     click empty canvas → marquee vs selection as before; click the current
     selection → edits as before. On a vertically-flipped rectangle: the
     corner handle renders at the pressed corner, dragging that corner
     resizes the edge under the cursor, double-clicking an edge adds the
     point under the cursor (not mirrored). angle/skew/skewY still no-op.
  3. B5: Pen with slightly jittery clicks (press ≠ release) → finish → the
     path is a straight polyline (no bowing toward the click point); Shift
     placement still snaps onto 45° multiples; closing the path and
     Shape-tool curve behaviour unchanged.
- **Pass criteria:** `tests/test_polygon_notch.py` + JS notch pins green
  (0.99); `tests/test_step26_b3.py` (4) and `tests/test_step26_b5.py` (4)
  green; `tests/test_step20_guards.py` green (angle/skew + R9 pen pin);
  battery 353 / 70 / silent / 124; goldens/fixtures untouched.

## Step 27 B1 — Curved text: parabola → true circular arc

- **Fixed in:** this commit (Step 27, guarded output change)
- **What was fixed:** every bent-text path now bends along the circle
  through the line ends with sagitta = `textCurve` —
  `R = (span²/4 + h²)/(2|h|)` — instead of the parabola
  `4·h·t(1−t)`. Canvas glyphs (`curved_text.build`) sample the circle by
  angle (uniform arc length, handles the |h| > span/2 major arc) and
  rotate by the circle tangent; the Shape-tool guide (Panel PathSvg), the
  static export path (`curved_text_svg`) and the runtime re-fit
  (`CURVE_SCRIPT`) all emit `A R R 0 large sweep` (sweep flips with the
  sign of h, large-arc flips at |h| = span/2, `|h| < 1e-9` → straight
  `L`). Drag feel unchanged: `textCurve` still means apex height
  (dy/unit → h pinned), letter-spacing drag untouched.
- **Retest:**
  1. Text tool → add text → Shape tool → drag the bend handle down/up →
     the baseline is a **true circular arc** (constant curvature, no
     flattening at the ends the way a parabola does); apex follows the
     handle 1:1 as before.
  2. Export/preview the bent text → the exported path (`A …`) matches the
     canvas arc: same endpoints, apex and glyph angles.
  3. Straight text (no bend) renders byte-identical to before (render
     golden: only the 8 bent-text coverage pages changed).
  4. Horizontal drag on the handle still adjusts letter spacing only;
     double-click/reset-to-0 still flattens.
  5. Extreme bend (apex past half the span) still renders — the arc
     becomes a major arc, no NaN/clip glitches.
- **Pass criteria:** `tests/test_arc_text.py` (10) green; existing
  curved-text structural tests green unchanged; render golden regenerated
  deliberately (8 keys, OLD→NEW table in the Step-27 report; export
  hashes byte-identical); battery 367 / 71 / silent / 124.

## Step 30 — B6 crop: press-resolved target (no Pick-first)

- **Fixed in:** `49223cf` "crop tool works" (Step 30, tools phase; squash of
  `034f49a`).
- **What was fixed:** a Crop press now hit-tests the cursor topmost with the
  **same bbox loop as the B3 Shape hit-switch** (locked/hidden skipped,
  Design-Section near-edge rule) and switches `selectedShape`/`selection`
  to it **before** the drag begins — you crop what you press over, with no
  Pick round-trip. The release gate and Return shortcut are byte-unchanged.
- **Retest:**
  1. **Crop without Pick-first:** nothing selected (or something else
     selected), Crop tool → drag a box over shape A → release: `pendingCrop`
     set, frame follows the box, Apply enables, Return applies; pixels clip
     (outside → 0, inside kept).
  2. **Pick-first regression:** press over shape B while shape A was
     selected → the target switches to B and crops B; press on empty canvas
     → the existing selection is **kept** (never cleared); the classic
     Pick-then-crop workflow still behaves exactly as before.
  3. **Documented gap — targetless press:** press on empty canvas with **no**
     selection → stays targetless: no frame, no Apply, non-crashing, no
     dangling state (the release gate passes; the frame simply never
     appears). Pick a shape (Pick tool, or press over one) to target again.
- **Pass criteria:** crop works directly from a press (no Pick-first); press
  switches / keeps selection correctly; targetless press = documented gap
  (non-crashing, clean recovery); `test_step30_crop.py` (5: target
  resolution, press-on-other-shape switch, press-on-empty keep, targetless
  non-crash, source pins for the hit-switch + unchanged release gate) green;
  battery 379 / 71 / silent / 124; goldens/fixtures untouched.

## Steps 33–34 — B2 closure: alpha-0 guide Rectangles → stroke-only Shapes

- **Fixed in:** `54e35fd` (Step 33, four guide sites) + `a29b7c8` (Step 34,
  fifth site `wireframeOutline`); squashed on origin as `a9546cd` —
  **retest passed on `a9546cd`**. (Step 35a then removed the last alpha-0
  item anywhere — the `previewLayer` flow-preview delegate — and pins the
  class ban repo-wide.)
- **What was fixed:** the black painter was an **alpha-0-fill
  `QQuickRectangle`** (the corner-edit guide plus four sibling guides:
  `color:"transparent"` + border) rendering **opaque black on the QA GPU**
  in device-size windows (offscreen/software renders alpha-0 correctly —
  that is why no probe here ever reproduced it). Every guide is now a
  stroke-only `VS.Shape` (`fillColor:"transparent"` — the primitive that
  GPU renders clean) with byte-identical gates, unchanged colours and
  device-constant 1 px strokes.
- **Retest:**
  1. **No black:** Rectangle, fill None, curved corners (`corner > 0`) →
     Shape tool + selected → zoom **200 %–1500 %** over the shape → **no
     black rectangle**, at any zoom in the window.
  2. **Guides render:** corner-edit guide (thin dark rect tracing the bbox
     at the rounded path), text-overflow red box, text-edit blue halo,
     Design Section lavender outline — all draw where they always did.
  3. **Wireframe toggle:** Wireframe mode on → blue node outlines + labels
     render (fifth site, unscaled 1 px stroke); off → gone.
  4. **State-A deselect sanity:** the fill-None body stays clean; deselect →
     all Shape-tool chrome clears (nothing in the guide block survives
     deselection).
- **Pass criteria:** no black at 200 %–1500 % with Shape + selected +
  `corner>0`; the four guides + wireframe outline render; deselect clears
  chrome; `tests/test_step33_guides.py` (11: absolute alpha-0 class ban
  sweep over all `design_editor/*.qml`, gate matrix, value pins for all
  five guides at z1/z6/z15, previewLayer Item check, no QML warnings) green;
  battery 389 / 71 / silent / 124; goldens untouched;
  **`a9546cd` retest passed**.
