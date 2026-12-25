"""ark: open the ship, keep it running, put it to sleep, or ask what is wrong."""

from __future__ import annotations

import argparse
import asyncio
import errno
import fcntl
import json
import logging
import logging.handlers
import os
import resource
import shutil
import signal
import socket
import sqlite3
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

from . import __version__, memory, words
from .config import Config
from .paths import PACKAGE, Paths
from .stasis import Moment, NoWay, Stasis, because, no_room

THERE = 3                               # how `ark up` ends when a ship is running already
HELP = """\
  ark            come aboard (starts the ship if it is not running)
  ark up         run the ship in this terminal until Ctrl-C
  ark down       stop the ship; whoever is up goes on with her day next time
  ark status     who is up and where
  ark doctor     what works on this computer and what is missing
  ark box        what lies in the suggestion box; `ark box 123 "words"` writes on slip 123 as the Ark-itect
  ark stasis     which moments were kept, and the way back to one of them
  ark rescue     back to an earlier program of the ship, even when the present one does not start
  ark restore X  carry on with a ship that was kept in the folder X, while there is none here yet

Settings live in {config}. Everything the crew makes is in {data}.
"""


def config(paths: Paths) -> Config: return Config(paths)
def url(cfg: Config) -> str: return f"http://127.0.0.1:{cfg['port']}/"


def ask(cfg: Config, timeout: float = 1.5) -> dict | None:
    """The state of a running ship, or None."""
    try:
        with urllib.request.urlopen(url(cfg) + "api/state", timeout=timeout) as r: return json.load(r)
    except (OSError, ValueError, urllib.error.URLError): return None


def outgrown(paths: Paths) -> bool:
    """The ship was started before its own program was last changed, so what is running is not what is on the disk."""
    try: return (paths.run / "ark.lock").stat().st_mtime < max(f.stat().st_mtime for f in PACKAGE.rglob("*.py"))
    except OSError: return False


def cannot(e: Exception, paths: Paths) -> str:
    """Why there is no ship, in a sentence for a person."""
    if no_room(e): return f"The disk with {paths.data} is full. The ship needs a little room before it can start."
    if isinstance(e, sqlite3.OperationalError): return f"The ship cannot use its memory, {paths.db}: {e}."
    if isinstance(e, sqlite3.Error): return f"The ship's memory, {paths.db}, is damaged ({e}). `ark stasis` shows the moments that were kept, and `ark stasis back MOMENT ship` takes her memory back to one of them."
    return f"The ship keeps everything in {paths.data} and {paths.config}, and something is wrong there: {getattr(e, 'strerror', '') or e}{f' ({e.filename})' if getattr(e, 'filename', None) else ''}. ARK_HOME and ARK_CONFIG can name other folders."


# ---- commands -------------------------------------------------------------------------
def cmd_open(paths: Paths, cfg: Config, args) -> int:
    running, lock, log = ask(cfg), paths.run / "ark.lock", paths.logs / "start.log"
    if running is not None and not sailing(lock): print(f"Something else answers at {url(cfg)}, perhaps somebody else's ship. Put another `port = …` in {paths.config / 'ark.toml'}.", file=sys.stderr); return 1
    if running and outgrown(paths):
        if any(g["state"] in ("awake", "resting") for g in running["seats"]): print("The ship's program is newer than the one that is running. `ark down` and then `ark` brings it in; just now somebody is up.")
        else:
            print("The ship's program is newer than the one that is running, and everybody is asleep. Starting it afresh.")
            if not put_out(paths): print("The old one is still tidying up. Try again in a moment.", file=sys.stderr); return 1
            running = None
    if not running:
        paths.make()
        def start():
            with open(log, "ab") as out: return out.tell(), subprocess.Popen([sys.executable, "-P", "-m", "stasisark", "up", "--leave"], stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True, env={**os.environ, "PYTHONPATH": str(PACKAGE.parent)})
        at, child = start()
        for _ in range(100):
            if ask(cfg, .5): break
            if child.poll() is not None and not sailing(lock):            # if one is sailing, somebody else was quicker, and that ship is just as good
                if child.returncode == THERE: at, child = start(); continue          # that one was only just leaving
                said = log.read_bytes()[at:].decode(errors="replace").strip().split("\n")
                print(said[-1] or (cannot(OSError(errno.ENOSPC, ""), paths) if shutil.disk_usage(paths.data).free < 1 << 20 else "The ship was stopped before it had started."), file=sys.stderr)
                if len(said) > 1: print(f"More is in {log}.", file=sys.stderr)
                return 1
            time.sleep(.15)
        else: print(f"A ship is sailing already, but not at {url(cfg)}. If the port was changed meanwhile: `ark down` and then `ark`." if child.poll() == THERE else "The ship is taking very long to start. `ark up` shows what it is doing.", file=sys.stderr); return 1
    show(url(cfg), cfg.get("window", "app"))
    return 0


