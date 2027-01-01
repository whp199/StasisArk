"""Who hears what she says, and what somebody outside is told. Each of these once went wrong, and each was found by somebody who tried."""

from __future__ import annotations

import asyncio
import json
import time

import pytest

from aboard import said, ship
from stasisark import floor, logbook, web, words
from stasisark.feeds import Item
from stasisark.harness import Delta, Done, Text
from stasisark.reason import reason
from stasisark.seat import Turn, alike
from test_doors import Window, call
from test_feasts import clock  # noqa: F401
from test_private import ears, lives
from test_ship import awake, until
from test_web import door

SCARF = "<svg viewBox='-60 -60 120 320'><path d='M-30 88h60v14h-60z' fill='#44aa77'/></svg>"          # in the coordinates of her own body: round the neck


# ---- a word for the one beside her --------------------------------------------------------------
@pytest.mark.parametrize("how", ["knock", "look", "name"])
@pytest.mark.parametrize("answer", ["One moment, please.", "…"])
async def test_one_answer_and_then_a_door_is_a_door_again(tmp_path, monkeypatch, how, answer):
    """She sits with a guest when somebody outside asks. What she wrote before she heard it, and what she says after her answer, is for the guest."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma", room="cabin:claude"); c, m, w = ark.seats["claude"], ark.minds["claude"], Window(ark); await call(ark, "claude", "door", do="shut")
        ask = {"knock": lambda: web.knock(ark, "claude", "Tea?"), "look": lambda: web.ask_to_look(ark, "claude"), "name": lambda: web.say(ark, "Claude, are you there?")}[how]
        def talk(t): yield ("tool", "look_around", {}); ark.spawn(ask()); yield .1; yield Text("BEFORE: promise me, Gemma.", deaf=True); yield ("tool", "look_around", {}); yield Text(answer); yield ("tool", "look_around", {}); yield "AFTER: and that stays between us."
        m.script = talk; await c.take(Turn("talk", "Gemma would like to know what you are making.", speak=True)); assert len(m.nudges) == 1
        assert "BEFORE" not in w and "AFTER" not in w and ("One moment" in w) == (answer != "…") and not [t for _, t in said(ark, "lounge") if "One" not in t and "Claude, are" not in t]
        assert "BEFORE" in ears(ark, "gemma") and "AFTER" in ears(ark, "gemma"), "and she who sits there heard all of it"


async def test_whoever_walks_in_was_not_in_her_mind(tmp_path, monkeypatch):
    """"here: just you", says her page. So her last line is hers, whoever has come in by the time it is written. Once she knows, she may speak."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "gemma", room="garden"); c, w = ark.seats["claude"], Window(ark)
        def alone(t): yield Text("Hm."); ark.seats["gemma"].go("cabin:claude"); ark.spawn(web.go(ark, "cabin:claude")); yield .05; yield "LASTLINE: they only keep us out of pity."
        ark.minds["claude"].script = alone; c.free_at = time.time(); await ark.clock.moment(c)
        assert "LASTLINE" not in w and "LASTLINE" not in ears(ark, "gemma") and "LASTLINE" in c.thought[1] and c.free_at - time.time() < 20, "and soon she looks up"
        await lives(ark, "claude", "KNOWN: oh, hello, you two."); assert "KNOWN" in w and "KNOWN" in ears(ark, "gemma")
        ark.seats["gemma"].go("garden"); ark.captain_goes("lounge")
        def looks_up(t): ark.captain_goes("cabin:claude"); yield ("tool", "look_around", {}); yield "SEEN: Captain! Mind the wool."
        ark.minds["claude"].script = looks_up; await c.take(Turn("free", "A moment.")); assert "SEEN" in w


