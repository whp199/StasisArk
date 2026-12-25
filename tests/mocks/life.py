"""What each older sister's program must be able to do. test_claude, test_codex and test_agy run all of this with
the real program in its cell, a pretend model behind it, and the Ark's own door in front of a pretend ship."""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace

import pytest

from stasisark import tools
from stasisark.config import Mind
from stasisark.harness import Delta, Done, HarnessError, Image, Text, ToolEnd, ToolStart, cell, codex, forget
from stasisark.tools import Result

from .door import Door

NOWHERE = "http://127.0.0.1:9"
PIXEL = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c4944415408d763f8cfc000000301010018dd8db00000000049454e44ae426082")


async def live(mind, text, images=(), during=None, **how):
    """One turn, as a list of steps. `during` sees each step the moment it comes."""
    steps = []
    async with asyncio.timeout(20):
        async for step in mind.turn(text, images, **how):
            steps.append(step)
            if during: await during(step)
    assert [isinstance(s, Done) for s in steps] == [False] * (len(steps) - 1) + [True], "Done comes once, and last"
    return steps


async def long_result(aboard, letters, whole=True):
    """A tool of the Ark answers with a long text. Does the model get to read it?"""
    text = "First line.\n" + "\n".join(f"{n}: the lamp turns" for n in range(letters))[:letters - 27] + "\nThe last line."
    async def call(seat, name, args): return Result(text)
    aboard.ark.tools.call = call
    await live(aboard.mind, "CALL look_around {} ;; SAY I read it")
    body = json.dumps(aboard.api.requests[-1])
    assert "First line." in body and "The last line." in body
    assert (json.dumps(text)[1:-1] in body) is whole


async def too_slow(life, aboard, monkeypatch):
    """A tool that takes longer than we allow is given up. So the number we give is the one that counts."""
    monkeypatch.setattr(life.kind, "waits", 1); life.slow_look(aboard, 3)
    await aboard.mind.close(); await aboard.mind.open("You are Pip.")
    steps = await live(aboard.mind, "CALL look_around {} ;; SAY That took too long.")
    assert [s.ok for s in steps if isinstance(s, ToolEnd)] == [False] and said(steps) == [("That took too long.", True)]


def said(steps): return [(s.text.strip(), s.final) for s in steps if isinstance(s, Text)]


def at(word, do):
    """Do something once, as soon as she has got to this word or tool."""
    async def during(step):
        nonlocal do
        if do and word in (step.text if isinstance(step, Delta) else step.name if isinstance(step, ToolStart) else ""): now, do = do, None; during.gave = await now()
    during.gave = None
    return during


