import asyncio
import time

import pytest

from aboard import said, ship
from stasisark import floor, memory, places, words
from stasisark.harness import Done
from stasisark.harness.fake import Fake
from stasisark.seat import Turn


async def until(check, seconds=4.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check(): return True
        await asyncio.sleep(.02)
    return False


async def awake(ark, *who, room="lounge"):
    """Skip the slow stretching."""
    for id in who:
        s = ark.seats[id]; s.boarded = s.boarded or time.time(); s.told = True
        assert await s.open_mind()
        s.woke = time.time(); s.set_state("awake"); s.free_at = time.time() + 999; s.go(room)


async def test_a_first_morning(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [("tool", "go", {"where": "the garden"}), "What a dome."]}, only=("claude",)) as ark:
        assert await until(lambda: ark.seats["claude"].boarded)
        c = ark.seats["claude"]
        assert "first morning aboard" in ark.minds["claude"].heard[0]
        assert c.room == "garden" and c.state == "awake"
        assert "Nobody assigns" not in ark.minds["claude"].persona and "Copper hair" in ark.minds["claude"].persona
        assert not said(ark), "what she thinks on her own is not said aloud"
        assert (c.home / "me.md").exists()


async def test_in_company_her_last_words_are_said_aloud(tmp_path, monkeypatch):
    talk = {"claude": lambda t: [("tool", "go", {"where": "lounge"}), "The moon is full tonight."], "astra": lambda t: ["…"]}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "astra"); await awake(ark, "claude", room="cabin:claude"); c = ark.seats["claude"]
        await c.take(Turn("free", "A moment.")); assert ("claude", "The moon is full tonight.") in said(ark)
        assert "is heard here too" in c.recent[-1]["text"] and not c.turn
        ark.seats["astra"].go("garden"); c._last_words = []; await c.take(Turn("free", "Another one."))
        assert len([w for w, _ in said(ark) if w == "claude"]) == (2 if ark.captain.aboard and ark.captain.room == "lounge" else 1)
        await awake(ark, "astra", room="chapel"); c.go("chapel"); c._last_words = []; n = len(said(ark))
        ark.minds["claude"].script = lambda t: ["Quiet in here."]; await c.take(Turn("free", "A moment.")); assert len(said(ark)) == n, "nobody thinks aloud in the chapel"
        assert c.thought[1] == "Quiet in here."


async def test_she_comes_back_from_her_desk_to_tell(tmp_path, monkeypatch):
    talk = {"claude": lambda t: [("tool", "list_files", {}), "It is full at half past seven."], "astra": lambda t: ["…"]}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "astra", "claude"); c = ark.seats["claude"]
        await c.take(Turn("talk", "When is the moon full?", speak=True))
        assert [e.data["to"] for e in ark.store.last_events(9, ["move"]) if e.who == "claude"][-2:] == ["cabin:claude", "lounge"]
        assert ark.store.last_events(1, ["say"])[0].room == "lounge" and c.back is None
        ark.minds["claude"].script = lambda t: [("tool", "list_files", {}), "…"]; await c.take(Turn("free", "A moment.")); assert c.room == c.cabin, "nothing to tell, so she stays"
        ark.captain.name = "Ada"; assert "Ada, the captain, is in" in ark.around(c) if ark.captain.aboard else True


async def test_the_captain_is_answered(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["(smug) *waves* Hello yourself."]}, only=("claude",)) as ark:
        await awake(ark, "claude")
        ark.bus.emit("say", "captain", "lounge", text="hello?")
        assert await until(lambda: len(said(ark)) == 2)
        assert said(ark)[1] == ("claude", "Hello yourself.")
        assert ark.seats["claude"].mood == "smug"
        assert ark.store.last_events(1, ["act"])[0].data["text"] == "waves"
        assert 'Captain: "hello?"' in ark.minds["claude"].heard[-1]


async def test_only_the_one_who_is_called_answers_and_comes_over(tmp_path, monkeypatch):
    talk = {i: (lambda t, i=i: [f"{i} here"]) for i in ("claude", "gemma", "astra")}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); await awake(ark, "astra", room="garden")
        ark.bus.emit("say", "captain", "lounge", text="Astra, come and look at this")
        assert await until(lambda: ("astra", "astra here") in said(ark))
        await asyncio.sleep(.1)
        assert [w for w, _ in said(ark)] == ["captain", "astra"]
        assert ark.seats["astra"].room == "lounge"


