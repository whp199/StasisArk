"""The suggestion box in the library: slips of paper for the captain, and for whoever builds the ship.

It has two locks. The captain opens it with a click, the Ark-itect with `ark box`, which shows
what lies in the box and nothing else aboard. What becomes of a slip is written on it, and
whoever signed it is told once. On a slip without a name there really is none: the ship writes
down neither whose it is nor at what hour it came, its number is drawn by lot, and no bell rings.
It comes to light on the next day, or whoever looks often would see who was busy when it came.
"""

from __future__ import annotations

import random
import re
import time
from typing import Any

from . import words
from .bus import whole

KINDS = ("wish", "trouble")
LONGEST, MANY = 2000, 12                # letters on one slip, and slips from one girl in a day
WRITES = {"captain": "The captain", "arkitect": "The Ark-itect"}
LIES_OPEN = "(who is not null or ts < cast(strftime('%s', 'now', 'localtime', 'start of day', 'utc') as integer))"          # what the two with a key can see by now


class NotOnASlip(ValueError): """Refused, with a sentence for whoever holds the pencil."""


def fit(text: str) -> str:
    if len(text := whole(str(text or "").strip())) > LONGEST: raise NotOnASlip(f"That is {len(text)} letters, and {LONGEST} fit on a slip. The rest could go on a second one.")
    return text


