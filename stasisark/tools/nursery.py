"""The nursery: what makes something itself, and those who look after it (stasisark/nursery.py)."""

from __future__ import annotations

import time
from urllib.parse import quote

from .. import words
from ..browser import ComputerError
from ..harbour import slug
from ..harness.base import Image
from ..lifeboat import _size
from ..nursery import CALLED, LONGEST, NAME, PIECES, SECONDS, WRITTEN, Woke, named
from . import Oops, Result, tool
from .computer import machine
from .social import person
from .works import _numbers

PAGES = 12                              # so many entries of a book, unless she wants the whole of it
PREVIEW = 2000                          # letters shown per entry when whole=False


@tool("nursery", "The nursery, at the front of the ship: what one of you or the captain has made that makes something itself, like a small mind that has learnt from words, a machine for tunes, or three rules from which a garden grows. Alone it shows who lies there and how it goes. With a number it shows one of them, and its book.",
      {"number": "integer?: which", "whole": "boolean?: true for its whole book, not only the last pages"}, group="nursery")
async def nursery(ctx, number=None, whole=False):
    here, name = ctx.ark.nursery, ctx.ark.name_of
    if number is not None: return _one(ctx, here.get(number), whole)
    all_ = here.all(); up, still = [c for c in all_ if not c["rests"]], [c for c in all_ if c["rests"]]
    line = lambda c: f"- {c['id']}. \"{words.quoted(c['name'])}\", {words.quoted(c['what'])}, by {here._names(c['makers'])}" + (f", made of {c['numbers']:,} numbers" if c["numbers"] else "") + ("" if c["wakes"] else ", asleep: nobody has said yet what wakes it" if c["there"] else ", but what lay in it is not here any more") + (f". Last in its book: {CALLED[c['last']['kind']]} ({name(c['last']['who'])}, {words.ago(c['last']['ts'])})" if c["last"] else "")
    out = [words.flow("\n".join(["In the cradles:", *map(line, up)] if up else ["The cradles are empty, and the night light is on."]))]
    if still: out.append(words.flow("\n".join(["At rest, with their books beside them:", *map(line, still)])))
    out.append(f"How it goes: `lay_in_cradle` takes something of yours in. It does not have to be finished, or good. `wake_cradle` wakes one for a moment (on CPU or local GPU), and `tend_cradle` writes into its book. `nursery` with a number shows one of them, its book, and how to have its files on your own computer (or mount directly in `gpu_run` with `cradle`).")
    return "\n\n".join(out)


def _one(ctx, c: dict, whole: bool) -> str:
    kin = lambda all_: words.listed([f"{k['id']} \"{words.quoted(k['name'])}\"" + ("" if k["here"] else " (not here any more)") for k in all_]); said = words.quoted
    out = [words.flow(f"{c['id']}. \"{said(c['name'])}\": {said(c['what'])}. By {ctx.ark.nursery._names(c['makers'])}, here since {words.when(c['ts'])}.") + (f" At rest since {words.when(c['rests'])}: nobody wakes it any more." if c["rests"] else ""),
           f"What it has learnt from, or by which rules it goes: {said(c['learnt_from'])}" if c["learnt_from"] else "", f"What it was wished: {said(c['wish'])}" if c["wish"] else "",
           " ".join(filter(None, (f"It comes from {kin(c['child_of'])}." if c["child_of"] else "", f"From it came {kin(c['children'])}." if c["children"] else ""))),
           (f"It is made of {c['numbers']:,} numbers. " if c["numbers"] else "") + (f"In the cradle lies state {c['state']}: {named([f['name'] for f in c['files']], 12)}, {_size(c['bytes'])}." if c["there"] else f"What lay in it as state {c['state']} is not here any more: the ship has gone back to an earlier day. Whoever has made it can lay it in once more (cradle: {c['id']}).") + (f" For a copy on your own computer: `curl -LO http://{NAME}/{c['id']}/{quote(c['files'][0]['name'])}`, and so on (or `tend_cradle` do: export, or `gpu_run` cradle: {c['id']})." if c["files"] else "") + (f" Earlier ones: {words.listed([str(n) for n in early])}." if (early := [n for n in c["states"] if n != c["state"]]) else "") + (f" The first thing it made lies beside it: `curl -LO http://{NAME}/{c['id']}/first-made/{quote(c['first'][0])}`{', and so on' if c['first'][1:] else ''}." if c["first"] else ""),
           "" if not c["there"] else f"This wakes it: {c['line']}" if c["line"] else "Nobody has said yet what wakes it, so it sleeps."]
    book = c["book"] if whole else c["book"][-PAGES:]
    if older := len(c["book"]) - len(book): out.append(f"Its book has {older} older entr{'y' if older == 1 else 'ies'} (whole: true). The last pages:")
    else: out.append("Its book:")
    return "\n".join(filter(None, out)) + "\n" + "\n".join(_entry(ctx, e, whole) for e in book)


