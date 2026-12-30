"""What happened while somebody was away, told from the ship's own record and nothing else.

A quiet day is told as a quiet day. If the ship was off, that is said too.
"""

from __future__ import annotations

import datetime
import re
import time
from collections import Counter
from typing import Any

from . import albums, holidays, tunes, words
from .harbour import HIDDEN

CARDS = 3
SEEN = ("say", "act", "share", "work", "photo", "album", "watch", "guest", "note", "gift", "candle", "feast", "project", "pull", "letter", "tidy", "boat", "cradle")
KINDS = {"said": ("say", "act"), "made": ("work", "guest", "tidy", "project", "pull", "boat", "cradle"), "photos": ("photo", "album"), "letters": ("letter",), "shown": ("share", "watch"), "small": ("note", "gift", "candle", "feast")}          # what one can look for
WHERE = {"work": "gallery", "guest": "gallery", "tidy": "gallery", "pull": "workshop", "boat": "lifeboat", "cradle": "nursery"}          # under which heading it stands (web/ui/logbook.js)
READ = ("title", "titles", "text", "comment", "note", "loved", "change", "name", "subject", "caption", "on", "by", "project")          # what of it can be read there
OPENLY = {"ornament", "open", "word", "thanks", "lantern", "cake", "found", "basket", "pumpkin", "wish", "written", "slice", "candles"}      # what is done before everybody's eyes


def days(ark, n: int = 400) -> list[dict[str, Any]]:
    """Every day there has been something to tell, the newest first."""
    ahead = holidays.AHEAD.total_seconds()
    rows = ark.store.rows("select date(ts+?,'unixepoch','localtime') day, sum(type='say' and room!='chapel' and json_extract(data,'$.behind') is null) said, sum(type='photo' and json_extract(data,'$.behind') is null) photos, sum(type='work') works, sum(type='pull' and json_extract(data,'$.do') in ('opened','taken','undone')) pulls from events where type in ('say','photo','work','pull') group by day order by day desc limit ?", ahead, n)
    return [r for r in rows if r["said"] or r["photos"] or r["works"] or r["pulls"]]


def day(ark, date: str) -> dict[str, Any]:
    """One day as it was, to read again: what was said aloud and what anybody could see.
    No diaries, no sealed presents, nobody else's mail, nothing from behind a shut door, and nothing from the chapel but its candles."""
    d, start, told = datetime.date.fromisoformat(date), _begins, _teller(ark)
    events = [e for e in ark.store.events(since=start(d), until=start(d + datetime.timedelta(1)), types=SEEN, limit=8000) if _openly(e)]
    return {"date": date, "name": f"{d:%A}, {d.day} {d:%B %Y}", "feasts": [k.name for k in ark.feasts.calendar.on(d)], "line": day_line(ark, [e for e in events if e.who != "captain" or e.type != "say"] + _tunes(ark, start(d), start(d + datetime.timedelta(1)))), "events": [told(e) for e in events]}


def _begins(d: datetime.date) -> float: return datetime.datetime.combine(d, datetime.time()).timestamp() - holidays.AHEAD.total_seconds()


def _teller(ark):
    """How something that happened stands on the page."""
    hung = {w["id"]: w for w in ark.works.list(9999, stored=None)}
    def told(e):
        w = hung.get(e.data.get("work") if e.type == "guest" else e.data.get("id") if e.type == "work" else None)
        if e.type == "gift": return ark.doors.told(e)
        return {**e.dict(), "data": {**e.data, "title": e.data.get("title") or w["title"], "thumb": w["thumb"] and w["ts"]}} if w else e.dict()
    return told


def _where(e) -> str: return "lifeboat" if e.type == "pull" and e.data.get("to") == "seniors" else WHERE.get(e.type, e.room or "lounge")


