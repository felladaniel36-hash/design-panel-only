# Step 15 — Tools-phase QA diagnosis (read-only)

**Scope:** diagnosis only. This is the sole file added by Step 15; zero behavior/code
changes. Nothing here is implemented — every fix below is a sketch for Steps 16–20.
**Never push** (no credentials in this environment).

| Item | Value |
|---|---|
| Base commit (Phase 0, Case B adopted) | `93c6cb4` "Restore start.sh executable bit (100755)" |
| Baseline before this step | `b5dfbd0` (Step 14) — 285 pytest + 28 node |
| Working tree at report time | clean, HEAD == origin/main |
| Report commit | this file — hash pasted in the step transcript after commit |

---

## Phase 0 — base state (Case B)

`git fetch origin` moved `origin/main` from `869d631` to `93c6cb4`; local HEAD
content-identical → **Case B** (`git diff HEAD origin/main --stat` printed nothing) →
`git reset --hard origin/main`. Verification re-run at report time (full outputs):

```
=== git fetch origin ===
=== git status -sb ===
## main...origin/main
=== git diff HEAD origin/main --stat ===
(end diff — empty = content identical)
=== git ls-files -s start.sh ===
100755 2e720df9adcf999ef4a14e40735abae24cf279fc 0	start.sh
=== git log --oneline -3 ===
93c6cb4 Restore start.sh executable bit (100755)
869d631 14 steps fixes
d7c39fa new
=== git status --short ===
(end status — empty = clean)
```

```
=== pytest ===
........................................................................ [ 25%]
........................................................................ [ 50%]
........................................................................ [ 75%]
.....................................................................    [100%]
285 passed in 14.23s
=== pyflakes ===
pyflakes: clean (exit 0)
=== node ===
# pass 28
# fail 0
# cancelled 0
# skipped 0
# todo 0
# duration_ms 235.488526
```

---

## Deliverable 1 — Tool registry inventory

### 1.1 Registry (Panel.qml)

Chrome stack top→bottom: `mainMenu` (absolute `y:panel.chromeHeight`, chromeHeight=0
at L37) → `quickBar` (`anchors.top:mainMenu.bottom`) → `propertyBar`
(`anchors.top:quickBar.bottom`, L2888) → `documentBar` (`anchors.top:propertyBar.bottom`,
L2865-2866, h24) → body panels (`anchors.top:documentBar.bottom; anchors.bottom:navigation.top`)
→ `navigation` (`anchors.bottom:parent.bottom`, h31, L3392-3393).

Toolbox block:

```
L3084  Pane { id: toolbox; visible:navigation.visible; width:29; padding:2
L3086     anchors.top:documentBar.bottom; anchors.bottom:navigation.top
L3090     contentItem: ScrollView { contentWidth:availableWidth; horizontal.policy:AlwaysOff
L3092        Column { width:24; spacing:2
L3094           Repeater {
L3095              model:[
L3096                 [["Select"],["Shape"],["Frame","Section","Design Section"],["Section","Frame","Design Section"],["Design Section","Frame","Section"]],
L3097                 [["Rectangle","Angled Rectangle"],["Angled Rectangle","Rectangle"],["Ellipse","Angled Ellipse"],["Angled Ellipse","Ellipse"],["Polygon","Star"],["Star","Polygon"]],
L3098                 [["Curve","Pen","Freehand"],["Pen","Curve","Freehand"],["Freehand","Pen","Curve"]],
L3099                 [["Knife","Crop","Eraser"],["Virtual Segment Delete"],["Crop","Knife","Eraser"],["Eraser","Knife","Crop"]],
L3100                 [["Text"],["Zoom","Hand"],["Hand","Zoom"]]
L3101              ]
L3106           Repeater {   // per family entry
L3108              delegate: ToolFamily { tools:modelData …
L3112                 onToolChosen:function(name){if(name==="Select")panel.pickMode(false);else panel.tool=name}
L3116              } // + group divider after each family
L3122  TemplatesDock { id:templatesDock; width:188
L3124     visible:navigation.visible&&panel.templatesOpen; anchors.left:toolbox.right …
L3127     onCloseRequested:panel.templatesOpen=false
```

- Activation for all six removal targets is **toolbox click only** — `onToolChosen`
  (L3112) is the sole path that sets `panel.tool` for them. No `Shortcut` in
  Panel.qml activates Star/Curve/Freehand/Angled Rectangle/Angled Ellipse.
- `onToolChanged` (L1079) is a **single generic cleanup** (finishTextEdit,
  previousTool, manualMergeIds, penPoints, axis, selectedNodes, pendingCrop,
  cancelRectangle, cancelKnife, clearSegmentPreview, segmentStatus) — **no per-tool
  branch** for any of the six.
- Hints: `panelHintText` L187-197; only **Angled Rectangle** has a dedicated hint
  (L192-193 "Drag a baseline, then click to set the perpendicular depth."); the rest
  fall through to generic "Active tool: …" (L194).

### 1.2 Per-target reference matrix

