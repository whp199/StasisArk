"""What people do on a feast, together: trim a tree, lie to nobody about who drew their name,
make valentines for everybody, hide eggs, cut faces into pumpkins.

The calendar (holidays.py) knows which day it is. This page knows what is open on it, keeps
what everybody made, sees to it that nobody is left out, and starts what starts at midnight.
All of it works as well when the ship is switched on in the middle of the day itself.
"""

from __future__ import annotations

import datetime
import functools
import json
import random
import time
from typing import Any

from . import crayons, holidays, made, patterns, places, words
from .holidays import Calendar, Date, Kept, Span, advent, baptism, easter, now, today
from .paths import WEB

LOUNGE, GALLEY, GARDEN = "lounge", "galley", "garden"
HOOKS = 24                              # places on the tree (web/art/feasts/christmas.js)
WRAPS = 6
EGGS = 12                               # at least so many are hidden on Easter morning
PUMPKINS = 14


class NotNow(ValueError):
    """A sentence for whoever asked."""


@functools.cache
def nooks() -> dict[str, dict[str, dict]]: return {k: v for k, v in json.loads((WEB / "art" / "nooks.json").read_text()).items() if isinstance(v, dict)}


def spell(month: int, day: int) -> str: d = Date(2028, month, day); return f"{day} {d:%B}"
def moment(d: Date, h: int = 0, m: int = 0) -> float: return (datetime.datetime(d.year, d.month, d.day, h, m) - holidays.AHEAD).timestamp()


# What there is to do: (what it is, how it goes). `celebrate` says these words when somebody asks.
DOINGS: dict[str, tuple[str, str]] = {
    "ornament": ("Make something for the tree in the lounge.", "Give it a `name`, and either a `shape` ({ornament}) with two `colors`, or your own `drawing` in SVG. It is hung at once, and stays yours."),
    "present": ("Put a present under the tree, or by the cake, for one person.", "Say `to` whom. What is in it is real: the `number` of something in your chest (`make_thing` makes one), or your own `words`: a poem, a joke, a coupon you mean to keep. A `note` goes on the ribbon. Nobody sees who it is for until it is opened."),
    "open": ("Open a present with your name on it.", "Just this. One at a time, so that everybody can watch."),
    "word": ("Write one word for the new year on the wall in the lounge.", "`words`: the word. You may change your mind until the sixth of January."),
    "cake": ("Take a slice of the kings' cake in the galley.", "Just this. In one slice there is a bean, and whoever finds it wears the crown."),
    "slice": ("Take a slice of the birthday cake in the galley.", "Just this. There is enough for everybody."),
    "candles": ("Blow out the candles on your birthday cake.", "Just this. One breath for all of them, and a wish with it. Nobody asks what it was, and the ship does not write it down."),
    "envelope": ("Give somebody a red envelope with a good wish.", "`to` whom, and the wish as `words`."),
    "lantern": ("Write a wish on a paper lantern and let it go in the garden.", "`words`: what is written on it. Anybody who looks up can read it."),
    "valentine": ("Make a valentine for somebody aboard.", "`to` whom, and `words` for the inside. For the front a `shape` ({card}) with `colors`, or your own `drawing` in SVG, viewBox=\"0 0 110 140\". secret: true leaves your name off, and they have to guess."),
    "card": ("Make a card for somebody: for Christmas, for a birthday, or just so.", "`to` whom, and `words` for the inside. For the front a `shape` ({greeting}) with `colors`, or your own `drawing` in SVG, viewBox=\"0 0 110 140\". A `name` of a word or two is written on the front. A Christmas card that has been read hangs on a string in the lounge, with the front to the room. secret: true leaves yours off."),
    "guess": ("Guess who sent you a card without a name.", "`number` of the letter, and `to`: who you think it was."),
    "egg": ("Paint an egg and hide it.", "Give it a `name`, a `shape` for its pattern ({egg}) with two or three `colors`, or your own `drawing` in SVG, viewBox=\"0 0 100 130\". Then the `place`: leave it out to see where an egg fits in the room you are in. A `clue` in `words` makes the hunt better."),
    "hunt": ("Look for eggs.", "Without a `place` you see where one could look in this room, and the clues that go round. With a `place`, for example \"on top of the radio\", you look there."),
    "fish": ("Stick a paper fish on somebody's back.", "`to` whom. They do not notice. Everybody else does."),
    "pumpkin": ("Cut a face into a pumpkin.", "Give it a `name`, and a `shape` ({pumpkin}), or your own `drawing` in SVG, viewBox=\"0 0 200 150\", of the holes only. It glows, and stands in the lounge until Halloween is over."),
    "thanks": ("Write what you are thankful for on a paper leaf.", "`words`: small and exact is best. It goes on the branch in the lounge for everybody to read."),
    "wish": ("Make a wish on a shooting star.", "Just this. Nobody asks what it was, and the ship does not write it down."),
}
def how(what: str) -> str:
    fronts = dict.fromkeys((*patterns.FRONTS["christmas"], *patterns.FRONTS["birthday"]))
    return DOINGS[what][1].format(greeting=", ".join(fronts).replace("_", " "), **{k: ", ".join(v).replace("_", " ") for k, v in patterns.SHAPES.items()})
CARDS = {"valentine": "a valentine", "christmas": "a Christmas card", "birthday": "a birthday card", "card": "a card"}


