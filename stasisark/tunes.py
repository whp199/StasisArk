"""The tunes of the music box in the lounge: how they are written down, how they are read, and those that were in it from the start.

A tune is text, in the letters folk musicians use on the internet (ABC), cut down to what a comb
of steel can play:

    M:3/4 L:1/8 K:F Q:100                       the metre, how long a bare letter is, the key, beats in a minute
    C>C | "F"D2 C2 F2 | "C"E4 C>C | ...         the tune, and in quotation marks a chord for the box to break up below it

`read` checks a tune and says in one sentence what is wrong with it. `Score.pins` is what the
engine plays. `look` tells in words how a tune runs, because not every mind aboard hears.
"""

from __future__ import annotations

import functools
import math
import random
import re
import time
import unicodedata
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterator, NamedTuple

from . import holidays

LOW, HIGH = 40, 88                      # the comb: 49 teeth, E,, to e' as they are written. They sound an octave higher, as small things of steel do
PINS, LONG = 400, 180                   # what goes on the cylinder: so many pins, and so many seconds
LETTERS = 6000                          # characters in one tune
NEWEST = 40                             # so many of the crew's own tunes are on a list at a time; the older ones are found by name

HOW = """At the top: M: is the metre, L: how long a bare letter is, K: the key, Q: the pace, beats in a minute from 30 to 240. Then the notes, with | after every bar.
C D E F G A B is the octave from middle C, and c d e f g a b the one above it. C, is an octave lower and c' an octave higher; the comb has 49 teeth, from E,, to e'.
A2 is twice as long as A, A3/2 one and a half times, A/2 half as long. A>B is long and short, A<B short and long, (3ABC three in the time of two, and z a rest.
^F is F sharp, _B is B flat, =F is neither, and that holds until the end of the bar. A2-|A2 is one long note. [CEG] are three teeth at once.
|: and :| stand around what is played twice, with |1 ... :|2 ... if it ends differently the second time.
A chord in quotation marks before a note, "G" or "Am" or "D7", is broken up quietly below the tune. V:2 on a line of its own begins a second voice instead.
There is room for 400 pins, repeats included, and for three minutes."""
EXAMPLE = """M:3/4 L:1/4 K:G Q:90
D | "G"G2 B/A/ | "C"G2 E | "D"F2 A | "G"G2 D | "G"G2 B/A/ | "C"G c e | "D"d2 F | "G"G2 |]"""

STEPS = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
SIGNS = {"^": 1, "^^": 2, "_": -1, "__": -2, "=": 0}
FIFTHS = "FCGDAEB"                      # the order in which a key takes its sharps; its flats come from the other end
MODES = {"major": 0, "maj": 0, "ionian": 0, "ion": 0, "minor": -3, "min": -3, "m": -3, "aeolian": -3, "aeo": -3, "dorian": -2, "dor": -2, "mixolydian": -1, "mix": -1, "phrygian": -4, "phr": -4, "lydian": 1, "lyd": 1, "locrian": -5, "loc": -5}
CHORDS = {"": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11), "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "dim": (0, 3, 6), "dim7": (0, 3, 6, 9), "m7b5": (0, 3, 6, 10), "aug": (0, 4, 8), "sus4": (0, 5, 7), "sus2": (0, 2, 7), "5": (0, 7), "9": (0, 4, 10)}
ALIAS = {"maj": "", "M": "", "add9": "", "min": "m", "-": "m", "min7": "m7", "-7": "m7", "M7": "maj7", "o": "dim", "°": "dim", "o7": "dim7", "°7": "dim7", "+": "aug", "sus": "sus4", "7sus4": "sus4", "ø": "m7b5"}

FIELD = re.compile(r"""\[?(?:
    (?P<M>M):\s*(?P<metre>C\||C|\d{1,3}/\d{1,3}) | (?P<L>L):\s*(?P<unit>\d{1,3}/\d{1,3}|1\b) |
    (?P<Q>Q):[ \t]*(?:"[^"\n]*"[ \t]*)?(?:(?P<beat>\d{1,3}/\d{1,3})[ \t]*=[ \t]*)?(?P<pace>\d{1,4})(?:[ \t]*"[^"\n]*")? |
    (?P<K>K):\s*(?P<tonic>[A-G][#b]?)(?:\s*(?P<mode>(?i:major|minor|maj|min|ionian|ion|dorian|dor|mixolydian|mix|aeolian|aeo|phrygian|phr|lydian|lyd|locrian|loc))|(?P<m>m))?(?![A-Za-z:#])(?:\s+clef=\w+)? |
    (?P<V>V):\s*(?P<voice>\w+)(?:\s+(?:\w+=(?:"[^"\n]*"|\S+)|treble|bass|alto|tenor)(?=\s|$))*
    )[ \t]*\]?""", re.X)
SAID = re.compile(r"[ \t]*([A-Za-z]):(?![|:])(.*?)(?=\s\[?[MLQKVTC]:|\n|$)")             # a title, a composer, words to sing: whatever is not played
MUSIC = re.compile(r"""
    (?P<gap>[\s\\`y]+ | ![^!\n]*! | \+[a-z]+\+ | "[\^_<>@][^"\n]*" | [.~] | [LMOPSTuv](?=[\^_=A-Ga-g]))      # room, and signs for players who have fingers
  | "(?P<chord>[^"\n]*)"
  | (?P<line>:*\|[|\]]?:*|\[\||::)(?:\s*\[?(?P<turn>\d))? | \[(?P<turn2>\d)
  | \{/?(?P<grace>[^}\n]*)\}
  | \[(?P<tones>[\^_=A-Ga-g,'\d/\s-]+)\](?P<long3>\d{0,4}(?:/+\d{0,4})?)
  | \((?P<tuplet>\d)(?::(?P<into>\d?))?(?::(?P<count>\d?))? | (?P<slur>[()])
  | (?P<sign>\^\^|__|[\^_=])?(?P<letter>[A-Ga-g])(?P<octave>[,']*)(?P<long>\d{0,4}(?:/+\d{0,4})?)
  | (?P<rest>[zxZ])(?P<long2>\d{0,4}(?:/+\d{0,4})?)
  | (?P<broken>>+|<+) | (?P<tie>-)""", re.X)
TONE = re.compile(r"(\^\^|__|[\^_=])?([A-Ga-g])([,']*)(\d{0,4}(?:/+\d{0,4})?)")
RIGHT = {"M": "The metre looks like M:3/4 or M:6/8.", "L": "The length of a bare letter looks like L:1/8.", "Q": "The pace is a number of beats in a minute, such as Q:90.", "K": "A key looks like K:C, K:Bb, K:F#m or K:D dorian.", "V": "A second voice begins with V:2 on a line of its own."}
ODD = {"#": "A sharp stands before its note: ^F.", "♯": "A sharp stands before its note: ^F.", "♭": "A flat stands before its note: _B.", "&": RIGHT["V"], "[": "Teeth that sound together are written [CEG].", '"': "A quotation mark is not closed.", "{": "Small notes before a note are written {Bc}.",
       "'": "The mark for the octave comes right after the letter: c'2.", ",": "The mark for the octave comes right after the letter: C,2.", ":": "What is played twice stands between |: and :|."}

Whole = Fraction                        # every time in a score is counted in whole notes, and three thirds are exactly one


class NotATune(ValueError):
    """The text is a sentence for whoever wrote it. What it quotes is cut short."""
    def __init__(self, why: str): super().__init__(re.sub(r"\S{40,}", lambda m: m[0][:30] + "…", why))


# ---- a tune as it is played ---------------------------------------------------------------------
class Note(NamedTuple):
    at: Whole
    long: Whole
    pitch: int                          # as written, on the MIDI scale: 60 is C
    part: int = 0                       # 0 the tune, 1 another voice, 2 a broken chord
    ahead: int = 0                      # a small note, so many places before the one that stands here


@dataclass(slots=True)
class Score:
    """Repeats gone through, ties joined, chords broken."""
    name: str
    metre: str
    bar: Whole
    key: str                            # "F major"
    home: int                           # where it comes to rest, 0 for C to 11 for B
    beat: Whole
    pace: int                           # beats in a minute
    notes: list[Note]
    long: Whole
    pickup: Whole                       # what comes before the first bar line, if that is not a whole bar
    uneven: list[int] = field(default_factory=list)       # bars that do not add up when the repeats are played
    flat: bool = False                  # a key with flats: its tones are called B flat and not A sharp

    @property
    def seconds(self) -> float: return self.time(self.long)
    @property
    def bars(self) -> int: return math.ceil((self.long - self.pickup) / self.bar)

    def time(self, at: Whole) -> float: return float(at / self.beat) * 60 / self.pace

    def top(self) -> list[Note]:
        """The tune alone, one note at a time."""
        best: dict[Whole, Note] = {}
        for n in self.notes:
            if not n.part and not n.ahead and (n.at not in best or n.pitch > best[n.at].pitch): best[n.at] = n
        return [best[k] for k in sorted(best)]

    def pins(self) -> list[list[float]]:
        """For the engine: when, which tooth (as it sounds, an octave above what is written) and how firmly. How long a note is written makes no difference to a tooth of steel."""
        def firm(n: Note) -> float: return .5 if n.ahead else .55 if n.part == 1 else .4 if n.part == 2 else .95 if (n.at - self.pickup) % self.bar == 0 else .86
        return sorted([round(max(0, self.time(n.at) - .065 * n.ahead), 4), n.pitch + 12, firm(n)] for n in self.notes)


