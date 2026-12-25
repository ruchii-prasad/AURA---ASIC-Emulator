#!/usr/bin/env python3
"""The competition demonstration, step by step.   demo.py PORT [1|2|3|4]      no number = all
Wires: EEPROM AT24C256 on uio0 = SCL (FPGA pin 25) and uio1 = SDA (26), 4.7 kOhm to 3.3 V each, WP to 3.3 V. uo2 (53) to ui1 (34). uo0 (42) to ui0 (33) and to CP2102 RXD.
  1  four different protocol programs at the same time, every answer checked
  2  the same chip after loading other programs: an SWD master and a WS2812 driver. Nothing was rebuilt
  3  one chosen edge of a live I2C read is moved, step by step, until the EEPROM fails. All other edges stay
  4  random timing that repeats: same seed, same delays, and the PC knew them before"""
import sys,time
import aura_frames as F
from aura_asm import *
from bench import B,load,take
CLK=54e6
def q(khz): return round(CLK/(khz*1e3)/4)
PADS={(0,0):"uio0",(0,1):"uio1",(1,0):"uo0",(2,0):"uo1",(2,1):"uo2",(2,2):"ui1",(2,3):"uo3",(3,0):"ui0"}
def together(rounds=50,mem=0x1234,baud=115200):
    """I2C controller, UART out, SPI controller, UART in. Returns how many rounds were right for each."""
    bt=round(CLK/baud); yield from load({**i2c_read(B[0],q(400),2),**uart_tx(B[1],bt),**spi_mode(B[2],20,0,3),**uart_rx_checked(B[3],bt)},PADS); ok=dict(i2c=0,uart=0,spi=0); first=None
    for i in range(rounds):
        d=[i&255,(3*i+1)&255,(7*i+5)&255]; yield F.send(0,[0xA0,mem>>8,mem&255,0xA1]); yield F.send(1,d); yield F.send(2,d)
        e=yield from take(0,2); u=yield from take(3,3); s=yield from take(2,3); first=e[1] if first is None and len(e)==2 else first
        ok["i2c"]+=len(e)==2 and e[0]&15==0 and e[1]==first; ok["uart"]+=u==d; ok["spi"]+=s==d
    return dict(rounds=rounds,right=ok,eeprom_byte=first)
def reprogram():
    """Loads two protocols the hardware knows nothing about. Without an ARM chip on the pins the answer is 'no target'."""
    yield from load({**swd_id(B[0],27),**ws2812(B[1],CLK)},{(0,0):"uo4",(0,1):"uio2",(1,0):"uo5"}); yield F.send(1,[0,40,0]); yield F.send(0,[0x9E,0xE7,0x00,0xA5]); r=yield from take(0,5); a,v,p=swd_parse(r)
    return dict(ack=a,identity=hex(v) if a==1 else "no target",parity_right=p)
def move_one_edge(edge=3,mem=0x1234,khz=400):
    """edge 3 of the address byte 0xA0 is a falling data edge"""
    yield from load(i2c_read(B[0],q(khz),2),PADS,table=F.choose({DATA:1})); yield F.profile(1,0); C=[0xA0,mem>>8,mem&255,0xA1]; yield F.send(0,C); good=yield from take(0,2); o=[]
    for d in range(0,64,3): yield F.profile(1,d); yield F.experiment(edge); yield F.send(0,C); r=yield from take(0,2); o.append((d,(r[0]&15,r[1])==(good[0]&15,good[1])))    # the upper bits of the first byte are left over from the read before
    return dict(reference=good,delay_clocks_and_result=o)
def same_seed(seeds=(77,77,78,77)):
    """The chip times its own edge on uio4"""
    yield from load(prog(0,['s',setp(1,0),pull(),wdl(60),clr(RISE),setp(1,1,tag=1),wev(RISE,1),push(),jmp('s')]),{(0,0):"uio4"},("uio4",),F.choose({1:1})+[F.profile(1,0)]); yield F.send(0,[0]); z=(yield from take(0,1))[0]
    yield F.profile(1,5,15); yield F.experiment(None,per_draw=True); o=[]
    for s in seeds:
        yield F.seed(s); m=[]
        for _ in range(8): yield F.send(0,[0]); m.append((yield from take(0,1))[0]-z)
        o.append(dict(seed=s,measured=m,predicted=F.random_delays(s,8,5,15)))
    return o
STEPS=[together,reprogram,move_one_edge,same_seed]
def main():
    from board import Board
    b=Board(sys.argv[1]); w=[int(sys.argv[2])] if len(sys.argv)>2 else [1,2,3,4]
    for i in w: f=STEPS[i-1]; print(f"\nStep {i}: {f.__doc__.strip()}"); t=time.time(); r=b.run(f()); print(*(r if isinstance(r,list) else [r]),sep="\n"); print(f"{time.time()-t:.1f} s")
if __name__=="__main__": main()
