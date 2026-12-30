"""The gallery: hanging, wrapping, looking, signing, and what a browser gets to see."""

import asyncio
import math
import shutil
import struct
import time
import wave
import zlib
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer

from stasisark import snap, words
from stasisark.tools import TOOLS, Oops, tidy
from stasisark.tools import works as _  # noqa: F401  (hangs them in TOOLS)
from stasisark.works import Works

darkroom = pytest.mark.skipif(not (shutil.which("bwrap") and any(map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser")))), reason="needs bubblewrap and Chrome")
MOON = "<!doctype html><meta charset='utf-8'><title>Moon</title><body style='background: #113'><h1 style='color: #ffd'>The moon is a frog</h1><script src='moon.js'></script>"


class Desk:
    """Her computer, as far as the gallery cares: a folder that things are copied out of."""
    def __init__(self, home): self.home = home
    async def take_out(self, path, dest, *, limit=64 << 20, skip=(), whole=True):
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
    id = ark.store.insert("projects", slug=f"p{ark.store.row('select count(*) n from projects')['n']}", title="Winter windows", about="", owner=owner, status="open", created=1, updated=1)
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
    with wave.open(str(q.home / "bell.wav"), "wb") as f:                      # 120 bars of 4 seconds end at sample 32000.000000000004: one past the last, and not a single bar was drawn
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(8000)
        f.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 3) * math.exp(-i / 8000))) for i in range(8000 * 4)))
    bell = await w.hang(q, "~/bell.wav", "bell"); s = await w.look(bell["id"], "gemma"); assert "4 seconds long" in s.text and len(s.images[0].data) > 8000          # an empty easel has 3 KB, one with bars some 20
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
    desk(ark, "gemma", "ok", index_html=MOON); desk(ark, "gemma", "two", a_html="a", b_html="b"); desk(ark, "gemma", "none"); desk(ark, "gemma", "many", **{f"f{i}": "x" for i in range(3001)})
    with open(g.home / "big.wav", "wb") as f: f.truncate(65 << 20)
    assert "name" in await refusal(title=" ")
    assert await refusal("~/nowhere") == "There is nothing at ~/nowhere."
    assert "a.html and b.html" in await refusal("~/two") and "There is nothing in" in await refusal("~/none") and "3001 files" in await refusal("~/many")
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
    """Whoever improves something should not stand before a second frame with an empty guestbook."""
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


# ---- keeping it tidy ------------------------------------------------------------------
def hung(ark, who, *titles, project=None, sealed=None):
    """Things that hang there already, without a computer to carry them out of."""
    ids = [ark.store.insert("works", ts=time.time(), who=who, project=project, title=t, note="A card.", kind="text", entry="a.txt", sealed=sealed, bytes=3) for t in titles]
    for id, t in zip(ids, titles): (ark.paths.works / str(id)).mkdir(); (ark.paths.works / f"{id}/a.txt").write_text(f"{t}!")
    return ids


async def use(ark, who, name, **args):
    """What she reads after she has used it."""
    seat, t = ark.seats[who], TOOLS[name]; seat.go = lambda room: None; seat.do = lambda *a, **k: None
    return await t.fn(SimpleNamespace(ark=ark, seat=seat), **tidy(t, args))


async def test_what_has_had_its_time_rests_in_the_storeroom(gallery):
    ark, w = gallery, gallery.works; a, b, c = hung(ark, "gemma", "Ants", "Bees", "Cats"); d, = hung(ark, "qwen", "Dogs")
    await w.look(a, "qwen"); w.sign(a, "qwen", "The third ant.")
    assert [v["id"] for v in w.tidy([a, b, a], "gemma", "store")] == [a, b]
    assert [v["id"] for v in w.list()] == [d, c] and [v["id"] for v in w.list(stored=True)] == [b, a] and [v["id"] for v in w.list(stored=None)] == [d, c, b, a]
    r = await w.look(a, "astra"); assert "rests in the storeroom" in r.text and "The third ant." in r.text and "Ants!" in r.text, "nothing of it is lost, and everybody can visit it"
    w.sign(a, "astra", "Number nine."); assert w.get(a)["signed"] == 2 and w._open(a, "captain")[0] == "a.txt"
    assert told(ark)[0][0] == "guest" and [(e.who, e.data["do"], e.data["ids"], e.data.get("broom")) for e in ark.store.events(types=["tidy"])] == [("gemma", "store", [a, b], True)]
    w.tidy([a], "gemma", "hang"); assert [v["id"] for v in w.list()] == [d, c, a] and w.get(a)["signed"] == 2
    front = w._front("qwen"); assert front.index("Ants") < front.index("In the storeroom") < front.index("Bees")


async def test_nobody_tidies_up_for_somebody_else(gallery, monkeypatch):
    ark, w = gallery, gallery.works; mine, other = hung(ark, "gemma", "Ants", "Bees"); hers, = hung(ark, "qwen", "Dogs"); shut, = hung(ark, "gemma", "Surprise", sealed="2099-01-01T00:00")
    def refused(*a, **k):
        with pytest.raises(Oops) as e: w.tidy(*a, **k)
        return str(e.value)
    assert "so that is not for you to do" in refused([mine, hers], "gemma", "store") and len(w.list()) == 4, "all of them or none"
    assert "number 99" in refused([99], "gemma", "store") and "Which of them" in refused([], "gemma", "store") and "hangs on the wall already" in refused([mine], "gemma", "hang")
    assert "still wrapped" in refused([shut], "gemma", "store") and "Surprise" not in refused([shut], "gemma", "store")
    p = project(ark, "qwen"); assert "Which project" in refused([mine], "gemma", "project") and "not part of" in refused([mine], "gemma", "project", p) and "no project 9" in refused([mine], "gemma", "project", 9)
    w.tidy([mine], "gemma", "store"); assert "already" in refused([mine], "gemma", "store"); assert [v["id"] for v in w.tidy([mine, other], "gemma", "store")] == [other]
    assert ark.store.get("broom")["who"] == "gemma" and w.order()["n"] == 2


