import json,matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as p
d=json.load(open("build/wave.json")); f,ax=p.subplots(figsize=(11,3.4),dpi=130); n=list(d)
rows=[("SCL (both runs)",[v&1 for v in d[n[0]]],"#555"),("SDA, "+n[0],[v>>1 for v in d[n[0]]],"#555"),("SDA, "+n[1],[v>>1 for v in d[n[1]]],"#c2410c")]
for i,(l,y,c) in enumerate(rows):
    o=(2-i)*1.6; x=[k/54*1000/1000 for k in range(len(y))]; ax.step(x,[v+o for v in y],where="post",color=c,lw=1.4); ax.text(-0.4,o+.5,l,ha="right",va="center",fontsize=9)
a=d[n[0]]; b=d[n[1]]; w=[k for k in range(len(a)) if a[k]>>1!=b[k]>>1][:24]; same=all((x&1)==(y&1) for x,y in zip(a,b)); print("SCL identical",same,"SDA differs for",sum((x>>1)!=(y>>1) for x,y in zip(a,b)),"clocks in this stretch")
ax.axvspan(w[0]/54,(w[-1]+1)/54,color="#c2410c",alpha=.18); ax.set_yticks([]); ax.set_xlabel("microseconds at a 54 MHz clock"); [ax.spines[s].set_visible(False) for s in("top","right","left")]; ax.set_title("Expected capture: only one data edge of the address byte 0xA0 moves (simulation)",loc="left",fontsize=10)
p.tight_layout(); p.savefig("docs/expected_edge_move.png")
