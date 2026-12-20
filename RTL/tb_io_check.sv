// Drives the MDR connector and models the FX3 side of the bus. The wiring between them (generated/board.sv) comes from
// the schematic. Fails on a wrong lane, an inverted pair, a crossed bus line or a dead control line.
`timescale 1ps / 1ps
module tb_io_check;
  int errors = 0;
  task automatic check(input bit ok, input string what);
    if (!ok) begin
      errors++;
      if (errors < 20) $display("ERROR %0t ps: %s", $time, what);
    end
  endtask

  // ---------------------------------------------------------------- board
  logic clk = 0;
  always #5003 clk = ~clk;  // not locked to the Digital I/Q clock
  wire clk_100m = clk;
  tri1 [26:1] mdr;
  wire [31:0] gpif_dq;
  wire gpif_pclk, gpif_slcs_n, gpif_slwr_n, gpif_slrd_n, gpif_sloe_n, gpif_pktend_n;
  wire [1:0] gpif_a;
  logic flaga = 0, flagb = 0, uart = 1, button = 1;
  wire gpif_flaga = flaga, gpif_flagb = flagb, fx3_uart_tx = uart, button_n = button;
  wire fx3_uart_rx;
  tri1 i2c_scl, i2c_sda;
  logic [2:0] out = 0;
  wire [2:0] usbc_out = out;
  wire [3:0] led;
  wire flash_cs_n;
  tri1 [3:0] flash_dq;
  board board (.*);

  // ---------------------------------------------------------------- Digital I/Q source: spec.md pin table
  localparam int P_PIN[8] = '{3, 4, 5, 9, 10, 11, 12, 13};
  localparam int BITS = 200_000;
  bit [7:0] sent[BITS];
  int now = 0;
  logic [7:0] lane = 0;
  logic dclk = 0;
  for (genvar i = 0; i < 8; i++) begin
    assign mdr[P_PIN[i]] = lane[i];
    assign mdr[P_PIN[i]+12] = ~lane[i];
  end
  assign mdr[6] = dclk;
  assign mdr[18] = ~dclk;
  initial begin
    automatic bit [6:0] clock_word = 7'b1100011;
    for (int k = 0; k < BITS; k++) begin
      sent[k] = $urandom;
      lane = sent[k];
      dclk = clock_word[6-k%7];
      now = k;
      #((longint'(k + 1) * 10000) / 7 - (longint'(k) * 10000) / 7);
    end
  end

  // ---------------------------------------------------------------- FX3
  logic [31:0] command = 0;
  assign gpif_dq = (!gpif_slcs_n && !gpif_sloe_n && gpif_a == 2'b11) ? command : 'z;
  int walk = 0, bursts = 0, next_lane = 0;
  bit [6:0] seq;
  bit [7:0][13:0] got;
  logic [31:0] status = 0;
  int statuses = 0;

  function automatic bit received_ok();
    for (int k = now - 14; k > now - 700 && k >= 0; k--) begin
      automatic bit ok = 1;
      for (int b = 0; b < 14 && ok; b++)
        for (int l = 0; l < 8; l++) if (sent[k+b][l] != got[l][13-b]) ok = 0;
      if (ok) return 1;
    end
    return 0;
  endfunction

  always @(posedge gpif_pclk)
    if (!gpif_slcs_n && !gpif_slwr_n) begin
      if (gpif_a != 0) begin
        check(gpif_dq === 32'd1 << walk, $sformatf("walking one %0d: %h", walk, gpif_dq));
        check(gpif_a === (walk < 16 ? 2'b01 : 2'b10), "address lines");
        check(gpif_pktend_n === (walk != 31), "PKTEND#");
        walk++;
      end else if (gpif_dq[31:24] === 8'hA5) begin
        check(gpif_dq[16:14] === 3'(next_lane), "lane number");
        if (next_lane == 0) seq = gpif_dq[23:17];
        check(gpif_dq[23:17] === seq, "sequence number");
        got[next_lane] = gpif_dq[13:0];
        next_lane = (next_lane + 1) % 8;
        if (next_lane == 0) begin
          bursts++;
          check(received_ok(), $sformatf("burst %0d does not match the transmitted lanes", bursts));
        end
      end else begin
        check(gpif_dq[31:24] === 8'h5A, $sformatf("bus word %h", gpif_dq));
        status = gpif_dq;
        statuses++;
      end
    end

  task automatic send(input logic [31:0] c);
    command = c;
    flagb = 1;
    wait (!gpif_slrd_n);
    flagb = 0;
    wait (gpif_slrd_n);
    fresh();
  endtask
  task automatic fresh();  // a status word sampled after the change
    automatic int s;
    #300_000 s = statuses;
    wait (statuses >= s + 2);
  endtask

  // ---------------------------------------------------------------- test
  logic [4:0] pull = 0;  // sources that pull an open-drain line low
  assign mdr[7]  = pull[0] ? 1'b0 : 1'bz;
  assign mdr[20] = pull[1] ? 1'b0 : 1'bz;
  assign i2c_scl = pull[2] ? 1'b0 : 1'bz;
  assign i2c_sda = pull[3] ? 1'b0 : 1'bz;
  initial begin
    #1_000_000 flaga = 1;
    wait (bursts == 20);
    check(walk == 32, $sformatf("%0d walking-one words", walk));
    // FX3 to FPGA: every bus line
    for (int i = 0; i < 32; i++) begin
      send(32'd1 << i);
`ifndef NETLIST  // the register is trimmed there; the command echo below still covers it
      check(board.dut.cmd === 32'd1 << i, $sformatf("read of bus line %0d: %h", i, board.dut.cmd));
`endif
      check(status[11:0] === 12'(command >> 20 ^ command >> 8 ^ command[7:0]), "command echo");
      check(led === (i < 4 ? 4'd1 << i : 4'd0), "LED");
      check(flash_cs_n === (i != 8), "flash chip select");
      check({i2c_sda, i2c_scl, mdr[20], mdr[7]} === ~(4'((32'd1 << i) >> 4)), "open-drain outputs");
    end
    for (int i = 0; i < 4; i++) begin
      send(32'h200 | (32'h1000 << i));
      check(flash_dq === 4'd1 << i, "flash data lines");
    end
    send(0);
    // inputs: status[19:12] = usbc_out, INFO_CLK, INFO_DAT, SCL, SDA, button
    for (int i = 0; i < 8; i++) begin
      automatic logic [7:0] want = 8'b000_1111_1;
      want[i] = ~want[i];
      case (i)
        0: button = 0;
        1: pull[3] = 1;
        2: pull[2] = 1;
        3: pull[1] = 1;
        4: pull[0] = 1;
        default: out[i-5] = 1;
      endcase
      fresh();
      check(status[19:12] === want, $sformatf("input %0d: status %b, expected %b", i, status[19:12], want));
      button = 1;
      pull = 0;
      out = 0;
    end
    uart = 0;
    #50_000 check(fx3_uart_rx === 0, "UART low");
    uart = 1;
    #50_000 check(fx3_uart_rx === 1, "UART high");
    check(now < BITS - 1, "the lane data ended before the test");
    $display("%s: %0d lane bursts, %0d errors", errors ? "TB FAIL" : "TB PASS", bursts, errors);
    $finish;
  end
  initial begin
    #280_000_000 $display("TB FAIL: timeout, %0d bursts, %0d errors", bursts, errors);
    $finish;
  end
endmodule