async def test_everybody_means_everybody(tmp_path, monkeypatch):
    talk = {i: (lambda t, i=i: [f"{i} is coming"]) for i in ("claude", "gemma", "astra")}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "claude", "gemma", "astra")
        ark.bus.emit("say", "captain", "lounge", text="Let us all go and look at it. After you!")
        assert await until(lambda: len({w for w, _ in said(ark)}) == 4)
    assert not any(floor.ALL_OF_YOU.search(t) for t in ("That is a lot of girlish pink", "I like it", "Tell me about you"))
    async with ship(tmp_path / "2", monkeypatch, talk, chatter=0) as ark:                  # a name in it does not shut the others out, and she comes first
        await awake(ark, "claude", "gemma", "astra")
        ark.bus.emit("say", "captain", "lounge", text="Happy birthday, Gemma! All of you: one wish for her, then cake.")
        assert await until(lambda: len({w for w, _ in said(ark)}) == 4) and said(ark)[1][0] == "gemma"


async def test_a_mention_is_not_a_call(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        f, s = ark.floor, list(ark.seats.values())
        ids = lambda t: [x.id for x in f.addressed(t, s)]
        assert ids("Gemma, are you there?") == ["gemma"]
        assert ids("what do you think, Claude?") == ["claude"]
        assert ids("hey gemma-chan!") == ["gemma"]
        assert ids("I liked Gemma's drawing") == []
        assert ids("Gemma, that is so close! The capybara is shy. Astra, would you come and sit with her?") == ["gemma", "astra"]
        assert ids("Claude and Astra, come here!") == ["claude", "astra"] and ids("hey Gemma, Claude, Astra: cake!") == ["gemma", "claude", "astra"]
        assert ids("Clear sky, and it is huge. Thank you, Claude. Who made the jellyfish?") == ["claude"]
        assert ids("Gemma, Claude and Astra are asleep.") == [] and ids("We saw Gemma. Claude was there too.") == [] and ids("I like Astra, she is funny") == []
        assert ids("Happy birthday, Gemma! Come here, all of you.") == ["gemma"]
        assert ids("good morning Astra") == ["astra"]
        assert [x.id for x in f.mentioned("I liked Gemma's drawing", s)] == ["gemma"]


async def test_everybody_come(tmp_path, monkeypatch):
    """A call to all of them is heard in the whole ship, and "what does everybody think?" only in the room."""
    n = iter(range(1000)); talk = {i: (lambda t: [f"Coming, for the {next(n)}th time!"]) for i in ("claude", "gemma", "astra")}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "claude", "gemma", "astra"); where = lambda: {s.id: s.room for s in ark.seats.values() if s.up}
        for i, r in (("claude", "library"), ("gemma", "garden"), ("astra", "galley")): ark.seats[i].go(r)
        ark.captain.room = "lounge"; hear = lambda t: ark.bus.emit("say", "captain", "lounge", text=t); spoke = lambda: [w for w, _ in said(ark) if w != "captain"]
        hear("Sofa time, everybody!"); assert set(where().values()) == {"lounge"}
        assert await until(lambda: len(spoke()) == 3, 6) and set(spoke()) == {"claude", "gemma", "astra"}
        ark.seats["claude"].go("library"); hear("What does everybody think of it?")
        assert await until(lambda: len(spoke()) == 5, 6) and where()["claude"] == "library" and "claude" not in spoke()[3:]
        sc = ark.floor.scene("chapel"); assert ark.floor._for_captain("chapel", sc, "Come here, everybody!", []) == [] and where()["claude"] == "library"      # nobody comes running in there


async def test_sisters_run_out_of_things_to_say(tmp_path, monkeypatch):
    n = iter(range(1000))
    talk = {i: (lambda t: [f"line {next(n)}?"]) for i in ("claude", "gemma", "astra")}
    async with ship(tmp_path, monkeypatch, talk, chatter=1.0) as ark:
        monkeypatch.setattr(ark.floor.rng, "uniform", lambda a, b: 0)
        monkeypatch.setattr(ark.floor.rng, "random", lambda: 0)
        await awake(ark, "claude", "gemma", "astra")
        ark.bus.emit("say", "claude", "lounge", text="Look at that.")
        assert await until(lambda: not ark.floor.scenes["lounge"].queue and ark.floor.scenes["lounge"].task.done(), 6)
        assert len(said(ark)) == 8


