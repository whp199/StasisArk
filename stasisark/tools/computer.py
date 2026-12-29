"""Her computer: a shell, files, eyes and ears for what she made."""

from __future__ import annotations

import asyncio
import difflib
import logging
import os
import re
import shlex
import stat
import time

from .. import memory, words
from ..box import has
from ..harness.base import Image
from ..stasis import NoWay, look, unlock
from . import Oops, Result, tool

log = logging.getLogger("ark.tools")
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")
SOUNDS = (".wav", ".mp3", ".ogg", ".flac", ".m4a", ".opus")
PAGES = (".html", ".htm", ".svg")
SPOKEN = words.listed([name for t, name in {"python3": "Python", "node": "JavaScript", "gcc": "C", "g++": "C++", "rustc": "Rust", "go": "Go", "javac": "Java", "lua": "Lua", "perl": "Perl", "gfortran": "Fortran", "nasm": "assembler", "godot": "Godot", "love": "LÖVE"}.items() if has(t)])          # on this very computer


async def machine(ctx):
    """Hers, switched on."""
    c = ctx.ark.computers[ctx.seat.id]
    if not c.running:
        try: await c.up()
        except Exception as e: raise Oops(f"Your computer does not start: {e} Tell the captain.") from None
    ctx.seat.to_desk()
    return c


KEYS = re.compile(r"EOF when reading a line|^EOFError$|(?:panic:|:\d\d) EOF$|kind: Empty\b|util\.Scanner\.|System\.console\(\)|unsettled top-level await|returned ERR\b|Error opening terminal|could not find terminal|terminal lacks the ability|setRawMode is not a function|Raw mode is not supported|[Ii]nappropriate ioctl for device|No such device or address|\bnot (?:a|to a) (?:tty|terminal)\b|/dev/tty\b|failed tty get|cannot open tty", re.M)          # what programs say that find nobody there
CRY = re.compile(r"Traceback \(most recent|Exception in|\bpanic: |^(?:\s*ERROR\b|[\w.]*[Ee]rror: |thread ')", re.M)          # it failed, whatever `| tail` or `; echo $?` made of its exit code
AHEAD = re.compile(r"(?:\([^()]*\)\s*|(?<!\S)(?:echo|printf|yes|cat)\b(?:'[^']*'|\"[^\"]*\"|[^;&\n'\"])*)(?<!\|)\|(?!\|)\s*")          # answers that were sent ahead: echo yes |
PROGRAM = re.compile(r"(?:(?:python3?|node|java|lua|perl|ruby|bash|cargo|npm|go run)(?: -[um])* (?!-)|[.]/)[~./\w-]+")


def keys(command: str, out: str, moved: bool = False) -> str:
    """Where it can have somebody at the keys. Without what was sent ahead (echo yes |): with that it would only end the same way again. And only the program itself if her `cd` has happened already, or if something would keep the keys away from it."""
    if not KEYS.search(out[-3000:]) or re.search(r"(?m)(?:^|[;&|])\s*terminal\b", command): return ""
    alone = AHEAD.sub("", command[:500]).strip()
    its = PROGRAM.findall(command)
    if not its and "<<" in command: how = "write it into a file first, and then, for example, `terminal python3 quiz.py`"
    elif moved or len(command) > 500 or re.search(r"[|<>\n]|\btimeout\b", alone): how = f"the program by itself, for example `terminal {(its or ['python3 quiz.py'])[-1]}`"
    else: how = f"`terminal {alone if re.fullmatch(r'''[^\s;&$`"'=(]+(?: [^;&$`]+)?''', alone) else shlex.quote(alone)}`"
    return f"(If it wants somebody at the keys, it can have that in a terminal that stays open: {how}. Then go on with `terminal type \"yes\" Enter` or `terminal press Up`.)"


def tail(text: str, n: int = 3000) -> str: return text if len(text) <= n else "…" + text[-n:]


def unsaid(command: str, out: str = "") -> bool:
    """She types into her terminal or a window, and nothing says (yet) what stands in it. It may be her diary."""
    return bool(re.search(r"\bterminal\s+[\"']?(?:type|press)\b|(?:^|[;&|(\n])\s*terminal\b|\bpress\b[^;&|\n]*\btype\b", command)) and " ──" not in out


