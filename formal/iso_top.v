`ifndef XE
`define XE 4
`endif
// Non-interference: two cores. Thread K sees the same program, pins and queues in both. The other three threads run ANY programs, different in each copy.
// Shared by design and therefore held equal or off: reset, run, the delay table (host only), flags raised by other threads, the two experiment modes.
module iso(input clk, rst, run, input ov_we, input [2:0] ov_addr, input [5:0] ov_base, ov_mask, input [15:0] pa, pb, input [31:0] da, db, input [3:0] va, vb, ra, rb, input [15:0] ia, ib, input [1:0] Kin);
  reg [1:0] K; always @(posedge clk) K<=K;
  wire [15:0] poa,pob,oea,oeb,na,nb; wire [3:0] txa,txb,rxa,rxb; wire [31:0] rda,rdb; wire ca,cb; wire [`W-1:0] xa,xb;
  aura_core #(.PADSYNC(1),.XE(`XE)) a(.clk(clk),.rst(rst),.run(run),.iwe(1'b0),.iwa(9'd0),.iwd(ia),.ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),.pin_in(pa),.po(poa),.oe(oea),.txd(da),.txv(va),.txp(txa),.rxd(rda),.rxp(rxa),.rxr(ra),.now(na),.ov_clash(ca),.dbg(xa));
  aura_core #(.PADSYNC(1),.XE(`XE)) b(.clk(clk),.rst(rst),.run(run),.iwe(1'b0),.iwa(9'd0),.iwd(ib),.ov_we(ov_we),.ov_addr(ov_addr),.ov_base(ov_base),.ov_mask(ov_mask),.pin_in(pb),.po(pob),.oe(oeb),.txd(db),.txv(vb),.txp(txb),.rxd(rdb),.rxp(rxb),.rxr(rb),.now(nb),.ov_clash(cb),.dbg(xb));
  reg [3:0] c=0; wire ok = c[3]; always @(posedge clk) if (!ok) c<=c+1'b1;    // first reset lasts 8 clocks, so that the unreset input samples fill up
  // unpack
  wire [`WX-1:0] xoa,xob; wire [29:0] ya,yb;     // engines: 72 bits each; early sums and what the execute stage sees of the engines
  wire [71:0] ea_ = xoa[72*K +: 72], eb_ = xob[72*K +: 72];
  wire [50:0] r0a,r1a,r2a,r3a,r0b,r1b,r2b,r3b; wire [47:0] pda,pdb; wire [11:0] eva,evb; wire [7:0] tqa,tqb; wire tva,tvb,rqa,rqb; wire [3:0] pqa,pqb,eha,ehb,lva,lvb,fla,flb; wire [1:0] ta,tb; wire [15:0] ira,irb,ma,mb; wire [79:0] ha,hb;
  wire [31:0] rha,rhb; wire [12:0] lfa,lfb; wire [40:0] pra,prb; wire [15:0] fma,fmb,fxa,fxb,sma,smb,sxa,sxb; wire [7:0] fpa,fpb; wire [27:0] sta,stb; wire [3:0] foa,fob,soa,sob; wire [11:0] ea,eb; wire [15:0] sa,sb;
  assign {r0a,r1a,r2a,r3a,pda,eva,tqa,tva,rqa,pqa,eha,lva,fla,ta,ira,ma,ha,rha,lfa,pra,fma,fxa,sma,sxa,fpa,sta,foa,soa,ea,sa,xoa,ya}=xa;
  assign {r0b,r1b,r2b,r3b,pdb,evb,tqb,tvb,rqb,pqb,ehb,lvb,flb,tb,irb,mb,hb,rhb,lfb,prb,fmb,fxb,smb,sxb,fpb,stb,fob,sob,eb,sb,xob,yb}=xb;
  wire kR2 = ta==K, kR1 = ta==K-2'd1, kR0 = ta==K-2'd2, kR3 = ta==K-2'd3;   // where thread K is now
  integer h;
  always @* begin
    if (!ok) assume(rst); if (!ok) assume(lfa==lfb);           // the random generator has no reset: the host must load a seed
    // same outside world for thread K
    assume(pa[4*K+:4]==pb[4*K+:4]); assume(da[8*K+:8]==db[8*K+:8]); assume(va[K]==vb[K]); assume(ra[K]==rb[K]);
    if (kR1) assume(ma==mb);                                    // both memories hold the same program for thread K
    assume(!(ov_we && ov_addr==7 && (ov_mask[4]||ov_mask[5])));   // experiment modes off: they share one counter and one generator between threads
`ifndef LEAKFLAG
    if (ok && !kR2) assume(fla==flb);                           // flags are a broadcast by design
`endif
    if (ok) begin assert(lfa==lfb && ea[2:1]==0 && eb[2:1]==0); for (h=0;h<5;h=h+1) assert(ha[16*h+4*K+:4]==hb[16*h+4*K+:4]); assert(sa[4*K+:4]==sb[4*K+:4]); end      // not cleared by a reset, so they must agree during one too
`ifndef OUTONLY
    if (ok && !rst) begin                                       // thread K's engine: control bits always, contents while they count
      assert(ea_[71]==eb_[71] && ea_[50:49]==eb_[50:49] && ea_[46]==eb_[46] && ea_[23:9]==eb_[23:9] && ea_[0]==eb_[0]);   // pv, bz fr, fin, st sl rs, r
      if (ea_[71]) assert(ea_[70:51]==eb_[70:51]); if (ea_[50]) assert(ea_[48:24]==eb_[48:24]); if (ea_[46]) assert(ea_[47]==eb_[47]); if (ea_[0]) assert(ea_[8:1]==eb_[8:1]);
      assert(!ea_[49] || ea_[50]);
      if (kR2 && lva!=0) begin assert(ya[29:8]==yb[29:8]); if (ya[8]) assert(ya[7:0]==yb[7:0]); end
    end
`endif
    if (ok && (!rst)) begin
      assert(na==nb && ta==tb && ta==na[1:0] && lva==lvb && pra==prb);   // the write counter may differ, it is only used by single-edge mode
      if (kR0) assert(r0a==r0b); if (kR1) assert(r1a==r1b); if (kR2) assert(r2a==r2b); if (kR3) assert(r3a==r3b);      // PC, T, X, OSR, ISR, phase
      assert(pda[12*K+:12]==pdb[12*K+:12]);                    // events
      if (kR2 && lva!=0) begin assert(ira==irb); assert(eva==evb && tva==tvb && rqa==rqb && pqa==pqb && eha==ehb); if (tva) assert(tqa==tqb); end
      assert(fma[4*K+:4]==fmb[4*K+:4] && sma[4*K+:4]==smb[4*K+:4]); if (fma[4*K+:4]!=0) assert(fxa[4*K+:4]==fxb[4*K+:4] && fpa[2*K+:2]==fpb[2*K+:2] && foa[K]==fob[K]);
      if (sma[4*K+:4]!=0) assert(sxa[4*K+:4]==sxb[4*K+:4] && sta[7*K+:7]==stb[7*K+:7] && soa[K]==sob[K]);
      // what the outside world sees of thread K
      assert(poa[4*K+:4]==pob[4*K+:4]); assert(oea[4*K+:4]==oeb[4*K+:4]); assert(txa[K]==txb[K] && rxa[K]==rxb[K]); assert(rda[8*K+:8]==rdb[8*K+:8]);
    end end
endmodule
