"""
Synthetic sheet-metal-style parts with a CONTROLLABLE reflex count.

This matters more than it looks. The whole complexity model predicts that
decomposition cost tracks reflex count r, not vertex count N. To test that
we need parts where r and N can be varied independently -- which real
ESICUP instances do not give us. These stay in the suite permanently as the
controlled arm alongside real data.
"""

import math
from geom import ensure_ccw, dedupe


def comb(n_slots=4, width=1000, height=600, slot_depth=380, S=1):
    """Slotted bracket. r = 2 * n_slots. N = 4 + 4 * n_slots."""
    pts = [(0, 0)]
    span = width / (2 * n_slots + 1)
    x = span
    for _ in range(n_slots):
        pts += [(x, 0), (x, slot_depth), (x + span, slot_depth), (x + span, 0)]
        x += 2 * span
    pts += [(width, 0), (width, height), (0, height)]
    pts = [(int(px * S), int(py * S)) for px, py in pts]
    return dedupe(ensure_ccw(pts))


def gear(teeth=8, r_out=500, r_in=340, S=1):
    """Toothed disc. r = teeth. N = 4 * teeth."""
    pts = []
    for k in range(teeth):
        a0 = 2 * math.pi * k / teeth
        step = 2 * math.pi / teeth / 4
        for idx, rad in enumerate((r_in, r_out, r_out, r_in)):
            a = a0 + idx * step
            pts.append((rad * math.cos(a), rad * math.sin(a)))
    pts = [(int(round(px * S)), int(round(py * S))) for px, py in pts]
    return dedupe(ensure_ccw(pts))


def lshape(a=800, b=500, S=1):
    pts = [(0, 0), (a, 0), (a, b), (b, b), (b, a), (0, a)]
    return dedupe(ensure_ccw([(int(x * S), int(y * S)) for x, y in pts]))


def rect(w=400, h=300, S=1):
    return dedupe(ensure_ccw([(0, 0), (int(w * S), 0),
                              (int(w * S), int(h * S)), (0, int(h * S))]))


def zigzag(n_teeth=6, width=1200, height=500, amp=200, S=1):
    """Sawtooth top edge. r = n_teeth - 1."""
    pts = [(0, 0), (width, 0)]
    step = width / (2 * n_teeth)
    x = width
    up = True
    for _ in range(2 * n_teeth):
        y = height if up else height - amp
        pts.append((x, y))
        x -= step
        up = not up
    pts.append((0, height))
    pts = [(int(round(px * S)), int(round(py * S))) for px, py in pts]
    return dedupe(ensure_ccw(pts))
