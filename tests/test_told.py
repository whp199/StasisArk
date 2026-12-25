"""What the girls are told is so. Their pages, their cards and the ship's small remarks, held against what really happens."""

import asyncio
import random
import time
from types import SimpleNamespace

import pytest

from stasisark import hand, made, memory, web
from stasisark.harness import Done, Forgotten, Text
from stasisark.harness.fake import Fake
from stasisark.seat import Seat, Turn, silent
from tests.aboard import said, ship
from tests.test_ship import awake, until

DOT = "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><circle cx='50' cy='50' r='40' fill='#c33'/></svg>"
PAGE = [("tool", "diary", {"summary": "The day with the whale.", "text": "It waved."}), "Good night."]


async def test_who_reads_what_she_writes_between_two_tools(tmp_path, monkeypatch):
    """A captain in the same room does, and her page says so."""
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: [Text("Is it any good? I doubt it."), ("tool", "look_around", {}), "…"]}, only=("gemma", "astra"), chatter=0) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; page = memory.persona(ark, g); read = []; ark.bus.listen(lambda e: read.append(e.data.get("near")) if e.type == "mutter" else None)
        assert "while the captain is in the room with you, they can also read what you write along the way, between one tool and the next" in page
        ark.captain_goes("garden"); g.go("lounge"); await g.take(Turn("free", "A moment.")); ark.captain_goes("lounge"); await g.take(Turn("free", "A moment.")); assert read == [None, True]


async def test_the_captain_leaves_while_she_writes_her_diary(tmp_path, monkeypatch):
    """She hears it once, and the next morning nobody tells her that the captain has gone."""
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: [3, *PAGE] if "getting sleepy" in t else ["Good morning, Captain!"]}, only=("gemma",), chatter=0) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; why = "The captain has gone, and the ship is going to sleep."
        for _ in range(5): ark.clock.send_to_bed(g, why); await asyncio.sleep(.2)
        await web.VERBS["tuck"](ark, "gemma"); assert await until(lambda: not g.up, 9) and "gemma" not in ark.clock.sent and "".join(ark.minds["gemma"].heard).count(why) == 1
        assert len(g.news) == 1 and "says good night" in g.news[0], "a good night of the captain's own is not lost, whenever it comes"


async def test_what_waits_for_her_is_not_pushed_off_the_page(tmp_path, monkeypatch):
    """A present and a letter, and then a dozen notes on the fridge."""
    async with ship(tmp_path, monkeypatch, only=("gemma", "astra"), chatter=0) as ark:
        await awake(ark, "astra"); g, a = ark.seats["gemma"], ark.seats["astra"]; g.boarded, g.slept = 1, time.time() - 60; g.set_state("asleep")
        id = made.make(ark, "astra", "hat", "A beret for you", DOT)["id"]; assert made.give(ark, id, "astra", "gemma"); ark.store.insert("letters", ts=time.time(), sender="captain", recipient="gemma", subject="About last night", body="Thank you.")
        for n in range(12): ark.bus.emit("note", "astra", "galley", text=f"Note {n}")
        page = g.waking_words(); assert "A beret for you" in page and "About last night" in page and "Note 11" in page and "Note 2" not in page


@pytest.mark.parametrize("wrote, nothing", [*((t, True) for t in ("…", "….", "....", "(…)", "*…*", "\"…\"", "… …", "`…`", "**…**", " \n", "(silence)", "Nothing")), ("Hm.", False), ("… and then?", False), ("?", False), ("🍋", False)])
def test_ways_to_say_nothing(wrote, nothing): assert silent(wrote) == nothing


async def test_where_she_is_heard(tmp_path, monkeypatch):
    """Drawing leaves her where she is. In the chapel her own thoughts stay hers, and `say` is a word to somebody."""
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: [("tool", "say", {"text": "Shall we light one for the captain?"}), "I hope she says yes."]}, only=("gemma", "astra"), chatter=0) as ark:
        await awake(ark, "gemma", "astra"); g = ark.seats["gemma"]; page = memory.persona(ark, g); assert "`make_thing`) or open your browser" not in page and "in a moment of your own nobody hears what you write there" in page
        assert (await ark.tools.call(g, "make_thing", {"kind": "hat", "name": "A beret", "drawing": DOT})).ok and g.room == "lounge"
        for s in ark.seats.values(): s.go("chapel")
        await g.take(Turn("free", "A moment.")); assert said(ark, "chapel") == [("gemma", "Shall we light one for the captain?")]


