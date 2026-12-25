"""Patterns to cut out: ornaments, cards, eggs and pumpkin faces for whoever would rather not
draw one from nothing. Each is a small SVG in the colours somebody chose, and goes the same way
as everything made by hand (crayons.py, made.py).
"""

from __future__ import annotations

import math
import random

INK, WHITE, GOLD = "#1b1a22", "#fffefa", "#e6b34a"


def _star(x: float, y: float, r: float, n: int = 5, inner: float = .46) -> str:
    return "M" + "L".join(f"{x + math.sin(i * math.pi / n) * (r if i % 2 == 0 else r * inner):.1f} {y - math.cos(i * math.pi / n) * (r if i % 2 == 0 else r * inner):.1f}" for i in range(2 * n)) + "Z"
def _heart(x: float, y: float, r: float) -> str:
    p = lambda a, b: f"{x + a * r:.1f} {y + b * r:.1f}"
    return f"M{p(0, .9)}C{p(-1.05, .2)} {p(-1.1, -.45)} {p(-.62, -.72)}C{p(-.28, -.9)} {p(-.04, -.66)} {p(0, -.36)}C{p(.04, -.66)} {p(.28, -.9)} {p(.62, -.72)}C{p(1.1, -.45)} {p(1.05, .2)} {p(0, .9)}Z"
def _flower(x: float, y: float, r: float, petal: str, middle: str) -> str:
    return "".join(f'<circle cx="{x + math.cos(a) * r * .62:.1f}" cy="{y + math.sin(a) * r * .62:.1f}" r="{r * .42:.1f}" fill="{petal}"/>' for a in (i * math.tau / 5 - 1.57 for i in range(5))) + f'<circle cx="{x:g}" cy="{y:g}" r="{r * .32:.1f}" fill="{middle}"/>'
def _path(d: str, fill: str, more: str = "") -> str: return f'<path d="{d}" fill="{fill}"{more}/>'
def _dot(x: float, y: float, r: float, fill: str, more: str = "") -> str: return f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}"{more}/>'
def _rect(x: float, y: float, w: float, h: float, fill: str, rx: float = 0, more: str = "") -> str: return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}" fill="{fill}"{more}/>'
def _svg(w: float, h: float, body: str) -> str: return f'<svg viewBox="0 0 {w:g} {h:g}">{body}</svg>'
PLAIN = ' stroke="none"'


