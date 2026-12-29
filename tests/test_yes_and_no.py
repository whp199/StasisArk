"""Her word about what is hers, in every order in which it can come: before the question, after it, twice, by another number, and while somebody is just sending the boat."""

import asyncio
import json
import shlex
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
from afloat import PNG, aboard, boat, captain, do, git, hang, heard, lies, needed, nods, out, outside, pull, pushes, story, through, told, waits, why  # noqa: F401

from stasisark import harbour, lifeboat, web
from stasisark.harbour import NotNow

pytestmark = needed
STARS, WAVE = "Tonight I counted every star that I could see from the garden.", "I am still a little afraid of the big wave in that picture."


def diary(ark, who, *texts): [ark.store.insert("diary", ts=1.0, who=who, day="2027-01-02", summary="", text=t) for t in texts]
def about(ark, id): return ark.lifeboat.about(ark.given.pull_row(id), "")
def state(ark, id): return ark.given.pull_row(id)["state"]
def there(ark): return outside(ark, "ls-tree", "-r", "--name-only", "main").split() if outside(ark, "for-each-ref") else []
def news(ark, who): t = heard(ark, who); ark.seats[who].news.clear(); return t
async def anew(ark): ark.lifeboat.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"])


# ---- a no that nobody has asked for -----------------------------------------------------------------
async def test_a_no_after_a_yes(aboard):
    """She has said yes to her piece. It was declined and opened again, so there is no question any more, and she thinks otherwise now."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma"); await pull(ark, "claude", do="decline", number=1); await do(ark, "pull_do", id=1, do="reopen"); assert about(ark, 1)["ready"]
    r = await boat(ark, "gemma", do="no", number=1); assert r.ok and "It stays aboard" in r.text and state(ark, 1) == "declined" and "Nobody asks twice" in (await boat(ark, "neon", do="propose", number=id)).text
    r = await boat(ark, "gemma", do="yes", number=1); assert not r.ok and "you have said no to that" in r.text and (await boat(ark, "gemma", do="yes", number=1)).ok and (await boat(ark, "neon", do="propose", number=id)).ok and not waits(ark, 2), "and that is not her last word either"


async def test_one_word_for_two_requests(aboard):
    """The same line of her diary in both. She hears where else her word counts."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS, "For the garden"); await story(ark, "neon", STARS, "About Gemma"); await boat(ark, "gemma")
    r = await boat(ark, "gemma", do="yes", number=1); assert "of the same in pull request 2, so your yes counts there as well" in r.text and about(ark, 2)["ready"]
    r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and "of the same in pull request 1, so your no counts there as well" in r.text and state(ark, 1) == state(ark, 2) == "declined" and "\"For the garden\" does not go into the Life Boat" in heard(ark, "qwen")


async def test_one_word_for_what_lies_there_and_for_a_request(aboard):
    """A line of hers lies in the boat, laid in by hand, and the same is in a story that waits. She says yes to the story, and nobody asks her about the other any more."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); diary(ark, "gemma", STARS); (ark.paths.lifeboat / "notes.md").write_text(STARS); git(ark.paths.lifeboat, "add", "."); git(ark.paths.lifeboat, "commit", "-qm", "Notes"); assert "waits for a yes from Gemma-chan" in (await out(ark)).text
    await story(ark, "qwen", STARS, "Night"); assert [r["pull"] for r in ark.lifeboat.asked("gemma")] == [0, 1]; await nods(ark, "gemma", 1); assert not ark.lifeboat.asked("gemma") and (await out(ark)).ok


async def test_an_older_one_is_opened_again(aboard):
    """The captain had taken it out, and proposes it themselves by now, for somebody who is not aboard any more. Whoever opens an older request for it again takes back the no from back then, and not the yes that has come after it."""
    ark = aboard; id = hang(ark, "qwen", "Bee", {"index.html": "<p>bee</p>"}); await boat(ark, "claude", do="propose", number=id); await nods(ark, "qwen"); await through(ark, 1, "neon"); await ark.lifeboat.take_out("captain", "projects/bee")
    await boat(ark, "gemma", do="propose", number=id); await pull(ark, "claude", do="decline", number=2); left = ark.seats.pop("qwen"); await anew(ark); await ark.lifeboat.propose("captain", work=id); await captain(ark, True, 3); assert about(ark, 3)["ready"]
    await do(ark, "pull_do", id=2, do="reopen"); assert state(ark, 2) == "open"
    await do(ark, "pull_do", id=3, do="take"); assert lies(ark) == {"projects/bee": "new"}; ark.seats["qwen"] = left


async def test_opened_again_as_it_was(aboard):
    """She has pushed on after it was declined. That she has not proposed to anybody, so it is not in it when the captain opens it again, and she hears that. What she pushes from then on is."""
    ark = aboard; diary(ark, "neon", STARS); await story(ark, "neon", "A lamp.", "Lamp"); await pull(ark, "claude", do="decline", number=1); await pushes(ark, "neon", "neon/stories/lamp", {"stories/lamp/more.md": STARS}); news(ark, "neon")
    await do(ark, "pull_do", id=1, do="reopen"); assert "again. The request is as you had proposed it then: what lies in neon/stories/lamp by now is not in it. If that should go in, ask for it once more." in news(ark, "neon"); assert "more.md" not in (await pull(ark, "claude", do="look", number=1)).text; await story(ark, "gemma", STARS, "Stars"); assert waits(ark, 2) == {"neon"}
    await ark.given._look_again(ark.given._rows()); assert "more.md" not in (await pull(ark, "claude", do="look", number=1)).text and waits(ark, 2) == {"neon"}, "nor when the ship looks after every branch again, for a push that it has missed"
    await pushes(ark, "neon", "neon/stories/lamp", {"stories/lamp/new.md": "Another lamp."}); r = await pull(ark, "claude", do="look", number=1); assert "stories/lamp/new.md" in r.text and "stories/lamp/more.md" in r.text and not waits(ark, 2)


async def test_opened_again_and_compared_again(aboard):
    """At once, and not only when somebody looks at it, because the captain may have closed the page right after the click. Whoever has to say something about it is asked."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await pull(ark, "claude", do="decline", number=1); assert not ark.lifeboat.asked("gemma"); news(ark, "gemma"); await ark.given.act(1, "reopen"); assert waits(ark) == {"gemma"} and [r["pull"] for r in ark.lifeboat.asked("gemma")] == [1] and "from your diary" in heard(ark, "gemma")


async def test_what_was_taken_back_does_not_come_with_what_was_undone(aboard, tmp_path):
    """The first one lay in the boat, a newer one of the same piece she had taken back. Now the captain undoes the first, and that is the one that is open again."""
    ark = aboard; diary(ark, "neon", STARS); await story(ark, "neon", "A lamp.", "Lamp"); await through(ark, 1); await story(ark, "neon", "A lamp.\n\n" + STARS, "Lamp"); await pull(ark, "neon", do="withdraw", number=2); await do(ark, "pull_do", id=1, do="undo")
    assert "is as it was before. The request is as you had proposed it then: what lies in neon/stories/lamp by now is not in it." in heard(ark, "neon"); assert state(ark, 1) == "open" and STARS[:20] not in (await pull(ark, "claude", do="look", number=1)).text; v = await do(ark, "pull", id=1); assert STARS[:20] not in v["diff"] and "A lamp." in v["diff"]
    await ark.given._look_again(ark.given._rows()); assert (await do(ark, "pull", id=1))["tip"] == v["tip"]
    got = tmp_path / "got"; subprocess.run(["git", "init", "-q", got], check=True); subprocess.run([w if w != str(ark.paths.lifeboat) else str(got) for w in shlex.split(v["command"])], check=True, capture_output=True); assert git(got, "show", "FETCH_HEAD:stories/lamp/story.md").strip() == "A lamp."
    await do(ark, "pull_do", id=1, do="take", tip=v["tip"]); assert lies(ark) == {"stories/lamp": "new"} and STARS[:20] not in git(ark.paths.lifeboat, "show", "main:stories/lamp/story.md")


