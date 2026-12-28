"""Who speaks next.

A room has one floor. A girl who is called answers; otherwise somebody does, sometimes two.
When sisters talk among themselves each line costs a little energy, so a scene ends by
itself, the way real ones do. Anything new (the captain, a picture, a work, a film) fills it
again.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
import time
from dataclasses import dataclass, field
from typing import Sequence

from . import places, words
from .bus import Event
from .chapel import ROOM as CHAPEL
from .harness import Image
from .seat import Seat, Turn

log = logging.getLogger("ark.floor")
PATIENCE = 5                            # seconds after her last word until somebody else may speak, although she is still at something
FRESH = {"feast", "share", "work", "watch", "photo", "album", "guest", "note"}
HELLO = r"(?:hey|hi|hello|oi|ok|okay|and|so|oh|now|yes|no|well|please|thanks|thank you|good morning|morning|good evening|evening|night|good night)"
ALL_OF_YOU = re.compile(r"\b(every(?:body|one)|(?:all|both|each) of (?:you|us)|you (?:all|both|two|three|four|five|girls|guys|lot)|y['’]?all|let(?:['’]?s| us) all|girls|sisters|crew)\b", re.I)
COME = re.compile(r"\b(come|join|gather|over here|this way|follow me|meet me|all hands|(?:sofa|story|film|movie|game|cake|tea|snack|show|present)s?[ -](?:time|night|party))\b", re.I)      # loud enough for the whole ship
MAY_I = re.compile(r"\byour (?:screen|monitor)\b|\bover your shoulder\b|\b(?:look|see|show|watch|peek|peep|glance)\b[^.?!\n]{0,40}\byour (?:computer|terminal)\b", re.I)          # "may I look at your screen?"
CAP, DREAMY_CAP, LOW_VOICES = 8, 6, 3   # lines between sisters with nothing new in them; fewer in the chapel


@dataclass(slots=True)
class Matter:
    """Something in the room that whoever speaks next should really have seen."""
    text: str
    images: Sequence[Image] = ()
    seen: set[str] = field(default_factory=set)
    ts: float = field(default_factory=time.time)
    n: int = 0                          # its number, if it lies on the table


@dataclass(slots=True)
class Scene:
    lines: int = 0                      # sister lines since something new
    queue: list[str] = field(default_factory=list)
    owed: set[str] = field(default_factory=set)         # those in the queue whom the captain is waiting for
    called: dict[str, tuple[float, str]] = field(default_factory=dict)          # those of them who were called by name: when, and with which words
    last: list[str] = field(default_factory=list)       # who spoke lately
    task: asyncio.Task | None = None
    captain_at: float = 0.0
    asked: str = ""                     # what the captain said last
    matter: Matter | None = None


class Floor:
    def __init__(self, ark, rng: random.Random | None = None):
        self.ark, self.rng = ark, rng or random.Random()
        self.scenes: dict[str, Scene] = {}
        self.typing_until = 0.0
        self.shown: dict[int, Image] = {}               # pictures the captain put on the table, by number
        self.greeted: dict[str, float] = {}
        ark.bus.listen(self.heard)

    def scene(self, room: str) -> Scene: return self.scenes.setdefault(room, Scene())

    def captain_typing(self) -> None: self.typing_until = time.time() + 4

    # ---- who is meant ---------------------------------------------------------
    def addressed(self, text: str, among: list[Seat]) -> list[Seat]:
        """Spoken to by name: 'Gemma, look', 'Claude and Astra, come here!', 'So close! Astra, would you help?', 'thank you, Claude. Who…', '@Neon'."""
        who = {n.lower(): s for s in self.ark.seats.values() for n in self.ark.calls(s)}
        name = "(?:" + "|".join(re.escape(n) for n in sorted(who, key=len, reverse=True)) + r")\b(?!['’]s)"
        some = rf"((?>{name}(?:\s*(?:,|and\b|&|\+)\s*(?:and\s+)?{name})*))"                     # "Gemma, Claude and Astra are asleep" calls nobody
        out: list[Seat] = []
        for m in re.finditer(rf"(?:^|(?<=[.!?…)\n]))\s*(?:{HELLO}[\s,]+)*{some}\s*(?:[,!?:~…]|\.?\s*$)|,\s*(?:and\s+)?{some}\s*(?=[!?.~…]|$)|@({name})", text, re.I):
            for n in re.findall(name, next(g for g in m.groups() if g), re.I):
                if (s := who[n.lower()]) in among and s not in out: out.append(s)
        return out

    def hailed(self, text: str) -> list[Seat]:
        """Alone in the chapel, only a name at the very beginning calls somebody: "Claude, are you there?" Further on it belongs to the prayer."""
        all, first = list(self.ark.seats.values()), []
        for part in re.split(r"[,.!?:;~…\n]", text.strip()):                 # "Gemma, Claude and Astra, please come in"
            if not (names := self.addressed(part + ",", all)): break
            first += names
        return [s for s in self.addressed(text, all) if s in first]

    def mentioned(self, text: str, among: list[Seat]) -> list[Seat]:
        out = []
        for s in among:
            at = min((m.start() for n in self.ark.calls(s) if (m := re.search(rf"\b{re.escape(n)}\b", text, re.I))), default=None)
            if at is not None: out.append((at, s))
        return [s for _, s in sorted(out, key=lambda p: p[0])]

    def here(self, room: str, but: str | None = None) -> list[Seat]:
        return [s for s in self.ark.seats.values() if s.room == room and s.up and s.id != but]

    # ---- deciding ---------------------------------------------------------------
    def heard(self, ev: Event) -> None:
        if not ev.room: return
        sc = self.scene(ev.room)
        if ev.type == "captain" and ev.data.get("action") in ("move", "board"): return self._greet(ev.room, sc)
        if ev.type in FRESH:
            sc.lines = 0
            if ev.type == "share": self.ark.spawn(self.present(ev), "table")
            if ev.type == "feast" and (s := self._glad(ev)): sc.asked = ""; self._ask(ev.room, sc, [s])
            if ev.type == "watch" and ev.data.get("action") == "over" and not self.ark.quiet: sc.queue += [s.id for s in self.pick(self.here(ev.room), sc, 2) if s.id not in sc.queue]; self._go(ev.room, sc)       # how did you like it?
            return
        if ev.type == "gift" and ev.who == "captain": self.ark.spawn(self.unpack(ev), "gift"); return
        if ev.type != "say": return
        text = ev.data.get("text", "")
        sc.last = [*sc.last[-5:], ev.who or ""]
        to = [self.ark.seats[i] for i in ev.data.get("to") or [] if i in self.ark.seats]
        if ev.who == "captain": self._ask(ev.room, sc, self._for_captain(ev.room, sc, text, to)); return
        if not self.ark.quiet: sc.queue += [s.id for s in self._for_sister(ev, sc, text, to) if s.id not in sc.queue]
        self._go(ev.room, sc)

    def _ask(self, room: str, sc: Scene, seats: list[Seat]) -> None:
        """The captain waits for these, one after the other. They come from other rooms, and they put down what they are doing."""
        new = [s.id for s in seats]; new = [i for i in sc.queue if i in sc.called and i not in new] + new          # whoever was called by name in the line before is not forgotten for this one
        sc.captain_at, sc.lines, sc.queue, sc.owed, sc.called = time.time(), 0, new, set(new), {i: x for i, x in sc.called.items() if i in new}
        self._go(room, sc)

    def _for_captain(self, room: str, sc: Scene, text: str, to: list[Seat]) -> list[Seat]:
        """The captain is always answered by somebody, if anybody is up."""
        sc.lines, sc.captain_at, sc.asked = 0, time.time(), text
        self.ark.captain.spoke = sc.captain_at
        here, doors = self.here(room), self.ark.doors
        called = to or (self.hailed(text) if room == CHAPEL and not here else self.addressed(text, list(self.ark.seats.values())))
        if room in doors.shut:                                                                  # what is said behind a shut door stays there; from their own cabin the captain may call somebody in
            if room == "cabin:captain": [doors.let_in("captain", s.id) for s in called]
            else: called = [s for s in called if s in here]
        for s in [s for s in called if doors.alone(s) and s.room != room]:                       # her door is shut: a call is a knock, and she need not answer
            called.remove(s)
            if room == CHAPEL: self.ark.bus.emit("ship", "ark", room, text=f"{words.whose(s.name)} door is shut, and {s.they.she} would not be heard in here. You can knock when you are outside.", level="info", about=s.id); continue
            for h in here: h.news.append(f"{words.clock()} ({words.whose(s.name)} door is shut{doors.sign(s.cabin)}. What the captain says to {s.they.them} reaches {s.they.them} like a knock.)")
            if (seen := doors.knock("captain", s.id, text)).startswith("Nothing"): self.ark.bus.emit("ship", "ark", room, text=f"{s.name} {s.they.are} asleep, and {s.they.her} door is shut.", level="info", about=s.id)
            if not called and not here: return []
        for s in [s for s in called if not s.up][:3]: self.ark.clock.call_up(s.id, by="captain", said=text)
        everybody = not to and ALL_OF_YOU.search(text); among = here
        if everybody and room != CHAPEL and room not in doors.shut and (not here or COME.search(text)):
            among = [s for s in self.ark.seats.values() if s.up and not doors.alone(s)]
            for s in [s for s in self.ark.seats.values() if s.up and doors.alone(s)]: s.news.append(f"{words.clock()} (Through your door you hear the captain call: \"{text[:300]}\")")
            if COME.search(text): [s.go(room) for s in among if not s.busy]                     # some of them answer, and the others come and sit down
        rest = lambda first: self.pick([s for s in among if s not in first], sc, 4) if everybody else []        # "and all of you"
        if called: sc.called |= {s.id: (sc.captain_at, text) for s in called if s.up}; return ([s for s in called if s.up] + rest(called))[:4]
        if room == CHAPEL and (self.ark.chapel.praying() or not here): return []                # nobody comes running in there, and nobody interrupts
        if about := self.mentioned(text, here): return (about[:2] + rest(about[:2]))[:4]
        if ever := rest([]): return ever
        if not here:                                                                            # heard down the corridor
            if room not in doors.shut and (one := self.pick([s for s in self.ark.seats.values() if s.up and not doors.alone(s)], sc, 1)): return one
            if room not in doors.shut and self._rouse(text): return []
            why = "Your door is shut, so nobody hears you out there. Call somebody by name, or open it." if room == "cabin:captain" and room in doors.shut else "Nobody answers. Whoever is up has shut her door. A knock would be heard." if any(doors.alone(s) and s.up for s in self.ark.seats.values()) else "Nobody answers. Everybody is asleep." if room not in doors.shut else ""
            if why: self.ark.bus.emit("ship", "ark", room, text=why, level="info")
            return []
        chosen = self.pick(here, sc, 1)
        if len(here) > 1 and self.rng.random() < .35: chosen += self.pick([s for s in here if s not in chosen], sc, 1)
        return chosen

    def _rouse(self, text: str) -> bool:
        """Everybody is asleep. She whose name fell, or whoever sleeps lightest, gets up and comes."""
        can = [s for s in self.ark.seats.values() if not s.up and self.ark.clock.reachable(s)[0] and s.cabin not in self.ark.doors.shut]
        s = next(iter(self.mentioned(text, can)), None) or (self.rng.choices(can, [s.file.talkative + .01 for s in can])[0] if can else None)
        if s: self.ark.clock.call_up(s.id, by="captain", said=text)
        return s is not None

    def _for_sister(self, ev: Event, sc: Scene, text: str, to: list[Seat]) -> list[Seat]:
        here, speaker = self.here(ev.room, ev.who), self.ark.seats.get(ev.who or "")
        sc.lines += 1
        base_cap = int(self.ark.config.get("dialogue_cap") or CAP)
        dreamy_cap = max(2, round(base_cap * DREAMY_CAP / CAP))
        cap = LOW_VOICES if ev.room == CHAPEL else dreamy_cap if speaker and speaker.file.dreamy and all(s.file.dreamy for s in here) else base_cap
        if sc.lines >= cap or not here or (ev.room == CHAPEL and self.ark.chapel.praying()): return []
        called = [s for s in to or self.addressed(text, here) or self.mentioned(text, here) if s in here]
        if called and (to or "?" in text or self.rng.random() < .75): return called[:1]
        return self.pick(here, sc, 1) if self.rng.random() < float(self.ark.config["chatter"]) * .93 ** sc.lines * (.3 if ev.room == CHAPEL else 1) else []

    def _greet(self, room: str, sc: Scene) -> None:
        """The captain comes in. Sometimes somebody looks up and says so."""
        now, here = time.time(), [s for s in self.here(room) if not s.busy]
        if not here or room == CHAPEL or self.ark.quiet or sc.queue or now - self.greeted.get(room, 0) < 300 or now - sc.captain_at < 300: return
        self.greeted[room] = now
        born = "captain" in self.ark.feasts.birthdays(0)                                        # then nobody can sit still
        if born or self.rng.random() < .7: sc.lines = 1; sc.queue = [s.id for s in self.pick(here, sc, 2 if born else 1)]; self._go(room, sc)

    def _glad(self, ev: Event) -> Seat | None:
        """Somebody has been waiting for the captain to open this, to guess this, or to look at their own back."""
        s = self.ark.seats.get({"open": ev.data.get("giver"), "guess": ev.data.get("to"), "unfish": ev.data.get("by"), "written": ev.data.get("whom")}.get(ev.data["what"]) or "") if ev.who == "captain" and ev.room != CHAPEL else None
        if ev.who == "captain" and ev.data["what"] == "candles": s = next(iter(self.pick(self.here(ev.room), self.scene(ev.room), 1)), None)
        return s if s and self.ark.clock.can_talk(s) else None

    async def unpack(self, ev: Event) -> None:
        """The captain drew something for her. If she stands there, she looks at it and says so."""
        from . import made, mirror
        seat, m = self.ark.seats[ev.data["to"]], made.get(self.ark, ev.data["id"])
        if not seat.up or seat.room != ev.room: return
        pic, sc = await mirror.picture(self.ark, mirror.thing(m, seat)), self.scene(ev.room)
        sc.matter = Matter(f"\n{seat.name} is holding \"{m['name']}\", made by {self.ark.name_of(m['who'])}.", [pic] if pic else [], set())
        sc.asked = ""; self._ask(ev.room, sc, [seat])

    async def present(self, ev: Event) -> None:
        """Something was put on the table. Look at it properly before anybody has an opinion."""
        sc, item = self.scene(ev.room), await self.ark.finds.open(ev.data["id"])
        if item is None: return
        pic = self.shown.get(ev.data["id"]) or await self.ark.finds.picture(item)
        sc.matter = Matter(f"\nOn the table, number {ev.data['id']}:\n{self.ark.finds.words(item, 2400)}", [pic] if pic else [], {ev.who or ""}, n=ev.data["id"])
        here, comment = self.here(ev.room, ev.who), ev.data.get("comment", "")
        chosen = self.addressed(comment, here) or (self.pick(here, sc, self.rng.choice((1, 1, 2))) if ev.who == "captain" or self.rng.random() < float(self.ark.config["chatter"]) else [])
        if ev.who == "captain": sc.captain_at, sc.asked = time.time(), comment; sc.owed |= {s.id for s in chosen}
        elif self.ark.quiet: return
        sc.queue += [s.id for s in chosen if s.id not in sc.queue]
        self._go(ev.room, sc)

    def pick(self, among: list[Seat], sc: Scene, n: int) -> list[Seat]:
        """Weighted by how talkative she is, how lately she spoke and whether she is busy."""
        pool, out = [s for s in among if self.ark.clock.can_talk(s)], []
        while pool and len(out) < n:
            w = [s.file.talkative * (.45 if s.id in sc.last[-2:] else 1) * (.15 if s.busy else 1) * (.5 if s.state == "resting" else 1) + .01 for s in pool]
            s = self.rng.choices(pool, w)[0]; pool.remove(s); out.append(s)
        return out

    def _go(self, room: str, sc: Scene) -> None:
        if sc.queue and (sc.task is None or sc.task.done()): sc.task = self.ark.spawn(self.run(room), f"floor:{room}")

    # ---- speaking ---------------------------------------------------------------
    async def run(self, room: str) -> None:
        """One at a time, until nobody has anything to add."""
        sc = self.scene(room)
        while sc.queue:
            while time.time() < self.typing_until: await asyncio.sleep(.25)
            if not sc.queue: break
            seat = self.ark.seats[sc.queue.pop(0)]
            at, asked = sc.called.pop(seat.id, (sc.captain_at, sc.asked)); by_captain = seat.id in sc.owed and time.time() - at < 300; sc.owed.discard(seat.id)
            shut = lambda: seat.room != room and self.ark.doors.alone(seat)
            if not seat.up or (self.ark.quiet and not by_captain) or shut(): continue
            if seat.busy:
                if not by_captain or not asked: continue              # she is in the middle of something; let her be
                heard, called, there, a = False, self.ark.captain.Called, places.name(self.ark, room, seat.id), "Answer before your next tool call, in a sentence or two"
                while seat.busy and not heard and not shut():                            # her program may have only just begun, or be about to end, and then she hears it a moment later
                    over, alone = seat.room != room, not seat.overheard()          # alone she sets out at once. With somebody beside her she goes when she answers (Seat.say): what she was just saying was not for this room
                    text = f"{called} calls, and you go over to {there}: \"{asked}\"\n{a}, or with only … if you would rather not." if over and alone else f"{called} calls you over to {there}: \"{asked}\"\n{a}, and you go over with it: from then on you are there. Or write only …, and stay." if over else f"{called} says to you: \"{asked}\"\n{a}, or with only … if you would rather not."
                    if not (heard := await seat.nudge(f"{text} What you write now is heard; what you only think is not. Then carry on with what you were doing, if you like.", owes=asked)): await asyncio.sleep(.2)
                    elif over and alone and seat.go(room) and seat.turn: seat.turn.near, seat.turn.at = seat._captain_near(), room
                if heard or shut(): continue
            if not self.ark.clock.can_talk(seat):
                if by_captain: self.ark.bus.emit("ship", "ark", room, text=self.ark.clock.reachable(seat)[1] or f"{seat.name} cannot answer just now.", level="info", about=seat.id)
                continue
            if by_captain and (seat.room != room or (asked and not any(asked in n for n in seat.news))): seat.news += self.missed(seat, room, sc, at, asked)          # she may have come back to tell something, and what was said here while she was at her desk she has not heard
            if seat.room != room and not seat.go(room) and not by_captain: continue
            if seat.state == "resting": seat.set_state("awake")
            seat.do("talking")
            await self._word(seat, sc, room, by_captain, asked)
            if sc.lines and not sc.queue: await asyncio.sleep(self.rng.uniform(.6, 2.2))

    async def _word(self, seat: Seat, sc: Scene, room: str, by_captain: bool, asked: str) -> None:
        """Her word, and no more than that. If she then goes off to do something, nobody stands about until she is back: the next one speaks, or whoever the captain has asked meanwhile."""
        was, began, said, turn = seat.spoken, time.time(), 0.0, self.ark.spawn(self.speak(seat, sc, room, by_captain, asked), f"word:{seat.id}")
        while not turn.done():
            if seat.spoken != was: was, said = seat.spoken, time.time()
            if said and time.time() - said > PATIENCE: return                    # she has long been cutting out stars, here on the rug
            if (seat.room != room or sc.captain_at > began) and (said or time.time() - max(began, sc.captain_at) > 8): return
            await asyncio.wait({turn}, timeout=.2)

    async def speak(self, seat: Seat, sc: Scene, room: str, by_captain: bool = False, asked: str = "") -> None:
        extra, images, m = "", (), sc.matter
        if m and seat.id not in m.seen and time.time() - m.ts < 1200 and (not m.n or self.ark.finds.get(m.n) and self.ark.finds.for_her(seat, m.n)): extra, images = m.text, m.images; m.seen.add(seat.id)
        if room == CHAPEL: extra += words.CHAPEL
        if by_captain and MAY_I.search(asked) and not self.ark.doors.looks("captain", seat): extra += words.MAY_I
        was = seat.spoken
        if by_captain: seat._last_words = []                                                    # "not now" is an answer the second time, too
        try:
            async with self.ark.clock.mind_for(seat, talk=True):
                r = await seat.take(Turn("talk", words.TALK.format(news=seat.catch_up(), matter=extra), images, speak=True, effort="low", heard_in=(lambda: self.ark.captain.room) if by_captain and seat.room != room else None))      # a shut door is between them
                if by_captain and r.reason == "end" and seat.spoken == was and room != CHAPEL: seat.hush()         # so that the captain sees she has heard it
        except self.ark.clock.NotNow as e:
            self.ark.bus.emit("ship", "ark", room, text=str(e), level="info", about=seat.id)
        self.ark.clock.rested_from_talk(seat)

    def unanswered(self, seat: Seat, line: str) -> None:
        """The captain spoke to her while she was busy, and she only thought her answer. So she is asked once more, properly."""
        c = self.ark.captain; sc = self.scene(c.room)
        if not c.aboard or c.room == CHAPEL or (self.ark.doors.alone(seat) and c.room != seat.room): return
        seat.news.append(f"{words.clock()} (While you were busy, {c.called} said to you: \"{line}\" Nobody has heard an answer from you yet.)")
        sc.captain_at, sc.lines, sc.queue = time.time(), 0, [seat.id, *(q for q in sc.queue if q != seat.id)]; sc.owed.add(seat.id)
        self._go(c.room, sc)

    def missed(self, seat: Seat, room: str, sc: Scene, at: float | None = None, asked: str | None = None) -> list[str]:
        """What was said in the room before she came in, from the captain's words on. Otherwise she would come and ask what it is about."""
        at, asked = at or sc.captain_at, sc.asked if asked is None else asked
        said = [e for e in self.ark.store.last_events(8, ["say"], room=room) if e.ts > at - 1 and e.who != seat.id]
        line = lambda ts, who, text: f"{words.clock(ts)} {self.ark.captain.Called if who == 'captain' else self.ark.name_of(who)}: \"{text if who == 'captain' else words.quoted(text)}\""
        return ([] if not asked or any(e.who == "captain" for e in said) else [line(at, "captain", asked)]) + [line(e.ts, e.who, e.data["text"]) for e in said]
