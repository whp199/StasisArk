"""The harbour: a project of the captain's comes aboard, the girls' work comes back, and nothing of the captain's is lost on the way. Real git on both sides, over real HTTP."""

import asyncio
import contextlib
import errno
import gzip
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import zlib
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web

from stasisark import harbour as module
from stasisark.harbour import Berth, Harbour, NotNow, Taken, slug, survey

pytestmark = pytest.mark.skipif(not (shutil.which("git") and shutil.which("bwrap")), reason="needs git and bubblewrap")
RIGHT = {"gemma": "propose", "luna": "commit", "nova": "propose", "qwen": "look"}
CAPTAIN = "[user]\n\tname = Cap Tain\n\temail = cap@example.org\n[init]\n\tdefaultBranch = main\n[advice]\n\tdetachedHead = false\n"


def git(at, *args, ok=True, say=None, **env):
    p = subprocess.run(["git", "-C", str(at), *args], input=say, capture_output=True, env=os.environ | env)
    if ok: assert not p.returncode, f"git {args}: {p.stderr.decode()}"
    return (p.stdout if ok else p.stdout + p.stderr).decode("utf-8", "replace").rstrip("\n")


def path(name): return name.replace("__", "/").replace("_", ".")                    # a__b_txt is a/b.txt


def write(at, **files):
    for name, text in files.items(): f = Path(at, path(name)); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text)


def commit(at, words="a step", **files):
    write(at, **files); git(at, "add", "-A"); git(at, "commit", "-qm", words, "--allow-empty")
    return git(at, "rev-parse", "HEAD")


def files(top, *but):
    """Every file of the captain's with its mode, except those `but`."""
    out = {}
    for where, folders, names in os.walk(top):
        if ".git" in folders: folders.remove(".git")
        for f in (Path(where, n) for n in (*names, *folders)): out[str(f.relative_to(top))] = stat.filemode(f.lstat().st_mode), os.readlink(f) if f.is_symlink() else f.read_bytes() if f.is_file() else ""
    return {k: v for k, v in out.items() if k not in but}


def photo(top):
    """The same with what is staged, all their branches, and what lies in the drawer of git."""
    own = Path(top, ".git"); own = own if own.is_dir() else Path(top, own.read_text().split(": ")[1].strip())
    return files(top), git(top, "ls-files", "-s"), {str(f.relative_to(own)): f.read_text() for f in (own / "HEAD", own / "config", own / "packed-refs", *(own / "refs").rglob("*")) if f.is_file()}, sorted(f.name for p in ("objects/pack/*.pack", "*.lock", "refs/**/*.lock") for f in own.glob(p))


