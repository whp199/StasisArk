"""The Church's calendar: the days that move, the hours that change something, and nothing that is not so.

The dates are those of published calendars: the Liturgical Calendar for the Dioceses of the United States
2024 to 2028 (usccb.org/resources/2028cal.pdf and its neighbours), GCatholic's calendars for the United
States and for general use 2024 to 2030 (gcatholic.org/calendar), the Ordo for England and Wales 2027
(liturgyoffice.org.uk), and from 2031 on the Liturgical Calendar API (litcal.johnromanodorazio.com).
"""

import datetime
import re
import time

import pytest

from stasisark import church
from stasisark.church import day

D, T, ONE = datetime.date, datetime.datetime, datetime.timedelta(days=1)
BOOKS = ("Genesis Exodus Numbers Deuteronomy Ruth Tobit Job Psalm Proverbs Ecclesiastes Wisdom Sirach Isaiah Jeremiah Baruch Ezekiel Daniel Joel Jonah Micah Zephaniah Matthew Mark Luke John Acts Romans "
         "Galatians Ephesians Philippians Colossians Titus Hebrews James Revelation").split() + ["1 Samuel", "1 Kings", "1 Corinthians", "2 Corinthians", "1 Thessalonians", "1 Peter", "1 John"]


def every(first, last):
    while first <= last: yield first; first += ONE


def called(year, start): return " ".join(f"{d:%m-%d}" for d in every(D(year, 1, 1), D(year, 12, 31)) if day(d).title.startswith(start))


@pytest.fixture
def general(monkeypatch):
    """The General Calendar as it stands in Rome: nothing is moved to a Sunday, and nobody has to keep Our Lady of Guadalupe."""
    for name in ("EPIPHANY_ON_SUNDAY", "ASCENSION_ON_SUNDAY", "CORPUS_CHRISTI_ON_SUNDAY", "GUADALUPE_IS_A_FEAST"): monkeypatch.setattr(church, name, False)


# ---- the days that move -------------------------------------------------------------------------

def test_easter_as_published():
    assert [church.easter(y) for y in (2024, 2025, 2026, 2027, 2028)] == [D(2024, 3, 31), D(2025, 4, 20), D(2026, 4, 5), D(2027, 3, 28), D(2028, 4, 16)]
    assert church.easter(1818) == D(1818, 3, 22) and church.easter(1943) == D(1943, 4, 25) and church.easter(2038) == D(2038, 4, 25)      # as early and as late as it can be
    assert all(church.easter(y).weekday() == 6 for y in range(1900, 2200))


NAMES = ("Epiphany", "The Baptism of the Lord", "Ash Wednesday", "The day of Saint Joseph", "The Annunciation", "Palm Sunday", "Easter Sunday", "Ascension Day", "Pentecost", "Trinity Sunday", "Corpus Christi", "The Sacred Heart", "Christ the King", "First Sunday of Advent", "The Immaculate Conception", "The Holy Family")
MOVES = {      # in the United States, in the order of NAMES
    2024: "01-07 01-08 02-14 03-19 04-08 03-24 03-31 05-12 05-19 05-26 06-02 06-07 11-24 12-01 12-09 12-29",
    2025: "01-05 01-12 03-05 03-19 03-25 04-13 04-20 06-01 06-08 06-15 06-22 06-27 11-23 11-30 12-08 12-28",
    2026: "01-04 01-11 02-18 03-19 03-25 03-29 04-05 05-17 05-24 05-31 06-07 06-12 11-22 11-29 12-08 12-27",
    2027: "01-03 01-10 02-10 03-19 04-05 03-21 03-28 05-09 05-16 05-23 05-30 06-04 11-21 11-28 12-08 12-26",
    2028: "01-02 01-09 03-01 03-20 03-25 04-09 04-16 05-28 06-04 06-11 06-18 06-23 11-26 12-03 12-08 12-31",
    2029: "01-07 01-08 02-14 03-19 04-09 03-25 04-01 05-13 05-20 05-27 06-03 06-08 11-25 12-02 12-08 12-30",
    2030: "01-06 01-13 03-06 03-19 03-25 04-14 04-21 06-02 06-09 06-16 06-23 06-28 11-24 12-01 12-09 12-29",
    2033: "01-02 01-09 03-02 03-19 03-25 04-10 04-17 05-29 06-05 06-12 06-19 06-24 11-20 11-27 12-08 12-30",
    2034: "01-08 01-09 02-22 03-20 03-25 04-02 04-09 05-21 05-28 06-04 06-11 06-16 11-26 12-03 12-08 12-31",
    2035: "01-07 01-08 02-07 03-17 04-02 03-18 03-25 05-06 05-13 05-20 05-27 06-01 11-25 12-02 12-08 12-30",
    2038: "01-03 01-10 03-10 03-19 03-25 04-18 04-25 06-06 06-13 06-20 06-27 07-02 11-21 11-28 12-08 12-26",
}