async def test_what_she_has_replaced(aboard):
    """She had put a page of her diary into her own request, and has thought better of it before anybody took it in. So she has not said yes to that page, for nobody's request."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "gemma", STARS); await story(ark, "neon", STARS, "Stars"); assert about(ark, 2)["ready"], "as long as she proposes it herself"
    await story(ark, "gemma", "A lamp is a small moon."); assert state(ark, 1) == "open" and waits(ark, 2) == {"gemma"} and "That needs your yes" in heard(ark, "gemma"); await nods(ark, "gemma", 2)
    await story(ark, "gemma", STARS); await story(ark, "gemma", "A lamp is a small moon."); assert about(ark, 2)["ready"], "that yes she has given by itself"


async def test_what_she_has_replaced_lies_in_the_boat(aboard):
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "gemma", STARS); await through(ark, 1); await story(ark, "gemma", STARS, "Once more"); await story(ark, "gemma", "A lamp.", "Once more"); await story(ark, "neon", STARS, "Stars"); assert not waits(ark, 3)


async def test_what_she_takes_back_is_in_another_one_of_hers(aboard):
    """What she had proposed second was built on the first, and that one the captain has undone since. So the second would bring it back, and she hears of it when she takes back the first."""
    ark = aboard; await story(ark, "gemma", "A lamp.", "Lamp"); await through(ark, 1); await story(ark, "gemma", "A cat.", "Cat"); await story(ark, "gemma", "A dog.", "Dog"); await do(ark, "pull_do", id=1, do="undo"); news(ark, "gemma")
    await pull(ark, "gemma", do="withdraw", number=1); assert "Something of what you have just taken back with pull request 1 is in your pull requests 2 and 3 as well, and there you still propose it." in news(ark, "gemma")
    await pull(ark, "gemma", do="withdraw", number=2); assert "is in your pull request 3 as well" in news(ark, "gemma"); await story(ark, "gemma", "A fox.", "Fox"); await pull(ark, "gemma", do="withdraw", number=3); assert "as well" not in news(ark, "gemma")


async def test_a_no_to_an_older_one_of_what_she_has_put_in_herself(aboard):
    """Qwen had proposed it with both of them on the card. All that was new to her in that was the card, so that is what her no is about, and not the piece that she has put in by herself."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}); await boat(ark, "gemma", do="propose", number=id); await pull(ark, "claude", do="decline", number=1)
    await boat(ark, "qwen", do="propose", number=id, with_whom=["qwen"]); assert waits(ark, 2) == {"gemma"}; await pull(ark, "claude", do="decline", number=2); await boat(ark, "gemma", do="propose", number=id); await through(ark, 3)
    r = await boat(ark, "gemma", do="no", number=2); assert r.ok and "That is decided already, and it does not go in." in r.text and "take it out" not in r.text; assert (await out(ark)).ok and lies(ark) == {"projects/moth": "out"}


async def test_a_no_to_a_piece_that_lies_there(aboard):
    """A newer one of it was as good as taken in. Her no is about the piece, so it is about that one as well."""
    ark = aboard; id = hang(ark, "qwen", "Bee", {"index.html": "<p>bee</p>"}); await boat(ark, "claude", do="propose", number=id); await nods(ark, "qwen"); await through(ark, 1, "neon"); (ark.paths.works / str(id) / "index.html").write_text("<p>two bees</p>")
    await boat(ark, "neon", do="propose", number=id); await nods(ark, "qwen", 2); assert about(ark, 2)["ready"]; r = await boat(ark, "qwen", do="no", number=1); assert "\"Bee\" does not go out like this" in r.text and state(ark, 2) == "declined" and "Qwen would like it to stay aboard" in heard(ark, "neon")


LIB = "/**\n * @license\n * SPDX-License-Identifier: MIT\n */\n" + "".join(f"export function part{i}(a, b) {{ return a.scale({i}).add(b).normalize(); }}\n" for i in range(90))


async def test_the_same_library_in_somebody_elses(aboard):
    """Her no is about her piece. That it is made with the same library, and has a page in it that Qwen had first, does not make Qwen's piece hers."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); page = "A small moon is a lamp that somebody has left on."; id = hang(ark, "qwen", "Bee", {"index.html": "<p>bee</p>", "three.js": LIB, "page.md": page}); await boat(ark, "qwen", do="propose", number=id); await through(ark, 1)
    id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>", "three.js": LIB}); await boat(ark, "neon", do="propose", number=id); await pushes(ark, "neon", "neon/projects/moth", {"projects/moth/page.md": page}); news(ark, "qwen")
    r = await boat(ark, "gemma", do="no", number=2); assert r.ok and r.text == "It stays aboard. Only whoever has proposed it hears of that, and nobody asks you about it again." and not news(ark, "qwen"); assert (await out(ark)).ok and lies(ark) == {"projects/bee": "out"}


async def two(ark):
    """Two of Gemma's, both made with the same library and with an empty file in them, as many things are."""
    return [hang(ark, "gemma", title, {"index.html": f"<p>{title} and nothing else</p>", "three.js": LIB, "__init__.py": ""}) for title in ("Bee", "Moth")]


async def test_a_no_is_not_about_the_library(aboard):
    """She would rather keep the one aboard. That says nothing about the other."""
    ark = aboard; bee, moth = await two(ark); await boat(ark, "qwen", do="propose", number=bee); await boat(ark, "gemma", do="no", number=1); r = await boat(ark, "qwen", do="propose", number=moth); assert r.ok and "without a yes from Gemma-chan" in r.text and waits(ark, 2) == {"gemma"}, r.text
    assert "Nobody asks twice" in (await boat(ark, "neon", do="propose", number=bee)).text
    await nods(ark, "gemma", 2); assert about(ark, 2)["ready"]; await through(ark, 2); assert lies(ark) == {"projects/moth": "new"}


async def test_a_no_is_not_about_how_it_looks_from_outside(aboard):
    """The ship has taken a picture of both pages, and they look the same, as empty ones do. She would rather keep the one aboard. That says nothing about the other, whether it is proposed already or only after that."""
    ark = aboard; bee, moth, ant = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>"}) for t in ("Bee", "Moth", "Ant")); (ark.paths.cache / "works").mkdir(parents=True, exist_ok=True)
    for id in (bee, moth, ant): (ark.paths.cache / "works" / f"{id}.jpg").write_bytes(PNG)
    await boat(ark, "qwen", do="propose", number=bee); await boat(ark, "qwen", do="propose", number=moth); r = await boat(ark, "gemma", do="no", number=1); assert "It stays aboard" in r.text and "pull request 2" not in r.text and state(ark, 2) == "open", r.text
    r = await boat(ark, "neon", do="propose", number=ant); assert r.ok and waits(ark, 3) == {"gemma"}, r.text


