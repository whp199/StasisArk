"""What is hers alone. Everything here tries to see what nobody showed it."""

from __future__ import annotations

import asyncio
import json
import time

from aboard import said, ship
from stasisark.store import Store
from stasisark.bus import Event
from stasisark import doors, hand, logbook, made, memory, web, words
from stasisark.harness import Delta, Text, ToolStart
from stasisark.seat import Turn
from test_ship import awake, until
from test_web import door

DOT = b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + (4).to_bytes(4, "big") * 2 + b"\0" * 20


class Window:
    """Everything the captain's window has ever been told."""
    def __init__(self, ark): self.ark, self.all = ark, []; ark.bus.listen(self.hear)
    def hear(self, ev):
        if (t := self.ark.doors.told(ev)) is not None: self.all.append(json.loads(json.dumps(t)))
    def __contains__(self, word): return word in json.dumps(self.all, ensure_ascii=False)
    def of(self, type, who=None): return [e["data"] for e in self.all if e["type"] == type and who in (None, e["who"])]


def kept(ark) -> str:
    """Every word in the ship's own book of events."""
    return json.dumps([dict(r) for r in ark.store.db.execute("select * from events")], ensure_ascii=False)


async def call(ark, her, tool, /, **a): return await ark.tools.call(ark.seats[her], tool, a)


WORK = lambda t: [Delta("I wonder", "thought"), Text("Hm, MUTTERED."), ("tool", "write_file", {"path": "~/FILENAME.txt", "text": "CONTENT of mine"}), ("tool", "shell", {"command": "cat ~/COMMAND"}), ("tool", "read_file", {"path": "~/MISSING"}), "LASTWORDS of an evening."]
MINE = ("MUTTERED", "FILENAME", "CONTENT", "COMMAND", "MISSING", "LASTWORDS", "wonder")


