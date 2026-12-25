"""One planted bug per assertion in tb/aura_sva.sv. An assertion that stays silent would be worthless."""
import subprocess,re,sys,pathlib
C,Q,H="aura_core.v","aura_fifo.v","aura_host.v"
M=[("a_turn",C,"tid<=0; live<=0;","tid<=1; live<=0;","chip","test_threads","t3_"),("a_pop",C,"txp[tid]<=pop;","txp[tid]<=pop||push;","chip","test_threads","t2_"),("a_push",C,"rxp[tid]<=push;","rxp[tid]<=push||pop;","chip","test_threads","t2_"),
("a_lock",H,"iwe<=!run && !run_q;","iwe<=1;","chip","test_chip","h8"),("a_stop",C,"if (tid==2'd3 || !run)","if (tid==2'd3)","chip","test_threads","t5_"),("a_together",C,"live <= {4{run}};","live[tid] <= run;","chip","test_threads","t3_"),
("a_flag","aura_overlay.v","else if (|cut) clash<=1;","","chip","test_ovl_pads","v5_"),("a_level",Q,"wire wr = push && !full","wire wr = push","chip","test_chip","h6"),("a_no_underflow",C,"txvq <= txv[tn];","txvq <= 1;","chip","test_threads","t3_")]
only=sys.argv[1:]; M=[m for m in M if not only or m[0] in only]
bad=0; pathlib.Path("build/vac").mkdir(parents=True,exist_ok=True)
for n,f,a,b,top,mod,k in M:
    s=open("rtl/"+f).read(); assert a in s,n; g=f"build/vac/{n}.v"; open(g,"w").write(s.replace(a,b,1)); L=pathlib.Path(f"build/vac_{n}/run.log"); L.unlink(missing_ok=True)
    # the simulator stops at the first failure, so all other assertions are switched off
    sv=open("tb/aura_sva.sv").read(); keep=sv; names=re.findall(r'\b(a_\w+):\s*assert',keep)
    for o in names:
        if o!=n: sv=re.sub(rf"\b{o}:\s*assert property \(.*?\);(?=\s|$)","",sv,count=1,flags=re.M)
    open(f"build/vac/{n}.sv","w").write(sv)
    subprocess.run([sys.executable,"scripts/run.py",top,mod,"-k",k,"-t",f"vac_{n}","--sva","--swap",f"{f}={g}","--svafile",f"build/vac/{n}.sv"],capture_output=True,text=True)
    hit=f".{n}:" in (L.read_text(errors="replace") if L.exists() else ""); bad+=not hit; print(f"{n:16}","fires" if hit else "SILENT",flush=True)
sys.exit(bad>0)
