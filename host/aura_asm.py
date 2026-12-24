"""AURA assembler: each helper returns one 16-bit word; labels are resolved by prog(). Ready-made programs follow."""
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
# ---- programs for real parts. Thread pins: I2C 0=SCL 1=SDA; SPI 0=SCK 1=MOSI 2=MISO 3=CS; UART 0.
DATA,CLOCK,SELECT=1,2,3                 # tags: data edges, clock edges, chip-select edges
def _sb(l,Q): return [ldx(8),l,out(1,1,1,DATA),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(1,1,1),wdl(Q),djnz(l),
   setp(2,0,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),inp(1,1),setp(1,1,1),wdl(Q)]
_ST=lambda Q:[setp(2,2,1),wdl(Q),setp(1,1,1),wdl(Q)]
_SP=lambda Q:[setp(2,2,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(2,0,1),wdl(4*Q)]
def i2c_probe(b,Q):
    """Send one address byte. Reply: one byte, bit 0 = 0 if the part answered."""
    return prog(b,[setp(3,0),'s',pull(),clr(RISE)]+_ST(Q)+_sb('a',Q)+_SP(Q)+[push(),jmp('s')])
def i2c_read(b,Q):
    """EEPROM random read. Send: device address, memory address, device address+1. Reply: acknowledge bits (0 = all good in bits 2:0), data."""
    return prog(b,[setp(3,0),'s',pull(),clr(RISE)]+_ST(Q)+_sb('a',Q)+[pull()]+_sb('b',Q)
      +[setp(2,0,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q)]+_ST(Q)+[pull()]+_sb('c',Q)+[push(),ldx(8),
      'r',wdl(Q),setp(1,0,1),wev(RISE),wdl(Q),inp(1,1),wdl(Q),setp(1,1,1),wdl(Q),djnz('r'),push(),
      wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(1,1,1),wdl(Q)]+_SP(Q)+[jmp('s')])
def i2c_write(b,Q):
    """EEPROM byte write. Send: device address, memory address, data. Reply: acknowledge bits. Then wait 5 ms before the next access."""
    return prog(b,[setp(3,0),'s',pull(),clr(RISE)]+_ST(Q)+_sb('a',Q)+[pull()]+_sb('b',Q)+[pull()]+_sb('c',Q)+_SP(Q)+[push(),jmp('s')])
def spi_frame(b,H,n):
    """n bytes in one chip-select frame, mode 0. Send n bytes, reply n bytes."""
    p=[setp(1,0),'s',pull(),setp(8,0,tag=SELECT),wdl(H)]
    for i in range(n): p+=([pull()] if i else [])+[ldx(8),f'l{i}',out(1,1,tag=DATA),wdl(H),setp(1,1,tag=CLOCK),inp(2,1),wdl(H),setp(1,0),djnz(f'l{i}'),push()]
    return prog(b,p+[wdl(H),setp(8,8,tag=SELECT),wdl(4*H),jmp('s')])
