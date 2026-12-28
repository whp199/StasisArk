"""What is hers: clothes and rooms of her own making, her eyes, her card, what she wants."""

import json
import re

import pytest

from aboard import ship
from stasisark import made, memory, mirror, places
from stasisark.harness import Image
from stasisark.seat import Turn
from test_ship import awake

HAT = '<svg viewBox="-120 -240 240 500"><path d="M-84 -66C-80 -140 80 -140 84 -66Z" fill="#e2584f"/></svg>'
WHALE = '<svg viewBox="0 0 150 110"><rect width="150" height="110" fill="navy"/><path d="M20 60C30 20 110 20 120 60Z" fill="#5a78c4"/></svg>'


def png(w=300, h=200) -> bytes:
    import struct
    return b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", w, h) + b"\x08\x06\0\0\0" + b"\0" * 40


async def call(ark, seat, tool, **a): return await ark.tools.call(seat, tool, a)


async def test_she_makes_a_hat_and_wears_it_and_gives_one_away(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]
        sheet = (await call(ark, c, "make_thing", kind="hat")).text
        assert "top of your head is y=-100" in sheet and "<svg" in sheet
        r = await call(ark, c, "make_thing", kind="hat", name="Red cap", drawing=HAT, about="for bad hair days")
        assert r.ok and "number 1" in r.text and "made: 1" in r.text
        assert (await call(ark, c, "change_clothes", made=[1])).ok and c.look[0]["made"] == {"hat": 1}
        assert (await call(ark, c, "change_clothes", made="1", top="hoodie")).ok and c.look[0]["made"] == {"hat": 1}
        assert '"Red cap"' in (await call(ark, c, "mirror")).text
        assert "nowhere near your body" in (await call(ark, c, "make_thing", kind="hat", drawing=HAT.replace("M-84", "M900").replace("C-80", "C900").replace(" 80 ", " 900 ").replace(" 84 ", " 900 "))).text
        assert "no number 1 in your chest" in (await call(ark, g, "change_clothes", made=[1])).text
        assert "on its way" in (await call(ark, c, "give", number=1, to="Gemma", note="for you")).text
        assert "already has one" in (await call(ark, c, "give", number=1, to="gemma")).text
        assert any('"Red cap"' in n and '"for you"' in n for n in g.news)
        assert (await call(ark, g, "change_clothes", made=[1])).ok and "from Claude" in (await call(ark, g, "chest")).text
        assert (await call(ark, g, "change_clothes", on_head=["bow"])).ok and "made" not in g.look[0], "choosing a hat from the wardrobe takes the made one off"
        assert "wear" in (await call(ark, c, "decorate", what="1")).text


