"""Her browser, with a real Chrome in a real box. The pages are ours, served from inside the box; only the last tests go out."""

import asyncio
import io
import os
import re
import shutil
import struct
import time
from pathlib import Path

import pytest
import pytest_asyncio

from stasisark import browser as module
from stasisark.box import Computer
from stasisark.browser import MOST_NOTES, UNSENT, WINDOW, Browser, chrome
from stasisark.egress import Egress

pytestmark = [pytest.mark.skipif(not (chrome() and shutil.which("bwrap")), reason="needs Chrome and bubblewrap"), pytest.mark.asyncio(loop_scope="module")]
live = pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="needs the network: ARK_LIVE=1")
DATA = Path(__file__).parent / "data/browser"
SITE = "http://localhost:8000"
REAL = module.STILL


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def gemma(tmp_path_factory):
    t = tmp_path_factory.mktemp("browser"); door = Egress(); door.visits = []; door.on_visit = lambda who, host: door.visits.append(host)
    c = Computer("gemma", t / "home", shared=None, run=t / "run", egress=door)
    await c.bring_in(DATA, "~/site"); c.server = await c.job("cd ~/site && python3 server.py")
    while "open" not in await c.job_tail(c.server.id): await asyncio.sleep(.05)
    yield c
    await c.down(); shutil.rmtree(t)                                                                                   # Chrome's cache is large


@pytest.fixture
def b(gemma, monkeypatch) -> Browser: monkeypatch.setattr(module, "STILL", 60); return gemma.browser           # our own pages have nothing to wait for


def number(page, name: str) -> int:
    """The number of the thing with this name."""
    found = re.search(r"\[(\d+)(?: \w+\])? " + re.escape(name), page.text)
    assert found, f"{name!r} is not on the page:\n{page.text}\n{page.note}"
    return int(found[1])


async def middle(b: Browser, what: str) -> list[float]:
    """Where the captain would point to, from 0 to 1."""
    return await b._ark(f"id && (r => [(r.x + r.width / 2) / innerWidth, (r.y + r.height / 2) / innerHeight])(document.querySelector({what!r}).getBoundingClientRect())")


def size(jpeg: bytes) -> tuple[int, int]:
    """Width and height, from the picture's own head."""
    f = io.BytesIO(jpeg); assert f.read(2) == b"\xff\xd8"
    while True:
        kind, length = struct.unpack(">HH", f.read(4))
        if 0xFFC0 <= kind <= 0xFFC3: f.read(1); h, w = struct.unpack(">HH", f.read(4)); return w, h
        f.seek(length - 2, 1)


async def test_nothing_open_yet(b):
    for page in (await b.click(1), await b.scroll(), await b.back(), await b.read()): assert page.text == "" and "Open an address first" in page.note
    assert not b.awake and b.current is None


async def test_a_page_as_text(b):
    page = await b.open_file("site/things.html")
    assert page.text == (DATA / "things.txt").read_text().strip() and page.title == "Things on a page" and not page.more and not page.note
    assert size(page.shot) == (1280, 800) and b.current == ("file:///home/gemma/site/things.html", "Things on a page")
    page = await b.click(6); assert "Letters]" in page.text and "more links" not in page.text and number(page, "small evergreen tree") == 7         # the menu unfolds, and numbers hold


async def test_what_she_does_changes_the_page(b):
    async def fresh(): return await b.open_file("~/site/doings.html")
    page = await fresh(); add = number(page, "Add a line")
    page = await b.click(add); assert "A new line" in page.text.split("\n")[:3] and not page.note
    page = await b.click(number(await fresh(), "Say hello")); assert page.note == 'The page said: "Hello there"' and "after the hello" in page.text
    page = await b.click(number(await fresh(), "Ask me")); assert "got no for an answer" in page.note and "\nno\n" in page.text
    page = await b.click(number(await fresh(), "Nothing")); assert page.note == "Nothing on the page changed." and page.text.startswith("# Doings")
    page = await b.click(number(await fresh(), "Print")); assert "printed" in page.text
    page = await b.click(number(await fresh(), "Covered")); assert "Reached" in page.text
    page = await fresh(); add = number(page, "Add a line"); page = await b.click(number(page, "Open the dialog"))
    assert page.text.startswith("(In front of the page:)\nDo you like biscuits?\n") and number(page, "Add a line") == add
    page = await b.click(number(page, "No, thanks")); assert "biscuits" not in page.text
    page = await b.click(4321); assert "There is no number 4321" in page.note and "# Doings" in page.text


async def test_news_that_take_a_moment(b, monkeypatch):
    monkeypatch.setattr(module, "STILL", REAL)
    page = await b.click(number(await b.open_file("~/site/doings.html"), "Slow")); assert page.text.split("\n")[1] == "Slow news"


