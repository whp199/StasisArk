"""The captain's door: one page, one stream of events, and a handful of verbs.

Loopback only. The Host must be ours (so no other site can pose as us), and anything that
changes something needs the token that only our own page carries.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import contextlib
import inspect
import json
import logging
import mimetypes
import os
import random
import re
import secrets
import shlex
import socket
import sqlite3
import struct
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from aiohttp import web
from aiohttp.helpers import content_disposition_header

from . import __version__, albums, crayons, holidays, keepsakes, logbook, made, mcp, memory, mirror, places, prayers, safe, slips, snap, words
from . import patterns as cuts
from . import play as plays
from .ark import SOUNDS
from .lifeboat import _at
from .bus import HALF
from .cinema import Already
from .config import OPEN
from .feasts import spell
from .feeds import FeedError
from .harness import Image, missing
from .nursery import WOKEN
from .paths import WEB
from .stasis import NoWay, because
from .tools.home import things
from .tools.projects import write_down

log = logging.getLogger("ark.web")
MOST_FILES = 2000                       # in one letter from the captain, who may put in a whole folder
PULSE = 10                              # seconds between two signs of life to an open window. One that is gone is noticed by them
CSP = "default-src 'self'; img-src 'self' data: blob:; media-src 'self' https:; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src {gallery} {projector}; script-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"


class No(Exception):
    """Refused, with a sentence for the page to show."""


VERBS: dict[str, Callable[..., Awaitable[Any]]] = {}
def verb(fn): VERBS[fn.__name__.rstrip("_")] = fn; return fn
KINDS = {"None": type(None), "str": str, "int": int, "float": (int, float), "bool": bool, "list": list, "dict": dict}


def said(x: Any) -> str:
    """For the page. A name on the captain's disk may be bytes that are no letters: they go there as escapes, and come back unharmed when it is chosen."""
    s = json.dumps(x, ensure_ascii=False, default=str)
    return json.dumps(x, default=str) if HALF.search(s) else s


def understood(fn, args: Any) -> dict[str, Any]:
    """What a button sends, as the function behind it says it takes it. An empty value counts as none, and anything else is a TypeError."""
    def fits(v, want: str) -> bool:
        kind, _, of = want.partition("[")
        return kind == "bool" if isinstance(v, bool) else isinstance(v, KINDS.get(kind, object)) and (not of or all(fits(x, of[:-1]) for x in v))
    if not isinstance(args, dict): raise TypeError("not a set of names and values")
    out, takes = {}, inspect.signature(fn).parameters
    for k, v in args.items():
        if (p := takes.get(k)) is None or p.kind is p.VAR_KEYWORD: out[k] = v; continue                 # Python itself refuses a name that is not known
        want = [w.strip() for w in str(p.annotation).split("|")]
        if v is None and "None" not in want:
            if p.default is p.empty: raise TypeError(f"{k} is empty")
            continue
        if isinstance(v, str) and "int" in want and "str" not in want and v.isdecimal(): v = int(v)
        if v is not None and not any(fits(v, w) for w in want): raise TypeError(f"{k} should be {p.annotation}, not {type(v).__name__}")
        out[k] = v
    return out


# ---- what there is to see ------------------------------------------------------------
def state(ark) -> dict[str, Any]:
    st, c = ark.store, ark.captain
    away = None
    if (left := st.get("captain:left")) and not st.get("captain:told", 0) >= left: away = logbook.while_away(ark, left)
    return {
        "version": __version__, "ship": ark.config["ship"], "problems": ark.config.problems, "sailed": bool(st.get("sailed")), "quiet": ark.quiet, "now": time.time(), "last": st.last_id(), "gallery": f"http://127.0.0.1:{ark.port + 1}",
        "captain": {"name": c.name, "room": c.room, "look": st.get("captain:look", "cap"), "wears": st.get("captain:wears"), "style": st.get("captain:style"), "chest": made.chest(ark, "captain")}, "seats": [s.view() for s in ark.seats.values()],
        "rooms": {k: {"name": n, "about": a} for k, (n, a) in places.ROOMS.items()},
        "talk": [e for x in st.last_events(240, ["say", "act", "react", "share"]) if (e := ark.doors.told(x))][-60:], "doors": ark.doors.view(),
        "table": ark.finds.on_table(8, 14), "notes": st.rows("select * from notes where off is null order by id desc limit 24"),
        "works": ark.works.list(60), "storeroom": ark.works.order(), "projects": projects(ark), "ideas": [{**i, "said": json.loads(i["said"] or "{}")} for i in st.rows("select * from ideas where done is null order by id desc limit 100")], "slips": slips.waiting(st),
        "given": ark.given.rows(), "pulls": ark.given.pulls(), "boat": ark.lifeboat.view(), "nursery": {"cradles": ark.nursery.all(), "awake": ark.nursery.awake and ark.nursery.awake["id"], "outside": ark.given.outside(), "gpu": ark.nursery.has_gpu()},
        "letters": letters(ark), "photos": photos(ark, 40), "albums": [cover(ark, a) for a in albums.shelf(ark, "captain")], "radio": radio(ark), "cinema": cinema(ark), "reactor": reactor_(ark), "away": away, "chapel": ark.chapel.view(), "feasts": ark.feasts.view(),
        "settings": {k: ark.config[k] for k in OPEN if k != "crew"}, "spent": st.spent(),
    }


def letters(ark, before: int = 1 << 60) -> list[dict]:
    """Envelopes only: the newest, and with them whatever is still unread, however long it has waited for its day."""
    rows = ark.store.rows("""select id, ts, sender, recipient, subject, opens, read, card, secret, inside is not null inside from letters where (recipient='captain' or sender='captain') and id<?
        and (id in (select id from letters where (recipient='captain' or sender='captain') and id<? order by id desc limit 60) or (? and recipient='captain' and read is null)) order by id desc""", before, before, before == 1 << 60)
    return [_unsigned(l) for l in rows]


def _unsigned(l: dict) -> dict: return {**l, "sender": None} if l["secret"] and l["sender"] != "captain" else l


def projects(ark) -> list[dict]:
    rows = ark.store.rows("select * from projects order by status='finished', updated desc limit 300")
    hung = ark.works.hung()
    for p in rows: p["with"], p["hung"] = [r["who"] for r in ark.store.rows("select who from members where project=?", p["id"])], hung[p["id"]]
    return rows


def photos(ark, n, before: int = 1 << 60, about: str = "") -> list[dict]: return [facts(p) for p in albums.box(ark, "captain", n, before, about)]


def facts(p: dict) -> dict:
    """What stands beside a photograph. What there is to see on it comes with `album`."""
    return {**{k: p[k] for k in ("id", "ts", "by_whom", "room", "caption")}, "who": [{"id": x} for x in albums.people(p)]}


def cover(ark, a: dict) -> dict:
    first = ark.store.row("select id, room from photos where id=?", a["pages"][0]["n"]) if a["pages"] else None
    return {**{k: a[k] for k in ("id", "ts", "touched", "who", "title", "about", "together")}, "readers": None if a["open"] == albums.ALL else [w for w in a["open"].split(",") if w], "n": len(a["pages"]), "cover": first, "glue": albums.may_glue(a, "captain")}


def reactor_(ark) -> dict:
    """The panel. Whose turn it is stays behind her door as well."""
    r = dict(ark.reactor.status); hid = {s.id for s in ark.seats.values() if ark.doors.behind(s.room)}
    if r.get("holder") in hid: r.update(holder=None, why="Somebody is thinking.")
    compute = getattr(ark, "compute", None)
    return {**r, "queue": [w for w in r.get("queue") or [] if w not in hid], "here": [s.id for s in ark.seats.values() if ark.clock.at_home(s)],
            "compute_pending": compute.pending_view() if compute else [], "compute_targets": compute.target_names() if compute else [],
            "colab_usage": compute.cached_colab_usage() if compute and hasattr(compute, "cached_colab_usage") else ""}


def radio(ark) -> dict:
    return {"now": ark.radio.now, "stations": {id: {"name": getattr(s, "name", id), "ok": getattr(s, "ok", True), "why": getattr(s, "why", ""), "styles": list(getattr(s, "styles", []) or [])} for id, s in ark.radio.stations.items()}}


