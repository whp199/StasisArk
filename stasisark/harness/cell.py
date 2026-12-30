"""The room an older sister's own program runs in, and the life the three programs share.

Claude Code, Codex and agy are only her mind here. Their shell, file, agent and timer tools
are off, and everything she does goes through the Ark's door. So the program needs very
little, and that is all this container holds: the system, read only; her harness folder, as
/mind; the login it needs; the network. The captain's home, desktop, processes and
environment are not there. Her working folder is an empty one with her own name, because
these programs tell her where they run and read instruction files from there upwards.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import shutil
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Iterator, Sequence

from ..reason import reason
from .base import Allowance, Done, Forgotten, Harness, HarnessError, Image, Step, Text, ToolEnd, ToolStart
from .lines import Gone, Lines, Refused

log = logging.getLogger("ark.cell")
MIND, LOGIN = "/mind", "/login"
ETC = ("ssl", "pki", "ca-certificates", "crypto-policies", "ld.so.cache", "ld.so.conf", "ld.so.conf.d", "alternatives", "gai.conf")
PROXIES = tuple(f(k) for k in ("https_proxy", "http_proxy", "all_proxy") for f in (str.lower, str.upper))
SILENCE = 20 * 60                       # seconds without a single line before we stop believing in it
STOPPING = 8                            # seconds a program has to stop when asked
CUT = "It was cut short."


# ---- the container ----------------------------------------------------------
def find(command: str) -> tuple[list[str], str] | None:
    """How to show one installed program in the cell, and its path there. A package that needs its neighbours comes whole."""
    path = os.environ.get("PATH", "") + f":{Path.home()}/.local/bin:/opt/bin:/usr/local/bin:/usr/bin"; where = shutil.which(command, path=path)
    if not where: return None
    real, binds, first = Path(where).resolve(), [], ""
    with contextlib.suppress(OSError), real.open("rb") as f: first = f.readline(200).decode("utf-8", "replace")
    if (by := re.match(r"#!\s*/usr/bin/env\s+(?:-\S+\s+)*([\w.+-]+)", first)) and (runs := shutil.which(by[1], path=path)) and Path(runs).resolve().parent != Path("/usr/bin"):       # npm's programs are scripts, and nvm keeps their node in the captain's home
        binds = ["--ro-bind", str(Path(runs).resolve()), f"/cli/bin/{by[1]}"]
    if real.is_relative_to("/usr"): return binds, str(real)
    whole = next((p for p in reversed(real.parents) if p.name == "node_modules" or (p / f"{command}-package.json").exists()), real)
    return [*binds, "--ro-bind", str(whole), f"/cli/{whole.name}"], f"/cli/{whole.name}/{real.relative_to(whole)}".removesuffix("/.")


def environment(who: str, extra: dict[str, str]) -> dict[str, str]:
    """Built from nothing: the captain's keys and the session the ship was started from stay outside."""
    way_out = {k: os.environ[k] for k in PROXIES if k in os.environ}
    if way_out: way_out |= {k: ",".join(filter(None, (os.environ.get(k), "127.0.0.1,localhost"))) for k in ("no_proxy", "NO_PROXY")}
    return {"HOME": MIND, "USER": who, "LOGNAME": who, "PATH": "/usr/bin:/bin:/cli/bin", "TMPDIR": "/tmp", "TERM": "dumb", "NO_COLOR": "1", "LANG": "C.UTF-8", **way_out, **extra}


def walls(who: str, folder: Path, binds: Sequence[str]) -> list[str]:
    args = ["--unshare-user", "--disable-userns", "--unshare-all", "--share-net", "--die-with-parent", "--hostname", f"{who}-cabin", "--ro-bind", "/usr", "/usr"]
    for d in ("/bin", "/sbin", "/lib", "/lib32", "/lib64"):
        if os.path.islink(d): args += ["--symlink", os.readlink(d), d]
        elif os.path.isdir(d): args += ["--ro-bind", d, d]
    for name in ETC: args += ["--ro-bind-try", f"/etc/{name}", f"/etc/{name}"]
    if os.path.islink("/etc/localtime"): args += ["--symlink", os.path.realpath("/etc/localtime"), "/etc/localtime"]       # programs read the name of the time zone off the link
    args += ["--ro-bind-try", os.path.realpath("/etc/resolv.conf"), "/etc/resolv.conf", "--proc", "/proc", "--dev", "/dev", "--perms", "1777", "--tmpfs", "/tmp"]
    return args + ["--bind", str(folder), MIND, "--dir", f"/home/{who}", *binds]