async def test_a_clock_is_not_news(b):
    page = await b.open(f"{SITE}/clock"); began = time.monotonic()
    page = await b.click(number(page, "Add")); assert page.text == "More words.\nSomething new" and time.monotonic() - began < 1.5


async def test_places_on_a_page(b):
    page = await b.click(number(await b.open_file("~/site/doings.html"), "Jump down")); assert page.text.startswith("## Far below") and page.url.endswith("#far")
    page = await b.open(f"{SITE}/doings.html#far"); assert page.text.startswith("## Far below")
    page = await b.open(f"{SITE}/long.html"); page = await b.scroll(); page = await b.scroll(); read = page.text
    page = await b.open(f"{SITE}/pop"); page = await b.back(); assert page.text == read                               # back to where she was reading


async def test_script_errors(b):
    page = await b.open_file("~/site/doings.html"); assert await b.errors() == []
    await b.click(number(page, "Break")); assert await b.errors() == ["Error: It broke (doings.html, line 4)"]
    await b.open_file("~/site/doings.html"); assert await b.errors() == []


async def test_new_windows_open_in_the_same_one(b):
    for name in ("Pop up", "New window", "Go by script"):
        page = await b.click(number(await b.open_file("~/site/doings.html"), name)); assert page.title == "Things on a page", name
    page = await b.click(number(await b.open(f"{SITE}/pop"), "Pop up")); assert page.url == f"{SITE}/human"
    page = await b.back(); assert page.title == "Pop"
    x, y = await middle(b, "button"); await b.pointer("click", x, y); await asyncio.sleep(.4); assert (await b.read()).url == f"{SITE}/human"         # and for the captain's hand too


async def test_typing(b):
    page = await b.open_file("~/site/doings.html"); n = {k: number(page, k) for k in ("Echo", "Colour", "Agree", "Day", "Letter", "Nothing", "Find")}
    page = await b.type(n["Echo"], "ahoy ☕"); assert 'Echo = "ahoy ☕" You typed: ahoy ☕' in page.text
    page = await b.type(n["Echo"], "land", True); assert "You typed: land " in page.text and "Entered: land" in (await b.read()).text
    page = await b.type(n["Echo"], ""); assert "You typed: [" in page.text
    page = await b.click(n["Colour"]); assert "Red, Green, Deep blue" in page.note
    page = await b.type(n["Colour"], "deep"); assert 'Colour = "Deep blue"' in page.text and "Colour: b" in (await b.read()).text
    page = await b.type(n["Colour"], "pink"); assert page.note == '"pink" is not one of the choices: Red, Green, Deep blue.'
    page = await b.click(n["Agree"]); assert "Agree (on)" in page.text and "Ticked: true" in (await b.read()).text
    page = await b.type(n["Day"], "tomorrow"); assert "a date like 2026-12-24" in page.note
    page = await b.type(n["Day"], "2026-12-24"); assert 'Day = "2026-12-24"' in page.text
    page = await b.type(n["Letter"], "Dear captain"); assert 'Letter = "Dear captain"' in page.text
    page = await b.type(n["Nothing"], "x"); assert "not something to type into" in page.note
    page = await b.type(n["Find"], "tea & cake", True); assert page.url.endswith("things.html?q=tea+%26+cake") and page.title == "Things on a page"


async def test_nothing_is_sent_out(gemma, b):
    page = await b.open_file("~/site/doings.html")
    page = await b.click(number(page, "Post it")); assert page.note == UNSENT and page.title == "Doings"
    page = await b.click(number(page, "Picture")); assert "does not send files out" in page.note
    for name in ("By script", "Next door", "Through a window", "Through a frame"):                                    # a new window must not be a way round
        page = await b.click(number(await b.open(f"{SITE}/windows"), name)); assert page.note == UNSENT and page.title == "Windows", name
    assert "a form came" not in await gemma.job_tail(gemma.server.id)
    page = await b.open(f"{SITE}/form"); page = await b.type(number(page, "Word"), "hello", True)                     # her own server is her own business
    assert page.text == "You sent word=hello"


async def test_the_captain_may_send_a_form_himself(gemma, b):
    await b.open_file("~/site/doings.html"); gemma.egress.online("gemma", False); began = time.time()                  # so it gets as far as the door
    x, y = await middle(b, "input[type=submit]"); await b.pointer("click", x, y); await asyncio.sleep(.3)
    assert "unplugged" in gemma.egress.why("gemma", began); gemma.egress.online("gemma", True)
    page = await b.open_file("~/site/doings.html"); await b.pointer("move", .5, .5); assert (await b.click(number(page, "Post it"))).note == UNSENT        # his permission is not hers


