# how exactly `drag ... to_percent` lands, without a planner: the page itself says where the slider is.  sliders.py out.json
import socket,json,time,sys,yaml,glob,re
A=[t["id"] for v in("v1","v2") for f in glob.glob(f"repo/data/tasks_{v}/*.yaml") for t in yaml.safe_load(open(f,encoding="utf8")) if v=="v1" and t["canonical_type"] ==(sys.argv[3] if len(sys.argv)>3 else "slider_single")]
A=sorted(A)[::2][:int(sys.argv[2]) if len(sys.argv)>2 else 99]
JS="[...document.querySelectorAll('[role=slider],input[type=range]')].filter(e=>{const r=(e.closest('.MuiSlider-thumb')||e).getBoundingClientRect();return r.top<720&&r.bottom>0&&getComputedStyle(e).visibility!='hidden'}).map(e=>[+(e.getAttribute('aria-valuemin')??e.min??0),+(e.getAttribute('aria-valuemax')??e.max??100),+(e.getAttribute('aria-valuenow')??e.value),e.getAttribute('aria-orientation')])"
c=socket.create_connection(("127.0.0.1",9200),10); c.settimeout(60); f=c.makefile("r"); ask=lambda q:(c.sendall(json.dumps(q).encode()+b"\n"),json.loads(f.readline()))[1]
out=[]
def do(S): m.sendall(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"do","arguments":{"steps":S,"picture":False}}}).encode()+b"\n"); return json.loads(g.readline())["result"]["content"][0]["text"]
for k,i in enumerate(A):
    ask({"open":f"http://localhost:3002/task/{i}?mode=benchmark"}); s=ask({"eval":JS})["is"]
    if len(s)!=1: continue
    m=socket.create_connection(("127.0.0.1",9100),10); m.settimeout(30); g=m.makefile("r")
    for p in (70,20):
        t=do([{"drag":"the slider handle","to_percent":p}]); time.sleep(.2); v=ask({"eval":JS})["is"]
        if len(v)!=1: break
        a,b,x,o=v[0]; got=100*(x-a)/((b-a) or 1); out.append([i,p,round(got,1),t]); print(i,p,"->",round(got,1),"|",t[:110],flush=True)
    g.close(); m.close()
d=sorted(abs(x[1]-x[2]) for x in out); print("n",len(d),"| within 1%:",sum(x<=1 for x in d),"within 3%:",sum(x<=3 for x in d),"| median off",d[len(d)//2] if d else None)
