#!/usr/bin/env python3
"""Derive the FPGA pin constraints and the board model from the KiCad schematic.

Every signal is traced from the far end (MDR connector pin, FX3 ball, flash pin, ...) through its series resistor to the
FPGA ball, so a wiring error in the schematic ends up in the constraints, where Vivado or the testbench finds it.
The only facts typed in here are the MDR pin table of spec.md and the port names of io_check.sv.

Usage: gen_board.py <netlist exported by kicad-cli> <output directory>
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

# spec.md: MDR pin of the P line, pin k + 12 is the N line.
MDR_PAIRS = {"sdat[0]": 3, "sdat[1]": 4, "sdat[2]": 5, "dclk": 6, "sdat[3]": 9, "sdat[4]": 10, "sdat[5]": 11,
             "sdat[6]": 12, "sdat[7]": 13}  # fmt: skip
MDR_SINGLE = {"info_clk": 7, "info_dat": 20}
MDR_GND = [1, 14, 2, 19, 26]

# Pin function of the FX3 symbol (verified against the data sheet, VERIFICATION.md check 1) -> port.
FX3 = {f"DQ{i}": f"gpif_dq[{i}]" for i in range(32)}
FX3 |= {"PCLK": "gpif_pclk", "SLCS_N": "gpif_slcs_n", "SLWR_N": "gpif_slwr_n", "SLRD_N": "gpif_slrd_n",
        "SLOE_N": "gpif_sloe_n", "PKTEND_N": "gpif_pktend_n", "A0": "gpif_a[0]", "A1": "gpif_a[1]",
        "FLAGA": "gpif_flaga", "FLAGB": "gpif_flagb", "UART_TX": "fx3_uart_tx", "UART_RX": "fx3_uart_rx",
        "I2C_SCL": "i2c_scl", "I2C_SDA": "i2c_sda"}  # fmt: skip
FLASH = {"CS_N": "flash_cs_n", "DI_IO0": "flash_dq[0]", "DO_IO1": "flash_dq[1]", "WP_N_IO2": "flash_dq[2]",
         "HOLD_N_IO3": "flash_dq[3]"}  # fmt: skip
# Balls that the configuration logic uses for the x4 SPI flash (UG470), by AMD pin name.
FLASH_BALL_NAME = {"flash_cs_n": "FCS_B", "flash_dq[0]": "D00_MOSI", "flash_dq[1]": "D01_DIN", "flash_dq[2]": "D02",
                   "flash_dq[3]": "D03"}  # fmt: skip
HD3 = {"SDA_OUT1": "usbc_out[0]", "SCL_OUT2": "usbc_out[1]", "INT_N_OUT3": "usbc_out[2]"}
RAILS = {"V1P0": 1.0, "V1P2": 1.2, "V1P8": 1.8, "V2P5": 2.5, "V3P3": 3.3, "GND": 0.0}

errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


def parse(text):
    stack = [[]]
    for m in re.finditer(r'"((?:\\.|[^"\\])*)"|([()])|([^\s()"]+)', text):
        if m[2] == "(":
            stack.append([])
        elif m[2] == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(m[1] if m[1] is not None else m[3])
    return stack[0][0]


def kids(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def val(node, key):
    return kids(node, key)[0][1]


root = parse(Path(sys.argv[1]).read_text())
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)

value = {val(c, "ref"): val(c, "value") for c in kids(kids(root, "components")[0], "comp")}
part = {val(c, "ref"): val(kids(c, "libsource")[0], "part") for c in kids(kids(root, "components")[0], "comp")}
pin_name = {}  # (lib part, pin number) -> name
for lp in kids(kids(root, "libparts")[0], "libpart"):
    for group in kids(lp, "pins"):
        for p in kids(group, "pin"):
            pin_name[val(lp, "part"), val(p, "num")] = val(p, "name")
net_of, nodes = {}, defaultdict(list)
for n in kids(kids(root, "nets")[0], "net"):
    for node in kids(n, "node"):
        pin = (val(node, "ref"), val(node, "pin"))
        net_of[pin] = val(n, "name")
        nodes[val(n, "name")].append(pin)


def ref_of(prefix):
    found = [r for r in value if part[r].startswith(prefix) or value[r].startswith(prefix)]
    assert len(found) == 1, (prefix, found)
    return found[0]


def ohms(ref):
    m = re.match(r"(4x)?([\d.]+)(k|M)?\b", value[ref])
    return float(m[2]) * {"k": 1e3, "M": 1e6, None: 1}[m[3]] if m and ref.startswith("R") else 1e9


def reach(pin):
    """All pins connected to `pin` directly or through one series resistor of at most 100 ohm."""
    near = nodes[net_of[pin]]
    found = set(near)
    for ref, num in near:
        if ohms(ref) <= 100:
            other = str(9 - int(num)) if ref.startswith("RN") else {"1": "2", "2": "1"}[num]
            if (ref, other) in net_of:
                found |= set(nodes[net_of[ref, other]])
    return found


FPGA, FX, MDR, FL, MUX = map(ref_of, ["XC7A35T", "CYUSB3014", "10226-1210PE", "W25Q128", "HD3SS3220"])
OSC = ref_of("OT3225100")
names = {num: name for (lib, num), name in pin_name.items() if lib == part[FPGA]}
assert len(names) == 256


def rail(pin):
    return RAILS.get(net_of[pin].split("/")[-1].split(".")[-1])


def ball(pin, label):
    hits = sorted(num for ref, num in reach(pin) if ref == FPGA)
    check(len(hits) == 1, f"{label}: {pin} reaches FPGA balls {hits}, expected one")
    return hits[0] if hits else None


def by_name(ref, name):
    return (ref, next(num for (lib, num), n in pin_name.items() if lib == part[ref] and n == name))


# ---- trace every signal. `far` is the expression of the far end in the board model.
pins = {}  # port -> (ball, I/O standard)
far = {}  # ball -> far end
invert = [0] * 8


def add(port, b, std, end):
    check(b not in far, f"ball {b} is used twice, by {port} and {far.get(b)}")
    pins[port], far[b] = (b, std), end


for port, k in MDR_PAIRS.items():
    p, n = ball((MDR, str(k)), port + "_P"), ball((MDR, str(k + 12)), port + "_N")
    ends = {p: f"mdr[{k}]", n: f"mdr[{k + 12}]"}
    mp, mn = (re.fullmatch(r"IO_L(\d+)([PN])_.*_(\d+)", names[b]) for b in (p, n))
    check(mp and mn and mp[1] == mn[1] and mp[3] == mn[3] and mp[2] != mn[2], f"{port}: {p}/{n} are not one pair")
    swapped = mp[2] == "N"
    if swapped:
        check(port != "dclk", "the clock pair is inverted")
        p, n = n, p
    if port.startswith("sdat"):
        invert[int(port[5])] = int(swapped)
    base, index = (port.split("[")[0], "[" + port.split("[")[1]) if "[" in port else (port, "")
    add(f"{base}_p{index}", p, "LVDS_25", ends[p])
    add(f"{base}_n{index}", n, "LVDS_25", ends[n])
for port, k in MDR_SINGLE.items():
    add(port, ball((MDR, str(k)), port), "LVCMOS33", f"mdr[{k}]")
for k in MDR_GND:
    check(rail((MDR, str(k))) == 0.0, f"MDR pin {k} is not on GND")
for name, port in FX3.items():
    add(port, ball(by_name(FX, name), port), "LVCMOS33", port)
for name, port in FLASH.items():
    b = ball(by_name(FL, name), port)
    add(port, b, "LVCMOS33", port)
    check(FLASH_BALL_NAME[port] in names[b], f"{port} is on {b} ({names[b]}), which is not its configuration ball")
check(names[ball(by_name(FL, "CLK"), "flash clock")] == "CCLK_0", "the flash clock is not on CCLK")
for name, port in HD3.items():
    add(port, ball(by_name(MUX, name), port), "LVCMOS33", port)
add("clk_100m", ball(by_name(OSC, "OUT"), "clk_100m"), "LVCMOS33", "clk_100m")
for num, name in names.items():
    net = net_of.get((FPGA, num), "")
    m = re.search(r"LED([0-3])$", net)
    if m:
        add(f"led[{m[1]}]", num, "LVCMOS33", f"led[{m[1]}]")
    if net.endswith("BUTTON_N"):
        add("button_n", num, "LVCMOS33", "button_n")

# ---- every connected user I/O ball must be in the constraints. PUDC_B is a strap.
for num, name in sorted(names.items()):
    connected = len(nodes[net_of[FPGA, num]]) > 1 if (FPGA, num) in net_of else False
    if name.startswith("IO_") and connected and num not in far:
        check("PUDC_B" in name, f"ball {num} ({name}) is connected to {net_of[FPGA, num]} but not traced")

# ---- straps and supplies of the dedicated balls.
dedicated = {name: {rail((FPGA, n)) for n, nm in names.items() if nm == name} for name in set(names.values())}
expected = {"M0_0": 3.3, "M1_0": 0.0, "M2_0": 0.0, "VCCINT": 1.0, "VCCBRAM": 1.0, "VCCAUX": 1.8, "VCCADC_0": 1.8, "GND": 0.0}
for name, volts in expected.items():
    check(dedicated[name] == {volts}, f"{name} is on {dedicated[name]}, expected {volts} V")
banks = {}
for bank in ["0", "14", "15", "34", "35"]:
    volts = dedicated["VCCO_" + bank]
    check(len(volts) == 1 and None not in volts, f"VCCO_{bank} is on {volts}")
    banks[bank] = volts.pop()
cfgbvs = dedicated["CFGBVS_0"].pop()
check(cfgbvs in (0.0, banks["0"]), f"CFGBVS is on {cfgbvs} V, VCCO_0 on {banks['0']} V")

if errors:
    sys.exit("SCHEMATIC ERRORS:\n  " + "\n  ".join(errors))

# ---- outputs
head = "Generated by gen_board.py from eda/digiq_bridge.kicad_sch. Do not edit."
order = sorted(pins, key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", s)])
xdc = [f"# {head}"]
for port in order:
    b, std = pins[port]
    xdc.append(f"set_property -dict {{PACKAGE_PIN {b} IOSTANDARD {std}}} [get_ports {{{port}}}]  ;# {names[b]}")
xdc.append(f"set_property CFGBVS {'VCCO' if cfgbvs else 'GND'} [current_design]")
xdc.append(f"set_property CONFIG_VOLTAGE {banks['0']} [current_design]")
(out / "pins.xdc").write_text("\n".join(xdc) + "\n")
(out / "rails.tcl").write_text(f"# {head}\nset bank_vcco {{{' '.join(f'{b} {v}' for b, v in banks.items())}}}\n")
mask = "".join(str(b) for b in reversed(invert))
(out / "board_pkg.sv").write_text(
    f"// {head}\npackage board_pkg;\n  // Lanes whose P line is on the N ball.\n"
    f"  localparam logic [7:0] SDAT_INVERT = 8'b{mask};\nendpackage\n"
)
widths = defaultdict(int)
for port in pins:
    m = re.fullmatch(r"(\w+)(?:\[(\d+)\])?", port)
    widths[m[1]] = max(widths[m[1]], int(m[2] or 0))
conn = []
for base in sorted(widths):
    bits = [f"{base}[{i}]" for i in range(widths[base], -1, -1)] if f"{base}[0]" in pins else [base]
    conn.append(f"    .{base}({{{', '.join(far[pins[b][0]] for b in bits)}}})")
ends = {re.match(r"\w+", e)[0] for e in far.values()} - {"mdr"}
decl = ["  inout wire [26:1] mdr"] + [f"  inout wire {f'[{widths[e]}:0] ' if widths[e] else ''}{e}" for e in sorted(ends)]
(out / "board.sv").write_text(
    f"// {head}\n// The FPGA between the MDR connector pins and the pins of the other parts.\n"
    f"module board (\n" + ",\n".join(decl) + "\n);\n  io_check dut (\n" + ",\n".join(conn) + "\n  );\nendmodule\n"
)
print(f"{len(pins)} FPGA I/O traced, inverted lanes {mask}, bank supplies {banks}")
