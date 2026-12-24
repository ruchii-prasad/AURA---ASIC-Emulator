"""Small static timing check on a mapped netlist: NLDM tables, pin loads only, no wires.
usage: sta.py <netlist.json> <stdcell.lib> <sram.lib>.  Reports the worst path from flip-flops and from the SRAM."""
import re,sys,bisect
def lib(path):
    toks=re.findall(r'"[^"]*"|[\w.+\-\[\]*/]+|[(){}:;,]',re.sub(r'\\\n|/\*.*?\*/','',open(path).read(),flags=re.S)); p=0
    def group():
        nonlocal p; out=[]
        while toks[p]!='}':
            n=toks[p]; p+=1
            if toks[p]==':':
                p+=1; v=toks[p]; p+=1
                while toks[p] not in(';','}') and toks[p]!=';' and toks[p+1]!=':' and toks[p+1]!='(' : p+=1
                if toks[p]==';': p+=1
                out.append((n,v.strip('"')))
            elif toks[p]=='(':
                p+=1; a=[]
                while toks[p]!=')':
                    if toks[p]!=',': a.append(toks[p].strip('"'))
                    p+=1
                p+=1
                if toks[p]=='{': p+=1; g=group(); p+=1; out.append((n,a,g))
                else:
                    if toks[p]==';': p+=1
                    out.append((n,a))
            else: p+=0
        return out
    while toks[p]!='{': p+=1
    p+=1; return group()
nums=lambda a:[float(x) for y in a for x in y.replace(',',' ').split()]
def cells(path,only=None):
    L=lib(path); tm={g[1][0]:g[2] for g in L if g[0]=='lu_table_template'}; C={}
    for g in L:
        if g[0]!='cell': continue
        c={'in':{},'out':{},'arcs':[]}; C[g[1][0]]=c
        def pin(q,names):
            at={x[0]:x[1] for x in q if len(x)==2}
            for nm in names:
                if at.get('direction')=='input': c['in'][nm]=float(at.get('capacitance',0))
                for t in q:
                    if t[0]!='timing': continue
                    ta={x[0]:x[1] for x in t[2] if len(x)==2}; tb={}
                    for x in t[2]:
                        if len(x)==3:
                            i={y[0]:nums(y[1]) for y in x[2] if len(y)==2 and isinstance(y[1],list)}
                            te={y[0]:nums(y[1]) for y in tm.get(x[1][0],[]) if isinstance(y[1],list)}
                            tb[x[0]]=(i.get('index_1',te.get('index_1',[0])),i.get('index_2',te.get('index_2',[0])),i['values'])
                    c['arcs'].append((nm,ta.get('related_pin','').split(),ta.get('timing_type','combinational'),tb))
        for q in g[2]:
            if q[0]=='pin': pin(q[2],q[1])
            elif q[0]=='bus':
                at={x[0]:x[1] for x in q[2] if len(x)==2}; sub=[z for z in q[2] if z[0]=='pin']
                pin([z for z in q[2] if z[0]!='pin'],q[1])
                for z in sub: 
                    pass
    return C
def look(t,s,l):
    x,y,v=t; W=len(y)
    def br(a,q):
        if len(a)==1: return 0,0,0.
        i=min(max(bisect.bisect_right(a,q)-1,0),len(a)-2); return i,i+1,(q-a[i])/(a[i+1]-a[i])
    i,j,f=br(x,s); m,n,g=br(y,l); V=lambda a,b:v[a*W+b]
    return (V(i,m)*(1-f)+V(j,m)*f)*(1-g)+(V(i,n)*(1-f)+V(j,n)*f)*g
def main(net,std,sram,starts=None,ends_=None):     # starts/ends_: optional sets of flip-flop names
    C=cells(std); C.update(cells(sram)); import json
    mod=json.load(open(net))["modules"]["aura_core"]; drv={}; load={}; I={}
    for nm,c in mod["cells"].items():
        ty=c["type"]; con={}
        if ty not in C: continue
        for p,bits in c["connections"].items():
            for b in bits:
                if c["port_directions"][p]=="input": load[b]=load.get(b,0)+C[ty]["in"].get(p,0)
                else: drv[b]=(nm,p)
            con[p]=bits if ty.startswith("RM_") else bits[0]
        I[nm]=(ty,con)
    A={}; sys.setrecursionlimit(100000); arcs={}
    for c in C: 
        for a in C[c]['arcs']: arcs.setdefault((c,a[0]),[]).append(a)
    def arr(n,root):              # (arrival,slew,path) worst of rise and fall; None if not reached from root
        k=(n,root)
        if k in A: return A[k]
        A[k]=None; d=drv.get(n)
        if not d: return None
        nm,p=d; ty,con=I[nm]; L=load.get(n,0); best=None
        isff='dfrb' in ty or ty.startswith('RM_')
        for _,rel,tt,tb in arcs.get((ty,p),[]):
            if isff:
                if 'edge' not in tt or (root=='sram')!=ty.startswith('RM_') or (starts is not None and nm not in starts): continue
                s0,a0,pt=0.05,0.,[nm]
            else:
                if tt.startswith(('three','preset','clear')): continue
                q=con.get(rel[0]) if rel else None
                u=arr(q,root) if q else None
                if not u: continue
                a0,s0,pt=u
            for e,tr in(('cell_rise','rise_transition'),('cell_fall','fall_transition')):
                if e in tb:
                    a=a0+look(tb[e],s0,L)
                    if best is None or a>best[0]: best=(a,look(tb[tr],s0,L) if tr in tb else .05,pt+[nm] if not isff else pt)
        A[k]=best; return best
    out={}
    for root in('ff','sram'):
        w=(0,None,None)
        for nm,(ty,con) in I.items():
            if ends_ is not None and nm not in ends_: continue
            ends=[con['D']] if 'dfrb' in ty else [x for p,x in con.items() if ty.startswith('RM_') and p!='A_DOUT' and isinstance(x,list) for x in x] if ty.startswith('RM_') else []
            for n in ends:
                a=arr(n,root)
                if a and a[0]>w[0]: w=(a[0],nm,a[2])
        out[root]=w
    return out,I
if __name__=='__main__':
    o,I=main(*sys.argv[1:4]); 
    for r in o: print(r,round(o[r][0],2),'ns to',o[r][1],'depth',len(o[r][2]) if o[r][2] else 0)
