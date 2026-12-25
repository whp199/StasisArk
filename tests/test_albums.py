"""The box of photographs, the albums, and who may look at what."""

import json
import time

import pytest

from aboard import ship
from stasisark import albums, logbook, mirror, web
from stasisark.harness import Image
from stasisark.tools import Oops
from test_self import awake, call


def glass(ark):
    seen = []
    async def develop(a, ticket, size): seen.append((json.loads(json.dumps(a.scenes[ticket])), size)); return Image(b"\xff\xd8\xff jpeg", "image/jpeg")
    ark.look_glass = develop; return seen


async def crew(ark, *who):
    await awake(ark, *(who or ("claude", "gemma", "astra")))
    return [ark.seats[w] for w in who or ("claude", "gemma", "astra")]


async def test_a_photograph_is_looked_at_again(tmp_path, monkeypatch):
    """Its number is enough to find it again, with the caption and the picture, also after a nap."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); seen = glass(ark)
        r = await call(ark, c, "photo", caption="The first evening"); assert r.images and "`album` with number 1" in r.text
        r = await call(ark, a, "album", number=1)
        assert r.images and seen[-1][0]["room"] == "lounge" and "taken by Claude in the lounge" in r.text and "\"The first evening\"" in r.text and "you" in r.text.split("In it:")[1]
        for i in range(8): await call(ark, g, "photo", caption=f"number {i + 2}, with a whale" if i == 3 else f"number {i + 2}")
        r = await call(ark, a, "album"); scene, size = seen[-1]
        assert scene["scene"] == "sheet" and [p["n"] for p in scene["prints"]] == [9, 8, 7, 6, 5, 4] and tuple(size) == mirror.SHEET[6] and "`page` 2" in r.text and "Nobody has made an album yet" in r.text
        assert [p["n"] for p in (await call(ark, a, "album", page=2)) and seen[-1][0]["prints"]] == [3, 2, 1] and "only 2 pages" in (await call(ark, a, "album", page=3)).text
        await call(ark, a, "album", about="the whale"); assert [p["n"] for p in seen[-1][0]["prints"]] == [5]
        await call(ark, a, "album", about="Claude evening"); assert [p["n"] for p in seen[-1][0]["prints"]] == [1]
        assert "No photograph has to do with that" in (await call(ark, a, "album", about="penguins")).text
        r = await call(ark, a, "album", number=99); assert not r.ok and r.text == "There is no photograph 99. The newest is 9."
        ark.look_glass = None; r = await call(ark, a, "album", number=1); assert r.ok and not r.images and "The first evening" in r.text          # no darkroom: she still has the words


async def test_what_she_may_look_for(tmp_path, monkeypatch):
    from stasisark.albums import time, words
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); ark.captain.name = "Ada"; t = words.local(None); a.go("garden"); g.go("cabin:gemma"); c.go("bridge"); ark.captain.room = "garden"
        await call(ark, a, "photo", caption="A merry one \u2603"); await call(ark, g, "photo", caption="curtains"); await call(ark, c, "photo", caption="stars"); ark.store.update("photos", 3, ts=time.time() - 86400)
        found = lambda who, about: sorted(p["id"] for p in albums.box(ark, who, about=about))
        for about, n in (("me", [2]), ("my cabin", [2]), ("the captain", [1]), ("Ada", [1]), ("today", [1, 2]), ("yesterday", [3]), (time.strftime("%Y-%m-%d", t), [1, 2]), (time.strftime("%A", t), [1, 2]), (f"{t.tm_mday}th {time.strftime('%B', t)}", [1, 2, 3][:3 if t.tm_mday == 3 else 2]), ("\u2603", [1]), ("\u2602", [])): assert found("gemma", about) == n, about
        assert found("astra", "me") == [1] and found("astra", "curtains") == []
        ark.look_glass = None; assert "darkroom is out of order" in (await call(ark, a, "album")).text and "shows one of them large" not in (await call(ark, a, "album")).text and "darkroom is out of order" in (await call(ark, a, "album", number=1)).text


async def test_photographs_of_a_day(tmp_path, monkeypatch):
    """A day is a day: not the hour, and not every day with that figure in it."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); noon = time.mktime((2025, 12, 2, 12, 0, 0, 0, 0, -1)); now = time.time()
        for i, ts in enumerate((noon, noon + 21 * 86400, noon + 22 * 86400 + 11 * 3600, now - 86400, now)): await call(ark, c, "photo", caption="tea"); ark.store.update("photos", i + 1, ts=ts)          # the 2nd, the 23rd, the 24th at 23:00, yesterday, now
        found = lambda about: [p["id"] for p in albums.box(ark, "gemma", about=about)]
        assert found("2 December 2025") == [1] and found("23 December 2025") == [2] and found("Dec 24 2025") == [3] and found("today") == [5] and found("tea, yesterday") == [4]


