"""What she had begun to write when somebody reached her, and where a deed or an answer has taken her. A sentence belongs to those she wrote it for, whatever happens while she writes it."""

from __future__ import annotations

import asyncio
import time

import aiohttp
import pytest

from aboard import said, ship
from stasisark import logbook, web
from stasisark.config import Endpoint, Mind
from stasisark.endpoints import Endpoints
from stasisark.feeds import Item
from stasisark.harness import Done, Text, agy, claude, codex, loop
from stasisark.harness.cell import Telling
from stasisark.mcp import _in_order
from stasisark.seat import Turn
from test_doors import Window, call
from test_feasts import clock  # noqa: F401
from test_heard import SCARF
from test_private import ears, lives
from test_ship import awake, until
from tests.mocks.openai_like import OpenAILike, Row, say, wait

BEFORE = "BEFORE: between us, Astra, it is a lamp."
ASKS = {"knock": lambda ark, who: web.knock(ark, who, "Tea?"), "look": lambda ark, who: web.ask_to_look(ark, who), "name": lambda ark, who: web.say(ark, f"{ark.name_of(who)}, are you hungry?")}


# ---- every kind of mind --------------------------------------------------------------------------
@pytest.mark.parametrize("how", ["knock", "look", "name"])
async def test_while_her_server_is_still_writing(tmp_path, monkeypatch, how):
    """Gemma's own harness, with a stand-in server. She tells Astra something, and the captain asks from the lounge before the sentence has arrived."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark, aiohttp.ClientSession() as ark.http, OpenAILike("basalt", Gemma=Row(loaded=True, efforts=["none", "low", "high"])) as server:
        ark.endpoints = Endpoints(ark); ark.reactor.Busy = loop.ReactorBusy; ark.reactor.wanted = lambda who: False; ark.config.endpoints.clear(); ark.config.endpoints["home"] = Endpoint("home", server.kind, server.base, gpu=True, key_env="NOT_A_KEY")
        make, g = __import__("stasisark.seat").seat.harness.make, ark.seats["gemma"]; g.file.mind = Mind("loop", next(iter(server.models)), "low", "home", {})
        monkeypatch.setattr("stasisark.seat.harness.make", lambda a, seat, mind: loop.Loop(a, seat, mind) if seat is g else make(a, seat, mind))
        g.boarded = time.time(); g.told = True; g.set_state("awake"); g.free_at = time.time() + 999; home = "garden" if how == "name" else g.cabin; g.go(home); await awake(ark, "astra", room=home); await awake(ark, "claude")
        if how != "name": ark.doors.close("gemma")
        server.answers = [[*wait(.4), *say(BEFORE)], say("One moment, Captain."), say("…")]
        t = asyncio.ensure_future(g.take(Turn("talk", 'Astra: "What are you making?"', speak=True))); await asyncio.sleep(.2); await ASKS[how](ark, "gemma"); r = await t; assert r.reason == "end", r.error
        assert await until(lambda: ("gemma", "One moment, Captain.") in said(ark, "lounge")) and said(ark, home) == [("gemma", BEFORE)] and "BEFORE" in ears(ark, "astra") and "BEFORE" not in ears(ark, "claude")
        await g.close_mind()


def test_what_she_wrote_comes_before_what_she_reads(ark):
    """Claude Code and Codex report that they have taken up what was slipped in. What was written until then is told first, and as something she wrote without knowing."""
    seat = ark.seats["claude"]; take = lambda h, m: [(s.text, s.deaf) for s in h.hear(m, h._tell) if isinstance(s, Text)]
    c = claude.ClaudeCode(ark, seat, Mind("claude", "opus")); c._tell, c._listening = Telling(lambda: c.unheard), True
    assert take(c, {"type": "assistant", "message": {"content": [{"type": "text", "text": BEFORE}]}}) == [] and not c.unheard
    c._unread["u1"] = []; assert c.unheard and take(c, {"type": "command_lifecycle", "state": "started", "command_uuid": "u1"}) == [(BEFORE, True)] and not c.unheard
    x = codex.Codex(ark, seat, Mind("codex", "gpt")); x._tell, x._listening, x._turn = Telling(lambda: x.unheard), True, "t"; item = lambda **i: {"turnId": "t", "item": i}
    assert take(x, {"method": "item/completed", "params": item(type="agentMessage", text=BEFORE)}) == []
    x._unread["u1"] = []; assert x.unheard and take(x, {"method": "item/started", "params": item(type="userMessage", clientId="u1")}) == [(BEFORE, True)] and not x.unheard


def test_agy_says_late_that_a_message_is_over(ark):
    a = agy.Antigravity(ark, ark.seats["claude"], Mind("agy", "gemini")); assert not a.unheard, "her program has ended, and nobody asks a child that is gone"
    a.child = type("Child", (), {"prompts": {1}})(); a._tell = Telling(lambda: a.unheard); piece = lambda id, text: {"method": "session/update", "params": {"update": {"sessionUpdate": "agent_message_chunk", "messageId": id, "content": {"text": text}}}}
    take = lambda m: [(s.text, s.deaf) for s in a.hear(m, a._tell) if isinstance(s, Text)]
    assert take(piece("m1", BEFORE)) == [] and not a.unheard; a.child.prompts.add(2); a._slipped = 1; assert a.unheard
    a.child.prompts.discard(1); assert take({"method": "answered", "params": {"last": False, "error": None}}) == [] and a.unheard, "the first prompt is answered, and her sentence is still on its way"
    assert take(piece("m2", "One moment, ")) == [(BEFORE, True)] and not a.unheard, "and out it comes when the next one begins"


# ---- called over -------------------------------------------------------------------------------------
@pytest.mark.parametrize("answer", ["Yes, very!", "…"])
async def test_her_answer_takes_her_over(tmp_path, monkeypatch, answer):
    """She builds a snowman with Astra, and the captain calls from the lounge. She goes when she answers, and hears where she is. Or she stays."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "astra", room="garden"); await awake(ark, "gemma"); c, m, w = ark.seats["claude"], ark.minds["claude"], Window(ark)
        def talk(t): ark.spawn(ASKS["name"](ark, "claude")); yield .1; yield Text(BEFORE, deaf=True); yield Text(answer); yield ("tool", "look_around", {}); yield "AFTER: now the carrot."
        m.script = talk; await c.take(Turn("talk", 'Astra: "What are you making?"', speak=True)); stays = answer == "…"
        assert "calls you over to the lounge" in m.nudges[0] and "from then on you are there" in m.nudges[0] and "BEFORE" in ears(ark, "astra") and "BEFORE" not in ears(ark, "gemma")
        if stays: assert c.room == "garden" and "AFTER" in ears(ark, "astra") and "Claude heard you, and stays where she is." in w and "(You are in" not in c.recent[-1]["text"]
        else: assert c.room == "lounge" and "Yes, very!" in ears(ark, "gemma") and "(You are in the lounge now, with the captain and Gemma-chan.)" in c.recent[-1]["text"]


