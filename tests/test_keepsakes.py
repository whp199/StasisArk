"""A piece from the gallery, kept for good: it lies in the captain's folder and opens there without the ship."""

import subprocess
from types import SimpleNamespace

import pytest

from stasisark import keepsakes, play, snap, web

PAGE = """<!-- by hand --><!DOCTYPE html>
<html lang="en"><title>x</title><script type="importmap">{"imports": {"lib": "./lib/one.js", "all/": "./lib/"}}</script>
<p id="p">nothing</p><script>window.plain = 'plain'</script>
<script type=module src="main.js?v=2"></script><script type="module">import { b } from './lib/b.js'; document.body.dataset.b = b</script></html>"""


@pytest.fixture
def home(tmp_path, monkeypatch): (tmp_path / "home" / "Documents").mkdir(parents=True); monkeypatch.setenv("HOME", str(tmp_path / "home")); return tmp_path / "home"


def put(at, **files):
    for n, t in files.items(): f = at / n.replace("__", "/").replace("_DOT_", "."); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(t)
    return snap.files_in(at)


def piece(tmp_path): return put(tmp_path / "piece", index_DOT_html=PAGE, main_DOT_js="""import { a } from './lib/a.js'; import{one}from"lib"; import * as two from 'all/two.mjs'; import data from './d.json' with { type: 'json' }; export const word = 'Ünï';
const late = await import('./lib/late.js'); let out = 'shut'; try { const r = await fetch('http://127.0.0.1:%d/x', { mode: 'no-cors' }); out = 'OUT' } catch {}
document.querySelector('#p').textContent = [a(), one, two.two, data.n, late.late, plain, new URL('pic.svg', import.meta.url).pathname.split('/').slice(-2).join('/'), out].join(' ')""",
    lib__a_DOT_js="import { word } from '../main.js'; export const a = () => word", lib__b_DOT_js="export const b = 'inline'", lib__one_DOT_js="export const one = 1", lib__two_DOT_mjs="export const two = 2", lib__late_DOT_js="export const late = 'late'", d_DOT_json='{"n": 7}')


def test_a_name_for_the_folder():
    assert keepsakes.label("Three: a/b\\c\n\u202e*?", "Neon") == "Three a b c, by Neon" and keepsakes.label("../..", "") == "Without a name, by somebody"
    assert keepsakes.label("The Fog (Step 4)", "The Glimmer Twins") == "The Fog (Step 4), by The Glimmer Twins" and len(keepsakes.label("月" * 300, "x").encode()) < 255


def test_nothing_is_written_over_and_nothing_twice(home, tmp_path):
    f = put(tmp_path / "p", index_DOT_html="<p>one", art__a_DOT_js="1"); (tmp_path / "p/index.html").chmod(0o755); r = keepsakes.keep(f, "index.html", "page", "Fog", "Neon"); at = home / "Documents/StasisArk keepsakes/Fog, by Neon"
    assert r == {"at": "~/Documents/StasisArk keepsakes/Fog, by Neon", "open": "Open me.html", "again": False} and (at / "index.html").read_text() == "<p>one" and (at / "art/a.js").read_text() == "1" and not (at / "index.html").stat().st_mode & 0o111
    assert (at / "Open me.html").read_text().endswith("<p>one") and "Content-Security-Policy" in (at / "Open me.html").read_text(); (at / "Open me.html").unlink(); assert keepsakes.keep(f, "index.html", "page", "Fog", "Neon")["again"]
    (at / "index.html").write_text("mine now"); r = keepsakes.keep(f, "index.html", "page", "Fog", "Neon"); assert r["at"].endswith("Fog, by Neon (2)") and (at / "index.html").read_text() == "mine now" and keepsakes.keep(f, "index.html", "page", "Fog", "Neon")["again"]
    r = keepsakes.keep(put(tmp_path / "t", poem_DOT_txt="x"), "poem.txt", "text", "Poem", "Neon"); assert r["open"] == "poem.txt" and sorted(p.name for p in (home / r["at"][2:]).iterdir()) == ["poem.txt"] and not list(at.parent.glob(".new*"))


