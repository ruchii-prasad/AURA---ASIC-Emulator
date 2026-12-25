"""Second mutation set: the execute stage, core, pin input, queue and host details that scripts/mutate.py never touches.
Each planted bug is run against the OLD test groups first, so a bug that only the new tests catch shows a real gap."""
import subprocess,pathlib,sys
E,C,P,H,G,Q="aura_exec.v","aura_core.v","pinsync.v","aura_host.v","aura_gpio.v","aura_fifo.v"
M=[(E,"SETP writes value for enable","if (ir[8]) oe_m = ir[7:4]","if (ir[8]) po_m = ir[7:4]"),(E,"OUT shifts wrong way","n_osr = ir[2] ?","n_osr = !ir[2] ?"),(E,"IN ignores bit order","IN:   n_isr = ir[2] ?","IN:   n_isr = 1'b0 ?"),
(E,"WDL due one clock early","left[15:2] == 0)","left[15:2] == 0 || left == 4)"),(E,"WDL late test on bit 14","wire        late   = left[15];","wire        late   = |left[15:14];"),(E,"late WDL keeps old phase","? left[1:0] : 2'd0;","? left[1:0] : ph;"),
(E,"gap saturates at 127","|gap[15:8] ? 8'hFF","|gap[15:7] ? 8'hFF"),(E,"gap ignores bits 12-15","|gap[15:8] ?","|gap[11:8] ?"),(E,"WEV reaction not constant","PHASE ? 2'd3 - age","PHASE ? 2'd3"),(E,"WEV clears nothing","evclr = 12'b1 << ir[3:0];\n","\n"),
(E,"DJNZ from zero falls through","if (x != 8'd1)","if (x > 8'd1)"),(E,"JPIN level swapped","== ir[11])","!= ir[11])"),(E,"PULL keeps T","pop = 1; n_t = now;","pop = 1;"),(E,"PULL keeps phase","n_t = now; n_ph = 0; end","n_t = now; end"),(E,"PUSH ignores full","if (rxr) push = 1;","if (1'b1) push = 1;"),
(C,"new event lost while cleared","| {flags, fall[4*k+:4], rise[4*k+:4]};","| ({flags, fall[4*k+:4], rise[4*k+:4]} & ~((go && tid==k[1:0]) ? ec : 12'd0));"),(C,"stop leaves threads running","if (tid==2'd3 || !run)","if (tid==2'd3)"),(C,"flags from a stopped slot","go ? rs : 4'd0","rs"),
(C,"oldest edge wins","eh[0]?2'd0 : eh[1]?2'd1 : eh[2]?2'd2 : eh[3]?2'd3 : 2'd0","eh[3]?2'd3 : eh[2]?2'd2 : eh[1]?2'd1 : 2'd0"),(P,"fall edge missing on pin 15","assign fall = ~s & d;","assign fall = ~s & d & 16'h7FFF;"),
(Q,"push while empty lost on pop","wire wr = push && !full","wire wr = push && !full && !(pop && empty)"),(Q,"level wrong on push and pop","level + {2'b0,wr} - {2'b0,rd}","level + {2'b0,wr && !rd} - {2'b0,rd}"),
(H,"cut byte is accepted","wire bv = up && bc==7 && !cs[1];","wire bv = up && (bc==7 || (bc==6 && csn)) && !cs[1];"),(H,"bit count survives CSn","if (cs[1]) begin bc<=0;","if (cs[1]) begin"),(H,"read pops the wrong thread","if (shown) rx_pop[th]<=1;","if (shown) rx_pop[th & 2'd2]<=1;"),(H,"drop flag survives core reset","if (rst || core_rst) drop<=0;","if (rst) drop<=0;"),
(G,"map entry 19 not writable","wa<20","wa<19"),(G,"outputs live in reset","uio_oe[w]  <= !rst &&","uio_oe[w]  <=")]
OLD=[("core","test_core",""),("core","test_overlay","o1"),("core","test_char","e1_"),("core","test_contract",""),("chip","test_chip","")]; NEW=[("chip","test_adv","a1_|a3_|a4_|a6_|a9_")]
lo,hi=(int(x) for x in sys.argv[1].split("-")) if len(sys.argv)>1 else (0,len(M)); pathlib.Path("build/mutb").mkdir(parents=True,exist_ok=True)
for i,(f,n,a,b) in list(enumerate(M))[lo:hi]:
    s=open("rtl/"+f).read(); assert s.count(a)>=1,(f,n); g=f"build/mutb/{i}_{f}"; open(g,"w").write(s.replace(a,b,1)); by=None
    for grp,L in (("old",OLD),("NEW ONLY",NEW)):
        for top,mod,k in L:
            r=subprocess.run([sys.executable,"scripts/run.py",top,mod,"-k",k,"-t",f"mb{i}","--swap",f"{f}={g}"],capture_output=True,text=True,env={**__import__("os").environ,"EPISODES":"20"})
            if "FAIL=" in r.stdout and "FAIL=0" not in r.stdout or r.returncode and "TESTS=" not in r.stdout: by=(grp,mod); break
        if by: break
    print(f"{'CAUGHT by '+by[0]+' '+by[1] if by else 'MISSED':34} {f} - {n}",flush=True)
