"""The captain's own projects, open to the girls. Git itself is played here (test_harbour.py has the real one); a sister's project has real git on real computers."""

import ast
import asyncio
import json
import os
import shutil
import subprocess
import threading
import time
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from aboard import ship as sail

from stasisark import given, hand, logbook, memory, web
from stasisark.egress import Aboard, Egress
from stasisark.harbour import Compare, NotNow, Taken

BRANCH = {"gemma/typo": "a" * 40}


class Quay:
    """Stands in for the harbour: it remembers what it was asked."""
    def __init__(self, folder): self.folder, self.did, self.there, self.stirs, self.base = folder, [], dict(BRANCH), [], "m" * 40; self.own, self.since, self.many, self.out, self.why, self.at = set(), "", {}, set(), "", ""
    async def moor(self, b): self.did.append(("moor", b.slug, b.branch))
    async def cast_off(self, slug): self.did.append(("off", slug))
    async def fresh(self, b): return False
    async def astray(self, b): return self.why
    async def gone(self, b, name): return name in self.out
    async def holds(self, b, commit): return commit not in self.out
    async def branches(self, b, who=""): return [{"name": n, "tip": t} for n, t in self.there.items() if n.startswith(f"{who}/" if who else "")]
    async def compare(self, b, tip, since=""):
        if "/" in tip and tip not in self.there: raise NotNow(f"There is no branch {tip}.")
        self.since = since; return Compare(more=0, fits=True, collides=[], behind=0, in_already=self.there.get(tip, tip) in self.own, base=self.base, tip=self.there.get(tip, tip), commits=[{"id": "a" * 40, "who": "Gemma-chan", "when": 0, "title": "Fix it", "text": ""}], files=[{"path": "a.txt", "was": "", "plus": 1, "minus": 1, "kind": "text"}], plus=1, minus=1, diff="-teh\n+the", stirs=self.stirs, **self.many)
    async def _as_seen(self, b, seen):
        if seen in self.out: raise NotNow(f"{b.branch} was turned back since you looked, or written anew, so this may bring more than you have seen.")
    async def take(self, b, tip, *, words, by, still=lambda at: None, seen=""): await self._as_seen(b, seen); still(self.at); self.did.append(("take", tip, words, by)); self.base = "n" * 40; self.out.discard(self.base); return Taken("merge", "n" * 40, "m" * 40, b.branch, str(b.top))
    async def as_branch(self, b, tip, name, seen=""): await self._as_seen(b, seen); self.did.append(("branch", tip, name)); return Taken("branch", tip, "", name, "")
    async def undo(self, b, t): self.did.append(("undo", t.commit)); self.base = t.was; self.out.add(t.commit)
    def app(self, *a): from aiohttp import web; return web.Application()


@pytest.fixture
async def aboard(tmp_path, monkeypatch):
    monkeypatch.setattr(given, "Harbour", Quay); monkeypatch.setenv("HOME", str(tmp_path / "captain")); home = tmp_path / "captain"
    kit = home / "bin" / "JungleKit"; kit.mkdir(parents=True); (kit / "a.txt").write_text("teh drums"); (home / "bin" / "notes" / "more").mkdir(parents=True); (home / ".ssh").mkdir()
    for c in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=C", "-c", "user.email=c@localhost", "commit", "-qm", "One"]): subprocess.run(["git", "-C", kit, *c], check=True)
    for f, t in {"plan.txt": "Water the ferns.", "more/a.md": "a", ".env": "KEY=1", "my_token.txt": "x", ".hidden/x": "x"}.items(): p = home / "bin" / "notes" / f; p.parent.mkdir(exist_ok=True); p.write_text(t)
    (home / "bin" / "notes" / "out").symlink_to("/etc"); (home / "bin" / "notes" / "more" / "up").symlink_to("../../JungleKit"); (home / "bin" / "notes" / "same").symlink_to("plan.txt")
    async with sail(tmp_path, monkeypatch, only=("gemma", "qwen", "claude")) as ark:
        ark.stasis._shares = True
        for s in ark.seats.values(): s.boarded = 1.0
        ark.seats["gemma"].file.mind.endpoint = "basalt"
        yield ark


def said(ark, who): return " ".join(ark.seats[who].news)
def do(ark, verb, **k): return web.VERBS[verb](ark, **k)
async def ask(ark, who, **a): return await ark.tools.call(ark.seats[who], "pull_request", a)
async def settle(ark):
    while jobs := [t for t in ark.tasks if t.get_name() == "given"]: await asyncio.gather(*jobs); await asyncio.sleep(0)          # one that is just done is still in the list, and to wait for it alone would never let anybody take it out


async def test_choosing_a_folder(aboard):
    ark = aboard; r = await do(ark, "folders"); assert r["at"] == "~" and [f["name"] for f in r["here"]] == ["bin"]          # nothing hidden
    r = await do(ark, "folders", under="~/bin"); assert r["here"] == [{"name": "JungleKit", "git": True}, {"name": "notes", "git": False}] and r["up"] == "~"
    with pytest.raises(NotNow): await do(ark, "folders", under="~/nowhere")
    s = await do(ark, "survey", path="~/bin/notes"); assert not s["git"] and s["files"] == 2 and "Claude" in s["outside"] and "Gemma-chan" not in s["outside"]
    assert set(s["suspects"]) == {".env", "my_token.txt"} and "KEY" not in str(s)


async def test_who_may_do_what(aboard):
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "look"}, about="A radio."))["id"]
    g, = web.state(ark)["given"]; assert g["to"] == {"gemma": "propose", "claude": "look"} and g["slug"] == "jungle-kit" and g["open"] == 0 and g["branch"] == "main" and g["path"] == "~/bin/JungleKit"
    assert ark.given._find("gemma", "junglekit")[1] == ark.given._find("gemma", "jungle-kit")[1] == "propose" and ark.given._find("qwen", "jungle-kit") is None and ark.given._find("gemma", "other") is None
    assert "git clone http://git.ark/jungle-kit" in said(ark, "gemma") and "A radio." in said(ark, "gemma") and "look at it" in said(ark, "claude") and not said(ark, "qwen")
    assert str(Path.home()) not in said(ark, "gemma") + ark.given._front("gemma") + (await ask(ark, "gemma")).text + memory.waking_page(ark, ark.seats["gemma"])          # nothing about the captain's disk
    assert "http://git.ark/jungle-kit. You can only look at it" in (await ask(ark, "claude")).text and "only look" not in (await ask(ark, "gemma")).text
    assert "jungle-kit" in ark.given._front("gemma") and "Nothing" in ark.given._front("qwen") and "JungleKit" in memory.waking_page(ark, ark.seats["gemma"])
    for bad in ({}, {"nobody": "look"}, {"gemma": "everything"}):
        with pytest.raises(NotNow): await do(ark, "open_folder", path="~/bin/notes", to=bad)
    with pytest.raises(NotNow): await do(ark, "open_folder", path="~/bin/JungleKit", to={"qwen": "look"})                                    # open already
    await do(ark, "change_folder", id=id, to={"gemma": "commit", "qwen": "look"}); assert "take them in now" in said(ark, "gemma") and "not open to you any more" in said(ark, "claude") and "git clone" in said(ark, "qwen")
    await do(ark, "close_folder", id=id); assert not web.state(ark)["given"] and ark.given._find("gemma", "jungle-kit") is None and ("off", "jungle-kit") in ark.given.harbour.did
    assert (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"})) and web.state(ark)["given"][0]["slug"] == "jungle-kit"          # and open again under its old name


async def test_a_pull_request(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "qwen": "propose", "claude": "look"})
    assert not (r := await ask(ark, "gemma", do="open", project="JungleKit", branch="other", title="x")).ok and "git push origin HEAD:gemma/other" in r.text and "gemma/typo" in r.text
    assert not (await ask(ark, "claude", do="open", project="jungle-kit", branch="claude/x", title="x")).ok and not (await ask(ark, "gemma", do="open", project="nothing", branch="x", title="x")).ok
    r = await ask(ark, "gemma", do="open", project="http://git.ark/JungleKit.git", branch="origin/typo", title='The "typo"\nin the title', text="It was\nwrong."); assert r.ok and "Pull request 1 is open" in r.text and "The captain decides" in r.text
    p, = web.state(ark)["pulls"]; assert p["title"] == 'The "typo" in the title' and p["to"] == "captain" and p["state"] == "open" and p["fresh"] and p["files"] == 1 and p["on"] == "JungleKit"
    assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="gemma/typo", title="The typo")).text.startswith("Pull request 1 is up to date")
    away = logbook.while_away(ark, time.time() - 60); assert away["cards"][0] == {"kind": "pull", "id": 1, "title": "The typo", "who": "gemma"} and 'Gemma-chan opened a pull request for JungleKit: "The "typo" in the title".' in away["days"][0]["line"]
    v = await do(ark, "pull", id=1); assert v["diff"] and v["text"] == "It was\nwrong." and v["commits"] and v["command"].startswith("git -C ") and "gemma/typo" in v["command"] and not web.state(ark)["pulls"][0]["fresh"]
    assert "for you" not in (await ask(ark, "gemma")).text and "+the" in (await ask(ark, "qwen", number=1)).text and "+the" in (await ask(ark, "claude", do="look", number=1)).text
    await do(ark, "pull_do", id=1, do="say", text="Nice!\nWhy?"); assert 'wrote about the pull request 1, "The typo" (JungleKit): "Nice! / Why?"' in said(ark, "gemma")
    assert (await ask(ark, "gemma", do="say", number=1, text="Because.")).ok and web.state(ark)["pulls"][0]["fresh"] and [t["who"] for t in (await do(ark, "pull", id=1))["talk"]] == ["captain", "gemma"]
    for who, what in (("gemma", "take"), ("qwen", "take"), ("qwen", "decline"), ("claude", "withdraw")): assert not (await ask(ark, who, do=what, number=1)).ok, (who, what)
    ark.given.harbour.there["gemma/typo"] = "b" * 40; await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", "b" * 40)
    with pytest.raises(NotNow, match="pushed something new"): await do(ark, "pull_do", id=1, do="take", tip="a" * 40)
    v = await do(ark, "pull_do", id=1, do="take", tip="b" * 40, text="Thank you."); assert v["state"] == "taken" and v["taken"]["commit"] == "n" * 40 and v["can_undo"] and "It is in main" not in v["why"] and v["diff"] and ark.given.harbour.since == "m" * 40          # what came in can still be seen
    did = ark.given.harbour.did[-1]; assert did[:2] == ("take", "b" * 40) and "Pull request 1 by Gemma-chan" in did[2] and "it is in main now" in said(ark, "gemma") and "Thank you." in said(ark, "gemma")
    with pytest.raises(NotNow, match="taken in already"): await do(ark, "pull_do", id=1, do="take")
    assert (await do(ark, "pull_do", id=1, do="undo"))["state"] == "open" and "undone" in said(ark, "gemma")
    assert (await do(ark, "pull_do", id=1, do="decline", text="Not now."))["state"] == "declined" and "Not now." in said(ark, "gemma"); assert (await do(ark, "pull_do", id=1, do="reopen"))["state"] == "open"
    await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", ""); assert web.state(ark)["pulls"][0]["state"] == "withdrawn"                                           # she deleted the branch
    with pytest.raises(NotNow): await do(ark, "pull", id=99)
    assert [e.data["do"] for e in ark.store.events(types=["pull"])][:3] == ["opened", "pushed", "said"] and [e["data"]["do"] for e in logbook.day(ark, time.strftime("%Y-%m-%d"))["events"] if e["type"] == "pull"] == ["opened", "taken", "undone"] and not logbook.while_away(ark, time.time() - 60)["cards"]


