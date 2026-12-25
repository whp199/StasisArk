"""Everything that can happen at the same time, in the wrong order, or only half: the real harbour with its box, real little repositories, and everybody at once. At the end a small machine that does what everybody can do in any order."""

import asyncio
import collections
import json
import os
import random
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from aboard import ship as sail
from aiohttp import web as http

from stasisark import given, web
from stasisark.harbour import NotNow

pytestmark = pytest.mark.skipif(not (shutil.which("git") and shutil.which("bwrap")), reason="needs git and bubblewrap")
GIRLS = ("gemma", "qwen", "claude")


def git(at, *args, ok=True):
    p = subprocess.run(["git", "-C", str(at), *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert not ok or not p.returncode, f"git {args}: {p.stderr}"
    return p.stdout.rstrip("\n") if ok else not p.returncode


class Quay:
    """A captain with two projects of the same name and one more, a ship, and girls with clones."""
    def __init__(self, tmp, mp): self.tmp, self.mp, self.home, self.ran = tmp, mp, tmp / "captain", 0

    async def open(self):
        (self.home / "bin").mkdir(parents=True); (self.home / ".gitconfig").write_text("[user]\n\tname = Cap\n\temail = cap@example.org\n[advice]\n\tdetachedHead = false\n"); self.mp.setenv("HOME", str(self.home)); self.mp.setenv("GIT_CONFIG_GLOBAL", str(self.home / ".gitconfig"))
        self.kit, self.new, self.old = (self.home / p for p in ("bin/JungleKit", "bin/Diary", "old/Diary"))
        for top in (self.kit, self.new, self.old):
            top.mkdir(parents=True); git(top, "init", "-q", "-b", "main"); (top / ".gitignore").write_text(".env\n"); (top / "a.txt").write_text(f"This is {top.relative_to(self.home)}.\n"); (top / "half.txt").write_text("whole\n"); git(top, "add", "-A"); git(top, "commit", "-qm", "One")
            (top / "half.txt").write_text("half a thought\n"); (top / "new.txt").write_text("not added\n"); (top / ".env").write_text("KEY=1\n")
        await self.sail(); return self

    async def sail(self):
        self.cm = sail(self.tmp, self.mp, only=GIRLS); self.ark = await self.cm.__aenter__(); self.g = self.ark.given; self.h = self.g.harbour
        for s in self.ark.seats.values(): s.boarded = 1.0; s.set_state("awake")
        self.run = http.AppRunner(self.h.app(self.g._find, self.g._pushed, self.g._front), access_log=None, shutdown_timeout=.1); await self.run.setup(); await http.TCPSite(self.run, "127.0.0.1", 0).start(); self.url = f"http://127.0.0.1:{self.run.addresses[0][1]}"

    async def close(self): await self.run.cleanup(); await self.cm.__aexit__(None, None, None)

    def row(self, id): return self.g.pull_row(id)
    def said(self, who): return " ".join(self.ark.seats[who].news)
    async def do(self, name, **k): return await web.VERBS[name](self.ark, **k)
    async def no(self, name, **k):
        try: await self.do(name, **k)
        except NotNow as e: return str(e)
    async def ask(self, who, **k): return await self.ark.tools.call(self.ark.seats[who], "pull_request", k)

    async def push(self, who, branch, slug="jungle-kit", ok=True, on="refs/remotes/o/main", **files):
        """She has a clone, works from where the captain's branch is now, and pushes."""
        at, url, h = self.tmp / "hers" / who / slug, f"{self.url}/{slug}", ("-c", f"http.extraHeader=X-Visitor: {who}"); self.ran += 1
        def work():
            if not at.exists(): at.mkdir(parents=True); git(at, "init", "-q"); git(at, "config", "user.name", who); git(at, "config", "user.email", f"{who}@ark")
            if not git(at, *h, "fetch", "-q", url, "+refs/heads/main:refs/remotes/o/main", ok=False): assert not ok; return False
            git(at, "checkout", "-qf", "--detach", on); [(at / f"{n}.txt").write_text(t) for n, t in (files or {branch.replace("/", "-"): f"{self.ran}\n"}).items()]; git(at, "add", "-A"); git(at, "commit", "-qm", f"{who} {self.ran}"); return git(at, *h, "push", "-qf", url, f"HEAD:refs/heads/{branch}", ok=ok)
        return await asyncio.to_thread(work)

    async def asked(self, who, branch, slug="jungle-kit"): await self.push(who, branch, slug); r = await self.ask(who, do="open", project=slug, branch=branch, title=branch); assert r.ok, r.text; return int(re.search(r"\d+", r.text)[0])
    async def settle(self):
        while jobs := [t for t in self.ark.tasks if t.get_name() == "given"] + [*self.g._going, *self.h._going]: await asyncio.wait(jobs, timeout=20); await asyncio.sleep(0)          # one that is just done is still in the list
    async def look(self): self.g._looked = 0; self.g.beat(); await self.settle()
    def by_hand(self, branch, slug="jungle-kit"): git(self.kit, "fetch", "-q", str(self.h.folder / f"{slug}.git"), branch); return git(self.kit, "merge", "-q", "--no-edit", "FETCH_HEAD", ok=False) or git(self.kit, "merge", "--abort", ok=False) and False
    def in_main(self, commit): return git(self.kit, "merge-base", "--is-ancestor", commit, "main", ok=False)
    def slowly(self, name, before=False):
        """The next call of this one waits until `go` is set: whatever is done then is done in the middle of it."""
        real, begun, go = getattr(self.h, name), asyncio.Event(), asyncio.Event()
        async def slow(*a, **k):
            setattr(self.h, name, real)
            if before: begun.set(); await go.wait()
            r = await real(*a, **k); begun.set(); await go.wait(); return r
        setattr(self.h, name, slow); return begun, go


@pytest.fixture
async def quay(tmp_path, monkeypatch):
    q = await Quay(tmp_path, monkeypatch).open(); await q.do("open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"})
    try: yield q
    finally: await q.close()


async def test_merged_by_hand(quay):
    """She looks at it before the ship has, somebody merges while the ship goes from one to the next, and a branch that was merged is tidied away."""
    q = quay; one, two = await q.asked("gemma", "gemma/one"), await q.asked("gemma", "gemma/two"); assert q.by_hand("gemma/one")
    r = await q.ask("claude", do="look", number=one); assert "(taken in)" in r.text and "take it in yourself" not in r.text and "not decided yet" not in r.text, r.text
    three = await q.asked("gemma", "gemma/three"); await q.look(); begun, go = q.slowly("compare"); q.g._bases.clear(); q.g._looked = 0; q.g.beat(); await begun.wait(); assert q.by_hand("gemma/two"); go.set(); await q.settle(); assert q.in_main(q.row(two)["tip"])          # it has been asked about already, and the other one not yet
    await q.look(); assert q.row(two)["state"] == "taken" and q.row(three)["state"] == "open"
    await q.do("pull_do", id=three, do="branch"); assert git(q.kit, "merge", "-q", "--no-edit", "gemma/three", ok=False) and git(q.kit, "branch", "-d", "gemma/three", ok=False) and "can be opened again" in await q.no("pull_do", id=three, do="reopen")
    v = await q.do("pull", id=three); assert v["state"] == "taken" and not v["lost"] and v["taken"]["how"] == "hand" and "deleted" not in (await q.ask("gemma", number=three)).text


async def test_merged_by_hand_and_then_brought_up_to_date(quay):
    """The captain has merged it, and before the ship looks she has pulled main into her branch. There is nothing left in it then, and still it came in. So with what was declined, merged all the same and opened again."""
    q = quay; one, two = await q.asked("gemma", "gemma/one"), await q.asked("gemma", "gemma/two"); tips = [q.row(n)["tip"] for n in (one, two)]; await q.do("pull_do", id=two, do="decline"); (q.kit / "a.txt").write_text("The captain's own.\n"); git(q.kit, "commit", "-qm", "Mine", "a.txt"); assert q.by_hand("gemma/one") and q.by_hand("gemma/two")
    at, h, url = q.tmp / "hers/gemma/jungle-kit", ("-c", "http.extraHeader=X-Visitor: gemma"), f"{q.url}/jungle-kit"
    def up_to_date(): git(at, *h, "fetch", "-q", url, "+refs/heads/main:refs/remotes/o/main"); git(at, "checkout", "-q", "--detach", tips[0]); git(at, "merge", "-q", "refs/remotes/o/main"); git(at, *h, "push", "-q", url, "HEAD:refs/heads/gemma/one")
    await asyncio.to_thread(up_to_date); await q.settle(); await q.do("pull_do", id=two, do="reopen"); await q.look()
    for n, tip in zip((one, two), tips): p = q.row(n); assert (p["state"], p["tip"], p["files"], json.loads(p["taken"])["how"]) == ("taken", tip, 1, "hand")
    three = await q.asked("gemma", "gemma/three"); await asyncio.to_thread(git, at, *h, "push", "-qf", url, "refs/remotes/o/main:refs/heads/gemma/three"); await q.settle(); await q.look(); assert (q.row(three)["state"], q.row(three)["files"]) == ("open", 0)          # put back to where main stands: nothing of it ever came in
    git(q.kit, "commit", "-q", "--allow-empty", "-m", "And on"); await asyncio.to_thread(up_to_date); await asyncio.to_thread(git, at, *h, "push", "-qf", url, "refs/remotes/o/main:refs/heads/gemma/three"); await q.settle(); was = q.row(three); assert was["tip"] == git(q.kit, "rev-parse", "main"); await q.look(); assert q.row(three) == was          # nor is it pushed anew every minute


async def test_pushed_while_it_is_decided(quay):
    """What comes after that is not in it, and she hears so. At the door nobody could know it yet."""
    q = quay; one = await q.asked("gemma", "gemma/one"); tip = q.row(one)["tip"]; begun, go = q.slowly("take"); t = asyncio.ensure_future(q.do("pull_do", id=one, do="take")); await begun.wait(); pushing = asyncio.ensure_future(q.push("gemma", "gemma/one", on="HEAD", more="more\n"))
    while not q.g.lock(q.row(one))._waiters: await asyncio.sleep(.02)          # it has arrived, and stands behind the captain
    go.set(); assert (await t)["state"] == "taken"; await pushing; await q.settle(); assert q.row(one)["tip"] == tip and 'What you have just pushed to gemma/one came after Captain had decided about your pull request 1, "gemma/one" (JungleKit), so it is not in that one.' in q.said("gemma")
    two = await q.asked("claude", "claude/two"); await q.push("claude", "claude/two", on="HEAD", more="more\n"); await q.settle(); assert "came after" not in q.said("claude") and q.row(two)["files"] == 2 and (await q.ask("claude", do="take", number=two)).ok; await q.push("claude", "claude/two", on="HEAD", last="last\n"); await q.settle(); assert "came after" not in q.said("claude")          # and who has decided it herself knows


async def test_pushed_while_it_is_found(quay):
    """The ship just finds in main what she had asked for, and in that moment she pushes something more. That is not in there, so nobody says that everything is."""
    q = quay; one = await q.asked("gemma", "gemma/one"); assert q.by_hand("gemma/one"); begun, go = q.slowly("compare"); q.g._looked = 0; q.g.beat(); await begun.wait(); await q.push("gemma", "gemma/one", on="HEAD", more="more\n"); go.set(); await q.settle()
    p = q.row(one); assert p["state"] == "open" and not q.in_main(p["tip"]) and p["files"] == 1 and "Everything in your pull request" not in q.said("gemma")


async def test_a_no_far_down_in_a_long_branch(quay):
    """Only the first hundred commits are in the list, and what the captain has said no to may lie further down."""
    q = quay; await q.push("claude", "claude/one"); at = q.tmp / "hers/claude/jungle-kit"; subprocess.run(["sh", "-c", 'p=$(git rev-parse HEAD); for i in $(seq 105); do p=$(git commit-tree -p $p -m $i "HEAD^{tree}"); done; git checkout -q --detach $p'], cwd=at, check=True); await q.push("claude", "claude/one", on="HEAD", a2="a\n")
    r = await q.ask("claude", do="open", project="jungle-kit", branch="claude/one", title="One"); one = q.g.pulls()[0]["id"]; assert r.ok, r.text; await q.do("pull_do", id=one, do="decline"); await q.push("claude", "claude/two", on="HEAD", b="b\n")
    r = await q.ask("claude", do="open", project="jungle-kit", branch="claude/two", title="Long"); assert r.ok and "said no to something in it before: that was pull request 1" in r.text and "yourself" not in r.text, r.text
    v = await q.do("pull", id=one + 1); assert v["more"] == 8 and len(v["commits"]) == 100 and "rest" not in v; r = await q.ask("claude", do="take", number=one + 1); assert not r.ok and "So this time the captain decides" in r.text and not q.in_main(q.row(one)["tip"])


async def test_in_again_at_the_same_place(quay):
    """The upper one of two is taken in, undone and taken in again, and their branch stands where it stood when the ship last looked."""
    q = quay; one = await q.asked("gemma", "gemma/one"); await q.push("gemma", "gemma/two", on="HEAD", b="b\n")
    assert (await q.ask("gemma", do="open", project="jungle-kit", branch="gemma/two", title="two")).ok; two = one + 1
    for _ in range(2):
        await q.do("pull_do", id=two, do="take"); await q.look(); assert q.row(one)["state"] == "taken"; await q.do("pull_do", id=two, do="undo"); await q.settle(); assert q.row(one)["state"] == q.row(two)["state"] == "open"


async def test_undone_and_closed_at_once(quay):
    q = quay; one = await q.asked("gemma", "gemma/one"); was = git(q.kit, "rev-parse", "main"); await q.do("pull_do", id=one, do="take"); begun, go = q.slowly("undo"); t = asyncio.ensure_future(q.do("pull_do", id=one, do="undo")); await begun.wait()
    await q.do("close_folder", id=1); go.set(); assert (await t)["state"] == "closed" and git(q.kit, "rev-parse", "main") == was and "is not in there any more, and main is as it was before" in q.said("gemma") and "open again" not in q.said("gemma")
    assert "closed" in await q.no("pull_do", id=one, do="take")
    # and the same while something is opened again, or goes out together with another one
    id = (await q.do("open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; one = await q.asked("gemma", "gemma/one"); await q.push("gemma", "gemma/two", on="HEAD", b="b\n"); r = await q.ask("gemma", do="open", project="jungle-kit", branch="gemma/two", title="two"); assert r.ok; two = one + 1
    await q.do("pull_do", id=two, do="take"); await q.look(); assert q.row(one)["state"] == "taken"; real, there, on = q.h.compare, asyncio.Event(), asyncio.Event()
    async def slow(b, tip, since=""):
        c = await real(b, tip, since)
        if tip == q.row(one)["tip"]: there.set(); await on.wait()
        return c
    q.h.compare = slow; await q.g.act(two, "undo"); await there.wait(); await q.do("close_folder", id=id); on.set(); await q.settle(); q.h.compare = real; assert q.row(one)["state"] == "taken"
    id = (await q.do("open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; three = await q.asked("gemma", "gemma/three"); await q.do("pull_do", id=three, do="take"); git(q.kit, "reset", "-q", "--keep", "HEAD~1"); assert (await q.do("pull", id=three))["lost"]; begun, go = q.slowly("compare"); t = asyncio.ensure_future(q.no("pull_do", id=three, do="reopen")); await begun.wait(); await q.do("close_folder", id=id); go.set()
    assert "not open to anybody" in await t and q.row(three)["state"] == "taken"


async def test_turned_back_since(quay):
    """The card is older than `git reset`, or than `git commit --amend`. Nothing has come after it, and there is no commit that `git revert` could take back."""
    q = quay; one = await q.asked("gemma", "gemma/one"); await q.do("pull_do", id=one, do="take"); git(q.kit, "reset", "-q", "--keep", "HEAD~1"); assert "turned back or written anew" in (no := await q.no("pull_do", id=one, do="undo")) and "revert" not in no
    assert (await q.do("pull", id=one))["lost"]; await q.do("pull_do", id=one, do="reopen"); await q.do("pull_do", id=one, do="take"); git(q.kit, "commit", "-q", "--allow-empty", "-m", "more"); assert "Something has come after it on main. `git revert" in await q.no("pull_do", id=one, do="undo")


async def test_what_was_so_when_git_began_to_look(quay):
    q = quay; one, two = await q.asked("gemma", "gemma/one"), await q.asked("gemma", "gemma/two"); begun, go = q.slowly("compare"); t = asyncio.ensure_future(q.do("pull", id=one)); await begun.wait(); await q.do("pull_do", id=one, do="take"); go.set(); v = await t; assert v["state"] == "taken" and v["can_undo"]
    three = await q.asked("gemma", "gemma/three"); await q.do("pull_do", id=three, do="branch"); begun, go = q.slowly("compare"); t = asyncio.ensure_future(q.do("pull", id=three)); await begun.wait(); git(q.kit, "merge", "-q", "--no-edit", "gemma/three"); git(q.kit, "branch", "-d", "gemma/three"); await q.look(); go.set(); v = await t; assert v["taken"]["how"] == "hand" and not v["lost"]          # merged and tidied away, and the card says neither that it is only a branch nor that it is lost
    begun, go = q.slowly("compare"); t = asyncio.ensure_future(q.ask("claude", number=two)); await begun.wait(); await q.do("change_folder", id=1, to={"gemma": "propose"}); go.set(); r = await t; assert "diff --git" not in r.text and "not open to you any more" in r.text and "yourself" not in r.text, r.text


async def test_a_right_that_goes_while_she_waits(quay):
    """Somebody else is just taking something in, and that takes its time. By the time it is her turn she may not any more."""
    q = quay; one = await q.asked("claude", "claude/one"); was = git(q.kit, "rev-parse", "main"); await q.h._hand.acquire(); t = asyncio.ensure_future(q.ask("claude", do="take", number=one)); await asyncio.sleep(.4)
    await q.do("change_folder", id=1, to={"gemma": "propose", "claude": "look"}); q.h._hand.release(); r = await t; assert not r.ok and "the captain takes things in" in r.text and git(q.kit, "rev-parse", "main") == was and q.row(one)["state"] == "open"


async def test_another_project_under_that_name(quay):
    """A question of hers waits for its turn, or the ship is looking around, while one project is closed and another one of that name is opened to somebody else."""
    q = quay; id = (await q.do("open_folder", path="~/bin/Diary", to={"gemma": "propose"}))["id"]; g = q.g._row(id); has = lambda: git(q.h.folder / "diary.git", "show", "main:a.txt")
    for _ in range(3): await q.h._hers["gemma"].acquire()
    def what_is_there():
        try: return urllib.request.urlopen(urllib.request.Request(f"{q.url}/diary/info/refs?service=git-upload-pack", headers={"X-Visitor": "gemma"}), timeout=20).read().decode()
        except urllib.error.HTTPError as e: return e.code
    first, t = asyncio.ensure_future(asyncio.to_thread(what_is_there)), asyncio.ensure_future(q.push("gemma", "gemma/one", "diary", ok=False)); await asyncio.sleep(.3); await q.do("close_folder", id=id); await q.do("open_folder", path="~/old/Diary", to={"qwen": "look"}); [q.h._hers["gemma"].release() for _ in range(3)]
    assert await first == 404 and await t is False and has() == "This is old/Diary." and not git(q.tmp / "hers/gemma/diary", "for-each-ref"); await q.h.fresh(q.g._berth(g)); assert has() == "This is old/Diary."
    # and while the ship fetches what is new for her
    await q.do("close_folder", id=q.g._rows()[0]["id"]); id = (await q.do("open_folder", path="~/bin/Diary", to={"gemma": "propose"}))["id"]; begun, go = q.slowly("fresh"); first = asyncio.ensure_future(asyncio.to_thread(what_is_there)); await begun.wait(); await q.do("close_folder", id=id); await q.do("open_folder", path="~/old/Diary", to={"qwen": "look"}); go.set(); assert await first == 404


async def test_the_lights_go_out_in_the_middle(quay):
    """Between two things that belong together: her commits are in and the ship has not written it down, or a project is closed and what was asked for in it not yet."""
    q = quay; one, two = await q.asked("gemma", "gemma/one"), await q.asked("gemma", "gemma/two"); await q.h.take(q.g._berth(q.g._row(1)), q.row(one)["tip"], words="One", by="Captain"); await q.close(); await q.sail(); await q.look()
    assert q.row(one)["state"] == "taken" and q.row(two)["state"] == "open" and "taken in by Captain" in git(q.kit, "reflog", "-1", "main") and "As far as the ship knows" in await q.no("pull_do", id=one, do="undo")
    q.ark.store.update("given", 1, gone=1.0, slug="jungle-kit~1"); await q.close(); await q.sail(); assert q.row(two)["state"] == "closed" and q.row(one)["state"] == "taken"


async def test_a_disk_that_stops_answering(quay, monkeypatch):
    """In the middle of being read, so it has just said that the folder is there. The others are none the worse for it, also the one whose name begins in the same way."""
    q = quay; one = await q.asked("gemma", "gemma/one"); wake, real, hers = threading.Event(), given._Show.mark, q.g.place("gemma")
    for n in ("notes", "notes.old"): (q.home / "bin" / n).mkdir(); (q.home / "bin" / n / "a.txt").write_text("a")
    id = (await q.do("open_folder", path="~/bin/notes", to={"gemma": "look"}))["id"]; await q.look(); (q.home / "bin/notes/a.txt").write_text("and more"); monkeypatch.setattr(given, "READS", .2, raising=False)
    monkeypatch.setattr(given._Show, "mark", lambda self, top: (Path(top).name != "notes" or wake.wait(20), real(self, top))[1]); q.g._looked = 0; q.g.beat(); await asyncio.sleep(.2)
    try:
        await asyncio.wait_for(q.do("open_folder", path="~/bin/notes.old", to={"gemma": "look"}), 5); assert (hers / "notes.old/a.txt").read_text() == "a" and q.by_hand("gemma/one")
        for _ in range(60): q.g._looked = 0; q.g.beat(); await asyncio.sleep(.05)
        assert q.row(one)["state"] == "taken" and "takes very long to read ~/bin/notes just now" in q.g.away[id] and (hers / "notes/a.txt").read_text() == "a"
        (left := hers / ".notes.old.draft").mkdir(); await q.do("close_folder", id=id)
    finally: wake.set()
    await q.settle(); assert left.is_dir() and not (hers / "notes").exists() and not q.g._reading


async def test_the_ship_closes_while_a_sister_takes_something_in(tmp_path, monkeypatch):
    """That happens on her own computer, so it may not go off before."""
    from stasisark.box import Computer
    from stasisark.tools import pulls as tool
    (tmp_path / "captain").mkdir(); monkeypatch.setenv("HOME", str(tmp_path / "captain")); at, n, kept, begun, real = "/ark/shared/projects/lemon-snake", 1500, [], asyncio.Event(), tool._git
    async with sail(tmp_path, monkeypatch, only=("gemma", "qwen")) as ark:
        for w, s in ark.seats.items(): s.boarded = 1.0; ark.computers[w] = Computer(w, s.home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=s.name)
        ask = lambda who, **a: ark.tools.call(ark.seats[who], "pull_request", a); await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake"})
        for who, c in (("qwen", f"cd {at} && git init -q && for i in $(seq {n}); do echo $i > f$i.txt; done && git add -A && git commit -qm first"), ("gemma", f"git clone -q {at} ~/ls && cd ~/ls && git switch -qC gemma/red origin/HEAD && for i in $(seq {n}); do echo red >> f$i.txt; done && git commit -qam red && git push -qf origin gemma/red")): assert (r := await ark.computers[who].run(c)).code == 0, r.out
        assert (await ask("gemma", do="open", project="Lemon Snake", branch="gemma/red", title="red")).ok and (await ask("qwen", number=1)).ok
        async def slow(c, p, *a, **k):
            if a[0] == "merge": asyncio.get_running_loop().call_later(.03, begun.set)
            return await real(c, p, *a, **k)
        monkeypatch.setattr(tool, "_git", slow); t = asyncio.ensure_future(ask("qwen", do="take", number=1)); await begun.wait(); close = ark.store.close; monkeypatch.setattr(ark.store, "close", lambda: (kept.append(ark.given.pull_row(1)["state"]), close()))
    r = await t; top = tmp_path / "data/shared/projects/lemon-snake"; assert r.ok and kept == ["taken"] and all("red" in (top / f"f{i}.txt").read_text() for i in range(1, n + 1)), (kept, r.text)


async def test_her_computer_goes_off_while_she_takes_something_in(tmp_path, monkeypatch):
    """The ship switches it off when the disk is full, or git needs more than a minute. Nobody says then that nothing has happened, and it is not switched on again for one more question."""
    from stasisark.box import Computer
    from stasisark.tools import pulls as tool
    (tmp_path / "captain").mkdir(); monkeypatch.setenv("HOME", str(tmp_path / "captain")); at, real = "/ark/shared/projects/lemon-snake", Computer.run
    async def run(self, cmd, **k):
        if cut := "merge --no-ff" in cmd: asyncio.get_running_loop().call_later(.3, lambda: ark.spawn(self.down(), "brake"))
        return await real(self, "sleep 9; " * cut + cmd, **k)
    async with sail(tmp_path, monkeypatch, only=("gemma", "qwen")) as ark:
        for w, s in ark.seats.items(): s.boarded = 1.0; ark.computers[w] = Computer(w, s.home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=s.name)
        ask = lambda who, **a: ark.tools.call(ark.seats[who], "pull_request", a); await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake"})
        for who, c in (("qwen", f"cd {at} && git init -q && echo a > a && git add -A && git commit -qm first"), ("gemma", f"git clone -q {at} ~/ls && cd ~/ls && git switch -qC gemma/red origin/HEAD && echo red > a && git commit -qam red && git push -qf origin gemma/red")): assert (r := await ark.computers[who].run(c)).code == 0, r.out
        assert (await ask("gemma", do="open", project="Lemon Snake", branch="gemma/red", title="red")).ok and (await ask("qwen", number=1)).ok
        monkeypatch.setattr(Computer, "run", run); r = await ask("qwen", do="take", number=1); assert not r.ok and "cut off in the middle" in r.text and "nothing is taken in" not in r.text and ark.given.pull_row(1)["state"] == "open" and not ark.computers["qwen"].running
        # and once more, and somebody looks at it when git is through and the ship has not written it down yet: that is one piece of news and not two
        monkeypatch.setattr(Computer, "run", real); its, begun, go, through = tool._git, asyncio.Event(), asyncio.Event(), []
        async def slow(c, p, *a, **k):
            if through and a[0] == "rev-parse" and not begun.is_set(): begun.set(); await go.wait()
            r = await its(c, p, *a, **k); a[0] == "merge" and through.append(r); return r
        monkeypatch.setattr(tool, "_git", slow); t = asyncio.ensure_future(ask("qwen", do="take", number=1)); await begun.wait(); await ask("gemma", number=1); go.set(); assert (await t).ok and len([n for n in ark.seats["gemma"].news if "taken in" in n]) == 1 == len([e for e in ark.store.events(types=["pull"]) if e.data["do"] == "taken"]), ark.seats["gemma"].news


# ---- everybody, in any order -------------------------------------------------------------------
@pytest.mark.parametrize("seed", (1,))
async def test_everybody_at_once(tmp_path, monkeypatch, seed):
    """Two or three things at a time, and now and then the ship goes off. After each time: the captain's folder is as they left it, what is open can be decided, what is taken is in there or says that it is not, and nobody holds a lock any more."""
    q, r, log = await Quay(tmp_path, monkeypatch).open(), random.Random(seed), []; opened = lambda: next(iter(q.g._rows()), None); await q.do("open_folder", path="~/bin/JungleKit", to=dict.fromkeys(GIRLS, "commit")); [await q.asked(w, f"{w}/{b}") for w in GIRLS[:2] for b in "ab"]
    async def girl(who, k):
        if k % 3 == 0 and opened(): await q.push(who, f"{who}/{'abc'[k % 7 % 3]}", ok=False); return (await q.ask(who, do="open", project="jungle-kit", branch="abc"[k % 7 % 3], title=str(k))).text
        n = r.choice([p["id"] for p in q.g.pulls()]); await q.ask(who, number=n); return (await q.ask(who, do=("take", "withdraw")[k % 11 == 0], number=n)).text
    async def page(k, do="take undo take undo branch reopen decline look".split()): n = r.choice([p["id"] for p in q.g.pulls()]); do = do[k % 8]; return n, await (q.no("pull", id=n) if do == "look" else q.no("pull_do", id=n, do=do))
    async def hand(k):
        if k % 4 == 0: (q.kit / "a.txt").open("a").write(f"{k}\n"); await asyncio.to_thread(git, q.kit, "commit", "-qm", "C", "a.txt")
        elif k % 4 == 1: return git(q.kit, "rev-list", "--first-parent", "--count", "main") > "2" and git(q.kit, "reset", "-q", "--keep", "HEAD~1", ok=False)
        elif some := [p["branch"] for p in q.g.pulls() if p["state"] == "open"]: return await asyncio.to_thread(q.by_hand, r.choice(some)) if git(q.h.folder / "jungle-kit.git", "rev-parse", "-q", "--verify", b := f"refs/heads/{some[0]}", ok=False) else b
    async def folder(k): g = opened(); return await (q.no("close_folder", id=g["id"]) if g and k % 3 == 0 else q.no("change_folder", id=g["id"], to={w: r.choice(("look", "commit", "commit")) for w in GIRLS}) if g else q.no("open_folder", path="~/bin/JungleKit", to=dict.fromkeys(GIRLS, "commit")))
    async def one(what, k, wait):
        await asyncio.sleep(wait); out = await asyncio.wait_for({"girl": lambda: girl(GIRLS[k % 2], k), "page": lambda: page(k), "hand": lambda: hand(k), "folder": lambda: folder(k), "look": q.look}[what](), 25); log.append((what, k, str(out)[:200]))
    for n in range(8):
        some = r.choices(("girl", "page", "folder", "look"), (4, 6, .7, 2), k=r.choice((1, 2, 3))) + ["hand"] * (r.random() < .4); log.append(f"--- {n}"); await asyncio.gather(*(one(x, r.randrange(1000), r.random() * .2 * (len(some) > 1)) for x in some))
        if n % 6 == 5: await q.settle(); await q.close(); await q.sail()
        if not opened(): await folder(1)
        await q.look(); told = log[-8:]
        assert not [k for k, l in [*q.g._locks.items(), *q.h._locks.items(), *q.g._laying.items(), (0, q.h._hand)] if l.locked()] and q.h._thinking._value == 3 and not any(q.h._pushes.values()), told
        assert set(git(q.kit, "status", "--porcelain", "-uall").split("\n")) == {" M half.txt", "?? new.txt"} and [(q.kit / f).read_text() for f in ("half.txt", "new.txt", ".env")] == ["half a thought\n", "not added\n", "KEY=1\n"] and not list((q.kit / ".git").rglob("*.lock")) and not [f.name for f in q.h.folder.iterdir() if f.name[0] == "." or f.suffix == ".half"], told
        for p in map(lambda p: q.row(p["id"]), q.g.pulls()):
            if not (g := q.g._still(p["given"])): assert p["state"] != "open", (p["id"], told); continue
            v = await q.do("pull", id=p["id"]); assert not v["why"], (v["why"], told)
            if p["state"] == "open": assert not q.in_main(p["tip"]) or not p["files"], (p["id"], told)
            if v["state"] == "taken": t = json.loads(q.row(p["id"])["taken"]); there = git(q.kit, "rev-parse", "-q", "--verify", f"refs/heads/{t['into']}", ok=False) if t["how"] == "branch" else q.in_main(t["commit"]) or q.in_main(p["tip"]); assert v["lost"] is not there or v["in_already"], (p["id"], t, told)
    did = collections.Counter(e.data["do"] for e in q.ark.store.events(types=["pull"])); await q.close(); assert did["taken"] and did["opened"], did
