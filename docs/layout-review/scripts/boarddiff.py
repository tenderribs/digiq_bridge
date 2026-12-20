#!/usr/bin/env python3
"""Lists every difference between two boards: footprints, tracks, vias, zones (outline and settings, not the fill), drawings, outline.
Items of a footprint are compared relative to it, so a moved part shows up once.

Usage: $KIPY boarddiff.py old.kicad_pcb new.kicad_pcb
"""
import sys, collections
import pcbnew
R = lambda v: round(pcbnew.ToMM(v), 3); P = lambda p: (R(p.x), R(p.y))
def text(t, p=None): return (t.GetText(), t.GetLayerName(), p or P(t.GetPosition()), t.GetTextAngleDegrees(), P(t.GetTextSize()), R(t.GetTextThickness()), t.IsVisible())
def load(f):
    b = pcbnew.LoadBoard(f); d = {k: collections.Counter() for k in ("footprint", "pad", "field", "track", "via", "zone", "drawing")}
    for fp in b.GetFootprints():
        r = fp.GetReference(); d["footprint"][(r, fp.GetValue(), fp.GetFPIDAsString(), P(fp.GetPosition()), fp.GetOrientationDegrees(), fp.GetLayerName(), fp.GetAttributes(), fp.IsLocked())] += 1
        for p in fp.Pads(): d["pad"][(r, p.GetNumber(), p.GetNetname(), P(p.GetFPRelativePosition()), P(p.GetSize()), P(p.GetDrillSize()), p.GetShape())] += 1
        for t in fp.GetFields(): d["field"][(r, t.GetName()) + text(t, P(t.GetFPRelativePosition()))] += 1
        for g in fp.GraphicalItems(): d["drawing"][(r, g.GetClass(), g.GetLayerName(), P(g.GetFPRelativePosition()))] += 1
    for t in b.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T: d["via"][(t.GetNetname(), P(t.GetPosition()), R(t.GetWidth(pcbnew.F_Cu)), R(t.GetDrillValue()))] += 1
        else: d["track"][(t.GetNetname(), t.GetLayerName()) + tuple(sorted((P(t.GetStart()), P(t.GetEnd())))) + (R(t.GetWidth()), t.GetClass())] += 1
    for z in b.Zones():
        o = z.Outline(); d["zone"][(z.GetNetname(), z.GetZoneName(), tuple(b.GetLayerName(l) for l in z.GetLayerSet().Seq()), z.GetAssignedPriority(), z.GetIsRuleArea(), R(z.GetLocalClearance() or 0), R(z.GetMinThickness()),
            tuple(P(o.Outline(i).CPoint(k)) for i in range(o.OutlineCount()) for k in range(o.Outline(i).PointCount())))] += 1
    for g in b.GetDrawings(): d["drawing"][text(g) if "TEXT" in g.GetClass() else (g.GetClass(), g.GetLayerName(), P(g.GetStart()), P(g.GetEnd()))] += 1
    return d
a, b = load(sys.argv[1]), load(sys.argv[2])
for k in a:
    old, new = a[k] - b[k], b[k] - a[k]; print("== %s: %d in the old board, %d in the new one, %d removed, %d added" % (k, sum(a[k].values()), sum(b[k].values()), sum(old.values()), sum(new.values())))
    for s, c in (("-", old), ("+", new)):
        for x in sorted(c, key=str): print(" ", s, *x)
