#!/usr/bin/env python3
"""Timing experiment on one real I2C EEPROM, with a machine-readable log.   pip install pyserial
  experiment.py PORT prepare --mem 0x1234 --value 0x5A      write one known byte (WP pin to GND for this step only)
  experiment.py PORT run --device at24c256-A --out a.jsonl  baseline, one-edge sweeps, seeded random twice (WP pin to 3.3 V)
Add --slow for the 3.375 MHz bitstream, --abytes 1 for a 24C02-type part, --dev 0xA2 for a part with A0 high.
Each log line is one setting: phase, edge, delay, window, seed, tries, fail, and why (nack, data, hang)."""
import argparse,json,sys,time
import aura_frames as F, characterize as K
def read_cmd(dev,mem,abytes=2): return [dev]+([mem>>8&255] if abytes==2 else [])+[mem&255,dev|1]
def one(th,data,value,why):
    """One read. Returns 1 if it failed and adds the reason."""
    n=len(data)
    try: r=yield from K.transact(th,data,2)
    except K.NoReply: why["hang"]=why.get("hang",0)+1; return 1
    k="nack" if r[0]&((1<<n-1)-1) else "data" if r[1]!=value else None
    if k: why[k]=why.get(k,0)+1
    return int(k is not None)
def calm(th,data,value):
    """After a failure: undelayed reads until one is right, so that one failure cannot cause the next. Returns how many were needed."""
    yield F.profile(1,0); yield F.experiment(None)
    for i in range(1,9):
        if not (yield from one(th,data,value,{})): return i
    raise IOError("the part no longer answers without delay: power it off and on")
def setting(th,data,value,emit,device,phase,edge,delay,tries,window=0,seed=None,pas=1):
    why={}; bad=0; rec=0; yield F.clear_flag()
    for _ in range(tries):
        yield F.profile(1,delay,window)
        if window: yield F.experiment(None,True); yield F.seed(seed)
        else: yield F.experiment(edge)
        f=yield from one(th,data,value,why); bad+=f
        if f: rec=max(rec,(yield from calm(th,data,value)))
    clash=F.parse_status((yield F.status(th)))["clash"]                     # 1: some edge landed early, so distrust this line
    emit(dict(device=device,phase=phase,edge=edge,delay=delay,window=window,seed=seed,tries=tries,fail=bad,why=why,recovery_reads=rec,conflict=clash,**{"pass":pas})); return bad
def campaign(th,data,value,emit,device,edges=range(32),delays=range(64),tries=20,seeds=range(100),window=31,base=0,baseline=1000):
    if (yield from setting(th,data,value,emit,device,"baseline",None,0,baseline)): raise IOError("baseline is not clean: fix wiring, pull-ups or speed first")
    for e in edges:
        for d in delays: yield from setting(th,data,value,emit,device,"one_edge",e,d,tries)
    for p in (1,2):                                   # the second pass must fail on the same seeds, except close to a limit
        for s in seeds: yield from setting(th,data,value,emit,device,"random",None,base,1,window,s,p)
    yield from setting(th,data,value,emit,device,"baseline_after",None,0,baseline)
def limits(log):
    """Largest delay of each edge with no failure at it or below it. None: failed at the smallest delay tried."""
    o={}
    for e in sorted({x["edge"] for x in log if x["phase"]=="one_edge"}):
        o[e]=None
        for x in sorted((x for x in log if x["phase"]=="one_edge" and x["edge"]==e),key=lambda x:x["delay"]):
            if x["fail"]: break
            o[e]=x["delay"]
    return o
def main():
    import board as B
    from aura_asm import i2c_read,i2c_write,DATA
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); h=lambda x:int(x,0)
    a.add_argument("port"); a.add_argument("cmd",choices=("prepare","run")); a.add_argument("--device",default="unnamed"); a.add_argument("--dev",type=h,default=0xA0); a.add_argument("--mem",type=h,default=0x1234); a.add_argument("--value",type=h,default=0x5A)
    a.add_argument("--abytes",type=int,default=2); a.add_argument("--khz",type=float,default=400); a.add_argument("--tries",type=int,default=20); a.add_argument("--step",type=int,default=1); a.add_argument("--baseline",type=int,default=1000); a.add_argument("--seeds",type=int,default=100); a.add_argument("--window",type=int,default=15,choices=(1,3,7,15,31)); a.add_argument("--base",type=int,default=0,help="random part: lowest edge limit minus half the window gives a useful mix of passes and failures")
    a.add_argument("--edges",default="all",help="for example 9-16, or none to repeat only the random part")
    a.add_argument("--slow",action="store_true"); a.add_argument("--out",default="experiment.jsonl"); o=a.parse_args()
    clk=54e6/16 if o.slow else 54e6; khz=min(o.khz,20) if o.slow else o.khz; Q=round(clk/(khz*1e3)/4); b=B.Board(o.port,62500 if o.slow else 1000000); pads={(0,0):"uio0",(0,1):"uio1"}
    if o.cmd=="prepare":
        b.load(i2c_write(0,Q,o.abytes),pads); r=b.run(K.transact(0,read_cmd(o.dev,o.mem,o.abytes)[:-1]+[o.value],1)); time.sleep(.01)
        if r[0]&((1<<o.abytes+2)-1): sys.exit(f"write not acknowledged ({r[0]:08b}): check WP, address and pull-ups")
    data=read_cmd(o.dev,o.mem,o.abytes); b.load(i2c_read(0,Q,o.abytes),pads,F.choose({DATA:1})); time.sleep(.01); r=b.run(K.transact(0,data,2))
    print("acknowledge bits",r[0]&((1<<len(data)-1)-1),"(0 = all good)  data",hex(r[1]),"expected",hex(o.value))
    if o.cmd=="prepare" or r[1]!=o.value: sys.exit(r[1]!=o.value)
    t0=time.time(); log=[]; f=open(o.out,"a")
    def emit(x): x.update(t=round(time.time()-t0,3),clk_hz=clk,scl_khz=khz,dev=o.dev,mem=o.mem,value=o.value); log.append(x); f.write(json.dumps(x)+"\n"); f.flush()
    lo,_,hi=o.edges.partition("-"); E=range(8*len(data)) if o.edges=="all" else [] if o.edges=="none" else range(int(lo),int(hi or lo)+1)
    b.run(campaign(0,data,o.value,emit,o.device,E,range(0,64,o.step),o.tries,range(o.seeds),o.window,o.base,o.baseline))
    for e,d in limits(log).items(): print(f"edge {e:2} bit {data[e//8]>>(7-e%8)&1}: passes up to {d} clocks" + ("" if d is None else f" = {d/clk*1e9:.0f} ns"))
    r=[{x["seed"] for x in log if x["phase"]=="random" and x["pass"]==p and x["fail"]} for p in (1,2)]; print(f"random: {len(r[0])} and {len(r[1])} failing seeds, {len(r[0]&r[1])} in both passes"); print("log:",o.out)
if __name__=="__main__": main()
