"""The calendar: is it right, and does the ship wear the right things at the right time?"""

import datetime
import re
from types import SimpleNamespace

import pytest

from stasisark import church, feasts, places, scripture, tools
from stasisark import holidays as H
from stasisark.holidays import Calendar, Date, Span
from stasisark.store import Store

AT = datetime.datetime


def ark(tmp_path, land="US", sailed=AT(2026, 12, 23, 20).timestamp()):
    st = Store(tmp_path / "ark.db")
    if sailed: st.set("sailed", sailed)
    names = {"captain": "Sam", "gemma": "Gemma-chan", "kimi": "Kimi"}
    return SimpleNamespace(store=st, config={"country": land}, captain=SimpleNamespace(name="Sam"), name_of=lambda w: names.get(w, w), seats={"gemma": 1, "kimi": 1})


# Published dates, not our own arithmetic.
EASTERS = {2000: (4, 23), 2008: (3, 23), 2011: (4, 24), 2019: (4, 21), 2024: (3, 31), 2025: (4, 20), 2026: (4, 5), 2027: (3, 28), 2028: (4, 16), 2029: (4, 1), 2030: (4, 21), 2038: (4, 25), 2035: (3, 25)}
THANKS = {2024: 28, 2025: 27, 2026: 26, 2027: 25, 2028: 23, 2029: 22}


# Easter from 2026 to 2060 as the United States Census Bureau prints it (census.gov, x13as/genhol/easter-dates).
CENSUS = "0405 0328 0416 0401 0421 0413 0328 0417 0409 0325 0413 0405 0425 0410 0401 0421 0406 0329 0417 0409 0325 0414 0405 0418 0410 0402 0421 0406 0329 0418 0402 0422 0414 0330 0418".split()
# Ash Wednesday, Pentecost and the first Sunday of Advent from 2026 to 2050: Felix Just's charts (catholic-resources.org/Lectionary/Calendar.htm).
JUST = """0218 0524 1129|0210 0516 1128|0301 0604 1203|0214 0520 1202|0306 0609 1201|0226 0601 1130|0211 0516 1128|0302 0605 1127|0222 0528 1203|0207 0513 1202|0227 0601 1130|0218 0524 1129|0310 0613 1128
|0223 0529 1127|0215 0520 1202|0306 0609 1201|0219 0525 1130|0211 0517 1129|0302 0605 1127|0222 0528 1203|0207 0513 1202|0227 0602 1201|0219 0524 1129|0303 0606 1128|0223 0529 1127""".replace("\n", "").split("|")
# New year, lanterns, dragon boats, mid-autumn and the animal: the yearly tables of the Hong Kong Observatory (gts/time/calendar/text/files/T2026e.txt and so on).
# 2034 and 2041 are in here because in those years a new moon comes close to midnight.
OBSERVATORY = {2026: "0217 0303 0619 0925 horse", 2027: "0206 0220 0609 0915 goat", 2028: "0126 0209 0528 1003 monkey", 2029: "0213 0227 0616 0922 rooster", 2030: "0203 0217 0605 0912 dog", 2034: "0219 0305 0620 0927 tiger", 2041: "0201 0215 0603 0910 rooster"}
# The evening of the first candle: hebcal.com.
CANDLES = {2026: "1204", 2027: "1224", 2028: "1212", 2029: "1201", 2030: "1220", 2031: "1209"}
# The two equinoxes and the two solstices in world time: Fred Espenak (astropixels.com/ephemeris/soleq2001.html).
SEASONS = {2026: "0320 1446 0621 0825 0923 0006 1221 2050", 2027: "0320 2025 0621 1411 0923 0602 1222 0243", 2028: "0320 0217 0620 2002 0922 1145 1221 0820", 2029: "0320 0801 0621 0148 0922 1737 1221 1414", 2030: "0320 1351 0621 0731 0922 2327 1221 2009", 2034: "0320 1318 0621 0645 0922 2241 1221 1935", 2037: "0320 0650 0621 0022 0922 1613 1221 1308"}
mmdd = lambda y, t: Date(y, int(t[:2]), int(t[2:]))


