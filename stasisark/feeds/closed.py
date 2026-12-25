"""Reddit and Instagram do not let programs read them. The ship keeps to that and sends them nothing at all.

It says so kindly, and explains the way that works: the captain opens them and pastes what is
worth sharing. From a link alone we take only what the link itself says.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import unquote, urlsplit

from .item import Closed, Item, Source, at
from .words import tidy

REDDIT = "Reddit does not let programs read it, and the ship keeps to that. It still works together: the captain opens Reddit in an ordinary browser and pastes a link, some words or a picture here."
INSTAGRAM = "Instagram does not let programs read it, and the ship keeps to that. It still works together: the captain opens it in an ordinary browser and pastes a link, some words or a picture here."
ONLY = " This is only what the link itself says."


async def reddit(net: Any, link: str) -> Item:
    parts = [p for p in urlsplit(link).path.split("/") if p]
    sub = f"r/{parts[1]}" if len(parts) > 1 and parts[0] == "r" else ""
    post = "comments" in parts and parts[-1] != "comments"
    slug = unquote(parts[4]).replace("_", " ") if post and len(parts) > 4 else ""
    frame = {"frame": f"https://embed.reddit.com/{'/'.join(parts[:5])}/?embed=true&theme=dark"} if post and sub else {}
    return Item("reddit", parts[3] if post and len(parts) > 3 else link, tidy(slug, 200) or f"Something from {sub or 'Reddit'}", link, sub, extra=frame | {"note": REDDIT + ONLY, "only_link": True})


async def instagram(net: Any, link: str) -> Item:
    parts = [p for p in urlsplit(link).path.split("/") if p]
    kind = next((k for k in ("p", "reel", "tv") if k in parts[:-1]), "")
    code = parts[parts.index(kind) + 1] if kind else ""
    by = "@" + parts[0] if parts and parts[0] not in ("p", "reel", "tv", "explore", "stories") else ""
    title = {"p": "A picture on Instagram", "reel": "A reel on Instagram", "tv": "A film on Instagram"}.get(kind, f"{by} on Instagram" if by else "Something on Instagram")
    frame = {"frame": f"https://www.instagram.com/{kind}/{code}/embed/captioned/"} if re.fullmatch(r"[\w-]+", code) else {}
    return Item("instagram", code or link, title, link, by, extra=frame | {"note": INSTAGRAM + ONLY, "only_link": True})


def _says(sentence: str):
    async def fetch(net: Any, query: str, limit: int) -> list[Item]: raise Closed(sentence)
    return fetch


SOURCES = [Source("reddit", "Reddit", "a link the captain pastes", _says(REDDIT), None, reddit, at("reddit.com", "redd.it"), why_not=lambda: REDDIT),
           Source("instagram", "Instagram", "a link the captain pastes", _says(INSTAGRAM), None, instagram, at("instagram.com"), why_not=lambda: INSTAGRAM)]
