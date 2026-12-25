"""Watching something together.

The film plays in the captain's window. The girls get what there was to see and hear a
little before the captain does, so that a remark lands when the moment does. Most of
watching together is saying nothing, so only one of them is asked at a time.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time

from . import words
from .seat import Seat, Turn

log = logging.getLogger("ark.show")
AHEAD = 14                              # seconds of film they may see before the captain does
EVERY = {"calm": (70, 130), "easy": (35, 80), "lively": (18, 40)}

WATCHING = """{news}You are in the cinema and "{title}" is on{by}. {perceived}
This is {start} to {end}. {marked}
{captions}
If something in it makes you want to say a few words, say them, the way people whisper in a cinema. Otherwise write only … and keep watching."""


class Show:
    def __init__(self, ark, rng: random.Random | None = None):
        self.ark, self.rng = ark, rng or random.Random()
        self.seen: dict[str, float] = {}        # how far into the film each girl has been told
        self.task: asyncio.Task | None = None
        ark.bus.listen(self._heard)

    def _heard(self, ev) -> None:
        if ev.type != "watch": return
        if ev.data.get("action") == "start":
            self.seen.clear()
            if self.task is None or self.task.done(): self.task = self.ark.spawn(self._run(), "show")
        elif ev.data.get("action") == "seek": t = float(ev.data.get("t") or 0); self.seen = {k: t for k in self.seen}

    def audience(self) -> list[Seat]: return [s for s in self.ark.seats.values() if s.room == "cinema" and s.up]

    async def _run(self) -> None:
        last: str | None = None
        while (now := self.ark.cinema.now):
            lo, hi = EVERY[self.ark.clock.pace]
            await asyncio.sleep(self.rng.uniform(lo, hi))
            if not (now := self.ark.cinema.now) or not now["playing"] or self.ark.quiet: continue
            free = [s for s in self.audience() if not s.busy and self.ark.clock.can_talk(s)]
            if not free: continue
            seat = self.rng.choices(free, [s.file.talkative * (.3 if s.id == last else 1) + .05 for s in free])[0]
            last = seat.id
            await self._ask(seat, now)
        for s in self.audience(): s.do("idle")

    async def _ask(self, seat: Seat, now: dict) -> None:
        t, start = now["t"], self.seen.get(seat.id, max(0, now["t"] - 45))
        end = t + AHEAD
        if end - start < 8: return
        m = self.ark.cinema.moment(max(start, end - 90), end)
        self.seen[seat.id] = end
        item = now["item"]
        news = seat.catch_up()
        text = WATCHING.format(news=f"{news}\n" if news else "", title=item.title, by=f", by {item.by}" if item.by else "", perceived=now.get("perceived", ""), start=stamp(m.t0), end=stamp(m.t1), marked=words.MARKED, captions="\n".join(x for x in (m.captions or "(Nobody speaks.)", getattr(m, "note", "")) if x))
        due = time.monotonic() + max(0, AHEAD - 6)

        async def hold() -> bool:
            """Wait until the film is where she thinks it is. If it stopped or jumped, let it go."""
            await asyncio.sleep(max(0, due - time.monotonic()))
            c = self.ark.cinema.now
            return bool(c and c["id"] == now["id"] and c["playing"] and abs(c["t"] - end) < 30)
        seat.do("watching", item.title)
        try:
            async with self.ark.clock.mind_for(seat, talk=True): await seat.take(Turn("watch", text, m.frames, effort="low", speak=True, hold=hold))
        except self.ark.clock.NotNow as e: log.info("%s misses a bit: %s", seat.id, e)
        if seat.up and seat.room == "cinema": seat.do("watching", item.title)


def stamp(t: float) -> str: t = int(max(0, t)); return f"{t // 60}:{t % 60:02d}"
