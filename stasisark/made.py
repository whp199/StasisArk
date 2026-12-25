"""Things the crew makes with their own hands: clothes, and things and pictures for a cabin.

A thing is a drawing (see crayons.py) or a picture, and it never changes once it is made; a
better one is a new one. Whoever has it in her chest can wear it or put it up. A gift is one
more copy, because nobody here should have to give away her favourite hat.
"""

from __future__ import annotations

import hashlib
import json
import struct
import time
from dataclasses import dataclass
from typing import Any, Iterable

from . import crayons, words

BIG, WIDE, MOTIF = 6 << 20, 4096, 16            # a picture: bytes, pixels a side; shapes in a motif
DRAWN = ("motif", "ornament", "egg", "pumpkin")    # like clothes, these are cut and painted, so a photograph will not do
SHEET = "Coordinates are your own body, in units of a hundredth of your head: the head is a circle of 100 around (0,0), y grows downwards, the chin is at y=90, shoulders at x=±36 y=92, waist x=±42 y=160, the hem of a skirt about x=±60 y=190, the floor y=248."


@dataclass(frozen=True, slots=True)
class Kind:
    about: str
    tips: str
    example: str
    worn: bool = False


KINDS: dict[str, Kind] = {
    "top": Kind("anything on the upper body, or a whole dress", SHEET + " Your arms, head and hair are drawn on top by the ship; say what the sleeves are with `sleeves` and `sleeve_color`. Begin with the big shape, neckline at y=88 to 100.",
                '<svg viewBox="-120 -240 240 500"><path d="M-36 92C-50 130 -62 160 -70 186C-30 200 30 200 70 186C62 160 50 130 36 92C14 104 -14 104 -36 92Z" fill="#7cc8fb"/><circle cx="0" cy="140" r="12" fill="#ffd65c"/></svg>', True),
    "bottom": Kind("a skirt or trousers", SHEET + " Begin at the waist, y=146. Legs are at x=±17, about 24 wide, down to y=230.", '<svg viewBox="-120 -240 240 500"><path d="M-38 146L-66 192C-30 204 30 204 66 192L38 146Z" fill="#8a6fd0"/><path d="M-20 150L-28 198M0 150L0 201M20 150L28 198" stroke="#5a3fae" stroke-width="3" fill="none"/></svg>', True),
    "hat": Kind("something on your head", SHEET + " The top of your head is y=-100 and hair covers down to about y=-45 in front, so a hat sits between y=-170 and y=-50, x up to ±110.", '<svg viewBox="-120 -240 240 500"><path d="M-84 -66C-80 -140 80 -140 84 -66C40 -84 -40 -84 -84 -66Z" fill="#e2584f"/><circle cx="0" cy="-128" r="16" fill="#fffefa"/></svg>', True),
    "neck": Kind("something round your neck", SHEET + " The neck is hidden by the chin; a scarf or a pendant lives between y=84 and y=135.", '<svg viewBox="-120 -240 240 500"><path d="M-34 88C-20 104 20 104 34 88L36 102C20 118 -20 118 -36 102Z" fill="#ffb84a"/><path d="M14 106L30 150L12 152L4 110Z" fill="#ffb84a"/></svg>', True),
    "held": Kind("something you carry", SHEET + " Your hands meet at (0,140), so the thing is there, up to about 70 wide.", '<svg viewBox="-120 -240 240 500"><rect x="-26" y="112" width="52" height="42" rx="6" fill="#86dfc8"/><path d="M-26 128L26 128" stroke="#fffefa" stroke-width="5"/></svg>', True),
    "wall": Kind("something that hangs on a wall", "Any viewBox; it is fitted to a place about 150 wide and 110 high.", '<svg viewBox="0 0 150 110"><rect x="4" y="4" width="142" height="102" rx="4" fill="#d9a441"/><rect x="14" y="14" width="122" height="82" fill="#1d2a5c"/><circle cx="75" cy="55" r="24" fill="#ff9d8a"/></svg>'),
    "ceiling": Kind("something that hangs from the ceiling", "Any viewBox, the top edge is the ceiling; it is fitted to about 420 wide and 90 high.", '<svg viewBox="0 0 400 80"><path d="M0 0Q200 50 400 0" fill="none" stroke="#3f5a3a" stroke-width="3"/><circle cx="200" cy="36" r="12" fill="#ffd65c"/></svg>'),
    "floor": Kind("something that stands on the floor", "Any viewBox, the bottom edge is the floor; it is fitted to about 130 wide and 150 high.", '<svg viewBox="0 0 100 120"><rect x="20" y="80" width="60" height="40" fill="#e07848"/><path d="M50 82C40 40 10 40 14 14C40 20 52 50 50 82C52 40 70 20 90 22C88 50 60 50 50 82" fill="#4aa365"/></svg>'),
    "desk": Kind("something small for your desk", "Any viewBox, the bottom edge is the desk; it is fitted to about 56 wide and 64 high.", '<svg viewBox="0 0 60 60"><path d="M8 58L14 24L46 24L52 58Z" fill="#8fd8ff"/><circle cx="30" cy="16" r="13" fill="#ff8fa0"/></svg>'),
    "motif": Kind("a small motif for wallpaper", "Any viewBox; it becomes about 30 units wide and is repeated over the wall. One or two shapes are plenty. It is printed without outlines.", '<svg viewBox="0 0 30 30"><circle cx="15" cy="15" r="9" fill="#ffd65c"/></svg>'),
    "ornament": Kind("something for the Christmas tree", "Any viewBox; the top edge is where the string goes, and it hangs there about as big as an apple. Two or three big shapes can be seen from the sofa, small ones cannot.", '<svg viewBox="0 0 100 100"><circle cx="50" cy="56" r="38" fill="#5aa6e8"/><path d="M13 47Q50 66 87 47L87 64Q50 84 13 64Z" fill="#fffefa"/><rect x="42" y="6" width="16" height="12" fill="#e6b34a"/></svg>'),
    "card": Kind("the front of a card", "A sheet 110 wide and 140 high, viewBox=\"0 0 110 140\". Begin with a rect over all of it for the paper. The words go inside, so the front needs few or none.", '<svg viewBox="0 0 110 140"><rect width="110" height="140" fill="#ffd3dc"/><path d="M55 100C15 74 13 50 32 40C44 34 54 44 55 54C56 44 66 34 78 40C97 50 95 74 55 100Z" fill="#d8434a"/></svg>'),
    "egg": Kind("an Easter egg", "A sheet 100 wide and 130 high, viewBox=\"0 0 100 130\": the egg fills it, thick end down, and whatever lies outside is cut off. Begin with a rect over all of it in the colour of the egg. What you paint gets an outline unless you say stroke=\"none\".", '<svg viewBox="0 0 100 130"><rect width="100" height="130" fill="#a8dcf8"/><path d="M0 50Q50 66 100 50L100 74Q50 90 0 74Z" fill="#ffd65c"/><circle cx="50" cy="28" r="9" fill="#d8434a"/></svg>'),
    "pumpkin": Kind("the face of a pumpkin", "A sheet 200 wide and 150 high, viewBox=\"0 0 200 150\", lies on the front of the pumpkin. Whatever you draw is cut out and glows from inside, so draw only the holes: eyes around (64,60) and (136,60), a mouth around (100,108).", '<svg viewBox="0 0 200 150"><path d="M44 66L64 34L84 66Z"/><path d="M116 66L136 34L156 66Z"/><path d="M40 92Q100 120 160 92Q148 132 100 134Q52 132 40 92Z"/></svg>'),
}
WORN = [k for k, v in KINDS.items() if v.worn]
SLEEVES = ("long", "short", "wide", "none")


