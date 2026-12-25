"""The cinema, with films made here: the brightness of a picture tells which second it is from."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from aboard import ship
from stasisark import cinema, web
from stasisark.cinema import Cinema, lines
from stasisark.feeds import Closed, FeedError, Feeds, archive, youtube
from stasisark.feeds.pictures import look
from stasisark.feeds.run import Ran
from test_feeds import offline, saved, yt  # noqa: F401  (yt is a fixture)

YT = "https://www.youtube.com/watch?v=blvm-NcYuoA"
live = pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="asks real sites; set ARK_LIVE=1")


def ffmpeg(*args, feed: bytes | None = None) -> bytes: return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], input=feed, capture_output=True, check=True).stdout


@pytest.fixture(scope="session")
def sheets(tmp_path_factory) -> list[bytes]:
    """YouTube's preview sheets for a film of 144 s: still n is from second 2n and has brightness 16 + 2n. The last sheet is smaller."""
    d = tmp_path_factory.mktemp("sheets")
    shade = "nullsrc=s=320x180:r=1:d=74,geq=lum='16+2*N':cb=128:cr=128"
    ffmpeg("-f", "lavfi", "-i", shade, "-vf", "trim=end_frame=72,tile=3x3", "-c:v", "libwebp", "-start_number", 0, d / "%d.webp")
    ffmpeg("-f", "lavfi", "-i", shade, "-vf", "trim=start_frame=72,tile=2x1", "-c:v", "libwebp", "-start_number", 8, d / "%d.webp")
    return [(d / f"{i}.webp").read_bytes() for i in range(9)]


@pytest.fixture(scope="session")
def reel(tmp_path_factory) -> bytes:
    """A film of 200 s in one file: at second t its brightness is 16 + t. Its table of contents is at the very end, so nothing less than all of it will do."""
    f = tmp_path_factory.mktemp("reel") / "film.mov"
    ffmpeg("-f", "lavfi", "-i", "nullsrc=s=96x54:r=4:d=200,geq=lum='16+T':cb=128:cr=128", "-f", "lavfi", "-i", "anoisesrc=r=12000:d=200", "-c:v", "libx264", "-preset", "ultrafast", "-qp", 8, "-g", 40, "-c:a", "pcm_s16le", f)
    assert (film := f.read_bytes()).rindex(b"moov") > 4 << 20
    return film


def shades(picture: bytes, stills: int) -> list[float]:
    """The brightness (16 to 235) of every still in a contact picture, top to bottom."""
    raw = ffmpeg("-f", "jpeg_pipe", "-i", "pipe:0", "-vf", f"scale=1:{stills}:flags=area", "-pix_fmt", "yuvj420p", "-f", "rawvideo", "pipe:1", feed=picture)      # not "gray": that stretches the range a second time
    return [16 + y * 219 / 255 for y in raw[:stills]]


@pytest.fixture
async def screen(ark):
    ark.feeds = Feeds(ark)
    ark.live = []
    ark.bus.listen(lambda ev: ark.live.append(ev.data) if ev.type == "cinema" else None)
    c = ark.cinema = Cinema(ark)
    yield c
    await c.end()
    await ark.feeds.close()


async def ready(c: Cinema) -> dict:
    async with asyncio.timeout(20):
        while not c.now["ready"]: await asyncio.sleep(.01)
    return c.now


async def until(true) -> None:
    async with asyncio.timeout(20):
        while not true(): await asyncio.sleep(.01)


def told(ark) -> list[tuple]: return [(e.who, e.data["action"], e.data.get("t")) for e in ark.store.events(types=["watch"])]


def on_youtube(ark, sheets, *more):
    return offline(ark.feeds, *more, ("oembed", "yt_oembed.json"), ("fmt=json3", "yt_captions.json"), *((f"/M{i}.jpg", s) for i, s in enumerate(sheets)))


async def test_a_film_from_youtube(ark, screen, yt, sheets):  # noqa: F811
    s = on_youtube(ark, sheets)
    ark.seats["gemma"].room = "cinema"
    now = await screen.invite(YT + "&t=12", "claude")
    assert (now["id"], now["item"].title, now["by"], now["audience"], now["at"], now["playing"]) == ("youtube:blvm-NcYuoA", "NASA: Best of 2026", "claude", ["gemma"], 12, False)
    assert now["perceived"] == "You get captions and stills that are still on their way." and screen.moment(0, 9).captions == "(The captions are not here yet.)"      # it does not wait for them
    now = await ready(screen)
    assert now["perceived"] == "You get captions and a still every 2 seconds, no sound." and now["seconds"] == 144 and ark.live[-1]["ready"] and ark.live[-1]["perceived"] == now["perceived"]
    m = screen.moment(3, 63)
    assert m.times == [12, 32, 52]
    picture, = m.frames
    assert picture.mime == "image/jpeg" and look(picture.data)[1:] == (320, 540) and shades(picture.data, 3) == pytest.approx([16 + t for t in m.times], abs=1.5)
    assert m.note == "The picture shows 0:12, 0:32 and 0:52, from top to bottom." and m.captions.startswith("[0:04] Four ... Three ... Two ... One ...") and "\n[0:1" in m.captions
    end = screen.moment(130, 900)
    assert end.t1 == 144 and end.times[-1] == 142 and max(end.times) <= 144                                # the empty corner of the last sheet is not part of the film
    assert screen.moment(20, 20.5).times == [20] and screen.moment(20, 20.5).note == "The picture is from 0:20." and len(s.asked) == 11
    assert told(ark) == [("claude", "invite", None)] and all(e.room == "cinema" for e in ark.store.events(types=["watch"]))