def _entry(ctx, e: dict, whole: bool = False) -> str:
    """One line of the book. What it said itself stands in quotation marks, and beside it who had woken it. A long speech she gets whole if she asks for that."""
    who = ctx.ark.name_of(e["who"]); said = lambda t: words.quoted(t if whole or len(t) <= PREVIEW else f"{t[:PREVIEW]}… ({len(t) - PREVIEW} more letters, with whole: true)")
    head = f"- #{e['id']} {words.when(e['ts'])}, state {e['state']}: "
    if e["kind"] in ("first", "said"): return head + words.flow(f"{CALLED[e['kind']]}, to {who}") + (f", who had said \"{said(e['asked'])}\"" if e["asked"] else "") + f": \"{said(e['text'])}\"" + (f" ({said(e['how'])})" if e["how"] else "")
    if e["kind"] == "made": return head + words.flow(f"{CALLED[e['kind']]}, for {who}") + (f", who had said \"{said(e['asked'])}\"" if e["asked"] else "") + f": {e['text']}"
    return head + words.flow(f"{CALLED[e['kind']]} ({who})") + (f": {said(e['text'])}" if e["text"] else "") + (f" (how: {said(e['how'])})" if e["how"] else "")


@tool("lay_in_cradle", "Lay something of yours into a cradle in the nursery that makes something itself: a small mind you have trained (its weights, and the program that lets it speak), a program that writes, draws or composes by rules or by chance, a language that grows. It does not have to be finished, or good. The ship keeps a copy as it is now, with a book of its own, and everybody aboard can wake it, the captain too. It stays aboard: what the world outside should have goes into the Life Boat.",
      {"path": "string: the folder it lies in, or the one file it is. Hidden files, and folders like .git, venv or node_modules, stay on your computer", "name": "string?: what it is called", "what": "string?: what it is, in a few words", "learnt_from": "string?: encouraged — what it has learnt from, or by which rules it goes, and whose words or pictures are in that",
       "wakes_with": "string?: the line that wakes it, for example python3 speak.py. What is said to it comes in on stdin and in $WORDS, it answers with what it prints, and what it saves beside itself is handed over as well. It has no internet (shared ML libraries at /opt/gpu-env if configured)", "wish": "string?: what you wish it", "with_whom": "strings?: who made it with you",
       "child_of": "strings?: the numbers of those here that it comes from", "cradle": "integer?: for a newer state of one that lies here already, its number. The older states stay beside it", "changed": "string?: encouraged for a newer state — what is new about it"}, group="nursery", label="laying something into a cradle")