class CannotMake(ValueError):
    """A sentence for whoever is making it."""


def make(ark, who: str, kind: str, name: str, drawing: str | bytes, *, about: str = "", sleeves: str = "", sleeve_color: str | None = None, by: str | None = None) -> dict[str, Any]:
    """A drawing (SVG text) or a picture (bytes) becomes a thing in her chest."""
    if isinstance(drawing, bytes):
        if kind in WORN or kind in DRAWN: raise CannotMake("That has to be a drawing, in SVG. A picture can go on a wall, a desk, the floor, the ceiling or a card.")
        mime, w, h = measure(drawing)
        file = f"{hashlib.sha256(drawing).hexdigest()[:24]}.{mime.split('/')[1].replace('jpeg', 'jpg')}"
        folder = ark.paths.data / "made"; folder.mkdir(exist_ok=True)
        if not (folder / file).exists(): (folder / file).write_bytes(drawing)
        art = {"picture": file, "w": w, "h": h}
    else:
        art = crayons.read(drawing)
        if kind in WORN: _on_the_body(art["bounds"], kind)
        if kind == "motif" and len(art["ops"]) > MOTIF: raise CannotMake(f"That motif has {len(art['ops'])} shapes and is printed a hundred times over. {MOTIF} is the most, and one or two look best.")
    if kind == "top":
        art["sleeves"] = sleeves if sleeves in SLEEVES else "long"
        art["sleeve"] = sleeve_color or next((o["f"] for o in art["ops"] if o.get("f")), "#fbf0d6")
    id = ark.store.insert("made", ts=time.time(), who=by or who, kind=kind, name=words.line(name, 60) or f"a {kind}", about=words.line(about, 300), art=json.dumps(art, ensure_ascii=False, separators=(",", ":")))
    ark.store.db.execute("insert or ignore into chest values(?,?,?,?)", (id, who, time.time(), None))
    return get(ark, id)


