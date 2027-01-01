"""The younger sisters' harness against a stand-in server: what she hears, what comes out, and what is left on disk."""

import asyncio
import base64
import contextlib
import json
import time
from types import SimpleNamespace

import aiohttp
import pytest

from stasisark.config import Endpoint, Mind
from stasisark.endpoints import Endpoints
from stasisark.harness import Delta, Done, HarnessError, Image, Text, ToolEnd, ToolStart, loop, make
from stasisark.reactor import ReactorBusy
from stasisark.tools import Result
from tests.mocks.openai_like import HANG_UP, Error, OpenAILike, Row, call, end, say, think, usage, wait

LOOK = call("look_around", {})


class Card:
    """A reactor that always has room, and keeps count."""
    def __init__(self): self.held, self.shifts, self.impatient, self.busy = 0, 0, False, ""
    def wanted(self, who): return self.impatient

    @contextlib.asynccontextmanager
    async def shift(self, seat, mind):
        if self.busy: raise ReactorBusy(self.busy)
        self.held += 1; self.shifts += 1
        try: yield
        finally: self.held -= 1


@pytest.fixture
async def home(ark, monkeypatch):
    """`await home(server)` wakes Qwen with her mind on it."""
    monkeypatch.setattr(loop, "TRIES", (.01, .02, .03))
    ark.config.endpoints.clear()                            # nothing in here may reach a real server
    async with aiohttp.ClientSession() as ark.http, OpenAILike("basalt", Qwen4=Row(loaded=True, efforts=["none", "low", "high"])) as server:
        ark.endpoints, ark.reactor, ark.server = Endpoints(ark), Card(), server
        minds = []
        async def wake(resume=None, server=server, persona="You are Qwen.", effort="low", **options):
            ark.config.endpoints["home"] = Endpoint("home", server.kind, server.base, gpu=server.kind != "openrouter", key_env="NOT_A_KEY" if server.kind != "openrouter" else "MOCK_KEY")
            monkeypatch.setenv("MOCK_KEY", "good")
            m = make(ark, ark.seats["qwen"], Mind("loop", next(iter(server.models)), effort, "home", options))
            await m.open(persona, resume); minds.append(m)
            return m
        yield wake
        for m in minds: await m.close()


async def live(mind, text="Hello!", images=(), **kw) -> list:
    steps = [s async for s in mind.turn(text, images, **kw)]
    assert isinstance(steps[-1], Done) and sum(isinstance(s, Done) for s in steps) == 1
    assert {s.id for s in steps if isinstance(s, ToolStart)} == {s.id for s in steps if isinstance(s, ToolEnd)}
    return steps


def words(steps, kind="text"): return "".join(s.text for s in steps if isinstance(s, Delta) and s.kind == kind)
def texts(steps): return [(s.text, s.final) for s in steps if isinstance(s, Text)]
def ends(steps): return [(s.ok, s.text) for s in steps if isinstance(s, ToolEnd)]
def sent(server, n=-1): return [(m["role"], m["content"]) for m in server.chats[n]["messages"]]


# ---- an ordinary turn -------------------------------------------------------------------
async def test_her_words_come_before_her_deeds(ark, home):
    """"Come along!" is said in this room, and then she goes. So whoever listens has heard it before the tool runs."""
    mind = await home(); ark.server.answers = [[*say("Come and stand behind me."), *LOOK], say("Here we are.")]; order = []
    was = ark.tools.call
    async def called(*a): order.append("goes"); return await was(*a)
    ark.tools.call = called
    async for step in mind.turn("What does the button do?"):
        await asyncio.sleep(.02)                                    # a listener who takes a moment
        if isinstance(step, Text): order.append(step.text)
    assert order == ["Come and stand behind me.", "goes", "Here we are."]


async def test_think_do_and_answer(ark, home):
    mind, s = await home(), ark.server
    s.answers = [[*think("Who is here?"), *say("Let me look."), *LOOK, *call("say", {"text": "Morning!"}, index=1)], [*think("Four."), *say("There are four lemons."), *usage(prompt_tokens=400, completion_tokens=10)]]
    steps = await live(mind, "[16:53 · the lounge]\nCaptain: \"how many?\"")
    assert words(steps, "thought") == "Who is here?Four." and texts(steps) == [("Let me look.", False), ("There are four lemons.", True)] and steps[-1] == Done()
    assert [(t.name, t.args) for t in steps if isinstance(t, ToolStart)] == [("look_around", {}), ("say", {"text": "Morning!"})] and ark.tools.calls[1] == ("qwen", "say", {"text": "Morning!"})
    first, second = s.chats
    assert [m["role"] for m in second["messages"]] == ["system", "user", "assistant", "tool", "tool"] and second["messages"][0]["content"] == "You are Qwen."
    a, looked, spoke = second["messages"][2:]
    assert a["reasoning_content"] == "Who is here?" and [c["id"] for c in a["tool_calls"]] == [looked["tool_call_id"], spoke["tool_call_id"]] and "four lemons" in looked["content"]
    assert second["messages"][:2] == first["messages"] and second["tools"] == first["tools"], "the beginning must stay the same, or the server reads everything again"
    assert first["reasoning_effort"] == "low" and first["HEADERS"]["x-session-id"] == mind.session
    u = mind.usage
    assert (u.turn_in, u.turn_out, u.context_tokens, u.context_limit) == (500, 30, 410, 32768) and ark.reactor.held == 0
    s.answers = [say("Bye!")]
    await live(mind, "Goodbye!", effort="none")
    assert sent(s)[-2:] == [("assistant", "There are four lemons."), ("user", "Goodbye!")] and "reasoning_content" not in s.chats[-1]["messages"][-2] and s.chats[-1]["reasoning_effort"] == "none"