def test_the_days_that_move():
    for y, md in EASTERS.items(): assert H.easter(y) == Date(y, *md), y
    for y in range(1990, 2100): assert H.easter(y).weekday() == 6 and Date(y, 3, 22) <= H.easter(y) <= Date(y, 4, 25)
    assert [H.advent(y).isoformat() for y in (2022, 2023, 2024, 2025, 2026, 2027, 2028)] == ["2022-11-27", "2023-12-03", "2024-12-01", "2025-11-30", "2026-11-29", "2027-11-28", "2028-12-03"]
    assert [H.epiphany(y).day for y in (2024, 2025, 2026, 2027, 2028)] == [7, 5, 4, 3, 2]
    assert [H.baptism(y).day for y in (2024, 2025, 2026, 2027, 2028)] == [8, 12, 11, 10, 9]                    # in 2024 on a Monday
    for y, d in THANKS.items(): assert H.on("4 thu nov", y) == Date(y, 11, d)
    assert H.on("easter-47", 2027) == Date(2027, 2, 9) and H.on("easter-46", 2027) == Date(2027, 2, 10)
    assert H.on("last mon may", 2026) == Date(2026, 5, 25) and H.on("1 mon sep", 2026) == Date(2026, 9, 7) and H.on("2 mon oct", 2026) == Date(2026, 10, 12) and H.on("last mon dec", 2026) == Date(2026, 12, 28)
    assert H.on("day 256", 2027) == Date(2027, 9, 13) and H.on("day 256", 2028) == Date(2028, 9, 12)
    assert H.on("29 feb", 2027) is None and H.on("29 feb", 2028) == Date(2028, 2, 29)


def test_the_churchs_year_as_others_print_it():
    for y, e in enumerate(CENSUS, 2026): assert H.easter(y) == mmdd(y, e), y
    for y, row in enumerate(JUST, 2026): assert [H.on(r, y) for r in ("easter-46", "easter+49", "advent")] == [mmdd(y, t) for t in row.split()], y
    # Epiphany, the Baptism of the Lord and the Immaculate Conception: as kept in 2024, the bishops' calendar for 2026, gcatholic.org for 2029 and 2030.
    for y, row in {2024: "0107 0108 1209", 2026: "0104 0111 1208", 2029: "0107 0108 1208", 2030: "0106 0113 1209"}.items(): assert [H.on(r, y) for r in ("epiphany", "baptism", "immaculate")] == [mmdd(y, t) for t in row.split()], y
    assert H.on("immaculate", 2041) == Date(2041, 12, 9)                                                         # a Sunday again (the bishops' newsletter of December 2019)
    assert [H.on("joseph", y) for y in (2008, 2017, 2029, 2030)] == [Date(2008, 3, 15), Date(2017, 3, 20), Date(2029, 3, 19), Date(2030, 3, 19)]        # before Holy Week, after a Sunday, on the day


def test_the_wall_calendar_and_the_chapel_say_the_same():
    named = {"kings": "Epiphany", "baptism": "Baptism of the Lord", "candlemas": "Candlemas|Presentation of the Lord", "ashes": "Ash Wednesday", "joseph": "Saint Joseph", "palms": "Palm Sunday", "thursday": "Holy Thursday", "friday": "Good Friday", "saturday": "Holy Saturday", "easter": "Easter Sunday",
             "ascension": "Ascension", "pentecost": "Pentecost", "assumption": "Assumption", "saints": "All Saints", "souls": "All Souls", "advent": "First Sunday of Advent", "immaculate": "Immaculate Conception", "christmas": "Christmas"}
    rule = {f.id: f.rule for f in H.FEASTS}
    for y in range(2026, 2061):
        for id, name in named.items(): d = church.day(H.on(rule[id], y, "US")); assert any(n in " ".join((d.title, *d.feasts)) for n in name.split("|")), (id, y, d.title)


def test_the_days_the_law_names():
    # 5 U.S.C. 6103 and 36 U.S.C. 109 and 117 for the United States, the Canadian Encyclopedia for Canada, findingada.com for Ada Lovelace.
    rule = {f.id: f.rule for f in H.FEASTS}
    for id, t in {"king": "0119", "presidents": "0216", "mothers": "0510", "memorial": "0525", "juneteenth": "0619", "fathers": "0621", "labor": "0907", "labour": "0907", "thanks_ca": "1012", "ada": "1013", "veterans": "1111", "thanks": "1126"}.items(): assert H.on(rule[id], 2026) == mmdd(2026, t), id
    assert not any(H.on(rule["presidents"], y).day == 22 for y in range(2026, 2200))


