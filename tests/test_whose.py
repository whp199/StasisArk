"""Whose something is, by whatever way it comes: by its number or from her desk, with git, under another licence, in another piece, or once more after it was taken out. And that her last word about it is the one that counts."""

import asyncio
import json

import pytest
from afloat import PNG, aboard, boat, captain, desk, do, git, hang, heard, lies, needed, nods, out, outside, pull, pushes, story, through, waits, why  # noqa: F401

from stasisark import lifeboat
from stasisark.known import git_name
pytestmark = needed
AGPL, OURS = lifeboat.AGPL, (lifeboat.PACKAGE.parent / "LICENSE").read_text()
STARS, MOON = "Tonight I counted every star that I could see from the garden.", "The moon came up behind the chimney and stayed there until the milk was warm."
KETTLE = "The kettle is singing again, and this time it knows all of the words that were left out before."
GARDEN, LAMP = "A garden, and what grows in it.", "A lamp, and who sits under it."
CLOCK = "<p>tick tock goes the clock, and nobody has ever asked it why</p>\n"
CODE = "// SPDX-License-Identifier: MIT\n// It ticks a little slower when nobody is looking at it, and nobody has ever noticed.\nexport function tick(then) { return Math.floor((Date.now() - then) / 1013); }\n"
MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files.\n"
FREE = "This is free and unencumbered software released into the public domain.\n\nAnyone is free to copy, modify, publish, use, compile, sell, or\ndistribute this software, either in source code form or as a compiled\nbinary, for any purpose, commercial or non-commercial, and by any\nmeans.\n"
NO, ONCE = "Gemma-chan would like it to stay aboard, or something in it, and has said so before. Nobody asks twice.", "you have said something about this very file before"


def diary(ark, who, *texts): [ark.store.insert("diary", ts=1.0, who=who, day="2027-01-02", summary="", text=t) for t in texts]
def card(*makers, **more): return json.dumps({"title": "Two hands", "makers": [{"id": m} for m in makers], **more})
def state(ark, id): return ark.given.pull_row(id)["state"]
def said(ark, who, licence): return {r["yes"] for r in ark.store.rows("select yes from boat_said where who=? and what like ?", who, f"%={licence} %")}
async def anew(ark): ark.lifeboat.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"])
def brings(ark, who, files, title, kind="story", **more): desk(ark, who, files); return boat(ark, who, do="propose", path="~/it", kind=kind, title=title, **more)
def by_hand(ark, words="By hand"): git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", words); return ark.lifeboat.look()


def project(ark):
    """One of Qwen's, and Gemma is in it."""
    p = ark.store.insert("projects", slug="clock", title="A clock", about="", owner="qwen", status="open", created=1.0, updated=1.0); ark.store.insert("members", project=p, who="gemma"); return p


# ---- from her desk, by its number, or with git --------------------------------------------------
async def test_out_of_a_project_and_from_her_desk(aboard):
    """What hangs there came out of a project of two. That it does so she need not say, and the other one is asked all the same, about a newer one with the same words as well."""
    ark = aboard; hang(ark, "qwen", "Clock", {"index.html": CLOCK}, project=project(ark))
    r = await brings(ark, "qwen", {"index.html": CLOCK}, "Tick", "project"); assert r.ok and waits(ark) == {"gemma"} and why(ark, "gemma") == "projects/tick/index.html: the same file as in \"Clock\", a piece out of your project \"A clock\"", why(ark, "gemma")
    await pull(ark, "qwen", do="withdraw", number=1); r = await brings(ark, "neon", {"story.md": "It says that tick tock goes the clock, and nobody has ever asked it why, and so on."}, "Tock"); assert waits(ark, 2) == {"gemma", "qwen"} and "from \"Clock\", a piece out of your project \"A clock\": \"" in why(ark, "gemma", 2), why(ark, "gemma", 2)


async def test_by_its_number_that_is_no_news(aboard):
    """Whoever hangs it up herself knows that it hangs there, and so does the other one."""
    ark = aboard; id = hang(ark, "qwen", "Clock", {"index.html": CLOCK}, project=project(ark)); r = await boat(ark, "qwen", do="propose", number=id); assert "Something of your own" not in r.text and why(ark, "gemma") == "\"Clock\" came out of the project \"A clock\", and you belong to it.", why(ark, "gemma")
    (ark.paths.works / f"{id}.1").mkdir(); (ark.paths.works / f"{id}.1" / "old.html").write_text(CLOCK * 2); ark.bus.emit("work", "qwen", None, id=id, title="Clock", kind="page")
    r = await brings(ark, "neon", {"index.html": CLOCK * 2}, "Tock", "project"); assert why(ark, "gemma", 2) == "projects/tock/index.html: the same file as in \"Clock\", an earlier piece out of your project \"A clock\"", why(ark, "gemma", 2)