@pytest.mark.parametrize("year", MOVES)
def test_the_days_that_move_are_where_the_calendars_have_them(year):
    assert {n: called(year, n) for n in NAMES} == dict(zip(NAMES, MOVES[year].split()))


@pytest.mark.parametrize("year, dates", {2024: "01-06 01-07 05-09 05-30", 2026: "01-06 01-11 05-14 06-04", 2027: "01-06 01-10 05-06 05-27", 2028: "01-06 01-09 05-25 06-15", 2029: "01-06 01-07 05-10 05-31", 2030: "01-06 01-13 05-30 06-20", 2034: "01-06 01-08 05-18 06-08"}.items())
def test_and_in_general_use(general, year, dates):
    assert [called(year, n) for n in ("Epiphany", "The Baptism of the Lord", "Ascension Day", "Corpus Christi")] == dates.split()


def test_epiphany_in_both_uses(monkeypatch):
    assert day(D(2027, 1, 3)).title == "Epiphany, when the wise men come to the child" and day(D(2027, 1, 4)).title == "Monday after Epiphany"
    assert day(D(2027, 1, 6)).feasts == ("Epiphany on its old date, the sixth of January, as in Rome",)
    monkeypatch.setattr(church, "EPIPHANY_ON_SUNDAY", False)
    assert day(D(2027, 1, 3)).title == "Second Sunday after Christmas" and day(D(2027, 1, 4)).title == "Monday of Christmas Time"
    assert day(D(2027, 1, 6)).title == "Epiphany, when the wise men come to the child" and day(D(2027, 1, 6)).feasts == ()
    assert day(D(2027, 1, 10)).title == "The Baptism of the Lord in the river Jordan" and day(D(2027, 1, 11)).title == "Monday of the first week in Ordinary Time"


def test_when_the_baptism_falls_on_a_monday_ordinary_time_begins_on_the_tuesday():
    assert [(day(D(2024, 1, d)).season, day(D(2024, 1, d)).title) for d in (7, 8, 9, 14)] == [
        ("christmas", "Epiphany, when the wise men come to the child"), ("christmas", "The Baptism of the Lord in the river Jordan"),
        ("ordinary", "Tuesday of the first week in Ordinary Time"), ("ordinary", "Second Sunday in Ordinary Time")]


def test_ascension_in_both_uses(monkeypatch):
    assert day(D(2027, 5, 9)).title == "Ascension Day, when Jesus returns to the Father" and day(D(2027, 5, 6)).title == "Thursday of the sixth week of Easter"
    assert day(D(2027, 5, 6)).feasts == ("Ascension Thursday, the fortieth day of Easter, as many countries keep it",)
    monkeypatch.setattr(church, "ASCENSION_ON_SUNDAY", False)
    assert day(D(2027, 5, 6)).title == "Ascension Day, when Jesus returns to the Father" and day(D(2027, 5, 9)).title == "Seventh Sunday of Easter"
    assert day(D(2027, 5, 16)).title.startswith("Pentecost")


def test_a_solemnity_gives_way():
    assert day(D(2027, 3, 25)).title == "Holy Thursday" and day(D(2027, 4, 5)).title.startswith("The Annunciation")      # it fell into Holy Week
    assert day(D(2024, 3, 25)).title == "Monday of Holy Week" and day(D(2024, 4, 8)).title.startswith("The Annunciation")
    assert day(D(2028, 3, 19)).title == "Third Sunday of Lent" and day(D(2028, 3, 20)).title.startswith("The day of Saint Joseph")
    assert day(D(2035, 3, 17)).title.startswith("The day of Saint Joseph")                                             # Holy Week again, and there is no room after it
    assert day(D(2024, 12, 8)).title == "Second Sunday of Advent" and day(D(2024, 12, 9)).title.startswith("The Immaculate Conception")
    assert day(D(2033, 6, 24)).title == "The Sacred Heart of Jesus" and day(D(2033, 6, 23)).title == "The Birth of Saint John the Baptist"


# ---- the names and colours of the days -----------------------------------------------------------------

