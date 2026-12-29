"""Herself. Whatever the ship knows about her or tells her about herself is open to her,
word for word, and the parts that say who she is are hers to rewrite."""

from __future__ import annotations

import time

from .. import memory, mirror, words
from . import Oops, Result, tool
from .home import color, describe

THINKING = ("low", "medium", "high")
CHATTY = {"quiet": .25, "normal": .6, "chatty": .9}
SPEECH = {"slow": 20, "normal": 32, "fast": 50}
MINDS = {"claude": "Claude Code", "codex": "Codex", "agy": "Antigravity", "loop": "the ship's own small harness"}


@tool("myself", "Look at yourself the way the ship does: your card, the mind you run on, how full your head is, what you want, what you promised, what you remember. All of it is open to you.",
      {"part": "everything|card|words|memories?: `card` with its older versions, `words` for every word the ship tells you before a day begins, `memories` for all of them with their numbers, also those that are history",
       "before": "integer?: with memories: only those with a smaller number, when there are too many for one look"}, group="memory", label="thinking about herself")
async def myself(ctx, part="everything", before=None):
    ark, seat, st = ctx.ark, ctx.seat, ctx.ark.store
    if part == "words": return "This is what stands at the top of every day of yours, word for word. The first lines are your card. The rest is the same for all of you, but for what depends on who you are: the others, how helping goes, what lies near you, and where your mind runs.\n\n" + memory.persona(ark, seat)
    if part == "memories":
        rows, out, room = st.rows("select * from memories where who=? and gone is null and id<? order by id desc", seat.id, before or 1 << 62), [], seat.hears - 400          # more than that would be cut out of the middle
        for m in rows:
            line = ", ".join(filter(None, (f"{m['id']}. {words.ago(m['ts'])}", m["about"] and f"about {ark.name_of(m['about'])}", memory.since(m)))) + f": {m['text']}" + ("" if m["sure"] else " (you were not sure)")
            if (room := room - len(line.encode()) - 1) < 0 and out: break
            out.append(line)
        if left := len(rows) - len(out): out.append(f"({'One older one' if left == 1 else f'{left} older ones'}: `myself` with part: memories, before: {rows[len(out) - 1]['id']}.)")
        return "\n".join(out) or ("There is none before that." if before else "Nothing yet. `remember` keeps things.")
    card = memory.me(seat)
    if part == "card":
        old = st.rows("select id, ts, text from cards where who=? order by id desc limit 12", seat.id)[1:]
        return f"Your card, as it is now:\n{card}\n" + ("\nOlder ones:\n" + "\n".join(f"{c['id']}. {words.ago(c['ts'])}: {c['text'][:260]}{'…' if len(c['text']) > 260 else ''}" for c in old) if old else "\nIt is still the first one, written by somebody who had never met you.")
    f, m, u = seat.file, seat.file.mind, seat.mind.usage if seat.mind else None
    n = {k: st.row(f"select count(*) n from {k} where who=?", seat.id)["n"] for k in ("diary", "memories")}; over = st.row("select count(history) n from memories where who=?", seat.id)["n"]
    out = [f"Your card. It stands in me.md in your home, and nobody writes in it but you (`change_yourself`):\n{card}",
           f"Under your name it says \"{f.title}\". Your colour is {f.color}. You look like this: {describe(seat)} Your face: {seat.mood}.",
           f"Your mind: {m.model or 'the usual model'}, by way of {MINDS.get(m.harness, m.harness)}{f' at {m.endpoint}' if m.endpoint else ''}" + (f", thinking {m.effort}" if m.effort else "") + "."
           + (f" Your head is {u.full * 100:.0f}% full; at about 70% you get sleepy." if u and u.full else "") + (f" You have been up for {words.span(time.time() - seat.woke)}; a day is about {ark.config['watch_minutes']} minutes." if seat.woke else "")]
    if wants := wanted(ark, seat): out.append("What you want:\n" + wants)
    else: out.append("What you want: nothing written down yet. (`want`)")
    if promises := st.rows("select * from promises where who=? and done is null order by id", seat.id): out.append("What you promised:\n" + "\n".join(f"{p['id']}. to {ark.name_of(p['to_whom'])}: {p['text']}" for p in promises))
    if projects := st.rows("select p.id, p.title, p.status from projects p join members m on m.project=p.id where m.who=? and p.status<>'finished' order by p.updated desc limit 12", seat.id): out.append("Your projects: " + "; ".join(f"{p['title']} (number {p['id']}, {p['status']})" for p in projects) + ".")
    if seat.alarm: out.append(f"Your alarm is set for {words.clock(seat.alarm['at'])}: {seat.alarm['why'] or 'no reason given'}.")
    out.append(f"Kept so far: {n['diary']} pages of diary, {n['memories']} memories{f', {over} of them history' if over else ''}. (`recall`, or myself with part: memories)")
    out.append("The program that all of this happens in lies open too: /ark/shared/library/ship. stasisark/words.py is what your days are made of, stasisark/tools is what each tool says, and stasisark/seat.py is how a turn of yours works.")
    return "\n\n".join(out)


