# Backend 1.2: what changed, and why it is safe

The presentation and the user's algorithm choices remain the V1 contract. This is
an improvement of the delivered **1.1 Python backend**, not a replacement with a
C++ service, a learned model, a raster approximation, or an automatic algorithm
selector. The selected decomposition and union strategy remain in effect.

## 1. The unchanged geometric computation

For input simple polygons A and B, and the selected quarter-turn R, compute:

`NFP(A, B) = A + (-R B) = union(i,j) [ A_i + (-R B_j) ]`.

The result is the region of translations of B, with shells and holes represented
separately. Rotation is about (0,0). No material unit, kerf or clearance is inferred.
Input holes and non-quarter-turn rotations remain outside the input contract.

The number of component pairs is still m*n. A faster implementation does not
justify discarding a component pair on an unproved visibility assumption.
Duplicate/subset removal is used only when its existing checkbox is selected.
The optional pair-sum overlay is truncated to 120 rings, not the calculation.

## 2. Priority-preserving reflex search

Version 1.1 enumerated all reflex-to-vertex candidate diagonals, scored them,
sorted the complete list, and then tested visibility in score order.

Version 1.2 first considers cuts that resolve two reflex vertices. They have
strictly higher priority under the **existing** scoring rule. It tests those in
the same distance/index order, and only constructs lower-priority candidates if
no higher-priority cut is visible. Symmetric reflex/reflex candidates are visited
once. A heap supplies the best candidates without sorting the entire remaining
list. Cone and segment predicates remain exact integer operations.

This is a search-order optimization, not a new decomposition heuristic. Tests
compare the actual canonical pieces against the unchanged previous reflex code
on the supplied parts and 42 deterministic additional simple polygons. There is
no reduced search budget, skipped visibility test, or concave fallback.

## 3. Exact partition certificate instead of a validation union

The previous cold preparation performed a separate GEOS union of every
component and a symmetric-difference check. The new checker avoids that Boolean
operation. It verifies:

1. Every component is a positive-area, genuinely convex, CCW ring. The convexity
   check also requires one winding of its edge directions; nonnegative turns
   alone would incorrectly accept a multi-winding pentagram.
2. The sum of the doubled integer component areas equals the input's doubled area.
3. The **sum of oriented component boundaries equals the input boundary**.

For item 3, each integer edge is assigned to a primitive integer direction
`u=(dx/g,dy/g)` and a supporting line `c=u_x*y-u_y*x`. Direction is canonicalized
so geometrically identical supporting lines share a dictionary key. Projection
`t=u_x*x+u_y*y` describes its interval on that line. Signed endpoint events encode
that oriented interval. Add every component edge and subtract every input edge.
All event coefficients must cancel exactly. This handles one long edge opposite
several shorter collinear edges, not just identical endpoint pairs.

### Why this certifies the partition

This argument assumes the normalized input is simple and each accepted component
is a simple convex CCW polygon. Away from the boundaries, a polygon's indicator
is its boundary's winding number. Equal oriented boundary chains imply equal
winding functions, because both functions vanish outside the bounded shapes.
Thus the sum of component indicators equals the input indicator. An exterior
component, an interior gap, or overlapping component interiors would violate
that equality. Taking closures recovers the closed polygonal regions.

The code realizes this argument with arbitrary-precision Python integers. The
independent tests still union the pieces through GEOS and check coverage, so
correctness tests do not rely solely on the new certificate. Deliberate equal-
area overlap/gap and collinear-subdivision cases test what an area-only check
would miss. This certificate concerns the **integer-grid partition**, not the
entire finite-precision NFP pipeline or a manufacturing tolerance guarantee.

## 4. Faster convex pair kernels without changing pair coverage

The generic Minkowski kernel is still the linear, angular edge merge. Its main
loop no longer repeats both exhaustion checks for every emitted edge; remaining
edges are appended by tail loops. When both prepared components are axis-aligned
rectangles, the four sums of their interval endpoints give the exact result.
This rectangle shortcut is never applied to a concave part's bounding box.

A second optimization applies to repeated component shapes. Ordered integer edge
vectors identify translated-congruent convex pieces. Within one request, a sum
of an edge-family pair can be computed once relative to the combined support
point and translated for subsequent occurrences. All pair rings are still
emitted in the original pair order. The optimization activates only for at least
16 pairs and sufficiently many repeated edge families; otherwise it takes the
ordinary loop. This conservative threshold avoids dictionary setup on tiny or
mostly unique inputs. It is not a fitted predictor or an algorithm switch.