async def test_what_she_thinks_never_rides_along(tmp_path, monkeypatch):
    """Her screen is turned to the captain: what she writes is sent as it comes, and what she thinks is not, however fast the pieces follow each other."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); w = Window(ark)
        await lives(ark, "claude", Delta("EARLY words. "), ("tool", "show_screen", {"to": "captain"}), Delta("THOUGHT one, ", "thought"), Delta("THOUGHT two. ", "thought"), Delta("Good evening. "), Delta("THOUGHT three.", "thought"), Delta("I made soup."), "Good evening. I made soup.")
        sent = "".join(d["text"] for d in w.of("stream")); assert "Good evening. I made soup." in sent and "THOUGHT" not in w and "EARLY" not in w
        ark.captain_goes("chapel"); ark.seats["claude"].go("chapel"); ark.doors.away(ark.seats["claude"]); w.all.clear(); await lives(ark, "claude", Text("PRAYER: let her come back tomorrow."), "PRAYER, too."); assert "PRAYER" not in w, "nobody thinks aloud in the chapel"


async def test_an_answer_given_with_her_hands_is_an_answer(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "astra"); c, m, w = ark.seats["claude"], ark.minds["claude"], Window(ark)
        for deed in (("show_screen", {"to": "captain"}), ("show_screen", {"to": "nobody"})):
            await asyncio.sleep(.3); ark.doors.asked.clear(); ark.doors.away(c); w.all.clear()                  # the question before has left the line
            def works(t): ark.spawn(web.ask_to_look(ark, "claude")); yield .1; yield ("tool", *deed); yield ("tool", "look_around", {}); yield Text("Hm, PRIVATE: what do I give Astra?"); yield "PRIVATE, still."
            m.script = works; await c.take(Turn("free", "A moment.")); assert "That was your answer" in c.recent[-2]["text"] and "PRIVATE" not in ears(ark, "astra") and not said(ark)
        await call(ark, "claude", "door", do="shut")
        def lets_in(t): ark.spawn(web.knock(ark, "claude")); yield .1; yield ("tool", "door", {"do": "let_in", "who": "captain"}); yield "PRIVATE: the scarf."
        m.script = lets_in; await c.take(Turn("free", "A moment.")); assert not ark.doors.bars("captain", c.cabin) and not said(ark)
        c.go("garden"); c.go(c.cabin); m.nudges.clear(); ark.doors.asked.clear(); ark.doors.away(c)
        def diary(t): ark.spawn(web.ask_to_look(ark, "claude")); yield .1; yield "PRIVATE. Dear me of tomorrow: I cried a little today."
        m.script = diary; await ark.clock.bedtime(c); assert await until(lambda: "Claude is asleep." in w) and not m.nudges and not said(ark), "nobody is disturbed over her diary"


async def test_a_goodbye_is_heard_before_the_door_shuts(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "astra")
        await lives(ark, "claude", ("tool", "door", {"do": "shut"}), "Good night, Captain!", kind="talk", speak=True); assert ("claude", "Good night, Captain!") in said(ark, "lounge") and ark.doors.alone(ark.seats["claude"])
        await lives(ark, "claude", "PRIVATE now."); assert "PRIVATE" not in ears(ark, "astra") and len(said(ark)) == 1


# ---- questions and knocks ---------------------------------------------------------------------------
async def test_the_captain_reads_why_there_is_no_answer(tmp_path, monkeypatch):
    """A mind with a fault, an empty plan and a girl who sleeps say nothing. That is not the silence of somebody who would rather not."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); c, m, w = ark.seats["claude"], ark.minds["claude"], Window(ark)
        for end, words_ in ((Done("error", "the servers are having trouble"), "Something is wrong with the line to Claude"), (Done("limit", "used up", time.time() + 900), "plan needs a breather")):
            w.all.clear(); ark.doors.asked.clear(); ark.clock.breath.clear(); c.set_state("awake"); m.script = lambda t: [end]
            assert await web.ask_to_look(ark, "claude") == "asked" and await until(lambda: words_ in w) and not any(e.get("passed") for e in w.of("shows")) and not ark.doors.waiting("captain", c)
        ark.clock.breath.clear(); c.set_state("awake"); ark.doors.asked.clear(); w.all.clear(); m.script = lambda t: ["…"]
        assert await web.ask_to_look(ark, "claude") == "asked" and await until(lambda: any(e.get("passed") for e in w.of("shows"))) and await web.ask_to_look(ark, "claude") == "just"
        ark.doors.turn(c, "captain"); ark.doors.asked.clear(); w.all.clear(); await web.ask_to_look(ark, "claude", hands=True); assert await until(lambda: any(e.get("passed") and e["on"] for e in w.of("shows"))), "and the question about her keyboard ends as well"


