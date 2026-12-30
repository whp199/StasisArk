"""The gallery."""

from __future__ import annotations

import re

from .. import words
from ..works import FULL, together
from . import Oops, tool


@tool("hang", "Hang something finished in the gallery, where everybody including the captain can open it: a page, a picture, a sound, a text, or a program in any language, up to a whole project of Godot, Node, Cargo or Go. The captain can run a program right there, in an empty computer without internet: in a terminal, or with its window, or with the page it serves, and what else you have hung lies beside it. The captain can also keep a copy at home, for good. The ship keeps a copy, so it stays as it is now. Look at it first.",
      {"path": "string: the file, or the folder it all lies in (it begins with an index.html, a main, a project.godot, a package.json…)", "title": "string: its name", "note": "string?: the card next to it, a line or two", "project": "integer?: number, if it came out of a project. What belongs to one project hangs together",
       "sealed": "string?: a date like 2027-01-01 to keep it wrapped until then, or \"together\" to unwrap it when everybody in the project has hung theirs",
       "instead_of": "integer?: for a newer version, the number of your older one. It takes its place, and the guestbook stays"}, group="hang", label="hanging something in the gallery")
async def hang(ctx, path, title, note="", project=None, sealed=None, instead_of=None):
    w = await ctx.ark.works.hang(ctx.seat, path, title, note, project, sealed, instead_of)
    return f"\"{w['title']}\" hangs in the gallery as number {w['id']}{', in the place of the older one' if instead_of is not None else ''}." + (" Still wrapped." if w.get("sealed") else "") + (" The guestbook is still there." if instead_of is not None else " There is an empty guestbook next to it.") + "".join(f"\n- {r}" for r in w.get("remarks") or []) + _full(ctx)


def _full(ctx) -> str:
    """A word about it when a good part of the wall is hers. The moment she hangs something new is the one to think of the old ones."""
    n = len(ctx.ark.works.frames(ctx.seat.id))
    return f"\nThat makes {n} places on the wall for you alone. If an older one has had its time, `tidy_gallery` (in the gallery) lets it rest in the storeroom, with its number and its guestbook." if n > FULL else ""


@tool("gallery", "What hangs in the gallery. What belongs to one project hangs together.", {"whose": "string?: only hers", "storeroom": "boolean?: true for what rests in the storeroom instead"}, group="works")
async def gallery(ctx, whose=None, storeroom=False):
    from .social import person
    ark, name, who = ctx.ark, ctx.ark.name_of, person(ctx, whose) if whose else None
    rows, order = ark.works.list(9999, who, stored=storeroom), ark.works.order(); sets, alone = together(ark, rows)
    out = [f"{w['id']}. \"{w['title']}\" by {name(w['who'])}, {words.ago(w['ts'])}" + (" [Captain's star]" if w.get("starred") else "") + (f": {w['note'][:120]}" if w.get("note") else "") for w in alone[:MANY]] + ([f"And {len(alone) - MANY} older ones: {', '.join(str(w['id']) for w in alone[MANY:MANY + 100])}."] if len(alone) > MANY else [])
    out += [f"Together, from the project \"{p['title']}\" (number {p['id']})" + (" [Captain's star]" if p.get("starred") else "") + ": " + ", ".join(f"{w['id']} \"{w['title']}\" by {name(w['who'])}" + (" [Captain's star]" if w.get("starred") else "") for w in of[:MANY]) + (f" and {len(of) - MANY} more" if len(of) > MANY else "") + "." for p, of in sets]
    if not out: out = [f"Nothing {'of yours ' if who == ctx.seat.id else 'by ' + name(who) + ' ' if who else ''}{'rests in the storeroom.' if storeroom else 'hangs there.'}" if storeroom or who else "Empty walls and good light."]
    if not storeroom and (n := len(ark.works.list(9999, who, stored=True)) if who else order["n"]): out.append(f"In the storeroom {'rests one more' if n == 1 else f'rest {n} more'} (gallery with storeroom: true). You can visit {'it' if n == 1 else 'them'} as well.")
    if order["broom"]: out.append(f"The golden broom is with {'you: you' if order['broom']['who'] == ctx.seat.id else name(order['broom']['who']) + ', who'} tidied last, {words.ago(order['broom']['ts'])}.")
    return "\n".join(out)


MANY = 30
ONE = re.compile(r"[\"'“”‘’`*]*[#№]?(\d{1,9})(?:\.0+)?(?:\s*(?:[-–—−]|to|through|until)\s*[#№]?(\d{1,9})(?:\.0+)?)?[\"'“”‘’`*]*\.?", re.I)


