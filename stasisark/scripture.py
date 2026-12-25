"""The Bible on the stand: the whole Douay-Rheims, so that whoever quotes Scripture aboard reads it from the book.

It is Bishop Challoner's revision, as American printers had it in 1899, and it counts the way the Latin
Vulgate does. People ask in the names and numbers of the Bible they know: Psalm 23 is Psalm 22 in here,
and 1 Samuel is 1 Kings. So passages are asked for and named in modern numbers, and the name says how
this book counts them. Which verse is which was read off the texts, word by word; data/README.md tells
how. Nothing is loaded before somebody opens the book.
"""

from __future__ import annotations

import bisect
import collections
import difflib
import functools
import gzip
import heapq
import math
import os.path
import re
import unicodedata
from array import array
from dataclasses import dataclass
from pathlib import Path

FILE = Path(__file__).with_name("data") / "bible.txt.gz"
LIKE = "Ask for something like Luke 2:1-20 or Psalm 23."

NAMES = """Genesis: gen ge gn | Exodus: exod exo ex | Leviticus: lev lv le | Numbers: num nm nb nu | Deuteronomy: deut deu dt de | Joshua: josh jos jsh | Judges: judg jdg jgs jg
Ruth: rth ru | 1-2 Samuel: sam sm sa | 1-2 Kings: kin ki king | 1-2 Chronicles: chronicle chron chr ch | Ezra: ezr esr | Nehemiah: neh ne | Tobit: tob tb | Judith: jdt jdth jth | Esther: esth est es
Job: jb | Psalms: psalm ps psa pss psm pslm psalter | Proverbs: proverb prov prv pro pr | Ecclesiastes: eccles eccl ecc ecl ec qoheleth qohelet koheleth qoh | Song of Songs: song songs sos sng sg ss so canticle canticles cant ct
Wisdom: wisd wis ws sap | Sirach: sir si ecclus eccli eclus ecclesiasticus ben_sira jesus_sirach wisdom_sirach wisdom_ben_sira | Isaiah: isa is | Jeremiah: jer jr | Lamentations: lam la lm | Baruch: bar ba | Ezekiel: ezek eze ezk ez
Daniel: dan dn da | Hosea: hos ho os | Joel: jl jol | Amos: am | Obadiah: obad ob abd | Jonah: jon | Micah: mic mi | Nahum: nah nam na | Habakkuk: hab hb | Zephaniah: zeph zep zph zp | Haggai: hag hg | Zechariah: zech zec zch zc zach
Malachi: mal ml | 1-2 Maccabees: maccabee macc mac mc ma | Matthew: matt mat mt | Mark: mar mrk mk mr | Luke: luk lk lu lc | John: joh jhn jn jo | Acts: act ac | Romans: rom rm ro | 1-2 Corinthians: corinthian cor kor co
Galatians: gal ga | Ephesians: eph ep | Philippians: phil php phl pp | Colossians: col | 1-2 Thessalonians: thessalonian thess thes ths th tes ts | 1-2 Timothy: tim tm ti | Titus: tit ti | Philemon: philem phlm phm
Hebrews: hebrew heb hbr | James: jam jas jm | 1-2 Peter: pet pt pe | 1-3 John: joh jhn jn jo | Jude: jud jd | Revelation: revelations rev rv re apoc apc ap"""      # what people say today, and what they write for short
RENAMED = {"Samuel", "Kings", "Chronicles", "Ezra", "Nehemiah", "Song of Songs", "Sirach", "Revelation"}      # these have another name in this book; the rest is only spelt differently
SHORT = {"kgs": "kings", "kg": "kings", "kngs": "kings", "king": "kings", "kin": "kings", "esd": "esdras", "esdr": "esdras", "par": "paralipomenon", "paral": "paralipomenon", "paralip": "paralipomenon", "mach": "machabees", "first": "1", "second": "2", "third": "3", "fourth": "4"}
SMALL = set("a the book books of holy gospel gospels according to epistle epistles letter letters s st saint saints paul apostle apostles prophet prophecy from by in and or then see also cf solomon david read reading readings lesson open please passage "
            "sacred scripture scriptures bible beginning continuation whole entire complete all".split())
JOINT = re.compile(r"(?:and|or|then|also|see|cf|by|in|from|read|reading|open|please|passage)\b")      # "Luke 2 and John 3" is not about a second book of John
PARTS = ((r"susann?a(?: and the elders)?", "Daniel", 13), (r"bel(?: and (?:the )?dragon)?", "Daniel", 14), (r"(?:letter|epistle) (?:of |from )?jerem(?:iah|ias|y)", "Baruch", 6))      # other Bibles print these as books
KNOWN = {      # passages with a name of their own
    "magnificat": "Luke 1:46-55", "benedictus": "Luke 1:68-79", "nunc dimittis": "Luke 2:29-32", "christmas story": "Luke 2:1-20", "beatitudes": "Matthew 5:3-12", "sermon on the mount": "Matthew 5-7",
    "our father": "Matthew 6:9-13", "lord's prayer": "Matthew 6:9-13", "good samaritan": "Luke 10:25-37", "prodigal son": "Luke 15:11-32", "ten commandments": "Exodus 20:1-17", "miserere": "Psalm 51", "de profundis": "Psalm 130",
    "shepherd psalm": "Psalm 23", "twenty third psalm": "Psalm 23", "canticle of mary": "Luke 1:46-55", "canticle of zechariah": "Luke 1:68-79", "canticle of simeon": "Luke 2:29-32",
    "creation story": "Genesis 1:1-2:3", "story of creation": "Genesis 1:1-2:3", "garden of eden": "Genesis 2:8-3:24", "noah's ark": "Genesis 6:9-9:17", "tower of babel": "Genesis 11:1-9", "burning bush": "Exodus 3:1-6", "annunciation": "Luke 1:26-38",
    "epiphany": "Matthew 2:1-12", "wedding at cana": "John 2:1-12", "transfiguration": "Luke 9:28-36", "last supper": "Luke 22:14-20", "hail mary": "Luke 1:28, 42", "easter story": "John 20:1-18", "road to emmaus": "Luke 24:13-35", "great commission": "Matthew 28:16-20",
    "prayer of azariah": "Daniel 3:25-45 in this book", "song of the three young men": "Daniel 3:51-90", "song of the three": "Daniel 3:51-90", "song of the three holy children": "Daniel 3:51-90"}
ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
HEBREW = {      # In the Hebrew Bible, and in the American Catholic one, these chapters run on past ours: how many of their verses stand in our chapter before it, and how many they have. Asked only when a verse would not be there otherwise.
    ("Genesis", 32): (1, 33), ("Exodus", 7): (0, 29), ("Exodus", 21): (0, 37), ("Leviticus", 5): (0, 26), ("Numbers", 17): (15, 28), ("Deuteronomy", 13): (1, 19), ("Deuteronomy", 23): (1, 26), ("Deuteronomy", 28): (0, 69),
    ("1 Samuel", 21): (1, 16), ("2 Samuel", 19): (1, 44), ("1 Kings", 5): (14, 32), ("2 Kings", 12): (1, 22), ("1 Chronicles", 5): (0, 41), ("2 Chronicles", 1): (0, 18), ("2 Chronicles", 13): (0, 23), ("Nehemiah", 3): (0, 38),
    ("Nehemiah", 10): (1, 40), ("Job", 40): (0, 32), ("Song of Songs", 7): (1, 14), ("Isaiah", 8): (0, 23), ("Jeremiah", 8): (0, 23), ("Ezekiel", 21): (5, 37), ("Daniel", 6): (1, 29), ("Hosea", 2): (2, 25), ("Hosea", 12): (1, 15),
    ("Micah", 4): (0, 14), ("Nahum", 2): (1, 14), ("Zechariah", 2): (4, 17), ("Malachi", 3): (0, 24)}
