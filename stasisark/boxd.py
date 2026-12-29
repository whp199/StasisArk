"""What runs her computer from the inside: the first process in the box.

The ship holds the other end of its standard input. When that line goes quiet, the computer switches off,
so nothing of hers outlives the ship. Whatever the ship asks for arrives through that line as a socket of
its own; there is no door in the box that her own programs could knock on.

Runs as `python3 -I` with whatever Python the machine has (3.10 or newer), standard library only. The
ship imports the framing and the kernel filters from here, so importing this file does nothing.
"""

from __future__ import annotations

import asyncio
import ctypes
import errno
import fcntl
import json
import os
import platform
import resource
import signal
import socket
import stat
import struct
import time

LONGEST = 1 << 20                       # of one frame
PIECE = 256 << 10
SCREEN = "1280x800"


# ---- how the ship and the box talk: a letter, four bytes of length, that many bytes ----
def frame(kind: bytes, data=b"") -> bytes:
    if not isinstance(data, bytes): data = json.dumps(data).encode()
    return kind + len(data).to_bytes(4, "big") + data


async def hear(reader: asyncio.StreamReader) -> tuple[bytes, bytes]:
    """The next frame. EOFError when the other side has hung up."""
    head = await reader.readexactly(5)
    size = int.from_bytes(head[1:], "big")
    if size > LONGEST: raise ValueError("a frame that is far too long")
    return head[:1], await reader.readexactly(size) if size else b""


def carries(name: str) -> bool:
    """A name that can be written on another disk and shown to people."""
    return name not in ("", ".", "..") and "/" not in name and name.replace("\u200d", "").isprintable() and len(name.encode()) <= 255


async def pour(reader, writer, idle: float | None = None) -> None:
    """Everything from one to the other, then say that it is over."""
    try:
        while data := await (asyncio.wait_for(reader.read(PIECE), idle) if idle else reader.read(PIECE)):
            writer.write(data); await writer.drain()
        writer.write_eof()
    except OSError: writer.close()


async def tie(one, other) -> None:
    """Two connections become one, until both have said all they had to say."""
    ways = [asyncio.ensure_future(pour(one[0], other[1])), asyncio.ensure_future(pour(other[0], one[1]))]
    try:
        await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
        await asyncio.wait(ways, timeout=600)
    finally:
        for w in ways: w.cancel()
        one[1].close(); other[1].close()


# ---- what programs in the box may not ask of the kernel ----
_LOAD, _IS, _FROM, _BITS, _GIVE = 0x20, 0x15, 0x35, 0x45, 0x06
_YES, _NO = 0x7FFF0000, 0x00050000
_NR, _ARCH, _ARG0, _ARG1 = 0, 4, 16, 24
_MACHINES = {
    "x86_64": (0xC000003E, dict(keyctl=250, add_key=248, request_key=249, bpf=321, perf_event_open=298, userfaultfd=323, kexec_load=246, kexec_file_load=320, init_module=175,
        finit_module=313, delete_module=176, open_by_handle_at=304, swapon=167, swapoff=168, reboot=169, acct=163, quotactl=179, syslog=103, kcmp=312, fanotify_init=300,
        io_uring_setup=425, io_uring_enter=426, io_uring_register=427, socket=41, ioctl=16, unshare=272, clone=56, clone3=435, setns=308)),
    "aarch64": (0xC00000B7, dict(keyctl=219, add_key=217, request_key=218, bpf=280, perf_event_open=241, userfaultfd=282, kexec_load=104, kexec_file_load=294, init_module=105,
        finit_module=273, delete_module=106, open_by_handle_at=265, swapon=224, swapoff=225, reboot=142, acct=89, quotactl=60, syslog=116, kcmp=272, fanotify_init=262,
        io_uring_setup=425, io_uring_enter=426, io_uring_register=427, socket=198, ioctl=29, unshare=97, clone=220, clone3=435, setns=268)),
}
_SPECIAL = ("socket", "ioctl", "unshare", "clone", "clone3", "setns")


def _program(rules: list[tuple[int, int, int, int]]) -> bytes: return b"".join(struct.pack("<HBBI", *r) for r in rules)


