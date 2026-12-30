"""Moments that are kept, and the way back to them."""

import asyncio
import contextlib
import errno
import itertools
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest
from aboard import ship as sail

from stasisark import stasis, web
from stasisark.bus import Event
from stasisark.paths import Paths
from stasisark.stasis import DAY, NoWay, Stasis
from stasisark.store import Store


@pytest.fixture
def ship(tmp_path):
    """A small crew of two, a captain with something to lose, and a program."""
    paths = Paths(tmp_path / "data", tmp_path / "config").make(); (tmp_path / "captain").mkdir(); (tmp_path / "captain" / "taxes.txt").write_text("the captain's own")
    for who in ("gemma", "qwen"):
        h = paths.home(who); (h / "diary").mkdir(parents=True); (h / "me.md").write_text(f"I am {who}"); (h / "diary" / "2026-12-24.md").write_text(f"{who} was here"); (h / "whale" / "node_modules" / "left").mkdir(parents=True); (h / "whale" / "main.py").write_text("print('whale')")
        (h / "whale" / "node_modules" / "left" / "pad.js").write_text("x"); (h / ".cache").mkdir(); (h / ".cache" / "junk").write_text("junk")
    (paths.projects / "lamp").mkdir(); (paths.projects / "lamp" / "lamp.txt").write_text("it burns"); (paths.library / "README.txt").write_text("library")
    (paths.config / "ark.toml").write_text("port = 1"); (paths.config / "openrouter.key").write_text("sk-or-secret"); (paths.works / "3").mkdir(); (paths.works / "3" / "index.html").write_text("a page")
    st = Store(paths.db); st.set("seat:gemma", {"room": "lounge", "session": "s1", "kept": True, "news": ["a thing"]}); st.add_event(Event("say", "gemma", "lounge", {"text": "hello aloud"})); st.close()
    program = tmp_path / "program"; (program / "stasisark").mkdir(parents=True); (program / "ark").write_text("#!/bin/sh"); (program / "stasisark" / "words.py").write_text("old = 1"); (program / ".venv").mkdir(); (program / ".venv" / "python").write_text("venv")
    s = Stasis(paths, program); s.tmp, s._shares = tmp_path, True                 # wherever the tests run
    return s


async def call_(ark, verb: str, **a) -> str:
    try: await web.VERBS[verb](ark, **a); return ""
    except Exception as e: assert isinstance(e, (web.No, *web._kind())), type(e); return str(e)


def tree(p: Path) -> dict[str, str]: return {str(f.relative_to(p)): os.readlink(f) if f.is_symlink() else f.read_text() for f in sorted(p.rglob("*")) if f.is_symlink() or f.is_file()}


def test_a_moment_and_back(ship):
    p, home = ship.paths, ship.paths.home("gemma"); (p.config / "ark.toml").write_text('port = 1\n[endpoints.groq]\nkey_file = "groq.txt"\n'); (p.config / "groq.txt").write_text("sk-or-secret"); (p.config / "openrouter.key~").write_text("sk-or-secret")
    m = ship.keep("the first", "captain")
    assert set(m.parts) == {"ship", "program", "shared", "home/gemma", "home/qwen"}
    kept = tree(ship.where(m, "home/gemma"))
    assert kept["me.md"] == "I am gemma" and "whale/main.py" in kept and not any(".cache" in k for k in kept) and "library/README.txt" not in tree(ship.where(m, "shared")) and ".venv/python" not in tree(ship.where(m, "program"))
    assert [*tree(ship.where(m, "ship") / "settings")] == ["ark.toml"]
    folder = os.stat(home).st_ino
    subprocess.run(["rm", "-rf", home / "diary", home / "whale", home / "me.md"]); (home / "new.txt").write_text("made after that"); (p.projects / "lamp" / "lamp.txt").write_text("it is out")
    before = ship.back(m.name, "home/gemma")
    assert tree(home) == kept and os.stat(home).st_ino == folder                  # the same folder, because her running computer has it open
    assert (p.projects / "lamp" / "lamp.txt").read_text() == "it is out"            # nothing else went back
    assert tree(ship.where(before, "home/gemma"))["new.txt"] == "made after that"
    ship.back(m.name, "shared"); assert (p.projects / "lamp" / "lamp.txt").read_text() == "it burns" and (p.library / "README.txt").read_text() == "library"
    ship.back(before.name, "home/gemma"); assert "new.txt" in tree(home) and "me.md" not in tree(home)      # and that way back exists too


def test_nothing_new_is_nothing_kept(ship):
    first = ship.keep(); assert first and ship.keep() is None and len(ship.moments()) == 1
    (ship.paths.home("qwen") / "poem.txt").write_text("a poem"); second = ship.keep()
    assert second.parts["home/qwen"] == second.name and second.parts["home/gemma"] == first.name == second.parts["program"] and [m.name for m in ship.moments()] == [second.name, first.name]
    asked = ship.keep("just so", "captain"); assert asked and set(asked.parts.values()) - {asked.parts.pop("ship")} == {first.name, second.name}      # the captain asked, so there is one, and only the ship's memory is copied for it


def test_what_became_history_is_in_the_next_copy(ship):
    """It changes no number of memories, and nothing is told of it, so the ship has to look for it. Also in a memory from before there was such a thing: that is kept before the ship opens it."""
    st = Store(ship.paths.db); n = st.remember("gemma", "a pond"); st.db.execute("alter table memories drop column history"); st.close(); old = ship.keep(); assert "ship" in old.parts and ship.keep() is None
    Store(ship.paths.db).close(); ship.keep(); st = Store(ship.paths.db); st.update("memories", n, history=5.0); st.close(); m = ship.keep(); assert m.parts["ship"] == m.name and ship.keep() is None
    st = Store(ship.paths.db); st.update("memories", n, history=None); st.close(); assert ship.keep().parts["ship"] != m.name
    ship.back(m.name, "ship"); st = Store(ship.paths.db); assert st.row("select text, history from memories") == {"text": "a pond", "history": 5.0}; st.close()


def test_captains_star_survives_stasis_and_pre_column_snapshots(ship):
    """Pre-column databases snapshot cleanly before Store._grow() runs, and toggling Captain's star is captured and restored by Stasis."""
    st = Store(ship.paths.db)
    wid = st.insert("works", ts=1.0, who="gemma", title="Frog", kind="text", entry="a.txt", bytes=2)
    pid = st.insert("projects", slug="pond", title="Pond", about="", owner="gemma", status="open", created=1.0, updated=1.0)
    st.db.execute("alter table works drop column starred"); st.db.execute("alter table projects drop column starred"); st.close()
    old = ship.keep(); assert "ship" in old.parts and ship.keep() is None
    Store(ship.paths.db).close(); ship.keep()
    st = Store(ship.paths.db); st.update("works", wid, starred=12.5); st.close()
    m1 = ship.keep(); assert m1 and m1.parts["ship"] == m1.name and ship.keep() is None
    st = Store(ship.paths.db); st.update("works", wid, starred=None); st.update("projects", pid, starred=25.0); st.close()
    m2 = ship.keep(); assert m2 and m2.parts["ship"] == m2.name and ship.keep() is None
    ship.back(m1.name, "ship")
    st = Store(ship.paths.db); assert st.row("select starred from works where id=?", wid)["starred"] == 12.5 and st.row("select starred from projects where id=?", pid)["starred"] is None; st.close()
    ship.back(old.name, "ship")
    st = Store(ship.paths.db); assert st.row("select starred from works where id=?", wid)["starred"] is None and st.row("select starred from projects where id=?", pid)["starred"] is None; st.close()


def test_the_beginning_of_a_moment_and_its_rest(ship):
    m = ship.keep(parts=["ship", "program"]); whole = ship.keep(into=m)
    assert whole.name == m.name and set(whole.parts) == {"ship", "program", "shared", "home/gemma", "home/qwen"} and len(ship.moments()) == 1


def test_links_lead_nowhere(ship):
    home, secret = ship.paths.home("gemma"), ship.tmp / "captain"
    (home / "file").symlink_to(secret / "taxes.txt"); (home / "folder").symlink_to(secret); subprocess.run(["rm", "-rf", home / "whale"]); (home / "whale").symlink_to(secret); os.mkfifo(home / "pipe")
    m = ship.keep(); there = ship.where(m, "home/gemma")
    assert (there / "folder").is_symlink() and (there / "file").is_symlink() and not (there / "pipe").exists() and "the captain's own" not in [f.read_text() for f in there.rglob("*") if f.is_file() and not f.is_symlink()]
    (home / "whale").unlink(); (home / "whale").mkdir(); (home / "whale" / "main.py").write_text("again")
    with pytest.raises(OSError): ship.fetch(m, "home/gemma", "folder/taxes.txt")
    with pytest.raises(OSError): ship.fetch(m, "home/gemma", "../../../captain/taxes.txt")
    subprocess.run(["rm", "-rf", home / "whale"]); (home / "whale").symlink_to(secret)
    (home / "diary" / "x").write_text("x"); later = ship.keep(); (home / "diary" / "x").unlink(); subprocess.run(["rm", "-rf", home / "diary"]); (home / "diary").symlink_to(secret)
    with pytest.raises(OSError): ship.fetch(later, "home/gemma", "diary/x")                                       # her diary leads into the captain's folder now
    ship.forget("gemma", "folder/taxes.txt"); ship.back(m.name, "home/gemma"); ship.let_go(m.name)
    assert tree(secret) == {"taxes.txt": "the captain's own"}


