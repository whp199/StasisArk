"""What day is it in the Church's year, and what does a chapel look like on it?

The chapel aboard is a real one, so its calendar has to hold up when somebody goes and checks.
It is the General Roman Calendar as it stands at the end of 2026, the way most of the United
States keep it: three holy days wait for a Sunday, and Our Lady of Guadalupe has a feast. The four
switches below can say it differently. The days that move are counted from Easter and from Christmas,
as the Universal Norms on the Liturgical Year say.

It is a little simpler than a sacristan would have it. A saint's day never takes the title from
the day: a feast lends it a colour and a page, a memorial neither. And only three days change
with the hour, Christmas Eve, Holy Thursday and Holy Saturday; the others run from midnight to
midnight. But what it calls kept is kept: when a saint's day falls on a Sunday or on a greater
day, the Church leaves it out that year, and so does the chapel.

The reckoning of Easter, the bounds of Advent and the mysteries of the day are StasisKit's
(stasiskit/scenes/cathedral/rosary.py and stasiskit/util.py, AGPL-3.0-or-later).
"""

from __future__ import annotations

import datetime
import functools
from dataclasses import dataclass, replace
from types import SimpleNamespace

EPIPHANY_ON_SUNDAY = True               # the Sunday from 2 to 8 January. Otherwise 6 January
ASCENSION_ON_SUNDAY = True              # the seventh Sunday of Easter. Otherwise the Thursday before it
CORPUS_CHRISTI_ON_SUNDAY = True         # the second Sunday after Pentecost. Otherwise the Thursday before it
GUADALUPE_IS_A_FEAST = True             # 12 December, all over the Americas. Otherwise a memorial one is free to keep, and the altar stays violet
EVENING, STRIPPED, VIGIL = 18, 21, 20   # the hours that change something: Christmas Eve and the Last Supper, the bare altar, the Easter Vigil


@dataclass(frozen=True, slots=True)
class Day:
    date: datetime.date
    season: str                     # "advent" | "christmas" | "ordinary" | "lent" | "triduum" | "easter"
    title: str                      # "Wednesday of the fourth week of Advent", "Third Sunday of Advent, called Gaudete"
    colour: str                     # "violet" | "rose" | "white" | "red" | "green"
    feasts: tuple[str, ...]         # what else is kept today, each a short true phrase. Not what gives way to the day
    wreath: int                     # candles lit on the Advent wreath (1 to 4), 0 outside Advent
    crib: str                       # "" | "empty" | "child"
    paschal: bool                   # the Paschal candle stands by the altar, from the Easter Vigil to Pentecost
    bare: bool                      # altar stripped, tabernacle open, sanctuary lamp out
    veiled: bool                    # cross and images veiled, from the fifth Sunday of Lent to the Easter Vigil
    bells: bool                     # may the bell ring?
    antiphon: tuple[str, str, str] | None      # 17 to 23 December, the great O antiphon of the day: (title, Latin, English)
    mysteries: str                  # of the rosary today: "Joyful" | "Sorrowful" | "Glorious" | "Luminous"
    page: str                       # where the Bible on the stand lies open. The ship's own choice, not the reading of the Mass
    line: str                       # what there is to see in the chapel today


# ---- the days with a date of their own ------------------------------------------------------

# How much a day weighs. The smaller number names the day. They are, roughly, the rows of the Church's own table of days.
# Mary, Mother of the Church, goes before the other memorials. What is only kept elsewhere is in nobody's way.
TOP, SOLEMN, LORD, SUNDAY, FEAST, MOTHER, WEEKDAY, MEMORIAL, ELSEWHERE = 1, 3, 5, 6, 7, 8, 9, 10, 99