async def run(ctx, computer, command: str, seconds: float, owner=None) -> str:
    """Run it, let whoever may see her screen watch, and tell her how it went."""
    seat, bus, at = owner or ctx.seat, ctx.ark.bus, computer.__dict__.get("cwd") or "~"
    hers = memory.hers(command, at)                           # a look at her diary is not for whoever watches
    if not unsaid(command): seat.show("term", at, text=f"$ {command}\n")
    sent, held = 0.0, ""

    def arriving(chunk: str) -> None:
        nonlocal sent, held, hers
        held += chunk; hers = hers or memory.hers(held)                       # once it speaks of a page of hers, the rest of it is not for them either
        if time.monotonic() - sent < .2: return
        hers = hers or memory.quotes(seat, held)
        if not hers and not unsaid(command): bus.emit("term", seat.id, seat.cabin, live=True, text=held[-4000:])
        held, sent = "", time.monotonic()
    r = await computer.run(command, timeout=max(1, min(seconds, 600, ctx.seat.waits - 10)), on_output=arriving, **({"guest": True} if owner else {}))
    out = memory.without(seat, r.out.rstrip()) if owner else r.out.rstrip()
    if not unsaid(command, out): seat.show("term", "~/diary" if hers or memory.hers(out) else r.cwd, text=tail(f"$ {command}\n{out}"))
    late = r.timed_out or r.code == 124 and "timeout " in command
    if late and len(out) > 6000: out = f"{out[:3000]}\n(… {len(out) - 6000} letters left out here …)\n{out[-3000:]}"          # a game that finds nobody to ask says so ten thousand times
    how = f"(stopped after {r.seconds:.0f} seconds; use `background` for something that should keep running, and `terminal` for something that waits for keys)" if late else f"(exit code {r.code})" if r.code else ""
    if r.code or CRY.search(out): how = "\n".join(filter(None, (how, keys(command, out, r.cwd != at))))
    return "\n".join(x for x in (out or ("(no output)" if not how else ""), how) if x)


@tool("shell", f"Run a command on your computer: Linux, bash, git, ffmpeg and the web, with {SPOKEN}. You can program anything on it, and what is missing you can install into your home. What asks something or wants keys runs in the command `terminal` (type that in here, and it says how). `cd` sticks between calls. You get what it prints when it is done.",
      {"command": "string: what to type", "seconds": "integer?: how long it may take (60)"}, group="computer", label=lambda a: "typing at her computer")
async def shell(ctx, command, seconds=60): return await run(ctx, await machine(ctx), command, seconds)


def _gpu_label(a: dict) -> str:
    action = str(a.get("do") or "").strip().lower()
    if action == "check": return "checking a GPU job"
    if action == "stop": return "stopping a GPU job"
    return "running a GPU compute job"


@tool("gpu_run", "Run a script or command with GPU access: on Google Colab cloud GPUs (`where: colab`, zero conflict with local crew), on the ship's local graphics card (`where: local`, coordinating with the reactor), or on an external RunPod/SSH host configured by the captain. Leave `command` and `do` empty to see available GPU compute and any active or finished GPU jobs of yours. Long jobs stay running cleanly in the background if they take longer than ~2 minutes (or pass `wait: false` to start in the background right away): call `gpu_run(do=\"check\")` to wait and collect the full output and downloaded files, or `gpu_run(do=\"stop\")` to cancel your active job and release its runtime (or clear an orphaned Colab session when no sister is running one). Pass `folder` (e.g. ~/my_project) to sync a project folder out and pull outputs back on Colab/RunPod, or pass `cradle` (and optional `state`) to mount a nursery cradle read-only at `/cradle` on local GPU or sync it directly to Colab/RunPod. If a small mind comes of it, there is a cradle for it in the nursery (`lay_in_cradle`).",
      {"command": "string?: command to run on the GPU (omit to see available GPU compute and active jobs)", "do": "run|check|stop?: 'run' (default) to start a command, 'check' to wait for and collect an active or finished GPU job, or 'stop' to cancel your active job (or clear an orphaned Colab runtime)", "job": "integer?: optional GPU job number when checking or stopping a specific job", "where": "string?: 'colab', 'local', or a configured RunPod/SSH target (omit to use the active default)", "minutes": "integer?: time limit in minutes (defaults to the bridge setting)", "folder": "string?: for Colab or RunPod/SSH compute, which project folder to sync out and back (e.g. ~/my_project)", "gpu": "string?: for Google Colab, accelerator tier (e.g. T4, L4, A100, or CPU) within the captain's limit", "cradle": "integer?: nursery cradle number to mount read-only at /cradle (local GPU) or sync directly to Colab/RunPod", "state": "integer?: optional earlier state number of that cradle", "wait": "boolean?: true (default) to wait up to ~2 minutes before handing off to the background, or false to start in the background right away"},
      group="computer", label=_gpu_label)