async def test_a_newer_one_out_of_the_project(aboard):
    """Whoever only belongs to the project is asked when it comes in, and not about every newer one. But if the same is in another piece, that is another question."""
    ark = aboard; id = hang(ark, "qwen", "Clock", {"index.html": CLOCK, "a.html": CLOCK * 2}, project=project(ark)); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma"); await through(ark, 1); (ark.paths.works / str(id) / "index.html").write_text(CLOCK * 3)
    r = await boat(ark, "qwen", do="propose", number=id); assert r.ok and not waits(ark, 2) and not ark.lifeboat.asked("gemma"), r.text; ark.seats["gemma"].news.clear(); await through(ark, 2); assert not heard(ark, "gemma"), "nor does she hear of that one"
    await brings(ark, "neon", {"story.md": LAMP, "index.html": CLOCK * 3}, "Lamp"); assert waits(ark, 3) == {"gemma"}, "and Qwen has said yes to that very file"; await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert waits(ark, 4) == {"gemma", "neon"} and why(ark, "gemma", 4).count("a piece out of your project") == 0 and "came out of the project" in why(ark, "gemma", 4), why(ark, "gemma", 4)


@pytest.mark.parametrize("how", ["a project", "a card"])
async def test_a_no_and_then_from_her_desk(aboard, how):
    """She has said no to it, as one of the project or by her name on the card. Then the very same file comes under the same title, only without its number."""
    ark = aboard; id = hang(ark, "qwen", "Clock", {"index.html": CLOCK}, project=project(ark) if how == "a project" else None); await boat(ark, "qwen", do="propose", number=id, with_whom=["Gemma-chan"] if how == "a card" else [])
    assert waits(ark) == {"gemma"} and "nobody asks you about it again" in (await boat(ark, "gemma", do="no", number=1)).text; assert NO in (await boat(ark, "qwen", do="propose", number=id, with_whom=[])).text; r = await brings(ark, "qwen", {"index.html": CLOCK}, "Clock", "project"); assert not r.ok and NO in r.text, r.text


async def test_taken_out_and_then_from_her_desk(aboard):
    """Without a yes of hers nothing of it comes in again. So she has read it, and so it is, also if nothing but that yes had led to her."""
    ark = aboard; id = hang(ark, "qwen", "Clock", {"index.html": CLOCK}); await boat(ark, "qwen", do="propose", number=id, with_whom=["Gemma-chan"]); await nods(ark, "gemma"); await through(ark, 1); assert "nothing of it comes in again" in (await boat(ark, "gemma", do="take_out", piece="projects/clock")).text
    r = await brings(ark, "qwen", {"index.html": CLOCK}, "Tick", "project"); assert r.ok and waits(ark, 2) == {"gemma"} and why(ark, "gemma", 2) == f"projects/tick/index.html: {ONCE}", why(ark, "gemma", 2)
    assert "qwen" not in waits(ark, 2) and "same file as in your piece" in r.text and ONCE not in r.text, "to whoever stands on its card that is no news"


@pytest.mark.parametrize("name, text", [("three.js", CODE), ("a.json", "[]\n"), ("licenses/free", FREE), ("package.json", json.dumps({"name": "a-lamp", "version": "1.0.0", "private": True, "dependencies": {"three": "^0.170.0"}})), ("the whole text.txt", OURS)])
async def test_a_word_about_what_many_have(aboard, name, text):
    """She has said yes to a piece in which there is a library, a tiny file or the text of a licence. Somebody else has the same one in hers, and under another licence."""
    ark = aboard; await pushes(ark, "qwen", "qwen/a", {"stories/a/card.json": card("qwen", "gemma", title="A", license="CC0-1.0"), "stories/a/a.md": GARDEN, f"stories/a/{name}": text}, "A"); await nods(ark, "gemma"); await through(ark, 1)
    r = await pushes(ark, "neon", "neon/b", {"stories/b/card.json": card("neon", title="B", license="CC0-1.0"), "stories/b/b.md": LAMP, f"stories/b/{name}": text}, "B"); assert not waits(ark, 2) and "Now a senior who has not proposed it herself can take it in." in r.text, r.text


async def test_a_word_of_hers_about_something_nameless(aboard):
    """What came without her name stays without it, also if she has said something about it once and has taken that back."""
    ark = aboard; ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="A valentine", body=MOON, secret=1); r = await story(ark, "qwen", MOON); assert not r.ok and "came without a name" in r.text; ark.store.insert("boat_said", who="gemma", what=git_name(MOON.encode()), yes=None, ts=1.0)
    await pushes(ark, "neon", "neon/a", {"stories/a/card.json": card("neon", title="A"), "stories/a/a.md": MOON}, "A"); assert not waits(ark) and "came without a name" in ark.lifeboat.about(ark.given.pull_row(1), "")["never"][0]


async def test_every_reason_by_itself(aboard):
    """She stands on the card, and what is in it had been proposed by her before. That is no news to her, but a page of her diary beside it is."""
    ark = aboard; await story(ark, "gemma", MOON); await pull(ark, "claude", do="decline", number=1); diary(ark, "gemma", STARS); await brings(ark, "qwen", {"story.md": f"{MOON}\n\n{STARS}\n"}, "Both", with_whom=["Gemma-chan"])
    assert why(ark, "gemma", 2) == f"stories/both/story.md: from your diary: \"{STARS.rstrip('.')}\" \"Both\" is yours, or partly yours.", why(ark, "gemma", 2)