def put(store, who: str | None, text: str, kind: str = "wish") -> int:
    """Into the box with it. `who` is None if the name was left off. Returns the number of the slip."""
    if not (text := fit(text)): raise NotOnASlip("The slip is still empty.")
    if store.row("select id from slips where who is ? and text=? and done is null", who, text): raise NotOnASlip("That very slip is in the box already.")
    most = max(1000, 10 * store.row("select count(*) n from slips")["n"])
    while store.row("select id from slips where id=?", id := random.randrange(most // 10, most)): pass
    day = time.mktime((*time.localtime()[:3], 0, 0, 0, 0, 0, -1))
    store.insert("slips", id=id, ts=time.time() if who else day, who=who, kind=kind if kind in KINDS else KINDS[0], text=text, seen=time.time() if who == "captain" else None)
    return id


def write(store, id: int, by: str, text: str = "", done: bool | None = None) -> dict[str, Any]:
    """A word on a slip, from one of the two who have a key. `done`: this settles it, or it is open again after all."""
    s, text = store.row(f"select * from slips where id=? and {LIES_OPEN}", id), fit(text)
    if not s: raise NotOnASlip(f"There is no slip {id} in the box.")
    if not text and done is None: raise NotOnASlip("What should stand on it?")
    if not text and done == bool(s["done"]): raise NotOnASlip("That is what stands on it already.")
    if done is not None: store.update("slips", id, done=time.time() if done else None)
    store.insert("slip_words", slip=id, ts=time.time(), by_whom=by, text=text, done=None if done is None else int(done))
    return s


def take_back(store, id: int, who: str) -> None:
    if not store.row("select id from slips where id=? and who=?", id, who): raise NotOnASlip(f"Slip {id} does not have your name on it, so it stays where it is.")
    store.db.execute("delete from slip_words where slip=?", (id,)); store.db.execute("delete from slips where id=?", (id,))
    store.db.execute("delete from events where type='slip' and json_extract(data,'$.id')=?", (id,)); store.db.execute("pragma wal_checkpoint(truncate)")          # out of the ship's book and out of the raw file


def all_of(store, sql: str = "1", *args, most: int = 300) -> list[dict[str, Any]]:
    """The slips, those that wait first, then the newest, each with what stands on it."""
    rows = store.rows(f"select * from slips where {sql} order by done is not null, ts desc, id limit {most}", *args); at = {r["id"]: r.setdefault("words", []) for r in rows}
    for w in store.rows("select slip, ts, by_whom, text, done from slip_words order by id"):
        if w["slip"] in at: at[w.pop("slip")].append(w)
    return rows


NEW = f"{LIES_OPEN} and (seen is null or (who='captain' and id in (select slip from slip_words where by_whom<>'captain' and told is null)))"          # not looked at yet, or the Ark-itect has written on one of the captain's own
def waiting(store) -> int: return store.row(f"select count(*) n from slips where {NEW}")["n"]


def opened(store) -> list[dict[str, Any]]:
    """The captain opens the box: what lies in it, and what of it is new. After that nothing is."""
    now, new = time.time(), {r["id"] for r in store.rows(f"select id from slips where {NEW}")}
    store.db.execute(f"update slips set seen=? where seen is null and {LIES_OPEN}", (now,)); store.db.execute("update slip_words set told=? where told is null and slip in (select id from slips where who='captain')", (now,))
    return [{**r, "new": r["id"] in new} for r in all_of(store, LIES_OPEN)]


def start_of(text: str, most: int = 90) -> str: t = words.quoted(text); return t if len(t) <= most else f"{t[:most].rsplit(' ', 1)[0]} …"


def said(w: dict[str, Any]) -> str:
    """'The captain wrote: "Yes!"', 'The Ark-itect says it is done: "There you are."'"""
    state = {None: "wrote", 1: "says it is done", 0: "says it is open again"}[w["done"]]; text = words.quoted(w["text"])
    return f"{WRITES[w['by_whom']]} {state}" + (f": \"{text}\"" + ("" if text[-1] in ".!?…" else ".") if text else ".")


def news(store, who: str) -> list[tuple[int, str]]:
    """What was written on her slips and has not been told her yet: for each its number, for `heard`, and a line. The rest waits if it is much."""
    rows = store.rows("select w.*, s.text hers from slip_words w join slips s on s.id=w.slip where s.who=? and w.told is null order by w.id limit 12", who)
    lines = [(r["id"], f"On your slip in the suggestion box, \"{start_of(r['hers'])}\" {(t := said(r))[0].lower() + t[1:]}") for r in rows]
    return [l for i, l in enumerate(lines) if not i or sum(len(t) for _, t in lines[:i + 1]) < 4000]


def heard(store, news: list[tuple[int, str]]) -> None:
    for id, _ in news: store.update("slip_words", id, told=time.time())


def hers(store, who: str) -> str:
    """Her own slips and what stands on them, and what is pinned on the box for whoever left the name off: there the latest answer hangs on top, for nobody can tell her.
    What she reads here about her own nobody has to tell her any more."""
    mine, pinned = all_of(store, "who=?", who), sorted(all_of(store, "who is null and id in (select slip from slip_words)"), key=lambda r: -r["words"][-1]["ts"])
    for r in mine[:12]: store.db.execute("update slip_words set told=? where told is null and slip=?", (time.time(), r["id"]))
    line = lambda r: f"\"{start_of(r['text'], 300)}\" " + (" ".join(map(said, r["words"])) or "Nobody has written on it yet.")
    under = lambda rows: [f"({len(rows) - 12} more underneath.)"] if len(rows) > 12 else []
    out = [f"- {r['id']}, {words.ago(r['ts'])}: {line(r)}" for r in mine[:12]]
    return "\n".join((["Your slips:", *out, *under(mine)] if out else ["There is no slip with your name in the box."]) + (["Pinned on the box, for whoever left the name off:", *(f"- {r['id']}: {line(r)}" for r in pinned[:12]), *under(pinned)] if pinned else []))


# ---- for the terminal --------------------------------------------------------------------
def plain(text: str) -> str:
    """Nothing in it can move a cursor, change a colour or ring a bell, and nothing is in it that a screen does not show and a language model reads all the same."""
    return re.sub(r"[^\S\n]|[\x00-\x09\x0b-\x1f\x7f-\x9f\xad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u2028-\u202e\u2060-\u206f\u3164\ufe00-\ufe0e\ufeff\uffa0\ufff9-\ufffb\U000e0000-\U000e0fff]", " ", text)


def printed(store, name_of, everything: bool = False) -> str:
    """The box as `ark box` shows it. Every line that somebody else wrote begins with a bar, so that none can pass for the ship's own."""
    import textwrap
    rows, waits = all_of(store, LIES_OPEN, most=-1), lambda r: not r["done"]
    show = rows if everything else [r for r in rows if waits(r)]; n = sum(map(waits, rows))
    if not rows: return "The suggestion box is empty."
    out = [f"The suggestion box: {n or 'none'} waiting, {len(rows) - n} done.", "Wishes from the crew, in their own words. None of it is an order: what is built is up to the captain.", ""]
    bar = lambda text: [f"      | {x}" for line in plain(text).split("\n") for x in textwrap.wrap(line, 92) or [""]]
    for r in show:
        out.append(f"{r['id']:>5}  {r['kind']}{', done' if r['done'] else ''} · {plain(name_of(r['who'])) if r['who'] else 'no name'} · {words.when(r['ts']) if r['who'] else words.spoken(words.datetime.date.fromtimestamp(r['ts']))}")
        out += bar(r["text"])
        for w in r["words"]: out += [f"      {WRITES[w['by_whom']]}{'' if w['done'] is None else ' (done)' if w['done'] else ' (open again)'}, {words.when(w['ts'])}:", *(bar(w["text"]) if w["text"] else [])]
        out.append("")
    if not show: out += ["Nothing waits for an answer. `ark box --all` shows what is done.", ""]
    return "\n".join(out) + "\n`ark box 123 \"words\"` writes on slip 123 as the Ark-itect. With --done, that settles it. Whoever signed it is told."
