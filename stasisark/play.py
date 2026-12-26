"""A program of theirs, run for the captain in the window of the ship.

It gets a computer that has nothing on it: no home of anybody, nothing of the captain's, no shared folder and
no internet. Its disk is made of memory. When the captain has seen enough it is switched off, and all of it is
gone. One program runs at a time. `player.py` sits in there and tells what it shows.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import shlex
import time
from collections import deque
from pathlib import Path
from typing import Any, Iterable

from .box import Computer, has
from .boxd import frame, hear
from .browser import ComputerError, chrome
from .player import KEPT

log = logging.getLogger("ark.play")
MOST = 96 << 20                         # bytes that are carried in
ALONE = 30                              # seconds without a word from the page, and it is over
COLOUR = re.compile(r"#[0-9a-f]{6}")
# How a file is run, by its ending: the program that is needed, and the line for it. A compiler puts what it makes into /tmp.
MADE = "-o /tmp/made && /tmp/made{more}"
WAYS = {**dict.fromkeys((".py",), ("python3", "python3 {file}{more}")), **dict.fromkeys((".js", ".mjs", ".cjs", ".ts", ".mts"), ("node", "node {file}{more}")), **dict.fromkeys((".sh", ".bash"), ("bash", "bash {file}{more}")),
        ".lua": ("lua", "lua {file}{more}"), ".love": ("love", "love {file}{more}"), ".pl": ("perl", "perl {file}{more}"), ".rb": ("ruby", "ruby {file}{more}"), ".awk": ("awk", "awk -f {file}{more}"), ".jl": ("julia", "julia {file}{more}"),
        **dict.fromkeys((".f90", ".f95", ".f03", ".f08", ".f"), ("gfortran", "gfortran -O2 -J/tmp {file} " + MADE)), ".c": ("gcc", "gcc -O2 -w {file} -lm " + MADE), **dict.fromkeys((".cpp", ".cc", ".cxx"), ("g++", "g++ -O2 -w {file} " + MADE)),
        ".rs": ("rustc", "rustc -O -A warnings {file} " + MADE), ".go": ("go", "go run {file}{more}"), ".java": ("java", "java {file}{more}")}
# A whole project is known by one of these, and runs in the folder it lies in. Godot takes its pictures and sounds in first: what it made of them stays behind when a project is carried.
WHOLE = {"project.godot": ("godot", "(godot --headless --import >/tmp/import.log 2>&1; godot --path . --rendering-method gl_compatibility --rendering-driver opengl3 --audio-driver Dummy{more})"),
         "package.json": ("node", "npm start --silent{rest}"), "Cargo.toml": ("cargo", "CARGO_TARGET_DIR=/tmp/made cargo run --offline --quiet{rest}"), "go.mod": ("go", "go run .{more}")}
READY = {"", ".x86_64", ".elf", ".bin"}          # endings of a program that is made already
# What somebody writes behind the three ticks of a piece of code.
CALLED = {"python": ".py", "python3": ".py", "py": ".py", "javascript": ".js", "js": ".js", "node": ".js", "typescript": ".ts", "ts": ".ts", "bash": ".sh", "sh": ".sh", "shell": ".sh", "lua": ".lua", "perl": ".pl", "ruby": ".rb", "awk": ".awk", "julia": ".jl",
          "fortran": ".f90", "f90": ".f90", "c": ".c", "cpp": ".cpp", "c++": ".cpp", "rust": ".rs", "go": ".go", "java": ".java"}


def _head(f: Path | bytes, n: int = 60_000) -> bytes:
    if isinstance(f, bytes): return f[:n]
    try:
        with open(f, "rb") as b: return b.read(n)
    except OSError: return b""


def runs(files: dict[str, Path], first: str | None = None) -> list[str]:
    """Which of these can be run, `first` before the others."""
    can = [n for n, f in files.items() if "node_modules/" not in n and (Path(n).suffix.lower() in WAYS or Path(n).name in WHOLE or ready(n, f))]
    return sorted(can, key=lambda n: (n != first, n.count("/"), n))[:40]


def ready(name: str, f: Path | bytes) -> bool:
    """A script that says itself what runs it, or a program that somebody has made already."""
    return Path(name).suffix.lower() in READY and _head(f, 4).startswith((b"#!", b"\x7fELF"))


def way(name: str, f: Path | bytes, words: str = "") -> str:
    """The line that runs it. Raises ComputerError with a sentence if this machine cannot."""
    try: more = "".join(f" {shlex.quote(w)}" for w in shlex.split(words))
    except ValueError: raise ComputerError("There is a quotation mark without its other half.") from None
    end, file, folder = Path(name).suffix.lower(), shlex.quote(f"./{name}"), str(Path(name).parent)
    if whole := WHOLE.get(Path(name).name):
        needs, line = whole; start = b'"start"' in _head(f)
        if needs == "node" and not start: line = "node .{more}"
        line = f"cd {shlex.quote(f'./{folder}')} && " * (folder != ".") + line.format(more=more, rest=f" --{more}" if more else "")
        if not has(needs): raise ComputerError(f"That needs {needs}, and it is not installed on your computer.")
        return line
    if end not in WAYS: return f"chmod u+x {file} && {file}{more}"
    needs, line = WAYS[end]
    if end == ".lua" and Path(name).name in ("main.lua", "conf.lua") and re.search(rb"\blove\.\w", _head(f)): needs, line, file = "love", "love {file}{more}", shlex.quote(folder)
    if not has(needs): raise ComputerError(f"That needs {needs}, and it is not installed on your computer.")
    return line.format(file=file, more=more)


def _runs(row: Any, wide: int) -> list[list]:
    """A line as the page may have it. It comes out of the box, so nothing about it is taken for granted."""
    out = []
    for piece in row[:wide]:
        text, ink, ground, how = piece
        out.append([str(text)[:wide * 4], *(c if isinstance(c, str) and COLOUR.fullmatch(c) else "" for c in (ink, ground)), int(how) & 31])
    return out


class Playing:
    """One program, from the button until it is put away."""
    def __init__(self, id: int, command: str, wide: int, tall: int):
        self.id, self.command, self.wide, self.tall = id, command, wide, tall
        self.rows: list[list] = [[] for _ in range(tall)]; self.past: deque = deque(maxlen=KEPT)
        self.at, self.over, self.size, self.off, self.n, self.heard = [0, 0, False], None, None, False, 0, time.monotonic()
        self.computer: Computer | None = None; self.writer: asyncio.StreamWriter | None = None; self.task: asyncio.Task | None = None
        self.picture, self.eyes = b"", set()

    def view(self) -> dict: return {"id": self.id, "n": self.n, "command": self.command, "wide": self.wide, "tall": self.tall, "rows": dict(enumerate(self.rows)), "past": list(self.past), "at": self.at, "over": self.over, "size": self.size, "off": self.off, "whole": True}


class Play:
    def __init__(self, ark): self.ark, self.now, self._count, self._lock = ark, None, 0, asyncio.Lock()

    def _computer(self) -> Computer: return Computer("stage", None, shared=None, run=self.ark.paths.run, egress=None, person="The stage")

    async def start(self, files: dict[str, Path | bytes], name: str, words: str = "", wide: int = 100, tall: int = 30) -> dict:
        if name not in files: raise ComputerError("That file is not there any more.")
        line, size = way(name, files[name], words), 0; wide, tall = max(40, min(200, wide)), max(12, min(70, tall))
        async with self._lock:
            await self._end(self.now); self._count += 1
            p = Playing(self._count, line, wide, tall); p.computer = self._computer()
            try:
                await p.computer.up()
                for n in sorted(files, key=lambda n: n != name):                # what else there is comes after it, as far as there is room
                    f = files[n]; size += len(f) if isinstance(f, bytes) else f.stat().st_size
                    if size > MOST and n != name: continue
                    if isinstance(f, bytes): await p.computer.write(n, f)
                    else: await p.computer.bring_in(f, n)
                reader, p.writer = await p.computer.call(do="play")
                async with asyncio.timeout(10): await p.computer._next(reader)
                p.writer.write(frame(b"J", {"command": line, "wide": wide, "tall": tall, "browser": chrome()}))
            except (EOFError, ConnectionError, TimeoutError): await p.computer.down(); raise ComputerError("The computer for it did not start. Try again in a moment.") from None
            except BaseException: await p.computer.down(); raise
            self.now = p; p.task = asyncio.create_task(self._follow(p, reader), name=f"play:{p.id}")
        return p.view()

    async def _follow(self, p: Playing, reader: asyncio.StreamReader) -> None:
        """What the program shows, until it is over."""
        try:
            while True:
                kind, data = await hear(reader)
                if kind == b"P" and data[:2] == b"\xff\xd8":
                    p.picture = data
                    for wake in p.eyes: wake.set()
                elif kind == b"W":
                    s = json.loads(data)["size"]; p.size = [max(1, min(4096, int(v))) for v in s[:2]] if s else None; self._tell(p, size=p.size or [])
                elif kind == b"T":
                    d = json.loads(data); rows = {int(y): _runs(r, p.wide) for y, r in list(d["rows"].items())[:p.tall]}; past = [_runs(r, p.wide) for r in d["past"][-KEPT:]]
                    for y, r in rows.items(): p.rows[y] = r
                    p.past.extend(past); x, y, seen = d["at"]; p.at = [int(x), int(y), bool(seen)]
                    if d["over"] is not None: p.over = int(d["over"])
                    self._tell(p, rows=rows, past=past, at=p.at, over=p.over)
                await asyncio.sleep(.02)                                        # however much it has to say, the ship has other things to do
        except (EOFError, OSError): pass
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, RecursionError) as e: log.warning("a program told us something odd: %r", e)
        finally:
            p.off, p.size = True, None; p.writer.close()
            for wake in p.eyes: wake.set()
            self._tell(p, off=True, over=p.over, size=[])
        await p.computer.down()

    def _tell(self, p: Playing, **what) -> None: p.n += 1; self.ark.bus.emit("play", "captain", None, live=True, id=p.id, n=p.n, **what)

    def _of(self, id: int) -> Playing | None: return self.now if self.now and self.now.id == id else None

    def hands(self, id: int, do: Iterable[list] = (), n: int | None = None) -> dict | None:
        """The captain is still there, and perhaps has pressed something. All there is to see comes back if the page knows less than that."""
        if not (p := self._of(id)): return None
        p.heard = time.monotonic(); do = [k for k in do if isinstance(k, list) and k and isinstance(k[0], str)][:500]
        if do and not p.off: p.writer.write(frame(b"J", {"do": do}))
        return p.view() if n is not None and n != p.n else {"n": p.n}

    async def stop(self, id: int | None = None) -> None:
        async with self._lock:
            if self.now and id in (None, self.now.id): await self._end(self.now); self.now = None

    async def _end(self, p: Playing | None) -> None:
        if not p: return
        if p.writer: p.writer.close()
        await p.computer.down()
        if p.task: await asyncio.wait({p.task}, timeout=5)

    def beat(self) -> None:
        """A page that was closed says nothing any more, and then the program goes as well."""
        if self.now and time.monotonic() - self.now.heard > ALONE: self.ark.spawn(self.stop(self.now.id), "play")
