# digiq_bridge

Bridge from a Rohde & Schwarz Digital I/Q output (LVDS 7:1 on a 26-pin MDR connector) to USB 3: an Artix-7 XC7A35T
deserialises the lanes and an Infineon FX3 streams the samples over USB-C. The requirements are in [spec.md](spec.md).

## Files

| Path | Contents |
|---|---|
| `digiq_bridge.zen` | Top level: rails, buses and the five blocks |
| `modules/` | One Zener module per block (`Power`, `UsbC`, `DigIqInput`, `Fpga`, `Fx3`) and shared helpers |
| `components/` | One folder per part: symbol, footprint, 3D model and datasheet. `reference/` holds design guides |
| `eda/` | KiCad project, one schematic sheet per block, and the JLCPCB BOM |
| `tools/jlc_bom.py` | Writes the LCSC, MPN and manufacturer fields into the schematic and exports the BOM |

## Changing the design

The `.zen` files are the source. Edit them, then run:

```sh
pcb build digiq_bridge.zen              # evaluate and check
pcb apply schematic digiq_bridge.zen    # update eda/*.kicad_sch
python3 tools/jlc_bom.py                # update the part fields and eda/digiq_bridge_jlc_bom.csv
pcb apply layout digiq_bridge.zen       # create or update the KiCad PCB
```

`pcb apply schematic` keeps symbols where you move them in KiCad. Change connections in the `.zen` files, not in KiCad.

## Swapping pins during layout

`modules/Fpga.zen` has two tables, `LVDS` and `GPIF_BALLS`, that map lanes and GPIF lines to FPGA balls. Edit them to
swap lanes, the polarity within a pair, or GPIF lines. The build fails if a ball is in the wrong bank, if two balls are
not a pair, or if `CLK1` is not on a clock-capable pair. The FPGA constraint file must match these tables.
