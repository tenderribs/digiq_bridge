# Design verification

Record of the checks made on the digiq_bridge design against [spec.md](spec.md) and the manufacturers' documents.

| # | Check | Date | Design commit | Result |
| --- | --- | --- | --- | --- |
| 1 | [FPGA and FX3 symbol pin numbers](#1-fpga-and-fx3-symbol-pin-numbers) | 2026-12-20 | `5e64fe0` | Pass |
| 2 | [FPGA I/O check in Vivado](#2-fpga-io-check-in-vivado) | 2026-12-20 | `5e64fe0` | Pass |

## 1. FPGA and FX3 symbol pin numbers

**Result: pass.** All 256 FPGA pins and all 121 FX3 pins match the official files. No pin is missing, extra, duplicated or swapped.

### Sources

| Part | Document | Origin | SHA-256 (first 16 digits) |
| --- | --- | --- | --- |
| XC7A35T-2FTG256C | [xc7a35tftg256pkg.txt](https://download.amd.com/adaptive-socs-and-fpgas/developer/adaptive-socs-and-fpgas/package-pinout-files/a7packages/xc7a35tftg256pkg.txt), 2013-10-04 | Downloaded from AMD on 2026-12-20. Byte-identical to [the copy in this repo](components/reference/AMD_xc7a35tftg256_pinout.txt). | `de57fb088ba58b99` |
| CYUSB3014-BZXI | Data sheet 001-52136 Rev. *R, 2015-03-27 | [Copy in this repo](components/CYUSB3014-BZXI/CYUSB3014-BZXI.pdf) | `87a3bd0918148fc2` |
| CYUSB3014-BZXI | Data sheet 001-52136 Rev. *Z, 2022-09-29 | [Copy in this repo](components/CYUSB3014-BZXI/infineon-cyusb301x-cyusb201x-ez-usb-fx3-superspeed-usb-controller-datasheet-en.pdf) | `50e75613444d8f42` |

### What was compared

| Item | FPGA | FX3 |
| --- | --- | --- |
| Ball numbers in the library symbol | 256 of 256 | 121 of 121 |
| Pin names in the library symbol | Identical to AMD's names | Match the data sheet (see below) |
| Ball table in [FpgaPins.zen](modules/FpgaPins.zen) | 170 of 170 user I/O | n/a |
| Symbol embedded in the KiCad schematic | Same as the library | Same as the library |
| Connections of each ball: Zener netlist against a netlist exported from the schematic with KiCad 10.0.9 | No differences | No differences |
| PCB pad nets against the Zener netlist | No differences | No differences |
| Footprint pad positions | On the top-view grid, A1 in the correct corner | On the top-view grid, A1 in the correct corner |
| Ground, supply and other dedicated balls | On the net the pin name calls for | On the net the pin name calls for, or unconnected |

The FX3 symbol was checked against both the ball map figure and the pin table (Table 7), in both revisions. It names the bus pins by function (`DQ16`, `SLCS_N`) where Infineon gives GPIO numbers. Those names were checked against the 32-bit data bus and slave FIFO columns of Table 7; for example, `DQ16` is GPIO[33] on ball K2.

The comparison was scripted. As a test of the script, two pins were swapped in a copy of each symbol, and it reported both swaps.

### Notes

- **FX3 ball D11:** Infineon's documents disagree. The Rev. *Z ball map shows NC; the Rev. *Z pin table and all of Rev. *R show O[60], an output. The board leaves D11 unconnected, which is correct in both cases.
- **FX3 data sheet revision:** this repo holds both Rev. *R and Rev. *Z. The ball assignments are the same, but Rev. *Z adds GPIF II timing at 100 MHz and more errata. Use Rev. *Z for the later checks.

### Not covered

This check shows that each ball number carries the right name. It does not cover:

- whether the circuit around each ball is right: boot straps, supply order, decoupling, terminations;
- the pin numbers of the other parts, such as the USB-C receptacle, the HD3SS3220 and the MDR connector.

## 2. FPGA I/O check in Vivado

**Result: pass**, for the XC7A35T-2FTG256C and the second-source XC7A35T-1FTG256C. Vivado accepts the pinout of the schematic with no errors, critical warnings or DRC violations, and the simulation passes with no errors.

### Method

The netlist is exported from the KiCad schematic, and [gen_board.py](RTL/gen_board.py) traces each signal from its far end (MDR connector pin, FX3 ball, flash pin) through the series resistors to the FPGA ball. The pin constraints and the simulated board wiring are generated from that trace, so they follow the schematic. Only the MDR pin table of [spec.md](spec.md) and the port names are typed in.

| File in [RTL/](RTL/) | Contents |
| --- | --- |
| [io_check.sv](RTL/io_check.sv) | FPGA design that uses every connected FPGA I/O: 7:1 LVDS receiver, 100 MHz GPIF bus, control lines. It is for checking only, not the product gateware. |
| [tb_io_check.sv](RTL/tb_io_check.sv) | Testbench: drives the MDR connector pins and models the FX3 side |
| [io_check.tcl](RTL/io_check.tcl), [timing.xdc](RTL/timing.xdc) | Vivado build, checks and timing constraints |
| [generated/](RTL/generated/) | Pin constraints, bank supplies and board wiring from the schematic |
| [run.sh](RTL/run.sh) | Runs everything. Vivado runs on the SSH host `vivado`; reports return to `RTL/out/` (not in git). |

To repeat the check after a pin swap, run `RTL/run.sh`. Vivado 2026.1 and KiCad 10.0.9 were used.

### Results

| Check | -2 | -1 |
| --- | --- | --- |
| FPGA I/O placed on the balls of the schematic | 80 of 80 | 80 of 80 |
| I/O standard fits the bank supply: bank 35 at 2.5 V (LVDS_25), banks 14, 15 and 34 at 3.3 V (LVCMOS33) | Pass | Pass |
| MDR clock on F4/F3 reaches the MMCM over dedicated clock routing | Pass | Pass |
| DRC, including the bitstream rules, and bitstream generation | 0 violations | 0 violations |
| Switching noise, all outputs | Pass, worst margin 48.8 % | Pass, worst margin 48.8 % |
| LVDS bit clock at 350 MHz (700 Mbit/s per lane): slack on the 2.857 ns minimum period | 1.265 ns | 0.702 ns |
| FPGA to FX3 at 100 MHz: worst set-up / hold slack | 2.25 / 3.07 ns | 2.25 / 2.97 ns |

The generator also confirmed the straps and the flash wiring, which Vivado cannot see: Master SPI mode, CFGBVS at 3.3 V to match bank 0, and each flash line on its configuration ball.

The simulation sent random data at 700 Mbit/s on all eight lanes and compared it at the FX3. It also tested each of the 32 bus lines in both directions, the GPIF control lines, INFO, I2C, UART, USB-C status, LED, button, and flash data and chip-select lines.

**Faults inserted on purpose**, to test the checks. All were detected: MDR clock moved to a pair that is not clock-capable, two flash lines swapped, a 2.5 V supply ball exchanged with a 3.3 V one, two LVDS lanes swapped, one lane inverted, two bus lines crossed.

### For the gateware

- **Inverted lanes:** SDAT0, SDAT3, SDAT4, SDAT5 and SDAT6 have their P line on the N ball. The gateware must invert them. This agrees with the comment in [Fpga.zen](modules/Fpga.zen).
- **FX3 flags:** FLAGA and FLAGB can take up to 8 ns of the 10 ns clock period to leave the FX3 (Rev. *Z, table 15). Their sampling point in the FPGA needs care.

### Not covered

- FX3 to FPGA timing, and the sampling point of the LVDS lanes. Both depend on the product gateware, and the second also on the source and the cable.
- Trace lengths and signal integrity. The timing allows 0.3 ns for trace mismatch on the GPIF bus.
- The bit order of the Digital I/Q data inside a lane.
- The FX3's behaviour: the testbench models only the bus wiring.
- JTAG lines, and the rest of the circuit around the FPGA.
