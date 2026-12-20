#!/usr/bin/env python3
"""Differential impedance of an outer-layer pair on JLC06161H-3313 (2-D finite differences, 5 and 2.5 um grid, with solder mask).

Prepreg 0.0994 mm er 4.1, copper 0.035 mm, mask 0.02 mm er 3.8, optional coplanar GND pour on both sides.
Needs numpy (system python3).   Usage: python3 zdiff.py width gap [pour_gap]     e.g. python3 zdiff.py 0.15 0.15 0.25
"""
import sys
import numpy as np
def cap(w, s, pour, er, mask_er, k=1):
    h = .005 / k; X = int(1.6 / h); hd, t, m = 20 * k, 7 * k, 4 * k; Y = 150 * k
    eps = np.ones((Y, X)); eps[:hd] = er
    c = X // 2; L = (c - round((s / 2 + w) / h), c - round(s / 2 / h)); R = (c + round(s / 2 / h), c + round((s / 2 + w) / h))
    cu = np.zeros((Y + 1, X + 1), bool); V = np.zeros((Y + 1, X + 1))
    cu[0] = cu[-1] = True; cu[:, 0] = cu[:, -1] = True
    cu[hd:hd + t + 1, L[0]:L[1] + 1] = True; V[hd:hd + t + 1, L[0]:L[1] + 1] = .5
    cu[hd:hd + t + 1, R[0]:R[1] + 1] = True; V[hd:hd + t + 1, R[0]:R[1] + 1] = -.5
    if pour:
        g = round(pour / h); cu[hd:hd + t + 1, :L[0] - g + 1] = True; cu[hd:hd + t + 1, R[1] + g:] = True
    solid = cu[hd, :]  # mask follows the surface
    eps[hd:hd + m] = np.where(eps[hd:hd + m] > 0, mask_er, 1)
    for j in range(X):
        if solid[j] or solid[min(j + 1, X)]: eps[hd + t:hd + t + m, max(0, j - m):j + m] = mask_er
        if solid[j] != solid[min(j + 1, X)]: eps[hd:hd + t + m, max(0, j - m):j + m] = mask_er
    # edge conductances from the cells on both sides
    ex = np.zeros((Y + 1, X)); ex[1:-1] = (eps[1:] + eps[:-1]) / 2; ey = np.zeros((Y, X + 1)); ey[:, 1:-1] = (eps[:, 1:] + eps[:, :-1]) / 2
    def flux(v):
        q = np.zeros_like(v); d = ex * (v[:, 1:] - v[:, :-1]); q[:, :-1] -= d; q[:, 1:] += d
        d = ey * (v[1:] - v[:-1]); q[:-1] -= d; q[1:] += d; return q
    free = ~cu; dg = np.zeros_like(V); dg[:, :-1] += ex; dg[:, 1:] += ex; dg[:-1] += ey; dg[1:] += ey; dg[dg == 0] = 1
    r = np.where(free, -flux(V), 0); x = np.zeros_like(V); z = r / dg; p = z.copy(); rz = (r * z).sum()
    for _ in range(6000):
        q = np.where(free, flux(p), 0); a = rz / (p * q).sum(); x += a * p; r -= a * q; z = r / dg; n = (r * z).sum()
        if n < 1e-16: break
        p = z + n / rz * p; rz = n
    q = flux(V + x); return q[hd:hd + t + 1, L[0]:L[1] + 1].sum() * 8.854e-12  # charge at +0.5 V against -0.5 V = C for 1 V
if __name__ == "__main__":
    w, s = float(sys.argv[1]), float(sys.argv[2]); pour = float(sys.argv[3]) if len(sys.argv) > 3 else 0
    z = []
    for k in (1, 2):  # two grids, extrapolated to an infinitely fine one
        C, C0 = cap(w, s, pour, 4.1, 3.8, k), cap(w, s, pour, 1, 1, k); z.append(1 / (2.998e8 * np.sqrt(C * C0)))
    print(f"w {w} gap {s} pour {pour or 'none'}: Zdiff {2 * z[1] - z[0]:.1f} ohm ({z[0]:.1f} at 5 um, {z[1]:.1f} at 2.5 um), er_eff {C / C0:.2f}")