| Ref | Star | Curve | Freehand | Knife | Angled Rectangle | Angled Ellipse |
|---|---|---|---|---|---|---|
| Registry rows | L3097 (with Polygon) | L3098 ×3 rotations | L3098 ×3 | L3099 (with Crop/Eraser) | L3097 (Rectangle flyout) | L3097 (Ellipse flyout) |
| Shortcut | — | — | — | A L1189 (mode cycle "2-point"→"Freehand"→"Bézier"), Return L1190 (`finishKnife`), Escape L1191 (`cancelKnife`) | Escape L1081 (`cancelRectangle`, `rectangleStage>0`) | Escape L1081 shared |
| Press | generic create **L2111** `kind:panel.tool` | generic create **L2111** | early-return L2088 | early-return L2088; controller press L2077-2080 (isRectangle L1984) | same isRectangle press L2077-2080 | early-return L2088 |
| Move | radial resize L2179-2182 (`radial=Polygon||Star`, angle set) | box resize (else-branch L2177+) | sample capture L2159 (`samples<1200`) | draft L2130-2133 / hover L2119+ | skipped L2162 | skipped L2162 |
| Release | (none — accepted as-is) | (none) | `addPath(Gesture.simplify(samples))` **L2025-2026** → kind Path | apply L2038-2051 (`design.applyKnife` L2047/L2050) | controller release L1989-1999 → kind **Rectangle + angle** (append L1992-1999) | two-click axis flow **L2027-2037** → kind **Ellipse + angle** (append L2035) |
| Skip/early lists | — | — | press L2088, move L2162 | press L2088, move L2162 | press L2088, move L2162 | press L2088, move L2162 |
| Other UI | — | — | knifeMode value (see note) | status bar **L2894-2902** (modes ComboBox L2895 `["2-point","Bézier","Freehand"]`, Auto-close, span, smoothing SpinBox, outline, Cut, status Label L2902); `onKnifeModeChanged:cancelKnife()` L1188; `tool!=="Knife"` guards L2919/L2987-2997; draft polyline render ~L2480 | hint L192-193; propertyBar corner rows L3003/L3009; `isRectangle` L1984 | propertyBar ellipse rows; `isRectangle` excludes it |
| Hint | generic | generic | generic | generic | **L192-193** | generic |
| tools.js default | `sides:5` (shared) | `curve:50` (shared) | — | — | `angle:0` (shared) | `angle:0` (shared) |
| glyphs.js | `"star"` L16 | `"curve"` L17 | `"freehand"` L19 | `"knife"` L68 (+ custom-variants comment L3) | `"angled-rectangle"` L66 | `"angled-ellipse"` L67 |
| Python/JS call sites | design_ir.py L167 (excluded from vector branch), **L186** (`('Polygon','Star')` → type polygon); vector.js **L43-45** (count=2·sides, inner r=.45) | design_ir.py **L152-166** (plain-curve fallback), **L167**; vector.js **L46-47** + `closed:` **L53** | creates kind Path — no Python kind branch | Panel-local: `knifeSnap` **L1799-1805**, `knifeBezier` L1806+, `applyKnife` **L1823**; no python kind branch | rectangle_tool.py angled stage machine (`press/preview/release`, `angled` flag); creates kind Rectangle | creates kind Ellipse (QML only) |

Notes:
- **`Freehand` grep hygiene:** it is also a `knifeMode` value — L1189 (A-key cycle),
  L2046 (release branch), L2127 (move branch), L2895 (status ComboBox). These belong
  to the Knife UI and are removed with Knife, not with the Freehand tool branch.
- **`Curve` grep hygiene:** `reverseCurve`/`curveText`/`adjustTextCurve`/`setTextBend`
  are text-bend features — unrelated; the node prop `curve` (tools.js `curve:50`,
  design_ir L159, vector.js L46) is the plain-Curve bulge parameter.
- tools.js (22 lines) has **no per-tool table** — only the shared `defaults` object
  (`curve:50`, `sides:5`, `angle:0`, …) plus twin-key delegation. `test_node_defaults.py`
  (L35-42) gates tools.js `defaults` ↔ `node_defaults.DEFAULTS` parity — any defaults
  edit must touch both sides.

---

## Deliverable 2 — Kind purge map (full purge approved; report only)

### 2.1 Classification

| Target | Class | Stored node kind |
|---|---|---|
| Star | **STORED kind** `"Star"` | yes — survives save/load |
| Curve | **STORED kind** `"Curve"` | yes — survives save/load |
| Freehand | TOOL-ONLY | no — creates kind `"Path"` (L2025) |
| Knife | TOOL-ONLY | no — edits existing Path/outline only |
| Angled Rectangle | TOOL-ONLY | no — creates kind `"Rectangle"` + `angle` (L1992-1999) |
| Angled Ellipse | TOOL-ONLY | no — creates kind `"Ellipse"` + `angle` (L2035) |

The Angled-* `angle` field is already a first-class Rectangle/Ellipse prop — nothing
structural to migrate.

### 2.2 Stored-kind census — Star