def cinema(ark) -> dict | None:
    if not (n := ark.cinema.now): return None
    i = n["item"]
    return {**{k: v for k, v in n.items() if k not in ("item",)}, "later": ark.cinema.later, "title": i.title, "url": i.url, "by_line": i.by, "video": i.video, "embed": i.extra.get("embed", True), "youtube": i.extra.get("youtube") or (i.id if i.source == "youtube" else None)}


# ---- what the captain can do ------------------------------------------------------------
@verb
async def say(ark, text: str, to: list[str] | None = None):
    text = text.strip()
    if len(text) > 8000: raise No(f"That is {len(text)} letters, and 8000 fit into one breath. You could say it in parts, or put it into a file and enclose that in a letter.")
    to, room = [i for i in to or [] if i in ark.seats] or None, ark.captain.room
    alone = room == "chapel" and not to and not ark.floor.here(room) and not ark.floor.hailed(text)
    if text: ark.bus.emit("say", "captain", room, live=alone, text=text, to=to)      # what is said alone in the chapel is not written down


@verb
async def typing(ark): ark.floor.captain_typing()


@verb
async def go(ark, room: str):
    if not places.exists(ark, room): raise No("There is no such room.")
    if ark.doors.bars("captain", room) and room != ark.captain.room: raise No(f"The door of {places.name(ark, room)} is shut. You can knock.")
    ark.captain.spoke = time.time()                    # whoever walks somewhere is really there, and not just an open window
    ark.captain_goes(room)


@verb
async def knock(ark, who: str, words: str = ""):
    """At the shut door of a cabin. Whether it opens is up to her."""
    if not ark.doors.bars("captain", f"cabin:{who}"): return "The door is open."
    if ark.captain.room == "chapel": raise No("Not from in here. Knock when you are outside.")
    return ark.doors.knock("captain", who, words.strip())


@verb
async def door(ark, shut: bool | None = None, sign: str = "", who: str | None = None):
    """The captain's own cabin has a door as well. `who`: let her in."""
    if who: ark.doors.let_in("captain", who, tell=True) if "cabin:captain" in ark.doors.shut else None
    elif shut: ark.doors.close("captain", sign)
    elif shut is not None: ark.doors.open("captain")
    return ark.doors.view()


@verb
async def act(ark, text: str):
    text = " ".join(text.split())
    if len(text) > 400: raise No("That is more than a gesture. Without the stars around it, it is simply said.")
    ark.bus.emit("act", "captain", ark.captain.room, live=ark.captain.room == "chapel" and not ark.floor.here("chapel"), text=text)


@verb
async def react(ark, kind: str, to: int | None = None, at: str | None = None): ark.bus.emit("react", "captain", ark.captain.room, kind=kind, to=to, at=at)


@verb
async def sail(ark):
    """The first time, nobody wakes until the captain says so."""
    ark.store.set("sailed", time.time()); ark.hush(False)


@verb
async def hush(ark, quiet: bool): ark.hush(quiet)


@verb
async def older(ark, what: str, before: int, about: str = ""):
    """A card shows the newest of its kind. These are the next ones, older than that number. `about`: only photographs that have to do with these words."""
    if what not in ("letters", "works", "storeroom", "photos"): raise No("There is nothing older.")
    return letters(ark, before) if what == "letters" else ark.works.list(60, before=before, stored=what == "storeroom") if what in ("works", "storeroom") else photos(ark, 40, before, about)


@verb
async def told(ark): ark.store.set("captain:told", ark.store.get("captain:left", 0))


@verb
async def wake(ark, who: str, words: str = ""):
    if ark.captain.room == "cabin:captain": ark.doors.let_in("captain", who)          # from their own cabin the captain may call somebody in
    ok, text = ark.clock.call_up(who, by="captain", said=words)
    if not ok: raise No(text)
    return text


@verb
async def tuck(ark, who: str):
    s = ark.seats[who]
    if ark.doors.alone(s) and ark.doors.bars("captain", s.cabin): raise No(f"{words.whose(s.name)} door is shut, and when {s.they.she} go{s.they.es} to bed is up to {s.they.them}. You could knock.")
    ark.clock.send_to_bed(s, f"{ark.captain.name} says good night.", None)


@verb
async def share(ark, url: str = "", number: int | None = None, comment: str = ""):
    """A link on the table."""
    n = number or ark.finds.number(await ark.feeds.resolve((url or "").strip(), by_captain=True))
    if ark.finds.get(n) is None or (number and not ark.finds.for_captain(n)): raise No("That could not be found any more.")
    await ark.finds.share("captain", ark.captain.room, n, comment.strip()[:500])
    return {"id": n}


@verb
async def picture(ark, data: str, comment: str = "", title: str = ""):
    """A picture the captain drops into the room. It stays aboard."""
    from .feeds import Item
    head, _, body = data.partition(",")
    try: raw = base64.b64decode(body, validate=True)
    except binascii.Error: raise No("That picture could not be read.") from None
    if len(raw) > 6_000_000: raise No("That picture is too big. Six megabytes is the limit.")
    mime = head.removeprefix("data:").split(";")[0]
    if mime not in ("image/png", "image/jpeg", "image/webp", "image/gif"): raise No("Only pictures: png, jpeg, webp or gif.")
    where = ark.keep(raw, mime)
    item = Item(source="the captain", id=where, title=title.strip()[:120] or "a picture", url="", image=where, text="", extra={"local": True})
    n = ark.finds.number(item)
    ark.floor.shown[n] = Image(raw, mime)
    await ark.finds.share("captain", ark.captain.room, n, comment.strip()[:500])
    return {"id": n}


@verb
async def note(ark, text: str = "", off: int | None = None):
    if off:
        ark.store.update("notes", off, off=time.time()); ark.bus.emit("note", "captain", "galley", id=off, off=True); return
    id = ark.store.insert("notes", ts=time.time(), who="captain", text=text.strip()[:280]); ark.bus.emit("note", "captain", "galley", id=id, text=text.strip()[:280])


@verb
async def suggest(ark, text: str, to: str | None = None):
    """An idea in the jar, or on her desk. Never an order."""
    text = text.strip()[:2000]
    if not text: raise No("The note is still empty.")
    id = ark.store.insert("ideas", ts=time.time(), who="captain", to_whom=to if to in ark.seats else None, text=text)
    ark.bus.emit("suggest", "captain", None, id=id, text=text, to=to if to in ark.seats else None)
    return {"id": id}


@verb
async def idea_away(ark, id: int): ark.store.update("ideas", id, done=time.time())


@verb
async def box(ark):
    """The captain opens the suggestion box. What lies in it has been seen now."""
    return slips.opened(ark.store)


@verb
async def slip(ark, text: str, kind: str = "wish"):
    """One of the captain's own, for the Ark-itect."""
    return {"id": slips.put(ark.store, "captain", text, kind)}


@verb
async def on_slip(ark, id: int, text: str = "", done: bool | None = None): slips.write(ark.store, id, "captain", text, done)


@verb
async def slip_back(ark, id: int): slips.take_back(ark.store, id, "captain")


@verb
async def letter(ark, to: str, subject: str, body: str, opens: str | None = None, files: list[dict] | None = None):
    from .tools.social import when
    if to not in ark.seats: raise No("Nobody aboard has that name.")
    if len(body) > 20000: raise No(f"That is {len(body)} letters, and 20000 fit into one letter. The rest could go into a second one, or into a file that you enclose.")
    if files and len(files) > MOST_FILES: raise No(f"Those are {len(files)} files, and {MOST_FILES} is the most that fits into a letter.")
    at = when(opens) if opens else None
    try: parcel = ark.enclosed.pack_files([(f["name"], base64.b64decode(f["data"], validate=True)) for f in files]) if files else None          # last, so that a letter that does not go out leaves nothing behind
    except (binascii.Error, KeyError, TypeError, AttributeError): raise No("Those files could not be read.") from None
    except ValueError as e: raise No(str(e)) from None
    id = ark.store.insert("letters", ts=time.time(), sender="captain", recipient=to, subject=subject.strip()[:120] or "(no subject)", body=body[:20000], opens=at)
    it = ark.enclosed.seal(id, parcel) if parcel else None
    ark.bus.emit("letter", "captain", None, id=id, to=to, subject=subject.strip()[:120] or "(no subject)", opens=at, **({"inside": it["name"]} if it and not (at and at > time.time()) else {}))
    return {"id": id}


