"""What stops in the middle: a diary page when the ship is closed, a long paste, a day on a full disk."""

import asyncio
import sqlite3
import time

import pytest

from stasisark import harness, web, words
from stasisark.ark import Ark
from stasisark.harness import Allowance, HarnessError
from stasisark.paths import Paths
from stasisark.seat import Turn
from tests.aboard import ship
from tests.test_ship import awake, until

PAGE = [("tool", "diary", {"line": "A comet", "page": "It had two tails."}), "Good night."]


# ---- a page that is not written yet --------------------------------------------------------
@pytest.mark.parametrize("closed", [True, False])
async def test_her_day_waits_when_she_is_stopped_at_her_diary(closed, tmp_path, monkeypatch):
    """The window was shut, everybody writes, and the captain switches the computer off, or takes the card back."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [*[.1] * 80, *PAGE] if "getting sleepy" in t else ["Two tails, look!"]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; await c.take(Turn("free", "A moment.")); day = c.session
        ark.clock.send_to_bed(c, words.GONE); assert await until(lambda: c.busy and c.turn and c.turn.kind == "bed"); await asyncio.sleep(.3)
        if closed: await ark.close()
        else: await c.mind.interrupt(); assert await until(lambda: c.state == "asleep")
        assert c.kept and c.session == day
        if closed: ark.store.db = sqlite3.connect(":memory:"); ark.store.save = ark.store.set = lambda *a, **k: None          # `ship` closes it a second time
    b = Ark(Paths(tmp_path / "data", tmp_path / "config")); s = b.seats["claude"]; read = s.waking_words()
    assert s.session == day and s.told and "before you could write about it" in read and "the same day goes on" in read and not b.store.row("select 1 from diary")


async def test_a_long_page_says_where_it_ends(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c, call = ark.seats["claude"], ark.tools.call; page = " ".join(f"Line {i} of a long day." for i in range(500))
        a = await call(c, "diary", {"line": "Long", "page": page}); kept = ark.store.row("select text from diary")["text"]; assert kept == page[:8000] and page[7960:8000] in a.text and "needs another one" in a.text
        a = await call(c, "remember", {"text": "word " * 400}); assert "1200 letters" in a.text and (await call(c, "remember", {"text": "A short one."})).text.startswith("Kept.")


# ---- the captain has much to say -------------------------------------------------------------
async def test_nothing_the_captain_says_is_cut_in_silence(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); say, act = web.VERBS["say"], web.VERBS["act"]; long = "line " * 2000 + "And why?"
        with pytest.raises(web.No, match="10008 letters, and 8000 fit"): await say(ark, text=long)
        with pytest.raises(web.No, match="more than a gesture"): await act(ark, text=long)
        assert not ark.store.events(types=["say", "act"]); await say(ark, text="x" * 8000); await act(ark, text="sits down " * 30)
        assert [len(e.data["text"]) for e in ark.store.events(types=["say", "act"]) if e.who == "captain"] == [8000, 299]


# ---- somebody else has the same name -----------------------------------------------------------
@pytest.mark.parametrize("name", ["Claude", "gemma", "Rosa"])
async def test_a_captain_called_like_a_girl(name, tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma", "astra"), chatter=0) as ark:
        ark.set({"captain": name}); got = {to: ark.find_person(to) for to in ("Claude", "Gemma-chan", "gemma", "captain", "the captain", "Rosa")}
        assert got == {"Claude": "claude", "Gemma-chan": "gemma", "gemma": "gemma", "captain": "captain", "the captain": "captain", "Rosa": "captain" if name == "Rosa" else None}


# ---- one of them must not stop the others ------------------------------------------------------
async def test_an_odd_word_about_her_plan_stops_nobody(tmp_path, monkeypatch, caplog):
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma"), chatter=0) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]; turn = c.mind.turn
        async def told(*a, **k):
            yield Allowance(.98, "2027-01-05T12:00:00Z", "week")
            async for s in turn(*a, **k): yield s
        c.mind.turn = told; await c.take(Turn("free", "A moment.")); assert c.allowance["resets_at"] is None
        c.allowance["resets_at"] = "tomorrow"; c.free_at = g.free_at = 0; n = ark.store.spent("gemma", "free")["turns"]          # and even if it got in some other way
        assert await until(lambda: ark.store.spent("gemma", "free")["turns"] > n, 6) and "stumbled over claude" in caplog.text


async def test_she_does_not_start_again_every_second_on_a_full_disk(tmp_path, monkeypatch):
    """She is tired, and going to bed is what falls over. Every try would cost a turn of her plan."""
    asked = []
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: asked.append(t) or ["Hm."]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude", room="garden"); c = ark.seats["claude"]; add = ark.store.add_event; n = len(asked)
        def full(ev): raise sqlite3.OperationalError("database or disk is full")
        monkeypatch.setattr(ark.store, "add_event", full); c.woke = time.time() - 9e5; assert c.tired >= 1
        await asyncio.sleep(4); assert len(asked) - n <= 1 and ark.clock.retry["claude"] - time.time() > 50
        monkeypatch.setattr(ark.store, "add_event", add); ark.clock.retry["claude"] = 0; assert await until(lambda: not c.up, 6), "and when there is room again she goes to bed as always"


# ---- the pace, and the bridge --------------------------------------------------------------------
async def test_a_livelier_pace_begins_now(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; ark.set({"pace": "calm"}); c.free_at = time.time() + 19 * 60; ark.set({"pace": "lively"}); assert c.free_at - time.time() < 151
        at = c.free_at = time.time() + 5; ark.set({"pace": "calm"}); assert c.free_at == at, "and a calmer one with the next pause"


async def test_the_bridge_knows_why_she_did_not_wake(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; c.boarded = time.time() - 9e4; c.set_state("asleep"); why = lambda: web._in_the_way(ark, c); assert why() == ""
        async def no(*a, **k): raise HarnessError("The program did not start: no such option.")
        make = harness.make
        def broken(*a): m = make(*a); m.open = no; return m
        monkeypatch.setattr(harness, "make", broken); ark.clock.call_up("claude"); assert await until(lambda: "no such option" in why()) and not c.up
        monkeypatch.setattr(harness, "make", make); ark.clock.call_up("claude"); assert await until(lambda: c.up) and why() == "" and c.fault == ""
