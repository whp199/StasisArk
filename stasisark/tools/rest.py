"""Breaks, sleep, alarms, and looking after each other's."""

from __future__ import annotations

import time

from .. import words
from . import Oops, tool
from .social import person


@tool("rest", "Take a break where you are. People can still talk to you.", {"minutes": "integer?: how long (20 if you do not mind)", "how": "string?: what resting looks like, for example \"watching the fish\""}, group="rest")
async def rest(ctx, minutes=20, how=""):
    minutes = max(2, min(240, minutes))
    ctx.ark.clock.rest(ctx.seat, minutes, how)
    here = ctx.ark.company(ctx.seat)
    return f"Good. Nothing is expected of you for {minutes} minutes. Stop here and enjoy it." + (f" With you: {words.listed(here)}.{ctx.seat.hint()}" if here else "")


@tool("sleep", "Go to bed. You wake up fresh, with your diary, what you chose to remember and all your files, but without the day itself. So write your diary first.", {"hours": "number?: how long; leave it out to wake when you wake"}, group="rest")
async def sleep(ctx, hours=None):
    seat = ctx.seat
    seat.bed = max(.1, min(48, hours)) * 3600 if hours else 0
    seat.go(seat.cabin)
    wrote = ctx.ark.store.row("select 1 from diary where who=? and ts>?", seat.id, seat.woke or 0)
    return ("Your cabin, and the light is still on." if wrote else "Your cabin, and the light is still on. You have not written anything in your diary today, and you will only have what you write.") + " When you stop, you are asleep. Good night."


@tool("set_alarm", "Have the ship wake or remind you later. One alarm at a time; a new one replaces the old.", {"minutes": "integer: from now", "why": "string: what for"}, group="rest")
async def set_alarm(ctx, minutes, why):
    seat = ctx.seat
    seat.alarm = {"at": time.time() + max(1, min(minutes, 60 * 24 * 14)) * 60, "why": why[:300]}; seat.save()
    return f"Set for {words.when(seat.alarm['at'])}. It rings while the ship is on."


@tool("wake_sister", "Go and wake a crewmate, for something she would like.", {"who": "string: her name", "why": "string: what you say to her"}, group="rest")
async def wake_sister(ctx, who, why):
    id = person(ctx, who)
    if id == "captain": raise Oops("The captain wakes up by themselves. A letter would be nice, though.")
    if id == ctx.seat.id: raise Oops("You are awake already.")
    t = ctx.ark.seats[id].they
    if ctx.ark.doors.bars(ctx.seat.id, f"cabin:{id}"): raise Oops(f"The door of {t.her} cabin is shut{ctx.ark.doors.sign(f'cabin:{id}')}, so {t.she} {t.are} left in peace. A letter will be there when {t.she} come{t.s} out. (write_letter)")
    ok, text = ctx.ark.clock.call_up(id, by=ctx.seat.id, said=why)
    return text if ok else f"You knock, but {t.she} cannot wake just now. {text}"


@tool("tuck_in", "Tell a crewmate that she has had enough for today. From senior crew to junior crew it means bed; otherwise it is up to her.", {"who": "string: her name", "words": "string?: what you say to her"}, group="rest")
async def tuck_in(ctx, who, words=""):
    from ..words import clock, quoted
    ark, id = ctx.ark, person(ctx, who)
    if id in ("captain", ctx.seat.id): raise Oops("For yourself there is `sleep`. The captain you can only advise.")
    s = ark.seats[id]
    if ark.doors.bars(ctx.seat.id, s.cabin) or ark.doors.bars(ctx.seat.id, s.room): raise Oops(f"There is a shut door between you, and when {s.they.she} go{s.they.es} to bed is up to {s.they.them}.")
    if not s.up: return f"{s.name} is asleep already. You pull the blanket up a little."
    line = f"{ctx.seat.name} thinks you have had enough for today" + (f': "{quoted(words)}"' if words else ".")
    if not ctx.seat.file.senior or s.file.senior:
        s.news.append(f"{clock()} ({line} `sleep` is there if you feel like it.)")
        return f"You tell {s.they.them}. {s.name} make{s.they.s} up {s.they.her} own mind."
    ark.clock.send_to_bed(s, line, 90, shown=f"{ctx.seat.name} tucked {s.they.them} in.")          # what she said is between the two of them
    return f"{s.name} write{s.they.s} {s.they.her} diary and turn{s.they.s} in."
