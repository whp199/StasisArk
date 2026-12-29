"""What a girl wakes up knowing.

The ship writes down facts; she writes what they were like. `me.md` in her home is the
truth about who she is. Diary and memories live in the ship's book and are copied into her
home, so she can leaf through them like anything else she owns.
"""

from __future__ import annotations

import contextlib
import ipaddress
import json
import logging
import os
import re
import time
from urllib.parse import urlsplit

from . import places, safe, words
from .store import SPOKEN, day

log = logging.getLogger("ark.memory")
ME_LIMIT = 3000


def me(seat) -> str:
    try: text = safe.read_beneath(seat.home, "me.md", limit=16_000).decode("utf-8", "replace").strip()
    except OSError: text = ""
    if not text:
        text = f"You are {seat.name}. {seat.file.card}"
        put(seat, "me.md", text + "\n")
    text = text[:ME_LIMIT]
    last = seat.ark.store.row("select text from cards where who=? order by id desc limit 1", seat.id)
    if not last or last["text"] != text: seat.ark.store.insert("cards", ts=time.time(), who=seat.id, text=text)      # however she changed it, the older one is kept
    return text


AS = r"(?:\.(?:save|before|again|\d[\d_-]*))*"                                 # what a second one of them is called: a number, the moment it came back from, or what a way back left that was cut off (stasis.beside)
HERS = re.compile(rf"(?:diary|people|\.?(?:notes|promises){AS}\.md){AS}(?:~|\.sw[a-p])?")          # what she shows to nobody, and what an editor leaves beside it
AT_HOME = r"(?:~|\$\{?HOME\}?[\"']?|/home/[\w-]+|\.)/+"
PAGE = re.compile(rf"{AT_HOME}(?:diary|people|(?:notes|promises){AS}\.md)\b|(?<![\w/.-])(?:diary|people){AS}(?:\.?\*)?/[^\s/]|(?<![\w/-])(?:notes|promises){AS}(?:\.md\b|\.?\*)|(?<![\w/])(?:{AT_HOME})?\*\.md\b|\bcd\s+[\"']?(?:diary|people)\b")


def hers(*said: str | None) -> bool:
    """Does this speak of a page of her diary or her notes? Then it is not for whoever looks at her screen."""
    return any(PAGE.search(t) for t in said if t)


def _pieces(text: str) -> set[int]:
    """A text in pieces by which it is known again: seven words in a row, however the lines break, and every short line by itself."""
    lines = [re.findall(r"\w+", re.sub(r"^\W*\d+\W+", "", l)) for l in text.lower().splitlines()]; row = [w for l in lines for w in l]
    return {hash(tuple(row[i:i + 7])) for i in range(len(row) - 6)} | {hash(tuple(l)) for l in lines if 2 < len(l) < 7 and sum(map(len, l)) > 11}


def _written(seat) -> list[set[int]]:
    """Her diary and her notes in such pieces. Only what has changed is read again."""
    home, there, left, known = drawer(seat) if drawer(seat).exists() else seat.home, [], 1 << 20, seat.pages
    for n in ("diary", "people"):
        with contextlib.suppress(OSError): there += [(e.path, e.size, e.mtime) for e in safe.tree(home, n) if e.kind == "file"]
    for n in ("notes.md", "promises.md"):
        with contextlib.suppress(OSError): st = os.lstat(home / n); there.append((n, st.st_size, st.st_mtime))
    seat.pages = {}
    for page in sorted(there, key=lambda p: -p[2]):
        if page[1] > left: continue
        left -= page[1]
        with contextlib.suppress(OSError): seat.pages[page] = known[page] if page in known else _pieces(safe.read_beneath(home, page[0], 1 << 20).decode("utf-8", "replace"))
    return list(seat.pages.values())