def shared_login(folder: Path, names: tuple[str, ...]) -> list[str]:
    """The captain's own login, usable and renewable from inside, with everything else in that folder covered.

    The folder and not the file: these programs renew a login by moving a new file over the old one. A cell that
    held only the file would keep an outdated one, and using an outdated login a second time can end it for everybody.
    """
    binds = ["--bind", str(folder), LOGIN]
    for entry in os.scandir(folder):
        if entry.name.startswith(names) or entry.is_symlink() or ".tmp" in entry.name: continue      # links lead nowhere in the cell
        binds += ["--tmpfs", f"{LOGIN}/{entry.name}"] if entry.is_dir() else ["--ro-bind", "/dev/null", f"{LOGIN}/{entry.name}"]
    return binds


def paper(text: str) -> int:
    """A file that exists only in memory, for the program to be given."""
    fd = os.memfd_create("ark")
    os.write(fd, text.encode()); os.lseek(fd, 0, os.SEEK_SET)
    return fd


async def enter(kind: type[Lines], who: str, folder: Path, argv: Sequence[str], *, env: dict[str, str], binds: Sequence[str] = (), name: str = "") -> Lines:
    """Start `argv` in a cell. Host paths are handed over unseen, not on the command line."""
    if not shutil.which("bwrap"): raise HarnessError("Her program needs a room of its own, and bubblewrap builds it. Install the package `bubblewrap`, then wake her again.")
    ids = f"{os.getuid()}:{os.getgid()}"
    papers = {"/etc/passwd": f"{who}:x:{ids}:{who}:{MIND}:/bin/false\n", "/etc/group": f"{who}:x:{os.getgid()}:\n",
              "/etc/hosts": f"127.0.0.1 localhost {who}-cabin\n::1 localhost\n", "/etc/nsswitch.conf": "passwd: files\ngroup: files\nhosts: files dns\n"}
    args, fds = walls(who, folder, binds), []
    try:
        for path, text in papers.items():
            fds.append(paper(text)); args += ["--perms", "0444", "--file", str(fds[-1]), path]
        args += ["--remount-ro", "/", "--chdir", f"/home/{who}"]
        fds.append(paper("".join(a + "\0" for a in args)))
        return await kind.start(["bwrap", "--args", str(fds[-1]), "--", *argv], env=environment(who, env), name=name or argv[0], pass_fds=fds)
    finally:
        for fd in fds: os.close(fd)


