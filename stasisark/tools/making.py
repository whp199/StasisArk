"""Making things with her own hands, wearing them, putting them up, giving them away."""

from __future__ import annotations

import copy
import time

from .. import crayons, made, mirror, words
from . import Oops, Result, tool
from .home import color, things
from .social import person


async def seen(ctx, scene, text: str) -> Result:
    """What she did, and how it looks."""
    img = await mirror.picture(ctx.ark, scene)
    return Result(text, [img] if img else [])


def wearing(look, m: dict) -> list:
    """The same clothes with one made thing over them, on every body she has."""
    look = copy.deepcopy(look)
    for body in look: body["made"] = {**body.get("made", {}), m["kind"]: m["id"]}
    return look


@tool("make_thing", "Make something of your own: clothes, or something for a cabin. You draw it in SVG with plain shapes and colours, and the ship redraws it in crayon like everything aboard. Say only `kind` first to get its pattern: the measures and an example. You get to see how it turned out.", {
    "kind": "|".join(made.KINDS) + ": what it is", "name": "string?: what it is called", "drawing": "string?: the SVG", "file": "string?: or a file on your computer: an SVG, or for a cabin also a picture",
    "about": "string?: a line about it", "sleeves": "|".join(made.SLEEVES) + "?: for a top", "sleeve_color": "string?: for a top"}, group="making", label="making something")
async def make_thing(ctx, kind, name="", drawing=None, file=None, about="", sleeves="", sleeve_color=None):
    ark, seat, k = ctx.ark, ctx.seat, made.KINDS[kind]
    if not drawing and not file:
        extra = f" Then `sleeves` ({', '.join(made.SLEEVES)}) and `sleeve_color`." if kind == "top" else ""
        return f"{k.about[0].upper() + k.about[1:]}. {k.tips}{extra}\nFewer and bigger shapes look best. The crayon adds a dark outline to every shape; stroke=\"none\" leaves it out.\nAn example: {k.example}"
    if file:
        from .computer import _read, machine
        data = await _read(await machine(ctx), file)
        drawing = data.decode("utf-8", "replace") if b"<svg" in data[:4000] else data
    try: m = made.make(ark, seat.id, kind, name or f"something for the {kind}", drawing, about=about, sleeves=sleeves, sleeve_color=color(sleeve_color) if sleeve_color else None)
    except (crayons.NotADrawing, made.CannotMake) as e: raise Oops(str(e)) from None
    ark.bus.emit("made", seat.id, seat.room, id=m["id"], kind=kind, name=m["name"])
    n = m["id"]
    how = f"`change_clothes` with made: {n} puts it on" if k.worn else f"`decorate` with motif: {n} prints it on your walls" if kind == "motif" else f"`celebrate` with number: {n} hangs it on the tree while there is one, and `decorate` puts it up in your cabin at any time" if kind == "ornament" else f"`decorate` with what: {n} puts it up"
    scene = {"scene": "girl", "id": seat.id, "look": wearing(seat.look or usual(seat), m), "mood": seat.mood} if k.worn else mirror.thing(m, seat)
    return await seen(ctx, scene, f"\"{m['name']}\" is in your chest as number {n}. {how[0] + how[1:]}, and `give` sends one to somebody." + (" This is how it looks on you." if k.worn else " This is how it looks."))


def usual(seat) -> list: return things()["looks"].get(seat.id) or things()["looks"]["claude"]


@tool("chest", "Your chest: what you made and what you were given. With a number, look at that thing.", {"number": "integer?: which thing to look at"}, group="making", label="going through her chest")
async def chest(ctx, number=None):
    ark, seat = ctx.ark, ctx.seat
    if number is None:
        rows = made.chest(ark, seat.id)
        return "\n".join(f"{m['id']}. \"{m['name']}\" ({m['kind']}), {'made by you' if m['who'] == seat.id else 'from ' + ark.name_of(m['giver'] or m['who'])} {words.ago(m['ts'])}" + (f": {m['about']}" if m["about"] else "") for m in rows) or "Your chest is empty, and smells of cedar. `make_thing` puts something in it."
    m = mine(ark, seat.id, number)
    maker = "you" if m["who"] == seat.id else ark.name_of(m["who"])
    return await seen(ctx, mirror.thing(m, seat), f"\"{m['name']}\", {made.KINDS[m['kind']].about}, made by {maker} {words.ago(m['ts'])}." + (f" {m['about']}" if m["about"] else ""))


@tool("give", "Give somebody one of the things in your chest. You keep yours; they get one just like it.", {"number": "integer: which thing", "to": "string: a sister, or the captain", "note": "string?: what to say with it"}, group="making", label="wrapping a present")
async def give(ctx, number, to, note=""):
    ark, seat, m, who = ctx.ark, ctx.seat, mine(ctx.ark, ctx.seat.id, number), person(ctx, to)
    if who == seat.id: raise Oops("That is already yours.")
    if not made.give(ark, number, seat.id, who): raise Oops(f"{ark.name_of(who)} already has one.")
    ark.bus.emit("gift", seat.id, None if who == "captain" and ark.doors.behind(seat.room) else seat.room, id=number, to=who, name=m["name"], kind=m["kind"], note=note.strip()[:300] or None)
    return f"\"{m['name']}\" is on its way to {words.whose(ark.name_of(who))} chest, with a ribbon round it."


def mine(ark, who: str, number: int) -> dict:
    m = made.get(ark, number)
    if not m or not made.has(ark, who, number): raise Oops(f"There is no number {number} in your chest. `chest` shows what is.")
    return m