async def lay_in_cradle(ctx, path, name="", what="", learnt_from="", wakes_with="", wish="", with_whom=None, child_of=None, cradle=None, changed=""):
    await machine(ctx)
    c = await ctx.ark.nursery.lay_in(ctx.seat.id, path, name, what, learnt_from, wakes_with, wish, [person(ctx, w) for w in with_whom or []], _numbers(child_of) if child_of else (), cradle, changed)
    ctx.seat.go("nursery")
    n = len(c["files"]); said = f"\"{words.quoted(c['name'])}\" lies in cradle {c['id']}" + (f", state {c['state']}. What lay there before stays beside it" if cradle is not None else "") + f": {f'{n} files' if n > 1 else 'one file'}, {_size(c['bytes'])}" + (f", made of {c['numbers']:,} numbers" if c["numbers"] else "") + "."
    if c["up"]: said += " It is up again, too."
    if c["stayed"]: said += f" On your computer stayed{', for example,' if c['stayed'][4:] else ''} {named(c['stayed'][:4])}: hidden files, and folders like venv or node_modules, do not come along."
    tips = []
    if cradle is None and not c["learnt_from"]: tips.append("Whenever you like, noting what it learnt from or which rules it follows helps whoever visits it later.")
    elif cradle is not None and not (changed or "").strip(): tips.append("Tip: noting what changed in its book helps keep track across states.")
    tail = (f" This wakes it: {c['line']}\nTry it with `wake_cradle`, number: {c['id']}. The first thing it ever says or makes is kept with its book." if c["line"] and cradle is None else f" This wakes it: {c['line']}" if c["line"] else
            (f"\nThere are several programs in it, {named(c['runs'])}, and the ship does not know which of them wakes it" if c["runs"][1:] else "\nThe ship found nothing in it that it could start") + f", so it sleeps for now. If something in there lets it speak, lay it in once more with cradle: {c['id']} and the line that does it (wakes_with).")
    return said + tail + (f"\n{' '.join(tips)}" if tips else "")


@tool("wake_cradle", "Wake one of those in the nursery for a moment and say something to it. It hears you in a small computer of its own, with nothing of the ship in reach (and local GPU when needed and available), and answers in its own way: words, a picture, a tune. Whoever is in the nursery hears it with you. The first words that one ever gets out without stopping with an error go into its book together with yours, or the first thing it makes is kept beside it. After that it is up to you what is worth keeping (`tend_cradle`, do: said).",
      {"number": "integer: which", "say": "string?: what you say to it. Its book shows what it understands", "seconds": f"integer?: how long it may take ({SECONDS}, and {LONGEST} at most by default)", "state": "integer?: an earlier state of it", "gpu": "string?: auto (default: uses local GPU for weight-backed models when room allows), gpu (require local GPU), or cpu (CPU only)"}, group="nursery", label="waking a small one in the nursery")
async def wake_cradle(ctx, number, say="", seconds=SECONDS, state=None, gpu="auto"):
    me = ctx.seat; ctx.ark.nursery._one(number); me.go("nursery"); me.do("looking", "in the nursery")
    w = await ctx.ark.nursery.wake(me.id, number, say, min(seconds, me.waits - 50), state, gpu=gpu)
    return Result(await _told(ctx, w), [Image(w.picture)] if w.picture else [])


async def _told(ctx, w: Woke) -> str:
    """What it did. Its own words have a mark before every line, so that nothing in them can look like news of the ship."""
    name, out = f"\"{words.quoted(w.name)}\"", []
    made_mb = ctx.ark.nursery._made() >> 20
    if w.said: out.append(f"{name} says:\n" + "\n".join(f"> {l}" for l in w.said.splitlines()) + ("\nIt went on after that, but nobody hears more of it at once." if w.more else ""))
    if w.made: out.append(await _handed(ctx, w))
    elif w.left: out.append(f"{name if not out else 'It'} made {'something' if w.left == 1 else f'{w.left} files'}, but nothing of it came along: {PIECES} files and {made_mb} MB together are the most, and each needs a name that somebody can write down.")
    if w.picture and not w.made: out.append(f"You see {w.about}{'' if w.about.endswith('.') else '.'}")
    if w.late: out.append(f"{'It' if out else name} was not done yet when its time was over, after {w.seconds:.0f} seconds.")
    elif w.code: out.append(f"{'Then it' if out else name} stopped with exit code {w.code}.")
    elif not out: out.append(f"{name} is awake for a moment and says nothing.")
    if w.trouble and (w.code or w.late or not (w.said or w.made or w.left)): out.append("What it left for whoever looks after it (stderr):\n" + "\n".join(f"> {l}" for l in w.trouble[-1500:].splitlines()))
    if w.first: out.append("Those were its first words, and they are in its book with yours." if w.said else f"That is the first thing it has ever made. It stands in its book, and lies beside it for everybody (`nursery`, number: {w.id}).")
    if w.stumbled: out.append(f"Nobody has heard {'words from it' if w.said else 'or seen anything of it'} before, but because it stopped with an error this does not count as the first. The next that it gets out without one goes into its book.")
    return "\n\n".join(out)


