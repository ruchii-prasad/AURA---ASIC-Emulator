// One execute stage, four thread states rotating in a ring.
// R0 sends pc to memory, R1 receives the instruction, R2 executes, R3 closes the loop.
// PHASE=1 adds sub-slot timing: pin writes are delayed 0..3 clocks, pin reads
// come from a 4-sample history, and WEV anchors T to the edge itself.
`default_nettype none
// OVERLAY=1 adds the timing overlay: every SETP/OUT carries a 3-bit tag, and a small table
// holds a delay for each tag. The delay moves that edge only. It never touches the deadline
// register, so every untagged edge stays on its clock.
// GAP=1 lets WEV (bit 4) report how long after the last deadline the edge arrived.
module aura_core #(parameter PHASE=1, AW=9, OVERLAY=0, GAP=0) (
  input wire ov_we, input wire [2:0] ov_tag, input wire [5:0] ov_base, ov_mask, input wire [15:0] seed,
  output wire ov_clash,
  input wire clk, rst, run,
  input wire iwe, input wire [AW-1:0] iwa, input wire [15:0] iwd,
  input wire [15:0] pin_in, output wire [15:0] po, oe,
  input wire [31:0] txd, input wire [3:0] txv, output reg [3:0] txp,
  output wire [31:0] rxd, output reg [3:0] rxp, input wire [3:0] rxr,
  output reg [15:0] now);
  localparam SW = AW+16+24+2;
  wire [15:0] s, rise, fall;
  pinsync ps(clk, pin_in, s, rise, fall);
  always @(posedge clk) if (rst) now <= 0; else now <= now + 1'b1;
  reg [SW-1:0] r0,r1,r2,r3; reg [1:0] tid; reg [3:0] live; // tid = thread now in R2
  wire [1:0] tn = tid + 2'd1;   // thread now in R1; explicit 2-bit wrap (8*(tid+1) would widen)
  wire [15:0] ird; reg [15:0] ir;
  imem #(AW) im(clk, iwe, iwa, iwd, r0[SW-1 -: AW], ird);
  reg [11:0] pend [0:3]; reg [11:0] evp; reg [7:0] txq; reg txvq, rxrq; reg [15:0] hist [0:3]; reg [3:0] pinq;
  wire [AW-1:0] pc,npc; wire [15:0] t,nt; wire [7:0] x,osr,isr,nx,no,ni; wire [1:0] ph,nph;
  assign {pc,t,x,osr,isr,ph} = r2;
  wire [3:0] pm,om,pv,ov,rs; wire pop,push; wire [11:0] ec;
  // edge age for the selected pin event (PHASE only)
  reg [3:0] eh; wire [1:0] age; reg [15:0] rh [0:3]; reg [15:0] fh [0:3];
  wire [3:0] ridx = {tn, ird[1:0]};
  integer k;
  generate if (PHASE) begin: gp
    always @(posedge clk) begin
      rh[0]<=rise; fh[0]<=fall; for (k=1;k<4;k=k+1) begin rh[k]<=rh[k-1]; fh[k]<=fh[k-1]; end
      eh <= ird[3] ? 4'd0 : ird[2] ? {fh[3][ridx],fh[2][ridx],fh[1][ridx],fh[0][ridx]}
                                   : {rh[3][ridx],rh[2][ridx],rh[1][ridx],rh[0][ridx]};
    end
    assign age = eh[0]?2'd0 : eh[1]?2'd1 : eh[2]?2'd2 : eh[3]?2'd3 : 2'd0;
  end else assign age = 0; endgenerate
  aura_exec #(.PW(AW),.PHASE(PHASE),.GAP(GAP)) ex(.ir(ir),.pc(pc),.t(t),.x(x),.osr(osr),.isr(isr),.ph(ph),.now(now),
    .pin(pinq),.evp(evp),.age(age),.txd(txq),.txv(txvq),.rxr(rxrq),
    .n_pc(npc),.n_t(nt),.n_x(nx),.n_osr(no),.n_isr(ni),.n_ph(nph),.po_m(pm),.oe_m(om),.po_v(pv),.oe_v(ov),
    .pop(pop),.push(push),.evclr(ec),.raise(rs));
  // sample history runs during reset too, so the first IN never reads junk
  integer q; always @(posedge clk) begin hist[0]<=s; for (q=1;q<4;q=q+1) hist[q]<=hist[q-1]; end
  wire go = live[tid];
  reg [7:0] rxh [0:3]; assign rxd = {rxh[3],rxh[2],rxh[1],rxh[0]};
  wire [3:0] flags = go ? rs : 4'd0;
  // timing overlay. OVERLAY selects a version, see README; 0 = none
  wire [15:0] vpo, voe; wire vcl; reg [15:0] bpo, boe;
  generate if (OVERLAY>=1 && OVERLAY<=3) begin: go_p
    overlay_perpin #(.STYLE(OVERLAY)) ovl(.clk(clk),.rst(rst),.run(run),.go(go),.tid(tid),.ph(ph),.now(now),.ird(ird),
      .pm(pm),.om(om),.pv(pv),.ov(ov),.ov_we(ov_we),.ov_tag(ov_tag),.ov_base(ov_base),.ov_mask(ov_mask),.seed(seed),
      .po(vpo),.oe(voe),.clash(vcl));
  end else if (OVERLAY>=4) begin: go_s
    overlay_slot #(.WCODE(OVERLAY>=5),.MAP(OVERLAY>=6),.L13(OVERLAY>=7),.LATCH(OVERLAY==8),.OFF(OVERLAY==11),
      .FINE(OVERLAY==9 ? 16'hFFFF : OVERLAY==10 ? 16'h2222 : 16'h0)) ovl(.clk(clk),.rst(rst),.run(run),.go(go),.tid(tid),.ph(ph),.now(now),.ir(ir),
      .pm(pm),.om(om),.pv(pv),.ov(ov),.ov_we(ov_we),.ov_tag(ov_tag),.ov_base(ov_base),.ov_mask(ov_mask),.seed(seed),
      .po(vpo),.oe(voe),.clash(vcl));
  end else begin: no_v assign vpo=0; assign voe=0; assign vcl=0; end endgenerate
  assign po = OVERLAY ? vpo : bpo; assign oe = OVERLAY ? voe : boe; assign ov_clash = vcl;
  // deferred pin write, one per thread
  reg [3:0] dpm[0:3], dom[0:3], dpv[0:3], dov[0:3]; reg [1:0] dc[0:3]; reg [3:0] dv;
  wire [1:0] hsel = 2'd3 - r1[1:0];
  always @(posedge clk) if (rst) begin
      tid<=0; live<=0; txp<=0; rxp<=0; bpo<=16'hffff; boe<=0; dv<=0;
      // thread k occupies the ring slot that reaches R2 when tid==k
      r2 <= {2'd0,{(AW-2){1'b0}},42'd0}; r1 <= {2'd1,{(AW-2){1'b0}},42'd0};
      r0 <= {2'd2,{(AW-2){1'b0}},42'd0}; r3 <= {2'd3,{(AW-2){1'b0}},42'd0};
      for (k=0;k<4;k=k+1) begin pend[k]<=0; rxh[k]<=0; end
    end else begin
      tid <= tid + 1'b1; r0<=r3; r1<=r0; r2<=r1;
      ir <= ird;
      evp <= pend[tn]; txq <= txd[8*tn+:8]; txvq <= txv[tn]; rxrq <= rxr[tn];
      pinq <= PHASE ? hist[hsel][4*tn+:4] : s[4*tn+:4];
      r3 <= go ? {npc,nt,nx,no,ni,nph} : r2;
      if (tid==2'd3 || !run) live <= {4{run}};
      txp <= 0; rxp <= 0;
      if (go) begin txp[tid]<=pop; rxp[tid]<=push; if (push) rxh[tid]<=isr; end
      for (k=0;k<4;k=k+1) begin
        pend[k] <= (pend[k] & ~((go && tid==k) ? ec : 12'd0)) | {flags, fall[4*k+:4], rise[4*k+:4]};
        if (OVERLAY) begin end else if (PHASE) begin
          if (go && tid==k) begin dpm[k]<=pm; dom[k]<=om; dpv[k]<=pv; dov[k]<=ov; dc[k]<=ph; dv[k]<=1; end
          else begin dc[k]<=dc[k]-1'b1; if (dc[k]==0) dv[k]<=0; end
          if (dv[k] && dc[k]==0) begin
            bpo[4*k+:4] <= (bpo[4*k+:4]&~dpm[k])|(dpv[k]&dpm[k]);
            boe[4*k+:4] <= (boe[4*k+:4]&~dom[k])|(dov[k]&dom[k]); end
        end else if (go && tid==k) begin
            bpo[4*k+:4] <= (bpo[4*k+:4]&~pm)|(pv&pm); boe[4*k+:4] <= (boe[4*k+:4]&~om)|(ov&om); end
      end
    end
endmodule
`default_nettype wire
