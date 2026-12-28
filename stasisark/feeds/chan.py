"""4chan, through the read-only door it offers to programs (github.com/4chan/4chan-API).

Their rules: at most one request a second, say where it is from, link to it. Ours: only boards
marked worksafe, unless the captain lists others under feeds.boards; small pictures only, veiled
until the captain wants to see them; and posts with slurs or crude talk are left out, with a count.
"""

from __future__ import annotations

import random
import re
from typing import Any
from urllib.parse import urlsplit

from .item import FeedError, Item, Source, at
from .net import Net, relaxed
from .words import count, plain, tidy, together

QUIET = ("po", "an", "diy", "out", "ck", "tg", "vr", "toy", "trv", "x")       # where an evening can start when nobody says where
CRUDE = re.compile(r"\bn[i1]gg|\bgoy|\bcuck|\bbitch|\bsluts?\b|\bkys\b|\bf[a4]gg?[o0]t|\bfags?\b|\bk[i1]kes?\b|\btrann(?:y|ies)|\btroon|\bch[i1]nks?\b|\bp?ajeet|\bretard|\brap(?:e|ist)\b|\bporn|\bhentai|\bcum\b|\bcoom|\bhorny|\bpussy|\bcock\b|\btits?\b|\bwh[o0]re|\bloli", re.I)


def words_of(html: Any) -> str:
    """A post as people see it: >>quotes and >green lines stay, spoilers are marked."""
    return plain(re.sub(r"<(/?)s>", r"[\1spoiler]", str(html or "")), 2000)


async def _board(net: Net, name: str) -> dict[str, Any]:
    """The board, if it may be read. The site's own mark decides, looked up afresh, never our memory of it."""
    boards = {b["board"]: b for b in (await net.json("https://a.4cdn.org/boards.json", keep=6 * 3600))["boards"]}
    if name not in boards: raise FeedError(f"4chan has no board /{name}/. Some quiet ones: " + ", ".join(f"{b} ({tidy(boards[b]['title'], 40)})" for b in QUIET if b in boards) + ".")
    if not boards[name].get("ws_board") and name not in _added(net): raise FeedError(f"/{name}/ is not marked worksafe, so the ship stays out of it. The captain can change that under [feeds] boards in ark.toml.")
    return boards[name]


def _added(net: Net) -> list[str]: return [str(b).strip("/ ") for b in net.settings.get("boards") or []]


def _post(p: dict[str, Any], board: str, thread: int) -> Item:
    text = words_of(p.get("com"))
    picture = f"https://i.4cdn.org/{board}/{p['tim']}s.jpg" if p.get("tim") and not p.get("filedeleted") else ""
    return Item("4chan", f"{board}/{thread}", tidy(plain(p.get("sub")) or text, 90) or f"A picture on /{board}/", f"https://boards.4chan.org/{board}/thread/{thread}", plain(p.get("name")) or "Anonymous", text, picture, when=p.get("time"),
                score=together(count(p.get("replies"), "reply", "replies"), count(p.get("images"), "picture")), extra={"board": board, "from": f"4chan /{board}/"} | ({"veiled": True} if picture else {}))


async def fetch(net: Net, query: str, limit: int) -> list[Item]:
    name, _, words = query.strip().partition(" ")
    name = name.strip("/").lower() or random.choice(QUIET)
    await _board(net, name)
    pages = await net.json(f"https://a.4cdn.org/{name}/catalog.json", keep=60)
    threads = [_post(t, name, t["no"]) for p in pages for t in p["threads"] if not t.get("sticky")]
    open_all = relaxed(net)
    fits = lambda i: (open_all or not CRUDE.search(f"{i.title} {i.text}")) and all(w in f"{i.title} {i.text}".lower() for w in words.lower().split())
    if not (found := [i for i in threads if fits(i)]): raise FeedError(f"Nobody on /{name}/ is talking about “{words}” right now." if words else f"/{name}/ has nothing to show right now. Try another board.")
    return found[:limit]


async def expand(net: Net, item: Item) -> Item: return await _thread(net, *item.id.split("/")) if "/" in item.id else item


async def _thread(net: Net, board: str, no: str) -> Item:
    await _board(net, board)
    try: posts = (await net.json(f"https://a.4cdn.org/{board}/thread/{no}.json", keep=30))["posts"]
    except FeedError as e:
        if e.status == 404: raise FeedError("That thread is gone. Threads do not live long there.", 404) from None
        raise
    said = [(f"{plain(p.get('name')) or 'Anonymous'} {p['no']}", words_of(p.get("com")) or "[only a picture]") for p in posts[1:]]
    fine = said if relaxed(net) else [r for r in said if not CRUDE.search(r[1])]
    notes = [f"{count(n, 'reply', 'replies')} left out for slurs or crude talk." if (n := len(said) - len(fine)) else "", f"{len(fine) - 80} replies in the middle left out, to keep it short." if len(fine) > 80 else ""]
    item = _post(posts[0], board, int(no))
    item.replies = fine if len(fine) <= 80 else fine[:20] + fine[-60:]
    if note := " ".join(n for n in notes if n): item.extra["note"] = note
    return item


async def follow(net: Net, link: str) -> Item | None:
    path = urlsplit(link).path
    if m := re.match(r"/(\w+)/thread/(\d+)", path): return await _thread(net, m[1], m[2])
    if m := re.match(r"/(\w+)/(\d+)s?\.(jpg|png|gif|webm)$", path):
        await _board(net, m[1])
        return Item("4chan", f"{m[1]}/{m[2]}", f"A picture from /{m[1]}/", link, image=f"https://i.4cdn.org/{m[1]}/{m[2]}s.jpg", extra={"board": m[1], "from": f"4chan /{m[1]}/", "veiled": True})
    if m := re.match(r"/(\w+)(?:/|/catalog)?$", path):
        b = await _board(net, m[1])
        return Item("4chan", m[1], f"/{m[1]}/ {plain(b['title'])}", link, text=plain(b.get("meta_description")), extra={"board": m[1], "from": f"4chan /{m[1]}/", "note": f"This is a whole board. Ask the 4chan source for {m[1]} to see its threads."})
    return None


SOURCE = Source("4chan", "4chan", "a board such as po, or a board and words: “ck soup”. Nothing means one of the quiet boards", fetch, expand, follow, at("4chan.org", "4channel.org", "4cdn.org"), starts=("",))
