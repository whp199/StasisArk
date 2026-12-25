"""The only way the ship itself touches a folder that a girl can write to.

A link in her home may lead nowhere inside her box and somewhere real on the captain's machine. A pipe
never answers. A file can be endless. So every step of a path is opened by itself without following links,
and what was opened is looked at before a byte is read. The check is made on the open file, not on its
name, so there is nothing to swap in between.
"""

from __future__ import annotations

import errno
import os
import secrets
import stat
from dataclasses import dataclass

DEEPEST = 40                            # folders below folders; more than this is a trick or a mistake
_STEP = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


@dataclass(slots=True)
class Entry:
    path: str                           # relative to the root, or to the folder for `Computer.ls`
    kind: str                           # file | dir | link
    size: int
    mtime: float


def _steps(rel: str | os.PathLike) -> list[str]:
    parts = [p for p in os.fspath(rel).split("/") if p not in ("", ".")]
    if os.fspath(rel).startswith("/") or ".." in parts or "\0" in os.fspath(rel) or len(parts) > DEEPEST:
        raise PermissionError(errno.EPERM, "that path leads out of the folder", os.fspath(rel))
    return parts


def _folder(root: str | os.PathLike, parts: list[str], make: bool = False) -> int:
    """An fd for the folder root/parts, reached one step at a time."""
    here = os.open(root, os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)
    for name in parts:
        try:
            if make:
                try: os.mkdir(name, 0o700, dir_fd=here)
                except FileExistsError: pass
            there = os.open(name, _STEP, dir_fd=here)
        finally: os.close(here)
        here = there
    return here


def folder_beneath(root: str | os.PathLike, rel: str | os.PathLike) -> None:
    """Make a folder below root, if it is not there yet. OSError for links on the way."""
    os.close(_folder(root, _steps(rel), make=True))


def open_beneath(root: str | os.PathLike, rel: str | os.PathLike, flags: int = os.O_RDONLY, mode: int = 0o600) -> int:
    """An fd for an ordinary file or folder below root. OSError for links, pipes, devices and everything outside."""
    parts = _steps(rel)
    folder = _folder(root, parts[:-1])
    try: fd = os.open(parts[-1] if parts else ".", flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY | os.O_CLOEXEC, mode, dir_fd=folder)
    finally: os.close(folder)
    kind = os.fstat(fd).st_mode
    if stat.S_ISREG(kind) or stat.S_ISDIR(kind): return fd
    os.close(fd)
    raise PermissionError(errno.EPERM, "that is not an ordinary file or folder", os.fspath(rel))


def read_beneath(root: str | os.PathLike, rel: str | os.PathLike, limit: int = 16 << 20) -> bytes:
    """The file's bytes, at most the first `limit` of them."""
    fd = open_beneath(root, rel)
    try:
        out = bytearray()
        while len(out) < limit and (piece := os.read(fd, min(1 << 20, limit - len(out)))): out += piece
        return bytes(out)
    finally: os.close(fd)


def write_beneath(root: str | os.PathLike, rel: str | os.PathLike, data: bytes, mode: int = 0o600) -> None:
    """Put a whole file in place at once. A link that was waiting under that name is replaced, never followed."""
    *folders, name = _steps(rel) or [""]
    if not name: raise IsADirectoryError(errno.EISDIR, "that is a folder", os.fspath(rel))
    folder = _folder(root, folders, make=True)
    draft = f".{secrets.token_hex(6)}.part"
    try:
        fd = os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode, dir_fd=folder)
        try:
            with os.fdopen(fd, "wb") as f: f.write(data)
            os.rename(draft, name, src_dir_fd=folder, dst_dir_fd=folder)
        except BaseException:
            os.unlink(draft, dir_fd=folder)
            raise
    finally: os.close(folder)


def tree(root: str | os.PathLike, rel: str | os.PathLike = ".", limit: int = 2000) -> list[Entry]:
    """What is below root/rel, at most `limit` things, nearest first when there are too many. Paths are relative to root,
    so they can be handed straight back to `read_beneath`. Links are named and not followed. Pipes, devices and names
    that are not text are left out."""
    out: list[Entry] = []
    waiting = ["/".join(_steps(rel))]
    while waiting and len(out) < limit:
        at = waiting.pop(0)
        try: fd = open_beneath(root, at or ".", os.O_RDONLY | os.O_DIRECTORY)
        except OSError:
            if not out and at == "/".join(_steps(rel)): raise
            continue                    # it went away or changed while we were looking
        try:
            with os.scandir(fd) as inside:
                for e in inside:
                    if len(out) >= limit: break
                    try: e.name.encode(); st = e.stat(follow_symlinks=False)
                    except (OSError, UnicodeEncodeError): continue
                    kind = "link" if stat.S_ISLNK(st.st_mode) else "dir" if stat.S_ISDIR(st.st_mode) else "file" if stat.S_ISREG(st.st_mode) else ""
                    if not kind: continue
                    path = f"{at}/{e.name}" if at else e.name
                    out.append(Entry(path, kind, 0 if kind == "dir" else st.st_size, st.st_mtime))
                    if kind == "dir" and path.count("/") < DEEPEST - 1: waiting.append(path)
        finally: os.close(fd)
    return sorted(out, key=lambda e: e.path.split("/"))