# ---- for the tree ----------------------------------------------------------------------------
def ornament(shape: str, a: str, b: str) -> str:
    cap = _rect(42, 6, 16, 12, GOLD, 2)
    flake = "".join(f'<path d="M50 50L{50 + math.cos(t) * 40:.1f} {50 + math.sin(t) * 40:.1f}M{50 + math.cos(t) * 24:.1f} {50 + math.sin(t) * 24:.1f}L{50 + math.cos(t + .42) * 36:.1f} {50 + math.sin(t + .42) * 36:.1f}M{50 + math.cos(t) * 24:.1f} {50 + math.sin(t) * 24:.1f}L{50 + math.cos(t - .42) * 36:.1f} {50 + math.sin(t - .42) * 36:.1f}" stroke="{{c}}" stroke-width="{{w}}" fill="none"/>' for t in (i * math.pi / 3 for i in range(6)))
    cane = '<path d="M34 92L34 36A20 20 0 0 1 74 36L74 44" stroke="{c}" stroke-width="{w}" fill="none"/>'
    return _svg(100, 100, {
        "ball": _dot(50, 56, 38, a) + _path("M13 47Q50 66 87 47L87 64Q50 84 13 64Z", b) + cap,
        "star": _path(_star(50, 53, 46), a) + _path(_star(50, 53, 20), b, PLAIN),
        "bell": _dot(50, 86, 9, b) + _path("M50 12C28 14 28 42 23 64L12 80L88 80L77 64C72 42 72 14 50 12Z", a) + _path("M22 64L78 64L82 71L18 71Z", b, PLAIN),
        "heart": _path(_heart(50, 50, 44), a) + _path(_heart(50, 48, 18), b, PLAIN),
        "moon": _path("M64 8A44 44 0 1 0 92 70A36 36 0 0 1 64 8Z", a) + _path(_star(76, 34, 13), b),
        "snowflake": flake.format(c=INK, w=11) + flake.format(c=a, w=5.5),
        "fish": _path("M66 50L92 30L86 52L94 74Z", b) + _path("M8 52C20 22 56 20 72 50C56 82 20 82 8 52Z", a) + _dot(26, 46, 4.5, INK, PLAIN) + f'<path d="M42 34Q52 50 42 68M54 36Q62 50 54 66" stroke="{b}" stroke-width="4" fill="none"/>',
        "bird": _path("M70 58L96 44L94 68Z", b) + _path("M12 46C14 20 46 18 54 38C70 42 78 54 74 66C60 88 24 82 20 58Z", a) + _path("M36 54C48 46 62 56 60 68C48 74 38 68 36 54Z", b) + _path("M13 44L2 50L15 53Z", GOLD) + _dot(27, 40, 4, INK, PLAIN),
        "gingerbread": _path("M50 6C34 6 34 30 43 33L18 38L20 52L40 50L30 88L45 90L50 66L55 90L70 88L60 50L80 52L82 38L57 33C66 30 66 6 50 6Z", "#c98042") + _dot(45, 18, 2.6, WHITE, PLAIN) + _dot(56, 18, 2.6, WHITE, PLAIN) + _dot(50, 44, 3.4, a, PLAIN) + _dot(50, 56, 3.4, b, PLAIN),
        "candy_cane": cane.format(c=INK, w=20) + cane.format(c=WHITE, w=14) + "".join(f'<path d="M{27.5:g} {y:g}L{40.5:g} {y - 8:g}" stroke="{a}" stroke-width="6" fill="none"/>' for y in (88, 74, 60, 46)) + f'<path d="M38 23L46 31M54 15L56 27M68 23L62 32" stroke="{a}" stroke-width="6" fill="none"/>',
        "rocket": _path("M34 62L16 84L36 80ZM66 62L84 84L64 80Z", b) + _path("M50 4C30 24 30 56 36 82L64 82C70 56 70 24 50 4Z", a) + _dot(50, 38, 10, "#bfe6ff") + _path("M42 83L50 98L58 83Z", "#ffb52e"),
        "house": _path("M18 92L18 46L50 16L82 46L82 92Z", "#c98042") + _path("M8 50L50 10L92 50L84 57L50 26L16 57Z", WHITE) + _rect(42, 64, 16, 28, a, 6) + _dot(30, 62, 5, b) + _dot(70, 62, 5, b) + _dot(50, 44, 5, a),
    }[shape])


# ---- the front of a card, 110 by 140 ------------------------------------------------------------
def _dim(c: str) -> bool: return len(c) == 7 and int(c[1:3], 16) * .3 + int(c[3:5], 16) * .59 + int(c[5:7], 16) * .11 < 120
def _hung(shape: str, y: float, a: str, b: str) -> str:
    """An ornament makes a fine picture for a card as well."""
    return f'<g transform="translate(17 {y - 40:g}) scale(.76)">' + ornament(shape, a, b).split(">", 1)[1].rsplit("<", 1)[0] + "</g>"
