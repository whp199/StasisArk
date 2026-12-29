"""Pull requests: asking somebody to take a change into something of theirs.

For the captain's projects, and for the Life Boat, the ship itself is the place where this happens (given.py). For a sister's project the
git is the girls' own, and could be made to run anything, so every command of it runs on the computer of whoever asks.
"""

from __future__ import annotations

import re
import shlex
from types import SimpleNamespace

from .. import words
from ..given import _how, brings, too_many
from ..harbour import HIDDEN, NO, STILL, _drivers, _settings
from ..lifeboat import EVERYBODY, USUAL, silence
from . import Oops, tool
from .computer import machine
from .projects import write_down

LONG = 16_000                           # letters of a diff; all of it she can see with git
PLAIN = STILL | {"core.quotePath": "false", "diff.noprefix": "false", "diff.mnemonicPrefix": "false", "diff.submodule": "short"}          # names as they are, a diff as the page expects it, and no diff that walks into a submodule and runs what its own settings say there
IS = {"open": "not decided yet", "taken": "taken in", "declined": "not this time", "withdrawn": "withdrawn", "closed": "ended, because the project was closed"}
DO = {"open": "has opened a pull request", "look": "looking at a pull request", "take": "taking something in"}


@tool("pull_request", "Ask somebody to take your changes into a project of theirs: one that the captain has opened to you (http://git.ark), or a sister's in /ark/shared/projects. What goes into the Life Boat is asked here as well (`lifeboat` makes that easy). Alone it shows what is open to you, which requests there are, and how it goes.",
      {"do": "open|look|say|take|decline|withdraw?: open: ask. look: what it changes. say: a line about it. take, decline: when it is yours to decide. withdraw: take your question back", "number": "integer?: which request, for everything but open", "project": "string?: to open one: its name",
       "branch": "string?: the branch you have pushed", "title": "string?: what it does, in a few words", "text": "string?: why, or what you want to say"}, group="pulls", label=lambda a: DO.get(a.get("do"), "at the pull requests"))
async def pull_request(ctx, do=None, number=None, project=None, branch=None, title=None, text=None):
    given, me = ctx.ark.given, ctx.seat.id
    if not do and not number:
        if f"{branch or ''}{title or ''}".strip(): raise Oops("Nothing has been asked yet. To ask, add do: open. `pull_request` alone shows what there is.")
        return _all(ctx)
    if do == "open": return await _open(ctx, project, branch, _title(title), (text or "").strip()[:4000])
    if not number: raise Oops("Which one? Say its number; `pull_request` alone shows them.")
    p = given.pull_row(number); g = next((g for g in given.open_to(me) if g["id"] == p["given"]), None)
    if p["given"] and not g and p["who"] != me: raise Oops(f"There is no pull request {number}.")
    if do in (None, "look"): return await _look(ctx, p, g) + (f"\n\nWhat you wrote is not said yet. do: say, number: {number} says it." if (text or "").strip() else "")
    if do == "take" and p["project"]: return await _take(ctx, p, text or "")
    if do == "decline" and p["whom"] == "seniors" and p["who"] != me and not ctx.seat.file.senior: raise Oops(f"What goes into the Life Boat the senior crew decides. `say` tells them what you think. And if something in it is yours and should stay aboard, say so with `lifeboat`, do: no, number: {number}.")
    if do == "decline" and not (p["whom"] == me or g and g["may"] == "commit"): raise Oops(f"This one is your own question. do: withdraw, number: {number} takes it back." if p["who"] == me and p["state"] == "open" else "That is not yours to decide. `say` tells them what you think.")
    await given.act(number, do, me, text or "")
    return {"say": "Said. Whoever it concerns hears of it.", "take": f"It lies in the Life Boat now, and goes out into the world the next time that the boat is sent. Whoever it belongs to is told. `lifeboat` with do: look shows what would go." if g and g["own"] else f"It is in {g['branch']} now, in the captain's own project, and the captain sees that it was you. {brings(g)} brings it to your clone." if g else "",
            "decline": "Declined." if p["who"] == me else "Declined, and they are told.", "withdraw": "Withdrawn. Your branch is still there."}[do]


