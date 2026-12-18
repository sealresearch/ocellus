"""training screens that look like a test picture are dropped. dupes.py shard.. """
import sys,json,numpy as np,torch
T=torch.from_numpy(np.load("testsm.npy")).float().flatten(1); T=T.cuda() if torch.cuda.is_available() else T; T=T-T.mean(1,keepdim=True); T/=T.norm(dim=1,keepdim=True)+1e-3
for s in sys.argv[1:]:
    s=s.removesuffix(".json"); M=json.load(open(s+".json")); X=torch.from_numpy(np.fromfile(s+".sm",np.uint8).reshape(len(M),-1)).float().to(T.device); X=X-X.mean(1,keepdim=True); sd=X.norm(dim=1); X/=X.norm(dim=1,keepdim=True)+1e-3; c=(X@T.T).max(1).values.cpu().numpy(); bad=c>.93
    if bad.any(): M2=[m for m,b in zip(M,bad) if not b]; json.dump(M2,open(s+".json","w")); X=np.fromfile(s+".sm",np.uint8).reshape(len(M),-1)[~bad]; X.tofile(s+".sm")
    print(s,len(M),"dropped",int(bad.sum()),"max likeness",np.sort(c)[-5:].round(3),flush=True)
