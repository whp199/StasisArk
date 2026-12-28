"""The cinema: one film at a time, playing in the captain's window.

The ship cannot see or hear a film. So it gets ready what a mind can take in: the captions with
their times, and small stills. `moment` is what there was to see and hear in one stretch, and `has`
says honestly how much that is. Nothing of a film stays aboard after it ends.
"""

from __future__ import annotations

import asyncio
import itertools
import logging
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

from .feeds import archive, youtube
from .feeds.item import FeedError, Item
from .feeds.net import BY_CAPTAIN, site_of
from .feeds.pictures import PIPES, look
from .feeds.run import run
from .feeds.words import clock
from .harness.base import Image
from .words import listed

log = logging.getLogger("ark.cinema")

EVERY = 5                               # seconds between two stills that the ship cuts itself
LEAD, STRETCH = 120, 240                # seconds of film: cut the next STRETCH when fewer than LEAD are ready ahead of the clock
GONE = 10                               # no tick for this long: the window is closed, nobody is watching
LIGHTS, DARK = 50, 150                  # seconds after a film: time to talk about it before the next one goes on, or before the screen goes dark
MOST = 8                                # films on the programme
SLIP, NEARLY = 60, 30                   # seconds: one that the captain leaves so soon was the wrong film, and with so little to go it counts as seen
LOADS = 15                              # seconds until the captain's film has begun by itself, or does not
WHOLE = 64 << 20                        # bytes; a film that is not from the archive is fetched whole to look into it, if it is no bigger
KINDS = {b"ftyp": "mov", b"moov": "mov", b"mdat": "mov", b"\x1aE\xdf\xa3": "matroska", b"OggS": "ogg"}
REFUSED = {2: "YouTube does not know this film.", 100: "YouTube says this film is gone, or private.", 101: "Its owner does not let it play outside YouTube.", 150: "Its owner does not let it play outside YouTube."}


@dataclass(slots=True)
class Moment:
    t0: float
    t1: float
    captions: str                                               # strangers' words with their times, or one line in brackets that says why there are none
    frames: list[Image] = field(default_factory=list)           # one picture: up to three stills, the earliest on top
    times: list[float] = field(default_factory=list)            # which seconds the stills are from
    note: str = ""                                              # the same in words, for whoever is shown the picture


