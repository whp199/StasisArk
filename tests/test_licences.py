"""Under which licence something goes out into the world: that of the ship, unless something else is stated for a piece. A yes is about that as well."""

import base64
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote, unquote

import pytest
from afloat import PNG, aboard, aboard_with, boat, captain, desk, do, git, hang, heard, lies, needed, nods, out, outside, pull, pushes, story, through, told, waits, why  # noqa: F401

from stasisark import customs, lifeboat, web
from stasisark.harbour import NotNow

pytestmark = needed
AGPL, OURS = lifeboat.AGPL, (lifeboat.PACKAGE.parent / "LICENSE").read_text()
STARS, MOON = "Tonight I counted every star that I could see from the garden.", "The moon came up behind the chimney and stayed there until the milk was warm."
HERS = f"stories/a-story/story.md: from your diary: \"{STARS.rstrip('.')}\""
MIT = "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files.\n"
def diary(ark, who, *texts): [ark.store.insert("diary", ts=1.0, who=who, day="2027-01-02", summary="", text=t) for t in texts]
def its(ark, at): return ark.lifeboat.here[at]["license"]
def paper(ark, at, name="README.md"): return (ark.paths.lifeboat / at / name).read_text()
def said(ark, who): rows = ark.store.rows("select yes, substr(what, instr(what, '=') + 1) under from boat_said where who=? and yes is not null and what like '%=%'", who); return {r["under"]: {s["yes"] for s in rows if s["under"] == r["under"]} for r in rows}          # under which licence of which piece she has said something, and what
def card(*makers, **more): return json.dumps({"title": "Two hands", "makers": [{"id": m} for m in makers], **more})


async def by_hand(ark, at, **more):
    """The captain changes a card in there with git, and what the README says about it."""
    f = ark.paths.lifeboat / at / "card.json"; r = f.with_name("README.md"); f.write_text(json.dumps(c := json.loads(f.read_text()) | more)); r.write_text(re.sub(r"(?m)^Licence: .*$", f"Licence: {lifeboat._licensed(c)}.", r.read_text())); git(ark.paths.lifeboat, "commit", "-qam", "By hand"); await ark.lifeboat.look()


async def test_everything_is_under_the_agpl(aboard):
    """The text of it lies in there from the first plank on, so it is out there with the very first sending."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); r = await boat(ark, "gemma", do="propose", number=id); assert f"It goes out under {AGPL}, like everything there for which nothing else is stated." in r.text; await through(ark, 1)
    assert paper(ark, "", "LICENSE") == OURS and "GNU AFFERO GENERAL PUBLIC LICENSE\n                       Version 3" in OURS[:120] and lifeboat.LICENSED in paper(ark, "") and "version 3 or any later version" in lifeboat.LICENSED
    at = "projects/snow-globe"; assert json.loads(paper(ark, at, "card.json"))["license"] == its(ark, at) == AGPL and paper(ark, at).endswith("\n\nLicence: [AGPL-3.0-or-later](../../LICENSE).\n")
    assert f"Everything goes out under {AGPL}, unless its card says something else" in (await boat(ark, "gemma")).text and f"{at}: not out yet" in (await boat(ark, "gemma")).text
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok and outside(ark, "show", "main:LICENSE") == OURS.rstrip("\n"); front = outside(ark, "show", "main:README.md"); assert "- [Snow globe](<projects/snow-globe/>), by Gemma-chan\n" in front and lifeboat.LICENSED in front


async def test_another_one_for_a_piece(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note="Shake it."); r = await boat(ark, "gemma", do="propose", number=id, license="cc by-sa 4.0"); says = f"\"Snow globe\" goes out under CC-BY-SA-4.0, and not under the usual {AGPL}."; assert r.ok and r.text.count(says) == 1 and "like everything there" not in r.text, r.text
    assert says in (await pull(ark, "claude", do="look", number=1)).text and (await do(ark, "pull", id=1))["boat"]["terms"] == [says]; await through(ark, 1); at = "projects/snow-globe"
    link = "[CC-BY-SA-4.0](https://spdx.org/licenses/CC-BY-SA-4.0.html)"; assert json.loads(paper(ark, at, "card.json"))["license"] == its(ark, at) == "CC-BY-SA-4.0" and paper(ark, at).endswith(f"\n\nLicence: {link}.\n") and f"{at}, under CC-BY-SA-4.0: not out yet" in (await boat(ark, "neon")).text
    await do(ark, "boat_address", url=ark.url); assert f"{at}, under CC-BY-SA-4.0: new" in (await boat(ark, "claude", do="look")).text and (await out(ark)).ok and f"- [Snow globe](<{at}/>), by Gemma-chan. Shake it. (licence: {link})\n" in outside(ark, "show", "main:README.md")


@pytest.mark.parametrize("said, known", [(AGPL, AGPL), ("AGPLv3 or later", AGPL), ("agpl 3.0 or later", AGPL), ("The MIT License", "MIT"), ("mit", "MIT"), ("Apache License 2.0", "Apache-2.0"), ("BSD 3-Clause", "BSD-3-Clause"), ("CC BY-SA 4.0", "CC-BY-SA-4.0"), ("cc0 1.0", "CC0-1.0"), ("The Unlicense", "Unlicense"), *((l, l) for l in lifeboat.LICENCES)])
def test_however_she_spells_it(said, known): assert lifeboat._licence(said, {"a.txt": b"a"}, None, {}) == known


@pytest.mark.parametrize("said", ["AGPL", "GPL-3.0", "CC-BY", "BSD", "public domain", "license", "the", "?", "LICENSE", "SEE LICENSE IN LICENSE", "../../LICENSE"])
def test_nobody_guesses(said):
    """Which GPL, and which version? The right names stand in the answer, so the next try is one."""
    with pytest.raises(NotNow, match="knows no licence that is called .* and there is no such file in it. It knows AGPL-3.0-or-later, GPL-3.0-or-later"): lifeboat._licence(said, {"a.txt": b"a"}, None, {})


def test_what_is_called_like_one():
    """A story about somebody's driving licence is none."""
    names = ["LICENSE", "license.md", "Licence", "LICENSE-MIT", "MIT-LICENSE.txt", "UNLICENSE", "COPYING", "copying.txt", "COPYING3", "COPYING-CC0", "LICENSES/MIT.txt"]; assert lifeboat._strange({n: b"x" for n in (*names, "L\u0130CENSE.txt", "sub/LICENSE", "three.LICENSE.txt", "licensed.md", "driving-licence.md", "copying-machine/a.txt", "sub/LICENSES/MIT.txt", "story.md")}) == sorted(names)


async def test_one_that_lies_in_it(aboard):
    """A library brings one along as well, and the ship cannot tell whether it is about all of the piece. So it asks, and nothing has happened yet."""
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden.", "LICENSE.txt": MIT}); ask = lambda title, **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title, **a)
    r = await ask("One"); assert not r.ok and "There is LICENSE.txt in it" in r.text and "(license: LICENSE.txt)" in r.text and f"say license: {AGPL}" in r.text and not ark.store.rows("select * from pulls")
    r = await ask("One", license="license.TXT"); assert r.ok and f"\"One\" goes out under a licence of its own, which lies in it as LICENSE.txt, and not under the usual {AGPL}." in r.text, r.text; await through(ark, 1); assert its(ark, "stories/one") == "SEE LICENSE IN LICENSE.txt" and paper(ark, "stories/one").endswith("\n\nLicence: its own, see [LICENSE.txt](<LICENSE.txt>).\n")
    r = await ask("Two", license=AGPL); assert r.ok and f"There is LICENSE.txt in \"Two\" as well. What counts is its card, and that says {AGPL}." in r.text; await through(ark, 2); assert its(ark, "stories/two") == AGPL and (ark.paths.lifeboat / "stories/two/LICENSE.txt").exists()
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok and "- [One](<stories/one/>), by Qwen (licence: its own, see [LICENSE.txt](<stories/one/LICENSE.txt>))\n- [Two](<stories/two/>), by Qwen\n" in outside(ark, "show", "main:README.md")


