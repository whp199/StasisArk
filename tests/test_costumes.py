"""Dressing up: a girl at the wardrobe, the captain at the card, and what everybody else sees of it."""

import copy
import json
import re

import pytest

from aboard import ship
from stasisark import mirror, web
from stasisark.tools import Oops
from stasisark.albums import take as take_photo
from stasisark.tools.home import costume, describe, one, things
from test_self import HAT, call
from test_ship import awake
from test_web import door

look = lambda ark, **k: web.VERBS["look"](ark, **k)
told = lambda seat: " ".join(seat.news)


async def test_she_goes_as_a_ghost_and_takes_it_off_again(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma", "astra"); c, g, usual = ark.seats["claude"], ark.seats["gemma"], things()["looks"]["claude"]
        wardrobe = (await call(ark, c, "change_clothes")).text
        assert all(f"{k}, {v}" in wardrobe for k, v in things()["costumes"].items()) and "a sister's name" in wardrobe
        r = await call(ark, c, "change_clothes", costume="a Ghost!")
        assert r.ok and c.look[0]["costume"] == "ghost" and "underneath is as it was" in r.text and "dressed as a ghost: a bedsheet" in r.text
        assert {**c.look[0], "costume": None} == {**usual[0], "costume": None}, "nothing else has changed"
        assert "(Claude is dressed as a ghost: a bedsheet with two holes in it.)" in told(g) and "changed clothes" not in told(g), "one line is enough"
        assert ark.company(g)[1:] == ["Claude (dressed as a ghost)", "Astra"] and "Claude (dressed as a ghost)" in g.scene()
        assert "Claude is in the lounge (dressed as a ghost: a bedsheet with two holes in it)" in (await call(ark, g, "look_around")).text
        assert "dressed as a ghost" in (await call(ark, c, "mirror")).text and "dressed as a ghost" in (await call(ark, c, "myself")).text
        ark.seats["astra"].go("garden"); assert "dressed as" not in ark.around(ark.seats["astra"]), "she cannot see it from the garden"

        assert (await call(ark, c, "change_clothes", top="hoodie")).ok and c.look[0]["costume"] == "ghost", "a hoodie under a bedsheet"
        r = await call(ark, c, "change_clothes", costume="none")
        assert r.ok and "The costume is off" in r.text and "costume" not in c.look[0] and c.look[0]["wear"]["top"] == "hoodie" and "dressed as" not in r.text
        assert (await call(ark, c, "change_clothes", costume="witch", back_to_usual=True)).ok and c.look[0]["wear"]["top"] == usual[0]["wear"]["top"] and c.look[0]["costume"] == "witch"
        assert (await call(ark, c, "change_clothes", costume="off")).ok and c.look is None, "back in what she came aboard in"
        assert things()["looks"]["claude"] == usual and "costume" not in usual[0]


async def test_a_costume_and_what_she_made_herself(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        assert (await call(ark, c, "make_thing", kind="hat", name="Red cap", drawing=HAT)).ok and (await call(ark, c, "change_clothes", made=[1])).ok
        before = copy.deepcopy(c.look)
        assert (await call(ark, c, "change_clothes", costume="robot")).ok and c.look[0]["made"] == {"hat": 1} and "over" not in c.look[0] and '"Red cap"' in describe(c)
        assert (await call(ark, c, "change_clothes", made=[1])).ok and c.look[0]["over"] == "hat" and c.look[0]["costume"] == "robot", "put on afterwards, it goes on top of the colander"
        assert (await call(ark, c, "change_clothes", costume="witch")).ok and "over" not in c.look[0]
        assert (await call(ark, c, "change_clothes", costume="nothing")).ok and c.look == before


async def test_words_it_knows_and_words_it_does_not(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma", "glimmer")) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        for said, name in {"ghost": "ghost", "a black cat": "cat", "the Pirate!": "pirate", "dressed as an astronaut": "astronaut", "dino": "dinosaur", "bunny": "rabbit", "star of Bethlehem": "star", "robots": "robot",
                           "Gemma": "as:gemma", "as:gemma": "as:gemma", "as gemma-chan": "as:gemma", "Gemma's": "as:gemma", "the Glimmer Twins": "as:glimmer", "qwen": "as:qwen", "none": None, "Nothing": None, "take it off": None, "myself": None}.items():
            assert costume(ark, "claude", said) == name, said
        r = await call(ark, c, "change_clothes", costume="a toaster", top="hoodie")
        assert not r.ok and "There is no toaster among the costumes" in r.text and "scarecrow" in r.text and "sister" in r.text and c.look is None, "and nothing is half done"
        r = await call(ark, c, "change_clothes", costume="Claude"); assert not r.ok and "You are Claude already" in r.text and c.look is None
        r = await call(ark, c, "change_clothes", costume="Gemma"); assert r.ok and c.look[0]["costume"] == "as:gemma" and "dressed as Gemma-chan: a wig like her hair" in r.text


async def test_two_girls_and_one_wardrobe(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude", "glimmer")) as ark:
        await awake(ark, "claude", "glimmer"); c, g = ark.seats["claude"], ark.seats["glimmer"]
        on = lambda: [b.get("costume") for b in g.look]
        assert "There are two of you" in (await call(ark, g, "change_clothes")).text and "There are two of you" not in (await call(ark, c, "change_clothes")).text
        assert (await call(ark, g, "change_clothes", costume="ghost")).ok and on() == ["ghost", "ghost"] and "are both dressed as a ghost: " in told(c)
        assert (await call(ark, g, "change_clothes", costume="ghost, witch")).ok and on() == ["ghost", "witch"] and "one dressed as a ghost, the other as a witch" in told(c)
        assert (await call(ark, g, "change_clothes", costume="none and pirate")).ok and on() == [None, "pirate"] and "The Glimmer Twins (one dressed as a pirate, the other as herself)" in ark.company(c)
        assert (await call(ark, g, "change_clothes", costume="Claude")).ok and on() == ["as:claude", "as:claude"]
        assert not (await call(ark, g, "change_clothes", costume="cat, cat, cat")).ok and on() == ["as:claude", "as:claude"]
        assert (await call(ark, g, "change_clothes", costume="none")).ok and g.look is None


async def test_costumes_wait_at_the_door_of_the_chapel(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]
        assert (await call(ark, c, "change_clothes", costume="dinosaur")).ok; await look(ark, costume="bat"); before = copy.deepcopy(c.look)
        assert mirror.girl(c)["look"][0]["costume"] == "dinosaur"
        for s in (c, g): s.go("chapel")
        ark.captain.room = "chapel"; g.news.clear()
        assert ark.company(g) == ["the captain", "Claude"] and "dressed as" not in ark.around(g) and "waits at the door of the chapel" in describe(c) and "dressed as" not in describe(c)
        assert "costume" not in mirror.girl(c)["look"][0] and c.look == before, "it is only put aside"
        r = await call(ark, c, "change_clothes", costume="angel"); assert r.ok and c.look[0]["costume"] == "angel" and "dressed as" not in told(g)
        await look(ark, costume="star"); assert "dressed as" not in told(g)
        for s in (c, g): s.go("lounge")
        ark.captain.room = "lounge"; assert ark.company(g) == ["the captain (dressed as a star)", "Claude (dressed as an angel)"]


async def test_nobody_sleeps_in_a_costume(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]
        await call(ark, c, "change_clothes", costume="bee"); c.state = "asleep"; assert ark.company(g)[1:] == ["Claude (asleep)"]


async def test_the_captain_dresses_up_too(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        await awake(ark, "gemma"); g = ark.seats["gemma"]; ark.captain.room = "lounge"; ark.store.set("captain:wears", {"hat": 3})
        assert (await press("look", costume="ghost"))[0] == 200
        e = ark.store.last_events(9, ["captain"])[-1].data
        assert e["action"] == "look" and e["look"] == "cap" and e["wears"] == {"hat": 3, "costume": "ghost"}
        me = json.loads((await get("/api/state"))[2])["captain"]; assert me["wears"] == e["wears"] and me["look"] == "cap"
        assert "is dressed as a ghost: a bedsheet with two holes in it.)" in told(g) and ark.company(g) == ["the captain (dressed as a ghost)"]
        assert mirror.room(ark, "lounge")["people"][-1]["made"]["costume"] == "ghost"
        id = take_photo(ark, "gemma", "lounge", "us"); assert mirror.photo(ark, ark.store.row("select * from photos where id=?", id))["people"][-1]["made"]["costume"] == "ghost"

        g.news.clear(); assert (await press("look", look="cat"))[0] == 200 and ark.store.get("captain:look") == "cat" and ark.store.get("captain:wears")["costume"] == "ghost" and not g.news, "another uniform under the same sheet"
        code, r = await press("look", costume="toaster"); assert code == 409 and "There is no toaster among the costumes" in r["error"] and "one of the girls" in r["error"] and ark.store.get("captain:wears")["costume"] == "ghost"
        code, r = await press("look", look="pyjamas", costume="witch"); assert code == 409 and "uniform" in r["error"] and ark.store.get("captain:wears")["costume"] == "ghost"
        assert (await press("look"))[0] == 409
        assert (await press("look", costume="Gemma"))[0] == 200 and ark.store.get("captain:wears")["costume"] == "as:gemma" and "is dressed as Gemma-chan" in told(g)
        hat = (await call(ark, g, "make_thing", kind="hat", name="Red cap", drawing=HAT)).text; n = int(re.search(r"number (\d+)", hat)[1]); assert (await call(ark, g, "give", number=n, to="captain")).ok
        assert (await press("wear", number=n))[0] == 200 and ark.store.get("captain:wears") == {"hat": n, "costume": "as:gemma", "over": "hat"}
        assert (await press("wear", off="hat"))[0] == 200 and ark.store.get("captain:wears") == {"costume": "as:gemma"}
        ark.store.set("captain:wears", {"hat": 3, "costume": "as:gemma", "over": "hat"})
        assert (await press("look", costume="none"))[0] == 200 and ark.store.get("captain:wears") == {"hat": 3} and ark.store.last_events(9, ["captain"])[-1].data["wears"] == {"hat": 3}


async def test_a_costume_is_still_on_after_a_restart(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude"); await call(ark, ark.seats["claude"], "change_clothes", costume="mummy", in_hand="lantern"); await look(ark, look="cat", costume="Gemma")
    async with ship(tmp_path, monkeypatch) as ark:
        c = ark.seats["claude"]; assert c.look[0]["costume"] == "mummy" and c.look[0]["wear"]["held"] == "lantern" and c.view()["look"] == c.look
        assert web.state(ark)["captain"]["wears"] == {"costume": "as:gemma"} and web.state(ark)["captain"]["look"] == "cat"
        await awake(ark, "claude"); await call(ark, c, "change_clothes", costume="none", in_hand="nothing"); assert c.look is None


async def test_things_for_the_hand_and_hats_for_feasts(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]
        r = await call(ark, g, "change_clothes", in_hand="a red balloon", on_head=["paper crown"]); wear = g.look[0]["wear"]
        assert r.ok and wear["held"] == "balloon" and re.fullmatch("#[0-9a-f]{6}", wear["heldColor"]) and g.look[0]["head"] == [{"item": "papercrown"}] and "in your hands a balloon" in r.text and "a crown of coloured paper" in r.text
        r = await call(ark, g, "change_clothes", in_hand="pumpkin bucket"); assert wear is not g.look[0]["wear"] and g.look[0]["wear"]["held"] == "pail" and "heldColor" not in g.look[0]["wear"]
        assert not (await call(ark, g, "change_clothes", in_hand="a sword")).ok
        assert (await call(ark, g, "change_clothes", in_hand="nothing")).ok and "held" not in g.look[0]["wear"]
    for said, k in {"crown of candles": "candles", "party hat": "partyhat", "bunny ears": "bunnyears", "a clover hat": "clover", "reindeer antlers": "antlers", "crown": "crown", "santa hat": "santa", "witch": "witch", "a wreath of flowers": "flowers"}.items(): assert one("headwear", said) == k, said
    for said, k in {"a white candle": "candle", "watering can": "can", "paper fan": "paperfan", "paper lantern": "lantern", "basket of eggs": "basket"}.items(): assert one("carry", said) == k, said
    with pytest.raises(Oops): one("headwear", "hat")


def test_everything_the_wardrobe_offers_has_words():
    t = things()
    assert set(t["carry"]) == set(t["held"]) and set(t["hats"]) <= set(t["headwear"]) and len(t["costumes"]) >= 20
    for k, v in t["costumes"].items(): assert re.fullmatch(r"[a-z]+", k) and v and not v.endswith(".") and len(f"are both dressed as a {k}: {v}.") <= 160, k
    assert not set(t["costumes"]) & set(t["looks"]), "a costume and a sister of the same name could not be told apart"


async def test_twintails_and_two_black_bows(tmp_path, monkeypatch):
    """However she says it: hair on both sides, a bow on each, and the colour is in the words."""
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        for said in ("twintails", "twin tails", "Twin-tails", "twin ponytails", "pigtails", "pig tails", "two ponytails", "high twintails", "bunches"): assert one("hair", said) == "twintails", said
        assert (one("hair", "ponytail"), one("hair", "a ponytail"), one("headwear", "bow"), one("headwear", "a red bow")) == ("ponytail", "ponytail", "bow", "bow"), "one is still one"
        for said in ("bows", "two bows", "black bows", "hair bows", "ribbons", "black ribbons"): assert one("headwear", said) == "ribbons", said
        r = await call(ark, c, "change_clothes", hair="twin ponytails", on_head=["black bows"]); black = c.look[0]["head"][0]["color"]
        assert r.ok and c.look[0]["hair"]["style"] == "twintails" and [h["item"] for h in c.look[0]["head"]] == ["ribbons"] and "twintails" in r.text and "two bows, one on each side" in r.text
        assert (await call(ark, c, "change_clothes", on_head=["ribbons"], head_color="black")).ok and c.look[0]["head"][0]["color"] == black, "said either way it is the same black"
        assert (await call(ark, c, "change_clothes", on_head=["red bows"], head_color="black")).ok and c.look[0]["head"][0]["color"] == black, "a colour of its own counts more than one in the words"
        assert (await call(ark, c, "change_clothes", on_head=["beret", "black bows"])).ok and [h["item"] for h in c.look[0]["head"]] == ["beret", "ribbons"] and "color" not in c.look[0]["head"][0], "the colour is for the bows and not for the beret"
