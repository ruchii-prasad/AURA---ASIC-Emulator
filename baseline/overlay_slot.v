// Timing overlay, one exact slot and one delayed slot per thread.
//
// Untagged writes use the exact slot. It is reloaded in every slot of its thread, so it needs
// no valid bit and no counter: it fires in the one clock where now[1:0] matches its phase.
// Tagged writes use the delayed slot, which stores a landing time and compares it with `now`.
//
// Overtake rule: if a new write of the same thread needs the delayed slot, or touches a pin
// that is waiting in it, the waiting write lands at once (one clock before the new write can).
// No write is lost, order on a pin is kept, and `clash` records that a delay was cut short.
//
//   WCODE 1  random window stored as a 3-bit size (0,1,3,7,15,31 clocks) instead of a 6-bit mask
//   MAP   1  three delay profiles, and a 2-bit choice of profile for each of the seven tags
//   L13   1  13-bit generator, seeded through address 0 of the table port
//   LATCH 1  profiles held in latches (tag choices stay in resettable flip-flops)
//   OFF   1  no delays at all: only the exact slots remain (area baseline)
//   FINE     pins (bit mask) that can also land half a clock early, on the falling edge
`default_nettype none
module overlay_slot #(parameter WCODE=0, MAP=0, L13=0, LATCH=0, parameter [15:0] FINE=0, parameter OFF=0) (
  input wire clk, rst, run, go, input wire [1:0] tid, ph, input wire [15:0] now, ir,
  input wire [3:0] pm, om, pv, ov,
  input wire ov_we, input wire [2:0] ov_tag, input wire [5:0] ov_base, ov_mask, input wire [15:0] seed,
  output wire [15:0] po, oe, output reg clash);
  integer i,k; genvar g;
  // ---- tag of the instruction in the execute stage
  wire [2:0] tag = ir[15:12]==4'd0 ? ir[11:9] : ir[15:12]==4'd1 ? ir[6:4] : 3'd0;
  // ---- random bits
  wire [5:0] rnd;
  generate if (L13) begin: r13
    reg [12:0] lf;                                   // period 8191 is prime
    always @(posedge clk)
      if (run) lf <= {1'b0,lf[12:1]} ^ (lf[0] ? 13'h1C80 : 13'd0);
      else if (ov_we && ov_tag==0) lf <= {1'b1,ov_base,ov_mask};
    assign rnd = {1'b0,lf[12],lf[9],lf[6],lf[3],lf[0]};
  end else begin: r16
    reg [15:0] lf;
    always @(posedge clk) lf <= (rst || !run) ? (seed==0 ? 16'h1 : seed) : {1'b0,lf[15:1]} ^ (lf[0] ? 16'hB400 : 16'd0);
    assign rnd = {lf[15],lf[12],lf[9],lf[6],lf[3],lf[0]};
  end endgenerate
  // ---- delay table
  localparam EW = WCODE ? (FINE!=0 ? 10 : 9) : 12, NE = MAP ? 3 : 7;
  wire [EW-1:0] din = WCODE ? {ov_mask[3:0],ov_base} : {ov_mask,ov_base};   // base in the low six bits
  wire [EW*(NE+1)-1:0] ent; assign ent[EW-1:0] = 0;
  generate for (g=1; g<=NE; g=g+1) begin: e
    reg [EW-1:0] q; assign ent[EW*g +: EW] = q;
    if (LATCH) begin: l                              // open while clk is low, in the clock after the write
      reg en; reg [EW-1:0] d;
      always @(posedge clk) en <= ov_we && ov_tag==g;
      wire le = en & ~clk;
      always @* if (le) q = hold;
    end else always @(posedge clk) if (rst) q<=0; else if (ov_we && ov_tag==g) q<=din;
  end endgenerate
  reg [EW-1:0] hold; generate if (LATCH) always @(posedge clk) if (ov_we) hold <= din; endgenerate
  wire [2:0] sel;
  generate if (MAP) begin: mp                        // address 4: tags 1-6, address 5: tag 7
    reg [13:0] map; wire [15:0] m8 = {map,2'b00};
    always @(posedge clk) if (rst) map<=0; else if (ov_we && ov_tag==4) map[11:0]<={ov_mask,ov_base};
                          else if (ov_we && ov_tag==5) map[13:12]<=ov_base[1:0];
    assign sel = {1'b0, m8[{tag,1'b0} +: 2]};
  end else assign sel = tag; endgenerate
  wire [EW-1:0] en_ = ent[EW*sel +: EW];
  wire [5:0] base = en_[5:0];
  wire [2:0] wc = en_[8:6];
  wire [5:0] mask = WCODE ? {1'b0, wc>4, wc>3, wc>2, wc>1, wc>0} : en_[EW-1 -: 6];
  wire half = (FINE!=0) && en_[EW-1];
  wire slow = OFF ? 1'b0 : sel!=0;
  // ---- landing time: now + 1 + phase + base + random
  wire [6:0] when_ = now[6:0] + {1'b0,base} + {1'b0,rnd & mask} + {5'd0,ph} + 7'd1;
  // ---- the write itself: an instruction writes values or enables, never both
  wire o = |om; wire [3:0] m = go ? (pm|om) : 4'd0; wire [3:0] x = o ? ov : pv;
  reg [3:0] fm[0:3], fx[0:3], sm[0:3], sx[0:3]; reg [1:0] fp[0:3]; reg [6:0] st[0:3]; reg [3:0] fo, so, sh;
  reg [3:0] ff, sf, me, cut;
  always @* for (k=0;k<4;k=k+1) begin
    me[k]  = tid==k;
    ff[k]  = fp[k] == now[1:0]-k[1:0]-2'd1;
    cut[k] = me[k] && ((slow && |m) || |(m & sm[k])) && |sm[k] && st[k]!=now[6:0];
    sf[k]  = st[k]==now[6:0] || cut[k];
  end
  always @(posedge clk) begin
    if (rst) clash<=0; else if (|cut) clash<=1;
    for (k=0;k<4;k=k+1) begin
      if (rst) begin fm[k]<=0; sm[k]<=0; end
      else begin
        if (sf[k]) sm[k]<=0;
        if (me[k]) begin
          fm[k] <= slow ? 4'd0 : m; fx[k]<=x; fo[k]<=o; fp[k]<=ph;
          if (slow && |m) begin sm[k]<=m; sx[k]<=x; so[k]<=o; st[k]<=when_; sh[k]<=half; end
        end
      end
    end
  end
  // ---- pins. a[] moves on the rising edge, b[] on the falling edge, the pin is a^b, so each pin
  //      change is one flip-flop changing and the output cannot glitch.
  reg [31:0] a; wire [31:0] b;                       // {oe, po}
  reg [31:0] wm, wx, hm;                             // write mask, value, half-clock mask
  always @* begin
    wm=0; wx=0; hm=0;
    for (k=0;k<4;k=k+1) for (i=0;i<4;i=i+1) begin
      if (ff[k] && fm[k][i]) begin wm[16*fo[k]+4*k+i]=1; wx[16*fo[k]+4*k+i]=fx[k][i]; end
      if (sf[k] && sm[k][i]) begin
        if (sh[k] && !cut[k] && FINE[4*k+i]) hm[16*so[k]+4*k+i]=1; else wm[16*so[k]+4*k+i]=1;
        wx[16*so[k]+4*k+i]=sx[k][i]; end
    end
  end
  always @(posedge clk) if (rst) a<=32'h0000ffff; else a <= (a&~wm) | ((wx^b)&wm);
  generate for (g=0; g<32; g=g+1) begin: h
    if (FINE[g%16]) begin: y reg q; assign b[g]=q;
      always @(negedge clk) if (rst) q<=0; else if (hm[g]) q <= wx[g]^a[g];
    end else assign b[g]=1'b0;
  end endgenerate
  assign {oe,po} = a^b;
`ifdef FORMAL
`include "formal/props.vh"
`endif
endmodule
`default_nettype wire