| Layer | Location |
|---|---|
| Creation | Panel.qml **L2111** (`kind:panel.tool` on press); radial drag L2179-2182 |
| Rendering | vector.js **L43-45** (star vertex loop); VectorShapeItem.qml is kind-agnostic (renders `styleData` via `Vector.convert`, L7-8, PathSvg L40) |
| Selection/filter lists | Panel.qml **862, 1104, 1557, 1720, 1840, 1931** (917 is Curve-only) |
| Export | design_ir.py **L167** (kept out of vector branch), **L186** (`type: polygon`); design_exporter.py / stack_export.py / stack_markup.py — **no direct kind refs** (they consume design_ir geometry types) |
| Load/save | project_io.py `_validate_node` **L380-384**: kind must be a non-empty **string** — **no allowlist**, so legacy Star loads today; vector validation L404-410 only runs if `points`/`vector` present |
| Shortcuts | none |
| Templates | panel_templates*.py / design_sections.py — **no Star/Curve kinds** |
| Tests by name | **none** (exact-quoted grep across tests/*.py, tests/js/*.js = 0 hits) |
| Goldens | none contain Star |
| Glyph | glyphs.js `"star"` L16 |

### 2.3 Stored-kind census — Curve

| Layer | Location |
|---|---|
| Creation | Panel.qml **L2111** on press |
| Rendering | vector.js **L46-47** (`c=o.curve/100`, 2-node path), `closed:` **L53** (`kind!=='Curve'`); design_ir.py **L152-166** plain-curve fallback builds the SVG `d` from the `curve` prop |
| Selection/filter lists | Panel.qml **862, 917** (fitVectorBox excludes Curve from closed-shape handling), **1104, 1557, 1720, 1840, 1931** |
| Export | design_ir.py **L152-166, L167**; no direct refs in design_exporter/stack_* |
| Load/save | same as Star — no kind allowlist, loads as-is |
| Shortcuts / templates / tests / goldens | none |
| Glyph | glyphs.js `"curve"` L17 |

### 2.4 Tool-only census (no node remap needed)

- **Freehand:** release L2025-2026 → `addPath` (kind Path); move capture L2159;
  press skip L2088. knifeMode "Freehand" strings (L1189/2046/2127/2895/2899/2902)
  die with the Knife UI.
- **Knife:** shortcuts L1189-1191; gesture L2038-2051/2119-2133; status bar
  L2894-2902; guards L2919/L2987-2997; `applyKnife` L1823, `knifeSnap` L1799,
  `knifeBezier` L1806, `knifeFreehand` (same block); draft render ~L2480.
- **Angled Rectangle:** isRectangle L1984; press L2077-2080; controller release
  L1989-1999; hint L192-193; propertyBar rows L3003/L3009; rectangle_tool.py
  angled stages.
- **Angled Ellipse:** press skip L2088; release L2027-2037; move skip L2162.

### 2.5 Migration hook (REPORT ONLY — not implemented)

Approved remap: **Star→Polygon, Curve→Path, Freehand→Path (no-op, already Path),
Knife/Angled-* → nearest surviving kind (no stored nodes — nothing to do)**.
One-time `console.warn` per kind per load.

Hook point: `project_io` load loop, after `_validate_node` (call site **L450**) — or
inside `_validate_node` itself (L380). Pseudocode:

```
if kind == 'Star':      kind = 'Polygon'          # warn once
elif kind == 'Curve':   vector = synth_vector(node) ; kind = 'Path' ; warn once
```

After purge: delete vector.js L43-45 Star count (keep Polygon), vector.js L46-47 +
L53 Curve special-casing, design_ir L152-166 / L167 `Curve` / L186 `Star`, the Panel
kind lists (862/917/1104/1557/1720/1840/1931), startShape's editable list L1931,
glyphs star/curve keys, registry rows.

**Structural flags (remap is NOT a pure string swap):**

1. **Star → Polygon — string swap works** *if* the node has no `vector`: untouched
   Star nodes store `sides`/`angle` only (convert computes at render), and Shape-tool
   edits already convert to kind Path at first node drag (L1956+). Caveat accepted by
   the approved mapping: the star silhouette becomes an n-gon (visual change, warned).
   If a Star somehow carries `vector`, the swap still renders (Path branch L167 reads
   `points`/`vector`) — verify in Step 16 tests.
2. **Curve → Path needs geometry synthesis, not a string swap.** Untouched Curve
   nodes have no `vector` — they are rendered from the `curve` prop (vector.js L46-47,
   design_ir L158-166). Migration must synthesize the vector (same math:
   `M0 100 C c 0 100-c 0 100 100 Z` normalized, or the 2-node form of vector.js L47)
   before flipping the kind, otherwise `_validate_node`/`read_vector` sees a Path with
   no geometry and render falls back to rect (design_ir L168-170).
3. **`curve`/`sides` props stay** for now: `sides` is needed by Polygon; `curve` only
   served kind Curve — removing the default later means touching tools.js +
   node_defaults (parity gate), helpers.py BASE (L20), and design_ir — defer, do not
   block Step 16.
4. Knife/Angled-*: no stored kinds — but the `knifeMode`/`knife*` panel props and all
   knife UI go together; `angle` on Rectangle/Ellipse stays valid.

---

## Deliverable 3 — Per-report diagnosis R1–R10

### R1 — EditorMenuBar vs quickBar (anchors/z-order)

- **Mechanism:** the chrome chain has exactly one unanchored link: `mainMenu`
  (L2757-2767) is positioned absolutely at `y: panel.chromeHeight` (L2765;
  `chromeHeight` is `readonly 0`, L37) with forced `height:23` (L2766), while
  `quickBar` (ToolBar, L2768-2770) anchors `top:mainMenu.bottom` (height 29) and
  everything below anchors onward (`propertyBar` L2888, `documentBar` L2865-2866).
  Both bars are gated `visible:navigation.visible`. No element sets `z`, so stacking
  is declaration order (mainMenu L2757 → quickBar L2768 → propertyBar L2888): any
  overlap paints the quick bar **over** the menu bar. The forced `height:23` can also
  clip/misalign MenuBar content if the implicit height exceeds 23 (theme/font
  dependent) — a likely source of the reported visual overlap/misalignment.
- **Fix sketch:** anchor `mainMenu` (`anchors.top:parent.top;
  anchors.topMargin:panel.chromeHeight; width:parent.width`, drop the manual `y:`),
  keep the quickBar/propertyBar chain; give the chrome explicit `z` (or wrap the three
  bars in one anchored Column); decide either explicit heights on both bars or
  implicit-height-only (drop `height:23`/`height:29` in favor of content height).
- **Risk:** propertyBar/documentBar shift if heights change; menu popup placement
  (MenuBar popups live in the window overlay — unaffected); `chromeHeight` is a
  future hook, keep the topMargin binding.
- **Protected regression:** `test_qml_smoke` (startup binding-loop/warning gate,
  FindChild menu access), `test_window_geometry`; manual: View-menu navigation toggle
  must collapse menu bar + quick bar together, File menu opens below the bar.

### R2 — Toolbox overflow / pagination

- **Mechanism:** Pane L3084-3121 (`width:29`) → ScrollView L3090 (horizontal
  AlwaysOff, vertical default) → single Column L3092 (`width:24, spacing:2`) with five
  family rows (L3096-3100, flyouts included). No pagination state, no arrows, no
  styled scrollbar: on short windows the last row (`["Text"],["Zoom","Hand"]`, L3100)
  is only reachable by wheel — discoverability/overflow bug.
- **Fix sketch (insertion points):** `property int toolPage:0` in the Pane (after
  L3085); bottom arrow `StudioButton` after the Column close (before ScrollView close
  ~L3119) with `onClicked: toolPage=Math.min(toolPage+1,maxPage)`; stepped shift of
  the Column via `transform: Translate { y: -toolPage*pageH }` where
  `pageH = ScrollView height`, `maxPage = ceil(contentH/pageH)-1`; top arrow shown
  when `toolPage>0`; reset `toolPage` on window height change.
- **Risk:** hit-testing during the stepped shift, flyout popups mid-transition,
  wheel-vs-arrow double scrolling.
- **Protected regression:** zero toolbox coverage today → Step 17 adds a headless
  assert (objectName on the Pane + `toolPage` bounds) inside `test_qml_smoke` style;
  startup warning gate must stay green.

### R3 — `templatesOpen:true` at startup

- **Confirmed:** `property bool templatesOpen:true` **L120**; toggle
  `StudioButton {text:"Templates" … onClicked:panel.templatesOpen=!…}` **L2781**
  (no `objectName`); dock `visible:navigation.visible&&panel.templatesOpen` **L3124**;
  close `onCloseRequested:panel.templatesOpen=false` **L3127**.
- **Fix:** default `false` at L120; add `objectName:"templatesButton"` to the
  StudioButton at L2781; headless assert in `test_qml_smoke`: startup →
  `templatesOpen === false` and dock invisible (FindChild + property read).
- **Risk:** none observed (zero tests depend on it; no goldens render the dock).
- **Protected regression:** the new assert itself + the smoke warning gate.

### R4 — VectorShapeItem stroke/fill — **RESOLVED (Step 21)**

- **Mechanism candidates (evidence in hand):**
  - `strokeWidth: styleData.stroke * root.unit` (VectorShapeItem.qml **L32**) with
    `unit = design.width / panel.gridSpec.w` (Panel.qml **L1360**) — a **constant**
    design-px scale; zoom enters only through the canvas `scale: panel.zoom`
    (**L1257**, property L1227, `zoomAt` L1235, `resetView` L1241) → screen stroke =
    stroke·unit·zoom (grows with zoom — design-proportional). If the report's
    "zoom-dependent width" is the bug, the fix is a `÷panel.zoom` term (screen-
    constant stroke) — decision needs the screenshot.
  - Fill: `fillColor = closed && fill!=="None" ? tint : "transparent"` (**L37**),
    `fillRule: WindingFill` (**L36**). Black-overlay candidates: near-black default
    tint `#111111` read as Solid when the report expected None; WindingFill filling
    self-intersecting paths solid. `geometry:null` is guarded (L37) so an empty path
    does not paint.
  - `VectorShapeItem` instantiated at Panel.qml **L1393** (`styleData:obj.style;
    unit:obj.unit`), second site L2613 (flow preview, `unit:flowPreview.ratio`).
- **Repro steps for the coming screenshot:** (1) Rectangle tool → drag a box;
  (2) Shape tool → drag a node to convert to Path; (3) Inspector: stroke 4, fill
  Solid, default tint; (4) note stroke pixel width at 100%; (5) wheel-zoom to 400%
  → screenshot stroke edges; (6) drag a node across the shape (self-intersecting)
  with fill Solid → screenshot any black fill overlay; (7) repeat (4)-(6) on a
  Polygon.
- **Resolution (Step 21):** trigger decomposition + headless probes eliminated every
  paint-path candidate pre-fix — zoom writes only `zoom`/`pan` (paint reads no zoom
  token), fillColor/strokeWidth identical at zoom 1↔6 with the Shape tool active,
  red-stroke pill renders proportionally at fit/2.19/6, zero LOD/layer/shader code.
  The QA "black" is the correct rendering of **dark fill data** (defaults
  `fill:'Solid'` + tint `#111111`; Inspector.qml's fill combo sets `fill` without a
  primary tint field) plus a dark-on-dark stroke; "outline lost" + the flip-flop
  impression came from **stale pre-crop chrome** (grips/edges/Shape-tool dashed
  silhouette reading `textInkBounds`, tracing the pre-crop pill while paint was
  correctly cropped). Fix: single source of truth `design_editor/crop_bounds.js`
  (`visibleRect`/`outlineRect`, mirrors the VectorShapeItem clipper) consumed by
  objectSelection, handleDrag grips, nodeOverlay and the crop frame.
  Regression: `tests/test_r4_r10_chrome.py::test_r4_fill_and_stroke_stable_across_zoom_with_shape_tool`
  pins fill/stroke properties + blue pixel paint at zoom 1→6→1 with Shape active;
  `tests/test_step21_guards.py` pins no zoom token in VectorShapeItem.
- **Risk / protected regression:** pending screenshot — will be completed in Step 20.

### R5 — Pointer-move clamp / rotation-aware AABB

- **Mechanism:** drag-move has **no canvas-edge clamp** — the Select moving branch
  sets `sx:m[1]+nx` directly (Panel.qml **L2165-2176**; grid place L2167-2168,
  smartSnap guides L2169-2173, Alt free-drag L2174). The **only** AABB edge-clamp in
  the codebase is template insertion (**L1024-1033**): per-axis `lo/hi` over
  `data.layers` (Groups skipped) using **axis-aligned `s*axis … +sw/sh` — ignores
  angle/skew/flip** — guard `hi-lo<=1`, then `dx=Drawing.clamp(dx,-lo,1-hi)` (L1033).
  For a rotated node the true page extent is
  `|w·cosθ|+|h·sinθ|` (x) and `|w·sinθ|+|h·cosθ|` (y) about the center.
- **Fix sketch:** helper `pageBBox(nodes, withRotation)` (panel_helpers.js) returning
  `{lo,hi}` per axis with half-extents
  `(|w·cosθ|+|h·sinθ|)/2`, `(|w·sinθ|+|h·cosθ|)/2` around `(sx+sw/2, sy+sh/2)`; use it
  (1) inside the template clamp loop L1027-1031 (replacing raw sx/sw math) and
  (2) in the drag branch after nx/ny are computed (~L2174): clamp so the selection
  union bbox ⊆ [0,1], bypassed when Alt is held (free-drag modifier already
  documented at L2174).
- **Risk:** interplay with smartSnap (L2169-2173) — clamp after snap, not before;
  multi-selection unions; template paste behavior change (currently guarded by
  `hi-lo<=1`).
- **Protected regression:** zero coverage for both the template clamp and drag →
  Step 18 adds JS-level bbox unit tests (gestures/vector test pattern) + a headless
  drag-clamp assert; `test_qml_smoke` bindings.

### R6 — Pointerup zero-delta acceptance + drag threshold

- **Mechanism:** generic tools create **on press**: the else-branch at **L2107-2111**
  appends `sw:xx[1]=.001` (`Drawing.span(startX,startX+.001,…)`) for any tool that
  is not Rectangle/Text/Shape/Select/Eraser/early-returned — i.e. **Ellipse,
  Polygon, Star, Curve**. The release chain (L1985-2067) has **no branch** for them,
  so a click with zero movement leaves the 0.001 degenerate node, and
  `panel.record(beforeEdit)` (L2067) records it. **Rectangle is guarded:**
  `RectangleTool.release` rejects `min(w,h) < min_size(2)` artboard px
  (rectangle_tool.py **L48-60**) and its press returns early (L2077-2080) so it never
  press-creates. Shape tool is gated (`!moved` return L2142; marquee convert needs
  `moved` L2016). Angled-Ellipse first click needs `moved` (L2028) and depth is
  `max(2,|depth|)` (L2034). Side finding: angled Rectangle stage-2 with a too-small
  depth returns None **without** `cancel()` (rectangle_tool.py **L57-59** —
  `if not self.angled:self.cancel()`), leaving `stage==2`, and the next press no-ops
  (L29-30 `if self.stage==2 and angled:return`) until Escape.
- **Drag-threshold constant:** value **3 px**, duplicated at L2122 (canvas-space
  `hypot(dx*width,dy*height)>3`), L2137 (screen-space `*panel.zoom>3`), L2039
  (knife), L2418 (segment `movement()`), L2375/L2380 (join), L2565 (height dialog).
  Unify as one shared constant (e.g. `property real dragThresholdPx: 3` on Panel, or
  a panel_helpers export).
- **Fix sketch:** move the generic create from `onPressed` to `onReleased` behind a
  min-size gate mirroring `RectangleTool.min_size`, **or** keep press-create for
  drag feedback but delete the node on release when `!moved && sw<min`; add the
  missing angled `cancel()` on too-small stage 2.
- **Risk:** creation feel (press-time feedback), undo stack entries, rect controller
  stage machine shared with Angled Rectangle.
- **Protected regression:** zero coverage → Step 18 adds: press+release at the same
  point with Ellipse → `shapes.count` unchanged; Rectangle 1px drag → unchanged;
  angled stage-2 tiny click → `rectangleStage` resets. Plus `test_qml_smoke`.

### R7 — Polygon inward midpoint handles — **SPEC (Step 20)**

- **Geometry:** regular n-gon from vector.js L43-45 (polygon branch: `count=sides`,
  `θ_k = -π/2 + 2πk/n`, unit circle about (.5,.5)); vertices `v_k`;
  edge midpoints `m_k = (v_k+v_{k+1})/2`; center `c`; handle
  `h_k = m_k + t·(c−m_k)` with default `t ≈ 0.35` (inward along the edge normal).
- **Drag sketch:** pointerdown on a handle (hit radius `9/zoom`, same tolerance as
  `shapeController.begin`, Panel L1943); during drag
  `d = clamp( proj(cursor−m_k, unit(c−m_k)), 0, 0.5·apothem )`; the handle renders at
  `m_k + d·n̂` and the edge gains a notch vertex at that point (drag back to `d=0`
  removes it). Rendering flows through the existing PathSvg/shapeController move path.
- **Storage decision (structural):** regular `sides:int` cannot encode a per-edge
  notch. Recommended: **convert the node to kind Path on first notch** (matches how
  Shape-tool edits already convert, L1956+). Alternative `notches:[{edge,depth}]`
  would require tools.js default + `node_defaults` parity + `_validate_node`
  validation + design_ir branch — flagged, not recommended for Step 20.
- **Handles UI:** drawn for a selected kind Polygon in the Shape tool — note the
  Shape tool's editable-kind list already includes Polygon (L1931) but
  `selectedNodes` stays empty for non-Path (L1944); midpoint handles are a new
  handle class beside the pickController handle rendering (~L2280-2295).
- **Coverage today:** zero → Step 20 adds geometry tests (test_vector_geometry
  pattern) + a drag test (gestures pattern).

### R8 — Virtual Segment Delete activation lag

- **Mechanism:** activation does only state clears (`onToolChanged` L1079:
  `clearSegmentPreview(); segmentStatus=""`) — no precompute. All work runs per
  **hover mousemove**: `segmentPointer.onPositionChanged` (**L2430-2441**) calls
  `design.segmentQuery(x,y,…,false)` (**L2440**). While not pressed,
  `segmentGesture` is null, so segmentQuery rebuilds the **entire scene payload on
  every move** — `segmentScene()` (**L1713-1743**: serializes all layers + icons +
  parts) — then runs the full geometric query `pickController.segments(...)`
  (**L1757**) over all objects (segment_tool.py `query`, L172+). Press caches the
  scene once (`segmentGesture={scene:design.segmentScene(),…}` **L2425**), hover does
  not. Lag source = per-move full serialization + Python contact analysis, no cache,
  no throttle.
- **Fix direction:** (1) cache the scene keyed by `pickRevision`/snapshot hash,
  invalidated on `record()`/any edit — rebuild once, reuse across moves; (2) throttle
  hover queries (reuse `movement()` L2418 — only query when the cursor moved >3 px,
  or a ~33 ms timer); (3) optionally warm the scene on activation (onToolChanged →
  tool==="Virtual Segment Delete") so the first hover is instant. Keep the
  page-changed guard (L1748) and the release apply (L2445).
- **Risk:** stale scene after external edits (mitigate with the revision key),
  dropped cache on tool change (free memory), status-text timing.
- **Protected regression:** `test_segment_curves` (geometry units — must stay
  green), `test_qml_smoke`; **zero direct VSD coverage** → Step 19 adds a headless
  `pickController.segments` test + a cache-key/staleness test.

### R9 — Pen Shift 45°/90° snap — **SPEC (Step 20)**

- **Current state:** pen points append the raw cursor (Panel **L2022-2024**), close
  radius 10 (L2022), no modifier snap. `knifeSnap` (**L1799-1805**) already does
  angle snapping for Knife: Shift+Ctrl → 15° steps (`step=π/12`), length preserved,
  normalized ×width/height space.
- **Design:** while the Pen tool is active, Shift on point-add snaps the segment
  (last point → cursor) to the nearest 45°:
  `θ' = round(atan2(dy,dx)/(π/4))·(π/4)`, keep the length, emit the snapped
  normalized point (same math as knifeSnap L1802-1804 with `step=π/4`). Shift+Ctrl
  → 15° (generalize `knifeSnap` into `angleSnap(first,x,y,modifiers,step)`).
  Edge cases: first point (no base → no snap), the closing click (existing 10 px
  radius wins), coordinate space exactly as knifeSnap, modifiers read from
  `event.modifiers` at press.
- **Only spec** — implemented in Step 20 with a JS-level snap unit test (gestures
  pattern) + smoke coverage.

### R10 — Crop overlay bounds vs pre-crop geometry — **RESOLVED (Step 21)**

- **Mechanism:** the crop overlay Rectangle (**L2322-2329**) draws `pendingCrop`
  raw in page space (`box.sx*design.width` …); `pendingCrop` is set from `activeBox`
  (L2053), itself a normalized `Gesture.box` — so the box coordinates are correct.
  `applyCrop` (**L735-746**) intersects the box with the **clip-adjusted** node
  bounds (`o.sx+o.clipL*o.sw` … L741) and rewrites clip fractions against the
  original box (L743) — repeated crops compound correctly. The visual mismatch
  candidate: the overlay shows the **raw** crop box while an already-cropped object's
  painted geometry stops at its clip edges, so the overlay appears to extend beyond
  ("vs pre-crop geometry"). Rotated/skewed/flipped/Text/Icon nodes are skipped
  entirely (L739).
- **Repro steps for the coming screenshot:** (1) Rectangle → set clipL 25%
  (Inspector) or apply one crop; (2) Crop tool → drag a box overlapping the clipped
  region → screenshot overlay edge vs painted edge; (3) Apply → verify clipL
  compounds (L743); (4) rotated rectangle + Crop → screenshot the documented
  no-op (L739 guard).
- **Fix direction (pending screenshot):** when a selection exists, additionally draw
  the effective bounds (same intersection as L741) as an inner dashed rect; raw box
  stays as the crop frame. Overlay-only change — `applyCrop` untouched.
- **Protected regression:** zero crop coverage → Step 18 (or 20, with the
  screenshot) adds an `applyCrop` headless test (box ∩ pre-clipped bounds → expected
  fractions) + smoke.
- **Resolution (Step 21):** both symptoms were chrome reading pre-crop geometry —
  (a) the crop frame box was `activeBox || pendingCrop`, so with the Crop tool and
  a selection but no drag yet there was **no frame** (only the clipped paint
  fragment = "partial outline"); (b) grips + selection edges read the pre-crop
  `textInkBounds` (full box for a cropped Path) while the paint clipper cut to the
  crop rect — outline/handle disagreement with the rounded-corner "bulge" being
  the shape's own kept stroke. Fix: one single source — `crop_bounds.js`
  `outlineRect` (ink ∩ visible) feeds `obj.selectionBox`, which now drives
  objectSelection edges, handleDrag's grip box, the nodeOverlay silhouette
  (draws the crop rectangle when cropped, source path only when fully visible)
  and the crop frame (`selectionCropBox()` default; `applyCrop` still reads
  `pendingCrop` only — content behavior byte-pinned). Pre-fix failing proof:
  `test_r10_chrome_sits_on_paint_crop_rect_after_crop` and
  `test_r10a_crop_frame_defaults_to_selection_bounds` fail on the pre-fix tree;
  parity asserted against the paint clipper's own `leftClip/topClip/rightClip/
  bottomClip`, so outline and handles can never disagree again.

---

## Deliverable 4 — Impact maps

### 4(a) Protected-baseline coverage

| Area | Covering test | Status |
|---|---|---|
| Project creation/setup | `test_qml_smoke` (setup dialog / window creation), `test_project_io` + `test_project_io_robustness` (round-trip) | covered |
| Select snapping (grid/smart guides) | — | **ZERO** |
| Undo/redo | `test_qml_smoke.py:173` `test_redo_shortcuts_mirror_undo` (exercises `undo()`/`redo()` via FindChild) | covered (partial: menu enabled-states not asserted) |
| Ctrl-lock interaction | — (`locked` prop only: helpers BASE default, `test_content_hash` exclusion, `test_node_defaults`) | **ZERO interaction** |
| Shape curve/drag | `tests/js/vector.test.js` (convert/drag/fitBox/handle), `tests/js/gestures.test.js` (9), `test_vector_geometry` (curve math) | covered at JS level; **QML Shape-tool interaction ZERO** |
| Crop core | — (clip defaults in helpers only) | **ZERO** |
| Hand tool | — | **ZERO** |
| Zoom tool (`zoomAt`/`zoomToBox`/reset) | — | **ZERO** |
| Text tool | render/export side covered by goldens; tool interaction — | **ZERO** (QML tool) |
| Eraser | — | **ZERO** |
| Virtual Segment Delete | `test_segment_curves` covers `segment_curves.py` geometry only — `segment_tool.py` / `pickController.segments` untested | **ZERO tool-level** |
| Polygon | — (no test asserts the design_ir polygon branch; no golden hit) | **ZERO** |

Flag for Steps 16–20: every interaction area touched by this phase except undo/redo
and project creation has **zero baseline coverage** — each step must add its own
tests rather than lean on existing ones.

### 4(b) Test impact list (tests referencing the six)

Exact-quoted grep across `tests/*.py` and `tests/js/*.js` for
`Star`, `Curve`, `Freehand`, `Knife`, `Angled Rectangle`, `Angled Ellipse`
→ **no test references any of the six tools/kinds.** Indirect touchpoints for
Step 16:

- `tests/helpers.py` BASE props `curve:50`, `sides:5` (L20) — **keep** (props survive
  the purge; only the `curve` default is Curve-only — see §2.5 flag 3).
- `tests/test_node_defaults.py` (L35-42) — parity gate tools.js `defaults` ↔
  `node_defaults.DEFAULTS`; fires only if defaults are edited.
- No golden (`tests/golden/*.json`) contains the six → **no golden regeneration**.
- glyphs.js key removal — no test asserts glyph keys.

→ Step 16 existing-test rewrite load: **zero**. New tests to add: Star/Curve load
remigration (string swap + Curve vector synthesis + one-time warnings), R3
`templatesOpen` startup assert.

### 4(c) Step 16–20 plan — CONFIRMED (with contingency)

| Step | Scope |
|---|---|
| 16 | Removals (registry rows, gestures, kind lists, vector.js/design_ir branches, glyphs, knife UI) + R3 (`templatesOpen:false` + objectName + headless assert) + remap-on-load migration tests |
| 17 | R1 (chrome anchors/z) + R2 (toolbox pagination) |
| 18 | R5 (rotation-aware clamp) + R6 (zero-delta + threshold constant) + R10 (if screenshot has arrived) |
| 19 | R8 (segment cache/throttle/prewarm) |
| 20 | R4 (stroke/fill — screenshot-gated) + R7 (polygon midpoint handles) + R9 (Pen Shift snap) + R10 (if it slipped from 18) |

Contingency: R4 and R10 sections above ship **OPEN** pending the user's screenshots;
they attach to their listed step on arrival (R10 → 18 or 20, R4 → 20) with no
dependency reordering. No step pushes — commit only.

---

## Deliverable 5 — B1–B6 closure (Step 35)

All six B-list reports (first catalogued in the Step-25 diagnosis table) are
closed. Marker style follows R4 above. Added by Step 35 — this section is also
the consolidated B1–B6 status record (the "README" offer, applied in-repo).

| Item | Status | Step cite |
|---|---|---|
| **B1** — vertical-drag text bend renders elliptical, not circular | **RESOLVED (Step 27)** | true-arc math `R=(s²/4+h²)/(2|h|)`, `A` commands in canvas/export/refit |
| **B2** — shape paint black-fills at zoom-in with selection + Shape tool | **RESOLVED (Steps 33–34)** | `54e35fd` + `a29b7c8` (squashed on origin as `a9546cd` — retest passed) |
| **B3** — Shape press doesn't select an unselected shape; flipped shapes inert | **RESOLVED (Step 26)** | press hit-switch + flip-aware edit path (Step 26 Fix 1) |
| **B4** — polygon midpoint grips: per-edge drag, 0.45 clamp | **RESOLVED (Steps 25–26)** | uniform drag + Shape gating (`3c3dd5d`), clamp 0.99 both paths (Step 26 Fix 0) |
| **B5** — Pen paths bezier-smoothed; nodes carry `curve:50` | **RESOLVED (Step 26)** | `[x,y,0,0]` points + forced `curve:0` (Step 26 Fix 2) |
| **B6** — crop needs Pick-first (crop press dead without a selection) | **RESOLVED (Step 30)** | `49223cf` "crop tool works" (squash of `034f49a`) |

One-line root causes:

- **B2:** an alpha-0 `QQuickRectangle` fill (`color:"transparent"` guide
  Rectangles) renders **opaque black on the QA GPU in device-size windows** —
  offscreen/software renders alpha-0 correctly, so it was GPU-only and no
  probe here could reproduce it. Every guide is now a stroke-only `VS.Shape`
  (Steps 33–34), the last alpha-0 item anywhere (`previewLayer`) is an
  `Item` (Step 35a), and a repo-wide grep bans the class.
- **B6:** the **crop press had no hit-switch** — a Crop drag only resolved a
  target when `selectedShape` was already set (Pick-first), so pressing over
  a shape with nothing selected did nothing; Step 30 hit-tests the press with
  the B3 bbox loop and switches the target *before* the drag begins.

---

## Open items

1. **R4** — RESOLVED Step 21 (dark-fill data + stale pre-crop chrome; single-source
   chrome fix + zoom-invariance regression).
2. **R10** — RESOLVED Step 21 (crop frame default + single-source outline/grips;
   parity tests fail pre-fix).
3. **B2** — RESOLVED Steps 33–34 (alpha-0 `QQuickRectangle` guide fill → GPU
   black in device-size window; guides now stroke-only Shapes; `a9546cd`
   retest passed).
4. **B6** — RESOLVED Step 30 (crop press had no hit-switch; the press now
   resolves the target before the drag).
5. Push is impossible from this sandbox (no credentials) — every step commits only.
