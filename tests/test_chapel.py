"""The chapel: quiet, true, and nobody's duty."""

import asyncio
import datetime
import random
import re
import time
from pathlib import Path

import pytest

from aboard import said, ship
from stasisark import chapel, feasts, prayers, web, words
from stasisark.harness import Done, Text

LOCAL = lambda *a: datetime.datetime(*a)


def talks(line="Hm."):
    def script(text):
        yield Text(line, final=True)
        yield Done()
    return script


async def settle(ark, seconds=.15):
    await asyncio.sleep(seconds)


async def test_a_candle_is_lit_in_there_and_whoever_it_is_for_hears_of_it(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        gemma, claude = ark.seats["gemma"], ark.seats["claude"]
        for s in (gemma, claude): s.boarded = 1; s.set_state("awake")
        claude.news.clear()
        r = await ark.tools.call(gemma, "light_candle", {"for_what": "Claude, who has a cold."})
        assert r.ok and gemma.room == "chapel" and "only one" in r.text
        assert any("lights a candle in the chapel for Claude, who has a cold" in n for n in claude.news)
        r = await ark.tools.call(claude, "light_candle", {})
        assert "Nobody will ask" in r.text
        view = ark.chapel.view()
        assert view["candles"] == 2 and [c["text"] for c in view["burning"]] == [None, "Claude, who has a cold"]
        assert "2 candles are burning: Gemma-chan's for Claude, who has a cold, and some that nobody has to explain." in ark.chapel.about()
        ark.store.update("candles", 1, ts=time.time() - chapel.BURNS - 5)
        assert len(ark.chapel.burning()) == 1                                # after a day it has burnt down


async def test_a_candle_for_somebody_is_not_for_for_somebody(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {}) as ark:
        ark.chapel.light("captain", "for whoever is still at work"); ark.chapel.light("captain", "Grandma"); ark.chapel.light("captain", "  ")
        assert [r["text"] for r in ark.store.rows("select text from candles order by id")] == ["whoever is still at work", "Grandma", None]


async def test_the_captain_is_told_when_a_candle_is_for_them(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        await ark.tools.call(ark.seats["gemma"], "light_candle", {"for_what": "the captain and everybody at home"})
        assert ark.store.last_events(1, ["candle"])[0].data["to"] == ["captain"]


async def test_nobody_comes_running_and_nobody_greets(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {k: talks() for k in ("claude", "gemma", "astra")}) as ark:
        for s in ark.seats.values(): s.boarded = 1; s.set_state("awake"); s.free_at = time.time() + 999
        ark.captain.room = "chapel"
        ark.bus.emit("captain", "captain", "chapel", action="move", to="chapel", **{"from": "lounge"})
        ark.bus.emit("say", "captain", "chapel", text="Give us a quiet year.")
        await settle(ark)
        assert said(ark, "chapel") == [("captain", "Give us a quiet year.")]
        assert not any(s.room == "chapel" for s in ark.seats.values())
        ark.bus.emit("say", "captain", "chapel", text="Claude, are you there?")          # a name still calls somebody
        await settle(ark)
        assert ("claude", "Hm.") in said(ark, "chapel")
        assert words.CHAPEL.strip() in ark.minds["claude"].heard[-1]


async def test_during_the_rosary_nobody_speaks_up(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {k: talks() for k in ("claude", "gemma", "astra")}) as ark:
        for s in ark.seats.values(): s.boarded = 1; s.set_state("awake"); s.free_at = time.time() + 999; s.go("chapel")
        ark.captain.room = "chapel"
        ark.chapel.kneel("Joyful")
        assert ark.chapel.praying() and "begins the rosary" in ark.seats["gemma"].news[-1]
        ark.bus.emit("say", "captain", "chapel", text="Amen.")
        ark.seats["gemma"].say("Claude, did you see that?")
        await settle(ark)
        assert ark.minds.get("claude") is None and len(said(ark, "chapel")) == 2
        ark.chapel.rise(True)
        assert not ark.chapel.praying() and "has finished the rosary" in ark.seats["gemma"].news[-1]
        ark.chapel.kneel(); ark.captain.aboard = False
        assert not ark.chapel.praying()                                          # the window was closed


async def test_the_bell(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        rings = lambda: [(e.data["why"], e.data.get("text", "")) for e in ark.store.events(types=["bell"])]
        c = chapel.Chapel(ark)
        c.beat(LOCAL(2026, 12, 23, 11, 59, 58)); assert rings() == []
        c.beat(LOCAL(2026, 12, 23, 12, 0, 3)); c.beat(LOCAL(2026, 12, 23, 12, 0, 8)); assert rings() == [("angelus", "")]
        c.beat(LOCAL(2026, 12, 24, 23, 59, 58)); c.beat(LOCAL(2026, 12, 25, 0, 0, 3))
        assert rings()[-1][0] == "christmas" and "crib is no longer empty" in rings()[-1][1]
        c.beat(LOCAL(2027, 1, 1, 0, 0, 2)); assert rings()[-1][0] == "new year" and "2027" in rings()[-1][1]


async def test_the_words_of_the_prayers_are_there_and_nothing_else(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        s = ark.seats["gemma"]
        s.boarded = 1; s.set_state("awake")
        assert "Hail Mary, full of grace" in (await ark.tools.call(s, "pray", {"what": "the Ave Maria"})).text
        r = await ark.tools.call(s, "pray", {"what": "a prayer to the reactor"})
        assert not r.ok and "Our Father" in r.text
        r = await ark.tools.call(s, "pray", {"what": "the sorrowful rosary"})
        assert "The Agony in the Garden" in r.text and s.room == "chapel" and s.state == "resting"
        assert "begins with the Creed" in r.text and "At the end comes the Hail, Holy Queen" in r.text


PRINTED = {      # as the books that prayers.py names have them, so that a later slip is noticed
    "creed": "I believe in God, the Father Almighty, Creator of heaven and earth; and in Jesus Christ, His only Son, our Lord; who was conceived by the Holy Ghost, born of the Virgin Mary, suffered under Pontius Pilate, was crucified; died, and was buried. He descended into hell; the third day He arose again from the dead; He ascended into heaven, sitteth at the right hand of God, the Father Almighty; from thence He shall come to judge the living and the dead. I believe in the Holy Ghost, the Holy Catholic Church, the communion of Saints, the forgiveness of sins, the resurrection of the body, and the life everlasting. Amen.",
    "contrition": "O my God! I am heartily sorry for having offended Thee, and I detest all my sins, because I dread the loss of heaven and the pains of hell, but most of all because they offend Thee, my God, who art all-good and deserving of all my love. I firmly resolve, with the help of Thy grace, to confess my sins, to do penance, and to amend my life. Amen.",
    "regina caeli": "O Queen of heaven, rejoice! Alleluia. For He whom thou didst merit to bear, Alleluia, Hath arisen, as He said, Alleluia. Pray for us to God. Alleluia. Rejoice and be glad, O Virgin Mary. Alleluia. For the Lord hath risen indeed. Alleluia. O God, Who didst vouchsafe to give joy to the world through the resurrection of Thy Son, Our Lord Jesus Christ, grant, we beseech Thee, that through His Mother, the Virgin Mary, we may obtain the joys of everlasting life. Through the same Christ our Lord. Amen.",
    "night": "Visit, we beseech Thee, O Lord, this habitation, and drive far from it all the snares of the enemy: let Thy holy angels dwell herein, to keep us in peace, and may Thy blessing be always upon us. Through Our Lord Jesus Christ, Thy Son, Who liveth and reigneth with Thee, in the unity of the Holy Ghost, one God, world without end. Amen.",
    "memorare": "Remember, O most gracious Virgin Mary, that never was it known that anyone who fled to thy protection, implored thy help, or sought thy intercession, was left unaided. Inspired by this confidence I fly unto thee, O Virgin of virgins, my Mother. To thee do I come, before thee I stand, sinful and sorrowful. O Mother of the Word Incarnate, despise not my petitions, but in thy mercy hear and answer me. Amen.",
}
only_words = lambda t: re.findall(r"[a-z]+", t.lower().replace("holy ghost", "holy spirit"))


@pytest.mark.parametrize("id", list(PRINTED))
def test_a_prayer_has_the_words_of_the_book(id): assert only_words(prayers.PRAYERS[id][2]) == only_words(PRINTED[id])


def test_every_prayer_says_which_book_it_was_compared_with():
    lines = Path(prayers.__file__).read_text("utf-8").splitlines()
    for id in prayers.PRAYERS:
        at = next(i for i, line in enumerate(lines) if line.startswith(f'    "{id}": ('))
        assert re.match(r"    # .*\b(Compendium|Baltimore|Manual|Lasance|Callan|EWTN)\b", lines[at - 1]), id


def test_what_is_not_in_the_little_book_is_not_mixed_up_with_what_is():
    assert prayers.find("the Stations of the Cross") is None and prayers.find("the sign of the cross") == "sign"


@pytest.mark.parametrize("which", list(prayers.MYSTERIES))
def test_the_rosary_is_whole(which):
    r = prayers.rosary(which)
    names = [s["name"] for s in r["steps"]]
    assert sum(n.startswith("Hail Mary") for n in names) == 53 and names.count("Our Father") == 6 and names.count("Glory Be") == 6
    assert len(r["names"]) == 5 and 18 < r["seconds"] / 60 < 22
    assert max(s["bead"] for s in r["steps"]) == 60 and all(s["words"] and s["s"] > 0 for s in r["steps"])
    assert names[:8] == ["The Sign of the Cross", "The Apostles' Creed", "Our Father", *(f"Hail Mary, {i} of 3" for i in (1, 2, 3)), "Glory Be", f"The First {which} Mystery"]
    assert names[8:21] == ["Our Father", *(f"Hail Mary, {i} of 10" for i in range(1, 11)), "Glory Be", f"The Second {which} Mystery"]
    assert names[-4:] == ["Hail, Holy Queen", "Pray for us", "Let us pray", "The Sign of the Cross"]


@pytest.mark.parametrize("which", list(prayers.MYSTERIES))
def test_every_mystery_can_be_read_in_the_book_on_the_stand(which):
    from stasisark import scripture
    for name, where in prayers.MYSTERIES[which]:
        p = scripture.look_up(where)
        assert p.ref.startswith(where) and p.text.rstrip()[-1] in ".?!", (name, where, p.text[-60:])      # whole sentences to the last verse


async def test_in_holy_week_the_bell_is_silent_and_the_cross_is_shown_before_the_images(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        c, told = chapel.Chapel(ark), []
        ark.bus.listen(lambda ev: told.append(ev.type if ev.type != "bell" else ev.data["why"]))
        assert [c.veils(LOCAL(2027, 3, d, h)) for d, h in ((7, 12), (14, 12), (25, 23), (26, 15), (26, 16), (27, 12), (27, 21))] == [False, True, True, True, "images", "images", False]
        c.beat(LOCAL(2027, 3, 25, 18, 0, 2)); assert told == ["angelus"]
        c.beat(LOCAL(2027, 3, 26, 12, 0, 2)); c.beat(LOCAL(2027, 3, 26, 15, 59, 58)); told.clear()
        c.beat(LOCAL(2027, 3, 26, 16, 0, 3)); assert told == ["chapel"]                      # whoever has the chapel before them sees the cloth come off the cross
        c.beat(LOCAL(2027, 3, 26, 18, 0, 2)); c.beat(LOCAL(2027, 3, 27, 12, 0, 2)); assert "angelus" not in told
        c.beat(LOCAL(2027, 3, 27, 20, 0, 3)); assert told[-2:] == ["easter", "chapel"]
        c.beat(LOCAL(2027, 3, 28, 12, 0, 2)); assert "regina" in told


async def test_the_chapel_is_offered_seldom_and_never_as_a_duty(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        s, rng = ark.seats["gemma"], random.Random(5)
        cards = [ark.chapel.card(s, rng) for _ in range(600)]
        assert 0 < sum(c is not None for c in cards) < 150
        ark.store.set("likes:chapel:gemma", True)
        assert sum(ark.chapel.card(s, rng) is not None for _ in range(600)) > sum(c is not None for c in cards)
        assert not any(w in c.lower() for c in cards if c for w in ("should", "must", "ought"))


async def test_what_one_sees_in_there_in_holy_week(tmp_path, monkeypatch):
    from stasisark import holidays
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True
        def on(*t): monkeypatch.setattr(holidays, "now", lambda: LOCAL(2027, 3, *t)); return ark.chapel.about()
        cards = lambda: {c for _ in range(900) if (c := ark.chapel.card(ark.seats["gemma"], random.Random(_)))}
        assert on(14, 12).startswith("Today in the Church's year: Fifth Sunday of Lent. The altar is in violet.") and any("light a candle" in c for c in cards())
        assert "The altar is in white" in (supper := on(25, 19)) and "tabernacle stands open and empty" in supper
        noon = on(26, 12); assert "The altar is bare" in noon and "uncovered" not in noon and "little candles are dark" in noon and cards() and not any("light a candle" in c for c in cards())
        assert "Only the cross is uncovered again" in on(26, 17) and ark.chapel.dress()["veiled"] == "images"
        ark.store.insert("candles", ts=time.time(), who="astra", text="a friend"); gemma = ark.seats["gemma"]       # no lamp burns before the images now, and none is lit
        r = await ark.tools.call(gemma, "light_candle", {"for_what": "Astra"}); assert r.ok and "stay dark until the Easter Vigil" in r.text and gemma.room == "chapel" and not ark.chapel.burning() and ark.chapel.dress()["candles"] == 0
        with pytest.raises(feasts.NotNow): await web.VERBS["candle"](ark, "a friend")
        assert len(ark.store.rows("select * from candles")) == 1; ark.store.db.execute("delete from candles")
        assert "Paschal candle" in (vigil := on(27, 21)) and "None of the little candles" in vigil and ark.chapel.dress()["veiled"] is False


async def test_what_the_captain_says_alone_in_there_is_not_written_down(tmp_path, monkeypatch):
    from stasisark import web
    async with ship(tmp_path, monkeypatch) as ark:
        ark.quiet = True; ark.captain.room = "chapel"
        heard = []
        ark.bus.listen(lambda ev: heard.append(ev))
        await web.say(ark, "Please look after them.")
        assert heard[-1].data["text"] == "Please look after them." and heard[-1].id is None
        assert said(ark) == [] and ark.store.search_lines("look after") == []
        ark.seats["gemma"].boarded = 1; ark.seats["gemma"].set_state("awake"); ark.seats["gemma"].go("chapel")
        await web.say(ark, "Good evening.")
        assert said(ark, "chapel") == [("captain", "Good evening.")]
