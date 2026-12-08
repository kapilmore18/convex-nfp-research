"""
Phase 0, part 2: the union share split by TIMING REGIME.

The headline spike number mixes two regimes. It shouldn't. Decomposition is
paid once per part and amortises to nothing across the P^2 x R matrix, so:

  COLD regime      : decompose + minkowski + union
  AMORTISED regime : minkowski + union only  (pieces cached)

And it corrects for the Python/C++ asymmetry. Decomposition and the
Minkowski merge are interpreted; the union is compiled. To estimate the C++
picture we scale the interpreted stages down by a speedup factor and
recompute. SPEEDUP=40 is a deliberately CONSERVATIVE figure for tight
integer polygon code moved from CPython to C++ (typical range 50-150x), so
the resulting union share is an underestimate.
"""

import time
import statistics
import pyclipr
from geom import hertel_mehlhorn, minkowski_convex, reflect
import synth
from spike import build_cases, union_clipper2

SPEEDUP = 40.0


def measure(A, B, reps=5):
    best = None
    for _ in range(reps):
        t0 = time.perf_counter()
        Ap = hertel_mehlhorn(A)
        Bp = hertel_mehlhorn(reflect(B))
        t_dec = time.perf_counter() - t0

        t0 = time.perf_counter()
        sums = [s for a in Ap for b in Bp
                if len(s := minkowski_convex(a, b)) >= 3]
        t_mink = time.perf_counter() - t0

        t0 = time.perf_counter()
        union_clipper2(sums)
        t_uni = time.perf_counter() - t0

        if best is None or (t_dec + t_mink + t_uni) < sum(best[:3]):
            best = (t_dec, t_mink, t_uni, len(Ap), len(Bp), len(sums))
    return best


print("=" * 94)
print("PHASE 0 PART 2 -- union share by regime   (Clipper2 union)")
print("=" * 94)
print(f"{'case':<24}{'pairs':>7}{'dec ms':>9}{'mink ms':>9}{'uni ms':>9}"
      f"{'COLD u%':>10}{'AMORT u%':>10}{'C++COLD':>9}{'C++AMORT':>10}")
print("-" * 94)

cold, amort, cpp_cold, cpp_amort = [], [], [], []
for name, A, B in build_cases():
    d, m, u, mp, np_, pr = measure(A, B)
    c = 100 * u / (d + m + u)
    a = 100 * u / (m + u)
    cc = 100 * u / (d / SPEEDUP + m / SPEEDUP + u)
    ca = 100 * u / (m / SPEEDUP + u)
    cold.append(c); amort.append(a); cpp_cold.append(cc); cpp_amort.append(ca)
    print(f"{name:<24}{pr:>7}{d*1000:>9.2f}{m*1000:>9.2f}{u*1000:>9.2f}"
          f"{c:>9.1f}%{a:>9.1f}%{cc:>8.1f}%{ca:>9.1f}%")

print("-" * 94)
f = lambda v: f"mean {statistics.mean(v):5.1f}%  median {statistics.median(v):5.1f}%"
print(f"COLD      (python) : {f(cold)}")
print(f"AMORTISED (python) : {f(amort)}")
print(f"COLD      (C++ est): {f(cpp_cold)}")
print(f"AMORTISED (C++ est): {f(cpp_amort)}")
print("=" * 94)

# ---- how badly does GEOS lose? locks the union engine decision
print("\nunion engine head-to-head (total pipeline ms, best of 5)")
print("-" * 60)
from spike import nfp_decomp, union_geos
tot_g = tot_c = 0.0
for name, A, B in build_cases():
    _, tg, _ = nfp_decomp(A, B, union_geos)
    _, tc, _ = nfp_decomp(A, B, union_clipper2)
    tot_g += tg['union']; tot_c += tc['union']
print(f"  GEOS   total union time : {tot_g*1000:8.1f} ms")
print(f"  Clipper2 total union time: {tot_c*1000:8.1f} ms")
print(f"  Clipper2 is {tot_g/tot_c:.1f}x faster on the union stage")