async def gpu_run(ctx, command="", do="", job=None, where="", minutes=None, folder="", gpu="", cradle=None, state=None, wait=True):
    compute = getattr(ctx.ark, "compute", None)
    if not compute: raise Oops("GPU compute is not available on this ship.")
    action = (do or "").strip().lower()
    cmd = (command or "").strip()
    if not action and not cmd:
        if job is not None: action = "check"
        else: return await compute.status_text_async(seat=ctx.seat)
    if action in ("check", "stop"):
        if cmd: raise Oops(f"With `do: {action}`, leave `command` empty.")
        ctx.seat.to_desk()
        hers, shown_where = compute.peek(ctx.seat, where=where, job_id=job)
        out = await (compute.check(ctx.seat, where=where, job_id=job) if action == "check" else compute.stop(ctx.seat, where=where, job_id=job))
        ctx.seat.show("term", "~/diary" if hers or memory.hers(out) else f"gpu:{shown_where}", text=tail(out))
        return out
    if action and action != "run": raise Oops("`do` should be one of: run, check, stop.")
    if not cmd: raise Oops("Say what command to run.")
    ctx.seat.to_desk()
    hers = memory.hers(cmd, folder)
    shown_where = (where or "").strip() or compute.default_where()
    if not hers: ctx.seat.show("term", f"gpu:{shown_where}", text=f"$ {cmd}\n")
    out = await compute.run(ctx.seat, cmd, where=where, minutes=minutes, folder=folder, gpu=gpu, cradle=cradle, state=state, wait=wait)
    ctx.seat.show("term", "~/diary" if hers or memory.hers(out) else f"gpu:{shown_where}", text=tail(f"$ {cmd}\n{out}"))
    return out


@tool("background", "Start something that keeps running, such as a server or a program with a window (`look_at` screen shows it). Without a command: see what is running. With a number: see its latest output, or stop it.",
      {"command": "string?: what to start", "name": "string?: what to call it", "number": "integer?: a job you started", "stop": "boolean?: true to stop that job"}, group="computer")
async def background(ctx, command=None, name="", number=None, stop=False):
    c = await machine(ctx)
    if command:
        j = await c.job(command, name or command.split()[0]); await asyncio.sleep(.7); out = (await c.job_tail(j.id, 1200)).strip()
        return "\n".join(filter(None, (f"Job {j.id} ({j.name}) {'is running' if j.running else f'has ended already, with exit code {j.code}'}.", out, "" if j.running else keys(command, out))))
    if number is not None:
        if number not in {j.id for j in c.jobs()}: raise Oops(f"There is no job {number}.")
        if stop: await c.job_stop(number); return f"Job {number} is stopped."
        return (await c.job_tail(number)).strip() or "(no output yet)"
    return _jobs(c) or "Nothing is running."


def _jobs(c) -> str: return "\n".join(f"{j.id}. {j.name}: {'running' if j.running else f'ended with {j.code}'}" for j in c.jobs())


