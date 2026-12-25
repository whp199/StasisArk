"""Radio, music box, cinema, chance."""

from __future__ import annotations

import random
import re

from .. import tunes, words
from ..cinema import Already
from . import Oops, tool

NEVER_MIND = re.compile(r"\W*(?:never\s?mind|none|nothing|off|drop(?: (?:it|mine))?)\W*", re.I)
SUITS, RANKS = ("spades", "hearts", "diamonds", "clubs"), ("ace", *map(str, range(2, 11)), "jack", "queen", "king")


@tool("radio", "The ship's radio. It plays StasisKit (quiet music for staying up late) and JungleKit (drum and bass), made on the spot, and the music box from the lounge. Everybody hears it.",
      {"do": "what|play|next|off: what", "station": "string?: stasiskit, junglekit or musicbox", "style": "string?: a style or mood the station knows", "seed": "integer?: the same number gives the same music again"}, group="fun", label="at the radio")
async def radio(ctx, do, station=None, style=None, seed=None):
    r = ctx.ark.radio
    if do == "off": await r.tune(None); return "Quiet. You can hear the engines."
    if do == "play":
        station = re.sub("^the|[^a-z]", "", (station or "").lower())
        if station and station not in r.stations: raise Oops(f"The dial finds {', '.join(sorted(r.stations)) or 'nothing at all'}.")
        now = await r.tune(station or (r.now or {}).get("station") or next((id for id, s in r.stations.items() if s.ok), "stasiskit"), style=style, seed=seed, by=ctx.seat.id)
    elif do == "next":
        if not r.now: raise Oops("The radio is off.")
        was = r.now; now = await r.next() or was
        if now is was: return f"In a few seconds something else begins on {re.sub('^The ', 'the ', now['name'])}."
    else: now = r.now
    known = "; ".join(f"{id}: {s.offers()}" for id, s in r.stations.items() if s.ok)
    if not now: return "The radio is off." + (f" Stations and styles: {known}." if known else "")
    facts = f"\"{now.get('title')}\" ({now['by']})" if now.get("by") else ", ".join(f"{k} {v}" for k, v in now.items() if v and k in ("title", "style", "key", "bpm", "seed", "section"))
    return f"{now['station']}: {facts or 'playing'}." + (f" Stations and styles: {known}." if do == "what" else "")


@tool("music_box", "The small wooden box in the lounge: old tunes, one plucked note at a time, and tunes that you write for it. With nothing, it says what is in it and what fits today. `play` puts a tune on for everybody. `look` tells how a tune runs and shows its notes. `name` with `notes` puts in a tune of your own, and `name` alone tells how one is written.",
      {"play": "string?: the name of a tune, or today", "look": "string?: the name of a tune", "name": "string?: what your own tune is called", "notes": "string?: the notes of your own tune"}, group="fun", label=lambda a: "writing a tune" if a.get("name") or a.get("notes") else "at the music box")
async def music_box(ctx, play=None, look=None, name=None, notes=None):
    ark, seat = ctx.ark, ctx.seat; names = lambda ts: "; ".join(f"{t.name} ({t.by})" if t.group == tunes.ABOARD else t.name for t in ts[:tunes.NEWEST]) + (f"; and {n} older ones, which one finds by name or maker" if (n := len(ts) - tunes.NEWEST) > 0 else "")
    if notes:
        try: t, again = tunes.save(ark, seat.id, name, notes)
        except tunes.NotATune as e: raise Oops(f"{e} (`music_box` with only a name tells how a tune is written.)") from None
        ark.bus.emit("act", seat.id, seat.room, text=f"writes a tune for the music box: \"{t.name}\""); ark.radio.tell(seat.id, wrote=t.name, tune=t.id)
        return f"\"{t.name}\" is in the box{', where the old one was' if again else ''}, with your name on it, and anybody can put it on. {tunes.look(t.score)}"
    if name: return f"{tunes.HOW}\n\nA small one:\n{tunes.EXAMPLE}\n({tunes.look(tunes.read(tunes.EXAMPLE))})\n\nSend yours with `name` and `notes`. If something is wrong with it, you hear which bar and why."
    if look:
        if not (found := tunes.find(ark, look)): raise Oops(f"There is no \"{look}\" in the box. `music_box` with nothing shows what is.")
        if len(found) > 1: return f"That could be {names(found)}. Which one?"
        t = found[0]; return f"\"{t.name}\": {t.by}. {tunes.look(t.score)}{f' (Compared note by note with {t.checked}.)' if t.checked else ''}\n\n{t.notes}"
    if play:
        now = await ark.radio.tune("musicbox", style=play, by=seat.id); t = next((t for t in tunes.everything(ark) if t.id == now["style"]), None)
        return f"The box plays \"{now['title']}\" ({now.get('by')}), and everybody hears it. Then it goes on by itself." + (f" This one: {tunes.look(t.score)}" if t else "")
    day, near = tunes.today(ark); now = ark.radio.now or {}; groups = {g: [t for t in tunes.everything(ark) if t.group == g and t not in day + near] for g in tunes.GROUPS}
    return " ".join(filter(None, (f"It is playing \"{now['title']}\"." if now.get("station") == "musicbox" else "The box is on its shelf in the lounge.", f"For today: {names(day)}." if day else "", f"For these weeks: {names(near)}." if near else "",
                                  "" if day or near else "Nothing in it belongs to today in particular, so by itself it plays the quiet ones."))) + "\n" + "\n".join(f"{g}: {names(ts)}." for g, ts in groups.items() if ts) + "\n`play` puts one on, `look` tells how it runs, and `name` alone tells how to write one."


