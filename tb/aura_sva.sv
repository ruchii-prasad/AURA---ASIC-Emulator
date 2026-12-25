// Assertions and functional coverage, attached to every aura_core and aura_fifo without touching the RTL.
// run.py ... --sva builds with them. cov_report.py adds up the coverage of all runs.
module core_sva (input clk, rst, run, input [3:0] live, input [1:0] tid, input [15:0] ir, now, t, input [1:0] ph, age, input [11:0] evp, input txvq, rxrq,
  input [3:0] txp, rxp, txv, rxr, input [3:0] eh, input [7:0] x, input iwe, input [2:0] tag, input [1:0] sel, input slow, wr, input [3:0] cut, input [2:0] wc, input [5:0] base, input clash, input ovw);
  default clocking @(posedge clk); endclocking
  default disable iff (rst || $isunknown(rst));
  wire go = live[tid]; wire [3:0] op = ir[15:12]; wire [15:0] left = t + {4'd0,ir[11:0]} - now;
  a_turn:    assert property (tid == now[1:0]);
  a_pop:     assert property (txp != 0 |-> $onehot(txp) && $past(go) && $past(op)==9 && $past(txvq));
  a_push:    assert property (rxp != 0 |-> $onehot(rxp) && $past(go) && $past(op)==10 && $past(rxrq));
  a_lock:    assert property (!(iwe && |live));
  a_stop:    assert property (!run |=> live==0);
  a_together:assert property (live==0 || live==4'hF);
  a_flag:    assert property (|cut |=> clash);
  // functional bins, counted by hand because the tool merges the copies made by generate loops
  integer n[0:319]; integer i,j,f; string nm[0:319]; initial for (i=0;i<320;i=i+1) begin n[i]=0; nm[i]=""; end
  reg lv; reg [3:0] sl; always @(posedge clk) begin lv <= rst ? 1'b0 : (lv || &live); end
  reg named=0;                                             // building the names every clock would make the run several times slower
  `define B(k,name,c) begin if (!named) nm[k]=name; if (c) n[k]=n[k]+1; end
  always @(posedge clk) if (!rst) begin
    for (i=0;i<4;i=i+1) begin
      for (j=0;j<16;j=j+1) `B(16*i+j, $sformatf("op%0d_thread%0d",j,i), go && tid==i && op==j)
      for (j=0;j<12;j=j+1) `B(64+12*i+j, $sformatf("event%0d_taken_thread%0d",j,i), go && tid==i && op==4 && ir[3:0]==j && evp[j])
      for (j=0;j<4;j=j+1) begin
        `B(112+4*i+j, $sformatf("write_phase%0d_thread%0d",j,i), wr && tid==i && ph==j)
        `B(128+4*i+j, $sformatf("delayed_write_phase%0d_thread%0d",j,i), wr && slow && tid==i && ph==j) end
      `B(144+i, $sformatf("pull_waits_thread%0d",i), go && tid==i && op==9 && !txvq)  `B(148+i, $sformatf("push_waits_thread%0d",i), go && tid==i && op==10 && !rxrq)
      `B(152+i, $sformatf("delay_cut_thread%0d",i), cut[i])
      `B(156+i, $sformatf("edge_age%0d",i), go && op==4 && !ir[3] && evp[ir[3:0]] && eh!=0 && age==i)  `B(160+i, $sformatf("due_in%0d",i), go && op==3 && left==i)  `B(164+i, $sformatf("profile%0d",i), wr && sel==i)
    end
    for (j=1;j<8;j=j+1) begin `B(168+j, $sformatf("tag%0d_delayed",j), wr && slow && tag==j) `B(176+j, $sformatf("tag%0d_exact",j), wr && !slow && tag==j) end
    for (j=0;j<8;j=j+1) `B(184+j, $sformatf("window%0d",j), wr && slow && wc==j)
    `B(192,"edge_older_than_history", go && op==4 && !ir[3] && evp[ir[3:0]] && eh==0)   `B(193,"two_edges_one_event", go && op==4 && !ir[3] && evp[ir[3:0]] && (eh & (eh-4'd1))!=0)
    `B(194,"deadline_late", go && op==3 && left[15])                                    `B(195,"deadline_wrapped", go && op==3 && !left[15] && left>16'd4095)
    `B(196,"djnz_from_zero", go && op==6 && x==0)  `B(197,"clock_count_wraps", go && now==16'hFFFC)  `B(198,"base_63", wr && slow && base==63)  `B(199,"base_0", wr && slow && base==0)
    `B(200,"stopped_while_running", &live && !run)  `B(201,"restarted_without_reset", lv && live==0 && run)  `B(202,"stopped_in_a_wait", &live && !run && (op==3||op==4))
    `B(203,"program_written_after_stop", lv && iwe)  `B(204,"table_written_while_running", &live && ovw)  `B(205,"gap_over_255_thread_any", go && op==4 && ir[4] && evp[ir[3:0]] && (now-t)>255)
  end
  always @(posedge clk) if (!rst) named<=1;
  final begin f=$fopen("cov_bins.txt","w"); for (i=0;i<320;i=i+1) if (nm[i]!="") $fwrite(f,"%s %0d\n",nm[i],n[i]); $fclose(f); end
endmodule
module fifo_sva (input clk, rst, push, pop, full, empty, input [2:0] level);
  default clocking @(posedge clk); endclocking
  default disable iff (rst || $isunknown(rst));
  a_level: assert property (level<=4); a_no_underflow: assert property (!(pop && empty));
  c_full: cover property (full); c_push_full: cover property (push && full); c_push_pop_full: cover property (push && pop && full); c_push_pop_one: cover property (push && pop && level==1); c_push_empty: cover property (push && empty);
endmodule
bind aura_core core_sva sva_(.clk(clk),.rst(rst),.run(run),.live(live),.tid(tid),.ir(ir),.now(now),.t(t),.ph(ph),.age(age),.evp(evp),.txvq(txvq),.rxrq(rxrq),.txp(txp),.rxp(rxp),.txv(txv),.rxr(rxr),.eh(eh),.x(x),.iwe(iwe),
  .tag(ovl.tag),.sel(ovl.sel),.slow(ovl.slow),.wr(ovl.wr),.cut(ovl.cut),.wc(ovl.wc),.base(ovl.base),.clash(ov_clash),.ovw(ov_we));
bind aura_fifo fifo_sva sva_(.clk(clk),.rst(rst),.push(push),.pop(pop),.full(full),.empty(empty),.level(level));