async def test_the_clock(ark, screen, yt, sheets, monkeypatch):  # noqa: F811
    on_youtube(ark, sheets)
    await screen.tick(5, True)                                                                              # a page that has not heard the film is over
    assert screen.now is None and ark.live == []
    await screen.invite(YT, "captain"); await ready(screen)
    ticking = lambda *ticks: [(screen.tick(t, p)) for t, p in ticks]
    for tick in ticking((0, False), (12, True), (13, True), (14.5, True), (15, False), (15, False), (15, True), (90, True), (91, False), (20, False), (20, True)): await tick
    assert told(ark) == [("captain", "invite", None), ("captain", "start", 12), ("captain", "pause", 15), ("captain", "play", 15), ("captain", "seek", 90), ("captain", "pause", 91), ("captain", "seek", 20), ("captain", "play", 20)]
    assert screen.now["t"] == 20 and screen.now["playing"] and ark.live[-1]["t"] == 20 and ark.live[-1]["playing"] and not ark.store.events(types=["cinema"])
    monkeypatch.setattr(cinema, "GONE", .3); await asyncio.sleep(.35)
    assert screen.now["playing"] is False                                                                   # the window was closed without a word
    await screen.tick(21, True)
    assert told(ark)[-1] == ("captain", "play", 21) and screen.now["playing"]
    ark.captain.aboard = False
    await screen.end(); await screen.end()
    assert told(ark)[-1] == (None, "end", 21) and len(told(ark)) == 10 and screen.now is None and screen.moment(0, 5).frames == [] and not list(screen.folder.iterdir())


def film(**changed) -> Ran: return Ran(0, json.dumps(json.loads(saved("yt_film.json")) | changed).encode(), "")


@pytest.mark.parametrize("answer, perceived, said", [
    (film(subtitles={}), "You get captions made by a machine, with mistakes in them, and a still every 2 seconds, no sound.", "[0:01] RS-25 engines lit."),
    (film(subtitles={}, automatic_captions={}), "You get a still every 2 seconds, no captions, no sound.", "(There are no captions, so what is said does not reach you.)"),
    (film(formats=[]), "You get captions, no pictures, no sound.", "[0:01] [Derrol Nail]"),
    (film(formats=[], subtitles={}, automatic_captions={}, live_status="is_live", duration=None), "You get only its title: no captions, no pictures, no sound.", "(There are no captions"),
    (Ran(1, b"", "ERROR: Sign in to confirm you’re not a bot."), "You get only its title: no captions, no pictures, no sound. YouTube wants to see a person before it tells the ship more. The film can still play in the captain's window.", "(There are no captions")])
async def test_it_says_what_is_missing(ark, screen, yt, sheets, answer, perceived, said):  # noqa: F811
    on_youtube(ark, sheets, ("kind=asr", "yt_captions_machine.json"))
    yt["answer"] = answer
    await screen.invite(YT, "captain")
    assert (await ready(screen))["perceived"] == perceived
    m = screen.moment(0, 9)
    assert m.captions.startswith(said) and bool(m.frames) == ("still every" in perceived)


async def test_one_missing_thing_does_not_spoil_the_rest(ark, screen, yt, sheets):  # noqa: F811
    offline(ark.feeds, ("oembed", "yt_oembed.json"), ("fmt=json3", FeedError("www.youtube.com is asking us to slow down.", 429)), ("/M0.jpg", sheets[0]), ("/M1.jpg", FeedError("gone", 404)))
    await screen.invite(YT, "captain")
    assert (await ready(screen))["has"] == "a still every 2 seconds, no captions, no sound"
    assert screen.moment(0, 16).times and (m := screen.moment(60, 90)).times == [] and m.frames == [] and m.note == "There is no still from this part."


async def test_when_the_owner_says_no(ark, screen, yt, sheets):  # noqa: F811
    on_youtube(ark, sheets)
    await screen.invite(YT, "captain")
    assert screen.now["why"] == "" and "embed" not in screen.now["item"].extra
    screen.stuck(150)                                                                                       # only the player really knows
    assert screen.now["why"] == "Its owner does not let it play outside YouTube." and screen.now["item"].extra["embed"] is False and ark.live[-1]["embed"] is False
    yt["answer"] = film(playable_in_embed=False); ark.feeds.net._kept.clear()
    await screen.invite(YT, "captain")
    assert (await ready(screen))["why"] == "Its owner does not let it play outside YouTube." and screen.now["has"].startswith("captions and a still")       # the crew can follow it all the same
    offline(ark.feeds, ("oembed", Closed("no", 401))); ark.feeds.net._kept.clear()
    assert (await screen.invite(YT, "captain"))["why"]


def titles(c: Cinema) -> list[str]: return [x["title"] for x in c.later]


async def reels(ark, monkeypatch):
    """Films that need no network: "https://films.example/3" is film 3, ten seconds long. Number 9 has been lost."""
    async def resolve(url):
        n, _, t = url.rsplit("/", 1)[1].partition("?t=")
        if n not in ark.known: await asyncio.sleep(ark.slow.get(n, 0))              # once it has been found, the ship remembers it
        if n == "9" and ark.lost: raise FeedError("It has been taken down.")
        ark.known.add(n); return SimpleNamespace(source="page", id=n, url=f"https://films.example/{n}", title=f"Film {n}", video=url, by="", extra={"seconds": 10.0, **({"at": int(t)} if t else {})})
    async def nothing(self, f): f.ready = True
    ark.lost, ark.slow, ark.known = False, {}, set()
    monkeypatch.setattr(ark.feeds, "resolve", resolve); monkeypatch.setattr(Cinema, "_prepare", nothing)
    return lambda n: f"https://films.example/{n}"