async def test_everybody_has_the_camera_everywhere(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); g.file.mind.options["tools"] = "room"
        for room in ("garden", "chapel", "library", "workshop", "bridge", "gallery", "cabin:gemma", "cabin:claude"):
            g.go(room); assert {"photo", "album", "make_album"} <= {t.name for t in ark.tools.for_seat(g)} and (await call(ark, g, "photo", caption=room)).ok, room
        assert len(albums.box(ark, "gemma")) == 8


async def test_the_cabin_of_somebody_who_has_left(tmp_path, monkeypatch):
    """Her cabin is not in the ship any more, and still in the photograph. Without her in the plan it was drawn as the lounge."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); seen = glass(ark); c.go("cabin:claude"); a.go("cabin:claude"); await call(ark, a, "photo", caption="us two"); await call(ark, a, "photo", caption="again"); a.go("lounge"); monkeypatch.delitem(ark.seats, "claude")
        assert (await call(ark, a, "album", number=1)).images and seen[-1][0]["room"] == "cabin:claude" and "claude" in seen[-1][0]["crew"]


async def test_pictures_of_a_cabin_are_for_those_who_were_there(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark)
        c.go("cabin:gemma"); g.go("cabin:gemma"); await call(ark, c, "photo", caption="Gemma's new curtains")                     # 1: Claude took it, Gemma lives there and is in it
        a.go("lounge"); r = await call(ark, a, "album", number=1); assert not r.ok and "for those who were there" in r.text and "Gemma" not in r.text and "curtains" not in r.text
        assert "empty" in (await call(ark, a, "album")).text and "empty" in (await call(ark, a, "album", about="curtains")).text or "No photograph" in (await call(ark, a, "album", about="curtains")).text
        assert albums.may_see(ark, "captain", albums.photo(ark, "captain", 1)) and (await call(ark, c, "album", number=1)).ok and (await call(ark, g, "album", number=1)).ok
        # Claude can keep it for herself and for Gemma, but only Gemma shows it to everybody
        r = await call(ark, c, "make_album", title="Curtains", photos=["1"]); assert not r.ok and "only Gemma-chan can put it where others see it" in r.text and not ark.store.rows("select * from albums")
        assert (await call(ark, c, "make_album", title="Curtains", photos=["1"], for_whom=["me"])).ok and (await call(ark, c, "make_album", title="Our curtains", photos=["1"], for_whom=["Gemma"])).ok
        assert not (await call(ark, a, "album", number=1)).ok and "Curtains" not in (await call(ark, a, "album")).text
        r = await call(ark, c, "make_album", title="Curtains", for_whom=["everybody"]); assert not r.ok and albums.album(ark, "claude", "Curtains")["open"] == ""
        c.go("lounge"); r = await call(ark, c, "album", number=1, show="Look at these!"); assert not r.ok and not ark.store.rows("select * from shares")
        assert (await call(ark, g, "make_album", title="My cabin", photos=["1: mine!"])).ok
        r = await call(ark, a, "album", number=1); assert r.ok and "In \"My cabin\"" in r.text and "Our curtains" not in r.text                     # Astra learns of the album for everybody and of no other
        await call(ark, g, "make_album", title="My cabin", take_out=["1"]); assert not (await call(ark, a, "album", number=1)).ok


async def test_what_was_glued_in_for_a_few_stays_with_them(tmp_path, monkeypatch):
    """Gemma put a picture of her cabin into an album that Claude and she have together. Claude cannot open it for everybody because of that."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); g.go("cabin:gemma"); await call(ark, g, "photo", caption="pyjamas")
        await call(ark, c, "make_album", title="Us two", for_whom=["Gemma"], together=True); assert (await call(ark, g, "make_album", title="us two", photos=["1"])).ok
        r = await call(ark, c, "make_album", title="Us two", for_whom=["everybody"]); assert not r.ok and "Photograph 1 was taken in" in r.text
        assert not albums.may_see(ark, "astra", albums.photo(ark, "captain", 1))
        assert (await call(ark, c, "make_album", title="Us two", for_whom=["everybody"], take_out=["1"])).ok and albums.album(ark, "astra", "Us two")["open"] == "all"


