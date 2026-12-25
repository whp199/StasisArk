"""The darkroom and the gallery's own origin. The pictures here are taken by a real Chrome in a real box."""

import asyncio
import json
import os
import shutil
import socket
import struct
import subprocess
import sys

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from stasisark import snap
from stasisark.snap import SnapError

darkroom = pytest.mark.skipif(not (shutil.which("bwrap") and any(map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser")))), reason="needs bubblewrap and Chrome")


def put(folder, page="", **others):
    """A folder with an index.html and what else it needs. `main_js` is main.js."""
    for name, text in {"index_html": page, **others}.items():
        f = folder / name.replace("_", ".")
        f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text)
    return folder


def size_of(jpeg: bytes) -> tuple[int, int]:
    assert jpeg[:3] == b"\xff\xd8\xff"
    at = 2
    while jpeg[at + 1] not in (0xC0, 0xC1, 0xC2): at += 2 + struct.unpack(">H", jpeg[at + 2:at + 4])[0]
    h, w = struct.unpack(">HH", jpeg[at + 5:at + 9])
    return w, h


# ---- pictures --------------------------------------------------------------------

@darkroom
async def test_a_page_that_uses_what_a_page_may_use(tmp_path):
    put(tmp_path, """<!doctype html><meta charset="utf-8"><title>Tide</title><h1 id="h">…</h1><canvas id="c"></canvas><script type="module">
        import { word } from './word.js';
        const { n } = await (await fetch('data.json')).json(), gl = c.getContext('webgl2');
        const w = new Worker(URL.createObjectURL(new Blob(['postMessage(6 * 7)']))), m = await new Promise(ok => w.onmessage = e => ok(e.data));
        h.textContent = [word, n, m, !!gl, origin].join(' '); window.done = true;</script>""", word_js="export const word = 'surf';", data_json='{"n": 3}')
    s = await snap.snap(tmp_path, "index.html", ready="window.done", wait=.1)
    assert (s.title, s.text.strip(), s.errors, s.notes, s.blank) == ("Tide", "surf 3 42 true null", [], [], False)
    assert size_of(s.image) == (1280, 800) and size_of(s.small) == (480, 300)


@darkroom
async def test_what_is_wrong_is_said_so_that_it_can_be_put_right(tmp_path):
    bad = put(tmp_path / "bad", """<!doctype html><title>x</title><h1>Hm</h1><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">
        <script src="https://cdn.example.org/three.min.js"></script><img src="cat one.png"><script src="/main.js"></script>
        <script>alert('hi'); console.error('low on tea')</script><script>new THREE.Scene()</script><script>localStorage.setItem('a', 1)</script>""", main_js="")
    empty = put(tmp_path / "empty", "<!doctype html><title>Nothing</title>")
    stuck = put(tmp_path / "stuck", "<!doctype html><title>Stuck</title><h1>S</h1><script>setTimeout(() => { while (true); }, 50)</script>")
    gone = put(tmp_path / "gone", "<!doctype html><h1>Bye</h1><script>location = 'https://example.org/away'</script>")
    s, blank, frozen, away = await asyncio.gather(*(snap.snap(f, "index.html", wait=.2) for f in (bad, empty, stuck, gone)))
    said = "\n".join(s.errors)
    assert "https://cdn.example.org/three.min.js from the internet" in said and "asks for cat one.png, and there is no such file" in said
    assert "/main.js. An address that begins with a slash" in said and "index.html, line 3: ReferenceError: THREE is not defined" in said
    assert "localStorage is closed" in said and "googleapis" not in said
    assert any("fonts.googleapis.com" in n for n in s.notes) and any("alert() does nothing" in n for n in s.notes) and any("low on tea" in n for n in s.notes)
    assert blank.blank and not blank.errors and not s.blank
    assert ["froze" in e for e in frozen.errors] == [True]
    assert "https://example.org/away" in away.errors[0]


@darkroom
async def test_a_picture_is_cut_to_what_there_is(tmp_path):
    put(tmp_path, "<!doctype html><body style='margin: 0; width: 300px; height: 200px; background: teal'><script>setTimeout(() => { document.body.append('ready'); go = 1 }, 600)</script>")
    s = await snap.snap(tmp_path, "index.html", wait=0, ready="window.go", fit=True)
    assert size_of(s.image) == size_of(s.small) == (300, 200) and s.text == "ready"


@darkroom
async def test_a_page_of_the_ships_own_server():
    async def deck(r): return web.Response(text=f"<title>{r.host}</title><h1>Deck</h1><script>fetch('/api').then(r => r.text()).then(t => document.body.append(t)).then(() => window.done = true)</script>", content_type="text/html")
    async def api(r): return web.Response(text="all quiet")
    async def leak(r): return web.Response(status=500, text="water in the engine room")
    app = web.Application(); app.router.add_get("/deck", deck); app.router.add_get("/api", api); app.router.add_get("/leak", leak)
    async with TestServer(app) as srv:
        url = str(srv.make_url("/deck"))
        s = await snap.snap_url(url, size=(640, 400), ready="window.done", wait=.1)
        assert s.title == f"127.0.0.1:{srv.port}" and "all quiet" in s.text and not s.errors and size_of(s.image) == (640, 400)
        s = await snap.snap_url(url.replace("deck", "leak"), ready="window.done", wait=0)
        assert s.errors == ["/leak comes back with error 500."] and "water" in s.text       # and it does not wait for what will never come
    with pytest.raises(SnapError, match="did not open"): await snap.snap_url(url)
    for elsewhere in ("https://example.org/", "http://192.168.1.1/", "file:///etc/passwd"):
        with pytest.raises(SnapError, match="own pages"): await snap.snap_url(elsewhere)


@darkroom
async def test_the_box_knows_nothing_and_reaches_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "not for the darkroom")
    look = """import json, os, socket
def reach(*a):
    try: socket.create_connection(a, 1).close(); return 'reached'
    except OSError as e: return type(e).__name__
print(json.dumps({'root': sorted(os.listdir('/')), 'env': sorted(os.environ), 'etc': sorted(os.listdir('/etc')), 'net': [n for _, n in socket.if_nameindex()], 'host': socket.gethostname(),
    'mine': reach('127.0.0.1', %d), 'far': reach('1.1.1.1', 443), 'write': [d for d in ('/usr', '/door', '/snap.py') if os.access(d, os.W_OK)], 'one': open('/proc/1/environ').read()}))"""
    with socket.create_server(("127.0.0.1", 0)) as ours:
        argv = snap._box(str(tmp_path))
        out = subprocess.run([*argv[:argv.index("-I")], "-I", "-c", look % ours.getsockname()[1]], env={}, capture_output=True, text=True, timeout=10)
    r = json.loads(out.stdout)
    assert not {"home", "root", "run", "mnt", "srv"} & set(r["root"]) and "SOME_API_KEY" not in r["env"] and r["one"] == ""
    assert not {"passwd", "machine-id", "hostname", "resolv.conf"} & set(r["etc"]) and r["net"] == ["lo"] and r["host"] == "darkroom"
    assert "reached" not in (r["mine"], r["far"]) and r["write"] == []


@darkroom
async def test_nothing_is_left_when_somebody_changes_her_mind(tmp_path, monkeypatch):
    boxes, real = [], asyncio.create_subprocess_exec
    async def watched(*a, **k): boxes.append(p := await real(*a, **k)); return p
    monkeypatch.setattr(snap.asyncio, "create_subprocess_exec", watched)
    task = asyncio.create_task(snap.snap(put(tmp_path, "<h1>hi</h1>"), "index.html", wait=9))
    def family(pid):
        try: kids = open(f"/proc/{pid}/task/{pid}/children").read().split()
        except OSError: kids = []
        return [pid] + [g for k in kids for g in family(int(k))]
    for _ in range(50):
        await asyncio.sleep(.1)
        if boxes and len(alive := family(boxes[0].pid)) > 6: break
    assert len(alive) > 6
    task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    for _ in range(20):
        if not (left := [p for p in alive if os.path.exists(f"/proc/{p}")]): break
        await asyncio.sleep(.1)
    assert left == []


# ---- the shelf ---------------------------------------------------------------------

@pytest.fixture
async def shelf(tmp_path):
    work = put(tmp_path / "work", "<h1>hi</h1>", notes="plain words", main_js="1"); put(work / "sub", "sub")
    (work / "odd näme & more?.txt").write_text("odd"); (work / "blob").write_bytes(b"\0\1\2\xff"); (work / "song.ogg").write_bytes(bytes(1000)); (work / ".hidden").write_text("no")
    (tmp_path / "secret.txt").write_text("not for you"); (work / "link.txt").symlink_to(tmp_path / "secret.txt"); (work / "sub" / "up").symlink_to(tmp_path)
    app = snap.shelf(lambda n, who: ("index.html", snap.files_in(work)) if n == 3 else None)
    async with TestClient(TestServer(app)) as c: yield c


async def test_a_work_is_served_as_it_is(shelf):
    r = await shelf.get("/3/")
    assert r.status == 200 and r.headers["Content-Type"] == "text/html; charset=utf-8" and await r.text() == "<h1>hi</h1>"
    h = r.headers
    assert h["Content-Security-Policy"].startswith("sandbox allow-scripts allow-pointer-lock; default-src 'self'") and "allow-same-origin" not in h["Content-Security-Policy"]
    assert h["X-Content-Type-Options"] == "nosniff" and h["Referrer-Policy"] == "no-referrer" and "Set-Cookie" not in h and "Python" not in h["Server"]
    base = r.url.path.removesuffix("index.html")
    for name, kind in {"main.js": "text/javascript; charset=utf-8", "notes": "text/plain; charset=utf-8", "blob": "application/octet-stream", "song.ogg": "audio/ogg", "odd%20n%C3%A4me%20&%20more%3F.txt": "text/plain; charset=utf-8", "sub/": "text/html; charset=utf-8"}.items():
        assert (r := await shelf.get(base + name)).status == 200 and r.headers["Content-Type"] == kind, name
    r = await shelf.get(base + "song.ogg", headers={"Range": "bytes=100-199"})
    assert r.status == 206 and len(await r.read()) == 100                     # so that a song can be wound forward


async def test_the_shelf_gives_away_nothing_else(shelf):
    async def ask(path, method="GET", host="127.0.0.1:8168"):
        """To the letter: a proper client would tidy these up first."""
        r, w = await asyncio.open_connection("127.0.0.1", shelf.port)
        w.write(f"{method} {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode())
        try: return (whole := (await r.read()).decode()), int(whole.split()[1])
        finally: w.close()
    base = (await shelf.get("/3/")).url.path.removesuffix("index.html")
    for name in (".hidden", "link.txt", "sub/up/secret.txt", "sub", "nothing.html", "../secret.txt", "..%2fsecret.txt", "%2e%2e/%2e%2e/etc/passwd", "sub/../../secret.txt", "//etc/passwd", "%2fetc%2fpasswd", "index.html%00.txt"):
        whole, status = await ask(base + name)
        assert status == 404 and "not for you" not in whole and "root:" not in whole, name
    for path in ("/", "/4/", "/4", "/3.0123456789abcdef0123/index.html", "/index.html", "/99999999999/"):
        whole, status = await ask(path)
        assert status == 404 and "Content-Security-Policy: sandbox" in whole, path
    for method in ("POST", "PUT", "DELETE", "HEAD", "OPTIONS"): assert (await ask("/3/", method))[1] == 405, method
    for host in ("evil.example", "evil.example:8168", "127.0.0.1.evil.example", "[::1", "0", ""): assert (await ask("/3/", host=host))[1] == 421, host
    for host in ("127.0.0.1:8168", "localhost:8168", "[::1]:8168"): assert (await ask("/3/", host=host))[1] == 302, host


async def test_another_site_may_show_a_work_but_not_read_it(shelf):
    prying = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "no-cors"}
    assert (await shelf.get("/3/main.js", headers=prying)).status == 404
    r = await shelf.get("/3/", headers={"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate"}, allow_redirects=False)
    assert r.status == 302 and "Access-Control-Allow-Origin" not in r.headers
    key = r.headers["Location"].split("/")[1]
    assert (await shelf.get(f"/{key}/main.js", headers=prying)).headers["Access-Control-Allow-Origin"] == "*"      # its own modules come this way


def test_a_busy_computer_gets_more_time(monkeypatch):
    for load, slow in ((0, 1), (1, 1), (2, 2), (9, 2.5)):
        monkeypatch.setattr(snap.os, "getloadavg", lambda: (load * (os.cpu_count() or 1), 0, 0)); assert snap._slow() == slow
