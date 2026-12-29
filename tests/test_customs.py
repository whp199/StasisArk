"""Customs: whose is it? Everything in here is invented, and whoever says something in it has never said it."""

import asyncio
import base64
import json
import os
import random
import re
import shutil
import time
import unicodedata
import zlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from afloat import PNG, aboard, boat, captain, desk, do, git, hang, heard, lies, needed, nods, out, pull, story, through, waits, why  # noqa: F401

from stasisark import customs, lifeboat, memory, mirror, slips, web
from stasisark.bus import Event
from stasisark.harbour import NotNow
from stasisark.harness import ToolEnd, ToolStart
from stasisark.known import git_name
from stasisark.store import SHUT_IN
from stasisark.tools import Image

pytestmark = needed
STARS = "Tonight I counted every star that I could see from the garden."
JPEG = b"\xff\xd8\xff\xe0" + bytes(range(256)) * 2


def it(text, blob="b", **more): return {"path": "stories/x/a.md", "kind": "text", "blob": blob, "old": "", "size": len(text or ""), "text": text, "odd": False, "named": [], "key": False, "holds": []} | more
def looks(ark): return {r["blob"]: json.loads(r["found"]) for r in ark.store.rows("select * from boat_looks")}


async def lays(ark, who, files, title, kind="art", **more):
    """She proposes what lies on her computer, and must be let through so far."""
    desk(ark, who, files); r = await boat(ark, who, do="propose", path="~/it", kind=kind, title=title, **more); assert r.ok, r.text; return int(re.search(r"Pull request (\d+)", r.text)[1])


async def opens(ark, name, files, to="gemma", with_git=True):
    """The captain opens something of theirs to somebody, to look at."""
    at = Path.home() / name; at.mkdir()
    for n, data in files.items(): f = at / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data if isinstance(data, bytes) else data.encode())
    for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-qm", "x")) if with_git else (): git(at, *args)
    return (await do(ark, "open_folder", path=f"~/{name}", to={to: "look"}))["id"]


# ---- where words are written down ---------------------------------------------------------------
def told(n): return " ".join(f"{w}{n}w" for w in "a lamp told the moon of a long way home tonight".split())          # eleven words that stand nowhere else, and five sevens in them


def everywhere(ark):
    """One sentence, or one for each field, in every place that customs.SAID knows, in the same order: whose it is, and which."""
    st, now, all = ark.store, time.time() - 900, []
    def put(who, n, write): all.append((who, [told(f"{len(all)}x{i}") for i in range(n)])); write(*all[-1][1])
    event = lambda type, who, **data: ark.store.add_event(Event(type, who, "lounge", data))
    put("gemma", 2, lambda a, b: st.insert("letters", ts=now, sender="gemma", recipient="qwen", subject=a, body=b))
    put("neon", 1, lambda a: event("say", "neon", text=a)); put("astra", 1, lambda a: event("say", "astra", text=a, behind=True)); put("glimmer", 1, lambda a: event("door", "glimmer", shut=True, sign=a)); put("qwen", 1, lambda a: event("gift", "qwen", note=a))
    put("claude", 2, lambda a, b: st.insert("diary", ts=now, who="claude", day="2027-01-02", summary=a, text=b)); put("gemma", 1, lambda a: st.insert("memories", ts=now, who="gemma", about="", text=a, source="seen", sure=1))
    put("neon", 1, lambda a: st.insert("promises", ts=now, who="neon", to_whom="astra", text=a)); put("astra", 3, lambda a, b, c: st.insert("wants", ts=now, who="astra", text=a, next=b, touched=now, how=c))
    put("qwen", 2, lambda a, b: st.insert("days", ts=now, who="qwen", name=a, about=b, month=1, day=2)); put("claude", 1, lambda a: st.insert("cards", ts=now, who="claude", text=a)); put("gemma", 1, lambda a: st.insert("candles", ts=now, who="gemma", text=a))
    put("neon", 4, lambda a, b, c, d: st.insert("feast", ts=now, year=2027, what="thanks", who="neon", data=json.dumps({"text": a, "words": b, "note": c, "clue": d})))
    put("astra", 3, lambda a, b, c: st.insert("guestbook", work=1, ts=now, who="astra", loved=a, change=b, crossed=c)); put("qwen", 1, lambda a: st.insert("works", ts=now, who="qwen", title="T", kind="page", entry="index.html", note=a))
    put("claude", 1, lambda a: st.insert("made", ts=now, who="claude", kind="cap", name="C", about=a, art="{}")); put("gemma", 1, lambda a: st.insert("notes", ts=now, who="gemma", text=a)); put("captain", 1, lambda a: st.insert("ideas", ts=now, who="captain", to_whom="", text=a))
    put("neon", 1, lambda a: st.insert("ideas", ts=now, who="captain", to_whom="", text="Short.", said=json.dumps({"neon": a})))
    put("astra", 1, lambda a: st.insert("shares", ts=now, who="astra", kind="page", title="T", comment=a, data="{}")); put("qwen", 1, lambda a: st.insert("shares", ts=now, who="qwen", kind="page", title="T", comment=a, data='{"behind": true}'))
    put("claude", 1, lambda a: st.insert("photos", ts=now, by_whom="claude", room="lounge", caption=a, who="[]", file="{}")); put("gemma", 2, lambda a, b: st.insert("albums", ts=now, who="gemma", title=a, about=b))
    put("neon", 1, lambda a: st.insert("albums", ts=now, who="gemma", title="T", pages=json.dumps([{"n": 1, "words": a, "by": "neon"}])))
    put("astra", 1, lambda a: st.insert("projects", slug="p", title="P", about=a, owner="astra", status="open", created=now, updated=now)); put("qwen", 1, lambda a: st.insert("project_log", project=1, ts=now, who="qwen", text=a))
    put("claude", 2, lambda a, b: st.insert("pulls", ts=now, updated=now, project=1, name="P", who="claude", whom="astra", title=a, text=b, branch="b", state="taken")); put("gemma", 1, lambda a: st.insert("pull_words", pull=1, ts=now, who="gemma", text=a))
    put("captain", 1, lambda a: st.insert("given", ts=now, updated=now, slug="z", name="Z", path="/nowhere/at/all", kind="folder", branch="", about=a, gone=now)); put("neon", 1, lambda a: st.insert("slips", ts=now, who="neon", kind="wish", text=a))
    put("captain", 1, lambda a: st.insert("slip_words", slip=1, ts=now, by_whom="captain", text=a)); return all


async def test_everywhere_where_words_are_written_down(aboard, monkeypatch):
    """Each place by itself, so that none of them can be lost without anybody noticing."""
    ark, all = aboard, everywhere(aboard); page = "\n".join(s for _, some in all for s in some); assert len(all) == len(customs.SAID)
    for i, (sql, how) in enumerate(customs.SAID):
        monkeypatch.setattr(customs, "SAID", ((sql, how),)); (theirs, marks, sure), (who, some) = await customs.compare(ark, [it(page)]), all[i]
        assert sure and [*theirs["b"]] == [who] and (theirs["b"][who] == how if how == SHUT_IN else theirs["b"][who].startswith(f"{how}: \"{some[0]}")), (sql, theirs)
        assert not marks.get("b") if how == SHUT_IN else len(marks["b"][who]) == 11 * len(some) - 6, (sql, marks)


async def test_words_of_somebody_elses(aboard):
    ark, st, now = aboard, aboard.store, time.time()
    st.insert("diary", ts=now - 900, who="gemma", day="2027-01-02", summary="A quiet day", text=STARS)
    st.insert("letters", ts=now - 800, sender="captain", recipient="qwen", subject="Hello", body="I am so glad that all of you are here with me.")
    ark.bus.emit("say", "neon", "lounge", text="The sea is only a very large and patient mirror, you know.")
    st.insert("diary", ts=now - 10, who="astra", day="2027-01-02", summary="", text="The captain wrote: I am so glad that all of you are here with me.")          # what she has only written down is not hers
    r = await story(ark, "qwen", "She said: tonight I counted every star that I could see. And I am so glad that all of you are here with me!\n\nThe sea is only a very large\nand patient mirror.")
    assert r.ok and waits(ark) == {"gemma", "captain", "neon"}, r.text
    assert "from your diary: \"tonight I counted every star that I could see" in why(ark, "gemma") and "from a letter of yours" in why(ark, "captain") and "something you said" in why(ark, "neon")
    assert "diary" not in r.text + heard(ark, "claude") + heard(ark, "neon") + (await pull(ark, "claude", do="look", number=1)).text
    asks, = web.state(ark)["boat"]["asks"]; assert asks["id"] == 1 and asks["by"] == "qwen" and "from a letter of yours" in asks["why"][0]
    for who in ("gemma", "neon"): await nods(ark, who)
    assert "waits for a yes from the captain" in (await pull(ark, "claude", do="look", number=1)).text and "anything against it" not in heard(ark, "claude")
    await captain(ark); assert not web.state(ark)["boat"]["asks"] and "anything against it" in heard(ark, "claude"); await through(ark, 1)


