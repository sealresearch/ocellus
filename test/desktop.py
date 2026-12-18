# the real desktop, only looking: how many named controls are found. Prints counts, deletes what it read
import json,subprocess,sys,os,collections,re
f=os.path.abspath("desktop.json"); print(subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File","desktop.ps1",f],capture_output=True,text=True).stdout.strip())
L=json.load(open(f,encoding="utf8")); os.remove(f); n=collections.Counter(x["n"].lower() for x in L); L=[x for x in L if n[x["n"].lower()]==1]
K={"Button":"button","Edit":"field","TabItem":"tab","Hyperlink":"link","ListItem":"item","CheckBox":"checkbox","MenuItem":"menu item","ComboBox":"dropdown","RadioButton":"option","TreeItem":"item"}
P=subprocess.Popen([os.environ.get("EXE") or os.path.abspath("../engine/target/release/ocellus.exe"),"--model",sys.argv[1],"--dry"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf8"); r=json.loads(P.stdout.readline()); print(r); sc=[int(v) for v in r["screen"].split()[0].split("x")]
R=collections.defaultdict(list); D=[]
for x in L:
    t=re.sub(r"( - \d+ running windows?)?( pinned)?$","",x["n"]).strip(); t=t.split("\n")[0]; q=f'the "{t}" {K.get(x["k"],"button")}'
    P.stdin.write(json.dumps({"find":q})+"\n"); P.stdin.flush(); a=json.loads(P.stdout.readline())
    if "place" not in a: continue
    u,v=a["place"][0]*sc[0],a["place"][1]*sc[1]; b=x["b"]; ok=b[0]<=u<=b[2] and b[1]<=v<=b[3]; D.append((x["w"],x["k"],x["n"],b,[round(u),round(v)],round(a["sure"],2),ok)); R[("task bar","front window")[x["w"]]+" "+K.get(x["k"],"?")].append((ok,a["sure"],a["there"]))
P.stdin.close(); A=sum(R.values(),[])
for k,v in R.items(): print(f"{k:28s} {sum(o for o,*_ in v)} of {len(v)} right")
print("all",sum(o for o,*_ in A),"of",len(A),"| would click",sum(t for *_,t in A),"of which right",sum(o and t for o,_,t in A))

if len(sys.argv)>2:
    for w,k,n,b,p,s,ok in D:
        if (w==0 or (w==1 and b[3]<110 and k=="Button")) and not re.search(r"profile|@|account|you|network",n,re.I): print("  ",ok,k,"|",n[:40].encode("ascii","replace").decode().split(chr(10))[0],"|",[round(v) for v in b],"->",p,s)
