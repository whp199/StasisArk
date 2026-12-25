"""Any address that offers its newest entries as RSS or Atom: blogs, news, comics, podcasts, Tumblr."""

from __future__ import annotations

import asyncio
import re
import xml.etree.ElementTree as ET
from dataclasses import replace
from itertools import islice

from .item import FeedError, Item, Source
from .net import Net, Reply, joined, spoken, xml_of
from .page import follow as read_link
from .words import plain, read_page, tidy, when

ACCEPT = "application/rss+xml,application/atom+xml,application/xml;q=0.9,text/xml;q=0.9,*/*;q=0.5"
MOST = 50                               # entries worth reading from one feed; nobody asks for more than forty


def _name(e: ET.Element) -> str: return e.tag.rsplit("}", 1)[-1]


def _first(e: ET.Element, *names: str) -> str:
    """The first of these that says something, whatever namespace it is in."""
    for name in names:
        for c in e:
            if _name(c) == name and (text := "".join(c.itertext()).strip()): return text
    return ""


def _link(e: ET.Element) -> str:
    links = [c for c in e if _name(c) == "link"]
    best = next((c for c in links if c.get("href") and c.get("rel", "alternate") == "alternate"), None)
    return (best.get("href") if best is not None else next((c.text for c in links if c.text), "") or _first(e, "id", "guid")).strip()


def _media(e: ET.Element, kind: str) -> str:
    """The address of a picture or sound that comes with an entry."""
    for c in e.iter():
        name, link = _name(c), c.get("url") or c.get("href") or ""
        if not link.startswith("https://"): continue
        if name == "thumbnail" and kind == "image": return link
        if (name in ("content", "enclosure") or c.get("rel") == "enclosure") and (c.get("type", "").startswith(kind) or c.get("medium") == kind): return link
    return ""


def entries(root: ET.Element, source: str, base: str) -> list[Item]:
    """Both kinds of feed as Items, newest first, the way they come."""
    out = []
    for e in islice((e for e in root.iter() if _name(e) in ("item", "entry")), MOST):
        html = _first(e, "encoded", "content", "description", "summary") or next((_first(c, "description") for c in e if _name(c) == "group"), "")
        link = joined(base, _link(e))
        authors = list(dict.fromkeys(filter(None, (tidy(_first(c, "name") or c.text, 100) for c in e if _name(c) in ("author", "creator")))))
        shown = re.search(r"<img[^<>]+src=[\"'](https://[^\"'<>]+)", html)
        title = plain(_first(e, "title"), 200)
        text = plain(html, 6000)
        out.append(Item(source, link, title or tidy(text, 80) or "(no title)", link, " and ".join(authors) if len(authors) < 3 else f"{authors[0]} and others", text, _media(e, "image") or (shown[1].replace("&amp;", "&") if shown else ""),
                        when=when(_first(e, "pubDate", "published", "updated", "date")), extra={"sound": s} if (s := _media(e, "audio")) else {}))
    return out


async def read(net: Net, link: str, source: str = "rss", keep: float = 900) -> list[Item]:
    r = await net.get(link, keep=keep, accept=ACCEPT)
    if "html" in r.type or re.match(rb"\s*<!doctype html|\s*<html", r.data[:200], re.I):
        if not (named := (await asyncio.to_thread(read_page, r.text[:400_000])).rss): raise FeedError(f"{spoken(link)} is a page, not a feed, and it does not say where its feed is.")
        r = await net.get(joined(r.url, named), keep=keep, accept=ACCEPT)
    return await asyncio.to_thread(_sorted, r, source, link)     # a feed can come from anybody, so taking it apart must not hold up the ship


def _sorted(r: Reply, source: str, link: str) -> list[Item]:
    root = xml_of(r)
    found = entries(root, source, r.url)
    if not found: raise FeedError(f"There is nothing in the feed of {spoken(link)} right now.")
    site = next((plain(_first(c, "title"), 80) for c in root.iter() if _name(c) in ("channel", "feed")), "") or spoken(link)
    for i in found: i.by = i.by or site; i.extra["site"] = site
    return found


async def fetch(net: Net, query: str, limit: int) -> list[Item]:
    return (await read(net, query if "://" in query else f"https://{query}"))[:limit]


async def expand(net: Net, item: Item) -> Item:
    """Many feeds only carry the first lines; then the page itself is read."""
    if len(item.text) >= 800 or not item.url: return item
    page = await read_link(net, item.url)
    return replace(item, text=page.text, image=item.image or page.image) if len(page.text) > len(item.text) else item


SOURCE = Source("rss", "Any RSS or Atom feed", "the address of a feed, or of a blog that has one", fetch, expand, needs=True)
