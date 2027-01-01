"""Plants one bug at a time in the V2 shift engine and pipeline. Each must be caught by the engine tests."""
import subprocess,sys,pathlib
X,C,E="aura_xfer.v","aura_core.v","aura_exec.v"
M=[(X,"bit one clock long","hc<=h; fr","hc<=h+1'b1; fr"),(X,"last bit lost","last = bz && eb && nb==0","last = bz && eb && nb==1"),(X,"gap between bytes","(!bz || last)","!bz"),
(X,"clock not brought back","fin<=1;","fin<=0;"),(X,"idle level not learned","if (!bz && !fin) idle<=","if (1'b0) idle<="),(X,"phase ignored","pw<=ph;","pw<=0;"),(X,"data rewritten in mid bit","fr && (!half || fm==2'd3)","fr"),
(X,"Manchester upside down","(half==vr)","(half!=vr)"),(X,"bit order ignored","cfg[8] ? d :","1'b1 ? d :"),(X,"input one clock early","if (st[LAG-1]) rs","if (st[LAG-2]) rs"),(X,"wrong input pin","rb<={rs,s[{th,2'd2}]}","rb<={rs,s[{th,2'd3}]}"),
(X,"variant ignored in format 1","b ^ !(fm==2'd1 && vr)","!b"),(X,"engine answers every thread","assign mine = tid==g[1:0];","assign mine = tid[0]==g[0];"),
(C,"deadline one clock off","tg1 - now - 1'b1","tg1 - now"),(C,"engine started while waiting","go&&xgo","xgo"),(E,"XRD does not wait","if (xrv) begin","if (1'b1) begin"),(E,"LDO wrong register","n_osr = ir[7:0];","n_isr = ir[7:0];")]
ok=0; pathlib.Path("build/mutx").mkdir(parents=True,exist_ok=True)
for i,(f,n,a,b) in enumerate(M):
    s=open("rtl/"+f).read(); assert s.count(a)==1,n; g=f"build/mutx/{i}_{f}"; open(g,"w").write(s.replace(a,b))
    r=subprocess.run([sys.executable,"scripts/run.py","core","test_xfer","-k","x1|x3","-t",f"mutx{i}","--swap",f"{f}={g}"],capture_output=True,text=True); bad="FAIL=0" not in r.stdout and "FAIL=" in r.stdout
    ok+=bad; print("CAUGHT" if bad else "MISSED",f,"-",n,flush=True)
print(f"{ok}/{len(M)} caught"); sys.exit(ok!=len(M))
