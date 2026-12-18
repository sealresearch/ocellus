"""round the weights to few bits so that the layers' answers on real screens change as little as possible (GPTQ).
gptq.py net.pt out.pt data=up/cal init=m/holo steps=90 bits=vision:5,mix:4,mlp:4,heads:6 [hess=file]   SHORT=1 and the tokenizer of the packed file should be set as in training"""
import sys,os,re,time,torch; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import net,pack; from data import Screens,pre_ids
G=pack.G; LS=pack.LS
def solve(W,H,bits,damp=.01):
    W=W.float().clone(); o,K=W.shape; n=2**(bits-1); H=H.double(); H=(H+H.T)/2; d=H.diagonal().clone(); I=torch.eye(K,device=H.device,dtype=H.dtype); H=H+I*(damp*d.mean()+1e-8); hd=H.diagonal().float().clone()
    for t in range(4):
        L,bad=torch.linalg.cholesky_ex(H)
        if bad==0: break
        H=H+I*damp*10**(t+1)*d.mean()
    V=torch.cholesky_inverse(L); U=torch.linalg.cholesky((V+V.T)/2,upper=True).float(); assert U.isfinite().all(); del L,V,H
    S=torch.empty(o,K//G,device=W.device); Q=torch.empty_like(W)
    for a in range(0,K,G):
        B=W[:,a:a+G].clone(); s=pack.scale_of(B[:,None],bits,hd[a:a+G]); S[:,a//G]=s[:,0]; E=torch.empty_like(B); u=U[a:a+G,a:a+G]
        for j in range(G):
            q=(B[:,j:j+1]/s).round().clamp(-n,n-1)*s; Q[:,a+j]=q[:,0]; e=(B[:,j:j+1]-q)/u[j,j]; E[:,j]=e[:,0]
            if j+1<G: B[:,j+1:]-=e@u[j:j+1,j+1:]
        if a+G<K: W[:,a+G:]-=E@U[a:a+G,a+G:]
    return Q,S
SAME={"in_proj_z":"in_proj_qkv","up_proj":"gate_proj","k_proj":"q_proj","v_proj":"q_proj"}
def first(n): a,b=n.rsplit(".",1); return a+"."+SAME.get(b,b)
@torch.no_grad()
def seen(n,names,batches,pre,words=1.):
    """what goes into every matrix: mean outer product, the many rows of the screen and the few of the questions weighed alike"""
    H={};C={}; M=dict(n.named_modules())
    def hook(k):
        def f(m,i):
            x=i[0]; t=(k,x.ndim); x=x.flatten(0,-2).float()
            with torch.autocast("cuda",enabled=False): H[t]=H.get(t,0)+x.T@x
            C[t]=C.get(t,0)+len(x)
        return f
    hs=[M[k].register_forward_pre_hook(hook(k)) for k in {first(x) for x in names}]
    for b in batches:
        b={k:v.cuda() for k,v in b.items()}; h,w=b["px"].shape[2:]; x,fine,q=n(b["px"].float()/127.5-1,pre,b["ids"]); n.point(x,fine,q,b["last"],h//32,w//32)
    for h in hs: h.remove()
    o={}
    for (k,d),h in H.items(): o[k]=o.get(k,0)+h/C[k,d]*(words if d==4 else 1.)
    return {k:v.cpu() for k,v in o.items()}
if __name__=="__main__":
    a=dict(data="up/cal",init="m/holo",tok="",steps=90,bits="vision:5,mix:4,mlp:4,heads:6",hess="",words=1.); a.update({k:type(a[k])(v) for k,v in (x.split("=",1) for x in sys.argv[3:])}); t=time.time()
    from tokenizers import Tokenizer; tok=Tokenizer.from_file(a["tok"] or a["init"]+"/tokenizer.json"); sd=torch.load(sys.argv[1],map_location="cpu",weights_only=True); names=pack.names(sd); B=[(p,int(b)) for p,b in (x.split(":") for x in a["bits"].split(","))]; bits=lambda n:next(b for p,b in B if re.search(p,n))
    if a["hess"] and os.path.exists(a["hess"]): H=torch.load(a["hess"],weights_only=True)
    else:
        n=net.load_open(a["init"]).cuda(); n.load_state_dict({k:v for k,v in sd.items()},strict=False); n.eval(); H=seen(n,names,Screens(a["data"].split(","),tok,Q=12,budget=1500,seed=9,steps=a["steps"]),torch.tensor(pre_ids(tok),device="cuda"),a["words"]); del n; torch.cuda.empty_cache()
        if a["hess"]: torch.save(H,a["hess"])
    print("measured",round(time.time()-t),"s",flush=True); o={}; w=[]
    for n in names:
        W=sd[n+".weight"].cuda().float(); h=H[first(n)].cuda(); Q,S=solve(W,h,bits(n)); r=lambda E:(((E@h)*E).sum()/((W@h)*W).sum()).item(); w.append((r(Q-W),n)); o[n]=(Q.to(torch.bfloat16).cpu(),S.cpu(),bits(n))
    torch.save(o,sys.argv[2]); w.sort(reverse=True); print("done",round(time.time()-t),"s; change of the output, mean",sum(x for x,_ in w)/len(w),"worst",[(round(x,4),n) for x,n in w[:6]])
