"""Plant one bug at a time. Each must be caught by the named test group."""
import subprocess,pathlib,sys
O,H,G,P,C="aura_overlay.v","aura_host.v","aura_gpio.v","aura_fifo.v","aura_core.v"
M=[(O,"phase lost","+ {5'd0,ph} + 7'd1","+ 7'd1","core","test_char","e1_"),(O,"tagged write also exact","fm[k] <= slow ? 4'd0 : m","fm[k] <= m","core","test_char","e1_"),
(O,"no early landing, same pin","((slow && |m) || |(m & sm[k]))","(slow && |m)","core","test_char","e1_"),(O,"window off by one","wc>4, wc>3, wc>2, wc>1, wc>0","wc>5, wc>4, wc>3, wc>2, wc>1","core","test_char","e1_"),
(O,"tag 7 wrong profile","map[13:12] <= ov_base[1:0]","map[13:12] <= ~ov_base[1:0]","core","test_char","e1_"),(O,"flag never set","else if (|cut) clash<=1;","","core","test_char","e1_"),
(O,"edge counter counts all profiles","wr && sel==2'd1 && !n[8]","wr && !n[8]","core","test_char","e1_"),(O,"edge counter never stops","&& !n[8]) n <=",") n <=","core","test_contract","t9"),
(O,"three steps per draw","draw ? 2'd3","draw ? 2'd2","core","test_char","e1_"),(O,"draw counted for fixed delays","&& slow && wc!=0","&& slow","core","test_char","e1_"),
(C,"thread reads wrong inputs","s[1:0]","s[1:0]","","",""),
(H,"read loses a byte when aborted","if (shown) rx_pop[th]<=1;","rx_pop[th]<=1;","chip","test_chip","h6"),(H,"program writable while running","iwe<=!run && !run_q;","iwe<=1;","chip","test_chip","h8"),
(H,"run starts in any phase","if (slot==2'd0 || core_rst) run","if (1'b1) run","chip","test_chip","h5"),(H,"drop flag dead","if (tx_full[th]) drop<=1;","","chip","test_chip","h6"),
(G,"input map ignores enable","if (m[i][4] && m[i][3:0]==v[3:0] && !p[i])","if (m[i][3:0]==v[3:0] && !p[i])","chip","test_chip","h9"),(G,"ui7 wired to ui3","{ui,uio_in}","{ui[3],ui[3:0],uio_in}","chip","test_chip","h3"),
(G,"push-pull bit ignored","(drv[i] || oe[m[i][3:0]])","oe[m[i][3:0]]","chip","test_chip","h3"),(P,"overfull queue overwrites","push && !full","push","chip","test_chip","h9")]]
M=[m for m in M if m[4]]; ok=0; pathlib.Path("build/mut").mkdir(parents=True,exist_ok=True)
for i,(f,n,a,b,top,mod,k) in enumerate(M):
    s=open("rtl/"+f).read(); assert a in s,n; g=f"build/mut/{i}_{f}"; open(g,"w").write(s.replace(a,b))
    r=subprocess.run([sys.executable,"scripts/run.py",top,mod,"-k",k,"-t",f"mut{i}","--swap",f"{f}={g}"],capture_output=True,text=True); bad="FAIL=0" not in r.stdout and "FAIL=" in r.stdout
    ok+=bad; print("CAUGHT" if bad else "MISSED",f,"-",n,flush=True)
print(f"{ok}/{len(M)} caught"); sys.exit(ok!=len(M))
