"""Customs: what is in it that wants to go out, and whose is it?

What leaves with the Life Boat cannot be called back. So every file that is to go out is compared with what was said,
written and made aboard, once, on the day it is proposed, and so is what is packed into it. Whoever something of it
belongs to is asked, the captain like everybody else, and as long as somebody has not said yes it stays here.

It knows a file if it is the same to the last letter, and words if enough of them stand in a row (known.py). That is all it
can do. What a picture shows, what a song says, or what somebody tells in other words, it does not know. That is what the
second pair of eyes is for.

What came without a name keeps that to itself: neither a question nor whom the ship asks may tell whose it was.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import math
import os
import pwd
import re
import sqlite3
import time
from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from . import enclosed, snap, words
from .harbour import HEAVY, SECRET, TEXTS, NotNow, _git
from .known import JOINED, TERMS, git_name, prints, reads, sevens, shared, there, unpacked, views
from .memory import _written
from .store import SHUT_IN

log = logging.getLogger("ark.customs")
MOST = 200 << 20                        # bytes that come in with one request
SMALL = 64                              # bytes: two files as short as that can be the same without anybody having copied anything
SEALED = 750                            # bytes: something packed into a page that nobody can read. What is shorter is a number, or a mark of some kind
MUCH = 32 << 20                         # bytes of a page or a document that lies aboard, with its pictures. What is longer is not read
HARMLESS = {".gitignore", ".gitkeep", ".editorconfig", ".nojekyll"}
NOBODY = {"root", "user", "captain", "admin", "ubuntu", "guest"}          # a login that leads to nobody
AWAY = "The ship cannot look just now into something that it has to compare this with, so nothing goes in. It may work again in a moment, and if it stays like that, the captain should know."
HERS = "words from your diary or your notes"
PRIVATE = {HERS, SHUT_IN, "from a letter of yours", "from your diary", "from your own notes", "from your card", "what you said with a candle", "from the suggestion box", "the same file as in a letter of yours", "the same as in a letter of yours"}          # where nobody else can read it, or only the one it was for. If the same came without a name as well, then to ask her by name would tell whose it was
Theirs, Marks = dict[str, dict[str, str]], dict[str, dict[str, list[str]]]          # blob → who → how she knows it again, each of them in a line of its own, or the words by which
_DATA = "coalesce(json_extract(data,'$.{}'),'')"
NOTE, THINGS = "what you wrote under a piece of yours", ("from your piece", "from an earlier piece", "from your project", "from \"")
SAID_SO, BEFORE = "you have said something about this very file before", re.compile(r"(?:packed into it, )?(?:from|the same file as in) \"[^\"]*\", which you had proposed for the Life Boat")
SAID = (                                # where words of somebody's are written down: whose they are, when, what, whether she has left her name off, and how she knows them again
    ("select sender, ts, coalesce(subject,'')||char(10)||coalesce(body,''), secret from letters", "from a letter of yours"),
    ("select who, ts, json_extract(data,'$.text'), 0 from events where type in ('say','act') and not coalesce(json_extract(data,'$.behind'), 0)", "something you said"),
    ("select who, ts, json_extract(data,'$.text'), 0 from events where type in ('say','act') and json_extract(data,'$.behind')", SHUT_IN),
    ("select who, ts, json_extract(data,'$.sign'), 0 from events where type='door' and json_extract(data,'$.sign') is not null", "what stood on your door"),
    ("select who, ts, json_extract(data,'$.note'), 0 from events where type='gift'", "what you wrote to a gift"),
    ("select who, ts, coalesce(summary,'')||char(10)||coalesce(text,''), 0 from diary", "from your diary"),
    ("select who, ts, text, 0 from memories", "from your own notes"),
    ("select who, ts, text, 0 from promises", "from your own notes"),
    ("select who, ts, coalesce(text,'')||char(10)||coalesce(next,'')||char(10)||coalesce(how,''), 0 from wants", "from your own notes"),
    ("select who, ts, coalesce(name,'')||char(10)||coalesce(about,''), 0 from days", "what you wrote about a day"),
    ("select who, ts, text, 0 from cards", "from your card"),
    ("select who, ts, text, 0 from candles", "what you said with a candle"),
    (f"select who, ts, {_DATA.format('text')}||char(10)||{_DATA.format('words')}||char(10)||{_DATA.format('note')}||char(10)||{_DATA.format('clue')}, 0 from feast", "what you wrote on a feast"),
    ("select who, ts, coalesce(loved,'')||char(10)||coalesce(change,'')||char(10)||coalesce(crossed,''), 0 from guestbook", "what you wrote into a guestbook"),
    ("select who, ts, note, 0 from works", NOTE),
    ("select who, ts, about, 0 from made", "what you wrote about something you made"),
    ("select who, ts, text, 0 from notes", "a note of yours"),
    ("select who, ts, text, 0 from ideas", "an idea of yours"),
    ("select j.key, i.ts, j.value, 0 from ideas i, json_each(i.said) j where i.said is not null", "what you said about an idea"),
    ("select who, ts, comment, 0 from shares where not coalesce(json_extract(data,'$.behind'), 0)", "what you said about a find"),
    ("select who, ts, comment, 0 from shares where json_extract(data,'$.behind')", SHUT_IN),
    ("select by_whom, ts, caption, 0 from photos", "what you wrote under a photograph"),
    ("select who, ts, coalesce(title,'')||char(10)||coalesce(about,''), 0 from albums", "what you wrote into an album"),
    ("select json_extract(p.value,'$.by'), a.ts, json_extract(p.value,'$.words'), 0 from albums a, json_each(a.pages) p", "what you wrote into an album"),
    ("select owner, created, about, 0 from projects", "what you wrote about a project"),
    ("select who, ts, text, 0 from project_log", "what you wrote about a project"),
    ("select who, ts, coalesce(title,'')||char(10)||coalesce(text,''), 0 from pulls where whom<>'seniors'", "what you wrote about a pull request"),
    ("select who, ts, text, 0 from pull_words", "what you wrote about a pull request"),
    ("select 'captain', ts, about, 0 from given where own is null", "what you wrote about a project of yours"),
    ("select who, ts, text, who is null from slips", "from the suggestion box"),
    ("select by_whom, ts, text, 0 from slip_words", "from the suggestion box"),
)


@dataclass(slots=True)
class Piece:
    title: str
    makers: list[str]
    whole: list[str] = field(default_factory=list)          # by what it is known, whatever is in it: only if it does not lie there yet
    part: dict[str, str] = field(default_factory=dict)      # who else has a part in it, and why the ship thinks so
    under: str = ""                                         # the licence under which it goes out, for whoever reads it


@dataclass(slots=True)
class Found:
    """Who is to be asked, why, and about what. A `what` is the name that git has for what is in a file, and behind it stands "=licence folder" if the piece in that folder goes out under another licence than the usual one. With "-" before it, it is about its going away, and with "!" about something that nobody has said yes to by merely proposing it. "/folder" and "#number" are a piece as a whole."""
    never: list[str] = field(default_factory=list)                          # why it cannot go out as it is, whoever says yes
    needs: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    made: set[str] = field(default_factory=set)                             # those of the reasons that only say who has made it
    less: dict[tuple[str, str], str] = field(default_factory=dict)          # what somebody else may hear of her and of a reason, who has to answer for her because she is not aboard any more
    where: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))          # in which piece each `what` is
    pieces: set[str] = field(default_factory=set)                           # which pieces it is about, by their folders
    cards: list[tuple] = field(default_factory=list)                        # what stands on the cards of those, and what stood there before
    keys: set[str] = field(default_factory=set)                             # and as "/folder" and "#number"
    papers: set[str] = field(default_factory=set)                           # and of what is asked the files that the ship writes, a card for example. They are other ones as soon as another licence stands in them
    decides: str = ""                                                       # why nobody but the captain takes it in this time
    back: list[str] = field(default_factory=list)                           # and what they had said no to, which is over if they do
    paths: set[str] = field(default_factory=set)                            # every file that comes
    brings: dict[str, str] = field(default_factory=dict)                    # and those of which nobody else is known to be the owner: with which piece, and by whom that is, as json
    terms: list[str] = field(default_factory=list)                          # under which licence
    mere: dict[str, int] = field(default_factory=dict)                      # what a no would be about, for whoever has to answer: 1 for nothing but the licence, 2 for that as well, and 0 for all that is hers

    def ask(self, who: str, why: str, *what: str, less: str = "", at: str = "") -> None:
        self.needs.setdefault(who, {}).setdefault(why, []).extend(what); self.less[who, why] = less
        for x in what: self.where[x].add(at)


def look(files: list[dict], pieces: dict[str, Piece], theirs: dict[str, dict[str, str]], knows: Callable[[str, str], bool] = lambda who, what: False, limit: int = MOST, alone: bool = False) -> Found:
    """`files` as harbour.cargo has found them, `pieces` by their folders, `theirs` as `compare` has found it out about each blob. `yes` in one of them: what a yes to it is about. `stays`: it lies there already, and only the licence is another one. `knows`: whether that one has said yes to it herself, so that nobody has to hear that it is hers. `alone`: the captain is the one who proposes this."""
    new = [x for x in files if not x.get("stays")]; f = Found(paths={x["path"] for x in new if x["kind"] != "gone"})
    if (all := sum(x["size"] for x in new if x["kind"] != "gone")) > limit: f.never.append(f"Together that is {all >> 20} MB, and {limit >> 20} is the most that goes in one step.")
    for x in files:
        path, kind, gone, blob, stays, yes = x["path"], x["kind"], x["kind"] == "gone", x["blob"], x.get("stays"), x.get("yes", x["blob"]); name, last, at = words.quoted(path), path.rpartition("/")[2], place(path)
        if x["odd"] and not gone: f.never.append(f"There are letters in the name of {name} that nobody can see, or read.")
        if kind == "link": f.never.append(f"{name} is a link, and out there it would lead nowhere, or somewhere else.")
        if kind == "module": f.never.append(f"{name} is another repository. Out there it would be an empty folder.")
        if kind == "heavy": f.never.append(f"{name} has {x['size'] >> 20} MB. {HEAVY >> 20} is the most that a single file may have out there.")
        if last.lower() == "head" and not gone: f.never.append(f"{name} needs another name. With a file called HEAD, git can take the folder around it for a repository of its own, with settings that start programs.")
        if kind in ("link", "module", "heavy"): continue
        if p := pieces.get(at):
            title = f"\"{words.quoted(p.title)}\""; what = [f"-{x['old']}"] if gone else [yes, *p.whole]; f.made.add(why := f"{title} is yours, or partly yours." + (" Something of it would be taken out." if gone else ""))
            for w in p.makers: f.ask(w, why, *what, less=title, at=at)
            for w, how in p.part.items(): f.ask(w, how, *what, less=title, at=at); f.made.add(how)
        if gone: continue
        beware = lambda why: None if stays else f.ask("captain", f"{name}: {why}", f"!{blob} {path}", at=at)
        if x["named"]: beware(f"there is something in it that leads to you: {words.listed([words.quoted(n) for n in x['named'][:4]])}.")
        if x["key"] or SECRET.fullmatch(last): beware("that looks like a key, a password or a secret.")
        if any(s.startswith(".") and s not in HARMLESS for s in path.split("/")): beware("a hidden file. Some of those make a server do something by itself.")
        if x.get("place"): beware("there is something in it that says where it was taken.")
        if kind == "shut": beware("the ship cannot read what is in it, so it cannot say whether something of yours is.")
        elif any(h["kind"] == "shut" and h["size"] > SEALED for h in x.get("holds", ())): beware("there is something packed into it that the ship cannot read.")
        if any(h["kind"] == "text" and h["text"] is None for h in (x, *x.get("holds", ()))): beware("that is more text than the ship can compare with what was said aboard.")
        for who, hows in theirs.get(blob, {}).items():
            if not (why := "; ".join(how for how in hows.split("\n") if not (p and who in p.makers and (how == SAID_SO or BEFORE.match(how))))): continue          # to whoever stands on the card of this one that is no news
            if not who.startswith("?") or (w := who[1:]) and knows(w, yes): f.ask(who.lstrip("?"), f"{name}: {why}", yes, less=f"Something in {name}", at=at)          # not because a card says that she has made it: whoever writes one could try name after name
            elif not w and (stays or not (alone and p and p.makers == ["captain"])): continue          # a slip without a name. If one of them has made this, she may have written that as well, and then to say so would tell
            elif (no := f"There is something in {title} that came without a name, so it cannot go out under {p.under}." if stays else f"{name}: " + (f"these words are from something that came without a name, so they have to stay here: {words.listed(some)}." if (some := re.findall(r'"[^"]*"', why)) else "there is a file in it that came without a name. So that has to stay here.")) not in f.never: f.never.append(no)
    return f


def place(path: str) -> str: return "/".join(path.split("/")[:2])          # the folder of a piece


async def captains(ark, address: str = "") -> list[str]:
    """What leads to the captain: the name aboard and the one in their system, their login, their home, and how git knows them, everywhere and in the projects that they have opened. What stands in the Life Boat's own address everybody can read there anyway."""
    aboard, login, full, mail = ark.captain.name if ark.captain.name != "Captain" else "", "", [], []
    with contextlib.suppress(KeyError): me = pwd.getpwuid(os.getuid()); login = me.pw_name; full.append(me.pw_gecos.split(",")[0])
    for at, where in ((Path.home(), ["--global"]), *((g["path"], []) for g in ark.given._rows() if g["kind"] == "git" and not g["own"])):
        with contextlib.suppress(NotNow, OSError):
            for key, into in (("user.name", full), ("user.email", mail)): into += (await _git(at, "config", *where, "--includes", "--get-all", key, seconds=5))[1].decode("utf-8", "replace").split("\n")
    names, public = [aboard, login, str(Path.home()), *full, *mail, *(w for n in (aboard, *full) for w in re.findall(r"\w+", n) if n.islower() or not w.islower())], set(re.findall(r"[\w-]+", address.lower()))          # not the "of the" in one, which stands in every text
    return sorted({n.strip() for n in names if len(n.strip()) > (1 if JOINED.search(n) else 2) and n.strip().lower() not in NOBODY | public})


