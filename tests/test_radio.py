"""The radio: one stream, many ears, and nothing running when nobody listens."""

import asyncio
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from stasisark import radio as R
from stasisark.radio_engine import GENRES, MIXES, MOODS
from stasisark.tools import Oops

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
KITS = {"stasiskit": Path("~/bin/StasisKit").expanduser(), "junglekit": Path("~/bin/ai/JungleKit").expanduser()}

# Speaks the same language as the real engine and plays one note, higher for higher numbers.
ORGAN = """import json, math, struct, sys, threading
station, folder, style, seed = sys.argv[1:5]
if style == "rain": sys.exit("no strings on the violin")
part = 1
def tell(): print(json.dumps({"title": f"{style}, part {part}"}), file=sys.stderr, flush=True)
def listen():
    global part
    for _ in sys.stdin: part += 1; tell()
tell(); threading.Thread(target=listen, daemon=True).start()
note = b"".join(struct.pack("<hh", *[int(9000 * math.sin(math.tau * i * (10 + int(seed)) / 1600))] * 2) for i in range(1600))
for i in range(10**9 if style != "stars" else 90): sys.stdout.buffer.write(note)
if style == "stars": sys.exit("the organ is out of breath")
"""


@pytest.fixture
async def radio(ark, tmp_path, monkeypatch):
    for kit in KITS: (tmp_path / kit / "audio").mkdir(parents=True); (tmp_path / kit / "audio" / "engine.py").touch()
    (tmp_path / "organ.py").write_text(ORGAN)
    ark.config.values["radio"] = {kit: str(tmp_path) for kit in KITS}
    monkeypatch.setattr(R, "ENGINE", tmp_path / "organ.py"); monkeypatch.setattr(R, "LAG", .1)
    r = R.Radio(ark); r._python = sys.executable
    yield r
    await r.tune(None)
    assert running(tmp_path) == []


@pytest.fixture
async def url(radio):
    app = web.Application(); app.router.add_get("/radio", radio.stream)
    async with TestServer(app) as srv:
        yield str(srv.make_url("/radio"))
        await radio.tune(None)                                                # or the server would wait a minute for its last listener


def running(folder) -> list[str]:
    """Engines and encoders of this test that are still alive."""
    out = []
    for p in Path("/proc").iterdir():
        if p.name.isdigit():
            try: args = (p / "cmdline").read_bytes().split(b"\0"); env = (p / "environ").read_bytes()
            except OSError: continue
            if str(folder).encode() in env and (b"-P" in args or b"libmp3lame" in args): out.append(p.name)
    return out


async def until(it_is_so, limit=6.0):
    """Waits for something, and no longer than it takes."""
    end = time.monotonic() + limit
    while not it_is_so():
        assert time.monotonic() < end, "it never came"
        await asyncio.sleep(.03)


class Ear:
    """A window with the radio on."""
    def __init__(self, url): self.url, self.heard, self.begin, self.over, self.task = url, b"", 0.0, False, asyncio.create_task(self.listen())
    async def listen(self):
        async with aiohttp.ClientSession() as s, s.get(self.url) as r:
            self.status, self.kind = r.status, r.headers["Content-Type"]
            async for b in r.content.iter_any(): self.begin = self.begin or time.monotonic(); self.heard += b
        self.over = True
    @property
    def seconds(self): return len(self.heard) / 24000
    async def leave(self):
        self.task.cancel()
        await asyncio.gather(self.task, return_exceptions=True)


def loudness(mp3: bytes, a: float, b: float) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "mp3", "-i", "pipe:0", "-af", f"atrim={a}:{b},volumedetect", "-f", "null", "-"], input=mp3, capture_output=True)
    said = r.stderr.decode(); assert not re.search("(?i)invalid|error", said), said
    return float(re.search(r"mean_volume: (\S+)", said)[1])


def events(ark): return [{k: v for k, v in e.data.items() if k in ("on", "station", "style", "seed", "title")} for e in ark.store.events(types=["radio"])]