def test_the_week_before_christmas():
    d = day(D(2026, 12, 23))
    assert (d.season, d.title, d.colour, d.feasts, d.wreath, d.crib) == ("advent", "Wednesday of the fourth week of Advent", "violet", (), 4, "empty")
    assert (d.paschal, d.bare, d.veiled, d.bells, d.mysteries, d.page) == (False, False, False, True, "Glorious", "Luke 1:57-66")
    assert d.line == "The altar is in violet and all four candles on the wreath are lit. The crib is still empty."
    assert d.antiphon[0] == "O Emmanuel" and d.antiphon[1].startswith("O Emmanuel, Rex et legifer noster") and d.antiphon[2].startswith("O Emmanuel, our King and lawgiver")


@pytest.mark.parametrize("date, season, title, colour", [
    ((2026, 11, 28), "ordinary", "Saturday of the thirty-fourth week in Ordinary Time", "green"),
    ((2026, 11, 29), "advent", "First Sunday of Advent", "violet"),
    ((2026, 12, 13), "advent", "Third Sunday of Advent, called Gaudete", "rose"),
    ((2027, 12, 12), "advent", "Third Sunday of Advent, called Gaudete", "rose"),
    ((2026, 12, 24), "advent", "Christmas Eve", "violet"),
    ((2026, 12, 25), "christmas", "Christmas Day", "white"),
    ((2026, 12, 27), "christmas", "The Holy Family of Jesus, Mary and Joseph", "white"),
    ((2026, 12, 30), "christmas", "Wednesday, the sixth day of Christmas", "white"),
    ((2027, 1, 1), "christmas", "New Year's Day, the day of Mary, Mother of God", "white"),
    ((2027, 1, 11), "ordinary", "Monday of the first week in Ordinary Time", "green"),
    ((2027, 2, 2), "ordinary", "Candlemas, when Mary and Joseph bring Jesus to the Temple", "white"),
    ((2027, 2, 9), "ordinary", "Tuesday of the fifth week in Ordinary Time", "green"),
    ((2027, 2, 10), "lent", "Ash Wednesday", "violet"),
    ((2027, 2, 11), "lent", "Thursday after Ash Wednesday", "violet"),
    ((2027, 2, 14), "lent", "First Sunday of Lent", "violet"),
    ((2027, 3, 7), "lent", "Fourth Sunday of Lent, called Laetare", "rose"),
    ((2027, 3, 21), "lent", "Palm Sunday, when Jesus rides into Jerusalem", "red"),
    ((2027, 3, 24), "lent", "Wednesday of Holy Week", "violet"),
    ((2027, 3, 26), "triduum", "Good Friday", "red"),
    ((2027, 3, 28), "easter", "Easter Sunday", "white"),
    ((2027, 3, 29), "easter", "Monday in Easter Week", "white"),
    ((2027, 4, 4), "easter", "Second Sunday of Easter, called Divine Mercy Sunday", "white"),
    ((2027, 4, 6), "easter", "Tuesday of the second week of Easter", "white"),
    ((2027, 5, 16), "easter", "Pentecost, when the Holy Spirit comes to the apostles", "red"),
    ((2027, 5, 17), "ordinary", "Monday of the seventh week in Ordinary Time", "green"),
    ((2027, 5, 23), "ordinary", "Trinity Sunday", "white"),
    ((2027, 6, 6), "ordinary", "Tenth Sunday in Ordinary Time", "green"),
    ((2027, 6, 29), "ordinary", "The day of Saints Peter and Paul, apostles", "red"),
    ((2027, 8, 6), "ordinary", "The Transfiguration, when the face of Jesus shines like the sun", "white"),
    ((2027, 8, 15), "ordinary", "The Assumption, when Mary is taken up into heaven", "white"),      # a Sunday
    ((2027, 9, 14), "ordinary", "The Exaltation of the Holy Cross", "red"),
    ((2025, 11, 2), "ordinary", "All Souls' Day, when the Church prays for the dead", "violet"),      # a Sunday
    ((2025, 11, 9), "ordinary", "The Dedication of the Lateran Basilica, the cathedral of Rome", "white"),      # a Sunday
    ((2027, 11, 14), "ordinary", "Thirty-third Sunday in Ordinary Time", "green"),
    ((2027, 11, 21), "ordinary", "Christ the King, the last Sunday of the Church's year", "white"),
])
def test_what_a_day_is_called(date, season, title, colour):
    d = day(D(*date))
    assert (d.season, d.title, d.colour) == (season, title, colour)


def test_the_chapel_finds_its_great_days_by_these_words():
    words = {"Christmas": (12, 25), "Easter Sunday": (3, 28), "Epiphany": (1, 3), "Assumption": (8, 15), "Immaculate": (12, 8), "All Saints": (11, 1), "All Souls": (11, 2), "Pentecost": (5, 16), "Ash Wednesday": (2, 10), "Good Friday": (3, 26), "Holy Thursday": (3, 25)}
    assert all(word in day(D(2027, *when)).title for word, when in words.items())


