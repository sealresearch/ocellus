"""checkpoint of the finder -> one small file for the engine.
pack.py net.pt out.bin [vision=6 layers=5 mlp=4 heads=6 top=32768 rest=4 gptq=file tok=m/holo/tokenizer.json kernels=engine/kernels/flash.xz speech=speech/tag.pt words=words.pt]"""
import sys,torch,json,lzma,zlib,struct,re,os; from concurrent.futures import ThreadPoolExecutor as T
G=64; LS=8  # weights per scale, scale steps per doubling
def names(sd): return [k[:-7] for k in sd if k.endswith(".weight") and sd[k].ndim==2 and (re.match(r"vision\.(patch|m1|m2|blocks\.\d+\.(qkv|proj|fc1|fc2))\.|layers\.\d+\.(mlp\.|mix\.(in_proj_qkv|in_proj_z|out_proj|[qkvo]_proj))|heads\.(key|fine)\.",k))]
def bits_of(n,o): return o["heads"] if n.startswith("heads") else o["vision"] if n.startswith("vision") else o["mlp"] if ".mlp." in n else o["layers"]
def scale_of(X,bits,h=None,it=40):  # X [o,groups,G] -> signed scale on a log grid with the least squared error
    n=2**(bits-1); mx=X.abs().amax(-1,keepdim=True).clamp(min=1e-8); sg=torch.where(X.gather(-1,X.abs().argmax(-1,keepdim=True))>0,-1.,1.); bs=be=None; h=1. if h is None else h
    for f in torch.linspace(.2 if bits<4 else .4,1.1,it):
        s=torch.exp2((torch.log2(mx*f/n)*LS).round()/LS)*sg; e=(((X/s).round().clamp(-n,n-1)*s-X)**2*h).sum(-1,keepdim=True)
        if bs is None: bs,be=s,e
        else: bs=torch.where(e<be,s,bs); be=torch.minimum(e,be)
    return bs[...,0]
def z(b): c=zlib.compressobj(9,zlib.DEFLATED,-15,9,zlib.Z_HUFFMAN_ONLY); return c.compress(b)+c.flush()
def lz(b): return lzma.compress(b,preset=9|lzma.PRESET_EXTREME)
def scb(S): l=torch.log2(S.abs())*LS; sm=l.max().round(); return ((sm-l.round()).clamp(0,127).to(torch.uint8)|((S<0).to(torch.uint8)<<7)).cpu().numpy(),float(sm)
def bf(t): return t.detach().to(torch.bfloat16).cpu().contiguous().view(torch.uint16).numpy().tobytes()
ALL=248064  # words of the tokenizer, rounded up; the special tokens among them are kept apart
SP=[248045,248046,248053,248054]
def words(E,top=32768,d=4,it=25):
    """the word table: the first `top` tokens with 4 bits per number; of the rarer rest every d numbers are one of 256 patterns (8/d bits per number) and the row has its own size; the few special ones as they are"""
    X=E[:top].float().view(top,-1,G); s=scale_of(X,4); o=dict(q=((X/s[...,None]).round().clamp(-8,7)+8).to(torch.uint8).view(top,-1).cpu(),s=s.cpu(),sp=E[SP].cpu(),a=torch.zeros(0))
    if d:
        Y=E[top:ALL].float(); r=Y.pow(2).mean(1,keepdim=True).sqrt().clamp(min=1e-9); Z=(Y/r).view(len(Y),-1,d); M=Z.shape[1]; torch.manual_seed(0); T=Z[torch.randperm(len(Z),device=E.device)[:98304]]; C=T[:256].clone().transpose(0,1); asg=lambda X:torch.cat([torch.cdist(x.transpose(0,1),C).argmin(-1) for x in X.split(4096)],1)
        for _ in range(it): a=asg(T); S=torch.zeros_like(C).scatter_add_(1,a[...,None].expand(-1,-1,d),T.transpose(0,1)); c=torch.zeros(M,256,device=E.device).scatter_add_(1,a,torch.ones_like(a,dtype=torch.float)); C=torch.where(c[...,None]>0,S/c[...,None].clamp(min=1),C)
        C=C.to(torch.bfloat16).float(); a=asg(Z); R=C.gather(1,a[...,None].expand(-1,-1,d)).transpose(0,1).reshape(len(Y),-1); g=(Y*R).sum(1)/(R*R).sum(1); print("rare words, error",round(float(((R*g[:,None]-Y)**2).sum()/(Y**2).sum()),3)); o.update(C=C.cpu(),a=a.T.to(torch.uint8).cpu(),g=g.cpu())
    return o