async def test_her_own_words(aboard):
    """Whoever proposes something of her own has said yes by that, and is told what it is. A program in a letter is nobody's sentence."""
    ark, st = aboard, aboard.store; st.insert("diary", ts=1.0, who="qwen", day="2027-01-02", summary="", text=STARS)
    st.insert("letters", ts=2.0, sender="gemma", recipient="qwen", subject="Code", body="Try this:\n```python\nfor i in range of ten print the number and the next one\n```\nfor (let i = 0; i < all; i++) { sum[i] = left[i] + right[i]; }")
    r = await story(ark, "qwen", "Tonight I counted every star that I could see.\nfor i in range of ten print the number and the next one\nfor (let i = 0; i < all; i++) { sum[i] = left[i] + right[i]; }"); assert r.ok and not waits(ark) and "Something of your own is in it as well" in r.text and "from your diary" in r.text
    st.insert("letters", ts=3.0, sender="gemma", recipient="qwen", subject="A poem", body="```\nthe old boat dreams of water\nand the water dreams of rain\n```\nAnd then this, and never closed:\n```js\nlet a = 1\nI would have liked to tell you all of this myself")
    assert (await story(ark, "qwen", "the old boat dreams of water and the water dreams of rain", "Two")).ok and waits(ark, 2) == {"gemma"}, "a fence is also what somebody puts around a poem"
    assert (await story(ark, "qwen", "I would have liked to tell you all of this myself", "Three")).ok and waits(ark, 3) == {"gemma"}, "nor does one that is never closed swallow the rest of a letter"


async def test_what_is_on_her_wall_and_in_her_diary(aboard):
    """That her piece is the same as her piece is no news to her, nor that her note stands in what the ship writes about it. But a line out of her diary she hears about, also if both of it is in one file."""
    ark = aboard; ark.store.insert("diary", ts=1.0, who="qwen", day="2027-01-02", summary="", text=STARS); note = "Look at it from far away, and then from very near."
    n = hang(ark, "qwen", "Stars", {"a.md": f"{STARS} And then I went back in and made a picture of all that I had seen."}, note=note, kind="text", entry="a.md"); m = hang(ark, "qwen", "Two; and three", {"b.md": "Nothing at all is in here that anybody has written down before."}, note=f"{note} {STARS}", kind="text", entry="b.md")
    k = hang(ark, "qwen", "Four; and five", {"c.md": "This one only says what is said on the wall as well, and nowhere else."}, note=note, kind="text", entry="c.md"); told = lambda r: r.text.partition("Something of your own is in it as well")[2]
    r = await boat(ark, "qwen", do="propose", number=n); assert r.ok and "a.md: " in told(r) and "from your diary: \"Tonight I counted" in told(r) and "README.md" not in told(r), r.text
    r = await boat(ark, "qwen", do="propose", number=m); assert r.ok and "b.md" not in told(r) and "README.md: " in told(r) and "card.json: " in told(r) and "from your diary: \"Tonight I counted" in told(r), r.text
    r = await boat(ark, "qwen", do="propose", number=k); assert r.ok and not told(r), r.text


POEM = ("cold is the road tonight", "the frog has lost its coat", "somebody left a lamp", "beside the empty boat")


@pytest.mark.parametrize("shape", [
    "\n".join(POEM), "<br>".join(POEM), "".join(f"<p class=\"line\">{l}</p>" for l in POEM), "".join(f"<tspan x=\"0\" dy=\"{n}em\">{l}</tspan>" for n, l in enumerate(POEM)), "".join(f"<span class=line>{l}</span>" for l in POEM), "<br>".join(f"<b>{l[0]}</b>{l[1:]}" for l in POEM), "const poem = \"" + "\\n".join(POEM) + "\";", "poem = [" + ", ".join(f"'{l}'" for l in POEM) + "]",
    "\n".join(f"_{l}_" for l in POEM), "\n".join(f"{n}. {l}" for n, l in enumerate(POEM, 1)), "&nbsp;".join(" ".join(POEM).split()), "<iframe srcdoc=\"" + "&lt;br&gt;".join(POEM) + "\"></iframe>", "".join(f"\\u{ord(c):04x}" for c in " ".join(POEM)), json.dumps({"cells": [{"source": [f"{l}\n" for l in POEM]}]}), json.dumps({"words": "\b".join(" ".join(POEM).split())}), json.dumps({"words": "\f".join(" ".join(POEM).split())})])
async def test_a_poem_in_all_its_shapes(aboard, shape):
    """However it stands on a page, somebody reads the same words."""
    ark = aboard; ark.store.insert("diary", ts=1.0, who="gemma", day="2027-01-02", summary="A poem", text="\n".join(POEM))
    theirs, _, _ = await customs.compare(ark, [it(f"<!doctype html><title>x</title>\n{shape}\n")]); assert "from your diary" in theirs["b"]["gemma"], shape


async def test_words_that_are_written_without_gaps(aboard):
    ark = aboard; ark.store.insert("letters", ts=1.0, sender="neon", recipient="qwen", subject="", body="今晚我在花园里数了所有的星星，月亮说它也想要一杯茶。")
    theirs, _, _ = await customs.compare(ark, [it("# 夜\n\n她说：我在花园里数了所有的星星。\n"), it("今晚的月亮很圆，我想喝茶。", "c")]); assert "我在花园里数了所有的星星" in theirs["b"]["neon"] and "c" not in theirs


async def test_a_page_of_her_diary_on_her_own_disk(aboard):
    """She writes with an editor as well, and the ship's book knows nothing of that. What she has only copied from somebody is not hers."""
    ark = aboard; g = ark.seats["gemma"]; at = g.home / "diary"; at.mkdir(exist_ok=True); (at / "2027-01-02.md").write_text(f"{STARS}\nNeon said that the sea is only a very large and patient mirror.\n")
    ark.store.insert("letters", ts=1.0, sender="neon", recipient="gemma", subject="", body="The sea is only a very large and patient mirror.")
    n = await lays(ark, "qwen", {"a.md": f"{STARS}\n\nThe sea is only a very large and patient mirror.\n"}, "Stars"); assert waits(ark, n) == {"gemma", "neon"} and "words from your diary or your notes: \"Tonight I counted" in why(ark, "gemma", n) and "patient mirror" not in why(ark, "gemma", n)
    assert "diary" not in heard(ark, "claude") + (await pull(ark, "claude", do="look", number=n)).text


async def test_what_could_not_be_looked_at_is_looked_at_again(aboard, monkeypatch):
    """Nobody writes down that something is nobody's if a page could not be read just then."""
    ark, files = aboard, {"a.md": "Nothing of anybody's stands in here, as far as anybody can say.\n"}
    with monkeypatch.context() as m: m.setattr(customs, "_written", lambda seat: ({}, False)); n = await lays(ark, "qwen", files, "One"); assert not waits(ark, n) and not looks(ark)
    await lays(ark, "qwen", files, "Two"); assert looks(ark)


# ---- files ----------------------------------------------------------------------------------------
async def test_who_was_first(aboard):
    ark = aboard; hang(ark, "gemma", "Old", {"index.html": "<p>old</p>", "tune.mid": PNG, "notes.txt": "A frog sat down beside the cold and empty road."}, ts=100.0); hang(ark, "qwen", "New", {"index.html": "<p>new</p>", "tune.mid": PNG}, ts=200.0)
    n = await lays(ark, "neon", {"tune.mid": PNG, "a.txt": "a frog sat down beside the cold and empty road"}, "Tune"); assert waits(ark, n) == {"gemma"} and "from your piece \"Old\"" in why(ark, "gemma", n) and "the same file as in your piece \"Old\"" in why(ark, "gemma", n), "that a second one has hung it up as well does not make it nobody's"
    r = await boat(ark, "qwen", do="propose", number=2); assert r.ok and waits(ark, 2) == {"gemma"}, "nor whoever proposes it by its number in the gallery"


