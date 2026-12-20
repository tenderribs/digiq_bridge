# Layout review of digiq_bridge

Reviewed: the working-tree version of `eda/digiq_bridge.kicad_pcb`, saved 2026-12-20 11:30. It differs from commit `c101639` only in how KiCad wrote the file and in three board properties. Coordinates are board-file millimetres, so the top left corner is (100, 60).

## Verdict

**The layout works and can be ordered after small fixes.** I found no wrong connection and no critical defect. The impedance-controlled pairs, the planes and the converters are good.

| Severity | Count | IDs |
|---|---|---|
| Critical | 0 | |
| Major | 2 | F-01, F-04 |
| Minor | 5 | F-02, F-03, F-06, F-07, F-08 |
| Cosmetic | 2 | F-05, F-09 |

- **F-01** is a weak spot in the VBUS path. It only matters if the board draws far more than its normal current.
- **F-04** is about the exported production files, not the layout. Do not order with the files that are in `eda/production/` now.

**Shrinking:** 95 x 55 mm is possible with low risk. I built it on a copy and it passes every check. It saves 8 % of the area and no money. Going further is not worth it. **Decision of 2026-12-20: the board stays at 95 x 60 mm.**

## Findings

### Major

#### F-01 VBUS enters the board through two small vias

| | |
|---|---|
| Location | J3, net VBUS: vias (186.45, 87.80) and (186.30, 90.00), both 0.4/0.2 mm, and the 0.2 mm F.Cu tracks from the J3 pads |
| Measured | At 1.4 A, the limit of U10: 1.03 A in one via and 0.37 A in the other, up to 5.6 A/mm in the F.Cu tracks |
| Requirement | VERIFICATION.md, "For later layout changes": size VBUS and V5 for 1.5 A |
| Evidence | `irdrop.py`. A 0.2 mm hole with 18 µm plating carries about 0.5 A (inner-layer curve) to 1 A (outer-layer curve) for a 10 K rise by the IPC-2221 formula |
| Consequence | None at the normal 0.42 A. During an overload just below the U10 limit, one via carries nearly all of it. If that via cracks, the other one carries everything |
| Confidence | High for the geometry. Medium for the split: the model feeds all four contacts equally, and real contact resistance evens it out to about 0.7 A each |

The rest of VBUS has ten or more vias in parallel, so this is the only narrow point.

#### F-04 The exported production files list parts that must not be fitted

| | |
|---|---|
| Location | `eda/production/bom.csv`, exported 11:04. The folder is ignored by git. Cause: `"EXCLUDE DNP": false` in `eda/fabrication-toolkit-options.json` |
| Measured | R29, R31, R33 and R34 are in the 10k line (quantity 9), and U3 has its own line. All five are "do not populate" in the schematic. `positions.csv` correctly leaves them out |
| Consequence | BOM and placement file contradict each other. If someone "repairs" that by adding the parts, the PMODE pins get a pull-up and a pull-down each, and the FX3 may not start in USB boot mode |
| Second problem | The column "LCSC Part #" holds manufacturer part numbers. `eda/digiq_bridge_jlc_bom.csv` has the LCSC numbers and leaves the five parts out |
| Confidence | High for the files. Not known: how JLCPCB would react to the mismatch |

VERIFICATION.md already has "export the production files again" as an open item. It was done, but with this setting.

### Minor

#### F-02 Some layer changes have no GND via nearby

| | |
|---|---|
| Requirement | AN70707 p. 10: GND vias about 40 mil (1 mm) from the SuperSpeed signal vias |
| SuperSpeed | RX1_P at (188.27, 91.32): 2.37 mm. RX1_N at (188.27, 90.8): 2.75 mm. The plated shell slot of J3 is closer, at 1.74 mm and 2.25 mm. TX1_N: 1.33 mm. SSRX_P: 1.12 mm |
| All signals | 159 of 293 signal vias are further than 1 mm from a GND via. Worst: GPIF_DQ8 at (145.55, 94.45) with 4.08 mm |
| Evidence | `refplane.py` |
| Consequence | Slightly more crosstalk and radiation where a return current has to find its way from In1 to In4. Not a functional problem |
| Confidence | High for the distances, low for a visible effect |

