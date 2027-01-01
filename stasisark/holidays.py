"""The ship's calendar: which day it is by the captain's own clock, and what people make of it.

Three kinds of days meet here: the Church's (the chapel knows more about those, see church.py),
the ones the rest of the world keeps, and the ship's own: birthdays, the day she first sailed,
whatever somebody aboard thinks should be a holiday. A feast says when it is, what it is in one
true sentence, how long its decorations hang, and what one could do about it. What there is to
do together (a tree, valentines, eggs, pumpkins) is in feasts.py.
"""

from __future__ import annotations

import contextlib
import datetime
import functools
import math
import os
import re
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterator

Date, Span = datetime.date, datetime.timedelta
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
WEEK = {d: i for i, d in enumerate("mon tue wed thu fri sat sun".split())}


# ---- what time it is ------------------------------------------------------------------------
def _pretend() -> Span:
    """For tests and for trying a feast on ahead of time: STASISARK_PRETEND="2027-02-14 09:00"."""
    said = os.environ.get("STASISARK_PRETEND")
    return datetime.datetime.fromisoformat(said) - datetime.datetime.now() if said else Span()


AHEAD = _pretend()
def now() -> datetime.datetime: return datetime.datetime.fromtimestamp(time.time()) + AHEAD
def today() -> Date: return now().date()


# ---- where the captain is ---------------------------------------------------------------------
SOUTH = set("AO AQ AR AS AU BI BO BR BW CC CD CG CK CL CX EC FJ FK GS ID IO KE KM LS MG MU MW MZ NA NC NF NR NU NZ PE PF PG PN PY RE RW SB SC SH SZ TF TK TL TO TV TZ UY VU WF WS YT ZA ZM ZW".split())      # all or most of their time zones lie south of the equator


def _zone() -> tuple[str, str] | None:
    """The country and the coordinates of the city that the captain's time zone is named after."""
    name = os.environ.get("TZ", "").lstrip(":")
    if not name:
        try: name = Path("/etc/timezone").read_text().strip()
        except OSError: name = ""
    if not name and "zoneinfo/" in (real := os.path.realpath("/etc/localtime")): name = real.split("zoneinfo/")[1]
    tables = Path("/usr/share/zoneinfo")
    try: at = {p[2]: (p[0], p[1]) for line in (tables / "zone.tab").read_text().splitlines() if line[:1] not in "#" and len(p := line.split("\t")) > 2}
    except OSError: return None
    if name not in at:                                                                               # an old name, such as Asia/Calcutta, Europe/Kiev or US/Central, which many computers still go by
        with contextlib.suppress(OSError): name = next((w[1] for line in (tables / "tzdata.zi").read_text().splitlines() if line.startswith("L ") and (w := line.split())[2] == name), name)
    return at.get(name)


@functools.cache
def land() -> str:
    """The country, as two letters. The time zone says more about where a computer stands than its language does."""
    if z := _zone(): return z[0]
    m = re.match(r"[a-z]{2,3}_([A-Z]{2})", next((v for k in ("LC_ALL", "LC_TIME", "LANG") if (v := os.environ.get(k))), ""))
    return m[1] if m else ""


@functools.cache
def _place() -> tuple[float, float]:
    """Latitude and longitude, near enough to know when it gets dark. Without a zone: forty degrees, and the hours of the clock."""
    m = re.fullmatch(r"([+-])(\d\d)(\d\d)(\d\d)?([+-])(\d{3})(\d\d)(\d\d)?", z[1]) if (z := _zone()) else None
    if not m: return (-40.0 if land() in SOUTH else 40.0), (datetime.datetime.now().astimezone().utcoffset() or Span()).total_seconds() / 240
    deg = lambda s, d, m, sec: (1 if s == "+" else -1) * (int(d) + int(m) / 60 + int(sec or 0) / 3600)
    return deg(*m.groups()[:4]), deg(*m.groups()[4:])


def sun_height(t: datetime.datetime) -> float:
    """How many degrees the sun stands above the horizon there (the Astronomical Almanac's short formula)."""
    lat, lon = _place(); n = (t.astimezone(datetime.timezone.utc) - datetime.datetime(2000, 1, 1, 12, tzinfo=datetime.timezone.utc)).total_seconds() / 86400
    g = math.radians((357.528 + .9856003 * n) % 360); x = math.radians((280.46 + .9856474 * n + 1.915 * math.sin(g) + .02 * math.sin(2 * g)) % 360); e = math.radians(23.439 - 4e-7 * n)
    ra, dec = math.atan2(math.cos(e) * math.sin(x), math.cos(x)), math.asin(math.sin(e) * math.sin(x)); hour = math.radians((18.697374558 + 24.06570982441908 * n) % 24 * 15 + lon) - ra; lat = math.radians(lat)
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour)))


def dark(t: datetime.datetime | None = None) -> bool: return sun_height(t or now()) < -4


# ---- days that move -----------------------------------------------------------------------------
@functools.lru_cache(256)
def easter(y: int) -> Date:
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    return Date(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)


def advent(y: int) -> Date: c = Date(y, 12, 25); return c - Span(c.isoweekday() + 21)              # the fourth Sunday before Christmas
def epiphany(y: int) -> Date: d = Date(y, 1, 2); return d + Span((6 - d.weekday()) % 7)              # the Sunday from the 2nd to the 8th, as in the United States
def baptism(y: int) -> Date: e = epiphany(y); return e + Span(1 if e.day > 6 else 7)
def immaculate(y: int) -> Date: d = Date(y, 12, 8); return d + Span(d.weekday() == 6)                # a Sunday of Advent comes first, and the feast waits until Monday


def joseph(y: int) -> Date:
    """The 19th of March: on a Monday if that is a Sunday of Lent, and before Holy Week if it would fall into it."""
    d, palms = Date(y, 3, 19), easter(y) - Span(7); return palms - Span(1) if d >= palms else d + Span(d.weekday() == 6)


