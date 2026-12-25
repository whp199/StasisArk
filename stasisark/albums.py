"""Photographs, and the albums made of them.

A photograph is what there was to see, written down: the page and the darkroom draw it again
whenever somebody looks at it. Each has a number, and all of them lie in one box. An album is
some of them in an order somebody chose, with words of their own underneath.

Who may look: a picture of a common room is everybody's. One of a cabin is for whoever is in
it, whoever took it, whoever lives there, and the captain; if the door was shut, not for the
captain either. Only whoever lives there puts it into an album, or on a table, where others see
it as well.
"""

from __future__ import annotations

import datetime
import json
import re
import time
from typing import Any, Callable, Iterable

from . import holidays, mirror, places, words
from .feeds import Item
from .tools import Oops

ALL = "all"                             # an album for everybody. Otherwise the ids of those it is for, beside whoever made it
PAGES = 300                             # pictures in one album
CAPTION, WORDS, ABOUT, TITLE = 200, 400, 1500, 80         # letters under a photograph, under a picture in an album, on its first page and on its cover
PRINTS = 6                              # so many at a time, side by side
EVERYBODY = {"everybody", "everyone", "all", "all of us", "the crew", "crew", "*"}
ME = {"me", "myself", "nobody", "only me", "just me", "nobody else", "private"}
ITEM = re.compile(r"(?:photo(?:graph)?|picture|number|no\.?)? ?#?(\d{1,12})(?:(?: ?[:.)=–—-] ?| )(.*))?", re.I)          # "11", "11: her own words"
ROW = re.compile(r"#?\d{1,12}(?:(?: ?(?:&|\+|and) ?| )#?\d{1,12})+", re.I)          # "3 and 4", "3 4 5"
SMALL = {"the", "a", "an", "of", "in", "on", "with", "and", "at", "from", "photo", "photos", "photograph", "photographs", "picture", "pictures"}
Glued = dict[int, list[tuple[dict[str, Any], dict[str, Any]]]]         # number of a photograph → the albums it is in, each with the page


# ---- photographs ---------------------------------------------------------------------------
def take(ark, by: str, room: str, caption: str) -> int:
    """Everybody in the room as they are now, and the room itself."""
    there = [{"id": s.id, "mood": s.mood, "look": s.look, "doing": s.doing["kind"], "up": s.up} for s in ark.seats.values() if s.room == room]
    if ark.captain.aboard and ark.captain.room == room and by != "captain": there.append({"id": "captain", "look": ark.store.get("captain:look", "cap"), "made": ark.store.get("captain:wears") or {}})
    caption, shut = caption.strip()[:CAPTION], {"shut": True} if ark.doors.behind(room) else {}
    id = ark.store.insert("photos", ts=time.time(), by_whom=by, room=room, caption=caption, who=json.dumps(there, ensure_ascii=False), file=json.dumps({"style": places.style_of(ark, room), "hour": holidays.now().hour, "feast": ark.feasts.dress(), "day": mirror.day(ark, room), **shut}))
    ark.bus.emit("photo", by, room, id=id, caption=caption, people=[p["id"] for p in there], behind=bool(shut) or None)
    return id


def people(p: dict[str, Any]) -> list[str]: return [x["id"] for x in json.loads(p["who"] or "[]")]
def lives(p: dict[str, Any]) -> str | None: return p["room"][6:] if (p["room"] or "").startswith("cabin:") else None
def crew(ark) -> set[str]: return {"captain", *ark.seats}
def shut(p: dict[str, Any]) -> bool: return bool(json.loads(p["file"] or "{}").get("shut"))          # the captain was outside


def eyes(ark, p: dict[str, Any]) -> set[str]:
    """Whose picture it is to look at, whatever album it may be in."""
    return crew(ark) if not (home := lives(p)) else {home, p["by_whom"], *people(p), *(() if shut(p) else ("captain",))}


def may_give(ark, who: str, p: dict[str, Any], to: Iterable[str]) -> bool:
    """May she show it to all of these?"""
    return lives(p) in (None, who) or set(to) <= eyes(ark, p)


def may_see(ark, who: str, p: dict[str, Any], glued: Glued | None = None) -> bool:
    return who in eyes(ark, p) or any(may_look(a, who) for a, _ in (in_albums(ark) if glued is None else glued).get(p["id"], ()))