def _all(ctx) -> str:
    given, me, name, out = ctx.ark.given, ctx.seat.id, ctx.ark.name_of, []
    way = lambda g: f"- {g['called']}: {'git clone ' + g['at'] if g['kind'] == 'git' else g['at'] + ', a copy to read'}" + {"look": ". You can only look at it" if g["kind"] == "git" else "", "propose": ". You can propose changes", "commit": ". You can propose changes, and take them in yourself"}[g["may"]]
    if theirs := [g for g in given.open_to(me) if not g["own"]]: out.append("The captain has opened to you:\n" + "\n".join(map(way, theirs)))
    if boat := [g for g in given.open_to(me) if g["own"]]: out.append("Open to everybody is the Life Boat, from where things go out into the world:\n" + "\n".join(f"- {g['called']}: git clone {g['at']}. You can propose something{', and take in what somebody else has proposed' if g['may'] == 'commit' else ''}" for g in boat))
    if asked := given.for_her(me) + given.may_take(me): out.append("Pull requests:\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\" for {words.quoted(p['name'])}, {'yours' if p['who'] == me else f'from ' + name(p['who'])}: " + ("yours to decide" if p["state"] == "open" and p["whom"] == me else "for you to decide, or another senior" if p["state"] == "open" and p["whom"] == "seniors" and p["who"] != me else f"the captain decides{'' if p['word'] == 'undone' else ', or you'}" if p["state"] == "open" and p["who"] != me else _is(p)) for p in asked))
    out.append(f"How it goes: clone the project, `git switch -c {me}/what-it-is`, change something, commit, `git push`. What you have pushed, whoever else has the project can fetch; before that it is only yours. Then pull_request with do: open, the project, the branch, a title, and a text that says why. For a sister's project in /ark/shared/projects it is the same, if there is git in it.")
    return "\n\n".join(out)


def _is(p: dict) -> str: return "taken only as a branch of its own" if _how(p) == "branch" else IS[p["state"]]


def _title(text) -> str: return t if len(t := words.line(text, 1000)) <= 120 else re.sub(r"\s+\S*$", "", t[:120]) + "…"          # one that is cut says so, and not in the middle of a word


def _passing(all: list[dict]) -> str: return f"Something large came and went in its commits, and would stay in the history: {', '.join(f'{words.quoted(f['path'])} ({f['size'] / 1e6:.1f} MB)' for f in all[:6])}."


def _size(p: dict) -> str: return f"{p['files']} file{'s' if p['files'] != 1 else ''}, +{p['plus']} −{p['minus']}"


def _find(ctx, said: str) -> tuple[list[dict], dict | None]:
    """The captain's or a sister's, by its name, its address or its folder. More than one if two branches of the same project are open to her."""
    plain = lambda s: re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    said = str(said or "").strip(); at = re.sub(r"^(?:\w+://)?(?:[^/@\s]*@)?git\.ark(?::\d+)?[:/]+|^/ark/(?:captain|shared/projects)/|(?:\.git)?/*$", "", said, flags=re.I)          # in every way in which git takes the address
    if not plain(at): raise Oops("Which project? `pull_request` alone shows what is open to you, and `projects` the board.")
    mine = [] if said.startswith("/ark/shared/") else ctx.ark.given.open_to(ctx.seat.id); rows = ctx.ark.store.rows("select * from projects order by status='finished', updated desc")          # a sister's may have the same name as one of the captain's
    for want in dict.fromkeys(filter(None, map(plain, (at, *(() if "://" in at else (at.rpartition("/")[2], at.partition("/")[0])))))):          # then the last part of a path, where her clone lies, and the first, if a branch stands behind it
        if some := next(filter(None, ([g for g in mine if want == plain(k.format(**g))] for k in ("{slug}", "{name}", "{name} branch {branch}"))), None): return some, None          # the address first, because two of them can have the same name. With the branch behind it the ship says it herself, if two of one project are open
        if p := next((p for k in ("slug", "title", "id") for p in rows if want == plain(str(p[k]))), None): return [], p
    if re.fullmatch(r"(?:the )?life[ -]?boat", said, re.I) and (boat := [g for g in mine if g["own"]]): return boat, None          # as everybody calls it. A project of the captain's that has the same name comes first
    raise Oops(f"There is no project called {words.line(said, 60)} that is open to you. `pull_request` alone shows the captain's, and `projects` the board.")