async def test_a_programme_for_the_evening(ark, screen, monkeypatch):
    """Three girls choose at the same moment, and nobody's film is pushed off the projector."""
    film = await reels(ark, monkeypatch); monkeypatch.setattr(cinema, "LIGHTS", .05); monkeypatch.setattr(cinema, "DARK", .1)
    asked = await asyncio.gather(screen.plan(film(1), "astra"), screen.plan(film(2), "claude"), screen.plan(film(3), "neon"))
    assert [(i.title, before) for i, before in asked] == [("Film 1", 0), ("Film 2", 1), ("Film 3", 2)] and screen.now["by"] == "astra" and titles(screen) == ["Film 2", "Film 3"]
    for again in (1, 2):
        with pytest.raises(cinema.Already, match="chosen by Astra" if again == 1 else "chosen by Claude"): await screen.plan(film(again), "gemma")
    assert screen.bill("neon") == '"Film 1" is on in the cinema (chosen by Astra). After it: "Film 2" (Claude); "Film 3" (you).'
    await screen.tick(0, True); await screen.tick(9.7, False)                                               # it has run out
    assert screen.now["over"] and ark.live[-1]["over"]
    await until(lambda: (screen.now or {}).get("by") == "claude")                                           # and the next goes on by itself
    assert titles(screen) == ["Film 3"] and not screen.now["over"] and not screen.now["playing"]
    await screen.tick(0, True); await screen.tick(4, False, over=True); await screen.tick(2, True); await asyncio.sleep(.12)       # once more, from the middle
    assert screen.now["by"] == "claude" and not screen.now["over"]
    await screen.end()                                                                                      # the captain has seen enough of it
    assert screen.now["by"] == "neon" and titles(screen) == []
    await screen.tick(0, True); await screen.tick(10, False); await until(lambda: screen.now is None)       # the last one: the screen goes dark
    assert [t[:2] for t in told(ark) if t[1] not in ("play", "pause", "seek")] == [("astra", "invite"), ("claude", "plan"), ("neon", "plan"), ("captain", "start"), (None, "over"), (None, "end"), ("claude", "invite"), ("captain", "start"),
        (None, "over"), ("captain", "end"), ("neon", "invite"), ("captain", "start"), (None, "over"), (None, "end")]


async def test_the_captain_chooses_something_else(ark, screen, monkeypatch):
    film = await reels(ark, monkeypatch)
    await screen.plan(film(1), "astra"); await screen.invite(film(2), "captain", aside=True)
    assert screen.now["by"] == "captain" and [(x["title"], x["by"]) for x in screen.later] == [("Film 1", "astra")]        # hers has not begun, so it waits
    await screen.plan(film(9), "claude"); await screen.plan(film(4), "neon"); ark.lost = True
    assert screen.drop(0, "captain") == "Film 1" and titles(screen) == ["Film 9", "Film 4"]
    await screen.plan(film(5), "neon"); assert await screen.never_mind("neon") == "Film 5" and titles(screen) == ["Film 9", "Film 4"] and await screen.never_mind("gemma") == ""
    await screen.tick(1, True); await screen.close()
    assert screen.now is None and titles(screen) == ["Film 9", "Film 4"]                                    # the ship goes to sleep, and what was promised is still there tomorrow
    assert screen.bill() == 'On the programme in the cinema: "Film 9" (Claude); "Film 4" (Neon).'
    ark.bus.emit("captain", "captain", "garden", action="move", to="garden"); await asyncio.sleep(.02); assert screen.now is None
    ark.bus.emit("captain", "captain", "cinema", action="move", to="cinema"); await until(lambda: screen.now)      # the captain comes in, and it goes on
    assert screen.now["item"].title == "Film 4" and titles(screen) == []
    await screen.plan(film(6), "claude"); assert await screen.never_mind("neon") == "Film 4" and screen.now["by"] == "claude"        # hers stood on the projector, and nobody had begun to watch it
    await screen.close(); assert titles(screen) == ["Film 6"]; await screen.next()                          # even what stood on the projector, if nobody had begun it
    await screen.tick(1, True); assert await screen.never_mind("claude") == "" and screen.now["by"] == "claude"
    assert "\"Film 9\" cannot be shown now: It has been taken down." in [e.data["text"] for e in ark.store.events(types=["ship"])]


def waits(c: Cinema) -> list[tuple]: return [(x["title"], x["by"], x.get("at")) for x in c.later]


class Evening:
    """The screen as somebody in the cinema has it, with films that need no network."""

    def __init__(self, ark, screen: Cinema, film): self.ark, self.screen, self.film = ark, screen, film

    @property
    def on(self): return self.screen.film.item.title.removeprefix("Film ") if self.screen.film else None

    @property
    def later(self) -> list[str]: return [f"{x['title'].removeprefix('Film ')} {x['by']}{'@' + str(x['at']) if 'at' in x else ''}{' aside' if x.get('aside') else ''}" for x in self.screen.later]

    @property
    def last(self) -> list[tuple]: return [(e.who, e.data["action"], e.data["title"].removeprefix("Film "), e.data.get("later", False)) for e in self.ark.store.events(types=["watch"])]

    async def mine(self, n): await self.screen.invite(self.film(n), "captain", aside=True)

    async def seen(self, t: float, old: bool = False, seconds: float = 600):
        """It ran up to `t` and stands there. `old`: it was put on more than a minute ago."""
        self.screen.film.seconds = seconds; await self.screen.tick(0, True); await self.screen.tick(t, False)
        if old: self.screen.film.put -= cinema.SLIP


