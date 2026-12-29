"""The Life Boat: how something goes into it and out into the world, and how it comes back. Whose it is, test_customs.py asks."""

import asyncio
import base64
import json
import random
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from afloat import PNG, aboard, aboard_with, boat, captain, desk, do, git, hang, heard, lies, needed, nods, out, outside, pull, pushes, story, through, told, waits, why  # noqa: F401
from aiohttp.test_utils import TestClient, TestServer, unused_port

from stasisark import config, hand, lifeboat, logbook, memory, mirror, web
from stasisark.harbour import NotNow

pytestmark = needed
STARS = "Tonight I counted every star that I could see from the garden."
WAVE = "I am still a little afraid of the big wave in that picture."
def diary(ark, who, *texts): [ark.store.insert("diary", ts=1.0, who=who, day="2027-01-02", summary="", text=t) for t in texts]


async def test_from_the_gallery_into_the_world(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>", "flake.png": PNG}, note="Shake it, and then wait until the last flake has come down again.")
    assert not ark.lifeboat.row() and not ark.paths.lifeboat.exists(), "nobody builds it before somebody asks"
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and "Pull request 1: \"Snow globe\"" in r.text and "projects/snow-globe" in r.text and "a senior who has not proposed it herself" in r.text and "Something of your own" not in r.text, r.text          # that it is the same as what hangs there is no news to her, nor that her note stands in it
    for s in ("claude", "neon", "astra"): assert "Gemma-chan would like to put \"Snow globe\" into the Life Boat" in heard(ark, s)
    assert "Snow globe" not in heard(ark, "qwen") + heard(ark, "gemma") and not lies(ark)
    for who in ("gemma", "qwen"):
        await pull(ark, who, do="look", number=1); assert not (await pull(ark, who, do="take", number=1)).ok
    assert "Look at it first" in (await pull(ark, "neon", do="take", number=1)).text
    assert "goes out into the world the next time" in await through(ark, 1, "neon") and "Neon has taken \"Snow globe\" into the Life Boat" in heard(ark, "gemma") and lies(ark) == {"projects/snow-globe": "new"}
    card = json.loads((ark.paths.lifeboat / "projects/snow-globe/card.json").read_text()); assert card["makers"] == [{"id": "gemma", "name": "Gemma-chan"}] and card["words"].startswith("Shake it, and then") and card["gallery"] == id and card["open"] == "index.html"
    assert "no address" in (await boat(ark, "claude", do="look")).text and "no address" in (await boat(ark, "claude")).text
    with pytest.raises(NotNow, match="no address"): await do(ark, "boat_send", commit=ark.lifeboat.tip)
    v = await do(ark, "boat_address", url=ark.url); assert v["address"] == ark.url and v["public"] and "has given the Life Boat an address" in heard(ark, "astra") and not outside(ark, "for-each-ref")          # an address alone sends nothing
    assert "senior crew sends" in (await boat(ark, "gemma", do="send", commit=ark.lifeboat.tip)).text
    r = await boat(ark, "claude", do="send"); assert r.ok and "projects/snow-globe: new" in r.text and not outside(ark, "for-each-ref"), "without a commit it only shows"
    commit = re.search(r"commit: ([0-9a-f]{12})", r.text)[1]; assert not (await boat(ark, "claude", do="send", commit="0" * 12)).ok
    r = await boat(ark, "claude", do="send", commit=commit); assert r.ok and "one piece" in r.text, r.text
    log = outside(ark, "log", "--format=%an|%ae|%cn|%s", "main").splitlines(); assert log == ["Claude|claude@stasis.ark|Claude|What lies in the boat", "Gemma-chan|gemma@stasis.ark|Claude|Snow globe, a project by Gemma-chan"], "finished pieces, and not how they came about"
    assert "[Snow globe](<projects/snow-globe/>), by Gemma-chan. Shake it, and then" in outside(ark, "show", "main:README.md") and outside(ark, "ls-tree", "-r", "--name-only", "main").split() == ["LICENSE", "README.md", *(f"projects/snow-globe/{n}" for n in ("README.md", "card.json", "flake.png", "index.html"))]
    assert "is out in the world now" in heard(ark, "gemma") and lies(ark) == {"projects/snow-globe": "out"} and "already" in (await boat(ark, "neon", do="look")).text
    assert git(ark.paths.lifeboat, "status", "--porcelain") == "" and outside(ark, "rev-parse", "main^{tree}") == git(ark.paths.lifeboat, "rev-parse", "main^{tree}")


# ---- a yes and a no ----------------------------------------------------------------------------
async def test_somebody_elses_piece_needs_her_yes(aboard):
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"})
    r = await boat(ark, "qwen", do="propose", number=id); assert r.ok and "without a yes from Gemma-chan" in r.text and "silence means that it stays here" in r.text
    assert "Qwen would like to put \"Moon frog\" into the Life Boat" in heard(ark, "gemma") and "do: yes or do: no, number: 1" in heard(ark, "gemma") and "Moon frog" not in heard(ark, "claude"), "the seniors hear of it when it could go in"
    assert waits(ark) == {"gemma"} and "is yours, or partly yours" in why(ark, "gemma") and not why(ark, "claude")
    look = (await pull(ark, "claude", do="look", number=1)).text; assert "waits for a yes from Gemma-chan" in look and "partly yours" not in look, "others hear whose yes is missing, and not why"
    assert "still waits for a yes from Gemma-chan" in (await pull(ark, "claude", do="take", number=1)).text and heard(ark, "gemma").count("would like to put") == 1, "and she is asked once"
    assert "Nobody has asked you" in (await boat(ark, "neon", do="yes", number=1)).text and "Somebody would like a yes of yours" in (await boat(ark, "gemma")).text
    assert (await boat(ark, "gemma", do="yes", number=1, text="With pleasure!")).ok and "nobody it belongs to has anything against it" in heard(ark, "claude") and "With pleasure!" in heard(ark, "qwen")
    await through(ark, 1); assert lies(ark) == {"projects/moon-frog": "new"} and "Claude has taken \"Moon frog\"" in heard(ark, "gemma") and "Claude has taken \"Moon frog\"" in heard(ark, "qwen")


async def test_a_no_is_heard_once_and_kept(aboard):
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id)
    r = await boat(ark, "gemma", do="no", number=1, text="It is only for us."); assert r.ok and "nobody asks you about it again" in r.text
    assert "would like \"Moon frog\" to stay aboard" in heard(ark, "qwen") and "It is only for us." in heard(ark, "qwen") and "Moon frog" not in heard(ark, "claude") + heard(ark, "neon") + heard(ark, "astra") and not ark.given.talk(1)
    p, = web.state(ark)["pulls"]; assert p["state"] == "declined" and p["by"] == "", "nor does the captain read there who it was"
    assert not (await pull(ark, "claude", do="take", number=1)).ok and not lies(ark)
    for who, title in (("qwen", None), ("neon", "Another name")): r = await boat(ark, who, do="propose", number=id, title=title); assert not r.ok and "Nobody asks twice" in r.text
    with pytest.raises(NotNow, match="Nobody asks twice"): await do(ark, "boat_propose", work=id)
    assert heard(ark, "gemma").count("into the Life Boat") == 1
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and "without a yes" not in r.text; await through(ark, 2); assert lies(ark) == {"projects/moon-frog": "new"}, "it is hers to think otherwise"


async def test_a_yes_is_about_what_she_has_read(aboard):
    """Something came in between, and it stands in her news. As long as she has not read that, her yes is about something else."""
    ark = aboard; g = ark.seats["gemma"]; diary(ark, "gemma", STARS, WAVE); await story(ark, "qwen", STARS); assert "I counted every star" in (await boat(ark, "gemma")).text
    await story(ark, "qwen", f"{STARS}\n\n{WAVE}"); r = await boat(ark, "gemma", do="yes", number=1); assert not r.ok and "is not written down" in r.text and "a little afraid" in r.text and waits(ark) == {"gemma"} and not ark.store.rows("select 1 from boat_said where yes=1 and who='gemma'")
    assert "Thank you" in (await boat(ark, "gemma", do="yes", number=1)).text and not waits(ark), "she has just been shown it as it is"
    diary(ark, "gemma", (poem := "The kettle hums a song about a very small ship at sea.")); await story(ark, "qwen", poem, "Four"); g.catch_up(); assert (await boat(ark, "gemma", do="yes", number=2)).ok, "what has come to her as news she has read"
    diary(ark, "gemma", (last := "Nobody has to hear of this one before I am ready for it.")); await story(ark, "qwen", last, "Five"); r = await boat(ark, "gemma", do="no", number=3); assert r.ok and "stays aboard" in r.text, "a no needs no reading"


async def test_the_captains_yes_is_about_what_the_page_has_shown(aboard):
    ark = aboard; asks = lambda: web.state(ark)["boat"]["asks"]; await story(ark, "qwen", "Made for Harbottle."); old, = asks(); await story(ark, "qwen", "Made for Harbottle.", key_txt="sk-ant-api03-" + "a1B2" * 12); new, = asks(); assert new["ts"] > old["ts"] and len(new["why"]) == 2
    for asked in (old["ts"], None):
        with pytest.raises(NotNow, match="something else in it than what you have read"): await do(ark, "boat_say", id=1, yes=True, asked=asked)
    assert waits(ark) == {"captain"} and "Thank you" in (await do(ark, "boat_say", id=1, yes=True, asked=new["ts"]))["said"] and not asks()