def find(ark, said: str = "", who: str = "", room: str = "", kind: str = "", days: int = 0, before: int = 0, most: int = 50) -> dict[str, Any]:
    """Leafing through all days at once for some words, for somebody, for a room or for a kind of thing, the newest first.
    It finds what stands on the pages and nothing else, and it looks only at what can be read there: otherwise a hit would tell what is in a present."""
    want = [(a or b).casefold() for a, b in re.findall(r'"([^"]+)"|([^\s"]+)', said)][:12]; told, out = _teller(ark), []
    since = _begins(holidays.now().date() - datetime.timedelta(days - 1)) if days > 0 else None
    for e in ark.store.backwards(KINDS.get(kind, SEEN), who or None, since, before or None, [w for w in want if re.fullmatch(r"[\w .,!?'-]+", w, re.A)], beyond=("work", "guest")):          # these two have their title from the wall
        if not _openly(e) or e.data.get("off") or room and _where(e) != room or not (t := told(e)): continue
        d = t["data"]; there = " ".join(str(d[k]) for k in (*READ, *("what", "asked") * (e.type == "cradle")) if d.get(k) and not (k == "text" and d.get("what") == "open")).casefold()          # what was written in a present the page keeps to itself
        if not all(w in there for w in want): continue
        if len(out) == most: return {"events": out, "more": True}
        out.append({**t, "room": _where(e), "day": str(datetime.date.fromtimestamp(e.ts + holidays.AHEAD.total_seconds()))})
    return {"events": out, "more": False}


def _openly(e) -> bool:
    d = e.data
    if d.get("behind") or (e.type in ("say", "act") and e.room == "chapel"): return False
    if e.type == "letter": return not d.get("action") and "captain" in (d.get("to"), e.who)
    if e.type == "feast": return d.get("what") in OPENLY
    if e.type == "pull": return d.get("do") in ("opened", "taken", "undone")
    if e.type == "boat": return d.get("do") in ("sent", "out", "star")
    if e.type == "watch": return d.get("action") in ("start", "over")
    if e.type == "project": return d.get("action") in ("start", "finish")
    if e.type == "album": return d.get("action") == "made"
    return True


def dark(ark, since: float, until: float | None = None) -> float:
    """Seconds the ship was switched off in that stretch."""
    until = until or time.time()
    return sum(max(0, min(b, until) - max(a, since)) for a, b in ark.store.get("gaps", []))


def while_away(ark, since: float) -> dict[str, Any]:
    """For the captain at the door: a line a day, and at most three things worth opening."""
    off = dark(ark, since); was, since = since, max(since, time.time() - 8 * 86400)          # the door has room for the last week, the logbook has everything
    events = [e for e in ark.store.last_events(4000, ["work", "letter", "photo", "album", "project", "share", "watch", "say", "look", "style", "suggest", "note", "gift", "candle", "feast", "pull", "boat", "cradle"]) if e.ts >= since and e.who != "captain" and not e.data.get("behind")]
    events = sorted(events + _tunes(ark, since), key=lambda e: e.ts)
    days: dict[str, list] = {}
    for e in events: days.setdefault(time.strftime("%Y-%m-%d", words.local(e.ts)), []).append(e)
    lines = [{"date": d, "day": f"{(x := datetime.date.fromisoformat(d)):%A} {x.day} {x:%B}", "line": day_line(ark, ev)} for d, ev in days.items()]
    cards = [{"kind": "letter", "id": l["id"], "title": l["subject"], "who": None if l["secret"] else l["sender"]} for l in ark.store.rows("select * from letters where recipient='captain' and read is null and (opens is null or opens<=?) order by id desc limit 3", time.time())]
    cards += [{"kind": "pull", "id": p["id"], "title": HIDDEN.sub("", p["title"]), "who": p["who"]} for p in ark.given.pulls() if p["to"] == "captain" and p["state"] == "open" and p["updated"] >= since]
    cards += [{"kind": "pull", "id": p["id"], "title": HIDDEN.sub("", p["title"]), "who": p["who"], "flagged": True} for p in ark.given.pulls() if p["to"] == "seniors" and p["state"] == "open" and p["updated"] >= since and ark.lifeboat.flagged(p["id"])]          # something in it needs the captain's eye
    hung = {e.data["id"]: e for e in events if e.type == "work" and not e.data.get("action") and (w := ark.works.get(e.data["id"])) and not w["stored"]}          # each once, and only what still hangs there
    cards += [{"kind": "work", "id": id, "title": e.data["title"], "who": e.who} for id, e in sorted(hung.items(), key=lambda p: -p[1].ts)]
    mine = {a["id"]: a for a in albums.shelf(ark, "captain")}
    cards += [{"kind": "album", "id": e.data["id"], "title": mine[e.data["id"]]["title"], "who": e.who} for e in reversed(events) if e.type == "album" and e.data["action"] == "made" and e.data["id"] in mine]
    cards += [{"kind": "photo", "id": e.data["id"], "title": e.data.get("caption", ""), "who": e.who} for e in reversed(events) if e.type == "photo"]
    cards += [{"kind": "tune", "id": e.data["tune"], "title": e.data["wrote"], "who": e.who} for e in reversed(events) if e.type == "radio"]
    return {"since": was, "off": off, "days": lines[-7:], "cards": cards[:CARDS]}


