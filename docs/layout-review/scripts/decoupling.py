#!/usr/bin/env python3
"""Connection of every supply ball and every decoupling capacitor to its plane.

For each supply ball of U2 and U4: track length from the ball to the closest via of the same net on that track, and how many
balls share the via. For each capacitor: pad edge to via length on both pads, whether vias are shared, distance to the
nearest ball of the same rail on the BGA next to it.

Usage: $KIPY decoupling.py board.kicad_pcb
"""
import sys, math, collections
import pcbnew
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1])
RAILS = ["GND", "V3P3", "V1P8", "V1P0", "V1P2", "V2P5", "V5", "VBUS", "FX3.V1P2_AVDD", "FX3.V1P2_U3TX", "FX3.V1P2_U3RX"]
xy = lambda v: (round(mm(v.x), 3), round(mm(v.y), 3))
vias = collections.defaultdict(list); segs = collections.defaultdict(list)
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T: vias[t.GetNetname()].append(xy(t.GetPosition()))
    elif t.GetLayerName() == "F.Cu": segs[t.GetNetname()].append((xy(t.GetStart()), xy(t.GetEnd()), mm(t.GetWidth())))
def walk(net, pad):
    """Shortest F.Cu track length from the pad to a via (tracks only, no pour)."""
    import heapq
    box = lambda p: pad.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1])))
    Q = []; c = xy(pad.GetPosition())
    for v in vias[net]:
        if box(v): return 0.0, v, 9
    for a, e, w in segs[net]:
        for p in (a, e):
            if box(p): heapq.heappush(Q, (0.0, p, w))
    seen = set()
    while Q:
        d, p, w = heapq.heappop(Q)
        if p in seen: continue
        seen.add(p)
        for v in vias[net]:
            if math.dist(v, p) < 0.2: return d, v, w
        for a, e, w2 in segs[net]:
            for s, o in ((a, e), (e, a)):
                if math.dist(s, p) < 0.06 and o not in seen: heapq.heappush(Q, (d + math.dist(a, e), o, min(w, w2)))
    return None
for ref in ("U2", "U4"):
    f = b.FindFootprintByReference(ref); share = collections.defaultdict(list); rows = collections.defaultdict(list)
    for p in f.Pads():
        n = p.GetNetname()
        if n in RAILS:
            r = walk(n, p); rows[n].append((p.GetNumber(), r))
            if r: share[r[1]].append(p.GetNumber())
    print("==", ref)
    for n, l in rows.items():
        ok = [r[0] for _, r in l if r]; no = [k for k, r in l if not r]
        mx = max((r[0], k) for k, r in l if r) if ok else None
        print(f"{n:15} {len(l):3} balls, {len({r[1] for _, r in l if r}):3} vias, longest ball-to-via {mx}, min width {min(r[2] for _, r in l if r) if ok else None}, no via on its tracks: {no}")
    print("   most balls on one via:", sorted(((len(v), v, k) for k, v in share.items()), reverse=True)[:5])
print("== capacitors: via distance from pad centre (power pad, GND pad), nearest ball")
balls = collections.defaultdict(list)
for ref in ("U2", "U4"):
    for p in b.FindFootprintByReference(ref).Pads(): balls[p.GetNetname()].append((xy(p.GetPosition()), ref + "." + p.GetNumber()))
res = []; used = collections.defaultdict(list)
for f in b.GetFootprints():
    r = f.GetReference()
    if not r.startswith("C") or len({p.GetNetname() for p in f.Pads()} & set(RAILS)) < 2: continue
    d = {}
    for p in f.Pads():
        n = p.GetNetname(); c = xy(p.GetPosition()); near = sorted((math.dist(c, v), v) for v in vias[n]); d[n] = (near[0][0] if near else 99, sum(1 for x, _ in near if x < 1.0), c)
        if near: used[(n, near[0][1])].append(r)
    pw = [n for n in d if n != "GND"][0]; nb = min(((math.dist(d[pw][2], q), k) for q, k in balls[pw]), default=(99, ""))
    res.append((pw, r, f.GetValue(), d[pw][0], d[pw][1], d["GND"][0], d["GND"][1], nb))
for x in sorted(res): print(f"{x[0]:14} {x[1]:4} {x[2]:14} power via {x[3]:.2f} (n<1mm {x[4]})  GND via {x[5]:.2f} (n<1mm {x[6]})  ball {x[7][1]} {x[7][0]:.1f} mm")
print("shared nearest vias:", {str(k): v for k, v in used.items() if len(v) > 1})