DAYS: dict[tuple[int, int], tuple[int, str, str, str]] = {      # (month, day): weight, colour, what it is, where the book lies open
    (1, 1): (SOLEMN, "white", "New Year's Day, the day of Mary, Mother of God", "Numbers 6:22-27"),
    (1, 25): (FEAST, "white", "The Conversion of Saint Paul on the road to Damascus", "Acts 9:1-19"),
    (2, 2): (LORD, "white", "Candlemas, when Mary and Joseph bring Jesus to the Temple", "Luke 2:22-40"),
    (2, 22): (FEAST, "white", "The Chair of Saint Peter, a sign of the pope's office to teach", "Matthew 16:13-19"),
    (3, 19): (SOLEMN, "white", "The day of Saint Joseph, the husband of Mary", "Matthew 1:18-25"),
    (3, 25): (SOLEMN, "white", "The Annunciation, when the angel Gabriel comes to Mary", "Luke 1:26-38"),
    (4, 25): (FEAST, "red", "Saint Mark, whose gospel is the shortest of the four", "Mark 16:15-20"),
    (5, 3): (FEAST, "red", "Saints Philip and James, apostles", "John 14:6-14"),
    (5, 14): (FEAST, "red", "Saint Matthias, the apostle chosen by lot to take the place of Judas", "Acts 1:15-26"),
    (5, 31): (FEAST, "white", "The Visitation, when Mary goes to see her cousin Elizabeth", "Luke 1:39-56"),
    (6, 24): (SOLEMN, "white", "The Birth of Saint John the Baptist", "Luke 1:57-66"),
    (6, 29): (SOLEMN, "red", "The day of Saints Peter and Paul, apostles", "Acts 12:1-17"),
    (7, 3): (FEAST, "red", "Saint Thomas, the apostle who wanted to see for himself", "John 20:24-29"),
    (7, 22): (FEAST, "white", "Saint Mary Magdalene, the first to see the risen Lord", "John 20:11-18"),
    (7, 25): (FEAST, "red", "Saint James, the apostle to whose shrine in Compostela pilgrims still walk", "Matthew 20:20-28"),
    (8, 6): (LORD, "white", "The Transfiguration, when the face of Jesus shines like the sun", "Matthew 17:1-9"),
    (8, 10): (FEAST, "red", "Saint Lawrence, the deacon who called the poor the treasures of the Church", "2 Corinthians 9:6-10"),
    (8, 15): (SOLEMN, "white", "The Assumption, when Mary is taken up into heaven", "Luke 1:46-55"),
    (8, 24): (FEAST, "red", "Saint Bartholomew, one of the twelve apostles", "John 1:45-51"),
    (9, 8): (FEAST, "white", "The Birthday of the Virgin Mary", "Proverbs 8:22-31"),
    (9, 14): (LORD, "red", "The Exaltation of the Holy Cross", "Philippians 2:5-11"),
    (9, 21): (FEAST, "red", "Saint Matthew, the tax collector who became an apostle", "Matthew 9:9-13"),
    (9, 29): (FEAST, "white", "Saints Michael, Gabriel and Raphael, the archangels", "Tobit 12:6-15"),
    (10, 18): (FEAST, "red", "Saint Luke the evangelist, patron of doctors and painters", "Luke 10:1-9"),
    (10, 28): (FEAST, "red", "Saints Simon and Jude, apostles, Jude being the patron of hopeless cases", "Luke 6:12-16"),
    (11, 1): (SOLEMN, "white", "All Saints' Day, for everyone in heaven, known and unknown", "Matthew 5:1-12"),
    (11, 2): (SOLEMN, "violet", "All Souls' Day, when the Church prays for the dead", "Wisdom 3:1-9"),
    (11, 9): (LORD, "white", "The Dedication of the Lateran Basilica, the cathedral of Rome", "1 Kings 8:22-30"),
    (11, 30): (FEAST, "red", "Saint Andrew, the fisherman who brought his brother Peter to Jesus", "Matthew 4:18-22"),
    (12, 8): (SOLEMN, "white", "The Immaculate Conception of Mary, free of sin from her first moment", "Genesis 3:9-15"),
    (12, 12): (FEAST, "white", "Our Lady of Guadalupe, patron of the Americas", "Revelation 12:1-6"),      # but see GUADALUPE_IS_A_FEAST
    (12, 26): (FEAST, "red", "Saint Stephen, the first martyr", "Acts 6:8-15"),
    (12, 27): (FEAST, "white", "Saint John, apostle and evangelist", "1 John 1:1-10"),
    (12, 28): (FEAST, "red", "The Holy Innocents, the children of Bethlehem killed by Herod", "Matthew 2:13-18"),
}

