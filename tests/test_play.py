"""A program of theirs, run where the captain can watch it: which ones can be, in what kind of computer, and what the page gets to see."""

import asyncio
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from stasisark import play, player, web
from stasisark.box import ComputerError
from stasisark.boxd import frame
from stasisark.play import Play, Playing, runs, way

boxed = pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
def need(tool): return pytest.mark.skipif(not (shutil.which("bwrap") and shutil.which(tool, path="/usr/bin:/bin")), reason=f"needs {tool}")


@pytest.fixture
async def stage(tmp_path):
    (tmp_path / "run").mkdir(); told = []
    p = Play(SimpleNamespace(paths=SimpleNamespace(run=tmp_path / "run"), bus=SimpleNamespace(emit=lambda *a, **d: told.append(d)), spawn=lambda c, n: asyncio.create_task(c))); p.told = told
    yield p
    await p.stop()


def text(p: Playing) -> str: return "\n".join("".join(r[0] for r in l) for l in [*p.past, *p.rows]).strip()
async def until(what, seconds=20):
    end = time.monotonic() + seconds
    while not what(): assert time.monotonic() < end, "that never came"; await asyncio.sleep(.03)


# ---- which, and how ------------------------------------------------------------------------------
def test_what_can_be_run(tmp_path):
    for n, b in {"readme.md": b"x", "b.py": b"", "a.f90": b"", "sub/c.lua": b"", "tool": b"#!/bin/sh\n", "notes": b"hello", "made": b"\x7fELF..", "game/project.godot": b"", "package.json": b"{}", "node_modules/x/i.js": b"", "p.png": b"\x89PNG"}.items():
        f = tmp_path / n; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    files = {str(f.relative_to(tmp_path)): f for f in tmp_path.rglob("*") if f.is_file()}
    assert runs(files, "tool") == ["tool", "a.f90", "b.py", "made", "package.json", "game/project.godot", "sub/c.lua"]
    assert runs({"readme.md": tmp_path / "readme.md"}, "readme.md") == []


def test_the_line_for_it(monkeypatch):
    monkeypatch.setattr(play, "has", lambda t: None if t == "ruby" else f"/usr/bin/{t}")
    assert way("a b.py", b"", "--name 'two words' $(id); ls") == "python3 './a b.py' --name 'two words' '$(id);' ls"          # nothing of it is for the shell
    assert way("main.lua", b"function love.draw() end") == "love ." and way("main.lua", b"print(1)") == "lua ./main.lua"
    assert way("tool", b"#!/bin/sh", "x") == "chmod u+x ./tool && ./tool x" and way("c.f90", b"").endswith("-o /tmp/made && /tmp/made")
    assert way("package.json", b'{"scripts": {"start": "node x"}}', "1") == "npm start --silent -- 1" and way("g/package.json", b"{}") == "cd ./g && node ."
    assert "--import" in way("project.godot", b"") and way("g/project.godot", b"").startswith("cd ./g && ")
    with pytest.raises(ComputerError, match="needs ruby"): way("a.rb", b"")
    with pytest.raises(ComputerError, match="quotation mark"): way("a.py", b"", "it's")


# ---- letters in colour ----------------------------------------------------------------------------
def lines(paper) -> list: return [player.runs(r) for r in paper.rows]


def test_colours_and_what_goes_out_at_the_top():
    p = player.Paper(20, 3); p.feed("\x1b[1;31mred\x1b[0m \x1b[38;5;208;48;2;1;2;3mx\x1b[0m\r\n\x1b[7mup\x1b[27m 月.\r\n")
    assert lines(p)[0] == [["red", "#e8706a", "", 1], [" ", "", "", 0], ["x", "#ff8700", "#010203", 0]]
    assert lines(p)[1] == [["up", player.GROUND, player.INK, 0], [" ", "", "", 0], ["月", "", "", 8], [".", "", "", 0]]
    p.feed("three\r\nfour"); assert [r[0][0] for r in p.gone] == ["red"] and lines(p)[2] == [["four", "", "", 0]]
    p.gone.clear(); p.feed("\x1b[?1049h" + "\r\n" * 9 + "\x1b[?1049l"); assert not p.gone and lines(p)[2][0][0] == "four"          # a second screen leaves nothing behind
    for odd in ("\x1b[38m", "\x1b[38;5m", "\x1b[38;2;1m", "\x1b[38:2::1:2:3m", "\x1b[999999999999m", "\x1b[;;m", "\x1b[4:0m", "\x1b[c"): p.feed(odd + "a")
    p.reset(); assert lines(p) == [[], [], []]


