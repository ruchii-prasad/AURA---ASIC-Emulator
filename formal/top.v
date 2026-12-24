module top(input clk, rst, run, go, input [1:0] ph, input [15:0] ir, input [3:0] pm, om, pv, ov, input ov_we, input [2:0] ov_tag, input [5:0] ov_base, ov_mask, input [15:0] seed);
  reg [15:0] now; always @(posedge clk) now <= rst ? 16'd0 : now+16'd1;
  wire [15:0] po, oe; wire clash;
  overlay_slot #(.WCODE(1),.MAP(1),.L13(1)) dut(clk,rst,run,go,now[1:0],ph,now,ir,pm,om,pv,ov,ov_we,ov_tag,ov_base,ov_mask,seed,po,oe,clash);
endmodule
