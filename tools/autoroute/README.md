# Autorouter

Routes the ordinary signals and the supply stubs of `eda/digiq_bridge.kicad_pcb` on the two outer layers. The LVDS and
USB pairs and the regulator copper are routed by other means first and stay untouched.

| File | Purpose |
|---|---|
| `route.cpp` | The router. Plain text in, plain text out, no dependencies |
| `kicad_io.py` | Exports a KiCad board for the router and imports the result |
| `tune.py` | Adds meanders to the short lines of the GPIF bus |
| `board.json` | Everything specific to this board: BGAs, plane nets, keep-outs, length goals |

## How it works

The board becomes a grid of 0.05 mm cells. The first pass routes every net on its cheapest path, even if it overlaps
another one. After each pass, the nets that still overlap are routed again at a higher price for shared cells. Each cell
also remembers how often nets fought over it and stays more expensive. Nets that have another way take it, and the
others keep the spot. This is the PathFinder algorithm (McMurchie and Ebeling, 1995), which comes from FPGA routing.

Details that matter on this board:

- Supply pads get a short stub to a via that lands in their plane, instead of tracks from pad to pad.
- Tracks are 0.1 mm wide near the BGAs, so two fit between the balls of the FX3, and 0.127 mm elsewhere.
- In a BGA, vias only go in the middle of four balls.
- If a few nets stay stuck, the router also rips up some of their neighbours.

## Use

The input board needs its outline, placement, zones and hand-routed nets, but no tracks on the nets to be routed. A
signal net that already has tracks is skipped, so a fully routed board gives the router nothing to do.

```sh
KIPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3   # macOS
clang++ -std=c++17 -O3 -march=native -o route route.cpp

$KIPY kicad_io.py export board.kicad_pcb in.txt
./route --in in.txt --out out.txt --seed 1 --passes 300
$KIPY kicad_io.py open board.kicad_pcb out.txt          # nets that are not finished, if any
$KIPY kicad_io.py import board.kicad_pcb out.txt routed.kicad_pcb
$KIPY tune.py routed.kicad_pcb tuned.kicad_pcb
```

Then fill the zones and run the DRC in KiCad.

`example.txt` is the input of this board, to try the router without KiCad: `./route --in example.txt`.

The example has 514 items: 154 nets and 360 supply pads. The result depends on the seed. With 300 passes, seed 3 routes
everything in 221 passes, and the other seeds from 1 to 8 end with 2 to 6 nets that still touch. So start several seeds
in parallel, and continue the best one with `--warm` if none finishes. The layout in `eda/` comes from such a continued
run, so the example does not reproduce it track by track.

| Option | Default | Meaning |
|---|---|---|
| `--seed` | 1 | Order in which nets are routed again |
| `--passes` | 150 | Upper limit. The best result is written, not the last one |
| `--warm` | | Continue from the `.raw` file of an earlier result for the same input |
| `--cap`, `--growth` | 15, 1.2 | Highest price of an overlap, and its growth per pass |
| `--history` | 45 | How much a contested cell goes up after each pass |
| `--via-cost` | 100 | 10 is the price of one 0.05 mm step |

## Limits

Two layers, one via size, at most 2000 nets. It does not route differential pairs and does not match lengths itself.