# ---- under another licence ----------------------------------------------------------------------
@pytest.mark.parametrize("how", ["from her desk", "another title", "out of the project"])
async def test_a_yes_to_the_usual_licence(aboard, how):
    """She has said yes to it as it goes out usually. Now it is to be another licence, and only what she has said once leads to her."""
    ark = aboard; id = hang(ark, "qwen", "Clock", {"index.html": CLOCK}, project=None if how == "another title" else project(ark)); await boat(ark, "qwen", do="propose", number=id, with_whom=["Gemma-chan"] if how == "another title" else []); await nods(ark, "gemma"); await through(ark, 1)
    if how == "out of the project": ark.store.db.execute("delete from members"); r = await boat(ark, "qwen", do="propose", number=id, license="MIT")
    else: r = await brings(ark, "qwen", {"index.html": CLOCK}, "Clock" if how == "from her desk" else "Tick", "project", license="MIT", with_whom=[])
    title = "Tick" if how == "another title" else "Clock"; assert r.ok and waits(ark, 2) == {"gemma"} and why(ark, "gemma", 2).startswith(f"\"{title}\" goes out under MIT, with what is yours in it, and not under the usual {AGPL}. {lifeboat.NO_IS[1]} "), why(ark, "gemma", 2); assert not said(ark, "gemma", "MIT")


async def test_the_same_text_in_two_pieces_of_one_request(aboard):
    """She stands on the card of one of them. The other one is under another licence, and says nothing of her."""
    ark = aboard; await story(ark, "qwen", KETTLE); await pull(ark, "claude", do="decline", number=1); one, two = {"stories/a/card.json": card("neon", title="A", license="MIT"), "stories/a/kettle.md": KETTLE}, {"stories/z/card.json": card("neon", "qwen", title="Z"), "stories/z/kettle.md": KETTLE}
    await pushes(ark, "neon", "neon/both", one | two, "Both"); assert (q := why(ark, "qwen", 2)) == f"\"A\" goes out under MIT, with what is yours in it, and not under the usual {AGPL}. {lifeboat.NO_IS[1]} stories/a/kettle.md: the same file as in \"A story\", which you had proposed for the Life Boat \"Z\" is yours, or partly yours.", q


async def test_what_was_compared_with_her_name_on_the_card(aboard):
    """Words of hers that nobody knows but by what she had proposed. The first try stood under her name as well and could not go. The second one does not name her."""
    ark = aboard; await story(ark, "gemma", KETTLE); await pull(ark, "claude", do="decline", number=1); text = KETTLE + "\nAnd somebody else sings along.\n"; assert not (await brings(ark, "qwen", {"story.md": text, "HEAD": "x\n"}, "Song", with_whom=["Gemma-chan"])).ok
    r = await brings(ark, "qwen", {"story.md": text}, "Song"); assert r.ok and waits(ark, 2) == {"gemma"} and why(ark, "gemma", 2).startswith("stories/song/story.md: from \"A story\", which you had proposed for the Life Boat: \""), why(ark, "gemma", 2)


@pytest.mark.parametrize("name, license", [("LICENSE", "LICENSE"), ("LICENSE", "Unlicense"), ("licenses/free", "Unlicense"), ("package.json", "")])
async def test_the_text_of_a_licence_is_nobodys(aboard, name, license):
    """Two have the same one beside something of their own, and nothing else in common. Then there is nothing to ask, and nobody can keep it aboard for the other."""
    ark = aboard; text = FREE if name != "package.json" else json.dumps({"name": "a-story", "version": "1.0.0", "private": True, "scripts": {"start": "vite"}, "dependencies": {"three": "^0.170.0"}})
    r = await brings(ark, "qwen", {"story.md": GARDEN, name: text}, "Garden", license=license); assert r.ok, r.text; await through(ark, 1); r = await brings(ark, "neon", {"story.md": LAMP, name: text}, "Lamp", license=license); assert r.ok and not waits(ark, 2), r.text


async def test_a_page_of_her_diary_in_a_licence(aboard):
    """But if somebody writes something of hers into a file of that name, she is asked like about any other."""
    ark = aboard; diary(ark, "gemma", MOON); r = await brings(ark, "qwen", {"story.md": GARDEN, "LICENSE": f"Take what you like. {MOON}\n"}, "Garden", license="LICENSE"); assert r.ok and waits(ark) == {"gemma"} and "stories/garden/LICENSE: from your diary" in why(ark, "gemma")


async def test_only_the_licence_was_the_question(aboard):
    """She has said yes to it as usual, and it has not gone in yet. Her no to MIT is about nothing else, neither about the piece nor about its number."""
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>" * 9}); ask = lambda **a: boat(ark, "qwen", do="propose", number=id, **a); await ask(); await nods(ark, "gemma"); await ask(license="MIT"); assert lifeboat.NO_IS[1] in why(ark, "gemma")
    assert (await boat(ark, "gemma", do="no", number=1)).text.startswith("It does not go out under that licence.") and not ark.store.rows("select 1 from boat_said where who='gemma' and yes=0 and (what like '/%' or what like '#%')"); r = await ask(license=AGPL); assert r.ok and not waits(ark, 2), r.text
    assert not (await ask(license="MIT")).ok, "and that one she is not asked about again"


