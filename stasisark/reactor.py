"""The one GPU, and good manners about it.

The card belongs to the captain. The ship borrows it only when it may, only when there is
room, for one mind at a time, and puts everything back. It never pushes out a model that it
did not load and never stops a server that it did not start.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shlex
import shutil
import signal
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Awaitable, Callable, Coroutine

from . import words
from .config import Endpoint, Mind
from .endpoints import SERVERS, EndpointError, Model

log = logging.getLogger("ark.reactor")
LEFT = "reactor:left"                   # where the store keeps what we have on the card
IDLE = 600                              # seconds until a mind that nobody uses is put away
PATIENCE = 150                          # after this long in the queue she goes before the one whose mind is loaded
WAIT = 480                              # after this long she gives up for now
CONTEXT = 32768                         # tokens to load a mind with, when her file does not say
SMALL = 16000                           # with room for less than this a day is over before it has begun
WORKING = 70                            # per cent: something else is using the card in earnest
POLITE = 7                              # seconds a server of ours has to stop; the whole ship has twelve

# Run in front of a server, so that it stops too if the ship is ever killed without a goodbye.
FOLLOW = "import ctypes, os, sys; ctypes.CDLL(None).prctl(1, 15); os.execvp(sys.argv[1], sys.argv[1:])"


class ReactorBusy(Exception):
    """She cannot have the card now. The message says why, and what would help."""


@dataclass(slots=True)
class Card:
    free: int = 0                       # megabytes
    total: int = 0                      # 0: we cannot see it
    load: int = 0                       # per cent


@dataclass(slots=True)
class Ours:
    """A model that the ship itself put on the card."""
    endpoint: str
    model: str
    instance: str
    before: int                         # megabytes that were free without it
    mb: int = 0                         # what it takes
    up: bool = False                    # seen on the card


@dataclass(slots=True, eq=False)
class Waiting:
    who: str
    mind: Mind | None
    since: float
    turn: asyncio.Future


@dataclass(slots=True)
class Server:
    """A server program that the ship itself started."""
    process: asyncio.subprocess.Process
    argv: list[str]
    woke_daemon: bool = False           # LM Studio's helper was not there before, so it goes too


def absent(e: Endpoint) -> str:
    """Her server cannot be started because it is not on this computer. As a sentence, or nothing."""
    first = os.path.expanduser((shlex.split(e.start) or [""])[0])
    return "" if shutil.which(first, path=_env()["PATH"]) else f"{SERVERS[e.kind]} is not where the ship looks for it ({first} is missing). If you have it somewhere else, ark.toml can say so: `start`, under endpoints.{e.id}."


async def look_at_card() -> Card:
    """What nvidia-smi says right now."""
    try: p = await asyncio.create_subprocess_exec("nvidia-smi", "--query-gpu=memory.free,memory.total,utilization.gpu", "--format=csv,noheader,nounits", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError: return Card()
    try: out, _ = await asyncio.wait_for(p.communicate(), 5)
    except TimeoutError: p.kill(); return Card()
    numbers = [int(n) if n.strip().isdigit() else 0 for n in out.decode().partition("\n")[0].split(",")]
    return Card(*numbers) if len(numbers) == 3 else Card()


class Reactor:
    Busy = ReactorBusy

    def __init__(self, ark, card=look_at_card):
        self.ark, self._card = ark, card
        self.opened = False             # the captain pressed start, in this run of the ship
        self.lent = False               # the captain wants the card back
        self.holder: str | None = None
        self.since = 0.0
        self.queue: list[Waiting] = []
        self.ours: Ours | None = None
        self.servers: dict[str, Server] = {}
        self.card = Card()
        self.seen: dict[str, list[Model] | EndpointError] = {}
        self.seen_at = 0.0
        self.note = ""                  # what is happening right now, for the panel
        self.worked = 0.0               # when one of ours last used the card
        self._sour: dict[tuple[str, str], tuple[float, str]] = {}       # what would not load, until when we leave it alone, and why
        self._depth, self._lock, self._changing = 0, asyncio.Lock(), False
        self._cancel_holder: Callable[[], Awaitable[None]] | None = None
        self._tasks: set[asyncio.Task] = set()

    # ---- the captain's buttons ------------------------------------------------------
    def open(self) -> None:
        """Start: the local minds may have the card, for this run of the ship."""
        self.opened, self.lent, self.seen_at = True, False, 0.0
        self._sour.clear(); self._glance()

    async def give_back(self) -> None:
        """The captain wants the card. What the ship put there goes now, and nothing comes back until `open`."""
        self.lent, self.opened = True, False
        for w in self.queue:
            if not w.turn.done(): w.turn.set_exception(ReactorBusy(self._shut()))
        self.queue.clear()
        mind = getattr(self.ark.seats.get(self.holder), "mind", None)
        if self._cancel_holder:
            with contextlib.suppress(Exception): await self._cancel_holder()
        if mind: await mind.interrupt()
        for _ in range(50):             # five seconds to put down her pen
            if not self.holder or self._lock.locked(): break
            await asyncio.sleep(.1)
        await self._put_back()

    async def close(self) -> None:
        """The ship stops. Leave the card the way we found it."""
        self.lent, self.opened = True, False
        tasks = list(self._tasks)
        for t in tasks: t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self._put_back()
        self.seen_at = float("inf")     # no more looking

    @property
    def mode(self) -> str: return {True: "auto", False: "off"}.get(m := self.ark.config["reactor"], m)

    @property
    def status(self) -> dict[str, Any]:
        self._glance()
        there = next((m.id for rows in self.seen.values() if isinstance(rows, list) for m in rows if m.loaded), None)
        return {"holder": self.holder, "model": self.ours.model if self.ours else there, "free_mb": self.card.free, "total_mb": self.card.total, "queue": [w.who for w in self.queue],
                "mode": self.mode, "why": self._why(), "open": self.opened}

    def _why(self) -> str:
        if self.note or self.mode == "off": return self.note or self._shut()
        if self.lent: return "The card is yours. The local minds sleep until you press start."
        if self.holder and self._lock.locked(): return words.flow(f"Getting {words.whose(self._name(self.holder))} mind ready.")
        if self.holder: return f"{self._name(self.holder)} {'are' if getattr(getattr(self.ark.seats.get(self.holder), 'file', None), 'bodies', 1) > 1 else 'is'} thinking."
        if self.ours: return f"Warm, with {self.ours.model} on it. It is put away after ten quiet minutes."
        if not self.opened and self.mode != "auto": return "Cold. The ship loads nothing until you press start. A model that you load yourself is used as it is."
        said = [self._judge(s.file.mind) for s in self.ark.seats.values() if (e := self.ark.config.endpoints.get(s.file.mind.endpoint or "")) and e.gpu]
        return said[0][1] if said and all(step == "no" for step, _ in said) else "Ready. The next one who wakes up loads her mind."

    def _name(self, who: str) -> str: return getattr(self.ark.seats.get(who), "name", who)

    # ---- may she? ---------------------------------------------------------------------
    def can_wake(self, seat) -> tuple[bool, str]:
        """Could she think now? Answered from the last look, so it may be asked every second."""
        if why := self._shut(): self._glance(); return False, why
        self._glance()
        step, why = self._judge(seat.file.mind, self._changing)
        return step != "no", why

    def wanted(self, who: str) -> bool:
        """Has somebody else waited long enough? Then whoever holds the card should come to an end."""
        now = time.time()
        return self.holder == who and now - self.since > 60 and any(now - w.since > PATIENCE for w in self.queue if w.who != who)

    def _shut(self) -> str:
        if self.mode == "off": return "The reactor is switched off in the settings, so the local minds sleep."
        if self.lent: return "The captain has the card. The local minds sleep until the reactor is started again."
        return ""

    def _judge(self, mind: Mind, changing: bool = False) -> tuple[str, str]:
        """What it takes to get her mind onto the card, going by the last look: use, load, start, or no and the reason. `changing`: one of ours is just leaving it, and how full it looks says nothing."""
        if why := self._shut(): return "no", why
        e = self.ark.config.endpoints.get(mind.endpoint or "")
        if not e or mind.endpoint not in self.seen: return "no", "The ship is still looking at the reactor." if e else f"Her address \"{mind.endpoint}\" is not in the settings."
        server, rows, may = SERVERS[e.kind], self.seen[e.id], self.opened or self.mode == "auto"
        until, why = self._sour.get((e.id, mind.model), (0, ""))
        if isinstance(rows, EndpointError):
            if rows.kind != "down": return "no", rows.sentence
            if not self.opened or not e.start: return "no", (absent(e) or f"{server} is not running. Press start on the reactor, or start it yourself.") if e.start else f"{server} is not running."
            return ("no", why) if until > time.time() else not changing and self._room(mind, None) or ("start", "")
        m = self._find(mind)
        if not m: return "no", f"{server} has no model called {mind.model}." + next((f" {SERVERS[self.ark.config.endpoints[id].kind]} has it: put `endpoint = \"{id}\"` beside `model` in ark.toml, under crew." for id, there in self.seen.items() if isinstance(there, list) and any(mind.model.lower() in (o.id.lower(), o.instance.lower()) for o in there)), " It reads its list only when it starts." if e.kind == "basalt" else "")
        if m.state == "asleep" and not self._is_ours(e.id, m): return "no", f"Her mind is asleep in {server}. Wake it there, and the ship uses it."
        if m.loaded: return ("no", f"{m.id} is loaded with room for only {m.context} tokens, and a day of hers needs {SMALL}. Load it with more, or put it away and let the ship load it.") if 0 < m.context < SMALL else ("use", "")
        if not may: return "no", "Her mind is not loaded, and the ship loads nothing unasked. Press start on the reactor, or load it yourself."
        if until > time.time(): return "no", why
        if changing: return "load", ""
        theirs = next((o for o in rows if (o.loaded or o.state in ("loading", "asleep")) and not self._is_ours(e.id, o)), None)
        if theirs and e.kind != "lmstudio": return "no", f"{server} is keeping {theirs.id} for somebody else, and the ship does not push it out."
        return self._room(mind, m) or ("load", "")

    def _room(self, mind: Mind, m: Model | None) -> tuple[str, str] | None:
        """No room, if there is none. Never closer to the edge than the settings allow."""
        c, spare = self.card, int(self.ark.config["reactor_min_free_mb"])
        if not c.total: return "no", "The ship cannot see how full the card is, because nvidia-smi does not answer. So it loads nothing by itself. Load her mind yourself, and she wakes up."
        need = int(mind.options.get("vram_mb") or (m.size_mb * 5 // 4 + 1000 if m and m.size_mb else 20_000))
        if need + spare > c.total: return "no", f"The card has {c.total / 1024:.0f} GB, and her mind needs about {(need + spare) / 1024:.0f}. A smaller one can be chosen in ark.toml, under crew: `model`, and `vram_mb` for what it takes."
        free = c.free + (self.ours.mb if self.ours else 0)
        if free - need < spare: return "no", f"Other programs are using the card: {free / 1024:.0f} of {c.total / 1024:.0f} GB are free, and she needs about {(need + spare) / 1024:.0f}."
        if c.load >= WORKING and not self.ours and time.time() - self.worked > 15: return "no", "Something else is keeping the card busy. The ship waits until it is done."
        return None

    def _find(self, mind: Mind) -> Model | None:
        """Her mind in the last list of her server."""
        rows, want = self.seen.get(mind.endpoint or ""), mind.model.lower()
        if not isinstance(rows, list): return None
        return next((m for m in rows if want and want in (m.id.lower(), m.instance.lower())), None) or (rows[0] if len(rows) == 1 and self.ark.config.endpoints[mind.endpoint].kind == "openai" else None)

    def _is_ours(self, endpoint: str, m: Model) -> bool:
        o = self.ours
        return bool(o and o.endpoint == endpoint and o.model == m.id and (not m.loaded or m.instance == o.instance))

    # ---- looking ----------------------------------------------------------------------
    async def _look(self) -> None:
        """See the card, and every server that uses it, as they are right now."""
        ids, before = [id for id, e in self.ark.config.endpoints.items() if e.gpu], self.ours
        was_up = bool(before and before.up)
        async def ask(id: str) -> list[Model] | EndpointError:
            try: return await self.ark.endpoints.models(id)
            except EndpointError as x: return x
        self.card, *rows = await asyncio.gather(self._card(), *map(ask, ids))
        for id, now in zip(ids, rows):          # the captain has started a server by hand: whatever would not load there gets another try
            if isinstance(now, list) and isinstance(self.seen.get(id), EndpointError) and id not in self.servers: self._sour = {k: v for k, v in self._sour.items() if k[0] != id}
        self.seen, self.seen_at = dict(zip(ids, rows)), time.time()
        if (o := self.ours) and isinstance(rows := self.seen.get(o.endpoint), list):
            there = any(m.loaded and self._is_ours(o.endpoint, m) for m in rows)
            if there: o.up, o.mb = True, max(o.mb, o.before - self.card.free)           # it may still grow a little after it is loaded, and what it takes is not "other programs"
            elif not there and was_up and o is before: self._ours(None)         # somebody put it away by hand
        if (left := self.ark.store.get(LEFT)) and not self.ours and isinstance(rows := self.seen.get(left["endpoint"]), list):
            self.ark.store.set(LEFT, None); server = SERVERS[self.ark.config.endpoints[left["endpoint"]].kind]
            if any(m.loaded and m.id == left["model"] for m in rows):
                self.ark.bus.emit("ship", "ark", None, text=f"{left['model']} is still loaded in {server} from last time, because the ship went down without a goodbye. The ship uses it as it is and will not put it away. You can, in {server}.", level="info")

    def _ours(self, mine: Ours | None) -> None:
        """Remember what we put on the card, on disk too, so that a crash does not leave it there in silence."""
        self.ours = mine
        self.ark.store.set(LEFT, {"endpoint": mine.endpoint, "model": mine.model} if mine else None)
        if mine: self._spawn(self._cool_down(mine), "idle")

    def _glance(self) -> None:
        """Look again now and then, in the background, as long as somebody asks."""
        if self.mode == "off":
            if (self.ours or self.servers) and not self.holder and not self._lock.locked(): self._spawn(self._put_back())
            return
        pause = 4 if self.opened or self.ours or self.holder or self.mode == "auto" else 15
        if time.time() - self.seen_at < pause or self._lock.locked() or any(t.get_name() == "look" for t in self._tasks): return
        self._spawn(self._look(), "look")

    def _spawn(self, coro: Coroutine, name: str = "reactor") -> None:
        t = asyncio.get_running_loop().create_task(coro, name=name)
        self._tasks.add(t); t.add_done_callback(self._done)

    def _done(self, t: asyncio.Task) -> None:
        self._tasks.discard(t)
        if not t.cancelled() and (x := t.exception()): log.error("the reactor stumbled", exc_info=x)

    # ---- taking turns -------------------------------------------------------------------
    @contextlib.asynccontextmanager
    async def shift(self, seat, mind: Mind):
        """Hold the card for a turn, with her mind on it. Whoever holds it already may come in again."""
        await self._arrive(seat.id, mind)
        try:
            async with self._lock: await self._warm(mind)
            try: yield
            finally: self.worked = time.time()
        finally: self._leave()

    @contextlib.asynccontextmanager
    async def compute_shift(self, seat, label: str = "compute", cancel: Callable[[], Awaitable[None]] | None = None):
        """Hold the card for an isolated GPU compute job, unloading any Ark-loaded model while it runs. Accepts a Seat or a string such as 'captain'."""
        if why := self._shut(): raise ReactorBusy(why)
        if not (self.opened or self.mode == "auto"): raise ReactorBusy("The reactor is cold. Ask the captain to press start on the reactor first.")
        who = seat.id if hasattr(seat, "id") else str(seat)
        who_name = seat.name if hasattr(seat, "name") else self.ark.name_of(who)
        reentered = self.holder == who
        mind = seat.file.mind if hasattr(seat, "file") else None
        ep = self.ark.config.endpoints.get(mind.endpoint or "") if mind else None
        restore = mind if reentered and ep and ep.gpu else None
        await self._arrive(who, None)
        try:
            async with self._lock:
                await self._look()
                if why := self._shut(): raise ReactorBusy(why)
                for id, rows in self.seen.items():
                    if not isinstance(rows, list): continue
                    e = self.ark.config.endpoints.get(id)
                    theirs = next((o for o in rows if (o.loaded or o.state in ("loading", "asleep")) and not self._is_ours(id, o)), None)
                    if theirs and e and e.kind != "lmstudio":
                        raise ReactorBusy(f"{SERVERS[e.kind]} is keeping {theirs.id} for somebody else, and the ship does not push it out.")
                if self.ours:
                    self._changing, self.note = True, f"Clearing the card for {who_name} …"
                    try:
                        await self._unload()
                        for _ in range(20):
                            await self._look()
                            if self._shut(): raise ReactorBusy(self._shut())
                            if not self.card.total or self.card.free >= int(self.ark.config["reactor_min_free_mb"]): break
                            await asyncio.sleep(.25)
                    finally:
                        self._changing, self.note = False, ""
                if why := self._shut(): raise ReactorBusy(why)
                if not self.card.total:
                    raise ReactorBusy("The ship cannot see how full the card is, because nvidia-smi does not answer. So it does not start GPU compute.")
                if self.card.load >= WORKING and time.time() - self.worked > 15:
                    raise ReactorBusy("Something else is keeping the card busy. Try again when it is free.")
            self.note, self._cancel_holder = f"{who_name}: GPU compute ({label})", cancel
            try: yield
            finally:
                self._cancel_holder, self.note, self.worked, self.seen_at = None, "", time.time(), 0.0
            if restore and not self._shut():
                async with self._lock:
                    with contextlib.suppress(ReactorBusy): await self._warm(restore)
        finally:
            self._leave()

    async def _arrive(self, who: str, mind: Mind | None) -> None:
        if self.holder == who: self._depth += 1; return
        if why := self._shut(): raise ReactorBusy(why)
        w = Waiting(who, mind, time.time(), asyncio.get_running_loop().create_future())
        self.queue.append(w); self._pass_on()
        try: await asyncio.wait_for(w.turn, WAIT)
        except BaseException as x:
            if w in self.queue: self.queue.remove(w)
            elif w.turn.done() and not w.turn.cancelled() and not w.turn.exception(): self._leave()       # it was her turn, but she is gone
            if isinstance(x, TimeoutError): raise ReactorBusy("The reactor was busy with the others all this time. She tries again later.") from None
            raise

    def _pass_on(self) -> None:
        """Who is next? Whoever's mind is on the card already, unless somebody has waited long enough."""
        self.queue = [w for w in self.queue if not w.turn.done()]
        if self.holder or not self.queue: return
        first = self.queue[0]
        if time.time() - first.since < PATIENCE: first = next((w for w in self.queue if w.mind and (m := self._find(w.mind)) and m.loaded), first)
        self.holder, self._depth, self.since = first.who, 0, time.time()
        for w in [w for w in self.queue if w.who == first.who]: self.queue.remove(w); self._depth += 1; w.turn.set_result(None)

    def _leave(self) -> None:
        self._depth -= 1
        if self._depth > 0: return
        self.holder, self.since = None, time.time()
        self._pass_on()

    async def _cool_down(self, mine: Ours) -> None:
        """Put our model away once nobody has needed it for a while."""
        while self.ours is mine:
            rest = IDLE if self.holder else self.worked + IDLE - time.time()
            if rest > 0: await asyncio.sleep(rest); continue
            async with self._lock:
                if self.ours is mine and not self.holder: await self._unload()

    # ---- the heavy lifting, one thing at a time ---------------------------------------------
    async def _warm(self, mind: Mind) -> None:
        """Get her mind onto the card, or say why not. Looks afresh before every step."""
        await self._look()
        step, why = self._judge(mind)
        if step == "start":
            try: await self._start(self.ark.config.endpoints[mind.endpoint])
            except ReactorBusy as x: self._sour[(mind.endpoint, mind.model)] = (time.time() + 900, str(x)); raise
            step, why = self._judge(mind)
        if step == "load" and self.ours:
            self._changing = True
            try:
                await self._unload()
                for _ in range(20):                                 # the server says it is gone, and the card gives the memory back a moment later
                    await self._look(); step, why = self._judge(mind)
                    if step != "no" or self._shut(): break
                    await asyncio.sleep(.25)
            finally: self._changing = False
        if step == "load": await self._load(mind)
        elif step != "use": raise ReactorBusy(why)
        if why := self._shut(): raise ReactorBusy(why)              # the captain changed their mind meanwhile

    async def _load(self, mind: Mind) -> None:
        m, before, want = self._find(mind), self.card.free, int(mind.options.get("context", CONTEXT))
        self._ours(mine := Ours(mind.endpoint, m.id, m.id, before))         # from this moment on, so that it is put away even if we are interrupted
        self.note, self.worked = f"Loading {m.id} …", time.time()
        try: mine.instance = await self.ark.endpoints.load(mind.endpoint, m.id, min(want, m.context or want))
        except EndpointError as x:
            why, server, rest = x.sentence, self.servers.get(mind.endpoint), 60 if x.kind in ("busy", "down") else 900
            await self._unload()
            if server and server.woke_daemon and "no engine" in why:            # an old helper of LM Studio, which we woke. Left alone it would sit on the address that the real one needs, and it knows no more in a quarter of an hour
                await self._stop(mind.endpoint); rest, why = float("inf"), "LM Studio's background helper has no engine that can run her mind. Open the LM Studio window and start its server there, and she wakes up."
            self._sour[(mind.endpoint, mind.model)] = (time.time() + rest, why)
            raise ReactorBusy(why) from None
        finally: self.note, self.worked = "", time.time()
        await self._look()
        if (up := self._find(mind)) and 0 < up.context < SMALL:             # a server that decides about the room by itself, as Ollama does
            why = f"Her server gives {m.id} room for only {up.context} tokens, and a day of hers needs {SMALL}. That is set where the server is started (for Ollama: OLLAMA_CONTEXT_LENGTH=32768)."
            await self._unload(); self._sour[(mind.endpoint, mind.model)] = (time.time() + 900, why); raise ReactorBusy(why)
        log.info("loaded %s on %s, %d MB", m.id, mind.endpoint, mine.mb)
        if self.card.total and self.card.free < (spare := int(self.ark.config["reactor_min_free_mb"])): log.warning("only %d MB of the card are free with %s on it, and the settings ask for %d", self.card.free, m.id, spare)

    async def _unload(self) -> None:
        """Take our model off the card, and be sure that it is gone."""
        mine, asked = self.ours, False
        for _ in range(60):
            try:
                m = next((m for m in await self.ark.endpoints.models(mine.endpoint) if self._is_ours(mine.endpoint, m)), None)
                if not m or not (m.loaded or m.state == "loading"): break
                if m.loaded and not asked: await self.ark.endpoints.unload(mine.endpoint, mine.instance); asked = True; continue
            except EndpointError as x:
                if x.kind == "down": break                          # the server is gone, and the model with it
            await asyncio.sleep(.5)                                 # still loading, or in the middle of its last word
        else: log.warning("%s would not leave the card", mine.model)
        if self.ours is mine: self._ours(None)
        self.seen_at, self.worked = 0.0, time.time()

    async def _start(self, e: Endpoint) -> None:
        """Start the server the way the captain would, in a group of its own, and remember that it was us."""
        argv, out = [os.path.expanduser(w) for w in shlex.split(e.start)], self.ark.paths.logs / f"{e.id}.log"
        if no := absent(e): raise ReactorBusy(no)
        failed = f"{SERVERS[e.kind]} could not be started. What it said is in {str(out).replace(str(Path.home()), '~')}."
        self.note = f"Starting {SERVERS[e.kind]} …"
        woke, before = e.kind == "lmstudio" and not _running("llmster", "lm-studio"), self.card.free
        try:
            with out.open("ab") as f:
                p = await asyncio.create_subprocess_exec(sys.executable, "-I", "-c", FOLLOW, *argv, stdin=asyncio.subprocess.DEVNULL, stdout=f, stderr=asyncio.subprocess.STDOUT, start_new_session=True, env=_env())
            self.servers[e.id] = Server(p, argv, woke)
            for _ in range(360):
                await asyncio.sleep(.5)
                await self._look()
                rows = self.seen.get(e.id)
                if e.id not in self.servers: raise ReactorBusy(self._shut() or failed)         # stopped while it was starting
                if isinstance(rows, list) and not any(m.state in ("loading", "starting") for m in rows):
                    self.worked = time.time()
                    if m := next((m for m in rows if m.loaded), None): self._ours(Ours(e.id, m.id, m.instance, before, max(0, before - self.card.free), True))       # some load one by themselves
                    return
                if p.returncode: break
            await self._stop(e.id)
            raise ReactorBusy(failed)
        finally: self.note = ""

    async def _stop(self, id: str) -> None:
        """Stop a server that we started. Politely first."""
        s = self.servers.pop(id)
        if self.ours and self.ours.endpoint == id: self._ours(None)
        if s.process.returncode is None:
            for sig, patience in ((signal.SIGTERM, POLITE), (signal.SIGKILL, 2)):
                with contextlib.suppress(ProcessLookupError): os.killpg(s.process.pid, sig)
                with contextlib.suppress(TimeoutError): await asyncio.wait_for(s.process.wait(), patience); break
        elif self.ark.config.endpoints[id].kind == "lmstudio" and not s.process.returncode:     # its server lives in a helper, not in what we started
            for words in (["server", "stop"], *([["daemon", "down"]] if s.woke_daemon else [])):
                p = await asyncio.create_subprocess_exec(s.argv[0], *words, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL, env=_env())
                with contextlib.suppress(TimeoutError): await asyncio.wait_for(p.wait(), 5)
        with contextlib.suppress(ProcessLookupError, PermissionError): os.killpg(s.process.pid, signal.SIGKILL)       # whatever stayed behind in its group

    async def _put_back(self) -> None:
        """Servers of ours first, because everything they hold goes with them. A helper has to be told, model by model."""
        for id in [id for id, s in self.servers.items() if s.process.returncode is None]: await self._stop(id)
        async with self._lock:
            self.note = "Putting everything away …" if self.ours or self.servers else ""
            try:
                if self.ours: await self._unload()
                for id in list(self.servers): await self._stop(id)
            finally: self.note, self.seen_at = "", 0.0


def _env() -> dict[str, str]:
    """Ours, and the place where LM Studio keeps its `lms`, which a ship started from the desktop does not know."""
    return {**os.environ, "PATH": os.pathsep.join([os.environ.get("PATH", os.defpath), os.path.expanduser("~/.lmstudio/bin")])}


def _running(*names: str) -> bool:
    """Is one of these programs up already?"""
    for p in Path("/proc").glob("[0-9]*/comm"):
        with contextlib.suppress(OSError):
            if p.read_text().strip() in names: return True
    return False