@pytest.mark.parametrize("then", ["Here I am again.", "…"])
async def test_she_has_gone_to_tell_the_others(tmp_path, monkeypatch, then):
    """The captain speaks to her, and she walks off to fetch somebody before she answers. What she says over there is heard over there, and the captain still gets an answer."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); await awake(ark, "astra", room="garden"); c, m = ark.seats["claude"], ark.minds["claude"]; rooms = []
        def talk(t):
            ark.spawn(ASKS["name"](ark, "claude")); yield .2; yield ("tool", "go", {"where": "the garden"}); rooms.append(c.recent[-1]["text"]); yield ("tool", "say", {"text": "Astra, come along!"}); rooms.extend((c.room, c.recent[-1]["text"]))
            yield ("tool", "say", {"text": "There is cake.", "to": "Astra"}); rooms.append(c.room); yield Text(then)
        m.script = talk; await c.take(Turn("free", "A moment.")); went, room, heard, still = rooms
        assert len(m.nudges) == 1 and room == still == "garden" and said(ark, "garden") == [("claude", "Astra, come along!"), ("claude", "There is cake.")]
        assert all("still waits for an answer in the lounge" in x and "What you write last is heard here" not in x for x in (went, heard))
        if then == "…": assert c.room == "garden" and ("claude", "…") not in said(ark)
        else: assert c.room == "lounge" and ("claude", then) in said(ark, "lounge")


async def test_a_word_to_somebody_beside_her_first(tmp_path, monkeypatch):
    """Called over, she has a word with Astra before she goes. That answers nobody, and what she is told about her next words is true."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "astra", room="garden"); c, m = ark.seats["claude"], ark.minds["claude"]; told = []
        def talk(t):
            ark.spawn(ASKS["name"](ark, "claude")); yield .2; yield ("tool", "say", {"text": "Keep my place.", "to": "Astra"}); told.append(c.recent[-1]["text"])
            yield ("tool", "say", {"text": "Back in a minute!"}); told.append(c.room); yield "Here I am."
        m.script = talk; await c.take(Turn("free", "A moment.")); assert "`say` is for the room you are in" in told[0] and told[1] == "garden"
        assert [t for _, t in said(ark, "garden")] == ["Keep my place.", "Back in a minute!"] and c.room == "lounge" and ("claude", "Here I am.") in said(ark, "lounge")