def quotes(seat, text: str | None) -> bool:
    """Do words of her diary or her notes stand in this? Whoever opens a page in an ordinary way names it, and `hers` hears that. This knows the page itself, whatever brought it there."""
    return bool(text and (said := _pieces(text))) and any(not said.isdisjoint(p) for p in _written(seat))


def without(seat, text: str) -> str:
    """For somebody else at her keyboard: what came out, but not the lines that stand in her diary or her notes. A program of hers may still have a page open."""
    if not quotes(seat, text): return text
    return "\n".join("(a line from her diary or her notes)" if (said := _pieces(l)) and any(not said.isdisjoint(p) for p in seat.pages.values()) else l for l in text.split("\n"))


def drawer(seat): return seat.ark.paths.data / "drawer" / seat.id


def lock(seat, shut: bool) -> None:
    """Shut: her diary and her notes go into a drawer outside her computer. Open: everything in it goes back to its place; what has that name by now steps aside."""
    there = drawer(seat); a, b = (seat.home, there) if shut else (there, seat.home)
    if shut: there.mkdir(parents=True, exist_ok=True)
    if not there.exists(): return
    try:
        for n in sorted(p.name for p in a.iterdir() if HERS.fullmatch(p.name)):
            if os.path.lexists(b / n): os.rename(b / n, b / next(o for i in range(1, 999) if not os.path.lexists(b / (o := f"{n}.{i}"))))
            os.rename(a / n, b / n)
        if not shut and not any(there.iterdir()): there.rmdir()
    except OSError as e:
        if shut: raise                                          # then nobody else types
        log.warning("something of %s is still in the drawer: %s", seat.id, e)


@contextlib.contextmanager
def put_away(seat):
    """While somebody else types on her computer, her diary and her notes are not on it. `recall` and `myself` still know all of it."""
    seat.strangers += 1
    try: lock(seat, True); yield
    finally:
        seat.strangers -= 1
        if not seat.strangers: lock(seat, False)


def put(seat, rel: str, text: str, append: bool = False) -> None:
    """Write into her home from outside. A link in the way is hers to sort out, not ours to follow."""
    try:
        folder = os.path.dirname(rel); home = drawer(seat) if HERS.fullmatch(rel.split("/")[0]) and drawer(seat).exists() else seat.home
        if folder: (home / folder).mkdir(exist_ok=True)
        fd = safe.open_beneath(home, rel, os.O_WRONLY | os.O_CREAT | (os.O_APPEND if append else os.O_TRUNC), 0o644)
        with os.fdopen(fd, "wb") as f: f.write(text.encode())
    except OSError as e: log.info("could not write %s for %s: %s", rel, seat.id, e)


def _where(host: str) -> str:
    """Where her mind runs, as far as its address tells."""
    try: at = ipaddress.ip_address(host)
    except ValueError: here, near = host == "localhost", host.endswith((".local", ".lan", ".home.arpa", ".ts.net")) or bool(host) and "." not in host
    else: here, near = at.is_loopback, not at.is_global
    return words.MIND_HOME if here else words.MIND_NEAR if near else words.MIND_AWAY


def persona(ark, seat) -> str:
    f = seat.file
    others = words.listed([s.name for s in ark.seats.values() if s is not seat])
    e = ark.config.endpoints.get(f.mind.endpoint or "")
    return words.PERSONA.format(
        me=me(seat), minutes=ark.config["watch_minutes"], ship=ark.config["ship"], others=others, captain="" if ark.captain.name in ("", "Captain") else f", {ark.captain.name},", moods=" ".join(f"({m})" for m in words.MOODS),
        stories=f"The crew tells this about you. These are stories, not memories: {f.stories}\n" if f.stories else "",
        mind=_where(urlsplit(e.url).hostname or "" if e else ""),
        kin=words.OLDER if f.senior else words.YOUNGER_ROOM if places.small_hands(seat) else words.YOUNGER, help=words.HELP_OLDER if f.senior else words.HELP_YOUNGER,
        extra='\nYou are two girls with one mind. When you speak, put " / " where the other one takes over: "We found a door / and we have decided not to say where." Either of you may do the talking.\n' if f.bodies > 1 else "").strip()


