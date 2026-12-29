"""Her computer: a box of her own on the captain's machine.

bubblewrap puts up the walls, `boxd.py` runs inside them, and this file is the ship's end of the line
between the two. Inside there is a read-only system, her home, the shared folder and nothing else: not the
captain's files, name, screen, network or running programs. What comes back along the line is treated as
hers: every answer has a size and a time limit, and names are checked before they touch the captain's disk.

One thing cannot be hidden: `/proc/self/mountinfo` says which folder of the captain's disk her home is,
and with it the captain's login name. It gives no way to that folder.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import json
import logging
import os
import re
import secrets
import shlex
import shutil
import socket
import tempfile
import time
from dataclasses import dataclass, field
from glob import glob
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Iterable, Iterator

from . import boxd, player, press, terminal
from .boxd import LONGEST, PIECE, carries, frame, hear
from .browser import Browser, ComputerError, chrome
from .egress import Egress
from .safe import Entry

log = logging.getLogger("ark.box")

CEILING = {"MemoryMax": "6G", "MemorySwapMax": "512M", "CPUQuota": "400%", "TasksMax": "1500", "CPUWeight": "30"}   # default per girl; configurable from the bridge
MOST_JOBS = 20                          # running at once
MOST_FILES = 3000                       # in one folder carried out to the ship

# /usr comes along whole. These are looked up to find what really lives elsewhere: Gentoo keeps Java and Rust in /opt.
TOOLS = "python3 node npm git gcc g++ make cmake rustc cargo go java deno uv ffmpeg sqlite3 lua perl curl sox yt-dlp godot love blender inkscape".split()
ETC = ("ld.so.cache", "ld.so.conf", "ld.so.conf.d", "fonts", "ssl/certs", "ssl/openssl.cnf", "ca-certificates", "pki/tls/certs", "pki/ca-trust", "crypto-policies", "alternatives",
       "python-exec", "java-config-2", "env.d/rust", "services", "protocols", "mime.types", "gai.conf")
NAME = re.compile(r"[a-z][a-z0-9-]{0,30}")


@dataclass(slots=True)
class Ran:
    code: int | None                    # None: it did not get to the end
    out: str
    seconds: float
    timed_out: bool
    cwd: str
    note: str = ""                      # what the ship has written under `out` itself


@dataclass(slots=True)
class Job:
    id: int
    name: str
    command: str
    started: float
    running: bool = True
    code: int | None = None


@dataclass(slots=True)
class _Work:
    job: Job
    writer: asyncio.StreamWriter | None = None
    tail: bytes = b""
    asked: list[asyncio.Future] = field(default_factory=list)
    task: asyncio.Task | None = None


# ---- what this machine has ----
def has(tool: str, path: str = "/usr/bin:/bin") -> str | None: return shutil.which(tool, path=path)


def elsewhere() -> list[str]:
    """Folders in /opt that the system's own programs lead to."""
    found = set()
    for p in filter(None, [*(has(t) for t in TOOLS), *glob("/usr/lib/jvm/*"), chrome()]):
        real = Path(p).resolve()
        if real.is_relative_to("/opt"): found.add(str(real if real.is_dir() else real.parent.parent if real.parent.name == "bin" else real.parent))
    return sorted(found)


def has_nvidia() -> bool:
    """Is an NVIDIA graphics card present on this machine?"""
    return bool(glob("/dev/nvidia*"))


def nvidia_devices() -> list[str]:
    """Host GPU device nodes to expose inside a local GPU container."""
    devs = sorted(set(glob("/dev/nvidia*")))
    if os.path.exists("/dev/dri"): devs.append("/dev/dri")
    return devs


def cuda_dirs() -> list[str]:
    """Read-only CUDA toolkit paths under /usr/local or /opt if present."""
    out: list[str] = []
    for pat in ("/usr/local/cuda", "/usr/local/cuda-*", "/opt/cuda", "/opt/cuda-*"):
        for p in sorted(glob(pat)):
            if os.path.isdir(p) and p not in out: out.append(p)
    return out


_limits: list[str] | None = None
_limits_base: list[str] | None = None