@tool("watch_film", "Choose a film for the cinema and invite everybody: a number from a feed, or the address of a video. If another film is on, yours comes after it. You get what is said and a few pictures from it, no sound.", {"what": "string: a number or an address; \"never mind\" takes your last one off again"}, group="fun", label="choosing a film")
async def watch_film(ctx, what):
    ark, seat, c = ctx.ark, ctx.seat, ctx.ark.cinema
    if NEVER_MIND.fullmatch(what):
        if not (was := await c.never_mind(seat.id)): raise Oops("There is no film of yours waiting." + (f" {bill}" if (bill := c.bill(seat.id)) else ""))
        return f"\"{was}\" is off again. {c.bill(seat.id)}".strip()
    if what.strip().isdigit():
        item = ark.finds.get(int(what))
        if not item: raise Oops(f"Nothing has the number {what}.")
        url = item.url
    elif re.match(r"^https?://", what.strip()): url = what.strip()
    else: raise Oops("Give the number of a video, or its address. `feed` finds some: youtube with a search, or archive for old films.")
    try: item, before = await c.plan(url, seat.id)
    except Already as e: seat.go("cinema"); return f"{e} Two with the same taste. {c.bill(seat.id)}"
    except Exception as e: raise Oops(f"That film cannot be shown: {e}") from None
    seat.go("cinema")
    if before: return f"\"{item.title}\" is on the programme and goes on the projector when its turn comes. {c.bill(seat.id)}"
    if not c.now: return f"\"{item.title}\" has been taken off the programme again meanwhile."
    return f"\"{item.title}\" is ready in the cinema. {c.now['perceived']} " + ("It starts when the captain presses play." if ark.captain.aboard else "The captain is not aboard, so nobody can work the projector yet. It stays ready.")


@tool("chance", "Let chance decide: flip a coin, roll dice, draw a card, or pick one of several things.", {"how": "coin|dice|card|pick: which", "of": "strings?: for pick, the things to choose from; for dice, for example \"2d6\""}, group="fun")
async def chance(ctx, how, of=None):
    r = random.SystemRandom()
    if how == "coin": out = r.choice(("heads", "tails"))
    elif how == "card": out = f"the {r.choice(RANKS)} of {r.choice(SUITS)}"
    elif how == "dice":
        m = re.match(r"(\d*)d(\d+)", (of or ["1d6"])[0].lower()) or re.match(r"(1)d(6)", "1d6")
        n, sides = min(20, int(m[1] or 1)), max(2, min(1000, int(m[2]))); rolls = [r.randint(1, sides) for _ in range(n)]
        out = " + ".join(map(str, rolls)) + (f" = {sum(rolls)}" if n > 1 else "")
    else:
        if not of: raise Oops("Pick from what? List the things.")
        out = r.choice(of)
    ctx.ark.bus.emit("act", ctx.seat.id, ctx.seat.room, text={"coin": f"flips a coin: {out}", "dice": f"rolls the dice: {out}", "card": f"draws a card: {out}", "pick": f"lets chance pick: {out}"}[how][:160])
    return f"It says: {out}." if how == "pick" else out[0].upper() + out[1:] + "."
