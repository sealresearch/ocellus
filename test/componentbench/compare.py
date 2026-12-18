# cmp.py name=file[,file] ...   side by side, and on the tasks that all of them have
import sys,json,numpy as np
def rounds(r):
    n=0; was=False
    for x in r.get("log") or []:
        c=x[1] in("look","find","do"); n+=c and not was; was=c
    return n
F={a.split("=")[0]:{(r:=json.loads(l))["id"]:r for f in a.split("=")[1].split(",") for l in open(f,encoding="utf8")} for a in sys.argv[1:] if "=" in a}
both=set.intersection(*[set(v) for v in F.values()])
for n,R in F.items():
    for lab,X in(("all",list(R.values())),)+((("shared",[R[i] for i in both]),) if len(F)>1 and len(both)<len(R) else ()):
        ok=[r for r in X if r["ok"]]; a=np.array([r["s_all"] for r in ok]); s=np.array([r["s"] for r in ok]); q=np.array([rounds(r) for r in X])
        print(f"{n:14}{lab:7}{len(ok)} of {len(X)} = {100*len(ok)/len(X):.1f}% | s from page open: mean {a.mean():.2f} median {np.median(a):.1f} p90 {np.percentile(a,90):.1f} max {a.max():.0f} | from planner start {s.mean():.2f} | rounds {q.mean():.2f}, one round {100*(q<=1).mean():.0f}%")
for n,R in F.items():
    for r in R.values():
        if not r["ok"]: print("FAIL",n,r["id"],[ (o,F[o].get(r["id"],{}).get("ok")) for o in F if o!=n],json.dumps(r["log"][-3:],ensure_ascii=False)[:420])