@dataclass(slots=True)
class _Load:
    """What is compared, by the name that git has for what is in it: its words, how long it is, and whether it looks as if it were there for everybody."""
    texts: dict[str, str]
    sizes: dict[str, int]
    common: set[str]
    also: dict[str, str]                                             # the same, by the names that a few repositories have for it
    rows: dict[str, set[int]] = field(default_factory=dict)          # the sevens of each text
    every: set[int] = field(default_factory=set)                     # and of all of them
    long: set[int] = field(default_factory=set)
    read: int = 0                                                    # bytes that were looked through so far

    def spell(self) -> None: self.rows = {b: set().union(*map(sevens, views(t))) for b, t in self.texts.items()}; self.every = set().union(*self.rows.values()); self.long = set(self.sizes.values())

    def same(self, f: Path) -> str:
        """Which of them is the same as this file. Only a file of the right length is read at all."""
        with contextlib.suppress(OSError):
            if f.stat().st_size in self.long and (b := git_name(f.read_bytes())) in self.sizes: return b
        return ""

    def reads(self, f: Path, name: str, written: bool = False) -> tuple[dict[str, set[int]], set[str]]:
        """Which words of each of them stand in this file. And which of them is packed into it, as a page carries its pictures along."""
        with open(f, "rb") as x: data = x.read(8192); data += x.read() if (self.every or self.long) and data and (data[:4] == b"PK\3\4" or b"\0" not in data) and f.stat().st_size <= MUCH else b""; self.read += len(data)
        within = {b for part in unpacked(data) if len(part) in self.long and (b := git_name(part)) in self.sizes} if b"base64" in data else set()
        return shared(*text, self.rows, self.every, written) if self.every and (text := reads(name, data)) else {}, within

    def says(self, b: str, how: str, hits: set[int]) -> str: return _told(how, there(views(self.texts[b]), hits))