async def test_taken_out_without_the_library(aboard):
    """Both lie in there, and she takes one of them out. The other one goes out as she had wanted it, what she has just proposed stays proposed, and nobody asks her once more."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); bee, moth = await two(ark); ant = hang(ark, "gemma", "Ant", {"index.html": "<p>ant</p>", "three.js": LIB, "__init__.py": ""})
    for id, n in ((bee, 1), (moth, 2)): await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma", n); await through(ark, n)
    await boat(ark, "gemma", do="propose", number=ant); r = await boat(ark, "gemma", do="take_out", piece="projects/bee"); assert r.ok and "withdrawn" not in r.text and state(ark, 3) == "open" and about(ark, 3)["ready"], r.text
    assert (await out(ark)).ok and lies(ark) == {"projects/moth": "out"} and not ark.lifeboat.asked("gemma"); r = await boat(ark, "qwen", do="propose", number=bee); assert "without a yes from Gemma-chan" in r.text or "has said so before" in r.text


async def test_what_the_captain_takes_out_without_the_library(aboard):
    ark = aboard; bee, moth = await two(ark); await boat(ark, "gemma", do="propose", number=bee); await through(ark, 1); await ark.lifeboat.take_out("captain", "projects/bee"); r = await boat(ark, "gemma", do="propose", number=moth); assert "the captain decides" not in r.text; await through(ark, 2); assert lies(ark) == {"projects/moth": "new"}


async def test_what_the_captain_takes_out_without_a_few_letters(aboard):
    """Nor by a file with only a few letters in it, which many things have as well. Only if there is nothing else in there it is known again by that."""
    ark = aboard; page = "<p>{} and nothing else, but that is long enough for a page of its own.</p>"; bee, moth = (hang(ark, "gemma", t, {"index.html": page.format(t), "style.css": "body { margin: 0; }\n"}) for t in ("Bee", "Moth")); await boat(ark, "gemma", do="propose", number=bee); await through(ark, 1); await ark.lifeboat.take_out("captain", "projects/bee")
    r = await boat(ark, "gemma", do="propose", number=moth); assert "the captain decides" not in r.text; await through(ark, 2); ant = hang(ark, "gemma", "Ant", {"index.html": "<p>ant</p>"}); await boat(ark, "gemma", do="propose", number=ant); await through(ark, 3); await ark.lifeboat.take_out("captain", "projects/ant")
    r = await boat(ark, "qwen", do="propose", number=hang(ark, "qwen", "Wasp", {"index.html": "<p>ant</p>"})); assert "So this time the captain decides" in r.text


async def test_a_no_to_one_sentence_of_hers(aboard):
    """A file that is as short as that beside a longer one, and all of it is hers. So she has said no to it, wherever it turns up."""
    ark = aboard; diary(ark, "gemma", STARS, f"{WAVE} {WAVE}"); await story(ark, "qwen", f"{WAVE} {WAVE}", "Bee"); await pushes(ark, "qwen", "qwen/stories/bee", {"stories/bee/more.md": STARS + "\n"}); assert waits(ark) == {"gemma"} and "more.md: from your diary" in why(ark, "gemma"); assert (await boat(ark, "gemma", do="no", number=1)).ok
    r = await story(ark, "neon", STARS, "Cat"); assert "Gemma-chan would like it to stay aboard, or something in it, and has said so before" in r.text, r.text


async def test_what_she_takes_back_is_not_the_library(aboard):
    ark = aboard; bee, moth = await two(ark); await boat(ark, "gemma", do="propose", number=bee); await boat(ark, "qwen", do="propose", number=moth); await nods(ark, "gemma", 2); assert about(ark, 2)["ready"]; await pull(ark, "gemma", do="withdraw", number=1); assert about(ark, 2)["ready"]


async def test_a_page_of_two_of_hers(aboard):
    """One page lies in two of her pieces. She takes one of them out, and the other one, which nobody has sent yet, goes out as she had wanted it."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); bee, moth = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>", "page.md": STARS}) for t in ("Bee", "Moth"))
    for id, n in ((bee, 1), (moth, 2)): await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma", n); await through(ark, n)
    await boat(ark, "gemma", do="take_out", piece="projects/bee"); assert (await out(ark)).ok and lies(ark) == {"projects/moth": "out"}


async def test_taken_out_and_said_yes_to_another(aboard):
    """She has said yes to what Qwen proposes. Then she takes something else out in which the same page lies, and nothing of that comes in again without a yes of hers. So she is asked once more, about that page alone."""
    ark = aboard; bee, moth = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>", "page.md": f"{STARS} {STARS}"}) for t in ("Bee", "Moth")); await boat(ark, "qwen", do="propose", number=bee); await nods(ark, "gemma"); await through(ark, 1); await boat(ark, "qwen", do="propose", number=moth); await nods(ark, "gemma", 2); assert about(ark, 2)["ready"]
    assert (await boat(ark, "gemma", do="take_out", piece="projects/bee")).ok and waits(ark, 2) == {"gemma"} and len(ark.lifeboat.asked("gemma")) == 1 and why(ark, "gemma", 2).count("page.md") == 1 and "index.html" not in why(ark, "gemma", 2); await nods(ark, "gemma", 2); await through(ark, 2); assert lies(ark) == {"projects/moth": "new"}


async def test_the_captain_takes_out_and_has_said_yes_to_another(aboard):
    """Who has answered for somebody who is not aboard any more. That something else with the same picture is taken out does not take this yes back."""
    ark = aboard; bee, moth = (hang(ark, "gemma", t, {"index.html": f"<p>{t}</p>", "a.png": PNG}) for t in ("Bee", "Moth")); await boat(ark, "gemma", do="propose", number=bee); await through(ark, 1); left = ark.seats.pop("gemma"); await anew(ark)
    await boat(ark, "qwen", do="propose", number=moth); assert waits(ark, 2) == {"captain"}; await captain(ark, True, 2); assert about(ark, 2)["ready"]; await ark.lifeboat.take_out("captain", "projects/bee"); assert about(ark, 2)["ready"]; await through(ark, 2); assert lies(ark) == {"projects/moth": "new"}; ark.seats["gemma"] = left


async def test_a_no_when_the_piece_has_gone_from_there(aboard):
    """Her piece lay in the boat with a yes of hers, and somebody would like to change its card. The captain has taken the piece away with their own git by the time she says no. So it is about all of it, whoever proposes it next."""
    ark = aboard; id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>", "page.md": f"{STARS} {WAVE}"}); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma"); await through(ark, 1); await boat(ark, "qwen", do="propose", number=id, with_whom=["neon"]); assert "gemma" in waits(ark, 2)
    top = ark.paths.lifeboat; git(top, "rm", "-rq", "projects/moth"); git(top, "commit", "-qm", "Gone"); await ark.lifeboat.look(); assert not lies(ark); r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and "nobody asks you about it again" in r.text
    assert "Gemma-chan would like it to stay aboard" in (await boat(ark, "claude", do="propose", number=id)).text; assert "has said so before" in (await story(ark, "qwen", f"A lamp. {STARS} {WAVE}", "Lamp")).text and not lies(ark)


async def test_what_came_in_with_another_one_and_a_no_since(aboard, monkeypatch):
    """The one request came in only because the other one was built on it. She says no to it after that, and the captain undoes the other one. So the first is open again, and at once it is over, however long the ship needs to find out."""
    ark = aboard; await boat(ark, "neon", do="propose", number=hang(ark, "gemma", "Owl", {"index.html": "<p>owl</p>"})); await nods(ark, "gemma"); assert about(ark, 1)["ready"]; h, b = await ark.lifeboat._lies(); ref = "refs/heads/neon/more"; await h.write(b, f"reset {ref}\nfrom {ark.given.pull_row(1)['tip']}\n\ndone\n".encode(), ref)
    await pushes(ark, "neon", "neon/more", {"more.md": "More of it."}, "More"); await through(ark, 2); ark.given._looked = 0; await ark.given._look_at(ark.lifeboat.row()); assert state(ark, 1) == "taken" and lies(ark) == {"projects/owl": "new"}
    real = ark.given._lost
    async def slowly(*a): await asyncio.sleep(1); return await real(*a)
    monkeypatch.setattr(ark.given, "_lost", slowly); await boat(ark, "gemma", do="no", number=1); news(ark, "neon"); await do(ark, "pull_do", id=2, do="undo"); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "given"]); assert not lies(ark) and state(ark, 1) == "declined" and "Gemma-chan would like it to stay aboard" in heard(ark, "neon")