def wall_filter() -> bytes | None:
    """For everything in the box: no keyrings, no kernel modules, no tracing, no odd kinds of socket, no typing into other terminals."""
    if platform.machine() not in _MACHINES: return None
    arch, n = _MACHINES[platform.machine()]
    p = [(_LOAD, 0, 0, _ARCH), (_IS, 1, 0, arch), (_GIVE, 0, 0, _NO | errno.ENOSYS), (_LOAD, 0, 0, _NR)]
    if platform.machine() == "x86_64": p += [(_FROM, 0, 1, 0x40000000), (_GIVE, 0, 0, _NO | errno.ENOSYS)]
    for name, number in n.items():
        if name not in _SPECIAL: p += [(_IS, 0, 1, number), (_GIVE, 0, 0, _NO | (errno.ENOSYS if name.startswith("io_uring") else errno.EPERM))]
    p += [(_IS, 0, 7, n["socket"]), (_LOAD, 0, 0, _ARG0), (_IS, 4, 0, socket.AF_UNIX), (_IS, 3, 0, socket.AF_INET), (_IS, 2, 0, socket.AF_INET6), (_IS, 1, 0, socket.AF_NETLINK),
          (_GIVE, 0, 0, _NO | errno.EAFNOSUPPORT), (_GIVE, 0, 0, _YES)]
    p += [(_IS, 0, 4, n["ioctl"]), (_LOAD, 0, 0, _ARG1), (_IS, 1, 0, 0x5412), (_IS, 0, 1, 0x541C), (_GIVE, 0, 0, _NO | errno.EPERM)]      # TIOCSTI, TIOCLINUX
    return _program(p + [(_GIVE, 0, 0, _YES)])


def shell_filter() -> bytes | None:
    """For her own programs, on top: no user namespaces, where most kernel holes are. Only the browser needs them, for its own sandbox."""
    if platform.machine() not in _MACHINES: return None
    arch, n = _MACHINES[platform.machine()]
    return _program([(_LOAD, 0, 0, _ARCH), (_IS, 1, 0, arch), (_GIVE, 0, 0, _YES), (_LOAD, 0, 0, _NR),
        (_IS, 0, 1, n["clone3"]), (_GIVE, 0, 0, _NO | errno.ENOSYS), (_IS, 0, 1, n["setns"]), (_GIVE, 0, 0, _NO | errno.EPERM),
        (_IS, 2, 0, n["unshare"]), (_IS, 1, 0, n["clone"]), (_GIVE, 0, 0, _YES), (_LOAD, 0, 0, _ARG0), (_BITS, 0, 1, 0x10000000), (_GIVE, 0, 0, _NO | errno.EPERM), (_GIVE, 0, 0, _YES)])


# ---- inside ----
HOME = os.environ.get("HOME", "/")
LINE, WHERE = 18, 19                    # the shell reads its command from one, and tells on the other which folder it ended in
libc = ctypes.CDLL(None, use_errno=True)
DUMPABLE, SECCOMP, HEIR = 4, 22, 36     # prctl


class Filter(ctypes.Structure): _fields_ = [("n", ctypes.c_ushort), ("p", ctypes.c_void_p)]


_shell = shell_filter() or b""
_shell_bytes = ctypes.create_string_buffer(_shell)
_shell_filter = Filter(len(_shell) // 8, ctypes.addressof(_shell_bytes))
_files = resource.getrlimit(resource.RLIMIT_NOFILE)
_counts_apart = tuple(int(x) for x in os.uname().release.split("-")[0].split(".")[:2] if x.isdigit()) >= (5, 14)
_ended: dict[int, asyncio.Future] = {}


def reap() -> None:
    """The first process looks after every orphan."""
    while True:
        try: pid, status = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError: return
        if not pid: return
        if (f := _ended.pop(pid, None)) and not f.done(): f.set_result(os.waitstatus_to_exitcode(status))


def stay() -> None:
    """Somebody else is typing. One process stays between her command and the rest of the computer: whatever the command leaves behind falls to it, and it ends all of that when the command is over."""
    libc.prctl(HEIR, 1, 0, 0, 0)
    first = os.fork()
    if not first: return                                        # this one goes on and becomes the command
    def enough(*_): raise InterruptedError
    signal.signal(signal.SIGTERM, enough); os.closerange(0, 4096)
    code = -signal.SIGTERM
    try:
        while (got := os.waitpid(-1, 0))[0] != first: pass
        code = os.waitstatus_to_exitcode(got[1])
    except InterruptedError: time.sleep(.4)                     # its time is up, and it has been told
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    while True:
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{p}/stat") as f: mine = int(f.read().rsplit(")", 1)[1].split()[1]) == os.getpid()
                if mine: os.kill(int(p), signal.SIGKILL)
            except OSError: pass
        try: os.waitpid(-1, 0)                                  # and whatever that one had started falls to this one next
        except ChildProcessError: os._exit(code if code >= 0 else 128 - code)