async def test_a_word_for_the_captain_goes_to_the_captain(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); await awake(ark, "astra", room="garden"); c, m = ark.seats["claude"], ark.minds["claude"]
        def talk(t): ark.spawn(ASKS["name"](ark, "claude")); yield .2; yield ("tool", "go", {"where": "the garden"}); yield ("tool", "say", {"text": "Yes, very!", "to": "captain"}); yield "…"
        m.script = talk; await c.take(Turn("free", "A moment.")); assert c.room == "lounge" and ("claude", "Yes, very!") in said(ark, "lounge") and not said(ark, "garden")


async def test_alone_she_sets_out_at_once(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "gemma"); c, m, w = ark.seats["claude"], ark.minds["claude"], Window(ark); rooms = []
        def writes(t): ark.spawn(ASKS["name"](ark, "claude")); yield .2; rooms.append(c.room); yield Text("ALONE: I hope nobody notices.", deaf=True); yield "Here I am!"
        m.script = writes; await c.take(Turn("free", "A moment.")); assert "and you go over to the lounge" in m.nudges[0] and rooms == ["lounge"] and "Here I am!" in w and "ALONE" not in w and "ALONE" not in ears(ark, "gemma")


async def test_her_program_has_only_just_begun(tmp_path, monkeypatch):
    """For a moment nothing can be slipped in. The captain's question waits so long, and is not lost."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c, m = ark.seats["claude"], ark.minds["claude"]; deaf, nudge = time.time() + .5, m.nudge
        async def not_yet(text, images=()): return time.time() > deaf and await nudge(text, images)
        m.nudge = not_yet; m.script = lambda t: [1, "Yes, very!"]; t = asyncio.ensure_future(c.take(Turn("free", "A moment."))); await asyncio.sleep(.05); await ASKS["name"](ark, "claude"); await t
        assert len(m.nudges) == 1 and ("claude", "Yes, very!") in said(ark)


async def test_a_word_put_on_the_table_without_words(tmp_path, monkeypatch):
    """An hour ago the captain asked Gemma something. Now a link lands on the table. Nobody is asked the old question again."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "astra"); a, m = ark.seats["astra"], ark.minds["astra"]; ark.floor.scene("lounge").asked = "OLDQUESTION"; m.script = lambda t: [.3, "…"]
        t = asyncio.ensure_future(a.take(Turn("free", "A moment."))); await asyncio.sleep(.05); n = ark.finds.number(Item(source="hn", id="1", title="A whale", url="https://example.org/1")); ark.finds.leafed.add(n); await web.share(ark, number=n); await t; await asyncio.sleep(.1); assert "A whale" in ears(ark, "astra") and "OLDQUESTION" not in ears(ark, "astra")