async def test_more_reasons_than_fit_into_a_line(aboard):
    """What is only for her comes first, and it is said how many there are."""
    ark = aboard; diary(ark, "gemma", STARS); many = {f"p{n}": PNG + bytes([n]) for n in range(12)}; hang(ark, "gemma", "Zoo", {"index.html": "<p>zoo</p>", **{f"{n}.png": d for n, d in many.items()}})
    await story(ark, "qwen", "A walk.", zz_md=STARS, **{f"{n}_png": d for n, d in many.items()}); all = (await boat(ark, "gemma")).text; assert all.count("the same file as in your piece") == 12 and "more like that" not in all
    for t in (heard(ark, "gemma"), ark.lifeboat.for_her(ark.seats["gemma"])): assert "from your diary: \"Tonight I counted" in t and t.index("diary") < t.index("the same file") and re.search(r"And [57] more; `lifeboat` alone shows all of them\.", t), t


async def test_one_word_for_all_of_it(aboard):
    """Two would like the same thing. She is asked once, and what she says is about both."""
    ark = aboard; diary(ark, "gemma", STARS, WAVE)
    for text, first, word, state in ((STARS, 1, "yes", "open"), (WAVE, 3, "no", "declined")):
        await story(ark, "qwen", text, f"Of {word}"); await story(ark, "neon", text, f"Also of {word}"); assert waits(ark, first) == waits(ark, first + 1) == {"gemma"} and heard(ark, "gemma").count("would like to put") == {"yes": 1, "no": 2}[word]
        await boat(ark, "gemma"); assert (await boat(ark, "gemma", do=word, number=first)).ok and not waits(ark, first + 1) and not ark.lifeboat.asked("gemma") and [ark.given.pull_row(n)["state"] for n in (first, first + 1)] == [state] * 2
    assert "Also of yes" in heard(ark, "claude") and "\"Also of no\" does not go into the Life Boat. Gemma-chan would like it to stay aboard" in heard(ark, "neon") and "of no" not in heard(ark, "claude").lower()


async def test_a_no_is_about_the_words(aboard):
    """Another line around them, another title, somebody else who asks: nobody asks her again."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await boat(ark, "gemma", do="no", number=1); n = len(heard(ark, "gemma"))
    for who, text, title in (("qwen", f"One evening.\n{STARS}", "A story"), ("neon", f"{STARS} Then it rained.", "Rain"), ("claude", f"<p>{STARS.lower()}</p>", "A page")): r = await story(ark, who, text, title); assert not r.ok and "Nobody asks twice" in r.text, r.text
    assert len(heard(ark, "gemma")) == n and not web.state(ark)["boat"]["waits"] and (await story(ark, "qwen", "Tonight nobody counted anything at all.", "Nothing")).ok
    r = await story(ark, "gemma", STARS, "By herself"); assert r.ok and "Something of your own is in it" in r.text; await through(ark, 3); assert (await story(ark, "neon", f"{STARS} Then it rained.", "Rain")).ok and waits(ark, 4) == {"gemma"}, "she has thought otherwise since, so about something new she can be asked"


async def test_she_takes_back_what_she_has_proposed(aboard):
    """By asking she had said yes, and it goes with the question. What lies in the boat already is not touched by that."""
    ark = aboard; a, b = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>"}) for t in ("One", "Two"))
    await boat(ark, "gemma", do="propose", number=a); assert (await pull(ark, "gemma", do="withdraw", number=1)).ok; await boat(ark, "qwen", do="propose", number=a); assert waits(ark, 2) == {"gemma"}
    await boat(ark, "gemma", do="propose", number=b); await ark.given._pushed("gemma", "lifeboat", "gemma/projects/two", ""); assert "is withdrawn with it" in heard(ark, "gemma"); await boat(ark, "qwen", do="propose", number=b); assert waits(ark, 4) == {"gemma"}, "with git as well"
    await aboard_with(ark, "Three"); id = ark.lifeboat.here["projects/three"]["work"]; (ark.paths.works / str(id) / "new.txt").write_text("new"); await boat(ark, "gemma", do="propose", number=id); assert (await pull(ark, "gemma", do="withdraw", number=6)).ok
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok, "nobody asks her about the one that lies there"


async def test_somebody_objects_who_was_not_asked(aboard):
    """The ship has found nothing of hers, and may be wrong. So whoever decides hears of it, and has to look again."""
    ark = aboard; await story(ark, "qwen", "It is a song that somebody hummed in the garden."); await pull(ark, "claude", do="look", number=1); assert "Nobody has asked you" in (await boat(ark, "neon", do="yes", number=1)).text
    r = await boat(ark, "gemma", do="no", number=1, text="That is my song."); assert r.ok and "found nothing of yours in it" in r.text and ark.given.pull_row(1)["state"] == "open"
    for who in ("qwen", "claude", "neon", "astra"): assert "No. That is my song." in heard(ark, who), who
    assert "Look at it first" in (await pull(ark, "claude", do="take", number=1)).text and "No. That is my song." in (await pull(ark, "claude", do="look", number=1)).text
    await pull(ark, "gemma", do="say", number=1, text="Ask Astra, she was there."); assert all("Ask Astra" in heard(ark, w) for w in ("claude", "neon", "astra")), "what is said about it reaches all who can take it in"
    assert "your own question" in (await boat(ark, "qwen", do="no", number=1)).text


async def test_a_no_to_what_lies_there_already(aboard):
    """Everybody hears which piece it is, and nobody hears who has said it."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1)
    r = await boat(ark, "gemma", do="no", number=1); assert r.ok and "does not go out like this" in r.text and "They have it from the ship now" in r.text and "Gemma-chan would like something in \"A story\" to stay aboard" in heard(ark, "qwen")
    r = await boat(ark, "neon", do="look"); assert "Somebody to whom something in \"A story\" belongs would like it to stay aboard. Whoever made it can take it out" in r.text and "Gemma" not in r.text and "commit:" not in r.text and "Gemma" not in heard(ark, "neon") and "Somebody to whom something in \"A story\" belongs" in heard(ark, "neon")
    e, = told(ark, "held"); assert e.who is None and e.data["title"] == "A story" and not e.data["out"] and (await do(ark, "boat_look"))["held"] == re.findall(r"Somebody to whom .*? or the captain\.", r.text) and not (await out(ark)).ok
    await boat(ark, "gemma"); assert "Thank you" in (await boat(ark, "gemma", do="yes", number=1)).text and (await out(ark)).ok; r = await boat(ark, "gemma", do="no", number=1); assert "is out in the world already" in r.text and "with the next sending" in r.text, "and what is out there is said to be out there"


async def test_somebody_who_has_left(aboard):
    """Her no still stands. What she had not answered the captain is asked, from the next start on."""
    ark = aboard; diary(ark, "gemma", STARS, WAVE); await story(ark, "qwen", STARS); await boat(ark, "gemma", do="no", number=1); await story(ark, "qwen", WAVE, "Wave"); assert waits(ark, 2) == {"gemma"}; gone = ark.seats.pop("gemma")
    r = await story(ark, "neon", STARS, "Stars"); assert not r.ok and "who is not aboard any more, wanted it to stay aboard" in r.text
    ark.lifeboat.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"]); assert waits(ark, 2) == {"captain"} and "so it is yours to say" in why(ark, "captain", 2); ark.seats["gemma"] = gone


async def test_the_ship_went_off_while_it_was_comparing(aboard):
    """Not compared is not the same as nothing found."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); ark.store.db.execute("delete from boat_asks"); a = ark.lifeboat.about(ark.given.pull_row(1), "claude"); assert not a["weighed"] and not a["ready"] and "not compared yet" in (await boat(ark, "claude")).text and not ark.lifeboat.for_her(ark.seats["claude"])
    ark.lifeboat.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"]); assert waits(ark) == {"gemma"}
    ark.store.db.execute("delete from boat_asks"); assert "waits for a yes from Gemma-chan" in (await pull(ark, "neon", do="look", number=1)).text, "or as soon as somebody looks"


async def test_the_captain_proposes(aboard):
    """Somebody else's yes is asked for all the same, and what they may not know about their own name in it is said."""
    ark = aboard; id = hang(ark, "gemma", "For Robin", {"index.html": "<p>Dear Robin</p>"}, note="A present.")
    r = await do(ark, "boat_propose", work=id); assert waits(ark, r["id"]) == {"gemma", "captain"} and "leads to you: Robin" in why(ark, "captain") and "The captain" not in heard(ark, "claude")
    assert "It goes out under" in r["said"][0] and "without a yes from Gemma-chan, because" in r["said"][1] and "a yes of your own" in r["said"][2] and "the captain" not in " ".join(r["said"]), "nobody is told about themselves as about a stranger"
    await nods(ark, "gemma"); await captain(ark); await through(ark, 1, "astra")
    log = git(ark.paths.lifeboat, "log", "--format=%an %cn %s", "main"); assert "Harbottle" not in log


async def test_a_seniors_no_is_hers_as_well(aboard):
    """She decides about what goes in, and all may know that. But about something of her own she is somebody to whom it belongs."""
    ark = aboard; diary(ark, "neon", STARS); await story(ark, "qwen", STARS); await boat(ark, "neon", do="no", number=1); p, = web.state(ark)["pulls"]; assert p["state"] == "declined" and p["by"] == "" and "neon" not in json.dumps([e.dict() for e in ark.store.last_events(9, ["pull"]) if e.data["do"] == "declined"])