def photo(ark, who: str, n: int) -> dict[str, Any]:
    p = ark.store.row("select * from photos where id=?", n)
    if p and p["gone"]: raise Oops(f"Photograph {n} has been thrown away.")
    if p and may_see(ark, who, p): return p
    if p: raise Oops(f"Photograph {n} was taken in somebody's cabin, and is for those who were there.")
    new = next(iter(box(ark, who, 1)), None)
    raise Oops(f"There is no photograph {n}. " + (f"The newest is {new['id']}." if new else "The box is still empty. `photo` takes the first one."))


def box(ark, who: str, n: int = 1 << 30, before: int = 1 << 60, about: str = "") -> list[dict[str, Any]]:
    """The newest first, and only what she may see. `about`: words that all have to stand in the caption, a name, the room or the day."""
    glued, out, step, about = in_albums(ark), [], 200, re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", r"\1", re.sub(r"\b(\d{4})-(\d\d)-(\d\d)\b", r"\1_\2_\3", about.strip().lower()))
    ask = [w for w in re.findall(r"\w+", about) if w not in SMALL] or ([about] if about and not re.search(r"\w", about) else []); number = ask[0].lstrip("0") if len(ask) == 1 and ask[0].isdigit() else ""          # "photo 11"
    while len(out) < n and (rows := ark.store.rows("select * from photos where id<? and gone is null order by id desc limit ?", before, step)):
        before = rows[-1]["id"]
        for p in rows:
            if not may_see(ark, who, p, glued): continue
            if ask: said = _said(ark, who, p, glued)
            if not ask or str(p["id"]) == number or all(re.search(rf"(?<!\w){re.escape(w)}" + (r"\b" if w.isdigit() or len(w) < 3 and w.isalnum() else ""), said) for w in ask): out.append(p)
    return out[:n]


def _said(ark, who: str, p: dict[str, Any], glued: Glued) -> str:
    """Everything by which somebody may look for it: also "me", "my cabin", "the captain", "yesterday", "2026-12-24"."""
    there, t = {p["by_whom"], *people(p)}, words.local(p["ts"]); past = {0: "today", 1: "yesterday"}.get((holidays.today() - datetime.date(*t[:3])).days, "")
    return " ".join([p["caption"], *map(ark.name_of, there), "me my" if who in there else "", "captain" if "captain" in there else "", places.name(ark, p["room"]), time.strftime(f"%A {t.tm_mday} %B %Y %Y_%m_%d", t), past, *(g["words"] for a, g in glued.get(p["id"], ()) if may_look(a, who))]).lower()


def day(ts: float, year: bool = False) -> str:
    """"23 December at 21:14", and the year with it if it was another one."""
    t = words.local(ts); return f"{t.tm_mday} {time.strftime('%B', t)}" + (f" {t.tm_year}" if year or t.tm_year != words.local(None).tm_year else "") + f" at {time.strftime('%H:%M', t)}"


def told(ark, p: dict[str, Any], who: str) -> str:
    """One photograph in words, for whoever looks at it."""
    name = lambda x: "you" if x == who else ark.name_of(x); there = [name(x) for x in people(p)]
    return f"Photograph {p['id']}, taken by {name(p['by_whom'])} in {places.name(ark, p['room'], who)} on {day(p['ts'])}" + (f": \"{words.quoted(p['caption'])}\"" if p["caption"] else "") + f". In it: {words.listed(there) if there else 'only the room'}."


def may_lie(ark, who: str, room: str, n: int) -> None:
    """May she put it on the table there? What lies in a common room is there for whoever comes by, and in a cabin for those who are in it."""
    p = photo(ark, who, n); here = {s.id for s in ark.seats.values() if s.up and s.room == room} | ({"captain"} if ark.captain.aboard and ark.captain.room == room else set())
    if not may_give(ark, who, p, here if room.startswith("cabin:") else crew(ark)): raise Oops(_not_yours(ark, p, who))


async def lay_out(ark, who: str, room: str, p: dict[str, Any], say: str = "") -> int:
    """On the table, for everybody in the room to look at together. Returns its number there."""
    may_lie(ark, who, room, p["id"]); img = await mirror.picture(ark, mirror.photo(ark, p)); may_lie(ark, who, room, p["id"])          # the darkroom takes a while, and meanwhile somebody comes in, or it is thrown away
    n = ark.finds.number(Item(source=TABLE, id=f"photo {p['id']}", title=f"Photograph {p['id']}" + (f": {p['caption']}" if p["caption"] else ""), url="", by=ark.name_of(p["by_whom"]), text=told(ark, p, ""), image=ark.keep(img.data, img.mime) if img else "", when=p["ts"], extra={"local": True, "ours": True}))
    await ark.finds.share(who, room, n, say.strip()[:500]); return n