def test_a_feast_lends_its_colour_and_a_memorial_does_not():
    mary, lawrence, thomas = day(D(2027, 7, 22)), day(D(2027, 8, 10)), day(D(2027, 1, 28))
    assert (mary.title, mary.colour, mary.page) == ("Thursday of the sixteenth week in Ordinary Time", "white", "John 20:11-18")
    assert (lawrence.title, lawrence.colour) == ("Tuesday of the nineteenth week in Ordinary Time", "red") and lawrence.feasts[0].startswith("Saint Lawrence")
    assert (thomas.colour, thomas.feasts) == ("green", ("Saint Thomas Aquinas, patron of students and schools",))
    assert day(D(2026, 1, 25)).colour == "green" and day(D(2026, 1, 25)).page != "Acts 9:1-19"      # Paul's day, but a Sunday


def test_our_lady_of_guadalupe_in_both_uses(request):
    here = day(D(2026, 12, 12)); request.getfixturevalue("general"); elsewhere = day(D(2026, 12, 12))
    assert (here.colour, here.page) == ("white", "Revelation 12:1-6") and (elsewhere.colour, elsewhere.page) == ("violet", "Matthew 3:1-12")
    assert here.feasts == elsewhere.feasts == ("Our Lady of Guadalupe, patron of the Americas",) and here.title == elsewhere.title == "Saturday of the second week of Advent"


def test_the_red_the_rose_and_the_white_days_of_2027():
    """As the American bishops print them, but for three things: a memorial keeps the season's colour here, Holy Saturday waits for the Vigil
    before it turns white, and their day of prayer on 22 January is left out."""
    def of(colour, *but): return " ".join(f"{d:%m-%d}" for d in every(D(2027, 1, 1), D(2027, 12, 31)) if day(d).colour == colour and day(d).season not in but)
    assert of("red") == "03-21 03-26 05-03 05-14 05-16 06-29 07-03 08-10 08-24 09-14 09-21 10-18 10-28 11-30 12-28"
    assert of("rose") == "03-07 12-12" and of("violet", "advent", "lent") == "03-27 11-02"
    assert of("white", "christmas", "easter") == "01-25 02-02 02-22 03-19 03-25 05-23 05-30 05-31 06-04 06-24 07-22 08-06 08-15 09-08 09-29 11-01 11-09 11-21 12-08"


@pytest.mark.parametrize("date, title, feasts", [
    ((2026, 10, 4), "Twenty-seventh Sunday in Ordinary Time", ()),                    # without Francis of Assisi
    ((2026, 11, 22), "Christ the King", ()),                                          # without Cecilia
    ((2026, 12, 27), "The Holy Family", ()),                                          # without John the evangelist
    ((2027, 4, 25), "Fifth Sunday of Easter", ()),                                    # without Mark
    ((2027, 12, 12), "Third Sunday of Advent", ()),                                   # without Our Lady of Guadalupe
    ((2028, 6, 24), "The Birth of Saint John the Baptist", ()),                       # without the Immaculate Heart, though it is a Saturday
    ((2026, 5, 25), "Monday of the eighth week", ("Mary, Mother of the Church",)),    # without Bede
    ((2035, 5, 14), "Monday of the sixth week", ("Saint Matthias, the apostle chosen by lot to take the place of Judas",)),      # without Mary, Mother of the Church
    ((2026, 6, 13), "Saturday of the tenth week", ("Saint Anthony of Padua, whom people ask for help with lost things", "The Immaculate Heart of Mary")),      # these two get on
    ((2026, 5, 14), "Thursday of the sixth week of Easter", ("Saint Matthias, the apostle chosen by lot to take the place of Judas", "Ascension Thursday, the fortieth day of Easter, as many countries keep it")),
    ((2028, 12, 24), "Fourth Sunday of Advent", ("Christmas Eve",)),
])
def test_whoever_gives_way_is_not_called_kept(date, title, feasts):
    """'Other celebrations are omitted in that year' (Universal Norms, no. 60). So the American bishops print it as far as 2028; 2035 follows the table of days."""
    assert day(D(*date)).title.startswith(title) and day(D(*date)).feasts == feasts


def test_on_ash_wednesday_in_holy_week_and_in_easter_week_nothing_else_is_kept():
    assert day(D(2024, 2, 14)).feasts == () == day(D(2023, 2, 22)).feasts                          # Cyril and Methodius, the Chair of Saint Peter
    assert day(D(2038, 4, 29)).title == "Thursday in Easter Week" and day(D(2038, 4, 29)).feasts == ()      # Catherine of Siena