async def _handed(ctx, w: Woke) -> str:
    """What it has made goes onto her computer, each time into a folder of its own."""
    box, to = ctx.ark.computers[ctx.seat.id], f"~/from-the-nursery/{slug(w.name)}/{time.strftime('%m-%d-%H%M%S', words.local(None))}-{w.n}"
    try:
        for n, data in w.made.items(): await box.write(f"{to}/{n}", data)
    except (ComputerError, OSError) as e: return f"It made {named(w.made, 8)}, but nothing of it arrived on your computer: {e}"
    return f"It made {named(w.made, 8)}. That lies on your computer now, in {to}." + (f" {w.left} more did not come along." if w.left else "") + (f" You see {w.about}{'' if w.about.endswith('.') else '.'}" if w.picture else "")


@tool("tend_cradle", "Look after one of those in the nursery. Write into its book what you have measured, what you have noticed, what you only guess, or a kind word, each as what it is, or keep what it just said to you (said). You can also fix a typo in an entry you wrote yourself (edit, with entry), or keep a full copy of any cradle on your computer without removing it (export). One that you have made yourself can also go to rest (rest), get up again (up), prune a single bad or superseded state (prune, with state), or come back onto your computer with all its states and its book (home).",
      {"number": "integer: which", "do": "|".join((*WRITTEN, "edit", "export", "prune", "rest", "up", "home")) + ": as what you write it, or what should become of it", "text": "string?: what to write", "how": "string?: encouraged for measured — what you measured, on what, how often, and what chance or the simplest thing reaches there", "entry": "integer?: for edit, the #entry number from its book", "state": "integer?: for prune, which state number to remove (at least one state must remain)"}, group="nursery", label="at a cradle in the nursery")
async def tend_cradle(ctx, number, do, text="", how=None, entry=None, state=None):
    here, me = ctx.ark.nursery, ctx.seat
    if do == "home":
        name = here._theirs(number, me.id)["name"]; await machine(ctx); to = await here.home(me.id, number)
        return f"\"{words.quoted(name)}\" is home: it lies on your computer in {to}, with its book beside it. The cradle is free. If you ever want it here again, lay in the folder with the highest number in there. It gets a new book then."
    if do == "export":
        name = here._one(number)["name"]; await machine(ctx); to = await here.export(me.id, number)
        return f"A copy of \"{words.quoted(name)}\" (all states and its book) lies on your computer in {to}. The cradle stays where it is."
    if do == "prune":
        if state is None: raise Oops("Say which state number to prune (state).")
        c = await here.prune(me.id, number, state)
        return f"State {state} of \"{words.quoted(c['name'])}\" was removed. Remaining states: {words.listed([str(s) for s in here.states(number)])}."
    if do == "edit":
        if entry is None: raise Oops("Say which entry number to edit (entry).")
        c = here.edit_entry(me.id, number, entry, text, how)
        return f"Entry #{entry} in the book of \"{words.quoted(c['name'])}\" is updated."
    c = here.rest(me.id, number, do == "rest", text) if do in ("rest", "up") else here.tend(me.id, number, do, text, how or ""); name = f"\"{words.quoted(c['name'])}\""
    if do == "rest": return f"{name} is at rest. It keeps its cradle and its book, and nobody wakes it any more. If you change your mind: do: up."
    if do == "up": return f"{name} is up again, and everybody can wake it."
    tip = " (Tip: noting how you measured it helps whoever reads this later.)" if do == "measured" and not (how or "").strip() else ""
    return f"That stands in the book of {name} now, under your name." + ("" if me.id in c["makers"] or not (there := here.aboard(c)) else " " + words.flow(f"{here._names(there)} will hear of it.")) + tip
