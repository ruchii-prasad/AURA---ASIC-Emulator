"""Tiny assembler: each helper returns one 16-bit word; labels resolved by prog()."""
RISE,FALL,FLAG=0,4,8
def setp(mask,val,oe=0,tag=0): return tag<<9|oe<<8|mask<<4|val
def out(pin,msb=0,od=0,tag=0): return 1<<12|tag<<4|od<<3|msb<<2|pin
def inp(pin,msb=0): return 2<<12|msb<<2|pin
def wdl(n): assert 0<=n<4096; return 3<<12|n
def wev(e,gap=0): return 4<<12|gap<<4|e
def ldx(n): return 5<<12|n
def pull(): return 9<<12
def push(): return 10<<12
def raise_(f): return 11<<12|f
def clr(e): return 12<<12|e
def djnz(l): return (6<<12,l)
def jmp(l): return (7<<12,l)
def jpin(pin,pol,l): return (8<<12|pol<<11|pin<<9,l)
def prog(base,items):
    lab,words={},[]
    for i in items:
        if isinstance(i,str): lab[i]=base+len(words)
        else: words.append(i)
    return {base+k:(w[0]|lab[w[1]] if isinstance(w,tuple) else w) for k,w in enumerate(words)}
def uart_tx(b,B): return prog(b,['s',pull(),setp(1,0),ldx(8),'l',wdl(B),out(0),djnz('l'),wdl(B),setp(1,1),wdl(B),jmp('s')])
def uart_rx(b,B): return prog(b,['s',clr(FALL),wev(FALL),ldx(8),wdl(B//2),'l',wdl(B),inp(0),djnz('l'),push(),wdl(B),jmp('s')])
def spi(b,H): return prog(b,[setp(1,0),'s',pull(),setp(8,0),ldx(8),'l',out(1,1),wdl(H),setp(1,1),inp(2,1),wdl(H),setp(1,0),djnz('l'),push(),setp(8,8),jmp('s')])
def i2c(b,Q): return prog(b,[setp(3,0),'s',pull(),clr(RISE),setp(2,2,1),wdl(Q),setp(1,1,1),ldx(8),
   'b',out(1,1,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(1,1,1),wdl(Q),djnz('b'),
   setp(2,0,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),inp(1,1),setp(1,1,1),wdl(Q),
   setp(2,2,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(Q),setp(2,0,1),push(),jmp('s')])
def idle(b): return prog(b,['s',jmp('s')])
