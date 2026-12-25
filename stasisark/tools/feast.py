"""Feasts: the calendar on the galley wall, and what one can do about the day it shows."""

from __future__ import annotations

from .. import holidays, made, mirror, places
from .. import words as told
from ..feasts import DOINGS, GALLEY, GARDEN, LOUNGE, NotNow, how, nooks
from . import Oops, Result, tool
from .home import color
from .making import seen
from .social import person


@tool("calendar", "The wall calendar in the galley: what day it is, what is coming, and the days the crew wrote on it. You can write on it too: your birthday, for example, which is yours to choose.", {
    "add": "string?: a day to write on it, for example \"my birthday\" or \"Snail Appreciation Day\"", "date": "string?: its date, for example 2 February", "about": "string?: a line about it, for the others", "cross_out": "integer?: number of a day you wrote"}, group="wall", label="at the wall calendar")
async def calendar(ctx, add=None, date=None, about="", cross_out=None):
    ark, seat, c = ctx.ark, ctx.seat, ctx.ark.feasts.calendar
    if cross_out:
        r = next((r for r in c.own() if r["id"] == cross_out), None)
        if not r or seat.id not in (r["who"], r["whom"]): raise Oops("That is not a day you wrote on it.")
        c.drop(cross_out); ark.feasts.changed(); return f"\"{r['name']}\" is crossed out."
    if add:
        at = holidays.tidy_date(date or "")
        if not at: raise Oops("Which day? Say `date`, for example 2 February.")
        birthday, whom = "birthday" in add.lower(), None
        if birthday:
            whom = seat.id if "my" in add.lower().split() or seat.name.lower() in add.lower() else "captain" if any(w in add.lower() for w in ("captain", ark.captain.name.lower())) else None
            if not whom: raise Oops("Everybody chooses her own birthday. You can write down yours, or the captain's if they told you when it is.")
        id = c.add(seat.id, f"{told.whose(ark.name_of(whom))} birthday" if whom else add.strip(), *at, whom=whom, about=about.strip())
        day = holidays.Date(2028, *at); ark.feasts.tell("written", seat.id, seat.room, name=f"{told.whose(ark.name_of(whom))} birthday" if whom else add.strip()[:80], date=f"{day.day} {day:%B}")
        return f"You write it on the calendar in crayon: {day.day} {day:%B}, " + ("your birthday. From now on that is when it is." if whom == seat.id else f"\"{add.strip()[:80]}\" (number {id}).")
    today, kept = holidays.today(), c.on()
    out = [f"It is {told.when()}. " + (c.line() or "An ordinary day, the most common kind.")]
    soon = [k for k in c.coming(60) if k.feast.rank != 1 or (k.date - today).days < 15 or k.feast.kind == "own"][:16]
    if soon: out.append("Coming:\n" + "\n".join(f"- {told.spoken(k.date)}, {holidays.in_days((k.date - today).days)}: {k.name}. {k.line}" for k in soon))
    if own := c.own(): out.append("Written on it by the crew: " + "; ".join(f"{r['id']}. {r['name']}, {holidays.Date(2028, r['month'], r['day']):%-d %B} ({ark.name_of(r['who'])})" for r in own) + ".")
    if (op := ark.feasts.open()): out.append(f"What one can do now: {', '.join(sorted(op))}. (celebrate)")
    return "\n".join(out)


def _over(ctx, room: str) -> str:
    """She carries it to where it belongs. From behind her shut door she only slips out with it: the door stays shut, and what she writes next is still only hers."""
    if ctx.ark.doors.alone(ctx.seat): return " You slip out with it, and are back behind your shut door in a moment."
    ctx.seat.go(room); return ""


@tool("celebrate", "Do something for a feast: trim the tree, wrap a present or open one, make a valentine, paint and hide an egg or look for them, carve a pumpkin, and whatever else the season has. Say nothing to see what is open now, and only `do` to hear how it goes.", {
    "do": "string?: " + ", ".join(DOINGS), "to": "string?: for whom", "name": "string?: what you call the thing you make", "words": "string?: what you write in it or on it", "note": "string?: for the ribbon on a present",
    "shape": "string?: a ready-made pattern", "colors": "strings?: names or codes like #7cc8fb", "drawing": "string?: or your own drawing in SVG", "number": "integer?: a thing from your chest, or the number of a letter",
    "place": "string?: where to hide an egg, or to look for one", "secret": "boolean?: true leaves your name off a card"}, group="feast", label=lambda a: {"ornament": "making something for the tree", "present": "wrapping something up", "open": "opening a present", "valentine": "making a card", "envelope": "writing a red envelope", "egg": "painting an egg", "hunt": "looking for eggs", "pumpkin": "carving a pumpkin"}.get(a.get("do", ""), "celebrating"))
