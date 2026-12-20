#!/usr/bin/env python3
"""Tidiness and coupling: parallel runs, corner angles, joints that do not meet, stubs, redundant copper, vias without use.

Usage: $KIPY tidy.py board.kicad_pcb
"""
import sys, math, collections
import pcbnew
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1])
PL = {"GND", "V3P3", "V1P8", "V1P0", "V1P2", "V2P5", "V5", "VBUS"}
xy = lambda v: (round(mm(v.x), 4), round(mm(v.y), 4))
S = [(t.GetNetname(), t.GetLayerName(), xy(t.GetStart()), xy(t.GetEnd()), mm(t.GetWidth())) for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
V = [(t.GetNetname(), xy(t.GetPosition())) for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
def dpt(p, a, e):
    dx, dy = e[0] - a[0], e[1] - a[1]; n = dx * dx + dy * dy; u = 0 if n == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)
# 1 parallel runs
pair_of = lambda n: n[:-2] if n[-2:] in ("_P", "_N") else n
cpl = collections.Counter(); step = .1
for n, l, a, e, w in S:
    if n in PL: continue
    L = math.dist(a, e); k = max(1, round(L / step)); hit = collections.Counter()
    for m, l2, a2, e2, w2 in S:
        if l2 != l or m in PL or pair_of(m) == pair_of(n): continue
        if max(a2[0], e2[0]) < min(a[0], e[0]) - .6 or min(a2[0], e2[0]) > max(a[0], e[0]) + .6 or max(a2[1], e2[1]) < min(a[1], e[1]) - .6 or min(a2[1], e2[1]) > max(a[1], e[1]) + .6: continue
        for i in range(k):
            p = (a[0] + (e[0] - a[0]) * (i + .5) / k, a[1] + (e[1] - a[1]) * (i + .5) / k)
            if dpt(p, a2, e2) - (w + w2) / 2 < .16: hit[m] += L / k
    for m, v in hit.items(): cpl[(n, m)] += v
print("== longest parallel runs with an edge gap below 0.16 mm (both directions listed once)")
seen = set(); rows = []
for (n, m), v in cpl.most_common():
    if (m, n) in seen: continue
    seen.add((n, m)); rows.append((v, n, m))
for v, n, m in rows[:22]: print(f"  {v:5.1f} mm  {n} / {m}")
for key in ("PCLK", "CLK_100M", "CCLK", "FLASH_CLK", "XTAL", "FX3_SS", "SSRX", "SSTX", "FB", "ILM", "R_USB"): print(f"  {key}:", [(round(v, 1), n, m) for v, n, m in rows if key in n or key in m][:6])
# 2 corners
ends = collections.defaultdict(list)
for s in S:
    for p, o in ((s[2], s[3]), (s[3], s[2])): ends[(s[0], s[1], p)].append((o, s[4]))
vp = {v for v in V}; pads = [(p.GetNetname(), p) for f in b.GetFootprints() for p in f.Pads()]
def inpad(n, p): return any(pn == n and q.HitTest(pcbnew.VECTOR2I(pcbnew.FromMM(p[0]), pcbnew.FromMM(p[1]))) for pn, q in pads)
acute = []; right = 0
for (n, l, p), o in ends.items():
    if len(o) == 2 and (n, p) not in vp:
        A, B = [(x[0][0] - p[0], x[0][1] - p[1]) for x in o]; c = (A[0] * B[0] + A[1] * B[1]) / (math.hypot(*A) * math.hypot(*B) + 1e-12); ang = math.degrees(math.acos(max(-1, min(1, c))))
        if ang < 89 and not inpad(n, p): acute.append((round(ang), n, l, p))
        elif ang < 91 and not inpad(n, p): right += 1
print(f"== corners sharper than 90 degrees: {len(acute)}, right angles: {right}"); [print("  ", x) for x in sorted(acute)[:15]]
# 3 dangling ends
dang = []
for (n, l, p), o in ends.items():
    if len(o) > 1: continue
    if any(v[0] == n and math.dist(v[1], p) < .2 for v in V) or inpad(n, p): continue
    others = [s for s in S if s[0] == n and s[1] == l and not (p in (s[2], s[3])) and dpt(p, s[2], s[3]) < s[4] / 2 + .05]
    if not others: dang.append((n, l, p, round(math.dist(p, o[0][0]), 2)))
print("== track ends that touch nothing:", len(dang), dang[:20])
# 4 duplicates and overlaps
dup = 0; ov = []
for i, s in enumerate(S):
    for t in S[i + 1:]:
        if s[:2] != t[:2]: continue
        if {s[2], s[3]} == {t[2], t[3]}: dup += 1; continue
        La, Lb = math.dist(s[2], s[3]), math.dist(t[2], t[3])
        if min(La, Lb) > .3 and all(dpt(p, s[2], s[3]) < .02 for p in (t[2], t[3])): ov.append((s[0], s[1], t[2], t[3]))
print("== identical tracks:", dup, " tracks lying fully inside another:", len(ov), ov[:10])
# 5 short segments, vias per net
print("== segments shorter than 0.1 mm:", sum(math.dist(s[2], s[3]) < .1 for s in S), "of", len(S))
vc = collections.Counter(v[0] for v in V if v[0] not in PL); print("== nets with most vias:", vc.most_common(16))