SAINTS: dict[tuple[int, int], str] = {      # memorials, by no means all: worth knowing about, and the day goes on around them
    (1, 2): "Saints Basil and Gregory, friends since they were students",
    (1, 24): "Saint Francis de Sales, patron of writers",
    (1, 28): "Saint Thomas Aquinas, patron of students and schools",
    (1, 31): "Saint John Bosco, who gave the street children of Turin a home and a school",
    (2, 3): "Saint Blaise, on whose day throats are blessed with two crossed candles",
    (2, 8): "Saint Josephine Bakhita, who was sold as a slave and won her freedom",
    (2, 10): "Saint Scholastica, the sister of Saint Benedict",
    (2, 11): "Our Lady of Lourdes, and the World Day of the Sick",
    (2, 14): "Saints Cyril and Methodius, brothers who gave the Slavs an alphabet",
    (3, 17): "Saint Patrick, the apostle of Ireland",
    (4, 4): "Saint Isidore of Seville, who wrote an encyclopedia and is often called the patron of the internet",      # often, never officially
    (4, 21): "Saint Anselm, who spoke of faith seeking understanding",
    (4, 29): "Saint Catherine of Siena, whose letters helped to bring the pope back to Rome",
    (5, 1): "Saint Joseph the Worker, patron of everybody who works",
    (5, 13): "Our Lady of Fatima, whom three shepherd children in Portugal told of in 1917",
    (5, 25): "Saint Bede, who wrote the history of the English and reckoned the dates of Easter",
    (5, 26): "Saint Philip Neri, the cheerful priest of Rome",
    (6, 13): "Saint Anthony of Padua, whom people ask for help with lost things",
    (7, 11): "Saint Benedict, whose rule monks still live by",
    (7, 26): "Saints Joachim and Anne, by tradition the grandparents of Jesus",
    (7, 29): "Saints Martha, Mary and Lazarus, who had Jesus as their guest",
    (7, 31): "Saint Ignatius of Loyola, the soldier who founded the Jesuits",
    (8, 4): "Saint John Vianney, patron of parish priests",
    (8, 8): "Saint Dominic, founder of the Dominicans and patron of astronomers",
    (8, 9): "Saint Teresa Benedicta of the Cross, the philosopher Edith Stein, killed at Auschwitz",
    (8, 11): "Saint Clare, one of the first to follow Saint Francis, and patron of television",
    (8, 14): "Saint Maximilian Kolbe, who gave his life for another man at Auschwitz",
    (8, 27): "Saint Monica, who prayed for her son Augustine for many years",
    (8, 28): "Saint Augustine, who wrote that our heart is restless until it rests in God",
    (9, 5): "Saint Teresa of Calcutta, who cared for the poorest of the poor",
    (9, 15): "Our Lady of Sorrows, who stood by the cross",
    (9, 17): "Saint Hildegard of Bingen, who wrote music, visions and books about healing plants",
    (9, 23): "Saint Pio of Pietrelcina, better known as Padre Pio",
    (9, 30): "Saint Jerome, who put the Bible into Latin, patron of translators",
    (10, 1): "Saint Thérèse of Lisieux, whose little way was to do small things with love",
    (10, 2): "The Guardian Angels, who watch over people",
    (10, 4): "Saint Francis of Assisi, who called the sun his brother and the moon his sister",
    (10, 5): "Saint Faustina, who asked for the picture of the Divine Mercy to be painted",
    (10, 7): "Our Lady of the Rosary",
    (10, 9): "Saint John Henry Newman, who wrote the hymn Lead, Kindly Light",
    (10, 12): "Saint Carlo Acutis, a teenager who used his gift for computers to tell people about the Eucharist",      # a saint since 7 September 2025. Kept in Assisi, in Milan and wherever people ask for it
    (10, 15): "Saint Teresa of Avila, who wrote of the soul as a castle with many rooms",
    (10, 22): "Saint John Paul II, the pope from Poland",
    (11, 11): "Saint Martin of Tours, who cut his cloak in two for a beggar",
    (11, 15): "Saint Albert the Great, patron of scientists",
    (11, 22): "Saint Cecilia, patron of musicians",
    (12, 3): "Saint Francis Xavier, who sailed to India and Japan",
    (12, 6): "Saint Nicholas, the bishop remembered for giving in secret",
    (12, 7): "Saint Ambrose, the bishop who baptised Saint Augustine",
    (12, 10): "Our Lady of Loreto, patron of everybody who flies",
    (12, 13): "Saint Lucy, whose name comes from the word for light",
    (12, 14): "Saint John of the Cross, the poet of the dark night of the soul",
}

