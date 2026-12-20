#!/usr/bin/env python3
"""DC drop and current density of the supply nets (finite differences, 0.1 mm grid, all layers and vias).

Copper at 20 C: 35 um outer, 15.2 um inner, via barrel 18 um. Return path (GND) is not included.
Needs numpy, which KiCad's Python does not have: run it with the system python3.

Usage: python3 irdrop.py copper.json          (copper.json from export_copper.py)
"""
import json, sys
import numpy as np
D = json.load(open(sys.argv[1])); h = 0.1; X0, Y0, NX, NY = 100, 60, 950, 600
RHO = 1.72e-5  # ohm mm
T = {"F.Cu": .035, "In1.Cu": .0152, "In2.Cu": .0152, "In3.Cu": .0152, "In4.Cu": .0152, "B.Cu": .035}
def raster(polys):
    m = np.zeros((NY, NX), bool)
    for ol, holes in polys:
        c = np.zeros((NY, NX), np.int32)
        for ring in [ol] + holes:
            P = np.array(ring); Q = np.roll(P, -1, 0); ys = [p[1] for p in ring]
            for j in range(max(0, int((min(ys) - Y0) / h) - 1), min(NY, int((max(ys) - Y0) / h) + 2)):
                y = Y0 + (j + .5) * h; k = (P[:, 1] > y) != (Q[:, 1] > y)
                if not k.any(): continue
                x = P[k, 0] + (y - P[k, 1]) * (Q[k, 0] - P[k, 0]) / (Q[k, 1] - P[k, 1])
                i = np.clip(np.ceil((x - X0) / h - .5).astype(int), 0, NX)
                for a in i:
                    if a < NX: c[j, a] ^= 1
        m |= np.cumsum(c, 1) % 2 == 1
    return m
def solve(net, src, loads, title):
    """src: list of (ref, pads) held at 0 V; loads: [(ref, pads or None, total current)]"""
    d = D[net]; lays = [l for l in T if any(p[0] == l for p in d["poly"])]; M = np.stack([raster([(p[1], p[2]) for p in d["poly"] if p[0] == l]) for l in lays])
    idx = -np.ones(M.shape, int); idx[M] = np.arange(M.sum()); N = M.sum(); A, B, G = [], [], []
    for k, l in enumerate(lays):
        g = T[l] / RHO
        for a, c in ((idx[k, :, :-1], idx[k, :, 1:]), (idx[k, :-1], idx[k, 1:])):
            s = (a >= 0) & (c >= 0); A.append(a[s]); B.append(c[s]); G.append(np.full(s.sum(), g))
    nt = sum(map(len, A)); zz = {"F.Cu": 0, "In1.Cu": .14, "In2.Cu": .7, "In3.Cu": .83, "In4.Cu": 1.4, "B.Cu": 1.5}; vinfo = []
    def near(k, x, y):
        i, j = int((x - X0) / h), int((y - Y0) / h)
        q = [((a - i) ** 2 + (c - j) ** 2, idx[k, c, a]) for c in range(j - 3, j + 4) for a in range(i - 3, i + 4) if 0 <= c < NY and 0 <= a < NX and idx[k, c, a] >= 0]
        return min(q)[1] if q else -1
    for x, y, dr in d["via"]:
        n = [(k, near(k, x, y)) for k in range(len(lays))]; n = [(k, i) for k, i in n if i >= 0]
        for (k1, a), (k2, c) in zip(n, n[1:]):
            L = zz[lays[k2]] - zz[lays[k1]]; A.append(np.array([a])); B.append(np.array([c])); G.append(np.array([np.pi * (dr - .018) * .018 / (RHO * L)])); vinfo.append((x, y, dr, lays[k1], lays[k2]))
    A, B, G = map(np.concatenate, (A, B, G)); rhs = np.zeros(N); fix = np.zeros(N, bool); pads = {(r, p): near(0, x, y) for r, p, x, y in d["pad"]}
    for r, ps in src:
        for (pr, pn), i in pads.items():
            if pr == r and (ps is None or pn in ps): fix[i] = True
    meas = {}
    for r, ps, I in loads:
        sel = [i for (pr, pn), i in pads.items() if pr == r and (ps is None or pn in ps)]
        for i in sel: rhs[i] -= I / len(sel)
        meas[r] = sel
    # connected part only
    diag = np.bincount(A, G, N) + np.bincount(B, G, N) + 1e-9; big = 1e9; diag[fix] += big
    op = lambda v: diag * v - np.bincount(A, G * v[B], N) - np.bincount(B, G * v[A], N)
    x = np.zeros(N); r = rhs - op(x); z = r / diag; p = z.copy(); rz = r @ z; n0 = np.linalg.norm(rhs)
    for it in range(20000):
        q = op(p); al = rz / (p @ q); x += al * p; r -= al * q
        if np.linalg.norm(r) < 1e-7 * n0: break
        z = r / diag; rz, o = r @ z, rz; p = z + rz / o * p
    I = np.abs(G * (x[A] - x[B])); itot = sum(l[2] for l in loads)
    print(f"== {net}: {title}  ({it} iterations)")
    for k, v in meas.items(): print(f"   drop to {k}: {-min(x[v]) * 1000:.2f} mV (worst pad)")
    o = np.argsort(-I[nt:])[:4]; print("   vias with most current: " + "; ".join(f"{I[nt + i]:.3f} A at {vinfo[i][0]:.2f},{vinfo[i][1]:.2f} drill {vinfo[i][2]} {vinfo[i][3]}-{vinfo[i][4]}" for i in o))
    off = 0
    for k, l in enumerate(lays):  # sheet current density per layer, A per mm width, away from point contacts
        sh = [(idx[k, :, :-1], idx[k, :, 1:]), (idx[k, :-1], idx[k, 1:])]; best = np.zeros((NY, NX))
        for t, (a, c) in enumerate(sh):
            s = (a >= 0) & (c >= 0); m = s.sum(); e = np.zeros(s.shape); e[s] = I[off:off + m] / h; off += m; best[:e.shape[0], :e.shape[1]] = np.maximum(best[:e.shape[0], :e.shape[1]], e)
        j, i = np.unravel_index(np.argmax(best), best.shape); print(f"   {l}: max {best.max():.2f} A/mm at {X0 + i * h:.1f},{Y0 + j * h:.1f}")
F = "U2"
solve("VBUS", [("J3", None)], [("U10", None, 1.4)], "1.4 A (limit of U10), all four J3 pads feeding")
solve("V5", [("U10", None)], [("U5", ["7"], .1), ("U6", ["7"], .1), ("U7", ["7"], .1), ("U8", ["7"], .2), ("U4", None, .06)], "0.56 A split over the converters and FX3")
solve("V1P0", [("L1", None)], [(F, None, 1.0)], "1.0 A into the FPGA (worst estimate 0.31 A)")
solve("V1P8", [("L3", None)], [(F, None, .5)], "0.5 A into the FPGA (worst estimate 0.15 A)")
solve("V1P2", [("L2", None)], [("U4", None, 1.1)], "1.1 A burst into the FX3")
solve("V3P3", [("L4", None)], [(F, None, .3), ("U4", None, .1), ("U9", ["6"], .1)], "0.5 A")
solve("V2P5", [("U9", None)], [(F, None, .1)], "0.1 A into bank 35")
