"""The bench script against the simulated chip. Its numbers are what the FPGA must show."""
import cocotb, bench, json
from test_chip import start,F
from test_core import note
@cocotb.test()
async def n1_bench_predictions(dut):
    c=start(dut); await c.boot(); base=c.step; res={}
    async def step(n=1):                                         # the jumper wire uo4 -> ui0
        for _ in range(n):
            await base(1)
            for a,i in ((4,99),(5,98),(2,97)): c.pin=c.pin&~(1<<i)|(c.uo>>a&1)<<i
    c.pads={99:"ui0",98:"ui2",97:"ui1"}; c.step=step
    for t in bench.TESTS:
        g=t(2); r=None
        try:
            f=next(g)
            while True: r=await c.xfer(f); f=g.send(r)
        except StopIteration as e: res[t.__name__]=e.value
    note("bench",res); L=res["overlay_delay"]
    for k in L: b=L[k][0][0]; assert L[k]==[[b+d] for d in range(64)],(k,L[k])
    S1=res['single_edge']; plain=[S1[(i+1)%4][i] for i in range(4)]
    for n,row in enumerate(S1): assert row==[v+21*(i==n) for i,v in enumerate(plain)],(n,S1)
    assert all(v==[min(int(w),255)] for w,v in res["pulse_width"].items()),res["pulse_width"]; assert res["four_threads"]["wrong_groups"]==0; assert res["resets"]["good"]==res["resets"]["of"]
    assert res["uart_loopback"]["wrong"]==[] and not any(res["spi_loopback"]["wrong_frames_per_mode"].values())
@cocotb.test()
async def n2_demo_rehearsal(dut):
    """demo.py on the simulated chip with an EEPROM model and the two wires. demo.py assumes 27 MHz, so the model needs 7 clocks (259 ns)."""
    import demo
    from test_demo import Eeprom
    c=start(dut); await c.boot(); base=c.step; ee=Eeprom(7,7,2); ee.mem[0x1234]=0x5A; res={}
    async def step(n=1):
        for _ in range(n):
            await base(1)
            for a,i in ((0,99),(2,97)): c.pin=c.pin&~(1<<i)|(c.uo>>a&1)<<i
    c.pads={99:"ui0",97:"ui1",0:"uio0",1:"uio1"}; c.wired=(0,1); c.step=step; c.dev=[ee]
    async def run(g):
        try:
            f=next(g)
            while True: r=await c.xfer(f); f=g.send(r)
        except StopIteration as e: return e.value
    res["together"]=await run(demo.together(6)); res["move_one_edge"]=await run(demo.move_one_edge()); c.dev=[]; c.wired=(); c.pads={99:"ui0",97:"ui1"}; res["reprogram"]=await run(demo.reprogram()); res["same_seed"]=await run(demo.same_seed()); note("demo",res)
    assert set(res["together"]["right"].values())=={6} and res["together"]["eeprom_byte"]==0x5A; m=[x[1] for x in res["move_one_edge"]["delay_clocks_and_result"]]; assert m[0] and not m[-1] and m==sorted(m,reverse=True); s=res["same_seed"]; assert all(x["measured"]==x["predicted"] for x in s) and s[0]["measured"]==s[1]["measured"]==s[3]["measured"]!=s[2]["measured"]