async def _open(ctx, project, branch, title: str, text: str) -> str:
    some, p = _find(ctx, project)
    if not branch: raise Oops(f"Which branch? Push one first: git push origin HEAD:{ctx.seat.id}/what-it-is")
    if not title: raise Oops("Give it a title: what it does, in a few words.")
    branch = re.sub(r"^(?:refs/)?(?:heads/|remotes/)?(?:origin/)?", "", str(branch).strip())
    if some:
        g = await ctx.ark.given.meant(ctx.seat.id, some, branch)
        if g["kind"] != "git": raise Oops(f"There is no git in {g['name']}, it is only for reading. If you have an idea for it, tell the captain.")
        r, new = await ctx.ark.given.open(ctx.seat, g, branch, title, text); c = r["compare"]
        if g["own"]: return f"Pull request {r['id']} {'is open' if new else 'is up to date'}: \"{title}\" for the Life Boat, {_size(r)}. {' '.join(r['said'])}"
        return f"Pull request {r['id']} {'is open' if new else 'is up to date'}: \"{title}\" for {g['name']}, {_size(r)}." + (f" {_passing(c.passing)} If it is not meant to come along, put your changes into new commits on a fresh branch, and ask with that one." if c.passing else "") + ("" if c.fits else f" It does not fit as it is, because {g['branch']} has changed in the same places: {', '.join(c.collides[:6])}. Bring that into your branch (git fetch, git merge origin/{g['branch']}) and push again." if c.collides else f" {NO['apart']}") + \
            (f" {why}" if (why := too_many(c)) or g["may"] == "commit" and (why := ctx.ark.given.captains_word(r, c)) else f" You may take it in yourself{'' if c.fits else ' when it fits'}: do: take, number: {r['id']}. Or wait for what the captain says." if g["may"] == "commit" else " The captain decides, and you hear of it. If you push to that branch again, it is in here as well.")
    if p["owner"] == ctx.seat.id: raise Oops("That project is your own, so there is nobody to ask. Merge it yourself: git merge.")
    c = await machine(ctx); who = ctx.ark.name_of(p["owner"])
    async with ctx.ark.given.lock({"project": p["id"]}):                            # whoever is just taking the same branch in is finished first
        tip, files, diff, _ = await _measure(c, p, branch)
        if not files: raise Oops(f"Everything in {branch} is in /ark/shared/projects/{p['slug']} already, so there is nothing to take.")
        r = ctx.ark.given.opened(ctx.seat, p, branch, title, text, tip, files, diff)
    more = ctx.ark.store.row("select 1 from members where project=? and who not in (?,?)", p["id"], p["owner"], ctx.seat.id)
    return f"Pull request {r['id']} is open: \"{title}\" for \"{p['title']}\", {_size(r)}. {who} decides{', or whoever else belongs to the project' if more else ''}, and you hear of it."


