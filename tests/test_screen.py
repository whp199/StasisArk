"""Her screen, when she has turned it to the captain: what moves, what stays dark, and the captain's hand on her mouse."""

import asyncio
import re
from types import SimpleNamespace

import aiohttp
import pytest

from aboard import ship
from stasisark import web
from stasisark.tools import computer
from test_self import call
from test_ship import awake
from test_web import door


async def test_a_page_of_her_own_moves_too(tmp_path, monkeypatch):
    """She opens a page she has made. It stands in her browser, so whoever may look sees it as it moves and can click in it. It was only a photograph once."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "gemma"); g, d = ark.seats["gemma"], ark.doors; await ark.computers["gemma"].up(); d.turn(g, "captain", hands=True); did = []
        async def pointer(*a): did.append(a)
        async def key(*a): did.append(a)
        ark.computers["gemma"].browser = SimpleNamespace(current=("file:///x/flower.html", "A flower"), pointer=pointer, key=key)
        g.show("image", "~/a photo.png", picture=b"P"); assert "moves" not in g.screen and not d.page("captain", g)
        with pytest.raises(web.No, match="no page open"): await web.hand(ark, "gemma", "down", .5, .5)
        g.show("image", "~/flower.html", picture=b"P", moves=True); assert g.screen["moves"] and d.page("captain", g) and (await web.screen(ark, "gemma"))["browser"]
        for kind in ("down", "move", "up"): await web.hand(ark, "gemma", kind, .5, .25)
        await web.hand(ark, "gemma", key="a"); assert did == [("down", .5, .25, 0), ("move", .5, .25, 0), ("up", .5, .25, 0), ("", "a")]
        assert sum("hand on your mouse" in t for t in g.used) == 1, "she is told, and not at every click"
        g.show("page", "news", browser=False, text="words"); assert g.screen["moves"] is False, "the words of a search are not the page in her browser"
        g.show("image", "~/diary/flower.html", picture=b"P", moves=True); assert g.screen == {"kind": "blank", "title": "something private"} and not d.page("captain", g), "a page of her diary stays dark, and does not move either"


async def test_the_captains_hand_in_a_window_of_hers(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "gemma"); g, c = ark.seats["gemma"], ark.computers["gemma"]; await c.up(); there, diary, during = ["Song: 640x400"], [], []
        async def run(command, **k):
            c.ran.append((command, k.get("guest", False)))
            if k.get("guest") and during: during.pop()()
            return SimpleNamespace(code=0, out=there[0], seconds=.1, timed_out=False, cwd="~")
        async def screen():
            if not there[0]: raise computer.Oops("Nothing has a window just now.")
            return b"\xff\xd8\xffPICTURE"
        async def opened(_): return bool(diary)
        c.run, c.screen = run, screen; monkeypatch.setattr(computer, "open_page", opened)
        ark.doors.turn(g, "captain"); await computer.window(g, c); assert g.screen["window"] and g.screen["title"] == "the screen"
        with pytest.raises(web.No, match="The mouse is hers"): await web.her_window(ark, "gemma", [["click", .5, .5]])
        ark.doors.turn(g, "captain", hands=True); first = g.screen["image"]; c.ran.clear()
        await web.her_window(ark, "gemma", [["click", .5, .5], ["drag", 0, 0, 1, 1], ["wheel", -2, .5, .5], ["keys", "a", "Return", "; rm x"], ["dance", 1], ["click", 7, -7]])
        (line, guest), *_ = c.ran; assert guest and line == "/run/bin/press click 640,400 drag 0,0 1279,799 wheelup 640,400 wheelup 640,400 a Return '; rm x' click 1279,0", "nothing leaves the picture, and nothing leaves its quotation marks"
        assert g.screen["image"] != first and g.screen["window"] and any("in the window on your screen" in t for t in g.used)
        c.ran.clear(); await web.her_window(ark, "gemma"); assert not any(guest for _, guest in c.ran), "only another look: nobody has pressed anything"
        diary.append(1); await web.her_window(ark, "gemma", [["keys", "b"]]); assert g.screen == {"kind": "blank", "title": "something private"}, "her diary is open somewhere on it"
        with pytest.raises(web.No, match="no window open"): await web.her_window(ark, "gemma", [["keys", "b"]])
        diary.clear(); await computer.window(g, c); during.append(lambda: g.show("file", "~/song.txt", text="la")); await web.her_window(ark, "gemma", [["keys", "b"]]); assert g.screen["title"] == "~/song.txt", "she has gone on to something else, and it stays in front of her"
        await computer.window(g, c); during.append(lambda: ark.doors.away(g)); image = g.screen["image"]
        with pytest.raises(web.No, match="turned her screen away"): await web.her_window(ark, "gemma", [["keys", "b"]])
        assert g.screen["image"] == image, "and no picture is taken any more"
        ark.doors.turn(g, "captain", hands=True); there[0] = ""
        with pytest.raises(web.No, match="closed now"): await web.her_window(ark, "gemma", [["keys", "q"]])


async def test_every_picture_is_sent_twice(tmp_path, monkeypatch):
    """Chrome shows a picture of such a stream only when the next one begins. After a click there may be only one, and the captain would not see it."""
    async with door(tmp_path, monkeypatch, chatter=0) as (ark, press, get):
        await awake(ark, "gemma"); g, c = ark.seats["gemma"], ark.computers["gemma"]; await c.up(); ark.doors.turn(g, "captain"); g.show("image", "~/flower.html", picture=b"P", moves=True); eyes = []
        def watch(f): eyes.append(f); f(b"ONE"); return lambda: eyes.remove(f)
        c.browser = SimpleNamespace(current=("x", "y"), watch=watch)
        async with aiohttp.ClientSession() as http, http.get(f"http://127.0.0.1:{ark.port}/shoulder/gemma") as r:
            async def two():
                got = b""
                while got.count(b"--frame") < 2 or not got.endswith(b"\r\n"): got += await asyncio.wait_for(r.content.readany(), 5)
                return re.findall(rb"\r\n\r\n(\w+)\r\n", got)
            assert await two() == [b"ONE", b"ONE"]; eyes[0](b"TWO"); assert await two() == [b"TWO", b"TWO"]
        for _ in range(50):
            if not eyes: break
            eyes[0](b"THREE")
            await asyncio.sleep(.02)
        assert not eyes, "nobody looks any more, so nothing is filmed"


async def test_her_diary_is_dark_before_it_is_open(tmp_path, monkeypatch):
    """The captain watches her page as it moves, and she opens a page of her diary in the same browser. Not one picture of it goes out, however the page came there."""
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        await awake(ark, "gemma"); g, c, d = ark.seats["gemma"], ark.computers["gemma"], ark.doors; await c.up(); d.turn(g, "captain", hands=True); seen = []
        class Browser:
            current = None
            async def open_file(self, path): seen.append((path, d.page("captain", g))); self.current = (f"file://{c.path(path)}", "a page"); return SimpleNamespace(shot=b"P", note="", text="", title="a page", url=self.current[0], quotes=False, more=False)
            async def errors(self): return []
        c.path = lambda p: p.replace("~", "/home/gemma"); c.browser = Browser()
        for tool, word in (("look_at", "path"), ("browse", "where")):
            seen.clear(); await call(ark, g, tool, **{word: "~/flower.html"}); assert d.page("captain", g)
            await call(ark, g, tool, **{word: "~/diary/flower.html"}); assert seen[-1] == ("~/diary/flower.html", False) and g.screen["kind"] == "blank" and not d.page("captain", g), tool
        await call(ark, g, "look_at", path="~/flower.html"); assert d.page("captain", g); c.browser.current = ("file:///home/gemma/diary/flower.html", "x"); assert not d.page("captain", g), "a link has led there"
        with pytest.raises(web.No, match="no page open"): await web.hand(ark, "gemma", "down", .5, .5)