def test_what_was_promised_at_bedtime(ship):
    st = Store(ship.paths.db)
    st.add_event(Event("say", "gemma", "cabin:gemma", {"text": "SECRET behind the door", "behind": True})); st.add_event(Event("state", "gemma", "cabin:gemma", {"state": "resting", "why": "SECRET tears", "behind": True})); st.add_event(Event("say", "gemma", "lounge", {"text": "aloud again"}))
    today = time.mktime((*time.localtime()[:3], 0, 0, 0, 0, 0, -1)); st.insert("slips", who=None, ts=today, kind="wish", text="UNSIGNED of today"); st.insert("slips", who=None, ts=today - DAY, kind="wish", text="unsigned of yesterday"); st.set("taste:gemma", {"sofa": 3})
    m = ship.keep(); st.close(); copy = ship.where(m, "ship") / "ark.db"; raw = copy.read_bytes()
    assert b"SECRET" not in raw and b"UNSIGNED" not in raw and b"unsigned of yesterday" in raw and b"hello aloud" in raw and b"sofa" not in raw and not list(copy.parent.glob("ark.db-*"))
    db = sqlite3.connect(copy); assert json.loads(db.execute("select value from state where key='seat:gemma'").fetchone()[0])["session"] is None and db.execute("select count(*) from lines where lines match 'secret'").fetchone()[0] == 0; db.close()


def test_the_ship_goes_back(ship):
    pictures = ship.paths.cache / "works"; pictures.mkdir(); (pictures / "3-small.jpg").write_text("the first"); m = ship.keep("a good day", "captain"); (pictures / "3-small.jpg").write_text("a newer one"); (pictures / "4-small.jpg").write_text("a later one"); st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "a day later"})); st.close(); (ship.paths.works / "4").mkdir(); (ship.paths.works / "4" / "index.html").write_text("a later work")
    now = ship.back(m.name, "ship"); st = Store(ship.paths.db); texts = [e.data["text"] for e in st.events(types=["say"])]; st.close()
    assert texts == ["hello aloud"] and not (ship.paths.works / "4").exists() and (ship.paths.works / "3").exists() and (ship.paths.config / "openrouter.key").read_text() == "sk-or-secret"
    assert tree(pictures) == {"3-small.jpg": "the first"}          # nobody makes them again unless one of them goes and looks at the work
    ship.back(now.name, "ship"); st = Store(ship.paths.db); assert len(st.events(types=["say"])) == 2 and (ship.paths.works / "4").exists() and tree(pictures) == {"3-small.jpg": "a newer one", "4-small.jpg": "a later one"}; st.close()


def test_what_the_way_back_does_not_undo(ship):
    """When the ship was off, and what everything has cost, is true whatever is taken back. The rest of now is kept, though nothing had changed that an hour's copy looks at."""
    now = time.time(); st = Store(ship.paths.db); st.set("gaps", [[1, 2]]); st.set("beat", now - 9000); st.set("settings", {"openrouter_daily_usd": 5}); st.spend("astra", "openrouter", usd=.2); st.close(); m = ship.keep()
    st = Store(ship.paths.db); st.set("setting", "new"); st.set("settings", {"openrouter_daily_usd": .1}); st.set("beat", now - 60); st.set("gaps", [[1, 2], [3, 4]]); st.spend("astra", "openrouter", usd=.7); st.close()
    true = lambda st: (st.get("beat"), st.get("gaps"), round(st.row("select usd from usage")["usd"], 2), st.get("settings")) == (now - 60, [[1, 2], [3, 4]], .9, {"openrouter_daily_usd": .1})
    until = ship.back(m.name, "ship"); st = Store(ship.paths.db); assert true(st) and st.get("setting") is None; st.close()
    ship.back(until.name, "ship"); st = Store(ship.paths.db); assert true(st) and st.get("setting") == "new"; st.close()


def test_what_went_out_into_the_world_is_not_forgotten(ship):
    """It is out there on whatever day we are, and gallery numbers and the Life Boat repo do not roll back."""
    st = Store(ship.paths.db); st.close(); m = ship.keep("a good day", "captain")
    now = lambda st: (st.get("lifeboat:out"), st.get("lifeboat:earlier"), st.get("lifeboat:ready"), st.get("works:last"))
    top = ship.paths.lifeboat; top.mkdir(); subprocess.run(["git", "init", "-q", "-b", "main", top], check=True); (top / "a.md").write_text("one")
    st = Store(ship.paths.db); st.set("lifeboat:out", {"commit": "c" * 40, "ts": 2}); st.set("lifeboat:earlier", [{"address": "https://example.org/a", "folders": ["art/one"]}]); st.set("lifeboat:ready", {"commit": "d" * 40}); st.set("works:last", 7); was = now(st); st.close(); lies = tree(top)
    until = ship.back(m.name, "ship"); st = Store(ship.paths.db); assert now(st) == was and tree(top) == lies, "what went out and gallery numbers stay monotonic"; st.close(); ship.back(until.name, "ship")


def test_what_waited_at_the_life_boat_then(ship):
    """What she has withdrawn since, or was declined, does not wait there again. The captain's own projects go back as they were."""
    st = Store(ship.paths.db); ids = [st.insert("pulls", ts=float(n), who=who, whom=whom, title=str(n), state="open") for n, (who, whom) in enumerate((("gemma", "seniors"), ("qwen", "seniors"), ("neon", "seniors"), ("gemma", "captain")), 1)]; st.close(); m = ship.keep("a good day", "captain")
    st = Store(ship.paths.db); [st.update("pulls", id, state=how, decided=by, updated=9.0) for id, how, by in zip(ids, ("withdrawn", "declined", "open", "declined"), ("gemma", "claude", None, "captain"))]; st.insert("pulls", ts=8.0, who="qwen", whom="seniors", title="later", state="declined"); st.close(); ship.back(m.name, "ship")
    st = Store(ship.paths.db); assert [(r["title"], r["state"], r["decided"]) for r in st.rows("select * from pulls order by id")] == [("1", "withdrawn", "gemma"), ("2", "declined", "claude"), ("3", "open", None), ("4", "open", None)]; st.close()


@pytest.mark.parametrize("shares", [True, False])
def test_the_cradles_on_the_way_back(ship, shares):
    """Where a copy costs nothing they go back with the ship. Elsewhere they are in no copy, and lie there as they are."""
    ship._shares = shares; one, two = (ship.paths.nursery / f"1/{n}/speak.py" for n in (1, 2)); one.parent.mkdir(parents=True); one.write_text("one"); m = ship.keep("a good day", "captain", ["ship"]); assert (ship.where(m, "ship") / "nursery/1/1/speak.py").is_file() is shares
    two.parent.mkdir(); two.write_text("two"); ship.back(m.name, "ship"); assert one.read_text() == "one" and two.is_file() is not shares


def test_a_slip_without_a_name_outlasts_the_way_back(ship):
    """It is in no copy on its first day, and nobody could be told that it is gone."""
    from stasisark import slips
    m = ship.keep("a good day", "captain"); st = Store(ship.paths.db); slips.put(st, None, "a swing"); slips.put(st, "gemma", "a pond"); st.close()
    now = ship.back(m.name, "ship"); st = Store(ship.paths.db); assert [r["text"] for r in st.rows("select text from slips")] == ["a swing"]; st.close()
    ship.back(now.name, "ship"); st = Store(ship.paths.db); assert sorted(r["text"] for r in st.rows("select text from slips")) == ["a pond", "a swing"]; st.close()
    assert not any(b"a swing" in p.read_bytes() for p in ship.folder.rglob("ark.db"))


def test_the_program_goes_back(ship):
    m = ship.keep("before an update"); (ship.program / "stasisark" / "words.py").write_text("new = 2"); (ship.program / "stasisark" / "extra.py").write_text("broken")
    ship.back(m.name, "program")
    assert tree(ship.program) == {"ark": "#!/bin/sh", "stasisark/words.py": "old = 1", ".venv/python": "venv"}