SOMEBODY = {      # who is kept when, as in the General Calendar
    (1, 28): "Thomas Aquinas", (2, 11): "Our Lady of Lourdes", (4, 4): "Isidore of Seville", (4, 29): "Catherine of Siena", (5, 1): "Joseph the Worker", (5, 13): "Our Lady of Fatima", (5, 31): "Visitation", (6, 13): "Anthony of Padua", (7, 11): "Benedict",
    (7, 22): "Mary Magdalene", (7, 31): "Ignatius", (8, 4): "John Vianney", (8, 14): "Maximilian Kolbe", (8, 27): "Monica", (8, 28): "Augustine", (9, 8): "Birthday of the Virgin Mary", (9, 17): "Hildegard of Bingen", (9, 29): "Michael, Gabriel and Raphael",
    (10, 1): "Thérèse of Lisieux", (10, 2): "Guardian Angels", (10, 4): "Francis of Assisi", (10, 5): "Faustina", (10, 7): "Our Lady of the Rosary", (10, 12): "Carlo Acutis", (10, 15): "Teresa of Avila", (10, 18): "Luke", (10, 22): "John Paul II", (11, 15): "Albert the Great",
    (11, 22): "Cecilia", (12, 6): "Nicholas", (12, 7): "Ambrose", (12, 12): "Our Lady of Guadalupe", (12, 13): "Lucy", (12, 14): "John of the Cross", (12, 26): "Stephen", (12, 27): "Saint John, apostle", (12, 28): "Holy Innocents"}


def test_everybody_has_their_day():
    """One of three years has room for each of them, even for Isidore, who had Holy Saturday in 2026 and has a Sunday in 2027."""
    kept = {when: [f for y in (2026, 2027, 2028) for f in day(D(y, *when)).feasts] for when in {**church.SAINTS, **SOMEBODY}}
    for when, who in SOMEBODY.items(): assert any(who in f for f in kept[when]), who
    for when, who in church.SAINTS.items(): assert who in kept[when], who
    assert day(D(2027, 5, 17)).feasts == ("Mary, Mother of the Church",) and day(D(2027, 6, 5)).feasts == ("The Immaculate Heart of Mary",)


def test_what_is_said_of_them_is_so():
    monica, carlo = church.SAINTS[8, 27], church.SAINTS[10, 12]
    assert not [who for who in church.SAINTS.values() if re.match(r"Saints? [^,]+, when ", who)]            # nobody is a time of the year
    assert "seventeen" not in monica                                                                        # legend: Augustine himself counts nine years, Confessions 3.11
    assert "website" not in carlo and "computers" in carlo and "Eucharist" in carlo                         # his websites were for his parish, his school and an academy. For the Eucharist he made an exhibition (causesanti.va)


# ---- the hours that change something ---------------------------------------------------------------

def test_christmas_night():
    noon, dusk, last, midnight = (day(T(2026, 12, *t)) for t in ((24, 17, 59, 59), (24, 18), (24, 23, 59, 59), (25, 0)))
    assert (noon.season, noon.colour, noon.wreath, noon.crib) == ("advent", "violet", 4, "empty")
    assert (dusk.season, dusk.title, dusk.colour, dusk.wreath, dusk.crib, dusk.page) == ("christmas", "Christmas Eve", "white", 4, "empty", "Luke 1:67-79") and last == dusk
    assert (midnight.season, midnight.title, midnight.colour, midnight.wreath, midnight.crib, midnight.page) == ("christmas", "Christmas Day", "white", 0, "child", "Luke 2:1-20")
    assert midnight.line == "The altar is in white and the child lies in the crib." and all(d.bells for d in (noon, dusk, midnight))
    assert day(T(2028, 12, 24, 17)).title == "Fourth Sunday of Advent" and day(T(2028, 12, 24, 18)).title == "Christmas Eve"


def test_the_crib_and_the_wreath_come_and_go():
    assert [(day(T(*t)).wreath, day(T(*t)).crib) for t in ((2026, 11, 28, 23, 59), (2026, 11, 29), (2026, 12, 5), (2026, 12, 6), (2026, 12, 13), (2026, 12, 20), (2027, 1, 10, 23, 59), (2027, 1, 11))] == \
        [(0, ""), (1, "empty"), (1, "empty"), (2, "empty"), (3, "empty"), (4, "empty"), (0, "child"), (0, "")]