def test_keys():
    p = player.Paper(20, 3); assert player.typed(p, ["a", "enter", "up", "ctrl+c", "plus", "nonsense", "ü", {"text": "x\ny"}]) == b"a\r\x1b[A\x03+\xc3\xbcx\ry"
    p.feed("\x1b[?1h\x1b[?2004h"); assert player.typed(p, ["up", {"text": "x\ny"}]) == b"\x1bOA\x1b[200~x\ry\x1b[201~"


# ---- for real --------------------------------------------------------------------------------------
@boxed
async def test_a_program_that_asks_and_nothing_of_the_captains_in_reach(stage, tmp_path):
    here = b"""import os, sys, socket, helper
print("\\x1b[32mhello\\x1b[0m", helper.x, sys.argv[1:], os.getcwd(), sorted(os.listdir("/home")), os.path.exists(%r))
for a in (("1.1.1.1", 53), ("127.0.0.1", 8167)):
    try: socket.create_connection(a, 2); print("OUT")
    except OSError: print("shut")
open("saved", "w").write("x")
print("so,", input("who? "), os.path.exists("/ark"), os.path.exists("/run/ark"))
sys.exit(3)""" % str(Path.home())
    v = await stage.start({"a.py": here, "helper.py": b"x = 'from beside'"}, "a.py", "--one 'two three'", 100, 24); p = stage.now
    assert v["id"] == p.id and v["command"] == "python3 ./a.py --one 'two three'" and v["whole"] and len(v["rows"]) == 24
    await until(lambda: "who?" in text(p)); assert "hello from beside ['--one', 'two three'] /home/stage ['stage'] False\nshut\nshut" in text(p) and p.rows[0][0] == ["hello", "#7fc97f", "", 0]
    assert stage.hands(p.id, [["keys", "A", "d"], ["nonsense"], ["to", "x"], 7, ["keys", "a", "enter"]]) == {"n": p.n}
    await until(lambda: p.off); assert "so, Ada False False" in text(p) and p.over == 3 and not p.computer.running
    assert [d["n"] for d in stage.told] == list(range(1, p.n + 1)) and stage.told[-1]["off"] and stage.hands(p.id, n=p.n) == {"n": p.n} and stage.hands(p.id, n=0)["over"] == 3 and stage.hands(p.id + 1) is None


@boxed
async def test_one_at_a_time_and_gone_when_nobody_looks(stage, monkeypatch):
    await stage.start({"a.sh": b"echo first; sleep 60"}, "a.sh"); a = stage.now; await until(lambda: "first" in text(a))
    await stage.start({"b.sh": b"while :; do echo again and again; done"}, "b.sh"); b = stage.now; assert a.off and not a.computer.running
    await until(lambda: len(b.past) > 900); n, t = b.n, time.monotonic(); await asyncio.sleep(1); assert b.n - n < 12          # it talks without an end, and the page still has a life of its own
    stage.beat(); assert stage.now is b; monkeypatch.setattr(play, "ALONE", 0); stage.beat(); await until(lambda: stage.now is None); assert b.off and not b.computer.running