def taken_by_another(address: str) -> bool:
    """For a browser "localhost" is ::1 first, where the ship does not listen. If somebody else does, at the same port, the window would show that."""
    try: socket.create_connection(("::1", int(address.rstrip("/").rsplit(":", 1)[1])), .3).close(); return True
    except (OSError, ValueError): return False


def show(address: str, how: str) -> None:
    """A window of its own if there is a Chrome, otherwise whatever browser there is."""
    if how == "none": print(address); return
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")): print(f"There is no screen here to open a window on. The ship is at {address} for a browser on this computer."); return
    quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "start_new_session": True}
    if how == "app":
        # Chrome keeps the size of such a window under the name of the address, and never finds it again if there are dots in that name. "localhost" has none, and there the ship shows the way to the real address (web.py).
        name = address if taken_by_another(address) else address.replace("//127.0.0.1:", "//localhost:")
        for browser in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "brave-browser", "microsoft-edge"):
            if p := shutil.which(browser): subprocess.Popen([p, f"--app={name}"], **quiet); return
    if p := shutil.which("xdg-open") or shutil.which("open"): subprocess.Popen([p, address], **quiet)
    else: print(f"Open {address} in a browser.")


def cmd_up(paths: Paths, cfg: Config, args) -> int:
    paths.make()
    lock = open(paths.run / "ark.lock", "a+")
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: print("The ship is already running. `ark` opens it, `ark down` stops it.", file=sys.stderr); return THERE
    os.ftruncate(lock.fileno(), 0); os.write(lock.fileno(), str(os.getpid()).encode())
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)                    # twelve computers with a browser each keep many lines open
    if soft < 16384: resource.setrlimit(resource.RLIMIT_NOFILE, (min(16384, hard) if hard != resource.RLIM_INFINITY else 16384, hard))
    handlers: list[logging.Handler] = [logging.handlers.RotatingFileHandler(paths.logs / "ark.log", maxBytes=2 << 20, backupCount=3, encoding="utf-8")]
    if not args.leave: handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(asctime)s %(levelname).1s %(name)s: %(message)s", datefmt="%H:%M:%S", handlers=handlers)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)
    try: asyncio.run(sail(paths, stay=not args.leave, open_window=args.window, cfg=cfg))
    except KeyboardInterrupt: pass
    except NoDoor as e: print(f"The ship could not open its door: {e}. She needs two ports, {cfg['port']} and {cfg['port'] + 1}. If something else uses one of them, put another `port = …` in {paths.config / 'ark.toml'}.", file=sys.stderr); return 1
    except (OSError, sqlite3.Error) as e:
        if args.leave: logging.getLogger("ark").exception("no start")          # in a terminal the sentence is enough
        print(cannot(e, paths), file=sys.stderr); return 1
    return 0


class NoDoor(Exception): """One of her two ports is taken."""


