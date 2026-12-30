"""Stasis: how everything lay at some moment, and the way back.

The ship keeps a moment when it starts, every hour in which something has changed, before anything is put
back, and whenever the captain asks for one. On a disk that can do it (btrfs, xfs) a copy shares its data with
what was copied and costs next to nothing. A part that has not changed is not copied again.

A moment has parts: each girl's files, what they share, the ship's memory with everything it keeps, and the
ship's own program. Each can go back alone. Nothing is ever lost on the way back: what lies there now is kept
as a moment first.

What was promised to the girls holds in here too. The copy of the ship's memory is made as if everybody had
gone to bed: no conversation of the day, nothing that was said behind a shut door. A slip without a name is
left out until the next day, or two copies side by side would show when it came. What somebody deletes is gone
from here after two weeks, and at once if she says so.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import stat
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator

from . import memory, safe
from .paths import PACKAGE, Paths
from .store import BEHIND, HUSHED

log = logging.getLogger("ark.stasis")
HOUR, DAY = 3600, 86400
STAYS = 14 * DAY                        # then a moment goes, unless the captain kept it by hand
PROGRAMS = 12                           # so many earlier programs, however old
ROOM = 10 << 30                         # with less free space than this on the disk nothing is kept by itself
MANY, BIG = 30_000, 64 << 20            # more files than this in one part, or a disk that cannot share: then what can be fetched again stays out, and there big files as well
DEEPEST = 100
FICLONE, THAW = 0x40049409, 0x4008941A          # what btrfs calls: share the data of this file; how this snapshot may be used
FULL = (errno.ENOSPC, errno.EDQUOT)
SHORT = (*FULL, errno.EMFILE, errno.ENFILE, errno.ENOMEM)          # there is no more of something just now. That says nothing about the file, and a copy without it would pass for a whole one
CACHES = frozenset({".cache", "__pycache__", ".pytest_cache", ".bash_history", ".python_history", ".node_repl_history", ".sqlite_history", ".lesshst"})          # and what programs write down by themselves about what she typed: a day at her desk is thrown away
REGROWS = CACHES | {"node_modules", ".venv", "venv", ".npm", ".cargo", ".rustup", ".gradle", ".m2"}
NOT_THE_PROGRAM = CACHES | {".venv", ".git", "rehearsal", "node_modules"}
KEPT_FILES, BIG_ONES = ("works", "photos", "enclosed", "cache/works"), ("harbour", "nursery")          # what the ship's memory points to. The pictures of the works as well: at an earlier day a number can be an earlier state of the same thing, and only a visit makes a new picture of it. The big ones hold the history of whole projects and what lies in the cradles, so only where a copy costs nothing; `open` in the first is laid out again by the ship, and in the second nothing is ever written over

OF_TODAY = "who is null and ts >= cast(strftime('%s', 'now', 'localtime', 'start of day', 'utc') as integer)"          # slips without a name that are in no copy yet
ALONG = {"slips": OF_TODAY, "state": "key in ('beat','gaps','settings','works:last','lifeboat:out','lifeboat:earlier','lifeboat:ready')", "usage": "1"}          # what the way back does not undo: those slips, when the ship was off, what everything has cost, what the captain has set, the daily limit first of all, which numbers in the gallery are taken, and how the Life Boat stands out in the world


class NoWay(ValueError): """It cannot be done, with a sentence for whoever asked."""


def _book_to(a: Path, b: Path) -> None:
    for end in ("-wal", "-shm", ""):
        with contextlib.suppress(FileNotFoundError): os.replace(f"{a}{end}", f"{b}{end}")


def real(folder: Path) -> Path: return folder.resolve() if folder.is_symlink() else folder          # the captain may have moved it to another disk, and nothing can be moved from one to the other in a single step


def unlock(folder: Path) -> None:
    """After `chmod 000 ~` nobody gets in any more, she no more than the ship, and nothing in there could be kept or brought back."""
    with contextlib.suppress(OSError):
        if (mode := stat.S_IMODE(folder.stat().st_mode)) & 0o700 != 0o700: folder.chmod(mode | 0o700)


def no_room(e: Exception) -> bool: return getattr(e, "errno", None) in FULL or "disk is full" in str(e) or getattr(e, "sqlite_errorcode", 0) == sqlite3.SQLITE_IOERR_SHMSIZE          # the last is all that sqlite says when its -shm finds no place beside the book


def because(e: Exception) -> str:
    """What went wrong, for a sentence. Nothing in it says what a file of hers is called."""
    if no_room(e): return "the disk is full"
    return f"the ship's memory cannot be read ({e})" if isinstance(e, sqlite3.Error) else (getattr(e, "strerror", "") or type(e).__name__).lower()


@dataclass(slots=True)
class Moment:
    name: str                           # 2026-12-24_11-13
    ts: float
    why: str = ""
    by: str = "ship"                    # who wanted it: the ship by itself, or the captain, whose moments stay
    parts: dict[str, str] = field(default_factory=dict)          # part → the moment under whose name it lies. An earlier one if nothing had changed
    marks: dict[str, str] = field(default_factory=dict)          # part → what it looked like, to see whether anything has changed


def when(ts: float) -> str: return time.strftime("%Y-%m-%d_%H-%M", time.localtime(ts))


# ---- copying without ever following a link ----------------------------------------------------
def _clone(a: int, b: int, size: int, share: bool) -> None:
    if share:
        with contextlib.suppress(OSError): fcntl.ioctl(b, FICLONE, a); return
    while size > 0 and (n := os.sendfile(b, a, None, min(size, 1 << 27))): size -= n


class _Walk:
    """Goes through a folder that somebody else may be changing at the same time, one step at a time and by open folders only."""

    def __init__(self, skip: frozenset[str], big: int = 0, top: frozenset[str] = frozenset(), tags: bool = False):
        self.skip, self.big, self.top, self.tags, self.left, self.files, self.bytes = skip, big, top, tags, 0, 0, 0

    def inside(self, folder: int, top: bool) -> list[tuple[str, os.stat_result]]:
        out = []
        with os.scandir(folder) as names:
            for e in names:
                if e.name == "CACHEDIR.TAG" and not top and self.tags: return []            # the folder says of itself that it is nothing but a cache. That is believed when a copy is made of a home or the program, and never on the way back
                if e.name in self.skip or top and e.name in self.top: continue
                try: s = e.stat(follow_symlinks=False)
                except OSError as x:
                    if x.errno in SHORT: raise
                    continue                                                                # gone while we were looking
                if stat.S_ISREG(s.st_mode) and self.big and s.st_size > self.big: self.left += 1
                elif stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode) or stat.S_ISLNK(s.st_mode): out.append((e.name, s))
        return sorted(out)

    def mark(self, root: Path) -> str:
        """What is in there, as one short word. It changes when anything does, and no file is opened for it."""
        h = hashlib.blake2b(digest_size=16)
        def go(folder: int, at: str, deep: int) -> None:
            for name, s in self.inside(folder, not at):
                h.update(f"{at}/{name}\0{s.st_mode}\0{0 if stat.S_ISDIR(s.st_mode) else s.st_size}\0{0 if stat.S_ISDIR(s.st_mode) else s.st_ctime_ns}\n".encode("utf-8", "surrogateescape"))
                if stat.S_ISREG(s.st_mode): self.files += 1; self.bytes += s.st_size
                elif stat.S_ISDIR(s.st_mode) and deep < DEEPEST:
                    with contextlib.suppress(OSError), _open(name, folder) as f: go(f, f"{at}/{name}", deep + 1)
        with _open(root) as f: go(f, "", 0)
        return h.hexdigest()

    def copy(self, root: Path, to: Path, share: bool) -> None:
        """Everything in `root` into the folder `to`. What stands there already under the same name stays."""
        to.mkdir(parents=True, exist_ok=True)
        with _open(root) as a, _open(to) as b: self._into(a, b, True, share, 0)

    def _into(self, a: int, b: int, top: bool, share: bool, deep: int) -> None:
        for name, s in self.inside(a, top):
            try:
                if stat.S_ISDIR(s.st_mode):
                    if deep >= DEEPEST: self.left += 1; continue
                    with _open(name, a) as c:
                        if self.tags and _there(c, "CACHEDIR.TAG"): continue          # an empty folder in its place would look as if nothing had been in it
                        with contextlib.suppress(FileExistsError): os.mkdir(name, 0o700, dir_fd=b)
                        with _open(name, b) as d: self._into(c, d, False, share, deep + 1); os.fchmod(d, s.st_mode & 0o777 | 0o700); os.utime(d, ns=(s.st_atime_ns, s.st_mtime_ns))
                else: one(a, name, b, name, share); self.files += 1
            except FileNotFoundError: continue
            except OSError as e:
                if e.errno in SHORT: raise OSError(e.errno, os.strerror(e.errno)) from None          # this ends up in the log, and what her files are called does not
                self.left += 1


def one(a: int, name: str, b: int, as_: str, share: bool) -> None:
    """One file or link out of an open folder into another."""
    if stat.S_ISLNK(os.stat(name, dir_fd=a, follow_symlinks=False).st_mode): os.symlink(os.readlink(name, dir_fd=a), as_, dir_fd=b); return
    src = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY | os.O_CLOEXEC, dir_fd=a)
    try:
        if not stat.S_ISREG((s := os.fstat(src)).st_mode): return
        dst = os.open(as_, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=b)
        try: _clone(src, dst, s.st_size, share); os.fchmod(dst, s.st_mode & 0o777); os.utime(dst, ns=(s.st_atime_ns, s.st_mtime_ns))
        except OSError: os.unlink(as_, dir_fd=b); raise          # half a file would pass for the whole one
        finally: os.close(dst)
    finally: os.close(src)


@contextlib.contextmanager
def _open(path: Path | str, at: int | None = None) -> Iterator[int]:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | (os.O_NOFOLLOW if at is not None else 0), dir_fd=at)
    try: yield fd
    finally: os.close(fd)


def settle(folder: Path) -> None:
    """Comes back when the disk under this folder has written down everything it was given, and says so if it could not."""
    with _open(folder) as fd:
        if ctypes.CDLL(None, use_errno=True).syncfs(fd): e = ctypes.get_errno(); raise OSError(e, os.strerror(e))


def _names(folder: int) -> list[str]:
    """What lies in an open folder now. It is opened once more for that, because btrfs goes on showing what was there when it was opened."""
    with _open(".", folder) as f: return os.listdir(f)


def sweep(path: Path) -> None:
    """Takes away one of our own copies, by open folders only: a program of hers may still be at work in there, and no link that turns up must lead out of it."""
    if path.is_symlink() or not path.is_dir(): path.unlink(missing_ok=True); return
    with contextlib.suppress(OSError), _mine(path) as (top, _):
        had = None
        for _ in range(2000):
            if not (now := set(_names(top))) or now == had: break
            had = now; _empty(top, top, 0)
    with contextlib.suppress(OSError): path.rmdir()


def _empty(folder: int, top: int, deep: int) -> None:
    for n in _names(folder):
        with contextlib.suppress(OSError):
            if not stat.S_ISDIR(os.stat(n, dir_fd=folder, follow_symlinks=False).st_mode): os.unlink(n, dir_fd=folder)
            elif deep >= DEEPEST: _move(folder, n, top, f".{os.urandom(12).hex()}")          # it has its turn from the top: there is no end to how deep folders can lie in each other
            else:
                with _mine(n, folder) as (f, _): _empty(f, top, deep + 1)
                os.rmdir(n, dir_fd=folder)


@contextlib.contextmanager
def _mine(name: Path | str, at: int | None = None) -> Iterator[tuple[int, int]]:
    """An open folder in which things may be changed from now on, and how it was before. Go makes its folders read-only, on btrfs there are snapshots that are, and anybody can lock one altogether; but all of it is ours."""
    way = os.open(name, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=at); here = f"/proc/self/fd/{way}"          # the folder itself from now on, whatever comes to lie under its name
    try:
        mode = stat.S_IMODE(os.fstat(way).st_mode)
        try: os.chmod(here, mode | 0o700)
        except OSError as e:
            if e.errno != errno.EROFS: raise
            with _open(here) as f: fcntl.ioctl(f, THAW, bytes(8)); os.fchmod(f, mode | 0o700)
        with _open(here) as f: yield f, mode
    finally: os.close(way)


def _move(a: int, name: str, b: int, as_: str) -> None:
    """Out of one open folder into another. A folder that nobody may write to cannot be moved, so for that moment it can be written to."""
    try: os.rename(name, as_, src_dir_fd=a, dst_dir_fd=b)
    except OSError as e:
        if e.errno not in (errno.EACCES, errno.EPERM, errno.EROFS): raise
        with _mine(name, a) as (f, mode):
            try: os.rename(name, as_, src_dir_fd=a, dst_dir_fd=b)
            finally: os.fchmod(f, mode)


# ---- the chamber ----------------------------------------------------------------------------
class Stasis:
    def __init__(self, paths: Paths, program: Path | None = None):
        self.paths, self.program, self.folder = paths, program or PACKAGE.parent, paths.data / "stasis"
        self._mine = threading.Lock(); self._shares: bool | None = None
        self.damaged: Path | None = None          # where the ship's memory was put on the last way back, if it could not be read any more

    # ---- what there is ----
    def girls(self) -> list[str]:
        crew = self.paths.data / "crew"
        return sorted(p.name for p in crew.iterdir() if (p / "home").is_dir()) if crew.is_dir() else []

    def parts(self) -> list[str]: return ["ship", "program", "shared", *(f"home/{w}" for w in self.girls())]

    def moments(self) -> list[Moment]:
        """The latest first."""
        return self._read()[0]

    def _read(self) -> tuple[list[Moment], list[str]]:
        """The moments, the latest first, and the names of those that cannot be read."""
        out, odd = [], []
        for p in (self.folder / "moments").glob("*.json"):
            try:
                d = json.loads(p.read_text()); m = Moment(**{k: d[k] for k in Moment.__slots__ if k in d})
                if m.name != p.stem or not 0 < m.ts < 1e11 or not isinstance(m.marks, dict) or not all(isinstance(x, str) for x in (m.why, m.by)) or any("/" in at or at in ("", ".", "..") for at in m.parts.values()): raise ValueError
                out.append(m)
            except (OSError, ValueError, TypeError, AttributeError): log.warning("%s cannot be read", p.name); odd.append(p.stem)          # one of them alone must not bar the way to the others
        return sorted(out, key=lambda m: (m.ts, m.name), reverse=True), odd

    def moment(self, name: str) -> Moment:
        """By its name, or by enough of it."""
        found = [m for m in self.moments() if m.name == name] or [m for m in self.moments() if name and m.name.startswith(name)]
        if not found: raise NoWay(f"There is no moment called {name}.")
        return found[0]

    def where(self, m: Moment, part: str) -> Path:
        if part not in m.parts: raise NoWay(f"That is not in the moment {m.name}.")
        return self.folder / part / m.parts[part]

    @property
    def every(self) -> float:
        """How long until the next one. Where a copy costs what it weighs, once a day has to do."""
        return DAY if self._shares is False else HOUR

    @property
    def shares(self) -> bool:
        """Can a copy on this disk share its data with what was copied?"""
        if self._shares is None:
            self.folder.mkdir(parents=True, exist_ok=True); a, b = self.folder / f".{os.getpid()}.a", self.folder / f".{os.getpid()}.b"
            try:
                a.write_bytes(b"x" * 4096)
                with open(a, "rb") as x, open(b, "wb") as y: fcntl.ioctl(y, FICLONE, x.fileno())
                self._shares = True
            except OSError as e:
                if e.errno in FULL: return False          # nobody can tell just now, so it is asked again
                self._shares = False
            finally: a.unlink(missing_ok=True); b.unlink(missing_ok=True)
        return self._shares

    # ---- one at a time, whoever asks: the ship, `ark stasis`, or an update ----
    @contextlib.contextmanager
    def _alone(self) -> Iterator[None]:
        self.folder.mkdir(parents=True, exist_ok=True); self.folder.chmod(0o700)
        with self._mine, open(self.folder / "lock", "a") as f: fcntl.flock(f, fcntl.LOCK_EX); yield

    # ---- keeping ----
    def _sources(self, part: str) -> tuple[list[Path], frozenset[str]]:
        """The folders a part comes from, and what in their top does not belong to it."""
        if part == "shared": return [real(self.paths.shared)], frozenset({"library"})                                # the ship puts the library there by itself
        if part.startswith("home/"): return [real(self.paths.home(part[5:])), self.paths.data / "drawer" / part[5:]], frozenset()          # her diary lies in the drawer while somebody else types
        if part == "program": return [self.program], frozenset()
        raise NoWay(f"There is no such part: {part}.")

    def keep(self, why: str = "", by: str = "ship", parts: list[str] | None = None, into: Moment | None = None) -> Moment | None:
        """Now. None if nothing has changed since the last moment and nobody asked for this one. `into`: the rest of a moment that was begun."""
        with self._alone(): return self._keep(why, by, parts, into)

    def _keep(self, why: str, by: str, parts: list[str] | None, into: Moment | None) -> Moment | None:
        self._tidy(); now, earlier = time.time(), self.moments(); asked = bool(why) or by != "ship"
        if not asked and self.tight: return None
        m = into or Moment(self._name(now), now, why, by); fresh, bad = [], None
        for part in parts or self.parts():
            if part in m.parts: continue                                                    # the first half has it, from before the ship woke
            old = next((x for x in earlier if part in x.parts and self.where(x, part).is_dir()), None)
            try:
                mark, files = self._mark(part)
                if old and old.marks.get(part) == mark and not (part == "ship" and asked): m.parts[part], m.marks[part] = old.parts[part], mark; continue
                if old and files > MANY and not asked and any(x.name == old.parts[part] and now - x.ts < DAY for x in earlier): m.parts[part], m.marks[part] = old.parts[part], old.marks.get(part, ""); continue          # so many that once a day has to do
                self._copy(part, m.name); m.parts[part], m.marks[part] = m.name, mark; fresh.append(part)
            except FileNotFoundError: continue                                              # nothing there yet
            except (OSError, sqlite3.Error) as e:
                if asked or because(e) == "the disk is full": raise
                bad = e                                                                     # the others all the same
        if m.parts and (fresh or asked or into): self._write(m)
        else: m = None
        if bad: raise bad
        return m

    @property
    def tight(self) -> bool:
        """So little room that nothing is kept unless somebody asks for it."""
        return shutil.disk_usage(self.folder if self.folder.is_dir() else self.paths.data).free < ROOM

    def _tidy(self) -> None:
        """If the ship was cut off in the middle of something: half a copy goes, and what was just being laid back is put right."""
        for p in (*self.folder.glob("*/.*.part"), *self.folder.glob("home/*/.*.part"), self.paths.data / ".ark.db.coming"): sweep(p)
        theirs = [real(self.paths.shared), *(real(self.paths.home(w)) for w in self.girls())]
        for here in theirs: unlock(here)
        for here in (self.program, *theirs, *(real(self.paths.data / n) for n in (*KEPT_FILES, *BIG_ONES))): mend(here)

    def _name(self, now: float) -> str:
        name, n = when(now), 2
        while any(p.exists() for p in (self.folder / "moments" / f"{name}.json", *(self.folder / part / name for part in self.parts()))): name = f"{when(now)}-{n}"; n += 1          # another moment may still need a copy of that name
        return name

    def _write(self, m: Moment) -> None:
        (self.folder / "moments").mkdir(parents=True, exist_ok=True)
        safe.write_beneath(self.folder / "moments", f"{m.name}.json", json.dumps(asdict(m), indent=1, ensure_ascii=False).encode())

    def _walk(self, part: str, top: frozenset[str]) -> _Walk:
        skip = NOT_THE_PROGRAM if part == "program" else CACHES if self.shares else REGROWS
        return _Walk(skip, 0 if self.shares or part == "program" else BIG, top, part != "shared")          # in what they share, a word from one of them does not decide about the others' work

    def _mark(self, part: str) -> tuple[str, int]:
        """What it looks like, and how many files it has."""
        if part == "ship":                                                                  # nothing about the suggestion box: its number, hour by hour, would tell when a slip without a name came. So what the captain asks for, and what was before going back, is copied in any case
            if not self.paths.db.is_file(): raise FileNotFoundError
            def mark_of(t: str, made: str) -> str:
                if t == "albums": return "select coalesce(max(touched),0) from albums"
                if "history" in made: return f"select count(*)||' '||total(history) from {t}"
                if t in ("works", "projects") and "starred" in made: return f"select count(*)||' '||count(starred)||' '||total(starred) from {t}"
                return f"select count(*) from {t}"
            with self._book() as db: return "|".join(str(db.execute(q).fetchone()[0]) for q in ("select coalesce(max(id),0) from events", *(mark_of(t, made) for t, made in db.execute("select name, sql from sqlite_master where type='table' and name in ('letters','memories','diary','wants','made','works','projects','photos','albums','days') order by name").fetchall()))), 0          # which memories are history or which works/projects carry a Captain's star changes no count and is told to nobody. Before the first start after an update the column is not there yet
        folders, top = self._sources(part); w = self._walk(part, top)
        word = "".join(w.mark(f) for f in folders if f.is_dir())
        if w.files > MANY and w.skip is CACHES: w = _Walk(REGROWS, 0, top, w.tags); word = "".join(w.mark(f) for f in folders if f.is_dir())
        if not word: raise FileNotFoundError
        return word, w.files

    def _book(self):
        """The ship's memory, to read from, beside the ship that is writing in it. Never by its file: whoever closes that takes the ship's locks away with it."""
        return contextlib.closing(sqlite3.connect(f"{self.paths.db.resolve().as_uri()}?mode=rw", uri=True, timeout=30))

    def _copy(self, part: str, name: str) -> None:
        """Beside its place first, and there only when it is whole."""
        place = self.folder / part; place.mkdir(parents=True, exist_ok=True); draft = place / f".{name}.part"; sweep(draft)
        try:
            if part == "ship": self._memory(draft)
            else:
                folders, top = self._sources(part); w = self._walk(part, top); count = _Walk(w.skip, w.big, top, w.tags)
                for f in folders:
                    if f.is_dir(): count.mark(f)
                if count.files > MANY and w.skip is CACHES: w = _Walk(REGROWS, 0, top, w.tags)
                for f in folders:
                    if f.is_dir(): w.copy(f, draft, self.shares)
                if len(folders) > 1: _Walk(w.skip, w.big, frozenset(n for n in os.listdir(folders[0]) if not memory.HERS.fullmatch(n)), w.tags).copy(folders[0], draft, self.shares)          # it was in the drawer when we came by, and back in its place when we looked there
                if w.left: log.info("%s: %d files stayed out of the copy", part, w.left)
            if not self.shares: settle(place)          # ext4 writes down what a file is called half a minute before it writes down what is in it. If the power went in between, a whole home of empty files would pass for a copy
        except BaseException: sweep(draft); raise
        sweep(place / name); draft.rename(place / name)

    def _memory(self, to: Path) -> None:
        to.mkdir(parents=True); raw = to / "raw.db"
        with self._book() as db: db.execute("vacuum into ?", (str(raw),))
        rest(raw)
        with contextlib.closing(sqlite3.connect(raw)) as db: db.execute("vacuum into ?", (str(to / "ark.db"),))          # once more: beside the copy before it, a hole would tell when a slip without a name came, and how long it is
        raw.unlink()
        for n in KEPT_FILES + BIG_ONES * self.shares:
            if (self.paths.data / n).is_dir(): _Walk(frozenset(), 0, frozenset({"open"})).copy(self.paths.data / n, to / n, self.shares)
        if self.paths.config.is_dir(): _Walk(frozenset()).copy(self.paths.config, to / "settings", self.shares)
        toml = self.paths.config / "ark.toml"; keys = {Path(n).name for n in re.findall(r"""key_file\s*=\s*["'](.+?)["']""", toml.read_text(errors="replace"))} if toml.is_file() else ()
        for p in (to / "settings").rglob("*"):
            if not p.is_dir() and (".key" in p.name or p.name in keys): p.unlink()          # a key belongs in one place only, whatever it is called, and what an editor left beside it as well

    # ---- letting go ----
    def thin(self, now: float | None = None) -> None:
        """All of the last day, then one for each day, then none. What the captain kept by hand stays, and so does the last copy there is of a part, or there would be no way back when no new one could be made for a while."""
        with self._alone():
            now, days, stays, had, (there, odd) = now or time.time(), set(), [], set(), self._read()
            for m in there:
                day = {(time.strftime("%Y-%m-%d", time.localtime(m.ts)), p) for p in m.parts}; age = now - m.ts; last = {p: at for p, at in m.parts.items() if p not in had}; had.update(m.parts)
                if m.by == "captain" or age < DAY or age < STAYS and (m.why.startswith("before") or day - days): stays.append(m)          # one for each day of every part: a moment from before going back has only one of them
                elif last:
                    if len(last) < len(m.parts): m.parts = last; self._write(m)
                    stays.append(m)
                else: (self.folder / "moments" / f"{m.name}.json").unlink(missing_ok=True)
                days |= day
            programs = sorted((p.name for p in (self.folder / "program").glob("*")), reverse=True)[:PROGRAMS]
            used = {(part, name) for m in stays for part, name in m.parts.items()} | {("program", p) for p in programs}
            for part in ("ship", "program", "shared", *(f"home/{p.name}" for p in (self.folder / "home").glob("*"))):
                copies = sorted(p.name for p in (self.folder / part).glob("*")) if (self.folder / part).is_dir() else []
                used.update((part, max(c)) for o in odd if (c := [n for n in copies if n <= o]))          # a moment that cannot be read still needs its copy, its own or the last one before it: somebody may put it right
                for n in copies:
                    if (part, n) not in used: sweep(self.folder / part / n)

    def let_go(self, name: str) -> None:
        m = self.moment(name)
        with self._alone(): (self.folder / "moments" / f"{m.name}.json").unlink(missing_ok=True)
        self.thin()

    def forget(self, who: str, rel: str) -> int:
        """Something of hers is taken out of every copy. In how many it was."""
        steps, n, left = safe._steps(rel), 0, 0
        if not steps: raise NoWay("Say what should go. Everything at once is not possible.")
        with self._alone():
            for copy in (self.folder / "home" / who).glob("*"):
                try: look(copy, rel)                                                       # no link on the way, and it is there
                except OSError as e: left += e.errno in SHORT; continue                   # nobody could look just now, which does not mean that it is not there
                sweep(at := copy.joinpath(*steps)); n += 1; left += os.path.lexists(at)
            for m in self.moments() if n else ():                                          # what still lies in her home is in no copy now, and the next one must not say that nothing has changed
                if m.marks.pop(f"home/{who}", None): self._write(m)
        if left: raise NoWay(f"It may still lie in {left} cop{'y' if left == 1 else 'ies'}, because not everything could be opened just now. Ask for it once more in a moment.")
        return n

    # ---- the way back ----
    def back(self, name: str, *parts: str) -> Moment:
        """These parts lie again as they did. How they lay until now is a moment of its own, and that one comes back."""
        with self._alone():
            m = self.moment(name); there = {p: self.where(m, p) for p in parts}
            for p, at in there.items():
                if not at.is_dir() or p == "ship" and not (at / "ark.db").is_file(): raise NoWay("That copy is not whole any more.")
                if p.startswith("home/") and (self.paths.data / "drawer" / p[5:]).exists(): raise NoWay("Somebody else is typing on that computer just now. Try again in a moment.")
            try:
                for p in there:
                    if p != "ship": unlock(self._sources(p)[0][0])
                self.damaged = self._aside() if "ship" in there else None; whole = [p for p in there if p != "ship" or not self.damaged]
                now = whole and self._keep(f"before going back to {m.name}", "ship", whole, None) or m
                if not self.shares and shutil.disk_usage(self.paths.data).free < max(map(_weight, there.values()), default=0): raise OSError(errno.ENOSPC, "")          # before anything goes, or the memory of then would meet the works of now
                for p, at in there.items():
                    if p == "ship": self._remember(at); continue
                    folders, top = self._sources(p); folders[0].mkdir(parents=True, exist_ok=True)
                    if n := lay(at, folders[0], NOT_THE_PROGRAM if p == "program" else top, self.shares, self.where(now, p) if now is not m and p in now.parts else None): log.warning("%s: %d things would not move and lie where they lay", p, n)
                if not self.shares: [settle(f) for f in (self.paths.data, *(self._sources(p)[0][0] for p in there if p != "ship"))]          # and the same here, or the next moment would take the empty ones for hers
            except (OSError, sqlite3.Error) as e:
                if self.damaged and not self.paths.db.exists():
                    with contextlib.suppress(OSError): _book_to(self.damaged / "ark.db", self.paths.db); sweep(self.damaged); self.damaged = None
                raise NoWay(f"That did not work: {because(e)}. What could not go back lies as it did." + (f" What there was of the ship's memory lies in {self.damaged} now." if self.damaged else "")) from e
            return now

    def _aside(self) -> Path | None:
        """A memory that is damaged or gone cannot be kept as a moment, and must not bar the way back either. Then the file itself is put aside, and with it the works, photos and enclosed files, which are in no copy either."""
        had = [n for n in KEPT_FILES + BIG_ONES * self.shares if (self.paths.data / n).is_dir() and os.listdir(self.paths.data / n)]
        if not self.paths.db.is_file() and not had: return None
        try:
            with self._book() as db:
                if db.execute("pragma quick_check(1)").fetchone()[0] == "ok": db.execute("select max(id) from events").fetchone(); return None
        except sqlite3.DatabaseError as e:
            if self.paths.db.is_file() and (no_room(e) or any(w in str(e) for w in ("locked", "readonly", "unable to open"))): raise
        to, n = self.paths.data / f"damaged-{when(time.time())}", 2
        while to.exists(): to = to.with_name(f"damaged-{when(time.time())}-{n}"); n += 1
        to.mkdir(mode=0o700)
        try: [_Walk(frozenset(), 0, frozenset({"open"})).copy(self.paths.data / n, to / n, self.shares) for n in had]
        except BaseException: sweep(to); raise
        _book_to(self.paths.db, to / "ark.db"); return to

    def _remember(self, there: Path) -> None:
        """The ship's memory, with the ship at rest."""
        along, new, ended = {}, ".ark.db.coming", []
        with contextlib.suppress(OSError, sqlite3.Error), self._book() as db: ended = db.execute("select state, taken, decided, updated, id, ts, who from pulls where whom='seniors' and state<>'open'").fetchall()
        for t, which in ALONG.items():
            with contextlib.suppress(OSError, sqlite3.Error), self._book() as db: db.row_factory = sqlite3.Row; along[t] = [dict(r) for r in db.execute(f"select * from {t} where {which}")], db.execute("select sql from sqlite_master where name=?", (t,)).fetchone()[0]
        with _open(there) as a, _open(self.paths.data) as b:
            with contextlib.suppress(FileNotFoundError): os.unlink(new, dir_fd=b)
            one(a, "ark.db", b, new, self.shares); os.chmod(new, 0o600, dir_fd=b)                 # all of it is here before the old one goes
        for end in ("-wal", "-shm"): Path(f"{self.paths.db}{end}").unlink(missing_ok=True)
        os.replace(self.paths.data / new, self.paths.db)
        for t, (rows, made) in along.items():
            with contextlib.suppress(sqlite3.Error), self._book() as db, db:
                db.execute(re.sub(r"^create table ", "create table if not exists ", made, flags=re.I)); db.execute(f"delete from {t} where {ALONG[t]}")
                if rows: db.executemany(f"insert or replace into {t}({','.join(rows[0])}) values(:{',:'.join(rows[0])})", rows)
        with contextlib.suppress(sqlite3.Error), self._book() as db, db: db.executemany("update pulls set state=?, taken=?, decided=?, updated=? where id=? and ts=? and who=? and whom='seniors' and state='open'", ended)          # nor does anything wait at the Life Boat again that was already withdrawn, declined, or taken in
        for n in KEPT_FILES + tuple(n for n in BIG_ONES if (there / n).is_dir()):
            (self.paths.data / n).mkdir(parents=True, exist_ok=True); (there / n).mkdir(parents=True, exist_ok=True); lay(there / n, real(self.paths.data / n), frozenset({"open"}), self.shares)

    # ---- one thing of hers ----
    def versions(self, part: str, rel: str) -> list[tuple[Moment, os.stat_result]]:
        """In which moments it lies, the latest first, each version once."""
        out, seen = [], set()
        for m in self.moments():
            if part not in m.parts or m.parts[part] in seen: continue
            seen.add(m.parts[part])
            try: s = look(self.where(m, part), rel)
            except OSError: continue
            if not out or stat.S_ISDIR(s.st_mode) or (out[-1][1].st_size, out[-1][1].st_mtime_ns) != (s.st_size, s.st_mtime_ns): out.append((m, s))
        return out

    def missing(self, part: str) -> dict[str, Moment]:
        """What lay at the top of it once and does not now, each with the last moment that has it."""
        now, out = os.listdir(self._sources(part)[0][0]), {}
        for m in self.moments():
            if part in m.parts and (at := self.where(m, part)).is_dir(): out = {n: m for n in sorted(os.listdir(at)) if n not in now} | out
        return out

    def fetch(self, m: Moment, part: str, rel: str) -> str:
        """Out of a moment to where it was. If something is there now, beside it. Says where it lies."""
        there, (*up, name), root = self.where(m, part), safe._steps(rel), self._sources(part)[0][0]
        folder = "/".join(up)
        if up: safe.folder_beneath(root, folder)
        a, b = safe.open_beneath(there, folder or ".", os.O_RDONLY | os.O_DIRECTORY), safe.open_beneath(root, folder or ".", os.O_RDONLY | os.O_DIRECTORY)
        try:
            as_ = beside(b, name, m.name)
            if stat.S_ISDIR(os.stat(name, dir_fd=a, follow_symlinks=False).st_mode):
                os.mkdir(as_, 0o755, dir_fd=b)
                with _open(name, a) as c, _open(as_, b) as d:
                    try: _Walk(frozenset())._into(c, d, True, self.shares, 0)
                    except OSError: _empty(d, d, 0); os.rmdir(as_, dir_fd=b); raise          # and so would half a folder
            else: one(a, name, b, as_, self.shares)
        finally: os.close(a); os.close(b)
        return "/".join([*up, as_])


def _weight(copy: Path) -> int: w = _Walk(frozenset()); w.mark(copy); return w.bytes


def beside(folder: int, name: str, when: str) -> str:
    """The name itself if it is free in there, or one with the moment in it. No name can be longer than 255 bytes, so a long one is cut."""
    stem, dot, end = name.rpartition(".") if "." in name[1:][-20:] else (name, "", ""); as_, n = name, 1
    while _there(folder, as_):
        tail = f".{when}{f'.{n}' if n > 1 else ''}{dot}{end}"; room = 255 - len(os.fsencode(tail)); n += 1
        as_ = (stem if len(os.fsencode(stem)) <= room else os.fsencode(stem)[:room].decode("utf-8", "ignore")) + tail
    return as_


def _stays(a: int, kept: int, here: Path, when: str, at: str = "") -> bool:
    """What is in an open folder and not in its copy (big files, what can be fetched again, what somebody wrote in the last seconds) goes back to its place below `here`, because nobody could bring it back afterwards. If the way there is barred (a file lies there now, it is too deep, it is in a subvolume), the whole folder comes home from the top, beside what is there. True: something would not go."""
    left = False
    for n in _names(a):
        if n in CACHES: continue
        try:
            s = os.stat(n, dir_fd=a, follow_symlinks=False); k = os.stat(n, dir_fd=kept, follow_symlinks=False) if _there(kept, n) else None; same = k and stat.S_IFMT(s.st_mode) == stat.S_IFMT(k.st_mode)
            if same and stat.S_ISDIR(s.st_mode):
                with _mine(n, a) as (b, mode), _open(n, kept) as c: barred = _stays(b, c, here, when, f"{at}{n}/"); os.fchmod(b, mode)
                if not barred or at: left |= barred; continue
            elif same and (not stat.S_ISREG(s.st_mode) or (s.st_size, s.st_mtime_ns) == (k.st_size, k.st_mtime_ns)): continue
            if os.fstat(a).st_dev != here.stat().st_dev: left = True; continue
            safe.folder_beneath(here, at); h = safe.open_beneath(here, at, os.O_RDONLY | os.O_DIRECTORY)
            try: _move(a, n, h, beside(h, n, when))
            finally: os.close(h)
        except FileNotFoundError: continue
        except OSError: left = True
    return left


def look(root: Path, rel: str) -> os.stat_result:
    """What lies at that place, without following a link on the way or at the end. OSError if nothing does."""
    *up, name = safe._steps(rel) or ["."]
    fd = safe.open_beneath(root, "/".join(up) or ".", os.O_RDONLY | os.O_DIRECTORY)
    try: return os.stat(name, dir_fd=fd, follow_symlinks=False)
    finally: os.close(fd)


def _there(folder: int, name: str) -> bool:
    try: os.stat(name, dir_fd=folder, follow_symlinks=False); return True
    except FileNotFoundError: return False


def rest(db: Path) -> None:
    """In this copy everybody has gone to bed: what is thrown away at the end of a day is thrown away here."""
    with contextlib.closing(sqlite3.connect(db, isolation_level=None)) as c:
        def do(sql: str, *a: Any) -> None:
            try: c.execute(sql, a)
            except sqlite3.OperationalError as e:
                if "no such" not in str(e): raise          # an older ship did not have every table. Anything else, and there is no copy: it would hold what was to be thrown away
        do("pragma journal_mode=memory"); do("pragma secure_delete=on")
        do(f"delete from lines where event in (select id from events where {BEHIND})"); do(f"delete from events where {BEHIND}"); do("update shares set comment='' where json_extract(data,'$.behind')"); do(HUSHED)
        do(f"delete from slips where {OF_TODAY}")
        do("delete from state where key like 'taste:%' or key like 'likes:chapel:%' or key like 'lost:%'")
        for key, value in c.execute("select key, value from state where key like 'seat:%'").fetchall():
            s = json.loads(value) | {"session": None, "kept": False, "midway": False, "shows": {}, "used": []}; do("update state set value=? where key=?", json.dumps(s, ensure_ascii=False), key)


def lay(there: Path, here: Path, stays: frozenset[str], share: bool, kept: Path | None = None) -> int:
    """What is in the folder `here` becomes what is in `there`. The folder itself stays the same one, because running computers have it open. What is in the way is moved out first and thrown away last. `kept`: the copy of how it was until now. What that one does not have nobody could bring back, so it stays. If anything goes wrong, all of it lies as before. Returns how many things would not move and lie where they lay."""
    work, aside, came, stuck = here.parent / f".{here.name}.coming", here.parent / f".{here.name}.going", [], 0; mend(here)
    try:
        _Walk(frozenset(), 0, stays).copy(there, work, share); aside.mkdir(mode=0o700, exist_ok=True)
        with _open(here) as h, _open(work) as w, _open(aside) as a:
            try:
                for n in _names(h):
                    if n in stays: continue
                    try: _move(h, n, a, beside(a, n, "again"))
                    except FileNotFoundError: continue
                    except OSError as e:
                        if e.errno in FULL: raise
                        stuck += 1
                for n in _names(w):
                    for go in range(20):                                                    # a program that is still running may make it again and again
                        as_ = n if go < 19 else beside(h, n, there.name)
                        try:
                            if as_ == n and _there(h, n): _move(h, n, a, beside(a, n, "again"))
                            _move(w, n, h, as_); came.append((as_, n)); break
                        except OSError as e:
                            if e.errno in FULL or go == 19: raise
            except BaseException:
                for as_, n in came:
                    with contextlib.suppress(OSError): _move(h, as_, w, n)
                _home(a, h); raise
            if kept:
                with _open(kept) as k: left = _stays(a, k, here, kept.name)
        if not kept or not left: aside.rename(here.parent / f".{here.name}.gone.{time.time_ns()}")          # otherwise all of it comes home (mend)
    finally: mend(here)
    return stuck


def _home(a: int, h: int) -> None:
    """What was moved out of the way comes back, beside what is there now if its name is taken."""
    for n in _names(a):
        with contextlib.suppress(OSError): _move(a, n, h, beside(h, n, "before"))


def mend(here: Path) -> None:
    """Nothing is left of an earlier way back to this folder. If that one was cut off in the middle, what it had moved out comes home."""
    if (aside := here.parent / f".{here.name}.going").is_dir():
        with contextlib.suppress(OSError), _open(aside) as a, _open(here) as h: _home(a, h)
        with contextlib.suppress(OSError): aside.rmdir()
    for d in here.parent.glob(f".{here.name}.gone.*"): sweep(d)
    sweep(here.parent / f".{here.name}.coming")