def _told(how: str, some: list[str]) -> str:
    """How she knows it again, and by which words. A yes is about all of them, so none of them is left out without a word."""
    more = len(some) - 5; return f"{how}: {words.listed([*(f'\"{words.quoted(s)}\"' for s in some[:5]), *([f'{more} more places' if more > 1 else 'one more place'] if more > 0 else [])])}"


def _from(name: str, at: list[str]) -> str: return f"from your project {name}, {words.quoted(at[0])}" + (f" and {len(at) - 1} more of its files" if at[1:] else "")


async def compare(ark, files: list[dict]) -> tuple[Theirs, Marks, bool]:
    """What in these files is somebody's, and how she knows it again. A question mark stands before whoever has left her name off. What two have said or made belongs to the one who was first, and what is out of a project of the captain's is theirs to say as well.
    Then the words by which it was known, in marks that can be kept, so that a no can be about the words and not only about one file. And whether everything could be looked at just now."""
    parts = [(x, h) for x in files for h in (x, *x.get("holds", ()))]          # with what is packed into them
    load = _Load({h["blob"]: h["text"] for _, h in parts if h.get("text")}, {h["blob"]: h["size"] for x, h in parts if h["size"] >= SMALL and h["kind"] in ("text", "seen", "shut") and not (h is x and h["kind"] == "text" and TERMS.fullmatch(x["path"].rpartition("/")[2]))}, {h["blob"] for _, h in parts if h.get("common")}, {h["also"]: h["blob"] for _, h in parts if h.get("also")})
    if not load.texts and not load.sizes: return {}, {}, True
    await asyncio.to_thread(load.spell); pages = {}
    boat = await _boat(ark, load); theirs, sure = await _projects(ark, load)
    for s in ark.seats.values() if load.every else ():          # her diary and her notes as they lie in her home. Nobody but the ship looks, and only she hears that something of it was found
        there_, all = _written(s); pages[s.id] = [(at, hits) for (_, _, at), some in there_.items() if (hits := load.every & some)]; sure &= all; await asyncio.sleep(0)
    folders = [(ark.given.place(next(iter(g["to"]))) / g["slug"], words.quoted(g["name"])) for g in ark.given._rows() if g["kind"] == "folder" and g["to"]]
    said, by = await asyncio.to_thread(_aboard, ark.paths, load, pages, folders, theirs, boat); out, marks = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(set))
    for x, h in parts:
        for who, some in said.get(h["blob"], {}).items(): out[x["blob"]][who] += [how if h is x or how == SHUT_IN else f"packed into it, {how}" for how in some]
        for who, some in by.get(h["blob"], {}).items(): marks[x["blob"]][who] |= some
    return {b: {who: "\n".join(dict.fromkeys(some)) for who, some in all.items()} for b, all in out.items()}, {b: {who: sorted(some) for who, some in all.items()} for b, all in marks.items()}, sure