# ---- a door that was let be ----------------------------------------------------------------------------
async def test_and_that_is_that(tmp_path, monkeypatch):
    """The knock itself begins the moment. She lets it pass with …, and goes on with whoever is with her."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma", room="cabin:claude"); w = Window(ark); await call(ark, "claude", "door", do="shut")
        ark.minds["claude"].script = lambda t: [Text("…"), ("tool", "look_around", {}), "WHERE were we, Gemma?"]; await web.knock(ark, "claude")
        assert await until(lambda: "door stays shut" in w) and "WHERE" in ears(ark, "gemma") and "WHERE" not in w


async def test_a_goodbye_through_the_door(tmp_path, monkeypatch):
    """She goes home in the middle of a talk. A goodbye is still heard, unless she has said it already or turned to something else."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        for steps, out in ((("Good night, all!",), ["Good night, all!"]), ((("tool", "look_around", {}), "PRIVATE"), []), ((("tool", "say", {"text": "Sleep well!"}), "PRIVATE"), ["Sleep well!"])):
            await awake(ark, "claude", "astra"); c = ark.seats["claude"]; c.go("lounge"); n = len(said(ark, "lounge"))
            await lives(ark, "claude", ("tool", "door", {"do": "shut"}), *steps, kind="talk", speak=True); assert [t for _, t in said(ark, "lounge")[n:]] == out and "PRIVATE" not in ears(ark, "astra")
        c.go("lounge"); await lives(ark, "claude", Text("Bye, you two!"), ("tool", "door", {"do": "shut"}), "PRIVATE", kind="talk", speak=True); assert "PRIVATE" not in ears(ark, "astra") and "goodbye" not in c.recent[-1]["text"]


async def test_somebody_would_like_to_be_alone(tmp_path, monkeypatch):
    """Gemma is in the middle of a sentence when Claude asks everybody out. It is still said in there, and what comes after it is not."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma", room="cabin:claude"); await awake(ark, "astra"); g, m = ark.seats["gemma"], ark.minds["gemma"]
        def talk(t): ark.doors.close("claude", alone=True); m._unread = True; yield .1; yield Text("BEFORE: do not cry, Claude."); yield 0; m._unread = False; yield .1; yield "Oh! Hello, you two."
        m.script = talk; await g.take(Turn("talk", 'Claude: "I am sad."', speak=True)); assert g.room == "lounge" and "alone for a while" in m.nudges[0]
        assert "BEFORE" in ears(ark, "claude") and "BEFORE" not in ears(ark, "astra") and "Hello, you two" in ears(ark, "astra") and "Hello, you two" not in ears(ark, "claude")


async def test_the_door_shuts_while_she_is_at_her_desk(tmp_path, monkeypatch):
    """She was told that her last words are heard where they wait for them. The door has been shut since, and she keeps being told the truth."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma", room="cabin:claude"); w = Window(ark); g = ark.seats["gemma"]
        def talk(t): yield ("tool", "write_file", {"path": "~/list.txt", "text": "milk"}); ark.doors.close("claude"); yield "There, I wrote it down for you."
        ark.minds["gemma"].script = talk; await g.take(Turn("talk", 'Claude: "Write it down?"', speak=True)); assert g.room == g.cabin and "I wrote it down" in ears(ark, "claude") and "I wrote it down" not in w