@tool("read_file", "Read a text file on your computer.", {"path": "string: for example ~/story.txt", "from_line": "integer?: where to start (1)", "lines": "integer?: how many (250)"}, group="computer", label=lambda a: f"reading {short(a.get('path'))}")
async def read_file(ctx, path, from_line=1, lines=250):
    c = await machine(ctx)
    data = await _read(c, path)
    if b"\0" in data[:4000]: raise Oops("That is not a text file. For pictures, sounds and pages use `look_at`.")
    all_ = data.decode("utf-8", "replace").split("\n"); a = max(1, from_line); b, room = a - 1, min(48_000, ctx.seat.hears - 400)
    if a > len(all_): raise Oops(f"{path} has only {len(all_)} line{'' if len(all_) == 1 else 's'}.")
    while b < min(len(all_), a + max(1, min(lines, 1500)) - 1) and (room := room - len(all_[b].encode()) - 1) > 0: b += 1        # whole lines, as many as she can take in at once
    text = "\n".join(all_[a - 1:b]) if b >= a else all_[a - 1][:4000] + " (…this line goes on; `shell` with cut -c shows the rest)"
    ctx.seat.show("file", path, text=text[:4000])
    return (text or "(empty)") + (f"\n(lines {a} to {max(a, b)} of {len(all_)}" + (f"; from_line {max(a, b) + 1} goes on)" if max(a, b) < len(all_) else ")") if b < len(all_) or a > 1 else "")


@tool("write_file", "Write a text file on your computer. Replaces what was there; `add` puts it at the end instead.", {"path": "string: where", "text": "string: everything that goes in it", "add": "boolean?: true to add to the end"}, group="computer", label=lambda a: f"writing {short(a.get('path'))}")
async def write_file(ctx, path, text, add=False):
    c = await machine(ctx)
    try: await c.write(path, text.encode(), append=add)
    except OSError as e: raise Oops(f"That could not be written: {trouble(e)}") from None
    ctx.seat.show("file", path, text=tail(text, 4000) if add else text[:4000])
    n = text.count("\n") + 1
    return f"{'Added' if add else 'Written'}: {path}, {n} line{'s' if n > 1 else ''}."


@tool("edit_file", "Change part of a file: the old text, exactly as it stands there, and what should stand there instead.", {"path": "string: which file", "old": "string: exact text to replace", "new": "string: what to put there", "everywhere": "boolean?: true to replace every occurrence"}, group="computer", label=lambda a: f"editing {short(a.get('path'))}")
async def edit_file(ctx, path, old, new, everywhere=False):
    c = await machine(ctx)
    raw = await _read(c, path)
    if len(raw) >= 8 << 20: raise Oops(f"{path} is larger than 8 MB, and this would lose what comes after that. In the `shell`, sed or python can change it.")
    try: text = raw.decode()
    except UnicodeDecodeError: raise Oops(f"{path} is not UTF-8 text, and this would spoil its other letters. In the `shell`, sed or python can change it, and iconv can turn it into UTF-8.") from None
    n = text.count(old) if old else 0
    if not n:
        near = difflib.get_close_matches((old.strip().split("\n") or [""])[0], text.split("\n"), 1, .5)
        raise Oops(f"That text is not in {path}." + (f" The nearest line is: {near[0].strip()[:200]}" if near else " `read_file` shows what is."))
    if n > 1 and not everywhere: raise Oops(f"That text is there {n} times. Give a few more words around it, or say everywhere.")
    fresh = text.replace(old, new) if everywhere else text.replace(old, new, 1)
    await c.write(path, fresh.encode())
    at = fresh.find(new) if new else 0
    ctx.seat.show("file", path, text=fresh[max(0, at - 1200):at + 2400])
    return f"Changed{f' in {n} places' if everywhere and n > 1 else ''}."


@tool("list_files", "See what is in a folder on your computer. /ark/shared is the folder you all share.", {"path": "string?: which folder (your home)"}, group="computer")
async def list_files(ctx, path="~"):
    c = await machine(ctx)
    try: entries = await c.ls(path)
    except OSError as e: raise Oops(f"{path}: {trouble(e)}") from None
    entries = [e for e in entries if not e.path.rsplit("/", 1)[-1].startswith(".")]
    return "\n".join(f"{e.path}{'/' if e.kind == 'dir' else ''}" + (f"  {size(e.size)}" if e.kind == "file" else "") for e in entries[:200]) or "(nothing here yet)"


