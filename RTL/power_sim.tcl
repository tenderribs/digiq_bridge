# Record the switching activity of the FPGA while it streams: from the start of the lane data to the end of the test.
run 2 us
open_saif power.saif
log_saif [get_objects -r /tb_io_check/board/dut/*]
run 29 us
close_saif
run -all
quit
