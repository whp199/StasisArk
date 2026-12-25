"""The gallery: hanging, wrapping, looking, signing, and what a browser gets to see."""

import asyncio
import math
import shutil
import struct
import time
import wave
import zlib

import pytest
from aiohttp.test_utils import TestClient, TestServer

from stasisark import snap, words
from stasisark.tools import Oops
from stasisark.works import Works

darkroom = pytest.mark.skipif(not (shutil.which("bwrap") and any(map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser")))), reason="needs bubblewrap and Chrome")
MOON = "<!doctype html><meta charset='utf-8'><title>Moon</title><body style='background: #113'><h1 style='color: #ffd'>The moon is a frog</h1><script src='moon.js'></script>"


class Desk:
    """Her computer, as far as the gallery cares: a folder that things are copied out of."""
    def __init__(self, home): self.home = home
    async def take_out(self, path, dest, *, limit=64 << 20, whole=True):
        src = self.home / path.removeprefix("~/")
        if not src.exists(): raise FileNotFoundError(path)
        files = [src] if src.is_file() else [p for p in src.rglob("*") if p.is_file() and not p.name.startswith(".")]
        if sum(f.stat().st_size for f in files) > limit: raise OSError("That is too much to carry: more than 64 MB. Leave out what is not needed.")
        for f in files:
            to = dest / (f.name if src.is_file() else f.relative_to(src)); to.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, to)
        return [f.name for f in files]


@pytest.fixture
def gallery(ark):
    ark.name_of = lambda who: "Captain" if who == "captain" else ark.seats[who].name
    ark.computers = {s.id: Desk(s.home) for s in ark.seats.values()}
    ark.works = Works(ark)
    return ark


@pytest.fixture
def quick(monkeypatch):
    """No Chrome where only the paperwork matters."""
    shots = []
    async def snap_(folder, entry, **how):
        shots.append((entry, sorted(snap.files_in(folder)), (folder / entry).read_text()))
        return snap.Snap(b"\xff\xd8\xffbig", "A sound, 3 seconds long.", [], False, b"\xff\xd8\xffsmall", "The moon is a frog", ["The font stays behind."])
    monkeypatch.setattr(snap, "snap", snap_)
    return shots


def desk(ark, who, name, **files):
    folder = ark.seats[who].home / name; folder.mkdir(parents=True, exist_ok=True)
    for n, data in files.items(): (folder / n.replace("_", ".")).write_bytes(data.encode() if isinstance(data, str) else data)
    return f"~/{name}"


def project(ark, owner, *others):
    id = ark.store.insert("projects", slug="p", title="Winter windows", about="", owner=owner, status="open", created=1, updated=1)
    for who in (owner, *others): ark.store.insert("members", project=id, who=who)
    return id


def png(w=24, h=16):
    rows = b"".join(b"\0" + b"".join(bytes((x * 10, y * 15, 120)) for x in range(w)) for y in range(h))
    part = lambda kind, d: struct.pack(">I", len(d)) + kind + d + struct.pack(">I", zlib.crc32(kind + d))
    return b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b"")


def told(ark): return [(e.type, e.who, e.data) for e in ark.store.events(types=["work", "guest"])]


# ---- hanging ------------------------------------------------------------------------

@darkroom
async def test_a_finished_page_hangs_as_it_was(gallery):
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]
    path = desk(ark, "gemma", "moon", index_html=MOON, moon_js="document.body.append('quak')", _secret="draft")
    r = await w.hang(g, path, "  The Moon\nIs a Frog ", "For whoever is awake.")
    assert (r["id"], r["who"], r["title"], r["kind"], r["entry"], r["wrapped"], r["remarks"]) == (1, "gemma", "The Moon Is a Frog", "page", "index.html", False, [])
    assert told(ark) == [("work", "gemma", {"id": 1, "title": "The Moon Is a Frog", "kind": "page"})]
    (g.home / "moon" / "index.html").write_text("changed my mind")
    home = ark.paths.works / "1"
    assert sorted(p.name for p in home.iterdir()) == ["index.html", "moon.js"] and (home / "index.html").read_text() == MOON and (home / "index.html").stat().st_mode & 0o222 == 0
    assert not list(ark.paths.works.glob(".new-*"))
    seen = await w.look(1, "claude")
    assert "The moon is a frog" in seen.text and "quak" in seen.text and "For whoever is awake." in seen.text and "sign_guestbook 1" in seen.text
    assert seen.images[0].mime == "image/jpeg" and seen.images[0].data[:3] == b"\xff\xd8\xff" and w.thumb(1).read_bytes()[:3] == b"\xff\xd8\xff"
    for f in (ark.paths.cache / "works").iterdir(): f.unlink()                # caches may be thrown away at any time
    assert w.thumb(1) is None and (await w.look(1, "claude")).images and w.thumb(1)


