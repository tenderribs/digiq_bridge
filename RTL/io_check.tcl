# Vivado I/O check for one part: vivado -mode batch -source io_check.tcl -tclargs <part>
set part [lindex $argv 0]
set dir $part
file mkdir $dir
source generated/rails.tcl
set fails {}
proc fail {text} { global fails; lappend fails $text; puts "CHECK FAIL: $text" }

read_verilog -sv {generated/board_pkg.sv io_check.sv}
read_xdc generated/pins.xdc
read_xdc timing.xdc
synth_design -top io_check -part $part
opt_design
place_design
route_design

# Every port sits on its ball, and its standard fits the supply that the schematic gives the bank.
array set vcco $bank_vcco
array set need {LVDS_25 2.5 LVCMOS33 3.3}
set ports [get_ports]
foreach p $ports {
  set std [get_property IOSTANDARD $p]
  set bank [get_property IOBANK $p]
  if {![get_property IS_LOC_FIXED $p]} { fail "$p has no fixed ball" }
  if {![info exists need($std)]} { fail "$p uses $std"; continue }
  if {$need($std) != $vcco($bank)} { fail "$p: $std needs $need($std) V, bank $bank has $vcco($bank) V" }
}
puts "CHECKED PORTS: [llength $ports]"

report_io -file $dir/io.rpt
report_drc -ruledecks {default bitstream_checks} -file $dir/drc.rpt
foreach v [get_drc_violations -quiet] { incr drc([get_property SEVERITY $v]:[get_property CHECK $v]) }
foreach r [lsort [array names drc]] { puts "DRC $r x $drc($r)" }
report_methodology -file $dir/methodology.rpt
report_clock_utilization -file $dir/clocks.rpt
report_timing_summary -file $dir/timing.rpt
report_pulse_width -file $dir/pulse_width.rpt
if {[catch {report_ssn -file $dir/ssn.rpt} msg]} { puts "SSN not available: $msg" }

set wns [get_property SLACK [get_timing_paths -setup]]
set whs [get_property SLACK [get_timing_paths -hold]]
puts "TIMING: set-up slack $wns ns, hold slack $whs ns"
if {$wns < 0 || $whs < 0} { fail "timing" }
if {[catch {write_bitstream -force $dir/io_check.bit} msg]} { fail "bitstream: $msg" }
set cw [get_msg_config -severity {CRITICAL WARNING} -count]
set er [get_msg_config -severity ERROR -count]
puts "MESSAGES: $er errors, $cw critical warnings"
if {$cw || $er} { fail "$er errors, $cw critical warnings" }
puts [expr {[llength $fails] ? "IO CHECK FAIL $part" : "IO CHECK PASS $part"}]
