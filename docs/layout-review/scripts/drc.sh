#!/bin/bash
# DRC with zone refill. SAVES the refilled zones into the given board. Prints the counts and every item.
# The board needs a .kicad_pro and .kicad_dru of the same name next to it, and the repo's library folders around it.
# Usage: bash drc.sh board.kicad_pcb report.json
CLI=${CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
"$CLI" pcb drc --severity-all --refill-zones --save-board --format json -o "$2" "$1" 2>&1 | grep Found
python3 - "$2" <<'P'
import json, sys
d = json.load(open(sys.argv[1]))
for v in d["violations"] + d["unconnected_items"]: print(v["type"], v["description"][:110], "|", " / ".join(i["description"][:60] + str(i["pos"]) for i in v["items"]))
P
