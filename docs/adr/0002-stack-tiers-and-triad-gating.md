# ADR 0002: Stack export tiers and triad gating

Status: accepted (Step 2, P0.2–P0.3)

## Context

The catalog lists 131 technologies. Before this decision, an unmapped or
native-only selection fell back silently to plain HTML, so the user received
a project that did not match what they chose.

## Decision

1. **`stack_registry.py` is the only source of export capability.**
   `catalog.js` holds display metadata only. A pytest parity gate
   (`tests/test_catalog_registry_parity.py`) checks the two.
2. **One resolver.** `resolve_stack(selection, mode, static_no_js)` returns
   `{approved, tier, missing_roles, warnings, plan}`.
3. **Tiers** (`ExportTier`):
   - `handoff_only`: no selection, or no structure role. No code is written.
   - `baseline`: a required role is missing, the export is static/no-JS, a
     token is unmapped, or the stack is native mobile in Mobile mode (exported
     as responsive web at 390 px, with a warning).
   - `full`: all roles are present and every token is mapped.
4. **Triad gating.** Structure (HTML), style (CSS layer) and runtime (JS/TS
   layer) are read from the **resolved plan**, not the raw selection, so
   `Sass (SCSS)` and `React + TypeScript` match. Component frameworks supply
   their own style and runtime, so they are not asked for an explicit CSS/JS
   layer. Static/no-JS does not require style or runtime roles.
5. **`approved = no missing roles and tier in {full, baseline}`.** The setup
   dialog's Create button needs a name **and** `approved`.
6. **No silent fallback.** An unmapped token adds a warning that names the
   token, and the tier drops to `baseline`. It is never `full`.
7. **Browser delivery.** Browser-delivered stacks always reference `.js`.
   `stack_export.html_page` raises on a `.ts` href.
8. **Static/No-JS is first-class.** It is a flag in the project envelope and
   the manifest (`staticNoJs`, `mode`), so reopening a project keeps the
   audited mode.

## Consequences

- Every export states its tier and warnings in `README.md` and
  `design-manifest.json`.
- Adding a stack means adding a registry row and a catalog entry. The parity
  gate fails until both exist.
- Server selections that differ from the emitted server entry (or that ship
  no server entry) are surfaced as sorted, deterministic notes.