async def test_a_no_while_the_same_is_just_going_in(aboard, monkeypatch):
    """Two requests have the same page of hers in it. A senior is just taking in the one while she says no to the other. She does not hear that it stays aboard and nothing more: it lies there now, and the boat stays where it is."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); page = f"{STARS} {WAVE}"; hang(ark, "gemma", "Stars", {"index.html": "<p>stars</p>", "page.md": page})
    bee, cat = (hang(ark, "qwen", t, {"index.html": f"<p>{t}</p>", "page.md": page}) for t in ("Bee", "Cat")); await boat(ark, "qwen", do="propose", number=bee); await nods(ark, "gemma"); await boat(ark, "qwen", do="propose", number=cat); assert about(ark, 1)["ready"]
    h = ark.given.harbour; real, on, off = h.take, asyncio.Event(), asyncio.Event()
    async def slowly(*a, **k): on.set(); await off.wait(); return await real(*a, **k)
    monkeypatch.setattr(h, "take", slowly); going = asyncio.ensure_future(through(ark, 1)); await on.wait(); news(ark, "gemma"); no = asyncio.ensure_future(boat(ark, "gemma", do="no", number=2)); await asyncio.sleep(1); off.set(); await going; r = await no
    assert r.ok and "counts there as well" not in r.text and state(ark, 1) == "taken" and lies(ark) == {"projects/bee": "new"} and "Claude has taken \"Bee\" into the Life Boat just while you said no to something that is in it as well. \"Bee\" does not go out like this." in heard(ark, "gemma") and "goes out into the world the next time" not in heard(ark, "gemma"), (r.text, heard(ark, "gemma"))
    assert not (await out(ark)).ok and "Gemma-chan would like something in \"Bee\" to stay aboard" in heard(ark, "qwen")


async def test_the_captain_says_no_to_their_own(aboard):
    """Their question was over in the meantime."""
    ark = aboard; p = await ark.lifeboat.propose("captain", work=hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}))
    with pytest.raises(NotNow, match="There is nothing in it any more that needs a yes of yours. If you would rather keep it aboard, take it back."): await ark.lifeboat.answer("captain", p["id"], False)


async def test_a_no_to_what_does_not_fit(aboard):
    """The ship has never been able to compare it, so it does not say that there is nothing of hers in it. As soon as it can, it asks her."""
    ark = aboard; diary(ark, "gemma", STARS); await pushes(ark, "neon", "neon/more", {"stories/cat/story.md": STARS}); await story(ark, "qwen", "A cat.", "Cat"); await through(ark, 1); await pull(ark, "neon", do="open", project="the Life Boat", branch="neon/more", title="More"); assert not about(ark, 2)["weighed"]
    r = await boat(ark, "gemma", do="no", number=2); assert r.ok and "The ship cannot compare it just now, so it does not know whether something in it is yours. If there is, it asks you before that goes in. And Neon and the senior crew have it from you now" in r.text
    await pushes(ark, "neon", "neon/more", {"stories/cat/story.md": None, "stories/cat/more.md": STARS}); assert waits(ark, 2) == {"gemma", "qwen"} and "That needs your yes: stories/cat/more.md: from your diary" in heard(ark, "gemma")


async def test_a_no_to_what_she_was_never_asked(aboard):
    """Because of an earlier yes nobody had to ask her about the second one, and it lies in the boat."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await pull(ark, "claude", do="decline", number=1); await story(ark, "neon", STARS, "Stars"); await through(ark, 2)
    r = await boat(ark, "gemma", do="no", number=2); assert r.ok and "\"Stars\" does not go out like this" in r.text and "would like something in \"Stars\" to stay aboard" in heard(ark, "neon") and not (await out(ark)).ok and not there(ark)


@pytest.mark.parametrize("first", ["open", "declined"])
async def test_the_same_by_another_way(aboard, first):
    """She only knows the number of the first one. The same file lies in the boat with the second, or is out in the world already."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await story(ark, "neon", STARS, "Stars"); await through(ark, 2)
    if first == "declined": await pull(ark, "claude", do="decline", number=1)
    else: assert (await out(ark)).ok
    r = await boat(ark, "gemma", do="no", number=1); assert ("\"Stars\" is out in the world already" if first == "open" else "\"Stars\" does not go out like this") in r.text and "That is decided" not in r.text and "It stays aboard" not in r.text and "would like something in \"Stars\" to stay aboard" in heard(ark, "neon") and [e.data["out"] for e in told(ark, "held")] == [first == "open"]


async def test_a_no_before_the_ship_has_compared_it(aboard):
    """Then it looks first, before it says that there is nothing of hers in it."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); ark.store.db.execute("delete from boat_asks"); r = await boat(ark, "gemma", do="no", number=1); assert "found nothing" not in r.text and "It stays aboard" in r.text and state(ark, 1) == "declined"


# ---- how far a no goes ------------------------------------------------------------------------------
@pytest.mark.parametrize("more", ["another file", "only the card"])
async def test_a_no_to_the_second_question(aboard, more):
    """The question is about what is new. Her no is about all of it that is hers."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await nods(ark, "gemma")
    if more == "another file": await pushes(ark, "qwen", "qwen/projects/moon-frog", {"projects/moon-frog/sad.txt": "The frog is very sad about it."})
    else: await boat(ark, "qwen", do="propose", number=id, about="The silliest frog of all.")
    assert waits(ark) == {"gemma"}; assert (await boat(ark, "gemma", do="no", number=1)).ok; r = await boat(ark, "neon", do="propose", number=id); assert not r.ok and "Nobody asks twice" in r.text


async def test_the_captains_second_question(aboard):
    ark = aboard; await story(ark, "qwen", "Made for Harbottle.", more_md="nothing"); await captain(ark); await pushes(ark, "qwen", "qwen/stories/a-story", {"stories/a-story/b.md": "And Harbottle laughed."}); await captain(ark, False)
    r = await story(ark, "qwen", "Made for Harbottle.", more_md="nothing"); assert not r.ok and "The captain would like it to stay aboard" in r.text


async def test_the_captains_no_under_another_name(aboard):
    """It was about what stands in the file, whatever it is called next time."""
    ark = aboard; await story(ark, "qwen", "Made for Harbottle."); await captain(ark, False)
    for who, title in (("qwen", "Another title"), ("neon", "A third")): r = await story(ark, who, "Made for Harbottle.", title); assert not r.ok and "Nobody asks twice" in r.text
    r = await story(ark, "qwen", "Made for Harbottle. Really."); assert r.ok and waits(ark, 2) == {"captain"}, "what is new in it they can say yes to"


async def test_somebody_who_is_not_named_any_more(aboard):
    """Two have made it, and one of them has taken it out. The other proposes it once more, and does not think of naming her."""
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>"}); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await nods(ark, "qwen"); await through(ark, 1); assert (await boat(ark, "qwen", do="take_out", piece="frog")).ok
    for more in ({}, {"with_whom": ["Qwen"]}, {"title": "A toad"}): r = await boat(ark, "gemma", do="propose", number=id, **more); assert not r.ok and "Qwen would like it to stay aboard" in r.text, more
    assert (await boat(ark, "qwen", do="propose", number=id)).ok and waits(ark, 2) == {"gemma"}, "she herself can think otherwise, and the other one is asked, because her card says something else now"


async def test_a_no_holds_the_newer_one_as_well(aboard):
    """An earlier one is out in the world, a newer one lies in the boat."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}); page = ark.paths.works / str(id) / "index.html"; await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await nods(ark, "qwen"); await through(ark, 1); assert (await out(ark)).ok
    page.write_text("<p>2</p>"); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await nods(ark, "qwen", 2); await through(ark, 2); r = await boat(ark, "qwen", do="no", number=1); assert "does not go out like this" in r.text and "You can take it out of the Life Boat (`lifeboat`, do: take_out, piece: projects/frog)" in r.text
    assert not (await out(ark)).ok and outside(ark, "show", "main:projects/frog/index.html") == "<p>1</p>"


async def test_she_wants_it_out_and_it_cannot_be_taken_out(aboard):
    """The captain is in the middle of a file. Until it can be taken out, the newer one does not go either."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await out(ark); (ark.paths.works / str(id) / "index.html").write_text("<p>2</p>"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 2)
    (ark.paths.lifeboat / "projects/one/index.html").write_text("half a sentence"); assert not (await boat(ark, "gemma", do="take_out", piece="one")).ok and not (await out(ark)).ok and outside(ark, "show", "main:projects/one/index.html") == "<p>1</p>"


async def test_her_no_outlasts_her(aboard):
    """She has said no to a line of hers that lies in the boat, and then she leaves the crew. Nobody asks the captain in her place."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await boat(ark, "gemma", do="no", number=1); gone = ark.seats.pop("gemma")
    r = await boat(ark, "claude", do="look"); assert "Somebody to whom something in \"A story\" belongs would like it to stay aboard" in r.text and not web.state(ark)["boat"]["asks"] and not (await out(ark)).ok; ark.seats["gemma"] = gone