async def test_whoever_it_belongs_to_hears_that_it_went_in(aboard):
    """Also if she has said yes to it long ago, about another request. And as long as somebody else is asked she is not told that it is all said."""
    ark = aboard; diary(ark, "gemma", STARS); diary(ark, "neon", WAVE); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await pull(ark, "claude", do="decline", number=1)
    await story(ark, "qwen", STARS, "Again"); await through(ark, 2); assert heard(ark, "gemma").count("Claude has taken \"Again\" into the Life Boat") == 1 and "nobody out there will ever have seen it" in heard(ark, "gemma")
    diary(ark, "gemma", (more := "A very small ship can carry a very large kettle of tea.")); await story(ark, "qwen", f"{WAVE}\n{more}", "Both"); assert "still waits for a yes from somebody else" in await nods(ark, "gemma", 3) and "for the senior crew to say" in await nods(ark, "neon", 3)


async def test_never(aboard):
    ark = aboard; h = ark.given.harbour; b = ark.given._berth(await ark.lifeboat.home())
    async def step(*lines): return (await h.write(b, b"commit refs/heads/gemma/x\nauthor G <g@stasis.ark> 1 +0000\ncommitter G <g@stasis.ark> 1 +0000\ndata 1\nx\nfrom " + (await h._ours(b)).encode() + b"\n" + b"".join(lines) + b"\ndone\n", "refs/heads/gemma/x"))["refs/heads/gemma/x"]
    async def no(*lines): await step(*lines); r = await pull(ark, "gemma", do="open", project="the Life Boat", branch="gemma/x", title="X"); assert r.ok and "cannot go out as it is" in r.text, r.text; await pull(ark, "claude", do="look", number=1); t = await pull(ark, "claude", do="take", number=1); assert not t.ok and "cannot go out as it is" in t.text; return r.text
    file = lambda path, data=b"x", mode="100644": f'M {mode} inline "{path}"\ndata {len(data)}\n'.encode() + data + b"\n"
    assert "is a link" in await no(file("art/x/link", b"/etc/passwd", "120000")); assert "another repository" in await no(b"M 160000 " + b"a" * 40 + b' "art/x/sub"\n'); assert "that nobody can see" in await no(file("art/x/a\\342\\200\\256b.txt"))
    assert "50 is the most" in await no(b'M 100644 inline "art/x/big.bin"\ndata %d\n' % (51 << 20) + bytes(51 << 20) + b"\n")
    assert "cannot go out as it is" in (await pull(ark, "neon", do="look", number=1)).text
    assert "needs another name" in await no(file("art/x/lamp/HEAD", b"ref: refs/heads/main\n")); r = await story(ark, "gemma", "x", lamp__head="ref: refs/heads/main\n", lamp__config="[core]\n\tfsmonitor = touch /tmp/x\n"); assert not r.ok and "a repository of its own" in r.text, "with that git takes a folder for a repository, and does what stands in it"
    id = hang(ark, "gemma", "Present", {"index.html": "x"}, sealed="2999-01-01"); r = await boat(ark, "gemma", do="propose", number=id); assert not r.ok and "wrapped up" in r.text


async def test_what_the_ship_has_put_together_grows_old(aboard):
    """`Open me.html` has everything inside of it. After a push it is still the one from before, and whoever pushes is told."""
    ark = aboard; id = hang(ark, "gemma", "Lamp", {"index.html": "<script type=module src=main.js></script>", "main.js": "export const lamp = 'on';\n"}); r = await boat(ark, "gemma", do="propose", number=id); assert "Open me" not in r.text
    await pushes(ark, "gemma", "gemma/projects/lamp", {"projects/lamp/main.js": "export const lamp = 'off';\n"}); assert "an `Open me.html` in it, which has its modules inside of it" in heard(ark, "gemma") and "makes it anew" in heard(ark, "gemma"); await through(ark, 1)
    (ark.paths.works / str(id) / "main.js").write_text(new := "export const lamp = 'new';\n"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 2); assert base64.b64encode(new.encode()).decode() in (ark.paths.lifeboat / "projects/lamp/Open me.html").read_text(), "proposed once more, it is made anew"


async def test_with_git_and_after_a_push(aboard):
    """She changes something after everybody has said yes. Then what is new needs its own."""
    ark = aboard; h = ark.given.harbour; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma"); await pull(ark, "claude", do="look", number=1)
    b, branch, was = ark.given._berth(ark.lifeboat.row()), "qwen/projects/moon-frog", ark.given.pull_row(1)["tip"]
    at = (await h.write(b, f'commit refs/heads/{branch}\nauthor Q <qwen@stasis.ark> 1 +0000\ncommitter Q <qwen@stasis.ark> 1 +0000\ndata 1\nx\nfrom {was}\nM 100644 inline "projects/moon-frog/index.html"\ndata 5\nother\n\ndone\n'.encode(), f"refs/heads/{branch}"))[f"refs/heads/{branch}"]
    await ark.given._pushed("qwen", "lifeboat", branch, at); assert waits(ark) == {"gemma"} and heard(ark, "gemma").count("would like to put") == 2 and "About your pull request 1" in heard(ark, "qwen")
    assert "pushed something new since you looked" in (await pull(ark, "claude", do="take", number=1)).text; await pull(ark, "claude", do="look", number=1); assert "still waits for a yes from Gemma-chan" in (await pull(ark, "claude", do="take", number=1)).text and not lies(ark)
    assert "senior crew decides" in (await pull(ark, "gemma", do="decline", number=1)).text and (await pull(ark, "claude", do="decline", number=1, text="Not this time.")).ok and "Not this time." in heard(ark, "qwen")


async def test_there_has_to_be_something_in_it(aboard):
    ark = aboard; propose = lambda: boat(ark, "gemma", do="propose", path="~/it", kind="art", title="Nothing"); desk(ark, "gemma", {"a.txt": "", "b/c.txt": ""}); r = await propose(); assert not r.ok and "There is nothing in it yet" in r.text
    desk(ark, "gemma", {"a.txt": "a", "card.json": "{}"}); r = await propose(); assert not r.ok and "yours needs another one" in r.text, "it would go under the ship's card, and nobody would have said a word about it"


async def test_two_would_like_the_same_in_it(aboard):
    """Whoever comes second hears who was first, and there is one request about it and not two."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); assert (await boat(ark, "gemma", do="propose", number=id)).ok
    r = await boat(ark, "qwen", do="propose", number=id); assert not r.ok and "Gemma-chan has proposed that already. It is pull request 1." in r.text and len(ark.given._asked_for(ark.lifeboat.row()["id"])) == 1
    assert (await boat(ark, "gemma", do="propose", number=id, about="It has got a second flake.")).ok and len(ark.given._asked_for(ark.lifeboat.row()["id"])) == 1, "she herself brings it up to date"


async def test_nobody_takes_in_her_own(aboard):
    ark = aboard; id = hang(ark, "claude", "Essay", {"index.html": "<p>essay</p>"}); await boat(ark, "claude", do="propose", number=id); await pull(ark, "claude", do="look", number=1)
    assert "only one of you has looked at" in (await pull(ark, "claude", do="take", number=1)).text and "Essay" not in heard(ark, "claude") and "Essay" in heard(ark, "neon"); await through(ark, 1, "neon")


async def test_she_sees_what_lies_in_it(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<p>snow</p>"}); g = ark.seats["gemma"]; look = lambda: ark.tools.call(g, "look_around", {}); g.go("lifeboat"); assert "The boat is still empty." in (await look()).text
    await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); assert "In the boat: \"Snow globe\" by Gemma-chan. `lifeboat` says more about it." in (await look()).text
    r = await ark.tools.call(g, "take_down", {"number": id}); assert r.ok and "It lies in the Life Boat as well" in r.text and "piece: projects/snow-globe" in r.text; assert (await boat(ark, "gemma", do="take_out", piece="projects/snow-globe")).ok


# ---- out, and back -----------------------------------------------------------------------------
async def test_two_folders_with_nearly_the_same_name(aboard):
    """Whoever says exactly which one means that one, and nobody takes out the other by that."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, kind="picture"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await pushes(ark, "qwen", "qwen/a", {"art/Snow-globe/card.json": json.dumps({"title": "Another", "makers": [{"id": "qwen"}]}), "art/Snow-globe/a.txt": "hello\n"}, "Another"); await through(ark, 2)
    assert (await boat(ark, "gemma", do="take_out", piece="art/snow-globe")).ok and [*lies(ark)] == ["art/Snow-globe"]; assert (await boat(ark, "qwen", do="take_out", piece="art/SNOW-globe")).ok and not lies(ark), "and if there is only one of them, any spelling will do"