async def test_a_library_is_nobodys(aboard):
    """What says of itself that everybody may have it, and hangs in the pieces of several people. As long as only one of them has it, it may be hers."""
    ark = aboard; lib = b"/*! small.js | MIT License | somebody out there */\n" + b"".join(b"function f%d(a, b) { return a + b * %d }\n" % (i, i) for i in range(60)); font = b"wOF2" + bytes(range(200))
    hang(ark, "gemma", "One", {"index.html": "<p>1</p>", "small.js": lib, "f.woff2": font}, ts=100.0); hang(ark, "astra", "Two", {"index.html": "<p>2</p>", "small.js": lib}, ts=200.0)
    n = await lays(ark, "neon", {"index.html": "<p>3</p>", "small.js": lib}, "Three"); assert not waits(ark, n)
    n = await lays(ark, "neon", {"index.html": "<p>4</p>", "f.woff2": font}, "Four"); assert waits(ark, n) == {"gemma"}


def page(name): return f"<!doctype html><html lang=en><meta charset=utf-8><title>{name}</title><style>html,body {{ margin: 0; height: 100%; overflow: hidden }}</style><script>" + "".join(f"const {name}_{i} = (x, y) => Math.sin(x * {i}) + {name}_{i}_last * y; " for i in range(20)) + "</script>"


@pytest.mark.parametrize("whose", ["gemma", "captain", "captain's folder"])
async def test_every_page_begins_alike(aboard, whose):
    """Beside a page of hers lies one that only begins like it. Sixty words in a row are counted for each of them, and not for all that comes with one request."""
    ark = aboard; files = {"index.html": page("moon")}; hang(ark, "gemma", "Moon", files) if whose == "gemma" else await opens(ark, "garden", files, with_git=whose == "captain")
    n = await lays(ark, "qwen", {"one.html": page("moon") + "<p>And a line of mine.</p>", "two.html": page("frog")}, "Two pages"); who = whose.partition("'")[0]; assert waits(ark, n) == {who} and "one.html: " in why(ark, who, n) and "two.html" not in why(ark, who, n), why(ark, who, n)


async def test_an_older_state_of_a_piece(aboard):
    """A newer one hangs there now, or none. What was there before is still hers, and was there first."""
    ark = aboard; poem = " ".join(POEM); id = hang(ark, "gemma", "Frog", {"index.html": "<p>2</p>", "same.png": PNG}, ts=900.0); ark.store.add_event(Event("work", "gemma", "gallery", {"id": id, "title": "Frog, the first one"})); ark.store.db.execute("update events set ts=100.0 where type='work'")
    was = ark.paths.works / f"{id}.1"; was.mkdir(); (was / "poem.md").write_text(poem); (was / "same.png").write_bytes(PNG); ark.store.insert("letters", ts=500.0, sender="qwen", recipient="neon", subject="Look", body=poem)
    n = await lays(ark, "qwen", {"poem.md": poem, "same.png": PNG}, "A frog of mine"); assert waits(ark, n) == {"gemma"} and why(ark, "gemma", n).count("an earlier piece of yours, \"Frog, the first one\"") == 2


async def test_what_lies_in_the_workshop(aboard):
    """Anybody can read a project there and take a copy. It still belongs to those who are in it."""
    ark = aboard; p = ark.store.insert("projects", slug="clock", title="A clock", about="", owner="gemma", status="open", created=1.0, updated=1.0); ark.store.insert("members", project=p, who="neon")
    at = ark.paths.projects / "clock"; (at / "node_modules/x").mkdir(parents=True); (at / "face.png").write_bytes(PNG); (at / "read.md").write_text(" ".join(POEM)); (at / "node_modules/x/lib.txt").write_text(STARS)
    n = await lays(ark, "qwen", {"face.png": PNG, "a.md": " ".join(POEM), "b.md": STARS}, "Time"); assert waits(ark, n) == {"gemma", "neon"} and all("your project \"A clock\"" in why(ark, w, n) for w in ("gemma", "neon")) and "b.md" not in why(ark, "gemma", n)
    id = hang(ark, "gemma", "The clock itself", {"index.html": "<p>tick</p>"}, project=p); r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and waits(ark, 2) == {"neon"} and "came out of the project \"A clock\", and you belong to it" in why(ark, "neon", 2)
    card = json.loads(git(ark.given.harbour.folder / "lifeboat.git", "show", f"{ark.given.pull_row(2)['tip']}:projects/the-clock-itself/card.json")); assert [m["id"] for m in card["makers"]] == ["gemma"], "who has made it is for them to say, not for the ship"


async def test_what_came_with_a_letter(aboard):
    ark = aboard; send = lambda who, inside, **more: (ark.paths.enclosed / str(id := ark.store.insert("letters", ts=5.0, sender=who, recipient="qwen", subject="", body="Look inside.", inside="[]", **more))).mkdir(parents=True) or [(ark.paths.enclosed / str(id) / n).write_bytes(d) for n, d in inside.items()]
    send("captain", {"map.jpg": JPEG, "journal.md": STARS.encode()}); send("gemma", {"heart.png": PNG}, secret=1)
    n = await lays(ark, "neon", {"map.jpg": JPEG}, "Map"); assert waits(ark, n) == {"captain"} and "the same file as in a letter of yours" in why(ark, "captain", n)
    n = await lays(ark, "neon", {"a.md": f"Somebody wrote: {STARS.lower()}"}, "Words"); assert waits(ark, n) == {"captain"} and "from a letter of yours: \"tonight i counted" in why(ark, "captain", n)
    desk(ark, "neon", {"heart.png": PNG}); r = await boat(ark, "neon", do="propose", path="~/it", kind="art", title="Heart"); assert not r.ok and "came without a name" in r.text and "Gemma" not in r.text and not heard(ark, "gemma")
    n = await lays(ark, "gemma", {"heart.png": PNG}, "Heart"); assert not waits(ark, n), "she knows whose it is"


async def test_what_is_packed_into_a_page(aboard):
    """A page that needs no other file carries its pictures along, and a notebook as well."""
    ark = aboard; hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG}); b = base64.b64encode(PNG).decode(); wrapped = "\\n".join(b[i:i + 76] for i in range(0, len(b), 76))
    for page in (f"<img src=\"data:image/png;base64,{b}\">", f"<style>i {{ background: url(data:image/png;base64,{b.replace('/', '%2F').replace('+', '%2B')}) }}</style>", '{"outputs": [{"data": {"image/png": "' + wrapped + '\\n"}}]}', "<iframe src=\"data:text/html;base64," + base64.b64encode(f"<img src='data:image/png;base64,{b}'>".encode()).decode() + "\">"):
        theirs = (await customs.compare(ark, (await cargo(ark, {"art/x/a.html": page.encode()}))))[0]; assert ["packed into it, the same file as in your piece \"Frog\""] == [t for x in theirs.values() for t in x.values()], page[:60]
    exif = b"\xff\xd8\xff\xe1" + b"Exif\0\0MM\0*" + b"\x88\x25\x00\x04\x00\x00\x00\x01" + b"Robin Harbottle" + bytes(80); n = await lays(ark, "qwen", {"a.html": f"<img src='data:image/jpeg;base64,{base64.b64encode(exif).decode()}'>", "b.html": f"<a href='data:application/zip;base64,{base64.b64encode(bytes([80, 75, 3, 4]) + os.urandom(900)).decode()}'>all of it</a>"}, "Postcard")
    said = why(ark, "captain", n); assert "a.html: there is something in it that leads to you: Robin Harbottle" in said and "a.html: there is something in it that says where it was taken" in said and "b.html: there is something packed into it that the ship cannot read" in said, said


