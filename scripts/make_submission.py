#!/usr/bin/env python3
"""Builds a Tiny Tapeout project folder from this repository.   make_submission.py <out folder> <top module name>
Layout set-up for the SRAM follows Tiny Tapeout's own example (Apache-2.0, commit 15ac9bc), kept in tinytapeout/upstream/."""
import sys,shutil,pathlib,re,json
R=pathlib.Path(__file__).resolve().parent.parent; O=pathlib.Path(sys.argv[1]); top=sys.argv[2]; assert re.fullmatch(r"tt_um_[a-z0-9_]+",top)
U=R/"tinytapeout/upstream"; M="RM_IHPSG13_1P_512x16_c2_bm_bist"; shutil.copytree(U/"template",O); (O/"src").mkdir(exist_ok=True)
F=["tt_um_aura","aura_host","aura_gpio","aura_fifo","aura_core","aura_exec","aura_xfer","aura_overlay","pinsync","imem"]
for f in F:
    s=(R/f"rtl/{f}.v").read_text()
    if f=="tt_um_aura": s=s.replace("tt_um_aura",top); f="project"
    if f=="imem": s="`define IHP_SRAM\n"+s+"`undef IHP_SRAM\n"
    if f=="aura_overlay": s=re.sub(r"`ifdef FORMAL.*?`endif\n","",s,flags=re.S)
    (O/f"src/{f}.v").write_text(s)
src=["project.v"]+[f+".v" for f in F[1:]]+["sram_bb.v"]
(O/"src/sram_bb.v").write_text((U/"sram_bb.v").read_text().replace("256x16","512x16").replace("[7:0]","[8:0]"))
shutil.copy(U/"pdn_cfg.tcl",O/"src"); shutil.copy(U/"librelane_plugin_sram_pdn.py",O); shutil.copy(U/"odb_stripes.py",O)
c=(U/"config.json").read_text().replace("256x16","512x16").replace('"sram": { "location"','"core.im.sram": { "location"').replace('"sram VPWR','"core.im.sram VPWR')
c=re.sub(r'"CLOCK_PERIOD": 20',f'"CLOCK_PERIOD": 16.6',c).replace('"PL_TARGET_DENSITY_PCT": 60','"PL_TARGET_DENSITY_PCT": 35'); assert '_PCT": 35' in c   # 60 left no room for hold buffers in the rehearsal
a='  "ERROR_ON_ILLEGAL_OVERLAPS": 0,'; assert c.count(a)==1; c=c.replace(a,a+'\n\n  "//": "The SRAM LEF marks 6 um bands between its VDD! and VDDARRAY! columns as Metal4 obstructions. The GDS has no metal",\n  "//": "in the column gaps, but OpenROAD 26.4 reports the stripes there as shorts (PSM-0043) and stops. LVS checks the real connection.",\n  "RUN_IRDROP_REPORT": 0,')
json.loads(c,object_pairs_hook=dict); (O/"src/config.json").write_text(c)
y=(R/"tinytapeout/info.yaml").read_text().replace("tt_um_aura\"",top+"\""); y=re.sub(r"source_files: \[.*\]","source_files:\n"+"\n".join(f'    - "{x}"' for x in src),y); (O/"info.yaml").write_text(y)
shutil.copytree(U/"sram_model",O/"test/sram_model"); g=R/"ihp"; (O/"test/sram_model/RM_IHPSG13_1P_256x16_c2_bm_bist.v").unlink()
for n in (M,"RM_IHPSG13_1P_core_behavioral_bm_bist"): shutil.copy(g/f"{n}.v",O/"test/sram_model")
(O/"test/Makefile").write_text((U/"test_Makefile").read_text().replace("256x16","512x16").replace("PROJECT_SOURCES = project.v sram_bb.v","PROJECT_SOURCES = "+" ".join(src)))
(O/"test/tb.v").write_text((U/"tb.v").read_text().replace("tt_um_cmos5l_sram_demo",top))
for f in ("test_chip.py","test_core.py","test_demo.py","test_overlay.py","test_xfer.py","test_xfer_chip.py","sigrok.py","model.py","asm.py"): shutil.copy(R/"tb"/f,O/"test")
(O/"test/test.py").write_text('''"""Tests that Tiny Tapeout's workflows run, on the RTL and on the final gate-level netlist, through the chip's pins only."""
import sys,pathlib; sys.path[:0]=[str(pathlib.Path(__file__).resolve().parent),str(pathlib.Path(__file__).resolve().parent.parent/"host")]
from test_chip import h1_identity_and_status,h4_live_delay_sweep,h6_queues,h9_queue_order_and_unconnected_pads,h10_pad_to_pad_reaction
from test_demo import m1_programs_talk_to_the_models
from test_xfer_chip import y1_four_spi_at_once      # V2 shift engines, on the netlist too
''')
shutil.copytree(R/"host",O/"host",ignore=shutil.ignore_patterns("__pycache__")); (O/"docs").mkdir(exist_ok=True)
for f in ("info.md",): shutil.copy(R/"tinytapeout"/f,O/"docs")
for f in ("ISA.md","SPEC.md","VERIFICATION.md","FREEZE.md","ROLLBACK.md"): shutil.copy(R/"docs"/f,O/"docs")
shutil.copy(R/"tinytapeout/README.md",O/"README.md")
print("wrote",O,"with",len(src),"source files")