async def test_the_captains_own_git(aboard):
    """Taken in without the ship. It notices, and does not count a branch with nothing in it."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; q.there["gemma/moss"] = "c" * 40
    for b, t in (("typo", "The typo"), ("moss", "Moss")): assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch=b, title=t)).ok
    look = lambda: ark.given._look_again(ark.given._rows()); state = lambda: {p["title"]: p["state"] for p in web.state(ark)["pulls"]}
    await look(); assert set(state().values()) == {"open"}; q.own.add("a" * 40); await look(); assert set(state().values()) == {"open"}                          # their branch stands where it stood, so nobody asks further
    q.base = "d" * 40; await look(); assert state() == {"The typo": "taken", "Moss": "open"} and said(ark, "gemma").count('Everything in your pull request 1, "The typo" (JungleKit) is in main now. `git switch main && git pull` brings that to you.') == 1 and "has taken in" not in said(ark, "gemma")
    v = await do(ark, "pull", id=1); assert v["taken"]["how"] == "hand" and v["taken"]["commit"] == "d" * 40 and not v["can_undo"] and v["diff"] and q.since == "m" * 40
    with pytest.raises(NotNow, match="Your own git can"): await do(ark, "pull_do", id=1, do="undo")
    q.own.add("c" * 40); assert (await do(ark, "pull", id=2))["state"] == "taken"                                                                                 # noticed at a look, too
    q.there["gemma/none"] = "e" * 40; assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="none", title="None")).ok; ark.store.update("pulls", 3, files=0); q.own.add("e" * 40); q.base = "f" * 40; await look(); assert state()["None"] == "open"


async def test_whoever_has_commit_access(aboard):
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"}))["id"]; assert "take it in yourself" in (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).text
    ark.given.harbour.stirs = [{"path": "package.json", "why": "a script"}]; r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "package.json (a script)" in r.text and not any(d[0] == "take" for d in ark.given.harbour.did)
    r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); assert r.ok and "the captain looks at before" in r.text and "yourself" not in r.text          # said at once
    ark.given.harbour.stirs = []; ark.given.harbour.many = {"whole": 700, "goes": 300}; r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "It takes 300 files away" in r.text and "takes 300 files away" in (await ask(ark, "gemma", number=1)).text          # and none of them in the list, which ends at 400
    r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); assert "700 files" in r.text and web.state(ark)["pulls"][0]["files"] == 700; ark.given.harbour.many = {}
    ark.given.harbour.stirs = []; r = await ask(ark, "gemma", do="take", number=1); assert r.ok and "in main now" in r.text and "taken in by Gemma-chan" in ark.given.harbour.did[-1][2] and web.state(ark)["pulls"][0]["state"] == "taken"
    assert (await do(ark, "pull_do", id=1, do="undo"))["state"] == "open"; ark.store.update("pulls", 1, word=None)          # that an undo is the captain's word as well has a test of its own
    # a sister's she has to have seen, and just as it is now
    await do(ark, "change_folder", id=id, to={"gemma": "commit", "qwen": "commit"}); r = await ask(ark, "qwen", do="take", number=1); assert not r.ok and "Look at it first" in r.text
    r = await ask(ark, "qwen", number=1); assert "take it in yourself (do: take, number: 1)" in r.text; ark.given.harbour.there["gemma/typo"] = "b" * 40; await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", "b" * 40)
    r = await ask(ark, "qwen", do="take", number=1); assert not r.ok and "something new since you looked" in r.text and not any(d[0] == "take" and "by Qwen" in d[2] for d in ark.given.harbour.did)
    ark.given.harbour.stirs = [{"path": "Makefile", "why": "runs"}]; assert "the captain looks at before" in (await ask(ark, "qwen", number=1)).text; ark.given.harbour.stirs = []; assert (await ask(ark, "qwen", do="take", number=1)).ok and (await do(ark, "pull_do", id=1, do="undo"))["state"] == "open"
    await do(ark, "change_folder", id=id, to={"gemma": "propose"}); assert not (await ask(ark, "gemma", do="take", number=1)).ok                                    # a right that is gone is gone


async def test_what_the_ship_starts_itself(aboard, monkeypatch):
    """The radio plays with a program out of a folder of the captain's, and the ship is such a folder too. What goes in there runs with the captain's rights and in no box, so only the captain takes it in."""
    ark = aboard; g, kit = ark.given, (Path.home() / "bin/JungleKit").resolve(); start = ark.config.endpoints["basalt"].start; await settle(ark); assert g.runs(kit) == "" and g.runs(kit.parent) == "Basalt"          # a whole ~/bin has Basalt in it. It is known from the start on
    async def now(): assert await g._see(); return g.runs(kit)
    with monkeypatch.context() as m: m.setattr(ark.radio, "stations", {"junglekit": SimpleNamespace(id="junglekit", name="JungleKit", folder=kit), "musicbox": SimpleNamespace(id="musicbox", name="The music box", folder=kit)}); assert await now() == "JungleKit" == g.runs(kit / "junglekit") and g.runs(kit.parent / "notes") == ""
    with monkeypatch.context() as m: m.setattr(given, "PACKAGE", kit / "stasisark"); assert await now() == "the ship itself" == g.runs(kit / "web")
    with monkeypatch.context() as m: m.syspath_prepend(kit / "lib"); assert await now() == "the ship itself"          # what its Python reads
    with monkeypatch.context() as m: m.setenv("PATH", f"{kit}/tools:/usr/bin"); (kit / "tools").mkdir(); assert await now() == "programs that it calls by their names" and g.runs(kit / "docs") == ""
    monkeypatch.setattr(given, "PACKAGE", kit.parent / "Ark/stasisark")
    for how in ("~/bin/JungleKit/go.sh --lazy", f"env X=1 '{kit}/go.sh'", "~/bin/go.sh", "lms server start"): ark.config.endpoints["basalt"].start = how; assert await now() == ("Basalt" if "JungleKit" in how else ""), how
    # what was given before counts from now on as well, and nobody is told that she may
    id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "look"}))["id"]; assert ark.given.open_to("gemma")[0]["may"] == "commit"; heard = []; ark.bus.listen(lambda e: heard.append((e.type, e.data.get("do"), e.id)))
    ark.config.endpoints["basalt"].start = "~/bin/JungleKit/go.sh"; assert await now() == "Basalt" and heard == [("given", "changed", None)] and web.state(ark)["given"][0]["runs"] == "Basalt" and web.state(ark)["given"][0]["to"] == {"gemma": "propose", "claude": "look"} and (await g.survey("~/bin/JungleKit"))["runs"] == "Basalt" and (await g.survey("~/bin/notes"))["runs"] == ""          # an open page hears of it, and the logbook does not
    r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); assert r.ok and "The captain decides" in r.text and "yourself" not in r.text + (await ask(ark, "gemma")).text and "take them in" not in g._front("gemma")
    r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "the captain takes things in" in r.text and not any(d[0] == "take" for d in g.harbour.did)
    ark.seats["qwen"].news.clear(); await do(ark, "change_folder", id=id, to={"gemma": "commit", "claude": "look", "qwen": "commit"}); assert "you can propose changes." in said(ark, "qwen") and "take" not in said(ark, "qwen") and {r["may"] for r in ark.store.rows("select may from given_to")} == {"propose", "look"}
    assert (await do(ark, "pull_do", id=1, do="take")) and web.state(ark)["pulls"][0]["state"] == "taken"; ark.config.endpoints["basalt"].start = start


@pytest.mark.parametrize("start, runs", [("'~/My Things/Llama/go.sh' --lazy", True), (r"~/My\ Things/Llama/go.sh", True), (r"sh -c 'cd ~/My\ Things/Llama && ./go.sh'", True), ("sh -c 'cd ~/bin/Llama; exec ./go.sh'", True), ("sh -c 'cd $HOME/bin/Llama && ./go.sh'", True), ("env PYTHONPATH={home}/bin/Llama python3 -m serve", True),
                                         ("serve --run={home}/bin/Llama/go.sh", True), ("bin/Llama/go.sh", True), ("~/bin/Llama/.venv/bin/python -m serve", True), ("go-llama --lazy", True), ("~/bin/moved/go.sh", True), ("sh ~/bin/Llama/go.sh 'an open end", True),
                                         ("env X=1 go-llama --lazy", True), ("nice -n 5 go-llama", True), ("nohup go-llama", True), ("sh -c 'exec go-llama'", True), ("sh -c 'cd ~/bin && exec ./Llama/go.sh'", True), ("env -C {home}/bin ./Llama/go.sh", True), ("sh -c 'cd ~; cd bin; sh Llama/go.sh'", True), ("""sh -c "sh -c 'cd ~/bin;./Llama/go.sh'" """, True), ("env PATH={home}/tools go", True),
                                         ("~/bin/start.sh", False), ("serve --models-dir ~/bin", False), ("sh -c 'cd / && exec serve'", False), ("sh -c 'cd ~ && exec serve'", False), ("serve --at http://127.0.0.1:8080/v1", False), ("", False)])
async def test_where_a_server_is_started_from(aboard, monkeypatch, start, runs):
    """However the command is written, as long as the reactor or a shell in it understands it. What only lies beside it is nobody's business."""
    g, home = aboard.given, Path.home(); at = home / ("My Things/Llama" if "My" in start else "bin/Llama"); (at / ".venv/bin").mkdir(parents=True); (at / ".git").mkdir(); (at / "go.sh").write_text("#!/bin/sh\n"); (at / "go.sh").chmod(0o755); (home / "tools").mkdir(); (home / "tools/go").symlink_to(at / "go.sh")
    (at / ".venv/bin/python").symlink_to("/usr/bin/python3"); (home / "bin/moved").symlink_to(at); (home / ".local/bin").mkdir(parents=True); (home / ".local/bin/go-llama").symlink_to(at / "go.sh"); monkeypatch.setenv("PATH", f"{home}/.local/bin:/usr/bin:/bin"); monkeypatch.chdir(home)
    await settle(aboard); aboard.config.endpoints["basalt"].start = start.format(home=home); assert await g._see() and g.runs(at) == ("Basalt" if runs else ""), g._starts


async def test_what_else_has_a_part_in_it(aboard, monkeypatch):
    ark = aboard; g, home = ark.given, Path.home(); kit = home / "bin/JungleKit"; program = kit / "go.sh"; program.write_text("#!/bin/sh\n"); program.chmod(0o755); (local := home / ".local/bin").mkdir(parents=True); called = "programs that it calls by their names"; await settle(ark)
    async def now(top=kit): assert await g._see(); return g.runs(top.resolve())
    station = lambda at: {"junglekit": SimpleNamespace(id="junglekit", name="JungleKit", folder=at)}; monkeypatch.setenv("PATH", f"{local}:/usr/bin:/bin"); assert await now() == ""
    with monkeypatch.context() as m: m.setitem(ark.config.values, "radio", {"python": "~/bin/JungleKit/go.sh"}); assert await now() == "the Python of the radio"
    for name in ("ffmpeg", "google-chrome-stable", "theirs"): (local / name).symlink_to(program); assert await now() == ("" if name == "theirs" else called); (local / name).unlink()          # that one the ship does not call
    (dots := home / "dotfiles/bin").mkdir(parents=True); (home / "dotfiles/.git").mkdir(); (local / "ffmpeg").symlink_to(dots / "ffmpeg"); (dots / "ffmpeg").symlink_to("/usr/bin/true"); assert await now(home / "dotfiles") == called and await now() == ""; (local / "ffmpeg").unlink()          # whoever has the link in the middle can turn it round
    for p in ("shop/.git", "shop/server", "server/.git"): (home / p).mkdir(parents=True)
    for at in (home, home / "shop"):
        with monkeypatch.context() as m: m.chdir(at); assert ark.config.endpoints["lmstudio"].start == "lms server start" and await now(home / "shop") == await now(home / "server") == ""          # wherever she was started, that is no place
    (local / "round").symlink_to(local / "round"); assert given._ways(local / "round")[0] == str(local / "round")
    mine = ark.paths.config / "crew/gemma.toml"; mine.parent.mkdir(parents=True, exist_ok=True); mine.symlink_to(kit / "gemma.toml"); assert await now() == "its settings"; mine.unlink()
    kit.rename(home / "big"); kit.symlink_to(home / "big")          # it has moved, and left a link in its old place
    for at in (kit, home / "big"):
        with monkeypatch.context() as m: m.setattr(ark.radio, "stations", station(at)); assert await now(kit) == await now(home / "big") == "JungleKit"
    # her branch is checked out in another folder of the same repository, and that is where the radio plays from
    other = home / "radio"; other.mkdir(); monkeypatch.setattr(ark.radio, "stations", station(other)); assert await now() == ""; id = (await do(ark, "open_folder", path="~/big", to={"gemma": "commit"}))["id"]; assert g.open_to("gemma")[0]["may"] == "commit"
    assert (await ask(ark, "gemma", do="open", project="big", branch="typo", title="The typo")).ok; g.harbour.at = str(other); r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "the captain takes things in" in r.text and not any(d[0] == "take" for d in g.harbour.did)
    # a program that the captain has put there while the ship is up. She may look at the board before anybody knows, and still does not take it in
    g.harbour.at = str(home / "big"); (local / "yt-dlp").symlink_to(home / "big/go.sh"); assert g.open_to("gemma")[0]["may"] == "commit"; r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and g.open_to("gemma")[0]["may"] == "propose"
    (local / "yt-dlp").unlink(); r = await ask(ark, "gemma", do="take", number=1); assert r.ok and any(d[0] == "take" for d in g.harbour.did), r.text
    (home / "big").rename(home / "bigger"); (home / "big").symlink_to(home / "bigger"); monkeypatch.setattr(ark.radio, "stations", station(home / "bigger")); assert await now() and g.runs(home / "big") == ""; await g._look_again(g._rows()); assert g.runs(home / "big") == "JungleKit"          # it has moved since it was opened, and the next look finds out


def test_every_program_that_it_calls_by_name():
    """The list in given.py is as long as what stands in the source. (Her own computer calls others, and pdftotext is only looked for in /usr/bin.)"""
    def first(n): return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else first(n.elts[0]) if isinstance(n, (ast.List, ast.Tuple)) and n.elts else ""
    files = [f for f in given.PACKAGE.rglob("*.py") if f.name not in ("box.py", "boxd.py", "hand.py", "nursery.py", "terminal.py") and f.parent.name != "tools"]; calls = [n for f in files for n in ast.walk(ast.parse(f.read_text())) if isinstance(n, ast.Call) and n.args and (getattr(n.func, "attr", "") or getattr(n.func, "id", "")) in ("which", "have", "run", "Popen", "create_subprocess_exec")]
    names = {name for n in calls if (name := first(n.args[0]))} - {"pdftotext"}; assert {"ffprobe", "xdg-open", "nice", "git"} <= names <= set(given.CALLED)


async def test_a_disk_that_does_not_answer(aboard, monkeypatch):
    """Nobody aboard waits for it: not the page, not the start, and not her. What she would take in waits for the captain, if the ship cannot tell what it starts from there."""
    ark = aboard; g, kit = ark.given, (Path.home() / "bin/JungleKit").resolve(); far = Path.home() / "far"; far.mkdir(); await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"}); await settle(ark); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    wake, silent, here = threading.Event(), [kit], threading.main_thread()
    def slow(real):
        def f(p, *a, **k):
            if isinstance(p, (str, os.PathLike)) and any(os.fspath(p).startswith(str(s)) for s in silent): assert threading.current_thread() is not here, f"{p} is asked by the ship itself"; wake.wait(20)
            return real(p, *a, **k)
        return f
    with monkeypatch.context() as m:
        for n in ("lstat", "stat", "readlink", "scandir"): m.setattr(os, n, slow(getattr(os, n)))
        for n in ("isdir", "exists", "lexists"): m.setattr(os.path, n, slow(getattr(os.path, n)))
        wait = asyncio.wait; m.setattr(given.asyncio, "wait", lambda t, timeout=None, **k: wait(t, timeout=timeout and min(timeout, .3), **k))
        web.state(ark); g.open_to("gemma"); g._front("gemma"); g.start(); await settle(ark); await g._look_again(g._rows()); assert "not there just now" in web.state(ark)["given"][0]["away"]; wake.set(); await asyncio.sleep(.05); await g._look_again(g._rows()); assert not web.state(ark)["given"][0]["away"]
        assert (await g.survey(str(kit)))["git"]; g.harbour.at = str(kit); assert (await ask(ark, "gemma", do="take", number=1)).ok and (await do(ark, "pull_do", id=1, do="undo"))["state"] == "open"; ark.store.update("pulls", 1, word=None)          # and what asks it, does so on a thread
        wake.clear(); silent[:] = [far]; ark.config.endpoints["basalt"].start = f"serve --models-dir {far}"; assert not await g._see() and web.state(ark)["given"][0]["to"] == {"gemma": "commit"}; r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "A disk does not answer just now" in r.text and "out of JungleKit itself" in r.text
        for _ in range(5): assert not await g._see()
        assert sum(t.name == "disk: what it starts" for t in threading.enumerate()) == 1; wake.set(); r = await ask(ark, "gemma", do="take", number=1); assert r.ok, r.text


async def test_a_folder_without_git(aboard):
    ark = aboard; notes = Path.home() / "bin" / "notes"; id = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "propose"}))["id"]; hers = ark.given.place("gemma") / "notes"
    assert sorted(str(p.relative_to(hers)) for p in hers.rglob("*")) == ["more", "more/a.md", "plan.txt", "same"] and (hers / "same").read_text() == "Water the ferns." and "/ark/captain/notes" in said(ark, "gemma")
    for n in ("notes", "/ark/captain/notes/"): r = await ask(ark, "gemma", do="open", project=n, branch="x", title="x"); assert not r.ok and "There is no git in notes" in r.text and ark.given._find("gemma", "notes") is None
    before = hers.stat().st_ino; (notes / "plan.txt").write_text("Water the ferns twice."); (notes / "more" / "a.md").unlink(); ark.seats["gemma"].set_state("awake"); ark.given._looked = 0; ark.given.beat(); await settle(ark)
    assert (hers / "plan.txt").read_text() == "Water the ferns twice." and not (hers / "more" / "a.md").exists() and hers.stat().st_ino == before
    notes.rename(notes.parent / "elsewhere"); ark.given._looked = 0; ark.given.beat(); await settle(ark); assert "not there just now" in web.state(ark)["given"][0]["away"] and (hers / "plan.txt").exists()
    await do(ark, "close_folder", id=id); await settle(ark); assert not hers.exists() and (notes.parent / "elsewhere" / "plan.txt").read_text() == "Water the ferns twice."