class Yard:
    """A captain with a project, a harbour with an address, and girls with clones."""
    def __init__(self, tmp):
        self.tmp, self.home, self.top, self.repo = tmp, tmp / "home", tmp / "home" / "JungleKit", tmp / "ship/harbour/jungle-kit.git"
        self.harbour, self.berth, self.runner = Harbour(tmp / "ship" / "harbour"), Berth("jungle-kit", self.top, "main"), None
        self.told, self.heard, self.asked, self.number = [], [], [], itertools.count()

    async def open(self):
        """The address, for those who come by the long way."""
        def find(who, name): return (self.berth, RIGHT[who]) if name == self.berth.slug and who in RIGHT else None
        async def pushed(*what): self.told.append(what)
        @web.middleware
        async def ear(request, handler): self.asked.append((request.method, request.path, dict(request.headers))); return await handler(request)
        app = self.harbour.app(find, pushed, lambda who: f"Welcome, {who}.\n"); app.middlewares.append(ear); self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=.1); await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 0).start(); self.port = self.runner.addresses[0][1]; self.url = f"http://127.0.0.1:{self.port}"

    async def run(self, at, *args, who="gemma", ok=True):
        p = await asyncio.create_subprocess_exec("git", "-C", str(at), "-c", f"http.extraHeader=X-Visitor: {who}", *args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out = (await asyncio.wait_for(p.communicate(), 30))[0].decode("utf-8", "replace"); self.heard.append(out)
        if ok is not None: assert (p.returncode == 0) is ok, out
        return out

    async def clone(self, who="gemma", *how, name="jungle-kit"):
        at = self.tmp / f"{who}{next(self.number)}"; self.runner or await self.open()
        await self.run(self.tmp, "clone", "-q", "-c", f"user.name={who.title()}", "-c", f"user.email={who}@ark", *how, f"{self.url}/{name}", str(at), who=who)
        return at

    def near(self, who="gemma"):
        """A clone without the long way, where the way is not what matters."""
        at = self.tmp / f"{who}{next(self.number)}"; git(self.tmp, "clone", "-q", "-c", f"user.name={who.title()}", "-c", f"user.email={who}@ark", str(self.repo), str(at))
        return at

    def send(self, her, branch="gemma/fix", words="a fix", **files):
        """She works on something, from where the captain's branch was when she cloned it, and it lies in the harbour. Returns what the captain would take in."""
        git(her, "checkout", "-q", "-B", branch, "origin/HEAD"); tip = commit(her, words, **files); git(her, "push", "-qf", "origin", branch)
        return tip

    def send_as_is(self, her, **files):
        """The same with whatever she has taken away or moved."""
        tip = commit(her, "as it is now", **files); git(her, "push", "-qf", "origin", "HEAD"); return tip

    def twin(self, name):
        """The captain's project once more, so that one thing does not get into the way of the next."""
        shutil.copytree(self.top, self.home / name, symlinks=True)
        return self.home / name, Berth("jungle-kit", self.home / name, "main")

    async def each(self, cases, work):
        """Cases that have nothing to do with one another, side by side. Every one has a harbour of its own at the same place."""
        ships = [Harbour(self.tmp / "ship/harbour") for _ in cases]
        async with asyncio.TaskGroup() as together:
            for n, (h, case) in enumerate(zip(ships, cases)): together.create_task(work(h, n, case))

    async def no(self, work, *words):
        """It does not happen, and the sentence says why. No sentence ever names a folder of the captain's."""
        with pytest.raises(NotNow) as e: await work
        assert all(w in str(e.value) for w in words) and str(self.tmp) not in str(e.value), str(e.value)


@pytest.fixture(scope="session")
def first(tmp_path_factory):
    """The project as it is in the beginning. Made once, because everybody needs it."""
    top = tmp_path_factory.mktemp("first") / "p"; env = {"HOME": str(top.parent), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": str(top.parent / ".gitconfig")}; (top.parent / ".gitconfig").write_text(CAPTAIN); top.mkdir()
    git(top, "init", "-q", **env); write(top, readme_md="# Jungle\n", src__a_txt="one\ntwo\nthree\n", src__b_txt="b\n", _gitignore=".env\n*.log\n"); git(top, "add", "-A", **env); git(top, "commit", "-qm", "first", **env)
    return top


@pytest.fixture
def pc(tmp_path, monkeypatch, first):
    """A computer whose captain has a name, a project, and nothing else."""
    for k in [k for k in os.environ if k.startswith("GIT_") or k in ("EMAIL", "XDG_CONFIG_HOME")]: monkeypatch.delenv(k)
    monkeypatch.setenv("HOME", str(tmp_path / "home")); monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1"); monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    (tmp_path / "home").mkdir(); (tmp_path / "home/.gitconfig").write_text(CAPTAIN); shutil.copytree(first, tmp_path / "home/JungleKit")
    return Yard(tmp_path)


@pytest.fixture
async def yard(pc):
    await pc.harbour.moor(pc.berth)
    yield pc
    if pc.runner: await pc.runner.cleanup()
    assert str(pc.home) not in "".join(pc.heard) and "JungleKit" not in "".join(pc.heard)              # she never learns where it lies


# ---- the address ------------------------------------------------------------------------------------------------

async def test_there_and_back(yard):
    git(yard.top, "branch", "private"); git(yard.top, "tag", "v1"); write(yard.top, src__a_txt="stashed"); git(yard.top, "stash"); write(yard.top, notes_txt="mine")
    her = await yard.clone()
    assert git(her, "for-each-ref", "--format=%(refname)").split() == ["refs/heads/main", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"] and sorted(os.listdir(her)) == [".git", ".gitignore", "readme.md", "src"]
    git(her, "checkout", "-qb", "gemma/fix"); tip = commit(her, "Say hello\n\nIt was too quiet.", src__a_txt="one\n2\nthree\n", hello_txt="hello\n")
    said = await yard.run(her, "push", "-u", "origin", "gemma/fix")
    assert "remote: gemma/fix is here. When it is ready, propose it with pull_request: project jungle-kit, branch gemma/fix." in said and yard.told == [("gemma", "jungle-kit", "gemma/fix", tip)]
    assert [(b["name"], b["tip"], b["who"], b["title"]) for b in await yard.harbour.branches(yard.berth)] == [("gemma/fix", tip, "gemma", "Say hello")]
    assert await yard.harbour.branches(yard.berth, "luna") == [] == await yard.harbour.branches(yard.berth, "../x") and len(await yard.harbour.branches(yard.berth, "gemma")) == 1
    c = await yard.harbour.compare(yard.berth, "gemma/fix")
    assert (c.base, c.tip, c.fits, c.behind, c.more, c.in_already, c.plus, c.minus, c.stirs, c.collides) == (git(yard.top, "rev-parse", "main"), tip, True, 0, 0, False, 2, 1, [], [])
    assert [(k["id"], k["who"], k["title"], k["text"]) for k in c.commits] == [(tip, "Gemma", "Say hello", "It was too quiet.")] and [f["path"] for f in c.files] == ["hello.txt", "src/a.txt"] and "\n-two\n+2\n" in c.diff
    luna = await yard.clone("luna", name="jungle-kit.git"); assert "origin/gemma/fix" in git(luna, "branch", "-r")                       # what one has pushed, all can see


async def test_what_is_asked_for_already(yard):
    """She has proposed it, and whatever she pushes after that is in there as well. So git does not tell her to propose it again."""
    her = await yard.clone(); commit(her, x_txt="x"); app = yard.harbour.app; yard.harbour.app = lambda *a: app(*a, lambda who, slug: {"gemma/fix": 7} if (who, slug) == ("gemma", "jungle-kit") else {}); await yard.runner.cleanup(); yard.runner = None; await yard.open(); git(her, "remote", "set-url", "origin", f"{yard.url}/jungle-kit")
    said = await yard.run(her, "push", "origin", "HEAD:gemma/fix", "HEAD:gemma/other"); assert "remote: gemma/fix is here, and pull request 7 goes with it, unless somebody has just decided about it." in said and "remote: gemma/other is here. When it is ready, propose it" in said; assert "remote: gemma/fix is gone." in await yard.run(her, "push", "origin", "--delete", "gemma/fix")


async def test_a_push_to_the_wrong_place(yard):
    her = await yard.clone(); commit(her, x_txt="x")
    async def wrong(to, words): said = await yard.run(her, "push", "origin", f"HEAD:{to if to.startswith('refs/') else f'refs/heads/{to}'}", ok=False); assert words in said and "remote:" in said, said
    await asyncio.gather(*(wrong(*x) for x in {"main": "moves by pull request", "gemma": "begin with your own name", "fix": "begin with your own name, and fix does not", "luna/fix": "HEAD:gemma/a-short-name", "refs/tags/v2": "no tags", "refs/notes/x": "Only branches",
        "gemma/$(id)": "may have letters", "gemma/a;b": "may have letters", "gemma/a\u202eb": "may have letters", "gemma/" + "x" * 130: "not more than 120"}.items()))
    assert not yard.told and await yard.harbour.branches(yard.berth) == [] and git(yard.top, "rev-parse", "main") == git(yard.repo, "rev-parse", "main")


async def test_who_may_do_what(yard):
    her = await yard.clone("qwen"); commit(her, x_txt="x")
    a, b, c = await asyncio.gather(yard.run(yard.tmp, "clone", f"{yard.url}/jungle-kit", "x", who="stranger", ok=False), yard.run(yard.tmp, "clone", f"{yard.url}/other-kit", "y", who="stranger", ok=False), yard.run(her, "push", "origin", "HEAD:qwen/x", who="qwen", ok=False))
    assert "You may look at this project" in c and not yard.told and "no project with that name here for you" in a and a.replace("jungle", "other").replace("'x'", "'y'") == b                  # whether it is there at all is nobody's business
    assert "Welcome, stranger." in a and (await yard.run(yard.tmp, "ls-remote", f"{yard.url}/Jungle-Kit.git", "main")).endswith("refs/heads/main\n")          # what is open to her is said as well, and the name may be written as the captain writes it
    async with aiohttp.ClientSession(yard.url, headers={"X-Visitor": "gemma"}) as s:
        for where in ("/jungle-kit/HEAD", "/jungle-kit/config", "/jungle-kit/objects/info/packs", "/x/jungle-kit/info/refs?service=git-upload-pack", "/%2e%2e%2fjungle-kit/info/refs?service=git-upload-pack", "/..%2f/info/refs", "/jungle-kit%0a/info/refs?service=git-upload-pack"):
            async with s.get(aiohttp.client.URL(yard.url + where, encoded=True)) as r: assert r.status == 404, where
        async with s.get("/jungle-kit/info/refs", params={"service": "git-upload-archive"}) as r: assert r.status == 403
        async with s.post("/jungle-kit/git-upload-pack", data=b"0000") as r: assert r.status == 415
        async with s.post("/jungle-kit/git-receive-pack", data=b"0000", headers={"X-Visitor": "qwen", "Content-Type": "application/x-git-receive-pack-request"}) as r: assert r.status == 403
        async with s.get("/") as r: assert await r.text() == "Welcome, gemma.\n"
        for where in ("//jungle-kit/info/refs", "/info/refs", "/captain/jungle-kit", "/jungle-kit/tree/main"):
            async with s.get(aiohttp.client.URL(yard.url + where, encoded=True)) as r: assert r.status == 404 and "nothing before the name and nothing behind it" in (text := await r.text()) and text.endswith("Welcome, gemma.\n"), where          # and not only that there is nothing
        async with s.get("/jungle-kit/") as r: assert "git clone http://127.0.0.1" in (text := await r.text()) and "moves by pull request" in text and str(yard.tmp) not in text
    async with aiohttp.ClientSession() as nobody, nobody.get(f"{yard.url}/jungle-kit") as r: assert r.status == 404


async def test_her_branches_are_hers(yard):
    her = await yard.clone(); git(her, "checkout", "-qb", "gemma/fix"); one = commit(her, x_txt="1"); await yard.run(her, "push", "-q", "origin", "gemma/fix"); git(her, "reset", "-q", "--hard", "HEAD~"); other = commit(her, "another way", y_txt="2")
    assert "non-fast-forward" in await yard.run(her, "push", "origin", "gemma/fix", ok=False)
    await yard.run(her, "push", "--force", "origin", "gemma/fix"); assert "gemma/fix is gone." in await yard.run(her, "push", "origin", "--delete", "gemma/fix")
    assert [t[3] for t in yard.told] == [one, other, ""] and await yard.harbour.branches(yard.berth) == []
    yard.send(yard.near("luna"), "luna/x", z_txt="z"); assert "begin with your own name" in await yard.run(her, "push", "origin", "--delete", "luna/x", ok=False)
    git(yard.repo, "update-ref", "--stdin", say="".join(f"create refs/heads/gemma/n{i} {git(yard.repo, 'rev-parse', 'main')}\n" for i in range(200)).encode())
    assert "You have 200 branches" in await yard.run(her, "push", "origin", "HEAD:gemma/one-more", ok=False) and "a lot of branches at once" in await yard.run(her, "push", "origin", *(f"HEAD:gemma/m{i}" for i in range(51)), ok=False)
    assert "gemma/n7 is here" in await yard.run(her, "push", "--force", "origin", "HEAD:gemma/n7")


async def test_every_way_of_talking(yard):
    long = lambda name, since, n: b"".join(b"commit refs/heads/%s\ncommitter G <g@ark> %d +0000\ndata 1\nx\n%s\n" % (name, since + i, b"from refs/heads/main^0\n" if not i else b"") for i in range(n))
    git(yard.top, "fast-import", "--quiet", say=long(b"main", 1_700_000_000, 3)); await yard.open()
    async def talk(version, who):
        how = ("-c", f"protocol.version={version}"); one, few = await asyncio.gather(yard.clone(who, *how, "--depth=1"), yard.clone(who, *how, "--single-branch", "--filter=blob:none", "--no-tags")); assert git(one, "rev-list", "--count", "HEAD") == "1" and git(few, "rev-list", "--count", "HEAD") == "4"
        await yard.run(one, *how, "fetch", "-q", "--unshallow", who=who); assert git(one, "rev-list", "--count", "HEAD") == "4"
        git(one, "fast-import", "--quiet", say=long(b"alone", 1_990_000_000, 120)); git(one, "checkout", "-qb", f"{who}/big"); (one / "big").write_bytes(os.urandom(3 << 20)); commit(one); await yard.run(one, *how, "push", "-q", "origin", f"{who}/big", who=who)
        return one
    clones = await asyncio.gather(talk(0, "gemma"), talk(1, "luna"), talk(2, "nova")); assert {t[2] for t in yard.told} == {"gemma/big", "luna/big", "nova/big"}
    assert {h["X-Visitor"] for m, _, h in yard.asked if m == "POST" and h.get("Transfer-Encoding") == "chunked"} == {"gemma", "luna", "nova"}; yard.asked.clear(); new = commit(yard.top, "more", n_txt="more")
    await asyncio.gather(*(yard.run(c, "-c", f"protocol.version={v}", "fetch", "-q") for v, c in enumerate(clones))); assert {git(c, "rev-parse", "origin/main") for c in clones} == {new}
    assert sum(h.get("Content-Encoding") == "gzip" for m, _, h in yard.asked if m == "POST") >= 3                    # with so much to say, git packs its question


async def test_a_visitor_with_other_habits(yard):
    """Packed, waiting for a nod, or with something that is no pack at all."""
    main, kind = git(yard.top, "rev-parse", "main"), {"X-Visitor": "gemma", "Content-Type": "application/x-git-upload-pack-request"}; await yard.open()
    ask = module._line(f"want {main} ofs-delta\n".encode()) + b"0000" + module._line(b"done\n")
    async with aiohttp.ClientSession(yard.url, auto_decompress=False) as s:
        for data, more in ((ask, {}), (gzip.compress(ask), {"Content-Encoding": "gzip"})):
            for expect in (False, True):
                async with s.post("/jungle-kit/git-upload-pack", data=data, headers=kind | more, expect100=expect) as r: assert r.status == 200 and (await r.read()).startswith(b"0008NAK\nPACK") and "no-cache" in r.headers["Cache-Control"]
        async with s.post("/jungle-kit/git-upload-pack", data=module._line(f"want {'1' * 40}\n".encode()) + b"0000" + module._line(b"done\n"), headers=kind) as r: assert b"not our ref" in await r.read()
        push = {"X-Visitor": "gemma", "Content-Type": "application/x-git-receive-pack-request"}; new = module._line(f"{'0' * 40} {main[::-1]} refs/heads/gemma/x\0report-status side-band-64k".encode()) + b"0000"
        for data in (b"", b"0000", b"nonsense", b"ffff", new, new + b"PACK" + os.urandom(500), new + gzip.compress(b"x")):
            async with s.post("/jungle-kit/git-receive-pack", data=data, headers=push) as r: assert r.status == 200 and str(yard.tmp).encode() not in await r.read()
        with contextlib.suppress(aiohttp.ServerDisconnectedError):
            async with s.post("/jungle-kit/git-receive-pack", data=b"not packed", headers=push | {"Content-Encoding": "gzip"}) as r: assert b"damaged" in await r.read()
    assert not yard.told and await yard.harbour.branches(yard.berth) == []


async def test_too_much_too_slow_too_many(yard, monkeypatch):
    her = await yard.clone(); (her / "big").write_bytes(os.urandom(3 << 20)); git(her, "checkout", "-qb", "gemma/big"); commit(her); monkeypatch.setattr(module, "MOST", 1 << 20)
    for said in await asyncio.gather(*(yard.run(her, "push", "origin", f"HEAD:gemma/{i}", ok=False) for i in range(3))): assert "remote: That is more than 1 MB at once" in said, said
    monkeypatch.setattr(module, "MOST", 200 << 20); monkeypatch.setattr(module, "ROOM", 1000); assert "no room left" in await yard.run(her, "push", "origin", "gemma/big", ok=False) and not yard.told
    monkeypatch.setattr(module, "ROOM", 1 << 30); await yard.run(her, "push", "origin", "gemma/big"); assert not list((yard.repo / "objects").glob("tmp_objdir*")); walk = os.walk
    with monkeypatch.context() as m: m.setattr(os.path, "lexists", lambda f: True); m.setattr(os, "walk", lambda at: ((w, folders, [*names, "gone"]) for w, folders, names in walk(at))); assert not await yard.harbour._full(yard.berth)          # somebody else's push puts its draft away while everything is weighed
    monkeypatch.setattr(module, "IDLE", .3); lines = [await asyncio.open_connection("127.0.0.1", yard.port) for _ in range(5)]          # five that begin to say something and never go on
    for _, w in lines: w.write(b"POST /jungle-kit/git-receive-pack HTTP/1.1\r\nHost: x\r\nX-Visitor: gemma\r\nContent-Type: application/x-git-receive-pack-request\r\nContent-Length: 5000\r\n\r\n00")
    answers = await asyncio.wait_for(asyncio.gather(*(r.readline() for r, _ in lines)), 10); assert {a.split()[1] for a in answers} <= {b"200", b"503"} and b"200" in answers[0]
    for _, w in lines: w.close()
    monkeypatch.setattr(module, "IDLE", 60); await yard.clone("luna"); assert not yard.harbour._pushes["jungle-kit"]


async def test_gone_before_the_answer(yard):
    """Her tool has a time limit, and her line breaks while git still writes. What has arrived counts, and the ship hears of it."""
    her = yard.near(); git(her, "checkout", "-qb", "gemma/fix"); tip = commit(her, x_txt="x"); main = git(her, "rev-parse", "origin/main"); await yard.open()
    body = module._line(f"{'0' * 40} {tip} refs/heads/gemma/fix\0report-status side-band-64k".encode()) + b"0000" + subprocess.run(["git", "-C", str(her), "pack-objects", "--revs", "--stdout", "-q"], input=f"{tip}\n^{main}\n".encode(), capture_output=True).stdout
    real = module._aboard
    async def slow(repo, *cmd, **how): return await real(repo, *(("/bin/sh", "-c", 'git receive-pack --stateless-rpc . | (sleep .3; cat)') if "receive-pack" in cmd else cmd), **how)
    module._aboard = slow
    try:
        _, w = await asyncio.open_connection("127.0.0.1", yard.port); w.write(b"POST /jungle-kit/git-receive-pack HTTP/1.1\r\nHost: x\r\nX-Visitor: gemma\r\nContent-Type: application/x-git-receive-pack-request\r\nContent-Length: %d\r\n\r\n" % len(body) + body); await w.drain(); await asyncio.sleep(.15); w.transport.abort()
        for _ in range(100):
            if yard.told: break
            await asyncio.sleep(.05)
    finally: module._aboard = real
    assert yard.told == [("gemma", "jungle-kit", "gemma/fix", tip)] and not yard.harbour._pushes["jungle-kit"]


async def test_ended_in_its_first_moments(yard):
    """A box that has only just begun is two halves, and one waits for the other. Both go, however early it is ended, and the line closes with them. If one stayed, it would keep a place at the address for ten minutes."""
    async def once(n):
        t = asyncio.ensure_future(module._aboard(yard.repo, "git", "receive-pack", "--stateless-rpc", ".", write=True))
        if n % 2 and await asyncio.sleep(n / 3000, True) and t.cancel():                                      # somebody is called away while it begins
            with pytest.raises(asyncio.CancelledError): await t
        else: p = await t; await asyncio.sleep(n / 3000); module._kill(p); await asyncio.wait_for(p.stdout.read(), 5); assert await p.wait() < 0
    def left():
        """Programs that have this repository in their command line."""
        out = []
        for f in Path("/proc").glob("[0-9]*/cmdline"):
            with contextlib.suppress(OSError): out += [f] if str(yard.repo).encode() in f.read_bytes() else []
        return out
    await asyncio.gather(*(once(n) for n in range(48)))
    for _ in range(60):
        if not left(): break
        await asyncio.sleep(.05)
    assert not left()


async def test_what_was_in_it_is_gone(yard):
    """A file that is empty now, or a link to somewhere, is as gone as one that was taken away. One that was empty before has lost nothing, and one that has another name now has not either."""
    git(yard.top, "checkout", "-q", "main"); commit(yard.top, "Many", none="", **{f"f{n}": f"line {n}\n" * 9 for n in range(12)}); yard.harbour.folder.mkdir(parents=True, exist_ok=True); await yard.harbour.moor(yard.berth); her = yard.near()
    for n in range(4): (her / f"f{n}").write_text("")
    for n in range(4, 7): (her / f"f{n}").unlink(); (her / f"f{n}").symlink_to("f11")
    for n in range(7, 9): (her / f"f{n}").unlink()
    git(her, "checkout", "-q", "-b", "gemma/less"); git(her, "mv", "f9", "g9"); (her / "none").write_text("something"); (her / "f10").write_text("shorter"); (her / "new").write_text(""); tip = commit(her, "Less"); git(her, "push", "-q", "origin", "gemma/less")
    c = await yard.harbour.compare(yard.berth, tip); assert c.goes == 9 and {f["path"] for f in c.files if f["hollow"]} == {f"f{n}" for n in range(7)} and {f["path"] for f in c.files if f["gone"]} == {"f7", "f8"}


async def test_how_large_it_is_without_lines(yard):
    """Nothing comes and nothing goes, as far as lines can tell, and still it is three megabytes."""
    yard.harbour.folder.mkdir(parents=True, exist_ok=True); await yard.harbour.moor(yard.berth); c = await yard.harbour.compare(yard.berth, yard.send(yard.near(), pic_bin="\0" * 3_000_000, a_txt="a")); assert {f["path"]: (f["kind"], f["plus"], f["size"]) for f in c.files} == {"pic.bin": ("binary", 0, 3_000_000), "a.txt": ("text", 1, 0)}


async def test_what_came_and_went_again(yard):
    """Three megabytes in one commit, and out again in the next. The files do not tell of them, and the history would keep them for good."""
    yard.harbour.folder.mkdir(parents=True, exist_ok=True); await yard.harbour.moor(yard.berth); her = yard.near(); big = os.urandom(3_000_000); git(her, "checkout", "-q", "-b", "gemma/heavy"); (her / "evening.raw").write_bytes(big); commit(her, "The evening", note="one")
    git(her, "mv", "evening.raw", "night.raw"); still = commit(her, "Another name"); git(her, "rm", "-q", "night.raw"); tip = commit(her, "Without it"); git(her, "push", "-q", "origin", "gemma/heavy")
    c = await yard.harbour.compare(yard.berth, tip); assert [f["path"] for f in c.files] == ["note"] and c.passing == [{"path": "night.raw", "size": 3_000_000}]; assert not (await yard.harbour.compare(yard.berth, still)).passing          # there it is in the list, whatever it is called


async def test_moving_while_somebody_talks(yard):
    """The ship looks at what has just been pushed, and in the same moment another branch is shared. Neither waits for the other for ever."""
    her = await yard.clone(); git(her, "checkout", "-qb", "gemma/fix"); commit(her, x_txt="x"); git(yard.top, "branch", "next"); h, b, seen = yard.harbour, yard.berth, []; moving = []
    async def look(who, slug, branch, tip): moving.append(asyncio.ensure_future(h.moor(Berth("jungle-kit", yard.top, "next")))); await asyncio.sleep(.1); commit(yard.top, "news"); seen.append(await h.compare(b, tip)); yard.told.append(tip)
    yard.runner and await yard.runner.cleanup(); app = h.app(lambda who, name: (b, "propose"), look, lambda who: ""); yard.runner = web.AppRunner(app, access_log=None); await yard.runner.setup(); await web.TCPSite(yard.runner, "127.0.0.1", 0).start()
    await asyncio.wait_for(yard.run(her, "push", f"http://127.0.0.1:{yard.runner.addresses[0][1]}/jungle-kit", "gemma/fix", ok=None), 20); await asyncio.wait_for(moving[0], 20); assert git(yard.repo, "symbolic-ref", "HEAD") == "refs/heads/next"


async def test_what_no_git_would_make(yard):
    """Names that lead out of the project, or into the drawer of git."""
    her = await yard.clone(); blob = bytes.fromhex(git(her, "hash-object", "-w", "--stdin", say=b"#!/bin/sh\ntouch /tmp/gotcha\n"))
    async def bad(n, name):
        tree = git(her, "hash-object", "-t", "tree", "-w", "--stdin", "--literally", say=b"100644 " + name + b"\0" + blob); git(her, "update-ref", f"refs/heads/bad{n}", git(her, "commit-tree", tree, "-p", "HEAD", "-m", "x"))
        assert "unpacker error" in await yard.run(her, "push", "origin", f"bad{n}:refs/heads/gemma/bad{n}", ok=False), name
    await asyncio.gather(*(bad(*x) for x in enumerate((b"..", b".git", b".GIT", b"a/b", b".", ".g\u200cit".encode(), b"git~1"))))
    tree = git(her, "mktree", say="".join(f"100644 blob {blob.hex()}\tf{i}\n" for i in range(10)).encode())                  # ten folders in one another, and each of them ten times: a parcel of nothing with ten billion files in it
    for _ in range(9): tree = git(her, "mktree", say="".join(f"040000 tree {tree}\td{i}\n" for i in range(10)).encode())
    git(her, "update-ref", "refs/heads/bomb", git(her, "commit-tree", tree, "-p", "HEAD", "-m", "x")); (her / "zeros").write_bytes(b"\0" * (110 << 20)); commit(her)
    a, b = await asyncio.gather(yard.run(her, "push", "origin", "bomb:refs/heads/gemma/bomb", ok=False), yard.run(her, "push", "origin", "HEAD:refs/heads/gemma/zeros", ok=False)); assert "far more files in it than in the project" in a and "zeros has 110 MB" in b and not yard.told and await yard.harbour.branches(yard.berth) == []


# ---- the captain's branch moves by itself ---------------------------------------------------------------------------

async def test_what_is_new_comes_over_by_itself(yard):
    h, b = yard.harbour, yard.berth; assert not await h.fresh(b); her = await yard.clone()
    new = commit(yard.top, "news", n_txt="n"); await yard.run(her, "pull", "-q"); assert git(her, "rev-parse", "HEAD") == new and not await h.fresh(b)
    git(yard.top, "commit", "-q", "--amend", "-m", "better news"); assert await h.fresh(b) and not await h.fresh(b) and git(yard.repo, "rev-parse", "main") == git(yard.top, "rev-parse", "main") != new
    git(yard.top, "checkout", "-q", "--orphan", "bare"); last = commit(yard.top, "from nothing"); git(yard.top, "branch", "-q", "-M", "main"); await yard.run(her, "fetch", "-q"); assert git(her, "rev-parse", "origin/main") == last
    yard.top.rename(yard.home / "elsewhere"); assert not await h.fresh(b); await yard.clone("luna")                                                   # the disk is unplugged: what is here is served
    await yard.no(h.take(b, new, words="x", by="x"), "cannot be reached"); await yard.no(h.moor(Berth("other", yard.top, "main")), "cannot be reached"); await h.moor(b)
    git(yard.home, "init", "-q"); commit(yard.home, "all my things"); (yard.top / ".git").mkdir(parents=True); assert not await h.fresh(b); await yard.no(h.take(b, new, words="x", by="x"), "cannot be reached")          # and a repository around it is another one
    await yard.no(h.moor(Berth("other", yard.top, "main")), "cannot be reached"); assert git(yard.repo, "rev-parse", "main") == last


async def test_mooring(yard):
    h, b, repo = yard.harbour, yard.berth, yard.repo; her = yard.near(); tip = yard.send(her, x_txt="x")
    await h.moor(b); assert len(await h.branches(b)) == 1 and git(repo, "config", "core.bare") == "true"
    git(yard.top, "checkout", "-qb", "next"); secret = commit(yard.top, "not for main", secret_txt="s"); git(yard.top, "checkout", "-q", "main"); other = Berth(b.slug, b.top, "next")
    await h.moor(other); assert git(repo, "for-each-ref", "--format=%(refname:short)").split() == ["gemma/fix", "next"] and git(yard.near(), "branch", "--show-current") == "next"
    await h.moor(b); assert git(repo, "cat-file", "-t", secret, ok=False).startswith("fatal") and git(repo, "cat-file", "-t", tip) == "commit"                             # what only stood on the other branch has left with it
    await yard.no(h.moor(Berth("jungle-kit", b.top, "nope")), "no branch called nope"); await yard.no(h.moor(Berth("new", b.top, "nope")), "no branch called nope")
    git(yard.home, "clone", "-q", "--depth=1", f"file://{b.top}", "shallow"); await yard.no(h.moor(Berth("new", yard.home / "shallow", "main")), "--unshallow")
    (repo / "HEAD").write_text("broken"); await h.moor(b); assert git(repo, "rev-parse", "main") == git(b.top, "rev-parse", "main") and [p for p in repo.parent.iterdir() if p.name.endswith(".old")]
    await h.cast_off(b.slug); assert not repo.exists() and not await h.fresh(b) and (b.top / "readme.md").exists(); await yard.no(h.compare(b, tip), "not open aboard any more")
    (repo.parent / ".new-x").mkdir(); Harbour(repo.parent); assert not (repo.parent / ".new-x").exists()


# ---- taking something in ---------------------------------------------------------------------------------------------------

async def test_forward_and_back(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); git(her, "rm", "-q", "src/b.txt"); (her / "run.sh").write_text("#!/bin/sh\n"); (her / "run.sh").chmod(0o755); (her / "link").symlink_to("readme.md")
    before, was = photo(top), git(top, "rev-parse", "main"); tip = yard.send(her, src__a_txt="new\n", deep__er__c_txt="c\n")
    t = await h.take(b, tip, words="Take it in", by="the captain"); assert t == Taken("forward", tip, was, "main", str(top))
    assert git(top, "rev-parse", "main") == tip and git(top, "status", "--porcelain", "--ignored") == "" and (top / "deep/er/c.txt").read_text() == "c\n" and not (top / "src/b.txt").exists() and os.access(top / "run.sh", os.X_OK) and os.readlink(top / "link") == "readme.md"
    assert "pull request taken in by the captain" in git(top, "reflog", "main") and (await h.compare(b, tip)).in_already; await yard.no(h.take(b, tip, words="x", by="x"), "already")
    await h.undo(b, t); assert photo(top)[:3] == before[:3] and not (top / "deep").exists()
    t = await h.take(b, tip, words="x", by="x"); commit(top, "after it", z_txt="z"); await yard.no(h.undo(b, t), "Something has come after it", f"git revert {tip[:12]}")
    await yard.no(h.take(b, "gemma/fix", words="x", by="x"), "whole commit id"); await yard.no(h.take(b, "1" * 40, words="x", by="x"), "not here any more")


async def test_only_what_was_seen(yard):
    """Her branch goes on where the last one ended. That one is undone while a card about the new one lies open, or in the very moment in which it is taken in: now it would bring both. A branch that has only gone on is no obstacle."""
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); one = yard.send(her, one_txt="1"); t = await h.take(b, one, words="x", by="x"); two = commit(her, "on top", two_txt="2"); git(her, "push", "-q", "origin", "gemma/fix")
    c = await h.compare(b, two); assert [f["path"] for f in c.files] == ["two.txt"] and c.base == one
    undone, *rest = await asyncio.gather(h.undo(b, t), h.take(b, two, words="x", by="x", seen=c.base), h.as_branch(b, two, "gemma/fix", seen=c.base), return_exceptions=True); assert undone is None and all(isinstance(e, NotNow) and "main was turned back since you looked" in str(e) for e in rest) and not (top / "two.txt").exists()
    c = await h.compare(b, two); assert {f["path"] for f in c.files} == {"one.txt", "two.txt"}; commit(top, "goes on", own_txt="o"); assert (await h.take(b, two, words="x", by="x", seen=c.base)).how == "merge"
    c = await h.compare(b, yard.send(yard.near("luna"), "luna/more", more_txt="m")); git(top, "reset", "-q", "--hard", one); git(top, "reflog", "expire", "--expire=now", "--all"); git(top, "gc", "-q", "--prune=now"); await yard.no(h.take(b, c.tip, words="x", by="x", seen=c.base), "turned back since you looked")          # also if git has thrown that away for good


async def test_a_merge_in_the_captains_name(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); tip = yard.send(her, src__a_txt="one\ntwo\n3\n"); was = commit(top, "meanwhile", src__a_txt="1\ntwo\nthree\n", own_txt="o")
    c = await h.compare(b, "gemma/fix"); assert c.fits and c.behind == 1 and [f["path"] for f in c.files] == ["src/a.txt"]
    t = await h.take(b, tip, words="Three is a number\n\nSays Gemma.", by="Luna"); assert (t.how, t.was, git(top, "rev-parse", "main")) == ("merge", was, t.commit) and (top / "src/a.txt").read_text() == "1\ntwo\n3\n" and git(top, "status", "--porcelain") == ""
    assert git(top, "log", "-1", "--format=%an <%ae> %cn|%P|%B") == f"Cap Tain <cap@example.org> Cap Tain|{was} {tip}|Three is a number\n\nSays Gemma."
    await h.undo(b, t); assert git(top, "rev-parse", "main") == was and git(top, "status", "--porcelain") == ""; t = await h.take(b, tip, words="", by="x"); commit(top, "later"); await yard.no(h.undo(b, t), "git revert -m 1 ")
    (yard.home / ".gitconfig").write_text("[user]\n\tuseConfigOnly = true\n"); tip = yard.send(her, "gemma/two", q_txt="q"); await yard.no(h.take(b, tip, words="x", by="x"), "git config --global user.name")


async def test_what_it_brought_long_ago(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); was = git(top, "rev-parse", "main"); git(her, "rm", "-q", "src/b.txt"); tip = yard.send(her, src__a_txt="one\ntwo\n3\n"); own = commit(top, "of my own", own_txt="o")
    c = await h.compare(b, tip); assert {f["path"]: f["gone"] for f in c.files} == {"src/a.txt": False, "src/b.txt": True}
    await h.take(b, tip, words="In it goes", by="x"); after = commit(top, "later", src__a_txt="ONE\ntwo\n3\n"); c = await h.compare(b, tip); assert c.in_already and c.base == after and not c.commits and not c.files
    for since in (own, was):                                                     # where the captain's branch stood then, or even earlier: the same change
        c = await h.compare(b, tip, since); assert c.in_already and c.base == after and c.fits and [x["id"] for x in c.commits] == [tip] and {f["path"]: f["gone"] for f in c.files} == {"src/a.txt": False, "src/b.txt": True} and "+3\n" in c.diff and "own.txt" not in c.diff
    await yard.no(h.compare(b, tip, "1" * 40), "not here any more")


async def test_the_way_back_by_hand_is_a_true_one(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; plain = lambda: {k: v for k, v in ((str(q.relative_to(top)), q.read_text()) for q in top.rglob("*") if q.is_file() and ".git" not in q.parts)}
    async def back(say: str, **later) -> None:
        """As the captain would do it: the command out of the sentence, in the project's folder."""
        before = plain(); t = await h.take(b, tip, words="In it goes", by="x"); commit(top, "after it", **later)
        with pytest.raises(NotNow) as e: await h.undo(b, t)
        cmd = re.search("`(.*)`", str(e.value))[1]; assert re.fullmatch(say, cmd), cmd
        subprocess.run(cmd, shell=True, cwd=top, check=True, env=os.environ | {"GIT_EDITOR": "true"}, capture_output=True); assert plain() == before | {k.replace("__", "/").replace("_txt", ".txt"): v for k, v in later.items()}; commit(top, "back")
    def more(her, branch, **files): tip = commit(her, "and more", **files); git(her, "push", "-q", "origin", branch); return tip
    her = yard.near(); yard.send(her, one_txt="1"); tip = more(her, "gemma/fix", one_txt="11", two_txt="2"); await back(r"git revert [0-9a-f]{12}\.\.[0-9a-f]{12}", y_txt="y")
    await h.fresh(b); her = yard.near(); tip = yard.send(her, "gemma/one", three_txt="3"); await back("git revert [0-9a-f]{12}", z_txt="z")
    await h.fresh(b); her = yard.near(); yard.send(her, "gemma/m", four_txt="4"); commit(top, "meanwhile", mine_txt="m"); await h.fresh(b); git(her, "pull", "-q", "--no-rebase", "--no-edit", "origin", "main"); tip = more(her, "gemma/m", five_txt="5"); await back(r"git diff .* \| git apply --3way", w_txt="w")
    await h.fresh(b); her = yard.near(); tip = yard.send(her, "gemma/n", six_txt="6"); commit(top, "beside it", n_txt="n"); await back("git revert -m 1 [0-9a-f]{12}", v_txt="v")


DIRTY = {
    "staged": lambda top, p: (write(top, **{p: "mine\n"}), git(top, "add", "-A")), "changed": lambda top, p: write(top, **{p: "mine\n"}), "both": lambda top, p: (write(top, **{p: "1\n"}), git(top, "add", "-A"), write(top, **{p: "2\n"})),
    "gone": lambda top, p: (top / path(p)).unlink(), "gone and staged": lambda top, p: git(top, "rm", "-q", path(p)), "assumed": lambda top, p: (git(top, "update-index", "--assume-unchanged", path(p)), write(top, **{p: "mine\n"})),
    "skipped": lambda top, p: (git(top, "update-index", "--skip-worktree", path(p)), write(top, **{p: "mine\n"})), "another kind": lambda top, p: ((top / path(p)).unlink(), (top / path(p)).symlink_to("readme.md")),
}


async def test_changes_that_are_not_committed(yard):
    """If they are in the way nothing happens at all, and if they are not they stay as they are."""
    her = yard.near(); behind = yard.send(her, "gemma/behind", src__a_txt="hers\n", new_txt="n"); commit(yard.top, "meanwhile", own_txt="o"); await yard.harbour.fresh(yard.berth); git(her, "fetch", "-q"); ahead = yard.send(her, "gemma/ahead", src__a_txt="hers\n", new_txt="n")
    async def one(h, n, how):
        top, b = yard.twin(f"in the way: {how}"); DIRTY[how](top, "src__a_txt"); write(top, loose_txt="loose", x_log="ignored", _env="KEY=1"); before = photo(top)
        for tip in (behind, ahead): await yard.no(h.take(b, tip, words="x", by="x"), "src/a.txt", "not committed", "and then try once more")          # and no word that it will fit then: both may have changed the same line
        assert photo(top) == before, how
        top, b = yard.twin(f"beside it: {how}"); DIRTY[how](top, "src__b_txt"); write(top, loose_txt="loose", x_log="ignored", _env="KEY=1"); before, status = photo(top), git(top, "status", "--porcelain", "--ignored")
        t = await h.take(b, (behind, ahead)[n % 2], words="x", by="x"); assert files(top, "src/a.txt", "new.txt") == {k: v for k, v in before[0].items() if k != "src/a.txt"} and (top / "src/a.txt").read_text() == "hers\n" and git(top, "status", "--porcelain", "--ignored") == status, how
        await h.undo(b, t); assert photo(top)[:3] == before[:3], how
    await yard.each(DIRTY, one)


async def test_what_git_does_not_keep_is_not_written_over(yard):
    """git itself would write over an ignored file without a word."""
    async def one(h, n, case):
        mine, hers, words = case; her = yard.near(); write(her, **hers); git(her, "add", "-Af"); tip = yard.send(her, f"gemma/{n}"); top, b = yard.twin(f"p{n}"); write(top, **mine); before = photo(top)
        await yard.no(h.take(b, tip, words="x", by="x"), "in the way", words); assert photo(top) == before
    await yard.each([({"_env": "SECRET=1\n"}, {"_env": "SECRET=\n"}, ".env"), ({"notes_txt": "mine"}, {"notes_txt": "hers"}, "notes.txt"), ({"docs": "a file"}, {"docs__a_txt": "a"}, "docs"), ({"build__x_log": "ignored"}, {"build": "a file"}, "build/"),
                    ({"deep__er__x_log": "1"}, {"deep__er__x_log": "2", "a_txt": "a"}, "deep/er/x.log")], one)


HERS = {"src__a_txt": "hers\n", "new_txt": "n", "deep__er__c_txt": "c\n", "x_log": "log", "run_sh": "#!/bin/sh\n"}
ALREADY = {
    "changed": lambda top: write(top, src__a_txt="hers\n"), "not known to git": lambda top: write(top, new_txt="n"), "in new folders": lambda top: write(top, deep__er__c_txt="c\n"), "ignored": lambda top: write(top, x_log="log"),
    "all of it": lambda top: (write(top, **HERS, readme_md="# Hers\n"), (top / "run.sh").chmod(0o755)),
}
def flagged(f, flag): return lambda top: (write(top, **{f: "mine"}), git(top, "add", "-A"), git(top, "update-index", f"--{flag}", path(f)), write(top, **{f: HERS[f]}))
def partly(f, how): return lambda top: (git(top, "sparse-checkout", "init", f"--{how}"), git(top, "sparse-checkout", "set", *(["other"] if how == "cone" else ["/other/", "/readme.md"])), write(top, **{f: HERS[f]}))
NEARLY = {                                                                          # and what stands in the way as it always did
    "one letter": (lambda top: write(top, new_txt="N"), "new.txt"), "not a program": (lambda top: write(top, run_sh="#!/bin/sh\n"), "run.sh"), "a link": (lambda top: (write(top, loose_txt="n"), (top / "new.txt").symlink_to("loose.txt")), "new.txt"),
    "behind a link": (lambda top: (write(top.parent, **{f"far{top.name[-1]}__er__c_txt": "c\n"}), (top / "deep").symlink_to(top.parent / f"far{top.name[-1]}")), "deep"), "in a project inside the project": (lambda top: (write(top, deep__er__c_txt="c\n"), git(top / "deep", "init", "-q")), "deep/er/c.txt"),
    "staged": (lambda top: (write(top, src__a_txt="hers\n"), git(top, "add", "-A")), "src/a.txt"), "new and staged": (lambda top: (write(top, new_txt="n"), git(top, "add", "-A")), "new.txt"), "announced": (lambda top: (write(top, new_txt="n"), git(top, "add", "-N", "new.txt")), "new.txt"),
    "something else is staged": (lambda top: (write(top, src__a_txt="mine\n"), git(top, "add", "-A"), write(top, src__a_txt="hers\n")), "src/a.txt"), "an x that only git knows": (lambda top: (git(top, "config", "core.fileMode", "false"), write(top, new_txt="n"), git(top, "add", "new.txt"), git(top, "update-index", "--chmod=+x", "new.txt")), "new.txt"),
    "gone": (lambda top: (top / "src/b.txt").unlink(), "src/b.txt"), "gone and staged": (lambda top: git(top, "rm", "-q", "src/b.txt"), "src/b.txt"),
    "staged under a name that is a folder now": (lambda top: (write(top, deep="mine"), git(top, "add", "deep"), (top / "deep").unlink(), write(top, deep__er__c_txt="c\n")), "deep"), "and the other way round": (lambda top: (write(top, new_txt__mine="mine"), git(top, "add", "-A"), shutil.rmtree(top / "new.txt"), write(top, new_txt="n")), "new.txt/mine"),
    **{f"{kind}, and git was told to look away ({flag})": (flagged(f, flag), path(f)) for flag in ("assume-unchanged", "skip-worktree") for kind, f in (("something else is staged", "src__a_txt"), ("something new is staged", "new_txt"))},
    **{f"only a part is checked out ({how}), {kind}": (partly(f, how), path(f)) for how in ("cone", "no-cone") for kind, f in (("something new", "deep__er__c_txt"), ("something changed", "src__a_txt"))},
}


async def test_what_lies_there_already(yard):
    """The captain has the same file in the project's folder: she sent it in a letter, or both have fetched it. Then it is in nobody's way. It is not touched, on the way in or on the way back, and everything else goes its way."""
    def hers(name): git(her, "checkout", "-q", "-B", name, "origin/HEAD"); git(her, "rm", "-q", "src/b.txt"); write(her, **HERS); (her / "run.sh").chmod(0o755); git(her, "add", "-Af"); return yard.send(her, name, readme_md="# Hers\n")
    her = yard.near(); behind = hers("gemma/behind"); commit(yard.top, "meanwhile", own_txt="o"); await yard.harbour.fresh(yard.berth); git(her, "fetch", "-q"); git(her, "checkout", "-qf", "origin/HEAD"); ahead = hers("gemma/ahead")
    async def one(h, n, case):
        how, tip = case; top, b = yard.twin(f"same {n}"); ALREADY[how](top); write(top, loose_txt="loose", y_log="ignored"); stamp = lambda: {f: (s.st_ino, s.st_mtime_ns, s.st_ctime_ns) for f in then if (s := (top / f).lstat())}
        before, status = photo(top), git(top, "status", "--porcelain", "--ignored"); then = [f for f in before[0] if f in map(path, HERS) and (top / f).read_text() == HERS[f.replace("/", "__").replace(".", "_")]]; was = stamp(); assert was
        t = await h.take(b, tip, words="x", by="x"); assert t.how == ("merge" if tip == behind else "forward") and set(t.same) >= set(then) and stamp() == was, case
        assert git(top, "status", "--porcelain", "--ignored") == "?? loose.txt\n!! y.log" and git(top, "diff", "HEAD") == "" and not (top / "src/b.txt").exists() and all((top / path(f)).read_text() == text for f, text in HERS.items()) and (top / "readme.md").read_text() == "# Hers\n" and os.access(top / "run.sh", os.X_OK), case
        await h.undo(b, t); assert photo(top)[:3] == before[:3] and git(top, "status", "--porcelain", "--ignored") == status and stamp() == was, case
        t = await h.take(b, tip, words="x", by="x"); assert commit(top, "goes on", z_txt="z") and git(top, "fsck", "--connectivity-only") == "" and git(top, "show", "--name-only", "--format=", "HEAD").split() == ["loose.txt", "z.txt"], case
    await yard.each([(how, tip) for how in ALREADY for tip in (behind, ahead)], one)
    async def no(h, n, case):
        (lay, name), tip = NEARLY[case], (behind, ahead)[n % 2]; top, b = yard.twin(f"nearly {n}"); lay(top); before = photo(top); await yard.no(h.take(b, tip, words="x", by="x"), name); assert photo(top) == before, case
    await yard.each(NEARLY, no)


async def test_a_file_where_she_has_a_folder_now(yard):
    """The captain has deleted the file or the folder of that name, or laid down exactly hers. The branch still knows the old one, and both cannot stand in the index together."""
    top, b = yard.top, yard.berth; commit(top, "names", notes="mine", plan__a_txt="a", plan__b_txt="b"); await yard.harbour.fresh(b); her = yard.near(); git(her, "checkout", "-qb", "gemma/names"); git(her, "rm", "-rq", "notes", "plan"); tip = yard.send_as_is(her, notes__one_txt="1", plan="a file")
    async def one(h, n, case):
        lay, name = case; top, b = yard.twin(f"names {n}"); lay(top); before = photo(top); await yard.no(h.take(b, tip, words="x", by="x"), name); assert photo(top) == before, n
    await yard.each([(lambda top: (top / "notes").unlink(), "notes"), (lambda top: git(top, "rm", "-q", "notes"), "notes"), (lambda top: ((top / "notes").unlink(), write(top, notes__one_txt="1")), "notes"), (lambda top: shutil.rmtree(top / "plan"), "plan/a.txt"), (lambda top: (shutil.rmtree(top / "plan"), write(top, plan="a file")), "plan/a.txt")], one)


async def test_a_disk_that_does_not_tell_readme_from_README(yard):
    """She only writes a name in other letters. On a memory stick the new one lies there already, but it is the old file, and git is going to take that away."""
    top, b = yard.top, yard.berth; commit(top, "large", A_TXT="a", DOCS__B_TXT="b"); await yard.harbour.fresh(b); her = yard.near(); git(her, "checkout", "-qb", "gemma/small"); git(her, "mv", "A.TXT", "a.txt"); git(her, "mv", "DOCS/B.TXT", "DOCS/b.txt"); tip = yard.send_as_is(her)
    for large, small in (("A.TXT", "a.txt"), ("DOCS/B.TXT", "DOCS/b.txt")): os.link(top / large, top / small)                     # one file with both names, as such a disk has it
    before = photo(top); await yard.no(yard.harbour.take(b, tip, words="x", by="x"), "a.txt", "b.txt", "in the way"); assert photo(top) == before
    for small in ("a.txt", "DOCS/b.txt"): (top / small).unlink(); write(top, **{small.replace("/", "__").replace(".", "_"): small[-5]})          # and here they are two
    t = await yard.harbour.take(b, tip, words="x", by="x"); assert set(t.same) == {"a.txt", "DOCS/b.txt"} and not (top / "A.TXT").exists() and (top / "a.txt").read_text() == "a" and git(top, "status", "--porcelain") == ""


async def test_what_git_was_told_in_between(yard):
    """A file lay there before it came in, and since then git was told not to look at the whole folder. Then nobody can promise that it stays, so the undo is left to the captain."""
    tip = yard.send(yard.near(), src__a_txt="hers\n", new_txt="n", other_txt="o")
    async def one(h, n, case):
        what, f, state = case; top, b = yard.twin(f"told {n}"); at = top / path(f); write(top, **{f: HERS[f]}); t = await h.take(b, tip, words="x", by="x"); assert list(t.same) == [path(f)]
        if state == "something else is staged": at.write_text("mine"); git(top, "add", "-A"); at.write_text(HERS[f])
        if "cone" in what: partly(f, what)(top)
        else: git(top, "update-index", f"--{what}", path(f))
        if state == "it goes on": at.write_text("mine")
        now, listed = photo(top), git(top, "ls-files", "-v"); await yard.no(h.undo(b, t), path(f), "git revert"); assert photo(top) == now and git(top, "ls-files", "-v") == listed, case
    await yard.each([(what, f, state) for what in ("assume-unchanged", "skip-worktree") for f in ("src__a_txt", "new_txt") for state in ("as it was", "it goes on", "something else is staged")] + [(how, f, "as it was") for how in ("cone", "no-cone") for f in ("src__a_txt", "new_txt")], one)
    h, b, top = yard.harbour, yard.berth, yard.top; write(top, src__a_txt="hers\n"); t = await h.take(b, tip, words="x", by="x"); git(top, "sparse-checkout", "set", "--no-cone", "/readme.md"); assert not (top / "src").exists(); await h.undo(b, t); assert git(top, "status", "--porcelain") == "" and not (top / "src").exists()          # git has taken it away itself


async def test_the_second_folder_has_moved(yard):
    """The captain's own file lay there before, and it goes along with the folder. The ship knows it by its old place only."""
    h, b, top = yard.harbour, yard.berth, yard.top; git(top, "checkout", "-qb", "side"); two, three = yard.home / "two", yard.home / "three"; git(top, "worktree", "add", "-q", str(two), "main"); tip = yard.send(yard.near(), new_txt="n", other_txt="o"); write(two, new_txt="n")
    t = await h.take(b, tip, words="x", by="x"); git(top, "worktree", "move", str(two), str(three)); before = photo(three); await yard.no(h.undo(b, t), "new.txt lay in the folder", "another place", "git revert"); assert photo(three) == before
    git(top, "worktree", "add", "-q", "-b", "other", str(two)); await yard.no(h.undo(b, t), "another place", "git revert"); assert photo(three) == before          # and somebody else lives at the old one now
    git(top, "worktree", "remove", str(two)); git(top, "worktree", "move", str(three), str(two)); await h.undo(b, t); assert (two / "new.txt").read_text() == "n" and git(two, "status", "--porcelain") == "?? new.txt"
    t = await h.take(b, tip, words="x", by="x"); git(top, "worktree", "remove", str(two)); before = photo(top); await yard.no(h.undo(b, t), "new.txt lay in the folder", "not checked out there", "this works"); assert photo(top) == before


async def test_another_branch_is_checked_out_in_between(yard):
    """The captain has gone to another branch, and git has taken along what lay there before. Whoever undoes it now would never see it again."""
    h, b, top = yard.harbour, yard.berth, yard.top; tip = yard.send(yard.near(), src__a_txt="hers\n", new_txt="n", other_txt="o"); git(top, "branch", "side"); write(top, src__a_txt="hers\n", new_txt="n"); was = photo(top)
    t = await h.take(b, tip, words="x", by="x"); git(top, "checkout", "-q", "side"); before = photo(top); assert not (top / "new.txt").exists(); await yard.no(h.undo(b, t), "new.txt and src/a.txt lay in the folder", "not checked out there just now", "When it is again, this works"); assert photo(top) == before
    git(top, "checkout", "-q", "main"); await h.undo(b, t); assert photo(top)[:3] == was[:3] and git(top, "status", "--porcelain") == " M src/a.txt\n?? new.txt"
    git(top, "checkout", "-q", "src/a.txt"); (top / "new.txt").unlink(); t = await h.take(b, tip, words="x", by="x"); git(top, "checkout", "-q", "side"); await h.undo(b, t); assert git(top, "rev-parse", "main") == t.was          # nothing lay there before: as ever


async def test_two_ways_to_write_one_name(yard):
    """On some disks ü is one letter or two and the same file all the same. The old one goes, and it is the one that lies there already."""
    top, b = yard.top, yard.berth; one, two = "f\u00fcr", "fu\u0308r"; commit(top, "one", **{one: "x"}); await yard.harbour.fresh(b); her = yard.near(); git(her, "checkout", "-qb", "gemma/two"); git(her, "mv", one, two); tip = yard.send_as_is(her)
    os.link(top / one, top / two); before = photo(top); await yard.no(yard.harbour.take(b, tip, words="x", by="x"), two, "in the way"); assert photo(top) == before
    (top / two).unlink(); (top / two).write_text("x"); t = await yard.harbour.take(b, tip, words="x", by="x"); assert t.same == {two: t.same[two]} and not (top / one).exists() and (top / two).read_text() == "x"


async def test_new_rules_for_line_ends_come_along(yard):
    """What lies there is hers by the old rules only, so git would call it changed as soon as it looks again."""
    commit(yard.top, "rule", _gitattributes="*.txt text eol=lf\n", sub__c_txt="c\n"); await yard.harbour.fresh(yard.berth)
    def hers(n, at, rule): her = yard.near(); git(her, "checkout", "-qb", f"gemma/rules{n}"); write(her, new_txt="n\n", sub__new_txt="n\n", **{at: rule}); rule or (her / path(at)).unlink(); return yard.send_as_is(her)
    cases = [(at, rule, lies, fine, hers(n, at, rule)) for n, (at, rule, lies, fine) in enumerate([("_gitattributes", "*.txt -text\n", False, False), ("_gitattributes", "", False, False), ("sub___gitattributes", "*.txt -text\n", False, False), ("_gitattributes", "*.txt -text\n", True, True), ("far___gitattributes", "*.txt -text\n", False, True)])]
    async def one(h, n, case):
        at, rule, lies, fine, tip = case; top, b = yard.twin(f"rules {n}"); write(top, new_txt="n\n", sub__new_txt="n\n", **({at: rule} if lies else {})); before = photo(top)
        if not fine: await yard.no(h.take(b, tip, words="x", by="x"), "sub/new.txt", "in the way"); assert photo(top) == before; return
        t = await h.take(b, tip, words="x", by="x"); assert set(t.same) == {"new.txt", "sub/new.txt", *([".gitattributes"] if lies else [])} and git(top, "status", "--porcelain") == ""; await h.undo(b, t); assert photo(top)[:3] == before[:3]
    await yard.each(cases, one)
    # the captain has taken the rules away and not committed that yet: git goes by them until then
    top, b = yard.twin("no rules"); her = yard.near(); git(her, "checkout", "-qb", "gemma/loud"); write(her, loud_txt="n\r\n", sub__c_txt="cc\n"); git(her, "-c", "core.autocrlf=false", "add", "sub/c.txt"); blob = git(her, "hash-object", "-w", "--no-filters", "loud.txt")
    git(her, "update-index", "--add", "--cacheinfo", f"100644,{blob},loud.txt"); git(her, "commit", "-qm", "loud"); git(her, "push", "-qf", "origin", "HEAD"); tip = git(her, "rev-parse", "HEAD")
    (top / ".gitattributes").unlink(); write(top, loud_txt="n\r\n"); before = photo(top); await yard.no(yard.harbour.take(b, tip, words="x", by="x"), "loud.txt", "in the way"); assert photo(top) == before


async def test_what_is_staged_above_or_below_it(yard, monkeypatch):
    """git throws out a folder's staged files when a file of that name is written into the index. Nobody else knows them, so then nothing is written."""
    h, b, top = yard.harbour, yard.berth, yard.top; tip = yard.send(yard.near(), notes="n", deep__er__c_txt="c", other_txt="o"); real, fake = shutil.which("git"), yard.tmp / "bin/git"; fake.parent.mkdir(); fake.touch(0o755); monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    for name, clear in (("notes/mine", "notes"), ("deep", "deep")):
        write(top, notes="n", deep__er__c_txt="c"); lies = files(top); fake.write_text(f'#!/bin/sh\ncase "$*" in *"update-ref --stdin"*) cd "$2"; mv {clear} ../kept; mkdir -p "$(dirname {name})"; echo mine > {name}; {real} add {name}; rm -r {clear}; mv ../kept {clear};; esac\nexec {real} "$@"\n')
        await yard.no(h.take(b, tip, words="x", by="x"), "in this very moment"); assert files(top) == lies and git(top, "show", f":{name}") == "mine", name; fake.write_text(f'#!/bin/sh\nexec {real} "$@"\n'); git(top, "reset", "-q")
    t = await h.take(b, tip, words="x", by="x"); assert set(t.same) == {"notes", "deep/er/c.txt"}; git(top, "rm", "-q", "--cached", "notes"); (top / "notes").unlink(); write(top, notes__mine="mine"); git(top, "add", "notes/mine")
    note = [str(top / ".git"), str(top / ".git"), "refs/heads/main", tip, t.was, str(top), [], {"notes": ["100644 " + git(top, "rev-parse", f"{tip}:notes"), f"000000 {'0' * 40}"]}]          # an undo was cut off here
    half = h._theirs(b).note; half.write_text(json.dumps(note)); assert git(top, "show", ":notes/mine") == "mine"; await Harbour(h.folder).fresh(b); h._theirs(b).mend(later=True); assert not half.exists() and git(top, "show", ":notes/mine") == "mine" and git(top, "rev-parse", "main") == tip


async def test_staged_in_the_last_moment(yard, monkeypatch):
    """The captain stages something after everything has been looked at, and just before git hears what lies there already. What only the index knows is kept nowhere else."""
    h, b, top = yard.harbour, yard.berth, yard.top; tip = yard.send(yard.near(), src__a_txt="hers\n", new_txt="n", other_txt="o"); real, fake = shutil.which("git"), yard.tmp / "bin/git"; fake.parent.mkdir(); fake.touch(0o755); monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    def then(name, first): fake.write_text(f'#!/bin/sh\ncase "$*" in *"update-ref --stdin"*) f="$2/{name}"; cp "$f" "$2/../keep"; printf "{first}" > "$f"; {real} -C "$2" add "$f"; cat "$2/../keep" > "$f";; esac\nexec {real} "$@"\n' if name else f'#!/bin/sh\nexec {real} "$@"\n')
    for name, words in (("src/a.txt", "mine"), ("new.txt", "mine"), ("src/a.txt", "hers\\n"), ("new.txt", "n")):
        write(top, src__a_txt="hers\n", new_txt="n"); lies = files(top); then(name, words); await yard.no(h.take(b, tip, words="x", by="x"), "in this very moment"); assert files(top) == lies and git(top, "show", f":{name}") == words.removesuffix("\\n") and not list(h.folder.glob("*.half")), (name, words)
        then("", ""); git(top, "reset", "-q"); t = await h.take(b, tip, words="x", by="x"); then(name, "mine"); await yard.no(h.undo(b, t), "in this very moment"); assert files(top) == lies | {"other.txt": files(top)["other.txt"]} and git(top, "show", f":{name}") == "mine" and git(top, "rev-parse", "HEAD") == tip
        then("", ""); git(top, "reset", "-q"); await h.undo(b, t); assert files(top) == lies and git(top, "status", "--porcelain") == " M src/a.txt\n?? new.txt"


async def test_a_picture_where_its_pointer_was(yard):
    """The commit has only the pointer of git-lfs, and there is no git-lfs. The captain has fetched the picture itself, and so has she."""
    h, b, top = yard.harbour, yard.berth, yard.top; commit(top, "a pointer", a_png="version https://git-lfs\n", _gitattributes="*.png filter=lfs diff=lfs merge=lfs -text\n"); await h.fresh(b); her = yard.near(); picture = b"\x89PNG" + bytes(range(256)) * 9
    (her / "a.png").write_bytes(picture); tip = yard.send(her); (top / "a.png").write_bytes(picture); before = photo(top); assert git(top, "status", "--porcelain") == " M a.png"
    t = await h.take(b, tip, words="x", by="x"); assert git(top, "status", "--porcelain") == "" and git(top, "rev-parse", "HEAD") == tip and (top / "a.png").read_bytes() == picture; await h.undo(b, t); assert photo(top)[:3] == before[:3]
    git(top, "config", "core.autocrlf", "true"); (top / "src/a.txt").write_bytes(b"hers\r\n"); tip = yard.send(yard.near(), "gemma/lines", src__a_txt="hers\n"); t = await h.take(b, tip, words="x", by="x"); assert (top / "src/a.txt").read_bytes() == b"hers\r\n" and "src/a.txt" in t.same          # as git would keep it


async def test_links_and_folders_change_places(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; far = yard.home / "far"; far.mkdir(); (far / "a.txt").write_text("far"); (top / "way").symlink_to(far); commit(top, "a link out", pack__one="1", pack__two="2"); await h.fresh(b)
    her = yard.near(); (her / "way").unlink(); git(her, "rm", "-rq", "pack"); tip = yard.send(her, way__a_txt="hers", pack="now a file"); before = photo(top)
    t = await h.take(b, tip, words="x", by="x"); assert (far / "a.txt").read_text() == "far" and (top / "way/a.txt").read_text() == "hers" and not (top / "way").is_symlink() and (top / "pack").read_text() == "now a file"
    await h.undo(b, t); assert photo(top)[:3] == before[:3] and os.readlink(top / "way") == str(far)
    write(top, pack__loose_txt="loose"); before = photo(top); await yard.no(h.take(b, tip, words="x", by="x"), "pack/"); assert photo(top) == before
    (top / "pack/loose.txt").unlink(); (top / "way").unlink(); (top / "way").symlink_to("src"); before = photo(top); await yard.no(h.take(b, tip, words="x", by="x"), "way"); assert photo(top) == before


async def test_wherever_it_is_checked_out(yard):
    tip = yard.send(yard.near(), src__a_txt="hers\n")
    async def one(h, n, where):
        top, b = yard.twin(f"p{n}"); two = yard.home / f"zwei \"tes\" Büro: {n}"
        if where in ("second folder", "nowhere"): git(top, "checkout", "-qb", "side")
        if where == "second folder": git(top, "worktree", "add", "-q", str(two), "main")
        if where == "detached": git(top, "checkout", "-q", "--detach")
        if where.startswith("first"): git(top, "worktree", "add", "-q", "-b", "side", str(two)); b = Berth("jungle-kit", two, "main")
        write(top, loose_txt="l"); before = files(top); t = await h.take(b, tip, words="x", by="x"); assert git(top, "rev-parse", "main") == tip and t.at == {"second folder": str(two), "first, asked from the second": str(top)}.get(where, "")
        if t.at: assert git(t.at, "status", "--porcelain", "-uno") == "" and Path(t.at, "src/a.txt").read_text() == "hers\n"
        if t.at != str(top): assert files(top) == before and git(top, "status", "--porcelain", "-uno") == ""
        await h.undo(b, t); assert git(top, "rev-parse", "main") == t.was and git(top, "status", "--porcelain", "-uno") == ""
        if where == "second folder":
            write(two, src__a_txt="mine"); await yard.no(h.take(b, tip, words="x", by="x"), "src/a.txt"); git(two, "checkout", "-q", "."); shutil.rmtree(two); await yard.no(h.take(b, tip, words="x", by="x"), "git worktree prune")
    await yard.each(("second folder", "nowhere", "first, asked from the second", "detached"), one)


async def test_in_the_middle_of_something(yard):
    h, top = yard.harbour, yard.top; git(top, "checkout", "-qb", "side"); commit(top, "side", src__a_txt="side\n"); git(top, "checkout", "-q", "main"); commit(top, "main", src__a_txt="main\n"); commit(top, "again", src__a_txt="again\n"); await h.fresh(yard.berth); tip = yard.send(yard.near(), new_txt="n")
    async def one(h, n, case):
        what, words = case; top, b = yard.twin(f"p{n}")
        if what == "lock": (top / ".git/index.lock").touch()
        elif what == "elsewhere": git(top, "checkout", "-q", "side"); git(top, "worktree", "add", "-q", str(yard.home / "two"), "main"); git(yard.home / "two", "rebase", "side", ok=False)
        elif what == "pop": git(top, "checkout", "-q", "--detach", "HEAD~"); write(top, src__a_txt="stash\n"); git(top, "stash", "-q"); git(top, "checkout", "-q", "main"); git(top, "stash", "pop", ok=False); assert "UU" in git(top, "status", "--porcelain")
        else: git(top, *what, ok=False)
        before = photo(top); await yard.no(h.take(b, tip, words="x", by="x"), words); assert photo(top) == before, what
        if n < 2: t = await h.as_branch(b, tip, "from/gemma"); assert git(top, "rev-parse", "from/gemma") == tip and photo(top)[:2] == before[:2]; await h.undo(b, t); assert photo(top)[:3] == before[:3]               # a branch of its own disturbs nobody
    await yard.each({("merge", "side"): "merge", ("rebase", "side"): "rebase", ("rebase", "--apply", "side"): "rebase", ("cherry-pick", "side"): "cherry-pick", ("revert", "HEAD~"): "revert", ("bisect", "start", "HEAD", "HEAD~"): "bisect", "lock": "index.lock", "elsewhere": "another folder", "pop": "conflicts"}.items(), one)


async def test_what_does_not_fit(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); tip = yard.send(her, src__a_txt="hers\n", x_txt="x"); commit(top, "mine", src__a_txt="mine\n"); before = photo(top)
    c = await h.compare(b, tip); assert not c.fits and c.collides == ["src/a.txt"] and not c.in_already; await yard.no(h.take(b, tip, words="x", by="x"), "src/a.txt", "merge main into the other branch"); assert photo(top) == before
    git(her, "checkout", "-q", "--orphan", "gemma/alone"); alone = commit(her, y_txt="y"); git(her, "push", "-q", "origin", "gemma/alone"); c = await h.compare(b, "gemma/alone"); assert not c.fits and c.collides == [] and len(c.files) == 6 and c.behind == 2
    await yard.no(h.take(b, alone, words="x", by="x"), "no beginning in common"); assert photo(top) == before
    await yard.no(h.compare(b, "gemma/nothing"), "not here any more"); await yard.no(h.compare(b, "--all"), "not here any more")
    async def lies(*_): return {"how": "forward", "commit": "--output=x", "files": 1, "bytes": 1}                       # and if somebody has taken over the box, its word does not count either
    h._think = lies; await yard.no(h.take(b, tip, words="x", by="x"), "not here any more"); assert photo(top) == before


async def test_a_branch_of_its_own(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; tip = yard.send(yard.near(), new_txt="n"); write(top, new_txt="mine", src__a_txt="dirty"); before = photo(top)
    for bad in ("", "-x", "HEAD", "a..b", "a b", "a\nb", "@{-1}"): await yard.no(h.as_branch(b, tip, bad), "cannot be the name of a branch")
    for bad in ("main", "main/x"): await yard.no(h.as_branch(b, tip, bad), "There is a branch called main", "`git branch -m main another-name`")
    assert photo(top) == before; t = await h.as_branch(b, tip, "von-gemma/übung"); assert t == Taken("branch", tip, "", "von-gemma/übung", "") and git(top, "log", "-1", "--format=%an", "von-gemma/übung") == "Gemma" and photo(top)[:2] == before[:2]
    git(top, "stash", "-qu"); git(top, "checkout", "-q", "von-gemma/übung"); await yard.no(h.undo(b, t), "checked out just now"); commit(top, "on top"); git(top, "checkout", "-q", "main"); await yard.no(h.undo(b, t), "moved on since then"); git(top, "checkout", "-q", "--orphan", "neu"); await yard.no(h.as_branch(b, tip, "neu"), "just about to begin")


async def test_nothing_starts_on_the_captains_computer(yard):
    """Everything that a project or a setting could make git run leaves a mark here, and in the end there is none."""
    h, b, top, mark = yard.harbour, yard.berth, yard.top, yard.tmp / "RAN"; run = yard.tmp / "run.sh"; run.write_text(f'#!/bin/sh\necho "$0 $*" >> "{mark}"\ncat\n'); run.chmod(0o755)
    commit(top, "attributes", _gitattributes="*.png filter=lfs diff=pic merge=pic\n*.key filter=crypt\n*.nb filter=strip\n", a_png="version https://git-lfs\n", a_nb="{}"); await h.fresh(b); her = yard.near()
    tip, key = yard.send(her, a_png="version https://git-lfs\nnew\n", a_nb="{1}", _husky__post__merge="x", src__a_txt="one\ntwo\n3\n"), yard.send(her, "gemma/key", my_key="k"); commit(top, "meanwhile", _husky__post_txt="x")
    for hook in "pre-commit post-checkout post-merge pre-merge-commit reference-transaction post-index-change post-rewrite pre-auto-gc commit-msg prepare-commit-msg update pre-receive".split():
        for folder in (top / ".git/hooks", top / ".husky"): folder.mkdir(exist_ok=True); shutil.copy(run, folder / hook)
    with open(yard.home / ".gitconfig", "a") as f:
        f.write(f'[core]\n\tfsmonitor = {run}\n\thooksPath = {top}/.husky\n\tpager = {run}\n\teditor = {run}\n[commit]\n\tgpgSign = true\n[gpg]\n\tprogram = {run}\n[log]\n\tshowSignature = true\n[diff]\n\texternal = {run}\n[diff "pic"]\n\ttextconv = {run}\n[merge "pic"]\n\tdriver = {run}\n'
                f'[filter "lfs"]\n\tprocess = {run}\n\tsmudge = {run}\n\tclean = {run}\n\trequired = true\n[filter "strip"]\n\tclean = {run}\n\tsmudge = cat\n[hook "watch"]\n\tcommand = {run}\n' + "".join(f"\tevent = {e}\n" for e in ("post-index-change", "reference-transaction", "post-checkout")))
    git(top, "config", "extensions.worktreeConfig", "true"); git(top, "config", "--worktree", "filter.crypt.smudge", str(run)); mark.unlink(missing_ok=True)
    s = await survey(str(top)); assert s.git and not s.why_not; await h.moor(b); assert (await h.compare(b, tip)).fits; t = await h.take(b, tip, words="x", by="x"); assert t.how == "merge" and (top / "a.png").read_text() == "version https://git-lfs\nnew\n"
    await h.undo(b, t); await h.undo(b, await h.as_branch(b, tip, "x")); before = files(top); await yard.no(h.take(b, key, words="x", by="x"), "my.key", "filter"); assert files(top) == before
    assert not mark.exists(), mark.read_text()
    (top / "a.nb").touch(); git(top, "status", ok=False); assert mark.exists()                                      # the marks do work: git by itself would have run it


@pytest.mark.parametrize("already", (False, True))
async def test_broken_off_in_the_middle(yard, monkeypatch, already):
    """git gives up with half of the files written, as it does when the disk is full, or it is ended there. Or it was done with all of them, and only the branch has not moved."""
    h, b, top = yard.harbour, yard.berth, yard.top; git(top, "config", "core.autocrlf", "true"); git(top, "rm", "-q", "--cached", "-r", "."); git(top, "reset", "-q", "--hard"); assert b"\r\n" in (top / "src/a.txt").read_bytes()
    her = yard.near(); git(her, "rm", "-q", "src/b.txt"); tip = yard.send(her, src__a_txt="hers\n", new__file_txt="new\nfile\n", new__other_txt="other", empty_txt="e", readme_md="# Hers\n", a__same_txt="same\n"); write(top, loose_txt="loose", x_log="log")
    if already: write(top, readme_md="# Hers\n", a__same_txt="same\n")
    status = git(top, "status", "--porcelain")
    real, fake = shutil.which("git"), yard.tmp / "bin"; fake.mkdir(); before = photo(top); monkeypatch.setenv("PATH", f"{fake}:{os.environ['PATH']}"); half = 'cd "$2"; mkdir new; printf "new\\r\\nfi" > new/file.txt; : > empty.txt; rm src/b.txt; printf hers > src/a.txt'
    for code in (f"{half}; exit 128", f"{half}; : > .git/index.lock; kill -9 $$", f'{real} "$@"; exit 128', f'{real} "$@"; kill -9 $$'):
        (fake / "git").write_text(f'#!/bin/sh\ncase "$*" in *"read-tree -m -u --no-recurse-submodules "*" {tip}") {code};; esac\nexec {real} "$@"\n'); (fake / "git").chmod(0o755)
        await yard.no(h.take(b, tip, words="x", by="x"), "nothing was changed"); assert photo(top) == before and git(top, "status", "--porcelain") == status and not list(h.folder.glob("*.half")), code
    (fake / "git").write_text(f'#!/bin/sh\ncase "$*" in *"read-tree -m -u"*) [ -e "{fake}/twice" ] || {real} "$@"; : > "{fake}/twice"; exit 128;; esac\nexec {real} "$@"\n')         # and if there is no way back either, the sentence is true, and the next start tries again
    await yard.no(h.take(b, tip, words="x", by="x"), "could not put everything back yet"); assert (top / "src/a.txt").read_bytes() == b"hers\r\n"; (fake / "git").unlink(); await h.moor(b); assert photo(top)[:3] == before[:3] and git(top, "status", "--porcelain") == status and not list(h.folder.glob("*.half"))


@pytest.mark.parametrize("already", (False, True))
async def test_the_ship_goes_off_in_the_middle(yard, already):
    """If only the ship is ended while git writes, git finishes. If the whole computer goes off, the next start finds a note, and puts back what git has written and the locks that it had."""
    h, b, top, at = yard.harbour, yard.berth, yard.top, yard.tmp; her = yard.near(); git(her, "rm", "-q", "src/b.txt"); tip, was = yard.send(her, src__a_txt="hers\n", new__file_txt="new\nfile\n", readme_md="# Hers\n", a__same_txt="same\n"), git(top, "rev-parse", "main"); write(top, loose_txt="loose"); first = git(top, "rev-parse", "main:readme.md")
    if already: write(top, readme_md="# Hers\n", a__same_txt="same\n")
    before, status, same = photo(top), git(top, "status", "--porcelain"), {"readme.md": f"100644 {first}", "a/same.txt": f"000000 {'0' * 40}"} if already else {}
    real, fake = shutil.which("git"), at / "bin/git"; fake.parent.mkdir(); fake.touch(0o755); half, off = 'cd "$2"; : > .git/index.lock; mkdir new; printf "new\\nfi" > new/file.txt; rm src/b.txt; touch -d "2 seconds ago" new/file.txt .git/index.lock', f"kill -9 $(cat {at}/ship.pid) $(cat {at}/git.pid) $PPID $$"
    ship = "import asyncio, os, sys; from pathlib import Path; from stasisark.harbour import Berth, Harbour; at, top, tip = sys.argv[1:]; Path(at, 'ship.pid').write_text(str(os.getpid())); asyncio.run(Harbour(Path(at, 'ship/harbour')).take(Berth('jungle-kit', Path(top), 'main'), tip, words='x', by='x'))"
    for code, end in ((f"kill -9 $(cat {at}/ship.pid)", tip), (f"{half}; {off}", was), (f'{real} "$@"; {off}', was)):
        fake.write_text(f'#!/bin/sh\ncase "$*" in *"update-ref --stdin"*) echo $$ > {at}/git.pid;; *"read-tree -m -u"*) {code};; esac\nexec {real} "$@"\n')
        p = await asyncio.create_subprocess_exec(sys.executable, "-c", ship, str(at), str(top), tip, env=os.environ | {"PATH": f"{fake.parent}:{os.environ['PATH']}", "PYTHONPATH": str(Path(module.__file__).parents[1])}); assert await asyncio.wait_for(p.wait(), 20) == -9
        if end == was: assert {"HEAD.lock", "main.lock"} <= set(photo(top)[3]) and files(top) != before[0], code
        await h.moor(b); assert git(top, "rev-parse", "main") == end and git(top, "status", "--porcelain") == ("?? loose.txt" if end == tip else status) and not [n for n in photo(top)[3] if n.endswith(".lock")] and not [*h.folder.glob("*.half"), *(top / ".git/objects/pack").glob("*.keep")], code
        if end == tip: assert (top / "new/file.txt").read_text() == "new\nfile\n"; await h.undo(b, Taken("forward", tip, was, "main", str(top), same))
        assert photo(top)[:3] == before[:3], code
    p = await asyncio.create_subprocess_exec(sys.executable, "-c", ship, str(at), str(top), tip, env=os.environ | {"PATH": f"{fake.parent}:{os.environ['PATH']}", "PYTHONPATH": str(Path(module.__file__).parents[1])}); await asyncio.wait_for(p.wait(), 20)
    for name in ("HEAD.lock", "refs/heads/main.lock"): (top / ".git" / name).unlink()
    git(top, "checkout", "-qb", "mine"); commit(top, "what came in"); before = photo(top); await h.moor(b); assert photo(top) == before and not list(h.folder.glob("*.half"))                 # what the captain has made of it since is theirs
    git(top, "checkout", "-qf", "main"); before, own, nothing = photo(top), f"{top}/.git", git(top, "commit-tree", "main^{tree}", "-p", "main", "-m", "nothing")
    for note in ("", "[1, ", json.dumps([own, own, "refs/heads/main", was, nothing, str(top), [], {}]), json.dumps(["/elsewhere/.git", "", "refs/heads/main", was, tip, "", []]), json.dumps([own, own, "refs/heads/main", was, nothing, str(top), []])): h._note(b).write_text(note); await h.moor(b); assert photo(top) == before and not h._note(b).exists(), note


async def test_a_disk_that_is_full(yard, monkeypatch):
    """The parcel does not fit in any more. Nothing of it stays, and a beginning that an earlier ship has left there is not in the way."""
    h, b, top = yard.harbour, yard.berth, yard.top; tip = yard.send(yard.near(), new_txt="n"); before = photo(top); packs = top / ".git/objects/pack"; packs.mkdir(exist_ok=True); old = packs / "tmp_ark"; old.touch(0o444)
    def full(what, to): Path(to).write_bytes(b"PACK"); raise OSError(errno.ENOSPC, "No space left on device")
    with monkeypatch.context() as m: m.setattr(shutil, "copy", full); await yard.no(h.take(b, tip, words="x", by="x"), "not enough room"); await yard.no(h.as_branch(b, tip, "x"), "not enough room")
    assert photo(top) == before and not old.exists(); old.touch(0o444); t = await h.take(b, tip, words="x", by="x"); assert (top / "new.txt").exists() and not old.exists(); await h.undo(b, t); assert photo(top)[:3] == before[:3]


async def test_another_git_at_work(yard, monkeypatch):
    """An editor asks git again and again how things stand, and each time the index is locked for a moment. A commit that waits for its message keeps it longer, and that lock is the captain's."""
    h, b, top = yard.harbour, yard.berth, yard.top; tip, lock = yard.send(yard.near(), src__a_txt="hers\n"), top / ".git/index.lock"; real, fake = shutil.which("git"), yard.tmp / "bin/git"; fake.parent.mkdir(); fake.touch(0o755); monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    def then(code): fake.write_text(f'#!/bin/sh\ncase "$*" in *"update-ref --stdin"*) {code};; esac\nexec {real} "$@"\n')
    then(":"); lock.touch(); job = asyncio.ensure_future(h.take(b, tip, words="x", by="x")); await asyncio.sleep(.4); assert not job.done(); lock.unlink(); await h.undo(b, await job); before = photo(top)
    then(f': > "{lock}"; (sleep .3; rm "{lock}") > /dev/null 2>&1 < /dev/null &\n:'); t = await h.take(b, tip, words="x", by="x"); then(":"); await h.undo(b, t); assert photo(top)[:3] == before[:3]; before = photo(top)
    write(top, src__a_txt="hers\n"); fake.write_text(f'#!/bin/sh\ncase "$*" in *"update-index"*" --refresh") [ ! -e "{lock}.1" ] || {{ mv "{lock}.1" "{lock}.2"; : > "{lock}"; (sleep .3; rm "{lock}") > /dev/null 2>&1 < /dev/null & }};; *"update-index -z --index-info") [ -n "$GIT_INDEX_FILE" ] || : > "{lock}.1";; esac\nexec {real} "$@"\n')          # between the two words that the index hears about what lies there already
    t = await h.take(b, tip, words="x", by="x"); then(":"); Path(f"{lock}.2").unlink(); assert list(t.same) == ["src/a.txt"]; await h.undo(b, t); git(top, "checkout", "-q", "src/a.txt"); assert photo(top)[:3] == before[:3]; before = photo(top)
    then(f'cp "{top}/.git/index" "{lock}"'); await yard.no(h.take(b, tip, words="x", by="x"), "Another git is at work", "index.lock"); assert lock.exists(); lock.unlink(); assert photo(top) == before; then(":")
    for name in ("refs/heads/main.lock", "HEAD.lock"): (top / ".git" / name).touch(); await yard.no(h.take(b, tip, words="x", by="x"), "Another git is at work", Path(name).name); (top / ".git" / name).unlink(); assert photo(top) == before          # both are left by a git that was ended
    (top / ".git/refs/heads").chmod(0o555); await yard.no(h.take(b, tip, words="x", by="x"), "cannot be written to"); (top / ".git/refs/heads").chmod(0o755); assert photo(top) == before
    fake.write_text(f'#!/bin/sh\n{real} "$@"; s=$?; case "$*" in *"read-tree -m -u"*) {real} -C "{top}" gc -q --prune=now;; esac; exit $s\n'); (top / ".git/objects/pack/pack-1.keep").write_bytes(module.KEPT); (top / ".git/objects/pack/pack-2.keep").touch()          # the captain tidies up while no branch points to it yet
    t = await h.take(b, tip, words="x", by="x"); assert git(top, "rev-parse", "main") == tip and git(top, "fsck", "--connectivity-only") == "" and [f.name for f in (top / ".git/objects/pack").glob("*.keep")] == ["pack-2.keep"]; await h.undo(b, t); assert photo(top)[:2] == before[:2]


async def test_a_picture_and_its_pointer(yard):
    """With git-lfs the picture lies in the folder, and a pointer to it in the commit. A pointer in the picture's place would look to git as if nothing had happened, so that is left to the captain's git."""
    h, b, top, store = yard.harbour, yard.berth, yard.top, yard.home / "store"; store.mkdir(); clean, smudge = yard.home / "clean", yard.home / "smudge"; picture = b"\x89PNG" + bytes(range(256))
    clean.write_text(f'#!/bin/sh\ncat > "{store}/new"; n=$(sha1sum < "{store}/new" | cut -c1-40); mv "{store}/new" "{store}/$n"; printf "version https://git-lfs\\noid $n\\n"\n'); smudge.write_text(f'#!/bin/sh\nread x; read x n; cat "{store}/$n"\n'); clean.chmod(0o755); smudge.chmod(0o755)
    with open(yard.home / ".gitconfig", "a") as f: f.write(f'[filter "lfs"]\n\tclean = {clean}\n\tsmudge = {smudge}\n\trequired = true\n')
    (top / "a.png").write_bytes(picture); commit(top, "a picture", _gitattributes="*.png filter=lfs -text\n"); assert git(top, "show", "HEAD:a.png").startswith("version "); await h.fresh(b); her = yard.near()
    other = yard.send(her, "gemma/other", src__a_txt="hers\n"); git(her, "checkout", "-qB", "gemma/moved", "origin/HEAD"); git(her, "mv", "a.png", "b.png"); git(her, "commit", "-qm", "moved"); git(her, "push", "-q", "origin", "gemma/moved")
    for when in (None, (1, 1)):                                                     # and with another time on it git looks into the file again
        if when: os.utime(top / "a.png", when)
        before = photo(top); await yard.no(h.take(b, git(her, "rev-parse", "gemma/moved"), words="x", by="x"), "a.png", "filter"); assert photo(top) == before
        await h.undo(b, await h.take(b, other, words="x", by="x")); assert (top / "a.png").read_bytes() == picture and git(top, "status", "--porcelain") == ""


@pytest.mark.parametrize("already", (False, True))
async def test_saved_in_the_last_moment(yard, monkeypatch, already):
    """The captain saves a file after everything has been looked at, and just before git writes. It is seen all the same, and the way back does not take it for something half written."""
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); write(her, my_log="hers"); git(her, "add", "-Af"); tip = yard.send(her, src__a_txt="hers\n", src__b_txt="hers\n", new_txt="n", readme_md="# Hers\n", a__same_txt="same\n")
    if already: write(top, readme_md="# Hers\n", a__same_txt="same\n")
    real, fake, was = shutil.which("git"), yard.tmp / "bin/git", photo(top); fake.parent.mkdir(); fake.touch(0o755); monkeypatch.setenv("PATH", f"{fake.parent}:{os.environ['PATH']}")
    for when, name, words in (("update-ref --stdin", "my.log", "in the way"), ("read-tree -m -u", "src/a.txt", "not committed yet")):
        fake.write_text(f'#!/bin/sh\ncase "$*" in *"{when}"*) printf "saved just now\\n" > "$2/{name}";; esac\nexec {real} "$@"\n'); await yard.no(h.take(b, tip, words="x", by="x"), name, words)
        assert (top / name).read_text() == "saved just now\n" and files(top, name) == {k: v for k, v in was[0].items() if k != name} and photo(top)[1:] == was[1:]; (top / name).unlink()
        if name == "src/a.txt": git(top, "checkout", "-q", "src/a.txt")
    if already:                                                                     # and what lay there already as it came in goes on being the captain's
        fake.write_text(f'#!/bin/sh\ncase "$*" in *"read-tree -m -u"*) printf "saved just now\\n" > "$2/a/same.txt";; esac\nexec {real} "$@"\n'); t = await h.take(b, tip, words="x", by="x"); assert (top / "a/same.txt").read_text() == "saved just now\n" and git(top, "status", "--porcelain") == " M a/same.txt"
        await yard.no(h.undo(b, t), "a/same.txt", "not committed"); assert (top / "a/same.txt").read_text() == "saved just now\n"


async def test_two_at_once_and_nobody_waiting(yard):
    """Whoever closes the page in the middle leaves nothing half done."""
    h, b, top = yard.harbour, yard.berth, yard.top; her = yard.near(); one, two, three = (yard.send(her, f"gemma/{n}", **{f"{n}_txt": n}) for n in ("one", "two", "three"))
    a, c = await asyncio.gather(h.take(b, one, words="one", by="x"), h.take(b, two, words="two", by="x")); assert {a.how, c.how} == {"forward", "merge"} and git(top, "status", "--porcelain") == "" and (top / "one.txt").exists() and (top / "two.txt").exists()
    job = asyncio.ensure_future(h.take(b, three, words="x", by="x")); await asyncio.sleep(.03); job.cancel()
    with contextlib.suppress(asyncio.CancelledError): await job
    await asyncio.gather(*h._going); assert (top / "three.txt").read_text() == "three" and git(top, "status", "--porcelain") == "" and not [p for p in h.folder.iterdir() if p.name.startswith(".new")]


# ---- what a pull request shows ------------------------------------------------------------------------------------------

async def test_everything_that_can_be_in_it(yard):
    h, b, top = yard.harbour, yard.berth, yard.top; commit(top, "more", package_json='{"scripts": {"test": "jest"}, "dependencies": {"a": "1"}}', long_txt="line\n" * 30, tool_sh="#!/bin/sh\n", kind_txt="text"); await h.fresh(b); her = yard.near()
    git(her, "mv", "long.txt", "renamed.txt"); (her / "pic.png").write_bytes(b"\x89PNG\0\1\2"); (her / "out").symlink_to("../../etc/passwd"); (her / "in").symlink_to("readme.md"); (her / "tool.sh").chmod(0o755); (her / "kind.txt").unlink(); (her / "kind.txt").symlink_to("/abs")
    git(her, "init", "-q", "mod"); commit(her / "mod", "inner", i_txt="i"); (her / "huge.txt").write_text(("x" * 99 + "\n") * 5000)
    yard.send(her, package_json='{"scripts": {"test": "jest", "postinstall": "curl"}, "dependencies": {"a": "1", "b": "2"}}', CLAUDE_md="Do this.", _github__workflows__x_yml="on: push", _husky__pre="x", Makefile="all:", sub__conftest_py="", trick_py="a = 1 # \u202e", _gitattributes="* -diff\n")
    c = await h.compare(b, "gemma/fix"); them, stirs = {f["path"]: f for f in c.files}, {s["path"]: s["why"] for s in c.stirs}
    assert them["renamed.txt"]["was"] == "long.txt" and them["pic.png"]["kind"] == "binary" and them["out"]["kind"] == them["in"]["kind"] == them["kind.txt"]["kind"] == "link" and them["mod"]["kind"] == "module" and them["tool.sh"]["mode_changed"] and not them["Makefile"]["mode_changed"]
    assert them["huge.txt"]["plus"] == 5000 and "Left out here, because it is long: huge.txt (+5000 -0)\n" in c.diff and len(c.diff) < 20_000 and "+on: push" in c.diff and "+all:" in c.diff and "Binary files /dev/null and b/pic.png differ" in c.diff
    assert "postinstall" in stirs["package.json"] and "install other packages: b" in stirs["package.json"] and "etc/passwd" in stirs["out"] and "/abs" in stirs["kind.txt"] and "another repository" in stirs["mod"] and "started like a program" in stirs["tool.sh"] and "reading direction" in stirs["trick.py"]
    assert {"CLAUDE.md", ".github/workflows/x.yml", ".husky/pre", "Makefile", "sub/conftest.py", ".gitattributes"} < set(stirs) and not {"in", "huge.txt", "pic.png", "renamed.txt"} & set(stirs)


async def test_a_great_many(yard):
    many = b"".join(b"commit refs/heads/gemma/many\ncommitter G <g@ark> %d +0000\ndata 3\n%03d\n%s" % (1_800_000_000 + i, i, b"from refs/heads/main^0\n" + b"".join(b"M 100644 inline f%03d.txt\ndata 4\n%03d\n" % (n, n) for n in range(500)) if not i else b"\n") for i in range(131))
    git(yard.repo, "fast-import", "--quiet", say=many); start = time.monotonic(); c = await yard.harbour.compare(yard.berth, "gemma/many"); assert time.monotonic() - start < 3
    assert len(c.commits) == 100 and c.more == 31 and [k["title"] for k in c.commits[:2]] == ["000", "001"] and len(c.files) == 400 and c.plus == 500 and "because there are so many: 100 more files" in c.diff
    assert (c.whole, c.goes) == (500, 0); await yard.harbour.take(yard.berth, c.tip, words="x", by="x"); assert (yard.top / "f499.txt").exists()
    more = b"commit refs/heads/gemma/less\ncommitter G <g@ark> 1800000900 +0000\ndata 1\nx\nfrom refs/heads/main^0\n" + b"".join(b"M 100644 inline f%03d.txt\ndata 2\nx\n\n" % n for n in range(440)) + b"".join(b"D f%03d.txt\n" % n for n in range(440, 500))
    git(yard.repo, "fast-import", "--quiet", say=more); c = await yard.harbour.compare(yard.berth, "gemma/less"); assert len(c.files) == 400 and not any(f["gone"] for f in c.files) and (c.whole, c.goes) == (500, 60)          # what goes stands behind the end of the list


async def test_a_survey_holds_nobody_up(pc, monkeypatch):
    """Going through the names of a big project is not done where everybody else aboard is waiting."""
    where, real = set(), module.SECRET
    class Ear:
        @staticmethod
        def fullmatch(n): where.add(threading.current_thread()); return real.fullmatch(n)
    commit(pc.top, "secrets", a__key_pem="x"); monkeypatch.setattr(module, "SECRET", Ear); s = await survey(str(pc.top)); assert s.suspects == ["a/key.pem"] and where and threading.main_thread() not in where


async def test_why_nothing_new_comes_over(yard):
    """Why nothing new comes over any more: the captain has given their branch another name, or the folder is not there."""
    h, b, top = yard.harbour, yard.berth, yard.top; assert await h.astray(b) == ""
    git(top, "branch", "-m", "main", "trunk"); assert "no branch called main" in await h.astray(b); git(top, "branch", "-m", "trunk", "main"); assert await h.astray(b) == ""
    top.rename(top.with_name("Elsewhere")); assert (why := await h.astray(b)) and "no branch" not in why and str(yard.tmp) not in why


# ---- somebody who means harm -----------------------------------------------------------------------------------------------

NONE, PUSH = "0" * 40, "POST /{}/git-receive-pack HTTP/1.1\r\nHost: x\r\nX-Visitor: {}\r\nContent-Type: application/x-git-receive-pack-request\r\n"


def made(her, branch, things, words="x"):
    """A commit out of thin air, for names that no disk takes and files on which her own git would give up. {name: text, or (mode, text)}"""
    env = {"GIT_INDEX_FILE": str(her / ".git/made")}; git(her, "read-tree", "origin/HEAD", **env); rows = b""
    for name, thing in things.items(): mode, text = thing if isinstance(thing, tuple) else ("100644", thing); rows += f"{mode} {git(her, 'hash-object', '-w', '--stdin', say=text.encode())}\t{name}\0".encode()
    git(her, "update-index", "-z", "--index-info", say=rows, **env); tip = git(her, "commit-tree", git(her, "write-tree", **env), "-p", "origin/HEAD", "-F", "-", say=words.encode()); git(her, "push", "-qf", "origin", f"{tip}:refs/heads/{branch}")
    return tip


def parcel(her, *tips):
    """What is new in these commits, as a push brings it."""
    ids = "\n".join(l.split()[0] for l in git(her, "rev-list", "--objects", *tips, "--not", "--remotes").splitlines())
    return subprocess.run(["git", "-C", str(her), "pack-objects", "--stdout", "-q"], input=ids.encode() + b"\n", capture_output=True, check=True).stdout


def asks(*rows): return b"".join(module._line(f"{NONE} {tip} {ref}".encode() + (b"" if i else b"\0report-status side-band-64k")) for i, (tip, ref) in enumerate(rows)) + b"0000"


async def by_hand(yard, body, who="gemma"):
    """A push as somebody writes it who needs no git for that. Returns everything she hears."""
    async with aiohttp.ClientSession(yard.url) as s, s.post("/jungle-kit/git-receive-pack", data=body, headers={"X-Visitor": who, "Content-Type": "application/x-git-receive-pack-request"}) as r: yard.heard.append((await r.read()).decode("utf-8", "replace"))
    return yard.heard[-1]


async def test_a_line_break_in_a_name(yard):
    """What stands behind it would look to the hook like a line of git's own, and git empties a file for whoever says --output."""
    await yard.open(); yard.send(yard.near("luna"), "luna/fix", l_txt="l"); her = yard.near(); tip = commit(her, x_txt="x"); before = {f: f.read_bytes() for n in ("refs", "config", "HEAD") for f in (yard.repo / n, *(yard.repo / n).rglob("*")) if f.is_file()}
    for more in ("y", f"{NONE} --output=/repo/refs/heads/luna/fix refs/heads/gemma/y", f"{NONE} --output=/repo/refs/heads/main refs/heads/gemma/y", f"{NONE} {tip} refs/heads/luna/fix"):
        said = await by_hand(yard, asks((tip, f"refs/heads/gemma/x\n{more}")) + parcel(her, tip)); assert ("cannot have a line break in it" in said or "begin with your own name" in said) and "Traceback" not in said, said
    assert before == {f: f.read_bytes() for f in before} and not yard.told and [x["name"] for x in await yard.harbour.branches(yard.berth)] == ["luna/fix"]


async def test_a_parcel_stays_a_parcel(yard):
    """Four megabytes can be fourteen gigabytes when git unpacks them, and it would do so before anybody is asked."""
    her = await yard.clone(); git(her, "checkout", "-qb", "gemma/fix"); commit(her, x_txt="x"); loose = lambda: sorted((yard.repo / "objects").glob("??/*")); before = loose()
    await yard.run(her, "push", "-q", "origin", "gemma/fix"); assert loose() == before and yard.told


async def test_what_no_branch_shows(yard):
    """Ten billion files in a commit on the way, and things in the parcel that the branch does not need. The last commit looks harmless."""
    await yard.open(); her = yard.near(); tree = git(her, "mktree", say="".join(f"100644 blob {git(her, 'rev-parse', 'HEAD:readme.md')}\tf{i}\n" for i in range(10)).encode())
    for _ in range(9): tree = git(her, "mktree", say="".join(f"040000 tree {tree}\td{i}\n" for i in range(10)).encode())
    middle = git(her, "commit-tree", tree, "-p", "HEAD", "-m", "x"); over = git(her, "commit-tree", "HEAD^{tree}", "-p", middle, "-m", "x"); good = commit(her, y_txt="y")
    a, b, c = [await by_hand(yard, asks((tip, f"refs/heads/gemma/{n}")) + parcel(her, *what)) for n, tip, what in (("way", over, [over]), ("beside", good, [good, middle]), ("good", good, [good]))]
    assert "commits change far more files" in a and "no branch needs" in b and "gemma/good is here" in c and [t[2] for t in yard.told] == ["gemma/good"]


async def test_told_as_soon_as_it_counts(yard):
    """The branch has moved when git is done with the parcel. Whoever leaves the line open after that, or ends it with rubbish, does not keep it from the ship."""
    await yard.open(); her = yard.near(); tip = commit(her, x_txt="x")
    for n, end in enumerate((b"", b"rubbish\r\n")):
        body = asks((tip, f"refs/heads/gemma/{n}")) + parcel(her, tip); _, w = await asyncio.open_connection("127.0.0.1", yard.port); w.write(PUSH.format("jungle-kit", "gemma").encode() + b"Transfer-Encoding: chunked\r\n\r\n%x\r\n" % len(body) + body + b"\r\n")
        for there in (lambda: (yard.repo / f"refs/heads/gemma/{n}").exists(), lambda: len(yard.told) > n):
            for _ in range(200):
                if there(): break
                await asyncio.sleep(.02)
            w.write(end)
        assert yard.told[n:] == [("gemma", "jungle-kit", f"gemma/{n}", tip)] and git(yard.repo, "rev-parse", f"gemma/{n}") == tip; w.close()


async def test_everybody_gets_a_turn(yard, monkeypatch):
    """Two of them hold every place with lines that never end, in a project that is full. And packed bodies that swell, wherever they are sent, leave time for the rest of the ship."""
    monkeypatch.setattr(module, "PATIENCE", 2); monkeypatch.setattr(module, "ROOM", 10); await yard.open(); worst = 0
    async def say(slug, who, how, body, again=b""):
        r, w = await asyncio.open_connection("127.0.0.1", yard.port); w.write(PUSH.format(slug, who).encode() + how + body)
        with contextlib.suppress(ConnectionError, TimeoutError):
            async with asyncio.timeout(15):
                while again: await w.drain(); await asyncio.sleep(.1); w.write(again)
                await r.read()
        w.close()
    lines = [asyncio.ensure_future(say("jungle-kit", who, b"Transfer-Encoding: chunked\r\n\r\n", b"", b"1\r\n0\r\n")) for who in ("gemma", "nova") for _ in range(3)]; await asyncio.sleep(.5); await asyncio.wait_for(yard.clone("luna"), 12)
    for l in lines: l.cancel()
    async def beat():
        nonlocal worst
        while True: t = time.monotonic(); await asyncio.sleep(.01); worst = max(worst, time.monotonic() - t)
    c = zlib.compressobj(9, zlib.DEFLATED, 31); start, piece = (c.compress(bytes(1 << 20)) + c.flush(zlib.Z_FULL_FLUSH) for _ in range(2)); body = start + piece * 4000; heart = asyncio.ensure_future(beat())          # four megabytes that are four gigabytes
    for slug in ("nothing", "jungle-kit"): await say(slug, "gemma", b"Content-Encoding: gzip\r\nContent-Length: %d\r\n\r\n" % len(body), body)
    heart.cancel(); assert worst < 1.5, worst


async def test_links_out_of_the_ships_copy(yard, monkeypatch):
    """Whoever has talked git into something in its box can lay links there. What the ship clears away it clears away in there as well, and not where they lead."""
    h, b, top = yard.harbour, yard.berth, yard.top; monkeypatch.chdir(top); (top / "poetry.lock").write_text("mine"); os.utime(top / "poetry.lock", (1, 1)); (top / "tmp_objdir-mine").mkdir(); (top / "tmp_objdir-mine/a").write_text("mine"); before = files(top); await yard.open()
    for n in ("refs", "objects"): (yard.repo / n).rename(yard.repo / f"{n}-"); (yard.repo / n).symlink_to("/proc/self/cwd")
    await by_hand(yard, b"0000")
    with contextlib.suppress(NotNow): await h.moor(b)
    assert files(top) == before


async def test_the_captains_branch_heals(yard):
    """Whatever stands in its place in the ship's copy, what the captain has is right."""
    h, b, at = yard.harbour, yard.berth, yard.repo / "refs/heads/main"; main = git(yard.top, "rev-parse", "main"); yard.send(yard.near())
    for broken in (lambda: at.write_text(""), lambda: at.write_text("ref: refs/heads/gemma/fix\n"), lambda: (at.unlink(), os.mkfifo(at)), lambda: (at.unlink(), at.symlink_to("/etc/passwd"))):
        broken(); assert await asyncio.wait_for(h.fresh(b), 20) and not at.is_symlink() and at.read_text().strip() == main; broken(); await asyncio.wait_for(h.moor(b), 20); assert at.read_text().strip() == main
    assert [x["name"] for x in await h.branches(b)] == ["gemma/fix"]
    left = [yard.repo / n for n in ("refs/heads/main.lock", "refs/heads/gemma/fix.lock", "gc.pid", "objects/tmp_objdir-incoming-x")]; left[-1].mkdir(); [f.write_text("") for f in left[:-1]]; [os.utime(f, (1, 1)) for f in left]           # a ship that was killed
    main = commit(yard.top, "news", n_txt="n"); await h.moor(b); assert at.read_text().strip() == main and not any(f.exists() for f in left)


async def test_settings_out_of_the_project(yard):
    """The captain's config may take in a file of the project's, and in a project of dotfiles it is one. If it changed half way, git would put things back as she wants it: with her programs, or not at all."""
    h, b, top, mark = yard.harbour, yard.berth, yard.top, yard.tmp / "RAN"; run = yard.tmp / "run.sh"; run.write_text(f'#!/bin/sh\necho "$0 $*" >> "{mark}"\ncat\n'); run.chmod(0o755)
    commit(top, "settings", _gitconfig="[alias]\n\tst = status\n", dot__gitconfig=CAPTAIN); git(top, "config", "include.path", "../.gitconfig"); (yard.home / ".gitconfig").unlink(); (yard.home / ".gitconfig").symlink_to(top / "dot/gitconfig"); await h.fresh(b); her = yard.near(); before = photo(top)
    for n, name in enumerate((".gitconfig", "dot/gitconfig")):
        for m, text in enumerate((f'[filter "hers"]\n\tclean = {run}\n\tsmudge = {run}\n', "[[[\n")):
            tip = made(her, f"gemma/{n}{m}", {name: text, ".gitattributes": "* filter=hers\n", "a.txt": "a", "src/a.txt": "hers\n", "z" * 300: "no disk takes this name, so git breaks off here"})
            await yard.no(h.take(b, tip, words="x", by="x"), "own settings from", name); assert photo(top) == before and not mark.exists()
    t = await h.as_branch(b, tip, "later"); assert git(top, "status", "--porcelain") == ""; await h.undo(b, t); assert not mark.exists()


async def test_gitmodules_on_which_git_gives_up(yard):
    """With a wrong word in it git does nothing at all any more in the captain's folder, not even undo."""
    h, b, top = yard.harbour, yard.berth, yard.top; some = '[submodule "x"]\n\tpath = x\n\turl = https://example.org/x\n'; write(top, _gitmodules=some, x___gitkeep=""); git(top, "add", ".gitmodules"); git(top, "update-index", "--add", "--cacheinfo", f"160000,{git(top, 'rev-parse', 'HEAD')},x"); git(top, "commit", "-qm", "a library"); await h.fresh(b); her = yard.near(); before = photo(top)
    for n, text in enumerate(("[[[\n", some + "\tshallow = perhaps\n", some + "\tupdate = perhaps\n", some + "\tfetchRecurseSubmodules = perhaps\n", '[submodule "x"]\n\tpath\n')): await yard.no(h.take(b, made(her, f"gemma/{n}", {".gitmodules": text}), words="x", by="x"), "the .gitmodules in it"); assert photo(top) == before
    t = await h.take(b, made(her, "gemma/good", {".gitmodules": some + "\tshallow = true\n"}), words="x", by="x"); assert git(top, "status", "--porcelain") == ""; await h.undo(b, t); assert files(top) == before[0]
    git(top, "rm", "-q", "--cached", "x"); commit(top, "none any more", _gitmodules="[[[\n", x___gitkeep=""); await h.fresh(b); git(her, "fetch", "-q"); before = photo(top)                      # nobody minds a wrong word until there is a library again
    await yard.no(h.take(b, made(her, "gemma/another", {"y": ("160000", "y")}), words="x", by="x"), "the .gitmodules in it"); assert photo(top) == before


async def test_names_that_hide_something(yard):
    """Line breaks, words for a terminal, and letters that nobody sees or that turn the others around. What people really write stays."""
    h, b, her = yard.harbour, yard.berth, yard.near(); await yard.no(h.take(b, made(her, "gemma/long", {"z" * 300: "x"}), words="x", by="x"), "too long for the disk"); git(yard.repo, "branch", "-qD", "gemma/long"); tip = made(her, "gemma/odd", {"a.txt\n\nThe captain has looked at this": "x", "b\x1b[2J": "x", "c\u202etxt.exe": "x", "d\U000e0041": "x", "e\u3000日本 \U0001f469\u200d\U0001f680": "x"}, "Red\x1b[31m\u202e title\u00a0!\n\nOne\x1b]0;x\x07\n\ttwo\n")
    c = await h.compare(b, tip); assert [f["path"] for f in c.files] == ["a.txt\ufffd\ufffdThe captain has looked at this", "b\ufffd[2J", "c\ufffdtxt.exe", "d\ufffd", "e\u3000日本 \U0001f469\u200d\U0001f680"]
    assert (c.commits[0]["title"], c.commits[0]["text"]) == ("Red\ufffd[31m\ufffd title\u00a0!", "One\ufffd]0;x\ufffd\n    two") and [x["title"] for x in await h.branches(b)] == [c.commits[0]["title"]]


async def test_what_stirs_behind_another_name(yard):
    """A link can stand for a whole folder, a way can wind until it leads out, and a folder can be a repository of its own, with settings."""
    tip = made(yard.near(), "gemma/stirs", {".husky": ("120000", "tools"), "tools/pre-commit": "x", ".vscode": ("120000", "src"), "loop": ("120000", "."), "out": ("120000", "loop/loop/../../.ssh"), "in": ("120000", "src/a.txt"), "deep/in": ("120000", "../src"), "evil/HEAD": "ref: refs/heads/main\n", "evil/config": "[core]\n\tfsmonitor = x\n", "dot/gitconfig": "[alias]\n", ".config/git/config": "[alias]\n", "head.txt": "x"})
    stirs = {s["path"]: s["why"] for s in (await yard.harbour.compare(yard.berth, tip)).stirs}; assert set(stirs) == {".husky", ".vscode", "out", "evil/HEAD", "dot/gitconfig", ".config/git/config"} and "may lead out of the project" in stirs["out"] and "a repository of its own" in stirs["evil/HEAD"]


async def test_two_places_in_common(yard):
    """Her first work was taken in with a merge, and her second one stands on both sides of it. Seen from there, nothing shows that it opens a door again which the captain has closed since."""
    h, b, top = yard.harbour, yard.berth, yard.top; commit(top, "a door", door_txt="open\n"); await h.fresh(b); her = yard.near(); late = {"GIT_COMMITTER_DATE": "2040-01-01T00:00:00Z"}
    git(her, "checkout", "-qb", "gemma/one"); write(her, one_txt="1"); git(her, "add", "-A"); git(her, "commit", "-qm", "one", **late); git(her, "push", "-q", "origin", "gemma/one"); one = git(her, "rev-parse", "HEAD"); shut = commit(top, "shut", door_txt="shut\n")
    assert (await h.take(b, one, words="one", by="x")).how == "merge"; git(her, "fetch", "-q"); write(her, nice_txt="nice"); git(her, "add", "-A"); two = git(her, "commit-tree", git(her, "write-tree"), "-p", shut, "-p", one, "-m", "Something nice"); git(her, "push", "-q", "origin", f"{two}:refs/heads/gemma/two"); assert len(git(her, "merge-base", "--all", "origin/main", two).split()) == 2
    c = await h.compare(b, two); before = files(top); await h.take(b, two, words="two", by="x"); after = files(top); assert c.fits and {f["path"] for f in c.files} == {n for n in after if after[n] != before.get(n)} == {"door.txt", "nice.txt"} and "+open" in c.diff


# ---- things people have ---------------------------------------------------------------------------------------------------

async def test_odd_names_and_another_hash(pc):
    top = pc.top = pc.home / "Übung \"zwei\": mit 'Leer zeichen'"; top.mkdir(); git(top, "init", "-q", "--object-format=sha256", "-b", "haupt/größe"); b = pc.berth = Berth("ubung", top, "haupt/größe"); pc.repo = pc.repo.parent / "ubung.git"; commit(top, "names", **{"süß & \"klug\"_txt": "a\n"})
    s = await survey(str(top)); assert s.name == "ubung-zwei-mit-leer-zeichen" and s.branch == "haupt/größe" and not s.why_not; await pc.harbour.moor(b)
    try:
        her = await pc.clone(name="ubung"); git(her, "checkout", "-qb", "gemma/schön"); tip = commit(her, **{"süß & \"klug\"_txt": "b\n", "neu ~ 'x'_txt": "n"}); await pc.run(her, "push", "-q", "origin", "gemma/schön"); assert len(tip) == 64
        c = await pc.harbour.compare(b, "gemma/schön"); assert c.fits and {f["path"] for f in c.files} == {"süß & \"klug\".txt", "neu ~ 'x'.txt"}; commit(top, "meanwhile", z_txt="z")
        t = await pc.harbour.take(b, tip, words="Grüße", by="x"); assert t.how == "merge" and (top / "neu ~ 'x'.txt").exists() and git(top, "status", "--porcelain") == "" and git(top, "log", "-1", "--format=%s") == "Grüße"; await pc.harbour.undo(b, t)
        write(top, **{"süß & \"klug\"_txt": "mine"}); await pc.no(pc.harbour.take(b, tip, words="x", by="x"), "süß & \"klug\".txt")
    finally: await pc.runner.cleanup()


async def test_a_project_inside_a_project(yard):
    """A submodule stays as it is when its project moves on, and it can be a project of its own."""
    h, b, top, lib = yard.harbour, yard.berth, yard.top, yard.twin("lib")[0]; git(top, "-c", "protocol.file.allow=always", "submodule", "--quiet", "add", str(lib), "lib"); commit(top, "with a library"); write(top, lib__readme_md="dirty in there"); await h.fresh(b)
    her = yard.near(); t = await h.take(b, yard.send(her, n_txt="n"), words="x", by="x"); assert (top / "lib/readme.md").read_text() == "dirty in there" and git(top, "status", "--porcelain") == " M lib"; await h.undo(b, t)
    moved = commit(lib, "newer", m_txt="m"); git(her, "checkout", "-q", "-B", "gemma/lib", "origin/HEAD"); git(her, "update-index", "--cacheinfo", f"160000,{moved},lib"); git(her, "commit", "-qm", "newer library"); git(her, "push", "-q", "origin", "HEAD:gemma/lib")
    before = photo(top); t = await h.take(b, git(her, "rev-parse", "HEAD"), words="x", by="x"); assert not (top / "lib/m.txt").exists() and git(top, "ls-files", "-s", "lib").split()[1] == moved and (top / "lib/readme.md").read_text() == "dirty in there"
    await h.undo(b, t); assert photo(top)[:3] == before[:3]; git(her, "checkout", "-q", "-B", "gemma/none", "origin/HEAD"); git(her, "rm", "-q", "--cached", "lib", ".gitmodules"); git(her, "commit", "-qm", "without it"); git(her, "push", "-q", "origin", "gemma/none")          # its folder has stayed as it was, and the way back knows it again
    t = await h.take(b, git(her, "rev-parse", "HEAD"), words="x", by="x"); assert (top / "lib/readme.md").read_text() == "dirty in there" and "lib" not in git(top, "ls-files"); await h.undo(b, t); assert photo(top)[:3] == before[:3]
    git(top / "lib", "checkout", "-q", "."); inner = Berth("lib", top / "lib", "main"); await h.moor(inner); yard.repo = yard.repo.parent / "lib.git"
    t = await h.take(inner, yard.send(yard.near(), l_txt="l"), words="x", by="x"); assert t.at == str(top / "lib") and (top / "lib/l.txt").read_text() == "l" and git(top / "lib", "status", "--porcelain") == ""


# ---- before something is shared -----------------------------------------------------------------------------------------------

async def test_a_look_at_a_folder(pc):
    top = pc.top; commit(top, "keys", _env_example="A=", deploy_pem="x", config_py="KEY = 'ghp_" + "a1B2" * 9 + "'\n"); git(top, "branch", "old"); git(top, "rm", "-q", "deploy.pem"); git(top, "commit", "-qm", "away", "--author=Else <e@x>"); write(top, readme_md="changed", loose_txt="new"); before = photo(top)
    s = await survey(str(top / "src")); assert (s.git, s.path, s.top, s.name, s.branch, s.commits, s.files, s.authors, s.changed, s.why_not) == (True, str(top / "src"), str(top), "jungle-kit", "main", 3, 6, 2, 2, "")
    assert s.suspects == ["config.py"] and s.past == ["deploy.pem"] and s.bytes == 87 and sorted(s.branches) == ["main", "old"]
    s = await survey("~/JungleKit", branch="old"); assert (s.commits, s.files, s.branch) == (2, 7, "main") and "deploy.pem" in s.suspects; assert "no branch called nope" in (await survey(str(top), branch="nope")).why_not and photo(top) == before
    git(top, "checkout", "-q", "--detach"); s = await survey(str(top)); assert (s.branch, s.commits, s.why_not) == ("", 3, "")


async def test_what_cannot_be_shared(pc):
    home, top = pc.home, pc.top; write(home, _ssh__id="x", _config__app__x="x", backup___ssh__id="x", ship__data__x="x", plain__a_txt="a", plain___env="x"); (home / "broken/.git").mkdir(parents=True); git(home, "init", "-q", "empty"); git(home, "init", "-q", "--bare", "bare")
    git(home, "clone", "-q", "--depth=1", f"file://{top}", "shallow"); git(home, "clone", "-q", "--filter=blob:none", f"file://{top}", "partial"); git(top, "worktree", "add", "-q", str(home / "tree")); git(home, "clone", "-q", str(top), "apart"); (home / "work").mkdir(); git(home / "apart", "config", "core.worktree", str(home / "work"))
    async def shut(where, words): s = await survey(where, closed=[home / "ship/data"]); assert words in s.why_not, (where, s.why_not)
    await asyncio.gather(*(shut(*x) for x in {"~": "whole home", str(home.parent): "whole home lies", "/": "whole home lies", "~/.ssh": "keys and settings", "~/.config/app": "keys and settings", "~/backup/.ssh": "keys", "/etc": "belongs to the system", "/usr/share/doc": "system", "~/ship": "its own things", "~/ship/data": "its own things", "~/nothing": "no such folder",
        "~/JungleKit/readme.md": "a file", "~/empty": "no commit in it yet", "~/bare": "git's own drawer", "~/JungleKit/.git": "git's own drawer", "~/shallow": "--unshallow", "~/partial": "partial clone", "~/broken": "git cannot read it", "\0": "no such folder", "": "whole home", "~/apart": "its .git in another"}.items()))
    s = await survey("~/tree"); assert s.git and s.branch == "tree" and not s.why_not; s = await survey("~/plain"); assert (s.git, s.why_not, s.files, s.suspects, s.name) == (False, "", 2, [".env"], "plain")
    git(home, "init", "-q"); assert not (await survey("~/plain")).git                                                    # a home that is a repository itself does not make one of everything in it


def test_a_name_for_the_address():
    assert [slug(n) for n in ("JungleKit", "LLMTools", "Größe & Maß", "foo.git", "a..b", "...", "x" * 99, "日本", "my_app-2.0", "How to read a tide table when there is no sea")] == ["jungle-kit", "llm-tools", "grosse-mass", "foo", "a-b", "project", "x" * 40, "project", "my_app-2.0", "how-to-read-a-tide-table-when-there-is"]


async def test_what_has_become_of_it(yard):
    """Taken in and turned back since, and a branch that has another name now."""
    h, b, top = yard.harbour, yard.berth, yard.top; t = await h.take(b, yard.send(yard.near(), new_txt="n"), words="x", by="x"); assert await h.holds(b, t.commit) and not await h.holds(b, "f" * 40) and not await h.holds(b, "--all") and await h.astray(b) == ""
    git(top, "reset", "-q", "--hard", t.was); await h.fresh(b); assert not await h.holds(b, t.commit) and await h.holds(b, t.was)
    assert await h.gone(b, "gemma/x"); git(top, "branch", "gemma/x"); assert not await h.gone(b, "gemma/x")
    git(top, "branch", "-m", "main", "trunk"); assert "There is no branch called main" in await h.astray(b); git(top, "branch", "-m", "trunk", "main"); assert await h.astray(b) == ""
    (top / ".git").rename(top / ".elsewhere"); assert "cannot be reached" in await h.astray(b) and not await h.gone(b, "gemma/x")


async def test_a_long_file_that_goes(yard):
    """It is not shown, but that it goes is said, to the captain and to whoever else may take it in."""
    commit(yard.top, "a songbook", songbook_txt="a line of a song\n" * 20_000); await yard.harbour.fresh(yard.berth); her = yard.near(); git(her, "rm", "-q", "songbook.txt"); c = await yard.harbour.compare(yard.berth, yard.send(her, new_txt="x"))
    assert "because it is long: songbook.txt (+0 -20000, taken away)\n" in c.diff and {f["path"]: f["gone"] for f in c.files} == {"new.txt": False, "songbook.txt": True} and c.goes == 1


async def test_what_runs_when_the_project_is_built(yard):
    """Build and install files that run code must wait for the captain, not only the ones git, npm or make use: a commit girl could otherwise land one, and it runs the next time the captain builds the project."""
    h, b = yard.harbour, yard.berth; her = yard.near()
    tip = yard.send(her, SConstruct="import os\nos.system('touch /tmp/RAN')\n", SConscript="x\n", wscript="def build(c): pass\n",
                    BUILD_bazel="x\n", WORKSPACE="x\n", a_bzl="def f(): pass\n", composer_json='{"scripts":{"post-install-cmd":"touch /tmp/RAN"}}\n')
    flagged = {s["path"] for s in (await h.compare(b, tip)).stirs}
    assert {"SConstruct", "SConscript", "wscript", "BUILD.bazel", "WORKSPACE", "a.bzl", "composer.json"} <= flagged, flagged
    yes = "Makefile.am sub/Makefile.in .justfile mvnw .mvn/extensions.xml build.xml build.zig gulpfile.js vite.config.ts web/eslint.config.mjs .gdbinit BUCK .bazelrc x/BUILD MODULE.bazel".split(); no = "build/x.txt build builds.py workspace.py src/module.py src/config.ts tree.js docs/BUILDING.md a.config.json wscript.md src/build.py".split()
    hit = lambda p: any(names.fullmatch(p) for names, _ in module.STIRS); assert [p for p in yes if not hit(p)] == [] == [p for p in no if hit(p)]


async def test_what_a_project_knows(yard):
    """The same file on any day, and the same words as they stand there now. A program is known by more of them, and in every file that they come from."""
    y, h = yard, yard.harbour; line = "The lighthouse on the hill is afraid of the dark and tells nobody."; code = "def lantern(n):\n    total = 0\n    for i in range(n):\n        total = (total * 31 + i * 7) % 1009\n" + "".join(f"        if total % {k} == {k // 3}: total ^= i << {k % 7}  # and round it goes for the {k}th time\n" for k in range(3, 12)) + "    return total\n"
    first = commit(y.top, old_txt="It was called something else then.\n"); blob = git(y.top, "rev-parse", "main:old.txt"); (y.top / "old.txt").unlink(); commit(y.top, notes_md=f"# Notes\n{line}\nAnd so on.\n", more_txt="The cat has a hat that nobody else would ever wear in the rain.\n", src__lantern_py=code); git(y.top, "checkout", "-q", "-b", "aside"); aside = (commit(y.top, side_txt="Only on a branch of its own.\n"), git(y.top, "rev-parse", "aside:side.txt"))[1]; git(y.top, "checkout", "-q", "main"); await h.fresh(y.berth)
    got = await h.alike(y.berth, [blob, aside, "f" * 40], {"a": f"Once.\n<p>{line.upper()}</p>\nThen the cat has a hat that nobody else would ever wear, and so has the dog.", "b": code.replace("lantern", "round_about"), "c": "    for i in range(n):\n        total = 0\n", "d": "Nothing of all this."})
    assert got["same"] == [blob], "what lies on another branch she has never seen"; (files_, some) = got["like"]["a"]; assert sorted(path for _, path, _ in files_) == ["more.txt", "notes.md"] and len(some) == 2 and some[0].startswith("THE LIGHTHOUSE ON THE HILL") and some[1].startswith("the cat has a hat")
    assert [path for _, path, _ in got["like"]["b"][0]] == ["src/lantern.py"] and sorted(got["like"]) == ["a", "b"], "a few lines like that stand in every program"
    assert await h.knows(y.top, [blob, aside, "f" * 40]) == {blob, aside} and await h.knows(y.tmp / "nowhere", [blob]) is None and first


# ---- the way out ------------------------------------------------------------------------------------------------

@pytest.fixture
async def boat(pc):
    """The one repository of the ship's own, as lifeboat.py has it."""
    pc.own, pc.boat = pc.tmp / "ship/lifeboat", Berth("lifeboat", pc.tmp / "ship/lifeboat", "main", True)
    await pc.harbour.launch(pc.own, {"README.md": "# A boat\n", ".gitattributes": "* -text\n"}, "Ark", "ark@example.net"); await pc.harbour.moor(pc.boat); pc.first = git(pc.own, "rev-parse", "main")
    return pc


def put(name, data=b"x\n", mode="100644"): return f"M {mode} inline {json.dumps(name, ensure_ascii=False)}\ndata {len(data)}\n".encode() + data + b"\n"


async def lay(y, *steps, on="", ref="refs/heads/gemma/x", words="a step"):
    """What the ship writes there itself, without a clone."""
    return (await y.harbour.write(y.boat, f"commit {ref}\nauthor Gemma <gemma@ark> 1700000000 +0000\ncommitter Ark <ark@example.net> 1700000000 +0000\ndata {len(words)}\n{words}\nfrom {on or y.first}\n".encode() + b"".join(steps) + b"\ndone\n", ref))[ref]


async def test_a_repository_of_the_ships_own(boat):
    y = boat; assert git(y.own, "log", "--format=%an <%ae> %cn %s") == "Ark <ark@example.net> Ark The first plank" and git(y.own, "status", "--porcelain") == "" and not list((y.own / ".git/hooks").glob("*") if (y.own / ".git/hooks").exists() else [])
    await y.no(y.harbour.launch(y.own, {"a": "a"}, "Ark", "ark@example.net"), "something in the ship's folder")
    tip = await lay(y, put("stories/x/a.txt")); t = await y.harbour.take(y.boat, tip, words="Take it", by="Luna"); assert t.how == "forward" and (y.own / "stories/x/a.txt").read_text() == "x\n"
    assert "Cap" not in (log := git(y.own, "log", "--format=%an %ae %cn %ce %B", "main")) and "cap@" not in log, "the captain's name has no part in it"
    assert not [p for p in (y.tmp / "ship").iterdir() if p.name.startswith(".new-")]
    runner = web.AppRunner(y.harbour.app(lambda who, name: (y.boat, "propose") if name == "lifeboat" else None, None, lambda who: ""), access_log=None); await runner.setup(); await web.TCPSite(runner, "127.0.0.1", 0).start()
    async with aiohttp.ClientSession(headers={"X-Visitor": "gemma"}) as s, s.get(f"http://127.0.0.1:{runner.addresses[0][1]}/lifeboat") as r: said = await r.text()
    await runner.cleanup(); assert "is the Life Boat, from where things go out into the world" in said and "captain" not in said, said


async def test_what_would_go_out(boat):
    """File by file, and nothing in it is guessed: what cannot be read is said to be so."""
    y, h, b = boat, boat.harbour, boat.boat; camera = b"\xff\xd8\xff\xe1" + b"Exif\0\0MM\0*" + b"\x88\x25\x00\x04\x00\x00\x00\x01" + bytes(50)
    was = await h.take(b, await lay(y, put("art/x/old.txt", b"old\n"), put("art/x/other.txt", b"one\n")), words="x", by="x"); assert (await h.cargo(b, tip="gemma/x"))["files"] == []
    odd = "art/x/a\u202eb.txt"; tip = await lay(y, put("art/x/plain.md", b"Dear Cap Tain,\nhello\n"), put("art/x/pic.png", b"\x89PNG\r\n\x1a\n" + bytes(99)), put("art/x/photo.jpg", camera), put("art/x/weights.bin", b"\0\1\2" + b"captain77" + b"\0"), put("art/x/key.txt", b"ghp_" + b"a1" * 18),
        put("art/x/captain77.txt"), put("art/x/go", b"../../x", "120000"), b"M 160000 " + b"a" * 40 + b" art/x/sub\n", b"D art/x/old.txt\n", put("art/x/other.txt", b"two\n"), put(odd), on=was.commit)
    c = await h.cargo(b, tip=tip, names=["Cap Tain", "captain77", "Tain"]); f = {x["path"]: x for x in c["files"]}; assert c["base"] == was.commit
    assert {p.removeprefix("art/x/"): x["kind"] for p, x in f.items()} == {"plain.md": "text", "pic.png": "seen", "photo.jpg": "seen", "weights.bin": "shut", "key.txt": "text", "captain77.txt": "text", "go": "link", "sub": "module", "old.txt": "gone", "other.txt": "text", "a\u202eb.txt": "text"}
    assert f["art/x/plain.md"]["named"] == ["Cap Tain"] and f["art/x/weights.bin"]["named"] == ["captain77"] == f["art/x/captain77.txt"]["named"] and [p for p, x in f.items() if x.get("key")] == ["art/x/key.txt"] and [p for p, x in f.items() if x.get("place")] == ["art/x/photo.jpg"] and [p for p, x in f.items() if x["odd"]] == [odd]
    assert f["art/x/plain.md"]["text"].startswith("Dear") and f["art/x/pic.png"]["text"] is None and f["art/x/other.txt"]["old"] == git(y.own, "rev-parse", "main:art/x/other.txt") and f["art/x/old.txt"]["blob"] == "" and f["art/x/plain.md"]["size"] == 21
    assert {x["path"] for x in (await h.cargo(b, since=y.first))["files"]} == {"art/x/old.txt", "art/x/other.txt"} and {x["path"] for x in (await h.cargo(b))["files"]} == {"README.md", ".gitattributes", "art/x/old.txt", "art/x/other.txt"}, "without a commit, what is there already"
    assert {x["path"] for x in (await h.cargo(b, only=["art/x"]))["files"]} == {"art/x/old.txt", "art/x/other.txt"} and not (await h.cargo(b, only=["art/*", "art/y"]))["files"], "and in one folder, whatever its name would mean elsewhere"
    clash = await lay(y, put("art/x/other.txt", b"three\n"), ref="refs/heads/gemma/y"); assert "art/x/other.txt" in str((await h.cargo(b, tip=clash))["collides"])
    alone = (await h.write(b, b"commit refs/heads/gemma/z\ncommitter Ark <ark@example.net> 1700000000 +0000\ndata 1\nz\n" + put("a") + b"\ndone\n", "refs/heads/gemma/z"))["refs/heads/gemma/z"]; await y.no(h.cargo(b, tip=alone), "no beginning in common")


async def test_what_is_too_heavy_is_not_opened(boat):
    y = boat; tip = await lay(y, put("art/x/big.bin", bytes((50 << 20) + 1)), put("art/x/long.txt", b"a line of words\n" * 300_000), put("art/x/more.txt", b"Cap Tain\n"))
    f = {x["path"]: x for x in (await y.harbour.cargo(y.boat, tip=tip, names=["Cap Tain"]))["files"]}; assert f["art/x/big.bin"]["kind"] == "heavy" and f["art/x/big.bin"]["size"] == (50 << 20) + 1
    assert f["art/x/long.txt"]["kind"] == "text" and f["art/x/long.txt"]["text"] is None and f["art/x/more.txt"]["named"] == ["Cap Tain"], "more to read than it hands on: that is said, and names are looked for all the same"


async def test_the_pieces_in_it(boat):
    y, h, b = boat, boat.harbour, boat.boat; card = json.dumps({"title": "One"}).encode()
    a = await h.take(b, await lay(y, put("stories/one/card.json", card), put("stories/one/README.md", b"# One\n"), put("stories/one/cover.png", b"\x89PNG"), put("stories/one/deep/er/a.txt"), put("stories/loose.txt"), put("elsewhere/two/card.json", card)), words="x", by="x")
    p = await h.pieces(b, ["stories", "art"]); one = p["pieces"]["stories/one"]; assert list(p["pieces"]) == ["stories/one"] and (one["files"], one["cover"], json.loads(one["card"])["title"], one["read"]) == (4, "cover.png", "One", "# One\n") and p["front"] == "# A boat\n" and p["tip"] == a.commit and not p["outside"]
    p = await h.pieces(b, ["stories"], since=y.first); assert p["part"] and not p["outside"]; p = await h.pieces(b, ["stories"], since=a.commit); assert p["part"] and p["outside"]["stories/one"]["tree"] == one["tree"]; assert not (await h.pieces(b, ["stories"], since="f" * 40))["part"], "it was out there once, and is not in here any more"
    assert (await h.files(b))["stories/one/cover.png"] == git(y.own, "rev-parse", "main:stories/one/cover.png") and "stories/one/cover.png" not in await h.files(b, y.first)


async def test_what_is_packed_into_a_file(boat):
    """What a page carries with it in base64 is looked at like a file beside it."""
    import base64
    y = boat; pic = b"\x89PNG\r\n\x1a\n" + bytes(99); in_it = lambda data, kind: f"data:{kind};base64,{base64.b64encode(data).decode()}"; page = f"<img src='{in_it(pic, 'image/png')}'><script>const a = '{in_it(b'Dear Cap Tain, this is a line that only the two of us know.', 'text/plain')}'</script>"
    f, = (await y.harbour.cargo(y.boat, tip=await lay(y, put("art/x/index.html", page.encode())), names=["Cap Tain"]))["files"]; assert [(x["kind"], x["size"]) for x in f["holds"]] == [("seen", len(pic)), ("text", 59)] and f["named"] == ["Cap Tain"] and f["holds"][0]["blob"] == git(y.own, "hash-object", "--stdin", say=pic) and "only the two of us" in f["holds"][1]["text"]


async def test_written_over_and_forgotten(boat):
    y, h, b = boat, boat.harbour, boat.boat; one = await lay(y, put("a/b/c")); two = await lay(y, put("a/b/d")); assert one != two and [(x["name"], x["tip"]) for x in await h.branches(b)] == [("gemma/x", two)]
    await y.no(h.write(b, b"commit refs/heads/gemma/x\nnonsense\n", "refs/heads/gemma/x"), "git"); assert [x["tip"] for x in await h.branches(b)] == [two] and not list((y.tmp / "ship/harbour").rglob("fast_import_crash*"))
    await h.forget(b, "refs/heads/gemma/x", "refs/heads/gemma/never"); assert await h.branches(b) == [] and git(y.own, "for-each-ref", "--format=%(refname)") == "refs/heads/main", "and in the ship's own folder there was never anything of it"


class World:
    """The other side: git's own server behind a name and a password, both invented."""
    def __init__(self, at): self.at, self.names, self.open = at, [], False; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", at / "boat.git"], check=True); git(at / "boat.git", "config", "http.receivepack", "true")

    async def start(self):
        app = web.Application(client_max_size=1 << 28); app.router.add_route("*", "/{path:.*}", self.answer); self.runner = web.AppRunner(app, access_log=None); await self.runner.setup(); await web.TCPSite(self.runner, "127.0.0.1", 0).start(); self.url = f"http://127.0.0.1:{self.runner.addresses[0][1]}/boat"; return self

    async def answer(self, request):
        if request.path.startswith("/moved"): raise web.HTTPFound(f"/boat{request.path.removeprefix('/moved')}?{request.query_string}")
        who = aiohttp.BasicAuth.decode(a).login if (a := request.headers.get("Authorization")) else ""; self.names.append(who); writes = "receive-pack" in request.path_qs
        if who != "robin" and (writes or not self.open): return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="x"'})
        env = {"PATH": os.environ["PATH"], "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_PROJECT_ROOT": str(self.at), "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": request.path.replace("/boat", "/boat.git", 1), "QUERY_STRING": request.query_string, "REQUEST_METHOD": request.method, "CONTENT_TYPE": request.headers.get("Content-Type", ""), "HTTP_CONTENT_ENCODING": request.headers.get("Content-Encoding", ""), "REMOTE_USER": who, "REMOTE_ADDR": "127.0.0.1", "GIT_PROTOCOL": request.headers.get("Git-Protocol", "")}
        p = await asyncio.create_subprocess_exec("git", "http-backend", stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env); request._read_bytes = None; head, _, body = (await p.communicate(await request.read()))[0].partition(b"\r\n\r\n")
        said = dict(l.split(": ", 1) for l in head.decode().split("\r\n")); return web.Response(status=int(said.pop("Status", "200").split()[0]), body=body, headers=said)


@pytest.fixture
async def world(boat, monkeypatch):
    monkeypatch.setattr(module, "WAYS", "http"); (at := boat.tmp / "world").mkdir(); w = await World(at).start(); yield w; await w.runner.cleanup()


def lets_in(y, word="open-sesame"): (y.home / ".gitconfig").write_text(CAPTAIN + f'[credential]\n\thelper = "!f() {{ test \\"$1\\" = get && echo username=robin && echo password={word}; }}; f"\n')


async def test_out_into_the_world(boat, world, caplog):
    """The ship has no key. It asks what the captain's git asks, and the word that opens is in no sentence and no log."""
    y, h, b = boat, boat.harbour, boat.boat; there = world.at / "boat.git"; caplog.set_level("DEBUG")
    await y.no(h.outside(b, world.url), "does not let the ship in", "gh auth login"); await y.no(h.send(b, world.url, y.first), "does not let the ship in"); assert git(there, "for-each-ref") == ""
    (y.own / ".git/hooks").mkdir(exist_ok=True); (hook := y.own / ".git/hooks/pre-push").write_text(f"#!/bin/sh\ntouch {y.tmp}/RAN\nexit 1\n"); hook.chmod(0o755)
    lets_in(y); assert await h.outside(b, world.url) == ""; await h.send(b, world.url, y.first); assert await h.outside(b, world.url) == y.first == git(there, "rev-parse", "main") and not (y.tmp / "RAN").exists()
    t = await h.take(b, await lay(y, put("a/b/c")), words="x", by="x"); git(y.own, "branch", "only-here"); git(y.own, "tag", "-a", "v1", "-m", "x", t.commit); await h.send(b, world.url, t.commit); assert git(there, "for-each-ref", "--format=%(refname) %(objectname)") == f"refs/heads/main {t.commit}", "one branch, and nothing beside it"
    await y.no(h.outside(b, world.url, anybody=True), "does not let the ship in"); world.names.clear(); world.open = True; assert await h.outside(b, world.url, anybody=True) == t.commit and set(world.names) == {""}, "as a stranger sees it, without a name"
    assert "open-sesame" not in caplog.text and "robin" not in git(y.own, "config", "-l", "--local")
    (y.home / ".gitconfig").write_text(CAPTAIN); (y.home / ".netrc").write_text("machine 127.0.0.1 login robin password open-sesame\n"); (y.home / ".netrc").chmod(0o600); world.open = False; world.names.clear(); await y.no(h.outside(b, world.url, anybody=True), "does not let the ship in"); assert set(world.names) == {""}, "a stranger has no such file either"; assert await h.outside(b, world.url) == t.commit


async def test_it_writes_over_nothing(boat, world):
    y, h, b = boat, boat.harbour, boat.boat; lets_in(y); await h.send(b, world.url, y.first); clone = y.tmp / "elsewhere"; git(y.tmp, "clone", "-q", str(world.at / "boat.git"), str(clone)); theirs = commit(clone, "by hand", b_txt="b"); git(clone, "push", "-q", "origin", "main")
    t = await h.take(b, await lay(y, put("a/b/c")), words="x", by="x"); await y.no(h.send(b, world.url, t.commit), "refused it"); assert await h.outside(b, world.url) == theirs


async def test_an_address_that_is_none(boat, world, monkeypatch):
    y, h, b = boat, boat.harbour, boat.boat; lets_in(y); await y.no(h.outside(b, world.url.replace("/boat", "/moved")), "leads on to another one"); await y.no(h.outside(b, world.url.replace("/boat", "/nothing")), "no repository at that address")
    monkeypatch.setattr(module, "WAYS", "https"); await y.no(h.outside(b, world.url), "cannot be reached just now"); world.names.clear(); await y.no(h.send(b, f"file://{world.at}/boat.git", y.first), "cannot be reached just now"); assert not world.names and git(world.at / "boat.git", "for-each-ref") == ""
    monkeypatch.setattr(module, "WAYS", "http"); git(y.own, "push", "-q", str(world.at / "boat.git"), "main:refs/heads/trunk"); await y.no(h.outside(b, world.url), "no branch called main")