def test_the_three_days_before_easter():
    noon, supper, night, dawn, friday, saturday, vigil, easter = (day(T(2027, 3, *t)) for t in ((25, 17, 59), (25, 18), (25, 21), (26, 0), (26, 15), (27, 19, 59), (27, 20), (28, 0)))
    assert (noon.season, noon.title, noon.colour, noon.bare, noon.bells) == ("lent", "Holy Thursday", "white", False, True)
    assert (supper.season, supper.title, supper.bare, supper.bells, supper.page) == ("triduum", "Holy Thursday, the evening of the Last Supper", False, True, "John 13:1-15") and day(T(2027, 3, 25, 20, 59, 59)) == supper
    for d in (night, dawn, friday, saturday): assert d.season == "triduum" and d.bare and d.veiled and not d.bells and not d.paschal and d.line == "The altar is bare, the tabernacle stands open and the sanctuary lamp is out. The images are still veiled."
    assert (night.page, friday.page, saturday.page) == ("Matthew 26:36-46", "John 19:17-30", "Matthew 27:57-66") and dawn == friday and (friday.colour, saturday.colour) == ("red", "violet")
    assert (vigil.season, vigil.title, vigil.colour, vigil.bare, vigil.veiled, vigil.bells, vigil.paschal) == ("easter", "The Easter Vigil, the night when Easter begins", "white", False, False, True, True)
    assert (easter.season, easter.title, easter.paschal, easter.page) == ("easter", "Easter Sunday", True, "John 20:1-10")


def test_the_veils_and_the_paschal_candle():
    assert [day(D(2027, 3, n)).veiled for n in (13, 14, 21, 27, 28)] == [False, True, True, True, False]
    assert [day(D(2027, *t)).paschal for t in ((3, 27), (3, 28), (5, 16), (5, 17))] == [False, True, True, False] and day(T(2027, 5, 16, 23, 59)).paschal
    assert day(D(2027, 3, 14)).line == "The altar is in violet. The cross and the images are veiled."


SEEN = {      # all there ever is to see, each with a day (and an hour) on which one sees it
    (2026, 11, 28, 12): "The altar is in green, the colour of Ordinary Time.",
    (2026, 11, 29, 12): "The altar is in violet and the first candle on the wreath is lit. The crib is still empty.",
    (2026, 11, 30, 12): "The altar is in red and the first candle on the wreath is lit. The crib is still empty.",
    (2028, 12, 8, 12): "The altar is in white and the first candle on the wreath is lit. The crib is still empty.",
    (2026, 12, 6, 12): "The altar is in violet and two candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 8, 12): "The altar is in white and two candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 13, 12): "The altar is in rose and three candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 14, 12): "The altar is in violet and three candles on the wreath are lit. The crib is still empty.",
    (2033, 12, 12, 12): "The altar is in white and three candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 23, 12): "The altar is in violet and all four candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 24, 18): "The altar is in white and all four candles on the wreath are lit. The crib is still empty.",
    (2026, 12, 25, 0): "The altar is in white and the child lies in the crib.",
    (2026, 12, 26, 12): "The altar is in red and the child lies in the crib.",
    (2027, 2, 10, 12): "The altar is in violet, the colour of Lent.",
    (2027, 2, 22, 12): "The altar is in white, for the feast.",
    (2027, 3, 7, 12): "The altar is in rose, for this one Sunday in Lent.",
    (2027, 3, 14, 12): "The altar is in violet. The cross and the images are veiled.",
    (2027, 3, 19, 12): "The altar is in white. The cross and the images are veiled.",
    (2027, 3, 21, 12): "The altar is in red. The cross and the images are veiled.",
    (2027, 3, 26, 12): "The altar is bare, the tabernacle stands open and the sanctuary lamp is out. The images are still veiled.",
    (2027, 3, 27, 20): "The altar is dressed again, in white, and the Paschal candle stands beside it.",
    (2027, 3, 28, 12): "The altar is in white and the Paschal candle stands beside it.",
    (2027, 5, 16, 12): "The altar is in red and the Paschal candle stands beside it.",
    (2027, 6, 29, 12): "The altar is in red, for the feast.",
    (2027, 11, 2, 12): "The altar is in violet, for the dead.",
}


def test_everything_there_ever_is_to_see():
    for when, line in SEEN.items(): assert day(T(*when)).line == line
    assert {day(T.combine(d, datetime.time(h))).line for d in every(D(2024, 1, 1), D(2040, 12, 31)) for h in (0, 12, 18, 20, 21)} == set(SEEN.values())


# ---- the clock ---------------------------------------------------------------------------------------