# ---- reading ------------------------------------------------------------------------------------
class Sound(NamedTuple):
    """What stands in a bar: teeth that sound together, or none for a rest."""
    long: Whole
    teeth: tuple[int, ...]
    grace: tuple[int, ...] = ()
    chord: tuple | None = None          # a chord that begins here: see `chord`
    tied: bool = False


@dataclass(slots=True)
class Bar:
    number: int                         # 0 for the pickup
    full: Whole
    text: str = ""
    sounds: list[Sound] = field(default_factory=list)
    opens: bool = False                 # |: stands before it
    closes: bool = False                # :| stands after it
    ends: bool = False                  # any line but a plain one stands after it
    first: bool = False                 # it belongs to the first of two endings

    @property
    def long(self) -> Whole: return sum((s.long for s in self.sounds), Whole(0))


def read(text: str, name: str = "") -> Score:
    """Text → Score, or NotATune with a sentence about the bar that is wrong."""
    text = re.sub(r"(?m)%.*$", "", (text or "").replace("\\n", "\n").replace("\r", "")).strip()
    if len(text) > LETTERS: raise NotATune(f"That is {len(text):,} characters long, and a tune for the box has at most {LETTERS:,}.")
    return _Reader(text, name).score()


class _Reader:
    """Goes through the text once, voice by voice and bar by bar."""

    def __init__(self, text: str, name: str):
        self.text, self.name, self.i, self.end, self.start = text, name, 0, 1, 0        # where it is, how far that reaches, and where this bar began
        self.metre, self.full, self.unit, self.pace, self.beat = "4/4", Whole(1), Whole(1, 8), 100, None
        self.key, self.home, self.sharps = "C major", 0, {}
        self.voices: dict[str, list[Bar]] = {}
        self.voice = "1"
        self._forget()

    def _forget(self) -> None:
        self.signs: dict[str, int] = {}                             # sharps and flats that hold until the bar line
        self.chord, self.grace, self.stretch, self.tuplet = None, (), None, None

    @property
    def bars(self) -> list[Bar]: return self.voices.setdefault(self.voice, [Bar(1, self.full)])

    def wrong(self, why: str) -> NotATune:
        """The sentence, with the bar it is about and the last few signs of it."""
        b = self.bars[-1]; said = " ".join((b.text + self.text[self.start:self.end]).split()); more = "" if self.voice == next(iter(self.voices)) else f" of voice {self.voice}"
        return NotATune(f"Bar {b.number or 1}{more}{f' ({said[-60:]})' if said else ''}: {why}")

    def score(self) -> Score:
        while self.i < len(self.text):
            self.end = self.i + 1; fresh = not self.voices or not self.voices[self.voice][-1].sounds
            if (self.i == 0 or self.text[self.i - 1] == "\n" or not self.voices) and (m := SAID.match(self.text, self.i)) and m[1] not in RIGHT:
                if m[1] == "T": self.name = self.name or m[2].strip()[:80]
                self.i = m.end(); self.start = self.i if fresh else self.start; continue
            if m := FIELD.match(self.text, self.i): self.end = m.end(); self._field(m); self.i = m.end(); self.start = self.i if fresh else self.start; continue
            if m := re.compile(r"\[?([MLQKV]):\s*([^\s\]|]*)").match(self.text, self.i): raise NotATune(f"I cannot read {m[1]}:{m[2]}. {RIGHT[m[1]]}")
            m = MUSIC.match(self.text, self.i)
            if not m: raise self._unknown(self.text[self.i])
            self.end = m.end()
            if not m["gap"] and not m["slur"]: self._music(m)
            self.i = m.end()
        for self.voice in self.voices: self._line(None)
        return self._together()

    def _unknown(self, c: str) -> NotATune:
        return self.wrong(f"I cannot read \"{c}\" there. " + (ODD.get(c) or ("A number stands after its note: A2." if c.isdigit() else "The notes are C D E F G A B and c d e f g a b, and z is a rest.")))

    def _field(self, m) -> None:
        """One of the five letters with a colon."""
        if m["M"]:
            metre = {"C": "4/4", "C|": "2/2"}.get(m["metre"], m["metre"]); a, b = map(int, metre.split("/"))
            if b not in (1, 2, 4, 8, 16) or not 1 <= a <= 24: raise NotATune(f"I cannot count M:{metre}. {RIGHT['M']}")
            if self.voices and Whole(a, b) != self.full: raise self.wrong("The box keeps one metre from beginning to end, so M: stands at the top.")
            self.metre, self.full = metre, Whole(a, b)
        elif m["L"]:
            a, b = map(int, (m["unit"] + "/1").split("/")[:2])
            if not b or not Whole(1, 64) <= Whole(a, b) <= 1: raise NotATune(f"I cannot count L:{m['unit']}. {RIGHT['L']}")
            self.unit = Whole(a, b)
        elif m["Q"]:
            if self.voices: raise self.wrong("The spring has one pace for the whole tune, so Q: stands at the top.")
            a, b = map(int, m["beat"].split("/")) if m["beat"] else (0, 1)
            self.pace, self.beat = int(m["pace"]), Whole(a, b) if a and b else None
            if not 30 <= self.pace <= 240: raise NotATune(f"Q:{self.pace} is no pace for this spring. It turns the cylinder at 30 to 240 beats in a minute.")
        elif m["K"]:
            mode = (m["mode"] or m["m"] or "major").lower(); letter, sign = m["tonic"][0], {"#": 1, "b": -1}.get(m["tonic"][1:], 0)
            n = FIFTHS.index(letter) - 1 + 7 * sign + MODES[mode]
            if abs(n) > 7: raise NotATune(f"K:{m['tonic']} {mode} would have {abs(n)} {'sharps' if n > 0 else 'flats'}. The same key has another name with fewer.")
            self.sharps = {**{x: 1 for x in FIFTHS[:max(n, 0)]}, **{x: -1 for x in FIFTHS[::-1][:max(-n, 0)]}}
            if not self.voices: self.home = (STEPS[letter] + sign) % 12; self.key = f"{letter}{('', ' sharp', ' flat')[sign]} {next(k for k, v in MODES.items() if v == MODES[mode])}"
        else:
            if len(self.voices) > 3 and m["voice"] not in self.voices: raise NotATune("Four voices are as many as one comb can tell apart.")
            if self.voices: b = self.bars[-1]; b.text += self.text[self.start:self.i]
            self.voice = m["voice"]; self._forget(); self.bars; self.start = m.end()

    def _music(self, m) -> None:
        if m["line"] or m["turn2"]: return self._line(m["line"] or "", int(m["turn"] or m["turn2"] or 0))
        bar = self.bars[-1]; last = bar.sounds[-1] if bar.sounds else None
        if m["chord"] is not None:
            self.chord = chord(m["chord"])
            if self.chord is None: raise self.wrong(f"I do not know the chord \"{m['chord'][:24]}\". Chords look like \"G\", \"Am\", \"D7\", \"Bbmaj7\" or \"C/E\".")
        elif m["grace"] is not None: self.grace = tuple(self._pitch(*t.groups()[:3]) for t in TONE.finditer(m["grace"]))
        elif m["tuplet"]:
            n = int(m["tuplet"])
            if n < 2: raise self.wrong("(3ABC is three notes in the time of two.")
            self.tuplet = [Whole(int(m["into"] or {2: 3, 4: 3, 8: 3}.get(n, 2 if n < 6 else 4)), n), int(m["count"] or n)]
        elif m["broken"]:
            if not last or self.stretch: raise self.wrong(f"{m['broken']} stands between two notes, as in A>B.")
            n = 2 ** len(m["broken"]); long, short = Whole(2 * n - 1, n), Whole(1, n)
            a, self.stretch = (long, short) if m["broken"][0] == ">" else (short, long); bar.sounds[-1] = last._replace(long=last.long * a)
        elif m["tie"]:
            if last and last.teeth: bar.sounds[-1] = last._replace(tied=True)
        elif m["rest"] == "Z":                                       # so many bars of silence
            n = int(m["long2"]) if (m["long2"] or "").isdigit() else 1
            if bar.sounds or not 1 <= n <= 32: raise self.wrong("Z is a whole bar of rest, and Z4 are four of them.")
            for k in range(n):
                self._add(self.full, ())
                if k < n - 1: self._line("|")
        elif m["rest"]: self._add(self._long(m["long2"]), ())
        elif m["tones"]:
            tones = [t.groups() for t in TONE.finditer(m["tones"])]
            if not tones: raise self.wrong(ODD["["])
            self._add(self._long(tones[0][3]) * self._long(m["long3"]) / self.unit, tuple(sorted({self._pitch(*t[:3]) for t in tones})))
            if "-" in m["tones"]: bar.sounds[-1] = bar.sounds[-1]._replace(tied=True)
        else: self._add(self._long(m["long"]), (self._pitch(m["sign"], m["letter"], m["octave"]),))

    def _add(self, long: Whole, teeth: tuple[int, ...]) -> None:
        if self.stretch: long *= self.stretch; self.stretch = None
        if self.tuplet:
            long *= self.tuplet[0]; self.tuplet[1] -= 1
            if not self.tuplet[1]: self.tuplet = None
        self.bars[-1].sounds.append(Sound(long, teeth, self.grace if teeth else (), self.chord)); self.chord = None
        if teeth: self.grace = ()

    def _long(self, said: str | None) -> Whole:
        """'3/2' is one and a half bare letters, '/' a half and '//' a quarter."""
        m = re.fullmatch(r"(\d*)(/*)(\d*)", said or ""); a, b = int(m[1] or 1), int(m[3]) if m[3] else 2 ** len(m[2])
        if not 1 <= a <= 64 or not 1 <= b <= 64: raise self.wrong(f"A note cannot be {said} long.")
        return self.unit * Whole(a, b)

    def _pitch(self, sign: str | None, letter: str, octave: str) -> int:
        n, bars = letter.upper(), self.bars
        if sign: self.signs[n] = SIGNS[sign]
        p = 12 * (6 if letter.islower() else 5) + 12 * (octave.count("'") - octave.count(",")) + STEPS[n]
        before = bars[-2].sounds[-1] if len(bars) > 1 and not bars[-1].sounds and bars[-2].sounds else None
        if n not in self.signs and before and before.tied and (same := [t for t in before.teeth if abs(t - p) < 2]): p = same[0]          # tied over the bar line, a note stays what it was
        else: p += self.signs.get(n, self.sharps.get(n, 0))
        if not LOW <= p <= HIGH: raise self.wrong(f"{sign or ''}{letter}{octave} is too {'low' if p < LOW else 'high'} for the comb, which goes from E,, to e'. Perhaps the whole tune an octave {'higher' if p < LOW else 'lower'}?")
        return p

    def _line(self, line: str | None, turn: int = 0) -> None:
        """A bar line, or None for the end of a voice: is the bar behind it whole?"""
        bars = self.bars; b = bars[-1]
        if turn > 2: raise self.wrong("Whatever stands between |: and :| is played twice, so there is an ending |1 and an ending |2 and no other.")
        if self.stretch: raise self.wrong("After > or < comes another note in the same bar.")
        if self.tuplet: raise self.wrong("There are fewer notes after the bracket than it promises: (3ABC has three.")
        if b.sounds:
            if line is not None: b.text += self.text[self.start:self.i]; self.start = self.i
            b.ends, b.closes = line != "|", bool(line) and line.startswith(":")
            if b.long > b.full or b.long < b.full and not b.ends and len(bars) > 1 and not bars[-2].ends: raise self._sum(b)
            if len(bars) == 1 and b.long < b.full: b.number = 0
            bars.append(Bar(b.number + 1, self.full, first=b.first and not b.ends))
        elif line and len(bars) > 1:                                 # two lines with nothing between them
            bars[-2].ends |= line != "|"; bars[-2].closes |= line.startswith(":"); b.first &= not bars[-2].closes
        if line and line.endswith(":"): bars[-1].opens = True
        if turn: bars[-1].first = turn == 1
        self.start = self.i + len(line or ""); self.signs = {}

    def _sum(self, b: Bar) -> NotATune:
        """How long the bar is and how long it should be, in the largest notes that measure both."""
        d = math.lcm(b.long.denominator, b.full.denominator, 4)
        what = {4: "quarters", 8: "eighths", 16: "sixteenths", 32: "thirty-seconds"}.get(d, f"parts of 1/{d}")
        said = " ".join(b.text.split()); b.text, self.start = "", self.i
        return NotATune(f"Bar {b.number}{'' if self.voice == next(iter(self.voices)) else f' of voice {self.voice}'} ({said[-60:]}) is {b.long * d} {what} long, and a bar of {self.metre} holds {b.full * d}.")

    def _together(self) -> Score:
        """All voices on one cylinder."""
        voices = {k: [b for b in bars if b.sounds] for k, bars in self.voices.items()}; voices = {k: v for k, v in voices.items() if v}
        if not any(s.teeth for v in voices.values() for b in v for s in b.sounds): raise NotATune("There is not one note in that.")
        if not any(s.teeth for b in next(iter(voices.values())) for s in b.sounds): raise NotATune("The first voice is the tune, and there is not one note in it.")
        a, b = map(int, self.metre.split("/")); beat = self.beat or (Whole(3, b) if a > 3 and a % 3 == 0 and b > 4 else Whole(1, b))             # in 6/8 one counts to two
        notes, long, order = [], Whole(0), []
        for k, bars in voices.items():
            mine = list(_played(bars)); got, end = _roll(mine, int(bool(order)))
            if order and abs(end - long) >= self.full: raise NotATune(f"Voice {k} ends after {float(end / self.full):.3g} of {float(long / self.full):.3g} bars, and all voices end together. Z is a whole bar of rest, to fill it up.")
            order = order or mine; notes += got; long = max(long, end)
        s = Score(self.name, self.metre, self.full, self.key, self.home, beat, self.pace, sorted(notes), long, order[0].long if order[0].long < self.full else Whole(0), _uneven(order), any(v < 0 for v in self.sharps.values()))
        if s.bars < 1: raise NotATune(f"That does not even fill one bar of {self.metre}.")
        if len(notes) > PINS: raise NotATune(f"That makes {len(notes)} notes when the repeats are played, and the cylinder has room for {PINS} pins.")
        if s.seconds > LONG: raise NotATune(f"At this pace it lasts {round(s.seconds)} seconds, and the spring runs for {LONG}. Shorter, or faster with Q:?")
        s.notes = sorted({*s.notes, *_broken(s, order)})
        return s