@verb
async def open_letter(ark, id: int):
    l = ark.store.row("select * from letters where id=? and (recipient='captain' or sender='captain')", id)
    if not l: raise No("That letter is not yours to open.")
    if l["recipient"] == "captain":
        if l["opens"] and l["opens"] > time.time(): raise No(f"It stays shut until {words.when(l['opens'])}.")
        if not l["read"]:
            ark.store.update("letters", id, read=time.time())
            if l["card"]: ark.feasts.changed()                  # it may go on the string now
    return {**_unsigned(l), "inside": ark.enclosed.look(l)}


def _open_to_captain(ark, id: int) -> dict | None:
    return ark.store.row("select * from letters where id=? and inside is not null and (sender='captain' or (recipient='captain' and (opens is null or opens<=?)))", id, time.time())


@verb
async def enclosed(ark, id: int, name: str):
    """One of the files in a letter, to read in the window. As text only: nothing of it runs."""
    l = _open_to_captain(ark, id); text = ark.enclosed.text(l, name) if l else None
    if text is None: raise No("That one cannot be read as text. Save it to open it.")
    return {"text": text}


@verb
async def work(ark, id: int):
    """What the captain sees at a frame. Looking is remembered, as it is for the girls."""
    w = ark.works.get(id)
    if not w: raise No("That frame is empty.")
    if not w.get("wrapped"): ark.works.visit(id, "captain")
    return {**w, "guests": ark.store.rows("select * from guestbook where work=? order by id", id)}


@verb
async def run_it(ark, work: int | None = None, letter: int | None = None, name: str = "", code: str = "", lang: str = "", words: str = "", wide: int = 100, tall: int = 30):
    """A program from the gallery, from a letter or from between the words, run where the captain can watch it: in a computer with nothing on it (play.py)."""
    if work is not None:
        w = ark.works.get(work)
        if not w or w.get("wrapped"): raise No("That frame is empty.")
        if (name := name or next(iter(w["runs"]), "")) not in w["runs"]: raise No("That is nothing that can be run.")
        files = ark.works.with_it(work)
    elif letter is not None:
        l = _open_to_captain(ark, letter); files = ark.enclosed.files(l) if l else {}
        if name not in plays.runs(files): raise No("That is nothing that can be run.")
    else:
        if not (end := plays.CALLED.get(lang.lower())) or not code.strip(): raise No("That is nothing that can be run.")
        name = "Main.java" if end == ".java" else f"snippet{end}"; files = {name: code[:200_000].encode("utf-8", "replace")}
    return await ark.play.start(files, name, words[:2000], wide, tall)


@verb
async def playing(ark, id: int, do: list[list] | None = None, n: int | None = None):
    """The captain's keys and mouse in it, and a sign every few seconds that somebody still looks."""
    if (seen := ark.play.hands(id, do or (), n)) is None: raise No("That program has been put away.")
    return seen


@verb
async def enough(ark, id: int): await ark.play.stop(id)


@verb
async def tidy(ark):
    """The captain asks everybody to look through their own things in the gallery. Who was asked. The captain's hands stay off what hangs there: each of them decides about her own."""
    return ark.works.please()


@verb
async def keep(ark, id: int):
    """A copy of it into the captain's own folder, where it opens without the ship (keepsakes.py)."""
    w = ark.works.get(id)
    if not w or w["wrapped"]: raise No("That frame is empty.")
    try: return await asyncio.to_thread(keepsakes.keep, snap.files_in(ark.paths.works / str(id)), w["entry"], w["kind"], w["title"], ark.name_of(w["who"]))
    except OSError as e: raise No(f"The copy could not be written: {e.strerror or e}.")


@verb
async def sign(ark, id: int, loved: str, change: str | None = None): ark.works.sign(id, "captain", loved.strip()[:600], (change or "").strip()[:600] or None)


@verb
async def star(ark, work: int | None = None, project: int | None = None, on: bool | None = None):
    """A Captain's star: a quiet nod that a piece or a project belongs in the Life Boat."""
    return ark.works.star(work=work, project=project, on=on)


@verb
async def item(ark, id: int):
    i, less = ark.finds.get(id) if ark.finds.for_captain(id) else None, ""
    if not i: raise No("That has been cleared away.")
    try: i = await ark.finds.open(id)
    except FeedError as e: less = str(e)                # its site says no more about it just now, but it is still the same thing
    return {"id": id, "less": less, "source": i.source, "title": i.title, "url": i.url, "by": i.by, "text": i.text[:20000], "image": bool(i.image), "veiled": bool(i.extra.get("veiled")), "video": i.video, "score": i.score, "when": i.when, "replies": i.replies[:60]}


@verb
async def feed(ark, source: str = "", query: str = ""):
    """The captain can leaf through the ship's library too."""
    if not source: return ark.feeds.sources()
    items = await ark.feeds.fetch(source, query, 20); ark.finds.leafed |= {ark.finds.number(i) for i in items}
    return [{"id": ark.finds.number(i), "title": i.title, "by": i.by, "text": i.text[:300], "image": bool(i.image), "veiled": bool(i.extra.get("veiled")), "video": bool(i.video), "score": i.score, "when": i.when, "url": i.url} for i in items]


@verb
async def project(ark, id: int, do: str = "look", text: str = ""):
    p = ark.store.row("select * from projects where id=?", id)
    if not p: raise No("That is not on the board.")
    if do == "note" and text.strip(): write_down(ark, id, "captain", text.strip()); ark.bus.emit("project", "captain", None, id=id, title=p["title"], action="log", note=text.strip()[:300])
    return {**p, "with": [r["who"] for r in ark.store.rows("select who from members where project=?", id)], "log": ark.store.rows("select * from project_log where project=? order by id desc limit 40", id), "works": ark.works.list(300, project=id, stored=None)}


@verb
async def photo(ark, caption: str = ""): return {"id": albums.take(ark, "captain", ark.captain.room, caption or "")}


@verb
async def album(ark, id: int):
    """What was to be seen when a photograph was taken. The page draws it again."""
    return mirror.photo(ark, albums.photo(ark, "captain", id))


@verb
async def about_photo(ark, id: int):
    """One photograph, for whoever has only its number: when, where and who, and which albums it is in."""
    p = albums.photo(ark, "captain", id)
    return {**facts(p), "in": [{"id": a["id"], "title": a["title"], "words": g["words"]} for a, g in albums.in_albums(ark).get(id, ()) if albums.may_look(a, "captain")], "yours": "captain" in (p["by_whom"], albums.lives(p))}


@verb
async def open_album(ark, id: int):
    """All its pages."""
    a = next((a for a in albums.shelf(ark, "captain") if a["id"] == id), None)
    if not a: raise No("That album is not on the shelf any more.")
    P = {p["id"]: facts(p) for p in ark.store.rows(f"select * from photos where id in ({','.join(str(g['n']) for g in a['pages']) or 0})")}
    return {**cover(ark, a), "pages": [{**g, "photo": P[g["n"]]} for g in a["pages"] if g["n"] in P]}


@verb
async def make_album(ark, id: int = 0, title: str | None = None, about: str | None = None, readers: list | None = None, together: bool | None = None, photos: list | None = None, take_out: list | None = None, order: list | None = None):
    """A new one (`id` is 0), or something changed in one. `photos`: [number, words] each. `readers`: ids, empty for the captain alone, "*" for everybody."""
    a = next((a for a in albums.shelf(ark, "captain") if a["id"] == id), None)
    if id and not a: raise No("That album is not on the shelf any more.")
    if any(w != "*" and w not in ark.seats for w in readers or ()): raise No("Nobody aboard has that name.")
    a = albums.change(ark, "captain", a, title=title, about=about, open=None if readers is None else albums.ALL if "*" in readers else ",".join(readers), together=together, photos=[(int(n), None if w is None else str(w).strip()[:albums.WORDS]) for n, w in photos or ()], take_out=map(int, take_out or ()), order=None if order is None else map(int, order))
    return {"id": a["id"]}


