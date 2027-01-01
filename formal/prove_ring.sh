#!/bin/bash
# prove_ring.sh [old core.v old exec.v]   Is the V2 ring, with the engines left out (XE=0), equal to the frozen core in every clock?
# Both cores run side by side on one arbitrary program held in an arbitrary memory. The overlay is cut out of both and what goes
# into it is compared instead, so the result covers any overlay. Program addresses are cut to 4 bits to keep the memory small.
# Precondition, guaranteed by aura_host: the program is not written while it runs (the write port is tied off here).
# The last two runs plant a fault and must fail.
Y=${YOSYS:-yowasp-yosys}; B=build/ring; mkdir -p $B
OC=${1:-formal/ring_old/aura_core.v}; OE=${2:-formal/ring_old/aura_exec.v}
python3 - $B $OC $OE <<'P'
import re,sys
B,oc,oe=sys.argv[1:]
def core(src,ex,tag,fault=None):
    s,e=open(src).read(),open(ex).read()
    if fault:
        assert s.count(fault[0])==1,'fault pattern not found: '+fault[0]
        s=s.replace(*fault)
    s=s.replace('module aura_core','module core_'+tag).replace('aura_exec ','exec_'+tag+' ').replace('pinsync ','pinsync ')
    e=e.replace('module aura_exec','module exec_'+tag)
    s,n=re.subn(r'imem #\(AW\) im\(clk,','imem #(AW) im(rom, clk,',s); assert n==1
    s=s.replace('output reg [15:0] now);','output reg [15:0] now, input wire [255:0] rom, output wire [1499:0] dbg);',1)
    s,n=re.subn(r'aura_overlay #.*?;','''assign po=0; assign oe=0; assign ov_clash=0;
  assign dbg={r0,r1,r2,r3,tid,live,ir,evp,txq,txvq,rxrq,pinq,eh,pend[0],pend[1],pend[2],pend[3],rxh[0],rxh[1],rxh[2],rxh[3],s,rise,fall,
    hist[0],hist[1],hist[2],hist[3],rh[0],rh[1],rh[2],rh[3],fh[0],fh[1],fh[2],fh[3],go,go?{pm,om,pv,ov}:16'd0};''',s,flags=re.S); assert n==1
    open(f'{B}/{tag}.v','w').write(s+e)
core(oc,oe,'old'); core('rtl/aura_core.v','rtl/aura_exec.v','new')
core('rtl/aura_core.v','rtl/aura_exec.v','new_f1',("lf1 = tg1 - now - 1'b1","lf1 = tg1 - now")); core('rtl/aura_core.v','rtl/aura_exec.v','new_f2',('r3[SW-1 -: AW], mq','r0[SW-1 -: AW], mq'))
open(f'{B}/top.v','w').write('''module imem #(parameter AW=4)(input wire [255:0] rom, input wire clk, we, input wire [AW-1:0] wa, input wire [15:0] wd, input wire [AW-1:0] ra, output reg [15:0] rd);
  always @(posedge clk) rd <= rom[16*ra +: 16]; endmodule
module top(input wire [255:0] rom, input wire clk, rst, run, input wire [15:0] pin, input wire [31:0] txd, input wire [3:0] txv, rxr);
  reg [255:0] romq; always @(posedge clk) romq <= rom; always @* if (n!=0) assume(rom==romq);   // arbitrary, but it never changes
  reg [2:0] n=0; always @(posedge clk) if (n!=7) n<=n+1; always @* if (n<1) assume(rst);
  wire [1499:0] da,db; wire [3:0] pa,pb,qa,qb; wire [31:0] ra,rb; wire [15:0] na,nb;
  core_old #(.AW(4),.PADSYNC(1)) a(.clk(clk),.rst(rst),.run(run),.iwe(1'b0),.iwa(4'd0),.iwd(16'd0),.ov_we(1'b0),.ov_addr(3'd0),.ov_base(6'd0),.ov_mask(6'd0),.pin_in(pin),.txd(txd),.txv(txv),.rxr(rxr),.txp(pa),.rxp(qa),.rxd(ra),.now(na),.rom(rom),.dbg(da));
  `NEW #(.AW(4),.PADSYNC(1),.XE(0)) b(.clk(clk),.rst(rst),.run(run),.iwe(1'b0),.iwa(4'd0),.iwd(16'd0),.ov_we(1'b0),.ov_addr(3'd0),.ov_base(6'd0),.ov_mask(6'd0),.pin_in(pin),.txd(txd),.txv(txv),.rxr(rxr),.txp(pb),.rxp(qb),.rxd(rb),.now(nb),.rom(rom),.dbg(db));
  // history flops have no reset, so compare once they have been filled; the instruction registers need the same few clocks after a reset
  reg [2:0] w=0; always @(posedge clk) w <= rst ? 3'd0 : w!=7 ? w+1'b1 : w; reg [3:0] f=0; always @(posedge clk) if (f!=15) f<=f+1'b1;
  wire [1499:0] d=da^db; localparam ST=0;
  always @(posedge clk) if (f>=8) begin assert(pa==pb); assert(qa==qb); assert(ra==rb); assert(na==nb); if (w>=4) assert(da==db); end
endmodule
''')
P
[ $? = 0 ] || exit 1
one() { $Y -p "read_verilog -sv -formal -DNEW=core_$1 $B/top.v $B/old.v $B/$1.v rtl/pinsync.v; hierarchy -top top; prep -flatten -top top; memory_map; opt; async2sync; dffunmap; chformal -lower; opt_clean; sat -tempinduct -prove-asserts -set-assumes -maxsteps ${2:-24} -timeout ${3:-1500}" > $B/$1.log 2>&1
  echo "$1: $(grep -aE '^(Induction step proven|SAT temporal induction proof|SAT proof|Reached maximum|Interrupted|ERROR|.*timed out|.*model found)' $B/$1.log | tail -2 | tr '\n' ' ')"; }
one new; one new_f1 20 600; one new_f2 20 600