async def test_what_belongs_to_one_project_hangs_together(gallery):
    ark, w = gallery, gallery.works; p = project(ark, "gemma", "qwen"); a, b = hung(ark, "gemma", "Ants", "Bees"); c, = hung(ark, "qwen", "Cats", project=p)
    assert [v["id"] for v in w.frames("gemma")] == [b, a] and [v["id"] for v in w.frames("qwen")] == [c], "one alone is a frame like any other"
    w.tidy([a], "gemma", "project", p); assert w.get(a)["project"] == p and [v["id"] for v in w.frames("gemma")] == [b] and w.frames("qwen") == []
    assert "belongs to the project" not in (await w.look(b, "qwen")).text; assert f'It belongs to the project "Winter windows" (number {p}), like {c} in here.' in (await w.look(a, "qwen")).text
    front = w._front("qwen"); assert front.index("Bees") < front.index("<h2>Winter windows</h2>") < front.index("Cats") < front.index("Ants")
    w.tidy([a], "gemma", "store"); assert [v["id"] for v in w.frames("qwen")] == [c]


async def test_a_wrapped_present_does_not_tell_where_it_comes_from(gallery):
    ark, w = gallery, gallery.works; p = project(ark, "gemma", "qwen", "astra"); a, = hung(ark, "gemma", "For Dipsy", project=p, sealed="2099-01-01T00:00"); b, c = hung(ark, "qwen", "Cats", "Hats", project=p); hung(ark, "astra", "Also for Dipsy", project=p, sealed="2099-01-01T00:00")
    assert w.get(a)["project"] is None and [v["project"] for v in w.list()] == [None, p, p, None] and [v["id"] for v in w.list(project=p)] == [c, b] and w.hung() == {p: 2} and [v["id"] for v in w.frames("gemma")] == [a]
    said = [(await use(ark, "dipsy", "gallery")), (await w.look(b, "dipsy")).text, w._front("dipsy")]; assert "Together, from the project" in said[0] and f"like {c} in here" in said[1]
    for s in said: assert "For Dipsy" not in s; assert f"{a} \"a wrapped" not in s and "In the storeroom" not in s
    ark.store.db.execute("delete from works where id in (?, ?)", (b, c)); assert "Winter windows" not in await use(ark, "dipsy", "gallery") and "Winter windows" not in w._front("dipsy")


async def test_a_present_for_all_of_them_waits_for_what_is_hung_and_not_for_what_is_moved(gallery, quick):
    ark, w = gallery, gallery.works; swap, other = project(ark, "gemma", "qwen"), project(ark, "gemma", "qwen"); old, = hung(ark, "qwen", "Dogs"); gift, = hung(ark, "gemma", "Scarf", project=swap, sealed="together")
    assert "belongs to project 1 now" in await use(ark, "qwen", "tidy_gallery", numbers=[old], do="project", project=swap) and w.get(gift)["wrapped"] and w.get(old)["project"] == swap          # and no word about a present, because nobody may know where one belongs
    await w.hang(ark.seats["qwen"], desk(ark, "qwen", "dogs", dogs_txt="woof"), "Dogs, again", instead_of=old); assert w.get(gift)["wrapped"] and w.get(old)["project"] == swap          # a newer version of it counts for no more than the older one
    hat, = hung(ark, "qwen", "Hat", project=other); late, = hung(ark, "gemma", "Gloves", project=other, sealed="together"); assert not w.get(late)["wrapped"]
    third, = hung(ark, "qwen", "Socks", project=swap); assert not w.get(gift)["wrapped"]; assert w.tidy([third], "qwen", "project", other) and not w.get(gift)["wrapped"]
    p = project(ark, "gemma", "qwen", "astra"); a, = hung(ark, "qwen", "Ribbon", project=p); g, = hung(ark, "gemma", "Bow", project=p, sealed="together"); w.tidy([a], "qwen", "project", other); hung(ark, "astra", "Star", project=p); assert not w.get(g)["wrapped"]          # she had hung hers
    p = project(ark, "gemma", "qwen"); a, = hung(ark, "qwen", "Reed", project=p); w.tidy([a], "qwen", "project", other); g, = hung(ark, "gemma", "Mittens", project=p, sealed="together"); assert w.get(g)["wrapped"]          # that one was in the wrong place, and long gone when the present came
    hung(ark, "qwen", "Hood", project=p); assert not w.get(g)["wrapped"]
    for way in ([other], [other, project(ark, "qwen")]):                            # away and back again: it hangs where it was hung, as if it had never been away
        p = project(ark, "gemma", "qwen"); a, = hung(ark, "qwen", "Kite", project=p)
        for to in way: w.tidy([a], "qwen", "project", to)
        g, = hung(ark, "gemma", "Scarf", project=p, sealed="together"); assert w.get(g)["wrapped"]; w.tidy([a], "qwen", "project", p); assert not w.get(g)["wrapped"]
    p = project(ark, "gemma", "qwen"); a, = hung(ark, "qwen", "Loose"); w.tidy([a], "qwen", "project", p); g, = hung(ark, "gemma", "Cap", project=p, sealed="together"); assert w.get(g)["wrapped"]          # that was hung for no project, and only put there
    assert "hung_for" not in w.get(a) and all("hung_for" not in v for v in w.list())


