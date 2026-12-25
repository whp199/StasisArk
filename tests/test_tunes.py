"""The music box: how a tune is read, what is in the box, what belongs to which day, and how it sounds."""

from __future__ import annotations

import array
import cmath
import datetime
import json
import math
import random
import shutil
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path

import pytest

from aboard import ship
from stasisark import holidays, logbook, radio as R, tunes as T
from stasisark.tools import Oops

TOP = "M:3/4 L:1/4 K:G Q:90\n"
SNOW = "M:2/4 L:1/8 K:C Q:100\n\"C\"E2 G2 | \"F\"A2 c2 | \"G\"BAGF | \"C\"E4 |]"
REAL = time.time
TUNES_FOR_ANY_DAY = [t for t in T.TUNES if t.quiet]


@pytest.fixture
def clock(monkeypatch):
    """clock(2026, 12, 24, 20) turns every clock aboard."""
    off = [0.0]
    monkeypatch.setattr(time, "time", lambda: REAL() + off[0]); monkeypatch.setattr(holidays, "AHEAD", datetime.timedelta())
    def turn(*a): off[0] = datetime.datetime(*a).timestamp() - REAL()
    return turn


def told(text: str, *, top=TOP) -> list[str]:
    """'G:1/4' for every note of the tune: which tooth, and how long."""
    s = T.read(top + text); return [f"{T.letter(n.pitch, s.flat)}:{n.long}" for n in s.notes if n.part == 0 and not n.ahead]


# ---- reading ------------------------------------------------------------------------------------
def test_notes_lengths_and_rests():
    assert told("G A/ B/ c | d>e d | z g2 | G,3 | C'/D/ e'2 |", top="M:3/4 L:1/4 K:C Q:90\n") == ["G:1/4", "A:1/8", "B:1/8", "c:1/4", "d:3/8", "e:1/8", "d:1/4", "g:1/2", "G,:3/4", "c:1/8", "D:1/8", "e':1/2"]
    assert told("(3GAB c | (3G/A/B/ c d |") == ["G:1/6", "A:1/6", "B:1/6", "c:1/4", "G:1/12", "A:1/12", "B:1/12", "c:1/4", "d:1/4"]
    s = T.read(TOP + "D | G2 A | B3- | B2 |]"); assert s.pickup == F(1, 4) and s.bars == 3 and s.notes[-1].long == F(5, 4) and [n.at for n in s.notes] == [0, F(1, 4), F(3, 4), 1]
    assert s.seconds == pytest.approx(9 * 60 / 90) and not s.uneven
    s = T.read(TOP + "[GB]2 {Bc}d | G3 |]"); assert [(n.pitch, n.ahead) for n in s.notes if n.at == F(1, 2)] == [(71, 2), (72, 1), (74, 0)] and [n.pitch for n in s.top()] == [71, 74, 67]


def test_sharps_and_flats_hold_until_the_bar_line():
    assert told("F ^F =F | F f ^G | G2 _B | B3 |") == ["F sharp:1/4", "F sharp:1/4", "F:1/4", "F sharp:1/4", "f sharp:1/4", "G sharp:1/4", "G:1/2", "A sharp:1/4", "B:3/4"]
    assert told("B2 E | A3 |", top="M:3/4 L:1/4 K:Bb Q:90\n") == ["B flat:1/2", "E flat:1/4", "A:3/4"]
    assert told("^F3- | F2 F |", top="M:3/4 L:1/4 K:C Q:90\n") == ["F sharp:5/4", "F:1/4"], "a note that is tied over the line stays what it was"
    for key, sharps in {"K:D dorian": "", "K:Am": "", "K:F#m": "FCG", "K:Eb": "", "K:E mixolydian": "FCG"}.items(): assert {n for n in "FCGDAEB" if T.read(f"M:4/4 L:1/4 {key}\n{n}4 |").notes[0].pitch - 60 - T.STEPS[n] == 1} == {*sharps}, key


