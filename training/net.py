"""The finder: reads a screen once, then answers any number of "where is ...?" questions about it.

screen  -> picture tower -> 24 mixed layers -> per layer a memory (recurrent state, or keys and values) + a key for every 16x16 px cell
question -> the same layers, starting from that memory -> one query -> score of every cell and of "not on this screen", and a box at the best cell

Starts from open weights of the Qwen 3.5 0.8B family (Apache 2.0). Nothing here comes from Dexter."""
import math,json,torch,torch.nn as nn,torch.nn.functional as F
from torch.utils.checkpoint import checkpoint
D=1024; HK=16; DK=128; HEADS=8; KV=2; HD=256; VD=768; VH=12; FULL={3,7,11,15,19,23}; KD=256
lin=lambda i,o,b=False:nn.Linear(i,o,bias=b)
def rot(x,cos,sin): a,b=x.chunk(2,-1); return x*cos+torch.cat((-b,a),-1)*sin
class RMS(nn.Module):
    def __init__(s,d): super().__init__(); s.weight=nn.Parameter(torch.zeros(d))  # stored as the difference from 1
    def forward(s,x): return F.rms_norm(x.float(),x.shape[-1:],1+s.weight.float(),1e-6).to(x.dtype)
try:
    from fla.ops.gated_delta_rule import chunk_gated_delta_rule as _gdn; FLA=True
except Exception:
    from transformers.models.qwen3_5.modeling_qwen3_5 import torch_chunk_gated_delta_rule as _gdn; FLA=False
def gdn(q,k,v,g,b,state=None): return _gdn(q,k,v,g=g,beta=b,initial_state=state,output_final_state=True,use_qk_l2norm_in_kernel=True)
def gdn_short(q,k,v,g,b,S):
    """questions (B,Q,T,H,d) that all start from the state S (B,H,dk,dv) of their screen; one block of at most 64 tokens, so no scan and no copies of S"""
    q,k,v=(x.permute(0,1,3,2,4).float() for x in (q,k,v)); g,b=(x.permute(0,1,3,2).float() for x in (g,b)); T=q.shape[3]  # B,Q,H,T,d
    q=F.normalize(q,dim=-1,eps=1e-6)*DK**-.5; k=F.normalize(k,dim=-1,eps=1e-6); c=g.cumsum(-1); up=torch.ones(T,T,dtype=torch.bool,device=q.device).triu(1)
    P=(c[...,:,None]-c[...,None,:]).masked_fill(up,-torch.inf).exp(); kb=k*b[...,None]; U=(kb@k.mT)*P; A=(q@k.mT)*P; e=c.exp()[...,None]; S=S.float()[:,None]
    r=v*b[...,None]-(kb*e)@S; w=torch.linalg.solve_triangular(U,r,upper=False,unitriangular=True); return ((q*e)@S+A@w).permute(0,1,3,2,4)
class Attn(nn.Module):
    def __init__(s): super().__init__(); s.q_proj=lin(D,HEADS*HD*2); s.k_proj=lin(D,KV*HD); s.v_proj=lin(D,KV*HD); s.o_proj=lin(HEADS*HD,D); s.q_norm=RMS(HD); s.k_norm=RMS(HD)
    def qkv(s,x,cs):
        *B,_=x.shape; q,g=s.q_proj(x).view(*B,HEADS,2*HD).chunk(2,-1); q=s.q_norm(q).transpose(-2,-3); k=s.k_norm(s.k_proj(x).view(*B,KV,HD)).transpose(-2,-3); v=s.v_proj(x).view(*B,KV,HD).transpose(-2,-3); cos,sin=cs; r=cos.shape[-1]
        q=torch.cat((rot(q[...,:r],cos,sin),q[...,r:]),-1).to(v.dtype); k=torch.cat((rot(k[...,:r],cos,sin),k[...,r:]),-1).to(v.dtype); return q,k,v,g
    def out(s,o,g): o=o.transpose(-2,-3); return s.o_proj((o*g.sigmoid()).flatten(-2))
    def screen(s,x,cs): q,k,v,g=s.qkv(x,cs); R=HEADS//KV; return s.out(F.scaled_dot_product_attention(q,k.repeat_interleave(R,1),v.repeat_interleave(R,1),is_causal=True),g),(k,v)
    def ask(s,x,cs,m,mask):
        """all questions of a screen side by side in one attention call: each sees the screen and its own earlier words"""
        B,Q,T,_=x.shape; q,k,v,g=s.qkv(x,cs); R=HEADS//KV; f=lambda t:t.transpose(1,2).flatten(2,3); k=torch.cat((m[0],f(k)),2).repeat_interleave(R,1); v=torch.cat((m[1],f(v)),2).repeat_interleave(R,1)
        o=F.scaled_dot_product_attention(f(q),k,v,attn_mask=mask); return s.out(o.view(B,HEADS,Q,T,HD).transpose(1,2),g)
