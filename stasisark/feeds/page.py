"""Any other page: its title, what it says about itself, and the words worth reading."""

from __future__ import annotations

import asyncio
import json
import re
from urllib.parse import unquote, urlsplit

from .item import Closed, FeedError, Item
from .net import Net, address, joined, spoken
from .words import plain, read_page, tidy

ACCEPT = "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5"


def title_from(link: str, file: bool = False) -> str:
    """What the link itself gives away: /my-cat-opens-doors/ is 'my cat opens doors'. A file has a name even if it is a single word."""
    u = urlsplit(link)
    parts = [re.sub(r"\.\w{2,5}$", "", unquote(p)) for p in u.path.split("/") if p]
    named = next((p for p in reversed(parts[-1:] if file else parts) if re.search(r"[^\W\d_]{3}", p) and (file or re.search(r"[-_+ ]", p))), "")
    return tidy(re.sub(r"[-_+]+", " ", named), 200) or f"A link to {spoken(link)}"


def only_the_link(link: str, note: str) -> Item:
    """Honest about knowing nothing but what the captain pasted."""
    return Item("page", link, title_from(link), link, extra={"note": note, "only_link": True})


async def follow(net: Net, link: str) -> Item:
    link = address(link)
    try: r = await net.get(link, keep=1800, limit=3 << 20, cut=True, accept=ACCEPT)
    except Closed as e: return only_the_link(link, str(e))
    kind = r.type.split("/")[0]; name = title_from(r.url, file=kind in ("image", "video", "audio") or r.type == "application/pdf")
    if "html" in r.type or (r.type in ("application/octet-stream", "") and b"<html" in r.data[:2000].lower()):
        p = await asyncio.to_thread(read_page, r.text)
        note = "" if len(p.text) >= 200 else "There is hardly any text on this page for the ship to read. It may need a real browser."
        return Item("page", r.url, p.title if len(p.title) > 3 else name, r.url, p.by or p.site, "\n\n".join(t for t in (p.about if p.about[:60] not in p.text else "", p.text) if t), _picture(r.url, p.image), when=p.when,
                    extra={k: v for k, v in {"site": p.site or spoken(r.url), "rss": joined(r.url, p.rss) if p.rss else "", "note": note}.items() if v})
    if kind == "image": return Item("page", r.url, name, r.url, image=r.url)
    if kind == "video": return Item("page", r.url, name, r.url, video=r.url)
    if kind == "audio": return Item("page", r.url, name, r.url, extra={"sound": r.url, "note": "This is a sound. The captain can play it; the ship only knows its name."})
    if r.type == "application/pdf": return Item("page", r.url, name, r.url, extra={"note": "This is a PDF. The ship does not read those by itself, but it opens in a browser."})
    if "rss" in r.type or "atom" in r.type or "xml" in r.type: return Item("page", r.url, name, r.url, text=plain(r.text, 6000), extra={"rss": r.url, "note": "This is a feed. Ask the rss source for it to see its newest entries."})
    if kind == "text" or "json" in r.type: return Item("page", r.url, name, r.url, text=tidy((_readable(r.text) if "json" in r.type else r.text)[:400_000], 40_000, lines=True))
    raise FeedError(f"{spoken(r.url)} sent a file ({r.type or 'of no known kind'}), not something to read.")


def _picture(base: str, link: str) -> str:
    try: return address(joined(base, link)) if link else ""
    except FeedError: return ""


def _readable(text: str) -> str:
    try: return json.dumps(json.loads(text), indent=0, ensure_ascii=False)
    except (ValueError, RecursionError): return text