async def test_taking_it_back(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two", "Three")
    assert not (r := await boat(ark, "qwen", do="take_out", piece="One")).ok and "Gemma-chan's" in r.text
    r = await boat(ark, "gemma", do="take_out", piece="three"); assert r.ok and "never left the ship" in r.text and "Three" not in lies(ark) and "has taken \"Three\" out" not in heard(ark, "neon")
    assert (await out(ark)).ok and lies(ark) == {"projects/one": "out", "projects/two": "out"}
    r = await boat(ark, "gemma", do="take_out", piece="projects/one"); assert r.ok and "cannot be called back" in r.text and lies(ark)["projects/one"] == "gone" and "until a senior sends the boat out again" in heard(ark, "neon")
    assert "projects/one" in outside(ark, "ls-tree", "-r", "--name-only", "main"), "nothing goes by itself"
    r = await boat(ark, "neon", do="look"); assert "\"One\" by Gemma-chan, projects/one: taken out" in r.text; assert (await out(ark, "neon")).ok and lies(ark) == {"projects/two": "out"}
    there = outside(ark, "ls-tree", "-r", "--name-only", "main"); assert "projects/one" not in there and "projects/two" in there and "One" not in outside(ark, "show", "main:README.md") and outside(ark, "log", "-1", "--format=%an %s", "main~1") == "Neon One, a project by Gemma-chan is taken out"
    await do(ark, "boat_take_out", folder="projects/two"); assert lies(ark) == {"projects/two": "gone"} and "has taken \"Two\" out" in heard(ark, "gemma") and "it stays yours" in heard(ark, "gemma")
    r = await out(ark); assert r.ok and "one is gone from there" in r.text and "not there before" not in r.text and "hears of it" not in r.text, r.text


async def test_a_yes_from_before_is_over(aboard):
    """She had said yes to a file by proposing her piece, and has taken that piece out since. If the same file wants to go in with something of somebody else's, that is a new question."""
    ark = aboard; page = "<p>" + "a lamp, and a moth that has never seen one before; " * 3 + "</p>"; id = hang(ark, "gemma", "One", {"index.html": page}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1)
    desk(ark, "qwen", {"index.html": "<p>mine</p>", "hers.html": page}); again = lambda: boat(ark, "qwen", do="propose", path="~/it", kind="art", title="Two lamps"); assert (await again()).ok and not waits(ark, 2), "as long as it lies there her yes counts"
    await pull(ark, "qwen", do="withdraw", number=2); assert (await boat(ark, "gemma", do="take_out", piece="one")).ok and (await again()).ok and waits(ark, 3) == {"gemma"} and "hers.html: the same file as in your piece" in why(ark, "gemma", 3)


async def test_what_does_not_fit_any_more_is_not_ready(aboard):
    """Everybody has said yes to it, and then something newer was taken in at the same place. What the ship had found before says nothing about it now, as it is."""
    ark = aboard; await aboard_with(ark, "One"); how = lambda: ark.lifeboat.about(ark.given.pull_row(2), "")
    r = await pushes(ark, "qwen", "qwen/one", {"projects/one/index.html": "<p>One, by candlelight</p>"}, "By candlelight"); assert r.ok and waits(ark, 2) == {"gemma"}; await nods(ark, "gemma", 2); assert how()["weighed"] and how()["ready"]
    id = ark.lifeboat.here["projects/one"]["work"]; (ark.paths.works / str(id) / "index.html").write_text("<p>One, and it rains</p>"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 3)
    assert "It does not fit any more" in (await ark.lifeboat.weighed(2))[0] and not how()["weighed"] and not how()["ready"] and ark.given.pull_row(2)["state"] == "open"


@pytest.mark.parametrize("newer", ["more.txt", "index.html"])
async def test_what_was_taken_out_stays_out(aboard, newer):
    """Not by somebody else's asking, not under another title, and not by what was asked before, also if that does not fit any more now. She herself can bring it back."""
    ark = aboard; await aboard_with(ark, "One"); id = ark.lifeboat.here["projects/one"]["work"]; (ark.paths.works / str(id) / newer).write_text("more"); await boat(ark, "qwen", do="propose", number=id); assert waits(ark, 2) == {"gemma"}; await nods(ark, "gemma", 2)
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert r.ok and "Without a yes of yours nothing of it comes in again" in r.text and not lies(ark) and ark.given.pull_row(2)["state"] == "declined" and "does not go into the Life Boat" in heard(ark, "qwen")
    for who, more in (("qwen", {}), ("neon", {"title": "Uno"})): r = await boat(ark, who, do="propose", number=id, **more); assert not r.ok and "would like it to stay aboard" in r.text
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and not waits(ark, 3); await through(ark, 3); assert lies(ark) == {"projects/one": "new"}
    (ark.paths.works / str(id) / "even.txt").write_text("more of it"); r = await boat(ark, "gemma", do="propose", number=id); assert r.ok, r.text
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert "Your pull request 4, \"One\", would have brought it back, so that is withdrawn." in r.text and ark.given.pull_row(4)["state"] == "withdrawn", r.text


async def test_what_was_taken_out_while_the_ship_cannot_look(aboard, monkeypatch):
    """Then it goes by the name that it has given to her other request itself. That one would have brought it back."""
    ark = aboard; await aboard_with(ark, "One"); id = ark.lifeboat.here["projects/one"]["work"]; (ark.paths.works / str(id) / "even.txt").write_text("more of it"); await boat(ark, "gemma", do="propose", number=id); other = await boat(ark, "gemma", do="propose", number=hang(ark, "gemma", "Two", {"index.html": "<p>two</p>"})); assert other.ok
    async def no(*a, **k): raise NotNow("It takes too long.")
    monkeypatch.setattr(ark.given.harbour, "cargo", no); r = await boat(ark, "gemma", do="take_out", piece="one"); assert r.ok and "Your pull request 2, \"One\", would have brought it back, so that is withdrawn." in r.text
    assert [ark.given.pull_row(n)["state"] for n in (2, 3)] == ["withdrawn", "open"]


async def test_the_ship_looks_just_while_she_takes_it_out(aboard, monkeypatch):
    """It does that every minute. Then her other request is withdrawn by that already, and she hears of it all the same."""
    ark = aboard; await aboard_with(ark, "One"); id = ark.lifeboat.here["projects/one"]["work"]; (ark.paths.works / str(id) / "even.txt").write_text("more of it"); await boat(ark, "gemma", do="propose", number=id); take = ark.given.harbour.take
    async def looks_first(*a, **k): await ark.lifeboat.look(); return await take(*a, **k)
    monkeypatch.setattr(ark.given.harbour, "take", looks_first); r = await boat(ark, "gemma", do="take_out", piece="one"); assert r.ok and not lies(ark) and ark.given.pull_row(2)["state"] == "withdrawn"
    assert "Your pull request 2, \"One\" (LIFEBOAT), is withdrawn, because you would like it to stay aboard" in heard(ark, "gemma") and "pull request 2" not in r.text, "once is enough"


async def test_what_the_captain_has_taken_out(aboard):
    """Then nobody else takes it in again: that is for the captain to say, whoever proposes it and under whatever name. With their yes it is over."""
    ark = aboard; await aboard_with(ark, "One"); id = ark.lifeboat.here["projects/one"]["work"]; await do(ark, "boat_take_out", folder="projects/one"); assert not lies(ark); n = {s: heard(ark, s) for s in ("claude", "neon", "astra")}
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and "The captain has said no to \"One\" before, or has taken it out of the Life Boat. So this time the captain decides." in r.text and "a senior who has not" not in r.text and n == {s: heard(ark, s) for s in n} and not ark.lifeboat.for_her(ark.seats["claude"])
    assert "this time the captain decides" in (await boat(ark, "claude")).text and "the captain decides" in (await pull(ark, "claude", do="look", number=2)).text and "the captain decides" in (await pull(ark, "claude", do="take", number=2)).text and not lies(ark)
    r = await pushes(ark, "qwen", "qwen/a", {"art/uno/card.json": card("Uno", "qwen"), "art/uno/index.html": "<p>One</p>"}, "Uno"); assert "So this time the captain decides" in r.text, "nor in another folder and with another card"
    assert "captain decides" in (v := await do(ark, "pull", id=2))["boat"]["decides"]; await do(ark, "pull_do", id=2, do="take", tip=v["tip"], base=v["base"]); assert lies(ark) == {"projects/one": "new"}
    (ark.paths.works / str(id) / "more.txt").write_text("more"); r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and "captain decides" not in r.text; await through(ark, 4)


async def test_somebody_takes_it_out_while_it_is_sent(aboard, monkeypatch):
    """One after the other. If it has just gone out, she is told that it has."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real, on = h.send, asyncio.Event()
    async def slow(*a): on.set(); await asyncio.sleep(.2); return await real(*a)
    monkeypatch.setattr(h, "send", slow); sent = asyncio.ensure_future(out(ark)); await on.wait(); r = await boat(ark, "gemma", do="take_out", piece="one"); assert (await sent).ok
    assert "cannot be called back" in r.text and "never left" not in r.text and lies(ark) == {"projects/one": "gone"} and len(told(ark, "out")) == 1 and "Out there it can still be seen" in heard(ark, "neon")


async def test_the_captain_undoes_it_while_it_is_sent(aboard, monkeypatch):
    """What was turned back does not go out with what was looked at before."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.write
    async def between(b, what, *refs):
        if "refs/ark/next" in refs: monkeypatch.setattr(h, "write", real); await do(ark, "pull_do", id=1, do="undo")
        return await real(b, what, *refs)
    monkeypatch.setattr(h, "write", between); r = await out(ark); assert not r.ok and not lies(ark) and not outside(ark, "for-each-ref"), r.text


async def test_it_cannot_be_taken_out_just_now(aboard):
    """The captain is in the middle of something in that very file. Her word counts all the same, also for a newer one that somebody else has proposed, and the captain hears of it."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); (ark.paths.works / "1/index.html").write_text("<p>One, and a second page</p>"); await boat(ark, "neon", do="propose", number=1); await nods(ark, "gemma", 2); assert ark.lifeboat.about(ark.given.pull_row(2), "")["ready"]; (ark.paths.lifeboat / "projects/one/index.html").write_text("half a sentence")
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert not r.ok and "That is for the captain to do, who has heard from the ship that you would like it out" in r.text and "Until then the boat is not sent" in r.text; e, = told(ark, "stuck"); assert e.who == "gemma" and e.data["title"] == "One" and e.data["text"]
    assert ark.given.pull_row(2)["state"] == "declined" and "Gemma-chan would like it to stay aboard" in heard(ark, "neon"); r = await out(ark); assert not r.ok and "would like it to stay aboard" in r.text and not outside(ark, "for-each-ref")
    git(ark.paths.lifeboat, "checkout", "-q", "--", "projects/one/index.html"); assert (await boat(ark, "gemma", do="take_out", piece="one")).ok and not lies(ark)


async def test_nobody_sends_what_she_has_not_looked_at(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); r = await boat(ark, "claude", do="send", commit=ark.lifeboat.tip); assert not r.ok and "Look first at what would go out" in r.text
    assert (await boat(ark, "neon", do="look")).ok and not (await boat(ark, "claude", do="send", commit=ark.lifeboat.tip)).ok and not outside(ark, "for-each-ref"), "that somebody else has looked does not count"
    await boat(ark, "claude", do="look"); await aboard_with(ark, "Two"); r = await boat(ark, "claude", do="send", commit=ark.lifeboat.tip); assert not r.ok and "Look first" in r.text; assert (await out(ark)).ok
    with pytest.raises(NotNow, match="senior crew sends"): await ark.lifeboat.send("gemma", ark.lifeboat.tip)          # the tool says so as well, but it is not the wall


async def test_it_is_told_only_once(aboard, monkeypatch):
    """The captain looks at the boat in the very moment in which it gets through, and so both of them find out."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def send(b, url, commit): await real(b, url, commit); await ark.lifeboat.before("captain"); assert len(told(ark, "sent")) == 1
    with monkeypatch.context() as m: m.setattr(h, "send", send); r = await out(ark)
    assert r.ok and len(told(ark, "sent")) == 1 and heard(ark, "gemma").count("is out in the world now") == 1 and lies(ark) == {"projects/one": "out"}


async def test_what_goes_out_is_what_lies_here(aboard, monkeypatch):
    """The ship puts it together anew for the way out. If it were ever something else than what was looked at, nothing would go."""
    ark = aboard; b = ark.lifeboat; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two")
    with monkeypatch.context() as m: real = b._steps; m.setattr(b, "_steps", lambda who, w: real(who, w | {"goes": w["goes"][:1]})); r = await out(ark); assert not r.ok and "is not what lies here" in r.text and not outside(ark, "for-each-ref") and lies(ark) == {"projects/one": "new", "projects/two": "new"}
    assert (await out(ark)).ok and lies(ark) == {"projects/one": "out", "projects/two": "out"}


async def test_a_newer_one(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); assert waits(ark) == {"qwen"}; await nods(ark, "qwen"); await through(ark, 1); await out(ark)
    r = await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); assert not r.ok and "already" in r.text
    (ark.paths.works / str(id) / "index.html").write_text("<p>2</p>"); r = await boat(ark, "gemma", do="propose", number=id, title="Better frog", with_whom=["Qwen"]); assert r.ok and "projects/frog" in r.text, "it keeps its place"
    await nods(ark, "qwen", 2); await through(ark, 2); assert "An earlier one has been out in the world already, and this one goes with the next sending" in heard(ark, "gemma") and "will ever have seen it" not in heard(ark, "gemma").rpartition("Claude has taken")[2]
    assert lies(ark) == {"projects/frog": "changed"} and (await out(ark)).ok
    assert outside(ark, "log", "--format=%an|%s|%(trailers:key=Co-authored-by,valueonly,separator=%x2C)", "-1", "main~1") == "Gemma-chan|Better frog, a project by Gemma-chan and Qwen: a newer one|Qwen <qwen@stasis.ark>"
    assert set(outside(ark, "log", "--format=%ad", "--date=format:%z", "main").split()) == {"+0000"} and outside(ark, "show", "main:projects/frog/index.html") == "<p>2</p>"