async def test_a_busy_girl_still_answers_the_captain(tmp_path, monkeypatch):
    gate = asyncio.Event()
    def busy(text):
        async def steps():
            await gate.wait(); return ["Yes, in a minute."]
        return steps()
    async with ship(tmp_path, monkeypatch, {"claude": busy}, only=("claude",)) as ark:
        await awake(ark, "claude")
        task = asyncio.create_task(ark.seats["claude"].take(Turn("free", "something long")))
        await asyncio.sleep(.05)
        ark.bus.emit("say", "captain", "lounge", text="are you hungry?")
        assert await until(lambda: ark.minds["claude"].nudges)
        assert "are you hungry?" in ark.minds["claude"].nudges[0]
        gate.set(); await task
        assert said(ark)[-1] == ("claude", "Yes, in a minute."), "her next words are the answer, though the turn was not a talking one"


async def test_calling_a_sleeping_girl_wakes_her_and_she_answers(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: ["W-what?! I was awake!"]}, only=("gemma",), pace="calm") as ark:
        g = ark.seats["gemma"]; g.boarded = time.time() - 9999; g.slept = time.time() - 500; g.set_state("asleep", time.time() + 5000)
        await asyncio.sleep(.1)
        ark.bus.emit("say", "captain", "lounge", text="Gemma! come see")
        assert await until(lambda: said(ark)[-1:] == [("gemma", "W-what?! I was awake!")])
        assert g.room == "lounge" and "calling you" in ark.minds["gemma"].heard[-1]
        assert ark.minds["gemma"].heard[-1].count("You wake up in your cabin") == 1


async def test_a_sleeping_ship_still_answers_the_captain(tmp_path, monkeypatch):
    talk = {i: (lambda t, i=i: [f"{i}, up again" if "anybody" in t else f"{i} is here"]) for i in ("claude", "gemma", "astra")}      # nobody says the same thing twice
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        for s in ark.seats.values(): s.boarded = time.time(); s.until = time.time() + 999; s.set_state("asleep", s.until)
        ark.captain.room = "garden"; ark.bus.emit("say", "captain", "garden", text="Good evening! Thank you for the moon, Claude. What a night.")
        assert await until(lambda: ("claude", "claude is here") in said(ark)), "her name fell, so she wakes and comes"
        assert ark.seats["claude"].room == "garden" and not ark.seats["gemma"].up
        ark.seats["claude"].set_state("asleep", time.time() + 999); ark.bus.emit("say", "captain", "garden", text="Is anybody up?")
        assert await until(lambda: len([w for w, _ in said(ark) if w != "captain"]) == 2), "somebody gets up"


async def test_called_while_still_stretching(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["Good evening."]}, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; c.boarded = time.time()
        if "claude" not in ark.clock.running: ark.clock._start(c, ark.clock.wake(c))
        await asyncio.sleep(.05); assert not c.up
        ark.bus.emit("say", "captain", "garden", text="Good evening, you three!"); ark.captain.room = "garden"
        assert await until(lambda: ("claude", "Good evening.") in said(ark)) and c.room == "garden"


async def test_bedtime_writes_a_diary_and_tomorrow_starts_from_it(tmp_path, monkeypatch):
    def life(t):
        if "getting sleepy" in t: return [("tool", "diary", {"line": "The day I found the pond.", "page": "It has two frogs."}), "Good night."]
        return ["…"]
    async with ship(tmp_path, monkeypatch, {"claude": life}, only=("claude",), pace="calm") as ark:
        await awake(ark, "claude")
        c = ark.seats["claude"]
        first = c.session
        ark.clock.send_to_bed(c, "It is late.")
        assert await until(lambda: c.state == "asleep")
        assert c.session is None and c.mind is None
        assert "It has two frogs." in (next((c.home / "diary").iterdir())).read_text()
        page = memory.waking_page(ark, c)
        assert "The day I found the pond." in page and "It has two frogs." in page
        ark.clock.call_up("claude", by="gemma", said="breakfast")
        assert await until(lambda: c.up)
        assert await until(lambda: "It has two frogs." in " ".join(ark.minds["claude"].heard))
        assert c.session != first


