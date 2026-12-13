#!/usr/bin/env python3
"""Bro Virtual Screen live view (LOCAL ONLY).
Serves a page that refreshes a screenshot of the virtual display.
Binds 127.0.0.1 only — NOT public. Phone access needs a tunnel/hosting
with auth, which needs user approval first.
Usage: live.py [port]  (default 8765)
"""
import os, sys, time, threading, secrets
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, HTTPServer

os.environ.setdefault("VSCREEN_DISPLAY", ":99")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PAGE = b"""<!doctype html><html><head><meta charset=utf-8>
<title>Bro Virtual Screen Live</title>
<meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0;background:#111;color:#eee;font-family:sans-serif;text-align:center}
img{max-width:100vw;max-height:92vh}div{padding:6px}</style></head>
<body><div>Bro Virtual Screen Live (local) - <span id=t></span></div>
<img id=s>
<div><input id=txt placeholder="type kore pathao" style="width:60%;padding:10px">
<button onclick="sendType()" style="padding:10px">Type</button>
<button onclick="sendKey('Return')" style="padding:10px">Enter</button>
<button onclick="sendKey('Escape')" style="padding:10px">Esc</button></div>
<div id=msg></div>
<script>
const TOK=new URLSearchParams(location.search).get('token');
document.getElementById('s').src='/frame.jpg?token='+TOK;
document.getElementById('s').addEventListener('click',async e=>{
 const r=e.target.getBoundingClientRect();
 const x=Math.round((e.clientX-r.left)/r.width*e.target.naturalWidth);
 const y=Math.round((e.clientY-r.top)/r.height*e.target.naturalHeight);
 const res=await fetch('/api/click?token='+TOK,{method:'POST',
   headers:{'Content-Type':'application/json'},body:JSON.stringify({x,y})});
 document.getElementById('msg').textContent='click '+x+','+y+' -> '+res.status;});
async function sendType(){
 const t=document.getElementById('txt').value;
 const res=await fetch('/api/type?token='+TOK,{method:'POST',
   headers:{'Content-Type':'application/json'},body:JSON.stringify({text:t})});
 document.getElementById('msg').textContent='type -> '+res.status;}
async function sendKey(k){
 const res=await fetch('/api/key?token='+TOK,{method:'POST',
   headers:{'Content-Type':'application/json'},body:JSON.stringify({key:k})});
 document.getElementById('msg').textContent='key '+k+' -> '+res.status;}

setInterval(()=>{document.getElementById('s').src='/frame.jpg?token='+new URLSearchParams(location.search).get('token')+'&'+Date.now();
document.getElementById('t').textContent=new Date().toLocaleTimeString()},1200);
</script></body></html>"""

_frame = {"jpg": b"", "ts": 0}

TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".live-token")
def get_token():
    if os.path.exists(TOKEN_FILE):
        return open(TOKEN_FILE).read().strip()
    tok = secrets.token_urlsafe(24)
    fd = os.open(TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, tok.encode()); os.close(fd)
    os.chmod(TOKEN_FILE, 0o600)
    return tok
TOKEN = get_token()

VIEW_TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".view-token")
def get_view_token():
    if os.path.exists(VIEW_TOKEN_FILE):
        return open(VIEW_TOKEN_FILE).read().strip()
    tok = secrets.token_urlsafe(24)
    fd = os.open(VIEW_TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, tok.encode()); os.close(fd)
    os.chmod(VIEW_TOKEN_FILE, 0o600)
    return tok
VIEW_TOKEN = get_view_token()

def auth_level(given):
    if given and secrets.compare_digest(given, TOKEN):
        return "control"
    if given and secrets.compare_digest(given, VIEW_TOKEN):
        return "view"
    return None

def capture_loop():
    from vscreen import grab
    import io
    while True:
        try:
            img = grab()
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=70)
            _frame["jpg"] = buf.getvalue()
            _frame["ts"] = time.time()
        except Exception as e:
            print("capture error", e, flush=True)
        time.sleep(1.2)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        q = parse_qs(urlparse(self.path).query)
        given = (q.get("token") or [""])[0] or self.headers.get("X-VScreen-Token", "")
        if not auth_level(given):
            body = b"401 token lagbe."
            self.send_response(401)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body); return
        if self.path.startswith("/frame.jpg"):
            body = _frame["jpg"]
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif urlparse(self.path).path in ("/", "/index.html"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(PAGE)))
            self.end_headers()
            self.wfile.write(PAGE)
        else:
            self.send_response(404); self.end_headers()
    def do_POST(self):
        import json as _json
        q = parse_qs(urlparse(self.path).query)
        given = (q.get("token") or [""])[0] or self.headers.get("X-VScreen-Token", "")
        if auth_level(given) != "control":
            body = b"403 view-only token diye control hobe na"
            self.send_response(403); self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body); return
        length = int(self.headers.get("Content-Length") or 0)
        data = _json.loads(self.rfile.read(length) or b"{}")
        from vscreen import click, type_text, hotkey
        path = urlparse(self.path).path
        if path == "/api/click":
            click(int(data["x"]), int(data["y"])); msg = f"clicked {data['x']},{data['y']}"
        elif path == "/api/type":
            type_text(str(data["text"])); msg = "typed"
        elif path == "/api/key":
            hotkey(str(data["key"])); msg = "key sent"
        else:
            self.send_response(404); self.end_headers(); return
        body = msg.encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    threading.Thread(target=capture_loop, daemon=True).start()
    print(f"live view LOCAL http://127.0.0.1:{port}/?token=<token> (not public, token file {TOKEN_FILE})", flush=True)
    HTTPServer(("127.0.0.1", port), H).serve_forever()
