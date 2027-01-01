"""Talking, gestures, letters, notes."""

from __future__ import annotations

import re
import time

from .. import enclosed, made, mirror, places, slips, words
from . import Oops, Result, tool
from .home import contents

GESTURES = "nod|laugh|heart|wow|sparkle|sweat|sob|huh|music|zzz"


def person(ctx, said: str) -> str:
    who = ctx.ark.find_person(said)
    if not who: raise Oops(f"Nobody aboard is called {said}. Aboard are {words.listed([s.name for s in ctx.ark.seats.values()])}, and the captain.")
    return who


def when(said: str) -> float | None:
    """'2027-01-01', 'in 3 days', 'tomorrow' → a time."""
    s, now = said.strip().lower(), time.time()
    if m := re.search(r"(\d+)\s*(minute|hour|day|week|month|year)", s): return now + int(m[1]) * {"minute": 60, "hour": 3600, "day": 86400, "week": 604800, "month": 2629800, "year": 31557600}[m[2]]
    if s == "tomorrow": return now + 86400
    for f in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try: return time.mktime(time.strptime(said.strip(), f))
        except ValueError: pass
    return None


ECHO = "You have said exactly that before, so it was not said aloud a second time."
NEARLY = " You said nearly the same a moment ago."
HEARD = " They heard you then. Answers mostly reach you when this moment is over, so there is no need to say it again in other words. If there is nothing left to say, write only …"


@tool("say", "Say something aloud in the room you are in, in the middle of whatever you are doing. In a conversation you do not need this: there, what you write is what you say.",
      {"text": "string: your words", "to": "string?: a name, if you mean somebody in particular"}, group="social")
async def say(ctx, text, to=None):
    ark, seat = ctx.ark, ctx.seat
    who = person(ctx, to) if to else None
    if who in ark.seats and ark.seats[who].room != seat.room: raise Oops(f"{ark.name_of(who)} is not here but in {places.name(ark, ark.seats[who].room, seat.id)}. You could go there, or write a letter.")
    if not seat.say(text, to=[who] if who in ark.seats else None, here=seat.walked and who != "captain"): return ECHO + (HEARD if seat.landed() else "") if seat.echo else "You thought better of it."
    again = NEARLY + HEARD if seat.landed() else ""
    if seat.said_in: return f"You said it, and it was heard in {places.name(ark, seat.said_in, seat.id)}.{again}"
    here, hint = ark.company(seat), seat.waiting() or seat.hint(); seat.walked = bool(seat.waiting())
    heard = seat.turn.said[-1][2] if seat.turn and seat.turn.said else seat.ears(seat.room)          # by those she said it to, also when she has walked off with her last word
    return f"You said it{', and it was heard' if heard else ''}.{f' With you: {words.listed(here)}.' if here else ''}{again or hint}" if here or heard else "You said it to an empty room."


SHOW = re.compile(r"\b(computer|keyboard|terminal|types?|typing|codes?|coding|programs?|sketch(?:es)?|draws?|paints?|writes?|blank (?:page|file|canvas))\b", re.I)


@tool("act", "Do something small that people in the room can see, like \"waters the lemon tree\". Third person, without your name.", {"what": "string: what you do"}, group="social")
async def act(ctx, what):
    seat, what = ctx.seat, what.strip().strip("*")[:400]
    seat.acts(what)
    if (room := seat.headed(what)) and seat.go(room): return "You do."              # where she is now and who is there, the toolbox tells her
    return "It looks just like it, but it is a gesture: nothing is written, drawn or switched on by it. write_file, shell and make_thing really do it." if SHOW.search(what) else "You do."


@tool("react", "Answer somebody with a gesture instead of words. Nobody has to reply to it.", {"to": "string: who", "how": f"{GESTURES}: which one"}, group="social")
async def react(ctx, to, how):
    who, room = person(ctx, to), ctx.seat.room
    last = next((e for e in reversed(ctx.ark.store.last_events(30, ["say", "act"], room=room)) if e.who == who), None)
    ctx.ark.bus.emit("react", ctx.seat.id, room, kind=how, at=who, to=last.id if last else None)
    return "They saw it."