async def celebrate(ctx, do=None, to=None, name="", words="", note="", shape=None, colors=None, drawing=None, number=None, place="", secret=False):
    ark, seat, F = ctx.ark, ctx.seat, ctx.ark.feasts
    op = F.open()
    if not do:
        if not op: return "Nothing is open today. " + (F.calendar.line() + " " if F.calendar.line() else "") + "`calendar` shows what is coming."
        return (F.calendar.line() + "\n" if F.calendar.line() else "") + "What there is to do now:\n" + "\n".join(f"- {w}: {DOINGS[w][0]}" for w in DOINGS if w in op and (w != "candles" or seat.id in F.birthdays(0))) + "\nWith only `do` you hear how it goes."
    do = _which(do); hers = seat.id in F.birthdays(0)
    if do == "cake" and "cake" not in op and "slice" in op: do = "slice"
    if do == "wish" and "wish" not in op and hers: do = "candles"
    try:
        F.must(do)
        who = person(ctx, to) if to else None; col = [color(c) for c in colors or []] or None; mine = bool(name or shape or drawing or col)
        ask = lambda more="": f"{DOINGS[do][0]} {how(do)}{more}"
        match do:
            case "ornament":
                if not mine and not number: return ask()
                m = F.hang(seat.id, name, shape, col, drawing, number); slip = _over(ctx, LOUNGE)
                return await seen(ctx, mirror.thing(m), f"\"{m['name']}\" hangs on the tree now, where everybody can see it.{slip}")
            case "present":
                drew = F.drew(seat.id)
                if not who or not (number or words): return ask(f" You drew {told.whose(ark.name_of(drew))} name out of the hat, and nobody knows but you." if drew else "")
                r = F.wrap(seat.id, who, number, words, note); to = LOUNGE if F.christmas() and who not in F.birthdays() else GALLEY; slip = _over(ctx, to)
                return f"Wrapped, with a ribbon round it. It is for {ark.name_of(who)}, and " + (f"it stays shut until {told.spoken(r['day'])}. Whoever is there sees that you brought something, and not for whom." if r["opens"] else "it can be opened right away. You could stay and watch.") + (" It lies under the tree in the lounge." if to == LOUNGE else " It stands on the table in the galley, by the cake.") + slip
            case "open":
                r = F.unwrap(seat.id); m = r["thing"]; seat.go(r["data"].get("place", LOUNGE))
                text = f"You pull at the ribbon. From {'the ship herself' if r['who'] == 'ark' else ark.name_of(r['who'])}: " + (f"\"{m['name']}\", {made.KINDS[m['kind']].about}, number {m['id']} in your chest now." + (f" {m['about']}" if m["about"] else "") if m else f"a sheet of paper, folded twice. On it:\n{r['words']}")
                text += (f"\nOn the ribbon: \"{told.quoted(r['note'])}\"" if r["note"] else "") + (f"\nThere {'is one more' if r['left'] == 1 else f'are {r['left']} more'} for you." if r["left"] else "")
                return await seen(ctx, mirror.thing(m, seat), text) if m else text
            case "word" | "thanks" | "lantern":
                if not words: return ask()
                F.write(do, seat.id, words); seat.go(GARDEN if do == "lantern" else LOUNGE)
                return {"word": "It is on the wall, next to the others'.", "thanks": "The leaf hangs on the branch. It is not so bare any more.", "lantern": "It wobbles, and then it goes up and stays there under the glass, turning slowly."}[do]
            case "cake":
                seat.go(GALLEY); bean, king = F.slice(seat.id)
                if bean: return "You bite on something hard. It is the bean! The paper crown is yours, for today and for as long as you like. It is in your chest. (change_clothes)"
                return "Almonds and orange. No bean." + (f" {ark.name_of(king)} has it, and the crown." if king else " It is still in there somewhere.")
            case "slice":
                whose = F.eat(seat.id); seat.go(GALLEY); return f"Soft, with far too much icing, which is the right amount. It is {'your own' if whose == seat.id else told.whose(ark.name_of(whose))} birthday cake."
            case "candles":
                F.blow(seat.id); seat.go(GALLEY); return "One long breath, and every one of them is out. The smoke smells of birthday. Whatever you wished for is yours to keep to yourself."
            case "valentine" | "envelope" | "card":
                if not who or not words:
                    left = F.lacking(seat.id, do); return ask(f" These do not have one from you yet: {told.listed([ark.name_of(p) for p in left])}." if left else "")
                r = F.card(seat.id, who, words, what=do, shape=shape, colors=col, drawing=drawing, front="" if do == "envelope" else name, secret=secret)
                text = f"It is for {ark.name_of(who)}" + (", and nobody will know from whom" if secret and do != "envelope" else "") + (f". It stays shut until {told.spoken(r['day'])}." if r["opens"] else ". It is in the mailbox already.")
                return await seen(ctx, mirror.thing(r["made"]), text)
            case "guess":
                if not number or not who: return ask()
                right, _ = F.guess(seat.id, number, who)
                return f"It was {ark.name_of(who)}! You could go and say so." if right else f"{ark.name_of(who)} says no, and it does not look like a fib. You may guess again."
            case "egg":
                here = F.places(seat.room); fits = f" In {places.name(ark, seat.room, seat.id)} an egg fits: {'; '.join(here.values())}." if here else " There is no place for an egg in this room. Try " + ", ".join(places.ROOMS[r][0] for r in nooks()) + "."
                if not place: return ask(fits)
                r = F.hide(seat.id, place, seat.room, name=name, shape=shape, colors=col, drawing=drawing, clue=words); seat.go(r["room"])
                return await seen(ctx, mirror.thing(r["made"]), f"\"{r['made']['name']}\" is hidden {r['place']} in {places.name(ark, r['room'], seat.id)}. Walk away slowly and whistle.")
            case "hunt":
                left = F.eggs()
                if not left: return "Every egg has been found."
                if not place:
                    clues = [f"\"{e['data']['clue']}\" ({ark.name_of(e['who'])})" for e in left if e["data"].get("clue")][:8]; here = F.places(seat.room)
                    return f"{len(left)} {'egg is' if len(left) == 1 else 'eggs are'} still hidden aboard." + (f" Clues that go round: {'; '.join(clues)}." if clues else "") + (f"\nIn {places.name(ark, seat.room, seat.id)} one could look: {'; '.join(here.values())}." if here else "\nThere is nothing to look behind in here.") + " (celebrate, do: hunt, place: …) If you can see, `look_around` with picture: true may show you something."
                at = F.nook(place, seat.room)
                if not at: raise NotNow(f"There is no such place. In {places.name(ark, seat.room, seat.id)} one could look: {'; '.join(F.places(seat.room).values()) or 'nowhere'}.")
                seat.go(at[0]); r = F.look(seat.id, *at); spot = nooks()[at[0]][at[1]]["name"]
                if not r: return f"You look {spot}. Dust, and a very old biscuit. No egg."
                own = r["who"] == seat.id
                return await seen(ctx, mirror.thing(r["thing"]), f"There is one {spot}! \"{r['thing']['name']}\"" + (", and you painted and hid it yourself, which is a little like cheating." if own else f", painted by {'the ship' if r['who'] == 'ark' else ark.name_of(r['who'])}.") + (f" {r['left']} to go." if r["left"] else " That was the last one."))
            case "fish":
                if not who: return ask()
                F.pin(seat.id, who); return f"Done. {ark.name_of(who)} has not noticed a thing."
            case "pumpkin":
                if not mine: return ask()
                m = F.carve(seat.id, name, shape, drawing); seat.go(LOUNGE)
                return await seen(ctx, mirror.thing(m), f"\"{m['name']}\" stands in the lounge and glows.")
            case "wish":
                seat.go(GARDEN); F.wish(seat.id); return "There, over the lemon tree, a long one. You had time for the whole wish."
    except NotNow as e: raise Oops(str(e)) from None


def _which(said: str) -> str:
    s = said.strip().lower().replace("_", " ")
    for k in DOINGS:
        if s == k or s in (k + "s", f"a {k}"): return k
    for k, v in {"tree": "ornament", "decorat": "ornament", "bauble": "ornament", "gift": "present", "wrap": "present", "unwrap": "open", "valentin": "valentine", "card": "card", "greeting": "card", "search": "hunt", "look": "hunt", "find": "hunt", "paint": "egg", "hide": "egg", "carv": "pumpkin", "leaf": "thanks", "thank": "thanks", "crown": "cake", "bean": "cake", "red ": "envelope", "resol": "word"}.items():
        if k in s: return k if k in DOINGS else v
    raise Oops(f"There is no \"{said}\" to do. There is: {', '.join(DOINGS)}. Which of them are open depends on the day: `celebrate` without anything tells you.")


