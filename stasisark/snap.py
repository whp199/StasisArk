"""The darkroom: what does a page look like, and does it work?

A headless Chrome looks at it for a moment in a box of its own: a read-only system, an empty home and no
network at all. The one way out is a door (a unix socket) with a single thing behind it, either the
finished folder or one page of our own server.

The lower half of this file runs inside the box, where there is nothing but the standard library.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import functools
import hashlib
import hmac
import json
import os
import re
import resource
import secrets
import select
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

LIMIT = 20                              # seconds for one picture, whatever the page does, on a computer that has nothing else to do
MEMORY = 3 << 30                        # and what each part of Chrome may fill
PORT = 8168                             # the door, seen from inside the box
HERE = {"127.0.0.1", "localhost", "::1"}
CSP = "sandbox allow-scripts allow-pointer-lock; default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; connect-src 'self' data: blob:"
TYPES = {
    "html": "text/html", "htm": "text/html", "css": "text/css", "js": "text/javascript", "mjs": "text/javascript", "json": "application/json", "map": "application/json", "wasm": "application/wasm",
    "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif", "webp": "image/webp", "avif": "image/avif", "svg": "image/svg+xml", "bmp": "image/bmp", "ico": "image/x-icon",
    "mp3": "audio/mpeg", "ogg": "audio/ogg", "oga": "audio/ogg", "opus": "audio/ogg", "wav": "audio/wav", "flac": "audio/flac", "m4a": "audio/mp4", "aac": "audio/aac",
    "mp4": "video/mp4", "m4v": "video/mp4", "webm": "video/webm", "ogv": "video/ogg", "mov": "video/quicktime",
    "woff": "font/woff", "woff2": "font/woff2", "ttf": "font/ttf", "otf": "font/otf", "vtt": "text/vtt", "glb": "model/gltf-binary", "gltf": "model/gltf+json",
}


class SnapError(Exception):
    """The darkroom itself does not work, which says nothing about the page. The text is a sentence."""


@dataclass(slots=True)
class Snap:
    image: bytes                        # JPEG
    title: str
    errors: list[str]                   # what does not work, a sentence each
    blank: bool
    small: bytes = b""                  # the same picture, 480 px wide
    text: str = ""                      # the words on it, for minds without eyes
    notes: list[str] = field(default_factory=list)      # worth knowing, and harmless


# ---- how finished things are served ----------------------------------------------

def is_text(path: Path) -> bool:
    with open(path, "rb") as f: head = f.read(8192)
    try: head.decode()
    except UnicodeDecodeError as e: return e.start > len(head) - 4 and len(head) == 8192       # cut in the middle of a letter
    return b"\0" not in head


def type_of(path: Path) -> str:
    kind = TYPES.get(path.suffix[1:].lower()) or ("text/plain" if is_text(path) else "application/octet-stream")
    return kind + "; charset=utf-8" if kind.startswith("text/") else kind


def files_in(folder: Path, skip: Iterable[str] = ()) -> dict[str, Path]:
    """Every ordinary file below the folder, by its name in an address. Links and hidden things are not in it, nor any folder of a name in `skip`."""
    out = {}
    for at, folders, names in os.walk(folder):
        folders[:] = [d for d in folders if not d.startswith(".") and d not in skip]
        for name in names:
            p = Path(at, name)
            if not name.startswith(".") and p.is_file() and not p.is_symlink(): out[p.relative_to(folder).as_posix()] = p
    return out


def _ours(url: str) -> bool:
    try: return urlsplit(url).hostname in HERE
    except ValueError: return False


def shelf(find: Callable[[int, str], tuple[str, dict[str, Path]] | None], inside: str = "", front: Callable[[str], str] | None = None):
    """The gallery's own origin, /<number>/<file>. `find` gives somebody the entry and the files of a finished thing, or None.
    It answers the captain's browser, or, under the name `inside`, those of the crew: then the ship says who is asking.

    What the pages may do is in CSP: run, and reach their own files. A sandboxed page has no origin, so
    even its own modules and fonts are asked for as if by a stranger. They are let in by a key in the
    address, which any other site would have to guess. Such a site may send the captain to /3/, but not read it."""
    from aiohttp import web
    secret = secrets.token_bytes(16)
    def key(n: str) -> str: return hmac.new(secret, n.encode(), hashlib.sha256).hexdigest()[:20]

    @web.middleware
    async def only_here(request, handler):
        if not (request.host.partition(":")[0] == inside if inside else _ours(f"//{request.host}")): raise web.HTTPMisdirectedRequest(text="This address is only for the captain's own computer.")
        return await handler(request)

    def who(request) -> str: return request.headers.get("X-Visitor", "") if inside else "captain"

    async def dress(request, response):
        response.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})
        response.headers["Server"] = "gallery"

    async def enter(request):
        n, name, h = request.match_info["n"], request.match_info.get("name"), request.headers
        prying = h.get("Sec-Fetch-Site") == "cross-site" and h.get("Sec-Fetch-Mode") != "navigate"
        thing = None if prying else find(int(n), who(request))
        if not thing: raise web.HTTPNotFound(text="Nothing hangs here.")
        raise web.HTTPFound(f"/{n}.{key(n)}/{quote(name or thing[0])}")

    async def serve(request):
        n, name = request.match_info["n"], request.match_info["name"]
        thing = find(int(n), who(request)) if hmac.compare_digest(request.match_info["key"], key(n)) else None
        path = thing and thing[1].get(name + "index.html" if name.endswith("/") else name)
        if not path: raise web.HTTPNotFound(text="There is no such file in this work.")
        return web.FileResponse(path, headers={"Content-Type": type_of(path), "Access-Control-Allow-Origin": "*", "Cache-Control": "private, no-cache"})

    app = web.Application(middlewares=[only_here])
    app.on_response_prepare.append(dress)
    app.router.add_get("/{n:[0-9]{1,9}}", enter, allow_head=False); app.router.add_get("/{n:[0-9]{1,9}}/{name:.*}", enter, allow_head=False)
    app.router.add_get("/{n:[0-9]{1,9}}.{key:[0-9a-f]{20}}/{name:.*}", serve, allow_head=False)
    if front:
        async def door(request): return web.Response(text=front(who(request)), content_type="text/html")
        app.router.add_get("/", door, allow_head=False)
    return app


# ---- outside the box ----------------------------------------------------------------

@functools.lru_cache(maxsize=1)
def _turns(loop) -> asyncio.Semaphore: return asyncio.Semaphore(2)          # a browser is a big thing to start; two at a time are enough


async def snap(folder: Path, entry: str, *, size: tuple[int, int] = (1280, 800), wait: float = 1.5, ready: str = "", fit: bool = False) -> Snap:
    """Photograph a page of a finished folder, under the same rules that it will live by in the gallery.

    `ready` is an expression in the page to wait for; `wait` seconds pass after that. `fit` cuts the picture to the body."""
    from aiohttp import web
    files = files_in(folder)
    runner = web.AppRunner(shelf(lambda n, who: (entry, files)), access_log=None, shutdown_timeout=1)
    await runner.setup()
    with tempfile.TemporaryDirectory(prefix="ark-") as door:
        try:
            await web.UnixSite(runner, f"{door}/web.sock").start()
            return await _develop(door, {"url": f"http://127.0.0.1:{PORT}/1/{quote(entry)}", "port": PORT, "size": size, "wait": wait, "ready": ready, "fit": fit, "folder": True})
        finally: await runner.cleanup()


async def snap_url(url: str, *, size: tuple[int, int] = (1280, 800), wait: float = 1.5, ready: str = "", fit: bool = False) -> Snap:
    """Photograph a page of a server of ours. That server is all there is in its world."""
    at = urlsplit(url)
    if at.scheme != "http" or not _ours(url): raise SnapError("The darkroom only takes pictures of the ship's own pages.")
    async def visitor(r, w):
        try: r2, w2 = await asyncio.open_connection(at.hostname, at.port or 80)
        except OSError: w.close(); return
        await asyncio.gather(_pour(r, w2), _pour(r2, w))
    with tempfile.TemporaryDirectory(prefix="ark-") as door:
        server = await asyncio.start_unix_server(visitor, f"{door}/web.sock")
        try: return await _develop(door, {"url": url, "port": at.port or 80, "size": size, "wait": wait, "ready": ready, "fit": fit, "folder": False})
        finally: server.close()


async def _pour(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
    with contextlib.suppress(OSError):
        while piece := await r.read(1 << 16): w.write(piece); await w.drain()
    w.close()


def _box(door: str) -> list[str]:
    """A read-only system with Chrome in it, an empty home, no network and no trace of the captain."""
    from .browser import chrome as theirs                                    # the same one that the girls have, so that nobody is told two different things
    chrome = theirs()
    if not chrome: raise SnapError("The darkroom needs Google Chrome or Chromium, and there is none on this computer.")
    if not (bwrap := shutil.which("bwrap")): raise SnapError("The darkroom needs bubblewrap (the program bwrap), and it is not on this computer.")
    python = Path(sys.base_prefix)
    args = [bwrap, "--unshare-all", "--die-with-parent", "--new-session", "--hostname", "darkroom", "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/tmp/home", "--dir", "/etc"]
    for d in ("bin", "sbin", "lib", "lib64", "lib32"):
        if os.path.islink(f"/{d}"): args += ["--symlink", os.readlink(f"/{d}"), f"/{d}"]
        elif os.path.isdir(f"/{d}"): args += ["--ro-bind", f"/{d}", f"/{d}"]
    for p in ("/etc/ld.so.cache", "/etc/fonts", "/var/cache/fontconfig", "/etc/alternatives", *([os.path.dirname(chrome)] if not chrome.startswith("/usr/") else []), *([str(python)] if not python.is_relative_to("/usr") else [])):
        args += ["--ro-bind-try", p, p]
    return args + ["--ro-bind", str(Path(__file__).resolve()), "/snap.py", "--ro-bind", door, "/door", "--setenv", "HOME", "/tmp/home", "--setenv", "PATH", "/usr/bin", "--setenv", "LANG", "C.UTF-8", "--setenv", "DBUS_SESSION_BUS_ADDRESS", "disabled:",
                   "--chdir", "/tmp", str(python / "bin" / f"python{sys.version_info[0]}.{sys.version_info[1]}"), "-I", "/snap.py", chrome]


def _slow() -> float:
    """How much longer everything takes just now, because the captain's computer is busy with something else."""
    return max(1, min(2.5, os.getloadavg()[0] / (os.cpu_count() or 1)))


