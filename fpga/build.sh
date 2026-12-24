#!/bin/bash
# usage: fpga/build.sh [slow].  Builds fpga/build/aura.fs (54 MHz) or aura_slow.fs (3.375 MHz) with open tools: pip install yowasp-yosys yowasp-nextpnr-himbaechel-gowin apycula
set -e; cd "$(dirname "$0")/.."; mkdir -p fpga/build; F=54; N=aura; D=; [ "$1" = slow ] && N=aura_slow && D=-DSLOW && F=4
yowasp-yosys -q -l fpga/build/yosys.log -p "read_verilog -sv $D rtl/pinsync.v rtl/imem.v rtl/aura_*.v rtl/tt_um_aura.v fpga/uart_spi_bridge.v fpga/top_tang9k.v; synth_gowin -top top_tang9k -family gw1n -json fpga/build/$N.json; stat"
yowasp-nextpnr-himbaechel-gowin --json fpga/build/$N.json --write fpga/build/$N.pnr.json --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C --vopt cst=fpga/tang9k.cst --freq $F --report fpga/build/$N.report.json -l fpga/build/$N.log -q
gowin_pack -d GW1N-9C -o fpga/build/$N.fs fpga/build/$N.pnr.json
grep -E "Max frequency|LUT4|DFF|BSRAM|ALU" fpga/build/$N.log | tail -12; ls -la fpga/build/$N.fs