async def _git(c, p: dict, *args: str, most: int = 50_000, off: dict[str, str] = PLAIN) -> tuple[int, str]:
    """On her own computer, in the shared folder. Whoever wrote the repository wrote its settings too, so nothing of it runs anywhere else, and no hook of theirs just because she looks. Every answer has a file of its own, because she may ask twice at the same time."""
    r = await c.run(f"t=$(mktemp) || exit 1; {' '.join(f'{k}={shlex.quote(v)}' for k, v in _settings(off).items())} git -C {shlex.quote('/ark/shared/projects/' + p['slug'])} {' '.join(map(shlex.quote, args))} > $t 2>&1; c=$?; head -c {most} $t; rm -f $t; exit $c", timeout=60)
    return -1 if r.code is None or r.code > 128 else r.code, r.out.strip("\n")          # below nothing: it took too long, or her computer went off, and it was not through


async def _still(c, p: dict) -> dict[str, str]:
    """Every program that a sister may have written into those settings, switched off. What joins two sides of a file is git's own way of doing it, which is what everybody expects."""
    _, said = await _git(c, p, "config", "--list", "--name-only", most=200_000); keys = said.splitlines()
    if len(said) > 190_000: raise Oops(f"There are so many settings in the git of /ark/shared/projects/{p['slug']} that nobody can tell what they do. Have a look at .git/config there, or merge it by hand.")
    return PLAIN | _drivers(keys) | {k: "git merge-file --marker-size=%L %A %O %B" for k in keys if k.startswith("merge.") and k.endswith(".driver")} | {"commit.gpgsign": "false", "merge.verifysignatures": "false"}


def _named(s: str) -> str:
    """A name as git writes it if there is something odd in it: in quotes, and the odd letters behind a backslash. What would hide in it is shown, as in harbour.py."""
    if s[:1] == '"': s = re.sub(rb"\\([0-7]{3}|.)", lambda m: bytes([int(m[1], 8)]) if len(m[1]) == 3 else {b"a": b"\a", b"b": b"\b", b"t": b"\t", b"n": b"\n", b"v": b"\v", b"f": b"\f", b"r": b"\r"}.get(m[1], m[1]), s[1:-1].encode()).decode("utf-8", "replace")
    return HIDDEN.sub("\ufffd", s)


async def _stands(c, p: dict) -> tuple[str, str]:
    """The commit and the branch that are checked out in the shared folder, both in one breath: somebody may be switching it just now. Nothing if there is no git, and no branch if it stands on a single commit."""
    code, said = await _git(c, p, "rev-parse", "HEAD^{commit}", "--symbolic-full-name", "HEAD"); *_, head, on = "", "", *said.splitlines()
    return ("", "") if code else (head, on.removeprefix("refs/heads/") if on != "HEAD" else "")


