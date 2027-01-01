"""AURA assembler: each helper returns one 16-bit word; labels are resolved by prog(). Ready-made programs follow."""
RISE,FALL,FLAG=0,4,8
def setp(mask,val,oe=0,tag=0): return tag<<9|oe<<8|mask<<4|val
def out(pin,msb=0,od=0,tag=0): return 1<<12|tag<<4|od<<3|msb<<2|pin
def inp(pin,msb=0): return 2<<12|msb<<2|pin
def wdl(n): assert 0<=n<4096; return 3<<12|n
def wait(n):
    """WDL holds 12 bits. Longer waits become several WDL words (one extra slot each, no timing error)."""
    o=[]
    while n>4095: o.append(wdl(4095)); n-=4095
    return o+[wdl(n)]
def wev(e,gap=0): return 4<<12|gap<<4|e
def ldx(n): return 5<<12|n
def pull(): return 9<<12
def push(): return 10<<12
def raise_(f): return 11<<12|f
def clr(e): return 12<<12|e
# ---- V2: shift engine. fmt 0 plain, 1 with inverted data on pin 0, 2 clocked, 3 Manchester. c = clocks per bit, or per half bit in fmt 2 and 3
def xfer(fmt,c,n=8,msb=1,var=0): assert 1<=c<=16 and 1<=n<=8; return 13<<12|fmt<<9|msb<<8|var<<7|(n-1)<<4|(c-1)
def xrd(msb=1): return 13<<12|1<<11|msb<<8
def ldo(v): return 14<<12|v
def djnz(l): return (6<<12,l)
def jmp(l): return (7<<12,l)
def jpin(pin,pol,l): return (8<<12|pol<<11|pin<<9,l)
def prog(base,items):
    lab,words={},[]
    for i in items:
        if isinstance(i,str): assert i not in lab,f'label {i} twice'; lab[i]=base+len(words)
        elif isinstance(i,list): words+=i
        else: words.append(i)
    assert base%128+len(words)<=512-base//128*128, 'program too long'
    return {base+k:(w[0]|lab[w[1]] if isinstance(w,tuple) else w) for k,w in enumerate(words)}