def spawn(argv: list[str], out: int, cwd: str = HOME, fds: dict[int, int] | None = None, tame: bool = True, guest: bool = False) -> tuple[int, asyncio.Future]:
    """Start a program in a group of its own. `fds` maps a number it will know to one of ours."""
    ended = asyncio.get_running_loop().create_future()
    pid = os.fork()
    if pid:
        _ended[pid] = ended
        return pid, ended
    try:
        os.setsid()
        if guest: stay()
        spare = {want: fcntl.fcntl(have, fcntl.F_DUPFD, 60) for want, have in {0: os.open("/dev/null", os.O_RDONLY), 1: out, 2: out, **(fds or {})}.items()}
        for want, have in spare.items(): os.dup2(have, want); os.close(have)
        for s in (signal.SIGPIPE, signal.SIGXFSZ, signal.SIGCHLD, signal.SIGINT): signal.signal(s, signal.SIG_DFL)
        resource.setrlimit(resource.RLIMIT_NOFILE, _files)
        libc.prctl(DUMPABLE, 1, 0, 0, 0)
        if tame:
            with open("/proc/self/oom_score_adj", "w") as f: f.write("500")       # when memory runs out her programs go first, not the computer
            if _counts_apart: resource.setrlimit(resource.RLIMIT_NPROC, (1000, 1000))   # a fork bomb stops here, and there is still room to end it
            if _shell and libc.prctl(SECCOMP, 2, ctypes.byref(_shell_filter), 0, 0): raise OSError(ctypes.get_errno(), "the filter could not be set")
        try: os.chdir(cwd)
        except OSError: os.chdir(HOME)
        os.execve(argv[0], [os.path.basename(argv[0]), *argv[1:]], os.environ)
    except BaseException as e: os.write(2, f"{argv[0]} did not start: {e}\n".encode())
    finally: os._exit(127)


async def finish(pid: int, ended: asyncio.Future, patience: float = 1.0) -> None:
    """Ask the whole group to stop, then insist."""
    for s, wait in ((signal.SIGTERM, patience), (signal.SIGKILL, 1.0)):
        try: os.killpg(pid, s)
        except OSError: pass
        await asyncio.wait({ended}, timeout=wait)


