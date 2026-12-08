"""
Phase 1 test instances: 5 fixed pairs, frozen.

These are stand-ins for ESICUP instances, chosen to span the difficulty axes
the complexity model cares about -- NOT to look like real parts. Each pair
isolates something:

  I1 convex x convex     baseline; m=n=1, no union work at all
  I2 concave x convex     m>1, n=1 -- pure "A decomposes" case
  I3 concave x concave     m>1, n>1 -- the m*n blow-up starts
  I4 high-reflex x convex  many pieces from one part, few from the other
  I5 high-reflex x high-reflex  worst case; union input is large

Frozen on purpose: every optimisation from here is measured against these
exact numbers, so they must not drift. Real ESICUP instances get APPENDED
as I6.. when the files arrive; these five stay.
"""

import synth
from geom import ensure_ccw, dedupe, reflex_count

# Fixed-point scale. The Minkowski stage is exact at any S; the UNION stage
# snaps boundary intersection points to the integer grid, so S bounds overall
# accuracy. Measured relative error vs GEOS: S=100 -> 1.4e-4, S=1e3 -> 1.3e-5,
# S=1e4 -> 6.7e-7, S=1e5 -> 1.5e-7. S=1e4 keeps us sub-ppm with int64 headroom
# to spare (coords ~1e8, Minkowski sums stay well inside 9.2e18).
S = 10000


def _p(pts):
    return dedupe(ensure_ccw([(int(round(x * S)), int(round(y * S)))
                              for x, y in pts]))


def i1_convex_convex():
    A = _p([(0, 0), (8, 0), (10, 5), (6, 9), (1, 7)])
    B = _p([(0, 0), (4, 0), (5, 3), (2, 4)])
    return A, B


def i2_concave_convex():
    A = _p([(0, 0), (10, 0), (10, 3), (4, 3), (4, 6), (10, 6),
            (10, 9), (0, 9)])          # C-channel, 2 reflex
    B = _p([(0, 0), (3, 0), (3, 2), (0, 2)])
    return A, B


def i3_concave_concave():
    A = _p([(0, 0), (9, 0), (9, 8), (6, 8), (6, 3), (3, 3), (3, 8), (0, 8)])
    B = _p([(0, 0), (5, 0), (5, 4), (3, 4), (3, 2), (2, 2), (2, 4), (0, 4)])
    return A, B


def i4_highreflex_convex():
    A = synth.comb(n_slots=5, width=1200, height=700, slot_depth=450, S=S//100)
    B = _p([(0, 0), (3, 0), (4, 2), (1, 3)])
    return A, B


def i5_highreflex_highreflex():
    A = synth.gear(teeth=9, r_out=520, r_in=330, S=S//100)
    B = synth.comb(n_slots=3, width=520, height=300, slot_depth=180, S=S//100)
    return A, B


INSTANCES = [
    ("I1 convex x convex",       i1_convex_convex),
    ("I2 concave x convex",      i2_concave_convex),
    ("I3 concave x concave",     i3_concave_concave),
    ("I4 hi-reflex x convex",    i4_highreflex_convex),
    ("I5 hi-reflex x hi-reflex", i5_highreflex_highreflex),
]


def load_all():
    out = []
    for name, fn in INSTANCES:
        A, B = fn()
        out.append((name, A, B))
    return out


if __name__ == '__main__':
    print(f"{'instance':<28}{'N_A':>5}{'r_A':>5}{'N_B':>5}{'r_B':>5}")
    print("-" * 48)
    for name, A, B in load_all():
        print(f"{name:<28}{len(A):>5}{reflex_count(A):>5}"
              f"{len(B):>5}{reflex_count(B):>5}")


# ------------------------------------------------------------------
# Phase 2: HARD instances. I1-I5 are correctness fixtures and barely
# stress anything. These exist to make the m*n term hurt, so the
# optimisation ladder is measured against real cost rather than noise.
# ------------------------------------------------------------------

def i6_gear_x_gear():
    return (synth.gear(12, 520, 330, S=S // 100),
            synth.gear(8, 300, 190, S=S // 100))


def i7_comb_x_comb():
    return (synth.comb(8, 1400, 800, 520, S=S // 100),
            synth.comb(5, 600, 340, 210, S=S // 100))


def i8_zigzag_x_gear():
    return (synth.zigzag(10, 1400, 600, 240, S=S // 100),
            synth.gear(10, 320, 200, S=S // 100))


def i9_gear_x_comb_big():
    return (synth.gear(16, 620, 400, S=S // 100),
            synth.comb(6, 700, 400, 260, S=S // 100))


HARD = [
    ("H1 gear12 x gear8",   i6_gear_x_gear),
    ("H2 comb8 x comb5",    i7_comb_x_comb),
    ("H3 zigzag10 x gear10", i8_zigzag_x_gear),
    ("H4 gear16 x comb6",   i9_gear_x_comb_big),
]


def load_hard():
    return [(n, *f()) for n, f in HARD]


def load_full():
    return load_all() + load_hard()