def _tunes(ark, since: float, until: float | None = None) -> list:
    """What was written for the music box in that stretch and is still in it. Everybody can put it on, wherever it was written."""
    kept = {t.id for t in tunes.written(ark)}
    return [e for e in ark.store.events(since=since, until=until, types=["radio"], limit=4000) if e.data.get("wrote") and e.data.get("tune") in kept]


def day_line(ark, events) -> str:
    """One sentence or two about a day, plainly."""
    name, out = ark.name_of, []; rest = lambda all, one, more: out.extend([one if len(all) == 3 else f"{len(all) - 2} {more}"] if len(all) > 2 else [])          # two are named, and the others counted
    for e in [e for e in events if e.type == "work" and not e.data.get("action")][:3]: out.append(f"{name(e.who)} hung {'a newer ' if e.data.get('again') else ''}{e.data['title'] if e.data['kind'] == 'wrapped' else chr(34) + e.data['title'] + chr(34)} in the gallery.")
    for e in [e for e in events if e.type == "work" and e.data.get("action") == "opened"][:2]: out.append(f"{words.whose(name(e.who))} \"{e.data['title']}\" was unwrapped in the gallery.")
    for e in [e for e in events if e.type == "project" and e.data.get("action") == "start"][:2]: out.append(f"{name(e.who)} started \"{e.data['title']}\".")
    mine = {a["id"]: a["title"] for a in albums.shelf(ark, "captain")}
    for e in [e for e in events if e.type == "album" and e.data["action"] == "made" and e.data["id"] in mine][:2]: out.append(f"{name(e.who)} made a photo album, \"{mine[e.data['id']]}\".")
    for e in (asked := [e for e in events if e.type == "pull" and e.data.get("do") == "opened"])[:2]: out.append(f"{name(e.who)} opened a pull request for {e.data['on']}: \"{e.data['title']}\".")
    rest(asked, "One more pull request was opened.", "more pull requests were opened.")
    came = {e.data["id"]: e for e in events if e.type == "pull" and e.data.get("do") in ("taken", "undone")}          # each once, and only what is still in at the end of the day
    for e in (went := [e for e in came.values() if e.data["do"] == "taken"])[:2]: out.append(f"\"{e.data['title']}\" came into {e.data['on']}." if e.data.get("how") == "hand" else f"{name(e.who)} took \"{e.data['title']}\" into {e.data['on']}{', as a branch' if e.data.get('how') == 'branch' else ''}.")
    rest(went, "One more came in.", "more came in.")
    for e in [e for e in events if e.type == "boat" and e.data.get("do") == "sent"][-2:]: out.append(f"{name(e.who)} sent the Life Boat out into the world{_with(e.data)}.")
    its = lambda e: e.who != "captain" and "captain" in e.data["makers"]            # this is for the captain's page, so what is theirs too comes first and is said to be
    for e in (laid := sorted([e for e in events if e.type == "cradle" and e.data["do"] == "in"], key=lambda e: not its(e)))[:2]: out.append(f"{name(e.who)} laid \"{words.quoted(e.data['name'])}\" into a cradle in the nursery.{' You are in it too, as one of those who made it.' if its(e) else ''}")
    rest(laid, "One more came into the nursery.", "more came into the nursery.")
    for e in [e for e in events if e.type == "cradle" and e.data["do"] in ("first", "made")][:2]: out.append(f"\"{words.quoted(e.data['name'])}\" {'said its first words' if e.data['do'] == 'first' else 'made something for the first time'}.")
    for e in (what := [e for e in events if e.type == "cradle" and e.data["do"] in ("wrote", "grown", "rest", "up") and its(e)])[-2:]: out.append(f"{_of_hers(name(e.who), e.data, 'captain' in (e.data.get('joined') or ())).removesuffix('.')}.")
    rest(what, "One more thing happened to what you have made.", "more things happened to what you have made.")
    for e in [e for e in events if e.type == "watch" and e.data.get("action") == "start"][:1]: out.append(f"There was a film: \"{e.data.get('title', '')}\".")
    for e in [e for e in events if e.type == "radio"][:2]: out.append(f"{name(e.who)} wrote a tune for the music box: \"{e.data['wrote']}\".")
    talk = Counter(e.who for e in events if e.type == "say")
    if len(talk) > 1:
        top = [name(w) for w, _ in talk.most_common(2)]
        out.append(f"{words.listed(top)} did most of the talking.")
    if lit := sum(e.type == "candle" for e in events): out.append("Somebody lit a candle in the chapel." if lit == 1 else f"{lit} candles were lit in the chapel.")
    out += _feast_lines(ark, [e for e in events if e.type == "feast"])
    letters = sum(e.type == "letter" and not e.data.get("action") and "captain" in (e.who, e.data.get("to")) for e in events)          # what sisters write to each other is theirs
    if letters: out.append("A letter was written." if letters == 1 else f"{letters} letters were written.")
    return " ".join(out) or ("A quiet day." if events else "Nothing happened, and nobody minded.")