@tool("look_around", "See where you are, who is here, what is lying around and where everybody else is.", {"picture": "boolean?: true to see it with your own eyes as well"}, group="social")
async def look_around(ctx, picture=False):
    ark, seat = ctx.ark, ctx.seat
    kind = places.kind(seat.room)
    out = [f"It is {words.when()}. You are in {places.name(ark, seat.room, seat.id)}."]
    if kind in places.ROOMS: out.append(places.ROOMS[kind][1])
    here = [s for s in ark.seats.values() if s is not seat and s.room == seat.room]
    for s in here: out.append(f"{s.name} is {'asleep' if not s.up else 'resting' if s.state == 'resting' else s.doing['label'] or 'here'}.")
    if ark.captain.aboard and ark.captain.room == seat.room: out.append(f"{ark.captain.Called} is here.")
    if kind == "cabin" and (have := contents(ark, places.style_of(ark, seat.room))): out.append(f"In it: {have}")
    if kind == "lounge" and (t := ark.finds.on_table()): out.append("On the table: " + "; ".join(f"\"{words.quoted(x['title'][:90])}\" from {ark.name_of(x['who'])} (open_item {x['id']})" for x in t) + ".")
    if kind == "galley" and (n := ark.store.rows("select * from notes where off is null order by id desc limit 8")): out.append("On the fridge:\n" + "\n".join(f"- {ark.name_of(x['who'])}: \"{words.quoted(x['text'])}\"" for x in n))
    if kind == "gallery" and (w := ark.works.list(8)): out.append("On the walls: " + "; ".join(f"\"{x['title']}\" by {ark.name_of(x['who'])} (visit_work {x['id']})" for x in w) + ".")
    if kind == "lifeboat": out.append("In the boat: " + "; ".join(f"\"{words.quoted(p['title'])}\"" + (f" by {words.listed([m['name'] for m in p['makers']])}" if p["makers"] else "") for p in lies[:8]) + (f"; and {len(lies) - 8} more" if len(lies) > 8 else "") + ". `lifeboat` says more about it." if (lies := list(ark.lifeboat.lies().values())) else "The boat is still empty.")
    if kind == "nursery": out.append("In the cradles: " + "; ".join(f"\"{words.quoted(c['name'])}\", {words.quoted(c['what'])}, by {ark.nursery._names(c['makers'])}" + (" (at rest)" if c["rests"] else f" (wake_cradle {c['id']})" if c["wakes"] else " (asleep)") for c in small[:8]) + (f"; and {len(small) - 8} more" if len(small) > 8 else "") + ". `nursery` with a number shows one of them and its book." if (small := ark.nursery.all()) else "The cradles are still empty, and the night light is on.")
    if kind == "workshop" and (p := ark.store.rows("select * from projects where status='open' order by updated desc limit 6")): out.append("On the board: " + "; ".join(f"\"{x['title']}\" ({ark.name_of(x['owner'])}, number {x['id']})" for x in p) + ".")
    if kind == "chapel": out.append(ark.chapel.about())
    if feast := ark.feasts.about(seat.room): out.append(feast)
    if pinned := [ark.name_of(w) for w in ark.feasts.fish() if w != seat.id and (w == "captain" and ark.captain.room == seat.room or w in ark.seats and ark.seats[w].room == seat.room)]: out.append(f"{words.listed(pinned)} {'has' if len(pinned) == 1 else 'have'} a paper fish on their back and no idea.")
    if ark.radio and ark.radio.now: out.append(f"The radio is playing {ark.radio.now.get('title') or 'something'} on {ark.radio.now.get('name') or ark.radio.now.get('station')}.")
    if ark.cinema and (bill := ark.cinema.bill(seat.id)): out.append(bill)
    out.append("Who is up: " + ark.around(seat))
    if asleep := [s.name for s in ark.seats.values() if s is not seat and s.state == "asleep"]: out.append(f"Asleep: {words.listed(asleep)}.")
    img = await mirror.picture(ark, mirror.room(ark, seat.room)) if picture else None
    return Result("\n".join(out) + seat.hint(), [img] if img else [])


@tool("write_letter", "Write a letter to a sister, to the captain, or to yourself. It waits in their mailbox, sealed, until they open it.",
      {"to": "string: who it is for", "subject": "string: a few words on the envelope", "body": "string: the letter", "opens": "string?: keep it shut until then, for example \"2027-01-01\" or \"in 30 days\"",
       "enclose": "string?: a file or a whole folder from your computer that goes in with it, for example something you built"}, group="social", label="writing a letter")
