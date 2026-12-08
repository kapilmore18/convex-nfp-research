# Architecture & Algorithmic Design (V1 Enhanced 1.2)

## 1. Mathematical Formulation

Given a fixed filled polygon $A$ and a moving filled polygon $B$ rotated by a quarter turn $R_q$ ($q \in \{0, 1, 2, 3\}$) about the origin, the No-Fit Polygon (NFP) in translation space is:

$$C_q = \{ t : A \cap (R_q B + t) \neq \varnothing \} = A \oplus (-R_q B) = \bigcup_{i, j} \left[ A_i \oplus (-R_q B_j) \right]$$

where $\{A_i\}_{i=1}^m$ and $\{B_j\}_{j=1}^n$ are verified convex decompositions of $A$ and $B$, respectively, and $-R_q B_j$ reflects $B_j$ through the origin.

---

## 2. Processing Pipeline

| Stage | Module & Entry Points | Behavior |
|---|---|---|
| **1. Validation & Quantization** | `geometry.py`: `parse_points`, `normalize`, `clean` | Rejects nonfinite numbers, booleans, invalid types, >128 vertices, self-intersections, and rounding-induced collapse. Quantizes coordinates to an integer grid $S \in \{10^2, 10^3, 10^4, 10^5, 10^6\}$. |
| **2. Anchor Normalization** | `geometry.py`: `canonical`; `nfp.py`: `NFPService.compute` | Subtracts a stable anchor vertex (`a0`, `b0`) so translated copies share prepared geometry, then restores output coordinates via `(local_sum + a0 - Rq(b0)) / S`. |
| **3. Convex Decomposition** | `geometry.py`: `triangulate`, `hertel_mehlhorn`, `bayazit` | **Ear-clipping triangulation** ($N-2$ triangles), **HM-style** greedy neighbor merging, or **Bayazit-style** prioritized reflex splitting (two-corner-resolving cuts first, checked triangulation fallback). Already-convex inputs remain one piece. |
| **4. Partition Certificate** | `geometry.py`: `checked_decomposition`, `partition_boundary_matches` | Verifies positive area, CCW orientation, convexity of every piece, total area equality, and exact cancellation of located, directed internal edges (including subdivided collinear intervals). |
| **5. Convex-Pair Sums** | `geometry.py`: `prepare_convex`, `minkowski_prepared` | Linear $O(p + q)$ angular edge merging for convex pairs, plus exact interval-endpoint calculation for axis-aligned rectangles. |
| **6. Template & Cache Reuse** | `nfp.py`: `pair_sums`, `NFPService.compute` | Identifies translated-congruent components via ordered integer edge vectors (applied when $\ge 16$ pairs and unique-family pairs $\le 65\%$ of $m \times n$). Supports bounded input, prepared-part, and optional result caches (including swapped-pair reflection). |
| **7. Optional Filtering** | `nfp.py`: `_prune` | Optional exact integer-ring deduplication and bounded convex containment pruning (20,000-comparison budget; unproved candidates are retained). |
| **8. Boolean Union & Holes** | `backends.py`: `union_regions`, `paths_to_geometry`, `rings` | Executes GEOS (Shapely) or optional Clipper2 (`pyclipr`) using `batch`, `tree` (groups of up to 8), or `sequential` ($\le 256$ sums) grouping. Classifies shells and holes separately with whole-hole ownership assignment. |
| **9. Local HTTP & UI** | `server.py`, `static/app.js` | Loopback HTTP server (`127.0.0.1:5000`) with JSON POST limits (512 KiB), Host/Origin checks, single-active-calculation enforcement, and cooperative 6 s compute budget. |

---

## 3. Operating Limits & Safeguards

- **Polygon Size:** 3–128 effective vertices per input; simple, hole-free polygons only.
- **Coordinate Bounds:** `|coord| * scale <= 10^12`.
- **Workload Caps:** Max `4,096` component pairs, `60,000` potential sweep edges, `256` retained sums in sequential union mode, `120` rings in optional pair preview (never truncates actual NFP output).
- **Cache Capacities:** 32 input-validation entries (weight 5,000), 32 prepared-part entries (weight 20,000), 8 final-result entries (weight 40,000).
- **Work Control:** 1 active calculation per local server; cooperative 6-second compute budget (20-second budget for explicit `/api/benchmark` comparisons).