class Rec(nn.Module):
    def __init__(s):
        super().__init__(); w=HK*DK; s.in_proj_qkv=lin(D,3*w); s.in_proj_z=lin(D,w); s.in_proj_b=lin(D,HK); s.in_proj_a=lin(D,HK); s.out_proj=lin(w,D); s.conv=nn.Parameter(torch.zeros(3*w,1,4)); s.A_log=nn.Parameter(torch.zeros(HK)); s.dt_bias=nn.Parameter(torch.zeros(HK)); s.norm=nn.Parameter(torch.ones(DK))
    def pre(s,x,tail=None):
        m=s.in_proj_qkv(x); L=m.shape[-2]; p=torch.cat((m.new_zeros(*m.shape[:-2],3,m.shape[-1]) if tail is None else tail.to(m.dtype),m),-2); w=s.conv[:,0].to(m.dtype)
        y=F.silu(p[...,3:,:]*w[:,3]+p[...,2:-1,:]*w[:,2]+p[...,1:-2,:]*w[:,1]+p[...,:-3,:]*w[:,0]); q,k,v=y.view(*y.shape[:-1],3,HK,DK).unbind(-3)
        return q.contiguous(),k.contiguous(),v.contiguous(),-s.A_log.float().exp()*F.softplus(s.in_proj_a(x).float()+s.dt_bias.float()),s.in_proj_b(x).sigmoid(),s.in_proj_z(x),p[...,-3:,:]
    def post(s,o,z): o=F.rms_norm(o.float(),(DK,),s.norm.float(),1e-6)*F.silu(z.view(*z.shape[:-1],HK,DK).float()); return s.out_proj(o.flatten(-2).to(z.dtype))
    def screen(s,x,cs): q,k,v,g,b,z,t=s.pre(x); o,S=gdn(q,k,v,g,b); return s.post(o,z),(S,t)
    def ask(s,x,cs,m,mask): S,t=m; q,k,v,g,b,z,_=s.pre(x,t[:,None].expand(-1,x.shape[1],-1,-1)); return s.post(gdn_short(q,k,v,g,b,S),z)
class MLP(nn.Module):
    def __init__(s,h=3584): super().__init__(); s.gate_proj=lin(D,h); s.up_proj=lin(D,h); s.down_proj=lin(h,D)
    def forward(s,x): return s.down_proj(F.silu(s.gate_proj(x))*s.up_proj(x))
class Layer(nn.Module):
    def __init__(s,i): super().__init__(); s.full=i in FULL; s.mix=Attn() if s.full else Rec(); s.n1=RMS(D); s.n2=RMS(D); s.mlp=MLP()
    def screen(s,x,cx): o,m=s.mix.screen(s.n1(x),cx); x=x+o; return x+s.mlp(s.n2(x)),m
    def ask(s,q,cq,m,mask): q=q+s.mix.ask(s.n1(q),cq,m,mask); return q+s.mlp(s.n2(q))
    def forward(s,x,cx,q,cq,mask): x,m=s.screen(x,cx); return x,s.ask(q,cq,m,mask)
class VBlock(nn.Module):
    def __init__(s): super().__init__(); s.norm1=nn.LayerNorm(VD,eps=1e-6); s.norm2=nn.LayerNorm(VD,eps=1e-6); s.qkv=lin(VD,3*VD,True); s.proj=lin(VD,VD,True); s.fc1=lin(VD,3072,True); s.fc2=lin(3072,VD,True)
    def forward(s,x,cos,sin):
        B,L,_=x.shape; q,k,v=s.qkv(s.norm1(x)).view(B,L,3,VH,64).permute(2,0,3,1,4).unbind(0); q=rot(q.float(),cos,sin).to(v.dtype); k=rot(k.float(),cos,sin).to(v.dtype)
        x=x+s.proj(F.scaled_dot_product_attention(q,k,v).transpose(1,2).reshape(B,L,VD)); return x+s.fc2(F.gelu(s.fc1(s.norm2(x)),approximate="tanh"))