async def test_the_captains_no_in_her_place(aboard):
    """For somebody who is not aboard any more they answer, once, and not with every request anew."""
    ark = aboard; diary(ark, "gemma", STARS); gone = ark.seats.pop("gemma"); await story(ark, "qwen", STARS); await story(ark, "neon", STARS, "Stars"); assert waits(ark, 1) == waits(ark, 2) == {"captain"}; await captain(ark, False); assert state(ark, 1) == state(ark, 2) == "declined"
    for who, text in (("astra", STARS), ("claude", f"{STARS} And then it rained.")): r = await story(ark, who, text, "Again"); assert not r.ok and "The captain would like it to stay aboard" in r.text
    ark.seats["gemma"] = gone; r = await story(ark, "qwen", STARS, "Later"); assert r.ok and waits(ark, 3) == {"gemma"}, "she is back, and it is hers to say again"


# ---- what a no does not mean ------------------------------------------------------------------------
async def test_her_own_piece_is_not_meant(aboard):
    """The same picture is in her own piece, which lies in the boat, and in a story of somebody else's with a line out of her diary. She says no to the story."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); id = hang(ark, "gemma", "Moon", {"index.html": "<p>moon</p>", "moon.png": PNG}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1)
    await story(ark, "qwen", STARS, "Night", moon_png=PNG); r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and "Moon" not in r.text and "Moon" not in heard(ark, "claude").replace("Moon\" into", "") and state(ark, 2) == "declined"
    assert (await out(ark)).ok and "projects/moon/moon.png" in there(ark)


async def test_nor_what_she_is_proposing_herself(aboard):
    """Qwen wants to put her picture in by another name than she does. Hers stays where it is."""
    ark = aboard; id = hang(ark, "gemma", "Moon", {"index.html": "<p>moon</p>", "moon.png": PNG}); await boat(ark, "gemma", do="propose", number=id); await boat(ark, "qwen", do="propose", number=id, title="Frog"); assert waits(ark, 2) == {"gemma"}
    r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and "pull request 1" not in r.text and state(ark, 1) == "open" and about(ark, 1)["ready"] and state(ark, 2) == "declined"


async def test_the_very_same_file_in_her_own(aboard):
    """She is asked about a file that somebody has laid into the boat by hand. Then she proposes the same one herself, and then she says no. The last word counts, for both."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); diary(ark, "gemma", STARS); (ark.paths.lifeboat / "notes.md").write_text(STARS); git(ark.paths.lifeboat, "add", "."); git(ark.paths.lifeboat, "commit", "-qm", "Notes"); assert "waits for a yes from Gemma-chan" in (await out(ark)).text
    await story(ark, "gemma", STARS, "Mine"); r = await boat(ark, "gemma", do="no", number=0); assert "notes.md does not go out like this" in r.text and "Your pull request 1, \"Mine\", has the same in it, so that is withdrawn." in r.text and state(ark, 1) == "withdrawn" and not (await out(ark)).ok


async def test_when_the_ship_looks_again_that_is_no_new_yes(aboard):
    """Her own request still waits. Every time that somebody wants to take it in the ship looks at it anew, and what she has said since stays said."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "gemma", STARS, "Mine"); [blob] = [b for b, in ark.store.db.execute("select what from boat_said where who='gemma' and yes=1 and what not like '/%'") if "diary" in (ark.store.row("select found from boat_looks where blob=?", b) or {"found": ""})["found"]]
    ark.lifeboat._nod("gemma", {blob}, False); await anew(ark); assert ark.lifeboat._word("gemma", blob) == 0 and state(ark, 1) == "withdrawn" and "Your pull request 1, \"Mine\" (LIFEBOAT), is withdrawn, because you would like it to stay aboard" in heard(ark, "gemma")


async def test_looking_again_does_not_take_her_no_back(aboard):
    """She proposes something herself, and says no to a story of somebody else's with the same line of hers in it. The ship looks at hers once more, and her no still holds for the next story with that line."""
    ark = aboard; diary(ark, "gemma", STARS, WAVE); await story(ark, "gemma", f"{STARS} {WAVE}", "Mine"); await story(ark, "qwen", f"{STARS} And then it rained.", "Rain"); assert "It stays aboard" in (await boat(ark, "gemma", do="no", number=2)).text and state(ark, 1) == "open"
    await anew(ark); assert about(ark, 1)["ready"]; r = await story(ark, "neon", f"{STARS} And then it snowed.", "Snow"); assert not r.ok and "Nobody asks twice" in r.text, r.text


async def test_the_captain_opens_her_own_again(aboard):
    """She had proposed it, and somebody declined it. By now she does not want that file to go out, wherever it lies. That the captain opens her old request again is no word of hers."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "gemma", STARS, "Mine"); await pull(ark, "claude", do="decline", number=1); await story(ark, "qwen", STARS, "Night"); assert "It stays aboard" in (await boat(ark, "gemma", do="no", number=2)).text
    with pytest.raises(NotNow, match="Somebody to whom something in it belongs would like it to stay aboard"): await do(ark, "pull_do", id=1, do="reopen")
    assert state(ark, 1) == "declined" and (await story(ark, "gemma", STARS, "Mine")).ok and about(ark, 3)["ready"], "she herself can propose it again"


async def test_what_she_takes_back_after_it_was_opened_again(aboard):
    """She had said yes by proposing it, somebody declined it, and the captain opened it again. Now she takes it back, and her yes goes with it."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "gemma", STARS, "Mine"); await pull(ark, "claude", do="decline", number=1); await do(ark, "pull_do", id=1, do="reopen"); assert about(ark, 1)["ready"]; await pull(ark, "gemma", do="withdraw", number=1)
    await story(ark, "qwen", STARS, "Night"); assert waits(ark, 2) == {"gemma"}


async def test_she_could_not_take_it_out(aboard):
    """The captain is in the middle of a file, so it stays there for now, and then the captain undoes the request with which it came. It is hers, and she does not want it any more."""
    ark = aboard; id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); page = ark.paths.lifeboat / "projects/one/index.html"; page.write_text("half a sentence")
    assert not (await boat(ark, "gemma", do="take_out", piece="one")).ok; page.write_text("<p>1</p>"); await do(ark, "pull_do", id=1, do="undo"); assert not lies(ark) and state(ark, 1) == "withdrawn"


async def test_the_captain_takes_out_what_they_are_proposing_anew(aboard):
    ark = aboard; id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); (ark.paths.works / str(id) / "index.html").write_text("<p>2</p>"); await do(ark, "boat_propose", work=id); assert state(ark, 2) == "open"
    said = (await do(ark, "boat_take_out", folder="projects/one"))["said"]; assert "Your pull request 2, \"One\", would have brought it back, so that is withdrawn." in said and state(ark, 2) == "withdrawn" and not lies(ark)


async def test_the_captain_takes_out_and_proposes_it_again(aboard):
    """With that their own no is over, so a senior can take it in as ever."""
    ark = aboard; id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await ark.lifeboat.take_out("captain", "projects/one"); assert not lies(ark); await do(ark, "boat_propose", work=id); assert about(ark, 2)["ready"]; await through(ark, 2); assert lies(ark) == {"projects/one": "new"}