There is legal space for 20 more vias. The rest of the GPIF area is full.

#### F-03 The GPIF bus is less well matched than Infineon asks

| | |
|---|---|
| Measured | 42 lines from 23.1 mm to 43.2 mm including via height, so a spread of 20.1 mm. PCLK is 25.6 mm. The largest difference to PCLK is 17.6 mm, about 106 ps |
| Requirement | AN70707 p. 6: within 500 mil (12.7 mm) |
| Outlier | GPIF_DQ12 with 43.2 mm and 4 vias between RN9 and U4. The next one is DQ1 with 39.3 mm |
| Consequence | None. VERIFICATION.md allows 0.3 ns of mismatch, and the bus uses a third of that |
| Confidence | High |

**Recommendation: accept.** VERIFICATION.md lists trace lengths as not covered, so this fills that gap. Rerouting the bus would put more at risk than it gains.

#### F-06 The screws of J1 can connect chassis to GND

| | |
|---|---|
| Location | B.Cu, around the CHASSIS pads of J1 at (107.11, 73.37) and (107.11, 104.63) |
| Measured | The GND copper starts about 2.5 mm from the hole centre |
| Requirement | 3M drawing TS-0755, sheet 3, note 2: M2.5 screws from the back. Their head is about 5 mm wide, a washer about 6 mm |
| Consequence | Only solder mask separates the screw from GND. If it is scratched, the 1 MΩ / 4.7 nF isolation between chassis and GND is bypassed |
| Confidence | High for the geometry, medium that it happens |

#### F-07 C45 is on the wrong side of U3

C45 decouples the supply of the EEPROM U3 (pin 8 at (167.03, 106.41)). It sits at (174.2, 106.4) on the far side, about 6.7 mm away. U3 is not fitted today, so this only matters if it is ever added. Confidence: high.

#### F-08 The silkscreen does not say what things are

- Connectors, rails and LEDs have no functional names, only references such as TP7 and D4. There is no board name and no revision.
- The LED references stand turned between the resistors, so it is unclear which one belongs to which LED.
- SW1 (FPGA reconfiguration) and SW2 (user button) are 8.2 mm apart and look the same.
- Pin 1 of the JTAG header is marked only by a small tick.

Consequence: mistakes during bring-up, such as pressing the wrong button. Confidence: high.

### Cosmetic

- **F-05 Two sharp corners in USB pairs.** TX2_N at (185.594, 84.256) and USB_D_N at (165.694, 91.906), both on B.Cu, have an inside angle of 58°. AN70707 p. 13 asks for 45° bends. At this size there is no measurable effect.
- **F-09 Small leftovers.**
  - V5 tracks lie on top of each other at B.Cu (165.05, 85.9 to 88.7) and F.Cu (161.65 to 162.3, 93.95).
  - At the edge of U2, the LVDS tracks change width at 18 points where the ends overlap but do not meet, for example SDAT7_P at (125.75, 83.615) and (125.80, 83.65). The copper is connected. KiCad's length tool may stop there.
  - USBC_OUT1 to OUT3 are 55 mm to 59 mm long with 6 to 11 vias. They are static signals.

## Judgement calls I would leave alone

- **Crystal next to SuperSpeed.** The XTALIN via (164.6, 87.85) is 0.22 mm from SSTX_P. More distance would mean moving the pair.
- **R7 at the flash end of CCLK.** Source termination belongs at the FPGA, but 30 mm is short for this edge rate.
- **C42 and C51.** I agree with VERIFICATION.md that moving them is not worth it.
- **Tidiness in general.** Good: no loose ends, no long parallel runs (5.3 mm at most), repeated blocks for the converters, all parts on one side.