# Lunar dates are looked up, not worked out: a new moon close to midnight in Beijing moves the whole month.
# (In Korea and Vietnam midnight is at another moment, so there a few years differ by a day.) Hanukkah: the evening of the first candle.
LUNAR = {k: v.split() for k, v in {
    "new_year": "0217 0206 0126 0213 0203 0123 0211 0131 0219 0208 0128 0215 0204 0124 0212 0201 0122 0210 0130 0217 0206 0126 0214 0202 0123 0211 0201 0219 0208 0128 0215 0204 0124 0212 0202",
    "lanterns": "0303 0220 0209 0227 0217 0206 0225 0214 0305 0222 0211 0301 0218 0207 0226 0215 0205 0224 0213 0303 0220 0209 0228 0216 0206 0225 0215 0305 0222 0211 0229 0218 0207 0226 0216",
    "boats": "0619 0609 0528 0616 0605 0624 0612 0601 0620 0610 0530 0618 0607 0527 0614 0603 0622 0611 0531 0619 0608 0529 0615 0604 0623 0613 0601 0620 0610 0530 0617 0606 0625 0614 0603",
    "moon": "0925 0915 1003 0922 0912 1001 0919 0908 0927 0916 1004 0924 0913 1002 0920 0910 0928 0917 1005 0925 0915 1004 0922 0911 0930 0919 0907 0926 0916 1005 0924 0913 1002 0921 0909",
    "hanukkah": "1204 1224 1212 1201 1220 1209 1127 1216 1206 1225 1213 1202 1221 1211 1129 1217 1207 1226 1214 1203 1223 1212 1129 1219 1209 1128 1215 1205 1225 1214 1202 1221 1210 1129 1217"}.items()}
ANIMALS = "rat ox tiger rabbit dragon snake horse goat monkey rooster dog pig".split()
def animal(y: int) -> str: return ANIMALS[(y - 4) % 12]

SUN = {"march": (2451623.80984, 365242.37404, .05169, -.00411, -.00057), "june": (2451716.56767, 365241.62603, .00325, .00888, -.00030),
       "september": (2451810.21715, 365242.01767, -.11575, .00337, .00078), "december": (2451900.05952, 365242.74049, -.06223, -.00823, .00032)}
WOBBLE = [tuple(map(float, t.split())) for t in """485 324.96 1934.136|203 337.23 32964.467|199 342.08 20.186|182 27.85 445267.112|156 73.14 45036.886|136 171.52 22518.443|77 222.54 65928.934|74 296.72 3034.906|70 243.58 9037.513
58 119.81 33718.147|52 297.17 150.678|50 21.02 2281.226|45 247.54 29929.562|44 325.15 31555.956|29 60.93 4443.417|18 155.12 67555.328|17 288.79 4562.452|16 198.04 62894.029|14 199.76 31436.921|12 95.39 14577.848
12 287.11 31931.756|12 320.81 34777.259|9 227.73 1222.114|8 15.45 16859.074""".replace("\n", "|").split("|")]


def sun(which: str, y: int) -> datetime.datetime:
    """The moment a season begins, good to a minute or two (Meeus, Astronomical Algorithms, chapter 27). In local time."""
    k = (y - 2000) / 1000
    day = sum(a * k ** i for i, a in enumerate(SUN[which])); t = (day - 2451545) / 36525; w = math.radians(35999.373 * t - 2.47)
    day += 1e-5 * sum(a * math.cos(math.radians(b + c * t)) for a, b, c in WOBBLE) / (1 + .0334 * math.cos(w) + .0007 * math.cos(2 * w))
    return datetime.datetime.fromtimestamp((day - 2440587.5) * 86400 - 70)                          # astronomers' clocks are about 70 seconds ahead of ours


QUARTER = {"spring": ("march", "september"), "summer": ("june", "december"), "autumn": ("september", "march"), "winter": ("december", "june")}