GREEK = {"A": (11, 1, 11, 17), "B": (13, 0, 7, 7), "C": (13, 7, 11, 30), "D": (15, 0, 16, 16), "E": (16, 0, 24, 24), "F": (10, 3, 10, 11)}      # The American Catholic Bible calls the parts of Esther that are only in Greek A to F: the chapter, how many of its verses stand before the part, how many belong to it, and how many verses the part has. What is over stands in the next chapter.
OWN = re.compile(r",? ?\b(?:(?:in|by|of|from) )?(?:(?:the|this) )?(?:old )?(?:douay(?:[ -]rheims)?|vulgate|vulg|vg|dr|drb|dra|drc|septuagint|lxx|this book)\b(?: (?:bible|version|numbers?|numbering|count|counting))?")
MODERN = re.compile(r",? ?\b(?:(?:in|by|of|from) )?(?:the )?(?:(?:n?kjv|n?rsv(?:-?2?ce|ue)?|esv|niv|nab(?:re)?|njb|asv|nlt|csb|nasb|king james|modern)(?: (?:bible|version|numbers?|numbering|count|counting))?|hebrew (?:bible|numbers?|numbering|count|counting))\b")
TIDY = str.maketrans({**dict.fromkeys("‐‑‒–—―−", "-"), **dict.fromkeys("‘’ʼ`´", "'"), **dict.fromkeys("“”„«»\"*_", " "), "[": "(", "]": ")", "~": "-", "æ": "ae", "œ": "oe", "Æ": "Ae", "Œ": "Oe"})
NAME = re.compile(r"(?:(?<![\d:.-])[1-4] )?(?<![\da-z])[a-z]{2,}(?:[ '][a-z]+)*")
PIECE = re.compile(r"(?:(\d{1,9}):)?(\d{1,9})((?!ff)[a-h]{1,3})?(?:(ff?)|-(?:(\d{1,9}):)?(\d{0,9})([a-h]{0,3}))?")

# For looking up words. The names (Noah is Noe in here) come with the data; these are the everyday words that this English has otherwise.
ALSO = {"today": "to day", "tomorrow": "to morrow", "forever": "for ever", "anything": "any thing", "everything": "every thing", "everyone": "every one", "anyone": "any one", "someone": "some one", "show": "shew", "shown": "shewn", "showed": "shewed",
        "spirit": "ghost", "love": "charity", "righteous": "just", "righteousness": "justice", "repent": "penance", "repentance": "penance", "rainbow": "bow", "donkey": "ass", "passover": "pasch|phase", "messiah": "Messias|Christ", "miriam": "Mary", "korah": "Core",
        "sheol": "hell", "hades": "hell", "yahweh": "Lord", "jehovah": "Lord|Adonai", "plowshare": "ploughshare", "plowshares": "ploughshares", "babes": "infants", "tabernacles": "tents", "unleavened": "azymes",
        "song": "canticle", "songs": "canticles", "wilderness": "desert", "desert": "wilderness", "animal": "beast", "animals": "beasts", "storm": "tempest", "happy": "blessed",
        "worry": "solicitous", "worried": "solicitous", "anxious": "solicitous", "anxiety": "solicitude|care", "near": "nigh", "deer": "hart", "royal": "kingly", "race": "generation", "creation": "creature", "remembrance": "commemoration", "covenant": "testament",
        "cornerstone": "corner", "trouble": "tribulation|affliction", "dwelling": "tabernacle|habitation", "brokenhearted": "contrite", "money": "mammon", "baby": "infant", "babies": "infants", "boat": "ship"}
LITTLE = set("a about am an and are as at be because been but by can could did do does doth even for from had has hath have he her hers him his how i if in into is it its let may me might mine must my no nor not o of oh on or our ours shall shalt she should so than that the thee their them then "
             "there these they thine this those thou thy to too unto up upon us very was we were what whatever when where which who whoever whom whose why will wilt with would ye yea yet you your yours myself thyself yourself himself herself itself ourselves yourselves themselves".split())
SPELT = ((r"or(?=s|ed|ing|abl|$)", "our"), (r"(?<=[aeiou])([lp])(?=ed|ing|er|ous|en)", r"\1\1"), (r"ll(?=ful|$)", "l"), ("plow", "plough"), (r"ense$", "ence"), (r"ter$", "tre"))      # savior, traveled, worshiped, fulfill, defense: this book has them the British way
UNEVEN = """arise arose arisen | bear bore bare borne born | beat beaten | begin began begun | bite bit bitten | break broke brake broken | bring brought | brother brethren | build built | buy bought | calf calves | catch caught | child children | choose chose chosen | come came | die died dying
drink drank drunk | drive drove driven | eat ate eaten | fall fell fallen | feed fed | feel felt | fight fought | find found | flee fled | fly flew flown flying | foot feet | forget forgot forgotten | forgive forgave forgiven | forsake forsook forsaken | get got gotten | give gave given | go goes goeth goest going gone went
grow grew grown | hear heard | hide hid hidden | hold held | keep kept | know knew known | lay laid | lead led | leave left | lie lay lain lying | lose lost | loaf loaves | make made | man men | meet met | ox oxen | pay paid | ride rode ridden | rise rose risen | run ran | say said saith | see saw seen seeth seest seeing
seek sought | sell sold | send sent | shake shook shaken | shine shone | sing sang sung | sit sat | slay slew slain | sleep slept | speak spoke spake spoken | spend spent | stand stood | steal stole stolen | strike struck stricken | swear swore sworn | take took taken | teach taught | tear tore torn | tell told | thief thieves
think thought | throw threw thrown | tooth teeth | tread trod trodden | wear wore worn | weep wept | wife wives | win won | wolf wolves | woman women | write wrote written"""      # words that do not bend like the others
REMEMBERED = """Genesis 1:3 let there be light | Genesis 28:12 jacob's ladder | Exodus 3:14 i am that i am | Leviticus 25:10 proclaim liberty throughout | Numbers 6:25 make his face shine; make his face to shine | Ruth 1:16 whither thou goest; where you go i will go
2 Samuel 1:19 mighty fallen; mighty have fallen | 1 Kings 19:12 still small voice | Psalm 23:1 lord is my shepherd | Psalm 23:2 green pastures; still waters | Psalm 23:3 restoreth my soul; restores my soul | Psalm 23:4 valley of the shadow of death | Psalm 23:5 my cup runneth over; my cup overflows; my cup runs over
Psalm 23:6 goodness and mercy shall follow; goodness and mercy will follow | Psalm 30:5 joy cometh in the morning; joy comes in the morning | Psalm 90:12 number our days | Psalm 100:1 joyful noise unto the lord all; joyful noise to the lord all | Psalm 121:1 eyes unto the hills; eyes to the hills | Psalm 139:14 wonderfully made
Proverbs 3:5 trust in the lord with all | Proverbs 15:1 soft answer; gentle answer | Proverbs 17:22 merry heart; cheerful heart | Proverbs 31:10 virtuous woman | Ecclesiastes 3:1 there is a season; a season for everything | Song of Songs 2:16 beloved is mine | Isaiah 40:31 wings as eagles; wings like eagles
Isaiah 60:1 arise shine | Amos 5:24 justice roll | Matthew 5:5 meek for they shall inherit | Matthew 5:8 pure in heart | Matthew 6:11 our daily bread | Matthew 6:12 forgive us our trespasses | Matthew 7:12 do unto others; do to others as | Matthew 11:28 heavy laden; i will give you rest | Matthew 11:30 yoke is easy
Matthew 28:20 with you alway; i am with you always | Luke 1:28 highly favoured; highly favored | Luke 10:37 do thou likewise; go and do likewise | John 19:30 it is finished | Romans 8:31 god be for us; god is for us | 1 Corinthians 13:11 when i was a child | 1 Thessalonians 5:16 rejoice evermore"""      # lines that many know by heart from other Bibles, where this one says it in other words