def unwords(w,n=248320):
    """-> the whole table again, as the engine reads it"""
    k=len(w["q"]); E=torch.zeros(n,w["sp"].shape[1],dtype=torch.bfloat16,device=w["q"].device); E[:k]=((w["q"].float()-8).view(k,-1,G)*w["s"].float()[...,None]).view(k,-1)
    if len(w["a"]): a=w["a"].long().T; C=w["C"].float(); E[k:ALL]=C.gather(1,a[...,None].expand(-1,-1,C.shape[-1])).transpose(0,1).reshape(a.shape[1],-1)*w["g"].to(torch.bfloat16).float()[:,None]
    E[SP]=w["sp"].to(E); return E
def ready(path):
    """the six kernels for recurrence and attention, compiled from flash-linear-attention with Triton: sources, names with their launch sizes, tile sizes"""
    d=json.loads(lzma.decompress(open(path,"rb").read())); return d["src"],d["k"],d["tiles"]
def main(src,out,**a):
    o=dict(vision=6,layers=5,mlp=4,heads=6,top=32768,rest=4,gptq="",tok="m/holo/tokenizer.json",kernels=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/engine/kernels/flash.xz",speech="",words=""); o.update({k:type(o[k])(v) for k,v in a.items()}); dev="cuda" if torch.cuda.is_available() else "cpu"
    B=[]; off=0
    def put(b): nonlocal off; B.append(b); r=(off,len(b)); off+=len(b); return r
    sd=torch.load(src,map_location="cpu",weights_only=True); gq=torch.load(o["gptq"],map_location="cpu",weights_only=True) if o["gptq"] else {}; H=dict(q={},d={}); qn=names(sd); err={}
    for n in qn:
        b=bits_of(n,o); k=2**(b-1); W=sd[n+".weight"].to(dev).float(); N,K=W.shape; X=W.view(N,-1,G)
        if n in gq: Q,S,b=gq[n]; k=2**(b-1); S=S.to(dev).float(); X=Q.to(dev).float().view(N,-1,G)
        else: S=torch.cat([scale_of(x,b) for x in X.split(512)])
        q=(X/S[...,None]).round().clamp(-k,k-1); err[n]=float(((q*S[...,None]-W.view(N,-1,G))**2).sum()/(W**2).sum()); q=(q+k).to(torch.uint8).view(-1); P=(q if b>4 else q[::2]|(q[1::2]<<4)).cpu().numpy().tobytes(); c,sm=scb(S); C=1<<21
        H["q"][n]=([put(x) for x in T(16).map(z,[P[i:i+C] for i in range(0,len(P),C)])],put(z(c.tobytes())),sm,b,N,K)
    for n,t in sd.items():
        if n[:-7] in qn or n.startswith("embed") or ".in_proj_a" in n or ".in_proj_b" in n: continue
        if n=="vision.pos": s=(t.float().abs().amax(1)/127).to(torch.bfloat16); q=(t.float()/s.float()[:,None]).round().clamp(-127,127).to(torch.int8); H["pos"]=(put(q.numpy().tobytes()),put(bf(s)),list(t.shape)); continue
        H["d"][n]=(put(bf(t)),list(t.shape))
    for i in range(24):
        if f"layers.{i}.mix.in_proj_a.weight" in sd: H["d"][f"layers.{i}.mix.ab"]=(put(bf(torch.cat((sd[f"layers.{i}.mix.in_proj_b.weight"],sd[f"layers.{i}.mix.in_proj_a.weight"])))),[32,1024])
    w=torch.load(o["words"],map_location="cpu",weights_only=True) if o["words"] else words(sd["embed.weight"].to(dev),o["top"],o["rest"]); K=o["top"]=len(w["q"]); P=w["q"]; P=(P[:,::2]|(P[:,1::2]<<4)).numpy(); c,sm=scb(w["s"])
    H["emb"]=dict(top=K,smax=sm,sc=put(z(c.tobytes())),blocks=[put(z(P[i:i+256].tobytes())) for i in range(0,K,256)],sp=SP,spv=put(bf(w["sp"])),d=0)
    if len(w["a"]): H["emb"].update(d=w["C"].shape[-1],cb=put(bf(w["C"])),gain=put(bf(w["g"])),rest=[put(z(w["a"][i:i+256].numpy().tobytes())) for i in range(0,len(w["a"]),256)]); K=ALL
    t=json.load(open(o["tok"],encoding="utf8")); V=t["model"]["vocab"]; bs=list(range(33,127))+list(range(161,173))+list(range(174,256)); cs=bs[:]; n=0
    for b in range(256):
        if b not in bs: bs.append(b); cs.append(256+n); n+=1
    D={chr(c):b for b,c in zip(bs,cs)}; mg={"".join(x.split(" ")) if isinstance(x,str) else "".join(x) for x in t["model"]["merges"]}; L=[b""]*K
    for k,i in V.items():
        if i<K and (len(k)==1 or k in mg): L[i]=bytes(D[c] for c in k)
    F=[dict(id=lzma.FILTER_LZMA2,preset=9|lzma.PRESET_EXTREME,lc=4,lp=0,pb=0)]; H["tok"]=dict(b=put(lzma.compress(bytes(map(len,L))+b"".join(L),format=lzma.FORMAT_RAW,filters=F)),n=K,sp={x["content"]:x["id"] for x in t["added_tokens"] if x["id"] in SP})
    if o["speech"]:  # the tagger of spoken words, one byte per weight
        H["txt"]={}
        for n,t in torch.load(o["speech"],map_location="cpu",weights_only=True).items():
            t=t.float(); H["txt"][n]=(put(bf(t)),None,list(t.shape))
            if t.ndim==2 and t.numel()>4096: s=(t.abs().amax(1)/127).to(torch.bfloat16); H["txt"][n]=(put((t/s.float()[:,None]).round().clamp(-127,127).to(torch.int8).numpy().tobytes()),put(bf(s)),list(t.shape))
    ks,kk,tl=ready(o["kernels"]); H["kern"]=dict(b=put(lz(json.dumps(ks).encode())),k=kk); H["tiles"]=tl
    h=lz(json.dumps(H).encode()); open(out,"wb").write(b"OWN1"+struct.pack("<I",len(h))+h+b"".join(B)); sz=lambda v:sum(x[1] for x in v)/1e6
    print(f"{(8+len(h)+off)/1e6:.1f} MB: matrices {sum(sz(v[0])+v[1][1]/1e6 for v in H['q'].values()):.1f}, words {sz(H['emb']['blocks']+H['emb'].get('rest',[])):.1f}, tokens {H['tok']['b'][1]/1e6:.2f}, small {sum(v[0][1] for v in H['d'].values())/1e6:.1f}, kernels {H['kern']['b'][1]/1e6:.2f}; error, worst matrices",sorted(((round(v,4),k) for k,v in err.items()),reverse=True)[:4])
def short_tokenizer(src,dst,K=32768):
    """the same tokenizer with only its first K tokens: longer or rarer words are written in more pieces"""
    t=json.load(open(src,encoding="utf8")); V={k:i for k,i in t["model"]["vocab"].items() if i<K}; t["model"]["vocab"]=V; t["model"]["merges"]=[m for m in t["model"]["merges"] if ("".join(m.split(" ")) if isinstance(m,str) else "".join(m)) in V]; json.dump(t,open(dst,"w",encoding="utf8"),ensure_ascii=False)
if __name__=="__main__": main(sys.argv[1],sys.argv[2],**dict(x.split("=",1) for x in sys.argv[3:]))
