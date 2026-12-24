#!/bin/bash
# Extra IHP files for the trial layout, same pinned commit as fetch_ihp.sh
set -e; C=e73adb4045731ddec21634146d536380057f6a26; B=https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$C; S=ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell; cd ihp
for f in $S/lef/sg13cmos5l_tech.lef $S/lef/sg13cmos5l_stdcell.lef $S/lib/sg13cmos5l_stdcell_fast_1p32V_m40C.lib ihp-sg13g2/libs.ref/sg13g2_sram/lib/RM_IHPSG13_1P_512x16_c2_bm_bist_fast_1p32V_m55C.lib; do curl -sfLO $B/$f; done