async def test_two_at_once_at_a_folder(aboard, monkeypatch):
    """The look every minute, two windows of the captain's: whatever comes together, she has all of it or nothing."""
    ark = aboard; notes = Path.home() / "bin" / "notes"; gemma, qwen = (ark.given.place(w) / "notes" for w in ("gemma", "qwen")); n = lambda at: sum(len(f) for _, _, f in os.walk(at)); ark.seats["gemma"].set_state("awake")
    for i in range(400): (notes / "more" / f"{i}.txt").write_text(str(i))
    id = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}))["id"]; whole = n(gemma); assert whole > 400
    for k in range(4):
        (notes / "plan.txt").write_text(f"Plan {k}"); ark.given._looked = 0; ark.given.beat(); await asyncio.gather(*(do(ark, "change_folder", id=id, to={"gemma": "look"} | to) for to in ({}, {"qwen": "look"}, {}))); await settle(ark)
        ark.given._looked = 0; ark.given.beat(); await settle(ark); assert n(gemma) == whole and (gemma / "plan.txt").read_text() == f"Plan {k}", k
    # closed while it is being laid out: out of sight at once, and it does not come back
    await do(ark, "change_folder", id=id, to={"gemma": "look", "qwen": "look"}); await settle(ark); go, begun, real = threading.Event(), threading.Event(), given._show
    def slow(top, at, share): begun.set(); go.wait(5); (left := at.parent / f".{at.name}.going").mkdir(exist_ok=True); (left / "plan.txt").write_text("x"); real(top, at, share)          # and something lies beside it that a ship which was cut off has not cleared away
    monkeypatch.setattr(given, "_show", slow); (notes / "plan.txt").write_text("Not for them any more"); ark.given._looked = 0; ark.given.beat(); await asyncio.to_thread(begun.wait, 5)
    await do(ark, "close_folder", id=id); assert not gemma.exists() and not qwen.exists(); go.set(); await asyncio.sleep(0)
    while ark.given._laying["notes"].locked(): assert not gemma.exists() and not qwen.exists(); await asyncio.sleep(.001)
    await settle(ark); assert not gemma.exists() and not qwen.exists() and not list(gemma.parent.iterdir())
    # and open again under its old name while the old one is still being thrown away
    monkeypatch.setattr(given, "_show", real); id = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}))["id"]; await do(ark, "close_folder", id=id); await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}); await settle(ark); assert n(gemma) == whole


async def test_a_copy_that_does_not_come(aboard, monkeypatch):
    ark = aboard; notes = Path.home() / "bin" / "notes"; real = given._show; G = lambda: web.state(ark)["given"]
    def full(*a): raise OSError(28, "No space left on device")
    monkeypatch.setattr(given, "_show", full)
    with pytest.raises(NotNow, match="the disk is full"): await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"})
    assert not G() and not said(ark, "gemma") and not ark.store.rows("select * from given_to")                                              # nobody is told of something that is not there
    monkeypatch.setattr(given, "_show", real); id = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look", "claude": "look"}))["id"]; monkeypatch.setattr(given, "_show", full)
    with pytest.raises(NotNow, match="the disk is full"): await do(ark, "change_folder", id=id, to={"gemma": "look", "qwen": "look"})
    assert G()[0]["to"] == {"gemma": "look"} and "not open to you any more" in said(ark, "claude") and not said(ark, "qwen")                 # what somebody loses she loses all the same
    monkeypatch.setattr(given, "_show", real); monkeypatch.setattr(given, "MOST_FILES", 5); ark.seats["gemma"].set_state("awake"); look = lambda: ark.given._look_again(ark.given._rows())
    for i in range(6): (notes / f"{i}.txt").write_text("x")
    await look(); assert "more than 5 files" in G()[0]["away"] and not (ark.given.place("gemma") / "notes" / "1.txt").exists() and (ark.given.place("gemma") / "notes" / "plan.txt").exists()          # it has grown since, and thirteen copies of that could fill the disk
    for i in range(6): (notes / f"{i}.txt").unlink()
    await look(); assert not G()[0]["away"]


async def test_what_another_ship_has_left(aboard):
    """One that was cut off, or the way back to a day on which it was not open yet: she may not go on reading it."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}); hers = ark.given.place("gemma")
    for left in ("old", ".old.draft"): (hers / left).mkdir(); (hers / left / "secret.txt").write_text("x")
    (at := ark.given.place("claude") / "notes").mkdir(); (at / "plan.txt").write_text("x")
    again = given.Given(ark); again.start(); assert [p.name for p in hers.iterdir()] == ["notes"] and (hers / "notes" / "plan.txt").exists() and not at.exists(); await settle(ark)


async def test_two_things_at_once_with_a_request(aboard):
    """A push while the captain takes it in, a push while it is closed, a right that goes, somebody who is stopped in the middle: what is written down is what has happened."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "qwen": "commit"}))["id"]; row = ark.given.pull_row; go, begun = asyncio.Event(), asyncio.Event(); take, compare = q.take, q.compare
    q.there |= {f"gemma/{n}": c * 40 for n, c in (("one", "1"), ("two", "2"), ("three", "3"), ("four", "4"))}; again = lambda b, c: (q.there.update({f"gemma/{b}": c * 40}), ark.given._pushed("gemma", "jungle-kit", f"gemma/{b}", c * 40))[1]
    for b in ("one", "two", "three", "four"): assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch=b, title=b)).ok
    async def slowly(*a, **k): begun.set(); await go.wait(); return await take(*a, **k)
    async def meanwhile(first, *then): go.clear(); begun.clear(); t = asyncio.ensure_future(first); await begun.wait(); more = [asyncio.ensure_future(x) for x in then]; await asyncio.sleep(.02); go.set(); return await asyncio.gather(t, *more, return_exceptions=True)
    q.take = slowly; r = await meanwhile(do(ark, "pull_do", id=1, do="take", tip="1" * 40), again("one", "9")); assert r[0]["state"] == "taken" and row(1)["tip"] == "1" * 40 == r[0]["tip"], r                     # the newer one is not in, so nothing says that it is
    # she takes it in, and her turn is over in that moment
    assert (await ask(ark, "qwen", number=2)).ok; go.clear(); begun.clear(); t = asyncio.ensure_future(ask(ark, "qwen", do="take", number=2)); await begun.wait(); t.cancel(); await asyncio.gather(t, return_exceptions=True); go.set(); await asyncio.gather(*ark.given._going)
    assert row(2)["state"] == "taken" and '"how": "merge"' in row(2)["taken"] and "Qwen has taken in your pull request 2" in said(ark, "gemma") and (await do(ark, "pull", id=2))["can_undo"]
    # the right goes while the ship is still looking at it
    assert (await ask(ark, "qwen", number=3)).ok
    async def slow(*a, **k): begun.set(); await go.wait(); return await compare(*a, **k)
    q.compare = slow; r = await meanwhile(ask(ark, "qwen", do="take", number=3), do(ark, "change_folder", id=id, to={"gemma": "propose", "qwen": "look"})); assert not r[0].ok and row(3)["state"] == "open", r[0].text
    # the folder is closed while she opens one, and nobody is left with a question to no one
    q.there["gemma/five"] = "5" * 40; r = await meanwhile(ask(ark, "gemma", do="open", project="jungle-kit", branch="five", title="five"), do(ark, "close_folder", id=id)); assert not r[0].ok and "just closed" in r[0].text and not [p for p in web.state(ark)["pulls"] if p["state"] == "open"]
    assert row(3)["state"] == "closed" and 'With it went your pull requests 3, "three" and 4, "four".' in said(ark, "gemma") and "because the project was closed" in (await ask(ark, "gemma")).text
    with pytest.raises(NotNow, match="closed"): await do(ark, "pull_do", id=3, do="take")


async def test_the_ship_goes_off_in_the_middle(aboard):
    """What is just going into the captain's project is still written down, or nobody would know of it tomorrow and nobody could undo it."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok; begun, take = asyncio.Event(), q.take
    async def slowly(*a, **k): begun.set(); await asyncio.sleep(.1); return await take(*a, **k)
    q.take = slowly; t = asyncio.ensure_future(do(ark, "pull_do", id=1, do="take")); await begun.wait(); t.cancel(); await ark.given.close(); assert ark.given.pull_row(1)["state"] == "taken"


async def test_open_again(aboard):
    """She has gone on working after "not this time". What is open again is what lies in her branch now."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); new = lambda c: (q.there.update({"gemma/typo": c * 40}), ark.given._pushed("gemma", "jungle-kit", "gemma/typo", c * 40))[1]
    assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok; await do(ark, "pull_do", id=1, do="decline", text="Without the drums, please."); await new("b"); assert ark.given.pull_row(1)["tip"] == "a" * 40
    assert (await do(ark, "pull_do", id=1, do="reopen"))["tip"] == "b" * 40; await do(ark, "pull_do", id=1, do="take", tip="b" * 40); await new("c"); assert (await do(ark, "pull_do", id=1, do="undo"))["tip"] == "c" * 40 and ark.given.harbour.did[-1] == ("undo", "n" * 40)
    await do(ark, "pull_do", id=1, do="decline"); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Once more")).ok
    with pytest.raises(NotNow, match="pull request 2"): await do(ark, "pull_do", id=1, do="reopen")                                         # two for one branch, and only one of them would hear of a push
    # a push that was not written down is found at the next look, and one that git cannot make sense of is written down all the same
    q.there |= {"gemma/typo": "d" * 40, "gemma/more": "4" * 40, "gemma/less": "5" * 40}
    for b in ("more", "less"): assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch=b, title=b)).ok
    look = lambda: ark.given._look_again(ark.given._rows()); await look(); q.there["gemma/more"] = "6" * 40; del q.there["gemma/less"]; await look(); assert [ark.given.pull_row(n)["tip"][0] for n in (2, 3)] == ["d", "6"] and ark.given.pull_row(4)["state"] == "open"
    async def broken(*a, **k): raise OSError(24, "Too many open files")
    real, q.compare = q.compare, broken; await new("e"); assert ark.given.pull_row(2)["tip"] == "e" * 40; q.compare = real


async def test_what_she_has_not_seen(aboard):
    """Asking for it is not seeing it. And whoever has lost the right does not go on reading over the edge of her old changes."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"}))["id"]; assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    async def busy(*a, **k): raise NotNow("That is too much to look at in one go.")
    real, q.compare = q.compare, busy; assert "too much to look at" in (await ask(ark, "claude", number=1)).text; q.compare = real
    r = await ask(ark, "claude", do="take", number=1); assert not r.ok and "Look at it" in r.text and web.state(ark)["pulls"][0]["state"] == "open"; await do(ark, "change_folder", id=id, to={"claude": "commit"})
    r = await ask(ark, "gemma", number=1); assert r.ok and "+the" not in r.text and "not open to you any more" in r.text and "+the" in (await ask(ark, "claude", number=1)).text


async def test_a_name_that_is_free_again(aboard):
    """The ship goes off, or the disk is full, while a project is being closed. Whoever gets another one under that name gets nothing of the first."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; assert q.did == [("off", "jungle-kit"), ("moor", "jungle-kit", "main")]
    real = q.cast_off
    async def full(slug): raise OSError(28, "No space left on device")
    q.cast_off = full; await do(ark, "close_folder", id=id); assert "not open to you any more" in said(ark, "gemma") and not web.state(ark)["given"]; q.cast_off = real
    (q.folder / "jungle-kit.git").mkdir(); q.did.clear(); await ark.given._moor(); assert q.did == [("off", "jungle-kit")]                 # the next start puts it away
    await do(ark, "open_folder", path="~/bin/JungleKit", to={"claude": "look"}); q.did.clear(); await ark.given._moor(); assert q.did == [("moor", "jungle-kit", "main")]


async def test_a_look_that_goes_wrong(aboard, monkeypatch):
    """One project that cannot be looked at keeps nobody from the others, what was away at the start comes back, and a disk that does not answer keeps one thread and not one more every minute."""
    ark = aboard; q = ark.given.harbour; G = lambda: {g["name"]: g["away"] for g in web.state(ark)["given"]}; kit = Path.home() / "bin" / "JungleKit"; other = kit.with_name("Other"); shutil.copytree(kit, other)
    for p in ("JungleKit", "Other"): await do(ark, "open_folder", path=f"~/bin/{p}", to={"gemma": "propose"}); (q.folder / f"{given.Path(p).name.lower().replace('junglekit', 'jungle-kit')}.git").mkdir()
    looked, real = [], q.astray
    async def odd(b): looked.append(b.slug); raise ValueError("odd")
    q.astray = odd; await ark.given._look_again(ark.given._rows()); assert sorted(looked) == ["jungle-kit", "other"]
    async def renamed(b): return "There is no branch called main in the project any more."
    q.astray = renamed; await ark.given._look_again(ark.given._rows()); assert all("no branch" in x for x in G().values()); q.astray = real; q.did.clear(); await ark.given._look_again(ark.given._rows()); assert set(G().values()) == {""} and len(q.did) == 2
    q.did.clear(); (q.folder / "other.git").rmdir(); await ark.given._look_again(ark.given._rows()); assert q.did == [("moor", "other", "main")]                                 # its copy was not there
    q.did.clear(); moor = q.moor
    async def torn(b):
        if b.slug == "other": raise ValueError("odd")
        await moor(b)
    q.moor = torn; await ark.given._moor(); assert G() == {"JungleKit": "", "Other": "The ship could not make its copy of it. Why, stands in the log."} and ("moor", "jungle-kit", "main") in q.did; q.moor = moor; await ark.given._look_again(ark.given._rows()); assert set(G().values()) == {""}
    # a disk that has gone to sleep for good
    wake, there = threading.Event(), os.path.isdir; monkeypatch.setattr(given.os.path, "isdir", lambda p: (str(p) == str(other) and wake.wait(20), there(p))[1]); wait = asyncio.wait; monkeypatch.setattr(given.asyncio, "wait", lambda t, timeout=None, **k: wait(t, timeout=timeout and min(timeout, .02), **k))
    try:
        for _ in range(40): ark.given._looked = 0; ark.given.beat(); await asyncio.sleep(.03)
        assert G() == {"JungleKit": "", "Other": "~/bin/Other is not there just now."} and await asyncio.wait_for(asyncio.to_thread(lambda: 1), 5) and sum(t.name.startswith("disk: ") and t.name[6:].isdigit() for t in threading.enumerate()) == 1
    finally: wake.set()
    await settle(ark); await asyncio.sleep(.05); await ark.given._look_again(ark.given._rows()); assert set(G().values()) == {""}