def uart_tx(b,B): return prog(b,['s',pull(),setp(1,0),ldx(8),'l',wait(B),out(0),djnz('l'),wait(B),setp(1,1),wait(B),jmp('s')])
def uart_rx(b,B): return prog(b,['s',clr(FALL),wev(FALL),ldx(8),wait(B//2),'l',wait(B),inp(0),djnz('l'),push(),wait(B),jmp('s')])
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
def i2c_read(b,Q,abytes=1):
    """EEPROM random read. abytes = memory-address bytes: 1 for 24C02 to 24C16, 2 for 24C32 and larger such as AT24C256.
    Send: device address, memory address (high byte first), device address+1. Reply: acknowledge bits (0 = all good in the low abytes+2 bits), data."""
    p=[setp(3,0),'s',pull(),clr(RISE)]+_ST(Q)+_sb('a',Q)
    for i in range(abytes): p+=[pull()]+_sb(f'b{i}',Q)
    return prog(b,p+[setp(2,0,1),wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q)]+_ST(Q)+[pull()]+_sb('c',Q)+[push(),ldx(8),
      'r',wdl(Q),setp(1,0,1),wev(RISE),wdl(Q),inp(1,1),wdl(Q),setp(1,1,1),wdl(Q),djnz('r'),push(),
      wdl(Q),setp(1,0,1),wev(RISE),wdl(2*Q),setp(1,1,1),wdl(Q)]+_SP(Q)+[jmp('s')])
def i2c_write(b,Q,abytes=1):
    """EEPROM byte write. Send: device address, memory address (high byte first), data. Reply: acknowledge bits. Then wait 5 ms before the next access."""
    p=[setp(3,0),'s',pull(),clr(RISE)]+_ST(Q)+_sb('a',Q)
    for i in range(abytes+1): p+=[pull()]+_sb(f'b{i}',Q)
    return prog(b,p+_SP(Q)+[push(),jmp('s')])
def spi_frame(b,H,n):
    """n bytes in one chip-select frame, mode 0. Send n bytes, reply n bytes."""
    p=[setp(1,0),'s',pull(),setp(8,0,tag=SELECT),wdl(H)]
    for i in range(n): p+=([pull()] if i else [])+[ldx(8),f'l{i}',out(1,1,tag=DATA),wdl(H),setp(1,1,tag=CLOCK),inp(2,1),wdl(H),setp(1,0),djnz(f'l{i}'),push()]
    return prog(b,p+[wdl(H),setp(8,8,tag=SELECT),wdl(4*H),jmp('s')])
# ---- standard settings
def i2c_q(clk,khz):
    """Quarter period for the I2C programs. One bit takes 4Q clocks plus about 14 for the wait on the rising clock."""
    return max(8,-(-(round(clk/(khz*1e3))-14)//4))
def spi_mode(b,H,mode,n=1):
    """SPI controller, modes 0-3, n bytes per frame."""
    pol,pha=mode>>1,mode&1; p=[setp(1,pol),'s',pull(),setp(8,0,tag=SELECT),wdl(H)]
    for i in range(n):
        p+=([pull()] if i else [])+[ldx(8),f'l{i}']
        p+=[setp(1,1-pol,tag=CLOCK),out(1,1,tag=DATA),wdl(H),setp(1,pol),inp(2,1),wdl(H)] if pha else [out(1,1,tag=DATA),wdl(H),setp(1,1-pol,tag=CLOCK),inp(2,1),wdl(H),setp(1,pol)]
        p+=[djnz(f'l{i}'),push()]
    return prog(b,p+[wdl(H),setp(8,8,tag=SELECT),wdl(2*H),jmp('s')])
def spi_target(b):
    """AURA as an SPI peripheral, mode 0. Pins 0=SCK 1=MOSI 2=MISO 3=CS. Send the reply byte before the frame starts."""
    return prog(b,['s',pull(),clr(FALL+3),wev(FALL+3),clr(RISE),clr(FALL),ldx(8),out(2,1,tag=DATA),'l',wev(RISE),inp(1,1),wev(FALL),out(2,1,tag=DATA),djnz('l'),push(),jmp('s')])
def i2c_target(b,addr):
    """AURA as an I2C peripheral at a 7-bit address. Bytes written to it reach the host; bytes sent by the host answer reads.
    SCL is held low while a read waits for the host."""
    p=[setp(3,0),'s',setp(2,0,1),'t',clr(FALL+1),wev(FALL+1),jpin(0,0,'t'),'a',clr(RISE)]
    for i in range(7): p+=[wev(RISE),jpin(1,1-(addr>>(6-i)&1),'t')]
    p+=[wev(RISE),jpin(1,1,'rd'),'w',clr(FALL),wev(FALL),setp(2,2,1),wev(FALL),setp(2,0,1),clr(RISE),ldx(8),wev(RISE),inp(1,1),jpin(1,1,'o'),
        'z',jpin(0,0,'c'),jpin(1,1,'t'),jmp('z'),            # first bit is 0: a rising SDA while SCL is high is STOP
        'o',jpin(0,0,'c'),jpin(1,0,'a'),jmp('o'),            # first bit is 1: a falling SDA is a repeated START
        'c',ldx(7),'l',wev(RISE),inp(1,1),djnz('l'),push(),jmp('w'),
        'rd',clr(FALL),wev(FALL),setp(2,2,1),wev(FALL),'n',setp(1,1,1),pull(),out(1,1,1,DATA),setp(1,0,1),clr(FALL),ldx(7),'r',wev(FALL),out(1,1,1,DATA),djnz('r'),
        wev(FALL),setp(2,0,1),clr(RISE),wev(RISE),jpin(1,1,'t'),clr(FALL),wev(FALL),jmp('n')]
    return prog(b,p)
def onewire(b,us):
    """1-Wire controller on pin 0. us = clocks per microsecond. Send any byte for reset (reply bit 7 = 0 if a part is present), then each byte is written and read back at once."""
    return prog(b,[setp(1,0),'s',pull(),setp(1,1,1),wait(480*us),setp(1,0,1),wait(70*us),inp(0),push(),wait(410*us),
       'b',pull(),ldx(8),'l',setp(1,1,1),wait(6*us),out(0,0,1,DATA),wait(7*us),inp(0),wait(50*us),setp(1,0,1),wait(7*us),djnz('l'),push(),jmp('b')])
def ws2812(b,clk):
    """Addressable LEDs on pin 0, most significant bit first. Keep the queue filled; a gap over 50 us latches the colours.
    High 350 ns for a 0, 750 ns for a 1, low 583 ns after a 1. k = clocks the program itself needs before the next rise: 4 for DJNZ, 12 for JMP, PULL and LDX
    at the end of a byte. Checked at 60 and 27 MHz. Slower clocks cannot keep the low time at byte ends."""
    n=lambda ns: round(clk*ns*1e-9); bit=lambda k: [setp(1,1),wdl(n(350)+4),out(0,1,tag=DATA),wdl(n(400)),setp(1,0)]+[wdl(max(0,n(583)-k))]*(n(583)-k>7)
    return prog(b,[setp(1,0),'s',pull(),ldx(7),'l']+bit(4)+[djnz('l')]+bit(12)+[jmp('s')])
# ---- added in sprint 2: firmware only, no RTL change
def uart_rx_checked(b,B):
    """UART receiver that ignores start pulses shorter than half a bit and drops bytes with a low stop bit (then waits for the line to go high)."""
    return prog(b,['s',clr(FALL),wev(FALL),wait(B//2),jpin(0,1,'s'),ldx(8),'l',wait(B),inp(0),djnz('l'),wait(B),jpin(0,0,'x'),push(),jmp('s'),'x',jpin(0,0,'x'),jmp('s')])
def swd_id(b,H):
    """ARM serial wire debug: line reset, JTAG-to-SWD switch, line reset, then one register read. Pins 0=SWCLK 1=SWDIO.
    Send: 0x9E, 0xE7, 0x00, request (0xA5 reads the identity). Reply: 5 bytes = turnaround bit, 3 ACK bits, 32 data bits, parity, 3 idle bits, all least significant first."""
    hi=lambda l: [setp(2,2),ldx(60),l,wdl(H),setp(1,1),wdl(H),setp(1,0),djnz(l)]
    by=lambda l: [pull(),ldx(8),l,out(1),wdl(H),setp(1,1),wdl(H),setp(1,0),djnz(l)]
    rd=lambda l: [ldx(8),l,wdl(H),inp(1),setp(1,1),wdl(H),setp(1,0),djnz(l),push()]
    p=[setp(1,0),setp(1,1,1),'s',pull(),setp(2,2,1)]+hi('a')+by('b')[1:]+by('c')+hi('d')+by('e')+by('f')+[setp(2,0,1)]
    for i in range(5): p+=rd(f'r{i}')
    return prog(b,p+[jmp('s')])
def swd_parse(r):
    """-> (ack, value, parity is right). ack 1 = OK"""
    v=sum(x<<8*i for i,x in enumerate(r)); d=v>>4&0xffffffff; return v>>1&7,d,bin(d).count("1")%2==v>>36&1