async def cargo(ark, files):
    """What the harbour says about these files, if they were proposed."""
    h, b = ark.given.harbour, ark.given._berth(await ark.lifeboat.home()); lines = b"".join(f'M 100644 inline "{n}"\ndata {len(d)}\n'.encode() + d + b"\n" for n, d in files.items())
    at = (await h.write(b, b"commit refs/heads/gemma/x\nauthor G <g@stasis.ark> 1 +0000\ncommitter G <g@stasis.ark> 1 +0000\ndata 1\nx\nfrom " + (await h._ours(b)).encode() + b"\n" + lines + b"\ndone\n", "refs/heads/gemma/x"))["refs/heads/gemma/x"]
    return (await h.cargo(b, tip=at, names=await customs.captains(ark)))["files"]


async def test_a_photograph(aboard, monkeypatch):
    """What a picture shows the ship does not know. But this one it has made itself, and knows who is on it and in whose cabin."""
    ark, real = aboard, mirror.picture
    async def picture(ark, *a, **k): return Image(JPEG, "image/jpeg")
    monkeypatch.setattr(mirror, "picture", picture); n = ark.store.insert("photos", ts=5.0, by_whom="qwen", room="cabin:gemma", caption="Shh", who=json.dumps([{"id": "qwen"}, {"id": "neon"}]), file='{"shut": true}'); kept = {}
    async def write(path, data, **k): kept[path] = data
    monkeypatch.setattr("stasisark.tools.computer.machine", lambda ctx: _now(SimpleNamespace(write=write))); r = await ark.tools.call(ark.seats["qwen"], "album", {"number": n, "save_as": "~/shh.jpg"}); assert r.ok and kept == {"~/shh.jpg": JPEG}, r.text
    n = await lays(ark, "qwen", {"shh.jpg": JPEG}, "A moment"); assert waits(ark, n) == {"gemma", "neon"} and "shh.jpg: a photograph of your cabin" in why(ark, "gemma", n) and "shh.jpg: a photograph with you on it" in why(ark, "neon", n)


async def _now(x): return x


# ---- the captain's ------------------------------------------------------------------------------------
@pytest.mark.parametrize("with_git", [True, False])
async def test_out_of_a_project_of_the_captains(aboard, with_git):
    """The same foreign thing by every road: from her computer, and by the number of a piece that she has hung up with it."""
    ark = aboard; code = "".join(f"def step_{i}(lamp, moon):\n    return lamp.light(moon, {i}) or moon.wait(lamp)\n" for i in range(12)); id = await opens(ark, "garden", {"lamp.png": PNG, "journal.md": f"Monday\n\n{STARS}\n", "clock.py": code, "LICENSE": "Permission is hereby granted, free of charge, to any person obtaining a copy of this software\n"}, with_git=with_git)
    n = await lays(ark, "gemma", {"lamp.png": PNG}, "By path"); assert waits(ark, n) == {"captain"} and "lamp.png: a file out of your project garden" in why(ark, "captain", n)
    work = hang(ark, "gemma", "By number", {"index.html": "<img src=lamp.png>", "lamp.png": PNG}); r = await boat(ark, "gemma", do="propose", number=work); assert r.ok and waits(ark, 2) == {"captain"} and "lamp.png: a file out of your project garden" in why(ark, "captain", 2), "hanging it up does not make it hers"
    n = await lays(ark, "gemma", {"a.md": f"The captain wrote: {STARS.lower()}"}, "Words"); assert waits(ark, n) == {"captain"} and "from your project garden, journal.md: \"tonight i counted every star" in why(ark, "captain", n)
    n = await lays(ark, "gemma", {"mine.py": f"# mine\n{code}print(1)\n"}, "One more line"); assert waits(ark, n) == {"captain"} and "from your project garden, clock.py:" in why(ark, "captain", n)
    n = await lays(ark, "gemma", {"mine.py": "def step_0(lamp, moon):\n    return lamp.light(moon, 0)\n", "LICENSE": "Permission is hereby granted, free of charge, to any person obtaining a copy of this software\n\nFor mine.\n"}, "Little", license="LICENSE"); assert not waits(ark, n), "a few lines of a program look like those of any other, and a licence stands everywhere"
    await do(ark, "close_folder", id=id); ark.store.db.execute("delete from boat_looks"); n = await lays(ark, "qwen", {"lamp.png": PNG}, "After it was closed"); assert waits(ark, n) == {"captain"}, "it is theirs whether it is open or not"


async def test_what_the_captain_had_in_it_once(aboard):
    ark = aboard; await opens(ark, "garden", {"lamp.png": PNG, "a.txt": "a"}); at = Path.home() / "garden"; git(at, "rm", "-q", "lamp.png"); git(at, "commit", "-qm", "away with it"); await ark.given.harbour.fresh(ark.given._berth(next(g for g in ark.given._rows() if not g["own"])))
    n = await lays(ark, "gemma", {"lamp.png": PNG}, "Lamp"); assert waits(ark, n) == {"captain"}


async def test_a_project_that_cannot_be_asked(aboard, tmp_path, monkeypatch):
    """Then nothing goes in, and nobody writes down that it is nobody's."""
    ark = aboard; id = await opens(ark, "garden", {"lamp.png": PNG}); h = ark.given.harbour
    async def no(*a, **k): raise NotNow("It takes too long.")
    async def none(*a, **k): return None
    with monkeypatch.context() as m: m.setattr(h, "alike", no); desk(ark, "gemma", {"lamp.png": PNG, "a.md": STARS}); r = await boat(ark, "gemma", do="propose", path="~/it", kind="art", title="Lamp"); assert not r.ok and "cannot look just now into something that it has to compare this with" in r.text and not looks(ark)
    with monkeypatch.context() as m: m.setattr(h, "knows", none); n = await lays(ark, "gemma", {"lamp.png": PNG}, "Lamp"); assert waits(ark, n) == {"captain"}, "the ship's own copy knows it as well"
    shutil.rmtree(tmp_path / "captain" / "garden"); ark.store.db.execute("delete from boat_looks"); await do(ark, "close_folder", id=id); n = await lays(ark, "neon", {"lamp.png": PNG}, "Lost"); assert not waits(ark, n), "what is not there any more nobody can compare it with"


async def test_a_project_that_was_away(aboard, tmp_path, monkeypatch):
    """On a disk in a drawer, for example. When it is there again, what was compared without it is compared once more, and who had come first with something is not forgotten."""
    ark = aboard; id = await opens(ark, "garden", {"lamp.png": PNG}); await do(ark, "close_folder", id=id); at, away = tmp_path / "captain" / "garden", tmp_path / "drawer"; at.rename(away)
    n = await lays(ark, "gemma", {"lamp.png": PNG}, "Lamp"); assert not waits(ark, n); blob = git_name(PNG); was = ark.store.row("select * from boat_looks where blob=?", blob); assert json.loads(was["found"]) == {} and "gemma" in was["made"] and list(ark.store.get("lifeboat:away")) == [str(at)]
    n = await lays(ark, "qwen", {"lamp.png": PNG}, "And again"); assert not waits(ark, n), "it is still away, and Gemma has said yes to that very file by proposing it"
    away.rename(at); n = await lays(ark, "neon", {"lamp.png": PNG}, "There it is"); assert waits(ark, n) == {"captain"} and not ark.store.get("lifeboat:away"); now = ark.store.row("select * from boat_looks where blob=?", blob); assert json.loads(now["found"]) == {"captain": "a file out of your project garden"} and now["made"] == was["made"]


async def test_what_leads_to_the_captain(aboard):
    ark = aboard; place = b"\xff\xd8\xff\xe1" + b"Exif\0\0MM\0*" + b"\x88\x25\x00\x04\x00\x00\x00\x01" + bytes(80)
    r = await story(ark, "qwen", "Made for Harbottle, robin@example.org.\n", about_txt="it is sk-ant-api03-" + "a1B2" * 12, photo_jpg=place, weights_bin=b"\0\1\2\3" * 50, _gitignore="x\n"); assert r.ok, r.text
    said = why(ark, "captain"); assert waits(ark) == {"captain"} and all(x in said for x in ("leads to you: Harbottle and robin@example.org", "looks like a key", "says where it was taken", "cannot read what is in it")) and "gitignore" not in said, said
    with pytest.raises(NotNow, match="needs your own yes first"): await do(ark, "pull_do", id=1, do="take", tip=ark.given.pull_row(1)["tip"])
    await captain(ark); await do(ark, "pull_do", id=1, do="take", tip=ark.given.pull_row(1)["tip"]); assert lies(ark) == {"stories/a-story": "new"}