MEANT = {                                                                           # what she says, and which of hers she means by it
    3: [[3], ["3"], "3", 3, [3.0], ["#3"], ["№3"], ["(3)"], ["[3]"], ["`3`"], ["**3**"], ['"3"'], ["3."], ["3,"], ["03"], ["3.00"], ["3", "3"]],
    (3, 4): [[3, 4], "3, 4", "3,4", ["3,4"], ["3 and 4"], ["3 & 4"], ["3;4"], ["3\n4"], ["3, and 4"], ["3, 4."], ["#3 and #4"], '["3", "4"]', "['3', '4']", "(3, 4)", '"3", "4"', ["3", "", "4"]],
    (2, 3, 4): [["2-4"], "2-4", ["2 - 4"], ["2–4"], ["2 to 4"], ["2 through 4"], ["2 until 4"], ["#2-#4"], ["2-3", "4"], ["2, 3-4"], ["2-3 and 4"]],
    (7, 6): [["6, 7"], ['"6", "7"']], tuple(range(1, 10)): ["1-9", ["1-5, 4-9"]],
}
UNCLEAR = (["all"], ["all except 4"], ["all but 4 and 5"], ["not 4"], ["-4"], ["1-5, no 4"], ["1-5 (no 4)"], ["1-5, no. 4"], ["1 to 5 and no 4"], ["1-5", "no 4"], ["1-3, 5-8, no 4"], ["1-3", "5-8", "no 4"], ["1, 2, 3, no 4"], ["5, 6 and no 4"], ["no 4", "1-5"], ["1-5 -4"], ["1-5, -4"], ["4 no"], ["no, 4"], ["no"], ["no 4"], ["No. 3"],
           ["the 3 oldest"], ["5 oldest"], ["3 pieces"], ["2 pieces: 4 and 5"], ["2 pieces, all of them"], ["4 and the rest"], ["4 or 5"], ["4 stays, 5 goes"], ["number 3"], ["piece 3"], ["id: 3"], [{"number": 3}], '{"numbers": [3, 4]}', ["3 4"], ["3/4"], ["3+4"], ["5-3"], ["4.5"], ["4x"], ["4th"], ["four"], ["?"], ["5", "?"], ["1-999"], [""], [],
           # a list with numbers of its own, and a title that has some, or is one
           ["1. 4\n2. 5"], ["1. 4, 2. 5"], ["1: 4"], ["1) 4"], ["2 Bees 2"], ['2. "Bees 2" by Gemma, 3 days ago: a note about 5 of them'], '2 "Bees 2", 6', ['1 "Ants 3"'], ["1 Ants 2"], ["Bees 2"], ["'Bees 2', number 3"], ['6 "7"'], ["6 7"], ['6. "7" by Gemma'], ['9 "Nocturne, No. 2 (for 3 hands)!"'], '9 "Nocturne, 2, for 3 hands"', ['5 "Eels" (keep this one)'])


async def test_how_she_says_which(gallery):
    ark, w = gallery, gallery.works; hung(ark, "gemma", "Ants", "Bees 2", "Cats", "Dogs", "Eels", "7", "Season", "No. 3", "Nocturne, No. 2 (for 3 hands)!"); q, = hung(ark, "qwen", "Foxes"); moved = lambda: sorted(v["id"] for v in w.list(stored=True)); ark.seats["gemma"].name = "Gemma-chan"
    async def store(said): ark.store.db.execute("update works set stored=null"); return await use(ark, "gemma", "tidy_gallery", numbers=said, do="store")
    for ids, ways in MEANT.items():
        for said in ways: r = await store(said); assert moved() == sorted(ids if isinstance(ids, tuple) else (ids,)), (said, r)
    for said in UNCLEAR:
        with pytest.raises(Oops, match="Only their numbers"): await store(said); pytest.fail(f"{said} moved {moved()}")
        assert not moved(), said
    for said, no in ((["8-10"], "is Qwen's"), (["99"], "number 99"), ("98,101,104", "number 98")):
        with pytest.raises(Oops, match=no): await store(said)
    assert not moved(); w.tidy([1], "gemma", "store")
    ark.find_person = str.lower
    assert "Nothing by Qwen rests in the storeroom." in await use(ark, "gemma", "gallery", whose="Qwen", storeroom=True) and "In the storeroom" not in await use(ark, "gemma", "gallery", whose="Qwen") and "rests one more" in await use(ark, "qwen", "gallery") and "Nothing of yours rests" in await use(ark, "qwen", "gallery", whose="Qwen", storeroom=True)
    p = project(ark, "gemma"); assert "It still rests in the storeroom" in await use(ark, "gemma", "tidy_gallery", numbers=["1"], do="project", project=p) and "still" not in await use(ark, "gemma", "tidy_gallery", numbers=["2"], do="project", project=p)


