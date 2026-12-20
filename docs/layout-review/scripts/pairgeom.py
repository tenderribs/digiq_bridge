#!/usr/bin/env python3
"""Edge-to-edge gap and width along each differential pair, and the closest foreign copper (tracks, pads, vias, pour).

Usage: $KIPY pairgeom.py board.kicad_pcb
"""
import sys, math, collections
import pcbnew
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1])
P = [("SDAT%d" % i,) * 2 for i in range(8)] + [("CLK1",) * 2, ("SSTX",) * 2, ("SSRX",) * 2, ("USB_D",) * 2] + \
    [("USBC." + x, x) for x in ("MUX_TX", "TX1", "RX1", "TX2", "RX2")]
T = [t for t in b.GetTracks()]
seg = lambda n: [t for t in T if t.GetNetname() == n and t.Type() != pcbnew.PCB_VIA_T]
def d_ps(p, t):
    a, c = t.GetStart(), t.GetEnd(); dx, dy = c.x - a.x, c.y - a.y; n2 = dx * dx + dy * dy
    u = 0 if not n2 else max(0, min(1, ((p[0] - a.x) * dx + (p[1] - a.y) * dy) / n2))
    return math.hypot(p[0] - a.x - u * dx, p[1] - a.y - u * dy)
for full, short in P:
    p, n = seg(full + "_P"), seg(full + "_N"); hist = collections.Counter(); tot = 0; w = collections.Counter(); near = (9, "")
    for t in p:
        L = mm(t.GetLength()); w[mm(t.GetWidth())] += L; k = max(1, int(L / 0.05)); s, e = t.GetStart(), t.GetEnd()
        for i in range(k):
            q = (s.x + (e.x - s.x) * (i + .5) / k, s.y + (e.y - s.y) * (i + .5) / k)
            c = [mm(d_ps(q, m)) - mm(t.GetWidth() + m.GetWidth()) / 2 for m in n if m.GetLayer() == t.GetLayer()]
            g = min(c) if c else 9; hist["<0.14" if g < .14 else "0.14-0.17" if g <= .17 else "0.17-0.30" if g <= .3 else "0.30-0.60" if g <= .6 else ">0.60"] += L / k; tot += L / k
    other = []
    for t in T:
        if t.GetNetname() in (full + "_P", full + "_N"): continue
        for m in p + n:
            if t.Type() == pcbnew.PCB_VIA_T:
                x = t.GetPosition(); d = mm(d_ps((x.x, x.y), m)) - mm(t.GetWidth(m.GetLayer()) + m.GetWidth()) / 2
            elif t.GetLayer() != m.GetLayer(): continue
            else:
                d = min([mm(d_ps((x.x, x.y), m)) for x in (t.GetStart(), t.GetEnd())] + [mm(d_ps((x.x, x.y), t)) for x in (m.GetStart(), m.GetEnd())]) - mm(t.GetWidth() + m.GetWidth()) / 2
            if t.GetNetname() != "GND": other.append((round(d, 3), t.GetNetname(), t.GetClass()))
    best = {}
    for d, nn, c in sorted(other): best.setdefault(nn, d)
    print(f"{short:7} widths " + ", ".join(f"{k}:{v:.1f}" for k, v in w.items()) + "  gap(mm): " + ", ".join(f"{k} {v / tot * 100:.0f}%" for k, v in sorted(hist.items())) + "  nearest " + str(list(best.items())[:3]))
