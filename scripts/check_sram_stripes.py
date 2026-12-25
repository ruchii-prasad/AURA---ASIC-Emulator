#!/usr/bin/env python3
"""check_sram_stripes.py <macro.lef> <config.json>   Do the tile's power stripes land inside the SRAM's own power columns?
Geometry only, from the LEF and the config. It does not replace the ExtendPowerStripes log, LVS or the IR-drop report of the official flow."""
import re,sys,json
lef=open(sys.argv[1]).read(); c=json.load(open(sys.argv[2])); W=float(re.search(r"SIZE ([\d.]+) BY",lef)[1])
def cols(pin):
    b=re.search(rf"PIN {re.escape(pin)}\n(.*?)END {re.escape(pin)}",lef,re.S)[1]; o=set()
    for l,body in re.findall(r"LAYER (\w+) ;(.*?)(?=LAYER|END)",b,re.S):
        if l=="Metal4": o|={(float(a),float(d)) for a,d in re.findall(r"RECT ([\d.-]+) [\d.-]+ ([\d.-]+) [\d.-]+",body)}
    return sorted(o)
V=sorted(cols("VDD!")+cols("VDDARRAY!")); G=cols("VSS!"); m=next(iter(c["MACROS"].values()))["instances"]; x0,_=next(iter(m.values()))["location"]
g=lambda n: float(c.get("FP_PDN_"+n,c.get("PDN_"+n))); w,p,s,o=g("VWIDTH"),g("VPITCH"),g("VSPACING"),g("VOFFSET"); core=2.88 if len(sys.argv)<4 else float(sys.argv[3])
print(f"macro width {W}, {len(V)} supply and {len(G)} ground columns, widths",sorted({round(b-a,2) for a,b in V+G})); bad=0; n=0
first=9.03   # centre of the first VPWR stripe, as config.json states
for net,C,off in (("VPWR",V,0),("VGND",G,w+s)):
    k=0
    while first+off+k*p+w/2<x0+W:
        a,b=first+off+k*p-w/2-x0,first+off+k*p+w/2-x0; k+=1
        if a<0: continue
        hit=next((q for q in C if q[0]<=a+1e-6 and b<=q[1]+1e-6),None); n+=1; bad+=hit is None; print(net,f"stripe {a:.2f}-{b:.2f}","inside column "+str(hit) if hit else "NOT inside a column (the ExtendPowerStripes step has to move it)")
print(n,"stripes over the macro,",bad,"to be moved")