@pytest.mark.parametrize("odd", ["<script>", "<script ", "<!--", "<", "</script ", "a=\"", " ", "<!--a-->", "<script type=module>import '", "\\"])
def test_an_odd_page_holds_nobody_up(tmp_path, odd):
    """While a pattern looks at a page the whole ship waits for it. So it must never begin all over again at every letter."""
    import signal
    def late(*_): raise TimeoutError(f"{odd!r} takes far too long")
    f = put(tmp_path / "p", index_DOT_html=(text := odd * (200_000 // len(odd))), main_DOT_js=text); f["b.html"] = tmp_path / "p/b.html"; f["b.html"].write_text("<script type=module src=main.js></script>"); was = signal.signal(signal.SIGALRM, late); signal.alarm(5)          # it takes a tenth of a second, and minutes with a pattern that does that
    try: assert all(isinstance(keepsakes.alone(f, page), str) for page in ("index.html", "b.html"))
    finally: signal.alarm(0); signal.signal(signal.SIGALRM, was)


def test_scripts_are_found_as_a_browser_finds_them(tmp_path):
    """Not in a comment, not inside another one, and whatever stands around it."""
    f = put(tmp_path / "p", index_DOT_html="""<!-- a --><!-- b --><!DOCTYPE html><script>a = "<!-- <script type=module>"</script><SCRIPT TYPE = 'module' SRC=./main.js data-x="a > b"></SCRIPT ><p>end""", main_DOT_js="export const it = 1"); out = keepsakes.alone(f, "index.html")
    assert out.startswith("<!-- a --><!-- b --><!DOCTYPE html>") and 'a = "<!-- <script type=module>"' in out and "SRC=./main.js" not in out and out.endswith("<p>end") and "ZXhwb3J0IGNvbnN0IGl0ID0gMQ" in out


@pytest.mark.skipif(not play.chrome(), reason="needs Chrome")
def test_it_opens_from_the_bare_file(home, tmp_path):
    """Modules that need each other, an import map, one that comes later, data. And no way out to the network."""
    import http.server
    import threading
    called = []
    class Ear(http.server.BaseHTTPRequestHandler):
        def do_GET(self): called.append(self.path); self.send_response(200); self.end_headers()
        def log_message(self, *a): pass
    ear = http.server.HTTPServer(("127.0.0.1", 0), Ear); threading.Thread(target=ear.serve_forever, daemon=True).start()
    try:
        files = piece(tmp_path); files["main.js"].write_text(files["main.js"].read_text() % ear.server_port); r = keepsakes.keep(files, "index.html", "page", "Mods", "Neon"); at = home / r["at"][2:]
        def dom(f): return subprocess.run([play.chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp_path / 'chrome'}", "--virtual-time-budget=4000", "--dump-dom", (at / f).as_uri()], capture_output=True, text=True, timeout=60).stdout
        said = dom("Open me.html"); assert "Ünï 1 2 7 late plain Mods%2C%20by%20Neon/pic.svg shut</p>" in said and 'data-b="inline"' in said and 'lang="en"' in said and not called
        assert ">nothing</p>" in dom("index.html"), "if this ever opens by itself, Open me.html is not needed any more"
    finally: ear.shutdown(); ear.server_close()


async def test_the_button(home, tmp_path):
    put(tmp_path / "works/3", a_DOT_py="1"); W = {3: {"wrapped": False, "entry": "a.py", "kind": "program", "title": "Ants", "who": "neon"}, 4: {"wrapped": True}}
    ark = SimpleNamespace(works=SimpleNamespace(get=W.get), paths=SimpleNamespace(works=tmp_path / "works"), name_of=lambda who: "Neon"); assert (await web.keep(ark, 3))["at"].endswith("/Ants, by Neon")
    for no in (4, 5):
        with pytest.raises(web.No): await web.keep(ark, no)
    (home / "Documents/StasisArk keepsakes").rename(home / "x"); (home / "Documents/StasisArk keepsakes").write_text("in the way")
    with pytest.raises(web.No, match="could not be written"): await web.keep(ark, 3)