async def test_a_helper_does_not_read_her_album(tmp_path, monkeypatch):
    from stasisark.tools.help import _on_screen
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); args = dict(title="A surprise for Claude", photos=["99: she will love this"], for_whom=["Astra"]); r = await call(ark, g, "make_album", **args); assert not r.ok
        assert not _on_screen(g, {"name": "make_album", "args": args, "text": r.text, "ok": False}, True)


async def test_an_album(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); seen = glass(ark)
        for i in range(8): await call(ark, c, "photo", caption=f"no {i + 1}")
        r = await call(ark, c, "make_album", title="Our first Christmas", photos=["3: the moons", "1", "2: hello, all of you"], about="How it began.")
        assert r.ok and r.images and "album 1, for everybody, with 3 pictures: 3 \"the moons\", 1, 2 \"hello, all of you\"" in r.text and [p["n"] for p in seen[-1][0]["prints"]] == [3, 1, 2] and seen[-1][0]["title"] == "Our first Christmas"
        assert any("Claude has made a photo album for everybody" in n for n in a.news) and not any("photo album" in n for n in c.news)
        r = await call(ark, a, "album", title="our first"); assert "How it began." in r.text and "Written underneath: \"the moons\"" in r.text
        page = lambda: [(g["n"], g["words"]) for g in albums.album(ark, "claude", "1")["pages"]]
        await call(ark, c, "make_album", title="our first christmas", photos=["1: new words"]); assert page() == [(3, "the moons"), (1, "new words"), (2, "hello, all of you")]
        await call(ark, c, "make_album", title="Our first Christmas", photos=["1", "2", "3"]); assert [n for n, _ in page()] == [1, 2, 3] and page()[0][1] == "new words"
        await call(ark, c, "make_album", title="Our first Christmas", photos=["5", "4"], take_out=["2"]); assert [n for n, _ in page()] == [1, 3, 5, 4]
        await call(ark, c, "make_album", title="Our first Christmas", photos=["1:"]); assert page()[0] == (1, "")
        r = await call(ark, c, "make_album", title="Our first Christmas", photos=["6", "77"]); assert not r.ok and "no photograph 77" in r.text and len(page()) == 4          # all of it or nothing
        r = await call(ark, g, "make_album", title="Our first Christmas", photos=["6"]); assert not r.ok and "nobody else glues" in r.text
        r = await call(ark, c, "make_album", title="Our first Christmas", new_title="Christmas 2026", together=True); assert r.ok and albums.album(ark, "gemma", "Christmas 2026")["id"] == 1
        c.news.clear(); assert (await call(ark, g, "make_album", title="Christmas 2026", photos=["6: mine"])).ok and any("glued one picture into your album" in n for n in c.news)
        for bad in (dict(new_title="Mine now"), dict(take_out=["1"]), dict(photos=["1: scribble"]), dict(for_whom=["me"]), dict(throw_away=True)): assert not (await call(ark, g, "make_album", title="Christmas 2026", **bad)).ok, bad
        assert (await call(ark, g, "make_album", title="Christmas 2026", photos=["6: better"])).ok and page()[-1] == (6, "better") and (await call(ark, g, "make_album", title="Christmas 2026", take_out=["6"])).ok
        assert (await call(ark, c, "make_album", title="Christmas 2026", throw_away=True)).ok and len(albums.box(ark, "gemma")) == 8 and not albums.shelf(ark, "claude")
        assert "no album called" in (await call(ark, g, "album", title="Christmas 2026")).text and not (await call(ark, g, "make_album", title="")).ok