def test_what_is_played_twice():
    tune = lambda text: [T.letter(n.pitch) for n in T.read("M:1/4 L:1/4 K:C\n" + text).notes]
    assert tune("|: C | D :| E |]") == [*"CDCDE"] and tune("C | D :| E | F :| G |]") == [*"CDCDEFEFG"] and tune("|: C :: D :|") == [*"CCDD"]
    assert tune("|: C | D |1 E :|2 F | G |]") == [*"CDECDFG"]
    s = T.read("M:3/4 L:1/4 K:C\n|: G | C D E | F2 :| G | c3 |]"); assert s.uneven == [] and s.bars == 5 and [n.at for n in s.notes if n.pitch == 67] == [0, F(3, 2), 3], "a bar may be cut in two by the sign"
    assert T.read("M:3/4 L:1/4 K:C\n|: C D E | F2 :| G A B | c3 |]").uneven, "and if the other half is missing, somebody hears it"


def test_a_second_voice_and_broken_chords():
    s = T.read("M:2/4 L:1/4 K:C Q:60\nV:1\nc d | e2 |]\nV:2\nC,2 | C, G, |]"); assert [(T.letter(n.pitch), n.part) for n in s.notes if n.part] == [("C,", 1), ("C,", 1), ("G,", 1)] and "second voice" in T.look(s)
    s = T.read('M:3/4 L:1/4 K:G Q:120\n"G"d3 | "D7"c3 | "NC"B3 |]'); under = [n for n in s.notes if n.part == 2]
    assert [T.letter(n.pitch) for n in under] == ["G,,", "D,", "B,", "D,", "C", "F sharp"] and [n.at for n in under] == [F(k, 4) for k in range(6)] and max(n.pitch for n in under) < min(n.pitch for n in s.top())
    assert T.chord("Am/C") == (0, (4, 9)) and T.chord("Bb") == (10, (4, 7)) and T.chord("H") is None and T.chord("N.C.") == ()
    first = T.read('M:3/4 L:1/4 K:C Q:90\n"C"G3 | "C"G3 |]'); under = [n.at for n in first.notes if n.part == 2]; assert under[0] == 0 and len(under) == 12 and sum(a < F(3, 4) for a in under) == 6, "the chord at the very beginning counts as well"


@pytest.mark.parametrize("text, says", [
    (TOP + "G A B | c d | e f g |", "Bar 2 (c d) is 2 quarters long, and a bar of 3/4 holds 3."), (TOP + "G A B c | d3 |", "Bar 1 (G A B c) is 4 quarters long"), (TOP + "G3 | G A/ | B3 |", "Bar 2 (G A/) is 3 eighths long, and a bar of 3/4 holds 6."),
    (TOP + "G A H |", "Bar 1 (G A H): I cannot read \"H\" there. The notes are"), (TOP + "G A B# |", "A sharp stands before its note: ^F."), (TOP + "G 2A B |", "A number stands after its note"), (TOP + "G A B & c |", "A second voice begins with V:2"),
    (TOP + "\"Gx\"G3 |", "I do not know the chord \"Gx\""), (TOP + "C,, D E |", "C,, is too low for the comb"), (TOP + "g'3 |", "g' is too high"), (TOP + "(3G A | B3 |", "fewer notes after the bracket"), (TOP + "G A> | B3 |", "After > or <"),
    ("M:3/4 K:H\nC", "I cannot read K:H. A key looks like"), ("M:waltz\nC", "I cannot read M:waltz. The metre looks like"), ("M:3/4 Q:900\nC", "It turns the cylinder at 30 to 240"), (TOP + "G3 |\nM:4/4\nG4 |", "keeps one metre"), (TOP + "V:1\nG3 | G3 |\nV:2\nG,3 |", "Voice 2 ends after 1 of 2 bars"),
    ("", "There is not one note in that."), ("M:3/4", "There is not one note in that."), (TOP + "x" * 7000, "7,021 characters long"), (TOP + "G A", "does not even fill one bar of 3/4"), (TOP + "V:1\nz3 |\nV:2\nG,3 |", "The first voice is the tune, and there is not one note in it.")])
