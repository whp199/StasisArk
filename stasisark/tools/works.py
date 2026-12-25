"""The gallery."""

from __future__ import annotations

from .. import words
from . import Oops, tool


@tool("hang", "Hang something finished in the gallery, where everybody including the captain can open it: a page, a picture, a sound, a text, a small program. The ship keeps a copy, so it stays as it is now. Look at it first.",
      {"path": "string: the file, or the folder with an index.html", "title": "string: its name", "note": "string?: the card next to it, a line or two", "project": "integer?: number, if it came out of a project",
       "sealed": "string?: a date like 2027-01-01 to keep it wrapped until then, or \"together\" to unwrap it when everybody in the project has hung theirs",
       "instead_of": "integer?: for a newer version, the number of your older one. It takes its place, and the guestbook stays"}, group="hang", label="hanging something in the gallery")
async def hang(ctx, path, title, note="", project=None, sealed=None, instead_of=None):
    w = await ctx.ark.works.hang(ctx.seat, path, title, note, project, sealed, instead_of)
    return f"\"{w['title']}\" hangs in the gallery as number {w['id']}{', in the place of the older one' if instead_of is not None else ''}." + (" Still wrapped." if w.get("sealed") else "") + (" The guestbook is still there." if instead_of is not None else " There is an empty guestbook next to it.") + "".join(f"\n- {r}" for r in w.get("remarks") or [])


@tool("gallery", "What hangs in the gallery.", {"whose": "string?: only hers"}, group="works")
async def gallery(ctx, whose=None):
    from .social import person
    rows = ctx.ark.works.list(30, person(ctx, whose) if whose else None)
    return "\n".join(f"{w['id']}. \"{w['title']}\" by {ctx.ark.name_of(w['who'])}, {words.ago(w['ts'])}" + (f": {w['note'][:120]}" if w.get("note") else "") for w in rows) or "Empty walls and good light."


@tool("visit_work", "Go and look at something in the gallery properly.", {"number": "integer: which"}, group="works", label="in the gallery")
async def visit_work(ctx, number):
    ark, seat = ctx.ark, ctx.seat
    if not ark.works.get(number): raise Oops(f"Nothing in the gallery has the number {number}.")
    seat.go("gallery"); seat.do("looking", "in the gallery")
    return await ark.works.look(number, seat.id)


@tool("take_down", "Take something of yours off the wall of the gallery again. Nobody can open it there any more. What is on your own computer stays as it is.", {"number": "integer: which"}, group="works", label="taking something down")
async def take_down(ctx, number):
    w = ctx.ark.works.take_down(number, ctx.seat.id)
    return f"\"{w['title']}\" is off the wall, and the place is empty."


@tool("sign_guestbook", "Write in the guestbook of a work you have visited. Do it again to cross out what you wrote and put this instead.", {"number": "integer: which", "loved": "string: what you loved, and be particular", "change": "string?: one thing you would change, if there is one"}, group="works")
async def sign_guestbook(ctx, number, loved, change=None):
    again = ctx.ark.works.sign(number, ctx.seat.id, loved, change)
    return "You cross out what stood there and write this below it. Whoever made it will hear of it." if again else "Signed. Whoever made it will hear of it."
