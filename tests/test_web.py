"""The captain's door: who may open it, and what the page gets to see."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import os
import re
import shutil
import stat
import time

import aiohttp
from aiohttp.test_utils import unused_port

from aboard import ship
from stasisark import made, web

DOT = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\0" * 8 + (4).to_bytes(4, "big") * 2 + b"\0" * 20).decode()


@contextlib.asynccontextmanager
async def door(tmp_path, monkeypatch, **k):
    """A running ship, its address, and a way to press the page's buttons."""
    async with ship(tmp_path, monkeypatch, **k) as ark:
        while (port := unused_port()) > 65000: pass
        ark.port = port; runners = await web.serve(ark)
        async with aiohttp.ClientSession() as http:
            async def press(verb, headers=None, **args):
                async with http.post(f"http://127.0.0.1:{port}/api/{verb}", json=args, headers={"X-Ark": ark.page_token, **(headers or {})}) as r: return r.status, await (r.json() if "json" in r.content_type else r.text())
            async def get(path, host="127.0.0.1", headers=None):
                async with http.get(f"http://127.0.0.1:{port}{path}", headers={"Host": f"{host}:{port}", **(headers or {})}, allow_redirects=False) as r: return r.status, r.headers, await r.text(errors="replace")
            try: yield ark, press, get
            finally:
                await http.close()                      # a page that is still listening would keep the door open
                for r in runners: await r.cleanup()


async def test_a_closed_window_is_noticed_on_a_quiet_ship(tmp_path, monkeypatch):
    """Nothing happens aboard, so nothing is sent, and the ship would think for ever that somebody is looking."""
    monkeypatch.setattr(web, "PULSE", .05)
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        ark.captain.windows = 0
        async with aiohttp.ClientSession() as http:
            async with http.get(f"http://127.0.0.1:{ark.port}/api/stream?t={ark.page_token}") as r: assert r.status == 200 and ark.captain.windows == 1
        for _ in range(60):
            if not ark.captain.windows: break
            await asyncio.sleep(.05)
        assert ark.captain.windows == 0 and time.time() - ark.captain.left < 5


async def test_names_that_are_no_letters(tmp_path, monkeypatch):
    """A folder from an old computer, in which somebody has written an é with one byte. The captain can walk past it and through it, and a file like that does not keep the folder around it shut."""
    home = tmp_path / "home"; (home / "bin" / "notes").mkdir(parents=True); (home / "bin" / "notes" / "a.txt").write_text("x"); odd = os.fsencode(home) + b"/bin/caf\xe9"; os.makedirs(odd + b"/inside")
    for f in (os.fsencode(home) + b"/bin/notes/\xff.env", odd + b"/inside/a.txt"): open(f, "wb").close()
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        monkeypatch.setenv("HOME", str(home)); code, r = await press("folders", under="~/bin"); assert code == 200 and [f["name"] for f in r["result"]["here"]] == ["caf\udce9", "notes"]
        code, r = await press("folders", under="~/bin/caf\udce9"); assert code == 200 and [f["name"] for f in r["result"]["here"]] == ["inside"]
        code, r = await press("survey", path="~/bin/notes"); assert code == 200 and not r["result"]["why_not"] and r["result"]["files"] == 1 and len(r["result"]["suspects"]) == 1; assert (await press("open_folder", path="~/bin/notes", to={"claude": "look"}))[0] == 200
        code, r = await press("survey", path="~/bin/caf\udce9/inside"); assert code == 200 and "With another name it would do" in r["result"]["why_not"]; code, r = await press("open_folder", path="~/bin/caf\udce9", to={"claude": "look"}); assert code == 409 and "With another name it would do" in r["error"]


