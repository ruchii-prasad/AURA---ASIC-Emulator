"""Rehearsal of the bench demonstration: whole chip, host port, models of a 24C02-style EEPROM and an SPI flash."""
import cocotb, random
from test_chip import Chip,start,note
import aura_frames as F, characterize as K
from aura_asm import *
class Eeprom:
    """Random read and byte write at address 0xA0. need_r / need_f: clocks of data setup needed for rising / falling SDA."""
    def __init__(s,need_r=6,need_f=6,abytes=1): s.ab=abytes; s.nr,s.nf=need_r,need_f; s.mem=[(7*i+3+(i>>8)*29)&255 for i in range(32768 if abytes==2 else 256)]; s.sc=s.sd=1; s.old=1; s.ch=-999; s.pull=0; s.on=0; s.setup=[]; s.ptr=0
    def __call__(s,b):
        low=(b.oe&~b.po); scl=int(not low&1); sda=int(not low>>1&1 and not s.pull)
        if sda!=s.sd: s.old=s.sd; s.ch=b.n
        if s.sc and scl and sda!=s.sd: s.on=int(not sda); s.n=s.v=0; s.byte=0; s.rd=0; s.pull=0
        elif s.on and scl and not s.sc:
            s.n+=1
            if s.n<=8 and not s.rd:
                su=b.n-s.ch; s.setup.append(su); s.v=(s.v<<1|(s.old if su<(s.nr if sda else s.nf) else sda))&255
        elif s.on and s.sc and not scl:
            if s.rd:
                if s.n==9: s.on=0; s.pull=0
                elif s.n<8: s.pull=int(not s.out>>(7-s.n)&1)
                else: s.pull=0
            elif s.n==8:
                a=1
                if s.byte==0: a=s.v>>1==0x50; s.dir=s.v&1
                elif s.byte<=s.ab: s.ptr=((s.ptr<<8|s.v) if s.byte>1 else s.v)%len(s.mem)
                else: s.mem[s.ptr]=s.v
                s.pull=int(a)
                if not a: s.on=0
            elif s.n==9:
                s.pull=0; s.n=0; s.v=0
                if s.byte==0 and s.dir: s.rd=1; s.out=s.mem[s.ptr]; s.pull=int(not s.out>>7&1)
                s.byte+=1
        s.sc,s.sd=scl,sda; b.pin=b.pin&~3|scl|sda<<1
class Flash:
    """Answers 0x9F with a three-byte identity. Data must settle `need` clocks before the clock rises."""
    def __init__(s,need=1): s.need=need; s.c=0; s.cs=1; s.m=0; s.ch=0; s.old=0; s.q=0; s.setup=[]
    def __call__(s,b):
        c,m,cs=b.po>>8&1,b.po>>9&1,b.po>>11&1
        if m!=s.m: s.old=s.m; s.ch=b.n
        if s.cs and not cs: s.n=s.v=0
        if not cs and c and not s.c:
            su=b.n-s.ch; s.setup.append(su); s.v=s.v<<1|(s.old if su<s.need else m); s.n+=1
            if s.n==8: s.id=0xEF4016 if s.v&255==0x9F else 0
        if not cs and s.c and not c and s.n>=8: s.q=s.id>>(23-(s.n-8))&1 if s.n<32 else 0
        s.c,s.m,s.cs=c,m,cs; b.pin=b.pin&~(1<<10)|s.q<<10
async def run(c,g):
    try: f=next(g)
    except StopIteration as e: return e.value
    while True:
        r=await c.xfer(f)
        try: f=g.send(r)
        except StopIteration as e: return e.value
