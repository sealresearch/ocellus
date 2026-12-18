# an MCP server that is really a port: bridge.py port
import sys,socket,threading,os
s=socket.create_connection(("127.0.0.1",int(sys.argv[1])),30); s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1); s.settimeout(None)
def back():
    while d:=s.recv(1<<16): sys.stdout.buffer.write(d); sys.stdout.buffer.flush()
    os._exit(0)
threading.Thread(target=back,daemon=True).start()
while d:=sys.stdin.buffer.readline(): s.sendall(d)
