"""Letters with something in them: out of one computer, across the ship, and into another."""

import base64
import io
import json
import shutil
import sqlite3
import time
import zipfile

import aiohttp
import pytest
from aiohttp.test_utils import unused_port

from aboard import ship
from stasisark import enclosed, web
from stasisark.box import Computer
from stasisark.egress import Egress
from stasisark.store import Store

pytestmark = pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")


@pytest.fixture
async def ark(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        ark.store.set("sailed", time.time()); ark.quiet = True
        door = Egress(); ark.computers = {s: Computer(s, tmp_path / "crew" / s, shared=tmp_path / "shared", run=tmp_path / "run", egress=door, person=s.title()) for s in ("claude", "gemma")}
        for s in ("claude", "gemma"): ark.seats[s].boarded = time.time(); ark.seats[s].set_state("awake")
        yield ark
        for c in ark.computers.values(): await c.down()


async def game(c):
    """A small project as somebody leaves it, with everything that should not travel."""
    for p, t in {"star/package.json": '{"name":"star"}', "star/server.js": "console.log('hello')\n", "star/public/index.html": "<h1>Star</h1>", "star/node_modules/ws/index.js": "x" * 5000, "star/.git/config": "[core]", "star/.env": "KEY=1"}.items(): await c.write(f"~/{p}", t.encode())


async def test_a_project_goes_to_the_captain(ark):
    claude, c = ark.seats["claude"], ark.computers["claude"]; await game(c); call = lambda **k: ark.tools.call(claude, "write_letter", {"to": "captain", "subject": "A game", "body": "For you.", **k})
    assert "nothing at ~/moon" in (await call(enclose="~/moon")).text and "whole home" in (await call(enclose="~")).text and ark.store.row("select count(*) n from letters")["n"] == 0
    r = await call(enclose="~/star/"); assert r.ok and '"star", a folder with 3 files' in r.text and "npm install" in r.text, r.text
    l = ark.store.row("select * from letters"); it = await web.VERBS["open_letter"](ark, l["id"]); inside = it["inside"]
    assert [f["name"] for f in inside["list"]] == ["package.json", "public/index.html", "server.js"] and inside["folder"] and inside["program"] and it["body"] == "For you."
    assert (await web.VERBS["enclosed"](ark, l["id"], "server.js"))["text"] == "console.log('hello')\n"
    for bad in ("../../ark.db", "/etc/passwd", "nothing"):
        with pytest.raises(web.No): await web.VERBS["enclosed"](ark, l["id"], bad)
    name, data = ark.enclosed.carry(l); z = zipfile.ZipFile(io.BytesIO(data)); assert name == "star.zip" and sorted(z.namelist()) == ["star/package.json", "star/public/index.html", "star/server.js"]
    assert not list(ark.paths.enclosed.glob(".new-*"))


async def test_and_to_a_sister(ark):
    claude, gemma = ark.seats["claude"], ark.seats["gemma"]; c, g = ark.computers["claude"], ark.computers["gemma"]; await game(c); await c.write("~/poem.txt", b"Snow.\n")
    send = lambda what: ark.tools.call(claude, "write_letter", {"to": "gemma", "subject": "Here", "body": "Try it.", "enclose": what})
    await send("~/star"); assert any("Something is in it: star" in n for n in gemma.news)
    r = await ark.tools.call(gemma, "read_letters", {}); assert "~/from-claude/star" in r.text and (await g.read("~/from-claude/star/server.js")).startswith(b"console.log")
    await send("~/star"); await send("~/poem.txt"); r = await ark.tools.call(gemma, "read_letters", {})
    assert "~/from-claude/star-2" in r.text and "~/from-claude/poem.txt" in r.text and await g.read("~/from-claude/poem.txt") == b"Snow.\n"       # the first one is not written over
    await send("~/poem.txt"); assert "~/from-claude/poem-2.txt" in (await ark.tools.call(gemma, "read_letters", {})).text
    await g.run("rm -r ~/from-claude/star"); r = await ark.tools.call(gemma, "read_letters", {"number": 1}); assert (await g.read("~/from-claude/star/package.json"))


async def test_the_captain_sends_one(ark):
    gemma, g = ark.seats["gemma"], ark.computers["gemma"]; b = lambda t: base64.b64encode(t).decode(); post = lambda *f, **k: web.VERBS["letter"](ark, to="gemma", subject="Plans", body="Look.", files=[{"name": n, "data": b(t)} for n, t in f], **k)
    await post(("../../plan.txt", b"moon")); assert "~/from-captain/plan.txt" in (await ark.tools.call(gemma, "read_letters", {})).text and await g.read("~/from-captain/plan.txt") == b"moon"
    await post(("a.txt", b"1"), ("b.txt", b"2")); assert "~/from-captain/2 files" in (await ark.tools.call(gemma, "read_letters", {})).text and await g.read("~/from-captain/2 files/b.txt") == b"2"
    with pytest.raises(web.No): await post(("big.bin", b"x" * (enclosed.FROM_CAPTAIN + 1)))
    with pytest.raises(web.No): await web.VERBS["letter"](ark, to="gemma", subject="", body="", files=[{"name": "x", "data": "§"}])


async def test_a_download_is_never_a_page_of_the_ship(ark):
    claude, c = ark.seats["claude"], ark.computers["claude"]; await c.write("~/evil.html", b"<script>alert(1)</script>"); port = unused_port()
    for opens in (None, "2099-01-01"): await ark.tools.call(claude, "write_letter", {"to": "captain", "subject": "x", "body": "y", "enclose": "~/evil.html", **({"opens": opens} if opens else {})})
    await ark.tools.call(claude, "write_letter", {"to": "gemma", "subject": "x", "body": "y", "enclose": "~/evil.html"})
    ark.port = port; running = await web.serve(ark)
    async with aiohttp.ClientSession() as s:
        async with s.get(f"http://127.0.0.1:{port}/enclosed/1") as r: assert r.status == 200 and r.headers["Content-Disposition"].startswith("attachment") and "sandbox" in r.headers["Content-Security-Policy"] and r.headers["X-Content-Type-Options"] == "nosniff"
        for n in (2, 3, 99):                                                                                    # still shut, not the captain's, not there
            async with s.get(f"http://127.0.0.1:{port}/enclosed/{n}") as r: assert r.status == 404
    for r in running: await r.cleanup()


def test_an_older_ship_gets_the_new_column(tmp_path):
    db = sqlite3.connect(tmp_path / "ark.db"); db.execute("create table letters(id integer primary key, ts real, sender text, recipient text, subject text, body text, opens real, read real, reply_to integer)"); db.execute("insert into letters(id, body) values(1, 'old')"); db.commit(); db.close()
    st = Store(tmp_path / "ark.db"); l = st.row("select * from letters"); assert l["body"] == "old" and l["inside"] is None and l["secret"] == 0; st.close(); Store(tmp_path / "ark.db").close()