class Printed:
    """What a program prints. Something short is kept whole, something long keeps its beginning and its end."""

    def __init__(self, first: int = 40_000, last: int = 20_000, live=None):
        self.first, self.last, self.live = first, last, live
        self.head, self.tail, self.total, self.fresh = bytearray(), bytearray(), 0, b""

    def add(self, data: bytes) -> None:
        self.total += len(data)
        room = self.first - len(self.head)
        self.head += data[:room]; self.tail += data[max(0, room):]
        if len(self.tail) > 2 * self.last + PIECE: del self.tail[:-self.last]
        if self.live:
            if not self.fresh: asyncio.get_running_loop().call_later(.08, self._show)
            self.fresh = (self.fresh + data)[-8000:]

    def _show(self) -> None:
        if self.live: self.live(self.fresh)
        self.fresh = b""

    def whole(self) -> bytes:
        if self.total <= self.first + self.last: return bytes(self.head + self.tail)
        head, tail = bytes(self.head), bytes(self.tail[-self.last:])
        head, tail = head[:head.rfind(b"\n", len(head) // 2) + 1] or head, tail[tail.find(b"\n", 0, len(tail) // 2) + 1:]
        cut = self.total - len(head) - len(tail)
        return head + f"\n[... {cut:,} bytes in the middle are left out ...]\n\n".encode() + tail

    def end(self, n: int) -> bytes: return bytes((self.head + self.tail)[-n:] if len(self.tail) < n else self.tail[-n:])


def follow(fd: int, printed: Printed) -> asyncio.Future:
    """Read whatever comes out of a pipe until nobody holds the other end."""
    loop = asyncio.get_running_loop(); over = loop.create_future()
    os.set_blocking(fd, False)

    def more() -> None:
        try: data = os.read(fd, PIECE)
        except BlockingIOError: return
        if data: printed.add(data)
        else: loop.remove_reader(fd); os.close(fd); over.done() or over.set_result(None)
    loop.add_reader(fd, more)
    return over


# ---- what the ship can ask for. Each gets the request and the line, and answers with frames ----
async def run(ask: dict, reader, writer) -> None:
    """A command in bash. The ship may ask how it is going (T), or that it stops (S). Hanging up stops it too. `lines`: a program in C or LÖVE would keep what it prints to itself until there is a lot of it; `stdbuf` makes every line come out at once."""
    began = time.monotonic(); await screen_.on()                 # right after the switch it takes a moment, and her first program may want a window
    printed = Printed(live=(lambda b: writer.write(frame(b"o", b))) if ask.get("live") else None)
    out, out_there = os.pipe(); where, where_there = os.pipe()
    line = f"trap 'pwd >&{WHERE}' EXIT; {ask['command']}"
    paper = os.memfd_create("line"); os.write(paper, line.encode()); os.lseek(paper, 0, os.SEEK_SET)          # an argument would stand in the process list, for every program on the captain's computer to read
    pid, ended = spawn([*(["/usr/bin/env", "ASAN_OPTIONS=verify_asan_link_order=0", "/usr/bin/stdbuf", "-oL"] if ask.get("lines") and os.path.exists("/usr/bin/stdbuf") else []), "/bin/bash", "-c", f'eval "$(/bin/cat <&{LINE})" {LINE}<&-'], out_there, ask["cwd"], fds={WHERE: where_there, LINE: paper}, guest=ask.get("guest", False))
    os.close(out_there); os.close(where_there); os.close(paper)
    over = follow(out, printed)
    timed_out, limit = False, ask.get("timeout")
    said = asyncio.ensure_future(hear(reader))
    while not ended.done():
        await asyncio.wait({ended, said}, timeout=None if limit is None else max(0, began + limit - time.monotonic()), return_when=asyncio.FIRST_COMPLETED)
        if ended.done(): break
        if not said.done(): timed_out = True; await finish(pid, ended); break
        try: kind, data = said.result()
        except (EOFError, OSError): await finish(pid, ended); break
        if kind == b"S": await finish(pid, ended); break
        writer.write(frame(b"D", printed.end(int(data))))
        said = asyncio.ensure_future(hear(reader))
    said.cancel()
    await asyncio.wait({over}, timeout=.15)                     # something left in the background may hold the pipe; it is read on and forgotten
    os.set_blocking(where, False)
    try: cwd = os.read(where, 8192).decode("utf-8", "replace").strip("\n").split("\n")[-1]
    except BlockingIOError: cwd = ""
    os.close(where)
    printed.live = None
    code = ended.result() if ended.done() and not timed_out else None
    writer.write(frame(b"D", printed.whole()))
    writer.write(frame(b"J", {"code": 128 - code if code and code < 0 else code, "timed_out": timed_out, "seconds": time.monotonic() - began, "cwd": cwd if cwd.startswith("/") else ask["cwd"]}))


def opened(path: str) -> tuple[int, os.stat_result]:
    """Ordinary files only: a pipe would never answer."""
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
    st = os.fstat(fd)
    if stat.S_ISREG(st.st_mode): return fd, st
    os.close(fd)
    raise IsADirectoryError(errno.EISDIR, "that is a folder") if stat.S_ISDIR(st.st_mode) else OSError(errno.EINVAL, "that is not an ordinary file")


async def send(fd: int, writer, limit: int) -> int:
    done = 0
    try:
        while done < limit and (data := os.read(fd, min(PIECE, limit - done))):
            writer.write(frame(b"D", data)); done += len(data); await writer.drain()
    finally: os.close(fd)
    return done


async def read(ask: dict, reader, writer) -> None:
    fd, _ = opened(ask["path"])
    await send(fd, writer, ask["limit"])
    writer.write(frame(b"J", {}))


async def write(ask: dict, reader, writer) -> None:
    """The new text goes next to the old one and takes its place when it is complete, so a full disk costs nothing."""
    path = os.path.realpath(ask["path"])
    if ask["name"] and os.path.isdir(path): path = os.path.join(path, ask["name"])
    try: mode = os.stat(path).st_mode
    except FileNotFoundError: mode = stat.S_IFREG | 0o644
    if stat.S_ISDIR(mode): raise IsADirectoryError(errno.EISDIR, "that is a folder")
    if not stat.S_ISREG(mode): raise OSError(errno.EINVAL, "that is not an ordinary file")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    draft = path if ask["append"] else os.path.join(os.path.dirname(path), f".{os.getpid()}-{time.monotonic_ns()}.part")
    fd = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_NONBLOCK | (os.O_APPEND if ask["append"] else os.O_EXCL), stat.S_IMODE(mode))
    writer.write(frame(b"J", {}))                               # go ahead
    try:
        trouble = None
        while (got := await hear(reader))[0] == b"D":           # heard to the end even when the disk is full, or the ship would not get to hear why
            data = memoryview(got[1])
            try:
                while data and not trouble: data = data[os.write(fd, data):]
            except OSError as e: trouble = e
        if trouble: raise trouble
        if draft != path: os.replace(draft, path)
    except BaseException:
        if draft != path: os.unlink(draft)
        raise
    finally: os.close(fd)
    writer.write(frame(b"J", {}))


def about(name: str, st: os.stat_result) -> list:
    kind = "dir" if stat.S_ISDIR(st.st_mode) else "link" if stat.S_ISLNK(st.st_mode) else "file"
    return [name, kind, 0 if kind == "dir" else st.st_size, st.st_mtime]


async def ls(ask: dict, reader, writer) -> None:
    """One folder, folders first. Pipes and names that are not text are left out."""
    out, path = [], ask["path"]
    if not stat.S_ISDIR(os.stat(path).st_mode): out.append(about(os.path.basename(path), os.stat(path)))
    else:
        with os.scandir(path) as inside:
            for e in inside:
                if len(out) >= ask["limit"]: break
                try: e.name.encode(); st = e.stat(follow_symlinks=False)
                except (OSError, UnicodeEncodeError): continue
                if stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode): out.append(about(e.name, st))
    out.sort(key=lambda e: (e[1] != "dir", e[0].lower()))
    for i in range(0, len(out), 500): writer.write(frame(b"L", out[i:i + 500])); await writer.drain()
    writer.write(frame(b"J", {}))