async def sail(paths: Paths, stay: bool, open_window: bool, cfg: Config) -> None:
    from .ark import Ark
    from .web import serve
    begun = _before_waking(paths)
    ark = Ark(paths); ark.stay, ark.begun, ark.next_moment = stay, begun, 0
    loop = asyncio.get_running_loop()
    def stop() -> None:
        if ark.stopping.is_set(): os._exit(130)                          # asked twice
        ark.stopping.set()
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP): loop.add_signal_handler(s, stop)
    await ark.start()
    runners = []
    try:
        try: runners = await serve(ark)
        except OSError as e: raise NoDoor(e.strerror or e) from e
        logging.getLogger("ark").info("the ship is at %s", url(cfg))
        if stay: print(f"The ship is at {url(cfg)}   (Ctrl-C stops it)")
        if open_window: show(url(cfg), cfg.get("window", "app"))
        await ark.stopping.wait()
    finally:
        await asyncio.gather(*(r.cleanup() for r in runners), return_exceptions=True)
        await ark.close()


def _before_waking(paths: Paths) -> Moment | None:
    """How the ship lay before this program touches anything: it may be a newer one than yesterday's. The girls' files follow when it sails."""
    still, there = Stasis(paths), paths.db.is_file() and paths.db.stat().st_size
    if not there and any("ship" in m.parts for m in still.moments()): raise sqlite3.DatabaseError("nothing is in it any more; to begin anew, move the folder stasis away as well")          # nobody who has lived here wakes up as a stranger without a word
    try: return still.keep(parts=["ship", "program"]) if there else None
    except (OSError, sqlite3.Error) as e: logging.getLogger("ark").warning("this moment was not kept: %s", e); return None


def put_out(paths: Paths) -> bool | None:
    """Stops the ship and waits for it. None if there is none, False if it takes longer than half a minute."""
    try:
        with open(paths.run / "ark.lock") as lock:
            try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB); return None
            except OSError: pid = int(lock.read() or 0)
        if pid: os.kill(pid, signal.SIGTERM)
    except (OSError, ValueError): return None
    for _ in range(300):
        time.sleep(.1)
        if not sailing(paths.run / "ark.lock"): return True
    return False


def cmd_down(paths: Paths, cfg: Config, args) -> int:
    print({None: "The ship is not running.", True: "The ship lies still. Good night.", False: "The ship is still tidying up; it will be gone in a moment."}[put_out(paths)]); return 0


def cmd_status(paths: Paths, cfg: Config, args) -> int:
    s = ask(cfg) if sailing(paths.run / "ark.lock") else None              # not whoever else answers there
    if not s: print("The ship is not running."); return 1
    rooms = {k: v["name"] for k, v in s["rooms"].items()}
    names = {g["id"]: g["name"] for g in s["seats"]}
    print(f"{s['ship']} at {url(cfg)}" + (", quiet" if s["quiet"] else ""))
    for g in s["seats"]:
        where = rooms.get(g["room"]) or (f"{words.whose(names.get(g['room'][6:], ''))} cabin" if g["room"][6:] != g["id"] else f"{'their' if g.get('bodies', 1) > 1 else 'her'} cabin")
        print(f"  {g['name']:<20} {g['state']:<8} {'in ' + where if g['state'] in ('awake', 'resting') else g['why'] or ''}" + (f", {g['doing']['label']}" if g["doing"].get("label") and g["state"] == "awake" else ""))
    return 0


def sailing(lock: Path) -> bool:
    try:
        with open(lock) as f: fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB); return False
    except BlockingIOError: return True
    except OSError: return False


def cmd_restore(paths: Paths, cfg: Config, args) -> int:
    """A copy of a ship's data folder comes to life again here. It never covers a crew that is already aboard."""
    folder = " ".join(args.rest); kept = next((f for f in (Path(folder), Path(folder) / "data") if (f / "ark.db").is_file()), None)
    if not folder or not kept: print("Which ship? Name the folder it was kept in, the one with ark.db in it.", file=sys.stderr); return 1
    if paths.db.exists(): print(f"There is a crew aboard already, in {paths.data}. Move that folder away first if you want the other one.", file=sys.stderr); return 1
    if sailing(kept / "run" / "ark.lock"): print("That ship is sailing just now. `ark down` it first, so that nothing changes while it is copied.", file=sys.stderr); return 1
    if kept.resolve() == paths.data.resolve() or paths.data.resolve().is_relative_to(kept.resolve()): print("That is this very folder.", file=sys.stderr); return 1
    paths.make(); left = []
    try: shutil.copytree(kept, paths.data, symlinks=True, dirs_exist_ok=True, ignore=lambda d, names: [n for n in names if n == "run" and Path(d) == kept or stat.S_ISSOCK(os.lstat(os.path.join(d, n)).st_mode)])
    except shutil.Error as e: left = [str(x[0]) for x in e.args[0]]          # a pipe, or a file nobody may read: everything else has come along
    paths.make(); print("Everybody is aboard again, with their memories and their things. `ark` opens the ship.")
    if left: print(f"{len(left)} could not be copied and stayed where they were:\n" + "\n".join(f"  {x!r}" for x in left[:20]), file=sys.stderr)
    return 0


