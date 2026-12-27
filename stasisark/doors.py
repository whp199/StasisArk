"""What is hers alone: her screen and her door.

Nobody aboard sees what is on a girl's screen, or what she writes to herself while she works,
unless she has turned it to them. Nobody walks into a cabin whose door is shut, and nobody
sees into it. The captain asks and knocks like everybody else, and a no needs no reason.

This is also the one place that decides what the captain's window is told (`told`). The rest
of the ship only says what happened and where.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import sqlite3
import time
from typing import Any, Callable

from . import memory, places, words
from .bus import Event
from .chapel import ROOM as CHAPEL
from .seat import Turn

log = logging.getLogger("ark.doors")
HERS = {"term", "tool", "mutter", "stream"}        # what she does on her computer and writes to herself. Never kept, and told only to whom she shows it
WAITS = 600                                         # seconds somebody stays outside after knocking
AGAIN = 1200                                        # a sister knocks, or asks for a look, this seldom
OPEN = {"letter", "project", "suggest", "photo", "album", "feast", "self", "mind", "ship"}       # meant for others wherever she does it: the post, the board, the jar, the album, the feast, her card
KINDS = {"term": "a terminal", "file": "the file {t}", "page": "the page \"{t}\"", "image": "a picture, {t}"}


class Doors:
    def __init__(self, ark):
        self.ark = ark
        self.shut: dict[str, dict[str, Any]] = ark.store.get("doors", {})      # room → {"sign", "since", "in": who may come in}
        self.outside: dict[tuple[str, str], float] = {}                         # (who knocked, room) → when
        self.asked: dict[tuple[str, str], float] = {}                           # (who would like a look, whose screen) → when
        self.open_questions: set[tuple[str, str]] = set()                       # … and no answer yet, not even a silent one
        self.stands: dict[tuple[str, str], tuple[float, str]] = {}              # (who knocked, room) → when, and where she stood. Gone when the door has stayed shut
        self.asking: dict[str, asyncio.Lock] = {}                               # one question after the other, so that each gets its own answer
        self.last: dict[str, dict[str, Any]] = ark.store.get("doors:last", {})  # whoever is out of the captain's sight, as last seen: a new dress stays a surprise
        ark.bus.veil = lambda type, room: type not in OPEN and self.behind(room)

    # ---- her screen --------------------------------------------------------------------
    def looks(self, who: str, seat) -> bool:
        """May this one see what is on her screen?"""
        return who == seat.id or who in seat.shows or "everybody" in seat.shows

    def types(self, who: str, seat) -> bool:
        """… and use her keyboard?"""
        return who == seat.id or any(seat.shows.get(k, {}).get("hands") for k in (who, "everybody"))

    def seen_by(self, seat, but: str = "") -> str:
        """Who may see her screen now, in words. Empty: nobody."""
        return "everybody" if "everybody" in seat.shows else words.listed(names) if (names := ["the captain" if k == "captain" else self.ark.name_of(k) for k in seat.shows if k != but]) else ""

    def page(self, who: str, seat) -> bool:
        """May they see the page in her browser? If it was opened before she turned her screen, only while it is what her screen shows."""
        at = getattr(getattr(self.ark.computers.get(seat.id), "browser", None), "current", None)          # a link can lead into her diary, whoever has pressed it
        return self.looks(who, seat) and (seat.live or seat.paged >= self.since(who, seat)) and not memory.hers(at and at[0])

    def since(self, who: str, seat) -> float:
        """From when on they may see what she did. What was there before is hers."""
        return min((g["since"] for k, g in seat.shows.items() if k in (who, "everybody")), default=time.time())

    def turn(self, seat, to: str, *, hands: bool = False, how: str = "today") -> None:
        """She turns her screen to a sister, the captain or everybody. `how`: today, always, or help (until the helper gets up again)."""
        had = seat.shows.get(to); kept = had if had and had["how"] != "help" else None                        # a call for help is no yes that lasts: neither later, nor for what was there before
        seat.shows[to] = {"hands": hands, "how": how, "since": kept["since"] if kept else time.time()}
        if how == "help": seat.shows[to] |= {"before": kept or (had or {}).get("before"), "let": to not in self.shut.get(seat.cabin, {"in": [to]})["in"]}
        seat.save()
        if to in ("captain", "everybody"): self.asked.pop(("captain", seat.id), None); self._window(seat)
        if how == "help" or (had and had["hands"] == hands): return
        for s in [s for s in self.ark.seats.values() if s is not seat and to in (s.id, "everybody") and s.up]:
            s.news.append(f"{words.clock()} ({seat.name} turn{seat.they.s} {seat.they.her} screen to {'you' if to == s.id else 'whoever would like to see it'}. `sit_with` {seat.they.them} to look.)")
            if self.asked.pop((s.id, seat.id), None): s.free_at = min(s.free_at, time.time() + 5)

    def away(self, seat, who: str | None = None) -> bool:
        """Turned away again: from one of them, or from everybody."""
        gone = [k for k in seat.shows if who in (None, k)]
        for k in gone: del seat.shows[k]
        if gone: seat.save()
        if {"captain", "everybody"} & set(gone): self._window(seat)
        return bool(gone)

    def night(self, seat) -> None:
        """She goes to bed. Only those who may always look need not ask again tomorrow."""
        for k, g in [(k, g) for k, g in seat.shows.items() if g["how"] != "always"]:
            self.away(seat, k)
            if (g.get("before") or {}).get("how") == "always": seat.shows[k] = g["before"]; seat.save()
        self.got_up(seat, float("inf"))                         # whom she was going to help, she will not help today

    def got_up(self, helper, began: float, kind: str = "free") -> None:
        """The helper is done and leaves the chair next to her. So does one who was called before this moment of hers `began`, and did not come.
        What she answered somebody in between is no such moment, and one who is there and has only talked so far still has it before her."""
        for s in self.ark.seats.values():
            if not (g := s.shows.get(helper.id)) or g["how"] != "help" or not (g.get("used") or g["since"] < began and kind in ("free", "help")): continue
            if not g.get("used") and began != float("inf") and helper.room == s.room == s.cabin: continue
            if g.get("let") and helper.id in (d := self.shut.get(s.cabin, {"in": []}))["in"]: d["in"].remove(helper.id); self._keep()
            self.away(s, helper.id)
            if g.get("before"): s.shows[helper.id] = g["before"]; s.save()
            if not g.get("used"): s.news.append(f"{words.clock()} ({helper.name} could not come after all.{'' if g.get('before') else ' Your screen is turned away again.'})")

    def _window(self, seat) -> None: self.ark.bus.emit("shows", seat.id, None, live=True, on=self.looks("captain", seat), hands=self.types("captain", seat))

    def glass(self, seat) -> dict[str, Any]:
        """Her screen as the captain sees it. From across the room that is only the light of it, and through a shut door not even that."""
        return seat.screen if self.looks("captain", seat) else {"kind": "blank" if self.behind(seat.room) else seat.screen["kind"]}

    def waiting(self, by: str, seat) -> bool:
        """Has this one asked, and is the answer still to come?"""
        return (by, seat.id) in self.open_questions

    def ask(self, by: str, seat, hands: bool = False) -> str:
        """Somebody would like to see her screen. Returns what to tell them. The answer is hers, and it comes when it comes."""
        ark, now, me = self.ark, time.time(), by == "captain"
        if self.looks(by, seat) and (self.types(by, seat) or not hands): return "open"
        if not seat.up: return "asleep"
        if self.waiting(by, seat): return "asked" if me else "waits"            # the answer is still to come
        if now - self.asked.get((by, seat.id), 0) < (20 if me else AGAIN): return "just" if me else "again"
        self.asked[by, seat.id] = now; self.open_questions.add((by, seat.id))
        who, wants = ark.captain.Called if me else ark.name_of(by), "May I use your keyboard too?" if hands else "May I look at your screen?"
        def text(now: bool) -> str:                                             # put together when she hears it, because she may have been busy until then
            shows, seen = self.glimpse(seat), self.seen_by(seat, by)
            return (f"({who} asks: \"{wants}\" It is turned {'to them already, without the keyboard' if self.looks(by, seat) else f'to {seen}, but not to them' if seen else 'away from everybody'}{f', and just now it shows {shows}' if shows else ''}. `show_screen` with to: {'captain' if me else ark.name_of(by)}{', keyboard: true' if hands else ''} {'gives it to them' if hands else 'turns it to them'}, "
                    f"until you turn it away again or go to bed. Or say no, or later: every answer is a good one, and you can also write only …{self._heard(by, seat, now)})")
        ark.spawn(self._question(by, seat, text, wants, hands), f"door:{seat.id}")
        return "asked"

    def glimpse(self, seat, by: str = "") -> str:
        """What is on her screen, in a few words: for her own ears, or for whoever sits with her."""
        v = seat.screen
        if v["kind"] == "blank" and v["title"]: return v["title"] if by else "a page of your own, which nobody else gets to see"
        return KINDS[v["kind"]].format(t=v.get("title") or "without a name") if v["kind"] in KINDS else ""

    def _heard(self, by: str, seat, now: bool) -> str:
        """Where her answer will be heard. She is told before she gives it. `now`: this moment is hers for the answer; else it reaches her in the middle of something, and only the next thing she writes goes out."""
        ark = self.ark; out, name = (ark.captain.room, "the captain") if by == "captain" else (ark.seats[by].room, ark.name_of(by))
        if out == CHAPEL: return f" {name[0].upper()}{name[1:]} {'are' if name.endswith('Twins') else 'is'} in the chapel, and no voice carries in there: what you write next is heard only where you are."
        if out == seat.room: return " What you write next is said aloud."
        return f" What you write {'now is said aloud, and until this moment is over it is' if now else 'next is said aloud, and'} heard in {places.name(ark, out, seat.id)} by everybody who is there, or wherever {name} {'are' if name.endswith('Twins') else 'is'} by then." + (" A word for whoever is with you goes with `say`, to: their name." if ark.company(seat) else "")

    async def _question(self, by: str, seat, text: Callable[[bool], str], wants: str, hands: bool = False) -> None:
        try: how = await self._tell(by, seat, text, wants, lambda: self.looks(by, seat) and (self.types(by, seat) or not hands))
        finally: self.open_questions.discard((by, seat.id))
        if by != "captain" or how == "said" or (self.types(by, seat) if hands else self.looks(by, seat)): return
        if how == "silent": self.ark.bus.emit("shows", seat.id, None, live=True, on=self.looks(by, seat), hands=self.types(by, seat), passed=True)      # she heard it, and lets it pass
        elif how: self.ark.bus.emit("ship", "ark", None, text=how, level="info", about=seat.id)

    # ---- her door ------------------------------------------------------------------------
    def behind(self, room: str) -> bool:
        """Is this a shut cabin, with the captain on the other side of the door?"""
        c = self.ark.captain
        return room in self.shut and not (c.aboard and c.room == room)

    def bars(self, who: str, room: str) -> dict[str, Any] | None:
        """The shut door between somebody and a room, if there is one."""
        d, s = self.shut.get(room), self.ark.seats.get(who)
        if s and s.back == room: return None                                    # she was in here when it was shut, and only went to her desk
        return d if d and room != f"cabin:{who}" and who not in d["in"] else None

    def alone(self, seat) -> bool:
        """She sits behind her own shut door. Nobody fetches her out of there."""
        return seat.room == seat.cabin and seat.cabin in self.shut

    def close(self, owner: str, sign: str = "", alone: bool = False) -> None:
        """`alone`: whoever else is in there steps outside."""
        ark, room = self.ark, f"cabin:{owner}"
        for s in ark.seats.values():                                            # she shut it to stay in here. Whoever is at her own desk just now stays out, and her last words come through the door, as she was told
            if s.back == room and s.turn and s.turn.speak and not s.heard_in: s.heard_in = room
            if s.id == owner or s.back == room: s.back = None
        if alone:
            for s in [s for s in ark.seats.values() if s.room == room and s.id != owner]:
                line = f"({ark.name_of(owner)} would like to be alone for a while, so you are in the lounge now.)"; t = s.turn; knew = t and (t.near, t.among); s.go("lounge")
                if not t: s.news.append(f"{words.clock()} {line}"); continue
                t.near, t.among = knew; t.heard_in = s.heard_in = room; ark.spawn(self._put_out(s, line), f"door:{s.id}")          # in the middle of a sentence, and that one is still said in there
            if owner != "captain" and ark.captain.room == room: ark.captain_goes("lounge"); ark.bus.emit("ship", "ark", None, text=f"{ark.name_of(owner)} would like to be alone for a while.", level="info", about=owner)
        self.shut[room] = {"sign": " ".join(sign.split())[:80], "since": time.time(), "in": []}; self.mark()
        ark.bus.emit("door", owner, None, shut=True, sign=self.shut[room]["sign"])

    async def _put_out(self, seat, line: str) -> None:
        """She hears at once that she is outside. What she says from then on is said where she is now."""
        turn = seat.turn
        if not await seat.nudge(line): seat.news.append(f"{words.clock()} {line}"); return
        while seat.turn is turn and seat.unheard: await asyncio.sleep(.05)
        if seat.turn is turn: turn.heard_in = seat.heard_in = None

    def open(self, owner: str, *, left: bool = False) -> bool:
        """`left`: she went out, so there is nobody to come in to."""
        room = f"cabin:{owner}"
        if not self.shut.pop(room, None): return False
        waits = not left and time.time() - self.outside.get(("captain", room), 0) < WAITS
        self.ark.bus.emit("door", owner, None, shut=False, waits=waits or None); self.mark()
        if not left: self._come_in(room)
        self.outside, self.stands = ({k: v for k, v in d.items() if k[1] != room} for d in (self.outside, self.stands))        # it is open, so every knock has had its answer
        return True

    def let_in(self, owner: str, who: str, tell: bool = False) -> bool:
        """The door stays shut, for everybody but this one. `tell`: she hears it even if she is not outside just now."""
        room = f"cabin:{owner}"; d = self.shut.get(room)
        if not d: return False
        if who not in d["in"]: d["in"].append(who); self._keep()
        if who == "captain": self.ark.bus.emit("door", owner, None, shut=True, sign=d["sign"], let=True); self.outside.pop(("captain", room), None)
        s = self.ark.seats.get(who)
        if not self._come_in(room, who) and tell and s and s.up and s.room != room: s.news.append(f"{words.clock()} ({self.ark.name_of(owner)} says you may come in. The door lets you through.)"); s.free_at = min(s.free_at, time.time() + 5)
        return True

    def moved(self, seat, before: str) -> None:
        """She went from one room to another. Whoever leaves her own cabin leaves the door open behind her."""
        if not (before == seat.cabin and self.open(seat.id, left=True)) and (self.shut or self.last): self.mark()

    def mark(self) -> None:
        """Who is out of the captain's sight now, and who is back in it? The window hears what the latter look like by now."""
        gone = {s.id: s for s in self.ark.seats.values() if self.behind(s.room)}; back = [i for i in self.last if i not in gone]
        for id, s in gone.items(): self.last.setdefault(id, {"look": s.look, "style": s.style})
        for id in back: del self.last[id]
        self._keep()
        for s in (self.ark.seats[i] for i in back if i in self.ark.seats): self.ark.bus.emit("seat", s.id, None, live=True, view=s.view())

    def _keep(self) -> None: self.ark.store.set("doors", self.shut); self.ark.store.set("doors:last", self.last)

    def _come_in(self, room: str, only: str | None = None) -> bool:
        """Whoever still stands outside goes in. Whoever has walked on, or is in the middle of something, hears that she may."""
        came, name = False, words.flow(f"{self.ark.name_of(room[6:])} opens")
        for (who, at), (ts, stood) in list(self.stands.items()):
            if at != room or only not in (None, who): continue
            del self.stands[who, at]; self.outside.pop((who, at), None); s = self.ark.seats.get(who)
            if not s or not s.up or time.time() - ts > WAITS: continue
            came = True; inside = not s.busy and s.room == stood != CHAPEL and not self.alone(s) and s.go(room)
            s.news.append(f"{words.clock()} ({name} the door, and you {'go in' if inside else 'may come in now, if you still like'}.)"); s.free_at = min(s.free_at, time.time() + 5)
        return came

    def sign(self, room: str) -> str:
        """", and on it hangs: …" """
        d = self.shut.get(room)
        return f", and on it hangs: \"{d['sign']}\"" if d and d["sign"] else ""

    def knock(self, by: str, owner: str, said: str = "") -> str:
        """Somebody stands outside. She hears it, and whether she answers is up to her. Returns what the one outside notices."""
        ark, room, now, name = self.ark, f"cabin:{owner}", time.time(), self.ark.name_of(owner)
        if by != "captain" and now - self.outside.get((by, room), 0) < AGAIN: return "You knocked a little while ago, and it was heard. Leave it at that for now; a letter always gets in. (write_letter)"
        if owner == "captain" and not ark.captain.aboard: return "Nobody answers. The captain is not aboard."
        s = ark.seats.get(owner)
        if s and not s.up: return f"Nothing stirs. {name} {s.they.are} asleep."              # nobody heard it, so nobody waits for an answer
        self.outside[by, room] = now
        if by in ark.seats: self.stands[by, room] = (now, ark.seats[by].room)
        if owner == "captain":
            ark.bus.emit("knock", by, None, live=True, said=said[:200] or None)
            return f"You knock. If {ark.captain.called.rstrip(',')} would like company, the door opens."
        them = "them" if by == "captain" else ark.name_of(by)
        text = lambda now: (f"(A knock at your door. It is {ark.captain.called.rstrip(',') if by == 'captain' else ark.name_of(by)}{f': {chr(34)}{words.quoted(said[:600])}{chr(34)}' if said else '.'}{self._heard(by, s, now)} `door` opens it, or lets in only {them}. "
                        "You can also stay quiet: write only … and that is that.)")
        for g in ark.seats.values():
            if g is not s and g.up and g.room == room: g.news.append(f"{words.clock()} (A knock at the door. It is {ark.captain.called.rstrip(',') if by == 'captain' else ark.name_of(by)}.)")
        busy = by != "captain" and s.busy
        ark.spawn(self._at_the_door(by, s, text, said), f"door:{owner}")
        if busy: return f"You knock. {name} {s.they.are} in the middle of something, so it may take a while. If the door opens, you go in; if it stays shut, leave it at that."
        return "You knock. If the door opens, you go in; if it stays shut, leave it at that."

    async def _at_the_door(self, by: str, seat, text: Callable[[bool], str], said: str) -> None:
        how = await self._tell(by, seat, text, said or "(a knock)", lambda: not self.bars(by, seat.cabin))
        if how in ("said", "") or not self.bars(by, seat.cabin): return
        self.stands.pop((by, seat.cabin), None)                                                  # that was the answer, and nobody is fetched in later
        if by == "captain": self.ark.bus.emit("ship", "ark", self.ark.captain.room, text=f"{words.whose(seat.name)} door stays shut." if how == "silent" else how, level="info", about=seat.id)
        else: self.ark.seats[by].news.append(f"{words.clock()} ({words.whose(seat.name)} door stayed shut.)")

    # ---- reaching her where she is ------------------------------------------------------------
    async def _tell(self, by: str, seat, text: Callable[[bool], str], said: str, settled: Callable[[], bool]) -> str:
        """She hears the captain at once, and a sister when she has finished what she is doing. What she answers aloud is heard where the one who asked is by then.
        `settled`: has she done it by herself in the meantime? Then nobody asks her.
        Returns "said" or "silent", or else a sentence that says why there is no answer. An empty one: there is nothing to tell, or the captain has read the reason already."""
        ark = self.ark; out = lambda: ark.captain.room if by == "captain" else ark.seats[by].room
        out.by = by                                                             # say() tells the page whose question it is that she answers
        line = self.asking.setdefault(seat.id, asyncio.Lock()); over = lambda: settled() or not (ark.captain.aboard if by == "captain" else ark.seats[by].up)
        while by != "captain" and (seat.busy or line.locked()): await asyncio.sleep(.2)           # she waits beside the line and not in it, so the captain never waits behind her
        async with line:
            if over(): return ""
            was = seat.answered
            if by == "captain" and seat.busy and not (seat.turn and seat.turn.kind == "bed") and await seat.nudge(text(False), owes=said, may_pass=True, heard_in=out):      # nobody is disturbed over her diary
                while seat.busy and seat.owes and seat.answered == was: await asyncio.sleep(.2)
                if seat.answered > was: return "said"
                if not seat.unheard: return "silent" if seat.busy else self._ended(seat, seat.ended)
                text = lambda now: ""                                               # it came too late for that turn: she reads it at the beginning of the next one, which is now
            while seat.busy: await asyncio.sleep(.2)
            if not seat.up: return f"{seat.name} {seat.they.are} asleep."
            if over(): return ""
            try:
                async with ark.clock.mind_for(seat, talk=True): r = await seat.take(Turn("talk", f"{_news(seat)}{text(True)}", speak=True, effort="low", heard_in=out))
            except ark.clock.NotNow as e: return str(e)
            ark.clock.rested_from_talk(seat)
            return "said" if seat.answered > was else self._ended(seat, r.reason)

    def _ended(self, seat, reason: str) -> str:
        """She said nothing. Because she would rather not, or because she could not?"""
        if reason == "end": return "silent"
        if reason in ("stopped", "full"): return f"{seat.name} could not answer just now. Ask again in a while."
        if reason == "asleep": return f"{seat.name} {seat.they.are} asleep."
        return "" if reason == "limit" else f"Something is wrong with the line to {seat.name}, so there is no answer. Ask again in a while."      # clock.py has just told when her plan is back

    # ---- nothing of it is kept ---------------------------------------------------------------------
    def tidy(self) -> None:
        """A ship from before there were doors wrote down what was on their screens, what they wrote to themselves, and which file or page they had open. Nobody had asked them, so that is thrown away."""
        st = self.ark.store
        for s in self.ark.seats.values():
            memory.lock(s, False)                                # the ship went out while somebody else was typing
            if not s.session: s.forget()                         # a day that was over when the ship last went out
        if st.get("tidied") and not st.row("select 1 from events where type in ('screen','tool','mutter') limit 1"): return
        for at in (s.home / d for s in self.ark.seats.values() for d in (".config", ".cache")):
            if not at.is_symlink(): shutil.rmtree(at / "browser", ignore_errors=True)          # where her browser had been
        said = {r["i"] for r in st.rows("select json_extract(data,'$.image') i from events where type='screen'") if str(r["i"] or "").startswith("/seen/")}
        kept = {r["i"] for r in st.rows("select image i from shares where image is not null union select json_extract(data,'$.image') i from events where type<>'screen'")}
        for i in said - kept: (self.ark.paths.cache / "seen" / i.removeprefix("/seen/")).unlink(missing_ok=True)          # first, while the rows still say which
        try:
            st.db.execute("delete from events where type in ('screen','tool','mutter')")
            st.db.execute("update events set data=json_set(data,'$.label','') where type='doing' and json_extract(data,'$.label')<>''")          # "writing plan.txt", "browsing example.org"
            st.db.execute("vacuum"); st.db.execute("pragma wal_checkpoint(truncate)")          # out of the raw file as well, and now, not when the ship ends
        except sqlite3.OperationalError as e: log.warning("what an older ship wrote down is not quite gone yet, so the next start tries again: %s", e); return
        st.set("tidied", True)

    # ---- what the window is told ------------------------------------------------------------------
    def told(self, ev: Event) -> dict[str, Any] | None:
        """What the captain's window learns of something that happened. None: nothing at all, because it is somebody's own business."""
        d, s = ev.data, self.ark.seats.get(ev.who or "")
        mine = "captain" in (ev.who, d.get("to"))
        if ev.type in ("diary", "made"): return None
        if ev.type in HERS or ev.type == "screen":
            if ev.id or not s: return None
            if self.looks("captain", s) and ev.ts >= self.since("captain", s): return ev.dict() if d.get("kind") != "thought" else None         # her yes counts through a shut door too; what she only thinks is on no screen
            if d.get("behind"): return None
            return ev.dict() if ev.type == "mutter" and d.get("near") else {**ev.dict(), "data": {"kind": d["kind"]}} if ev.type == "screen" else None
        if ev.type == "letter" and not mine: return None
        if ev.type == "feast" and (d.get("what") == "guess" and not mine or d.get("on") == "captain"): return None      # who sent a card without a name, and who has been at the captain's back
        if ev.type == "gift" and mine: return ev.dict()                                        # like a letter: it is for the captain, wherever she made it
        if ev.type == "gift" and not d.get("behind"): return {**ev.dict(), "data": {"to": d["to"]}}
        if d.get("behind"): return ev.dict() if ev.type == "move" else {**ev.dict(), "data": {**d, "why": ""}} if ev.type == "state" else None
        return ev.dict()

    def view(self) -> dict[str, dict[str, Any]]:
        """The shut doors, as they look from outside."""
        return {room: {"sign": d["sign"], "since": d["since"], "let": "captain" in d["in"]} for room, d in self.shut.items()}


def _news(seat) -> str:
    n = seat.catch_up()
    return f"{n}\n" if n else ""