def test_what_goes_with_time(ship, monkeypatch):
    now, home = time.time(), ship.paths.home("gemma"); real = time.time
    def at(ago, text, **o): monkeypatch.setattr(time, "time", lambda: now - ago); (home / "n.txt").write_text(text); m = ship.keep(**o); monkeypatch.setattr(time, "time", real); return m.name
    old, mine = at(20 * DAY, "old"), at(19 * DAY, "mine", why="before the big thing", by="captain")
    noon = now - time.localtime(now).tm_hour * 3600 - 3 * DAY                                                    # three days ago, at midnight
    early, late = at(now - noon - 3600, "early"), at(now - noon - 7200, "late"); hours = [at(h * 3600, f"h{h}") for h in (5, 3, 1)]
    ship.thin(now); left = [m.name for m in ship.moments()]
    assert old not in left and mine in left and early not in left and late in left and all(h in left for h in hours)
    assert {p.name for p in (ship.folder / "home" / "gemma").iterdir()} == {mine, late, *hours}
    assert all(ship.where(m, part).is_dir() for m in ship.moments() for part in m.parts)


def test_a_day_stays_for_everybody(ship, monkeypatch):
    """A moment from before going back holds only what went back. It does not stand for the day of the others."""
    now = time.time(); then = now - time.localtime(now).tm_hour * 3600 - 3 * DAY; at = lambda h: monkeypatch.setattr(time, "time", lambda: then + h * 3600); story = ship.paths.home("qwen") / "story.txt"
    at(1); story.write_text("a whale"); m = ship.keep(); at(2); before = ship.back(m.name, "home/gemma"); at(25); story.unlink(); ship.keep(); ship.thin(now)
    assert {m.name, before.name} <= {x.name for x in ship.moments()} and [x.name for x, _ in ship.versions("home/qwen", "story.txt")] == [m.name]


def test_her_things(ship):
    home = ship.paths.home("gemma"); (home / "story.txt").write_text("once"); one = ship.keep(); (home / "story.txt").write_text("once upon a time"); two = ship.keep("x")
    assert [m.name for m, _ in ship.versions("home/gemma", "story.txt")] == [two.name, one.name] and ship.versions("home/gemma", "never") == []
    assert ship.fetch(one, "home/gemma", "story.txt") == f"story.{one.name}.txt" and (home / f"story.{one.name}.txt").read_text() == "once" and (home / "story.txt").read_text() == "once upon a time"
    (home / "story.txt").unlink(); assert ship.fetch(two, "home/gemma", "story.txt") == "story.txt"
    subprocess.run(["rm", "-rf", home / "whale"]); assert ship.fetch(two, "home/gemma", "whale") == "whale" and (home / "whale" / "node_modules" / "left" / "pad.js").exists()
    assert ship.forget("gemma", "story.txt") == 2 and ship.versions("home/gemma", "story.txt") == [] and ship.forget("gemma", "story.txt") == 0
    with pytest.raises(NoWay): ship.forget("gemma", "./")
    (home / "n.txt").write_text("n"); m = ship.keep(); ship.forget("gemma", "n.txt"); again = ship.keep(); assert ship.where(again, "home/gemma") != ship.where(m, "home/gemma") and ship.versions("home/gemma", "n.txt") and ship.keep() is None          # it still lies in her home, so it is kept again
    assert ship.versions("home/qwen", "me.md")


def test_her_diary_is_in_the_drawer(ship):
    """A sister is typing on her computer just when a moment is kept."""
    home, drawer = ship.paths.home("gemma"), ship.paths.data / "drawer" / "gemma"; drawer.mkdir(parents=True); os.rename(home / "diary", drawer / "diary")
    m = ship.keep(); assert tree(ship.where(m, "home/gemma"))["diary/2026-12-24.md"] == "gemma was here"
    with pytest.raises(NoWay): ship.back(m.name, "home/gemma")


def test_her_diary_was_in_the_drawer_for_a_moment(ship, monkeypatch):
    """A sister began to type while the copy was on its way through her files, and was done before it came to the drawer."""
    home, drawer, real, typed = ship.paths.home("gemma"), ship.paths.data / "drawer" / "gemma", stasis._Walk.copy, []
    def copy(walk, root, to, share):
        if root != home or typed: return real(walk, root, to, share)
        typed.append(1); drawer.mkdir(parents=True); os.rename(home / "diary", drawer / "diary"); real(walk, root, to, share); os.rename(drawer / "diary", home / "diary"); drawer.rmdir()
    monkeypatch.setattr(stasis._Walk, "copy", copy); assert tree(ship.where(ship.keep(), "home/gemma"))["diary/2026-12-24.md"] == "gemma was here" and typed


def test_what_nobody_may_write_to(ship):
    """Go keeps its modules in folders without a right to write, and a copy of them has to come and go all the same."""
    go = ship.paths.home("gemma") / "go"; (go / "pkg").mkdir(parents=True); (go / "pkg" / "m.go").write_text("package m"); (go / "pkg" / "m.go").chmod(0o444); (go / "pkg").chmod(0o555); go.chmod(0o555)
    try:
        m = ship.keep(); (ship.paths.home("gemma") / "me.md").write_text("changed"); ship.back(m.name, "home/gemma")
        assert (ship.paths.home("gemma") / "go" / "pkg" / "m.go").read_text() == "package m" and not list(ship.paths.home("gemma").parent.glob(".home.*"))
        last = ship.keep("for the captain").name; ship.thin(time.time() + 30 * DAY); assert {p.name for p in (ship.folder / "home" / "gemma").glob("*")} == {ship.moment(last).parts["home/gemma"]}
    finally: subprocess.run(["chmod", "-R", "u+w", ship.tmp])


def test_sweeping_leads_nowhere_and_ends(ship):
    """Folders that nobody may open, far too many of them inside each other, and a link that leads out."""
    top = ship.tmp / "old"; (top / "locked" / "in").mkdir(parents=True); (top / "locked" / "in" / "a.txt").write_text("a"); (top / "locked").chmod(0); outside = ship.tmp / "captain"; outside.chmod(0o755); (top / "way").symlink_to(outside)
    fd = os.open(top, os.O_RDONLY)
    for _ in range(1300): os.mkdir("d", 0o555 | 0o200, dir_fd=fd); sub = os.open("d", os.O_RDONLY, dir_fd=fd); os.close(fd); fd = sub
    os.close(fd); stasis.sweep(top); assert not top.exists() and (outside / "taxes.txt").exists() and outside.stat().st_mode & 0o777 == 0o755
    link = ship.tmp / "link"; link.symlink_to(outside); stasis.sweep(link); stasis.sweep(ship.tmp / "nothing"); assert not link.is_symlink() and (outside / "taxes.txt").exists()


def test_something_that_will_not_move_stays_where_it_is(ship, monkeypatch):
    """A folder in her home that cannot be moved must not empty her home, nor bar the way back for the rest."""
    home, move = ship.paths.home("gemma"), os.rename; (home / "frozen").mkdir(); (home / "frozen" / "x.txt").write_text("then"); m = ship.keep()
    (home / "frozen" / "x.txt").write_text("now"); (home / "me.md").write_text("changed"); (home / "new.txt").write_text("new")
    def stuck(a, b, **at):
        if a == "frozen" and at["src_dir_fd"] and os.readlink(f"/proc/self/fd/{at['src_dir_fd']}") == str(home): raise OSError(30, "Read-only file system", a)
        return move(a, b, **at)
    monkeypatch.setattr(os, "rename", stuck); now = ship.back(m.name, "home/gemma"); there = tree(home)
    assert there["me.md"] == "I am gemma" and there["frozen/x.txt"] == "now" and there[f"frozen.{m.name}/x.txt"] == "then" and "new.txt" not in there and tree(ship.where(now, "home/gemma"))["new.txt"] == "new" and not list(home.parent.glob(".home.*"))


def test_if_it_does_not_work_all_lies_as_before(ship, monkeypatch):
    home, move, n = ship.paths.home("gemma"), os.rename, []; m = ship.keep(); (home / "me.md").write_text("changed"); (home / "new.txt").write_text("new"); before = tree(home)
    for way, when in (("src_dir_fd", 1), ("src_dir_fd", 4), ("dst_dir_fd", 1), ("dst_dir_fd", 2), ("dst_dir_fd", 3)):          # on the way out, and on the way in
        def full(a, b, **at):
            if at and os.readlink(f"/proc/self/fd/{at[way]}") == str(home): n.append(a)
            if len(n) == when: n.append(""); raise OSError(28, "No space left on device", a)
            return move(a, b, **at)
        n.clear(); monkeypatch.setattr(os, "rename", full)
        with pytest.raises(NoWay, match="the disk is full"): ship.back(m.name, "home/gemma")
        monkeypatch.setattr(os, "rename", move); assert tree(home) == before and not list(home.parent.glob(".home.*")), (way, when)
    ship.back(m.name, "home/gemma"); assert tree(home)["me.md"] == "I am gemma"


def test_half_of_it_does_not_come_back(ship, monkeypatch):
    """The disk is full. Half a folder would pass for the whole one, and in the next moment it would be the last there is."""
    home = ship.paths.home("gemma"); m = ship.keep(); subprocess.run(["rm", "-rf", home / "whale", home / "me.md"]); clone, n = stasis._clone, []
    def full(*a):
        clone(*a); n.append(a)
        if len(n) > 1: raise OSError(28, "No space left on device")
    monkeypatch.setattr(stasis, "_clone", full)
    for what in ("whale", "me.md"):
        with pytest.raises(OSError): ship.fetch(m, "home/gemma", what)
        assert not (home / what).exists(), what


