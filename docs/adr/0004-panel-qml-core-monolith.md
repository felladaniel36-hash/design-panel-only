# ADR 0004: Panel.qml keeps its canvas core (accepted debt)

Status: accepted (Step 10)

## Context

Product-bible P2 targeted "no file over ~1,000 lines" via a Panel.qml split.
Full inventory (Step 9B, brace-matched, depth-validated): 3,454 lines =
viewport Item 1,434 (41.5%) + root state/functions 1,175 + chrome ~845 +
shell. Coupling evidence: viewport holds 9 ids consumed across the file
(pointer, design, flow, surface, renderedObjects, handleDrag, heightDrag,
segmentPointer, viewport) and 73 unqualified root-member references; root
functions are the canvas API. EASY+MEDIUM extraction removes only ~124 lines;
even all chrome leaves ~2,600.

## Decision

1. Inline components (DockTab) extract to sibling files — done here.
2. The viewport Item, shortcuts and root state stay in Panel.qml.
3. Chrome extraction (propertyBar/layers/documentBar/…) is deferred until a
   QML interaction test harness exists — load smoke cannot catch menu/dialog
   wiring regressions.

## Consequences

- Panel.qml is accepted at >1,000 lines until either (a) a redesign lifts
  selection/pointer state into a context object, or (b) an interaction
  harness (e.g. qmltestrunner) gates extractions.
- Revisit when either (a) or (b) is funded; inventory lives in Step 9B report.