async def _projects(ark, load: _Load) -> tuple[dict[str, str], bool]:
    """What of it is out of a project of the captain's: blob → how they know it again. A file counts whatever branch it is on and however old it is, also if the project has been closed since, as long as it lies where it lay. Words count out of what is open, also those that were taken out of it again. And whether all of them could be asked: a disk may be asleep."""
    out: dict[str, str] = {}; given, away, names, asked, sure = ark.given, ark.store.get("lifeboat:away") or {}, {**{b: b for b in load.sizes}, **{a: b for a, b in load.also.items() if b in load.sizes}}, set(), True; still = {g["path"] for g in given._rows()}
    for path, kind, name in dict.fromkeys((g["path"], g["kind"], words.quoted(g["name"])) for g in ark.store.rows("select path, kind, name from given where own is null")) if names else ():
        look = lambda: {b for f in snap.files_in(Path(path)).values() if (b := load.same(f))}
        if (got := await given.harbour.knows(path, names) if kind == "git" else await given._ask(f"the boat's files in {path}, {hash(frozenset(names))}", look)) is None:
            if path in still: continue                                              # of one that is open the ship has a copy
            if (there := await _there(ark, path)) is not False: sure = False         # a disk that is only slow is asked again another time
            elif path not in away: away[path] = time.time(); ark.store.set("lifeboat:away", away)
            continue
        asked.add(path); out |= {names[b]: f"a file out of your project {name}" for b in got}
    for g in [g for g in given._rows() if g["kind"] == "git" and not g["own"] and (load.texts or g["path"] not in asked)]:
        try: got = await given.harbour.alike(given._berth(g), () if g["path"] in asked else names, load.texts)
        except (NotNow, OSError) as e: log.warning("nobody could look into %s: %s", g["slug"], e or type(e).__name__); raise NotNow(AWAY) from None
        out |= {names[b]: f"a file out of your project {words.quoted(g['name'])}" for b in got["same"]}
        for b, (at, some) in got["like"].items(): out.setdefault(b, _told(_from(words.quoted(g["name"]), list(dict.fromkeys(path for _, path, _ in at))), some))
    return out, sure


