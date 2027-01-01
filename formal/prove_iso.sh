#!/bin/bash
# prove_iso.sh [rtl folder]   one thread cannot be changed by the other three, for any programs. Then leaks are planted; each must be found.
# V2: with one engine per thread (XE=4) this still holds. With one shared engine (XE=1) it does not, and the solver shows how.
Y=${YOSYS:-yowasp-yosys}; R=${1:-rtl}; B=build/iso; mkdir -p $B; bad=0
cat > $B/imem.v <<'E'
module imem #(parameter AW=9)(input clk,we,input [AW-1:0] wa,input [15:0] wd,input [AW-1:0] ra,output [15:0] rd); assign rd=wd; endmodule
E
# add one debug port that shows the registers. Nothing else changes.
sed -e 's/  output reg \[15:0\] now);/  output reg [15:0] now, output wire [`W-1:0] dbg);\n  wire [`WO-1:0] od;/' -e 's/\.clash(ov_clash));/.clash(ov_clash),.od(od));\n  wire [`WX-1:0] xo;\n  assign dbg = {r0,r1,r2,r3,pend[3],pend[2],pend[1],pend[0],evp,txq,txvq,rxrq,pinq,eh,live,flags,tid,ir,ird,HISTX,rxh[3],rxh[2],rxh[1],rxh[0],od,s,xo,tgt,lft,late,due,xfq,xrq,xbq};/' $R/aura_core.v | sed 's/\.em(em),\.ex(xw));$/.em(em),.ex(xw),.od(xo));/; s/HISTX/hist[4],hist[3],hist[2],hist[1],hist[0]/' > $B/core.v
sed -e 's/output reg clash);/output reg clash, output wire [`WO-1:0] od);/' -e 's/^`ifdef FORMAL/assign od = {lf,prof[1],prof[2],prof[3],map,fm[3],fm[2],fm[1],fm[0],fx[3],fx[2],fx[1],fx[0],sm[3],sm[2],sm[1],sm[0],sx[3],sx[2],sx[1],sx[0],fp[3],fp[2],fp[1],fp[0],st[3],st[2],st[1],st[0],fo,so,ext.n,ext.one,ext.dm,1'"'"'b0};\n`ifdef NEVER/' $R/aura_overlay.v > $B/ovl.v
sed -e 's/output wire \[15:0\] em, ex);/output wire [15:0] em, ex, output wire [`WX-1:0] od);/' -e 's/^    \/\/ ---- pins$/    assign od[72*g +: 72] = {pv,pw,pc,pd,bz,fr,half,idle,fin,vr,fm,nb,h,hc,sh,st,sl,rs,rb,r};/' -e 's/^  end endgenerate$/  end if (N==1) assign od[287:72]=0; endgenerate/' $R/aura_xfer.v > $B/xfer.v
grep -q 'assign od\[72' $B/xfer.v && grep -q 'od(xo)' $B/core.v && grep -q 'od(od)' $B/core.v && grep -q 'assign od' $B/ovl.v || { echo "SCRIPT ERROR: debug port not added"; exit 1; }
WO=$((13+41+64+8+28+8+12)); WX=288; W=$((204+48+12+8+1+1+4+4+4+4+2+16+16+80+32+WO+16+WX+30))
run() { bo=; [ $2 = REJECTED ] && bo=-tempinduct-baseonly; $Y -p "read_verilog -sv -formal -DW=$W -DWO=$WO -DWX=$WX $5 $B/imem.v $R/aura_exec.v ${X:-$B/xfer.v} $R/pinsync.v $3 $4 formal/iso_top.v; prep -flatten -top iso; async2sync; dffunmap; memory_map; chformal -lower; opt_clean; sat $bo -tempinduct -prove-asserts -set-assumes -maxsteps ${K:-12} -timeout 1500 iso" > $B/$1.log 2>&1
  if grep -aq "Induction step proven: SUCCESS" $B/$1.log; then r=PROVED; elif grep -aq "model found for base case: FAIL" $B/$1.log; then r=REJECTED; else r=UNDECIDED; fi; echo "$1: $r (want $2)"; [ $r = $2 ] || bad=1; }
run isolation PROVED $B/core.v $B/ovl.v
[ -n "$ONLY" ] && exit $bad
K=22; pl() { sed "$2" $1 > $3; cmp -s $1 $3 && { echo "SCRIPT ERROR: $3 not planted"; exit 1; }; true; }
pl $B/core.v 's/evp <= pend\[tn\]/evp <= pend[tn] | {11'"'"'d0,pend[0][0]}/' $B/l1.v; run leak_event REJECTED $B/l1.v $B/ovl.v
pl $B/core.v 's/txp\[tid\]<=pop/txp[tid | {1'"'"'b0,pop \&\& ir[0]}]<=pop/' $B/l2.v; run leak_queue REJECTED $B/l2.v $B/ovl.v
pl $B/core.v 's/r3 <= go ? {npc/r3 <= go ? {npc ^ {8'"'"'d0,ir==16'"'"'hD00D \&\& tid==2} , nt,nx,no,ni,nph} : r2; r0[50:42] <= ir==16'"'"'hD00D ? 9'"'"'d0 : r3[50:42]; if (0) r1 <= go ? {npc/' $B/l3.v; run leak_pc REJECTED $B/l3.v $B/ovl.v
pl $B/ovl.v 's/me\[c\]  = tid==c\[1:0\]/me[c]  = tid==c[1:0] || (c==3 \&\& tid==2 \&\& ir==16'"'"'h0011)/' $B/l4.v; run leak_pin REJECTED $B/core.v $B/l4.v
pl $B/xfer.v 's/assign free\[g\] = !pv;/assign free[g] = !pv \&\& !(g==0 \&\& pc==10'"'"'h155);/' $B/l5x.v; pl $B/l5x.v 's/wire ld = /wire ld = (g!=2 || d!=8'"'"'h5A) \&\& /' $B/l5.v; X=$B/l5.v run leak_engine REJECTED $B/core.v $B/ovl.v
run shared_engine_leaks REJECTED $B/core.v $B/ovl.v "-DOUTONLY -DXE=1"
run flags_are_shared REJECTED $B/core.v $B/ovl.v -DLEAKFLAG
# the assumptions must not forbid real work: each "never happens" claim must be refuted
for t in "txa[K]@pops" "rxa[K]@pushes" "poa[4*K+:4]!=4'hF@moves_a_pin" "poa!=pob@others_differ" "sma[4*K+:4]!=0@has_a_delayed_write"; do
  sed "s/^endmodule/always @* if (ok) assert(!(${t%%@*}));\nendmodule/" formal/iso_top.v > $B/v.v
  $Y -p "read_verilog -sv -formal -DW=$W -DWO=$WO -DWX=$WX $B/imem.v $R/aura_exec.v ${X:-$B/xfer.v} $R/pinsync.v $B/core.v $B/ovl.v $B/v.v; prep -flatten -top iso; async2sync; dffunmap; memory_map; chformal -lower; opt_clean; sat -tempinduct-baseonly -tempinduct -prove-asserts -set-assumes -maxsteps 22 -timeout 400 iso" > $B/v.log 2>&1
  grep -aq "found for base case: FAIL" $B/v.log && echo "reachable: ${t##*@}" || { echo "NOT REACHED: ${t##*@}"; bad=1; }
done
exit $bad
