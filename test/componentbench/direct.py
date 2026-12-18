import socket,json,time
T=[("context_menu-mui-v2-T01",[{"right_click":"860,387"},{"click":"the 'Open settings' menu item"}]),
("context_menu-antd-v2-T01",[{"right_click":"832,412"},{"click":"the 'Export as CSV' menu item"}]),
("cascader-antd-v2-T20",[{"click":"Select scope"},{"click":"Organization"},{"click":"Europe"},{"click":"Dublin"},{"click":"Zone 2"},{"click":"Apply scope"}]),
("kanban_board_drag_drop-mui-v2-T40",[{"click":"the 'Open project board' button"},{"wait":1},{"hover":"the first card in the 'To do' column"},{"scroll":"down","until":"BUG-9 Fix notifications"}]),
("virtual_list-mui-v2-T04",[{"click":"the 'Edit entitlements' button"},{"wait":1},{"hover":"640,400"},{"scroll":"down","until":"ENT-011 SSO settings"},{"scroll":"down","until":"ENT-019 Cert management"},{"scroll":"down","until":"ENT-053"}]),
("menu_button-antd-T06",[{"click":"the 'Notification channels (0 selected)' button"},{"click":"the purple elephant"}]),
("feed_infinite_scroll-mui-T07",[{"hover":"856,407"},{"scroll":"down","until":"TASK-032 · Update invoice template"}])]
c=socket.create_connection(("127.0.0.1",9200),10); c.settimeout(60); f=c.makefile("r"); ask=lambda q:(c.sendall(json.dumps(q).encode()+b"\n"),json.loads(f.readline()))[1]
for i,S in T:
    ask({"open":f"http://localhost:3002/task/{i}?mode=benchmark"+("&bench=v2" if "-v2-" in i else "")})
    m=socket.create_connection(("127.0.0.1",9100),10); m.settimeout(60); g=m.makefile("r"); t=time.time(); m.sendall(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"do","arguments":{"steps":S,"picture":False}}}).encode()+b"\n"); r=json.loads(g.readline())["result"]["content"][0]["text"]; s=time.time()-t; time.sleep(.5)
    print(f"{i} {s:.1f} s","BANNER" if ask({"seen":1})["seen"] else "", "|",r.replace("\n"," ")[-230:],flush=True); g.close(); m.close()