def test_what_is_wrong_is_said_in_a_sentence(text, says):
    with pytest.raises(T.NotATune) as e: T.read(text)
    assert says in str(e.value) and str(e.value).endswith((".", "?"))


def test_nonsense_gets_a_short_sentence_and_never_a_crash():
    r = random.Random(8); bits = ["|", "|:", ":|", "::", "|1", ":|2", "[", "]", "(3", "(9", ">", "<<", "-", "z", "Z4", "{Bc}", "}", '"', '"G"', '"^up"', "^", "_", "=", "'", ",", "/", "3/2", "0", "9" * 5000, "\n", " ", "%", "V:2\n", "K:Gbm", "M:0/4", "M:99/8", "L:1/0", "L:1", "Q:0", "T:x", "!p!", "&", "\0", "ö", *"CDEFGABcdefg" * 3]
    for _ in range(1500):
        s = "".join(r.choice(bits) for _ in range(r.randint(1, 40))) if r.random() < .5 else (t := r.choice(T.TUNES).notes)[:(i := r.randrange(len(t)))] + r.choice(bits) + t[i + r.randint(0, 3):]
        try: x = T.read(s); assert x.pins() and x.bars and T.look(x)
        except T.NotATune as e: assert len(str(e)) < 400 and str(e)[-1] in ".?", e


def test_the_cylinder_has_room_for_so_much():
    bar = "GABc dedc | "; assert len(T.read("M:4/4 L:1/8 K:G Q:120\n" + bar * 50).notes) == 400
    with pytest.raises(T.NotATune, match="408 notes when the repeats are played, and the cylinder has room for 400"): T.read("M:4/4 L:1/8 K:G Q:120\n" + bar * 51)
    with pytest.raises(T.NotATune, match="416 notes"): T.read("M:4/4 L:1/8 K:G Q:120\n|: " + bar * 26 + ":|")
    assert T.read("M:4/4 L:1/1 K:G Q:60\n" + "G | " * 45).seconds == 180
    with pytest.raises(T.NotATune, match="lasts 184 seconds, and the spring runs for 180"): T.read("M:4/4 L:1/1 K:G Q:60\n" + "G | " * 46)


# ---- what is in the box -----------------------------------------------------------------------------
def test_every_tune_is_one():
    feasts = {f.id for f in holidays.FEASTS} | {"birthday", "ark"}; assert len(T.TUNES) >= 30 and len(T.BY_ID) == len(T.TUNES) == len({t.name for t in T.TUNES})
    for t in T.TUNES:
        s = t.score; assert not s.uneven and s.bars >= 8, (t.id, s.uneven)
        assert all(T.LOW <= n.pitch <= T.HIGH for n in s.notes) and sum(n.part < 2 for n in s.notes) <= T.PINS and 10 < s.seconds < 75, t.id
        assert t.by and t.checked and t.group in T.GROUPS and {f for f in t.feasts if not f.startswith("nation:")} <= feasts and all(f[7:] in holidays.NATIONS for f in t.feasts if f.startswith("nation:")), t.id
        tune = [n for n in s.notes if not n.part and not n.ahead]; assert not [n for n in s.notes if n.part == 2 and any(m.at <= n.at < m.at + m.long and m.pitch <= n.pitch for m in tune)], f"{t.id}: a chord covers the tune"
        pins = s.pins(); assert pins == sorted(pins) and pins[0][0] == 0 and all(T.LOW + 12 <= p <= T.HIGH + 12 and 0 < force <= 1 for _, p, force in pins)
        assert (s.top()[-1].pitch - s.home) % 12 in (0, 3, 4, 7), f"{t.id} does not come home"