@pytest.fixture
async def evening(ark, screen, monkeypatch):
    yield Evening(ark, screen, await reels(ark, monkeypatch))
    screen._keep([])                                                               # nobody has to look these up when the screen goes dark


async def test_what_was_on_is_not_lost(evening, screen):
    """25 December 2026: Qwen's film stood paused at eight seconds, and the captain had another one."""
    e = evening; await screen.plan(e.film(1), "qwen"); await screen.plan(e.film(2), "qwen"); await e.seen(8.4)
    await e.mine(3); assert e.on == "3" and screen.now["by"] == "captain" and e.later == ["1 qwen@8 aside", "2 qwen"] and e.last[-2:] == [("captain", "end", "1", True), ("captain", "invite", "3", False)]
    await e.seen(61, old=True); await e.mine(4); assert e.later == ["3 captain@61 aside", "1 qwen@8 aside", "2 qwen"]
    await e.seen(20, old=True); await e.mine(5); assert e.later[0] == "4 captain@20 aside", "wound back, but that was no slip"
    await screen.next(2, "captain"); assert e.on == "1" and screen.now["at"] == 8 and screen.now["by"] == "qwen" and e.later == ["4 captain@20 aside", "3 captain@61 aside", "2 qwen"], "hers goes on from where it was"
    await screen.next(2, "captain"); assert e.on == "2" and e.later[0] == "1 qwen@8 aside", "nobody has begun it again, and its place is kept"
    for t, seconds, kept in ((575, 600, False), (575, 0, True), (5, 20, True), (15, 20, False)): await screen.invite(e.film(6), "qwen"); await e.seen(t, seconds=seconds); await e.mine(7); assert e.last[-2][3] is kept, f"{t} of {seconds} seconds"
    await screen.invite(e.film(6), "qwen"); await screen.tick(0, True); await screen.tick(3, False, over=True); had = e.later; await e.mine(7); assert e.later == had and e.last[-2] == (None, "end", "6", False), "what is over is over"


async def test_the_captains_wrong_film_does_not_come_back(evening, screen):
    """The first one, or one that was planned and put on now: gone within a minute, it was a slip. Not so one that came up by itself."""
    e = evening; await e.mine("3?t=300"); await e.seen(302); await e.mine(4); assert e.later == [] and e.last[-2] == ("captain", "end", "3", False), "it ran for two seconds, wherever its clock stands"
    await screen.plan(e.film(5), "captain"); await screen.next(0, "captain"); assert e.on == "5" and e.later == []; await e.seen(3); await e.mine(6); assert e.later == [], "put on now, and it was the wrong one"
    await screen.plan(e.film(7), "captain"); await screen.end(); assert e.on == "7"; await e.seen(3); await e.mine(8); assert e.later == ["7 captain@3 aside"], "it had been promised, and came by itself"
    await screen.next(0, "captain"); assert e.on == "7"; await e.seen(5); await e.mine(9); assert e.later == ["7 captain@5 aside"], "nor one that had been running before"


async def test_the_link_of_a_film_that_was_laid_aside(evening, screen):
    """It goes on from its place, whichever way the captain asks for it, unless the link has a time of its own."""
    e = evening
    for link, at in ((1, 402), ("1?t=90", 90)): await screen.invite(e.film(1), "qwen"); await e.seen(402); await e.mine(2); assert e.later == ["1 qwen@402 aside"]; await e.mine(link); assert (e.on, screen.now["at"], screen.now["by"], e.later) == ("1", at, "captain", [])
    await e.seen(95); await e.mine(3); assert e.later == ["1 captain@95 aside"], "and it is no slip, even now"


async def test_there_is_room_for_a_promise(evening, screen):
    """What the captain lays aside takes no place from a girl, and if it gets too much, it goes first."""
    e = evening; full = "The programme is full"
    for n in range(1, 9): await screen.plan(e.film(n), "qwen")
    for n in range(20, 24): await e.mine(n); await e.seen(70, old=True)
    assert len(e.later) == 11; await screen.plan(e.film(9), "gemma"); assert e.later[-1] == "9 gemma"
    with pytest.raises(FeedError, match=full): await screen.plan(e.film(10), "gemma")
    await screen.plan(e.film(11), "captain"); assert e.later[-1] == "11 captain", "there is still room for the captain's own"
    for n in range(24, 34): await e.mine(n); await e.seen(70, old=True)
    assert len(e.later) == 2 * cinema.MOST and [x for x in e.later if "aside" not in x] == [*(f"{n} qwen" for n in range(2, 9)), "9 gemma", "11 captain"] and "1 qwen aside" in e.later and e.later[0] == "32 captain@70 aside"
    with pytest.raises(FeedError, match=full): await screen.plan(e.film(12), "captain")
    await e.mine(34); had = e.later; await screen.close(); assert len(had) == 16 and e.later[0] == "34 captain" and [x for x in had if "captain@" not in x] == [x for x in e.later[1:] if "captain@" not in x], "and nothing promised is gone tomorrow"


