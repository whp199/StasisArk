"""Films from the Internet Archive. They play in our own <video> tag, so this is the ship's best cinema.

Searching stays inside collections that people look after. The open uploads next to them hold
all sorts of things that do not belong on this ship.
"""

from __future__ import annotations

import random
import re
from typing import Any
from urllib.parse import quote, unquote, urlencode, urlsplit

from .item import FeedError, Item, Source, at
from .net import Net, relaxed
from .words import clock, count, plain, tidy, together, when

KEPT = "collection:(prelinger OR moviesandfilms OR animationandcartoons OR classic_cartoons OR silent_films OR classic_tv OR nasa)"
COSY = "collection:(animationandcartoons OR classic_cartoons OR silent_films OR nasa)"      # where an evening starts when nobody says what it should be
NOT_HERE = ('NOT title:(sex OR nude OR nudist OR erotic OR stag OR burlesque OR strip OR exploitation OR grindhouse OR banned OR censored OR propaganda OR nazi OR "triumph of the will" OR '
            '"triumph des willens" OR "birth of a nation" OR "eternal jew" OR "ewige jude" OR "jud suss" OR fuehrer OR "bathing forbidden") AND NOT creator:(schwarzer OR riefenstahl)')
PLAYS = ("h.264 IA", "h.264", "h.264 HD", "512Kb MPEG4")       # never "MPEG4": browsers play its sound without a picture and do not complain
FIELDS = ("identifier", "title", "creator", "description", "year", "runtime", "downloads")


def _one(value: Any) -> str: return str(value[0] if isinstance(value, list) and value else value or "")


def _item(id: str, title: Any, by: Any, year: Any, **more: Any) -> Item:
    return Item("archive", id, tidy(_one(title), 200) + (f" ({_one(year)[:4]})" if year else ""), f"https://archive.org/details/{id}", tidy(_one(by), 100), image=f"https://archive.org/services/img/{id}", **more)


async def fetch(net: Net, query: str, limit: int) -> list[Item]:
    words = re.findall(r"[^\W_][\w'’-]*", query)
    parts = ["mediatype:movies", KEPT if words else COSY, *(() if relaxed(net) else (NOT_HERE,)), *(f'"{w}"' for w in words)]
    q = " AND ".join(parts)
    page = 1 if words else random.randint(1, 400 // limit)     # without words: a random shelf among the best loved
    d = await net.json("https://archive.org/advancedsearch.php?" + urlencode({"q": q, "fl[]": FIELDS, "sort[]": "downloads desc", "rows": limit, "page": page, "output": "json"}, doseq=True), keep=3600)
    found = [_item(x["identifier"], x.get("title"), x.get("creator"), x.get("year"), text=plain(_one(x.get("description")), 500), score=together(tidy(_one(x.get("runtime")), 20), count(x.get("downloads"), "view")))
             for x in (d.get("response") or {}).get("docs") or [] if x.get("identifier")]
    if not found: raise FeedError(f"The film archive has nothing for “{query}”. Try fewer or other words.")
    return found


async def follow(net: Net, link: str) -> Item | None:
    parts = [unquote(p) for p in urlsplit(link).path.split("/") if p]
    if len(parts) < 2 or parts[0] not in ("details", "download", "embed"): return None
    return await _look(net, parts[1], "/".join(parts[2:]))


async def expand(net: Net, item: Item) -> Item: return await _look(net, item.id)


async def _look(net: Net, id: str, name: str = "") -> Item:
    d = await net.json(f"https://archive.org/metadata/{quote(id)}", keep=86400)
    m = d.get("metadata")
    if not m: raise FeedError("The film archive has nothing under that name. A letter of the link may be missing.")
    files = d.get("files") or []
    film = _playable(files, name)
    extra: dict[str, Any] = {}
    if film:
        extra |= {"shape": _shape(film, files), "seconds": _seconds(film.get("length"))}
        if said := _captions(files, film): extra |= {"captions": f"https://archive.org/download/{quote(id)}/{quote(said['name'])}", "writer": "machine" if ".asr." in said["name"] else "person"}
    elif m.get("mediatype") == "movies": extra["note"] = "There is no copy of this film that a browser can play."
    return _item(id, m.get("title") or id, m.get("creator"), m.get("year") or m.get("date"), text=plain("\n\n".join(m["description"]) if isinstance(m.get("description"), list) else m.get("description"), 6000), when=when(m.get("publicdate")),
                 video=f"https://archive.org/download/{quote(id)}/{quote(film['name'])}" if film else "", score=clock(extra["seconds"]) if extra.get("seconds") else "",
                 replies=[(tidy(r.get("reviewer"), 60), tidy(f"{r.get('reviewtitle') or ''}\n{r.get('reviewbody') or ''}", 800, lines=True)) for r in (d.get("reviews") or [])[:20]], extra=extra)


def _playable(files: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    good = [f for kind in PLAYS for f in files if f.get("format") == kind]
    return next((f for f in good if name and name in (f["name"], f.get("original"))), good[0] if good else None)


def _shape(film: dict[str, Any], files: list[dict[str, Any]]) -> float:
    """Width over height as it should look. Some copies are stored squeezed (368x480 for a 4:3 film), and only their neighbours tell."""
    wide = lambda f: int(f.get("width") or 0) / max(1, int(f.get("height") or 0))
    own = wide(film)
    return round(own if own >= 1.2 else max([wide(f) for f in files] + [own]) or 4 / 3, 3)


def _seconds(length: Any) -> float:
    """'554.99' or '9:15'."""
    total = 0.0
    for part in str(length or 0).split(":"):
        try: total = total * 60 + float(part)
        except ValueError: return 0.0
    return total


def _captions(files: list[dict[str, Any]], film: dict[str, Any]) -> dict[str, Any] | None:
    """The captions of this film: a person's if there are any, then the archive's newer listening machine (.vtt), then its old one. Some are empty."""
    stem = (film.get("original") or film["name"]).rsplit(".", 1)[0]
    tracks = [f for f in files if f["name"].endswith((".srt", ".vtt")) and int(f.get("size") or 0) > 40]
    mine = [f for f in tracks if f["name"].startswith(stem)] or tracks
    return min(mine, key=lambda f: (".asr." in f["name"], f["name"].endswith(".srt")), default=None)


STAMP = r"(?:(\d{1,3}):)?(\d{1,3}):(\d{1,2}(?:[,.]\d{1,9})?)"


def cues(track: str) -> list[tuple[float, float, str]]:
    """(from, to, words) out of an .srt or .vtt file."""
    out = []
    for block in re.split(r"\n\s*\n", track.replace("\r", "")):
        m = re.search(rf"{STAMP}\s*-->\s*{STAMP}[^\n]*\n(.+)", block, re.S)
        if not m or not (words := plain(m[7].replace("\n", " "), 500)): continue
        a, b = (int(h or 0) * 3600 + int(mi) * 60 + float(s.replace(",", ".")) for h, mi, s in (m.groups()[:3], m.groups()[3:6]))
        out.append((a, max(a, b), words))
    return out


SOURCE = Source("archive", "Internet Archive films", "words to look for, or nothing for an old favourite", fetch, expand, follow, at("archive.org"), starts=("",))
