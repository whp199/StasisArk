"""The ship's library: everything aboard that is read from outside comes through here.

Reading only. One queue per site, one cache for everybody, and an honest name at the door. Words that
come from outside are kept in the fields of an Item; whoever shows them to a mind says whose they are.
"""

from __future__ import annotations

import hashlib
import logging
import random
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..harness.base import Image
from . import archive, chan, closed, page, radio, rss, social, talk, wonders, youtube
from .item import ODD, Closed, FeedError, Item, Source
from .net import BY_CAPTAIN, Net, address
from .pictures import Pictures, look, served
from .words import tidy

__all__ = ["Closed", "FeedError", "Feeds", "Item"]
log = logging.getLogger("ark.feeds")

SOURCES: dict[str, Source] = {s.id: s for s in (youtube.SOURCE, archive.SOURCE, *wonders.SOURCES, *talk.SOURCES, *social.SOURCES, chan.SOURCE, rss.SOURCE, radio.SOURCE, *closed.SOURCES)}


def _link_in(words: str) -> str:
    """The first link in what somebody pasted, without the full stop or bracket that came after it."""
    if m := re.search(r"https?://[^\s<>\"“”]+", words, re.I):
        link = m[0].rstrip(".,;:!?'")
        return link[:-1] if link.endswith(")") and link.count(")") > link.count("(") else link
    return f"https://{words}" if re.fullmatch(r"(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?", words, re.I) else ""


@contextmanager
def _plainly(s: Source):
    """Sites change what they send, sometimes overnight. Then the log gets the details, and whoever asked gets a sentence."""
    try: yield
    except ODD:
        log.exception("%s sent something in another shape", s.id)
        raise FeedError(f"{s.name} sent something the ship does not understand. It may have changed lately. Try another place.") from None


class Feeds:
    def __init__(self, ark):
        self.net = Net(ark.config.get("feeds"))
        self.pictures = Pictures(self.net, ark.paths.cache / "pictures")
        self._trouble: dict[str, tuple[float, str]] = {}

    def sources(self) -> list[dict[str, Any]]:
        """Where one can look, what to ask for there, and whether it works today. `browse` and `start`: a nice place to begin for somebody without a plan."""
        out = []
        for s in SOURCES.values():
            since, sentence = self._trouble.get(s.id, (0.0, ""))
            why = s.why_not() or (sentence if time.monotonic() - since < 600 else "")
            out.append({"id": s.id, "name": s.name, "query": s.query, "needs": s.needs, "browse": bool(s.starts), "start": random.choice(s.starts or ("",)), "ok": not why, "why": why})
        return out

    async def fetch(self, source: str, query: str = "", limit: int = 12) -> list[Item]:
        """What is there now. Raises FeedError with a sentence when there is nothing to show."""
        s, query = self._source(source), " ".join(query.split())[:300]
        if why := s.why_not(): raise Closed(why)
        if s.needs and not query: raise FeedError(f"{s.name} needs to know what to look for: {s.query}.")
        if s.id not in ("rss", "youtube", "tumblr") and re.match(r"https?://", query): return [await self.resolve(query)]
        try:
            with _plainly(s): found = await s.fetch(self.net, query, max(1, min(40, limit)))
        except FeedError as e:                              # remember who is having a bad day, so that `sources` can say so
            if e.status in (401, 403, 429, 451) or e.status >= 500: self._trouble[s.id] = (time.monotonic(), str(e))
            raise
        self._trouble.pop(s.id, None)
        return found

    async def expand(self, item: Item) -> Item:
        """The same thing with its whole text and what people said about it."""
        if not (s := SOURCES.get(item.source)) or not s.expand: return item
        with _plainly(s): return await s.expand(self.net, item)

    async def resolve(self, url: str, *, by_captain: bool = False) -> Item:
        """Whatever was pasted: a link, a picture, or only words. `by_captain`: pasted directly by the captain, bypassing strict feed filters."""
        given = url.strip()
        if given.startswith("data:"):
            return Item("pasted", hashlib.sha256(given.encode()).hexdigest()[:16], "A picture", image=served(await self.pictures.get(given)), extra={"note": "Pasted here. The ship knows nothing about it but what it shows."})
        link = _link_in(given)
        if not link or len(given) - len(link) > 200:
            if not given: raise FeedError("There is nothing there. Paste a link, some words or a picture.")
            return Item("pasted", hashlib.sha256(given.encode()).hexdigest()[:16], tidy(given.split("\n")[0], 90), link, text=tidy(given, 20_000, lines=True), extra={"note": "Pasted here. The ship did not look anything up."})
        link = address(link); u = urlsplit(link)
        tok = BY_CAPTAIN.set(True) if by_captain else None
        try:
            for s in SOURCES.values():
                if s.follow and s.links and re.match(s.links, f"{(u.hostname or '').lower()}{u.path or '/'}"):
                    try:
                        with _plainly(s): item = await s.follow(self.net, link)
                    except Closed as e: return page.only_the_link(link, str(e))
                    if item: return item
            return await page.follow(self.net, link)
        finally:
            if tok is not None: BY_CAPTAIN.reset(tok)

    async def cached(self, url: str) -> Path:
        """The ship's own small copy of a picture. The page asks for it as /cache/pictures/<name>."""
        return await self.pictures.get(url)

    async def picture(self, url: str) -> Image:
        """The same copy, for a mind to look at."""
        data = (await self.cached(url)).read_bytes()
        return Image(data, (look(data) or ("image/jpeg",))[0])

    async def close(self) -> None: await self.net.close()

    def _source(self, id: str) -> Source:
        if s := SOURCES.get(id.strip().lower()): return s
        raise FeedError(f"There is no source called {id}. There are: {', '.join(SOURCES)}.")
