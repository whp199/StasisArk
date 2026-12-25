"""Things made together: the board in the workshop, and the jar of ideas."""

from __future__ import annotations

import re
import time

from .. import safe, words
from . import Oops, tool
from .social import person


def _get(ctx, number) -> dict:
    p = ctx.ark.store.row("select * from projects where id=?", number)
    if not p: raise Oops(f"There is no project {number}. `projects` shows the board.")
    return p


def _who(ctx, id) -> list[str]: return [r["who"] for r in ctx.ark.store.rows("select who from members where project=?", id)]


def write_down(ark, id: int, who: str, text: str) -> None:
    ark.store.insert("project_log", project=id, ts=time.time(), who=who, text=text[:1000])
    ark.store.update("projects", id, updated=time.time())


@tool("projects", "The board in the workshop: what everybody is making.", group="projects")
async def projects(ctx):
    st, name = ctx.ark.store, ctx.ark.name_of
    rows = st.rows("select * from projects where status in ('open','paused') order by status, updated desc limit 20")
    out = [f"{p['id']}. \"{p['title']}\" by {words.listed([name(w) for w in _who(ctx, p['id'])])}, {p['status']}, touched {words.ago(p['updated'])}. {p['about'][:200]}" for p in rows]
    if done := st.rows("select title from projects where status='finished' order by updated desc limit 6"): out.append("Finished lately: " + ", ".join(f"\"{p['title']}\"" for p in done) + ".")
    ideas = st.rows("select * from ideas where taken is null and done is null and (to_whom is null or to_whom='' or to_whom=?) order by id desc limit 5", ctx.seat.id)
    if ideas: out.append("In the jar of ideas:\n" + "\n".join(f"- {i['id']}: \"{words.quoted(i['text'][:240])}\"" + (f" (for {name(i['to_whom'])})" if i["to_whom"] else "") for i in ideas))
    return "\n".join(out) or "The board is empty. That is either peaceful or an invitation."


@tool("start_project", "Put something you want to make on the board. It gets a folder that everybody can reach, /ark/shared/projects/<name>.",
      {"title": "string: what it is called", "about": "string: what it will be, in a sentence or two", "with_whom": "strings?: sisters you would like to do it with"}, group="projects", label="starting something")
async def start_project(ctx, title, about, with_whom=None):
    ark, seat, st = ctx.ark, ctx.seat, ctx.ark.store; title = words.line(title) or "something without a name"
    slug = base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or "project"
    n = 2
    while st.row("select 1 from projects where slug=?", slug): slug = f"{base}-{n}"; n += 1
    guests = [person(ctx, w) for w in with_whom or []]
    ark.paths.make()                    # somebody may have moved the folder of all projects
    try: safe.folder_beneath(ark.paths.projects, slug)
    except OSError: raise Oops(f"Something that is not a folder lies at /ark/shared/projects/{slug}. Move it away, or take another title.") from None
    id = st.insert("projects", slug=slug, title=title, about=words.line(about, 1000), owner=seat.id, status="open", created=time.time(), updated=time.time())
    st.insert("members", project=id, who=seat.id)
    ark.bus.emit("project", seat.id, seat.room, id=id, title=title, action="start", note=about[:300])
    for g in guests:
        if g in ark.seats and g != seat.id: ark.seats[g].news.append(f"{words.clock()} ({seat.name} would like to make something with you: \"{words.quoted(title)}\". {words.quoted(about[:200])} If you like the idea: project {id}, join.)")
    return f"\"{title}\" is on the board as number {id}. Its folder is /ark/shared/projects/{slug}." + (f" You asked {words.listed([ark.name_of(g) for g in guests])}." if guests else "")


@tool("project", "Look at a project, join it, leave a note in its log, pause it, pick it up again, or call it finished. Pausing is not failing.",
      {"number": "integer: from the board", "do": "look|join|note|pause|resume|finish: what", "note": "string?: a line for the others: what you did, what is next, what is stuck"}, group="projects")
async def project(ctx, number, do, note=None):
    ark, seat, st, p = ctx.ark, ctx.seat, ctx.ark.store, _get(ctx, number)
    mine = seat.id in _who(ctx, number)
    if do == "look":
        log = st.rows("select * from project_log where project=? order by id desc limit 10", number)
        return f"\"{p['title']}\" ({p['status']}), with {words.listed([ark.name_of(w) for w in _who(ctx, number)])}. {p['about']}\nFolder: /ark/shared/projects/{p['slug']}" + ("\nLog:\n" + "\n".join(f"- {ark.name_of(l['who'])}, {words.ago(l['ts'])}: {words.quoted(l['text'])}" for l in reversed(log)) if log else "")
    if do != "join" and not mine: raise Oops("You are not part of this one yet. Join first, or just tell them what you think.")
    if do == "note" and not note: raise Oops("What should the note say?")
    if do == "join" and not mine: st.insert("members", project=number, who=seat.id)
    if status := {"pause": "paused", "resume": "open", "finish": "finished"}.get(do): st.update("projects", number, status=status)
    write_down(ark, number, seat.id, note or {"join": "joined", "pause": "paused it", "resume": "picked it up again", "finish": "called it finished"}[do])
    ark.bus.emit("project", seat.id, seat.room, id=number, title=p["title"], action="log" if do == "note" else do, note=(note or "")[:300] or None)
    return {"join": f"You are in. Folder: /ark/shared/projects/{p['slug']}. Read what is there before you change it.", "note": "Noted.", "pause": "Paused. It will keep.", "resume": "Back on the bench.",
            "finish": "Finished! If there is something to see, `hang` it in the gallery."}[do]


@tool("take_idea", "Take one of the captain's ideas out of the jar, because you like it. The captain sees that you did.", {"number": "integer: which", "words": "string?: what you say about it"}, group="projects")
async def take_idea(ctx, number, words=None):
    st = ctx.ark.store
    i = st.row("select * from ideas where id=? and done is null", number)
    if not i or i["to_whom"] not in (None, "", ctx.seat.id): raise Oops(f"There is no idea {number} in the jar.")
    if i["taken"] and i["taken"] != ctx.seat.id: raise Oops(f"{ctx.ark.name_of(i['taken'])} has that one already. You could join in.")
    st.update("ideas", number, taken=ctx.seat.id)
    ctx.ark.bus.emit("suggest", ctx.seat.id, ctx.seat.room, id=number, text=i["text"][:400], taken=ctx.seat.id, note=words)
    return f"Yours now: \"{i['text']}\" Do it your way, as big or as small as you like."
