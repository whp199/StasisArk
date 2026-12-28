"""The ship's one way out to read. Everybody aboard shares it, so a page is fetched once for
all of them and no site is asked faster than is polite.

A link can point anywhere, also at this computer or the router behind it. So every address a
name stands for must be out on the open internet, and the connection goes to exactly the
address that was checked. The same again after each redirect. Only https, no cookies, no login.
"""

from __future__ import annotations

import asyncio
import contextvars
import ipaddress
import json
import re
import socket
import time
import xml.etree.ElementTree as ET
from collections import OrderedDict
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, replace
from email.utils import parsedate_to_datetime
from html import escape, unescape
from typing import Any, Awaitable, Callable, TypeVar
from urllib.parse import urljoin, urlsplit

import aiohttp

from .item import Closed, FeedError

T = TypeVar("T")

CLIENT = "feed-reader/0.1 (personal reading client)"        # true, and says nothing about whose it is; `feeds.client` in ark.toml changes it
GAP = 1.0                                                   # seconds between two requests to one site, unless it is listed here
GAPS = {"4cdn.org": 1.1,                                    # their rule: not more than one a second
        "arxiv.org": 3.1,                                   # their rule: one every three seconds, one at a time
        "yt-dlp": 3.0, "youtube.com": .5, "ytimg.com": .05, "wikipedia.org": .3, "clevelandart.org": .3, "algolia.com": .3, "bsky.app": .3}
MEMORY = 40 << 20                                           # bytes of other people's pages kept at hand
MOVED = (301, 302, 303, 307, 308)
PUBLIC_V6 = ipaddress.ip_network("2000::/3")                # Python calls ::127.0.0.1 and 64:ff9b::7f00:1 global; they are not
BY_CAPTAIN: contextvars.ContextVar[bool] = contextvars.ContextVar("ark_by_captain", default=False)


def relaxed(net: "Net") -> bool:
    """True for links pasted directly by the captain, or when `[feeds] filter = "relaxed"` is set in ark.toml."""
    return BY_CAPTAIN.get() or str(net.settings.get("filter") or "").lower() == "relaxed"


# ---- which links are fine to open --------------------------------------------
def address(link: str) -> str:
    """The link as we would open it, or a FeedError that says what is wrong with it."""
    link = link.strip()
    if link.lower().startswith("http://"): link = "https://" + link[7:]
    try: u = urlsplit(link); port = u.port
    except ValueError: raise FeedError("That does not look like a link.") from None
    host = (u.hostname or "").rstrip(".")
    if u.scheme.lower() != "https" or not host: raise FeedError("The ship opens web links, the kind that start with https://.")
    if u.username or u.password: raise FeedError("That link has a login in it, so the ship does not open it.")
    if port not in (None, 443): raise FeedError("That link goes to an unusual door (a port number). The ship only opens ordinary web pages.")
    if ":" in host or host.replace(".", "").isdigit(): raise FeedError("That link is a bare number, not the name of a site. The ship does not open those.")
    return link


def site_of(link: str) -> str:
    """'i.4cdn.org' and 'a.4cdn.org' are one site, so they share one queue."""
    return ".".join((urlsplit(link).hostname or "").split(".")[-2:])


def joined(base: str, link: str) -> str:
    """A link the way a page or a feed writes it, made whole. Empty if nobody can read it."""
    try: return urljoin(base, link)
    except ValueError: return ""


def spoken(link: str) -> str: return (urlsplit(link).hostname or "that site").removeprefix("www.")


def _home_networks() -> list[ipaddress.IPv6Network]:
    """With IPv6 every machine at home has a public address, so our own prefixes have to be known."""
    try:
        with open("/proc/net/if_inet6") as f: rows = [line.split() for line in f]
    except OSError: return []
    return [ipaddress.IPv6Network((int(r[0], 16), int(r[2], 16)), strict=False) for r in rows]


