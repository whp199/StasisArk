"""The chapel: what day it is in there, whose candles are burning, and when the bell rings.

It is a real one, small and Catholic, as on the sister ship. Nobody aboard has to believe
anything, and anybody may. So the ship keeps the facts right (church.py knows the calendar,
scripture.py the book, prayers.py the words), keeps the room quiet, and leaves the rest to
whoever goes in.
"""

from __future__ import annotations

import datetime
import re
import time
from typing import Any

from . import church, holidays, prayers, words

ROOM = "chapel"
BURNS = 24 * 3600                       # seconds a candle lasts, whether the ship is on or not
ANGELUS = (6, 12, 18)
CROSS = 16                              # Good Friday: the liturgy begins at three, and when it is over the cross is shown again
BIG = ("Christmas", "Easter Vigil", "Easter Sunday", "Epiphany", "Assumption", "Immaculate", "All Saints", "All Souls", "Pentecost", "Ash Wednesday", "Good Friday", "Holy Thursday")


class Chapel:
    def __init__(self, ark):
        self.ark = ark
        self.vigil: dict[str, Any] | None = None        # the captain is praying the rosary: nobody disturbs that
        self._last: tuple[church.Day, bool | str] | None = None
        self._rung: tuple[int, int] | None = None

    # ---- what there is to see ----------------------------------------------------------
    def today(self) -> church.Day: return church.day(holidays.now())

    def burning(self) -> list[dict[str, Any]]:
        """The candles, newest first. One lit without a word says only that it burns. While the altar is bare they are all
        dark: from Holy Thursday night to the Easter Vigil no lamps burn before the images (Paschales Solemnitatis, 57)."""
        if self.today().bare: return []
        return self.ark.store.rows("select id, ts, who, text from candles where ts>? order by id desc", time.time() - BURNS)

    def veils(self, t: datetime.datetime | None = None) -> bool | str:
        """What is covered with violet cloth: all of it, nothing, or "images". The cross is veiled until the Good
        Friday liturgy is over, the images until the Easter Vigil (Roman Missal, fifth Sunday of Lent). From then
        on it stands on the bare altar between four candles (Paschales Solemnitatis, 71)."""
        t = t or holidays.now(); d = church.day(t)
        return "images" if d.bare and (d.date.weekday() == 5 or d.date.weekday() == 4 and t.hour >= CROSS) else d.veiled

    def dress(self) -> dict[str, Any]:
        """What the drawing needs to know."""
        d = self.today()
        return {"season": d.season, "colour": d.colour, "wreath": d.wreath, "crib": d.crib, "paschal": d.paschal, "bare": d.bare, "veiled": self.veils(), "kings": self.ark.feasts.calendar.wise_men(d.date) == ROOM, "candles": len(self.burning())}

    def view(self) -> dict[str, Any]:
        """For the captain's window."""
        d = self.today()
        return {**self.dress(), "date": d.date.isoformat(), "title": d.title, "feasts": list(d.feasts), "antiphon": d.antiphon, "mysteries": d.mysteries, "page": d.page, "line": d.line, "bells": d.bells, "burning": self.burning(), "praying": self.vigil is not None}

    def about(self) -> str:
        """The same in words, for somebody who comes in."""
        d, lit = self.today(), self.burning()
        out = [f"Today in the Church's year: {d.title}." + (f" Also kept today: {'; '.join(d.feasts)}." if d.feasts else ""), d.line]
        if d.season == "triduum" and not d.bare: out.append("The tabernacle stands open and empty, and the sanctuary lamp is out.")      # already before the Mass of the Last Supper begins (Paschales Solemnitatis, 48)
        if self.veils() == "images": out.append("Only the cross is uncovered again, with four candles beside it.")
        out.append(f"The Bible on its stand lies open at {d.page}. (read_scripture)")
        if lit:
            told = [f"{self.ark.name_of(c['who'])}'s for {c['text']}" for c in lit if c["text"]][:6]
            out.append((f"{len(lit)} candles are burning" if len(lit) > 1 else "One candle is burning") + (f": {words.listed(told)}" if told else "") + ("." if len(told) == len(lit) or not told else ", and some that nobody has to explain."))
        elif d.bare: out.append("The little candles are dark: the Church lights no lamps before the images until the Easter Vigil.")
        else: out.append("None of the little candles is lit at the moment. (light_candle)")
        return " ".join(out)

    # ---- what one can do there ---------------------------------------------------------------
    def light(self, who: str, what: str | None) -> int:
        """A candle for somebody or something. Without words the ship does not write any down."""
        from .feasts import NotNow
        if self.today().bare: raise NotNow("The little candles stay dark until the Easter Vigil. It is the one time of the year when none is lit.")
        what = " ".join((what or "").split())[:160].strip(" .") or None
        if what: what = re.sub(r"^for\s+(?=\S)", "", what, flags=re.I)              # "for Grandma" and "Grandma" are the same candle
        id = self.ark.store.insert("candles", ts=time.time(), who=who, text=what)
        named = [s.id for s in self.ark.floor.mentioned(what, list(self.ark.seats.values())) if s.id != who] if what else []
        if what and who != "captain" and any(w in what.lower() for w in ("captain", self.ark.captain.name.lower())): named.append("captain")
        self.ark.bus.emit("candle", who, ROOM, id=id, text=what, to=named or None)
        return id

    def kneel(self, which: str | None = None) -> dict[str, Any]:
        """The captain begins the rosary. Whoever is there keeps quiet or prays along; both are fine."""
        which = which if which in prayers.MYSTERIES else self.today().mysteries
        r = prayers.rosary(which)
        self.vigil = {"mysteries": which, "since": time.time(), "until": time.time() + r["seconds"] * 1.5}
        self.ark.bus.emit("rosary", "captain", ROOM, on=True, mysteries=which)
        return r

    def rise(self, finished: bool = False) -> None:
        if self.vigil: self.vigil = None; self.ark.bus.emit("rosary", "captain", ROOM, on=False, finished=finished)

    def praying(self) -> bool:
        if self.vigil and (time.time() > self.vigil["until"] or not self.ark.captain.aboard): self.rise()
        return self.vigil is not None

    # ---- the bell, and the hours that change something --------------------------------------------
    def beat(self, t: datetime.datetime | None = None) -> None:
        """Every few seconds. The bell hangs on the chapel and is the only one the ship has."""
        t = t or holidays.now(); d = church.day(t); old, self._last = self._last, (d, self.veils(t))
        ring = lambda why, text="": self.ark.bus.emit("bell", None, ROOM, why=why, text=text or None)
        if t.minute == 0 and (key := (t.timetuple().tm_yday, t.hour)) != self._rung:
            self._rung = key
            if t.hour in ANGELUS and d.bells: ring("regina" if d.season == "easter" else "angelus")
            if t.hour == 0 and (t.month, t.day) == (1, 1): ring("new year", f"Midnight. The ship's bell rings sixteen times, eight for the old year and eight for the new, the way sailors do it. It is {t.year}.")
            if t.hour == 0 and (t.month, t.day) == (12, 25): ring("christmas", "Midnight. The chapel bell rings, and the crib is no longer empty. It is Christmas.")
        if old is None or old == self._last: return
        if d.season == "easter" and not d.bare and old[0].bare: ring("easter", "The chapel bell rings again after two days of silence, and all the candles are lit. It is Easter.")
        self.ark.bus.emit("chapel", None, ROOM, live=True, **self.view())

    # ---- a card within reach, now and then ----------------------------------------------------------
    def card(self, seat, rng) -> str | None:
        """Offered seldom, a little more often to somebody who likes it there, and never with an 'ought'."""
        d, st = self.today(), self.ark.store
        been = st.row("select count(*) n from events where who=? and type='candle'", seat.id)["n"] + (4 if st.get(f"likes:chapel:{seat.id}") else 0)
        big = any(b in d.title for b in BIG) or d.date.weekday() == 6
        if rng.random() > .06 + .04 * min(been, 5) + (.12 if big else 0): return None
        cards = [f"The chapel is open and quiet. {d.line} (go to the chapel, then rest)", f"The Bible in the chapel lies open at {d.page}. (read_scripture)"]
        if not d.bare: cards.append("You could light a candle for somebody. You do not have to believe anything to do that. (light_candle)")
        if d.feasts: cards.append(f"Also kept today in the Church's year: {rng.choice(d.feasts)}. You could find out more about that.")
        if d.antiphon: cards.append(f"In the last week before Christmas the Church sings an old line every evening. Tonight's is \"{d.antiphon[0]}\": {d.antiphon[2]}")
        if (d.date.month, d.date.day) == (12, 24): cards += ["Tonight at midnight the chapel bell rings, and the crib is not empty any more. You could be there. (set_alarm)"] * 2
        lit = [c for c in self.burning() if c["who"] != seat.id and c["text"]]
        if lit: c = rng.choice(lit); cards.append(f"{self.ark.name_of(c['who'])} lit a candle in the chapel for {c['text']}.")
        return rng.choice(cards)