@darkroom
async def test_what_does_not_open_is_not_hung(gallery):
    ark, w = gallery, gallery.works
    path = desk(ark, "gemma", "cube", index_html="<!doctype html><script src='https://cdn.example.org/three.js'></script><script src='cube.js'></script><h1>Cube</h1><script>\nnew THREE.Scene()</script>")
    empty = desk(ark, "qwen", "void", index_html="<!doctype html><title>void</title>")
    async def refusal(who, p):
        for _ in range(3):
            with pytest.raises(Oops) as e: await w.hang(ark.seats[who], p, "x")
            if "froze" not in str(e.value): break                              # on a very busy machine a page can miss its time
        return str(e.value)
    a, b = await asyncio.gather(refusal("gemma", path), refusal("qwen", empty))
    assert all(s in a for s in ("not hung yet", "https://cdn.example.org/three.js", "cube.js, and there is no such file", "index.html, line 2: ReferenceError: THREE", "hang the folder"))
    assert "stays empty" in b
    assert told(ark) == [] and w.list() == [] and [p.name for p in ark.paths.works.iterdir()] == []


@darkroom
async def test_pictures_sounds_and_texts_hang_too(gallery):
    ark, w, q = gallery, gallery.works, gallery.seats["qwen"]
    with wave.open(str(q.home / "tide.wav"), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000)
        f.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 9) * math.sin(i / 8000))) for i in range(8000 * 3)))
    (q.home / "tiny.png").write_bytes(png()); (q.home / "poem").write_text("Snow on the dome.\n<b>Nobody shovels it.</b>\n"); (q.home / "dice.py").write_text("print(4)  # chosen by fair dice roll\n")
    (q.home / "broken.png").write_bytes(b"\x89PNG and then nothing"); (q.home / "x.zip").write_bytes(b"PK\3\4\0\0\0")
    sound, picture, poem, program = [await w.hang(q, f"~/{n}", n) for n in ("tide.wav", "tiny.png", "poem", "dice.py")]
    assert [x["kind"] for x in (sound, picture, poem, program)] == ["sound", "picture", "text", "program"] and all(w.thumb(x["id"]) for x in (sound, picture, poem, program))
    s = await w.look(sound["id"], "gemma"); assert "A sound, 3 seconds long." in s.text and "cannot hear it" in s.text and s.images
    s = await w.look(poem["id"], "gemma"); assert "<b>Nobody shovels it.</b>" in s.text and not s.images
    assert w.get(program["id"])["text"].startswith("print(4)")
    async with TestClient(TestServer(w.app())) as c:                          # the captain gets them on an easel, with a player where there is something to play
        for n, name, tag in ((1, "tide.wav", "<audio controls"), (2, "tiny.png", "<img")):
            r = await c.get(f"/{n}/"); page = await r.text()
            assert tag in page and f'src="{name}"' in page and "sandbox" in r.headers["Content-Security-Policy"]
            assert (await (await c.get(r.url.path.replace("easel.html", name))).read()) == (q.home / name).read_bytes() and w.get(n)["files"] == [name]
        assert (await (await c.get("/3/")).text()).startswith("Snow on the dome.")
    with pytest.raises(Oops, match="cannot open that picture"): await w.hang(q, "~/broken.png", "x")
    with pytest.raises(Oops, match="The gallery takes a page"): await w.hang(q, "~/x.zip", "x")


