// One arbitrary pin register J (0-15 = value bits, 16-31 = enable bits) is followed.
// lv = last value written to it by firmware, prv = the one before. Tables, seeds, tags,
// phases and instruction order are all free, so a proof covers every program and every table.
reg [4:0] J; always @(posedge clk) J <= J;
wire [1:0] jk = J[3:2], ji = J[1:0]; wire jo = J[4];
wire pin = jo ? oe[J[3:0]] : po[J[3:0]];
wire hitw = tid==jk && m[ji] && o==jo;
reg lv, prv, un; reg [2:0] age; reg [1:0] lph; reg started=0;
always @(posedge clk) begin
  started <= 1;
  if (rst) begin lv<=!jo; prv<=!jo; un<=1; age<=7; lph<=0; end
  else if (hitw) begin prv<=lv; lv<=x[ji]; un<=!slow; age<=0; lph<=ph; end
  else if (age!=7) age<=age+1'b1;
end
// V2: a shift engine may write value bits at any time. `ew`: its value, not the program's, is on the pin. This lasts until the program's next write lands.
wire ehit = !jo && em[J[3:0]]; reg ew, ehq, exq;
wire spend = sm[jk][ji] && so[jk]==jo, fpend = fm[jk][ji] && fo[jk]==jo;
always @* begin if (!started) assume(rst); assume(tid == now[1:0]); assume(!(|pm && |om)); end
always @(posedge clk) begin
  ehq <= !rst && ehit; exq <= ex[J[3:0]];
  ew <= !rst && (ehit || (ew && !((un && age==lph) || (spend && sf[jk]))));
end
// delay contract of a tagged write: full-width reference, no wrap
reg [7:0] want, el, lo, hi; reg wcut;
always @(posedge clk) begin
  wcut <= !rst && |cut;
  if (rst) begin want<=0; el<=0; lo<=0; hi<=0; end
  else if (hitw) begin want <= base + (rnd & mask) + ph; lo <= base + ph; hi <= base + mask + ph; el<=0; end
  else if (spend) el <= el + 1'b1;
end
reg q=0; always @(posedge clk) q <= started || rst;
always @* if (q) begin
`ifndef BREAK
  // untagged write: old value up to its landing clock, new value from then on, whatever the overlay does
  if (un && !ew) assert(pin == (age<=lph ? prv : lv));
`else
  if (un && !ew) assert(pin == (age<=lph+1 ? prv : lv));           // deliberately wrong by one clock
`endif
  // tagged write: either still waiting with the old value on the pin, or landed. Never lost.
  if (!un) assert(spend ? ((ew || pin==prv) && sx[jk][ji]==lv) : (ew || pin==lv));
  // the engine wins when both write in one clock, and never touches an enable
  if (ehq) assert(pin==exq); if (jo) assert(!ew);
  // tagged write: lands exactly want clocks after an undelayed one would at phase 0, inside its window, unless cut short
  if (spend) begin
    assert(st[jk] - now[6:0] == want[6:0] - el[6:0]);
    assert(el <= want);
    if (sf[jk] && !cut[jk]) assert(el == want);
    if (el == want) assert(sf[jk]);
  end
  assert(lo <= want && want <= hi && hi <= 97);
  // every shortened delay raises the flag
  if (wcut) assert(clash);
  // facts the induction needs
  assert(!(un && spend));
  if (fpend) assert(un && age<=3 && fx[jk][ji]==lv && fp[jk]==lph);
  if (un && age<=lph) assert(fpend);
  if (age<=3) assert(now[1:0] == jk + 2'd1 + age[1:0]);
end
// single-edge mode: exactly write number N after arming is delayed; other profiles and untagged writes are never affected
reg [8:0] idx; reg [7:0] tgt; reg armed;
always @(posedge clk)
  if (rst) begin idx<=0; tgt<=0; armed<=0; end
  else if (ov_we && ov_addr==7) begin idx<=0; tgt<={ov_mask[1:0],ov_base}; armed<=1; end
  else if (wr && sel==2'd1 && idx!=9'h1FF) idx<=idx+1'b1;
always @* if (q) begin
  assert(ext.n == (armed && idx<={1'b0,tgt} ? {1'b0,tgt}-idx : 9'h1FF));
  assert(!ext.one || armed);
  if (sel==0) assert(!slow);
  if (sel>1 || (sel==1 && !ext.one)) assert(slow);
  if (sel==1 && ext.one) assert(slow == (idx=={1'b0,tgt}));
end