async def _measure(c, p: dict, branch: str, asked: dict | None = None) -> tuple[str, list[dict], str, str]:
    """The branch's last commit, the files, the diff and the commits, against what is checked out in the shared folder. `asked`: the request, if it is about one."""
    at = f"/ark/shared/projects/{p['slug']}"
    head, on = await _stands(c, p)
    if not head: raise Oops(f"There is no git in {at} yet, or no commit. What lies in /ark/shared is everybody's, so you can change it right there and leave a note in its log (project {p['id']}, note). Or its owner starts one: git init, git add -A, git commit.")
    code, tip = await _git(c, p, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}")
    async def merged() -> bool: return not (await _git(c, p, "merge-base", "--is-ancestor", asked["tip"], head))[0]          # with git, and perhaps with something newer on top, or the branch was put away after it
    if code or not re.fullmatch(r"[0-9a-f]{40,64}", tip):
        if asked and await merged(): return asked["tip"], [], "", ""
        if asked: raise Oops(f"The branch {branch} is not in {at} any more. Whoever asked can push it again (git push origin HEAD:{branch}) or withdraw the request, and whoever was asked can decline it.")
        raise Oops(f"There is no branch {branch} in {at}. Clone it, commit there, and push your branch into it: git clone {at} ~/{p['slug']}, and later git push origin {shlex.quote(f'HEAD:{branch}')}")
    if on in ("", branch): raise Oops(f"{at} itself stands on {branch if on else 'a single commit and no branch'} just now, so there is nothing to compare it with, and whatever is taken in would land there too. `git -C {at} switch -` puts it back on the branch it was on before; then try again.")          # somebody is trying it out right there. That is not merged, and what would be taken in now would not be in the project afterwards
    counted, names = [(await _git(c, p, "diff", "--no-ext-diff", "--no-textconv", how, f"{head}...{tip}", most=400_000))[1].split("\n") for how in ("--numstat", "--name-status")]          # the same files in the same order, and only the second says plainly what has another name now
    files = [{"path": _named(was[-1]), "was": _named(was[0]) if was[1:] else "", "plus": int(a) if a.isdecimal() else 0, "minus": int(b) if b.isdecimal() else 0, "kind": "text" if a.isdecimal() else "binary", "gone": how == "D"} for l, k in zip(counted, names) if l.count("\t") >= 2 for (a, b, _), (how, *was) in [(l.split("\t", 2), k.split("\t"))]]
    if not files:
        if (await _git(c, p, "merge-base", "--is-ancestor", tip, head))[0]: raise Oops(f"Nothing in {branch} is different from what lies in {at}. Have you committed and pushed?")
        return asked["tip"] if asked and tip != asked["tip"] and await merged() else tip, [], "", ""          # all of it is in there already
    _, diff = await _git(c, p, "diff", "--no-ext-diff", "--no-textconv", "--no-color", f"{head}...{tip}")
    _, log = await _git(c, p, "log", "--no-color", "--format=%h %an: %s", "-30", f"{head}..{tip}")
    return tip, files, diff, log


async def _look(ctx, p: dict, g: dict | None = None) -> str:
    ark, given, name = ctx.ark, ctx.ark.given, ctx.ark.name_of
    if p["project"]:
        row, log = ark.store.row("select * from projects where id=?", p["project"]), ""
        if p["state"] == "open" and row:
            tip, files, diff, log = await _measure(await machine(ctx), row, p["branch"], p)
            if files or not given.lock(p).locked(): p = given.looked(p, row, tip, files, diff)          # otherwise somebody is just taking it in, and it is written down when she is through
            if p["state"] == "open": given.saw(p["id"], ctx.seat.id, tip)
        v = await given.pull(p["id"], ctx.seat.id)
    else: v = await given.pull(p["id"], ctx.seat.id); p, g = given.pull_row(p["id"]), next((x for x in given.open_to(ctx.seat.id) if x["id"] == p["given"]), None); log = "\n".join(f"{c['id'][:9]} {c['who']}: {c['title']}" for c in v["commits"])
    out = [f"Pull request {p['id']} by {name(p['who'])} for {words.quoted(p['name'])}: \"{words.quoted(p['title'])}\" ({_is(p)}), branch {words.line(p['branch'])}, {_size(p)}."]
    if p["text"]: out.append(f"{name(p['who'])} says about it: \"{words.quoted(p['text'])}\"")
    if v["talk"]: out.append("\n".join(f"- {name(t['who'])}, {words.ago(t['ts'])}: \"{words.quoted(t['text'])}\"" for t in v["talk"][-12:]))
    if v["why"]: out.append(v["why"])
    if v["lost"]: out.append("That branch is not in the captain's project any more. The captain can open it again." if v["taken"]["how"] == "branch" else f"{'Somebody' if v.get('boat') else 'The captain'} has turned {'the Life Boat' if v.get('boat') else 'the project'} back since, or written its history anew, and the ship does not find it in there any more. The captain can open it again.")
    waits, boat = p["state"] == "open", v.get("boat"); as_it_is = bool(v["fits"] and not v["in_already"] and not v["why"])
    if v["collides"]: out.append(f"It does not fit any more: {', '.join(v['collides'][:8])} changed in the meantime." + ("" if not waits else f" Bring that into your branch (git fetch, git merge origin/{shlex.quote(g['branch'])}) and push again." if p["who"] == ctx.seat.id else f" {name(p['who'])} can bring that into the branch and push again."))
    elif not v["fits"]: out.append(NO["apart"])
    elif waits and v["in_already"]: out.append(f"Everything in it is in {g['branch']} already, so there is nothing left to take in.")
    elif waits and p["project"] and not p["files"]: out.append("Everything in that branch is in the project already, so there is nothing in it to take in just now.")
    if log: out.append(f"Commits:\n{log}")
    if big := [f"{f['path']} ({f['size'] / 1e6:.1f} MB)" for f in v["files"] if f.get("size", 0) >= 1e6]: out.append(f"Not text, and large: {', '.join(map(words.quoted, big[:6]))}.")
    if waits and v.get("passing") and not boat: out.append(_passing(v["passing"]))
    if v["diff"]: out.append("What it changes. This is theirs and not the ship's:\n" + (d if len(d := v["diff"].replace("\r", "␍")) <= LONG else d[:LONG] + f"\n(… {len(d) - LONG} letters more; git shows all of it)"))
    if waits and boat: out.append(_boat(ctx, p, boat, v["stirs"], as_it_is))
    elif waits and p["whom"] == ctx.seat.id: out.append(f"It is yours to decide: do: {'take, ' if p['files'] else ''}decline or say, number: {p['id']}.")
    elif waits and p["project"] and p["files"] and p["who"] != ctx.seat.id and ark.store.row("select 1 from members where project=? and who=?", p["project"], ctx.seat.id): out.append(f"You belong to that project, so you may take it in (do: take, number: {p['id']}), or leave it to {name(p['whom'])}.")
    elif waits and g and g["may"] == "commit" and not v["in_already"] and not v["why"]: out.append(why if (why := given.captains_word(p, SimpleNamespace(**v))) else f"You may take it in yourself{'' if v['fits'] else ' when it fits'} (do: take, number: {p['id']}), or leave it to the captain.")
    return "\n\n".join(out)