def outside(text: str) -> bool:
    """Is this address out on the open internet, and neither this machine nor its neighbours?"""
    ip = ipaddress.ip_address(text.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if not ip.is_global or ip.is_multicast: return False
    if ip.version == 6 and (ip not in PUBLIC_V6 or any(ip in n for n in _home_networks())): return False
    with socket.socket(socket.AF_INET6 if ip.version == 6 else socket.AF_INET, socket.SOCK_DGRAM) as s:
        try: s.bind((str(ip), 0))
        except OSError: return True                         # only an address of this very machine can be bound
    return False


class _Careful(aiohttp.ThreadedResolver):
    """aiohttp connects to exactly the addresses this returns, so this is the place to look at them."""

    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        found = await super().resolve(host, port, family)
        if not all(outside(a["host"]) for a in found): raise FeedError(f"{host} leads to a private address, inside a home network. The ship does not go there.")
        return found


# ---- manners -----------------------------------------------------------------
class Site:
    """One queue per site: one request at a time, a pause between, and a long pause when they ask for it."""

    def __init__(self, gap: float):
        self.gap, self.lock = gap, asyncio.Lock()
        self.next = self.shut = 0.0
        self.why = ""

    @asynccontextmanager
    async def turn(self):
        async with self.lock:
            if self.shut > time.monotonic(): raise FeedError(self.why, 429)
            await asyncio.sleep(max(0.0, self.next - time.monotonic()))
            try: yield
            finally: self.next = time.monotonic() + self.gap

    def rest(self, seconds: float, why: str) -> None: self.shut, self.why = time.monotonic() + seconds, why


@dataclass(slots=True)
class Reply:
    url: str                            # where it was in the end, after redirects
    type: str
    data: bytes
    charset: str = ""
    etag: str = ""
    modified: str = ""
    cut: bool = False                   # there was more of it than we wanted

    @property
    def text(self) -> str:
        said = re.search(rb"(?:<meta[^>]+charset=[\"']?|<\?xml[^>]+encoding=[\"'])([\w-]+)", self.data[:2048], re.I)
        for name in (self.charset, said[1].decode() if said else ""):
            with suppress(LookupError, UnicodeError):       # some sites name a charset that does not exist, or one that is not for pages
                if name: return self.data.decode(name, "replace")
        return self.data.decode("utf-8", "replace")


@dataclass(slots=True)
class _Kept:
    value: Any
    until: float
    size: int


class Net:
    def __init__(self, settings: dict[str, Any] | None = None):
        self.settings = settings or {}                      # the [feeds] part of ark.toml
        self.client = str(self.settings.get("client") or CLIENT)
        self._session: aiohttp.ClientSession | None = None
        self._sites: dict[str, Site] = {}
        self._kept: OrderedDict[str, _Kept] = OrderedDict()
        self._running: dict[str, asyncio.Task] = {}

    def site(self, name: str) -> Site:
        if name not in self._sites: self._sites[name] = Site(GAPS.get(name, GAP))
        return self._sites[name]

    async def once(self, key: str, keep: float, make: Callable[[Any], Awaitable[T]]) -> T:
        """Do a thing one time for everybody who asks while it is fresh. `make` gets the stale result, if there is one."""
        kept = self._kept.get(key)
        if kept and kept.until > time.monotonic():
            if isinstance(kept.value, FeedError): raise type(kept.value)(str(kept.value), kept.value.status)
            return kept.value
        if key not in self._running:
            old = kept.value if kept and not isinstance(kept.value, FeedError) else None
            task = self._running[key] = asyncio.create_task(make(old))
            task.add_done_callback(lambda t: self._keep(key, keep, t))
        return await asyncio.shield(self._running[key])     # one girl who walks away does not spoil it for the others

    def _keep(self, key: str, keep: float, task: asyncio.Task) -> None:
        self._running.pop(key, None)
        if task.cancelled(): return
        if e := task.exception():
            if not isinstance(e, FeedError): return
            value, keep = e, 20.0                           # five girls asking for a broken page get one answer, not five attempts
        else: value = task.result()
        if keep <= 0: return
        self._kept[key] = _Kept(value, time.monotonic() + keep, len(value.data) if isinstance(value, Reply) else 1000)
        self._kept.move_to_end(key)
        while len(self._kept) > 400 or sum(k.size for k in self._kept.values()) > MEMORY: self._kept.popitem(last=False)

    # ---- fetching ------------------------------------------------------------
    async def get(self, link: str, *, keep: float = 300, limit: int = 8 << 20, seconds: float = 15, cut: bool = False, accept: str = "*/*") -> Reply:
        """Read one address, politely. Raises FeedError with a plain sentence when it does not work out."""
        link = address(link)
        asked = f"{link} {accept} {limit}{' or less' if cut else ''}"       # who wants a whole film must not get the first piece that somebody else was happy with
        return await self.once(asked, keep, lambda old: self._fetch(link, limit, seconds, cut, accept, old))

    async def json(self, link: str, **how) -> Any:
        r = await self.get(link, **how)
        try: return json.loads(r.data)
        except (ValueError, RecursionError): raise FeedError(f"{spoken(link)} sent something the ship could not read. Try again later.") from None

    async def xml(self, link: str, **how) -> ET.Element: return xml_of(await self.get(link, **how))

    async def _fetch(self, link: str, limit: int, seconds: float, cut: bool, accept: str, old: Reply | None) -> Reply:
        first = link
        try:
            async with asyncio.timeout(seconds):
                for _ in range(6):
                    async with self.site(site_of(link)).turn():
                        async with self._open().get(link, allow_redirects=False, headers=self._asking(accept, old if link == first else None)) as r:
                            if r.status in MOVED and (to := r.headers.get("Location")):
                                link = address(joined(link, to))
                                continue
                            if r.status == 304 and old: return replace(old)
                            if r.status != 200: raise self._refused(link, r)
                            data, more = await _read(r, limit, cut)
                            return Reply(link, r.content_type.lower(), data, r.charset or "", r.headers.get("ETag", ""), r.headers.get("Last-Modified", ""), more)
                raise FeedError(f"{spoken(first)} sends the ship round in circles. That link does not lead anywhere.")
        except TimeoutError: raise FeedError(f"{spoken(link)} took too long to answer. Try again in a few minutes.") from None
        except aiohttp.ClientConnectorDNSError: raise FeedError(f"There is no site called {spoken(link)}, or the ship is offline.") from None
        except aiohttp.ClientSSLError: raise FeedError(f"{spoken(link)} could not prove that it is really {spoken(link)}, so the ship did not read it.") from None
        except (aiohttp.ClientError, OSError): raise FeedError(f"{spoken(link)} cannot be reached right now. Try again in a few minutes.") from None

    def _open(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(connector=aiohttp.TCPConnector(resolver=_Careful(), use_dns_cache=False, limit_per_host=2), cookie_jar=aiohttp.DummyCookieJar(),
                                                  headers={"User-Agent": self.client, "Accept-Language": "en;q=0.9, *;q=0.5", "Accept-Encoding": "gzip, deflate"})
        return self._session

    @staticmethod
    def _asking(accept: str, old: Reply | None) -> dict[str, str]:
        h = {"Accept": accept}
        if old and old.etag: h["If-None-Match"] = old.etag
        elif old and old.modified: h["If-Modified-Since"] = old.modified
        return h

    def _refused(self, link: str, r: aiohttp.ClientResponse) -> FeedError:
        name = spoken(link)
        if r.status in (429, 503) and (r.status == 429 or "Retry-After" in r.headers):
            wait = _wait(r.headers.get("Retry-After", ""))
            self.site(site_of(link)).rest(wait, why := f"{name} is asking us to slow down. Try again in {'a minute' if wait <= 90 else f'about {wait / 60:.0f} minutes'}.")
            return FeedError(why, r.status)
        if r.status in (401, 403, 451): return Closed(f"{name} does not let the ship read that. The captain can open it in an ordinary browser and paste what is worth sharing.", r.status)
        if r.status in (404, 410): return FeedError(f"That page is not there any more ({name}).", r.status)
        if r.status >= 500: return FeedError(f"{name} is having trouble right now. Try again later.", r.status)
        return FeedError(f"{name} would not answer that (code {r.status}).", r.status)

    async def close(self) -> None:
        for task in list(self._running.values()): task.cancel()
        await asyncio.gather(*self._running.values(), return_exceptions=True)
        if self._session: await self._session.close()


async def _read(r: aiohttp.ClientResponse, limit: int, cut: bool) -> tuple[bytes, bool]:
    data = bytearray()
    async for piece in r.content.iter_chunked(1 << 16):     # already unpacked, so a small file that grows is caught here too
        data += piece
        if len(data) > limit:
            if cut: return bytes(data[:limit]), True
            raise FeedError(f"That is too big for the ship to read (more than {limit >> 20 or 1} MB).")
    return bytes(data), False


def _wait(header: str) -> float:
    """Retry-After is a number of seconds or a date. Between half a minute and an hour, whatever it says."""
    try: seconds = float(header)
    except ValueError:
        try: seconds = parsedate_to_datetime(header).timestamp() - time.time()
        except (ValueError, TypeError): seconds = 60.0
    return min(3600.0, max(30.0, seconds))


def xml_of(r: Reply) -> ET.Element:
    """Many feeds are not quite XML: they say &nbsp;, or write a lonely &. Mend that once, then give up.

    Two things no honest feed does are refused: abbreviations of its own, which can unfold to gigabytes, and boxes inside boxes without end."""
    broken = FeedError(f"{spoken(r.url)} sent a feed that is broken. Try again later.")
    if b"<!ENTITY" in r.data.replace(b"\0", b""): raise broken
    try: root = ET.fromstring(r.data)
    except ET.ParseError:
        text = re.sub(r"^\s*<\?xml[^>]*\?>", "", r.text).strip()
        try: root = ET.fromstring(re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[\da-fA-F]+);)\w*;?", lambda m: escape(unescape(m[0]), quote=False), text))
        except ET.ParseError: raise broken from None
    level = [root]
    for _ in range(100): level = [c for e in level for c in e]
    if level: raise broken
    return root