@dataclass(frozen=True, slots=True)
class Passage:
    ref: str                        # as people say it: "Luke 1:57-66", "Psalm 23 (22 in this book)"
    text: str                       # one verse a line, each with its number in this book
    more: str | None                # what to ask for to read on; None at the end of a chapter


class NotThere(ValueError):
    """Its message is a sentence for whoever asked."""


class _NoBook(NotThere):
    """These words name no book, so perhaps they are words to look for."""


# ---- the book itself -----------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Book:
    name: str
    old: str
    chapters: list[tuple[int, int, int]]      # the place of its first verse in the whole Bible, and the numbers of its first and its last
    otherwise: str                  # where modern Bibles count differently, see _numbers


class _Bible:
    """All verses in one piece of text, and where each of them begins. That keeps 35,811 verses in five megabytes."""

    def __init__(self):
        raw = gzip.decompress(FILE.read_bytes()); n = raw.index(b"\n\n") + 2
        head, self.text = raw[:n].decode("ascii").splitlines(), str(memoryview(raw)[n:], "ascii")
        self.at = array("I", [0]); self.at.extend(m.end() for m in re.finditer("\n", self.text)); self.books: list[_Book] = []; i = 0
        for name, line in zip(_titles(), head[1:74], strict=True):
            _, old, sizes, otherwise = line.split("|"); chapters = []
            for size in sizes.split(): first, _, last = size.rpartition("-"); a, z = int(first or 1), int(last); chapters.append((i, a, z)); i += z - a + 1
            self.books.append(_Book(name, old, chapters, otherwise))
        self.words = {a.lower(): b for a, _, b in (p.partition("=") for p in head[74].partition("|")[2].split())}      # noah: Noe, honor: honour

    def verse(self, i: int) -> str: return self.text[self.at[i]:self.at[i + 1] - 1]
    def book_of(self, i: int) -> int: return bisect.bisect(self.books, i, key=lambda b: b.chapters[0][0]) - 1

    def number(self, n: int, i: int) -> tuple[int, int]:
        """(chapter, verse) as this book counts"""
        chapters = self.books[n].chapters; c = bisect.bisect(chapters, i, key=lambda x: x[0]); return c, i - chapters[c - 1][0] + chapters[c - 1][1]


_open = functools.cache(_Bible)


@functools.cache
def _titles() -> tuple[str, ...]:
    out: list[str] = []
    for entry in re.split(r"[|\n]", NAMES):
        m = re.match(r"\s*(?:1-([23]) )?([^:]+):", entry)
        out += [f"{k} {m[2]}" for k in range(1, int(m[1]) + 1)] if m[1] else [m[2]]
    return tuple(out)


def books() -> list[str]:
    """All 73, in order. A list of your own, to do with as you like."""
    return list(_titles())


def _spread(s: str) -> list[tuple[int, int]]:
    """'9:0-3,10:1' → [(9, 0), (9, 1), (9, 2), (9, 3), (10, 1)]"""
    out = []
    for part in s.split(",") if s else ():
        c, v = part.split(":"); a, _, z = v.partition("-"); out += [(int(c), k) for k in range(int(a), int(z or a) + 1)]
    return out


@dataclass(frozen=True, slots=True)
class _Numbers:
    by: list[list[tuple[int, int]]]                 # for each verse of a book, the modern numbers it goes by; none if only this book has it
    also: dict[int, list[tuple[int, int]]]          # and those it has only a part of
    held: dict[tuple[int, int], list[int]]          # modern number: every verse that has a part of it
    span: dict[int, tuple[int, int]]                # modern chapter: its first and its last verse
    last: dict[int, int]                            # modern chapter: its highest number


@functools.lru_cache(16)
def _numbers(n: int) -> _Numbers:
    """How modern Bibles count one book. '9:1-14=9:0-13 14:12=14:12+14:11 3:24-90=': our 9:1 is their 9:0, the title of the psalm; our 14:12 is their 14:12 and has the end of 14:11 as well; and our 3:24-90 they do not have."""
    b = _open().books[n]; start = b.chapters[0][0]; by = [[(c, v)] for c, (_, a, z) in enumerate(b.chapters, 1) for v in range(a, z + 1)]; also: dict[int, list] = {}
    for item in b.otherwise.split():
        ours, theirs = item.split("="); one, _, two = theirs.partition("+"); mine, main = _spread(ours), _spread(one)
        for k, (c, v) in enumerate(mine): i = b.chapters[c - 1][0] + v - b.chapters[c - 1][1] - start; by[i], also[i] = main if len(mine) == 1 else main[k:k + 1], _spread(two)
    held: dict = collections.defaultdict(list); span: dict = {}; last: dict = collections.defaultdict(int); c = 0
    for i, ms in enumerate(by):
        while c < len(b.chapters) and b.chapters[c][0] - start <= i: c += 1
        for m in ms + also.get(i, []): held[m].append(start + i); last[m[0]] = max(last[m[0]], m[1])
        for k in {m[0] for m in ms or also.get(i, [])[:1]} or {c}: span[k] = span.get(k, (start + i,))[0], start + i
    return _Numbers(by, also, dict(held), span, dict(last))


# ---- what somebody asks for ------------------------------------------------------------------------

def _clean(name: str) -> str:
    """'the First Letter of St. Paul to the Corinthians' → '1 corinthians', and "John's first letter" → '1 john'"""
    return re.sub(r"^(\D+) (\d)$", r"\2 \1", " ".join(SHORT.get(w, w) for w in re.sub(r"'s\b|'", "", name.lower()).split() if w not in SMALL))


@functools.cache
def _called() -> tuple[dict[str, int], dict[str, int]]:
    """{what people call it: which book}, once in today's names and once in the names of this book"""
    now, n = {}, 0
    for entry in re.split(r"[|\n]", NAMES):
        name, _, more = entry.strip().partition(": "); m = re.match(r"1-([23]) (.*)", name)
        for k in range(1, int(m[1]) + 1) if m else (0,):
            for x in (_clean(m[2] if m else name), *more.replace("_", "\t").split(" ")): now.setdefault(f"{k} {x}" if k else x.replace("\t", " "), n)
            n += 1
    return now, {_clean(b.old): i for i, b in enumerate(_open().books)}


def _which(said: str, numbered: bool, own: bool) -> int | None:
    """Which book is meant. Guessing is for names with a number behind them: 'Galations 5' is a passage, 'glad' is just a word."""
    now, old = _called(); s = _clean(said); all_ = now | old if own else old | now
    if s in all_: return all_[s]
    if several := sorted({all_[f"{d} {s}"] for d in "1234" if f"{d} {s}" in all_}): raise NotThere(f"There is more than one. Is it {' or '.join(_titles()[i] for i in several)}?")
    if not (s and numbered): return None
    k = s[:2] if re.match(r"[1-4] ", s) else ""; near = [x for x in all_ if len(x) > len(k) + 3 and (x[:2] == k if k else x[0].isalpha())]
    if len(s) > len(k) + 1 and len(hits := {all_[x] for x in near if x.startswith(s) and " " not in x[len(k):]}) == 1: return hits.pop()
    words = s.split(); first = all_.get(words[0]) if len(words[0]) > 3 else None; last = all_.get(words[-1]) if len(words[-1]) > 2 or not re.search("[aeiouy]", words[-1]) else None
    if not k and first is not None and (last is None or _titles()[first] in ("Revelation", "Lamentations")): return first      # "Revelation of John 21"
    if not k and last is not None: return last                                 # "please read me Luke 2"
    alike = [x for x in near if x[0] == s[0] and sorted(x) == sorted(s)] or difflib.get_close_matches(s, near, 1, .78)      # "Mrak 5", "Galations 5"
    return all_[alike[0]] if alike and len(s) > len(k) + 3 else None


