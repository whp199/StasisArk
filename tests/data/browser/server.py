"""A small site for the browser tests. It runs in the box, on two ports, so that one can be a stranger to the other."""

import http.server
import threading
import time

PAGES = {
    "/frame": "<title>Outside</title><p>Before the frame.</p><iframe src='http://127.0.0.1:8001/inner' width='900' height='400'></iframe><p>After the frame.</p>",
    "/inner": "<p>May we set cookies?</p><button onclick=\"this.textContent = 'Thank you'\">Only what is needed</button>",
    "/human": "<title>Just a moment...</title><p>Checking that you are a person.</p>",
    "/form": "<title>Form</title><form method='post' action='/post'><input name='word' aria-label='Word'><input type='submit' value='Send'></form>",
    "/later": "<title>Later</title><p>Now.</p><script>setTimeout(() => { location.href = '/human' }, 700)</script>",
    "/empty": "<title>Empty</title>",
    "/pop": "<title>Pop</title><button onclick=\"window.open('/human')\">Pop up</button>",
    "/windows": """<title>Windows</title><form id='f' method='post' target='_blank'><input name='a' aria-label='Box'></form><button onclick="f.action = 'https://example.org/one'; f.submit()">By script</button>
        <button onclick="f.action = 'http://127.0.0.1:8001/local'; f.submit()">Next door</button>
        <button onclick="const w = window.open('about:blank'); w.document.write('<form method=post action=https://example.org/two></form>'); w.document.forms[0].submit()">Through a window</button>
        <button onclick="const i = document.createElement('iframe'); document.body.append(i); i.contentDocument.write('<form method=post action=https://example.org/three></form>'); i.contentDocument.forms[0].submit()">Through a frame</button>""",
    "/clock": """<title>Clock</title><p id='t'>Tick</p><p>Some words.</p><button onclick="document.body.append(Object.assign(document.createElement('p'), {textContent: 'Something new'}))">Add</button><p>More words.</p>
        <script>let n = 0; setInterval(() => { t.textContent = 'Tick ' + ++n }, 15)</script>""",
    "/endless": """<title>Endless</title><div id='all'></div><script>let n = 0; const more = () => { for (let i = 0; i < 20 && n < 60; i++) { const p = document.createElement('p'); p.textContent = 'Line ' + ++n; p.style.height = '60px'; all.append(p) } };
        more(); addEventListener('scroll', () => { if (innerHeight + scrollY > document.body.scrollHeight - 100) setTimeout(more, 100) })</script>""",
    "/paint": """<title>Paint</title><body style='margin:0'><canvas id='c' width='1280' height='800'></canvas><script>const x = c.getContext('2d'); let t = 0; setInterval(() => { x.fillStyle = `hsl(${t += 9} 80% 50%)`; x.fillRect(0, 0, 1280, 800) }, 40);
        const log = []; for (const e of ['mousedown', 'mouseup', 'keydown', 'wheel']) addEventListener(e, v => { log.push(e + ' ' + (v.key ?? v.deltaY ?? `${v.clientX},${v.clientY}`)); document.title = log.join(' / ') })</script>""",
}


class Site(http.server.SimpleHTTPRequestHandler):
    def say(self, text: str, status: int = 200, **headers) -> None:
        self.send_response(status)
        for k, v in {"Content-Type": "text/html; charset=utf-8", "Content-Length": len(text.encode()), **headers}.items(): self.send_header(k.replace("_", "-"), str(v))
        self.end_headers(); self.wfile.write(text.encode())

    def do_POST(self):
        print("a form came to", self.path, flush=True)
        self.say(f"<title>Got it</title>You sent {self.rfile.read(int(self.headers['Content-Length'])).decode()}")

    def do_GET(self):
        path = self.path.partition("?")[0]
        if path in PAGES: self.say("<!doctype html>" + PAGES[path])
        elif path == "/secret": self.say("<title>Locked</title>Locked.", 401, WWW_Authenticate='Basic realm="x"')
        elif path == "/round": self.say("", 302, Location="/round")
        elif path == "/data.zip": self.say("PK", Content_Type="application/zip")
        elif path == "/slow": time.sleep(1.5); self.say("<title>Slow</title>At last.")
        elif path == "/nothing": self.send_response(204); self.end_headers()
        else: super().do_GET()

    def log_message(self, *_): pass


for port in (8000, 8001): threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", port), Site).serve_forever).start()
print("open", flush=True)