async def test_a_refusal_says_what_to_do(gallery, quick):
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]
    async def refusal(path="~/ok", title="t", **more):
        with pytest.raises(Oops) as e: await w.hang(g, path, title, **more)
        return str(e.value)
    desk(ark, "gemma", "ok", index_html=MOON); desk(ark, "gemma", "two", a_html="a", b_html="b"); desk(ark, "gemma", "none"); desk(ark, "gemma", "many", **{f"f{i}": "x" for i in range(1001)})
    with open(g.home / "big.wav", "wb") as f: f.truncate(65 << 20)
    assert "name" in await refusal(title=" ")
    assert await refusal("~/nowhere") == "There is nothing at ~/nowhere."
    assert "a.html and b.html" in await refusal("~/two") and "There is nothing in" in await refusal("~/none") and "1001 files" in await refusal("~/many")
    assert await refusal("~/big.wav") == "That is too much to carry: more than 64 MB. Leave out what is not needed."
    p = project(ark, "claude")
    assert "no project 99" in await refusal(project=99) and "not part of \"Winter windows\"" in await refusal(project=p)
    assert "Until when?" in await refusal(sealed="soonish") and "already passed" in await refusal(sealed="2020-01-01") and "wrapping paper" in await refusal(sealed="2099-01-01")
    assert "Together with whom?" in await refusal(sealed="together")
    assert told(ark) == [] and [x.name for x in ark.paths.works.iterdir()] == []


async def test_a_darkroom_out_of_order(gallery, monkeypatch):
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]
    async def dark(*a, **k): raise snap.SnapError("The darkroom needs Google Chrome or Chromium, and there is none on this computer.")
    monkeypatch.setattr(snap, "snap", dark)
    desk(ark, "gemma", "ok", index_html=MOON); (g.home / "poem.txt").write_text("still here")
    with pytest.raises(Oops, match="Nobody can check.*needs Google Chrome.*Tell the captain"): await w.hang(g, "~/ok", "t")
    r = await w.hang(g, "~/poem.txt", "Poem")                                 # a text needs no darkroom to be read
    assert r["thumb"] is None and "still here" in (await w.look(r["id"], "claude")).text


async def test_old_frames_are_never_painted_over(gallery, quick):
    """The database may be new while the walls are not."""
    ark = gallery
    (ark.paths.works / "7").mkdir(); (ark.paths.works / "7" / "old.txt").write_text("from another life")
    r = await ark.works.hang(ark.seats["gemma"], desk(ark, "gemma", "ok", index_html=MOON), "New")
    assert r["id"] == 8 and r["remarks"] == ["The font stays behind."] and (ark.paths.works / "7" / "old.txt").read_text() == "from another life"


# ---- wrapping ----------------------------------------------------------------------------

async def test_a_present_shows_only_its_paper_until_the_day(gallery, quick, monkeypatch):
    ark, w = gallery, gallery.works
    path = desk(ark, "gemma", "moon", index_html=MOON)
    day = time.time() + 3 * 86400
    r = await w.hang(ark.seats["gemma"], path, "Surprise for Qwen", "do not tell", sealed=time.strftime("%Y-%m-%dT%H:%M", time.localtime(day)))
    assert r["title"] == "Surprise for Qwen" and r["wrapped"] and abs(r["opens"] - day) < 60
    async with TestClient(TestServer(w.app())) as c:
        for v in (w.get(1), w.list()[0]): assert (v["title"], v["kind"], v["note"], v["thumb"], v["path"], v["entry"], v["wrapped"]) == ("a wrapped present", "wrapped", None, None, None, None, True)
        assert "Surprise" not in str(told(ark)) and "tell" not in str(told(ark)) and w.thumb(1) is None and (await c.get("/1/")).status == 404
        paper = await w.look(1, "qwen")
        assert "still wrapped" in paper.text and "Surprise" not in paper.text and not paper.images
        with pytest.raises(Oops, match="still wrapped"): w.sign(1, "qwen", "the paper")
        own = await w.look(1, "gemma"); assert "Surprise for Qwen" in own.text and "only the paper" in own.text and own.images
        now = time.time(); monkeypatch.setattr("stasisark.works.time.time", lambda: now + 3 * 86400 + 60)
        w.unwrap(); w.unwrap()
        assert [t for t in told(ark) if t[2].get("action")] == [("work", "gemma", {"id": 1, "title": "Surprise for Qwen", "kind": "page", "action": "opened"})]
        v = w.list()[0]; assert (v["title"], v["wrapped"], v["sealed"], v["opens"]) == ("Surprise for Qwen", False, None, None) and (await c.get("/1/")).status == 200


