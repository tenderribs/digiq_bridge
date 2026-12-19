# digiq_bridge Design Specification

## Purpose

A bridge board that receives I/Q samples from an FPGA's R&S Digital I/Q output (26-pin MDR, LVDS, Channel Link style 7:1 serialization) and streams them gap-free over USB 3 to any laptop with a USB 3 USB-C port; the same cable powers the board. It sits between an existing FPGA + RF transceiver assembly and the laptop. The host side uses libusb (user space, cross-platform). Target: 61.44 MS/s continuous, 16-bit I + 16-bit Q (about 246 MB/s). Receive only in v1.

The board is ordered from JLCPCB (PCB + assembly). Every part must be orderable there: LCSC stock for all assembled parts, except the MDR connector, which comes through JLCPCB Global Sourcing. The schematic is captured in Zener; the owner does the KiCad layout by hand.

## Requirements

### Interfaces
- **Digital I/Q input:** 3M 10226-1210PE 26-pin MDR receptacle (SMT, right angle, M2.5 screw locks). Same connector family as Camera Link.
  - Electrical: LVDS, up to 100 MHz forwarded clock, 7:1 serialization, so up to 700 Mbit/s per data pair: 8 data pairs (SDAT0 to SDAT7) plus 1 clock pair (CLK1).
  - Pin assignment, from the owner's source assembly (the cable is assumed straight through, pin n to pin n; mirror nothing):

| MDR pin | Signal | Connect to |
| --- | --- | --- |
| 1, 14 | CLK2_P / CLK2_M (reserved, grounded at the source) | GND |
| 2, 19, 26 | GND | GND |
| 3 / 15 | SDAT0_P / SDAT0_M | FPGA LVDS pair |
| 4 / 16 | SDAT1_P / SDAT1_M | FPGA LVDS pair |
| 5 / 17 | SDAT2_P / SDAT2_M | FPGA LVDS pair |
| 6 / 18 | CLK1_P / CLK1_M (forwarded clock) | FPGA clock-capable (MRCC or SRCC) LVDS pair |
| 9 / 21 | SDAT3_P / SDAT3_M | FPGA LVDS pair |
| 10 / 22 | SDAT4_P / SDAT4_M | FPGA LVDS pair |
| 11 / 23 | SDAT5_P / SDAT5_M | FPGA LVDS pair |
| 12 / 24 | SDAT6_P / SDAT6_M | FPGA LVDS pair |
| 13 / 25 | SDAT7_P / SDAT7_M | FPGA LVDS pair |
| 7 | INFO_CLK, 3.3 V single-ended | FPGA 3.3 V bank |
| 20 | INFO_DAT, 3.3 V single-ended | FPGA 3.3 V bank |
| 8 | 5VD, not connected at the source | Not connected |

  - LVDS: all 9 pairs (8 data + CLK1) as 100 Ω differential pairs into one FPGA bank at 2.5 V VCCO (IOSTANDARD LVDS_25, DIFF_TERM internal 100 Ω), CLK1 on a clock-capable pair in that bank. Lane order, bit order and P/N polarity inside a pair can be fixed in gateware, so the layout may swap data lanes or invert a pair's polarity to untangle routing; record any swap for the constraint file. The pairing itself (pin k with pin k + 12) and CLK1's clock-capable pin cannot change.
  - INFO_CLK and INFO_DAT (likely an I2C-style control link): each to a 3.3 V FPGA bank through a 33 Ω series resistor, with a 4.7 kΩ pull-up footprint to 3.3 V (populate by default; may be removed if the source already pulls up).
  - Connector shell and screw locks to chassis ground, joined to GND through 1 MΩ parallel 4.7 nF near the connector.
- **USB:** USB-C receptacle, 24-pin full-featured (JAE DX07S024JJ2R1300, LCSC C2977282).
  - TI HD3SS3220RNHR (LCSC C165155) as Type-C CC controller in UFP (device) mode and 2:1 SuperSpeed mux: both SuperSpeed TX/RX pair sets from the connector into the mux, one set out to the FX3. Its current-advertisement outputs (or I2C) go to FPGA inputs.
  - USB 2.0 D+/D− from both connector rows tied together, straight to the FX3.
  - ESD: TI TPD4E05U06DQAR (LCSC C920310) on the SuperSpeed pairs at the connector; a low-capacitance ESD array on D+/D− and CC.
  - 100 nF AC-coupling capacitors on the FX3's SuperSpeed TX pair per the FX3 data sheet.
- **USB 3 bridge:** Infineon CYUSB3014-BZXI EZ-USB FX3 (LCSC C57294), wired per the FX3 data sheet and Infineon's hardware design guidelines (AN70707):
  - GPIF II in 32-bit synchronous slave FIFO mode to the FPGA: DQ[31:0], PCLK (driven by the FPGA, 100 MHz), SLCS#, SLWR#, SLRD#, SLOE#, PKTEND#, A[1:0], FLAGA, FLAGB. All on one 3.3 V FPGA bank.
  - 19.2 MHz crystal (FSLC strapped for 19.2 MHz crystal per the data sheet).
  - PMODE straps: USB boot by default (the host loads firmware at plug-in), with resistor options for I2C EEPROM boot; footprint for a 24LC-series I2C EEPROM (address 0x50) on the FX3's I2C pins.
  - FX3 UART and I2C to the FPGA as a control channel; FX3 GPIOs to the FPGA JTAG pins (TCK, TMS, TDI, TDO) through 0 Ω resistors, so the laptop can program the FPGA later.
  - Reset: RC on RESET#, plus a test point.