class Life:
    kind = mock = None                  # her harness, and the pretend model server that goes with it
    who = model = ""
    hers: set[str] = set()              # the names of every tool the model may be shown
    not_hers: list[str] = []            # tools the program could have had, called as `.name {json}`

    def options(self, api) -> dict: raise NotImplementedError
    def shown(self, body) -> set[str]: raise NotImplementedError           # the tools in a request
    def told(self, body) -> str: raise NotImplementedError                 # what stands above the conversation in a request

    @pytest.fixture(autouse=True)
    def alone(self, monkeypatch, tmp_path):
        """Nothing leaves this machine, and no real login is within reach."""
        if not cell.find(self.kind.command): pytest.skip(f"{self.kind.command} is not installed")
        monkeypatch.setenv("https_proxy", NOWHERE)
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"): monkeypatch.setenv(name, str(tmp_path / "nobody"))
        monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", f"unix:path={tmp_path}/no-bus")

    def make(self, aboard, **mind): return self.kind(aboard.ark, aboard.seat, Mind(**{"harness": self.kind.command, "model": self.model, "effort": "low", "options": self.options(aboard.api)} | mind))

    @pytest.fixture
    async def aboard(self, ark):
        async with self.mock() as api, Door(ark):
            here = SimpleNamespace(ark=ark, api=api, seat=ark.seats[self.who])
            here.mind = self.make(here)
            await here.mind.open("You are Pip, who keeps a lighthouse.")
            yield here
            await here.mind.close()

    def slow_look(self, aboard, seconds=1.0):
        """Looking around takes a while, so that something can happen meanwhile."""
        call = aboard.ark.tools.call
        async def slow(seat, name, args):
            if name == "look_around": await asyncio.sleep(seconds)
            return await call(seat, name, args)
        aboard.ark.tools.call = slow

    # ---- a day like any other ----
    async def test_a_turn_with_tools(self, aboard):
        steps = await live(aboard.mind, 'THINK who is here ;; SAY Let me look. ;; CALL look_around {} ;; ALSO say {"text":"Good morning."} ;; SAY Four lemons.')
        assert said(steps) == [("Let me look.", False), ("Four lemons.", True)]
        assert "".join(s.text for s in steps if isinstance(s, Delta) and s.kind == "text").replace("\n", "") == "Let me look.Four lemons."
        assert "who is here" in "".join(s.text for s in steps if isinstance(s, Delta) and s.kind == "thought")
        starts, ends = [s for s in steps if isinstance(s, ToolStart)], {s.id: s for s in steps if isinstance(s, ToolEnd)}
        assert [(s.name, s.args, s.ours) for s in starts] == [("look_around", {}, True), ("say", {"text": "Good morning."}, True)]
        assert ends[starts[0].id].ok and "four lemons" in ends[starts[0].id].text and ends[starts[1].id].ok
        assert sorted(aboard.ark.tools.calls) == [(self.who, "look_around", {}), (self.who, "say", {"text": "Good morning."})]
        assert steps[-1] == Done()
        u = aboard.mind.usage
        assert u.context_tokens >= 1100 and u.context_limit > 100_000 and u.turn_in >= 2200 and u.turn_out >= 24

    async def test_a_web_search_is_told_as_one(self, aboard):
        steps = await live(aboard.mind, "SEARCH lighthouses in winter ;; SAY Pretty.")
        start = next(s for s in steps if isinstance(s, ToolStart))
        assert (start.name, start.args["query"], start.ours) == ("web_search", "lighthouses in winter", False)
        assert next(s for s in steps if isinstance(s, ToolEnd)).id == start.id and said(steps)[-1] == ("Pretty.", True)

    async def test_a_tool_that_fails_says_so(self, aboard):
        steps = await live(aboard.mind, "CALL say {} ;; SAY Oh.")
        end = next(s for s in steps if isinstance(s, ToolEnd))
        assert not end.ok and "text" in end.text and steps[-1] == Done()

    async def test_she_has_her_own_tools_and_no_others(self, aboard):
        await live(aboard.mind, "SAY hello")
        assert self.shown(aboard.api.requests[-1]) == self.hers
        before = {p for p in aboard.seat.harness_dir.rglob("*") if p.name == "hello.txt"}
        for call in self.not_hers:
            steps = await live(aboard.mind, f"CALL {call} ;; SAY Well.")
            assert not any(isinstance(s, ToolEnd) and s.ok for s in steps), call
            assert "uid=" not in json.dumps(aboard.api.requests[-1]), call
        assert not before | {p for p in aboard.seat.harness_dir.rglob("*") if p.name == "hello.txt"}

    async def test_every_tool_of_the_ship_is_in_her_hands(self, aboard):
        """The programs like to put tools away when there are many."""
        tools.Toolbox(None)
        every = list(tools.TOOLS.values())
        aboard.ark.tools.for_seat = lambda seat: every
        await aboard.mind.close(); await aboard.mind.open("You are Pip."); await live(aboard.mind, "SAY hello")
        prefix = next(name for name in self.hers if name.endswith("look_around")).removesuffix("look_around")
        assert len(every) > 40 and {prefix + t.name for t in every} <= self.shown(aboard.api.requests[-1])

    async def test_she_is_told_who_she_is_and_not_that_she_is_a_program(self, aboard):
        await live(aboard.mind, "SAY hello")
        told = self.told(aboard.api.requests[-1])
        assert "You are Pip, who keeps a lighthouse." in told
        assert not any(w in told.lower() for w in ("software engineer", "coding agent", "cli", "codebase", "repository"))

    async def test_a_picture_arrives(self, aboard):
        await live(aboard.mind, "SAY I see it", [Image(PIXEL + b"\0" * 1_500_000)])        # a line of two megabytes on its way in
        await live(aboard.mind, "SAY I see it", [Image(PIXEL)])
        assert "image/png" in json.dumps(aboard.api.requests[-1])

    async def test_a_picture_from_one_of_her_tools_arrives(self, aboard):
        async def call(seat, name, args): return Result("It is the lamp.", [Image(PIXEL)])
        aboard.ark.tools.call = call
        await live(aboard.mind, "CALL look_around {} ;; SAY I see it")
        body = json.dumps(aboard.api.requests[-1])
        assert "It is the lamp." in body and "image/png" in body and "iVBORw0KGgo" in body

    async def test_a_line_of_two_megabytes(self, aboard):
        steps = await live(aboard.mind, "BIG 2000000")
        assert len(said(steps)[0][0]) == 2_000_000 and steps[-1] == Done()

    async def test_how_hard_she_thinks_can_change_with_each_turn(self, aboard):
        effort = lambda: json.dumps(self.effort(aboard.api.requests[-1])).lower()
        await live(aboard.mind, "SAY quick"); assert "low" in effort()
        await live(aboard.mind, "SAY careful", effort="high"); assert "high" in effort()
        await live(aboard.mind, "SAY quick again"); assert "low" in effort()

    def effort(self, body): raise NotImplementedError

    # ---- somebody speaks to her meanwhile ----
    async def test_a_nudge_while_she_speaks(self, aboard):
        during = at("word3", lambda: aboard.mind.nudge("SAY Oh, hello!"))
        steps = await live(aboard.mind, "SLOW 8", during=during)
        assert during.gave is True and [t for t, _ in said(steps)] == ["word0 word1 word2 word3 word4 word5 word6 word7", "Oh, hello!"]
        assert [s.deaf for s in steps if isinstance(s, Text)] == [True, False], "her first sentence is no answer: she had not heard anything yet"
        assert not await aboard.mind.nudge("SAY too late")

    async def test_a_nudge_while_she_works(self, aboard):
        self.slow_look(aboard)
        during = at("look_around", lambda: aboard.mind.nudge("SAY Oh, hello!"))
        steps = await live(aboard.mind, "CALL look_around {} ;; SAY never said", during=during)
        assert during.gave is True and said(steps)[-1] == ("Oh, hello!", True) and next(s for s in steps if isinstance(s, ToolEnd)).ok

    async def test_she_stops_when_asked_and_knows_what_she_had_said(self, aboard):
        began = time.monotonic()
        steps = await live(aboard.mind, "SLOW 100", during=at("word3", aboard.mind.interrupt))
        assert steps[-1] == Done("stopped") and time.monotonic() - began < 4
        assert said(steps)[-1][0].startswith("word0 word1 word2 word3")
        steps = await live(aboard.mind, "SAY calm again")
        assert said(steps) == [("calm again", True)] and "word0 word1 word2" in json.dumps(aboard.api.requests[-1])

    async def test_she_stops_in_the_middle_of_a_tool(self, aboard):
        self.slow_look(aboard, 5)
        steps = await live(aboard.mind, "CALL look_around {} ;; SAY never said", during=at("look_around", aboard.mind.interrupt))
        assert steps[-1] == Done("stopped") and [(s.ok, s.text) for s in steps if isinstance(s, ToolEnd)] == [(False, "It was cut short.")]
        assert said(await live(aboard.mind, "SAY calm again")) == [("calm again", True)]

    @pytest.mark.parametrize("after", [0, 0.002, 0.02])
    async def test_she_stops_even_before_she_has_begun(self, aboard, after):
        async def soon(): await asyncio.sleep(after); await aboard.mind.interrupt()
        stopping = asyncio.create_task(soon())
        assert (await live(aboard.mind, "SLOW 100"))[-1] == Done("stopped")
        await stopping
        assert said(await live(aboard.mind, "SAY calm again")) == [("calm again", True)]

    async def test_a_nudge_and_then_a_stop_do_not_mix_up_the_next_answer(self, aboard):
        async def both(): await aboard.mind.nudge("SAY one more thing"); await aboard.mind.interrupt()
        steps = await live(aboard.mind, "SLOW 100", during=at("word3", both))
        assert steps[-1] == Done("stopped") and "one more thing" not in str(said(steps))
        assert said(await live(aboard.mind, "SAY calm again")) == [("calm again", True)]
        assert "one more thing" in json.dumps(aboard.api.requests[-1]), "what she was told is not lost"

    async def test_nobody_listens_any_more(self, aboard):
        turn = asyncio.create_task(live(aboard.mind, "SLOW 100"))
        await asyncio.sleep(0.5)
        turn.cancel(); await asyncio.wait({turn})
        assert not aboard.mind.busy and said(await live(aboard.mind, "SAY still here")) == [("still here", True)]

    # ---- things go wrong ----
    @pytest.mark.parametrize("trouble, words", [("ERR 401", "not signed in"), ("ERR 404", "no model called"), ("ERR 429", "pause"), ("ERR 503", "having trouble"), ("ERR 400", "could not finish")])
    async def test_an_error_is_one_plain_sentence(self, aboard, trouble, words):
        steps = await live(aboard.mind, trouble)
        assert steps[-1].reason == "error" and words in steps[-1].error and not said(steps)
        assert said(await live(aboard.mind, "SAY better now")) == [("better now", True)]

    async def test_without_a_network(self, aboard, monkeypatch):
        """Each tries for a while on its own. Then there is a sentence, and not a girl who thinks all night."""
        monkeypatch.setattr(codex, "PATIENCE", 1)
        mind = self.make(aboard, options=self.options(SimpleNamespace(url=NOWHERE)))
        await mind.open("You are Pip.")
        done = (await live(mind, "SAY hello"))[-1]
        await mind.close()
        assert done.reason == "error" and "Is this computer online?" in done.error

    async def test_a_full_head(self, aboard):
        assert (await live(aboard.mind, "FULL"))[-1].reason == "full"

    async def test_the_program_dies_between_two_turns(self, aboard):
        await live(aboard.mind, "SAY my lamp is green")
        session = aboard.mind.session
        aboard.mind.child.kill()
        assert said(await live(aboard.mind, "SAY I am back")) == [("I am back", True)]
        assert aboard.mind.session == session and "my lamp is green" in json.dumps(aboard.api.requests[-1])

    async def test_the_program_dies_in_the_middle_of_a_turn(self, aboard):
        async def die(): aboard.mind.child.kill()
        steps = await live(aboard.mind, "SLOW 100", during=at("word3", die))
        assert steps[-1].reason == "error" and "conversation is safe" in steps[-1].error
        assert said(await live(aboard.mind, "SAY I am back")) == [("I am back", True)] and "SLOW 100" in json.dumps(aboard.api.requests[-1])

    # ---- another day ----
    async def test_she_carries_on_with_what_she_has_become(self, aboard):
        await live(aboard.mind, "SAY my lamp is green")
        await aboard.mind.close()
        later = self.make(aboard)
        await later.open("You are Pip, who now also paints.", aboard.mind.session)
        assert later.session == aboard.mind.session and said(await live(later, "SAY good morning")) == [("good morning", True)]
        await later.close()
        body = json.dumps(aboard.api.requests[-1])
        assert "who now also paints" in body and "my lamp is green" in body

    async def test_a_lost_conversation_is_not_quietly_replaced(self, aboard):
        with pytest.raises(cell.Forgotten, match="not there any more"): await self.make(aboard).open("You are Pip.", "01a2a526-0000-7000-8000-000000000000")

    async def test_nothing_is_left_of_a_day_that_is_over(self, aboard):
        await live(aboard.mind, "THINK a PURPLISH doubt ;; SAY my lamp is PURPLISH"); await aboard.mind.close(); folder = aboard.seat.harness_dir
        told = lambda: [str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file() and any(w in p.read_bytes() for w in (b"PURPLISH", b"A title"))]          # the title is a summary, and somebody's day can be read from it
        assert told(), "the program writes everything down"
        forget(folder); assert not told()
        with pytest.raises(cell.Forgotten): await self.make(aboard).open("You are Pip.", aboard.mind.session)
        tomorrow = self.make(aboard); await tomorrow.open("You are Pip.")
        assert said(await live(tomorrow, "SAY good morning")) == [("good morning", True)] and "PURPLISH" not in json.dumps(aboard.api.requests[-1])
        await tomorrow.close()

    async def test_the_program_is_missing(self, aboard, monkeypatch):
        monkeypatch.setattr(cell, "find", lambda command: None)
        with pytest.raises(HarnessError, match=f"not installed here. Install it, sign in once with `{self.kind.login}`"): await self.make(aboard).open("You are Pip.")