async def _there(ark, path: str) -> bool | None: return await ark.given._ask(f"is there still {path}", Path(path).exists)


async def back_again(ark) -> None:
    """A project of the captain's that was closed and not there, on a disk in a drawer for example. What was compared in the meantime was compared without it, so when it is there again all of that is compared once more."""
    away = ark.store.get("lifeboat:away") or {}
    for path in [path for path in away if await _there(ark, path)]: ark.store.db.execute("update boat_looks set found=null where ts>=? and marks is not null", (away.pop(path),)); ark.store.set("lifeboat:away", away)


async def _boat(ark, load: _Load) -> list[tuple[tuple[str, ...], float, dict[str, set[int]], str]]:
    """What stands in something that was proposed for the Life Boat before, whatever has become of that. It may have come from her own disk, and then nothing else aboard knows whose it is. Only the harbour still has it, but whose it was stands in `boat_looks`."""
    if not load.every or not (g := ark.lifeboat.row()): return []
    try: got = await ark.given.harbour.alike(ark.given._berth(g), (), load.texts, all=True)
    except (NotNow, OSError) as e: log.warning("nobody could look into the Life Boat: %s", e or type(e).__name__); raise NotNow(AWAY) from None
    out = []
    for b, (at, _) in got["like"].items():
        today = prints(views(load.texts[b]))
        for blob, _, some in at:
            if blob == b or not (r := ark.store.row("select ts, made from boat_looks where blob=? and made is not null", blob)): continue
            title, who = json.loads(r["made"]); out.append((tuple(who), r["ts"], {b: {today[m] for m in some if m in today}}, f"from {proposed(title)}"))
    return out


