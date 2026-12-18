"""screens with many labelled things -> batches: one picture, up to Q questions, the right place or "not here" """
import os,json,io,random,re,glob,numpy as np,torch; from PIL import Image
def full(a,t=2):
    """which 32 px tiles of a picture (H,W,3 bytes) show anything: False where all pixels are the same within t. The corners always count, they say how big the screen is"""
    h,w=a.shape[0]//32,a.shape[1]//32; a=a.reshape(h,32,w,32,3); f=((a.max((1,3)).astype(np.int16)-a.min((1,3)))>t).any(-1).ravel(); f[[0,w-1,h*w-w,h*w-1]]=True; return f
SIZES=[(1376,768),(1280,800),(1504,992),(1024,768),(1280,736),(1440,896),(1600,896),(1920,1088),(1728,1120),(1664,1056)]
GEN=re.compile(r"search|menu|log ?in|sign|cart|home|close|more|facebook|instagram|twitter|youtube|linkedin|share|next|previous|back|settings|account|contact|language|options|dismiss|exit|scroll|top|subscribe|email|help",re.I)
class Pool:
    """one data set: name.json (list of W,H,o,n,E=[{b,t,q,c,...}]) and name.bin with the JPEGs"""
    def __init__(s,path):
        s.m=[m for m in json.load(open(path+".json",encoding="utf8")) if m["E"]]; s.p=path+".bin"; s.f=None
        for m in s.m: m["E"]=[e for e in m["E"] if e.get("t","").lower() not in ("cursor","mouse up","mouse","pointer")]
        s.m=[m for m in s.m if m["E"]]; s.by={}  # made-up pages are shown whole, so by shape
        for m in s.m:
            if m.get("fix"): s.by.setdefault(round(m["W"]/m["H"],2),[]).append(m)
    def one(s,r,W,H):
        if not s.by: return r.choice(s.m)
        a=W/H; k=[x for x in s.by if abs(x/a-1)<.035] or [min(s.by,key=lambda x:abs(x/a-1))]; return r.choice(s.by[r.choice(k)])
    def img(s,m):
        if s.f is None: s.f=open(s.p,"rb")
        s.f.seek(m["o"]); return Image.open(io.BytesIO(s.f.read(m["n"]))).convert("RGB")
KIND=["button","link","icon","option","field","tab","item","menu","element",""]
COUNT=re.compile(r"the (first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|top|bottom|left|right) ")
def ask(e,r):
    """one way to ask for this thing"""
    if e.get("p"): p=r.choice(e["p"]); return p if r.random()<.45 else r.choice(["Click ","click ","Click on ","click on ","Select ","Press ","Go to ","Open "][:2 if p.startswith("to ") else 8])+p
    t=e.get("t","").strip(); q=[x for x in e.get("q",[]) if x]; c=e.get("c",""); u=r.random(); ty=e.get("k","")
    if t and 1<len(t)<=40 and (u<.22 or not q and (not c or u<.6)):
        k=ty or r.choice(KIND); s=r.choice([f'"{t}"',f"'{t}'",t,t.lower(),f'the "{t}" {k}',f"the {t} {k}",f"{t} {k}"]); s=r.choice(["Click the "+s[4:] if s.startswith("the ") else "Click "+s,"click "+s,s,s,"press "+s,"Click on "+s,"select "+s,"go to "+s])
    elif c and (u<.38 or not q):
        s=c.split(". ")[0].strip().rstrip("."); p=re.split(r", (?=featuring|with|located|represented|used|is |inviting|displayed|positioned|which|allowing|indicating)| is (?:located|positioned|a |an |centrally|situated)| used to ",s)
        if len(p)>1 and r.random()<.6: s=p[0]
        if len(s)>170: s=s[:170].rsplit(" ",1)[0]
        s=r.choice(["Click ","click on ","","","Select "])+(s[:1].lower()+s[1:] if s.lower().startswith(("the ","a ","an ")) else s)
    elif q:
        s=r.choice(q).strip().rstrip("."); v=r.random()
        if v<.4 and not s.lower().startswith("click"): s="Click to "+s[:1].lower()+s[1:]
        elif v<.55: s=s[:1].upper()+s[1:]
    else: return None
    return " ".join(s.split())