async def pack(ask: dict, reader, writer) -> None:
    """A file, or a folder and what is in it, sent to the ship. Hidden things, pipes, odd names and links to folders stay, and are named at the end; a link to a file is sent as that file."""
    top, left, stayed = ask["path"].rstrip("/") or "/", ask["limit"], []
    files = [(os.path.basename(top), top)] if not os.path.isdir(top) else []
    if not files and not ask.get("whole", True) and f"{os.path.realpath(HOME)}/".startswith(os.path.realpath(top).rstrip("/") + "/"):
        raise OSError(errno.EPERM, "that is your whole home, with your diary in it. Put what belongs together into a folder of its own, and take that")
    if not files:
        for folder, inside, names in os.walk(top):
            goes = {n for n in (*inside, *names) if carries(n) and not n.startswith(".")} - {d for d in inside if d in ask.get("skip", ()) or os.path.islink(os.path.join(folder, d))}
            stayed += [os.path.relpath(os.path.join(folder, n), top) + "/" * (n in inside) for n in sorted((*inside, *names)) if n not in goes]; inside[:] = sorted(d for d in inside if d in goes)
            files += [(os.path.relpath(os.path.join(folder, n), top), os.path.join(folder, n)) for n in sorted(names) if n in goes]
            if len(files) > ask["most"]: raise OSError(errno.EFBIG, f"there are more than {ask['most']} files in it")
    for name, path in files:
        try: fd, st = opened(path)
        except OSError:
            if path == top: raise
            stayed.append(name); continue
        if st.st_size > left: os.close(fd); raise OSError(errno.EFBIG, f"it is larger than {ask['limit'] >> 20} MB")
        writer.write(frame(b"F", name.encode()))
        left -= await send(fd, writer, left)
    writer.write(frame(b"J", {"stayed": stayed[:100]}))