def test_the_ship_went_off_in_the_middle(ship):
    """Half a copy goes, and what had been moved out of her home comes back into it."""
    home = ship.paths.home("gemma"); aside, work = home.parent / ".home.going", home.parent / ".home.coming"; aside.mkdir(); work.mkdir(); (work / "half.txt").write_text("half"); (home.parent / ".home.gone.1").mkdir(); (home.parent / ".home.gone.1" / "old.txt").write_text("old")
    os.rename(home / "diary", aside / "diary"); os.rename(home / "me.md", aside / "me.md"); (home / "me.md").write_text("an older one"); draft = ship.folder / "home" / "gemma" / ".2026-12-01_00-00.part"; draft.mkdir(parents=True); (draft / "x").write_text("x")
    m = ship.keep(); there = tree(home); assert there["diary/2026-12-24.md"] == "gemma was here" and there["me.md"] == "an older one" and there["me.before.md"] == "I am gemma" and "half.txt" not in there and not list(home.parent.glob(".home.*")) and not draft.exists()
    assert tree(ship.where(m, "home/gemma")) == {k: v for k, v in there.items() if ".cache" not in k}


def test_a_long_name_does_not_bar_the_way(ship):
    """A name has 255 bytes at most, and a title in Japanese soon needs them all."""
    home, long = ship.paths.home("gemma"), "鯨" * 83 + ".txt"; (home / long).write_text("then"); m = ship.keep(); aside = home.parent / ".home.going"; aside.mkdir(); (aside / long).write_text("now")          # cut off just after that one had gone out
    ship.keep(); assert sorted(p.read_text() for p in home.glob("鯨*")) == ["now", "then"] and not aside.exists()
    (home / long).write_text("longer than it was"); (home / long).chmod(0); ship.back(m.name, "home/gemma"); assert (home / long).read_text() == "then" and [p.stat().st_size for p in home.glob("鯨*") if p.name != long] == [18]


def test_what_was_written_in_the_last_seconds_stays(ship, monkeypatch):
    """After the copy and before her files go back somebody may still write something."""
    home, keep = ship.paths.home("gemma"), ship._keep; m = ship.keep(); (home / "me.md").write_text("changed")
    def then_she_writes(*a): now = keep(*a); (home / "me.md").write_text("and changed once more"); (home / "whale" / "b.py").write_text("just now"); return now
    monkeypatch.setattr(ship, "_keep", then_she_writes); now = ship.back(m.name, "home/gemma"); there = tree(home); assert there["me.md"] == "I am gemma" and there[f"me.{now.name}.md"] == "and changed once more" and there["whale/b.py"] == "just now"


def test_a_word_from_one_of_them_does_not_hide_the_others_work(ship):
    (ship.paths.projects / "CACHEDIR.TAG").write_text("Signature: 8a477f597d28d172789f06886806bc55"); (ship.paths.home("gemma") / "whale" / "CACHEDIR.TAG").write_text("x"); m = ship.keep()
    assert tree(ship.where(m, "shared"))["projects/lamp/lamp.txt"] == "it burns" and not (ship.where(m, "home/gemma") / "whale").exists()          # in her own home it is hers to say, and no empty folder says that it had been empty


def test_what_says_it_is_a_cache_is_not_lost_on_the_way_back(ship):
    """A word from one of them, on the shared shelf or in a piece of the gallery: nothing stays out because of it, neither of the copy nor of the way back."""
    p, piece = ship.paths.projects, ship.paths.works / "3"; (p / "CACHEDIR.TAG").write_text(""); (piece / "CACHEDIR.TAG").write_text("")
    m = ship.keep(); assert (ship.where(m, "ship") / "works" / "3" / "index.html").exists() and (ship.where(m, "shared") / "projects" / "lamp" / "lamp.txt").exists()
    (p / "lamp" / "lamp.txt").write_text("it is out"); (piece / "index.html").write_text("scribbled over"); ship.back(m.name, "shared", "ship")
    assert (p / "lamp" / "lamp.txt").read_text() == "it burns" and (piece / "index.html").read_text() == "a page"


def test_a_moment_that_cannot_be_read_keeps_its_copy(ship, monkeypatch):
    """Somebody had a hand in its file, or the disk has a bad hour. The ship goes on, and when it is put right again, all of it is still there."""
    real, minutes = time.time, itertools.count(); monkeypatch.setattr(time, "time", lambda: real() + 60 * next(minutes)); home = ship.paths.home("gemma")
    old = ship.keep(); (home / "novel.txt").write_text("forty chapters"); one = ship.keep(); m = ship.keep("mine", "captain"); f = ship.folder / "moments" / f"{m.name}.json"; good = json.loads(f.read_text()); (home / "novel.txt").unlink()
    ship.let_go(old.name); ship.let_go(one.name); assert m.parts["home/gemma"] == one.name and ship.where(m, "home/gemma").is_dir()          # its copy bears another name than it does itself
    for i, odd in enumerate(({"ts": None}, {"ts": "soon"}, {"ts": float("nan")}, {"ts": 1e300}, {"parts": None}, {"parts": {"home/gemma": None}}, {"marks": None}, {"why": None}, {"by": 7}, {"name": "../x"})):
        f.write_text(json.dumps(good | odd)); (home / "n.txt").write_text(str(i)); assert ship.keep() and ship.versions("home/gemma", "n.txt"), odd
        ship.thin(time.time() + 3 * DAY); assert m.name not in [x.name for x in ship.moments()], odd
    f.write_text("{"); ship.thin(time.time() + 30 * DAY); assert (ship.folder / "home" / "gemma" / one.name / "novel.txt").exists()
    f.write_text(json.dumps(good)); ship.back(m.name, "home/gemma"); assert (home / "novel.txt").read_text() == "forty chapters"


def test_a_name_is_not_given_twice(ship, monkeypatch):
    """Kept, let go and kept again in the same minute: the copy that another moment needs is not written over."""
    monkeypatch.setattr(stasis, "when", lambda ts: "2026-12-24_10-00"); home = ship.paths.home("gemma"); one = ship.keep("one", "captain"); two = ship.keep("two", "captain"); assert two.parts["home/gemma"] == one.name
    ship.let_go(one.name); (home / "me.md").write_text("somebody else"); three = ship.keep("three", "captain"); assert three.name not in (one.name, two.name) and (ship.where(two, "home/gemma") / "me.md").read_text() == "I am gemma"


def test_a_home_that_lets_nobody_in(ship):
    """One of them has locked the door of her home itself. The others are kept all the same, and so is hers as soon as it can be."""
    home = ship.paths.home("gemma"); one = ship.keep(); home.chmod(0)
    try: (ship.paths.home("qwen") / "new.txt").write_text("new"); m = ship.keep("by hand", "captain"); assert (ship.where(m, "home/qwen") / "new.txt").exists() and m.parts["home/gemma"]
    finally: home.chmod(0o700)


def test_one_of_them_alone_does_not_bar_the_way(ship):
    """A moment that cannot be read is left out, and the others are there."""
    m = ship.keep()
    for i, bad in enumerate(('{"name": "x", "ts": null}', '{"name": "NAME", "ts": "soon", "parts": {}}', '{"name": "NAME", "ts": 5, "parts": null}', '{"name": "NAME", "ts": NaN, "parts": {}}', '{"name": "NAME", "ts": 5, "parts": {"shared": "../../.."}}', "[]", "7", "", '{"name": "NAME", "ts": 5, "parts": {"shared": 3}}')):
        name = f"2026-12-01_00-{i:02}"; (ship.folder / "moments" / f"{name}.json").write_text(bad.replace("NAME", name))
    assert [x.name for x in ship.moments()] == [m.name]; (ship.paths.home("gemma") / "me.md").write_text("changed"); again = ship.keep(); ship.thin(); ship.back(m.name, "home/gemma"); assert again and ship.versions("home/gemma", "me.md")


def test_a_damaged_memory_does_not_bar_the_way(ship):
    m = ship.keep(); db = ship.paths.db; good = db.read_bytes()
    for bad in (b"not a database at all" * 400, good[:4096] + os.urandom(len(good) - 4096), b""):
        for end in ("-wal", "-shm"): Path(f"{db}{end}").unlink(missing_ok=True)
        (new := ship.paths.works / "4").mkdir(exist_ok=True); (new / "index.html").write_text("hung since then"); db.write_bytes(bad); ship.back(m.name, "ship", "home/gemma"); assert (ship.damaged / "ark.db").read_bytes() == bad and (ship.damaged / "works" / "4" / "index.html").read_text() == "hung since then" and not new.exists()
        st = Store(db); assert [e.data["text"] for e in st.events(types=["say"])] == ["hello aloud"]; st.close()
    (ship.paths.home("gemma") / "me.md").write_text("changed"); ship.back(m.name, "ship"); assert ship.damaged is None and len(list(ship.paths.data.glob("damaged-*"))) == 3
    db.unlink(); (ship.paths.works / "5").mkdir(); ship.back(m.name, "ship"); assert (ship.damaged / "works" / "5").is_dir() and db.is_file()          # and when it is gone altogether


