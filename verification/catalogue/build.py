"""Catalogue builder: checks every row against the measured floors, assigns answers and counts. Edit protocols.txt, never the tables."""
import math,json,collections
FLOOR={'tx':8,'spi':16,'spw':12,'ckrx':16,'arx':11,'edge':12,'eng':3}   # clocks; measured on the RTL, see the audit. 'slow' is not checked
MECH={'uart':('WDL, OUT, IN, DJNZ','1 thread per direction, 1 pin'),'brk':('WDL, OUT, JPIN','1 thread, 1 pin + read-back pad'),'clk':('OUT, IN, SETP, WDL','1 thread, 2 to 4 pins'),'ckt':('WEV, IN, OUT','1 thread, 3 to 4 pins'),
'od':('SETP/OUT open drain, WEV, IN','1 thread, 2 open-drain pads'),'ow':('SETP open drain, WEV, IN, JPIN','1 thread, 1 open-drain pad'),'pulse':('SETP, OUT, WDL','1 thread, 1 pin'),'pwm':('SETP, WDL, LDX/DJNZ','1 thread, 1 to 2 pins'),
'pcap':('WEV with gap, PUSH','1 thread, 1 to 2 input pads'),'line':('OUT, WDL or free slots','1 thread, 1 pin, host makes the symbols'),'carrier':('SETP, LDX/DJNZ, JPIN','1 thread, 1 pin + read-back pad'),'dali':('SETP, JPIN, WDL','1 thread, 1 pin + read-back pad'),
'can':('OUT, IN, WDL','1 thread, 2 pins'),'pair':('OUT, RAISE, WEV','2 threads in step, 2 pins'),'wieg':('JPIN, SETP, WDL','1 thread, 2 pins + read-back pad'),'par':('SETP/OUT, RAISE, WEV','2 to 3 threads in step, 6 to 13 pins'),'eng':('XFER, LDO (V2)','1 thread + shift engine, 2 pins'),'none':('not expressible','beyond pins or clock')}
ANS={'A':('Yes','Yes','No'),'B':('Yes','Yes, new program or macro','No'),'C':('Not on the frozen chip','No','Yes, small'),'D':('No','No','Yes, large')}
EV={'P':'Simulated, third-party decode (pilot)','R':'Simulated, third-party decode (repo)','O':'Simulated, own model only','2':'Simulated on V2 only','-':'Not started'}
DIFF={'S':'Low','M':'Medium','L':'High'}
rows=[];fam=None
for l in open('protocols.txt'):
    l=l.rstrip('\n')
    if l.startswith('@'): fam=l[1:]; continue
    if not l or l[0]=='#': continue
    f=l.split('|'); assert len(f)==12,(len(f),l); rows.append(dict(zip('name kind role enc ns mode mech dec ev cat diff note'.split(),f),fam=fam))
assert len({r['name'] for r in rows})==len(rows)
for r in rows:
    ns=float(r['ns']); c=ns*60/1000; r['clk']=c; r['floor']=FLOOR.get(r['mode'])
    if r['cat'] in 'AB' and r['floor']: assert c>=r['floor']-.25 and r['mode']!='eng',(r['name'],c,r['floor'])
    if r['mode']=='eng': assert r['cat'] in 'CD',r['name']
    r['indep']=not any(x in r['dec'] for x in ('own ','none')) and r['dec'] not in('-','') or 'sigrok' in r['dec'] or 'zlib' in r['dec']
def t(ns):
    ns=float(ns); return f"{ns:.0f} ns" if ns<1000 else f"{ns/1000:g} us" if ns<1e6 else f"{ns/1e6:g} ms"
C=collections.Counter; K=lambda **k:[r for r in rows if all(r[a] in b for a,b in k.items())]
n={}
for cat in 'ABCD': n[cat]={k:len(K(cat=cat,kind=k)) for k in 'LNFV'}
done='PR'
S=dict(total=len(rows),by_cat=n,counted=len(K(kind='LNF')),variants=len(K(kind='V')),
 reach={k:len(K(cat='AB',kind=k)) for k in 'LNF'}, done={k:len([r for r in K(kind=k) if r['ev'] in done]) for k in 'LNF'}, pilot_new=[r['name'] for r in rows if r['ev']=='P'],
 todo_indep={k:len([r for r in K(cat='AB',kind=k) if r['ev'] not in done and r['indep']]) for k in 'LNF'}, todo_own={k:len([r for r in K(cat='AB',kind=k) if r['ev'] not in done and not r['indep']]) for k in 'LNF'},
 todo_low_indep_L=[r['name'] for r in K(cat='AB',kind='L') if r['ev'] not in done and r['indep']], todo_indep_N=[r['name'] for r in K(cat='AB',kind='N') if r['ev'] not in done and r['indep']],todo_own_L_low=[r['name'] for r in K(cat='AB',kind='L',diff='S') if r['ev'] not in done and not r['indep']],
 C=[r['name'] for r in K(cat='C')],D=[r['name'] for r in K(cat='D')], mech=C(r['mech'] for r in K(cat='AB')))
json.dump(S,open('summary.json','w'),indent=1)
o=[];i=0
for fam in dict.fromkeys(r['fam'] for r in rows):
    o.append(f"\n### {fam}\n\n| # | Protocol | Kind | Direction | Encoding | Fastest symbol (clocks at 60 MHz) | Instructions; resources | On frozen chip? | New program enough? | New hardware? | Cat. | Difficulty | Verify with | Evidence today |\n|"+"---|"*14)
    for r in rows:
        if r['fam']!=fam: continue
        i+=1; a=ANS[r['cat']]; m=MECH[r['mech']]; c=r['clk']; cs=f"{c:.0f}" if c>=10 else f"{c:.1f}"
        o.append(f"| {i} | {r['name']} | {r['kind']} | {r['role']} | {r['enc']} | {t(r['ns'])} ({cs}) | {m[0]}; {m[1]} | {a[0]} | {a[1]} | {a[2]} | {r['cat']} | {DIFF[r['diff']]} | {r['dec'] if r['dec'] not in('-','none') else 'not planned'} | {EV[r['ev']]} |")
    nt=[f"- **{r['name']}:** {r['note']}." for r in rows if r['fam']==fam and r['note']]
    if nt: o.append("\n"+"\n".join(x.replace('..','.') for x in nt))
open('tables.md','w').write("\n".join(o)); print(json.dumps(S,indent=0))