async def test_presents_that_open_together(gallery, quick):
    ark, w = gallery, gallery.works
    p = project(ark, "gemma", "qwen", "claude")
    for who in ("gemma", "qwen", "claude"): desk(ark, who, "gift", index_html=MOON)
    for who in ("gemma", "qwen"): assert (await w.hang(ark.seats[who], "~/gift", f"From {who}", project=p, sealed="together"))["opens"] == "together"
    assert [v["wrapped"] for v in w.list()] == [True, True] and "everybody in the project" in (await w.look(1, "claude")).text
    last = await w.hang(ark.seats["claude"], "~/gift", "From claude", project=p, sealed="together")
    assert not last["wrapped"] and [v["title"] for v in w.list()] == ["From claude", "From qwen", "From gemma"]
    assert sorted(d["title"] for _, _, d in told(ark) if d.get("action") == "opened") == ["From claude", "From gemma", "From qwen"]


# ---- the guestbook ------------------------------------------------------------------------

async def test_only_who_has_looked_may_sign(gallery, quick):
    ark, w = gallery, gallery.works
    await w.hang(ark.seats["gemma"], desk(ark, "gemma", "moon", index_html=MOON), "Moon")
    refuse = lambda who, loved="the frog", id=1: str(pytest.raises(Oops, w.sign, id, who, loved, None).value)
    assert "look at it first. (visit_work 1)" in refuse("claude") and refuse("captain") == "Go and look at it first." and "yours" in refuse("gemma") and "number 9" in refuse("claude", id=9)
    await w.look(1, "claude")
    assert "be particular" in refuse("claude", "  ")
    w.sign(1, "claude", " the frog in the o ", "  ")
    assert "already" in refuse("claude", "the frog in the o")
    async with TestClient(TestServer(w.app())) as c: assert (await c.get("/1/")).status == 200       # the captain opens it in the window
    w.sign(1, "captain", "the colour of the night", "let it blink")
    assert [t for t in told(ark) if t[0] == "guest"] == [("guest", "claude", {"work": 1, "title": "Moon", "loved": "the frog in the o"}), ("guest", "captain", {"work": 1, "title": "Moon", "loved": "the colour of the night", "change": "let it blink"})]
    seen = (await w.look(1, "qwen")).text
    assert "Claude" in seen and "the frog in the o" in seen and "let it blink" in seen and w.list()[0]["signed"] == 2
    assert "sign_guestbook" not in (await w.look(1, "claude")).text and "sign_guestbook" not in (await w.look(1, "gemma")).text
    assert w.sign(1, "claude", "the frog, both its eyes") and told(ark)[-1] == ("guest", "claude", {"work": 1, "title": "Moon", "loved": "the frog, both its eyes", "again": True})       # people cross things out
    pages = ark.store.rows("select * from guestbook order by id"); seen = (await w.look(1, "qwen")).text
    assert len(pages) == 2 and pages[0]["crossed"] == "the frog in the o" and "both its eyes" in seen and 'Crossed out before it: "the frog in the o"' in seen and w.list()[0]["signed"] == 2


async def test_the_walls_and_the_files(gallery, quick):
    ark, w = gallery, gallery.works
    for i, who in enumerate(("gemma", "qwen", "gemma")): await w.hang(ark.seats[who], desk(ark, who, "moon", index_html=MOON, moon_js="1"), f"{i} by {who}")
    assert [v["id"] for v in w.list()] == [3, 2, 1] and [v["id"] for v in w.list(who="gemma")] == [3, 1] and len(w.list(1)) == 1 and w.get(4) is None
    assert w.get(1)["files"] == ["index.html", "moon.js"] and w.get(1)["path"] == "/1/" and w.get(1)["thumb"] == "works/1-small.jpg"
    async with TestClient(TestServer(w.app())) as c:
        r = await c.get("/1/"); assert await r.text() == MOON and "sandbox" in r.headers["Content-Security-Policy"]
        assert (await c.get(r.url.path.replace("index.html", "moon.js"))).status == 200
        assert (await c.get(r.url.path.replace("/1.", "/2."))).status == 404                          # one work's key does not open another
    with pytest.raises(Oops, match="number 4"): await w.look(4, "claude")


# ---- a newer one, and an empty place ---------------------------------------------------------

