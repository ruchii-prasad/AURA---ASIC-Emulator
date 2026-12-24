#!/bin/bash
# Fetch the IHP files this project needs, pinned to one commit, and check them.
set -e
C=e73adb4045731ddec21634146d536380057f6a26; B=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$C
S=ihp-sg13g2/libs.ref/sg13g2_sram; L=ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell; M=RM_IHPSG13_1P_512x16_c2_bm_bist
mkdir -p ihp; cd ihp
for f in $S/verilog/$M.v $S/verilog/RM_IHPSG13_1P_core_behavioral_bm_bist.v $S/lef/$M.lef $S/doc/$M.txt \
  $S/lib/${M}_typ_1p20V_25C.lib $S/lib/${M}_slow_1p08V_125C.lib \
  $L/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib $L/lib/sg13cmos5l_stdcell_slow_1p08V_125C.lib \
  $L/verilog/sg13cmos5l_stdcell.v $L/verilog/sg13cmos5l_udp.v LICENSE; do
  [ -s "$(basename $f)" ] || curl -sfL -o "$(basename $f)" "$B/$f"; done
sha256sum -c ../scripts/ihp.sha256