async def test_only_our_own_page_gets_in(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        code, head, page = await get("/")
        assert code == 200 and ark.page_token in page and "{{" not in page
        assert "script-src 'self';" in head["Content-Security-Policy"] and "frame-ancestors 'none'" in head["Content-Security-Policy"]
        assert (await get("/", host="evil.example"))[0] == 421 and (await get("/api/state", host="evil.example"))[0] == 421, "a foreign name that points here"
        assert (await get("/api/state", headers={"Sec-Fetch-Site": "cross-site"}))[0] == 403
        for bad in ("", "x", ark.page_token[:-1], ark.page_token + "x"): assert (await press("say", {"X-Ark": bad}, text="hello"))[0] == 403
        assert (await press("say", {"Sec-Fetch-Site": "cross-site"}, text="hello"))[0] == 403
        assert not ark.store.events(types=["say"])
        assert (await press("say", text="hello"))[0] == 200 and [e.data["text"] for e in ark.store.events(types=["say"])] == ["hello"]
        assert (await get("/api/stream?t=wrong"))[0] == 403
        for path in ("/seen/..%2F..%2Fconfig.toml", "/made/..%2Fark.db", "/web/..%2F..%2Fpyproject.toml", "/seen/%2Fetc%2Fpasswd"): assert (await get(path))[0] in (403, 404), path


async def test_the_cookies_of_others_fit_through_the_door(tmp_path, monkeypatch):
    """The window opens at localhost, and there a browser has the cookies of every program on this computer. With more than 8 KB of them it showed an error and no ship."""
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        for host, code in (("localhost", 302), ("127.0.0.1", 200)): assert (await get("/", host, {"Cookie": f"a={'x' * 60000}"}))[0] == code


async def test_no_number_is_too_big_to_be_refused(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        for verb, args in (("on_slip", {"text": "x"}), ("slip_back", {}), ("open_letter", {})): assert (await press(verb, id=10 ** 30, **args))[0] == 400, verb


async def test_new_files_get_new_addresses(tmp_path, monkeypatch):
    """A browser may keep what it was given for hours without asking. Old and new files in one page do not fit together, and the window would stay dark."""
    shutil.copytree(web.WEB, tmp_path / "web", ignore=lambda d, names: [n for n in names if n not in ("ui", "index.html", "ark.css", "kit.js", "main.js", "first.js")]); monkeypatch.setattr(web, "WEB", tmp_path / "web")
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        def names(page): return re.findall(r'(?:src|href)="(/web[^"]+)"', page)
        first = names((await get("/"))[2]); assert len(first) == 4 and all(re.match(r"/web-[0-9a-f]+/", n) for n in first) and first == names((await get("/"))[2])
        code, head, js = await get(next(n for n in first if n.endswith("main.js"))); assert code == 200 and head["Cache-Control"] == "no-cache" and "javascript" in head["Content-Type"] and "import" in js
        os.utime(tmp_path / "web" / "ui" / "kit.js", (time.time() + 5,) * 2); then = names((await get("/"))[2]); assert then != first and (await get(then[-1]))[0] == 200 == (await get("/web/ui/kit.js"))[0]
        for bad in ("/web-1/..%2F..%2Fark.db", "/web/%2Fetc%2Fpasswd", "/web/", "/web", "/web/ui", "/web-x/ui/main.js", "/web/nothing.js"): assert (await get(bad))[0] in (403, 404), bad


async def test_the_other_name_leads_to_the_projector_and_nowhere_else(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        code, head, _ = await get("/", host="localhost"); assert code == 302 and head["Location"] == f"http://127.0.0.1:{ark.port}/"
        code, head, page = await get("/projector", host="localhost")
        assert code == 200 and ark.page_token not in page and f"frame-ancestors http://127.0.0.1:{ark.port}" in head["Content-Security-Policy"]
        for path in ("/api/state", f"/api/stream?t={ark.page_token}", "/web/ui/main.js", "/mcp", "/made", "/radio", "/shoulder/claude", "/seen/x.png"): assert (await get(path, host="localhost"))[0] == 404, path
        assert (await press("say", {"Host": f"localhost:{ark.port}"}, text="from the projector"))[0] == 404 and not ark.store.events(types=["say"])
        assert (await get("/projector"))[0] == 404, "and the ship itself has no projector page"


async def test_what_the_page_is_told(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        s = json.loads((await get("/api/state"))[2])
        assert [x["id"] for x in s["seats"]] == list(ark.seats) and s["captain"]["name"] == "Captain" and s["ship"] == ark.config["ship"]
        flat = json.dumps(s); assert not any(x.token in flat for x in ark.seats.values()) and ark.page_token not in flat
        assert (await press("fly"))[0] == 404 and (await press("go", place="lounge"))[0] == 400 and (await press("tuck", who="nobody"))[0] == 409
        code, r = await press("go", room="cabin:nobody"); assert code == 409 and r["error"] == "There is no such room."
        code, r = await press("settings", captain="Ari", token="x", port=1); assert "Ari" == ark.captain.name and ark.port != 1


async def test_a_key_is_kept_and_never_shown(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        ark.config.endpoints["openrouter"].key_file = str(tmp_path / "keys" / "or")
        assert (await press("key", key="hello"))[0] == 409
        code, r = await press("key", key="sk-or-v1-abc"); assert code == 200 and "abc" not in json.dumps(r)
        f = tmp_path / "keys" / "or"; assert f.read_text().strip() == "sk-or-v1-abc" and stat.S_IMODE(f.stat().st_mode) == 0o600
        assert "sk-or" not in (await get("/api/state"))[2]


async def test_pictures_and_presents(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        code, r = await press("picture", data=f"data:image/png;base64,{DOT}", title="a dot"); assert code == 200
        where = ark.finds.get(r["result"]["id"]).image; assert re.fullmatch(r"/seen/[0-9a-f]+\.png", where) and (await get(where))[0] == 200
        assert (await press("picture", data="data:image/svg+xml;base64,PHN2Zz4="))[0] == 409 and (await press("picture", data="data:image/png;base64,***"))[0] == 409
        c = ark.seats["claude"]
        assert (await ark.tools.call(c, "make_thing", {"kind": "hat", "name": "a paper hat", "drawing": '<svg viewBox="-120 -240 240 500"><path d="M-80 -60L0 -160L80 -60Z" fill="gold"/></svg>'})).ok and (await ark.tools.call(c, "give", {"number": 1, "to": "captain"})).ok
        code, r = await press("chest"); assert [m["name"] for m in r["result"]] == ["a paper hat"]
        n = r["result"][0]["id"]; assert (await press("wear", number=n))[1]["result"] == {"hat": n} and (await press("wear", number=99))[0] == 409
        d = json.loads((await get(f"/made?ids={n},x,99"))[2]); assert list(d) == [str(n)] and d[str(n)]["kind"] == "hat"
        code, r = await press("photo", caption="hats"); code, r = await press("album", id=r["result"]["id"]); assert code == 200 and r["result"]["scene"] == "room" and str(n) in json.dumps(r["result"])
        assert (await press("furnish", wall="#223344", pattern="dots"))[1]["result"]["wall"] == "#223344" and (await press("furnish", pattern="zebra"))[0] == 409
        assert (await press("her", who="claude"))[1]["result"]["card"].startswith("You are Claude") and (await press("her", who="me.md"))[0] == 409


async def test_the_photo_album_on_the_page(tmp_path, monkeypatch):
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        state = lambda: get("/api/state")
        for i in range(43): assert (await press("photo", caption=f"no {i + 1}"))[0] == 200
        s = json.loads((await state())[2]); assert len(s["photos"]) == 40 and s["photos"][0]["id"] == 43 and set(s["photos"][0]) == {"id", "ts", "by_whom", "room", "caption", "who"} and s["albums"] == []
        code, r = await press("older", what="photos", before=4); assert [p["id"] for p in r["result"]] == [3, 2, 1]
        code, r = await press("older", what="photos", before=10 ** 15, about="no 12"); assert [p["id"] for p in r["result"]] == [12] and (await press("older", what="photos", before=10 ** 15, about="xyzzy"))[1]["result"] == []
        code, r = await press("make_album", title="Numbers", about="All of them.", photos=[[3, "three"], [1, None], [2, ""]], readers=["*"], together=True); n = r["result"]["id"]; assert code == 200
        code, r = await press("open_album", id=n); a = r["result"]; assert [(g["n"], g["words"], g["photo"]["caption"]) for g in a["pages"]] == [(3, "three", "no 3"), (1, "", "no 1"), (2, "", "no 2")] and a["readers"] is None and a["together"] and a["glue"] and a["cover"] == {"id": 3, "room": s["photos"][0]["room"]}
        assert (await press("make_album", id=n, order=[1, 2, 3], title="Ones", readers=["gemma"], together=False))[0] == 200 and [g["n"] for g in (await press("open_album", id=n))[1]["result"]["pages"]] == [1, 2, 3]
        a = json.loads((await state())[2])["albums"][0]; assert (a["title"], a["readers"], a["n"], a["together"], a["who"]) == ("Ones", ["gemma"], 3, False, "captain")
        code, r = await press("about_photo", id=1); assert r["result"]["in"] == [{"id": n, "title": "Ones", "words": ""}] and r["result"]["yours"]
        for bad in ({"photos": [[99, None]]}, {"readers": ["nobody"]}, {"take_out": [9]}): assert (await press("make_album", id=n, **bad))[0] == 409, bad
        assert (await press("make_album", id=99, title="x"))[0] == 409 and (await press("make_album", id=n, photos=["x"]))[0] == 400 and (await press("make_album"))[0] == 409 and (await press("open_album", id=99))[0] == 409 and (await press("about_photo", id=99))[0] == 409
        # hers alone is nobody else's, and a photograph from her cabin is not the captain's to hand round
        g = ark.seats["gemma"]; g.boarded = 1.0; g.told = True; await g.open_mind(); g.set_state("awake"); g.go("cabin:gemma"); await ark.tools.call(g, "photo", {"caption": "mine"}); await ark.tools.call(g, "make_album", {"title": "Diary in pictures", "photos": ["44"], "for_whom": ["me"]})
        assert "Diary in pictures" not in (await state())[2] and (await press("open_album", id=n + 1))[0] == 409 and (await press("make_album", id=n, readers=["claude"], photos=[[44, None]]))[0] == 409 and (await press("throw_away", photo=44))[0] == 409 and (await press("throw_away", album=n + 1))[0] == 409
        assert (await press("show_photo", id=1, words="look"))[0] == 200 and ark.store.last_events(9, ["share"])[-1].data["comment"] == "look"
        assert (await press("throw_away", photo=1))[0] == 200 and (await press("album", id=1))[0] == 409 and [g["n"] for g in (await press("open_album", id=n))[1]["result"]["pages"]] == [2, 3] and (await press("throw_away", album=n))[0] == 200 and json.loads((await state())[2])["albums"] == []


async def test_the_captain_draws_and_gives(tmp_path, monkeypatch):
    """The captain has the same crayons, and whoever gets a drawing looks at it."""
    whale = '<svg viewBox="0 0 160 110"><path d="M20 60Q60 10 120 50L150 30L145 80Q80 110 20 60Z" fill="#5aa6e8"/></svg>'
    async with door(tmp_path, monkeypatch, scripts={"gemma": lambda t: ["Is that me?"]}) as (ark, press, get):
        g = ark.seats["gemma"]; g.boarded = 1.0; g.told = True; await g.open_mind(); g.set_state("awake"); g.go("lounge"); ark.captain.room = "lounge"; ark.quiet = True
        code, cut = await press("patterns", kind="egg", colors=["#ff0000", "#00ff00", "nonsense"]); cut = cut["result"]; assert code == 200 and "stripes" in cut["shapes"] and all(s["ops"] for s in cut["shapes"].values())
        assert (await press("patterns", kind="spoon"))[0] == 409
        assert (await press("draw", drawing="<svg></svg>", to="gemma"))[0] == 409 and (await press("draw", drawing=whale, to="nobody"))[0] == 409
        code, m = await press("draw", drawing=whale, name="a whale", to="gemma", note="It waved."); m = m["result"]; assert code == 200 and made.has(ark, "gemma", m["id"]) and made.has(ark, "captain", m["id"])
        for _ in range(200):
            if any(e.who == "gemma" for e in ark.store.events(types=["say"])): break
            await asyncio.sleep(.02)
        heard = ark.minds["gemma"].heard[-1]; assert "a whale" in heard and "It waved." in heard and any(e.data["text"] == "Is that me?" for e in ark.store.events(types=["say"]))
        assert (await press("give", number=m["id"], to="gemma"))[0] == 409, "she has it already"
        code, n = await press("draw", drawing=whale, name="another"); n = n["result"]; assert code == 200 and not made.has(ark, "claude", n["id"])
        assert (await press("give", number=n["id"], to="claude"))[0] == 200 and made.has(ark, "claude", n["id"])
        # an egg, a card and a pumpkin find a place in a cabin
        for kind, shape, slot in (("egg", "dots", "desk"), ("pumpkin", "happy", "floor"), ("card", "flower", "wall"), ("ornament", "star", "wall")):
            t = ark.feasts.craft("captain", kind, f"one {kind}", shape, None, None); code, _ = await press("furnish", what=str(t["id"]))
            if code != 200: assert (await press("furnish", what=str(t["id"]), where={"desk": "desk_left", "floor": "floor", "wall": "wall_left"}[slot]))[0] == 200
            style = ark.store.get("captain:style"); at = next(k for k, v in style["treasures"].items() if isinstance(v, dict) and v.get("made") == t["id"]); assert at and at.startswith(slot), at


async def test_the_logbook(tmp_path, monkeypatch):
    """A day can be read again: what was said aloud and what anybody could see, and nothing that was private."""
    from stasisark import logbook
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        assert logbook.days(ark) == []
        emit = ark.bus.emit
        emit("say", "claude", "lounge", text="Look, snow!"); emit("act", "gemma", "lounge", text="runs to the window"); emit("mutter", "claude", "cabin:claude", text="I miss the sea.")
        emit("say", "claude", "chapel", text="For my grandmother."); emit("candle", "claude", "chapel", id=1, text="a safe journey", to=[]); emit("diary", "gemma", "cabin:gemma", day="x")
        emit("letter", "gemma", "library", id=1, to="claude", subject="A secret"); emit("letter", "gemma", "library", id=2, to="captain", subject="Hello, Captain")
        emit("feast", "claude", "lounge", what="present", id=1, to="gemma"); emit("feast", "claude", "lounge", what="ornament", id=2, name="a tin star", made=1)
        today, = logbook.days(ark); d = logbook.day(ark, today["day"])
        assert today["said"] == 1 and [(e["type"], e["who"]) for e in d["events"]] == [("say", "claude"), ("act", "gemma"), ("candle", "claude"), ("letter", "gemma"), ("feast", "claude")]
        assert "secret" not in str(d) and "grandmother" not in str(d) and "sea" not in str(d)
        assert logbook.day(ark, "2020-01-01")["events"] == [] and logbook.while_away(ark, time.time() - 60)["days"][0]["date"] == today["day"]


async def test_only_the_captains_own_account(monkeypatch):
    """Somebody else with an account on this computer reaches the port as well, and is turned away by the kernel's word for whose program it is."""
    import socket
    from aiohttp import web as w
    app = w.Application(); app.router.add_get("/", lambda r: _answer(w)); app.middlewares.insert(0, web._only_the_captain)
    r = w.AppRunner(app); await r.setup(); site = w.TCPSite(r, "127.0.0.1", 0); await site.start(); port = site._server.sockets[0].getsockname()[1]
    async def ask(family=socket.AF_INET, to="127.0.0.1"):
        s = socket.socket(family); s.setblocking(False); await asyncio.get_running_loop().sock_connect(s, (to, port)); rd, wr = await asyncio.open_connection(sock=s)
        wr.write(b"GET / HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n"); return await rd.read()
    try:
        seen, whose = [], web._whose; monkeypatch.setattr(web, "_whose", lambda *a: seen.append(whose(*a)) or seen[-1])
        assert b"200 OK" in await ask() and b"200 OK" in await ask(socket.AF_INET6, "::ffff:127.0.0.1") and seen == [os.getuid()] * 2
        monkeypatch.setattr(web, "_whose", lambda *a: os.getuid() + 1); assert b"403" in await ask()
        monkeypatch.setattr(web, "_whose", lambda *a: None); assert b"200 OK" in await ask()                    # a kernel that does not say
    finally: await r.cleanup()


async def _answer(w): return w.Response(text="aboard")
