"""Claude or GPT plans, Ocellus works the browser.  trial.py out.jsonl model effort lanes task-id...   Scored by the page itself (#cb-success-banner)
a model named gpt-... runs through Codex with the login of this machine; CODE=1 leaves Codex its own way of calling tools, from small programs"""
import sys,os,json,time,socket,subprocess,threading,queue,glob,yaml,tempfile,base64
out,model,effort,lanes,ids=sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]),sys.argv[5:]; H=os.path.dirname(os.path.abspath(__file__)); V="v2" if os.environ.get("CORE") else "v1"
A={t["id"]:t for f in glob.glob(f"{H}/repo/data/tasks_{V}/*.yaml") for t in yaml.safe_load(open(f,encoding="utf8"))}; assert all(i in A for i in ids),[i for i in ids if i not in A]
RULE="You operate a web page that is already open and fills the screen. Use only the ocellus tools. Do the task, then stop. The task is checked automatically: a green bar 'Task completed' at the top means that you are done. Be quick: do not look first when the task already names what to click, and put all steps you can foresee into one call."+os.environ.get("MORE_RULE","")
Q=queue.Queue(); [Q.put(i) for i in ids]; lock=threading.Lock()
PIC=bool(os.environ.get("PIC"))  # the screen comes with the task, so that nobody has to look first
if PIC: RULE="You operate a web page that is already open and fills the screen. The picture shows it as it is now. Use only the ocellus tools. Do the task, then stop. The task is checked automatically: a green bar 'Task completed' at the top means that you are done; as long as it is not there, something is still missing. Be quick: put all steps you can foresee into one call, also those for what only appears after a step."+os.environ.get("MORE_RULE","")
GPT=model.startswith("gpt"); CODE=bool(os.environ.get("CODE")); HOME=os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"); over=threading.Event()
if GPT:
    # the same short rule as Claude gets in place of Codex' own long one, and no other tools than those of Ocellus
    m=next(dict(m) for m in json.load(open(os.environ.get("MODELS") or f"{HOME}/models_cache.json",encoding="utf8"))["models"] if m["slug"]==model)
    if not CODE: m.update(tool_mode="direct",multi_agent_version="v1",experimental_supported_tools=[],supports_search_tool=False,apply_patch_tool_type=None,shell_type="disabled")
    json.dump({"models":[m]},open(f"{H}/catalog.json","w",encoding="utf8")); open(f"{H}/rule.txt","w").write(RULE)
OFF="shell_tool unified_exec multi_agent apps plugins goals image_generation sleep_tool computer_use browser_use in_app_browser tool_suggest hooks view_image shell_snapshot workspace_dependencies remote_plugin tool_search_always_defer_mcp_tools".split()
def planner(n,goal,cfg):
    if not GPT: return ["claude","-p",*(["--input-format","stream-json"] if PIC else [goal]),"--system-prompt",RULE,"--mcp-config",cfg,"--strict-mcp-config","--tools","","--allowedTools","mcp__ocellus__look,mcp__ocellus__find,mcp__ocellus__do","--model",model,*(["--effort",effort] if effort!="-" else []),"--max-turns","20","--output-format","stream-json","--verbose","--no-session-persistence"]
    q=lambda p:"'"+p.replace("\\","/")+"'"
    C=[f"model_reasoning_effort={effort}","approval_policy=never",f"model_catalog_json={q(H+'/catalog.json')}",f"model_instructions_file={q(H+'/rule.txt')}","project_doc_max_bytes=0","include_permissions_instructions=false","include_apps_instructions=false","include_environment_context=false","include_collaboration_mode_instructions=false","skills.include_instructions=false","web_search=disabled",f"mcp_servers.ocellus.command={q(sys.executable)}",f"mcp_servers.ocellus.args=[{q(H+'/bridge.py')},'{9100+n}']","mcp_servers.ocellus.default_tools_approval_mode='approve'","mcp_servers.ocellus.required=true",*json.loads(os.environ.get("CODEX_MORE") or "[]")]
    return ["codex","exec","--json","--ignore-user-config","--ephemeral","--skip-git-repo-check","--no-subagents","-s","read-only",*(["-i",f"{H}/now{n}.jpg"] if PIC else []),"-m",model,*[x for f in OFF for x in("--disable",f)],*[x for c in C for x in("-c",c)],goal]
