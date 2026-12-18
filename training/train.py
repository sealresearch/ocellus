"""train the finder to answer in two ways at once: write the place in digits (what the open model can already do) and point at a cell.
train.py out init=path data=a,b steps=.. lr=.. freeze=0|1 ..."""
import faulthandler; faulthandler.enable()
import sys,os,json,time,math,random,io,torch,torch.nn.functional as F,numpy as np; from PIL import Image
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import net,pack; from data import Screens,encode,pre_ids,full,YK
class Adam:
    """AdamW that keeps its two running averages in 16 bits: 4 bytes per weight instead of 8"""
    def __init__(s,G,b1=.9,b2=.98,wd=.01): s.G,s.b1,s.b2,s.wd,s.t=G,b1,b2,wd,0; s.S={}
    @torch.no_grad()
    def step(s):
        s.t+=1; c1=1-s.b1**s.t; c2=1-s.b2**s.t
        for g in s.G:
            for p in g["params"]:
                if p.grad is None: continue
                if p not in s.S: s.S[p]=(torch.zeros_like(p,dtype=torch.bfloat16),torch.zeros_like(p,dtype=torch.bfloat16))
                m,v=s.S[p]; d=p.grad.to(torch.bfloat16); m.lerp_(d,1-s.b1); v.mul_(s.b2).addcmul_(d,d,value=1-s.b2); p.mul_(1-g["lr"]*s.wd*(p.ndim>1)); p.addcdiv_(m.float(),v.float().div_(c2).sqrt_().add_(1e-8),value=-g["lr"]/c1)
    def zero_grad(s):
        for g in s.G:
            for p in g["params"]: p.grad=None
def pick(c,j): return c.expand(len(j),-1,-1).gather(1,j.flatten(1)[...,None].expand(-1,-1,c.shape[-1])).view(*j.shape,c.shape[-1])  # rows j (B,Q,k) of c (B or 1,N,d)
def loss(o,box,here,W,H,n,drop=0.,k=4):
    """score: all probability on cells inside the thing (or on "not here"); box: from the cells it would pick"""
    c=o["c"]; S=torch.tensor([W,H,W,H],device=box.device,dtype=torch.float32); b=box*S; ins=((c[:,None]>b[...,None,:2])&(c[:,None]<b[...,None,2:])).all(-1); mid=(b[...,:2]+b[...,2:])/2; d=(c[:,None]-mid[...,None,:]).abs().amax(-1); ins|=d==d.amin(-1,keepdim=True)
    lp=torch.cat((o["heat"],o["null"][...,None]),-1).log_softmax(-1); on=here==1; off=here==0; l=torch.where(on,-lp[...,:-1].masked_fill(~ins,-torch.inf).logsumexp(-1),-lp[...,-1]); ok=here>=0
    keep=ok.clone()
    if drop>0 and ok.sum()>8: keep&=l.detach()<=torch.quantile(l.detach()[ok].float(),1-drop)
    ls=(l*keep).sum()/keep.sum().clamp(min=1); lb=ls*0
    if on.any():
        j=lp[...,:-1].masked_fill(~ins,-torch.inf).topk(k,-1); v=torch.isfinite(j.values)&(on&keep)[...,None]; K=pick(o["K"],j.indices); p=n.heads.boxes(K,o["bq"][...,None,:]); cc=pick(c,j.indices); wh=(b[...,2:]-b[...,:2]).clamp(min=4)[...,None,:]
        ctr=(cc+p[...,:2]*16-mid[...,None,:])/wh.clamp(min=12); sz=p[...,2:]-(wh/4).log2(); lb=((F.smooth_l1_loss(ctr,torch.zeros_like(ctr),beta=.2,reduction="none").sum(-1)*2+F.smooth_l1_loss(sz,torch.zeros_like(sz),beta=.5,reduction="none").sum(-1)*.5)*v).sum()/v.sum().clamp(min=1)
    return ls,lb,l.detach()
@torch.no_grad()
def point(o,n,W,H,k=24):
    """-> places (…,2) in 0..1 for three ways to read the answer, and how sure, and the chance of "not here" """
    c=o["c"]; p=torch.cat((o["heat"],o["null"][...,None]),-1).softmax(-1); t=p[...,:-1].topk(k,-1); K=pick(o["K"],t.indices); b=n.heads.boxes(K,o["bq"][...,None,:]); cc=pick(c,t.indices); m=cc+b[...,:2]*16; wh=4*2**b[...,2:]
    S=torch.tensor([W,H],device=m.device,dtype=torch.float32); ib=((m[...,None,:,:]-m[...,:,None,:]).abs()<wh[...,:,None,:]/2).all(-1); sc=(ib*t.values[...,None,:]).sum(-1); g=sc.argmax(-1,keepdim=True); w=ib.gather(-2,g[...,None].expand(-1,-1,-1,k))[...,0,:]*t.values
    return dict(cell=cc[...,0,:]/S,mid=m[...,0,:]/S,vote=((w[...,None]*m).sum(-2)/w.sum(-1,keepdim=True))/S,sure=sc.max(-1).values,none=p[...,-1])