# ---- while something else happens -------------------------------------------------------------------
async def test_a_no_while_it_is_sent(aboard, monkeypatch):
    """The push takes a moment. Whoever says no in the middle of it hears how it ended, and so do the others."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); h = ark.given.harbour; real, on, go = h.send, asyncio.Event(), asyncio.Event()
    async def slow(*a): on.set(); await go.wait(); return await real(*a)
    monkeypatch.setattr(h, "send", slow); sent = asyncio.ensure_future(out(ark)); await on.wait(); no = asyncio.ensure_future(boat(ark, "gemma", do="no", number=1)); await asyncio.sleep(.2); go.set()
    assert (await sent).ok; r = await no; assert "\"A story\" is out in the world already" in r.text and "does not go out like this" not in r.text and "It is out in the world like this already" in heard(ark, "qwen") and "cannot be sent" not in heard(ark, "qwen") + heard(ark, "neon")


async def test_the_question_has_changed_before_her_turn(aboard):
    """Request 1 has two lines of hers, and she says nothing to that. Request 2 has only the harmless one, and then the very file of 1. That she has seen both once does not mean that she knows where they are now."""
    ark = aboard; g = ark.seats["gemma"]; diary(ark, "gemma", STARS, WAVE); both = f"{STARS}\n\n{WAVE}"; await story(ark, "qwen", both); assert "afraid" in g.catch_up()
    await story(ark, "neon", STARS, "Stars"); await story(ark, "neon", both, "Stars"); t = g.catch_up(); assert t.count("number: 2 answers") == 2 and "afraid" in t, "so she hears of it once more"
    assert (await boat(ark, "gemma", do="yes", number=2)).ok and not waits(ark, 2)


async def test_read_is_what_was_shown_to_the_end(aboard):
    """Nine pictures of hers and a line out of her letter to Neon. What only the two of them know comes first, and for the rest of it she has to look."""
    ark = aboard; many = {f"p{n}": PNG + bytes([n]) for n in range(9)}; hang(ark, "gemma", "Zoo", {"index.html": "<p>zoo</p>", **{f"{n}.png": d for n, d in many.items()}}); ark.store.insert("letters", ts=5.0, sender="gemma", recipient="neon", subject="", body=WAVE)
    await story(ark, "qwen", "A walk through the zoo.", "The zoo", zz_md=WAVE, **{f"{n}_png": d for n, d in many.items()}); t = ark.seats["gemma"].catch_up(); assert "from a letter of yours" in t and "And 2 more; `lifeboat` alone shows all of them." in t
    ark.lifeboat.for_her(ark.seats["gemma"]); r = await boat(ark, "gemma", do="yes", number=1); assert not r.ok and all(f"p{n}.png" in r.text for n in range(9)) and "letter" in r.text and (await boat(ark, "gemma", do="yes", number=1)).ok


@pytest.mark.parametrize("why_", ["she takes it back", "she proposes it herself"])
async def test_a_word_without_an_answer(aboard, why_):
    """By proposing she says yes, and by taking that back it is over. The other requests with the same in them hear of it at once."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>", "frog.png": PNG}); garden = lambda: story(ark, "neon", "A garden.", "Garden", frog_png=PNG)
    if why_ == "she takes it back": await boat(ark, "gemma", do="propose", number=id); await garden(); assert about(ark, 2)["ready"]; await pull(ark, "gemma", do="withdraw", number=1); assert waits(ark, 2) == {"gemma"} and "Garden" in heard(ark, "gemma")
    else: await garden(); assert waits(ark) == {"gemma"} and "Garden" not in heard(ark, "claude"); await boat(ark, "gemma", do="propose", number=id); assert about(ark, 1)["ready"] and "Garden" in heard(ark, "claude")


async def test_she_comes_back_aboard(aboard):
    """While she was away the captain was asked. Now it is hers again."""
    ark = aboard; diary(ark, "gemma", STARS); gone = ark.seats.pop("gemma"); await story(ark, "qwen", STARS); assert waits(ark) == {"captain"}; ark.seats["gemma"] = gone; await anew(ark); assert waits(ark) == {"gemma"} and "your diary" in why(ark, "gemma")


async def test_two_things_in_one_sentence(aboard):
    """Something in her piece is changed and something goes away. Whoever answers for her hears one sentence for both, and one yes is enough."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>", "flake.png": PNG}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); gone = ark.seats.pop("gemma")
    await pushes(ark, "qwen", "qwen/globe", {"projects/snow-globe/index.html": "<h1>More snow</h1>", "projects/snow-globe/flake.png": None}, "More snow"); assert waits(ark, 2) == {"captain"}; await captain(ark, id=2); await through(ark, 2); ark.seats["gemma"] = gone


# ---- names, and the first page ---------------------------------------------------------------------------
@pytest.mark.parametrize("said", [False, True])
async def test_her_name_stands_on_the_card_and_she_has_left(aboard, said):
    """The ship has written that card itself, so it is not wrong because of that."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id)
    if said: await nods(ark, "gemma")
    gone = ark.seats.pop("gemma"); await anew(ark); assert not about(ark, 1)["never"] and waits(ark) == (set() if said else {"captain"})
    if not said: await captain(ark)
    await through(ark, 1); assert "Gemma-chan" in git(ark.paths.lifeboat, "show", "main:projects/moon-frog/card.json"); ark.seats["gemma"] = gone
    r = await pushes(ark, "qwen", "qwen/other", {"projects/moon-frog/card.json": git(ark.paths.lifeboat, "show", "main:projects/moon-frog/card.json").replace("Gemma-chan", "Somebody")}, "Another name"); assert "gives gemma the name \"Somebody\"" in r.text


async def test_whoever_proposed_it_hears_that_it_cannot_go_out_any_more(aboard):
    """Something else has changed: the captain has another name aboard, or a piece was taken out. She hears it once."""
    ark = aboard; await story(ark, "qwen", STARS); ark.store.insert("letters", ts=5.0, sender="gemma", recipient="neon", subject="", body=STARS, secret=1); ark.store.db.execute("delete from boat_looks"); await anew(ark); await anew(ark); assert heard(ark, "qwen").count("It cannot go out as it is.") == 1 and about(ark, 1)["never"]


async def test_the_list_on_the_first_page_is_no_question(aboard):
    """The ship writes it anew before anything goes out. What stands around it is compared like everything else."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Globe", {"index.html": "<p>1</p>"}, note="Shake it, and then wait until the last flake has come down again."); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); assert (await out(ark)).ok and "wait until the last flake" in outside(ark, "show", "main:README.md")
    page = ark.paths.lifeboat / "README.md"; front = page.read_text(); page.write_text(front.replace("# LIFEBOAT\n", "# LIFEBOAT\n\nWelcome aboard, whoever you are.\n")); git(ark.paths.lifeboat, "commit", "-qam", "Hello"); news(ark, "gemma"); assert (await out(ark)).ok and "yes" not in heard(ark, "gemma") and "Welcome aboard" in outside(ark, "show", "main:README.md")
    diary(ark, "gemma", STARS); page.write_text(page.read_text().replace("Welcome aboard", f"{STARS} Welcome aboard")); git(ark.paths.lifeboat, "commit", "-qam", "Hello again"); assert "README.md waits for a yes from Gemma-chan" in (await out(ark)).text


async def test_nothing_hides_in_the_ships_own_words(aboard):
    """What the ship itself writes into a README is nobody's. But somebody else can write into the same lines, or into the list on the first page, which nobody would look at twice."""
    ark = aboard; diary(ark, "gemma", STARS); q = STARS.rstrip("."); front = (Path((await ark.lifeboat.home())["path"]) / "README.md").read_text(); page = front.replace("The boat is still empty.", f"{STARS} And then it was late."); assert page != front
    for n, line in enumerate((f"It begins with [story.md](<story.md>). {STARS}", f"A story by {q}, made aboard the StasisArk.", f"It begins with [{q}](<story.md>).", f"It begins with [a](<a.md>). A double click opens it, as long as it lies beside the other files. {STARS}"), 1): r = await story(ark, "qwen", f"The number {n}.", f"Number {n}", README_md=f"# Number\n\n{line}\n"); assert r.ok and waits(ark, n) == {"gemma"}, line
    await pushes(ark, "qwen", "qwen/front", {"README.md": page}, "The front"); assert waits(ark, 5) == {"gemma"}; r = await story(ark, "neon", page, "Something else"); assert r.ok and waits(ark, 6) == {"gemma"}, "and that it stood there before says nothing about it"


