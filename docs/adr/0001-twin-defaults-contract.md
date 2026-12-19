# ADR 0001: Node metadata twins and defaults contract

Status: accepted (Step 2, P2)

## Context

Each node carries three dictionary roles (`event`, `behaviour`, `handoff`).
The QML canvas also writes JSON-string twins (`eventJson`, `behaviourJson`,
`handoffJson`) because QML bindings and the transport layer are string-based.
Two writers meant the two copies could drift, and legacy or hand-written
projects omit keys that the canvas always sets. Both caused reopen bugs: stale
values, missing keys, and renders that raised `KeyError`.

## Decision

1. **Dictionary roles are canonical.** `project_io`, the exporters and the
   live preview read `event` / `behaviour` / `handoff`.
2. **Twins are transport only.** `twins.reconcile_twin` merges a string twin
   into its dictionary (string wins conflicting keys by default; canonical-only
   keys survive). Twins are stripped before any save
   (`project_io.canonicalize_node`, `twins.canonical_node_twins`).
3. **One defaults table.** `design_editor/node_defaults.py` is generated from
   `tools.js` (`scripts/gen_node_defaults.js`). `tests/test_node_defaults.py`
   is a parity gate. `with_defaults(node)` is applied at the render boundary,
   in `design_ir.build_ir`, in `stack_export.write_folder`, and on reopen
   (`project_io._fill_missing_defaults`).
4. **Identity is never defaulted.** `uid` is excluded from defaults, so a
   missing uid stays missing and fails validation rather than becoming `''`.
   Transport twins are excluded from defaults, so `…Json` keys cannot come back
   on save.
5. **Reopen is idempotent.** Load → save → load produces byte-identical JSON
   (`tests/test_reopen_defaults.py`).

## Consequences

- A minimal legacy node renders identically to a canvas node.
- Adding a new node field means updating `tools.js` and regenerating
  `node_defaults.py`; the parity test fails until both match.
- Twin decode errors name the node uid (`TwinDecodeError`).