async def test_the_line_breaks(aboard, monkeypatch):
    """It is put together once, and what did not get through goes with the next try. Nothing goes twice."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def cut(*a): raise NotNow("The address cannot be reached just now.")
    monkeypatch.setattr(h, "send", cut); r = await out(ark); assert not r.ok and "cannot be reached" in r.text and lies(ark) == {"projects/one": "new"} and not outside(ark, "for-each-ref"); first = ark.store.get("lifeboat:ready")["commit"]
    await ark.lifeboat.refresh(); monkeypatch.setattr(h, "send", real); assert "projects/one" in (await boat(ark, "neon", do="look")).text and (await out(ark, "neon")).ok and outside(ark, "rev-parse", "main") == first and "already" in (await out(ark)).text


async def test_the_same_commit_once_more(aboard, monkeypatch):
    """Nothing has changed since she looked, but for what the ship has put together itself."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send; await boat(ark, "claude", do="look"); commit = ark.lifeboat.tip
    async def cut(*a): raise NotNow("The address cannot be reached just now.")
    monkeypatch.setattr(h, "send", cut); assert not (await boat(ark, "claude", do="send", commit=commit)).ok; monkeypatch.setattr(h, "send", real); r = await boat(ark, "claude", do="send", commit=commit); assert r.ok and lies(ark) == {"projects/one": "out"}, r.text


@pytest.mark.parametrize("found", ["by looking", "by sending", "by taking out", "in the captain's hands"])
async def test_it_got_through_all_the_same(aboard, monkeypatch, found):
    """The line broke after the last word. As soon as the ship finds that out it is told, once, and nothing goes twice."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def cut(*a): await real(*a); raise NotNow("The line broke.")
    monkeypatch.setattr(h, "send", cut); assert not (await out(ark)).ok and outside(ark, "for-each-ref") and lies(ark) == {"projects/one": "new"} and not told(ark, "sent") and "out in the world now" not in heard(ark, "gemma"); monkeypatch.setattr(h, "send", real)
    if found == "by looking": assert "already" in (await boat(ark, "neon", do="look")).text
    if found == "by sending": assert "Claude sent it" in (await out(ark, "neon")).text
    if found == "by taking out": r = await boat(ark, "gemma", do="take_out", piece="one"); assert "cannot be called back" in r.text and lies(ark) == {"projects/one": "gone"} and told(ark, "out")
    if found == "in the captain's hands": await do(ark, "boat_address", url=ark.url)
    e, = told(ark, "sent"); assert e.who == "claude" and e.data["titles"] == ["One"] and heard(ark, "gemma").count("out in the world now") == 1 and (found == "by taking out" or lies(ark) == {"projects/one": "out"})
    await boat(ark, "astra", do="look"); assert len(told(ark, "sent")) == 1 and len(outside(ark, "log", "--format=%s", "main").splitlines()) == 2


async def test_another_address(aboard, tmp_path):
    """What was sent to the first one may still be there, whatever becomes of the boat, and she is told so."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); await out(ark); new = tmp_path / "second.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", new], check=True)
    await do(ark, "boat_address", url=""); t = (await boat(ark, "gemma")).text; assert "no address in the world any more" in t and "may still be out there" in t and "has no address any more" in (await boat(ark, "claude", do="look")).text and lies(ark) == {"projects/one": "out"}
    await do(ark, "boat_address", url=f"file://{new}"); assert lies(ark) == {"projects/one": "new"} and ark.lifeboat.here["projects/one"]["once"] == ark.url; await aboard_with(ark, "Two")
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert "it was sent to an earlier one" in r.text and "/outside" in r.text and "never left" not in r.text; r = await boat(ark, "gemma", do="take_out", piece="two"); assert "never left the ship" in r.text
    await aboard_with(ark, "Three"); await out(ark); await do(ark, "boat_address", url=ark.url); assert lies(ark) == {"projects/three": "new", "projects/one": "gone"} and "once" in ark.lifeboat.here["projects/three"] and "once" not in ark.lifeboat.here["projects/one"], "and the first one is known again"


async def test_what_was_gone_from_there_already(aboard, tmp_path):
    """It had been taken out, and with the next sending it was gone out there, too. By the time that the boat gets another address only the history of the first one knows it, and that anybody can read."""
    ark = aboard; new = tmp_path / "second.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", new], check=True); await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two"); await out(ark); assert (await boat(ark, "gemma", do="take_out", piece="one")).ok; await out(ark); assert lies(ark) == {"projects/two": "out"}
    await do(ark, "boat_address", url=f"file://{new}"); await aboard_with(ark, "One", "Three"); r = await boat(ark, "gemma", do="take_out", piece="one"); assert f"it was sent to an earlier one, {ark.url.removesuffix('.git')}" in r.text and "never left" not in r.text; r = await boat(ark, "gemma", do="take_out", piece="three"); assert "never left the ship" in r.text


async def test_something_else_is_out_there(aboard, tmp_path):
    ark = aboard; other = tmp_path / "other"; subprocess.run(["git", "init", "-q", "-b", "main", other], check=True); (other / "a").write_text("a"); git(other, "add", "-A"); git(other, "-c", "user.name=X", "-c", "user.email=x@y", "commit", "-qm", "theirs"); git(other, "push", "-q", str(ark.out), "main")
    with pytest.raises(NotNow, match="did not come from here"): await do(ark, "boat_address", url=ark.url)
    for bad in ("https://name:secret@example.org/x/y", "git@example.org:x/y", "http://example.org/x/y"):
        with pytest.raises(NotNow, match="no address that the ship can use"): await do(ark, "boat_address", url=bad)
    with pytest.raises(web.No): await do(ark, "settings", lifeboat="file:///somewhere")
    assert not ark.lifeboat.address; git(ark.out, "update-ref", "-d", "refs/heads/main"); await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); assert (await out(ark)).ok
    clone = tmp_path / "clone"; subprocess.run(["git", "clone", "-q", ark.out, clone], check=True); (clone / "b").write_text("b"); git(clone, "add", "-A"); git(clone, "-c", "user.name=X", "-c", "user.email=x@y", "commit", "-qm", "by hand, out there"); git(clone, "push", "-q"); await aboard_with(ark, "Two")
    r = await out(ark); assert not r.ok and "writes over nothing" in r.text and "pull --no-rebase" in r.text and "by hand" in outside(ark, "log", "--format=%s", "main")
    git(ark.paths.lifeboat, "pull", "-q", "--no-rebase", "--no-edit", str(ark.out), "main"); await ark.lifeboat.look(); assert (await out(ark)).ok and "projects/two/card.json" in (there := outside(ark, "ls-tree", "-r", "--name-only", "main")).split() and "b" in there.split()