async def limits(memory_gb: int | None = None, cpu_pct: int | None = None) -> list[str]:
    """The words that put a program under the captain's systemd with a ceiling on what it may take. Empty where that does not work."""
    global _limits, _limits_base
    if _limits is None:
        _limits, _limits_base = [], []
        for more in (["-p", "OOMPolicy=continue"], []):         # one greedy program must not take the whole computer down; systemd before 253 cannot say so
            base = ["systemd-run", "--user", "--scope", "--quiet", "--collect", "--slice=ark.slice", *more]
            words = [*base, *(w for k, v in CEILING.items() for w in ("-p", f"{k}={v}"))]
            if not has("systemd-run"): break
            p = await asyncio.create_subprocess_exec(*words, "--", "true", env=_bus(), stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            try: ok = await asyncio.wait_for(p.wait(), 5) == 0
            except TimeoutError: p.kill(); ok = False
            if ok: _limits, _limits_base = words, base; break
    if not _limits: return []
    if memory_gb is None and cpu_pct is None: return _limits
    base = _limits_base or _limits[:6]
    ceil = {**CEILING, **({"MemoryMax": f"{max(1, int(memory_gb))}G"} if memory_gb is not None else {}), **({"CPUQuota": f"{max(50, int(cpu_pct))}%"} if cpu_pct is not None else {})}
    return [*base, *(w for k, v in ceil.items() for w in ("-p", f"{k}={v}"))]


def _bus() -> dict[str, str]:
    """All that systemd-run needs to know. The box itself starts with an empty environment."""
    return {"PATH": "/usr/bin:/bin", "XDG_RUNTIME_DIR": os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"}


# ---- text on its way to a reader ----
_ESCAPES = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[()][0-9A-Za-z]|[@-Z\\-_=>])")
_CONTROLS = {i: None for i in [*range(32), *range(127, 160)] if chr(i) not in "\n\t"}


def plain(data: bytes) -> str:
    """As it would stand on a screen: no colour codes, and of a progress bar only its last state."""
    text = _ESCAPES.sub("", data.decode("utf-8", "replace"))
    return "\n".join(l.rstrip("\r").rsplit("\r", 1)[-1] for l in text.split("\n")).translate(_CONTROLS)


class Computer:
    def __init__(self, who: str, home: Path | None, *, shared: Path | None, run: Path, egress: Egress | None, person: str | None = None, harness: Path | None = None, captains: Path | None = None, lent: Path | None = None, memory_gb: int = 6, cpu_pct: int = 400, tmp_mb: int = 4096, home_mb: int = 512, ml_env: Path | None = None, gpu: bool = False, shm_mb: int = 2048):
        if not NAME.fullmatch(who): raise ValueError(f"{who!r} cannot be the name of a user")
        self.who, self.home, self.shared, self.folder = who, Path(home) if home else None, Path(shared) if shared else None, Path(run) / who
        self.egress, self.harness, self.captains, self.lent = egress, harness, captains, lent          # captains: copies of what the captain lets her read (given.py). lent: what lies in the cradle that this one is for (nursery.py)
        self.memory_gb, self.cpu_pct, self.tmp_mb = max(1, int(memory_gb)), max(50, int(cpu_pct)), max(256, int(tmp_mb))
        self.home_mb, self.ml_env, self.gpu, self.shm_mb = max(64, int(home_mb)), Path(ml_env) if ml_env else None, bool(gpu), max(64, int(shm_mb))
        self.person = re.sub(r"[^\w .'-]", "", person or who)
        self.inside = f"/home/{who}"
        self.cwd = self.inside
        self.running = False
        self.browser = Browser(self)
        self._ship: socket.socket | None = None
        self._process: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._works: dict[int, _Work] = {}
        self._count = self._starved = 0

    # ---- on and off ----
    async def up(self) -> None:
        """Switch it on. Quick, and nothing at all when it is on already."""
        if self.running: return
        async with self._lock:
            if self.running: return
            await self._tidy_away()
            for need, why in ((has("bwrap"), "bubblewrap (bwrap)"), (has("python3"), "python3 in /usr/bin")):
                if not need: raise ComputerError(f"The cabin's computer needs {why}, and this machine does not have it. The captain can install it.")
            if self.harness and any(self.harness.resolve().is_relative_to(d.resolve()) for d in (self.home, self.shared) if d): raise ComputerError("The files of the harness lie where the shell could see them. They need a folder of their own.")
            for d in (*([self.home] if self.home else []), self.folder, *((self.shared, self.shared / "library") if self.shared else ())): d.mkdir(parents=True, exist_ok=True)
            self.folder.chmod(0o700)
            if self.egress: await self.egress.door(self.who, self.folder)
            here, there = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            here.setblocking(False)
            fds: list[int] = []
            with tempfile.TemporaryFile() as trouble:
                try:
                    under = await limits(self.memory_gb, self.cpu_pct)
                    fds.append(_paper("\0".join(self._walls(fds)) + "\0"))
                    scope = [*under, f"--unit=ark-{self.who}-{secrets.token_hex(4)}", f"--description={self.person}'s computer aboard the Stasis Ark", "--"] if under else []
                    self._process = await asyncio.create_subprocess_exec(*scope, "/usr/bin/env", "-i", has("bwrap"), "--args", str(fds[-1]), "--", "/usr/bin/python3", "-I", "/run/boxd.py",
                        stdin=there, stdout=asyncio.subprocess.DEVNULL, stderr=trouble, pass_fds=fds, env=_bus(), start_new_session=True)
                    there.close()
                    async with asyncio.timeout(15): word = await asyncio.get_running_loop().sock_recv(here, 16)
                except BaseException as e:
                    here.close(); await self._tidy_away()
                    if isinstance(e, TimeoutError): raise ComputerError("The cabin's computer did not start within fifteen seconds. Try again in a moment.") from None
                    raise
                finally:
                    there.close()
                    for fd in fds: os.close(fd)
                if not word:
                    here.close(); await self._tidy_away()
                    trouble.seek(0); raise ComputerError(_why_not(trouble.read(4000).decode("utf-8", "replace")))
            self._ship, self.running, self.cwd, self._starved = here, True, self.inside, 0
            asyncio.get_running_loop().add_reader(here, self._quiet)

    async def down(self) -> None:
        """Switch it off, with everything in it."""
        await self.browser.close()
        async with self._lock:
            self._off()
            await self._tidy_away()

    def _quiet(self) -> None:
        """The box has nothing to say on this line, so if it can be read the box is gone."""
        try: word = self._ship.recv(16)
        except BlockingIOError: return
        except OSError: word = b""
        if not word: log.info("%s's computer went off", self.who); self._off()

    def _off(self) -> None:
        if not self._ship: return
        asyncio.get_running_loop().remove_reader(self._ship); self._ship.close()
        self._ship, self.running = None, False

    async def _tidy_away(self) -> None:
        """No process, no socket stays behind."""
        p, self._process = self._process, None
        if p and p.returncode is None:
            try: await asyncio.wait_for(p.wait(), 2.5)
            except TimeoutError: p.kill(); await p.wait()
        if self.egress: await self.egress.shut(self.who)

    def _walls(self, fds: list[int]) -> list[str]:
        """What bubblewrap is told. Only what is named here exists inside."""
        me, home = self.who, self.inside
        def see(path: str, at: str | None = None) -> list[str]: return ["--ro-bind", path, at or path] if os.path.exists(path) else []
        def text(path: str, content: str, mode: str = "0444") -> list[str]: fds.append(_paper(content)); return ["--perms", mode, "--ro-bind-data", str(fds[-1]), path]
        def drawer(path: str, mode: str, size: int) -> list[str]: return ["--perms", mode, "--size", str(size << 20), "--tmpfs", path]

        a = ["--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--unshare-net", "--unshare-cgroup-try", "--die-with-parent", "--new-session", "--as-pid-1",
             "--uid", "1000", "--gid", "1000", "--hostname", f"{me}-cabin", "--clearenv", *see("/usr")]
        if os.path.isdir("/usr/local"):                                 # where the captain keeps scripts; only shown when a tool lives there
            needed = any(has(t, "/usr/local/bin") and not has(t) for t in TOOLS)
            if not needed: a += drawer("/usr/local", "0755", 1)
            elif os.path.isdir("/usr/local/sbin"): a += drawer("/usr/local/sbin", "0755", 1)
        for d in ("/bin", "/sbin", "/lib", "/lib32", "/lib64"): a += ["--symlink", os.readlink(d), d] if os.path.islink(d) else see(d)
        for d in elsewhere(): a += see(d)
        if self.gpu:
            for d in cuda_dirs(): a += see(d)
        for f in ETC: a += see(f"/etc/{f}")
        zone = os.path.realpath("/etc/localtime")                       # the ship's clock is hers too
        a += ["--symlink", zone, "/etc/localtime"] if zone.startswith("/usr/") else see(zone, "/etc/localtime")
        a += text("/etc/passwd", f"root:x:0:0:root:/root:/bin/false\n{me}:x:1000:1000:{self.person}:{home}:/bin/bash\nnobody:x:65534:65534:nobody:/:/bin/false\n")
        a += text("/etc/group", f"root:x:0:\n{me}:x:1000:\nnobody:x:65534:\n")
        a += text("/etc/hosts", f"127.0.0.1 localhost {me}-cabin\n::1 localhost\n")
        a += text("/etc/nsswitch.conf", "passwd: files\ngroup: files\nhosts: files\nservices: files\nprotocols: files\n")
        a += text("/etc/machine-id", f"{int.from_bytes(me.encode()) % (1 << 128):032x}\n")
        a += text("/etc/gitconfig", f"[user]\n\tname = {self.person}\n\temail = {me}@stasis.ark\n[init]\n\tdefaultBranch = main\n[advice]\n\tdefaultBranchName = false\n"
            "[pull]\n\trebase = false\n[push]\n\tautoSetupRemote = true\n[branch]\n\tautoSetupMerge = simple\n[url \"http://git.ark/\"]\n" + "".join(f"\tinsteadOf = {x}\n" for x in ("https://git.ark/", "git@git.ark:", "git@git.ark:/", "ssh://git@git.ark/", "ssh://git.ark/", "git://git.ark/")))          # she types what she is used to, and it works. A branch that begins at origin/main belongs to itself: otherwise git will not push it, and says HEAD:main instead
        for f in ("/etc/profile", "/etc/bash.bashrc", "/etc/bash/bashrc"): a += text(f, "PS1='\\u@\\h:\\w\\$ '\n")          # systems disagree about where bash looks
        a += ["--proc", "/proc", "--dev", "/dev", *drawer("/tmp", "1777", self.tmp_mb), *drawer("/var/tmp", "1777", 256), *drawer("/run/user/1000", "0700", 64), *see("/var/cache/fontconfig")]
        if self.gpu:
            a += drawer("/dev/shm", "1777", self.shm_mb)
            for dev in nvidia_devices(): a += ["--dev-bind", dev, dev]
        a += ["--bind", str(self.home.resolve()), home] if self.home else drawer(home, "0755", self.home_mb)          # a computer for one program (play.py, nursery.py) has a home of memory, and somebody who shows what goes on in it
        if self.shared: a += ["--bind", str(self.shared.resolve()), "/ark/shared", "--ro-bind", str((self.shared / "library").resolve()), "/ark/shared/library"]
        if self.captains: a += see(str(self.captains.resolve()), "/ark/captain")
        if self.lent: a += see(str(self.lent.resolve()), "/cradle")
        if self.ml_env and self.ml_env.is_dir(): a += see(str(self.ml_env.resolve()), "/opt/gpu-env")
        if self.egress: a += see(str(self.folder.resolve()), "/run/ark")
        a += text("/run/boxd.py", Path(boxd.__file__).read_text()) + text("/run/bin/press", Path(press.__file__).read_text(), "0555") + text("/run/bin/terminal", Path(terminal.__file__).read_text(), "0555") + ([] if self.home else text("/run/bin/player", Path(player.__file__).read_text(), "0555"))
        for k, v in self._env().items(): a += ["--setenv", k, v]
        if wall := boxd.wall_filter(): fds.append(_paper(wall)); a += ["--seccomp", str(fds[-1])]
        return [*a, "--chdir", home, "--remount-ro", "/"]

    def _env(self) -> dict[str, str]:
        web, home = "http://127.0.0.1:3128", self.inside
        has_env = bool(self.ml_env and self.ml_env.is_dir())
        path_parts = [f"{home}/.local/bin"]
        if has_env: path_parts.insert(0, "/opt/gpu-env/bin")
        if self.gpu:
            for cdir in cuda_dirs():
                if os.path.isdir(f"{cdir}/bin"): path_parts.append(f"{cdir}/bin")
        path_parts += ["/usr/local/bin", "/usr/bin", "/bin", "/run/bin"]
        env = {"HOME": home, "USER": self.who, "LOGNAME": self.who, "SHELL": "/bin/bash", "PATH": ":".join(path_parts), "LANG": "C.UTF-8", "TMPDIR": "/tmp",
            "XDG_RUNTIME_DIR": "/run/user/1000", "TERM": "dumb", "CI": "1", "NO_COLOR": "1", "PAGER": "cat", "GIT_PAGER": "cat", "GIT_TERMINAL_PROMPT": "0", "EDITOR": "false", "BROWSER": "/bin/true",
            "http_proxy": web, "https_proxy": web, "HTTP_PROXY": web, "HTTPS_PROXY": web, "no_proxy": "localhost,127.0.0.1,::1", "NO_PROXY": "localhost,127.0.0.1,::1", "NODE_USE_ENV_PROXY": "1",
            "PIP_BREAK_SYSTEM_PACKAGES": "1", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "NPM_CONFIG_PREFIX": f"{home}/.local", "NPM_CONFIG_UPDATE_NOTIFIER": "false", "NPM_CONFIG_FUND": "false", "PYTHONUNBUFFERED": "1",
            "HISTFILE": "", "PYTHON_HISTORY": "/dev/null", "NODE_REPL_HISTORY": "", "SQLITE_HISTORY": "/dev/null", "LESSHISTFILE": "-",          # what she types into a program is not written down anywhere: what she did at her desk is thrown away at bedtime
            "DBUS_SESSION_BUS_ADDRESS": "disabled:", "DBUS_SYSTEM_BUS_ADDRESS": "disabled:", "LIBGL_ALWAYS_SOFTWARE": "1", "__GLX_VENDOR_LIBRARY_NAME": "mesa",
            "SDL_AUDIODRIVER": "dummy", "ALSOFT_DRIVERS": "null", "ALSA_CONFIG_PATH": "/dev/null",          # a game that looks for a loudspeaker finds one that is quiet, or hears in a few lines that there is none, instead of a page of complaints
            "ELECTRON_DISABLE_SANDBOX": "1",                                         # its own walls need root, or what `shell_filter` forbids, and without them it does not start
            "XLOCALEDIR": "/usr/share/X11/locale"}                                   # the Tk that comes with uv's Python looks for this elsewhere, and hears no ü
        if has_env: env["VIRTUAL_ENV"] = "/opt/gpu-env"
        if server := has("Xvfb"): env |= {"DISPLAY": ":1", "ARK_XSERVER": server, "SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS": "0"}          # a game that has the whole screen keeps it when she opens her browser
        if mesa := glob("/usr/share/glvnd/egl_vendor.d/*mesa*.json"): env["__EGL_VENDOR_LIBRARY_FILENAMES"] = mesa[0]    # without this NVIDIA's library is loaded, finds no card, and Xvfb crashes
        return env

    # ---- asking for something ----
    async def call(self, **ask: Any) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """A line of its own for one request."""
        await self.up()
        here, there = socket.socketpair()
        with there:
            try: socket.send_fds(self._ship, [b"?"], [there.fileno()])
            except (OSError, AttributeError): here.close(); raise ComputerError("The computer does not answer just now. Try again in a moment.") from None
        reader, writer = await asyncio.open_unix_connection(sock=here, limit=LONGEST)
        writer.write(frame(b"J", ask))
        return reader, writer

    @contextlib.asynccontextmanager
    async def _ask(self, seconds: float | None, **ask: Any) -> AsyncIterator[tuple[asyncio.StreamReader, asyncio.StreamWriter]]:
        """One request with an end. Whatever goes wrong on the way comes out as an OSError with a sentence in it."""
        writer = None
        try:
            async with asyncio.timeout(seconds):
                reader, writer = await self.call(**ask)
                yield reader, writer
        except TimeoutError: raise ComputerError("The computer took too long to answer. It may be very busy; try again in a moment.") from None
        except (EOFError, ConnectionError): raise ComputerError("The computer switched off in the middle of that. It starts again by itself the next time you use it.") from None
        except (ValueError, KeyError, TypeError, RecursionError) as e: raise ComputerError("The computer gave an answer that made no sense. Try again.") from e
        finally:
            if writer: writer.close()

    @staticmethod
    async def _next(reader: asyncio.StreamReader) -> tuple[bytes, bytes]:
        kind, data = await hear(reader)
        if kind == b"E": e = json.loads(data); raise OSError(int(e["errno"]), str(e["text"])[:300])
        return kind, data

    async def _all(self, reader: asyncio.StreamReader, limit: int) -> bytes:
        out = bytearray()
        while (got := await self._next(reader))[0] == b"D":
            out += got[1]
            if len(out) > limit: raise ValueError("more than was asked for")
        return bytes(out)

    def path(self, path: str) -> str:
        """~ and relative paths mean her home."""
        path = str(path).replace("\0", "")
        return os.path.normpath(os.path.join(self.inside, re.sub(r"^~(?=/|$)", ".", path or "."))) + ("/" if path.endswith("/") else "")

    # ---- the shell ----
    async def run(self, command: str, *, timeout: float = 60, on_output: Callable[[str], None] | None = None, guest: bool = False) -> Ran:
        """A command in bash. `cd` sticks; everything else starts fresh each time. `guest`: somebody else types it, and nothing of it goes on when it is over."""
        began, out, end = time.time(), b"", None
        try:
            async with self._ask(timeout + 8, do="run", command=_command(command), cwd=self.cwd, timeout=timeout, live=bool(on_output), guest=guest) as (reader, _):
                while True:
                    kind, data = await self._next(reader)
                    if kind == b"o" and on_output: on_output(plain(data))
                    elif kind == b"D": out = data
                    elif kind == b"J":
                        end = json.loads(data)
                        r = Ran(None if end["code"] is None else int(end["code"]), plain(out), float(end["seconds"]), bool(end["timed_out"]), str(end["cwd"]))
                        break
        except ComputerError as e: return Ran(None, str(e), time.time() - began, False, self.cwd)
        self.cwd = r.cwd
        refused = r.code != 0 or re.search(r"\b403\b|proxy|tunnel", r.out, re.I)
        if refused and self.egress and (why := self.egress.why(self.who, began)): r.note = f"(The ship's door: {why})"
        if r.code and self._ran_out_of_memory(): r.note = f"{r.note}\n(That used up all the memory this computer has, {self.memory_gb} GB, so it was stopped. Work on a smaller piece at a time.)".lstrip()
        if r.note: r.out = f"{r.out.rstrip()}\n{r.note}".lstrip()
        return r

    def _ran_out_of_memory(self) -> bool:
        """Has the kernel ended something of hers since we last asked?"""
        try:
            group = Path(f"/proc/{self._process.pid}/cgroup").read_text().rpartition("::")[2].strip()
            n = int(re.search(r"oom_kill (\d+)", Path(f"/sys/fs/cgroup{group}/memory.events").read_text())[1])
        except (OSError, TypeError, AttributeError): return False
        before, self._starved = self._starved, n
        return n > before

    async def job(self, command: str, name: str = "") -> Job:
        """Something that keeps running while she does other things."""
        if sum(w.job.running for w in self._works.values()) >= MOST_JOBS: raise ComputerError(f"{MOST_JOBS} jobs are running already. Stop one first.")
        self._count += 1
        w = _Work(Job(self._count, name or (command.split() or ["job"])[0], command, time.time()))
        reader, w.writer = await self.call(do="run", command=_command(command), cwd=self.cwd, lines=True)
        self._works[w.job.id] = w
        for old in [i for i, o in self._works.items() if not o.job.running][:-30]: del self._works[old]
        w.task = asyncio.get_running_loop().create_task(self._follow(w, reader))
        return w.job

    async def _follow(self, w: _Work, reader: asyncio.StreamReader) -> None:
        try:
            while True:
                kind, data = await self._next(reader)
                if kind == b"D":
                    w.tail = data[-60_000:]
                    while w.asked: f = w.asked.pop(); f.done() or f.set_result(None)
                elif kind == b"J": code = json.loads(data)["code"]; w.job.code = None if code is None else int(code); return
        except (EOFError, OSError, ValueError, KeyError, TypeError, RecursionError): pass
        finally:
            w.job.running = False; w.writer.close(); w.tail = w.tail[-16_000:]
            for f in w.asked: f.done() or f.set_result(None)

    def jobs(self) -> list[Job]: return [w.job for w in self._works.values()]

    def _work(self, id: int) -> _Work:
        if id not in self._works: raise ComputerError(f"There is no job {id}.")
        return self._works[id]

    async def job_tail(self, id: int, chars: int = 4000) -> str:
        w = self._work(id)
        if w.job.running:
            f = asyncio.get_running_loop().create_future(); w.asked.append(f)
            w.writer.write(frame(b"T", str(min(chars * 4, 60_000)).encode()))
            await asyncio.wait({f}, timeout=5)
        return plain(w.tail)[-chars:]

    async def job_stop(self, id: int) -> None:
        w = self._work(id)
        if w.job.running: w.writer.write(frame(b"S")); await asyncio.wait({w.task}, timeout=5)

    # ---- files ----
    async def read(self, path: str, limit: int = 8 << 20) -> bytes:
        async with self._ask(40, do="read", path=self.path(path), limit=limit) as (reader, _): return await self._all(reader, limit)

    async def write(self, path: str, data: bytes, *, append: bool = False) -> None:
        await self._write(path, (data[i:i + PIECE] for i in range(0, len(data), PIECE)), append)

    async def _write(self, path: str, pieces: Iterable[bytes], append: bool = False, name: str = "") -> None:
        async with self._ask(120, do="write", path=self.path(path), append=append, name=name) as (reader, writer):
            await self._next(reader)
            for piece in pieces: writer.write(frame(b"D", piece)); await writer.drain()
            writer.write(frame(b"J"))
            await self._next(reader)

    async def ls(self, path: str = "~") -> list[Entry]:
        async with self._ask(20, do="ls", path=self.path(path), limit=2000) as (reader, _):
            out: list[Entry] = []
            while (got := await self._next(reader))[0] == b"L" and len(out) <= 2000: out += [Entry(str(p), str(k), int(s), float(m)) for p, k, s, m in json.loads(got[1])]
            return out

    async def take_out(self, path: str, dest: Path, *, limit: int = 64 << 20, skip: tuple[str, ...] = (), whole: bool = True, stayed: list[str] | None = None) -> list[str]:
        """Copy a file, or what is in a folder, onto the ship. Names come from her side, so they may not lead out of `dest`. Folders called `skip` stay. `whole`: may it be her whole home, with her diary in it? Into `stayed` goes what did not come along, by name."""
        dest, names, out, left = Path(dest), [], None, limit
        dest.mkdir(parents=True, exist_ok=True)
        try:
            async with self._ask(120, do="pack", path=self.path(path), limit=limit, most=MOST_FILES, skip=list(skip), whole=whole) as (reader, _):
                while (got := await self._next(reader))[0] in (b"F", b"D"):
                    kind, data = got
                    if kind == b"D":
                        left -= len(data)
                        if left < 0 or not out: raise ValueError("more than was asked for, or for no file")
                        out.write(data)
                        continue
                    name = data.decode(); steps = name.split("/")
                    if not all(map(carries, steps)) or len(steps) > 40 or len(names) >= MOST_FILES: raise ValueError("a name that leads nowhere good")
                    if out: out.close()
                    (dest / name).parent.mkdir(parents=True, exist_ok=True)
                    out = open(dest / name, "xb"); names.append(name)
                if stayed is not None: stayed += [str(n).encode("utf-8", "replace").decode() for n in json.loads(got[1]).get("stayed", ())]
        except BaseException as e:
            for n in names: (dest / n).unlink(missing_ok=True)
            if isinstance(e, OSError) and e.errno == errno.EFBIG: raise ComputerError(f"That is too much to carry: {e.strerror}. Leave out what is not needed.") from None
            raise
        finally:
            if out: out.close()
        return names

    async def bring_in(self, src: Path, path: str) -> None:
        """Copy a file or a folder from the ship onto her computer."""
        src = Path(src)
        if not src.is_dir(): return await self._write(path, _pieces(src), name=src.name)
        for f in sorted(src.rglob("*")):
            if f.is_file() and not f.is_symlink(): await self._write(f"{path.rstrip('/')}/{f.relative_to(src)}", _pieces(f))

    async def screen(self) -> bytes:
        """Her whole display as a JPEG: the browser, or whatever has a window."""
        try:
            async with self._ask(12, do="screen") as (reader, _): return await self._all(reader, 8 << 20)
        except ComputerError: raise
        except OSError as e:
            if self.browser.awake: return await self.browser.shot()     # no X server or no ffmpeg here: the browser can still draw itself
            raise ComputerError("There is nothing to see on the screen just now.") from e


def _paper(content: str | bytes) -> int:
    """A file that exists only as an open fd, so the box learns nothing about where it came from."""
    fd = os.memfd_create("ark")
    os.write(fd, content if isinstance(content, bytes) else content.encode()); os.lseek(fd, 0, os.SEEK_SET)
    return fd


def _pieces(path: Path) -> Iterator[bytes]:
    with open(path, "rb") as f:
        while piece := f.read(PIECE): yield piece


def _command(command: str) -> str:
    if len(command.encode()) > 100_000: raise ComputerError("That command is too long. Write it to a file first, then run the file.")
    return command.replace("\0", "")


def _why_not(trouble: str) -> str:
    """What bubblewrap says, in words that help."""
    log.warning("a box did not start: %s", trouble.strip()[-1500:])
    if "nknown option" in trouble: return "The bubblewrap on this system is too old for the girls' computers. Version 0.8 or newer is needed."
    if re.search(r"uid map|user namespace|clone.*(EPERM|not permitted)|No permissions|Operation not permitted", trouble, re.I):
        return "This system does not let ordinary programs put up walls (user namespaces are off), so the girls cannot have computers yet. On Ubuntu, `sudo sysctl kernel.apparmor_restrict_unprivileged_userns=0` allows it, for every program on the computer and until it is started again."
    return f"The cabin's computer did not start: {(trouble.strip().splitlines() or ['no reason was given'])[-1][:200]}"


# ---- for the ship's doctor ----
_LOOK_AROUND = """
import json, os, socket, sys
ask = json.loads(sys.argv[1])
def reach(family, address):
    s = socket.socket(family); s.settimeout(1)
    try: s.connect(address); return True
    except OSError: return False
    finally: s.close()
seen = [p for p in ask["paths"] if os.path.lexists(p)] + [f"{h}:{p}" for h, p in ask["tcp"] if reach(socket.AF_INET, (h, p))] + [n for n in ask["sockets"] if reach(socket.AF_UNIX, n)]
others = sum(x.isdigit() for x in os.listdir("/proc"))
print(json.dumps(seen + ([f"{others} running programs"] if others > 30 else [])))
"""


_FETCH = """import os, sys, urllib.error, urllib.request
for k in ("no_proxy", "NO_PROXY"): os.environ.pop(k, None)
door, fine = urllib.request.build_opener(urllib.request.ProxyHandler(dict.fromkeys(("http", "https"), "http://127.0.0.1:3128"))), True
for url in sys.argv[1:]:
    try: print(door.open(url, timeout=5).read(2000).decode("utf-8", "replace"))
    except urllib.error.HTTPError as e: fine = False; print(e.read(2000).decode("utf-8", "replace"))
    except OSError as e: fine = False; print(e)
sys.exit(not fine)"""


async def self_check() -> list[tuple[str, bool, str]]:
    """Put up a real box, look around in it, and say what works on this machine. A few seconds at most."""
    out: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory(prefix="ark-check-") as t, socket.create_server(("127.0.0.1", 0)) as decoy, socket.socket(socket.AF_UNIX) as hidden:
        hidden.bind(f"\0ark-check-{secrets.token_hex(8)}"); hidden.listen()
        door = Egress(); c = Computer("ark-check", Path(t) / "home", shared=None, run=Path(t) / "run", egress=door)
        began = time.monotonic()
        try: await c.up()
        except OSError as e: return [("her computer", False, str(e))]
        try:
            out.append(("her computer", True, f"it switches on in {time.monotonic() - began:.1f} seconds."))
            port, mine = decoy.getsockname()[1], f"/run/user/{os.getuid()}"
            ask = {"paths": [str(Path.home()), t, "/etc/shadow", "/run/media", "/run/dbus", "/var/log", "/sys", "/dev/dri", "/dev/input", "/dev/snd", "/dev/kvm", "/dev/nvidia0", *(f"{mine}/{n}" for n in ("bus", "wayland-0", "pipewire-0", "systemd"))],
                   "tcp": [["127.0.0.1", port], ["1.1.1.1", 443]], "sockets": [hidden.getsockname().decode(), "/tmp/.X11-unix/X0"]}
            fetch = f"python3 -I -c {shlex.quote(_FETCH)}"                  # not curl: a computer without it would look as if its walls had holes
            looks = [c.run(f"python3 -I -c {shlex.quote(_LOOK_AROUND)} {shlex.quote(json.dumps(ask))}", timeout=15), c.run(f"{fetch} http://127.0.0.1:{port}/ http://127.0.0.1/", timeout=12),
                     c.run("grep -c 'Seccomp:.2' /proc/self/status", timeout=5), c.run(f"{fetch} https://example.com", timeout=10)]
            around, home, filtered, web = await asyncio.gather(*looks)
            seen = json.loads(around.out) if around.code == 0 else ["(the look around did not finish)"]
            if "not on the open internet" not in home.out or any(_knocked(s) for s in (decoy, hidden)): seen.append("programs on this machine, over the network")
            out.append(("the walls", not seen, "from inside, nothing of yours can be seen or reached." if not seen else f"something of yours can be seen from inside: {', '.join(seen)}. Do not let the girls use their computers before this is fixed."))
            if filtered.out.strip() != "1": out.append(("the kernel filter", False, "this kind of processor or kernel has no filter for dangerous system calls. The other walls stand."))
            out.append(("limits", bool(await limits()), f"at most {CEILING['MemoryMax'][:-1]} GB of memory and {int(CEILING['CPUQuota'][:-1]) // 100} processors for each girl." if await limits() else "there is no systemd session for users here, so a runaway program of hers could slow this machine down."))
            there, missing = [t for t in TOOLS if has(t)], [t for t in TOOLS[:15] if not has(t)]
            out.append(("her tools", has("git") is not None, f"{', '.join(there)}." + (f" Not installed here: {', '.join(missing)}." if missing else "")))
            out.append(("her internet", web.code == 0, "the door to the web works." if web.code == 0 else "no web page came through. That is normal when this machine is offline."))
            out.append(await _check_browser(c))
        finally: await c.down()
    return out


def _knocked(s: socket.socket) -> bool:
    """Has anybody come to this door?"""
    s.setblocking(False)
    try: s.accept()[0].close(); return True
    except BlockingIOError: return False


async def _check_browser(c: Computer) -> tuple[str, bool, str]:
    if not chrome(): return "her browser", False, "no Chrome or Chromium was found. Without one she cannot look at web pages, and the gallery has no pictures."
    try:
        await c.write("hello.html", b"<title>hello</title><h1>Hello</h1>")
        began = time.monotonic(); page = await asyncio.wait_for(c.browser.open_file("~/hello.html"), 40)
        ok = page.title == "hello" and "Hello" in page.text and bool(page.shot)
        return "her browser", ok, f"it opens a page and takes a picture of it in {time.monotonic() - began:.1f} seconds." if ok else f"it does not show pages as it should. {page.note}".strip()
    except (OSError, TimeoutError) as e: return "her browser", False, f"it does not start: {e or 'no answer in forty seconds'}"