async def test_whoever_is_faster_is_on(evening, screen, ark, monkeypatch):
    """To find a film takes a moment. What comes by itself meanwhile pushes nothing off that somebody has put on."""
    e = evening; monkeypatch.setattr(cinema, "LIGHTS", .01); monkeypatch.setattr(cinema, "DARK", .01); promised = lambda: [x for x in e.later if "claude" in x]
    async def promise(n):
        while screen.film: await screen.end()
        await screen.plan(e.film("q"), "qwen"); await screen.tick(0, True); await screen.plan(e.film(n), "claude"); ark.slow[str(n)] = .06; ark.known.discard(str(n)); assert promised() == [f"{n} claude"]
    await promise(1); going = asyncio.create_task(screen.end()); await asyncio.sleep(.02); assert screen.film is None and promised() == ["1 claude"], "it is on the programme until it is on the screen"
    await e.mine(2); await e.seen(3); await going; assert e.on == "2" and promised() == ["1 claude"] and e.last[-1][:3] == ("captain", "pause", "2")
    await promise(3); await screen.tick(5, False, over=True); await asyncio.sleep(.03); await screen.tick(2, True); await asyncio.sleep(.06); assert e.on == "q" and promised() == ["3 claude"], "wound back while the next one was being found"
    await promise(9); ark.lost = True; await screen.tick(5, False, over=True); await asyncio.sleep(.03); await e.mine(4); await asyncio.sleep(.06); assert e.on == "4" and promised() == [], "the next one is gone, and the lights leave the captain's alone"
    ark.lost = False; await promise(5); going = asyncio.create_task(screen.end()); await asyncio.sleep(.02); assert await screen.never_mind("claude") == "Film 5"; await going; assert e.on is None and promised() == [], "taken back in that very moment"
    await promise(6); going = asyncio.create_task(screen.end()); await asyncio.sleep(.02); going.cancel(); await screen.close(); assert promised() == ["6 claude"], "the ship goes to sleep in that very moment"


async def test_while_the_film_before_is_put_away(evening, screen, monkeypatch):
    """That takes a moment, and the new one is on already. A girl is polite even then, and if the ship goes to sleep, the film is there tomorrow."""
    e = evening; await screen.invite(e.film(1), "captain"); await screen.tick(3, False, over=True); real = asyncio.to_thread
    async def slowly(work, *a, **k): await asyncio.sleep(.03); return await real(work, *a, **k)
    monkeypatch.setattr(cinema.asyncio, "to_thread", slowly); mine = asyncio.create_task(e.mine(2)); await asyncio.sleep(.01); assert e.on == "2" and not mine.done()
    with pytest.raises(cinema.Already): await screen.plan(e.film(2), "gemma")
    item, before = await screen.plan(e.film(3), "gemma"); await mine; assert e.on == "2" and before == 1 and e.later == ["3 gemma"]
    mine = asyncio.create_task(e.mine(4)); await asyncio.sleep(.01); mine.cancel(); await screen.close(); assert e.on is None and e.later == ["4 captain", "3 gemma"]


async def test_an_older_click_takes_nothing_away(evening, screen, ark):
    """The captain says "now", nothing seems to happen, and the captain says it of another one. The first still comes, but the second was no slip."""
    e = evening; await screen.plan(e.film(1), "qwen"); await e.seen(8); await screen.plan(e.film(2), "claude"); await screen.plan(e.film(3), "captain"); ark.slow["2"] = .05; ark.known.discard("2")
    first = asyncio.create_task(screen.next(0, "captain")); await asyncio.sleep(.01); await screen.next(1, "captain"); assert e.on == "3"; await e.seen(2); await first
    assert e.on == "2" and e.later == ["3 captain@2 aside", "1 qwen@8 aside"]
    ark.slow["4"] = .05; first = asyncio.create_task(screen.wish(e.film(4))); await asyncio.sleep(.01); await screen.wish(e.film(5)); await e.seen(2); await first; assert e.on == "4" and e.later[0] == "5 captain@2 aside"


async def test_what_is_gone_is_said_once(evening, screen, ark):
    """Two look for the same film, and it has been taken down. And if it is crossed off meanwhile, nobody has to know."""
    e = evening; said = lambda: sum("cannot be shown now" in x.data["text"] for x in ark.store.events(types=["ship"]))
    for cross, times in ((False, 1), (True, 1)):
        ark.lost = False; await screen.plan(e.film(1), "qwen"); await screen.plan(e.film(9), "claude"); ark.lost = True; ark.slow["9"] = .05; ark.known.discard("9"); both = []
        for _ in range(2): both.append(asyncio.create_task(screen.end())); await asyncio.sleep(.01)
        if cross: screen.drop(0, "captain")
        await asyncio.gather(*both); assert e.on is None and e.later == [] and said() == times


async def test_nothing_is_on_after_all(tmp_path, monkeypatch):
    """Gemma chooses a film while an older one is being looked for, and the captain crosses both off."""
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma")) as ark:
        ark.feeds = Feeds(ark); c = ark.cinema = Cinema(ark); film = await reels(ark, monkeypatch); c._keep([{"url": film(1), "title": "Film 1", "by": "claude"}]); ark.slow["1"] = .1
        for s in ark.seats.values(): s.free_at = time.time() + 1e6
        try:
            asked = asyncio.create_task(ark.tools.call(ark.seats["gemma"], "watch_film", {"what": film(2)})); await until(lambda: len(c.later) == 2)
            for _ in range(2): c.drop(0, "captain")
            assert (await asked).text.startswith('"Film 2" has been taken off the programme again meanwhile.') and c.now is None
        finally: c._keep([]); await c.close(); await ark.feeds.close()