def test_everybody_knows_how_they_begin():
    begins = {"silent_night": "G A G E", "adeste": "G G D G A D", "joy": "d c B A G F E D", "jingle_bells": "D B A G D", "auld_lang_syne": "C F F F A G F G A", "birthday": "C C D C F E", "twinkle": "C C G G A A G", "ode_to_joy": "B B c d d c B A G G A B B A", "greensleeves": "A c d e f e d B",
              "fur_elise": "e d e d e B d c A", "easter_hymn": "C E G C F A A G", "drunken_sailor": "A A A A A A A D F A", "yankee_doodle": "d d e f d f e A", "amazing_grace": "D G B G B A G E D", "lullaby": "G G B G G B", "mountain_king": "B,, C, D, E, F, D, F, F, C, F, E, C, E,", "danse_macabre": "D D D D D D D D D D D D G B G A B"}
    for id, notes in begins.items(): s = T.BY_ID[id].score; assert [T.letter(n.pitch, s.flat).split()[0] for n in s.top()][:len(notes.split())] == notes.split(), id


def test_how_a_tune_looks_in_words():
    said = T.look(T.read(T.EXAMPLE)); assert said.startswith("8 bars in G major, 3/4, with a pickup, 16 seconds, 19 notes from D to e, ") and "In lines of four bars it goes A B" in said and "ends at home, on G" in said and "Broken chords" in said
    steps = T.look(T.read("M:4/4 L:1/4 K:C Q:120\nC D E F | G F E D | C4 |]")); assert "all steps" in steps and "leap is" not in steps and "It begins at home and ends at home, on C." in steps
    assert "mostly leaps" in T.look(T.read("M:4/4 L:1/4 K:C Q:120\nC G c G | C G c G |]")) and "an octave" in T.look(T.read("M:4/4 L:1/4 K:C\nC c C c |]"))
    for t in T.TUNES: assert t.score.metre in (words := T.look(t.score)) and "\u2014" not in words
    assert "from very low B to b" in T.look(T.BY_ID["mountain_king"].score) and "from low A sharp to g" in T.look(T.BY_ID["over_the_waves"].score) and "to high e" in T.look(T.BY_ID["fur_elise"].score)
    assert "on B flat" in T.look(T.BY_ID["santa_lucia"].score) and "It goes A A" not in T.look(T.BY_ID["birthday"].score)


# ---- which tune, and when -----------------------------------------------------------------------------
def ids(tunes): return [t.id for t in tunes]


async def test_what_fits_the_day(tmp_path, monkeypatch, clock):
    async with ship(tmp_path, monkeypatch, country="US") as ark:
        def on(*d): clock(*d); return ids(T.today(ark)[0]), {*ids(T.today(ark)[1])}, ids(T.programme(ark, seed=3))
        day, near, box = on(2026, 12, 24, 20); assert day == ["silent_night"] == box[:1] and {"adeste", "rose", "emmanuel"} <= near and "auld_lang_syne" not in box
        day, near, box = on(2026, 12, 25, 9); assert day[0] == "silent_night" and len(day) > 10 and "emmanuel" not in box, "Advent is over"
        day, near, box = on(2026, 12, 31, 23); assert box[0] == "auld_lang_syne" and "deck_the_halls" in day and "silent_night" in near
        assert on(2027, 3, 28, 9)[2][0] == "easter_hymn" and "easter_hymn" in on(2027, 3, 31, 9)[1] and on(2027, 10, 31, 20)[0] == ["mountain_king", "danse_macabre"] and on(2027, 7, 4, 20)[0] == ["yankee_doodle"] and on(2027, 11, 11, 18)[0] == ["lantern", "amazing_grace"]
        day, near, box = on(2027, 6, 3, 9); assert not day and not near and {*box} == {t.id for t in TUNES_FOR_ANY_DAY} and box != ids(T.programme(ark, seed=4)), "an ordinary day has the quiet ones, in some order"
        ark.feasts.calendar.add("gemma", "Claude's birthday", 6, 3, whom="claude"); ark.feasts.calendar.add("gemma", "The day of the lemon tree", 6, 4)
        day, near, box = on(2027, 6, 3, 9); assert day == ["birthday"] and [i for i, t in enumerate(box) if t == "birthday"] == [0, 5, 10], "and it comes back after every four others"
        assert on(2027, 6, 4, 9)[0] == []
        clock(2027, 6, 3, 9); assert ids(T.programme(ark, "lullaby", 3))[:2] == ["lullaby", "birthday"] and ids(T.programme(ark, "lullaby", 3)).count("lullaby") == 1
        t, _ = T.save(ark, "gemma", "Snow on the Dome", SNOW); assert t.id in ids(T.programme(ark, seed=3)) and t.id in ids(T.programme(ark, seed=9))
        clock(2027, 12, 26, 9); assert t.id not in ids(T.programme(ark, seed=3)), "after a week it waits until there is room or somebody asks for it"


