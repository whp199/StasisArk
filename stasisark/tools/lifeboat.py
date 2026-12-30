"""The Life Boat, from where things go out into the world (stasisark/lifeboat.py)."""

from __future__ import annotations

from .. import words
from ..lifeboat import CALLED, KINDS, TITLES, _size
from . import Oops, tool
from .computer import machine
from .pulls import _title
from .social import person

IS = {"out": "out in the world", "new": "not out yet", "changed": "out in the world, and a newer one goes with the next sending", "gone": "taken out, and gone out there as well with the next sending"}
STAYS = {"changed": "out in the world, and a newer one lies here", "gone": "taken out, but still to be seen out there"}          # as long as the boat has no address
DOING = {"propose": "putting something into the Life Boat", "take_out": "taking something out of the Life Boat", "send": "sending the Life Boat out"}
MANY = 40


@tool("lifeboat", "The Life Boat: the best of what was made aboard, in a public repository. Everybody outside can read what goes out, and what is out there cannot be called back. Alone it shows what lies in it and what waits to go in.",
      {"do": "look|propose|take_out|send?: propose: something that the world outside should have. take_out: take a piece back out. look: what would go out now. send: for the senior crew", "number": "integer?: to propose, its number in the gallery",
       "path": "string?: to propose something that does not hang in the gallery: the file or the folder on your computer", "kind": f"{'|'.join(KINDS)}?: what it is. A context is something that another mind may want to know one day", "title": "string?: its name", "about": "string?: a sentence or two for whoever finds it out there",
       "with_whom": "strings?: who made it with you", "piece": "string?: for take_out, its name or its folder", "commit": "string?: for send, the commit that you have looked at"}, group="lifeboat", label=lambda a: DOING.get(a.get("do"), "at the Life Boat"))
async def lifeboat(ctx, do=None, number=None, path=None, kind=None, title=None, about=None, with_whom=None, piece=None, commit=None):
    boat, me = ctx.ark.lifeboat, ctx.seat
    if do is None and (number or path): raise Oops("Nothing has happened yet. To propose something, add do: propose. `lifeboat` alone shows what there is.")
    if do == "propose":
        if path and not number: await machine(ctx)
        p = await boat.propose(me.id, kind or "", _title(title), about or None, work=number, path=path or "", makers=None if with_whom is None else [person(ctx, w) for w in with_whom])
        return f"Pull request {p['id']}: \"{words.quoted(p['title'])}\" for the Life Boat, in {p['branch'].partition('/')[2]}, with a card that says who has made it: {words.listed(['you' if m['id'] == me.id else words.quoted(m['name']) for m in p['makers']])}. {' '.join(p['said'])} If you would like to change something in it, that is the branch {p['branch']} at http://git.ark/{boat.row()['slug']}, or you propose it once more. What you do not say again then stays as it is on the card."
    if do == "take_out":
        if not (piece or title): raise Oops("Which one? Say its name or its folder (piece). `lifeboat` alone shows them.")
        return await boat.take_out(me.id, piece or title)
    if do == "look": return await _look(ctx)
    if do == "send":
        if not me.file.senior: raise Oops("The senior crew sends the Life Boat out. What you would like to see in it you can propose.")
        if not commit: return _goes(await boat.before(me.id), me)
        w = await boat.send(me.id, commit); come, gone = (sum((p["is"] == "gone") == away for p in w["goes"]) for away in (False, True))
        what = [f"{come} pieces are there now that were not there before, or not like this" if come > 1 else "one piece is there now that was not there before, or not like this"] if come else []
        if gone: what.append(f"{gone if gone > 1 else 'one'} {'are' if gone > 1 else 'is'} gone from there")
        return f"The Life Boat is out, at {w['address'].removesuffix('.git')}: {' and '.join(what) or 'what has changed around the pieces is there now'}." + (" Whoever made something new in it hears of it." if any(p["is"] == "new" for p in w["goes"]) else "")
    return await _all(ctx)


async def _all(ctx) -> str:
    boat, me, name = ctx.ark.lifeboat, ctx.seat, ctx.ark.name_of
    g = await boat.home()
    if not boat.tip: await boat.refresh()
    is_ = IS if boat.address else IS | STAYS
    out = [f"{len(boat.lies()) or 'Nothing'} {'pieces lie' if len(boat.lies()) > 1 else 'piece lies' if boat.lies() else 'lies'} in the Life Boat{'' if boat.lies() else ' yet'}. " + (f"Its address in the world is {boat.address.removesuffix('.git')}." if boat.address else "It has no address in the world any more, so nothing leaves the ship from here. What was sent before may still be out there. Only the captain can give it a new one." if boat.been_out() else "It has no address in the world yet, so nothing leaves the ship from here. Only the captain can give it one.")]
    for top, title in TITLES.items():
        if some := [p for at, p in boat.here.items() if at.startswith(f"{top}/")]: out.append(f"{title}:\n" + "\n".join(f"- {_called(p)}: {is_[p['is']]}" for p in some[:MANY]) + (f"\n- and {len(some) - MANY} more" if len(some) > MANY else ""))
    if open := _waiting(ctx): out.append(open)
    if stars := _starred(ctx): out.append(stars)
    out.append(f"How it goes: `lifeboat` with do: propose and the number of something in the gallery, or with a path, a kind and a title. A senior who has not proposed it herself takes it in, or the captain. With git it is `git clone http://git.ark/{g['slug']}`, one folder for each piece ({', '.join(f'{t}/its-name' for t in CALLED)}) with a card.json like the others, and a pull request." + (" You and the other seniors look after it. do: look shows what would go out now, and do: send with that commit sends it." if me.file.senior else ""))
    return "\n\n".join(out)