def test_one_day_has_other_names_elsewhere(tmp_path):
    # In New Zealand (gg.govt.nz), France and Belgium the 11th of November is still called Armistice Day. Canada writes Labour Day with a u.
    for land, name in {"US": "Veterans Day", "CA": "Remembrance Day", "GB": "Remembrance Day", "NZ": "Armistice Day", "FR": "Armistice Day"}.items():
        assert [k.name for k in Calendar(ark(tmp_path, land)).on(Date(2027, 11, 11)) if not k.feast.rank] == [name], land
    for land, name in {"US": "Labor Day", "CA": "Labour Day"}.items(): assert [k.name for k in Calendar(ark(tmp_path, land)).on(Date(2027, 9, 6))] == [name], land


def test_nothing_is_said_twice(tmp_path):
    a = ark(tmp_path); a.name_of = {"gemma": "Gemma-chan", "kimi": "Opus"}.get; c = Calendar(a); c.add("gemma", "", 8, 3, whom="gemma"); c.add("kimi", "", 8, 5, whom="kimi")
    assert c.line(Date(2027, 8, 3)) == "Today is Gemma-chan's birthday. There is a cake with candles in the galley." and c.line(Date(2027, 8, 5)).startswith("Today is Opus' birthday. ")
    for k in c.year(2027): assert f"is {k.name}." not in k.line, k.name                       # "Today is ..." comes before it anyway


def test_the_moon_and_the_sun_as_others_print_them():
    for y, row in OBSERVATORY.items():
        *days, animal = row.split(); assert [H.on(f"lunar {k}", y) for k in ("new_year", "lanterns", "boats", "moon")] == [mmdd(y, t) for t in days] and H.animal(y) == animal, y
    for y, t in CANDLES.items(): assert H.on("lunar hanukkah", y) == mmdd(y, t)
    assert all(Date(y, 11, 27) <= H.on("lunar hanukkah", y) <= Date(y, 12, 26) for y in range(2026, 2061))
    for y, row in SEASONS.items():
        t = row.split()
        for which, day, hm in zip(("march", "june", "september", "december"), t[::2], t[1::2]):
            want = AT(y, int(day[:2]), int(day[2:]), int(hm[:2]), int(hm[2:]), tzinfo=datetime.timezone.utc); assert abs((H.sun(which, y).astimezone(datetime.timezone.utc) - want).total_seconds()) < 120, (which, y)


# Sunrise, the sun at its highest and sunset by the clock there: the United States Naval Observatory (aa.usno.navy.mil).
@pytest.mark.parametrize("zone, day, utc, rise, noon, set_", [("America/New_York", "2026-12-21", -5, "07:17", "11:54", "16:32"), ("Europe/London", "2027-06-21", 1, "04:43", "13:02", "21:21"), ("Australia/Sydney", "2027-03-28", 11, "07:04", "13:00", "18:56"),
                                                             ("Atlantic/Reykjavik", "2028-10-31", 0, "09:09", "13:11", "17:12"), ("Africa/Nairobi", "2030-08-12", 3, "06:36", "12:38", "18:40")])
def test_when_it_gets_dark(monkeypatch, zone, day, utc, rise, noon, set_):
    monkeypatch.setenv("TZ", zone); H._place.cache_clear()
    try:
        at = lambda hm, later=0: AT.fromisoformat(f"{day}T{hm}").replace(tzinfo=datetime.timezone(Span(hours=utc))) + Span(minutes=later)
        assert abs(H.sun_height(at(rise)) + .83) < .15 and abs(H.sun_height(at(set_)) + .83) < .15                    # the middle of the sun is a little below the horizon when its edge goes
        assert not H.dark(at(noon)) and not H.dark(at(set_, 5)) and H.dark(at(set_, 40)) and H.dark(at(noon, 720))
    finally: H._place.cache_clear()


def test_the_seasons_on_the_other_half_of_the_earth():
    for land in ("AU", "NZ", "AR", "ZA", "BR", "KE", "TZ", "EC", "ID", "PG"): assert H.on("sun winter", 2027, land) == H.on("sun summer", 2027, "US"), land
    for land in ("US", "MX", "IN", "SG", "NG", "UG", ""): assert H.on("sun winter", 2027, land).month == 12, land


