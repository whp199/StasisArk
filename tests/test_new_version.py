"""The older sisters' programs bring themselves up to date. On the day one of them says something in another way, she goes on living as far as that is possible,
and if it is not, the captain is told once. The program is a stand-in (mocks/standin.py) that gets one thing wrong at a time."""

import asyncio
import sys
import time
from pathlib import Path

import pytest

from stasisark.config import Mind
from stasisark.harness import Allowance, Done, Text, ToolEnd, ToolStart, agy, cell, claude, codex, make
from tests.aboard import said, ship
from tests.test_ship import awake, until

STANDIN = str(Path(__file__).parent / "mocks/standin.py")
MINDS = {"claude": ("claude", "opus", {"env": {"CLAUDE_CODE_OAUTH_TOKEN": "pretend"}}), "codex": ("astra", "x", {"env": {}, "config": {"model_provider": "mock"}}), "agy": ("neon", "gemini-4-neon-medium", {"env": {"GEMINI_API_KEY": "pretend"}})}


@pytest.fixture
def pretend(monkeypatch):
    """`pretend(kind, scene)` → who she is, and her mind."""
    monkeypatch.setattr(cell.InCell, "program", lambda self: ([], self.command)); monkeypatch.setattr(cell, "SILENCE", 3)
    async def enter(kind, who, folder, argv, *, env, binds=(), name=""): return await kind.start([sys.executable, "-u", STANDIN, *argv], env=env, name=name)
    for m in (claude, codex, agy): monkeypatch.setattr(m, "enter", enter)
    def mind(kind, scene): who, model, o = MINDS[kind]; return who, Mind(kind, model, "medium", options={**o, "env": {**o["env"], "SCENE": scene}})
    return mind


async def turn(ark, who, mind):
    her = make(ark, ark.seats[who], mind); await her.open("You are Pip.")
    try: steps = [s async for s in her.turn("Hello!")]
    finally: await her.close()
    assert [type(s) for s in steps].count(Done) == 1 and isinstance(steps[-1], Done) and {s.id for s in steps if isinstance(s, ToolStart)} >= {s.id for s in steps if isinstance(s, ToolEnd)}
    return steps, "".join(s.text for s in steps if isinstance(s, Text)), steps[-1]


@pytest.mark.parametrize("kind, scene", [*((k, s) for k in MINDS for s in ("fine", "unknown message", "nonsense in the middle", "nonsense before the turn", "result twice")), ("claude", "event without event"), ("claude", "event without type"), ("claude", "result null"),
                                         ("codex", "item without type"), ("codex", "usage renamed"), ("agy", "news without params"), ("agy", "tool without a name")])
async def test_she_can_do_without_it(ark, pretend, kind, scene):
    _, words, end = await turn(ark, *pretend(kind, scene)); assert words == "Good morning." and end == Done()


@pytest.mark.parametrize("kind, scene", [("claude", "quota as text"), ("codex", "limits null"), ("codex", "limits renamed")])
async def test_nobody_knows_what_is_left_of_the_plan(ark, pretend, kind, scene):
    """Then she answers, and starts nothing herself."""
    who, mind = pretend(kind, scene); told = []; ark.bus.listen(lambda e: told.append(e.data["text"]) if e.type == "ship" else None)
    steps, words, end = await turn(ark, who, mind); assert words == "Good morning." and end == Done() and [s.used for s in steps if isinstance(s, Allowance)] == [1.0] and len(told) == 1 and "how much of its plan is used" in told[0]


async def test_her_words_do_not_vanish_in_silence(ark, pretend):
    _, words, end = await turn(ark, *pretend("claude", "words as one string")); assert end.reason == "error" and "Perhaps the program was updated" in end.error


@pytest.mark.parametrize("kind", MINDS)
@pytest.mark.parametrize("scene", ["dies before the turn", "dies in the middle", "dies with a tool", "hangs in the middle", "result never", "asks and dies", "asks and shuts its ears"])
async def test_a_program_that_breaks(ark, pretend, kind, scene):
    began = time.monotonic(); _, _, end = await turn(ark, *pretend(kind, scene)); assert end.reason == "error" and end.error.endswith(".") and time.monotonic() - began < 15


async def test_a_plan_told_in_a_new_way_keeps_her_from_starting_things(tmp_path, monkeypatch, pretend):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; await awake(ark, "claude"); assert ark.clock.own_turns_left(c); c.allowance = {"used": 1.0, "resets_at": None}; assert not ark.clock.own_turns_left(c)
        ark.captain_goes("lounge"); ark.minds["claude"].script = lambda t: ["I am here."]; ark.bus.emit("say", "captain", "lounge", text="Claude, are you there?"); assert await until(lambda: ("claude", "I am here.") in said(ark))


async def test_what_falls_over_is_not_tried_again_a_second_later(tmp_path, monkeypatch):
    """Whatever it is: she waits a little longer each time, the captain is told once, and in the end she sleeps."""
    asked = []
    def mind(text): asked.append(text); raise KeyError("type")
    async with ship(tmp_path, monkeypatch, {"claude": mind}, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; await awake(ark, "claude"); c.free_at = 0; assert await until(lambda: asked, 6); await asyncio.sleep(2.5)
        assert len(asked) == 1 and c.free_at - time.time() > 60 and [e.data["text"] for e in ark.store.events(types=["ship"]) if "lost her thread" in e.data["text"]] == ["Claude lost her thread: Something in the ship went wrong (KeyError: 'type')."]
        for _ in range(3): c.free_at = 0; ark.clock.retry.pop("claude"); n = len(asked); assert await until(lambda: len(asked) > n, 6)
        assert await until(lambda: not c.up) and c.until - time.time() > 1500


async def test_not_even_when_going_to_bed_is_what_falls_over(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; await awake(ark, "claude"); tried = []
        async def no(*a, **k): tried.append(1); raise OSError(28, "No space left on device")
        ark.clock.lights_out = no; ark.clock.retry["n:claude"] = 5; ark.clock.trouble(c, "x"); await asyncio.sleep(.5); assert len(tried) == 1 and c.free_at - time.time() > 1500
