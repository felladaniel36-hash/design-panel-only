# Step 2 progress

Branch: `step-2-p0` (off `main` `d075933`).

## Committed

`a5c4279` — P0.1 + P0.2 + P0.3 + P0.4 as below.

## P0.1 — hygiene + tests

- `.gitignore` added; 26 tracked `__pycache__/*.pyc` purged.
- `pytest.ini`, `tests/` with `conftest.py`, `helpers.py`.
- 56 tests, all green: catalog parity, project_io round-trip/migration,
  twins, design_ir grid math, stack_export (folder shape, `.ts` ban, golden
  byte-identical, `node --check`), offscreen QML smoke.
- Run: `QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ -q`
- `tests/test_qml_smoke.py` installs a `qt.messageHandler` and fails on
  binding loops / undefined roles / failed assigns.

## P0.2 — registry contract, `.ts` ban, mobile grid

- `stack_registry.py`: `ExportTier` (`full`/`baseline`/`handoff_only`),
  `resolve_stack(selection, mode, static_no_js)` → `{approved, tier,
  missing_roles, warnings, plan}`, `CATALOG_ALIASES` + `catalog_token()`,
  `normalize_tokens()`, `triad_roles()`, `browserDelivered` +
  `browser_script_extension()`.
- Silent-fallback ban: unmapped tokens produce `notes` + a downgraded tier.
- `stack_export.py`: browser-delivered stacks always emit `.js`; `html_page`
  raises on a `.ts` href; `module_script` derived from the final extension.
- `design_ir.py`: `grid_params(ref_width)` viewport-aware tracks
  (≤480 → 4 cols, 12–16 gutter, 16–24 padding, clamped positive columnWidth).

## P0.3 — setup dialog gate

- `stack_approval.py`: `StackApproval` Qt bridge (`resolve`, `catalog`),
  exposed as `stackApproval` in `backend.py`.
- `Panel.qml` setup dialog: Create disabled until name + `approved`, tier
  badge, missing-role chips, warning banner, Static/No-JS toggle, mobile
  capability badge copy, `panel.staticNoJs` threaded into `sourcePayload()`.

## P0.4 — QML fixes

- `tools.js`: `caption`/`padding`/`tint` defaults added.
- `Panel.qml` `itemModel`: binding loop removed — imperative
  `refreshItemModel()` on `stateChanged` + `pickRevision`.
- Asset preload: 250 ms repeating timer replaced with per-generation
  `preloadAssetsForGeneration()`.
- Offscreen smoke is warning-free on load, project open, and setup dialog.

## Bugs found and fixed during P0

- v1→v2 migration left pixel `x/y/w/h` (rendered at 0,0, zero size). Now
  normalized to `sx/sy/sw/sh` and legacy keys dropped.
- `Vue + Sass` was unmapped (catalog name is "Sass (SCSS)").
- `React + TypeScript` looked structure-less; triad now reads resolved roles.

## P0 review pass (commit `ee05859`)

- Parity gate is bidirectional: no orphaned aliases, and every unmapped catalog
  entry must warn and never resolve to an approved full export.
- `static_no_js` is part of the project envelope (`project_io`), restored on
  open, recorded in `design-manifest.json` (`exportMode`/`staticNoJs`/`tier`/
  `approved`) and in the README tier/mode block.
- The QML smoke gate fails on *any* Qt warning in the full `create_window` path
  (load, project open, setup dialog). Found and fixed a real bug:
  `QQuickStyle.setStyle` was re-applied per window, which warns once Qt Quick
  Controls 2 is imported.

## P1 (commit pending)

1. **Deterministic ids + hashes** — `design_editor/content_hash.py`:
   `canonical_node`, `content_hash`, `section_id`, `hash_tree`, `attach_hashes`.
   Content-addressed over kind/role/semantic/geometry/text/style/children;
   excludes uid, label, lock, hidden, parentUid, event/behaviour/handoff,
   template flags and responsive overrides. Wired into `design_ir.build_ir`,
   `manifest_from_ir`, and the emitted markup (`id="sec-…"` beside
   `data-layer`). Test proves sibling edits leave other hashes untouched and
   child edits move the parent.
2. **Page-by-page folders** — the HTML family now emits
   `pages/<slug>/index.html`, `pages/<slug>/styles.css`,
   `pages/<slug>/scripts.js`, plus a shared `styles/tokens.css` (design tokens
   + motion keyframes, extracted from the page sheets). README reflects tier
   and mode.
3. **Debounced live inspector** — `design_editor/live_preview.py` (`LivePreview`,
   400 ms coalescing, clamped to 300–500 ms) over
   `export_design.render_selection_preview` / `preview_summary`, which call the
   same `page_document` / `_render_page` path as a full export. Exposed as
   `livePreview`; Panel.qml restarts the timer on selection/page/scene changes
   and shows the summary in the Properties dock.

### Bug found during P1

Minimal/legacy project nodes (missing `padding`, `caption`, `tint`, …) crashed
the renderer with a `KeyError`. Added `design_editor/node_defaults.py`
(generated from `tools.js` by `scripts/gen_node_defaults.js`) and applied it at
the render boundary (`_render_page`), in `design_ir.build_ir` and
`stack_export.write_folder`. `tests/test_node_defaults.py` is a parity gate
between the JS and Python tables.

## Not yet done (P2)

- Split `export_design.py` done (Step 9a); Panel.qml core accepted as debt per
  docs/adr/0004 (chrome extraction deferred pending a QML interaction harness).
- GoogleFontPicker sample fetches ignore errors (`!error` gates); explicit
  applies already surface via the status line — backlog a picker-level message.
- Cosmetic: _SymbolRequest still carries inert False-consumer branches from
  the removed explicit-fetch API; clean up when asset_controller gains deeper
  tests.