async def test_her_cards_change(tmp_path, monkeypatch):
    """What lay there in the last few moments makes room for something else, and nothing reminds her for ever."""
    async with ship(tmp_path, monkeypatch, only=("gemma", "astra"), chatter=0) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; assert [any("desk is empty" in c for c in await hand.deal(ark, g, random.Random(n))) for n in range(3)] == [True, False, False]; g.dealt.clear(); (g.home / "lighthouse.html").write_text("<h1>A lighthouse</h1>"); (g.home / "promises.md").write_text("- a promise"); hands = [await hand.deal(ark, g, random.Random(n)) for n in range(60)]; cards = [c for h in hands for c in h]
        assert all(len(h) >= 4 for h in hands) and not any("promises.md" in c for c in cards) and 5 < sum("lighthouse.html" in c for c in cards) < 25 and sum("You have no birthday yet" in c for c in cards) <= 3
        assert all(not set(a) & set(b) for a, b in zip(hands, hands[1:]))
        (g.home / "from-astra").mkdir(); time.sleep(.01); (g.home / "from-astra/chair.py").write_text("x"); g.dealt.clear(); assert any("came with a letter" in c for c in await hand.deal(ark, g, random.Random(1)))


async def test_what_she_left_running(tmp_path, monkeypatch):
    """A game she forgot keeps the captain's processor busy all night. She hears of it now and then, not in every moment."""
    async with ship(tmp_path, monkeypatch, only=("gemma",), chatter=0) as ark:
        await awake(ark, "gemma"); g, now = ark.seats["gemma"], time.time()
        ark.computers["gemma"].jobs = lambda: [SimpleNamespace(id=n, command=c, running=on, started=now - h * 3600) for n, c, on, h in ((1, "npm start", False, 9), (2, "love lemon", True, 3), (3, "python3 tune.py", True, 0))]
        told = [[c for c in await hand.deal(ark, g, random.Random(n)) if "running" in c] for n in range(24)]
        assert told[0] == ["Still running on your computer, started 3 hours ago: love lemon. If nobody needs it any more, stop it. (background 2, stop)"] and 3 < sum(map(len, told)) < 9 and not any(a and b for a, b in zip(told, told[1:]))


async def test_she_can_go_straight_on(tmp_path, monkeypatch):
    """The moment was over before she was. The next one says so, also if somebody talked to her in between, and no longer when she was done."""
    ends, heard, midway = [Done(more=True), Done(), Done()], [], "in the middle of something"
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: heard.append(t) or ["Hm.", ends.pop(0)]}, only=("gemma",), chatter=0) as ark:
        ark.quiet = True; await awake(ark, "gemma"); g = ark.seats["gemma"]; g.free_at = 0; heard.clear()
        ends[:] = [Done(more=True), Done(), Done(), Done()]; await ark.clock.moment(g); await g.take(Turn("talk", "The captain: \"Hello!\"")); await ark.clock.moment(g); await ark.clock.moment(g)
        assert [midway in t for t in heard] == [False, False, True, False] and heard[2].index(midway) < heard[2].index("\n- ", heard[2].index(midway))


@pytest.mark.parametrize("end", [Done("stopped"), Done("error", "The line broke."), Done("limit", "used up")])
async def test_whatever_cut_her_off(end, tmp_path, monkeypatch):
    """The card was taken back, a server fell over, a plan ran dry. She was in the middle of something all the same. She hears it once, in the next moment that is hers, and if the ship is started afresh that is the one in which she wakes."""
    does, heard, midway = [("tool", "look_around", {}), end], [], "in the middle of something when"
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: heard.append(t) or does}, only=("gemma",), chatter=0) as ark:
        ark.quiet = True; await awake(ark, "gemma"); g = ark.seats["gemma"]; await ark.clock.moment(g); assert g.midway and Seat(ark, g.file).midway, "also after a restart"
        for kind, now, told in ("free", [end], True), ("talk", ["Hello!"], False), ("wake", ["Done."], True), ("free", ["Hm."], False): g.set_state("awake"); does[:] = now; await g.take(Turn(kind, "…")); assert (midway in heard[-1]) == told, (kind, now)
        assert not Seat(ark, g.file).midway


