// core + queues with the host side free: small enough to find real counterexamples
module qtop(input clk, rst, run, input [15:0] pin_in, input [3:0] tx_push, rx_pop, input [31:0] hd, input ov_we, input [2:0] ov_addr, input [5:0] ov_base, ov_mask);
  wire [31:0] txd, rxd, rq; wire [3:0] txe,txf,rxe,rxf,txp,rxp; wire [15:0] now;
  genvar g; generate for (g=0;g<4;g=g+1) begin: f
    aura_fifo t(.clk(clk),.rst(rst),.push(tx_push[g]),.pop(txp[g]),.d(hd[8*g+:8]),.q(txd[8*g+:8]),.full(txf[g]),.empty(txe[g]),.level());
    aura_fifo r(.clk(clk),.rst(rst),.push(rxp[g]),.pop(rx_pop[g]),.d(rxd[8*g+:8]),.q(rq[8*g+:8]),.full(rxf[g]),.empty(rxe[g]),.level()); end endgenerate
  aura_core #(.PADSYNC(1)) core(.clk(clk),.rst(rst),.run(run),.iwe(1'b0),.iwa(9'd0),.iwd(16'd0),.ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),
    .pin_in(pin_in),.txd(txd),.txv(~txe),.txp(txp),.rxd(rxd),.rxp(rxp),.rxr(~rxf),.now(now));
  reg ok=0; always @(posedge clk) ok<=1; always @* if (!ok) assume(rst);
  integer j; always @* if (ok && !rst) for (j=0;j<4;j=j+1) begin assert(!(txp[j] && txe[j])); assert(!(rxp[j] && rxf[j])); end
endmodule
