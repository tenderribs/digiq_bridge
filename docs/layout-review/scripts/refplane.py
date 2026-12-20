#!/usr/bin/env python3
"""Return path of all signal tracks: length over missing reference copper, and distance from each signal via to a GND via.

F.Cu is checked against In1.Cu, B.Cu against In4.Cu. The zones must be filled. Openings smaller than 0.1 mm are not seen.

Usage: $KIPY refplane.py board.kicad_pcb [via_limit_mm]        (default limit 1.0 = 40 mil, AN70707 page 10)
"""
import sys, math, collections
import pcbnew
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1]); lim = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
PWR = {"GND", "V3P3", "V1P8", "V1P0", "V1P2", "V2P5", "V5", "VBUS", "DIGIQ.CHASSIS"}
ref = {}
for sig, pl in (("F.Cu", "In1.Cu"), ("B.Cu", "In4.Cu")):
    ps = pcbnew.SHAPE_POLY_SET()
    for z in b.Zones():
        if not z.GetIsRuleArea() and z.GetNetname() == "GND" and z.IsOnLayer(b.GetLayerID(pl)):
            ps.Append(z.GetFilledPolysList(b.GetLayerID(pl)))
    ref[sig] = ps
bad = collections.Counter(); runs = collections.defaultdict(list)
gv = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
sv = []
for t in b.GetTracks():
    n = t.GetNetname()
    if n in PWR: continue
    if t.Type() == pcbnew.PCB_VIA_T:
        p = t.GetPosition(); sv.append((min(math.hypot(mm(p.x - g.x), mm(p.y - g.y)) for g in gv), n, round(mm(p.x), 2), round(mm(p.y), 2))); continue
    s, e = t.GetStart(), t.GetEnd(); L = mm(t.GetLength()); k = max(1, int(L / 0.05))
    for i in range(k + 1):
        p = pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * i / k), int(s.y + (e.y - s.y) * i / k))
        if not ref[t.GetLayerName()].Contains(p):
            bad[(n, t.GetLayerName())] += L / (k + 1); runs[(n, t.GetLayerName())].append((round(mm(p.x), 1), round(mm(p.y), 1)))
print("== length without reference copper below (includes the antipad of the net's own vias, about 0.4 mm per via)")
for (n, l), v in bad.most_common(25):
    c = collections.Counter(runs[(n, l)]); print(f"{v:6.2f} mm {n:22} {l}  around {sorted(c)[:4]}")
sv.sort(reverse=True)
print(f"== {len(sv)} signal vias, {sum(1 for x in sv if x[0] > lim)} further than {lim} mm from a GND via")
for x in sv:
    if x[0] > lim: print("  %.2f mm  %s at %.2f, %.2f" % x)
