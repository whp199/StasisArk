"""Places where people talk about things they found: Hacker News, Lobsters and Lemmy."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Iterable
from urllib.parse import quote, urlencode, urlsplit

from .item import FeedError, Item, Source, at, maybe
from .net import Net, relaxed
from .page import follow as read_link
from .words import count, plain, tidy, together, unmarked, when

LEMMY = "lemmy.world"


def _some(talk: Iterable[tuple[int, str, str]], limit: int = 40) -> list[tuple[str, str]]:
    """The start of every conversation, rather than all of the first one. Takes (depth, who, text) in reading order."""
    out, answers = [], 0
    for depth, who, text in talk:
        answers = answers + 1 if depth else 0
        if text and answers <= 3: out.append((f"↳ {tidy(who, 60)}" if depth else tidy(who, 60), tidy(text, 1200, lines=True)))
    return out[:limit]


async def _with_article(net: Net, item: Item) -> Item:
    """Most posts are a link to something. Bring that along, so there is more to talk about than a title."""
    if item.url == item.extra.get("talk"): return item
    try: page = await read_link(net, item.url)
    except FeedError as e: return replace(item, extra=item.extra | {"note": f"The linked page could not be read: {e}"})
    return replace(item, text="\n\n".join(t for t in (item.text, page.text) if t), image=item.image or page.image, extra=item.extra | ({"note": n} if (n := page.extra.get("note")) else {}))


# ---- Hacker News ------------------------------------------------------------
def _hn(d: dict[str, Any]) -> Item:
    id = str(d.get("objectID") or d.get("id")); talk = f"https://news.ycombinator.com/item?id={id}"
    return Item("hackernews", id, tidy(d.get("title"), 300) or "A comment on Hacker News", d.get("url") or talk, tidy(d.get("author"), 60), plain(d.get("story_text") or d.get("text"), 6000), when=when(d.get("created_at_i")),
                score=together(count(d.get("points"), "point"), count(d.get("num_comments"), "comment")), extra={"talk": talk})


async def hn_fetch(net: Net, query: str, limit: int) -> list[Item]:
    d = await net.json("https://hn.algolia.com/api/v1/search?" + urlencode({"tags": "story", "query": query, "hitsPerPage": limit} if query else {"tags": "front_page", "hitsPerPage": limit}), keep=300)
    if not d.get("hits"): raise FeedError(f"Hacker News has nothing about “{query}”. Try other words.")
    return [_hn(h) for h in d["hits"]]


def _hn_talk(children: list[dict[str, Any]], depth: int = 0) -> Iterable[tuple[int, str, str]]:
    for c in children or []:
        yield depth, c.get("author") or "somebody", plain(c.get("text"))
        yield from _hn_talk(c.get("children"), depth + 1)


async def _hn_look(net: Net, id: str) -> Item:
    d = await net.json(f"https://hn.algolia.com/api/v1/items/{quote(id)}", keep=300)
    replies = list(_hn_talk(d.get("children")))
    return replace(_hn(d | {"num_comments": len(replies)}), replies=_some(replies))


async def hn_expand(net: Net, item: Item) -> Item: return await _with_article(net, await _hn_look(net, item.id))


async def hn_follow(net: Net, link: str) -> Item | None:
    m = re.search(r"/item\?(?:.*&)?id=(\d+)", link)
    return await _hn_look(net, m[1]) if m else None


# ---- Lobsters ---------------------------------------------------------------
def _lobster(d: dict[str, Any]) -> Item:
    talk = d["comments_url"]
    return Item("lobsters", d["short_id"], tidy(d["title"], 300), d.get("url") or talk, tidy(d.get("submitter_user"), 60), unmarked(d.get("description_plain")), when=when(d.get("created_at")),
                score=together(count(d.get("score"), "point"), count(d.get("comment_count"), "comment")), extra={"talk": talk, "tags": d.get("tags") or []})


async def lobsters_fetch(net: Net, query: str, limit: int) -> list[Item]:
    tag = query.lower().split()[0].strip("#/") if query else ""
    try: d = await net.json(f"https://lobste.rs/{'hottest' if not tag else 'newest' if tag == 'newest' else 't/' + quote(tag)}.json", keep=300)
    except FeedError as e:
        if e.status == 404: raise FeedError(f"Lobsters has no tag called “{tag}”. Some it has: art, science, games, historical, retrocomputing. With no tag you get what is popular.") from None
        raise
    return [_lobster(x) for x in d][:limit]


async def lobsters_expand(net: Net, item: Item) -> Item: return await _with_article(net, await _lobsters_look(net, item.id))


async def _lobsters_look(net: Net, id: str) -> Item:
    d = await net.json(f"https://lobste.rs/s/{quote(id)}.json", keep=300)
    return replace(_lobster(d), replies=_some((c.get("depth") or 0, str(c.get("commenting_user")), unmarked(c.get("comment_plain"), 1200)) for c in d.get("comments") or []))


async def lobsters_follow(net: Net, link: str) -> Item | None:
    m = re.search(r"/s/(\w+)", urlsplit(link).path)
    return await _lobsters_look(net, m[1]) if m else None


# ---- Lemmy ------------------------------------------------------------------
def _lemmy(v: dict[str, Any], host: str) -> Item:
    p, n = v["post"], v["counts"]
    link, talk = p.get("url") or "", f"https://{host}/post/{p['id']}"
    ends = lambda kinds: bool(re.search(rf"\.(?:{kinds})(?:\?|$)", link, re.I))
    picture, film = ends("jpe?g|png|webp|gif|avif"), ends("mp4|webm")          # then the post is the thing itself, not a link to something
    return Item("lemmy", f"{host}/{p['id']}", tidy(p["name"], 300), talk if picture or film or not link else link, tidy(v["creator"]["name"], 60), unmarked(p.get("body")), p.get("thumbnail_url") or (link if picture else ""), link if film else "",
                when(p.get("published")), together(count(n.get("score"), "point"), count(n.get("comments"), "comment")), extra={"talk": talk, "community": v["community"]["name"]} | ({"alt": alt} if (alt := tidy(p.get("alt_text"), 500)) else {}))


def _calm(posts: list[dict[str, Any]], host: str, allow_nsfw: bool = False) -> list[Item]:
    return [_lemmy(v, host) for v in posts if not (v["post"].get("featured_local") or (not allow_nsfw and (v["post"].get("nsfw") or v["community"].get("nsfw"))))]


async def lemmy_fetch(net: Net, query: str, limit: int) -> list[Item]:
    group = re.fullmatch(r"(?:!|/?c/)?([\w.]+@[\w.-]+)|(?:!|/?c/)(\w+)", query)
    if group: path = "post/list?" + urlencode({"community_name": group[1] or group[2], "sort": "Hot", "limit": min(50, limit + 5)})
    elif query: path = "search?" + urlencode({"q": query, "type_": "Posts", "sort": "TopYear", "limit": min(50, limit + 5)})
    else: path = "post/list?" + urlencode({"type_": "All", "sort": "Hot", "limit": min(50, limit + 5)})
    try: d = await net.json(f"https://{LEMMY}/api/v3/{path}", keep=180)
    except FeedError as e:
        if group and e.status in (400, 404): raise FeedError(f"Lemmy does not know the community {query}. They look like !aww@lemmy.world.") from None
        raise
    if not (found := _calm(d.get("posts") or [], LEMMY, allow_nsfw=relaxed(net))): raise FeedError(f"There is nothing in {query} right now." if group else f"Lemmy has nothing for “{query}”. Try other words.")
    return found[:limit]


async def _lemmy_look(net: Net, host: str, id: str) -> Item:
    v = (await net.json(f"https://{host}/api/v3/post?" + urlencode({"id": id}), keep=180))["post_view"]
    if not (found := _calm([v | {"post": v["post"] | {"featured_local": False}}], host, allow_nsfw=relaxed(net))): raise FeedError("That post is marked as being for adults, so the ship leaves it where it is.")
    talk = (await net.json(f"https://{host}/api/v3/comment/list?" + urlencode({"post_id": id, "sort": "Top", "max_depth": 3, "limit": 50}), keep=180)).get("comments") or []
    return replace(found[0], replies=_some(_lemmy_talk(talk)))


def _lemmy_talk(comments: list[dict[str, Any]]) -> Iterable[tuple[int, str, str]]:
    """The best conversations first, each with its answers. A comment's path is '0.12.34': who it answers, from the top."""
    paths = [c["comment"]["path"].split(".")[1:] for c in comments]
    first = {p[0]: i for i, p in reversed(list(enumerate(paths)))}
    for path, c in sorted(zip(paths, comments), key=lambda pc: (first[pc[0][0]], pc[0])):
        yield len(path) - 1, c["creator"]["name"], "" if c["comment"].get("removed") or c["comment"].get("deleted") else unmarked(c["comment"]["content"], 1200)