class Feasts:
    def __init__(self, ark):
        self.ark, self.calendar = ark, Calendar(ark)
        self.rng = random.Random()
        self._seen: tuple | None = None                         # the last minute we looked at
        self._looks = ""
        ark.bus.listen(self._heard)

    def _heard(self, ev) -> None:
        """Whoever comes aboard in the middle of Christmas finds something under the tree as well."""
        if ev.type == "ship" and ev.data.get("boarded") and (x := self.christmas()) and today() >= x: self.nobody_forgotten(x.year); self.changed()

    # ---- which feast it is -------------------------------------------------------------------------
    def christmas(self, d: Date | None = None) -> Date | None:
        """The Christmas the tree stands for, from the first Sunday of Advent to the Baptism of the Lord."""
        d = d or today()
        if any(f.id == "christmas" for f in self.calendar.feasts()):
            if d >= advent(d.year): return Date(d.year, 12, 25)
            if d <= baptism(d.year): return Date(d.year - 1, 12, 25)
        return None

    def birthdays(self, ahead: int = 6) -> dict[str, Date]:
        """Whose birthday it is, or soon will be."""
        out, d = {}, today()
        for r in self.calendar.own():
            if r["whom"] and (x := self.calendar.is_open(f"own:{r['id']}", ahead, 0, d)): out[r["whom"]] = x
        return out

    def birthday(self, who: str) -> dict[str, Any] | None:
        """The day on the calendar that is hers, and who wrote it there."""
        return next((r for r in self.calendar.own() if r["whom"] == who), None)

    def born(self, whom: str, month: int, day: int, about: str = "") -> None:
        """The captain gives somebody a birthday, or writes down their own. A day that she chose herself stays hers."""
        r = self.birthday(whom); name = self.ark.name_of(whom)
        if r and whom != "captain" and r["who"] == whom: raise NotNow(f"{name} chose {spell(r['month'], r['day'])} {'themselves' if self.ark.seats[whom].file.bodies > 1 else 'herself'}. If another day would be better, ask {'them' if self.ark.seats[whom].file.bodies > 1 else 'her'}.")
        self.calendar.add("captain", f"{words.whose(name)} birthday", month, day, whom=whom, about=about)
        self.tell("written", "captain", self.ark.captain.room, name=f"{words.whose(name)} birthday", date=spell(month, day), whom=whom)

    def open(self) -> dict[str, Date]:
        """What can be done now, and the day it belongs to."""
        c, d, out = self.calendar, today(), {}
        def put(what: str, feast: str, before: int, after: int) -> None:
            if x := c.is_open(feast, before, after, d): out[what] = x
        if x := self.christmas(d): out["ornament"] = x; out["present"] = x; out["card"] = x
        elif b := self.birthdays(): out["present"] = out["card"] = min(b.values())
        put("word", "silvester", 0, 6); put("cake", "kings", 0, 2)
        if self.birthdays(0): out["slice"] = out["candles"] = d
        put("envelope", "lunar", 4, 14); put("lantern", "lanterns", 1, 0); put("lantern", "mooncakes", 2, 0)
        put("valentine", "valentines", 13, 1)
        if d != easter(d.year) - Span(2): put("egg", "easter", 7, 0)
        put("hunt", "easter", 0, 7); put("fish", "fools", 0, 0); put("pumpkin", "halloween", 14, 0); put("thanks", "thanks", 6, 1); put("thanks", "thanks_ca", 3, 1)
        if c.sky(now()) == "meteors": out["wish"] = d
        if self.ark.store.row("select 1 from letters where secret=1 and read is not null limit 1"): out["guess"] = d
        if self.ark.store.row("select 1 from feast where what='present' and done is null and (opens is null or opens<=?) limit 1", time.time()): out["open"] = d
        return out

    def must(self, what: str) -> Date:
        """Is it the time for it? If not, say when it is."""
        if x := self.open().get(what): return x
        if what == "card": return today()                    # for that it is always the time
        if what == "open": raise NotNow("There is nothing for anybody to open just now.")
        if what == "guess": raise NotNow("Everybody has signed their cards, or you have not read yours yet.")
        if what in ("slice", "candles"): raise NotNow("Nobody aboard has a birthday today, and so there is no cake with candles.")
        when = {"ornament": ("advent",), "present": ("advent",), "word": ("silvester",), "cake": ("kings",), "envelope": ("lunar",), "lantern": ("lanterns", "mooncakes"), "valentine": ("valentines",), "egg": ("easter",), "hunt": ("easter",), "fish": ("fools",), "pumpkin": ("halloween",), "thanks": ("thanks", "thanks_ca"), "wish": ("perseids", "geminids")}[what]
        d = min((k.date for k in self.calendar.coming(400, today() - Span(1)) if k.feast.id in when), default=None)
        if what == "wish" and d == today(): raise NotNow(f"Not yet. {DOINGS[what][0]} The first ones come tonight, from eight o'clock on.")
        raise NotNow(f"It is not the time for that. {DOINGS[what][0]} That is for {words.spoken(d)}." if d else "This ship does not keep that day.")

    # ---- small helpers -------------------------------------------------------------------------------
    def rows(self, what: str, year: int | None = None, more: str = "", *args) -> list[dict[str, Any]]:
        out = self.ark.store.rows(f"select * from feast where what=? {'and year=? ' if year else ''}{more} order by id", what, *([year] if year else []), *args)
        for r in out: r["data"] = json.loads(r["data"] or "{}")
        return out

    def put(self, what: str, who: str, year: int, *, whom: str | None = None, made: int | None = None, opens: float | None = None, **data) -> int:
        return self.ark.store.insert("feast", ts=time.time(), year=year, what=what, who=who, whom=whom, made=made, opens=opens, data=json.dumps(data, ensure_ascii=False))

    def tell(self, what: str, who: str | None, room: str | None, **data) -> None:
        self.ark.bus.emit("feast", who, room, what=what, **{k: v for k, v in data.items() if v is not None}); self.changed()

    def changed(self) -> None: self.ark.bus.emit("feasts", None, None, live=True, **self.view())

    def crew(self) -> list[str]:
        """Everybody who counts: whoever has come aboard, and the captain."""
        return [s.id for s in self.ark.seats.values() if s.boarded] + ["captain"]

    def craft(self, who: str, kind: str, name: str, shape: str | None, colors: list[str] | None, drawing: str | None, front: str = "", about: str = "", occasion: str = "") -> dict[str, Any]:
        """From a pattern or from her own hand, into her chest."""
        if not drawing:
            try: shape, drawing = patterns.cut(kind, shape, colors, front, self.rng, occasion)
            except KeyError: raise NotNow(f"There is no pattern called {shape}. There is " + ", ".join(patterns.FRONTS.get(occasion, patterns.SHAPES[kind])).replace("_", " ") + ". Or draw your own.") from None
            name = name or f"{'a ' if kind != 'ornament' or shape[0] not in 'aeiou' else 'an '}{shape.replace('_', ' ')}{dict(ornament='', card=' card', egg=' egg', pumpkin=' pumpkin')[kind]}"
        try: return made.make(self.ark, who, kind, name or f"an {kind}" if kind in ("ornament", "egg") else name or f"a {kind}", drawing, about=about)
        except (crayons.NotADrawing, made.CannotMake) as e: raise NotNow(str(e)) from None

    # ---- the tree ---------------------------------------------------------------------------------------
    def hang(self, who: str, name: str = "", shape: str | None = None, colors: list[str] | None = None, drawing: str | None = None, number: int | None = None) -> dict[str, Any]:
        """Something of hers on the tree. When it is full, the oldest makes room."""
        x = self.must("ornament")
        if number:
            m = made.get(self.ark, number)
            if not m or not made.has(self.ark, who, number): raise NotNow(f"There is no number {number} in your chest.")
        else: m = self.craft(who, "ornament", name, shape, colors, drawing)
        up = self.rows("ornament", x.year, "and done is null"); taken = {r["data"]["hook"] for r in up}
        if m["id"] in {r["made"] for r in up}: raise NotNow("That one hangs there already.")
        free = [i for i in range(HOOKS) if i not in taken]
        if not free: self.ark.store.update("feast", up[0]["id"], done=time.time()); free = [up[0]["data"]["hook"]]
        self.put("ornament", who, x.year, made=m["id"], hook=free[0] if len(free) > HOOKS - 5 else self.rng.choice(free))
        self.tell("ornament", who, LOUNGE, name=m["name"], made=m["id"])
        return m

    # ---- presents ------------------------------------------------------------------------------------------
    def drew(self, who: str) -> str | None:
        """Whose name she pulled out of the hat. Drawn when she first asks, so that nobody has to be aboard on a certain day."""
        x = self.christmas()
        if not x or today() > x or who == "captain": return None
        key = f"feast:hat:{x.year}"; hat: dict[str, str] = self.ark.store.get(key, {})
        if who in hat and hat[who] in self.crew(): return hat[who]
        left = [p for p in self.crew() if p != who and p not in hat.values()]
        if not left: n = self.under_the_tree(x.year); left = [p for p in self.crew() if p != who]; low = min((n.get(p, 0) for p in left), default=0); left = [p for p in left if n.get(p, 0) == low]
        if not left: return None
        hat[who] = self.rng.choice(left); self.ark.store.set(key, hat)
        return hat[who]

    def under_the_tree(self, year: int) -> dict[str, int]:
        """How many presents each person has, opened or not."""
        out: dict[str, int] = {}
        for r in self.rows("present", year): out[r["whom"]] = out.get(r["whom"], 0) + 1
        return out

    def wrap(self, who: str, to: str, number: int | None = None, text: str = "", note: str = "") -> dict[str, Any]:
        """A present for one person: for a birthday if they have one soon, otherwise for Christmas."""
        x = self.must("present"); born = self.birthdays()
        if to == who: raise NotNow("It is no fun to wrap something for yourself. Well, a little.")
        m = None
        if number:
            m = made.get(self.ark, number)
            if not m or not made.has(self.ark, who, number): raise NotNow(f"There is no number {number} in your chest. `make_thing` puts something in it.")
            if made.has(self.ark, to, number): raise NotNow(f"{self.ark.name_of(to)} already has one of those.")
        elif not text.strip(): raise NotNow("The box is still empty. Give the `number` of something from your chest, or `words` of your own.")
        if to in born and (not self.christmas() or born[to] != x): x, room = born[to], GALLEY
        elif self.christmas(): room = LOUNGE
        else: raise NotNow(f"It is not {words.whose(self.ark.name_of(to))} birthday. {words.listed([self.ark.name_of(w) for w in born])} would be the one.")
        shut = moment(x) if moment(x) > time.time() else None
        id = self.put("present", who, x.year, whom=to, made=m["id"] if m else None, opens=shut, words=text.strip()[:2000] or None, note=note.strip()[:300] or None, wrap=self.rng.randrange(WRAPS), place=room)
        self.tell("present", who, room)
        return {"id": id, "opens": shut, "to": to, "day": x, "made": m}

    def waiting(self, who: str) -> list[dict[str, Any]]:
        """Presents for her that may be opened."""
        return self.rows("present", None, "and whom=? and done is null and (opens is null or opens<=?)", who, time.time())

    def unwrap(self, who: str, id: int | None = None) -> dict[str, Any]:
        mine = [r for r in self.waiting(who) if id in (None, r["id"])]
        if not mine:
            shut = self.rows("present", None, "and whom=? and done is null", who)
            raise NotNow(f"There is something for you, and it stays shut until {words.spoken(Date.fromtimestamp(shut[0]['opens'] + holidays.AHEAD.total_seconds()))}." if shut else "There is nothing with your name on it that is still wrapped.")
        r = mine[0]; m = made.get(self.ark, r["made"]) if r["made"] else None
        if m: made.give(self.ark, m["id"], r["who"], who)
        self.ark.store.update("feast", r["id"], done=time.time())
        self.tell("open", who, r["data"].get("place", LOUNGE), id=r["id"], giver=r["who"], name=m["name"] if m else None, made=m["id"] if m else None, text=None if m else (r["data"].get("words") or "")[:200])
        return {**r, "thing": m, "words": r["data"].get("words"), "note": r["data"].get("note"), "left": len(mine) - 1 if id is None else len(self.waiting(who))}

    def nobody_forgotten(self, year: int) -> int:
        """On Christmas morning everybody has something. What the crew did not think of, the ship did."""
        from .gifts import GIFTS
        n, have = 0, self.under_the_tree(year)
        for who in self.crew():
            if have.get(who): continue
            used = {r["name"] for r in self.ark.store.rows("select m.name from made m join feast f on f.made=m.id where f.who='ark'")}
            kind, name, about, svg = self.rng.choice([g for g in GIFTS if g[1] not in used] or list(GIFTS))
            m = made.make(self.ark, "ark", kind, name, svg, about=about)
            self.put("present", "ark", year, whom=who, made=m["id"], opens=None, note="From the ship. She knows more than she lets on.", wrap=self.rng.randrange(WRAPS), place=LOUNGE); n += 1
        return n

    # ---- words on the wall, on leaves and on lanterns --------------------------------------------------------
    def write(self, what: str, who: str, text: str) -> None:
        x = self.must(what); text = " ".join(text.split())[:{"word": 24, "thanks": 160, "lantern": 160}[what]]
        if not text: raise NotNow("There is nothing written on it yet: `words`.")
        year = x.year + 1 if what == "word" and x.month == 12 else x.year
        if what == "word":
            for r in self.rows("word", year, "and who=?", who): self.ark.store.update("feast", r["id"], done=time.time())
        self.put(what, who, year, text=text, day=x.isoformat())
        self.tell(what, who, GARDEN if what == "lantern" else LOUNGE, text=text)

    def lanterns(self) -> list[dict[str, Any]]:
        """Those of this festival. There are two in a year, and a wish from spring does not float again in autumn."""
        x = self.open().get("lantern"); return [r for r in self.rows("lantern", x.year) if r["data"].get("day") == x.isoformat()] if x else []

    # ---- the cake with the bean --------------------------------------------------------------------------------
    def slice(self, who: str) -> tuple[bool, str | None]:
        """(did she find the bean, who had found it before)."""
        x = self.must("cake"); eaten = self.rows("cake", x.year)
        if any(r["who"] == who for r in eaten): raise NotNow("You had your slice. The rest is for the others.")
        king = next((r["who"] for r in eaten if r["data"]["bean"]), None)
        bean = not king and self.rng.random() < 1 / max(1, len(self.crew()) - len(eaten))
        self.put("cake", who, x.year, bean=bean)
        if bean:
            from .gifts import CROWN
            m = made.make(self.ark, "ark", *CROWN[:2], CROWN[3], about=CROWN[2])
            made.give(self.ark, m["id"], "ark", who); self.ark.store.set(f"feast:king:{x.year}", who)
        self.tell("cake", who, GALLEY, bean=bean)
        return bean, king

    def eat(self, who: str) -> str:
        """A slice of a birthday cake. Says whose."""
        x = self.must("slice"); had = {r["whom"] for r in self.rows("slice", x.year, "and who=?", who)}
        whose = next((w for w in self.birthdays(0) if w not in had), None)
        if not whose: raise NotNow("You had your slice. The rest is for the others.")
        self.put("slice", who, x.year, whom=whose); self.tell("slice", who, GALLEY, whose=whose); return whose

    def blow(self, who: str) -> None:
        """The candles belong to whoever has the birthday."""
        x = self.must("candles"); born = self.birthdays(0)
        if who not in born: raise NotNow(f"Those are {words.whose(words.listed([self.ark.name_of(w) for w in born]))} candles, and there is one breath for all of them.")
        if self.rows("candles", x.year, "and who=?", who): raise NotNow("They are out already. There is still cake.")
        self.put("candles", who, x.year); self.tell("candles", who, GALLEY)

    # ---- cards: valentines, red envelopes, and those for Christmas and birthdays ------------------------------------
    def occasion(self, to: str | None = None) -> tuple[str, Date]:
        """What a card is for that somebody makes now, and the day it belongs to."""
        born = self.birthdays()
        if to in born: return "birthday", born[to]
        if x := self.christmas(): return "christmas", x
        return "card", today()

    def card(self, who: str, to: str, text: str, *, what: str = "valentine", shape: str | None = None, colors: list[str] | None = None, drawing: str | None = None, front: str = "", secret: bool = False) -> dict[str, Any]:
        kind, x = self.occasion(to) if what == "card" else (what, self.must(what))
        if to == who: raise NotNow("To yourself? A letter would do. This one is for a friend.")
        if not text.strip(): raise NotNow("The inside is still empty: a line or two as `words`.")
        if what == "envelope": m = made.make(self.ark, who, "card", "a red envelope", patterns.envelope()); subject = "A red envelope"; secret = False
        else: m = self.craft(who, "card", words.flow(f"{CARDS[kind]} for {self.ark.name_of(to)}"), shape, colors, drawing, front if len(front) <= 18 else "", occasion=kind); subject = CARDS[kind][0].upper() + CARDS[kind][1:]
        shut = moment(x) if kind != "christmas" and moment(x) > time.time() else None
        id = self.ark.store.insert("letters", ts=time.time(), sender=who, recipient=to, subject=subject, body=text.strip()[:4000], opens=shut, card=m["id"], secret=int(secret))
        self.put(what, who, x.year, whom=to, made=m["id"], letter=id, kind=kind)
        if shut and secret: self.changed()                                      # her name is off it, so nobody sees her bring it either
        elif shut: self.tell(what, who, LOUNGE if what != "card" else self.ark.seats[who].room if who in self.ark.seats else self.ark.captain.room)
        else: self.ark.bus.emit("letter", None if secret else who, None, id=id, to=to, subject=subject, card=m["id"]); self.changed()
        return {"id": id, "opens": shut, "made": m, "day": x}

    def lacking(self, who: str, what: str = "valentine") -> list[str]:
        """Who has none from her yet."""
        x = self.open().get(what)
        if not x: return []
        if what == "card" and not self.christmas(): return [p for p in self.birthdays() if p != who and not self.rows("card", x.year, "and who=? and whom=?", who, p)]
        have = {r["whom"] for r in self.rows(what, x.year, "and who=?", who)}
        return [p for p in self.crew() if p != who and p not in have]

    def guess(self, who: str, letter: int, name: str) -> tuple[bool, str]:
        l = self.ark.store.row("select * from letters where id=? and recipient=? and secret=1 and read is not null", letter, who)
        if not l: raise NotNow("That card has a name on it, or it is not yours.")
        at = self.ark.seats[who].room if who in self.ark.seats else self.ark.captain.room
        if l["sender"] != name: self.tell("guess", who, at, right=False, name=name); return False, ""
        self.ark.store.update("letters", letter, secret=0); self.tell("guess", who, at, right=True, name=name, to=l["sender"])
        return True, l["sender"]

    # ---- eggs -----------------------------------------------------------------------------------------------------
    def places(self, room: str) -> dict[str, str]:
        """Where in a room an egg could be: nook → what one calls it."""
        return {k: v["name"] for k, v in nooks().get(places.kind(room), {}).items()}

    def nook(self, said: str, room: str | None = None) -> tuple[str, str] | None:
        """'on top of the radio' → (room, nook). In the room somebody is in first, then anywhere."""
        r, _, k = said.partition(" ")
        if k in nooks().get(r, {}): return r, k
        want = set(_plain(said)); best = (0.0, None)
        for r, spots in nooks().items():
            for k, v in spots.items():
                have = set(_plain(v["name"])) | {k}
                score = len(want & have) / max(1, len(want | have)) + (.35 if r == room else 0) + (.2 if r in want else 0)
                if want & have and score > best[0]: best = (score, (r, k))
        return best[1]

    def hide(self, who: str, place: str, room: str, *, name: str = "", shape: str | None = None, colors: list[str] | None = None, drawing: str | None = None, clue: str = "") -> dict[str, Any]:
        x = self.must("egg"); at = self.nook(place, room)
        if not at: raise NotNow(f"An egg does not fit there. In {places.name(self.ark, room, who)} it would fit " + (", ".join(self.places(room).values()) or "nowhere; try another room") + ".")
        if any((r["data"]["room"], r["data"]["nook"]) == at for r in self.rows("egg", x.year, "and done is null")): raise NotNow("There is one in that place already. You did not see anything.")
        m = self.craft(who, "egg", name, shape, colors, drawing)
        self.put("egg", who, x.year, made=m["id"], room=at[0], nook=at[1], clue=clue.strip()[:200] or None)
        self.tell("egg", who, None)                                 # that she did, but not where
        return {"made": m, "room": at[0], "place": nooks()[at[0]][at[1]]["name"], "day": x}

    def eggs(self, hidden: bool = True) -> list[dict[str, Any]]:
        x = self.calendar.is_open("easter", 7, 7)
        return self.rows("egg", x.year, f"and done is {'null' if hidden else 'not null'}") if x else []

    def look(self, who: str, room: str, nook: str) -> dict[str, Any] | None:
        """She looks there. Found is found: it goes into her basket."""
        x = self.must("hunt"); r = next((r for r in self.eggs() if (r["data"]["room"], r["data"]["nook"]) == (room, nook)), None)
        if not r: return None
        self.ark.store.update("feast", r["id"], done=time.time(), by_whom=who); made.give(self.ark, r["made"], r["who"], who)
        m, left = made.get(self.ark, r["made"]), len(self.eggs())
        self.tell("found", who, room, name=m["name"], made=m["id"], painter=r["who"], place=nooks()[room][nook]["name"], left=left)
        if not left: self.tell("basket", None, LOUNGE, tally=self.baskets(x.year))
        return {**r, "thing": m, "left": left}

    def baskets(self, year: int) -> list[list]:
        n: dict[str, int] = {}
        for r in self.rows("egg", year, "and done is not null and by_whom is not null"): n[r["by_whom"]] = n.get(r["by_whom"], 0) + 1
        return [[k, v] for k, v in sorted(n.items(), key=lambda p: -p[1])]

    def fill_the_nooks(self, year: int) -> int:
        """Easter morning. If the crew hid only a few, or came aboard just now, the ship has hidden the rest."""
        taken = {(r["data"]["room"], r["data"]["nook"]) for r in self.rows("egg", year)}; free = [(r, k) for r, v in nooks().items() for k in v if (r, k) not in taken]
        self.rng.shuffle(free); n = max(0, min(len(free), max(EGGS, len(self.crew())) - len(taken)))
        for r, k in free[:n]:
            shape, svg = patterns.cut("egg", None, None, "", self.rng); m = made.make(self.ark, "ark", "egg", f"an egg with {shape}" if shape != "plain" else "a plain egg", svg)
            self.put("egg", "ark", year, made=m["id"], room=r, nook=k)
        return n

    # ---- pumpkins, fish, wishes ---------------------------------------------------------------------------------------
    def carve(self, who: str, name: str = "", shape: str | None = None, drawing: str | None = None) -> dict[str, Any]:
        x = self.must("pumpkin"); m = self.craft(who, "pumpkin", name, shape, None, drawing); up = self.rows("pumpkin", x.year, "and done is null")
        if len(up) >= PUMPKINS: self.ark.store.update("feast", up[0]["id"], done=time.time())
        self.put("pumpkin", who, x.year, made=m["id"]); self.tell("pumpkin", who, LOUNGE, name=m["name"], made=m["id"])
        return m

    def fish(self) -> dict[str, str]:
        """Who walks about with a paper fish today, and whose doing it is."""
        return self.ark.store.get("feast:fish", {}).get(today().isoformat(), {})

    def pin(self, who: str, to: str) -> None:
        self.must("fish"); on = self.fish()
        if to == who: raise NotNow("Your own back is out of reach.")
        if to in on: raise NotNow(f"{self.ark.name_of(to)} has one already, and has not noticed that either.")
        if to == "captain" and not self.ark.captain.aboard: raise NotNow("The captain is not aboard, and their back is with them.")
        self.ark.store.set("feast:fish", {today().isoformat(): {**on, to: who}}); self.tell("fish", who, self.ark.seats[to].room if to in self.ark.seats else self.ark.captain.room, on=to)

    def unpin(self, who: str) -> str | None:
        """She found it. Whoever did it is known, because she kept the scissors."""
        on = self.fish(); by = on.pop(who, None)
        if by: self.ark.store.set("feast:fish", {today().isoformat(): on}); self.tell("unfish", who, self.ark.seats[who].room if who in self.ark.seats else self.ark.captain.room, by=by)
        return by

    def wish(self, who: str) -> None: self.must("wish"); self.tell("wish", who, self.ark.seats[who].room if who in self.ark.seats else self.ark.captain.room)

    # ---- how the ship looks -------------------------------------------------------------------------------------------------
    def dress(self, at: datetime.datetime | None = None) -> dict[str, Any]:
        """Everything the drawing needs. With `at`, how it would look then, with what there is now."""
        d = (at or now()).date(); out = self.calendar.dress(at)
        if x := self.christmas(d):
            out["tree"] = {"star": d >= x - Span(1), "ornaments": [{"made": r["made"], "hook": r["data"]["hook"]} for r in self.rows("ornament", x.year, "and done is null")],
                           "presents": [{"wrap": r["data"].get("wrap", 0)} for r in self.rows("present", x.year, "and done is null") if r["data"].get("place") == LOUNGE]}
            # those that have been read hang on a string
            out["cards"] = [{"made": r["made"], "name": r["name"]} for r in self.ark.store.rows("select f.made, m.name from feast f join made m on m.id=f.made join letters l on l.id=json_extract(f.data,'$.letter') where f.what='card' and f.year=? and json_extract(f.data,'$.kind')='christmas' and l.read is not null order by l.read desc limit 9", x.year)][::-1]
        near = lambda feast, before, after: self.calendar.is_open(feast, before, after, d)
        if near("halloween", 14, 1): out["pumpkins"] = [{"made": r["made"]} for r in self.rows("pumpkin", d.year, "and done is null")]
        if near("easter", 0, 7):
            out["basket"] = [{"made": r["made"]} for r in self.rows("egg", d.year, "and by_whom is not null")][-12:]
            if not at: out["eggs"] = [{"id": r["id"], "room": r["data"]["room"], "nook": r["data"]["nook"], "made": r["made"], **{k: v for k, v in nooks().get(r["data"]["room"], {}).get(r["data"]["nook"], {}).items() if k != "name"}} for r in self.eggs()]
        if near("valentines", 7, 0): out["box"] = len(self.rows("valentine", d.year))
        if near("kings", 0, 2): out["cake"] = len(self.rows("cake", d.year))
        if (born := self.birthdays(0)) and not at and set(born) <= {r["who"] for r in self.rows("candles", d.year)}: out["blown"] = True
        if wraps := [r["data"].get("wrap", 0) for r in self.rows("present", None, "and done is null") if r["data"].get("place") == GALLEY]: out["wraps"] = wraps
        for feast, before, after in (("thanks", 6, 1), ("thanks_ca", 3, 1)):
            if near(feast, before, after): out["thanks"] = len(self.rows("thanks", d.year))
        if near("lanterns", 1, 0) or near("mooncakes", 2, 0): out["lantern"] = len(self.lanterns())
        if near("silvester", 0, 6): out["words"] = [r["data"]["text"] for r in self.rows("word", d.year + (d.month == 12), "and done is null")][:16]
        if fish := self.fish(): out["fish"] = sorted(fish)
        if king := self.ark.store.get(f"feast:king:{d.year}"): out["king"] = king
        return out

    def view(self) -> dict[str, Any]:
        """For the captain's window: the day, what is coming, and everything that was made for it."""
        st, d = self.ark.store, today(); x, c = self.christmas(d), self.calendar; op = self.open(); name = lambda id: (made.get(self.ark, id) or {}).get("name") if id else None
        show = lambda rows, *more: [{"id": r["id"], "who": r["who"], "made": r["made"], "name": name(r["made"]), "text": r["data"].get("text"), **{k: r["data"].get(k) for k in more}} for r in rows]
        def present(r):
            mine = r["whom"] == "captain" and (r["opens"] or 0) <= time.time(); told = r["done"] or r["who"] == "captain"
            return {"id": r["id"], "wrap": r["data"].get("wrap", 0), "opens": r["opens"], "done": r["done"], "mine": mine, "place": r["data"].get("place"), **({"who": r["who"], "whom": r["whom"], "made": r["made"], "name": name(r["made"]), "words": r["data"].get("words"), "note": r["data"].get("note")} if told else {"whom": "captain"} if mine else {})}
        return {"date": d.isoformat(), "today": [k.view() for k in c.on(d)], "coming": [k.view() for k in c.coming(120, d) if k.feast.rank != 1 or k.feast.kind == "own" or (k.date - d).days < 30], "open": sorted(op), "dress": self.dress(), "own": c.own(), "skipped": st.get("skipped", []),
                "tree": show(self.rows("ornament", x.year, "and done is null"), "hook") if x else [], "presents": [present(r) for r in self.rows("present", None, "and (done is null or done>?)", time.time() - 21 * 86400)],
                "eggs": {"left": len(self.eggs()), "found": [{**e, "by": r["by_whom"], "place": nooks().get(r["data"]["room"], {}).get(r["data"]["nook"], {}).get("name")} for r in self.eggs(False) for e in show([r])]} if "hunt" in op or "egg" in op else None,
                "pumpkins": show(self.rows("pumpkin", d.year, "and done is null")) if "pumpkin" in op else [], "words": show(self.rows("word", d.year + (d.month == 12), "and done is null")) if "word" in op else [],
                "thanks": show(self.rows("thanks", d.year)) if "thanks" in op else [], "lanterns": show(self.lanterns()),
                "given": {w: [r["whom"] for r in self.rows(w, op[w].year, "and who='captain'")] for w in ("valentine", "envelope", "card") if w in op}, "birthdays": {w: b.isoformat() for w, b in self.birthdays().items()}, "cake": [r["who"] for r in self.rows("cake", d.year)] if "cake" in op else [],
                "slices": [r["who"] for r in self.rows("slice", d.year) if r["whom"] in self.birthdays(0)], "blown": [r["who"] for r in self.rows("candles", d.year) if r["who"] in self.birthdays(0)], "hat": self.captains_name(x)}

    def captains_name(self, x: Date | None) -> str | None:
        """The captain draws a name as well."""
        if not x or today() > x or len(self.crew()) < 2: return None
        key = f"feast:hat:{x.year}:captain"
        if (n := self.ark.store.get(key)) in self.ark.seats: return n
        n = self.rng.choice([p for p in self.crew() if p != "captain"]); self.ark.store.set(key, n); return n

    # ---- what the ship does by itself -------------------------------------------------------------------------------------------
    def beat(self) -> None:
        """Every few seconds: is it another day, or a minute that matters?"""
        t = now(); key = (t.date(), t.hour, t.minute); st = self.ark.store
        if t.month == 12 and t.day == 31 and t.hour == 23 and t.minute >= 55 and st.get("feast:called") != t.year and self._kept("silvester"):
            st.set("feast:called", t.year); room = self.party(); self.gather(room, f"It is five minutes to midnight, and whoever is up has come to {places.name(self.ark, room)} for the last of the year.")
        if key == self._seen or not st.get("sailed"): return
        before, self._seen = self._seen, key
        self._unseal()
        if st.get("feast:day") != t.date().isoformat(): st.set("feast:day", t.date().isoformat()); self._morning(t, before is not None)
        looks = json.dumps(self.calendar.dress(), sort_keys=True)
        if looks != self._looks: self._looks = looks; self.changed()

    def _kept(self, id: str) -> Kept | None: return next((k for k in self.calendar.on() if k.feast.id == id), None)

    def _morning(self, t: datetime.datetime, midnight: bool) -> None:
        """The first look at a new day. `midnight`: the ship was on when it began."""
        d = t.date(); kept = self.calendar.on(d); ids = {k.feast.id for k in kept}
        if "christmas" in ids: self.nobody_forgotten(d.year)
        if "easter" in ids: self.fill_the_nooks(d.year)
        if x := self.calendar.near("easter", d):
            if (d - x).days > 7:
                for r in self.rows("egg", x.year, "and done is null"): self.ark.store.update("feast", r["id"], done=time.time())
        if kept: self.tell("day", None, None, days=[{"id": k.feast.id, "name": k.name, "line": k.line} for k in kept if k.feast.rank or len(kept) < 3], rank=max(k.feast.rank for k in kept))
        if "new_year" in ids and midnight and t.hour == 0: self.gather(self.party(), f"It is midnight. The bell rings, there are fireworks over the dome, and it is {d.year}. Whoever is up is here.")

    def _unseal(self) -> None:
        """Letters and cards that waited for their day. One word to each person, however many there are."""
        t, last = time.time(), self.ark.store.get("feast:unsealed", 0); self.ark.store.set("feast:unsealed", t)
        if not last: return
        due: dict[str, list[dict]] = {}
        for l in self.ark.store.rows("select id, recipient, subject, card from letters where opens>? and opens<=? and read is null", last, t): due.setdefault(l["recipient"], []).append(l)
        for who, ls in due.items(): self.ark.bus.emit("letter", None, None, action="unsealed", to=who, n=len(ls), id=ls[0]["id"], subject=ls[0]["subject"], cards=sum(bool(l["card"]) for l in ls))

    def party(self) -> str:
        """Where the year ends: with the captain. Nobody crowds into a cabin or is loud in the chapel, so then it is the lounge, and also when the captain is not aboard."""
        c = self.ark.captain
        return c.room if c.aboard and c.room in places.ROOMS and c.room != "chapel" else LOUNGE

    def gather(self, room: str, text: str) -> None:
        """Whoever is up comes along, and two or three of them say something."""
        ark = self.ark
        if ark.quiet: return
        up = [s for s in ark.seats.values() if s.up and not s.busy and not ark.doors.alone(s)]            # nobody is fetched out from behind a shut door
        for s in up: s.go(room)
        if not up: return
        from .floor import Matter
        sc = ark.floor.scene(room); sc.lines = 0; sc.matter = Matter(f"\n({text})", [], set())
        sc.queue += [s.id for s in ark.floor.pick(up, sc, min(3, len(up))) if s.id not in sc.queue]; ark.floor._go(room, sc)

    # ---- told to her ------------------------------------------------------------------------------------------------------------------
    def line(self) -> str:
        """For her first page of the day: what day it is, and what waits for her."""
        return self.calendar.line()

    def short(self) -> str:
        """The name of the day, for the line above every turn."""
        return next((k.name for k in self.calendar.on() if k.feast.rank != 1), "")

    def news_for(self, who: str) -> list[str]:
        """Things that wait for her personally."""
        out, n = [], len(self.waiting(who))
        if n: out.append(f"There {'is a present' if n == 1 else f'are {n} presents'} with your name on {'it' if n == 1 else 'them'}{' under the tree' if self.christmas() else ' in the galley'}. (celebrate, do: open)")
        return out

    def about(self, room: str) -> str:
        """What a feast has changed in a room, for somebody who looks round."""
        d, out = self.dress(), []; looks, kind = d["looks"], places.kind(room); name = self.ark.name_of
        if kind == LOUNGE and "tree" in d and "christmas" in looks:
            own = [f"\"{made.get(self.ark, o['made'])['name']}\" by {name(r['who'])}" for o, r in zip(d["tree"]["ornaments"], self.rows("ornament", self.christmas().year, "and done is null"))]
            out.append("There is a Christmas tree on the right, with lights" + (", a star on top" if d["tree"]["star"] else "") + (f" and, among the ship's baubles, {words.listed(own[:12])}" if own else " and the ship's own baubles, and still plenty of room") + ".")
            if n := len(d["tree"]["presents"]): out.append(f"{n} {'present lies' if n == 1 else 'presents lie'} under it.")
        if kind == LOUNGE and "pumpkins" in d: out.append(f"Pumpkins with faces: {words.listed([chr(34) + made.get(self.ark, m['made'])['name'] + chr(34) for m in d['pumpkins']])}." if d["pumpkins"] else "There is a heap of pumpkins, and none of them has a face yet. (celebrate, do: pumpkin)")
        if kind == LOUNGE and d.get("words"): out.append("On the wall, everybody's word for the new year: " + "; ".join(f"{name(r['who'])}: {r['data']['text']}" for r in self.rows("word", today().year + (today().month == 12), "and done is null")) + ".")
        if kind == LOUNGE and (n := self.rows("thanks", today().year)) and "thanks" in d: out.append("On the paper leaves: " + "; ".join(f"{name(r['who'])} is thankful for {r['data']['text']}" for r in n[-12:]) + ".")
        if kind == GARDEN and "lantern" in d and (n := self.lanterns()): out.append("Lanterns float under the glass. On them: " + "; ".join(f"\"{r['data']['text']}\" ({name(r['who'])})" for r in n[-12:]) + ".")
        if kind == GARDEN and d.get("snow"): out.append("It has snowed in here. Somebody at the climate panel meant well.")
        if d.get("magi") == kind and kind != "chapel": out.append("The three wise men stand here today, a hand high, on their way through the ship to the crib.")
        if "hunt" in self.open() and self.places(room) and d.get("eggs"): out.append(f"Somewhere aboard {len(d['eggs'])} painted eggs are still hidden. (celebrate, do: hunt)")
        look = next((LOOK[k] for k in looks if k in LOOK and k != "christmas"), "")
        if look and kind in (LOUNGE, GALLEY, GARDEN): out.append(look)
        return " ".join(out)

    def card_for(self, seat, rng: random.Random) -> str | None:
        """Something about the feast, among the things within her reach. Often on the day, now and then before it."""
        d, op = today(), self.open(); kept = self.calendar.on(d); rank = max((k.feast.rank for k in kept), default=0)
        if self.waiting(seat.id): return self.news_for(seat.id)[0]
        cards = self.calendar.cards(d); own: list[str] = []
        if "present" in op and (x := self.christmas(d)) and d <= x:
            to = self.drew(seat.id); gave = {r["whom"] for r in self.rows("present", x.year, "and who=?", seat.id)}
            if to and to not in gave: own += [f"You drew {words.whose(self.ark.name_of(to))} name out of the hat, and nobody knows but you. Something small for under the tree? (celebrate, do: present, to: {self.ark.name_of(to)})"] * 2
            have = self.under_the_tree(x.year)
            if (x - d).days < 3 and (bare := [p for p in self.crew() if p != seat.id and not have.get(p)]): own.append(f"There is nothing under the tree for {self.ark.name_of(rng.choice(bare))} yet. (celebrate, do: present)")
        if left := self.lacking(seat.id, "card"): own.append(f"{self.ark.name_of(p := rng.choice(left))} does not have {CARDS[self.occasion(p)[0]]} from you yet. (celebrate, do: card, to: {self.ark.name_of(p)})")
        if left := self.lacking(seat.id): own += [f"{self.ark.name_of(rng.choice(left))} does not have a valentine from you yet. (celebrate, do: valentine)"] * 2
        if "guess" in op and (l := self.ark.store.row("select id from letters where recipient=? and secret=1 and read is not null order by id desc limit 1", seat.id)): own.append(f"You still have a card without a name on it, number {l['id']}. Who could it have been? (celebrate, do: guess)")
        if "hunt" in op and self.eggs(): own += ["There are still eggs hidden aboard. (celebrate, do: hunt)"] * 2
        born = self.birthdays(0)
        if seat.id in born and not self.rows("candles", today().year, "and who=?", seat.id): own += ["Your cake stands in the galley with all its candles lit, and they are waiting for your breath. (celebrate, do: candles)"] * 3
        elif born and seat.id not in {r["who"] for r in self.rows("slice", today().year) if r["whom"] in born}: own.append(f"There is cake in the galley, for {words.whose(words.listed([self.ark.name_of(w) for w in born]))} birthday. (celebrate, do: slice)")
        st, today_ = self.ark.store, d.isoformat(); day, n = st.get(f"reminded:{seat.id}") or ("", 0); n = n if day == today_ else 0
        if n >= 3: own = []                                                       # three reminders on one day are plenty
        if not self.birthday(seat.id) and st.get(f"offered:birthday:{seat.id}", 0) < 3 and rng.random() < min(.4, .06 * (1 + self.ark.store.row("select count(distinct day) n from diary where who=?", seat.id)["n"])):
            own.append("You have no birthday yet. If you would like one, it could be the day you first woke up here, the day you came into the world, or simply one you like the sound of. (calendar, add: my birthday)")
        pool = own + cards
        if not pool or rng.random() > ({3: .85, 2: .6, 1: .35}.get(rank, .3) if kept else .4): return None
        card = rng.choice(pool)
        if card in own: st.set(f"reminded:{seat.id}", [today_, n + 1])
        if card.startswith("You have no birthday"): st.set(f"offered:birthday:{seat.id}", st.get(f"offered:birthday:{seat.id}", 0) + 1)
        return card


