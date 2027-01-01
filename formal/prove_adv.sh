#!/bin/bash
# prove_adv.sh   queue order and limits; queue handshakes, run lock and thread turn for any program. Then planted bugs, each of which must fail.
Y=${YOSYS:-yowasp-yosys}; B=build/f; mkdir -p $B; bad=0
inc() { sed "\$!b;" $1 | awk -v f="$2" '/^endmodule/{print "`include \"formal/" f "\""} {print}' > $3; }
cat > $B/imem.v <<'E'
module imem #(parameter AW=9)(input clk,we,input [AW-1:0] wa,input [15:0] wd,input [AW-1:0] ra,output [15:0] rd); (* anyseq *) wire [15:0] r; assign rd=r; endmodule
E
run() { # name want top files
  n=$1; w=$2; t=$3; shift 3; $Y -p "read_verilog -sv -formal -I. $*; prep -flatten -top $t; async2sync; dffunmap; memory_map; chformal -lower; opt_clean; sat -tempinduct -prove-asserts -set-assumes -maxsteps ${K:-6} -timeout 500 $t" > $B/$n.log 2>&1
  if grep -aq "Induction step proven: SUCCESS" $B/$n.log; then r=PROVED; elif grep -aq "model found for base case: FAIL" $B/$n.log; then r=REJECTED; else r=UNDECIDED; fi
  echo "$n: $r (want $w)"; [ $r = $w ] || bad=1; }
chip() { echo "$B/imem.v rtl/aura_exec.v rtl/aura_xfer.v rtl/aura_gpio.v rtl/pinsync.v $B/ovl.v ${FIFO:-rtl/aura_fifo.v} $1 $B/host.v $B/chip.v"; }
# the overlay proof ASSUMES that thread turn and clock agree and that one instruction never writes values and enables. Here both must be PROVED.
sed -e 's/if (!started) assume(rst); assume(tid == now\[1:0\]); assume(!(|pm \&\& |om));/if (started \&\& !rst) begin assert(tid == now[1:0]); assert(!(|pm \&\& |om)); end/' formal/props.vh > $B/props.vh
grep -q assume $B/props.vh && { echo "SCRIPT ERROR: an assumption is left"; exit 1; }
sed "s#formal/props.vh#$B/props.vh#" rtl/aura_overlay.v > $B/ovl.v
inc rtl/aura_fifo.v fifo_props.vh $B/fifo.v; inc rtl/aura_host.v host_props.vh $B/host.v; inc rtl/aura_core.v core_props.vh $B/core.v; inc rtl/tt_um_aura.v chip_props.vh $B/chip.v
run fifo PROVED aura_fifo $B/fifo.v
run chip PROVED tt_um_aura $(chip $B/core.v)
plant() { sed "$2" $1 > $3; cmp -s $1 $3 && { echo "SCRIPT ERROR: $3 not planted"; exit 1; }; true; }
plant $B/fifo.v 's/wr = push \&\& !full/wr = push/' $B/x1.v; K=14; run bug_fifo_overwrites REJECTED aura_fifo $B/x1.v
plant $B/fifo.v 's/r <= r+rd/r <= r+pop/' $B/x2.v; run bug_fifo_underflow REJECTED aura_fifo $B/x2.v
q() { echo "$B/imem.v rtl/aura_exec.v rtl/aura_xfer.v rtl/pinsync.v $B/ovl.v rtl/aura_fifo.v $1 formal/qtop.v"; }
K=12; run core_and_queues PROVED qtop $(q $B/core.v); K=24
plant $B/core.v 's/txvq <= txv\[tn\]/txvq <= txv[tid]/' $B/x3.v; run bug_wrong_thread_flag REJECTED qtop $(q $B/x3.v)
plant rtl/aura_core.v 's/rxrq <= rxr\[tn\]/rxrq <= 1/' $B/x4.v; run bug_ignores_full REJECTED qtop $(q $B/x4.v)
plant $B/core.v 's/live <= {4{run}};/live[tid] <= run;/' $B/x5.v; run bug_threads_start_apart REJECTED qtop $(q $B/x5.v)
exit $bad