# The seven antiphons before Christmas, Latin as in the Roman Breviary, English as near to it as it will go.
# Read backwards, their first letters say ERO CRAS: tomorrow I will be there.
ANTIPHONS: dict[int, tuple[str, str, str]] = {      # day of December
    17: ("O Sapientia", "O Sapientia, quae ex ore Altissimi prodiisti, attingens a fine usque ad finem, fortiter suaviterque disponens omnia: veni ad docendum nos viam prudentiae.",
         "O Wisdom, who came forth from the mouth of the Most High, reaching from end to end and ordering all things with strength and gentleness: come and teach us the way of prudence."),
    18: ("O Adonai", "O Adonai, et Dux domus Israel, qui Moysi in igne flammae rubi apparuisti, et ei in Sina legem dedisti: veni ad redimendum nos in brachio extento.",
         "O Adonai, and leader of the house of Israel, who appeared to Moses in the flaming fire of the bush, and on Sinai gave him the law: come to redeem us with a stretched out arm."),
    19: ("O Radix Jesse", "O Radix Jesse, qui stas in signum populorum, super quem continebunt reges os suum, quem gentes deprecabuntur: veni ad liberandum nos, jam noli tardare.",
         "O Root of Jesse, standing as a sign for the peoples, before whom kings will shut their mouths and to whom the nations will pray: come and set us free, and delay no longer."),
    20: ("O Clavis David", "O Clavis David, et sceptrum domus Israel; qui aperis, et nemo claudit; claudis, et nemo aperit: veni, et educ vinctum de domo carceris, sedentem in tenebris, et umbra mortis.",
         "O Key of David, and sceptre of the house of Israel, you open and no one shuts, you shut and no one opens: come, and lead out of the prison house the captive who sits in darkness and in the shadow of death."),
    21: ("O Oriens", "O Oriens, splendor lucis aeternae, et sol justitiae: veni, et illumina sedentes in tenebris, et umbra mortis.",
         "O Rising Sun, splendour of eternal light and sun of justice: come, and give light to those who sit in darkness and in the shadow of death."),
    22: ("O Rex Gentium", "O Rex Gentium, et desideratus earum, lapisque angularis, qui facis utraque unum: veni, et salva hominem, quem de limo formasti.",
         "O King of the nations, the one they long for, the cornerstone that makes both one: come, and save man, whom you formed from clay."),
    23: ("O Emmanuel", "O Emmanuel, Rex et legifer noster, exspectatio gentium, et Salvator earum: veni ad salvandum nos, Domine, Deus noster.",
         "O Emmanuel, our King and lawgiver, the one the nations wait for, and their Saviour: come and save us, Lord our God."),
}

BY_WEEKDAY = ("Joyful", "Sorrowful", "Glorious", "Luminous", "Sorrowful", "Joyful", "Glorious")      # Monday first


# ---- the book on the stand ---------------------------------------------------------------------

def _pages(text: str) -> tuple[str, ...]: return tuple(p.strip() for p in text.replace("\n", "|").split("|") if p.strip())


# One page a day, in the order of the days. The numbers are those of most English Bibles, where the title of
# a psalm is not a verse; scripture.look_up knows how the book aboard counts. No passage stands in two of
# these lists, so the page is never the same two days running.
ADVENT = _pages("""Isaiah 2:1-5 | Psalm 25:1-10 | Isaiah 11:1-10 | Isaiah 25:1-9 | Baruch 5:1-9 | Isaiah 35:1-10 | James 5:7-11
    Isaiah 40:1-11 | Mark 1:1-8 | Isaiah 40:25-31 | Luke 3:1-6 | Psalm 72:1-14 | Isaiah 41:13-20 | Matthew 3:1-12
    Philippians 4:4-9 | Zephaniah 3:14-20 | Isaiah 61:1-11 | Romans 15:4-13 | 1 Thessalonians 5:16-24 | Isaiah 62:1-5""")      # from the first Sunday
LAST_DAYS = _pages("Matthew 1:1-17 | Matthew 1:18-25 | Luke 1:5-25 | Luke 1:26-38 | Luke 1:39-45 | Luke 1:46-56 | Luke 1:57-66 | Luke 1:67-79")      # 17 to 24 December
CHRISTMAS = _pages("""Luke 2:1-20 | Acts 6:8-15 | 1 John 1:1-10 | Matthew 2:13-18 | Luke 2:22-35 | Luke 2:36-40 | John 1:1-18
    Numbers 6:22-27 | Isaiah 9:2-7 | Colossians 1:12-20 | 1 John 4:7-16 | Isaiah 60:1-6 | Hebrews 1:1-6 | Psalm 98:1-9
    Ephesians 1:3-14 | John 1:29-34 | Titus 2:11-15 | Luke 4:14-22 | Psalm 96:1-13""")      # from Christmas Day
