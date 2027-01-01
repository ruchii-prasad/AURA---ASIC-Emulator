// AURA top level for Tiny Tapeout. Rename the module to include your GitHub user name before submission.
//   ui[4] host CSn   ui[5] host SCK   ui[6] host MOSI   uo[7] host MISO   all other pins go through the GPIO map
`default_nettype none
module tt_um_ruchii_prasad_aura #(parameter EXT=1, XE=4) (
  input wire [7:0] ui_in, output wire [7:0] uo_out, input wire [7:0] uio_in, output wire [7:0] uio_out, uio_oe,
  input wire ena, clk, rst_n);
  reg [1:0] rs; always @(posedge clk) rs <= {rs[0],rst_n}; wire rst = !rs[1];
  wire run, crst, iwe, ov_we, clash, map_we; wire [8:0] iwa; wire [15:0] iwd, po, oe, pin, now;
  wire [2:0] ov_addr; wire [5:0] ov_base, ov_mask, map_d; wire [4:0] map_a;
  wire [3:0] tx_push, tx_full, tx_empty, txp, rx_pop, rx_full, rxp; wire [11:0] tx_level, rx_level; wire [31:0] txd, rxd, rx_q; wire [7:0] hb; wire [3:0] rx_empty;
  reg cr; always @(posedge clk) cr <= rst || crst;               // core reset, one flop for its fan-out
  aura_host host(.clk(clk),.rst(rst),.sck(ui_in[5]),.mosi(ui_in[6]),.csn(ui_in[4]),.miso(uo_out[7]),.slot(now[1:0]),
    .run(run),.core_rst(crst),.iwe(iwe),.iwa(iwa),.iwd(iwd),.ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),
    .clash(clash),.map_we(map_we),.map_a(map_a),.map_d(map_d),.tx_push(tx_push),.tx_full(tx_full),.tx_level(tx_level),
    .rx_pop(rx_pop),.rx_q(rx_q),.rx_level(rx_level),.rxb(hb));
  genvar g; generate for (g=0; g<4; g=g+1) begin: f
    aura_fifo tx(.clk(clk),.rst(cr),.push(tx_push[g]),.pop(txp[g]),.d(hb),.q(txd[8*g +: 8]),.full(tx_full[g]),.empty(tx_empty[g]),.level(tx_level[3*g +: 3]));
    aura_fifo rx(.clk(clk),.rst(cr),.push(rxp[g]),.pop(rx_pop[g]),.d(rxd[8*g +: 8]),.q(rx_q[8*g +: 8]),.full(rx_full[g]),.empty(rx_empty[g]),.level(rx_level[3*g +: 3]));
  end endgenerate
  aura_core #(.PADSYNC(1),.EXT(EXT),.XE(XE)) core(.clk(clk),.rst(cr),.run(run),.iwe(iwe),.iwa(iwa),.iwd(iwd),
    .ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),.ov_clash(clash),
    .pin_in(pin),.po(po),.oe(oe),.txd(txd),.txv(~tx_empty),.txp(txp),.rxd(rxd),.rxp(rxp),.rxr(~rx_full),.now(now));
  aura_gpio gpio(.clk(clk),.rst(rst),.we(map_we),.wa(map_a),.wd(map_d),.po(po),.oe(oe),.pin(pin),
    .uio_in(uio_in),.ui({ui_in[7],ui_in[3:0]}),.uio_out(uio_out),.uio_oe(uio_oe),.uo(uo_out[6:0]));
  wire _unused = &{ena, now[15:2], rx_empty, 1'b0};
endmodule
`default_nettype wire
