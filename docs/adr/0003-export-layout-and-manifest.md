# ADR 0003: Export layout: `pages/<slug>/` and `design-manifest.json`

Status: accepted (Step 2, P1)

## Context

Earlier exports wrote one flat HTML file with inline per-page CSS and a single
runtime blob. Section ids came from Python object identity, so they changed on
every export and could not be diffed. Developers and AI agents need a stable
structure they can read and restructure.

## Decision

HTML family (browser-delivered, static or runtime):

```
index.html                       page list (links to pages/<slug>/index.html)
styles/tokens.css                shared design tokens + motion keyframes
pages/<slug>/index.html          one document per page
pages/<slug>/styles.css          page-scoped rules (keyframes stripped out)
pages/<slug>/scripts.js          page runtime (ES module when browser-delivered)
design-manifest.json             IR: pages, items, boxes, tracks, tokens, plan
design.json                      the exported design record
assets/                          bundled icons, licence notices, referenced files
README.md                        tier, mode, warnings, missing roles, page list
```

Component families (React/Vue/Svelte) write `src/pages/`, `src/styles/`,
`src/runtime/` and `src/App.*`. Template families (EJS/Pug/Jinja/Blade) write
`views/` or `templates/` plus `public/`. Express stacks add `package.json`,
Flask stacks add `requirements.txt`, and `README.md` carries the exact run
command per server. Both are described in `README.md`.

1. **Stable ids.** `content_hash.hash_tree` gives each node a SHA-256 content
   hash (16 hex) over canonical geometry, role, text, style, vector and
   children. It excludes uid, label, selection, lock, hidden and interactions.
   DOM `id` is `sec-<12 hex>` and is suffixed `-2`, `-3` … when identical
   content repeats on a page. `data-section-hash` carries the full hash.
2. **Manifest.** `design-manifest.json` carries `stackPlan`, `exportMode`,
   `staticNoJs`, `approved`, `tier` and the per-item `id` / `contentHash`.
3. **Deterministic output.** Byte-identical re-exports are enforced by
   `tests/test_export_golden.py`. Regenerate with
   `tests/golden/regenerate.py` only for intentional changes.
4. **Clean folder first.** Managed or merged output blocks are deferred until
   a hand-edit policy is decided.

## Consequences

- An unrelated edit leaves the content hashes of sibling sections unchanged.
  This is proven in `tests/test_content_hash.py`.
- Path names are slugs of page names. Duplicate names get a suffix.
- The manifest is versioned by its contents, not a separate schema number.