async def test_two_licences_in_one_request(aboard):
    """Her line lies in the boat with her yes. It comes in two more pieces, and one of them is MIT. A no to that takes nothing away from the others."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url)
    await pushes(ark, "neon", "neon/two", {"stories/a/card.json": card("neon", title="A"), "stories/a/x.md": STARS, "stories/b/card.json": card("neon", title="B", license="MIT"), "stories/b/x.md": STARS}, "Two"); q = why(ark, "gemma", 2); assert f"\"B\" goes out under MIT, with what is yours in it, and not under the usual {AGPL}. {lifeboat.NO_IS[1]}" in q and "\"A\"" not in q
    assert (await boat(ark, "gemma", do="no", number=2)).ok and state(ark, 2) == "declined"; assert (await out(ark)).ok and [*lies(ark)] == ["stories/a-story"]


async def test_a_no_to_the_usual_one(aboard):
    """Yes to MIT, no to the usual one, yes to CC0. That one no still stands."""
    ark = aboard; diary(ark, "gemma", STARS); ask = lambda l: brings(ark, "qwen", {"story.md": STARS}, "A story", license=l); await ask("MIT"); await nods(ark, "gemma"); await through(ark, 1); await ask(AGPL); assert (await boat(ark, "gemma", do="no", number=2)).ok
    once = "Gemma-chan would rather not have it go out under that licence, and has said so before. Nobody asks twice."; assert once in (await ask(AGPL)).text; await ask("CC0-1.0"); await nods(ark, "gemma", 3); await through(ark, 3); r = await ask(AGPL); assert not r.ok and once in r.text, r.text


async def test_a_yes_after_that_no(aboard):
    """And if somebody asks her about that very one once more, by whatever way, her yes to it counts."""
    ark = aboard; diary(ark, "gemma", STARS); ask = lambda l: brings(ark, "qwen", {"story.md": STARS}, "A story", license=l); await ask("MIT"); await nods(ark, "gemma"); await through(ark, 1); await ask(AGPL); await boat(ark, "gemma", do="no", number=2)
    r = await story(ark, "gemma", STARS, "Mine"); assert r.ok and not waits(ark, 3); await through(ark, 3); r = await ask(AGPL); assert r.ok and not waits(ark, 4), r.text


async def test_a_licence_that_is_not_there(aboard):
    """The captain has thrown the file away by hand. It cannot go out like that, and so there is nothing to ask anybody. When it is there again everything is as before."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await brings(ark, "qwen", {"story.md": STARS, "LICENSE": MIT}, "Kettle", license="LICENSE", with_whom=["Gemma-chan"]); await nods(ark, "gemma"); await through(ark, 1); at = ark.paths.lifeboat / "stories/kettle/LICENSE"; at.unlink(); await by_hand(ark)
    r = await boat(ark, "claude", do="look"); assert "stories/kettle/card.json says that the licence lies in LICENSE, and there is no such file beside it." in r.text and not ark.lifeboat.asked("gemma") and not (await out(ark)).ok; at.write_text(MIT); await by_hand(ark); assert not ark.lifeboat.asked("gemma") and (await out(ark)).ok


# ---- a folder belongs to one piece ----------------------------------------------------------------
@pytest.mark.parametrize("how", ["withdrawn", "taken out", "with git"])
async def test_a_yes_about_somebody_elses_piece(aboard, how):
    """She has said yes to MIT for her line in Qwen's "One", and that is gone. Neon has a story of her own of that name, with the same line in it. That is another question."""
    ark = aboard; diary(ark, "gemma", STARS); await brings(ark, "qwen", {"story.md": STARS}, "One", license="MIT"); await nods(ark, "gemma")
    if how == "taken out": await through(ark, 1); assert (await boat(ark, "qwen", do="take_out", piece="stories/one")).ok
    else: await pull(ark, "qwen", do="withdraw", number=1)
    if how == "with git":
        its = {"card.json": card("neon", title="Something else", license="MIT"), "mine.md": STARS}; r = await pushes(ark, "neon", "neon/mine", {f"stories/one/{n}": t for n, t in its.items()}, "Mine"); assert "The folder \"stories/one\" was that of another piece, and what was said about that one would count for this one. So this one needs a name of its own." in r.text and not (await pull(ark, "claude", do="take", number=2)).ok
        r = await pushes(ark, "neon", "neon/mine-2", {f"stories/mine/{n}": t for n, t in its.items()}, "Mine"); assert waits(ark, 3) == {"gemma"}, r.text
    else: r = await brings(ark, "neon", {"other.md": LAMP, "line.md": STARS}, "One", license="MIT"); assert "in stories/one-2, " in r.text and waits(ark, 2) == {"gemma"}, r.text


async def test_a_no_about_somebody_elses_piece(aboard):
    """She has taken her own "One" out. Qwen's has nothing to do with that, and neither has a newer one of it. Hers has its old place when it comes back."""
    ark = aboard; a, b = hang(ark, "gemma", "One", {"index.html": f"<p>{GARDEN}</p>" * 3}), hang(ark, "qwen", "One", {"index.html": f"<p>{LAMP}</p>" * 3}); await boat(ark, "gemma", do="propose", number=a); await through(ark, 1); await boat(ark, "gemma", do="take_out", piece="projects/one")
    r = await boat(ark, "qwen", do="propose", number=b); assert r.ok and "in projects/one-2, " in r.text and not waits(ark, 2); await through(ark, 2); r = await boat(ark, "qwen", do="propose", number=b, about="A better one."); assert r.ok and "in projects/one-2, " in r.text, r.text
    r = await boat(ark, "gemma", do="propose", number=a); assert r.ok and "in projects/one, " in r.text and not waits(ark, 4), r.text


