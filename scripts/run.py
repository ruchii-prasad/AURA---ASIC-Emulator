#!/usr/bin/env python3
"""Run cocotb tests.  run.py <core|chip> <test module> [-k filter] [-s icarus|verilator] [-t tag] [--gates netlist.v] [--rtl overlay.v]"""
import argparse,os,re,subprocess,sys,pathlib
a=argparse.ArgumentParser(); a.add_argument("top"); a.add_argument("mod"); a.add_argument("-k",default=""); a.add_argument("-s",default="verilator")
a.add_argument("-t",default=None); a.add_argument("--gates"); a.add_argument("--swap",action="append",default=[],help="file.v=replacement.v"); a.add_argument("--svafile",default="tb/aura_sva.sv"); a.add_argument("--sva",action="store_true",help="assertions and coverage (Verilator)"); o=a.parse_args()
R=pathlib.Path(__file__).resolve().parent.parent; os.chdir(R); T=o.t or f"{o.top}_{o.mod}"; B=R/"build"/T; B.mkdir(parents=True,exist_ok=True)
top={"core":"aura_core","chip":"tt_um_aura","fpga":"top_tang9k"}[o.top]
F=["pinsync","imem","aura_exec","aura_overlay","aura_xfer","aura_core"]+(["aura_fifo","aura_gpio","aura_host","tt_um_aura"] if o.top!="core" else [])
sw=dict(x.split("=") for x in o.swap); src=[sw.get(f"{f}.v",f"rtl/{f}.v") for f in F]
if o.top=='fpga': src+=['fpga/uart_spi_bridge.v','fpga/top_tang9k.v']
if o.gates: src=[o.gates,"ihp/sg13cmos5l_udp.v","build/cells_zero_delay.v","ihp/RM_IHPSG13_1P_512x16_c2_bm_bist.v","ihp/RM_IHPSG13_1P_core_behavioral_bm_bist.v"]
if o.sva: src+=[o.svafile]
from cocotb_tools.runner import get_runner
vl=os.environ.pop("VERILATOR_BIN","")   # a folder; removed again because Verilator reads the same name as a file
if o.s=="verilator" and os.path.isdir(vl): os.environ["PATH"]=vl+":"+os.environ["PATH"]
r=get_runner(o.s); sys.path[:0]=[str(R/"tb"),str(R/"host")]
args=["-g2012"]+(["-DFUNCTIONAL"] if o.gates else [])+(["-DSIMULATION"] if o.top=="fpga" else []) if o.s=="icarus" else ["--Wno-fatal","-Wno-WIDTH","-O3","--x-assign","fast"]+(["-DSIMULATION"] if o.top=="fpga" else [])
if o.sva: args+=['--assert','--coverage','-Wno-fatal']
r.build(sources=[R/s for s in src],hdl_toplevel=top,build_dir=B/o.s,build_args=args,timescale=("1ns","1ps"),always=True,log_file=B/"build.log")
os.environ.update(TAG=T,COCOTB_TEST_FILTER=o.k)
x=r.test(hdl_toplevel=top,test_module=o.mod,build_dir=B/o.s,test_dir=R,results_xml=str(B/"results.xml"),log_file=B/"run.log",seed=1,extra_env={"TAG":T,"COCOTB_TEST_FILTER":o.k,"COCOTB_LOG_LEVEL":"INFO"})
if o.sva and (R/'cov_bins.txt').exists(): (R/'cov_bins.txt').replace(B/'cov_bins.txt')
if o.sva and (R/'coverage.dat').exists(): (R/'coverage.dat').replace(B/'coverage.dat')
t=(B/"run.log").read_text(errors="replace"); print("\n".join(sorted(set(re.findall(r"test_\w+\.\w+ +(?:PASS|FAIL)|TESTS=.*SKIP=\d+",t)))))
sys.exit(0 if "FAIL=0" in t else 1)