@tool("stasis", "Get back what was lost. The ship keeps copies of your files and of /ark/shared: every hour in which something changed (once a day where that would be too much), for two weeks. Nobody else can take something out of yours. Alone: which moments there are. With a path: in which of them it lies, and with only ~ what is not in your home any more. With a moment as well: it comes back, and nothing that you have now is overwritten.",
      {"path": "string?: what you miss, for example ~/story.txt or /ark/shared/projects/lamp", "moment": "string?: out of which one, or only the word last", "forget": "boolean?: true takes it out of every copy of your files instead, for good"}, group="computer", label="looking for something in stasis")
async def stasis(ctx, path=None, moment=None, forget=False):
    ark, me = ctx.ark, f"home/{ctx.seat.id}"; still = ark.stasis; told = lambda m: f"{m.name} ({words.ago(m.ts)})"; often = "hour" if still.every < 86400 else "day"
    if ctx.seat.strangers: raise Oops("Somebody else is typing on your computer this moment. Ask again when that is done.")
    if forget and not path: raise Oops("Say what should go, for example ~/story.txt.")
    await asyncio.to_thread(unlock, ctx.seat.home)
    if not path:
        had, kept = set(), [m for m in await asyncio.to_thread(still.moments) if me in m.parts]
        mine = [m for m in kept if not (m.parts[me] in had or had.add(m.parts[me]))]
        if not mine: return f"Nothing of yours is in stasis yet. The next copy is made within the {often}, if something has changed."
        return "Your files changed between these moments: " + ", ".join(told(m) for m in mine[:30]) + ". `stasis` with a path says in which of them it lies, and with only ~ what is not in your home any more."
    root = f"/home/{ctx.seat.id}"; at = [os.path.normpath(os.path.join(d, re.sub(r"^~(?=/|$)", root, path.strip().removesuffix("*")))) for d in (getattr(ark.computers[ctx.seat.id], "cwd", root), root)]
    if at[0] in (root, "/ark/shared"):
        gone = await asyncio.to_thread(still.missing, me if at[0] == root else "shared")
        raise Oops("One thing after the other, so say which. " + (f"Not there any more: {', '.join(f'{n} (last in {m.name})' for n, m in list(gone.items())[:40])}." if gone else "At the top of that folder nothing is missing."))
    places = [("shared", w[12:]) if w.startswith("/ark/shared/") else (me, w[len(root) + 1:]) for w in at[:1 if forget else 2] if w.startswith((f"{root}/", "/ark/shared/"))]          # where her shell is, or else in her home, where her other tools look
    if not places: raise Oops("Only what lay in your home or in /ark/shared is kept, so say what you miss in there: a file or a folder.")
    part, rel = ([p for p in places if await asyncio.to_thread(still.versions, *p)] or places)[0]; shared = part == "shared"; name = lambda r: f"/ark/shared/{r}" if shared else f"~/{r}"
    lies = lambda: f"{name(rel)} is there from " + ", ".join(f"{told(m)}{'' if stat.S_ISDIR(s.st_mode) else f', {s.st_size} bytes'}" for m, s in there[:12])
    try:
        if forget:
            if shared: raise Oops("What lies in /ark/shared belongs to all of you, so its copies stay for two weeks. If something in there must go at once, tell the captain.")
            n = await asyncio.to_thread(still.forget, ctx.seat.id, rel)
            try: look(ctx.seat.home, rel); still_here = " It still lies in your home, so the next copy will have it again, unless you delete it there as well."
            except OSError: still_here = ""
            knows = " What you wrote with `diary`, `remember` or `promise` stands in the ship's own memory as well. That one is copied too, and nothing can be taken out of it." if memory.HERS.fullmatch(rel.split("/")[0]) else ""
            return (f"{name(rel)} is gone from {n} cop{'y' if n == 1 else 'ies'}, for good." if n else f"{name(rel)} is in no copy.") + still_here + knows
        there = await asyncio.to_thread(still.versions, part, rel)
        if not there: return f"{name(rel)} is in none of the copies. They are made every {often} in which something has changed, so what came and went in between is not there, nor what the ship leaves out: caches, what can be fetched again, and what is locked even for you (chmod 000)."
        if not moment: return f"{lies()}. Name a moment, or `last`, and it comes back."
        which = re.sub(r"^(\S{10}) (\d\d):(\d\d)$", r"\1_\2-\3", re.split(r"[(,]", moment)[0].strip())          # "2026-12-24_11-13 (2 hours ago)" is how she read it
        m = there[0][0] if which.lower() == "last" else next((m for m, _ in sorted(there, key=lambda t: t[0].name != which) if m.name.startswith(which)), None) or await asyncio.to_thread(still.moment, which)
        back = await asyncio.to_thread(still.fetch, m, part, rel)
    except NoWay as e: raise Oops(str(e) if forget else f"{e} {lies()}. Name one of these, or `last`.") from None
    except FileNotFoundError: raise Oops(f"In {m.name} it did not lie there. {lies()}.") from None
    except OSError as e: raise Oops(f"That did not work: {e.strerror or e}. If a link lies in the way, move it aside first.") from None
    return f"{name(back)} is back, as it was {words.ago(m.ts)}." if back == rel else f"There is a {name(rel)} already, and it stays as it is. The one from {words.ago(m.ts)} lies beside it: {name(back)}."