def cmd_box(paths: Paths, cfg: Config, args) -> int:
    """The Ark-itect's key to the suggestion box. It opens the box and nothing else, whether the ship is sailing or not."""
    from . import slips
    from .store import Store
    if not paths.db.is_file(): print("There is no ship here yet, and so no box.", file=sys.stderr); return 1
    st = Store(paths.db)
    try:
        if not args.rest:
            print(slips.printed(st, lambda who: "the captain" if who == "captain" else cfg.seats[who].name if who in cfg.seats else who, args.all), flush=True); return 0
        if not args.rest[0].isdecimal() or len(args.rest[0]) > 18: print("Which slip? `ark box` shows their numbers.", file=sys.stderr); return 1
        s = slips.write(st, int(args.rest[0]), "arkitect", " ".join(args.rest[1:]), True if args.done else None)
        print(f"It stands on slip {s['id']} now." + (" Nobody knows whose it is, so it is pinned on the box, for everybody to read." if s["who"] is None else "" if s["who"] == "captain" else " Whoever signed it hears of it in the next moment of her own.")); return 0
    except slips.NotOnASlip as e: print(e, file=sys.stderr); return 1
    except BrokenPipeError: os.dup2(os.open(os.devnull, os.O_WRONLY), 1); return 0          # `ark box | head` has seen enough
    finally: st.close()


def cmd_stasis(paths: Paths, cfg: Config, args) -> int:
    """The moments that were kept, and the way back. While the ship sails only the captain's window can bring something back, so that whoever is up hears of it."""
    s, (do, *more) = Stasis(paths), args.rest or ["look"]
    name = lambda part: {"ship": "the ship's memory", "program": "the program", "shared": "what they share"}.get(part) or f"{words.whose(cfg.seats[w].name if (w := part[5:]) in cfg.seats else w)} files"
    if do == "look":
        for m in s.moments():
            new = [name(p) for p, at in m.parts.items() if at == m.name]
            print(f"{m.name}  {f'{m.why}: ' if m.why else ''}{'nothing had changed' if not new else 'everything' if len(new) == len(m.parts) > 3 else words.listed(new)}")
        print(f"\n`ark stasis keep \"why\"` keeps this moment. `ark stasis back MOMENT WHAT` goes back, with the ship at rest. WHAT: {', '.join(p.removeprefix('home/') for p in s.parts())}, or everything (all but the program).\nEverything lies in {s.folder}."); return 0
    if do == "keep": m = s.keep(" ".join(more), "captain"); print(f"Kept: {m.name}." if m else "There is nothing here to keep yet."); return 0
    if do != "back" or len(more) != 2: print("`ark stasis` shows the moments, `ark stasis keep \"why\"` keeps this one, `ark stasis back MOMENT WHAT` goes back to one.", file=sys.stderr); return 1
    if sailing(paths.run / "ark.lock"): print("The ship is sailing. `ark down` first, or bring back one girl's files or what they share on the bridge, in the stasis chamber.", file=sys.stderr); return 1
    try:
        m, what = s.moment(more[0]), more[1]
        parts = [p for p in m.parts if p != "program"] if what == "everything" else [what if what in ("ship", "program", "shared") else f"home/{what}"]
        for who in (p[5:] for p in parts if p.startswith("home/")): memory.lock(SimpleNamespace(id=who, home=paths.home(who), ark=SimpleNamespace(paths=paths)), False)          # the ship went out while somebody else was typing
        now = s.back(m.name, *parts); print(f"As on {time.strftime('%A, %d %B, %H:%M', time.localtime(m.ts))} again: {words.listed([name(p) for p in parts])}.{f" How it was until now is kept as {now.name}." if now.name != m.name else ""}")
        if s.damaged: print(f"The ship's memory was damaged or gone, so it could not be kept as a moment. What there was lies in {s.damaged} as it was, with works, photos and what lay in letters. If you do not need it, you can delete that folder.")
        try: went_back(paths, m.ts, parts)
        except (OSError, sqlite3.Error) as e: print(f"Only nobody could be told of it, because {because(e)}. When that is mended, the same command once more tells them.", file=sys.stderr); return 1
    except NoWay as e: print(e, file=sys.stderr); return 1
    return 0