async def test_nobody_sees_what_she_does_unless_she_shows_it(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": WORK}, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); await awake(ark, "gemma", "astra"); c, w = ark.seats["claude"], Window(ark)
        await c.take(Turn("free", "A moment."))
        state = json.dumps(web.state(ark), ensure_ascii=False); astra = " ".join(ark.seats["astra"].news) + ark.around(ark.seats["astra"])
        for word in MINE:
            assert word not in w and word not in state, word
            assert word not in kept(ark), f"{word} is written down"
            assert word not in astra, word
        assert c.screen["kind"] == "file" or c.screen["kind"] == "term"                              # and yet from across the room her screen is on
        assert {e["kind"] for e in w.of("screen")} <= {"file", "term"} and all(set(e) == {"kind"} for e in w.of("screen"))
        assert ("typing", "at her computer") in {(e["kind"], e["label"]) for e in w.of("doing", "claude")}
        assert await web.screen(ark, "claude") == {"away": True, "asked": False}
        assert "LASTWORDS" in c.thought[1], "she herself still knows"

        assert "turned to the captain" in (await call(ark, "claude", "show_screen", to="captain")).text
        look = await web.screen(ark, "claude"); assert look["recent"] == [] and not look["hands"], "what was there before stays hers"
        await c.take(Turn("free", "Another moment."))
        for word in MINE: assert (word in w) == (word != "wonder"), f"{word}: she shows her screen, and not what she only thinks"
        assert "CONTENT" not in kept(ark) and "MUTTERED" not in kept(ark), "seen, but still not written down"
        assert "MUTTERED" in json.dumps((await web.screen(ark, "claude"))["recent"])
        assert "your screen is turned to the captain" in c.scene()

        assert "turned away" in (await call(ark, "claude", "show_screen", to="nobody")).text; w.all.clear()
        await c.take(Turn("free", "And one more."))
        for word in MINE: assert word not in w, word
        assert await web.screen(ark, "claude") == {"away": True, "asked": False}


async def test_may_i_look(tmp_path, monkeypatch):
    says = {"claude": lambda t: [("tool", "show_screen", {"to": "captain"}), "Of course. Mind the crumbs."] if "May I look" in t else ["…"],
            "astra": lambda t: ["Not now, I am hiding something for you."] if "May I look" in t else ["…"], "gemma": lambda t: ["…"]}
    async with ship(tmp_path, monkeypatch, says, chatter=0) as ark:
        await awake(ark, "claude", "gemma", room="cabin:claude"); await awake(ark, "astra", room="cabin:astra"); w = Window(ark)
        ark.seats["claude"].show("file", "poem.txt", text="Snow.")
        assert await web.ask_to_look(ark, "claude") == "asked" and await until(lambda: ark.doors.looks("captain", ark.seats["claude"]))
        assert "it shows the file poem.txt" in ark.minds["claude"].heard[-1], "she knows what she would be showing"
        assert await until(lambda: ("claude", "Of course. Mind the crumbs.") in said(ark, "lounge")), "and her answer is heard where the captain stands"
        assert ark.seats["claude"].room == "cabin:claude" and w.of("say", "claude")[0]["through"] == "hall" and w.of("shows", "claude")[-1]["on"]
        assert (await web.screen(ark, "claude"))["screen"]["text"] == "Snow." and await web.ask_to_look(ark, "claude") == "open"

        await web.ask_to_look(ark, "astra"); assert await until(lambda: any("hiding something" in t for _, t in said(ark, "lounge")))
        assert not ark.doors.looks("captain", ark.seats["astra"]) and (await web.screen(ark, "astra"))["away"], "no is no"
        await web.ask_to_look(ark, "gemma"); assert await until(lambda: any(e.get("passed") for e in w.of("shows", "gemma"))), "saying nothing is an answer too"
        assert not ark.doors.looks("captain", ark.seats["gemma"]) and await web.ask_to_look(ark, "gemma") == "just" and len(ark.minds["gemma"].heard) == 1, "and nobody asks twice in a row"

        await ark.clock.lights_out(ark.seats["claude"], 60); assert not ark.doors.looks("captain", ark.seats["claude"]), "it turns away again at night"
        ark.doors.asked.clear(); n = len(ark.minds["claude"].heard); assert await web.ask_to_look(ark, "claude") == "asleep"; await asyncio.sleep(.05)
        assert not ark.seats["claude"].up and len(ark.minds["claude"].heard) == n, "nobody is woken for it"


async def test_asked_in_the_middle_of_something(tmp_path, monkeypatch):
    """She is typing when the captain asks. She answers, or she does not, and is not asked again."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); c, w = ark.seats["claude"], Window(ark); go = asyncio.Event()
        async def busy(t):
            await go.wait(); return [Text("Come and see, it is nearly done."), ("tool", "show_screen", {"to": "captain", "keyboard": True}), "And back to work."]
        ark.minds["claude"].script = busy; turn = asyncio.ensure_future(c.take(Turn("free", "A moment."))); await asyncio.sleep(.02)
        await web.ask_to_look(ark, "claude"); assert await until(lambda: ark.minds["claude"].nudges and c.owes); go.set(); await turn
        assert said(ark, "lounge") == [("claude", "Come and see, it is nearly done.")] and c.thought[1] == "And back to work." and c.room == "cabin:claude"
        assert ark.doors.types("captain", c) and not c.heard_in and not c.owes

        await asyncio.sleep(.3); ark.doors.away(c); ark.doors.asked.clear(); go.clear(); w.all.clear()
        async def quiet(t): await go.wait(); return [Text("…"), "Thinking."]
        ark.minds["claude"].script = quiet; heard = len(ark.minds["claude"].heard); turn = asyncio.ensure_future(c.take(Turn("free", "A moment."))); await asyncio.sleep(.02)
        await web.ask_to_look(ark, "claude"); assert await until(lambda: len(ark.minds["claude"].nudges) == 2); go.set(); await turn; await asyncio.sleep(.3)
        assert w.of("react", "claude") == [{"kind": "dots"}] and any(e.get("passed") for e in w.of("shows")) and len(ark.minds["claude"].heard) == heard + 1, "she heard it, said nothing, and is left in peace"


async def test_the_captain_may_simply_ask_aloud(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [("tool", "show_screen", {"to": "the captain"}), "There."] if "show_screen" in t else ["Hm?"]}, chatter=0) as ark:
        await awake(ark, "claude"); await web.say(ark, "Claude, may I see your screen?")
        assert await until(lambda: ark.doors.looks("captain", ark.seats["claude"])) and "No, or later, is just as good" in ark.minds["claude"].heard[-1]
        await until(lambda: ("claude", "There.") in said(ark)); await web.say(ark, "Claude, what a nice screen that is, your screen"); await until(lambda: len(ark.minds["claude"].heard) == 2)
        assert "turned away from everybody" not in ark.minds["claude"].heard[-1]


async def test_between_sisters(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: [("tool", "show_screen", {"to": "Astra"}), "Sure, sit."] if "May I look" in t else ["…"]}, chatter=0) as ark:
        await awake(ark, "gemma", room="cabin:gemma"); await awake(ark, "astra", "claude"); g, a = ark.seats["gemma"], ark.seats["astra"]
        await call(ark, "gemma", "write_file", path="~/surprise-for-astra.txt", text="A paper crown."); g._tool(ToolStart("1", "write_file", {"path": "~/surprise-for-astra.txt"}))
        for _ in range(60):
            for s in (a, ark.seats["claude"]): assert "surprise" not in hand._together(ark, s, ark.clock.rng) and "surprise" not in ark.around(s)
        assert "surprise" not in (await call(ark, "astra", "look_around")).text
        r = await call(ark, "astra", "sit_with", who="gemma"); assert "You ask Gemma-chan whether you may look" in r.text and "crown" not in r.text and a.room == "lounge"
        assert await until(lambda: ark.doors.looks("astra", g)) and await until(lambda: any("turns her screen to you" in n for n in a.news))
        r = await call(ark, "astra", "sit_with", who="gemma"); assert "crown" in r.text and a.room == "cabin:gemma" and "on_her_computer" not in r.text
        assert not (await call(ark, "astra", "on_her_computer", who="gemma", command="ls ~/diary")).ok, "looking is not typing"
        assert (await web.screen(ark, "gemma"))["away"] and not ark.doors.looks("claude", g), "she showed it to one of them, not to all"
        await ark.clock.lights_out(g, 60); r = await call(ark, "claude", "sit_with", who="gemma"); assert "asleep" in r.text and "crown" not in r.text, "and nobody goes through her things at night"


async def test_help_ends_when_the_helper_gets_up(tmp_path, monkeypatch):
    says = {"astra": lambda t: [("tool", "sit_with", {"who": "gemma"}), ("tool", "on_her_computer", {"who": "gemma", "command": "ls"}), "There you are."] if "asks you for help" in t else ["…"]}
    async with ship(tmp_path, monkeypatch, says, chatter=0) as ark:
        await awake(ark, "gemma", room="cabin:gemma"); await awake(ark, "astra"); g = ark.seats["gemma"]
        await call(ark, "gemma", "door", do="shut", sign="Nearly there"); g.recent = [{"id": "1", "name": "shell", "args": {"command": "gcc x.c"}, "ok": False, "text": "x.c: no such file", "ts": time.time()}]
        r = await call(ark, "gemma", "ask_for_help", what="It will not compile."); assert "on her way" in r.text
        assert await until(lambda: any("typed on your computer" in n for n in g.used)) and ark.seats["astra"].room == "cabin:gemma", "the door is no wall for somebody she called"
        helped = next(r for r in ark.seats["astra"].recent if r["name"] == "sit_with")["text"]; assert "no such file" in helped and "asked" not in helped
        assert await until(lambda: "astra" not in g.shows) and "cabin:gemma" in ark.doors.shut
        assert not (await call(ark, "astra", "on_her_computer", who="gemma", command="ls")).ok


async def test_a_shut_door(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["…"]}, chatter=0) as ark:
        await awake(ark, "claude", "astra", "gemma"); c, a, w = ark.seats["claude"], ark.seats["astra"], Window(ark)
        r = await call(ark, "claude", "door", do="shut", sign="Shh. Plotting."); assert "go home and shut the door, and on it hangs: \"Shh. Plotting.\"" in r.text and c.room == "cabin:claude"
        assert w.of("door") == [{"shut": True, "sign": "Shh. Plotting."}] and "the door is shut" in c.scene()
        c.say("SECRET one"); ark.bus.emit("act", "claude", c.room, text="does something SECRET"); c.set_mood("glee"); c.do("typing", "at her computer"); ark.clock.rest(c, 5, "SECRET rest")
        s = next(x for x in web.state(ark)["seats"] if x["id"] == "claude")
        assert "SECRET" not in w and "SECRET" not in json.dumps(web.state(ark)) and s["mood"] == "calm" and s["doing"]["kind"] == "behind" and not w.of("mood", "claude")
        assert "SECRET" not in json.dumps(logbook.day(ark, time.strftime("%Y-%m-%d"))) and "SECRET" not in json.dumps(logbook.while_away(ark, 0)) and web.state(ark)["doors"]["cabin:claude"]["sign"] == "Shh. Plotting."
        assert "with the door shut, and on it hangs: \"Shh. Plotting.\"" in ark.around(a)

        r = await call(ark, "astra", "go", where="Claude's cabin"); assert "is shut, and on it hangs" in r.text and a.room == "lounge" and not ark.minds["claude"].heard, "reading a sign disturbs nobody"
        r = await call(ark, "astra", "act", what="tiptoes to Claude's cabin"); assert a.room == "lounge", "feet do not go through doors either"
        try: await web.go(ark, "cabin:claude"); assert False
        except web.No as e: assert "is shut" in str(e)
        await web.say(ark, "Everybody, come here! Film night!"); await asyncio.sleep(.1); assert c.room == "cabin:claude" and any("Through your door you hear the captain call" in n for n in c.news), "she hears it, and nobody fetches her"

        await call(ark, "claude", "go", where="garden"); assert not ark.doors.shut and w.of("door")[-1] == {"shut": False}, "whoever goes out leaves it open"
        assert (await call(ark, "astra", "go", where="Claude's cabin")).text.startswith("You are in")


async def test_a_knock(tmp_path, monkeypatch):
    answers = {"claude": lambda t: ["…"]}
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: answers["claude"](t)}, chatter=0) as ark:
        await awake(ark, "claude", "astra"); c, a, w = ark.seats["claude"], ark.seats["astra"], Window(ark); await call(ark, "claude", "door", do="shut")
        await web.say(ark, "Claude, are you there?"); assert await until(lambda: any("door stays shut" in e["text"] for e in w.of("ship")))
        assert c.room == "cabin:claude" and "A knock at your door" in ark.minds["claude"].heard[-1] and "are you there?" in ark.minds["claude"].heard[-1] and len(ark.minds["claude"].heard) == 1

        answers["claude"] = lambda t: ["In an hour, Captain."]; await web.knock(ark, "claude", "Tea?")
        assert await until(lambda: ("claude", "In an hour, Captain.") in said(ark, "lounge")) and w.of("say", "claude")[-1]["through"] == "door" and "cabin:claude" in ark.doors.shut
        assert await until(lambda: any("Claude (through the door): \"In an hour, Captain.\"" in n for n in (*a.news, *ark.minds["astra"].heard))) and c.room == "cabin:claude"

        answers["claude"] = lambda t: [("tool", "door", {"do": "open"}), "Come in!"]; r = await call(ark, "astra", "go", where="claude", knock=True, words="Me.")
        assert r.text.startswith("You knock") and await until(lambda: a.room == "cabin:claude") and any("opens the door, and you go in" in n for n in a.news)
        await call(ark, "claude", "door", do="shut", alone=True, sign="Later"); assert a.room == "lounge" and any("would like to be alone" in n for n in a.news)
        n = len(ark.minds["claude"].heard); assert "You knock" in (await call(ark, "astra", "go", where="claude", knock=True)).text
        await until(lambda: len(ark.minds["claude"].heard) > n); await until(lambda: a.room == "cabin:claude")
        await call(ark, "claude", "door", do="shut", alone=True); answers["claude"] = lambda t: ["…"]; ark.doors.outside["astra", "cabin:claude"] = time.time()
        assert "a little while ago" in (await call(ark, "astra", "go", where="claude", knock=True)).text, "nobody hammers on a door"

        await call(ark, "claude", "door", do="let_in", who="captain"); assert w.of("door")[-1]["let"] is True; await web.go(ark, "cabin:claude"); assert ark.captain.room == "cabin:claude"
        c.say("Just us two."); assert "Just us two." in w and "cabin:claude" in ark.doors.shut and not (await call(ark, "astra", "go", where="claude")).text.startswith("You are in"), "let in, and it stays shut for the others"
        await web.say(ark, "Astra, can you hear me?"); await asyncio.sleep(.05); assert a.room == "lounge", "what is said in there stays in there"
        await call(ark, "claude", "door", do="shut", alone=True); assert ark.captain.room == "lounge" and "would like to be alone" in w; c.say("And now ALONE."); assert "ALONE" not in w


async def test_what_a_shut_door_does_not_keep_in(tmp_path, monkeypatch):
    """A yes counts through the door, the post still goes out, and a new dress is a surprise until she comes out in it."""
    async with ship(tmp_path, monkeypatch, {"claude": WORK}, chatter=0) as ark:
        await awake(ark, "claude", "astra"); c, a, w = ark.seats["claude"], ark.seats["astra"], Window(ark); view = lambda id: next(x for x in web.state(ark)["seats"] if x["id"] == id)
        await call(ark, "claude", "door", do="shut"); assert view("claude")["screen"] == {"kind": "blank"} and not view("claude")["shows"]
        assert (await call(ark, "claude", "write_letter", to="captain", subject="From in here", body="Good evening.")).ok and [d["subject"] for d in w.of("letter")] == ["From in here"]
        plain = view("claude")["look"]; assert (await call(ark, "claude", "change_clothes", costume="ghost")).ok
        assert "ghost" not in w and "ghost" not in json.dumps(web.state(ark)["seats"]) and view("claude")["look"] == plain and any(b.get("costume") == "ghost" for b in c.look)
        await call(ark, "claude", "show_screen", to="captain"); w.all.clear(); await c.take(Turn("free", "A moment.")); assert "FILENAME" in w and "MUTTERED" in w and c.room == "cabin:claude" and "cabin:claude" in ark.doors.shut
        assert (await web.screen(ark, "claude"))["recent"] and "ghost" not in w, "she shows her screen, not her cabin"
        ark.doors.outside["astra", "cabin:claude"] = ark.doors.outside["captain", "cabin:claude"] = time.time(); w.all.clear()
        await call(ark, "claude", "go", where="galley"); assert a.room == "lounge", "nobody walks into the cabin she has just left"
        assert w.of("door") == [{"shut": False}] and w.of("seat", "claude")[-1]["view"]["look"][0]["costume"] == "ghost" and view("claude")["look"][0]["costume"] == "ghost" and not ark.doors.last


async def test_a_question_is_not_open_for_ever(tmp_path, monkeypatch):
    go = asyncio.Event()
    async def later(t): await go.wait(); return ["Later, perhaps."]
    async with ship(tmp_path, monkeypatch, {"claude": later}, chatter=0) as ark:
        await awake(ark, "claude"); await web.ask_to_look(ark, "claude"); await until(lambda: ark.minds["claude"].heard); assert (await web.screen(ark, "claude"))["asked"]
        go.set(); assert await until(lambda: ("claude", "Later, perhaps.") in said(ark)); assert not (await web.screen(ark, "claude"))["asked"]


def test_a_number_is_not_given_to_two_events(tmp_path):
    """A window passes over whatever it thinks it knows. So when the last thing said behind a shut door is thrown away at bedtime, the next event does not get its number."""
    st = Store(tmp_path / "ark.db"); n = st.add_event(Event("say", "gemma", "cabin:gemma", {"text": "secret", "behind": True})); st.unsay("cabin:gemma"); assert st.last_id() == n and not st.events()
    assert st.add_event(Event("say", "gemma", "lounge", {"text": "aloud"})) == n + 1; st.db.execute("delete from events"); st.close(); st = Store(tmp_path / "ark.db")
    assert st.last_id() == n + 1 and st.add_event(Event("say", "gemma", "lounge", {"text": "the next day"})) == n + 2 == st.last_id() and [e.id for e in st.events()] == [n + 2]; st.close()


async def test_a_new_day_begins_with_an_open_door(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["Morning."]}, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; await call(ark, "claude", "door", do="shut"); ark.doors.turn(c, "captain", how="always"); ark.doors.turn(c, "astra"); ark.clock.rest(c, 5, "SECRET rest")
        await ark.clock.lights_out(c, 9999); assert not any("SECRET" in str(e.data) for e in ark.store.events()) and any(e.data.get("state") == "resting" for e in ark.store.events()), "and what she called her rest is forgotten"
        assert "cabin:claude" in ark.doors.shut and list(c.shows) == ["captain"], "asleep behind a shut door, and only 'always' lasts"
        w = Window(ark); await web.say(ark, "Claude, are you up?"); await asyncio.sleep(.1); assert not c.up and "asleep, and her door is shut" in w, "nobody calls her out of bed through a shut door"
        await web.wake(ark, "claude"); assert await until(lambda: c.up) and not ark.doors.shut


async def test_the_captains_own_door(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"astra": lambda t: ["Here I am."]}, chatter=0) as ark:
        await awake(ark, "claude", "astra"); w = Window(ark); await web.go(ark, "cabin:captain"); await web.door(ark, shut=True, sign="Asleep on my feet")
        r = await call(ark, "claude", "go", where="the captain's cabin"); assert "Asleep on my feet" in r.text and ark.seats["claude"].room == "lounge"
        await call(ark, "claude", "go", where="the captain's cabin", knock=True, words="Biscuits!"); assert w.of("knock", "claude") == [{"said": "Biscuits!"}] and ark.seats["claude"].room == "lounge"
        await web.door(ark, who="claude"); assert ark.seats["claude"].room == "cabin:captain"
        await web.say(ark, "Astra, come in for a moment?"); assert await until(lambda: ark.seats["astra"].room == "cabin:captain"), "whom the captain calls may come in"


async def test_what_the_window_is_not_told(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); w = Window(ark)
        assert (await call(ark, "claude", "write_letter", to="gemma", subject="PARTY", body="For the captain.")).ok
        assert (await call(ark, "claude", "write_letter", to="captain", subject="Hello", body="Captain!")).ok
        await call(ark, "claude", "diary", line="MYDAY", page="MYDAY was good."); await call(ark, "claude", "want", text="a WISH"); await call(ark, "claude", "remember", text="a MEMORY")
        for word in ("PARTY", "MYDAY", "WISH", "MEMORY"): assert word not in w and word not in json.dumps(web.state(ark)), word
        assert [d["subject"] for d in w.of("letter")] == ["Hello"] and not w.of("diary")
        svg = '<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="red"/></svg>'
        a, b = made.make(ark, "claude", "wall", "SCARF for the captain", svg), made.make(ark, "claude", "wall", "a red dot", svg); ark.bus.emit("made", "claude", "cabin:claude", id=a["id"], kind="wall", name=a["name"])
        assert "SCARF" not in w and (await web.her(ark, "claude"))["made"] == [], "a surprise stays one until she shows it"
        made.give(ark, b["id"], "claude", "gemma"); ark.bus.emit("gift", "claude", "lounge", id=b["id"], to="gemma", name=b["name"], kind="wall", note="NOTE"); assert "NOTE" not in w and "red dot" not in w and w.of("gift") == [{"to": "gemma"}]
        assert (await call(ark, "claude", "decorate", what=str(a['id']), where="wall_left")).ok and [m["name"] for m in (await web.her(ark, "claude"))["made"]] == ["SCARF for the captain"]


async def test_the_doors_of_the_window_itself(tmp_path, monkeypatch):
    """The page asks through the door, and so does anybody who types addresses by hand."""
    async with door(tmp_path, monkeypatch, scripts={"claude": lambda t: ["…"]}, chatter=0) as (ark, press, get):
        await awake(ark, "claude", room="cabin:claude"); c = ark.seats["claude"]; c.show("image", "~/mine.png", picture=DOT); address = c.screen["image"]
        assert (await get(address))[0] == 404 and (await get("/shoulder/claude"))[0] == 404 and address not in (await get("/api/state"))[2]
        for verb, args in (("help_her", {"command": "cat ~/diary/*"}), ("hand", {"kind": "click"})): code, r = await press(verb, who="claude", **args); assert code == 409 and "hers" in r["error"]
        assert not ark.computers["claude"].ran and "HOST" not in json.dumps((await press("screen", who="claude"))[1])
        ark.on_visit("claude", "HOST.example"); assert "HOST" not in json.dumps((await press("screen", who="claude"))[1]) and ark.reached() == ["HOST.example"], "the line is the captain's, whose computer it was is hers"
        ark.doors.turn(c, "captain"); assert (await get(address))[0] == 200 and (await press("help_her", who="claude", command="ls"))[0] == 409 and "HOST" not in json.dumps((await press("screen", who="claude"))[1]), "where she was before stays hers"
        ark.on_visit("claude", "NEXT.example"); assert "NEXT" in json.dumps((await press("screen", who="claude"))[1])
        ark.doors.turn(c, "captain", hands=True); assert (await press("help_her", who="claude", command="ls"))[0] == 200 and ark.computers["claude"].ran == ["ls"]
        c.show("file", "x", text="y"); assert (await get(address))[0] == 404, "gone from her screen, gone from the window"
        assert not list((ark.paths.cache / "seen").glob("*")) if (ark.paths.cache / "seen").exists() else True


async def test_an_older_ship_forgets_what_it_should_not_have_kept(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        seen, shared = ark.keep(DOT + b"1"), ark.keep(DOT + b"2"); add = lambda type, **d: ark.store.insert("events", ts=time.time(), type=type, who="claude", room="cabin:claude", data=json.dumps(d))
        add("screen", kind="image", image=seen, title="OLD"); add("screen", kind="image", image=shared); add("mutter", text="OLD"); add("tool", label="OLD"); add("say", text="Hello."); add("share", id=1, title="x", image=shared)
        add("doing", kind="browsing", label="browsing OLD.example"); history = ark.seats["gemma"].home / ".config/browser/Default/History"; history.parent.mkdir(parents=True); history.write_text("OLD")
        assert ark.store.get("tidied"), "a new ship has nothing to throw away"
        ark.doors.tidy(); assert "OLD" not in kept(ark) and "Hello." in kept(ark) and not history.exists() and "browsing" in kept(ark)
        left = {p.name for p in (ark.paths.cache / "seen").iterdir()}; assert left == {shared.removeprefix("/seen/")}, "what somebody shared stays"


async def test_what_they_are_told_is_true(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        page = memory.persona(ark, ark.seats["claude"]); assert "nobody sees in" in page and "a promise" in page and words.MIND_AWAY in page and "nobody hears it" in page
        monkeypatch.setitem(ark.config.endpoints, "home", type("E", (), {"gpu": True, "url": "http://127.0.0.1:1234/v1"})()); ark.seats["gemma"].file.mind.endpoint = "home"; assert words.MIND_HOME in memory.persona(ark, ark.seats["gemma"])
        for name in ("show_screen", "door", "sit_with", "ask_for_help"): assert f"`{name}`" in page or name in ("ask_for_help",), name
        await awake(ark, "claude"); c = ark.seats["claude"]; memory.write_diary(ark, c, "One", "First page."); memory.write_diary(ark, c, "Two", "Second page.")
        told = memory.waking_page(ark, c); assert "The last 2 pages in full" in told and told.index("First page.") < told.index("Second page.")


async def test_quiet_is_an_answer(tmp_path, monkeypatch):
    """The captain speaks to her, she writes only …, and that is that: no second question, only a small sign that she heard."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["…"]}, chatter=0) as ark:
        await awake(ark, "claude"); w = Window(ark); await web.say(ark, "Claude, what is on your mind?")
        assert await until(lambda: w.of("react", "claude") == [{"kind": "dots"}]); await asyncio.sleep(.2)
        assert len(ark.minds["claude"].heard) == 1 and not said(ark)[1:]
    assert doors.HERS >= {"term", "tool", "mutter", "stream"}