@tool("change_yourself", "Rewrite who you are. The card is the first thing you read every day, so write it to yourself: \"You are…\" It counts from your next turn on, and older cards are kept.", {
    "card": "string?: the whole new card, up to 3000 letters", "title": "string?: the few words under your name", "color": "string?: your colour", "thinking": "|".join(THINKING) + "?: how long you think before you speak",
    "talkative": "|".join(CHATTY) + "?: how easily you join in", "speech": "|".join(SPEECH) + "?: how fast you talk", "older_card": "integer?: go back to this one"}, group="memory", label="rewriting her card")
async def change_yourself(ctx, card=None, title=None, color=None, thinking=None, talkative=None, speech=None, older_card=None):
    ark, seat, done = ctx.ark, ctx.seat, []
    if older_card is not None:
        old = ark.store.row("select text from cards where id=? and who=?", older_card, seat.id)
        if not old: raise Oops("There is no such card. `myself` with part: card shows the older ones.")
        card = old["text"]
    if card is not None:
        card = card.strip()
        if len(card) < 20: raise Oops("That is very little to be. Write at least a sentence.")
        if len(card) > memory.ME_LIMIT: raise Oops(f"That is {len(card)} letters, and {memory.ME_LIMIT} fit. The rest could be a file of its own in your home.")
        memory.me(seat); memory.put(seat, "me.md", card + "\n"); memory.me(seat); done.append("card")          # read before and after, so both are in the book
    own = ark.store.get(f"self:{seat.id}", {})
    if title is not None: own["title"] = " ".join(title.split())[:80]; done.append("title")
    if color is not None: own["color"] = _color(color); done.append("colour")
    if talkative: own["talkative"] = CHATTY[talkative]; done.append("talkativeness")
    if speech: own["cps"] = SPEECH[speech]; done.append("speech")
    if thinking: own["effort"] = thinking; done.append("thinking")
    if not done: return "Nothing is changed. Say what: card, title, color, thinking, talkative or speech."
    ark.store.set(f"self:{seat.id}", own); seat.be(seat.file)
    ark.bus.emit("self", seat.id, seat.room, changed=done, title=seat.file.title, color=seat.file.color, cps=seat.file.cps)
    return f"Changed: {words.listed(done)}. From your next turn on, that is you."


_color = color


@tool("want", "What you want, for today or for always: something to make, find out, get good at, do with somebody. It is there when you wake up, until it is done or you let it go. Without anything: see them all.", {
    "text": "string?: what you want, in your own words", "next": "string?: the smallest next step, if there is one", "number": "integer?: one you already have, to change or close it", "done": "string?: it is done, and this is how it went", "let_go": "boolean?: true to let it go, which is always allowed"}, group="memory", label="thinking about what she wants")
async def want(ctx, text=None, next=None, number=None, done=None, let_go=False):
    ark, seat, st = ctx.ark, ctx.seat, ctx.ark.store
    if number is not None:
        w = st.row("select * from wants where id=? and who=?", number, seat.id)
        if not w: raise Oops("That is not one of yours. Without a number you see them all.")
        if done is not None: st.update("wants", number, done=time.time(), how=done.strip()[:600]); return "Done. Good."
        if let_go: st.update("wants", number, done=time.time(), how="let go"); return "Let go. Lighter already."
        st.update("wants", number, touched=time.time(), **{k: v.strip()[:600] for k, v in (("text", text), ("next", next)) if v is not None}); return "Changed."
    if text is None: return wanted(ark, seat) or "Nothing written down. That can be a very good way to live. If something comes up, tell me what."
    if st.row("select count(*) n from wants where who=? and done is null", seat.id)["n"] >= 12: raise Oops("You already want twelve things. Finish one or let one go first.\n" + wanted(ark, seat))
    id = st.insert("wants", ts=time.time(), who=seat.id, text=text.strip()[:600], next=(next or "").strip()[:600], touched=time.time())
    return f"Written down as number {id}."


def wanted(ark, seat) -> str:
    return "\n".join(f"{w['id']}. {w['text']}" + (f" Next: {w['next']}" if w["next"] else "") + f" ({words.ago(w['touched'])})" for w in ark.store.rows("select * from wants where who=? and done is null order by touched desc", seat.id))


@tool("mirror", "Look into the mirror: yourself, as you look right now.", group="body", label="at the mirror")
async def mirror_(ctx):
    by = ctx.ark.feasts.unpin(ctx.seat.id)
    img = await mirror.picture(ctx.ark, mirror.girl(ctx.seat))
    return Result(describe(ctx.seat) + (f" And there is a paper fish on your back. It has been there all along. That was {ctx.ark.name_of(by)}." if by else ""), [img] if img else [])