async def test_files_are_not_pages(b):
    page = await b.open(f"{SITE}/data.zip")
    assert page.text == "" and page.note == "That is a file (data.zip), and the browser only shows pages. In the shell: `curl -sSLo data.zip http://localhost:8000/data.zip`"
    page = await b.click(number(await b.open(f"{SITE}/doings.html"), "Take the file")); assert "file" in page.note
    assert "nothing to show" in (await b.open(f"{SITE}/nothing")).note


async def test_what_went_wrong_in_words(gemma, b):
    for url, words in {"http://localhost:7777/": "Is the server running?", "file:///home/gemma/no.html": "There is no file /home/gemma/no.html.", f"{SITE}/no": "there is no such page", f"{SITE}/round": "round in circles", f"{SITE}/secret": "a name and a password",
                       "https://webhook.site/": "only reads", "http://192.168.1.1/": "captain's own machines", "https://localhost.lan/": "inside a house", f"{SITE}/empty": "nothing to read", f"{SITE}/human": "proof that a person is there",
                       "chrome://settings": "begin with http", "javascript:alert(1)": "begin with http", "about:blank": "begin with http", "": "not an address", "two words": "not an address", "https://": "not an address", "http://[::": "not an address"}.items():
        page = await b.open(url); assert words in page.note, (url, page)
    gemma.egress.online("gemma", False); assert "unplugged" in (await b.open("https://en.wikipedia.org")).note; gemma.egress.online("gemma", True)


async def test_a_long_text_in_pieces(b):
    page = await b.open_file("~/site/long.html"); whole = (await b.read(0, 10**6)).text; await b.scroll("top"); seen = [page.text]
    while page.more: page = await b.scroll("down"); seen.append(page.text); assert len(page.text) <= WINDOW
    assert "\n".join(seen) == whole and whole.startswith("# Long\n0\n1 word\n") and "199 word" in seen[-1] and len(seen) > 3              # nothing twice, nothing lost
    assert (await b.scroll("down")).note == "This is the end of the page."
    page = await b.scroll("up"); assert page.more and page.text != seen[-1]
    assert (await b.scroll("bottom")).text.endswith("word") and (await b.scroll("top")).text.startswith("# Long")
    assert (await b.scroll("sideways")).note == "It scrolls down, up, top or bottom."


async def test_a_page_that_grows(b):
    page = await b.open(f"{SITE}/endless"); assert page.text.endswith("Line 20") and not page.more
    seen = []
    while not page.note: page = await b.scroll("down"); seen += page.text.split("\n") if not page.note else []
    assert seen == [f"Line {i}" for i in range(21, 61)] and page.note == "This is the end of the page."                 # each new line once, however many come at a time


async def test_a_frame_from_another_site(b):
    page = await b.open(f"{SITE}/frame")
    assert re.fullmatch(r"Before the frame\.\nMay we set cookies\?\n\[(\d+) button\] Only what is needed\nAfter the frame\.", page.text), page.text
    page = await b.click(number(page, "Only what is needed")); assert "Thank you" in page.text


async def test_a_page_that_leaves_by_itself(b):
    page = await b.open(f"{SITE}/later"); await asyncio.sleep(.9)
    page = await b.click(1); assert "changed in the meantime" in page.note and page.url == f"{SITE}/human"


async def test_the_captain_looks_over_her_shoulder(b):
    await b.open(f"{SITE}/paint"); frames = []; stop = b.watch(frames.append)
    await asyncio.sleep(1.2); stop(); n = len(frames)
    assert 5 <= n <= 18 and all(size(f) == (1280, 800) for f in frames) and len(set(frames)) > 3, n
    await asyncio.sleep(.3); assert len(frames) <= n + 1                                                               # nobody looks, nothing is sent
    await b.pointer("click", .5, .5); await b.pointer("wheel", .5, .5, 120); await b.key(key="ArrowLeft"); await b.key("a")
    assert (await b.read()).title == "mousedown 640,400 / mouseup 640,400 / wheel 120 / keydown ArrowLeft / keydown a"
    stop = b.watch(lambda f: 1 / 0); await asyncio.sleep(.2); stop()                                                   # his trouble is not hers


async def test_it_sleeps_and_wakes(gemma, b, monkeypatch):
    await b.open(f"{SITE}/doings.html"); monkeypatch.setattr(module, "NAP", .3); b._used = 0; b._later(b._doze(b._wire))
    await asyncio.sleep(.5)
    assert not b.awake and "0" == (await gemma.run("pgrep -c chrome")).out.strip() and b.current[1] == "Doings"
    monkeypatch.setattr(module, "NAP", 600)
    page = await b.click(1); assert "gone to sleep" in page.note and page.title == "Doings" and "Add a line" in page.text