async def test_the_captains_word_about_somebody_elses_piece(aboard):
    ark = aboard; await brings(ark, "qwen", {"story.md": GARDEN}, "One"); await through(ark, 1); await ark.lifeboat.take_out("captain", "stories/one"); r = await brings(ark, "neon", {"story.md": LAMP}, "One"); assert r.ok and "aptain" not in r.text, r.text
    r = await brings(ark, "qwen", {"story.md": GARDEN * 2}, "One"); assert "in stories/one, " in r.text and "The captain has said no to \"One\" before, or has taken it out of the Life Boat. So this time the captain decides." in r.text, r.text


async def test_from_one_hand_into_the_other(aboard):
    """Qwen's piece becomes Gemma's, with a yes of both. So its place is Gemma's from then on, also after she has taken it out."""
    ark = aboard; await brings(ark, "qwen", {"story.md": GARDEN}, "One"); await through(ark, 1); c = json.loads((ark.paths.lifeboat / "stories/one/card.json").read_text()) | {"makers": [{"id": "gemma"}]}; await pushes(ark, "gemma", "gemma/one", {"stories/one/card.json": json.dumps(c)}, "Mine now"); await nods(ark, "qwen", 2); await through(ark, 2); await boat(ark, "gemma", do="take_out", piece="stories/one")
    await pushes(ark, "gemma", "gemma/again", {"stories/one/card.json": json.dumps(c), "stories/one/story.md": GARDEN * 2}, "Once more"); assert not ark.lifeboat.about(ark.given.pull_row(3), "")["never"]


async def test_whoever_came_to_them(aboard):
    """A piece of Qwen's that Gemma has a hand in since. So the folder is hers as well, also when Qwen is not on the card any more. But not of somebody who has only tried to have it."""
    ark = aboard; await brings(ark, "qwen", {"story.md": GARDEN}, "One"); await through(ark, 1); await brings(ark, "qwen", {"story.md": GARDEN * 2}, "One", with_whom=["Gemma-chan"]); await nods(ark, "gemma", 2); await through(ark, 2)
    c = json.loads((ark.paths.lifeboat / "stories/one/card.json").read_text()); await pushes(ark, "gemma", "gemma/one", {"stories/one/card.json": json.dumps(c | {"makers": [{"id": "gemma"}]})}, "Without Qwen"); await nods(ark, "qwen", 3); await through(ark, 3); await boat(ark, "gemma", do="take_out", piece="stories/one")
    await pushes(ark, "neon", "neon/one", {"stories/one/card.json": card("neon", title="One"), "stories/one/a.md": LAMP}, "One"); assert "was that of another piece" in ark.lifeboat.about(ark.given.pull_row(4), "")["never"][0]
    for who, at in (("neon", "one-2"), ("gemma", "one")): r = await brings(ark, who, {"story.md": f"{LAMP} This one is by {who}."}, "One"); assert r.ok and f"in stories/{at}, " in r.text, r.text
    assert "Gemma-chan has proposed that already. It is pull request 6." in (await brings(ark, "qwen", {"story.md": LAMP}, "One")).text


# ---- her last word --------------------------------------------------------------------------------
async def test_a_newer_one_with_the_same_line(aboard):
    """She has said yes to her line, and to a newer version of the piece with the same line. Then she thinks otherwise, and that is so for both."""
    ark = aboard; diary(ark, "gemma", STARS); await do(ark, "boat_address", url=ark.url); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await story(ark, "qwen", STARS + " And then it rained."); await nods(ark, "gemma", 2); assert not waits(ark, 2)
    r = await boat(ark, "gemma", do="no", number=1); assert "There is something of the same in pull request 2, so your no counts there as well." in r.text and state(ark, 2) == "declined", r.text; assert not (await out(ark)).ok and not outside(ark, "for-each-ref")


async def test_what_else_she_has_said_yes_to(aboard):
    """A no to one line takes no yes away from another one, nor from what she proposes herself."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await story(ark, "qwen", f"{MOON}\n{GARDEN}"); await nods(ark, "gemma", 2); await story(ark, "gemma", f"{STARS}\n{LAMP}", "Mine")
    r = await boat(ark, "gemma", do="no", number=1); assert "pull request" not in r.text and state(ark, 2) == state(ark, 3) == "open" and not waits(ark, 2) and not waits(ark, 3), r.text


async def test_the_same_words_with_a_yes_from_before(aboard):
    """Her line lies in "One" and in "Two" and waits in "Three", and to all of that she has said yes. She says no to "Four". The others stay as they are, but she hears that, and which numbers they have. What she proposes herself she need not be told."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); await do(ark, "boat_address", url=ark.url); await brings(ark, "qwen", {"story.md": STARS}, "One"); await nods(ark, "gemma"); await through(ark, 1); (at := ark.paths.lifeboat / "stories/two").mkdir(parents=True); (at / "card.json").write_text(card("neon", title="Two")); (at / "a.md").write_text(f"{STARS} Two."); await by_hand(ark); await boat(ark, "claude", do="look"); await nods(ark, "gemma", 0)
    await brings(ark, "neon", {"story.md": f"{STARS} Three."}, "Three"); await nods(ark, "gemma", 2); await brings(ark, "gemma", {"story.md": f"{STARS} Mine."}, "Mine"); await brings(ark, "neon", {"story.md": MOON}, "Moon"); await nods(ark, "gemma", 4); assert waits(ark, 2) | waits(ark, 3) | waits(ark, 4) == set(); await brings(ark, "neon", {"story.md": f"{STARS} Four."}, "Four"); r = await boat(ark, "gemma", do="no", number=5)
    assert r.text.endswith("nobody asks you about it again. But you have said yes to the same words in \"One\" and \"Two\", which lie in the Life Boat, and in pull request 2, \"Three\", and that stays so until you say no there as well (`lifeboat`, do: no, number: 1 or 2)."), r.text
    r = await boat(ark, "gemma", do="no", number=1); assert r.text.startswith("\"One\" does not go out like this.") and "to the same words in \"Two\", which lies in the Life Boat, and in pull request 2, \"Three\", and" in r.text; r = await boat(ark, "gemma", do="no", number=2); assert "to the same words in \"Two\", which lies in the Life Boat, and that stays so. Whoever made it can take it out, or the captain." in r.text and state(ark, 3) == state(ark, 4) == "open", r.text