def read(v):
    """one line of either program as (what, ...) pairs"""
    if GPT:
        i=v.get("item") or {}; k=v.get("type")
        if k=="turn.started": yield "start",None
        if k in("error","turn.failed"): yield "error",str(v.get("message") or v.get("error"))
        if k=="turn.completed": yield "end",v.get("usage")
        if i.get("type")=="mcp_tool_call":
            if k=="item.started": yield "call",(i["tool"],i["arguments"])
            if k=="item.completed": yield "back"," / ".join(x.get("text","") for x in (i.get("result") or {}).get("content",[])) or str(i.get("error"))
        elif i.get("type")=="agent_message" and k=="item.completed": yield "says",i["text"]
        elif i and i.get("type")!="reasoning" and k=="item.completed": yield "other",json.dumps(i)[:300]
        return
    if v.get("type")=="system" and v.get("subtype")=="init": yield "start",len(v.get("tools",[]))
    if v.get("type")=="result": yield "end",{"cost":v.get("total_cost_usd"),"how":v.get("subtype")}
    for b in (v.get("message") or {}).get("content",[]) if v.get("type") in("assistant","user") else []:
        if not isinstance(b,dict): continue
        if b.get("type")=="tool_use": yield "call",(b["name"].split("__")[-1],b["input"])
        elif b.get("type")=="tool_result": yield "back"," / ".join(x["text"] for x in b["content"] if x.get("type")=="text") if isinstance(b["content"],list) else str(b["content"])[:500]
        elif b.get("type")=="text": yield "says",b["text"]
def lane(n):
    c=socket.create_connection(("127.0.0.1",9200+n),30); c.settimeout(100); f=c.makefile("r")
    def ask(q): c.sendall(json.dumps(q).encode()+b"\n"); return json.loads(f.readline())
    cfg=f"{H}/mcp{n}.json"; json.dump({"mcpServers":{"ocellus":{"command":sys.executable,"args":[f"{H}/bridge.py",str(9100+n)]}}},open(cfg,"w")); wd=tempfile.mkdtemp()
    while not over.is_set():
        try: i=Q.get_nowait()
        except queue.Empty: return
        t=A[i]; o={"id":i,"type":t["canonical_type"],"model":model,"effort":effort}
        try:
            page=ask({"open":f"http://localhost:3002/task/{i}?mode=benchmark"+("&bench=v2" if V=="v2" else ""),"pic":PIC}); assert "Error:" not in page["open"],page; ts=time.time()-page.get("took",0); talk=None
            if PIC:
                raw=base64.b64decode(page["pic"]); goal=t["browsergym_goal"]+"\n\n(The picture: "+page["says"]+")"
                if GPT: open(f"{H}/now{n}.jpg","wb").write(raw)
                else: talk=json.dumps({"type":"user","message":{"role":"user","content":[{"type":"image","source":{"type":"base64","media_type":"image/jpeg","data":page["pic"]}},{"type":"text","text":goal}]}})+"\n"
            else: goal=t["browsergym_goal"]
            P=subprocess.Popen(planner(n,goal,cfg),stdin=subprocess.PIPE if talk else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="utf8",cwd=wd,env={**os.environ,"ENABLE_TOOL_SEARCH":"false"})
            if talk: P.stdin.write(talk); P.stdin.close()
            ev=queue.Queue(); threading.Thread(target=lambda:([ev.put((time.time(),l)) for l in P.stdout],ev.put(None)),daemon=True).start(); st=None; log=[]; calls=acts=rounds=0; was=end=False; seen=None
            while not end:
                try: e=ev.get(timeout=.15)
                except queue.Empty: e=0
                if e is None: end=True
                elif e:
                    try: v=json.loads(e[1])
                    except ValueError: continue
                    for k,x in read(v):
                        at=round(e[0]-(st or ts),2)
                        if k=="start": st=e[0]; o["tools"]=x
                        elif k=="end": o["end"]=x
                        elif k=="call":
                            calls+=1; rounds+=not was; s=x[1].get("steps") if isinstance(x[1],dict) else None; acts+=len(s) if isinstance(s,list) else 0; log.append([at,*x])
                        elif k=="back": log.append([at,"->",x])
                        else:
                            log.append([at,k,x[:300]])
                            if k=="error" and "usage limit" in x: over.set()
                        if k in("call","back"): was=k=="call"
                r=ask({"seen":1})
                if r["seen"]: seen=r["after"]; break
                if time.time()-ts>600 or rounds>20: break
            P.kill()
            if over.is_set() and not seen: print("the account is at its limit; not counted:",i,flush=True); return
            if not seen: time.sleep(.6); r=ask({"seen":1}); seen=r["after"] if r["seen"] else None
            if not seen: ask({"shot":f"/w/cb/fail_{i}.png"})
            o.update(ok=seen is not None,s=round(seen-((st or ts)-ts),2) if seen else None,s_all=round(seen,2) if seen else None,calls=calls,rounds=rounds,acts=acts,log=log)
            if GPT and not seen and not calls and "end" not in o: raise OSError("the planner got no tools")
        except Exception as x:  # the setup broke, not the planner: nothing is scored and everything stops
            over.set(); print("SETUP BROKE, not counted:",i,repr(x),"planner had started:","tools" in o,flush=True); return
        with lock:
            open(out,"a",encoding="utf8").write(json.dumps(o,ensure_ascii=False)+"\n"); print("OK  " if o["ok"] else "FAIL",i,o.get("s"),"s",o.get("s_all"),"from page open",o.get("calls"),"calls",o.get("acts"),"actions",o.get("error",""),flush=True)
T=[threading.Thread(target=lane,args=(n,)) for n in range(lanes)]; [t.start() for t in T]; [t.join() for t in T]