# ---- her screen ----
class Screen:
    """An X server that draws into memory. On from the start, because it costs next to nothing and any program may want a window."""
    ended: asyncio.Future | None = None
    chrome: tuple[int, asyncio.Future] | None = None

    async def on(self) -> bool:
        if not (server := os.environ.get("ARK_XSERVER")): return False
        if self.ended and not self.ended.done(): return await self._ready
        for stale in ("/tmp/.X1-lock", "/tmp/.X11-unix/X1"):
            if os.path.lexists(stale): os.unlink(stale)
        os.makedirs("/tmp/.X11-unix", 0o1777, exist_ok=True)
        ready, ready_there = os.pipe(); null = os.open("/dev/null", os.O_WRONLY)      # below: a pixel more than SCREEN, because Chrome never quite fills a screen
        _, self.ended = spawn([server, ":1", "-screen", "0", "1281x801x24", "-nolisten", "tcp", "-noreset", "-nocursor", "-displayfd", "3"], null, fds={3: ready_there}, tame=False)
        os.close(ready_there); os.close(null)
        self._ready = asyncio.ensure_future(self._wait(ready))
        if await self._ready: self._kept = asyncio.ensure_future(self._keep(self.ended))
        return await self._ready

    async def _keep(self, server: asyncio.Future) -> None:
        """Beside the screen runs `press keep`, for games that want all of it. When she ends it, as `pkill python3` does, it comes back."""
        while not server.done():
            null = os.open("/dev/null", os.O_WRONLY); _, gone = spawn(["/run/bin/press", "keep"], null, tame=False); os.close(null)
            await gone; await asyncio.sleep(1)

    async def _wait(self, fd: int) -> bool:
        """It says its number and then ends the line, in two breaths. Whoever hangs up after the first makes it give up."""
        loop = asyncio.get_running_loop(); ready = loop.create_future(); os.set_blocking(fd, False)

        def hear() -> None:
            try: said = os.read(fd, 16)
            except BlockingIOError: return
            if not ready.done() and (not said or said.endswith(b"\n")): ready.set_result(bool(said))
        loop.add_reader(fd, hear)
        try: return await asyncio.wait_for(ready, 6)
        except asyncio.TimeoutError: return False
        finally: loop.remove_reader(fd); os.close(fd)


screen_ = Screen()


async def screen(ask: dict, reader, writer) -> None:
    """A picture of the whole display."""
    if not await screen_.on(): raise OSError(errno.ENODEV, "this computer has no display")
    out, out_there = os.pipe()
    picture = Printed(first=LONGEST * 8, last=0)
    pid, ended = spawn(["/bin/bash", "-c", f"exec ffmpeg -v error -f x11grab -draw_mouse 0 -video_size {SCREEN} -i :1 -frames:v 1 -q:v 4 -f mjpeg pipe:1 2>/dev/null"], out_there)
    os.close(out_there)
    over = follow(out, picture)
    await asyncio.wait({over}, timeout=8)
    await finish(pid, ended, .2)
    if ended.result() or not picture.total: raise OSError(errno.EIO, "the picture could not be taken")
    data = picture.whole()
    for i in range(0, len(data), PIECE): writer.write(frame(b"D", data[i:i + PIECE]))
    writer.write(frame(b"J", {}))


