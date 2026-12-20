#!/usr/bin/env python3
"""Write LCSC, MPN and Manufacturer fields into the KiCad schematic, number its power symbols and export the JLCPCB BOM.

`pcb apply schematic` does not write these fields itself, and it names power symbols with a hash that KiCad reports as
not annotated when it ends in a letter. It keeps both once they are there. Run this after each `pcb apply schematic`:

    python3 tools/jlc_bom.py
"""

import csv
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EDA = ROOT / "eda"
BOM = ROOT / "eda" / "digiq_bridge_jlc_bom.csv"
FIELDS = ("LCSC", "MPN", "Manufacturer")


def lcsc_table():
    """MPN to LCSC number, from the table in modules/Passives.zen."""
    source = (ROOT / "modules" / "Passives.zen").read_text()
    table = source[source.index("LCSC = {") : source.index("GLOBAL_SOURCING")]
    return dict(re.findall(r'"([^"]+)": "(C\d+)"', table))


def parts():
    """Component path to part data, for every component that is in the BOM."""
    out = subprocess.run(
        ["pcb", "bom", "digiq_bridge.zen", "-f", "json"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout
    lcsc = lcsc_table()
    found = {}
    for line in json.loads(out):
        for member in line["members"]:
            mpn = member["mpn"]
            found[member["path"]] = {
                "LCSC": lcsc.get(mpn, "Global Sourcing"),
                "MPN": mpn,
                "Manufacturer": member["manufacturer"],
            }
    return found


def prop(block, name):
    match = re.search(r'\n\t\t\(property "%s" "((?:[^"\\]|\\.)*)"' % re.escape(name), block)
    return match and match.group(1)


def set_prop(block, name, value):
    if prop(block, name) is not None:
        return re.sub(
            r'(\n\t\t\(property "%s" )"(?:[^"\\]|\\.)*"' % re.escape(name),
            lambda m: m.group(1) + json.dumps(value, ensure_ascii=False),
            block,
            count=1,
        )
    at = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", block)
    text = (
        f'\n\t\t(property "{name}" {json.dumps(value, ensure_ascii=False)}\n\t\t\t(at {at[1]} {at[2]} 0)\n'
        "\t\t\t(hide yes)\n\t\t\t(show_name no)\n\t\t\t(do_not_autoplace no)\n"
        "\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)\n\t\t)"
    )
    pin = block.index("\n\t\t(pin ")
    return block[:pin] + text + block[pin:]


def number_power_symbols():
    """Replace the hash in each power symbol reference by a number that is unique in the schematic."""
    sheets = {sheet: sheet.read_text() for sheet in sorted(EDA.glob("*.kicad_sch"))}
    references = [ref for source in sheets.values() for ref in re.findall(r'\(property "Reference" "(#PWR[^"]*)"', source)]
    used = {ref for ref in references if re.fullmatch(r"#PWR\d{4}", ref)}
    free = (ref for ref in (f"#PWR{n:04d}" for n in range(1, 10000)) if ref not in used)
    number = {ref: next(free) for ref in references if ref not in used}
    for sheet, source in sheets.items():
        sheet.write_text(re.sub(r'"(#PWR[^"]*)"', lambda m: f'"{number.get(m[1], m[1])}"', source))


def main():
    number_power_symbols()
    data = parts()
    placed = {}
    for sheet in sorted(EDA.glob("*.kicad_sch")):
        source = sheet.read_text()

        def update(match):
            block = match.group(0)
            path = prop(block, "Path")
            if path not in data:
                return block
            for name in FIELDS:
                block = set_prop(block, name, data[path][name])
            placed[path] = {
                "Reference": prop(block, "Reference"),
                "Value": prop(block, "Value"),
                "Footprint": prop(block, "Footprint").split(":")[-1],
                "DNP": "\n\t\t(dnp yes)" in block,
                **data[path],
            }
            return block

        sheet.write_text(re.sub(r"\n\t\(symbol\n.*?\n\t\)(?=\n)", update, source, flags=re.S))

    missing = sorted(set(data) - set(placed))
    if missing:
        sys.exit("Not placed in the schematic, run `pcb apply schematic` first: " + ", ".join(missing))

    groups = {}
    for part in placed.values():
        if not part["DNP"]:
            groups.setdefault((part["MPN"], part["Footprint"]), []).append(part)
    natural = lambda ref: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", ref)]
    rows = []
    for (mpn, footprint), members in groups.items():
        refs = sorted((m["Reference"] for m in members), key=natural)
        first = members[0]
        rows.append([first["Value"], ",".join(refs), footprint, first["LCSC"], mpn, first["Manufacturer"], len(refs)])
    rows.sort(key=lambda row: natural(row[1]))
    with BOM.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            ["Comment", "Designator", "Footprint", "LCSC Part #", "Manufacturer Part Number", "Manufacturer", "Quantity"]
        )
        writer.writerows(rows)
    print(f"{len(placed)} components, {len(rows)} BOM lines, {sum(p['DNP'] for p in placed.values())} not fitted: {BOM}")


if __name__ == "__main__":
    main()
