"""open data -> name.bin (JPEGs) + name.json, in shards so training can start on the first ones.
fetch.py aria|gcua|windows|linux|macos|ariadesk  out  n  shard_size [seed]      Downloads are only read as data, never run."""
import json,sys,os,io,re,struct,zlib,random,time,threading,subprocess,collections; from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor; import requests; from PIL import Image
Image.MAX_IMAGE_PIXELS=60_000_000; HF="https://huggingface.co/datasets/"; L=threading.local(); LOCK=threading.Lock(); URL={}
def ses():
    if not hasattr(L,"s"): L.s=requests.Session()
    return L.s
def link(u,new=False):
    """the signed address behind a file, looked up once and shared (lookups are limited to 3000 per 5 minutes)"""
    with LOCK:
        t=URL.get(u)
        if t and time.time()-t[0]<2400 and not new: return t[1]
        for k in range(30):
            r=ses().head(u,allow_redirects=False,timeout=30)
            if r.status_code in(301,302,307): URL[u]=(time.time(),r.headers["Location"] if r.headers["Location"].startswith("http") else "https://huggingface.co"+r.headers["Location"]); return URL[u][1]
            if r.status_code==200: URL[u]=(time.time(),u); return u
            time.sleep(10)
        raise IOError(f"{u} {r.status_code}")
def rng(u,a,n):
    for k in range(8):
        try:
            r=ses().get(link(u,k>2),headers={"Range":f"bytes={a}-{a+n-1}"},timeout=60)
            if r.status_code in(200,206): return r.content
        except requests.RequestException: pass
        time.sleep(1+k*2)
    raise IOError(u)
def length(u):
    for k in range(60):
        n=ses().head(u,allow_redirects=False,timeout=60).headers.get("X-Linked-Size")
        if n: return int(n)
        time.sleep(10)
    raise IOError(u)
class Zip:
    """a zip over HTTP, also when cut in parts (split zip: offsets per part; plain cut: offsets over the whole)"""
    def __init__(s,urls,split=False):
        s.u=urls; s.n=[length(u) for u in urls]; s.at=[sum(s.n[:i]) for i in range(len(urls)+1)]; s.split=split; N=s.at[-1]; t=s.read(N-70000,70000); e=t.rfind(b"PK\x05\x06"); _,cd,_,ns,cs,co=struct.unpack("<4H2I",t[e+4:e+20]); r=t.rfind(b"PK\x06\x06")
        if r>=0 and (co==0xffffffff or ns==0xffff): v=struct.unpack("<QHHIIQQQQ",t[r+4:r+56]); cd,ns,cs,co=v[4],v[6],v[7],v[8]
        c=s.read((s.at[cd] if split else 0)+co,cs); p=0; s.ix={}
        while p<len(c) and c[p:p+4]==b"PK\x01\x02":
            (_,_,_,m,_,_,_,z,u,nl,xl,kl,dk,_,_,off)=struct.unpack("<6H3I5H2I",c[p+4:p+46]); nm=c[p+46:p+46+nl].decode("utf8","replace"); x=c[p+46+nl:p+46+nl+xl]; q=0
            while q+4<=len(x):
                i,k=struct.unpack("<HH",x[q:q+4]); b=x[q+4:q+4+k]; q+=4+k
                if i==1:
                    j=0
                    if u==0xffffffff: u=struct.unpack("<Q",b[j:j+8])[0]; j+=8
                    if z==0xffffffff: z=struct.unpack("<Q",b[j:j+8])[0]; j+=8
                    if off==0xffffffff: off=struct.unpack("<Q",b[j:j+8])[0]; j+=8
            if not nm.endswith("/"): s.ix[nm.rsplit("/",1)[-1]]=((s.at[dk] if split else 0)+off,z,m,nl)
            p+=46+nl+xl+kl
    def read(s,a,n):
        o=b""
        for i,u in enumerate(s.u):
            lo=max(a,s.at[i]); hi=min(a+n,s.at[i+1])
            if lo<hi: o+=rng(u,lo-s.at[i],hi-lo)
        return o
    def get(s,nm):
        off,z,m,nl=s.ix[nm]; b=s.read(off,30+nl+200+z); assert b[:4]==b"PK\x03\x04"; a,x=struct.unpack("<HH",b[26:30]); d=b[30+a+x:30+a+x+z]; return zlib.decompress(d,-15) if m==8 else d
