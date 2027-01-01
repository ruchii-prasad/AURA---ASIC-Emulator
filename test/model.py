"""Golden model of the AURA core, written from the timing contract, not from the RTL registers.

n counts rising clock edges. P[n] is the pin word sampled by edge n.
Thread k owns the slots where now % 4 == k. For a slot at clock n:
  events seen     edges of P up to P[n-3] (two-flop synchroniser + edge detect + one register)
  pins read       P[n-6+ph]                 (PHASE=0: P[n-2])
  pin write       visible at n+2+ph         (PHASE=0: n+1)
  WEV             T = now - age, where age 0..3 is how long ago the newest matching edge was seen
"""
M16=0xffff
class Thread:
    def __init__(s,k,base): s.k=k; s.pc=base; s.t=s.x=s.osr=s.isr=s.ph=0; s.pend={}; s.rx=0; s.cleared=None; s.xb=s.xe=-99; s.xtail=False; s.xrest=-99; s.xidle=1; s.xr=[]
class Model:
    def __init__(s,prog,phase=1,aw=9,table=None,seed=1,ver=7,lag=3):
        s.lag=lag; s.eng={}                       # V2 shift engines: clock -> [(mask, value)], applied after everything else
        u=sorted(set((table or {}).values())); s.pr={i+1:v for i,v in enumerate(u)}; s.sel={t:u.index(v)+1 for t,v in (table or {}).items()}
        # ver 1-3: one pending write per pin, a newer write replaces it.
        # ver 4+ : one delayed write per thread, landed early if a newer write needs its place or pin.
        s.ver=ver; s.l13=ver>=7; s.slow=[None]*4; s.clash=0; s.clash_at={}
        s.tab=table or {}; s.seed=(0x1000|seed&0xfff) if s.l13 else (seed or 1); s.lf=s.lf1=s.seed; s.pin={}; s.land=[]; s.one=s.dm=0; s.n=0x1ff; s.c=0; s.stp=False
        s.m=prog; s.phase=phase; s.am=(1<<aw)-1
        s.th=[Thread(k,k<<(aw-2)) for k in range(4)]
        s.P={}; s.po=0xffff; s.oe=0; s.wr={}; s.txp={}; s.rxp={}; s.rxh={}; s.ev={}; s.live=False
    def edge(s,j):                     # edges visible to the pending logic at clock j
        a,b=s.P.get(j-1,M16),s.P.get(j-2,M16); return a&~b&M16, ~a&b&M16
    def step(s,n,now,pin,run,txd,txv,rxr,cfg=None):
        """pin/run/txd/txv/rxr are the values sampled by edge n. Returns outputs visible after edge n."""
        s.P[n]=pin; s.P.pop(n-12,None)
        # table port write sampled by this edge: cfg=(address,base,mask)
        nxt=lambda l:(l>>1)^((0x1C80 if s.l13 else 0xB400) if l&1 else 0)
        s.lf1=s.lf
        if cfg and cfg[0]==0 and (s.dm or not run): s.lf=0x1000|cfg[1]<<6|cfg[2]; s.c=0; s.seed=s.lf
        elif s.dm:
            if s.c: s.lf=nxt(s.lf)
        elif run: s.lf=nxt(s.lf)
        elif not s.l13: s.lf=s.seed
        if s.c: s.c-=1
        if cfg and 1<=cfg[0]<=3: s.pr[cfg[0]]=(cfg[1],[0,1,3,7,15,31,31,31][cfg[2]&7])
        if cfg and cfg[0]==4:
            v=cfg[2]<<6|cfg[1]
            for t in range(1,7): s.sel[t]=v>>2*(t-1)&3
        if cfg and cfg[0]==5: s.sel[7]=cfg[1]&3
        if cfg and cfg[0]==6: s.clash=0
        if cfg and cfg[0]==7: s.n=(cfg[2]&3)<<6|cfg[1]; s.dm=cfg[2]>>4&1; s.one=cfg[2]>>5&1
        s.clash|=s.clash_at.pop(n,0)
        due=s.land+[(i,s.pin.pop(i)) for i in [i for i,q in s.pin.items() if q[0]==n]]; s.land=[]
        for i,(_,v,isoe) in due:                                     # delayed writes landing now
            if isoe: s.oe=s.oe&~(1<<i)|v<<i
            else: s.po=s.po&~(1<<i)|v<<i
        for q in range(4):
            if s.slow[q] and s.slow[q][0]==n: s.wr.setdefault(n,[]).append(s.slow[q][1:]); s.slow[q]=None
        for m,v,isoe in s.wr.pop(n,()):
            if isoe: s.oe=s.oe&~m|v&m
            else: s.po=s.po&~m|v&m
        for m,f in s.eng.pop(n,()): s.po=s.po&~m|(m if f() else 0)
        for h in s.th:
            if h.xrest==n: h.xidle=s.po>>4*h.k&1       # engine starts from rest: the clock line's level two clocks before the first bit
            for q in h.xr:
                if n in q['at']: q['v']=q['v']<<1|pin>>4*h.k+2&1
        for k,v in s.rxh.pop(n,()): s.th[k].rx=v
        txp,rxp=s.txp.pop(n,0),s.rxp.pop(n,0)
        k=now&3
        if k==0 and run: s.live=True
        if s.live: s.slot(n,now,s.th[k],txd,txv,rxr)
        return s.po,s.oe,txp,rxp,sum(t.rx<<8*i for i,t in enumerate(s.th))
    def collect(s,n,h):                # fold in edges and flags from clocks n-5 .. n-2
        for j in range(n-5,n-1):
            r,f=s.edge(j); hit=[b for b in range(4) if r>>4*h.k+b&1]+[4+b for b in range(4) if f>>4*h.k+b&1]
            for e in hit+[8+x for x in s.ev.get(j,())]:
                if not (j==n-5 and e==h.cleared): h.pend.setdefault(e,[]).append(j)
        h.cleared=None
    def slot(s,n,now,h,txd,txv,rxr):
        s.collect(n,h); s.ev.pop(n-9,None)
        ir=s.m[h.pc]; op=ir>>12; nx=(h.pc+1)&s.am; T,X=h.t,h.x; ph=h.ph; cur=ph
        pin=s.P.get(n-6+ph if s.phase else n-2,M16)>>4*h.k&15
        tag=(ir>>9&7) if op==0 else (ir>>4&7) if op==1 else 0
        sel=s.sel.get(tag,0) if tag else 0; lo,mk=s.pr.get(sel,(0,0)) if sel else (0,0); L=s.lf
        rnd=(L>>12&1)<<4|(L>>9&1)<<3|(L>>6&1)<<2|(L>>3&1)<<1|(L&1); off=lo+(rnd&mk)
        delayed=sel!=0
        def writes():                       # called once for each slot that really writes a pin
            nonlocal delayed
            if s.one and sel==1 and s.n!=0: delayed=False
            if sel==1 and s.n!=0x1ff: s.n=(s.n-1)&0x1ff
            if delayed and mk and s.dm: s.c=4      # four steps follow, starting with the next clock edge
        def write(mask,val,oe):
            if s.ver>=4:
                if not mask: return
                writes()
                M,V=mask<<4*h.k,val<<4*h.k; p=s.slow[h.k]
                if p and (delayed or p[1]&M):          # overtaken: land now, before the new write can
                    if p[0]!=n+1: s.clash_at[n+1]=1
                    s.wr.setdefault(n+1,[]).append(p[1:]); s.slow[h.k]=None
                if delayed: s.slow[h.k]=(n+2+cur+off,M,V,oe)
                else: s.wr.setdefault(n+2+cur,[]).append((M,V,oe))
                return
            if s.phase:                # one pending write per pin; a newer one replaces it
                for b in range(4):
                    if not mask>>b&1: continue
                    i=4*h.k+b
                    if i in s.pin and s.pin[i][0]==n+1: s.land.append((i,s.pin.pop(i)))
                    elif i in s.pin: s.clash_at[n+1]=1
                    s.pin[i]=(n+2+cur+off,val>>b&1,oe)
                return
            s.wr.setdefault(n+2+cur if s.phase else n+1,[]).append((mask<<4*h.k,val<<4*h.k,oe))
        def clear(e):                  # an edge at clock n-1 is swallowed by this clear too
            h.pend.pop(e,None); h.cleared=e
        a=ir&s.am
        if op==0: write(ir>>4&15,ir&15,ir>>8&1)
        elif op==1:
            b=h.osr>>7 if ir&4 else h.osr&1
            if ir&8: write(1<<(ir&3),0 if b else 15,1)
            else: write(1<<(ir&3),15 if b else 0,0)
            h.osr=(h.osr<<1)&255 if ir&4 else h.osr>>1
        elif op==2:
            b=pin>>(ir&3)&1; h.isr=(h.isr<<1&255)|b if ir&4 else b<<7|h.isr>>1
        elif op==3:
            tgt=(h.t+(ir&0xfff))&M16; left=(tgt-now)&M16; late=left>>15
            if late or left<=(3 if s.phase else 0): h.t=tgt; h.ph=left if (s.phase and not late) else 0
            else: nx=h.pc
        elif op==4:
            e=ir&15; js=h.pend.get(e)
            if js:
                age=n-2-js[-1] if e<8 else 0
                if age>3: age=0
                if ir&16:
                    g=(now-(age if s.phase else 0)-h.t)&M16; h.isr=min(g,255)
                h.t=(now-(age if s.phase else 0))&M16; h.ph=3-age if s.phase else 0; clear(e)
            else: nx=h.pc
        elif op==5: h.x=ir&255
        elif op==6:
            h.x=(X-1)&255
            if X!=1: nx=a
        elif op==7: nx=a
        elif op==8:
            if (pin>>(ir>>9&3)&1)==(ir>>11&1): nx=a
        elif op==9:
            if txv>>h.k&1: h.osr=txd>>8*h.k&255; s.txp[n+1]=1<<h.k; h.t=now; h.ph=0
            else: nx=h.pc
        elif op==10:
            if rxr>>h.k&1: s.rxp[n+1]=1<<h.k; s.rxh.setdefault(n+1,[]).append((h.k,h.isr))
            else: nx=h.pc
        elif op==11: s.ev.setdefault(n,[]).append(ir&3)
        elif op==12: clear(ir&15)
        elif op==13 and not ir>>11&1:
            if h.xb>n: nx=h.pc                         # a byte is already waiting behind the running one
            else: s.xfer(n,h,ir,ph)
        elif op==13:
            got=[q for q in h.xr if q['end']+s.lag<=n]
            if got:
                v=got[-1]['v']; h.isr=v if ir>>8&1 else int(f'{v:08b}'[::-1],2); h.xr=[q for q in h.xr if q['end']+s.lag>n+1]
            else: nx=h.pc
        elif op==14: h.osr=ir&255
        h.pc=nx

    def xfer(s,n,h,ir,ph):
        """One byte. Bit i is on the pin from clock b0+i*bit. Its input sample is the pad value just before the next bit replaces it."""
        fm,var,nb,w=ir>>9&3,ir>>7&1,(ir>>4&7)+1,(ir&15)+1; d=h.osr if ir>>8&1 else int(f'{h.osr:08b}'[::-1],2)
        bit=w*(2 if fm>=2 else 1); b0=max(n+3+ph,h.xe)     # h.xe: where the byte before it ends
        if b0>h.xe+h.xtail: h.xrest=b0-2
        def put(c,p,f): s.eng.setdefault(c,[]).append((1<<4*h.k+p,f))
        for i in range(nb):
            v=d>>(7-i)&1; c=b0+i*bit
            if fm<3: put(c,1,lambda v=v:v)
            if fm==1: put(c,0,lambda v=v:v if var else 1-v)
            for q in (0,1) if fm>1 else ():
                if fm==2: put(c+q*w,0,lambda q=q: h.xidle^q^var)
                else: x=v^(q==var); put(c+q*w,1,lambda x=x:x); put(c+q*w,0,lambda x=x:1-x)
        h.xb=b0; h.xe=b0+nb*bit; h.xtail=fm==2 and not var
        if h.xtail: put(h.xe,0,lambda: h.xidle)
        h.xr.append({'end':h.xe,'at':[b0+(i+1)*bit for i in range(nb)],'v':0})
