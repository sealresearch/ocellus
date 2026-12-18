"""spoken text -> the finished program -> a real Chromium on a virtual X11 screen.  e2e.py ocellus model repeats"""
import sys,time,os,json,subprocess
from playwright.sync_api import sync_playwright
T=[("um click the sign in button","button:Sign in"),("type john at example dot com in the email field and then click subscribe","email=john@example.com;button:Subscribe"),("open the file menu and click save as","menu:File;item:Save as"),("search for wireless headphones then click the second result","search:wireless headphones;result:2"),("check the remember me box and click continue please","check:true;button:Continue"),("double click the report folder","dbl:Report"),("right click the photo and choose rename","ctx:Photo;item:Rename"),("drag the candle card to the done column","drop:Candle:done"),("scroll down until you see contact support and then click contact support","button:Contact support"),("click save no wait click cancel","button:Cancel"),("okay so open settings and turn on dark mode then click learn more","menu:Settings;item:Dark mode;button:Learn more"),("go to file click print then press escape","menu:File;item:Print;key:Escape")]
exe,model,rep=sys.argv[1],sys.argv[2],int(sys.argv[3]); ok=ex=n=0; res={}; HERE=os.path.dirname(os.path.abspath(__file__)); ms=[]
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=False,args=["--kiosk","--window-position=0,0","--window-size=1366,768","--no-sandbox","--disable-gpu"]); pg=b.new_context(no_viewport=True).new_page(); pg.goto(f"file://{HERE}/page.html"); time.sleep(2)
    P=subprocess.Popen([exe,"--model",model],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1); print(P.stdout.readline().strip())
    for r in range(rep):
        for t,g in T:
            pg.goto("about:blank"); pg.goto(f"file://{HERE}/page.html"); time.sleep(.3); t0=time.time(); P.stdin.write('{"look":true}\n'+t+"\n"); P.stdin.flush(); S=[]
            while 1:
                o=json.loads(P.stdout.readline())
                if "look" in o: t0=time.time(); continue
                if "done" in o: break
                S.append(o)
            dt=time.time()-t0; time.sleep(.15); L=pg.evaluate("window.L"); em=pg.evaluate("document.querySelector('#email').value"); i=0; good=True; ms+=[s["ms"] for s in S if "ms" in s]
            for q in g.split(";"):
                if q.startswith("email="): good&=em==q[6:]; continue
                good&=q in L[i:]; i=L.index(q,i)+1 if q in L[i:] else i
            clean=good and len([z for z in L if not z.startswith("key")])==len([q for q in g.split(";") if not q.startswith(("email","key"))]); n+=1; ok+=good; ex+=clean; res.setdefault(t,[]).append(good)
            print("OK  " if good else "FAIL","exact" if clean else "extra" if good else "",f"{dt:.2f}s",t,"" if clean else (L,em if "email" in t else "",S,o),flush=True)
            if r==0 and n==1: pg.screenshot(path=HERE+"/shot.png")
    P.terminate(); b.close()
print("TOTAL right",ok,"exact",ex,"of",n)
