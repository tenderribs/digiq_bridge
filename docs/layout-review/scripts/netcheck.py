#!/usr/bin/env python3
"""Full pad-by-pad netlist comparison: exported schematic netlist against the PCB.

kicad-cli caps every DRC/parity type at 199 entries, so its parity list cannot prove a match. This script can.

Usage:
  kicad-cli sch export netlist --format kicadsexpr -o sch.net eda/digiq_bridge.kicad_sch
  $KIPY netcheck.py sch.net eda/digiq_bridge.kicad_pcb
"""
import re, sys, collections
import pcbnew

tok = re.findall(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()]+', open(sys.argv[1]).read())
st = [[]]
for t in tok:
    if t == "(": st.append([])
    elif t == ")": x = st.pop(); st[-1].append(x)
    else: st[-1].append(t.strip('"'))
root = st[0][0]
sch = {}
for nets in [x for x in root if x[0] == "nets"]:
    for n in nets[1:]:
        name = [x[1] for x in n if x[0] == "name"][0]
        for nd in [x for x in n if x[0] == "node"]:
            d = {x[0]: x[1] for x in nd[1:] if len(x) > 1}
            sch[(d["ref"], d["pin"])] = name
comps = {[x[1] for x in c if x[0] == "ref"][0]: ([x[1] for x in c if x[0] == "value"] or [""])[0]
         for k in root if k[0] == "components" for c in k[1:]}

b = pcbnew.LoadBoard(sys.argv[2])
pcb = {}
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNumber():
            pcb.setdefault((f.GetReference(), p.GetNumber()), set()).add(p.GetNetname())
err = 0
for k, v in pcb.items():
    if len(v) > 1: print("pads with one number on several nets:", k, v); err += 1
# the two partitions must be a bijection
s2p, p2s = collections.defaultdict(set), collections.defaultdict(set)
for k, v in sch.items():
    if k not in pcb: print("schematic pin without pad:", k, v); err += 1; continue
    for n in pcb[k]: s2p[v].add(n); p2s[n].add(v)
for k, v in pcb.items():
    if k not in sch and v != {""}:
        print("pad on a net without schematic pin:", k, v)
for n, v in s2p.items():
    if len(v) > 1: print("schematic net split on the PCB:", n, v); err += 1
for n, v in p2s.items():
    if len(v) > 1 and n: print("PCB net joins schematic nets:", n, v); err += 1
refs = {f.GetReference(): f.GetValue() for f in b.GetFootprints()}
for r in sorted(set(refs) ^ set(comps)): print("only on one side:", r)
for r in sorted(set(refs) & set(comps)):
    if refs[r] != comps[r]: print("value differs:", r, comps[r], "->", refs[r])
print(f"{len(sch)} schematic pins, {len(pcb)} numbered pads, {len(s2p)} nets, {len(refs)} footprints, {err} errors")
