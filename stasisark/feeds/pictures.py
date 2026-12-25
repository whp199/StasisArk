"""Small copies of pictures, so that the page and the minds look at the same one and the site is asked once.

What a picture is gets decided by its bytes, never by its name.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import struct
import time
from pathlib import Path

from .item import FeedError
from .net import Net, spoken
from .run import have, run

SIDE = 768                              # enough to see what is on it; more only costs a mind tokens
SMALL = 400 << 10                       # bytes; a JPEG or PNG under this is kept as it came
PIPES = {"image/jpeg": "jpeg_pipe", "image/png": "png_pipe", "image/webp": "webp_pipe", "image/gif": "gif"}
SERVED = "/cache/pictures/"             # how the page asks for one of our copies


def look(data: bytes) -> tuple[str, int, int] | None:
    """(type, width, height) read from the bytes themselves, or None if this is no picture we know."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n": return "image/png", *struct.unpack(">II", data[16:24])
        if data[:6] in (b"GIF87a", b"GIF89a"): return "image/gif", *struct.unpack("<HH", data[6:10])
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "image/webp", *_webp(data)
        if data[:3] == b"\xff\xd8\xff": return "image/jpeg", *_jpeg(data[:2 << 20])
    except (struct.error, IndexError, ValueError): pass
    return None


def _webp(d: bytes) -> tuple[int, int]:
    kind = d[12:16]
    if kind == b"VP8 ": w, h = struct.unpack("<HH", d[26:30]); return w & 0x3FFF, h & 0x3FFF
    if kind == b"VP8L": bits = int.from_bytes(d[21:25], "little"); return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    if kind == b"VP8X": return int.from_bytes(d[24:27], "little") + 1, int.from_bytes(d[27:30], "little") + 1
    raise ValueError(kind)


def _jpeg(d: bytes) -> tuple[int, int]:
    at = 2
    while True:
        mark, size = d[at + 1], struct.unpack(">H", d[at + 2:at + 4])[0]
        if d[at] != 0xFF: raise ValueError(at)
        if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC): h, w = struct.unpack(">HH", d[at + 5:at + 9]); return w, h
        at += 2 + size


async def shrink(data: bytes, mime: str, side: int = SIDE) -> bytes:
    """A small JPEG of it. ffmpeg is told what the bytes are, so a file cannot pose as a playlist and make it open something else."""
    r = await run("ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe", "-max_pixels", "100000000", "-f", PIPES[mime], "-i", "pipe:0", "-frames:v", "1",
                  "-vf", f"scale='min({side},iw)':'min({side},ih)':force_original_aspect_ratio=decrease:force_divisible_by=2", "-q:v", "4", "-f", "mjpeg", "pipe:1", feed=data, seconds=15)
    if r.code or not look(r.out): raise FeedError("That picture could not be opened.")
    return r.out


class Pictures:
    def __init__(self, net: Net, folder: Path):
        self.net, self.folder = net, folder
        folder.mkdir(parents=True, exist_ok=True)
        sweep(folder)

    async def get(self, link: str) -> Path:
        """Our own small copy of a picture: a file in the cache folder, JPEG or PNG."""
        if link.startswith(SERVED): return self._ours(link)
        if link.startswith("data:"): return await self.keep(_pasted(link))
        name = hashlib.sha256(link.encode()).hexdigest()[:24]
        for end in ("jpg", "png"):
            if (f := self.folder / f"{name}.{end}").exists(): return f
        r = await self.net.get(link, keep=0, limit=20 << 20, seconds=40, accept="image/jpeg,image/png,image/webp,image/gif")
        return await self.keep(r.data, name, spoken(link))

    async def keep(self, data: bytes, name: str = "", whose: str = "That") -> Path:
        """Check it, make it small, put it in the cache."""
        seen = look(data)
        if not seen: raise FeedError("That is not a picture the ship can show." if whose == "That" else f"What {whose} sent is not a picture the ship can show.")
        mime, w, h = seen
        if mime not in ("image/jpeg", "image/png") or max(w, h) > SIDE or len(data) > SMALL:
            if have("ffmpeg"): data, mime = await shrink(data, mime), "image/jpeg"
            elif len(data) > 4 * SMALL: raise FeedError("That picture is too big, and ffmpeg is not installed to make it smaller.")
        f = self.folder / f"{name or hashlib.sha256(data).hexdigest()[:24]}.{'png' if mime == 'image/png' else 'jpg'}"
        part = f.with_suffix(".part"); part.write_bytes(data); part.replace(f)              # nobody ever sees half a picture
        return f

    def _ours(self, link: str) -> Path:
        name = link.removeprefix(SERVED)
        f = self.folder / name
        if "/" in name or name.startswith(".") or not f.is_file(): raise FeedError("That picture is not in the ship's cache any more.")
        return f


def served(f: Path) -> str: return SERVED + f.name


def _pasted(link: str) -> bytes:
    head, _, body = link.partition(",")
    if not head.startswith("data:image/") or not head.endswith(";base64"): raise FeedError("That is not a picture the ship can show.")
    if len(body) > 28 << 20: raise FeedError("That picture is too big for the ship (more than 20 MB).")
    try: return base64.b64decode(body, validate=True)
    except binascii.Error: raise FeedError("That picture arrived broken. Try pasting it again.") from None


def sweep(folder: Path, days: float = 30) -> None:
    """Copies of other people's pictures are not kept for ever."""
    old = time.time() - days * 86400
    for f in folder.iterdir() if folder.is_dir() else ():
        if f.is_file() and f.stat().st_mtime < old: f.unlink(missing_ok=True)