async def test_calls_a_small_mind_gets_nearly_right(ark, home):
    mind, s = await home(), ark.server
    s.answers = [say("Hm.\n<tool_call>\n{\"name\": \"functions.say\", \"arguments\": \"{'text': 'by hand'}\"}\n</tool_call>"),
                 [*call("say", "just words", id=None), *call("Look-Around", "", id=None, index=1)],                        # no id, no JSON, another spelling
                 [*call("say", '{"text": "one"}', id="a"), *call("say", '{"text": "two"}', id="b")],                       # both of them number 0
                 [*call("say", "{\"text\": [}", id="c"), *call("launch", {}, id="d", index=1)], say("Done.")]
    steps = await live(mind)
    assert [c[1:] for c in ark.tools.calls] == [("say", {"text": "by hand"}), ("say", {"text": "just words"}), ("look_around", {}), ("say", {"text": "one"}), ("say", {"text": "two"}), ("launch", {})]
    assert texts(steps) == [("Hm.", False), ("Done.", True)]
    bad, unknown = ends(steps)[-2:]
    assert not bad[0] and 'for example {"text": "…"}' in bad[1] and unknown == (False, "There is no tool called launch.")
    for q in s.chats:
        for m in q["messages"]:
            for c in m.get("tool_calls", []): assert isinstance(json.loads(c["function"]["arguments"]), dict) and c["id"]


WROTE = '{"name": "look_around", "arguments": {}}'

@pytest.mark.parametrize("then", [LOOK, say(WROTE), [*say("Oh! Here."), *LOOK]])
async def test_a_call_in_the_middle_of_her_words_was_meant(ark, home, then):
    """She goes on talking after it, so nothing is done yet. She is asked once, does it, and nobody hears any brackets."""
    mind = await home(); ark.server.answers = [say(f"Let me see.\n{WROTE}\nI wonder what is there."), then, say("A tree!")]; steps = await live(mind)
    assert [t for t, _ in texts(steps)][-1] == "A tree!" and texts(steps)[0][0] in ("Let me see.", "Oh! Here.") and len(texts(steps)) == 2 and [s.name for s in steps if isinstance(s, ToolStart)] == ["look_around"]
    assert sent(ark.server, 1)[-1] == ("user", loop.SHOWN.format(name="look_around")) and "I wonder" in sent(ark.server, 1)[-2][1]


@pytest.mark.parametrize("then", ["…", "I was only showing Gemma how it is done.", f"Like this: {WROTE} and that is all."])
async def test_a_call_in_the_middle_of_her_words_was_only_shown(ark, home, then):
    mind = await home(); wrote = f"It is easy, Gemma. You write\n{WROTE}\nand there you are."; ark.server.answers = [say(wrote), say(then), say("Hm.")]; steps = await live(mind)
    assert texts(steps) == [(wrote, True)] and not any(isinstance(s, ToolStart) for s in steps) and len(ark.server.chats) == 2


async def test_what_somebody_gave_her_to_read_is_no_question(ark, home):
    """Word for word what stood in a page or in somebody's words, and she goes on talking: a quote, and nothing to ask about."""
    mind = await home(); ark.server.answers = [say(f"Dipsy wrote {WROTE} there. Funny!"), say("Hm.")]; steps = await live(mind, f"Dipsy: \"Look: {WROTE}\"")
    assert len(texts(steps)) == 1 and not any(isinstance(s, ToolStart) for s in steps) and len(ark.server.chats) == 1


@pytest.mark.parametrize("then, does", [(say(WROTE), True), (LOOK, True), (say("…"), False), (say("No, I will not."), False)])
async def test_an_older_sister_shows_her_the_right_call(ark, home, then, does):
    """She writes exactly what Claude told her to write. That might be a quote as well, so she is asked, and the second time it is her own."""
    mind = await home(); ark.server.answers = [say(WROTE), then, say("A tree!")]; steps = await live(mind, f"Claude: \"Gemma, write this and nothing after it: {WROTE}\"")
    assert [s.name for s in steps if isinstance(s, ToolStart)] == ["look_around"] * does and texts(steps) == [("A tree!", True) if does else (WROTE, True)] and len(ark.server.chats) == 2 + does


