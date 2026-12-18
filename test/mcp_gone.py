"""an agent that is killed in the middle of a call: the model's process must leave soon, quietly and without another step, touching nothing (--dry).  mcp_gone.py ocellus model.bin"""
import sys,json,subprocess,time,os
exe,model=sys.argv[1:3]
def running():
    if os.name=="nt": return subprocess.run(["tasklist","/fi","imagename eq "+os.path.basename(exe)],capture_output=True,text=True).stdout.count(os.path.basename(exe))
    return subprocess.run(["ps","-eo","args"],capture_output=True,text=True).stdout.count("mcp-worker")
base=running(); bad=0
for what,args,wait in (("while it waits",{"steps":[{"wait":8},{"hover":"the close button"}]},.7),("while it looks",{"steps":[{"click":"the purple elephant button"}]},.3),("just after a call",{"steps":[{"keys":"tab"}]},.02)):
    P=subprocess.Popen([exe,"mcp","--model",model,"--dry"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf8"); call=lambda i,n,a:(P.stdin.write(json.dumps({"jsonrpc":"2.0","id":i,"method":"tools/call","params":{"name":n,"arguments":a}})+"\n"),P.stdin.flush())
    call(1,"find",{"things":["the close button"]}); P.stdout.readline(); call(2,"do",args); time.sleep(wait); P.kill(); t=time.time()
    while running()>base and time.time()-t<15: time.sleep(.05)
    s=time.time()-t; err=P.stderr.read().strip(); ok=s<3 and "panic" not in err; bad+=not ok; print("good" if ok else "BAD ",what,f"gone after {s:.1f} s",("| "+err[:160]) if err else "",flush=True)
sys.exit(bad)