def test_too_much_at_once():
    files = lambda mb: [it(None, blob=n, path=f"art/x/{n}", kind="shut", size=mb << 20) for n in "ab"]; assert customs.look(files(101), {}, {}).never == ["Together that is 202 MB, and 200 is the most that goes in one step."] and not customs.look(files(99), {}, {}).never


def test_what_lies_there_already():
    """It only goes out under another licence. How large it is, and what the captain was warned of when it came, is no news."""
    f = customs.look([it("x", named=["Robin"], key=True, size=customs.MOST, stays=True), it("y", "c", path="stories/x/.hidden", stays=True), it("z", "d", path="stories/x/b.md", size=1)], {}, {}); assert not f.never and not f.needs and f.paths == {"stories/x/b.md"}


async def test_hidden_files(aboard):
    """From her computer they do not come along. With git they do, and then the captain hears of it."""
    ark = aboard; files = await cargo(ark, {"projects/x/.env": b"A=1\n", "projects/x/.github/workflows/go.yml": b"on: push\n", "projects/x/.gitignore": b"x\n", "projects/x/lamp/HEAD": b"ref: refs/heads/main\n"}); f = customs.look(files, {}, {})
    assert [(x["path"], x["kind"]) for x in files] == [("projects/x/.env", "text"), ("projects/x/.github/workflows/go.yml", "text"), ("projects/x/.gitignore", "text"), ("projects/x/lamp/HEAD", "text")]
    assert sorted(w.partition(":")[0] for w in f.needs["captain"]) == ["projects/x/.env", "projects/x/.env", "projects/x/.github/workflows/go.yml"] and all("a hidden file" in w or "looks like a key" in w for w in f.needs["captain"]), f.needs
    assert len(f.never) == 1 and "projects/x/lamp/HEAD needs another name" in f.never[0]


@pytest.mark.parametrize("text", ["by Zoë Harbottle", "by Zo\\u00eb Harbottle", "by Zo&euml; Harbottle", "by Zo&#235; Harbottle", unicodedata.normalize("NFD", "by Zoë Harbottle"), "by ZOË HARBOTTLE", "by <b>Zoë</b> <i>Harbottle</i>"])
async def test_a_name_however_it_is_written(aboard, monkeypatch, text):
    ark = aboard; monkeypatch.setattr(customs.pwd, "getpwuid", lambda n: SimpleNamespace(pw_name="z", pw_gecos="Zoë Harbottle")); (Path.home() / ".gitconfig").write_text("")
    x, = await cargo(ark, {"art/x/a.html": text.encode()}); assert any("zoë" in n.lower() for n in x["named"]), x["named"]


async def test_a_name_without_gaps_around_it(aboard, monkeypatch):
    for full, text in (("王小明", "送给王小明的生日贺卡"), ("田中", "これは田中のために"), ("김민준", "김민준에게")):
        ark = aboard; monkeypatch.setattr(customs.pwd, "getpwuid", lambda n: SimpleNamespace(pw_name="z", pw_gecos=full)); (Path.home() / ".gitconfig").write_text(""); x, = await cargo(ark, {"art/x/a.md": text.encode()}); assert x["named"] == [full]


async def test_how_git_knows_the_captain(aboard):
    """Also from a file that is only included, and by another name in one of their projects."""
    ark = aboard; (Path.home() / "who").write_text("[user]\n\tname = Robin Harbottle\n\temail = robin@example.org\n"); (Path.home() / ".gitconfig").write_text("[include]\n\tpath = ~/who\n"); await opens(ark, "garden", {"a": "a"})
    git(Path.home() / "garden", "config", "user.email", "work@example.com"); assert {"robin@example.org", "work@example.com", "Robin", "Harbottle", "harbottle77", str(Path.home())} <= set(await customs.captains(ark))
    assert "harbottle77" not in await customs.captains(ark, "https://github.com/harbottle77/LIFEBOAT"), "what stands in its address everybody can read there anyway"


def png(kind, words): z = zlib.compress(words); d = b"Comment\0" + (b"\0" + z if kind == b"zTXt" else b"\1\0\0\0" + z); return b"\x89PNG\r\n\x1a\n" + len(d).to_bytes(4) + kind + d + bytes(4)


@pytest.mark.parametrize("name, data, place, named", [
    ("a.mp4", b"\0\0\0\x18ftypmp42" + bytes(40) + b"\xa9xyz\0\x12\x15\xc7+48.8577+002.295/" + bytes(20), True, []), ("b.jpg", JPEG + b"<x:xmpmeta><exif:GPSLatitude>48,51.4N</exif:GPSLatitude></x:xmpmeta>", True, []), ("c.png", png(b"zTXt", b"made by Robin Harbottle"), False, ["Robin Harbottle"]),
    ("d.png", png(b"iTXt", b"<exif:GPSLatitude>48,51.4N</exif:GPSLatitude> Harbottle"), True, ["Harbottle"]), ("e.jpg", JPEG + "Robin Harbottle".encode("utf-16-le") + bytes(4), False, ["Robin Harbottle"]), ("f.jpg", JPEG, False, [])])
async def test_what_stands_in_a_picture(aboard, name, data, place, named):
    x, = await cargo(aboard, {f"art/x/{name}": data}); assert (x["kind"], x["place"], x["named"]) == ("seen", place, named)


async def test_more_than_can_be_compared(aboard, monkeypatch):
    """The captain hears that nobody has compared it, also if it is only packed into something."""
    ark = aboard; f = customs.look([it(None), it("<p>", "c", path="stories/x/b.html", holds=[{"kind": "text", "text": None, "size": 9, "blob": "d"}])], {}, {}); assert ["more text than the ship can compare" in w for w in f.needs["captain"]] == [True, True]
    long = {f"{n}.txt": f"{n} " * 1_300_000 for n in range(2)}; n = await lays(ark, "qwen", long | {"z.txt": STARS}, "Long"); assert waits(ark, n) == {"captain"} and git_name(STARS.encode()) in looks(ark) and len({git_name(t.encode()) for t in long.values()} & {*looks(ark)}) < 2, "and the ship does not write down that it is nobody's"


@pytest.mark.parametrize("name", ["frog.png", "NOTICE.png", "ofl.png", "sub/LICENSE.png"])
async def test_a_picture_is_no_licence(aboard, name):
    """The words of a licence are the same everywhere and nobody's. What only is called like one is known again."""
    ark = aboard; hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG}); n = await lays(ark, "qwen", {name: PNG}, "Mine"); assert waits(ark, n) == {"gemma"} and "the same file as in your piece \"Frog\"" in why(ark, "gemma", n)


# ---- without a name, behind a door, not aboard any more ----------------------------------------------
async def test_what_came_without_a_name(aboard):
    ark = aboard; ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="A valentine", body="You are the lantern in every garden I walk through.", secret=1)
    r = await story(ark, "qwen", "You are the lantern in every garden I walk through."); assert not r.ok and "came without a name" in r.text and "Gemma" not in r.text and not heard(ark, "gemma") and not ark.given.harbour._going
    assert not [b for b in await ark.given.harbour.branches(ark.given._berth(ark.lifeboat.row()))], "nothing is left of what was refused"
    r = await story(ark, "gemma", "You are the lantern in every garden I walk through."); assert r.ok and not waits(ark); await through(ark, 1)
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok          # and at the way out it is still hers to say
    id = hang(ark, "gemma", "Lantern", {"poem.txt": "For somebody. You are the lantern in every garden I walk through."}, kind="text", entry="poem.txt")
    r = await boat(ark, "qwen", do="propose", number=id); assert r.ok and "without a name" not in r.text and "still" not in r.text and waits(ark, 2) == {"gemma"}, "what she has hung up under her own name is no secret any more, so she is asked like about everything of hers"


