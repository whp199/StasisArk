"""What she keeps."""

from __future__ import annotations

import time

from .. import memory
from ..store import day
from . import Oops, tool
from .social import person


@tool("remember", "Keep something for good: a moment, a fact, what somebody likes. In your own words, one thing at a time.",
      {"text": "string: what you want to know when you wake up some other day", "about": "string?: a name, if it is about somebody", "sure": "boolean?: false if you are not certain"}, group="memory")
async def remember(ctx, text, about="", sure=True):
    who = ctx.ark.find_person(about) if about else ""
    memory.remember(ctx.ark, ctx.seat, text.strip()[:1200], who or "", sure=sure)
    return "Kept." if len(text.strip()) <= 1200 else f"Kept, up to \"{text.strip()[1160:1200]}\". A note holds 1200 letters, so the rest needs another one."


@tool("recall", "Search your diary, your memories, and things people said while you were there.", {"what": "string: a few words"}, group="memory", label="thinking back")
async def recall(ctx, what):
    return memory.recall(ctx.ark, ctx.seat, what) or "Nothing comes back. Perhaps it was before your time, or nobody wrote it down."


@tool("diary", "Write a page in your diary, as often as you like and about anything. It is yours alone. When you wake up next, your last pages are what you know about today.",
      {"line": "string: the page in one sentence, or the day", "page": "string: what happened and what it was like, and a word to yourself for tomorrow"}, group="memory", label="writing in her diary")
async def diary(ctx, line, page):
    memory.write_diary(ctx.ark, ctx.seat, line.strip()[:240], page.strip()[:8000])
    return "Written." if len(page.strip()) <= 8000 else f"Written, up to \"{page.strip()[7960:8000]}\". A page holds 8000 letters, so the rest needs another one."


@tool("promise", "Write down something you told somebody you would do. Give a number to cross one off.",
      {"text": "string?: what you promised", "to": "string?: whom", "by": "string?: when, if it matters", "kept": "integer?: number of a promise you have kept"}, group="memory")
async def promise(ctx, text=None, to=None, by=None, kept=None):
    st, seat = ctx.ark.store, ctx.seat
    if kept:
        if not st.row("select 1 from promises where id=? and who=?", kept, seat.id): raise Oops("That is not one of your promises.")
        st.update("promises", kept, done=time.time()); return "Kept, and crossed off."
    if not text:
        rows = st.rows("select * from promises where who=? and done is null order by id", seat.id)
        return "\n".join(f"{p['id']}. to {ctx.ark.name_of(p['to_whom'])}: {p['text']}" + (f" (by {p['due']})" if p["due"] else "") for p in rows) or "You have no open promises."
    id = st.insert("promises", ts=time.time(), who=seat.id, to_whom=person(ctx, to) if to else seat.id, text=text[:400], due=(by or "")[:80])
    memory.put(seat, "promises.md", f"- {day()} {text}\n", append=True)
    return f"Noted as promise {id}."