def _book(name: str, own: bool, guess: bool = True) -> bool:
    try: return _which(name, guess, own) is not None
    except NotThere: return False


def _names(s: str, own: bool) -> list[tuple[str, int, int]]:
    """The names in it, and where each begins and ends. The 2 of 'Luke 2 aloud' and of 'Luke 2 and John 3' belongs to Luke, for there is no second book of either."""
    out: list[tuple[str, int, int]] = []
    for m in NAME.finditer(s):
        name, a = m[0], m.start()
        if name[0].isdigit():
            bare = name[2:]; before = out[-1][0] if out and not s[out[-1][2]:a].strip() else ""
            second = _book(name, own) and not (before and _book(before.split()[-1], own, False) and _book(bare, own))      # not in "Luke 3 John 3"
            if JOINT.match(bare) or not second and (_book(before, own) or re.match(r" ?\d", s[m.end():]) and _book(bare, own)): name, a = bare, a + 2
        if _clean(name): out.append((name, a, m.end()))
    return out


def _roman(m: re.Match) -> str:
    if not re.fullmatch(r"c?(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})", m[0]): return m[0]
    v = [{"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[x] for x in m[0]]; return str(sum(-a if a < b else a for a, b in zip(v, [*v[1:], 0])))


def _spelt(n: int) -> str:
    """40 → 'forty': there are no figures in the text of this book"""
    if n < 20: return ONES[n]
    big, unit, name = (n // 10, 10, "") if n < 100 else (n // 100, 100, " hundred") if n < 1000 else (n // 1000, 1000, " thousand")
    head = TENS[big - 2] if n < 100 else _spelt(big) + name; return f"{head} {_spelt(n % unit)}" if n % unit else head


def _plain(said: str) -> str:
    """In small letters and without accents: Isaías → isaias. And 3¹⁶ → 3:16"""
    s = unicodedata.normalize("NFKD", re.sub(r"(?<=\d)(?=[²³¹⁰⁴-⁹])", ":", said[:400]).translate(TIDY)); return " ".join("".join(c for c in s if not unicodedata.combining(c)).lower().split()).strip(" .,;:!?'")


def _known(s: str) -> str | None:
    """'the parable of the prodigal son', 'the 10 commandments'"""
    s = re.sub(r"\b\d{1,3}\b", lambda m: _spelt(int(m[0])), s.replace("-", " ")); return next((KNOWN[k] for k in (s, re.sub(r"^the ", "", s), re.sub(r"^(?:the )?(?:parable|story) of (?:the )?", "", s)) if k in KNOWN), None)


@functools.cache
def _figure() -> tuple[re.Pattern, re.Pattern, re.Pattern, dict[str, str]]:
    """How to find numbers in words: 'third' before a chapter or a psalm, 'three' behind a book or a chapter, and those that follow such a number. And what each of them is in figures"""
    ends = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}; now, old = _called()
    def nth(words: str) -> str: *head, last = words.split(); return " ".join([*head, ends.get(last) or re.sub("y$", "ie", last) + "th"])
    def either(words: dict[str, str]) -> str: return "|".join(words).replace(" ", "[ -]").replace("one[ -]hundred", "(?:one |a )?hundred").replace("hundred[ -]", "hundred (?:and )?")
    three = {_spelt(n): str(n) for n in range(150, 0, -1)}; third = {nth(x): n for x, n in three.items()}
    names = "|".join(sorted((re.escape(x) for x in {*now, *old, *(x.lstrip("1234 ") for x in {*now, *old}), "chapter", "chapters", "psalm", "verse", "verses"} if len(x) > 2), key=len, reverse=True))
    return re.compile(rf"()\b({either(third)})(?= (?:chapter|psalm|verse)\b)"), re.compile(rf"\b((?:{names}),? )({either(three)})\b"), re.compile(rf"(\d(?::|,? (?:(?:chapter|verses?|to|through|and|or) )?))({either(three)})\b"), three | third


def _figures(s: str) -> str:
    """'the second chapter of luke', 'psalm twenty-three' and 'john three sixteen' in figures. Other numbers stay as they are, for they may be part of a sentence."""
    third, first, further, figure = _figure(); by = lambda m: m[1] + figure[re.sub("^(?:a )?(?=hundred)", "one ", m[2].replace("-", " ").replace(" and ", " "))]
    s = re.sub(rf"(?<=\bpsalm one )(?={'|'.join(ONES[10:] + TENS[:4])})", "hundred ", s); s = first.sub(by, third.sub(by, s))      # "Psalm one twenty-one"
    while (t := further.sub(by, s)) != s: s = t
    return s


def _firsts(s: str, own: bool) -> str:
    """'i samuel 3' → '1 samuel 3'. But the I in 'I love Psalm 8' is no number."""
    number = lambda m: m[2] in ("st", "saint") or _book(f"1 {m[2]}", own) or m[1] and _book(m[1], own, False)      # I St Peter, I Peter, Luke I verse 5
    s = re.sub(r"(?:(\S+) )?\bi ([a-z]{2,})(?=.*\d)", lambda m: m[0] if number(m) else f"{m[1] or ''} {m[2]}", re.sub(r"\bi am\b(?=.*\d)", " ", s)); return re.sub(r"^ ?(i{1,3}) (?=[a-z])", lambda m: f"{len(m[1])} ", s)


def _greek(m: re.Match) -> str:
    """'Esther C:12, 14-16' → 'Esther 14:1, 14:3-14:5'"""
    letter = m[2].upper(); chapter, before, here, verses = GREEK[letter]

    def place(d: re.Match) -> str:
        if not 0 < (k := int(d[0])) <= verses: raise NotThere(f"Part {letter} of Esther has {verses} verses, so there is no verse {k}.")
        return f"{chapter}:{before + k}" if k <= here else f"{chapter + 1}:{k - here}"
    return f"{m[1]} " + re.sub(r"\d+", place, m[3] or f"1-{verses}")


def _psalm(m: re.Match, own: bool) -> str:
    """'Psalm 22/23' and 'Psalm 22 (23)' have both numbers of one psalm, and the higher is the modern one. But 'Psalm 118/22' is a psalm and its verse."""
    a, b = int(m[2]), int(m[3]); return m[1] + (str((min if own else max)(a, b)) if abs(a - b) < 3 and min(a, b) > 8 else f"{a},{b}")


def _told(said: str) -> tuple[str, bool, str]:
    """What is asked, without capitals, accents, brackets and remarks; whether it counts like this book; and a passage that stood in brackets: 'my favourite verse (John 3:16)'"""
    s = re.sub(r"\b((?i:est(?:h|her)?))\.? ?([A-F]|[a-f](?=:))(?![a-zA-Z])(?: ?[:,]? ?(\d{1,3}(?!\d)[\d ,&–-]*)| *$)", _greek, re.sub(r"</?[a-zA-Z][^<>]*>", " ", said[:400]))
    s = re.sub(r"[^a-z0-9 :;,.&+()'/-]", " ", _plain(s)); inside = [x for x in re.findall(r"\(([^()]*)\)", s) if re.search(r"\d", x)]; passage = next((x for x in inside if any(_book(m[0], False) for m in NAME.finditer(x))), "")
    if inside and not re.search(r"\d", re.sub(r"\([^()]*\)|\b[1-4] ?(?=[a-z])", " ", s)): s = passage or re.sub("[()]", " ", s)      # "For God so loved the world" (John 3:16); Luke (2:7)
    s = re.sub(r"\b(ps(?:alms?|a|s)?[ .]*\d+) ?\( ?(\d+) ?\)?", r"\1/\2 ", s)
    while (t := re.sub(r"\([^()]*\)", lambda m: " vulgate " if OWN.search(m[0]) and not OWN.sub("", m[0]).strip(" ()") else " ", s)) != s: s = t      # "(Vulgate)" counts; "(22 in this book)" and "(Miserere)" do not
    own = bool(OWN.search(s)); s = " ".join(MODERN.sub(" ", OWN.sub(" ", re.sub("[()]", " ", s))).split()).strip(" .,;:&-")
    return re.sub(r"\b(ps(?:alms?|a|s)?[ .]*)(\d+) ?/ ?(\d+)", lambda m: _psalm(m, own), s).replace("/", ","), own, passage


BEHIND = r"(?:(?<=\d)|(?<=\d[a-h])|(?<=\d[a-h]{2}))"      # behind the number of a verse, with or without letters
WAYS = (      # What people write, and what it comes to: "luke 2#1-20". The # stands for the word verse, see _pieces. The order matters.
    (r"\b(?:(?:first|second|third|1st|2nd|3rd) )?(?:reading|lesson)(?: ?(?:[1-3]|i{1,3}) ?:)?(?![a-z])", " "),      # Second reading: Hebrews 1:1-6
    (r"\b(\d*1st|\d*2nd|\d*3rd|\d*[04-9]th|\d*1[1-3]th)\b", lambda m: m[0][:-2]),                                    # the 23rd psalm; but 1Th is a letter of Paul
    (r"^ ?(?:the )?(\d+) psalm\b(?! ?\d)", r"psalm \1"),
    (r"\b(\d+) verse\b(?! ?[:.]? ?\d)", r"verse \1"),                                                                  # the 3rd verse
    (r"^ ?(?:the )?(?:verses?|vv?\.?) ?(\d(?:[^a-z]|to|through|and|or)*?) ?(?:of|in|from) (.+)", r"\2, verse \1"),      # verses 7 to 9 of chapter 2 of Luke
    (r"(?:^ ?(?:the )?|\bchapter |\b(?=\d+ chapter ))(\d+) (?:chapter )?of ((?:[1-4] )?[^\d,:;]+?)(?= ?(?:$|[\d,:;]|verses?\b|vv?\b))", r"\2 \1 "),      # chapter 2 of Luke
    (r"\b(\d+) chapter\b", r"\1"),                                                                                     # Luke, 2nd chapter
    (r"\bchapters (\d+(?: ?, ?\d+)+)(?! ?[:v])", lambda m: m[1].replace(",", "&")),                                    # chapters 2, 3 are no verse 3
    (r"\blv(?=[ .]*\d)", lambda m: "lv" if re.search(r"\b(?:ps|is)[a-z]*\.? $", m.string[:m.start()]) else "lev"),     # Lv 19 is Leviticus, and Ps. LV is 55
    (r"\b(?:i{1,3}|iv)(?=(?:sam|samuel|kgs|kings|chr|chron|cor|thes|thess|tim|pet|peter|john|mac|macc|mach|par|esdras)\b)", lambda m: _roman(m) + " "),      # IICor
    (r"(?:\b(?:chapters?|chaps?|chp|cap|c)|(?<![12] )\bch)(?: ?[.:]? ?(?=\d)|\b\.? ?(?=[ivxlc]+\b))", " "),
    (r"(?:\b|(?<=\d))(?:(?:verses?|vers|vss?) ?[.:]? ?|vv?\.? ?)(?=\d)", "#"),
    (r",? ?\b(?:the )?title\b", ":0"),
    (r"(?<![a-z'\d])[ivxlc]+(?![a-z'\d])", _roman),
    (rf"{BEHIND} ?(?:to|through|thru|until|till|up to|\.{{2,}}|-[ -]*-) ?(?=[:#]? ?\d|(?:the )?end\b)", "-"),
    (r"- ?[:#]", "-"),
    (r"- ?(?:the )?end\b(?: of (?:the )?chapter)?", "-999"),
    (rf"{BEHIND} ?(?:\b(?:and|or)\b|&|\+) ?(?=#?\d)", "&"),
    (r"([,:])[ ,:]*\1", r"\1"),                                                                                        # 2::7
    (r"(?<=\d[a-h])\.(?=\d)", ","),                                                                                    # 8,2-4a.5-6
    (r"(?<![a-z\d:.,])([1-4])(?=[a-z]{2})(?![a-f]{2,3}(?![a-z]))", r"\1 "),                                            # 1Cor; but 2ab are lines of a verse
    (r"(?<=[a-z])(?=\d)", " "),                                                                                        # Cor13
    (r"\.(?!\d)|(?<!\d)\.", " "),
    (r"\s+", " "),
    (rf"{BEHIND} ?(?:(?:and )?(?:the )?following(?: verses?)?|onwards?|on(?= ?(?:$|[;,]))|ff|sqq|et seqq?)\b", "ff"),
    (r"(?<=\d) (?:f|sq)\b", "f"),
    (r"\b(?:start(?:ing)?|begin(?:ning)?|from)(?: (?:at|with|from|in|on))?(?: the)? ?#(\d+) ?(?=$|;)", r"#\1ff"),      # Luke 2 from verse 7
    (r"\b(?:start(?:ing)?|begin(?:ning)?)(?: (?:at|with|from|in|on))?(?: the)? ?(?=#)", ""),                           # Luke 2, starting at verse 7, to 9
    (r"\b((?:[1-4] )?[a-z]{2,}(?: [a-z]+)*?) (\d+)(?:(?:[.,:#] ?| )(\d+[a-h]?))? ?(?:-|to|through|until|till) ?\1 (\d+)([.,:#] ?(?=\d))?", lambda m: f"{m[1]} {m[2]}{':' * bool(m[3])}{m[3] or ''}-{m[4]}{':' * bool(m[5])}"))      # Luke 2:7 - Luke 3:2


def _find(said: str) -> list[tuple[int, list[int]]]:
    """[(which book, the places of its verses)], in the order of asking"""
    asked = " ".join("".join(c if c.isprintable() else " " for c in said).split()); asked = asked if len(asked) < 60 else asked[:57].rsplit(" ", 1)[0] + " ..."
    s, own, inside = _told(said)
    if k := _known(s): return _find(k)
    s = _figures(_firsts(s, own)); m = re.match(r"((?:[1-4] ?)?[a-z][a-z .']*?)[ .,]+(?:(?:chapter|chap|cap|ch|c)\.? )?v(?:\.,? ?|,? )(?=\d)", s)
    if m and (n := _which(m[1].replace(".", " "), False, own)) is not None and len(_open().books[n].chapters) > 1: s = f"{m[1]} 5:{s[m.end():]}"      # "Matt. v. 3-12" is chapter five, "Jude v. 3" is verse three
    for way, by in WAYS: s = re.sub(way, by, s)
    names = _names(s, own); out: list[tuple[int, list[int]]] = []; digits = bool(re.search(r"\d", s))
    if not names: raise (_NoBook if re.fullmatch(r"\d{3,}", s) or re.search("[a-z]", s) else NotThere)(f"Which {'book is that in' if digits else 'passage'}? {LIKE}")      # "3:16", "the Bible"
    asks = list(zip(names, [*(x[1] for x in names[1:]), len(s)])); asks = asks[:-1] or asks if len(said) > 400 else asks      # the last of so many may be cut in two
    for (name, a, z), end in asks:
        rest = s[z:end]; behind = re.search(r"\d", rest); rest = s[:a] if len(names) == 1 and not behind else rest; numbered = bool(re.search(r"\d", rest))      # "2:1-20 Luke"
        part = next(((b, c) for p, b, c in PARTS if re.fullmatch(p, re.sub(r"^(?:(?:the|book|story|of|and|read) )+", "", name))), None)
        n, only = (_titles().index(part[0]), part[1]) if part else (_which(name, numbered, own), None)
        if n is None and behind and re.search(r"\d", said) and not inside and not re.fullmatch(r" ?\d+ ?[:-] ?", rest):      # "Day 3: Luke 2" is a caption, "Enoch 3, Luke 2" is not
            name = re.sub(rf"^(?:{JOINT.pattern} )+", "", name); raise _NoBook(f"There is no book called \"{next(iter(re.findall(re.escape(name), said, re.I)), name)}\" in this Bible. {LIKE}")
        if n is not None and (found := (n, sorted(set(_pieces(n, only, rest, own, asked))))) not in out: out.append(found)      # "The birth of Jesus, Luke 2:1-20" has a caption too
    if not out and inside: return _find(inside)
    if not out: raise _NoBook(f"There is no book called \"{asked}\" in this Bible. {LIKE[:-1]}, or search for the words.")
    return out


def _colons(s: str, chapters: int) -> str:
    """'2 1-20', '2,1-20' and '2.1-20' → '2:1-20', and '52,13-53,12' → '52:13-53:12': many countries write it so. But in a book of one chapter '3, 5' are two verses."""
    if chapters == 1: return re.sub(r"^1 ?[ .,] ?(?=\d)", "1:", s)
    out = []
    for x in s.split(";"):
        m = re.fullmatch(r"(\d+)([.,])( ?)(\d+)([a-h]{0,3})-(\d+)\2 ?(\d+)([a-h]{0,3})", x); far = m and int(m[1]) < int(m[6]) <= chapters and not (m[3] and int(m[4]) < int(m[6]) < int(m[7]))      # "2, 1-7, 10" stays in chapter two
        out.append(f"{m[1]}:{m[4]}{m[5]}-{m[6]}:{m[7]}{m[8]}" if far else re.sub(r" ?[ .,] ?", ":", x, count=1))
    return ";".join(out)


def _pieces(n: int, only: int | None, rest: str, own: bool, asked: str) -> list[int]:
    """'2:1-7, 10-12; 3:1' → the places of these verses"""
    b = _open().books[n]; num = _numbers(n); chapters = len(b.chapters) if own else max(num.span); one = only or (1 if chapters == 1 else None); ranges: list[tuple] = []; chapter = verse = None; hard = NotThere(f"\"{asked}\" is hard to make out. {LIKE}")
    s = re.sub(r"\s*([:;&#-])\s*", r"\1", re.sub(r"(?<![\da-z])[a-z]+", " ", rest)).strip(" .,:;&-")      # "2:1-20 please"
    if s[:1] == "#" and not one: raise NotThere(f"Which {'psalm' if b.name == 'Psalms' else f'chapter of {b.name}'}? {LIKE}")
    s = re.sub(r"(^|;)(\d+) ?[,.&]?#", r"\1\2:", s); s = re.sub(r"(\d) ?#", r"\1:", s).replace("#", ""); s = re.sub(r"\s*[,.]\s*:", ":", s)      # "2, verse 7", and "2:7 and verse 9"
    several = b.name == "Psalms" and re.fullmatch(r"\d+(?:, \d+)+", s) and int(s.split(", ")[0]) < int(s.split(", ")[1])      # "Psalms 42, 43"
    s = re.sub(r"\s*,\s*", ",", s if several or ":" in s else _colons(s, 1 if one else chapters))
    if not s or one and s == "1": return _chapters(b, num, one or 1, one or chapters, own)
    joel = lambda c: 3 if c == 4 and b.name == "Joel" else c                  # the Hebrew Bible makes four chapters of these three
    for sep, piece in re.findall(r"([,;&]?)([^,;&]+)", s.replace(".", ",")):
        if not (m := PIECE.fullmatch(piece)): raise hard
        c, v, letter, onward, c2, v2, letter2 = m.groups(default=""); v = int(v)
        if v2 and not c2 and len(v2) < len(str(v)) and int(v2) < v:
            v2 = str(v)[:-len(v2)] + v2                                       # "105-12"
            if int(v2) < v: raise hard                                        # "26-2"
        onwards = sep == ";" and verse and v2 and not c2 and (v == verse + 1 or int(v2) > chapters)      # "2:1-7; 8-20"
        c = (only or int(c)) if c else one or (chapter if sep != ";" or onwards else None)
        if letter == "f" and (c is None or len(num.held.get((c, v), ())) < 6): letter, onward = "", "f"      # "3:16f" is a verse and the next; hardly any has a sixth part
        further = {"": 0, "f": 1, "ff": 999}[onward]
        if c is None and not c2: ranges.append(((joel(v), None), "", (joel(int(v2 or v) + further), None), "")); chapter = verse = None; continue
        if c is None: c, v = v, 1                                             # "Isaiah 52-53:12"
        a, z = (joel(c), v), (joel(int(c2 or c)), int(v2 or (999 if c2 else v)) + further); a, z = min(a, z), max(a, z)
        ranges.append((a, letter[:1], z, letter2[-1:] or ("" if v2 else letter[-1:]))); chapter, verse = z
    top: dict = collections.defaultdict(int)                                  # the highest verse asked for tells how somebody counts a chapter
    for a, _, z, _ in ranges:
        for c, v in (a, z): top[c] = max(top[c], v if v and v < 999 else 0)
    return [i for r in ranges for i in (_chapters(b, num, r[0][0], r[2][0], own) if r[0][1] is None else _verses(b, num, *r, own, top))]


def _chapters(b: _Book, num: _Numbers, a: int, z: int, own: bool) -> list[int]:
    count = len(b.chapters) if own else max(num.span); a, z = min(a, z), max(a, z)
    if a < 1 or a > count:
        raise NotThere(f"There are 150 psalms, so there is no Psalm {a}." if b.name == "Psalms" else f"{b.name} has only one chapter." if count == 1 else f"{b.name} has {count} chapters{' in this book' if own else ''}, so there is no chapter {a}.")
    if own: (i, *_), (j, y, x) = b.chapters[a - 1], b.chapters[min(z, count) - 1]; return list(range(i, j + x - y + 1))
    return list(range(num.span[a][0], num.span[min(z, count)][1] + 1))


def _verses(b: _Book, num: _Numbers, a: tuple[int, int], letter: str, z: tuple[int, int], letter2: str, own: bool, top: dict[int, int]) -> list[int]:
    """From verse a to verse z. A letter means a part: 51b is the second of the verses that share their verse 51."""
    _chapters(b, num, a[0], z[0], own); c = a[0]; title = b.name if max(num.span) == 1 else f"{'Psalm' if b.name == 'Psalms' else b.name} {c}"
    if not own and top[c] > num.last[c]:                                      # there is no such verse in modern Bibles, so this must be another count
        i, j = num.span[c]; k = bisect.bisect(b.chapters, i, key=lambda x: x[0]); start, first, last = b.chapters[k - 1]; stop = start + last - first
        if c == z[0] and j <= stop and (k == c or (i, j) == (start, stop)) and top[c] <= last: return _verses(b, num, (k, a[1]), "", (k, z[1]), "", True, top)      # ours: Daniel 3:57, or a psalm whose title is verse 1
        if top[c] <= HEBREW.get((b.name, c), (0, 0))[1]: a, z = (_hebrew(b.name, num, c, *x) for x in (a, z)); c = a[0]
    if own: first, last = b.chapters[c - 1][1:]; a = (c, a[1] + first - 1) if 0 < a[1] < first else a      # our Psalms 115 and 147 go on counting where the one before ends
    else: first, last = 0 if (c, 0) in num.held else 1, num.last[c]
    if not first <= a[1] <= last: raise NotThere(f"{title} has no title of its own." if not a[1] else f"{title} has {last} verse{'s' if last > 1 else ''}{' in this book' if own else ''}, so there is no verse {a[1]}.")
    if own:
        at = lambda c, v: b.chapters[c - 1][0] + min(max(v, b.chapters[c - 1][1]), b.chapters[c - 1][2]) - b.chapters[c - 1][1]
        return list(range(at(*a), at(min(z[0], len(b.chapters)), z[1]) + 1))
    out = []
    for m in sorted(m for m in num.held if a <= m <= z):
        held = num.held[m]; i = "abcdefgh".find(letter) if m == a and letter else 0; j = "abcdefgh".find(letter2) + 1 if m == z and letter2 else len(held); out += held[min(i, len(held) - 1):j]
    if not out: raise NotThere(f"{title}:{a[1]} is not in this book. The Latin that it was made from does not have that verse.")
    return out


def _hebrew(name: str, num: _Numbers, chapter: int, c: int, v: int) -> tuple[int, int]:
    """Their Malachi 3:19 is our 4:1, and their Zechariah 2:14 our 2:10."""
    before, count = HEBREW[name, chapter]; last = num.last[chapter]
    if c != chapter: return c, v + count - before - last
    v = min(v, count) - before; return (c - 1, num.last[c - 1] + v) if v < 1 else (c + 1, v - last) if v > last else (c, v)


# ---- how a passage is called -------------------------------------------------------------------------

def _written(groups: list[tuple[tuple[int, int], str, tuple[int, int], str, bool]]) -> str:
    """Groups of verses (from, letter, to, letter, are they whole chapters) → '2:1-7, 10-12; 3:1'"""
    out, at = "", None
    for (c, v), letter, (c2, v2), letter2, whole in groups:
        t = (f"{c}" if c == c2 else f"{c}-{c2}") if whole else f"{c}:{v}{letter}" + ("" if (c, v, letter) == (c2, v2, letter2) else f"-{v2}{letter2}" if c == c2 else f"-{c2}:{v2}{letter2}")
        if at == c and not whole: out += ", " + t.partition(":")[2]
        else: out += ("; " if out else "") + t
        at = None if whole else c2
    return out


def _runs(xs: list[int]) -> list[tuple[int, int]]:
    """[3, 4, 5, 9] → [(3, 5), (9, 9)]"""
    out: list[list[int]] = []
    for x in xs:
        if out and out[-1][1] == x - 1: out[-1][1] = x
        else: out.append([x, x])
    return [(a, z) for a, z in out]


def _ref(n: int, verses: list[int], tell: bool = True) -> str:
    """What people call these verses today and, if tell, how this book has it where that is another number or name. look_up understands all of it."""
    bible = _open(); b = bible.books[n]; num = _numbers(n); start = b.chapters[0][0]; there = set(verses); name = "Psalm" if b.name == "Psalms" else b.name; other = b.old if RENAMED & {b.name, b.name[2:]} else ""; ours = []; titles: set[int] = set()
    for i, j in _runs(verses): a, z = bible.number(n, i), bible.number(n, j); ours.append((a, "", z, "", a[1] == b.chapters[a[0] - 1][1] and z[1] == b.chapters[z[0] - 1][2]))
    mine = _written(ours); begins, ends = ({x[k]: c for c, x in num.span.items()} for k in (0, 1)); c, d = begins.get(verses[0]), ends.get(verses[-1])
    if c and d and len(ours) == 1: groups = [((c, 0), "", (d, 0), "", True)]
    else:
        every = sorted(num.held); place = {m: k for k, m in enumerate(every)}; groups = []
        for i, j in _runs(sorted({place[m] for x in verses for m in num.by[x - start] + [m for m in num.also.get(x - start, ()) if there.issuperset(num.held[m])]})):
            a, z = every[i], every[j]; whole = (i == 0 or every[i - 1][0] < a[0]) and z[1] == num.last[z[0]] and all(there.issuperset(range(num.span[c][0], num.span[c][1] + 1)) for c in range(a[0], z[0] + 1))
            if not whole and a[1] == 0 and i < j: titles.update(num.held[a]) if there.issuperset(num.held[a]) else None; a = every[i + 1]      # a psalm that is cut has its title all the same
            p, q = num.held[a], num.held[z]; k = next(k for k, x in enumerate(p) if x in there); l = max(k for k, x in enumerate(q) if x in there)
            groups.append((a, "abcdefgh"[k:k + 1] if k or a == z and l < len(q) - 1 else "", z, "abcdefgh"[l:l + 1] if l < len(q) - 1 or a == z and k else "", whole))
    theirs = _written(groups).replace(":0", ", title")
    if theirs and _same(f"{name} {theirs}", n, there, titles): said, plain = name if max(num.span) == 1 and theirs == "1" else f"{name} {theirs}", re.sub(r"(?<=\d)[a-h]", "", theirs)
    elif _same(f"{name} {mine}", n, there, set()): said, plain = f"{name} {mine}", mine
    else: return f"{b.old if b.old[:1] in '34' else name} {mine} in this book"
    old = " ".join(x for x in (other, mine if plain != mine else "") if x); return f"{said} ({old} in this book)" if tell and old else said


def _same(ref: str, n: int, there: set[int], titles: set[int]) -> bool:
    try: found = _find(ref)
    except NotThere: return False
    return len(found) == 1 and found[0][0] == n and set(found[0][1]) in (there, there - titles)


# ---- what the others call -------------------------------------------------------------------------------

def look_up(said: str, limit: int = 2600) -> Passage:
    """'Luke 2', 'lk 2:1-20', 'Ps 23:4', '1 Cor 13', 'II Kings 5', 'Douay Psalm 22'. No more letters than the limit, whole verses only, and always one."""
    (n, verses), *others = _find(said); bible = _open(); num = _numbers(n); room, k = limit, 0
    for i in verses:
        c, v = bible.number(n, i); room -= len(f"{c}:{v} \n") + len(bible.verse(i))
        if room < -1 and k: break
        k += 1
    if k < len(verses): k = next((x for x in range(k, max(1, k - k // 3) - 1, -1) if bible.verse(verses[x - 1])[-1] in ".?!"), k)      # better at the end of a sentence, if there is one near
    shown, rest = verses[:k], verses[k:]; numbers = [bible.number(n, i) for i in shown]; one = numbers[0][0] == numbers[-1][0]
    if not rest and not others: rest = list(range(shown[-1] + 1, max((a <= shown[0], z) for a, z in num.span.values() if a <= shown[-1] <= z)[1] + 1))      # a verse can end one chapter and begin the next
    more = [_ref(m, vs, tell=False) for m, vs in [*([(n, rest)] if rest else []), *others]]
    return Passage(_ref(n, shown), "\n".join(f"{v if one else f'{c}:{v}'} {bible.verse(i)}" for i, (c, v) in zip(shown, numbers)), "; ".join(more) or None)


def search(words: str, most: int = 12) -> list[tuple[str, str]]:
    """(ref, verse) for the verses that have all these words, best first: the very words before other forms of them, and words that stand together before words far apart.
    Many know a line from another Bible, where it goes a little differently. If it is one that everybody knows, its place here comes first; and if no verse has all the words, the few that have most of them are better than nothing."""
    bible = _open(); s = _plain(words); tell = lambda i: (_ref(bible.book_of(i), [i]), bible.verse(i))
    if _known(s) or re.search(r"\d", s):                                      # "Luke 2:7" is no search, but clear enough
        try: return [tell(i) for _, vs in _find(s) for i in vs][:most]
        except _NoBook:
            if (m := re.search(r"[a-z.] ?(\d+)[\d:.,; -]*$", s)) and int(m[1]) <= 150: return []      # "Enoch 1:9" asks for a book that is not there
            s = re.sub(r"\bone (?=hundred|thousand)", "", re.sub(r"\d{1,6}", lambda m: _spelt(int(m[0])), s))      # "40 days", "144000"
        except NotThere: return []
    text, at = bible.text.lower(), bible.at; said = re.findall(r"[a-z]+(?:'[a-z]+)?", s)[:24]; asked = collections.Counter(said); line = f" {' '.join(said)} "
    if not asked: return []
    main = [w for w in asked if w.removesuffix("'s") not in LITTLE and not re.search("'(?!s$)", w)] or list(asked); forms, starts = {}, {}      # nor "don't" and "I'm"
    for w in asked: forms[w], starts[w] = _forms(w)
    found = {w: _having(text, at, forms[w], starts[w]) for w in main}

    def cost(i: int) -> tuple[float, int]:
        """How badly a verse answers, and where in it"""
        verse = text[at[i]:at[i + 1] - 1]; c = k = 0; spots = []
        for w, times in asked.items():
            other, hits = next(((n, h) for n, f in enumerate(forms[w] if w in main else forms[w][:1]) if (h := [m.start() for m in f.finditer(verse)])), (1, []))
            c += other + (max(0, times - len(hits)) if hits and w in main else 0); spots += [(h, k) for h in hits]; k += bool(hits)      # holy, holy, holy
        width, place = _nearest(sorted(spots), k); return 10 * c + width, place

    best = [i for *_, i in heapq.nsmallest(most, ((*cost(i), i) for i in set.intersection(*found.values())))]
    if not best:
        rare = {w: math.log(len(at) / len(v)) if v else 5 for w, v in found.items()}; have = collections.Counter(); enough = max(sum(rare.values()) / 2, max(rare.values()) + .001)      # half of what is rare in it, and more than one word
        for w, v in found.items(): have.update(dict.fromkeys(v, rare[w]))
        best = [i for *_, i in heapq.nsmallest(min(5, most), ((c - 250 * x / sum(rare.values()), p, i) for i, x in have.items() if x > enough for c, p in [cost(i)]))]
    meant = [i for x in re.split(r"\s*[|\n]\s*", REMEMBERED) for place, phrases in [re.fullmatch(r"(.+?:\d+) (.+)", x).groups()] if any(f" {p} " in line for p in phrases.split("; ")) for i in sorted(_find(place)[0][1], key=cost)]
    return [tell(i) for i in dict.fromkeys(meant + best)][:most]


def _many(word: str) -> list[str]: return [word + "s"] + ([word + "es"] if re.search("(?:[sxzo]|[cs]h)$", word) else [])


def _bent(base: str) -> list[str]:
    """love → loves, loveth, loved, lovest, loving: what this English can make of a word, whether or not it does"""
    if base[-1] == "e": return [base + x for x in ("s", "th", "st", "n", "ing")] + [base[:-1] + "ing"] + ([base + "d"] if base != "see" else []) + ([base[:-2] + "ying"] if base[-2:] == "ie" else [])
    if re.search("[^aeiou]y$", base): return [base[:-1] + x for x in ("ies", "ieth", "ied", "iest")] + [base + "ing"]
    twice = base + base[-1] if re.search("[aeiou][bdglmnprt]$", base) else base; stems = {twice} if re.fullmatch("[^aeiou]*[aeiou][^aeiouwxy]", base) else {base, twice}      # sin, sinneth. No "cateth", which is a town and no cat
    return _many(base) + [x + y for x in sorted(stems) for y in ("eth", "ed", "est", "ing", "en")] + ([base + "n"] if base[-1] == "w" else [])


def _bases(word: str) -> list[str]:
    """loving → loving, love; cities → cities, city. Those that are no words do no harm"""
    out = [word]
    for end in ("ing", "eth", "est", "ed", "en"):
        if word.endswith(end) and len(x := word[:-len(end)]) > 2: out += [x, *([x + "e"] if end != "en" else []), *([x[:-1]] if x[-1] == x[-2] else []), *([x[:-1] + "y"] if x[-1] == "i" else [])]
    if word.endswith("ies") and len(word) > 4: out.append(word[:-3] + "y")
    elif len(word) > 3 and not re.search("([^e]a|[isu])s$", word) and word[-1] == "s": out += [word[:-1], *([word[:-2]] if word[-2] == "e" else [])]      # Judas is not more than one Juda
    return [x for x in dict.fromkeys(out) if x == word or x not in LITTLE]


@functools.cache
def _kin() -> dict[str, list[str]]: return {w: group.split() for group in re.split(r"\s*[|\n]\s*", UNEVEN) for w in group.split()}


@functools.lru_cache(256)
def _forms(word: str) -> tuple[list[re.Pattern], list[str]]:
    """The word itself; the same in the English of this book (Noe for Noah, honour for honor); one or many (star, stars) and other forms of it (love, loveth, loving; speak, spoke); and how all of these begin"""
    bare = word.removesuffix("'s"); alike = [x for x in dict.fromkeys((_open().words.get(bare), *ALSO.get(bare, "").split("|"), *(re.sub(a, b, bare) for a, b in SPELT))) if x and x != bare]; every = dict.fromkeys([word, bare, *(x.lower() for x in alike)])
    for base in [y for x in (bare, *alike) if x.islower() for y in _bases(x)]:           # names stay as they are
        kin = _kin().get(base, []); every |= dict.fromkeys([base, *_bent(base), *kin, *(_bent(kin[0]) if kin else [])])
    many = [bare, *_many(bare), *(x for x in _bases(bare) if bare in _many(x))]; starts = collections.defaultdict(list)
    for x in every: starts[x[:2]].append(x)
    return [re.compile(rf"\b(?:{'|'.join(map(re.escape, x))})\b") for x in ([word], *([x.lower()] for x in alike), many)] + [re.compile(rf"\b(?:{'|'.join(map(re.escape, sorted(every, key=len, reverse=True)))})(?:'s)?\b")], [os.path.commonprefix(x) for x in starts.values()]


def _having(text: str, at: array, forms: list[re.Pattern], starts: list[str]) -> set[int]:
    """Which verses have a word in any of its forms"""
    out = set(); wide = forms[-1]
    for x in starts:
        p = text.find(x)
        while p >= 0:
            if (p == 0 or not text[p - 1].isalpha()) and wide.match(text, p): i = bisect.bisect(at, p) - 1; out.add(i); p = text.find(x, at[i + 1])
            else: p = text.find(x, p + 1)
    return out


def _nearest(spots: list[tuple[int, int]], n: int) -> tuple[int, int]:
    """(width, place) of the shortest stretch that has all n words; in another order than asked they count as a little further apart"""
    best, have, a = (10 ** 6, 0), collections.Counter(), 0
    for z, (p, w) in enumerate(spots):
        have[w] += 1
        while len(have) == n:
            q, x = spots[a]; order = [y for _, y in spots[a:z + 1]]; best = min(best, (p - q + 6 * (order != sorted(order)), q)); have[x] -= 1; a += 1
            if not have[x]: del have[x]
    return best