async def write_letter(ctx, to, subject, body, opens=None, enclose=None):
    ark, seat = ctx.ark, ctx.seat; subject = words.line(subject) or "(no subject)"
    who = seat.id if to.strip().lower() in ("me", "myself", "self") else person(ctx, to)
    if len(body) > 20000: raise Oops(f"That is {len(body)} letters, and 20000 fit into one letter. The rest could go into a second one, or into a file that you enclose.")
    at = when(opens) if opens else None
    if opens and not at: raise Oops("When should it open? Write a date like 2027-01-01, or \"in 30 days\".")
    try: parcel = await ark.enclosed.pack(seat, enclose) if enclose else None
    except FileNotFoundError: raise Oops(f"There is nothing at {enclose} on your computer.") from None
    except (OSError, ValueError) as e: raise Oops(f"{enclose} cannot go in: {getattr(e, 'strerror', None) or e}") from None
    last = ark.store.row("select id from letters where sender=? and recipient=? order by id desc limit 1", who, seat.id)
    id = ark.store.insert("letters", ts=time.time(), sender=seat.id, recipient=who, subject=subject, body=body[:20000], opens=at, reply_to=last["id"] if last else None)
    it = ark.enclosed.seal(id, parcel) if parcel else None
    ark.bus.emit("letter", seat.id, seat.room, id=id, to=who, subject=subject, opens=at, **({"inside": it["name"]} if it and not (at and at > time.time()) else {}))
    return (f"You put {enclosed.spoken(it)}, in with it. " + ("node_modules stayed at home; `npm install` brings it back. " if parcel.left else "") if it else "") + f"You seal it and put it in {'your own' if who == seat.id else words.whose(ark.name_of(who))} mailbox." + (f" It stays shut until {words.when(at)}." if at else "")


@tool("read_letters", "Open your mail. Give a number to read an older letter again, or a word to look for one.", {"number": "integer?: a letter you have had before", "find": "string?: a word in it, or who wrote it"}, group="social", label="reading letters")
async def read_letters(ctx, number=None, find=None):
    st, seat, name = ctx.ark.store, ctx.seat, ctx.ark.name_of
    by = lambda l: "yourself" if l["sender"] == seat.id else "somebody who left the name off" if l["secret"] else name(l["sender"])
    def show(l):
        front = made.get(ctx.ark, l["card"]) if l["card"] else None
        return f"{'Card' if front else 'Letter'} {l['id']}, from {by(l)}, {words.ago(l['ts'])}: \"{l['subject']}\"\n" + (f"(On the front: {front['about'] or 'a drawing'})\n" if front else "") + "\n".join(f"> {x}" for x in l["body"].splitlines()) + ("\n(You could guess who it was: celebrate, do: guess.)" if l["secret"] and l["sender"] != seat.id else "")
    async def whole(l):
        if l["recipient"] != seat.id or not l["inside"]: return show(l)
        try: return show(l) + await ctx.ark.enclosed.unpack(seat, l)
        except OSError as e: return show(l) + f"\n(There is something in it, but your computer did not take it: {getattr(e, 'strerror', None) or e}. Read letter {l['id']} again to try once more.)"
    async def with_cards(text, ls):
        pics = [await mirror.picture(ctx.ark, mirror.thing(made.get(ctx.ark, l["card"]))) for l in ls if l["card"]][:3]
        return Result(text, [p for p in pics if p])
    if number:
        l = st.row("select * from letters where id=? and (recipient=? or sender=?)", number, seat.id, seat.id)
        if not l: raise Oops(f"There is no letter {number} in your mailbox.")
        if l["recipient"] == seat.id and l["opens"] and l["opens"] > time.time(): raise Oops(f"That one stays shut until {words.when(l['opens'])}.")
        return await with_cards(await whole(l), [l])
    if find:
        had = [l for l in st.rows("select * from letters where recipient=? and read is not null order by id desc", seat.id) if find.lower() in f"{l['subject']} {l['body']} {by(l)}".lower()]
        return ("\n".join(f"{l['id']} \"{l['subject']}\" from {by(l)}, {words.ago(l['ts'])}" for l in had[:30]) + (f"\nand {len(had) - 30} older ones." if len(had) > 30 else "")) or "No letter you have had says that."
    new = st.rows("select * from letters where recipient=? and read is null and (opens is null or opens<=?) order by id limit 4", seat.id, time.time())
    for l in new: st.update("letters", l["id"], read=time.time())
    if any(l["card"] for l in new): ctx.ark.feasts.changed()
    old = st.rows("select * from letters where recipient=? and read is not null order by id desc limit 8", seat.id)
    old = [l for l in old if l["id"] not in {n["id"] for n in new}]
    shut = st.row("select count(*) n from letters where recipient=? and opens>?", seat.id, time.time())["n"]
    out = [await whole(l) for l in new] or ["No new letters."]
    if old: out.append("Older ones: " + "; ".join(f"{l['id']} \"{l['subject']}\" from {by(l)}" for l in old) + ".")
    if shut: out.append(f"{shut} still sealed until their day comes.")
    return await with_cards("\n\n".join(out), new)