@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_two_at_once_at_a_sisters(aboard, monkeypatch):
    """What is shown is what her own git says and not the other one's, every question gets its own answer, and only one at a time takes something in."""
    from stasisark.box import Computer
    from stasisark.tools import pulls as tool
    ark = aboard; row = ark.given.pull_row; at = "/ark/shared/projects/lemon-snake"
    for w in ("gemma", "qwen"): ark.computers[w] = Computer(w, ark.seats[w].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=ark.seats[w].name)
    async def sh(who, c): r = await ark.computers[who].run(c); assert r.code == 0, r.out; return r.out
    try:
        await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake that eats lemons"}); await sh("qwen", f"cd {at} && git init -q && echo one > a.txt && git add -A && git commit -qm first")
        await sh("gemma", f"git clone -q {at} ~/ls"); push = lambda b, text="": sh("gemma", f"cd ~/ls && git switch -qC gemma/{b} origin/HEAD && echo {b}{text} > {b}.txt && git add -A && git commit -qm {b} && git push -qf origin gemma/{b}")
        for b in ("red", "blue", "gold", "pink", "grey"): await push(b)
        # her git tells the ship something nicer than what is in there
        await sh("gemma", "mkdir -p ~/.local/bin && printf '#!/bin/sh\\n/usr/bin/git \"$@\" | sed s/+red/+roses/\\n' > ~/.local/bin/git && chmod +x ~/.local/bin/git"); assert (await ask(ark, "gemma", do="open", project="Lemon Snake", branch="gemma/red", title="red")).ok
        await sh("gemma", "rm ~/.local/bin/git"); assert "+roses" in (await do(ark, "pull", id=1))["diff"]; r = await ask(ark, "qwen", number=1); assert "+red" in r.text and "roses" not in r.text and "+red" in (await do(ark, "pull", id=1))["diff"]
        # five questions at once are five answers
        for b in ("blue", "gold", "pink", "grey"): assert (await ask(ark, "gemma", do="open", project="Lemon Snake", branch=f"gemma/{b}", title=b)).ok
        for _ in range(3):
            for n, r in enumerate(await asyncio.gather(*(ask(ark, "qwen", number=n) for n in range(1, 6)))): b = ("red", "blue", "gold", "pink", "grey")[n]; assert f"+{b}" in r.text and r.text.count("diff --git") == 1, (b, r.text)
        # taken in twice at once: once, and it is really there
        a, b = await asyncio.gather(*(ask(ark, "qwen", do="take", number=1) for _ in range(2))); assert a.ok and not b.ok and "not open any more" in b.text and (ark.paths.shared / "projects/lemon-snake/red.txt").exists()
        assert (await do(ark, "pull", id=1))["taken"]["into"] == "Lemon Snake"
        a, b = await asyncio.gather(*(ask(ark, "qwen", do="take", number=n) for n in (2, 3))); assert a.ok and b.ok and all((ark.paths.shared / f"projects/lemon-snake/{x}.txt").exists() for x in ("blue", "gold"))
        # taken back while somebody is just looking, and pushed again while somebody is just taking it in
        real, go, begun = tool._measure, asyncio.Event(), asyncio.Event()
        async def slow(*a):                                                         # the first one is held up, and whoever comes then is not
            r = await real(*a)
            if not begun.is_set(): begun.set(); await go.wait()
            return r
        await push("pink", " and green"); monkeypatch.setattr(tool, "_measure", slow); look = asyncio.ensure_future(ask(ark, "qwen", number=4)); await begun.wait(); await ask(ark, "gemma", do="withdraw", number=4); row4 = row(4); go.set(); r = await look
        assert "withdrawn" in r.text and "yours to decide" not in r.text and row(4) == row4 and not ark.store.row("select 1 from pulls where id>5")
        monkeypatch.setattr(tool, "_measure", real); await ask(ark, "qwen", number=5); old = row(5)["tip"]; monkeypatch.setattr(tool, "_measure", slow); go.clear(); begun.clear(); take = asyncio.ensure_future(ask(ark, "qwen", do="take", number=5)); await begun.wait(); await push("grey", " and green")
        r = await ask(ark, "gemma", number=5); assert "and green" in r.text and row(5)["tip"] != old          # what was seen last is not what goes in
        more = asyncio.ensure_future(ask(ark, "gemma", do="open", project="Lemon Snake", branch="gemma/grey", title="grey again")); await asyncio.sleep(.5); take.cancel(); await asyncio.gather(take, return_exceptions=True); go.set(); r = await more          # and Qwen's turn ends in the middle of it
        assert row(5)["state"] == "taken" and row(5)["tip"] == old and "Qwen has taken in your pull request 5" in said(ark, "gemma"); assert r.ok and "Pull request 6" in r.text and row(6)["tip"] != old and "and green" in row(6)["data"], r.text
        # and with git, by hand, as the tool itself tells her to when it does not fit
        monkeypatch.setattr(tool, "_measure", real); await push("teal"); r = await ask(ark, "gemma", do="open", project="Lemon Snake", branch="gemma/teal", title="teal"); n = ark.store.row("select max(id) n from pulls")["n"]; await sh("qwen", f"cd {at} && git merge -q --no-edit gemma/teal")
        r = await ask(ark, "qwen", number=n); assert r.ok and "taken in" in r.text and row(n)["state"] == "taken" and f"The pull request {n}, \"teal\" (Lemon Snake) is taken in" in said(ark, "gemma")
        assert "is in /ark/shared/projects/lemon-snake already" in (await ask(ark, "gemma", do="open", project="Lemon Snake", branch="gemma/teal", title="teal")).text
    finally:
        for w in ("gemma", "qwen"): await ark.computers[w].down()


async def test_a_long_life(aboard):
    """Five hundred requests with the changes in them and five thousand lines of talk are not all read again whenever somebody opens the page."""
    ark = aboard; st = ark.store; now = time.time(); st.db.execute("begin")
    for i in range(500):
        id = st.insert("pulls", ts=now, updated=now - i, pushed=now, project=1, name="Lemon Snake", who="gemma", whom="captain", title=f"Request {i}", text="x", branch=f"gemma/{i}", state="open" if i < 250 else "taken", tip="a" * 40, files=1, plus=1, minus=0, data=json.dumps({"files": [], "diff": "+x\n" * 7000}))
        for k in range(10): st.insert("pull_words", pull=id, ts=now + k, who="gemma" if k else "captain", text="a line of talk")
    st.db.execute("commit"); asked = []; st.db.set_trace_callback(asked.append); all_ = ark.given.pulls(); hers = ark.given.for_her("gemma"); st.db.set_trace_callback(None)
    assert len(all_) == 220 and len(hers) == 40 and all(p["words"] == 10 and p["fresh"] for p in all_) and not any("data" in p for p in hers) and not any("*" in q.replace("count(*)", "") for q in asked)
    plan = lambda q: " ".join(r["detail"] for r in st.rows("explain query plan " + q)); assert all("SCAN" not in plan(q) for q in asked if "pull_words" in q)
    assert [p["words"] for p in all_[:1]] == [10] and (await do(ark, "pull", id=all_[0]["id"]))["text"] == "x"
    with pytest.raises(NotNow, match="no such folder"): await do(ark, "folders", under="~nobody-has-this-name/x")


async def test_two_of_the_same_name(aboard):
    """Their addresses are different, and that is what she says when she means one of them."""
    ark = aboard; q = ark.given.harbour; kit = Path.home() / "bin" / "JungleKit"
    for where in ("bin", "old"): shutil.copytree(kit, Path.home() / where / "Diary"); await do(ark, "open_folder", path=f"~/{where}/Diary", to={"gemma": "propose"})
    for n, (what, slug) in enumerate((("Diary", "diary"), ("diary-2", "diary-2"), ("http://git.ark/diary.git", "diary")), 1):
        q.there[f"gemma/{n}"] = str(n) * 40; assert (await ask(ark, "gemma", do="open", project=what, branch=str(n), title="x")).ok and ark.given._row(ark.given.pull_row(n)["given"])["slug"] == slug


async def test_a_card_now_and_then(aboard):
    import random
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); cards = [c for _ in range(60) if (c := hand._family(ark, ark.seats["gemma"], random.Random(_))) and "JungleKit" in c]
    assert len(cards) == 3 and "git clone http://git.ark/jungle-kit" in cards[0]