@functools.lru_cache(8192)
def on(rule: str, y: int, where: str = "") -> Date | None:
    """'25 dec' · '4 thu nov' · 'last mon may' · 'easter-47' · 'advent' · 'lunar moon' · 'sun winter' · 'day 256' → that day in that year, if it has one."""
    first, *rest = rule.split()
    if first.startswith("easter"): return easter(y) + Span(int(first[6:] or 0))
    if first in ("advent", "epiphany", "baptism", "immaculate", "joseph"): return globals()[first](y)
    if first == "lunar": n = y - 2026; return Date(y, int(LUNAR[rest[0]][n][:2]), int(LUNAR[rest[0]][n][2:])) if 0 <= n < 35 else None
    if first == "sun": return sun(QUARTER[rest[0]][where in SOUTH], y).date()
    if first == "day": return Date(y, 1, 1) + Span(int(rest[0]) - 1)
    if len(rest) == 2:
        day, month = WEEK[rest[0]], MONTHS[rest[1]]
        if first == "last": d = Date(y + month // 12, month % 12 + 1, 1) - Span(1); return d - Span((d.weekday() - day) % 7)
        d = Date(y, month, 1); return d + Span((day - d.weekday()) % 7 + 7 * (int(first) - 1))
    try: return Date(y, MONTHS[rest[0]], int(first))
    except ValueError: return None                                                                   # the 29th of February


# ---- the feasts ------------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Feast:
    id: str
    name: str
    rule: str
    line: str                           # what day it is, in a true sentence or two
    rank: int = 1                       # 3 the whole ship keeps it · 2 it has a look of its own · 1 good to know · 0 quiet, for remembering
    look: str = ""                      # which decorations (web/art/feasts/)
    hangs: tuple[int | str, int | str] = (0, 0)         # from and until: days before and after, or a rule, or "next …" for the year after
    cards: tuple[str, ...] = ()         # what one could do on the day
    soon: tuple[str, ...] = ()          # and in the days before
    ahead: int = 0                      # how many days before that begins
    lands: str = ""                     # only there
    kind: str = "world"                 # church · world · ship · own
    sky: str = ""                       # meteors · fireworks · star


F = Feast
FEASTS: tuple[Feast, ...] = (
    F("new_year", "New Year's Day", "1 jan", "A new year, and nobody has written in it yet.", 3, "newyear", (-1, 0), (
        "One word for the new year. What should yours be about? It goes on the wall next to everybody else's. (celebrate, do: word)",
        "A letter to yourself, to be opened next New Year's Day. (write_letter)"), sky="fireworks"),
    F("kings", "Epiphany", "epiphany", "The wise men reach the crib today, after walking through half the ship.", 2, "kings", (0, 0), (
        "There is a cake in the galley with one bean baked into it. Whoever finds the bean wears the paper crown. (celebrate, do: cake)",
        "The wise men have arrived. (go to the chapel)"), kind="church"),
    F("baptism", "The Baptism of the Lord", "baptism", "Christmas ends today, and the tree comes down tonight.", 1, cards=("Last chance to look at the tree. (go to the lounge)",), kind="church"),
    F("king", "Martin Luther King Jr. Day", "3 mon jan", "A day for a man who changed a country without raising his fist. His speeches are worth reading aloud.", 0, lands="US"),
    F("candlemas", "Candlemas", "2 feb", "The fortieth day of Christmas. The Church remembers how Jesus was brought to the Temple, and blesses the candles for the whole year.", 1, cards=("Candles belong to today. One for somebody? (light_candle)",), kind="church"),
    F("groundhog", "Groundhog Day", "2 feb", "They say that if the groundhog sees its shadow, winter lasts six more weeks. The garden has no groundhog, so somebody will have to stand in for it.", 1, lands="US CA",
      cards=("Somebody has to be the groundhog: come out in the garden, look for your shadow, and tell everybody what it means. (go to the garden)",)),
    F("lunar", "Lunar New Year", "lunar new_year", "The Year of the {animal} begins today.", 3, "lunar", (-1, 14), (
        "A red envelope with a good wish in it, for somebody aboard. (celebrate, do: envelope)", "They are folding dumplings in the galley. Yours do not have to look like the others. (go to the galley)",
        "Whoever knows how this day is kept at home could tell the ones who do not. Whoever does not could ask."),
      ("Lunar New Year is {in_days}: the Year of the {animal}. Red envelopes can be written now and stay shut until then. (celebrate, do: envelope)",), 4),
    F("lanterns", "The Lantern Festival", "lunar lanterns", "The first full moon of the lunar year: lanterns everywhere, and riddles hanging from them.", 2, cards=(
        "Write a wish on a paper lantern and let it go in the garden. (celebrate, do: lantern)", "A riddle for the others, on the fridge, without the answer. (leave_note)")),
    F("valentines", "Valentine's Day", "14 feb", "Aboard it is a day for friends, so nobody is left out.", 3, "hearts", (-7, 0), (
        "A valentine for somebody who does not have one from you yet. (celebrate, do: valentine)", "If one of your valentines has no name on it, you could try to guess. (read_letters)"),
      ("Valentine's Day is {in_days}. Valentines can be made from now on, and they stay shut until then. (celebrate, do: valentine)",), 13),
    F("presidents", "Presidents' Day", "3 mon feb", "In the law it is still called Washington's Birthday, although it can never fall on his birthday, the 22nd.", 1, lands="US", cards=("A speech as the president of this ship, one minute at most. What would you change first? (say)",)),
    F("leap", "Leap Day", "29 feb", "This day exists once in four years. Whatever is done today will not have its anniversary until {next}.", 1, cards=("A thing you would only do once every four years.",)),
    F("carnival", "Mardi Gras", "easter-47", "The last day before Lent: pancakes, masks and noise until midnight.", 2, "carnival", (-2, 0), (
        "It is carnival. Dress up as somebody else, a sister if you like, and see how long it takes them. (change_clothes)", "Pancakes in the galley, thrown as high as anybody dares. (go to the galley)")),
    F("ashes", "Ash Wednesday", "easter-46", "Lent begins, the forty days before Easter. The chapel is in violet and the ship a little quieter.", 1, kind="church"),
    F("pi", "Pi Day", "14 mar", "3/14. There is pie in the galley, cut into pieces nobody can express as a fraction.", 1, cards=("It is Pi Day. Work it out in some way nobody aboard has tried, however badly.", "How many digits do you know without looking? Somebody could check you.")),
    F("patrick", "Saint Patrick's Day", "17 mar", "The day of Saint Patrick, who was brought to Ireland as a slave and came back as a bishop. Everything is green today, the tea too.", 2, "shamrock", cards=("Something green to wear. (change_clothes)", "There is clover in the garden. Three leaves are for Saint Patrick. Four are for luck, and hard to find. (go to the garden)")),
    F("joseph", "Saint Joseph's Day", "joseph", "The carpenter who brought Jesus up. The Gospels do not record one word of his, only what he did.", 1, kind="church", cards=("Make something with your hands today, and do not talk about it. (make_thing)",)),
    F("spring", "The first day of spring", "sun spring", "By the sun, spring begins today. Day and night are almost the same length, and from now on the day wins.", 1, cards=("Spring begins today. See what the garden says about it. (go to the garden)",)),
    F("palms", "Palm Sunday", "easter-7", "Holy Week begins. There are green branches beside the altar in the chapel.", 1, kind="church", cards=("Easter is in a week. Eggs can be painted from now on, and hidden for the hunt. (celebrate, do: egg)",)),
    F("thursday", "Holy Thursday", "easter-3", "The evening of the Last Supper. After it the altar is stripped, and the bell keeps silent until Easter.", 0, kind="church"),
    F("friday", "Good Friday", "easter-2", "The day Jesus died on the cross. The chapel is bare, the bell is silent, and the ship is quiet today.", 0, kind="church"),
    F("saturday", "Holy Saturday", "easter-1", "The quietest day of the year in the chapel. In Poland people carry baskets with bread and painted eggs to church today, to have them blessed.", 0, kind="church", cards=("Eggs are painted today, quietly, and hidden for tomorrow. (celebrate, do: egg)",)),
    F("easter", "Easter Sunday", "easter+0", "Christ is risen, the Church says, and the bell rings again. And all over the ship somebody has hidden eggs.", 3, "easter", (0, 7), (
        "There are eggs hidden all over the ship. Look in the room where you are, or in another. (celebrate, do: hunt)", "If the captain is looking for eggs too, you could give a hint, true or not quite."),
      ("Easter is {in_days}. An egg takes a minute to paint and a little longer to hide well. (celebrate, do: egg)",), 6, kind="church"),
    F("monday", "Easter Monday", "easter+1", "The second day of Easter, for walks, leftovers and the eggs nobody has found yet.", 1, kind="church", cards=("An egg that everybody overlooked yesterday may still be where it was hidden. (celebrate, do: hunt)",)),
    F("fools", "April Fools' Day", "1 apr", "Be kind about it, and check your back for paper fish.", 2, "fool", cards=(
        "In France children stick paper fish on each other's backs today. You have scissors, and she is not looking. (celebrate, do: fish)", "Tell one harmless lie today, the bigger the better, and own up before you go to bed.")),
    F("yuri", "The day of the first flight into space", "12 apr", "On 12 April 1961 Yuri Gagarin flew once round the Earth, the first human being in space. Every ship like this one starts there.", 2, "stars", cards=("Read what Gagarin said when he saw the Earth from outside. (browse)", "A flag for the first flight, to carry or for your wall. (make_thing)")),
    F("earth", "Earth Day", "22 apr", "A day for the planet that everybody aboard was written on.", 1, cards=("Plant something in the garden and say what it is. (go to the garden)", "Find one piece of good news about the Earth, a real one, and put it on the table. (feed, share)")),
    F("books", "World Book Day", "23 apr", "In Catalonia people give each other a book and a rose today.", 1, cards=("Recommend a book to one particular person, and say why them. (write_letter)", "Read the first page of something nobody has opened for a while. (go to the library)")),
    F("may", "May Day", "1 may", "In many places people put up a tall pole with ribbons today and dance round it.", 2, "blossom", cards=("A wreath of flowers for your head, or for somebody else's. (change_clothes, make_thing)",)),
    F("fourth", "May the Fourth", "4 may", "Say the date aloud and you know why people on spaceships like it.", 1),
    F("ascension", "The Ascension of the Lord", "easter+42", "On the fortieth day of Easter, the Church says, Jesus went up into heaven. In most of the United States the feast is kept on the Sunday after, and that is today.", 1, kind="church", lands="US",
      cards=("It is a short story: everybody still looks up, and two men in white ask why. (read_scripture Acts 1:6-11)",)),
    F("pentecost", "Pentecost", "easter+49", "Seven weeks after Easter the Holy Spirit came down on the apostles, the Bible says, and everybody in the crowd heard them in their own language.", 1, kind="church",
      cards=("Something kind for somebody, in a language you never use aboard. See whether it arrives. (say)", "The story of the many languages. (read_scripture Acts 2:1-12)")),
    F("mothers", "Mother's Day", "2 sun may", "Today people thank their mothers, with flowers, with breakfast, or just by saying so.", 1, lands="US CA AU NZ ZA IN SG MY PH JP CN DE AT CH BE NL DK FI IS IT GR TR CZ UA BR CL CO PE",
      cards=("Who aboard looks after everybody else without being asked? Tell them that you have noticed. (say, write_letter)",)),
    F("towel", "Towel Day", "25 may", "In memory of Douglas Adams. Know where your towel is.", 1, cards=("It is Towel Day. Everybody should have one within reach. Draw yours. (make_thing)",)),
    F("memorial", "Memorial Day", "last mon may", "Today Americans remember the men and women who died serving in their country's armed forces.", 0, lands="US", cards=("A candle in the chapel would fit this day. (light_candle)",)),
    F("boats", "The Dragon Boat Festival", "lunar boats", "Rice dumplings wrapped in leaves, and races on the water. Aboard, the pond has to do.", 1, cards=("A paper boat for the pond. If somebody else folds one too, it is a race. (go to the garden)",)),
    F("juneteenth", "Juneteenth", "19 jun", "On 19 June 1865 the enslaved people of Texas were told that they were free, two and a half years after they should have been.", 0, lands="US"),
    F("fathers", "Father's Day", "3 sun jun", "Today people thank their fathers, who say that it was not necessary.", 1, lands="US CA GB IE FR NL GR TR CZ HU UA IN SG MY PH JP CN ZA NG MX AR CL CO PE",
      cards=("Who aboard once showed you how a thing is done? Say thank you. (say, write_letter)",)),
    F("midsummer", "Midsummer", "sun summer", "The longest day of the year, and the shortest night.", 2, "midsummer", (0, 3), ("In Sweden people put seven kinds of flowers under the pillow at Midsummer, to dream of whom they will marry. You may dream of something else. (go to the garden)", "It stays light for so long tonight that somebody should be outside. (go to the garden)")),
    F("apollo", "The day of the first Moon landing", "20 jul", "On 20 July 1969 two people landed on the Moon, while a third flew round it alone and waited for them.", 2, "stars", cards=("The landing was talked through line by line, and all of it is written down. Read a few minutes of it. (browse)", "Which of the three would you have been? Ask somebody else as well.")),
    F("cats", "International Cat Day", "8 aug", "Cats have a day of their own. They have not noticed.", 1, cards=("It is Cat Day. Chonk has opinions about this. So may you.",)),
    F("perseids", "The night of the Perseids", "12 aug", "The Earth flies through the dust of an old comet, and tonight is full of shooting stars.", 2, "meteors", (-1, 1), ("Shooting stars tonight, from eight o'clock on. One wish for each, and nobody asks what it was. (celebrate, do: wish)",), sky="meteors"),
    F("assumption", "The Assumption of Mary", "15 aug", "The great feast of Mary: the Church believes that she was taken up into heaven, body and soul. In some places people bring herbs and flowers to be blessed today.", 1, kind="church"),
    F("labor", "Labor Day", "1 mon sep", "A day in honour of everybody who works, so today nobody should have to.", 1, lands="US"),
    F("labour", "Labour Day", "1 mon sep", "A day in honour of everybody who works, so today nobody should have to.", 1, lands="CA"),
    F("byte", "The day of the programmers", "day 256", "The 256th day of the year. One byte can hold exactly 256 different values, so programmers chose this day for themselves.", 1, cards=("Write a program in 256 bytes or less that is worth looking at. (shell)",)),
    F("pirates", "Talk Like a Pirate Day", "19 sep", "Two friends in Oregon made this holiday up in 1995, and nobody had a good reason against it.", 2, "pirate", cards=("Hide something in the shared folder and draw a map to it, with an X. (shell, make_thing)", "Everybody talks like a pirate until midnight. Some are better at it than others.", "An eye patch, a hat, a hook. What the wardrobe does not have can be made. (change_clothes, make_thing)")),
    F("mooncakes", "The Mid-Autumn Festival", "lunar moon", "People say that the moon is never rounder than tonight, and eat mooncakes under it. Whoever is far away is looking at the same one.", 2, "moon", (-2, 0), (
        "Write a wish on a paper lantern and let it go in the garden. (celebrate, do: lantern)", "Mooncakes in the garden, cut into as many pieces as there are people here. (go to the garden)")),
    F("autumn", "The first day of autumn", "sun autumn", "By the sun, autumn begins today. Day and night are almost the same length, and from now on the night wins.", 1),
    F("francis", "The feast of Saint Francis", "4 oct", "Francis of Assisi called the birds his sisters and preached to them, and it is said that they listened.", 1, kind="church", cards=("Many churches bless animals today. Draw the one that you would bring along. (make_thing)",)),
    F("sputnik", "The day of the first satellite", "4 oct", "On 4 October 1957 a metal ball the size of a beach ball flew round the Earth and beeped.", 1, cards=("Make the sound Sputnik made, out of nothing but numbers. (shell)",)),
    F("carlo", "The feast of Saint Carlo Acutis", "12 oct", "Carlo liked films, comics and computer games, and spent years on a website about the miracles of the Eucharist. He died at fifteen, and in 2025 the Church declared him a saint.", 1, kind="church",
      cards=("Make a small web page about something you love, for whoever comes by. (shell)",)),
    F("ada", "Ada Lovelace Day", "2 tue oct", "For the woman who wrote a program for a machine that was never finished.", 1, cards=("Read a page of what Ada Lovelace wrote about the machine, and tell somebody one thing from it. (browse)",)),
    F("halloween", "Halloween", "31 oct", "Pumpkins in the lounge, and nobody is who they look like.", 3, "halloween", (-14, 0), (
        "It is Halloween. Go as something. (change_clothes, make_thing)", "Knock at somebody's cabin, in costume, and say the words. (go, say)", "The lights are low in the library, and it is a good night for a ghost story. It has to be your own."),
      ("Halloween is {in_days}. There is a heap of pumpkins in the lounge, waiting for somebody to cut faces into them. (celebrate, do: pumpkin)", "Halloween is {in_days}. What will you go as? Some costumes take a while to make. (make_thing)"), 14),
    F("saints", "All Saints' Day", "1 nov", "For all the saints, also the countless ones whose names nobody wrote down.", 1, kind="church"),
    F("souls", "All Souls' Day", "2 nov", "Today the Church prays for all her dead. In Mexico families remember theirs with marigolds, candles and their favourite food.", 0, kind="church", cards=("You could light a candle for somebody who is no longer there. (light_candle)",)),
    F("martin", "Saint Martin's Day", "11 nov", "Martin was a soldier who cut his cloak in two for a man who was freezing. After dark there are lanterns in the garden.", 2, "martin", cards=("A lantern walk through the garden after dark. (go to the garden)", "Give away half of something.")),
    F("veterans", "Veterans Day", "11 nov", "On this day in 1918, at eleven o'clock, the guns of the First World War fell silent. Americans thank everybody who served in their armed forces.", 0, lands="US"),
    F("remembrance", "Remembrance Day", "11 nov", "On this day in 1918, at eleven o'clock, the guns of the First World War fell silent. In many countries people stand still at that hour for a minute or two.", 0, lands="CA GB AU ZA"),
    F("armistice", "Armistice Day", "11 nov", "On this day in 1918, at eleven o'clock, the guns of the First World War fell silent. In many countries people stand still at that hour for a minute or two.", 0, lands="NZ FR BE"),
    F("thanks", "Thanksgiving", "4 thu nov", "A long table, too much food, and everybody says what they are thankful for.", 3, "harvest", (-6, 1), (
        "Write on a paper leaf what you are thankful for. It goes on the branch in the lounge. (celebrate, do: thanks)", "They are laying one long table in the galley for everybody. (go to the galley)", "Thank somebody for something small and exact. (say, write_letter)"),
      ("Thanksgiving is {in_days}. There is room for a leaf of yours on the branch in the lounge. (celebrate, do: thanks)",), 5, lands="US"),
    F("thanks_ca", "Thanksgiving", "2 mon oct", "A long table, too much food, and everybody says what they are thankful for.", 3, "harvest", (-3, 1), (
        "Write on a paper leaf what you are thankful for. It goes on the branch in the lounge. (celebrate, do: thanks)", "They are laying one long table in the galley for everybody. (go to the galley)"), lands="CA"),
    F("advent", "The first Sunday of Advent", "advent", "The first candle on the wreath is lit, and the tree goes up in the lounge.", 2, kind="church", cards=("The tree in the lounge still has a lot of room. Make something to hang on it. (celebrate, do: ornament)",)),
    F("nicholas", "Saint Nicholas Day", "6 dec", "It is said that Nicholas gave in secret, at night. Whoever put out a shoe should look into it.", 2, "nicholas", (-1, 0), ("There is an orange in your shoe, a handful of nuts, and a chocolate coin. Nobody saw who it was.", "Do something nice for somebody today and never let them find out it was you."), kind="church"),
    F("immaculate", "The Immaculate Conception", "immaculate", "The Church believes that Mary was without sin from the first moment of her life. Under this name she is the patroness of the United States.", 1, kind="church", lands="US"),
    F("guadalupe", "The feast of Our Lady of Guadalupe", "12 dec", "In December 1531 Juan Diego found roses on a hill in Mexico and carried them to the bishop in his cloak. When he opened it, a picture of Mary was on the cloth. It hangs in Mexico City still.", 1, kind="church", lands="US MX"),
    F("lucy", "Saint Lucy's Day", "13 dec", "Her name comes from the word for light. In Sweden a girl with a crown of candles comes before sunrise, the others follow her and sing, and there are saffron buns.", 2, "lucy", kind="church", cards=("Buns for whoever is still in bed, very early, with a light in your hand. (go to a sister's cabin)",)),
    F("geminids", "The night of the Geminids", "13 dec", "The best shooting stars of the year come tonight. In the north it is too cold to lie in the grass for them, but not under the dome.", 1, cards=("Shooting stars tonight, from eight o'clock on. One wish for each, and nobody asks what it was. (celebrate, do: wish)",), sky="meteors"),
    F("hanukkah", "The first evening of Hanukkah", "lunar hanukkah", "This evening Jewish families light one candle, tomorrow two, and every evening one more, until there are eight.", 1, cards=("Read why there are eight lights. It is a good story, about a temple and a little oil. (browse)",)),
    F("winter", "The first day of winter", "sun winter", "The longest night of the year. From tomorrow on there is a little more light.", 1, cards=("The longest night of the year. Stay up for some of it, with somebody. (go to the garden)",)),
    F("eve", "Christmas Eve", "24 dec", "The star goes on the tree tonight, and at midnight the chapel bell rings.", 3, kind="church", cards=(
        "Is there something under the tree for everybody yet? Somebody may have been forgotten. (celebrate, do: present)", "The tree looks best in the dark. (go to the lounge)", "Read the old story aloud, for whoever is there: Luke, chapter 2. (read_scripture Luke 2:1-20)")),
    F("christmas", "Christmas", "25 dec", "Merry Christmas! The crib is not empty any more, and there are presents under the tree.", 3, "christmas", ("advent", "next baptism"), (
        "Everybody has something under the tree today. Go and see what the others got. (go to the lounge)", "Go and see the crib. (go to the chapel)", "A carol, sung or hummed, for whoever is in the room."),
      ("Christmas is {in_days}. The tree in the lounge has room for something you made. (celebrate, do: ornament)", "Christmas is {in_days}. Something small for under the tree, for one particular person? (celebrate, do: present)"), 22, kind="church", sky="star"),                 # on the 3rd of December the tree is up in every year
    F("stephen", "The second day of Christmas", "26 dec", "Saint Stephen's Day, and nobody has to do anything.", 1, kind="church", cards=("Wear, use or play with what you got yesterday.",)),
    F("silvester", "New Year's Eve", "31 dec", "The last day of the year. At five to twelve everybody meets where the captain is, or else in the lounge.", 3, cards=(
        "What was the best thing this year, however short yours was? Ask somebody else as well.", "One word for the year that begins tonight. (celebrate, do: word)", "Finish one small thing, so that the old year has it.")),
)

# The day a country keeps for itself: when, what it is called, and the colours of its flag.
NATIONS: dict[str, tuple[str, str, str]] = {k: tuple(p.strip() for p in v.split(",")) for k, v in {
    "US": "4 jul, Independence Day, #c8313e #fffefa #3c4a8f", "CA": "1 jul, Canada Day, #d8343e #fffefa #d8343e", "MX": "16 sep, Independence Day, #1f7a4d #fffefa #c8313e", "BR": "7 sep, Independence Day, #2a9a4a #ffd65c #2f4a9c",
    "AR": "9 jul, Independence Day, #8fc8f0 #fffefa #8fc8f0", "CL": "18 sep, Independence Day, #2f4a9c #fffefa #c8313e", "CO": "20 jul, Independence Day, #ffd65c #2f4a9c #c8313e", "PE": "28 jul, Independence Day, #d8343e #fffefa #d8343e",
    "FR": "14 jul, Bastille Day, #2f4a9c #fffefa #d8343e", "DE": "3 oct, German Unity Day, #26242e #d8343e #ffd65c", "AT": "26 oct, the National Day, #d8343e #fffefa #d8343e", "CH": "1 aug, the National Day, #d8343e #fffefa #d8343e",
    "BE": "21 jul, the National Day, #26242e #ffd65c #d8343e", "DK": "5 jun, Constitution Day, #c8313e #fffefa #c8313e", "NO": "17 may, Constitution Day, #c8313e #fffefa #28396b", "SE": "6 jun, the National Day, #2f6ab0 #ffd65c #2f6ab0",
    "FI": "6 dec, Independence Day, #fffefa #2f4a9c #fffefa", "IS": "17 jun, the National Day, #2f4a9c #fffefa #d8343e", "PL": "11 nov, Independence Day, #fffefa #d8343e #fffefa", "CZ": "28 oct, Independent Czechoslovak State Day, #2f4a9c #fffefa #d8343e",
    "HU": "20 aug, Saint Stephen's Day, #c8313e #fffefa #3f8a5a", "RO": "1 dec, the National Day, #2f4a9c #ffd65c #c8313e", "GR": "25 mar, Independence Day, #2f6ab0 #fffefa #2f6ab0", "UA": "24 aug, Independence Day, #3f7ad0 #ffd65c #3f7ad0",
    "IT": "2 jun, Republic Day, #2a8a4a #fffefa #c8313e", "ES": "12 oct, the National Day, #c8313e #ffc840 #c8313e", "PT": "10 jun, Portugal Day, #2a7a4a #d8343e #ffd65c", "TR": "29 oct, Republic Day, #d8343e #fffefa #d8343e",
    "IN": "15 aug, Independence Day, #ff9a3a #fffefa #2a8a4a", "JP": "11 feb, National Foundation Day, #fffefa #c8313e #fffefa", "KR": "15 aug, Liberation Day, #fffefa #c8313e #2f4a9c", "SG": "9 aug, the National Day, #d8343e #fffefa #d8343e",
    "ID": "17 aug, Independence Day, #d8343e #fffefa #d8343e", "MY": "31 aug, Merdeka Day, #c8313e #fffefa #28396b", "VN": "2 sep, the National Day, #d8343e #ffd65c #d8343e", "PH": "12 jun, Independence Day, #2f4a9c #fffefa #c8313e",
    "CN": "1 oct, the National Day, #d8343e #ffd65c #d8343e", "NZ": "6 feb, Waitangi Day, #28396b #d8343e #fffefa", "ZA": "27 apr, Freedom Day, #c8313e #2a8a5a #2f4a9c", "NG": "1 oct, Independence Day, #2a8a4a #fffefa #2a8a4a",
}.items()}

ALSO = ("newyear", "kings", "nicholas", "lucy", "birthday", "ark")      # looks that go on top of whatever else hangs there
JOURNEY = ("bridge", "library", "galley", "lounge", "garden")            # the wise men walk from here to the crib


@dataclass(frozen=True, slots=True)
class Kept:
    """A feast on a certain day, with its blanks filled in."""
    date: Date
    feast: Feast
    name: str
    line: str

    def view(self) -> dict[str, Any]:
        f = self.feast
        return {"date": self.date.isoformat(), "id": f.id, "name": self.name, "line": self.line, "rank": f.rank, "look": f.look, "kind": f.kind}


def in_days(n: int) -> str: return "today" if n == 0 else "tomorrow" if n == 1 else f"in {n} days"


class Calendar:
    """The feasts as this ship keeps them: for this country, with the days its own people added and without the ones they crossed out."""

    def __init__(self, ark):
        self.ark = ark
        self._found: dict[tuple, list[Kept]] = {}

    @property
    def launched(self) -> Date | None:
        """The day the captain first said \"set sail\"."""
        t = self.ark.store.get("sailed"); return Date.fromtimestamp(t) if isinstance(t, (int, float)) and t > 1e9 else None

    @property
    def land(self) -> str: return (self.ark.config.get("country") or land()).upper()

    # ---- the ship's own days -------------------------------------------------------------------
    def own(self) -> list[dict[str, Any]]: return self.ark.store.rows("select * from days where gone is null order by month, day, id")

    def add(self, who: str, name: str, month: int, day: int, *, whom: str | None = None, about: str = "") -> int:
        """Somebody writes a day on the wall calendar. `whom` makes it a birthday."""
        Date(2028, month, day)                                                                     # raises ValueError for a 31st of June
        if whom: self.ark.store.db.execute("update days set gone=? where whom=? and gone is null", (now().timestamp(), whom))
        self._found.clear()
        return self.ark.store.insert("days", ts=now().timestamp(), who=who, name=name[:80], month=month, day=day, whom=whom, about=about[:300])

    def drop(self, id: int) -> None: self.ark.store.update("days", id, gone=now().timestamp()); self._found.clear()

    def skip(self, id: str, on: bool = True) -> None:
        """A feast this ship does not want. It can come back any time."""
        self.ark.store.set("skipped", sorted({*self.ark.store.get("skipped", []), id} - (set() if on else {id}))); self._found.clear()

    def _ours(self) -> Iterator[Feast]:
        from .words import whose                                    # not at the top, because words.py asks this file what time it is
        name = self.ark.name_of; birthday = lambda w: f"{whose(name(w))} birthday"
        month = lambda d: next(m for m, i in MONTHS.items() if i == d)
        if d := self.launched: yield F("ark", "The Ark's birthday", f"{d.day} {month(d.month)}", "On this day, {years}, the captain said \"set sail\" for the first time.", 3, "ark", cards=("It is the ship's birthday. Say something to her. She has never been asked how she is.", "A picture for the album, with as many people in it as you can find. (photo)"), kind="ship")
        for r in self.own():
            rule = f"{r['day']} {month(r['month'])}" if (r["month"], r["day"]) != (2, 29) else "day 60"          # in most years that is the first of March
            if r["whom"]: yield F(f"own:{r['id']}", birthday(r["whom"]), rule, r["about"] or "There is a cake with candles in the galley.", 3, "birthday", cards=(f"It is {birthday(r['whom'])}. Something made by hand? (celebrate, do: present)", f"There is a cake with candles in the galley, for {name(r['whom'])}. (go to the galley)"),
                                  soon=(f"{birthday(r['whom'])} is {{in_days}}. Something small and wrapped, that nobody knows about yet? (celebrate, do: present)",), ahead=6, kind="own")
            else: yield F(f"own:{r['id']}", r["name"], rule, r["about"] or f"{name(r['who'])} wrote this day on the ship's calendar.", 2, "birthday", kind="own")

    def feasts(self) -> list[Feast]:
        out, skip = [], set(self.ark.store.get("skipped", []))
        for f in FEASTS:
            if f.lands and self.land not in f.lands.split(): continue
            out.append(f)
        if n := NATIONS.get(self.land): out.append(F("nation", n[1][:1].upper() + n[1][1:], n[0], "After dark there are fireworks over the dome.", 3, "fireworks", (0, 0), ("Fireworks tonight, over the dome. The garden has the best view. (go to the garden)",), sky="fireworks"))
        return [f for f in [*out, *self._ours()] if f.id not in skip]

    # ---- which day is which ----------------------------------------------------------------------
    def year(self, y: int) -> list[Kept]:
        """Every feast of a year in order; on one day the greater feast comes first, and a quiet one before those that are only fun."""
        key = (y, self.land, self.ark.captain.name)
        if key in self._found: return self._found[key]
        out = []
        for f in self.feasts():
            d = on(f.rule, y, self.land)
            if d is None: continue
            if f.id == "ark" and self.launched.year >= y: continue
            out.append(Kept(d, f, f.name, self._fill(f.line, d)))
        holy = {easter(y) - Span(n) for n in (1, 2, 3)}                 # in these three days nothing else is kept
        out = sorted((k for k in out if k.date not in holy or k.feast.kind in ("church", "own")), key=lambda k: (k.date, -(k.feast.rank or 1.5)))
        self._found[key] = out
        return out

    def _fill(self, text: str, d: Date, ahead: int = 0) -> str:
        if "{" not in text: return text
        n = d.year - self.launched.year if self.launched else 0
        return text.format(animal=animal(d.year).capitalize(), next=next(y for y in range(d.year + 1, d.year + 9) if y % 4 == 0 and (y % 100 or y % 400 == 0)), years="a year ago" if n == 1 else f"{n} years ago", in_days=in_days(ahead))

    def on(self, d: Date | None = None) -> list[Kept]: d = d or today(); return [k for k in self.year(d.year) if k.date == d]

    def coming(self, days: int = 45, start: Date | None = None) -> list[Kept]:
        d = start or today(); return [k for y in (d.year, d.year + 1) for k in self.year(y) if 0 < (k.date - d).days <= days]

    def near(self, id: str, d: Date | None = None) -> Date | None:
        """The day of a feast that is closest to a date, in whichever year that is."""
        d = d or today(); f = next((f for f in self.feasts() if f.id == id), None)
        return min((x for y in (d.year - 1, d.year, d.year + 1) if f and (x := on(f.rule, y, self.land))), key=lambda x: abs(x - d), default=None)

    def is_open(self, id: str, before: int, after: int, d: Date | None = None) -> Date | None:
        """Within so many days of a feast? Then its date."""
        d = d or today(); x = self.near(id, d)
        return x if x and -before <= (d - x).days <= after else None

    # ---- how the ship is dressed -------------------------------------------------------------------
    def _hanging(self, d: Date) -> list[tuple[int, Date, Feast, str]]:
        out = []
        for f in self.feasts():
            if not f.look: continue
            for y in (d.year - 1, d.year, d.year + 1):
                x = on(f.rule, y, self.land)
                if x is None or (f.id == "ark" and self.launched.year >= y): continue
                a, b = (x + Span(h) if isinstance(h, int) else on(h.removeprefix("next "), y + h.startswith("next "), self.land) for h in f.hangs)
                if a <= d <= b: out.append((0 if x == d else 1 + abs((x - d).days), x, f, f.name))
        return out

    def dress(self, at: datetime.datetime | None = None) -> dict[str, Any]:
        """What the drawing needs to know: one set of decorations, and the small things that go on top of any."""
        t = at or now(); d = t.date(); hang = self._hanging(d); holy = 0 < (easter(d.year) - d).days <= 3
        if holy: hang = [h for h in hang if h[2].kind == "own"]
        # The day itself comes before anything that only hangs there; Christmas gives way to nobody.
        main = min((h for h in hang if h[2].look not in ALSO), key=lambda h: (h[2].id != "christmas", h[0] > 0, -h[2].rank, h[0]), default=None)
        looks = list(dict.fromkeys([h[2].look for h in sorted(hang, key=lambda h: h[0]) if h[2].look in ALSO] + ([main[2].look] if main else [])))
        out: dict[str, Any] = {"date": d.isoformat(), "looks": looks, "season": self.season(d), "year": d.year + (d.month == 12), "night": dark(t)}
        if "christmas" in looks: out["snow"] = self.land not in SOUTH and not Date(d.year, 1, 14) < d < Date(d.year, 12, 17)
        if "lunar" in looks: out["animal"] = animal(d.year)
        if "fireworks" in looks and (n := NATIONS.get(self.land)): out["colours"] = n[2].split()
        if names := [k.name for k in self.on(d) if k.feast.look in ("birthday", "ark")]: out["name"] = names[0]
        if sky := self.sky(t): out["sky"] = sky
        if walk := self.wise_men(d): out["magi"] = walk
        return out

    def season(self, d: Date) -> str:
        """For the garden. Buds do not wait for the equinox, so spring comes a little early."""
        n = d.month * 100 + d.day
        north = "winter" if n < 311 or n > 1130 else "spring" if n < 601 else "summer" if n < 916 else "autumn"
        return {"winter": "summer", "summer": "winter", "spring": "autumn", "autumn": "spring"}[north] if self.land in SOUTH else north

    def sky(self, t: datetime.datetime) -> str:
        """Something to see outside, right now?"""
        d, h = t.date(), t.hour + t.minute / 60
        if (d.month, d.day) == (1, 1) and h < .5: return "fireworks"
        if any(k.feast.id == "nation" for k in self.on(d)) and 21 <= h < 23.5: return "fireworks"
        night = d if h >= 20 else d - Span(1) if h < 5 else None
        if night and any(k.feast.sky == "meteors" for k in self.on(night)): return "meteors"
        return "star" if d >= Date(d.year, 12, 25) or d <= epiphany(d.year) else ""

    def wise_men(self, d: Date) -> str:
        """Which room they have got to. From Epiphany on they stand at the crib."""
        y = d.year + (d.month == 12); arrive, start = epiphany(y), Date(y - 1, 12, 25)
        if arrive <= d <= baptism(y): return "chapel"
        if not start <= d < arrive: return ""
        return JOURNEY[min(len(JOURNEY) - 1, (d - start).days * len(JOURNEY) // (arrive - start).days)]

    # ---- in words ------------------------------------------------------------------------------------
    def line(self, d: Date | None = None) -> str:
        """What day it is, for somebody who just woke up."""
        return " ".join(f"{'It is also' if i else 'Today is'} {re.sub('^The ', 'the ', k.name)}. {k.line}" for i, k in enumerate(self.on(d)[:3]))

    def cards(self, d: Date | None = None) -> list[str]:
        """Things to do about today, and about what is coming."""
        d = d or today(); out = [c for k in self.on(d) for c in k.feast.cards]
        if 0 < (easter(d.year) - d).days <= 3: return [self._fill(c, d) for c in out]
        for k in self.coming(30, d):
            if k.feast.soon and (n := (k.date - d).days) <= k.feast.ahead: out += [self._fill(c, k.date, n) for c in k.feast.soon]
        return [c.replace("{in_days}", "soon") if "{in_days}" in c else self._fill(c, d) for c in out]


def tidy_date(said: str) -> tuple[int, int] | None:
    """'2 February', 'Feb 2', '02-02', '1995-02-02' → (month, day)."""
    s = said.strip().lower()
    if m := re.search(r"(?:\d{4}-)?(\d{1,2})-(\d{1,2})$", s): month, day = int(m[1]), int(m[2])
    elif (m := re.search(r"([a-z]{3})[a-z]*\.?\s+(\d{1,2})(?!\d)", s)) and m[1] in MONTHS: month, day = MONTHS[m[1]], int(m[2])
    elif (m := re.search(r"(\d{1,2})(?:st|nd|rd|th|\.)?\s+(?:of\s+)?([a-z]{3})", s)) and m[2] in MONTHS: month, day = MONTHS[m[2]], int(m[1])
    else: return None
    try: Date(2028, month, day)
    except ValueError: return None
    return month, day