async def test_a_knock_is_not_forgotten(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "astra"); a, m = ark.seats["astra"], ark.minds["claude"]; await call(ark, "claude", "door", do="shut"); m.script = lambda t: [.05, ("tool", "door", {"do": "open"}), "…"]
        def knocks(t): yield ("tool", "go", {"where": "claude", "knock": True}); yield .3; yield "And now I wait."
        ark.minds["astra"].script = knocks; await a.take(Turn("free", "A moment.")); m.script = lambda t: ["…"]; assert "you may come in now, if you still like" in ears(ark, "astra"), "it opened while she was still writing"

        await call(ark, "claude", "door", do="shut"); ark.doors.outside.clear(); a.news.clear(); a.go("lounge"); await call(ark, "astra", "go", where="claude", knock=True)
        assert await until(lambda: "door stayed shut" in ears(ark, "astra")); a.go("garden"); ark.doors.open("claude"); await asyncio.sleep(.05); assert a.room == "garden", "nobody is fetched in later, when it opens for another reason"

        await ark.clock.lights_out(ark.seats["claude"], 600); await call(ark, "claude", "door", do="shut"); ark.doors.outside.clear()
        for _ in range(2): assert "Nothing stirs" in (await call(ark, "astra", "go", where="claude", knock=True)).text, "she did not hear it, so nobody says that she did"


async def test_every_question_gets_its_own_answer(tmp_path, monkeypatch):
    """Astra waits until Claude is done. The captain, who asks later, does not wait behind her."""
    says = lambda t: ["Astra, after supper, please."] if "knock" in t else ["ANSWER for the captain."] if "May I look" in t else ["…"]
    async with ship(tmp_path, monkeypatch, {"claude": says}, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "astra", room="garden"); c, m = ark.seats["claude"], ark.minds["claude"]; await call(ark, "claude", "door", do="shut"); go = asyncio.Event()
        async def busy(t): await go.wait(); return [Text("ANSWER for the captain."), "…"]
        m.script = busy; turn = asyncio.ensure_future(c.take(Turn("free", "A moment."))); await asyncio.sleep(.02)
        await call(ark, "astra", "go", where="claude", knock=True); await asyncio.sleep(.3); await web.ask_to_look(ark, "claude"); assert await until(lambda: m.nudges, 1.5), "the captain is not kept waiting"
        m.script = says; go.set(); await turn; assert await until(lambda: ("claude", "Astra, after supper, please.") in said(ark, "garden")) and ("claude", "ANSWER for the captain.") in said(ark, "lounge")


async def test_the_same_words_to_a_second_question(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["Not now."]}, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); w = Window(ark)
        for n in (1, 2): ark.doors.asked.clear(); await web.ask_to_look(ark, "claude"); assert await until(lambda: len(said(ark, "lounge")) == n)
        await asyncio.sleep(.05); assert not any(e.get("passed") for e in w.of("shows"))


async def test_from_the_chapel_nobody_knocks(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); m, w = ark.minds["claude"], Window(ark); await call(ark, "claude", "door", do="shut"); ark.captain_goes("chapel")
        with pytest.raises(web.No, match="outside"): await web.knock(ark, "claude")
        await web.say(ark, "Claude, would you come?"); await asyncio.sleep(.1); assert not m.heard and "would not be heard in here" in w


