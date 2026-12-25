"""Drawings by hand.

Every mind aboard can write SVG, so that is how the crew draws things for the ship: a lamp
for the wall, a hat, a whole dress. What comes in is taken apart here, and only plain shapes,
lines, letters and colours go on. The page draws those again with the ship's own crayon, so a
thing somebody made on a Tuesday looks as if it had always been aboard.
"""

from __future__ import annotations

import colorsys
import itertools
import math
import re
import xml.etree.ElementTree as ET
from typing import Any, Iterator

LIMIT, SHAPES, LONG = 80_000, 120, 6_000        # characters in all, shapes, characters in one path
STEPS, RULES = 3_000, 300                       # how often <use> and groups may be gone through, and how many selectors a <style> may have
INK = "#1b1a22"
Matrix = tuple[float, float, float, float, float, float]
STILL: Matrix = (1, 0, 0, 1, 0, 0)

# The ship's own crayons, by the words people use for them. In an SVG the names of CSS go first.
WORDS = {"white": "#fffefa", "black": "#26242e", "grey": "#9a98a6", "gray": "#9a98a6", "silver": "#d9d6e0", "red": "#d8434a", "crimson": "#a8283a", "pink": "#ff9db0", "rose": "#e87f9a", "orange": "#ee7c33", "amber": "#f0a030", "gold": "#e6b34a",
         "yellow": "#ffd65c", "cream": "#fbf0d6", "beige": "#e0cda4", "brown": "#8a5a3a", "green": "#4aa365", "olive": "#5a7a48", "mint": "#a7e6b0", "teal": "#2fa4b8", "cyan": "#3fd0e6", "turquoise": "#2fc9b8", "sky": "#8fd0ff", "blue": "#3f74e0",
         "navy": "#28396b", "indigo": "#3b3a8f", "purple": "#7c5bc9", "violet": "#8a6fd0", "lavender": "#cfc0f0", "magenta": "#e754b4", "lilac": "#c9b0ec", "maroon": "#7d2130", "peach": "#ffc4a0", "midnight": "#22264d", "skin": "#ffe9dc"}
NAMES = dict(p.split(":") for p in """aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc bisque:ffe4c4 black:000000 blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a
burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e coral:ff7f50 cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b darkcyan:008b8b darkgoldenrod:b8860b darkgray:a9a9a9 darkgreen:006400
darkgrey:a9a9a9 darkkhaki:bdb76b darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 darkorchid:9932cc darkred:8b0000 darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b darkslategray:2f4f4f darkslategrey:2f4f4f
darkturquoise:00ced1 darkviolet:9400d3 deeppink:ff1493 deepskyblue:00bfff dimgray:696969 dimgrey:696969 dodgerblue:1e90ff firebrick:b22222 floralwhite:fffaf0 forestgreen:228b22 fuchsia:ff00ff gainsboro:dcdcdc ghostwhite:f8f8ff
gold:ffd700 goldenrod:daa520 gray:808080 green:008000 greenyellow:adff2f grey:808080 honeydew:f0fff0 hotpink:ff69b4 indianred:cd5c5c indigo:4b0082 ivory:fffff0 khaki:f0e68c lavender:e6e6fa lavenderblush:fff0f5 lawngreen:7cfc00
lemonchiffon:fffacd lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff lightgoldenrodyellow:fafad2 lightgray:d3d3d3 lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1 lightsalmon:ffa07a lightseagreen:20b2aa lightskyblue:87cefa
lightslategray:778899 lightslategrey:778899 lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32 linen:faf0e6 magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa mediumblue:0000cd mediumorchid:ba55d3
mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee mediumspringgreen:00fa9a mediumturquoise:48d1cc mediumvioletred:c71585 midnightblue:191970 mintcream:f5fffa mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead
navy:000080 oldlace:fdf5e6 olive:808000 olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 papayawhip:ffefd5 peachpuff:ffdab9 peru:cd853f
pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 rebeccapurple:663399 red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 salmon:fa8072 sandybrown:f4a460 seagreen:2e8b57 seashell:fff5ee sienna:a0522d
silver:c0c0c0 skyblue:87ceeb slateblue:6a5acd slategray:708090 slategrey:708090 snow:fffafa springgreen:00ff7f steelblue:4682b4 tan:d2b48c teal:008080 thistle:d8bfd8 tomato:ff6347 turquoise:40e0d0 violet:ee82ee wheat:f5deb3
white:ffffff whitesmoke:f5f5f5 yellow:ffff00 yellowgreen:9acd32""".split())

NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
TOKEN = re.compile(rf"\s*,?\s*(?:([MmLlHhVvCcSsQqTtAaZz])|({NUMBER.pattern}))")
TAKES = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7, "z": 0}
STYLE = ("fill", "stroke", "stroke-width", "opacity", "fill-opacity", "stroke-opacity", "display", "visibility", "font-size", "text-anchor")


class NotADrawing(ValueError):
    """The text is a sentence for whoever drew it."""


def read(text: str) -> dict[str, Any]:
    """SVG → {"ops": [...], "bounds": [x, y, w, h], "box": [x, y, w, h] | None}.

    An op is {d, f?, s?, w?, m?, o?, z?}: path, fill, line colour, line width, matrix, thinness;
    or {t, x, y, h, a, s, m?}: letters. `s` missing means the usual dark outline, None means none.
    `z` is how small such an outlined shape is, so that a badge is not drowned in its own outline.
    """
    if len(text) > LIMIT: raise NotADrawing(f"That drawing is {len(text):,} characters long. The crayon manages {LIMIT:,}.")
    a, b = text.find("<svg"), text.rfind("</svg>")
    if a < 0 or b < a: raise NotADrawing("That is not an SVG drawing. It should begin with <svg and end with </svg>.")
    text = re.sub(r"\bxlink:href", "href", text[a:b + 6])
    if "<!" in text.replace("<!--", "").replace("<![CDATA[", ""): raise NotADrawing("Leave out the <! declarations; plain SVG is enough.")
    try: root = ET.fromstring(text)
    except ET.ParseError as e:
        line, col = e.position
        raise NotADrawing(f"The SVG breaks off at line {line}, column {col}: {str(e).split(':')[0]}. Near: {(text.splitlines()[line - 1:line] or [''])[0][max(0, col - 40):col + 20]!r}") from None
    ids = {e.get("id"): e for e in root.iter() if e.get("id")}
    rules = (rule.rpartition("{") for css in root.iter() if _tag(css) == "style" for rule in (css.text or "").split("}"))
    sheet = [(sel.strip(), _pairs(body)) for head, _, body in itertools.islice(rules, RULES) for sel in head.rpartition("{")[2].split(",")[:20] if sel.strip()][:RULES]
    ops, points = [], []
    for op, seen in _walk(root, {}, STILL, ids, sheet, itertools.count(), 0):
        if len(ops) == SHAPES: raise NotADrawing(f"That is more than {SHAPES} shapes. Things aboard are drawn with a fat crayon: fewer, bigger shapes look better.")
        ops.append(op); points += seen
        if "f" in op and "s" not in op and seen and (z := min(max(p[i] for p in seen) - min(p[i] for p in seen) for i in (0, 1))) > .1: op["z"] = round(z, 1)
    if not ops or not points: raise NotADrawing("There is nothing to see in that drawing. Use path, rect, circle, ellipse, line, polyline, polygon, text or g, with plain colours.")
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    bounds = [round(v, 1) for v in (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))]
    if not all(math.isfinite(v) and abs(v) < 1e5 for v in bounds): raise NotADrawing("Some of the numbers in that drawing are far too big.")
    view = [float(n) for n in NUMBER.findall(root.get("viewBox") or "")]
    return {"ops": ops, "bounds": bounds, "box": view if len(view) == 4 and view[2] > 0 and view[3] > 0 else None}


# ---- elements -------------------------------------------------------------------------
def _tag(e) -> str: return e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""
def _pairs(css: str) -> dict[str, str]: return {k.strip(): v.strip().removesuffix("!important").strip() for k, _, v in (p.partition(":") for p in css.split(";")) if v}


