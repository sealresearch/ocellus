"""the MCP server as an agent sees it, on this computer, touching nothing (--dry).  mcp.py ocellus model.bin [picture.jpg]"""
import sys,json,subprocess,base64,time,os
exe,model=sys.argv[1:3]
P=subprocess.Popen([exe,"mcp","--model",model,"--dry"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf8",env={**os.environ,"OCELLUS_REST":"4"}); n=0
def send(m,p=None,id=None): P.stdin.write(json.dumps({"jsonrpc":"2.0","method":m,**({"params":p} if p is not None else {}),**({"id":id} if id is not None else {})})+"\n"); P.stdin.flush()
def ask(m,p=None):
    global n; n+=1; t=time.time(); send(m,p,n); r=json.loads(P.stdout.readline()); assert r["id"]==n and r["jsonrpc"]=="2.0",r; r["s"]=time.time()-t; return r
def tool(name,**a): r=ask("tools/call",{"name":name,"arguments":a}); c=r["result"]["content"]; return " / ".join(x["text"] for x in c if x["type"]=="text"),[x for x in c if x["type"]=="image"],r["result"].get("isError",False),r["s"]
def running(): return subprocess.run(["tasklist"] if os.name=="nt" else ["ps","-A"],capture_output=True,text=True).stdout.count("ocellus")
base=running()
for v,w in (("2025-06-18","2025-06-18"),("1999-01-01","2025-11-25")): r=ask("initialize",{"protocolVersion":v,"capabilities":{},"clientInfo":{"name":"test","version":"1"}})["result"]; assert r["protocolVersion"]==w and r["serverInfo"]["name"]=="ocellus" and len(r["instructions"])>500
send("notifications/initialized"); assert ask("ping")["result"]=={}
T=ask("tools/list")["result"]["tools"]; assert [t["name"] for t in T]==["look","find","do"]; print("tools take",len(json.dumps(T))//4,"tokens, the guide",len(r["instructions"])//4)
assert ask("resources/list")["error"]["code"]==-32601 and ask("tools/call",{"name":"fly"})["error"]["code"]==-32602
for bad in ([],[{"click":"a","type":"b"}],[{"click":"a"},{"press":"x"}],[{"open_site":"file:///c:/x.exe"}]): t,i,e,_=tool("do",steps=bad); assert e and not i; print("  refused:",t[:150])
P.stdin.write("nonsense\n"); P.stdin.flush(); assert json.loads(P.stdout.readline())["error"]["code"]==-32700
assert running()==base,"the model must not start before it is needed"
t,i,e,s=tool("look"); assert not e and len(i)==1 and i[0]["mimeType"]=="image/jpeg"; b=base64.b64decode(i[0]["data"]); print(f"first look, model started: {s:.2f} s, {len(b)//1024} KB, {t}"); assert running()==base+1
if len(sys.argv)>3: open(sys.argv[3],"wb").write(b)
time.sleep(1)
t,i,e,s=tool("find",things=["the start button","the clock","the purple elephant button"]); print(f"find three: {s*1e3:.0f} ms | {t}"); assert not e and not i and "elephant button: not on the screen" in t
t,i,e,s=tool("look",near="the start button"); print(f"look near: {s*1e3:.0f} ms | {t}"); assert len(i)==1
t,i,e,s=tool("do",steps=[{"hover":"the start button"},{"click":"the purple elephant button"},{"keys":"enter"}]); print(f"do: {s:.2f} s | {t}"); assert "1. hover" in t and "NOT DONE" in t and "Step 3 was not tried" in t and len(i)==1
t,i,e,s=tool("do",steps=[{"keys":"ctrl+l"}],picture=False); assert not i and "done" in t
# stopping a call: no answer for it, and the next call works
n+=1; send("tools/call",{"name":"do","arguments":{"steps":[{"click":"the purple elephant button"}]*3}},n); time.sleep(.3); send("notifications/cancelled",{"requestId":n}); t0=time.time(); t,_,e,_=tool("find",things=["the start button"]); print(f"after a cancelled call the next answer came in {time.time()-t0:.2f} s"); assert not e
time.sleep(7); assert running()==base,"the model must leave after a while"; t,_,e,s=tool("find",things=["the start button"]); print(f"started again: {s:.2f} s"); assert not e
P.stdin.close(); P.wait(5); time.sleep(.5); assert running()==base-1,(running(),base); print("all good")
