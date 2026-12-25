#!/bin/bash
# prove_d1.sh <host.v> <PROVED|NOTPROVED>   The drop flag says exactly this: "since the last core reset, a queue refused at least one byte".
# Whole chip, any program, any host and pin activity. The reference watches the queues themselves (did the level rise?), not the host's own logic.
Y=${YOSYS:-yowasp-yosys}; H=$1; B=build/d1; mkdir -p $B; C=${CORE:-rtl}
cat > $B/imem.v <<'E'
module imem #(parameter AW=9)(input clk,we,input [AW-1:0] wa,input [15:0] wd,input [AW-1:0] ra,output [15:0] rd); (* anyseq *) wire [15:0] r; assign rd=r; endmodule
E
sed 's/output reg \[7:0\] rxb);/output reg [7:0] rxb, output wire dropo); assign dropo=drop;/' $H > $B/host.v
sed 's/\.rxb(hb));/.rxb(hb),.dropo(dropo)); wire dropo;\n`include "formal\/d1_props.vh"/' rtl/tt_um_aura.v > $B/chip.v
grep -q dropo $B/host.v && grep -q d1_props $B/chip.v || { echo "SCRIPT ERROR"; exit 1; }
[ -n "$PLANT" ] && sed -i "$PLANT" $B/host.v
$Y -p "read_verilog -sv -formal -I. $B/imem.v $C/aura_exec.v $C/aura_gpio.v $C/pinsync.v $C/aura_fifo.v $C/aura_core.v $C/aura_overlay.v $B/host.v $B/chip.v; prep -flatten -top tt_um_aura; async2sync; dffunmap; memory_map; chformal -lower; opt_clean; sat -tempinduct -prove-asserts -set-assumes -maxsteps 6 -timeout 500 tt_um_aura" > $B/p.log 2>&1
grep -aq "Induction step proven: SUCCESS" $B/p.log && r=PROVED || r=NOTPROVED; echo "$H${PLANT:+ with planted bug}: $r (want $2)"; grep -a ERROR $B/p.log; [ $r = $2 ]