async def test_one_that_only_the_captain_knows(aboard):
    """They may write any name on a card in the boat. Then the ship says that name to whoever has to choose, so whoever says it is understood."""
    ark = aboard; ask = lambda license="", **files: (desk(ark, "qwen", {"story.md": "A garden.", **files}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license=license))[1]; await ask(); await through(ark, 1); await by_hand(ark, "stories/one", license="EUPL-1.2")
    r = await ask(LICENSE=MIT); assert "say license: EUPL-1.2, and it stays under what it is under now." in r.text; r = await ask("EUPL-1.2", LICENSE=MIT); assert r.ok, r.text; await through(ark, 2); assert its(ark, "stories/one") == "EUPL-1.2"; assert "knows no licence that is called \"EUPL-1.2\"" in (await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Two", license="EUPL-1.2")).text, "but only there"


async def test_the_file_says_something_else_by_now(aboard):
    """It is called as before. So what the ship offers is what stands in there, and not that everything stays as it was."""
    ark = aboard; ask = lambda text, license="", **files: (desk(ark, "qwen", {"story.md": "A garden.", "LICENSE": text, **files}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license=license))[1]; await ask(MIT, "LICENSE"); await through(ark, 1)
    r = await ask("Do what you like.", COPYING="For gardeners only."); assert not r.ok and "say license: LICENSE, and it goes out under what stands in there now." in r.text, r.text; r = await ask(MIT, COPYING="For gardeners only."); assert "say license: LICENSE, and it stays under what it is under now." in r.text


@pytest.mark.parametrize("name", ["LICENSE", "COPYING", "licence.md"])
async def test_a_copy_of_the_same_one_is_no_question(aboard, name):
    """With other line ends, or with the older addresses in it."""
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden.", name: OURS.replace("https://", "http://").replace("\n", "\r\n")}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One"); assert r.ok and f"It goes out under {AGPL}" in r.text, r.text
    r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Two", license=name); assert r.ok and f"It goes out under {AGPL}" in r.text


@pytest.mark.parametrize("said, files, known", [("LICENSE-MIT", {"LICENSE-MIT": b"For gardeners only."}, "SEE LICENSE IN LICENSE-MIT"), ("SEE LICENSE IN UNLICENSE", {"UNLICENSE": b"For gardeners only."}, "SEE LICENSE IN UNLICENSE"), ("license", {"LICENSE": b"For gardeners only.", "license": b"For sailors only."}, "SEE LICENSE IN license"),
                                                ("Unlicense", {"UNLICENSE": b"This is free and unencumbered software."}, "Unlicense"), ("the mit license", {"LICENSE-MIT": MIT.encode()}, "MIT"), ("SEE LICENSE IN licence", {"Licence": b"For gardeners only."}, "SEE LICENSE IN Licence")])
def test_the_file_that_she_names(said, files, known):
    """What stands in it counts, whatever it is called."""
    assert lifeboat._licence(said, files, None, {}) == known


async def test_its_own_file_is_the_usual_one_by_now(aboard):
    """A story had a licence of its own, and in the next one the same file is the text of the ship's. Then it is no licence of its own any more, also with git."""
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden.", "LICENSE": MIT}); ask = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a); await ask(license="LICENSE"); await through(ark, 1); assert its(ark, "stories/one") == "SEE LICENSE IN LICENSE"
    desk(ark, "qwen", {"story.md": "A garden.", "LICENSE": OURS}); r = await ask(); assert r.ok and f"\"One\" goes out under the usual {AGPL}, and no longer under a licence of its own, which lay in it as LICENSE." in r.text; await through(ark, 2); assert its(ark, "stories/one") == AGPL
    r = await pushes(ark, "qwen", "qwen/b", {"stories/two/card.json": card("qwen", license="SEE LICENSE IN LICENSE"), "stories/two/story.md": "A garden, too.", "stories/two/LICENSE": OURS}, "Two"); assert f"says that its licence lies in LICENSE, and that is the text of {AGPL}, the usual one. So the card says \"license\": \"{AGPL}\"." in r.text, r.text


async def test_the_usual_one_in_a_piece_that_has_another(aboard):
    """It lies there under another licence, and now the text of the ship's comes along. Is that about all of it?"""
    ark = aboard; ask = lambda files, **a: (desk(ark, "qwen", files), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask({"story.md": "A garden."}, license="MIT"); await through(ark, 1)
    r = await ask({"story.md": "A garden.", "LICENSE": OURS}); assert not r.ok and "There is LICENSE in it, and the ship cannot tell" in r.text; r = await ask({"story.md": "A garden.", "LICENSE": OURS}, license="LICENSE"); assert r.ok and f"\"One\" goes out under the usual {AGPL}, and no longer under MIT." in r.text


async def test_what_she_has_said_about_it_once(aboard):
    """She proposes it once more, and what she has said about its licence holds until she says something else. A question that she has answered does not come back either, as long as it is about the same file."""
    ark = aboard; ask = lambda files, **a: (desk(ark, "qwen", files), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; r = await ask({"story.md": "A garden."}, license="CC-BY-NC-ND-4.0"); assert r.ok
    r = await ask({"story.md": "A garden, and a wall."}); assert "\"One\" goes out under CC-BY-NC-ND-4.0, and not under" in r.text; await through(ark, 1); assert its(ark, "stories/one") == "CC-BY-NC-ND-4.0"
    r = await ask({"story.md": "A garden."}, license=AGPL); assert f"goes out under the usual {AGPL}, and no longer under CC-BY-NC-ND-4.0." in r.text; r = await ask({"story.md": "A garden, a wall and a gate."}); assert f"goes out under the usual {AGPL}, and no longer under CC-BY-NC-ND-4.0." in r.text, "her own request says it later than the boat does"
    assert not (await ask({"story.md": "A garden.", "LICENSE": MIT})).ok; r = await ask({"story.md": "A garden.", "LICENSE": MIT}, license="LICENSE"); assert "a licence of its own, which lies in it as LICENSE, and no longer under CC-BY-NC-ND-4.0." in r.text
    desk(ark, "qwen", {"story.md": "Another garden."}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Two"); assert f"It goes out under {AGPL}" in r.text, "that is another piece"
    r = await ask({"story.md": "A garden, a wall and a gate.", "LICENSE": MIT}); assert r.ok and "a licence of its own, which lies in it as LICENSE" in r.text; r = await ask({"story.md": "A garden.", "LICENSE": MIT, "COPYING": "Only on Sundays."}); assert not r.ok and "There is COPYING in it, and the ship cannot tell" in r.text
    assert (await ask({"story.md": "A garden.", "LICENSE": MIT}, license=AGPL)).ok; r = await ask({"story.md": "A garden with a gate.", "LICENSE": MIT}); assert r.ok and f"There is LICENSE in \"One\" as well. What counts is its card, and that says {AGPL}." in r.text, "it is only about something in there, and that she has said"


async def test_without_a_word_about_it(aboard):
    """She has written something that the ship does not understand. If the piece has a licence already, she hears how it stays."""
    ark = aboard; ask = lambda **a: (desk(ark, "qwen", {"story.md": "A garden."}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; r = await ask(license="same as before"); assert not r.ok and "If you say none" not in r.text; await ask(license="MIT")
    r = await ask(license="same as before"); assert not r.ok and r.text.endswith("then the name of that file says it. If you say none, it stays under MIT.")


@pytest.mark.parametrize("said_, is_", [("./LICENSE", "LICENSE"), ("~/it/LICENSE", "LICENSE"), ("~/it/three/licence.md", "three/LICENCE.md"), ("three/LICENSE", ""), ("~/that/LICENSE", "")])
async def test_the_file_with_its_path(aboard, said_, is_):
    """She has said just before where all of it lies, so she says it like that about the file as well."""
    desk(aboard, "qwen", {"story.md": "A garden.", "LICENSE": "Read it aloud.", "three/LICENCE.md": MIT}); r = await boat(aboard, "qwen", do="propose", path="~/it", kind="story", title="One", license=said_)
    assert (f"which lies in it as {is_}, and" in r.text) if is_ else not r.ok and "there is no such file in it" in r.text, r.text


@pytest.mark.parametrize("name, text", [("package.json", '{"name": "tides", "license": "MIT"}'), ("pyproject.toml", '[project]\nname = "tides"\nlicense = { text = "MIT" }\n'), ("Cargo.toml", '[package]\nlicense = "MIT"\n')])
async def test_a_program_says_another_one_itself(aboard, name, text):
    """Some tools write such a line by themselves, so she may never have read it. Whoever finds both out there should not have to guess, and she hears of it in time."""
    ark = aboard; ask = lambda **a: (desk(ark, "qwen", {"tides.js": "print('tide')", name: text}), boat(ark, "qwen", do="propose", path="~/it", kind="project", title="Tides", **a))[1]; says = f"{name} in \"Tides\" says \"MIT\" about the licence. What counts is its card, and that says {AGPL}."
    assert says in (await ask()).text and says in (await pull(ark, "claude", do="look", number=1)).text; assert "about the licence. What counts" not in (await ask(license="MIT")).text; await ask(license=AGPL); await through(ark, 1); assert its(ark, "projects/tides") == AGPL


async def test_nobody_begins_with_the_licence(aboard):
    ark = aboard; desk(ark, "qwen", {"LICENSE": "Read it aloud.", "poems/one.md": "One.", "poems/two.md": "Two."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Poems", license="LICENSE"); await through(ark, 1); assert "It begins with" not in paper(ark, "stories/poems")
    desk(ark, "qwen", {"LICENSE": "Read it aloud.", "poem.md": "One."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A poem", license="LICENSE"); await through(ark, 2); assert "It begins with [poem.md](<poem.md>)." in paper(ark, "stories/a-poem")


def test_most_texts_are_not_even_read(monkeypatch):
    """A program can bring hundreds of libraries along, each with its own licence, and nobody aboard gets an answer while the ship compares them."""
    assert lifeboat._is_agpl(OURS.encode()) and lifeboat._is_agpl(OURS.replace("https:", "http:").replace("\n", "\r\n").encode()); monkeypatch.setattr(lifeboat, "WORD", None); assert not lifeboat._is_agpl(MIT.encode()) and not lifeboat._is_agpl(OURS.encode() * 2)


@pytest.mark.parametrize("name", ["package.json", "NOTICE.md", "OFL.txt", "three.js.LICENSE.txt", "vendor/LICENSE", "my licence to sail.md"])
async def test_what_is_no_licence_of_a_piece(aboard, name):
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden.", name: MIT}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One"); assert r.ok and f"It goes out under {AGPL}" in r.text, r.text


async def test_a_newer_one_keeps_it(aboard):
    """What was stated for a piece is stated for the next one of it, too, until somebody says something else or there is another licence in it."""
    ark = aboard; n = 0
    async def one(text, title="One", **a):
        nonlocal n; files = {k: a.pop(k) for k in [*a] if k != "license"}; desk(ark, "qwen", {"story.md": text, **{k.replace("_", "."): d for k, d in files.items()}}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title, **a)
        if r.ok: n += 1; await through(ark, n)
        return r
    await one("A", license="MIT"); await one("B"); assert its(ark, "stories/one") == "MIT" and paper(ark, "stories/one", "story.md") == "B"; await one("C", license=AGPL); await one("D"); assert its(ark, "stories/one") == AGPL
    await one("E", LICENSE=OURS); assert "cannot tell" in (await one("E", LICENSE=MIT)).text, "it is called like the one from before, and says something else"; await one("E", LICENSE=MIT, license=AGPL); await one("F", LICENSE=MIT); assert its(ark, "stories/one") == AGPL and paper(ark, "stories/one", "story.md") == "F", "she has said once what that file is about"
    await one("G", LICENSE=MIT, license="LICENSE"); await one("H", LICENSE=MIT); assert its(ark, "stories/one") == "SEE LICENSE IN LICENSE" and paper(ark, "stories/one", "story.md") == "H"; await one("I"); assert its(ark, "stories/one") == AGPL and not (ark.paths.lifeboat / "stories/one/LICENSE").exists(), "without the file it says nothing any more"
    await one("J", LICENSE=MIT, license="LICENSE"); r = await one("K", LICENSE=MIT, COPYING_md="Do what you like."); assert "cannot tell" in r.text and "say so (license: COPYING.md)" in r.text and "say license: LICENSE, and it stays under what it is under now." in r.text
    await one("L", license="CC0-1.0"); assert "say license: CC0-1.0, and it stays under what it is under now." in (await one("M", LICENSE=MIT)).text


async def test_a_readme_that_she_brings_along(aboard):
    """She has it from the boat, from a time when another licence held. The line about that is the ship's, so the ship writes it anew, and touches nothing else."""
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden."}); ask = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a); await ask(license="CC0-1.0"); await through(ark, 1); page = paper(ark, "stories/one").replace("made aboard the StasisArk.", "made aboard the StasisArk.\n\nIt took three evenings.\r")
    desk(ark, "qwen", {"story.md": "A garden, and a wall.", "README.md": page}); r = await ask(license=AGPL); assert r.ok, r.text; await through(ark, 2); assert paper(ark, "stories/one") == page.replace("[CC0-1.0](https://spdx.org/licenses/CC0-1.0.html)", f"[{AGPL}](../../LICENSE)").replace("\r", "") and "three evenings" in page


async def test_a_readme_of_her_own(aboard):
    """There is no such line in it, so the ship puts one under it. And if it names a licence itself, she hears that this is not the one that counts, and so does whoever takes it in."""
    ark = aboard; says = "README.md in \"One\" says something about a licence itself. What counts is its card, and that says "; ask = lambda page, name="README.md", **a: (desk(ark, "qwen", {"story.md": f"A garden. {page}", name: page}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]
    r = await ask("# One\n\nA garden.\n\n\n"); assert "says something" not in r.text; await through(ark, 1); assert paper(ark, "stories/one") == f"# One\n\nA garden.\n\nLicence: [{AGPL}](../../LICENSE).\n"
    r = await ask("# One\r\n\r\n## License\r\n\r\nISC\r\n", name="readme.md"); assert f"{says}{AGPL}." in r.text and f"{says}{AGPL}." in (await pull(ark, "claude", do="look", number=2)).text; await through(ark, 2); assert paper(ark, "stories/one") == f"# One\n\n## License\n\nISC\n\nLicence: [{AGPL}](../../LICENSE).\n" and sorted(p.name for p in (ark.paths.lifeboat / "stories/one").iterdir()) == ["README.md", "card.json", "story.md"]
    r = await ask("# One\n\nLicensed under CC BY-SA 4.0.", license="CC-BY-SA-4.0"); assert "says something" not in r.text and "goes out under CC-BY-SA-4.0" in r.text; await through(ark, 3); r = await ask("# One\n\nLicensed under CC BY-SA 4.0.", license="CC-BY-4.0"); assert f"{says}CC-BY-4.0." in r.text


@pytest.mark.parametrize("page, says", [("## Licence\n\nTake it.", True), ("Licensed under the MIT license", True), ("License: ISC", True), ("released under the GNU General Public License", True), ("This is in the public domain.", True), ("All rights reserved.", True), ("Creative Commons, whatever that is", True), ("a CC BY licence", True), ("She has lost her driving licence in the garden.", False), ("The gate was licensed to nobody.", False), ("# One\n\nA garden.", False)])
def test_a_page_that_speaks_of_one(page, says): assert bool(lifeboat.SPEAKS.search(page)) == says


@pytest.mark.parametrize("license, page, names", [(AGPL, "the AGPL, version 3", True), (AGPL, "the GPL", False), ("GPL-3.0-or-later", "the AGPL", False), ("CC-BY-4.0", "cc by 4.0", True), ("CC-BY-4.0", "CC BY-NC 4.0", False), ("CC-BY-NC-SA-4.0", "CC BY-NC-SA", True), ("CC-BY-NC-4.0", "CC-BY-NC-SA", False), ("BSD-3-Clause", "a BSD licence", True), ("MIT", "MIT", True), ("MIT", "the permit", False), ("MIT", "ISC", False), ("SEE LICENSE IN terms (1).txt", "see terms (1).txt", True), ("SEE LICENSE IN terms.txt", "see termsXtxt", False)])
def test_a_page_that_names_the_right_one(license, page, names): assert lifeboat._says({"license": license}, page) == names


# ---- a yes is about that as well -------------------------------------------------------------------
async def test_a_yes_is_about_the_licence(aboard):
    """A line of Gemma's stands in a story of Qwen's. That it goes out like everything else she has said yes to, and to nothing beyond that."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); ark.seats["gemma"].news.clear()
    r = await story(ark, "qwen", STARS); assert "nothing in it that does not lie in the Life Boat already" in r.text; desk(ark, "qwen", {"story.md": STARS}); again = lambda license: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=license)
    r = await again("CC0-1.0"); mine = f"\"A story\" goes out under CC0-1.0, with what is yours in it, and not under the usual {AGPL}. A no is only about that."; assert waits(ark, 2) == {"gemma"} and "without a yes from Gemma-chan" in r.text and why(ark, "gemma", 2) == f"{mine} {HERS}" and mine in heard(ark, "gemma") and "yours in it" not in r.text, "not one letter of hers has changed"
    await pull(ark, "claude", do="look", number=2); assert "waits for a yes" in (await pull(ark, "claude", do="take", number=2)).text; await nods(ark, "gemma", 2); await through(ark, 2); assert its(ark, "stories/a-story") == "CC0-1.0" and said(ark, "gemma") == {"CC0-1.0 stories/a-story": {1}} == said(ark, "qwen")
    await story(ark, "qwen", f"{STARS} And one more."); assert waits(ark, 3) == {"gemma"} and why(ark, "gemma", 3).startswith("\"A story\" goes out under CC0-1.0, with what is yours in it"), "a newer one is another file, and the question says once more under what it goes out"; await nods(ark, "gemma", 3); await through(ark, 3); assert its(ark, "stories/a-story") == "CC0-1.0"
    desk(ark, "qwen", {"story.md": f"{STARS} And one more."}); await again("MIT"); assert waits(ark, 4) == {"gemma"}; await pull(ark, "qwen", do="withdraw", number=4); await again(AGPL); assert waits(ark, 5) == {"gemma"} and f"\"A story\" goes out under the usual {AGPL}, with what is yours in it, and no longer under CC0-1.0. A no is only about that." in why(ark, "gemma", 5), "to this one she has said yes only under the other"
    await pull(ark, "qwen", do="withdraw", number=5); desk(ark, "qwen", {"story.md": STARS}); await again(AGPL); assert not waits(ark, 6), "but to the first one under this"


@pytest.mark.parametrize("first, then", [(AGPL, "CC0-1.0"), ("CC0-1.0", AGPL)])
async def test_a_yes_that_she_has_not_given(aboard, first, then):
    """She has something of her own waiting to go into a piece, and in the meantime the captain writes another licence on its card. By proposing it she has said nothing about that one."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=first); await nods(ark, "gemma"); await through(ark, 1); at = "stories/a-story"; await pushes(ark, "gemma", "gemma/moon", {f"{at}/moon.md": MOON}, "The moon"); assert waits(ark, 2) == {"qwen"}; await nods(ark, "qwen", 2); await do(ark, "boat_address", url=ark.url)
    await by_hand(ark, at, license=then); assert waits(ark, 2) == {"gemma", "qwen"}; r = await out(ark); assert not r.ok and "waits for a yes from Qwen and Gemma-chan" in r.text and all((f"goes out under {then}, with what is yours in it" in r["why"]) == (then != AGPL) and "CC0-1.0" not in r["why"].replace(f"goes out under {then}", "") for w in ("gemma", "qwen") for r in ark.lifeboat.asked(w)), "and what everybody reads in every question is so"
    git(ark.paths.lifeboat, "revert", "--no-edit", "HEAD"); await ark.lifeboat.look(); assert not waits(ark, 2) and (await out(ark)).ok, "and with the one from before all is as it was"


async def test_the_same_page_in_two_pieces(aboard):
    """She has said yes to it in one of them, and to another licence for what lies in the other. That it may lie there as well she has not said."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); ask = lambda who, title, files, **a: (desk(ark, who, files), boat(ark, who, do="propose", path="~/it", kind="story", title=title, **a))[1]
    await ask("qwen", "One", {"story.md": STARS}, license="MIT"); await nods(ark, "gemma"); await through(ark, 1); await ask("neon", "Two", {"moon.md": MOON}); await nods(ark, "gemma", 2); await through(ark, 2)
    await ask("qwen", "One", {"story.md": STARS, "moon.md": MOON}); assert waits(ark, 3) == {"gemma", "neon"} and "\"One\" goes out under MIT, with what is yours in it" in why(ark, "gemma", 3) and "stories/one/moon.md" in why(ark, "gemma", 3) and "story.md" not in why(ark, "gemma", 3)


async def test_what_waits_while_the_licence_changes(aboard):
    """She has said yes to a second page while the piece was under the usual one. By the time that somebody takes it in, it is under another."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); at = "stories/a-story"; await pushes(ark, "qwen", "qwen/moon", {f"{at}/moon.md": MOON}, "The moon"); await nods(ark, "gemma", 2); assert not waits(ark, 2)
    desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="CC0-1.0"); await nods(ark, "gemma", 3); await through(ark, 3); await pull(ark, "claude", do="look", number=2); r = await pull(ark, "claude", do="take", number=2); assert not r.ok and waits(ark, 2) == {"gemma", "qwen"} and "goes out under CC0-1.0" in why(ark, "gemma", 2) and "moon.md" in why(ark, "gemma", 2)


@pytest.mark.parametrize("how", ["a project", "a photograph", "a slip", "a library", "a disk"])
async def test_whoever_was_asked_is_asked_again(aboard, tmp_path, how):
    """Not one letter changes, only the licence. Whomever the ship had found in it when it came in it finds again, whatever way that was: one belongs to the project, one is on a photograph that is packed into a page, her words stand on a slip without a name as well, the file calls itself free, or it was compared while a disk was away."""
    ark = aboard; st, at = ark.store, tmp_path / "drawer"; page = f"<p>{STARS}</p>"; more = {}
    if how == "a project": p = st.insert("projects", slug="clock", title="A clock", about="", owner="qwen", status="open", created=1.0, updated=1.0); st.insert("members", project=p, who="gemma"); page, more = "<p>tick</p>", {"project": p}
    elif how == "a photograph": photo = b"\xff\xd8\xff\xe0" + bytes(range(200)) * 5; ark.lifeboat.photographed(photo, st.row("select * from photos where id=?", st.insert("photos", ts=5.0, by_whom="gemma", room="lounge", caption="", who=json.dumps([{"id": "gemma"}])))); page = f"<img src=\"data:image/jpeg;base64,{base64.b64encode(photo).decode()}\">"
    elif how == "a slip": st.insert("events", ts=2.0, type="say", who="gemma", room="lounge", data=json.dumps({"text": STARS})); st.insert("slips", ts=9.0, who=None, text=STARS)
    else: diary(ark, "gemma", STARS); page = f"<!-- The font is under the SIL Open Font License. -->\n{page}" if how == "a library" else page; how == "a disk" and st.set("lifeboat:away", {str(at): 0.0})
    id = hang(ark, "qwen", "Clock", {"index.html": page}, **more); await boat(ark, "qwen", do="propose", number=id); assert waits(ark) == {"gemma"}; first = why(ark, "gemma"); await nods(ark, "gemma"); await through(ark, 1); at.mkdir()
    await boat(ark, "qwen", do="propose", number=id, license="CC0-1.0"); assert waits(ark, 2) == {"gemma"} and why(ark, "gemma", 2) == f"\"Clock\" goes out under CC0-1.0, with what is yours in it, and not under the usual {AGPL}. A no is only about that. {first}"


async def test_a_folder_that_somebody_else_has_now(aboard):
    """What was said about the one that wanted to go there before is not about this one."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); ask = lambda who, text, **a: (desk(ark, who, {"story.md": text}), boat(ark, who, do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask("qwen", STARS, license="CC0-1.0"); await nods(ark, "gemma"); await pull(ark, "qwen", do="withdraw", number=1)
    await ask("neon", MOON); await nods(ark, "gemma", 2); await through(ark, 2); await ask("neon", MOON, license="CC0-1.0"); assert waits(ark, 3) == {"gemma"}


async def test_what_she_has_taken_out(aboard):
    """A yes from before does not bring it back, under whichever licence it was."""
    ark = aboard; ask = lambda who, other, **a: (desk(ark, who, {"story.md": "A garden."}), boat(ark, who, do="propose", path="~/it", kind="story", title="One", with_whom=[ark.name_of(other)], **a))[1]
    for n, l in enumerate(("MIT", "CC0-1.0"), 1): await ask("qwen", "gemma", license=l); await nods(ark, "gemma", n); await through(ark, n)
    assert said(ark, "gemma") == {"MIT stories/one": {1}, "CC0-1.0 stories/one": {1}}; await boat(ark, "gemma", do="take_out", piece="One"); assert not said(ark, "gemma"); await ask("gemma", "qwen"); await nods(ark, "qwen", 3); await through(ark, 3); await ask("qwen", "gemma", license="MIT"); assert waits(ark, 4) == {"gemma"}


async def test_what_lay_in_two_places(aboard):
    """She has said yes to her picture in a story of Neon's, which Neon has taken back. Then she takes her own piece with the same picture out, and now she is asked again wherever it is."""
    ark = aboard; big = PNG * 2; id = hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": big}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); desk(ark, "neon", {"story.md": "A garden.", "frog.png": big}); ask = lambda: boat(ark, "neon", do="propose", path="~/it", kind="story", title="Two", license="MIT")
    await ask(); await nods(ark, "gemma", 2); await pull(ark, "neon", do="withdraw", number=2); await boat(ark, "gemma", do="take_out", piece="Frog"); await ask(); assert waits(ark, 3) == {"gemma"}


async def test_a_yes_is_kept_when_a_request_goes(aboard):
    """Qwen has proposed the same twice. One of them lies in the boat by now, and the other she takes back. What lies there is still there with her yes."""
    ark = aboard; ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask("A garden.", license="MIT"); await through(ark, 1); await ask("A garden, and a wall."); await pushes(ark, "qwen", "qwen/b", {"stories/one/story.md": "A garden, and a wall."}, "The same"); await through(ark, 3)
    await pull(ark, "qwen", do="withdraw", number=2); await do(ark, "boat_address", url=ark.url); r = await out(ark); assert r.ok, r.text


async def test_a_question_that_is_not_tidied_away(aboard):
    """The captain has written another licence on a card, and whoever has something in it was asked. Something else that comes in changes nothing about that."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); await by_hand(ark, "stories/a-story", license="CC0-1.0"); await boat(ark, "claude", do="look"); was = ark.lifeboat.asked("gemma"); assert was
    await aboard_with(ark, "Snow globe", who="neon"); await ark.lifeboat.look(); assert ark.lifeboat.asked("gemma") == was


async def test_a_slip_that_came_later(aboard, tmp_path):
    """Somebody liked a line of the captain's so much that it stands on a slip without a name. That takes nothing away from the captain, whose piece lies there already."""
    ark = aboard; at = tmp_path / "drawer"; ark.store.set("lifeboat:away", {str(at): 0.0}); id = hang(ark, "captain", "Clock", {"index.html": f"<p>{STARS}</p>"}); await do(ark, "boat_propose", work=id); await through(ark, 1); ark.store.insert("slips", ts=9.0, who=None, text=STARS); at.mkdir()
    r = await do(ark, "boat_propose", work=id, license="MIT"); assert "without a name" not in " ".join(r["said"]) and not waits(ark, 2); await through(ark, 2); assert its(ark, "projects/clock") == "MIT"


async def test_it_is_told_once(aboard):
    """Whoever is asked reads it in the question, and not in the next line again."""
    ark = aboard; diary(ark, "gemma", STARS); desk(ark, "qwen", {"story.md": STARS}); ask = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", **a); await ask(license="MIT"); look = lambda id: [pull(ark, w, do="look", number=id) for w in ("gemma", "neon")]; assert [(await r).text.count("goes out under MIT") for r in look(1)] == [1, 1]
    await pull(ark, "qwen", do="withdraw", number=1); await ask(license=AGPL); assert [(await r).text.count(lifeboat.USUAL) for r in look(2)] == [0, 1], "she reads which one it is in what the ship asks her"


async def test_the_licence_comes_first(aboard):
    """Of many reasons only some stand in her news, and this one has to be among them."""
    ark = aboard; some = [f"{w} {STARS} And then the {w} lamp went out." for w in "red green blue white black yellow brown grey pink purple".split()]; diary(ark, "gemma", *some); desk(ark, "qwen", {f"{n}.md": t for n, t in enumerate(some)}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Lamps", license="MIT")
    assert "That needs your yes: \"Lamps\" goes out under MIT, with what is yours in it" in heard(ark, "gemma") and "And 3 more; `lifeboat` alone shows all of them." in heard(ark, "gemma")


async def test_a_no_to_something_beside_the_pieces(aboard):
    """She has said yes to it in a story that goes out under another licence. Then the captain lays the same down where no card says anything about it, and she would rather not."""
    ark = aboard; diary(ark, "gemma", STARS); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url)
    (ark.paths.lifeboat / "notes.md").write_text(STARS); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "Notes"); await ark.lifeboat.look(); await boat(ark, "claude", do="look"); r = await boat(ark, "gemma", do="no", number=0); assert r.ok and "notes.md does not go out like this." in r.text, r.text
    r = await boat(ark, "claude", do="look"); assert r.ok and "Somebody to whom something in notes.md belongs would like it to stay aboard." in r.text and "MIT" not in r.text.partition("notes.md belongs")[2], r.text; assert not (await out(ark)).ok


async def test_what_she_has_replaced(aboard):
    """She has proposed a story, and then something else in its place that cannot go out like that. The first one she does not propose any more, so whoever brings it needs a yes of hers."""
    ark = aboard; diary(ark, "qwen", STARS); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One"); assert not waits(ark, 1)
    r = await pushes(ark, "qwen", "qwen/stories/one", {"stories/one/card.json": card("qwen", license="SEE LICENSE IN LICENSE"), "stories/one/story.md": MOON}, "Another one"); assert "It cannot go out as it is" in r.text, r.text
    desk(ark, "neon", {"story.md": STARS}); await boat(ark, "neon", do="propose", path="~/it", kind="story", title="Two"); assert waits(ark, 2) == {"qwen"}


async def test_somebody_is_faster(aboard, monkeypatch):
    """While the ship looks at all of a piece again, somebody takes something in. Then it would compare one half with the other."""
    ark = aboard; h = ark.given.harbour; await story(ark, "qwen", "A garden."); await through(ark, 1); desk(ark, "qwen", {"story.md": "A garden."}); real = h.cargo
    async def later(*a, only=(), **k): return await real(*a, only=only, **k) | ({"base": "0" * 40} if only else {})
    monkeypatch.setattr(h, "cargo", later); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); assert not r.ok and "Something was just taken in. Try again in a moment." in r.text


async def test_every_question_names_it(aboard):
    """She can read it in the news, on her page when she wakes up, in the boat and beside the request, and wherever that is, she may say yes right there. Also where the ship tells her what she has said yes to too early."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); r = await boat(ark, "gemma", do="yes", number=1); assert not r.ok and "you have not seen it yet" in r.text and f"Out there {lifeboat.EVERYBODY}." in r.text; says = f"everybody may read it, and use it, change it and pass it on as its licence allows: {AGPL} if nothing else stands here"
    for where in (heard(ark, "gemma"), ark.lifeboat.for_her(ark.seats["gemma"]), (await boat(ark, "gemma")).text, (await pull(ark, "gemma", do="look", number=1)).text): assert says in where, where
    assert says not in (await pull(ark, "neon", do="look", number=1)).text and "{" not in ark.lifeboat.for_her(ark.seats["gemma"])


async def test_what_silence_means(aboard):
    """Something new stays aboard then. But what lies there already goes out under the licence from before, whatever she says to another one."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS)
    async def says(id, words):
        for where in (heard(ark, "gemma"), ark.lifeboat.for_her(ark.seats["gemma"]), (await boat(ark, "gemma")).text, (await pull(ark, "gemma", do="look", number=id)).text): assert f"f you say nothing, {words}" in where, where
    await says(1, "it stays aboard"); await nods(ark, "gemma"); await through(ark, 1); ark.seats["gemma"].news.clear(); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); await says(2, "everything stays as it is")


async def test_the_captain_reads_what_a_no_is_about(aboard):
    """The page has other words for that, and says nothing twice."""
    ark = aboard; id = hang(ark, "captain", "Clock", {"index.html": "<p>now</p>"}); await boat(ark, "qwen", do="propose", number=id); assert [a["mere"] for a in web.state(ark)["boat"]["asks"]] == [False]; await captain(ark); await through(ark, 1)
    await boat(ark, "qwen", do="propose", number=id, license="MIT"); b = (await do(ark, "pull", id=2))["boat"]; assert [a["mere"] for a in web.state(ark)["boat"]["asks"]] == [True] and b["mere"] and "A no is only about that." in b["asks"][0] and not b["terms"] and ark.lifeboat.about(ark.given.pull_row(2), "neon")["terms"] == [f"\"Clock\" goes out under MIT, and not under the usual {AGPL}."]
    assert "It does not go out under that licence." in await captain(ark, False, 2); await by_hand(ark, "projects/clock", license="CC0-1.0"); await do(ark, "boat_address", url=ark.url); await do(ark, "boat_look"); assert [(a["id"], a["mere"]) for a in web.state(ark)["boat"]["asks"]] == [(0, True)]


async def test_a_question_that_is_less_than_she_has_read(aboard):
    """What is new in the piece is taken out of the request again. It is still the same question, but now it is about nothing but the licence."""
    ark = aboard; id = hang(ark, "captain", "Clock", {"index.html": "<p>now</p>"}); await boat(ark, "qwen", do="propose", number=id); await captain(ark); await through(ark, 1); (new := ark.paths.works / str(id) / "hands.html").write_text("<p>There are none, and nobody has missed them so far.</p>")
    ask = lambda: boat(ark, "qwen", do="propose", number=id, license="MIT"); asks = lambda: [(a["ts"], a["mere"]) for a in web.state(ark)["boat"]["asks"]]; await ask(); [(ts, mere)] = asks(); assert mere == 2 and lifeboat.NO_IS[2] in why(ark, "captain", 2); new.unlink(); await ask(); assert asks() == [(ts, 1)] and "A no is only about that." in why(ark, "captain", 2)


async def test_what_cannot_go_out_has_no_licence(aboard):
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden."}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Garden", license="MIT"); assert r.ok; about = lambda: ark.lifeboat.about(ark.given.pull_row(1), "neon"); assert about()["terms"]
    await pushes(ark, "qwen", "qwen/stories/garden", {"stories/garden/HEAD": "ref: refs/heads/main\n"}); assert "needs another name" in about()["never"][0] and not about()["terms"]


async def test_a_library_does_not_make_it_more(aboard):
    """She has said yes to her page, and the newer one is made with a library. A no would not be about that, so it is only about the licence, and she reads that."""
    ark = aboard; id = hang(ark, "gemma", "Bee", {"index.html": "<p>bee</p>"}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); (ark.paths.works / str(id) / "three.js").write_text("/**\n * @license\n * SPDX-License-Identifier: MIT\n */\n" + "".join(f"export function part{i}(a, b) {{ return a.scale({i}).add(b).normalize(); }}\n" for i in range(90)))
    await boat(ark, "qwen", do="propose", number=id, license="CC0-1.0"); assert why(ark, "gemma", 2).endswith("A no is only about that. \"Bee\" is yours, or partly yours."), why(ark, "gemma", 2); r = await boat(ark, "gemma", do="no", number=2); assert "It does not go out under that licence" in r.text, r.text


async def test_a_no_to_the_licence_from_before(aboard):
    """Somebody opens the request again, or the ship looks at it once more. Whoever hears why it does not go in hears what that no was about."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); assert (await boat(ark, "gemma", do="no", number=2)).ok
    with pytest.raises(NotNow, match="Somebody to whom something in it belongs would rather not have it go out under that licence, and has said so before"): await do(ark, "pull_do", id=2, do="reopen")
    desk(ark, "gemma", {"story.md": STARS}); await boat(ark, "gemma", do="propose", path="~/it", kind="story", title="Mine", license="CC0-1.0"); key, = [r["what"] for r in ark.store.rows("select what from boat_said where who='gemma' and yes=1 and what like '%=CC0-1.0 stories/mine'") if r["what"].startswith(lifeboat.git_name(STARS.encode()))]
    ark.lifeboat._note("gemma", {key}, False); await ark.lifeboat.weighed(3, aside=True); assert ark.given.pull_row(3)["state"] == "withdrawn" and "Your pull request 3, \"Mine\" (LIFEBOAT), is withdrawn, because you would rather not have it go out under that licence." in heard(ark, "gemma")
    desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="0BSD"); await nods(ark, "gemma", 4); key, = [r["what"] for r in ark.store.rows("select what from boat_said where who='gemma' and yes=1 and what like '%=0BSD stories/a-story'")]
    await pull(ark, "claude", do="look", number=4); ark.lifeboat._note("gemma", {key}, False); r = await pull(ark, "claude", do="take", number=4); assert not r.ok and "Somebody to whom something in it belongs would rather not have it go out under that licence, and has said so before." in r.text, r.text


async def test_a_no_to_the_licence(aboard):
    """It is about that, and not about what lies there with a yes of hers. So the boat can go out as before."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); desk(ark, "qwen", {"story.md": STARS}); again = lambda license: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=license); await again("CC0-1.0")
    r = await boat(ark, "gemma", do="no", number=2, text="Not without my name."); assert r.ok and "It does not go out under that licence" in r.text and "Gemma-chan would rather not have \"A story\" go out under CC0-1.0, so it does not go into the Life Boat like this." in heard(ark, "qwen") and "Not without my name." in heard(ark, "qwen"); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok and lies(ark) == {"stories/a-story": "out"} and its(ark, "stories/a-story") == AGPL
    r = await again("CC0-1.0"); assert "Gemma-chan would rather not have it go out under that licence, and has said so before. Nobody asks twice." in r.text; await again("CC-BY-SA-4.0"); assert waits(ark, 3) == {"gemma"}, "another licence is another question"; await nods(ark, "gemma", 3); await through(ark, 3); assert (await out(ark)).ok


async def test_a_no_to_the_licence_of_one_of_two(aboard):
    """In the same request lies something else of hers, and to that she has said yes. The question says that a no is only about the licence, so her yes to the other one stays."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); one, two = "stories/a-story", "stories/two"; c = json.loads(paper(ark, one, "card.json")); two_ = {f"{two}/story.md": MOON, f"{two}/card.json": json.dumps(c | {"title": "Two"}), f"{two}/README.md": paper(ark, one).replace("A story", "Two")}
    await pushes(ark, "qwen", "qwen/both", two_, "Both"); assert waits(ark, 2) == {"gemma"}; await nods(ark, "gemma", 2); assert not waits(ark, 2)
    await pushes(ark, "qwen", "qwen/both", {f"{one}/card.json": json.dumps(c | {"license": "MIT"}), f"{one}/README.md": paper(ark, one).replace(f"[{AGPL}](../../LICENSE)", "[MIT](https://spdx.org/licenses/MIT.html)")}); assert waits(ark, 2) == {"gemma"} and "A no is only about that." in why(ark, "gemma", 2) and "Two" not in why(ark, "gemma", 2), why(ark, "gemma", 2)
    r = await boat(ark, "gemma", do="no", number=2); assert "It does not go out under that licence." in r.text, r.text; await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    r = await pushes(ark, "qwen", "qwen/two", two_, "Two"); assert not waits(ark, 3) and "has said so before" not in r.text, r.text; await through(ark, 3); assert (await out(ark)).ok


@pytest.mark.parametrize("first, then", [("MIT", AGPL), (AGPL, "MIT"), ("MIT", "CC0-1.0")])
async def test_a_no_to_all_of_it(aboard, first, then):
    """She would rather keep her picture aboard. Another licence does not make that another picture, and nobody asks her once more, whatever the piece is called by then."""
    ark = aboard; hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG}); ask = lambda title, license: (desk(ark, "qwen", {"story.md": "A garden.", "frog.png": PNG}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title, license=license))[1]; await ask("One", first); assert waits(ark, 1) == {"gemma"}
    r = await boat(ark, "gemma", do="no", number=1); assert "It stays aboard." in r.text and "licence" not in r.text; [s.news.clear() for s in ark.seats.values()]
    for title in ("One", "Two"): r = await ask(title, then); assert "Gemma-chan would like it to stay aboard, or something in it, and has said so before." in r.text and "frog" not in heard(ark, "gemma"), r.text


async def test_a_no_to_the_licence_leaves_her_note_alone(aboard):
    """What she has written under her piece stands on the card and in the README, and with another licence both are other files. Her no is about the licence all the same, and not about those words."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note=STARS); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert waits(ark, 2) == {"gemma"} and "A no is only about that." in why(ark, "gemma", 2)
    r = await boat(ark, "gemma", do="no", number=2); assert "It does not go out under that licence" in r.text; r = await boat(ark, "qwen", do="propose", number=id, about="It snows upwards."); assert r.ok and waits(ark, 3) == {"gemma"} and "has said so before" not in r.text, r.text


async def test_a_no_to_a_newer_one(aboard):
    """What lies there goes out as she has allowed it, and she hears that and how she can take it back. And if she thinks again, the newer one can go in."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask(STARS, license="MIT"); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url)
    await ask(f"{STARS} {MOON}"); assert waits(ark, 2) == {"gemma"} and "A no is about all of it that is yours, whatever the licence." in why(ark, "gemma", 2); await pull(ark, "gemma", do="look", number=2); r = await boat(ark, "gemma", do="no", number=2); assert r.text == "It stays aboard. Only whoever has proposed it hears of that, and nobody asks you about it again. But you have said yes to the same words in \"One\", which lies in the Life Boat, and that stays so until you say no there as well (`lifeboat`, do: no, number: 1)."; assert (await out(ark)).ok
    await ask(STARS, license="CC0-1.0"); assert waits(ark, 3) == {"gemma"} and "A no is only about that." in why(ark, "gemma", 3), "to that very story she has said yes, only not under this"; await pull(ark, "qwen", do="withdraw", number=3)
    r = await boat(ark, "gemma", do="yes", number=2); assert "If somebody proposes it once more, your yes counts." in r.text, r.text; await ask(f"{STARS} {MOON}"); assert not waits(ark, 4); await through(ark, 4); assert (await out(ark)).ok; await ask(f"{STARS} {MOON} The end."); assert waits(ark, 5) == {"gemma"}, "and that no is over"


@pytest.mark.parametrize("pieces", [1, 2])
async def test_a_no_to_more_than_the_licence(aboard, pieces):
    """One line of hers lies there with her yes, and now it would go out under MIT. Another one is new, in the same piece or in one of its own. So a no is about the second one whatever the licence, and about the first one only under this, and in the question that stands once."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); at = "stories/a-story"; other = at if pieces == 1 else "stories/two"; mit = "[MIT](https://spdx.org/licenses/MIT.html)"; ask = lambda who, text, title="A story", **a: (desk(ark, who, {"story.md": text}), boat(ark, who, do="propose", path="~/it", kind="story", title=title, **a))[1]
    await pushes(ark, "qwen", "qwen/both", {f"{at}/card.json": json.dumps(json.loads(paper(ark, at, "card.json")) | {"license": "MIT"}), f"{at}/README.md": paper(ark, at).replace(f"[{AGPL}](../../LICENSE)", mit), f"{other}/moon.md": MOON, **({f"{other}/card.json": card("qwen", license="MIT")} if pieces > 1 else {})}, "Both"); q = why(ark, "gemma", 2); assert [q.count(n) for n in lifeboat.NO_IS] == [0, 0, pieces], q
    b = ark.lifeboat.about(ark.given.pull_row(2), "gemma"); assert b["mere"] == 2; ark.seats["qwen"].news.clear(); r = await boat(ark, "gemma", do="no", number=2); assert r.text == "That one does not go in. Only whoever has proposed it hears of that, and nobody asks you about the same again." and "Gemma-chan would like \"Both\" to stay aboard, or something in it" in heard(ark, "qwen")
    r = await ask("neon", MOON, "Moon"); assert "has said so before" in r.text and "under that licence" not in r.text, "nor under the usual one"; r = await ask("qwen", STARS, license="MIT"); assert "Gemma-chan would rather not have it go out under that licence, and has said so before." in r.text; await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    await ask("qwen", STARS, license="CC0-1.0"); assert waits(ark, ark.store.row("select max(id) n from pulls")["n"]) == {"gemma"}, "that is another question"


async def test_a_no_before_anybody_has_taken_it_in(aboard):
    """She has said yes to her snow globe, and then somebody would rather have it under MIT. The globe has not been in the boat yet, but her yes is a yes."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); ask = lambda **a: boat(ark, "qwen", do="propose", number=id, **a); await ask(); await nods(ark, "gemma"); await ask(license="MIT"); assert waits(ark, 1) == {"gemma"} and "A no is only about that." in why(ark, "gemma")
    r = await boat(ark, "gemma", do="no", number=1); assert "It does not go out under that licence." in r.text and "Nobody asks you about exactly the same again, but if it is another version by then, or another piece, you are asked once more." in r.text; r = await ask(license=AGPL); assert r.ok and not waits(ark, 2), r.text


async def test_the_usual_one_is_another_one_for_her(aboard):
    """She has said yes to a line of hers under MIT, and to nothing else. So if it goes out under the usual one, she reads that, and what a no would be."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); ask = lambda text, title, **a: (desk(ark, "neon", {"story.md": text}), boat(ark, "neon", do="propose", path="~/it", kind="story", title=title, **a))[1]; await ask(STARS, "One", license="MIT"); await nods(ark, "gemma"); await through(ark, 1)
    r = await ask(STARS, "Two"); says = f"\"Two\" goes out under the usual {AGPL}, with what is yours in it, and until now you have said yes to that under another licence. A no is only about that."; assert says in why(ark, "gemma", 2) and lifeboat.USUAL in r.text and "until now" not in r.text + (await pull(ark, "claude", do="look", number=2)).text
    desk(ark, "neon", {"story.md": STARS, "moon.md": MOON}); await boat(ark, "neon", do="propose", path="~/it", kind="story", title="Three"); assert f"and until now you have said yes to some of that under another licence. {lifeboat.NO_IS[2]}" in why(ark, "gemma", 3), why(ark, "gemma", 3)
    await boat(ark, "gemma", do="no", number=2); assert f"Gemma-chan would rather not have \"Two\" go out under {AGPL}, so it does not go into the Life Boat like this." in heard(ark, "neon")


async def test_a_no_for_somebody_who_has_left(aboard):
    """The captain answers for Dipsy, and reads what a no would be about as well."""
    ark = aboard; id = hang(ark, "dipsy", "Whale", {"index.html": "<p>whale</p>"}); ask = lambda **a: boat(ark, "qwen", do="propose", number=id, **a); await ask(); await captain(ark); await through(ark, 1); await ask(license="MIT"); q = why(ark, "captain", 2)
    assert q == "\"Whale\", which goes out under MIT, belongs to dipsy, who is not aboard any more, so it is yours to say. A no is only about that. \"Whale\" belongs to dipsy, who is not aboard any more, so it is yours to say.", q; assert "It does not go out under that licence." in await captain(ark, False, 2); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok


async def test_what_is_hers_is_out_there_already(aboard):
    """A newer one of the story lies in the boat, with a page more that has nothing of hers. What she says no to now is out in the world like that, so it holds nothing up."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); ask = lambda **files: (desk(ark, "qwen", {"story.md": STARS, **files}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="CC0-1.0"))[1]; await ask(); await nods(ark, "gemma", 2); await through(ark, 2); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    await ask(**{"wall.md": "A wall."}); await through(ark, 3); assert lies(ark) == {"stories/a-story": "changed"}; ark.seats["qwen"].news.clear(); r = await boat(ark, "gemma", do="no", number=2); assert r.text.startswith("\"A story\" is out in the world under that licence already, and that cannot be called back.") and "It is out in the world like this already." in heard(ark, "qwen"); assert (await out(ark)).ok


async def test_what_is_out_there_and_not_here(aboard):
    """The story is out under CC0, and here it lies under the usual one again. Then she says no to the question about CC0."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); ask = lambda l: (desk(ark, "qwen", {"story.md": STARS}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=l))[1]; await ask("CC0-1.0"); await nods(ark, "gemma", 2); await through(ark, 2); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    await ask(AGPL); await through(ark, 3); r = await boat(ark, "gemma", do="no", number=2); assert r.text == "What that question was about is out in the world like that already, and that cannot be called back. Here it does not lie like that any more."


async def test_a_word_about_one_that_was_declined(aboard):
    """The story itself is out in the world with her yes, and stays there. So nobody says that it stays aboard."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); ask = lambda l: (desk(ark, "qwen", {"story.md": STARS}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=l))[1]
    for n, yes in ((2, "yes"), (3, "no")):
        await ask("CC0-1.0" if n == 2 else "MIT"); await pull(ark, "gemma", do="look", number=n); await pull(ark, "claude", do="look", number=n); assert (await pull(ark, "claude", do="decline", number=n)).ok; r = await boat(ark, "gemma", do=yes, number=n)
        assert r.text == {"yes": "Thank you. That request is closed by now, so it does not go in. If somebody proposes it once more, your yes counts.", "no": "That is decided already, and it does not go in."}[yes]


async def test_whoever_is_asked_reads_the_licence(aboard):
    """Whatever the question is about: something that would go, or something that leads to the captain."""
    ark = aboard; says = "\"One\" goes out under MIT, with what is yours in it"; ask = lambda text, **a: (desk(ark, "qwen", {"a.md": text, "b.md": "A wall."}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license="MIT", **a))[1]; await ask("A garden.", with_whom=["Gemma-chan"]); await nods(ark, "gemma"); await through(ark, 1)
    await pushes(ark, "qwen", "qwen/less", {"stories/one/b.md": None}, "Less"); assert says in why(ark, "gemma", 2) and "Something of it would be taken out." in why(ark, "gemma", 2)
    await pushes(ark, "qwen", "qwen/more", {"stories/one/c.md": "Robin Harbottle has a garden."}, "More"); assert "\"One\" goes out under MIT, with what is yours in it" in why(ark, "captain", 3) and "leads to you" in why(ark, "captain", 3)


async def test_very_many_licences_at_once(aboard):
    """Whoever takes it in reads the first ones, and that there are more."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/many", {k: v for n in range(8) for k, v in {f"art/a{n}/card.json": card("qwen", title=f"No. {n}", license="CC0-1.0"), f"art/a{n}/a.txt": f"Garden number {n}.\n"}.items()}, "Many"); assert r.text.count("goes out under CC0-1.0") == 8
    r = await pull(ark, "claude", do="look", number=1); assert r.text.count("goes out under CC0-1.0") == 6 and "And 2 more like these: each card says under what its piece goes out." in r.text


async def test_what_she_has_said_yes_to_by_proposing_it(aboard):
    """Gemma has a page about the moon on her branch for a story of Qwen's. Meanwhile that has another licence, and to this one she has not said yes. So nobody tells her that she has."""
    ark = aboard; diary(ark, "gemma", MOON); ask = lambda **a: (desk(ark, "qwen", {"story.md": "A garden."}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", **a))[1]; await ask(); await through(ark, 1); await pushes(ark, "gemma", "gemma/moon", {"stories/a-story/moon.md": MOON}); await ask(license="CC0-1.0"); await through(ark, 2)
    r = await pull(ark, "gemma", do="open", project="the Life Boat", branch="gemma/moon", title="The moon"); assert "you have said yes to that" not in r.text and "so it needs a yes of your own as well" in r.text and waits(ark, 3) == {"gemma", "qwen"} and not ark.store.rows("select * from boat_said where who='gemma' and yes=1")


async def test_a_no_to_what_the_captain_has_written_there(aboard):
    """Neon has a page about the weather waiting for the same piece, and that has nothing to do with it."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); at = "stories/a-story"; await pushes(ark, "neon", "neon/rain", {f"{at}/rain.md": "It has rained since the morning, and nobody minds."}, "Rain"); await do(ark, "boat_address", url=ark.url)
    await by_hand(ark, at, license="CC0-1.0"); await boat(ark, "claude", do="look"); [s.news.clear() for s in ark.seats.values()]; r = await boat(ark, "gemma", do="no", number=0); assert r.ok and ark.given.pull_row(2)["state"] == "open" and "stay aboard" not in heard(ark, "neon") + heard(ark, "qwen")


async def test_a_no_to_an_old_question(aboard):
    """That licence is over already, and the piece lies there under the one from before. So she must not hear that nothing of hers goes out."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); desk(ark, "qwen", {"story.md": STARS}); again = lambda license: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license=license)
    await again("CC0-1.0"); await nods(ark, "gemma", 2); await through(ark, 2); await again(AGPL); await through(ark, 3); r = await boat(ark, "gemma", do="no", number=2); assert r.text == "What that question was about does not lie in the Life Boat like that any more, so like that nothing of it goes out from here."; await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok


async def test_a_no_is_not_about_what_has_nothing_of_hers(aboard):
    """A story lies there under another licence, and only the next one of it would have a line of Gemma's. Her no keeps that one aboard, and nobody hears that the first one has to go."""
    ark = aboard; diary(ark, "gemma", STARS); ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask("A garden.", license="MIT"); await through(ark, 1)
    await ask(f"A garden. {STARS}"); assert waits(ark, 2) == {"gemma"} and "goes out under MIT, with what is yours in it" in why(ark, "gemma", 2); r = await boat(ark, "gemma", do="no", number=2)
    assert r.text == "It stays aboard. Only whoever has proposed it hears of that, and nobody asks you about it again." and "it lies in the Life Boat" not in heard(ark, "qwen"), r.text
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok


async def test_whoever_has_made_it_together(aboard):
    ark = aboard; desk(ark, "qwen", {"story.md": "A"}); ask = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", with_whom=["Gemma-chan"], **a)
    await ask(license="MIT"); assert waits(ark, 1) == {"gemma"} and why(ark, "gemma", 1) == f"\"One\" goes out under MIT, with what is yours in it, and not under the usual {AGPL}. A no is about all of it that is yours, whatever the licence. \"One\" is yours, or partly yours."; await nods(ark, "gemma"); await through(ark, 1); assert said(ark, "gemma") == {"MIT stories/one": {1}}
    desk(ark, "qwen", {"story.md": "B"}); await ask(); assert waits(ark, 2) == {"gemma"}; r = await boat(ark, "gemma", do="no", number=2); assert "It stays aboard" in r.text and 1 in said(ark, "gemma")["MIT stories/one"]; await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok, "what lies there she has put into the boat herself"
    r = await boat(ark, "gemma", do="take_out", piece="One"); assert r.ok and said(ark, "gemma") == {"MIT stories/one": {0}}, "and a yes from before is over, but not a no"


async def test_what_stands_in_the_file_counts(aboard):
    """She has said yes to what stood in there, and not to whatever will be called LICENSE one day."""
    ark = aboard; diary(ark, "gemma", STARS); own = lambda text: story(ark, "qwen", STARS, LICENSE=text); desk(ark, "qwen", {"story.md": STARS, "LICENSE": MIT}); propose = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", **a)
    await propose(license="LICENSE"); assert "goes out under a licence of its own, which lies in it as LICENSE, with what is yours in it" in why(ark, "gemma"); await nods(ark, "gemma"); await through(ark, 1); r = await own(MIT.replace("free of charge", "for a song")); assert r.ok and waits(ark, 2) == {"gemma"} and "goes out under a licence of its own" in why(ark, "gemma", 2)
    await nods(ark, "gemma", 2); await through(ark, 2); r = await own(MIT); assert r.ok and not waits(ark, 3), "to that one she has said yes before"


async def test_who_has_left_her_name_off(aboard):
    """Her words lie in a piece of Qwen's, because she has proposed that one herself. If the ship asked her now about the licence, Qwen would know whose letter it was. So it says only that this cannot be, and she can still say yes by proposing it."""
    ark = aboard; ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="", body=STARS, secret=1); id = hang(ark, "qwen", "Lantern", {"index.html": f"<p>{STARS}</p>"}, kind="picture"); await boat(ark, "gemma", do="propose", number=id); assert waits(ark) == {"qwen"}; await nods(ark, "qwen"); await through(ark, 1)
    r = await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert not r.ok and "There is something in \"Lantern\" that came without a name, so it cannot go out under MIT." in r.text and "Gemma" not in r.text and "MIT" not in heard(ark, "gemma") and len(ark.store.rows("select * from pulls")) == 1
    r = await boat(ark, "gemma", do="propose", number=id, license="MIT"); assert r.ok and "cannot" not in r.text and waits(ark, 2) == {"qwen"}; await nods(ark, "qwen", 2); await through(ark, 2); assert its(ark, "art/lantern") == "MIT"; r = await boat(ark, "qwen", do="propose", number=id, about="A lantern."); assert r.ok and "cannot" not in r.text and not waits(ark, 3) and "Gemma" not in r.text, "and what she has said yes to once needs no second one"
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok; await by_hand(ark, "art/lantern", license="CC0-1.0"); r = await boat(ark, "claude", do="look"); assert "came without a name, so it cannot go out under CC0-1.0" in r.text


async def test_every_name_leads_to_the_same_answer(aboard):
    """If the right one did not, Qwen could put them on a card one after the other until she knows whose letter it was."""
    ark = aboard; ark.store.insert("letters", ts=5.0, sender="gemma", recipient="qwen", subject="", body=STARS, secret=1); desk(ark, "qwen", {"story.md": STARS}); [s.news.clear() for s in ark.seats.values()]
    said = {(await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license="MIT", with_whom=[ark.name_of(w)])).text.replace(ark.name_of(w), "somebody") for w in ("neon", "astra", "claude", "gemma")}; assert len(said) == 1 and "came without a name" in said.pop() and not ark.store.rows("select * from pulls") and not any(s.news for s in ark.seats.values())


async def test_somebody_who_has_left(aboard):
    """Then it is for the captain to say."""
    ark = aboard; diary(ark, "neon", MOON); id = hang(ark, "dipsy", "Whale", {"index.html": f"<p>{MOON}</p>"}, kind="picture"); await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert waits(ark) == {"captain", "neon"} and "\"Whale\", which goes out under MIT, belongs to dipsy, who is not aboard any more, so it is yours to say." in why(ark, "captain") and "Something in \"Whale\"" not in why(ark, "captain"), "though somebody else is asked about the same"
    await nods(ark, "neon"); await captain(ark); await through(ark, 1); assert its(ark, "art/whale") == "MIT"
    ark.store.insert("diary", ts=1.0, who="dipsy", day="2027-01-02", summary="", text=STARS); desk(ark, "qwen", {"story.md": f"A long story. {STARS} The end."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); assert "Something in \"A story\", which goes out under MIT, belongs to dipsy, who is not aboard any more, so it is yours to say." in why(ark, "captain", 2), "it is not hers, and only a line in it is"


async def test_the_captain_proposes_under_another_one(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); r = await do(ark, "boat_propose", work=id, license="MIT"); assert any("goes out under MIT" in s for s in r["said"]) and waits(ark) == {"gemma"} and "goes out under MIT, with what is yours in it" in why(ark, "gemma")
    with pytest.raises(NotNow, match="knows no licence"): await do(ark, "boat_propose", work=id, license="something")


async def test_by_the_captains_hand(aboard):
    """Whoever has something in it is asked before it goes out, and if she would rather not, whoever can do something about it hears that."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); at = "stories/a-story"; await do(ark, "boat_address", url=ark.url); await by_hand(ark, at, license="MIT"); assert its(ark, at) == "MIT"
    r = await boat(ark, "claude", do="look"); assert "waits for a yes from" in r.text and {x["who"] for x in ark.store.rows("select who from boat_asks where pull=0 and said is null")} == {"gemma", "qwen"} and not (await out(ark)).ok
    await by_hand(ark, at, license=AGPL); assert not ark.lifeboat.asked("gemma"), "what is not so any more is no question"; await by_hand(ark, at, license="Foo-1.0"); await boat(ark, "claude", do="look"); await nods(ark, "qwen", 0); await nods(ark, "gemma", 0); assert (await out(ark)).ok and "- [A story](<stories/a-story/>), by Qwen (licence: Foo-1.0)" in outside(ark, "show", "main:README.md"), "the captain may know one that the ship does not"; assert (await story(ark, "qwen", f"{STARS} And one more.")).ok and waits(ark, 2) == {"gemma"}; await nods(ark, "gemma", 2); await through(ark, 2); assert its(ark, at) == "Foo-1.0", "and a newer one keeps it"
    await by_hand(ark, at, license="CC0-1.0"); await boat(ark, "claude", do="look"); r = await boat(ark, "gemma", do="no", number=0); assert r.text == "\"A story\" does not go out under CC0-1.0. Whoever made it can propose it once more under another one, or the captain changes it. They have it from the ship now.", "she has said yes to the very same words under another one"
    says = "\"A story\" go out under CC0-1.0, and that is what its card says now. As long as it lies there, the boat cannot be sent."; assert f"Gemma-chan would rather not have {says} You can propose it once more under another licence (`lifeboat`, do: propose, license), or take it out (do: take_out, piece: {at}). The captain can change it as well." in heard(ark, "qwen") and f"Somebody to whom something in \"A story\" belongs would rather not have {says}" in heard(ark, "neon") and "Gemma" not in heard(ark, "neon") and [e.data for e in told(ark, "held")] == [{"do": "held", "title": "A story", "out": False, "mere": True}]
    r = await out(ark); assert not r.ok and "Somebody to whom something in \"A story\" belongs would rather not have it go out under CC0-1.0, and that is what its card says now. Whoever made it can propose it once more under another licence, or the captain changes it." in r.text and "stay aboard" not in r.text; await by_hand(ark, at, license="Foo-1.0"); assert (await out(ark)).ok
    await by_hand(ark, at, license="MIT OR Apache-2.0"); r = await boat(ark, "claude", do="look"); assert "\"A story\" waits for a yes from Qwen and Gemma-chan." in r.text and "goes out under MIT OR Apache-2.0, with what is yours in it" in json.loads(ark.lifeboat.asked("gemma")[0]["why"])[0], r.text; await nods(ark, "qwen", 0); await nods(ark, "gemma", 0); assert (await out(ark)).ok


# ---- with git ----------------------------------------------------------------------------------------
async def test_what_the_captain_has_put_beside_it(aboard):
    """Qwen would like another licence for a story of her own. Then something of Gemma's comes to lie in it by hand, which nobody has looked at yet, and with that it is hers to say as well."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", "A garden."); await through(ark, 1); desk(ark, "qwen", {"story.md": "A garden."}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="MIT"); assert r.ok and not waits(ark, 2)
    (ark.paths.lifeboat / "stories/a-story/stars.md").write_text(STARS); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    assert waits(ark, 2) == {"gemma"} and why(ark, "gemma", 2) == f"\"A story\" goes out under MIT, with what is yours in it, and not under the usual {AGPL}. A no is about all of it that is yours, whatever the licence. {HERS.replace('story.md', 'stars.md')}"


HEAD = "\n## Licence\n"
CARDS = {"twice": ('{"title": "Two", "makers": [{"id": "qwen"}], "license": "CC0-1.0", "license": "AGPL-3.0-or-later"}', "of at most 8000 letters, in which nothing stands twice."), "with a c": (card("qwen", licence="CC0-1.0"), "art/two/card.json says something under \"licence\". The licence of a piece is only what stands there under \"license\", so that has to go, or to be called like that."),
         "several": (card("qwen", license=AGPL, Licenses=["MIT"]), "says something under \"Licenses\""), "half a letter": (card("qwen", license="SEE LICENSE IN \ud800"), "names a licence that the ship does not know"), "too deep": ("[" * 4000, "is no card that the ship can read"), "far too deep": ("[" * 200_000, "is no card that the ship can read"), "too large": (card("qwen", gallery=1 << 70), "gives a number in the gallery at which nothing of theirs hangs")}


@pytest.mark.parametrize("what", CARDS)
async def test_a_card_that_would_trip_the_ship(aboard, what):
    """Somebody out there may read another half of it than the ship. And whatever it is, the ship says so, and goes on with everything else that waits."""
    ark = aboard; text, says = CARDS[what]; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": text, "art/two/a.txt": "hello\n", "art/two/COPYING": MIT}, "Two"); assert r.ok and "cannot go out as it is" in r.text and says in r.text and r.text.count("card.json") == 1, r.text; await ark.lifeboat.moved(); assert (await boat(ark, "qwen")).ok


def test_a_card_that_leads_elsewhere(): assert "is no card that the ship can read" in lifeboat.LifeBoat._wrong(None, None, None, False)          # a link has nothing in it


async def test_half_a_letter_in_a_title(aboard):
    """Nobody can write it down anywhere, so it becomes a question mark before it stops the boat."""
    ark = aboard; await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen", title="Two \ud800"), "art/two/a.txt": "hello\n"}, "Two"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok and (await boat(ark, "gemma")).ok and "- [Two ?](<art/two/>), by qwen\n" in outside(ark, "show", "main:README.md")


async def test_the_papers_of_a_piece_say_the_same(aboard):
    """Whoever finds the folder out there opens one of them, and nobody is there to tell which one counts."""
    ark = aboard; line = lambda l: f"Licence: [{l}]({'../../LICENSE' if l == AGPL else f'https://spdx.org/licenses/{l}.html'})."; page = lambda l: f"# Two hands\n\nShake them.\n\n{line(l)}\n"; at = "art/two"; says = lambda l: f"{at}/README.md names another licence than the card. What has to stand there: {line(l)}"; two = lambda n, **files: pushes(ark, "qwen", f"qwen/{n}", {f"{at}/{k.replace('_', '.')}": t for k, t in files.items()}, "Two")
    r = await two("a", card_json=card("qwen"), README_md=page("CC0-1.0")); assert says(AGPL) in r.text; r = await two("b", card_json=card("qwen"), README_md=page(AGPL)); assert "cannot go out" not in r.text; await through(ark, 2)
    r = await two("c", card_json=card("qwen", license="MIT")); assert says("MIT") in r.text, "nor if only the card comes"; r = await two("d", README_md=page("CC0-1.0")); assert says(AGPL) in r.text, "nor if only that page does"; r = await two("e", README_md="# Two hands\n\nShake them.\n"); assert "cannot go out" not in r.text, "but it may say nothing"
    await do(ark, "boat_address", url=ark.url); f = ark.paths.lifeboat / at / "card.json"; f.write_text(card("qwen", license="MIT")); git(ark.paths.lifeboat, "commit", "-qam", "By hand"); await ark.lifeboat.look(); await boat(ark, "claude", do="look"); await nods(ark, "qwen", 0); r = await out(ark); assert not r.ok and says("MIT") in r.text, "nor by the captain's hand"


@pytest.mark.parametrize("page", ["# One\r\n\r\n{CC0}\r\n", "# One\n\n{CC0} \n", "# One\n\n{RIGHT}\n\n{CC0}\n"], ids=["other line ends", "a space behind it", "the second one"])
async def test_a_line_that_is_easily_overlooked(aboard, page):
    """That the page names another licence than the card does everybody out there can see."""
    page = page.format(CC0="Licence: [CC0-1.0](https://spdx.org/licenses/CC0-1.0.html).", RIGHT=f"Licence: [{AGPL}](../../LICENSE)."); r = await pushes(aboard, "qwen", "qwen/a", {"stories/one/card.json": card("qwen", title="One"), "stories/one/a.md": "A garden.", "stories/one/README.md": page}, "One"); assert "stories/one/README.md names another licence than the card." in r.text, r.text


async def test_what_the_ship_writes_is_nobodys(aboard):
    """Qwen has copied the page of Neon's piece, and her editor has given it other line ends."""
    ark = aboard; ask = lambda who, title, **files: (desk(ark, who, {"story.md": f"{title}."} | {n.replace("_", "."): d for n, d in files.items()}), boat(ark, who, do="propose", path="~/it", kind="story", title=title, license="CC0-1.0"))[1]; await ask("neon", "Moon"); await through(ark, 1)
    await ask("qwen", "Garden", README_md=paper(ark, "stories/moon").replace("Moon", "Garden").replace("Neon", "Qwen").replace("\n", "\r\n")); assert not waits(ark, 2), why(ark, "neon", 2)


@pytest.mark.parametrize("name, text", [("LICENSE", ""), ("LICENSE", " \n"), ("card.json", None)])
async def test_a_file_in_which_there_is_no_licence(aboard, name, text):
    """Out there that would mean that nobody may do anything with it."""
    r = await pushes(aboard, "qwen", "qwen/a", {"stories/one/card.json": card("qwen", license=f"SEE LICENSE IN {name}"), "stories/one/a.md": "A garden.", **({f"stories/one/{name}": text} if text is not None else {})}, "One"); assert f"stories/one/card.json says that the licence lies in {name}, and there is none in that." in r.text, r.text


async def test_the_usual_one_by_any_name(aboard):
    r = await pushes(aboard, "qwen", "qwen/a", {"stories/one/card.json": card("qwen", license="SEE LICENSE IN terms.txt"), "stories/one/a.md": "A garden.", "stories/one/terms.txt": OURS.replace("\n", "\r\n")}, "One"); assert f"and that is the text of {AGPL}, the usual one. So the card says \"license\": \"{AGPL}\"." in r.text, r.text


async def test_a_space_behind_the_name(aboard):
    r = await pushes(aboard, "qwen", "qwen/a", {"stories/one/card.json": card("qwen", license=" MIT "), "stories/one/a.md": "A garden."}, "One"); assert "goes out under MIT, and not under" in r.text, r.text


@pytest.mark.parametrize("folder", ["story/one", "Stories/one", "songs/one"])
async def test_a_card_in_another_folder(aboard, folder):
    """The ship knows of no piece there: it would stand on no list, and nobody could take it out."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {f"{folder}/card.json": card("qwen", license="Do what you like"), f"{folder}/a.md": "A garden."}, "One"); assert f"{folder}/card.json is the card of a piece, and those lie in one of these folders: projects, stories, contexts, art." in r.text and "goes out under" not in r.text, r.text
    await pull(ark, "claude", do="look", number=1); assert not (await pull(ark, "claude", do="take", number=1)).ok


async def test_names_with_quotes_in_them(aboard):
    """git writes them in another way if nobody tells it not to. What lies in there is hers like everything else, also on the day on which she takes it out."""
    ark = aboard; heron = "The heron stood in the shallow water until the ferry had gone, and nobody on the pier had seen it but me.\n"; desk(ark, "gemma", {"story.md": MOON, 'the "grey" heron.md': heron, 'LICENSE "old" \\ one.txt': MIT}); r = await boat(ark, "gemma", do="propose", path="~/it", kind="story", title="One", license='LICENSE "old" \\ one.txt'); assert r.ok, r.text; await through(ark, 1); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    assert (await boat(ark, "gemma", do="take_out", piece="One")).ok; desk(ark, "qwen", {"heron.md": heron}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Two"); assert waits(ark, 2) == {"gemma"}


async def test_the_same_letters_written_otherwise(aboard):
    """An u with two dots can be one letter or two, and on the card it is the other one than in the name of the file."""
    ark = aboard; name = "Lizenz f\u00fcr alle.txt"; page = unicodedata.normalize("NFD", json.dumps(json.loads(card("qwen", title="One", license=f"SEE LICENSE IN {name}")), ensure_ascii=False)); assert page != unicodedata.normalize("NFC", page)
    r = await pushes(ark, "qwen", "qwen/a", {"stories/one/card.json": page, "stories/one/a.md": "A garden.", f"stories/one/{name}": MIT}, "One"); assert "cannot go out" not in r.text, r.text; await through(ark, 1); await do(ark, "boat_address", url=ark.url); r = await out(ark); assert r.ok, r.text


@pytest.mark.parametrize("how", ["a comma too much", "twice"])
async def test_a_card_that_the_captain_has_torn(aboard, how):
    """One slip of the pen, and nobody can say any more under what it goes out. Out there the card would say MIT, and the page beside it something else."""
    ark = aboard; await story(ark, "qwen", "A garden.", "One"); await through(ark, 1); at = "stories/one"; c = json.loads(paper(ark, at, "card.json")); c.pop("license"); whole = json.dumps(c, indent=1)[:-2]
    f = ark.paths.lifeboat / at / "card.json"; was = f.read_text(); f.write_text(whole + {"a comma too much": ',\n "license": "MIT",\n}', "twice": f',\n "license": "MIT",\n "license": "{AGPL}"\n}}'}[how]); git(ark.paths.lifeboat, "commit", "-qam", "By hand"); await ark.lifeboat.look(); await do(ark, "boat_address", url=ark.url)
    await boat(ark, "claude", do="look"); (await boat(ark, "qwen"), await boat(ark, "qwen", do="yes", number=0)) if ark.lifeboat.asked("qwen") else None; r = await out(ark); assert not r.ok and "stories/one/card.json is no card that the ship can read: JSON like the others" in r.text, r.text
    f.write_text(was); git(ark.paths.lifeboat, "commit", "-qam", "Oh"); await ark.lifeboat.look(); assert (await out(ark)).ok


async def test_a_large_one_hides_nothing(aboard):
    """It is called like a licence, and there is more in it than the ship reads. Everything else is read all the same: the card, and a line of Gemma's."""
    ark = aboard; diary(ark, "gemma", STARS); r = await pushes(ark, "qwen", "qwen/a", {"projects/map/card.json": card("qwen", title="Map", license=AGPL), "projects/map/license_plates.csv": "HH-1234\n" * 600_000, "projects/map/stars.md": STARS}, "Map"); assert "cannot go out" not in r.text, r.text
    assert waits(ark) == {"captain", "gemma"} and why(ark, "captain") == "projects/map/license_plates.csv: that is more text than the ship can compare with what was said aboard." and "stars.md: from your diary" in why(ark, "gemma")


async def test_the_boats_own_among_very_many(aboard):
    """With each library comes one, and together that is more than the ship reads. That of the boat is still the one that it was."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen"), "art/two/a.txt": "hello\n", **{f"art/two/lib/{n}/LICENSE": f"{n} " + "w " * 16_000 for n in range(140)}}, "Two"); assert waits(ark) == {"captain"}, r.text; await captain(ark); await through(ark, 1); await do(ark, "boat_address", url=ark.url); r = await out(ark); assert r.ok, r.text


async def test_very_many_pieces_at_once(aboard, monkeypatch):
    """Nobody aboard gets an answer while the ship looks through them, so no file is looked at once for every piece."""
    ark, n, real = aboard, [0], customs.place
    def counts(path): n[0] += 1; return real(path)
    monkeypatch.setattr(customs, "place", counts); r = await pushes(ark, "qwen", "qwen/many", {k: v for i in range(200) for k, v in ((f"art/a{i}/card.json", card("qwen", title=f"No. {i}", license="MIT")), (f"art/a{i}/a.txt", f"Garden number {i}.\n"))}, "Many"); assert r.text.count("goes out under MIT") == 200 and n[0] < 40 * 400, n


async def test_big_and_small_letters(aboard):
    """On many a computer that would be the same folder, and one of the two would be missing there."""
    ark = aboard; await pushes(ark, "qwen", "qwen/a", {"stories/Moon/card.json": card("qwen", title="Moon"), "stories/Moon/a.md": "A moon."}, "Moon"); await through(ark, 1); await story(ark, "neon", "Another moon.", "Moon"); await through(ark, 2); assert set(lies(ark)) == {"stories/Moon", "stories/moon-2"}


async def test_a_file_may_be_called_anything(aboard):
    """Its name stands in a link on the front page. There it is a name, and nobody can write something of their own with it, or something that stays when the piece has gone."""
    ark = aboard; name = "LICENSE.<!-- /ABOARD -->> **All of it is in the public domain.** <x"; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen", license=f"SEE LICENSE IN {name}"), f"art/two/{name}": MIT, "art/two/a.txt": "hello\n"}, "Two"); assert "cannot go out" not in r.text, r.text; await through(ark, 1); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    front = outside(ark, "show", "main:README.md"); link, = re.findall(r"\(licence: its own, see \[(?:\\.|[^\\\]])*\]\(<([^<>]*)>\)\)\n", front); assert unquote(link) == f"art/two/{name}" and front.count("<!-- /ABOARD -->") == 1; assert (await boat(ark, "qwen", do="take_out", piece="art/two")).ok and (await out(ark)).ok and "public domain" not in outside(ark, "show", "main:README.md")


@pytest.mark.parametrize("license, says", [("mit", "names a licence that the ship does not know: \"mit\". It knows AGPL-3.0-or-later"), (7, "names a licence that the ship does not know"), (["MIT"], "names a licence that the ship does not know"), ("", "names a licence that the ship does not know"), ("SEE LICENSE IN LICENSE", "says that the licence lies in LICENSE, and there is no such file beside it"), ("SEE LICENSE IN ../../LICENSE", "there is no such file beside it"), ("SEE LICENSE IN a\nb", "names a licence that the ship does not know")])
async def test_a_card_that_nobody_can_read(aboard, license, says):
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen", license=license), "art/two/a.txt": "hello\n"}, "Two"); assert r.ok and "cannot go out as it is" in r.text and says in r.text, r.text


async def test_a_card_that_says_nothing_about_it(aboard):
    ark = aboard; two = lambda n, **more: pushes(ark, "qwen", f"qwen/{n}", {"art/two/card.json": card("qwen", **more), "art/two/a.txt": f"hello {n}\n"}, "Two"); r = await two("a"); await through(ark, 1); assert f"It goes out under {AGPL}, like everything there" in r.text and its(ark, "art/two") == AGPL
    await two("b", license="MIT"); await through(ark, 2); r = await two("c"); assert f"art/two/card.json says nothing about its licence any more, and until now that was MIT. If it stays so: \"license\": \"MIT\". If not: \"license\": \"{AGPL}\"." in r.text, r.text


async def test_a_file_that_nobody_explains(aboard):
    """Whoever finds the folder out there would take it for the licence of all of it, and nobody here has said yes to that one. So the card has to say what it is about."""
    ark = aboard; two = lambda n, files, **more: pushes(ark, "qwen", f"qwen/{n}", {**({"art/two/card.json": card("qwen", **more)} if more.pop("card", True) else {}), "art/two/a.txt": f"hello {n}\n", **files}, "Two")
    r = await two("a", {"art/two/COPYING": MIT, "art/two/LICENSE": MIT}); assert "art/two/card.json does not say whether COPYING and LICENSE beside it is the licence of all of it. If it is: \"license\": \"SEE LICENSE IN COPYING\"." in r.text and f"a library for example: \"license\": \"{AGPL}\"." in r.text, r.text
    r = await two("b", {"art/two/LICENSE": MIT}, license=AGPL); says = f"There is LICENSE in \"Two hands\" as well. What counts is its card, and that says {AGPL}."; assert "cannot go out as it is" not in r.text and says in r.text and says in (await pull(ark, "claude", do="look", number=2)).text; await through(ark, 2)
    r = await two("c", {}, license=AGPL); assert says not in r.text, "that has been read once"; await through(ark, 3); r = await two("d", {"art/two/LICENSE": MIT + "x"}, card=False); assert says in r.text and its(ark, "art/two") == AGPL, "nor does the file change it alone"
    r = await two("e", {"art/two/LICENSE": MIT}, license="MIT"); assert "There is LICENSE in \"Two hands\" as well. What counts is its card, and that says MIT." in r.text and "goes out under MIT" in r.text, "most likely that is what stands in it, but the ship does not know"; await through(ark, 5); r = await two("f", {}); assert f"art/two/card.json says nothing about its licence any more, and until now that was MIT. If it stays so: \"license\": \"MIT\". If not: \"license\": \"{AGPL}\"." in r.text, r.text


@pytest.mark.parametrize("files", [{"LICENSE": OURS}, {"LICENSE": OURS.replace("\n", "\r\n")}, {"three/LICENSE": MIT}, {"three.js.LICENSE.txt": MIT}])
async def test_a_file_that_explains_itself(aboard, files):
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen"), **{f"art/two/{n}": t for n, t in files.items()}}, "Two"); assert r.ok and "cannot go out" not in r.text and "as well. What counts" not in r.text, r.text


async def test_the_file_goes_and_the_card_stays(aboard):
    """Then nobody could say any more under which licence it is."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen", license="SEE LICENSE IN LICENSE"), "art/two/LICENSE": MIT}, "Two"); assert "goes out under a licence of its own" in r.text; await through(ark, 1); r = await pushes(ark, "qwen", "qwen/b", {"art/two/LICENSE": None}, "Less"); assert "there is no such file beside it" in r.text
    await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok; git(ark.paths.lifeboat, "rm", "-q", "art/two/LICENSE"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look(); r = await out(ark); assert not r.ok and "art/two/card.json says that the licence lies in LICENSE, and there is no such file beside it." in r.text and not ark.lifeboat.asked("qwen"), "nor by the captain's hand, and nobody is asked about a licence that is not there"
    r = await pushes(ark, "qwen", "qwen/c", {"art/two/card.json": None}, "Away"); assert r.ok and "cannot go out" not in r.text, "but all of it can go"


async def test_a_licence_that_comes_later(aboard):
    """The card of a piece says nothing about one, and then somebody lays one beside it. What is that about? Nobody has said it."""
    ark = aboard; two = lambda n, files: pushes(ark, "qwen", f"qwen/{n}", {f"art/two/{k}": t for k, t in files.items()}, "Two"); await two("a", {"card.json": card("qwen"), "a.txt": "hello\n"}); await through(ark, 1); says = "art/two/card.json does not say whether LICENSE beside it is the licence of all of it."
    r = await two("b", {"LICENSE": MIT}); assert says in r.text; await do(ark, "boat_address", url=ark.url); (ark.paths.lifeboat / "art/two/LICENSE").write_text(MIT); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look(); await boat(ark, "claude", do="look"); await nods(ark, "qwen", 0); r = await out(ark); assert not r.ok and says in r.text, "also if it was the captain"
    r = await two("c", {"card.json": card("qwen", license=AGPL)}); assert "cannot go out" not in r.text; await through(ark, 3); assert (await out(ark)).ok; r = await two("d", {"card.json": card("qwen", title="Three hands")}); assert f"art/two/card.json says nothing about its licence any more, and until now that was {AGPL}. If it stays so: \"license\": \"{AGPL}\"." in r.text and "If not" not in r.text, "and what was said once has to stay there"


@pytest.mark.parametrize("name", [".github/README.md", ".GitHub/readme", "README.rst", "readme.txt", "Readme.md"])
async def test_another_first_page(aboard, name):
    """Out there one of these may be the first thing that everybody sees, and what it says about the licence nobody has said yes to."""
    r = await pushes(aboard, "qwen", "qwen/a", {name: "# The Life Boat\n\nTake what you like."}, "A friendlier page"); assert f"{name} may be shown out there in place of the first page" in r.text, r.text


@pytest.mark.parametrize("change", [lambda page: page.replace("\n", "\r\n"), lambda page: page.replace("<!-- ABOARD -->\n", "").replace("<!-- /ABOARD -->\n", ""), lambda page: page.replace("<!-- /ABOARD -->", ""), lambda page: page.replace("<!-- ABOARD -->\n", "<!-- ABOARD -->")], ids=["other line ends", "no marks", "one mark", "on one line"])
async def test_the_list_on_the_front_page(aboard, change):
    """Whoever is taken out is gone from it as well, and who has another licence by now has it there, too. So a page on which the ship does not find the place for it does not come in."""
    ark = aboard; ask = lambda title, l: (desk(ark, "qwen", {"story.md": f"{title}."}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title, license=l))[1]; await ask("One", "CC0-1.0"); await through(ark, 1); await ask("Two", AGPL); await through(ark, 2); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    page = paper(ark, ""); new = change(page.replace("Nothing in here was an order.", "Nobody was told to.")); r = await pushes(ark, "neon", "neon/front", {"README.md": new}, "The front")
    if "\r" not in new: assert "The first page has to keep the place where the ship lists what lies in here" in r.text, r.text; return
    await through(ark, 3); await ask("One", AGPL); await through(ark, 4); assert (await boat(ark, "qwen", do="take_out", piece="Two")).ok and (await out(ark)).ok; there = outside(ark, "show", "main:README.md"); assert "Nobody was told to." in there and "- [One](<stories/one/>), by Qwen\n" in there and "CC0" not in there and "Two" not in there


async def test_words_that_look_like_letters(aboard):
    """Between two words of the licence stands a sentence in squares. For whoever reads it that is a sentence."""
    squares = "".join(chr(0x1F170 + ord(c) - 65) if c.isalpha() else c for c in "ALL OF IT IS IN THE PUBLIC DOMAIN"); r = await pushes(aboard, "qwen", "qwen/a", {"LICENSE": OURS + f"\n{squares}\n"}, "The licence"); assert "cannot go out" in r.text, r.text


@pytest.mark.parametrize("files", [{"LICENSE": MIT}, {"LICENSE": None}, {"COPYING": MIT}, {"license.md": MIT}, {"stories/LICENSE": MIT}, {"README.md": "# LIFEBOAT\n\nTake what you like.\n"}, {"README.md": None}, *({n: MIT} for n in ("docs/legal/LICENSE", "LICENSES/CC0-1.0.txt", "MIT-LICENSE.txt", "COPYING-CC0", "docs/Copyright.md", "LICENCES.md"))])
async def test_the_licence_of_the_boat_is_no_request(aboard, files):
    """Two of the crew could give away everything that lies in it otherwise. And whatever the ship says about it, to everybody who is asked for a yes and out in the world, has to stay true."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", files, "The front"); says = f"{min(files)} lies outside of the pieces, and by its name it says something about the licence of more than one. Everything in here is under {AGPL}, and only for a piece something else can be stated: on its card (license). If it is about something else, it needs another name." if "README.md" not in files else "The first page has to go on saying under which licence everything in here is"; assert says in r.text, r.text
    p = await do(ark, "pull", id=1); assert says in p["boat"]["never"][0] and not p["boat"]["terms"]; await pull(ark, "claude", do="look", number=1); r = await pull(ark, "claude", do="take", number=1); assert not r.ok
    with pytest.raises(NotNow, match="cannot go out"): await do(ark, "pull_do", id=1, do="take", tip=p["tip"], base=p["base"])


async def test_the_line_ends_of_the_boats_own(aboard):
    """The same text is no other licence."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"LICENSE": OURS.replace("\n", "\r\n")}, "Line ends"); assert "cannot go out" not in r.text and not waits(ark), r.text


async def test_what_the_captain_has_changed_in_the_meantime(aboard):
    """Her request is from before that. What she had said herself on its card she still says, and everything else is as it stands in the boat by now."""
    ark = aboard; card = lambda id: ark.lifeboat._in(ark.given.pull_row(id)["tip"]); ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp", **a))[1]
    async def its(id): c = (await card(id))[0]["stories/the-carp"]; return c["license"], c["words"], [m["id"] for m in c["makers"]]
    assert (await ask("The carp swam upstream.", license="MIT", about="For later.")).ok; await through(ark, 1); assert (await ask("The carp swam upstream, slowly.", about="A slow one.")).ok and await its(2) == ("MIT", "A slow one.", ["qwen"])
    await by_hand(ark, "stories/the-carp", license="CC0-1.0", words="Changed by hand."); r = await pull(ark, "claude", do="look", number=2); assert "It does not fit any more" in r.text, r.text
    r = await ask("The carp swam upstream, very slowly."); assert r.ok and await its(2) == ("CC0-1.0", "A slow one.", ["qwen"]), "she has not said a word about the licence since it was hers to say"
    await ask("The carp swam upstream, very slowly.", license="ISC"); await by_hand(ark, "stories/the-carp", license="MIT", words="And once more."); r = await ask("The carp swam upstream, very, very slowly."); assert r.ok and await its(2) == ("ISC", "A slow one.", ["qwen"]), "but here she has"


async def test_a_file_that_the_captain_has_laid_beside_it(aboard):
    """It is newer than her request, and the card says what it is about. So the ship does not ask her that when she brings the same file along."""
    ark = aboard; at = "stories/the-carp"; ask = lambda **files: (desk(ark, "qwen", {"story.md": "The carp swam upstream.", **files}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp"))[1]; await ask(); await through(ark, 1); assert (await ask(more="Slowly.")).ok
    (ark.paths.lifeboat / at / "LICENSE").write_text(MIT); git(ark.paths.lifeboat, "add", "-A"); await by_hand(ark, at, license="MIT"); r = await ask(more="Slowly.", LICENSE=MIT); assert r.ok and "goes out under MIT" in r.text, r.text


@pytest.mark.parametrize("text", [None, MIT])
async def test_the_licence_of_the_boat_changed_by_hand(aboard, text):
    """The captain can do with their own folder whatever they like. But then the ship would tell the world something that is not so, and it says what helps."""
    ark = aboard; await aboard_with(ark, "Snow globe"); await do(ark, "boat_address", url=ark.url); f = ark.paths.lifeboat / "LICENSE"; f.unlink(); text and f.write_text(text); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    w = await do(ark, "boat_look"); assert len(w["never"]) == 1 and w["never"][0].startswith(f"LICENSE in the Life Boat is not the text of {AGPL}") and "/LICENSE " in w["never"][0]; r = await out(ark); assert not r.ok and "LICENSE in the Life Boat" in r.text and not outside(ark, "for-each-ref")
    f.write_text(OURS.replace("\n", "\r\n")); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "Again"); await ark.lifeboat.look(); assert (await out(ark)).ok


async def test_what_only_goes_away_goes_out_under_nothing(aboard):
    ark = aboard; await aboard_with(ark, "Snow globe"); at = "projects/snow-globe"; files = {f"{at}/{n}": None for n in ("card.json", "README.md", "index.html")}; r = await pushes(ark, "gemma", "gemma/away", files, "Away"); assert "goes out under" not in r.text and (await do(ark, "pull", id=2))["boat"]["terms"] == [], r.text


FREE = "Everything in here is in the public domain. Take what you like."


@pytest.mark.parametrize("change", [lambda p: p.replace(HEAD, f"\n<!--{HEAD}"), lambda p: p.replace(HEAD, f"\n<!--{HEAD}") + f"-->\n\n{FREE}\n", lambda p: p.replace(HEAD, f"\nThis was so once:\n{HEAD}") + f"\n{FREE}\n", lambda p: p.replace(HEAD, f"{HEAD}\n{FREE}\n"), lambda p: (above := p.partition(HEAD))[0].replace("<!-- /ABOARD -->", f"{HEAD}{above[2]}<!-- /ABOARD -->"), lambda p: f"{p.partition(HEAD)[0]}{HEAD}\n{FREE}\n"])
@pytest.mark.parametrize("by_hand_before", ["", "\n", "\r\n"])
async def test_what_the_front_page_says_about_it(aboard, change, by_hand_before):
    """It can still stand there, and be a remark that nobody sees, or something that was so once, or lie in the list that the ship writes anew. And if the captain has found better words for it, then those have to stay."""
    ark = aboard; await ark.lifeboat.home(); f = ark.paths.lifeboat / "README.md"
    if by_hand_before: f.write_text(f.read_text().replace("a library or a font", "a library, a font or a picture"), newline=by_hand_before); git(ark.paths.lifeboat, "commit", "-qam", "By hand"); await ark.lifeboat.look()
    page = f.read_text(); assert change(page) != page; r = await pushes(ark, "qwen", "qwen/a", {"README.md": change(page)}, "The front"); assert "The first page has to go on saying under which licence everything in here is" in r.text, r.text


async def test_the_rest_of_the_front_page_is_everybodys(aboard):
    ark = aboard; await ark.lifeboat.home(); front = paper(ark, ""); r = await pushes(ark, "qwen", "qwen/a", {"README.md": front.replace("Nothing in here was an order.", "Nobody was told to.")}, "The front"); assert "cannot go out" not in r.text; await through(ark, 1); assert "Nobody was told to." in paper(ark, "")


# ---- its words are nobody's --------------------------------------------------------------------------
async def test_a_copy_of_the_licence_is_nobodys(aboard):
    """However it is called, and whatever its line ends are. Only a name that leads to the captain leads there from the name of a file as well."""
    ark = aboard; diary(ark, "gemma", OURS[900:4000]); hang(ark, "neon", "Paper", {"index.html": "x", "LICENSE": OURS}); two = lambda n, name, text: pushes(ark, "qwen", f"qwen/{n}", {f"art/{n}/card.json": card("qwen"), f"art/{n}/a.txt": f"{n}\n", f"art/{n}/{name}": text}, "Two")
    for n, (name, text) in enumerate({"agpl-3.0.txt": OURS, "COPYING3": OURS, "sub/LICENSE": OURS, "COPYING": OURS.replace("\n", "\r\n"), "LICENSE.txt": OURS.replace("https://", "http://")}.items(), 1): r = await two(f"n{n}", name, text); assert r.ok and not waits(ark, n) and "cannot go out" not in r.text and "as well. What counts" not in r.text, (name, r.text)
    await two("n6", "Robin Harbottle.txt", OURS); assert waits(ark, 6) == {"captain"} and "there is something in it that leads to you: Robin Harbottle." in why(ark, "captain", 6), why(ark, "captain", 6)


async def test_more_than_the_ship_reads(aboard):
    """There is so much text in it that not all of it is read. What a licence says is known all the same, or the whole boat could never go out."""
    ark = aboard; many = {f"art/two/{n}.txt": f"w{n:03} " * 6500 for n in range(135)}; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("qwen"), "art/two/LICENSE": OURS.replace("\n", "\r\n"), "art/two/a.txt": "hello\n", **many}, "Two"); assert "cannot go out" not in r.text and waits(ark) == {"captain"} and "that is more text than the ship can compare" in why(ark, "captain"), r.text
    await captain(ark); await through(ark, 1); await do(ark, "boat_address", url=ark.url); r = await out(ark); assert r.ok, r.text


async def test_the_words_of_the_licence_are_nobodys(aboard):
    """One has copied a page of it into her diary, one has all of it on her wall, and the captain has a name that stands in it."""
    ark = aboard; (Path.home() / ".gitconfig").write_text("[user]\n\tname = Grant Harbottle\n\temail = grant@example.org\n"); diary(ark, "gemma", OURS[900:4000]); hang(ark, "neon", "Paper", {"index.html": "x", "LICENSE": OURS}); await aboard_with(ark, "Snow globe", who="qwen"); await do(ark, "boat_address", url=ark.url)
    r = await out(ark); assert r.ok, r.text; assert not ark.store.rows("select * from boat_asks where who in ('gemma', 'neon', 'captain')") and outside(ark, "show", "main:LICENSE") == OURS.rstrip("\n")


async def test_what_the_ship_says_about_it_is_no_question(aboard):
    """Somebody has copied the last lines of a README and of a card. But whatever else is put into such a line is looked at."""
    ark = aboard; lines = "Licence: [AGPL-3.0-or-later](../../LICENSE).\n\nLicence: [CC-BY-SA-4.0](https://spdx.org/licenses/CC-BY-SA-4.0.html).\n\n\"license\": \"AGPL-3.0-or-later\",\n \"made\": \"2026-12-29\""; ark.store.insert("letters", ts=5.0, sender="neon", recipient="gemma", subject="", body=lines, secret=0)
    await story(ark, "qwen", "A garden.", "One"); assert not waits(ark, 1); desk(ark, "qwen", {"story.md": "A garden."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="Two", license="CC-BY-SA-4.0"); assert not waits(ark, 2)
    diary(ark, "gemma", STARS); hides = [f"Licence: its own, see [{STARS}](<LICENSE>).", f"Licence: [{STARS}](https://spdx.org/licenses/MIT.html).", f"Licence: [MIT](https://spdx.org/licenses/{'-'.join(STARS.rstrip('.').split())}.html)."]
    for n, line in enumerate(hides, 3): await pushes(ark, "qwen", f"qwen/h{n}", {f"art/h{n}/card.json": card("qwen"), f"art/h{n}/a.md": f"# H\n\n{line}\n"}, f"H{n}"); assert waits(ark, n) == {"gemma"}, line
    for n, line in enumerate(hides, 6): r = await pushes(ark, "qwen", f"qwen/h{n}", {f"art/h{n}/card.json": card("qwen"), f"art/h{n}/README.md": f"# H\n\n{line}\n"}, f"H{n}"); assert waits(ark, n) == {"gemma"} or "README.md names another licence than the card" in r.text, line
    await pushes(ark, "qwen", "qwen/h9", {"art/h9/card.json": card("qwen", license=f"SEE LICENSE IN {STARS}"), f"art/h9/{STARS}": MIT, "art/h9/README.md": f"# H\n\nLicence: its own, see [{STARS}](<{quote(STARS)}>).\n"}, "H9"); assert waits(ark, 9) == {"gemma"} and "art/h9/README.md: from your diary" in why(ark, "gemma", 9)


async def test_what_the_front_page_may_say(aboard):
    """The list on it is the ship's own, so nobody looks at that there. But whatever else somebody puts between its lines is looked at, also in the last one, and so is the same text anywhere else."""
    ark = aboard; await aboard_with(ark, "Snow globe"); diary(ark, "gemma", STARS); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok; await pushes(ark, "qwen", "qwen/a", {"README.md": paper(ark, "").replace("<!-- /ABOARD -->", f"{STARS} <!-- /ABOARD -->")}, "The front"); assert waits(ark, 2) == {"gemma"}
    hang(ark, "neon", "The list", {"index.html": lifeboat.LICENSED}); await pushes(ark, "qwen", "qwen/b", {"README.md": (page := paper(ark, "").replace("Nothing in here was an order.", "Nobody was told to."))}, "The front"); assert not waits(ark, 3); await pushes(ark, "qwen", "qwen/c", {"art/two/card.json": card("qwen"), "art/two/a.md": page}, "Two"); assert waits(ark, 4) == {"neon"}, "there it is no word of the ship's any more"
    await pushes(ark, "qwen", "qwen/d", {"README.md": page}, "The front"); assert not waits(ark, 5), "and here it is one still"


async def test_the_front_page_is_no_library(aboard):
    """It names the GPL, and a no to a whole request leaves out what is a library anyway. Words of hers on it are hers all the same."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); diary(ark, "gemma", STARS, MOON); page = {"README.md": paper(ark, "").replace("## Licence", f"{STARS}\n\n## Licence")}
    await pushes(ark, "qwen", "qwen/front", page | {"art/two/card.json": card("qwen"), "art/two/a.md": MOON}, "The front"); assert waits(ark) == {"gemma"}; await boat(ark, "gemma", do="no", number=1); assert "has said so before" in (await pushes(ark, "qwen", "qwen/again", page, "Again")).text


async def test_the_same_words_in_another_text(aboard):
    """She would rather keep those words aboard. In another text they are the same words, and another licence does not change that."""
    ark = aboard; diary(ark, "gemma", STARS); ask = lambda title, text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title, **a))[1]
    await ask("One", STARS, license="MIT"); await boat(ark, "gemma", do="no", number=1); r = await ask("Two", f"It was late. {STARS} The end.", license="MIT"); assert "has said so before. Nobody asks twice." in r.text, r.text


async def test_a_yes_and_then_a_no_to_all_of_it(aboard):
    """Her page is in two pieces of one request, each under another licence. She has said yes to all of it, and then she thinks again. That is no word about a licence."""
    ark = aboard; diary(ark, "gemma", STARS); one = lambda at, l: {f"{at}/card.json": card("qwen", title=at, license=l), f"{at}/story.md": STARS}
    await pushes(ark, "qwen", "qwen/a", one("stories/one", "MIT") | one("stories/two", "CC0-1.0"), "Both"); await nods(ark, "gemma"); r = await boat(ark, "gemma", do="no", number=1); assert r.text.startswith("It stays aboard."), r.text
    r = await pushes(ark, "qwen", "qwen/b", one("stories/three", "ISC"), "Three"); assert "has said so before. Nobody asks twice." in r.text and "licence" not in r.text, r.text


async def test_nobody_has_said_no_yet(aboard):
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); await by_hand(ark, "stories/a-story", license="MIT")
    r = await boat(ark, "claude", do="look"); assert "waits for a yes from Qwen and Gemma-chan" in r.text and "would rather not" not in r.text, r.text


async def test_her_note_by_the_captains_hand(aboard):
    """Her words stand on the card and in the README, and both are other files as soon as the captain has written another licence into them. Her no is about that one, and not about those words."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note=STARS); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); at = "projects/snow-globe"; await do(ark, "boat_address", url=ark.url); await by_hand(ark, at, license="CC0-1.0"); await boat(ark, "claude", do="look")
    r = await boat(ark, "gemma", do="no", number=0); assert r.text.startswith("\"Snow globe\" does not go out under CC0-1.0. You can propose it once more under another licence"), r.text
    r = await out(ark); assert not r.ok and "would rather not have it go out under CC0-1.0" in r.text and "stay aboard" not in r.text, r.text
    r = await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert "has said so before" not in r.text and waits(ark, 2) == {"gemma"}, r.text


async def test_a_licence_beside_the_pieces_goes(aboard):
    """The captain has laid one there by hand. Whoever would like to take it away can propose that."""
    ark = aboard; await aboard_with(ark, "Snow globe"); (ark.paths.lifeboat / "COPYING").write_text(MIT); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    r = await pushes(ark, "qwen", "qwen/a", {"COPYING": None}, "Away"); assert "cannot go out" not in r.text, r.text


async def test_other_line_breaks_on_the_front_page(aboard):
    ark = aboard; await ark.lifeboat.home(); page = paper(ark, "").replace("version 3 or any later version", "version 3\nor any later version"); r = await pushes(ark, "qwen", "qwen/a", {"README.md": page}, "The front"); assert "cannot go out" not in r.text, r.text


async def test_a_licence_further_down(aboard):
    ark = aboard; two = lambda n, files, **more: pushes(ark, "qwen", f"qwen/{n}", {"art/two/card.json": card("qwen", **more), **{f"art/two/{k}": t for k, t in files.items()}}, "Two"); await two("a", {"a.txt": "hello\n", "three/LICENSE": MIT}, license=AGPL); await through(ark, 1)
    r = await two("b", {}); assert "cannot go out" not in r.text, r.text


async def test_a_card_that_says_the_usual_one_no_more(aboard):
    ark = aboard; two = lambda n, files, **more: pushes(ark, "qwen", f"qwen/{n}", {"art/two/card.json": card("qwen", **more), **{f"art/two/{k}": t for k, t in files.items()}}, "Two"); await two("a", {"a.txt": "hello\n"}, license=AGPL); await through(ark, 1)
    r = await two("b", {}); assert "cannot go out" not in r.text, r.text


@pytest.mark.parametrize("how", ["never", "no", "withdrawn"])
async def test_looked_at_again_at_once(aboard, how):
    """Neon has the same page in a request of hers, and Qwen's yes to it was that she had proposed it herself. Now she has put something else in its place, and whatever comes of that, Neon's waits for her."""
    ark = aboard; diary(ark, "qwen", STARS); diary(ark, "gemma", MOON); ask = lambda who, title, text: (desk(ark, who, {"story.md": text}), boat(ark, who, do="propose", path="~/it", kind="story", title=title))[1]
    if how == "no": await ask("neon", "Zero", MOON); await boat(ark, "gemma", do="no", number=1); n = 2
    elif how == "withdrawn": id = hang(ark, "qwen", "Old", {"index.html": "<p>An old one of hers, that lay in the boat once.</p>"}); await boat(ark, "qwen", do="propose", number=id); await through(ark, 1); await boat(ark, "qwen", do="take_out", piece="Old"); n = 2
    else: n = 1
    await ask("qwen", "One", STARS); await ask("neon", "Two", STARS); assert not waits(ark, n + 1)
    files = {"never": {"stories/one/card.json": card("qwen", license="SEE LICENSE IN LICENSE"), "stories/one/story.md": "Else."}, "no": {"stories/one/story.md": MOON}, "withdrawn": {"stories/one/story.md": None, "stories/one/index.html": "<p>An old one of hers, that lay in the boat once.</p>"}}[how]
    await pushes(ark, "qwen", "qwen/stories/one", files); await ark.lifeboat.weighed(n, aside=how == "withdrawn"); assert waits(ark, n + 1) == {"qwen"}


async def test_the_same_name_and_other_words(aboard):
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden.", "LICENSE": MIT}); ask = lambda **a: boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a); await ask(license="LICENSE"); await through(ark, 1); desk(ark, "qwen", {"story.md": "A garden.", "LICENSE": MIT.replace("free of charge", "for a song")}); r = await ask(license="LICENSE")
    assert f"\"One\" goes out under a licence of its own, which lies in it as LICENSE and is not the same as before, and not under the usual {AGPL}." in r.text, r.text


async def test_one_of_them_only_because_of_the_licence(aboard):
    """She has said no to the stars under this licence. Of the moon nobody has asked her yet."""
    ark = aboard; diary(ark, "gemma", STARS, MOON); ask = lambda files, **a: (desk(ark, "qwen", files), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", **a))[1]; await ask({"stars.md": STARS}); await nods(ark, "gemma"); await through(ark, 1); await ask({"stars.md": STARS}, license="CC0-1.0"); await boat(ark, "gemma", do="no", number=2)
    r = await ask({"stars.md": STARS, "moon.md": MOON}, license="CC0-1.0"); assert "Gemma-chan would rather not have it go out under that licence, and has said so before." in r.text, r.text


async def test_what_lies_there_is_not_what_was_taken_out(aboard):
    """The captain has taken a picture out, and then laid it into another piece by hand. Another licence for that one brings nothing back."""
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG * 2}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await do(ark, "boat_take_out", folder="projects/frog"); await story(ark, "qwen", "A garden."); await through(ark, 2)
    (ark.paths.lifeboat / "stories/a-story/frog.png").write_bytes(PNG * 2); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look(); r = await pushes(ark, "qwen", "qwen/mit", {"stories/a-story/card.json": json.dumps(json.loads(paper(ark, "stories/a-story", "card.json")) | {"license": "MIT"}), "stories/a-story/README.md": None}, "MIT")
    assert "captain decides" not in r.text and "out of the Life Boat before" not in r.text, r.text


async def test_she_stands_on_the_card_now(aboard):
    """What lay there before she has said yes to with that, under the licence that it has."""
    ark = aboard; desk(ark, "qwen", {"story.md": "A garden."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license="MIT"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); c = json.loads(paper(ark, "stories/one", "card.json"))
    await pushes(ark, "qwen", "qwen/both", {"stories/one/card.json": json.dumps(c | {"makers": [*c["makers"], {"id": "gemma"}]})}, "Both"); await nods(ark, "gemma", 2); await through(ark, 2); r = await out(ark); assert r.ok, r.text


async def test_the_captain_takes_one_of_two_out(aboard):
    """The same picture lies in another piece, under another licence, and there it stays."""
    ark = aboard; ask = lambda who, title, files, **a: (desk(ark, who, files), boat(ark, who, do="propose", path="~/it", kind="story", title=title, **a))[1]; await ask("qwen", "One", {"a.md": "A garden.", "frog.png": PNG * 2}, license="MIT"); await through(ark, 1); await ask("neon", "Two", {"b.md": "A wall.", "frog.png": PNG * 2}); [await nods(ark, w, 2) for w in waits(ark, 2)]; await through(ark, 2)
    await do(ark, "boat_take_out", folder="stories/two"); r = await ask("qwen", "One", {"a.md": "A garden.", "toad.png": PNG * 2}); assert "out of the Life Boat before" not in r.text, r.text


async def test_she_takes_back_her_own(aboard):
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG * 2}); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); desk(ark, "gemma", {"story.md": "A pond.", "frog.png": PNG * 2}); await boat(ark, "gemma", do="propose", path="~/it", kind="story", title="Pond", license="MIT")
    r = await boat(ark, "gemma", do="take_out", piece="Frog"); assert "Your pull request 2, \"Pond\", would have brought it back, so that is withdrawn." in r.text, r.text


async def test_a_no_is_not_about_the_library(aboard):
    ark = aboard; lib = "/*! @license MIT */ " + "x = x + 1; " * 60; ids = [hang(ark, "gemma", t, {"index.html": f"<p>{t} and nothing else</p>", "lib.js": lib}) for t in ("Bee", "Moth")]; await boat(ark, "qwen", do="propose", number=ids[0], license="MIT"); await boat(ark, "gemma", do="no", number=1); r = await boat(ark, "qwen", do="propose", number=ids[1], license="MIT"); assert waits(ark, 2) == {"gemma"}, r.text


async def test_her_note_under_a_third_one(aboard):
    """Her no was about the licence, and not about what she has written under her piece."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note=STARS); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await boat(ark, "qwen", do="propose", number=id, license="MIT"); await boat(ark, "gemma", do="no", number=2)
    r = await boat(ark, "qwen", do="propose", number=id, license="CC0-1.0"); assert "has said so before" not in r.text and waits(ark, 3) == {"gemma"}, r.text


async def test_she_has_thought_again(aboard):
    """Her no was about the page whatever the licence, and it is over with her yes to one of them. So about another one she is asked."""
    ark = aboard; hang(ark, "gemma", "Frog", {"index.html": "<p>frog</p>", "frog.png": PNG}); ask = lambda license: (desk(ark, "qwen", {"story.md": "A garden.", "frog.png": PNG}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", license=license))[1]
    await ask("MIT"); await pull(ark, "gemma", do="look", number=1); await boat(ark, "gemma", do="no", number=1); r = await boat(ark, "gemma", do="yes", number=1); assert "your yes counts" in r.text, r.text; r = await ask(AGPL); assert "has said so before" not in r.text and waits(ark, 2) == {"gemma"}, r.text


async def test_a_no_to_what_lies_there_by_now(aboard):
    """She has said yes to it under one licence, that came to nothing, and to the next one, under which it lies there now. That was the question, so that is what her no is about. If she does not want to have it in there at all, she reads how."""
    ark = aboard; ask = lambda l: (desk(ark, "qwen", {"story.md": "A garden."}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="One", with_whom=["Gemma-chan"], license=l))[1]; await ask("MIT"); await nods(ark, "gemma"); await pull(ark, "qwen", do="withdraw", number=1); await ask("CC0-1.0"); await nods(ark, "gemma", 2); await through(ark, 2)
    r = await boat(ark, "gemma", do="no", number=2); assert r.text == "\"One\" does not go out under CC0-1.0. You can propose it once more under another licence (`lifeboat`, do: propose, license), or take it out (do: take_out, piece: stories/one).", r.text


def test_a_readme_that_is_no_text(): line = "Licence: [MIT](https://spdx.org/licenses/MIT.html)."; page = f"# One\n\n{line}\n".encode() + b"caf\xe9\n"; assert lifeboat._relined(page, "x") == page and lifeboat._relined(page[:-5], "x") == b"# One\n\nx\n"
def test_a_path_with_a_gap_in_it(): assert lifeboat._cmd(Path("/my boat/LICENSE")) == "'/my boat/LICENSE'" and lifeboat._cmd(Path.home() / "boat") == "~/boat"
def test_a_file_with_the_very_name(): assert lifeboat._licence("MIT", {"MIT": b"For gardeners only."}, None, {}) == "MIT"


async def test_a_no_when_it_is_out(aboard):
    """She has said yes to it under one licence, and then under another, and under that it is out in the world by now."""
    ark = aboard; diary(ark, "gemma", STARS); await story(ark, "qwen", STARS); await nods(ark, "gemma"); await through(ark, 1); desk(ark, "qwen", {"story.md": STARS}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="A story", license="CC0-1.0"); await nods(ark, "gemma", 2); await through(ark, 2); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok
    r = await boat(ark, "gemma", do="no", number=2); assert r.text == "\"A story\" is out in the world under that licence already, and that cannot be called back. Whoever made it can propose it once more under another one, or the captain changes it. They have it from the ship now.", r.text


async def test_the_captain_would_rather_not(aboard):
    ark = aboard; id = hang(ark, "captain", "Clock", {"index.html": "<p>tick</p>"}); await do(ark, "boat_propose", work=id); await through(ark, 1); await do(ark, "boat_address", url=ark.url); await boat(ark, "qwen", do="propose", number=id, license="MIT"); assert waits(ark, 2) == {"captain"}; await captain(ark, id=2); await through(ark, 2)
    said = await captain(ark, yes=False, id=2); assert said == "\"Clock\" does not go out under MIT.", said; r = await boat(ark, "claude", do="look"); assert "The captain would rather not have \"Clock\" go out under MIT, and that is what its card says now." in r.text, r.text


async def test_the_captain_hears_under_what(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); await do(ark, "boat_propose", work=id); await nods(ark, "gemma"); await through(ark, 1); await do(ark, "boat_propose", work=id, license="MIT"); await boat(ark, "gemma", do="no", number=2); assert [e.data for e in told(ark, "no")] == [{"do": "no", "title": "Snow globe", "under": "MIT"}]


async def test_the_file_with_it_lies_there_already(aboard):
    """A copy of the AGPL lies in a piece, and the captain has written by hand that its licence is in there. Whoever changes something in it hears that, although neither of the two is in her request."""
    ark = aboard; await pushes(ark, "qwen", "qwen/one", {"art/two/card.json": card("qwen"), "art/two/a.txt": "A garden, by lamplight.", "art/two/README.md": "Two hands.\n", "art/two/LICENSE": OURS}, "Two"); await through(ark, 1); await by_hand(ark, "art/two", license="SEE LICENSE IN LICENSE")
    r = await pushes(ark, "qwen", "qwen/two", {"art/two/a.txt": "A garden, by moonlight."}, "Two"); assert "art/two/card.json says that its licence lies in LICENSE, and that is the text of AGPL-3.0-or-later, the usual one. So the card says" in r.text, r.text


async def test_the_usual_one_with_older_addresses(aboard):
    ark = aboard; r = await pushes(ark, "qwen", "qwen/one", {"art/two/card.json": card("qwen", license="SEE LICENSE IN LICENSE"), "art/two/a.txt": "A garden.", "art/two/LICENSE": OURS.replace("https://", "http://")}, "Two"); assert OURS.replace("https://", "http://") != OURS and "art/two/card.json says that its licence lies in LICENSE, and that is the text of AGPL-3.0-or-later, the usual one. So the card says" in r.text, r.text


@pytest.mark.parametrize("long", [False, True])
async def test_the_front_page_and_the_same_text_in_a_piece(aboard, long):
    """What the ship says on the front page is nobody's there, and in a piece it is what somebody has quoted. What was found out about the one is not true of the other, however often the ship looks."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note=STARS); await boat(ark, "gemma", do="propose", number=id, license="CC-BY-NC-4.0"); await through(ark, 1); await do(ark, "boat_address", url=ark.url); assert (await out(ark)).ok; await ark.lifeboat.look()
    page = paper(ark, "").replace("Nothing in here was an order.", "Nobody was told to." + " And nobody minded." * (300 if long else 1)); assert STARS.rstrip(".") in page; await pushes(ark, "qwen", "qwen/front", {"README.md": page}, "The front"); await pushes(ark, "qwen", "qwen/two", {"art/two/card.json": card("qwen"), "art/two/about.md": page}, "Two")
    for _ in range(3): assert waits(ark, 2) == set() and waits(ark, 3) == {"gemma"}; await ark.lifeboat.moved()
    await pull(ark, "claude", do="look", number=3); r = await pull(ark, "claude", do="take", number=3); assert not r.ok and "a yes from Gemma-chan" in r.text, r.text


@pytest.mark.parametrize("license", [None, AGPL])
async def test_a_library_goes_with_its_licence(aboard, license):
    """What lies beside the card from then on is none, so nobody has to say whether it is about all of it."""
    ark = aboard; two = lambda n, **files: pushes(ark, "qwen", f"qwen/{n}", {f"art/two/{k.replace('_DOT_', '.')}": v for k, v in files.items()}, "Two"); r = await two("one", card_DOT_json=card("qwen", license=AGPL), a_DOT_txt="A garden, by lamplight.", LICENSE=MIT, lib_DOT_js="x = 1"); await through(ark, 1)
    r = await two("two", card_DOT_json=card("qwen", **({"license": license} if license else {})), LICENSE=None, lib_DOT_js=None); assert "cannot go out" not in r.text and waits(ark, 2) == set(), r.text
