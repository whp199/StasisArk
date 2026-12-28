"""What lies in a letter: a file or a whole folder, carried out of one computer and into another.

A copy waits on the ship's disk until the letter is opened. The captain saves it from there. A
sister finds it in her home, in a folder with the name of whoever sent it."""

from __future__ import annotations

import io
import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from . import play

MOST = 64 << 20                                                 # bytes, from the crew
FROM_CAPTAIN = 8 << 20                                          # and from the page, which sends it in one piece
LEFT_OUT = ("node_modules", "__pycache__")                      # whoever gets it can have these again with one command
PROGRAMS = {".js", ".mjs", ".cjs", ".ts", ".py", ".sh", ".rb", ".pl", ".lua", ".html", ".htm", ".jar", ".exe", ".appimage", ".tgz", ".gz", ".zip", ".tar", ".xz", ".rs", ".go", ".c", ".cpp", ".bin", ".so",
            ".desktop", ".run", ".deb", ".rpm", ".flatpakref", ".bash", ".zsh", ".fish", ".php", ".ps1", ".bat", ".cmd", ".msi", ".xhtml", ".wasm", ".whl", ".bz2", ".zst", ".7z", ".rar"}


def _is_program(name: str, f: Path) -> bool:
    """Is this file a script, source, archive, or compiled binary? Extensionless plain text like README or LICENSE is not."""
    suf = Path(name).suffix.lower()
    if suf in PROGRAMS: return True
    if suf: return False
    try:
        with f.open("rb") as fp: head = fp.read(4)
    except OSError: return False
    return head.startswith((b"#!", b"\x7fELF"))