async def test_what_she_glued_in_she_can_take_out_again(tmp_path, monkeypatch):
    """Also when nobody else glues into that album any more: it is a picture of her own cabin."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); g.go("cabin:gemma"); await call(ark, g, "photo", caption="pyjamas"); await call(ark, c, "photo", caption="tea")
        await call(ark, c, "make_album", title="Ours", photos=["2"], for_whom=["Gemma", "Astra"], together=True); await call(ark, g, "make_album", title="Ours", photos=["1"]); await call(ark, c, "make_album", title="Ours", together=False)
        for bad in (dict(take_out=["2"]), dict(take_out=["1"], photos=["1: x"]), dict(take_out=["1"], new_title="Mine"), dict(photos=["1: x"])): assert not (await call(ark, g, "make_album", title="Ours", **bad)).ok and [p["n"] for p in albums.shelf(ark, "claude")[0]["pages"]] == [2, 1], bad
        assert (await call(ark, g, "make_album", title="Ours", take_out=["1"])).ok and [p["n"] for p in albums.shelf(ark, "claude")[0]["pages"]] == [2] and not (await call(ark, a, "album", number=1)).ok


async def test_whom_an_album_is_for(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); await call(ark, c, "photo", caption="x"); told = lambda who: [n for n in ark.seats[who].news if "album" in n]
        last = ark.store.last_id(); await call(ark, c, "make_album", title="Secret plans", photos=["1"], for_whom=["me"])
        assert ark.store.last_id() == last and not told("gemma") and not told("astra") and not albums.shelf(ark, "captain") and "only for you" in (await call(ark, c, "album")).text
        await call(ark, c, "make_album", title="For Gemma", photos=["1"], for_whom=["Gemma-chan"]); assert ark.store.last_id() == last and "for you and Claude" in told("gemma")[0] and not told("astra")
        await call(ark, a, "make_album", title="For the captain", photos=["1"], for_whom=["the captain"]); e = ark.store.last_events(1)[0]; assert e.type == "album" and e.data["action"] == "made" and [x["title"] for x in albums.shelf(ark, "captain")] == ["For the captain"] and not any("For the captain" in n for n in told("gemma"))
        heard = []; ark.bus.listen(lambda e: heard.append(e.data["action"]) if e.type == "album" else None); await call(ark, a, "make_album", title="For the captain", for_whom=["me"]); await call(ark, a, "make_album", title="Mine", for_whom=["me"])
        assert heard == ["gone"] and not albums.shelf(ark, "captain"), "it leaves the captain's shelf as well, and a new one that is not for the captain makes no sound"
        assert "Nobody aboard is called Bob" in (await call(ark, a, "make_album", title="X", for_whom=["Bob"])).text and not albums.named(ark, "astra", "X")
        r = await call(ark, g, "make_album", title="Secret plans"); assert r.ok and "nobody else" not in r.text, "she does not learn that Claude has one of that name"


async def test_a_small_mind_makes_an_album(tmp_path, monkeypatch):
    """What is half understood is asked back, and what she only filled in changes nothing."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); mine = lambda t: albums.album(ark, "gemma", t)
        for i in range(5): await call(ark, g, "photo", caption=f"no {i + 1}")
        for w in (["everybody, but not the captain"], ["everyone", "except Claude"], "all of us, but not Claude"): r = await call(ark, g, "make_album", title="Surprise", photos=["1"], for_whom=w); assert not r.ok and "Nobody aboard is called" in r.text and not albums.shelf(ark, "captain"), w
        assert (await call(ark, g, "make_album", title="Us", for_whom=["Claude", "everybody"])).ok and mine("Us")["open"] == "all"
        long = "Christmas Eve aboard the Ark: everyone's faces when the tree came up out of the cargo hold"
        for title in (long, "\"Christmas\"", "When Claude said \"cheese\"", "The \"cat\""):          # "say the same title again"
            await call(ark, g, "make_album", title=title, photos=["1"], for_whom=["me"]); n = len(albums.shelf(ark, "gemma")); r = await call(ark, g, "make_album", title=title, photos=["2: only for me"])
            assert r.ok and len(albums.shelf(ark, "gemma")) == n and mine(title)["open"] == "" and [p["n"] for p in mine(title)["pages"]] == [1, 2] and (await call(ark, g, "album", title=title)).ok, title
        assert mine("when claude")["title"] == "When Claude said \"cheese\"" and mine("christmas\"")["title"] == "Christmas"
        await call(ark, g, "make_album", title="Kept", photos=["1: she said \"cheese\"", "2: \"all of it\"", "3: mine"], about="How it began", together=True); page = lambda: [(p["n"], p["words"]) for p in mine("Kept")["pages"]]; was = page()
        assert was == [(1, "she said \"cheese\""), (2, "all of it"), (3, "mine")]
        r = await call(ark, g, "make_album", title="Kept", photos=["3 and 4", "2 5"]); assert page() == [*was, (4, ""), (5, "")] and not (await call(ark, g, "make_album", title="Kept", photos=["1-3"])).ok
        await call(ark, g, "make_album", title="Kept", take_out=["4 and 5"]); assert page() == was
        r = await call(ark, c, "make_album", title="Kept", photos=["4"], about="", for_whom=[], together=False, take_out=[], new_title="", throw_away=False); assert r.ok and "\"How it began\"" in r.text and "You can all glue" in r.text and page() == [*was, (4, "")]