async def test_the_captain_asks_everybody_to_tidy_up(gallery):
    ark, w = gallery, gallery.works; ark.captain.Called = "Ada, the captain,"
    for s in ark.seats.values(): s.boarded, s.news, s.save = 1, [], lambda: None
    ark.seats["glm"].boarded = None; hung(ark, "neon", "Still wrapped", sealed="2099-01-01T00:00")          # there is nothing to tidy about that
    with pytest.raises(Oops, match="any tidier"): w.please()
    hung(ark, "gemma", *(f"Thing {n}" for n in range(14))); hung(ark, "qwen", 'The "moon"'); hung(ark, "glm", "Not up yet"); rest, = hung(ark, "astra", "In the storeroom"); w.tidy([rest], "astra", "store")
    assert set(w.please()) == {"gemma", "qwen"} and not ark.seats["astra"].news and not ark.seats["glm"].news, "only who has something on the wall"
    line, = ark.seats["gemma"].news; assert "Ada, the captain, asks everybody" in line and '15 "Thing 13"' in line and "and 2 more" in line and "Nobody has to" in line and "\n" not in line; assert "16 \"The 'moon'\"" in ark.seats["qwen"].news[0]
    with pytest.raises(Oops, match="You asked them just now"): w.please()
    assert len(ark.seats["gemma"].news) == 1; ark.store.set("tidy:asked", time.time() - 7 * 3600); assert w.please()


async def test_a_newer_one_comes_back_from_the_storeroom(gallery, quick):
    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]; path = desk(ark, "gemma", "moon", index_html=MOON)
    await w.hang(g, path, "Moon"); w.tidy([1], "gemma", "store"); assert w.list() == []
    r = await w.hang(g, path, "Moon", instead_of=1); assert [v["id"] for v in w.list()] == [1] and not r["stored"]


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
    ark.store.db.execute("delete from works"); shutil.rmtree(ark.paths.works); ark.paths.works.mkdir(); ark.works = w = Works(ark); assert (await w.hang(ark.seats["gemma"], desk(ark, "gemma", "moon", index_html=MOON), "Mars"))["id"] == 4, "also after the way back to a day on which it was not given yet"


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


async def test_programs_of_every_kind(gallery, quick):
    ark = gallery; w, g = ark.works, ark.seats["gemma"]; home = g.home
    def put(**files):
        for n, b in files.items(): f = home / n.replace("__", "/").replace("_DOT_", "."); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    put(boat__project_DOT_godot=b"config_version=5\n", boat__main_DOT_gd=b"extends Node\n"); r = await w.hang(g, "~/boat", "The boat"); assert (r["kind"], r["entry"], w.get(r["id"])["runs"]) == ("program", "project.godot", ["project.godot"])
    put(srv__package_DOT_json=b"{}", srv__s_DOT_js=b"1"); r = await w.hang(g, "~/srv", "The server"); assert w.get(r["id"])["runs"] == ["package.json", "s.js"]
    put(web__package_DOT_json=b"{}", web__index_DOT_html=b"<p>hi"); assert (await w.hang(g, "~/web", "The page"))["kind"] == "page"
    put(made=b"\x7fELF\x01\x02\x00\xff"); r = await w.hang(g, "~/made", "Made already"); assert r["kind"] == "program" and w.get(r["id"])["text"] == "(This one is for the computer to read.)" and "for the computer" in (await w.look(r["id"], "astra")).text
    put(clock__README_DOT_md=b"# A clock", clock__clock_DOT_py=b"import helper\n", helper_DOT_py=b"x = 1\n"); alone = await w.hang(g, "~/clock/README.md", "A clock"); assert w.get(alone["id"])["runs"] == [] and f"instead_of: {alone['id']}" in alone["remarks"][-1]
    r = await w.hang(g, "~/clock", "A clock", instead_of=alone["id"]); assert not any("instead_of" in x for x in r["remarks"]) and w.get(r["id"])["runs"] == ["clock.py"]
    h = await w.hang(g, "~/helper.py", "A helper"); assert "helper.py" in w.with_it(r["id"]) and w.with_it(h["id"])["helper.py"].parent.name == str(h["id"])          # what she has hung besides lies next to it
    put(secret_DOT_py=b"y = 2\n"); await w.hang(g, "~/secret.py", "A secret", sealed=time.strftime("%Y-%m-%d", time.localtime(time.time() + 5 * 86400))); assert "secret.py" not in w.with_it(r["id"])


