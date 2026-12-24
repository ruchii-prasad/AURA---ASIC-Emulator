// AURA timing overlay (Version 7).
//
// Untagged writes use the exact slot. It is reloaded in every slot of its thread, so it needs
// no valid bit and no counter: it fires in the one clock where now[1:0] matches its phase.
// Tagged writes use the delayed slot, which stores a landing time and compares it with `now`.
//
// Overtake rule: if a new write of the same thread needs the delayed slot, or touches a pin
// that is waiting in it, the waiting write lands at once (one clock before the new write can).
// No write is lost, order on a pin is kept, and `clash` records that a delay was cut short.
//
// Table port (ov_addr): 0 seed {base,mask}, only while run=0      1-3 delay profile: base clocks, mask[2:0] = window size code
//   4 profile choice for tags 1-6, two bits each, tag 1 lowest    5 profile choice for tag 7      6 clear the clash flag      7 unused
// Window size code: 0,1,2,3,4,5+ = 0,1,3,7,15,31 clocks. Profile choice 0 = this tag is not delayed.
`default_nettype none
module aura_overlay (
  input wire clk, rst, run, go, input wire [1:0] tid, ph, input wire [15:0] now, ir,
  input wire [3:0] pm, om, pv, ov,
  input wire ov_we, input wire [2:0] ov_addr, input wire [5:0] ov_base, ov_mask,
  output wire [15:0] po, oe, output reg clash);
  integer i,k;
  // ---- tag of the instruction in the execute stage: SETP [11:9], OUT [6:4]
  wire [2:0] tag = ir[15:12]==4'd0 ? ir[11:9] : ir[15:12]==4'd1 ? ir[6:4] : 3'd0;
  // ---- random bits: 13-bit Galois register, period 8191
  reg [12:0] lf;
  always @(posedge clk)
    if (run) lf <= {1'b0,lf[12:1]} ^ (lf[0] ? 13'h1C80 : 13'd0);
    else if (ov_we && ov_addr==0) lf <= {1'b1,ov_base,ov_mask};
  wire [4:0] rnd = {lf[12],lf[9],lf[6],lf[3],lf[0]};
  // ---- three profiles {window code, base} and the choice of profile for each tag
  reg [8:0] prof [1:3]; reg [13:0] map;
  always @(posedge clk) if (rst) begin prof[1]<=0; prof[2]<=0; prof[3]<=0; map<=0; end
    else if (ov_we) case (ov_addr)
      3'd1: prof[1] <= {ov_mask[2:0],ov_base};
      3'd2: prof[2] <= {ov_mask[2:0],ov_base};
      3'd3: prof[3] <= {ov_mask[2:0],ov_base};
      3'd4: map[11:0] <= {ov_mask,ov_base};
      3'd5: map[13:12] <= ov_base[1:0];
      default: ;
    endcase
  wire [15:0] m8 = {map,2'b00};
  wire [1:0] sel = m8[{tag,1'b0} +: 2];
  wire slow = sel!=0;
  wire [8:0] en_ = sel==2'd1 ? prof[1] : sel==2'd2 ? prof[2] : sel==2'd3 ? prof[3] : 9'd0;
  wire [5:0] base = en_[5:0];
  wire [2:0] wc = en_[8:6];
  wire [4:0] mask = {wc>4, wc>3, wc>2, wc>1, wc>0};
  // ---- landing time: now + 1 + phase + base + random
  wire [6:0] when_ = now[6:0] + {1'b0,base} + {2'b0,rnd & mask} + {5'd0,ph} + 7'd1;
  // ---- the write itself: an instruction writes values or enables, never both
  wire o = |om; wire [3:0] m = go ? (pm|om) : 4'd0; wire [3:0] x = o ? ov : pv;
  reg [3:0] fm[0:3], fx[0:3], sm[0:3], sx[0:3]; reg [1:0] fp[0:3]; reg [6:0] st[0:3]; reg [3:0] fo, so;
  reg [3:0] ff, sf, me, cut;
  always @* for (k=0;k<4;k=k+1) begin
    me[k]  = tid==k;
    ff[k]  = fp[k] == now[1:0]-k[1:0]-2'd1;
    cut[k] = me[k] && ((slow && |m) || |(m & sm[k])) && |sm[k] && st[k]!=now[6:0];
    sf[k]  = st[k]==now[6:0] || cut[k];
  end
  always @(posedge clk) begin
    if (rst) clash<=0; else if (|cut) clash<=1; else if (ov_we && ov_addr==6) clash<=0;
    for (k=0;k<4;k=k+1) begin
      if (rst) begin fm[k]<=0; sm[k]<=0; end
      else begin
        if (sf[k]) sm[k]<=0;
        if (me[k]) begin
          fm[k] <= slow ? 4'd0 : m; fx[k]<=x; fo[k]<=o; fp[k]<=ph;
          if (slow && |m) begin sm[k]<=m; sx[k]<=x; so[k]<=o; st[k]<=when_; end
        end
      end
    end
  end
  // ---- pins, {oe, po}: value bits reset to 1, enables to 0
  reg [31:0] a, wm, wx;
  always @* begin
    wm=0; wx=0;
    for (k=0;k<4;k=k+1) for (i=0;i<4;i=i+1) begin
      if (ff[k] && fm[k][i]) begin wm[16*fo[k]+4*k+i]=1; wx[16*fo[k]+4*k+i]=fx[k][i]; end
      if (sf[k] && sm[k][i]) begin wm[16*so[k]+4*k+i]=1; wx[16*so[k]+4*k+i]=sx[k][i]; end
    end
  end
  always @(posedge clk) if (rst) a<=32'h0000ffff; else a <= (a&~wm) | (wx&wm);
  assign {oe,po} = a;
`ifdef FORMAL
`include "formal/props.vh"
`endif
endmodule
`default_nettype wire
