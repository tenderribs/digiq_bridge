# Handover: fixing the layout of digiq_bridge

For the engineer who makes the changes. The reasons for each item are in [REVIEW.md](REVIEW.md), under the same IDs. Coordinates are board-file millimetres, the top left corner is (100, 60).

## Summary

| Stage | Content | State |
|---|---|---|
| 1 | F-01, F-02, F-05 to F-09 on the 95 x 60 mm board | **Done**, in `eda/` |
| 2 | Shrink to 95 x 55 mm | **Dropped.** The board stays at 95 x 60 mm |
| 3 | Documents and production files (F-04) | Documents and export setting done. **Export still to do** |

The board has 0 DRC violations, 0 unconnected items and 0 netlist differences.

## Status

State on 2026-12-20. The sections below are the original instructions. Where they differ from this table, the table is right, and the scripts in `scripts/` match it.

| ID | State | Result | Different from the instructions |
|---|---|---|---|
| F-01 | Done | 0.51 A in a via, 2.8 A/mm on F.Cu | First via at (188.25, 87.78), not 87.76: more distance to the via of TX2 |
| F-02 | Done, one criterion missed | 134 signal vias beyond 1 mm. RX1_P 1.50 mm, **RX1_N 1.87 mm, the goal was 1.5 mm** | Via at RX1 moved to (189.45, 92.25). At (188.75, 92.22) its hole is 0.05 mm from the shell slot of J3. KiCad does not check slots, `holes.py` does. No legal place is more than 0.04 mm closer |
| F-03 | Left as it is | 106 ps at most | |
| F-04 | Setting done, **export open** | `"EXCLUDE DNP": true` | `eda/production/` was not touched and is out of date |
| F-05 | Done | Skew 0.012 mm for TX2, 0.112 mm for USB_D | Track ends now meet exactly |
| F-06 | Done | GND pour starts 3.50 mm from the hole centres | Radius 3.52 mm, because the circle is a polygon with 32 corners |
| F-07 | Done | C45 is 1.34 mm from pin 8 | |
| F-08 | Done | No silk messages | SW1 and SW2 moved down by 0.5 mm, so that PROG and USER both stand above their button. Y1 reference moved above Y1. Rail names above the test points where there is room |
| F-09 | Done | 0 doubled tracks | Also one GND track at (109.85, 95.65). The LVDS joints were left alone |

`pcb apply layout digiq_bridge.zen` was tested on a copy with the stage 1 board. It leaves the board file unchanged, byte for byte.

## Before you start

```sh
KIPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
S=docs/layout-review/scripts
bash $S/prototype.sh /some/empty/folder     # about 30 s, writes only into that folder
```

It starts from the board before stage 1 (commit `c101639`). This gives `eda/s1.kicad_pcb` (stage 1) in that folder.

- **The board in `eda/` has uncommitted changes by the user.** Keep a copy before you overwrite it. Do not use `git checkout` or `git restore` on it.
- **Close KiCad first.** There is a lock file `eda/~digiq_bridge.kicad_pro.lck`. I saw no running KiCad, so it is probably a leftover, but an open editor would overwrite your result.

## Stage 1: fixes at the current size

`apply_stage1.py` does all of these. The items do not depend on each other, so you can leave out single ones.

### Must do

**F-01 VBUS entry at J3**

1. Add VBUS vias 0.4/0.2 mm at (188.25, 87.76) and (188.20, 90.23).
2. Widen the VBUS tracks on F.Cu from 0.2 mm to 0.25 mm where they start at x > 186 and y > 87.
3. Give the VBUS zone on In3 this outline: (181, 65.6) (188.8, 65.6) (192.5, 72) (192.5, 82) (187.2, 84.2) (187.2, 87.3) (188.7, 87.3) (188.7, 90.7) (187.2, 90.7) (187.2, 91.3) (182.6, 91.3) (182.6, 86) (172.2, 86) (172.2, 80.5) (181, 80.5).

Accept if: `irdrop.py` shows at most 0.55 A in any VBUS via and at most 3 A/mm on F.Cu. The prototype has 0.51 A and 2.8 A/mm.

### Should do

**F-02 GND vias, 0.4/0.2 mm**