def throw_away(ark, who: str, n: int) -> None:
    """For good: out of the box, out of every album and off the table. Its number is not given again."""
    p = photo(ark, who, n)
    if who not in (p["by_whom"], lives(p)): raise Oops(f"Photograph {n} is {words.whose(ark.name_of(p['by_whom']))}, so it is not yours to throw away.")
    for a, _ in in_albums(ark).get(n, ()): _keep(ark, {**a, "pages": [g for g in a["pages"] if g["n"] != n]})
    ark.store.update("photos", n, gone=time.time(), caption="", who="[]", file="{}")
    ark.store.db.execute("delete from events where type='photo' and json_extract(data,'$.id')=?", (n,)); lay = ark.finds.forget(TABLE, f"photo {n}")
    ark.bus.emit("photo", who, None, live=True, id=n, action="gone", table=lay)


TABLE = "the photo album"               # where it comes from, when it lies on the table


# ---- albums --------------------------------------------------------------------------------
def _all(ark) -> list[dict[str, Any]]: return [{**r, "pages": json.loads(r["pages"]), "together": bool(r["together"])} for r in ark.store.rows("select * from albums where gone is null order by touched desc")]


def in_albums(ark) -> Glued:
    out: Glued = {}
    for a in _all(ark):
        for g in a["pages"]: out.setdefault(g["n"], []).append((a, g))
    return out


def _keep(ark, a: dict[str, Any]) -> dict[str, Any]:
    a = {**a, "touched": time.time()}
    ark.store.update("albums", a["id"], title=a["title"], about=a["about"], open=a["open"], together=int(a["together"]), pages=json.dumps(a["pages"], ensure_ascii=False), touched=a["touched"]); return a


def readers(ark, a: dict[str, Any]) -> set[str]: return crew(ark) if a["open"] == ALL else {a["who"], *filter(None, a["open"].split(","))}
def may_look(a: dict[str, Any], who: str) -> bool: return a["open"] == ALL or who == a["who"] or who in a["open"].split(",")
def may_glue(a: dict[str, Any], who: str) -> bool: return who == a["who"] or (a["together"] and may_look(a, who))
def shelf(ark, who: str) -> list[dict[str, Any]]: return [a for a in _all(ark) if may_look(a, who)]


def named(ark, who: str, title: str) -> dict[str, Any] | None:
    """The one with exactly this title or number, hers before anybody else's."""
    s = _plain(title); n = re.fullmatch(r"(?:album )?#?(\d{1,12})", s); mine = sorted(shelf(ark, who), key=lambda a: a["who"] != who)
    return next((a for a in mine if a["title"].lower() == words.line(title, TITLE).lower()), None) or next((a for a in mine if s and _plain(a["title"]) == s), None) or next((a for a in mine if n and a["id"] == int(n[1])), None)


def album(ark, who: str, said: str) -> dict[str, Any]:
    """The one she means, even if she does not remember all of its title."""
    s, all_ = _plain(said), sorted(shelf(ark, who), key=lambda a: a["who"] != who)
    if a := named(ark, who, said) or next((a for f in (str.startswith, str.__contains__) for a in all_ if s and f(_plain(a["title"]), s)), None): return a
    raise Oops(f"There is no album called \"{words.quoted(words.line(said, TITLE))}\". " + (f"There {'is' if len(all_) == 1 else 'are'} {words.listed([chr(34) + words.quoted(a['title']) + chr(34) for a in all_[:12]])}." if all_ else "Nobody has made one yet. `make_album` begins one."))


def bare(s: str) -> str:
    """Without the quotation marks around all of it. Those of `she said "cheese"` stay."""
    s = s.strip(); return s[1:-1].strip() if len(s) > 1 and s[0] + s[-1] in ('""', "“”") and not set(s[1:-1]) & set("\"“”") else s


def _plain(title: str) -> str: return words.line(words.line(title, 200).strip("\"'“”"), TITLE).strip("\"'“”").lower()          # as long as a title can be


def audience(ark, a: dict[str, Any], who: str) -> str:
    """"for everybody", "for you and Gemma-chan", "only for you"."""
    if a["open"] == ALL: return "for everybody"
    name = lambda x: "you" if x == who else ark.name_of(x); rest = sorted((name(x) for x in readers(ark, a) if x != a["who"]), key=lambda n: (n != "you", n))
    return f"for {words.listed([name(a['who']), *rest] if a['who'] == who else [*rest[:1], name(a['who']), *rest[1:]])}" if rest else f"only for {name(a['who'])}"