LENT = _pages("""Joel 2:12-18 | Deuteronomy 30:15-20 | Isaiah 58:1-12 | Luke 5:27-32
    Matthew 4:1-11 | Psalm 51:1-12 | Matthew 6:5-15 | Jonah 3:1-10 | Matthew 7:7-12 | Ezekiel 36:24-28 | Matthew 5:43-48
    Luke 9:28-36 | Psalm 130:1-8 | Isaiah 42:1-9 | Genesis 12:1-9 | Exodus 3:1-15 | Micah 6:1-8 | Micah 7:14-20
    John 4:5-26 | Exodus 17:1-7 | Matthew 18:21-35 | Exodus 20:1-17 | Jeremiah 31:31-37 | Mark 12:28-34 | Luke 18:9-14
    Luke 15:11-32 | Isaiah 49:8-15 | John 5:1-9 | John 9:1-12 | Romans 5:1-11 | 2 Corinthians 5:17-21 | Luke 15:1-10
    John 11:32-44 | John 8:1-11 | Isaiah 43:16-21 | Ezekiel 37:1-14 | Philippians 3:7-14 | Isaiah 53:1-12 | Hebrews 4:12-16
    Matthew 21:1-11 | John 12:1-8 | John 13:21-30 | Matthew 26:14-25 | John 13:1-15 | John 19:17-30 | Matthew 27:57-66""")      # from Ash Wednesday
EASTER = _pages("""John 20:1-10 | Matthew 28:8-15 | John 20:11-18 | Luke 24:13-35 | Luke 24:36-49 | John 21:1-14 | Mark 16:9-15
    John 20:19-31 | Acts 2:42-47 | John 3:16-21 | Acts 4:32-37 | 1 Peter 1:3-9 | John 6:1-15 | John 6:16-21
    John 21:15-19 | Acts 3:1-10 | Romans 6:3-11 | John 6:35-40 | Acts 8:26-40 | 1 Corinthians 15:1-11 | Psalm 100:1-5
    John 10:11-18 | Acts 10:34-43 | 1 Corinthians 15:12-20 | Colossians 3:12-17 | Acts 9:36-42 | Revelation 1:9-18 | Psalm 118:14-29
    John 14:1-14 | Acts 16:25-34 | John 14:15-27 | John 15:1-11 | Revelation 5:6-14 | John 15:12-17 | Acts 17:22-31
    Ephesians 4:1-7 | Revelation 7:9-17 | 1 Corinthians 15:51-58 | Revelation 21:1-7 | John 16:16-22 | Romans 8:31-39 | Revelation 22:1-5
    John 17:20-26 | Galatians 5:22-26 | 1 Corinthians 12:4-13 | Romans 8:22-27 | John 16:5-15 | Numbers 11:24-29 | John 21:20-25
    Acts 2:1-11""")      # from Easter Sunday to Pentecost
ORDINARY = _pages("""Genesis 1:1-19 | Psalm 8:1-9 | Matthew 6:25-34 | 1 Corinthians 13:1-13 | Mark 2:1-12 | Ecclesiastes 3:1-11 | Psalm 23:1-6
    Genesis 8:6-12 | Luke 10:25-37 | Psalm 139:1-12 | 1 Kings 19:4-12 | Romans 12:9-18 | Matthew 13:1-9 | Psalm 107:23-32
    Wisdom 7:21-30 | John 2:1-11 | Psalm 121:1-8 | Genesis 9:8-17 | Philippians 2:1-11 | Luke 19:1-10 | Job 38:1-11
    Matthew 13:44-52 | Psalm 104:19-31 | Ruth 1:8-18 | Luke 11:5-13 | Isaiah 55:6-13 | Psalm 91:1-16 | Mark 5:35-43
    Genesis 15:1-6 | Ephesians 3:14-21 | Matthew 14:22-33 | Psalm 148:1-14 | Sirach 6:5-17 | Luke 10:38-42 | Isaiah 6:1-8
    Psalm 84:1-12 | 1 Samuel 3:1-10 | Luke 17:11-19 | Proverbs 3:13-20 | Psalm 19:1-6 | Mark 4:26-34 | Hebrews 11:1-10
    Genesis 28:10-17 | Luke 6:27-38 | Psalm 103:1-14 | Job 38:31-41 | Matthew 8:23-27 | 1 Corinthians 12:12-26 | Psalm 46:1-11
    Luke 14:7-14 | Daniel 3:57-73 | James 3:13-18 | Psalm 90:1-12 | Mark 10:46-52 | 1 Kings 3:5-13 | Psalm 145:8-21
    Matthew 20:1-16 | Isaiah 12:1-6 | Psalm 63:1-8 | 1 Kings 17:7-16 | Luke 5:1-11 | Psalm 27:1-14 | 2 Corinthians 4:6-18
    John 1:35-42 | Psalm 24:1-10 | Jeremiah 29:10-14 | Luke 7:11-17 | Psalm 122:1-9 | Sirach 43:1-12 | 1 John 3:18-24 | Psalm 150:1-6""")      # round and round


