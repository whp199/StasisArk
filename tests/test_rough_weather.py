"""Small accidents that must not become big ones."""

import time

import pytest

from stasisark.bus import whole
from stasisark.harness import Delta, Done, Text
from tests.aboard import said, ship
from tests.test_ship import awake, until


@pytest.mark.parametrize("name, data, why", [("stars.csv", b"star1,2,3\n" * 900_000, "larger than 8 MB"), ("gruen.txt", "Straße\ncolour: star1\n".encode("latin-1"), "not UTF-8")])
async def test_a_file_she_cannot_change_like_this_stays_as_it_is(tmp_path, monkeypatch, name, data, why):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.computers["claude"]; c.files[f"~/{name}"] = data; reads = c.read
        async def read(path, limit=8 << 20): return (await reads(path))[:limit]
        c.read = read; r = await ark.tools.call(ark.seats["claude"], "edit_file", {"path": f"~/{name}", "old": "star1", "new": "Vega"}); assert not r.ok and why in r.text and "shell" in r.text and c.files[f"~/{name}"] is data
        c.files["~/poem.txt"] = "Grün, naïve 🍋".encode(); assert (await ark.tools.call(ark.seats["claude"], "edit_file", {"path": "~/poem.txt", "old": "Grün", "new": "Blau"})).ok and c.files["~/poem.txt"] == "Blau, naïve 🍋".encode()


@pytest.mark.parametrize("back, least, most", [(-10, 290, 310), (3 * 86400, 3 * 86400 - 9, 3 * 86400 + 9), (None, 1790, 1810), (1e12, 8 * 86400 - 9, 8 * 86400 + 9), ("soon", 1790, 1810)], ids=["already over", "on Sunday", "nobody knows", "in milliseconds", "a word"])
async def test_a_plan_that_comes_back_at_an_odd_time(tmp_path, monkeypatch, back, least, most):
    """She is asked once, rests as long as makes sense, and the captain reads a day if it is not within the next hours."""
    asked = []
    def mind(text): asked.append(text); return [Done("limit", "Claude's plan is used up for now.", back if back is None or isinstance(back, str) else time.time() + back)]
    async with ship(tmp_path, monkeypatch, {"claude": mind}, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; await awake(ark, "claude"); c.free_at = 0; assert await until(lambda: c.state == "resting", 6); assert least < c.until - time.time() < most and not await until(lambda: len(asked) > 1, 3)
        told, = [e.data["text"] for e in ark.store.events(types=["ship"]) if "breather" in e.data["text"]]; assert (time.strftime("%A", time.localtime(c.until)) in told) == (c.until - time.time() > 72000)


async def test_half_an_emoji(tmp_path, monkeypatch):
    """A server cuts a text in the middle of one. Two halves are one again, and a half alone does not cost her the whole answer."""
    assert whole(["\ud83c\udf4b", {"a": "x\ud83c"}, 3, None]) == ["🍋", {"a": "x\ufffd"}, 3, None]
    pieces = ["Good morning ", "\ud83c", "\udf4b", "!"]
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [*map(Delta, pieces), Text("".join(pieces), final=True), Done()]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); ark.captain_goes("lounge"); ark.bus.emit("say", "captain", "lounge", text="Claude, good morning!"); assert await until(lambda: ("claude", "Good morning 🍋!") in said(ark))