async def test_captains_star_on_works_and_projects(gallery, quick):
    from stasisark.tools import projects as _  # noqa: F401
    ark, w = gallery, gallery.works; ark.captain.Called = "Ada, the captain,"
    for s in ark.seats.values(): s.boarded, s.news, s.save = 1, [], lambda: None
    ark.seats["glm"].boarded = None
    p = project(ark, "gemma", "qwen")
    a, = hung(ark, "gemma", "Moon frog", project=p)
    b, = hung(ark, "claude", "Senior essay")
    shut, = hung(ark, "qwen", "Wrapped", sealed="2099-01-01T00:00")
    for bad in ({}, {"work": a, "project": p}, {"work": 999}, {"project": 999}, {"work": shut}):
        with pytest.raises(Oops): w.star(**bad)
    # Starring a work sets starred, notifies maker + senior crew once, emits stored boat event
    r = w.star(work=a); assert r["work"] == a and r["starred"] and w.get(a)["starred"] == r["starred"] and w.list()[2]["starred"] == r["starred"]
    assert len(ark.seats["gemma"].news) == 1 and 'Captain\'s star on your "Moon frog"' in ark.seats["gemma"].news[0] and f"number: {a}" in ark.seats["gemma"].news[0]
    for s in ("claude", "neon", "astra"): assert len(ark.seats[s].news) == 1 and 'Captain\'s star on "Moon frog" by Gemma-chan' in ark.seats[s].news[0]
    assert not ark.seats["qwen"].news and not ark.seats["glm"].news
    assert [(e.type, e.data["do"], e.data.get("work")) for e in ark.store.events(types=["boat"])] == [("boat", "star", a)]
    # Unstarring is quiet; rapid re-starring does not re-notify or duplicate stored boat events
    off = w.star(work=a); assert off["starred"] is None and w.get(a)["starred"] is None
    on2 = w.star(work=a); assert on2["starred"] is not None
    assert len(ark.seats["gemma"].news) == 1 and len(ark.seats["claude"].news) == 1 and len(ark.store.events(types=["boat"])) == 1
    # Senior maker receives one deduplicated maker message
    w.star(work=b); assert len(ark.seats["claude"].news) == 2 and 'Captain\'s star on your "Senior essay"' in ark.seats["claude"].news[-1]
    # Newer version via instead_of preserves Captain's star
    await w.hang(ark.seats["gemma"], desk(ark, "gemma", "moon2", index_html=MOON), "Moon frog 2", instead_of=a)
    assert w.get(a)["starred"] == on2["starred"]
    # Gallery tools, visit_work, and gallery.ark front page mention Captain's star
    assert "Captain's star" in (await w.look(a, "qwen")).text and "Captain's star" in await use(ark, "qwen", "gallery") and "★" in w._front("qwen")
    # Starring a project notifies project members + senior crew once and shows up in project tools
    pr = w.star(project=p); assert pr["project"] == p and pr["starred"] and ark.store.row("select starred from projects where id=?", p)["starred"] == pr["starred"]
    assert len(ark.seats["gemma"].news) == 2 and 'your project "Winter windows"' in ark.seats["gemma"].news[-1]
    assert len(ark.seats["qwen"].news) == 1 and 'your project "Winter windows"' in ark.seats["qwen"].news[0]
    for s in ("claude", "neon", "astra"): assert 'the project "Winter windows"' in ark.seats[s].news[-1]
    assert "Captain's star" in await use(ark, "claude", "projects") and "Captain's star" in await use(ark, "claude", "project", number=p, do="look")
    w.star(project=p); assert ark.store.row("select starred from projects where id=?", p)["starred"] is None
    w.star(project=p); assert len(ark.seats["qwen"].news) == 1, "re-starring project does not spam"


# ---- pagination (Slip #806) -------------------------------------------------------------

def test_pages_helper_preserves_content_and_splits_cleanly():
    from stasisark.works import LONG, _pages

    assert _pages("", 100) == [""]
    assert _pages("a" * LONG, LONG) == ["a" * LONG]

    # Prefers paragraph breaks (\n\n and \r\n\r\n) over single line breaks and spaces
    para_text = ("First paragraph.\nLine two.\n\n" + "Second paragraph " * 30 + "\n\n" + "Third paragraph " * 30)
    pages = _pages(para_text, 600)
    assert len(pages) >= 2 and "".join(pages) == para_text and all(1 <= len(p) <= 600 for p in pages)
    assert pages[0].endswith("\n\n")

    crlf_text = ("Alpha line one\r\nAlpha line two\r\n\r\n" + "Beta " * 90 + "\r\n\r\n" + "Gamma " * 90)
    crlf_pages = _pages(crlf_text, 500)
    assert len(crlf_pages) >= 2 and "".join(crlf_pages) == crlf_text and all(1 <= len(p) <= 500 for p in crlf_pages)
    assert crlf_pages[0].endswith("\r\n\r\n")

    # Falls back to single line break (\n) when no paragraph break exists in window, keeping indentation intact
    lines_text = "Title\n\n" + "".join(f"    line {i:03d}: " + "x" * 40 + "\n" for i in range(40))
    line_pages = _pages(lines_text, 600)
    assert len(line_pages) >= 3 and "".join(line_pages) == lines_text and all(1 <= len(p) <= 600 for p in line_pages)
    assert len(line_pages[0]) > 200 and line_pages[0].endswith("\n") and line_pages[1].startswith("    line ")

    # Falls back to whitespace on a single long line, never splitting a word
    words_text = " ".join(f"word{i:04d}" for i in range(300))
    word_pages = _pages(words_text, 500)
    assert len(word_pages) >= 5 and "".join(word_pages) == words_text and all(1 <= len(p) <= 500 for p in word_pages)
    assert all(p.endswith(" ") for p in word_pages[:-1]) and all(not p[0].isspace() for p in word_pages[1:])

    # Keeps a <=size unbroken token intact on the next page rather than chopping it
    intro_and_token = "Intro text here. " + "T" * 485 + " tail"
    tok_pages = _pages(intro_and_token, 500)
    assert tok_pages == ["Intro text here. ", "T" * 485 + " tail"] and "".join(tok_pages) == intro_and_token

    # Does not emit a whitespace-only page before an unbroken >size token
    leading_ws = "   " + "Q" * 1200
    ws_pages = _pages(leading_ws, 500)
    assert "".join(ws_pages) == leading_ws and all(len(p) <= 500 for p in ws_pages) and not ws_pages[0].isspace()

    # Hard-cuts an unbroken >LONG token cleanly with exact preservation, including exact LONG + 1
    exact_plus_one = "X" * (LONG + 1)
    plus_one_pages = _pages(exact_plus_one, LONG)
    assert [len(p) for p in plus_one_pages] == [LONG, 1] and "".join(plus_one_pages) == exact_plus_one

    solid = "Z" * (LONG * 2 + 1234)
    solid_pages = _pages(solid, LONG)
    assert [len(p) for p in solid_pages] == [LONG, LONG, 1234] and "".join(solid_pages) == solid

    # CRLF at the size - 1 / LONG - 1 boundary is never split across pages (for size >= 2)
    for sample, sz in (
        ("A" * (LONG - 1) + "\r\n", LONG),
        ("A" * (LONG - 1) + "\r\n" + "B" * 100, LONG),
        ("A" * (LONG - 1) + "\r\n\r\n" + "B" * 100, LONG),
        ("A\r\nB", 2),
    ):
        cp = _pages(sample, sz)
        assert "".join(cp) == sample and all(1 <= len(p) <= sz for p in cp)
        assert not any(a.endswith("\r") and b.startswith("\n") for a, b in zip(cp, cp[1:]))

    # Tiny page sizes never loop infinitely
    for sz in (1, 2, 3):
        sample = "a\n\nb c\r\nd"
        tiny = _pages(sample, sz)
        assert "".join(tiny) == sample and all(1 <= len(p) <= sz for p in tiny)

    # O(N) performance on a large adversarial text (~500 KB)
    t0 = time.monotonic()
    big = ("a " + "b" * 4000 + "\n") * 125
    big_pages = _pages(big, LONG)
    assert "".join(big_pages) == big and all(len(p) <= LONG for p in big_pages) and time.monotonic() - t0 < 2.0