def waking_page(ark, seat) -> str:
    """At most a page: her own words first, then what the ship knows."""
    st, out = ark.store, []
    diary = st.rows("select * from diary where who=? order by id desc limit 12", seat.id)
    if diary:
        out.append("From your diary:\n" + "\n".join(f"- {d['day']}: {d['summary']}" for d in reversed(diary)))
        if last := _last_pages(diary): out.append(last)
    if wants := st.rows("select * from wants where who=? and done is null order by touched desc limit 8", seat.id):
        out.append("What you want, as you wrote it down:\n" + "\n".join(f"- {w['text']}" + (f" (next: {w['next']})" if w["next"] else "") for w in wants))
    here = [s.id for s in ark.seats.values() if s is not seat and s.up] + ["captain"]
    known = []
    for who in here:
        for m in st.rows("select id, text from memories where who=? and about=? and gone is null and history is null order by id desc limit 3", seat.id, who):
            known.append(f"- {m['id']}. {ark.name_of(who)}: {m['text']}")
    if known: out.append("What you noted about the people who are around:\n" + "\n".join(known[:14]))
    rest = st.rows("select id, about, text, source, sure from memories where who=? and gone is null and history is null order by id desc limit 40", seat.id)
    rest = [m for m in rest if m["about"] not in here][:8]
    if rest: out.append("Other things you wanted to keep:\n" + "\n".join(f"- {m['id']}. {m['text']}" + ("" if m["sure"] else " (you were not sure)") + (f" (you heard it from {m['source']})" if m["source"] not in ("seen", "made", "") else "") for m in rest))
    if promises := st.rows("select *, count(*) over () n from promises where who=? and done is null order by id desc limit 6", seat.id):
        out.append((f"The last 6 of {n} promises you have not crossed off (`promise` shows all, and crosses one off by its number):\n" if (n := promises[0]["n"]) > 6 else "Promises you made:\n") + "\n".join(f"- {p['id']}. to {ark.name_of(p['to_whom'])}: {p['text']}" + (f" (by {p['due']})" if p["due"] else "") for p in promises))
    mine = st.rows("select p.* from projects p join members m on m.project=p.id where m.who=? and p.status in ('open','paused') order by p.updated desc limit 5", seat.id)
    if mine: out.append("Your projects:\n" + "\n".join(f"- {p['title']} ({p['status']}, last touched {words.ago(p['updated'])}), in /ark/shared/projects/{p['slug']}" for p in mine))
    if theirs := opened(ark, seat): out.append(theirs)
    if asked := [p for p in ark.given.for_her(seat.id) if p["state"] == "open"]: out.append("Pull requests:\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\" ({words.quoted(p['name'])}), " + ("yours, and not decided yet" if p["who"] == seat.id else f"from {ark.name_of(p['who'])}, for you to decide") for p in asked[:6]) + _more(asked))
    if boat := ark.lifeboat.for_her(seat): out.append(boat)
    return "\n\n".join(out) + ("\n" if out else "")


def _more(all: list) -> str: return f"\n- and {len(all) - 6} more. `pull_request` shows them" if len(all) > 6 else ""


def opened(ark, seat) -> str:
    """The captain's own folders that she may look into. On her first day as well, because nobody was there to be told."""
    return "What the captain has opened to you:\n" + "\n".join(f"- {g['called']}, {g['at']}" + ("" if g["kind"] == "folder" else f" (you can {ark.given.MAY[g['may']]})") + (f": {words.quoted(g['about'][:160])}" if g["about"] else "") for g in theirs[:6]) + _more(theirs) if (theirs := [g for g in ark.given.open_to(seat.id) if not g["own"]]) else ""


