"""Timing characterization, run by the host. Every function is a generator: it yields one SPI frame and receives the reply.
The same code therefore drives the simulation and a real board (see board.py)."""
import aura_frames as F
class NoReply(Exception): pass
def transact(th,data,nrx,polls=3000):
    """Send bytes, wait for nrx reply bytes."""
    data=list(data); got=[]
    for _ in range(polls):
        s=F.parse_status((yield F.status(th))); free=4-s["tx_level"]
        if data and free: yield F.send(th,data[:free]); data=data[free:]
        if s["rx_level"]: k=s["rx_level"]; got+=list((yield F.receive(th,k)))[2:2+k]
        if len(got)>=nrx and not data: return got
    raise NoReply(f"{len(got)} of {nrx} bytes")
def same(got,good):
    """good: list of values, or of (value, mask) where only some bits matter."""
    return all((a^(g[0] if isinstance(g,tuple) else g))&(g[1] if isinstance(g,tuple) else 255)==0 for a,g in zip(got,good))
def trial(th,data,good,delay,edge=None,tries=1,window=0,seed=None):
    """One setting, `tries` transactions. Returns the number that failed. The firmware is never stopped or reloaded."""
    bad=0
    yield F.profile(1,delay,window)
    if edge is None: yield F.experiment(None,window>0)
    if window: yield F.seed(seed or 0)
    for _ in range(tries):
        if edge is not None: yield F.experiment(edge)
        r=yield from transact(th,data,len(good)); bad+=not same(r,good)
    return bad
def limit(th,data,good,lo,hi,edge=None,tries=1):
    """Largest delay that passes. lo must pass; a result equal to hi means that no failure was seen."""
    n=0
    if (yield from trial(th,data,good,hi,edge,tries))==0: return hi,1
    n+=1
    while hi-lo>1:
        m=(lo+hi)//2; n+=1
        if (yield from trial(th,data,good,m,edge,tries)): hi=m
        else: lo=m
    return lo,n
def sweep(th,data,good,delays,tries,edge=None):
    """Failure count at every delay: shows how sharp the limit is."""
    o={}
    for d in delays: o[d]=yield from trial(th,data,good,d,edge,tries)
    return o
def edge_map(th,data,good,hi,edges,tries=1):
    """Limit of each edge on its own."""
    o={}
    for e in edges: o[e]=(yield from limit(th,data,good,0,hi,e,tries))[0]
    return o
def fuzz(th,data,good,base,window,seeds):
    """Random delays on every tagged edge. For each failing seed, returns the exact delays that were used."""
    bad={}; n=8*len(data)
    for s in seeds:
        if (yield from trial(th,data,good,base,None,1,window,s)): bad[s]=F.random_delays(s,n,base,window)
    return bad