async def test_an_answer_cut_off_in_the_middle_of_a_call(ark, home):
    mind, s = await home(), ark.server
    s.answers = [[*call("look_around", {}), *call("say", '{"text": "a very long st', index=1), *end("length")], [*say('<tool_call>{"name": "say", "arguments": {"text": "a very lo'), *end("length")], say("Shorter, then.")]
    steps = await live(mind)
    assert [c[1] for c in ark.tools.calls] == ["look_around"] and [ok for ok, _ in ends(steps)] == [True, False, False] and "smaller pieces" in ends(steps)[1][1] and "smaller pieces" in ends(steps)[2][1]


# ---- pictures ----------------------------------------------------------------------------
async def test_pictures_are_shown_kept_and_let_go(ark, home):
    async def see(seat, name, args): return Result("A lemon.", [Image(b"PNG!", "image/png")])
    ark.tools.call = see
    mind, s = await home(), ark.server
    s.answers = [LOOK, say("Yellow."), Error(400, "Cannot decode image"), Error(400, "Cannot decode image"), say("I cannot see it.")]
    await live(mind, "Look!", [Image(b"JPG!", "image/jpeg")])
    shown = s.chats[1]["messages"]
    assert shown[1]["content"] == [{"type": "text", "text": "Look!"}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,SlBHIQ=="}}] and shown[3]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    again = await home(mind.session)
    assert (await live(again, "And now?"))[-1] == Done()                # the server chokes on a picture, wherever it is put: go on without them
    assert not any(isinstance(c, list) for _, c in sent(s)) and "(There was a picture here.)" in sent(s)[1][1]


# ---- knowing when to stop ------------------------------------------------------------------
async def test_the_same_thing_again_and_again(ark, home):
    mind, s = await home(), ark.server
    s.answers = [LOOK] * 9
    steps = await live(mind)
    assert len(ark.tools.calls) == 4 and steps[-1].reason == "end" and "five times" in steps[-1].error and len(s.chats) == 5
    results = [m["content"] for m in s.chats[-1]["messages"] if m["role"] == "tool"]
    assert ["times in a row" in r for r in results] == [False, False, True, True]
    s.answers = [LOOK, call("say", {"text": "a"}), LOOK, call("say", {"text": "a"}), LOOK, say("Fine.")]
    assert (await live(mind))[-1] == Done()


async def test_the_same_word_to_a_small_one(ark, home):
    """Whoever wants to know how often it speaks of rain says the same to it ten times, and counts. Only if the same answer comes each time it is a circle."""
    done = []
    async def does(seat, name, args): done.append(name); return Result(f"\"Pip\" says:\n> rain and {('fog', 'wind')[len(done) % 2] if len(done) < 12 else 'rain'}")
    ark.tools.call = does; mind, s = await home(), ark.server; wake = call("wake_cradle", {"number": 1, "say": "rain"}); s.answers = [wake] * 10 + [call("tend_cradle", {"number": 1, "do": "measured", "text": "5 of 10 speak of fog.", "how": "ten times the word rain"}), say("Done.")]
    assert texts(await live(mind)) == [("Done.", True)] and done == ["wake_cradle"] * 10 + ["tend_cradle"] and "times in a row" not in str(s.chats); s.answers = [wake] * 9; assert "five times" in (await live(mind))[-1].error


async def test_the_same_key_in_a_game(ark, home):
    """Right, Right, Right is how one plays, and down, down, down is how one reads. Nobody stops her as long as something else comes of it. Four times the same note on the fridge are enough, whatever its number is."""
    async def does(seat, name, args): ark.tools.calls.append(args); return Result(f"Number {min(len(ark.tools.calls), 9)}.")
    ark.tools.call = does; mind, s = await home(), ark.server; right = call("shell", {"command": "terminal press Right"})
    for again in (call("scroll", {"to": "down"}), right):
        ark.tools.calls.clear(); s.answers = [again] * 9 + [say("I won!")]; assert texts(await live(mind)) == [("I won!", True)] and len(ark.tools.calls) == 9 and "times in a row" not in str(s.chats)
    s.answers = [right] * 9; assert "five times" in (await live(mind))[-1].error and len(ark.tools.calls) == 13, "at the wall it is the same thing again"
    for note in (call("leave_note", {"text": "Tea?"}), call("shell", {"command": "npm test"})): ark.tools.calls.clear(); s.answers = [note] * 9; assert "five times" in (await live(mind))[-1].error and len(ark.tools.calls) == 4


async def test_a_turn_has_an_end(ark, home):
    mind, s = await home(), ark.server
    s.answers = [lambda q: [*say("Next."), *call("say", {"text": str(len(q["messages"]))})]] * 40
    steps = await live(mind)
    assert len(s.chats) == 24 and len(ark.tools.calls) == 23 and "no more tools" in sent(s)[-1][1] and texts(steps)[-1] == ("Next.", True) and steps[-1] == Done(more=True)          # she would have gone on
    s.answers = [say("Hello again.")]
    assert (await live(mind, "Hi!"))[-1] == Done() and ("tool", "(This was not done: the moment ended first.)") in sent(s)


async def test_when_she_rests_her_moment_is_over(ark, home):
    """Some minds cannot stop: they say their word and rest, and when they are asked what comes next they look around, say it again in other words and rest again, until the turn has no more rounds."""
    ark.tools.tools.append(SimpleNamespace(name="rest", about="Take a break.", schema={"type": "object", "properties": {}}, params={}, required=[])); does, good = ark.tools.call, [True]
    async def called(seat, name, args): r = await does(seat, name, args); return Result("Good. Stop here and enjoy it.", ok=good[0]) if name == "rest" else r
    ark.tools.call = called; mind, s, n = await home(), ark.server, iter(range(99)); did = lambda: [c[1] for c in ark.tools.calls]
    rest, sits = call("rest", {}), lambda q: [*call("say", {"text": f"The kettle is on, number {next(n)}."}), *call("rest", {}, index=1)]
    async def lives(*answers, aloud, **k): ark.seats["qwen"].turn = SimpleNamespace(speak=aloud); ark.tools.calls.clear(); s.chats.clear(); s.answers = [*answers]; return await live(mind, **k)
    steps = await lives(*[sits, LOOK] * 12, aloud=True); assert did() == ["say", "rest"] and len(s.chats) == 1 and steps[-1] == Done(), "in a talk she has given her word, and nothing is left undone"
    steps = await lives(*[sits, LOOK] * 12, aloud=False); assert did() == ["say", "rest", "look_around", "say", "rest"] and steps[-1] == Done(), "in a moment of her own she may think of one more thing"
    steps = await lives(rest, say("Good night, all."), aloud=False); assert texts(steps) == [("Good night, all.", True)]
    steps = await lives(rest, LOOK, rest, say("Yes, I am here."), aloud=True); assert texts(steps) == [("Yes, I am here.", True)], "whoever waits for her words still gets them"
    good[0] = False; steps = await lives(sits, say("No chair is free."), aloud=True); assert texts(steps) == [("No chair is free.", True)], "she has not sat down at all"; good[0] = True
    async def spoken_to(seat, name, args):
        if name == "rest" and did().count("rest") == 0: await mind.nudge("Captain: \"Is there tea?\"")
        return await called(seat, name, args)
    ark.tools.call = spoken_to; steps = await lives(sits, say("There is!"), say("…"), aloud=True); assert ("There is!", False) in texts(steps) or ("There is!", True) in texts(steps), "and who speaks to her then is heard"


async def test_others_are_waiting_for_the_card(ark, home):
    mind, s = await home(), ark.server
    def impatient(q): ark.reactor.impatient = True; return LOOK
    s.answers = [impatient, say("I will finish this later.")]
    steps = await live(mind)
    assert texts(steps) == [("I will finish this later.", True)] and "nearly over" in sent(s)[-1][1] and len(s.chats) == 2 and steps[-1] == Done(more=True)
    s.answers = [LOOK]; assert (await live(mind))[-1] == Done(more=True) and not s.answers, "somebody waited already when she began, so nothing of what she wanted was done"


async def test_going_round_in_circles(ark, home):
    mind, s = await home(), ark.server
    s.answers = [[*say("Well. "), *(p for _ in range(900) for p in [*say("I am a lemon tree. "), *wait(.001)])]]
    steps = await live(mind)
    assert texts(steps) == [("Well. I am a lemon tree", True)] and len(words(steps)) < 3000 and mind.usage.turn_out > 0
    for _ in range(40):
        if s.gone: break
        await asyncio.sleep(.02)
    assert s.gone == 1, "the server must not go on writing"


@pytest.mark.parametrize("size", [1, 6, 999])
@pytest.mark.parametrize("wrote, hers", [
    ("Sure!\n[Gemma, lounge] Nyo~ me too!", "Sure!"), ("[Qwen, lounge] Sure!\n16:54 Gemma-chan: \"Nyo~\"", "Sure!"), ("Qwen: Sure!\nGemma: Me too!", "Sure!"), ("Sure!\n\n**Captain:** \"Good.\"", "Sure!"),
    ("Sure!\n16:55 (Gemma-chan comes in.)\nHi!", "Sure!"), ("Sure!\n[Tuesday 23 December 2026, 16:55 · the lounge · here: Gemma-chan]", "Sure!"),
    ("Gemma: catch!\nGot it?", "Gemma: catch!\nGot it?"), ("Presents:\nGemma: a beret\nNeon: a lamp", "Presents:\nGemma: a beret\nNeon: a lamp"), ("[laughs] Gemma's idea.\n16:53 was early.", "[laughs] Gemma's idea.\n16:53 was early.")])
async def test_she_speaks_only_for_herself(ark, home, wrote, hers, size):
    mind = await home(); ark.server.answers = [say(wrote, size)]
    steps = await live(mind)
    assert texts(steps) == [(hers, True)] and words(steps).strip() == hers


@pytest.mark.parametrize("size", [1, 6, 999])
@pytest.mark.parametrize("wrote", [
    "Three things I found:\n[Gemma 4 model card](https://example.org/a) is the first.\n[A lamp](https://example.org/b) is the second.", "[Claude's constitution](https://example.org/c) is long, and I like the end of it best.",
    "Here is the little play you wanted:\n\nGemma: \"Who took the lamp?\"\nClaude: \"Not me.\"\n\nThat is all of it. Do you like it?", "[Neon sign] is what I would call the picture. It has pink light all over.",
    "My puzzle:\n[Mini crossword]\n1 across: a yellow fruit\n2 down: it shines", "Credits:\nClaude: drawing\nGemma: music\nAnd me: everything else.", "[Claude and Gemma are asleep, so I will be quiet.] Good night, captain!",
    "Our plan:\n10:00 Claude: lemon cake\n11:00 Gemma: a film\n12:00 we all sleep"])
async def test_what_she_writes_about_others_is_hers(ark, home, wrote, size):
    """A list, a play, a link that begins with somebody's name: whole, and the tool after it is used."""
    mind = await home(); ark.server.answers = [[*say(wrote, size), *LOOK], say("…")]
    steps = await live(mind); assert texts(steps)[0][0] == wrote and [s.name for s in steps if isinstance(s, ToolStart)] == ["look_around"]


async def test_a_thought_is_not_an_answer(ark, home):
    mind, s = await home(), ark.server
    s.answers = [think("I should say hello."), say("Hello!")]
    assert texts(await live(mind)) == [("Hello!", True)] and "Nobody heard" in sent(s)[-1][1]
    s.answers = [[*think("Hm " * 50), *end("length")]] * 3
    steps = await live(mind)
    assert steps[-1].reason == "error" and "no words came out" in steps[-1].error and s.chats[-1]["reasoning_effort"] == "none" and len(s.chats) == 4
    s.answers = [LOOK, []]                                          # she did something and has nothing to add: fine, when she is by herself
    assert (await live(mind))[-1] == Done() and len(s.chats) == 6
    ark.seats["qwen"].turn = SimpleNamespace(speak=True)
    s.answers = [LOOK, [], say("Four lemons!")]                     # but somebody is waiting now
    assert texts(await live(mind)) == [("Four lemons!", True)]


# ---- spoken to in the middle ------------------------------------------------------------------
async def test_a_word_between_two_things(ark, home):
    mind, s, words_in = await home(), ark.server, iter(['Captain: "lemonade?"'])
    assert not await mind.nudge("Too early.")
    async def interrupted(seat, name, args):
        for w in words_in: assert await mind.nudge(w); break
        return Result("Done.")
    ark.tools.call = interrupted
    s.answers = [[*say("I draw."), *LOOK], say("Yes please!"), say("…")]
    assert texts(await live(mind)) == [("I draw.", False), ("Yes please!", False), ("…", True)]
    assert sent(s, 1)[-1] == ("user", 'Captain: "lemonade?"') and "go on with what you were doing" in sent(s, 2)[-1][1]
    assert not await mind.nudge("Too late.")
    words_in = iter(['Captain: "still there?"'])
    s.answers = [LOOK, call("say", {"text": "Hm?"}), say("Yes, I just had to look."), LOOK, say("Done.")]      # she does something else before she answers
    assert texts(await live(mind, "Go on.")) == [("Yes, I just had to look.", False), ("Done.", True)] and sum("go on with what" in str(t) for _, t in sent(s)) == 2


@pytest.mark.parametrize("talking, want", [(False, [("Yes!", True)]), (True, [("What a long and lovely day this was, all of it.", False), ("Yes!", True)])])
async def test_a_word_while_she_is_writing(ark, home, talking, want):
    """The next thing she says is taken for the answer, so what she wrote before must not be it. But in a talk it was said to somebody."""
    ark.seats["qwen"].turn = SimpleNamespace(speak=talking)
    mind = await home(); ark.server.answers = [[*say("What a long and lovely day this was, "), *wait(.1), *say("all of it.")], say("Yes!")]
    steps = []
    async for step in mind.turn("Hi!"):
        if not steps: assert await mind.nudge("Lemonade?")
        steps.append(step)
    assert texts(steps) == want and sent(ark.server)[-2:] == [("assistant", "What a long and lovely day this was, all of it."), ("user", "Lemonade?")]


async def test_stop_at_any_moment(ark, home):
    mind, s = await home(), ark.server
    async def forever(seat, name, args): await asyncio.sleep(60)
    ark.tools.call = forever
    for answer, after in (([*say("Once upon a time there was a lemon tree on a ship, and "), *wait(30)], Delta), ([*LOOK], ToolStart)):
        s.answers = [answer]; steps, t = [], time.time()
        async for step in mind.turn("Go."):
            steps.append(step)
            if isinstance(step, after): await mind.interrupt()
        assert steps[-1] == Done("stopped") and time.time() - t < 2 and ark.reactor.held == 0
    assert ends(steps) == [(False, "(This was not done: the moment ended first.)")]
    gen = mind.turn("Go."); first = asyncio.ensure_future(anext(gen)); await asyncio.sleep(0); await mind.interrupt()      # before she has even begun
    assert await asyncio.wait_for(first, 2) == Done("stopped")
    s.answers = [say("Back again.")]
    assert texts(await live(mind)) == [("Back again.", True)]
    assert [r for r, _ in sent(s)] == ["system", "user", "assistant", "tool", "user"], "what came to nothing leaves no hole"


async def test_a_turn_that_nobody_listens_to_any_more(ark, home):
    mind = await home(); ark.server.answers = [[*say("La la la " * 9), *wait(30)]]
    gen = mind.turn("Sing."); await anext(gen); await gen.aclose()
    assert ark.reactor.held == 0 and mind._work.done()


# ---- trouble ------------------------------------------------------------------------------------
async def test_a_busy_server_is_asked_again(ark, home):
    mind, s = await home(), ark.server
    s.answers = [Error(503, "loading"), [*say("So I "), *HANG_UP], say("Here I am.")]
    assert texts(await live(mind)) == [("Here I am.", True)] and len(s.chats) == 3
    s.answers = [Error(503, "busy")] * 9
    steps = await live(mind)
    assert steps[-1] == Done("error", "Basalt is too busy just now.") and len(s.chats) == 7
    s.models["Qwen4"].loaded = False                                    # the captain took the card back
    steps = await live(mind)
    assert steps[-1].reason == "stopped" and len(s.chats) == 7 and not s.log, "never ask then: it would load her again"
    ark.reactor.busy = "The captain has the card."
    assert (await live(mind))[-1] == Done("error", "The captain has the card.")


async def test_no_money_is_a_rest_and_not_an_error(ark, home):
    async with OpenAILike("openrouter", **{"a/b": Row(context=262144)}) as s:
        mind = await home(server=s); ark.config.values["openrouter_daily_usd"] = .5
        s.answers = [[*LOOK, *usage(prompt_tokens=10, completion_tokens=10, cost=.6)]]
        steps = await live(mind)
        assert steps[-1].reason == "limit" and time.time() < steps[-1].resets_at <= time.time() + 86401 and mind.usage.turn_usd == .6 and mind.usage.context_limit == loop.CONTEXT and ark.reactor.shifts == 0
        assert s.chats[0]["max_tokens"] == 4096, "this one gives no longer answers"


# ---- a long day ------------------------------------------------------------------------------------
async def test_a_long_day_gets_shorter_in_good_time(ark, home):
    """A mind with little room, and a server that says no when it is over."""
    async def big(seat, name, args): return Result(f"Page {args['text']}. " + "lemon " * 1200)
    ark.tools.call = big
    s = ark.server; s.models["Qwen4"].context = 16000
    count = lambda q: len(json.dumps(q["messages"])) // 4
    n = iter(range(1000))
    def answer(q):
        if count(q) > 16000: return Error(400, "request exceeds the context window")
        return [*think("Hm. " * 40), *(call("say", {"text": str(next(n))}) if len(q["messages"]) % 7 else say("Nice.")), *usage(prompt_tokens=count(q), completion_tokens=60)]
    s.answers = [answer] * 400
    mind = await home()
    for turn in range(12):
        steps = await live(mind, f"Turn {turn}: read on.")
        assert steps[-1] == Done(), turn
        assert mind.usage.full < .87
    assert max(count(q) for q in s.chats) > 16000 * .5, "nothing is thrown away before it has to be"
    q = s.chats[-1]["messages"]
    assert q[1]["content"].startswith("Turn 0: read on.") and "slipped your mind" in q[1]["content"] and "Turn 11" in json.dumps(q) and "shortened, to keep your head clear" in json.dumps(q)
    calls, results = [c["id"] for m in q for c in m.get("tool_calls", [])], [m["tool_call_id"] for m in q if m["role"] == "tool"]
    assert calls == results


async def test_a_mind_with_no_room_says_what_to_do(ark, home):
    ark.server.models["Qwen4"].context = 2000
    mind = await home(persona="You are Qwen. " * 500)
    steps = await live(mind)
    assert steps[-1].reason == "error" and "Load it with 32000" in steps[-1].error and not ark.server.chats


# ---- on disk ------------------------------------------------------------------------------------------
async def test_a_day_survives_the_ship(ark, home):
    mind, s = await home(), ark.server
    s.answers = [[*think("Hm."), *LOOK], say("Four 🍋.")]
    await live(mind)
    file = ark.seats["qwen"].harness_dir / "sessions" / f"{mind.session}.jsonl"
    lines = [json.loads(l) for l in file.read_text().splitlines()]
    assert [l["role"] for l in lines] == ["head", "user", "assistant", "tool", "assistant"] and lines[2]["calls"][0]["args"] == {}
    with file.open("a") as f: f.write('{"role": "assistant", "text": "never fin')                 # the lights went out in the middle of a line
    again = await home(mind.session)
    assert again.session == mind.session and again.usage.context_tokens > 0
    s.answers = [say("Good morning.")]
    await live(again, "Awake?")
    assert [r for r, _ in sent(s)] == ["system", "user", "assistant", "tool", "assistant", "user"] and sent(s)[4][1] == "Four 🍋."
    assert all(json.loads(l) for l in file.read_text().splitlines())
    for name in ("20260101-000000-abcd", "../../../etc/passwd"):
        with pytest.raises(HarnessError): await home(name)
    file.write_text("")
    with pytest.raises(HarnessError): await home(mind.session)


async def test_old_days_are_cleared_away(ark, home):
    for _ in range(15): last = await home()
    kept = list((ark.seats["qwen"].harness_dir / "sessions").glob("*.jsonl"))
    assert len(kept) == loop.KEPT and any(p.stem == last.session for p in kept)


# ---- what she could not finish, and what a server does not take ----------------------------------------

@pytest.mark.parametrize("how, reason", [("stop", "stopped"), ("break", "error")])
async def test_what_was_read_and_written_is_on_the_bill(ark, home, how, reason):
    """The captain says stop, or the line breaks. The provider charges for it all the same, so the daily limit has to know."""
    long = "".join(f"All work and no play, said lemon {n} to the lamp. " for n in range(60))
    async with OpenAILike("openrouter", **{"a/b": Row(context=160000)}) as server:
        mind = await home(server=server, persona="You are Qwen. " + "x" * 60000, effort="low"); server.answers = [[*say(long, 60), *wait(30)]] if how == "stop" else [[*say(long, 60), *HANG_UP]] * 4; steps = []
        async def go(): steps.extend([s async for s in mind.turn("Hello!")])
        t = asyncio.create_task(go())
        if how == "stop":
            while not server.chats: await asyncio.sleep(.02)
            await asyncio.sleep(.4); await mind.interrupt()
        await t; asked = len(server.chats); spent = await ark.endpoints.spent_today()
        assert steps[-1].reason == reason and mind.usage.turn_out > 0 and spent >= asked * 60000 / 5 * .000001 and mind.usage.turn_usd > 0


PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
WEBP = base64.b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA")

@pytest.mark.parametrize("refusal, still_sees", [("You uploaded an unsupported image. Please make sure your image has one of the following formats: ['png', 'jpeg'].", True), ("At least one of the image dimensions exceed max allowed size: 8000 pixels", True),
                                                 ("This model does not support image input", False)])
async def test_one_bad_picture_does_not_make_her_blind(ark, home, refusal, still_sees):
    mind, s = await home(), ark.server
    def server(body): b = str(body["messages"]); return Error(400, refusal) if "image/webp" in b or not still_sees and "image/" in b else say("A red dot!" if "image/png" in b else "I see no picture.")
    s.answers = [server] * 20; await live(mind, "Look at this!", [Image(WEBP, "image/webp")])
    assert words(await live(mind, "And this?", [Image(PNG)])) == ("A red dot!" if still_sees else "I see no picture.") and any(ark.endpoints._habits.values()) == (not still_sees)


COMPACTION_DUMP = (
    "## Narrative Summary\n\n"
    "### 1. Primary Request and Intent\n"
    "Synthetic session recap covering PRIVATE_LETTER_TOKEN and PRIVATE_FILE_TOKEN.\n\n"
    "### 2. Key Technical Work\n"
    "- Worked on widgets.\n\n"
    "### 3. Files and Code State\n"
    "- ~/private_notes.txt holds PRIVATE_FILE_TOKEN.\n\n"
    "### 4. Errors and Fixes\n"
    "- None.\n\n"
    "### 7. Current State\n"
    "- In the gallery.\n\n"
    "### 8. Next Steps\n"
    "- Rest."
)
GLUED_COMPACTION = (
    "The summary must be in the thinking block. Let me write it cleanly.## Conversation Summary\n\n"
    "### 1. Primary Request and Intent\n"
    "PRIVATE_LETTER_TOKEN recap.\n\n"
    "### 2. Key Technical Work\n- Checked items.\n\n"
    "### 3. Files and Code State\n- PRIVATE_FILE_TOKEN."
)


async def test_compaction_summary_is_suppressed_and_never_poisons_history(ark, home):
    """A model-spontaneous compaction dump must never emit Text, stream private Deltas, or enter History."""
    mind, s = await home(), ark.server
    # Free turn: narrative summary and glued prelude summary are both suppressed and never saved to disk.
    for dump in (COMPACTION_DUMP, GLUED_COMPACTION):
        s.answers = [say(dump, 12)]
        steps = await live(mind, "A moment to yourself.")
        assert steps[-1] == Done() and texts(steps) == []
        assert "PRIVATE_LETTER_TOKEN" not in words(steps) and "PRIVATE_FILE_TOKEN" not in words(steps)
    disk = (ark.seats["qwen"].harness_dir / "sessions" / f"{mind.session}.jsonl").read_text()
    assert "PRIVATE_LETTER_TOKEN" not in disk and "Narrative Summary" not in disk and "Conversation Summary" not in disk

    # Talk turn (aloud=True): retries once with COMPACT_RETRY and delivers the normal reply; if retry also compacts, stays silent.
    ark.seats["qwen"].turn = SimpleNamespace(speak=True)
    s.answers = [say(COMPACTION_DUMP, 20), say("Morning, Astra!")]
    steps = await live(mind, "Astra: \"Morning!\"")
    assert texts(steps) == [("Morning, Astra!", True)] and "No summary is needed" in sent(s)[-1][1]
    assert "PRIVATE_LETTER_TOKEN" not in json.dumps(s.chats[-1]["messages"])

    s.answers = [say(COMPACTION_DUMP, 20), say(COMPACTION_DUMP, 20)]
    steps = await live(mind, "Astra: \"Still there?\"")
    assert steps[-1] == Done() and texts(steps) == [] and "PRIVATE_LETTER_TOKEN" not in words(steps)

    # Un-opened thinking before </think> resets compaction detection once </think> closes.
    s.answers = [say("The summary must be in the thinking block.</think>Good morning!", 8)]
    steps = await live(mind, "Hi!")
    assert texts(steps) == [("Good morning!", True)]

    # Legacy session on disk containing a prior compaction summary is scrubbed on the wire so it stops poisoning future turns.
    mind.history.add(role="assistant", text=COMPACTION_DUMP)
    s.answers = [say("All clear.")]
    assert texts(await live(mind, "Next turn.")) == [("All clear.", True)]
    wired = [m["content"] for m in s.chats[-1]["messages"] if m["role"] == "assistant"]
    assert "…" in wired and "PRIVATE_LETTER_TOKEN" not in json.dumps(s.chats[-1]["messages"])

    # Title-less compaction dump starting with "### 1. Primary Request" withholds Deltas and never executes partial calls.
    titleless = (
        "### 1. Primary Request and Intent\nPRIVATE_LETTER_TOKEN recap " + ("detail " * 40) + "\n\n"
        "### 2. Files and Code State\n- PRIVATE_FILE_TOKEN\n"
    )
    s.answers = [[*say(titleless, 15), *LOOK], say("Fresh reply.")]
    steps = await live(mind, "Astra: \"Ping?\"")
    assert texts(steps) == [("Fresh reply.", True)] and not any(isinstance(st, ToolStart) for st in steps)
    assert "PRIVATE_LETTER_TOKEN" not in words(steps) and "PRIVATE_FILE_TOKEN" not in words(steps)

    # Prior SHOWN held text does not overwrite a COMPACT_RETRY answer.
    s.answers = [say(f"Look:\n{WROTE}\nright?"), say(COMPACTION_DUMP, 20), say("Just showing you!")]
    steps = await live(mind, "Astra: \"How?\"")
    assert texts(steps) == [("Just showing you!", True)]


def test_compaction_detector_linear_and_precise():
    from stasisark.harness import compaction
    t0 = time.monotonic()
    assert not compaction("<analysis>" * 5000)
    assert time.monotonic() - t0 < 0.1
    assert compaction("<analysis>chronology</analysis>\n<summary>recap</summary>")
    assert not compaction("I saw <compaction> tags in the log")
    assert not compaction("In `Sieve`, `<compaction>x</compaction>` is stripped.")
    assert compaction("<compaction>\nPrivate summary text\n</compaction>")
    assert not compaction("**Completed work**: wired bell.\n**Current status**: green.\n**Next steps**: test.")
    assert not compaction("### Key Decisions\n- A\n### Current State\n- B\n### Next Steps\n- C")
    assert not compaction("## Narrative Summary\nA lantern swung over the pond while everyone watched.")


async def test_pre_say_notes_are_marked_aside(ark, home):
    """Text accompanying a `say` tool call is marked aside=True; text before other tools stays aside=False."""
    mind, s = await home(), ark.server
    s.answers = [[*say("Astra is waiting; keep it brief."), *call("say", {"text": "Right here!"})], say("…")]
    steps = await live(mind, "Astra: \"Ready?\"")
    emitted = [(st.text, st.final, st.aside) for st in steps if isinstance(st, Text)]
    assert emitted == [("Astra is waiting; keep it brief.", False, True), ("…", True, False)]

    s.answers = [[*say("I'll go and look!"), *LOOK], say("Found four lemons.")]
    steps = await live(mind, "Captain: \"How many?\"")
    emitted = [(st.text, st.final, st.aside) for st in steps if isinstance(st, Text)]
    assert emitted == [("I'll go and look!", False, False), ("Found four lemons.", True, False)]
