#!/bin/bash
# Builds stage 1 in a copy of the repo and checks it. Nothing in the repo itself is written.
# Result: WORK/eda/s1.kicad_pcb.
# Starts from the board before stage 1, commit c101639, so it still works now that stage 1 is in eda/.
# Usage: bash prototype.sh WORK          (an empty or new folder outside the repo; takes about 30 s)
set -e
H=$(cd "$(dirname "$0")" && pwd); REPO=$(cd "$H/../../.." && pwd); W=$1; [ -n "$W" ] || { echo "folder?"; exit 1; }
KIPY=${KIPY:-/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3}
export CLI=${CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
mkdir -p "$W"; rsync -a --exclude .git --exclude .history --exclude production "$REPO/" "$W/"
cd "$W/eda"; git -C "$REPO" show c101639:eda/digiq_bridge.kicad_pcb > digiq_bridge.kicad_pcb
for n in s1; do cp digiq_bridge.kicad_pro $n.kicad_pro; cp digiq_bridge.kicad_dru $n.kicad_dru; done
"$CLI" sch export netlist --format kicadsexpr -o ../sch.net digiq_bridge.kicad_sch >/dev/null
check() { echo "== $1"; bash "$H/drc.sh" $1.kicad_pcb ../$1.json; "$KIPY" "$H/netcheck.py" ../sch.net $1.kicad_pcb 2>/dev/null | tail -1; "$KIPY" "$H/lengths.py" $1.kicad_pcb 2>/dev/null > ../$1.len; }
"$KIPY" "$H/apply_stage1.py" digiq_bridge.kicad_pcb s1.kicad_pcb 2>/dev/null; check s1
"$KIPY" "$H/lengths.py" digiq_bridge.kicad_pcb 2>/dev/null > ../before.len; for n in s1; do echo "== length changes in $n"; diff ../before.len ../$n.len || true; done