async def _look(ctx) -> str:
    """What would go out now, plus any open Life Boat pull requests and Captain's stars."""
    boat, me = ctx.ark.lifeboat, ctx.seat
    if not boat.address:
        extra = "\n\n".join(filter(None, (_waiting(ctx), _starred(ctx))))
        if extra:
            msg = "The Life Boat has no address any more, so nothing goes out. What was sent before may still be out there. Only the captain can give it a new one." if boat.been_out() else "The Life Boat has no address out there yet, so everything stays aboard. Only the captain can give it one."
            return f"{msg}\n\n{extra}"
    text = _goes(await boat.before(me.id), me)
    extra = "\n\n".join(filter(None, (_waiting(ctx), _starred(ctx))))
    return f"{text}\n\n{extra}" if extra else text


def _starred(ctx) -> str:
    """Starred gallery works and projects not yet in the Life Boat."""
    boat, name = ctx.ark.lifeboat, ctx.ark.name_of
    stars = boat.starred()
    lines = []
    for w in stars["works"]:
        who = "you" if w["who"] == ctx.seat.id else name(w["who"])
        status = f", proposed in pull request {w['pull']}" if w["pull"] else f" (`lifeboat do: propose, number: {w['id']}`)"
        lines.append(f"- Gallery {w['id']}. \"{words.quoted(w['title'])}\" by {who}{status}")
    for p in stars["projects"]:
        by = words.listed(["you" if m == ctx.seat.id else name(m) for m in p["with"]])
        if p["works"]:
            ids = ", ".join(f"{w['id']} \"{words.quoted(w['title'])}\"" + (f" (pull request {w['pull']})" if w["pull"] else "") for w in p["works"][:6])
            more = f" and {len(p['works']) - 6} more" if len(p["works"]) > 6 else ""
            unproposed = [w["id"] for w in p["works"] if not w["pull"]]
            hint = f" (`lifeboat do: propose, number: {unproposed[0]}`)" if unproposed else ""
            lines.append(f"- Project {p['id']}. \"{words.quoted(p['title'])}\" by {by} — gallery {ids}{more}{hint}")
        else:
            title = words.quoted(p["title"])
            lines.append(f"- Project {p['id']}. \"{title}\" by {by} — in /ark/shared/projects/{p['slug']} (`lifeboat do: propose, path: /ark/shared/projects/{p['slug']}, kind: project, title: \"{title}\"`)")
    if not lines: return ""
    return "Captain's stars (nominated for the Life Boat):\n" + "\n".join(lines[:20]) + (f"\n- and {len(lines) - 20} more" if len(lines) > 20 else "")


def _waiting(ctx) -> str:
    """Open pull requests for the Life Boat, each with whether it waits on captain scrutiny or is ready for a senior."""
    boat, me, name = ctx.ark.lifeboat, ctx.seat, ctx.ark.name_of
    if not (g := boat.row()) or not (open_ := ctx.ark.given._asked_for(g["id"])): return ""
    return "Waiting to go in:\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\", {'yours' if p['who'] == me.id else 'from ' + name(p['who'])}{_stands(boat.about(p), p, me)}" for p in open_[:20]) + (f"\n- and {len(open_) - 20} more" if len(open_) > 20 else "") + "\n`pull_request` with do: look and the number shows one of them." + (" You can take in what is not your own (do: take)." if me.file.senior else "")


def _called(p: dict) -> str: return f"\"{words.quoted(p['title'])}\"" + (f" by {words.quoted(words.listed([m['name'] for m in p['makers']]))}" if p["makers"] else "") + f", {words.quoted(p['folder'])}"


def _stands(a: dict, p: dict, me) -> str:
    """What a request needs next, in half a line."""
    if a["never"]: return ", cannot go out as it is"
    if a["flags"]: return ", waits for the captain's eye"
    if a["decides"]: return ", the captain decides"
    if not a["checked"]: return ", not checked yet"
    if p["who"] == me.id: return ", ready for another senior or the captain"
    return ", ready for you or another senior to take in" if me.file.senior else ", ready for the senior crew"


def _goes(w: dict, me) -> str:
    """What would go out, for whoever is about to say so."""
    if not w["goes"] and not w["rest"]: return "Everything that lies in the Life Boat is out in the world already, just as it is."
    out = ["This would go out now:\n" + "\n".join([*(f"- {_called(p)}: " + {"new": f"new, {p.get('files', 0)} files, {_size(p.get('bytes', 0))}", "changed": f"a newer one, {p.get('files', 0)} files, {_size(p.get('bytes', 0))}", "gone": "taken out"}[p["is"]] for p in w["goes"]),
           *([f"- around the pieces: {', '.join(words.quoted(x['path']) for x in w['rest'][:12])}{f' and {n} more' if (n := len(w['rest']) - 12) > 0 else ''}"] if w["rest"] else [])]) + "\nThe list on its first page is written anew with it."]
    if w["never"]: out.append(f"But it cannot go out as it is. {' '.join(w['never'][:6])}")
    elif w["flags"]: out.append(f"Before this goes out, the captain needs to take a look at it: {' '.join(w['flags'][:6])}")
    elif me.file.senior: out.append(f"What is out there cannot be called back. If all of it should go: do: send, commit: {w['commit'][:12]}.")
    else: out.append("One of the senior crew sends it.")
    return "\n\n".join(out)