def _last_pages(diary: list[dict], most: int = 2400) -> str:
    """The last page in full, and what else she wrote on that day, as far as it fits."""
    pages, room = [], most
    for d in diary:
        if d["day"] != diary[0]["day"] or not d["text"] or (pages and len(d["text"]) > room): break
        pages.append(d["text"][:1800]); room -= len(d["text"])
    return ("The last page in full:\n" if len(pages) == 1 else f"The last {len(pages)} pages in full, all from the same day:\n") + "\n…\n".join(reversed(pages)) if pages else ""


def write_diary(ark, seat, summary: str, text: str) -> None:
    ark.store.write_diary(seat.id, summary, text)
    d = day()
    put(seat, f"diary/{d}.md", f"## {words.clock()}\n{summary}\n\n{text}\n\n", append=True)
    ark.bus.emit("diary", seat.id, seat.room, day=d)


def last_words(ark, seat, before: tuple[float, str] = (0.0, "")) -> None:
    """She fell asleep without using the diary. If she wrote her page beside it, here it is. If not, what was on her mind `before`, or what
    she said last, is better than an empty page, and better than "Good night."."""
    since = seat.woke or 0
    said = ark.store.row("select data from events where type='say' and who=? and ts>=? and json_extract(data,'$.behind') is null order by id desc limit 1", seat.id, since)          # what was said behind her shut door is thrown away, and a page is not
    today = [t for t in (*(text for at, text in (seat.thought, before) if at >= since), json.loads(said["data"]).get("text", "") if said else "") if t]
    if not today: return
    text = next((t for t in today if len(t) > 40), max(today, key=len))
    write_diary(ark, seat, words.line(re.split(r"(?<=[.!?…])\s", text, maxsplit=1)[0], 200), f"(You fell asleep before you wrote a page. The ship kept the last of your words from that day.)\n{text}")


def remember(ark, seat, text: str, about: str = "", source: str = "seen", sure: bool = True) -> int:
    id = ark.store.remember(seat.id, text, about, source, sure, ark.store.last_id())
    put(seat, f"people/{about}.md" if about in ark.seats or about == "captain" else "notes.md", f"- {day()}: {text}{'' if sure else ' (not sure)'}\n", append=True)
    return id


def since(m: dict) -> str:
    """What she has put away says so wherever she meets it again, and since when."""
    return f"history since {time.strftime('%-d %B %Y', words.local(m['history']))}" if m["history"] else ""


def _heard(ark, e, most: int | None = None) -> str:
    text = str(e.data.get("text") or e.data.get("title") or ""); cut = most and len(text) > most
    return f"- {time.strftime('%-d %b %H:%M', time.localtime(e.ts))}, {ark.name_of(e.who)}: \"{words.quoted(text[:most] if cut else text)}{'…' if cut else ''}\"" + (f" (there is more: line {e.id})" if cut else "")


def line(ark, seat, number: int) -> str | None:
    """One line of the log from its first word to its last, for whoever could have found it with `recall`. Of any other it is not even said that there is one."""
    e = ark.store.event(number) if 0 < number < 1 << 62 else None
    return _heard(ark, e) if e and e.type in SPOKEN and (e.who == seat.id or seat.was_there(e)) else None


def recall(ark, seat, query: str) -> str:
    """Her own notes first, then lines she was in the room for."""
    out = []
    for r in ark.store.recall(seat.id, query):
        if r["kind"] == "diary": out.append(f"- diary, {r['day']}: {r['summary']}")
        else: out.append(", ".join(filter(None, (f"- memory {r['id']}", f"noted {words.ago(r['ts'])}", since(r)))) + f": {r['text']}" + ("" if r["sure"] else " (not sure)"))
    heard = []
    for e in ark.store.search_lines(query, 40):
        if len(heard) >= 8: break
        if e.who == seat.id or seat.was_there(e): heard.append(_heard(ark, e, 220))
    if heard: out.append("From the ship's log, things you were there for:"); out += heard
    return "\n".join(out)
