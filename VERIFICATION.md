# Design verification

Checks of the digiq_bridge design against [spec.md](spec.md) and the manufacturers' documents. State on 2026-12-20.

## Verdict

**The schematic and the PCB layout pass.** The regulator review and the power estimate agree: every rail is within its voltage limits, and no regulator carries more than about 10 % of its rated current.

- **The power figures are for a test design** that uses under 1 % of the FPGA logic. Repeat them with the product gateware.

| #   | Check                                                                               | Result                                                             |
| --- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| 1   | [FPGA and FX3 symbol pin numbers](#1-fpga-and-fx3-symbol-pin-numbers)               | Pass                                                               |
| 2   | [FPGA I/O check in Vivado](#2-fpga-io-check-in-vivado)                              | Pass                                                               |
| 3   | [FPGA configuration straps and pull-ups](#3-fpga-configuration-straps-and-pull-ups) | Pass                                                               |
| 4   | [FX3 boot, clock and GPIF pins](#4-fx3-boot-clock-and-gpif-pins)                    | Pass                                                               |
| 5   | [USB 3 and USB-C](#5-usb-3-and-usb-c)                                               | Pass. Connector footprint still to be compared with JAE's drawing. |
| 6   | [Regulator voltages and supply order](#6-regulator-voltages-and-supply-order)       | Pass                                                               |
| 7   | [Decoupling and crystal](#7-decoupling-and-crystal)                                 | Pass                                                               |
| 8   | [Supply currents and regulator load](#8-supply-currents-and-regulator-load)         | Pass for the test design                                           |

Checks 1 to 7 started from commit `5e64fe0`, check 8 from `4448e57`. The part changes below are in commit `e4dd317`, the PCB update came after it.

### Parts changed since the board was first routed

| Change                                                  | Parts                             | Reason                                                  |
| ------------------------------------------------------- | --------------------------------- | ------------------------------------------------------- |
| Step-down converters TPS62A02 to TPS62085, new package  | U5 to U8, R41, R43, R44, R45, R47 | Too much output capacitance for the old part            |
| 5 V switch SY6280 to TPS259531, new package             | U10, R50, new C80, C81 now 1 µF   | Old part: no documented soft start, 6 V input rating    |
| USB-C controller supply moved from VBUS to the 5 V rail | U11 pin 30, C99                   | Now protected by the new switch                         |
| Crystal and its load capacitors, same footprints        | Y2, C70, C71                      | Drive level of the old crystal could exceed its maximum |

**Reference numbers:** the new C80 moves the old C80 to C98 up by one, to C81 to C99. This page uses the new numbers.

## Power supplies: combined result

This table joins sections 6 and 8. "Load" is the worst case: a leaky FPGA at 85 °C with a full data bus, and all other parts at their maximum.

| Rail  | Regulator    | Voltage, worst case | Allowed            | Load                       | Rated        | Used |
| ----- | ------------ | ------------------- | ------------------ | -------------------------- | ------------ | ---- |
| 1.0 V | U5           | 0.986 V to 1.026 V  | 0.95 V to 1.05 V   | 310 mA                     | 3 A          | 10 % |
| 1.2 V | U6           | 1.180 V to 1.235 V  | 1.15 V to 1.25 V   | 260 mA                     | 3 A          | 9 %  |
| 1.8 V | U7           | 1.762 V to 1.860 V  | 1.71 V to 1.89 V   | 148 mA                     | 3 A          | 5 %  |
| 3.3 V | U8           | 3.224 V to 3.433 V  | 3.135 V to 3.465 V | 177 mA                     | 3 A          | 6 %  |
| 2.5 V | U9 (LDO)     | 2.475 V to 2.525 V  | 2.375 V to 2.625 V | 30 mA                      | 0.5 A        | 6 %  |
| 5 V   | U10 (switch) |                     |                    | 420 mA, or 470 mA at 4.4 V | 1.37 A limit | 34 % |

### What the comparison of the two sections showed

The table values were recalculated from the exported netlist, the Vivado reports and the data sheets.

| Point                                | Finding                                                                                                                                                                                                                                                  |
| ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Rail voltages                        | Agree. The power estimate uses the upper voltage limits from section 6.                                                                                                                                                                                  |
| Start-up of the 1.0 V rail           | Pass. The rail has 158 µF. Above 150 µF, TI asks for a reduced load during start-up. Load and capacitor charging together are about 0.5 A, against a switch current limit of at least 3.7 A.                                                             |
| FX3 current burst                    | Pass. The 800 mA for about 10 µs on the 1.2 V rail adds about 0.23 A at 5 V. The total of about 0.7 A is half the limit of U10.                                                                                                                          |
| FPGA power                           | Corrected. Vivado's totals for the worst case (0.65 W and 0.80 W) are lower than its own currents times voltages (0.73 W and 0.88 W). The reason is not known. The regulator loads and the 5 V current are based on the currents, so they do not change. |
| Overvoltage rating of the 5 V switch | Corrected. The 20 V rating applies to the input of U10, not to its enable pin, which is rated for 7 V. Accepted: VBUS is 5.5 V at most in normal operation.                                                                                              |
| Power budget                         | Worst case 2.1 W, or 0.42 A at 5 V. This uses up the budget of [spec.md](spec.md) (about 2 W, 0.45 A), although the regulators have room to spare.                                                                                                       |

## 1. FPGA and FX3 symbol pin numbers

**Pass.** All 256 FPGA pins and all 121 FX3 pins match the official files. No pin is missing, extra, duplicated or swapped.

| Item                                               | FPGA                              | FX3                                                                   |
| -------------------------------------------------- | --------------------------------- | --------------------------------------------------------------------- |
| Ball numbers in the library symbol                 | 256 of 256                        | 121 of 121                                                            |
| Pin names                                          | Identical to AMD's names          | Match the ball map and table 7 of the data sheet, Rev. *R and Rev. *Z |
| Ball table in [FpgaPins.zen](modules/FpgaPins.zen) | 170 of 170 user I/O               | n/a                                                                   |
| Symbol in the KiCad schematic                      | Same as the library               | Same as the library                                                   |
| Schematic and PCB nets against the Zener netlist   | No differences                    | No differences                                                        |
| Footprint pad positions, seen from the top         | Correct, A1 in the correct corner | Correct, A1 in the correct corner                                     |
| Supply, ground and dedicated balls                 | On the net the pin name calls for | Same, or unconnected                                                  |

The comparison was scripted. Two pins swapped on purpose in a copy of each symbol were both reported.

- **FX3 ball D11** is unconnected. Infineon's documents disagree on whether it is an output or not connected. The board is correct in both cases.
- **FX3 data sheet:** use Rev. *Z. It has the same balls as Rev. *R, but adds timing at 100 MHz and more errata.

**Not covered:** the pin numbers of the other parts.

## 2. FPGA I/O check in Vivado

**Pass**, for the XC7A35T-2FTG256C and the second-source XC7A35T-1FTG256C. Vivado reports no errors, critical warnings or rule violations, and the simulation has no errors.

[gen_board.py](RTL/gen_board.py) traces each signal in the exported schematic netlist from its far end to the FPGA ball. The pin constraints and the simulated wiring come from that trace, so they follow the schematic.

| Check                                                                             | -2             | -1             |
| --------------------------------------------------------------------------------- | -------------- | -------------- |
| FPGA I/O placed on the balls of the schematic                                     | 80 of 80       | 80 of 80       |
| I/O standard fits the bank supply: bank 35 at 2.5 V, banks 14, 15 and 34 at 3.3 V | Pass           | Pass           |
| MDR clock (F4, F3) reaches the MMCM over dedicated clock routing                  | Pass           | Pass           |
| Design rules and bitstream generation                                             | 0 violations   | 0 violations   |
| Switching noise, worst margin                                                     | 48.8 %         | 48.8 %         |
| LVDS bit clock at 350 MHz: slack on the 2.857 ns minimum period                   | 1.265 ns       | 0.702 ns       |
| FPGA to FX3 at 100 MHz: worst set-up / hold slack                                 | 2.25 / 3.07 ns | 2.25 / 2.97 ns |

- **Simulation:** random data at 700 Mbit/s on all eight lanes, compared at the FX3. Each of the 32 bus lines in both directions, and all control and slow lines.
- **Faults inserted on purpose:** all six were detected, such as swapped lanes, crossed bus lines and a clock on a pair that is not clock-capable.

| File in [RTL/](RTL/)                                           | Contents                                                                                                 |
| -------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| [io_check.sv](RTL/io_check.sv)                                 | Test design that uses every connected FPGA I/O. Not the product gateware.                                |
| [tb_io_check.sv](RTL/tb_io_check.sv)                           | Testbench: drives the MDR pins and models the FX3 side                                                   |
| [io_check.tcl](RTL/io_check.tcl), [timing.xdc](RTL/timing.xdc) | Vivado build, checks and timing constraints                                                              |
| [generated/](RTL/generated/)                                   | Pin constraints, bank supplies and board wiring from the schematic                                       |
| [run.sh](RTL/run.sh)                                           | Runs everything. Vivado 2026.1 runs on the SSH host `vivado`, reports return to `RTL/out/` (not in git). |

To repeat the check after a pin swap, run `RTL/run.sh`.

**For the gateware:**

- **Inverted lanes:** SDAT0, SDAT3, SDAT4, SDAT5 and SDAT6 have P and N swapped at the FPGA. The gateware must invert them.
- **FX3 flags:** FLAGA and FLAGB can take up to 8 ns of the 10 ns clock period to leave the FX3. Their sampling point needs care.

**Not covered:**

- FX3 to FPGA timing, and the sampling point of the LVDS lanes
- Signal integrity. The timing allows 0.3 ns of mismatch on the GPIF bus. The routed lines stay within 0.11 ns ([changes after the review](#changes-after-the-layout-review)).
- The bit order inside a lane, the behaviour of the FX3, and JTAG

## 3. FPGA configuration straps and pull-ups

**Pass.** Every strap and pull-up follows AMD's rules (UG470, table 2-4 and figure 2-14).

| Pin (ball)                | On the board                         | Rule                                                                        | Result             |
| ------------------------- | ------------------------------------ | --------------------------------------------------------------------------- | ------------------ |
| CFGBVS (E7)               | 3.3 V                                | High when bank 0 is at 2.5 V or 3.3 V. Banks 14 and 15 should match bank 0. | Pass               |
| M2, M1, M0 (M11, M10, M9) | GND, GND, 3.3 V = 001                | 001 is Master SPI                                                           | Pass               |
| PUDC_B (L15)              | 1 kΩ to GND (R21)                    | ≤ 1 kΩ to VCCO_14 or GND                                                    | Pass, at the limit |
| INIT_B (K10)              | 4.7 kΩ to 3.3 V (R12)                | ≤ 4.7 kΩ to VCCO_0                                                          | Pass, at the limit |
| PROGRAM_B (L9)            | 4.7 kΩ to 3.3 V (R20), button to GND | ≤ 4.7 kΩ to VCCO_0                                                          | Pass, at the limit |
| DONE (H10)                | 330 Ω to 3.3 V (R8)                  | Optional, 330 Ω in figure 2-14                                              | Pass               |
| FCS_B (L12)               | 4.7 kΩ to 3.3 V (R9)                 | ≤ 4.7 kΩ to VCCO_14                                                         | Pass, at the limit |
| D02, D03 (K15, K16)       | 4.7 kΩ to 3.3 V (R10, R11)           | 4.7 kΩ to VCCO_14                                                           | Pass               |
| VCCBATT (F8)              | 1.8 V                                | VCCAUX or GND when no AES key is stored                                     | Pass               |

- **PUDC_B low** turns on weak pull-ups until the FPGA is configured. They keep the FX3 bus controls inactive. The four user LEDs may glow faintly.
- **DONE** also drives an LED through 1 kΩ. By calculation it still reaches about 2.9 V, and 2.0 V is enough.

**Not covered:**

- Signal integrity of the flash clock. Start bring-up with a low configuration clock rate.
- Start-up time of the flash

## 4. FX3 boot, clock and GPIF pins

**Pass.** The FX3 starts in USB boot mode with the 19.2 MHz crystal, and all 42 GPIF signals are on the pins for the 32-bit synchronous slave FIFO.

| Item (balls)                                  | On the board                                       | Rule                                    | Result         |
| --------------------------------------------- | -------------------------------------------------- | --------------------------------------- | -------------- |
| PMODE[2:0] (L4, H4, G4)                       | Floating, high, high = F11                         | F11 is USB boot (data sheet table 2)    | Pass           |
| PMODE options                                 | R29, R31, R33 and R34 not fitted                   | Options recommended (AN70707)           | Pass           |
| FSLC[2:0] (E6, B4, B2)                        | GND, GND, GND = 000                                | 000 is the 19.2 MHz crystal (table 3)   | Pass           |
| CLKIN, CLKIN_32 (D7, D6)                      | Unconnected                                        | Allowed when not used                   | Pass           |
| 32 data, PCLK, 7 control and address, 2 flags | Through 22 Ω to FPGA bank 15                       | AN65974 table 2, AN70707                | Pass, 42 of 42 |
| RESET# (C5)                                   | Low for about 10 ms after 3.3 V rises (calculated) | At least 1 ms with a crystal (table 23) | Pass           |

The GPIF comparison was scripted, and it reported an address line swap made on purpose. A1 is GPIO[28] and A0 is GPIO[29], which is easy to get wrong.

**For the firmware and gateware:**

- **Flags:** only FLAGA and FLAGB are wired.
- **I2C:** the FX3 must be the only master (data sheet erratum 6), so the FPGA must be a slave.
- **JTAG:** GPIO[50] to GPIO[52] share TCK, TMS and TDI with the JTAG header. The firmware must keep them as inputs while a cable is in use.

**Not covered:** the state of the FX3's I/O while its boot loader runs.

## 5. USB 3 and USB-C

**Pass.** TX and RX are not swapped, the AC coupling capacitors are on the TX pair only, and the HD3SS3220 (U11) is set up as a device.

| Item                                                 | On the board                                                   | Rule                                                   | Result            |
| ---------------------------------------------------- | -------------------------------------------------------------- | ------------------------------------------------------ | ----------------- |
| TX path                                              | FX3 SSTX, 100 nF, mux, connector TX1 (A2, A3) and TX2 (B2, B3) | TI figure 12                                           | Pass              |
| RX path                                              | Connector RX1 (B11, B10) and RX2 (A11, A10), mux, FX3 SSRX     | TI figure 12                                           | Pass              |
| Polarity                                             | P to P and N to N on every pair                                | Either works (AN70707)                                 | Pass              |
| AC coupling                                          | 100 nF on TX only (C96, C97)                                   | 75 nF to 200 nF, TX only                               | Pass              |
| PORT                                                 | 4.7 kΩ to GND (R59)                                            | Low is device mode (UFP)                               | Pass              |
| ADDR                                                 | Open                                                           | Open is GPIO mode, needed for OUT1 to OUT3             | Pass              |
| ENn_CC, ENn_MUX                                      | GND                                                            | Low is enabled                                         | Pass              |
| DIR                                                  | 200 kΩ to 3.3 V (R55)                                          | Pull-up required                                       | Pass              |
| CC1, CC2                                             | Connector A5, B5                                               | CC1 with TX1/RX1, CC2 with TX2/RX2                     | Pass              |
| Start without power                                  | 5.1 kΩ pull-downs on CC while unpowered                        | A USB-C host needs them before it turns on VBUS        | Pass              |
| VBUS_DET                                             | 910 kΩ, 1 %, to VBUS (R60)                                     | 880 kΩ to 910 kΩ recommended, 855 kΩ to 920 kΩ allowed | Pass, at the edge |
| P to N length difference of each SuperSpeed net pair | 0.016 mm at most                                               | 0.12 mm (AN70707)                                      | Pass              |

- **Capacitor position:** the capacitors are between the FX3 and the mux, as AN70707 asks. TI's example has them between the mux and the connector. TI allows both.
- **VBUS_DET:** 900 kΩ, 1 %, would be a better value in a later BOM.

**Open:** the footprint of connector J3. All 24 signal pads agree with LCSC's footprint, but that may come from the same source as ours. JAE's drawing SJ115946 could not be obtained.

**Not covered:** impedance and signal integrity of the SuperSpeed pairs.

## 6. Regulator voltages and supply order

**Pass**, after the four converters and the 5 V switch were replaced. Their layout follows TI's examples ([layout update](#layout-update)).

### Output voltages

The worst case covers the reference voltage range at no load, 1 % resistors and the leakage of the feedback pin.

| Rail       | Feedback (top / bottom) | Nominal | Worst case         | Allowed                            | Result                        |
| ---------- | ----------------------- | ------- | ------------------ | ---------------------------------- | ----------------------------- |
| 1.0 V (U5) | 7.5 kΩ / 30 kΩ          | 1.000 V | 0.986 V to 1.026 V | 0.95 V to 1.05 V (VCCINT, VCCBRAM) | Pass                          |
| 1.2 V (U6) | 10 kΩ / 20 kΩ           | 1.200 V | 1.180 V to 1.235 V | 1.15 V to 1.25 V (FX3 VDD)         | Pass                          |
| 1.8 V (U7) | 15 kΩ / 12 kΩ           | 1.800 V | 1.762 V to 1.860 V | 1.71 V to 1.89 V (VCCAUX)          | Pass                          |
| 3.3 V (U8) | 47 kΩ / 15 kΩ           | 3.307 V | 3.224 V to 3.433 V | 3.135 V to 3.465 V (VCCO)          | Pass, 32 mV margin at the top |
| 2.5 V (U9) | Fixed                   | 2.500 V | 2.475 V to 2.525 V | 2.375 V to 2.625 V (VCCO, bank 35) | Pass                          |

### Output capacitance

TI lists the TPS62085 for 10 µF to 150 µF nominal with a 1 µH inductor, and up to 20 % more effective capacitance (180 µF).

| Rail       | Capacitance, nominal                  | Result                                                                                  |
| ---------- | ------------------------------------- | --------------------------------------------------------------------------------------- |
| 1.0 V (U5) | 158 µF                                | Pass. It would exceed 180 µF, by 10 µF, only if all capacitors were 20 % above nominal. |
| 1.2 V (U6) | 44 µF, and 47 µF behind ferrite beads | Pass                                                                                    |
| 1.8 V (U7) | 58 µF                                 | Pass                                                                                    |
| 3.3 V (U8) | 83 µF                                 | Pass                                                                                    |
| 2.5 V (U9) | 58 µF                                 | Pass: 200 µF recommended maximum                                                        |

The first converters, TPS62A02, are proven stable only up to 53 µF effective. AMD requires the large capacitance on the 1.0 V rail ([section 7](#7-decoupling-and-crystal)), so the converter was changed and not the capacitors.

### Supply order

Each rail enables the next: 5 V, 1.0 V, then 1.8 V and 1.2 V together, 3.3 V, 2.5 V. By calculation, all rails are up about 36 ms after VBUS.

| Check                                                                   | Rule                                            | Result                                   |
| ----------------------------------------------------------------------- | ----------------------------------------------- | ---------------------------------------- |
| Power-up order                                                          | VCCINT and VCCBRAM, VCCAUX, VCCO (DS181)        | Pass                                     |
| Ramp time: about 0.8 ms for the converters, 0.55 ms or more for the LDO | 0.2 ms to 50 ms (DS181)                         | Pass                                     |
| 1.2 V ramp: about 1.5 V/ms                                              | 0.2 V/ms to 50 V/ms (FX3)                       | Pass                                     |
| VCCO above VCCAUX by more than 2.625 V                                  | At most 300 ms per power cycle (DS181)          | Pass: does not occur in normal operation |
| Power-off order                                                         | Reverse order recommended, not required (DS181) | Not met: the rails fall together         |

### 5 V switch

U10 is a TI TPS259531DSGR. The 5 V rail takes about 420 µC to charge, and the USB-IF test allows an inrush of 50 µC. The switch therefore charges the rail slowly.

| Check                              | Value                                                                                          | Result                                                                                         |
| ---------------------------------- | ---------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| Capacitance directly on VBUS       | 4.8 µF, 24 µC                                                                                  | Pass: below 10 µF and 50 µC                                                                    |
| Ramp of the 5 V rail               | 12 ms, about 35 mA (C80 = 100 nF)                                                              | Pass                                                                                           |
| Current limit                      | 1.37 A, about ± 7 % (R50 = 1.5 kΩ). Specification: about 1.5 A.                                | Pass                                                                                           |
| Input voltage rating               | 20 V. D7 clamps at up to 9.2 V.                                                                | Pass for the input pins                                                                        |
| Enable pin rating                  | 6 V in operation, 7 V at most. Connected to VBUS through R49.                                  | Pass: VBUS is 5.5 V at most. Not protected if a faulty source holds VBUS above 7 V (accepted). |
| Output while the input is too high | Clamping starts at 5.9 V or less, then 5.7 V or less                                           | Pass: below the 7 V maximum of U5 to U8 and 6 V maximum of U11                                 |
| Enable delay                       | About 3 ms after VBUS (R49, C82)                                                               | Pass                                                                                           |
| Start of the 1.0 V converter       | C81 = 1 µF holds it off until the 5 V rail is almost fully up, also with worst-case tolerances | Pass                                                                                           |

**USB-C controller U11:** its supply pin is rated for 6 V at most, so it is now behind the switch. If VBUS falls to 4.5 V, the pin gets 4.48 V, slightly below the 4.5 V that TI recommends. This was accepted for the protection.

### Checks of the new parts

- **Symbols:** the pins of both new parts match TI's pin tables.
- **Footprints:** both match TI's drawings (4220429/A and 4218900/E).
- **Netlist:** only the connections listed under [parts changed](#parts-changed-since-the-board-was-first-routed) differ.
- **Build and schematic:** the build passes with 221 parts. The schematic is up to date with the Zener source and has 0 electrical rule violations.

**Not covered:** load steps, ripple and temperature of the regulators.

## 7. Decoupling and crystal

**Pass.** The decoupling meets UG483 for the FPGA and AN70707 for the FX3. The crystal passes after it was replaced.

### FPGA

| Supply                                     | Required (UG483 table 2-2)                                  | Result                                                                    |
| ------------------------------------------ | ----------------------------------------------------------- | ------------------------------------------------------------------------- |
| VCCINT and VCCBRAM (1.0 V)                 | 100 µF, 47 µF, 2 × 4.7 µF, 4 × 0.47 µF                      | Pass                                                                      |
| VCCAUX (1.8 V)                             | 47 µF, 2 × 4.7 µF, 3 × 0.47 µF                              | Pass                                                                      |
| VCCO of banks 0, 14, 15 and 34 (3.3 V)     | 47 µF, 6 × 4.7 µF, 12 × 0.47 µF                             | Pass                                                                      |
| VCCO of bank 35 (2.5 V)                    | 47 µF, 2 × 4.7 µF, 4 × 0.47 µF                              | Pass                                                                      |
| ESR of the 100 µF capacitor (C16)          | 1 mΩ to 40 mΩ                                               | Pass: 35 mΩ                                                               |
| Distance from the nearest ball of the rail | 2 inches for the ceramics, not critical for bulk capacitors | Pass: 12 mm at most for 4.7 µF and 0.47 µF, 32 mm for the bulk capacitors |

### FX3 and other chips

| Item                                     | Required                          | Result                                                                                                            |
| ---------------------------------------- | --------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| VDD                                      | 22 µF, 3 × 100 nF, 4 × 10 nF      | Pass                                                                                                              |
| AVDD                                     | 2.2 µF, 100 nF                    | Pass                                                                                                              |
| U3TXVDDQ, U3RXVDDQ                       | 22 µF, 100 nF each                | Pass                                                                                                              |
| VIO1 to VIO5, CVDDQ                      | 100 nF, 10 nF each                | Pass                                                                                                              |
| VBUS                                     | 100 nF                            | Pass                                                                                                              |
| Flash, oscillator, HD3SS3220, regulators | Capacitor close to the supply pin | Pass: about 3 mm or less. U5 to U8: 1.3 mm (100 nF) and 2.2 mm (10 µF). U10: 1.2 mm (100 nF) and 3.0 mm (4.7 µF). |

C42 and C51 are 6.5 mm and 7 mm from their FX3 balls, the others 3 mm to 5 mm. All distances are from pad centre to ball or pin centre, measured again on the updated board.

### Crystal

Y2 is a Lucki L327S192F11L with 12 pF load capacitors (C70, C71).

| Check                            | Value                                                         | Result |
| -------------------------------- | ------------------------------------------------------------- | ------ |
| Pins                             | Crystal on 1 and 3, GND on 2 and 4                            | Pass   |
| Load                             | 7.5 pF to 9 pF with estimated stray capacitance. Rated: 9 pF. | Pass   |
| Frequency error                  | About ±77 ppm at worst (estimate). Limit ±100 ppm.            | Pass   |
| Drive level (AN70707 equation 1) | 65 µW to 123 µW. Maximum 300 µW.                              | Pass   |

The first crystal reached 183 µW to 285 µW by the same formula, with a maximum of 200 µW. Do not mix the two crystals and their capacitors: the frequency would be too far off.

## 8. Supply currents and regulator load

**Pass for the test design.** The [combined table](#power-supplies-combined-result) compares the loads with the regulator ratings.

### Method

1. Vivado places and routes the test design of [section 2](#2-fpga-io-check-in-vivado). It uses all 80 connected I/Os at their real clock rates.
2. The routed design is simulated with its delays. Random data runs on all eight lanes, and each control line is exercised.
3. Vivado records how often each signal switches and turns this into a current for each supply.

The testbench passed for both speed grades, with 155 data bursts compared and no errors. Simulated activity covers 82 % of the signals, and Vivado estimates the rest. The 9 (-2) and 10 (-1) timing messages are expected: they come from a flip-flop that samples a signal from an unrelated clock.

To repeat, run `RTL/run.sh power`. The steps are in [power.tcl](RTL/power.tcl) and [power_sim.tcl](RTL/power_sim.tcl).

### FPGA supply currents

Both speed grades give the same values.

| Supply                            | Typical | Worst case, simulated activity | Worst case, full bus      |
| --------------------------------- | ------- | ------------------------------ | ------------------------- |
| VCCINT (1.0 V)                    | 31 mA   | 300 mA                         | 300 mA                    |
| VCCBRAM (1.0 V)                   | 0 mA    | 10 mA (58 mA at power-up)      | 10 mA (58 mA at power-up) |
| VCCAUX (1.8 V)                    | 73 mA   | 117 mA                         | 118 mA                    |
| VCCADC (1.8 V)                    | 20 mA   | 30 mA                          | 30 mA                     |
| VCCO, banks 0, 14, 15, 34 (3.3 V) | 25 mA   | 31 mA                          | 74 mA                     |
| VCCO, bank 35 (2.5 V)             | 12 mA   | 12 mA (30 mA at power-up)      | 12 mA (30 mA at power-up) |
| Power, sum of current × voltage   | 0.31 W  | 0.73 W                         | 0.88 W                    |
| Power, total given by Vivado      | 0.31 W  | 0.65 W                         | 0.80 W                    |

- **Typical:** typical device, nominal voltages, 25 °C ambient, no heat sink.
- **Worst case:** leakiest device at its 85 °C limit, rails at the top of their tolerance. Leakage is 280 mA of the 300 mA on VCCINT.
- **Full bus:** random data on all 32 bus lines in every cycle. The product needs 61 % of the cycles.
- **Ambient temperature:** up to about 68 °C with the full bus, using 0.88 W. Vivado gives 69.8 °C with its lower total.

### Load of each regulator

| Regulator  | FPGA, typical | FPGA, worst case         | Other loads, maximum | Total, worst case |
| ---------- | ------------- | ------------------------ | -------------------- | ----------------- |
| 1.0 V (U5) | 31 mA         | 310 mA                   | none                 | 310 mA            |
| 1.2 V (U6) | none          | none                     | 260 mA               | 260 mA            |
| 1.8 V (U7) | 93 mA         | 148 mA                   | none                 | 148 mA            |
| 3.3 V (U8) | 25 mA         | 74 mA                    | 103 mA               | 177 mA            |
| 2.5 V (U9) | 12 mA         | 12 mA, 30 mA at power-up | none                 | 30 mA             |

Other loads, from the data sheets unless marked:

- **1.2 V:** FX3 core 200 mA and USB 60 mA. The data sheet is not clear on whether the 60 mA flows from 1.2 V or from the FX3's VBUS pin, so it is counted on both.
- **3.3 V:** oscillator 35 mA, flash 25 mA, LDO 12 mA, LEDs 12 mA (calculated), pull-ups 10 mA (calculated), FX3 I/O 5 mA (estimate), EEPROM 3 mA, HD3SS3220 1 mA.
- **5 V:** FX3 VBUS pin 60 mA.

### Input current

| Case                                       | Power | Current at 5 V                              |
| ------------------------------------------ | ----- | ------------------------------------------- |
| FPGA typical, other loads at their maximum | 1.4 W | 0.28 A                                      |
| Everything at its worst case               | 2.1 W | 0.42 A (0.47 A if the 5 V rail is at 4.4 V) |

The converter efficiencies used are 80 % to 90 %, slightly below TI's typical curves.

**Room for the product gateware:** each 100 mA more on the 1.0 V rail adds about 26 mA at 5 V. In the worst case, about 120 mA more reaches the 0.45 A of the specification. A USB 3 port supplies 900 mA once the board is configured.

**Not covered:**

- The current before the host has configured the board, when USB allows less, and while the FPGA loads its configuration
- The real load capacitance of the bus lines: 10 pF and 15 pF are estimates

## Open items outside the layout

**Before ordering**

- [ ] Compare the footprint of J3 with JAE drawing SJ115946.
- [ ] Answer the open questions in [spec.md](spec.md), above all whether the MDR cable is wired pin to pin.
- [ ] Settle the LCSC number of the TPD4E05U06DQAR: C920310 in the specification, C138714 in the [BOM](eda/digiq_bridge_jlc_bom.csv).
- [ ] Export the production files again. **The files in `eda/production/` (2026-12-20, 11:04) are out of date:** they are older than the [last layout changes](#changes-after-the-layout-review), so C45, SW1 and SW2 are at their old positions, and the BOM lists five parts that are not fitted (U3, R29, R31, R33, R34).
- [ ] Check the new files: they list TPS62085RLTR, TPS259531DSGR, L327S192F11L and 12 pF, and the five parts are in neither the BOM nor `positions.csv`. Upload [digiq_bridge_jlc_bom.csv](eda/digiq_bridge_jlc_bom.csv) as the BOM, because `bom.csv` has no LCSC numbers.
- [ ] Check the stock again. On 2026-12-20 JLCPCB had about 600 TPS259531DSGR, 2500 TPS62085RLTR and 2800 L327S192F11L.

**On the first board**

- [ ] Measure the inrush at plug-in: current and charge on VBUS.
- [ ] Check the order and the ramps of the supplies.
- [ ] Measure the converter rails with a load step, the 1.0 V rail first. Check the 3.3 V rail at light load: it must stay below 3.465 V.
- [ ] Measure the current of each rail, and the input current before the host has configured the board.

**With the product gateware**

- [ ] Repeat the power estimate, above all for the 1.0 V rail.

**Clean-up**

- [ ] Delete `components/TPS62A02DRLR`, `components/SY6280AAC` and `components/XL2EL89COI-111YLC-19.2M`. The layout no longer uses them, but [Sources](#sources) links to their data sheets.

## Sources

Connections and values were read from netlists exported from the KiCad schematic with KiCad 10.0.9. The last column gives the first 16 digits of the SHA-256.

| Document                                                                                                                                                                                                                                                | Used in       | SHA-256                                                    |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------- | ---------------------------------------------------------- |
| [AMD pinout file xc7a35tftg256pkg.txt](https://download.amd.com/adaptive-socs-and-fpgas/developer/adaptive-socs-and-fpgas/package-pinout-files/a7packages/xc7a35tftg256pkg.txt), 2013-10-04 ([copy](components/reference/AMD_xc7a35tftg256_pinout.txt)) | 1             | `de57fb088ba58b99`                                         |
| [FX3 data sheet 001-52136 Rev. *R](components/CYUSB3014-BZXI/CYUSB3014-BZXI.pdf), 2015-03-27                                                                                                                                                            | 1             | `87a3bd0918148fc2`                                         |
| [FX3 data sheet 001-52136 Rev. *Z](components/CYUSB3014-BZXI/infineon-cyusb301x-cyusb201x-ez-usb-fx3-superspeed-usb-controller-datasheet-en.pdf), 2022-09-29                                                                                            | 1, 2, 4, 6, 8 | `50e75613444d8f42`                                         |
| [UG470](https://docs.amd.com/api/khub/documents/FOs3lXmlcWxBhTIFxVKyGA/content) v1.17, FPGA configuration (not in this repo)                                                                                                                            | 3             | `52aa1f1943cdf631`                                         |
| [AN65974](https://www.infineon.com/assets/row/public/documents/24/42/infineon-an65974-designing-with-the-ez-usb-fx3-slave-fifo-interface-applicationnotes-en.pdf) Rev. *P, FX3 slave FIFO (not in this repo)                                            | 4             | `43a9989575a8ac4e`                                         |
| [AN70707 Rev. *D](components/reference/Infineon_AN70707_FX3_hardware_design_guidelines.pdf), FX3 hardware guidelines. A later revision could not be obtained.                                                                                           | 4, 5, 7, 8    | `4018e27e653f3201`                                         |
| [HD3SS3220 data sheet SLLSES1C](components/HD3SS3220RNHR/HD3SS3220RNHR.pdf)                                                                                                                                                                             | 5, 6, 8       | `c020afbfb370b3cf`                                         |
| LCSC footprint of C2977282, read from EasyEDA on 2026-12-20 (not in this repo)                                                                                                                                                                          | 5             |                                                            |
| [TPS62085 data sheet SLVSB70C](components/TPS62085RLTR/TPS62085RLTR.pdf)                                                                                                                                                                                | 6, 8          | `31311da69fdc4221`                                         |
| [TPS2595 data sheet SLVSE57C](components/TPS259531DSGR/TPS259531DSGR.pdf)                                                                                                                                                                               | 6             | `c06b53864aaa8bca`                                         |
| [TLV755P data sheet](components/TLV75525PDRVR/TLV75525PDRVR.pdf)                                                                                                                                                                                        | 6             | `56edc23c4774bdf4`                                         |
| [SMBJ5.0A data sheet](components/SMBJ5.0A-13-F/SMBJ5.0A-13-F.pdf)                                                                                                                                                                                       | 6             |                                                            |
| [DS181](https://docs.amd.com/api/khub/documents/iAkxxTOk96ANLJqYf2hgrQ/content) v1.27.1, Artix-7 data sheet (not in this repo)                                                                                                                          | 6             | `3f0cb482d645e217`                                         |
| [USB-IF test procedure](https://www.usb.org/sites/default/files/USB-IFTestProc1_3.pdf) revision 1.3, section B.4 (not in this repo)                                                                                                                     | 6             | `174fd4586c0a2950`                                         |
| [UG483 v1.13](components/reference/AMD_UG483_7series_PCB_design_guide.pdf), PCB design guide                                                                                                                                                            | 7             | `b724d168d18f615d`                                         |
| [L327S192F11L data sheet](components/L327S192F11L/L327S192F11L.pdf) and [LCSC listing](https://www.lcsc.com/product-detail/C7423066.html)                                                                                                               | 7             | `fad4989f6821369a`                                         |
| Replaced parts: [TPS62A02](components/TPS62A02DRLR/TPS62A02DRLR.pdf), [SY6280](components/SY6280AAC/SY6280AAC.pdf), [YSX321SL crystal](components/XL2EL89COI-111YLC-19.2M/XL2EL89COI-111YLC-19.2M.pdf)                                                  | 6, 7          | `e54167deb0d020a8`, `64b2019999864afd`, `7bc18549e407d8e3` |

## Layout update

[digiq_bridge.kicad_pcb](eda/digiq_bridge.kicad_pcb) was brought in line with the schematic on 2026-12-20. All parts are still on the top side.

### What changed

| Part of the board                                | Change                                                                                                                                                                                                 |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Converters U5 to U8                              | Turned by 180°, so that the power pins face the inductor. All four have the same layout.                                                                                                               |
| Output capacitors C86, C87, C88, C91             | Moved next to the GND pin of their converter. Both capacitors and the GND pin share one copper area with its own vias.                                                                                 |
| VOS (pin 4)                                      | Separate trace on the back to the output capacitor. Small cut-outs keep its vias off the plane of the same rail, so it senses only at the capacitor. The upper feedback resistor is on this trace too. |
| Feedback, enable and power-good parts            | Moved by a few millimetres to the side away from the SW node                                                                                                                                           |
| 5 V switch U10                                   | Turned by 180°. R50, C80, C82, C94, C95 and R49 are next to their pins.                                                                                                                                |
| TVS diode D7, test point TP12                    | Moved next to U10. VBUS passes D7 before it reaches the switch.                                                                                                                                        |
| U11 pin 30 and C99                               | Connected to V5 by a 0.25 mm trace on the back. R60 stays on VBUS.                                                                                                                                     |
| `POWER.PG_AUX`, `POWER.PG_V1P0`, `POWER.PG_V3P3` | Rerouted around the moved capacitors. `POWER.PG_V3P3` now runs 0.5 mm from the top board edge.                                                                                                         |

### Checks

| Check                                                          | Result                                                    |
| -------------------------------------------------------------- | --------------------------------------------------------- |
| Design rules, zones filled                                     | 0 violations, 0 unconnected items                         |
| Pad nets of the PCB against the schematic netlist              | No differences: 202 nets with two or more pins, 221 parts |
| LVDS, USB and GPIF routing against the board before the update | Unchanged: 118 nets, 2318 tracks and vias                 |
| `pcb apply layout` on the finished board                       | Nothing left to change, still 0 violations                |
| VOS vias against the planes of their own rail                  | No contact, 0.2 mm gap or more                            |

Distances between the pad edges:

| Connection                                                               | U5, U7, U8 | U6     |
| ------------------------------------------------------------------------ | ---------- | ------ |
| Input capacitor to VIN and to GND                                        | 0.6 mm     | 0.6 mm |
| Output capacitor to GND                                                  | 1.7 mm     | 2.1 mm |
| Inductor to SW, with the input capacitor between them as in TI's example | 2.7 mm     | 2.7 mm |

| Connection of U10 | Distance |
| ----------------- | -------- |
| C95 to IN         | 0.5 mm   |
| C94 to IN         | 1.7 mm   |
| D7 to IN          | 2.8 mm   |
| R50 to ILM        | 0.5 mm   |
| C80 to dVdt       | 0.6 mm   |

### Changes after the layout review

The layout was [reviewed](docs/layout-review/REVIEW.md) on the same day, and the findings were fixed on the 95 x 60 mm board. The state of each item is in the [handover](docs/layout-review/HANDOVER.md#status).

| Finding                       | Change                                                                                                                                   | Before                                                  | After                                              |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- | -------------------------------------------------- |
| F-01 VBUS at J3               | Two more vias, 0.25 mm tracks, larger VBUS area on In3. Calculated at 1.4 A.                                                             | 1.03 A in one via, 5.6 A/mm on F.Cu                     | 0.51 A, 2.8 A/mm                                   |
| F-02 GND vias                 | 20 more next to layer changes                                                                                                            | 159 of 293 signal vias further than 1 mm from a GND via | 134 of 293                                         |
| F-05 Corners in TX2 and USB_D | 45° pieces instead of two 58° corners                                                                                                    | Length difference 0.000 mm and 0.001 mm                 | 0.012 mm and 0.112 mm. Limits: 0.12 mm and 1.25 mm |
| F-06 Screws of J1             | No GND pour on the back around the two screws                                                                                            | GND 2.5 mm from the hole centre                         | 3.5 mm                                             |
| F-07 C45                      | Moved to pin 8 of U3                                                                                                                     | 6.7 mm between pad centres                              | 1.3 mm                                             |
| F-08 Silkscreen               | Function names at the test points, LEDs, buttons and connectors. Board name and revision. SW1 and SW2 moved down by 0.5 mm to make room. | References only                                         | Names                                              |
| F-09 Doubled tracks           | Two V5 tracks and one GND track inside longer ones removed                                                                               | 3                                                       | 0                                                  |

- **Design rules:** 0 violations and 0 unconnected items, zones filled. KiCad reports the same parity messages as before.
- **Netlist:** 1016 pins compared, no differences.
- **Lengths:** LVDS, USB and GPIF are unchanged except for the two corners of F-05. The GPIF lines are 23.1 mm to 43.2 mm long, and the largest difference to PCLK is 17.6 mm, about 0.11 ns.
- **`pcb apply layout`**, tested on a copy: leaves the board file unchanged.
- **GND via at RX1:** 1.50 mm from RX1_P and 1.87 mm from RX1_N. No legal place is more than 0.04 mm closer. The place proposed in the review was only 0.05 mm from a shell slot of J3, which KiCad's rules do not check.

**Still open:** the footprint of J3 and the new production files, both under [before ordering](#open-items-outside-the-layout). The revision text "rev A 2026-12" is a proposal.

**Size:** a version with 95 x 55 mm was tried and dropped. The board stays at 95 x 60 mm.

### Optional improvements

- **C42 and C51 were not moved.** The free places nearer to the FX3 need new routing next to the SuperSpeed vias and the crystal, for 1 mm to 2 mm less distance.
- **The plane cut-outs under C96 and C97** were already there, on In1 and In2.

### For later layout changes

- **Do not move or reroute** the LVDS pairs, the USB pairs or the GPIF bus. Checks 1 to 5 were made on this routing, apart from the two corners of F-05.
- **Change connections only in the `.zen` files**, never in KiCad.
- **Copper for the supplies:** size VBUS and V5 for 1.5 A, because U10 limits only at about 1.4 A. The 1.2 V rail carries about 1.1 A for 10 µs when the FX3 starts USB 3.
