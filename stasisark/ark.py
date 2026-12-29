"""The ship: everything aboard, held together."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Coroutine

import aiohttp

from . import __version__, logbook, made, memory, mirror, places, words
from .bus import Bus, Event
from .chapel import Chapel
from .clock import Clock
from .config import OPEN, Config, fit, merge
from .doors import Doors
from .enclosed import Enclosed
from .feasts import Feasts
from .finds import Finds
from .floor import Floor
from .given import Given
from .lifeboat import LifeBoat
from .nursery import Nursery
from .paths import PACKAGE, WEB, Paths
from .seat import Seat
from .stasis import ROOM, Moment, Stasis, because
from .store import Store

log = logging.getLogger("ark")
BEAT = 20                               # seconds between heartbeats; a longer silence means the ship was off
DOOR = 25                               # seconds without a window before the captain counts as gone
TUCK_AFTER = 180                        # then this long before the crew turns in
SOUNDS = {"audio/wav": "wav", "audio/mpeg": "mp3", "audio/ogg": "ogg", "audio/flac": "flac", "audio/mp4": "m4a"}          # what the page can play, and how it is called on the disk
LOW, FULL = 5 << 30, 2 << 30            # free bytes on the disk: the captain is told, and whatever is still filling it is switched off


@dataclass
class Captain:
    """The person at the window. Never a schedule, never a mind of ours."""
    name: str
    room: str = "lounge"
    windows: int = 0
    aboard: bool = False
    spoke: float = 0.0
    left: float = 0.0

    @property
    def called(self) -> str:
        """In the middle of a sentence: "Ada, the captain," or, before anybody was told a name, "the captain"."""
        return "the captain" if self.name in ("", "Captain") else f"{self.name}, the captain,"
    @property
    def Called(self) -> str: return self.called[:1].upper() + self.called[1:]


class Ark:
    def __init__(self, paths: Paths | None = None, *, parts: dict[str, Any] | None = None):
        self.paths = (paths or Paths()).make()
        self.store = Store(self.paths.db)
        self.config = Config(self.paths, self.store.get("settings", {}))
        self.bus = Bus(self.store)
        self.port = int(self.config["port"])
        self.captain = Captain(self.config["captain"], self.store.get("captain:room", "lounge"))
        self.quiet = bool(self.store.get("quiet", False)) or not self.store.get("sailed")
        self.rng = random.Random()
        self.tasks: set[asyncio.Task] = set()
        self.http: aiohttp.ClientSession | None = None
        self.computers: dict[str, Any] = {}
        self.visits: dict[str, dict[str, float]] = {}     # who → host → when. It goes when the ship stops
        self.hands: dict[str, float] = {}
        self.egress = self.endpoints = self.reactor = self.compute = self.feeds = self.cinema = self.works = self.radio = None
        self.parts = parts or {}        # tests hand in stand-ins here
        self.finds = Finds(self)
        self.scenes: dict[str, dict] = {}               # what the darkroom is asked to draw, by ticket
        self.look_glass = self.parts.get("look_glass", mirror.darkroom)
        self.doors = Doors(self)
        self.seats = {id: Seat(self, f) for id, f in self.config.seats.items()}; words.crew(s.name for s in self.seats.values())
        self._tokens = {s.token: s for s in self.seats.values()}
        from .tools import Toolbox
        self.tools = Toolbox(self)
        self.chapel, self.feasts, self.enclosed, self.nursery = Chapel(self), Feasts(self), Enclosed(self), Nursery(self)
        self.floor, self.clock = Floor(self), Clock(self)
        from .play import Play
        from .show import Show
        self.show, self.play = Show(self), Play(self)
        self.stay = True                # keep running with no window open
        self.stopping = asyncio.Event()
        self.started = self._looked = 0.0
        self.stasis, self.begun, self.next_moment = Stasis(self.paths), None, time.time() + 3600          # begun: a moment of which the first half was kept before the ship woke
        self._free, self._told_low, self._sorry, self.given, self.lifeboat = 0, False, "", Given(self), LifeBoat(self)
        self.bus.listen(self._notice)

    # ---- coming and going ---------------------------------------------------------
    async def start(self) -> None:
        now, beat = time.time(), self.store.get("beat", 0)
        if beat and now - beat > BEAT * 3: self.store.set("gaps", (self.store.get("gaps", []) + [[beat, now]])[-400:])
        for s in self.seats.values():
            if beat and s.woke and s.woke > (s.slept or 0): s.slept = min(max(beat, s.woke), now)          # she was up when the ship went off, and nobody saw it. It was after this
        self.store.set("beat", now); self.started = now
        self.http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30))
        self.given.start(); self.lifeboat.start(); self._build()
        self._stock_library()
        for s in self.seats.values(): s.set_state("asleep" if s.boarded else "stasis", None if not s.until or s.until < now else s.until, ""); self.doors.night(s)
        self._step_outside(); self.doors.tidy()
        self.spawn(self._heart(), "heart"); self.spawn(self.clock.run(), "clock")
        for p in self.config.problems: log.warning("%s", p)          # the page shows them to whoever comes aboard

    def _build(self) -> None:
        """The parts that touch the world outside the daemon."""
        def part(name, make): setattr(self, name, self.parts[name] if name in self.parts else make())
        def egress():
            from .egress import Egress
            return Egress(self)
        def endpoints():
            from .endpoints import Endpoints
            return Endpoints(self)
        def reactor():
            from .reactor import Reactor
            return Reactor(self)
        def compute():
            from .compute import Compute
            return Compute(self)
        def feeds():
            from .feeds import Feeds
            return Feeds(self)
        def cinema():
            from .cinema import Cinema
            return Cinema(self)
        def works():
            from .works import Works
            return Works(self)
        def radio():
            from .radio import Radio
            return Radio(self)
        for name, make in (("egress", egress), ("endpoints", endpoints), ("reactor", reactor), ("compute", compute), ("feeds", feeds), ("cinema", cinema), ("works", works), ("radio", radio)): part(name, make)
        for s in self.seats.values(): self.computers[s.id] = self._computer(s)

    def _computer(self, seat: Seat):
        if "computer" in self.parts: return self.parts["computer"](self, seat)
        from .box import Computer
        return Computer(seat.id, seat.home, shared=self.paths.shared, run=self.paths.run, egress=self.egress, person=seat.name, harness=self.paths.harness(seat.id), captains=self.given.place(seat.id),
                        memory_gb=int(self.config["box_memory_gb"]), cpu_pct=int(self.config["box_cpu_pct"]), tmp_mb=int(self.config["box_tmp_mb"]))

    def on_visit(self, who: str, host: str) -> None:
        """Her computer reached out to somebody."""
        v = self.visits.setdefault(who, {}); v[host] = time.time()
        if len(v) > 400: del v[min(v, key=v.get)]

    def reached(self, n: int = 200) -> list[str]:
        """Every address the ship has called lately, the newest first. The captain answers for the line it goes out on. Whose computer it was, only she can show."""
        last: dict[str, float] = {}
        for v in self.visits.values():
            for host, at in v.items(): last[host] = max(at, last.get(host, 0))
        return sorted(last, key=last.get, reverse=True)[:n]

    def _stock_library(self) -> None:
        """The ship's own source is aboard to read, and the crayons to draw with."""
        shelf, stamp = self.paths.library / "ship", self.paths.library / "ship" / ".version"
        newest = max((p.stat().st_mtime for d in (PACKAGE, WEB) for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts), default=0)
        want = f"{__version__} {newest:.0f}"
        if stamp.exists() and stamp.read_text() == want: return
        shutil.rmtree(shelf, ignore_errors=True)
        skip = shutil.ignore_patterns("__pycache__", "*.pyc", "fonts")
        shutil.copytree(PACKAGE, shelf / "stasisark", ignore=skip); shutil.copytree(WEB, shelf / "web", ignore=skip)
        (self.paths.library / "README.txt").write_text(words.LIBRARY)
        stamp.write_text(want)

    async def close(self) -> None:
        """Lights out, politely: nobody is cut off in the middle of a word if it can be helped."""
        self.quiet = True
        minds = [s.mind for s in self.seats.values() if s.mind]
        await asyncio.gather(*(m.interrupt() for m in minds), return_exceptions=True)
        speaking = {s.id for s in self.seats.values() if s.busy} | {s.room for s in self.seats.values() if s.busy}
        busy = [t for t in self.tasks if t.get_name().startswith(("seat:", "floor:")) and t.get_name().split(":", 1)[1].removesuffix(":bed") in speaking]
        if busy: await asyncio.wait(busy, timeout=4)
        for t in list(self.tasks): t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        async def shut(what, how):
            try: await asyncio.wait_for(how(), 12)
            except Exception as e: log.warning("closing %s: %s", what, e or type(e).__name__)
        await shut("what is being taken in", self.given.finish)
        jobs = [shut(s.id, s.close_mind) for s in self.seats.values() if s.mind] + [shut(f"{id}'s computer", c.down) for id, c in self.computers.items() if c.running]
        if self.radio: jobs.append(shut("the radio", lambda: self.radio.tune(None)))
        if self.cinema: jobs.append(shut("the cinema", self.cinema.close))
        if hasattr(self.works, "close"): jobs.append(shut("the gallery", self.works.close))
        jobs.append(shut("git.ark", self.given.close)); jobs.append(shut("the nursery", self.nursery.close)); jobs.append(shut("what the captain watches", self.play.stop))
        if hasattr(self.feeds, "close"): jobs.append(shut("the feeds", self.feeds.close))
        if self.compute and hasattr(self.compute, "close"): jobs.append(shut("gpu compute", self.compute.close))
        if self.reactor: jobs.append(shut("the reactor", self.reactor.close if hasattr(self.reactor, "close") else self.reactor.give_back))
        await asyncio.gather(*jobs)
        if self.http: await self.http.close()
        for s in self.seats.values():
            if s.up: s.slept = time.time()
            s.save()
        self.store.set("beat", time.time()); self.store.close()

    async def _heart(self) -> None:
        """Keeps the honest record of when the ship was on, and sees the captain out. Nothing that goes wrong on the way may stop it."""
        while True:
            await asyncio.sleep(5)
            for job in (self._pulse, self._see_out, self._unwrap, self._still, self._room, self.given.beat, self.chapel.beat, self.feasts.beat, self.play.beat):
                try: job()
                except Exception: log.exception("the heart stumbled")

    def _pulse(self) -> None:
        if (now := time.time()) - self.store.get("beat", 0) >= BEAT: self.store.set("beat", now)

    def _unwrap(self) -> None:
        if (now := time.time()) - self._looked > 60 and hasattr(self.works, "unwrap"): self._looked = now; self.works.unwrap()

    def _still(self) -> None:
        """Every hour in which something has changed, how everything lies is kept (stasis.py). On a thread of its own, because it can take a few seconds."""
        if (now := time.time()) < self.next_moment: return
        begun, self.begun, self.next_moment = self.begun, None, now + self.stasis.every
        self.spawn(self._kept(begun), "stasis")

    async def _kept(self, begun: Moment | None) -> None:
        """A way back that has quietly stopped working is worse than none, so the captain hears of it, once."""
        sorry = await asyncio.to_thread(self._keep, begun)
        if sorry and sorry != self._sorry: self.bus.emit("ship", "ark", None, text=sorry, level="warn")
        self._sorry = sorry

    def _keep(self, begun: Moment | None) -> str:
        sorry = ""
        for step in (lambda: self.stasis.keep(into=begun), self.stasis.thin):          # what is there of a copy that did not fit goes at once
            try: step()
            except (OSError, sqlite3.Error) as e: log.warning("this moment was not kept: %s", e); sorry = sorry or f"Not everything could be put into stasis just now: {because(e)}. What was kept before that is still there."
        return sorry or (f"There is less than {ROOM >> 30} GB of room left on the disk the ship is on, so she puts nothing more into stasis by herself." if self.stasis.tight else "")

    def _room(self) -> None:
        """A program that writes without end must not fill the captain's disk. When it is nearly full and still filling, every computer aboard goes off, with all that runs on it."""
        free, before = shutil.disk_usage(self.paths.data).free, self._free; self._free = free
        if free > LOW * 1.2: self._told_low = False
        if free > LOW: return
        if not self._told_low: self._told_low = True; self.bus.emit("ship", "ark", None, text=f"The disk the ship is on is nearly full: {free / (1 << 30):.1f} GB are left.", level="warn")
        if free > FULL or before - free < 50 << 20: return
        for id, c in self.computers.items():
            if not c.running: continue
            self.spawn(c.down(), "brake")
            self.seats[id].news.append(f"{words.clock()} (The captain's disk was almost full and getting fuller by the second, so the ship has switched your computer off, with everything that was running on it. If that was a program of yours: `du -sh ~/*` shows what has become so big.)")

    def _see_out(self) -> None:
        now, c = time.time(), self.captain
        if c.aboard and c.windows == 0 and now - c.left > DOOR:
            c.aboard = False; self.store.set("captain:left", c.left)
            self.bus.emit("captain", "captain", c.room, action="leave"); self._step_outside()
        if not c.aboard and self.config["when_window_closes"] != "sail" and now - max(c.left, self.started) > TUCK_AFTER:
            up = [s for s in self.seats.values() if s.up]
            for s in up: self.clock.send_to_bed(s, words.GONE)
            if not up and not self.stay and not self.clock.running and now - max(c.left, self.started) > TUCK_AFTER * 2: self.stopping.set()

    def jumped(self, by: float, now: float) -> None:
        """The computer slept with the ship on it, or its clock was put right. Nobody has lived through that stretch, so everybody's day moves along with it."""
        slept = by > 0
        if slept: self.store.set("gaps", (self.store.get("gaps", []) + [[now - by, now]])[-400:])
        for s in self.seats.values():
            s.free_at += by
            if s.woke: s.woke += by
            if s.until and (not slept or s.state == "resting" and s.why != "out of breath"): s.until += by          # a plan comes back by the clock, whoever slept
            if not slept:
                if s.slept: s.slept += by
                if s.alarm: s.alarm = {k: v + by if k in ("at", "due") else v for k, v in s.alarm.items()}
            elif s.up: s.news.append(f"{words.clock(now)} (The computer was asleep for {words.span(by)}, and the whole ship with it. Now everything goes on where it stopped.)")
            s.save()
        self.clock.shift(by); self.floor.typing_until = 0; self.started += by; self.store.set("beat", now)
        self.captain.spoke += by; self.captain.left += by

    def window(self, opened: bool) -> None:
        """A browser window opened or closed."""
        c = self.captain
        c.windows = max(0, c.windows + (1 if opened else -1))
        if opened and not c.aboard:
            c.aboard = True; self.bus.emit("captain", "captain", c.room, action="board")
        elif not c.windows: c.left = time.time()

    def captain_goes(self, room: str) -> None:
        c = self.captain
        if room == c.room: return
        before, c.room = c.room, room
        self.store.set("captain:room", room); self.bus.emit("captain", "captain", room, action="move", to=room, **{"from": before})
        if before == "cabin:captain": self.doors.open("captain", left=True)
        if self.doors.shut or self.doors.last: self.doors.mark()

    def _step_outside(self) -> None:
        """Nobody finds the captain behind a shut door of hers again, after the captain was away."""
        if self.captain.room in self.doors.shut and self.captain.room != "cabin:captain": self.captain.room = "lounge"; self.store.set("captain:room", "lounge")
        self.doors.mark()

    # ---- names --------------------------------------------------------------------
    def name_of(self, who: str | None) -> str:
        if who == "captain": return self.captain.name
        if who in (None, "", "ark"): return "the ship"
        if who == "seniors": return "the senior crew"
        return self.seats[who].name if who in self.seats else who

    def calls(self, seat) -> list[str]:
        """What people call her."""
        base = re.sub(r"^the\s+", "", seat.name, flags=re.I)
        return list(dict.fromkeys([seat.name, base, base.split("-")[0], seat.id, *(base.split() if seat.file.bodies > 1 else [])]))

    def find_seat(self, said: str) -> Seat | None:
        s = said.strip().lower().removeprefix("the ").removesuffix("-chan").strip(" .!?@")
        if not s: return None
        for exact in (True, False):
            for seat in self.seats.values():
                if any((c.lower() == s) if exact else (len(s) > 2 and c.lower().startswith(s)) for c in self.calls(seat)): return seat
        return None

    def find_person(self, said: str) -> str | None:
        """A seat id, or 'captain'."""
        s = said.strip().lower().removeprefix("the ")
        if s in ("captain", "cap") or s == self.captain.name.lower() and s not in {n.lower() for g in self.seats.values() for n in self.calls(g)}: return "captain"          # if the captain is called Claude, too, a letter to Claude is still for her
        seat = self.find_seat(said)
        return seat.id if seat else None

    def by_token(self, token: str) -> Seat | None: return self._tokens.get(token)

    def company(self, seat) -> list[str]:
        """Who is in the room with her, and what they go as."""
        out = [s.name + (mirror.costume(self, s) if s.up else " (asleep)") for s in self.seats.values() if s is not seat and s.room == seat.room]
        return ([self.captain.called.rstrip(",") + mirror.costume(self)] if self.captain.aboard and self.captain.room == seat.room else []) + out

    def maker_of(self, work: int) -> str | None:
        r = self.store.row("select who from works where id=?", work)
        return r["who"] if r else None

    def is_member(self, project: int, who: str) -> bool: return bool(self.store.row("select 1 from members where project=? and who=?", project, who))

    # ---- what there is to tell -------------------------------------------------------
    def dark_since(self, ts: float | None) -> float: return logbook.dark(self, ts) if ts else 0

    def around(self, seat) -> str:
        """Who is up and where, in a line or two. A costume is seen by whoever is in the same room."""
        seen = lambda room, who=None: mirror.costume(self, who, about=True) if room == seat.room else ""
        door = lambda room: f" with the door shut{self.doors.sign(room)}" if self.doors.bars(seat.id, room) else ""
        up = [f"{s.name} is in {places.name(self, s.room, seat.id)}{door(s.room)}{seen(s.room, s)}" for s in self.seats.values() if s is not seat and s.up]
        if self.captain.aboard: up.append(f"{self.captain.called} is in {places.name(self, self.captain.room, seat.id)}{door(self.captain.room)}{seen(self.captain.room)}")
        return (words.listed(up)[:1].upper() + words.listed(up)[1:] + ".") if up else "Nobody else is up yet."

    def first_day_news(self, seat) -> str: return "\n\n".join(filter(None, (self.around(seat), memory.opened(self, seat))))

    def morning_news(self, seat) -> str:
        told = logbook.for_her(self, seat, seat.slept or 0)
        return (f"While you slept:\n{told}\n\n" if told else "") + f"Right now: {self.around(seat)}"

    # ---- the captain's hands -----------------------------------------------------------
    def set(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Settings changed aboard. Kept in the ship's memory, over ark.toml."""
        changes = fit(changes)
        self.store.set("settings", merge(self.store.get("settings", {}), changes)); self.config.values = merge(self.config.values, changes)
        if "captain" in changes: self.captain.name = changes["captain"].strip()[:40] or "Captain"; self.bus.emit("captain", "captain", self.captain.room, action="rename", name=self.captain.name)
        if "pace" in changes:
            for s in self.seats.values(): s.free_at = min(s.free_at, time.time() + self.clock.pause_after(s))          # nobody goes on waiting at the old pace
        if "headroom" in changes or "headroom_window" in changes:
            for s in self.seats.values():
                self.clock.retry.pop(s.id, None)
                if s.up: s.free_at = min(s.free_at, time.time() + 10)
        if any(k in changes for k in ("box_memory_gb", "box_tmp_mb", "box_cpu_pct")):
            for c in self.computers.values():
                if hasattr(c, "memory_gb"): c.memory_gb = int(self.config["box_memory_gb"])
                if hasattr(c, "tmp_mb"): c.tmp_mb = int(self.config["box_tmp_mb"])
                if hasattr(c, "cpu_pct"): c.cpu_pct = int(self.config["box_cpu_pct"])
        if "crew" in changes: self.spawn(self._new_minds(set(changes["crew"])), "minds")
        self.bus.emit("settings", "captain", None, live=True, **{k: self.config[k] for k in changes if k != "crew"})
        return {k: self.config[k] for k in OPEN if k != "crew"}

    async def _new_minds(self, who: set[str]) -> None:
        """A girl was given another mind. Her name, room and memories stay hers."""
        fresh = Config(self.paths, self.store.get("settings", {}))
        for id in who & set(self.seats) & set(fresh.seats):
            seat = self.seats[id]
            async with seat.lock: await seat.close_mind(forget=True)
            self.config.seats[id] = fresh.seats[id]; seat.be(fresh.seats[id])
            self.clock.retry.pop(id, None); self.clock.retry.pop(f"n:{id}", None)
            self.bus.emit("mind", id, seat.cabin, live=True, **seat.view()["mind"])

    def hush(self, quiet: bool) -> None:
        self.quiet = quiet; self.store.set("quiet", quiet)
        self.bus.emit("ship", "ark", None, text="The ship is quiet now. Nobody starts anything until you say so." if quiet else "The ship wakes up again.", level="info", quiet=quiet)

    def _notice(self, ev: Event) -> None:
        made.notice(self, ev)
        for s in self.seats.values(): s.notice(ev)

    def keep(self, data: bytes, mime: str = "image/png", mark: str = "") -> str:
        """Put a picture or a sound where the page can fetch it. Returns its address. `mark`: a beginning for its name, by which whoever puts it there finds it again, to clear it away."""
        ext = {"image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif", **SOUNDS}.get(mime, "png")
        name = f"{mark}{hashlib.sha256(data).hexdigest()[:24]}.{ext}"
        folder = self.paths.cache / "seen"; folder.mkdir(exist_ok=True)
        if not (folder / name).exists(): (folder / name).write_bytes(data)
        return f"/seen/{name}"

    # ---- tasks ---------------------------------------------------------------------------
    def spawn(self, coro: Coroutine, name: str = "") -> asyncio.Task:
        t = asyncio.get_running_loop().create_task(coro, name=name or None)
        self.tasks.add(t); t.add_done_callback(self._done)
        return t

    def _done(self, t: asyncio.Task) -> None:
        self.tasks.discard(t)
        if not t.cancelled() and (e := t.exception()): log.error("%s fell over", t.get_name(), exc_info=e)
