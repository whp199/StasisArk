"""YouTube: searching, a channel's newest films, and one film with its captions, preview pictures and comments.

A pasted link is looked up at YouTube's own open address for that (oEmbed), which gives a title and
a name. Everything more is read with yt-dlp, never with anybody's login. YouTube's terms do not
like programs that read it; whether the ship does is the captain's choice. Without yt-dlp a
film still plays, and the crew gets its title and nothing else.
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

from .item import Closed, FeedError, Item, Source, at
from .net import Net
from .run import have, run
from .words import clock, count, tidy, together, when

QUIET = ("yt-dlp", "--ignore-config", "--no-plugin-dirs", "--no-cache-dir", "--no-warnings", "--no-progress", "--socket-timeout", "10", "--retries", "1", "--extractor-retries", "1")
FRESH = 5 * 3600                        # its addresses for captions and pictures stop working after six hours
TALK = ("--write-comments", "--extractor-args", "youtube:max_comments=20,all,8,4;comment_sort=top")
FACTS = ("id", "title", "channel", "channel_id", "duration", "description", "language", "age_limit", "live_status", "playable_in_embed", "view_count", "timestamp", "chapters", "subtitles", "comments")


def film_id(link: str) -> str | None:
    """The eleven letters that name a film, from any kind of link to it."""
    u = urlsplit(link); parts = [p for p in u.path.split("/") if p]
    if (u.hostname or "").endswith("youtu.be"): id = parts[0] if parts else ""
    elif parts[:1] == ["watch"]: id = parse_qs(u.query).get("v", [""])[0]
    else: id = parts[1] if len(parts) > 1 and parts[0] in ("shorts", "live", "embed", "v") else ""
    return id if re.fullmatch(r"[\w-]{11}", id) else None


def _starts_at(link: str) -> float:
    """People share a moment as ?t=83 or ?t=1m23s."""
    u = urlsplit(link); q = parse_qs(u.query)
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?", (q.get("t") or q.get("start") or [""])[0])
    return sum(int(n or 0) * k for n, k in zip(m.groups(), (3600, 60, 1))) if m else 0


def _item(id: str, title: str, by: str = "", **more: Any) -> Item:
    return Item("youtube", id, tidy(title, 200) or "A film on YouTube", f"https://www.youtube.com/watch?v={id}", tidy(by, 80), image=f"https://i.ytimg.com/vi/{id}/mqdefault.jpg", **more)


async def follow(net: Net, link: str) -> Item | None:
    if not (id := film_id(link)): return None
    try: d = await net.json(f"https://www.youtube.com/oembed?format=json&url={quote(f'https://www.youtube.com/watch?v={id}', safe='')}", keep=3600)
    except Closed: return _item(id, "", extra={"note": "This film is private, or its owner does not let it play outside YouTube.", "embed": False})
    except FeedError as e:
        if e.status in (400, 404): raise FeedError("There is no such film on YouTube. It may have been taken down, or a letter of the link is missing.", e.status) from None
        raise
    return _item(id, d.get("title", ""), d.get("author_name", ""), extra={"at": t} if (t := _starts_at(link)) else {})


async def fetch(net: Net, query: str, limit: int) -> list[Item]:
    if "://" in query and (film := await follow(net, query)): return [film]
    channel = re.fullmatch(r"(?:https://www\.youtube\.com/)?(@[\w.\-]+|UC[\w-]{22}|channel/UC[\w-]{22})(?:/\w*)?", query)
    if channel:
        name = channel[1]
        what = ("--playlist-end", str(limit), "--extractor-args", "youtubetab:approximate_date", "--", f"https://www.youtube.com/{name if name[0] == '@' or '/' in name else 'channel/' + name}/videos")
    else: what = ("--", f"ytsearch{limit}:{query}")
    d = await net.once(f"yt {limit} {query}", 900, lambda _: _ask(net, "--flat-playlist", *what))
    found = [_item(e["id"], e.get("title"), e.get("channel") or d.get("channel") or "", text=tidy(e.get("description"), 400), when=when(e.get("timestamp")),
                   score=together("live now" if e.get("live_status") == "is_live" else clock(e["duration"]) if e.get("duration") else "", count(e.get("view_count"), "view")), extra={"channel": e.get("channel_id") or d.get("channel_id") or ""})
             for e in d.get("entries") or [] if re.fullmatch(r"[\w-]{11}", e.get("id") or "")]
    if not found: raise FeedError(f"YouTube has nothing for “{query}”. Try other words.")
    return found[:limit]


async def expand(net: Net, item: Item) -> Item:
    d = await facts(net, item.id, talk=True)
    talk = [(tidy(c.get("author"), 60), tidy(c.get("text"), 800, lines=True)) for c in d["comments"] or []]
    notes = [] if talk else ["Its comments are off, or there are none."]
    return _item(item.id, d["title"], d["channel"] or item.by, text=tidy(d["description"], 6000, lines=True), when=when(d["timestamp"]), score=together(clock(d["duration"]) if d["duration"] else "", count(d["view_count"], "view")),
                 replies=talk, extra=item.extra | {"channel": d["channel_id"], "chapters": chapters(d), "note": " ".join(["This is what people wrote about the film. To see it, invite it to the cinema.", *notes])})


def chapters(d: dict[str, Any]) -> list[tuple[float, str]]:
    return [(c.get("start_time") or 0, tidy(c.get("title"), 100)) for c in d.get("chapters") or [] if not str(c.get("title")).startswith("<Untitled")]


# ---- one film, for the cinema ------------------------------------------------
async def facts(net: Net, id: str, talk: bool = False) -> dict[str, Any]:
    """What yt-dlp knows about a film, without the eleven megabytes we have no use for."""
    async def look(_):
        d = await _ask(net, "--no-playlist", *(TALK if talk else ()), "--", f"https://www.youtube.com/watch?v={id}")
        return {k: d.get(k) for k in FACTS} | {"heard": {k: v for k, v in (d.get("automatic_captions") or {}).items() if k.endswith("-orig")},
                                               "boards": [f for f in d.get("formats") or [] if str(f.get("format_id")).startswith("sb") and f.get("fragments")]}
    return await net.once(f"yt film {id} {talk}", FRESH, look)


def track(d: dict[str, Any]) -> tuple[str, str]:
    """(address, who wrote it) of the best captions: a person's before the machine's, the film's own language before English.

    Never a translated track: YouTube answers those with "too many requests"."""
    own = (d.get("language") or "en").split("-")[0]
    fits = lambda name: ([own, "en"].index(name.split("-")[0]) if name.split("-")[0] in (own, "en") else 2, len(name))
    for tracks, writer in ((d.get("subtitles") or {}, "person"), (d.get("heard") or {}, "machine")):
        for name in sorted((n for n in tracks if n != "live_chat"), key=fits):
            if link := next((f["url"] for f in tracks[name] if f.get("ext") == "json3"), None): return link, writer
    return "", ""


def cues(data: dict[str, Any]) -> list[tuple[float, float, str]]:
    """(from, to, words) out of YouTube's own caption format. The machine's lines overlap, so each one ends where the next begins."""
    out: list[tuple[float, float, str]] = []
    for e in data.get("events") or []:
        words = tidy("".join(s.get("utf8", "") for s in e.get("segs") or []), 500)
        if not words or e.get("aAppend"): continue
        t0 = e.get("tStartMs", 0) / 1000
        if out and out[-1][1] > t0: out[-1] = (out[-1][0], t0, out[-1][2])
        out.append((t0, t0 + e.get("dDurationMs", 0) / 1000, words))
    return out


@dataclass(slots=True)
class Board:
    """The little pictures YouTube shows over its seek bar: sheets of them, one picture every `step` seconds."""
    sheets: list[str]
    step: float
    size: tuple[int, int]


def storyboard(d: dict[str, Any]) -> Board | None:
    boards = [f for f in d.get("boards") or [] if (f.get("width") or 0) >= 100 and f.get("fps")]
    if not boards or not d.get("duration"): return None
    f = max(boards, key=lambda f: f["width"])
    raw = 1 / f["fps"]                  # yt-dlp divides the length by the number of pictures; the true step is the round number just above
    step = next((s for s in (1, 2, 5, 10) if s >= raw * .98), raw)
    return Board([p["url"] for p in f["fragments"]], step, (f["width"], f["height"]))


# ---- yt-dlp ------------------------------------------------------------------
async def _ask(net: Net, *what: str) -> dict[str, Any]:
    async with net.site("yt-dlp").turn():
        r = await run(*QUIET, "-J", *what, seconds=40)
    if r.code: raise _sorry(r.err)
    try: d = await asyncio.to_thread(json.loads, r.out)
    except ValueError: d = None
    if not isinstance(d, dict): raise FeedError("YouTube sent something the ship could not read. If this goes on, yt-dlp wants an update.")
    return d


def _sorry(err: str) -> FeedError:
    says = lambda *words: any(w in err for w in words)
    if says("not a bot"): return Closed("YouTube wants to see a person before it tells the ship more. The film can still play in the captain's window.", 403)
    if says("try again later", "HTTP Error 429"): return FeedError("YouTube is asking us to slow down. Try again in an hour or so.", 429)
    if says("Private video", "members-only", "This video is private"): return Closed("That film is private.")
    if says("confirm your age", "age-restricted", "inappropriate for some users"): return Closed("YouTube only shows that film to people who are signed in and grown up. The ship is not signed in.")
    if says("not available in your country", "blocked it in your country"): return Closed("That film may not be shown in this country.")
    if says("Video unavailable", "has been removed", "does not exist", "HTTP Error 404"): return FeedError("That is not on YouTube any more, or the name is not quite right.")
    if says("Failed to resolve", "timed out", "Unable to connect", "Network is unreachable"): return FeedError("YouTube cannot be reached right now. Try again in a few minutes.")
    return FeedError("YouTube did not answer the way yt-dlp expects. If this goes on, yt-dlp wants an update.")


SOURCE = Source("youtube", "YouTube", "words to look for, or a channel such as @MontereyBayAquarium", fetch, expand, follow, at("youtube.com", "youtu.be", "youtube-nocookie.com"), needs=True,
                why_not=lambda: "" if have("yt-dlp") else "yt-dlp is not installed, so the ship cannot search YouTube. A pasted link still plays.")
