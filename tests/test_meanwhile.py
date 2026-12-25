"""Nobody stands about while somebody works. On the second evening with real minds the captain waited fifty seconds for an answer, because another sister had said "back in a minute" and gone to her desk."""

from __future__ import annotations

import time

from aboard import said, ship
from stasisark import web
from stasisark.harness import Text
from test_ship import awake, until


def works(name: str, seconds: float = 2.5):
    def talk(t): yield .05; yield Text(f"I am {name}, back in a minute."); yield ("tool", "shell", {"command": "make"}); yield seconds; yield f"I am {name}, there it is."
    return talk


async def test_everybody_goes_to_work_at_once(tmp_path, monkeypatch):
    three = ("claude", "astra", "gemma"); heard = lambda ark, what: {w for w, t in said(ark, "lounge") if t.endswith(what)}
    async with ship(tmp_path, monkeypatch, {id: works(id) for id in three}, chatter=0) as ark:
        await awake(ark, *three); await web.say(ark, "Would each of you go and make something small?")
        assert await until(lambda: heard(ark, "back in a minute.") == {*three}, 2.4), "they do not wait for one another"
        assert not heard(ark, "there it is.") and await until(lambda: all(ark.seats[id].room == f"cabin:{id}" and ark.seats[id].busy for id in three), 1)
        assert await until(lambda: heard(ark, "there it is.") == {*three}, 5) and all(ark.seats[id].room == "lounge" for id in three), "and each comes back with what she made"


async def test_nor_for_somebody_who_works_on_the_rug(tmp_path, monkeypatch):
    """Making an ornament takes no desk. The others had to watch until it hung."""
    monkeypatch.setattr("stasisark.floor.PATIENCE", .5)
    def cuts(t): yield Text("I'll cut out a star."); yield ("tool", "look_around", {}); yield 3; yield "There it is."
    async with ship(tmp_path, monkeypatch, {"claude": cuts, "astra": lambda t: ["Mind the scissors."]}, chatter=0) as ark:
        await awake(ark, "claude", "astra"); await web.say(ark, "What are you two up to?"); ark.floor.scene("lounge").queue[:] = ["claude", "astra"]
        assert await until(lambda: ("astra", "Mind the scissors.") in said(ark, "lounge"), 2.5) and ark.seats["claude"].busy and ark.seats["claude"].room == "lounge"
        assert await until(lambda: said(ark, "lounge")[-1] == ("claude", "There it is."), 3)


async def test_a_question_does_not_wait_for_another_ones_work(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": works("claude", 4), "astra": lambda t: ["Always, Captain."]}, chatter=0) as ark:
        await awake(ark, "claude", "astra"); await web.say(ark, "Claude, would you make a lamp?")
        assert await until(lambda: said(ark, "lounge")[-1:] == [("claude", "I am claude, back in a minute.")], 2); await until(lambda: ark.seats["claude"].room == "cabin:claude", 1)
        asked = time.time(); await web.say(ark, "Astra, are you hungry?")
        assert await until(lambda: ("astra", "Always, Captain.") in said(ark, "lounge"), 2) and time.time() - asked < 2 and ark.seats["claude"].busy


async def test_whoever_is_at_her_desk_hears_the_next_thing_at_once(tmp_path, monkeypatch):
    """"Claude, make it blue." It reaches her while she is still at it, not when it has long been red."""
    async with ship(tmp_path, monkeypatch, {"claude": works("claude", 3)}, chatter=0) as ark:
        await awake(ark, "claude"); await web.say(ark, "Claude, would you make a lamp?"); m = ark.minds["claude"]
        assert await until(lambda: ark.seats["claude"].room == "cabin:claude", 2)
        await web.say(ark, "Claude, make it a blue one, please."); assert await until(lambda: any("make it a blue one" in n for n in m.nudges), 1) and ark.seats["claude"].busy


async def test_she_has_got_up_from_her_computer(tmp_path, monkeypatch):
    """Whoever is in the lounge is not "at her computer" any more, even in the middle of a turn."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; c.go(c.cabin); c.do("typing", "at her computer"); c.go("lounge")
        assert c.doing["kind"] == "idle"; c.do("typing", "at her computer"); c.to_desk(); assert c.doing["kind"] == "typing", "she had only just sat down"