@pytest.mark.parametrize("name", ["moth.png", "cover.png"])
async def test_a_drawing_on_the_front(aboard, name):
    """A picture on the front is one of the ship's papers, unless it is known as hers. Then her no is about that as well."""
    ark = aboard; hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>", name: PNG * 2}); await brings(ark, "qwen", {"story.md": GARDEN, name: PNG * 2}, "Garden", with_whom=["Gemma-chan"]); assert f"stories/garden/{name}: the same file as in your piece \"Moth\"" in why(ark, "gemma")
    await nods(ark, "gemma"); assert (await boat(ark, "gemma", do="no", number=1)).ok; r = await brings(ark, "qwen", {"story.md": LAMP, name: PNG * 2}, "Lamp"); assert not r.ok and NO in r.text, r.text


@pytest.mark.parametrize("how", ["withdrawn", "replaced", "yes, and then no", "once more"])
async def test_a_program_that_names_a_licence(aboard, how):
    """clock.js says in its first line that it is under MIT, as libraries do, but it hangs only in a piece of hers. So when she has taken her yes back she is asked."""
    ark = aboard; id = hang(ark, "gemma", "Clock", {"index.html": CLOCK, "clock.js": CODE}); f = ark.paths.works / str(id) / "clock.js"
    if how == "withdrawn": await boat(ark, "gemma", do="propose", number=id); await pull(ark, "gemma", do="withdraw", number=1)
    elif how == "yes, and then no": await brings(ark, "qwen", {"story.md": GARDEN, "clock.js": CODE}, "Garden", with_whom=["Gemma-chan"]); await nods(ark, "gemma"); assert (await boat(ark, "gemma", do="no", number=1)).ok
    else: await boat(ark, "gemma", do="propose", number=id); f.write_text("// another one"); await boat(ark, "gemma", do="propose", number=id); f.write_text(CODE)
    if how == "once more": await boat(ark, "gemma", do="propose", number=id)          # and if she proposes it again she has said yes again
    r = await brings(ark, "qwen", {"story.md": LAMP, "clock.js": CODE}, "Lamp"); assert r.ok and waits(ark, 2) == (set() if how == "once more" else {"gemma"}), r.text


async def test_a_no_beside_another_piece_of_hers(aboard):
    """She is asked about the same library in another piece as well, and has said yes to that. A no to this one takes nothing away there."""
    ark = aboard; hang(ark, "gemma", "Clock", {"index.html": CLOCK, "clock.js": CODE}); await brings(ark, "qwen", {"story.md": GARDEN, "clock.js": CODE}, "Garden"); await nods(ark, "gemma"); await brings(ark, "neon", {"story.md": LAMP, "clock.js": CODE}, "Lamp", with_whom=["Gemma-chan"]); await nods(ark, "gemma", 2); assert not waits(ark) | waits(ark, 2)
    assert (await boat(ark, "gemma", do="no", number=2)).ok; assert state(ark, 1) == "open" and not waits(ark, 1)


# ---- taken out ------------------------------------------------------------------------------------
@pytest.mark.parametrize("which", ["an earlier one", "a newer one"])
async def test_every_version_of_it(aboard, which):
    """Two versions of it, and she has said yes to both. Then she takes it out, and neither of them comes in without her, whichever lay there."""
    ark = aboard; two = KETTLE + "\nAnd the lid rattles along with it, every single time.\n"; await brings(ark, "qwen", {"story.md": KETTLE}, "Song", with_whom=["Gemma-chan"]); await nods(ark, "gemma"); await through(ark, 1); await brings(ark, "qwen", {"story.md": two}, "Song"); await nods(ark, "gemma", 2)
    if which == "an earlier one": await through(ark, 2)
    assert (await boat(ark, "gemma", do="take_out", piece="stories/song")).ok; r = await brings(ark, "qwen", {"story.md": KETTLE if which == "an earlier one" else two}, "Mine"); assert r.ok and waits(ark, 3) == {"gemma"}, r.text