async def test_what_the_captain_lays_in_there_by_hand(aboard):
    """Past everybody. At the way out it is looked at all the same."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); ark.store.insert("diary", ts=1.0, who="gemma", day="2027-01-02", summary="", text="Tonight I counted every star that I could see from the garden.")
    (ark.paths.lifeboat / "stories/hers").mkdir(parents=True); (ark.paths.lifeboat / "stories/hers/a.md").write_text("Tonight I counted every star that I could see."); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    assert "has been asked" not in (await boat(ark, "qwen", do="look")).text and not heard(ark, "gemma"), "somebody who cannot send it only looks"
    r = await boat(ark, "claude", do="look"); assert "\"hers\" waits for a yes from Gemma-chan" in r.text and "has been asked by the ship" in r.text and "diary" not in r.text and "lies in the Life Boat already" in heard(ark, "gemma"), "nobody has to run into it first"
    r = await out(ark); assert not r.ok and "waits for a yes from Gemma-chan" in r.text and not outside(ark, "for-each-ref")
    assert "does not go out like this" in (await boat(ark, "gemma", do="no", number=0)).text and not (await out(ark)).ok and heard(ark, "gemma").count("lies in the Life Boat already") == 1
    r = await boat(ark, "gemma", do="yes", number=0); assert not r.ok and "from your diary: \"Tonight I counted" in r.text, "she has said no without looking, and a yes counts only for what she has read"
    assert (await boat(ark, "gemma", do="yes", number=0)).ok and (await out(ark)).ok and "stories/hers/a.md" in outside(ark, "ls-tree", "-r", "--name-only", "main")


async def test_what_may_never_go_out_and_was_laid_in_by_hand(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); top = ark.paths.lifeboat; at = top / "stories/mine"
    async def lay(said): git(top, "add", "-A"); git(top, "commit", "-qm", said); await ark.lifeboat.look()
    at.mkdir(parents=True); (at / "a.md").write_text("By Robin Harbottle, who has not thought of it."); await lay("By hand")
    r = await out(ark); assert not r.ok and "waits for a yes from the captain" in r.text and not outside(ark, "for-each-ref"); q, = web.state(ark)["boat"]["asks"]; assert q["id"] == 0 and "Robin Harbottle" in q["why"][0]; await captain(ark, id=0)
    (at / "b.md").symlink_to("/etc/hostname"); await lay("A link"); r = await out(ark); assert not r.ok and "is a link" in r.text and not outside(ark, "for-each-ref")
    (at / "b.md").unlink(); await lay("No link"); assert (await out(ark)).ok and "stories/mine/a.md" in outside(ark, "ls-tree", "-r", "--name-only", "main")


# ---- a place aboard ------------------------------------------------------------------------------
async def test_it_is_everybodys(aboard):
    ark = aboard; g = await ark.lifeboat.home(); assert {w for w, m in g["to"].items() if m == "commit"} == {"claude", "neon", "astra"} and g["to"]["gemma"] == "propose" and not web.state(ark)["given"]
    for change in (ark.given.take_back(g["id"]), ark.given.regive(g["id"], {"gemma": "look"})):
        with pytest.raises(NotNow, match="everybody's"): await change
    assert "The Life Boat, from where things go out" in ark.given._front("qwen") and "Nothing of the captain's" in ark.given._front("qwen") and ark.given._find("qwen", "LifeBoat")[1] == "propose"
    t = (await pull(ark, "qwen")).text; assert "Open to everybody is the Life Boat" in t and "The captain has opened to you" not in t
    assert (await boat(ark, "gemma")).text.startswith("Nothing lies in the Life Boat yet.") and web.state(ark)["boat"]["there"]


async def test_the_next_day(aboard, tmp_path, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); await out(ark); boat_ = type(ark.lifeboat)(ark); boat_.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"])
    assert {at: p["is"] for at, p in boat_.here.items()} == {"projects/one": "out"} and boat_.tip == ark.lifeboat.tip
    shutil.move(ark.paths.lifeboat, tmp_path / "elsewhere"); ark.paths.lifeboat = tmp_path / "elsewhere"; boat_ = type(ark.lifeboat)(ark); assert (await boat_.home())["path"] == str(tmp_path / "elsewhere") and await boat_.refresh() and list(boat_.here) == ["projects/one"], "the ship's data have moved"
    shutil.rmtree(tmp_path / "elsewhere")
    with pytest.raises(NotNow, match=f"git clone {re.escape(ark.url)}"): await boat_.home()          # and nobody builds an empty one in its place


async def test_a_no_stays_between_the_two(aboard):
    """Who said it is told to whoever had asked, and to nobody else: not on the page, not in the record, and nobody is asked again by a side door."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await boat(ark, "gemma", do="no", number=1)
    e = next(e for e in ark.store.last_events(50, ["pull"]) if e.data["do"] == "declined"); assert e.who is None and "gemma" not in json.dumps(e.dict())
    for who in ("captain", "claude", "qwen"):
        with pytest.raises(NotNow, match="Nobody asks twice"): await ark.given.act(1, "reopen", who)
    assert heard(ark, "gemma").count("would like to put") == 1 and ark.given.pull_row(1)["state"] == "declined"
    assert not (await boat(ark, "gemma", do="yes", number=1)).ok and "your yes counts" in (await boat(ark, "gemma", do="yes", number=1)).text, "the first time she only reads what it is about"; r = await boat(ark, "qwen", do="propose", number=id); assert r.ok and not waits(ark, 2)          # and she may think otherwise tomorrow
    assert (await pull(ark, "neon", do="look", number=2)).ok and (await pull(ark, "neon", do="decline", number=2)).ok and web.state(ark)["pulls"][0]["by"] == "neon", "what a senior decides, everybody may know"


async def test_the_captains_no(aboard):
    ark = aboard; r = await story(ark, "qwen", "Made for Harbottle."); assert waits(ark) == {"captain"}; await captain(ark, False); assert web.state(ark)["pulls"][0]["by"] == "captain" and "Captain would like \"A story\" to stay aboard" in heard(ark, "qwen")
    assert not (await story(ark, "qwen", "Made for Harbottle.")).ok; await do(ark, "pull_do", id=1, do="reopen"); assert waits(ark) == {"captain"}, "whoever opens it again is asked anew"
    await captain(ark); await through(ark, 1)
    await do(ark, "pull_do", id=1, do="undo"); assert not lies(ark) and ark.given.pull_row(1)["state"] == "open", "and it lies there no more"; assert "the Life Boat is as it was before" in heard(ark, "qwen")
    await pull(ark, "claude", do="look", number=1); assert "The captain has undone it before" in (await pull(ark, "claude", do="take", number=1)).text


