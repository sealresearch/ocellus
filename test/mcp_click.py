"""the MCP server working a real Chromium on a virtual X11 screen, as an agent would.  mcp_click.py ocellus model repeats"""
import sys,time,os,json,subprocess
from playwright.sync_api import sync_playwright
exe,model,rep=sys.argv[1],sys.argv[2],int(sys.argv[3]); HERE=os.path.dirname(os.path.abspath(__file__)); n=ok=0; T=[]
# steps -> what the page must have seen, in this order; None: the call must say that it stopped
J=[([{"click":"the search field"},{"type":"desk lamp"},{"keys":"enter"},{"click":"the third result"}],["search:desk lamp","result:3"]),
 ([{"click":"the file menu"},{"click":"save as"},{"click":"the settings button"},{"click":"dark mode"}],["menu:File","item:Save as","menu:Settings","item:Dark mode"]),
 ([{"click":"the email field"},{"type":"jo@example.com"},{"click":"the remember me checkbox"},{"click":"the subscribe button"}],["check:true","button:Subscribe"]),
 ([{"drag":"the lamp card","to":"the done column"}],["drop:Lamp:done"]),
 ([{"double_click":"the invoices folder"},{"right_click":"the report folder"},{"click":"rename"}],["dbl:Invoices","ctx:Report","item:Rename"]),
 ([{"scroll":"down","until":"the contact support button"},{"click":"the contact support button"}],["button:Contact support"]),
 ([{"click":"the sign in button"},{"click":"the export to Excel button"},{"click":"the delete button"}],None)]
with sync_playwright() as pw:
    b=pw.chromium.launch(headless=False,args=["--kiosk","--window-position=0,0","--window-size=1366,768","--no-sandbox","--disable-gpu"]); pg=b.new_context(no_viewport=True).new_page(); pg.goto(f"file://{HERE}/page.html"); time.sleep(2)
    P=subprocess.Popen([exe,"mcp","--model",model],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,bufsize=1); k=0
    def ask(m,p):
        global k; k+=1; P.stdin.write(json.dumps({"jsonrpc":"2.0","id":k,"method":m,"params":p})+"\n"); P.stdin.flush(); r=json.loads(P.stdout.readline()); assert r["id"]==k; return r["result"]
    ask("initialize",{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"t","version":"1"}}); ask("tools/call",{"name":"look","arguments":{}})
    for r in range(rep):
        for s,want in J:
            pg.goto("about:blank"); pg.goto(f"file://{HERE}/page.html"); time.sleep(.3); t=time.time(); c=ask("tools/call",{"name":"do","arguments":{"steps":s}})["content"]; dt=time.time()-t; T.append((dt,len(s))); time.sleep(.15); L=pg.evaluate("window.L"); say=c[0]["text"]
            if want is None: good="NOT DONE" in say and "button:Delete" not in L and "button:Sign in" in L
            else: i=0; good="NOT DONE" not in say; 
            for q in want or []:
                if q in L[i:]: i=L.index(q,i)+1
                else: good=False
            good&=c[1]["type"]=="image"; n+=1; ok+=good; print("OK  " if good else "FAIL",f"{dt:.2f}s",json.dumps(s),"" if good else (L,say),flush=True)
    P.stdin.close(); P.wait(5); b.close()
print("TOTAL right",ok,"of",n,"| steps",sum(k for _,k in T),f"at {sum(d for d,_ in T)/sum(k for _,k in T):.2f} s each")