def big(url,path):
    if not os.path.exists(path): subprocess.run(["curl","-s","-L","--retry","9","-o",path,url],check=True)
    return path
def clean(b,W,H): return [round(min(max(b[0]/W,0),1),5),round(min(max(b[1]/H,0),1),5),round(min(max(b[2]/W,0),1),5),round(min(max(b[3]/H,0),1),5)]
def okbox(b,W,H): w,h=(b[2]-b[0])*W,(b[3]-b[1])*H; return w>=5 and h>=5 and w*h<.45*W*H
def pack(a):
    raw,E,src,nm,norm=a
    try:
        im=Image.open(io.BytesIO(raw)); im=im.convert("RGB"); W,H=im.size
        if W<900 or H<500 or W<H*.9 or W>4200: return None
        o=[]
        for e in E:
            b=clean(e["b"],1 if norm else W,1 if norm else H)
            if okbox(b,W,H): o.append(dict(e,b=b))
        if not o: return None
        if W>2240: im=im.resize((2240,round(H*2240/W)),Image.LANCZOS); W,H=im.size
        sm=im.convert("L"); ex=sm.resize((64,36),Image.BILINEAR).tobytes()  # small copy, to look for test pictures later
        f=io.BytesIO(); im.save(f,"JPEG",quality=88,subsampling=0); return f.getvalue(),dict(W=W,H=H,E=o,src=src,id=nm),ex
    except Exception: return None
def strip(t): t=re.sub(r"<[^>]+>"," ",t); t=" ".join(t.split()); return t if len(t)<=60 and not re.search(r"[{};]|https?:",t) else ""
def aria(n,r):
    s=open(big(HF+"Aria-UI/Aria-UI_Data/resolve/main/web/aria_ui_web_2889k.json","aria.json"),encoding="utf8").read(); d=json.JSONDecoder(); p=s.index("[")+1; O=[]
    while True:
        while p<len(s) and s[p] in " \r\n\t,": p+=1
        if p>=len(s) or s[p]=="]": break
        o,p=d.raw_decode(s,p); E=[]
        for e in o["elements"]:
            if e["bbox"][2]>e["bbox"][0] and e["bbox"][3]>e["bbox"][1]: E.append(dict(b=e["bbox"],t=strip(e["html_tag"]),c=e["element caption"][:260],q=[x[:140] for x in e["instructions"]][:4]))
        if E: O.append((o["image_path"],E))
    del s; z=Zip([HF+f"Aria-UI/Aria-UI_Data/resolve/main/web/images.{x}" for x in [f"z{i:02d}" for i in range(1,16)]+["zip"]],True); O=[x for x in O if x[0] in z.ix]; print("screens",len(O),flush=True); r.shuffle(O); O.sort(key=lambda x:-min(len(x[1]),3)); O=O[:n]; r.shuffle(O); return O,z.get,False
def ariadesk(n,r):
    d=json.load(open(big(HF+"Aria-UI/Aria-UI_Data/resolve/main/desktop/aria_ui_desktop_fix_batch_2_with_instructions.json","ad.json"),encoding="utf8")); z=Zip([HF+"Aria-UI/Aria-UI_Data/resolve/main/desktop/screenshots_fix_batch2.zip"]); O=[]
    for o in d:
        E=[]
        for e in o["elements"]:
            if not e.get("position (top-left x&y)") or not e.get("size (w&h)"): continue
            x,y=e["position (top-left x&y)"]; w,h=e["size (w&h)"]; t=e.get("name") or ""; E.append(dict(b=[x,y,x+w,y+h],t=t if 0<len(t)<60 else "",c=(e.get("element_caption") or "")[:260],q=[x[:140] for x in (e.get("instructions") or [])][:4]))
        E=[e for e in E if e["b"][2]>e["b"][0] and (e["t"] or e["c"] or e["q"])]
        if E and o["img_file"] in z.ix: O.append((o["img_file"],E))
    r.shuffle(O); return O[:n],z.get,False
