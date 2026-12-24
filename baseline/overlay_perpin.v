// Timing overlay, one pending write per pin.
// STYLE 1  original: one 7-bit down-counter per pin, eight table entries in flip-flops
// STYLE 2  same function, table entry 0 not stored
// STYLE 3  same function, each pin keeps its landing time and compares it with the clock count
`default_nettype none
module overlay_perpin #(parameter STYLE=1) (
  input wire clk, rst, run, go, input wire [1:0] tid, ph, input wire [15:0] now, ird,
  input wire [3:0] pm, om, pv, ov,
  input wire ov_we, input wire [2:0] ov_tag, input wire [5:0] ov_base, ov_mask, input wire [15:0] seed,
  output reg [15:0] po, oe, output reg clash);
  localparam LO = STYLE==1 ? 0 : 1;
  reg [5:0] tb [LO:7], tm [LO:7]; reg [15:0] lf; reg [6:0] offq; integer w;
  wire [2:0] tag = ird[15:12]==4'd0 ? ird[11:9] : ird[15:12]==4'd1 ? ird[6:4] : 3'd0;
  wire [5:0] rnd = {lf[15],lf[12],lf[9],lf[6],lf[3],lf[0]};
  wire [15:0] pm16 = {12'd0,pm} << {tid,2'd0}, om16 = {12'd0,om} << {tid,2'd0};
  wire [15:0] pv16 = {4{pv}}, ov16 = {4{ov}};
  reg [15:0] pd_v, pd_x, pd_o; reg [6:0] pd_c [0:15];
  wire [6:0] cnt0 = offq + {5'd0, ph};
  wire [6:0] load = STYLE==3 ? now[6:0] + cnt0 + 7'd1 : cnt0;
  reg [15:0] hit;
  always @* for (w=0;w<16;w=w+1) hit[w] = STYLE==3 ? pd_c[w]==now[6:0] : pd_c[w]==0;
  always @(posedge clk) begin
    if (rst) for (w=LO;w<8;w=w+1) begin tb[w]<=0; tm[w]<=0; end
    else if (ov_we && ov_tag != 0) begin tb[ov_tag]<=ov_base; tm[ov_tag]<=ov_mask; end
    lf <= (rst || !run) ? (seed==0 ? 16'h1 : seed) : {1'b0,lf[15:1]} ^ (lf[0] ? 16'hB400 : 16'd0);
    offq <= tag==0 ? 7'd0 : {1'b0,tb[tag]} + {1'b0, rnd & tm[tag]};
    if (rst) begin pd_v<=0; clash<=0; po<=16'hffff; oe<=0; end
    else for (w=0;w<16;w=w+1) begin
      if (STYLE!=3) pd_c[w] <= pd_c[w]-1'b1;
      if (pd_v[w] && hit[w]) begin pd_v[w]<=0; if (pd_o[w]) oe[w]<=pd_x[w]; else po[w]<=pd_x[w]; end
      if (go && (pm16[w]|om16[w])) begin
        pd_v[w]<=1; pd_c[w]<=load; pd_o[w]<=om16[w]; pd_x[w]<= om16[w] ? ov16[w] : pv16[w];
        if (pd_v[w] && !hit[w]) clash<=1;
      end
    end
  end
endmodule
`default_nettype wire