@verb
async def throw_away(ark, album: int = 0, photo: int = 0):
    """One of the captain's own. An album goes and its photographs stay; a photograph goes from every album."""
    if photo: return albums.throw_away(ark, "captain", photo)
    if not (a := next((a for a in albums.shelf(ark, "captain") if a["id"] == album), None)): raise No("That album is not on the shelf any more.")
    albums.burn(ark, "captain", a)


@verb
async def show_photo(ark, id: int, words: str = ""):
    """On the table, for whoever is in the room with the captain."""
    return {"id": await albums.lay_out(ark, "captain", ark.captain.room, albums.photo(ark, "captain", id), words)}


@verb
async def logbook_(ark, date: str = ""):
    """The logbook: every day there has been, or one of them to read again."""
    return logbook.day(ark, date) if date else logbook.days(ark)


@verb
async def search_log(ark, words: str = "", by: str = "", room: str = "", kind: str = "", days: int = 0, before: int = 0):
    """All days of the logbook at once: who said what, and where."""
    return logbook.find(ark, words, by, room, kind, days, before)


@verb
async def ask_to_look(ark, who: str, hands: bool = False):
    """May I see your screen? `hands`: and use your keyboard? The answer is hers, and comes by itself."""
    if ark.captain.room == "chapel": raise No(f"Not from in here. Ask {ark.seats[who].they.them} when you are outside.")
    return ark.doors.ask("captain", ark.seats[who], hands)


@verb
async def screen(ark, who: str):
    """Looking over her shoulder, if she lets the captain: what is on her screen, and what she has done since she did."""
    s, c, doors = ark.seats[who], ark.computers[who], ark.doors
    if not doors.looks("captain", s): return {"away": True, "asked": doors.waiting("captain", s)}
    since = doors.since("captain", s)
    return {"screen": s.screen, "hands": doors.types("captain", s), "always": any(g["how"] == "always" for k, g in s.shows.items() if k in ("captain", "everybody")), "recent": [e.dict() for e in s.lately if e.ts >= since and e.type in ("mutter", "tool")], "running": c.running, "visits": [h for h, at in sorted(ark.visits.get(who, {}).items(), key=lambda v: -v[1]) if at >= since], "browser": bool(c.running and doors.page("captain", s) and getattr(getattr(c, "browser", None), "current", None))}


@verb
async def help_her(ark, who: str, command: str):
    """The captain types on her computer. She sees it."""
    from .tools import Ctx
    from .tools.computer import run
    s, c = ark.seats[who], ark.computers[who]
    if not ark.doors.types("captain", s): raise No(f"The keyboard is {s.they.hers}. You can ask {s.they.them} for it.")
    if not c.running: await c.up()
    with memory.put_away(s): out = await run(Ctx(ark, s), c, command[:4000], 120, owner=s)
    cut = lambda t, n: t if len(t) <= n else f"{t[:n]} … and {len(t) - n} letters more"
    s.touched(f"{ark.captain.Called} typed on your computer: `{cut(command[:4000], 2000)}` and it answered: {cut(out, 500)}")
    if not ark.doors.types("captain", s): raise No(f"{s.name} {s.they.have} turned {s.they.her} screen away in the meantime.")
    return out


@verb
async def hand(ark, who: str, kind: str = "", x: float = 0, y: float = 0, dy: float = 0, text: str = "", key: str = ""):
    """The captain's own hand on her mouse and keys, in the page she has open. She is told, once in a while."""
    s, b = ark.seats[who], getattr(ark.computers[who], "browser", None)
    if not ark.doors.types("captain", s): raise No(f"The mouse is {s.they.hers}. You can ask {s.they.them} for it.")
    if not (b and b.current and ark.doors.page("captain", s)): raise No(f"{s.name} has no page open.")
    if kind: await b.pointer(kind, x, y, dy)
    if text or key: await b.key(text, key)
    if kind not in ("wheel", "move"): _at_it(ark, s, f"in the page you have open: {b.current[1] or b.current[0]}")


def _at_it(ark, s, where: str) -> None:
    now = time.time()
    if now - ark.hands.get(s.id, 0) > 90: ark.hands[s.id] = now; s.touched(f"{ark.captain.Called} has a hand on your mouse and keyboard, {where}")


@verb
async def her_window(ark, who: str, do: list | None = None):
    """The captain's hand in a window that a program of hers has opened: a click, a drag, keys. Then the picture is taken again, for that window does not move by itself. Nothing in `do`: only look again."""
    from .boxd import SCREEN
    from .tools import Oops
    from .tools.computer import window
    s, c, (wide, tall) = ark.seats[who], ark.computers[who], map(int, SCREEN.split("x"))
    if not ark.doors.types("captain", s): raise No(f"The mouse is {s.they.hers}. You can ask {s.they.them} for it.")
    if not (c.running and s.screen.get("window")): raise No(f"{s.name} has no window open.")
    place, line = lambda x, y: f"{round(max(0, min(1, float(x))) * (wide - 1))},{round(max(0, min(1, float(y))) * (tall - 1))}", []
    for what, *more in (do or [])[:60]:
        if what in ("click", "double", "rightclick", "move") and len(more) == 2: line += [what, place(*more)]
        elif what == "drag" and len(more) == 4: line += [what, place(*more[:2]), place(*more[2:])]
        elif what == "wheel" and len(more) == 3: line += ["wheelup" if more[0] < 0 else "wheeldown", place(*more[1:])] * min(5, abs(int(more[0])))
        elif what == "keys": line += [str(k)[:20] for k in more[:200]]
    if line:
        _at_it(ark, s, "in the window on your screen")
        with memory.put_away(s): r = await c.run("/run/bin/press " + shlex.join(line), timeout=20, guest=True)
        if r.code: raise No(r.out.strip()[:300] or "Her screen does not answer just now.")
        await asyncio.sleep(.2)
        if not ark.doors.types("captain", s): raise No(f"{s.name} {s.they.have} turned {s.they.her} screen away in the meantime.")
        if not s.screen.get("window"): return                # she has something else on her screen by now
    try: await window(s, c)
    except Oops: raise No("That window is closed now.") from None


@verb
async def watch(ark, action: str, url: str = "", number: int | None = None, n: int = 0):
    """The projector and the programme. `n`: which film on the programme."""
    c = ark.cinema
    if action == "invite":
        if number and (i := ark.finds.for_captain(number)): url = i.url
        try: waits = await c.wish(url)
        except Already as e: raise No(str(e)) from None
        except Exception as e: raise No(f"That film cannot be shown: {e}") from None
        if waits and (now := cinema(ark)): return {**now, "planned": waits}
        await go(ark, "cinema")
    elif action in ("next", "drop") and url and (n := next((i for i, x in enumerate(c.later) if x["url"] == url), -1)) < 0: raise No("It is not on the programme any more.")       # a page may be a little behind, so it says which film it means
    elif action == "next" and 0 <= n < len(c.later): await c.next(n, "captain")
    elif action == "drop" and 0 <= n < len(c.later): c.drop(n, "captain")
    elif action == "end": await c.end()
    elif action == "come":                                                    # whoever is free and likes to
        for s in ark.seats.values():
            if s.up and not s.busy and not ark.doors.alone(s) and s.room != "cinema" and ark.rng.random() < .6: s.go("cinema"); s.do("watching", c.now["item"].title if c.now else "")
    else: raise No("The projector does not know that.")
    return cinema(ark)


@verb
async def candle(ark, text: str = ""): return {"id": ark.chapel.light("captain", text)}


@verb
async def book(ark, passage: str = "", search: str = ""):
    """The Bible on its stand."""
    from . import scripture
    if search.strip(): return {"found": [{"ref": r, "text": t} for r, t in scripture.search(search, 24)]}
    p = scripture.look_up(passage.strip() or ark.chapel.today().page, 2700)
    return {"ref": p.ref, "text": p.text, "more": p.more}


@verb
async def rosary(ark, do: str = "look", mysteries: str | None = None, finished: bool = False):
    if do == "begin": return ark.chapel.kneel(mysteries)
    if do == "end": ark.chapel.rise(finished); return
    return {"today": ark.chapel.today().mysteries, "all": {k: [{"name": m, "where": w} for m, w in v] for k, v in prayers.MYSTERIES.items()}, "prayers": [{"name": n, "when": w, "text": t} for n, w, t in prayers.PRAYERS.values()]}


