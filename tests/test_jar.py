"""The captain's idea jar: a hand finds every idea in it, more than one of them may like the same, and the captain hears what they say about it."""

import random
import re

from aboard import ship
from stasisark import hand, web
from test_private import call, ears
from test_ship import awake


def pressing(ark): return lambda verb, **k: web.VERBS[verb](ark, **k)          # what the page's buttons do


def found(ark, her, rng) -> int | None:
    c = hand._idea(ark, ark.seats[her], rng); return int(re.search(r"take_idea (\d+)", c)[1]) if c else None


async def test_more_than_one_of_them_can_take_the_same(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        press = pressing(ark); await awake(ark, "gemma", "astra", "claude"); n = (await press("suggest", text="A map of the ship, with a mouse hidden in it. More than one of you may take this."))["id"]; own = (await press("suggest", text="A rhythm game", to="gemma"))["id"]
        r = await call(ark, "astra", "take_idea", number=n, words="  I know just the thing!  "); assert r.ok and "took it as well" not in r.text
        r = await call(ark, "gemma", "take_idea", number=n); assert r.ok and "Astra took it as well: make one of your own, or ask whether you can join in." in r.text; await call(ark, "gemma", "take_idea", number=n, words="Mine is better."); await call(ark, "gemma", "take_idea", number=own)
        jar = {i["id"]: i for i in web.state(ark)["ideas"]}; assert jar[n]["taken"] == "astra,gemma" and jar[n]["said"] == {"astra": "I know just the thing!", "gemma": "Mine is better."} and jar[own]["taken"] == "gemma" and jar[own]["said"] == {}
        assert [(e.data["taken"], e.data.get("note")) for e in ark.store.events(types=["suggest"]) if e.who != "captain" and e.data["id"] == n] == [("astra", "I know just the thing!"), ("gemma", None), ("gemma", "Mine is better.")], "so the captain hears it"
        board = lambda her: ark.tools.call(ark.seats[her], "projects", {}); t = (await board("claude")).text; assert "Astra and Gemma-chan took it, and you can as well" in t and "rhythm" not in t and "three.js" not in (await board("gemma")).text
        assert not (await call(ark, "claude", "take_idea", number=own)).ok and "rhythm" not in ears(ark, "claude") + ears(ark, "astra"); await press("idea_away", id=n); assert not (await call(ark, "claude", "take_idea", number=n)).ok


async def test_a_hand_finds_every_idea_in_a_full_jar(tmp_path, monkeypatch):
    """It only ever felt for the six on top. Whatever lay below them came to nobody any more."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        press = pressing(ark); await awake(ark, "gemma", "astra"); g, rng = ark.seats["gemma"], random.Random(3); all_ = [(await press("suggest", text=f"Idea number {i}"))["id"] for i in range(20)]; own = (await press("suggest", text="Only for you", to="gemma"))["id"]; await call(ark, "astra", "take_idea", number=all_[4])
        assert found(ark, "gemma", rng) == own, "her own desk first"; came = [found(ark, "gemma", rng) for _ in range(25)]
        assert came[:2] == [own, own] and sorted(came[2:22]) == all_ and came[21] == all_[4] and came[2:21] != sorted(came[2:21], reverse=True) and came[22:] == [None] * 3, "then all of the others once, in no order, and last what somebody has taken already"
        assert found(ark, "astra", rng) in all_ and own not in {found(ark, "astra", rng) for _ in range(30)}
        ark.store.db.execute("delete from state where key like 'offered:%'"); g.dealt.clear(); card = hand._idea(ark, g, rng); g.dealt.append(card); assert found(ark, "gemma", rng) != own, "not twice in a row"; assert ark.store.get(f"offered:{own}:gemma") == 1, "and what she did not see does not count"
        assert "And 9 more, further down." in (await call(ark, "gemma", "projects")).text


async def test_a_full_jar_does_not_hide_a_feast(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        press = pressing(ark); await awake(ark, "gemma"); g, rng = ark.seats["gemma"], random.Random(7); [await press("suggest", text=f"Idea number {i}") for i in range(40)]; monkeypatch.setattr(ark.feasts, "card_for", lambda seat, rng: f"The tree wants a star. ({rng.random()})")
        hands = [await hand.deal(ark, g, rng) for _ in range(24)]; tree, jar = (sum(any(w in c for c in h) for h in hands) for w in ("The tree wants", "An idea the captain left")); assert tree + jar == 24 and tree > 5 and jar > 5, (tree, jar)
