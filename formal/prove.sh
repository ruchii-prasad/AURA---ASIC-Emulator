#!/bin/bash
# proves the pin contract for the chosen version, then shows that a wrong property and two broken circuits fail
Y=${YOSYS:-yowasp-yosys}; mkdir -p build
one() { $Y -p "read_verilog -sv -formal -Iformal -I. $2 formal/top.v $3; prep -flatten -top top; async2sync; dffunmap; chformal -lower; opt_clean; sat -tempinduct -prove-asserts -set-assumes -maxsteps 12 -timeout 400 -show-public top" > build/formal_$1.log 2>&1; grep -aE "proof finished|proof failed|step proven: SUCCESS|ERROR|Interrupted" build/formal_$1.log | sed "s/^/$1: /"; }
O=rtl/aura_overlay.v
# a planted bug whose pattern no longer matches would leave the circuit unchanged and prove nothing, so stop there
planted() { cmp -s $O $1 && { echo "ERROR: $1 equals $O, the planted bug was not applied"; exit 1; }; }
one contract "" $O
one MUST_FAIL_wrong_by_one "-DBREAK" $O
sed "s/((slow \&\& |m) || |(m \& sm\[c\]))/(slow \&\& |m)/" $O > build/b1.v; planted build/b1.v; one MUST_FAIL_no_overtake_rule "" build/b1.v
sed "s/fm\[e\] <= slow ? 4'd0 : m;/fm[e] <= m;/" $O > build/b2.v; planted build/b2.v; one MUST_FAIL_tagged_also_exact "" build/b2.v
sed "s/+ 7'd1;/+ 7'd2;/" $O > build/b3.v; planted build/b3.v; one MUST_FAIL_lands_late "" build/b3.v
sed "s/else if (|cut) clash<=1;//" $O > build/b4.v; planted build/b4.v; one MUST_FAIL_silent_cut "" build/b4.v
sed "s/else if (wr \&\& sel==2'd1/else if (wr/" $O > build/b5.v; planted build/b5.v; one MUST_FAIL_counts_other_profiles "" build/b5.v
sed "s/one \&\& sel==2'd1 \&\& n!=0/one \&\& n!=0/" $O > build/b6.v; planted build/b6.v; one MUST_FAIL_gates_other_profiles "" build/b6.v
sed "s/& ~{16'd0,em}) | {16'd0,ex&em}/) | {16'd0,ex\&em}/" $O > build/b7.v; planted build/b7.v; one MUST_FAIL_engine_does_not_win "" build/b7.v