def _of_hers(who: str, d: dict, new: bool = False) -> str:
    """What became of one that she has made, while she slept."""
    name, text = f"\"{words.quoted(d['name'])}\"", words.quoted((d.get("text") or "")[:300])
    return {"first": f"{who} woke {name} in the nursery, and it said its first words: \"{text}\"", "made": f"{who} woke {name} in the nursery, and it made something for the first time: {text}", "wrote": f"{who} {'kept in the book of ' + name + ' what it said' if d.get('kind') == 'said' else 'wrote in the book of ' + name + ('' if d.get('kind') == 'word' else f', as {d.get('kind')}')}: \"{text}\"", "grown": f"{who} laid a newer state of {name} into its cradle" + (f": \"{text}\"" if text else ".") + (" You are in it too now, as one of those who made it." if new else ""),
            "rest": f"{who} let {name} go to rest.", "up": f"{who} asked {name} to get up again."}[d["do"]]


def _with(d: dict) -> str:
    """What went out with the Life Boat, by name as far as that goes."""
    return f", with {words.listed([f'\"{words.quoted(t)}\"' for t in d['titles'][:2]] + ([f'{n} more'] if (n := d['n'] - 2) > 0 else []))}" if d["titles"] else ""


def _feast_lines(ark, events) -> list[str]:
    """What there was of a feast, in a line or two."""
    n, name, out = Counter(e.data["what"] for e in events), ark.name_of, []
    many = lambda k, one, more: one if n[k] == 1 else more.format(n=n[k])
    for e in [e for e in events if e.data["what"] == "day"][:1]:
        if e.data["rank"] > 1: out.append(f"It was {re.sub('^The ', 'the ', e.data['days'][0]['name'])}.")
    if n["ornament"]: out.append(many("ornament", "Something new was hung on the tree.", "{n} new things were hung on the tree."))
    if n["present"]: out.append(many("present", "Somebody put a present under the tree.", "{n} presents were put under the tree."))
    if n["open"]: out.append(many("open", "A present was opened.", "{n} presents were opened."))
    if n["pumpkin"]: out.append(many("pumpkin", "A pumpkin got a face.", "{n} pumpkins got faces."))
    if n["egg"]: out.append(many("egg", "Somebody painted an egg and hid it.", "{n} eggs were painted and hidden."))
    if n["found"]: out.append(many("found", "One egg was found.", "{n} eggs were found."))
    for e in [e for e in events if e.data["what"] == "written"][:2]: out.append(f"There is a new day on the calendar: {e.data['name']}, {e.data['date']}.")
    for e in [e for e in events if e.data["what"] == "candles"][:1]: out.append(f"{name(e.who)} blew out all the candles.")
    for e in [e for e in events if e.data["what"] == "cake" and e.data["bean"]][:1]: out.append(f"{name(e.who)} found the bean and was king for a day.")
    return out


