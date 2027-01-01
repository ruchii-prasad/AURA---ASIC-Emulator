#!/bin/bash
# Proves that rtl/aura_overlay.v behaves exactly like Version 7 of the overlay study (baseline/overlay_slot.v).
# The only intended difference, clearing the clash flag through address 6, is patched into the baseline copy first.
Y=${YOSYS:-yowasp-yosys}; mkdir -p build
sed "s/else if (|cut) clash<=1;/else if (|cut) clash<=1; else if (ov_we \&\& ov_tag==6) clash<=0;/" baseline/overlay_slot.v > build/gold.v
# usage: equiv.sh [off|idle|break]   off: EXT=0    idle: EXT=1 with address 7 never written    break: planted bug, must fail
# V2: the overlay has an extra input pair for the shift engines. It is tied off here; prove.sh keeps its contract for that case too.
E=0; sed 's/^  input wire \[15:0\] em, ex,.*$//; s/^  integer i,k,c,e; .*$/&\n  wire [15:0] em=0, ex=0;/' rtl/aura_overlay.v > build/gate.v; grep -q 'em=0, ex=0' build/gate.v || exit 1
[ "$1" = break ] && sed -i "s/7'd1;/7'd2;/" build/gate.v
[ "$1" = idle ] && E=1 && sed -i "s/ov_we && ov_addr==7/1'b0/" build/gate.v
$Y -p "
read_verilog -sv build/gold.v; chparam -set WCODE 1 -set MAP 1 -set L13 1 overlay_slot; hierarchy -top overlay_slot; proc; memory_map; flatten; opt_clean; rename -top gold
cd gold; rename ov_tag ov_addr; rename r13.lf lf; rename mp.map map; rename e[1].q prof[1]; rename e[2].q prof[2]; rename e[3].q prof[3]; delete w:seed; cd ..
setundef -undriven -zero; opt_clean; design -stash gold
read_verilog -sv build/gate.v; chparam -set EXT $E aura_overlay; hierarchy -top aura_overlay; proc; memory_map; flatten; opt_expr; opt_clean; rename -top gate; design -stash gate
design -copy-from gold -as gold gold; design -copy-from gate -as gate gate
equiv_make gold gate eq; hierarchy -top eq; opt -full; equiv_simple -seq 2; equiv_induct -seq 6; equiv_status -assert" > build/equiv$1.log 2>&1; r=$?
grep -aE "Equivalence successfully|unproven|ERROR|Found a total" build/equiv$1.log | tail -4; exit $r
