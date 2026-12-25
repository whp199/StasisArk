"""Things worth knowing or looking at: Wikipedia, arXiv, NASA's picture of the day, a museum's drawers."""

from __future__ import annotations

import random
import re
import time
from dataclasses import replace
from typing import Any
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit

from . import rss
from .item import FeedError, Item, Source, at
from .net import Net
from .page import follow as read_link
from .words import plain, tidy, together, when


# ---- Wikipedia --------------------------------------------------------------
def _article(s: dict[str, Any], lang: str = "en") -> Item:
    """From the summary Wikipedia gives of a page."""
    title = s["titles"]["normalized"]
    return Item("wikipedia", f"{lang}:{title}", title, s["content_urls"]["desktop"]["page"], "Wikipedia", tidy(s.get("extract"), 3000), (s.get("thumbnail") or {}).get("source", ""), when=when(s.get("timestamp")),
                extra={"about": tidy(s.get("description"), 200)} if s.get("description") else {})


async def wiki_fetch(net: Net, query: str, limit: int) -> list[Item]:
    if query.lower() in ("", "random"): return [_article(await net.json("https://en.wikipedia.org/api/rest_v1/page/random/summary", keep=0))]
    if query.lower() in ("today", "on this day"):
        day = (await net.json(f"https://en.wikipedia.org/api/rest_v1/feed/onthisday/selected/{time.strftime('%m/%d')}", keep=6 * 3600)).get("selected") or []
        found = [replace(_article(e["pages"][0]), title=f"{e['year']}: {tidy(e['text'], 300)}") for e in day if e.get("pages")]
        return random.sample(found, min(limit, len(found)))
    d = await net.json("https://en.wikipedia.org/w/rest.php/v1/search/page?" + urlencode({"q": query, "limit": min(limit, 20)}), keep=3600)
    found = [Item("wikipedia", f"en:{p['title']}", p["title"], f"https://en.wikipedia.org/wiki/{quote(p['key'])}", "Wikipedia", together(tidy(p.get("description"), 200), plain(p.get("excerpt"), 400)),
                  urljoin("https:", (p.get("thumbnail") or {}).get("url") or "")) for p in d.get("pages") or []]
    if not found: raise FeedError(f"Wikipedia has no page about “{query}”. Try fewer words.")
    return found


async def _wiki_look(net: Net, lang: str, title: str) -> Item:
    try: item = _article(await net.json(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'), safe='')}", keep=86400), lang)
    except FeedError as e:
        if e.status == 404: raise FeedError(f"Wikipedia has no page called “{title}”.") from None
        raise
    d = await net.json(f"https://{lang}.wikipedia.org/w/api.php?" + urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "plain", "titles": item.title, "redirects": 1, "format": "json", "formatversion": 2}), keep=86400)
    page = ((d.get("query") or {}).get("pages") or [{}])[0]
    return replace(item, text=tidy(page.get("extract"), 40_000, lines=True) or item.text)


async def wiki_expand(net: Net, item: Item) -> Item: return replace(await _wiki_look(net, *item.id.split(":", 1)), title=item.title)


async def wiki_follow(net: Net, link: str) -> Item | None:
    m = re.fullmatch(r"https://([\w-]+)(?:\.m)?\.wikipedia\.org/wiki/([^?#]+).*", link)
    return await _wiki_look(net, m[1], unquote(m[2]).replace("_", " ")) if m and m[1] != "www" else None


# ---- arXiv ------------------------------------------------------------------
SHELVES = ("astro-ph.EP", "q-bio.PE", "physics.pop-ph", "math.HO", "physics.ao-ph", "cs.SD")     # planets, creatures, curious physics, old mathematics, weather, sound


async def _papers(net: Net, **ask: Any) -> list[Item]:
    found = rss.entries(await net.xml("https://export.arxiv.org/api/query?" + urlencode(ask), keep=6 * 3600, seconds=30), "arxiv", "https://arxiv.org/")
    return [replace(p, id=p.url.rsplit("/abs/", 1)[-1], url=p.url.replace("http://", "https://"), extra={"note": "This is the short version its authors wrote."}) for p in found if "/abs/" in p.url]


async def papers_fetch(net: Net, query: str, limit: int) -> list[Item]:
    shelf = query if re.fullmatch(r"[a-z-]+\.[A-Z][A-Za-z-]+|(?:hep|cond|nucl|quant|gr)-\w+", query) else "" if query else random.choice(SHELVES)
    if shelf: found = await _papers(net, search_query=f"cat:{shelf}", sortBy="submittedDate", sortOrder="descending", max_results=limit)
    else: found = await _papers(net, search_query=" AND ".join(f"all:{w}" for w in re.findall(r"[\w-]+", query)), max_results=limit)
    if not found: raise FeedError(f"arXiv has nothing about “{query}”. Try other words, or a shelf such as astro-ph.EP.")
    return found