def dev_tasks(p,n):
    f=open(p+".bin","rb"); o=[]
    for m in json.load(open(p+".json"))[:n]: f.seek(m["o"]); o.append((np.array(Image.open(io.BytesIO(f.read(m["n"]))).convert("RGB")),m["t"],m["b"]))
    return o
def digit_loss(n,q,last,dg,here,box,inner=.35):
    """next digit at the six places where one is written. Every digit that can still lead to a place well inside the thing counts as right; "none" instead of the first digit when the thing is not there"""
    at=last[...,None]+torch.tensor([0,1,2,6,7,8],device=q.device); h=q.gather(2,at.clamp(max=q.shape[2]-1)[...,None].expand(-1,-1,-1,q.shape[-1])); lp=(h@n.digits.T).float().log_softmax(-1); mi=(box[...,:2]+box[...,2:])*500; wh=(box[...,2:]-box[...,:2])*1000; lo,hi=mi-wh*inner,mi+wh*inner; k=torch.arange(10,device=q.device); ok=torch.zeros(*lp.shape,dtype=torch.bool,device=q.device)
    for i in (0,1):
        base=torch.zeros_like(last)
        for j,st in enumerate((100,10,1)): c=i*3+j; a=base[...,None]+k*st; ok[...,c,:10]=(a<=hi[...,i,None])&(a+st-1>=lo[...,i,None]); d=dg[...,c]; ok[...,c,:10]|=k==d[...,None]; base=base+d*st
    on=here==1; no=here==0; l=-lp.masked_fill(~ok,-torch.inf).logsumexp(-1); l=torch.where(on[...,None],l,0.); l[...,0]=torch.where(no,-lp[...,0,10],l[...,0]); return l
@torch.no_grad()
def write(n,R,ids,last):
    """greedy digits for (B,Q) questions -> x,y in 0..1, chance of "none", and of the written digits"""
    B,Q=last.shape; T=int(last.max())+9; I=torch.zeros(B,Q,T,dtype=torch.long,device=ids.device); k=min(T,ids.shape[2]); m=torch.arange(k,device=ids.device)[None,None]<=last[...,None]; I[...,:k]=ids[...,:k]*m; D=[]; lp=0
    put=lambda o,v:I.scatter_(2,(last+o)[...,None],v[...,None])
    for i,o in enumerate((0,1,2,6,7,8)):
        h=n.ask(R,I).gather(2,(last+o)[...,None,None].expand(-1,-1,1,net.D))[:,:,0]; p=(h@n.digits.T.float()).log_softmax(-1)
        if i==0: none=p[...,10].exp()
        v,d=p[...,:10].max(-1); D.append(d); lp=lp+v
        if o<8: put(o+1,d+15)
        if o==2:
            for j,t in enumerate(YK): put(4+j,torch.full_like(d,t))
    return torch.stack(((D[0]*100+D[1]*10+D[2])/1000,(D[3]*100+D[4]*10+D[5])/1000),-1),none,lp.exp()