def proposed(title: str) -> str: return f"\"{words.quoted(title)}\", which you had proposed for the Life Boat"
def hung(title: str, project: str = "", now: bool = True) -> str:
    """What hangs in the gallery, or hung there before, for whoever it belongs to. If it is out of a project, those are several."""
    title = f"\"{words.quoted(title)}\""; return f"{title}, {'a' if now else 'an earlier'} piece out of your project \"{words.quoted(project)}\"" if project else f"{'your piece' if now else 'an earlier piece of yours,'} {title}"


def _aboard(paths, load: _Load, pages: dict[str, list[tuple[float, set[int]]]], folders: list[tuple[Path, str]], theirs: dict[str, str], boat: list) -> tuple[dict, dict]:
    """The part of it that takes its time, in a thread and with a line of its own to the ship's memory. For each file and everybody: all that she knows it by, and the marks of the words."""
    first: dict[str, dict[int, tuple[float, tuple[str, ...], str]]] = defaultdict(dict); nameless: dict[str, dict[int, tuple[float, tuple[str, ...], str]]] = defaultdict(dict); slips: dict[str, set[int]] = defaultdict(set)
    shop: dict[str, dict[int, tuple[float, tuple[str, ...], str]]] = defaultdict(dict)          # what stands in a project aboard, and since when there is one. Nobody knows when it was written, only when it was saved last
    same: dict[str, list[tuple[float, tuple[str, ...], str, bool, float | None]]] = defaultdict(list)
    def hear(who: tuple[str, ...], ts: float, hits: dict[str, set[int]], how: str, since: float | None = None) -> None:
        for b, some in hits.items():
            if who == ("?",): slips[b] |= some; continue                            # it has only a day, and nobody knows whose it is. So it takes nothing away from anybody
            was = (nameless if who[0].startswith("?") else first)[b]
            for h in some:
                if h not in was or ts < was[h][0]: was[h] = ts, who, how
                if since is not None: shop[b].setdefault(h, (since, who, how))
    def find(who: tuple[str, ...], ts: float, name: str, f: Path, where: str, hangs: bool = False, written: bool = False, since: float | None = None) -> None:
        with contextlib.suppress(OSError):                                          # somebody may be putting it away just now
            if b := load.same(f): same[b].append((ts, who, f"the same file as in {where}", hangs, since))
            hits, within = load.reads(f, name, written); hear(who, ts, hits, f"from {where}", since)
            for b in within: same[b].append((ts, who, f"the same as in {where}", hangs, since))
    for who, ts, hits, how in boat: hear(who, ts, hits, how)
    for who, some in pages.items():
        for ts, page in some: hear((who,), ts, {b: row & page for b, row in load.rows.items()}, HERS)
    with contextlib.closing(sqlite3.connect(f"file:{quote(str(paths.db))}?mode=ro", uri=True, timeout=30)) as db:
        for sql, how in SAID if load.every else ():
            for who, ts, text, unsigned in db.execute(sql):
                if text and who != "ark" and (who or unsigned): hear((f"?{who or ''}" if unsigned else who,), ts or 0, shared("", str(text), load.rows, load.every), how)
        crews: dict[str, list[str]] = {}
        for id, project, *some in db.execute("select w.id, p.title, p.owner, m.who from works w join projects p on p.id=w.project left join members m on m.project=p.id"): crews.setdefault(str(id), [project]).extend(filter(None, some))
        for folder, who, ts, title, kind, entry in _hung(paths, db):
            project, *crew = crews.get(folder.name.partition(".")[0], [""]); all = tuple(dict.fromkeys([who, *crew])); where = hung(title, project if all[1:] else "", bool(kind))          # what is out of a project belongs to all of them, by whatever way it comes
            with contextlib.suppress(OSError):                                      # what one reads on a page when it hangs there
                if load.every and kind == "page": hear(all, ts, shared("", (paths.cache / "works" / f"{folder.name}.txt").read_text("utf-8", "replace"), load.rows, load.every), f"from {where}")
            for n, f in snap.files_in(folder).items(): find(all, ts, n, f, where, True, kind == "text" and n == entry)
        for id, who, ts, unsigned in db.execute("select id, sender, ts, secret from letters where inside is not null").fetchall():
            for n, f in snap.files_in(paths.enclosed / str(id)).items(): find((f"?{who or ''}" if unsigned else who,), ts, n, f, "a letter of yours")
        for id, slug, title, owner, since in db.execute("select id, slug, title, owner, created from projects").fetchall():          # what lies there anybody aboard can read and copy, and it belongs to all who are in it
            all, most = tuple(dict.fromkeys([owner, *(w for w, in db.execute("select who from members where project=?", (id,)))])), load.read + TEXTS
            for n, f in snap.files_in(paths.projects / slug, enclosed.LEFT_OUT).items():
                with contextlib.suppress(OSError):
                    if (s := f.stat()).st_size <= MUCH and load.read < most or s.st_size in load.long: find(all, s.st_ctime, n, f, f"your project \"{words.quoted(title)}\"", since=since or 0)
    for at, name in folders:
        like: dict[str, dict[str, set[int]]] = defaultdict(dict)
        for n, f in snap.files_in(at).items():
            with contextlib.suppress(OSError):
                hits, within = load.reads(f, n)
                for b in {load.same(f), *within} - {""}: theirs[b] = f"a file out of your project {name}"
                for b, some in hits.items(): like[b][n] = some
        for b, some in like.items(): theirs.setdefault(b, load.says(b, _from(name, list(some)), set().union(*some.values())))
    out, marks = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(set))
    for b in {**load.rows, **load.sizes}:
        at, hers, was, un, on = sorted(same.get(b, ()), key=lambda s: s[0]), defaultdict(set), first[b], nameless[b], slips[b]; walls = [all for _, all, _, hangs, _ in at if hangs]; wall = {by for by, *_ in walls}
        name = lambda w: w[1:] if w[1:] in wall else w                              # what somebody has hung up under her own name is no secret of hers any more. If only another one has done that, out of a project of both, it still is
        for h in {*was, *un, *on}:
            (ts, all, how), (early, who, whence) = was.get(h, (math.inf, (), "")), un.get(h, (math.inf, (), ""))
            if who and (early < ts or how in PRIVATE and who[0][1:] in all): all, how = who, whence          # it came without a name, and what she has of it herself nobody else can read
            elif not all or h in on and how in PRIVATE: all, how = tuple(w if w == "captain" else f"?{w}" for w in all), how
            if h in on: hers["?", "from the suggestion box"].add(h)
            for w in all: hers[name(w), how].add(h)
            if (s := shop[b].get(h)) and s[1] != all and s[0] <= ts: [hers[w, s[2]].add(h) for w in s[1]]          # it may have stood there first, so they are asked as well
        for (who, how), hits in hers.items():
            out[b][who].append(how if how == SHUT_IN else load.says(b, how, hits))
            if how != SHUT_IN and not who.startswith("?"): marks[b][who] |= {*prints(views(load.texts[b]), hits)}
        if b in load.common: at = [] if any({*a}.isdisjoint(c) for a in walls for c in walls) else [s for s in at if s[3]]          # a library or a font is nobody's as soon as two have hung it up who have nothing to do with each other, nor as long as it only lies somewhere
        for ts, all, how, _, since in at:
            if (ts, all, how) != at[0][:3] and (since is None or since > at[0][0] or all == at[0][1]): continue
            if how in PRIVATE and any(s[1] == (f"?{w}",) for s in at for w in all): all = tuple(f"?{w}" for w in all)
            for w in all: out[b][name(w)] = [how, *(how for how in out[b][name(w)] if not how.startswith(THINGS))]          # all of it is hers, so no single words of it have to be named: only those that she has written down elsewhere first
        if b in theirs: out[b]["captain"].append(theirs[b])
    return out, marks


def _hung(paths, db) -> Iterator[tuple[Path, str, float, str, str, str]]:
    """Everything that hangs in the gallery: its folder, by whom it is, since when, its title, its kind and what one opens first. And what hung there before a newer one came, or before she took it down: `works/7.1` is the first number 7. Of that only the logbook knows whose it was, and here it has no kind."""
    now, was = {str(id): row for id, *row in db.execute("select id, who, ts, title, kind, entry from works")}, defaultdict(list)
    for id, *row in db.execute("select json_extract(data,'$.id'), who, ts, json_extract(data,'$.title') from events where type='work' and json_extract(data,'$.action') is null order by id"): was[str(id)].append(row)
    for f in paths.works.iterdir() if paths.works.is_dir() else ():
        id, _, nth = f.name.partition("."); older = was[id][int(nth) - 1:][:1] if nth.isdecimal() and int(nth) else []
        if not nth and id in now: yield f, *now[id]
        elif older: yield f, *older[0], "", ""