async def test_when_it_breaks_it_starts_again(gemma, b):
    await b.open(f"{SITE}/doings.html"); waiting = asyncio.create_task(b.open(f"{SITE}/slow")); await asyncio.sleep(.2)
    await gemma.run("pkill -9 chrome"); assert "starts afresh" in (await waiting).note
    await b.open(f"{SITE}/doings.html"); await b._try("Page.crash")                                       # only the part that shows the page
    page = await b.click(1); assert page.title == "Doings" and "opened again" in page.note
    waiting = asyncio.create_task(b.open(f"{SITE}/slow")); await asyncio.sleep(.1); waiting.cancel()                    # she was stopped in the middle
    await b.close(); waiting = asyncio.create_task(b.open(f"{SITE}/form")); await asyncio.sleep(.08); waiting.cancel(); await asyncio.sleep(.8)          # or while it was starting
    assert not b.awake and (await gemma.run("pgrep -c chrome")).out.strip() == "0"
    assert (await b.open(f"{SITE}/form")).title == "Form"
    both = await asyncio.gather(b.open(f"{SITE}/form"), b.open(f"{SITE}/pop")); assert [p.title for p in both] == ["Form", "Pop"]


async def test_a_picture_of_all_of_it(gemma, b):
    await b.open(f"{SITE}/doings.html")
    assert size(await b.shot()) == (1280, 800) and size(await b.shot(full=True))[1] > 3000
    if shutil.which("Xvfb") and shutil.which("ffmpeg"): assert size(await gemma.screen()) == (1280, 800)


async def test_a_page_that_loops_cannot_pile_up_notes(b):
    page = await b.open_file("~/site/floods.html")
    assert page.note == UNSENT and page.title == "Floods"                                                              # a hundred and fifty stopped forms are one note
    assert len(b._notes) == MOST_NOTES                                                                                 # and the list behind it is held to the cap, not left to grow
    assert (await b.open_file("~/site/things.html")).title == "Things on a page"


async def test_a_script_that_never_ends_spoils_only_its_own_page(gemma, b, monkeypatch):
    """She forgets n++ in her little game, looks, mends it, and looks again."""
    game = "<h1>My game</h1><script>let n = 0; while (n < 10) { /*%s*/ }</script><p>Catch the lemon!</p>"
    await gemma.write("~/game.html", (game % "").encode()); bad = await b.open("file:///home/gemma/game.html"); assert "never ends" in bad.note
    await gemma.write("~/game.html", (game % "*/ n++ /*").encode()); began = time.monotonic(); good = await b.open("file:///home/gemma/game.html"); assert "Catch the lemon" in good.text and not good.note and time.monotonic() - began < 10


async def test_a_pipe_in_place_of_the_browser_log_does_not_wedge_the_box(gemma, b):
    await b.close()                                                                                                     # so the next open starts Chrome, which opens its log
    await gemma.run("rm -f /tmp/browser.log; mkfifo /tmp/browser.log")                                                 # a pipe here used to hang the box's first process for ever
    began = time.monotonic()
    page = await b.open(f"{SITE}/doings.html"); assert page.title == "Doings"
    assert (await gemma.run("echo ok")).out == "ok\n" and time.monotonic() - began < 30


async def test_chrome_calls_nobody_by_itself(gemma, b):
    await b.open_file("~/site/doings.html"); await b.close()
    await b.open_file("~/site/doings.html"); await asyncio.sleep(1)
    assert gemma.egress.visits == []                                                                                   # in all the tests up to here


@live
@pytest.mark.parametrize("url, title, words", [
    ("https://en.wikipedia.org/wiki/Lemon", "Lemon - Wikipedia", ["# Lemon", "## Description", "Kingdom: ["]),
    ("https://news.ycombinator.com", "Hacker News", ["\n1. [", "points by [", "\n30. ["]),
    ("https://boards.4chan.org/g/catalog", "/g/ - Technology - Catalog - 4chan", ["more links", "- [", "R: "]),
    ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "Rick Astley - Never Gonna Give You Up", ["video] ", "Rick Astley", "ago"])])
async def test_the_real_web(b, monkeypatch, url, title, words):
    monkeypatch.setattr(module, "STILL", REAL)
    page = await b.open(url); whole = (await b.read(0, 10**6)).text
    assert title in page.title and not page.note and page.shot
    for w in words: assert w in whole, (w, page.text)


@live
async def test_looking_something_up(b):
    page = await b.open("https://html.duckduckgo.com/html/?q=lemon+tree+wikipedia"); assert "wikipedia" in page.text.lower()
