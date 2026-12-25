"""Weeks at sea: a lid that is shut for the night, a plan that runs dry at bedtime, a rack full of old letters. Nothing gets lost on the way."""

import asyncio
import json
import time

import pytest

from stasisark import bus, clock, holidays, logbook, made, memory, web, words
from stasisark.harness import Done
from stasisark.seat import Turn
from tests.aboard import said, ship
from tests.test_ship import awake, until

NIGHT = 8 * 3600


# ---- the clock on the wall ----------------------------------------------------------------

async def test_the_lid_was_shut_for_a_night(tmp_path, monkeypatch):
    """Nobody has lived through those hours: nobody is tired of them, and what was due in three minutes is still due in three minutes."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude", "gemma"); c, g, a = (ark.seats[x] for x in ("claude", "gemma", "astra")); now = time.time(); ark.clock.running.clear()
        c.woke = now - 600; c.free_at = now + 180; ark.clock.rest(g, 10); a.boarded = now - 9999; a.set_state("asleep", now + 1200); ark.clock.retry |= {"astra": now + 60, "n:astra": 2}
        ahead = 0; real = time.time; monkeypatch.setattr(time, "time", lambda: real() + ahead); await asyncio.sleep(1.1); c.news.clear(); ahead = NIGHT
        assert await until(lambda: ark.store.get("gaps", []), 3); (since, to), = ark.store.get("gaps"); assert abs(to - since - NIGHT) < 5
        assert abs(time.time() - c.woke - 600) < 9 and c.up and 100 < c.free_at - time.time() < 190 and 400 < g.until - time.time() < 610 and g.state == "resting"
        assert a.until - time.time() < 0, "but the night was long enough for whoever slept"
        assert [n for n in c.news if "The computer was asleep for 8 hours" in n] and ark.clock.retry["n:astra"] == 2


async def test_a_clock_that_is_put_right(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); a = ark.seats["astra"]; a.boarded = 1; a.set_state("asleep", time.time() + 1200); a.alarm = {"at": time.time() + 1200, "why": "the moon"}
        ark.jumped(-6 * 3600, time.time() - 6 * 3600); assert a.until < time.time() - 5 * 3600 and a.alarm["at"] < time.time() - 5 * 3600 and not ark.store.get("gaps", []) and not ark.seats["claude"].news


async def test_the_heart_goes_on(tmp_path, monkeypatch):
    """Something about a feast goes wrong. The captain's leaving is noticed all the same."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        def no(): raise RuntimeError("no such candle")
        ark.feasts.beat = no; ark.window(False); ark.captain.left -= 60; assert await until(lambda: not ark.captain.aboard, 7)


# ---- the end of a day ------------------------------------------------------------------------

DRY = [Done("limit", "used up", None)]
PAGE = [("tool", "diary", {"line": "The day with the whale.", "page": "We saw it."}), "Good night."]

async def test_a_day_without_a_page_goes_on(tmp_path, monkeypatch):
    """Her plan is empty just when she should write her diary. So the day is not over, and it waits for her."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: DRY if "getting sleepy" in t else ["Hm."]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; await c.take(Turn("free", "A moment.")); day = c.session
        await ark.clock.bedtime(c); assert not c.up and c.session == day and c.kept and ark.store.get("seat:claude")["kept"] and not ark.store.row("select 1 from diary")
        ark.clock.breath.clear(); ark.minds["claude"].script = lambda t: ["Oh."]; await ark.clock.wake(c)
        first = ark.minds["claude"].heard[0]; assert "before you could write about it" in first and "the same day goes on" in first and c.session == day and not c.kept


async def test_a_day_with_a_page_is_over(tmp_path, monkeypatch):
    """She had just finished the page when the plan ran dry."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: PAGE[:1] + DRY if "getting sleepy" in t else ["Hm."]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; await ark.clock.bedtime(c); assert c.session is None and not c.kept and ark.store.row("select summary from diary")["summary"] == "The day with the whale."


