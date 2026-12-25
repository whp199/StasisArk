"""The one shape everything outside is turned into, whatever site it came from."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from ..tools import Oops


class FeedError(Oops):
    """Something outside could not be read. The message is a plain sentence that says what to do next."""

    def __init__(self, sentence: str, status: int = 0):
        super().__init__(sentence)
        self.status = status            # what the site answered, for our own use


class Closed(FeedError):
    """The site does not want programs to read it. We do not look for a way round; the captain can paste what is there."""


@dataclass(slots=True)
class Item:
    source: str                         # which site family: "youtube", "4chan", "page", "pasted", ...
    id: str                             # its name there
    title: str
    url: str = ""
    by: str = ""
    text: str = ""
    image: str = ""                     # an https address, or "/cache/pictures/<file>" for a copy the ship keeps; Feeds.cached() takes both
    video: str = ""                     # a media file a <video> tag can play
    when: float | None = None
    score: str = ""                     # in words: "312 points, 84 comments"
    replies: list[tuple[str, str]] = field(default_factory=list)    # (who, what they said)
    extra: dict[str, Any] = field(default_factory=dict)             # what only some have: "note" says what is missing here, "veiled" blurs the picture; the whole list is in docs/CONTRACTS.md


ODD = (LookupError, TypeError, ValueError, AttributeError)      # what it looks like when a site sends another shape than it used to


async def maybe(look: Awaitable[Item]) -> Item | None:
    """For servers we only know by the look of their links. None: it is something else after all, so read it as an ordinary page."""
    try: return await look
    except ODD: return None
    except FeedError as e:
        if e.status in (400, 404): return None
        raise


def at(*hosts: str) -> str:
    """The pattern for every link to these sites and to the names under them."""
    return rf"^(?:[\w-]+\.)*(?:{'|'.join(map(re.escape, hosts))})/"


@dataclass(frozen=True, slots=True)
class Source:
    """One place to read, and the three things the library can do there."""
    id: str
    name: str
    query: str                                                      # what to ask it for, in words for whoever asks
    fetch: Callable[[Any, str, int], Awaitable[list[Item]]]         # (net, query, limit)
    expand: Callable[[Any, Item], Awaitable[Item]] | None = None    # (net, item) with text and replies filled in
    follow: Callable[[Any, str], Awaitable[Item | None]] | None = None  # (net, link); None if it turns out not to be one of its own
    links: str = ""                                                 # a pattern for the links it knows, matched against "host/path"
    needs: bool = False                                             # it cannot do anything without a query
    starts: tuple[str, ...] = ()                                    # good queries for somebody who only wants to see something nice; none: do not offer it unasked
    why_not: Callable[[], str] = str                                # a sentence if it cannot be used at all, else ""