def _greeting(shape: str, y: float, b: str) -> str:
    """The pictures for Christmas and for birthdays."""
    red, green, sun, sky, wood = "#d8434a", "#3f9a5f", "#ffd65c", "#5aa6e8", "#8a5a34"
    line = lambda d, w=3, c=INK: f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="none"/>'
    flame = lambda x, t, k=1.0: _path(f"M{x:g} {t:g}Q{x + 11 * k:g} {t + 17 * k:g} {x:g} {t + 24 * k:g}Q{x - 11 * k:g} {t + 17 * k:g} {x:g} {t:g}Z", sun)
    leaf = lambda s: _path(f"M55 {y + 34:g}Q{55 + s * 12:g} {y + 16:g} {55 + s * 24:g} {y + 20:g}Q{55 + s * 32:g} {y + 20:g} {55 + s * 40:g} {y + 32:g}Q{55 + s * 28:g} {y + 34:g} {55 + s * 24:g} {y + 42:g}Q{55 + s * 12:g} {y + 44:g} 55 {y + 34:g}Z", green)
    match shape:
        case "tree":
            balls = "".join(_dot(x, y + d, 3.6, c, PLAIN) for x, d, c in ((48, -20, b), (62, -14, sky), (40, 6, sun), (57, 4, WHITE), (72, 8, b), (30, 27, sky), (47, 25, b), (64, 27, sun), (80, 28, WHITE)))
            return _rect(49, y + 32, 12, 13, wood, 1) + _path(f"M55 {y - 40:g}L77 {y - 10:g}L68 {y - 10:g}L88 {y + 13:g}L76 {y + 13:g}L95 {y + 34:g}L15 {y + 34:g}L34 {y + 13:g}L22 {y + 13:g}L42 {y - 10:g}L33 {y - 10:g}Z", green) + balls + _path(_star(55, y - 41, 11), sun)
        case "candle": return _rect(44, y - 14, 22, 46, b, 2) + line(f"M55 {y - 14:g}L55 {y - 24:g}") + flame(55, y - 47) + leaf(-1) + leaf(1) + _dot(49, y + 35, 5, red) + _dot(61, y + 35, 5, red) + _dot(55, y + 28, 5, red)
        case "snowman":
            return (line(f"M32 {y + 12:g}L14 {y - 6:g}M20 {y:g}L13 {y + 4:g}M78 {y + 12:g}L96 {y - 6:g}M90 {y:g}L97 {y + 4:g}", 3.5, wood) + _dot(55, y + 21, 25, WHITE) + _dot(55, y - 14, 18, WHITE)
                    + _path(f"M36 {y - 27:g}L74 {y - 27:g}L74 {y - 32:g}L66 {y - 32:g}L66 {y - 50:g}L44 {y - 50:g}L44 {y - 32:g}L36 {y - 32:g}Z", INK) + _rect(45, y - 38, 20, 6, b, 0, PLAIN) + _path(f"M38 {y - 1:g}Q55 {y + 9:g} 72 {y - 1:g}L73 {y + 6:g}L67 {y + 9:g}L70 {y + 25:g}L61 {y + 26:g}L58 {y + 12:g}Q46 {y + 12:g} 37 {y + 6:g}Z", b)
                    + _dot(48, y - 18, 2.6, INK, PLAIN) + _dot(62, y - 18, 2.6, INK, PLAIN) + _path(f"M55 {y - 14:g}L71 {y - 10:g}L55 {y - 8:g}Z", "#ff9a3c") + _dot(51, y + 24, 2.6, INK, PLAIN) + _dot(51, y + 34, 2.6, INK, PLAIN))
        case "cake":
            drip = f"M18 {y + 2:g}L92 {y + 2:g}L92 {y + 11:g}Q83 {y + 22:g} 74 {y + 11:g}Q64.5 {y + 22:g} 55 {y + 11:g}Q45.5 {y + 22:g} 36 {y + 11:g}Q27 {y + 22:g} 18 {y + 11:g}Z"
            return "".join(_rect(x - 3, y - 33, 6, 14, c, 1) + flame(x, y - 48, .58) for x, c in ((40, sky), (55, red), (70, green))) + _rect(29, y - 20, 52, 23, "#fff3c0", 4) + _rect(18, y + 2, 74, 34, b, 4) + _path(drip, WHITE) + _dot(36, y + 27, 3, sun, PLAIN) + _dot(55, y + 29, 3, WHITE, PLAIN) + _dot(74, y + 27, 3, sun, PLAIN) + line(f"M12 {y + 38:g}L98 {y + 38:g}", 4)
        case "balloons":
            one = lambda x, t, c: f'<ellipse cx="{x:g}" cy="{t:g}" rx="17" ry="21" fill="{c}"/>' + line(f"M{x - 8:g} {t - 6:g}Q{x - 6:g} {t - 13:g} {x - 1:g} {t - 14:g}", 3, WHITE)
            return line(f"M32 {y + 8:g}Q36 {y + 26:g} 55 {y + 45:g}M78 {y + 8:g}Q74 {y + 26:g} 55 {y + 45:g}M55 {y - 6:g}L55 {y + 45:g}", 2.4) + one(32, y - 13, sky) + one(78, y - 13, sun) + one(55, y - 26, b)
    return _hung(shape, y, b, WHITE if b != WHITE else sun)
GREETING = ("tree", "candle", "snowman", "cake", "balloons")
HUNG = ("bell", "bird", "snowflake", "gingerbread", "house", "moon", "candy_cane")


