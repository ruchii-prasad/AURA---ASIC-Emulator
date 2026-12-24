#!/bin/bash
# IHP synthesis with identical settings.  synth.sh <name> <top> "<verilog files>" ["chparam settings"]
Y=${YOSYS:-yowasp-yosys}; mkdir -p build; L=ihp/sg13cmos5l_stdcell_typ_1p20V_25C.lib; M=ihp/RM_IHPSG13_1P_512x16_c2_bm_bist_typ_1p20V_25C.lib
$Y -q -p "read_liberty -lib $L; read_liberty -lib $M; read_verilog -sv -DIHP_SRAM $3; ${4:+chparam $4 $2;} synth -flatten -top $2; dfflibmap -liberty $L; abc -liberty $L; hilomap -hicell sg13cmos5l_tiehi L_HI -locell sg13cmos5l_tielo L_LO; opt_clean -purge; check -assert; tee -o build/$1.area stat -liberty $L -liberty $M; write_verilog -noattr -nohex build/$1.nl.v; write_json build/$1.json" > build/$1.synlog 2>&1 || { tail -5 build/$1.synlog; exit 1; }
python3 - "$1" "$2" <<'P'
import re,sys
sys.path.insert(0,'scripts'); import sta
n,top=sys.argv[1:3]; t=open(f"build/{n}.area").read(); c={m[2]:int(m[1]) for m in re.finditer(r"^\s+(\d+)\s+\S+\s+(sg13\w+)",t,re.M)}
a=float(re.search(r"Chip area for module.*: ([\d.]+)",t)[1])-45309.312; ff=sum(v for k,v in c.items() if "dfrb" in k); tie=sum(v for k,v in c.items() if "_tie" in k); tot=sum(c.values())
print(f"{n}: std-cell area {a:.0f} um2 | flops {ff} | combinational cells {tot-ff-tie} | tie cells {tie}")
P