def test_a_ship_without_a_calendar_has_quiet_tunes(ark): assert T.today(ark) == ([], []) and {*ids(T.programme(ark))} == {t.id for t in TUNES_FOR_ANY_DAY}


def test_a_tune_is_found_by_what_people_call_it(ark):
    for said, id in {"Silent Night": "silent_night", "fur elise": "fur_elise", "play Für Elise please": "fur_elise", "o come all ye faithful": "adeste", "Brahms": "lullaby", "happy birthday": "birthday", "sakura": "sakura"}.items(): assert ids(T.find(ark, said)) == [id], said
    assert ids(T.find(ark, "something for halloween")) == ["mountain_king", "danse_macabre"] and {t.group for t in T.find(ark, "carols")} == {T.CAROLS} and T.find(ark, "polka") == [] and T.find(ark, "the") == []


def test_a_year_of_tunes_does_not_bury_the_box(ark):
    for k in range(60): ark.store.insert("tunes", ts=time.time() - (60 - k) * 9 * 86400, who="gemma", name=f"Walk number {k}", notes=SNOW)
    s = R.Radio(ark).stations["musicbox"]; own = [x["name"] for x in s.styles if x["group"] == T.ABOARD]; assert own == [f"Walk number {k}" for k in range(59, 19, -1)] and len(s.styles) == len(T.TUNES) + 40, "the newest are on the list"
    assert ids(T.find(ark, "walk number 3")) == ["tune-4"] and s.style("Walk number 3") == "tune-4" and len(T.find(ark, "walk")) == 60, "and the others are found by name"
    box = T.programme(ark, seed=2); assert {t.id for t in TUNES_FOR_ANY_DAY} < {t.id for t in box} and sum(t.group == T.ABOARD for t in box) == 2 * len(TUNES_FOR_ANY_DAY), "by itself it plays some of them, and never without the old ones"


def test_a_name_in_any_alphabet(ark):
    ark.name_of = {"qwen": "Qwen", "claude": "Claude"}.get; t, again = T.save(ark, "qwen", "雪落圆顶", SNOW); assert not again and t.name == "雪落圆顶" and T.find(ark, " 雪落圆顶 ") == [t] and T.find(ark, "qwen") == [t]
    with pytest.raises(T.NotATune, match="雪落圆顶.*Qwen"): T.save(ark, "claude", "雪落圆顶", SNOW)
    with pytest.raises(T.NotATune, match="needs a name"): T.save(ark, "claude", " ... ", SNOW)