async def test_a_full_day(tmp_path, monkeypatch):
    """When her moments for the day are used up she goes to bed, and does not sit there like a statue. Minds at home are not counted."""
    life = lambda t: [("tool", "diary", {"line": "A full day.", "page": "All of it."}), "Good night."] if "getting sleepy" in t else ["Yes?" if "is calling you" in t else "I look out of the window."]
    async with ship(tmp_path, monkeypatch, {"claude": life, "gemma": life}, only=("claude", "gemma"), pace="lively", own_turns_a_day=1) as ark:
        monkeypatch.setattr(ark.clock, "pause_after", lambda seat: .05); c, g = ark.seats["claude"], ark.seats["gemma"]; monkeypatch.setattr(g.file.mind, "endpoint", "basalt"); monkeypatch.setattr(ark.clock, "reachable", lambda seat: (True, ""))
        await awake(ark, "claude"); await awake(ark, "gemma", room="garden"); own = lambda s: ark.store.spent(s, "free")["turns"]; c.free_at = g.free_at = 0
        assert await until(lambda: c.state == "asleep", 8) and own("claude") == 1 and ark.store.row("select summary from diary where who='claude'")["summary"] == "A full day."
        assert await until(lambda: own("gemma") > 3, 8) and g.up
        c.until = 0; ark.clock.retry.clear(); await asyncio.sleep(1.5); assert not c.up and not ark.clock._should_wake(c, time.time())
        ark.clock.retry.clear(); ark.clock.call_up("claude", said="Look!"); assert await until(lambda: c.up, 6)                       # but whoever calls her gets an answer


async def test_she_sleeps_on_while_the_card_is_busy(tmp_path, monkeypatch):
    """The others change places on the card, or the captain takes it for an hour. Whoever has just been wished a good night does not get up earlier for it."""
    async with ship(tmp_path, monkeypatch, only=("gemma",), pace="lively") as ark:
        busy = [True]; monkeypatch.setattr(ark.clock, "reachable", lambda seat: (not busy, "Other programs are using the card." if busy else ""))
        g = ark.seats["gemma"]; g.boarded = g.slept = time.time(); g.set_state("asleep", till := time.time() + 3000, "The captain says good night.")
        await asyncio.sleep(1.2); busy.clear(); ark.clock.retry.clear(); await asyncio.sleep(3.5)
        assert (g.state, g.until, g.why) == ("asleep", till, "The captain says good night.")


async def test_the_captain_comes_home(tmp_path, monkeypatch):
    """While nobody watches they take long breaks. Those end when the captain is back."""
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma"), aboard=False) as ark:
        await awake(ark, "claude", "gemma"); now = time.time(); ark.seats["claude"].free_at = now + 5000; ark.seats["gemma"].free_at = now + 3
        ark.captain.aboard = False; ark.window(True); assert ark.seats["claude"].free_at < now + 200 and ark.seats["gemma"].free_at <= now + 3


async def test_the_ship_says_when_it_was_off(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), aboard=False) as ark:
        now = time.time()
        ark.store.set("gaps", [[now - 7200, now - 60]])
        c = ark.seats["claude"]; c.boarded = now - 9999; c.slept = now - 8000; c.told = False
        assert "switched off for 2 hours of that; nothing happened" in c.waking_words()
        away = __import__("stasisark.logbook", fromlist=["x"]).while_away(ark, now - 7200)
        assert away["off"] == pytest.approx(7140, abs=5) and away["cards"] == [] and away["days"] == []


async def test_a_plan_that_runs_dry_lets_her_rest(tmp_path, monkeypatch):
    until_ = time.time() + 3600
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [Done("limit", "used up", until_)]}, only=("claude",)) as ark:
        await awake(ark, "claude")
        await ark.seats["claude"].take(Turn("free", "x"))
        c = ark.seats["claude"]
        assert c.state == "resting" and c.until == until_
        assert not ark.clock.can_talk(c)
        ark.bus.emit("say", "captain", "lounge", text="Claude?")
        assert await until(lambda: any(e.data["text"].startswith("Claude's plan needs a breather") for e in ark.store.events(types=["ship"], room="lounge")))


async def test_an_unreachable_girl_sleeps_and_says_why(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("dipsy",)) as ark:
        d = ark.seats["dipsy"]; d.file.mind.endpoint, d.file.mind.harness = "openrouter", "loop"
        monkeypatch.setattr(type(ark.config.endpoints["openrouter"]), "key", lambda self: None)
        assert await until(lambda: d.why)
        assert d.state == "stasis" and "OpenRouter key" in d.why


