#!/usr/bin/env python3
"""cov_report.py <tag> ...   adds up functional (cover property), line/branch and toggle coverage of build/<tag>/coverage.dat, RTL files only."""
import re,sys,collections
C=collections.Counter(); kind={}
for t in sys.argv[1:]:
    for l in open(f"build/{t}/cov_bins.txt"): a,n=l.split(); C[("bin",a)]+=int(n)
    for l in open(f"build/{t}/coverage.dat",errors="replace"):
        m=re.match(r"C '(.*)' (\d+)$",l.strip())
        if not m: continue
        d={x.split("\2")[0]:x.split("\2")[1] for x in m[1].split("\1")[1:]}; f=d.get("f","").split("/")[-1]; ty=d.get("page","").split("/")[0]; h=re.sub(r"^(aura_core|tt_um_aura(\.core)?|top_tang9k\.aura\.core)\.","",d.get("h",""))
        if ty=="v_user" and "fifo_sva" not in d["page"]: continue
        elif ty=="v_user": k=("bin",re.sub(r".*sva_\.?","",h) if "sva_" in h else h); k=("bin",("fifo." if "fifo_sva" in d["page"] else "")+(k[1] or d["o"]))
        elif f.startswith(("aura_","pinsync","imem","tt_um")) and f.endswith(".v"): k=(ty,f"{f}:{d['l']}:{d['n']}:{d.get('o','')}")
        else: continue
        C[k]+=int(m[2])
by=collections.defaultdict(list)
for k,n in C.items(): by[k[0]].append((k[1],n))
for ty in sorted(by):
    v=by[ty]; hit=sum(n>0 for _,n in v); print(f"{ty}: {hit}/{len(v)} = {100*hit/len(v):.1f}%")
    miss=[a for a,n in v if not n]
    if ty!="v_toggle": print("   never hit:",", ".join(sorted(miss)) or "none")
    else: c=collections.Counter(a.split(":")[0] for a in miss); print("   not toggled, by file:",dict(c)); print("  ",", ".join(sorted({a.split(':')[0]+':'+a.split(':',3)[3].split(':')[0].split('[')[0] for a in miss}))[:1500])
low=sorted((n,a) for a,n in by["bin"] if 0<n<20); print("weak bins (under 20 hits):",", ".join(f"{a}={n}" for n,a in low))
