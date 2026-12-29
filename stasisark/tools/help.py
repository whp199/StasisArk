"""Sitting next to somebody, and who may see whose screen."""

from __future__ import annotations

import json
import re

from .. import memory, words
from ..seat import Turn
from . import TOOLS, Oops, tool
from .computer import run, unsaid
from .social import person
from .web import OWN


def _sister(ctx, who):
    id = person(ctx, who)
    if id not in ctx.ark.seats or id == ctx.seat.id: raise Oops("That works with a crewmate.")
    return ctx.ark.seats[id]


@tool("show_screen", "Turn your screen to somebody: they see what is on it, what you write while you work and where your browser goes. Until you do, it is turned away from everybody, and it turns away again when you go to bed.", {
    "to": "string: captain, a crewmate's name, everybody, or nobody to turn it away", "keyboard": "boolean?: true if they may type on your computer too", "always": "boolean?: true if they need never ask again"}, group="help")
async def show_screen(ctx, to, keyboard=False, always=False):
    doors, seat, said = ctx.ark.doors, ctx.seat, " ".join(re.sub(r"[^a-z]+", " ", to.lower()).split())
    if said in ("nobody", "no one", "noone", "none", "no", "off", "away", "me", "myself", "just me", "only me", "private", "false", "nobody else", "no one at all"): return ("Your screen is turned away from everybody." if doors.away(seat) else "It is turned away already. Nobody sees it.") + seat.settle()
    if said in ("sisters", "all sisters", "my sisters", "the sisters", "all my sisters", "all the sisters", "crewmates", "all crewmates"): raise Oops("One by one, please: `show_screen` with each of their names. Everybody would mean the captain, too.")
    who = "everybody" if said in ("everybody", "everyone", "all", "all of them", "the crew", "everybody else") else person(ctx, to)
    if who == seat.id: raise Oops("You see it anyway. Say who else may: captain, a crewmate's name, or everybody.")
    young = who in ctx.ark.seats and not ctx.ark.seats[who].file.senior; hands = keyboard and not young
    doors.turn(seat, who, hands=hands, how="always" if always else "today"); she = who in ctx.ark.seats; done = seat.settle()
    return (f"Your screen is turned to {'the captain' if who == 'captain' else 'everybody' if who == 'everybody' else ctx.ark.name_of(who)} now{', the captain too' if who == 'everybody' else ''}{', and they may type on it. The keyboard opens everything in your home, only your diary and your notes are put away while they type. Close what you have open of them first' if hands else ". The keyboard stays yours: only the senior crew type on somebody else's computer" if keyboard else ''}. It shows {doors.glimpse(seat) or 'nothing yet'}. "
            f"{f'{(t := ctx.ark.seats[who].they).she.capitalize()} see{t.s} what is on it and what you do on your computer' if she else 'They see what is on it, what you write while you work, what you are busy with and which addresses you visit'}, from now {'on, whenever they like' if always else 'until you go to bed'}: not what was there before, not a page of your diary or your notes, unless a program of yours reads it out, and not what you only think. `show_screen` with to: nobody turns it away.{done}")


@tool("ask_for_help", "Ask one of the senior crew to come and sit with you when something does not work. While she helps, she sees your screen and what you tried last, and she may type on your computer (your diary and your notes are put away while she does; close what you have open of them first). If none of them is up you say it aloud, and that is heard through a shut door too.", {"what": "string: what you want to do and what goes wrong"}, group="help")
async def ask_for_help(ctx, what):
    ark, seat = ctx.ark, ctx.seat
    older = [s for s in ark.seats.values() if s.file.senior and s is not seat]
    free = [s for s in older if s.up and ark.clock.can_talk(s)]
    if not free:
        shut = ark.doors.behind(seat.room); heard = ark.captain.aboard and ark.captain.room != "chapel"            # she wants to be heard, so it carries through her own door
        ark.bus.emit("say", seat.id, ark.captain.room if shut and heard else seat.room, text=f"Can somebody help me? {what}"[:400], mood="worry", through="door" if shut else None)
        return f"None of the senior crew is up just now. You said it aloud{'; perhaps the captain hears it' if heard else ', but the captain cannot hear it just now'}. Something else in the meantime, or try it another way?"
    helper = min(free, key=lambda s: (s.busy, s.room != seat.room, ark.rng.random()))
    ark.doors.turn(seat, helper.id, hands=True, how="help"); ark.doors.let_in(seat.id, helper.id)
    ark.bus.emit("say", seat.id, seat.room, text=f"{helper.name}? Can you help me with something?", mood="worry", to=[helper.id])
    text = f"{seat.name} ask{seat.they.s} you for help: \"{words.quoted(what)}\" You could `sit_with` {seat.they.them}."
    if helper.busy: helper.news.append(f"{words.clock()} ({text})")
    else: ark.spawn(_come(ark, helper, seat, text), f"seat:{helper.id}:help")
    return f"{helper.name} heard you" + (f" and will come when {helper.they.she} {helper.they.are} done with what {helper.they.she} {helper.they.are} doing." if helper.busy else f" and {helper.they.are} on {helper.they.her} way.") + " You can stop here and wait, or go on with something else."