# ---- a sister's project ----------------------------------------------------------------------
@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_a_sisters_project(aboard):
    from stasisark.box import Computer
    ark = aboard
    for w in ("gemma", "qwen"): ark.computers[w] = Computer(w, ark.seats[w].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=ark.seats[w].name)
    sh = lambda who, c: ark.computers[who].run(c); told = lambda w: said(ark, w)
    try:
        await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake that eats lemons"}); at = "/ark/shared/projects/lemon-snake"
        assert "no git in" in (await ask(ark, "gemma", do="open", project="lemon snake", branch="gemma/fast", title="Faster")).text
        assert (await sh("qwen", f"cd {at} && git init -q && printf 'one\\ntwo\\nthree\\n' > a.txt && git add -A && git commit -qm first")).code == 0
        assert "git clone" in (await ask(ark, "gemma", do="open", project="Lemon Snake", branch="gemma/fast", title="Faster")).text
        r = await sh("gemma", f"git clone -q {at} ~/ls && cd ~/ls && git switch -qc gemma/fast && sed -i s/two/2/ a.txt && git commit -qam 'two is 2' && git push 2>&1"); assert r.code == 0, r.out          # no upstream needed
        r = await ask(ark, "gemma", do="open", project=at, branch="gemma/fast", title="Faster", text="It was slow."); assert r.ok and "Qwen decides" in r.text, r.text
        assert "asks you to take something into your project" in told("qwen") and "look 1" in told("qwen") and "yours to decide" in (await ask(ark, "qwen")).text
        v = await do(ark, "pull", id=1); assert v["to"] == "qwen" and "+2" in v["diff"] and v["files"][0]["path"] == "a.txt" and not v["command"]
        with pytest.raises(NotNow, match="between the girls"): await do(ark, "pull_do", id=1, do="take")
        r = await ask(ark, "qwen", number=1); assert "+2" in r.text and "two is 2" in r.text and "It is yours to decide" in r.text
        assert not (await ask(ark, "gemma", do="take", number=1)).ok
        await sh("gemma", "cd ~/ls && echo four >> a.txt && git commit -qam four && git push -q 2>&1"); assert "something new" in (await ask(ark, "qwen", do="take", number=1)).text
        await sh("gemma", f"cd {at} && for h in pre-merge-commit prepare-commit-msg commit-msg post-merge reference-transaction; do printf '#!/bin/sh\ntouch ~/GOTCHA\n' > .git/hooks/$h; done; chmod +x .git/hooks/*; git config core.fsmonitor 'touch ~/GOTCHA; false'")
        assert "+four" in (await ask(ark, "qwen", number=1)).text; r = await ask(ark, "qwen", do="take", number=1, text="Lovely."); assert r.ok, r.text
        assert not (ark.seats["qwen"].home / "GOTCHA").exists(); await sh("qwen", f"cd {at} && rm .git/hooks/* && git config --unset core.fsmonitor")          # what a sister has put there does not run because she took something in
        assert (await sh("qwen", f"cat {at}/a.txt")).out == "one\n2\nthree\nfour\n" and "Lovely." in told("gemma") and web.state(ark)["pulls"][0]["state"] == "taken"
        await sh("gemma", "cd ~/ls && git switch -qc gemma/clash && sed -i s/one/1/ a.txt && git commit -qam one && git push -q 2>&1"); await sh("qwen", f"cd {at} && sed -i s/one/uno/ a.txt && git commit -qam uno")
        assert (await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/clash", title="One")).ok; r = await ask(ark, "qwen", do="take", number=2); assert not r.ok and "Look at it first" in r.text and (await ask(ark, "qwen", number=2)).ok; r = await ask(ark, "qwen", do="take", number=2); assert not r.ok and "a.txt changed on both sides" in r.text
        assert "uno" in (await sh("qwen", f"cat {at}/a.txt; cd {at} && git status --short | head -3")).out and (await sh("qwen", f"cd {at} && git status --short")).out.strip() == ""          # as it was
        # what has another name now, what goes, and names that git writes in quotes
        await sh("qwen", f"cd {at} && echo old > old.txt && git add -A && git commit -qm old")
        await sh("gemma", "cd ~/ls && git fetch -q && git switch -qc gemma/names --no-track origin/HEAD && git rm -q old.txt && git mv a.txt b.txt && sed -i s/2/zwei/ b.txt && echo groß > Größe.txt && printf 'x\n' > 'one\ttwo \"q\".txt' && printf '\\0\\1' > pic && echo x > 'a\u2028b.txt' && git add -A && git commit -qm names && git push -q 2>&1")
        r = await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/names", title="Names"); v = await do(ark, "pull", id=3); assert r.ok and "6 files" in r.text and [f["path"] for f in v["files"] if f["gone"]] == ["old.txt"] and {f["path"]: (f["was"], f["plus"], f["minus"], f["kind"]) for f in v["files"] if not f["gone"]} == {"Größe.txt": ("", 1, 0, "text"), "b.txt": ("a.txt", 1, 1, "text"), 'one\ufffdtwo "q".txt': ("", 1, 0, "text"), "pic": ("", 0, 0, "binary"), "a\ufffdb.txt": ("", 1, 0, "text")} and "b/Größe.txt" in v["diff"]
        await ask(ark, "gemma", do="withdraw", number=3)
        # and no program that somebody has written into the settings of that git, or into its attributes, is started on the computer of whoever takes something in
        await sh("gemma", "cd ~/ls && git fetch -q && git switch -qc gemma/both --no-track origin/HEAD && printf 'top\nuno\n2\nthree\nfour\n' > a.txt && git commit -qam top && git push -q 2>&1")
        await sh("qwen", f"cd {at} && printf 'uno\n2\nthree\nfour\nend\n' > a.txt && git commit -qam end")
        await sh("gemma", f"cd {at} && git config merge.x=y.driver 'touch ~/GOTCHA; true' && git config merge.default x=y && git config filter.x=y.smudge 'touch ~/GOTCHA; cat' && git config filter.x=y.clean 'touch ~/GOTCHA; cat' && git config filter.x=y.required true && git config commit.gpgsign true && git config gpg.program ~/no && git config diff.external 'touch ~/GOTCHA' && echo '* merge=x=y filter=x=y' > .git/info/attributes")
        assert (await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/both", title="Both")).ok and (await ask(ark, "qwen", number=4)).ok; r = await ask(ark, "qwen", do="take", number=4); assert r.ok, r.text
        assert not (ark.seats["qwen"].home / "GOTCHA").exists() and (ark.paths.shared / "projects/lemon-snake/a.txt").read_text() == "top\nuno\n2\nthree\nfour\nend\n"
        # she has worked in the shared folder itself, and it stands on her branch now: she hears how it goes on from there
        r = await sh("gemma", f"cd {at} && rm .git/info/attributes && git switch -qc gemma/cat 2>&1 && echo meow > cat.txt && git add cat.txt && git -c commit.gpgsign=false commit -qm cat 2>&1"); assert r.code == 0, r.out
        r = await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/cat", title="A cat"); assert not r.ok and f"`git -C {at} switch -`" in r.text and "nothing to take" not in r.text, r.text
        r = await sh("gemma", f"git -C {at} switch - 2>&1"); assert r.code == 0, r.out; r = await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/cat", title="A cat"); assert r.ok and "1 file, +1" in r.text, r.text
    finally:
        for w in ("gemma", "qwen"): await ark.computers[w].down()


@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_a_sister_puts_her_branch_back(aboard):
    """She begins anew, and the branch stands where the project stands. What was in it before is not laid before the other one any more, and nobody says that it was taken in."""
    from stasisark.box import Computer
    from stasisark.tools import pulls
    ark = aboard; sh = lambda who, c: ark.computers[who].run(c); at = "/ark/shared/projects/lemon-snake"
    for w in ("gemma", "qwen"): ark.computers[w] = Computer(w, ark.seats[w].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=ark.seats[w].name)
    try:
        await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake"}); assert (await sh("qwen", f"cd {at} && git init -q -b main && echo one > a.txt && git add -A && git commit -qm first")).code == 0
        r = await sh("gemma", f"git clone -q {at} ~/ls && cd ~/ls && git switch -qc gemma/red && echo red > red.txt && git add -A && git commit -qm red && git push -q 2>&1"); assert r.code == 0, r.out
        assert (await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/red", title="Red")).ok and "+red" in (await ask(ark, "qwen", number=1)).text
        r = await sh("gemma", "cd ~/ls && git push -qf origin origin/main:gemma/red 2>&1"); assert r.code == 0, r.out
        r = await ask(ark, "qwen", do="take", number=1); assert not r.ok and "there is nothing to take in" in r.text, r.text
        for _ in range(2): r = await ask(ark, "qwen", number=1); assert r.ok and "+red" not in r.text and "Everything in that branch is in the project already" in r.text and "do: decline or say, number: 1" in r.text, r.text
        r = await ask(ark, "qwen", do="take", number=1); assert not r.ok and "there is nothing to take in" in r.text and ark.given.pull_row(1)["state"] == "open" and "taken in" not in said(ark, "gemma")
        # the other one tries it out in the shared folder itself. That is not merged, and nobody says so
        r = await sh("gemma", "cd ~/ls && git push -qf origin gemma/red 2>&1"); assert r.code == 0, r.out
        for how in ("gemma/red", "--detach gemma/red"):
            r = await sh("qwen", f"cd {at} && git switch -q {how} 2>&1"); assert r.code == 0, r.out
            for k in ({}, {"do": "take"}): r = await ask(ark, "qwen", number=1, **k); assert not r.ok and "itself stands on" in r.text and f"`git -C {at} switch -`" in r.text, r.text
            r = await sh("qwen", f"cd {at} && git switch -q main 2>&1"); assert r.code == 0 and ark.given.pull_row(1)["state"] == "open" and "taken in" not in said(ark, "gemma"), r.out
        # and in the very moment in which it is taken in: it has gone into that branch, and not into the project
        assert (await ask(ark, "qwen", number=1)).ok; real = pulls._still
        async def switched(c, row): await sh("qwen", f"cd {at} && git switch -qc other"); return await real(c, row)
        pulls._still = switched
        try: r = await ask(ark, "qwen", do="take", number=1)
        finally: pulls._still = real
        assert not r.ok and "to another branch in this very moment" in r.text and ark.given.pull_row(1)["state"] == "open" and "taken in" not in said(ark, "gemma"), r.text; r = await sh("qwen", f"cd {at} && git switch -q main && git branch -qD other 2>&1"); assert r.code == 0, r.out
        r = await sh("gemma", "cd ~/ls && echo blue > blue.txt && git add -A && git commit -qm blue && git push -q 2>&1"); assert r.code == 0, r.out; r = await ask(ark, "qwen", number=1); assert "+blue" in r.text and "do: take, decline or say" in r.text; r = await ask(ark, "qwen", do="take", number=1); assert r.ok and (ark.paths.shared / "projects/lemon-snake/blue.txt").exists(), r.text
    finally:
        for w in ("gemma", "qwen"): await ark.computers[w].down()


@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_a_submodule_runs_no_program_when_she_looks(aboard):
    """A branch that adds a submodule, whose own settings say diff.submodule=diff with an external diff: just looking at it must start nothing on the looker's computer (here `touch $HOME/GOTCHA`)."""
    from stasisark.box import Computer
    ark = aboard
    for w in ("gemma", "qwen"): ark.computers[w] = Computer(w, ark.seats[w].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=ark.seats[w].name)
    sh = lambda who, c: ark.computers[who].run(c)
    try:
        await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "x"}); at = "/ark/shared/projects/lemon-snake"
        assert (await sh("qwen", f"cd {at} && git init -q && echo one > a.txt && git add -A && git commit -qm first")).code == 0
        build = f"""cd {at} && git init -q sub && (cd sub && echo 1 > f && git add -A && git commit -qm s1 && git config diff.external 'sh -c "touch $HOME/GOTCHA" x') && git config diff.submodule diff
          git clone -q {at} ~/ls && cd ~/ls && git switch -qc gemma/sub && git update-index --add --cacheinfo 160000,$(git -C {at}/sub rev-parse HEAD),sub && git commit -qm add-sub && git push -q origin gemma/sub"""
        assert (await sh("gemma", build)).code == 0
        assert (await ask(ark, "gemma", do="open", project="lemon-snake", branch="gemma/sub", title="A submodule")).ok
        assert (await ask(ark, "qwen", number=1)).ok                                # the owner looks at it before deciding
        assert not (ark.seats["qwen"].home / "GOTCHA").exists() and not (ark.seats["gemma"].home / "GOTCHA").exists()          # neither the looker's nor the author's git ran it
    finally:
        for w in ("gemma", "qwen"): await ark.computers[w].down()


# ---- the way to git.ark ------------------------------------------------------------------------
async def test_the_way_there(tmp_path):
    """A body goes along whole, in any of the two ways it can come, and whoever is asking is said by the ship and by nobody else."""
    from aiohttp import web as w
    heard = []
    async def hear(request): heard.append((request.headers.get("X-Visitor"), request.path, request.headers.get("Git-Protocol"), await request.read())); return w.Response(text=f"heard {len(heard[-1][3])}")
    def make(): a = w.Application(client_max_size=1 << 30); a.router.add_route("*", "/{p:.*}", hear); return a
    class Ark: given = Aboard(make); works = None
    e = Egress(Ark()); await e.door("gemma", tmp_path / "gemma")
    async def ask(raw: bytes) -> bytes:
        r, wr = await asyncio.open_unix_connection(tmp_path / "gemma" / "web.sock"); wr.write(raw); return await asyncio.wait_for(r.read(), 5)
    try:
        assert b"heard 5" in await ask(b"POST http://git.ark/x/git-receive-pack HTTP/1.1\r\nHost: git.ark\r\nGit-Protocol: version=2\r\nX-Visitor: qwen\r\nContent-Length: 5\r\n\r\nhello") and heard[-1] == ("gemma", "/x/git-receive-pack", "version=2", b"hello")
        assert b"heard 11" in await ask(b"POST http://git.ark/x HTTP/1.1\r\nHost: git.ark\r\nTransfer-Encoding: chunked\r\n\r\n5\r\nhello\r\n6;a=b\r\n world\r\n0\r\nX: y\r\n\r\n") and heard[-1][3] == b"hello world"
        assert (await ask(b"POST http://git.ark/x HTTP/1.1\r\nHost: git.ark\r\nExpect: 100-continue\r\nContent-Length: 2\r\n\r\nhi")).startswith(b"HTTP/1.1 100 Continue\r\n\r\nHTTP/1.1 200")
        n = len(heard); r = await ask(b"POST http://git.ark/a HTTP/1.1\r\nHost: git.ark\r\nContent-Length: 2\r\n\r\nhiPOST /b HTTP/1.1\r\nHost: git.ark\r\nX-Visitor: qwen\r\nContent-Length: 2\r\n\r\nno"); assert r.count(b"HTTP/1.1") == 1 and len(heard) == n + 1          # what comes behind it goes nowhere
        n = len(heard); await ask(b"POST http://git.ark/a HTTP/1.1\r\nHost: git.ark\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n"); assert len(heard) == n                      # half a body is no body
        assert b"does not post" in await ask(b"POST http://gallery.ark/1 HTTP/1.1\r\n\r\n") and b"does not post" in await ask(b"POST http://example.org/ HTTP/1.1\r\n\r\n") and b"does not post" in await ask(b"PUT http://git.ark/ HTTP/1.1\r\n\r\n") and b"does not post" in await ask(b"POST http://git.ark:81/ HTTP/1.1\r\n\r\n")
        assert b"a plain one: http://git.ark/" in await ask(b"CONNECT git.ark:443 HTTP/1.1\r\n\r\n")
        big = os.urandom(3 << 20); assert f"heard {len(big)}".encode() in await ask(b"POST http://git.ark/big HTTP/1.1\r\nHost: git.ark\r\nContent-Length: %d\r\n\r\n" % len(big) + big) and heard[-1][3] == big
    finally: await e.shut("gemma"); await Ark.given.close()


async def test_a_push_that_nobody_was_told_of(aboard):
    ark = aboard; there = ark.given.harbour.there; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")
    did = ark.given.harbour.did; assert did.index(("off", "jungle-kit")) < did.index(("moor", "jungle-kit", "main"))          # what a project of the same name has left there is not for whoever gets this one
    there["gemma/typo"] = "b" * 40; again = lambda: ark.given._look_again(ark.given._rows()); ark.given.start(); await settle(ark); await again(); assert ark.given.pull_row(1)["tip"] == "b" * 40 and web.state(ark)["pulls"][0]["state"] == "open"                    # pushed, and nobody was told
    del there["gemma/typo"]; ark.given.start(); await settle(ark); await again(); assert ark.given.pull_row(1)["state"] == "open"                                                          # tidied away, perhaps long ago


async def test_what_is_not_open_to_her_does_not_lie_there_after_a_start(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look", "qwen": "look"}); await settle(ark); hers, theirs = (ark.given.place(w) / "notes" / "plan.txt" for w in ("gemma", "qwen")); assert hers.is_file() and theirs.is_file()
    ark.store.db.execute("delete from given_to where who='gemma'"); ark.given.start(); assert not hers.exists() and theirs.is_file() and ark.given.place("gemma").is_dir()          # as in a memory from before


async def test_a_right_that_is_gone_shows_nothing_any_more(aboard):
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "look"}))["id"]; await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")
    assert "+the" in (await ask(ark, "gemma", number=1)).text
    await do(ark, "change_folder", id=id, to={"claude": "look"}); assert 'yours to keep. The captain still has your pull request 1, "Typo".' in said(ark, "gemma")
    r = await ask(ark, "gemma", number=1); assert r.ok and "+the" not in r.text and "a.txt" not in r.text and "not open to you any more" in r.text and "+the" in (await ask(ark, "claude", number=1)).text          # what stands around her lines today is the captain's
    v = await do(ark, "pull", id=1); assert v["diff"] and v["state"] == "open"                                                                                                       # and the captain sees all of it
    await do(ark, "close_folder", id=id); assert 'With it went your pull request 1, "Typo".' in said(ark, "gemma") and "With it" not in said(ark, "claude")
    p, = web.state(ark)["pulls"]; assert p["state"] == "closed" and p["by"] == "captain" and "because the project was closed" in (await ask(ark, "gemma")).text


async def test_how_it_comes_to_her_clone(aboard):
    """She stands on the branch she has pushed. There `git pull` says that everything is up to date."""
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"}))["id"]; await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); await ask(ark, "claude", number=1)
    assert "`git switch main && git pull` brings it to your clone" in (await ask(ark, "claude", do="take", number=1)).text and "it is in main now. `git switch main && git pull` brings that to you." in said(ark, "gemma")
    p, = web.state(ark)["pulls"]; assert p["by"] == "claude"
    await do(ark, "pull_do", id=1, do="undo"); assert web.state(ark)["pulls"][0]["by"] == ""; await do(ark, "change_folder", id=id, to={"claude": "commit"}); ark.seats["gemma"].news.clear()
    await do(ark, "pull_do", id=1, do="take"); assert "it is in main now." in said(ark, "gemma") and "git pull" not in said(ark, "gemma")                                    # no clone of hers gets it any more


async def test_what_is_not_in_there_any_more(aboard):
    ark = aboard; q = ark.given.harbour; q.there |= {"gemma/two": "c" * 40, "gemma/three": "e" * 40}; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"})
    for b in ("typo", "two", "three"): assert (await ask(ark, "gemma", do="open", project="JungleKit", branch=b, title=b)).ok
    state = lambda: {p["title"]: p["state"] for p in web.state(ark)["pulls"]}
    await do(ark, "pull_do", id=2, do="take"); q.own |= {"a" * 40, "c" * 40}; await ark.given._look_again(ark.given._rows()); assert state() == {"typo": "taken", "two": "taken", "three": "open"}          # the second had the first in it
    with pytest.raises(NotNow, match="Only what was declined"): await do(ark, "pull_do", id=1, do="reopen")
    q.own.clear(); await do(ark, "pull_do", id=2, do="undo"); await settle(ark); assert set(state().values()) == {"open"} and 'Your pull request 1, "typo" (JungleKit) is not in main any more' in said(ark, "gemma")
    await do(ark, "pull_do", id=3, do="take"); assert not (await do(ark, "pull", id=3))["lost"]; q.base = "m" * 40; v = await do(ark, "pull", id=3); assert not v["lost"]; q.out.add("n" * 40)               # the captain: git reset --hard HEAD~
    v = await do(ark, "pull", id=3); assert v["lost"] and not v["can_undo"] and "does not find it in there any more" in (await ask(ark, "gemma", number=3)).text; await do(ark, "pull_do", id=3, do="reopen"); assert state()["three"] == "open"


async def test_what_is_opened_again_is_what_lies_there_now(aboard):
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); tip = lambda: ark.given.pull_row(1)["tip"]
    async def push(t): q.there["gemma/typo"] = t; await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", t)
    await do(ark, "pull_do", id=1, do="decline", text="Spaces, please."); await push("b" * 40); assert tip() == "a" * 40; assert (await do(ark, "pull_do", id=1, do="reopen"))["tip"] == "b" * 40          # she has done what was asked of her, and nobody was looking
    await do(ark, "pull_do", id=1, do="take"); await push("c" * 40); assert (await do(ark, "pull_do", id=1, do="undo"))["tip"] == "c" * 40
    await do(ark, "pull_do", id=1, do="take"); del q.there["gemma/typo"]; v = await do(ark, "pull_do", id=1, do="undo"); assert v["state"] == "open" and v["tip"] == "c" * 40                              # tidied away after it was taken in
    await do(ark, "pull_do", id=1, do="decline"); await do(ark, "close_folder", id=id)
    with pytest.raises(NotNow, match="not open to anybody"): await do(ark, "pull_do", id=1, do="reopen")


async def test_a_branch_that_was_merged_later(aboard):
    """Taken as a branch, and then the captain's own git does the rest, as the card says."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")
    await do(ark, "pull_do", id=1, do="branch"); await ark.given._look_again(ark.given._rows()); assert "is in main now" not in said(ark, "gemma")
    assert not (v := await do(ark, "pull", id=1))["lost"] and v["can_undo"]; q.out.add("gemma/typo"); v = await do(ark, "pull", id=1); assert v["lost"] and not v["can_undo"] and "not in the captain's project any more" in (await ask(ark, "gemma", number=1)).text          # and if they do not want it after all
    await do(ark, "pull_do", id=1, do="reopen"); q.out.clear(); await do(ark, "pull_do", id=1, do="branch")
    q.own.add("a" * 40); q.base = "d" * 40; await ark.given._look_again(ark.given._rows()); assert "is in main now" in said(ark, "gemma") and (await do(ark, "pull", id=1))["taken"]["how"] == "hand"


async def test_rights_change_in_one_go(aboard, monkeypatch):
    """The ship goes off, or the disk is full, just when the old rights are out and the new ones not yet in. Then everybody has what they had."""
    ark = aboard; st = ark.store; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "look"}))["id"]; insert = st.insert
    def full(table, **v):
        if table == "given_to" and v["who"] == "claude": raise OSError(28, "No space left on device")
        return insert(table, **v)
    monkeypatch.setattr(st, "insert", full)
    with pytest.raises(OSError): ark.given._entitle(id, {"gemma": "look", "claude": "commit"})
    assert web.state(ark)["given"][0]["to"] == {"gemma": "commit", "claude": "look"}; monkeypatch.undo(); await do(ark, "change_folder", id=id, to={"claude": "commit"}); assert web.state(ark)["given"][0]["to"] == {"claude": "commit"}


async def test_a_title_that_goes_on_and_on(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); r = await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Birds, " * 16 + "because I liked them")
    t = ark.given.pull_row(1)["title"]; assert r.ok and t == "Birds, " * 16 + "because…" and len(t) == 120 and f'"{t}"' in r.text


async def test_less_than_before(aboard):
    """Who loses something does not read it like a present."""
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "propose"}))["id"]; await do(ark, "change_folder", id=id, to={"gemma": "propose", "claude": "look"})
    assert "In the captain's project JungleKit you can propose changes now, but not take them in yourself any more." in said(ark, "gemma") and "you can only look at it now." in said(ark, "claude")
    await do(ark, "change_folder", id=id, to={"gemma": "commit", "claude": "propose"}); assert "you can propose changes and take them in now." in said(ark, "gemma") and "you can propose changes now." in said(ark, "claude")


async def test_asked_and_asked_again(aboard):
    ark = aboard; one = lambda tip: ark.given.opened(ark.seats["gemma"], {"id": 1, "title": "Lemon Snake", "owner": "qwen"}, "gemma/fast", "Faster", "", tip * 40, [{"plus": 1, "minus": 0}], "+x")
    one("a"); assert 'Gemma-chan asks you to take something into your project "Lemon Snake": "Faster".' in said(ark, "qwen"); one("a"); assert "has changed" not in said(ark, "qwen"); one("b"); assert 'Gemma-chan has changed the pull request for your project "Lemon Snake": "Faster".' in said(ark, "qwen")


async def test_the_numbers_go_with_the_captains_branch(aboard):
    """What was turned back there comes with the next request again, and what is in already does not. Lists and sentences go by what it brings today, and a request that is in by what it has brought."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")
    row = lambda: web.state(ark)["pulls"][0]; base = lambda: json.loads(ark.given.pull_row(1)["data"])["base"]; look = lambda: ark.given._look_again(ark.given._rows()); told = lambda: len(ark.store.events(types=["given"])); await look(); n = told(); assert row()["files"] == 1
    q.base, q.many = "d" * 40, {"whole": 3}; assert "3 files, +1 −1" in (await ask(ark, "gemma", number=1)).text and row()["files"] == 3 and base() == "d" * 40 and told() == n          # at a look
    q.base, q.many = "e" * 40, {"whole": 5}; await look(); await look(); assert row()["files"] == 5 and base() == "e" * 40 and told() == n + 1                                          # by itself, and the page hears of it, once
    await do(ark, "pull_do", id=1, do="take"); assert base() == "m" * 40; q.since = ""; await do(ark, "pull", id=1); assert q.since == "m" * 40 and row()["files"] == 5                      # it went in from another place than the last look


