#!/bin/bash
# usage: fpga/build.sh [slow | fast [seed]].  Builds with open tools: pip install yowasp-yosys yowasp-nextpnr-himbaechel-gowin apycula
#   (none)  fpga/build/aura.fs       27 MHz, from the board's crystal. Use this one
#   slow    fpga/build/aura_slow.fs  3.375 MHz, for a logic analyser
#   fast    fpga/build/aura_fast.fs  54 MHz. Gave wrong delays on the tested board, kept to repeat that experiment (it used seeds 2, 5 and 6)
set -e; cd "$(dirname "$0")/.."; mkdir -p fpga/build; F=27; N=aura; D=; S="--seed 2"
case "$1" in slow) N=aura_slow; D=-DSLOW; F=4; S=;; fast) N=aura_fast; D=-DFAST; F=54; S="--seed ${2:-2}";; esac
yowasp-yosys -q -l fpga/build/$N.yosys.log -p "read_verilog -sv $D rtl/pinsync.v rtl/imem.v rtl/aura_*.v rtl/tt_um_aura.v fpga/uart_spi_bridge.v fpga/top_tang9k.v; synth_gowin -top top_tang9k -family gw1n -json fpga/build/$N.json; stat"
yowasp-nextpnr-himbaechel-gowin --json fpga/build/$N.json --write fpga/build/$N.pnr.json --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=fpga/tang9k.cst --freq $F $S --report fpga/build/$N.report.json -l fpga/build/$N.log -q
gowin_pack -d GW1N-9C -o fpga/build/$N.fs fpga/build/$N.pnr.json
grep -E "Max frequency|LUT4|DFF|BSRAM|ALU" fpga/build/$N.log | tail -12; ls -la fpga/build/$N.fs
