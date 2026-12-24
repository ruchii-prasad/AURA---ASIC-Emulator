#!/bin/bash
# equiv_module.sh <module> <old.v> <new.v>: proves two versions of one module equal (same register names)
Y=${YOSYS:-yowasp-yosys}; mkdir -p build
$Y -p "read_verilog -sv $2; hierarchy -top $1; proc; memory_map; flatten; opt_clean; rename -top gold; design -stash gold; read_verilog -sv $3; hierarchy -top $1; proc; memory_map; flatten; opt_clean; rename -top gate; design -stash gate; design -copy-from gold -as gold gold; design -copy-from gate -as gate gate; equiv_make gold gate eq; hierarchy -top eq; opt -full; equiv_simple -seq 2; equiv_induct -seq 6; equiv_status -assert" > build/eqm_$1.log 2>&1; r=$?; echo "$1: $(grep -aE 'successfully|unproven' build/eqm_$1.log | tail -1)"; exit $r
