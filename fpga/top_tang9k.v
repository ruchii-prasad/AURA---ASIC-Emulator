// Tang Nano 9K wrapper. The chip top is unchanged; its host port is driven by a UART-to-SPI bridge.
// PLL: 27 MHz -> 54 MHz -> AURA. The bridge serial port is the on-board USB one (pins 17/18) at 1 Mbaud, or a CP2102 on pins 48 (its TXD) and 49 (its RXD).
`default_nettype none
module top_tang9k (input wire clk27, btn_n, usb_rx, ext_rx, output wire usb_tx, ext_tx, output wire [5:0] led_n,
  inout wire [7:0] uio, output wire [6:0] uo, input wire [4:0] ui);
`ifdef SIMULATION
  wire clk = clk27, lock = 1'b1;
`else
  wire clk, lock;
  // SLOW build: 54/16 = 3.375 MHz, so that a 24 MHz logic analyser sees about 7 samples per AURA clock. Serial rate is then 62,500 baud.
  wire fast, slow;
`ifdef SLOW
  assign clk = slow;
`else
  assign clk = fast;
`endif
  rPLL #(.FCLKIN("27"),.IDIV_SEL(0),.FBDIV_SEL(1),.ODIV_SEL(8),.DYN_SDIV_SEL(16),.DEVICE("GW1NR-9C")) pll (.CLKOUT(fast),.LOCK(lock),.CLKIN(clk27),
    .CLKOUTP(),.CLKOUTD(slow),.CLKOUTD3(),.RESET(1'b0),.RESET_P(1'b0),.CLKFB(1'b0),.FBDSEL(6'b0),.IDSEL(6'b0),.ODSEL(6'b0),.PSDA(4'b0),.DUTYDA(4'b0),.FDLY(4'b0));
`endif
  reg [15:0] por=0; always @(posedge clk) if (!lock || !btn_n) por<=0; else if (!(&por)) por<=por+1'b1;
  wire rst_n = &por; wire sck,mosi,csn,miso,tx; wire [7:0] uo_all,uo8,uoe;
  assign usb_tx=tx; assign ext_tx=tx;
  uart_spi_bridge #(.DIV(54)) br(.clk(clk),.rst(!rst_n),.rx(usb_rx & ext_rx),.tx(tx),.sck(sck),.mosi(mosi),.csn(csn),.miso(miso));
  wire [7:0] uin; genvar g; generate for (g=0;g<8;g=g+1) begin: io
`ifdef SIMULATION
    assign uio[g] = uoe[g] ? uo8[g] : 1'bz; assign uin[g]=uio[g];
`else
    IOBUF b(.IO(uio[g]),.I(uo8[g]),.O(uin[g]),.OEN(~uoe[g]));
`endif
  end endgenerate
  tt_um_aura aura(.ui_in({ui[4],mosi,sck,csn,ui[3:0]}),.uo_out(uo_all),.uio_in(uin),.uio_out(uo8),.uio_oe(uoe),.ena(1'b1),.clk(clk),.rst_n(rst_n));
  assign uo=uo_all[6:0]; assign miso=uo_all[7];
  assign led_n = ~{rst_n, ~csn, uoe[1:0], uo_all[1:0]};
endmodule
`default_nettype wire