def _played(bars: list[Bar]) -> Iterator[Bar]:
    """The bars in the order in which one hears them."""
    i = start = 0; again = False
    while i < len(bars):
        b = bars[i]
        if b.first and again:                                        # the second time one goes round the first ending
            while i < len(bars) and not bars[i].closes: i += 1
            i += 1; start, again = i, False; continue
        if b.opens and not again: start = i
        yield b
        if b.closes and not again: i, again = start, True; continue
        if b.closes: start, again = i + 1, False
        i += 1


def _roll(bars: list[Bar], part: int) -> tuple[list[Note], Whole]:
    """Sounds one after another → notes with their times. A tooth that is tied is not plucked again."""
    out: list[Note] = []; at = Whole(0); held: dict[int, int] = {}
    for s in (s for b in bars for s in b.sounds):
        out += [Note(at, Whole(0), p, part, k) for k, p in enumerate(reversed(s.grace), 1)]
        now = {}
        for p in s.teeth:
            if p in held: n = held[p]; out[n] = out[n]._replace(long=at + s.long - out[n].at)
            else: n = len(out); out.append(Note(at, s.long, p, part))
            if s.tied: now[p] = n
        held = now; at += s.long
    return out, at


def _uneven(bars: list[Bar]) -> list[int]:
    """Bars that do not add up: one that is short before a repeat sign needs the rest of it behind the sign."""
    out, have = [], Whole(0)
    for i, b in enumerate(bars):
        if i == 0 and b.long < b.full: continue
        have += b.long
        if have == b.full or not b.ends and have: out += [b.number] * (have != b.full); have = Whole(0)
        elif have > b.full: out.append(b.number); have = b.long % b.full
    return out


# ---- chords -------------------------------------------------------------------------------------
def chord(said: str) -> tuple | None:
    """'D7/F#' → (the lowest tone, how far the others stand above it). Empty for no chord from here on; None if it is not one."""
    said = said.strip()
    if said.upper().replace(".", "") in ("", "NC"): return ()
    m = re.fullmatch(r"([A-G])([#b♯♭]?)([^/]*)(?:/([A-G])([#b♯♭]?))?", said); tone = lambda a, s: (STEPS[a] + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(s or "", 0)) % 12
    if not m or (kind := ALIAS.get(m[3].strip(), m[3].strip())) not in CHORDS: return None
    root = tone(m[1], m[2]); low = tone(m[4], m[5]) if m[4] else root
    return low, tuple(sorted({(root + x - low) % 12 for x in CHORDS[kind]} - {0}))