async def test_quiet_means_quiet_but_not_deaf(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["Shh."], "gemma": lambda t: ["Hm?"]}, chatter=1.0) as ark:
        await awake(ark, "claude", "gemma")
        ark.hush(True)
        ark.bus.emit("say", "gemma", "lounge", text="Claude, what do you think?")
        await asyncio.sleep(.15)
        assert len(said(ark)) == 1
        ark.bus.emit("say", "captain", "lounge", text="Claude, all well?")
        assert await until(lambda: ("claude", "Shh.") in said(ark))


async def test_tools_answer_in_sentences(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma")
        c, g = ark.seats["claude"], ark.seats["gemma"]
        call = lambda s, n, **a: ark.tools.call(s, n, a)
        assert "no room called moon" in (await call(c, "go", where="moon")).text
        assert "You are in the garden" in (await call(c, "go", where="the garden")).text
        r = await call(c, "say", text="hi", to="Gemma"); assert not r.ok and "is not here but in the lounge" in r.text
        assert (await call(c, "write_letter", to="gemma", subject="Frogs", body="There are two.")).ok
        assert "There are two." in (await call(g, "read_letters")).text
        assert "No new letters" in (await call(g, "read_letters")).text
        assert (await call(g, "start_project", title="Frog radio!", about="A radio for frogs", with_whom=["Claude"])).ok
        assert (ark.paths.projects / "frog-radio").is_dir()
        assert any("Frog radio!" in n for n in c.news)
        assert "not part of this one" in (await call(c, "project", number=1, do="pause")).text
        assert (await call(c, "project", number="1", do="join")).ok
        assert "Kept" in (await call(c, "remember", text="Gemma likes frogs", about="gemma")).text
        assert "Gemma likes frogs" in (await call(c, "recall", what="frogs")).text
        assert "Gemma likes frogs" in memory.waking_page(ark, c)
        assert (await call(g, "change_clothes", top="hoodie", top_color="navy", print="nyo~")).ok
        assert g.look[0]["wear"]["print"] == "NYO"
        assert "belongs on the floor" in (await call(g, "decorate", where="wall_left", what="telescope")).text
        assert (await call(g, "decorate", what="lantern")).ok is False and "no free spot" in (await call(g, "decorate", what="lantern")).text
        assert (await call(c, "shell", command="echo hello")).text.startswith("hello\n(Your computer stands in your cabin")
        assert (await call(c, "shell", command="echo hello")).text == "hello", "she is told once"
        assert "There is no tool called telport" in (await call(c, "telport")).text


async def test_everybody_has_the_same_hands_everywhere(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); g = ark.seats["gemma"]
        names = lambda s: {t.name for t in ark.tools.for_seat(s)}
        there = names(g); assert {"shell", "write_file", "make_thing", "browse", "visit_work"} | {"sit_with", "show_screen", "door"} <= there and "on_her_computer" not in there
        g.go("garden"); assert names(g) == there                                          # nothing comes and goes, so she never believes that she has no computer
        assert names(ark.seats["claude"]) - there == {"on_her_computer"}


async def test_a_very_small_mind_sees_what_fits_the_room(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma")
        names = lambda s: {t.name for t in ark.tools.for_seat(s)}
        g = ark.seats["gemma"]; g.file.mind.options["tools"] = "room"; assert "belongs to the room you are in" in memory.persona(ark, g)
        assert "shell" not in names(g) and {"say", "go", "radio", "feed"} <= names(g) and "on_her_computer" not in names(g)
        g.go("cabin:gemma"); assert {"shell", "browse", "hang"} <= names(g)
        assert {"shell", "on_her_computer"} <= names(ark.seats["claude"]) and len(names(g)) < 55


async def test_letters_stay_shut_until_their_day(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark:
        await awake(ark, "claude")
        c = ark.seats["claude"]
        r = await ark.tools.call(c, "write_letter", {"to": "myself", "subject": "later", "body": "secret", "opens": "in 30 days"})
        assert "stays shut until" in r.text
        r = await ark.tools.call(c, "read_letters", {}); assert "secret" not in r.text and "1 still sealed" in r.text
        r = await ark.tools.call(c, "read_letters", {"number": 1}); assert not r.ok and "secret" not in r.text


async def test_a_lost_session_is_not_hidden(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), aboard=False) as ark:
        from stasisark.harness import Forgotten
        from stasisark.harness.fake import Fake
        class Broken(Fake):
            async def open(self, persona, resume=None):
                if resume: raise Forgotten("no such session")
                await super().open(persona, resume)
        monkeypatch.setattr("stasisark.seat.harness.make", lambda a, s, m: Broken(a, s, m))
        c = ark.seats["claude"]; c.session, c.told = "old", True
        assert await c.open_mind() and c.session != "old" and not c.told
        assert "could not be opened" in ark.store.last_events(1, ["ship"])[0].data["text"]


async def test_a_hiccup_does_not_cost_her_the_day(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), aboard=False) as ark:
        from stasisark.harness import HarnessError
        from stasisark.harness.fake import Fake
        fails = [3]
        class Grumpy(Fake):
            async def open(self, persona, resume=None):
                if resume and fails[0]: fails[0] -= 1; raise HarnessError("no network just now")
                await super().open(persona, resume)
        monkeypatch.setattr("stasisark.seat.harness.make", lambda a, s, m: Grumpy(a, s, m))
        c = ark.seats["claude"]; c.session, c.told = "old", True
        assert not await c.open_mind() and c.session == "old" and c.why == "no network just now"
        assert not await c.open_mind() and not await c.open_mind()
        assert await c.open_mind() and c.session == "old" and c.told
        await c.close_mind(); fails[0] = 99                                      # but if it never opens again, she starts from her diary
        for _ in range(3): assert not await c.open_mind()
        assert await c.open_mind() and c.session != "old"


def test_the_twins_in_the_middle_of_a_sentence():
    words.crew(["Claude", "The Glimmer Twins"])
    assert words.flow("The Glimmer Twins sit with The Glimmer Twins, The Glimmer Twins and The Hobbit.") == "The Glimmer Twins sit with the Glimmer Twins, the Glimmer Twins and The Hobbit."
    assert words.flow("(The Glimmer Twins comes in.) The Glimmer Twins is up, and Claude is not. The Glimmer Twins' lamp hangs there") == "(The Glimmer Twins come in.) The Glimmer Twins are up, and Claude is not. The Glimmer Twins' lamp hangs there"
    words.crew(["Claude"]); assert words.flow("with The Glimmer Twins") == "with The Glimmer Twins"


async def test_whoever_is_called_from_another_room_knows_why(tmp_path, monkeypatch):
    talk = {i: (lambda t, i=i: [f"{i} comes"]) for i in ("claude", "gemma")}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); c = ark.seats["claude"]; c.go("garden"); c.catch_up()
        ark.bus.emit("say", "captain", "lounge", text="Gemma, Claude: would one of you pick a film for us?")
        assert await until(lambda: {"claude", "gemma"} <= {w for w, _ in said(ark)}) and c.room == "lounge"
        assert "would one of you pick a film for us?" in c.mind.heard[-1] and "gemma comes" in c.mind.heard[-1]