@verb
async def feast(ark, do: str, to: str | None = None, name: str = "", words: str = "", note: str = "", shape: str | None = None, colors: list[str] | None = None, drawing: str | None = None, number: int | None = None, room: str = "", nook: str = "", secret: bool = False, id: int | None = None):
    """The captain keeps the feast too, with the same crayons."""
    F, me = ark.feasts, "captain"
    if to and to not in ark.seats: raise No("Nobody aboard has that name.")
    match do:
        case "ornament": r = F.hang(me, name, shape, colors, drawing, number)
        case "present": r = F.wrap(me, to, number, words, note)
        case "open": r = F.unwrap(me, id)
        case "word" | "thanks" | "lantern": r = F.write(do, me, words)
        case "cake": r = dict(zip(("bean", "king"), F.slice(me)))
        case "valentine" | "envelope" | "card": r = F.card(me, to, words, what=do, shape=shape, colors=colors, drawing=drawing, front=name, secret=secret)
        case "guess": r = {"right": F.guess(me, number, to)[0]}
        case "egg": r = F.hide(me, f"{room} {nook}", room, name=name, shape=shape, colors=colors, drawing=drawing, clue=words)
        case "hunt": r = F.look(me, room, nook)
        case "fish": r = F.pin(me, to)
        case "unfish": r = {"by": F.unpin(me)}
        case "pumpkin": r = F.carve(me, name, shape, drawing)
        case "wish": r = F.wish(me)
        case "slice": r = {"whose": F.eat(me)}
        case "candles": r = F.blow(me)
        case _: raise No("That is not something one does on a feast.")
    return r


@verb
async def patterns(ark, kind: str, colors: list[str] | None = None, front: str = "", occasion: str = ""):
    """Every ready-made pattern of a kind in these colours, for the card on which one is chosen."""
    if kind not in cuts.SHAPES: raise No("There are no patterns for that.")
    col = [c for c in colors or [] if re.fullmatch(r"#[0-9a-fA-F]{6}", c)][:3]
    return {"colors": [*(cuts.PAPER.get(occasion, ()) if kind == "card" else ()), *cuts.GAY[kind]], "shapes": {s: {"kind": kind, **crayons.read(cuts.cut(kind, s, col or None, front, random.Random(s), occasion)[1])} for s in cuts.FRONTS.get(occasion, cuts.SHAPES[kind])}}


@verb
async def draw(ark, drawing: str, name: str = "", kind: str = "wall", to: str | None = None, note: str = ""):
    """Something the captain drew. It goes into the captain's chest, and a copy to whoever it is for."""
    if kind not in ("wall", "desk", "motif", "ornament"): raise No("The captain's pad makes pictures.")
    if to and to not in ark.seats: raise No("Nobody aboard has that name.")
    try: m = made.make(ark, "captain", kind, name.strip() or "a drawing", drawing)
    except (crayons.NotADrawing, made.CannotMake) as e: raise No(str(e)) from None
    if to: made.give(ark, m["id"], "captain", to); ark.bus.emit("gift", "captain", ark.captain.room, id=m["id"], to=to, name=m["name"], kind=m["kind"], note=note.strip()[:300] or None)
    return {"id": m["id"], "name": m["name"]}


@verb
async def give(ark, number: int, to: str, note: str = ""):
    """One of the captain's things for one of the girls. Both have it then."""
    m = made.get(ark, number)
    if to not in ark.seats: raise No("Nobody aboard has that name.")
    if not m or not made.has(ark, "captain", number): raise No("That is not in your chest.")
    if not made.give(ark, number, "captain", to): raise No(f"{ark.name_of(to)} already has one.")
    ark.bus.emit("gift", "captain", ark.captain.room, id=number, to=to, name=m["name"], kind=m["kind"], note=note.strip()[:300] or None)


@verb
async def calendar(ark, add: str = "", date: str = "", about: str = "", whom: str | None = None, drop: int | None = None, skip: str | None = None, on: bool = True, peek: str | None = None, year: int | None = None):
    """The wall calendar. `peek` shows how the ship would look on another day, without changing anything."""
    c = ark.feasts.calendar
    if peek: return ark.feasts.dress(holidays.datetime.datetime.fromisoformat(peek))
    if year: return [k.view() for k in c.year(year)]
    if add or whom:
        at = holidays.tidy_date(date)
        if not at: raise No("Which day? For example 2 February.")
        if whom and whom != "captain" and whom not in ark.seats: raise No("Nobody aboard has that name.")
        if whom: ark.feasts.born(whom, *at, about.strip())
        else: c.add("captain", add.strip(), *at, about=about.strip()); ark.feasts.tell("written", "captain", ark.captain.room, name=add.strip()[:80], date=spell(*at))
    if drop:
        r = next((r for r in c.own() if r["id"] == drop), None)
        if r and r["whom"] and r["whom"] != "captain" and r["who"] == r["whom"]: raise No(f"{ark.name_of(r['whom'])} chose that day. It stays on the calendar.")
        c.drop(drop)
    if skip: c.skip(skip, on)
    ark.feasts.changed()


@verb
async def tick(ark, t: float, playing: bool, over: bool = False, reel: int = 0): await ark.cinema.tick(t, playing, over, reel)


@verb
async def stuck(ark, code: int = 0, reel: int = 0): ark.cinema.stuck(code, reel)


@verb
async def tune(ark, station: str | None = None, style: str | None = None, seed: int | None = None, next: bool = False):
    try: now = await ark.radio.next() if next else await ark.radio.tune(station, style=style, seed=seed, by="captain")
    except Exception as e: raise No(str(e)) from None
    return {**radio(ark), "now": now}


@verb
async def reactor(ark, do: str = "look", id: int = 0):
    """`start`, `give_back`, `approve_job`, `decline_job`, or only a look."""
    if do == "start":
        ark.reactor.open()
        for s in ark.seats.values(): ark.clock.retry.pop(s.id, None)
        if hasattr(ark.reactor, "start"): await ark.reactor.start()
    elif do == "give_back": await ark.reactor.give_back()
    elif do in ("approve_job", "decline_job") and getattr(ark, "compute", None):
        ark.compute.decide(id, do == "approve_job")
    return reactor_(ark)


def _in_the_way(ark, s) -> str:
    """Why she cannot be reached just now, if anything is in the way. Said before anybody has pressed the bell. Being asleep is nothing in the way."""
    if s.up: return ark.clock.reachable(s)[1]
    return missing(ark, s) or ark.clock.reachable(s)[1] or (s.fault if ark.clock.retry.get(s.id, 0) > time.time() else "") or (s.why if s.state == "stasis" else "")


@verb
async def minds(ark):
    """For the bridge: which addresses answer, and with what."""
    checks = await asyncio.gather(*(ark.endpoints.check(id) for id in ark.config.endpoints), return_exceptions=True)
    return {"reached": ark.reached(), "endpoints": {id: {"kind": e.kind, "url": e.url, "key": bool(e.key()) if e.kind == "openrouter" else None, "found": e.key_env if e.key_env and os.environ.get(e.key_env) else "", "ok": getattr(h, "ok", False), "why": getattr(h, "why", str(h)), "models": getattr(h, "models", [])[:400], "start": bool(e.start)} for (id, e), h in zip(ark.config.endpoints.items(), checks)},
            "seats": {s.id: {**s.view()["mind"], "effort": s.file.mind.effort, "why": "" if ark.doors.behind(s.room) else _in_the_way(ark, s)} for s in ark.seats.values()}, "reactor": reactor_(ark)}


@verb
async def key(ark, key: str):
    """The OpenRouter key goes into a file only the captain can read. It is never sent back."""
    key = key.strip()
    if not key.startswith("sk-or-") or len(key) > 200 or any(c.isspace() for c in key): raise No("An OpenRouter key starts with sk-or-.")
    from pathlib import Path
    f = Path(ark.config.endpoints["openrouter"].key_file).expanduser()
    f.parent.mkdir(parents=True, exist_ok=True); f.touch(mode=0o600); f.chmod(0o600); f.write_text(key + "\n")
    for s in ark.seats.values(): ark.clock.retry.pop(s.id, None)


@verb
async def settings(ark, **changes):
    if "lifeboat" in changes: raise No("The Life Boat's address has a place of its own, where the ship looks at it first.")
    return ark.set(changes)