def _extract_chunk(text: str, marker: str) -> str:
    """Pull the verbatim page slice out of a visit_work / look response."""
    after = text.split(f"{marker}\n", 1)[1]
    body = after.split("\n(Page ", 1)[0]
    return body


async def test_multi_page_text_reads_to_the_end(gallery):
    from stasisark.works import LONG

    ark, w = gallery, gallery.works

    def put_text(who, title, body, entry="story.txt"):
        id = ark.store.insert("works", ts=time.time(), who=who, project=None, title=title, note="Read to the end.", kind="text", entry=entry, sealed=None, bytes=len(body.encode()))
        (ark.paths.works / str(id)).mkdir()
        (ark.paths.works / str(id) / entry).write_text(body)
        return id

    # 1-page short text and exact-LONG text stay unchanged (no Page 1 of 1 clutter)
    short_id = put_text("astra", "Short Note", "Just a brief bell.")
    exact_text = "E" * LONG
    exact_id = put_text("astra", "Exact Fit", exact_text)
    for wid, expected in ((short_id, "Just a brief bell."), (exact_id, exact_text)):
        r = await w.look(wid, "qwen")
        assert expected in r.text and "Page 1 of" not in r.text and "goes on" not in r.text and not r.images
        with pytest.raises(Oops, match="only 1 page"): await w.look(wid, "qwen", page=2)
        with pytest.raises(Oops, match="Pages begin at 1.*only 1 page"): await w.look(wid, "qwen", page=0)

    # Multi-page manuscript broken cleanly at paragraph boundaries
    paragraphs = [f"Paragraph {i:02d}: " + ("bell chime " * 70).strip() + "." for i in range(20)]
    paragraphs[-1] = "Final paragraph: the last bell rang all the way to the end."
    manuscript = "\n\n".join(paragraphs)
    assert len(manuscript) > LONG * 2
    ms_id = put_text("astra", "The Bell", manuscript, entry="bell.txt")

    # Another visitor signs the guestbook first so we verify guestbook omission on page > 1
    await w.look(ms_id, "claude")
    w.sign(ms_id, "claude", "the opening chime", "add a quiet echo")

    # Page 1 via visit_work tool (default page omitted)
    p1 = await use(ark, "qwen", "visit_work", number=ms_id)
    assert '"The Bell", a text by Astra' in p1.text and 'The card says: "Read to the end."' in p1.text
    assert "In the guestbook:" in p1.text and "the opening chime" in p1.text and f"sign_guestbook {ms_id}" in p1.text
    assert f"(Page 1 of 3. visit_work {ms_id} with page: 2 goes on.)" in p1.text and not p1.images

    # Page 2 via visit_work tool with string "2" (tidy coercion)
    p2 = await use(ark, "qwen", "visit_work", number=ms_id, page="2")
    assert p2.text.startswith('"The Bell", page 2 of 3:\n\nbell.txt:\n')
    assert f"(Page 2 of 3. visit_work {ms_id} with page: 3 goes on.)" in p2.text
    assert "In the guestbook:" not in p2.text and "the opening chime" not in p2.text and "The card says:" not in p2.text
    assert "sign_guestbook" not in p2.text and not p2.images

    # Page 3 (final page) via visit_work tool
    p3 = await use(ark, "qwen", "visit_work", number=ms_id, page=3)
    assert p3.text.startswith('"The Bell", page 3 of 3:\n\nbell.txt:\n')
    assert "the last bell rang all the way to the end." in p3.text
    assert "(Page 3 of 3, the end.)" in p3.text and f"sign_guestbook {ms_id}" in p3.text
    assert "In the guestbook:" not in p3.text and "the opening chime" not in p3.text and not p3.images

    # Exact content reconstruction across pages 1..3 with clean paragraph splits
    chunks = [_extract_chunk(p.text, "bell.txt:") for p in (p1, p2, p3)]
    assert "".join(chunks) == manuscript
    assert chunks[0].endswith("\n\n") and chunks[1].endswith("\n\n")
    assert all(len(c) <= LONG for c in chunks)

    # Once Qwen signs, final page no longer nudges sign_guestbook; maker never gets nudge either
    w.sign(ms_id, "qwen", "the last bell")
    assert "sign_guestbook" not in (await w.look(ms_id, "qwen", page=3)).text
    assert "sign_guestbook" not in (await w.look(ms_id, "astra", page=3)).text

    # Out-of-range and <1 pages raise friendly Oops naming the page count
    with pytest.raises(Oops, match="only 3 pages"): await w.look(ms_id, "qwen", page=4)
    with pytest.raises(Oops, match="Pages begin at 1.*3 pages"): await w.look(ms_id, "qwen", page=0)
    with pytest.raises(Oops, match="Pages begin at 1.*3 pages"): await w.look(ms_id, "qwen", page=-2)

    # Unbroken >LONG line reconstructs identically across pages
    unbroken = "U" * (LONG * 2 + 500)
    u_id = put_text("astra", "Solid Line", unbroken, entry="solid.txt")
    u_pages = [await w.look(u_id, "qwen", page=i) for i in (1, 2, 3)]
    assert "".join(_extract_chunk(p.text, "solid.txt:") for p in u_pages) == unbroken

    # Multi-byte Unicode (CJK, accented Latin, emoji) spanning multiple pages reconstructs identically
    uni_paras = [f"第{i:02d}段 café 🌙🔔✨ " + ("月光落在玻璃穹顶上，钟声响彻星海。" * 25) for i in range(18)]
    uni_text = "\n\n".join(uni_paras)
    assert len(uni_text) > LONG
    uni_id = put_text("astra", "星海钟声", uni_text, entry="bell_zh.txt")
    up1 = await w.look(uni_id, "qwen", page=1)
    uni_total = int(up1.text.split("(Page 1 of ")[1].split(".")[0])
    assert uni_total >= 2
    uni_results = [up1, *[await w.look(uni_id, "qwen", page=i) for i in range(2, uni_total + 1)]]
    uni_chunks = [_extract_chunk(r.text, "bell_zh.txt:") for r in uni_results]
    assert "".join(uni_chunks) == uni_text and all(len(c) <= LONG for c in uni_chunks)

    # Empty 0-byte text entry file alongside a non-empty sibling works on page=1 and rejects page=2
    empty_id = put_text("astra", "Blank Sheet", "", entry="main.txt")
    (ark.paths.works / str(empty_id) / "sibling.txt").write_text("beside it\n")
    ep1 = await w.look(empty_id, "qwen", page=1)
    assert "main.txt:\n" in ep1.text and "(With it: sibling.txt.)" in ep1.text and "Page 1 of" not in ep1.text
    with pytest.raises(Oops, match="only 1 page"): await w.look(empty_id, "qwen", page=2)