async def test_her_cabin_is_what_she_makes_of_it(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]
        assert (await call(ark, c, "make_thing", kind="wall", name="Whale at night", drawing=WHALE)).ok
        assert (await call(ark, c, "make_thing", kind="motif", name="dot", drawing='<svg viewBox="0 0 9 9"><circle cx="4" cy="4" r="3" fill="gold"/></svg>')).ok
        assert "belongs on the wall" in (await call(ark, c, "decorate", what="1", where="floor")).text
        assert (await call(ark, c, "decorate", what="1", where="wall_left")).ok and c.style["treasures"]["wall_left"] == {"made": 1}
        assert (await call(ark, c, "decorate", what="1", at="12, 90", size=9)).ok and c.style["free"] == [{"what": {"made": 1}, "x": 12, "y": 90, "size": 2.5}]
        assert (await call(ark, c, "decorate", what="lantern", at="40,80")).ok and (await call(ark, c, "decorate", what="nothing", at="13,88")).ok and [f["what"] for f in c.style["free"]] == ["lantern"]
        assert (await call(ark, c, "decorate", motif="2", wall="#112233")).ok and c.style["motif"] == {"made": 2} and c.style["wall"] == "#112233"
        assert (await call(ark, c, "decorate", pattern="stripes")).ok and "motif" not in c.style
        assert made.used(c.style, c.look or []) == {1} and made.drawings(ark, [1])[1]["ops"][0]["f"] == "#000080"
        g.go(c.cabin); seen = (await call(ark, g, "look_around")).text
        assert '"Whale at night", made by Claude' in seen
        # nothing leaves its place without a word, and she hears how it goes up again
        told = (await call(ark, c, "decorate", what="ford circles", where="wall_left")).text
        assert 'To make room for it, this came down (wall left): "Whale at night", made by Claude.' in told and "what: 1 and `at`" in told
        assert "came down" not in (await call(ark, c, "decorate", what="1", at="18.5,50", size=.75)).text and c.style["treasures"]["wall_left"] == "ford_circles" and c.style["free"][-1] == {"what": {"made": 1}, "x": 18.5, "y": 50, "size": .75}
        assert "came down" not in (await call(ark, c, "decorate", what="ford circles", where="wall_left")).text, "the same thing again"
        told = (await call(ark, c, "decorate", what="window", where="wall_left")).text; assert "(wall left): ford circles." in told and "what: ford_circles" in told
        assert "came down" not in (await call(ark, c, "decorate", what="nothing", where="wall_left")).text, "she cleared it herself"
        assert (await call(ark, c, "decorate", what="nothing", at="18,50")).ok and (await call(ark, c, "decorate", what="1", where="wall_left")).ok
        # a picture of hers on the wall
        ark.computers["claude"].files["~/me.png"] = png(); ark.computers["claude"].files["~/odd.bin"] = b"hello"
        assert (await call(ark, c, "make_thing", kind="wall", name="Self", file="~/me.png")).ok and made.get(ark, 3)["art"] == {"picture": made.get(ark, 3)["art"]["picture"], "w": 300, "h": 200}
        assert "not a picture" in (await call(ark, c, "make_thing", kind="wall", file="~/odd.bin")).text
        assert "has to be a drawing" in (await call(ark, c, "make_thing", kind="hat", file="~/me.png")).text


async def test_she_can_see(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c = ark.seats["claude"]; asked = []
        async def glass(a, ticket, size): asked.append(json.loads(json.dumps(a.scenes[ticket]))); return Image(b"jpeg", "image/jpeg")
        ark.look_glass = glass
        assert (await call(ark, c, "mirror")).images and asked[-1]["scene"] == "girl"
        assert not (await call(ark, c, "look_around")).images
        assert (await call(ark, c, "look_around", picture=True)).images
        assert {p["id"] for p in asked[-1]["people"]} == {"claude", "gemma", "captain"} and asked[-1]["room"] == "lounge"
        r = await call(ark, c, "make_thing", kind="hat", name="cap", drawing=HAT); assert r.images and asked[-1]["look"][0]["made"] == {"hat": 1} and asked[-1]["made"]["1"]["kind"] == "hat" and c.look is None
        assert (await call(ark, c, "photo", caption="us")).images and asked[-1]["people"][0]["look"] is None
        assert (await call(ark, c, "decorate", wall="mint")).images and asked[-1]["style"]["wall"] == "#a7e6b0"
        assert not ark.scenes, "a ticket is gone when the picture is taken"
        async def broken(*a): raise RuntimeError("dark")
        ark.look_glass = broken
        r = await call(ark, c, "mirror"); assert r.ok and not r.images and "You are wearing" in r.text


async def test_her_card_is_hers(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [("tool", "change_yourself", {"card": "You are Claude, and you collect doors.", "thinking": "low", "title": "keeper of doors"}), "Done."] if "rewrite" in t else ["Hm."]}, only=("claude",)) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        first, day = ark.minds["claude"], c.session
        await c.take(Turn("free", "rewrite")); assert c.mind is None, "the day goes on with the new words"
        await c.take(Turn("free", "go on"))
        assert ark.minds["claude"] is not first and "you collect doors" in ark.minds["claude"].persona and c.session == day and "first morning" not in ark.minds["claude"].heard[0]
        assert c.file.mind.effort == "low" and c.view()["title"] == "keeper of doors"
        cards = (await call(ark, c, "myself", part="card")).text
        assert "you collect doors" in cards and "Copper hair" in cards
        old = int(re.search(r"\n(\d+)\. ", cards)[1]); assert (await call(ark, c, "change_yourself", older_card=old)).ok and "Copper hair" in memory.me(c)
        assert memory.persona(ark, c) in (await call(ark, c, "myself", part="words")).text
        memory.put(c, "me.md", "You are Claude. You wrote this with your own editor."); assert "own editor" in memory.persona(ark, c) and "own editor" in (await call(ark, c, "myself")).text
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark: assert ark.seats["claude"].file.title == "keeper of doors", "it is still so tomorrow"