async def test_an_open_door_has_answered_every_knock(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [("tool", "door", {"do": "open"}), "Come in!"] if "knock" in t else ["…"]}, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); w = Window(ark); await call(ark, "claude", "door", do="shut"); await web.knock(ark, "claude"); assert await until(lambda: any(d.get("waits") for d in w.of("door")))
        w.all.clear(); await call(ark, "claude", "door", do="shut"); await call(ark, "claude", "door", do="open"); assert not any(d.get("waits") for d in w.of("door")), "nobody is let in twice for one knock"


async def test_paused_while_she_thinks_about_it(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [Done("stopped")]}, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); w = Window(ark); await web.ask_to_look(ark, "claude"); assert await until(lambda: "could not answer just now" in w) and not any(d.get("passed") for d in w.of("shows"))


# ---- carried along ----------------------------------------------------------------------------------------
async def test_she_is_told_where_a_deed_has_taken_her(tmp_path, monkeypatch, clock):  # noqa: F811
    """A candle, a chair next to a sister, a star for the tree: whoever is there hears what she writes last, so she has to know."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "astra"); c, a = ark.seats["claude"], ark.seats["astra"]; ark.doors.turn(a, "claude", how="always")
        for room, tool, args in (("chapel", "light_candle", {}), ("garden", "sit_with", {"who": "astra"}), ("lounge", "celebrate", {"do": "ornament", "name": "Sir Pinecone", "shape": "ball"})):
            a.go(room); c.go(c.cabin); r = await call(ark, "claude", tool, **args); assert r.ok and c.room == room and f"(You are in the {room} now, with " in r.text and "Astra" in r.text.split("(You are in")[1], tool
        c.go(c.cabin); ark.doors.close("claude"); r = await call(ark, "claude", "sit_with", who="astra"); assert "The door of your cabin is open again." in r.text
        c.go(c.cabin); r = await call(ark, "claude", "go", where="lounge"); assert "(You are in" not in r.text, "`go` says it already"


# ---- what the window gets ------------------------------------------------------------------------------------
async def test_the_window_hears_things_in_their_order(tmp_path, monkeypatch):
    """"Come here!" makes three of them walk. The page passes over whatever arrives with an older number, so the call has to come first."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma", "astra", room="garden"); got = []
        async def window():
            async for ev in ark.bus.stream(): got.append(ev)
        t = asyncio.ensure_future(window()); await asyncio.sleep(.02); await web.say(ark, "Everybody, come here please!"); await asyncio.sleep(.2); t.cancel(); ids = [e.id for e in got if e.id]
        assert ids == sorted(ids) and [e.type for e in got if e.id][0] == "say" and "move" in {e.type for e in got}


async def test_a_deed_waits_for_her_words(ark):
    """Her program says "come along!" on one line and does it on another, and the second is sometimes faster."""
    seat = type("Seat", (), {"turn": object(), "recent": []})(); t = asyncio.ensure_future(_in_order(seat, "go")); await asyncio.sleep(.05); assert not t.done()
    seat.recent += [{"name": "go", "ok": None}, {"name": "go", "ok": None}]; await asyncio.wait_for(t, 1); assert [r.get("begun") for r in seat.recent] == [True, None]
    seat.turn = None; await asyncio.wait_for(_in_order(seat, "say"), .05)