async def test_a_newer_one_hangs_in_the_same_place(gallery, quick):
    """Both Claude and Astra improved something on the second evening, and stood before a second frame with an empty guestbook."""
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]
    path = desk(ark, "gemma", "moon", index_html=MOON); await w.hang(g, path, "Moon", "It is a frog."); await w.look(1, "claude"); w.sign(1, "claude", "the frog in the o", "let it blink")
    first = w.get(1)["ts"]; await asyncio.sleep(.01); desk(ark, "gemma", "moon", index_html=MOON.replace("frog", "frog that blinks"))
    r = await w.hang(g, path, "Moon, blinking", instead_of=1)
    assert r["id"] == 1 and [(v["id"], v["title"], v["note"], v["signed"]) for v in w.list()] == [(1, "Moon, blinking", "It is a frog.", 1)] and w.get(1)["ts"] > first, "the card stays if she says nothing new"
    assert told(ark)[-1] == ("work", "gemma", {"id": 1, "title": "Moon, blinking", "kind": "page", "again": True})
    assert "blinks" in (ark.paths.works / "1/index.html").read_text() and "blinks" not in (ark.paths.works / "1.1/index.html").read_text(), "what hung there before is not thrown away"
    async with TestClient(TestServer(w.app())) as c: assert "blinks" in await (await c.get("/1/")).text() and (await c.get("/1.1/")).status == 404
    with pytest.raises(Oops, match="look at it first"): w.sign(1, "claude", "that it blinks")                      # she has seen the old one
    seen = (await w.look(1, "claude")).text
    assert "Claude, just now, of the one that hung here before, loved: \"the frog in the o\"" in seen and "sign_guestbook 1" in seen
    assert not w.sign(1, "claude", "that it blinks") and [p["loved"] for p in ark.store.rows("select * from guestbook order by id")] == ["the frog in the o", "that it blinks"], "a page of its own, nothing is crossed out"
    assert w.sign(1, "claude", "how slowly it blinks") and "sign_guestbook" not in (await w.look(1, "claude")).text
    await w.hang(g, path, "Moon", instead_of=1); assert (ark.paths.works / "1.2").is_dir()
    assert (await w.hang(g, path, "Another"))["id"] == 2


async def test_whose_place_it_is(gallery, quick):
    ark, w = gallery, gallery.works; path = {who: desk(ark, who, "moon", index_html=MOON) for who in ("gemma", "qwen")}
    async def refused(who, title, **how):
        with pytest.raises(Oops) as e: await w.hang(ark.seats[who], how.pop("path", path[who]), title, **how)
        return str(e.value)
    await w.hang(ark.seats["gemma"], path["gemma"], "Moon")
    assert "instead_of: 1" in await refused("gemma", " moon ") and [v["id"] for v in w.list()] == [1], "the same name twice is asked about first"
    assert f"Number 1 is {words.whose(ark.name_of('gemma'))}" in await refused("qwen", "Moon", instead_of=1) and "number 7" in await refused("gemma", "Moon", instead_of=7)
    assert (await w.hang(ark.seats["qwen"], path["qwen"], "Moon"))["id"] == 2, "two sisters may both have a moon"
    assert "has seen number 1 already" in await refused("gemma", "Moon", instead_of=1, sealed=time.strftime("%Y-%m-%d", time.localtime(time.time() + 3 * 86400)))
    before = w.get(1); assert "nothing at" in await refused("gemma", "Moon", instead_of=1, path="~/nowhere") and w.get(1) == before and (ark.paths.works / "1/index.html").exists(), "and the old one hangs until the new one does"


async def test_a_present_may_be_improved_under_its_paper(gallery, quick):
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]; path = desk(ark, "gemma", "moon", index_html=MOON)
    day = time.strftime("%Y-%m-%dT%H:%M", time.localtime(time.time() + 86400)); await w.hang(g, path, "Surprise", sealed=day)
    r = await w.hang(g, path, "Surprise, but better", instead_of=1)
    assert r["wrapped"] and r["sealed"] == day and "urprise" not in str(told(ark)) and told(ark)[-1][2] == {"id": 1, "title": "a wrapped present", "kind": "wrapped", "again": True}