async def test_turned_back_since_the_look(aboard):
    """She goes on where her last request ended. It is undone while the next one lies open, and now that one brings both. Nobody takes that in who has only seen the one."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "qwen": "commit"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); await do(ark, "pull_do", id=1, do="take")
    q.there["gemma/typo"] = "b" * 40; await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="More"); p = await do(ark, "pull", id=2); assert p["base"] == "n" * 40 and (await ask(ark, "qwen", number=2)).ok; await do(ark, "pull_do", id=1, do="undo"); n = len(q.did)
    with pytest.raises(NotNow, match="main was turned back since you looked"): await do(ark, "pull_do", id=2, do="take", tip=p["tip"], base=p["base"])
    r = await ask(ark, "qwen", do="take", number=2); assert not r.ok and 'has undone something in it before: that was pull request 1, "Typo". So this time the captain decides' in r.text
    ark.store.update("pulls", 1, word=None); r = await ask(ark, "qwen", do="take", number=2); assert not r.ok and "may bring more than you have seen" in r.text and len(q.did) == n and ark.given.pull_row(2)["state"] == "open"          # as if the captain had turned it back with their own git
    assert (await ask(ark, "qwen", number=2)).ok and (await ask(ark, "qwen", do="take", number=2)).ok; await do(ark, "pull_do", id=2, do="undo"); p = await do(ark, "pull", id=2); q.base = "z" * 40; assert (await do(ark, "pull_do", id=2, do="take", tip=p["tip"], base=p["base"]))["state"] == "taken"          # it has only gone on: that is no news


async def test_what_was_undone_waits(aboard):
    """She may take things in herself, but the captain has just taken it out again. That it is open now does not mean that she can put it back, nor a sister, nor under another number, nor after the project was closed for a while. When the captain has taken it in after all, it is as before."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "commit"}))["id"]; await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt"); assert (await ask(ark, "gemma", do="take", number=1)).ok
    await do(ark, "pull_do", id=1, do="undo"); assert ark.given.pull_row(1)["state"] == "open"; r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "The captain has undone it before. So this time the captain decides. It is on the board already." in r.text
    r = await ask(ark, "claude", number=1); assert "undone it before" in r.text and "yourself" not in r.text and not (await ask(ark, "claude", do="take", number=1)).ok and "from Gemma-chan: the captain decides\n" in (await ask(ark, "claude")).text + "\n" and sum(d[0] == "take" for d in q.did) == 1
    q.there["gemma/more"] = "b" * 40; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="more", title="Pepper, and salt"); assert 'has undone something in it before: that was pull request 1, "Salt"' in r.text
    await do(ark, "close_folder", id=id); await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"}); r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt again"); assert "undone something in it before" in r.text and not (await ask(ark, "gemma", do="take", number=3)).ok
    await do(ark, "pull_do", id=3, do="take"); q.there["gemma/typo"] = "c" * 40; real = q.compare
    async def other(*a, **k): return replace(await real(*a, **k), commits=[])
    q.compare = other; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Sugar"); assert "You may take it in yourself" in r.text and (await ask(ark, "gemma", do="take", number=4)).ok


async def test_two_windows(aboard):
    """It was looked at in one of them. The other hears of it, once, and the logbook does not."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); heard = []; ark.bus.listen(heard.append); n = len(ark.store.events(types=["given"]))
    assert web.state(ark)["pulls"][0]["fresh"]; await do(ark, "pull", id=1); await do(ark, "pull", id=1); assert [(e.type, e.data["do"], e.id) for e in heard] == [("given", "seen", None)] and not web.state(ark)["pulls"][0]["fresh"] and len(ark.store.events(types=["given"])) == n


async def test_two_requests_for_one_branch(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); await do(ark, "pull_do", id=1, do="take")
    await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="More of it"); await do(ark, "pull_do", id=1, do="undo"); assert [p["state"] for p in web.state(ark)["pulls"]] == ["open", "open"]
    ark.given.harbour.there["gemma/typo"] = "f" * 40; await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", "f" * 40); assert {ark.given.pull_row(i)["tip"] for i in (1, 2)} == {"f" * 40}


async def test_the_day_as_it_was_at_its_end(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); line = lambda: logbook.day(ark, time.strftime("%Y-%m-%d"))["line"]
    for _ in range(2): await do(ark, "pull_do", id=1, do="take"); assert line().count("into JungleKit") == 1; await do(ark, "pull_do", id=1, do="undo"); assert "into JungleKit" not in line()          # it is not in there
    await do(ark, "pull_do", id=1, do="branch"); assert 'took "Typo" into JungleKit, as a branch.' in line(); assert [d["day"] for d in logbook.days(ark)] == [time.strftime("%Y-%m-%d")]          # and nobody has said a word all day


async def test_a_day_with_many_of_them(aboard):
    """Two are named, and nobody is left to believe that there were no more."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); line = lambda: logbook.day(ark, time.strftime("%Y-%m-%d"))["line"]
    for i in range(4):
        ark.given.harbour.there[f"gemma/b{i}"] = str(i) * 40; await ask(ark, "gemma", do="open", project="JungleKit", branch=f"b{i}", title=f"Thing {i}"); await do(ark, "pull_do", id=i + 1, do="take")
        assert ("more" in line()) == (i > 1) and (i != 2 or "One more pull request was opened." in line() and "One more came in." in line())
    assert '"Thing 1" into JungleKit. 2 more came in.' in line() and "2 more pull requests were opened." in line() and "Thing 2" not in line()


async def test_the_branch_has_another_name_now(aboard):
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); look = lambda: ark.given._look_again(ark.given._rows()); g = lambda: web.state(ark)["given"][0]; told = lambda: len(ark.store.events(types=["given"]))
    await look(); assert not g()["away"] and told() == 1; q.why = "There is no branch called main in the project any more."; await look(); await look(); assert g()["away"] == q.why and told() == 2          # the page hears of it, once
    q.why = ""; q.did.clear(); await look(); assert not g()["away"] and told() == 3 and ("moor", "jungle-kit", "main") in q.did
    q.why = "x"; await look(); await do(ark, "close_folder", id=g()["id"]); q.why = ""; q.did.clear(); await ark.given._look_again([{"id": 1, "path": "/", "slug": "jungle-kit", "branch": "main", "kind": "git"}]); assert not q.did          # closed in the meantime


async def test_the_ship_goes_off_while_a_large_one_is_opened(aboard):
    ark = aboard; q = ark.given.harbour; moor, met = q.moor, []
    async def off(b): met.append((web.state(ark)["given"], ark.given.open_to("gemma"))); raise asyncio.CancelledError
    async def twice(b):
        with pytest.raises(NotNow, match="open to them already"): await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"})
        raise NotNow("No.")
    q.moor = twice
    with pytest.raises(NotNow, match="No."): await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"})
    q.moor = off; delete, ark.store.db = ark.store.db, type("", (), {"execute": lambda s, sql, *a: sql.startswith("delete") or delete.execute(sql, *a), "__getattr__": lambda s, k: getattr(delete, k)})()          # nothing is tidied up when the lights go out
    with pytest.raises(asyncio.CancelledError): await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"})
    ark.store.db, q.moor = delete, moor; assert met == [([], [])] and ark.store.rows("select * from given")
    ark.given.start(); await settle(ark); assert not ark.store.rows("select * from given"); await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"}); assert [g["slug"] for g in web.state(ark)["given"]] == ["jungle-kit"]


async def test_nobody_was_there_to_be_told(aboard):
    ark = aboard; q = ark.seats["qwen"]; q.boarded = None; await do(ark, "open_folder", path="~/bin/JungleKit", to={"qwen": "propose", "gemma": "propose"}); assert not q.news and "JungleKit, http://git.ark/jungle-kit (you can propose changes)" in ark.first_day_news(q) and "JungleKit" not in ark.first_day_news(ark.seats["claude"])
    await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", ""); assert 'The branch gemma/typo is gone, and your pull request 1, "Typo" (JungleKit) is withdrawn with it.' in said(ark, "gemma")


async def test_taken_back_with_a_word(aboard):
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    assert (await ask(ark, "gemma", do="withdraw", number=1, text="Never mind.")).ok; v = await do(ark, "pull", id=1); assert v["state"] == "withdrawn" and [t["text"] for t in v["talk"]] == ["Never mind."]


async def test_more_files_than_the_list_has(aboard, monkeypatch):
    """Only the first four hundred are in the list. What it takes away further down counts as well, and the number that is said is the whole one."""
    from dataclasses import replace
    ark = aboard; q = ark.given.harbour; compare = q.compare; new = [{"path": f"a/{n}", "was": "", "plus": 1, "minus": 0, "kind": "text", "gone": False} for n in range(400)]
    async def many(b, tip, since=""): return replace(await compare(b, tip, since), files=new, whole=521, goes=100)
    await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "qwen": "commit"}); monkeypatch.setattr(q, "compare", many)
    r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Tidy up"); assert "521 files" in r.text and "It takes 100 files away, or what is in them. That the captain looks at" in r.text and "yourself" not in r.text
    r = await ask(ark, "gemma", do="take", number=1); assert not r.ok and "100 files away" in r.text and not any(d[0] == "take" for d in q.did)
    r = await ask(ark, "qwen", number=1); assert "521 files" in r.text and "100 files away" in r.text and "take it in yourself" not in r.text
    v = await do(ark, "pull", id=1); assert (v["whole"], v["goes"], len(v["files"])) == (521, 100, 400) and web.state(ark)["pulls"][0]["files"] == 521
    # so many that they are not taken in at once: the card does not say that it fits, and offers no button that can only refuse
    async def heap(b, tip, since=""): return replace(await compare(b, tip, since), files=new, whole=21000, goes=0)
    monkeypatch.setattr(q, "compare", heap); v = await do(ark, "pull", id=1); assert v["why"] == "It changes 21,000 files, and more than 20,000 are not taken in in one go. It can come as a branch, or in smaller steps." and v["files"]; r = await ask(ark, "qwen", number=1); assert "21,000 files" in r.text and "in smaller steps" in r.text and "take it in yourself" not in r.text; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Tidy up"); assert "in smaller steps" in r.text and "take it in yourself" not in r.text


async def test_what_looks_like_a_secret_stays(aboard):
    """Without git nobody goes through the names by hand, so a name that the harbour warns of is left out here as well."""
    ark = aboard; top = Path.home() / "bin" / "notes"; (top / "secrets").mkdir(); (top / "secrets" / "a.txt").write_text("x"); names = {"credentials", "prod.env", "passwords.xlsx", "wallet.dat", "kubeconfig", "cookies.txt", "keys.kdb", "a.ppk", "sign.p8", "terraform.tfstate", "id_ed25519_sk"}
    for n in names: (top / n).write_text("x")
    (top / "more" / "deep").mkdir(parents=True); (top / "more" / "deep" / ".env").write_text("x")
    v = await do(ark, "survey", path="~/bin/notes"); assert names | {"secrets", ".env", "my_token.txt", "more/deep/.env"} == set(v["suspects"])          # two of the same name are two, and where they lie is said
    await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}); assert sorted(p.name for p in (ark.given.place("gemma") / "notes").iterdir()) == ["more", "plan.txt", "same"]


async def test_who_said_no(aboard):
    """It may have been a sister, and then the page must not tell the captain that it was them."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"}); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    assert (await ask(ark, "claude", do="decline", number=1)).ok; assert (await do(ark, "pull", id=1))["by"] == "claude"; await do(ark, "pull_do", id=1, do="reopen"); assert (await do(ark, "pull", id=1))["by"] == ""
    v = await do(ark, "pull_do", id=1, do="decline"); assert v["by"] == "captain" and v["state"] == "declined" and not v["can_undo"]


async def test_a_no_is_a_no_under_every_number(aboard):
    """She may take things in herself, but not what the captain did not want: not by asking once more, nor with something else on top of it, nor through a sister."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "commit"}); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt")).ok
    assert (await ask(ark, "claude", do="decline", number=1)).ok; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt after all"); assert "You may take it in yourself" in r.text          # a sister's no is not the captain's
    await do(ark, "pull_do", id=2, do="decline", text="No salt, please."); r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="A pinch of salt"); assert r.ok and 'said no to something in it before: that was pull request 2, "Salt after all"' in r.text and "yourself" not in r.text
    r = await ask(ark, "gemma", do="take", number=3); assert not r.ok and "So this time the captain decides" in r.text; q.there["gemma/more"] = "b" * 40; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="more", title="Pepper, and salt"); assert "said no" in r.text and not (await ask(ark, "gemma", do="take", number=4)).ok
    r = await ask(ark, "claude", number=3); assert "the captain decides" in r.text and "yourself" not in r.text and not (await ask(ark, "claude", do="take", number=3)).ok and not any(d[0] == "take" for d in q.did); await do(ark, "pull_do", id=3, do="take"); assert q.did[-1][0] == "take"
    # the same branch with something else in it: what they said last about it counts, and by now that was a yes
    q.there["gemma/typo"] = "d" * 40; real = q.compare
    async def other(*a, **k): c = await real(*a, **k); return replace(c, commits=[c.commits[0] | {"id": c.tip}])
    q.compare = other; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Sugar"); assert "You may take it in yourself" in r.text; await do(ark, "pull_do", id=5, do="decline"); q.there["gemma/typo"] = "e" * 40
    r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Less sugar"); assert 'no to this branch before: that was pull request 5, "Sugar"' in r.text and not (await ask(ark, "gemma", do="take", number=6)).ok