class Enclosed:
    def __init__(self, ark):
        self.ark, self.at = ark, ark.paths.enclosed
        for left in self.at.glob(".new-*"): shutil.rmtree(left, ignore_errors=True)          # the ship went off in the middle

    def _of(self, l: dict) -> dict | None: return json.loads(l["inside"]) if l.get("inside") else None
    def folder(self, l: dict) -> Path: return self.at / str(l["id"])

    # ---- into the letter -------------------------------------------------------------
    async def pack(self, seat, path: str) -> "Parcel":
        """A copy of something on her computer, as it is now. Raises OSError with a sentence if it cannot be carried."""
        name = _name(path)
        if not name: raise ValueError("That is your whole home. Which folder in it, or which file?")
        room = Path(tempfile.mkdtemp(prefix=".new-", dir=self.at)); p = Parcel(room, name)
        try: names = await self.ark.computers[seat.id].take_out(path, room / "in", limit=MOST, skip=LEFT_OUT, whole=False)
        except BaseException: p.drop(); raise
        if not names: p.drop(); raise ValueError(f"There is nothing in {path} that could go in a letter.")
        p.folder = names != [name] or not (room / "in" / name).is_file()
        p.left = p.folder and await _there(self.ark.computers[seat.id], f"{path.rstrip('/')}/node_modules")
        return p

    def pack_files(self, files: list[tuple[str, bytes]]) -> "Parcel":
        """What the captain puts in: a few files from their own disk, or a whole folder. Then every name begins with the folder's."""
        if sum(len(b) for _, b in files) > FROM_CAPTAIN: raise ValueError(f"{FROM_CAPTAIN >> 20} megabytes is the most that fits into a letter.")
        clean = {"/".join(filter(None, map(_name, n.split("/")))) or f"file {i + 1}": b for i, (n, b) in enumerate(files)}
        whole = len(tops := {n.split("/")[0] for n in clean}) == 1 and all("/" in n for n in clean)
        room = Path(tempfile.mkdtemp(prefix=".new-", dir=self.at)); (room / "in").mkdir()
        for n, b in clean.items(): f = room / "in" / (n.split("/", 1)[1] if whole else n); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
        return Parcel(room, tops.pop() if whole else next(iter(clean)) if len(clean) == 1 else f"{len(clean)} files", folder=whole or len(clean) > 1)

    def seal(self, id: int, p: "Parcel") -> dict:
        """The letter has a number now, and that is where it lies from here on."""
        files = _files(p.room / "in"); it = {"name": p.name, "folder": p.folder, "files": len(files), "bytes": sum(f.stat().st_size for f in files.values()), "program": any(_is_program(n, f) for n, f in files.items())}
        for f in files.values(): f.chmod(0o644)
        to = self.at / str(id); shutil.rmtree(to, ignore_errors=True); (p.room / "in").rename(to); p.drop()
        self.ark.store.update("letters", id, inside=json.dumps(it, ensure_ascii=False)); return it

    # ---- and out of it ---------------------------------------------------------------
    async def unpack(self, seat, l: dict) -> str:
        """Onto her computer, if it is not there yet. Says so in a line."""
        it = self._of(l)
        if not it: return ""
        c, src, where = self.ark.computers[seat.id], self.folder(l), it.get("where")
        if not where or not await _there(c, where):
            if not src.exists(): return f"\n(There was something in it once: {spoken(it)}.)"
            if not where:                                                                    # and do not write over what an earlier letter brought
                where = first = f"~/from-{'me' if l['sender'] == seat.id else l['sender']}/{it['name']}"; n = 1
                while await _there(c, where): n += 1; stem, dot, end = first.rpartition("."); where = f"{first}-{n}" if it["folder"] or not dot or "/" in end else f"{stem}-{n}.{end}"
            if it["folder"]: await c.bring_in(src, where)
            else: await c.bring_in(src / it["name"], where)
            self.ark.store.update("letters", l["id"], inside=json.dumps({**it, "where": where}, ensure_ascii=False))
        return f"\n(In it: {spoken(it)}. It lies on your computer now: {where})"

    def look(self, l: dict) -> dict | None:
        """For the captain's page: what there is, and the names of the files."""
        it = self._of(l)
        if not it: return None
        files = _files(self.folder(l)); return {**it, "list": [{"name": n, "bytes": f.stat().st_size} for n, f in list(files.items())[:400]], "runs": play.runs(files), "at": _tilde(self.folder(l) if it["folder"] else self.folder(l) / it["name"])}

    def files(self, l: dict) -> dict[str, Path]: return _files(self.folder(l))

    def text(self, l: dict, name: str, most: int = 200_000) -> str | None:
        """One of the files, if it can be read."""
        f = _files(self.folder(l)).get(name)
        if not f: return None
        raw = f.open("rb").read(most)
        if b"\0" in raw: return None
        return raw.decode("utf-8", "replace") + ("\n…" if f.stat().st_size > most else "")

    def carry(self, l: dict) -> tuple[str, bytes | Path]:
        """What the captain saves: the file, or a folder as one zip."""
        it, at = self._of(l), self.folder(l); files = _files(at)
        if not it["folder"]: return it["name"], at / it["name"]
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            for n, f in files.items(): z.write(f, f"{it['name']}/{n}")
        return f"{it['name']}.zip", out.getvalue()


class Parcel:
    """Packed, and not in a letter yet."""
    def __init__(self, room: Path, name: str, folder: bool = False): self.room, self.name, self.folder, self.left = room, name, folder, False
    def drop(self) -> None: shutil.rmtree(self.room, ignore_errors=True)


def _files(at: Path) -> dict[str, Path]: return {str(f.relative_to(at)): f for f in sorted(at.rglob("*")) if f.is_file() and not f.is_symlink()} if at.is_dir() else {}


def _name(path: str) -> str:
    """The last step of a path, as a name that is safe on any disk."""
    last = path.strip().rstrip("/").rsplit("/", 1)[-1]
    if last in ("", "~", ".", ".."): return ""
    return re.sub(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069<>:\"\\|?*]+", "_", last).lstrip(".")[:100].strip()


async def _there(c, where: str) -> bool:
    try: await c.ls(where); return True
    except NotADirectoryError: return True
    except OSError: return False


def _tilde(p: Path) -> str: h = str(Path.home()); return "~" + str(p)[len(h):] if str(p).startswith(h + "/") else str(p)


def size(n: int) -> str: return f"{n} bytes" if n < 1000 else f"{n / 1000:.0f} KB" if n < 1e6 else f"{n / 1e6:.1f} MB"
def spoken(it: dict) -> str: return f"\"{it['name']}\", " + (f"a folder with {it['files']} file{'s' if it['files'] != 1 else ''}, " if it["folder"] else "") + size(it["bytes"])