@verb
async def her(ark, who: str):
    """Her card, in her own words, and what she made and let be seen. The rest is hers, or a surprise."""
    s = ark.seats[who]
    return {"card": memory.me(s), "rewritten": ark.store.row("select count(*) n from cards where who=?", who)["n"] > 1, "made": made.shown(ark, who),
            "works": [w for w in ark.works.list(200, who)][:12], "effort": s.file.mind.effort}


@verb
async def chest(ark): return made.chest(ark, "captain", 5000)


@verb
async def wear(ark, number: int | None = None, off: str | None = None):
    """Something a girl made for the captain."""
    on = ark.store.get("captain:wears") or {}
    if off:
        on.pop(off, None)
        if off in ("hat", "costume"): on.pop("over", None)
    elif (m := made.get(ark, number or 0)) and made.has(ark, "captain", m["id"]) and m["kind"] in made.WORN:
        on[m["kind"]] = m["id"]
        if m["kind"] == "hat" and "costume" in on: on["over"] = "hat"                       # put on after the costume, so it goes on top of it
    else: raise No("That is not in your wardrobe.")
    ark.store.set("captain:wears", on); ark.bus.emit("captain", "captain", ark.captain.room, action="look", look=ark.store.get("captain:look", "cap"), wears=on)
    return on


@verb
async def furnish(ark, what: str | None = None, where: str | None = None, at: str | None = None, size: float = 1.0, wall: str | None = None, pattern: str | None = None, motif: str | None = None, floor: str | None = None, blanket: str | None = None):
    """The captain's own cabin, with the same hammer and nails the girls use."""
    from .tools.home import furnish as put
    style = put(ark, "captain", places.style_of(ark, "cabin:captain"), what=what, where=where, at=at, size=size, wall=wall, pattern=pattern, motif=motif, floor=floor, blanket=blanket)
    ark.store.set("captain:style", style); ark.bus.emit("style", "captain", "cabin:captain", style=style)
    return style


@verb
async def look(ark, look: str | None = None, costume: str | None = None):
    """The captain's uniform, and what goes over it: a costume, or the name of one of the girls. "none" takes it off.
    It is kept with the things the girls made for the captain, so every picture of the captain shows it."""
    from .tools import home
    if look is None and costume is None: raise No("Say which uniform, or which costume.")
    if look is not None and look not in things()["captains"]: raise No("That uniform is not in the wardrobe.")
    st, room, on = ark.store, ark.captain.room, dict(ark.store.get("captain:wears") or {}); was = on.pop("costume", None)
    if goes := was if costume is None else home.costume(ark, "captain", costume): on["costume"] = goes
    if goes != was: on.pop("over", None)
    if look is not None: st.set("captain:look", look)
    if goes != was: st.set("captain:wears", on)
    ark.bus.emit("captain", "captain", room, action="look", look=st.get("captain:look", "cap"), wears=on)
    if goes and goes != was and ark.captain.aboard and room != "chapel": home.show(ark, "captain", room, [{"costume": goes}])


@verb
async def unplug(ark, who: str, online: bool): ark.egress.online(who, online)


@verb
async def stop(ark): ark.stopping.set()


@verb
async def moments(ark):
    """How everything lay, and when. `new`: what had changed since the moment before."""
    return [{"name": m.name, "ts": m.ts, "why": m.why, "mine": m.by == "captain", "parts": list(m.parts), "new": [p for p, at in m.parts.items() if at == m.name]} for m in await asyncio.to_thread(ark.stasis.moments)]


@verb
async def keep_moment(ark, why: str = ""):
    try: m = await asyncio.to_thread(ark.stasis.keep, why.strip()[:120], "captain")
    except (OSError, sqlite3.Error) as e: raise No(f"That did not work: {because(e)}. The earlier moments are still there.") from None
    if not m: raise No("There is nothing to keep yet.")
    return {"name": m.name}


@verb
async def let_go(ark, moment: str): await asyncio.to_thread(ark.stasis.let_go, moment)


@verb
async def put_back(ark, moment: str, part: str):
    """One girl's files, or what they share, as they lay then. Whoever is concerned hears of it, and what lay there until now is kept."""
    if part != "shared" and part.removeprefix("home/") not in ark.seats: raise No("The ship's memory and her program go back while she is at rest: `./ark down`, and then `./ark stasis`.")
    m = ark.stasis.moment(moment); now = await asyncio.to_thread(ark.stasis.back, m.name, part)
    for s in ark.seats.values() if part == "shared" else (ark.seats[part[5:]],):
        if s.boarded: s.news.append(words.put_back(part, m.ts)); s.save()
    return {"before": now.name}


# ---- the captain's own projects, open to the girls ---------------------------------------------
@verb
async def folders(ark, under: str = ""): return await asyncio.to_thread(ark.given.folders, under)


@verb
async def survey(ark, path: str, branch: str = ""): return await ark.given.survey(path, branch)


@verb
async def open_folder(ark, path: str, to: dict[str, str], branch: str = "", about: str = ""): return await ark.given.give(path, to, branch, about)


@verb
async def change_folder(ark, id: int, to: dict[str, str] | None = None, about: str | None = None): await ark.given.regive(id, to, about)


@verb
async def close_folder(ark, id: int): await ark.given.take_back(id)


@verb
async def pull(ark, id: int): return await ark.given.pull(id)


@verb
async def pull_do(ark, id: int, do: str, text: str = "", tip: str = "", base: str = ""):
    await ark.given.act(id, do, "captain", text, tip, base); return await ark.given.pull(id)


# ---- the Life Boat ----------------------------------------------------------------------------
@verb
async def boat_propose(ark, work: int, kind: str = "", title: str = "", about: str | None = None):
    """The captain would like a piece from the gallery to go out into the world."""
    p = await ark.lifeboat.propose("captain", kind, title, about, work=work); return {"id": p["id"], "said": p["said"]}


@verb
async def boat_look(ark):
    """What would go out now. It asks out there, so only when the captain would like to know."""
    w = await ark.lifeboat.before("captain")
    return {"commit": w["commit"], "base": w["base"], "address": ark.lifeboat.address, "goes": w["goes"], "rest": [x["path"] for x in w["rest"]], "never": w["never"], "flags": w["flags"], "bytes": w["bytes"], "boat": ark.lifeboat.view()}


@verb
async def boat_send(ark, commit: str): w = await ark.lifeboat.send("captain", commit); return {"n": len(w["goes"]), "address": w["address"]}


@verb
async def boat_take_out(ark, folder: str): return {"said": await ark.lifeboat.take_out("captain", folder)}


@verb
async def boat_address(ark, url: str): return await ark.lifeboat.give_address(url)


# ---- the nursery ------------------------------------------------------------------------------
def _cradle(ark, id: int) -> dict: c = ark.nursery.get(id); return {**c, "at": _at(ark.nursery.top / str(id) / str(c["state"]))}


@verb
async def cradle(ark, id: int): return _cradle(ark, id)


@verb
async def cradle_wake(ark, id: int, say: str = "", state: int | None = None, gpu: str = "auto"):
    """The captain wakes one of them. What they said to it and what it answered is heard in the nursery, and the first words of all are kept."""
    w = await ark.nursery.wake("captain", id, say, state=state, gpu=gpu); ark.nursery.tidy(id); mark = f"{WOKEN}{id}-"
    kinds = {n: snap.TYPES.get(Path(n).suffix[1:].lower()) for n in w.made}
    heard = [{"name": n, "at": ark.keep(w.made[n], k, mark)} for n, k in [(n, k) for n, k in kinds.items() if k in SOUNDS][:6]]          # a picture comes from the darkroom instead: a drawing may bring a script of its own
    return {"id": w.id, "n": w.n, "state": w.state, "asked": w.asked, "said": w.said, "more": w.more, "stumbled": w.stumbled, "seconds": w.seconds, "code": w.code, "late": w.late, "trouble": w.trouble, "made": list(w.made), "left": w.left, "first": w.first, "about": w.about, "on_gpu": w.on_gpu, "picture": ark.keep(w.picture, "image/jpeg", mark) if w.picture else None, "sounds": heard}


@verb
async def cradle_render(ark, id: int, entry: int):
    """Render an inline SVG saved in a cradle's book entry through the isolated darkroom."""
    img, about = await ark.nursery.render_entry(id, entry)
    return {"picture": ark.keep(img, "image/jpeg", f"{WOKEN}book-{id}-"), "about": about}