def _style(e, above: dict[str, str], sheet) -> dict[str, str]:
    tag, own = _tag(e), {}
    names = {tag, "#" + (e.get("id") or ""), *("." + c for c in (e.get("class") or "").split())}
    own.update({k: v for k in STYLE if (v := e.get(k)) is not None})
    for sel, pairs in sheet:
        if sel in names or sel.replace(tag, "", 1) in names and sel.startswith(tag): own.update(pairs)
    own.update(_pairs(e.get("style") or ""))
    thin = float(_num(own.pop("opacity", 1), 1)) * float(above.get("thin", 1))
    return {**above, **{k: v for k, v in own.items() if k in STYLE and v != "inherit"}, "thin": thin, "outlined": above.get("outlined") or "stroke" in own}


def _walk(e, above, m: Matrix, ids, sheet, steps, deep: int) -> Iterator[tuple[dict, list]]:
    if next(steps) > STEPS: raise NotADrawing("That drawing repeats itself far too often. Use fewer <use> and fewer groups.")
    tag = _tag(e)
    if deep > 24 or tag in ("defs", "symbol", "clipPath", "mask", "pattern", "marker", "style", "script", "title", "desc", "metadata", "foreignObject", "image", "filter", "linearGradient", "radialGradient", "animate", "animateTransform"): return
    st = _style(e, above, sheet)
    if st.get("display") == "none" or st.get("visibility") == "hidden": return
    m = _mul(m, _matrix(e.get("transform") or ""))
    if tag in ("svg", "g", "a", "switch"):
        if tag == "svg" and deep: m = _mul(m, (1, 0, 0, 1, _num(e.get("x")), _num(e.get("y"))))
        for child in e: yield from _walk(child, st, m, ids, sheet, steps, deep + 1)
        return
    if tag == "use":
        target = ids.get((e.get("href") or "").lstrip("#"))
        if target is not None and target is not e:
            m = _mul(m, (1, 0, 0, 1, _num(e.get("x")), _num(e.get("y"))))
            for child in (target if _tag(target) == "symbol" else [target]): yield from _walk(child, st, m, ids, sheet, steps, deep + 6)
        return
    if tag == "text": yield from _letters(e, st, m, ids); return
    d = _path(e, tag)
    if not d: return
    op: dict[str, Any] = {"d": d}
    fill = None if tag == "line" else colour(st.get("fill", INK), ids)
    line, thin, faint = colour(st["stroke"], ids) if "stroke" in st else None, st["thin"], st["thin"] * _num(st.get("fill-opacity", 1), 1)
    if fill and faint > .12:
        op["f"] = fill
        if faint < .75: op["o"] = round(faint, 2)
    if line and thin * _num(st.get("stroke-opacity", 1), 1) > .12: op["s"], op["w"] = line, round(max(.3, min(40, _num(st.get("stroke-width", 1), 1) * _size(m))), 2)
    elif st.get("outlined") or "o" in op: op["s"] = None
    if "f" not in op and not op.get("s"): return
    if m != STILL: op["m"] = [round(v, 4) for v in m]
    yield op, [_at(m, p) for p in points(d)]


def _path(e, tag: str) -> str:
    n = lambda k, other=0.0: _num(e.get(k), other)
    if tag == "path":
        d = " ".join((e.get("d") or "").split())
        if len(d) > LONG: raise NotADrawing(f"One path is {len(d):,} characters long. {LONG:,} is the most; draw it more simply.")
        return d
    if tag == "rect":
        x, y, w, h = n("x"), n("y"), n("width"), n("height"); r = min(max(n("rx"), n("ry")), w / 2, h / 2)
        if w <= 0 or h <= 0: return ""
        return f"M{x:g} {y:g}h{w:g}v{h:g}h{-w:g}z" if r <= 0 else f"M{x + r:g} {y:g}h{w - 2 * r:g}a{r:g} {r:g} 0 0 1 {r:g} {r:g}v{h - 2 * r:g}a{r:g} {r:g} 0 0 1 {-r:g} {r:g}h{2 * r - w:g}a{r:g} {r:g} 0 0 1 {-r:g} {-r:g}v{2 * r - h:g}a{r:g} {r:g} 0 0 1 {r:g} {-r:g}z"
    if tag in ("circle", "ellipse"):
        cx, cy = n("cx"), n("cy"); rx, ry = (n("r"), n("r")) if tag == "circle" else (n("rx"), n("ry"))
        return f"M{cx - rx:g} {cy:g}a{rx:g} {ry:g} 0 1 0 {2 * rx:g} 0a{rx:g} {ry:g} 0 1 0 {-2 * rx:g} 0z" if rx > 0 and ry > 0 else ""
    if tag == "line": return f"M{n('x1'):g} {n('y1'):g}L{n('x2'):g} {n('y2'):g}"
    if tag in ("polyline", "polygon"):
        v = NUMBER.findall(e.get("points") or "")[:2000]
        return "M" + "L".join(f"{v[i]} {v[i + 1]}" for i in range(0, len(v) - 1, 2)) + ("z" if tag == "polygon" else "") if len(v) >= 4 else ""
    return ""


