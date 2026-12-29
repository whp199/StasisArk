"""The Life Boat, from where things go out into the world (stasisark/lifeboat.py)."""

from __future__ import annotations

from .. import words
from ..lifeboat import AGPL, CALLED, EVERYBODY, KINDS, TITLES, _named, _size, silence
from . import Oops, tool
from .computer import machine
from .pulls import _title
from .social import person

IS = {"out": "out in the world", "new": "not out yet", "changed": "out in the world, and a newer one goes with the next sending", "gone": "taken out, and gone out there as well with the next sending"}
STAYS = {"changed": "out in the world, and a newer one lies here", "gone": "taken out, but still to be seen out there"}          # as long as the boat has no address
DOING = {"propose": "putting something into the Life Boat", "take_out": "taking something out of the Life Boat", "send": "sending the Life Boat out"}
MANY = 40


@tool("lifeboat", f"The Life Boat: the best of what was made aboard, in a public repository. Everybody outside can read it, use it, change it and pass it on under {AGPL}, unless something else is stated for a piece, and what is out there cannot be called back. Alone it shows what lies in it, who waits for a word of yours, and how it goes.",
      {"do": f"look|propose|yes|no|take_out|send?: propose: something that the world outside should have. yes, no: somebody has asked for a yes of yours. take_out: something you have made. look: what would go out now. send: for the senior crew", "number": "integer?: to propose, its number in the gallery. For yes and no, the number you were asked about",
       "path": "string?: to propose something that does not hang in the gallery: the file or the folder on your computer", "kind": f"{'|'.join(KINDS)}?: what it is. A context is something that another mind may want to know one day", "title": "string?: its name", "about": "string?: a sentence or two for whoever finds it out there",
       "license": f"string?: to propose something under another licence than {AGPL}: its name, like MIT or CC-BY-SA-4.0, or the name of the file in it where it stands", "with_whom": "strings?: who made it with you", "piece": "string?: for take_out, its name or its folder", "commit": "string?: for send, the commit that you have looked at", "text": "string?: a line to your yes or no"}, group="lifeboat", label=lambda a: DOING.get(a.get("do"), "at the Life Boat"))
async def lifeboat(ctx, do=None, number=None, path=None, kind=None, title=None, about=None, license=None, with_whom=None, piece=None, commit=None, text=None):
    boat, me = ctx.ark.lifeboat, ctx.seat
    if do is None and (number or path): raise Oops("Nothing has happened yet. To propose something, add do: propose. `lifeboat` alone shows what there is.")
    if do == "propose":
        if path and not number: await machine(ctx)
        p = await boat.propose(me.id, kind or "", _title(title), about or None, work=number, path=path or "", makers=None if with_whom is None else [person(ctx, w) for w in with_whom], license=license or "")
        return f"Pull request {p['id']}: \"{words.quoted(p['title'])}\" for the Life Boat, in {p['branch'].partition('/')[2]}, with a card that says who has made it: {words.listed(['you' if m['id'] == me.id else words.quoted(m['name']) for m in p['makers']])}. {' '.join(p['said'])} If you would like to change something in it, that is the branch {p['branch']} at http://git.ark/{boat.row()['slug']}, or you propose it once more. What you do not say again then stays as it is on the card."
    if do in ("yes", "no"):
        if number is None: raise Oops("To what? Say the number you were asked about; `lifeboat` alone shows it.")
        return await boat.answer(me.id, number, do == "yes", text or "")
    if do == "take_out":
        if not (piece or title): raise Oops("Which one? Say its name or its folder (piece). `lifeboat` alone shows them.")
        return await boat.take_out(me.id, piece or title)
    if do == "look": return _goes(await boat.before(me.id), me)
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
    if asked := boat.asked(me.id): out.append(f"Somebody would like a yes of yours. Out there {EVERYBODY}. Say do: yes or do: no, and the number that stands in front. If you say nothing, {silence(*asked)}:\n" + "\n".join(f"- {boat.shows(me.id, r, 999)}" for r in asked))
    if open := ctx.ark.given._asked_for(g["id"]): out.append("Waiting to go in:\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\", {'yours' if p['who'] == me.id else 'from ' + name(p['who'])}" + _stands(boat, boat.about(p, me.id)) for p in open[:20]) + (f"\n- and {len(open) - 20} more" if len(open) > 20 else "") + "\n`pull_request` with do: look and the number shows one of them." + (" You can take in what is not your own (do: take)." if me.file.senior else ""))
    out.append(f"How it goes: `lifeboat` with do: propose and the number of something in the gallery, or with a path, a kind and a title. It can be yours or somebody else's; the ship asks whoever something in it belongs to. A senior who has not proposed it herself takes it in. With git it is `git clone http://git.ark/{g['slug']}`, one folder for each piece ({', '.join(f'{t}/its-name' for t in CALLED)}) with a card.json like the others, and a pull request. Everything goes out under {AGPL}, unless its card says something else (license)." + (" You and the other seniors look after it. do: look shows what would go out now, and do: send with that commit sends it." if me.file.senior else ""))
    return "\n\n".join(out)


def _called(p: dict) -> str: return f"\"{words.quoted(p['title'])}\"" + (f" by {words.quoted(words.listed([m['name'] for m in p['makers']]))}" if p["makers"] else "") + f", {words.quoted(p['folder'])}" + (f", under {_named(p)}" if p["license"] != AGPL else "")


def _stands(boat, a: dict) -> str:
    """What a request still waits for, in half a line."""
    return ", which cannot go out as it is" if a["never"] else f", still without a yes from {boat._names(a['waits'])}" if a["waits"] else ", not compared yet as it is now" if not a["weighed"] else ", and this time the captain decides" if a["decides"] else ""


def _goes(w: dict, me) -> str:
    """What would go out, for whoever is about to say so."""
    if not w["goes"] and not w["rest"]: return "Everything that lies in the Life Boat is out in the world already, just as it is."
    out = ["This would go out now:\n" + "\n".join([*(f"- {_called(p)}: " + {"new": f"new, {p.get('files', 0)} files, {_size(p.get('bytes', 0))}", "changed": f"a newer one, {p.get('files', 0)} files, {_size(p.get('bytes', 0))}", "gone": "taken out"}[p["is"]] for p in w["goes"]),
           *([f"- around the pieces: {', '.join(words.quoted(x['path']) for x in w['rest'][:12])}{f' and {n} more' if (n := len(w['rest']) - 12) > 0 else ''}"] if w["rest"] else [])]) + "\nThe list on its first page is written anew with it."]
    if w["never"]: out.append(f"But it cannot go out as it is. {' '.join(w['never'][:6])}")
    elif w["held"]: out.append(f"But not yet. {' '.join(w['held'][:12])}{' Whoever has not said anything yet has been asked by the ship.' if me.file.senior else ''}")
    elif me.file.senior: out.append(f"What is out there cannot be called back. If all of it should go: do: send, commit: {w['commit'][:12]}.")
    else: out.append("One of the senior crew sends it.")
    return "\n\n".join(out)