@verb
async def cradle_write(ark, id: int, kind: str, text: str = "", how: str = "", n: int | None = None): ark.nursery.tend("captain", id, kind, text, how, n); return _cradle(ark, id)


@verb
async def cradle_edit(ark, id: int, entry: int, text: str = "", how: str | None = None):
    """Fix a typo in an entry the captain wrote themselves."""
    ark.nursery.edit_entry("captain", id, entry, text, how); return _cradle(ark, id)


@verb
async def cradle_lay(ark, path: str, name: str = "", what: str = "", learnt_from: str = "", wakes_with: str = "", wish: str = "", makers: list[str] | None = None, child_of: list[int] | None = None, id: int | None = None, changed: str = ""):
    """Something of the captain's own, copied off their disk. With `id` it is a newer state of one that lies there."""
    if any(w not in ark.seats for w in makers or ()): raise No("One of those who made it with you is not aboard.")
    if {*(child_of or ())} - {c["id"] for c in ark.nursery.all()}: raise No("One of those that it comes from does not lie here any more.")
    c = await ark.nursery.lay_in("captain", path, name, what, learnt_from, wakes_with, wish, makers or (), child_of or (), id, changed)
    return {"id": c["id"], "state": c["state"], "n": len(c["files"]), "runs": c["runs"], "stayed": c["stayed"], "up": c["up"], "line": c["line"] if c["anew"] else ""}


@verb
async def cradle_rest(ark, id: int, on: bool): ark.nursery.rest("captain", id, on); return _cradle(ark, id)


@verb
async def cradle_prune(ark, id: int, state: int):
    """Remove a single bad or superseded state of one of the captain's cradles."""
    await ark.nursery.prune("captain", id, state); return _cradle(ark, id)


@verb
async def cradle_export(ark, id: int):
    """Keep a copy of all states and the book of any cradle on the captain's disk without removing it."""
    return {"at": await ark.nursery.export("captain", id)}


@verb
async def cradle_home(ark, id: int): return {"at": await ark.nursery.home("captain", id)}


# ---- plumbing ------------------------------------------------------------------------------
def make_app(ark) -> web.Application:
    token, ship, booth = secrets.token_urlsafe(24), f"127.0.0.1:{ark.port}", f"localhost:{ark.port}"
    ark.page_token = token
    flowing: set[asyncio.Task] = set()              # answers without an end; they are let go when the ship closes

    async def projector(request: web.Request) -> web.StreamResponse:
        """Under its other name the same door leads to the projector and nowhere else. YouTube's script runs in there, out of reach of the ship's page."""
        if request.path == "/": raise web.HTTPFound(f"http://{ship}/")
        f = {"/projector": "projector.html", "/projector.js": "ui/projector.js"}.get(request.path)
        if not f or request.method != "GET": return web.Response(status=404)
        return web.FileResponse(WEB / f, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "strict-origin-when-cross-origin",
            "Content-Security-Policy": f"default-src 'none'; style-src 'unsafe-inline'; script-src 'self' https://www.youtube.com; frame-src https://www.youtube-nocookie.com https://www.youtube.com; frame-ancestors http://{ship}"})

    @web.middleware
    async def ours(request: web.Request, handler):
        if request.host not in (ship, booth): return web.Response(status=421, text="This is a private ship.")
        if request.host == booth: return await projector(request)
        if request.path != "/mcp":
            if request.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none"): return web.Response(status=403, text="Not from there.")
            if request.method not in ("GET", "HEAD") and not secrets.compare_digest(request.headers.get("X-Ark", ""), token): return web.Response(status=403, text="Not without the token.")
        r = await handler(request)
        if not r.prepared: r.headers.setdefault("X-Content-Type-Options", "nosniff"); r.headers.setdefault("Referrer-Policy", "no-referrer"); r.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        return r

    async def index(request):
        """The files of the page get a new address whenever one of them has changed: a browser that kept some of the old ones would mix them with the new, and the window would stay dark."""
        stamp = max(f.stat().st_mtime_ns for f in WEB.rglob("*") if f.is_file())
        html = (WEB / "index.html").read_text().replace("{{token}}", token).replace('"/web/', f'"/web-{stamp:x}/')
        return web.Response(text=html, content_type="text/html", headers={"Cache-Control": "no-store", "Content-Security-Policy": CSP.format(gallery=f"http://127.0.0.1:{ark.port + 1}", projector=f"http://localhost:{ark.port}")})

    async def file(request):
        f = (WEB / request.match_info["name"]).resolve()                                                # "no-cache": the browser may keep it, but asks each time whether it is still the same
        return web.FileResponse(f, headers={"Cache-Control": "no-cache"}) if f.is_relative_to(WEB.resolve()) and f.is_file() else web.Response(status=404)

    async def get_state(request): return web.json_response(state(ark))

    async def stream(request):
        if not secrets.compare_digest(request.query.get("t", ""), token): return web.Response(status=403)
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream", "Cache-Control": "no-store", "X-Accel-Buffering": "no"})
        await r.prepare(request)
        after = int(request.headers.get("Last-Event-ID") or request.query.get("after") or ark.store.last_id())
        ark.window(True)
        async def beat():
            try:
                while True: await asyncio.sleep(PULSE); await r.write(b": beat\n\n")
            except ConnectionError: me.cancel()                  # the window is gone. On a quiet ship nothing else would say so
        pulse, me = asyncio.create_task(beat()), asyncio.current_task(); flowing.add(me)
        try:
            async for ev in ark.bus.stream(after):
                if (told := ark.doors.told(ev)) is not None: await r.write((f"id: {ev.id}\n" if ev.id else "").encode() + b"data: " + json.dumps(told, ensure_ascii=False).encode() + b"\n\n")
        except (ConnectionError, asyncio.CancelledError): pass
        finally: flowing.discard(me); pulse.cancel(); ark.window(False)
        return r

    async def do(request):
        fn = VERBS.get(request.match_info["verb"])
        if not fn: return web.json_response({"error": "There is no such thing to do."}, status=404)
        try:
            args = understood(fn, await request.json() if request.can_read_body else {})
            if "who" in args and args["who"] not in ark.seats: raise No("Nobody aboard has that name.")
            return web.json_response({"ok": True, "result": await fn(ark, **args)}, dumps=said)
        except (No, *_kind()) as e: return web.json_response({"error": str(e)}, status=409)
        except (TypeError, KeyError, ValueError, OverflowError) as e:
            log.warning("%s: %s", request.path, e); return web.json_response({"error": "The ship did not understand that."}, status=400)
        except Exception as e:
            log.exception("%s", request.path); return web.json_response({"error": f"Something went wrong ({type(e).__name__}). It is in the log."}, status=500)

    async def seen(request):
        f = ark.paths.cache / "seen" / request.match_info["name"]
        return web.FileResponse(f, headers={"Cache-Control": "max-age=31536000, immutable"}) if "/" not in request.match_info["name"] and f.is_file() else web.Response(status=404)

    async def scene(request):
        """What the darkroom is asked to draw. A ticket is good for one picture."""
        s = ark.scenes.get(request.match_info["ticket"])
        return web.json_response(s, headers={"Cache-Control": "no-store"}) if s else web.Response(status=404)

    async def drawings(request):
        """Things made by hand, as far as the captain may see them, and not whose they are: a card may have come without a name. They never change, so the page asks for each of them once."""
        may = made.for_captain(ark); ids = [int(n) for n in request.query.get("ids", "").split(",") if n.isdigit() and int(n) in may]
        return web.json_response({n: {k: v for k, v in m.items() if k not in ("who", "name", "about")} for n, m in made.drawings(ark, ids).items()})

    async def made_picture(request):
        f = ark.paths.data / "made" / request.match_info["name"]
        return web.FileResponse(f, headers={"Cache-Control": "max-age=31536000, immutable"}) if f.is_file() else web.Response(status=404)

    async def pic(request):
        """The picture that belongs to a number, from the ship's own copy, so no other site hears from the captain's browser."""
        i = ark.finds.for_captain(int(request.match_info["n"]))
        if not i or not i.image: return web.Response(status=404)
        if i.image.startswith("/seen/"): raise web.HTTPFound(i.image)
        try: f = await asyncio.wait_for(ark.feeds.cached(i.image), 15)
        except Exception: f = None
        return web.FileResponse(f, headers={"Cache-Control": "no-cache"}) if f else web.Response(status=404)          # after the way back to an earlier day the numbers are given again

    async def carried(request):
        """What lay in a letter, for the captain to keep. Always as a download, and never as a page of the ship's own."""
        l = _open_to_captain(ark, int(request.match_info["n"]))
        if not l or not ark.enclosed.folder(l).exists(): return web.Response(status=404)
        name, what = await asyncio.to_thread(ark.enclosed.carry, l); mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        head = {"Content-Disposition": content_disposition_header("attachment", filename=name), "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox", "Cache-Control": "no-store"}
        return web.FileResponse(what, headers={**head, "Content-Type": mime}) if isinstance(what, Path) else web.Response(body=what, headers={**head, "Content-Type": mime})

    async def thumb(request):
        w = ark.works.get(int(request.match_info["n"]))
        f = ark.paths.works / str(w["id"]) / w["thumb"] if w and w.get("thumb") else None
        f = f if f and f.is_file() else (ark.paths.cache / w["thumb"] if w and w.get("thumb") else None)
        return web.FileResponse(f, headers={"Cache-Control": "no-cache"}) if f and f.is_file() else web.Response(status=404)          # a newer one may hang there tomorrow

    async def aboard(request):
        """The picture on the front of something in the Life Boat."""
        p = ark.lifeboat.here.get(request.match_info["at"]); kind = mimetypes.guess_type(p["cover"])[0] if p and p["cover"] else None
        if kind not in ("image/png", "image/jpeg", "image/webp", "image/gif", "image/avif"): return web.Response(status=404)
        try: data = await asyncio.to_thread(safe.read_beneath, ark.paths.lifeboat, f"{p['folder']}/{p['cover']}")
        except OSError: return web.Response(status=404)
        return web.Response(body=data, content_type=kind, headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"})

    async def shoulder(request):
        """Her browser as it moves, as a stream of pictures, only while somebody looks, and only while she lets them."""
        who = request.match_info["who"]
        c = ark.computers.get(who); may = lambda: ark.doors.page("captain", ark.seats[who])
        if not c or not c.running or not may(): return web.Response(status=404)
        q: asyncio.Queue[bytes] = asyncio.Queue(2)
        def frame(b: bytes) -> None:
            if not may(): return                       # asked now, and not when it is sent: by then she may have closed her diary again
            if q.full(): q.get_nowait()
            q.put_nowait(b)
        stop = c.browser.watch(frame)
        r, me, b = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace; boundary=frame", "Cache-Control": "no-store"}), asyncio.current_task(), b""; flowing.add(me)
        try:
            await r.prepare(request)
            while True:
                with contextlib.suppress(asyncio.TimeoutError): b = await asyncio.wait_for(q.get(), 600)          # nothing new for ten minutes: the same picture again, or the line would break off under the captain's hand
                if not ark.doors.looks("captain", ark.seats[who]): break
                await r.write((b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(b)).encode() + b"\r\n\r\n" + b + b"\r\n") * 2)          # twice, as in `window` below: Chrome shows a picture only when the next one begins, and after a click there may be none for a long time
        except (ConnectionError, asyncio.CancelledError, asyncio.TimeoutError): pass
        finally: flowing.discard(me); stop()
        return r

    async def window(request):
        """The window that a program of theirs has opened, as it moves, while the captain watches it."""
        p = ark.play.now
        if not p or p.id != int(request.match_info["n"]) or p.off: return web.Response(status=404)
        wake, me = asyncio.Event(), asyncio.current_task(); p.eyes.add(wake); flowing.add(me); wake.set()
        r = web.StreamResponse(headers={"Content-Type": "multipart/x-mixed-replace; boundary=frame", "Cache-Control": "no-store"})
        try:
            await r.prepare(request)
            while not p.off:
                await wake.wait(); wake.clear()
                if b := p.picture: await r.write((b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(b)).encode() + b"\r\n\r\n" + b + b"\r\n") * 2)          # Chrome shows a picture only when the next one begins
        except (ConnectionError, asyncio.CancelledError): pass
        finally: flowing.discard(me); p.eyes.discard(wake)
        return r

    async def glass(request):
        """The picture on her screen, while it is there and she lets the captain see it."""
        s = ark.seats.get(request.match_info["who"])
        if not s or not s.picture or s.picture[0] != request.match_info["name"] or not ark.doors.looks("captain", s): return web.Response(status=404)
        return web.Response(body=s.picture[1], content_type="image/png" if s.picture[1][:4] == b"\x89PNG" else "image/jpeg", headers={"Cache-Control": "no-store"})

    async def music(request): return await ark.radio.stream(request)

    async def last_call(app) -> None:
        if ark.radio and ark.radio.now: await ark.radio.tune(None)
        for t in list(flowing): t.cancel()

    app = web.Application(middlewares=[ours], client_max_size=12 << 20); app.on_shutdown.append(last_call)
    app.router.add_get("/", index)
    app.router.add_get(r"/web{stamp:(?:-[0-9a-f]+)?}/{name:.+}", file)
    app.router.add_get("/api/state", get_state); app.router.add_get("/api/stream", stream); app.router.add_post("/api/{verb}", do)
    app.router.add_get("/scene/{ticket}", scene); app.router.add_get("/made", drawings); app.router.add_get(r"/made/{name:[0-9a-f]+\.\w+}", made_picture)
    app.router.add_get("/seen/{name}", seen); app.router.add_get(r"/pic/{n:\d+}", pic); app.router.add_get(r"/thumb/{n:\d+}", thumb); app.router.add_get(r"/enclosed/{n:\d+}", carried); app.router.add_get("/aboard/{at:[^/]+/[^/]+}", aboard)
    app.router.add_get("/shoulder/{who}", shoulder); app.router.add_get("/glass/{who}/{name}", glass); app.router.add_get("/radio", music); app.router.add_get(r"/window/{n:\d+}", window)
    app.router.add_route("*", "/mcp", mcp.handler(ark))
    return app