def test_a_full_disk_is_no_damage(ship, monkeypatch):
    """Whatever does not work, her memory lies where it lay, and not aside where nobody looks for it."""
    m = ship.keep(); db = ship.paths.db; lies = lambda: [p.name for p in ship.paths.data.iterdir() if "db" in p.name or "damaged" in p.name]
    def full(*a): e = sqlite3.OperationalError("disk I/O error"); e.sqlite_errorcode = sqlite3.SQLITE_IOERR_SHMSIZE; raise e
    with monkeypatch.context() as p:
        p.setattr(Stasis, "_book", full)
        with pytest.raises(NoWay, match="the disk is full"): ship.back(m.name, "ship")
    assert lies() == ["ark.db"]; bad = b"not a database at all" * 400; db.write_bytes(bad); one, real, times = stasis.one, stasis._book_to, []
    for only in (None, "ark.db"):          # no room for the works that are put aside with it, and none for the older memory
        def small(a, name, *r):
            if only in (None, name): raise OSError(28, "No space left on device")
            return one(a, name, *r)
        monkeypatch.setattr(stasis, "one", small)
        with pytest.raises(NoWay, match="lies as it did.$"): ship.back(m.name, "ship")
        assert lies() == ["ark.db"] and db.read_bytes() == bad and ship.damaged is None and (ship.paths.works / "3" / "index.html").exists()
    def once(a, b): times.append(1); real(a, b) if len(times) == 1 else (_ for _ in ()).throw(OSError(28, "No space left on device"))
    monkeypatch.setattr(stasis, "_book_to", once)
    with pytest.raises(NoWay) as e: ship.back(m.name, "ship")
    assert str(ship.damaged) in str(e.value) and (ship.damaged / "ark.db").read_bytes() == bad          # not even that: then the sentence says where it is


@pytest.mark.parametrize("gone", [True, False])
def test_a_memory_that_is_gone_is_missed(ship, gone):
    """Everybody would wake up as a stranger, and the captain would hear nothing of it."""
    from stasisark.__main__ import _before_waking, cannot
    m = ship.keep(); ship.paths.db.unlink() if gone else ship.paths.db.write_bytes(b"")
    with pytest.raises(sqlite3.DatabaseError) as e: _before_waking(ship.paths)
    assert "ark stasis back MOMENT ship" in cannot(e.value, ship.paths); ship.back(m.name, "ship"); assert _before_waking(ship.paths)


def test_what_cannot_be_kept_does_not_stop_the_rest(ship, monkeypatch):
    """And the last copy there is of something stays, however old, until there is a newer one."""
    first, copy = ship.keep(), ship._copy; monkeypatch.setattr(ship, "_copy", lambda part, name: (_ for _ in ()).throw(sqlite3.DatabaseError("database disk image is malformed")) if part == "ship" else copy(part, name))
    st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "more"})); st.close(); (ship.paths.home("gemma") / "me.md").write_text("changed")
    with pytest.raises(sqlite3.DatabaseError): ship.keep()
    last = ship.moments()[0]; assert last.name != first.name and "ship" not in last.parts and last.parts["home/gemma"] == last.name
    ship.thin(time.time() + 30 * DAY); assert ship.moment(first.name).parts == {"ship": first.name} and ship.where(ship.moment(first.name), "ship").is_dir() and "me.md" in tree(ship.where(ship.moment(last.name), "home/gemma")) and not (ship.folder / "home" / "gemma" / first.name).exists()
    with pytest.raises(sqlite3.DatabaseError): ship.keep("by hand", "captain")


@pytest.mark.skipif(os.stat("/var/tmp").st_dev == os.stat("/dev/shm").st_dev or not os.access("/dev/shm", os.W_OK), reason="there is no second disk here")
def test_what_the_captain_moved_to_another_disk(ship):
    """A link where a folder was. The computers follow it, so the copies do, and so does the way back."""
    with tempfile.TemporaryDirectory(dir="/dev/shm") as a, tempfile.TemporaryDirectory(dir="/var/tmp") as b:
        far = Path(a if os.stat(a).st_dev != ship.paths.data.stat().st_dev else b); here = {"shared": ship.paths.shared, "gemma": ship.paths.data / "crew" / "gemma", "works": ship.paths.works}
        for n, p in here.items(): shutil.copytree(p, far / n, symlinks=True); shutil.rmtree(p); p.symlink_to(far / n)
        m = ship.keep(); assert {"shared", "home/gemma"} <= set(m.parts); (ship.paths.projects / "lamp" / "lamp.txt").unlink(); (ship.paths.home("gemma") / "me.md").write_text("another"); (ship.paths.works / "3" / "index.html").write_text("a newer page")
        ship.back(m.name, "ship", "shared", "home/gemma"); assert all(p.is_symlink() for p in here.values()) and not list(far.glob(".*")) and not list((far / "gemma").glob(".*"))
        assert (far / "shared" / "projects" / "lamp" / "lamp.txt").read_text() == "it burns" and (far / "gemma" / "home" / "me.md").read_text() == "I am gemma" and (far / "works" / "3" / "index.html").read_text() == "a page"


def test_without_room_nothing_moves(ship, monkeypatch):
    """Where a copy costs what it weighs. The memory of then beside the works of now would be neither."""
    m = ship.keep(); st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "after that"})); st.close(); ship._shares = False; monkeypatch.setattr(stasis.shutil, "disk_usage", lambda p: type("Disk", (), {"free": 9}))
    with pytest.raises(NoWay, match="the disk is full"): ship.back(m.name, "ship")
    st = Store(ship.paths.db); assert [e.data["text"] for e in st.events(types=["say"])] == ["hello aloud", "after that"]; st.close()


def test_so_many_files_that_once_a_day_has_to_do(ship, monkeypatch):
    monkeypatch.setattr(stasis, "MANY", 3); first = ship.keep(); home = ship.paths.home("gemma"); (home / "a.txt").write_text("a"); (ship.paths.projects / "b.txt").write_text("b")
    second = ship.keep(); assert second.parts["home/gemma"] == first.name and second.parts["shared"] == second.name and ship.keep() is None
    now = time.time(); monkeypatch.setattr(time, "time", lambda: now + DAY + 60); third = ship.keep(); assert third.parts["home/gemma"] == third.name and "a.txt" in tree(ship.where(third, "home/gemma"))


def test_without_settings_the_memory_is_kept_all_the_same(ship):
    m = ship.keep(); subprocess.run(["rm", "-rf", ship.paths.config]); st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "after that"})); st.close(); now = ship.back(m.name, "ship")
    with sqlite3.connect(ship.where(now, "ship") / "ark.db") as db: assert "after that" in str(db.execute("select data from events").fetchall())


def test_a_disk_that_cannot_share(ship, monkeypatch):
    ship._shares = False; monkeypatch.setattr(stasis, "BIG", 1000); (ship.paths.home("gemma") / "film.mp4").write_bytes(b"x" * 5000)
    kept = tree(ship.where(ship.keep(), "home/gemma")); assert "film.mp4" not in kept and "whale/main.py" in kept and not any("node_modules" in k for k in kept)


def test_what_is_in_no_copy_stays_on_the_way_back(ship, monkeypatch):
    """Nobody could bring it back afterwards. If something of that name lay there then, it lies beside it."""
    ship._shares = False; monkeypatch.setattr(stasis, "BIG", 1000); home = ship.paths.home("gemma"); m = ship.keep()
    (home / "films").mkdir(); (home / "films" / "whale.mp4").write_bytes(b"w" * 5000); (home / "films" / "list.txt").write_text("one film"); (home / "me.md").write_text("m" * 5000); (home / "whale" / "node_modules" / "mine.js").write_text("by hand")
    now = ship.back(m.name, "home/gemma"); there = tree(home); assert there["me.md"] == "I am gemma" and there[f"me.{now.name}.md"] == "m" * 5000 and there["films/whale.mp4"] == "w" * 5000 and "films/list.txt" not in there and there["whale/node_modules/mine.js"] == "by hand"
    ship.back(now.name, "home/gemma"); assert tree(home)["films/list.txt"] == "one film" and "films/whale.mp4" in tree(home) and not list(home.parent.glob(".home.*"))
    subprocess.run(["rm", "-rf", home]); ship.back(m.name, "home/gemma", "shared"); assert tree(home)["me.md"] == "I am gemma"          # and when there was nothing left to keep