async def papers_expand(net: Net, item: Item) -> Item:
    try: page = await read_link(net, f"https://arxiv.org/html/{item.id}")
    except FeedError: page = None
    if not page or len(page.text) < 2 * len(item.text): return replace(item, extra=item.extra | {"note": "Only the short version can be read here. The whole paper is a PDF, for a browser."})
    return replace(item, text=page.text, extra={"note": "This is the paper itself. Formulas and figures do not survive as text."})


async def papers_follow(net: Net, link: str) -> Item | None:
    m = re.match(r"/(?:abs|pdf|html)/((?:[a-z-]+(?:\.[A-Z]{2})?/)?\d[\d.]+\d(?:v\d+)?)", urlsplit(link).path)
    return next(iter(await _papers(net, id_list=m[1])), None) if m else None


# ---- NASA's picture of the day ------------------------------------------------
async def sky_picture(net: Net, query: str, limit: int) -> list[Item]:
    ns = "{https://science.nasa.gov/apod/}"
    out = []
    for e in (await net.xml("https://science.nasa.gov/feed/apod-basic/", keep=3 * 3600)).iter("item"):
        say = lambda name: e.findtext(ns + name) or ""
        words = re.sub(r"^\s*Explanation:\s*|\s*Tomorrow's picture:.*$", "", plain(say("explanation"), 4000), flags=re.S)
        small = re.sub(r"/content/dam/(.+)$", r"/dynamicimage/assets/\1?w=960&h=960&fit=clip", say("hdurl")) if "/content/dam/" in say("hdurl") else say("hdurl")
        out.append(Item("nasa", (e.findtext("link") or "").rstrip("/").rsplit("/", 1)[-1], tidy(e.findtext("title"), 200), e.findtext("link") or "", plain(say("credit"), 150), words, small, when=when(e.findtext("pubDate")),
                        extra={"alt": alt} if (alt := tidy(say("primary_image_alt") or say("alt"), 1000)) else {}))
    wanted = query.lower().split()
    found = [i for i in out if all(w in f"{i.title} {i.text}".lower() for w in wanted)] if wanted and wanted != ["today"] else out
    if not found: raise FeedError(f"None of the last {len(out)} pictures of the day is about “{query}”.")
    return found[:limit]


# ---- a museum ----------------------------------------------------------------
MUSEUM = "https://openaccess-api.clevelandart.org/api/artworks/?"


async def museum_fetch(net: Net, query: str, limit: int) -> list[Item]:
    """The Cleveland Museum of Art gives away pictures and notes of some 40,000 things. Without words: a random drawer."""
    ask = {"has_image": 1, "cc0": 1, "limit": limit} | ({"q": query} if query else {"skip": random.randint(0, 40_000)})
    d = await net.json(MUSEUM + urlencode(ask), keep=3600 if query else 0, seconds=25)
    found = [_thing(x) for x in d.get("data") or [] if (x.get("images") or {}).get("web")]
    if not found: raise FeedError(f"The museum has nothing under “{query}”. Try one plain word, such as turtle or lantern.")
    return found


def _thing(x: dict[str, Any]) -> Item:
    about = "\n\n".join(t for t in (plain(x.get("description"), 3000), plain(x.get("did_you_know"), 600), tidy(x.get("tombstone"), 500)) if t)
    by = "; ".join(tidy(c.get("description"), 100) for c in (x.get("creators") or [])[:2]) or tidy("; ".join(x.get("culture") or []), 100)
    return Item("museum", str(x["id"]), together(tidy(x.get("title"), 200), tidy(x.get("creation_date"), 60)), x.get("url") or "", by, about, x["images"]["web"]["url"], extra={"museum": "The Cleveland Museum of Art", "kind": tidy(x.get("type"), 60)})


SOURCES = [Source("wikipedia", "Wikipedia", "words to look for, “today” for this day in history, or nothing for a random page", wiki_fetch, wiki_expand, wiki_follow, at("wikipedia.org"), starts=("today",)),
           Source("arxiv", "arXiv", "words, a shelf such as astro-ph.EP, or nothing for something new", papers_fetch, papers_expand, papers_follow, at("arxiv.org"), starts=("",)),
           Source("nasa", "NASA picture of the day", "nothing for the newest ones, or a word such as moon", sky_picture, starts=("",)),
           Source("museum", "A museum", "a word such as turtle, or nothing for a random drawer", museum_fetch, starts=("",))]