@tool("look_at", "See or hear something you made: a picture, a web page (with its script errors), a drawing, a sound or a film, or the window of a program that is running. Always look before you show it to anybody.", {"path": "string: the file, or only the word screen for what has a window just now"}, group="computer", label=lambda a: f"looking at {short(a.get('path'))}")
async def look_at(ctx, path):
    c = await machine(ctx)
    low = path.lower()
    if low.strip() == "screen": return await _screen(ctx, c)
    if low.strip() == "terminal": raise Oops("What stands in the terminal you see when you type `terminal` in the `shell`.")
    if low.endswith(PAGES): return await _page(ctx, c, path)
    probe = f"f={quote(path)}; [ -f \"$f\" ] || {{ echo missing; exit 3; }}; mkdir -p /tmp/look; "
    out, mime = "/tmp/look/out.png", "image/png"
    if low.endswith(SOUNDS):
        r = await c.run(probe + "ffmpeg -v error -y -i \"$f\" -lavfi 'showspectrumpic=s=900x380:legend=1' /tmp/look/out.png && ffprobe -v error -show_entries format=duration -of csv=p=0 \"$f\" && ffmpeg -hide_banner -nostats -i \"$f\" -af volumedetect -f null - 2>&1 | grep -E 'mean_volume|max_volume' | sed 's/.*] //'", timeout=60)
        about = "A sound. This is its spectrogram: time runs to the right, high notes are at the top. "
    elif low.endswith(PICTURES):
        if low.endswith((".jpg", ".jpeg")):
            out, mime = "/tmp/look/out.jpg", "image/jpeg"
            r = await c.run(probe + "ffmpeg -v error -y -i \"$f\" -frames:v 1 -vf 'scale=min(1100\\,iw):-2' -q:v 3 /tmp/look/out.jpg && ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x \"$f\"", timeout=40)
        else:
            r = await c.run(probe + "ffmpeg -v error -y -i \"$f\" -frames:v 1 -vf 'scale=min(1100\\,iw):-2' /tmp/look/out.png && ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0:s=x \"$f\"", timeout=40)
        about = "A picture. "
    else:
        r = await c.run(probe + "ffmpeg -v error -y -i \"$f\" -vf \"fps=9/$(ffprobe -v error -show_entries format=duration -of csv=p=0 \"$f\"),scale=360:-2,tile=3x3\" -frames:v 1 /tmp/look/out.png && ffprobe -v error -show_entries format=duration -of csv=p=0 \"$f\"", timeout=60)
        about = "Nine moments from it, in order. "
    if r.code:
        if "missing" in r.out: raise Oops(f"There is no file {path}.")
        raise Oops(f"That does not open: {tail(r.out.strip(), 300) or 'the file is damaged or not what its name says'}")
    data = await c.read(out)
    ctx.seat.show("image", path, picture=data)
    facts = r.out.strip().replace("\n", ", ")
    return Result(about + (f"({facts})" if facts else ""), [Image(data, mime)])


