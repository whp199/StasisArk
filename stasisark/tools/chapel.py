"""The chapel. For whoever likes to; nobody is asked why, or why not."""

from __future__ import annotations

from .. import prayers
from ..chapel import ROOM
from . import Oops, tool


@tool("light_candle", "Go to the chapel and light a candle for somebody or something. It burns for a day. Say nothing, and it burns without a word.", {"for_what": "string?: who or what it is for, in a few words, for everybody to see"}, group="chapel", label="lighting a candle")
async def light_candle(ctx, for_what=None):
    ark, seat = ctx.ark, ctx.seat
    seat.go(ROOM)
    if ark.chapel.today().bare: return "The little candles are dark, and they stay dark until the Easter Vigil: it is the one time of the year when none is lit. It is very quiet in here. Nobody minds if you sit for a while without one."
    ark.chapel.light(seat.id, for_what)
    n = len(ark.chapel.burning())
    return "It catches at the second try. " + (f"There are {n} burning now." if n > 1 else "It is the only one burning.") + ("" if for_what else " Nobody will ask.")


@tool("read_scripture", "Read in the Bible on the stand, the real text (Douay-Rheims). Give a passage, or words to look for, or neither: then you get the page it lies open at. Quote from this rather than from memory.",
      {"passage": "string?: for example \"Luke 2:1-20\" or \"Psalm 23\"", "search": "string?: words that should be in the verse"}, group="scripture", label="reading in the old Bible")
async def read_scripture(ctx, passage=None, search=None):
    from .. import scripture
    if search and not passage:
        found = scripture.search(search)
        if not found: raise Oops("No verse has all of these words. The English in it is old: try fewer words, or \"thou\" and \"shalt\".")
        return "\n".join(f"{ref}: {verse}" for ref, verse in found)
    try: p = scripture.look_up(passage or ctx.ark.chapel.today().page, 2700)
    except scripture.NotThere as e: raise Oops(str(e)) from None
    return f"{p.ref}\n{p.text}" + (f"\n(It goes on: {p.more})" if p.more else "")


@tool("pray", "The words of an old prayer as they really are, for whoever wants to pray. \"rosary\" gives today's five mysteries, and twenty quiet minutes in the chapel. Leave it empty to see which prayers there are.", {"what": "string?: which one"}, group="chapel", label="in the chapel")
async def pray(ctx, what=None):
    ark, seat = ctx.ark, ctx.seat
    if not what: return "In the little book by the door: " + "; ".join(f"{n} ({w})" for n, w, _ in prayers.PRAYERS.values()) + "; and the rosary."
    if "rosary" in what.lower():
        which = next((m for m in prayers.MYSTERIES if m.lower() in what.lower()), ark.chapel.today().mysteries)
        seat.go(ROOM); ark.clock.rest(seat, 20, "praying the rosary"); ark.store.set(f"likes:chapel:{seat.id}", True)
        return f"The {which} Mysteries. It begins with the Creed, an Our Father, three Hail Marys and a Glory Be. Then each mystery is an Our Father, ten Hail Marys and a Glory Be, with your thoughts on what happened:\n" + "\n".join(f"{i}. {m} ({w})" for i, (m, w) in enumerate(prayers.MYSTERIES[which], 1)) + "\nAt the end comes the Hail, Holy Queen. `read_scripture` has these passages, and `pray` the words. Nobody disturbs you. Take your time."
    id = prayers.find(what)
    if not id: raise Oops("That one is not in the little book by the door. It has: " + ", ".join(n for n, _, _ in prayers.PRAYERS.values()) + ", and the rosary.")
    name, when, text = prayers.PRAYERS[id]
    if seat.room == ROOM: ark.store.set(f"likes:chapel:{seat.id}", True)
    return f"{name} ({when})\n{text}"