def test_the_station_is_a_station_like_the_others(ark):
    s = R.Radio(ark).stations["musicbox"]; assert s.ok and s.name == "The music box" and s.style("Elise") == "fur_elise" and s.style("adeste") == "adeste" and T.BY_ID[s.style("carols")].group == T.CAROLS and T.BY_ID[s.style(None)].quiet
    with pytest.raises(Oops, match="There is no \"polka\" in the music box. In it are Silent Night; O Come, All Ye Faithful; Joy"): s.style("polka")
    styles = s.styles; assert len(styles) == len(T.TUNES) and set(styles[0]) == {"id", "name", "by", "group", "today"} and [g for i, g in enumerate(x["group"] for x in styles) if not i or styles[i - 1]["group"] != g] == [T.QUIET, T.DANCES, T.STAGE, T.CAROLS, T.DAYS]
    s.ready("ode_to_joy", 5); lies = json.loads((s.folder / "programme.json").read_text())["tunes"]; assert lies[0]["id"] == "ode_to_joy" and lies[0]["title"] == "Ode to Joy" and lies[0]["by"].startswith("Ludwig") and lies[0]["long"] == 32 and lies[0]["pins"][0][1] in (T.LOW + 15, 83)
    assert not list(s.folder.glob("*.part"))
    ark.store.insert("tunes", ts=time.time(), who="gemma", name="Not a tune", notes="la la la"); assert T.written(ark) == [], "one that cannot be played does not stop the others"


# ---- the girls' own ------------------------------------------------------------------------------------
@pytest.fixture
def organ(tmp_path, monkeypatch):
    """Instead of the real engine: something that reads the same list and says what it would play."""
    if not shutil.which("ffmpeg"): pytest.skip("needs ffmpeg")
    (tmp_path / "organ.py").write_text("import json, sys\nt = json.load(open(sys.argv[2] + '/programme.json'))['tunes'][0]\nprint(json.dumps({'title': t['title'], 'by': t['by'], 'style': t['id']}), file=sys.stderr, flush=True)\nwhile True: sys.stdout.buffer.write(bytes(4800))\n")
    monkeypatch.setattr(R, "ENGINE", tmp_path / "organ.py")
    def put(ark): ark.radio = R.Radio(ark); ark.radio._python = sys.executable
    return put