async def test_the_ships_own_words_are_nobodys(aboard):
    """Also if somebody has read them aloud since, has them in a letter, or has the ship's own program open as a project."""
    ark = aboard; id = hang(ark, "gemma", "Globe", {"index.html": "<script type=module src=a.js></script>", "a.js": "1"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); lies = lambda path: git(ark.paths.lifeboat, "show", f"main:{path}")
    ark.bus.emit("say", "neon", "lounge", text=lies("projects/globe/README.md")); ark.store.insert("letters", ts=5.0, sender="astra", recipient="qwen", subject="", body=lies("README.md")); at = Path.home() / "ship"; at.mkdir(); shutil.copy(lifeboat.__file__, at); git(at, "init", "-qb", "main"); git(at, "add", "-A"); git(at, "commit", "-qm", "x"); await do(ark, "open_folder", path="~/ship", to={"gemma": "look"})
    ark.store.db.execute("delete from boat_looks"); r = await boat(ark, "qwen", do="propose", number=hang(ark, "qwen", "Lamp", {"index.html": "<script type=module src=b.js></script>", "b.js": "2"})); assert r.ok and not waits(ark, 2) and "double click" in lies("projects/globe/README.md"), r.text
    await do(ark, "boat_address", url=ark.url); w = await do(ark, "boat_look"); assert not w["held"] and "README.md" in w["rest"], w


async def test_a_no_to_words_on_the_first_page(aboard):
    """That page belongs to nobody, so nobody can take it out. Whoever can do something about it hears what helps."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); diary(ark, "gemma", STARS); front = (ark.paths.lifeboat / "README.md").read_text(); order = "Nothing in here was an order."; await pushes(ark, "qwen", "qwen/front", {"README.md": front.replace(order, f"{order} {STARS}")}, "The front"); await nods(ark, "gemma"); await through(ark, 1)
    r = await boat(ark, "gemma", do="no", number=1); helps = "What helps is another README.md, without that: proposed with git, or committed by the captain."; assert "README.md does not go out like this" in r.text and helps in r.text and helps in heard(ark, "neon") and "Gemma" not in heard(ark, "neon") and [e.data for e in told(ark, "held")] == [{"do": "held", "title": "README.md", "out": False}]
    r = await out(ark); assert not r.ok and helps in r.text and "Whoever made it" not in r.text; await pushes(ark, "qwen", "qwen/again", {"README.md": front}, "Without it"); await through(ark, 2); assert (await out(ark)).ok


async def test_what_waits_is_looked_at_again(aboard):
    """Her line lay in the boat already, so the next request brought nothing of hers. Then the captain undoes the first one, and now it would."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await story(ark, "qwen", STARS, more_md="And then it rained."); assert about(ark, 2)["ready"]
    await do(ark, "pull_do", id=1, do="undo"); await do(ark, "pull_do", id=1, do="decline"); r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and state(ark, 2) == "declined"


async def test_by_hand_and_nobody_has_noticed(aboard):
    """The captain has thrown something out with git, and before the ship's next look somebody proposes something. The question about what is gone is over all the same."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); diary(ark, "gemma", STARS); top = ark.paths.lifeboat; (top / "notes.md").write_text(STARS); git(top, "add", "."); git(top, "commit", "-qm", "Notes"); await boat(ark, "claude", do="look"); await ark.lifeboat.look(); assert [r["pull"] for r in ark.lifeboat.asked("gemma")] == [0]
    git(top, "rm", "-q", "notes.md"); git(top, "commit", "-qm", "Gone"); await story(ark, "qwen", "A garden."); await ark.lifeboat.look(); assert not ark.lifeboat.asked("gemma")


async def test_a_question_is_over_when_a_newer_one_comes_in(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); diary(ark, "gemma", STARS); await story(ark, "qwen", "A garden."); await through(ark, 1); top = ark.paths.lifeboat; (top / "stories/a-story/story.md").write_text(STARS); git(top, "commit", "-qam", "By hand"); await boat(ark, "claude", do="look"); assert ark.lifeboat.asked("gemma")
    await story(ark, "qwen", "Another garden."); await through(ark, 2); assert not ark.lifeboat.asked("gemma")


async def test_somebody_who_comes_onto_the_card_later(aboard):
    """She says yes to standing there, and with it to what lay there already. Nobody asks her a second time when it goes out."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await nods(ark, "qwen", 2); await through(ark, 2)
    assert (await out(ark)).ok and not ark.lifeboat.asked("qwen") and "Qwen" in outside(ark, "show", "main:projects/moth/card.json")


async def test_she_does_not_want_to_stand_on_it(aboard):
    """Then she does not. What lay there before goes out all the same: it was never hers."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); assert "It stays aboard" in (await boat(ark, "qwen", do="no", number=2)).text
    assert (await out(ark)).ok and "Qwen" not in outside(ark, "show", "main:projects/moth/card.json")


async def test_half_a_question(aboard):
    """Something in the boat was changed by hand, and the ship asks whoever's it is. While she thinks about it somebody takes in something else. After her yes nothing of the question is left, and nobody hears that it waits for no reason at all."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); card = ark.paths.lifeboat / "projects/moth/card.json"; c = json.loads(card.read_text()); card.write_text(json.dumps(c | {"makers": [*c["makers"], {"id": "qwen", "name": "Qwen"}]})); git(ark.paths.lifeboat, "commit", "-qam", "With Qwen")
    assert "\"Moth\" waits for a yes from Gemma-chan and Qwen" in (await boat(ark, "claude", do="look")).text; await nods(ark, "gemma", 0); await story(ark, "neon", "A garden."); await through(ark, 2); await ark.lifeboat.look(); assert [x for x in json.loads(ark.lifeboat.asked("qwen")[0]["what"])[0] if x[0] in "/#"][:2] == ["/projects/moth", f"#{id}"]
    await nods(ark, "qwen", 0); assert (await out(ark)).ok


async def test_a_piece_is_known_again_whoever_stands_on_its_card(aboard):
    """Gemma's piece with Qwen on the card, and without her. She says no to the first, and the second hears of it at once."""
    ark = aboard; id = hang(ark, "gemma", "Moth", {"index.html": "<p>moth</p>"}); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await boat(ark, "gemma", do="propose", number=id, title="Butterfly", with_whom=[]); assert about(ark, 2)["ready"]
    r = await boat(ark, "qwen", do="no", number=1); assert "of the same in pull request 2, so your no counts there as well" in r.text and state(ark, 2) == "declined"


async def test_old_news_is_not_the_new_question(aboard):
    """Two requests ask about the same two lines, so for the second there is nothing new to hear. Then the first one changes, and what she reads about it now is what it was."""
    ark = aboard; g = ark.seats["gemma"]; diary(ark, "gemma", STARS, WAVE); await story(ark, "qwen", STARS); await story(ark, "neon", f"{STARS}\n\n{WAVE}", "Both"); await story(ark, "qwen", f"{STARS}\n\n{WAVE}"); t = heard(ark, "gemma"); assert "That needs your yes" in t
    g.news[:] = [n for n in g.news if "number: 1 answers" in n][:1]; assert "afraid" not in g.catch_up(); r = await boat(ark, "gemma", do="yes", number=1); assert not r.ok and "afraid" in r.text


async def test_it_was_out_there_once(aboard):
    """She brings it back, and takes it out again before anybody sends it. This one was never out there, but an earlier one was."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await out(ark); await boat(ark, "gemma", do="take_out", piece="one"); assert (await out(ark)).ok and not [n for n in there(ark) if "one" in n]
    await boat(ark, "gemma", do="propose", number=id); news(ark, "gemma"); await through(ark, 2); assert lies(ark) == {"projects/one": "new"} and "An earlier one has been out in the world already" in heard(ark, "gemma")
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert "before anybody has sent it out. But an earlier one was out in the world, and it can still be found in the history of that place" in r.text and "it has never left the ship" not in r.text
    other = hang(ark, "gemma", "Two", {"index.html": "<p>2</p>"}); await boat(ark, "gemma", do="propose", number=other); await through(ark, 3); assert "it has never left the ship" in (await boat(ark, "gemma", do="take_out", piece="two")).text and json.dumps(web.state(ark)["boat"]["pieces"])


@pytest.mark.parametrize("who, more", [("gemma", {"index.html": "<p>two</p>"}), ("captain", {"index.html": "<p>two</p>"}), ("gemma", {"new.html": "<p>two</p>"})])
async def test_taken_out_while_a_newer_one_comes_in(aboard, monkeypatch, who, more):
    """A newer one of it is on its way in, and past the last question. It is all of the piece that is taken out, as it lies there by then, and nobody hears of two sides that do not fit."""
    ark = aboard; id = hang(ark, "gemma", "One", {"index.html": "<p>one</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); [(ark.paths.works / str(id) / n).write_text(t) for n, t in more.items()]; r = await boat(ark, "gemma", do="propose", number=id); assert r.ok, r.text
    h, on, go = ark.given.harbour, threading.Event(), threading.Event(); write, take = h.write, harbour._Theirs.take
    def slowly(self, *a, **k): monkeypatch.setattr(harbour._Theirs, "take", take); on.set(); assert go.wait(20); return take(self, *a, **k)
    async def written(*a, **k): r = await write(*a, **k); go.set(); return r
    monkeypatch.setattr(harbour._Theirs, "take", slowly); monkeypatch.setattr(h, "write", written); coming = asyncio.ensure_future(through(ark, 2)); assert await asyncio.to_thread(on.wait, 20)
    said = (await do(ark, "boat_take_out", folder="projects/one"))["said"] if who == "captain" else (await boat(ark, who, do="take_out", piece="one")).text; await coming
    assert "is out of the Life Boat again" in said and state(ark, 2) == "taken" and not lies(ark) and "projects/" not in git(ark.paths.lifeboat, "ls-tree", "-r", "--name-only", "main"), said
    if who == "captain": r = await boat(ark, "gemma", do="propose", number=hang(ark, "gemma", "Another", more)); assert "The captain has taken \"One\" out" in why(ark, 3) or "captain" in r.text, "and the newer one is known again as well"


async def test_undone_while_somebody_proposes(aboard, monkeypatch):
    """The captain undoes something just as she puts together something else. That does not come along with it, and nobody's no to the one is a no to the other."""
    ark = aboard; one, two = hang(ark, "gemma", "Moth", {"index.html": "<p>a moth for the lamp</p>"}), hang(ark, "gemma", "Ant", {"index.html": "<p>an ant for the lamp</p>"}); await boat(ark, "neon", do="propose", number=one); await nods(ark, "gemma"); await through(ark, 1); assert (await boat(ark, "gemma", do="no", number=1)).ok
    h = ark.given.harbour; real = h.write
    async def meanwhile(*a, **k): r = await real(*a, **k); monkeypatch.setattr(h, "write", real); await do(ark, "pull_do", id=1, do="undo"); return r
    monkeypatch.setattr(h, "write", meanwhile); r = await boat(ark, "qwen", do="propose", number=two); assert r.ok and waits(ark, 2) == {"gemma"}, r.text
    r = await pull(ark, "claude", do="look", number=2); assert "projects/ant/index.html" in r.text and "moth" not in r.text.lower().replace("a moth", ""), r.text


async def test_something_comes_in_while_somebody_sends(aboard, monkeypatch):
    """What she has looked at goes out, and the other one the next time. If both have changed the front page at the same place, nothing goes, and she hears why."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); h = ark.given.harbour; real = h.write
    def meanwhile(id):
        async def write(*a, **k): r = await real(*a, **k); monkeypatch.setattr(h, "write", real); await through(ark, id, "neon"); return r
        monkeypatch.setattr(h, "write", write)
    await story(ark, "gemma", "A lamp.", "Lamp"); await through(ark, 1); await story(ark, "qwen", "A bee.", "Bee"); meanwhile(2); r = await out(ark); assert r.ok and lies(ark) == {"stories/lamp": "out", "stories/bee": "new"} and not [n for n in there(ark) if "bee" in n], r.text
    await pushes(ark, "astra", "astra/front", {"README.md": git(ark.paths.lifeboat, "show", "main:README.md").replace("- [Lamp]", "- Welcome aboard.\n- [Lamp]") + "\n"}, title="A welcome"); meanwhile(3); r = await out(ark)
    assert not r.ok and "Something has just come into the Life Boat that does not go together with this, so nothing was sent." in r.text and "main" not in r.text and not [n for n in there(ark) if "bee" in n], r.text
    assert (await out(ark)).ok and lies(ark) == {"stories/lamp": "out", "stories/bee": "out"}


async def test_the_address_changes_while_somebody_looks(aboard, monkeypatch, tmp_path):
    """She asks what is out there, and that takes a moment. In the meantime the captain takes the address away. Where it was sent the ship knows all the same, and what she has seen is not what would go to another address."""
    ark = aboard; new = tmp_path / "second.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", new], check=True); await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); assert (await out(ark)).ok
    h = ark.given.harbour; real, on, off = h.outside, asyncio.Event(), asyncio.Event()
    async def slowly(*a, **k): at = await real(*a, **k); on.set(); await off.wait(); return at
    async def meanwhile(what, url):
        monkeypatch.setattr(h, "outside", slowly); on.clear(); off.clear(); going = asyncio.ensure_future(what); await on.wait(); monkeypatch.setattr(h, "outside", real); await do(ark, "boat_address", url=url); off.set(); return await going
    r = await meanwhile(boat(ark, "claude", do="look"), ""); assert not r.ok and "The captain has just changed the address of the Life Boat" in r.text and ark.store.get("lifeboat:out")["to"] == ark.url
    await do(ark, "boat_address", url=f"file://{new}"); assert (await boat(ark, "claude", do="look")).ok; r = await boat(ark, "gemma", do="take_out", piece="one"); assert f"it was sent to an earlier one, {ark.url.removesuffix('.git')}" in r.text, r.text
    await boat(ark, "gemma", do="propose", number=hang(ark, "gemma", "Two", {"index.html": "<p>2</p>"})); await through(ark, 2); await boat(ark, "claude", do="look"); seen = ark.lifeboat.tip; await do(ark, "boat_address", url=ark.url); r = await boat(ark, "claude", do="send", commit=seen); assert not r.ok and "Look first at what would go out" in r.text
    await boat(ark, "claude", do="look"); at = outside(ark, "rev-parse", "main"); r = await meanwhile(boat(ark, "claude", do="send", commit=seen), ""); assert not r.ok and "The captain has just changed the address of the Life Boat" in r.text and outside(ark, "rev-parse", "main") == at


async def test_the_address_goes_while_somebody_sends(aboard, monkeypatch):
    """All of it is put together already. Then the way is shut, and nothing goes."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "One", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); h = ark.given.harbour; real = h.take
    async def shut(*a, **k): r = await real(*a, **k); await do(ark, "boat_address", url=""); return r
    monkeypatch.setattr(h, "take", shut); r = await out(ark); assert not r.ok and "The captain has just changed the address of the Life Boat" in r.text and "nothing was sent" in r.text and not ark.store.get("lifeboat:out") and not outside(ark, "for-each-ref")
    monkeypatch.setattr(h, "take", real); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok and lies(ark) == {"projects/one": "out"}


async def test_without_a_card_it_was_out_there_as_well(aboard):
    """The captain has laid a folder in there by hand, and there is no card in it."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); top = ark.paths.lifeboat
    async def lay():
        (top / "stories/lamp").mkdir(parents=True); (top / "stories/lamp/lamp.md").write_text("A lamp is a small moon that somebody can switch on."); git(top, "add", "."); git(top, "commit", "-qm", "A lamp"); await ark.lifeboat.look()
    await lay(); assert (await out(ark)).ok; await ark.lifeboat.take_out("captain", "stories/lamp"); assert (await out(ark)).ok and not lies(ark); await lay(); assert lies(ark) == {"stories/lamp": "new"}
    assert "But an earlier one was out in the world" in await ark.lifeboat.take_out("captain", "stories/lamp"); (top / "stories/other").mkdir(parents=True); (top / "stories/other/a.md").write_text("a"); git(top, "add", "."); git(top, "commit", "-qm", "Another"); await ark.lifeboat.look(); assert "it has never left the ship" in await ark.lifeboat.take_out("captain", "stories/other")
