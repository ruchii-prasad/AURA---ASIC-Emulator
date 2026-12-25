"""A serial port with the simulated chip behind it, so that the real command-line tools can be run without hardware.
VB_WIRES="uo4-ui0,uo5-ui2,uo2-ui1"   VB_EEPROM=1   VB_LINK=<path of the port>   VB_STOP=<file that ends the run>
Frames are passed on as the FPGA bridge does: one length byte, the frame, the same number of bytes back. The bridge itself is tested in test_fpga."""
import cocotb, os, pty, tty, select
from test_chip import start,F
from test_demo import Eeprom
@cocotb.test()
async def z1_serve(dut):
    c=start(dut); await c.boot(); base=c.step; W=[]; link=os.environ["VB_LINK"]; stop=os.environ["VB_STOP"]; uart=[]
    for i,w in enumerate(x for x in os.environ.get("VB_WIRES","").split(",") if x): a,b=w.split("-"); W.append((int(a[2:]),90+i,b))
    async def step(n=1):
        if not W: return await base(n)
        for _ in range(n):
            await base(1)
            for a,i,_ in W: c.pin=c.pin&~(1<<i)|(c.uo>>a&1)<<i
    c.pads={i:b for _,i,b in W}; c.step=step; c.dev=[]
    if os.environ.get("VB_EEPROM")=="1": c.pads.update({0:"uio0",1:"uio1"}); c.wired=(0,1); c.dev=[Eeprom(14,14,2)]
    m,s=pty.openpty(); tty.setraw(m); tty.setraw(s)
    if os.path.lexists(link): os.unlink(link)
    os.symlink(os.ttyname(s),link); buf=b""
    while not os.path.exists(stop):
        if not select.select([m],[],[],.05)[0]: await step(200); continue
        buf+=os.read(m,4096)
        while buf and len(buf)>buf[0]: n=buf[0]; f=buf[1:1+n]; buf=buf[1+n:]; r=await c.xfer(f); await step(400); os.write(m,bytes(r))
