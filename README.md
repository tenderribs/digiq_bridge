# digiq_bridge

Bridge from a Rohde & Schwarz Digital I/Q output (LVDS 7:1 on a 26-pin MDR connector) to USB 3: an Artix-7 XC7A35T
deserialises the lanes and an Infineon FX3 streams the samples over USB-C. The requirements are in [spec.md](spec.md).

![System Overview](./docs/system-overview.png)

## Files

| Path                                            | Contents                                                                                                       |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `digiq_bridge.zen`                              | Top level: rails, buses and the five blocks                                                                    |
| `modules/`                                      | One Zener module per block (`Power`, `UsbC`, `DigIqInput`, `Fpga`, `Fx3`) and shared helpers                   |
| `components/`                                   | One folder per part: symbol, footprint, 3D model and datasheet. `reference/` holds design guides               |
| `eda/`                                          | KiCad project with the routed board, one schematic sheet per block, and the JLCPCB BOM                         |
| `tools/jlc_bom.py`                              | Writes the LCSC, MPN and manufacturer fields into the schematic, numbers the power symbols and exports the BOM |
| [`tools/autoroute/`](tools/autoroute/README.md) | The autorouter that routed everything except the LVDS and USB pairs and the supply copper                      |

## Changing the design

The `.zen` files are the source. Edit them, then run:

```sh
pcb build digiq_bridge.zen              # evaluate and check
pcb apply schematic digiq_bridge.zen    # update eda/*.kicad_sch
python3 tools/jlc_bom.py                # update part fields, power symbol numbers and eda/digiq_bridge_jlc_bom.csv
pcb apply layout digiq_bridge.zen       # create or update the KiCad PCB
```

`pcb apply schematic` keeps symbols where you move them in KiCad. Change connections in the `.zen` files, not in KiCad.
`pcb apply layout` keeps footprints where you place them. Use it instead of KiCad's *Update PCB from Schematic*, which
expects different net names.

## Board

95 x 60 mm, six layers (JLCPCB stack-up JLC06161H-3313), all parts on the top side.

| Top                                 | Bottom                                    |
| ----------------------------------- | ----------------------------------------- |
| ![PCB top side](./docs/pcb-top.png) | ![PCB bottom side](./docs/pcb-bottom.png) |

| F.Cu                                         | B.Cu, seen through the board from the top  |
| -------------------------------------------- | ------------------------------------------ |
| ![Front copper](./docs/pcb-copper-front.png) | ![Back copper](./docs/pcb-copper-back.png) |

| Layer      | Use                                                    |
| ---------- | ------------------------------------------------------ |
| F.Cu, B.Cu | All signals, with GND pour. B.Cu also has the 5 V pour |
| In1, In4   | Solid GND, the reference for both signal layers        |
| In2        | 3.3 V plane with a 1.8 V island                        |
| In3        | 1.0 V, 2.5 V, 1.2 V and VBUS areas, GND elsewhere      |

LVDS pairs are 0.12 mm wide with a 0.15 mm gap (100 ohm), USB pairs 0.15 mm with a 0.15 mm gap (90 ohm). Ask JLCPCB for
controlled impedance.

## Verification

The design was checked against the specification and the manufacturers' documents. Results and open items are in
[VERIFICATION.md](VERIFICATION.md). The schematic and the PCB layout pass. Some checks before ordering are still open.

- **Pin numbers:** every FPGA and FX3 ball in the symbols was compared with AMD's and Infineon's pin lists.
- **FPGA I/O:** a test design that uses all 80 connected I/Os was built in Vivado and simulated with data at full rate. Its
  pin constraints are generated from the schematic. Repeat it with `RTL/run.sh`.
- **FPGA configuration:** the straps and pull-ups were checked against AMD's configuration guide.
- **FX3:** the boot mode, clock straps, reset and all 42 GPIF signals were checked against Infineon's documents.
- **USB:** the TX and RX paths, AC coupling and USB-C controller straps were checked against TI's reference circuit.
- **Regulators:** the worst-case voltages, output capacitance, supply order and inrush current were calculated.
- **Decoupling and crystal:** the capacitors were compared with AMD's and Infineon's requirements, and the load and drive
  level of the crystal were calculated.
- **Power:** the FPGA currents were estimated from the simulated activity and compared, together with all other loads, with
  the regulator ratings. Repeat it with `RTL/run.sh power`.

## Swapping pins during layout

`modules/Fpga.zen` has two tables, `LVDS` and `GPIF_BALLS`, that map lanes and GPIF lines to FPGA balls. Edit them to
swap lanes, the polarity within a pair, or GPIF lines. The build fails if a ball is in the wrong bank, if two balls are
not a pair, or if `CLK1` is not on a clock-capable pair. The FPGA constraint file must match these tables.

To route the LVDS pairs without crossings, lanes 0, 3, 4, 5 and 6 have P and N swapped at the FPGA. The gateware must
invert these lanes.