def ask_for(said: Iterable[str], find: Callable[[str], str]) -> str:
    """Whom an album is for, in her words. `find` turns a name into an id, or raises."""
    names = [w.strip() for s in said for w in re.split(r",|&|\band\b", words.line(s, 300)) if w.strip()]
    some = dict.fromkeys(find(w) for w in names if w.lower() not in ME | EVERYBODY)          # "everybody, but not the captain": that is asked back, and not half understood
    return ALL if not names or any(w.lower() in EVERYBODY for w in names) else ",".join(some)


def items(photos: Iterable[str]) -> list[tuple[int, str | None]]:
    """"11" or "11: words of her own" → the number and the words, None if there were none. A comma may have cut her words in two: what does not begin with a number belongs to the one before."""
    out: list[tuple[int, str | None]] = []
    for s in (words.line(s, 20_000) for s in photos):
        if ROW.fullmatch(s): out += [(int(n), None) for n in re.findall(r"\d+", s)]
        elif re.fullmatch(r"#?\d{1,12} ?[–—-] ?#?\d{1,12}", s): raise Oops("Say each number by itself, for example \"3\", \"4\", \"5\".")
        elif m := ITEM.fullmatch(s): out.append((int(m[1]), m[2]))
        elif out: out[-1] = (out[-1][0], f"{out[-1][1]}, {s}" if out[-1][1] else s)
        else: raise Oops("Each photograph begins with its number, for example \"11\" or \"11: the day the moons came\".")
    return [(n, w if w is None else bare(w)) for n, w in out]


def change(ark, who: str, a: dict[str, Any] | None, *, title: str | None = None, about: str | None = None, open: str | None = None, together: bool | None = None, photos: Iterable[tuple[int, str | None]] = (), take_out: Iterable[int] = (), order: Iterable[int] | None = None) -> dict[str, Any]:
    """Make an album (`a` is None), or change one. All of it is done or nothing is: whatever is wrong is said first."""
    title, photos, out, name, new = words.line(title, TITLE), [(n, w and w[:WORDS]) for n, w in photos], set(take_out), ark.name_of, a is None
    if new:
        if not title: raise Oops("An album needs a title first.")
        a = {"id": 0, "who": who, "title": title, "about": "", "open": ALL, "together": False, "pages": []}
    was, mine, whose = a, a["who"] == who, words.whose(name(a["who"]))
    if not may_glue(a, who) and not (out and not photos and may_look(a, who) and all(g["by"] == who for g in a["pages"] if g["n"] in out)): raise Oops(f"\"{a['title']}\" is {whose}, and nobody else glues pictures into it. You can ask, or make one of your own under another title.")
    a = {**a, "title": title or a["title"], "about": a["about"] if about is None else about.strip()[:ABOUT], "open": a["open"] if open is None else open, "together": a["together"] if together is None else together}
    a["together"] = a["together"] and a["open"] != ""
    if not mine and any(a[k] != was[k] for k in ("title", "about", "open", "together")): raise Oops(f"\"{was['title']}\" is {whose}. You can glue pictures into it and write under them; the title, the first page and whom it is for are not yours to change.")
    pages, had = [dict(g) for g in a["pages"]], {g["n"] for g in a["pages"]}
    if odd := out - had: raise Oops(f"Photograph {min(odd)} is not in \"{a['title']}\". Nothing is changed yet.")
    for g in pages:
        if g["n"] in out and not mine and g["by"] != who: raise Oops(f"Photograph {g['n']} was glued in by {name(g['by'])}, so it stays. Nothing is changed yet.")
    pages = [g for g in pages if g["n"] not in out]; to = readers(ark, a)
    for n, w in photos:
        if g := next((g for g in pages if g["n"] == n), None):
            if w in (None, g["words"]): continue
            if not mine and g["by"] != who: raise Oops(f"The words under photograph {n} are {words.whose(name(g['by']))}, so they stay. Nothing is changed yet.")
            g["words"] = w; continue
        if not may_give(ark, who, photo(ark, who, n), to): raise Oops(_not_yours(ark, photo(ark, who, n), who))
        pages.append({"n": n, "words": w or "", "by": who})
    if to - readers(ark, was):                                                                 # more eyes than before. What somebody glued in for a few is not for all of them because of that
        for g in pages:
            if not may_give(ark, who, p := ark.store.row("select * from photos where id=?", g["n"]), to): raise Oops(_not_yours(ark, p, who))
    if len(pages) > PAGES: raise Oops(f"An album holds {PAGES} pictures. Begin a second one.")
    if order is None and mine and photos and had - out <= {n for n, _ in photos}: order = [n for n, _ in photos]          # she named all of them: that is the order she wants
    if order is not None and mine: at = {n: i for i, n in enumerate(dict.fromkeys(order))}; pages.sort(key=lambda g: at.get(g["n"], PAGES * 2))
    a["pages"] = pages
    if new: a["id"] = ark.store.insert("albums", ts=time.time(), who=who)
    elif all(a[k] == was[k] for k in ("title", "about", "open", "together", "pages")): return a
    a = _keep(ark, a); _tell(ark, who, was, a, new); return a