async def open_page(c) -> bool:
    """Has she a page of hers open in her browser, or in anything that runs outside her terminal?"""
    b, r = c.browser, await c.run("for p in /proc/[0-9]*; do read -r s < $p/stat; set -- ${s##*) }; [ $5 = 0 ] && tr '\\0' ' ' < $p/cmdline && readlink $p/cwd; done | grep -v /run/bin/terminal", timeout=8)
    return memory.hers(b.current[0] if b.awake and b.current else "", r.out, *(j.command for j in c.jobs() if j.running))


async def window(seat, c) -> tuple[str, bytes]:
    """What has a window on her screen just now, in words and as a picture. Whoever may see her screen sees it, unless a page of her diary is open somewhere."""
    r = await c.run("/run/bin/press windows", timeout=8); there = r.out.strip()
    if r.code != 0: raise Oops(there or "Your screen does not answer just now.")          # it says why: this computer may have no screen for windows
    if there.startswith("There is no window"): raise Oops("Nothing has a window on your screen just now." + (" This is what you started last:\n" + "\n".join(jobs.splitlines()[-5:]) + "\nWhat is running may need a moment, so look again. Why something has ended, `background` says with its number." if (jobs := _jobs(c)) else " Start the program with `background` first."))
    data = await c.screen()                                                               # after the names, because `press` puts her browser under the rest
    seat.show("image", "~/diary" if memory.hers(there) or await open_page(c) else "the screen", picture=data, window=True)
    return there, data


async def _screen(ctx, c) -> Result:
    """Whatever has a window just now, and how to press something in it."""
    there, data = await window(ctx.seat, c)
    return Result(f"On your screen, the one on top first:\n{there}\nIn the `shell` you can use it: press Right Right space, press Right:2 to hold a key for two seconds, press click 320,200, press type \"hello\". Places are counted in this picture, from its top left corner.", [Image(data, "image/jpeg")])


def goes_dark(ctx, c, path: str) -> bool:
    """Is this a page of her diary? Then her screen is dark before the browser has it, and not only afterwards: somebody may be looking at that moment."""
    if mine := memory.hers(path, c.path(path)): ctx.seat.show("image", "~/diary")
    return mine


async def _page(ctx, c, path: str) -> Result:
    """Her own browser shows her own page, so what she sees is what it is."""
    if (await c.run(f"[ -f {quote(path)} ]", timeout=10)).code: raise Oops(f"There is no file {path}.")
    mine = goes_dark(ctx, c, path)
    shown = await c.browser.open_file(path)
    if not shown.shot: raise Oops(f"That does not open: {shown.note or 'the browser shows nothing'}")
    shot, errors = shown.shot, await c.browser.errors()
    ctx.seat.show("image", "~/diary" if mine else path, picture=shot, moves=True)
    text = f"This is how it looks." + (f" {shown.note}" if shown.note else "")
    if errors: text += "\nIt complains:\n" + "\n".join(f"- {e[:240]}" for e in errors[:6])
    else: text += " No script errors."
    if shown.text.strip(): text += f"\nIts text begins: {shown.text.strip()[:600]}\n(It is open in your browser now. `click`, `type_in` and `scroll` work on it, so you can try it like anybody else would.)"
    return Result(text, [Image(shot, "image/jpeg")])


async def _read(c, path: str) -> bytes:
    try: return await c.read(path)
    except FileNotFoundError: raise Oops(f"There is no file {path}.") from None
    except IsADirectoryError: raise Oops(f"{path} is a folder. `list_files` shows what is in it.") from None
    except OSError as e: raise Oops(f"{path}: {trouble(e)}") from None


def trouble(e: OSError) -> str: return str(e.strerror or e).rstrip(".") + "."


def quote(path: str) -> str: return "~/" + shlex.quote(path[2:]) if path.startswith("~/") else shlex.quote(path)
def short(path) -> str: return re.sub(r"^.*/(?=[^/]+/?$)", "", str(path or "a file"))[:40]
def size(n: int) -> str: return f"{n} bytes" if n < 1024 else f"{n / 1024:.0f} KB" if n < 1 << 20 else f"{n / (1 << 20):.1f} MB"