async def _develop(door: str, job: dict) -> Snap:
    async with _turns(asyncio.get_running_loop()):
        limit = LIMIT * (slow := _slow()); job["slow"] = slow
        p = await asyncio.create_subprocess_exec(*_box(door), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={})
        try: out, err = await asyncio.wait_for(p.communicate(json.dumps(job).encode()), limit)
        except TimeoutError: raise SnapError(f"The darkroom gave up after {limit:.0f} seconds.") from None
        finally:
            if p.returncode is None: p.kill(); await p.wait()
    try: r = json.loads(out)
    except ValueError: raise SnapError("The darkroom did not work: " + (err.decode("utf-8", "replace").strip().splitlines() or ["it said nothing"])[-1][:300]) from None
    return Snap(**{**r, "image": base64.b64decode(r["image"]), "small": base64.b64decode(r["small"])})


# ---- inside the box -------------------------------------------------------------------

FLAGS = ["--headless=new", "--remote-debugging-pipe", "--user-data-dir=/tmp/p", "--no-first-run", "--no-default-browser-check", "--password-store=basic", "--hide-scrollbars", "--mute-audio",
         "--autoplay-policy=no-user-gesture-required", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-background-networking", "--disable-component-update", "--disable-default-apps",
         "--disable-features=Translate,MediaRouter,OptimizationHints", "--js-flags=--max-old-space-size=1024", "about:blank"]