def test_a_bare_date_is_its_noon_and_nothing_is_now():
    assert day(D(2026, 12, 24)) == day(T(2026, 12, 24, 12)) != day(T(2026, 12, 24, 19))
    now = day()
    assert now.date in (D.today(), D.today() - ONE) and isinstance(now, church.Day)


def test_a_clock_somewhere_else_is_read_in_local_time(monkeypatch):
    monkeypatch.setenv("TZ", "CST6CDT,M3.2.0,M11.1.0"); time.tzset()
    try:
        assert day(T(2026, 12, 25, 5, 59, tzinfo=datetime.UTC)).title == "Christmas Eve"
        assert day(T(2026, 12, 25, 6, 0, tzinfo=datetime.UTC)).crib == "child"
    finally: monkeypatch.undo(); time.tzset()


# ---- the rosary, the antiphons, the book ------------------------------------------------------------------

def test_the_mysteries_of_the_day():
    assert [day(D(2027, 7, 5) + ONE * n).mysteries for n in range(7)] == ["Joyful", "Sorrowful", "Glorious", "Luminous", "Sorrowful", "Joyful", "Glorious"]
    assert {day(D(2026, 12, n)).mysteries for n in (6, 13, 20)} == {"Joyful"} == {day(T(2028, 12, 24, h)).mysteries for h in (12, 20)}      # the Sundays of Advent
    assert {day(D(2027, 2, 14) + ONE * 7 * n).mysteries for n in range(6)} == {"Sorrowful"} and day(D(2027, 3, 28)).mysteries == "Glorious"      # the Sundays of Lent


def test_the_seven_antiphons():
    all_seven = [day(D(2026, 12, n)).antiphon for n in range(17, 24)]
    assert [a[0] for a in all_seven] == ["O Sapientia", "O Adonai", "O Radix Jesse", "O Clavis David", "O Oriens", "O Rex Gentium", "O Emmanuel"]
    assert "".join(a[0][2] for a in reversed(all_seven)).upper() == "EROCRAS"                 # ero cras: tomorrow I will be there
    assert all(latin.startswith(name) and " veni" in latin and latin.endswith(".") and english.startswith("O ") and " come" in english and english.endswith(".") for name, latin, english in all_seven)
    assert day(D(2026, 12, 16)).antiphon is None is day(D(2026, 12, 24)).antiphon is day(D(2027, 1, 20)).antiphon
    assert all_seven[1][2].endswith("come to redeem us with a stretched out arm.") and all_seven[2][2].endswith("come and set us free, and delay no longer.")      # in brachio extento; jam noli tardare


LISTS = {name: getattr(church, name) for name in ("ADVENT", "LAST_DAYS", "CHRISTMAS", "LENT", "EASTER", "ORDINARY")}
REF = re.compile(r"((?:[12] )?[A-Z][a-z]+) (\d+):(\d+)-(\d+)")


def fits(page):
    """'Luke 1:57-66': a book we know, one chapter, and from five to twenty-five verses."""
    m = REF.fullmatch(page)
    return bool(m) and m[1] in BOOKS and 5 <= int(m[4]) - int(m[3]) + 1 <= 25


def test_the_lists_of_pages():
    assert {k: len(v) for k, v in LISTS.items() if k != "ORDINARY"} == {"ADVENT": 20, "LAST_DAYS": 8, "CHRISTMAS": 19, "LENT": 46, "EASTER": 50}
    assert len(church.ORDINARY) >= 25 and len(church.ORDINARY) % 7                               # or every Monday would have its own few
    pages = [p for v in LISTS.values() for p in v] + [row[3] for row in church.DAYS.values()]
    assert all(map(fits, pages)), [p for p in pages if not fits(p)]
    in_order = [p for v in LISTS.values() for p in v]
    assert len(set(in_order)) == len(in_order)


def test_the_gospel_of_the_last_days():
    assert [day(D(2027, 12, n)).page for n in range(17, 26)] == ["Matthew 1:1-17", "Matthew 1:18-25", "Luke 1:5-25", "Luke 1:26-38", "Luke 1:39-45", "Luke 1:46-56", "Luke 1:57-66", "Luke 1:67-79", "Luke 2:1-20"]


# ---- every day there is --------------------------------------------------------------------------------------

COLOURS = {"advent": {"violet", "rose", "white", "red"}, "christmas": {"white", "red"}, "ordinary": {"green", "white", "red", "violet"}, "lent": {"violet", "rose", "white", "red"}, "triduum": {"red", "violet"}, "easter": {"white", "red"}}