def keep(path: Path, text: str) -> None:
    """Write whole, then move into place, readable by nobody else: some of these hold her token."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    new = path.with_name(path.name + ".new")
    with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(text)
    os.replace(new, path)


# ---- the order of things in a turn ------------------------------------------
class Telling:
    """Words wait until it is known whether they are the last, and every tool that starts also ends."""

    def __init__(self, deaf: Callable[[], bool] = lambda: False):
        self.held, self.open, self.deaf, self.was, self.aside = "", set(), deaf, False, False

    @property
    def early(self) -> bool:
        """Something she wrote before she had read what was slipped in is still to be told."""
        return self.was and bool(self.held.strip())

    def words(self, text: str, deaf: bool | None = None, aside: bool = False) -> Iterator[Step]:
        yield from self._let_go()
        self.held, self.was, self.aside = text, self.deaf() if deaf is None else deaf, aside       # what she knew when she wrote it, not when somebody reads it

    def _let_go(self, final: bool = False, aside: bool = False) -> Iterator[Step]:
        text, was_aside, self.held, self.aside = self.held, self.aside, "", False
        if text.strip(): yield Text(text, final, self.was, was_aside or aside)

    def start(self, id: str, name: str, args: dict[str, Any], ours: bool = True) -> Iterator[Step]:
        if id in self.open: return
        yield from self._let_go(aside=name == "say")
        self.open.add(id)
        yield ToolStart(id, name, args, ours)

    def end(self, id: str, ok: bool = True, text: str = "") -> Iterator[Step]:
        if id in self.open:
            self.open.remove(id)
            yield ToolEnd(id, ok, text)

    def the_end(self) -> Iterator[Step]:
        for id in list(self.open): yield from self.end(id, False, CUT)
        yield from self._let_go(final=True)


# ---- the life they share ----------------------------------------------------
class InCell(Harness):
    """A program that is started, spoken to, interrupted, and started again where it left off."""

    name = command = login = ""         # "Codex", "codex", "codex login"
    vital: tuple[str, ...] = ()         # how her program calls the messages without which there is no turn, or no words of hers,
    plan = ""                           # and the one that tells how much of a plan is gone
    hears, waits = 50_000, 900          # bytes of a tool's answer that reach her whole, and seconds a tool may take; beyond that her program cuts

    def __init__(self, ark, seat, mind):
        super().__init__()
        self.ark, self.seat, self.mind = ark, seat, mind
        self.folder = Path(seat.harness_dir)
        self.persona = ""
        self.child: Any = None
        self.busy = False
        self._listening = False         # the program has taken up the turn, and it is not over
        self._stopped = self._asked = False
        self._odd: set[str] = set()     # messages the ship could not read
        self._unread: dict[str, list] = {}      # what was slipped in and she has not taken up yet, by its id
        self._insist: asyncio.TimerHandle | None = None
        self._tell = Telling()

    @property
    def unheard(self) -> bool: return bool(self._unread) or self._tell.early

    # ---- what each program does its own way ----
    def kept(self, session: str) -> bool: raise NotImplementedError
    async def wake(self) -> None: raise NotImplementedError
    async def say(self, text: str, images: Sequence[Image], effort: str | None) -> None: raise NotImplementedError
    def hear(self, msg: dict[str, Any], tell: Telling) -> Iterator[Step]: raise NotImplementedError
    async def hush(self) -> None: raise NotImplementedError
    def called(self, msg: dict[str, Any]) -> str: return str(msg.get("type") or msg.get("method") or "")

    # ---- the harness contract ----
    async def open(self, persona: str, resume: str | None = None) -> None:
        await self.close()
        self.persona, self.session = persona, resume
        if resume and not self.kept(resume): raise Forgotten("Her last conversation is not there any more, so she cannot carry on with it.")
        await self.wake()

    async def turn(self, text: str, images: Sequence[Image] = (), *, effort: str | None = None) -> AsyncIterator[Step]:
        if self.busy: raise RuntimeError("one turn at a time")
        self.busy, self._stopped, self._asked, self._insist = True, False, False, None
        self.usage.turn_in = self.usage.turn_out = 0; self.usage.turn_usd = 0.0
        self._tell = tell = Telling(lambda: self.unheard); done = None
        prev_mind = getattr(self.seat, "_active_mind", None)
        with contextlib.suppress(AttributeError): self.seat._active_mind = self
        try:
            try:
                if not (self.child and self.child.alive): await self.wake()
                child = self.child
                while not child.inbox.empty(): self.between(child.inbox.get_nowait())
                if self._stopped: done = Done("stopped")
                else: await self.say(text, images, effort)
                while not done:
                    msg = await asyncio.wait_for(child.inbox.get(), SILENCE)
                    if msg is None: raise Gone(child.last_words())
                    try:
                        for step in self.hear(msg, tell):
                            if isinstance(step, Done): done = step
                            elif isinstance(step, ToolEnd) and not step.ok and self._asked: yield ToolEnd(step.id, False, CUT)
                            else: yield step
                    except (HarnessError, Gone, Refused): raise
                    except Exception as e:
                        for step in self.puzzled(msg, e): yield step
                    if self._stopped and not done: await self._ask_to_stop()
            except TimeoutError:
                child.kill()
                done = Done("error", f"{self.name} said nothing for {SILENCE // 60} minutes, so the ship let it go. Her conversation is safe. Try again.")
            except Gone as e: done = self.lost(str(e))
            except (HarnessError, Refused) as e: done = Done("error", str(e))
            except Exception as e:                                  # one of the vital ones
                if self.child: self.child.kill()
                done = Done("stopped") if self._stopped else Done("error", f"{self.name} said something the ship does not understand ({type(e).__name__}: {reason(e)}). Perhaps the program was updated and the ship was not.")
            self._listening = False
            if done.error == self.signed_out: await self.close()        # a fresh start reads the login afresh
            for step in tell.the_end(): yield step
            yield done
        finally:
            self.busy = self._listening = False; self._tell = Telling()
            with contextlib.suppress(AttributeError):
                if getattr(self.seat, "_active_mind", None) is self: self.seat._active_mind = prev_mind
            if self._insist: self._insist.cancel()
            if not done and self.child: self.child.kill()       # nobody listens any more, so she should not talk on

    def puzzled(self, msg: dict[str, Any], e: Exception) -> Iterator[Step]:
        """These programs bring themselves up to date, and one day one of them says something in another way. She can do without most of it.
        If it was about the plan, nobody knows any more what is left, so she answers whoever speaks to her and starts nothing herself."""
        what = self.called(msg)
        if what not in self._odd: log.warning("%s: %s said '%s' in a way the ship does not understand (%s: %s)", self.seat.id, self.name, what[:80], type(e).__name__, reason(e))
        if what in self.vital: raise e
        if what == self.plan:
            if what not in self._odd: self.ark.bus.emit("ship", "ark", None, text=f"{self.name} tells in a new way how much of its plan is used, and the ship cannot read it. {self.seat.name} answers when you speak to {self.seat.they.them}, but starts nothing until the ship has learned it.", level="warn", about=self.seat.id)
            yield Allowance(1.0)
        self._odd.add(what)

    def between(self, msg: dict[str, Any] | None) -> None:
        """Something was said while no turn was running."""

    def lost(self, last_words: str) -> Done:
        if self._stopped: return Done("stopped")
        log.warning("%s: %s ended in the middle of a turn. %s", self.seat.id, self.name, last_words)
        return Done("error", f"{self.name} ended in the middle of a turn. Her conversation is safe, and the next turn starts it again.")

    async def interrupt(self) -> None:
        if not self.busy or self._stopped: return
        self._stopped = True
        self._or_else()
        await self._ask_to_stop()

    def _or_else(self) -> None:
        """A program that does not stop when it is asked is ended."""
        if not self._insist: self._insist = asyncio.get_running_loop().call_later(STOPPING, lambda: self.child and self.child.kill())

    async def _ask_to_stop(self) -> None:
        """Once, and only when the program has taken up the turn; before that it would not know what to stop."""
        self._or_else()
        if self._asked or not self._listening or not self.child: return
        self._asked = True
        try: await self.hush()
        except (Gone, Refused): pass                            # then the timer ends it

    async def close(self) -> None:
        self._stopped = True
        child, self.child = self.child, None
        if child: await child.stop()

    # ---- small shared pieces ----
    def missed(self) -> list[dict[str, Any]]:
        """Slipped in last time, but the turn was over first. It goes before whatever is said to her now."""
        left, self._unread = self._unread, {}
        return [part for content in left.values() for part in content]

    def program(self) -> tuple[list[str], str]:
        found = find(self.command)
        if not found: raise HarnessError(f"{self.name} is not installed here. Install it, sign in once with `{self.login}`, then wake her again.")
        return found

    def lacks(self) -> str:
        try: self.program(); return ""
        except HarnessError as e: return str(e)

    @property
    def signed_out(self) -> str: return f"{self.name} is not signed in. Run `{self.login}` in a terminal, then wake her again."

    @property
    def offline(self) -> str: return f"{self.name} cannot reach its servers. Is this computer online? Try again in a minute."

    @property
    def door(self) -> str: return f"http://127.0.0.1:{self.ark.port}/mcp"

    @property
    def extra(self) -> dict[str, str]: return {k: str(v) for k, v in (self.mind.options.get("env") or {}).items()}
