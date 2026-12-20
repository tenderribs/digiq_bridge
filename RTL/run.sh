#!/bin/bash
# Check the FPGA pinout of the schematic: simulate and build on the Vivado host, results in out/.
# Usage: ./run.sh [sim|io|all|power]     VIVADO_HOST (default: vivado) is an SSH host, VIVADO_DIR its Vivado folder.
set -euo pipefail
cd "$(dirname "$0")"
what=${1:-all}  # power: supply currents from the activity of the routed netlist, not part of all
host=${VIVADO_HOST:-vivado}
vivado=${VIVADO_DIR:-/tools/Xilinx/2026.1/Vivado}
kicad=${KICAD_CLI:-$(command -v kicad-cli || echo /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli)}
case $what in sim | io | all | power) ;; *) echo "usage: $0 [sim|io|all|power]" >&2; exit 2 ;; esac

mkdir -p out
if [ "$what" = power ]; then rm -rf out/power; fi  # no old reports after a failed run
"$kicad" sch export netlist --format kicadsexpr -o out/board.net ../eda/digiq_bridge.kicad_sch >/dev/null 2> >(grep -v Fontconfig >&2)
python3 gen_board.py out/board.net generated

remote=$(ssh "$host" 'mktemp -d /tmp/digiq_bridge.XXXXXX')
case $remote in /tmp/digiq_bridge.*) ;; *) echo "no remote folder" >&2; exit 1 ;; esac
trap 'ssh "$host" "rm -rf -- $remote"' EXIT
rsync -a --exclude out ./ "$host:$remote/"
ssh "$host" "bash -s $remote $vivado $what" <<'REMOTE' || true
export LC_ALL=C.UTF-8  # the simulator aborts on a locale that the host does not have
cd "$1" && . "$2/settings64.sh" || exit 1
if [ "$3" = power ]; then
  for part in xc7a35tftg256-2 xc7a35tftg256-1; do (
    vivado -mode batch -nojournal -log "$part.build.log" -source power.tcl -tclargs "$part" build > /dev/null 2>&1 || exit
    cd "power/$part"
    # Without the pulse options the simulator swallows the 350 MHz bit clock and the lanes become X.
    { xvlog -sv -d NETLIST ../../generated/board_pkg.sv ../../generated/board.sv ../../tb_io_check.sv &&
      xvlog io_check_time.v "$2/data/verilog/src/glbl.v" &&
      xelab -debug typical -maxdelay -transport_int_delays -pulse_r 0 -pulse_e 0 -pulse_int_r 0 -pulse_int_e 0 \
        -L simprims_ver -L secureip tb_io_check glbl -s tb && xsim tb -t ../../power_sim.tcl; } > sim.log 2>&1
    grep -q '^TB PASS' sim.log || exit
    cd ../.. && vivado -mode batch -nojournal -log "$part.report.log" -source power.tcl -tclargs "$part" report > /dev/null 2>&1
  ) & done
  wait
  exit
fi
if [ "$3" != io ]; then
  mkdir -p sim && cd sim
  { xvlog -sv ../generated/board_pkg.sv ../io_check.sv ../generated/board.sv ../tb_io_check.sv &&
    xvlog "$2/data/verilog/src/glbl.v" && xelab -L unisims_ver -L secureip tb_io_check glbl -s tb && xsim tb -R; } > sim.log 2>&1
  cd ..
fi
if [ "$3" != sim ]; then
  for part in xc7a35tftg256-2 xc7a35tftg256-1; do
    vivado -mode batch -nojournal -log "$part.log" -source io_check.tcl -tclargs "$part" > /dev/null 2>&1 &
  done
  wait
fi
REMOTE
rsync -a --exclude xsim.dir --exclude .Xil --include '*/' --include '*.rpt' --include '*.log' --exclude '*' "$host:$remote/" out/
status=0
if [ "$what" = power ]; then
  for part in xc7a35tftg256-2 xc7a35tftg256-1; do
    echo "== $part"; grep -h '^TB' "out/power/$part/sim.log" || true
    grep -q '^TB PASS' "out/power/$part/sim.log" || status=1
    for name in typical maximum maximum_full_bus; do
      echo "-- $name"; grep -E '^\| (Total On-Chip Power|Junction Temperature|Vcc(int|aux|bram|o33|o25|adc) )' "out/power/$part/$name.rpt" || status=1
    done
  done
  exit $status
fi
if [ "$what" != io ]; then grep -E '^(TB|ERROR|Error|Fatal)' out/sim/sim.log || true; grep -q '^TB PASS' out/sim/sim.log || status=1; fi
if [ "$what" != sim ]; then
  for part in xc7a35tftg256-2 xc7a35tftg256-1; do
    echo "== $part"; grep -E '^(ERROR|CRITICAL WARNING|CHECK|TIMING|MESSAGES|IO CHECK|SSN|DRC)' "out/$part.log" || true
    grep -q '^IO CHECK PASS' "out/$part.log" || status=1
  done
fi
exit $status