async def test_what_is_told_of_it(aboard):
    """On her page in the morning, with a horn for those who are up, and in the logbook."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); page = lambda who: ark.lifeboat.for_her(ark.seats[who])
    assert "\"Moon frog\", from Qwen. \"Moon frog\" is yours, or partly yours." in page("gemma") and not page("claude") and page("gemma") in memory.waking_page(ark, ark.seats["gemma"])
    await nods(ark, "gemma"); assert not page("gemma") and "1. \"Moon frog\", from Qwen" in page("claude") and not page("qwen"); await through(ark, 1); assert not page("neon")
    await do(ark, "boat_address", url=ark.url); ark.seats["qwen"].state = ark.seats["gemma"].state = "awake"; await out(ark); assert "A long, low horn: Claude has sent the Life Boat out into the world, with \"Moon frog\" in it" in heard(ark, "qwen") and "horn" not in heard(ark, "gemma") and "\"Moon frog\" is out in the world now" in heard(ark, "gemma")
    day = logbook.day(ark, time.strftime("%Y-%m-%d")); assert "Claude sent the Life Boat out into the world, with \"Moon frog\"." in day["line"] and [e["data"]["do"] for e in day["events"] if e["type"] == "boat"] == ["sent"]
    assert {e["room"] for e in logbook.find(ark, "frog", room="lifeboat")["events"]} == {"lifeboat"} and "with \"Moon frog\"" in logbook.for_her(ark, ark.seats["neon"], 0.0) and "Life Boat out" not in logbook.for_her(ark, ark.seats["gemma"], 0.0)
    await story(ark, "neon", "Made for Harbottle."); door = logbook.while_away(ark, 1.0); assert {"kind": "pull", "id": 2, "title": "A story", "who": "neon", "asks": True} in door["cards"] and "Moon frog" in door["days"][-1]["line"]


async def test_nobody_hears_of_what_never_left(aboard):
    ark = aboard; await aboard_with(ark, "Three"); await boat(ark, "gemma", do="take_out", piece="three"); assert not ark.store.last_events(50, ["boat"]) and "out of the Life Boat" not in heard(ark, "claude") + heard(ark, "neon")


# ---- the captain, and whoever comes by with git ---------------------------------------------------
async def test_the_captains_view(aboard):
    ark = aboard; assert web.state(ark)["boat"] == {"address": "", "there": False, "at": str(ark.paths.lifeboat), "tip": "", "out": None, "been": False, "pieces": [], "asked": [], "waits": {}, "asks": [], "licences": lifeboat.LICENCES} and not ark.paths.lifeboat.exists()
    id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>", "cover.png": PNG}); r = await do(ark, "boat_propose", work=id, about="A little snow for everybody."); assert r["id"] == 1 and "without a yes from Gemma-chan" in " ".join(r["said"]) and web.state(ark)["boat"]["waits"] == {1: ["gemma"]}
    it, = web.state(ark)["boat"]["asked"]; assert (it["work"], it["folder"], it["title"], it["words"], it["license"]) == (id, "projects/snow-globe", "Snow globe", "A little snow for everybody.", lifeboat.AGPL), "what they have said once stands in the form the next time"
    await nods(ark, "gemma"); assert not web.state(ark)["boat"]["waits"] and (await do(ark, "pull", id=1))["boat"] == {"waits": [], "asks": [], "ts": 0, "mere": False, "never": [], "decides": "", "weighed": True, "ready": True, "terms": [f"It goes out under {lifeboat.AGPL}, like everything there for which nothing else is stated."]}; await do(ark, "pull_do", id=1, do="take", tip=ark.given.pull_row(1)["tip"], base=(await do(ark, "pull", id=1))["base"])
    assert not web.state(ark)["boat"]["asked"]; p, = web.state(ark)["boat"]["pieces"]; assert (p["folder"], p["title"], p["is"], p["cover"], p["work"], p["words"], p["makers"]) == ("projects/snow-globe", "Snow globe", "new", "cover.png", id, "A little snow for everybody.", [{"id": "gemma", "name": "Gemma-chan"}])
    assert mirror.day(ark, "lifeboat") == {"boat": [{"aboard": f"projects/snow-globe?{p['tree'][:9]}"}]}, "a photograph shows what the page shows"
    await do(ark, "boat_address", url=ark.url); w = await do(ark, "boat_look"); assert [g["title"] for g in w["goes"]] == ["Snow globe"] and w["never"] == w["held"] == [] and w["rest"] == ["LICENSE", "README.md"], w
    with pytest.raises(NotNow, match="changed since you looked"): await do(ark, "boat_send", commit="0" * 40)
    assert (await do(ark, "boat_send", commit=w["commit"])) == {"n": 1, "address": ark.url} and web.state(ark)["boat"]["out"]["by"] == "captain" and "\"Snow globe\" is out in the world now" in heard(ark, "gemma")
    author = outside(ark, "log", "--format=%an <%ae> %cn", "-1", "main~1"); assert author == "Gemma-chan <gemma@stasis.ark> The captain"
    await do(ark, "boat_address", url=""); assert not ark.lifeboat.address
    with pytest.raises(NotNow, match="no address"): await do(ark, "boat_look")


async def test_what_she_has_said_once(aboard):
    """She proposes it once more, as the ship says she can, and says only where it lies. Whoever has made it with her is on the card as before, and is asked as before."""
    ark = aboard; ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp", **a))[1]
    async def card(id): c = (await ark.lifeboat._in(ark.given.pull_row(id)["tip"]))[0]["stories/the-carp"]; return [m["id"] for m in c["makers"]], c["words"]
    r = await ask("The carp swam upstream.", with_whom=["Gemma"], about="For later."); assert r.ok and "with a card that says who has made it: you and Gemma-chan. " in r.text and r.text.endswith("or you propose it once more. What you do not say again then stays as it is on the card.") and waits(ark) == {"gemma"}
    r = await ask("The carp swam upstream, slowly."); assert "you and Gemma-chan. " in r.text and waits(ark) == {"gemma"} and await card(1) == (["qwen", "gemma"], "For later."); await nods(ark, "gemma"); await through(ark, 1)
    r = await ask("The carp swam upstream, very slowly."); assert "you and Gemma-chan. " in r.text and waits(ark, 2) == {"gemma"} and await card(2) == (["qwen", "gemma"], "For later."), "nor does it fall off when a newer one comes"
    r = await ask("The carp swam upstream, very slowly.", with_whom=["Neon"], about="For Neon."); assert "you and Neon. " in r.text and await card(2) == (["qwen", "neon"], "For Neon.") and waits(ark, 2) == {"gemma", "neon"}, "until she says something else. And whoever stands on the card in the boat is still asked"
    r = await ask("The carp swam upstream, very slowly.", with_whom=[]); assert "who has made it: you. " in r.text and await card(2) == (["qwen"], "For Neon.")


async def test_by_its_number_it_is_the_same_one(aboard):
    """A piece from the gallery that got another name there, and lies in another place than such pieces mostly do. The next time she says only the number."""
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}, note="A frog."); ask = lambda n, **a: ((ark.paths.works / str(id) / "index.html").write_text(f"<p>{n}</p>"), boat(ark, "gemma", do="propose", number=id, **a))[1]; row = lambda: [(p["id"], p["title"], p["branch"]) for p in ark.given._asked_for(ark.lifeboat.row()["id"])]
    async def card(id): c, = (await ark.lifeboat._in(ark.given.pull_row(id)["tip"]))[0].values(); return c["title"], c["words"]
    await ask(1, title="Better frog", kind="art"); assert await card(1) == ("Better frog", "A frog."); await ask(2); assert row() == [(1, "Better frog", "gemma/art/better-frog")] and await card(1) == ("Better frog", "A frog."); await through(ark, 1)
    r = await ask(3, about="It jumps."); assert "\"Better frog\" for the Life Boat, in art/better-frog, " in r.text and await card(2) == ("Better frog", "It jumps."); r = await ask(4, kind="story", title="Best frog"); assert row() == [(2, "Best frog", "gemma/art/better-frog")], "where it lies in the boat it stays"
    await through(ark, 2); its, readme = ((ark.paths.lifeboat / "art/better-frog" / n).read_text() for n in ("card.json", "README.md")); assert json.loads(its)["kind"] == "art" and "A piece of art by Gemma-chan" in readme, "and is what the folder says"


async def test_what_somebody_else_has_said_about_it(aboard):
    """What stands in the request of another one is not hers, nor what stands in one that is over."""
    ark = aboard; ask = lambda who, text, **a: (desk(ark, who, {"story.md": text}), boat(ark, who, do="propose", path="~/it", kind="story", title="The carp", **a))[1]
    await ask("qwen", "The carp swam upstream.", about="Hers.", license="MIT"); assert not web.state(ark)["boat"]["asked"], "and the captain has asked for nothing"
    r = await ask("neon", "Another carp swam upstream."); assert r.ok and "in stories/the-carp-2, " in r.text and f"It goes out under {lifeboat.AGPL}" in r.text and "Hers." not in json.dumps((await ark.lifeboat._in(ark.given.pull_row(2)["tip"]))[0]), "a story of the same name is another story"; await pull(ark, "neon", do="withdraw", number=2)
    await pull(ark, "qwen", do="withdraw", number=1); r = await ask("qwen", "The carp swam upstream."); assert "in stories/the-carp, " in r.text and f"It goes out under {lifeboat.AGPL}" in r.text, "what she has taken back is over"
    await pull(ark, "qwen", do="withdraw", number=3); await pushes(ark, "neon", "neon/fish", {"stories/the-carp/card.json": json.dumps({"title": "The carp", "makers": [{"id": "neon"}, {"id": "qwen"}], "license": "MIT"}), "stories/the-carp/story.md": "A third one."}, "Fish"); r = await ask("qwen", "The carp swam upstream."); assert "made it: you. " in r.text and f"It goes out under {lifeboat.AGPL}" in r.text, "nor does the one that she has made with git"


async def test_her_name_stays_on_the_card(aboard):
    """Somebody who has made it with her is not aboard any more. The ship does not know what she was called, but the card does."""
    ark = aboard; desk(ark, "qwen", {"story.md": "One."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp", with_whom=["Gemma"]); await nods(ark, "gemma"); await through(ark, 1); ark.seats = {k: s for k, s in ark.seats.items() if k != "gemma"}
    desk(ark, "qwen", {"story.md": "Two."}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp"); assert "you and Gemma-chan. " in r.text and [m["name"] for m in (await ark.lifeboat._in(ark.given.pull_row(2)["tip"]))[0]["stories/the-carp"]["makers"]] == ["Qwen", "Gemma-chan"], r.text


async def test_the_captain_clears_a_line(aboard):
    """What stands in the form is what goes onto the card, also if nothing stands there."""
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}, note="A frog."); words = lambda: web.state(ark)["boat"]["asked"][0]["words"]; await do(ark, "boat_propose", work=id); assert words() == "A frog."; await do(ark, "boat_propose", work=id, about="It jumps."); assert words() == "It jumps."; await do(ark, "boat_propose", work=id, license="MIT"); assert words() == "It jumps."; await do(ark, "boat_propose", work=id, about=""); assert words() == ""


async def test_the_picture_on_the_front(aboard):
    """Only a picture, and only of something that lies there."""
    ark = aboard; ark.port = unused_port(); await aboard_with(ark, "One"); it = ark.lifeboat.here["projects/one"]
    async with TestClient(TestServer(web.make_app(ark), host="127.0.0.1", port=ark.port)) as c:
        assert (await c.get("/aboard/projects/one")).status == 404
        (ark.paths.lifeboat / "projects/one/cover.png").write_bytes(PNG); it["cover"] = "cover.png"; r = await c.get("/aboard/projects/one"); assert r.status == 200 and r.content_type == "image/png" and await r.read() == PNG
        (ark.paths.lifeboat / "projects/one/cover.svg").write_text("<svg/>"); it["cover"] = "cover.svg"; assert (await c.get("/aboard/projects/one")).status == 404
        (ark.paths.lifeboat / "projects/one/cover.jpg").symlink_to("/etc/hostname"); it["cover"] = "cover.jpg"; assert (await c.get("/aboard/projects/one")).status == 404 == (await c.get("/aboard/projects/two")).status == (await c.get("/aboard/projects/%2e%2e%2f%2e%2e")).status


def test_an_address():
    ok = lambda v: config.fit({"lifeboat": v}); real = re.compile(r"https://[A-Za-z0-9.-]+(?::\d+)?(?:/[\w.~-]+){1,6}"); assert config.ADDRESS.pattern == real.pattern
    assert ok("https://github.com/somebody/LIFEBOAT") and ok("https://example.org/a/b.git") and ok("") == {"lifeboat": ""}
    for bad in ("https://name:word@github.com/a/b", "https://token@github.com/a/b", "http://github.com/a/b", "git@github.com:a/b", "ssh://git@github.com/a/b", "https://github.com", "https://github.com/a/b?x=1", "https://github.com/a/b#x", "file:///tmp/x", "--upload-pack=x", 7): assert not ok(bad), bad


def card(title="Two hands", *makers, **more): return json.dumps({"title": title, "makers": [{"id": m} if isinstance(m, str) else m for m in makers], **more})


async def test_a_card_by_hand(aboard):
    """Whoever comes with git writes her card herself. Whose it is stands there, and whoever stands there is asked."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("Two \u202ehands", "qwen", {"id": "neon", "name": "Neon"}), "art/two/a.txt": "hello\n"}, "Two hands"); assert r.ok and waits(ark) == {"neon"} and "\"Two hands\" is yours" in why(ark, "neon"), r.text
    await nods(ark, "neon"); await through(ark, 1); assert [m["name"] for m in ark.lifeboat.here["art/two"]["makers"]] == ["qwen", "Neon"]
    await pushes(ark, "qwen", "qwen/c", {"art/two/a.txt": "changed\n"}, "Changed"); assert waits(ark, 2) == {"neon"}, "a change to what is there already concerns whoever stands on its card"
    r = await pushes(ark, "qwen", "qwen/d", {"art/two/card.json": card("Mine", "qwen")}, "Mine"); assert waits(ark, 3) == {"neon"}, "nor can anybody be taken off a card in silence"
    r = await pushes(ark, "qwen", "qwen/e", {"README.md": "# LIFEBOAT\n"}, "The front"); assert r.ok and not waits(ark, 4)
    r = await pushes(ark, "qwen", "qwen/f", {f"art/two/{n}": None for n in ("card.json", "a.txt")}, "Away"); assert r.ok and "cannot go out" not in r.text and waits(ark, 5) == {"neon"} and "would be taken out" in why(ark, "neon", 5), "and a piece can go as a whole"