def merge_order(t,h,w): return t.reshape(h//2,2,w//2,2,*t.shape[2:]).transpose(1,2).reshape(h*w,*t.shape[2:])
class Vision(nn.Module):
    def __init__(s): super().__init__(); s.patch=lin(1536,VD,True); s.pos=nn.Parameter(torch.zeros(2304,VD)); s.blocks=nn.ModuleList(VBlock() for _ in range(12)); s.norm=nn.LayerNorm(VD,eps=1e-6); s.m1=lin(3072,3072,True); s.m2=lin(3072,D,True); s.cache={}
    def grid(s,h,w,dev):
        if (h,w) not in s.cache:
            S=48; r=torch.linspace(0,S-1,h); c=torch.linspace(0,S-1,w); r0=r.int(); c0=c.int(); r1=(r0+1).clip(max=S-1); c1=(c0+1).clip(max=S-1); dr=r-r0; dc=c-c0
            ix=torch.stack([(a[:,None]*S+b[None]) for a,b in ((r0,c0),(r0,c1),(r1,c0),(r1,c1))],-1); wt=torch.stack([a[:,None]*b[None] for a,b in ((1-dr,1-dc),(1-dr,dc),(dr,1-dc),(dr,dc))],-1)
            inv=1/(10000**(torch.arange(0,32,2).float()/32)); yy,xx=torch.meshgrid(torch.arange(h),torch.arange(w),indexing="ij"); e=torch.stack((yy,xx),-1)[...,None].float()*inv; e=merge_order(e.reshape(h,w,32),h,w); e=torch.cat((e,e),-1)
            s.cache[h,w]=[t.to(dev) for t in (merge_order(ix,h,w).long(),merge_order(wt,h,w),e.cos(),e.sin())]
        return s.cache[h,w]
    def forward(s,px,ck=False,tiles=None):  # px (B,3,H,W) in -1..1, H and W multiples of 32; tiles (B,k): which 32 px tiles to look at, the others are empty
        B,_,H,W=px.shape; h,w=H//16,W//16; ix,wt,cos,sin=s.grid(h,w,px.device); px=px[:,None].expand(-1,2,-1,-1,-1); dt=s.norm.weight.dtype
        p=px.reshape(B,2,3,h//2,2,16,w//2,2,16).permute(0,3,6,4,7,2,1,5,8).reshape(B,h*w,1536); pos=(s.pos[ix]*wt[...,None].to(dt)).sum(1)
        if tiles is not None: j=(tiles[...,None]*4+torch.arange(4,device=px.device)).flatten(1); p=p.gather(1,j[...,None].expand(-1,-1,1536)); pos=pos[j]; cos=cos[j][:,None]; sin=sin[j][:,None]
        x=s.patch(p.to(dt))+pos
        for b in s.blocks: x=checkpoint(b,x,cos,sin,use_reentrant=False) if ck else b(x,cos,sin)
        x=s.norm(x); return s.m2(F.gelu(s.m1(x.view(B,-1,3072)))),x
class Heads(nn.Module):
    """a key for every 16 px cell from what the layers made of it and from the picture tower itself; a query per question; score = how alike they are"""
    def __init__(s):
        super().__init__(); s.key=lin(D,4*KD,True); s.fine=lin(VD,KD); s.query=nn.Sequential(lin(D,D,True),nn.GELU(),lin(D,KD,True)); s.null=nn.Sequential(lin(D,KD,True),nn.GELU(),lin(KD,1,True)); s.box=nn.Sequential(lin(KD,KD,True),nn.GELU(),lin(KD,4,True)); s.bq=lin(D,KD,True); s.bk=lin(KD,KD,True); s.scale=nn.Parameter(torch.tensor(2.7))
        nn.init.zeros_(s.box[2].weight); nn.init.zeros_(s.null[2].weight)
        with torch.no_grad(): s.box[2].bias.copy_(torch.tensor([0.,0.,3.,1.8]))
    def forward(s,x,f,q,h,w,tiles=None):
        """x (B,k,D) one row per tile, f (B,4k,VD) -> K (B,4k,KD), one key per 16 px cell, c: the middles of the cells in px"""
        B=len(x); K=s.key(F.layer_norm(x.float(),(D,))).view(B,-1,KD)+s.fine(F.layer_norm(f.float(),(VD,))); t=torch.arange(h*w,device=x.device)[None] if tiles is None else tiles; e=torch.arange(4,device=x.device); c=torch.stack(((t%w)[...,None]*2+e%2,(t//w)[...,None]*2+e//2),-1).flatten(1,2)*16.+8; q=F.layer_norm(q.float(),(D,)); t=s.scale.clamp(max=4.6).exp()
        return dict(K=K,c=c,heat=F.normalize(s.query(q),dim=-1)@F.normalize(K,dim=-1).mT*t,null=s.null(q)[...,0]*4,bq=s.bq(q))
    def boxes(s,K,bq): return s.box(torch.tanh(s.bk(K))*torch.tanh(bq))  # middle (in cells, from the middle of this cell), log2 of width and height / 4 px
class Finder(nn.Module):
    def __init__(s,vocab=248320,layers=24): super().__init__(); s.embed=nn.Embedding(vocab,D); s.vision=Vision(); s.layers=nn.ModuleList(Layer(i) for i in range(layers)); s.norm=RMS(D); s.heads=Heads(); s.digits=nn.Parameter(torch.zeros(11,D)); s.register_buffer("inv",1/(1e7**(torch.arange(0,64,2).float()/64)),persistent=False)
    def rotary(s,pos):  # pos (3,...)
        f=pos.float()[...,None]*s.inv.float(); o=f[0].clone()
        for r,(a,n) in enumerate(((1,11),(2,10)),1): o[...,a:n*3:3]=f[r][...,a:n*3:3]
        e=torch.cat((o,o),-1); return e.cos(),e.sin()
    def start(s,px,pre,ck=False,tiles=None):
        """words before the picture + the picture, and their places"""
        dev=px.device; B,_,H,W=px.shape; h,w=H//32,W//32; dt=s.norm.weight.dtype; P=len(pre)  # in training the running sum stays in 32 bits
        v,fine=s.vision(px,ck,tiles); x=torch.cat((s.embed(pre).to(dt)[None].expand(B,-1,-1),v.to(dt)),1); yy,xx=torch.meshgrid(torch.arange(h,device=dev),torch.arange(w,device=dev),indexing="ij"); t=torch.arange(P,device=dev)
        if tiles is None: return x,s.rotary(torch.stack((torch.cat((t,torch.full((h*w,),P,device=dev))),torch.cat((t,P+yy.flatten())),torch.cat((t,P+xx.flatten()))))),fine,P+max(h,w),P+h*w
        t=t[None].expand(B,-1); cos,sin=s.rotary(torch.stack((torch.cat((t,torch.full_like(tiles,P)),1),torch.cat((t,P+tiles//w),1),torch.cat((t,P+tiles%w),1)))); return x,(cos[:,None],sin[:,None]),fine,P+max(h,w),P+tiles.shape[1]
    def words(s,ids,at,seen):
        """(B,Q,T) questions, padded on the right; at: their first place; seen: how many screen words there are to look at"""
        dev=ids.device; Q,T=ids.shape[1:]; own=torch.block_diag(*[torch.ones(T,T,dtype=torch.bool,device=dev).tril()]*Q); return s.embed(ids).to(s.norm.weight.dtype),s.rotary((at+torch.arange(T,device=dev))[None].expand(3,-1)),torch.cat((torch.ones(Q*T,seen,dtype=torch.bool,device=dev),own),1)
    def forward(s,px,pre,ids,ck=0,tiles=None):
        """-> screen states, tower states, question states (all normalised). ck: the first ck layers keep nothing for the way back; call back() after backward() and they are computed again"""
        with torch.autocast("cuda",torch.bfloat16):
            x,cx,fine,at,seen=s.start(px,pre,ck>0 and s.vision.m1.weight.requires_grad,tiles); q,cq,mask=s.words(ids,at,seen); s.tape=None
            if ck:
                st=[]
                with torch.no_grad():
                    for l in s.layers[:ck]: st.append((x,q)); x,q=l(x,cx,q,cq,mask)
                x=x.detach().requires_grad_(); q=q.detach().requires_grad_(); s.tape=(st,x,q,cx,cq,mask)
            for l in s.layers[ck:]: x,q=l(x,cx,q,cq,mask)
        with torch.autocast("cuda",enabled=False): return s.norm(x[:,len(pre):].float()),fine,s.norm(q.float())
    def back(s):
        if s.tape is None: return
        st,x,q,cx,cq,mask=s.tape; s.tape=None; gx,gq=x.grad,q.grad
        for i in reversed(range(len(st))):
            l=s.layers[i]
            if not l.n1.weight.requires_grad: return
            a,b=(t.detach().requires_grad_() for t in st[i])
            with torch.autocast("cuda",torch.bfloat16): o=l(a,cx,b,cq,mask)
            torch.autograd.backward(o,(gx,gq)); gx,gq=a.grad,b.grad
        if st[0][0].requires_grad: st[0][0].backward(gx)
    def compile(s):
        """the plain arithmetic between the special kernels, fused: about a quarter less time and memory"""
        import torch._inductor.config as ic; ic.comprehensive_padding=False; torch._dynamo.config.recompile_limit=64; torch._dynamo.config.accumulated_recompile_limit=4096; getattr(torch._C._dynamo.eval_frame,"_set_lru_cache",lambda x:None)(False); C=lambda f:torch.compile(f,dynamic=True)  # padding, and swapping graphs between forward and recompute, clash with checkpointing
        for b in s.vision.blocks: b.forward=C(b.forward)
        for l in s.layers:
            l.mlp.forward=C(l.mlp.forward)
            if not l.full: l.mix.pre=C(l.mix.pre); l.mix.post=C(l.mix.post)
    def point(s,x,fine,q,last,h,w,tiles=None):
        with torch.autocast("cuda",enabled=False): return s.heads(x,fine,q.gather(2,last[...,None,None].expand(-1,-1,1,D))[:,:,0],h,w,tiles)
    @torch.no_grad()
    def read(s,px,pre,tiles=None):
        with torch.autocast("cuda",torch.bfloat16):
            x,cx,fine,at,seen=s.start(px,pre,False,tiles); M=[]
            for l in s.layers: x,m=l.screen(x,cx); M.append(m)
        return dict(M=M,at=at,seen=seen,x=s.norm(x[:,len(pre):].float()),fine=fine,tiles=tiles)
    @torch.no_grad()
    def ask(s,R,ids):
        with torch.autocast("cuda",torch.bfloat16):
            q,cq,mask=s.words(ids,R["at"],R["seen"])
            for l,m in zip(s.layers,R["M"]): q=l.ask(q,cq,m,mask)
        return s.norm(q.float())
def load_open(path,dt=torch.bfloat16):
    """the open starting weights (Hugging Face layout) -> this network; heads start fresh"""
    import glob; from safetensors import safe_open; sd={}
    for f in glob.glob(path+"/*.safetensors"):
        with safe_open(f,"pt") as z:
            for k in z.keys(): sd[k]=z.get_tensor(k)
    P=next(k for k in sd if k.endswith("embed_tokens.weight"))[:-len("language_model.embed_tokens.weight")]; o={}
    for k,v in sd.items():
        if k.startswith(P+"language_model."):
            n=k[len(P+"language_model."):].replace("embed_tokens.","embed.").replace("self_attn.","mix.").replace("linear_attn.","mix.").replace("conv1d.weight","conv").replace("post_attention_layernorm","n2").replace("input_layernorm","n1").replace("mix.norm.weight","mix.norm")
        elif k.startswith(P+"visual."):
            n="vision."+k[len(P+"visual."):].replace("patch_embed.proj","patch").replace("pos_embed.weight","pos").replace("attn.","").replace("mlp.linear_","").replace("merger.linear_fc1","m1").replace("merger.linear_fc2","m2").replace("merger.norm","norm")
            if n=="vision.patch.weight": v=v.reshape(VD,-1)
        else: continue
        o[n]=v
    o["digits"]=o["embed.weight"][[*range(15,25),6487]]  # what the model uses to write 0-9, and the word "none"
    m=Finder(); mis,un=m.load_state_dict(o,strict=False); assert not un and all(k.startswith("heads.") for k in mis),(mis,un)
    for n,p in m.named_parameters(): p.data=p.data.to(torch.float32 if n.startswith("heads.") or n=="digits" else dt)
    return m