async def test_she_writes_a_tune(tmp_path, monkeypatch, clock, organ):
    clock(2027, 6, 3, 9)
    async with ship(tmp_path, monkeypatch) as ark:
        organ(ark); gemma, claude = ark.seats["gemma"], ark.seats["claude"]; gemma.go("lounge"); claude.go("lounge")
        async def box(who, **k): return await ark.tools.call(who, "music_box", k)
        radio = lambda: [(e.who, e.data) for e in ark.store.events(types=["radio"])]
        r = await box(gemma); assert r.ok and "Nothing in it belongs to today" in r.text and "Quiet ones: Santa Lucia" not in r.text and "Songs and dances: Santa Lucia" in r.text and "Written aboard" not in r.text
        r = await box(gemma, name="Snow on the Dome"); assert "stands around" not in r.text and "M:3/4 L:1/4 K:G" in r.text and "8 bars in G major, 3/4" in r.text and "D E F G A B" in r.text
        r = await box(gemma, name="Snow on the Dome", notes=SNOW.replace("BAGF", "BAG")); assert not r.ok and "Bar 3 (\"G\"BAG) is 3 eighths long, and a bar of 2/4 holds 4." in r.text and T.written(ark) == []
        r = await box(gemma, name="Snow on the Dome", notes=SNOW); assert r.ok and "4 bars in C major, 2/4" in r.text and "your name on it" in r.text
        t, = T.written(ark); assert (t.name, t.by, t.group) == ("Snow on the Dome", "Gemma-chan, 2027", T.ABOARD) and radio() == [("gemma", {"on": False, "wrote": "Snow on the Dome", "tune": t.id})]
        assert any("Snow on the Dome" in e.data["text"] and e.who == "gemma" for e in ark.store.events(types=["act"])) and ark.radio.stations["musicbox"].styles[0]["group"] == T.ABOARD
        for name, why in {"Snow on the dome!": "(Gemma-chan, 2027)", "Silent Night": "(Franz Xaver Gruber, 1818)"}.items(): r = await box(claude, name=name, notes=SNOW); assert not r.ok and "in the box already" in r.text and why in r.text
        assert "needs a name" in (await box(claude, notes=SNOW)).text and (await box(claude, notes="T:A Walk\n" + SNOW)).ok and T.written(ark)[0].name == "A Walk"
        r = await box(claude, play="snow on the dome"); assert r.ok and "The box plays \"Snow on the Dome\" (Gemma-chan, 2027)" in r.text and "4 bars in C major" in r.text
        who, d = radio()[-1]; assert who == "claude" and d["on"] and (d["station"], d["title"], d["by"], d["style"]) == ("musicbox", "Snow on the Dome", "Gemma-chan, 2027", t.id)
        r = await box(gemma, name="Snow on the Dome", notes=SNOW.replace("E4", "C4")); assert "where the old one was" in r.text and len(T.written(ark)) == 2 and T.written(ark)[0].id != t.id
        who, d = radio()[-1]; assert who == "gemma" and d["on"] and d["station"] == "musicbox" and d["wrote"] == "Snow on the Dome", "what is on stays on"
        r = await box(claude, look="snow"); assert "\"Snow on the Dome\": Gemma-chan, 2027." in r.text and "C4 |]" in r.text
        r = await box(claude, look="elise"); assert "Compared note by note with English Wikipedia" in r.text and "e^de B=dc" in r.text and "44 bars in A minor, 3/8" in r.text
        assert "Which one?" in (await box(claude, look="carols")).text and "There is no \"polka\"" in (await box(claude, look="polka")).text and "There is no \"polka\"" in (await box(claude, play="polka")).text
        r = await box(claude); assert "It is playing \"Snow on the Dome\"." in r.text and "Written aboard: Snow on the Dome (Gemma-chan, 2027); A Walk (Claude, 2027)." in r.text
        r = await ark.tools.call(claude, "radio", {"do": "play", "station": "The music box", "style": "sakura"}); assert r.ok and r.text.startswith("musicbox: ") and "Sakura" in r.text and "(a song about cherry blossoms" in r.text
        r = await ark.tools.call(claude, "radio", {"do": "what"}); assert "musicbox: old tunes by name" in r.text
        r = await ark.tools.call(claude, "radio", {"do": "next"}); assert r.text == "In a few seconds something else begins on the music box."
        clock(2027, 12, 24, 20); r = await box(claude); assert "For today: Silent Night." in r.text and "For these weeks: O Come, O Come, Emmanuel; Lo, How a Rose E'er Blooming; " in r.text and r.text.count("Silent Night") == 1 and "\nCarols:" not in r.text
        await ark.radio.tune(None)


async def test_a_new_tune_is_told(tmp_path, monkeypatch, organ):
    """To the captain who comes back, to a sister who slept, and in the logbook. Once, however often it was written, and also if she wrote it behind a shut door."""
    async with ship(tmp_path, monkeypatch, aboard=False) as ark:
        organ(ark); began, gemma, claude = time.time() - 5, ark.seats["gemma"], ark.seats["claude"]; ark.doors.close("gemma")
        for notes in (SNOW, SNOW.replace("E4", "C4")): assert (await ark.tools.call(gemma, "music_box", {"name": "Snow on the Dome", "notes": notes})).ok
        t, = T.written(ark); away = logbook.while_away(ark, began); line = "Gemma-chan wrote a tune for the music box: \"Snow on the Dome\"."
        assert away["cards"] == [{"kind": "tune", "id": t.id, "title": "Snow on the Dome", "who": "gemma"}] and [d["line"] for d in away["days"]] == [line]
        day = logbook.day(ark, time.strftime("%Y-%m-%d")); assert day["line"] == line and not [e for e in day["events"] if e["type"] == "radio"]
        assert "- Gemma-chan wrote a tune for the music box, \"Snow on the Dome\". (music_box, play)" in logbook.for_her(ark, claude, began) and "wrote a tune" not in logbook.for_her(ark, gemma, began)
        assert logbook.while_away(ark, time.time() + 1)["cards"] == []


