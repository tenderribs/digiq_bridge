#!/usr/bin/env python3
"""Smallest gap between the walls of two drilled or milled holes. KiCad's hole-to-hole rule skips slots, this does not.

Usage: $KIPY holes.py board.kicad_pcb [limit in mm, default 0.25]
"""
import sys, math
import pcbnew
mm = pcbnew.ToMM; lim = float(sys.argv[2]) if len(sys.argv) > 2 else .25
b = pcbnew.LoadBoard(sys.argv[1]); H = []
def add(s, name): a, e = s.GetSeg().A, s.GetSeg().B; H.append(((mm(a.x), mm(a.y)), (mm(e.x), mm(e.y)), mm(s.GetWidth()) / 2, name))
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: add(t.GetEffectiveHoleShape(), "via " + t.GetNetname())
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetDrillSize().x: add(p.GetEffectiveHoleShape(), "%s pad %s" % (f.GetReference(), p.GetNumber()))
def pt(p, a, e):
    dx, dy = e[0] - a[0], e[1] - a[1]; L = dx * dx + dy * dy
    k = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L)) if L else 0
    return math.hypot(p[0] - a[0] - k * dx, p[1] - a[1] - k * dy)
def cross(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0
bad = []
for i, (a, e, r, n) in enumerate(H):
    for c, d, q, m in H[i + 1:]:
        if min(abs(a[0] - c[0]), abs(a[0] - d[0])) > 8: continue
        g = (0 if cross(a, e, c, d) else min(pt(a, c, d), pt(e, c, d), pt(c, a, e), pt(d, a, e))) - r - q
        if g < lim: bad.append((round(g, 3), n, m, tuple(round(v, 2) for v in a), tuple(round(v, 2) for v in c)))
print(len(H), "holes,", len(bad), "pairs closer than", lim, "mm")
for x in sorted(bad): print("  ", *x)