@pytest.mark.parametrize("text, said", [
    ("[1, 2", "is no card that the ship can read"), ("[]", "is no card that the ship can read"), (card("Long", "qwen", words="long " * 1700), "of at most 8000 letters"), (card("Nobody"), "has to say who has made it"), (card("Odd", "qwen", {"no": 1}), "has to say who has made it"), (card("All", *["qwen"] * 21), "has to say who has made it"),
    (card("Who", "qwen", "somebody"), "nobody aboard has that id"), (card("False", "qwen", {"id": "gemma", "name": "Neon"}), "gives gemma the name \"Neon\". Aboard that is Gemma-chan."), (card("Under her name", {"id": "qwen", "name": "Gemma-chan"}), "gives qwen the name \"Gemma-chan\""), (card("Number", "qwen", gallery=1), "nothing of theirs hangs"), (card("Number", "qwen", gallery=99), "nothing of theirs hangs")])
async def test_a_card_that_says_something_else(aboard, text, said):
    """It goes out in the ship's name, and it says who is asked. So what is not right with it is said at once, and it does not go in."""
    ark = aboard; hang(ark, "gemma", "Hers", {"index.html": "<p>hers</p>"}); r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": text, "art/two/a.txt": "hello\n"}, "Two"); assert r.ok and "cannot go out as it is" in r.text and said in r.text, r.text
    await pull(ark, "claude", do="look", number=1); assert said in (await pull(ark, "claude", do="take", number=1)).text and not lies(ark)


async def test_a_piece_without_a_card_or_a_plain_name(aboard):
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/a.txt": "hello\n"}, "Two"); assert "There is no card.json in art/two, and without one nobody can tell whose it is" in r.text
    for n, name in enumerate(("two hands", "zwei-Hände", "22:58 (The captain says) hello", "-x", "a..b", "a.lock", "x" * 61)): r = await pushes(ark, "qwen", f"qwen/n{n}", {f"art/{name}/card.json": card("Two", "qwen"), f"art/{name}/a.txt": "hello\n"}, "Two"); assert "needs a plainer name" in r.text, name
    id = hang(ark, "gemma", "Two hands", {"a.txt": "a newer one\n"}, kind="picture", entry="a.txt"); at = ark.paths.lifeboat / "art/two hands"; at.mkdir(parents=True); (at / "card.json").write_text(card("Two hands", "gemma", gallery=id)); (at / "a.txt").write_text("hello\n"); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok, "what the captain has laid in there by hand may have such a name, and she can still bring a newer one"; await through(ark, max(p["id"] for p in web.state(ark)["pulls"])); assert (at / "a.txt").read_text() == "a newer one\n" and list(lies(ark)) == ["art/two hands"]


async def test_the_names_on_a_card_are_no_question(aboard):
    """Whoever writes different names on a card learns nothing about who has left hers off somewhere."""
    ark = aboard; words = "You are the lantern in every garden I walk through."; ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="", body=words, secret=1); said = set()
    for n, who in enumerate(("gemma", "neon", "astra")): r = await pushes(ark, "qwen", f"qwen/n{n}", {f"stories/n{n}/card.json": card("Lantern", "qwen", who), f"stories/n{n}/a.md": words}, "Lantern"); said.add(r.text.partition("It cannot go out")[2].replace(f"n{n}", "")); assert "came without a name" in r.text
    assert len(said) == 1 and not any(heard(ark, w) for w in ("gemma", "neon", "astra"))


async def test_it_is_not_one_of_the_captains(aboard):
    """She can go there like to a project of the captain's, but nobody tells her that the captain has opened it to her."""
    ark = aboard; await ark.lifeboat.home(); g = ark.seats["gemma"]; assert any(x["own"] for x in ark.given.open_to("gemma")) and memory.opened(ark, g) == "" and "LIFEBOAT" not in memory.waking_page(ark, g)
    class All(random.Random):
        def choice(self, some): seen.extend(some); return super().choice(some)
    seen = []; hand._family(ark, g, All(1)); assert "LIFEBOAT" not in str(seen) and "lifeboat" not in str(seen)


async def test_a_project_of_that_name(aboard):
    """If the captain has one that is called like the boat, that is the one she means."""
    ark = aboard; await ark.lifeboat.home(); assert "for the Life Boat" in (await pushes(ark, "qwen", "qwen/x", {"README.md": "# LIFEBOAT\n"}, "The front")).text
    top = Path.home() / "life-boat"; top.mkdir(); (top / "a").write_text("a"); [git(top, *args) for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-qm", "x"))]; await do(ark, "open_folder", path="~/life-boat", to={"qwen": "propose"})
    for name in ("life-boat", "Life-Boat"): assert "for life-boat" in (r := await pull(ark, "qwen", do="open", project=name, branch="qwen/x", title="X")).text or "at http://git.ark/life-boat" in r.text or "life-boat" in r.text and "Life Boat" not in r.text, r.text


async def test_both_lists_have_room(aboard):
    """What was decided about the boat does not push the others off the board, nor the other way round."""
    ark = aboard; g = await ark.lifeboat.home(); now = time.time()
    for n in range(25): ark.store.insert("pulls", ts=now, updated=now + n, pushed=now, given=g["id"], name="LIFEBOAT", who="qwen", whom="seniors", title=f"B{n}", text="", branch=f"qwen/{n}", state="taken")
    for n in range(6): ark.store.insert("pulls", ts=now, updated=now - 99, pushed=now, project=1, name="P", who="qwen", whom="gemma", title=f"P{n}", text="", branch=f"qwen/p{n}", state="taken")
    some = [p["title"][0] for p in web.state(ark)["pulls"]]; assert some.count("B") == 20 and some.count("P") == 6


async def test_asked_wherever_she_is(aboard):
    """A very small mind has with her what belongs to the room. If somebody asks for a yes of hers, she can answer from anywhere."""
    ark = aboard; g = ark.seats["gemma"]; g.file.mind.options["tools"] = "room"; g.room = "garden"; has = lambda: "lifeboat" in {t.name for t in ark.tools.for_seat(g)}
    id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); assert not has(); await boat(ark, "qwen", do="propose", number=id); assert has() and g.catch_up() and (await boat(ark, "gemma", do="yes", number=1)).ok and not has()
    for room in ("gallery", "lifeboat"): g.room = room; assert has()


async def test_two_at_the_same_time(aboard):
    """A no and a taking in, in the same moment: one of them is first, and either way it is true afterwards."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma"); await pull(ark, "claude", do="look", number=1); await do(ark, "boat_address", url=ark.url)
    took, said = await asyncio.gather(pull(ark, "claude", do="take", number=1), boat(ark, "gemma", do="no", number=1)); assert said.ok
    if took.ok: assert lies(ark) == {"projects/moon-frog": "new"} and "does not go out like this" in said.text; r = await out(ark); assert not r.ok and "would like it to stay aboard" in r.text and not outside(ark, "for-each-ref")
    else: assert not lies(ark) and "stays aboard" in said.text
    ids = [hang(ark, "gemma", f"N{n}", {"index.html": f"<p>{n}</p>"}) for n in range(5)]; rs = await asyncio.gather(*(boat(ark, "gemma", do="propose", number=i) for i in ids)); assert all(r.ok for r in rs) and len({r.text[:16] for r in rs}) == 5 and len(await ark.given.harbour.branches(ark.given._berth(ark.lifeboat.row()), "gemma")) == 5
