// AURA core: one execute stage, four thread states rotating in a ring.
// R3 sends pc to memory, R0 receives the word into a register, R1 decodes early (deadline sums, event choice), R2 executes.
// A thread still has one instruction in flight and one slot every four clocks; only the work per stage has moved.
// Sub-slot timing: pin writes land 0..3 clocks after the slot, pin reads come from a 4-sample
// history, and WEV anchors T to the edge itself. All pin writes go through the timing overlay.
// PADSYNC=1: the first synchroniser stage is outside, at the pads.
`default_nettype none
module aura_core #(parameter AW=9, GAP=1, PADSYNC=0, EXT=1, XE=4) (     // XE: shift engines. 0 none, 1 shared, 4 one per thread
  input wire ov_we, input wire [2:0] ov_addr, input wire [5:0] ov_base, ov_mask,
  output wire ov_clash,
  input wire clk, rst, run,
  input wire iwe, input wire [AW-1:0] iwa, input wire [15:0] iwd,
  input wire [15:0] pin_in, output wire [15:0] po, oe,
  input wire [31:0] txd, input wire [3:0] txv, output reg [3:0] txp,
  output wire [31:0] rxd, output reg [3:0] rxp, input wire [3:0] rxr,
  output reg [15:0] now);
  localparam SW = AW+16+24+2;
  wire [15:0] s, rise, fall;
  pinsync #(.PADSYNC(PADSYNC)) ps(clk, pin_in, s, rise, fall);
  always @(posedge clk) if (rst) now <= 0; else now <= now + 1'b1;
  reg [SW-1:0] r0,r1,r2,r3; reg [1:0] tid; reg [3:0] live; // tid = thread now in R2
  wire [1:0] tn = tid + 2'd1;   // thread now in R1; explicit 2-bit wrap (8*(tid+1) would widen)
  wire [15:0] mq; reg [15:0] ird, ir;                       // memory output, then one register right behind it, then the execute stage
  imem #(AW) im(clk, iwe, iwa, iwd, r3[SW-1 -: AW], mq);
  always @(posedge clk) ird <= mq;
  // R1: deadline of a WDL and the clocks still to go when it executes, one clock from now
  wire [15:0] t1 = r1[SW-AW-1 -: 16], tg1 = t1 + {4'b0,ird[11:0]}, lf1 = tg1 - now - 1'b1;
  reg [15:0] tgt; reg [1:0] lft; reg late, due;
  always @(posedge clk) begin tgt <= tg1; lft <= lf1[1:0]; late <= lf1[15]; due <= lf1[15] || lf1[15:2]==0; end
  reg [11:0] pend [0:3]; reg [11:0] evp; reg [7:0] txq; reg txvq, rxrq; reg [15:0] hist [0:3]; reg [3:0] pinq;
  wire [AW-1:0] pc,npc; wire [15:0] t,nt; wire [7:0] x,osr,isr,nx,no,ni; wire [1:0] ph,nph;
  assign {pc,t,x,osr,isr,ph} = r2;
  wire [3:0] pm,om,pv,ov,rs; wire pop,push,xgo,xtk; wire [11:0] ec;
  // edge age for the selected pin event 
  reg [3:0] eh; wire [1:0] age; reg [15:0] rh [0:3]; reg [15:0] fh [0:3];
  wire [3:0] ridx = {tn, ird[1:0]};
  integer k, h;
  always @(posedge clk) begin
    rh[0]<=rise; fh[0]<=fall; for (h=1;h<4;h=h+1) begin rh[h]<=rh[h-1]; fh[h]<=fh[h-1]; end
    eh <= ird[3] ? 4'd0 : ird[2] ? {fh[3][ridx],fh[2][ridx],fh[1][ridx],fh[0][ridx]}
                                 : {rh[3][ridx],rh[2][ridx],rh[1][ridx],rh[0][ridx]};
  end
  assign age = eh[0]?2'd0 : eh[1]?2'd1 : eh[2]?2'd2 : eh[3]?2'd3 : 2'd0;
  aura_exec #(.PW(AW),.PHASE(1),.GAP(GAP),.XE(XE!=0)) ex(.ir(ir),.pc(pc),.t(t),.tgt(tgt),.left(lft),.late(late),.due(due),.x(x),.osr(osr),.isr(isr),.ph(ph),.now(now),
    .pin(pinq),.evp(evp),.age(age),.txd(txq),.txv(txvq),.rxr(rxrq),.xfree(xfq),.xrv(xrq),.xq(xbq),
    .n_pc(npc),.n_t(nt),.n_x(nx),.n_osr(no),.n_isr(ni),.n_ph(nph),.po_m(pm),.oe_m(om),.po_v(pv),.oe_v(ov),
    .pop(pop),.push(push),.xgo(xgo),.xtk(xtk),.evclr(ec),.raise(rs));
  // sample history runs during reset too, so the first IN never reads junk
  integer q; always @(posedge clk) begin hist[0]<=s; for (q=1;q<4;q=q+1) hist[q]<=hist[q-1]; end
  wire go = live[tid];
  reg [7:0] rxh [0:3]; assign rxd = {rxh[3],rxh[2],rxh[1],rxh[0]};
  wire [3:0] flags = go ? rs : 4'd0;
  // ---- shift engines. Their pin writes do not pass the overlay: a tag cannot delay them
  wire [15:0] em,xw; wire xfq,xrq; wire [7:0] xbq;
  generate if (XE!=0) begin: sh
    wire [3:0] xf,xv; wire [31:0] xd; reg f,v; reg [7:0] d;
    aura_xfer #(.N(XE),.LAG(PADSYNC?4:3)) xfer(.clk(clk),.rst(rst),.start(go&&xgo),.take(go&&xtk),.tid(tid),.ph(ph),.cfg(ir[10:0]),.d(osr),
      .s(s),.po(po),.free(xf),.rv(xv),.rq(xd),.em(em),.ex(xw));
    always @(posedge clk) begin f<=xf[tn]; v<=xv[tn]; d<=xd[8*tn+:8]; end
    assign xfq = XE==1 ? f && xf[tid] : f; assign xrq = v; assign xbq = d;      // shared engine: another thread may have taken it one clock ago
  end else begin: nosh assign em=0; assign xw=0; assign xfq=0; assign xrq=0; assign xbq=0; end endgenerate
  aura_overlay #(.EXT(EXT)) ovl(.clk(clk),.rst(rst),.run(run),.go(go),.tid(tid),.ph(ph),.now(now),.ir(ir),
    .pm(pm),.om(om),.pv(pv),.ov(ov),.ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),.em(em),.ex(xw),
    .po(po),.oe(oe),.clash(ov_clash));
  wire [1:0] hsel = 2'd3 - r1[1:0];
  always @(posedge clk) if (rst) begin
      tid<=0; live<=0; txp<=0; rxp<=0;
      // thread k occupies the ring slot that reaches R2 when tid==k
      r2 <= {2'd0,{(AW-2){1'b0}},42'd0}; r1 <= {2'd1,{(AW-2){1'b0}},42'd0};
      r0 <= {2'd2,{(AW-2){1'b0}},42'd0}; r3 <= {2'd3,{(AW-2){1'b0}},42'd0};
      for (k=0;k<4;k=k+1) begin pend[k]<=0; rxh[k]<=0; end
    end else begin
      tid <= tid + 1'b1; r0<=r3; r1<=r0; r2<=r1;
      ir <= ird;
      evp <= pend[tn]; txq <= txd[8*tn+:8]; txvq <= txv[tn]; rxrq <= rxr[tn];
      pinq <= hist[hsel][4*tn+:4];
      r3 <= go ? {npc,nt,nx,no,ni,nph} : r2;
      if (tid==2'd3 || !run) live <= {4{run}};
      txp <= 0; rxp <= 0;
      if (go) begin txp[tid]<=pop; rxp[tid]<=push; if (push) rxh[tid]<=isr; end
      for (k=0;k<4;k=k+1) begin
        pend[k] <= (pend[k] & ~((go && tid==k[1:0]) ? ec : 12'd0)) | {flags, fall[4*k+:4], rise[4*k+:4]};
      end
    end
endmodule
`default_nettype wire