def _on_the_body(b: list[float], kind: str) -> None:
    """A sleeve drawn on the wrong sheet of paper is the most common mistake there is."""
    x, y, w, h = b
    if x > 130 or x + w < -130 or y > 260 or y + h < -330 or (kind != "hat" and y + h < 60): raise CannotMake(f"That is nowhere near your body: it lies between x={x:g} and {x + w:g}, y={y:g} and {y + h:g}. {SHEET}")
    if w > 420 or h > 640: raise CannotMake(f"That is {w:g} wide and {h:g} high, far bigger than you are. {SHEET}")


def get(ark, id: int) -> dict[str, Any] | None:
    r = ark.store.row("select * from made where id=?", id)
    if r: r["art"] = json.loads(r["art"])
    return r


def chest(ark, who: str, n: int = 80) -> list[dict[str, Any]]:
    """What she has: her own things and what others gave her, the latest on top. Without the drawings."""
    return ark.store.rows("select m.id, m.ts, m.who, m.kind, m.name, m.about, c.giver from made m join chest c on c.made=m.id where c.who=? order by c.ts desc, m.id desc limit ?", who, n)


def has(ark, who: str, id: int) -> bool: return bool(ark.store.row("select 1 from chest where made=? and who=?", id, who))


def give(ark, id: int, giver: str, to: str) -> bool:
    if has(ark, to, id): return False
    ark.store.db.execute("insert into chest values(?,?,?,?)", (id, to, time.time(), giver))
    return True


# ---- which things are in a picture ---------------------------------------------------------
def used(*things: Any) -> set[int]:
    """The numbers of all made things that a look or a cabin refers to."""
    out: set[int] = set()
    def walk(v: Any) -> None:
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "made" and isinstance(x, int) and not isinstance(x, bool): out.add(x)
                elif k == "made" and isinstance(x, dict): out.update(i for i in x.values() if isinstance(i, int))
                else: walk(x)
        elif isinstance(v, list):
            for x in v: walk(x)
    for t in things: walk(t)
    return out


def _plain(ev) -> set[int]:
    """The things that anybody could see when this happened."""
    if ev.data.get("behind"): return set()
    if ev.type in ("look", "style", "feast"): return used(ev.data)
    return {ev.data["id"]} if ev.type == "gift" and ev.data.get("to") == "captain" else set()


def _seen(ark) -> set[int]:
    if (had := ark.store.get("made:seen")) is None: ark.store.set("made:seen", had := sorted({i for e in ark.store.events(types=["look", "style", "feast", "gift"], limit=100_000) for i in _plain(e)}))
    return set(had)