async def test_a_picture_is_laid_on_the_table_only_if_she_says_so(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); g.go("cabin:gemma"); await call(ark, g, "photo", caption="my curtains"); files = ark.computers["gemma"].files
        for no in ("", False, "none"): r = await call(ark, g, "album", number=1, title="", page=1, about="", show=no, save_as=no, throw_away=False); assert r.ok and r.images and g.room == "cabin:gemma" and not files and not ark.store.rows("select * from shares"), no
        assert (await call(ark, g, "album", number=1, show=True)).ok and ark.store.rows("select * from shares")[0]["comment"] == ""


async def test_the_table(tmp_path, monkeypatch):
    """Somebody holds up an old photograph, and whoever is there looks at it with her."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); (ark.paths.cache / "seen").mkdir(parents=True, exist_ok=True); await call(ark, c, "photo", caption="the hats")
        for s in (c, g, a): s.go("lounge")
        r = await call(ark, a, "album", number=1, show="Do you remember?"); e = ark.store.last_events(5, ["share"])[-1]; n = e.data["id"]
        assert r.ok and "lies on the table" in r.text and e.who == "astra" and e.data["comment"] == "Do you remember?" and e.data["title"] == "Photograph 1: the hats" and e.data["image"].startswith("/seen/")
        said = ark.finds.words(ark.finds.get(n)); assert "From outside the ship" not in said and "taken by Claude in the lounge" in said
        f = ark.paths.cache / "seen" / e.data["image"].rpartition("/")[2]; assert f.read_bytes().startswith(b"\xff\xd8")
        gone = []; ark.bus.listen(lambda e: gone.append(e.data) if e.type == "photo" else None)
        assert not (await call(ark, g, "album", number=1, throw_away=True)).ok and (await call(ark, c, "album", number=1, throw_away=True)).ok and gone == [{"id": 1, "action": "gone", "table": [n]}]
        assert not f.exists() and ark.finds.get(n) is None and not ark.store.rows("select * from shares") and "the hats" not in json.dumps(ark.store.rows("select * from events where type in ('photo','share')"))
        r = await call(ark, g, "album", number=1); assert not r.ok and "thrown away" in r.text
        await call(ark, c, "photo", caption="again"); assert albums.box(ark, "gemma")[0]["id"] == 2


async def test_a_picture_of_a_cabin_on_a_table(tmp_path, monkeypatch):
    """Claude shows Gemma what she took in Gemma's cabin. It does not wander on from there, neither with `share` nor before the eyes of whoever comes in later."""
    from types import SimpleNamespace
    from stasisark import web
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); table = lambda: ark.store.rows("select * from shares"); c.go("cabin:gemma"); g.go("cabin:gemma"); await call(ark, c, "photo", caption="Gemma's pyjamas"); c.go("cabin:claude"); g.go("cabin:claude"); a.go("lounge")
        assert (await call(ark, c, "album", number=1, show="Look")).ok and (await call(ark, g, "open_item", number=1)).ok; await ark.floor.present(ark.store.last_events(1, ["share"])[0]); was = table()
        r = await call(ark, c, "share", what="1"); assert not r.ok and "only Gemma-chan can put it" in r.text and c.room == "cabin:claude" and table() == was
        ark.captain.room = "lounge"
        with pytest.raises(Oops): await web.VERBS["share"](ark, number=1)
        assert table() == was and not (await call(ark, a, "open_item", number=1)).ok; a.go("cabin:claude"); assert not (await call(ark, a, "open_item", number=1)).ok
        heard, sc = [], ark.floor.scene("cabin:claude")
        async def take(turn): heard.append(turn.text); return SimpleNamespace(reason="end", said="", error="")
        for s in (a, g): monkeypatch.setattr(s, "take", take); await ark.floor.speak(s, sc, "cabin:claude")
        assert "pyjamas" not in heard[0] and "pyjamas" in heard[1]
        a.go("lounge"); ark.doors.shut["cabin:claude"] = {"sign": "", "since": 0, "in": []}; g.go("lounge"); r = await call(ark, c, "album", number=1, show="Look, everybody"); assert not r.ok and c.room == "cabin:claude" and "cabin:claude" in ark.doors.shut          # nothing is changed: not where she is, and not her door
        g.go("cabin:gemma"); assert (await call(ark, g, "album", number=1, show="My own")).ok and g.room == "lounge" and (await call(ark, a, "open_item", number=1)).ok