def _not_yours(ark, p: dict[str, Any], who: str) -> str:
    home = lives(p); return f"Photograph {p['id']} was taken in {places.name(ark, p['room'], who)}, so only {'the captain' if home == 'captain' else ark.name_of(home)} can put it where others see it as well. Nothing is changed yet."


def _tell(ark, who: str, was: dict[str, Any], a: dict[str, Any], new: bool) -> None:
    """Whom it is for hears of a new album, and whoever has a part in it of new pictures. The others learn nothing, and the captain's window is one of them."""
    more, now = len({g["n"] for g in a["pages"]} - {g["n"] for g in was["pages"]}), readers(ark, a); fresh = now - ({who} if new else readers(ark, was)) - {who}
    glued = (({a["who"]} | {g["by"] for g in a["pages"]}) & now) - {who} if more else set(); act = "made" if new or "captain" in fresh else "glued" if more else "changed"
    if not new and "captain" in readers(ark, was) - now: _off(ark, who, a["id"])
    if "captain" in now: ark.bus.emit("album", who, ark.seats[who].room if who in ark.seats else ark.captain.room, live=act == "changed", id=a["id"], title=a["title"], action=act, n=len(a["pages"]), more=more)
    for s in ark.seats.values():
        if s.id not in fresh | glued or not s.boarded or not s.up and (new or a["ts"] >= (s.slept or 0)): continue          # a sleeper reads in the morning what was made in the night (missed), and an older one that was opened for her, or that is hers, is told her here
        said = f"{ark.name_of(who)} has made a photo album {audience(ark, a, s.id)}: \"{words.quoted(a['title'])}\", {pictures(len(a['pages']))}. `album` shows it." if s.id in fresh else f"{ark.name_of(who)} glued {pictures(more)} into {'your album' if a['who'] == s.id else 'the album'} \"{words.quoted(a['title'])}\"."
        s.news.append(f"{words.clock()} ({said})")


def _off(ark, who: str, id: int) -> None:
    """The captain may not see it any more: it goes from the open window, and its title from the logbook."""
    ark.store.db.execute("delete from events where type='album' and json_extract(data,'$.id')=?", (id,)); ark.bus.emit("album", who, None, live=True, id=id, action="gone")


def pictures(n: int) -> str: return "one picture" if n == 1 else f"{n} pictures" if n else "no pictures yet"


def burn(ark, who: str, a: dict[str, Any]) -> None:
    """The album goes. The photographs stay in the box."""
    if a["who"] != who: raise Oops(f"\"{a['title']}\" is {words.whose(ark.name_of(a['who']))}, so it is not yours to throw away.")
    ark.store.update("albums", a["id"], gone=time.time(), title="", about="", pages="[]", open="")
    if "captain" in readers(ark, a): _off(ark, who, a["id"])


def sheet(ark, prints: list[tuple[dict[str, Any], str]], title: str = "") -> dict[str, Any]:
    """Some photographs side by side, glued onto one page, for the darkroom to draw."""
    return {"scene": "sheet", "title": title, "prints": [{"n": p["id"], "words": w, "of": mirror.photo(ark, p)} for p, w in prints], "size": mirror.SHEET[min(len(prints), PRINTS)]}


def missed(ark, seat, since: float) -> str | None:
    """What came into the box while she slept, and which albums were made. One line of her news."""
    new = [p for p in box(ark, seat.id, 40) if p["ts"] >= since and p["by_whom"] != seat.id]; made = [a for a in shelf(ark, seat.id) if a["ts"] >= since and a["who"] != seat.id][:3]
    out = [f"{len(new)} new photographs, the last" if len(new) > 1 else "a new photograph"] if new else []
    if new: out[0] += f" by {ark.name_of(new[0]['by_whom'])}, number {new[0]['id']}" + (f", \"{words.quoted(new[0]['caption'])}\"" if new[0]["caption"] else "")
    return f"In the photo album: {'; '.join(out + [f'{chr(34)}{words.quoted(a['title'])}{chr(34)}, an album by {ark.name_of(a['who'])}' for a in made])}. (album)" if out or made else None