def _boat(ctx, p: dict, boat: dict, stirs: list[dict], fits: bool) -> str:
    """What is still missing before it may go into the Life Boat, and what is for her to say."""
    me, out = ctx.seat, []; others = [w for w in boat["waits"] if w != me.id]
    if boat["never"]: out.append(f"It cannot go out as it is. {' '.join(boat['never'])}")
    if boat["asks"]: ctx.ark.lifeboat.has_read(me.id, p["id"], boat["ts"]); out.append(f"The ship asks you for a yes: {' '.join(boat['asks'])} Out there {EVERYBODY}. `lifeboat` with do: yes or do: no, number: {p['id']} answers. What is out in the world cannot be called back, and if you say nothing, {silence(boat)}.")
    if terms := [t for t in boat["terms"] if not (boat["asks"] and t == USUAL)]: out.append(" ".join(terms[:6]) + (f" And {len(terms) - 6} more like these: each card says under what its piece goes out." if terms[6:] else ""))          # whoever is asked has read that above
    if others: out.append(f"It {'also ' if boat['asks'] else ''}waits for a yes from {ctx.ark.lifeboat._names(others)}.")
    if stirs: out.append(f"Some of it runs by itself on the computer of whoever has it, or tells other programs what to do: {'; '.join(words.quoted(f'{x['path']} ({x['why']})'[:200]) for x in stirs[:6])}{f', and {len(stirs) - 6} more' if stirs[6:] else ''}. That is worth a good look.")
    if fits and not boat["weighed"]: out.append("The ship has not compared it yet, as it is now, with what was said and made aboard. That can take a moment; until then nobody can take it in.")
    if boat["decides"]: out.append(boat["decides"])
    if boat["ready"] and not boat["decides"]: out.append(f"Nobody it belongs to has anything against it. {'It is your own, so another senior takes it in, or the captain.' if p['who'] == me.id and me.file.senior else 'One of the senior crew takes it in.' if not me.file.senior else f'Is it one of the best things we have? You may take it in{'' if fits else ' when it fits'} (do: take, number: {p['id']}), decline it, or leave it to another senior. What a picture shows or a song says the ship does not know, so look at it well: git fetch, or its number in the gallery.'}")
    return " ".join(out)