def test_the_moon_and_the_sun():
    assert [H.on("lunar new_year", y) for y in (2026, 2027, 2028, 2029, 2030)] == [Date(2026, 2, 17), Date(2027, 2, 6), Date(2028, 1, 26), Date(2029, 2, 13), Date(2030, 2, 3)]
    assert [H.animal(y) for y in (2024, 2025, 2026, 2027, 2028)] == ["dragon", "snake", "horse", "goat", "monkey"]
    assert all(len(v) == 35 for v in H.LUNAR.values())
    for y in range(2026, 2061):
        n, l = H.on("lunar new_year", y), H.on("lunar lanterns", y)
        assert (l - n).days == 14 and Date(y, 1, 21) <= n <= Date(y, 2, 20) and Date(y, 5, 27) <= H.on("lunar boats", y) <= Date(y, 6, 25) and Date(y, 9, 7) <= H.on("lunar moon", y) <= Date(y, 10, 8)
        assert (H.on("lunar moon", y) - n).days in (*range(219, 223), *range(248, 252)), y            # seven months and a half, with or without a leap month
    assert H.on("lunar moon", 2070) is None
    utc = lambda which, y: H.sun(which, y).astimezone(datetime.timezone.utc).replace(tzinfo=None)
    for which, want in {"december": AT(2026, 12, 21, 20, 50), "march": AT(2027, 3, 20, 20, 25), "june": AT(2027, 6, 21, 14, 11), "september": AT(2027, 9, 23, 6, 2)}.items():
        assert abs((utc(which, want.year) - want).total_seconds()) < 300, which


def test_every_feast_can_be_worked_out_and_says_something(tmp_path):
    ids = [f.id for f in H.FEASTS]; assert len(ids) == len(set(ids))
    for f in H.FEASTS:
        assert any(H.on(f.rule, y, "US") for y in range(2026, 2030)), f.id
        assert f.line.endswith((".", "!", "?")) and 20 < len(f.line) < 230 and "—" not in f.line + "".join(f.cards + f.soon), f.id
        assert not f.look or f.look in __import__("stasisark.feasts").feasts.LOOK or f.look == "christmas", f.id
        for h in f.hangs: assert isinstance(h, int) or H.on(h.removeprefix("next "), 2027), f.id
    for land, (rule, name, colours) in H.NATIONS.items(): assert H.on(rule, 2027) and len(colours.split()) == 3 and all(len(c) == 7 for c in colours.split()), land
    for y in range(2026, 2061):
        for land in ("US", "CA", "DE", "BR", ""):
            c = Calendar(ark(tmp_path, land)); kept = c.year(y); assert kept == sorted(kept, key=lambda k: k.date)
            assert not any("{" in k.line for k in kept)


def test_the_year_of_the_captain(tmp_path):
    c = Calendar(ark(tmp_path)); by = {k.feast.id: k.date for k in c.year(2027)}
    assert by["kings"] == Date(2027, 1, 3) and by["lunar"] == Date(2027, 2, 6) and by["valentines"] == Date(2027, 2, 14) and by["easter"] == Date(2027, 3, 28) and by["nation"] == Date(2027, 7, 4) and by["halloween"] == Date(2027, 10, 31) and by["thanks"] == Date(2027, 11, 25)
    assert "remembrance" not in by and "thanks_ca" not in by and "ark" in by and by["ark"] == Date(2027, 12, 23)
    assert "ark" not in {k.feast.id for k in c.year(2026)}                                                        # nobody has a birthday on the day they are born
    assert "a year ago" in next(k.line for k in c.year(2027) if k.feast.id == "ark") and "2 years ago" in next(k.line for k in c.year(2028) if k.feast.id == "ark")
    assert "Goat" in next(k.line for k in c.year(2027) if k.feast.id == "lunar") and "2032" in next(k.line for k in c.year(2028) if k.feast.id == "leap")
    assert {k.feast.id for k in Calendar(ark(tmp_path, "CA")).year(2027)} & {"remembrance", "thanks_ca", "thanks", "veterans"} == {"remembrance", "thanks_ca"}
    assert [k.feast.id for k in c.on(Date(2026, 12, 24))] == ["eve"] and c.on(Date(2027, 8, 3)) == []


def test_a_quiet_day_is_not_drowned_out(tmp_path):
    c = Calendar(ark(tmp_path)); assert [k.feast.id for k in c.on(Date(2026, 5, 25))] == ["memorial", "towel"]
    assert c.line(Date(2026, 5, 25)).startswith("Today is Memorial Day. ") and "It is also Towel Day. " in c.line(Date(2026, 5, 25))
    assert c.line(Date(2027, 1, 10)).startswith("Today is the Baptism of the Lord. ") and c.line(Date(2027, 11, 11)).startswith("Today is Saint Martin's Day. ")
    assert [next(k.name for k in Calendar(ark(tmp_path, l)).on(Date(2027, 9, 6))) for l in ("US", "CA")] == ["Labor Day", "Labour Day"]