async def test_program_and_long_web_page_pagination(gallery, monkeypatch):
    from stasisark.works import LONG

    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]
    code = "def main():\n" + "".join(f"    step_{i:03d} = {i}  # " + "comment " * 8 + "\n" for i in range(180)) + "    return 'done'\n"
    assert len(code) > LONG * 2
    long_words = "\n\n".join(f"Section {i:02d}: " + ("starlight over the hull " * 40).strip() + "." for i in range(12))
    assert len(long_words) > LONG

    async def snap_long(folder, entry, **how):
        return snap.Snap(b"\xff\xd8\xffbig", "Page", [], False, b"\xff\xd8\xffsmall", long_words if entry == "index.html" else "short", [])
    monkeypatch.setattr(snap, "snap", snap_long)

    # Multi-page program with companion file
    prog = await w.hang(g, desk(ark, "gemma", "prog", main_py=code, helper_py="x = 1\n"), "Big Program")
    pid = prog["id"]
    pp1 = await w.look(pid, "qwen", page=1)
    assert "(With it: helper.py.)" in pp1.text and "curl -LO" in pp1.text and f"visit_work {pid} with page: 2 goes on." in pp1.text
    total_p = int(pp1.text.split("(Page 1 of ")[1].split(".")[0])
    rest_p = [await w.look(pid, "qwen", page=i) for i in range(2, total_p + 1)]
    assert all("(With it:" not in p.text and "curl -LO" not in p.text and not p.images for p in rest_p)
    assert f"sign_guestbook {pid}" in rest_p[-1].text and "return 'done'" in rest_p[-1].text
    chunks_p = [_extract_chunk(p.text, "main.py:") for p in (pp1, *rest_p)]
    assert "".join(chunks_p) == code and chunks_p[1].startswith("    step_")

    # Long extracted words on a "page" work
    page_work = await w.hang(g, desk(ark, "gemma", "essay", index_html=MOON), "Long Web Essay")
    wid = page_work["id"]
    wp1 = await w.look(wid, "qwen", page=1)
    assert wp1.images and f"visit_work {wid} with page: 2 goes on." in wp1.text and "`browse` gallery.ark/" in wp1.text
    wp2 = await w.look(wid, "qwen", page=2)
    assert not wp2.images and wp2.text.startswith('"Long Web Essay", page 2 of 2:\n\nThe words on it:\n')
    assert "(Page 2 of 2, the end.)" in wp2.text and f"sign_guestbook {wid}" in wp2.text and "`browse`" not in wp2.text
    assert _extract_chunk(wp1.text, "The words on it:") + _extract_chunk(wp2.text, "The words on it:") == long_words
    with pytest.raises(Oops, match="only 2 pages"): await w.look(wid, "qwen", page=3)

    # Cache-cleared long web page visited directly at page 2 regenerates cache without re-sending JPEG
    for f in (ark.paths.cache / "works").glob(f"{wid}.*"): f.unlink()
    wp2_again = await w.look(wid, "claude", page=2)
    assert not wp2_again.images and "(Page 2 of 2, the end.)" in wp2_again.text

    # Short web page stays 1 page
    async def snap_short(folder, entry, **how):
        return snap.Snap(b"\xff\xd8\xffbig", "Moon", [], False, b"\xff\xd8\xffsmall", "The moon is a frog", [])
    monkeypatch.setattr(snap, "snap", snap_short)
    short_page = await w.hang(g, desk(ark, "gemma", "moon_s", index_html=MOON), "Short Moon")
    sp1 = await w.look(short_page["id"], "qwen")
    assert sp1.images and "Page 1 of" not in sp1.text
    with pytest.raises(Oops, match="only 1 page"): await w.look(short_page["id"], "qwen", page=2)


