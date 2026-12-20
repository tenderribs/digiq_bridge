// Uses every FPGA I/O that the schematic connects, with the I/O logic and clocking of the real gateware: 7:1 LVDS
// receiver, 100 MHz GPIF bus, control lines. It checks the pinout. It is not the product gateware.
module io_check (
    input  wire        clk_100m,
    input  wire        dclk_p, dclk_n,
    input  wire [7:0]  sdat_p, sdat_n,
    inout  wire        info_clk, info_dat,
    inout  wire [31:0] gpif_dq,
    output wire        gpif_pclk,
    output wire        gpif_slcs_n, gpif_slwr_n, gpif_slrd_n, gpif_sloe_n, gpif_pktend_n,
    output wire [1:0]  gpif_a,
    input  wire        gpif_flaga, gpif_flagb,
    input  wire        fx3_uart_tx,
    output logic       fx3_uart_rx = 1,
    inout  wire        i2c_scl, i2c_sda,
    input  wire [2:0]  usbc_out,
    input  wire        button_n,
    output wire [3:0]  led,
    output wire        flash_cs_n,
    inout  wire [3:0]  flash_dq
);
  wire clk;
  BUFG bufg_clk (.I(clk_100m), .O(clk));

  // ---------------------------------------------------------------- LVDS receiver: 700 Mbit/s, 14 bits per 50 MHz word
  wire dclk, fb, fb_g, ser, ser_g, div, div_g, locked;
  IBUFDS #(.DIFF_TERM("TRUE"), .IOSTANDARD("LVDS_25")) ibuf_dclk (.I(dclk_p), .IB(dclk_n), .O(dclk));
  // VCO 700 MHz. Both outputs are shifted by half a bit (0.714 ns), so the lanes are sampled in the middle of the bit.
  MMCME2_BASE #(
      .CLKIN1_PERIOD(10.0), .CLKFBOUT_MULT_F(7.0), .CLKOUT0_DIVIDE_F(2.0), .CLKOUT0_PHASE(90.0),
      .CLKOUT1_DIVIDE(14), .CLKOUT1_PHASE(12.857)
  ) mmcm (
      .CLKIN1(dclk), .CLKFBIN(fb_g), .CLKFBOUT(fb), .CLKOUT0(ser), .CLKOUT1(div), .LOCKED(locked),
      .RST(1'b0), .PWRDWN(1'b0), .CLKFBOUTB(), .CLKOUT0B(), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(), .CLKOUT3(),
      .CLKOUT3B(), .CLKOUT4(), .CLKOUT5(), .CLKOUT6()
  );
  BUFG bufg_fb (.I(fb), .O(fb_g));
  BUFG bufg_ser (.I(ser), .O(ser_g));
  BUFG bufg_div (.I(div), .O(div_g));

  (* ASYNC_REG = "TRUE" *) logic [3:0] rst_sr = '1;
  always_ff @(posedge div_g or negedge locked)
    if (!locked) rst_sr <= '1;
    else rst_sr <= {rst_sr[2:0], 1'b0};

  logic [7:0][13:0] word;  // bit 13 is the oldest
  for (genvar i = 0; i < 8; i++) begin : lane
    wire d, s1, s2;
    wire [13:0] q;
    IBUFDS #(.DIFF_TERM("TRUE"), .IOSTANDARD("LVDS_25")) ibuf (.I(sdat_p[i]), .IB(sdat_n[i]), .O(d));
    ISERDESE2 #(
        .DATA_RATE("DDR"), .DATA_WIDTH(14), .INTERFACE_TYPE("NETWORKING"), .IOBDELAY("NONE"), .NUM_CE(1),
        .SERDES_MODE("MASTER")
    ) master (
        .D(d), .DDLY(1'b0), .CLK(ser_g), .CLKB(~ser_g), .CLKDIV(div_g), .RST(rst_sr[3]), .CE1(1'b1), .CE2(1'b1),
        .Q1(q[0]), .Q2(q[1]), .Q3(q[2]), .Q4(q[3]), .Q5(q[4]), .Q6(q[5]), .Q7(q[6]), .Q8(q[7]),
        .SHIFTOUT1(s1), .SHIFTOUT2(s2), .SHIFTIN1(1'b0), .SHIFTIN2(1'b0), .BITSLIP(1'b0), .CLKDIVP(1'b0),
        .DYNCLKDIVSEL(1'b0), .DYNCLKSEL(1'b0), .OCLK(1'b0), .OCLKB(1'b0), .OFB(1'b0), .O()
    );
    ISERDESE2 #(
        .DATA_RATE("DDR"), .DATA_WIDTH(14), .INTERFACE_TYPE("NETWORKING"), .IOBDELAY("NONE"), .NUM_CE(1),
        .SERDES_MODE("SLAVE")
    ) slave (
        .D(1'b0), .DDLY(1'b0), .CLK(ser_g), .CLKB(~ser_g), .CLKDIV(div_g), .RST(rst_sr[3]), .CE1(1'b1), .CE2(1'b1),
        .Q1(), .Q2(), .Q3(q[8]), .Q4(q[9]), .Q5(q[10]), .Q6(q[11]), .Q7(q[12]), .Q8(q[13]),
        .SHIFTOUT1(), .SHIFTOUT2(), .SHIFTIN1(s1), .SHIFTIN2(s2), .BITSLIP(1'b0), .CLKDIVP(1'b0),
        .DYNCLKDIVSEL(1'b0), .DYNCLKSEL(1'b0), .OCLK(1'b0), .OCLKB(1'b0), .OFB(1'b0), .O()
    );
    always_ff @(posedge div_g) word[i] <= q ^ {14{board_pkg::SDAT_INVERT[i]}};
  end

  // One word of every lane each 160 ns, held while the 100 MHz side sends it.
  logic [7:0][13:0] snap;
  logic [2:0] snap_count = 0;
  logic snap_toggle = 0;
  always_ff @(posedge div_g)
    if (!rst_sr[3]) begin
      snap_count <= snap_count + 1'b1;
      if (&snap_count) begin
        snap <= word;
        snap_toggle <= ~snap_toggle;
      end
    end
  (* ASYNC_REG = "TRUE" *) logic [2:0] toggle_sync = 0;
  always_ff @(posedge clk) toggle_sync <= {toggle_sync[1:0], snap_toggle};

  // ---------------------------------------------------------------- GPIF bus, all registers in the I/O cells
  ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) oddr_pclk (  // rising edge in the middle of the data
      .C(clk), .CE(1'b1), .D1(1'b0), .D2(1'b1), .R(1'b0), .S(1'b0), .Q(gpif_pclk)
  );
  (* IOB = "TRUE", EXTRACT_RESET = "NO", EXTRACT_ENABLE = "NO" *) logic [31:0] dq_o = 0, dq_i;
  (* IOB = "TRUE", EXTRACT_RESET = "NO", DONT_TOUCH = "TRUE" *) logic [31:0] dq_t = '1;
  (* IOB = "TRUE" *) logic cs_n = 1, wr_n = 1, rd_n = 1, oe_n = 1, pktend_n = 1;
  (* IOB = "TRUE" *) logic [1:0] addr = 0;
  assign {gpif_slcs_n, gpif_slwr_n, gpif_slrd_n, gpif_sloe_n, gpif_pktend_n} = {cs_n, wr_n, rd_n, oe_n, pktend_n};
  assign gpif_a = addr;
  for (genvar i = 0; i < 32; i++) begin : dq
    IOBUF iobuf (.IO(gpif_dq[i]), .I(dq_o[i]), .O(dq_in[i]), .T(dq_t[i]));
  end
  wire [31:0] dq_in;
  always_ff @(posedge clk) dq_i <= dq_in;

  (* ASYNC_REG = "TRUE" *) logic [1:0] flaga = 0, flagb = 0;
  always_ff @(posedge clk) {flaga, flagb} <= {flaga[0], gpif_flaga, flagb[0], gpif_flagb};

  // Walking one over the bus, then lane words and a status word; FLAGB makes the FPGA read a command from the FX3.
  typedef enum logic [2:0] {WALK, IDLE, SEND, READ, TURN} state_t;
  state_t state = WALK;
  logic [5:0] n = 0;
  logic seen = 0;
  logic [6:0] seq = 0;
  logic [31:0] cmd = 0;
  logic [11:0] level, level_meta;
  always_ff @(posedge clk) begin
    {cs_n, wr_n, rd_n, oe_n, pktend_n} <= '1;
    dq_t <= '1;
    n <= n + 1'b1;
    seen <= toggle_sync[2];  // a snapshot that arrives during a read is skipped: the next one would overwrite it
    unique case (state)
      WALK:
        if (!flaga[1]) n <= 0;
        else begin
          {cs_n, wr_n, dq_t} <= '0;
          addr <= n[4] ? 2'b10 : 2'b01;
          dq_o <= 32'd1 << n[4:0];
          if (n == 31) begin
            pktend_n <= 0;
            state <= IDLE;
          end
        end
      IDLE: begin
        n <= 0;
        if (flagb[1]) state <= READ;
        else if (toggle_sync[2] != seen && flaga[1]) state <= SEND;
      end
      SEND: begin
        {cs_n, wr_n, dq_t} <= '0;
        addr <= 2'b00;
        dq_o <= n[3] ? {8'h5A, level, cmd[31:20] ^ cmd[19:8] ^ {4'b0, cmd[7:0]}} : {8'hA5, seq, n[2:0], snap[n[2:0]]};
        if (n[3]) begin
          seq <= seq + 1'b1;
          state <= IDLE;
        end
      end
      READ: begin
        addr <= 2'b11;
        {cs_n, oe_n, rd_n} <= '0;
        if (n == 9) begin
          cmd <= dq_i;
          n <= 0;
          state <= TURN;
        end
      end
      TURN: if (n == 3) state <= IDLE;
      default: state <= IDLE;
    endcase
  end

  // ---------------------------------------------------------------- control lines: the command drives, the status reads
  wire info_clk_i, info_dat_i, scl_i, sda_i;
  wire [3:0] flash_i;
  assign led = cmd[3:0];
  IOBUF io_info_clk (.IO(info_clk), .I(1'b0), .O(info_clk_i), .T(~cmd[4]));
  IOBUF io_info_dat (.IO(info_dat), .I(1'b0), .O(info_dat_i), .T(~cmd[5]));
  IOBUF io_scl (.IO(i2c_scl), .I(1'b0), .O(scl_i), .T(~cmd[6]));
  IOBUF io_sda (.IO(i2c_sda), .I(1'b0), .O(sda_i), .T(~cmd[7]));
  assign flash_cs_n = ~cmd[8];
  for (genvar i = 0; i < 4; i++) begin : fl
    IOBUF iobuf (.IO(flash_dq[i]), .I(cmd[12+i]), .O(flash_i[i]), .T(~cmd[9]));
  end
  STARTUPE2 startup (  // flash clock after configuration
      .USRCCLKO(cmd[10]), .USRCCLKTS(1'b0), .USRDONEO(1'b1), .USRDONETS(1'b1), .CLK(1'b0), .GSR(1'b0), .GTS(1'b0),
      .KEYCLEARB(1'b1), .PACK(1'b0), .CFGCLK(), .CFGMCLK(), .EOS(), .PREQ()
  );
  always_ff @(posedge clk) begin
    level_meta <= {flash_i, usbc_out, info_clk_i, info_dat_i, scl_i, sda_i, button_n};
    level <= level_meta;
    fx3_uart_rx <= fx3_uart_tx;
  end
endmodule