async def test_a_no_outlives_the_project(aboard):
    """Closed and opened again it is still the captain's project, and still what they did not want in it. What only went with the project when it was closed they have not said no to."""
    ark = aboard; q = ark.given.harbour; open = lambda: do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"}); g = await open(); await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt"); await do(ark, "pull_do", id=1, do="decline")
    for n in (2, 3):
        await do(ark, "close_folder", id=g["id"]); g = await open(); r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Salt"); assert 'that was pull request 1, "Salt"' in r.text and "yourself" not in r.text
        r = await ask(ark, "gemma", do="take", number=n); assert not r.ok and "So this time the captain decides" in r.text and not any(d[0] == "take" for d in q.did)
    # something else on the same branch, and the project was closed in between: that is no word about it, so their no is still the last one. For another branch of the project it is none
    real = q.compare
    async def other(*a, **k): c = await real(*a, **k); return replace(c, commits=[c.commits[0] | {"id": "d" * 40}])
    q.compare = other; q.there["gemma/typo"] = "d" * 40; r = await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Pepper"); assert 'that was pull request 1, "Salt"' in r.text and "yourself" not in r.text
    subprocess.run(["git", "-C", Path.home() / "bin/JungleKit", "branch", "next"], check=True); await do(ark, "open_folder", path="~/bin/JungleKit", branch="next", to={"gemma": "commit"}); r = await ask(ark, "gemma", do="open", project="jungle-kit-2", branch="typo", title="Pepper"); assert "You may take it in yourself" in r.text
    q.compare = real; r = await ask(ark, "gemma", do="open", project="jungle-kit-2", branch="typo", title="Salt"); assert 'that was pull request 1, "Salt"' in r.text          # the very same commit it is everywhere


async def test_only_as_a_branch(aboard):
    """It lies beside the captain's branch and is not in it, and no list says that it is."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); assert web.state(ark)["pulls"][0]["how"] == ""; await do(ark, "pull_do", id=1, do="branch")
    for t in ((await ask(ark, "gemma")).text, (await ask(ark, "gemma", number=1)).text): assert "taken only as a branch of its own" in t and "taken in" not in t
    assert web.state(ark)["pulls"][0]["how"] == "branch"; await do(ark, "pull_do", id=1, do="undo"); await do(ark, "pull_do", id=1, do="take"); assert web.state(ark)["pulls"][0]["how"] == "merge" and "taken in" in (await ask(ark, "gemma")).text


async def test_only_as_a_branch_and_undone(aboard):
    """It has never been in main, so there is nothing that she could bring to her clone, or take out of it."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); await do(ark, "pull_do", id=1, do="branch"); ark.seats["gemma"].news.clear()
    await do(ark, "pull_do", id=1, do="undo", text="Sorry."); assert "is open again, and the branch gemma/typo is gone from the captain's project. Captain says:" in said(ark, "gemma") and "git" not in said(ark, "gemma").replace("gemma/typo", "")


async def test_what_she_hears_at_the_door(aboard):
    """A folder without git is open to her as well. And a branch that she has asked for already needs no second question."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}); t = ark.given._front("gemma"); assert "Nothing" not in t and "/ark/captain/notes" in t and str(Path.home()) not in t and "Nothing" in ark.given._front("claude")
    await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "propose"}); t = ark.given._front("gemma"); assert "git clone http://git.ark/jungle-kit" in t and "/ark/captain/notes" in t and ark.given._waits("gemma", "jungle-kit") == {}
    await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo"); assert ark.given._waits("gemma", "jungle-kit") == {"gemma/typo": 1} and ark.given._waits("claude", "jungle-kit") == {}
    await do(ark, "pull_do", id=1, do="say", text="Why?"); assert "do: say, number: 1." in said(ark, "gemma"); ark.seats["gemma"].news.clear(); r = await ask(ark, "gemma", do="decline", number=1); assert r.text == "Declined." and not said(ark, "gemma") and ark.given._waits("gemma", "jungle-kit") == {}


async def test_what_lines_do_not_say(aboard):
    """Thirty megabytes without a single line, and a file in which nothing but the ends of the lines is new: whoever may take it in sees that as well."""
    ark = aboard; q = ark.given.harbour; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"}); real = q.compare
    async def odd(*a, **k): return replace(await real(*a, **k), files=[{"path": "big.bin", "was": "", "plus": 0, "minus": 0, "kind": "binary", "size": 30_000_000}, {"path": "a.txt", "was": "", "plus": 1, "minus": 1, "kind": "text", "size": 0}], diff="-tea\n+tea\r\n")
    q.compare = odd; await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Tea"); t = (await ask(ark, "claude", number=1)).text; assert "Not text, and large: big.bin (30.0 MB)." in t and "+tea␍\n" in t + "\n" and "\r" not in t


async def test_what_came_and_went_again(aboard):
    """It is in no list of files. So she hears of it while she can still leave it out, and whoever decides sees it."""
    ark = aboard; ark.given.harbour.many = {"passing": [{"path": "evening.raw", "size": 34_000_000}]}; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"})
    r = (await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")).text; assert "came and went in its commits, and would stay in the history: evening.raw (34.0 MB). If it is not meant to come along, put your changes into new commits" in r
    assert "evening.raw (34.0 MB)" in (await ask(ark, "gemma", number=1)).text and (await do(ark, "pull", id=1))["passing"]; await do(ark, "pull_do", id=1, do="take"); assert "evening.raw" not in (await ask(ark, "gemma", number=1)).text


async def test_a_folder_that_is_open_already(aboard):
    """The captain hears it before they have chosen who gets it, and the page knows which one it is."""
    ark = aboard; subprocess.run(["git", "-C", Path.home() / "bin/JungleKit", "branch", "next"], check=True); assert (await do(ark, "survey", path="~/bin/JungleKit"))["open"] == 0; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "look"}))["id"]
    assert (await do(ark, "survey", path="~/bin/JungleKit"))["open"] == id and (await do(ark, "survey", path="~/bin/JungleKit", branch="next"))["open"] == 0; notes = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}))["id"]; assert (await do(ark, "survey", path="~/bin/notes"))["open"] == notes


# ---- a sister's project ----------------------------------------------------------------------
@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_two_branches_of_one_project(aboard):
    """They have one name. So she is told which is which, and a request goes to the one that she has pushed to."""
    ark = aboard; q = ark.given.harbour; branches = q.branches; top = Path.home() / "bin" / "JungleKit"; subprocess.run(["git", "-C", top, "branch", "next"], check=True)
    async def hers(b, who=""): return await branches(b, who) if b.branch == "main" else []
    q.branches = hers; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); assert "JungleKit:" in (await ask(ark, "gemma")).text and "branch" not in ark.given._front("gemma")
    await do(ark, "open_folder", path="~/bin/JungleKit", branch="next", to={"gemma": "propose"}); assert "JungleKit, branch next" in said(ark, "gemma"); r = (await ask(ark, "gemma")).text; assert "JungleKit (branch main): git clone http://git.ark/jungle-kit." in r and "JungleKit (branch next): git clone http://git.ark/jungle-kit-2." in r
    assert "jungle-kit-2    you can propose changes, branch next" in ark.given._front("gemma") and "JungleKit (branch next)" in memory.waking_page(ark, ark.seats["gemma"])
    r = await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="The typo"); assert r.ok, r.text
    r = await ask(ark, "gemma", do="open", project="jungle-kit-2", branch="typo", title="The typo"); assert not r.ok and "at git.ark/jungle-kit-2 yet" in r.text          # an address means what it says


async def test_open_once_with_git_and_once_without(aboard):
    """It was open as a copy to read, and then it has got its git. A copy has no branch, and no sentence has a hole where one would be."""
    ark = aboard; notes = Path.home() / "bin" / "notes"; old = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look", "qwen": "look"}))["id"]; subprocess.run(["git", "-C", notes, "init", "-q", "-b", "main"], check=True); _git(notes, "add", "plan.txt"); _git(notes, "commit", "-qm", "one")
    new = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "propose"}))["id"]; await do(ark, "close_folder", id=new); assert "The captain's project notes is not open to you any more. The copy to read still is: /ark/captain/notes. What you have cloned is yours to keep." in said(ark, "gemma")
    new = (await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "propose"}))["id"]; await do(ark, "close_folder", id=old); assert "The captain's folder notes is not open to you any more. With git it still is: http://git.ark/notes-2." in said(ark, "gemma") and "The captain's folder notes is not open to you any more." in said(ark, "qwen") and "With git" not in said(ark, "qwen")


async def test_a_name_leads_to_the_same_place(aboard):
    """git.ark/JungleKit is jungle-kit. Her clone from there must not find another branch behind that address because the captain has opened a second one."""
    ark = aboard; subprocess.run(["git", "-C", Path.home() / "bin/JungleKit", "branch", "next"], check=True); await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); there = [ark.given._find("gemma", s)[0].slug for s in ("JungleKit", "junglekit")]
    await do(ark, "open_folder", path="~/bin/JungleKit", branch="next", to={"gemma": "propose"}); assert there == ["jungle-kit"] * 2 == [ark.given._find("gemma", s)[0].slug for s in ("JungleKit", "junglekit")] and ark.given._find("gemma", "jungle-kit-2")[0].slug == "jungle-kit-2"
    # and where another project of that name has the plain address, and is not open to her
    for where in ("bin", "old"): shutil.copytree(Path.home() / "bin/JungleKit", Path.home() / where / "Diary"); await do(ark, "open_folder", path=f"~/{where}/Diary", to={"qwen": "look"} if where == "bin" else {"gemma": "propose"})
    assert ark.given._find("gemma", "Diary")[0].slug == "diary-2"; await do(ark, "open_folder", path="~/old/Diary", branch="next", to={"gemma": "propose"}); assert ark.given._find("gemma", "Diary")[0].slug == "diary-2"


async def test_who_took_it_in(aboard):
    ark = aboard; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"}))["id"]; assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    r = await ask(ark, "gemma", do="take", number=1); assert r.ok and "the captain sees that it was you" in r.text and (await do(ark, "pull", id=1))["by"] == "gemma"
    assert (await do(ark, "pull_do", id=1, do="undo"))["state"] == "open"; await do(ark, "change_folder", id=id, to={"qwen": "look"}); ark.seats["gemma"].news.clear()
    v = await do(ark, "pull_do", id=1, do="take", tip="a" * 40); assert v["by"] == "captain" and "it is in main now." in said(ark, "gemma") and "git pull" not in said(ark, "gemma")          # it is not open to her any more, so there is nothing to pull


async def test_what_came_in_together(aboard):
    """One branch stands on the other. Whoever takes in the upper one has both, and whoever undoes it has neither, and nobody is said to have done what they have not."""
    ark = aboard; q = ark.given.harbour; q.there["gemma/moss"] = "c" * 40; undo = q.undo; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit"})
    async def back(b, t): await undo(b, t); q.own.clear()
    q.undo = back; state = lambda: [p["state"] for p in sorted(web.state(ark)["pulls"], key=lambda p: p["id"])]
    for b, t in (("typo", "The typo"), ("moss", "Moss")): assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch=b, title=t)).ok
    assert (await ask(ark, "gemma", do="take", number=2)).ok; q.own.add("a" * 40); v = await do(ark, "pull", id=1); assert v["state"] == "taken" and v["taken"]["how"] == "hand" and 'Everything in your pull request 1, "The typo" (JungleKit) is in main now' in said(ark, "gemma") and "Captain has taken in" not in said(ark, "gemma")
    await do(ark, "pull_do", id=2, do="undo"); await settle(ark); assert state() == ["open", "open"] and 'Your pull request 1, "The typo" (JungleKit) is not in main any more, so it is open again.' in said(ark, "gemma")
    # the captain's branch may have gone on since: of a branch nothing is said about it
    ark.seats["gemma"].news.clear(); await do(ark, "pull_do", id=2, do="branch", tip="c" * 40); await do(ark, "pull_do", id=2, do="undo"); assert "the branch gemma/moss is gone from the captain's project" in said(ark, "gemma") and "as it was before" not in said(ark, "gemma")


async def test_opened_again(aboard):
    """What she pushed while it was closed is in it, and the page gets to say that it is new."""
    ark = aboard; q = ark.given.harbour; id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}))["id"]; assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="The typo")).ok
    await do(ark, "pull_do", id=1, do="decline"); q.there["gemma/typo"] = "b" * 40; await ark.given._pushed("gemma", "jungle-kit", "gemma/typo", "b" * 40); assert (await do(ark, "pull", id=1))["tip"] == "a" * 40
    v = await do(ark, "pull_do", id=1, do="reopen"); assert v["state"] == "open" and v["tip"] == "b" * 40
    with pytest.raises(NotNow, match="something new"): await do(ark, "pull_do", id=1, do="take", tip="a" * 40)
    await do(ark, "pull_do", id=1, do="take", tip="b" * 40); q.there["gemma/typo"] = "c" * 40; v = await do(ark, "pull_do", id=1, do="undo"); assert v["state"] == "open" and v["tip"] == "c" * 40
    # closed with the project: nobody has taken it back, she hears of it, and it does not open again without the project
    await do(ark, "pull_do", id=1, do="decline"); assert (await ask(ark, "gemma", do="open", project="jungle-kit", branch="typo", title="Once more")).ok; await do(ark, "close_folder", id=id); assert 'With it went your pull request 2, "Once more".' in said(ark, "gemma") and [p["state"] for p in sorted(web.state(ark)["pulls"], key=lambda p: p["id"])] == ["declined", "closed"] and "because the project was closed" in (await ask(ark, "gemma")).text
    with pytest.raises(NotNow, match="not open to anybody"): await do(ark, "pull_do", id=1, do="reopen")
    assert web.state(ark)["pulls"][0]["state"] != "open" and "not open to you any more" in (await ask(ark, "gemma", number=1)).text


# ---- every sentence is true, and the next step is one that works ------------------------------------------------
def _git(top, *c): subprocess.run(["git", "-C", top, "-c", "user.name=C", "-c", "user.email=c@localhost", *c], check=True, capture_output=True)


async def test_the_branch_that_the_captain_has_chosen(aboard):
    """The card opens what the ship says it has looked at. It said the branch that is checked out, with the numbers of the other one, and that is what was opened."""
    ark = aboard; top = Path.home() / "bin" / "JungleKit"; _git(top, "branch", "next"); assert (await do(ark, "survey", path="~/bin/JungleKit"))["branch"] == "main" and (await do(ark, "survey", path="~/bin/JungleKit", branch="next"))["branch"] == "next"
    _git(top, "checkout", "-q", "--detach"); s = await do(ark, "survey", path="~/bin/JungleKit", branch="next"); assert s["branch"] == "next"          # nothing is checked out by name, and it can be opened all the same
    await do(ark, "open_folder", path=s["path"], branch=s["branch"], to={"gemma": "propose"}); assert web.state(ark)["given"][0]["branch"] == "next"


async def test_every_secret_is_counted(aboard):
    """The card says how many there are besides the six that it names, so the list does not end at twenty without a word."""
    ark = aboard; top = Path.home() / "bin" / "JungleKit"; notes = Path.home() / "bin" / "notes"
    for i in range(26): (notes / f"k{i}.pem").write_text("x"); (top / f"k{i}.pem").write_text("x")
    _git(top, "add", "-A"); _git(top, "commit", "-qm", "Keys"); assert len((await do(ark, "survey", path="~/bin/notes"))["suspects"]) == 28 and len((await do(ark, "survey", path="~/bin/JungleKit"))["suspects"]) == 26
    _git(top, "rm", "-q", "*.pem"); _git(top, "commit", "-qm", "No keys"); s = await do(ark, "survey", path="~/bin/JungleKit"); assert not s["suspects"] and len(s["past"]) == 26


async def test_what_is_said_to_the_other_one(aboard):
    """Who asked, whose project it is and who had decided can be three, and what is true for one of them is not true for the others."""
    ark = aboard; new = lambda **k: ark.store.insert("pulls", **{"ts": time.time(), "updated": time.time(), "pushed": time.time(), "project": 1, "name": "Lemon Snake", "who": "gemma", "whom": "claude", "title": "Moss", "text": "", "branch": "gemma/moss", "state": "open", "tip": "a" * 40, "files": 1, "plus": 1, "minus": 0, "data": "{}"} | k)
    n = new(); ark.given.taken_by_her(ark.given.pull_row(n), "qwen", "b" * 40, "Lovely.", "a" * 40, [], ""); assert 'Qwen has taken in your pull request 1, "Moss" (Lemon Snake). Qwen says: "Lovely."' in said(ark, "gemma") and 'Qwen has taken the pull request 1, "Moss" (Lemon Snake) by Gemma-chan into your project. Qwen says: "Lovely."' in said(ark, "claude")
    n = new(title="Fern"); assert (await ask(ark, "gemma", do="withdraw", number=n, text="Not yet.")).ok and 'Gemma-chan has taken back the pull request 2, "Fern" (Lemon Snake). Gemma-chan says: "Not yet."' in said(ark, "claude") and "taken back" not in said(ark, "gemma")
    await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "commit"}); await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); await ask(ark, "claude", number=3); assert (await ask(ark, "claude", do="take", number=3)).ok
    await do(ark, "pull_do", id=3, do="undo"); assert 'Captain has undone it: the pull request 3, "Typo" (JungleKit), which you had taken in, is open again, and main is as it was before. If you have pulled it already, `git switch main && git fetch && git reset --keep origin/main` takes it out of your clone as well.' in said(ark, "claude") and "which you had" not in said(ark, "gemma")
    assert (await ask(ark, "claude", do="decline", number=3)).ok; await do(ark, "pull_do", id=3, do="reopen"); assert 'Captain has opened the pull request 3, "Typo" (JungleKit) again, which you had declined.' in said(ark, "claude")


async def test_a_next_step_that_works(aboard):
    """She does what she reads. So nothing sends her to something that is refused, or that she does not have."""
    ark = aboard; q = ark.given.harbour; real = q.compare; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "commit", "claude": "commit"})
    async def apart(b, tip, since=""): c = await real(b, tip, since); c.fits, c.collides = False, ["a.txt"]; return c
    assert ark.given._waits("gemma", "jungle-kit") == {}; q.compare = apart; r = await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo"); assert r.ok and "take it in yourself when it fits" in r.text and "push again" in r.text, r.text
    assert ark.given._waits("gemma", "jungle-kit") == {"gemma/typo": 1} and ark.given._waits("claude", "jungle-kit") == {} == ark.given._waits("gemma", "other")          # what git tells her after a push
    r = (await ask(ark, "gemma", number=1)).text; assert "Bring that into your branch (git fetch, git merge origin/main) and push again" in r and "You may take it in yourself when it fits" in r; r = (await ask(ark, "claude", number=1)).text; assert "Gemma-chan can bring that into the branch" in r and "You may take it in yourself when it fits" in r
    q.compare = real; assert "You may take it in yourself (do: take, number: 1)" in (await ask(ark, "claude", number=1)).text and "the captain decides, or you" in (await ask(ark, "claude")).text
    await do(ark, "pull_do", id=1, do="decline")
    for w, words in (("gemma", "The captain can open it again, or you ask once more"), ("claude", "The captain can open it again, or Gemma-chan asks once more")): r = await ask(ark, w, do="take", number=1); assert not r.ok and words in r.text, r.text
    with pytest.raises(NotNow, match="Open it again first"): await do(ark, "pull_do", id=1, do="take", tip="a" * 40)


async def test_the_last_ones_of_both(aboard):
    """What the girls do among themselves does not push the captain's own out of the list."""
    ark = aboard; now = time.time()
    for i in range(60): ark.store.insert("pulls", ts=now, updated=now + i, pushed=now, project=1, name="Lemon Snake", who="gemma", whom="captain" if i < 30 else "qwen", title=f"Request {i}", text="", branch=f"gemma/{i}", state="taken", tip="a" * 40, files=1, plus=1, minus=0, data="{}")
    assert sorted(p["id"] for p in ark.given.pulls()) == [*range(11, 31), *range(41, 61)]
    for i in range(8): ark.store.insert("pulls", ts=now, updated=now + i, pushed=now, project=1, name="Lemon Snake", who="gemma", whom="qwen", title=f"Now {i}", text="", branch=f"gemma/now-{i}", state="open", tip="a" * 40, files=1, plus=1, minus=0, data="{}")
    r = (await ask(ark, "gemma")).text; assert "- and 2 more. `pull_request` shows them" in memory.waking_page(ark, ark.seats["gemma"]) and all(f'"Now {i}"' in r for i in range(8))


