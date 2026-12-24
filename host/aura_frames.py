"""AURA host protocol: each function returns the bytes of one SPI frame. Used by the simulation and by the PC tool."""
SIZES={0:0,1:1,3:2,7:3,15:4,31:5}                   # random window in clocks -> code
PADS={**{f"uio{i}":i for i in range(8)},**{f"uo{i}":8+i for i in range(7)},**{f"ui{i}":15+i for i in range(4)},"ui7":19}
def control(run,reset=0): return bytes([0x00,run|reset<<1])
def program(words):
    """words: {address: word}. One frame for each unbroken run of addresses."""
    out=[]; last=None
    for a in sorted(words):
        if last is None or a!=last+1: out.append(bytearray([0x10,a>>8,a&255]))
        out[-1]+=bytes([words[a]>>8,words[a]&255]); last=a
    return [bytes(x) for x in out]
def profile(n,base,window=0): assert 1<=n<=3 and 0<=base<64; return bytes([0x20|n,base,SIZES[window]])
def choose(tags):
    """tags: {tag 1-7: profile 0-3}. Tags left out are not delayed."""
    m=sum(p<<2*(t-1) for t,p in tags.items()); return [bytes([0x24,m&63,m>>6&63]),bytes([0x25,m>>12,0])]
def seed(v): return bytes([0x20,v>>6&63,v&63])
def clear_flag(): return bytes([0x26,0,0])
def connect(pad,thread,pin,drive=0): return bytes([0x30,PADS[pad],16|drive<<5|thread<<2|pin])
def disconnect(pad): return bytes([0x30,PADS[pad],0])
def send(thread,data): return bytes([0x40|thread])+bytes(data)
def receive(thread,n): return bytes([0x50|thread])+bytes(n+1)     # reply[1] = number waiting, then data
def status(thread=0): return bytes([0x60|thread,0,0,0,0])
def parse_status(r): return dict(rx_waiting=r[1]>>4,tx_full=r[1]&15,tx_level=r[2]>>4&7,rx_level=r[2]&7,run=r[3]&1,clash=r[3]>>1&1,tx_dropped=r[3]>>2&1,id=r[4])
def experiment(edge=None,per_draw=False): 
    """edge=N: delay only write number N (from this frame on) of those using profile 1. per_draw: random delays follow the seed, not the clock."""
    n=edge or 0; assert 0<=n<256; return bytes([0x27,n&63,n>>6|per_draw<<4|(edge is not None)<<5])
def random_delays(seedval,count,base,window):
    """The delays the chip will use, in order, after seed(seedval) in per-draw mode."""
    l=0x1000|seedval&0xfff; o=[]
    for _ in range(count):
        o.append(base+(((l>>12&1)<<4|(l>>9&1)<<3|(l>>6&1)<<2|(l>>3&1)<<1|(l&1))&window))
        for _ in range(4): l=(l>>1)^(0x1C80 if l&1 else 0)
    return o