@pytest.mark.parametrize("how", ["the words", "the same file"])
async def test_somebody_else_has_hung_it_up(aboard, how):
    """What Gemma has sent without her name Qwen hangs up, out of a project of both. That is not her name under it, so nobody hears that it leads to her."""
    ark = aboard; text = "You are the lantern in every garden I walk through, and I never told anybody."; p = ark.store.insert("projects", slug="lamp", title="A lamp", about="", owner="qwen", status="open", created=1.0, updated=1.0); ark.store.insert("members", project=p, who="gemma"); n = ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="A valentine", body=text, secret=1, inside="[]")
    if how == "the same file": f = ark.paths.enclosed / str(n); f.mkdir(parents=True); (f / "lamp.png").write_bytes(PNG)
    hang(ark, "qwen", "Lantern", {"index.html": f"<p>{text}</p>" if how == "the words" else "<p>A lamp.</p>", "lamp.png": PNG}, project=p); desk(ark, "neon", {"story.md": text} if how == "the words" else {"story.md": "Something of mine.", "lamp.png": PNG}); r = await boat(ark, "neon", do="propose", path="~/it", kind="story", title="Mine")
    assert not r.ok and "came without a name" in r.text and "Gemma" not in r.text and not heard(ark, "gemma"), r.text


async def test_a_slip_without_a_name_tells_nobody_whose_it_is(aboard):
    ark = aboard; slips.put(ark.store, None, "I wish there were a swing under the oldest tree in the garden.")
    r = await story(ark, "gemma", "She had a wish: I wish there were a swing under the oldest tree in the garden."); assert r.ok and "without a name" not in r.text and not waits(ark), r.text
    assert not [x for x in ark.store.rows("select found, '' w from boat_looks union all select why, what from boat_asks") if "swing" in x["found"] or "suggestion" in x["found"] or '"?"' in x["found"]], "nor is it written down anywhere"
    said = {"b": {"?": "from the suggestion box: \"a swing\""}}; never = lambda *makers, alone=True: customs.look([it("x")], {"stories/x": customs.Piece("One", [*makers])}, said, alone=alone).never
    assert not never("gemma") and not never("captain", "gemma") and "without a name" in never("captain")[0] and not never("captain", alone=False), "but the captain reads the box, and hears it about something of their own"


async def test_what_was_said_behind_a_shut_door(aboard):
    """She is asked about it like about everything of hers. And in the evening the ship forgets where it had it from, as it forgets the words themselves."""
    ark = aboard; ark.store.add_event(Event("say", "gemma", "cabin:gemma", {"text": "I am a little afraid of the big wave in the picture.", "behind": True}))
    r = await story(ark, "qwen", "Gemma said: I am a little afraid of the big wave in the picture."); assert r.ok and waits(ark) == {"gemma"} and why(ark, "gemma").endswith("something you said behind a shut door") and "shut door" in heard(ark, "gemma")
    kept = lambda: str(ark.store.rows("select found, null w, marks m from boat_looks union all select why, who, '' from boat_asks union all select value, key, '' from state")) + "\n" + heard(ark, "gemma"); assert "shut door" in kept() and "big wave" not in kept()
    await boat(ark, "gemma", do="no", number=1); assert not [r for r in ark.store.rows("select what from boat_said where who='gemma'") if r["what"][0] == "~"], "not even marks are kept of that"
    ark.store.db.execute("delete from boat_said"); ark.store.db.execute("update boat_asks set said=null where who='gemma'"); ark.store.db.execute("update pulls set state='open'"); ark.seats["gemma"].forget(); assert "shut door" not in kept() and why(ark, "gemma").endswith("something of yours") and waits(ark) == {"gemma"}, "but the question still stands"


async def test_who_is_not_aboard_any_more(aboard):
    ark = aboard; id = hang(ark, "glimmer", "Twins", {"index.html": "<p>two</p>"}); r = await boat(ark, "qwen", do="propose", number=id); assert r.ok and waits(ark) == {"captain"} and why(ark, "captain") == "\"Twins\" belongs to glimmer, who is not aboard any more, so it is yours to say."
    ark.store.insert("diary", ts=5.0, who="glimmer", day="2026-12-01", summary="", text="We counted all the stars twice and got two different numbers.")
    await story(ark, "neon", "We counted all the stars twice and got two different numbers."); assert why(ark, "captain", 2) == "Something in stories/a-story/story.md belongs to glimmer, who is not aboard any more, so it is yours to say.", "her diary stays hers"


async def test_what_her_page_says_about_it_is_so(aboard):
    """What the ship compares, and what it does not know."""
    ark = aboard; page = " ".join(memory.persona(ark, ark.seats["gemma"]).split()); assert "What is told in other words, what a picture shows or what a song says it does not know" in page
    assert "looks after the Life Boat" in memory.persona(ark, ark.seats["claude"]) and "looks after the Life Boat" not in page
    line = "The moon came down the ladder and asked for a cup of tea."; ark.store.insert("diary", ts=5.0, who="gemma", day="2026-12-01", summary="", text=line); hang(ark, "gemma", "Moon", {"index.html": "<p>moon</p>", "moon.png": PNG})
    for files, asked in (({"a.txt": line}, True), ({"moon.png": PNG}, True), ({"a.txt": "Tea, said the moon, when it had climbed down to us."}, False), ({"moon.png": PNG[:-1]}, False), ({"a.txt": "asked for a cup of tea"}, False)): n = await lays(ark, "neon", files, f"Piece {ark.store.row('select count(*) n from pulls')['n']}"); assert (waits(ark, n) == {"gemma"}) == asked, files


# ---- who was first, and who does not want to be named ------------------------------------------------
def says(ark, how, who, text, ts):
    """She says it in one of the ways in which something is said aboard."""
    st = ark.store
    if how == "diary": st.insert("diary", ts=ts, who=who, day="2027-01-02", summary="", text=text)
    if how == "wish": st.insert("wants", ts=ts, who=who, text=text, next="", touched=ts)
    if how in ("letter", "unsigned"): st.insert("letters", ts=ts, sender=who, recipient="astra", subject="", body=text, secret=int(how == "unsigned"))
    if how == "aloud": st.add_event(Event("say", who, "lounge", {"text": text})); st.db.execute("update events set ts=? where id=(select max(id) from events)", (ts,))
    if how == "slip": slips.put(st, None, text)


