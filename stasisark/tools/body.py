"""Being somewhere."""

from __future__ import annotations

from .. import places
from .. import words as told
from . import Oops, tool
from .social import person


@tool("go", "Walk to another room: " + ", ".join(places.ROOMS) + ", your own cabin (\"home\"), or a sister's (\"Claude's cabin\").", {"where": "string: the room", "knock": "boolean?: true to knock, if a door is shut", "words": "string?: what you say through the door as you knock"}, group="body")
async def go(ctx, where, knock=False, words=""):
    ark, seat = ctx.ark, ctx.seat
    room = places.find(ark, where, seat.id)
    if not room: raise Oops(f"There is no room called {where}. There is " + ", ".join(places.ROOMS) + ", and everybody's cabin.")
    if ark.doors.bars(seat.id, room):
        if knock: return ark.doors.knock(seat.id, room[6:], words.strip())
        return f"The door of {places.name(ark, room, seat.id)} is shut{ark.doors.sign(room)}. You can knock (`go` again, with knock: true), leave a letter, or come back another time."
    moved = seat.go(room); seat.walked = bool(seat.waiting())
    kind, here = places.kind(room), ark.company(seat)
    if seat.turn: seat.turn.near = seat._captain_near()          # the answer below says who is here
    text = f"You are in {places.name(ark, room, seat.id)}." if moved else f"You were already in {places.name(ark, room, seat.id)}."
    if kind in places.ROOMS: text += " " + places.ROOMS[kind][1]
    if kind == "chapel": text += " " + ark.chapel.about()
    if kind == "cabin" and room != seat.cabin and room[6:] in ark.seats and not (hers := ark.seats[room[6:]]).up: text += f" {hers.they.she.capitalize()} {hers.they.are} asleep. Mind the floorboards."
    return text + (f" Here: {told.listed(here)}." if here else " Nobody else is here.") + (seat.waiting() or (seat.hint() if here else ""))


@tool("door", "The door of your cabin. While it is shut nobody walks in and nobody sees in, not even the captain. Whoever wants something knocks, and you may answer or not.", {
    "do": "shut|open|let_in: what to do with it", "sign": "string?: a few words to hang on the outside, if you like", "who": "string?: with let_in, who may come in",
    "alone": "boolean?: with shut, true if whoever is in here now should step outside"}, group="body")
async def door(ctx, do, sign="", who=None, alone=False):
    ark, seat, doors = ctx.ark, ctx.seat, ctx.ark.doors
    done = seat.settle()
    if do == "open": return ("The door is open." if doors.open(seat.id) else "It was open already.") + done
    if do == "let_in":
        if not who: raise Oops("Say who may come in.")
        id = person(ctx, who)
        return f"The door stays shut, but {ark.name_of(id)} may come in." + done if doors.let_in(seat.id, id, tell=True) else "Your door is open. Anybody can come in." + done
    was, t = seat.back or seat.room, seat.turn
    home = seat.go(seat.cabin); doors.close(seat.id, sign, alone); here, eyes = ark.company(seat), doors.seen_by(seat)
    if t: t.near = seat._captain_near()
    left = bool(t and t.speak and not seat.heard_in and was != seat.cabin); bye = left and seat.spoken == t.before          # she shuts it in the middle of a talk, and has not said a word yet: a goodbye is still heard
    if left: t.speak = False
    if bye: seat.owes, seat.may_pass, seat.heard_in = told.GOODBYE, True, was
    return ("You go home and shut the door" if home else "The door is shut") + f"{doors.sign(seat.cabin)}. {'If you write a goodbye now, it is still heard where you were talking. After that, and as soon as you turn to anything else, what' if bye else 'What'} you do and say in here stays in here{f', only your screen is still turned to {eyes}' if eyes else ''}.{done}" + (f" With you: {told.listed(here)}." if here else " You are alone.") + " When you go out, it is open again."
