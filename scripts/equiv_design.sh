#!/bin/bash
# equiv_design.sh <top> <old rtl folder> <new rtl folder> [name]   Sequential equivalence of a whole design. Signals with the same name are matched,
# also a register in one version with a wire in the other; every match must then be proved by induction.
Y=${YOSYS:-yowasp-yosys}; mkdir -p build; L=build/eqd_${4:-$1}.log
P="hierarchy -top $1; proc; flatten; memory_map; opt_clean"
$Y -p "read_verilog -sv $2/*.v; $P; rename -top gold; design -stash gold; read_verilog -sv $3/*.v; $P; rename -top gate; design -stash gate; design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; equiv_make gold gate eq; hierarchy -top eq; stat; equiv_simple -seq 1; equiv_induct -seq 2; equiv_status -assert" > $L 2>&1; r=$?
grep -aE "Equivalence successfully|Of those cells|ERROR|Unproven" $L | tail -5; exit $r