def erase(im,E,M,r,k):
    """take up to k things out of a screen, as if they had never been there: the background around them goes over them. Only where that background is calm, so that no hole shows.
    E: the things on this view with their boxes, M: all things of the screen. Gives the picture, what is left and what is gone"""
    a=np.array(im); H,W=a.shape[:2]; F=a.astype(np.float32); C=list(E); r.shuffle(C); gone=[]; D=[]; low=lambda e:e.get("t","").strip().lower(); T=[low(e) for e in M]
    for e,b in C:
        if len(gone)>=k: break
        x0,y0,x1,y1=int(b[0]*W)-2,int(b[1]*H)-2,int(np.ceil(b[2]*W))+2,int(np.ceil(b[3]*H))+2; t=low(e)
        if x0<4 or y0<4 or x1>W-4 or y1>H-4 or not(8<=x1-x0<=.4*W and 8<=y1-y0<=90): continue
        if e.get("p"):
            e=dict(e,p=[p for p in e["p"] if not COUNT.match(p)])
            if not e["p"]: continue
        elif sum(t==x or len(t)>2 and t in x for x in T)>1 or len(t)<2 and not e.get("c") and not e.get("q"): continue  # the same name somewhere else
        if any(not(x1<=d[0] or x0>=d[2] or y1<=d[1] or y0>=d[3]) for d in D): continue
        L,R,U,O=F[y0:y1,x0-4:x0-1],F[y0:y1,x1+1:x1+4],F[y0-4:y0-1,x0:x1],F[y1+1:y1+4,x0:x1]; g=[np.median(x.reshape(-1,3),0) for x in(L,R,U,O)]
        if max((np.abs(x-m).max(-1)>14).mean() for x,m in zip((L,R,U,O),g))>.04 or max(np.abs(p-q).max() for p in g for q in g)>14: continue
        u=((np.arange(x1-x0)+.5)/(x1-x0))[None,:,None]; v=((np.arange(y1-y0)+.5)/(y1-y0))[:,None,None]; a[y0:y1,x0:x1]=np.clip((g[0]*(1-u)+g[1]*u+g[2]*(1-v)+g[3]*v)/2+.5,0,255).astype(np.uint8); D.append((x0,y0,x1,y1)); gone.append(e)
    if not gone: return im,E,[]
    n=[low(e) for e in gone]
    def left(e,b):
        x0,y0,x1,y1=b[0]*W,b[1]*H,b[2]*W,b[3]*H; A=max((x1-x0)*(y1-y0),1.)
        return all(max(0,min(x1,d[2])-max(x0,d[0]))*max(0,min(y1,d[3])-max(y0,d[1]))<.15*A for d in D) and not any(len(t)>2 and t in low(e) for t in n)
    return Image.fromarray(a),[(e,b) for e,b in E if left(e,b)],gone
