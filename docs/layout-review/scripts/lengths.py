#!/usr/bin/env python3
"""Routed length, skew, via count and width/gap of the LVDS pairs, USB pairs and the GPIF bus.

Length = centreline from pad centre to pad centre along the shortest copper path, plus the dielectric height for each via.

Usage: $KIPY lengths.py board.kicad_pcb
"""
import sys, math, heapq, collections, re
import pcbnew

mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
H = {"F.Cu": 0.0, "In1.Cu": 0.142, "In2.Cu": 0.7, "In3.Cu": 0.83, "In4.Cu": 1.39, "B.Cu": 1.5}
PS = {"F.Cu": 5.8, "B.Cu": 5.8}  # ps/mm, microstrip with er_eff about 3.0

tracks = collections.defaultdict(list)
pads = collections.defaultdict(list)
for t in b.GetTracks(): tracks[t.GetNetname()].append(t)
for f in b.GetFootprints():
    for p in f.Pads(): pads[p.GetNetname()].append((f.GetReference(), p))

LOOSE = set()

def q(v): return (round(mm(v.x), 3), round(mm(v.y), 3))

def graph(net):
    g = collections.defaultdict(list); segs = []
    nodes = set()
    for t in tracks[net]:
        if t.Type() == pcbnew.PCB_VIA_T:
            a = q(t.GetPosition()); g[(a, "F.Cu")].append(((a, "B.Cu"), H["B.Cu"], 1, None)); g[(a, "B.Cu")].append(((a, "F.Cu"), H["B.Cu"], 1, None))
            nodes |= {(a, "F.Cu"), (a, "B.Cu")}
        else:
            segs.append(t); nodes |= {(q(t.GetStart()), t.GetLayerName()), (q(t.GetEnd()), t.GetLayerName())}
    for ref, p in pads[net]:
        for l in ("F.Cu", "B.Cu"):
            if p.IsOnLayer(b.GetLayerID(l)): nodes.add((q(p.GetPosition()), l))
    for t in segs:
        s, e, l = t.GetStart(), t.GetEnd(), t.GetLayerName(); L = mm(t.GetLength())
        on = []
        for (xy, nl) in nodes:
            if nl != l: continue
            A, B = q(s), q(e); n2 = (B[0] - A[0]) ** 2 + (B[1] - A[1]) ** 2
            u = 0 if not n2 else max(0, min(1, ((xy[0] - A[0]) * (B[0] - A[0]) + (xy[1] - A[1]) * (B[1] - A[1])) / n2))
            if math.dist(xy, (A[0] + u * (B[0] - A[0]), A[1] + u * (B[1] - A[1]))) < 0.01:
                on.append((math.dist(xy, A), xy))
        on.sort()
        for (d1, n1), (d2, n2) in zip(on, on[1:]):
            g[(n1, l)].append(((n2, l), d2 - d1, 0, t)); g[(n2, l)].append(((n1, l), d2 - d1, 0, t))
    # track ends that overlap without sharing a point (the pair neck-downs at the BGA edge are drawn like this)
    ends = [(q(x), t.GetLayerName(), mm(t.GetWidth()), t) for t in segs for x in (t.GetStart(), t.GetEnd())]
    deg = collections.Counter((xy, l) for xy, l, w, t in ends)
    for t in tracks[net]:
        if t.Type() == pcbnew.PCB_VIA_T:
            for l in ("F.Cu", "B.Cu"): deg[(q(t.GetPosition()), l)] += 9
    for xy, l, w, t in ends:
        if any(p.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(xy[0]), pcbnew.FromMM(xy[1]))) and p.IsOnLayer(t.GetLayer()) for r, p in pads[net]): deg[(xy, l)] += 9
    for i, (xy, l, w, t) in enumerate(ends):
        for xy2, l2, w2, t2 in ends[i + 1:]:
            d = math.dist(xy, xy2)
            if l == l2 and t is not t2 and 0 < d < (w + w2) / 2:
                g[(xy, l)].append(((xy2, l), d, 0, None)); g[(xy2, l)].append(((xy, l), d, 0, None))
                if deg[(xy, l)] == 1 and deg[(xy2, l)] == 1: LOOSE.add((net, xy, xy2))
    # tracks that end inside a pad but not on its centre
    for ref, p in pads[net]:
        for l in ("F.Cu", "B.Cu"):
            if not p.IsOnLayer(b.GetLayerID(l)): continue
            c = (q(p.GetPosition()), l)
            for n in list(nodes):
                if n[1] == l and n != c and p.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(n[0][0]), pcbnew.FromMM(n[0][1]))):
                    d = math.dist(n[0], c[0]); g[c].append((n, d, 0, None)); g[n].append((c, d, 0, None))
    return g