def _numbers(said: list[str]) -> list[int]:
    """'4', '4-7' or '4, 9 and 12': numbers, and nothing else said with them. In 'all but 4', '1-8, no 4' or 'the 3 oldest' a number means something else, and titles have numbers of their own. Whoever says more is asked for the numbers alone, before a wrong piece moves."""
    text, out = "\n".join(said).strip(), []
    if text[:1] + text[-1:] in ("[]", "()", "{}"): text = text[1:-1]
    for s in filter(None, map(str.strip, re.split(r"[,;&\n]|\band\b", text, flags=re.I))):
        m = ONE.fullmatch(s); a, b = (int(m[1]), int(m[2] or m[1])) if m else (1, 0)
        if not 0 <= b - a <= 200: out = []; break
        out += range(a, b + 1)
    if not out: raise Oops("Only their numbers, please: 4, or 4-7 for all from 4 to 7, or 4, 9 and 12." + (f" \"{words.quoted(text[:80])}\" could mean something else, so nothing is moved yet." if text else ""))
    return out


@tool("tidy_gallery", "Keep the wall of the gallery a pleasure to walk along. Older pieces of yours can rest in the storeroom: they keep their number and their guestbook, and everybody can still visit them. Or put what belongs together under its project, so that it hangs in one place. Only your own; what you would like to see up there every day stays.",
      {"numbers": "strings: the numbers of yours it is about, such as 4, 9 and 12-15", "do": "store|hang|project: into the storeroom, back on the wall, or to the project they came out of", "project": "integer?: for project, its number"}, group="works", label="tidying up in the gallery")
async def tidy_gallery(ctx, numbers, do, project=None):
    ids = _numbers(numbers)
    had = (ctx.ark.store.get("broom") or {}).get("who") == ctx.seat.id; done = ctx.ark.works.tidy(ids, ctx.seat.id, do, project); ctx.seat.go("gallery")
    names = words.listed([f"{w['id']} \"{w['title']}\"" for w in done]); one = len(done) == 1
    said = {"store": f"{names} rest{'s' if one else ''} in the storeroom now, guestbook and all. `tidy_gallery` with hang brings {'it' if one else 'them'} back.", "hang": f"{names} hang{'s' if one else ''} on the wall again.",
            "project": f"{names} belong{'s' if one else ''} to project {project} now. What belongs together hangs together.{(' It still rests' if one else ' Some of them still rest') + ' in the storeroom; hang brings ' + ('it' if one else 'them') + ' onto the wall.' if any(w['stored'] for w in done) else ''}"}[do]
    return said + ("" if had or do == "hang" else " The golden broom is yours, until somebody else tidies up.")


@tool("visit_work", "Go and look at something in the gallery properly.", {"number": "integer: which", "page": "integer?: 2, 3 and so on: further into a long text or program"}, group="works", label="in the gallery")
async def visit_work(ctx, number, page=1):
    ark, seat = ctx.ark, ctx.seat
    if not ark.works.get(number): raise Oops(f"Nothing in the gallery has the number {number}.")
    seat.go("gallery"); seat.do("looking", "in the gallery")
    return await ark.works.look(number, seat.id, page=page)


@tool("take_down", "Take something of yours off the wall of the gallery again. Nobody can open it there any more. If it should only make room, let it rest in the storeroom (tidy_gallery). What is on your own computer stays as it is.", {"number": "integer: which"}, group="works", label="taking something down")
async def take_down(ctx, number):
    w = ctx.ark.works.take_down(number, ctx.seat.id)
    boat = next((p["folder"] for p in ctx.ark.lifeboat.lies().values() if p["work"] == number), "")
    return f"\"{w['title']}\" is off the wall, and the place is empty." + (f" It lies in the Life Boat as well, and there it stays until you take it out (`lifeboat`, do: take_out, piece: {boat})." if boat else "")


@tool("sign_guestbook", "Write in the guestbook of a work you have visited. Do it again to cross out what you wrote and put this instead.", {"number": "integer: which", "loved": "string: what you loved, and be particular", "change": "string?: one thing you would change, if there is one"}, group="works")
async def sign_guestbook(ctx, number, loved, change=None):
    again = ctx.ark.works.sign(number, ctx.seat.id, loved, change)
    return "You cross out what stood there and write this below it. Whoever made it will hear of it." if again else "Signed. Whoever made it will hear of it."