## Checked and good

| Topic | Result |
|---|---|
| Netlist | 1016 pins compared, 0 differences (`netcheck.py`) |
| Design rules | 0 violations, 0 unconnected, zones refilled |
| Footprint pin numbers | U1, U3, U5, U9, U10, U11, D7, D9 to D11, Y1, Y2, SW1, J2, C16 and the LEDs match their data sheets. J1 matches the 3M drawing, including the position at the board edge |
| LVDS | No vias, skew up to 0.003 mm, lanes within 2.2 mm |
| USB | Skew up to 0.017 mm. The limit is 0.12 mm (AN70707 p. 9) |
| Impedance | Own field solver: USB 88 Ω (goal 90 Ω ±7 %), LVDS 96 Ω (goal 100 Ω ±10 %). The pour next to the pairs makes it a little lower than the project's figures |
| Planes | In1 and In4 are solid under all pairs |
| Voltage drop | 10 mV at most, on 1.0 V at 1.0 A |
| Converters | Same arrangement as the example in TI SLVSB70C p. 16 |

**About the parity check:** KiCad stops each type of DRC message at 199 entries. A list with 398 parity messages is therefore cut off and proves nothing. That is why I compared the netlist pad by pad.

## Shrinking the board

### What limits the size

- **Height:** J1 is 39.3 mm tall, with a mounting hole above and below it. In the middle, two rows of converters, the FPGA with its capacitors, and the oscillator row stand on top of each other. Only the bottom row (JTAG, buttons, LEDs) has slack.
- **Width:** J1, LVDS, FPGA, GPIF, FX3, USB switch, ESD parts and J3 form one chain from edge to edge. Every millimetre has to come out of matched routing.
- **Area:** the parts take 41 % of the board, on one side.

### Options

| | Today | Modest | Aggressive |
|---|---|---|---|
| Outline | 95 x 60 mm | **95 x 55 mm** | about 86 x 52 to 55 mm |
| Area | 100 % | 92 % | about 80 % |
| Rerouted | | JTAG, buttons, LEDs, DONE, INIT_B, PROGRAM_B | LVDS, USB, GPIF, most of the rest |
| Risk | | Low | High, and all signal checks start again |
| Signals and heat | | LVDS, USB, GPIF and converters unchanged | Less copper, tighter pairs |
| Price tier | up to 100 x 100 mm | same | same |
| State | | Built and checked on a copy | Estimate only |

The next cheaper JLCPCB tier ends at 50 x 50 mm, according to [their 6-layer offer](https://jlcpcb.com/events/6-layer-pcb). J1, the FPGA, the FX3 and J3 do not fit into that on one side.

### Recommendation

- **95 x 55 mm:** do it if a smaller board is useful to you. There is no other reason to: it costs the same. It also moves the two buttons apart.
- **Aggressive:** do not do it.

The modest version changes the hole pattern from 86.6 x 51.6 mm to 86.6 x 47.6 mm. At H3 the screw head (5.5 mm) ends 0.4 mm from the courtyard of J1, so a 7 mm washer does not fit.

## Could not check

- **J3 footprint.** The JAE PDF in the repo has no land pattern. This is already an open item. Check it before ordering.
- **Part rotation at JLCPCB.** Look at the placement preview, above all U2, U4, U5 to U8, U10, U11, the diodes and C16.
- **MDR cable.** Whether it is wired pin to pin is an open question in spec.md.
- **Signal quality.** I calculated impedance and lengths, but did not simulate eye diagrams or emissions.
- **Heat.** Estimated from currents only, not simulated.
- **Price.** The tiers come from public pages. Get a quote for the real options, also for the 0.4 mm vias with 0.2 mm holes, which [JLCPCB](https://jlcpcb.com/capabilities/pcb-capabilities) may charge extra for.