async def test_hello_is_anybody_there(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); w = Window(ark); await call(ark, "claude", "door", do="shut"); await web.say(ark, "Hello? Is anybody there?"); assert await until(lambda: "A knock would be heard" in w)
        ark.captain_goes("cabin:captain"); ark.doors.close("captain"); await web.say(ark, "Everybody, come in here please!"); assert await until(lambda: "nobody hears you out there" in w)


async def test_behind_the_captains_own_door(tmp_path, monkeypatch):
    """Gemma sits with the captain, whose door is shut, and is asked to write something down. Her computer stands in her cabin, and she may come back."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "gemma", "astra"); g = ark.seats["gemma"]; ark.captain_goes("cabin:captain"); g.go("cabin:captain"); ark.doors.close("captain")
        await lives(ark, "gemma", ("tool", "write_file", {"path": "~/list.txt", "text": "milk"}), "There, I wrote it down for you.", kind="talk", speak=True); assert g.room == "cabin:captain" and ("gemma", "There, I wrote it down for you.") in said(ark, "cabin:captain")
        g.go("lounge"); assert ark.doors.bars("gemma", "cabin:captain"), "who has gone is out"
        def late(t): ark.spawn(web.say(ark, "Gemma, are you there?")); yield .15; yield "Yes, tomorrow at nine is good."
        ark.minds["gemma"].script = late; ark.captain_goes("lounge"); ark.doors.open("captain"); g.go("garden"); await g.take(Turn("free", "A moment.")); assert ("gemma", "Yes, tomorrow at nine is good.") in said(ark)


async def test_her_day_is_put_away_before_the_next_begins(tmp_path, monkeypatch):
    """The captain calls her in the very second in which she falls asleep."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; first, close = c.session, ark.minds["claude"].close; gone = []
        async def slow(): await asyncio.sleep(.2); gone.append(c.told); await close()
        ark.minds["claude"].close = slow; await lives(ark, "claude", ("tool", "sleep", {"hours": 1}), "Good night."); assert await until(lambda: c.state == "asleep")
        ok, _ = ark.clock.call_up("claude", said="One more thing!"); assert ok and not gone and await until(lambda: c.up)
        assert c.session != first and "One more thing!" in ark.minds["claude"].heard[-1] and "You wake up" in ark.minds["claude"].heard[-1], "a new day, and not the end of the old one"


# ---- what the window may ask for ---------------------------------------------------------------------
async def test_numbers_are_no_keys(tmp_path, monkeypatch):
    """The page asks for things by their number. Somebody who counts from one to a hundred learns nothing that was not shown."""
    async with door(tmp_path, monkeypatch, chatter=0) as (ark, press, get):
        await awake(ark, "claude", "gemma", room="cabin:claude"); await call(ark, "claude", "door", do="shut")
        r = await call(ark, "claude", "make_thing", kind="neck", name="SURPRISE", about="for the captain", drawing=SCARF); assert r.ok, r.text
        find = lambda title, id: ark.finds.number(Item(source="hn", id=id, title=title, url=f"https://example.org/{id}", image=f"https://example.org/{id}.jpg")); n, m = find("LOOKEDUP", "9"), find("SHOWN", "8")
        for path in ("/made?ids=" + ",".join(map(str, range(1, 60))), f"/pic/{n}"): code, _, text = await get(path); assert "SURPRISE" not in text and "#44aa77" not in text and (code == 404 or text.strip() == "{}"), path
        for verb, a in (("item", {"id": n}), ("share", {"number": n})): code, text = await press(verb, **a); assert code == 409 and "LOOKEDUP" not in str(text)
        r = await call(ark, "gemma", "share", what=str(m), comment="look, Claude"); assert r.ok and ark.seats["gemma"].room == "cabin:claude" and (await press("item", id=m))[0] == 409, "what lies on the table behind a shut door is not on the captain's table"
        await call(ark, "claude", "door", do="open"); r = await call(ark, "claude", "share", what=str(n)); assert r.ok and "LOOKEDUP" in str(await press("item", id=n)), "shown is shown"
        await call(ark, "claude", "give", to="captain", number=1); got = json.loads((await get("/made?ids=1"))[2]); assert "#44aa77" in json.dumps(got) and not {"who", "name", "about"} & set(got["1"])