class Screens(torch.utils.data.IterableDataset):
    def __init__(s,paths,tok,Q=12,T=40,budget=2200,seed=0,absent=.12,sizes=SIZES,weights=None,steps=10**9,skip=0.,zoom=0.,gone=0.): s.skip,s.zoom,s.gone=skip,zoom,gone; s.paths,s.tok,s.Q,s.T,s.budget,s.seed,s.absent,s.sizes,s.weights,s.steps=paths,tok,Q,T,budget,seed,absent,sizes,weights,steps
    def view(s,m,im,W,H,r):
        """a random window of the screenshot with the shape of the wanted screen; text stays readable"""
        w,h=im.size
        if m.get("fix"): return im.resize((W,H),r.choice([Image.BICUBIC,Image.BILINEAR,Image.LANCZOS])),[(e,e["b"]) for e in m["E"]]
        hi=min(w,h*W/H); lo=min(hi,max(hi*.62,W/1.6)); cw=hi if r.random()<.45 else r.uniform(lo,hi); ch=cw*H/W; x=r.uniform(0,w-cw); y=r.uniform(0,h-ch) if r.random()<.6 else 0.; E=[]
        for e in m["E"]:
            b=e["b"]; a=[b[0]*w,b[1]*h,b[2]*w,b[3]*h]; c=[max(a[0],x),max(a[1],y),min(a[2],x+cw),min(a[3],y+ch)]; A=(a[2]-a[0])*(a[3]-a[1])
            if c[2]-c[0]<=2 or c[3]-c[1]<=2 or (c[2]-c[0])*(c[3]-c[1])<.7*A: continue
            E.append((e,[(c[0]-x)/cw,(c[1]-y)/ch,(c[2]-x)/cw,(c[3]-y)/ch]))
        return im.resize((W,H),r.choice([Image.BICUBIC,Image.BILINEAR,Image.LANCZOS]),box=(x,y,x+cw,y+ch),reducing_gap=None),E
    def near(s,m,im,W,H,r):
        """the second look: the surroundings of some thing, about twice as large. Also gives the things that fell outside"""
        w,h=im.size; k=r.uniform(1.6,2.6); cw,ch=min(w,W/k),min(h,H/k); b=r.choice(m["E"])["b"]; x,y=[min(max(((b[i]+b[i+2])/2)*n-c/2+r.uniform(-.38,.38)*c,0),n-c) for i,n,c in((0,w,cw),(1,h,ch))]; E=[]; O=[]; seen=set()
        for e in m["E"]:
            b=e["b"]; a=[b[0]*w,b[1]*h,b[2]*w,b[3]*h]; c=[max(a[0],x),max(a[1],y),min(a[2],x+cw),min(a[3],y+ch)]
            if e.get("p"): e=dict(e,p=[p for p in e["p"] if not COUNT.match(p)])
            if e.get("p")==[]: continue
            if c[2]<=c[0] or c[3]<=c[1]: O.append(e); continue
            seen.add(e.get("t","").lower())
            if c[2]-c[0]>2 and c[3]-c[1]>2 and (c[2]-c[0])*(c[3]-c[1])>=.7*(a[2]-a[0])*(a[3]-a[1]): E.append((e,[(c[0]-x)/cw,(c[1]-y)/ch,(c[2]-x)/cw,(c[3]-y)/ch]))
        return im.resize((W,H),r.choice([Image.BICUBIC,Image.BILINEAR,Image.LANCZOS]),box=(x,y,x+cw,y+ch)),E,[e for e in O if (e.get("t","").lower() or e.get("p")) and e.get("t","").lower() not in seen-{""}]
    def __iter__(s):
        wi=torch.utils.data.get_worker_info(); k=wi.id if wi else 0; N=wi.num_workers if wi else 1; r=random.Random(s.seed*1000+k); spare=["open the printer settings"]*4; have={}; G=torch.Generator().manual_seed(s.seed*1000+k)
        def scan():
            """every source is a name or a pattern like d/aria*; each worker holds its own shards, new ones are picked up while training"""
            P=[]
            for p in s.paths:
                f=[x[:-5] for x in sorted(glob.glob(p+".json"))]; f=[x for i,x in enumerate(f) if i%N==k] if len(f)>=N else f[k%len(f):k%len(f)+1] if f else []
                for x in f: have.setdefault(x,None) or have.__setitem__(x,Pool(x))
                P.append([have[x] for x in f])
            return P
        for it in range(s.steps):
            if it%40==0: P=scan(); w=[(s.weights[i] if s.weights else sum(len(p.m) for p in q)) if q else 0 for i,q in enumerate(P)]
            W,H=r.choice(s.sizes); B=max(1,round(s.budget/(W*H/1024))); skip=r.random()<s.skip
            def one():
                """a screen with its questions, and the tiles of it that show anything"""
                while 1:
                    q=r.choices(P,w)[0]; p=r.choices(q,[len(x.m) for x in q])[0]; m=p.one(r,W,H)
                    z2=r.random()<s.zoom; out=[]
                    try:
                        if z2: im,E,out=s.near(m,p.img(m),W,H,r)
                        else: im,E=s.view(m,p.img(m),W,H,r)
                    except Exception: continue
                    if not E: continue
                    X=[]
                    if s.gone and r.random()<s.gone:
                        im,E2,X=erase(im,E,m["E"],r,r.randint(1,4))
                        if not E2: continue
                        E=E2
                    A=[]; mine={e.get("t","").lower() for e,_ in E}|{e.get("t","").lower() for e in m["E"]}; r.shuffle(E); z=0
                    while len(A)<s.Q and z<3:  # other ways to ask for the same thing once all things are used
                        for e,b in E:
                            if len(A)>=s.Q: break
                            t=ask(e,r)
                            if t and all(t!=a[0] for a in A): A.append((t,b,1))
                        z+=1
                    if not A: continue
                    for j in range(len(A)):
                        if z2:
                            if out and r.random()<max(.2,s.absent):
                                t=ask(r.choice(out),r)
                                if t: A[j]=(t,[0,0,0,0],0)
                            continue
                        if r.random()<s.absent:
                            if m.get("fix"):
                                if m["no"]: t=r.choice(m["no"]); A[j]=(t if r.random()<.5 else r.choice(["Click ","click on "])+t,[0,0,0,0],0)
                                continue
                            t=r.choice(spare)
                            if not any(x and len(x)>2 and x in t.lower() for x in mine): A[j]=(t,[0,0,0,0],0)
                    on={a[0].lower() for a in A}
                    for e in X:  # what was taken out is asked for as well
                        t=ask(e,r)
                        if t and t.lower() not in on and (e.get("p") or not GEN.search(t)): (A.append if len(A)<s.Q else lambda x: A.__setitem__(r.randrange(len(A)),x))((t,[0,0,0,0],0))
                    for t,_,h in A:
                        if h and not GEN.search(t) and not m.get("fix"): spare.append(t)
                    del spare[:-400]; im=np.array(im); return im,A,full(im,r.choice((0,2,2,6))) if skip else None
            if not skip: yield s.batch([one() for _ in range(B)],W,H,None,G); continue
            X=sorted((one() for _ in range(4*B)),key=lambda x:x[2].sum()); Y=[[]]  # screens with about as many full tiles go together
            for x in X:
                if Y[-1] and max(x[2].sum(),1)*(len(Y[-1])+1)>s.budget: Y.append([])
                Y[-1].append(x)
            r.shuffle(Y)
            for x in Y: yield s.batch(x,W,H,r,G)
    def batch(s,X,W,H,r,G):
        B=len(X); ids=[];box=[];here=[];o={}
        for im,A,_ in X: tk=[encode(s.tok,t,s.T) for t,_,_ in A]; pad=s.Q-len(A); ids.append(tk+[tk[0]]*pad); box.append([b for _,b,_ in A]+[[0]*4]*pad); here.append([h for *_,h in A]+[-1]*pad)
        if r is not None:
            k=max(int(f.sum()) for *_,f in X); o["tiles"]=torch.stack([torch.from_numpy(np.sort(np.concatenate((np.flatnonzero(f),np.array(r.sample(list(np.flatnonzero(~f)),k-int(f.sum())),dtype=np.int64))))) for *_,f in X])
        T=max(len(t) for q in ids for t in q)+8; bx=torch.tensor(box,dtype=torch.float32); he=torch.tensor(here); I=torch.zeros(B,s.Q,T,dtype=torch.long); la=torch.zeros(B,s.Q,dtype=torch.long); mi=(bx[...,:2]+bx[...,2:])/2; off=(torch.rand(B,s.Q,2,generator=G)*.6-.3)*(torch.rand(B,s.Q,1,generator=G)<.5); c=((mi+off*(bx[...,2:]-bx[...,:2]))*1000).round().clamp(0,999).long()  # half of the time the middle, else some other place well inside
        dg=torch.stack([c[...,i]//10**j%10 for i in (0,1) for j in (2,1,0)],-1)
        for b in range(B):
            for q in range(s.Q): t=ids[b][q]; d=dg[b,q].tolist(); v=t+[15+x for x in d[:3]]+YK+[15+x for x in d[3:5]]; I[b,q,:len(v)]=torch.tensor(v); la[b,q]=len(t)-1
        return dict(px=torch.stack([torch.from_numpy(x[0]).permute(2,0,1) for x in X]),ids=I,last=la,box=bx,here=he,dg=dg,**o)
VE,EN=248054,248046; YK=[1288,88,763]  # ,"y":
PREAMBLE='Localize an element on the GUI image according to the provided target and output a click position.\n * You must output a valid JSON following the format: {"x": int, "y": int}\n Your target is:\n'
def pre_ids(tok): return tok.encode("<|im_start|>user\n"+PREAMBLE+"<|vision_start|>",add_special_tokens=False).ids
TAIL=[198,4754,87,763] if os.environ.get("SHORT") else [198,248045,74455,198,248068,271,248069,271,4754,87,763]
def encode(tok,t,T=40): x=tok.encode(t,add_special_tokens=False).ids; return [VE]+x[:T]+[EN]+TAIL