async def test_what_happens_while_the_darkroom_works(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); (ark.paths.cache / "seen").mkdir(parents=True, exist_ok=True); then = []
        async def slow(ark, ticket, size): [f() for f in then]; return Image(b"\xff\xd8\xff", "image/jpeg")
        ark.look_glass = slow; c.go("cabin:gemma"); g.go("cabin:gemma"); await call(ark, c, "photo", caption="pyjamas"); c.go("cabin:claude"); g.go("cabin:claude"); a.news.clear()
        then[:] = [lambda: a.go("cabin:claude")]; r = await call(ark, c, "album", number=1, show="Only for you"); assert not r.ok and not ark.store.rows("select * from shares") and not any("pyjamas" in n for n in a.news)
        for s in (c, g, a): s.go("lounge")
        then[:] = []; await call(ark, c, "photo", caption="zebra nose"); then[:] = [lambda: ark.store.row("select 1 from photos where id=2 and gone is null") and albums.throw_away(ark, "claude", 2)]
        r = await call(ark, g, "album", number=2, show="haha"); assert not r.ok and "thrown away" in r.text and not ark.store.rows("select * from shares") and not ark.store.rows("select * from items")
        then[:] = []; await call(ark, c, "photo", caption="zebra"); await call(ark, c, "photo", caption="the same"); await call(ark, g, "album", number=3, show="zebra!"); await call(ark, g, "album", number=4, show="again"); image = json.loads(ark.store.rows("select data from items")[1]["data"])["image"]
        await ark.floor.present(ark.store.last_events(2, ["share"])[0]); assert (await call(ark, c, "album", number=3, throw_away=True)).ok and (await call(ark, a, "open_item", number=2)).images and (ark.paths.cache / "seen" / image.rpartition("/")[2]).exists()          # two that are alike have one file
        assert not ark.store.rows("select * from lines where text like '%zebra%'") and ark.finds.get(1) is None
        await call(ark, c, "album", number=4, throw_away=True); await call(ark, c, "photo", caption="new"); await call(ark, g, "album", number=5, show="new"); assert ark.finds.get(3) and not ark.finds.get(1) and not ark.finds.get(2), "a number on the table is not given again"
        ark.look_glass = None; await call(ark, c, "photo", caption="in the dark"); await call(ark, g, "album", number=6, show="hm"); await ark.finds.open(4); ark.look_glass = slow; await call(ark, g, "album", number=6, show="now"); assert (await call(ark, a, "open_item", number=4)).images


async def test_a_picture_for_her_own_computer(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); await call(ark, c, "photo", caption="x"); files = ark.computers["astra"].files
        for said, at in (("~/pictures/tree.jpg", "~/pictures/tree.jpg"), ("~/tree", "~/tree.jpg"), ("~/tree.png", "~/tree.jpg"), ("~/pictures/", "~/pictures/photo-1.jpg"), ("a.JPEG", "a.JPEG")):
            files.clear(); r = await call(ark, a, "album", number=1, save_as=said); assert r.ok and list(files) == [at] and at in r.text and files[at].startswith(b"\xff\xd8")


async def test_what_the_captain_and_a_sleeper_hear(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); since = ark.store.last_events(1)[0].ts
        c.go("cabin:claude"); await call(ark, c, "photo", caption="only my shelf"); c.go("lounge"); await call(ark, c, "photo", caption="tea"); await call(ark, c, "make_album", title="Tea", photos=["2"]); await call(ark, c, "make_album", title="Not yet", for_whom=["me"])
        news = logbook.for_her(ark, g, since); assert "In the photo album: a new photograph by Claude, number 2, \"tea\"; \"Tea\", an album by Claude. (album)" in news and "shelf" not in news and "Not yet" not in news
        away = logbook.while_away(ark, since); assert {"kind": "album", "id": 1, "title": "Tea", "who": "claude"} in away["cards"] and "Claude made a photo album, \"Tea\"." in away["days"][-1]["line"] and "Not yet" not in json.dumps(away)
        assert albums.missed(ark, c, since) is None