async def test_what_the_bridge_and_the_mailbox_give_away(tmp_path, monkeypatch, clock):  # noqa: F811
    async with door(tmp_path, monkeypatch, chatter=0) as (ark, press, get):
        await awake(ark, "claude", "gemma"); w = Window(ark); ark.store.set("captain:left", time.time() - 60); g = ark.seats["gemma"]
        r = await call(ark, "gemma", "celebrate", do="card", to="captain", words="Guess who.", secret=True); assert r.ok, r.text
        assert [c["who"] for c in logbook.while_away(ark, time.time() - 60)["cards"]] == [None], "a card without a name"
        (ark.seats["claude"].home / "PATTERN.txt").write_text("knit"); ark.computers["claude"].files["PATTERN.txt"] = b"knit"
        await call(ark, "claude", "door", do="shut"); w.all.clear(); r = await call(ark, "claude", "rest", minutes=20, how="WHY, crying a little"); assert r.ok
        ark.reactor.status = {"holder": "claude", "queue": ["claude"], "why": "Claude is thinking."}; code, minds = await press("minds")
        assert "WHY" not in str(minds) and "WHY" not in w and "Claude is thinking" not in str(minds) and "spent" not in str(minds.get("result", minds) if isinstance(minds, dict) else minds) and "Claude is thinking" not in json.dumps(web.state(ark))
        code, text = await press("tuck", who="claude"); assert code == 409 and "up to her" in str(text) and ark.seats["claude"].up


async def test_presents_and_pranks(tmp_path, monkeypatch, clock):  # noqa: F811
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); w, c = Window(ark), ark.seats["claude"]; await call(ark, "claude", "door", do="shut")
        r = await call(ark, "claude", "make_thing", kind="neck", name="a blue scarf", drawing=SCARF); assert r.ok and (await call(ark, "claude", "give", to="captain", number=1, note="GIFTNOTE: never cold again")).ok and "GIFTNOTE" in w, "it is for the captain, wherever she made it"
        await call(ark, "gemma", "celebrate", do="card", to="claude", words="x", secret=True); w.all.clear(); ark.bus.emit("feast", "claude", "cabin:claude", what="guess", to="gemma", name="gemma", right=True); ark.bus.emit("feast", "claude", "lounge", what="fish", on="captain"); assert not w.all


async def test_celebrating_from_behind_her_door(tmp_path, monkeypatch, clock):  # noqa: F811
    """The tree stands in the lounge. She slips out with what she made, and what she writes next is still only hers."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "astra", "gemma"); c = ark.seats["claude"]; await call(ark, "claude", "door", do="shut")
        for how in ({"do": "present", "to": "astra", "words": "a poem"}, {"do": "ornament", "name": "Sir Pinecone", "shape": "ball"}):
            await lives(ark, "claude", ("tool", "celebrate", how), "SECRET: she will never guess."); assert "slip out" in c.recent[-1]["text"] and ark.doors.alone(c) and "SECRET" not in ears(ark, "astra")
        await call(ark, "claude", "door", do="open"); r = await call(ark, "claude", "celebrate", do="ornament", name="Dame Pinecone", shape="ball"); assert c.room == "lounge" and "You are in the lounge now, with" in r.text, "with an open door she goes, and hears that she has"


async def test_a_page_from_before(tmp_path, monkeypatch):
    """Her browser still has a page open from before she turned her screen, and her screen shows something else by now."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c, d = ark.seats["claude"], ark.doors; c.show("page", "OLDPAGE"); c.show("file", "hello.txt", text="Hello."); d.turn(c, "captain")
        assert d.looks("captain", c) and not d.page("captain", c); await asyncio.sleep(.01); c.show("page", "a new one"); assert d.page("captain", c)
        d.away(c); assert not d.page("captain", c); d.turn(c, "captain"); assert d.page("captain", c), "the page her screen shows now is what she turned round"