@need("love")
async def test_a_window(stage):
    game = b"""function love.load() love.window.setMode(320, 200) end
function love.draw() love.graphics.clear(0, .5, .5) end
function love.mousepressed(x, y, b) print("mouse", x, y, b) end
function love.keypressed(k) print("down", k) end
function love.keyreleased(k) print("up", k) end"""
    await stage.start({"main.lua": game}, "main.lua"); p = stage.now; await until(lambda: p.picture and p.size, 30); assert p.size == [320, 200] and p.picture[:2] == b"\xff\xd8"
    await asyncio.sleep(.5); stage.hands(p.id, [["click", .5, .5, 1, True], ["click", .5, .5, 1, False], ["down", "a"], ["down", "right"], ["up", "a"], ["loose"]])
    await until(lambda: "up\tright" in text(p) or "up      right" in text(p)); assert [l.split()[-1] for l in text(p).splitlines() if l.startswith(("down", "up"))] == ["a", "right", "a", "right"] and any(l.split()[:1] == ["mouse"] for l in text(p).splitlines())


@need("node")
@pytest.mark.skipif(not play.chrome(), reason="needs Chrome")
async def test_a_program_that_is_a_small_web_server(stage):
    server = b"""require('http').createServer((q, r) => { console.log('asked', q.url); r.setHeader('content-type', 'text/html'); r.end('<body style="background:teal"><script>onclick = () => fetch("/clicked")</script>'); }).listen(3000)"""
    await stage.start({"package.json": b'{"main": "s.js"}', "s.js": server}, "package.json"); p = stage.now; await until(lambda: p.size and p.picture and text(p).count("asked /\n") > 1, 30)
    for _ in range(20):
        stage.hands(p.id, [["click", .5, .5, 1, True], ["click", .5, .5, 1, False]]); await asyncio.sleep(.4)
        if "/clicked" in text(p): break
    assert "asked /clicked" in text(p)


# ---- the ship does not believe everything ------------------------------------------------------------
async def test_what_comes_out_of_the_box_is_looked_at(stage):
    async def hear(*frames):
        p = Playing(7, "x", 80, 24); p.writer = SimpleNamespace(close=lambda: None)
        async def down(): pass
        p.computer = SimpleNamespace(down=down); r = asyncio.StreamReader(); r.feed_data(b"".join(frames)); r.feed_eof(); await stage._follow(p, r); assert p.off; return p
    p = await hear(frame(b"T", {"rows": {"0": [["<b>", "red;x:url(//a)", "#123456", 999]]}, "past": [], "at": [1, 2, 1], "over": None})); assert p.rows[0] == [["<b>", "", "#123456", 7]]
    assert not (await hear(frame(b"P", b"<html>"))).picture
    for bad in (frame(b"T", b"nonsense"), frame(b"T", {"rows": {"99": [["x", "", "", 0]]}, "past": [], "at": [0, 0, 0], "over": None}), frame(b"T", []), frame(b"W", {"size": "xy"}), b"T\xff\xff\xff\xff"): await hear(bad)


async def test_the_buttons(tmp_path):
    asked = []
    async def start(files, name, words, wide, tall): asked.append((sorted(files), name, words)); return {"id": 1}
    W = {1: {"wrapped": True}, 2: {"runs": ["a.py", "b.py"]}, 3: {"runs": []}}
    ark = SimpleNamespace(works=SimpleNamespace(get=W.get, with_it=lambda id: {"a.py": 1, "b.py": 2, "beside.py": 3}), play=SimpleNamespace(start=start, hands=lambda *a: None))
    await web.run_it(ark, work=2); await web.run_it(ark, work=2, name="b.py", words="x"); assert asked == [(["a.py", "b.py", "beside.py"], "a.py", ""), (["a.py", "b.py", "beside.py"], "b.py", "x")]
    for no in (dict(work=1), dict(work=3), dict(work=9), dict(work=2, name="beside.py"), dict(code="x", lang="cobol"), dict(code=" ", lang="py"), dict()):
        with pytest.raises(web.No): await web.run_it(ark, **no)
    await web.run_it(ark, code="print(1)", lang="Python"); assert asked[-1][:2] == (["snippet.py"], "snippet.py")
    with pytest.raises(web.No): await web.playing(ark, 1)
