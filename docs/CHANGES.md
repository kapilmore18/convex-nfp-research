# Backend 1.2 changes

The canvas, existing controls, style block, supplementary CSS, presets, algorithm
menu labels/values, dependency manifests and entry-point filenames remain the
same as the delivered 1.1 project. Tests verify those contracts.

New backend changes:

- Priority-preserving reflex diagonal search, without a complete sort or duplicate symmetric candidates.
- Exact integer oriented-boundary partition certificate instead of a separate GEOS validation union.
- Convexity validation rejects multi-winding star rings.
- Branch-light Minkowski merge, exact rectangle shortcut, and within-request reuse of translated-congruent edge-family sums.
- Compiled bulk GEOS polygon creation and array-dispatched spatial tree levels.
- Reused strict input validation under the existing preparation-reuse control.
- Cached exact half-planes for optional containment pruning.
- Faster contour conversion; explicit hole topology; exact winding signs for Clipper integer-grid contours.
- Optional swapped-pair result-cache reuse, clearly labelled.
- Full service timing includes diagnostics assembly.

New presentation additions are confined to existing expandable sections:
**backend execution details** and **compare previous / enhanced backend**.
The latter uses actual preserved 1.1 code, three matched samples per version and
no final-result cache. Neither comparison runs automatically.

See `BACKEND_DESIGN.md` for the correctness argument, limits and trade-offs;
`../reports/TEST_REPORT.md` for current evidence. The following is the historical
1.1 change record, retained for provenance, not a description of 1.2's partition
checker.

---

# Change record: V1 UI and logic

## Presentation retained

The source is the uploaded `nfp_prototype.zip`, also present inside `files (2).zip`.
The direct copies of its server, engine, decomposition, geometry, fixtures and
HTML were compared and found identical. `reference_v1/` preserves all 17 files.
The entire original `<style>` block is unchanged. The main canvas, legend,
sidebar, original nine fixtures, draw controls, algorithm controls, quarter-turn
rotation and stage-bar colour scheme remain. New controls are collapsed sections
or small canvas tools, not a replacement dashboard.

## Frontend corrections

- Freeze the drawing transform while vertices are added; account for CSS canvas
  scaling when converting pointer coordinates.
- Draw rotated B and BOTH sets of convex pieces, not an unrotated B / A-only overlay.
- Use the inverse quarter-turn when dragging or drawing B.
- Clear stale geometry and metrics when a computational input changes.
- Disable controls while a request runs, reject stale responses, show recoverable
  inline errors and refuse to start duplicate calculations.
- Add explicit generators, coordinate edits, draw finish/undo/cancel, imports,
  exports, optional pair sums and a clearly labelled visual translation probe.
- Keep all dependencies local; there are no CDN scripts, fonts, polling loops or
  analytics endpoints in the application.

## Geometry changes

- Input validation before and after quantization; no `buffer(0)` repair of input.
- Linked-ring ear clipping with bounded progress and exact integer area checks.
- Edge-adjacency-driven convex merging instead of repeated all-piece scans.
- Integer cone tests and segment-intersection checks for the reflex heuristic.
- Never return a concave fallback or incomplete triangulation as valid pieces.
- Verify each decomposition's convexity, exact summed integer area and geometric
  coverage before using it. Coverage verification uses a floating tolerance;
  it is a guard, not a formal exact-arithmetic proof of the full pipeline.
- Prepare each component's ordered edges and reflected rotations for reuse.
- Geometry-keyed, bounded preparation caches; optional, separately labelled
  NFP-result caches. Reuse includes translated input parts with identical local
  quantized geometry. Cache storage never aliases mutable browser output arrays.
- Convex-pair union bypass, optional exact duplicate filtering and safe subset
  pruning with a stop-early work cap.
- Batch, eight-way spatial tree and sequential reference unions.
- Reconstruct Clipper2 holes by signed winding and whole-hole containment.
  Nested islands are handled as independent shells, not incorrectly assigned
  as the enclosing shell of a larger hole.
- One calculation per click; all native-to-polygon conversions are timed.

## What was not changed into a different research claim

The decomposition approach remains the project approach. There is no trained
model, approximation by convex hull, rasterisation, implicit CGAL fallback or
claim that the custom HM/Bayazit-style algorithms are optimal. The lightweight
update does not claim to be the fully native C++ v0.2 engine, nor an industrial
sheet-nesting optimiser. Scope and numerical limitations are in README.md.