def _kind() -> tuple[type[Exception], ...]:
    """Errors whose message is already a sentence for people."""
    from .scripture import NotThere
    from .tools import sentences
    return *sentences(), NotThere, NoWay, slips.NotOnASlip


def _whose(peer: tuple, here: tuple) -> int | None:
    """To which account the program at the other end of this line belongs. The kernel knows it. None if it does not say."""
    ask = struct.pack("=BBBBI", socket.AF_INET, socket.IPPROTO_TCP, 0, 0, 0xffffffff) + struct.pack("!HH", peer[1], here[1]) + b"".join(socket.inet_aton(a) + bytes(12) for a in (peer[0], here[0])) + bytes(4) + b"\xff" * 8
    try:
        with socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 4) as s:                   # NETLINK_SOCK_DIAG
            s.settimeout(1); s.send(struct.pack("=IHHII", 16 + len(ask), 20, 1, 1, 0) + ask); answer = s.recv(8192)
        return struct.unpack_from("=I", answer, 80)[0] if struct.unpack_from("=H", answer, 4)[0] == 20 else None
    except (OSError, struct.error): return None


@web.middleware
async def _only_the_captain(request: web.Request, handler):
    """Other people can have an account on this computer. The ship is not theirs, and it could show them the captain's folders."""
    peer, here = (request.transport.get_extra_info(k) if request.transport else None for k in ("peername", "sockname"))
    if isinstance(peer, tuple) and isinstance(here, tuple) and _whose(peer[:2], here[:2]) not in (None, 0, os.getuid()): return web.Response(status=403, text="This ship belongs to somebody else.")
    return await handler(request)


async def serve(ark) -> list[web.AppRunner]:
    runners = []
    for app, port in ((make_app(ark), ark.port), (ark.works.app(), ark.port + 1)):
        if app is None: continue
        app.middlewares.insert(0, _only_the_captain)
        # Cookies do not care about ports: a browser brings along those of every program on this computer, and all of them have to fit.
        r = web.AppRunner(app, access_log=None, shutdown_timeout=2, max_field_size=1 << 17); await r.setup(); await web.TCPSite(r, "127.0.0.1", port).start(); runners.append(r)
    return runners
