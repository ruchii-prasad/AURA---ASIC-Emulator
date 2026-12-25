`define IHP_SRAM
// 512 x 16 program store with ONE port. Writes happen only while the engine is
// stopped, so a write simply takes the port away from the fetch.
// IHP_SRAM selects the real macro; otherwise a behavioural array with the same timing.
`default_nettype none
module imem #(parameter AW=9) (
  input wire clk, input wire we, input wire [AW-1:0] wa, input wire [15:0] wd,
  input wire [AW-1:0] ra, output wire [15:0] rd);
  wire [AW-1:0] a = we ? wa : ra;
`ifdef IHP_SRAM
  RM_IHPSG13_1P_512x16_c2_bm_bist sram (
    .A_CLK(clk), .A_MEN(1'b1), .A_WEN(we), .A_REN(~we), .A_ADDR(a), .A_DIN(wd),
    .A_DLY(1'b1), .A_DOUT(rd), .A_BM(16'hFFFF),
    .A_BIST_CLK(1'b0), .A_BIST_EN(1'b0), .A_BIST_MEN(1'b0), .A_BIST_WEN(1'b0),
    .A_BIST_REN(1'b0), .A_BIST_ADDR(9'd0), .A_BIST_DIN(16'd0), .A_BIST_BM(16'd0));
`else
  reg [15:0] m [0:(1<<AW)-1]; reg [15:0] q;
  always @(posedge clk) if (we) m[a] <= wd; else q <= m[a];
  assign rd = q;
`endif
endmodule
`default_nettype wire
`undef IHP_SRAM