async def test_an_album_that_is_not_for_the_captain_any_more(tmp_path, monkeypatch):
    """Made for everybody by mistake and put right a minute later: then the window, the day and the logbook know nothing of it."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); since, heard = ark.store.last_events(1)[0].ts, []; emit = ark.bus.emit; monkeypatch.setattr(ark.bus, "emit", lambda type, *x, **k: (heard.append(k) if type == "album" else None, emit(type, *x, **k))[1])
        await call(ark, c, "make_album", title="For the captain's birthday"); assert "birthday" in json.dumps(logbook.while_away(ark, since))
        await call(ark, c, "make_album", title="For the captain's birthday", for_whom=["Gemma"]); assert heard[-1] == {"live": True, "id": 1, "action": "gone"} and "birthday" not in json.dumps([logbook.while_away(ark, since), [e.data for e in ark.store.last_events(99)]])
        await call(ark, a, "make_album", title="Silly"); await call(ark, a, "make_album", title="Silly", new_title="Lovely"); assert "\"Lovely\"" in (line := logbook.while_away(ark, since)["days"][-1]["line"]) and "Silly" not in line
        await call(ark, a, "make_album", title="Lovely", throw_away=True); assert heard[-1]["action"] == "gone" and "Lovely" not in json.dumps([logbook.while_away(ark, since), [e.data for e in ark.store.last_events(99)]])
        n = len(heard); await call(ark, a, "make_album", title="Mine", for_whom=["me"]); await call(ark, a, "make_album", title="Mine", throw_away=True); assert len(heard) == n


async def test_a_sleeper_hears_of_what_was_opened_for_her(tmp_path, monkeypatch):
    """A surprise that was made in secret, and is opened for her in the night."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); await call(ark, c, "photo", caption="x"); await call(ark, c, "photo", caption="y"); await call(ark, c, "make_album", title="For Astra", photos=["1"], for_whom=["me"]); await call(ark, a, "make_album", title="Hers", together=True); a.news.clear()
        ark.store.update("albums", 1, ts=5); ark.store.update("albums", 2, ts=5); a.slept = 10; a.set_state("asleep")
        await call(ark, c, "make_album", title="For Astra", for_whom=["Astra"]); await call(ark, g, "make_album", title="Hers", photos=["2"]); assert "\"For Astra\"" in a.news[0] and "into your album \"Hers\"" in a.news[1] and len(a.news) == 2
        await call(ark, c, "make_album", title="New"); assert len(a.news) == 2 and "\"New\", an album by Claude" in logbook.for_her(ark, a, 10)


async def test_odd_words(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); await call(ark, c, "photo", caption="x")
        for bad in ("soon", "-1", "", "9" * 40): assert not (await call(ark, c, "make_album", title="T", photos=[bad])).ok or bad == "", bad
        r = await call(ark, c, "make_album", title="A \"quoted\"\nname", photos="1: one, and two"); assert r.ok and albums.shelf(ark, "claude")[0]["title"] == "A \"quoted\" name" and albums.shelf(ark, "claude")[0]["pages"][0]["words"] == "one, and two"
        assert (await call(ark, c, "make_album", title="1", about="x" * 9000)).ok and len(albums.shelf(ark, "claude")[0]["about"]) == albums.ABOUT
        with pytest.raises(Oops): albums.change(ark, "claude", albums.shelf(ark, "claude")[0], take_out=[7])
        assert not (await call(ark, c, "album", show="hm")).ok and not (await call(ark, c, "album", throw_away=True)).ok
        albums.items(["11" + " " * 200_000 + "x"])          # quickly