def card(shape: str, a: str, b: str, front: str = "") -> str:
    lace = "".join(_dot(x, y, 5.2, WHITE, PLAIN) for x in range(5, 111, 10) for y in (4, 136)) + "".join(_dot(x, y, 5.2, WHITE, PLAIN) for y in range(14, 135, 10) for x in (4, 106))
    said = "".join(c for c in front.strip()[:18] if c.isprintable() and c not in "<>&\"'")
    words = f'<text x="55" y="126" text-anchor="middle" font-size="{min(13, 132 / max(8, len(said))):.1f}" fill="{WHITE if _dim(a) else INK}">{said}</text>' if said else ""
    y = 62 if said else 70
    if shape in GREETING + HUNG: return _svg(110, 140, _rect(0, 0, 110, 140, a, 4) + lace + _greeting(shape, y, b) + words)
    return _svg(110, 140, _rect(0, 0, 110, 140, a, 4) + lace + {
        "heart": _path(_heart(55, y, 38), b) + f'<path d="M30 {y - 14}Q34 {y - 27} 44 {y - 27}" stroke="{WHITE}" stroke-width="4" fill="none"/>',
        "hearts": _path(_heart(38, y - 16, 21), b) + _path(_heart(72, y + 2, 25), b) + _path(_heart(36, y + 28, 14), b),
        "flower": f'<path d="M55 {y + 10}Q50 {y + 32} 55 {y + 48}M55 {y + 36}Q70 {y + 24} 78 {y + 30}" stroke="#4aa365" stroke-width="5" fill="none"/>' + _flower(55, y - 8, 30, b, "#ffd65c"),
        "star": _path(_star(55, y, 40), b) + _dot(46, y + 1, 3, INK, PLAIN) + _dot(64, y + 1, 3, INK, PLAIN) + f'<path d="M48 {y + 10}Q55 {y + 17} 62 {y + 10}" stroke="{INK}" stroke-width="3" fill="none"/>',
        "letter": _rect(18, y - 24, 74, 50, WHITE, 3) + f'<path d="M18 {y - 22}L55 {y + 8}L92 {y - 22}" stroke="{INK}" stroke-width="3" fill="none"/>' + _path(_heart(55, y + 8, 12), b),
        "cat": _path(f"M24 {y - 38}L36 {y - 20}Q55 {y - 28} 74 {y - 20}L86 {y - 38}Q94 {y + 34} 55 {y + 34}Q16 {y + 34} 24 {y - 38}Z", b) + _dot(42, y, 4, INK, PLAIN) + _dot(68, y, 4, INK, PLAIN) + _path(_heart(55, y + 12, 5), "#ff8fa0") + f'<path d="M55 {y + 17}Q48 {y + 25} 42 {y + 19}M55 {y + 17}Q62 {y + 25} 68 {y + 19}" stroke="{INK}" stroke-width="2.6" fill="none"/>',
        "rocket": _path(f"M40 {y + 16}L24 {y + 38}L44 {y + 32}ZM70 {y + 16}L86 {y + 38}L66 {y + 32}Z", "#ffd65c") + _path(f"M55 {y - 46}C36 {y - 26} 36 {y + 8} 42 {y + 34}L68 {y + 34}C74 {y + 8} 74 {y - 26} 55 {y - 46}Z", b) + _path(_heart(55, y - 8, 10), WHITE) + _path(f"M46 {y + 35}L55 {y + 52}L64 {y + 35}Z", "#ffb52e"),
        "sun": "".join(_path(f"M{55 + math.cos(t - .16) * 27:.1f} {y + math.sin(t - .16) * 27:.1f}L{55 + math.cos(t) * 44:.1f} {y + math.sin(t) * 44:.1f}L{55 + math.cos(t + .16) * 27:.1f} {y + math.sin(t + .16) * 27:.1f}Z", b) for t in (i * math.tau / 10 for i in range(10))) + _dot(55, y, 25, "#ffd65c") + _dot(47, y - 3, 2.8, INK, PLAIN) + _dot(63, y - 3, 2.8, INK, PLAIN) + f'<path d="M47 {y + 7}Q55 {y + 14} 63 {y + 7}" stroke="{INK}" stroke-width="2.8" fill="none"/>',
        "bee": f'<path d="M20 {y + 34}Q30 {y + 8} 46 {y + 20}" stroke="{WHITE}" stroke-width="3" fill="none"/>' + f'<ellipse cx="54" cy="{y - 22}" rx="13" ry="20" fill="#e8f6ff"/><ellipse cx="72" cy="{y - 18}" rx="12" ry="18" fill="#e8f6ff"/>' + f'<ellipse cx="62" cy="{y + 6}" rx="27" ry="19" fill="#ffd65c"/>' + _path(f"M54 {y - 12}L62 {y - 13}L62 {y + 25}L54 {y + 24}ZM70 {y - 12}L78 {y - 8}L78 {y + 20}L70 {y + 24}Z", INK, PLAIN) + _dot(44, y + 2, 3, INK, PLAIN),
    }[shape] + words)