def _letters(e, st, m: Matrix, ids) -> Iterator[tuple[dict, list]]:
    text = " ".join("".join(e.itertext()).split())[:40]
    if not text: return
    size, x, y = _num(st.get("font-size", 16), 16), _num(e.get("x")), _num(e.get("y"))
    at = {"middle": .5, "end": 1}.get(st.get("text-anchor", ""), 0)
    op = {"t": text, "x": x, "y": round(y - size * .36, 2), "h": round(size * .72, 2), "a": at, "s": colour(st.get("fill", INK), ids) or INK}
    if m != STILL: op["m"] = [round(v, 4) for v in m]
    w = len(text) * size * .7
    yield op, [_at(m, (x - w * at, y - size * .72)), _at(m, (x + w * (1 - at), y))]


# ---- numbers, colours, matrices ------------------------------------------------------------
def _num(v, other: float = 0.0) -> float:
    if isinstance(v, (int, float)): return float(v)
    m = NUMBER.match((v or "").strip())
    return (float(m[0]) / 100 if (v or "").strip().endswith("%") else float(m[0])) if m else other


def colour(v: str, ids: dict | None = None) -> str | None:
    """Any way of writing a colour → '#rrggbb'. None for no colour at all."""
    v = v.strip().lower()
    if v in ("none", "transparent", ""): return None
    if v == "currentcolor": return INK
    if m := re.match(r"url\(['\"]?#([^'\")]+)", v):                       # a gradient becomes its middle colour
        grad = next((e for k, e in (ids or {}).items() if k and k.lower() == m[1]), None)
        stops = [c for s in (grad.iter() if grad is not None else ()) if _tag(s) == "stop" and (c := colour(_pairs(s.get("style") or "").get("stop-color") or s.get("stop-color") or "none"))]
        return stops[len(stops) // 2] if stops else "#c9c7d0"
    if re.fullmatch(r"#[0-9a-f]{3,8}", v): return "#" + "".join(c * 2 for c in v[1:4]) if len(v) < 6 else v[:7] if len(v) >= 7 else INK
    if m := re.match(r"rgba?\(([^)]*)\)", v):
        parts = [p for p in re.split(r"[\s,/]+", m[1].strip()) if p]
        if len(parts) >= 3: return None if len(parts) > 3 and _num(parts[3], 1) < .12 else "#" + "".join(f"{max(0, min(255, round(_num(p) * (255 if p.endswith('%') else 1)))):02x}" for p in parts[:3])
    if m := re.match(r"hsla?\(([^)]*)\)", v):
        parts = [p for p in re.split(r"[\s,/]+", m[1].strip()) if p]
        if len(parts) >= 3: return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(_num(parts[0]) % 360 / 360, max(0, min(1, _num(parts[2]))), max(0, min(1, _num(parts[1])))))
    if (name := re.sub(r"[\s_-]", "", v)) in NAMES: return "#" + NAMES[name]                     # "light blue" as well
    return next((WORDS[w] for w in reversed(re.findall(r"[a-z]+", v)) if w in WORDS), INK)


def _mul(p: Matrix, q: Matrix) -> Matrix:
    a, b, c, d, e, f = p; g, h, i, j, k, l = q
    return (a * g + c * h, b * g + d * h, a * i + c * j, b * i + d * j, a * k + c * l + e, b * k + d * l + f)


def _at(m: Matrix, p: tuple[float, float]) -> tuple[float, float]: return m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]
def _size(m: Matrix) -> float: return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