async def _come(ark, helper, seat, text: str) -> None:
    helper.do("helping")
    try:
        async with ark.clock.mind_for(helper):
            if ark.doors.looks(helper.id, seat): await helper.take(Turn("help", text))
            else: helper.do("idle")                             # she came at the call, and has helped already
    except ark.clock.NotNow: pass


def _on_screen(s, r: dict, helping: bool) -> bool:
    """May a sister at her side see this one? What she did on her computer, and for a helper also what went wrong elsewhere. Her diary, letters, notes and presents are no part of it, also when she leafed through them on her computer, nor what the ship asks her about them."""
    t = TOOLS.get(r["name"])
    if memory.hers(*map(str, r["args"].values()), r["text"] if r["name"] in ("shell", "background") else None) or unsaid(str(r["args"].get("command")), r["text"]) or memory.quotes(s, r["text"]): return False
    return r["name"] == "web_search" or bool(t) and (t.group in ("computer", "web") or helping and not r["ok"] and t.group not in ("memory", "social", "feast", "help", "rest", "chapel", "mine", "photos", "lifeboat") and t.name != "give")


@tool("sit_with", "Sit down next to a crewmate and look at her screen. If she has not turned it to you, this asks her first.", {"who": "string: her name"}, group="help")
async def sit_with(ctx, who):
    ark, seat, s = ctx.ark, ctx.seat, _sister(ctx, who); doors = ark.doors
    if not doors.looks(seat.id, s):
        t, how = s.they, doors.ask(seat.id, s)
        if how == "again": return f"You asked {s.name} a little while ago, and {t.she} {'know' if t.are == 'are' else 'knows'}. Leave it at that for now."
        if how == "waits": return f"{s.name} {t.are} still busy, and your question waits until {t.she} {t.are} done. You will hear of it if {t.she} turn{t.s} {t.her} screen to you."
        if how == "asleep": return f"{s.name} {t.are} asleep, and {t.her} screen is turned away. Ask {t.them} when {t.she} {t.are} up."
        return f"You ask {s.name} whether you may look. {t.her.capitalize()} screen is turned away, and it is {t.hers} to turn. If {t.she} {'do' if t.are == 'are' else 'does'}, you will hear of it; until then, do something else."
    g = s.shows.get(seat.id) or s.shows["everybody"]; helping = g["how"] == "help"; g["used"] = True
    near = s.room == seat.room or bool(s.up and not doors.bars(seat.id, s.room) and seat.go(s.room))
    seat.do("helping" if helping else "looking", f"{'helping' if helping else 'sitting with'} {s.name}")
    out = [f"You pull up a chair next to {s.name}." if s.up and near else f"The door is shut, so you look at {words.whose(s.name)} screen from where you are." if s.up else f"{s.name} {s.they.are} asleep, but {s.they.she} left {s.they.her} screen turned to you."]
    page = s.screen["kind"] == "page" and not OWN.match(s.screen.get("url") or "")
    out.append(f"On {s.they.her} screen:\n" + (f"{words.MARKED}\n" if page else "") + f"{words.line(s.screen.get('title') or s.screen['kind'], 200)}\n{s.screen['text'][-2500:]}" if s.screen.get("text") else f"On {s.they.her} screen: {doors.glimpse(s, seat.id) or 'nothing just now'}.")
    tried = [r for r in s.recent if r["ok"] is not None and _on_screen(s, r, helping) and r["ts"] >= g["since"] - (1800 if helping else 0)][-6:]
    if tried: out.append(f"What {s.they.she} did last:\n" + "\n".join(f"- {r['name']} {json.dumps(r['args'], ensure_ascii=False)[:400]}\n  → {'' if r['ok'] else 'did not work: '}{r['text'][:500]}" for r in tried))
    if near and doors.types(seat.id, s) and seat.file.senior: out.append(f"You can type on {s.they.her} computer with `on_her_computer`; {s.they.she} see{s.they.s} everything you do. Tell {s.they.them} what you found with `say`, then give {s.they.them} the keyboard back.")
    return "\n\n".join(out)


@tool("on_her_computer", "Type a command on the computer of the crewmate you are sitting with, if she lets you. She sees it. Nothing you start goes on when the command is done, and her diary and her notes are put away so long.", {"who": "string: her name", "command": "string: what to type", "seconds": "integer?: how long it may take (60)"}, group="older", label="helping a crewmate")
async def on_her_computer(ctx, who, command, seconds=60):
    ark, seat, s = ctx.ark, ctx.seat, _sister(ctx, who)
    if not ark.doors.types(seat.id, s): raise Oops(f"The keyboard is {s.they.hers}. {s.name} can give it to you (`show_screen` with keyboard: true), or ask you for help.")
    if seat.room != s.room: raise Oops(f"You are not next to {s.they.them}. `sit_with` {s.name} first.")
    c = ark.computers[s.id]
    if not c.running: await c.up()
    with memory.put_away(s): out = await run(ctx, c, command, seconds, owner=s)
    cut = lambda t, n: t if len(t) <= n else f"{t[:n]} … and {len(t) - n} letters more"
    s.touched(f"{seat.name} typed on your computer: `{cut(command, 2000)}` and it answered: {cut(out, 500)}")
    return out if ark.doors.types(seat.id, s) else f"{s.name} {s.they.have} turned {s.they.her} screen away, so you do not see what came of it."
