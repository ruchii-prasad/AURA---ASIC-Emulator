#!/usr/bin/env python3
"""Runs the overlay delay test on several bitstreams and counts the readings that are off, and by how many clocks. No jumper wires.
  compare_clocks.py PORT a.fs b.fs ... --out compare.json        loads each file with openFPGALoader. {0: 400} alone means every reading was exact"""
import argparse,hashlib,json,subprocess,time
from collections import Counter
import bench,aura_frames as F
from aura_asm import *
def delays(rep,step=7):
    """The program of bench.overlay_delay, with every single reading kept."""
    o=[]
    for first,ev in ((0,RISE),(1,FALL)):
        yield from bench.load(prog(0,['s',setp(1,first),pull(),wdl(60),clr(ev),setp(1,1-first,tag=1),wev(ev,1),push(),jmp('s')]),{(0,0):"uio4"},("uio4",),F.choose({1:1}))
        for d in range(0,64,step):
            yield F.profile(1,d)
            for _ in range(rep): yield F.send(0,[0]); o.append((ev,d,(yield from bench.take(0,1))[0]))
    return o
def main():
    from board import Board
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("port"); a.add_argument("fs",nargs="+"); a.add_argument("--repeat",type=int,default=20); a.add_argument("--out",default="compare.json"); o=a.parse_args(); out={}
    for n in o.fs:
        subprocess.run(["openFPGALoader","-b","tangnano9k",n],check=True); time.sleep(1); b=Board(o.port); i=b.run(bench.identity(1))["id"]; r=b.run(delays(o.repeat)); s=[b.run(bench.single_edge(1)) for _ in range(5)]; b.p.close()
        e=Counter(v-15-d for _,d,v in r); q=Counter(v-(36 if k==j else 15) for m in s for j,row in enumerate(m) for k,v in enumerate(row))
        out[n]=dict(sha256=hashlib.sha256(open(n,"rb").read()).hexdigest(),id=i,delay_errors=dict(e),single_errors=dict(q),raw=r); print(n,"id",i,"| delay off by",dict(e),"| single edge off by",dict(q),flush=True)
    json.dump(out,open(o.out,"w")); print("saved",o.out)
if __name__=="__main__": main()
