"""A year of feasts aboard, with pretend minds and a clock that can be turned."""

import asyncio
import datetime
import random
import time

import pytest

from aboard import ship
from stasisark import feasts, holidays, logbook, made, patterns, web
from stasisark.feasts import NotNow

REAL = time.time


@pytest.fixture
def clock(monkeypatch):
    """clock(2026, 12, 24, 20) turns every clock aboard."""
    off = [0.0]
    monkeypatch.setattr(time, "time", lambda: REAL() + off[0])
    def turn(*a): off[0] = datetime.datetime(*a).timestamp() - REAL()
    turn(2026, 12, 23, 18)
    return turn


async def crew(ark, *ids):
    """Everybody is aboard and awake, and the captain has set sail."""
    ark.store.set("sailed", time.time() - 3600)
    for id in ids or list(ark.seats): s = ark.seats[id]; s.boarded = s.boarded or time.time() - 3600; s.set_state("awake"); s.go("lounge")
    ark.quiet = True; ark.feasts.rng = random.Random(4)
    return [ark.seats[i] for i in ids or list(ark.seats)]


def caller(ark):
    async def call(seat, do=None, **k): return await ark.tools.call(seat, "celebrate", {**({"do": do} if do else {}), **k})
    return call


def beat(ark): ark.feasts.beat()


