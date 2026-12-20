#!/usr/bin/env python3
"""Find legal places for extra GND vias (0.4/0.2 mm) next to signal vias that are too far from one. Changes nothing.

Greedy cover: each new via must bring at least one signal via of the chosen nets to within the limit.
Clearances used: 0.13 mm copper to copper, 0.2 mm hole to foreign copper, 0.3 mm hole to hole, never on an SMD pad.

Usage: $KIPY stitch_search.py board.kicad_pcb out.json [limit_mm=1.0] [net-prefix,net-prefix,...]
"""
import sys, math, json
import pcbnew
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1]); lim = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
pre = tuple((sys.argv[4] if len(sys.argv) > 4 else "GPIF_,FX3.FX3_,SSRX,USBC.TX,USBC.RX,USB_D").split(","))
seg, via, pad = [], [], []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: via.append((mm(t.GetPosition().x), mm(t.GetPosition().y), mm(t.GetWidth(pcbnew.F_Cu)) / 2, mm(t.GetDrillValue()) / 2, t.GetNetname()))
    elif t.GetLayerName() in ("F.Cu", "B.Cu"): seg.append((mm(t.GetStart().x), mm(t.GetStart().y), mm(t.GetEnd().x), mm(t.GetEnd().y), mm(t.GetWidth()) / 2, t.GetNetname()))
for f in b.GetFootprints():
    for p in f.Pads(): pad.append((p, mm(p.GetPosition().x), mm(p.GetPosition().y), math.hypot(mm(p.GetSize().x), mm(p.GetSize().y)) / 2))
holes = [z for z in b.Zones() if z.GetIsRuleArea()]
supply = []  # foreign copper areas on the outer layers
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() == "GND": continue
    for l in ("F.Cu", "B.Cu"):
        if z.IsOnLayer(b.GetLayerID(l)): supply.append(z.GetFilledPolysList(b.GetLayerID(l)))
R, D = .2, .1
def ok(x, y):
    for a, c, e, g, w, n in seg:
        dx, dy = e - a, g - c; q = dx * dx + dy * dy; u = 0 if not q else max(0, min(1, ((x - a) * dx + (y - c) * dy) / q)); d = math.hypot(x - a - u * dx, y - c - u * dy)
        if n != "GND" and d < w + max(R + .13, D + .2): return False
    for a, c, r, h, n in via:
        d = math.hypot(x - a, y - c)
        if d < D + h + .3 or (n != "GND" and d < r + R + .13): return False
    v = pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))
    for p, a, c, r in pad:
        if math.hypot(x - a, y - c) > r + 1: continue
        if p.GetEffectiveShape(pcbnew.F_Cu).Collide(v, pcbnew.FromMM(R + .13)): return False
    for s in supply:
        if s.Collide(v, pcbnew.FromMM(R + .2)): return False
    for z in holes:
        if z.Outline().Collide(v, pcbnew.FromMM(R)): return False
    return 100.6 < x < 194.4 and 60.6 < y < 119.4
gnd = [(v[0], v[1]) for v in via if v[4] == "GND"]
todo = [v for v in via if v[4].startswith(pre) and min(math.hypot(v[0] - g[0], v[1] - g[1]) for g in gnd) > lim]
print(len([v for v in via if v[4].startswith(pre)]), "vias on the chosen nets,", len(todo), "beyond", lim, "mm")
cand = {}
for v in todo:
    n = int(lim / .05)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = round(round(v[0] / .05) * .05 + i * .05, 2), round(round(v[1] / .05) * .05 + j * .05, 2)
            if math.hypot(x - v[0], y - v[1]) <= lim and (x, y) not in cand: cand[(x, y)] = ok(x, y)
C = [k for k, o in cand.items() if o]; print(len(C), "legal positions on a 0.05 mm grid"); new = []; left = list(todo)
while left:
    best = max(C, key=lambda c: (sum(math.hypot(c[0] - v[0], c[1] - v[1]) <= lim for v in left), -sum(math.hypot(c[0] - v[0], c[1] - v[1]) for v in left if math.hypot(c[0] - v[0], c[1] - v[1]) <= lim)), default=None)
    if best is None or not any(math.hypot(best[0] - v[0], best[1] - v[1]) <= lim for v in left): break
    new.append(best); left = [v for v in left if math.hypot(best[0] - v[0], best[1] - v[1]) > lim]
    C = [c for c in C if math.dist(c, best) >= .5]
print(len(new), "new vias:", new)
print("still beyond the limit:", [(v[4], round(v[0], 2), round(v[1], 2)) for v in left])
json.dump(new, open(sys.argv[2], "w"))