async def test_two_links_and_one_is_slow(evening, screen, ark):
    """An old film at the archive takes a while, and the captain pastes another one: both are kept, and what runs, runs."""
    e = evening
    for slow, quick, on, waits in ((1, 2, "2", "1"), (3, 4, "4", "3")):
        ark.slow[str(slow)] = .05; asked = asyncio.create_task(screen.wish(e.film(slow))); await asyncio.sleep(.01); assert await screen.wish(e.film(quick)) == ""; await screen.tick(1, True); assert await asked == f"Film {waits}" and e.on == on and e.later == [f"{waits} captain"]
        await screen.end(); await screen.end(); assert e.later == [] and e.on is None


async def test_two_links_in_the_very_same_moment(evening, screen):
    """Both have been found, and neither is on yet."""
    e = evening; await screen.plan(e.film(1), "qwen"); await e.seen(8)
    assert sorted(await asyncio.gather(screen.wish(e.film(2)), screen.wish(e.film(3)))) == ["", "Film 3"] and e.on == "2" and e.later == ["1 qwen@8 aside", "3 captain"]
    await screen.end(); going = asyncio.create_task(screen.wish(e.film(4))); await asyncio.sleep(0); await screen.close(); await going; await screen.close(); assert "4 captain" in e.later and "1 qwen@8" in " ".join(e.later), "and the ship goes to sleep"


async def test_what_counts_as_running(evening, screen):
    """Only then does the captain's link have to wait."""
    e = evening; await screen.plan(e.film(1), "gemma"); assert await screen.wish(e.film(2)) == "" and e.on == "2" and e.later == ["1 gemma aside"], "hers is on, and nobody has pressed play"
    assert await screen.wish(e.film(3)) == "Film 3" and e.on == "2", "the captain's own has only just been put on, and begins by itself"
    await screen.tick(1, True); await screen.tick(2, False); assert await screen.wish(e.film(4)) == "" and e.on == "4", "it has begun, and stands"
    screen.stuck(150); assert await screen.wish(e.film(5)) == "" and e.on == "5", "its owner says no"
    screen.film.put -= cinema.LOADS; assert await screen.wish(e.film(6)) == "" and e.on == "6", "it never began"
    await screen.tick(1, True); assert await screen.wish(e.film(7)) == "Film 7" and await screen.wish(e.film(7)) == "Film 7" and e.on == "6"
    with pytest.raises(cinema.Already, match="is on the projector already, chosen by you"): await screen.wish(e.film(6))


async def test_the_same_film_again(evening, screen):
    """A link pasted twice changes nothing, unless the film has run out or its player never got it."""
    e = evening; await screen.plan(e.film(1), "qwen"); await e.seen(4); f, n = screen.film, len(e.last)
    await e.mine(1); assert screen.film is f and f.t == 4 and f.by == "qwen" and len(e.last) == n and e.later == []
    screen.stuck(5); await e.mine(1); assert screen.film is f, "it goes on in the captain's own browser, and so does its clock"
    await screen.tick(4, False, over=True); await e.mine(1); assert screen.film is not f and screen.now["by"] == "captain" and not screen.film.begun
    f = screen.film; screen.stuck(0); await e.mine(1); assert screen.film is not f and not screen.film.why, "once more, for it may have been the network"
    for at in (0, 402):          # hers never got to her player either: once more, from its place, and not a second time afterwards
        await screen.invite(e.film(2), "qwen"); await e.seen(at) if at else None; await e.mine(3)
        await screen.next(0, "captain"); assert e.on == "2" and not screen.film.begun; screen.stuck(5); await e.mine(2); assert (e.on, screen.now["at"], e.later) == ("2", at, [])


