"""one lane of the trial on the rented machine: a virtual screen with a browser, and Ocellus behind a port.  lane.py n ocellus model
port 9100+n: the MCP server for one agent at a time, loaded and fresh for each; port 9200+n: JSON lines {"open":url} {"seen":1} from the runner"""
import sys,os,json,time,socket,subprocess,threading,queue,base64
from playwright.sync_api import sync_playwright
n,exe,model=int(sys.argv[1]),sys.argv[2],sys.argv[3]; D=f":{40+n}"; os.environ["DISPLAY"]=D
X=subprocess.Popen(["Xvfb",D,"-screen","0","1280x720x24","-nolisten","tcp"],stderr=subprocess.DEVNULL); time.sleep(1.5)
def listen(p): s=socket.socket(); s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1); s.bind(("127.0.0.1",p)); s.listen(4); return s
def fresh():
    P=subprocess.Popen([exe,"mcp","--model",model],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=open(f"/w/cb/ocellus{n}.log","ab"),env={**os.environ,"OCELLUS_REST":"3600"}); P.stdin.write(b'{"jsonrpc":"2.0","id":"w","method":"tools/call","params":{"name":"find","arguments":{"things":["the close button"]}}}\n'); P.stdin.flush(); P.stdout.readline(); return P
ready=threading.Event()
def serve():
    s=listen(9100+n)
    while 1:
        P=fresh(); ready.set(); c,_=s.accept(); ready.clear(); c.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); log=open(f"/w/cb/mcp{n}.log","ab")
        def back():
            for l in P.stdout:
                try: c.sendall(l)
                except OSError: return
        threading.Thread(target=back,daemon=True).start()
        try:
            for l in c.makefile("rb"): log.write(l); log.flush(); P.stdin.write(l); P.stdin.flush()
        except OSError: pass
        P.kill(); P.wait(); subprocess.run(["pkill","-9","-P",str(P.pid)]); c.close()
threading.Thread(target=serve,daemon=True).start()
with sync_playwright() as pw:
    cx=pw.chromium.launch_persistent_context(f"/tmp/prof{n}",headless=False,no_viewport=True,ignore_default_args=["--enable-automation"],args=["--kiosk","--window-position=0,0","--window-size=1280,720","--no-sandbox","--test-type","--disable-gpu"]); pg=cx.pages[0]; pg.goto("about:blank"); time.sleep(1); s=listen(9200+n); print("lane",n,"ready",pg.evaluate("[innerWidth,innerHeight]"),flush=True)
    while 1:
        c,_=s.accept(); c.settimeout(.05); buf=b""; t0=seen=None
        while 1:
            if t0 and not seen:
                try:
                    if pg.evaluate("!!document.getElementById('cb-success-banner')"): seen=time.time()
                except Exception: pass
            try: d=c.recv(65536)
            except socket.timeout: continue
            except OSError: break
            if not d: break
            buf+=d
            while b"\n" in buf:
                l,buf=buf.split(b"\n",1); q=json.loads(l)
                if "open" in q:
                    ready.wait(60)  # loading Ocellus is not part of the task
                    cx.clear_cookies(); pg.goto("about:blank"); pg.goto(q["open"],wait_until="networkidle",timeout=60000); pg.evaluate("localStorage.clear(),sessionStorage.clear()"); pg.wait_for_function("!document.body.innerText.includes('Loading task')",timeout=30000); time.sleep(.5); t0,seen=time.time(),None; o={"open":pg.evaluate("document.body.innerText").strip()[:80],"size":pg.evaluate("[innerWidth,innerHeight]")}
                    if q.get("pic"):  # what a planner gets with the task, made by Ocellus itself
                        P=f"/tmp/now{n}.jpg"; o["says"]=subprocess.run([exe,"shot",P],capture_output=True,text=True).stdout.strip(); o["pic"]=base64.b64encode(open(P,"rb").read()).decode(); o["took"]=time.time()-t0
                elif "eval" in q: o={"is":pg.evaluate(q["eval"])}
                elif "shot" in q: pg.screenshot(path=q["shot"]); o={"shot":1}
                else: o={"seen":seen is not None,"after":seen and seen-t0}
                c.sendall(json.dumps(o).encode()+b"\n")
        c.close()