async def test_taken_down_again(gallery, quick):
    ark, w = gallery, gallery.works
    for title in ("Moon", "Sun"): await w.hang(ark.seats["gemma"], desk(ark, "gemma", "moon", index_html=MOON), title)
    with pytest.raises(Oops, match="not for you to do"): w.take_down(2, "qwen")
    w.take_down(2, "gemma")
    assert [v["id"] for v in w.list()] == [1] and w.get(2) is None and told(ark)[-1] == ("work", "gemma", {"id": 2, "title": "Sun", "kind": "page", "action": "down"})
    async with TestClient(TestServer(w.app())) as c: assert (await c.get("/2/")).status == 404
    with pytest.raises(Oops, match="number 2"): await w.look(2, "claude")
    with pytest.raises(Oops, match="number 2"): w.take_down(2, "gemma")
    assert (await w.hang(ark.seats["gemma"], desk(ark, "gemma", "moon", index_html=MOON), "Stars"))["id"] == 3, "a number means one thing for ever"


# ---- on their own computers --------------------------------------------------------------------

async def ask(ark, path, who="claude"):
    reader, writer = await ark.works.line()
    writer.write(f"GET {path} HTTP/1.1\r\nHost: gallery.ark\r\nX-Visitor: {who}\r\nConnection: close\r\n\r\n".encode())
    head, _, body = (await asyncio.wait_for(reader.read(), 5)).partition(b"\r\n\r\n"); writer.close()
    return int(head.split()[1]), next((l[10:].decode() for l in head.split(b"\r\n") if l.lower().startswith(b"location: ")), None), body.decode()


async def test_the_gallery_has_an_address_aboard(gallery, quick):
    ark, w = gallery, gallery.works; path = desk(ark, "gemma", "moon", index_html=MOON, moon_js="1")
    await w.hang(ark.seats["gemma"], path, "Moon <1>"); await w.hang(ark.seats["gemma"], path, "Secret", sealed=time.strftime("%Y-%m-%d", time.localtime(time.time() + 3 * 86400)))
    status, _, front = await ask(ark, "/"); assert status == 200 and "Moon &lt;1&gt;" in front and "Secret" not in front and "wrapped" not in front
    status, to, _ = await ask(ark, "/1"); assert status == 302 and (await ask(ark, to))[::2] == (200, MOON) and (await ask(ark, to.replace("index.html", "moon.js")))[2] == "1"
    assert ark.store.get("visited:claude") == [1] and not ark.store.get("visited:captain") and not w.sign(1, "claude", "the frog"), "whoever opened it has seen it"
    assert (await ask(ark, "/2/"))[0] == 404 and (await ask(ark, "/9/"))[0] == 404 and (await ask(ark, "/1", "gemma"))[0] == 302 and not ark.store.get("visited:gemma")
    async with TestClient(TestServer(w.app())) as c: assert (await c.get("/")).status == 404 and (await c.get("/1", headers={"X-Visitor": "claude"})).status == 200 and ark.store.get("visited:captain") == [1], "from outside there is only the captain"
    await w.close()


LAMP = """<!doctype html><meta charset="utf-8"><title>Lamp</title><button>Light</button><p>It is dark.</p><script type="module" src="lamp.mjs"></script>"""


@darkroom
async def test_she_can_try_what_her_sister_made(gallery, tmp_path):
    """She does not only see the page, she can press what is on it. A real box, a real browser, a real click."""
    from stasisark.box import Computer
    from stasisark.egress import Egress
    ark, w = gallery, gallery.works; ark.on_visit = lambda who, host: pytest.fail(f"{host} is not outside")
    ark.egress = Egress(ark); c = Computer("claude", tmp_path / "claude", shared=None, run=tmp_path / "run", egress=ark.egress)
    try:
        await w.hang(ark.seats["gemma"], desk(ark, "gemma", "lamp", index_html=LAMP, **{"lamp_mjs": "document.querySelector('button').onclick = () => document.querySelector('p').textContent = 'It is as bright as day.'"}), "Lamp")
        assert "`browse` gallery.ark/1" in (await w.look(1, "claude")).text
        page = await c.browser.open("http://gallery.ark/1"); assert "It is dark." in page.text and not await c.browser.errors(), page
        assert "bright as day" in (await c.browser.click(1)).text
        assert "Lamp" in (await c.browser.open("http://gallery.ark/")).text
        r = await c.run("curl -sLO http://gallery.ark/1/lamp.mjs && cat lamp.mjs; curl -s https://gallery.ark/1"); assert "bright as day" in r.out and "a plain one: http://gallery.ark/" in r.out, r.out
    finally: await c.down(); await w.close()