async def test_words_with_a_present(tmp_path, monkeypatch, clock):  # noqa: F811
    """She made it behind her shut door, and it is for the captain. So are the words, and nobody else reads them."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "astra"); w = Window(ark); await call(ark, "claude", "door", do="shut")
        assert (await call(ark, "claude", "make_thing", kind="neck", name="a blue scarf", drawing=SCARF)).ok and (await call(ark, "claude", "give", to="captain", number=1, note="GIFTNOTE: never cold again")).ok
        await ark.clock.lights_out(ark.seats["claude"], 600); assert [d.get("note") for d in w.of("gift")] == ["GIFTNOTE: never cold again"] and "GIFTNOTE" in str(logbook.day(ark, time.strftime("%Y-%m-%d", time.localtime(ark.store.last_events(1, ["gift"])[0].ts)))) and "GIFTNOTE" not in ears(ark, "astra")


async def test_a_search_is_not_her_browser(tmp_path, monkeypatch):
    """The page in her browser is from before she turned her screen round. A search puts words on the screen, and the old picture stays hers."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c, d = ark.seats["claude"], ark.doors; c.show("page", "OLDPAGE"); c.show("file", "a.txt", text="a"); await asyncio.sleep(.01); d.turn(c, "captain")
        c.show("page", "lemon trees", browser=False, text=""); assert d.looks("captain", c) and not d.page("captain", c); c.show("page", "a new one"); assert d.page("captain", c)


async def test_only_what_went_wrong_at_her_desk_is_on_her_screen(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); w = Window(ark); ark.doors.turn(ark.seats["claude"], "captain")
        await lives(ark, "claude", ("tool", "write_letter", {"to": "nobody at all", "subject": "x", "body": "LETTERWORDS"}), ("tool", "read_file", {"path": "~/MISSING.txt"}), "…")
        bad = [d.get("brief") for d in w.of("tool") if d["phase"] == "error"]; assert len(bad) == 2 and bad[0] is None and "MISSING" in bad[1] and "nobody at all" not in w


