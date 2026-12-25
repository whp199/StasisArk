"""Radio stations from all over the world, found through the volunteers' list at radio-browser.info."""

from __future__ import annotations

from urllib.parse import urlencode

from .item import FeedError, Item, Source
from .net import Net
from .words import count, tidy, together

LIST = "https://all.api.radio-browser.info/json/stations/search?"      # "all" stands for whichever of their servers is up


async def fetch(net: Net, query: str, limit: int) -> list[Item]:
    ask = {"order": "clickcount", "reverse": "true", "hidebroken": "true", "limit": limit + 8}
    for by in ("tag", "name"):
        rows = await net.json(LIST + urlencode(ask | {by: query.lower() if by == "tag" else query} if query else ask | {"tag": "ambient"}), keep=3600)
        found = [_station(s) for s in rows if s.get("url_resolved") and not s.get("hls")]       # hls: most browsers cannot play those by themselves
        if found: return found[:limit]
    raise FeedError(f"No station is called or tagged “{query}”. Try a kind of music, such as jazz.")


def _station(s: dict) -> Item:
    icon = s.get("favicon") or ""
    return Item("radio", s["stationuuid"], tidy(s["name"], 120), s.get("homepage") or "", tidy(s.get("country"), 60), tidy((s.get("tags") or "").replace(",", ", "), 300), icon if icon.startswith("https://") else "",
                score=together(f"{s['bitrate']} kbps" if s.get("bitrate") else "", count(s.get("votes"), "vote")), extra={"sound": s["url_resolved"], "note": "The captain can hear it. The ship only knows its name and its tags."})


SOURCE = Source("radio", "Radio stations", "a kind of music such as jazz, the name of a station, or nothing for something quiet", fetch)