async def test_wrapped_present_non_text_and_visit_tracking(gallery, quick):
    from stasisark.works import LONG

    ark, w, g = gallery, gallery.works, gallery.seats["gemma"]

    # Wrapped multi-page text must never leak on page > 1 or record a visit
    secret_body = "\n\n".join(f"Secret chapter {i}: " + "hidden " * 200 for i in range(6))
    assert len(secret_body) > LONG
    shut_id = ark.store.insert("works", ts=time.time(), who="gemma", project=None, title="Secret Book", note="shh", kind="text", entry="secret.txt", sealed="2099-01-01T00:00", bytes=len(secret_body))
    (ark.paths.works / str(shut_id)).mkdir()
    (ark.paths.works / str(shut_id) / "secret.txt").write_text(secret_body)
    for pg in (1, 2, 0, 99):
        res = await w.look(shut_id, "qwen", page=pg)
        assert "still wrapped" in res.text and "Secret Book" not in res.text and "Secret chapter" not in res.text and not res.images
    assert not ark.store.get("visited:qwen")
    # Maker can still read page 2 of her own wrapped text
    own_p2 = await w.look(shut_id, "gemma", page=2)
    assert own_p2.text.startswith('"Secret Book", page 2 of ') and "Secret chapter" in own_p2.text and "sign_guestbook" not in own_p2.text

    # Non-text works (picture, sound, film) reject page != 1 with friendly Oops and do not record a visit
    for kind, fname, title in (("picture", "pic.png", "Starlight"), ("sound", "tone.wav", "Chime"), ("film", "clip.mp4", "Orbit")):
        nid = ark.store.insert("works", ts=time.time(), who="gemma", project=None, title=title, note=None, kind=kind, entry=fname, sealed=None, bytes=16)
        (ark.paths.works / str(nid)).mkdir()
        (ark.paths.works / str(nid) / fname).write_bytes(png() if kind == "picture" else b"\x00" * 16)
        with pytest.raises(Oops, match=f"is a {kind}, so it has only 1 page"): await w.look(nid, "dipsy", page=2)
        with pytest.raises(Oops, match=f"Pages begin at 1.*is a {kind}, so it has only 1 page"): await w.look(nid, "dipsy", page=0)
        assert nid not in (ark.store.get("visited:dipsy") or [])

    # Visit tracking: invalid page does not record visit; valid page=2 directly DOES record visit
    long_id = ark.store.insert("works", ts=time.time(), who="gemma", project=None, title="Two Pages", note=None, kind="text", entry="two.txt", sealed=None, bytes=LONG + 200)
    (ark.paths.works / str(long_id)).mkdir()
    (ark.paths.works / str(long_id) / "two.txt").write_text("First half " * 400 + "\n\n" + "Second half " * 400)
    with pytest.raises(Oops): await w.look(long_id, "dipsy", page=9)
    with pytest.raises(Oops): await w.look(long_id, "dipsy", page=0)
    assert long_id not in (ark.store.get("visited:dipsy") or [])
    with pytest.raises(Oops, match="look at it first"): w.sign(long_id, "dipsy", "the ending")
    await w.look(long_id, "dipsy", page=2)
    assert long_id in ark.store.get("visited:dipsy")
    w.sign(long_id, "dipsy", "the second half")


async def test_huge_file_safety(gallery):
    from stasisark.works import BOOK

    ark, w = gallery, gallery.works
    # Create a real >BOOK (3 MiB) text file to confirm bounded reading & gentle truncation note
    chunk = ("A gentle line of log text for the ship.\n" * 25)           # 1000 bytes
    reps = (BOOK // len(chunk)) + 1000                                  # ~3.1 MiB (> BOOK)
    hid = ark.store.insert("works", ts=time.time(), who="astra", project=None, title="Engine Log", note=None, kind="text", entry="engine.log", sealed=None, bytes=reps * len(chunk) + 20)
    (ark.paths.works / str(hid)).mkdir()
    with open(ark.paths.works / str(hid) / "engine.log", "w", encoding="utf-8") as f:
        for _ in range(reps): f.write(chunk)
        f.write("TAIL_BEYOND_CAP\n")

    t0 = time.monotonic()
    p1 = await w.look(hid, "qwen", page=1)
    assert time.monotonic() - t0 < 3.0
    assert "and the file goes on past that" in p1.text and f"visit_work {hid} with page: 2 goes on." in p1.text
    assert "TAIL_BEYOND_CAP" not in p1.text
    total = int(p1.text.split("(Page 1 of ")[1].split(",")[0])
    assert total >= 300

    last = await w.look(hid, "qwen", page=total)
    assert "TAIL_BEYOND_CAP" not in last.text
    assert "goes on past what the gallery reads in pages" in last.text
    assert f"curl -LO http://gallery.ark/{hid}/engine.log" in last.text
    assert f"sign_guestbook {hid}" in last.text

    with pytest.raises(Oops, match=f"only {total} readable pages.*curl -LO http://gallery.ark/{hid}/engine.log"):
        await w.look(hid, "qwen", page=total + 1)

    # Wrapped huge file for its maker does not offer a broken curl link while wrapped
    ark.store.update("works", hid, sealed="2099-01-01T00:00")
    own_last = await w.look(hid, "astra", page=total)
    assert "goes on past what the gallery reads in pages." in own_last.text and "curl -LO" not in own_last.text
