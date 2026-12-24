// Two-flop synchroniser plus edge detector. PADSYNC=1: the caller already holds the first flop.
`default_nettype none
module pinsync #(parameter N=16, PADSYNC=0) (
  input wire clk, input wire [N-1:0] a, output reg [N-1:0] s, output wire [N-1:0] rise, fall);
  reg [N-1:0] m, d; wire [N-1:0] m1 = PADSYNC ? a : m;
  always @(posedge clk) begin m <= a; s <= m1; d <= s; end
  assign rise = s & ~d; assign fall = ~s & d;
endmodule
`default_nettype wire
