"""A ship with a Life Boat, for the tests of it. Real git in real boxes, and a repository on the same disk plays the world outside: nothing in here goes anywhere."""

import json
import re
import shutil
import subprocess
import time
from types import SimpleNamespace

import pytest
from aboard import ship as sail

from stasisark import config, customs, harbour, web
from stasisark.works import Works

needed = pytest.mark.skipif(not (shutil.which("git") and shutil.which("bwrap")), reason="needs git and bubblewrap")
CREW = ("claude", "neon", "astra", "gemma", "qwen")
PNG = b"\x89PNG\r\n\x1a\n" + bytes(range(256))


def git(at, *args, say=None):
    p = subprocess.run(["git", "-C", str(at), *args], input=say, capture_output=True, check=True); return p.stdout.decode().rstrip("\n")


@pytest.fixture
async def aboard(tmp_path, monkeypatch):
    home = tmp_path / "captain"; home.mkdir(); (home / ".gitconfig").write_text("[user]\n\tname = Robin Harbottle\n\temail = robin@example.org\n"); monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(customs.pwd, "getpwuid", lambda n: SimpleNamespace(pw_name="harbottle77", pw_gecos="Robin Harbottle,,,"))
    monkeypatch.setattr(config, "ADDRESS", re.compile(r"file:///[\w./-]+")); monkeypatch.setattr(harbour, "WAYS", "file")
    async with sail(tmp_path, monkeypatch, only=CREW) as ark:
        ark.works = Works(ark); ark.out = tmp_path / "outside.git"; ark.url = f"file://{ark.out}"
        for s in ark.seats.values(): s.boarded = 1.0; s.set_state("awake")          # or the ship wakes her at some moment, and what stands on her page then she has read
        ark.given._looked = time.time() + 3600          # nor does it look into the boat by itself in the middle of something. Where that matters a test does it
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", ark.out], check=True)
        yield ark


def hang(ark, who, title, files, kind="page", entry="index.html", ts=None, **more):
    """Something in the gallery, without a camera."""
    id = ark.store.insert("works", ts=ts or time.time(), who=who, title=title, kind=kind, entry=entry, **more)
    for n, data in files.items(): f = ark.paths.works / str(id) / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data if isinstance(data, bytes) else data.encode())
    return id


def heard(ark, who): return " ".join(ark.seats[who].news)
async def boat(ark, who, **a): return await ark.tools.call(ark.seats[who], "lifeboat", a)
async def pull(ark, who, **a): return await ark.tools.call(ark.seats[who], "pull_request", a)
def do(ark, verb, **k): return web.VERBS[verb](ark, **k)
def lies(ark): return {at: p["is"] for at, p in ark.lifeboat.here.items()}
def outside(ark, *args): return git(ark.out, *args)


async def nods(ark, who, id=1, **a):
    """She reads what the ship would like to know, and says yes."""
    await (pull(ark, who, do="look", number=id) if id else boat(ark, who)); r = await boat(ark, who, do="yes", number=id, **a); assert r.ok, r.text; return r.text


async def captain(ark, yes=True, id=1, **a):
    """The captain answers the question that the page shows."""
    return (await do(ark, "boat_say", id=id, yes=yes, asked=next((x["ts"] for x in web.state(ark)["boat"]["asks"] if x["id"] == id), 0), **a))["said"]


async def through(ark, id, senior="claude"):
    """A senior looks at it, and takes it in."""
    assert (await pull(ark, senior, do="look", number=id)).ok
    r = await pull(ark, senior, do="take", number=id); assert r.ok, r.text
    return r.text


def desk(ark, who, files):
    """Something on her computer."""
    async def take_out(path, dest, *, limit, skip=(), whole=True):
        if path != "~/it": raise FileNotFoundError(path)
        for n, data in files.items(): f = dest / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data if isinstance(data, bytes) else data.encode())
    ark.computers[who].take_out = take_out


async def story(ark, who, text, title="A story", **files):
    desk(ark, who, {"story.md": text, **{n.replace("__", "/").replace("_", "."): d for n, d in files.items()}}); return await boat(ark, who, do="propose", path="~/it", kind="story", title=title)


async def pushes(ark, who, branch, files, title=""):
    """She has done it with git: these files on top of what lies in that branch, or in the boat. With a title it becomes a pull request."""
    h, b, ref = ark.given.harbour, ark.given._berth(await ark.lifeboat.home()), f"refs/heads/{branch}"; since = next((x["tip"] for x in await h.branches(b, who) if x["name"] == branch), await h._ours(b))
    files = {n: d.encode() if isinstance(d, str) else d for n, d in files.items()}; lines = b"".join(f'D "{n}"\n'.encode() if d is None else f'M 100644 inline "{n}"\ndata {len(d)}\n'.encode() + d + b"\n" for n, d in files.items())
    at = (await h.write(b, f"commit {ref}\nauthor Q <{who}@stasis.ark> 1 +0000\ncommitter Q <{who}@stasis.ark> 1 +0000\ndata 1\nx\nfrom {since}\n".encode() + lines + b"\ndone\n", ref))[ref]
    await ark.given._pushed(who, "lifeboat", branch, at); return await pull(ark, who, do="open", project="the Life Boat", branch=branch, title=title) if title else at


def told(ark, do): return [e for e in ark.store.last_events(50, ["boat"]) if e.data["do"] == do]
def waits(ark, id=1): return set(ark.lifeboat.about(ark.given.pull_row(id), "")["waits"])
def why(ark, who, id=1): return " ".join(ark.lifeboat.about(ark.given.pull_row(id), who)["asks"])


async def out(ark, who="claude"):
    """She looks at what would go out, and sends it."""
    await boat(ark, who, do="look"); return await boat(ark, who, do="send", commit=ark.lifeboat.tip)


async def aboard_with(ark, *titles, who="gemma", senior="claude"):
    for t in titles: id = hang(ark, who, t, {"index.html": f"<p>{t}</p>"}); r = await boat(ark, who, do="propose", number=id); assert r.ok, r.text; await through(ark, int(re.search(r"Pull request (\d+)", r.text)[1]), senior)