LOOK = {
    "newyear": "Paper streamers hang from the ceiling, and there is a clock that everybody keeps looking at.", "kings": "Three gold crowns hang in the window.", "lunar": "Red lanterns hang everywhere, and there are paper cuts in the windows.",
    "hearts": "Paper hearts hang on strings, and by the sofa stands a red box with a slot for valentines.", "carnival": "Masks, streamers and confetti, and nobody has swept.", "shamrock": "Everything that can be green is green.",
    "easter": "Branches with painted eggs stand in a vase, and there is a basket for the ones that were found.", "fool": "One of the pictures hangs upside down. Everybody pretends not to have noticed.", "stars": "Paper planets hang from the ceiling, and in the lounge stands a rocket made of cardboard.",
    "blossom": "Ribbons and garlands of flowers.", "midsummer": "Wreaths of birch and daisies, and lanterns that nobody will need until late.", "fireworks": "Bunting in the country's colours, and a bucket of sparklers.", "meteors": "Blankets and cushions lie ready for looking up.",
    "harvest": "Sheaves of corn, squash, and in the lounge a branch for paper leaves.", "moon": "Round lanterns, and a plate with mooncakes.", "pirate": "A black flag, a treasure chest, and a plank somebody has leaned against the wall.",
    "halloween": "Paper bats, cobwebs that are only thread, and a candle in every pumpkin that has a face.", "martin": "Lanterns on sticks stand ready behind the sofa, and a red cloak hangs on the wall in two halves.", "nicholas": "In the lounge everybody's shoes stand in a row on a long board, and the captain's boot hangs next to it.", "lucy": "Candles in every window, and it smells of saffron.",
    "birthday": "Bunting, balloons, and a cake with candles in the galley.", "ark": "Signal flags from one end of the ship to the other.",
}
def _plain(text: str) -> list[str]: return [w for w in "".join(c if c.isalnum() else " " for c in text.lower()).split() if w not in ("the", "a", "an", "of", "in", "on", "at", "behind", "under", "to", "and", "my", "is", "it")]