@pytest.mark.parametrize("ways", [("diary", "unsigned"), ("unsigned", "diary"), ("wish", "unsigned"), ("letter", "unsigned"), ("diary", "slip"), ("letter", "slip"), ("aloud", "unsigned"), ("aloud", "slip")])
async def test_to_ask_her_would_tell_on_her(aboard, ways):
    """Neon has written the same with her name and without it. If only she can know the one with the name, a question to her would say who has written the other. What everybody has heard from her is no secret."""
    ark, now = aboard, time.time(); [says(ark, how, "neon", STARS, now - 900 + n) for n, how in enumerate(ways)]
    desk(ark, "qwen", {"a.md": f"Somebody wrote: {STARS}"}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A night")
    if ways[0] == "aloud": assert r.ok and waits(ark) == {"neon"} and why(ark, "neon").count("something you said") == 1, r.text
    else: assert not r.ok and "came without a name" in r.text and "Tonight I counted every star" in r.text and "Neon" not in r.text and not heard(ark, "neon"), r.text


async def test_a_picture_that_she_has_sent_twice(aboard):
    """To Astra with her name, and a day later to Qwen without it."""
    ark = aboard; letter = lambda ts, to, secret: (ark.paths.enclosed / str(ark.store.insert("letters", ts=ts, sender="neon", recipient=to, subject="", body="For you.", secret=secret, inside="[]")))
    for f in (letter(5.0, "astra", 0), letter(9.0, "qwen", 1)): f.mkdir(parents=True); (f / "heart.png").write_bytes(PNG)
    desk(ark, "qwen", {"heart.png": PNG}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="art", title="Heart"); assert not r.ok and "came without a name" in r.text and "Neon" not in r.text and not heard(ark, "neon")


async def test_the_captain_types_what_stands_on_a_slip(aboard):
    """They read the box, and could try out whose it is with the line about a piece of somebody else's."""
    ark = aboard; line = "I would like to learn how to bake the bread that everybody here talks about."; says(ark, "wish", "gemma", line, time.time() - 9e4); says(ark, "slip", "gemma", line, 0); id = hang(ark, "neon", "A lamp", {"index.html": "<p>lamp</p>"})
    with pytest.raises(NotNow, match="came without a name") as e: await do(ark, "boat_propose", work=id, kind="art", title="A lamp", about=line)
    assert "Gemma" not in str(e.value) and not heard(ark, "gemma")


async def test_whoever_proposed_it_first(aboard):
    """It has never hung anywhere, and stood only on her own disk and in the boat. The ship keeps by whom it came, for the file and for its words, and also after she has taken it out."""
    ark = aboard; await story(ark, "gemma", STARS + " And then I went in.", "Stars"); await through(ark, 1); assert (await boat(ark, "gemma", do="take_out", piece="stories/stars")).ok
    r = await story(ark, "qwen", STARS + " And then I went in.", "Stars"); assert r.ok and waits(ark, 2) == {"gemma"} and "the same file as in \"Stars\", which you had proposed for the Life Boat" in why(ark, "gemma", 2)
    r = await story(ark, "qwen", f"She wrote: {STARS}", "Something else"); assert waits(ark, 3) == {"gemma"} and "from \"Stars\", which you had proposed for the Life Boat: \"Tonight I counted" in why(ark, "gemma", 3), why(ark, "gemma", 3)
    r = await story(ark, "gemma", STARS + " And then I went in.", "Mine"); assert r.ok and "which you had proposed" not in r.text, "to her that is no news"


# ---- in other clothes ----------------------------------------------------------------------------------
async def test_a_photograph_inside_of_something(aboard):
    """In a page that needs no other file, in the sheet that says how it looks, or in a notebook."""
    ark = aboard; b = base64.b64encode(JPEG).decode(); ark.lifeboat.photographed(JPEG, {"by_whom": "qwen", "room": "cabin:gemma", "who": json.dumps([{"id": "qwen"}, {"id": "neon"}]), "file": "{}"})
    for n, files in enumerate(({"index.html": f"<img src='data:image/jpeg;base64,{b}'>"}, {"index.html": "<link rel=stylesheet href=a.css>", "a.css": f"body {{ background: url(data:image/jpeg;base64,{b}) }}"}, {"a.ipynb": json.dumps({"cells": [{"outputs": [{"data": {"image/jpeg": b}}]}]})})):
        id = await lays(ark, "qwen", files, f"Evening {n}"); assert waits(ark, id) == {"gemma", "neon"} and "packed into it, a photograph of your cabin" in why(ark, "gemma", id), files


CUP = "In the morning there was a second cup on the table and neither of us had put it there."


@pytest.mark.parametrize("name, text", [("a.csv", f'1,frog,"{CUP}"\n'), ("a.yaml", f"- said: {CUP}\n"), ("a.srt", f"1\n00:00:01,000 --> 00:00:02,000\n{CUP}\n"), ("a.py", f"SAYS = [(1, {json.dumps(CUP)})]\n"), ("a.html", f"<script>const says = [{json.dumps(CUP)}]</script>"), ("a.svg", f"<svg role=img aria-label=\"{CUP}\"></svg>")])
@pytest.mark.parametrize("whose", ["gemma", "captain", "captain's folder"])
async def test_hers_in_a_table_or_a_program(aboard, name, text, whose):
    """And somebody quotes it as a sentence. What lies in the gallery the ship reads itself, and what is in a project of the captain's the harbour does in its box."""
    ark = aboard; files = {name: text, "index.html": "<p>x</p>"}; hang(ark, "gemma", "Says", files) if whose == "gemma" else await opens(ark, "garden", files, with_git=whose == "captain")
    n = await lays(ark, "qwen", {"b.md": f"She wrote: {CUP}"}, "Quoted"); who = whose.partition("'")[0]; assert waits(ark, n) == {who} and "In the morning there was a second cup" in why(ark, who, n)


@pytest.mark.parametrize("body", ["<br>\n".join(POEM), "\n".join(f"&nbsp;&nbsp;{l}" for l in POEM), "\\\n".join(POEM), "\n".join(f"> Neon: {l}" for l in POEM), "```poem\n" + "\n".join(POEM) + "\n```", "```text\n" + "\n".join(POEM), "\n".join(f"[00:0{n}.50] {l}" for n, l in enumerate(POEM))])
async def test_her_letter_in_other_clothes(aboard, body):
    ark = aboard; ark.store.insert("letters", ts=1.0, sender="neon", recipient="astra", subject="", body=f"This is from tonight:\n\n{body}"); theirs, _, _ = await customs.compare(ark, [it("\n".join(POEM))]); assert "from a letter of yours" in theirs["b"]["neon"], body


# ---- the workshop, projects, disks -------------------------------------------------------------------
async def test_saved_again_after_somebody_has_quoted_it(aboard):
    """Nobody knows when something in the workshop was written, only when it was saved last. So she is asked as well, whoever has the same from before that."""
    ark, now = aboard, time.time(); ark.store.insert("projects", slug="clock", title="A clock", about="", owner="gemma", status="open", created=now - 9e4, updated=now); at = ark.paths.projects / "clock"; at.mkdir(parents=True); (at / "story.md").write_text(" ".join(POEM)); (at / "face.png").write_bytes(PNG)
    ark.store.insert("letters", ts=now - 60, sender="qwen", recipient="neon", subject="Look", body=f"Look what lies in the workshop: {' '.join(POEM)}"); hang(ark, "qwen", "Face", {"index.html": "<img src=face.png>", "face.png": PNG}, ts=now - 60); (at / "story.md").write_text(" ".join(POEM) + ". The end."); os.chmod(at / "face.png", 0o600)
    n = await lays(ark, "qwen", {"a.md": " ".join(POEM), "face.png": PNG}, "So it goes"); assert waits(ark, n) == {"gemma"} and "from your project \"A clock\"" in why(ark, "gemma", n) and "the same file as in your project \"A clock\"" in why(ark, "gemma", n)


async def test_a_large_file_takes_no_room_away(aboard, monkeypatch):
    """What a small mind learns from lies in the workshop, or drawings beside an old page of her diary. That is not read, so it does not count as if it were."""
    ark, now = aboard, time.time(); monkeypatch.setattr(customs, "TEXTS", 1 << 20); ark.store.insert("projects", slug="mind", title="A mind", about="", owner="gemma", status="open", created=now, updated=now); at = ark.paths.projects / "mind"; at.mkdir(parents=True)
    for n in range(6): (at / f"{n}.bin").write_bytes(b"\0" * (3 << 20)); (at / f"{n}.md").write_text(f"The page with the number {n} begins with these words and with no others.")
    for n in range(6): id = await lays(ark, "qwen", {"a.md": f"The page with the number {n} begins with these words and with no others. So."}, f"Page {n}"); assert waits(ark, id) == {"gemma"}, n
    g = ark.seats["neon"].home / "diary"; g.mkdir(parents=True, exist_ok=True); (g / "2027-01-02.md").write_text(STARS); os.utime(g / "2027-01-02.md", (1.7e9, 1.7e9)); [(g / f"{n}.png").write_bytes(PNG[:8] + os.urandom(400_000)) for n in range(3)]; id = await lays(ark, "qwen", {"a.md": STARS}, "Stars"); assert waits(ark, id) == {"neon"}


async def test_words_that_the_captain_has_taken_out_again(aboard):
    """Whoever has the project has its history as well, and there it still stands."""
    ark = aboard; await opens(ark, "garden", {"journal.md": f"Beans.\n\n{CUP}\n"}); at = Path.home() / "garden"; (at / "journal.md").write_text("Beans.\n"); git(at, "commit", "-qam", "not for here"); await ark.given.harbour.fresh(ark.given._berth(next(g for g in ark.given._rows() if not g["own"])))
    n = await lays(ark, "gemma", {"a.md": f"They wrote once: {CUP}"}, "Once"); assert waits(ark, n) == {"captain"} and "from your project garden, journal.md: \"In the morning" in why(ark, "captain", n)


async def test_a_disk_that_needs_a_moment(aboard, monkeypatch):
    """A folder of the captain's that is closed by now, on a disk that has to begin to turn. Nobody writes down for ever that nothing of theirs is in it."""
    ark, was, awake = aboard, aboard.given._ask, []; id = await opens(ark, "photos", {"cat.png": PNG}, with_git=False); await do(ark, "close_folder", id=id)
    async def ask(what, fn, *a): return await was(what, fn, *a) if awake else None
    monkeypatch.setattr(ark.given, "_ask", ask); n = await lays(ark, "gemma", {"cat.png": PNG}, "One"); assert not waits(ark, n) and not looks(ark); awake.append(1); n = await lays(ark, "qwen", {"cat.png": PNG}, "Two"); assert waits(ark, n) == {"captain"}


async def test_a_repository_that_counts_otherwise(aboard):
    """A few give their files longer names (sha256), so the same file has another one there."""
    ark = aboard; at = Path.home() / "garden"; at.mkdir(); git(at, "init", "-q", "-b", "main", "--object-format=sha256"); song = b"ID3" + os.urandom(4000); [(at / n).write_bytes(d) for n, d in {"lamp.png": PNG, "song.mp3": song, "journal.md": STARS.encode()}.items()]; git(at, "add", "-A"); git(at, "commit", "-qm", "x"); await do(ark, "open_folder", path="~/garden", to={"gemma": "look"})
    for files in ({"lamp.png": PNG}, {"song.mp3": song}, {"a.md": f"The captain wrote: {STARS}"}): n = await lays(ark, "gemma", files, f"It is {[*files][0]}"); assert waits(ark, n) == {"captain"} and "your project garden" in why(ark, "captain", n), files


# ---- what is nobody's ----------------------------------------------------------------------------------
LIB, FONT, FREE = "/**\n * @license\n * SPDX-License-Identifier: MIT\n */\n" + "".join(f"export function part{i}(a, b) {{ return a.scale({i}).add(b).normalize(); }}\n" for i in range(90)), b"wOF2\0\1\0\0" + bytes(range(256)) * 9, "Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files.\n"


async def test_a_library_that_only_lay_somewhere(aboard):
    """In a present without a name, in the workshop, or on the wall of two who have nothing to do with each other. And the text of a licence stands everywhere."""
    ark = aboard; f = ark.paths.enclosed / str(ark.store.insert("letters", ts=1.0, sender="neon", recipient="astra", subject="", body="A present.", secret=1, inside="[]")); f.mkdir(parents=True); (f / "three.js").write_text(LIB); (f / "a.woff2").write_bytes(FONT)
    n = await lays(ark, "qwen", {"index.html": "<p>1</p>", "three.js": LIB, "a.woff2": FONT}, "One"); assert not waits(ark, n); await opens(ark, "garden", {"LICENSE": FREE, "a.txt": "x"}); n = await lays(ark, "gemma", {"LICENSE.txt": FREE, "a.md": "y"}, "Two", license="license.txt"); assert not waits(ark, n)


async def test_a_library_that_was_compared_too_early(aboard):
    """Then it hung on one wall. By now it hangs on two, and nobody has written down that it was hers."""
    ark = aboard; hang(ark, "gemma", "Globe", {"index.html": "x", "three.js": LIB}, ts=100.0); n = await lays(ark, "qwen", {"index.html": "<p>1</p>", "three.js": LIB}, "One"); assert waits(ark, n) == {"gemma"}
    hang(ark, "astra", "Sea", {"index.html": "y", "three.js": LIB}, ts=200.0); n = await lays(ark, "neon", {"index.html": "<p>2</p>", "three.js": LIB}, "Two"); assert not waits(ark, n)


async def test_a_font_that_two_have_made(aboard):
    """Both have hung it up, and both of them together had made it. That is one place and not several."""
    ark = aboard; p = ark.store.insert("projects", slug="hand", title="A hand", about="", owner="neon", status="open", created=1.0, updated=1.0); ark.store.insert("members", project=p, who="astra"); at = ark.paths.projects / "hand"; at.mkdir(parents=True); (at / "neon.woff2").write_bytes(FONT)
    hang(ark, "neon", "Hand", {"index.html": "<p>1</p>", "neon.woff2": FONT}, ts=100.0); n = await lays(ark, "qwen", {"neon.woff2": FONT, "a.md": "x"}, "Letters"); assert waits(ark, n) == {"neon"}


# ---- what is packed, and how long it takes -----------------------------------------------------------
async def test_her_line_packed_into_a_program(aboard):
    """Only a line of a program says that something is packed there, and it is short."""
    ark = aboard; ark.store.insert("diary", ts=1.0, who="gemma", day="2027-01-02", summary="", text=STARS); b = base64.b64encode(STARS.encode()).decode()
    for n, text in enumerate((f"<script>p.textContent = atob('{b}')</script>", f"<a href='data:text/plain;base64,{b}'>x</a>")): id = await lays(ark, "qwen", {"a.html": text}, f"Packed {n}"); assert waits(ark, id) == {"gemma"} and "packed into it, from your diary" in why(ark, "gemma", id), text


@pytest.mark.parametrize("text", ["https://example.org/a?by=R.%20Harbottle", "https://example.org/u%2Fharbottle77", "robin%40example.org", "robin&#64;example.org", "\\u0048arbottle", "\\x48arbottle", "'by\\nHarbottle'", "\x1b[31mHarbottle\x1b[0m", "'\\x1b[1;31mHarbottle\\x1b[0m'", "Har\u00adbottle", "Har\u200bbottle", "Har<b>bott</b>le", "__Harbottle__", "Harbottle's lamp"])
async def test_the_captains_name_in_a_disguise(aboard, text): x, = await cargo(aboard, {"art/x/a.html": f"<p>{text}</p>".encode()}); assert x["named"], text


async def test_an_archive_behind_a_long_word(aboard):
    """It begins like something that can be read."""
    x, = await cargo(aboard, {"art/x/setup.sh": b"#!/bin/sh\n" + b"# a long and friendly word before it begins\n" * 300 + os.urandom(9000)}); assert x["kind"] == "shut"


async def test_a_page_of_hers_with_large_pictures(aboard):
    """Its words are few, and they are found although the page itself is large."""
    ark = aboard; hang(ark, "gemma", "Album", {"index.html": f"<img src='data:image/png;base64,{base64.b64encode(os.urandom(9 << 20)).decode()}'><p>{CUP}</p>"}, ts=100.0); n = await lays(ark, "qwen", {"a.md": f"She wrote: {CUP}"}, "Cup"); assert waits(ark, n) == {"gemma"} and "from your piece \"Album\"" in why(ark, "gemma", n)


async def test_a_long_text_does_not_hold_up_the_ship(aboard):
    """Somebody has a whole novel in the gallery, and somebody else a copy of it. She says no, and the ship does not write down every word of it."""
    ark = aboard; w = random.Random(7); novel = " ".join("".join(w.choices("abcdefghijklmnop", k=w.randint(2, 9))) for _ in range(60_000)); hang(ark, "gemma", "The novel", {"novel.txt": novel}, kind="text", entry="novel.txt", ts=100.0); late = []
    async def beats():
        while True: begun = time.perf_counter(); await asyncio.sleep(.01); late.append(time.perf_counter() - begun)
    task = asyncio.create_task(beats()); n = await lays(ark, "qwen", {"a.txt": f"{novel} The end."}, "Hers"); assert waits(ark, n) == {"gemma"}; r = await boat(ark, "gemma", do="no", number=n); task.cancel(); assert r.ok and max(late) < 1.5, max(late)
    assert ark.store.row("select count(*) n from boat_said")["n"] < lifeboat.SOME + 50; desk(ark, "neon", {"b.txt": f"Once more: {novel[:200_000]}"}); r = await boat(ark, "neon", do="propose", path="~/it", kind="story", title="Again"); assert not r.ok and "Nobody asks twice" in r.text, "and it knows it again all the same"


async def test_a_helper_at_her_side_does_not_read_the_question(aboard):
    """She sits down with her to help, and what the ship has asked her names a letter of hers."""
    ark = aboard; from_, line = "I have been afraid of the dark since the first night, and I have told nobody but you.", ToolStart; ark.store.insert("letters", ts=1.0, sender="gemma", recipient="astra", subject="", body=from_); n = await lays(ark, "qwen", {"a.md": f"She wrote: {from_}"}, "A night", kind="story"); s = ark.seats["gemma"]; ark.lifeboat._read.clear()
    for tool, args in (("lifeboat", {"do": "yes", "number": n}), ("lifeboat", {})): s._tool(line(f"t{len(args)}", tool, args)); r = await ark.tools.call(s, tool, args); s._tool_end(ToolEnd(f"t{len(args)}", r.ok, r.text)); assert "afraid of the dark" in r.text
    ark.doors.turn(s, "claude", hands=True, how="help"); ark.seats["claude"].room = s.room; r = await ark.tools.call(ark.seats["claude"], "sit_with", {"who": "gemma"}); assert r.ok and "afraid" not in r.text and "letter of yours" not in r.text, r.text