def test_what_cannot_get_back_to_its_place_comes_home_all_the_same(ship):
    """A file lies now where its folder was, or the way is too long for `safe`. What is in no copy comes home beside, with all of its folder."""
    home = ship.paths.home("gemma"); (home / "poems").write_text("one page"); m = ship.keep(); (home / "poems").unlink(); (home / "poems" / "old").mkdir(parents=True); (home / "poems" / "spring.txt").write_text("spring")
    deep = home.joinpath("deep", *"d" * 45); deep.mkdir(parents=True); mine, gold = home / "poems" / "old" / "mine.txt", deep / "gold.txt"; mine.write_text("only for me"); gold.write_text("gold"); mine.chmod(0); gold.chmod(0)
    now = ship.back(m.name, "home/gemma"); beside = home / f"poems.{now.name}"
    assert (home / "poems").read_text() == "one page" and (beside / "old" / "mine.txt").stat().st_size == 11 and (beside / "spring.txt").read_text() == "spring" and gold.stat().st_size == 4 and not list(home.parent.glob(".home.*"))


def test_a_full_disk_keeps_nothing(ship, monkeypatch):
    monkeypatch.setattr(stasis.shutil, "disk_usage", lambda p: type("U", (), {"free": 1 << 30})()); assert ship.keep() is None and ship.keep("by hand", "captain")


def test_the_log_does_not_name_her_files(ship, monkeypatch):
    def full(a, name, *_): raise OSError(28, "No space left on device", name)
    (ship.paths.home("gemma") / ".bash_history").write_text("echo hello"); assert ".bash_history" not in tree(ship.where(ship.keep(), "home/gemma"))
    (ship.paths.home("gemma") / "to-nobody.txt").write_text("x"); monkeypatch.setattr(stasis, "one", full)
    with pytest.raises(OSError) as e: ship.keep()
    assert e.value.errno == 28 and ".txt" not in str(e.value) and ".md" not in str(e.value)


def test_a_full_disk_says_nothing_about_sharing(tmp_path, monkeypatch):
    """Nobody can tell while it is full. If that were kept, every copy would cost what it weighs until the ship starts again, and big files would be in none."""
    s = Stasis(Paths(tmp_path / "data", tmp_path / "config").make()); full = lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device"))
    with monkeypatch.context() as m: m.setattr(stasis.fcntl, "ioctl", full); assert s.shares is False
    monkeypatch.setattr(stasis.fcntl, "ioctl", lambda *a: 0); assert s.shares is True


def test_whether_the_disk_can_share_is_found_out(tmp_path):
    """Asked before anything was ever kept. What the answer is depends on the disk; that nothing stays behind does not."""
    s = Stasis(Paths(tmp_path / "data", tmp_path / "config").make()); assert s.shares in (True, False) and list(s.folder.iterdir()) == []


# ---- in the ship -------------------------------------------------------------------------------
@pytest.fixture
async def aboard(tmp_path, monkeypatch):
    async with sail(tmp_path, monkeypatch, only=("gemma", "qwen")) as ark: ark.stasis._shares = True; yield ark


@contextlib.contextmanager
def short(monkeypatch, no: int, how: str, what: str):
    """The computer has no more of something for a moment, just when this one is looked at."""
    one, open_, scandir = stasis.one, stasis._open, os.scandir; oh = lambda: OSError(no, os.strerror(no))
    class Entry:
        def __init__(self, e): self.e, self.name = e, e.name
        def stat(self, **k):
            if self.name == what: raise oh()
            return self.e.stat(**k)
    def file(a, name, *more):
        if name == what: raise oh()
        return one(a, name, *more)
    def folder(path, at=None):
        if path == what: raise oh()
        return open_(path, at)
    with monkeypatch.context() as m:
        if how == "file": m.setattr(stasis, "one", file)
        if how == "folder": m.setattr(stasis, "_open", folder)
        if how == "look": m.setattr(os, "scandir", lambda f: contextlib.nullcontext([Entry(e) for e in scandir(f)]) if isinstance(f, int) else scandir(f))
        yield


@pytest.mark.parametrize("no", [errno.EMFILE, errno.ENFILE, errno.ENOMEM, errno.ENOSPC])
@pytest.mark.parametrize("how, what", [("file", "main.py"), ("folder", "whale"), ("look", "me.md"), ("look", "whale")])
def test_a_shortage_is_no_gap(ship, monkeypatch, no, how, what):
    """Too many open files, say. A copy without that file or that folder would pass for a whole one, and after two weeks it would be the only one. So there is none this time, and the one before it stays the latest."""
    home = ship.paths.home("gemma"); first = ship.keep(); (home / "whale" / "new.py").write_text("new")
    with short(monkeypatch, no, how, what), pytest.raises(OSError): ship.keep()
    assert not list(ship.folder.rglob("*.part")) and [m.name for m in ship.moments() if "home/gemma" in m.parts and m.parts["home/gemma"] != first.name] == []
    m = ship.keep(); there = tree(ship.where(m, "home/gemma")); assert {"me.md", "whale/main.py", "whale/new.py", "whale/node_modules/left/pad.js"} <= there.keys()


def test_what_goes_away_meanwhile_or_is_locked_does_not_hold_up_the_rest(ship, monkeypatch):
    for no in (errno.ENOENT, errno.EACCES):
        (ship.paths.home("gemma") / "new.txt").write_text(str(no))
        with short(monkeypatch, no, "file", "me.md"): m = ship.keep()
        assert "whale/main.py" in (there := tree(ship.where(m, "home/gemma"))) and "me.md" not in there


def test_the_disk_has_it_before_it_has_its_name(ship, monkeypatch):
    """Where nothing is shared, some file systems write down the name of a file long before what is in it. A power cut in between would leave a copy full of empty files that looks like a whole one."""
    log, real, rename = [], stasis.settle, Path.rename; monkeypatch.setattr(stasis, "settle", lambda f: (log.append(("settle", str(f), (f / "me.md").exists())), real(f))[1]); monkeypatch.setattr(Path, "rename", lambda a, b: (log.append(("name", str(b), True)), rename(a, b))[1])
    first = ship.keep(); assert log and all(what == "name" for what, *_ in log); log.clear(); home = ship.paths.home("gemma")          # with shared data there is nothing to wait for
    ship._shares = False; (home / "new.txt").write_text("new"); m = ship.keep(); at = str(ship.folder / "home" / "gemma"); assert [x[:2] for x in log if x[1].startswith(at)] == [("settle", at), ("name", f"{at}/{m.name}")]; log.clear()
    (home / "me.md").unlink(); ship.back(first.name, "home/gemma"); assert (home / "me.md").read_text() == "I am gemma" and ("settle", str(home), True) == log[-1] and ("settle", str(ship.paths.data), False) in log          # and what has gone back lies there as well, before anybody hears that it does
    monkeypatch.setattr(stasis, "settle", lambda f: (_ for _ in ()).throw(OSError(errno.EIO, "Input/output error"))); (home / "more.txt").write_text("more"); had = sorted(p.name for p in (ship.folder / "home" / "gemma").iterdir())
    with pytest.raises(OSError): ship.keep()
    assert sorted(p.name for p in (ship.folder / "home" / "gemma").iterdir()) == had
    with pytest.raises(OSError): real(ship.paths.data / "nothing")


def test_somebody_has_deleted_the_chamber(ship):
    """By hand, while the ship sails. The bridge goes on asking how much room there is, and the next moment is the first one again."""
    ship.keep(); shutil.rmtree(ship.folder); assert ship.moments() == [] and ship.tight == (shutil.disk_usage(ship.paths.data).free < stasis.ROOM); m = ship.keep("again", "captain"); assert "me.md" in tree(ship.where(m, "home/gemma"))


def test_gone_from_every_copy_means_every_copy(ship, monkeypatch):
    """If one of them cannot be opened just then, she is not told that it is gone."""
    home = ship.paths.home("gemma"); (home / "LOVE").mkdir(); (home / "LOVE" / "a.txt").write_text("a"); one = ship.keep(); (home / "me.md").write_text("later"); two = ship.keep(); look = stasis.look
    def tired(root, rel):
        if root.name == one.name: raise OSError(errno.EMFILE, "Too many open files")
        return look(root, rel)
    with monkeypatch.context() as m:
        m.setattr(stasis, "look", tired)
        with pytest.raises(NoWay, match="^It may still lie in 1 copy, because not everything could be opened just now. Ask for it once more in a moment.$"): ship.forget("gemma", "LOVE")
    assert not (ship.where(two, "home/gemma") / "LOVE").exists() and (ship.where(one, "home/gemma") / "LOVE").exists() and all("home/gemma" not in m.marks for m in ship.moments())          # it still lies in her home, so the next copy is a new one
    with monkeypatch.context() as m:
        m.setattr(stasis, "_names", lambda f: [])          # it cannot be emptied
        with pytest.raises(NoWay, match="in 1 copy"): ship.forget("gemma", "LOVE")
    assert ship.forget("gemma", "LOVE") == 1 and ship.versions("home/gemma", "LOVE") == [] and ship.forget("gemma", "LOVE") == 0