async def test_what_is_photographed_behind_a_shut_door(tmp_path, monkeypatch):
    """What is in there stays in there. The captain hears of it when whoever lives there hands it round."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); c.go("cabin:gemma"); g.go("cabin:gemma"); a.go("lounge")
        await call(ark, g, "door", do="shut"); assert g.cabin in ark.doors.shut and c.room == g.cabin          # whoever is in there stays
        r = await call(ark, g, "photo", caption="a dress for tonight"); assert r.ok and "nobody outside gets to see it, the captain neither" in r.text and "up to you" in r.text
        r = await call(ark, c, "photo", caption="she looks lovely in that dress"); assert r.ok and "up to Gemma-chan" in r.text          # a guest has a camera as well
        sees = lambda who: [p["id"] for p in albums.box(ark, who)]; assert (sees("gemma"), sees("claude"), sees("astra"), sees("captain")) == ([2, 1], [2, 1], [], [])
        assert web.state(ark)["photos"] == [] and await web.VERBS["older"](ark, "photos", 99) == [] and await web.VERBS["older"](ark, "photos", 99, "dress") == []
        for verb in ("album", "about_photo"):
            with pytest.raises(Oops): await web.VERBS[verb](ark, id=1)
        for ev in ark.store.last_events(9, ["photo"]): assert ev.data["behind"] and ark.doors.told(ev) is None
        assert "dress" not in json.dumps([logbook.while_away(ark, 0), logbook.days(ark)]) and not sum(d["photos"] or 0 for d in logbook.days(ark))
        await call(ark, g, "door", do="open"); assert g.cabin not in ark.doors.shut and sees("captain") == [] and web.state(ark)["photos"] == []          # an open door does not change what was done behind it
        r = await call(ark, c, "make_album", title="Us", photos=["1"]); assert not r.ok and "only Gemma-chan" in r.text
        c.go("lounge"); assert not (await call(ark, c, "album", number=2, show="look")).ok and not ark.store.rows("select * from shares")
        assert (await call(ark, g, "make_album", title="Us", photos=["1"])).ok and sees("captain") == [1] == sees("astra") and (await web.VERBS["about_photo"](ark, id=1))["in"][0]["title"] == "Us"
        assert "door is shut" not in (await call(ark, g, "photo", caption="with the door open")).text and sees("captain") == [3, 1] and sees("astra") == [1]


async def test_the_captain_behind_a_shut_door(tmp_path, monkeypatch):
    """Whoever is in there has it. In the captain's own cabin that is the captain in any case."""
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark); g.go(g.cabin); await call(ark, g, "door", do="shut"); await call(ark, g, "door", do="let_in", who="the captain"); await web.go(ark, g.cabin)
        sees = lambda who: [p["id"] for p in albums.box(ark, who)]
        await call(ark, g, "photo", caption="tea for two"); assert sees("captain") == sees("gemma") == [1] and not sees("claude")
        await web.go(ark, "cabin:captain"); await call(ark, g, "photo", caption="and now I tidy up"); assert sees("captain") == [1] and sees("gemma") == [2, 1]
        c.go("cabin:captain"); await web.door(ark, shut=True); r = await call(ark, c, "photo", caption="the captain's desk"); assert r.ok and "nobody outside" not in r.text and sees("captain") == [3, 1] and sees("claude") == [3] and sees("gemma") == [2, 1]


async def test_what_does_not_fit_or_changes_nothing_is_said(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        c, g, a = await crew(ark); glass(ark)
        r = await call(ark, g, "photo", caption="x" * 201); assert "room for 200 letters under a photograph, so the end" in r.text; assert "room for" not in (await call(ark, g, "photo", caption="x" * 200)).text
        await call(ark, g, "photo", caption=""); r = await call(ark, g, "make_album", title="T" * 90, photos=["1: " + "w" * 500, "2", "3"], about="a" * 1501); assert r.ok, r.text
        assert "80 letters on the cover, 400 letters under a picture and 1500 letters on the first page" in r.text
        a1 = albums.shelf(ark, "gemma")[0]; assert (len(a1["title"]), len(a1["pages"][0]["words"]), len(a1["about"])) == (80, 400, 1500)
        r = await call(ark, g, "make_album", title="1", photos=["3", "1"]); assert "nothing is changed. To put the pictures in another order, name all of them." in r.text and [p["n"] for p in albums.shelf(ark, "gemma")[0]["pages"]] == [1, 2, 3]
        r = await call(ark, g, "make_album", title="1", photos='["3", "1: first light", "2"]'); assert "nothing is changed" not in r.text and "room for" not in r.text and [(p["n"], p["words"][:5]) for p in albums.shelf(ark, "gemma")[0]["pages"]] == [(3, ""), (1, "first"), (2, "")]
