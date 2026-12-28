"""Time aboard: who is up, whose moment it is, and when the day ends.

A day of hers (a watch) is one conversation with her mind: she wakes to a page of her own
notes, lives a while, writes her diary and sleeps. Starting fresh does more for a mind than
any amount of good advice, so days are short.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
import time

from . import hand, memory, places, words
from .reason import reason
from .seat import Seat, Turn

log = logging.getLogger("ark.clock")
PACE = {"calm": (8, 20), "easy": (2.5, 8), "lively": (.6, 2.5)}        # minutes between moments
UP = {"calm": 2, "easy": 3, "lively": 5}                                  # junior crew up at once: so many at home on the card, and as many who think elsewhere
NAP = (25, 80)                                                             # minutes asleep after a day


class NotNow(Exception):
    """She cannot think at the moment. The message says why in a sentence."""


class Clock:
    NotNow = NotNow

    def __init__(self, ark, rng: random.Random | None = None):
        self.ark, self.rng = ark, rng or random.Random()
        self.running: dict[str, asyncio.Task] = {}
        self.retry: dict[str, float] = {}               # when to try again to reach somebody
        self.breath: dict[str, tuple[float, str]] = {}  # harness → (until, sentence) when a plan ran dry
        self.asked_for: dict[str, tuple[str, str]] = {} # who wants her up, and what they said
        self.barred: dict[str, str] = {}                # the last reason given why somebody could not wake
        self.offered: dict[str, float] = {}
        self.sent: dict[str, tuple] = {}                # who was sent to bed in the middle of something, and goes when she has finished
        self.gate = asyncio.Semaphore(4)                # minds thinking at the same time
        ark.bus.listen(self._heard)

    def _heard(self, ev) -> None:
        """The captain is back. Whoever has slept enough stirs, one after the other, and whoever sat about finds something to do."""
        if ev.type != "captain" or ev.data.get("action") != "board": return
        now = time.time(); self.sent = {who: x for who, x in self.sent.items() if x[0] != words.GONE}
        for s in self.ark.seats.values():
            if s.state == "asleep" and s.until and s.until > now and now - (s.slept or 0) > 600 and self.reachable(s)[0]:
                s.until = min(s.until, now + self.rng.uniform(5, 240))
            elif s.state == "awake": s.free_at = min(s.free_at, now + self.rng.uniform(10, 180))

    # ---- may she? ---------------------------------------------------------------
    def allowed_alone(self) -> bool:
        """Does life go on by itself right now?"""
        return not self.ark.quiet and (self.ark.captain.aboard or self.ark.config["when_window_closes"] == "sail")

    def reachable(self, seat: Seat) -> tuple[bool, str]:
        mind = seat.file.mind
        until, why = self.breath.get(self._plan(seat), (0, ""))
        if until > time.time(): return False, why
        if mind.harness != "loop": return True, ""
        e = self.ark.config.endpoints.get(mind.endpoint or "")
        if not e: return False, f"{seat.they.her.capitalize()} address \"{mind.endpoint}\" is not in the settings."
        if e.kind == "openrouter":
            if not e.key(): return False, f"{seat.they.she.capitalize()} need{seat.they.s} an OpenRouter key. The bridge has a place for it."
            if self.ark.endpoints.booked() >= float(self.ark.config["openrouter_daily_usd"]): return False, f"Today's OpenRouter money is spent. {seat.they.she.capitalize()} sleep{seat.they.s} until tomorrow."
        if e.gpu:
            ok, why = self.ark.reactor.can_wake(seat)
            if not ok: return False, why
        return True, ""

    def can_talk(self, seat: Seat) -> bool: return seat.up and self.reachable(seat)[0]

    @staticmethod
    def _plan(seat: Seat) -> str: return seat.file.mind.endpoint or seat.file.mind.harness

    def at_home(self, seat: Seat) -> bool:
        """Does she think on this computer's own card?"""
        e = self.ark.config.endpoints.get(seat.file.mind.endpoint or "")
        return bool(e and e.gpu)

    def daily_turns_left(self, seat: Seat) -> bool:
        """Daily autonomous turn budget. Answering somebody never counts, nor does a local mind while the captain is aboard."""
        if self.at_home(seat) and self.ark.captain.aboard: return True
        used = sum(self.ark.store.spent(seat.id, k)["turns"] for k in ("free", "alarm"))
        cap = self.ark.config["own_turns_a_day"] if self.ark.captain.aboard else self.ark.config["watches_a_day_alone"] * 8
        return used < cap

    def has_headroom(self, seat: Seat) -> bool:
        """Is her plan still below the captain's reserve?"""
        if self.at_home(seat) and self.ark.captain.aboard: return True
        reserve = float(self.ark.config["headroom"])
        if reserve <= 0: return True
        now = time.time()
        if self.ark.config.get("headroom_window") == "short":
            windows = [a for k, a in seat.allowances.items() if k != "week"]
            if not windows and seat.allowance and seat.allowance.get("window") != "week": windows = [seat.allowance]
        else:
            windows = [seat.allowance] if seat.allowance else []
            for a in seat.allowances.values():
                if a is not seat.allowance: windows.append(a)
        for a in windows:
            if a and a["used"] >= 1 - reserve and (not a.get("resets_at") or a["resets_at"] > now): return False
        return True

    def own_turns_left(self, seat: Seat) -> bool:
        """Only what she starts herself is counted. Answering somebody never is, and neither is a mind at home while the captain is there."""
        return self.daily_turns_left(seat) and self.has_headroom(seat)

    @contextlib.asynccontextmanager
    async def mind_for(self, seat: Seat, talk: bool = False):
        """Everything a turn needs before it can start: a free slot, and the reactor for a local mind."""
        ok, why = self.reachable(seat)
        if not ok: raise NotNow(why)
        async with contextlib.AsyncExitStack() as stack:
            if not talk and not self.at_home(seat): await stack.enter_async_context(self.gate)      # at home the card is the gate
            if self.at_home(seat):
                try: await stack.enter_async_context(self.ark.reactor.shift(seat, seat.file.mind))
                except self.ark.reactor.Busy as x: raise NotNow(str(x)) from None
            yield

    # ---- the tick ---------------------------------------------------------------
    async def run(self) -> None:
        was, mono = time.time(), time.monotonic()
        while True:
            now, m = time.time(), time.monotonic(); by = now - was - (m - mono); was, mono = now, m
            try:
                if abs(by) > 60: self.ark.jumped(by, now)
                self.tick(now)
            except Exception: log.exception("the clock stumbled")
            await asyncio.sleep(1)

    def shift(self, by: float) -> None:
        """The wall clock jumped. What was due in three minutes is still due in three minutes."""
        self.retry = {k: v if k.startswith("n:") else v + by for k, v in self.retry.items()}
        if by < 0: self.breath = {k: (until + by, why) for k, (until, why) in self.breath.items()}

    def tick(self, now: float) -> None:
        for who, task in list(self.running.items()):
            if task.done(): del self.running[who]
        if self.ark.quiet: return
        alone = self.allowed_alone()
        for seat in self.ark.seats.values():
            if seat.id in self.running or seat.busy: continue
            try: self._see_to(seat, now, alone)
            except Exception: log.exception("the clock stumbled over %s", seat.id)          # and goes on with the next one

    def _see_to(self, seat: Seat, now: float, alone: bool) -> None:
        if not seat.up:
            if alone and self._should_wake(seat, now): self._start(seat, self.wake(seat))
        elif self.retry.get(seat.id, 0) > now: return                                  # something fell over a moment ago
        elif seat.id in self.sent: self._start(seat, self.bedtime(seat, *self.sent.pop(seat.id)))
        elif seat.alarm and seat.alarm["at"] <= now and self.reachable(seat)[0]: self._start(seat, self.ring(seat))
        elif not alone: return
        elif seat.state == "resting":
            if seat.until and seat.until <= now: seat.set_state("awake"); seat.do("idle"); seat.free_at = now
        elif seat.tired >= 1:
            if not seat.captain_is_here() or (seat.mind and seat.mind.usage.full > .9): self._start(seat, self.bedtime(seat))      # never leave in the middle of a visit
        elif seat.free_at <= now and self.reachable(seat)[0] and not self._in_talk(seat):
            if self.own_turns_left(seat): self._start(seat, self.moment(seat))
            elif not self.daily_turns_left(seat) and not seat.captain_is_here(): self._start(seat, self.bedtime(seat, "It has been a full day."))       # better than sitting there like a statue
            else: seat.free_at = now + 60                                       # paused for plan headroom: stay awake to talk without starting new solo moments

    def _start(self, seat: Seat, coro, last: bool = False) -> None: self.running[seat.id] = self.ark.spawn(self._caught(seat, coro, last), f"seat:{seat.id}")

    async def _caught(self, seat: Seat, coro, last: bool = False) -> None:
        """Whatever falls over in a turn of hers, the next one does not begin a second later. `last`: this was the way out of such trouble, and there is no other."""
        try: await coro
        except Exception as e:
            log.exception("%s's turn fell over", seat.id)
            self.running.pop(seat.id, None); self.retry[seat.id] = seat.free_at = max(seat.free_at, time.time() + 60)
            if last: return          # `trouble` would only begin it again, at once and without end, as long as the disk is full
            self.trouble(seat, f"Something in the ship went wrong ({type(e).__name__}: {reason(e)})."); self.retry[seat.id] = seat.free_at

    def _in_talk(self, seat: Seat) -> bool:
        sc = self.ark.floor.scenes.get(seat.room)
        return bool(sc and (sc.queue or (sc.task and not sc.task.done())))

    def _should_wake(self, seat: Seat, now: float) -> bool:
        if self.retry.get(seat.id, 0) > now: return False
        rings = bool(seat.alarm and seat.alarm["at"] <= now)                      # her alarm wakes her, whoever sent her to bed and however many are up
        if seat.state == "asleep" and seat.until and seat.until > now and not rings and seat.id not in self.asked_for: return False      # first of all: what is in the way for a moment is nothing to her, and she still knows until when she sleeps
        ok, why = self.reachable(seat)
        if not ok: self._bar(seat, why); self.retry[seat.id] = now + 5; return False
        if seat.id in self.asked_for: return True
        if not self.own_turns_left(seat): self.retry[seat.id] = now + 30; self._unbar(seat); return False                 # nothing left of today. Somebody can still call her
        if seat.file.senior or rings: return True
        # Those at home and those elsewhere are counted apart: they do not use the same thing, and neither should keep the other in bed.
        up = [s for s in self.ark.seats.values() if not s.file.senior and self.at_home(s) == self.at_home(seat) and (s.up or s.id in self.running)]
        if len(up) < UP[self.pace]: return True
        t = seat.they; self._unbar(seat, f"Enough of the junior crew are up already, so {t.she} sleep{t.s} on. Ring {t.her} bell, and {t.she} get{t.s} up too.")
        return False

    def _bar(self, seat: Seat, why: str) -> None:
        """She cannot wake just now, and her pod says why."""
        self.barred[seat.id] = why; seat.set_state("asleep" if seat.boarded else "stasis", None, why)

    def _unbar(self, seat: Seat, why: str = "") -> None:
        """What kept her from waking is over, so nobody should read it any more. `why`: what is true instead."""
        if seat.why and seat.why == self.barred.get(seat.id) or not seat.boarded and not seat.fault: self._bar(seat, why)

    @property
    def pace(self) -> str: return self.ark.config["pace"] if self.ark.config["pace"] in PACE else "easy"

    def pause_after(self, seat: Seat) -> float:
        lo, hi = PACE[self.pace]
        return self.rng.uniform(lo, hi) * 60 * (1 if self.ark.captain.aboard else 4)

    # ---- the day ----------------------------------------------------------------
    async def wake(self, seat: Seat) -> None:
        """Up she gets: from her notes if she slept, or for the first time ever."""
        by, said = self.asked_for.pop(seat.id, ("", ""))
        first, ark = not seat.boarded, self.ark
        self._unbar(seat)
        if not by:
            await asyncio.sleep(self.rng.uniform(.2, 2.5))                # nobody wakes in step
            if self.ark.quiet: return
        try:
            async with self.mind_for(seat, talk=by == "captain"):
                if not await seat.open_mind():
                    self.retry[seat.id] = time.time() + 300
                    seat.set_state("stasis" if first else "asleep", None, seat.why)
                    if by == "captain": ark.bus.emit("ship", "ark", ark.captain.room, text=f"{seat.name} cannot wake just now. {seat.why}", level="warn", about=seat.id)
                    return
                if not seat.told: ark.doors.open(seat.id, left=True)      # a new day, and she would not know that she had shut it. Whoever knocked while she slept has gone. In the middle of a day it stays as it was
                by, said = both((by, said), self.asked_for.pop(seat.id, ("", "")))      # called while she was still stretching, perhaps once more
                text = seat.waking_words(); seat.told, seat.kept = True, False
                seat.woke = time.time(); seat.set_state("awake"); seat.do("idle")
                if by == "captain" and ark.captain.aboard:
                    came = ark.captain.room == seat.room or seat.go(ark.captain.room); ark.captain.spoke = time.time()
                    here = f"So here you are in {places.name(ark, seat.room, seat.id)}, hair still a mess." if came else "There is a shut door between you, so you are still in your cabin, and what you write is heard over there."
                    quoted = f': "{said}"' if said else "."
                    turn = Turn("talk", f"{text}\n\n{ark.captain.Called} is calling you{quoted} {here} Answer first, in a sentence or two; the day can wait.", speak=True, effort="low", heard_in=None if came else lambda: ark.captain.room)
                else:
                    if by: text += f"\n\n{ark.name_of(by)} woke you" + (f': "{words.quoted(said)}"' if said else ".")
                    turn = Turn("first" if first else "wake", text)
                report = await seat.take(turn)
                if report.reason in ("end", "stopped") and first:
                    seat.boarded = time.time(); seat.save()
                    ark.bus.emit("ship", "ark", seat.room, text=f"{seat.name} came aboard.", level="info", about=seat.id, boarded=True)
        except NotNow as e:
            self.retry[seat.id] = time.time() + 60; self._bar(seat, str(e))
            if by == "captain": ark.bus.emit("ship", "ark", ark.captain.room, text=f"{seat.name} cannot wake just now. {e}", level="info", about=seat.id)
            return
        seat.free_at = time.time() + self.pause_after(seat) * (.25 if first else .6)

    async def moment(self, seat: Seat) -> None:
        """Her own time."""
        alone = not seat.captain_is_here()
        try:
            async with self.mind_for(seat):
                cards = await hand.deal(self.ark, seat, self.rng); seat.at_hand = self.ark.tools.named_in(cards)
                await seat.take(Turn("free", words.FREE.format(news=_news(seat), hand="\n".join(f"- {c}" for c in cards))))
        except NotNow as e:
            seat.free_at = time.time() + 120; log.info("%s waits: %s", seat.id, e); return
        came = alone and seat.captain_is_here() and seat.room != "chapel"          # while she was busy, and she did not look up
        if seat.state == "awake": seat.free_at = max(seat.free_at, time.time() + (self.rng.uniform(4, 15) if came else self.pause_after(seat)))

    async def ring(self, seat: Seat) -> None:
        alarm, seat.alarm = seat.alarm, None
        seat.save()
        if seat.state == "resting": seat.set_state("awake")
        due = alarm.get("due", alarm["at"]); late = time.time() - due
        rings = f"Your alarm rings, {words.span(late)} late: it was set for {words.by(due)}, and then you were asleep or busy, or the ship was switched off." if late > 300 else "Your alarm rings."
        try:
            async with self.mind_for(seat): await seat.take(Turn("alarm", f"{_news(seat)}{rings} You set it for: {alarm['why'] or 'no particular reason'}."))
        except NotNow: seat.alarm = {**alarm, "at": time.time() + 120, "due": due}; seat.save(); return
        seat.free_at = max(seat.free_at, time.time() + self.pause_after(seat))

    async def bedtime(self, seat: Seat, why: str = "", minutes: float | None = None, shown: str | None = None) -> None:
        """Diary, then lights out. The next day starts from what she wrote. `shown`: why, as the others may know it."""
        seat.go(seat.cabin); alone, since, before = not self.ark.captain.aboard, time.time(), seat.thought
        try:
            async with self.mind_for(seat): how = (await seat.take(Turn("bed", (f"({why})\n" if why else "") + words.BED.format(news=_news(seat))))).reason
        except NotNow as e: how, why = "out of reach", why or str(e)
        blank = not self._page(seat, since); kept = blank and self._cut_short(seat, how)
        if blank and not kept: memory.last_words(self.ark, seat, before)
        if seat.up: await self.lights_out(seat, self._nap(alone, minutes), why if shown is None else shown, kept)

    def _page(self, seat: Seat, since: float) -> bool: return bool(self.ark.store.row("select 1 from diary where who=? and ts>=?", seat.id, since))

    def _cut_short(self, seat: Seat, how: str) -> bool:
        """She could not write, because her mind was out of reach or the ship was closed. Only a conversation that is full does not go on tomorrow."""
        return how in ("out of reach", "limit", "stopped") or how == "error" and not (seat.mind and seat.mind.usage.full > .9)

    def _nap(self, alone: bool = False, minutes: float | None = None) -> float | None:
        """Seconds of sleep after a day of hers. `alone`: the captain was away when she went to bed, and does not come back to a sleeping crew.
        On a ship that sails on without a captain the nights are so long that there are `watches_a_day_alone`. None: the ship goes to sleep as well."""
        if self.ark.captain.aboard: return self.rng.uniform(5, 240) if alone else (minutes or self.rng.uniform(*NAP)) * 60
        if not self.allowed_alone(): return None
        c = self.ark.config; return max(NAP[1], 1440 / max(1, c["watches_a_day_alone"]) - c["watch_minutes"]) * self.rng.uniform(.8, 1.2) * 60

    async def lights_out(self, seat: Seat, seconds: float | None, why: str = "", kept: bool = False) -> None:
        """`kept`: there is no page about this day yet, and that was not her doing. It is not over: she goes on with it when she wakes."""
        self.sent.pop(seat.id, None)
        if seconds and seat.alarm: seconds = max(60, min(seconds, seat.alarm["at"] - time.time()))
        seat.kept = kept and seat.told and seat.session is not None
        seat.slept, seat.woke, seat.recent = time.time(), None, []; seat.lately.clear(); seat.show("blank")       # yesterday's screen is nobody's business tomorrow
        seat.set_state("asleep", time.time() + seconds if seconds else None, why)      # before anything is closed, so that nothing that waited in line is still put to her
        self.ark.doors.night(seat); await seat.close_mind(forget=not kept)

    def turn_in(self, seat: Seat, how: str = "end") -> None:
        """She went to bed by herself."""
        seconds, seat.bed = seat.bed, None
        self._start(seat, self.lights_out(seat, seconds or self._nap(), kept=not self._page(seat, seat.woke or 0) and self._cut_short(seat, how)))          # so that nobody wakes her before her day is put away

    # ---- things that happen to her day --------------------------------------------
    def rest(self, seat: Seat, minutes: float, why: str = "") -> None:
        seat.set_state("resting", time.time() + minutes * 60, why); seat.do("resting", why)
        seat.free_at = time.time() + minutes * 60

    def sleepy(self, seat: Seat) -> None:
        seat.woke = min(seat.woke or time.time(), time.time() - self.ark.config["watch_minutes"] * 60)

    def rested_from_talk(self, seat: Seat) -> None:
        seat.free_at = max(seat.free_at, time.time() + self.rng.uniform(25, 90))

    def call_up(self, who: str, by: str = "captain", said: str = "") -> tuple[bool, str]:
        """Somebody wants her awake."""
        seat = self.ark.seats[who]; ok, why = self.reachable(seat)
        if seat.up and ok:
            if by == "captain" and self.ark.doors.alone(seat) and self.ark.doors.bars("captain", seat.cabin): return True, self.ark.doors.knock("captain", who, said)
            if seat.state == "resting": seat.set_state("awake"); seat.free_at = time.time() + 5
            if said: seat.news.append(f"{words.clock()} ({self.ark.captain.Called if by == 'captain' else self.ark.name_of(by)} asked you to get up: \"{words.quoted(said)}\")")
            return True, f"{seat.name} is up."
        if not ok:
            self.ark.bus.emit("ship", "ark", seat.cabin, text=why, level="info", about=who)
            return False, why
        self.retry.pop(who, None); self.asked_for[who] = both(self.asked_for.get(who, ("", "")), (by, said)); seat.until = None
        if who not in self.running: self._start(seat, self.wake(seat))
        return True, f"{seat.name} is waking up."

    def send_to_bed(self, seat: Seat, why: str = "", minutes: float | None = None, shown: str | None = None) -> None:
        """Diary and lights out, as soon as she has finished what she is doing."""
        if not seat.up: return
        if seat.turn and seat.turn.kind == "bed":                # she is on her way. A good night is kept for the morning, and the ship's own notice is not
            if why and why != words.GONE and not any(why in n for n in seat.news): seat.news.append(f"{words.clock()} ({why})")
            return
        if seat.busy or seat.id in self.running: self.sent.setdefault(seat.id, (why, minutes, shown)); return         # she finishes what she is doing first, and at bedtime she hears who sent her
        self._start(seat, self.bedtime(seat, why, minutes, shown))

    def out_of_breath(self, seat: Seat, resets_at: float | None, why: str) -> None:
        """A plan ran dry. Everybody on it rests; nobody has failed."""
        now = time.time()
        until = min(max(resets_at, now + 300), now + 8 * 86400) if isinstance(resets_at, (int, float)) and resets_at else now + 1800      # this computer's clock may be ahead of theirs, and then it would seem to be over already
        said = f"{words.whose(seat.name)} plan needs a breather until {words.by(until)}."
        self.breath[self._plan(seat)] = (until, said)
        for s in self.ark.seats.values():
            if s.up and self._plan(s) == self._plan(seat): s.set_state("resting", until, "out of breath"); s.do("resting", "out of breath")
        self.ark.bus.emit("ship", "ark", None, text=said, level="info", about=seat.id)

    def trouble(self, seat: Seat, why: str) -> None:
        """Her mind stumbled. Wait a little longer each time, and tell the captain once."""
        n = self.retry.get(f"n:{seat.id}", 0) + 1
        self.retry[f"n:{seat.id}"] = n
        seat.free_at = time.time() + min(1800, 60 * 2 ** n)
        if n == 1: self.ark.bus.emit("ship", "ark", seat.room, text=f"{seat.name} lost {seat.they.her} thread: {why}", level="warn", about=seat.id)
        if n == 12: memory.last_words(self.ark, seat)          # after four hours of trying it is the conversation itself that is broken
        if n >= 4: self._start(seat, self.lights_out(seat, 1800, why, kept=n < 12), last=True)

    def fine(self, seat: Seat) -> None: self.retry.pop(f"n:{seat.id}", None)

    def looks_stuck(self, seat: Seat) -> None:
        """Three tool errors in a row: remind her, once in a while, that somebody would help. What she is stuck with is for her to tell.
        A sister only sees what one sees from across the ship, and through a shut door not even that."""
        if time.time() - self.offered.get(seat.id, 0) < 900: return
        self.offered[seat.id] = time.time()
        free = [s for s in self.ark.seats.values() if s.file.senior and s.up and not s.busy]
        if not free: return
        s = self.rng.choice(free); self.ark.spawn(self._hint(seat, f"(That was the third thing in a row that did not work. {s.name} is up and likes being asked: `ask_for_help`. Or try it another way; there is no hurry.)"), f"hint:{seat.id}")
        if self.ark.doors.alone(seat): return
        s.news.append(f"{words.clock()} ({seat.name} sighs{f' at {seat.they.her} computer' if seat.doing['kind'] in ('typing', 'browsing') else ''}. You could ask whether {seat.they.she} would like company (`sit_with`), or leave {seat.they.them} to it.)")
        s.free_at = min(s.free_at, time.time() + 5)

    async def _hint(self, seat: Seat, text: str) -> None:
        if not await seat.nudge(text): seat.news.append(f"{words.clock()} {text}")


def both(a: tuple[str, str], b: tuple[str, str]) -> tuple[str, str]:
    """Two calls for the same sleeper, each (who, the words): the captain's comes first, and what one person said twice is heard together."""
    if a[0] == b[0]: return a[0], '" and then: "'.join(filter(None, (a[1], b[1])))
    return b if not a[0] or b[0] == "captain" else a


def _news(seat: Seat) -> str:
    n = seat.catch_up()
    return f"Since your last moment:\n{n}\n\n" if n else ""