async def test_everybody_hears_the_same_a_little_ahead_of_time(radio, url, ark, tmp_path):
    now = await radio.tune("stasiskit", style="deep", seed=5, by="gemma")
    assert {k: now[k] for k in ("station", "name", "style", "seed", "title", "playing")} == {"station": "stasiskit", "name": "StasisKit", "style": "deep", "seed": 5, "title": "deep, part 1", "playing": True}
    a = Ear(url); await until(lambda: a.seconds > 2.8); b = Ear(url); await until(lambda: b.seconds > 2.8)
    for ear in (a, b):
        assert (ear.status, ear.kind) == (200, "audio/mpeg") and 1.3 < ear.seconds - (time.monotonic() - ear.begin) < 2.5       # two seconds in hand, and no more
        assert {ear.heard[i:i + 2] for i in range(0, len(ear.heard) // 576 * 576, 576)} == {b"\xff\xfb"}
    assert b.heard[:40000] in a.heard and len(running(tmp_path)) == 2
    await b.leave(); await until(lambda: len(radio._ears) == 1); assert not a.over


async def test_a_new_set_follows_in_the_same_stream(radio, url, ark, tmp_path):
    await radio.tune("stasiskit", style="deep", seed=1)
    ear = Ear(url); await until(lambda: ear.seconds > 1.8); before, played = running(tmp_path), ear.seconds
    await radio.tune("junglekit", style="some liquid drum and bass, rave please", seed=60, by="captain")
    assert radio.now["style"] == "liquid rave" and radio.now["about"] == GENRES["liquid"]
    await until(lambda: ear.seconds > played + 1.8)
    assert not ear.over and not set(before) & set(running(tmp_path)) and len(running(tmp_path)) == 2
    assert await radio.next() is radio.now; await until(lambda: radio.now["title"] == "liquid rave, part 2")
    await radio.tune(None, by="gemma"); await asyncio.wait_for(ear.task, 3)
    assert ear.over and radio.now is None and running(tmp_path) == []
    whole, end = ear.heard, ear.seconds
    assert loudness(whole, .2, played) > -20 and loudness(whole, end - .1, end) < -45 < -20 < loudness(whole, end - 1.2, end - .8)       # it fades out and does not break off
    assert events(ark) == [{"on": True, "station": "stasiskit", "style": "deep", "seed": 1, "title": "deep, part 1"}, {"on": True, "station": "junglekit", "style": "liquid rave", "seed": 60, "title": "liquid rave, part 1"}, {"on": False}]


async def test_nothing_plays_for_nobody(radio, url, tmp_path, monkeypatch):
    monkeypatch.setattr(R, "ALONE", .3)
    await radio.tune("stasiskit", style="deep", seed=7); assert len(running(tmp_path)) == 2
    await until(lambda: not running(tmp_path)); assert radio.now["playing"] is False and radio.now["style"] == "deep"
    ear = Ear(url); await until(lambda: ear.seconds > 1.5)
    assert radio.now["playing"] and radio.now["seed"] == 7                                            # a chosen number stays
    await ear.leave(); await until(lambda: not running(tmp_path))
    await radio.tune("stasiskit", style="deep"); first = radio.now["seed"]; await until(lambda: not running(tmp_path))
    ear = Ear(url); await until(lambda: ear.seconds > 0); assert radio.now["seed"] != first; await ear.leave()       # and otherwise it is another evening


async def test_trouble_is_told(radio, url, ark, tmp_path):
    with pytest.raises(Oops, match="StasisKit does not play. no strings on the violin"): await radio.tune("stasiskit", style="rain")
    assert radio.now is None and running(tmp_path) == []
    await radio.tune("stasiskit", style="stars"); ear = Ear(url)                                      # three seconds, then it falls silent by itself
    await until(lambda: ear.over); assert radio.now is None and events(ark)[-1] == {"on": False}
    assert ark.store.events(types=["ship"])[-1].data["text"] == "The radio stopped by itself. StasisKit said: the organ is out of breath"
    async with aiohttp.ClientSession() as s, s.get(url) as r: assert r.status == 503 and await r.text() == "The radio is off."


async def test_an_engine_that_stands_still_is_let_go(radio, url, ark, monkeypatch):
    """It has not ended, it only makes no sound any more. Turning the dial helps, and if nobody does, the captain is told."""
    monkeypatch.setattr(R, "STUCK", 1); await radio.tune("stasiskit", style="deep", seed=1); ear = Ear(url); await until(lambda: ear.seconds > 1)
    os.killpg(radio._deck.engine.pid, signal.SIGSTOP); await radio.tune("junglekit", style="liquid", seed=60); quiet = ear.seconds; await until(lambda: ear.seconds > quiet + 4, 12); assert radio.now["name"] == "JungleKit"
    os.killpg(radio._deck.engine.pid, signal.SIGSTOP); await until(lambda: not radio.now, 8); assert "JungleKit said: nothing, and it stood still" in ark.store.events(types=["ship"])[-1].data["text"]; await ear.leave()


async def test_who_cannot_keep_up_is_let_go(radio, url):
    await radio.tune("stasiskit", style="deep"); ear = Ear(url); slow = asyncio.Queue(3); radio._ears.add(slow)
    await until(lambda: slow not in radio._ears); had = ear.seconds
    assert slow.get_nowait() is None and slow.empty()
    await until(lambda: ear.seconds > had + .3); assert not ear.over                                  # and nobody else notices


async def test_the_dial(ark, tmp_path):
    ark.config.values["radio"] = {"stasiskit": str(tmp_path / "gone")}
    r = R.Radio(ark); s = r.stations["stasiskit"]
    assert not s.ok and "ark.toml" in s.why and set(r.stations) == {"stasiskit", "junglekit", "musicbox"}
    with pytest.raises(Oops, match="is not in"): await r.tune("stasiskit")
    with pytest.raises(Oops, match="junglekit, musicbox and stasiskit"): await r.tune("radio one")
    with pytest.raises(Oops, match="off"): await r.next()
    assert await r.tune(None) is None and events(ark) == []
    assert s.style("the RAIN one") == "rain" and s.style(None) in MIXES
    j = r.stations["junglekit"]
    assert j.style("halftime") == "halftime focus" and j.style("rave").endswith(" rave") and {*j.styles} == {*GENRES, *MOODS}
    with pytest.raises(Oops, match="does not know \"polka\". It knows atmospheric, liquid"): j.style("polka")


@pytest.mark.parametrize("kit, style, facts", [("stasiskit", "stars", {"title": "Forward Viewport"}), ("junglekit", "drumfunk rave", {"title", "key", "bpm", "section", "coming"})])
def test_a_set_is_a_number(kit, style, facts, tmp_path, ark):
    """The real engines: the same number gives the same music to the last bit, and nothing is written outside the ship."""
    if not KITS[kit].is_dir(): pytest.skip("not on this computer")
    python = next((p for p in (sys.executable, shutil.which("python3")) if p and subprocess.run([p, "-c", "import numpy"], capture_output=True).returncode == 0), None)
    if not python: pytest.skip("needs a Python with NumPy")
    def play(seed, seconds=6):
        p = subprocess.Popen([python, "-P", str(Path(R.__file__).with_name("radio_engine.py")), kit, str(KITS[kit]), style, str(seed)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=R.Radio(ark)._env())
        sound = p.stdout.read(192_000 * seconds); p.stdout.close(); p.stdin.close()
        said = p.stderr.read().decode(); assert p.wait(5) == 0, said
        return hashlib.sha256(sound).hexdigest(), max(sound), json.loads(said.splitlines()[0])
    with ThreadPoolExecutor() as pool: (a, loud, said), (b, _, _), (c, _, _) = pool.map(play, (11, 11, 12))
    assert a == b != c and loud > 0 and (said == facts or set(said) == facts)


@pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="takes ten seconds: ARK_LIVE=1")
async def test_a_window_that_only_holds_on_does_not_count(radio, url, tmp_path, monkeypatch):
    """The system has buffers of its own. They must not keep the music going for a page that has stopped reading."""
    monkeypatch.setattr(R, "PATIENCE", 0); monkeypatch.setattr(R, "ALONE", .5)
    await radio.tune("stasiskit", style="deep"); ear = Ear(url)
    with socket.socket() as deaf:
        deaf.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096); deaf.connect(("127.0.0.1", int(url.split(":")[2].split("/")[0]))); deaf.sendall(b"GET /radio HTTP/1.1\r\nHost: x\r\n\r\n")
        await until(lambda: len(radio._ears) == 2); await until(lambda: len(radio._ears) == 1, 20)
        assert not ear.over; await ear.leave(); await until(lambda: not running(tmp_path))


@pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="ten seconds of the real music in a real Chrome: ARK_LIVE=1")
async def test_chrome_plays_it_without_an_end(ark):
    from stasisark import snap
    page = """<!doctype html><audio id="a" src="/radio"></audio><script>const log = [], t0 = performance.now(); a.onwaiting = a.onended = a.onerror = e => log.push(e.type + ' at ' + a.currentTime);
        a.onplaying = () => window.began ??= performance.now() - t0; a.play(); setInterval(() => document.title = JSON.stringify({at: a.currentTime, t: (performance.now() - t0) / 1000, began, log, duration: String(a.duration)}), 50)</script>"""
    r = R.Radio(ark)
    async def index(q): return web.Response(text=page, content_type="text/html")
    app = web.Application(); app.router.add_get("/", index); app.router.add_get("/radio", r.stream)
    async with TestServer(app) as srv:
        await r.tune("stasiskit", style="garden"); await asyncio.sleep(1)
        shot = asyncio.create_task(snap.snap_url(str(srv.make_url("/")), wait=10)); await asyncio.sleep(3)
        await r.tune("junglekit", style="liquid cruise", seed=7)
        got = json.loads((await shot).title)
        await r.tune(None)
    print(got)
    assert got["duration"] == "Infinity" and got["began"] < 800 and got["at"] > got["t"] - 1 > 8 and [x for x in got["log"] if not x.endswith(" at 0")] == []