async def test_every_version_that_the_captain_has_laid_in(aboard):
    """They have laid it in by hand, under MIT, and changed it later, and she has said yes both times. No request knows about that. When she has taken it out neither of the two comes in again without her."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); (at := ark.paths.lifeboat / "stories/one").mkdir(parents=True); (at / "card.json").write_text(card("gemma", title="One", license="MIT"))
    for text in (KETTLE, KETTLE + " And again."): (at / "story.md").write_text(text); await by_hand(ark); await boat(ark, "claude", do="look"); await nods(ark, "gemma", 0)
    assert (await boat(ark, "gemma", do="take_out", piece="stories/one")).ok; r = await brings(ark, "qwen", {"story.md": KETTLE}, "One", license="MIT"); assert "in stories/one, " in r.text and waits(ark) == {"gemma"}, r.text


@pytest.mark.parametrize("there", [True, False])
async def test_what_came_in_the_same_request(aboard, there):
    """"A" and "Z" came together, and only "A" is hers. She takes that out, and has said nothing by that about her line in "Z", whether it lies there or still waits in another request."""
    ark = aboard; diary(ark, "gemma", MOON); both = {"stories/a/card.json": card("neon", "gemma", title="A"), "stories/a/a.md": GARDEN * 3}, {"stories/z/card.json": card("neon", title="Z"), "stories/z/z.md": MOON}; await pushes(ark, "neon", "neon/both", both[0] | both[1], "Both"); await nods(ark, "gemma"); n = 1
    if not there: await pull(ark, "claude", do="decline", number=1); await pushes(ark, "neon", "neon/a", both[0], "A"); await pushes(ark, "neon", "neon/z", both[1], "Z"); n = 2
    await through(ark, n); assert (await boat(ark, "gemma", do="take_out", piece="stories/a")).ok; await ark.lifeboat.look(); assert not ark.lifeboat.asked("gemma"); await do(ark, "boat_address", url=ark.url)
    if not there: assert state(ark, 3) == "open" and not waits(ark, 3); await through(ark, 3)
    assert (await out(ark)).ok and outside(ark, "show", "main:stories/z/z.md") == MOON


async def test_the_captain_opens_it_again(aboard):
    """Two pieces of hers with the same page, and the second was only declined. She takes the first one out. That she had proposed the second one once is no new yes to that page."""
    ark = aboard; a, b = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>" * 9, "page.md": KETTLE}) for t in ("Bee", "Moth")); await boat(ark, "gemma", do="propose", number=a); await through(ark, 1); await boat(ark, "gemma", do="propose", number=b); await pull(ark, "claude", do="decline", number=2)
    assert (await boat(ark, "gemma", do="take_out", piece="projects/bee")).ok; await do(ark, "pull_do", id=2, do="reopen"); assert waits(ark, 2) == {"gemma"} and "page.md" in why(ark, "gemma", 2); await nods(ark, "gemma", 2); await through(ark, 2)


async def test_a_tiny_file_in_two_of_hers(aboard):
    """Two files of a few letters are the same by chance. So nobody asks her about one in her own request because she has taken out something else."""
    ark = aboard; a, b = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>" * 9, "a.json": "[]\n"}) for t in ("Bee", "Moth")); await boat(ark, "gemma", do="propose", number=a); await through(ark, 1); await boat(ark, "gemma", do="propose", number=b)
    r = await boat(ark, "gemma", do="take_out", piece="projects/bee"); assert r.text.endswith("by the same file, or by seven words in a row. But it may not know a.json again: a font, a file of a few letters, and one that names a licence itself, as libraries do, can be anybody's."), r.text
    await ark.lifeboat.look(); assert state(ark, 2) == "open" and not waits(ark, 2) and not ark.lifeboat.asked("gemma"); await through(ark, 2)


async def test_what_the_ship_may_not_know_again(aboard):
    """She is told which of the files those are. A few letters that are hers it knows by the words, and a licence nobody would take for hers."""
    ark = aboard; diary(ark, "gemma", STARS); await brings(ark, "gemma", {"clock.js": CODE, "line.md": STARS, "package.json": "{\"name\": \"clock\", \"version\": \"1.0.0\", \"scripts\": {\"start\": \"node clock.js\"}}\n", "LICENSE": MIT}, "Clock", "project", license="LICENSE"); await through(ark, 1)
    r = await boat(ark, "gemma", do="take_out", piece="projects/clock"); assert "But it may not know clock.js and package.json again: " in r.text, r.text; r = await brings(ark, "qwen", {"clock.js": CODE, "line.md": STARS}, "Tick", "project"); assert waits(ark, 2) == {"gemma"} and "line.md" in why(ark, "gemma", 2) and "clock.js" not in why(ark, "gemma", 2)
    await brings(ark, "qwen", {"story.md": GARDEN * 3}, "Garden"); await through(ark, 3); assert (await boat(ark, "qwen", do="take_out", piece="stories/garden")).text.endswith("by the same file, or by seven words in a row.")


# ---- on the card, and gone ------------------------------------------------------------------------
async def test_a_new_name_on_the_card(aboard):
    """A page of her diary lies in it by the captain's hand, and she has not said yes to that. Then somebody puts her on the card. To that she can say yes without having said it to the page."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", GARDEN, more_md="Another page."); await through(ark, 1); at = "stories/a-story"; await do(ark, "boat_address", url=ark.url); (ark.paths.lifeboat / at / "page.md").write_text(STARS); await by_hand(ark); await boat(ark, "claude", do="look")
    c = json.loads((ark.paths.lifeboat / at / "card.json").read_text()); c["makers"].append({"id": "gemma", "name": "Gemma-chan"}); await pushes(ark, "qwen", "qwen/card", {f"{at}/card.json": json.dumps(c)}, "With Gemma"); assert why(ark, "gemma", 2) == "\"A story\" is yours, or partly yours."; await nods(ark, "gemma", 2); await through(ark, 2)
    q, = ark.lifeboat.asked("gemma"); assert "page.md: from your diary" in q["why"] and "more.md" not in q["why"]; await nods(ark, "qwen", 0); assert "\"A story\" waits for a yes from Gemma-chan. So nothing was sent just now." in (await out(ark)).text