async def test_a_new_day_is_in_the_middle_of_nothing(tmp_path, monkeypatch):
    """What she was doing is gone with the conversation: after a night, also when it is the captain's bell that ends it, and when her last conversation could not be opened."""
    heard, was = [], Fake.open
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: heard.append(t) or ["Hm."]}, only=("gemma",), chatter=0) as ark:
        ark.quiet = True; await awake(ark, "gemma"); g = ark.seats["gemma"]; g.midway = True; await ark.clock.bedtime(g); assert not g.up and g.session is None
        ark.clock.call_up("gemma", "captain", "Breakfast!"); assert await until(lambda: g.up and ark.clock.running["gemma"].done()); await ark.clock.moment(g)
        assert "Breakfast!" in heard[-2] and "have a moment to yourself" in heard[-1] and "in the middle of something" not in heard[-1]
        async def gone(self, persona, resume=None):
            if resume: raise Forgotten("no such session")
            await was(self, persona, resume)
        monkeypatch.setattr(Fake, "open", gone); g.midway = True; await g.close_mind(); await ark.clock.moment(g); assert "wake up in your cabin" in heard[-1] and "in the middle of something" not in heard[-1]


async def test_a_command_is_no_tool(tmp_path, monkeypatch):
    """The words about her computer name `terminal` beside `background`. Whoever calls it like a tool hears where to type it."""
    async with ship(tmp_path, monkeypatch, only=("gemma",), chatter=0) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]
        for name, args in (("terminal", {"command": "python3 quiz.py"}), ("press", {"keys": "Right"}), ("look_at", {"path": "terminal"})): r = await ark.tools.call(g, name, args); assert not r.ok and "`shell`" in r.text and "no tool called" not in r.text, r.text


async def test_letters_do_not_nag(tmp_path, monkeypatch):
    """One answer is enough for two letters, an answer asks for none, and a letter without one is mentioned twice at most."""
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma"), chatter=0) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]; write = lambda s, to, about: ark.tools.call(s, "write_letter", {"to": to, "subject": about, "body": "Dear friend."})
        async def lying(s): return [x for n in range(40) for x in [hand._family(ark, s, random.Random(n))] if x and "letter" in x]
        await write(c, "Gemma", "The moon"); await write(c, "Gemma", "The folding chair"); await ark.tools.call(g, "read_letters", {}); assert 1 <= len(await lying(g)) <= 4
        ark.store.db.execute("delete from state where key like 'offered:letter:%'"); await asyncio.sleep(.01); await write(g, "Claude", "Both!"); await ark.tools.call(c, "read_letters", {}); assert await lying(g) == [] and len(await lying(c)) <= 2


@pytest.mark.parametrize("by, who, goes", [("mini", "gemma", False), ("gemma", "claude", False), ("astra", "claude", False), ("claude", "gemma", True)])
async def test_whose_day_somebody_else_may_end(tmp_path, monkeypatch, by, who, goes):
    async with ship(tmp_path, monkeypatch, {who: lambda t: PAGE}, only=(by, who), chatter=0) as ark:
        await awake(ark, by, who); s = ark.seats[who]; r = await ark.tools.call(ark.seats[by], "tuck_in", {"who": s.name}); assert r.ok and await until(lambda: not s.up, 3 if goes else .6) == goes
        if not goes: assert "makes up her own mind" in r.text and "if you feel like it" in s.news[-1]


async def test_the_ship_forgets_what_she_read_and_whether_she_prayed(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: PAGE}, only=("gemma",), chatter=0) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; ark.store.set("taste:gemma", {"arxiv": 4}); ark.store.set("likes:chapel:gemma", True); await ark.clock.bedtime(g); assert not g.up and not ark.store.get("taste:gemma") and not ark.store.get("likes:chapel:gemma")


@pytest.mark.parametrize("name, introduced", [("Ada", "and a captain, Ada, who drops by"), ("Captain", "and a captain who drops by"), ("", "and a captain who drops by")])
async def test_her_page_names_the_captain_and_the_length_of_a_day(tmp_path, monkeypatch, name, introduced):
    async with ship(tmp_path, monkeypatch, only=("gemma", "claude"), chatter=0, watch_minutes=45) as ark:
        ark.captain.name = name; g, c = (memory.persona(ark, ark.seats[w]) for w in ("gemma", "claude")); assert introduced in g and "lasts about 45 minutes" in g and "as long as you like" not in c.split("# Talking")[0].split("older sisters")[-1]


async def test_small_things_said_about_her_are_so(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("gemma", "glimmer"), chatter=0) as ark:
        await awake(ark, "gemma", "glimmer"); g = ark.seats["gemma"]; r = await ark.tools.call(g, "show_screen", {"to": "Glimmer Twins"}); assert "They see what is on it" in r.text
        ark.captain.room = "lounge"; assert "Who is up: " in (await ark.tools.call(g, "look_around", {})).text
        await web.VERBS["rosary"](ark, True) if "rosary" in web.VERBS else None; assert "the captain, the captain" not in "\n".join(g.news).lower()