def envelope() -> str:
    """The red one, for the lunar new year."""
    return _svg(110, 140, _rect(0, 0, 110, 140, "#d8343e", 5) + _path("M0 0L110 0L110 26Q55 52 0 26Z", "#b8242e") + _dot(55, 42, 13, "#ffd65c") + _flower(55, 88, 24, "#ffd65c", "#fff3c0") + _rect(14, 122, 82, 6, "#ffd65c", 3, PLAIN))


# ---- eggs, 100 by 130 -------------------------------------------------------------------------------
def egg(shape: str, a: str, b: str, c: str = WHITE) -> str:
    band = lambda y, h, col: f'<path d="M0 {y}Q50 {y + 14} 100 {y}L100 {y + h}Q50 {y + h + 14} 0 {y + h}Z" fill="{col}" stroke="none"/>'
    zig = lambda y, col: '<path d="M' + "L".join(f"{x} {y + (0 if i % 2 else 13)}" for i, x in enumerate(range(-4, 112, 12))) + f'" stroke="{col}" stroke-width="6" fill="none"/>'
    spots = [(24, 34), (54, 26), (78, 42), (38, 58), (66, 66), (18, 74), (90, 76), (46, 90), (76, 98), (24, 104), (56, 116)]
    return _svg(100, 130, _rect(-2, -2, 104, 134, a, 0, PLAIN) + {
        "plain": "", "stripes": band(26, 14, b) + band(56, 14, c) + band(86, 14, b), "zigzag": zig(28, b) + zig(56, c) + zig(84, b),
        "dots": "".join(_dot(x, y, 7 if i % 2 else 5, (b, c)[i % 2], PLAIN) for i, (x, y) in enumerate(spots)),
        "stars": "".join(_path(_star(x, y, 11 if i % 2 else 8), (b, c)[i % 2], PLAIN) for i, (x, y) in enumerate(spots)),
        "hearts": "".join(_path(_heart(x, y, 10 if i % 2 else 7), (b, c)[i % 2], PLAIN) for i, (x, y) in enumerate(spots)),
        "flowers": "".join(_flower(x, y, 12, (b, c)[i % 2], "#ffd65c").replace("/>", PLAIN + "/>") for i, (x, y) in enumerate(spots[::2])),
        "waves": "".join(f'<path d="M-4 {y}Q9 {y - 12} 22 {y}T48 {y}T74 {y}T100 {y}T126 {y}" stroke="{(b, c)[i % 2]}" stroke-width="6" fill="none"/>' for i, y in enumerate((28, 48, 68, 88, 108))),
        "check": "".join(_rect(x, y, 17, 16, b, 0, PLAIN) for i, y in enumerate(range(18, 116, 16)) for x in range(-1 + 17 * (i % 2), 101, 34)),
    }[shape])


# ---- pumpkin faces, 200 by 150: what is drawn is cut out ------------------------------------------------
def pumpkin(shape: str, *_: str) -> str:
    grin = "M46 88Q100 128 154 88Q146 128 100 134Q54 128 46 88Z"
    return _svg(200, 150, "".join(_path(d, "#ffd65c") for d in {
        "happy": ("M50 66Q66 36 82 66Q66 56 50 66Z", "M118 66Q134 36 150 66Q134 56 118 66Z", grin),
        "spooky": ("M44 42L84 62L56 74Z", "M156 42L116 62L144 74Z", "M94 82L100 70L106 82Z", "M38 92L56 100L66 90L80 104L92 92L104 106L116 92L128 104L140 90L148 100L164 92Q148 134 100 136Q52 134 38 92Z"),
        "sleepy": ("M46 60Q64 76 84 60Q64 86 46 60Z", "M116 60Q136 76 154 60Q136 86 116 60Z", "M90 104Q100 90 110 104Q110 122 100 122Q90 122 90 104Z", "M150 18L172 18L156 34L174 34L170 40L146 40L162 24L150 24Z"),
        "smug": ("M48 58L84 56Q78 74 62 74Q50 72 48 58Z", "M116 56L152 58Q150 72 138 74Q122 74 116 56Z", "M62 102Q104 118 146 88Q136 128 100 124Q74 122 62 102Z"),
        "cat": ("M50 42Q74 46 80 70Q56 72 50 42Z", "M150 42Q126 46 120 70Q144 72 150 42Z", "M92 82L108 82L100 92Z", "M62 104Q82 118 100 100Q118 118 138 104Q124 132 100 116Q76 132 62 104Z", "M22 84L46 88L46 92ZM178 84L154 88L154 92ZM24 104L46 98L46 102ZM176 104L154 98L154 102Z"),
        "surprised": ("M66 40A17 20 0 1 0 66.1 40Z", "M134 40A17 20 0 1 0 134.1 40Z", "M100 88A19 22 0 1 0 100.1 88Z"),
        "vampire": ("M46 48L84 60Q72 78 56 72Z", "M154 48L116 60Q128 78 144 72Z", "M48 94Q100 112 152 94Q142 122 126 120L120 136L112 120L88 120L80 136L74 120Q58 122 48 94Z"),
        "hearts": (_heart(64, 58, 21), _heart(136, 58, 21), grin),
    }[shape]))