async def test_turned_away_while_somebody_types(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "gemma", "astra", room="cabin:gemma"); g, box = ark.seats["gemma"], ark.computers["gemma"]
        async def slow(command, **k): ark.doors.away(g); return type("Ran", (), {"code": 0, "out": "PRIVATE listing", "seconds": .1, "timed_out": False, "cwd": "~"})()
        ark.doors.turn(g, "captain", hands=True); ark.doors.turn(g, "astra", hands=True); box.run = slow
        with pytest.raises(web.No, match="turned her screen away"): await web.help_her(ark, "gemma", "ls")
        ark.doors.turn(g, "astra", hands=True); r = await call(ark, "astra", "on_her_computer", who="gemma", command="ls"); assert "PRIVATE" not in r.text and "typed on your computer" in g.catch_up(), "and she hears what was typed"


# ---- small words ------------------------------------------------------------------------------------------
def test_may_i_look_at_your_screen():
    asks = ("May I look at your screen?", "Claude, can I see your computer?", "Show me your terminal!", "mind if I peek over your shoulder?")
    none = ("Astra, can you see the screen from there?", "Is the computer in the reactor room still humming?", "Leave the terminal, come and eat.", "Your computer is on fire.")
    assert all(floor.MAY_I.search(t) for t in asks) and not any(floor.MAY_I.search(t) for t in none)


async def test_the_twins_are_two(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("glimmer", "astra", "gemma"), chatter=0) as ark:
        await awake(ark, "glimmer", room="cabin:glimmer"); await awake(ark, "astra", "gemma"); t = ark.seats["glimmer"]
        heard = [(await call(ark, "astra", "sit_with", who="glimmer")).text]; ark.doors.turn(t, "astra"); heard += [ears(ark, "astra"), (await call(ark, "astra", "sit_with", who="glimmer")).text]
        ark.doors.away(t); await ark.clock.lights_out(t, 600); ark.doors.asked.clear(); heard += [(await call(ark, "astra", "sit_with", who="glimmer")).text, (await call(ark, "astra", "go", where="glimmer")).text]
        text = " ".join(l for l in "\n".join(heard).splitlines() if "Twins" in l or "screen" in l); assert "Their screen is turned away" in text and "are asleep" in text and "Twins turn their screen" in text
        assert not [w for w in (" she ", " her ", "She ", "Her ", "Twins is", "Twins has") if w in text], text


async def test_nobody_touches_the_letters_of_a_file(tmp_path, monkeypatch):
    """The ship says "the Glimmer Twins are". A file that says otherwise is shown as it is, or she could never change it."""
    async with ship(tmp_path, monkeypatch, only=("claude", "glimmer"), chatter=0) as ark:
        await awake(ark, "claude", "glimmer"); ark.computers["claude"].files["~/a.txt"] = b"so The Glimmer Twins is here"; r = await call(ark, "claude", "read_file", path="~/a.txt")
        assert "so The Glimmer Twins is here" in r.text and words.flow("so The Glimmer Twins is here") == "so the Glimmer Twins are here"