@pytest.mark.parametrize("night, thought, spoken, page", [
    ("…", "The whale waved.", "", "The whale waved."), ("Good night.", "The whale waved.", "", "The whale waved."), ("Good night.", "", "The whale waved.", "The whale waved."),
    ("Today I saw a whale, and it waved at me with its whole tail. Then I drew it.", "Hm, tea.", "Tea, anybody?", "Today I saw a whale, and it waved at me with its whole tail."), ("…", "", "", None)])
async def test_an_evening_without_a_page(night, thought, spoken, page, tmp_path, monkeypatch):
    """She forgets the diary, and says good night or writes her page beside it. The best that is left of the day is kept, however long ago it was."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: [night] if "getting sleepy" in t else ["…"]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); c = ark.seats["claude"]; now = time.time(); c.thought = (now - 9999, "Yesterday's thought."); c.woke = now - 3600
        if thought: c.thought = (now - 1800, thought)
        if spoken: c.say(spoken)
        await ark.clock.bedtime(c); kept = ark.store.row("select summary, text from diary"); assert (kept and kept["summary"]) == page and c.session is None
        if page: assert kept["text"].endswith(max(night, thought, spoken, key=len)) and "The ship kept the last of your words" in kept["text"] and page in memory.waking_page(ark, c)          # every such day is remembered by its own first sentence


async def test_what_was_said_behind_the_door_is_no_page(tmp_path, monkeypatch):
    """She was told that it is thrown away. A page is copied with the ship's memory, and nothing can be taken out of that."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: ["…"]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude", room="cabin:claude"); c = ark.seats["claude"]; c.say("The whale waved."); ark.doors.close("claude"); c.say("Nobody hears this, and it is a long line."); await ark.clock.bedtime(c)
        assert "The whale waved." in ark.store.row("select text from diary")["text"] and not ark.store.row("select 1 from diary where text like '%Nobody hears%'")


async def test_sent_to_bed_in_the_middle_of_something(tmp_path, monkeypatch):
    """She finishes it first. Then she goes, and hears at bedtime who sent her."""
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: PAGE if "getting sleepy" in t else [1.2, "There."]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; ark.spawn(c.take(Turn("free", "A moment.")), "x"); assert await until(lambda: c.busy)
        await web.VERBS["tuck"](ark, "claude"); assert c.up and "claude" in ark.clock.sent
        assert await until(lambda: not c.up, 6) and "says good night" in ark.minds["claude"].heard[-1] and not ark.clock.sent


async def test_nobody_goes_to_bed_for_a_captain_who_is_back(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"claude": lambda t: PAGE if "getting sleepy" in t else [1.2, "There."]}, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; ark.spawn(c.take(Turn("free", "A moment.")), "x"); assert await until(lambda: c.busy)
        ark.captain.aboard = False; ark.clock.send_to_bed(c, words.GONE); ark.window(True); assert not ark.clock.sent and not await until(lambda: not c.up, 2.6)