For component vertex totals V_A and V_B, the ordinary pair kernels require
`O(n*V_A + m*V_B)` work. Template reuse can reduce repeated edge comparisons, but
it cannot remove the cost of emitting and unioning all retained pair rings. The
UI reports **convex kernels evaluated** and **translated templates reused**;
these are distinct from final NFP-result cache hits.

## 5. Lower Python overhead around the selected Boolean engine

GEOS batch mode now constructs polygons through Shapely's array API. Equal-length
rings use an array directly; ragged rings use flat coordinates with ring indices.
This avoids a Python Polygon-constructor loop. No coordinates are dropped,
padded as vertices, or simplified. NumPy is already a Shapely dependency.

GEOS tree mode retains the previous centroid ordering and groups of eight. Each
level is dispatched through an array `union_all(..., axis=1)` call. Empty padding
slots are `None`, which union_all ignores. Sequential mode is still sequential
reference union; it is not secretly replaced by batch.

Clipper2 retains its selected batch/tree/sequential operation. Reconstruction
avoids redundant shell objects in the common one-shell case. Multiple shells
still use whole-hole containment, not a representative-point-only assignment.
Contour winding is evaluated with integer arithmetic when the binding returns
integer-grid values in floating containers, preventing cancellation of small
areas at large coordinates. Non-integer adapter inputs are not silently rounded.
The real Clipper2 binary was unavailable in this test environment; adapter tests
are not represented as a substitute for its execution.

## 6. Reuse, bounded memory, and timing

The existing **reuse prepared shapes** control now also reuses validation of an
identical raw coordinate sequence at an identical grid scale. Strict type,
finite-number, range and vertex-count checks still run on every request. This
prevents a cached integer `1` from admitting a boolean `true`, for example.
Changed coordinates or scale require the applicable checks again. Cache entries
are immutable normalized geometry, not aliases to browser-editable arrays.

Caches remain bounded: 32 validation entries, 32 prepared parts, and eight final
results, with additional coordinate-weight limits. There is no background worker,
continuous benchmarking, GPU, compiler installation, or growing disk cache.

Optional result reuse also recognizes the swapped-pair identity:

`A - R_q B = -R_q [ B - R_(-q) A ]`.

The local anchors and final translations are handled separately. All four
quarter-turns, previews, holes, and the original cached result's immutability are
tested. A swapped cache hit is labelled as a cache hit, not a fresh NFP run.

`THIS REQUEST` includes the compute call's validation, preparation, pair kernels,
filtering, union, contour conversion and statistics assembly. It excludes HTTP
JSON encoding, transport and rendering. Browser round-trip time is shown
separately. `NFP STAGES` remains pair kernels + filtering + union.

## 7. Before/after comparison in the unchanged UI

The new button is inside the existing comparison section. It executes the actual
archived 1.1 backend and 1.2 backend with identical shapes, decomposition, union
engine, union strategy, grid, filtering and preview settings. Final-result
caching is always disabled. Three alternating measurements per version are
reported as medians, not a best-of-N minimum. With preparation reuse selected,
one warm-up per backend is excluded and the comparison is labelled prepared.
With that control off, every measured call is cold.

The snapshot is byte-preserved under `reference_previous/`, with SHA-256 checks.
It is loaded only for an explicit comparison. The default compute path never
runs the previous implementation in parallel or in the background. Comparison
also checks validity, region/hole counts, area difference and boundary distance;
a geometry disagreement is not advertised as a successful acceleration.

## 8. What remains uncertain

These changes do not prove one implementation fastest for every possible polygon,
CPU, precision, selected algorithm or union engine. Sequential union remains a
reference mode and can hit its 256-sum cap. The 128-vertex, 4,096-pair, 60,000-edge
and cooperative time limits still apply. A native Boolean call cannot be
interrupted by the cooperative timer. GEOS and Clipper2 retain their numerical
limitations, and input quantization can remove a fine feature.

The report separates measured GEOS evidence, synthetic/custom geometry, skipped
Clipper2 execution, and untested Windows launcher execution. No ESICUP,
libnfporb, CGAL, global optimality or industrial certification result is inferred.
