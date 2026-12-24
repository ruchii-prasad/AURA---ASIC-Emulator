// Four-byte queue. `q` is the oldest byte. A push while full or a pop while empty is ignored.
`default_nettype none
module aura_fifo (input wire clk, rst, push, pop, input wire [7:0] d,
  output wire [7:0] q, output wire full, empty, output reg [2:0] level);
  reg [7:0] m [0:3]; reg [1:0] w, r;
  assign q = m[r]; assign full = level[2]; assign empty = level==0;
  wire wr = push && !full, rd = pop && !empty;
  always @(posedge clk) begin
    if (wr) m[w] <= d;
    if (rst) begin w<=0; r<=0; level<=0; end
    else begin w <= w+wr; r <= r+rd; level <= level + {2'b0,wr} - {2'b0,rd}; end
  end
endmodule
`default_nettype wire
