"""Small posts by people: Bluesky, Mastodon and Tumblr."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

from . import rss
from .item import FeedError, Item, Source, at, maybe
from .net import Net, relaxed
from .words import count, plain, tidy, together, when

GROWN_UP = "That post is marked as being for adults, so the ship leaves it where it is."


# ---- Bluesky ----------------------------------------------------------------
SKY = "https://public.api.bsky.app/xrpc/"
POPULAR = "at://did:plc:z72i7hdynmk6r22z27h6tvur/app.bsky.feed.generator/whats-hot"
ADULT = {"porn", "sexual", "nudity", "graphic-media", "sexual-figurative"}


def _marked(post: dict[str, Any]) -> bool: return any(l.get("val") in ADULT for l in [*(post.get("labels") or []), *(post["author"].get("labels") or [])])


def _sky(p: dict[str, Any]) -> Item:
    r, shown = p.get("record") or {}, p.get("embed") or {}
    shown = shown.get("media") or shown                         # a quoted post can carry its own pictures one level down
    picture, linked = (shown.get("images") or [{}])[0], shown.get("external") or {}
    text = tidy(r.get("text"), 3000, lines=True)
    if linked.get("uri"): text = "\n\n".join(t for t in (text, tidy(f"{linked.get('title') or ''}\n{linked.get('description') or ''}", 500, lines=True)) if t)
    more = {"alt": tidy(picture.get("alt") or shown.get("alt"), 800), "link": linked.get("uri")}
    return Item("bluesky", p["uri"], tidy(r.get("text"), 90) or f"A post by {p['author']['handle']}", f"https://bsky.app/profile/{p['author']['handle']}/post/{p['uri'].rsplit('/', 1)[-1]}", tidy(p["author"].get("displayName") or p["author"]["handle"], 80), text,
                picture.get("thumb") or linked.get("thumb") or shown.get("thumbnail") or "", when=when(r.get("createdAt")), score=together(count(p.get("likeCount"), "like"), count(p.get("replyCount"), "reply", "replies")), extra={k: v for k, v in more.items() if v})


async def sky_fetch(net: Net, query: str, limit: int) -> list[Item]:
    name = query.lstrip("@").strip()
    if not name: d = await net.json(f"{SKY}app.bsky.feed.getFeed?" + urlencode({"feed": POPULAR, "limit": min(50, limit + 5)}), keep=120)
    elif re.fullmatch(r"[\w-]+(\.[\w-]+)+", name):
        try: d = await net.json(f"{SKY}app.bsky.feed.getAuthorFeed?" + urlencode({"actor": name, "limit": min(50, limit + 5), "filter": "posts_no_replies"}), keep=120)
        except FeedError as e:
            if e.status == 400: raise FeedError(f"Nobody on Bluesky is called {name}.") from None
            raise
    else:
        near = (await net.json(f"{SKY}app.bsky.actor.searchActorsTypeahead?" + urlencode({"q": name, "limit": 6}), keep=3600)).get("actors") or []
        names = ", ".join(f"{a['handle']} ({tidy(a.get('displayName'), 40)})" for a in near)
        raise FeedError("Bluesky does not let programs search what people say. It works with a name" + (f"; these are close: {names}." if names else ", such as bsky.app, or with nothing at all for what is popular."))
    open_all = relaxed(net)
    found = [_sky(x["post"]) for x in d.get("feed") or [] if open_all or not _marked(x["post"])]
    if not found: raise FeedError("There is nothing there right now.")
    return found[:limit]


async def _sky_look(net: Net, uri: str) -> Item:
    t = (await net.json(f"{SKY}app.bsky.feed.getPostThread?" + urlencode({"uri": uri, "depth": 2, "parentHeight": 0}), keep=120))["thread"]
    if "post" not in t: raise FeedError("That post is not there any more.")
    open_all = relaxed(net)
    if not open_all and _marked(t["post"]): raise FeedError(GROWN_UP)
    said = []
    for r in t.get("replies") or []:
        for mark, x in (("", r), *(("↳ ", a) for a in (r.get("replies") or [])[:3])):
            if "post" in x and (open_all or not _marked(x["post"])) and (words := tidy(x["post"]["record"].get("text"), 800, lines=True)): said.append((mark + x["post"]["author"]["handle"], words))
    return replace(_sky(t["post"]), replies=said[:40])


async def sky_expand(net: Net, item: Item) -> Item: return await _sky_look(net, item.id)


async def sky_follow(net: Net, link: str) -> Item | None:
    m = re.search(r"/profile/([^/]+)/post/(\w+)", urlsplit(link).path)
    return await _sky_look(net, f"at://{m[1]}/app.bsky.feed.post/{m[2]}") if m else None


# ---- Mastodon ---------------------------------------------------------------
HOME = "mastodon.social"


def _toot(s: dict[str, Any], host: str) -> Item:
    text = plain(s.get("content"), 6000); shown = next(iter(s.get("media_attachments") or []), {})
    return Item("mastodon", f"{host}/{s['id']}", tidy(s.get("spoiler_text") or text, 90) or f"A post by {s['account']['acct']}", s.get("url") or s.get("uri") or "", tidy(s["account"].get("display_name") or s["account"]["acct"], 80), text,
                p if (p := str(shown.get("preview_url") or "")).startswith("https://") else "", when=when(s.get("created_at")), score=together(count(s.get("favourites_count"), "star"), count(s.get("replies_count"), "reply", "replies")),
                extra=({"alt": alt} if (alt := tidy(shown.get("description"), 800)) else {}) | ({"veiled": True} if s.get("sensitive") else {}))


async def toot_fetch(net: Net, query: str, limit: int) -> list[Item]:
    tag = "".join(re.findall(r"\w+", query))
    d = await net.json(f"https://{HOME}/api/v1/" + (f"timelines/tag/{quote(tag)}" if tag else "trends/statuses") + f"?limit={min(40, limit + 5)}", keep=60)
    found = [_toot(s, HOME) for s in d if not s.get("sensitive")]
    if not found: raise FeedError(f"Nobody has used the tag #{tag} lately. Try another word.")
    return found[:limit]


async def _toot_look(net: Net, host: str, id: str) -> Item:
    s = await net.json(f"https://{host}/api/v1/statuses/{id}", keep=60)
    talk = (await net.json(f"https://{host}/api/v1/statuses/{id}/context", keep=60)).get("descendants") or []
    return replace(_toot(s, host), replies=[(("" if r.get("in_reply_to_id") == s["id"] else "↳ ") + r["account"]["acct"], words) for r in talk[:40] if not r.get("sensitive") and (words := plain(r.get("content"), 800))])


async def toot_expand(net: Net, item: Item) -> Item: return await _toot_look(net, *item.id.split("/"))


async def toot_follow(net: Net, link: str) -> Item | None:
    m = re.fullmatch(r"https://([^/]+)/@[^/]+/(\d+).*", link)
    return await maybe(_toot_look(net, m[1], m[2])) if m else None


# ---- Tumblr -----------------------------------------------------------------
async def tumblr_fetch(net: Net, query: str, limit: int) -> list[Item]:
    m = re.fullmatch(r"(?:https://)?(?:(?:www\.)?tumblr\.com/)?@?([a-z\d][a-z\d-]*)(?:\.tumblr\.com)?/?", query.strip().lower())
    if not m: raise FeedError("Tumblr works one blog at a time. Give the name of a blog, such as nasa.")
    try: return (await rss.read(net, f"https://{m[1]}.tumblr.com/rss", "tumblr", keep=3600))[:limit]
    except FeedError as e:
        if e.status in (403, 404): raise FeedError(f"There is no blog called {m[1]} on Tumblr that the ship can read.") from None
        raise


SOURCES = [Source("bluesky", "Bluesky", "nothing for what is popular, or somebody's name there, such as bsky.app", sky_fetch, sky_expand, sky_follow, at("bsky.app"), starts=("uahirise.bsky.social", "xkcd.com")),
           Source("mastodon", "Mastodon", "nothing for what is popular, or a tag such as #lighthouse", toot_fetch, toot_expand, toot_follow, r"^[\w.-]+/@[^/]+/\d{12,}", starts=("#CatsOfMastodon", "#astrophotography", "#mushrooms", "#birds")),
           Source("tumblr", "Tumblr", "the name of a blog, such as nasa", tumblr_fetch, rss.expand, needs=True)]