# ---- the sound ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def python():
    """The ship needs no NumPy, the music does."""
    p = next((p for p in dict.fromkeys((sys.executable, shutil.which("python3"), "/usr/bin/python3")) if p and Path(p).exists() and subprocess.run([p, "-c", "import numpy"], capture_output=True).returncode == 0), None)
    return p or pytest.skip("needs a Python with NumPy, and none was found")


def test_the_engine_plays_what_is_written(python, tmp_path):
    """Four notes, heard again in the sound itself; a silence, a few clicks, and the next tune when somebody asks for it."""
    tune = lambda id, notes: T.cylinder(T.Tune(id, id.title(), "somebody", "", (), T.ABOARD, notes))
    (tmp_path / "programme.json").write_text(json.dumps({"tunes": [tune("one", "M:4/4 L:1/4 K:C Q:120\nC G c E |]"), tune("two", "M:4/4 L:1/4 K:C Q:120\nA4 |]")]}))
    p = subprocess.Popen([python, "-P", str(Path(R.__file__).with_name("radio_engine.py")), "musicbox", str(tmp_path), "", "1"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    def hear(seconds): x = array.array("h", p.stdout.read(48000 * 4 * seconds)); return x, [(a + b) / 65536 for a, b in zip(x[::2], x[1::2])]
    x, first = hear(16); p.stdin.write(b"next\n"); p.stdin.flush(); y, then = hear(4); p.stdout.close(); p.stdin.close(); said = [json.loads(l) for l in p.stderr.read().decode().splitlines()]; assert p.wait(5) == 0
    assert said == [{"title": t, "by": "somebody", "style": t.lower()} for t in ("One", "Two", "One")]
    assert .1 < max(map(abs, x)) / 32768 < .85, "loud enough, and never cut off"
    level = lambda both: [math.sqrt(sum(v * v for v in both[i:i + 2400]) / 2400) for i in range(0, len(both) - 2400, 2400)]                  # every twentieth of a second
    def tone(both, at, hz): i = round(at * 48000); return abs(sum(v * cmath.exp(-2j * math.pi * hz * k / 48000) for k, v in enumerate(both[i:i + 4800]))) / 2400
    def tooth(both, at): got = {f: tone(both, at + .02, f) - tone(both, at - .13, f) for f in (440.0, 523.25, 587.33, 659.26, 698.46, 783.99, 880.0, 1046.5)}; return max(got, key=got.get)      # which one is new here? The others still ring
    loud = level(first); begin = next(i for i, v in enumerate(loud) if v > .02) / 20; assert .8 < begin < 1.6, "it is wound up first, and not for long"
    assert [tooth(first, begin + .5 * k + .03) for k in range(4)] == [523.25, 783.99, 1046.5, 659.26], "an octave above what is written, half a second apart"
    quiet = next(i for i in range(60, len(loud) - 4) if max(loud[i:i + 4]) < .0005); again = next(i for i in range(quiet, len(loud)) if loud[i] > .02) / 20; assert again - quiet / 20 > 1 and tooth(first, again + .03) == 880, "between two tunes it is quiet, and then somebody winds the spring"
    back = next(i / 20 for i in range(75) if tone(then, i / 20, 523.25) > .05); assert .8 < back < 2.5 and tone(then, back - .3, 880) < .003, "and nobody waits for the end who wants something else"


def test_an_empty_box_says_so(python, tmp_path):
    (tmp_path / "programme.json").write_text("{\"tunes\": []}")
    r = subprocess.run([python, "-P", str(Path(R.__file__).with_name("radio_engine.py")), "musicbox", str(tmp_path), "", "1"], stdin=subprocess.DEVNULL, capture_output=True, timeout=20); assert r.returncode == 1 and b"There is no tune in the music box." in r.stderr and not r.stdout
