#!/usr/bin/env python3
"""plot_experiment.py a.jsonl [b.jsonl ...] -o plot.png   Failure rate for every edge and delay, one panel per device.   pip install matplotlib"""
import argparse,json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
a=argparse.ArgumentParser(); a.add_argument("logs",nargs="+"); a.add_argument("-o",default="experiment.png"); o=a.parse_args()
L=[json.loads(l) for f in o.logs for l in open(f) if l.strip()]; dev=list(dict.fromkeys(x["device"] for x in L)); fig,ax=plt.subplots(1,len(dev),figsize=(6.4*len(dev),5.4),squeeze=False,sharey=True,layout="constrained")
for q,d in zip(ax[0],dev):
    P=[x for x in L if x["device"]==d and x["phase"]=="one_edge"]; E=sorted({x["edge"] for x in P}); D=sorted({x["delay"] for x in P}); ns=1e9/P[0].get("clk_hz",60e6)
    g=[[float("nan")]*len(E) for _ in D]
    for x in P: g[D.index(x["delay"])][E.index(x["edge"])]=x["fail"]/x["tries"]
    im=q.pcolormesh(range(len(E)+1),range(len(D)+1),g,cmap="cividis",vmin=0,vmax=1); q.set_xticks([i+.5 for i in range(0,len(E),max(1,len(E)//16))],[E[i] for i in range(0,len(E),max(1,len(E)//16))]); k=max(1,len(D)//10); q.set_yticks([i+.5 for i in range(0,len(D),k)],[f"{D[i]*ns:.0f}" for i in range(0,len(D),k)])
    q.set_title(d); q.set_xlabel("data bit number (0 = first address bit)")
ax[0][0].set_ylabel("added delay (ns)"); fig.colorbar(im,ax=ax[0],label="share of reads that failed"); fig.savefig(o.o,dpi=160); print("saved",o.o)