BAD=re.compile(r"^(class|id)[: ]|_|^[\W\d]+$|^.$|pane$|scroll bar|, group$|^cc-|^(text|group|image|window|custom|button|link|document|unknown)$",re.I)
TY={"push-button":"button","link":"link","menu":"menu","menu-item":"menu item","page-tab":"tab","check-box":"checkbox","radio-button":"radio button","toggle-button":"button","AXButton":"button","AXMenuItem":"menu item","AXCheckBox":"checkbox","AXTextField":"field","AXRadioButton":"button","AXPopUpButton":"dropdown","entry":"field"}
def osatlas(k):
    def f(n,r):
        B=HF+"OS-Copilot/OS-Atlas-data/resolve/main/desktop_domain/"; d=json.load(open(big(B+k+"_splited.json",k+".json"),encoding="utf8")); z=Zip([B+"windows_image_a"+c for c in "abcd"] if k=="windows" else [B+k+"_images.zip"]); O=[]
        for o in d:
            E=[]; c=collections.Counter(e["instruction"] for e in o["elements"])
            for e in o["elements"]:
                t=" ".join(e["instruction"].split()); b=e["bbox"]
                if 1<len(t)<=60 and not BAD.search(t) and c[e["instruction"]]==1 and b[2]>b[0] and b[3]>b[1]: E.append(dict(b=b,t=t,k=TY.get(e.get("data_type"),"")))
            if len(E)>=3 and o["img_filename"] in z.ix: O.append((o["img_filename"],E))
        r.shuffle(O); O.sort(key=lambda x:"_sub" in x[0]); print(k,"usable",len(O),"whole screens",sum("_sub" not in x[0] for x in O),flush=True); O=O[:n]; r.shuffle(O); return O,z.get,True
    return f
GK={"Button":"button","Menu":"menu","Input Elements":"field","Navigation":"","Visual Elements":"icon","Sidebar":""}
def gcua(n,r):
    os.path.exists("groundcua_data") or subprocess.run(["tar","xzf",big(HF+"ServiceNow/GroundCUA/resolve/main/instruction_tuning.tar.gz","it.tar.gz"),"--no-same-owner"],check=True); S={}
    import glob
    for p in sorted(glob.glob("groundcua_data/*.json")):
        for x in json.load(open(p,encoding="utf8")):
            b=x.get("bbox"); a=x.get("all_instructions") or {}
            if not b: continue
            t=" ".join((x.get("text") or "").split()); q=[a[k][:160] for k in("functional_instruction","general_instruction","logo_and_icon_instruction") if a.get(k)]; S.setdefault((x["platform"],x["id"]),{})[tuple(round(v) for v in b)]=dict(b=b,t=t if 1<len(t)<=60 else "",k=GK.get(x.get("category"),""),c=(a.get("description") or "")[:300],q=q)
    O=[(k,list(v.values())) for k,v in S.items()]; r.shuffle(O); print("gcua screens",len(O),"elements",sum(len(v) for _,v in O),flush=True)
    def get(k):
        u=HF+"ServiceNow/GroundCUA/resolve/main/images/"+requests.utils.quote(f"{k[0]}/{k[1]}.png")
        for i in range(40):
            try:
                q=ses().get(u,timeout=60)
                if q.status_code==200: return q.content
                if q.status_code==404: return b""
            except requests.RequestException: pass
            time.sleep(15)
        return b""
    return O[:n],get,False
if __name__=="__main__":
    src,out,n,sh=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]); r=random.Random(int(sys.argv[5]) if len(sys.argv)>5 else 0); O,get,norm=dict(aria=aria,ariadesk=ariadesk,gcua=gcua,windows=osatlas("windows"),linux=osatlas("linux"),macos=osatlas("macos"))[src](n,r); t0=time.time(); w=int(os.environ.get("THREADS","48"))
    def dl(x):
        try: return get(x[0]),x[1],src,str(x[0]),norm
        except Exception as e: return b"",[],src,repr(e),norm
    with ThreadPoolExecutor(w) as T,ProcessPoolExecutor(int(os.environ.get("PROCS","6"))) as P:
        for s in range(0,len(O),sh):
            M=[]; p=0; nm=f"{out}{s//sh:03d}"; X=[]
            with open(nm+".bin","wb") as f:
                for a in range(s,min(s+sh,len(O)),400):
                    for z in P.map(pack,list(T.map(dl,O[a:min(a+400,s+sh)])),chunksize=8):
                        if z is None: continue
                        f.write(z[0]); z[1].update(o=p,n=len(z[0])); p+=len(z[0]); M.append(z[1]); X.append(z[2])
            open(nm+".sm","wb").write(b"".join(X)); json.dump(M,open(nm+".tmp","w")); os.rename(nm+".tmp",nm+".json"); print(nm,len(M),"of",min(sh,len(O)-s),"elements",sum(len(m["E"]) for m in M),f"{p/1e9:.2f} GB {time.time()-t0:.0f} s",flush=True)
    print("done",src,flush=True)