def _broken(s: Score, bars: list[Bar]) -> Iterator[Note]:
    """Chord names → one tooth after another below the tune: the lowest where a bar or a chord begins, then the others in turn."""
    at, marks = Whole(0), []
    for x in (x for b in bars for x in b.sounds):
        if x.chord is not None: marks.append((at, x.chord))
        at += x.long
    if not marks: return
    a, b = map(int, s.metre.split("/")); tune = [n for n in s.notes if not n.ahead]; last = max(n.at for n in tune); taken = {(n.at, n.pitch) for n in s.notes}
    three = a % 3 == 0; step = Whole(1, b)
    while s.time(step) > (.65 if three else .58): step /= 2          # slow tunes want more of it, and fast ones less
    while s.time(step) < .2 and not three: step *= 2
    per = s.bar / step; turn = (0, 1, 2, 1, 2, 1) if a == 3 and per == 6 else (0, 2) if per == 2 else (0, 1, 2, 1) if not three or step < Whole(1, b) else (0, 1, 2) if a == 3 or s.time(step) > .25 else (0, None, 2)
    lines = [s.pickup + k * s.bar for k in range(-1, s.bars)]
    for (t, c), end in zip(marks, [*[m[0] for m in marks[1:]], s.long]):
        if not c: continue
        for line in lines:
            lo, hi = max(t, line), min(end, line + s.bar)
            if lo >= hi: continue
            under = min((n.pitch for n in tune if n.at < hi and n.at + n.long > lo), default=HIGH); teeth = _voicing(c, under); k = 0
            while (when := lo + k * step) < hi and (when <= last or k < len(turn)):
                pick = turn[k % len(turn)]; k += 1
                if pick is not None and pick < len(teeth) and (when, teeth[pick]) not in taken: yield Note(when, min(hi - when, step * 2), teeth[pick], 2)


def _voicing(c: tuple, under: int) -> list[int]:
    """Three teeth for a chord, wide apart where there is room, and all of them below the tune."""
    low = next(p for p in range(43, 55) if p % 12 == c[0]); third, top = c[1][0], c[1][-1]; fifth = c[1][1] if len(c[1]) > 1 else top
    for bass in (low, low - 12):
        for a, b in ((top, 12 + third), (fifth, 12), (third, top), (third, fifth)):
            if bass >= LOW and a < b and bass + b < under: return [bass, bass + a, bass + b]
    return [p for p in (low, low + third) if p < under]


# ---- in words -----------------------------------------------------------------------------------
LEAPS = {3: "a third", 4: "a third", 5: "a fourth", 6: "half an octave", 7: "a fifth", 8: "a sixth", 9: "a sixth", 10: "a seventh", 11: "a seventh", 12: "an octave"}
MANY = {"hardly moves": "hardly move", "rises and comes back": "rise and come back", "dips and comes back": "dip and come back", "climbs": "climb", "falls": "fall", "goes up and down": "go up and down"}
STANDS = {0: "at home", 3: "on the third", 4: "on the third", 5: "on the fourth", 7: "on the fifth", 9: "on the sixth", 8: "on the sixth"}


def letter(pitch: int, flat: bool = False) -> str:
    """60 → C, 85 → c' sharp: the names of the notation, so that whoever reads it knows which tooth is meant."""
    step, sign = next((l, name) for name, up in (("", 0), (" flat", -1) if flat else (" sharp", 1)) for l, v in STEPS.items() if (v + up) % 12 == pitch % 12); o = pitch // 12 - 5
    return (step.lower() + "'" * (o - 1) if o > 0 else step + "," * -o) + sign


def _said(l: str) -> str:
    """'B,,' → very low B, "c'" → high c: in a sentence a comma is a comma."""
    return ("very low " if ",," in l else "low " if "," in l else "high " if "'" in l else "") + re.sub("[,']", "", l)