- **FPGA:** AMD XC7A35T-2FTG256C (LCSC C181716; second source XC7A35T-1FTG256C, LCSC C1521698, same footprint).
  - Configuration: Master SPI x4 from Winbond W25Q128JVSIQ (LCSC C97521, JLCPCB basic part); M[2:0] strapped for Master SPI.
  - JTAG: 2 x 7, 2 mm pitch Xilinx-style header (or a TC2030 footprint) for first bring-up.
  - Clock: 100 MHz 3.3 V CMOS oscillator on a clock-capable pin of a 3.3 V bank (GPIF clock source). The LVDS data path is clocked from the forwarded Channel Link clock through an MMCM.
  - DONE and INIT_B LEDs; PROGRAM_B button; four user LEDs; one user button.
  - Bank voltages: one bank at 2.5 V for all MDR LVDS pairs; the other banks at 3.3 V (FX3 interface, control lines, LEDs).
  - XADC: tie VREFP/VREFN and VCCADC/GNDADC per the Artix-7 PCB guide if unused.

### Power
- Bus-powered from USB-C VBUS (5 V). Board budget about 2 W, about 0.45 A at 5 V.
- VBUS input: TVS for a 5 V bus; at most 10 µF directly on VBUS; current-limited load switch with soft-start (about 1.5 A limit) from JLCPCB stock; bulk capacitance after the switch.
- Rails, each a TI TPS62A02DRLR buck (LCSC C5350187, 2 A) unless noted:
  - 1.0 V: FPGA VCCINT and VCCBRAM.
  - 1.8 V: FPGA VCCAUX (and VCCADC if used).
  - 1.2 V: FX3 core and the supplies the FX3 data sheet specifies at 1.2 V.
  - 3.3 V: FPGA 3.3 V banks, FX3 I/O and USB 2.0 supply as its data sheet specifies, flash, oscillator, HD3SS3220, LEDs.
  - 2.5 V: LDO from 3.3 V (at least 300 mA, from JLCPCB stock) for the FPGA LVDS bank VCCO.
- Sequencing per AMD for Artix-7: VCCINT, then VCCBRAM (same rail), VCCAUX, VCCO. Chain each regulator's enable from the previous rail's output through a divider or RC. Check the FX3 data sheet for its supply order and meet it.
- Decoupling per AMD UG483 (7 Series PCB Design Guide) for the XC7A35T in FTG256, and per the FX3 data sheet.
- Test point on every rail; power LED on 3.3 V.

### Functionality and key components
| Function | Part | LCSC | Notes |
| --- | --- | --- | --- |
| FPGA | AMD XC7A35T-2FTG256C | C181716 | 256-ball BGA, 1.0 mm pitch, 17 x 17 mm |
| FPGA, second source | AMD XC7A35T-1FTG256C | C1521698 | Same footprint |
| USB 3 bridge | Infineon CYUSB3014-BZXI | C57294 | 121-ball BGA, 0.8 mm pitch, 10 x 10 mm |
| Type-C CC + SuperSpeed mux | TI HD3SS3220RNHR | C165155 | UFP mode |
| USB-C receptacle | JAE DX07S024JJ2R1300 | C2977282 | 24-pin |
| USB ESD | TI TPD4E05U06DQAR | C920310 | SuperSpeed pairs |
| Config flash | Winbond W25Q128JVSIQ | C97521 | Basic part |
| Bucks | TI TPS62A02DRLR | C5350187 | 1.0, 1.2, 1.8, 3.3 V |
| Digital I/Q connector | 3M 10226-1210PE | none | JLCPCB Global Sourcing (DigiKey 3M1817-ND) |

Commodity parts (19.2 MHz crystal, 100 MHz oscillator, LDO, load switch, TVS, EEPROM, LEDs, buttons, passives): choose JLCPCB basic or preferred parts where one fits, else extended parts with at least several hundred in stock. Record the LCSC number for every part in the schematic (an `LCSC` field) so the BOM exports directly for JLCPCB.

Reference designs: Ettus USRP B200/B210 (FX3 + FPGA streaming I/Q over USB 3); Infineon AN65974 (FX3 slave FIFO interface) and AN70707 (FX3 hardware design guidelines); AMD UG483 and DS181 for the Artix-7.

### Physical
- No form-factor constraints: board size, shape, connector edges and mounting holes are free; the layout decides them.
- Layer count is open: use 4 layers if placement and routing allow, otherwise 6. Either way use a JLCPCB impedance-controlled stackup with a solid ground plane next to every layer that carries the LVDS, USB or GPIF signals. Do not let the schematic force more layers than needed.
- Both connectors at a board edge. Keep the data path short and in order: MDR connector, FPGA, FX3, HD3SS3220, USB-C.
- Regulators grouped away from the LVDS pairs and the USB SuperSpeed pairs.
- All parts on the top side if possible (single-sided assembly is cheaper at JLCPCB).
- Signal-integrity targets the schematic must allow:
  - LVDS: 100 Ω differential pairs from the MDR pins to the FPGA, length-matched to each other.
  - USB SuperSpeed and USB 2.0: 90 Ω differential pairs, short, no stubs, AC-coupling capacitors on TX.
  - GPIF II: 32 data lines and PCLK length-matched, short.
  - BGA fanout: FTG256 with standard vias; FX3 with 0.15 mm drill / 0.25 mm pad vias.
- Every KiCad footprint references a STEP 3D model (KiCad library where it exists, else the manufacturer's file stored in the project with a project-relative path, checked for position, rotation and height).

## Open Questions

- Is the MDR cable between the source and this board wired straight through (pin n to pin n)? Confirm with a continuity check before ordering; the pin table assumes it.
- Standard protocol (up to 100 MS/s) or enhanced (up to 200 MS/s) on the source? If enhanced runs the lanes above 700 Mbit/s, re-check the FPGA speed grade.
- Exact LDO, load switch and TVS parts from JLCPCB stock.
