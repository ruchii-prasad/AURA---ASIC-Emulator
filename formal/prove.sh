#!/bin/bash
# proves the pin contract for the chosen version, then shows that a wrong property and two broken circuits fail
Y=${YOSYS:-yowasp-yosys}; mkdir -p build
one() { $Y -p "read_verilog -sv -formal -Iformal -I. $2 formal/top.v $3; prep -flatten -top top; async2sync; dffunmap; chformal -lower; opt_clean; sat -tempinduct -prove-asserts -set-assumes -maxsteps 12 -timeout 400 -show-public top" > build/formal_$1.log 2>&1; grep -aE "proof finished|proof failed|step proven: SUCCESS|ERROR|Interrupted" build/formal_$1.log | sed "s/^/$1: /"; }
one contract "" rtl/overlay_slot.v
one wrong_by_one "-DBREAK" rtl/overlay_slot.v
sed "s/(slow \&\& |m) || |(m \& sm\[k\])/(slow \&\& |m)/" rtl/overlay_slot.v > build/broken1.v; one no_overtake_rule "" build/broken1.v
sed "s/fm\[k\] <= slow ? 4'd0 : m;/fm[k] <= m;/" rtl/overlay_slot.v > build/broken2.v; one tagged_also_exact "" build/broken2.v