async def browser(ask: dict, reader, writer) -> None:
    """Start Chrome and give it this very line as its remote control (fds 3 and 4). From then on the ship talks to Chrome itself."""
    if screen_.chrome: await finish(*screen_.chrome, 1.0)
    display = await screen_.on()
    for f in ("SingletonLock", "SingletonSocket", "SingletonCookie"):                   # left behind when a box is switched off hard
        try: os.unlink(os.path.join(ask["profile"], f))
        except OSError: pass
    try: os.unlink("/tmp/browser.log")                                                  # a pipe or a link planted here would make the open below block for ever or lead astray
    except OSError: pass
    log = os.open("/tmp/browser.log", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)      # if she races a pipe back in, this fails cleanly instead of hanging
    writer.transport.pause_reading()                                                    # what comes next is for Chrome
    writer.write(frame(b"J", {"display": display})); await writer.drain()
    fd = writer.get_extra_info("socket").fileno()
    os.set_blocking(fd, True)                                                           # Chrome gives up on a line that says "try again"
    screen_.chrome = spawn([*ask["argv"], *([] if display else ["--headless=new"])], log, fds={3: fd, 4: fd}, tame=False)
    os.close(log)


async def play(ask: dict, reader, writer) -> None:
    """A program that somebody watches. As with the browser, this line is handed on: `player.py` starts the program, and the ship talks to that one from here on."""
    await screen_.on(); writer.transport.pause_reading(); writer.write(frame(b"J", {})); await writer.drain()
    fd, null = writer.get_extra_info("socket").fileno(), os.open("/dev/null", os.O_WRONLY); os.set_blocking(fd, True)
    spawn(["/usr/bin/python3", "-I", "/run/bin/player"], null, fds={3: fd}); os.close(null)


ANSWERS = {"run": run, "read": read, "write": write, "ls": ls, "pack": pack, "screen": screen, "browser": browser, "play": play}


async def serve(line: socket.socket) -> None:
    """One request, start to end."""
    reader, writer = await asyncio.open_unix_connection(sock=line, limit=LONGEST)
    try:
        ask = json.loads((await hear(reader))[1])
        await ANSWERS[ask["do"]](ask, reader, writer)
        if not writer.is_closing(): await writer.drain()
    except EOFError: pass
    except OSError as e:
        if not writer.is_closing(): writer.write(frame(b"E", {"errno": e.errno or errno.EIO, "text": e.strerror or str(e)}))
    finally: writer.close()


async def to_web(reader, writer) -> None:
    """Her programs know a proxy at 127.0.0.1:3128. The real door is a socket that the ship put in the box, or did not."""
    try: other = await asyncio.open_unix_connection("/run/ark/web.sock")
    except OSError:
        writer.write(b"HTTP/1.1 503 No network\r\nContent-Type: text/plain\r\nConnection: close\r\n\r\nThis computer has no network cable.\n"); writer.close()
        return
    await tie((reader, writer), other)


async def main() -> None:
    libc.prctl(DUMPABLE, 0, 0, 0, 0)                            # her programs run as the same user; they may not look into this one
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))            # her crashes stay hers
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 30, 4 << 30))
    resource.setrlimit(resource.RLIMIT_NOFILE, (min(_files[1], 16384), _files[1]))
    loop, off, busy = asyncio.get_running_loop(), asyncio.Event(), set()
    ship = socket.socket(fileno=0); ship.setblocking(False)

    def start(job) -> None: t = loop.create_task(job); busy.add(t); t.add_done_callback(busy.discard)

    def knock() -> None:
        try: word, fds, _, _ = socket.recv_fds(ship, 16, 4)
        except BlockingIOError: return
        except OSError: word, fds = b"", []
        if not word: loop.remove_reader(0); off.set()
        for fd in fds: os.set_inheritable(fd, False); start(serve(socket.socket(fileno=fd)))
    loop.add_signal_handler(signal.SIGCHLD, reap)
    loop.add_reader(0, knock)
    await asyncio.start_server(to_web, "127.0.0.1", 3128, limit=PIECE)
    ship.send(b"up")
    start(screen_.on())
    await off.wait()
    try: os.kill(-1, signal.SIGTERM)                            # everybody else in the box
    except ProcessLookupError: os._exit(0)
    for _ in range(60):
        try: os.waitpid(-1, os.WNOHANG)
        except ChildProcessError: break
        await asyncio.sleep(.01)
    os._exit(0)                                                 # whoever is left goes with the first process


if __name__ == "__main__":
    if os.getpid() != 1: raise SystemExit("boxd.py only runs as the first process of a box: when it ends, it ends everything it can see.")
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    asyncio.run(main())