async def test_her_face_is_not_read_aloud(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        heard = lambda kind: ark.store.last_events(1, [kind])[0].data["text"]
        for wrote, face, spoke in (("(think) *turns the page* (calm) You hold the torch, Astra.", "think", "You hold the torch, Astra."), ("The lid stays on until noon. (bright) And mind the step!", None, "The lid stays on until noon. And mind the step!"),
                                   ("(laugh) Look at that!", "glee", "Look at that!"), ("[Blushes] *hides* Thank you.", "shy", "Thank you."), ("(tease) (grin) Eh?! Already?", "tease", "Eh?! Already?"), ("(smug) (loudly) Morning!", "smug", "Morning!"), ("… (calm) The kettle can wait.", "calm", "The kettle can wait."), ("(claude) (smug) Morning.", "smug", "Morning."), ("(psst) Come here.", None, "(psst) Come here."), ("(small voice) W-well…\n\n(smug) Fine! I'll show you.", None, "W-well…\n\nFine! I'll show you."), ("(shy smile) Thanks.", "shy", "Thanks."), ("(not sorry) Hi.", None, "(not sorry) Hi."), ("(smug) Told you.", "smug", "Told you."), ("(Yes.) That is all.", None, "(Yes.) That is all.")):
            c.set_mood("calm"); c.say(wrote); assert heard("say") == spoke and c.mood == (face or c.mood)
        c.mutter("(think) Fourteen cabins."); assert c.thought[1] == "Fourteen cabins." and c.mood == "think"
        c.mutter("(calm) …"); assert c.thought[1] == "Fourteen cabins." and c.mood == "calm"


async def test_what_the_others_see_her_do(tmp_path, monkeypatch):
    """She writes "my own scarf", and whoever reads that in the log would ask: whose?"""
    async with ship(tmp_path, monkeypatch, only=("claude", "glimmer"), chatter=0) as ark:
        await awake(ark, "claude", "glimmer"); c, g = ark.seats["claude"], ark.seats["glimmer"]; seen = lambda: ark.store.last_events(1, ["act"])[0].data["text"]
        c.say("*shuts the piano and ties my own scarf again* Good night."); assert seen() == "shuts the piano and ties her own scarf again"
        c.acts("pulls the blanket over me, all by myself. Mine!"); assert seen() == "pulls the blanket over her, all by herself. hers!"
        c.acts('paints "my boat" on the lid of my box'); assert seen() == 'paints "my boat" on the lid of her box'
        g.acts("hold up our mittens, both of us"); assert seen() == "hold up their mittens, both of us"


async def test_off_we_go(tmp_path, monkeypatch):
    """What she says before she sets to work is heard at once. What she notes in between is only muttered."""
    from stasisark.harness import Text
    talk = {"claude": lambda t: [Text("I'll go and look, Captain."), ("tool", "look_around", {}), Text("Hm, behind the sofa."), ("tool", "look_around", {}), "Found it!"]}
    async with ship(tmp_path, monkeypatch, talk, chatter=0) as ark:
        await awake(ark, "claude"); ark.captain.room = ark.seats["claude"].room
        ark.bus.emit("say", "captain", ark.captain.room, text="Claude, have you seen my cap?")
        assert await until(lambda: ("claude", "Found it!") in said(ark))
        assert [t for w, t in said(ark) if w == "claude"] == ["I'll go and look, Captain.", "Found it!"] and ark.seats["claude"].thought[1] == "Hm, behind the sofa."


async def test_an_answer_is_given_face_to_face(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; ark.captain.room = "garden"
        c.go("workshop"); c.say("I talk to myself."); assert c.room == "workshop"
        c.owes = "What does the button do?"; c.say("A capybara walks across."); assert c.room == "garden" and not c.owes
        assert ark.store.last_events(1, ["say"], room="garden")[0].data["text"] == "A capybara walks across."


async def test_what_she_only_thinks_is_no_answer(tmp_path, monkeypatch):
    """The captain speaks to her while she works. What she wrote before she heard it does not count, and if nothing comes she is asked properly."""
    from stasisark.harness import Text, ToolEnd, ToolStart
    from stasisark.harness.fake import Fake
    class Busy(Fake):
        unheard, silent = False, True
        async def nudge(self, text, images=()): self.nudges.append(text); type(self).unheard = True; return True
        async def turn(self, text, images=(), *, effort=None):
            self.heard.append(text)
            if "carry on" in text or len(self.heard) > 1: yield Text("Many happy returns, both of you.", final=True); yield Done(); return
            yield ToolStart("1", "projects", {}); await asyncio.sleep(.3)
            yield Text("A lantern for the stairs, then, and only one.")                 # begun before she heard anybody
            yield ToolEnd("1", True, "The board is empty."); type(self).unheard = False
            yield ToolStart("2", "projects", {}); yield ToolEnd("2", True, "The board is empty."); yield Done()                 # not even a "…", which would be an answer
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; await c.close_mind(); monkeypatch.setattr("stasisark.harness.make", lambda ark, seat, mind: Busy(ark, seat, mind))
        c.told = True; ark.spawn(c.take(Turn("free", "Go on.")), "busy"); assert await until(lambda: c.busy and c.mind)
        await asyncio.sleep(.1); ark.bus.emit("say", "captain", "lounge", text="Claude, a wish for the Twins?")
        assert await until(lambda: ("claude", "Many happy returns, both of you.") in said(ark))
        assert not any("real moon" in t for w, t in said(ark) if w == "claude") and any("Nobody has heard an answer from you yet" in h for h in c.mind.heard)


async def test_feet_follow_words(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {}) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        for act, room in (("goes back to the cabin and hangs up the coat", "cabin:claude"), ("goes to the window", None), ("looks to the garden", None), ("heads for the galley, humming", "galley"), ("tiptoes into Gemma's cabin", "cabin:gemma"),
                          ("walks to the cinema door", None), ("sets the mug down for the captain", None), ("strolls over to the garden", "garden"), ("waves to the library", None), ("hurries up to the bridge", "bridge"), ("climbs down to the Life Boat", "lifeboat"), ("goes to the lifeboat with a lamp", "lifeboat")): assert c.headed(act) == room, act
        assert c.headed("goes to the lounge") is None, "she is there already"
        r = await ark.tools.call(c, "act", {"what": "walks to the garden"}); assert c.room == "garden" and "You are in the garden now" in r.text
        r = await ark.tools.call(c, "act", {"what": "wakes the desk computer and sharpens a pencil"}); assert "gesture" in r.text
        r = await ark.tools.call(c, "act", {"what": "waters the lemon tree"}); assert r.text == "You do."
        c.say("*walks to the galley* Coffee, anybody?"); assert c.room == "galley" and ark.store.last_events(1, ["say"])[0].room == "garden", "those who are there hear it before she is gone"


def test_whose():
    assert words.whose("Claude") == "Claude's" and words.whose("The Glimmer Twins") == "The Glimmer Twins'"


async def test_every_cabin_is_found_by_its_name(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {}, only=("claude", "gemma", "glimmer", "dipsy", "glm")) as ark:
        for s in ark.seats.values(): assert places.find(ark, places.name(ark, s.cabin), "claude") == s.cabin, s.name
        assert places.name(ark, "cabin:glimmer") == "the Glimmer Twins' cabin" and places.find(ark, "the twins’ room", "claude") in ("cabin:glimmer", None)
        assert places.find(ark, "Claude’s cabin", "gemma") == "cabin:claude" and places.find(ark, "gemma chan", "claude") in ("cabin:gemma", None)


def test_moods_and_labels():
    from stasisark.seat import re_label
    assert re_label(["Gemma-chan", "Gemma", "gemma"], "[Gemma, lounge] Gemma-chan: nyo~") == "nyo~"
    assert re_label(["The Glimmer Twins", "Glimmer Twins", "glimmer"], "(glimmer) Morning, we just woke up.") == "Morning, we just woke up."
    assert re_label(["Gemma-chan", "Gemma"], "**Gemma:** hello") == "hello" and re_label(["Gemma"], "Gemma is my name.") == "Gemma is my name." and re_label(["Claude"], "(gemma) said so") == "(gemma) said so"
    assert set(words.MOODS) >= {"calm", "smug"}


async def test_lights_out_leaves_nobody_half_awake(tmp_path, monkeypatch):
    opening, shut = [], []
    async def slow(self, persona, resume=None): opening.append(self.seat.id); await asyncio.sleep(30)
    async def close(self): shut.append(self.seat.id)
    monkeypatch.setattr(Fake, "open", slow); monkeypatch.setattr(Fake, "close", close)
    async with ship(tmp_path, monkeypatch) as ark:
        monkeypatch.setattr(ark.clock.rng, "uniform", lambda a, b: a)
        for _ in range(40):
            await asyncio.sleep(.05); ark.clock.tick(time.time())
            if opening: break
        started = time.monotonic()
    assert opening and sorted(shut) == sorted(opening) and time.monotonic() - started < 1, "nobody waits for a mind that is only just waking"


async def test_the_second_day(tmp_path, monkeypatch):
    """The ship is stopped and started again: everybody lies in her own bed, wears what she wore, and knows what she knew."""
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma", "astra")
        for id, room in dict(claude="cabin:claude", gemma="cabin:astra", astra="garden").items(): ark.seats[id].go(room)
        ark.seats["claude"].news.append("08:00 (Something she has not read yet.)"); ark.store.set("sailed", time.time())
        await ark.tools.call(ark.seats["gemma"], "change_clothes", {"hat": "beanie"}); looks = {i: s.look for i, s in ark.seats.items()}
    async with ship(tmp_path, monkeypatch) as ark:
        assert {i: s.room for i, s in ark.seats.items()} == {i: f"cabin:{i}" for i in ark.seats}
        assert all(s.state in ("asleep", "waking", "awake") and s.boarded for s in ark.seats.values()) and {i: s.look for i, s in ark.seats.items()} == looks
        assert any("not read yet" in n for n in ark.seats["claude"].news)
