"""the planner of the finished program on hand-written requests: check.py ocellus.exe model.bin dev.txt test.txt ..."""
import sys,json,subprocess,tempfile,os,time
def load(p): return [(l.split("=>")[0].strip(),[x.strip().split("|") for x in l.split("=>")[1].split(";") if x.strip()]) for l in open(p,encoding="utf8") if l.strip()]
STOP={"the","a","that","my","button","on","it"}
def flat(S):
    o=[]
    for a,T,U,X in S: a="click" if a=="do" else a; o.append((a,T or U or X) if a in("down","up") else (a,X,U) if a=="type" else (a,X) if a in("key","wait","search") else (a,T,U) if a=="drag" else (a,T))
    return o
def same(p,g):
    if p[0]!=g[0]: return False
    n=lambda t:" ".join(w for w in t.split() if w not in STOP)
    return all(any(n(a)==n(c) for c in b.split("/")) for a,b in zip(list(p[1:])+["",""],g[1:]+["",""]))
exe,model,*F=sys.argv[1:]; show="-v" in F; F=[f for f in F if f!="-v"]; t=n=0
for f in F:
    D=load(f); q=tempfile.mktemp(); open(q,"w",encoding="utf8",newline="\n").write("\n".join(x for x,_ in D)); R=[json.loads(l) for l in subprocess.run([exe,"--model",model,"plans",q],capture_output=True,text=True,encoding="utf8",check=True).stdout.splitlines()]; os.remove(q); ok=0
    for (x,g),r in zip(D,R):
        p=flat(r["heard"]); k=len(p)==len(g) and all(same(a,b) for a,b in zip(p,g)); ok+=k
        if not k: print("  MISS",x,"->",p)
        if show: print("   ",x,"=>",*map(json.dumps,r["plan"]),sep="\n        ")
    print(os.path.basename(f),"fully right",ok,"of",len(D)); t+=ok; n+=len(D)
print("all",t,"of",n)
