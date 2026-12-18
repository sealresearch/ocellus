"""speech tagger: marks in every spoken word whether a step starts there and what the word is. train.py seconds width words.safetensors tokenizer.json out.pt"""
import sys,os,random,torch,numpy as np,time,json,torch.nn as nn,torch.nn.functional as F,math; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[HERE,os.path.dirname(HERE)+"/training"]
import synth; from synth import ACT,ROLE; from multiprocessing import Pool
MX=72
class Enc(nn.Module):
    def __init__(s,d,h):
        super().__init__(); s.h=h; s.n1=nn.LayerNorm(d); s.n2=nn.LayerNorm(d); s.qkv=nn.Linear(d,3*d); s.o=nn.Linear(d,d); s.a=nn.Linear(d,3*d); s.b=nn.Linear(3*d,d); s.rel=nn.Parameter(torch.zeros(h,33))
    def forward(s,x,m,dr):
        B,L,d=x.shape; q,k,v=s.qkv(s.n1(x)).view(B,L,3,s.h,d//s.h).permute(2,0,3,1,4); i=torch.arange(L,device=x.device); r=s.rel[:,(i[None]-i[:,None]).clamp(-16,16)+16]
        a=(q@k.transpose(-1,-2)/math.sqrt(d//s.h)+r).masked_fill(~m[:,None,None],-1e4).softmax(-1); x=x+F.dropout(s.o((a@v).transpose(1,2).reshape(B,L,d)),dr,s.training); return x+F.dropout(s.b(F.relu(s.a(s.n2(x)))),dr,s.training)
class Tagger(nn.Module):
    def __init__(s,d=160,n=4,h=4): super().__init__(); s.inp=nn.Linear(1024,d); s.l=nn.ModuleList(Enc(d,h) for _ in range(n)); s.n=nn.LayerNorm(d); s.role=nn.Linear(d,4); s.act=nn.Linear(d,len(ACT)+1)
    def forward(s,e,m,dr=.1):
        x=s.inp(e)
        for l in s.l: x=l(x,m,dr)
        x=s.n(x); return s.role(x),s.act(x)
def gen(a):
    seed,n=a; r=random.Random(seed); return [x for x in (synth.sample(r) for _ in range(n)) if 0<len(x)<=MX]
class Words:
    def __init__(s,f): s.f=f; s.i={}; s.v=[]
    def __call__(s,w):
        if w not in s.i: s.i[w]=len(s.v); s.v.append(vec(s.f,w))
        return s.i[w]
class File:
    """word rows of the model as the packed file holds them (4 bits, first 32768 tokens)"""
    def __init__(s,weights,tok,K=32768):
        from tokenizers import Tokenizer; from safetensors import safe_open; import pack
        with safe_open(weights,"pt") as z: E=z.get_tensor(next(k for k in z.keys() if k.endswith("embed_tokens.weight")))[:K].float()
        X=E.view(K,-1,pack.G).cuda(); c=pack.scale_of(X,4); s.E=((X/c[...,None]).round().clamp(-8,7)*c[...,None]).view(K,-1).cpu().numpy(); s.t=Tokenizer.from_file(tok)
    def tok(s,x): return s.t.encode(x,add_special_tokens=False).ids
def vec(f,w): v=f.E[f.tok(" "+w)].mean(0); return v/(np.sqrt((v*v).mean())+1e-6)
def decode(ws,role,act):
    S=[]; cur=None
    for w,r,a in zip(ws,role,act):
        if a: cur=dict(a=ACT[a-1],T=[],U=[],X=[]); S.append(cur)
        if cur is not None and r: cur[ROLE[r]].append(w)
    return S
def flat(S):
    o=[]
    for s in S:
        a,T,U,X=s["a"],*(" ".join(s[k]) for k in"TUX"); a="click" if a=="do" else a
        o.append((a,T or U or X) if a in("down","up") else (a,X,U) if a=="type" else (a,X) if a in("key","wait","search") else (a,T,U) if a=="drag" else (a,T))
        if a=="key" and T: o[-1]=(a,X)
    return o
STOP={"the","a","that","my","button","on","it"}
def same(p,g):
    if p[0]!=g[0]: return False
    P=[x for x in p[1:]]+["",""]; G=g[1:]+["",""]
    for a,b in zip(P,G):
        n=lambda t:" ".join(w for w in t.split() if w not in STOP)
        if not any(n(a)==n(c) for c in b.split("/")): return False
    return True
def load(p): return [(l.split("=>")[0].strip(),[x.strip().split("|") for x in l.split("=>")[1].split(";") if x.strip()]) for l in open(p) if l.strip()]
if __name__=="__main__":
    synth.init(); f=File(sys.argv[3],sys.argv[4]); Wd=Words(f); torch.manual_seed(0); T=float(sys.argv[1]); d=int(sys.argv[2]); pool=Pool(6,synth.init); m=Tagger(d).cuda(); print("params",sum(p.numel() for p in m.parameters()),flush=True)
    opt=torch.optim.AdamW(m.parameters(),lr=1e-3,weight_decay=.01); t0=time.time(); k=0; dev=load(HERE+"/dev.txt"); emb=None
    def batch(X):
        global emb; B=len(X); L=max(map(len,X)); I=np.zeros((B,L),int); R=np.full((B,L),-100); A=R.copy(); M=np.zeros((B,L),bool)
        for b,x in enumerate(X):
            for j,(w,r,a) in enumerate(x): I[b,j]=Wd(w); R[b,j]=ROLE.index(r); A[b,j]=0 if a is None else ACT.index(a)+1; M[b,j]=1
        if emb is None or len(emb)<len(Wd.v): emb=torch.tensor(np.stack(Wd.v)).cuda().float()
        return [torch.tensor(z).cuda() for z in(I,R,A,M)]
    def pred(ts):
        m.eval(); o=[]
        for t in ts:
            ws=t.split(); e=torch.tensor(np.stack([vec(f,w) for w in ws]))[None].cuda().float()
            with torch.no_grad(): r,a=m(e,torch.ones(1,len(ws),dtype=bool).cuda())
            o.append(flat(decode(ws,r[0].argmax(-1).tolist(),a[0].argmax(-1).tolist())))
        m.train(); return o
    def score(D,show=False):
        P=pred([t for t,_ in D]); ok=[len(p)==len(g) and all(same(x,y) for x,y in zip(p,g)) for p,(_,g) in zip(P,D)]
        if show: [print("  MISS",t,"->",p) for (t,_),p,o in zip(D,P,ok) if not o]
        return np.mean(ok)
    held=[x for x in gen((999,600))]; seeds=iter(range(10**6,10**7)); q=[pool.apply_async(gen,((next(seeds),2048),)) for _ in range(8)]; best=(-1,)
    while (fr:=(time.time()-t0)/T)<1:
        X=q.pop(0).get(); q.append(pool.apply_async(gen,((next(seeds),2048),))); random.Random(k).shuffle(X)
        for c in range(0,len(X)-127,128):
            I,R,A,M=batch(X[c:c+128])
            for g in opt.param_groups: g["lr"]=1e-3*min(1,(k+1)/300)*(.5+.5*math.cos(math.pi*min(fr,1))+.01)
            with torch.no_grad(): E=emb[I]; E=E+torch.randn_like(E)*.15; E=E*(torch.rand(E.shape[:2],device="cuda")>.03)[...,None]
            r,a=m(E,M); l=F.cross_entropy(r.flatten(0,1),R.flatten())+2*F.cross_entropy(a.flatten(0,1),A.flatten()); opt.zero_grad(); l.backward(); nn.utils.clip_grad_norm_(m.parameters(),1.); opt.step(); k+=1
        if k%(15*40)<15: print(k,round(fr,2),round(l.item(),4),"dev",score(dev),"words",len(Wd.v),flush=True)
    # synthetic held-out exact match
    ok=0; P=pred([" ".join(w for w,_,_ in x) for x in held]); G=[flat(decode([w for w,_,_ in x],[ROLE.index(r) for _,r,_ in x],[0 if a is None else ACT.index(a)+1 for _,_,a in x])) for x in held]; print("synthetic held-out exact",np.mean([p==g for p,g in zip(P,G)])); print("dev",score(dev,True))
    torch.save(m.state_dict(),sys.argv[5])