async def test_what_she_wants_is_there_in_the_morning(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g = ark.seats["claude"], ark.seats["gemma"]
        assert "number 1" in (await call(ark, c, "want", text="learn to draw hands", next="look at my own")).text
        assert "learn to draw hands" in memory.waking_page(ark, c) and "learn to draw hands" not in memory.waking_page(ark, g)
        assert "not one of yours" in (await call(ark, g, "want", number=1, let_go=True)).text
        assert "learn to draw hands" in (await call(ark, c, "myself")).text
        assert (await call(ark, c, "want", number=1, done="they have five fingers now")).ok and "hands" not in memory.waking_page(ark, c)


async def test_what_a_card_offers_can_be_done_where_she_is(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; g.file.mind.options["tools"] = "room"; names = lambda: {t.name for t in ark.tools.for_seat(g)}
        assert "visit_work" not in names(); g.at_hand = ark.tools.named_in(["Claude hung \"x\" in the gallery. (visit_work 3)"]); assert "visit_work" in names()
        assert "older sisters" in (await call(ark, g, "on_her_computer", who="claude", command="ls")).text


async def test_the_captain_has_a_cabin_too(tmp_path, monkeypatch):
    from stasisark import web
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        await call(ark, c, "make_thing", kind="hat", name="cap", drawing=HAT); await call(ark, c, "make_thing", kind="wall", name="Whale", drawing=WHALE)
        await call(ark, c, "give", number=1, to="captain"); await call(ark, c, "give", number=2, to="the captain")
        assert [m["id"] for m in web.state(ark)["captain"]["chest"]] == [2, 1]
        assert await web.VERBS["wear"](ark, number=1) == {"hat": 1} and (await web.VERBS["furnish"](ark, what="2", where="wall_middle"))["treasures"]["wall_middle"] == {"made": 2}
        await web.VERBS["go"](ark, room="cabin:captain"); assert "the captain's cabin" in ark.around(c) and places.find(ark, "the captain's cabin", "claude") == "cabin:captain"
        assert (await call(ark, c, "go", where="captain's cabin")).ok and '"Whale", made by you' in (await call(ark, c, "look_around")).text.replace("made by Claude", "made by you")
        scene = mirror.room(ark, "cabin:captain"); assert made.used(scene) == {1, 2}


async def test_a_slip_is_named_and_not_swallowed(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, dot = ark.seats["claude"], '<path d="M1 1L5 1L3 4Z" fill="gold"/>'
        r = await ark.tools.call(c, "make_thing", {"kind": "motif", "name": "leaf", "drawing": f"<svg viewBox='0 0 9 9'>{dot}</svg>", "gift_for": "gemma"})
        assert r.ok and "nothing about gift_for" in r.text and "sleeve_color" in r.text
        r = await ark.tools.call(c, "make_thing", {"kind": "motif", "name": "confetti", "drawing": f"<svg viewBox='0 0 9 9'>{dot * 17}</svg>"})
        assert not r.ok and "17 shapes" in r.text