def notice(ark, ev) -> None:
    if ev.type in ("look", "style", "feast", "gift") and not (now := _plain(ev)) <= (had := _seen(ark)): ark.store.set("made:seen", sorted(had | now))


def shown(ark, who: str, n: int = 24) -> list[dict[str, Any]]:
    """What she made by hand and has let be seen: worn, put up, hung on the tree or given to the captain. The rest is still hers, or a surprise."""
    now = _seen(ark) | used(*(x for s in ark.seats.values() if not ark.doors.behind(s.room) for x in (s.look, s.style)))
    return [m for m in ark.store.rows("select id, ts, kind, name, about from made where who=? order by id desc limit 400", who) if m["id"] in now][:n]


def for_captain(ark) -> set[int]:
    """What the captain may look at: what could be seen, what is theirs, and the fronts of cards they sent or may open. The rest is hers, or a surprise."""
    rows = ark.store.rows
    own = {r["id"] for r in rows("select made id from chest where who='captain' union select id from made where who='captain'")}
    cards = {r["card"] for r in rows("select card from letters where card is not null and (sender='captain' or (recipient='captain' and (opens is null or opens<=?)))", time.time())}
    album = {i for r in rows("select who, file from photos") for i in used(json.loads(r["who"]), json.loads(r["file"] or "{}"))}
    return _seen(ark) | own | cards | album | used([s.view() for s in ark.seats.values()], ark.feasts.view())


def drawings(ark, ids: Iterable[int]) -> dict[int, dict[str, Any]]:
    """Everything the page needs to draw them."""
    out = {}
    for id in list(ids)[:200]:
        if m := get(ark, id): out[id] = {"id": id, "kind": m["kind"], "name": m["name"], "who": None if ark.store.row("select 1 from letters where card=? and secret=1", id) else m["who"], "about": m["about"], **m["art"]}
    return out


def measure(d: bytes) -> tuple[str, int, int]:
    """What kind of picture is it, and how big? Read from its first bytes, so nothing is unpacked to find out."""
    if len(d) > BIG: raise CannotMake(f"That picture is {len(d) / 1e6:.1f} MB. {BIG >> 20} MB is the most.")
    mime, w, h = "", 0, 0
    try:
        if d[:8] == b"\x89PNG\r\n\x1a\n": mime, (w, h) = "image/png", struct.unpack(">II", d[16:24])
        elif d[:4] == b"GIF8": mime, (w, h) = "image/gif", struct.unpack("<HH", d[6:10])
        elif d[:4] == b"RIFF" and d[8:12] == b"WEBP":
            mime = "image/webp"
            if d[12:16] == b"VP8X": w, h = int.from_bytes(d[24:27], "little") + 1, int.from_bytes(d[27:30], "little") + 1
            elif d[12:16] == b"VP8L": n = int.from_bytes(d[21:25], "little"); w, h = (n & 0x3FFF) + 1, (n >> 14 & 0x3FFF) + 1
            else: w, h = (v & 0x3FFF for v in struct.unpack("<HH", d[26:30]))
        elif d[:2] == b"\xff\xd8":
            mime, i = "image/jpeg", 2
            while i < len(d) - 9:
                if d[i] != 0xFF: i += 1; continue
                if 0xC0 <= d[i + 1] <= 0xCF and d[i + 1] not in (0xC4, 0xC8, 0xCC): h, w = struct.unpack(">HH", d[i + 5:i + 9]); break
                i += 2 if d[i + 1] in (0xFF, 0x01, *range(0xD0, 0xD9)) else 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    except struct.error: pass
    if not mime: raise CannotMake("That is not a picture the ship can show. PNG, JPEG, WebP and GIF are fine, and so is an SVG drawing.")
    if not w or not h: raise CannotMake("That picture is damaged.")
    if max(w, h) > WIDE: raise CannotMake(f"That picture is {w} by {h}. Make it {WIDE} pixels or less on its longer side; 800 is plenty.")
    return mime, w, h