async def lemmy_expand(net: Net, item: Item) -> Item: return await _with_article(net, await _lemmy_look(net, *item.id.split("/")))


async def lemmy_follow(net: Net, link: str) -> Item | None:
    m = re.fullmatch(r"https://([^/]+)/post/(\d+).*", link)
    return await maybe(_lemmy_look(net, m[1], m[2])) if m else None


SOURCES = [Source("hackernews", "Hacker News", "nothing for the front page, or words to look for", hn_fetch, hn_expand, hn_follow, at("news.ycombinator.com"), starts=("",)),
           Source("lobsters", "Lobsters", "nothing for what is popular, or one tag such as art or science", lobsters_fetch, lobsters_expand, lobsters_follow, at("lobste.rs"), starts=("", "art", "science", "retrocomputing")),
           Source("lemmy", "Lemmy", "nothing for what is popular, a community such as !aww@lemmy.world, or words to look for", lemmy_fetch, lemmy_expand, lemmy_follow,
                  r"^(?:lemmy\.[\w.-]+|[\w-]+\.lemmy\.\w+|sh\.itjust\.works|beehaw\.org|programming\.dev|sopuli\.xyz|feddit\.\w+|aussie\.zone)/post/\d+", starts=("!superbowl@lemmy.world", "!aww@lemmy.world", "!birding@lemmy.world"))]      # owls, soft things, birds; what is popular is mostly quarrels