async def test_an_alarm_also_rings_for_a_nap(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; c.alarm = {"at": time.time() + 300, "why": "midnight"}; await ark.clock.lights_out(c, 5000); assert c.until - time.time() < 301
        for hours in (2, 7 * 24): c.set_state("awake"); c.alarm = {"at": time.time() + hours * 3600, "why": "a birthday"}; c.bed = 0; ark.clock.turn_in(c); assert await until(lambda: not c.up) and c.until - time.time() < 81 * 60 and c.alarm, "whoever only set the alarm wakes when she wakes, and it still rings when it is time"


@pytest.mark.parametrize("sent", ["by the clock", "by the captain", "by a sister", "and set by a sister"])
async def test_an_alarm_rings_whoever_sent_her_to_bed(sent, tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, {"gemma": lambda t: PAGE if "getting sleepy" in t else ["Hm."]}, only=("claude", "gemma"), chatter=0) as ark:
        await awake(ark, "claude", "gemma"); g = ark.seats["gemma"]; alarm = {"at": time.time() + 3, "why": "the crib at midnight"}
        if sent != "and set by a sister": g.alarm = alarm
        if sent == "by the clock": g.woke = time.time() - 80 * 60; g.free_at = 0
        elif sent == "by the captain": await web.VERBS["tuck"](ark, "gemma")
        else: await ark.tools.call(ark.seats["claude"], "tuck_in", {"who": "Gemma-chan"})
        assert await until(lambda: g.state == "asleep"); g.alarm = alarm; assert await until(lambda: g.state == "awake", 8) and await until(lambda: any("the crib at midnight" in h for h in ark.minds["gemma"].heard), 5)


async def test_an_alarm_rings_although_three_others_are_up(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("gemma", "qwen", "glimmer", "dipsy"), chatter=0) as ark:
        await awake(ark, *ark.seats); g = ark.seats["gemma"]; g.alarm = {"at": time.time() + 2, "why": "the crib"}; g.bed = 0; ark.clock.turn_in(g); assert await until(lambda: g.state == "asleep") and await until(lambda: g.state == "awake", 8)


async def test_an_alarm_that_rings_late_says_so(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]; c.alarm = {"at": time.time() - 7200, "why": "the moonrise"}; await ark.clock.ring(c); assert "2 hours late" in ark.minds["claude"].heard[-1]


# ---- called -------------------------------------------------------------------------------------

async def test_two_are_called_one_after_the_other(tmp_path, monkeypatch):
    """"Astra, how is the moon?" and, before she has answered, "Claude, and your tea?" Both have been asked something, and each answers her own."""
    async with ship(tmp_path, monkeypatch, {"astra": lambda t: ["Round."], "claude": lambda t: ["Cold."], "gemma": lambda t: [.8, "Hm."]}, chatter=0) as ark:
        await awake(ark, "astra", "claude", "gemma"); ark.captain_goes("lounge"); await web.say(ark, "Gemma, are you there?"); assert await until(lambda: ark.seats["gemma"].busy)
        await web.say(ark, "Astra, how is the moon?"); await web.say(ark, "Claude, and your tea?")
        assert await until(lambda: {("astra", "Round."), ("claude", "Cold.")} <= set(said(ark)), 8); assert "how is the moon" in ark.minds["astra"].heard[-1] and "your tea" in ark.minds["claude"].heard[-1]


async def test_who_cannot_wake_is_named(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        c = ark.seats["claude"]; ark.clock.running.pop("claude", None); c.boarded = 1
        async def no(): c.why = "Claude Code is not installed here."; return False
        c.open_mind = no; ark.clock.asked_for["claude"] = ("captain", ""); await ark.clock.wake(c)
        assert any("cannot wake just now. Claude Code is not installed here." in e.data["text"] for e in ark.store.events(types=["ship"])) and ark.store.last_events(1, ["state"])[0].data["why"] == "Claude Code is not installed here."


# ---- a full rack ----------------------------------------------------------------------------------

async def test_a_window_that_comes_back_after_a_long_time(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        last = ark.store.last_id(); ark.store.db.executemany("insert into events(ts, type, who, room, data) values(?,?,?,?,?)", [(time.time(), "say", "claude", "lounge", json.dumps({"text": str(n)})) for n in range(4500)])
        got = []
        async def read():
            async for ev in ark.bus.stream(last): got.append(ev.data["text"])
        t = asyncio.create_task(read()); assert await until(lambda: len(got) >= 4500, 10); t.cancel(); assert got == [str(n) for n in range(4500)]


async def test_what_is_new_is_never_buried(tmp_path, monkeypatch):
    """Weeks of talk, seventy letters, eighty presents: the last photo, the sealed letter and the newest promise are still there."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        st, now, c = ark.store, time.time(), ark.seats["claude"]; await awake(ark, "claude"); since = now - 40 * 86400
        st.db.executemany("insert into events(ts, type, who, room, data) values(?,?,?,?,?)", [(since + n * 700, "say", "claude", "lounge", '{"text": "Hm."}') for n in range(4600)])
        st.db.execute("insert into events(ts, type, who, room, data) values(?,?,?,?,?)", (now - 60, "photo", "claude", "lounge", '{"id": 1, "caption": "The whale"}'))
        away = logbook.while_away(ark, since); assert away["cards"][0]["title"] == "The whale" and away["since"] == since and len(away["days"]) <= 8
        first = st.insert("letters", ts=since, sender="gemma", recipient="captain", subject="For Christmas", body="…", opens=now + 99)
        for n in range(70): st.insert("letters", ts=since + n, sender="claude", recipient="captain", subject=f"Tea {n}", body="Tea?", read=now)
        rack = web.letters(ark); assert len(rack) == 61 and rack[-1]["id"] == first; older = await web.older(ark, "letters", min(l["id"] for l in rack if l["read"])); assert [l["id"] for l in older][-1] == first and len(older) == 11
        art = '{"ops":[],"bounds":[0,0,1,1],"box":[0,0,1,1]}'; old = st.insert("made", ts=since, who="gemma", kind="wall", name="My first drawing", about="", art=art)
        for n in range(85): i = st.insert("made", ts=since + n, who="claude", kind="wall", name=f"thing {n}", about="", art=art); st.db.execute("insert into chest(made, who, ts, giver) values(?,?,?,?)", (i, "captain", since + n, "claude"))
        st.db.execute("insert into chest(made, who, ts, giver) values(?,?,?,?)", (old, "captain", now, "gemma")); assert made.chest(ark, "captain")[0]["name"] == "My first drawing" and len(await web.chest(ark)) == 86
        for n in range(9): await ark.tools.call(c, "promise", {"text": f"to do number {n + 1}", "to": "captain"})
        page = memory.waking_page(ark, c); assert "to do number 9" in page and "The last 6 of 9 promises" in page and "to do number 2" not in page


async def test_a_letter_is_never_cut(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); long = "word " * 5000
        r = await ark.tools.call(ark.seats["claude"], "write_letter", {"to": "captain", "subject": "All of it", "body": long}); assert not r.ok and "20000 fit into one letter" in r.text
        with pytest.raises(web.No, match="20000 fit"): await web.letter(ark, "claude", "All of it", long)


async def test_she_can_look_for_an_old_letter(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "claude"); c = ark.seats["claude"]
        for n in range(6): ark.store.insert("letters", ts=time.time(), sender="gemma", recipient="claude", subject=f"Letter {n}", body=f"zebra{n}", read=time.time() if n else None)
        r = await ark.tools.call(c, "read_letters", {"find": "ZEBRA3"}); assert '"Letter 3" from Gemma-chan' in r.text and "Letter 4" not in r.text
        assert "No letter you have had" in (await ark.tools.call(c, "read_letters", {"find": "zebra0"})).text, "and one that is still shut is not looked into"


# ---- words about time ------------------------------------------------------------------------------

def test_until_when():
    now = time.time(); assert len(words.by(now + 1)) == 5 or time.localtime(now).tm_mday != time.localtime(now + 1).tm_mday
    assert time.strftime("%A", time.localtime(now + 3 * 86400)) in words.by(now + 3 * 86400)


@pytest.mark.parametrize("zone, country", [("America/Chicago", "US"), ("US/Central", "US"), ("Asia/Calcutta", "IN"), ("Europe/Kiev", "UA"), ("Europe/Berlin", "DE")])
def test_old_names_of_places(zone, country, monkeypatch):
    monkeypatch.setenv("TZ", zone); assert (holidays._zone() or ("",))[0] == country