async def test_a_film_in_one_file_that_goes_on_from_the_middle(ark, screen, monkeypatch):
    """Its first stills are the ones that will be on, and not those of the beginning."""
    cut = []
    async def noted(self, f, source, n): cut.append(n)
    async def run(*a, **k): return SimpleNamespace(out="600.0")
    async def get(*a, **k): return SimpleNamespace(data=b"\x1a\x45\xdf\xa3" + bytes(20))
    monkeypatch.setattr(Cinema, "_cut", noted); monkeypatch.setattr(cinema, "run", run); monkeypatch.setattr(screen.net, "get", get)
    f = cinema.Film("page:1", SimpleNamespace(source="page", video="https://films.example/1.webm", extra={"at": 300}), "captain", ark.paths.cache); ark.paths.cache.mkdir(parents=True, exist_ok=True)
    await screen._from_file(f); assert cut == [300 // cinema.EVERY]; f.t = 420.0; await screen._from_file(f); assert cut[1:] == [420 // cinema.EVERY]


async def test_only_its_own_player_tells_the_time(ark, screen, monkeypatch):
    """The captain's film was running when Qwen's went on again. Its last tick was still on the way, and so hers began, at two seconds, with nobody near the button."""
    film = await reels(ark, monkeypatch); tick = lambda *a, **k: web.VERBS["tick"](SimpleNamespace(cinema=screen), *a, **k); await screen.invite(film(1), "captain"); old = screen.now["reel"]; await tick(t=2, playing=True, reel=old); assert screen.now["t"] == 2
    await screen.invite(film(2), "qwen"); f, reel = screen.film, screen.now["reel"]; assert reel != old and reel < 2 ** 53, "a page can hold it"
    await tick(t=3, playing=True, reel=old); await web.VERBS["stuck"](SimpleNamespace(cinema=screen), code=150, reel=old); assert (f.t, f.begun, f.why, f.item.extra.get("embed", True)) == (0, False, "", True)
    await tick(t=5, playing=True, reel=reel); assert f.begun and f.t == 5; await tick(t=6, playing=True); assert f.t == 6, "a page from before that says no number"
    await web.VERBS["stuck"](SimpleNamespace(cinema=screen), code=150, reel=reel); assert f.why and f.item.extra["embed"] is False


async def test_the_captain_pastes_a_link(tmp_path, monkeypatch):
    """On the screen at once. Only a film that is running is not interrupted, and then the page can still say: now."""
    async with ship(tmp_path, monkeypatch, only=("claude", "gemma")) as ark:
        ark.feeds = Feeds(ark); c = ark.cinema = Cinema(ark); film = await reels(ark, monkeypatch); watch = lambda *a, **k: web.VERBS["watch"](ark, *a, **k); g = ark.seats["gemma"]
        for s in ark.seats.values(): s.free_at = time.time() + 1e6          # nobody has a moment of her own, in which she might read the real news
        try:
            g.go("cinema"); g.set_state("awake"); await c.plan(film(1), "gemma"); c.film.seconds = 600; await c.tick(0, True); await c.tick(8, False); g.catch_up()
            now = await watch("invite", url=film(2)); assert now["title"] == "Film 2" and "planned" not in now and ark.captain.room == "cinema" and waits(c) == [("Film 1", "gemma", 8)]
            heard = g.catch_up(); assert 'lays "Film 1" aside for now. It goes on after the next one.' in heard and 'suggests watching "Film 2". It is on the projector.' in heard and "ends" not in heard
            c.film.seconds = 600; await c.tick(0, True)
            for _ in range(2): now = await watch("invite", url=film(3)); assert now["title"] == "Film 2" and now["planned"] == "Film 3" and waits(c) == [("Film 1", "gemma", 8), ("Film 3", "captain", None)]       # asked again because nothing seemed to happen
            assert (await watch("invite", url=film(1)))["planned"] == "Film 1"
            with pytest.raises(web.No, match="is on the projector already"): await watch("invite", url=film(2))
            now = await watch("next", n=0, url=film(3)); assert now["title"] == "Film 3" and waits(c) == [("Film 1", "gemma", 8)], "the page was a little behind, and said which one it meant"
            now = await watch("invite", url=film(9)); assert now["planned"] == "Film 9"; ark.lost = True; ark.known.clear()
            with pytest.raises(FeedError, match="taken down"): await watch("next", n=1)
            assert waits(c) == [("Film 1", "gemma", 8), ("Film 9", "captain", None)] and c.now["item"].title == "Film 3", "wanted now, and no other for it"
            for do in ("next", "drop"):
                for wrong in ({"n": -1}, {"n": 9}, {"n": 0, "url": film(4)}):
                    with pytest.raises(web.No): await watch(do, **wrong)
            assert (await watch("drop", n=0, url=film(9)))["title"] == "Film 3" and waits(c) == [("Film 1", "gemma", 8)]
            with pytest.raises(web.No, match="cannot be shown: It has been taken down"): await watch("invite", url=film(9))
            assert (await watch("end"))["title"] == "Film 1" and await watch("end") is None
        finally: c._keep([]); await c.close(); await ark.feeds.close()


async def test_a_card_opens_when_its_site_says_no_more(tmp_path, monkeypatch):
    """YouTube wanted to see a person, and the card was one sentence, without the film and without a way to watch it."""
    async with ship(tmp_path, monkeypatch, only=("claude",)) as ark:
        async def no(item): raise Closed("YouTube wants to see a person.")
        ark.feeds.expand = no; await ark.finds.share("captain", "lounge", n := ark.finds.number(youtube._item("blvm-NcYuoA", "Launch", "NASA")))
        it = await web.VERBS["item"](ark, n); assert (it["title"], it["source"], it["less"]) == ("Launch", "youtube", "YouTube wants to see a person.")
        async def yes(item): return youtube._item(item.id, "Launch", "NASA", text="At last.")
        ark.feeds.expand = yes; it = await web.VERBS["item"](ark, n); assert it["text"] == "At last." and not it["less"]


async def test_a_film_in_one_file(ark, screen, reel, monkeypatch):
    """Stills are cut a little ahead of the clock, wherever it jumps, and no further."""
    monkeypatch.setattr(cinema, "LEAD", 20); monkeypatch.setattr(cinema, "STRETCH", 30)
    ran, real = [], cinema.run
    async def run(*args, **how): ran.append(args); return await real(*args, **how)
    monkeypatch.setattr(cinema, "run", run)
    offline(ark.feeds, ("films.example.org/reel.mp4", ("video/mp4", reel)))
    await screen.invite("https://films.example.org/reel.mp4", "gemma")
    now = await ready(screen)
    assert now["has"] == "a still every 5 seconds, no captions, no sound" and now["seconds"] == 200 and now["item"].video == "https://films.example.org/reel.mp4"
    there = lambda: sorted(int(p.stem) * 5 for p in screen.film.folder.glob("*.jpg"))
    await screen.tick(1, True); await asyncio.sleep(.1)
    assert there() == [0, 5, 10, 15, 20, 25]
    await screen.tick(14, True); await until(lambda: there()[-1] == 55)
    await screen.tick(120, True); await until(lambda: 145 in there()); await asyncio.sleep(.1)
    assert there()[12:] == [120, 125, 130, 135, 140, 145]                                                   # what was jumped over is not cut
    m = screen.moment(118, 145)
    assert m.times == [120, 130, 140] and shades(m.frames[0].data, 3) == pytest.approx([16 + t for t in m.times], abs=1.5) and look(m.frames[0].data)[1:] == (320, 540)
    await screen.tick(190, True); await until(lambda: 195 in there()); await asyncio.sleep(.1)
    asked = len(ran); await screen.tick(191, True); await asyncio.sleep(.1)
    assert len(ran) == asked                                                                                # the end is the end
    assert all("file" == a[a.index("-protocol_whitelist") + 1] and "https" not in " ".join(map(str, a)) for a in ran)              # ffmpeg itself never goes out for it


async def test_a_film_from_the_archive(ark, screen, monkeypatch):
    """Read where it lies; a transfer that breaks off is taken up again where it broke."""
    asked = []
    async def run(*a, **how):
        first, long = int(a[a.index("-start_number") + 1]), int(a[a.index("-t") + 1]) // 5
        asked.append((first, a))
        for n in range(first, first + (long if len(asked) > 1 else 7)): Path(str(a[-1]) % n).write_bytes(b"x")
        return Ran(0, b"", "")                                                                              # ffmpeg says all is well either way
    monkeypatch.setattr(cinema, "run", run)
    offline(ark.feeds, ("/metadata/DuckandC1951", "archive_film.json"), ("DuckandC1951.asr.vtt", "archive.vtt"))
    now = await screen.invite("https://archive.org/details/DuckandC1951", "captain")
    assert now["item"].video.endswith("DuckandC1951.ia.mp4") and now["shape"] == 1.333 and now["seconds"] == 554.99
    assert (await ready(screen))["has"] == "captions made by a machine, with mistakes in them, and a still every 5 seconds, no sound"
    await until(lambda: len(asked) == 2)
    assert [n for n, _ in asked] == [0, 7]
    a = asked[0][1]
    assert a[a.index("-i") + 1] == "https://archive.org/download/DuckandC1951/DuckandC1951.ia.mp4" and a[a.index("-protocol_whitelist") + 1] == "https,tls,tcp,crypto" and "ih*1.333" in a[a.index("-vf") + 1]
    assert screen.film.pick(0, 60) == [2, 6, 10] and screen.moment(8, 20).captions == "[0:08] There was a turtle by the name of Bert, and the turtle was very alert. When danger threatened him, he never got hurt. He knew just what to do."


async def test_what_is_not_a_film(ark, screen, yt, sheets):  # noqa: F811
    on_youtube(ark, sheets, ("notes.example.org", "page.html"), ("/metadata/", "archive_nofilm.json"))
    await screen.invite(YT, "captain")
    for link, why in (("https://notes.example.org/lamp", "That is not a film. The cinema shows YouTube, archive.org"), ("https://www.reddit.com/r/videos/comments/1abc/look/", "That is not a film"), ("https://archive.org/details/OnlySound", "no copy of that film that a browser can play")):
        with pytest.raises(FeedError, match=why): await screen.invite(link, "gemma")
    assert screen.now["id"] == "youtube:blvm-NcYuoA" and [a for _, a, _ in told(ark)] == ["invite"]                 # what is on stays on


async def test_one_film_at_a_time(ark, screen, yt, sheets):  # noqa: F811
    on_youtube(ark, sheets)
    (ark.paths.cache / "films" / "left").mkdir(parents=True)
    Cinema(ark)
    assert not (ark.paths.cache / "films").exists()                                                         # a ship that sank left it behind
    await screen.invite(YT, "gemma"); await ready(screen); old = screen.film
    await asyncio.gather(screen.invite(YT, "claude"), screen.invite(YT, "captain"))
    assert [(w, a) for w, a, _ in told(ark)] == [("gemma", "invite"), ("claude", "end"), ("claude", "invite"), ("captain", "end"), ("captain", "invite")]
    assert not old.folder.exists() and old.task.done() and len(list(screen.folder.iterdir())) == 1
    start = time.monotonic(); await screen.end()                                                            # in the middle of getting ready
    assert time.monotonic() - start < 1 and not list(screen.folder.iterdir())


def test_everything_said_is_told_once():
    cues = youtube.cues(json.loads(saved("yt_captions.json")))
    whole = lines(cues, 0, 999)
    parts = [lines(cues, a, a + 7) for a in range(0, 200, 7)]
    said = lambda text: " ".join(l.split("] ", 1)[1] for l in text.split("\n") if l)
    assert said(whole) == " ".join(filter(None, map(said, parts))) == " ".join(w for _, _, w in cues)
    assert lines([(0, 2, "a"), (2, 4, "b"), (9, 10, "c"), (11.9, 13, "d"), (13, 14, "e")], 0, 99) == "[0:00] a b\n[0:09] c d e"     # a pause begins a new line


# ---- the real thing --------------------------------------------------------------------
@live
@pytest.mark.parametrize("link, by_whom", [(YT, "person"), ("https://archive.org/details/DuckandC1951", "machine")])
async def test_live(ark, screen, link, by_whom):
    await screen.invite(link, "captain")
    async with asyncio.timeout(60):
        while not screen.now["ready"]: await asyncio.sleep(.1)
    m = screen.moment(10, 70)
    assert screen.film.writer == by_whom and len(m.times) == 3 and len(m.frames) == 1 and len(m.captions) > 200