Q=38; READ=[0xA0,0x2A,0xA1]; GOOD=[(0,7),(7*0x2A+3)&255]             # acknowledge bits, then data
async def bring_up(dut,ee,fl):
    c=start(dut,4); await c.boot()
    await c.load({**i2c_read(0,Q),**spi_frame(256,12,4)},{(0,0):"uio0",(0,1):"uio1",(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3"},wired=(0,1),table=F.choose({DATA:1})); await c.step(50)
    c.dev=[ee,fl]; fl.cs=1; return c
@cocotb.test()
async def m1_programs_talk_to_the_models(dut):
    ee,fl=Eeprom(),Flash(); c=await bring_up(dut,ee,fl)
    for a in (0,1,0x2A,0xFF): r=await run(c,K.transact(0,[0xA0,a,0xA1],2)); assert r[0]&7==0 and r[1]==(7*a+3)&255,(a,r)
    r=await run(c,K.transact(2,[0x9F,0,0,0],4)); assert r[1:]==[0xEF,0x40,0x16],r
    c.dev=[]; await c.xfer(F.control(0,1)); await c.xfer(F.control(0)); await c.load(i2c_write(0,Q),{(0,0):"uio0",(0,1):"uio1"},wired=(0,1)); await c.step(50); c.dev=[ee]; r=await run(c,K.transact(0,[0xA0,9,0x5C],1)); assert r[0]&7==0 and ee.mem[9]==0x5C
    note("m1","EEPROM read and write, flash identity")
@cocotb.test()
async def m2_i2c_measurement(dut):
    """Global limit, per-edge limits with different needs for rising and falling data, sharpness, and time per trial."""
    ee,fl=Eeprom(14,6),Flash(); c=await bring_up(dut,ee,fl); r=await run(c,K.transact(0,READ,2)); assert K.same(r,GOOD); good=GOOD; Z=ee.setup[-24:]
    n0=c.n; g,n=await run(c,K.limit(0,READ,good,0,60)); t1=(c.n-n0)/n
    bits=[x>>(7-i)&1 for x in READ for i in range(8)]; m=await run(c,K.edge_map(0,READ,good,60,range(24)))
    need={}
    for e in range(24):
        if m[e]<60: need.setdefault("rising" if bits[e] else "falling",set()).add(Z[0]-m[e])             # the program gives every bit the same setup
    n0=c.n; r=await run(c,K.transact(0,READ,2)); t2=c.n-n0
    note("m2",{"all edges: limit":g,"zero-delay setup":Z[0],"limit of each edge (60 = no failure seen)":list(m.values()),"setup need found":{k:sorted(v) for k,v in need.items()},"clocks per trial, host included":round(t1),"clocks for the transaction alone":t2})
    assert need=={"rising":{14},"falling":{6}},need
@cocotb.test()
async def m3_random_runs_are_explained(dut):
    """Fuzz with per-draw random. Every failing seed is explained by the delays the host computed, and it fails again when repeated."""
    ee,fl=Eeprom(20,6),Flash(); c=await bring_up(dut,ee,fl); good=GOOD; await run(c,K.transact(0,READ,2)); Z=ee.setup[-24:]; bits=[x>>(7-i)&1 for x in READ for i in range(8)]
    bad=await run(c,K.fuzz(0,READ,good,0,15,range(100,124))); ok=0; pred=set()
    chg=[e for e in range(24) if Z[e]<100]
    for s in range(100,124):
        D=F.random_delays(s,24,0,15)
        if any(Z[e]-D[e]<(20 if bits[e] else 6) for e in chg): pred.add(s)
    again=await run(c,K.fuzz(0,READ,good,4,31,bad)); note("m3",{"seeds":24,"failed":len(bad),"predicted to fail from the computed delays":len(pred),"same set":set(bad)==pred,"failed again":len(again)}); assert set(again)==set(bad)
@cocotb.test()
async def m4_spi_measurement(dut):
    ee,fl=Eeprom(),Flash(2); c=await bring_up(dut,ee,fl); r=await run(c,K.transact(2,[0x9F,0,0,0],4)); Z=fl.setup[:8]
    m=await run(c,K.edge_map(2,[0x9F,0,0,0],r,20,range(8))); note("m4",{"limit of each command bit":list(m.values()),"zero-delay setup":Z}); 
    for e in (1,3): assert Z[e]-m[e]==2,(e,Z,m)
@cocotb.test()
async def m5_waveform_for_the_guide(dut):
    """Records SCL and SDA of one EEPROM address byte: normal, and with edge 3 delayed by 24 clocks."""
    import json
    ee,fl=Eeprom(),Flash(); c=await bring_up(dut,ee,fl); out={}
    for name,f in (("normal",[F.profile(1,0),F.experiment(None)]),("edge 3 delayed by 24 clocks",[F.profile(1,24),F.experiment(3)])):
        for x in f: await c.xfer(x)
        c.log=[]; tr=[]; g=lambda b:tr.append(b.pin&3); c.dev.append(g); await run(c,K.transact(0,READ,2)); c.dev.remove(g); c.log=None
        k=next(i for i,v in enumerate(tr) if v&1 and not v>>1); out[name]=tr[k-40:k+1700]
    json.dump(out,open("build/wave.json","w")); note("m5","saved")
@cocotb.test()
async def m6_two_byte_address_campaign(dut):
    """The bench experiment on a model of an AT24C256: write one byte, read it, baseline, delay sweep on each edge, seeded random, repeat."""
    import json, experiment as X
    MEM=0x1234; ee,fl=Eeprom(14,6,2),Flash(); c=start(dut,4); await c.boot(); pads={(0,0):"uio0",(0,1):"uio1"}
    await c.load(i2c_write(0,Q,2),pads,wired=(0,1)); await c.step(50); c.dev=[ee]; r=await run(c,K.transact(0,[0xA0,MEM>>8,MEM&255,0x5A],1)); assert r[0]&15==0 and ee.mem[MEM]==0x5A
    c.dev=[]; await c.xfer(F.control(0,1)); await c.xfer(F.control(0)); await c.load(i2c_read(0,Q,2),pads,wired=(0,1),table=F.choose({DATA:1})); await c.step(50); c.dev=[ee]
    log=[]; data=X.read_cmd(0xA0,MEM); await run(c,X.campaign(0,data,0x5A,log.append,"model",edges=(0,1,2,3,8,11,24),delays=range(0,45,4),tries=1,seeds=range(12),window=15,base=10,baseline=5))
    base=[x for x in log if x["phase"]=="baseline"]; assert base[0]["fail"]==0 and base[0]["tries"]==5
    assert not any(x["conflict"] for x in log); lim=X.limits(log)
    r1={x["seed"]:x["fail"] for x in log if x["phase"]=="random" and x["pass"]==1}; r2={x["seed"]:x["fail"] for x in log if x["phase"]=="random" and x["pass"]==2}
    assert r1==r2 and 0<sum(r1.values())<12,(r1,r2)
    bits=[x>>(7-i)&1 for x in data for i in range(8)]
    rise={lim[e] for e in lim if e%8 and bits[e]>bits[e-1]}; fall={lim[e] for e in lim if e%8 and bits[e]<bits[e-1]}; assert (rise,fall)==({20},{28}),lim     # needs are 14 and 6 clocks: 8 apart
    open("build/m6_log.jsonl","w").write("\n".join(map(json.dumps,log))+"\n"); note("m6",{"limits":lim,"random failures":sum(r1.values()),"lines":len(log),"same twice":True})