@torch.no_grad()
def answer(n,px,pre,ids,last,tiles=None):
    W,H=px.shape[3],px.shape[2]; R=n.read(px,pre,tiles); xy,none,sure=write(n,R,ids,last); q=n.ask(R,ids[...,:int(last.max())+1]); o=point(n.point(R["x"],R["fine"],q,last,H//32,W//32,tiles),n,W,H); return dict(digits=xy,dnone=none,dsure=sure,**o)
@torch.no_grad()
def test(n,T,tok,pre,scale=1.,empty=2):
    n.eval(); Z={k:[] for k in("digits","vote","mid","either","none","dnone")}
    for im,t,b in T:
        h,w=im.shape[:2]; W,H=[max(32,round(v*scale/32)*32) for v in (w,h)]; a=np.array(Image.fromarray(im).resize((W,H),Image.BICUBIC)); tl=None if empty<0 else torch.from_numpy(full(a,empty).nonzero()[0]).cuda()[None]; px=torch.from_numpy(a).cuda().permute(2,0,1)[None].float()/127.5-1; i=torch.tensor([[encode(tok,t)]],device="cuda"); o=answer(n,px,pre,i,torch.tensor([[i.shape[-1]-1]],device="cuda"),tl); g={}
        for k in("digits","mid","vote"): x,y=o[k][0,0].tolist(); g[k]=b[0]<=x<=b[2] and b[1]<=y<=b[3]; Z[k].append(g[k])
        Z["either"].append(g["digits"] or g["vote"]); Z["none"].append(o["none"].item()>.5); Z["dnone"].append(o["dnone"].item()>.5)
    n.train(); torch.cuda.empty_cache(); return {k:round(100*float(np.mean(v)),1) for k,v in Z.items()}
@torch.no_grad()
def held(n,paths,tok,pre,steps=40):
    """screens kept out of training: hits per source, and how well "not here" is told apart"""
    n.eval(); o=[]
    for p in paths:
        S={k:[] for k in("digits","vote","says none","says none right")}
        for b in Screens([p],tok,Q=12,budget=1100,seed=5,absent=.25,steps=steps,sizes=[(1376,768),(1504,992),(1920,1088)]):
            b={k:v.cuda() for k,v in b.items()}; r=answer(n,b["px"].float()/127.5-1,pre,b["ids"],b["last"]); B=b["box"]; on=b["here"]==1; off=b["here"]==0
            for k in("digits","vote"): x=r[k]; S[k]+=((x>=B[...,:2])&(x<=B[...,2:])).all(-1)[on].tolist()
            S["says none"]+=(r["dnone"][on]>.5).tolist(); S["says none right"]+=(r["dnone"][off]>.5).tolist()
        o.append(f"{os.path.basename(p)}: "+" ".join(f"{k} {100*np.mean(v):.1f}" for k,v in S.items())+f" (n {len(S['vote'])}+{len(S['says none right'])})")
    n.train(); return o
if __name__=="__main__":
    out=sys.argv[1]; a=dict(init="m/holo",data="d/a0",steps=1000,lr=2e-5,hlr=1e-3,freeze=0,Q=12,budget=2200,accum=1,keep=48.,dev=200,every=250,drop=0.,seed=0,first=0,workers=4,absent=.12,w="",bw=.5,dw=1.,pw=.3,resume="",minutes=0.,devset="up/dev",hold="",ema=0.,warm=300,start=0,log=50,dump=0,tower=0,comp=0,pd=0,skip=0.,words="",zoom=0.,gone=0.,pull=0.,base="base.pt")
    for x in sys.argv[2:]: k,v=x.split("=",1); a[k]=type(a[k])(float(v)) if isinstance(a[k],int) else type(a[k])(v)
    if a["dump"]: faulthandler.dump_traceback_later(a["dump"],repeat=True)
    print(a,flush=True); torch.backends.cuda.matmul.allow_tf32=True; from tokenizers import Tokenizer; tok=Tokenizer.from_file(a["init"]+"/tokenizer.json"); torch.manual_seed(a["seed"]); n=net.load_open(a["init"],torch.bfloat16 if a["freeze"] else torch.float32).cuda()
    if a["resume"]: n.load_state_dict({k:v.float() if not a["freeze"] else v for k,v in torch.load(a["resume"],map_location="cpu",weights_only=True).items()},strict=False)
    if a["words"]: n.embed.weight.data.copy_(pack.unwords(torch.load(a["words"],map_location="cuda",weights_only=True)))  # the word table as the small file holds it
    n.embed.weight.requires_grad_(False); n.embed.to(torch.bfloat16)
    if a["comp"]: n.compile()
    if a["first"] or not a["tower"]:  # leave the picture tower and the first layers as they are
        for q in [n.vision,*n.layers[:a["first"]]]: q.to(torch.bfloat16).requires_grad_(False)
    hp=list(n.heads.parameters()); bp=[p for k,p in n.named_parameters() if not k.startswith("heads.") and p.requires_grad]
    if a["freeze"]:
        for p in bp: p.requires_grad_(False)
    G=[dict(params=hp,lr=a["hlr"],b=a["hlr"])]+([] if a["freeze"] else [dict(params=bp,lr=a["lr"],b=a["lr"])]); op=Adam(G)
    D=Screens(a["data"].split(","),tok,Q=a["Q"],budget=a["budget"],seed=a["seed"]+1,absent=a["absent"],weights=[float(x) for x in a["w"].split(",")] if a["w"] else None,skip=a["skip"],zoom=a["zoom"],gone=a["gone"]); L=iter(torch.utils.data.DataLoader(D,batch_size=None,num_workers=a["workers"],pin_memory=True,prefetch_factor=4 if a["workers"] else None)); T=dev_tasks(a["devset"],a["dev"]) if a["dev"] else []; ema={k:v.detach().cpu().clone() for k,v in n.named_parameters() if v.requires_grad} if a["ema"] else None; pre=torch.tensor(pre_ids(tok),device="cuda"); t0=time.time(); A=[]; sc=qs=wait=0; tl=t0
    base=torch.load(a["base"],map_location="cpu",weights_only=True,mmap=True) if a["pull"] else {}; own=[(v,base[k]) for k,v in n.state_dict(keep_vars=True).items() if k in base and v.requires_grad and not k.startswith("heads.")]
    if base: print(len(own),"weights are pulled back to where they started, in",a["pull"],"steps",flush=True)
    if a["start"] and T: print("  dev 0",test(n,T,tok,pre),flush=True)
    for s in range(1,a["steps"]+1):
        pr=s/a["steps"]; pr=max(pr,(time.time()-t0)/60/a["minutes"]) if a["minutes"] else pr; f=min(1,s/a["warm"])*(.5+.5*math.cos(math.pi*min(1,pr)))*.97+.03
        for g in G: g["lr"]=g["b"]*f
        for _ in range(a["accum"]):
            w0=time.time(); b=next(L); wait+=time.time()-w0; b={k:v.cuda(non_blocking=True) for k,v in b.items()}; px=b["px"].float()/127.5-1; H,W=px.shape[2:]; ti=b.get("tiles"); x,fine,q=n(px,pre,b["ids"],ck=24-min(24-a["first"],int(a["keep"]*1000/(len(px)*((H*W/1024 if ti is None else ti.shape[1])+50+b["ids"][0].numel())))),tiles=ti); ok=b["here"]>=0; ld=digit_loss(n,q,b["last"],b["dg"],b["here"],b["box"]); d=ld.sum(-1); keep=ok.clone()
            if a["drop"]>0 and s>a["warm"]: keep&=d.detach()<=torch.quantile(d.detach()[ok].float(),1-a["drop"])
            h2=torch.where(keep,b["here"],-1); ls,lb,l=loss(n.point(*((x.detach(),fine,q.detach()) if s<=a["pd"] else (x,fine,q)),b["last"],H//32,W//32,ti),b["box"],h2,W,H,n); ld=(d*keep).sum()/keep.sum().clamp(min=1)
            ((a["dw"]*ld+a["pw"]*(ls+a["bw"]*lb))/a["accum"]).backward(); n.back(); A.append((ls.item(),lb.item(),(l[ok]<.7).float().mean().item(),ld.item(),(d[ok]<.7).float().mean().item())); sc+=len(px); qs+=int(ok.sum())
        gn=torch.nn.utils.clip_grad_norm_(hp,1.); gb=0. if a["freeze"] else torch.nn.utils.clip_grad_norm_(bp,1.); op.step(); op.zero_grad()
        if own and s%50==0:  # what the open model could do must not be forgotten
            with torch.no_grad(): [v.data.lerp_(w.to(v.device,non_blocking=True).to(v.dtype),1-math.exp(-50*f/a["pull"])) for v,w in own]
        if ema and s%20==0: e=min(a["ema"],s/(s+50))**20; torch._foreach_lerp_(list(ema.values()),[v.detach().cpu() for v in n.parameters() if v.requires_grad],1-e)
        if s%a["log"]==0: m=np.mean(A,0); A=[]; print(f"{s} digits {m[3]:.3f} right {m[4]:.3f} | point {m[0]:.3f} box {m[1]:.3f} right {m[2]:.3f} | grad {float(gn):.2f} {float(gb):.2f} {sc/(time.time()-tl):.2f} screens/s {qs/(time.time()-tl):.0f} questions/s waiting {100*wait/(time.time()-tl):.0f}% {torch.cuda.max_memory_allocated()/1e9:.1f} GB",flush=True); sc=qs=wait=0; tl=time.time()
        last=s==a["steps"] or (a["minutes"] and (time.time()-t0)/60>a["minutes"])
        if s%a["every"]==0 or last:
            if ema: back={k:v.detach().cpu().clone() for k,v in n.named_parameters() if k in ema}; [v.data.copy_(ema[k]) for k,v in n.named_parameters() if k in ema]
            torch.save({k:(v.to(torch.bfloat16) if not k.startswith("heads.") else v).cpu() for k,v in n.state_dict().items() if not a["freeze"] or k.startswith(("heads.","digits"))},out+".tmp"); os.replace(out+".tmp",out+".pt")
            if T: print("  dev",s,test(n,T,tok,pre,empty=-1),flush=True)
            if T and a["skip"]: print("  dev without empty tiles",s,test(n,T,tok,pre,empty=2),flush=True)
            if a["hold"]: print("  held",s,*held(n,a["hold"].split(","),tok,pre),sep="\n      ",flush=True)
            if ema: [v.data.copy_(back[k]) for k,v in n.named_parameters() if k in ema]; del back; torch.cuda.empty_cache()
        if s%a["every"]==0: sc=qs=wait=0; tl=time.time()
        if last: break
