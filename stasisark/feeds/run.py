"""Running yt-dlp and ffmpeg: with a time limit, a size limit, and none of the captain's settings."""

from __future__ import annotations

import asyncio
import contextlib
import os
import shutil
import signal
from dataclasses import dataclass
from pathlib import Path

from .item import FeedError


@dataclass(slots=True)
class Ran:
    code: int
    out: bytes
    err: str


def have(program: str) -> bool: return shutil.which(program) is not None


async def run(*args: str | Path, seconds: float = 30, limit: int = 32 << 20, feed: bytes | None = None, home: Path | None = None) -> Ran:
    """Run one program to its end. If it takes too long, says too much, or nobody waits any more, it and its children are stopped."""
    if not have(str(args[0])): raise FeedError(f"{args[0]} is not installed on this computer, and this needs it.")
    env = {"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8", "HOME": str(home or "/nonexistent")}       # another home: no personal settings, cookies or cache
    p = await asyncio.create_subprocess_exec(*map(str, args), stdin=asyncio.subprocess.DEVNULL if feed is None else asyncio.subprocess.PIPE,
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, start_new_session=True, env=env)
    try:
        async with asyncio.timeout(seconds):
            out, err, _ = await asyncio.gather(_upto(p.stdout, limit), _upto(p.stderr, 1 << 20), _give(p.stdin, feed))
            return Ran(await p.wait(), out, err.decode(errors="replace"))
    except TimeoutError: raise FeedError(f"{args[0]} took longer than {seconds:.0f} seconds, so the ship stopped it. Try again later.") from None
    finally:
        with contextlib.suppress(ProcessLookupError): os.killpg(p.pid, signal.SIGKILL)
        await p.wait()


async def _upto(pipe: asyncio.StreamReader, limit: int) -> bytes:
    data = bytearray()
    while piece := await pipe.read(1 << 16):
        data += piece
        if len(data) > limit: raise FeedError("That is too big for the ship to read.")
    return bytes(data)


async def _give(pipe: asyncio.StreamWriter | None, data: bytes | None) -> None:
    if pipe is None: return
    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
        pipe.write(data or b""); await pipe.drain()
    pipe.close()