- At RX1: (188.75, 92.22)
- In the GPIF area: (145.7, 93.9) (152.95, 89.35) (151.85, 99.2) (152.6, 81.35) (151.0, 83.15) (147.1, 83.55) (143.05, 86.25) (161.0, 83.45) (149.55, 79.5) (150.2, 84.7) (159.6, 92.45) (159.35, 83.35) (136.3, 85.0) (150.15, 76.9) (165.95, 90.9) (161.95, 98.95) (150.05, 82.1) (151.6, 102.2) (148.25, 95.95)

Accept if: `refplane.py` counts at most 134 signal vias beyond 1 mm (159 before), RX1_N is at 1.5 mm or less (2.75 mm before), and DRC is clean. If you move other things, `stitch_search.py` finds new legal places.

**F-06 Screw heads of J1**

Add two rule areas on B.Cu that forbid zone fill only, radius 3.5 mm, centres (107.11, 73.37) and (107.11, 104.63). Do not forbid tracks: the CHASSIS track passes there.

Accept if: no GND copper on B.Cu within 3.5 mm of the two centres.

**F-07 C45**

1. Move C45 to (167.53, 107.75), rotation 0.
2. V3P3: F.Cu track 0.25 mm from the via (167.05, 107.0) to (167.05, 107.75).
3. GND: F.Cu track 0.25 mm from (168.01, 107.75) to a new via (168.6, 107.75).
4. Remove the old tracks of C45 and its vias (175.25, 106.4) and (173.7, 107.0).

Accept if: C45 pad 1 is less than 2 mm from U3 pin 8.

**F-08 Silkscreen**

Text height 1.0 mm, line 0.15 mm (the JLCPCB minimum). The references of these parts are hidden, the function is printed instead:

| Parts | Label |
|---|---|
| TP1, TP2 to TP5, TP6 to TP12 | RST, GND, then 1V0, 1V2, 1V8, 2V5, 3V3, 5V, VBUS |
| D3 to D6, D1, D2, D8 | LED0 to LED3, DONE, INIT, PWR |
| SW1, SW2 | PROG, USER |
| J2, J1, J3 | JTAG with "1" at pin 1, DIGITAL I/Q IN, USB-C |
| Board | digiq_bridge, rev A 2026-12 |

The revision text is my suggestion. Ask the user if they use another scheme.

Accept if: no silk messages in the DRC, and each label clearly belongs to one part in the render.

### Optional

- **F-05 corners.** The script replaces both corners with 45° pieces. This touches two USB pairs, which VERIFICATION.md says not to reroute. I think these 0.5 mm are fine. Accept if: `lengths.py` shows a skew of at most 0.05 mm for TX2 (prototype: 0.016 mm) and 0.2 mm for USB_D (prototype: 0.112 mm, the limit is 1.25 mm).
- **F-09 leftovers.** Delete the V5 tracks that lie inside a longer one: B.Cu (165.05, 88.15) to (165.05, 85.9) and F.Cu (161.65, 93.95) to (162.3, 93.95). The script does not do this, and I did not test it. Accept if: DRC still shows 0 unconnected. Leave the LVDS joints alone: the copper is right, and changing them means editing the pairs.
- **F-03 GPIF lengths.** Do nothing.

## Stage 2: dropped

