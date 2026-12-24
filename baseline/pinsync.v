// Two-flop synchroniser plus edge detector.
`default_nettype none
module pinsync #(parameter N=16) (
  input wire clk, input wire [N-1:0] a, output reg [N-1:0] s, output wire [N-1:0] rise, fall);
  reg [N-1:0] m, d;
  always @(posedge clk) begin m <= a; s <= m; d <= s; end
  assign rise = s & ~d; assign fall = ~s & d;
endmodule
`default_nettype wire