@dataclass(slots=True)
class Film:
    id: str
    item: Item
    by: str
    folder: Path
    picked: bool = False                                        # the captain has just picked it, and it has not been running before
    reel: int = field(default_factory=lambda: time.time_ns() // 1000)          # which showing this is: only its own player's clock counts
    t: float = 0.0
    playing: bool = False
    begun: bool = False
    over: bool = False                                          # it has run out
    lights: asyncio.Task | None = None                          # what happens then
    heard: float = 0.0                                          # when the page last told us the time
    seconds: float = 0.0                                        # how long it is; 0: not known
    cues: list[tuple[float, float, str]] = field(default_factory=list)
    writer: str = ""                                            # of the captions: person | machine
    step: float = 0.0                                           # seconds between two stills; 0: there are none
    ready: bool = False
    trouble: str = ""                                           # why there is less than there could be
    why: str = ""                                               # why the page cannot play it
    put: float = field(default_factory=time.monotonic)          # when it was put on
    moved: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task | None = None

    @property
    def on(self) -> bool: return self.playing and time.monotonic() - self.heard < GONE

    @property
    def runs(self) -> bool:
        """It plays, or is just about to: the captain's own begins by itself as soon as the player has loaded it."""
        return self.on or self.by == "captain" and not self.begun and not self.why and time.monotonic() - self.put < LOADS

    @property
    def has(self) -> str:
        """What of it reaches the crew."""
        if not self.ready: return "captions and stills that are still on their way"
        heard = ("captions made by a machine, with mistakes in them," if self.writer == "machine" else "captions") if self.cues else ""
        seen = f"a still every {self.step:g} seconds" if self.step else ""
        if not heard and not seen: return "only its title: no captions, no pictures, no sound"
        return f"{heard} and {seen}, no sound" if heard and seen else f"{heard.rstrip(',')}, no pictures, no sound" if heard else f"{seen}, no captions, no sound"

    @property
    def perceived(self) -> str: return f"You get {self.has}." + (f" {self.trouble}" if self.trouble else "")

    def still(self, n: int) -> Path: return self.folder / f"{n:05}.jpg"

    def pick(self, t0: float, t1: float) -> list[int]:
        """The numbers of up to three stills, spread over a stretch. Number n shows second n * step."""
        there = [n for n in sorted(int(p.stem) for p in self.folder.glob("[0-9]*.jpg")) if t0 - self.step < n * self.step <= min(t1, self.seconds or t1)]
        return sorted({min(there, key=lambda n: abs(n * self.step - (t0 + (t1 - t0) * k / 6))) for k in (1, 3, 5)}) if there else []


class Already(FeedError):
    """Somebody else had the same idea. `waits`: its title, if it is on the programme and not on the projector."""

    def __init__(self, sentence: str, waits: str = ""):
        super().__init__(sentence)
        self.waits = waits


class Cinema:
    def __init__(self, ark):
        self.ark, self.net = ark, ark.feeds.net
        self.film: Film | None = None
        self.folder = ark.paths.cache / "films"
        self._door = asyncio.Lock()                             # two invitations at once: one after the other
        self._desk = asyncio.Lock()                             # and two wishes at once
        self._hand = asyncio.Lock()                             # and two links from the captain
        shutil.rmtree(self.folder, ignore_errors=True)          # what a ship that sank left behind
        ark.bus.listen(self._heard)

    @property
    def now(self) -> dict[str, Any] | None:
        """What is on, as it is this moment. None when the screen is dark."""
        if not (f := self.film): return None
        return {"id": f.id, "item": f.item, "t": f.t, "playing": f.on, "reel": f.reel, "by": f.by, "audience": [s.id for s in self.ark.seats.values() if s.room == "cinema" and getattr(s, "up", True)],
                "over": f.over, "seconds": f.seconds, "at": f.item.extra.get("at", 0), "shape": f.item.extra.get("shape"), "ready": f.ready, "has": f.has, "perceived": f.perceived, "why": f.why}

    # ---- the programme ---------------------------------------------------------
    @property
    def later(self) -> list[dict[str, Any]]:
        """The films that wait for their turn: url, title, by, `at` if it does not start at the beginning, `aside` if it was on already and made room for another. It is kept, so that a promised film is still there tomorrow."""
        return list(self.ark.store.get("programme") or [])

    def _heard(self, ev) -> None:
        """The captain comes into the cinema, and somebody has promised a film."""
        if ev.type == "captain" and ev.data.get("action") in ("move", "board") and ev.room == "cinema" and not self.film and self.later: self.ark.spawn(self.next(), "programme")

    def _keep(self, films: list[dict[str, Any]]) -> None:
        while len(films) > 2 * MOST: aside = [x for x in films if x.get("aside")]; films.remove(([x for x in aside if x["by"] == "captain"] or aside or films)[-1])          # too many: first what the captain has laid aside longest, and a promise last of all
        self.ark.store.set("programme", films)

    async def wish(self, url: str) -> str:
        """The captain wants to see this one: at once, but nobody is thrown out in the middle of a film. Then it waits, and the answer is its title."""
        asked = time.monotonic(); await self._find(url, by_captain=True)                            # first, because something else may be running by the time it is found
        async with self._hand:
            if not (f := self.film) or not f.runs: await self.invite(url, "captain", aside=True, asked=asked); return ""
        try: item, before = await self.plan(url, "captain"); return item.title if before else ""
        except Already as e:
            if e.waits: return e.waits
            raise

    async def plan(self, url: str, by: str) -> tuple[Item, int]:
        """The polite way: on the projector if that is free, otherwise on the programme. Answers how many films come first."""
        item = await self._find(url, by_captain=by == "captain")
        async with self._desk:
            f = self.film
            if f and not f.over and f.item.url == item.url: raise Already(f"\"{item.title}\" is on the projector already, chosen by {'you' if f.by == by == 'captain' else self.ark.name_of(f.by)}.")
            if had := next((x for x in self.later if x["url"] == item.url), None): raise Already(f"\"{item.title}\" is on the programme already, chosen by {self.ark.name_of(had['by'])}.", had["title"])
            if (f is None or f.over) and not self.later:
                await self.invite(url, by, free=True)
                if self.film and self.film.item.url == item.url: return item, 0
            full = len(self.later) >= 2 * MOST if by == "captain" else sum(not x.get("aside") for x in self.later) >= MOST
            if full: raise FeedError("The programme is full. It will take a few evenings to see all that.")
            self._keep([*self.later, _entry(item, by, item.extra.get("at", 0))])
            self.ark.bus.emit("watch", by, "cinema", action="plan", url=item.url, title=item.title)
            if f is None: await self.next()                                         # something was promised for tonight, and the projector stands idle
            return item, len(self.later)

    def drop(self, n: int, by: str) -> str:
        """Off the programme again. Answers what it was."""
        films = self.later
        gone = films.pop(n); self._keep(films)
        self.ark.bus.emit("watch", by, "cinema", action="drop", url=gone["url"], title=gone["title"])
        return gone["title"]

    async def never_mind(self, by: str) -> str:
        """The film she chose last is taken back, even from the projector if nobody has begun to watch it. Answers what it was, or nothing."""
        if (n := next((n for n in range(len(self.later) - 1, -1, -1) if self.later[n]["by"] == by), None)) is not None: return self.drop(n, by)
        if not (f := self.film) or f.by != by or f.begun: return ""
        await self._shut(by); await self.next()
        return f.item.title

    async def next(self, n: int = 0, who: str | None = None) -> dict[str, Any] | None:
        """What comes next goes on the projector, or number `n` now, if `who` wants it so. A film that cannot be shown any more is passed over, and the ship says so.
        But whoever wanted that one gets no other for it: it stays where it was, and the FeedError says why."""
        while len(films := self.later) > n:
            x = films[n]                                                           # it stays there until it is on
            try: now = await self.invite(x["url"], x["by"], aside=True, waited=x, who=who, free=not who)
            except FeedError as e:
                if who: raise
                if x not in self.later: continue                                   # somebody has taken it off meanwhile, or said so already
                self._keep([y for y in self.later if y["url"] != x["url"]])
                self.ark.bus.emit("ship", "ark", "cinema", text=f"\"{x['title']}\" cannot be shown now: {e}", level="info")
            else:
                if now or who: return now
        return None

    def bill(self, me: str | None = None) -> str:
        """The programme in one or two sentences, empty if there is none."""
        who, f = (lambda by: "you" if by == me else self.ark.name_of(by)), self.film
        first = f"\"{f.item.title}\" is on in the cinema (chosen by {who(f.by)})." if f and not f.over else ""
        rest = "; ".join(f"\"{x['title']}\" ({who(x['by'])})" for x in self.later)
        return " ".join(x for x in (first, f"{'After it' if first else 'On the programme in the cinema'}: {rest}." if rest else "") if x)

    async def _find(self, url: str, by_captain: bool = False) -> Item:
        tok = BY_CAPTAIN.set(True) if by_captain else None
        try: item = await self.ark.feeds.resolve(url)
        finally:
            if tok is not None: BY_CAPTAIN.reset(tok)
        if item.source == "archive" and not item.video: raise FeedError("The archive has no copy of that film that a browser can play. Another one might do.")
        if item.source != "youtube" and not item.video: raise FeedError("That is not a film. The cinema shows YouTube, archive.org, and links that go straight to a video file.")
        return item

    # ---- the projector ---------------------------------------------------------
    async def invite(self, url: str, by: str, aside: bool = False, waited: dict[str, Any] | None = None, who: str | None = None, free: bool = False, asked: float = 0.0) -> dict[str, Any] | None:
        """Put a film on. It can start at once; captions and stills follow in the background. `waited`: its entry on the programme. `who` did it, if that is not `by`.
        `aside`: the film before it does not get lost and comes after it, and the one that is on already stays as it is. `free`: only if nothing else is on when it has been found.
        `asked`: when it was wanted, if that is a while ago. Answers what is on then."""
        asked = asked or time.monotonic(); item = await self._find(url, by_captain=by == "captain")
        async with self._door:
            f, had = self.film, waited or next((x for x in self.later if x["url"] == item.url), {})
            if free and f and not f.over or waited and waited not in self.later: return self.now                    # something else was faster, or somebody has taken it off meanwhile
            if aside and f and not f.over and (f.begun or not f.why) and f.item.url == item.url: return self.now
            left = self._left(asked) if aside else None
            if left and left["url"] == item.url: had, left = left, None                                             # once more, because its player never got it
            if had.get("at") and not item.extra.get("at"): item.extra = {**item.extra, "at": had["at"]}
            self.folder.mkdir(parents=True, exist_ok=True); place = Path(tempfile.mkdtemp(dir=self.folder))
            self._keep([*([left] if left else []), *(x for x in self.later if x["url"] not in (item.url, had.get("url"), left and left["url"]))])         # its turn is now, and then that of the one before
            gone = self._off(who or by, bool(left))
            f = self.film = Film(f"{item.source}:{item.id}", item, by, place, by == "captain" and not free and not had.get("aside"), seconds=item.extra.get("seconds") or 0.0)
            if item.extra.get("embed") is False: f.why = REFUSED[101]
            self._say("invite", by, url=item.url)
            f.task = asyncio.create_task(self._prepare(f), name="cinema")
            await self._clear(gone)                                                # only now: at every moment a film is on the programme or on the screen
        return self.now

    async def tick(self, t: float, playing: bool, over: bool = False, reel: int = 0) -> None:
        """The page's clock. Everything here follows it. `over`: the player says that it has run out. `reel`: which showing it means, for the one before may still be on its way out."""
        if not (f := self.film) or reel and reel != f.reel: return
        was, before, since = f.on, f.t, time.monotonic() - f.heard
        f.t, f.playing, f.heard = max(0.0, float(t)), bool(playing), time.monotonic()
        if not f.begun:
            if f.playing: f.begun = True; self._say("start", t=round(f.t, 1))
        else:
            if not before - 4 <= f.t <= before + (2 * since if was else 0) + 4: self._say("seek", t=round(f.t, 1))
            if f.on != was: self._say("play" if f.on else "pause", t=round(f.t, 1))
        if f.begun and not f.playing and (over or (f.seconds and f.t >= f.seconds - 1.5)):
            if not f.over: self._say("over", None, t=round(f.t, 1)); f.over, f.lights = True, self.ark.spawn(self._lights(f), "credits")
        elif f.over:                                                                # once more, from the middle
            f.over = False
            if f.lights: f.lights.cancel()
        f.moved.set()
        self._tell(f)

    async def _lights(self, f: Film) -> None:
        """The film is over. The lights go up, people talk about it, and after a while the next one goes on."""
        await asyncio.sleep(LIGHTS if self.later else DARK)
        f.lights = None                                                             # from here on it puts the film away, so nobody must stop it for that
        if not await self.next() and self.film is f and f.over: await self._shut(None)

    def stuck(self, code: int = 0, reel: int = 0) -> None:
        """The player in the page could not show it, and only the player really knows. The page can then offer the captain's own browser."""
        if not (f := self.film) or reel and reel != f.reel: return
        f.item.extra["embed"], f.why = False, REFUSED.get(code, "The player could not show it here.")
        self._tell(f)

    async def end(self) -> None:
        """That is enough of this one. If something else is on the programme, it goes on."""
        await self._shut("captain" if self.ark.captain.aboard else None)
        await self.next()

    async def close(self) -> None:
        """The ship goes to sleep. A film that nobody has begun is still there tomorrow."""
        async with self._door:
            if (f := self.film) and not f.begun: self._keep([_entry(f.item, f.by, f.item.extra.get("at", 0)), *self.later])
            await self._clear(self._off(None))

    def _left(self, asked: float) -> dict[str, Any] | None:
        """What is on, as it is laid aside: it comes next, and goes on from where it stopped. Nothing if it is all but over, or if the captain has only just picked it, for that was the wrong film.
        But only if it was on already when the captain asked for this one."""
        if not (f := self.film) or f.over: return None
        if f.picked and f.put <= asked and time.monotonic() - f.put < SLIP or f.begun and f.seconds and f.t > max(f.seconds - NEARLY, f.seconds / 2): return None
        return _entry(f.item, f.by, f.t if f.begun else f.item.extra.get("at", 0), aside=True)

    async def _shut(self, who: str | None) -> None:
        async with self._door: await self._clear(self._off(who))

    def _off(self, who: str | None, later: bool = False) -> Film | None:
        """The film leaves the projector. What it leaves behind is for `_clear`, which takes a moment."""
        if not (f := self.film): return None
        self._say("end", None if f.over else who, t=round(f.t, 1), **({"later": True} if later else {}))
        self.film = None
        if f.lights: f.lights.cancel()
        if f.task: f.task.cancel()
        return f

    async def _clear(self, f: Film | None) -> None:
        if not f: return
        if f.task: await asyncio.gather(f.task, return_exceptions=True)
        await asyncio.to_thread(shutil.rmtree, f.folder, True)

    def _say(self, action: str, who: str | None = "captain", **more: Any) -> None:
        self.ark.bus.emit("watch", who, "cinema", action=action, id=self.film.id, title=self.film.item.title, **more)

    def _tell(self, f: Film) -> None:
        """For open windows only: the clock, and what has become known since."""
        self.ark.bus.emit("cinema", None, "cinema", live=True, id=f.id, t=round(f.t, 2), playing=f.on, over=f.over, title=f.item.title, ready=f.ready, has=f.has, perceived=f.perceived, embed=f.item.extra.get("embed", True), why=f.why)

    # ---- what there is to see and hear -----------------------------------------
    def moment(self, t0: float, t1: float) -> Moment:
        """What there was to see and hear between two seconds of the film. Takes some 30 ms: ffmpeg puts the stills together."""
        if not (f := self.film): return Moment(t0, t1, "(No film is on.)")
        t1 = max(0.0, min(t1, f.seconds or t1)); t0 = max(0.0, min(t0, t1))
        said = lines(f.cues, t0, t1) or ("(Nobody speaks.)" if f.cues else "(There are no captions, so what is said does not reach you.)" if f.ready else "(The captions are not here yet.)")
        picked = f.pick(t0, t1) if f.step else []
        frames, times = stack([f.still(n) for n in picked]), [n * f.step for n in picked]
        when = listed([clock(t) for t in times])
        if not times: note = "There is no still from this part." if f.step else ""
        elif len(times) > len(frames): note = f"The picture shows {when}, from top to bottom."
        else: note = f"The picture{'s are' if len(times) > 1 else ' is'} from {when}."
        return Moment(t0, t1, said, frames, times, note)

    async def _prepare(self, f: Film) -> None:
        """Get captions and stills. What cannot be had is simply missing, and `has` says so."""
        cut = None
        try: cut = await (self._from_youtube(f) if f.item.source == "youtube" else self._from_file(f))
        except FeedError as e: f.trouble = str(e); log.info("%s: %s", f.id, e)
        except Exception: log.exception("%s could not be prepared", f.id)
        f.ready = True
        self._tell(f)
        if cut: await self._keep_ahead(f, cut)

    async def _from_youtube(self, f: Film) -> None:
        d = await youtube.facts(self.net, f.item.id)
        f.seconds = d["duration"] or 0.0
        if not f.item.by: f.item.title, f.item.by = d["title"] or f.item.title, d["channel"] or ""      # YouTube did not say when the link was looked up
        if d["playable_in_embed"] is False: self.stuck(101)
        await asyncio.gather(_spare(self._captions, f, *youtube.track(d)), _spare(self._sheets, f, youtube.storyboard(d)))

    async def _captions(self, f: Film, link: str, writer: str) -> None:
        if not link: return
        if f.item.source == "youtube": read, track = youtube.cues, await self.net.json(link, keep=0)
        else: read, track = archive.cues, (await self.net.get(link, keep=0, limit=2 << 20)).text
        f.cues = await asyncio.to_thread(read, track)
        f.writer = writer

    async def _sheets(self, f: Film, board: youtube.Board | None) -> None:
        """YouTube's own preview pictures come as sheets. Cut them apart."""
        first = 0
        for link in board.sheets if board else ():
            data = (await self.net.get(link, keep=0, limit=4 << 20)).data
            if not (seen := look(data)): raise FeedError("YouTube sent a preview the ship could not open.")
            across, down = seen[1] // board.size[0], seen[2] // board.size[1]
            await run("ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe", "-f", PIPES[seen[0]], "-i", "pipe:0", "-vf", f"untile={across}x{down}", "-q:v", "4", "-start_number", str(first), "-atomic_writing", "1", f.folder / "%05d.jpg", feed=data)
            first, f.step = first + across * down, board.step

    async def _from_file(self, f: Film) -> tuple[Any, ...]:
        """A film in one file. The archive's are read in place; others are fetched first, because ffmpeg does not check where a link leads."""
        x, link = f.item.extra, f.item.video
        if site_of(link) == "archive.org": cut = ("-protocol_whitelist", "https,tls,tcp,crypto", "-user_agent", self.net.client, "-rw_timeout", "20000000", "-f", "mov", "-i", link)
        else:
            data = (await self.net.get(link, keep=0, limit=WHOLE, seconds=120)).data
            if not (kind := KINDS.get(data[4:8]) or KINDS.get(data[:4])): raise FeedError("It plays, but the ship cannot look into that kind of file.")
            film = f.folder / "film"
            await asyncio.to_thread(film.write_bytes, data)
            cut = ("-protocol_whitelist", "file", "-f", kind, "-i", film)
            long = await run("ffprobe", "-v", "error", *cut[:-2], "-show_entries", "format=duration", "-of", "csv=p=0", film)
            f.seconds = float(long.out or 0) if long.out.strip()[:1].isdigit() else 0.0
        await asyncio.gather(_spare(self._captions, f, x.get("captions", ""), x.get("writer", "")), _spare(self._cut, f, cut, int((f.t or x.get("at", 0)) // EVERY)))
        return cut

    async def _cut(self, f: Film, source: tuple[Any, ...], n: int) -> None:
        """One stretch of stills, beginning with number n. Old films are often stored squeezed, so the shape comes from the archive's own notes."""
        shape = f.item.extra.get("shape") or "dar"
        await run("ffmpeg", "-nostdin", "-v", "error", *source[:-2], "-threads", "2", "-ss", str(n * EVERY), "-t", str(STRETCH), *source[-2:], "-an", "-sn", "-dn",
                  "-vf", f"fps=1/{EVERY}:round=up,scale=trunc(ih*{shape}/2)*2:ih,scale=320:240:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
                  "-q:v", "5", "-start_number", str(n), "-atomic_writing", "1", f.folder / "%05d.jpg", seconds=180)
        if f.still(n).exists(): f.step = EVERY

    async def _keep_ahead(self, f: Film, source: tuple[Any, ...]) -> None:
        """Stay a little ahead of the clock, wherever it jumps, and no further: nobody should send us a whole film that is left after ten minutes."""
        tries: dict[int, int] = {}
        while True:
            n = next(n for n in itertools.count(int(f.t // EVERY)) if not f.still(n).exists())      # also where a transfer broke off
            if n * EVERY - f.t < LEAD and (not f.seconds or n * EVERY < f.seconds) and tries.get(n, 0) < 3:
                tries[n] = tries.get(n, 0) + 1
                await _spare(self._cut, f, source, n)
            else: f.moved.clear(); await f.moved.wait()


def _entry(item: Item, by: str, at: float, aside: bool = False) -> dict[str, Any]:
    """How a film stands on the programme."""
    return {"url": item.url, "title": item.title, "by": by, **({"at": int(at)} if at >= 1 else {}), **({"aside": True} if aside else {})}


async def _spare(work: Callable[..., Awaitable[None]], *args: Any) -> None:
    """One thing that cannot be had does not spoil the others."""
    try: await work(*args)
    except FeedError as e: log.info("the cinema goes without something: %s", e)


def lines(cues: list[tuple[float, float, str]], t0: float, t1: float) -> str:
    """What is said between two moments. Every cue belongs to the stretch it begins in, so nothing is told twice. Short ones are joined up to about twelve seconds."""
    out: list[tuple[float, float, str]] = []
    for a, b, words in cues:
        if not t0 <= a < t1: continue
        if out and a - out[-1][0] < 12 and a - out[-1][1] < 3: out[-1] = (out[-1][0], b, f"{out[-1][2]} {words}")
        else: out.append((a, b, words))
    return "\n".join(f"[{clock(a)}] {words}" for a, _, words in out)


def stack(stills: list[Path]) -> list[Image]:
    """Several stills as one picture, the first on top, because some minds pay the same for every picture however small."""
    if len(stills) > 1:
        try: done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *(x for s in stills for x in ("-f", "jpeg_pipe", "-i", str(s))), "-filter_complex", f"vstack={len(stills)}", "-q:v", "4", "-f", "mjpeg", "pipe:1"], capture_output=True, timeout=1)
        except (OSError, subprocess.TimeoutExpired): done = None
        if done and look(done.stdout): return [Image(done.stdout, "image/jpeg")]
    return [Image(s.read_bytes(), "image/jpeg") for s in stills]