def _matrix(text: str) -> Matrix:
    out = STILL
    for name, inside in re.findall(r"\b(\w+)\s*\(([^()]*)\)", text)[:20]:
        v = [float(n) for n in NUMBER.findall(inside)]
        if not v: continue
        if name == "translate": q = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale": q = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate":
            s, c = math.sin(math.radians(v[0])), math.cos(math.radians(v[0])); x, y = v[1:3] if len(v) > 2 else (0, 0)
            q = _mul(_mul((1, 0, 0, 1, x, y), (c, s, -s, c, 0, 0)), (1, 0, 0, 1, -x, -y))
        elif name == "skewX": q = (1, 0, math.tan(math.radians(v[0])), 1, 0, 0)
        elif name == "skewY": q = (1, math.tan(math.radians(v[0])), 0, 1, 0, 0)
        elif name == "matrix" and len(v) == 6: q = tuple(v)
        else: continue
        out = _mul(out, q)
    return out


def _arc(x0: float, y0: float, rx: float, ry: float, turn: float, large: bool, sweep: bool, x1: float, y1: float) -> list[tuple[float, float]]:
    """Points along an arc, with its outermost ones, from the two ends that SVG writes down (SVG 1.1, F.6.5)."""
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry or (x0, y0) == (x1, y1): return []
    c, s, a, b = math.cos(math.radians(turn)), math.sin(math.radians(turn)), (x0 - x1) / 2, (y0 - y1) / 2; a, b = c * a + s * b, c * b - s * a
    grow = max(1, math.hypot(a / rx, b / ry)); rx, ry = rx * grow, ry * grow
    k = math.sqrt(max(0, (rx * ry) ** 2 / ((rx * b) ** 2 + (ry * a) ** 2) - 1)) * (-1 if large == sweep else 1); u, v = k * rx * b / ry, -k * ry * a / rx
    t = math.atan2((b - v) / ry, (a - u) / rx); d = math.atan2((-b - v) / ry, (-a - u) / rx) - t; d += math.tau if sweep and d < 0 else -math.tau if not sweep and d > 0 else 0
    at = [t + d * i / 8 for i in range(1, 8)] + [q * math.pi / 2 for q in range(-8, 9) if min(t, t + d) < q * math.pi / 2 < max(t, t + d)]
    return [((x0 + x1) / 2 + c * (u + rx * math.cos(q)) - s * (v + ry * math.sin(q)), (y0 + y1) / 2 + s * (u + rx * math.cos(q)) + c * (v + ry * math.sin(q))) for q in at]


def points(d: str) -> list[tuple[float, float]]:
    """Every point a path mentions. Curves stay inside their points, so this is enough to measure it."""
    at, tokens = 0, []
    while at < len(d.rstrip()):
        m = TOKEN.match(d, at)
        if not m: raise NotADrawing(f"A path has something in it that is neither a letter nor a number: {d[at:at + 24]!r}")
        tokens.append(m[1] or float(m[2])); at = m.end()
    if not tokens or tokens[0] not in ("M", "m"): raise NotADrawing("Every path begins with M and a point.")
    out, i, x, y, sx, sy, cmd = [], 0, 0.0, 0.0, 0.0, 0.0, "M"
    while i < len(tokens):
        if isinstance(tokens[i], str): cmd = tokens[i]; i += 1
        elif cmd in "Zz": raise NotADrawing("A path goes on with numbers after z. Begin the next piece with M.")
        k, n, rel = cmd.lower(), TAKES[cmd.lower()], cmd.islower()
        if k == "z": x, y = sx, sy; continue
        v = tokens[i:i + n]; i += n
        if len(v) < n or any(isinstance(q, str) for q in v): raise NotADrawing(f"In a path, {cmd} needs {n} numbers. Near: {d[max(0, len(d) // 2 - 20):len(d) // 2 + 20]!r}" if len(d) < 60 else f"In a path, a {cmd} has fewer than its {n} numbers.")
        if k == "h": x = v[0] + (x if rel else 0)
        elif k == "v": y = v[0] + (y if rel else 0)
        elif k == "a":
            nx, ny = v[5] + (x if rel else 0), v[6] + (y if rel else 0); out += _arc(x, y, *v[:3], bool(v[3]), bool(v[4]), nx, ny)
            x, y = nx, ny
        else:
            pairs = [(v[j] + (x if rel else 0), v[j + 1] + (y if rel else 0)) for j in range(0, n, 2)]
            out += pairs[:-1]; x, y = pairs[-1]
            if k == "m": sx, sy, cmd = x, y, "l" if rel else "L"
        out.append((x, y))
    return out