The user decided on 2026-12-20 to keep 95 x 60 mm. The reasoning about the size is in [REVIEW.md](REVIEW.md#shrinking-the-board).

## Stage 3: documents and production files

1. **Documents:** update the outputs that show the board: `docs/pcb-*.png`. Add the changes to the layout section of VERIFICATION.md.
2. **F-04, must do:** set `"EXCLUDE DNP": true` in the Fabrication Toolkit and export again from the final board. Upload `eda/digiq_bridge_jlc_bom.csv` as the BOM, not `bom.csv`.

Accept if: R29, R31, R33, R34 and U3 are in neither the BOM nor `positions.csv`, and both files list the same parts.

## Do not change

| What | Why |
|---|---|
| LVDS, USB and GPIF routing (except F-05) | Skew, impedance and lengths are checked. VERIFICATION.md is based on this routing |
| Converters U5 to U8 with L1 to L4 and their capacitors | They follow TI's example layout. The VOS tracks and the small cut-outs around their vias belong to it |
| U10, D7, R50, C80, C82, C94, C95 | Checked against the TPS2595 data sheet |
| In1 and In4 | They must stay solid GND. No tracks there |
| Cut-outs on In1 and In2 under C96 and C97 | They are there on purpose, for the impedance at the capacitors |
| Footprint of J1 and its position at the edge | Matches the 3M drawing |
| L-shaped shell holes of J3 and their rule in `digiq_bridge.kicad_dru` | The rule is needed, see the comment in that file |
| Via size 0.4/0.2 mm | 0.45 mm for all vias gives 435 clearance violations |
| Connections and values | Only in the `.zen` files, never in KiCad |

## Measuring

`$KIPY` is KiCad's Python from above. Scripts with `python3` need the system Python, because they use numpy.

| Check | Command |
|---|---|
| DRC, **saves the board** | `bash $S/drc.sh board.kicad_pcb report.json` |
| Netlist | `kicad-cli sch export netlist --format kicadsexpr -o sch.net eda/digiq_bridge.kicad_sch`, then `$KIPY $S/netcheck.py sch.net board.kicad_pcb` |
| Lengths and skew | `$KIPY $S/lengths.py board.kicad_pcb` |
| Return vias and plane gaps | `$KIPY $S/refplane.py board.kicad_pcb 1.0` |
| Current and voltage drop | `$KIPY $S/export_copper.py board.kicad_pcb cu.json`, then `python3 $S/irdrop.py cu.json` |
| Pair width and gap | `$KIPY $S/pairgeom.py board.kicad_pcb` |
| Impedance | `python3 $S/zdiff.py 0.15 0.15 0.25` (width, gap, gap to the pour) |
| Capacitor distances | `$KIPY $S/decoupling.py board.kicad_pcb` |
| Loose ends, corners, parallel runs | `$KIPY $S/tidy.py board.kicad_pcb` |
| Gaps between holes, slots included | `$KIPY $S/holes.py board.kicad_pcb` |
| Every difference between two boards | `$KIPY $S/boarddiff.py old.kicad_pcb new.kicad_pcb` |
| Places for more GND vias | `$KIPY $S/stitch_search.py board.kicad_pcb out.json` (1 to 2 minutes) |

`kicad-cli` is in `/Applications/KiCad/KiCad.app/Contents/MacOS/` and not in the PATH.

## Pitfalls

- **DRC on a copy:** copy the whole repo, not only `eda/`. Otherwise KiCad does not find the footprint libraries and reports 199 false errors. The `.kicad_pro` and `.kicad_dru` need the same base name as the board.
- **199 entries:** KiCad cuts each type of DRC message off there. Use `netcheck.py` to compare the netlist.
- **Parity messages about a missing field "LCSC"** are harmless: the footprints call it `Lcsc`.
- **Zones:** a board written by a Python script has old zone fills. Run `drc.sh` before you measure currents or plane gaps, and before you export.
- **`tidy.py`** reports four V5 and VBUS ends that touch nothing. They end inside their own zone and are fine.
- **`apply_stage1.py`** expects the original board. It stops with an error if you run it twice.
- **`prototype.sh`** takes the board before stage 1 from git, so it repeats stage 1 but ignores later changes in `eda/`.
- **`pcb apply layout`** opens KiCad when it is done. Use `--no-open`.
- **Holes next to slots:** the DRC does not compare a via hole with a slot. Run `holes.py` after adding vias near J3.

## Decisions for the user

The size is decided: 95 x 60 mm. Still open:

1. **J3 footprint:** someone has to compare it with JAE drawing SJ115946 before ordering.
2. **Protection of the MDR inputs:** the LVDS lines have no ESD parts. Adding them is a schematic change and needs new LVDS routing. Fine for a lab board, worth a thought if cables are plugged in often.
3. **R60:** VERIFICATION.md suggests 900 kΩ instead of 910 kΩ in a later BOM. No layout change.
4. **Fiducials:** there are none on the board. JLCPCB adds its own on the panel rails. Only needed for another assembler.
