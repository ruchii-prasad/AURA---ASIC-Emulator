reg okd=0; reg lost=0, seen=0; reg [11:0] lv0; reg [3:0] pu0, po0; reg q0=1; integer dj; reg now_lost;
// one clock after a push: the level tells whether the queue took the byte
always @* begin now_lost=0; for (dj=0;dj<4;dj=dj+1) if (pu0[dj] && tx_level[3*dj+:3] != lv0[3*dj+:3] + 3'd1 - {2'd0,po0[dj] && lv0[3*dj+:3]!=0}) now_lost=1; end
always @(posedge clk) begin okd<=1; pu0<=tx_push; po0<=txp; lv0<=tx_level; q0<=cr;
  if (rst || crst) lost<=0; else lost <= lost || (now_lost && !q0); end
always @* begin if (!okd) assume(rst && cr && crst);
  if (okd && !cr && !q0) assert(dropo == (lost || now_lost));
  if (okd && (cr || q0)) assert(!dropo || !crst); end
