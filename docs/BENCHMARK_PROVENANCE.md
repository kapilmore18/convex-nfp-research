# Benchmark Provenance

## 1. Source Archive

All published timing tables in the README and `docs/reports/NFP_Final_Illustrated_Report.pdf` are derived from `reports/backend-comparison.json` (which merges `reports/matrix-part1.json` through `reports/matrix-part5.json`).

- **Recorded Date:** 27 September 2026 UTC
- **Recorded Environment:** Linux x86-64, Python `3.13.5`, Shapely `2.1.2`, GEOS `3.13.1` (CPU/RAM/power mode unspecified)
- **Matrix Coverage:** 19 shape pairs (9 synthetic presets in `data/presets.json` + 10 deterministic holdout pairs in `tools/benchmark_backend.py`) × 3 decomposers × 3 GEOS union modes × 2 preparation modes = **342 attempted configurations**:
  - **320 completed** with zero recorded area/boundary differences against the comparison oracle.
  - **22 sequential-mode configurations** were rejected by the `256`-sum sequential union limit.

## 2. Extraction Rules

Current-model medians in the README use:
- `row.enhanced_ms` (median of the 9 observations in `row.samples_ms.enhanced`)
- `row.enhanced_stats.raw_pairs` (component-pair count)
- `row.config`: `decomposer="bayazit"`, `union="geos"`, `union_mode="batch"`, `scale=10000`, `rotB=0`, `reuse_result=False`, `dedup=False`, `prune=False`, `preview_sums=False`
- `row.mode`: `"cold"` (includes input validation and part preparation) vs. `"prepared"` (reuses checked/prepared parts; excludes 1 warm-up; still computes fresh pair sums and union)
