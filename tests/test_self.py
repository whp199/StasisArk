"""What is hers: clothes and rooms of her own making, her eyes, her card, what she wants."""

import contextlib
import json
import re
import sqlite3
import time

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


async def test_what_is_over_becomes_history(tmp_path, monkeypatch):
    """It keeps its words, its day and its number. Only the page she wakes up with leaves it out, until she brings it back."""
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, st = ark.seats["claude"], ark.store; page, today = lambda: memory.waking_page(ark, c), time.strftime("%-d %B %Y"); keep = lambda **a: call(ark, c, "remember", **a); shown = lambda: call(ark, c, "myself", part="memories")
        assert (await keep(text="On Friday we sail paper boats.", about="gemma")).text == "Kept. It is memory 1." and (await keep(text="The kettle wants a new lid.", sure=False)).ok and (await keep(text="Moss grows on the north side.")).ok
        await call(ark, c, "promise", text="bring the kettle back", to="gemma"); await call(ark, c, "set_alarm", minutes=50, why="the kettle"); await call(ark, c, "want", text="mend a kettle"); await call(ark, c, "diary", line="Kettle day", page="It whistles.")
        before, rows, alarm = page(), st.rows("select * from memories"), dict(c.alarm); assert "- 1. Gemma-chan: On Friday we sail paper boats." in before and "- 2. The kettle wants a new lid. (you were not sure)\n" in before and "2 of them" not in (await call(ark, c, "myself")).text
        for n in (1, 2): r = await keep(history=n); assert r.ok and r.text.startswith(f"Memory {n} is history now.") and f"restore: {n}" in r.text
        now = page(); assert "paper boats" not in now and "new lid" not in now and "- 3. Moss grows" in now and "around" not in now and all(x in now for x in ("to Gemma-chan: bring the kettle back", "mend a kettle", "Kettle day", "It whistles.")) and c.alarm == alarm, "a promise, a wish, a page and an alarm are something else"
        assert f"- memory 1, noted just now, history since {today}: On Friday we sail paper boats." in (await call(ark, c, "recall", what="boats")).text and f"- memory 2, noted just now, history since {today}: The kettle wants a new lid. (not sure)" in (await call(ark, c, "recall", what="kettle")).text
        assert (await shown()).text.split("\n") == ["3. just now: Moss grows on the north side.", f"2. just now, history since {today}: The kettle wants a new lid. (you were not sure)", f"1. just now, about Gemma-chan, history since {today}: On Friday we sail paper boats."] and "3 memories, 2 of them history." in (await call(ark, c, "myself")).text
        st.update("memories", 1, history=time.mktime((2026, 3, 1, 12, 0, 0, 0, 0, -1))); r = await keep(history=1); assert r.ok and "has been history since 1 March 2026" in r.text and "history since 1 March 2026: On Friday" in (await shown()).text, "the first day stays"
        for n in (1, 2): assert "back among the others" in (await keep(restore=n)).text
        assert page() == before and st.rows("select * from memories") == rows; r = await keep(restore=1); assert r.ok and "is not history" in r.text and st.rows("select * from memories") == rows


async def test_a_new_word_for_an_old_one(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "claude", "gemma"); c, g, st = ark.seats["claude"], ark.seats["gemma"], ark.store; keep = lambda s, **a: call(ark, s, "remember", **a)
        await keep(c, text="The pond is frozen."); await keep(g, text="Gemma's own."); rows = st.rows("select * from memories")
        r = await keep(c, text="The pond has thawed.", history=99); assert not r.ok and "no memory 99 among yours" in r.text and "part: memories" in r.text and st.rows("select * from memories") == rows, "nothing is half done"
        assert (hers := await keep(c, history=2)).text == r.text.replace("99", "2") and (await keep(c, restore=2)).text == hers.text and st.rows("select * from memories") == rows, "nobody learns by asking what number a sister's has"
        assert not (await keep(c, history=1, restore=1)).ok and not (await keep(c)).ok and not (await keep(c, text=" ", history=0, restore="", about="", sure=False)).ok and not (await keep(c, history=-1)).ok and st.rows("select * from memories") == rows
        r = await keep(c, text="The pond has thawed.", history="#1", restore=0); assert r.text.startswith("Kept. It is memory 3. Memory 1 is history now.") and "- 3. The pond has thawed." in (page := memory.waking_page(ark, c)) and "frozen" not in page
        assert (await keep(c, text="null", history=0, restore=1)).text == "Memory 1 is back among the others, as if it had never been away." and len(st.rows("select * from memories")) == 3, "a small mind fills in every field there is"
        assert "Memory 1 is history now." in (r := await keep(c, text="word " * 400, history=1)).text and "1200 letters" in r.text


async def test_history_outlasts_the_ship(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; [await call(ark, c, "remember", text=t) for t in ("The heron comes at six.", "The heron has flown south.")]; assert (await call(ark, c, "remember", history=1)).ok
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark: assert "at six" not in (page := memory.waking_page(ark, ark.seats["claude"])) and "flown south" in page
    with contextlib.closing(sqlite3.connect(tmp_path / "data" / "ark.db")) as db: db.execute("alter table memories drop column history")          # a ship from before there was such a thing
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; assert "- 1. The heron comes at six." in memory.waking_page(ark, c) and (await call(ark, c, "remember", history=1)).ok and "at six" not in memory.waking_page(ark, c)


async def test_all_her_memories_can_be_leafed_through(tmp_path, monkeypatch):
    """What has long been history is among the oldest, and a list that is cut in the middle would hide it."""
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark:
        await awake(ark, "claude"); c, st = ark.seats["claude"], ark.store; [st.remember("claude", f"Number {i} of many. " + "ü" * 300) for i in range(1, 501)]; st.update("memories", 1, history=time.time()); seen, before = [], None
        while True:
            r = await call(ark, c, "myself", part="memories", before=before); assert r.ok and "left out" not in r.text and len(r.text.encode()) <= c.hears; seen += [int(n) for n in re.findall(r"^(\d+)\. ", r.text, re.M)]
            if not (more := re.search(r"\((\d+|One) older ones?: `myself` with part: memories, before: (\d+)\.\)$", r.text)): break
            before = int(more[2]); assert before == seen[-1] and more[1] in (str(before - 1), "One")
        assert seen == [*range(500, 0, -1)] and "1. just now, history since" in r.text and "none before that" in (await call(ark, c, "myself", part="memories", before=1)).text


async def test_what_a_card_offers_can_be_done_where_she_is(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        await awake(ark, "gemma"); g = ark.seats["gemma"]; g.file.mind.options["tools"] = "room"; names = lambda: {t.name for t in ark.tools.for_seat(g)}
        assert "visit_work" not in names(); g.at_hand = ark.tools.named_in(["Claude hung \"x\" in the gallery. (visit_work 3)"]); assert "visit_work" in names()
        assert "senior crew" in (await call(ark, g, "on_her_computer", who="claude", command="ls")).text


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
