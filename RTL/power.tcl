# FPGA supply currents with AMD's power estimator (report_power).
#   vivado -mode batch -source power.tcl -tclargs <part> build   route io_check, write the netlist for the simulation
#   vivado -mode batch -source power.tcl -tclargs <part> report  read the activity of that simulation, report the currents
set part [lindex $argv 0]
set dir power/$part
file mkdir $dir

if {[lindex $argv 1] eq "build"} {
  read_verilog -sv {generated/board_pkg.sv io_check.sv}
  read_xdc generated/pins.xdc
  read_xdc timing.xdc
  synth_design -top io_check -part $part
  opt_design
  place_design
  route_design
  write_checkpoint -force $dir/routed.dcp
  write_verilog -force -mode timesim -sdf_anno true -sdf_file io_check.sdf $dir/io_check_time.v
  write_sdf -force -process_corner slow $dir/io_check.sdf
  report_utilization -file $dir/utilization.rpt
  exit
}

open_checkpoint $dir/routed.dcp
read_saif -strip_path tb_io_check/board/dut -out_file $dir/saif_unmatched.txt $dir/power.saif

# Load of a GPIF line, estimate: 25 mm of trace and the FX3 input. The FX3 data sheet gives no input capacitance.
set outputs [get_ports -filter {DIRECTION != IN}]
proc supply_currents {name} {
  global dir
  report_power -file $dir/$name.rpt
}

# Typical device and voltages, 25 C ambient, the board of this project without heat sink and airflow.
set_load 10 $outputs
set_operating_conditions -process typical -ambient_temp 25 -board small -board_layers 4to7 -heatsink none -airflow 0
supply_currents typical

# Worst case: fastest, leakiest device at the 85 C junction limit of the C grade, rails at the top of their tolerance
# (VERIFICATION.md section 6).
set_load 15 $outputs
set_operating_conditions -process maximum -junction_temp 85 \
  -voltage {vccint 1.026 vccbram 1.026 vccaux 1.860 vcco33 3.433 vcco25 2.525 vccadc 1.860}
supply_currents maximum

# The same with random data on all 32 bus lines in every cycle: more than the product needs (61 % of the cycles).
set dq [get_ports {gpif_dq[*]}]
set_switching_activity -toggle_rate 50 -static_probability 0.5 $dq
set_switching_activity -toggle_rate 50 -static_probability 0.5 [get_nets -of_objects [get_cells -hier -filter {NAME =~ dq_o_reg*}] -filter {NAME =~ dq_o*}]
set_switching_activity -static_probability 0 -toggle_rate 0 [get_nets -of_objects [get_pins -hier -filter {NAME =~ dq_t_reg*/Q}]]
supply_currents maximum_full_bus
