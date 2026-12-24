#!/bin/bash
# usage: scripts/sim.sh <tag> <phase> <verilog files / iverilog flags...>
set -eo pipefail
TAG=$1; PH=$2; shift 2; mkdir -p build; rm -f build/result_$TAG.json
P="-Paura_core.PHASE=$PH -Paura_core.OVERLAY=${OVERLAY:-1} -Paura_core.GAP=${GAP:-1}"; [ "$NETLIST" = 1 ] && P=""
iverilog -g2012 -s aura_core $P -o build/$TAG.vvp rtl/timescale.v "$@"
export TAG PHASE=$PH PYTHONPATH=tb COCOTB_TEST_MODULES=${MOD:-test_core} COCOTB_TOPLEVEL=aura_core TOPLEVEL_LANG=verilog COCOTB_RANDOM_SEED=1
export COCOTB_RESULTS_FILE=build/$TAG.xml PYGPI_PYTHON_BIN=$(which python3)
export GPI_USERS="$(cocotb-config --libpython);$(cocotb-config --pygpi-entry-point)"
vvp -M "$(cocotb-config --lib-dir)" -m "$(cocotb-config --lib-name vpi icarus)" build/$TAG.vvp > build/$TAG.log 2>&1 || true
grep -aoE "test_[a-z]+\.[a-z_0-9]+ +(PASS|FAIL)|TESTS=.*SKIP=[0-9]+|AssertionError.*" build/$TAG.log | sort -u
grep -q "FAIL=0" build/$TAG.log