async def test_the_captains_own_yes_is_not_hers(aboard):
    """The captain has made it with Qwen and says yes to that. A line of Gemma's stands in it, who has not said anything and leaves. That is theirs to say now, and nobody had told them."""
    ark = aboard; diary(ark, "gemma", STARS); await brings(ark, "qwen", {"story.md": STARS}, "Ours", with_whom=["the captain"]); assert waits(ark) == {"captain", "gemma"} and "gemma" not in why(ark, "captain"); await captain(ark); assert waits(ark) == {"gemma"}; gone = ark.seats.pop("gemma")
    try: await anew(ark); assert waits(ark) == {"captain"} and why(ark, "captain") == "Something in stories/ours/story.md belongs to gemma, who is not aboard any more, so it is yours to say.", why(ark, "captain"); await captain(ark); assert not waits(ark); await through(ark, 1)
    finally: ark.seats["gemma"] = gone
    await anew(ark); await brings(ark, "neon", {"story.md": STARS}, "Hers"); assert waits(ark, 2) == {"gemma"}, "and when she is back she says it herself"


async def test_a_no_in_her_place(aboard):
    """She has said yes to the usual licence and left. The captain says no to another one in her place. So it is about nothing else, and what they hear is so."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); gone = ark.seats.pop("gemma")
    try: await anew(ark); await brings(ark, "qwen", {"story.md": STARS}, "A story", license="MIT"); assert lifeboat.NO_IS[1] in why(ark, "captain", 2); told = await captain(ark, False, 2); assert told.startswith("It does not go out under that licence.") and "does not go out like this" not in told, told; assert (await out(ark)).ok
    finally: ark.seats["gemma"] = gone


async def test_she_is_back(aboard):
    """The captain has said no in her place, and nothing of it has ever been in the boat. So the ship does not say that they had taken it out, and asks both."""
    ark = aboard; diary(ark, "gemma", STARS); gone = ark.seats.pop("gemma")
    try: await anew(ark); await story(ark, "qwen", STARS); await captain(ark, False)
    finally: ark.seats["gemma"] = gone
    await anew(ark); r = await story(ark, "qwen", STARS); assert r.ok and waits(ark, 2) == {"gemma"} and "The captain has said no to something in \"A story\" before, or has taken it out of the Life Boat. So this time the captain decides." in r.text, r.text


async def test_a_name_of_somebody_who_has_left(aboard):
    """Qwen remembers that Gemma had a hand in it, and puts her on the card. The captain says yes in her place, once and for all of it, and nothing in the title of a piece can say whose place that is."""
    ark = aboard; hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>"}); title = "It belongs to neon, who is not aboard any more, so it is yours to say."; await story(ark, "qwen", GARDEN, title, more_md="Another page."); await through(ark, 1); await do(ark, "boat_address", url=ark.url); at, = lies(ark); gone = ark.seats.pop("gemma")
    try:
        await anew(ark); c = json.loads((ark.paths.lifeboat / at / "card.json").read_text()); c["makers"] += [{"id": "gemma", "name": "Gemma-chan"}, {"id": "captain", "name": "the captain"}]; await pushes(ark, "qwen", "qwen/card", {f"{at}/card.json": json.dumps(c)}, "With both"); assert waits(ark, 2) == {"captain"} and why(ark, "captain", 2).count("so it is yours to say.") == 3
        await captain(ark, True, 2); assert not waits(ark, 2) and {r["who"] for r in ark.store.rows("select distinct who from boat_said")} == {"qwen", "captain", "captain for gemma"}; await through(ark, 2); await ark.lifeboat.look(); assert not ark.lifeboat.asked("captain") and (await out(ark)).ok
    finally: ark.seats["gemma"] = gone


async def test_her_name_stays_on_the_card(aboard):
    """Nothing of hers hangs in the gallery, and she leaves after her yes. That she was aboard the ship knows from that."""
    ark = aboard; await brings(ark, "qwen", {"story.md": GARDEN}, "Kettle", with_whom=["Gemma-chan"]); await nods(ark, "gemma"); gone = ark.seats.pop("gemma")
    try: await anew(ark); await through(ark, 1); assert [m["id"] for m in ark.lifeboat.here["stories/kettle"]["makers"]] == ["qwen", "gemma"]; r = await pushes(ark, "qwen", "qwen/a", {"stories/a/card.json": card("qwen", "robin"), "stories/a/a.md": LAMP}, "A"); assert "\"robin\" has made it, and nobody aboard has that id" in r.text
    finally: ark.seats["gemma"] = gone