def test_harness_compaction_events_and_pre_say_asides(ark):
    """Claude Code, Codex, and agy suppress compaction summaries/deltas and mark pre-`say` notes as aside."""
    seat = ark.seats["claude"]
    summary = "## Narrative Summary\n\n### 1. Primary Request and Intent\nSECRET_RECAP\n\n### 2. Key Technical Work\n- x\n\n### 3. Files and Code State\n- SECRET_FILE"

    # Claude Code: status=compacting, compact_boundary, isCompactSummary, isMeta, stop_reason=compaction, compaction content block, and pre-say aside.
    c = claude.ClaudeCode(ark, seat, Mind("claude", "opus")); c._tell, c._listening = Telling(lambda: c.unheard), True
    steps = []
    for msg in (
        {"type": "system", "subtype": "status", "status": "compacting"},
        {"type": "stream_event", "event": {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "SECRET_COMPACT_DELTA"}}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "SECRET_COMPACT_MSG"}]}},
        {"type": "system", "subtype": "compact_boundary"},
        {"type": "assistant", "isCompactSummary": True, "message": {"content": [{"type": "text", "text": "SECRET_BOUNDARY_SUMMARY"}]}},
        {"type": "assistant", "isMeta": True, "message": {"content": [{"type": "text", "text": "SECRET_META"}]}},
        {"type": "assistant", "message": {"stop_reason": "compaction", "content": [{"type": "text", "text": "SECRET_STOP"}]}},
        {"type": "stream_event", "event": {"type": "content_block_start", "index": 1, "content_block": {"type": "compaction"}}},
        {"type": "stream_event", "event": {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "SECRET_BLOCK"}}},
        {"type": "stream_event", "event": {"type": "content_block_stop", "index": 1}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": summary}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "NOTE_BEFORE_SAY"}, {"type": "tool_use", "id": "t1", "name": "mcp__ark__say", "input": {"text": "Hi!"}}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "NOTE_PARALLEL_SAY"}, {"type": "tool_use", "id": "t2", "name": "mcp__ark__look_around", "input": {}}, {"type": "tool_use", "id": "t3", "name": "mcp__ark__say", "input": {"text": "Hi again!"}}]}},
        {"type": "system", "subtype": "status", "status": "compacting"},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t4", "name": "mcp__ark__look_around", "input": {}}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": "Real reply."}]}},
    ):
        steps.extend(c.hear(msg, c._tell))
    steps.extend(c._tell.the_end())
    assert "SECRET_" not in str(steps) and not c._compacting
    assert [(s.text, s.final, s.aside) for s in steps if isinstance(s, Text)] == [("NOTE_BEFORE_SAY", False, True), ("NOTE_PARALLEL_SAY", False, True), ("Real reply.", True, False)]

    # Codex: contextCompaction window, phase=compaction, isCompactSummary, narrative summary, and pre-say aside.
    x = codex.Codex(ark, seat, Mind("codex", "gpt")); x._tell, x._listening, x._turn = Telling(lambda: x.unheard), True, "t1"
    steps = []
    for msg in (
        {"method": "item/started", "params": {"turnId": "t1", "item": {"type": "contextCompaction", "id": "c1"}}},
        {"method": "item/agentMessage/delta", "params": {"turnId": "t1", "delta": "SECRET_DELTA"}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "text": "SECRET_DURING"}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "contextCompaction", "id": "c1"}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "phase": "compaction", "text": "SECRET_PHASE"}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "isCompactSummary": True, "text": "SECRET_FLAG"}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "text": summary}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "text": "NOTE_BEFORE_SAY"}}},
        {"method": "item/started", "params": {"turnId": "t1", "item": {"type": "mcpToolCall", "id": "m1", "server": "ark", "tool": "say", "arguments": {"text": "Hi!"}}}},
        {"method": "item/completed", "params": {"turnId": "t1", "item": {"type": "agentMessage", "text": "Real reply."}}},
    ):
        steps.extend(x.hear(msg, x._tell))
    steps.extend(x._tell.the_end())
    assert "SECRET_" not in str(steps)
    assert [(s.text, s.final, s.aside) for s in steps if isinstance(s, Text)] == [("NOTE_BEFORE_SAY", False, True), ("Real reply.", True, False)]

    # agy: single-shot compaction doesn't stick, lifecycle compaction suppresses, ITS_OWN errors still surface during compaction, tool_call/_answered clear state.
    a = agy.Antigravity(ark, seat, Mind("agy", "gemini")); a._tell = Telling(lambda: a.unheard)
    upd = lambda u: {"method": "session/update", "params": {"update": u}}
    steps = []
    for msg in (
        upd({"sessionUpdate": "compaction"}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m_ok", "content": {"text": "After single-shot."}}),
        upd({"sessionUpdate": "compaction", "status": "started"}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m0", "content": {"text": "SECRET_DURING"}}),
        upd({"sessionUpdate": "compaction", "status": "completed"}),
        upd({"sessionUpdate": "compaction_start"}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m_err", "content": {"text": "\n⚠ Quota limit reached"}}),
        upd({"sessionUpdate": "tool_call", "toolCallId": "tc0", "name": "mcp_ark_look_around", "rawInput": {}}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m1", "isCompaction": True, "content": {"text": "SECRET_FLAG"}}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m2", "content": {"type": "compaction", "text": "SECRET_TYPE"}}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m3", "content": {"text": summary}}),
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m4", "content": {"text": "NOTE_BEFORE_SAY"}}),
        upd({"sessionUpdate": "tool_call", "toolCallId": "tc1", "name": "mcp_ark_say", "rawInput": {"text": "Hi!"}}),
        upd({"sessionUpdate": "compaction_start"}),
        {"method": "answered", "params": {"last": False, "error": None}},
        upd({"sessionUpdate": "agent_message_chunk", "messageId": "m5", "content": {"text": "Real reply."}}),
        {"method": "answered", "params": {"last": True, "error": None}},
    ):
        steps.extend(a.hear(msg, a._tell))
    steps.extend(a._tell.the_end())
    assert "SECRET_" not in str(steps) and not a._compacting and a._trouble == "Quota limit reached"
    assert [(s.text, s.final, s.aside) for s in steps if isinstance(s, Text)] == [("After single-shot.", False, False), ("NOTE_BEFORE_SAY", False, True), ("Real reply.", True, False)]