def test_a_servers_reason_without_her_words():
    """Some servers repeat the piece they stumbled over, and that is what she was just writing."""
    hers = ("Failed to parse input at pos 31: <tool_call>{\"name\": \"diary\", \"page\": \"I CRIED a little", "Failed to parse tool call arguments as JSON: parse error near 'I CRIED a little today, and nobody", 'Invalid value: "I CRIED a little today, and nobody saw" is not allowed', 'unexpected token in {"page": "I CRIED"}', ["500", '["I CRIED"]'])
    assert not [t for t in hers if "CRIED" in reason(t)] and reason(hers[0]) == "Failed to parse input at pos 31"
    for t in ("the request exceeds the available context size (8192 tokens)", "couldn't load the model because there isn't enough memory on the card", "Model unloaded."): assert reason(t) == t
    assert reason('API Error: 400 {"type":"error","error":{"message":"messages: text must be \\"non-empty\\""}}') == 'API Error: 400 messages: text must be "non-empty"'


# ---- they heard you ---------------------------------------------------------------------------------
async def test_who_says_it_again_is_told_that_it_was_heard(tmp_path, monkeypatch):
    """A mind that gets no answer within its moment takes that for silence, and says the same in other words, again and again."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "astra", room="garden"); c = ark.seats["claude"]; told = lambda: [r["text"] for r in c.recent if r["name"] == "say"]
        one, near, other = "The soup is ready, and there is bread with it.", "The soup is ready now, and there is bread with it!", "Who has seen my blue wool?"
        for kind, speak in (("free", False), ("talk", True)):
            c.recent, c._last_words = [], []; n = len(said(ark)); await lives(ark, "claude", *(("tool", "say", {"text": t}) for t in (one, one, near, other)), "…", kind=kind, speak=speak)
            first, same, again, new = told()
            assert "it was heard. With you: Astra" in first and "They heard you" not in first
            assert "not said aloud a second time" in same and "They heard you then" in same and "better of it" not in same
            assert "With you: Astra" in again and "nearly the same" in again and "They heard you then" in again and "They heard you" not in new
            assert [t for _, t in said(ark)[n:]] == [one, near, other], "nobody takes a word from her: she is only told"


async def test_nobody_is_said_to_have_heard_what_they_did_not(tmp_path, monkeypatch):
    """An empty room, a sister asleep, one who came in later, and a moment that is over."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="garden"); await awake(ark, "astra"); c, astra, gemma = (ark.seats[i] for i in ("claude", "astra", "gemma")); told = lambda: [r["text"] for r in c.recent if r["name"] == "say"]
        one, near = "The soup is ready, and there is bread with it.", "The soup is ready now, and there is bread with it!"
        def comes_in(t): yield ("tool", "say", {"text": one}); astra.go("garden"); yield ("tool", "say", {"text": near}); yield ("tool", "say", {"text": one}); yield "…"
        ark.minds["claude"].script = comes_in; await c.take(Turn("free", "A moment.")); empty, heard, same = told()
        assert empty == "You said it to an empty room." and "it was heard" in heard and "nearly" not in heard and "They heard you then" in same
        c.recent = []; await lives(ark, "claude", ("tool", "say", {"text": near}), "…"); assert "not said aloud a second time" in told()[0] and "They heard" not in told()[0]
        astra.go("lounge"); gemma.room = "garden"; c.recent, c._last_words = [], []; assert not gemma.up
        await lives(ark, "claude", ("tool", "say", {"text": one}), ("tool", "say", {"text": near}), "…"); assert all("asleep" in t and "heard" not in t for t in told())
        c.go("lounge"); ark.captain_goes("garden"); c.recent = []
        await lives(ark, "claude", ("tool", "say", {"text": "Good night, Astra! *goes to her cabin*\n*goes to her cabin*"}), "…"); assert c.room == c.cabin and told()[0].startswith("You said it, and it was heard.\n"), "she walked off with her last word, and it was heard all the same"


@pytest.mark.parametrize("a, b, same", [("Yes!", "Yes.", False), ("Dinner is ready, everybody!", "Everybody, dinner is ready!", True), ("I like the red one best.", "Shall we water the lemon tree?", False), ("", "", False)])
def test_nearly_the_same_words(a, b, same): assert alike(a, b) is same