async def settle(ark):
    while jobs := [t for t in ark.tasks if t.get_name() in ("stasis", "brake")]: await asyncio.gather(*jobs); await asyncio.sleep(0)          # one that is just done is still in the list, and has to get out of it


async def test_the_ship_keeps_moments_by_herself(aboard, monkeypatch):
    ark = aboard; gemma = ark.seats["gemma"]; (gemma.home / "story.txt").write_text("once")
    ark._still(); assert not ark.stasis.moments()                                                              # not before its time
    ark.next_moment = 0; ark._still(); await settle(ark); assert [set(m.parts) >= {"ship", "shared", "home/gemma"} for m in ark.stasis.moments()] == [True]
    ark._still(); await settle(ark); assert len(ark.stasis.moments()) == 1 and ark.next_moment > time.time() + 3000


async def test_half_a_copy_does_not_stay(aboard, monkeypatch):
    def full(a, name, *_): raise OSError(28, "No space left on device")
    ark = aboard; (ark.seats["qwen"].home / "a.txt").write_text("a"); monkeypatch.setattr(stasis, "one", full); ark._keep(None)
    assert not ark.stasis.moments() and not [p for p in ark.stasis.folder.glob("*/**/*") if p.is_file()]


async def test_the_captain_hears_when_nothing_is_kept_any_more(aboard, monkeypatch):
    ark, said = aboard, []; monkeypatch.setattr(ark.bus, "emit", lambda *a, **k: said.append(k["text"]))
    await ark._kept(None); assert not said
    def no(*a, **k): raise OSError(13, "Permission denied", "/crew/gemma/home/love-letter.txt")
    monkeypatch.setattr(ark.stasis, "keep", no); await ark._kept(None); await ark._kept(None); assert len(said) == 1 and "permission denied" in said[0] and "love" not in said[0]
    monkeypatch.undo(); monkeypatch.setattr(ark.bus, "emit", lambda *a, **k: said.append(k["text"])); await ark._kept(None); monkeypatch.setattr(stasis, "ROOM", 1 << 60); await ark._kept(None); await ark._kept(None); assert len(said) == 2 and "of room left" in said[1]
    monkeypatch.setattr(ark.stasis, "keep", no); r = await call_(ark, "keep_moment"); assert "permission denied" in r


async def test_she_gets_things_back_herself(aboard):
    ark, use = aboard, lambda who, **a: aboard.tools.call(ark.seats[who], "stasis", a); gemma = ark.seats["gemma"]
    (gemma.home / "story.txt").write_text("once"); (ark.paths.projects / "lamp").mkdir(parents=True); (ark.paths.projects / "lamp" / "a.txt").write_text("it burns")
    assert "Nothing of yours" in (await use("gemma")).text
    ark.stasis.keep(); name = ark.stasis.moments()[0].name; (gemma.home / "story.txt").unlink(); (ark.paths.projects / "lamp" / "a.txt").unlink()
    assert name in (await use("gemma")).text and name in (await use("gemma", path="~/story.txt")).text and "none of the copies" in (await use("gemma", path="never.txt")).text
    assert (await use("gemma", path="~/story.txt", moment="last")).text.startswith("~/story.txt is back") and (gemma.home / "story.txt").read_text() == "once"
    assert "lies beside it" in (await use("gemma", path="story.txt", moment=name)).text and (gemma.home / f"story.{name}.txt").exists()
    assert "is back" in (await use("qwen", path="/ark/shared/projects/lamp/a.txt", moment="last")).text and (ark.paths.projects / "lamp" / "a.txt").read_text() == "it burns"
    for path in ("/home/qwen/me.md", "~", "/etc/passwd", "~/../qwen/me.md", "/ark/shared"): assert not (await use("gemma", path=path)).ok, path
    assert not (await use("gemma", path="/ark/shared/projects/lamp", forget=True)).ok
    said = (await use("gemma", path="~/story.txt", forget=True)).text; assert "1 copy" in said and "still lies in your home" in said and "none of the copies" in (await use("gemma", path="~/story.txt")).text
    (gemma.home / "notes.md").write_text("a note"); assert "ship's own memory" in (await use("gemma", path="~/notes.md", forget=True)).text and "ship's own memory" not in said
    (gemma.home / "door").symlink_to("/etc"); r = await use("gemma", path="~/door/passwd", forget=True); assert "still lies" not in r.text                # nothing is said about what is outside
    gemma.strangers = 1; assert not (await use("gemma")).ok


async def test_an_older_diary_beside_her_diary_is_hers_as_well(aboard):
    """What came back beside the page of today goes into the drawer with it, and is on nobody's screen."""
    from stasisark import memory, terminal
    g = aboard.seats["gemma"]; (g.home / "diary").mkdir(); (g.home / "diary" / "2026-12-23.md").write_text("DIARYPAGE"); (g.home / "notes.md").write_text("NOTE"); aboard.stasis.keep()
    for path in ("~/diary", "~/notes.md", "~/notes.md"): r = await aboard.tools.call(g, "stasis", {"path": path, "moment": "last"}); assert "lies beside it" in r.text and memory.hers(at := r.text.split()[-1][:-1]) and memory.hers(f"cat {at[2:]}/2026-12-23.md") and terminal.PAGE.search(at)
    with memory.put_away(g): assert not [p for p in g.home.rglob("*") if p.is_file() and p.read_text() in ("DIARYPAGE", "NOTE")]
    assert len(list(g.home.glob("notes.*"))) == 3 and len(list(g.home.glob("diary*/*.md"))) == 2 and not memory.hers("cat ~/diaries/x.md ~/notes_on_whales/x.md")
    assert all(memory.HERS.fullmatch(n) for n in ("diary.before", "notes.before.2.md", "promises.again.md"))          # what lies there after a way back that was cut off


async def test_she_finds_the_way_with_the_usual_mistakes(aboard, monkeypatch):
    """She copies a moment as she read it, is in another folder with her shell, takes a moment that does not have it, or has lost everything and knows no name."""
    ark, now = aboard, time.time(); g, c = ark.seats["gemma"], ark.computers["gemma"]; use = lambda **a: ark.tools.call(g, "stasis", a); (g.home / "whale").mkdir(); (g.home / "whale" / "a.txt").write_text("a")
    with monkeypatch.context() as m: m.setattr(time, "time", lambda: now - 7200); ark.stasis.keep()
    (g.home / "story.txt").write_text("once"); ark.stasis.keep(); two, one = (m.name for m in ark.stasis.moments()); (g.home / "story.txt").unlink(); subprocess.run(["rm", "-rf", g.home / "whale"])
    said = (await use(path="~")).text; assert f"story.txt (last in {two})" in said and f"whale (last in {two})" in said and (await use(path="~/*")).text == said and "nothing is missing" in (await use(path="/ark/shared")).text
    for moment in ("yesterday", "2 hours ago", one): r = await use(path="~/story.txt", moment=moment); assert not r.ok and two in r.text and "a link" not in r.text and not (g.home / "story.txt").exists()
    c.cwd = "/tmp"; assert "~/whale/a.txt is there from" in (await use(path="whale/a.txt")).text and not (await use(path="story.txt", forget=True)).ok and not (await use(forget=True)).ok
    for moment in (f"{two} (just now)", f"{two[:10]} {two[11:13]}:{two[14:16]}"): assert (await use(path="story.txt", moment=moment)).ok and (g.home / "story.txt").read_text() == "once"; (g.home / "story.txt").unlink()
    g.home.chmod(0); assert f"story.txt (last in {two})" in (await use(path="~")).text          # `chmod 000 ~`: nobody got in any more, she no more than the ship


async def test_the_captain_puts_something_back(aboard):
    ark = aboard; v, gemma, qwen = web.VERBS, ark.seats["gemma"], ark.seats["qwen"]
    for s in (gemma, qwen): s.boarded = time.time()
    (gemma.home / "a.txt").write_text("a"); (ark.paths.shared / "s.txt").write_text("s"); name = (await v["keep_moment"](ark, "my own"))["name"]
    row = (await v["moments"](ark))[0]; assert row["mine"] and row["why"] == "my own" and "home/gemma" in row["new"]
    (gemma.home / "a.txt").unlink(); (ark.paths.shared / "s.txt").unlink()
    await v["put_back"](ark, name, "home/gemma"); assert (gemma.home / "a.txt").exists() and not (ark.paths.shared / "s.txt").exists() and "The captain has put the files on your computer back" in gemma.news[-1] and not qwen.news
    await v["put_back"](ark, name, "shared"); assert (ark.paths.shared / "s.txt").exists() and "/ark/shared" in qwen.news[-1]
    for part in ("ship", "program", "home/nobody"):
        with pytest.raises(web.No): await v["put_back"](ark, name, part)
    with pytest.raises(NoWay): await v["put_back"](ark, "1999", "shared")
    await v["let_go"](ark, name); assert name not in [m["name"] for m in await v["moments"](ark)]