# ---- the days that move ----------------------------------------------------------------------------

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_ONES = tuple("first second third fourth fifth sixth seventh eighth ninth".split())
ORDER = (*_ONES, *"tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split(),
         *(f"twenty-{o}" for o in _ONES), "thirtieth", *(f"thirty-{o}" for o in _ONES))


def _days(n: int) -> datetime.timedelta: return datetime.timedelta(days=n)
def _sunday(d: datetime.date) -> datetime.date: return d + _days(6 - d.weekday())      # that day, or the next one that is a Sunday


def easter(year: int) -> datetime.date:
    """Easter Sunday: the Sunday after the first full moon of spring, by the Church's moon and not the sky's."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    m = (32 + 2 * e + 2 * i - h - k) % 7
    month, day = divmod(h + m - 7 * ((a + 11 * h + 22 * m) // 451) + 114, 31)
    return datetime.date(year, month, day + 1)


def advent(year: int) -> datetime.date:
    """The First Sunday of Advent, so that the fourth is the last Sunday before Christmas Day."""
    return _sunday(datetime.date(year, 12, 18)) - _days(21)


@functools.lru_cache(maxsize=16)
def _year(y: int, epiphany_on_sunday: bool, ascension_on_sunday: bool, corpus_on_sunday: bool, guadalupe_is_a_feast: bool) -> SimpleNamespace:
    """One calendar year: where the days that move fall in it, and what is kept on which date."""
    def at(month: int, day: int) -> datetime.date: return datetime.date(y, month, day)
    e, first, palm = easter(y), advent(y), easter(y) - _days(7)
    epiphany = _sunday(at(1, 2)) if epiphany_on_sunday else at(1, 6)
    baptism = epiphany + _days(1) if epiphany.day > 6 else _sunday(at(1, 7))      # the Sunday after 6 January, unless Epiphany has taken it
    family = at(12, 30) if at(12, 25).weekday() == 6 else _sunday(at(12, 26))
    ascension, corpus, heart = e + _days(42 if ascension_on_sunday else 39), e + _days(63 if corpus_on_sunday else 60), e + _days(68)

    def kept_on(month: int, day: int) -> datetime.date:
        """A solemnity gives way to Holy Week, to Easter Week and to the Sundays of Advent and Lent, and is kept on the nearest day that has room."""
        d = at(month, day)
        if (month, day) == (3, 19) and d >= palm: return palm - _days(1)
        if (month, day) == (3, 25) and palm <= d <= e + _days(7): return e + _days(8)
        if (month, day) == (6, 24) and d == heart: return d - _days(1)      # as Rome decided for 2022
        return d + _days(1) if (month, day) in ((3, 19), (3, 25), (12, 8)) and d.weekday() == 6 else d

    named = {      # days of the season with a name of their own
        epiphany: (TOP, "white", "Epiphany, when the wise men come to the child", "Matthew 2:1-12"),
        baptism: (LORD, "white", "The Baptism of the Lord in the river Jordan", "Matthew 3:13-17"),
        ascension: (TOP, "white", "Ascension Day, when Jesus returns to the Father", "Acts 1:1-11"),
        e + _days(56): (SOLEMN, "white", "Trinity Sunday", "Matthew 28:16-20"),
        corpus: (SOLEMN, "white", "Corpus Christi, the day of the Body and Blood of Christ", "John 6:51-58"),
        heart: (SOLEMN, "white", "The Sacred Heart of Jesus", "Matthew 11:25-30"),
        first - _days(7): (SOLEMN, "white", "Christ the King, the last Sunday of the Church's year", "Matthew 25:31-46"),
        family: (LORD, "white", "The Holy Family of Jesus, Mary and Joseph", "Luke 2:41-52"),
    }
    kept: dict[datetime.date, list[tuple[int, str, str, str]]] = {}
    for (month, day), row in DAYS.items(): kept.setdefault(kept_on(month, day), []).append(row if guadalupe_is_a_feast or (month, day) != (12, 12) else (MEMORIAL, "", row[2], ""))
    also = [(MEMORIAL, at(*when), what) for when, what in SAINTS.items()] + [(MOTHER, e + _days(50), "Mary, Mother of the Church"), (MEMORIAL, e + _days(69), "The Immaculate Heart of Mary")]
    if epiphany != at(1, 6): also.append((ELSEWHERE, at(1, 6), "Epiphany on its old date, the sixth of January, as in Rome"))
    if ascension_on_sunday: also.append((ELSEWHERE, e + _days(39), "Ascension Thursday, the fortieth day of Easter, as many countries keep it"))
    if corpus_on_sunday: also.append((ELSEWHERE, e + _days(60), "Corpus Christi on its old Thursday, as many countries keep it"))
    for w, d, what in also: kept.setdefault(d, []).append((w, "", what, ""))
    return SimpleNamespace(easter=e, ash=e - _days(46), palm=palm, advent=first, epiphany=epiphany, baptism=baptism, named=named, kept=kept)


# Days of Lent and of Easter with a name or a colour of their own, counted from Ash Wednesday and from Easter Sunday.
IN_LENT = {0: ("violet", "Ash Wednesday"), 25: ("rose", "Fourth Sunday of Lent, called Laetare"), 39: ("red", "Palm Sunday, when Jesus rides into Jerusalem"),
           43: ("white", "Holy Thursday"), 44: ("red", "Good Friday"), 45: ("violet", "Holy Saturday, when the Church waits at the tomb")}
IN_EASTER = {0: ("white", "Easter Sunday"), 7: ("white", "Second Sunday of Easter, called Divine Mercy Sunday"), 49: ("red", "Pentecost, when the Holy Spirit comes to the apostles")}


def _plain(d: datetime.date, y: SimpleNamespace) -> tuple[str, int, str, str, str]:
    """The day as its season has it, before any feast is looked at: season, weight, colour, title, page."""
    name, sunday = WEEKDAYS[d.weekday()], d.weekday() == 6
    def nth(n: int, of: str) -> str: return f"{ORDER[n].capitalize()} Sunday {of}" if sunday else f"{name} of the {ORDER[n]} week {of}"
    if y.advent <= d <= datetime.date(d.year, 12, 24):
        n, late = (d - y.advent).days, d.month == 12 and d.day >= 17
        title = "Christmas Eve" if d.day == 24 and d.month == 12 and not sunday else nth(n // 7, "of Advent") + (", called Gaudete" if n == 14 else "")
        return "advent", TOP if sunday else WEEKDAY, "rose" if n == 14 else "violet", title, LAST_DAYS[d.day - 17] if late else ADVENT[n]
    if d > y.advent or d <= y.baptism:
        n = d.day - 25 if d.month == 12 else d.day + 6
        title = "Christmas Day" if n == 0 else f"{name}, the {ORDER[n]} day of Christmas" if n < 8 else "Second Sunday after Christmas" if sunday else f"{name} after Epiphany" if d > y.epiphany else f"{name} of Christmas Time"
        return "christmas", TOP if n == 0 else SUNDAY if sunday else WEEKDAY, "white", title, CHRISTMAS[n % len(CHRISTMAS)]
    if y.ash <= d < y.easter:
        n = (d - y.ash).days
        colour, title = IN_LENT.get(n) or ("violet", f"{name} after Ash Wednesday" if n < 4 else f"{name} of Holy Week" if n > 39 else nth((n - 4) // 7, "of Lent"))
        return "triduum" if n > 43 else "lent", TOP if sunday or n == 0 or n > 39 else WEEKDAY, colour, title, LENT[n]
    if y.easter <= d <= y.easter + _days(49):
        n = (d - y.easter).days
        colour, title = IN_EASTER.get(n) or ("white", f"{name} in Easter Week" if n < 7 else nth(n // 7, "of Easter"))
        return "easter", TOP if sunday or n < 7 else WEEKDAY, colour, title, EASTER[n]
    # Ordinary Time is counted forwards from the Baptism of the Lord, and after Pentecost backwards from Advent, so that it always ends with the thirty-fourth week.
    n = (d - _sunday(y.baptism - _days(6))).days // 7 if d < y.ash else 33 - ((y.advent - d).days - 1) // 7
    return "ordinary", SUNDAY if sunday else WEEKDAY, "green", nth(n, "in Ordinary Time"), ORDINARY[d.toordinal() % len(ORDINARY)]


WREATH = ("", "the first candle on the wreath is lit", "two candles on the wreath are lit", "three candles on the wreath are lit", "all four candles on the wreath are lit")


def _seen(d: Day) -> str:
    """What there is to see. It is read off the other fields and nothing else, so it can never promise more than they do."""
    if d.bare: return "The altar is bare, the tabernacle stands open and the sanctuary lamp is out. The images are still veiled."
    if d.title.startswith("The Easter Vigil"): return "The altar is dressed again, in white, and the Paschal candle stands beside it."
    altar = f"The altar is in {d.colour}"
    if d.wreath: return f"{altar} and {WREATH[d.wreath]}. The crib is still empty."
    if d.crib: return f"{altar} and the child lies in the crib."
    if d.paschal: return f"{altar} and the Paschal candle stands beside it."
    if d.veiled: return f"{altar}. The cross and the images are veiled."
    return altar + {"green": ", the colour of Ordinary Time.", "rose": ", for this one Sunday in Lent.", "violet": ", the colour of Lent." if d.season == "lent" else ", for the dead."}.get(d.colour, ", for the feast.")


@functools.lru_cache(maxsize=64)
def _day(d: datetime.date, hour: int, *use: bool) -> Day:
    y = _year(d.year, *use)
    season, weight, colour, title, page = _plain(d, y)
    if d in y.named: weight, colour, title, page = y.named[d]
    feasts: list[str] = []
    for w, c, what, where in sorted(y.kept.get(d, ()), key=lambda row: row[0]):
        if w <= LORD and w < weight: weight, colour, title, page = w, c, what, where
        elif w in (weight, ELSEWHERE) or weight == WEEKDAY:             # two equals are both named. On a greater day the smaller one is left out that year (Universal Norms, no. 60)
            feasts.append(what)
            if w == FEAST: colour, page = c, where
            if w < WEEKDAY: weight = w
    eve, thursday, saturday = (d.month, d.day) == (12, 24), d == y.easter - _days(3), d == y.easter - _days(1)
    if eve and title != "Christmas Eve": feasts.append("Christmas Eve")
    if eve and hour >= EVENING: season, colour, title, feasts = "christmas", "white", "Christmas Eve", []
    vigil, bare = saturday and hour >= VIGIL, d == y.easter - _days(2) or thursday and hour >= STRIPPED or saturday and hour < VIGIL
    if thursday and hour >= EVENING: season, title = "triduum", "Holy Thursday, the evening of the Last Supper"
    if thursday and bare: page = "Matthew 26:36-46"      # the garden, where they were asked to stay awake
    if vigil: season, colour, title, page = "easter", "white", "The Easter Vigil, the night when Easter begins", "Matthew 28:1-10"
    wreath = (d - y.advent).days // 7 + 1 if y.advent <= d and (d.month, d.day) <= (12, 24) else 0
    crib, paschal, veiled = "empty" if wreath else "child" if season == "christmas" else "", season == "easter", y.easter - _days(14) <= d < y.easter and not vigil
    mysteries = BY_WEEKDAY[d.weekday()] if d.weekday() < 6 else "Joyful" if wreath else "Sorrowful" if season == "lent" else "Glorious"
    it = Day(d, season, title, colour, tuple(feasts), wreath, crib, paschal, bare, veiled, not bare, ANTIPHONS.get(d.day) if d.month == 12 else None, mysteries, page, "")
    return replace(it, line=_seen(it))


def day(now: datetime.datetime | datetime.date | None = None) -> Day:
    """The day in the Church's year, by the clock on the wall. A bare date means its noon."""
    t = datetime.datetime.now() if now is None else now
    if not isinstance(t, datetime.datetime): t = datetime.datetime.combine(t, datetime.time(12))
    if t.tzinfo: t = t.astimezone()
    return _day(t.date(), t.hour, EPIPHANY_ON_SUNDAY, ASCENSION_ON_SUNDAY, CORPUS_CHRISTI_ON_SUNDAY, GUADALUPE_IS_A_FEAST)