async def test_two_days_before_christmas(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        r = await call(gemma); assert "ornament" in r.text and "present" in r.text and "valentine" not in r.text and "2" not in r.text.split("\n")[0]
        r = await call(gemma, "tree"); assert "candy cane" in r.text and "Give it a `name`" in r.text
        r = await call(gemma, "ornament", name="Sir Pinecone", shape="ball", colors=["brown", "green"]); assert r.ok and "Sir Pinecone" in r.text and gemma.room == "lounge"
        r = await call(claude, "ornament", drawing='<svg viewBox="0 0 60 60"><circle cx="30" cy="30" r="20" fill="red"/></svg>', name="a very round thing"); assert r.ok, r.text
        assert "There is no pattern called spaceship" in (await call(claude, "ornament", shape="spaceship")).text
        d = F.dress(); assert len(d["tree"]["ornaments"]) == 2 and not d["tree"]["star"] and d["looks"] == ["christmas"] and len({o["hook"] for o in d["tree"]["ornaments"]}) == 2
        look = (await ark.tools.call(astra, "look_around", {})).text
        assert "Christmas tree" in look and "Sir Pinecone" in look and "by Claude" in look
        assert any("hangs \"Sir Pinecone\" on the tree" in n for n in astra.news)
        clock(2026, 12, 24, 9); assert F.dress()["tree"]["star"]


async def test_presents_stay_shut_until_christmas_and_nobody_goes_without(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        beat(ark); assert {p: F.drew(p) for p in ("claude", "gemma", "astra")} == {p: F.drew(p) for p in ("claude", "gemma", "astra")}
        names = [F.drew(p) for p in ("claude", "gemma", "astra")]; assert len(set(names)) == 3 and all(a != b for a, b in zip(names, ("claude", "gemma", "astra")))
        assert "You drew" in (await call(claude, "present")).text
        assert "empty" in (await call(claude, "present", to="Gemma", note="x")).text or "Say `to` whom" in (await call(claude, "present", to="Gemma")).text
        assert "Well, a little" in (await call(claude, "present", to="Claude", words="me")).text
        m = made.make(ark, "claude", "held", "a tiny lighthouse", '<svg viewBox="-60 60 120 120"><path d="M-10 100L10 100L14 150L-14 150Z" fill="#fff"/></svg>', about="It works.")
        r = await call(claude, "present", to="Gemma", number=m["id"], note="for dark evenings"); assert r.ok and "Friday, 25 December" in r.text
        r = await call(gemma, "present", to="captain", words="Good for one song, any song."); assert r.ok
        # who it is for is nobody's business yet
        heard = "\n".join(astra.news); assert "something wrapped under the tree" in heard and "Gemma" not in heard.split("something wrapped")[0].split("\n")[-1].replace("Gemma-chan puts", "")
        v = F.view()["presents"]; assert len(v) == 2 and [p.get("whom") for p in v] == [None, None] and not any(p["mine"] or "words" in p for p in v)
        assert "stays shut until" in (await call(gemma, "open")).text or "nothing for anybody" in (await call(gemma, "open")).text
        assert (await call(gemma, "open")).ok is False
        clock(2026, 12, 25, 0, 0, 30); beat(ark)
        gifts = F.rows("present", 2026); assert {g["whom"] for g in gifts} == {"claude", "gemma", "astra", "captain"} and len(gifts) == 4       # the ship thought of the other two
        assert "with your name on it" in F.news_for("astra")[0]
        r = await call(gemma, "open"); assert r.ok and "a tiny lighthouse" in r.text and "for dark evenings" in r.text and "It works." in r.text and made.has(ark, "gemma", m["id"])
        assert any("has opened your present, \"a tiny lighthouse\"" in n for n in claude.news)
        r = await call(astra, "open"); assert "the ship herself" in r.text and len(made.chest(ark, "astra")) == 1
        assert "still wrapped" in (await call(astra, "open")).text or "nothing for anybody" in (await call(astra, "open")).text
        mine = next(p for p in F.view()["presents"] if p["mine"]); got = F.unwrap("captain", mine["id"]); assert got["words"] == "Good for one song, any song." and got["left"] == 0
        beat(ark); assert len(F.rows("present", 2026)) == 4


async def test_a_ship_that_is_first_switched_on_at_christmas(tmp_path, monkeypatch, clock):
    clock(2026, 12, 25, 15)
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma")) as ark:
        F = ark.feasts; F.rng = random.Random(1); beat(ark); assert F.rows("present") == []                      # nobody has said "set sail" yet
        ark.store.set("sailed", time.time()); beat(ark); assert [r["whom"] for r in F.rows("present")] == ["captain"]
        s = ark.seats["gemma"]; s.boarded = time.time(); ark.bus.emit("ship", "gemma", "lounge", boarded=True)
        assert {r["whom"] for r in F.rows("present")} == {"captain", "gemma"} and F.waiting("gemma")
        r = F.wrap("captain", "gemma", None, "You are the best thing about today."); assert r["opens"] is None and len(F.waiting("gemma")) == 2
        assert F.dress()["tree"]["star"] and len(F.dress()["tree"]["presents"]) == 3 and "Christmas" in s.scene()


async def test_the_new_year_and_the_kings(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        assert (await call(gemma, "cake")).ok is False and "Sunday, 3 January" in (await call(gemma, "cake")).text
        clock(2026, 12, 31, 20); beat(ark)
        assert "on the wall" in (await call(gemma, "word", words="Onwards")).text; await call(gemma, "word", words="Sideways"); await call(claude, "word", words="slowly")
        assert F.dress()["words"] == ["Sideways", "slowly"]
        ark.quiet = False; claude.go("garden"); gone = []; monkeypatch.setattr(ark.floor, "_go", lambda room, sc: gone.append((room, sc.matter.text)))
        clock(2026, 12, 31, 23, 56); beat(ark); beat(ark); assert claude.room == "lounge" and len(gone) == 1 and "five minutes to midnight" in gone[0][1]
        clock(2027, 1, 1, 0, 0, 5); beat(ark); beat(ark); assert len(gone) == 2 and "It is midnight" in gone[1][1] and "2027" in gone[1][1]
        for aboard, room, where in ((True, "garden", "garden"), (True, "chapel", "lounge"), (True, "cabin:captain", "lounge"), (False, "garden", "lounge")):
            ark.captain.aboard, ark.captain.room = aboard, room; gone.clear(); ark.store.set("feast:called", 0); claude.go("library")
            clock(2026, 12, 31, 23, 56); beat(ark); assert claude.room == where and [g[0] for g in gone] == [where] and f"has come to the {where}" in gone[0][1]
            claude.go("library"); clock(2027, 1, 1, 0, 0, 5); beat(ark); assert claude.room == where and gone[1][0] == where
        ark.captain.aboard, ark.captain.room = False, "lounge"; clock(2027, 1, 1, 0, 1)
        assert F.dress()["words"] == ["Sideways", "slowly"] and F.dress()["looks"][0] == "newyear"
        ark.quiet = True; clock(2027, 1, 3, 12); beat(ark)
        out = {s.id: await call(s, "cake") for s in (claude, gemma, astra)}; out["captain"] = F.slice("captain")
        assert sum("It is the bean" in r.text for r in list(out.values())[:3]) + out["captain"][0] == 1                       # somebody always finds it
        king = F.dress()["king"]; assert any(m["name"] == "a paper crown" for m in made.chest(ark, king))
        assert "had your slice" in (await call(gemma, "cake")).text


async def test_valentines_for_everybody(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        assert "Sunday, 14 February" in (await call(gemma, "valentine")).text
        clock(2027, 2, 2, 10); beat(ark)
        r = await call(gemma, "valentine"); assert "do not have one from you yet: Claude, Astra and the captain" in r.text or all(n in r.text for n in ("Claude", "Astra")), r.text
        r = await call(gemma, "valentine", to="Claude", words="You explain things and I pretend I knew.", shape="heart", colors=["pink", "red"]); assert r.ok and "stays shut until Sunday, 14 February" in r.text
        r = await call(gemma, "valentine", to="captain", words="Thank you for the lights.", secret=True); assert r.ok and "nobody will know" in r.text
        r = await call(astra, "valentine", to="Claude", words="Guess.", secret=True, shape="rocket"); assert r.ok
        assert F.lacking("gemma") == ["astra"]
        assert not any("valentine for" in n for n in claude.news) and (await ark.tools.call(claude, "read_letters", {})).text.count("Guess.") == 0
        clock(2027, 2, 13, 23, 59); beat(ark); claude.news.clear()
        clock(2027, 2, 14, 0, 0, 10); beat(ark); beat(ark)
        assert sum("2 cards that waited for this day" in n for n in claude.news) == 1
        r = await ark.tools.call(claude, "read_letters", {}); assert "from Gemma-chan" in r.text and "You explain things" in r.text and "left the name off" in r.text and "Astra" not in r.text
        id = ark.store.row("select id from letters where recipient='claude' and secret=1")["id"]
        assert "says no" in (await call(claude, "guess", number=id, to="Gemma")).text
        r = await call(claude, "guess", number=id, to="Astra"); assert "It was Astra" in r.text and any("guessed that the card without a name was yours" in n for n in astra.news)
        from stasisark import web
        letters = {l["subject"]: l for l in web.letters(ark)} if hasattr(web, "letters") else {}
        for l in ark.store.rows("select * from letters where recipient='captain'"): assert web._unsigned(l)["sender"] is None
        r = await call(astra, "valentine", to="Gemma", words="Late, but in time."); assert "in the mailbox already" in r.text and any("A card from Astra" in n for n in gemma.news)


async def test_the_egg_hunt(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        clock(2027, 3, 26, 12); beat(ark); assert "egg" not in F.open() and F.dress()["looks"] == []                             # Good Friday
        clock(2027, 3, 27, 12); beat(ark)
        r = await call(gemma, "egg", shape="stripes", colors=["yellow", "blue"]); assert "Then the `place`" in r.text and "on top of the radio" in r.text
        r = await call(gemma, "egg", shape="stripes", colors=["yellow", "blue"], place="on the radio", name="Beatrice", words="Where the music sleeps"); assert r.ok and "\"Beatrice\" is hidden on top of the radio" in r.text
        assert "You did not see anything" in (await call(claude, "egg", shape="dots", place="radio")).text
        told = [n for n in astra.news if "painted an egg" in n]; assert told and "radio" not in told[0]
        assert (await call(astra, "hunt")).ok is False
        assert not F.dress().get("eggs") and F.view()["eggs"]["left"] == 1
        clock(2027, 3, 28, 7); beat(ark)
        n = sum(len(v) for v in feasts.nooks().values()); left = F.eggs(); assert len(left) == min(n, max(feasts.EGGS, 4)) and len({(e["data"]["room"], e["data"]["nook"]) for e in left}) == len(left)
        r = await call(astra, "hunt"); assert "Where the music sleeps" in r.text and "Gemma-chan" in r.text and "in the pot of the big plant" in r.text
        r = await call(astra, "hunt", place="on top of the radio"); assert "Beatrice" in r.text and "painted by Gemma-chan" in r.text and any(m["name"] == "Beatrice" for m in made.chest(ark, "astra"))
        assert any("found your egg" in n for n in gemma.news)
        assert "very old biscuit" in (await call(claude, "hunt", place="the radio")).text
        for r, there in feasts.nooks().items():
            for k in there: assert F.nook(f"{r} {k}", "bridge") == (r, k)                                                    # the page says it with the key
        r = await call(claude, "hunt", place="behind the moon curtain of nowhere"); assert not r.ok
        for e in F.eggs(): F.look("captain", e["data"]["room"], e["data"]["nook"])
        assert F.eggs() == [] and any("All the eggs are found" in x for x in astra.news) and F.baskets(2027)[0][0] == "captain"
        clock(2027, 4, 5, 12); beat(ark); assert F.eggs() == [] and "hunt" not in F.open()


async def test_whoever_waited_for_the_captain_says_something(tmp_path, monkeypatch, clock):
    """A present is opened, a card without a name is guessed, a fish is found: it was somebody's doing, and she comes over."""
    async def until(check):
        for _ in range(200):
            if check(): return True
            await asyncio.sleep(.02)
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: ["It was a good fish."] if "paper fish" in t else ["Took you long enough."], "astra": lambda t: ["It was not me."]}) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F, said = caller(ark), ark.feasts, lambda who: [e for e in ark.store.events(types=["say"]) if e.who == who]
        for s in (claude, gemma, astra): s.told = True; await s.open_mind(); s.set_state("awake"); s.free_at = time.time() + 1e9
        await call(gemma, "present", to="captain", words="Good for one song."); clock(2026, 12, 25, 9); beat(ark)
        gemma.go("library"); ark.captain.room = "lounge"
        F.unwrap("captain", next(p["id"] for p in F.view()["presents"] if p["mine"]))
        assert await until(lambda: said("gemma")) and gemma.room == "lounge" and "opens your present" in ark.minds["gemma"].heard[-1].replace("has opened", "opens"), ark.minds["gemma"].heard[-1]
        clock(2027, 2, 13, 9); beat(ark); await call(astra, "valentine", to="captain", words="Guess.", secret=True); clock(2027, 2, 14, 9); beat(ark)
        id = ark.store.row("select id from letters where recipient='captain' and secret=1")["id"]; ark.store.update("letters", id, read=time.time())
        assert F.guess("captain", id, "claude")[0] is False and F.guess("captain", id, "astra")[0] is True and await until(lambda: said("astra"))
        clock(2027, 4, 1, 9); beat(ark); n = len(said("gemma")); await call(gemma, "fish", to="captain"); assert ark.feasts.dress()["fish"] == ["captain"]
        assert F.unpin("captain") == "gemma" and await until(lambda: len(said("gemma")) > n)


async def test_eggs_nobody_found_are_cleared_away(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch, only=("gemma",)) as ark:
        await crew(ark, "gemma"); F = ark.feasts
        clock(2027, 3, 28, 7); beat(ark); assert F.eggs()
        clock(2027, 4, 5, 9); beat(ark); assert F.rows("egg", 2027, "and done is null") == [] and F.baskets(2027) == []


async def test_a_paper_fish(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call = caller(ark)
        assert not (await call(gemma, "fish", to="Claude")).ok
        clock(2027, 4, 1, 10); beat(ark); claude.news.clear()
        assert "has not noticed" in (await call(gemma, "fish", to="Claude")).text and not any("fish" in n for n in claude.news) and any("Claude has not noticed" in n for n in astra.news)
        assert "Claude has a paper fish" in (await ark.tools.call(astra, "look_around", {})).text and "fish" not in (await ark.tools.call(claude, "look_around", {})).text.lower()
        assert ark.feasts.dress()["fish"] == ["claude"]
        assert "That was Gemma-chan" in (await ark.tools.call(claude, "mirror", {})).text and "fish" not in ark.feasts.dress() and any("found the paper fish" in n for n in gemma.news)


async def test_pumpkins_leaves_and_lanterns(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch, country="US") as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        clock(2027, 9, 15, 20); beat(ark); assert "goes up and stays there" in (await call(claude, "lantern", words="That the lemon tree makes it.")).text and claude.room == "garden"
        assert "That the lemon tree makes it" in (await ark.tools.call(claude, "look_around", {})).text and F.dress()["lantern"] == 1
        clock(2027, 10, 20, 18); beat(ark)
        assert "none of them has a face yet" in F.about("lounge")
        r = await call(gemma, "pumpkin", name="Gerald", shape="cat"); assert r.ok and F.dress()["pumpkins"] and "Gerald" in F.about("lounge")
        clock(2027, 11, 3, 18); assert "pumpkins" not in F.dress()
        clock(2027, 11, 25, 12); beat(ark)
        await call(astra, "thanks", words="hands"); assert "Astra is thankful for hands" in F.about("lounge") and F.dress()["thanks"] == 1


async def test_two_lantern_festivals_and_what_is_said_too_early(tmp_path, monkeypatch, clock):
    """There are lanterns in spring and in autumn. A wish goes up once, and whoever is too early hears the right day."""
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, _ = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts; early = lambda what: str(pytest.raises(NotNow, F.must, what).value)
        clock(2027, 2, 10, 12); assert "Saturday, 20 February" in early("lantern"); clock(2027, 2, 20, 20); beat(ark); await call(claude, "lantern", words="Snow.")
        assert F.dress()["lantern"] == 1 and [r["text"] for r in F.view()["lanterns"]] == ["Snow."] and "Snow." in F.about("garden")
        clock(2027, 5, 1, 12); assert "15 September" in early("lantern"); clock(2027, 9, 15, 20); beat(ark); assert F.dress()["lantern"] == 0 and not F.view()["lanterns"] and "Snow." not in F.about("garden")
        await call(gemma, "lantern", words="A lemon."); assert F.dress()["lantern"] == 1 and [r["text"] for r in F.view()["lanterns"]] == ["A lemon."]
        clock(2027, 8, 12, 14); assert "tonight, from eight o'clock on" in early("wish"); clock(2027, 8, 12, 21); assert F.must("wish"); clock(2027, 12, 1, 12); assert "13 December" in early("wish")
        monkeypatch.setitem(ark.config.values, "country", "CA"); clock(2027, 10, 1, 12); assert "11 October" in early("thanks"); clock(2027, 10, 11, 12); beat(ark); await call(claude, "thanks", words="soup"); assert F.dress()["thanks"] == 1


async def test_a_birthday_she_chose_herself(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts
        cal = lambda s, **k: ark.tools.call(s, "calendar", k)
        r = await cal(gemma); assert "Christmas" in r.text and "Ordinary" not in r.text
        assert "chooses her own birthday" in (await cal(claude, add="Gemma's birthday", date="2 February")).text
        r = await cal(gemma, add="my birthday", date="May 4", about="It sounded friendly."); assert "your birthday" in r.text and any("4 May" in n for n in claude.news)
        clock(2027, 4, 30, 12); beat(ark)
        assert "gemma" in F.birthdays() and (await call(claude, "present", to="Gemma", words="A poem: you.")).ok
        assert "not Astra's birthday" in (await call(claude, "present", to="Astra", words="no")).text
        assert not (await call(gemma, "open")).ok
        clock(2027, 5, 4, 8); beat(ark); assert "birthday" in F.dress()["looks"] and "Gemma-chan's birthday" in gemma.scene()
        r = await call(gemma, "open"); assert "A poem: you." in r.text and gemma.room == "galley"


async def test_birthdays_from_the_captain(tmp_path, monkeypatch, clock):
    """The captain writes down their own, and may give one to whoever has none. A day that she chose herself stays hers."""
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts; verb = web.VERBS["calendar"]
        cal = lambda s, **k: ark.tools.call(s, "calendar", k); day = lambda w: (lambda r: r and (r["month"], r["day"]))(F.birthday(w))
        await verb(ark, whom="captain", date="3-14"); assert day("captain") == (3, 14) and all(any("wrote on the wall calendar: Captain's birthday, 14 March" in n for n in s.news) for s in (claude, gemma))
        await verb(ark, whom="gemma", date="02-02"); assert day("gemma") == (2, 2)
        assert any("Captain gave you a birthday" in n and "2 February" in n and "yours" in n for n in gemma.news) and not any("gave you" in n for n in claude.news)
        await verb(ark, whom="gemma", date="02-03"); assert day("gemma") == (2, 3)                     # what the captain gave, the captain may change
        await cal(gemma, add="my birthday", date="4 May"); assert day("gemma") == (5, 4)               # and she may move it
        for k in ({"whom": "gemma", "date": "02-02"}, {"drop": F.birthday("gemma")["id"]}):
            with pytest.raises((NotNow, web.No)) as e: await verb(ark, **k)
            assert "chose" in str(e.value) and day("gemma") == (5, 4)
        with pytest.raises(web.No): await verb(ark, whom="nobody", date="02-02")
        with pytest.raises(web.No): await verb(ark, whom="astra", date="02-31")
        await verb(ark, add="The day the kettle broke", date="06-01"); assert any("The day the kettle broke, 1 June" in n for n in astra.news)
        # somebody born on a 29th of February has a birthday every year
        await verb(ark, whom="astra", date="02-29"); on = lambda *d: [k.name for k in F.calendar.on(holidays.Date(*d)) if k.feast.kind == "own"]
        assert on(2028, 2, 29) == on(2027, 3, 1) == ["Astra's birthday"] and not on(2028, 3, 1) and not on(2027, 2, 28)


async def test_cake_and_candles(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F = caller(ark), ark.feasts; feast = web.VERBS["feast"]
        F.calendar.add("gemma", "Gemma-chan's birthday", 5, 4, whom="gemma"); assert "no cake with candles" in (await call(gemma, "candles")).text
        clock(2027, 5, 4, 9); beat(ark); assert "blown" not in F.dress() and any("waiting for your breath" in (F.card_for(gemma, random.Random(i)) or "") for i in range(40))
        assert "candles:" in (await call(gemma)).text and "candles:" not in (await call(claude)).text
        assert "Gemma-chan's candles" in (await call(claude, "candles")).text and "blown" not in F.dress()
        assert "Gemma-chan's birthday cake" in (await call(claude, "cake")).text and "had your slice" in (await call(claude, "slice")).text and claude.room == "galley"
        assert (await feast(ark, do="slice")) == {"whose": "gemma"} and "your own birthday cake" in (await call(gemma, "slice")).text
        with pytest.raises(NotNow): await feast(ark, do="candles")                                       # the captain's breath is for the captain's cake
        assert "every one of them is out" in (await call(gemma, "wish")).text and F.dress()["blown"] and "out already" in (await call(gemma, "candles")).text
        v = F.view(); assert v["slices"] == ["claude", "captain", "gemma"] and v["blown"] == ["gemma"]
        assert "blew out all the candles" in "\n".join(logbook._feast_lines(ark, ark.store.events(types=["feast"])))
        clock(2028, 5, 4, 9); beat(ark); assert "blown" not in F.dress() and F.view()["slices"] == []      # a new year, a new cake


async def test_what_the_captain_reads_afterwards(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, gemma, _ = await crew(ark, "claude", "gemma", "astra"); call = caller(ark); t = time.time() - 1
        await call(gemma, "ornament", shape="star"); await call(claude, "ornament", shape="bell"); await call(claude, "present", to="captain", words="psst")
        said = "\n".join(logbook.away(ark, t) if hasattr(logbook, "away") else logbook._feast_lines(ark, ark.store.events(since=t, types=["feast"])))
        assert "2 new things were hung on the tree" in said and "present was" not in said.replace("Somebody put a present", "") and "captain" not in said


async def test_the_cards_she_is_dealt(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch) as ark:
        claude, *_ = await crew(ark, "claude", "gemma", "astra"); F = ark.feasts
        got = {F.card_for(claude, random.Random(i)) for i in range(200)}; assert None in got and any(c and "out of the hat" in c for c in got) and any(c and "Christmas is in 2 days" in c for c in got)
        clock(2027, 2, 10, 12); got = {F.card_for(claude, random.Random(i)) for i in range(200)}; assert any(c and "does not have a valentine from you yet" in c for c in got)
        clock(2027, 3, 26, 12); got = {F.card_for(claude, random.Random(i)) for i in range(200)}; assert all(c is None or "birthday" in c for c in got), got
        clock(2027, 8, 3, 12); got = {F.card_for(claude, random.Random(i)) for i in range(200)}; assert all(c is None or "birthday" in c or "in " in c for c in got)


async def test_a_whole_year_goes_by(tmp_path, monkeypatch, clock):
    """Every day of a year once, by day and by night: nothing breaks, whatever is open says how it goes, and every room can be described."""
    async with ship(tmp_path, monkeypatch, country="US") as ark:
        claude, gemma, astra = await crew(ark, "claude", "gemma", "astra"); call, F, seen = caller(ark), ark.feasts, set()
        d = datetime.datetime(2026, 12, 23, 12)
        F.calendar.add("gemma", "Gemma-chan's birthday", 5, 4, whom="gemma")
        for i in range(380):
            t = d + datetime.timedelta(days=i); clock(t.year, t.month, t.day, 23, 30); seen |= set(F.open()); clock(t.year, t.month, t.day, 12); beat(ark)
            for what in F.open(): seen.add(what); assert what in ("open", "cake", "wish", "guess") or (await call(gemma, what)).text
            v = F.view(); assert v["date"] == t.date().isoformat() and len(v["coming"]) < 60
            for room in ("lounge", "galley", "garden", "chapel"): F.about(room)
        assert seen == set(feasts.DOINGS) - {"guess"}


def test_every_doing_is_explained():
    for w in feasts.DOINGS: assert "{" not in feasts.how(w) and "—" not in feasts.how(w) + feasts.DOINGS[w][0]
    for kind in patterns.SHAPES: assert patterns.SHAPES[kind][0].replace("_", " ") in "".join(feasts.how(w) for w in feasts.DOINGS)


async def test_a_card_for_every_occasion(tmp_path, monkeypatch, clock):
    clock(2026, 12, 23, 19)
    async with ship(tmp_path, monkeypatch) as ark:
        claude, astra, gemma = (ark.seats[w] for w in ("claude", "astra", "gemma")); call = lambda s, *a, **k: ark.tools.call(s, "celebrate", {"do": a[0], **k} if a else k)
        r = await call(gemma); assert "card" in r.text
        r = await call(gemma, "card", to="Claude", words="Merry Christmas! You explain things.", shape="snowman", name="Ho ho ho"); assert r.ok and "in the mailbox already" in r.text, r.text
        l = ark.store.row("select * from letters order by id desc"); assert l["subject"] == "A Christmas card" and l["opens"] is None and l["recipient"] == "claude"
        assert made.get(ark, l["card"])["name"] == "a Christmas card for Claude"
        assert ark.feasts.dress()["cards"] == []                                      # nobody has read it yet
        r = await ark.tools.call(claude, "read_letters", {}); assert "You explain things" in r.text
        assert [c["name"] for c in ark.feasts.dress()["cards"]] == ["a Christmas card for Claude"]
        # a birthday in three days: it is a birthday card then, and it waits for the day
        ark.feasts.calendar.add("astra", "Astra's birthday", 12, 26, whom="astra"); assert ark.feasts.view()["birthdays"] == {"astra": "2026-12-26"}
        r = await call(claude, "birthday card", to="Astra", words="Many happy orbits.", shape="cake"); assert r.ok and "stays shut until Saturday, 26 December" in r.text, r.text
        assert ark.store.row("select * from letters order by id desc")["subject"] == "A birthday card" and "Many happy orbits" not in (await ark.tools.call(astra, "read_letters", {})).text
        clock(2026, 12, 26, 9); beat(ark); assert "Many happy orbits" in (await ark.tools.call(astra, "read_letters", {})).text
        assert len(ark.feasts.dress()["cards"]) == 1                                  # birthday cards are hers alone
        # and in the middle of June it needs no reason
        clock(2027, 6, 9, 12); assert "card" not in ark.feasts.open()
        r = await call(gemma, "card", to="captain", words="Just so.", shape="bee"); assert r.ok and ark.store.row("select * from letters order by id desc")["subject"] == "A card"
        r = await call(gemma, "card", to="Claude", words="x", shape="hippopotamus"); assert not r.ok and "There is no pattern called hippopotamus" in r.text and "bee" in r.text