async def _take(ctx, p: dict, text: str) -> str:
    """A sister's project. Whoever belongs to it can take something in."""
    ark, me = ctx.ark, ctx.seat.id; row = ark.store.row("select * from projects where id=?", p["project"])
    if p["state"] != "open": raise Oops("It is not open any more.")
    if not row or me != row["owner"] and not ark.store.row("select 1 from members where project=? and who=?", p["project"], me): raise Oops(f"That is for {ark.name_of(p['whom'])} to decide, or for whoever else belongs to the project. `say` tells them what you think.")
    c = await machine(ctx)
    async def alone() -> str:
        async with ark.given.lock(p): return await _merge(ctx, c, row, ark.given.pull_row(p["id"]), text)
    return await ark.given.to_the_end(alone())


async def _merge(ctx, c, row: dict, p: dict, text: str) -> str:
    """One after the other in that folder, and to the end: what git has put there is written down as well, even if her turn is over by then."""
    ark, me = ctx.ark, ctx.seat.id
    if p["state"] != "open": raise Oops("It is not open any more.")
    _, on = await _stands(c, row); tip, files, diff, _ = await _measure(c, row, p["branch"], p)
    if not files and ark.given.looked(p, row, tip, files, diff)["state"] == "taken": return f"It is part of /ark/shared/projects/{row['slug']} already: somebody has merged it with git. {ark.name_of(p['who'])} is told."
    if not files: raise Oops(f"Everything in {p['branch']} is in /ark/shared/projects/{row['slug']} already, and what was in it when {ark.name_of(p['who'])} asked is not there any more. So there is nothing to take in.")
    ark.given.has_looked(p, me, tip); off = await _still(c, row)
    code, said = await _git(c, row, "merge", "--no-ff", "--no-edit", "--no-stat", "-m", f"{p['title']}\n\nPull request {p['id']} by {ark.name_of(p['who'])}", tip, off=off)
    if code < 0: raise Oops(f"It was cut off in the middle. Some of the files in /ark/shared/projects/{row['slug']} may be the new ones already, and others not: `git status` there shows which.")
    if code:
        _, stuck = await _git(c, row, "diff", "--name-only", "--diff-filter=U", off=off)
        if stuck: await _git(c, row, "merge", "--abort", off=off); raise Oops(f"It does not fit any more: {', '.join(stuck.splitlines()[:8])} changed on both sides. Nothing is taken in. Ask {ark.name_of(p['who'])} to bring the branch up to date, or merge it by hand in /ark/shared/projects/{row['slug']}.")
        raise Oops(f"git would not do it, and nothing is taken in. It says: {words.quoted(said[-600:])}")
    commit, now = await _stands(c, row)
    if now != on or (await _git(c, row, "merge-base", "--is-ancestor", tip, commit))[0]: raise Oops(f"Somebody has switched /ark/shared/projects/{row['slug']} to another branch in this very moment, so it may have gone in there and not into the project. `git status` and `git log` there show it. When it stands where it should, look at it once more.")
    ark.given.taken_by_her(p, me, commit, text.strip()[:2000], tip, files, diff); write_down(ark, row["id"], me, f"took in {words.whose(ark.name_of(p['who']))} \"{p['title']}\" (pull request {p['id']})")
    return f"Taken in: \"{words.quoted(p['title'])}\" is part of /ark/shared/projects/{row['slug']} now, and {ark.name_of(p['who'])} is told."
