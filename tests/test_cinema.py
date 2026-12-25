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

from stasisark import cinema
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
        n = url.rsplit("/", 1)[1]
        if n == "9" and ark.lost: raise FeedError("It has been taken down.")
        return SimpleNamespace(source="page", id=n, url=url, title=f"Film {n}", video=url, by="", extra={"seconds": 10.0})
    async def nothing(self, f): f.ready = True
    ark.lost = False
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