def seen_only_what_is_there(d):
    says = lambda word: word in d.line
    assert d.bare or says(f"in {d.colour}"), d
    assert says("wreath") == bool(d.wreath) and says("crib") == bool(d.crib) and says("Paschal candle") == d.paschal and says("veiled") == d.veiled and says("tabernacle") == d.bare, d


def reads_well(d):
    for text in (d.title, d.line, *d.feasts, *(d.antiphon or ())): assert text == text.strip() and text[0].isupper() and "  " not in text and re.fullmatch(r"[A-Za-zéè0-9 ,.:;'-]+", text), text
    assert d.title[-1] not in ".;," and d.line.endswith(".") and len(d.line) < 130
    assert len(set(d.feasts)) == len(d.feasts) and all(f[-1] not in ".;," and ";" not in f and ". " not in f and len(f) < 110 for f in d.feasts) and d.title not in d.feasts


@pytest.mark.parametrize("use", ("United States", "general"))
def test_every_day_from_2024_to_2040(use, request):
    if use == "general": request.getfixturevalue("general")
    before, seasons, weeks = None, [], {}
    for date in every(D(2024, 1, 1), D(2040, 12, 31)):
        d = day(date)
        assert d.date == date and d.colour in COLOURS[d.season] and fits(d.page), d
        assert d.wreath in range(5) and (d.wreath > 0) == (d.season == "advent") == (d.crib == "empty") and (d.crib == "child") == (d.season == "christmas"), d
        assert d.paschal == (d.season == "easter") and d.bells != d.bare and d.bare == (d.season == "triduum") and (not d.veiled or d.season in ("lent", "triduum")), d
        assert (d.antiphon is not None) == (date.month == 12 and 17 <= date.day <= 23) and d.mysteries in ("Joyful", "Sorrowful", "Glorious", "Luminous"), d
        assert (d.colour == "rose") == ("called Gaudete" in d.title or "called Laetare" in d.title), d
        assert before is None or d.page != before.page and d.title != before.title, d
        assert (m := re.search("|".join(church.WEEKDAYS), d.title)) is None or m[0] == church.WEEKDAYS[date.weekday()], d
        assert date.weekday() < 6 or set(d.feasts) <= {"Christmas Eve"}, d                       # beside a Sunday nobody is kept
        seen_only_what_is_there(d); reads_well(d)
        if not seasons or seasons[-1] != d.season: seasons.append(d.season)
        if m := re.match(r"(?:\w+ of the )?(\S+) (?:week|Sunday) (?:of|in) ", d.title): weeks.setdefault(len(seasons), set()).add(date.toordinal() // 7 - church.ORDER.index(m[1].lower()))
        before = d
    assert len(weeks) == 17 * 5 and all(len(w) == 1 for w in weeks.values())                     # every season counts its weeks without a gap, from Sunday to Sunday
    assert seasons == ["christmas", *["ordinary", "lent", "triduum", "easter", "ordinary", "advent", "christmas"] * 17]


def test_every_hour_of_the_days_that_change():
    for year in range(2024, 2041):
        e = church.easter(year)
        for date in (D(year, 12, 24), D(year, 12, 25), *(e - ONE * n for n in range(4))):
            for hour in range(24): d = day(T.combine(date, datetime.time(hour))); seen_only_what_is_there(d); reads_well(d); assert d.colour in COLOURS[d.season] | ({"white"} if d.season == "triduum" else set())


def test_whatever_page_it_is_the_book_aboard_has_it():
    scripture = pytest.importorskip("stasisark.scripture"); name = lambda said: scripture.look_up(said, 4000).ref.split(" (")[0]
    for page in {*(p for v in LISTS.values() for p in v), *(row[3] for row in church.DAYS.values()), *(day(D(2027, 1, 1) + ONE * n).page for n in range(365)), "Matthew 26:36-46", "Matthew 28:1-10"}:
        chapter, last = re.fullmatch(r"(.+):\d+-(\d+)", page).groups()
        assert name(page) in (page, chapter), page
        assert name(f"{chapter}:{last}") == f"{chapter}:{last}", page      # and most English Bibles have a verse by that number too. In a psalm the book aboard often counts one more


def test_a_psalm_ends_where_its_thought_ends():
    scripture = pytest.importorskip("stasisark.scripture")
    for page, end in {"Psalm 8:1-9": "thy name in all the earth!", "Psalm 19:1-6": "hide himself from his heat.", "Psalm 46:1-11": "the God of Jacob is our protector.", "Psalm 63:1-8": "thy right hand hath received me.", "Psalm 84:1-12": "the man that trusteth in thee."}.items():
        assert page in church.ORDINARY and scripture.look_up(page).text.endswith(end), page
