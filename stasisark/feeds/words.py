"""From what sites send to words a person would read."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any

from ..bus import whole

# Characters nobody can see, or that turn the direction of a line: a known way to hide words from a reader.
# U+200C, U+200D and U+FE0F stay, because Persian, the Indian scripts and emoji need them.
INVISIBLE = dict.fromkeys([0x00AD, 0x200B, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2060, 0x2070), *range(0xFE00, 0xFE0F), 0xFEFF, *range(0xE0000, 0xE01F0)])


def tidy(text: Any, limit: int = 2000, lines: bool = False) -> str:
    """Clean text of a sensible length. `lines` keeps the line breaks."""
    s = "".join(c for c in whole(str(text or "")).translate(INVISIBLE) if c in "\n\t" or (ord(c) >= 32 and not 127 <= ord(c) < 160))
    if lines: s = re.sub(r"\n{3,}", "\n\n", "\n".join(re.sub(r"\s+", " ", line).strip() for line in s.split("\n")))
    else: s = re.sub(r"\s+", " ", s)
    s = s.strip()
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def when(stamp: Any) -> float | None:
    """Any date a site may send, as seconds since 1970."""
    if isinstance(stamp, (int, float)): return float(stamp)
    for read in (datetime.fromisoformat, parsedate_to_datetime):
        try: d = read(str(stamp or "").strip())
        except (ValueError, TypeError, IndexError): continue
        return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
    return None


def clock(seconds: float) -> str:
    """83 is 1:23, the way a player shows it."""
    m, s = divmod(int(max(0, seconds)), 60)
    return f"{m // 60}:{m % 60:02}:{s:02}" if m >= 60 else f"{m}:{s:02}"


def count(n: Any, one: str, many: str = "") -> str:
    """'1 reply', '1,204 replies', and nothing at all when the number is not known."""
    return "" if n is None else f"{int(n):,} {one if int(n) == 1 else many or one + 's'}"


def together(*parts: str) -> str: return ", ".join(p for p in parts if p)


LINK = re.compile(r"(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\([^()]*(?:\([^()]*\)[^()]*)*\)")      # never looks past the next bracket, so it stays quick whatever is thrown at it


def unmarked(text: Any, limit: int = 6000) -> str:
    """Markdown without its links, which are noise to read; the rest of it reads well as it is."""
    s = str(text or "")
    for _ in range(2): s = LINK.sub(lambda m: m[2] if not m[1] else f"[picture: {m[2]}]" if m[2] else "[picture]", s)     # twice, because a picture can be a link too
    return tidy(s, limit, lines=True)


# ---- web pages --------------------------------------------------------------
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BLOCK = {"p", "div", "section", "article", "main", "header", "li", "ul", "ol", "dl", "dt", "dd", "tr", "table", "blockquote", "pre", "figure", "figcaption", "h1", "h2", "h3", "h4", "h5", "h6"}
UNSEEN = {"script", "style", "template", "noscript", "svg", "math", "iframe", "object", "canvas", "audio", "video", "nav", "footer", "aside", "dialog", "button", "select", "textarea"}
CLOSES_ITSELF = {"p", "li", "td", "th", "tr", "dt", "dd", "option"}      # a second <p> ends the first one, with or without </p>
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])", re.I)


@dataclass(slots=True)
class Page:
    title: str = ""
    about: str = ""                     # its own one-line description
    text: str = ""
    by: str = ""
    site: str = ""
    image: str = ""
    when: float | None = None
    rss: str = ""                       # where its newest entries can be read, if it says so


class _Reader(HTMLParser):
    """Walks a page and keeps what can be seen. The stack knows what hides what, which no pattern can.

    Every step costs the same however deep the page goes, because a page can be written to keep us busy."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title = self.rss = ""
        self.seen: list[str] = []
        self.main: list[str] = []                               # the same, but only from inside <article> or <main>
        self.stack: list[tuple[str, bool, bool, bool]] = []     # tag, is it hidden, is it in the main part, do its spaces count
        self.open: Counter[str] = Counter()

    def _here(self) -> tuple[bool, bool, bool]: return self.stack[-1][1:] if self.stack else (False, False, False)

    def _leave(self) -> str:
        tag = self.stack.pop()[0]
        self.open[tag] -= 1
        return tag

    def _add(self, text: str) -> None:
        hidden, main, _ = self._here()
        if hidden: return
        self.seen.append(text)
        if main: self.main.append(text)

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in reversed(attrs)}
        if tag == "meta" and (name := (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()): self.meta.setdefault(name, a.get("content", ""))
        if tag == "link" and "alternate" in a.get("rel", "").lower() and re.search(r"rss|atom", a.get("type", "")): self.rss = self.rss or a.get("href", "").strip()
        if tag in ("br", "hr"): self._add("\n")
        if tag == "img" and len(about := a.get("title") or a.get("alt") or "") > 3: self._add(f" [picture: {about}] ")     # for those who cannot see it
        if tag in VOID: return
        if tag in CLOSES_ITSELF and self.stack and self.stack[-1][0] == tag: self._leave()
        hidden, main, pre = self._here()
        hidden = hidden or tag in UNSEEN or (tag == "header" and not main) or "hidden" in a or a.get("aria-hidden") == "true" or bool(HIDDEN.search(a.get("style", "")))
        self.stack.append((tag, hidden, main or tag in ("article", "main") or a.get("role") == "main", pre or tag == "pre"))
        self.open[tag] += 1
        if tag in BLOCK: self._add("\n- " if tag == "li" else "\n")
        elif tag in ("td", "th"): self._add(" ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID: self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.open[tag]: return
        if tag in BLOCK: self._add("\n")
        while self._leave() != tag: pass

    def handle_data(self, data):
        hidden, _, pre = self._here()
        if self.stack and self.stack[-1][0] == "title":
            if not hidden: self.title += data                   # an svg has titles too, but it is hidden
        else: self._add(data if pre else re.sub(r"\s+", " ", data))


def _walk(html: Any) -> _Reader:
    r = _Reader(); r.feed(str(html or "")); r.close()
    return r


def plain(html: Any, limit: int = 40_000) -> str:
    """A piece of HTML as text. More than 200,000 letters of it are not looked at."""
    return tidy("".join(_walk(str(html or "")[:200_000]).seen), limit, lines=True)


def read_page(html: str, limit: int = 40_000) -> Page:
    """What a whole page says: its title, who wrote it, and the part worth reading."""
    r = _walk(html)
    first = lambda *names: next((r.meta[n] for n in names if r.meta.get(n)), "")
    main, everything = (tidy("".join(x), limit, lines=True) for x in (r.main, r.seen))
    return Page(title=tidy(first("og:title", "twitter:title") or r.title, 300), about=tidy(first("og:description", "description", "twitter:description"), 600),
                text=main if len(main) >= 300 else everything, by=tidy(first("author", "article:author", "twitter:creator"), 120), site=tidy(first("og:site_name", "application-name"), 80),
                image=first("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src").strip(), when=when(first("article:published_time", "date", "datepublished")), rss=r.rss)
