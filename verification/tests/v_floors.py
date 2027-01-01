"""Speed floors: measured floors of the real RTL at the core's pins. Adds nothing to the design; uses only existing instructions."""
import cocotb, random
from test_core import new, clock, note, setpin, S, rnd, UartSource
from programs import *
E1=lambda d:[i for i in range(1,len(d)) if d[i]!=d[i-1]]
class Rec:
    def __init__(s,i): s.i=i; s.d=[]
    def __call__(s,b): s.d.append(b.po>>s.i&1)
def tx8(b,idle=1):
    """gapless 8 clocks per bit, unrolled: one free slot after each OUT, used by PULL and JMP"""
    p=[setp(1,idle),pull(),jmp('q'),'p',out(0,1),pull(),'q']
    for i in range(6): p+=[out(0,1),NOP]
    return prog(b,p+[out(0,1),jmp('p')])
def tx4(b): return prog(b,[setp(1,1),'s',pull()]+[out(0,1)]*8+[jmp('s')])
def bits(bs): return [x>>k&1 for x in bs for k in range(7,-1,-1)]
@cocotb.test()
async def a1_tx_floor(dut):
    clock(dut); R={}
    for B in (8,12,16,20):
        d=[0x55]+rnd(30); b=await new(dut,txk(0,B)); r=Rec(0); await b.run(30); b.dev=[r]; b.tx[0]=list(d); await b.run(B*8*len(d)+100)
        e=E1(r.d); got=r.d[e[0]+B//2::B][:8*len(d)]; R[f"unrolled {B}"]=bool(got==bits(d) and {(x-e[0])%B for x in e}=={0})
    d=[0x55]*10; b=await new(dut,tx4(0)); r=Rec(0); await b.run(30); b.dev=[r]; b.tx[0]=list(d); await b.run(600); e=E1(r.d); R["burst4 spacings"]=sorted({y-x for x,y in zip(e,e[1:])})
    note("a1_tx_gapless_ok",R)
@cocotb.test()
async def a2_existing_loop_floor(dut):
    """how fast does the repository's own rolled `line` loop go"""
    from protocols2 import line
    clock(dut); R={}
    for B in (16,20,24,28):
        d=[0x55]+rnd(20); w=line.__wrapped__ if hasattr(line,'__wrapped__') else None
        p=prog(0,[setp(1,0),'s',pull(),ldx(7),'l',out(0,1,tag=DATA)]+wait(B)+[djnz('l'),out(0,1,tag=DATA)]+wait(B-8)+[jmp('s')])
        b=await new(dut,p); r=Rec(0); await b.run(30); b.dev=[r]; b.tx[0]=list(d); await b.run(B*8*len(d)+300); e=E1(r.d); R[B]={(x-e[0])%B for x in e}=={0} and r.d[e[0]+B//2-B::B][1:]==r.d[e[0]+B//2::B] and len(e)>20
    note("a2_rolled_line_loop_ok",R)
def spi_w(b): # write only, mode 0: 3 slots per bit
    p=[setp(9,8),'s',pull(),setp(8,0)]
    return prog(b,p+['n']+[x for i in range(8) for x in (out(1,1),setp(1,1),setp(1,0))]+[pull(),jmp('n')])
def spi_rw(b,late=0):
    p=[setp(9,8),'s',pull(),setp(8,0)]
    return prog(b,p+['n']+[x for i in range(8) for x in ((out(1,1),setp(1,1),inp(2,1),setp(1,0)))]+[push(),pull(),jmp('n')])
@cocotb.test()
async def a3_spi_unrolled(dut):
    clock(dut); R={}
    for nm,f in (("write only",spi_w),("read and write",spi_rw)):
        for lag in range(0,9):
            tx=rnd(40); an=rnd(40); ab=bits(an)+[0]*8; s={"c":0,"i":0,"cs":1}; got=[]; q=[ab[0]]*(lag+1)
            def dev(b):
                c=b.po&1; cs=b.po>>3&1
                if not cs and c and not s["c"]: got.append(b.po>>1&1)
                if not cs and s["c"] and not c: s["i"]+=1
                s["c"]=c; q.append(ab[min(s["i"],len(ab)-1)]); q.pop(0); setpin(b,2,q[0])
            b=await new(dut,f(0)); await b.run(20); b.dev=[dev]; b.tx[0]=list(tx); n0=b.n; await b.run(6000)
            ok=got[:len(tx)*8]==bits(tx); okr=b.rx[0][:len(tx)]==an if f is spi_rw else None
            if lag==0: R[nm]={"mosi_ok":ok}
            if f is spi_w: break
            if okr: R[nm]["miso_ok_up_to_lag_clocks"]=lag
        b=await new(dut,f(0)); c=[0,0]
        def cnt(b):
            if b.po&1 and not c[1]: c[0]+=1
            c[1]=b.po&1
        await b.run(20); b.dev=[cnt]; b.tx[0]=[0x5A]*900; await b.run(6000); R[nm]["bytes_in_6000_clocks"]=c[0]//8
    note("a3_spi_unrolled",R)
def uart_rx_u(b,B):
    """unrolled receiver: one WDL and one IN per bit, no start-bit check"""
    h=B+B//2; p=['s',wev(FALL)]
    for i in range(8): p+=[wdl(h if i==0 else B),inp(0)]
    return prog(b,p+[push(),clr(FALL),jmp('s')])
@cocotb.test()
async def b1_uart_rx_floor(dut):
    """back-to-back 8N1 frames, 64 random bytes, every start phase 0-3"""
    clock(dut); R={"existing":{}, "unrolled":{}}
    for nm,f in (("existing",uart_rx),("unrolled",uart_rx_u)):
        for B in (6,7,8,9,10,11,12,13,14,15,16,18,20,24):
            ok=True
            for ph in range(4):
                d=rnd(48); line=[1]*(40+ph)+[v for x in d for v in [0]*B+[x>>k&1 for k in range(8) for _ in range(B)]+[1]*B]+[1]*80
                try: p=f(0,B)
                except AssertionError: ok=False; break
                b=await new(dut,p); b.dev=[lambda b,l=line: setpin(b,0,l[b.n] if b.n<len(l) else 1)]; await b.run(len(line)+60); ok&=b.rx[0]==d
            R[nm][B]=ok
    note("b1_uart_rx_ok_at_bit_clocks",R)
@cocotb.test()
async def b2_uart_tx_floor(dut):
    clock(dut); R={}
    for B in range(6,26):
        d=rnd(20); b=await new(dut,uart_tx(0,B)); r=Rec(0); await b.run(30); b.dev=[r]; b.tx[0]=list(d); await b.run(B*12*len(d)+800)
        i=0; out_=[]; x=r.d
        while True:
            while i<len(x) and x[i]: i+=1
            if i+10*B>len(x): break
            out_.append(sum(x[i+B+B//2+k*B]<<k for k in range(8))); ok=x[i+9*B+B//2]; i+=9*B+B//2
        R[B]=out_[:len(d)]==d
    note("b2_uart_tx_ok_at_bit_clocks",R)
@cocotb.test()
async def b3_sampler(dut):
    """gapless sampling, 8 clocks per sample"""
    clock(dut); p=['s']
    for i in range(6): p+=[inp(0,1),NOP]
    p+=[inp(0,1),jmp('t')]; pr=prog(0,['a',jmp('s')]+p+['t',inp(0,1),push(),'z'][:3]+[jmp('u')])if 0 else prog(0,[jmp('s'),'t',inp(0,1),push()]+p)
    d=rnd(40); bb=bits(d); best=0
    for ph in range(8):
        b=await new(dut,pr); b.dev=[lambda b: setpin(b,0,bb[(b.n-ph)//8] if 0<=(b.n-ph)//8<len(bb) else 0)]; await b.run(8*len(bb)+80); g=bits(b.rx[0]); s="".join(map(str,g)); best+="".join(map(str,bb[8:-16])) in s
    note("b3_sampler_8clk_phases_ok_of_8",best)
@cocotb.test()
async def b4_pulse_measure(dut):
    """WEV gap: shortest high pulse whose width is reported exactly, and shortest continuous edge spacing"""
    clock(dut); R={"single":{}, "continuous":{}}; X={}
    def wave(w,lo,ph):
        def f(b):
            t=b.n-60-ph; setpin(b,0,int(t>=0 and t%(w+lo)<w))
        return f
    for w in range(1,24):
        seen=set(); n=9
        for ph in range(4):
            b=await new(dut,prog(0,[pull(),clr(RISE),clr(FALL),'s',wev(RISE),wev(FALL,1),push(),jmp('s')])); setpin(b,0,0); await b.run(20); b.tx[0]=[0]; await b.run(40); b.dev=[wave(w,64,ph)]; await b.run(60+(w+64)*9); q=b.rx[0][1:]; seen|=set(q); n=min(n,len(q))
        R["single"][w]=seen=={w} and n>=5; X[w]=sorted(seen)[:5]
        seen=set()
        for ph in range(4):
            b=await new(dut,prog(0,[pull(),clr(RISE),clr(FALL),'s',wev(RISE,1),push(),wev(FALL,1),push(),jmp('s')])); setpin(b,0,0); await b.run(20); b.tx[0]=[0]; await b.run(40); b.dev=[wave(w,w,ph)]; await b.run(60+w*60); seen|=set(b.rx[0][4:])
        R["continuous"][w]=seen=={w}; X[f"c{w}"]=sorted(seen)[:5]
    note("b4_pulse_width_exact",R); note("b4_values_seen",X)
@cocotb.test()
async def b5_clocked_rx_floor(dut):
    """receive-only from an external clock: WEV, IN per bit, unrolled. Data changes at falling clock."""
    clock(dut); R={}; pr=prog(0,['s']+[x for i in range(8) for x in (wev(RISE),inp(1,1))]+[push(),jmp('s')])
    for P in range(8,33,2):
        ok=True
        for ph in range(4):
            d=rnd(20); bb=bits(d); H=P//2
            def dev(b):
                t=b.n-60-ph
                if t<0: setpin(b,0,0); setpin(b,1,bb[0]); return
                k=t//P; setpin(b,0,int(t%P>=H and k<len(bb))); setpin(b,1,bb[k] if k<len(bb) else 0)
            b=await new(dut,pr); setpin(b,0,0); b.dev=[dev]; await b.run(60+P*len(bb)+100); ok&=b.rx[0][-len(d):]==d
        R[P]=ok
    note("b5_clocked_rx_ok_at_clocks_per_bit",R)
@cocotb.test()
async def e1_words(dut):
    """program memory used by each existing protocol"""
    import protocols2 as q, aura_asm as a; c=60e6; clock(dut); await new(dut,idle(0))
    L=dict(uart_tx=uart_tx(0,521),uart_rx=uart_rx(0,521),spi_mode=a.spi_mode(0,14,0),spi_target=a.spi_target(0),i2c_read=a.i2c_read(0,34),i2c_write=a.i2c_write(0,34),i2c_target=a.i2c_target(0,0x50),onewire=a.onewire(0,60),ws2812=a.ws2812(0,c),swd_id=a.swd_id(0,14),can_stream=stream(0,240),nec=ir_unit(0,c/8),jtag=jtag_id(0,14),dht22=dht22(0,c/8),dmx=dmx512(0,c/8),mdio=mdio(0,14),dali=dali(0,c/8),i2s=i2s(0,40),sd=q.sd_command(0,40),cec=q.cec(0,c/8),wiegand=q.wiegand(0,c/8),nes=q.nes_pad(0,c),line=q.line(0,24),tx8=tx8(0))
    note("e1_program_words",{k:len(v) for k,v in L.items()})