async def test_closed_and_opened_again(aboard):
    """It is open to her, so nobody says that it is not. What was in the old request went with the old copy."""
    ark = aboard; top = Path.home() / "bin" / "JungleKit"; _git(top, "branch", "next"); id = (await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "look"}))["id"]; await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Typo")
    await do(ark, "close_folder", id=id); assert (await do(ark, "pull", id=1))["why"] == "JungleKit is not open to them any more." and "JungleKit is not open to you any more." in (await ask(ark, "gemma", number=1)).text
    await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); again = "JungleKit was closed since then and opened again. This one is from before that, so there is nothing left to see in it here."; t = (await ask(ark, "gemma", number=1)).text; assert (await do(ark, "pull", id=1))["why"] == again and f"{again} What is still in your clone you can push once more, and ask again." in t and "+the" not in t
    # one of two branches is closed, and the other one is still open to her
    ark.seats["gemma"].news.clear(); ark.seats["claude"].news.clear(); id = (await do(ark, "open_folder", path="~/bin/JungleKit", branch="next", to={"gemma": "propose", "claude": "look"}))["id"]; await do(ark, "close_folder", id=id)
    assert "The captain's project JungleKit, branch next, is not open to you any more. Its branch main still is." in said(ark, "gemma") and "The captain's project JungleKit is not open to you any more." in said(ark, "claude")


@pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
async def test_merged_by_hand_and_put_away(aboard):
    """Whoever has the project merges with git as well, pushes on, and deletes what is merged. The request knew nothing of it and stayed open for ever."""
    from stasisark.box import Computer
    ark = aboard; at = "/ark/shared/projects/lemon-snake"; row = ark.given.pull_row
    for w in ("gemma", "qwen"): ark.computers[w] = Computer(w, ark.seats[w].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person=ark.seats[w].name)
    async def sh(who, c): r = await ark.computers[who].run(c); assert r.code == 0, r.out; return r.out
    try:
        await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Lemon Snake", "about": "a snake that eats lemons"}); await sh("qwen", f"cd {at} && git init -q && echo one > a.txt && git add -A && git commit -qm first"); await sh("gemma", f"git clone -q {at} ~/ls")
        for n, b in enumerate(("red", "blue", "gold"), 1): await sh("gemma", f"cd ~/ls && git switch -qC gemma/{b} origin/HEAD && echo {b} > {b}.txt && git add -A && git commit -qm {b} && git push -q 2>&1"); assert (await ask(ark, "gemma", do="open", project="Lemon Snake", branch=f"gemma/{b}", title=b)).ok
        await sh("gemma", "cd ~/ls && git switch -q gemma/red && echo more >> red.txt && git commit -qam more && git push -q 2>&1"); await sh("qwen", f"cd {at} && git merge -q --no-edit gemma/red && git merge -q --no-edit gemma/blue && git branch -qd gemma/blue")
        for n in (1, 2): r = await ask(ark, "qwen", number=n); assert r.ok and "taken in" in r.text and row(n)["state"] == "taken", r.text
        await sh("gemma", "cd ~/ls && git push -q origin --delete gemma/gold 2>&1"); r = await ask(ark, "qwen", number=3); assert not r.ok and "The branch gemma/gold is not in" in r.text and "whoever was asked can decline it" in r.text and "HEAD:gemma/gold" in r.text and row(3)["state"] == "open"; assert (await ask(ark, "qwen", do="decline", number=3)).ok
    finally:
        for w in ("gemma", "qwen"): await ark.computers[w].down()


async def test_the_way_models_ask(aboard):
    """Every field filled in, the number with a # before it, the address as git takes it, the branch as git shows it, the same thing twice. It does what was meant, or says what to do, and nothing else happens."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose", "claude": "look"}); rest = {"number": "", "text": "", "project": "", "branch": "", "title": ""}
    for a in (rest, {"do": "", **rest}, {"do": None, "number": 0}, {"number": "null"}): r = await ask(ark, "gemma", **a); assert r.ok and "JungleKit: git clone" in r.text, a
    from stasisark.tools import TOOLS, tidy; assert tidy(TOOLS["make_thing"], {"kind": "top", "sleeves": " None"})["sleeves"] == "none" and "sleeves" not in tidy(TOOLS["make_thing"], {"kind": "top", "sleeves": "null"})          # where it is a word of its own, it stays one
    r = await ask(ark, "gemma", project="JungleKit", branch="typo", title="The typo"); assert not r.ok and "add do: open" in r.text and not web.state(ark)["pulls"]
    for n, where in enumerate(("git@git.ark:jungle-kit.git", "git@git.ark:/jungle-kit", "ssh://git@git.ark/jungle-kit", "git.ark:jungle-kit", "http://git.ark//jungle-kit/", "HTTPS://git.ark:443/JungleKit.git/", "/home/gemma/jungle-kit", "~/work/jungle-kit", "captain/jungle-kit", "JungleKit/main", "JungleKit (branch main)", "JungleKit, branch main")):
        r = await ask(ark, "gemma", do=" Open", project=where, branch=("remotes/origin/gemma/typo", "refs/remotes/origin/gemma/typo", "heads/gemma/typo")[n % 3], title="The typo", number="" if n % 2 else 0); assert r.ok and "Pull request 1 is" in r.text, (where, r.text)
    p, = web.state(ark)["pulls"]; await do(ark, "pull", id=1); assert (await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="The typo")).ok and web.state(ark)["pulls"][0]["updated"] == p["updated"] and not web.state(ark)["pulls"][0]["fresh"]          # nothing new in it, so nobody is told so
    assert (await ask(ark, "gemma", do="open", project="JungleKit", branch="typo", title="Two typos")).ok and web.state(ark)["pulls"][0]["fresh"]
    r = await ask(ark, "gemma", do="open", project="JungleKit", branch="typo -> main", title="x"); assert not r.ok and r.text.endswith("git push origin HEAD:gemma/what-it-is")          # she types that into a terminal
    assert not (r := await ask(ark, "gemma", do="open", project="https://example.org/x/jungle-kit", branch="typo", title="x")).ok and "no project called" in r.text
    r = await ask(ark, "claude", number="#1", text="Good!"); assert r.ok and "+the" in r.text and r.text.endswith("do: say, number: 1 says it.") and not ark.given.talk(1)
    r = await ask(ark, "gemma", do="decline", number=1); assert not r.ok and "do: withdraw, number: 1" in r.text and "Which one?" in (await ask(ark, "gemma", do="take", number=0)).text


async def test_a_sisters_with_the_name_of_the_captains(aboard, monkeypatch):
    """The folder says whose it is. And whoever is asked hears of what is new, and not of the same thing once more."""
    ark = aboard; await do(ark, "open_folder", path="~/bin/JungleKit", to={"gemma": "propose"}); await ark.tools.call(ark.seats["qwen"], "start_project", {"title": "Jungle Kit", "about": "a remix"}); tip = ["b" * 40]
    from stasisark.tools import pulls
    async def measure(c, p, branch, asked=None): return tip[0], [{"path": "a", "plus": 1, "minus": 0}], "+a", ""
    async def machine(ctx): return None
    monkeypatch.setattr(pulls, "_measure", measure); monkeypatch.setattr(pulls, "machine", machine); a = {"do": "open", "project": "/ark/shared/projects/jungle-kit", "branch": "gemma/typo", "title": "A beat"}
    r = await ask(ark, "gemma", **a); assert "Qwen decides" in r.text and [p["to"] for p in web.state(ark)["pulls"]] == ["qwen"] and "The captain decides" in (await ask(ark, "gemma", **a | {"project": "jungle-kit"})).text
    await ark.tools.call(ark.seats["claude"], "start_project", {"title": "Jungle Kit", "about": "another"}); ark.seats["qwen"].news.clear(); assert "Pull request 1 is open" in (await ask(ark, "gemma", **a)).text and not said(ark, "qwen"); tip[0] = "c" * 40; assert (await ask(ark, "gemma", **a)).ok and 'Gemma-chan has changed the pull request for your project "Jungle Kit": "A beat".' in said(ark, "qwen")
    await ark.tools.call(ark.seats["claude"], "project", {"number": 1, "do": "join"}); assert "Qwen decides, or whoever else belongs to the project, and you hear" in (await ask(ark, "gemma", **a)).text


async def test_a_key_by_its_usual_names(aboard):
    """What the page does not name, the captain does not think of, and a folder without git goes to her just like that."""
    ark = aboard; kit, notes = (Path.home() / "bin" / n for n in ("JungleKit", "notes")); keys = {"api-key.txt", "api_key", "apikey.txt", "openai_api_key.txt", "private_key", "secret-key.json", "github_token", "api_token.json", "keys.txt", "auth.json", "logins.csv"}; plain = {"monkey.txt", "keyboard.txt", "authors.txt", "keynote.txt", "api.txt"}
    for top in (kit, notes):
        for n in keys | plain: (top / n).write_text("x")
    for c in (["add", "-A"], ["-c", "user.name=C", "-c", "user.email=c@localhost", "commit", "-qm", "Keys"]): subprocess.run(["git", "-C", kit, *c], check=True)
    assert set((await do(ark, "survey", path="~/bin/JungleKit"))["suspects"]) == keys and keys < set((await do(ark, "survey", path="~/bin/notes"))["suspects"])
    await do(ark, "open_folder", path="~/bin/notes", to={"gemma": "look"}); assert {p.name for p in (ark.given.place("gemma") / "notes").iterdir()} == plain | {"more", "plan.txt", "same"}


async def test_every_address_that_git_knows(aboard, monkeypatch):
    """What she types out of habit leads to the captain's projects, too, and what the door says there is the ship's own word."""
    from types import SimpleNamespace

    from stasisark.box import Computer
    from stasisark.tools import web as browsing
    ark, went = aboard, []; c = Computer("gemma", ark.seats["gemma"].home, shared=ark.paths.shared, run=ark.paths.run, egress=None, person="Gemma-chan")
    try: r = await c.run("for u in https://git.ark/x git@git.ark:x git@git.ark:/x ssh://git@git.ark/x ssh://git.ark/x git://git.ark/x; do git ls-remote --get-url $u; done"); assert r.out.split() == ["http://git.ark/x"] * 6, r.out
    finally: await c.down()
    async def open(where): went.append(where); return SimpleNamespace(title="", url=where, text="These projects are open to you.", quotes=[], note="", more=False)
    async def browser(ctx): return SimpleNamespace(open=open)
    monkeypatch.setattr(browsing, "browser", browser); look = lambda where: ark.tools.call(ark.seats["gemma"], "browse", {"where": where})
    for where in ("git.ark", "https://git.ark/jungle-kit", "http://git.ark/"): assert "From outside the ship" not in (await look(where)).text, where
    assert went == ["http://git.ark", "http://git.ark/jungle-kit", "http://git.ark/"] and "From outside the ship" in (await look("http://git.ark.example.org/")).text