def test_what_hangs_when(tmp_path):
    c = Calendar(ark(tmp_path)); at = lambda *a: c.dress(AT(*a))
    assert at(2026, 11, 28, 12)["looks"] == ["harvest"] or "christmas" not in at(2026, 11, 28, 12)["looks"]
    assert at(2026, 12, 6, 12)["looks"] == ["nicholas", "christmas"] and at(2026, 12, 13, 12)["looks"] == ["lucy", "christmas"] and at(2026, 12, 23, 12)["looks"] == ["christmas"]
    assert at(2026, 12, 23, 12)["snow"] and at(2026, 12, 31, 12)["looks"] == ["newyear", "christmas"] and at(2027, 1, 3, 12)["looks"] == ["kings", "christmas"]
    assert at(2027, 1, 10, 12)["looks"] == ["christmas"] and at(2027, 1, 11, 12)["looks"] == [] and "snow" not in at(2027, 1, 11, 12)
    assert at(2027, 2, 5, 12)["looks"] == ["lunar"] and at(2027, 2, 5, 12)["animal"] == "goat" and at(2027, 2, 9, 12)["looks"] == ["carnival"] and at(2027, 2, 14, 12)["looks"] == ["hearts"] and at(2027, 2, 19, 12)["looks"] == ["lunar"]
    assert at(2027, 3, 26, 12)["looks"] == [] and at(2027, 3, 28, 12)["looks"] == ["easter"] and at(2027, 4, 1, 12)["looks"] == ["fool"] and at(2027, 4, 5, 12)["looks"] == []
    assert at(2027, 7, 4, 12)["looks"] == ["fireworks"] and len(at(2027, 7, 4, 12)["colours"]) == 3 and at(2027, 10, 20, 12)["looks"] == ["halloween"] and at(2027, 11, 25, 12)["looks"] == ["harvest"]
    assert at(2027, 12, 23, 12)["looks"] == ["ark", "christmas"] and at(2027, 12, 23, 12)["name"] == "The Ark's birthday"


def test_the_sky_and_the_wise_men(tmp_path):
    c = Calendar(ark(tmp_path)); sky = lambda *a: c.sky(AT(*a))
    assert sky(2027, 1, 1, 0, 5) == "fireworks" and sky(2027, 1, 1, 0, 40) == "star" and sky(2026, 12, 24, 23) == "" and sky(2026, 12, 25, 0, 1) == "star" and sky(2027, 1, 4, 20) == ""
    assert sky(2027, 7, 4, 22) == "fireworks" and sky(2027, 7, 4, 12) == "" and sky(2027, 8, 12, 23) == "meteors" and sky(2027, 8, 13, 3) == "meteors" and sky(2027, 8, 13, 22) == ""
    walk = [c.wise_men(Date(2026, 12, 24) + Span(i)) for i in range(19)]
    assert walk[0] == "" and walk[1] == "bridge" and walk[9] == "garden" and walk[10] == "chapel" and walk[17] == "chapel" and walk[18] == "" and [r for i, r in enumerate(walk) if r and r != walk[i - 1]] == ["bridge", "library", "galley", "lounge", "garden", "chapel"]


def test_the_garden_keeps_the_captains_seasons(tmp_path):
    n, s = Calendar(ark(tmp_path, "US")), Calendar(ark(tmp_path, "NZ"))
    for m, a, b in ((1, "winter", "summer"), (4, "spring", "autumn"), (7, "summer", "winter"), (10, "autumn", "spring")): assert n.season(Date(2027, m, 15)) == a and s.season(Date(2027, m, 15)) == b
    assert not s.dress(AT(2026, 12, 24, 12)).get("snow") and H.on("sun winter", 2027, "NZ").month == 6