def went_back(paths: Paths, to: float, parts: list[str]) -> None:
    """Whoever is concerned is told. If it was the whole ship, whoever lived through the time since then does not know it any more, and nobody should wonder about a hole or make something up for it. Nor was the ship off in that time: whoever was up then went to bed then."""
    if not paths.db.is_file(): return
    from .bus import Event
    from .store import Store
    st, whole = Store(paths.db), "ship" in parts; line = f"The captain has taken the ship's memory back to how it was on {time.strftime('%A, %d %B, at %H:%M', time.localtime(to))}. What came after that is not in it any more."
    for r in st.rows("select key from state where key like 'seat:%'"):
        s = st.get(r["key"]); up = whole and (s.get("woke") or 0) > (s.get("slept") or 0)
        if s.get("boarded"): st.set(r["key"], s | ({"slept": to} if up else {}) | {"news": [*s.get("news", []), *([f"{words.clock()} ({line} If the captain speaks of something you do not know, or something lies on your computer that you do not remember, that may be why.)"] if whole else []), *(words.put_back(p, to) for p in parts if p in ("shared", f"home/{r['key'][5:]}"))]})
    if whole: st.add_event(Event("ship", "ark", None, {"text": line, "level": "info"}, time.time()))
    st.close()


def cmd_doctor(paths: Paths, cfg: Config, args) -> int:
    from .doctor import examine
    return asyncio.run(examine(paths, cfg))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ark", add_help=False)
    p.add_argument("command", nargs="?", default="open", choices=["open", "up", "down", "status", "doctor", "box", "stasis", "rescue", "restore", "help", "version"]); p.add_argument("rest", nargs="*")
    p.add_argument("--done", action="store_true"); p.add_argument("--all", action="store_true")
    p.add_argument("--leave", action="store_true", help=argparse.SUPPRESS)          # stop by itself once the window has been closed and all are asleep
    p.add_argument("--window", action="store_true"); p.add_argument("-v", "--verbose", action="store_true"); p.add_argument("-h", "--help", action="store_true")
    args = p.parse_intermixed_args(argv)                                  # `ark box 123 --done "words"` as well as `ark box 123 "words" --done`
    if len(args.rest) > 1 and args.command not in ("box", "stasis", "restore"): p.error(f"what is {' '.join(args.rest)!r}?")
    paths = Paths()
    if args.help or args.command == "help": print(HELP.format(config=paths.config / "ark.toml", data=paths.data)); return 0
    if args.command == "version": print(__version__); return 0
    cfg = config(paths)
    try:
        if args.command in ("open", "up"):
            paths.make()
            if not args.leave: [print(p, file=sys.stderr) for p in cfg.problems]
        return {"open": cmd_open, "up": cmd_up, "down": cmd_down, "status": cmd_status, "doctor": cmd_doctor, "box": cmd_box, "stasis": cmd_stasis, "rescue": lambda *a: print("That is done by the script `ark` itself: ./ark rescue") or 1, "restore": cmd_restore}[args.command](paths, cfg, args)
    except (OSError, sqlite3.Error) as e: print(cannot(e, paths), file=sys.stderr); return 1


if __name__ == "__main__": sys.exit(main())