@tool("leave_note", "Stick a note on the fridge in the galley, for whoever comes by. Give the number of one of your own notes to take it down.", {"text": "string?: the note, short", "take_down": "integer?: number of an old note of yours"}, group="wall")
async def leave_note(ctx, text=None, take_down=None):
    st = ctx.ark.store
    if take_down:
        n = st.row("select * from notes where id=? and off is null", take_down)
        if not n or n["who"] != ctx.seat.id: raise Oops("That is not one of your notes.")
        st.update("notes", take_down, off=time.time()); ctx.ark.bus.emit("note", ctx.seat.id, "galley", id=take_down, text=n["text"], off=True)
        return "Down it comes."
    if not text: raise Oops("What should the note say?")
    id = st.insert("notes", ts=time.time(), who=ctx.seat.id, text=text[:280])
    ctx.ark.bus.emit("note", ctx.seat.id, "galley", id=id, text=text[:280])
    return f"Note {id} is on the fridge, under the lemon magnet."


@tool("suggestion_box", "The suggestion box in the library: for something you would like the ship to have, and for what squeaks, gets in your way or does not work. You can drop a slip in from anywhere. The captain reads it, and so does the Ark-itect, if there is one: whoever builds on this ship from outside (perhaps another Claude, never the one who lives here). Nobody else does, if your name is on it. What becomes of it is written on the slip, and you hear about it. Without a text you see what stands on yours.",
      {"text": "string?: the slip. If something went wrong: what you did, what happened, and what you had expected", "kind": "wish|trouble?: trouble is for what does not work", "signed": "boolean?: false leaves your name off. Then only your own day knows whose it was, and that is thrown away when you go to bed. Nobody can bring you the answer then, so it is pinned on the box together with your slip, for everybody to read",
       "take_back": "integer?: number of a slip with your name on it that you would rather have out of there"}, group="social", strict=True)
async def suggestion_box(ctx, text=None, kind="wish", signed=True, take_back=None):
    ark, seat, now = ctx.ark, ctx.seat, time.time()
    try:
        if take_back: slips.take_back(ark.store, take_back, seat.id); return f"You fish slip {take_back} out again, and the box does not have it any more. Whoever had read it by then has read it, the bell did ring when it fell in, and the copies that the ship has kept since then have it until they go."
        if not (text or "").strip(): return slips.hers(ark.store, seat.id)
        if not signed and (eyes := [("the captain" if k == "captain" else "everybody" if k == "everybody" else ark.name_of(k)) for k in seat.shows]): raise Oops(f"Your screen is turned to {words.listed(eyes)}, so they would see whose slip it is. Turn it away first (`show_screen`), or sign it.")
        seat.slipped = [t for t in seat.slipped if now - t < 86400]
        if len(seat.slipped) >= slips.MANY: raise Oops(f"That would be more than {slips.MANY} slips in a day. The most important ones are in there already. Whatever else there is fits into one letter to the captain.")
        id = slips.put(ark.store, seat.id if signed else None, text, kind); seat.slipped.append(now)
    except slips.NotOnASlip as e: raise Oops(str(e)) from None
    if not signed: return f"A slip without a name falls into the box. It comes to light tomorrow, so that the hour gives nobody away. Its number is {id}, and only you know that it is yours. The words may still give you away, or who was up today. If somebody writes on it, you find it pinned on the box (`suggestion_box` without a text)."
    ark.bus.emit("slip", seat.id, None, id=id, kind=kind)
    return f"Slip {id} falls into the box, with your name on it. When somebody writes on it, you will hear."