def test_days_of_their_own(tmp_path):
    a = ark(tmp_path); c = Calendar(a)
    c.add("gemma", "Gemma-chan's birthday", 2, 2, whom="gemma"); id = c.add("kimi", "Snail Appreciation Day", 5, 7, about="They carry everything themselves.")
    got = c.on(Date(2027, 2, 2)); assert got[0].name == "Gemma-chan's birthday" and got[0].feast.look == "birthday" and {k.feast.id for k in got} >= {"candlemas", "groundhog"}
    assert "birthday" in c.dress(AT(2027, 2, 2, 12))["looks"] and c.dress(AT(2027, 2, 2, 12))["name"] == "Gemma-chan's birthday"
    assert c.on(Date(2027, 5, 7))[0].line == "They carry everything themselves."
    c.add("gemma", "Gemma-chan's birthday", 3, 3, whom="gemma"); assert not any(k.feast.id.startswith("own") for k in c.on(Date(2027, 2, 2)))      # she thought better of it
    c.drop(id); assert c.on(Date(2027, 5, 7)) == []
    c.skip("fools"); assert c.on(Date(2027, 4, 1)) == [] and c.dress(AT(2027, 4, 1, 12))["looks"] == ["easter"]
    c.skip("fools", False); assert c.on(Date(2027, 4, 1))[0].feast.id == "fools"
    with pytest.raises(ValueError): c.add("gemma", "x", 6, 31)


def test_the_quiet_days_stay_quiet(tmp_path):
    c = Calendar(ark(tmp_path))
    for y in range(2026, 2050):
        for n in (1, 2, 3): assert all(k.feast.kind in ("church", "own") for k in c.on(H.easter(y) - Span(n)))
    assert c.cards(Date(2027, 3, 26)) == [] and any("egg" in x for x in c.cards(Date(2027, 3, 27)))


def test_what_is_said_before_and_on_the_day(tmp_path):
    c = Calendar(ark(tmp_path))
    assert any("Christmas is in 2 days" in x for x in c.cards(Date(2026, 12, 23))) and any("Christmas is tomorrow" in x for x in c.cards(Date(2026, 12, 24)))
    assert not any("{" in x for d in range(366) for x in c.cards(Date(2028, 1, 1) + Span(d)))
    assert c.line(Date(2026, 12, 25)).startswith("Today is Christmas. ") and c.line(Date(2027, 8, 3)) == ""


def test_a_card_only_names_what_there_is_aboard(tmp_path):
    tools.Toolbox(None); a = ark(tmp_path); Calendar(a).add("gemma", "Gemma-chan's birthday", 2, 2, whom="gemma")
    for f in Calendar(a).feasts() + list(H.FEASTS):
        for card in f.cards + f.soon:
            if not (m := re.search(r"\(([^()]*)\)$", card)): assert "(" not in card, card; continue
            said = m[1]
            if said.startswith("celebrate, do: "): assert said[15:] in feasts.DOINGS, card
            elif said.startswith("go to "): assert "cabin" in said or said[6:] in {name for name, _ in places.ROOMS.values()}, card
            else:
                for part in said.split(", "): assert part.split()[0] in tools.TOOLS, card
                if said.startswith("read_scripture "): assert scripture.look_up(said[15:]).text


def test_a_card_never_asks_for_what_is_not_open_yet(tmp_path, monkeypatch):
    for land in ("US", "CA"):
        a = ark(tmp_path, land); a.bus = SimpleNamespace(listen=lambda f: None); F = feasts.Feasts(a)
        for n in range(3 * 365):
            d = Date(2026, 12, 23) + Span(n); monkeypatch.setattr(feasts, "today", lambda: d)
            for card in F.calendar.cards(d):
                for what in re.findall(r"\(celebrate, do: (\w+)\)", card):
                    monkeypatch.setattr(feasts, "now", lambda: AT(d.year, d.month, d.day, 22 if what == "wish" else 10)); assert what in F.open(), (str(d), card)


@pytest.mark.parametrize("said, want", [("2 February", (2, 2)), ("Feb 2", (2, 2)), ("02-14", (2, 14)), ("1999-12-31", (12, 31)), ("the 3rd of October", (10, 3)), ("October 3rd", (10, 3)), ("31 June", None), ("soon", None), ("", None), ("29 feb", (2, 29))])
def test_dates_as_people_write_them(said, want): assert H.tidy_date(said) == want


def test_where_the_computer_stands(monkeypatch):
    H.land.cache_clear(); monkeypatch.setenv("TZ", "Europe/Berlin"); assert H.land() == "DE"
    H.land.cache_clear(); monkeypatch.setenv("TZ", "Pacific/Auckland"); assert H.land() == "NZ"
    H.land.cache_clear(); monkeypatch.setenv("TZ", "Nowhere/AtAll"); monkeypatch.setenv("LC_ALL", "fr_FR.UTF-8"); assert H.land() == "FR"
    H.land.cache_clear()