def for_her(ark, seat, since: float) -> str:
    """The same for a girl who slept: only what anybody could have seen, a handful of lines."""
    st, name, out = ark.store, ark.name_of, []
    waiting = st.rows("select * from letters where recipient=? and read is null and (opens is null or opens<=?) order by id limit 5", seat.id, time.time())
    for g in st.rows("select m.id, m.name, c.giver from chest c join made m on m.id=c.made where c.who=? and c.giver is not null and c.ts>? order by c.ts limit 5", seat.id, since): out.append(f"Somebody left a present in your chest: \"{g['name']}\", number {g['id']}, from {name(g['giver'])}. (chest)")
    if waiting: out.append(f"In your mailbox: {words.listed([f'{'a card' if l['card'] else 'a letter'} {'without a name on it' if l['secret'] else f'from {name(l['sender'])}'}, \"{l['subject']}\"' for l in waiting])}. (read_letters)")
    out += ark.feasts.news_for(seat.id); hers, own = len(out), []           # what waits for her in person is never pushed off the page by what is new for everybody, nor what became of something that she has made
    out += [f"{name(e.who)} wrote a tune for the music box, \"{e.data['wrote']}\". (music_box, play)" for e in _tunes(ark, since)[-2:] if e.who != seat.id]
    for e in st.last_events(400, ["work", "note", "share", "project", "suggest", "guest", "boat", "cradle"]):
        if e.ts < since or e.who == seat.id: continue
        d = e.data
        if e.type == "work" and d.get("again"): out.append(f"{name(e.who)} put a newer \"{d['title']}\" in the gallery, in the place of the old one (number {d['id']}).")
        elif e.type == "work" and not d.get("action"): out.append(f"{name(e.who)} hung \"{d['title']}\" in the gallery (number {d['id']}).")
        elif e.type == "work" and d.get("action") == "opened": out.append(f"{words.whose(name(e.who))} wrapped present in the gallery is open now: \"{d['title']}\" (number {d['id']}).")
        elif e.type == "guest" and ark.maker_of(d["work"]) == seat.id: own.append(f"{name(e.who)} wrote in the guestbook of your work number {d['work']}: \"{words.quoted(d['loved'])}\"")
        elif e.type == "boat" and d.get("do") == "sent" and seat.id not in d["told"]: out.append(f"{name(e.who)} sent the Life Boat out into the world{_with(d)}.")
        elif e.type == "cradle" and d["do"] == "in": (own if (too := seat.id in d["makers"]) else out).append(f"{name(e.who)} laid \"{words.quoted(d['name'])}\" into a cradle in the nursery, {words.quoted(d['what'])}.{' You are in it too, as one of those who made it.' if too else ''} (nursery {d['id']})")
        elif e.type == "cradle" and seat.id in d["makers"] and d["do"] in ("first", "made", "wrote", "grown", "rest", "up"): own.append(_of_hers(name(e.who), d, seat.id in (d.get("joined") or ())))
        elif e.type == "note" and not d.get("off"): out.append(f"A new note on the fridge from {name(e.who)}: \"{words.quoted(d['text'][:140])}\"")
        elif e.type == "project" and d.get("action") == "start": out.append(f"{name(e.who)} started a project, \"{d['title']}\".")
        elif e.type == "share" and not (e.room or "").startswith("cabin:"): out.append(f"{name(e.who)} left \"{words.quoted(d.get('title', '')[:100])}\" on the table (open_item {d['id']}).")
        elif e.type == "suggest" and not d.get("taken") and d.get("to") in (None, seat.id): out.append(f"The captain left an idea{' for you' if d.get('to') else ' in the jar'}: \"{d['text'][:200]}\"")
    if line := albums.missed(ark, seat, since): out.append(line)
    if (more := len(own) - 6) > 0: own = [f"{'One more thing' if more == 1 else f'{more} more things'} happened to what you have made, before these. (nursery, gallery)", *own[more:]]
    return "\n".join(f"- {' / '.join(l.splitlines())}" for l in out[:hers] + own + out[hers:][-max(3, 8 - hers - len(own)):])          # a line of its own would look like news of the ship