class Chrome:
    """Chrome at the other end of a pipe, asked one thing at a time."""
    def __init__(self, path: str, hear: Callable[[str, dict], None], slow: float = 1):
        self.p = subprocess.Popen(["sh", "-c", 'exec "$@" 3<&0 4>&1 </dev/null >/dev/null 2>/dev/null', "sh", path, *FLAGS], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.hear, self.slow, self.n, self.waiting = hear, slow, 0, b""

    def _next(self, until: float) -> dict | None:
        while b"\0" not in self.waiting:
            left = until - time.monotonic()
            if left <= 0 or not select.select([self.p.stdout], [], [], left)[0]: return None
            piece = os.read(self.p.stdout.fileno(), 1 << 20)
            if not piece: raise SystemExit("Chrome went away.")
            self.waiting += piece
        one, _, self.waiting = self.waiting.partition(b"\0")
        return json.loads(one)

    def ask(self, method: str, tab: str | None = None, patience: float = 0, **params) -> dict:
        self.n += 1; me = self.n
        self.p.stdin.write(json.dumps({"id": me, "method": method, "params": params, **({"sessionId": tab} if tab else {})}).encode() + b"\0"); self.p.stdin.flush()
        until = time.monotonic() + (patience or 5 * self.slow)
        while (m := self._next(until)) is not None:
            if m.get("id") == me:
                if "error" in m: raise RuntimeError(f"{method}: {m['error']['message']}")
                return m["result"]
            if "method" in m: self.hear(m["method"], m["params"])
        raise TimeoutError(method)

    def rest(self, seconds: float, done: Callable[[], bool] = lambda: False) -> None:
        until = time.monotonic() + seconds
        while not done() and (m := self._next(until)) is not None:
            if "method" in m: self.hear(m["method"], m["params"])

    def tab(self) -> str:
        return self.ask("Target.attachToTarget", targetId=self.ask("Target.createTarget", url="about:blank")["targetId"], flatten=True)["sessionId"]


def _forward(port: int) -> None:
    """Whatever Chrome wants from 127.0.0.1 goes through the door. There is nothing else to reach."""
    server = socket.create_server(("127.0.0.1", port), backlog=64)
    def pass_on(a, b):
        with contextlib.suppress(OSError):
            while piece := a.recv(1 << 16): b.sendall(piece)
        with contextlib.suppress(OSError): b.shutdown(socket.SHUT_WR)          # also when the other side broke off
    while True:
        a, _ = server.accept()
        b = socket.socket(socket.AF_UNIX)
        try: b.connect("/door/web.sock")
        except OSError: a.close(); continue
        for x, y in ((a, b), (b, a)): threading.Thread(target=pass_on, args=(x, y), daemon=True).start()


class Notebook:
    """What goes wrong while a page is open, in words that help its maker."""
    CLOSED = ((r"'(localStorage|sessionStorage|cookie)' property", "{0} is closed for finished works. Put it inside try and catch, or keep the value in a variable."),
              (r"(Indexed Database)", "IndexedDB is closed for finished works. Keep the value in a variable."),
              (r"construct '(\w*Worker)'", "A {0} cannot start from a file here. Make it from a Blob with the same code."))

    def __init__(self, folder: bool):
        self.folder, self.loaded = folder, False
        self.far, self.gone, self.broke, self.notes, self.asked = [], [], [], [], {}

    def name(self, url: str) -> str:
        """A file as its maker knows it."""
        path = unquote(urlsplit(url).path)
        return re.sub(r"^/\d+\.[0-9a-f]{20}/", "", path) if self.folder else path

    def hear(self, method: str, p: dict) -> None:
        match method:
            case "Page.loadEventFired": self.loaded = True
            case "Runtime.exceptionThrown": self.exception(p["exceptionDetails"])
            case "Runtime.consoleAPICalled" if p["type"] in ("error", "assert"):
                self.notes.append("Its console says: " + " ".join(str(a.get("value", a.get("description", a["type"]))).split("\n")[0] for a in p["args"]))
            case "Log.entryAdded" if (m := re.match(r"Ignored call to '(\w+)\(\)'", p["entry"]["text"])): self.notes.append(f"{m[1]}() does nothing in the gallery. Say it on the page instead.")
            case "Log.entryAdded" if re.match(r"Blocked (form|opening)", p["entry"]["text"]): self.notes.append("Forms and new windows do nothing in the gallery.")
            case "Network.requestWillBeSent":
                self.asked[p["requestId"]] = url = p["request"]["url"]
                if p.get("type") == "Document" and url.startswith("http") and not _ours(url): self.far.append(url[:160])      # it leaves by itself
            case "Network.responseReceived" if (status := p["response"]["status"]) >= 400: self.missing(p["response"]["url"], status)
            case "Network.loadingFailed" if not p.get("canceled") and not p.get("blockedReason"): self.missing(self.asked.get(p["requestId"], ""))
            case "Audits.issueAdded" if (csp := p["issue"]["details"].get("contentSecurityPolicyIssueDetails")) and csp.get("blockedURL"): self.outside(csp["blockedURL"], csp["violatedDirective"])

    def exception(self, d: dict) -> None:
        thrown = d.get("exception") or {}
        what = str(thrown.get("description") or thrown.get("value") or d["text"].removeprefix("Uncaught ").replace("(in promise)", "a promise failed and did not say why")).split("\n")[0][:240]
        if what.endswith("Failed to fetch") and (self.far or self.gone): return       # already told, and better
        for pattern, sentence in self.CLOSED:
            if m := re.search(pattern, what): what = sentence.format(m[1])
        self.broke.append(f"{self.name(d['url'])}, line {d['lineNumber'] + 1}: {what}" if d.get("url", "").startswith("http") else what)

    def missing(self, url: str, status: int = 404) -> None:
        if not _ours(url) or url.endswith("/favicon.ico"): return
        if status == 404: self.gone.append(self.name(url))
        else: self.broke.append(f"{self.name(url)} comes back with error {status}.")

    def outside(self, url: str, by: str) -> None:
        host = urlsplit(url).hostname
        if by.startswith("font") or host in ("fonts.googleapis.com", "fonts.gstatic.com"): self.notes.append(f"The font from {host} does not come along, so another one takes its place. Keep the font file in the folder if it matters.")
        else: self.far.append(url[:160])

    def errors(self) -> list[str]:
        """Causes first, then what came of them."""
        some = lambda names: ", ".join(names[:4]) + (f" and {len(names) - 4} more" if len(names) > 4 else "")
        far, gone = list(dict.fromkeys(self.far)), list(dict.fromkeys(self.gone))
        lost, slash = [n for n in gone if not (self.folder and n.startswith("/"))], [n for n in gone if self.folder and n.startswith("/")]
        out = [f"It needs {some(far)} from the internet, and a finished work has none. Save a copy in the folder and link to that."] if far else []
        if lost: out.append(f"It asks for {some(lost)}, and there is no such file.")
        if slash: out.append(f"It asks for {some(slash)}. An address that begins with a slash leads out of the folder, so leave the slash away.")
        return out + self.broke


# Looks at a picture: is it one colour from edge to edge? And makes the small one.
ENLARGER = """(async b64 => {
  const i = await createImageBitmap(await (await fetch('data:image/jpeg;base64,' + b64)).blob());          // Image.decode() waits for the next frame, and this tab lies behind the other one, where sometimes none ever comes
  const draw = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(i, 0, 0, w, h); return c; };
  const d = draw(i.width, i.height).getContext('2d').getImageData(0, 0, i.width, i.height).data;
  let blank = true; for (let k = 4; k < d.length && blank; k += 4) blank = Math.abs(d[k] - d[0]) + Math.abs(d[k + 1] - d[1]) + Math.abs(d[k + 2] - d[2]) < 24;
  const f = Math.min(1, 480 / i.width);
  return [blank, draw(Math.round(i.width * f), Math.max(1, Math.round(i.height * f))).toDataURL('image/jpeg', .86).split(',')[1]];
})"""
SHAPE = "(r => ({x: r.x, y: r.y, width: Math.max(1, Math.min(innerWidth, r.width)), height: Math.max(1, Math.min(innerHeight, r.height)), scale: 1}))(document.body.getBoundingClientRect())"
WORDS = "[document.title, (document.body ? document.body.innerText : '').slice(0, 8000)]"


def _photograph(url: str, port: int, size: list[int], wait: float, ready: str, fit: bool, folder: bool, slow: float = 1) -> dict:
    end = time.monotonic() + LIMIT * slow - 3
    os.nice(10)
    resource.setrlimit(resource.RLIMIT_DATA, (MEMORY, MEMORY))
    left = lambda most: max(.1, min(most * slow, end - time.monotonic()))
    threading.Thread(target=_forward, args=(port,), daemon=True).start()
    book = Notebook(folder)
    chrome = Chrome(sys.argv[1], book.hear, slow)
    table, page = chrome.tab(), chrome.tab()
    see = lambda js, tab=page, patience=4: chrome.ask("Runtime.evaluate", tab, left(patience), expression=js, returnByValue=True, awaitPromise=tab == table)["result"].get("value")
    for part in ("Page", "Runtime", "Log", "Network", "Audits"): chrome.ask(f"{part}.enable", page)
    chrome.ask("Emulation.setDeviceMetricsOverride", page, width=size[0], height=size[1], deviceScaleFactor=1, mobile=False)
    if trouble := chrome.ask("Page.navigate", page, left(10), url=url).get("errorText"): raise SystemExit(f"The page did not open ({trouble}).")
    title = text = image = small = ""; blank = True
    try:
        chrome.rest(left(9), lambda: book.loaded)
        while ready and not book.errors() and not see(f"!!({ready})") and time.monotonic() < end - 6 * slow: chrome.rest(.1)
        for more in (wait, 2.5):
            chrome.rest(left(more))
            title, text = see(WORDS) or ("", "")
            image = chrome.ask("Page.captureScreenshot", page, left(6), format="jpeg", quality=88, **({"clip": see(SHAPE)} if fit else {}))["data"]
            blank, small = see(f"{ENLARGER}({json.dumps(image)})", table, LIMIT)          # not the page's work but ours: it may take what time is left
            if not blank or time.monotonic() > end - 5 * slow: break
    except TimeoutError:
        busy = os.getloadavg()[0] >= (os.cpu_count() or 1)
        book.broke.append(("The page froze, or the ship's own computer was too busy for it just now. Try once more; if it happens again, look" if busy else "The page froze. Look") + " for a loop without an end, or for something that fills far too much memory.")
    tidy = lambda lines: [line[:400] for line in dict.fromkeys(lines)][:8]
    return {"image": image, "small": small, "title": title, "text": text, "blank": blank, "errors": tidy(book.errors()), "notes": tidy(book.notes)}


if __name__ == "__main__":
    print(json.dumps(_photograph(**json.load(sys.stdin))), flush=True)
    os._exit(0)                         # Chrome need not be asked to leave: the box closes
