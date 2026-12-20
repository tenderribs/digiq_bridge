create_clock -name osc  -period 10.000 [get_ports clk_100m]
create_clock -name dclk -period 10.000 [get_ports dclk_p]
create_generated_clock -name pclk -source [get_pins oddr_pclk/C] -divide_by 1 -invert [get_ports gpif_pclk]
set_clock_groups -asynchronous -group [get_clocks {osc pclk}] -group [get_clocks -include_generated_clocks dclk]

# FPGA to FX3: 2 ns set-up and 0.5 ns hold at the FX3 (data sheet table 15), plus 0.3 ns for trace mismatch.
set gpif_out [get_ports {gpif_dq[*] gpif_a[*] gpif_slcs_n gpif_slwr_n gpif_slrd_n gpif_sloe_n gpif_pktend_n}]
set_output_delay -clock pclk -max  2.3 $gpif_out
set_output_delay -clock pclk -min -0.8 $gpif_out

# Not checked: FX3 to FPGA timing (depends on how the gateware samples) and slow lines.
set_false_path -from [get_ports {gpif_dq[*] gpif_flaga gpif_flagb}]
set_false_path -from [get_ports {info_* i2c_* usbc_out[*] button_n fx3_uart_tx flash_dq[*]}]
set_false_path -to   [get_ports {info_* i2c_* led[*] fx3_uart_rx flash_*}]

# 100 MHz bus: fast edges, 8 mA into the 22 ohm series resistors.
set_property -dict {SLEW FAST DRIVE 8} [get_ports {gpif_dq[*] gpif_pclk gpif_a[*] gpif_sl* gpif_pktend_n}]

set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 4 [current_design]
set_property CONFIG_MODE SPIx4 [current_design]
