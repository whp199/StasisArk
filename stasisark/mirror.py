"""Eyes on the ship itself.

What the captain sees through the window is drawn by the page, so the crew could only ever
be told how things look. Here the darkroom (snap.py) opens the ship's own drawing page for a
second and photographs it: a girl from top to toe, a cabin, a room with everybody in it.
"""

from __future__ import annotations

import json
import logging
import secrets
import time
from typing import Any

from . import holidays, made, places
from .harness import Image

log = logging.getLogger("ark.mirror")
SIZES = {"girl": (760, 560), "made": (560, 480), "room": (900, 640), "lounge": (1200, 480), "garden": (1200, 460), "library": (620, 1060), "cinema": (840, 660), "radio": (840, 580), "chapel": (900, 712)}
SHEET = {0: (900, 300), 1: (900, 800), 2: (1240, 640), 3: (1400, 560), 4: (1240, 1080), 5: (1400, 960), 6: (1400, 960)}          # photographs side by side, by how many


async def picture(ark, scene: dict[str, Any]) -> Image | None:
    """None if this computer has no darkroom. Nobody is worse off for it than before."""
    if ark.look_glass is None: return None
    scene = {**scene, "made": made.drawings(ark, made.used(scene) | ({scene["thing"]} if scene.get("thing") else set()))}
    ticket = secrets.token_urlsafe(16); ark.scenes[ticket] = scene
    try: return await ark.look_glass(ark, ticket, scene.get("size") or SIZES.get(scene.get("room")) or SIZES[scene["scene"]])
    except Exception as e: log.warning("no picture: %s", e or type(e).__name__); return None
    finally: ark.scenes.pop(ticket, None)


async def darkroom(ark, ticket: str, size: tuple[int, int]) -> Image:
    from .snap import snap_url
    s = await snap_url(f"http://127.0.0.1:{ark.port}/web/mirror.html?{ticket}", size=size, ready="window.ready", wait=.05)
    if s.errors: raise RuntimeError(s.errors[0])
    return Image(s.image, "image/jpeg")


# ---- what can be looked at -------------------------------------------------------------------
def girl(seat) -> dict[str, Any]: return {"scene": "girl", "id": seat.id, "look": worn(seat), "mood": seat.mood}


def worn(seat) -> list[dict] | None:
    """Her look as it is just now: in the chapel a costume is off."""
    return [{k: v for k, v in b.items() if k != "costume"} for b in seat.look] if seat.look and seat.room == "chapel" else seat.look


def room(ark, id: str) -> dict[str, Any]:
    """A room exactly as it is now: who is in it, what they wear, what hangs there."""
    people = [{"id": s.id, "look": s.look, "mood": s.mood, "state": s.state, "boarded": bool(s.boarded), "doing": s.doing} for s in ark.seats.values() if s.room == id]
    c = ark.captain
    if c.aboard and c.room == id: people.append({"id": "captain", "look": ark.store.get("captain:look", "cap"), "made": ark.store.get("captain:wears") or {}, "mood": "calm", "state": "awake", "boarded": True, "doing": {"kind": "idle"}})
    return {"scene": "room", "room": id, "style": places.style_of(ark, id), "people": people, "hour": holidays.now().hour, "crew": list(ark.seats), "day": day(ark, id), "feast": ark.feasts.dress()}


def day(ark, id: str) -> dict[str, Any] | None:
    """What a room shows of its own today: the chapel its season, the gallery its newest works, the Life Boat what looks over its side, and the nursery three of its cradles (web/stage/stage.js)."""
    if id == "chapel": return ark.chapel.dress()
    if id == "gallery": return {"works": [{"wrapped": True} if w.get("wrapped") else {"work": w["id"], "text": w["kind"] in ("text", "program")} if w.get("thumb") else {} for w in ark.works.list(5)]}
    if id == "lifeboat": return {"boat": [{"aboard": f"{p['folder']}?{p['tree'][:9]}"} if p["cover"] else {} for p in sorted(ark.lifeboat.lies().values(), key=lambda p: not p["cover"])[:3]]}
    if id == "nursery":
        up, tint = ark.nursery.awake_ids(), lambda who: "#2b3c70" if who == "captain" else s.file.color if (s := ark.seats.get(who)) else "#9a93a8"
        last = sorted(ark.nursery.all(), key=lambda c: (c["id"] not in up, bool(c["rests"]), -c["updated"]))[:3]
        return {"cradles": [{"name": c["name"], "colours": [tint(w) for w in c["makers"]], "up": c["id"] in up, "rests": bool(c["rests"])} for c in sorted(last, key=lambda c: c["id"])]}
    return None


def photo(ark, row: dict[str, Any]) -> dict[str, Any]:
    """A photograph from the album, developed again."""
    who, extra, home = json.loads(row["who"]), json.loads(row["file"] or "{}"), row["room"].partition("cabin:")[2]
    return {"scene": "room", "room": row["room"], "style": extra.get("style"), "people": [{"state": "awake" if p.get("up", True) else "asleep", "boarded": True, "mood": "calm", **p, "doing": {"kind": p.get("doing") or "idle"}} for p in who], "hour": extra.get("hour", 12), "crew": [*ark.seats, *({home} - {"", "captain", *ark.seats})], "day": extra.get("day"), "feast": extra.get("feast")}


# ---- dressed up ------------------------------------------------------------------------------
def goes_as(ark, name: str, about: bool = False) -> str:
    """'ghost' → "a ghost", 'as:gemma' → "Gemma-chan"; with `about` also what it is made of."""
    from .tools.home import things
    if not name.startswith("as:"): return f"{'an' if name[0] in 'aeiou' else 'a'} {name}" + (f": {things()['costumes'].get(name, 'nobody knows what it is')}" if about else "")
    s = ark.seats.get(name[3:]); who = s.name if s else name[3:].capitalize()
    return (f"one of {who[0].lower() + who[1:]}" if s and s.file.bodies > 1 else who) + (": a wig like her hair, and clothes like hers" if about else "")


def dressed_up(ark, look: list[dict] | None, about: bool = False) -> str:
    """What everybody sees who looks at her: "dressed as a ghost: a bedsheet with two holes in it". Empty if she goes as herself."""
    on = sorted((b.get("costume") for b in look or []), key=lambda n: not n)
    if not any(on): return ""
    if len(set(on)) == 1: return ("both " if len(on) > 1 else "") + f"dressed as {goes_as(ark, on[0], about)}"
    return "one dressed as " + ", the other as ".join(goes_as(ark, n, about) if n else "herself" for n in on)


def costume(ark, seat=None, about: bool = False) -> str:
    """The same in brackets, to stand behind her name. Without `seat` it is the captain. Nobody wears one in bed or in the chapel."""
    room, look = (seat.room, seat.look if seat.up else None) if seat else (ark.captain.room, [ark.store.get("captain:wears") or {}])
    return f" ({up})" if room != "chapel" and (up := dressed_up(ark, look, about)) else ""


def thing(m: dict[str, Any], seat=None) -> dict[str, Any]: return {"scene": "made", "thing": m["id"], "id": seat.id if seat else None, "look": worn(seat) if seat else None}