def look(s: Score) -> str:
    """How a tune runs, for whoever does not hear: how long, how high, in steps or in leaps, and which of its lines are alike."""
    from .words import listed                                        # not at the top: the parser needs nothing from the ship
    top = s.top(); high, low = max(top, key=lambda n: n.pitch), min(top, key=lambda n: n.pitch); name = lambda n: _said(letter(n.pitch, s.flat)); bar = lambda n: int((n.at - s.pickup) // s.bar) + 1
    moves = [(abs(b.pitch - a.pitch), b) for a, b in zip(top, top[1:])]; near = sum(d < 3 for d, _ in moves) / max(1, len(moves)); wide, there = max(moves, key=lambda m: m[0], default=(0, None))
    kind = "all steps" if near > .97 else "mostly steps" if near > .62 else "as many leaps as steps" if near > .42 else "mostly leaps"
    where = lambda n: f"in bar {bar(n)}" if bar(n) > 0 else "right at the start"
    out = [f"{s.bars} bar{'s' * (s.bars != 1)} in {s.key}, {s.metre}{', with a pickup' if s.pickup else ''}, {round(s.seconds)} seconds, {len(top)} notes from {name(low)} to {name(high)}, {kind}."]
    if wide > 2: out.append(f"The widest leap is {LEAPS.get(wide, 'more than an octave')}, {where(there)}, and the highest note comes {where(high)}.")
    lines = _lines(s, top); names, seen = [], {}
    for line in lines:                                               # the same letter for the same line, and a mark for one that is nearly the same
        k, same = next(((k, same) for k, first in seen.items() if (same := _alike(first, line)) > .7), ("", 1))
        if not k: k = chr(65 + min(25, len(seen))); seen[k] = line
        names.append(k + "'" * (same < 1))
    shapes: dict[str, list[str]] = {}
    for k, line in [*seen.items()][:6]: shapes.setdefault(_shape(line), []).append(k)
    if len(lines) > 1: out.append(f"In lines of four bars it goes {' '.join(names)}: " + "; ".join(f"{listed(who)} {how if len(who) == 1 else MANY[how]}" for how, who in shapes.items()) + ".")
    begins, ends = (STANDS.get((n.pitch - s.home) % 12, "away from home") for n in (top[0], top[-1]))
    out.append(f"It begins {begins} and ends {ends}{f', on {name(top[-1])}' if ends == 'at home' else ''}." + {1: " A second voice goes with it.", 2: " Broken chords go below it."}.get(max(n.part for n in s.notes), ""))
    return " ".join(out)


def _lines(s: Score, top: list[Note]) -> list[list[tuple[Whole, int]]]:
    """Four bars at a time, each counted from its own beginning. A pickup belongs to the line it leads into."""
    size, out = 4 * s.bar, {}
    for n in top: out.setdefault(n.at // size, []).append((n.at % size, n.pitch))
    return [out[k] for k in sorted(out)]


def _alike(a: list, b: list) -> float: return len({*a} & {*b}) / max(len({*a}), len({*b}))


def _shape(line: list[tuple[Whole, int]]) -> str:
    p = [x for _, x in line]; first, last, high, low = p[0], p[-1], max(p), min(p)
    if high - low < 3: return "hardly moves"
    if high - max(first, last) > 2 and min(first, last) - low < 3: return "rises and comes back"
    if min(first, last) - low > 2 and high - max(first, last) < 3: return "dips and comes back"
    return "climbs" if last - first > 2 else "falls" if first - last > 2 else "goes up and down"


# ---- what is in the box ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Tune:
    id: str
    name: str
    by: str                             # who made it, and when
    checked: str                        # the scores it was compared with, note by note
    feasts: tuple[str, ...]             # when it belongs in the air: ids from holidays.py, "nation:US" for one country's day
    group: str
    notes: str
    quiet: bool = False                 # good on any day

    @property
    def score(self) -> Score: return _score(self.notes, self.name)


@functools.lru_cache(256)
def _score(notes: str, name: str) -> Score: return read(notes, name)


@functools.lru_cache(256)
def cylinder(t: Tune) -> dict:
    """A tune as the engine wants it."""
    s = t.score; return {"id": t.id, "title": t.name, "by": t.by, "long": round(s.seconds, 3), "pins": s.pins()}


CAROLS, DAYS, DANCES, QUIET, STAGE, ABOARD = "Carols", "For certain days", "Songs and dances", "Quiet ones", "From the concert hall", "Written aboard"
GROUPS = (ABOARD, QUIET, DANCES, STAGE, CAROLS, DAYS)      # in this order on the captain's card

# Only the notes, never somebody's edition. Whoever made one of these tunes has been dead for more than seventy years, and each was in print long before 1931.
# The chords are the ship's own, after the harmony the old scores have.
TUNES: tuple[Tune, ...] = (
    Tune("silent_night", "Silent Night", "Franz Xaver Gruber, 1818", "English and German Wikipedia, openhymnal.org, and Gruber's own manuscript at mutopiaproject.org", ("christmas", "eve"), CAROLS, """M:6/8 L:1/8 K:C Q:46
"C"G>A G E3 | G>A G E3 | "G7"d2 d B3 | "C"c2 c G3 | "F"A2 A c>B A | "C"G>A G E3 | "F"A2 A c>B A | "C"G>A G E3 |
"G7"d2 d f>d B | "C"c3 e3 | c>G E "G7"G>F D | "C"C6 |]"""),
    Tune("adeste", "O Come, All Ye Faithful", "John Francis Wade, about 1743", "English Wikipedia, openhymnal.org", ("christmas",), CAROLS, """M:4/4 L:1/4 K:G Q:104
G | "G"G2 D G | "D"A2 D2 | "G"B "D"A "G"B "C"c | "G"B2 "D"A "Em"G | "Em"G2 "D"F "A"E | "D"F G A B | F2 "A7"E>D | "D"D4 |
"G"d2 "Am"c "G"B | "D"c2 "G"B2 | "D"A "G"B "Em"G "Am"A | "D"F2 D G | "G"G F G A | G2 D B | B A B c | B2 "D"A "G"B |
"D7"c "G"B "D"A "Em"G | "D"F2 "G"G "C"c | "G"B2 "D7"A>G | "G"G3 |]"""),
    Tune("joy", "Joy to the World", "Lowell Mason, 1836 to 1848", "English Wikipedia, openhymnal.org", ("christmas",), CAROLS, """M:2/4 L:1/8 K:D Q:84
"D"d2 "A"c>B | "D"A3 "G"G | "D"F2 "A7"E2 | "D"D3 A | "G"B3 B | "A"c3 c | "D"d3 d |
dc "G"BA | "D"A>G F d | dc "G"BA | "D"A>G F F | FF FF/G/ | A3 G/F/ | "A7"EE EE/F/ | G3 F/E/ | "D"D d2 "G"B | "D"A>G F "G"G | "D"F2 "A7"E2 | "D"D4 |]"""),
    Tune("hark", "Hark! The Herald Angels Sing", "Felix Mendelssohn, 1840", "English Wikipedia, openhymnal.org", ("christmas",), CAROLS, """M:4/4 L:1/4 K:F Q:108
"F"C F F>"C"E | "F"F A "C"A G | "F"c c "Bb"c>B | "F"A "C"G "F"A2 | C F F>"C"E | "Dm"F "F"A "G7"A G | "C"c G G>E | "G7"E D "C"C2 |
"C"c c c "F"F | "C7"B "F"A "C"A G | c c c "F"F | "C7"B "F"A "C"A G | "Bb"d d d c | "Gm"B "D7"A "Gm"B2 | "C7"G A/B/ "F"c>F | "C7"F G "F"A2 |
"Bb"d>d d c | "Gm"B "D7"A "Gm"B2 | "C7"G A/B/ "F"c>F | "C7"F G "F"F2 |]"""),
    Tune("first_noel", "The First Noel", "traditional, from Cornwall, printed 1833", "openhymnal.org, John Chambers' collection", ("christmas", "kings"), CAROLS, """M:3/4 L:1/4 K:D Q:100
|: F/E/ | "D"D>E "Bm"F/G/ | "A"A2 "G"B/c/ | "D"d "F#m"c "G"B | "D"A2 "G"B/c/ | "D"d "A"c "G"B | "D"A "G"B "A"c | "D"d A "A7"G | "D"F2 :|
F/E/ | "D"D>E "Bm"F/G/ | "F#m"A2 "D"d/c/ | "G"B2 B | "D"A3 | "Bm"d "A"c "G"B | "D"A "G"B "A"c | "D"d A "A7"G | "D"F2 |]"""),
    Tune("deck_the_halls", "Deck the Halls", "Nos Galan, a Welsh tune for New Year's Eve, 18th century", "the Nottingham Music Database, two versions in John Chambers' collection", ("christmas", "silvester", "new_year"), CAROLS, """M:4/4 L:1/8 K:F Q:132
|: "F"c3 B A2 G2 | F2 G2 A2 F2 | "C7"GABG "F"A3 G | "C7"F2 E2 "F"F4 :| "C7"G3 A B2 G2 | "F"A3 B "C7"c2 G2 | "F"A=Bc2 "Dm"de f2 | "G7"e2 d2 "C"c4 |
"F"c3 B A2 G2 | F2 G2 A2 F2 | "Bb"dddd "F"c3 B | "C7"A2 G2 "F"F4 |]"""),
    Tune("jingle_bells", "Jingle Bells", "James Lord Pierpont, 1857", "two versions in John Chambers' collection, German Wikibooks", ("christmas", "winter"), CAROLS, """M:4/4 L:1/4 K:G Q:168
"G"D B A G | D3 D/D/ | D B A G | "C"E4 | "Am"E c B A | "D7"F4 | d d c A | "G"B4 | D B A G | D4 | D B A G | "C"E3 E | "Am"E c B A | "G"d d d d | "D7"e d c A | "G"G2 "D7"d2 |:
"G"B B B2 | B B B2 | B d G>A | B4 | "C"c c c>c | "G"c B B B/B/ |1 "A7"B A A B | "D7"A2 d2 :|2 "D7"d d c A | "G"G4 |]"""),
    Tune("christmas_tree", "O Christmas Tree", "an old student song; the words for the tree are of 1824", "English and German Wikipedia, John Chambers' collection", ("christmas",), CAROLS, """M:3/4 L:1/8 K:G Q:96
D | "G"G>G G2 "D7"A2 | "G"B>B B3 B | "Am"AB c2 "D7"F2 | A2 "G"G2 z D | "G"G>G G2 "D7"A2 | "G"B>B B3 B | "Am"AB c2 "D7"F2 | A2 "G"G2 z d |
"G"dB "C"e3 d | "D7"dc c3 c | cA d3 c | "G"cB B2 z D | "G"G>G G2 "D7"A2 | "G"B>B B3 B | "Am"AB c2 "D7"F2 | A2 "G"G3 |]"""),
    Tune("rose", "Lo, How a Rose E'er Blooming", "printed in Speyer 1599; in four voices by Michael Praetorius, 1609", "English Wikipedia, openhymnal.org, both with the four voices of 1609", ("christmas", "advent"), CAROLS, """M:4/4 L:1/4 K:F Q:76
V:1
|: c2 | c c d c | c2 A2 | B2 A G- | G F2 E | F2 :| z A | G E F D | C2 z c | c c d c | c2 A2 | B2 A G- | G F2 E | F4 |]
V:2
|: A2 | A F F F | E2 D2 | D2 C2 | D>A, C2 | C2 :| z F | D C C =B, | C/D/ E z E | G F F F | E2 D2 | D2 F D | E F G C | C4 |]
V:3
|: C2 | C A, B, A, | G,2 F,2 | F,2 A, C | B, A,2 G, | A,2 :| z C | B, A, A, G, | G,2 z G, | G, A, B, A, | G,2 ^F,2 | G,2 C B, | A,2 G,2 | A,4 |]
V:4
|: F,2 | F, F, B, F, | C,2 D,2 | B,,2 F, E, | D,2 C,2 | F,,2 :| z F, | G, A, F, G, | C,2 z C, | E, F, B,, F, | C,2 D,2 | G,,2 A,, B,, | C,2 C,2 | F,,4 |]"""),
    Tune("dulci", "In Dulci Jubilo", "from Germany, written down about 1400", "English Wikipedia, the Nottingham Music Database, John Chambers' collection", ("christmas",), CAROLS, """M:6/8 L:1/8 K:G Q:56
G | "G"G2 G "D"B2 c | "G"d2 e d2 d | G2 G "D"B2 c | "G"d2 e d2 d | d2 e "D"d2 c | "Em"B2 A G2 G | "Am"A2 A "G"B2 A | "Em"G2 A "Bm"B2 B |
"G"d2 e "D"d2 c | "Em"B2 A G2 G | "Am"A2 A "G"B2 A | "Em"G2 A "Bm"B2 B | "C"E2 E "D"F2 F | "Em"G3 "D"d3 | "G"B2 B "D7"A2 A | "G"G3- G2 |]"""),
    Tune("what_child", "What Child Is This?", "Greensleeves in the form of the hymn books; words by William Chatterton Dix, 1865", "openhymnal.org, mutopiaproject.org", ("christmas", "kings"), CAROLS, """M:6/8 L:1/8 K:Em Q:50
E | "Em"G2 A "G"B>c B | "D"A2 F D>E F | "Em"G2 E "Am"E>^D E | "B"F3 B,2 E | "Em"G2 A "G"B>c B | "D"A2 F D>E F | "Em"G>F "Am"E "B7"^D>^C D | "Em"E3 E3 |
"G"d3 d>^c B | "D"A2 F D>E F | "Em"G2 E "Am"E>^D E | "B"F2 ^D B,3 | "G"d3 d>^c B | "D"A2 F D>E F | "Em"G>F "Am"E "B7"^D>^C D | "Em"E3 E2 |]"""),
    # The tune as people sing it. What Arthur Warrell made of it in 1935 is his, and nothing of it is in here.
    Tune("we_wish", "We Wish You a Merry Christmas", "traditional, from the west of England", "John Chambers' collection, haolingsheng.com", ("christmas", "silvester", "new_year"), CAROLS, """M:3/4 L:1/4 K:G Q:160
D | "G"G G/A/ G/F/ | "C"E E E | "A7"A A/B/ A/G/ | "D"F D D | "B7"B B/c/ B/A/ | "Em"G E D/D/ | "C"E "A7"A "D7"F | "G"G2 D |
G G G | "D"F2 F | "Em"G "D"F "A7"E | "D"D2 A | B A G | "D7"d D D/D/ | "C"E "A7"A "D7"F | "G"G2 |]"""),
    Tune("three_kings", "We Three Kings", "John Henry Hopkins, 1857", "English Wikipedia, the Nottingham Music Database, John Chambers' collection", ("kings", "christmas"), CAROLS, """M:6/8 L:1/8 K:Em Q:60
"Em"B2 A G2 E | "B7"FGF "Em"E3 | B2 A G2 E | "B7"FGF "Em"E3 | G2 G "D"A2 A | "G"B2 B dcB | "Am"ABA "B7"G2 F | "Em"E3 "D7"F2 A |
"G"G2 G G2 D | "C"G2 E "G"G3 | G2 G G2 D | "C"G2 E "G"G3 | "Em"G2 G "D"A2 B | "C"c2 B "D"A2 B | "G"G2 G G2 D | "C"G2 E "G"G3 |]"""),
    Tune("emmanuel", "O Come, O Come, Emmanuel", "a French tune of the 15th century", "openhymnal.org, mutopiaproject.org, English Wikipedia", ("advent",), CAROLS, """M:4/4 L:1/4 K:Em Q:100
E | "Em"G "G"B B B | "Am"A c "G"B "D7"A | "G"G3 A | B G "C"E "G"G | "Am"A F "Em"E "Bm"D | "Em"E3 A | "Am"A E E F | "Em"G2 "D"F "A"E | "D"D3 G |
A "G"B B B | "Am"A c "G"B "D7"A | "G"G3 d | "D"d3 "Em"B | "Bm"B3 "G"B | "Am"A c "G"B "D7"A | "Em"G3 "D"A | "G"B G "C"E "G"G | "Am"A F "Em"E "Bm"D | "Em"E3 |]"""),
    Tune("wenceslas", "Good King Wenceslas", "Tempus adest floridum, a song about spring, printed 1582", "the Nottingham Music Database, John Chambers' collection, mutopiaproject.org", ("stephen", "christmas"), CAROLS, """M:4/4 L:1/4 K:G Q:126
|: "G"G G G "D"A | "G"G "C"G "D"D2 | "C"E "G"D "C"E "D7"F | "G"G2 G2 :| d "D"c "G"B "D"A | "G"B "D"A "Em"G2 | "C"E "G"D "C"E "D7"F | "G"G2 G2 |
D D "C"E "D"F | "Em"G G "D7"A2 | "G"d "C"c "G"B "D"A | "Em"G2 "C"c2 | "G"G4 |]"""),

    Tune("auld_lang_syne", "Auld Lang Syne", "a Scottish tune, printed with the words of Robert Burns in 1799", "English and Japanese Wikipedia, John Chambers' collection", ("silvester", "new_year"), DAYS, """M:4/4 L:1/4 K:F Q:88
C | "F"F>F F A | "C7"G>F G A | "F"F>F "F7"A c | "Bb"d3 d | "F"c>A A F | "C7"G>F G A | "Dm"F>D "C7"D C | "F"F3 d |
c>A A F | "C7"G>F G d | "F"c>A A c | "Bb"d3 d | "F"c>A A F | "C7"G>F G A | "Dm"F>D "C7"D C | "F"F3 |]"""),
    Tune("easter_hymn", "Jesus Christ Is Risen Today", "Lyra Davidica, London 1708", "openhymnal.org, mutopiaproject.org", ("easter", "monday"), DAYS, """M:4/4 L:1/4 K:C Q:120
"C"C E "G"G C | "F"F A "C"A G | E/F/G/C/ "Dm"F "C"E/F/ | E "G7"D "C"C2 | "F"F "C"G "F"A "C"G | "F"F "C"E "G"E D | "C"E/F/G/C/ "Dm"F "C"E/F/ | E "G7"D "C"C2 |
"G"B c d G | "C"c "G7"d "C"e2 | "G"B/c/d/G/ "D7"c "G"B/c/ | B "D7"A "G"G2 | G/A/B/G/ "C"c E | "F"F A "C"A G | c/B/c/G/ "F"A/B/ "C"c/d/ | c "G7"B "C"c2 |]"""),
    Tune("birthday", "Happy Birthday to You", "Mildred and Patty Hill, 1893", "English and Japanese Wikipedia", ("birthday", "ark"), DAYS, """M:3/4 L:1/8 K:F Q:100
C>C | "F"D2 C2 F2 | "C"E4 C>C | D2 C2 G2 | "F"F4 C>C | c2 A2 F2 | "Bb"E2 D2 B>B | "F"A2 F2 "C7"G2 | "F"F4 |]"""),
    Tune("lantern", "The Lantern Song", "Ich geh mit meiner Laterne, a German children's song of about 1820", "German Wikipedia, German Wikibooks", ("martin",), DAYS, """M:6/8 L:1/8 K:G Q:96
D | "G"G2 G BGB | d3 B2 G | "D7"AAA ABA | "G"G3 z2 D | G2 G BGB | d3 B2 G | "D7"A2 A ABA | "G"G3 z2 B |
d2 B G2 B | d2 B G2 G | "D7"AAA ABA | "G"G3 z2 B | d2 B G2 B | d2 B G2 G | "D7"AAA ABA | "G"G3 z2 |]"""),
    Tune("now_thank", "Now Thank We All Our God", "Johann Crüger, 1647", "English Wikipedia, and in its plain notes with Bach's organ setting at mutopiaproject.org", ("thanks", "thanks_ca"), DAYS, """M:4/4 L:1/4 K:G Q:108
|: d | "G"d d "C"e e | "G"d3 B | "C"c "G"B "D"A "G"B/c/ | "D"A2 "G"G :| A | "D"A A "G"B B | "D"A3 A | B/^c/ d "A7"d ^c | "D"d3 d |
"C"e "G"d "Am"c "E"B | "Am"c3 B | "D"A "G"B/c/ "D7"A>G | "G"G3 |]"""),

    Tune("santa_lucia", "Santa Lucia", "Teodoro Cottrau, 1849", "Italian Wikipedia, John Chambers' collection", ("lucy", "nation:IT"), DANCES, """M:3/4 L:1/8 K:Bb Q:108
|: "Bb"F2 F3 B | "F7"BA A4 | E2 E3 G | "Bb"GF F4 | D2 "Eb"G3 F | "F7"F=E _E4 | E2 D2 C2 | "Bb"G2 F4 ::
d2 c2 B2 | "Cm"AG c4 | "F7"c2 B2 G2 | "Bb"=EF B4 | dB BF FD | "Cm"Ec c4 |1 "F7"c2 G3 A | c2 "Bb"B4 :|2 "F7"c2 d3 c | c2 "Bb"B4 |]""", True),
    Tune("irish_washerwoman", "The Irish Washerwoman", "a jig, printed 1790", "norbeck.nu, John Chambers' collection", ("patrick",), DANCES, """M:6/8 L:1/8 K:G Q:116
|: d/c/ | "G"BGG DGG | BGB dcB | "Am"cAA EAA | "D7"cAc edc | "G"BGG DGG | BGB dcB | "D7"cBc Adc | "G"BGG G2 ::
g | gdg gdg | gdg bag | "D7"fdf fdf | fdf agf | "C"egg "G"dgg | "C"cgg "G"Bgg | "D7"cBc Adc | "G"BGG G2 :|"""),
    Tune("yankee_doodle", "Yankee Doodle", "an old tune, sung in America since about 1755", "John Chambers' collection, Japanese Wikipedia", ("nation:US", "presidents"), DANCES, """M:2/4 L:1/8 K:D Q:120
"D"dd ef | df "A7"eA | "D"dd ef | d2 "A7"c2 | "D"dd ef | "G"gf ed | "A7"cA Bc | "D"d2 d2 |
"G"B>c BA | Bc d2 | "D"A>B AG | F2 A2 | "G"B>c BA | Bc dB | "D"Ad "A7"ce | "D"d2 d2 |]"""),
    Tune("drunken_sailor", "Drunken Sailor", "a shanty, sung on sailing ships since about 1830", "German Wikipedia, German Wikibooks, John Chambers' collection", ("pirates",), DANCES, """M:2/2 L:1/8 K:D dorian Q:88
"Dm"A2AA A2AA | A2D2 F2A2 | "C"G2GG G2GG | G2C2 E2G2 | "Dm"A2AA A2AA | A2B2 c2d2 | "C"c2A2 "Am"G2E2 | "Dm"D4 D4 |
A4 A3A | A2D2 F2A2 | "C"G4 G3G | G2C2 E2G2 | "Dm"A4 A3A | A2B2 c2d2 | "C"c2A2 "Am"G2E2 | "Dm"D4 D4 |]"""),
    Tune("over_the_waves", "Over the Waves", "Juventino Rosas, 1888", "a piano print and a banjo print of 1900 at archive.org, John Chambers' collection", ("carnival", "nation:MX"), DANCES, """M:3/4 L:1/4 K:G Q:168
"G"B,3 | ^A, B, D | G3- | G F G | A G F | G B, D | "D7"F3- | F z2 | C3 | B, C D | F3- | F ^E F | G F ^E | F C F | "G"B,3- | B, z2 |
B,3 | ^A, B, D | G3- | G F G | A G F | G B, E | "C"E3- | E z2 | "Am"E3 | A c e | "G"d3- | d c B | "D7"A G F | E F A | "G"G3- | G z2 ||
{Bc}B ^A B | g f>e | g3- | g f e | {Bc}B ^A B | e d>c | "D7"F3- | F z2 | {FG}F ^E F | e d ^c | e3- | e d c | {FG}F ^E F | c B A | "G"G3- | G z2 |
B ^A B | g f e | g3- | g f e | "E7"B ^A B | e d>c | "Am"E3- | E z2 | E ^D E | c B A | "G"G3- | G F ^E | "D7"F A c | e2 d | "G"G3- | G z2 |]"""),

    Tune("twinkle", "Twinkle, Twinkle, Little Star", "a French tune, Ah! vous dirai-je, maman, printed 1761", "English and French Wikipedia", ("perseids", "geminids", "sputnik", "nation:FR"), QUIET, """M:4/4 L:1/4 K:C Q:108
"C"C C G G | "F"A A "C"G2 | "F"F F "C"E E | "G7"D D "C"C2 | G G "F"F F | "C"E E "G"D2 | "C"G G "F"F F | "C"E E "G"D2 |
"C"C C G G | "F"A A "C"G2 | "F"F F "C"E E | "G7"D D "C"C2 |]""", True),
    Tune("lullaby", "Brahms' Lullaby", "Johannes Brahms, 1868", "English and German Wikipedia, German Wikibooks, mutopiaproject.org", ("mothers",), QUIET, """M:3/4 L:1/8 K:Eb Q:76
GG | "Eb"B3 G G2 | B2 z2 GB | e2 d3 c | c2 B2 FG | "Bb7"A2 F2 FG | A2 z2 FA | dc B2 d2 | "Eb"e2 z2 EE |
"Ab"e4 cA | "Eb"B4 GE | "Bb7"A2 B2 c2 | "Eb"{G}B4 EE | "Ab"e4 cA | "Eb"B4 GE | "Bb7"A2 {BA}G2 F2 | "Eb"E4 |]""", True),
    Tune("greensleeves", "Greensleeves", "an English tune, known since 1580", "German Wikibooks, mutopiaproject.org", ("valentines",), QUIET, """M:6/8 L:1/8 K:A dorian Q:55
A | "Am"c2 d e>f e | "G"d2 B G>A B | "Am"c2 A A>^G A | "E"B2 ^G E2 A | "Am"c2 d e>f e | "G"d2 B G>A B | "Am"c>B A "E"^G>F G | "Am"A2 A A2 z |
"C"g3 g>f e | "G"d2 B G>A B | "Am"c2 A A>^G A | "E"B2 ^G E3 | "C"g3 g>f e | "G"d2 B G>A B | "Am"c>B A "E"^G>F G | "Am"A3 A2 |]""", True),
    Tune("amazing_grace", "Amazing Grace", "New Britain, an American hymn tune, printed 1829", "English Wikipedia, openhymnal.org, John Chambers' collection", ("friday", "saturday", "souls", "memorial", "veterans", "remembrance", "armistice"), QUIET, """M:3/4 L:1/4 K:G Q:84
D | "G"G2 B/G/ | B2 "D7"A | "Em"G2 "C"E | "G"D2 D | G2 B/G/ | B2 "D7"A | "G"d3- | d2 B |
d>B d/B/ | G2 D | "C"E>G G/E/ | "G"D2 D | "Em"G2 B/G/ | "G"B2 "D7"A | "G"G3- | G2 |]""", True),
    # In fifths, without the thirds of European chords: the tune never had any.
    Tune("sakura", "Sakura, Sakura", "a song about cherry blossoms from old Japan, printed 1888", "the Collection of Japanese Koto Music, Tokyo 1888, and John Chambers' collection", ("spring", "nation:JP"), QUIET, """M:4/4 L:1/4 K:Am Q:76
"A5"A A B2 | A A B2 | "Am"A B c B | "F5"A B/A/ F2 | "Am"E C E F | "E5"E E/C/ B,2 | "Am"A B c B | "F5"A B/A/ F2 | "Am"E C E F | "E5"E E/C/ B,2 |
"A5"A A B2 | A A B2 | "F5"E F B/A/ F | "E5"E4 |]""", True),
    # As it was printed in 1804. The words and the turns most people know today are of 1957 and not free.
    Tune("jasmine", "Mo Li Hua, the Jasmine Flower", "a Chinese song of the 18th century, as printed in London in 1804", "John Barrow's Travels in China, London 1804, page 316, read twice", ("lunar", "lanterns", "boats", "mooncakes", "nation:CN"), QUIET, """M:4/4 L:1/8 K:D Q:80
"G5"B2 Bd eg ge | d2 de d4 | B2 Bd eg ge | d2 de d4 | d2 d2 d2 Bd | "E5"e2 e2 "D5"d4 | "G5"B2 AB d2 BA | G2 GA G4 |
"D5"BA GB A3 B | "G5"d2 eg d4 | "D5"A2 Bd AB GE | D4 "E5"E2 "G5"G2 | "D5"A3 B GA GE | D4 z4 |]""", True),

    Tune("ode_to_joy", "Ode to Joy", "Ludwig van Beethoven, 1824", "English Wikipedia, openhymnal.org, John Chambers' collection", ("nation:DE",), STAGE, """M:4/4 L:1/4 K:G Q:120
"G"B B "D7"c "G"d | d "Am"c "G"B "D7"A | "G"G G "D7"A "G"B | B>"D"A A2 | "G"B B "D7"c "G"d | d "Am"c "G"B "D7"A | "G"G G "D7"A "G"B | "D7"A>G "G"G2 |
"D"A A "G"B G | "D"A B/c/ "G"B G | "D"A B/c/ "B7"B A | "Em"G "A7"A "D"D B- | "G"B B "D7"c "G"d | d "Am"c "G"B "D7"A | "G"G G "D7"A "G"B | "D7"A>G "G"G2 |]""", True),
    Tune("fur_elise", "Für Elise", "Ludwig van Beethoven, 1810", "English Wikipedia, and the print of 1888 at mutopiaproject.org", (), STAGE, """M:3/8 L:1/16 K:Am Q:1/4=72
V:1
|: e^d | e^de B=dc | A2z CEA | B2z E^GB | c2z Ee^d | e^de B=dc | A2z CEA | B2z EcB |1 A4 :|2 A2z Bcd |:
e3 Gfe | d3 Fed | c3 Edc | B2z Eez | zee' zz^d | e2z ^de^d | e^de B=dc | A2z CEA | B2z E^GB | c2z Ee^d | e^de B=dc | A2z CEA | B2z EcB |1 A2z Bcd :|2 A6 |]
V:2
|: z2 | z6 | A,,E,A, z3 | E,,E,^G, z3 | A,,E,A, z3 | z6 | A,,E,A, z3 | E,,E,^G, z3 |1 A,,E,A,z :|2 A,,E,A, z3 |:
C,G,C z3 | G,,G,B, z3 | A,,E,A, z3 | E,,E,E zzE | ezz ^dez | z^de z3 | z6 | A,,E,A, z3 | E,,E,^G, z3 | A,,E,A, z3 | z6 | A,,E,A, z3 | E,,E,^G, z3 |1 A,,E,A, z3 :|2 A,,E,A, z3 |]""", True),
    # An octave below the print, because the comb sounds an octave higher: so it is heard where the celesta plays it.
    Tune("sugar_plum", "Dance of the Sugar Plum Fairy", "Pyotr Ilyich Tchaikovsky, 1892", "two piano prints of 1918 and 1922 at archive.org, read side by side", ("christmas",), STAGE, """M:2/4 L:1/16 K:Em Q:80
V:1
z8 | z8 | z8 | z8 | z2 ge g2 f2 | ^d2 e2 =dd d2 | ^cc c2 =cc c2 | Bece B2 z2 | z2 GE G2 F2 | c2 B2 gg g2 | ff f2 ee e2 | ^dfef d2 z2 |
z2 ge g2 f2 | ^d2 e2 =dd d2 | ^cc c2 =cc c2 | Bece B2 z2 | z2 e^c e2 ^d2 | z2 =dB d2 ^c2 | z2 =cA c2 B2 | ^d2 B/^d/f/b/ e4 |]
V:2
E,,2 [G,,B,,E,]2 E,,2 [A,,C,F,]2 | E,,2 [^A,,^C,G,]2 E,,2 [=A,,=C,^D,]2 | E,,2 [G,,B,,E,]2 E,,2 [A,,C,F,]2 | E,,2 [^A,,^C,G,]2 E,,2 [=A,,=C,^D,]2 |
E,,2 [G,,B,,]2 E,,2 [A,,C,]2 | E,,2 [^A,,^C,]2 E,,2 [B,,D,]2 | E,,2 [^C,E,]2 E,,2 [^D,F,]2 | [E,G,]2 [E,F,A,]2 [E,G,]2 E,/D,/C,/B,,/ |
^A,,2 [E,G,C]2 =A,,2 [^D,F,C]2 | G,,2 [E,G,B,]2 F,,2 [F,^A,]2 | F,,2 [^G,B,]2 F,,2 [^A,^C]2 | [B,,F,B,]2 [=C,F,^A,]2 [B,,F,B,]2 B,,/=A,,/G,,/F,,/ |
E,,2 [G,,B,,]2 E,,2 [A,,C,]2 | E,,2 [^A,,^C,]2 E,,2 [B,,D,]2 | E,,2 [^C,E,]2 E,,2 [^D,F,]2 | [E,G,]2 [E,F,A,]2 [E,G,]2 G,/F,/E,/D,/ |
^C,2 [F,,C,]4 F,/E,/^D,/C,/ | B,,2 [E,,B,,]4 E,/=D,/^C,/B,,/ | A,,2 [A,,D,]4 D,/=C,/B,,/A,,/ | G,,2 [F,,A,,]2 [E,,G,,]4 |]"""),
    # Both basses and the last two chords are from his own version for the piano.
    Tune("mountain_king", "In the Hall of the Mountain King", "Edvard Grieg, 1875", "Grieg's own piano version at mutopiaproject.org, English Wikipedia", ("halloween", "nation:NO"), STAGE, """M:4/4 L:1/8 K:Bm Q:138
V:1
|: B,,C,D,E, F,D,F,2 | ^E,C,E,2 =E,=C,E,2 | B,,C,D,E, F,D,F,B, | A,F,D,F, A,4 :: F,^G,^A,B, C^A,C2 | D^A,D2 C^A,C2 | F,^G,^A,B, C^A,C2 | D^A,D2 C4 ::
B,CDE FDF2 | ^ECE2 =E=CE2 | B,CDE FDFB | AFDF A4 :: F^G^AB c^Ac2 | d^Ad2 c^Ac2 | F^G^AB c^Ac2 | d^Ad2 c4 :|
Bcde fdf2 | ^ece2 =e=ce2 | Bcde fdfb | afdf a4 | z2 {^G=A^A}[DB]2 z4 | z2 {^G=A^A}[DB]2 z4 |]
V:2
|: z8 | z8 | z8 | z8 :: z8 | z8 | z8 | z8 ::
B,,2 F,2 B,,2 F,2 | B,,2 F,2 B,,2 F,2 | B,,2 F,2 B,,2 F,2 | D,2 A,2 D,2 A,2 :: F,2 C2 F,2 C2 | D,2 ^A,2 F,2 C2 | F,2 C2 F,2 C2 | D,2 ^A,2 F,2 C2 :|
B,2 F2 B,2 F2 | B,2 F2 B,2 F2 | B,2 F2 B,2 F2 | D2 A2 D2 A2 | B,,2 z2 z4 | B,,2 z2 z4 |]"""),
    # Midnight strikes, death tunes his fiddle, and both of his tunes follow. The first one comes back an octave higher.
    Tune("danse_macabre", "Danse Macabre", "Camille Saint-Saëns, 1872 and 1874", "his song of 1873 and Liszt's version for the piano, both at archive.org, read side by side", ("halloween",), STAGE, """M:3/4 L:1/8 K:Gm Q:184
D6 | D6 | D6 | D6 | D6 | D6 | D6 | D6 | D6 | D6 | D6 | D6 |
z2 "Gm"GBGA | B2 ABGB | AG GBGA | B2 ABGB | "Fm7"_A2 AcAB | c2 Bc_Ac | B_A AcAB | c2 _AcBA | "Gm"G2 gbga | b2 abgb | ag gbga | b2 abgb | "Fm7"_a2 ac'ab | c'2 bc'_ac' | b_a ac'ab | c'2 _ac'ba | "Gm"g2 z2 D2 |
G4 G2 | "Gm7"F4 F2 | "Edim/G"=E4 E2 | "Eb/G"E4 E2 | "Gm"D2 =E2 G2 | "D/A"^F2 =E2 D2 | "A"=E4 E2 | "D"^F4 D2 | "Gm"G4 G2 | "Gm7"F4 F2 | "Edim/G"=E4 E2 | "Eb/G"E4 E2 | "Gm"D2 G2 B2 | "D/A"A2 ^F2 D2 | ^F4 "A"=E2 | "D"D6 |
z2 "Gm"gbga | b2 abgb | ag gbga | b2 abgb | "Fm7"_a2 ac'ab | c'2 bc'_ac' | b_a ac'ab | c'2 _ac'ba | "Gm"g6 |]"""),
)
BY_ID = {t.id: t for t in TUNES}


# ---- which tune, and when -------------------------------------------------------------------------
def written(ark, most: int = -1) -> list[Tune]:
    """What the crew has put in, the newest first."""
    name, out = getattr(ark, "name_of", str), []
    for r in ark.store.rows("select * from tunes where gone is null order by id desc limit ?", most):
        t = Tune(f"tune-{r['id']}", r["name"], f"{name(r['who'])}, {time.localtime(r['ts'] + holidays.AHEAD.total_seconds()).tm_year}", "", (), ABOARD, r["notes"])
        if _reads(t.notes): out.append(t)                             # one that is no tune any more must not stop the box
    return out


@functools.lru_cache(None)
def _reads(notes: str) -> bool:
    try: read(notes); return True
    except NotATune: return False


def everything(ark) -> list[Tune]: return [*TUNES, *written(ark)]
def shown(ark) -> list[Tune]: return [*TUNES, *written(ark, NEWEST)]


def _words(said: str) -> list[str]:
    """Without accents and without the s of a plural: 'Für Elise' is 'fur elise', and one carol is found among the carols. A name may be in any alphabet."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", said) if not unicodedata.combining(c)).lower().replace("'", "").replace("\u2019", "")
    return [re.sub(r"(?<=...)s$", "", w) for w in re.findall(r"[^\W_]+", plain)]


def find(ark, said: str) -> list[Tune]:
    """'silent night', 'Elise', 'something for halloween': one tune if that is its name, and otherwise all that have these words about them."""
    asked = _words(said); tunes = everything(ark)
    for t in tunes:
        if said.strip().lower() == t.id or asked in (_words(t.name), _words(t.id)): return [t]
    asked = [w for w in asked if w not in "the a an of for by to my some something play please tune song from music box".split()]
    return [t for t in tunes if asked and {*asked} <= {*_words(" ".join((t.name, t.id.replace("_", " "), t.by, t.group, *t.feasts)))}]


def today(ark) -> tuple[list[Tune], list[Tune]]:
    """What belongs to this very day, best first, and what to the weeks around it."""
    if not (feasts := getattr(ark, "feasts", None)): return [], []
    c, d = feasts.calendar, holidays.today(); x = feasts.christmas(d); looks = c.dress()["looks"]
    day = ["birthday" if k.feast.kind == "own" and k.feast.rank == 3 else f"nation:{c.land}" if k.feast.id == "nation" else k.feast.id for k in c.on(d)]
    near = [*(["advent"] if x and d < x else []), *(["christmas"] if x else []), *(f.id for f in c.feasts() if f.look and f.look in looks and f.kind != "own")]
    fits = lambda keys: list(dict.fromkeys(t for k in keys for t in sorted((t for t in TUNES if k in t.feasts), key=lambda t: t.feasts.index(k))))      # first the one that belongs there more than anywhere else
    day = fits(day); return day, [t for t in fits(near) if t not in day]


def programme(ark, first: str = "", seed: int = 0) -> list[Tune]:
    """What the box plays by itself, in this order: what somebody asked for, what belongs to the day, what belongs to the weeks around it
    and what was written aboard in the last seven days. If that is not much, tunes that are good on any day come after it: the quiet ones, and some of the crew's."""
    day, near = today(ark); own = written(ark); rng = random.Random(seed); week = time.time() - 7 * 86400
    new = {f"tune-{r['id']}" for r in ark.store.rows("select id from tunes where gone is null and ts > ?", week)}
    rest = near + [t for t in own if t.id in new]; rng.shuffle(rest)
    if len(day) + len(rest) < 8:
        old = [t for t in TUNES if t.quiet and t not in day and t not in rest]; mine = [t for t in own if t not in rest]
        more = old + rng.sample(mine, min(len(mine), 2 * len(old))); rng.shuffle(more); rest += more
    out = [*day]
    for i in range(0, len(rest), 4): out += rest[i:i + 4] + ([day[i // 4 % len(day)]] if 0 < len(day) < 3 and i + 4 < len(rest) else [])            # one song for a birthday comes back after every four others
    if asked := next((t for t in everything(ark) if t.id == first), None):
        if asked in out: out.remove(asked)
        out.insert(0, asked)
    return out


def save(ark, who: str, name: str, notes: str) -> tuple[Tune, bool]:
    """Puts a tune in the box, if it is one. A new version of her own takes the place of the old one, and True says so."""
    score = read(notes, name := " ".join((name or "").split())[:60]); name = name or " ".join(score.name.split())[:60]
    if not _words(name): raise NotATune("A tune needs a name.")
    old = next((t for t in everything(ark) if _words(t.name) == _words(name)), None); row = old and old.group == ABOARD and ark.store.row("select * from tunes where id=?", int(old.id[5:]))
    if old and not (row and row["who"] == who): raise NotATune(f"There is a \"{old.name}\" in the box already ({old.by}). What else could it be called?")
    if row: ark.store.update("tunes", row["id"], gone=time.time())
    id = ark.store.insert("tunes", ts=time.time(), who=who, name=name, notes=notes.strip())
    return next(t for t in written(ark) if t.id == f"tune-{id}"), bool(row)
