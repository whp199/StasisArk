"""A copy of something from the gallery, in the captain's own folder, for good.

It has to open there with a double click and without the ship. A page that is made of modules does not:
no browser loads those from a bare file. So beside the files as they hung lies `Open me.html`, the same
page with its modules inside of it. It keeps to itself there as it does in the gallery: it may read what
lies beside it, and has no line to the internet.
"""

from __future__ import annotations

import base64
import filecmp
import json
import posixpath
import re
import shutil
import tempfile
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import quote, unquote

OPEN = "Open me.html"
ALONE = "default-src file: 'unsafe-inline' 'unsafe-eval' data: blob:; connect-src file: data: blob:; form-action 'none'; base-uri 'none'"
KIND = {".json": "application/json", ".css": "text/css"}
_NAMED = re.compile(r"(\bfrom\s*|\bimport\s*(?:\(\s*)?)(['\"])([^'\"\n]+)\2")
_TOP = re.compile(r"\s*(?>(?:<!--.*?-->\s*)*)<!doctype[^>]*>", re.S | re.I)          # what was a comment once is not tried again as the beginning of a longer one


def shelf() -> Path:
    home = Path.home(); return (home / "Documents" if (home / "Documents").is_dir() else home) / "StasisArk keepsakes"


def label(title: str, maker: str) -> str:
    """A name for the folder that every file system takes."""
    plain = lambda t, most: " ".join("".join(" " if c in '/\\:*?"<>|' or unicodedata.category(c)[0] in "CZ" else c for c in t).split())[:most].strip(". ")
    return f"{plain(title, 60) or 'Without a name'}, by {plain(maker, 30) or 'somebody'}"


def keep(files: dict[str, Path], entry: str, kind: str, title: str, maker: str) -> dict:
    """Lay a copy on the shelf. One that lies there already is not laid down twice, and nothing there is ever written over."""
    at = shelf(); at.mkdir(parents=True, exist_ok=True); name = label(title, maker); n = 1; to = at / name
    page = posixpath.join(posixpath.dirname(entry), OPEN) if kind == "page" else ""; page = "" if page in files else page
    while to.exists() or to.is_symlink():
        if _same(files, to, page): return {"at": _tilde(to), "open": page or entry, "again": True}
        n += 1; to = at / f"{name} ({n})"
    with tempfile.TemporaryDirectory(prefix=".new-", dir=at) as d:          # half a copy would pass for a whole one
        new = Path(d) / "it"; new.mkdir()
        for f, src in files.items(): (new / f).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, new / f)
        if page: (new / page).write_text(alone(files, entry), "utf-8")
        new.rename(to)
    return {"at": _tilde(to), "open": page or entry, "again": False}


def _tilde(p: Path) -> str: return f"~/{p.relative_to(Path.home())}"
def _same(files: dict[str, Path], there: Path, page: str) -> bool:
    have = {str(f.relative_to(there)) for f in there.rglob("*") if f.is_file()} - {page}
    return have == set(files) and all(filecmp.cmp(src, there / f, shallow=False) for f, src in files.items())


def alone(files: dict[str, Path], entry: str) -> str:
    """The page, with every module that it needs inside of it, under a name of its own (`ark/…`)."""
    mods: dict[str, str] = {}; names: dict[str, str] = {}; read = lambda f: files[f].read_bytes().decode("utf-8-sig", "replace")
    def find(name: str, beside: str) -> str | None:
        f = posixpath.normpath(posixpath.join(posixpath.dirname(beside), unquote(re.split(r"[?#]", name)[0]))); return f if f in files else None
    def take(f: str) -> str:
        if f not in mods: mods[f] = ""; mods[f] = read(f) if Path(f).suffix in KIND else inside(read(f), f)          # two may need each other
        return f"ark/{f}"
    def inside(code: str, f: str) -> str:
        code = _NAMED.sub(lambda m: f"{m[1]}{m[2]}{take(to)}{m[2]}" if m[3].startswith(("./", "../")) and (to := find(m[3], f)) else m[0], code)
        return code.replace("import.meta.url", f"(new URL({json.dumps(quote(posixpath.relpath(f, posixpath.dirname(entry) or '.')))}, document.baseURI).href)")
    def script(whole: str, tag: str, code: str) -> str:
        what = (_attr(tag, "type") or "").lower(); src = _attr(tag, "src")
        if what == "importmap":
            try: told = json.loads(code)["imports"].items()
            except (ValueError, KeyError, TypeError, AttributeError): return whole
            for k, v in told:
                if not isinstance(v, str): continue
                if k.endswith("/") and v.endswith("/"): 
                    under = posixpath.normpath(posixpath.join(posixpath.dirname(entry), v)) + "/"; under = "" if under == "./" else under
                    names.update({k + f[len(under):]: take(f) for f in files if f.startswith(under) and Path(f).suffix in (".js", ".mjs", *KIND)})
                elif f := find(v, entry): names[k] = take(f)
                else: names[k] = v
            return ""
        if what != "module": return whole
        if src is None: return f"<script{tag}>{inside(code, entry)}</script>"
        return f'<script type="module">import {_safe(take(f))}</script>' if (f := find(src, entry)) else whole
    text, page, at = read(entry), "", 0
    for a, b, c, d in elements(text, "script"): page += text[at:a] + script(text[a:d], text[a + 7:b - 1], text[b:c]); at = d
    page += text[at:]; url = {f"ark/{f}": f"data:{KIND.get(Path(f).suffix, 'text/javascript')};base64,{base64.b64encode(c.encode()).decode()}" for f, c in mods.items()}
    head = f'<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{ALONE}">' + (f'<script type="importmap">{_safe({"imports": {**url, **{k: url.get(v, v) for k, v in names.items()}}})}</script>' if url or names else "")
    top = _TOP.match(page); n = top.end() if top else 0; return page[:n] + head + page[n:]


def _safe(x) -> str: return json.dumps(x).replace("<", "\\u003c")
def _attr(tag: str, name: str) -> str | None: return next((a or b or c for a, b, c in re.findall(rf"(?<![\w-]){name}\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))", tag, re.I)), None)


def elements(page: str, *names: str) -> Iterator[tuple[int, int, int, int]]:
    """Every script of a page, or whatever these tags are: where it begins, where what is in it begins and ends, and where it ends itself. One step after the other: a single pattern for all of it would look for the end of each of them again and again if there is none."""
    at, never = 0, set()
    while m := re.compile(rf"<({'|'.join(names)})\b", re.I).search(page, at):
        at, name = m.end(), m[1].lower(); inside = page.find(">", at) + 1
        if name in never or not inside: continue
        if e := re.compile(rf"</{name}\s*>", re.I).search(page, inside): yield m.start(), inside, e.start(), (at := e.end())
        else: never.add(name)