def path(net, ra, rb):
    """(length, vias, {layer: length}) between a pad of part ra and the nearest pad of part rb."""
    g = graph(net); best = None
    src = [(q(p.GetPosition()), l) for r, p in pads[net] if r == ra for l in ("F.Cu", "B.Cu") if p.IsOnLayer(b.GetLayerID(l))]
    dst = {(q(p.GetPosition()), l) for r, p in pads[net] if r == rb for l in ("F.Cu", "B.Cu") if p.IsOnLayer(b.GetLayerID(l))}
    D = {}; Q = [(0, 0, s, ()) for s in src]; heapq.heapify(Q)
    while Q:
        d, v, n, lay = heapq.heappop(Q)
        if n in D: continue
        D[n] = d
        if n in dst:
            ls = collections.Counter()
            for l, x in lay: ls[l] += x
            return d, v, dict(ls)
        for m, w, vv, t in g[n]:
            if m not in D: heapq.heappush(Q, (d + w, v + vv, m, lay + (((n[1], w),) if not vv else ())))
    return None

def total(net): return sum(mm(t.GetLength()) for t in tracks[net] if t.Type() != pcbnew.PCB_VIA_T)

if __name__ == "__main__":
    def pair(name, np, nn, ra, rb):
        p, n = path(np, ra, rb), path(nn, ra, rb)
        if not p or not n: print(f"{name:10} {ra}->{rb} no path", p, n); return None
        lay = lambda r: "/".join(f"{k[0]}{v:.1f}" for k, v in sorted(r[2].items()))
        print(f"{name:10} {ra:>4}->{rb:<4} P {p[0]:7.3f} N {n[0]:7.3f} skew {p[0]-n[0]:+.3f} mm  vias {p[1]}/{n[1]}  P[{lay(p)}] N[{lay(n)}]  total copper {total(np):.2f}/{total(nn):.2f}")
        return (p[0] + n[0]) / 2
    print("== LVDS, J1 to U2")
    L = {}
    for k in ["SDAT%d" % i for i in range(8)] + ["CLK1"]: L[k] = pair(k, k + "_P", k + "_N", "J1", "U2")
    print("lane spread %.3f mm" % (max(L.values()) - min(L.values())), " vs CLK1:", {k: round(v - L["CLK1"], 2) for k, v in L.items()})
    print("== USB")
    pair("SSTX", "SSTX_P", "SSTX_N", "U4", "C97") if path("SSTX_P", "U4", "C97") else None
    for a, c, d, e in [("SSTX", "U4", ("C97", "C96"), None)]: pass
    for nm, np, nn, ra, rb in [("SSRX", "SSRX_P", "SSRX_N", "U11", "U4")] + \
        [(x, "USBC.%s_P" % x, "USBC.%s_N" % x, "U11", "J3") for x in ("TX1", "RX1", "TX2", "RX2")] + [("USB_D", "USB_D_P", "USB_D_N", "U4", "J3")]:
        pair(nm, np, nn, ra, rb)
    a, c = path("SSTX_P", "U4", "C97"), path("SSTX_N", "U4", "C96"); print("SSTX  U4->cap ", a, c, "skew %+.3f" % (a[0] - c[0]))
    a, c = path("USBC.MUX_TX_P", "C97", "U11"), path("USBC.MUX_TX_N", "C96", "U11"); print("MUX_TX cap->U11", a, c, "skew %+.3f" % (a[0] - c[0]))
    print("== GPIF, U2 -> series resistor -> U4")
    rows = []
    res = {}
    for f in b.GetFootprints():
        r = f.GetReference()
        if not re.match(r"(RN\d+|R22|R23|R28)$", r): continue
        for p in f.Pads():
            for p2 in f.Pads():
                if p.GetNetname().startswith("GPIF_") and p2.GetNetname().endswith("_" + p.GetNetname()[5:]) and p2.GetNetname().startswith("FX3.FX3_"):
                    res[p.GetNetname()[5:]] = (r, p.GetNetname(), p2.GetNetname())
    for s, (r, n1, n2) in res.items():
        x, y = path(n1, "U2", r), path(n2, r, "U4")
        rows.append((x[0] + y[0], s, r, x, y))
    rows.sort()
    for t, s, r, x, y in rows:
        print(f"{s:9} {r:5} total {t:6.2f}  FPGA-R {x[0]:6.2f} ({x[1]} via)  R-FX3 {y[0]:6.2f} ({y[1]} via)")
    dq = [t for t, s, *_ in rows if s != "PCLK"]; pc = [t for t, s, *_ in rows if s == "PCLK"][0]
    print(f"{len(rows)} lines, min {dq[0]:.2f} max {dq[-1]:.2f} spread {dq[-1]-dq[0]:.2f} mm, PCLK {pc:.2f}, worst against PCLK {max(abs(d-pc) for d in dq):.2f} mm = {max(abs(d-pc) for d in dq)*6:.0f} ps")
    print(f"{len(LOOSE)} track joints whose ends overlap but do not meet:", sorted(LOOSE)[:6], "...")
