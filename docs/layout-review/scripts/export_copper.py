#!/usr/bin/env python3
"""Export the copper of the supply nets as JSON for irdrop.py (zones must be filled).

Usage: $KIPY export_copper.py board.kicad_pcb copper.json
"""
import sys, json
import pcbnew
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1])
NETS = ["V5", "VBUS", "V1P0", "V1P2", "V1P8", "V2P5", "V3P3"]; LAY = ["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"]
out = {n: {"poly": [], "via": [], "pad": []} for n in NETS}
pt = lambda v: [round(mm(v.x), 4), round(mm(v.y), 4)]
def add(n, l, ps):
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i); holes = [ps.Hole(i, h) for h in range(ps.HoleCount(i))]
        out[n]["poly"].append([l, [pt(o.CPoint(k)) for k in range(o.PointCount())], [[pt(h.CPoint(k)) for k in range(h.PointCount())] for h in holes]])
for z in b.Zones():
    if z.GetIsRuleArea() or z.GetNetname() not in out: continue
    for l in LAY:
        if z.IsOnLayer(b.GetLayerID(l)): add(z.GetNetname(), l, z.GetFilledPolysList(b.GetLayerID(l)))
for t in b.GetTracks():
    n = t.GetNetname()
    if n not in out: continue
    if t.Type() == pcbnew.PCB_VIA_T: out[n]["via"].append(pt(t.GetPosition()) + [mm(t.GetDrillValue())])
    for l in (["F.Cu", "B.Cu"] if t.Type() == pcbnew.PCB_VIA_T else [t.GetLayerName()]):
        ps = pcbnew.SHAPE_POLY_SET(); t.TransformShapeToPolygon(ps, b.GetLayerID(l), 0, 5000, pcbnew.ERROR_INSIDE); add(n, l, ps)
for f in b.GetFootprints():
    for p in f.Pads():
        n = p.GetNetname()
        if n not in out: continue
        ps = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(ps, pcbnew.F_Cu, 0, 5000, pcbnew.ERROR_INSIDE); add(n, "F.Cu", ps)
        if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH: out[n]["via"].append(pt(p.GetPosition()) + [mm(p.GetDrillSize().x)])
        out[n]["pad"].append([f.GetReference(), p.GetNumber()] + pt(p.GetPosition()))
json.dump(out, open(sys.argv[2], "w"))