SHAPES: dict[str, tuple[str, ...]] = {
    "ornament": ("ball", "star", "bell", "heart", "moon", "snowflake", "fish", "bird", "gingerbread", "candy_cane", "rocket", "house"),
    "card": ("heart", "hearts", "flower", "star", "letter", "cat", "rocket", "sun", "bee"),
    "egg": ("stripes", "dots", "stars", "zigzag", "flowers", "hearts", "waves", "check", "plain"),
    "pumpkin": ("happy", "spooky", "sleepy", "smug", "cat", "surprised", "vampire", "hearts"),
}
# A card for what: which fronts lie on the table, and on which paper.
FRONTS: dict[str, tuple[str, ...]] = {
    "valentine": SHAPES["card"], "christmas": ("tree", "candle", "bell", "star", "snowman", "bird", "snowflake", "gingerbread", "house", "candy_cane", "letter"),
    "birthday": ("cake", "balloons", "star", "flower", "sun", "cat", "rocket", "bee", "moon"), "card": ("flower", "star", "letter", "cat", "rocket", "sun", "bee", "moon", "bird"),
}
PAPER = {"christmas": ("#2f6b4f", "#1f3d66", "#b8343e", "#cfe8fb", "#ffe9a8", "#d5efcf")}
GAY = {"ornament": ("#d8434a", "#ffd65c", "#5aa6e8", "#7cc7a4", "#c9b0ec", "#ff9db0", "#fffefa"), "card": ("#ffd3dc", "#ffe9a8", "#cfe8fb", "#d5efcf", "#e4d8fb", "#ff8fa0"), "egg": ("#ffb3c8", "#ffe28a", "#a8dcf8", "#bfe8b0", "#d4c2f6", "#ffc4a0"), "pumpkin": ("#ee7c33",)}


def cut(kind: str, shape: str | None = None, colors: list[str] | None = None, front: str = "", rng: random.Random | None = None, occasion: str = "") -> tuple[str, str]:
    """(which shape it became, its SVG). What nobody chose is left to chance."""
    rng = rng or random.Random(); said = (shape or "").strip().lower().replace(" ", "_").replace("-", "_")
    here = FRONTS.get(occasion, SHAPES[kind]); known = here + tuple(s for s in SHAPES[kind] + GREETING + HUNG if s not in here) if kind == "card" else here
    near = next((s for s in known if s == said), None) or next((s for s in known if said and (s in said or said in s)), None)
    if said and not near: raise KeyError(shape)
    shape = near or rng.choice(here); col = list(colors or [])
    for c in rng.sample(GAY[kind], len(GAY[kind])):
        if len(col) < 3 and c not in col: col.append(c)
    if kind == "card" and not colors: a = rng.choice(PAPER.get(occasion, GAY["card"][:5])); col = [a, (WHITE if _dim(a) else "#5aa6e8") if shape == "snowflake" else "#ffb52e" if shape in ("sun", "moon", "star") and a != "#ffe9a8" else "#5aa6e8" if a == "#b8343e" else "#d8434a"]
    draw = {"ornament": lambda: ornament(shape, *col[:2]), "card": lambda: card(shape, *col[:2], front), "egg": lambda: egg(shape, *(col + [WHITE])[:3]), "pumpkin": lambda: pumpkin(shape)}
    return shape, draw[kind]()
