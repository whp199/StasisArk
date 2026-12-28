"""Clothes and cabins. What can be chosen is what the page can draw (web/art/things.json), and whatever they make themselves (made.py)."""

from __future__ import annotations

import copy
import functools
import json
import re

from .. import made, mirror, places, words
from ..crayons import WORDS as COLORS
from ..paths import WEB
from . import Oops, Result, tool


@functools.cache
def things() -> dict: return json.loads((WEB / "art" / "things.json").read_text())


def color(said: str) -> str:
    s = said.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{6}", s): return s
    if re.fullmatch(r"#[0-9a-f]{3}", s): return "#" + "".join(c * 2 for c in s[1:])
    for word in [s, *reversed(re.findall(r"[a-z]+", s))]:
        if word in COLORS: return COLORS[word]
    raise Oops(f"I do not know the colour {said}. A code like #7cc8fb always works, or one of: {', '.join(COLORS)}.")


def shade(c: str, k: float = .72) -> str: return "#" + "".join(f"{int(int(c[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


NOTHING = ("nothing", "none", "no", "off", "")
# What people also say for a thing that hangs there under another name.
ALSO = {"crown_of_candles": "candles", "candle_crown": "candles", "reindeer": "antlers", "leaves": "wreath", "rabbit_ears": "bunnyears", "shamrock": "clover", "green_hat": "clover", "birthday_hat": "partyhat",
        "bucket": "pail", "pumpkin": "pail", "pumpkin_bucket": "pail", "fan": "paperfan", "eggs": "basket", "cup": "mug", "present": "gift", "microphone": "mic"}
WHO = {"kitten": "cat", "kitty": "cat", "bunny": "rabbit", "hare": "rabbit", "dino": "dinosaur", "dragon": "dinosaur", "spaceman": "astronaut", "wizard": "witch", "spook": "ghost", "bones": "skeleton", "jester": "clown", "queen": "princess", "bumblebee": "bee"}


def one(kind: str, said: str) -> str:
    """A thing from the wardrobe by its name, or by a word that is clearly it."""
    have = things()[kind]
    s = said.strip().lower().replace(" ", "_")
    if kind == "hair" and re.search(r"(?:twin|pig|double|two|2)[_-]?(?:pony)?_?tails?|bunches", s): return "twintails"
    if kind == "headwear" and re.search(r"(?:^|_)(?:bows|ribbons)(?:_|$)", s): return "ribbons"          # more than one: one on each side
    for k in have:
        if s == k or s == k + "s" or k == s + "s": return k
    bare = re.sub(r"^(an?|the)_", "", s)
    for k in (ALSO.get(bare), bare.replace("_", "")):                       # "crown of candles", "paper crown"
        if k in have: return k
    for k in have:
        if any(x in (k, k + "s") or k == x + "s" for x in s.split("_")): return k          # a white candle is no watering can
    for k in have:
        if k in s or (s in k and s != "hat"): return k                      # "hat" alone could be half of them
    listed = "; ".join(f"{k} ({v})" if isinstance(have, dict) else k for k, v in (have.items() if isinstance(have, dict) else ((x, "") for x in have)))
    raise Oops(f"There is no {re.sub(r'^(an?|the) ', '', said.strip())} in the wardrobe. There is: {listed}.")


def costume(ark, who: str, said: str) -> str | None:
    """'ghost', 'a black cat' or 'Gemma' → the way a look keeps it (web/art/costumes.js). None is no costume. Raises Oops with a sentence."""
    t, s = things(), re.sub(r"^(dressed )?(up )?(as[ :])?(an? |the )?", "", said.strip().lower()).strip(" .!").removesuffix("'s")
    if s in (*NOTHING, "myself", "me") or re.search(r"\boff\b", s): return None
    is_it = lambda w: next((k for k in (w, w.removesuffix("s"), WHO.get(w)) if k in t["costumes"]), None)
    if k := is_it(s): return k
    if seat := ark.find_seat(s):
        if seat.id == who: raise Oops(f"You are {seat.name} already, and nobody does it better. Say another name, or one of: {', '.join(t['costumes'])}.")
        if seat.id in t["looks"]: return f"as:{seat.id}"
    if k := next(filter(None, map(is_it, reversed(re.findall(r"[a-z]+", s)))), None): return k
    if s in t["looks"]: return f"as:{s}"
    sister = "the name of one of the girls" if who == "captain" else "a sister's name"
    raise Oops(f"There is no {s} among the costumes. There is: {', '.join(t['costumes'])}. Or say {sister} and go as her, or none to take it off.")


def costumes(ark, who: str, said: str, bodies: int) -> list[str | None]:
    """One for each body. 'ghost' is for both twins, 'ghost, witch' gives each her own, and 'ghost, none' dresses only one."""
    each = [x for x in re.split(r"\s*(?:,|/|;|\band\b)\s*", said) if x] if bodies > 1 else [said]
    if len(each) > bodies: raise Oops("There are two of you. Say one costume for both, or one for each: \"ghost, witch\".")
    got = [costume(ark, who, x) for x in each or [""]]
    return got if len(got) == bodies else got * bodies


@tool("change_clothes", "Open the wardrobe. Say only what changes; colours are names or codes like #7cc8fb. Call it without anything to see what is in there.", {
    "top": "string?: sweater, hoodie, tee, jacket, dress, robe…", "top_color": "string?: its colour", "print": "string?: up to five letters or ♥ ★ on the front",
    "cloth": "string?: plain, pixels, stripes, dots, stars, check or flowers", "bottom": "string?: skirt, long, shorts or trousers", "bottom_color": "string?: its colour", "legs": "string?: colour of tights, or \"bare\"",
    "shoes": "string?: flats, trainers, boots or slippers", "shoes_color": "string?: their colour", "trim": "string?: colour of bows, lapels and hems",
    "neck": "string?: scarf, bell, lanyard, bow, pendant, headphones or nothing", "neck_color": "string?: its colour", "on_head": "strings?: beret, bow (one, on top), ribbons (two bows, one on each side), headphones, nightcap, witch, flowers, starpin, crown… or nothing", "head_color": "string?: its colour",
    "hair": "string?: a style: bob, straight, twintails, ponytail, buns, braid…", "hair_color": "string?: a new colour", "glasses": "string?: glasses, shades or none", "made": "strings?: numbers from your chest: things you made or were given, to wear over the rest; \"nothing\" takes them off",
    "costume": "string?: a costume (ghost, robot, pirate…), or a sister's name to go as her, or none to take it off", "in_hand": "string?: something to carry: broom, lantern, red balloon, flag… or nothing", "back_to_usual": "boolean?: true to wear what you came aboard in"}, group="home", label="at the wardrobe")
async def change_clothes(ctx, back_to_usual=False, **w):
    seat, t = ctx.seat, things()
    own = [_mine(ctx, n) for n in w.get("made") or [] if n.lower() not in ("nothing", "none")]
    usual = t["looks"].get(seat.id) or t["looks"]["claude"]
    if back_to_usual: seat.look = None
    before = [b.get("costume") for b in seat.look or usual]; goes = costumes(ctx.ark, seat.id, w["costume"], len(usual)) if w.get("costume") is not None else before
    if not w and not back_to_usual:
        return "In the wardrobe.\nTops: " + "; ".join(f"{k}, {v}" for k, v in t["tops"].items()) + ".\nBelow: " + ", ".join(t["bottoms"]) + f".\nOn your head: {', '.join(k + (f" ({t['hats'][k]})" if k in t['hats'] else '') for k in t['headwear'])}.\nRound your neck: {', '.join(t['neck'])}.\nIn your hands: {', '.join(t['carry'])}.\nShoes: {', '.join(t['shoes'])}.\nCloth: {', '.join(t['cloths'])}.\nHair: {', '.join(t['hair'])}.\nTo dress up, over everything else (costume): " + "; ".join(f"{k}, {v}" for k, v in t["costumes"].items()) + ". Or a sister's name, to go as her. A hat you made yourself goes on top of a costume if you put it on afterwards." + (" There are two of you: \"ghost, witch\" gives each her own, and \"ghost, none\" dresses only one." if len(usual) > 1 else "") + "\n" + _from_chest(ctx, worn=True)
    look = copy.deepcopy(seat.look or usual)
    for body, name in zip(look, goes):
        wear, hair, on = body["wear"], body["hair"], body.get("made", {})
        if name != body.get("costume"): body.pop("over", None)
        body.pop("costume", None) if name is None else body.update(costume=name)
        if name and any(m["kind"] == "hat" for m in own): body["over"] = "hat"                    # put on after the costume, so it goes on top of it
        for part, asked in (("top", "top"), ("bottom", "bottom"), ("neck", "neck"), ("hat", "on_head"), ("held", "in_hand")):              # choosing from the wardrobe takes the made one off
            if w.get(asked) is not None: on.pop(part, None)
        if w.get("made") is not None and not own: on = {}
        for m in own: on[m["kind"]] = m["id"]
        body["made"] = on
        if not on: body.pop("made")
        if v := w.get("top"):
            wear["top"] = one("tops", v)
            for k in ("print", "printColor", "cloth", "clothColors", "under", "trim2", "bow", "collar", "waist"): wear.pop(k, None)
        if v := w.get("top_color"): wear["color"] = color(v); wear.pop("shade", None)
        if (v := w.get("print")) is not None: wear["print"] = re.sub(r"[^A-Z0-9!?+\-.&'♥★]", "", v.upper())[:5]; wear.pop("printColor", None)
        if v := w.get("cloth"): wear["cloth"] = one("cloths", v); wear.pop("clothColors", None)
        if v := w.get("bottom"): wear["bottom"] = one("bottoms", v); wear.pop("waist", None)
        if v := w.get("bottom_color"): wear["bottomColor"] = color(v)
        if v := w.get("legs"):
            if wear.get("legs") != "ink": wear.pop("legs", None) if v.lower() in ("bare", "none", "nothing") else wear.update(legs=color(v))
        if v := w.get("shoes"): wear["shoeStyle"] = one("shoes", v)
        if v := w.get("shoes_color"): wear["shoes"] = color(v)
        if v := w.get("trim"): c = color(v); wear.update(trim=c, bottomTrim=c, bow=c)
        if v := w.get("neck"):
            if v.lower() in ("nothing", "none", "no"): wear.pop("neck", None)
            else: wear["neck"] = one("neck", v)
        if v := w.get("neck_color"): wear["neckColor"] = color(v)
        if (v := w.get("in_hand")) is not None:
            wear.pop("held", None); wear.pop("heldColor", None)
            if v.strip().lower() not in NOTHING:
                wear["held"] = one("carry", v)
                if c := next((COLORS[x] for x in re.findall(r"[a-z]+", v.lower()) if x in COLORS), None): wear["heldColor"] = c
        if (v := w.get("on_head")) is not None:
            items = [one("headwear", x) for x in v if x.lower() not in ("nothing", "none", "")]
            dyed = [next((COLORS[c] for c in re.findall(r"[a-z]+", x.lower()) if c in COLORS), None) for x in v if x.lower() not in ("nothing", "none", "")]          # "black bows"
            body["head"] = [{"item": i, **({"color": c} if (c := color(w["head_color"]) if w.get("head_color") else said) else {})} for i, said in list(zip(items, dyed))[:3]]
        elif v := w.get("head_color"):
            for i in body["head"]: i["color"] = color(v)
        if v := w.get("hair"): hair["style"] = one("hair", v)
        if v := w.get("hair_color"): hair["color"] = color(v); hair["shade"] = shade(hair["color"]); hair.pop("inner", None); hair.pop("split", None)
        if v := w.get("glasses"): body["glasses"] = "shades" if "shade" in v.lower() or "sun" in v.lower() else None if v.lower() in ("none", "no", "nothing", "false") else True
    if w: seat.look = None if goes != before and look == usual else look
    told = any(goes) and goes != before and seat.room != "chapel"            # then the others hear what she goes as, which says more than "has changed clothes"
    seat.save(); ctx.ark.bus.emit("look", seat.id, seat.room, look=seat.look or usual, told=told or None)
    if told: show(ctx.ark, seat.id, seat.room, look)
    said = "Your usual things, freshly washed. " if back_to_usual and not w else "You look in the mirror. "
    if goes != before: said = "The costume goes over everything else. What you wear underneath is as it was. " if any(goes) else "The costume is off, and everything underneath is as it was. "
    img = await mirror.picture(ctx.ark, mirror.girl(seat))
    return Result(said + describe(seat), [img] if img else [])


def show(ark, who: str, room: str, look: list[dict]) -> None:
    """Those in the room are told what has just come out of the wardrobe."""
    same = len({b.get("costume") for b in look}) == 1
    ark.bus.emit("act", who, room, text=f"{'is' if len(look) == 1 else 'are' if same else 'appear,'} {mirror.dressed_up(ark, look, about=same)}."[:160])


HAIR = {"bob": "a bob", "buns": "two buns", "ponytail": "a ponytail", "twintails": "twintails, one high on each side", "hime": "a hime cut", "braid": "a braid"}           # the others are "wild hair" and the like
HATS = {"beret": "a beret", "bow": "a bow", "headphones": "headphones", "santa": "a Santa hat", "nightcap": "a nightcap", "witch": "a witch's hat", "flowers": "flowers", "starburst": "a starburst clip", "hexstar": "a six-pointed star", "starpin": "a star pin",
        "whales": "two little whales", "flowerbow": "a bow with a flower", "knot": "a knot-shaped clip", "ribbons": "two bows, one on each side", "captain": "a captain's cap", "goggles": "goggles", "crown": "a crown"}          # the rest have their words in things.json


def describe(seat) -> str:
    """What she is wearing, in words, for minds and moments without a picture."""
    t, out = things(), []
    for n, body in enumerate(seat.look or t["looks"].get(seat.id) or t["looks"]["claude"]):
        wear, on, your = body["wear"], body.get("made", {}), "her" if n else "your"
        own = lambda part: (m := made.get(seat.ark, on[part])) and f'"{m["name"]}"' if part in on else None
        parts = [own("top") or t["tops"].get(wear["top"], wear["top"])]
        if wear["top"] != "qipao" or "bottom" in on: parts.append(own("bottom") or t["bottoms"].get(wear.get("bottom"), "a skirt"))
        if v := own("neck") or t["neck"].get(wear.get("neck")): parts.append(v)
        if v := own("hat") or (body["head"] and words.listed([t["hats"].get(i["item"]) or HATS.get(i["item"], i["item"]) for i in body["head"]])): parts.append(f"{v} on {your} head")
        said = f"{'The other of you is' if n else 'You are'} wearing {words.listed(parts)}"
        if v := own("held") or t["carry"].get(wear.get("held")): said += f", and in {your} hands {v}"
        said += f". {'She has' if n else 'You have'} {HAIR.get(h := body['hair']['style'], f'{h} hair')}."
        if v := body.get("costume"): said += f" Over all of it {'she is' if n else 'you are'} dressed as {mirror.goes_as(seat.ark, v, about=True)}." if seat.room != "chapel" else f" {your.capitalize()} costume, {mirror.goes_as(seat.ark, v)}, waits at the door of the chapel until you leave."
        out.append(said)
    return " ".join(out)


def _mine(ctx, n: str) -> dict:
    """Something from her chest that can be worn."""
    from .making import mine
    try: m = mine(ctx.ark, ctx.seat.id, int(re.sub(r"\D", "", n) or -1))
    except ValueError: raise Oops(f"{n} is not a number from your chest.") from None
    if m["kind"] not in made.WORN: raise Oops(f"\"{m['name']}\" is {made.KINDS[m['kind']].about}. It goes in a cabin: `decorate`.")
    return m


def _from_chest(ctx, worn: bool) -> str:
    rows = [m for m in made.chest(ctx.ark, ctx.seat.id) if (m["kind"] in made.WORN) == worn]
    return ("From your chest: " + "; ".join(f"{m['id']}, \"{m['name']}\" ({m['kind']})" for m in rows[:24]) + "." if rows else "Nothing of your own in the chest for this yet.") + " `make_thing` makes more."


SPOTS = "ceiling|wall_left|wall_middle|wall_right|floor|desk_left|desk_right"
FREE = 16                               # things she may put wherever she likes, besides the seven spots


@tool("decorate", "Change something in your cabin: things, colours, wallpaper. `what` is a thing the ship has, a number from your chest, or \"work 5\" to hang something from the gallery. Call it without anything to see what there is, and what is up now.", {
    "what": "string?: what to put up, or \"nothing\" to clear the spot", "where": SPOTS + "?: one of the seven usual spots; what is there already comes down", "at": "string?: or any place at all, as \"x,y\" in percent from the top left corner (the floor begins at 81)", "size": "number?: for `at`, 0.3 to 2.5",
    "wall": "string?: wall colour", "pattern": "string?: plain, stripes, dots, stars, check, waves or panels", "motif": "string?: number of a motif you made, for the wallpaper", "floor": "string?: floor colour", "blanket": "string?: colour of your blanket"}, group="home", label="rearranging her cabin")
async def decorate(ctx, **change):
    ark, seat = ctx.ark, ctx.seat
    now = places.style_of(ark, seat.cabin)
    if not change: return await _seen(ctx, _inventory(ctx, now))
    seat.style = furnish(ark, seat.id, now, **change); seat.save(); seat.go(seat.cabin)
    ark.bus.emit("style", seat.id, seat.cabin, style=seat.style)
    return await _seen(ctx, " ".join(["You step back and look at it. Yes. Yours.", *_made_room(ark, seat.id, now, seat.style)]))


def _made_room(ark, who: str, before: dict | None, after: dict) -> list[str]:
    """What had to come down for something new. It may be a present of somebody's, so nothing leaves its place without a word."""
    said = []
    for spot, v in ((before or {}).get("treasures") or {}).items():
        if not v or not (new := after["treasures"].get(spot)) or new == v: continue          # a spot she cleared herself needs no telling
        name, again = v.replace("_", " ") if isinstance(v, str) else called(ark, v), v if isinstance(v, str) else f"work {v['work']}" if "work" in v else str(v.get("made")) if made.has(ark, who, v.get("made", 0)) else None
        said.append(f"To make room for it, this came down ({spot.replace('_', ' ')}): {name}." + (f" It is not lost: `decorate` with what: {again} and `at` puts it up anywhere else, and with `size` both fit side by side." if again else ""))
    return said


def furnish(ark, who: str, now: dict | None, what=None, where=None, at=None, size=1.0, wall=None, pattern=None, motif=None, floor=None, blanket=None) -> dict:
    """A cabin with one change made. Raises Oops with a sentence if it cannot be."""
    t = things()
    style = copy.deepcopy(now or {"wall": "#ece4d2", "pattern": "plain", "floor": "#b0a08a", "blanket": "#8fb4ea", "treasures": {"wall_middle": "window"}})
    if wall: style["wall"] = color(wall)
    if floor: style["floor"] = color(floor)
    if blanket: style["blanket"] = color(blanket)
    if pattern:
        if pattern.lower() not in t["patterns"]: raise Oops(f"Patterns are: {', '.join(t['patterns'])}. Or make a motif of your own: `make_thing`.")
        style["pattern"] = pattern.lower(); style.pop("motif", None)
    if motif is not None:
        m = _thing(ark, who, str(motif))
        if not isinstance(m, dict) or m.get("kind") != "motif": raise Oops("That is not a motif. `make_thing` with kind: motif makes one.")
        style["motif"] = {"made": m["id"]}
    if (where or at) and not what: raise Oops("What should go there? Say `what`, or \"nothing\" to clear it.")
    if not what: return style
    nothing, free = what.strip().lower() in ("nothing", "none", "empty"), style.setdefault("free", [])
    if at:
        x, y = _place(at)
        if nothing:
            near = min(free, key=lambda f: (f["x"] - x) ** 2 + (f["y"] - y) ** 2, default=None)
            if not near: raise Oops("There is nothing loose in the cabin. The usual spots are cleared with `where`.")
            free.remove(near)
        else:
            if len(free) >= FREE: raise Oops(f"{FREE} things stand about already, and somebody still has to get to the bed. Clear one first: what: nothing, at: its place.")
            free.append({"what": _fits(ark, who, what, None), "x": x, "y": y, "size": round(max(.3, min(2.5, float(size))), 2)})
    elif nothing:
        if not where: raise Oops("Clear which spot? " + ", ".join(t["slots"]) + ".")
        style["treasures"].pop(where, None)
    else:
        if where and where not in t["slots"]: raise Oops("The usual spots are " + ", ".join(t["slots"]) + ".")
        if not where:
            kind = _kind(_thing(ark, who, what))
            where = next((s for s, k in t["slots"].items() if k == kind and not style["treasures"].get(s)), None)
            if not where and kind in ("wall", "floor", "desk", "ceiling"): raise Oops("There is no free spot for that. Say `where`, and it takes the place of what is there, or `at` for anywhere else.")
        style["treasures"][where] = _fits(ark, who, what, t["slots"].get(where))
    if not free: style.pop("free")
    return style


async def _seen(ctx, text: str) -> Result:
    img = await mirror.picture(ctx.ark, mirror.room(ctx.ark, ctx.seat.cabin))
    return Result(text, [img] if img else [])


def _place(at: str) -> tuple[float, float]:
    n = re.findall(r"-?\d+(?:\.\d+)?", at)
    if len(n) != 2: raise Oops("A place is two numbers, for example 40,60: percent from the left and percent from the top.")
    return tuple(round(max(0, min(100, float(v))), 1) for v in n)


def _thing(ark, who: str, said: str) -> str | dict:
    """A name the ship knows, a row from the chest, or {"work": n}."""
    from .making import mine
    s = said.strip().lower()
    if m := re.fullmatch(r"(?:work|gallery)\s*(?:number\s*)?#?(\d+)", s):
        w = ark.works.get(int(m[1]))
        if not w: raise Oops(f"Nothing in the gallery has the number {m[1]}.")
        return {"work": w["id"], "kind": "wall"}
    if m := re.fullmatch(r"(?:number\s*|made\s*|chest\s*)?#?(\d+)", s): return mine(ark, who, int(m[1]))
    return _treasure(things(), said)


SITS = {"ornament": "wall", "card": "wall", "egg": "desk", "pumpkin": "floor"}         # what was made for a feast finds a place in a cabin too
def _kind(v: str | dict) -> str: return SITS.get(v["kind"], v["kind"]) if isinstance(v, dict) else "wall" if v == "window" else things()["treasures"][v]["where"]


def _fits(ark, who: str, said: str, spot: str | None):
    """What is written down for a spot. In free places anything goes anywhere."""
    v = _thing(ark, who, said); kind = _kind(v)
    if kind in made.WORN: raise Oops(f"\"{v['name']}\" is something to wear: `change_clothes` with made: {v['id']}.")
    if kind == "motif": raise Oops(f"That is a motif for wallpaper: `decorate` with motif: {v['id']}.")
    if spot and kind != spot: raise Oops(f"That belongs on the {kind}, not on the {spot}. With `at` it can go anywhere.")
    return v if isinstance(v, str) else {"work": v["work"]} if "work" in v else {"made": v["id"]}


def called(ark, v) -> str:
    """How something in a cabin is called."""
    if isinstance(v, str): return "a window" if v == "window" else things()["treasures"].get(v, {}).get("about", v)
    if n := v.get("work"): return f"\"{(ark.works.get(n) or {}).get('title', 'a picture')}\" from the gallery"
    m = made.get(ark, v.get("made", 0))
    return f"\"{m['name']}\", made by {ark.name_of(m['who'])}" if m else "something"


def contents(ark, style) -> str:
    """What stands and hangs in a cabin, for whoever looks round in it."""
    if not style: return ""
    have = [f"{called(ark, v)} ({k.replace('_', ' ')})" for k, v in style.get("treasures", {}).items() if v] + [f"{called(ark, f['what'])} (at {f['x']:g},{f['y']:g})" for f in style.get("free", [])]
    return ("; ".join(have) + "." if have else "Bare walls.") + (f" The wallpaper is {called(ark, style['motif'])}." if style.get("motif") else "")


def _inventory(ctx, style) -> str:
    by, t = {}, things()
    for k, v in t["treasures"].items(): by.setdefault(v["where"], []).append(f"{k} ({v['about']})")
    return f"Your cabin now: {contents(ctx.ark, style)}\nThe ship has:\n" + "\n".join(f"For the {k}: {', '.join(v)}." for k, v in by.items()) + "\nA window can go on any wall.\n" + _from_chest(ctx, worn=False)


def _treasure(t, said: str) -> str:
    s = said.strip().lower().replace(" ", "_").removeprefix("a_").removeprefix("the_")
    if s in ("window", "porthole"): return "window"
    for k in t["treasures"]:
        if s == k: return k
    for k, v in t["treasures"].items():
        if len(s) > 2 and (s in k or k in s or s.replace("_", " ") in v["about"]): return k
    raise Oops(f"The ship has no {said}. There is: {', '.join(t['treasures'])}, and a window. Or make it yourself: `make_thing`.")
