"""The radio room. One set at a time, played on the spot, for whoever listens.

    radio_engine.py  →  ffmpeg  →  the pump  →  every open window
    raw sound           MP3        at the speed of time, a little ahead

All of it runs only while somebody listens. The two children belong to the ship and end with it.
MP3 frames of 192 kbit/s at 48 kHz stand on their own (24 ms, 576 bytes each), so a listener can
come in at any frame, and one set can follow another in the same stream.
"""

from __future__ import annotations

import asyncio
import contextlib
import fcntl
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from aiohttp import web

from . import tunes
from .radio_engine import GENRES, MIXES, MOODS
from .tools import Oops
from .words import listed

ENGINE = Path(__file__).with_name("radio_engine.py")
MP3 = ["-hide_banner", "-nostdin", "-loglevel", "error", "-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "pipe:0", "-c:a", "libmp3lame", "-b:a", "192k", "-reservoir", "0", "-write_xing", "0", "-id3v2_version", "0", "-flush_packets", "1", "-f", "mp3", "pipe:1"]
FRAME = 576                             # bytes, 24 ms
PIECE, BEAT = FRAME * 5, .024 * 5       # what is handed on at a time, and how long it sounds
FADE = 5                                # pieces, when a set makes room for another
AHEAD = 2.0                             # seconds a new listener gets at once, so that nothing stutters
LAG = AHEAD + 2.0                       # seconds from the engine to somebody's ear; ffmpeg likes to hold on to things
PATIENCE = 12.0                         # seconds a listener may fall behind
STUCK = 10.0                            # seconds without a sound until the engine counts as broken
ALONE = 10.0                            # seconds of music for nobody before the engine rests


@dataclass(slots=True)
class Station:
    id: str
    name: str
    about: str
    folder: Path
    styles: list[str]
    ok: bool = True
    why: str = ""

    def style(self, said: str | None) -> str:
        """What somebody asked for, in words the engine knows. Nothing asked: something is chosen."""
        asked = re.findall(r"[a-z]+", (said or "").lower())
        known = [w for w in asked if w in self.styles]
        if asked and not known: raise Oops(f"{self.name} does not know \"{said}\". It knows {listed(self.styles)}.")
        if self.id == "stasiskit": return known[0] if known else random.choice(self.styles)
        return f"{next((w for w in known if w in GENRES), None) or random.choice([*GENRES])} {next((w for w in known if w in MOODS), 'focus')}"

    def tells(self, style: str) -> str: return MIXES[style].about if style in MIXES else GENRES[style.split()[0]]
    def offers(self) -> str: return ", ".join(self.styles)                      # what one can ask for, in a line
    def ready(self, style: str, seed: int) -> None: """Before the engine starts, and whenever it has begun something new."""


class MusicBox(Station):
    """The small wooden box in the lounge. Its styles are the tunes in it, and by itself it plays what fits the day."""
    def __init__(self, ark):
        self.ark, self.id, self.name, self.about, self.folder = ark, "musicbox", "The music box", "Steel teeth, a cylinder with pins and a spring, in a small wooden box in the lounge.", ark.paths.cache / "radio" / "box"
        self.ok, self.why = True, ""

    @property
    def styles(self) -> list[dict]:
        """What fits today comes first, and then the tunes in their groups."""
        day, near = tunes.today(self.ark); first = [*day, *near]
        return [{"id": t.id, "name": t.name, "by": t.by, "group": t.group, "today": t in first} for t in first + sorted((t for t in tunes.shown(self.ark) if t not in first), key=lambda t: tunes.GROUPS.index(t.group))]

    def style(self, said: str | None) -> str:
        if not said or said.strip().lower() in ("today", "the music box", "music box"): return tunes.programme(self.ark, seed=random.randrange(1 << 30))[0].id
        if found := tunes.find(self.ark, said): return random.choice(found).id
        raise Oops(f"There is no \"{said}\" in the music box. In it are {'; '.join(t.name for t in tunes.shown(self.ark))}.")

    def tells(self, style: str) -> str: return self.about
    def offers(self) -> str: return "old tunes by name, and today for what fits the day (music_box shows them all)"

    def ready(self, style: str, seed: int) -> None:
        """Writes down what is played from here on. The engine looks before every tune, so a new day or a new tune is heard at once."""
        self.folder.mkdir(parents=True, exist_ok=True); part = self.folder / "programme.part"
        part.write_text(json.dumps({"tunes": [tunes.cylinder(t) for t in tunes.programme(self.ark, style, seed)]})); part.replace(self.folder / "programme.json")


def _stations(ark) -> dict[str, Station]:
    where = ark.config.get("radio", {})
    out = [Station("stasiskit", "StasisKit", "Quiet music for staying up late: drones, rain, surf, an engine far below.", Path(where.get("stasiskit", "~/bin/StasisKit")).expanduser(), list(MIXES)),
           Station("junglekit", "JungleKit", "Drum and bass by a DJ who writes the records too.", Path(where.get("junglekit", "~/bin/ai/JungleKit")).expanduser(), [*GENRES, *MOODS]),
           MusicBox(ark)]
    for s in out:
        if s.id != "musicbox" and not (s.folder / s.id / "audio" / "engine.py").is_file(): s.ok, s.why = False, f"{s.name} is not in {s.folder}. It is at github.com/whp199/{s.name}, and its place can be set in ark.toml, under [radio]."
        elif not shutil.which("ffmpeg"): s.ok, s.why = False, "The radio needs the program ffmpeg, and it is not on this computer."
    return {s.id: s for s in out}


@dataclass(eq=False)
class Deck:
    """One set being played: the engine, the encoder behind it, and what is known about the music."""
    station: Station
    style: str
    seed: int
    facts: dict = field(default_factory=dict)
    said: str = ""                      # the last thing it complained about
    engine: asyncio.subprocess.Process | None = None
    coder: asyncio.subprocess.Process | None = None
    reporter: asyncio.Task | None = None

    async def start(self, python: str, env: dict[str, str], news) -> None:
        """Returns when the first notes are known. Raises Oops if there will be none."""
        raw, coded = _pipe(1 << 16), _pipe(4096)            # small, so that a word to the engine is soon heard
        self.sound = asyncio.StreamReader(limit=PIECE)
        self.pipe, _ = await asyncio.get_running_loop().connect_read_pipe(lambda: asyncio.StreamReaderProtocol(self.sound), os.fdopen(coded[0], "rb", 0))
        known = asyncio.Event()
        child = dict(env=env, start_new_session=True)
        try:
            try:
                self.engine = await asyncio.create_subprocess_exec("nice", python, "-P", str(ENGINE), self.station.id, str(self.station.folder), self.style, str(self.seed), stdin=subprocess.PIPE, stdout=raw[1], stderr=subprocess.PIPE, **child)
                self.coder = await asyncio.create_subprocess_exec("nice", "ffmpeg", *MP3, stdin=raw[0], stdout=coded[1], stderr=subprocess.DEVNULL, **child)
            finally:
                for fd in (*raw, coded[1]): os.close(fd)
            self.reporter = asyncio.create_task(self._report(news, known))
            with contextlib.suppress(TimeoutError): await asyncio.wait_for(known.wait(), 15)
            if not self.facts: raise Oops(f"{self.station.name} does not play. {self.said or 'It says nothing at all.'}")
        except OSError as e: await self.close(); raise Oops(f"The radio could not start: {e.strerror}.") from None
        except BaseException: await self.close(); raise

    async def _report(self, news, known: asyncio.Event) -> None:
        """What the engine says about itself, a line of JSON at a time. Anything else is a complaint."""
        with contextlib.suppress(ValueError):               # a line that makes no sense
            while line := (await self.engine.stderr.readline()).decode("utf-8", "replace"):
                if line.startswith("{"): self.facts = json.loads(line); known.set(); news(self)
                elif line.strip(): self.said = line.strip()[:300]
        known.set()

    async def read(self) -> bytes:
        """The next few whole frames; nothing at the end, and nothing from an engine that has got stuck."""
        try: return await asyncio.wait_for(self.sound.readexactly(PIECE), STUCK)
        except asyncio.IncompleteReadError as e: return e.partial
        except TimeoutError: self.said = self.said or "nothing, and it stood still"; return b""

    def another(self) -> None:
        with contextlib.suppress(OSError, RuntimeError): self.engine.stdin.write(b"next\n")

    async def close(self) -> None:
        self.pipe.close()
        if self.reporter: self.reporter.cancel()
        for p in filter(None, (self.engine, self.coder)):
            with contextlib.suppress(ProcessLookupError): os.killpg(p.pid, signal.SIGKILL)
            await p.wait()


def quieter(frame: bytes, steps: int) -> bytes:
    """The same MP3 frame, 1.5 dB softer for every step. How loud it is stands in its head, once for each half of each channel,
    so a set can fade out right here, however much of it is already encoded."""
    head = int.from_bytes(frame[4:36])
    for i in range(4):
        at = 207 - 59 * i
        head -= min(steps, head >> at & 255) << at
    return frame[:4] + head.to_bytes(32) + frame[36:]


def _pipe(size: int) -> tuple[int, int]:
    r, w = os.pipe()
    fcntl.fcntl(w, fcntl.F_SETPIPE_SZ, size)
    return r, w


class Radio:
    def __init__(self, ark):
        self.ark, self.stations = ark, _stations(ark)
        self.now: dict | None = None                        # what is tuned in, whether or not anybody listens
        self._asked: int | None = None                      # the number somebody chose, if they did
        self._deck: Deck | None = None                      # on air
        self._next: Deck | None = None                      # ready to follow
        self._pump: asyncio.Task | None = None
        self._ears: set[asyncio.Queue] = set()
        self._recent: deque[bytes] = deque(maxlen=round(AHEAD / BEAT))
        self._hands = asyncio.Lock()                        # one pair at the dials at a time
        self._python: str | None = None

    # ---- the dials ------------------------------------------------------------------
    async def tune(self, station: str | None, *, style: str | None = None, seed: int | None = None, by: str | None = None) -> dict | None:
        """Put a set on. None turns the radio off. What is playing goes on until the new set is ready."""
        async with self._hands:
            if station is None: return await self._off(by)
            if not (s := self.stations.get(station)): raise Oops(f"The dial finds {listed(sorted(self.stations))}.")
            if not s.ok: raise Oops(s.why)
            style, self._asked = s.style(style), seed
            await self._play(s, style)
            self.ark.bus.emit("radio", by, None, on=True, **self._told())
            return self.now

    async def next(self, by: str | None = None) -> dict | None:
        """Something else, please: another record, or another of the quiet mixes."""
        if not self.now: raise Oops("The radio is off.")
        if self.now["station"] == "stasiskit":
            mixes = self.stations["stasiskit"].styles
            return await self.tune("stasiskit", style=mixes[(mixes.index(self.now["style"]) + 1) % len(mixes)], by=by)
        if deck := self._next or self._deck: deck.another()
        return self.now

    async def _play(self, s: Station, style: str) -> None:
        deck = Deck(s, style, self._asked if self._asked is not None else random.randrange(1, 10_000))
        s.ready(style, deck.seed)
        await deck.start(await self._find_python(), self._env(), self._news)
        self.now = {"station": s.id, "name": s.name, "style": style, "about": s.tells(style), "seed": deck.seed, "since": time.time(), "playing": True, **deck.facts}
        if self._deck:
            unheard, self._next = self._next, deck
            if unheard: await unheard.close()
        else: self._deck = deck; self._recent.clear(); self._pump = asyncio.create_task(self._hand_out(), name="radio")

    async def _off(self, by: str | None) -> None:
        if not self.now: return
        self.now = self._asked = None
        self.ark.bus.emit("radio", by, None, on=False)
        if self._deck and self._pump: await asyncio.wait([self._pump], timeout=5)       # it fades out first
        if self._deck and self._pump: self._pump.cancel(); await asyncio.wait([self._pump])
        self._hang_up()

    def _news(self, deck: Deck) -> None:
        """The engine is ahead of what is heard, so its news waits as long."""
        with contextlib.suppress(OSError): deck.station.ready(deck.style, deck.seed)
        asyncio.get_running_loop().call_later(LAG, self._tell, deck, deck.facts)

    def _tell(self, deck: Deck, facts: dict) -> None:
        if not self.now or deck is not (self._next or self._deck) or self.now.items() >= facts.items(): return
        self.now = {**self.now, **facts}
        self.ark.bus.emit("radio", None, None, live=True, on=True, **self._told())

    def tell(self, by: str | None, **more) -> None:
        """Something happened at the radio, and what is on stays on."""
        self.ark.bus.emit("radio", by, None, on=bool(self.now), **(self._told() if self.now else {}), **more)

    def _told(self) -> dict: return {k: v for k, v in self.now.items() if k not in ("about", "since") and v not in ("", None)}

    # ---- the air ----------------------------------------------------------------------
    async def _hand_out(self) -> None:
        """Reads one stream and gives it to everybody, as fast as it is heard and two seconds ahead."""
        loop = asyncio.get_running_loop()
        due, heard, soft = loop.time() - AHEAD, loop.time(), 0
        try:
            while deck := self._deck:
                piece = await deck.read()
                if self._next or not self.now:
                    piece = b"".join(quieter(piece[i:i + FRAME], round((soft * PIECE + i + FRAME) / FRAME * 1.6)) for i in range(0, len(piece), FRAME)); soft += 1
                if not piece or soft > FADE:
                    self._deck, self._next, soft = self._next, None, 0
                    after = self._deck
                    await deck.close()
                    if after: continue
                    if self.now and not self._deck: self._broken(f"The radio stopped by itself. {deck.station.name} said: {deck.said or 'nothing'}")
                    return
                self._recent.append(piece)
                for ear in list(self._ears):
                    if ear.full(): self._let_go(ear)
                    else: ear.put_nowait(piece)
                now = loop.time()
                if self._ears: heard = now
                elif now - heard > ALONE:                   # the dial stays where it is, and the next listener starts the music again
                    if self.now: self.now = {**self.now, "playing": False}; self.ark.bus.emit("radio", None, None, live=True, on=True, **self._told())
                    return
                due = max(due + BEAT, now - AHEAD)
                if due > now: await asyncio.sleep(due - now)
        finally:
            if asyncio.current_task() is self._pump:        # and not when somebody has already started another
                left, self._deck, self._next = (self._deck, self._next), None, None
                for d in filter(None, left): await d.close()

    def _broken(self, why: str) -> None:
        self.now = None; self._hang_up()
        self.ark.bus.emit("radio", None, None, on=False)
        self.ark.bus.emit("ship", "ark", None, text=why, level="warn")

    def _let_go(self, ear: asyncio.Queue) -> None:
        self._ears.discard(ear)
        while not ear.empty(): ear.get_nowait()
        ear.put_nowait(None)

    def _hang_up(self) -> None:
        for ear in list(self._ears):
            self._ears.discard(ear)
            if ear.full(): ear.get_nowait()
            ear.put_nowait(None)                            # after what is still waiting

    async def stream(self, request: web.Request) -> web.StreamResponse:
        """The sound for one window. It ends when the radio is turned off, and not when the station changes."""
        if not self.now: return web.Response(status=503, text="The radio is off.")
        r = web.StreamResponse(headers={"Content-Type": "audio/mpeg", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin"})
        await r.prepare(request)
        with contextlib.suppress(AttributeError, OSError): request.transport.get_extra_info("socket").setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1 << 16)      # or the system keeps minutes of music for a window that has stopped listening
        ear: asyncio.Queue = asyncio.Queue(round((AHEAD + PATIENCE) / BEAT))
        try:
            async with self._hands:
                if self.now and not self._deck:
                    try: await self._play(self.stations[self.now["station"]], self.now["style"])
                    except Oops as e: self._broken(str(e))
                if not self.now: return r
                for piece in self._recent: ear.put_nowait(piece)
                self._ears.add(ear)
            while (piece := await ear.get()) is not None: await r.write(piece)
        except ConnectionError: pass                        # the window closed
        finally: self._ears.discard(ear)
        return r

    # ---- where it runs --------------------------------------------------------------------
    def _env(self) -> dict[str, str]:
        """A home of its own under the ship's cache, no sound card, and nothing of the captain's."""
        home = self.ark.paths.cache / "radio"; home.mkdir(parents=True, exist_ok=True)
        return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", "HOME": str(home), **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("CONFIG", "CACHE", "DATA", "STATE")}, "JUNGLEKIT_BANK_DIR": str(home / "bank"),
                "PYTHONPYCACHEPREFIX": str(home / "pyc"), "STASISKIT_OFFLINE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}

    async def _find_python(self) -> str:
        """The ship itself needs no NumPy, the music does. Any Python that has it will do."""
        if self._python: return self._python
        for p in dict.fromkeys(filter(None, (self.ark.config.get("radio", {}).get("python"), sys.executable, shutil.which("python3"), "/usr/bin/python3"))):
            try: probe = await asyncio.create_subprocess_exec(p, "-P", "-c", "import numpy", env=self._env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError: continue
            if await probe.wait() == 0: self._python = p; return p
        raise Oops("The music needs NumPy, and no Python on this computer has it. (package: numpy)")