async def test_a_disk_that_fills_up(aboard, monkeypatch):
    ark, said = aboard, []; ark.bus.listen(lambda ev: said.append(ev.data.get("text", "")) if ev.type == "ship" else None); free = [6 << 30]
    monkeypatch.setattr("stasisark.ark.shutil.disk_usage", lambda p: type("U", (), {"free": free[0]})()); c = ark.computers["gemma"]; await c.up()
    def beat(n): free[0] = n; ark._room()
    beat(6 << 30); assert not said
    beat(4 << 30); beat(4 << 30); assert len(said) == 1 and "nearly full" in said[0] and c.running
    beat(1900 << 20); await settle(ark); assert not c.running and "du -sh" in ark.seats["gemma"].news[-1] and not ark.seats["qwen"].news
    await c.up(); beat(1899 << 20); await settle(ark); assert c.running                                          # full, but it is not her who fills it


# ---- from the command line -----------------------------------------------------------------------
def run(ship, *args, ok=0):
    r = subprocess.run([sys.executable, "-P", "-m", "stasisark", *args], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(Path(stasis.__file__).parent.parent), "ARK_HOME": str(ship.paths.data), "ARK_CONFIG": str(ship.paths.config)}, timeout=30)
    assert r.returncode == ok, r.stdout + r.stderr; return r.stdout + r.stderr


def test_on_the_command_line(ship):
    (ship.paths.config / "ark.toml").write_text(""); st = Store(ship.paths.db); st.set("seat:gemma", {"boarded": 1.0, "news": []}); st.close(); said = run(ship, "stasis", "keep", "before", "the", "party"); name = said.split()[-1].rstrip(".")
    assert name in run(ship, "stasis") and "before the party" in run(ship, "stasis"); (ship.paths.home("gemma") / "me.md").unlink()
    st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "a day later"})); st.close()
    assert "gemma" in run(ship, "stasis", "back", name, "gemma").lower() and (ship.paths.home("gemma") / "me.md").exists()
    run(ship, "stasis", "back", name, "shared"); st = Store(ship.paths.db); assert [("your computer" in n, "/ark/shared" in n) for n in st.get("seat:gemma")["news"]] == [(True, False), (False, True)]; st.close()
    run(ship, "stasis", "back", name, "everything"); st = Store(ship.paths.db); assert [e.data["text"] for e in st.events(types=["say"])] == ["hello aloud"] and [("ship's memory back" in n, "`stasis`" in n) for n in st.get("seat:gemma")["news"]] == [(True, False), (False, True), (False, True)] and st.events(types=["ship"]); st.close()
    run(ship, "stasis", "back", name, ok=1); run(ship, "stasis", "back", "1999", "gemma", ok=1); run(ship, "stasis", "back", name, "nobody", ok=1); run(ship, "stasis", "dance", ok=1)


def test_the_way_back_that_nobody_could_be_told_of(ship, monkeypatch, capsys):
    """It is back, and that is said, even if the disk was too full for a line to those it is about."""
    from stasisark import __main__ as line
    monkeypatch.setenv("ARK_HOME", str(ship.paths.data)); monkeypatch.setenv("ARK_CONFIG", str(ship.paths.config)); m = ship.keep(); (ship.paths.home("gemma") / "me.md").unlink()
    monkeypatch.setattr(line, "went_back", lambda *a: (_ for _ in ()).throw(sqlite3.OperationalError("database or disk is full")))
    assert line.main(["stasis", "back", m.name, "gemma"]) == 1; said = capsys.readouterr(); assert "again:" in said.out and "nobody could be told of it, because the disk is full" in said.err and (ship.paths.home("gemma") / "me.md").exists()


def test_the_ship_went_off_while_a_sister_was_typing(ship):
    """Her diary lies in the drawer then. On the command line the ship is at rest, so nobody types any more, and the way back is free."""
    (ship.paths.config / "ark.toml").write_text(""); m = ship.keep(); home, there = ship.paths.home("gemma"), ship.paths.data / "drawer" / "gemma"; there.mkdir(parents=True); os.rename(home / "diary", there / "diary"); (there / "diary" / "today.md").write_text("today")
    run(ship, "stasis", "back", m.name, "gemma"); assert tree(home)["diary/2026-12-24.md"] == "gemma was here" and not there.exists() and tree(ship.where(ship.moments()[0], "home/gemma"))["diary/today.md"] == "today"


async def test_what_they_wake_up_with_after_the_way_back(tmp_path, monkeypatch):
    """The hours that are gone were not dark ones: the ship sailed, and nobody is told that nothing happened."""
    from stasisark.__main__ import main as command_line
    now = time.time(); monkeypatch.setenv("ARK_HOME", str(tmp_path / "data")); monkeypatch.setenv("ARK_CONFIG", str(tmp_path / "config"))
    async with sail(tmp_path, monkeypatch, only=("gemma",)) as ark:
        g = ark.seats["gemma"]; g.boarded = g.woke = now - 6 * 3600; g.slept = None; g.save(); ark.store.set("beat", now - 5 * 3600); monkeypatch.setattr(time, "time", lambda: now - 5 * 3600); m = ark.stasis.keep(); monkeypatch.undo()
    monkeypatch.setenv("ARK_HOME", str(tmp_path / "data")); monkeypatch.setenv("ARK_CONFIG", str(tmp_path / "config")); assert command_line(["stasis", "back", m.name, "ship"]) == 0
    async with sail(tmp_path, monkeypatch, only=("gemma",)) as ark:
        said = ark.seats["gemma"].waking_words(); assert "You went to sleep 5 hours ago." in said and "switched off for" not in said and "taken the ship's memory back" in ark.seats["gemma"].news[-1]


def test_the_way_back_when_nothing_else_works(ship, tmp_path, monkeypatch):
    """`./ark rescue` is plain sh, because the program that is here now may not even start."""
    here = tmp_path / "here"; (here / "stasisark").mkdir(parents=True); (here / "ark").write_text((Path(stasis.__file__).parent.parent / "ark").read_text()); (here / "ark").chmod(0o755); (here / "stasisark" / "words.py").write_text("good"); (here / "rehearsal").mkdir(); (here / "rehearsal" / "evening").write_text("kept"); ship.program = here
    m = ship.keep(); (here / "stasisark" / "words.py").write_text("this is not python ("); (here / "stasisark" / "new.py").write_text("bad"); sh = lambda *a: subprocess.run([here / "ark", "rescue", *a], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "ARK_HOME": str(ship.paths.data)})
    assert m.name in sh().stdout and sh().returncode == 1 and sh("1999").returncode == 1
    (no := tmp_path / "bin").mkdir(); (no / "cp").write_text("#!/bin/sh\nexit 1"); (no / "cp").chmod(0o755); before = tree(here); monkeypatch.setenv("PATH", f"{no}:{os.environ['PATH']}"); r = sh(m.name); assert r.returncode == 1 and "Nothing has changed" in r.stderr and tree(here) == before and not [*(ship.folder / "program").glob("*set-aside")]; monkeypatch.undo()          # a full disk: not half of each
    r = sh(m.name); assert r.returncode == 0, r.stderr
    assert (here / "stasisark" / "words.py").read_text() == "good" and not (here / "stasisark" / "new.py").exists() and (here / "rehearsal" / "evening").exists() and os.access(here / "ark", os.X_OK)
    aside = next((ship.folder / "program").glob("*set-aside")); assert (aside / "stasisark" / "new.py").read_text() == "bad"


def test_a_moment_that_was_begun_before_the_ship_woke(ship):
    """What the ship's memory was before a new program touched it is the point of the first half, so the second half leaves it alone."""
    begun = ship.keep(parts=["ship", "program"]); st = Store(ship.paths.db); st.add_event(Event("say", "gemma", "lounge", {"text": "after the start"})); st.close()
    m = ship.keep(into=begun); assert m.name == begun.name and len(ship.moments()) == 1 and {"ship", "shared", "home/gemma"} <= set(m.parts)
    with sqlite3.connect(ship.where(m, "ship") / "ark.db") as db: assert "after the start" not in str(db.execute("select data from events").fetchall())


def test_two_copies_do_not_tell_that_a_slip_came_between_them(ship):
    """Not even by a hole where it lay, or by their size."""
    st = Store(ship.paths.db); ship._copy("ship", "one"); st.insert("slips", ts=time.time(), who=None, kind="wish", text="a swing " * 700); ship._copy("ship", "two"); st.close()
    one, two = ((ship.folder / "ship" / n / "ark.db").read_bytes() for n in ("one", "two")); assert one == two and not list(ship.folder.rglob("raw.db*"))


def test_no_moment_tells_when_a_slip_came(ship):
    ship.keep(); a = ship.moments()[0]; st = Store(ship.paths.db); st.insert("slips", ts=time.time(), who=None, kind="wish", text="a swing"); st.close()
    assert ship.keep() is None and ship.moments()[0].marks == a.marks and "swing" not in "".join(p.read_text(errors="replace") for p in ship.folder.rglob("ark.db"))
