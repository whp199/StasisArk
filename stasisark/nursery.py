"""The nursery: what somebody aboard has made that makes something itself, and what becomes of it.

    nursery/<id>/<n>/       what lies in a cradle, read-only. A newer state of it lies beside the older ones and changes nothing in them
    nursery/<id>/first/     the first thing it has ever made, if it made that without a word

A small mind that has learnt from words, a machine for tunes, three rules from which a garden grows: in here it has a cradle, the names of
those who made it, and a book. In the book everything stands as what it is, measured (and how), noticed, guessed or only a kind word, under the
name of whoever wrote it. The ship itself keeps its first words in there, or beside it the first thing it makes if it has no words.

Whoever wakes one does it in a computer that has nothing on it but what lies in that cradle, an optional read-only ML environment
(`/opt/gpu-env`), optional local GPU access coordinated with the reactor, and the words that are said to it (box.py). The ship throws nothing
away in here, gives no marks, and sends nothing out, and nobody has to come by.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import json
import logging
import math
import os
import re
import shlex
import shutil
import stat
import struct
import tempfile
import time
import zipfile
import zlib
from collections.abc import Iterable
from dataclasses import dataclass, field
from html import escape
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from . import keepsakes, play, snap, words
from .box import MOST_FILES, Computer, has_nvidia, plain
from .boxd import carries
from .browser import ComputerError
from .egress import Aboard
from .enclosed import LEFT_OUT
from .harbour import HIDDEN, _shut, slug
from .reactor import ReactorBusy
from .stasis import because
from .tools import Oops

log = logging.getLogger("ark.nursery")
NAME = "nursery.ark"                    # what they type to have the files of one on their own computers
MOST = 2048 << 20                       # default bytes of one state (overridable via config `nursery_state_mb`)
_DEFAULT_MOST = MOST
FREE = 4 << 30                          # so much stays free on the captain's disk
STAYS = ("venv", *LEFT_OUT)             # folders that do not come along: whoever has them can have them again with one command. Hidden ones stay anyway
KEY = re.compile(                       # real keys, certs and credential files stay on the captain's disk; ML/creative filenames like tokenizer.json, tokens.json, tokens.txt, keys.txt and secrets.py pass through
    r"\.env(?:\..*)?"
    r"|.*\.(?:pem|key|p12|pfx|p8|kdbx|keystore|jks|ovpn|ppk|agekey)(?:\.[^.]+)?"
    r"|id_(?:rsa|dsa|ecdsa|ed25519)(?:\..*)?"
    r"|\.?netrc|_netrc|\.?pgpass|\.?npmrc|\.?pypirc|\.?git-credentials|\.?htpasswd|\.?dockercfg|kubeconfig|wallet\.dat|secring\.gpg|terraform\.tfstate(?:\.backup)?"
    r"|client[-_.]?secret[^/]*\.json|service[-_.]?account[^/]*\.json"
    r"|(?:.*[-_.])?(?:credentials?|passwd|passwords?)(?:[-_.].*)?"
    r"|(?:.*[-_.])?(?:api|access|private|secret|signing|master|ssh|gpg|pgp|openrouter|openai|anthropic|gemini|aws|gcp|azure|github|hf|huggingface)[-_.]?(?:keys?|tokens?|secrets?)(?:[-_.].*)?"
    r"|(?:.*[-_.])?(?:auth|refresh|bearer|oauth)[-_.]?tokens?(?:[-_.].*)?",
    re.I,
)
SECONDS, LONGEST = 30, 300              # default and max seconds one is awake (overridable via config `nursery_wake_seconds`)
_DEFAULT_LONGEST = LONGEST
ASKED, SAID, TEXT = 8000, 20_000, 8000          # letters: what one can say to it, what is heard of its answer, what fits into one entry
MADE, PIECES, DEEP = 64 << 20, 24, 1000          # bytes and files of what it makes while it is awake, and how long the name of one may be with all its folders
_DEFAULT_MADE = MADE
LIST, TIGHT = 1 << 20, 1032             # bytes of the list in a zip archive: a longer one is no box of weights. And how many times smaller a zip can make something
OURS = "PATH=/usr/bin:/bin; "           # what the ship itself does in there afterwards. A small one may have laid programs of the same names into its home
FOUND = OURS + (
    "/usr/bin/python3 -I -c '"
    "import json, os, stat\n"
    "home = os.path.expanduser(\"~\")\n"
    "total, found = 0, []\n"
    "for base, dirs, files in os.walk(home, followlinks=False):\n"
    "    dirs[:] = sorted(d for d in dirs if not d.startswith(\".\") and d != \"__pycache__\" and not os.path.islink(os.path.join(base, d)))\n"
    "    for name in sorted(files):\n"
    "        if name.startswith(\".\"): continue\n"
    "        p = os.path.join(base, name)\n"
    "        try: st = os.lstat(p)\n"
    "        except OSError: continue\n"
    "        if not stat.S_ISREG(st.st_mode) or st.st_size <= 0: continue\n"
    "        total += 1\n"
    "        rel = os.path.relpath(p, home)\n"
    "        try:\n"
    "            if len(rel.encode(\"utf-8\")) > 1000: continue\n"
    "        except UnicodeEncodeError: continue\n"
    "        found.append((st.st_size, rel))\n"
    "found.sort(key=lambda x: x[1])\n"
    "print(json.dumps([total, found[:48]]))\n"
    "'"
)                                       # safe JSON walk of newly created regular non-hidden files (never follows symlinks, handles newlines cleanly, bounded well under 60 KB stdout)
WRITTEN = ("measured", "noticed", "guessed", "word", "said")          # what somebody can write into a book. The ship writes the others: in, grown, first, made, rest, up
EDITABLE = ("measured", "noticed", "guessed", "word", "in", "grown", "rest", "up")
BEGINS = ("wake", "speak", "talk", "say", "chat", "sing", "play", "draw", "sample", "generate", "main", "app")          # by these names the ship knows which of several programs to start
SHOWS = ("picture", "page", "film", "sound")
FIRST = "first"                         # the folder beside its states in which the first thing lies that it has ever made
BOOK = "book.md"                        # so its book is called when it goes home
CUT = re.compile(r"\n\[\.\.\. [\d,]+ bytes in the middle are left out \.\.\.\]\n")          # boxd.py writes that where it has left something out
SVG_CAP = 2 << 20                       # max raw stdout bytes inspected for an inline <svg>...</svg>
_SVG_XMLNS = re.compile(r"(?<=\s)xmlns\s*=", re.I)
_SVG_XLINK = re.compile(r"(?<=\s)xlink:", re.I)
_SVG_XMLNS_XLINK = re.compile(r"(?<=\s)xmlns:xlink\s*=", re.I)
WOKEN = "woken-"                        # so the names of those files begin that are only for the captain's page, until it wakes again or the ship starts (ark.keep)
MAX_STAYED = 100                        # cap on listed excluded names, matching boxd.py


@dataclass(slots=True)
class Woke:
    """What came of one waking."""
    id: int
    name: str
    state: int
    asked: str
    n: int = 0                          # the how-manieth waking since the ship was started
    said: str = ""
    seconds: float = 0
    code: int | None = 0
    late: bool = False                  # it was not done yet when its time was over
    trouble: str = ""                   # what it said to whoever looks after it (stderr)
    made: dict[str, bytes] = field(default_factory=dict)
    left: int = 0                       # so many more files did not come along: there was no room for them, or nobody could write down their names
    picture: bytes | None = None        # of the first thing it has made that can be looked at
    about: str = ""
    more: bool = False                  # it went on speaking, but nobody hears more of it at once
    first: bool = False                 # nobody had ever heard it say anything, or seen anything of it
    stumbled: bool = False              # nor before this time, but it stopped with an error, so that is not what the ship keeps
    on_gpu: bool = False                # whether this waking ran with the local GPU mounted
    svg: str = ""                       # complete inline <svg>...</svg> captured from raw stdout before SAID truncation


class Nursery:
    def __init__(self, ark):
        self.ark, self.top, self._inside = ark, ark.paths.nursery, Aboard(lambda: snap.shelf(self._open, NAME, self._front))
        self.last: dict[str, Woke] = {}                     # what everybody was told last, until the ship is switched off
        self._awake: dict[int, dict[str, Any]] = {}         # active wakes keyed by cradle id
        self._boxes: dict[int, Computer] = {}               # running boxes keyed by cradle id (for reactor cancel)
        self._gpu_lock = asyncio.Lock()                     # one GPU wake at a time
        self._cpu_sem = asyncio.Semaphore(3)                # lightweight CPU wakes may overlap cleanly
        self._leaving: set[int] = set()                     # who is just being carried home or pruned
        self._n = 0
        for left in self.top.glob(".new-*"): shutil.rmtree(left, ignore_errors=True)          # the ship went off in the middle
        self.tidy()

    @property
    def awake(self) -> dict[str, Any] | None:
        return next(iter(self._awake.values()), None)

    @awake.setter
    def awake(self, value: dict[str, Any] | None) -> None:
        self._awake.clear()
        if value: self._awake[value["id"]] = value

    def awake_ids(self) -> set[int]:
        return set(self._awake)

    def _most(self) -> int:
        return MOST if MOST != _DEFAULT_MOST else int(self.ark.config.get("nursery_state_mb", 2048)) << 20

    def _made(self) -> int:
        return MADE if MADE != _DEFAULT_MADE else int(self.ark.config.get("nursery_made_mb", 64)) << 20

    def _longest(self) -> int:
        return LONGEST if LONGEST != _DEFAULT_LONGEST else int(self.ark.config.get("nursery_wake_seconds", 300))

    def _ml_env(self) -> Path | None:
        """Read-only shared ML virtualenv from [nursery].env, falling back to [compute].env."""
        for table in ("nursery", "compute"):
            raw = self.ark.config.get(table)
            if isinstance(raw, dict) and (p := str(raw.get("env") or "").strip()):
                ep = Path(p).expanduser()
                if ep.is_dir(): return ep
        return None

    def has_gpu(self) -> bool:
        """Whether local GPU waking is currently available on this machine and allowed by settings."""
        return (has_nvidia()
                and str(self.ark.config.get("nursery_gpu", "auto")).lower() != "off"
                and str(self.ark.config.get("gpu_compute", "auto")).lower() != "off")

    def tidy(self, id: int | None = None, *, book: bool = False) -> None:
        """The pictures and the sounds of what it made for the captain the last time. No book has them, so nobody else would ever clear them away."""
        seen = self.ark.paths.cache / "seen"
        pats = [f"{WOKEN}*"] if id is None else [f"{WOKEN}{id}-*", *([f"{WOKEN}book-{id}-*"] if book else [])]
        for pat in pats:
            for f in seen.glob(pat): f.unlink(missing_ok=True)

    # ---- who lies here --------------------------------------------------------------
    def _one(self, id: int) -> dict[str, Any]:
        if not (c := self.ark.store.row("select * from cradles where id=? and gone is null", id)): raise Oops(f"There is no cradle {id}. In the nursery you see who lies there.")
        return {**c, "makers": json.loads(c["makers"]), "child_of": json.loads(c["child_of"])}

    def _theirs(self, id: int, who: str) -> dict[str, Any]:
        c = self._one(id)
        if who not in c["makers"]: raise Oops(f"\"{words.quoted(c['name'])}\" is {words.whose(self._names(c['makers']))}, so that is not for you to do.")
        return c

    def _names(self, who: Iterable[str]) -> str: return words.listed([self.ark.name_of(w) for w in who])

    def aboard(self, c: dict[str, Any]) -> list[str]:
        """Those of its makers who can still do something for it."""
        return [w for w in c["makers"] if w == "captain" or w in self.ark.seats]

    def states(self, id: int) -> list[int]:
        """The book knows them. A folder that nobody has written about was laid there in days that have been undone."""
        return [r["state"] for r in self.ark.store.rows("select state from cradle_book where cradle=? and kind in ('in', 'grown') order by state", id) if (self.top / str(id) / str(r["state"])).is_dir()]

    def view(self, c: dict[str, Any]) -> dict[str, Any]:
        """What stands on the cradle, and the last line of the book. `there`: after the way back to an earlier day it may be that nothing lies in it."""
        last = self.ark.store.row("select who, ts, kind, substr(text, 1, 200) text from cradle_book where cradle=? order by id desc limit 1", c["id"])
        return {k: c[k] for k in ("id", "ts", "updated", "name", "what", "makers", "state", "bytes", "numbers", "rests")} | {"there": (there := (self.top / str(c["id"]) / str(c["state"])).is_dir()), "wakes": bool(c["line"]) and there, "last": last}

    def all(self) -> list[dict[str, Any]]:
        """Whoever is at rest comes after the others."""
        return [self.view({**c, "makers": json.loads(c["makers"])}) for c in self.ark.store.rows("select * from cradles where gone is null order by rests is not null, id")]

    def get(self, id: int) -> dict[str, Any]:
        """One of them, with everything there is to know."""
        c, st = self._one(id), self.ark.store; name = lambda n: {"id": n, **(st.row("select name, gone is null here from cradles where id=?", n) or {"name": "", "here": 0})}
        files = {n: f.stat().st_size for n, f in snap.files_in(self.top / str(id) / str(c["state"])).items()}
        return {**self.view(c), "learnt_from": c["learnt_from"] or "", "wish": c["wish"] or "", "line": c["line"] or "", "child_of": [name(n) for n in c["child_of"]], "states": self.states(id),
                "children": [name(r["id"]) for r in st.rows("select c.id from cradles c, json_each(c.child_of) j where j.value=? and c.gone is null order by c.id", id)], "files": [{"name": n, "bytes": b} for n, b in sorted(files.items())], "first": sorted(self._first(id)), "book": self.book(id)}

    def _first(self, id: int) -> dict[str, Path]: return snap.files_in(self.top / str(id) / FIRST)

    def book(self, id: int) -> list[dict[str, Any]]: return self.ark.store.rows("select id, ts, who, state, kind, text, how, asked, seconds, line from cradle_book where cradle=? order by id", id)

    def line_of(self, id: int, state: int) -> str:
        """What wakes it as it was then. A newer state may have a program of another name."""
        return next((r["line"] or "" for r in self.ark.store.rows("select line from cradle_book where cradle=? and state=? and kind in ('in', 'grown')", id, state)), "")

    # ---- into the cradle ----------------------------------------------------------------
    async def lay_in(self, who: str, path: str, name: str = "", what: str = "", learnt_from: str = "", wakes_with: str = "", wish: str = "", makers: Iterable[str] = (), child_of: Iterable[int] = (), cradle: int | None = None, changed: str = "") -> dict[str, Any]:
        """A copy out of her computer, or off the captain's own disk. With `cradle` it is a newer state of the one that lies there. Raises Oops with what is still missing."""
        st, was = self.ark.store, self._theirs(cradle, who) if cradle is not None else None
        name, what, learnt_from, wish, explicit_line, changed = _plain(name, 80, "name"), _plain(what, 240, "what"), _plain(learnt_from, 2000, "learnt_from"), _plain(wish, 600, "wish"), _plain(wakes_with, 400, "wakes_with"), _written(changed, "changed")
        if not was:
            if not name: raise Oops(f"It needs a name first{_field(who, 'name')}.")
            if not what: raise Oops(f"What is it? A few words are enough{_field(who, 'what')}, for example: a small mind that writes weather reports.")
            self._no_twin(who, name)
        family, hands = [self._one(n)["id"] for n in dict.fromkeys(child_of)], list(dict.fromkeys([who, *makers]))
        stayed: list[str] = []
        most = self._most()
        with tempfile.TemporaryDirectory(prefix=".new-", dir=self.top) as d:
            room = Path(d) / "room"
            try:
                if who == "captain": await asyncio.to_thread(_off_disk, path, room, (self.ark.paths.data, self.ark.paths.config), stayed, most)
                else: await self.ark.computers[who].take_out(path, room, limit=most, skip=STAYS, whole=False, stayed=stayed)
            except (FileNotFoundError, NotADirectoryError): raise Oops(f"There is nothing at {path}.") from None
            except OSError as e: raise Oops(f"{path} cannot be carried out: {e.strerror}." if e.strerror else str(e)) from None
            files = snap.files_in(room); size = sum(f.stat().st_size for f in files.values())
            if not size: raise Oops(f"Nothing in {path} can come along: {named(stayed, 4)} would stay where {'it is' if len(stayed) == 1 else 'they are'}." if stayed else f"There is nothing in {path} yet.")
            if shutil.disk_usage(self.top).free < FREE: raise Oops(f"{'Your' if who == 'captain' else 'The captain\'s'} disk is nearly full, so nothing more goes into the nursery just now.")
            numbers = await asyncio.to_thread(_numbers, files)
            for f in files.values(): f.chmod(0o555 if play._head(f, 4).startswith((b"#!", b"\x7fELF")) else 0o444)          # what says itself what runs it can be started where it lies
            if was:                                                                 # somebody may have taken it home or updated it in the meantime. From here on nobody comes in between
                was = self._theirs(cradle, who)
                if cradle in self._leaving: raise Oops("It is just being carried home, so nothing newer comes to lie beside it.")
            else: self._no_twin(who, name)                                          # or have laid the same in from another window
            line = explicit_line or (was and _still(was["line"] or "", snap.files_in(self.top / str(was["id"]) / str(was["state"])), files)) or _wakes(files)
            runs = [] if line else play.runs(files)
            id = was["id"] if was else 1 + max([st.row("select coalesce(max(id), 0) n from cradles")["n"], *(int(p.name) for p in self.top.iterdir() if p.name.isdigit())])
            at = self.top / str(id); at.mkdir(exist_ok=True); n = 1 + max([was["state"] if was else 0, *(int(p.name) for p in at.iterdir() if p.name.isdigit())])
            room.rename(at / str(n)); now = time.time()
        row = dict(updated=now, state=n, bytes=size, numbers=numbers, line=line or None)
        if was: st.update("cradles", id, **row, rests=None, **{k: v for k, v in (("name", name), ("what", what), ("learnt_from", learnt_from), ("wish", wish)) if v}, makers=json.dumps(list(dict.fromkeys([*was["makers"], *hands]))), child_of=json.dumps(list(dict.fromkeys([*was["child_of"], *(k for k in family if k != id)]))))
        else: st.insert("cradles", id=id, ts=now, name=name, what=what, learnt_from=learnt_from, wish=wish or None, makers=json.dumps(hands), child_of=json.dumps(family), **row)
        self._write(id, who, "grown" if was else "in", changed, state=n, line=line); c = self._one(id)
        self._emit(who, c, "grown" if was else "in", what=c["what"], text=changed or None, joined=[w for w in c["makers"] if w not in was["makers"]] or None if was else None)
        return {**c, "files": sorted(files), "runs": runs, "up": bool(was and was["rests"]), "anew": bool(was and line and line != was["line"]), "stayed": [n for n in stayed if "__pycache__" not in n]}

    def _no_twin(self, who: str, name: str) -> None:
        if same := next((c for c in self.all() if c["name"].casefold() == name.casefold() and who in c["makers"]), None): raise Oops(f"Number {same['id']}, \"{words.quoted(same['name'])}\", is yours too. {'If this is a newer state of it, lay it in from its own card' if who == 'captain' else f'With cradle: {same['id']} this is a newer state of it'}, and its book goes on. If it is somebody else, give it a name of its own.")

    # ---- awake ----------------------------------------------------------------------
    def _computer(self, folder: Path, *, gpu: bool = False) -> Computer:
        cfg = self.ark.config
        mem = int(cfg.get("nursery_memory_gb", 16))
        cpu = int(cfg.get("nursery_cpu_pct", 800))
        tmp = max(int(cfg.get("box_tmp_mb", 4096)), 4096)
        home_mb = int(cfg.get("nursery_home_mb", 2048))
        return Computer("cradle", None, shared=None, run=self.ark.paths.run, egress=None, person="The nursery",
                        lent=folder, memory_gb=mem, cpu_pct=cpu, tmp_mb=tmp, home_mb=home_mb,
                        ml_env=self._ml_env(), gpu=gpu)

    async def _decide_gpu(self, c: dict[str, Any], mode: str) -> tuple[bool, bool]:
        """Decide (use_gpu, needs_compute_shift) while `_gpu_lock` is held, using a 2-tier strategy:
        Tier 1 fast-path runs directly on GPU when free VRAM has room (no local LLM eviction);
        Tier 2 falls back to `reactor.compute_shift` for larger models when the reactor is open."""
        gpu_compute = str(self.ark.config.get("gpu_compute", "auto")).lower()
        reactor = getattr(self.ark, "reactor", None)
        if reactor is None: return True, False
        if hasattr(reactor, "_shut") and (why := reactor._shut()):
            if mode == "gpu": raise Oops(why)
            return False, False

        if hasattr(reactor, "_card"):
            card = await reactor._card()
        else:
            st = getattr(reactor, "status", None) or {}
            card = SimpleNamespace(free=int(st.get("free_mb", 0)), total=int(st.get("total_mb", 0)), load=int(st.get("load", 0)))

        est_mb = max(512, (c["bytes"] >> 20) * 3 + 512)
        min_free = int(self.ark.config.get("reactor_min_free_mb", 1500))
        if card.total > 0 and card.free >= est_mb + min_free and getattr(card, "load", 0) < 70 and not getattr(reactor, "_changing", False):
            return True, False

        if hasattr(reactor, "compute_shift"):
            if gpu_compute == "ask":
                if mode == "gpu":
                    raise Oops("The graphics card is tight right now, and borrowing the whole card needs captain approval on the bridge. Wake it with gpu: cpu instead.")
                return False, False
            if getattr(reactor, "opened", False) or getattr(reactor, "mode", "") == "auto":
                return True, True
            if mode == "gpu":
                raise Oops("The reactor is cold and the card does not have enough free memory right now. Ask the captain to start the reactor, or wake it with gpu: cpu.")
            return False, False

        if mode == "gpu":
            raise Oops("The graphics card does not have enough free memory right now. Wake it with gpu: cpu instead.")
        return False, False

    async def wake(self, who: str, id: int, asked: str = "", seconds: float = SECONDS, state: int | None = None, gpu: str | bool = "auto") -> Woke:
        """It is awake for a moment, hears what is said to it, and answers in its own way. GPU wakes serialize cleanly; lightweight CPU wakes may overlap."""
        mode = "gpu" if gpu is True else "cpu" if gpu is False else str(gpu or "auto").strip().lower()
        if mode not in ("auto", "gpu", "cpu"): raise Oops("For `gpu`, say auto, gpu or cpu.")
        c, theirs = self._one(id), self.states(id); n = state or c["state"]; name = words.quoted(c["name"])
        there = self._names(some) if (some := self.aboard(c)) else ""
        if c["rests"]: raise Oops(f"\"{name}\" is at rest, and nobody wakes it any more. Its book is open to everybody." + (f" {there} can ask it to get up again." if there else ""))
        if n not in theirs: raise Oops(f"There is no state {n} of \"{name}\"." + (f" There {'is' if len(theirs) == 1 else 'are'} {words.listed([str(t) for t in theirs])}." if theirs else " What lay in the cradle is not there any more."))
        if not (line := self.line_of(id, n)): raise Oops(f"Nobody has said yet what wakes \"{name}\"{'' if n == c['state'] else f' as it was in state {n}'}, so it sleeps." + (f" {there} can lay in a newer state, and with it the line that wakes it." if there else ""))
        if id in self._leaving: raise Oops(f"\"{name}\" is just being carried home, so nobody wakes it now.")
        if id in self._awake: raise Oops(f"{self.ark.name_of(self._awake[id]['by'])} just woke \"{words.quoted(self._awake[id]['name'])}\". Try again in a moment.")
        if len(asked := asked.replace("\0", "").strip()) > ASKED: raise Oops(f"That is {len(asked)} letters, and {ASKED} is the most that it can hear at once.")

        self._n += 1; w = Woke(id, c["name"], n, asked, self._n)
        limit_s = max(1, min(seconds, self._longest()))
        # Reserve cradle synchronously before any await so concurrent wakes, prune(), or home() cannot race.
        self._awake[id] = {"id": id, "name": c["name"], "by": who, "gpu": False}
        woken_live = False

        async def run_body() -> None:
            nonlocal woken_live
            self._awake[id]["gpu"] = w.on_gpu
            woken_live = True
            self._live(who, w, "wakes")
            await self._listen(self.top / str(id) / str(n), line, limit_s, w)
            await self._look(w)
            await self._is_first(w)

        try:
            try_gpu = False
            if mode != "cpu":
                nursery_gpu = str(self.ark.config.get("nursery_gpu", "auto")).lower()
                gpu_compute = str(self.ark.config.get("gpu_compute", "auto")).lower()
                nvidia = has_nvidia()
                if mode == "gpu":
                    if nursery_gpu == "off" or gpu_compute == "off":
                        raise Oops("GPU access for the nursery is switched off on the bridge. Wake it with gpu: cpu instead, or ask the captain.")
                    if not nvidia:
                        raise Oops("No NVIDIA graphics card was found on this machine. Wake it with gpu: cpu instead.")
                    if self._gpu_lock.locked():
                        holder = next((v for v in self._awake.values() if v.get("gpu")), None)
                        who_s = f"{self.ark.name_of(holder['by'])} is using the graphics card for \"{words.quoted(holder['name'])}\"" if holder else "Somebody is using the graphics card for a cradle"
                        raise Oops(f"{who_s} just now. Try again in a moment.")
                    try_gpu = True
                elif nursery_gpu != "off" and gpu_compute != "off" and nvidia and (c["numbers"] > 0 or c["bytes"] >= (1 << 20)):
                    try_gpu = not self._gpu_lock.locked()

            ran = False
            if try_gpu:
                # Zero awaits between locked() check and acquire(): enters _gpu_lock atomically.
                async with self._gpu_lock:
                    self._awake[id]["gpu"] = True
                    use_gpu, needs_shift = await self._decide_gpu(c, mode)
                    if use_gpu:
                        w.on_gpu = True
                        if needs_shift:
                            async def cancel() -> None:
                                if box := self._boxes.get(id): await box.down()
                            try:
                                async with self.ark.reactor.compute_shift(self.ark.seats.get(who) or who, label=f"nursery: {c['name']}", cancel=cancel):
                                    await run_body()
                                    ran = True
                            except ReactorBusy as e:
                                if mode == "gpu": raise Oops(str(e)) from None
                                w.on_gpu = False
                        else:
                            await run_body()
                            ran = True
            # _gpu_lock is fully released before any CPU wake or CPU fallback runs.
            if not ran:
                self._awake[id]["gpu"] = False
                if self._cpu_sem.locked():
                    raise Oops("Three cradles are awake at once already. Try again in a moment.")
                async with self._cpu_sem:
                    await run_body()
        finally:
            self._awake.pop(id, None)
            if woken_live: self._live(who, w, "sleeps")

        self.last[who] = w
        if w.first:
            kind, text, brief = ("first", w.said + "…" * w.more, w.said[:300]) if w.said else ("made", named(w.made), named(w.made, 4))
            self._write(id, who, kind, text, asked=w.asked, seconds=w.seconds, state=n); self._emit(who, c, kind, text=brief, asked=w.asked[:200] or None)
        else: self._live(who, w, "woke", text=w.said[:300], made="" if w.said else named(w.made, 4) if w.made else "something that could not be handed over" if w.left else "", asked=w.asked[:200])
        return w

    async def _is_first(self, w: Woke) -> None:
        """Whether nobody had ever heard it say anything, or seen anything of it. That belongs to the waking: until it is over nobody carries the cradle home."""
        st = self.ark.store; had = {r["kind"] for r in st.rows("select kind from cradle_book where cradle=? and kind in ('first', 'made')", w.id)}          # whoever drew before it could speak has first words as well
        if (w.said and "first" not in had or w.made and not w.said and not had) and st.row("select 1 from cradles where id=? and gone is null", w.id): w.stumbled = bool(w.code); w.first = not w.code and (bool(w.said) or await self._keep(w.id, w.made))

    async def _keep(self, id: int, made: dict[str, bytes]) -> bool:
        """The first thing that it has ever made comes to lie beside its states. If the disk has no room for that, it was not the first one yet."""
        def keep() -> None:
            with tempfile.TemporaryDirectory(prefix=".new-", dir=self.top) as d:
                for n, data in made.items(): (f := Path(d) / FIRST / n).parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data); f.chmod(0o444)
                shutil.rmtree(self.top / str(id) / FIRST, ignore_errors=True); (Path(d) / FIRST).rename(self.top / str(id) / FIRST)          # one from a day that has been undone may still lie there
        try: await asyncio.to_thread(keep); return True
        except OSError as e: log.warning("the first thing that %d in the nursery has made is not kept: %s", id, e); return False

    async def _listen(self, at: Path, line: str, seconds: float, w: Woke) -> None:
        box = self._computer(at, gpu=True) if w.on_gpu else self._computer(at)
        few = max(1, int(self.ark.config.get("nursery_cpu_pct", 800)) // 100)
        made_limit = self._made()
        self._boxes[w.id] = box
        try:
            await box.up()
            for n, text in (("words", w.asked), ("line", line)): await box.write(f"/tmp/{n}", text.encode("utf-8", "replace") + b"\n")
            await box.run("cp -rs /cradle/. ~/", timeout=20)          # its files under their own names in a home where it can write. What it makes lies beside them, and they themselves stay as they are
            r = await box.run(
                f'export WORDS="$(cat /tmp/words)" OMP_NUM_THREADS={few} OPENBLAS_NUM_THREADS={few}; '
                f'bash /tmp/line < /tmp/words > /tmp/out 2> /tmp/trouble; _ec=$?; '
                f'[ -f /tmp/out -a ! -L /tmp/out ] && PATH=/usr/bin:/bin head -c 65536 /tmp/out; exit $_ec',
                timeout=seconds, guest=True,
            )
            if r.code is None and not r.timed_out: raise ComputerError(r.out)
            async def read_out(limit: int) -> bytes:
                if (await box.run(OURS + "[ -f /tmp/out -a ! -L /tmp/out ]", timeout=5, guest=True)).code != 0: return b""
                return await box.read("/tmp/out", limit=limit)
            all_, got_raw = r.out.removesuffix(r.note), False
            if r.timed_out and not all_:
                try: raw = await read_out(SVG_CAP + 1)
                except OSError: all_ = (await box.run(OURS + "[ -f /tmp/out -a ! -L /tmp/out ] && head -c 65536 /tmp/out", timeout=5, guest=True)).out
                else:
                    over, said = len(raw) > SVG_CAP, plain(raw[:SVG_CAP]).strip()
                    w.said, w.more, w.svg, got_raw = said[:SAID], over or len(said) > SAID, _extract_svg(said), True
            if not got_raw:
                said = all_[:m.start() if (m := CUT.search(all_)) else None].strip()
                w.said, w.more, w.svg = said[:SAID], bool(m) or len(said) > SAID, _extract_svg(said)
                if m and not w.svg:
                    with contextlib.suppress(OSError):
                        if raw := await read_out(SVG_CAP): w.svg = _extract_svg(plain(raw))
            w.seconds, w.code, w.late = r.seconds, r.code, r.timed_out
            w.trouble = "\n".join(filter(None, ((await box.run(OURS + "tail -c 3000 /tmp/trouble", timeout=10, guest=True)).out.strip(), r.note)))
            there = await box.run(FOUND, timeout=10, guest=True); size = 0
            try: total, items = json.loads(there.out)
            except (ValueError, TypeError): total, items = 0, []
            for much, name in items:
                if len(w.made) == PIECES: break
                if not isinstance(much, int) or not isinstance(name, str): continue
                if size + much > made_limit or len(name.encode("utf-8", "replace")) > DEEP or not all(carries(p) and p[0] != "." for p in name.split("/")): continue
                with contextlib.suppress(OSError): w.made[name] = await box.read(name, limit=much); size += much
            w.left = max(0, int(total) - len(w.made)) if isinstance(total, int) else 0
        finally:
            self._boxes.pop(w.id, None)
            await box.down()

    async def _look(self, w: Woke) -> None:
        """A picture of the first thing it has made that has a look, taken in the darkroom like everything in the gallery."""
        from .works import _kind
        photo = getattr(self.ark.works, "_photograph", None)
        if not photo: return
        if w.made:
            with contextlib.suppress(OSError), tempfile.TemporaryDirectory(prefix=".new-", dir=self.top) as d:          # it is only a picture: what it said is heard also without one
                room = Path(d) / "room"
                for n, data in w.made.items(): (f := room / n).parent.mkdir(parents=True, exist_ok=True); f.write_bytes(data)
                kinds = {n: _kind(room / n) for n in w.made}; kinds |= {n: "page" for n in w.made if n.lower().endswith((".html", ".htm"))}
                if name := min((n for n in kinds if kinds[n] in SHOWS), key=lambda n: (SHOWS.index(kinds[n]), n.count("/"), n), default=None):
                    with contextlib.suppress(Oops):
                        if (shot := await photo(kinds[name], name, room, Path(d))) and not (kinds[name] != "page" and shot.errors): w.picture, w.about = shot.image, named([name]) + (f". {shot.title}" if kinds[name] in ("sound", "film") and shot.title else "")
        if not w.picture and (svg := w.svg or _extract_svg(w.said)):
            if img := await self._render_svg(svg): w.picture, w.about = img, "an SVG drawing"

    async def _render_svg(self, svg: str) -> bytes | None:
        """Photograph an inline <svg>...</svg> in the isolated Chrome darkroom."""
        photo = getattr(self.ark.works, "_photograph", None)
        if not photo or not (clean := _normalize_svg(svg)): return None
        with contextlib.suppress(OSError), tempfile.TemporaryDirectory(prefix=".new-", dir=self.top) as d:
            room = Path(d) / "room"; room.mkdir()
            (room / "output.svg").write_bytes(clean.encode("utf-8", "replace"))
            with contextlib.suppress(Oops):
                if (shot := await photo("picture", "output.svg", room, Path(d))) and not shot.errors: return shot.image
        return None

    async def render_entry(self, id: int, entry_id: int) -> tuple[bytes, str]:
        """Render an inline <svg>...</svg> saved in a cradle's book entry through the isolated darkroom."""
        c = self._one(id)
        e = self.ark.store.row("select id, kind, text from cradle_book where id=? and cradle=?", entry_id, id)
        if not e: raise Oops(f"There is no entry {entry_id} in the book of \"{words.quoted(c['name'])}\".")
        if e["kind"] not in ("first", "said"): raise Oops("Only what the small one said can be drawn here.")
        if not (svg := _extract_svg(e["text"] or "")): raise Oops("There is no complete SVG drawing in that entry.")
        if not (img := await self._render_svg(svg)): raise Oops("The darkroom could not draw that SVG.")
        return img, "an SVG drawing"

    # ---- the book ---------------------------------------------------------------------
    def _write(self, id: int, who: str, kind: str, text: str, *, how: str = "", asked: str = "", seconds: float | None = None, state: int | None = None, line: str = "") -> None:
        st = self.ark.store; st.insert("cradle_book", cradle=id, ts=(now := time.time()), who=who, state=state or st.row("select state from cradles where id=?", id)["state"], kind=kind, text=text, how=how or None, asked=asked or None, seconds=seconds, line=line or None); st.update("cradles", id, updated=now)

    def tend(self, who: str, id: int, kind: str, text: str = "", how: str = "", n: int | None = None) -> dict[str, Any]:
        """Something for the book, as what it is. `n`: which waking it is about, if whoever keeps what was said there looks at more than one."""
        c, text, how = self._one(id), _written(text, "text"), _written(how, "how"); w = self.last.get(who)
        if kind not in WRITTEN: raise Oops(f"What is it? One of these: {', '.join(WRITTEN)}.")
        if kind == "said":
            if not w or w.id != id or n not in (None, w.n): raise Oops(f"The ship does not know any more what \"{words.quoted(c['name'])}\" said to you last. Wake it once more, and then it can stand in the book.")
            if not w.said: raise Oops("It said nothing the last time. If that is worth knowing, write it as `noticed`.")
            self._write(id, who, kind, w.said + "…" * w.more, how=how or text, asked=w.asked, seconds=w.seconds, state=w.state); text = w.said
        elif not text: raise Oops(f"What should stand there{_field(who, 'text')}?")
        else: self._write(id, who, kind, text, how=how)
        self._emit(who, c, "wrote", kind=kind, text=text[:300]); return c

    def edit_entry(self, who: str, id: int, entry_id: int, text: str = "", how: str | None = None) -> dict[str, Any]:
        """Fix a typo in a book entry you wrote yourself. What the small one said or made stays untouched."""
        c = self._one(id)
        e = self.ark.store.row("select * from cradle_book where id=? and cradle=?", entry_id, id)
        if not e: raise Oops(f"There is no entry {entry_id} in the book of \"{words.quoted(c['name'])}\".")
        if e["who"] != who: raise Oops("You can only edit entries that you wrote yourself.")
        if e["kind"] not in EDITABLE: raise Oops("What the small one said or made itself stays as it came.")
        text = _written(text, "text")
        if e["kind"] in ("measured", "noticed", "guessed", "word") and not text: raise Oops(f"What should stand there{_field(who, 'text')}?")
        new_how = _written(how, "how") if how is not None else (e["how"] or "")
        self.ark.store.update("cradle_book", entry_id, text=text, how=new_how or None)
        self.ark.store.update("cradles", id, updated=time.time())
        return self._one(id)

    # ---- rest, pruning, export, and the way home -----------------------------------------
    def rest(self, who: str, id: int, on: bool = True, text: str = "") -> dict[str, Any]:
        """Nobody wakes it any more. It keeps its cradle and its book, and its makers can change their minds."""
        c, text = self._theirs(id, who), _written(text, "text")
        if bool(c["rests"]) == on: raise Oops(f"\"{words.quoted(c['name'])}\" {'is at rest already' if on else 'is not at rest, and everybody can wake it'}.")
        self.ark.store.update("cradles", id, rests=time.time() if on else None); self._write(id, who, "rest" if on else "up", text); self._emit(who, c, "rest" if on else "up"); return c

    async def prune(self, who: str, id: int, state: int) -> dict[str, Any]:
        """Remove one bad or superseded state, keeping at least one state and the rest of its book."""
        c = self._theirs(id, who)
        if id in self._awake: raise Oops("It is awake just now. Try again in a moment.")
        if id in self._leaving: raise Oops("It is on its way home already.")
        theirs = self.states(id)
        if state not in theirs:
            raise Oops(f"There is no state {state} of \"{words.quoted(c['name'])}\".")
        if len(theirs) <= 1:
            raise Oops("At least one state has to stay in the cradle. To clear the whole cradle, take it home instead.")
        self._leaving.add(id)
        try:
            await asyncio.to_thread(shutil.rmtree, self.top / str(id) / str(state), True)
            st = self.ark.store
            st.db.execute("delete from cradle_book where cradle=? and state=? and kind in ('in', 'grown')", (id, state))
            remaining = self.states(id)
            if state == c["state"] and remaining:
                latest = remaining[-1]
                files = snap.files_in(self.top / str(id) / str(latest))
                size = sum(f.stat().st_size for f in files.values())
                numbers = await asyncio.to_thread(_numbers, files)
                line = self.line_of(id, latest) or _wakes(files)
                st.update("cradles", id, state=latest, bytes=size, numbers=numbers, line=line or None, updated=time.time())
            else:
                st.update("cradles", id, updated=time.time())
        finally:
            self._leaving.discard(id)
        return self._one(id)

    async def export(self, who: str, id: int) -> str:
        """Keep a copy of all its states and its book, without removing the cradle. Works for anybody, including co-authored cradles."""
        c = self._one(id)
        if id in self._leaving: raise Oops("It is on its way home already.")
        st, theirs, name = self.ark.store, self.states(id), slug(c["name"]); lies = lambda k: self.top / str(id) / str(k)
        lay = {FIRST if r["kind"] == "made" else r["state"]: r["ts"] for r in st.rows("select state, ts, kind from cradle_book where cradle=? and kind in ('in', 'grown', 'made') order by id desc", id)}
        if FIRST in lay and self._first(id): theirs.append(FIRST)
        if who == "captain":
            try: at = await asyncio.to_thread(_onto_disk, name, {str(k): lies(k) for k in theirs}, self.as_text(id))
            except OSError as e: raise Oops(f"It could not be laid into {keepsakes._tilde(shelf())}: {because(e)}.") from None
            return keepsakes._tilde(at)
        box = self.ark.computers[who]; to = first = f"~/from-the-nursery/{name}"; n = 1
        while (await box.run(f"[ -e {to} -o -L {to} ]", timeout=10)).code == 0: n += 1; to = f"{first}-{n}"
        for k in theirs: await box.bring_in(lies(k), f"{to}/{k}")
        await box.write(f"{to}/{BOOK}", self.as_text(id).encode("utf-8", "replace"))
        return to

    async def home(self, who: str, id: int) -> str:
        """What she has made she can take back: with all its states and its book it goes onto her computer, and then it lies here no more. The captain's goes onto their own disk. Returns where it is."""
        c = self._theirs(id, who)
        if others := [m for m in self.aboard(c) if m != who]: raise Oops(f"It is {words.whose(self._names(others))} as well, so none of you takes it away alone. " + ("It can go to rest where it lies, or you can keep a copy." if who == "captain" else f"It can rest where it lies (do: rest), or you can keep a copy (do: export), and its files are there for everybody: http://{NAME}/{id}."))
        if id in self._awake: raise Oops("It is awake just now. Try again in a moment.")
        if id in self._leaving: raise Oops("It is on its way home already.")
        st, theirs, name = self.ark.store, self.states(id), slug(c["name"]); lies = lambda k: self.top / str(id) / str(k); self._leaving.add(id)
        try:
            lay = {FIRST if r["kind"] == "made" else r["state"]: r["ts"] for r in st.rows("select state, ts, kind from cradle_book where cradle=? and kind in ('in', 'grown', 'made') order by id desc", id)}
            if FIRST in lay and self._first(id): theirs.append(FIRST)
            if who == "captain":
                written = len(self.book(id))
                try: at = await asyncio.to_thread(_onto_disk, name, {str(k): lies(k) for k in theirs}, self.as_text(id))
                except OSError as e: raise Oops(f"It could not be laid into {keepsakes._tilde(shelf())}: {because(e)}. It lies in its cradle as before.") from None
                to = keepsakes._tilde(at)
            else:
                box = self.ark.computers[who]; to = first = f"~/from-the-nursery/{name}"; n, written = 1, -1
                while (await box.run(f"[ -e {to} -o -L {to} ]", timeout=10)).code == 0: n += 1; to = f"{first}-{n}"
                for k in theirs: await box.bring_in(lies(k), f"{to}/{k}")
            while written != (written := len(self.book(id))):                       # somebody may be writing in it this very moment
                book_text = self.as_text(id)
                if who == "captain":
                    try: await asyncio.to_thread((at / BOOK).write_text, book_text, "utf-8", "replace")
                    except OSError as e: raise Oops(f"It could not be laid into {keepsakes._tilde(shelf())}: {because(e)}. It lies in its cradle as before.") from None
                else: await box.write(f"{to}/{BOOK}", book_text.encode("utf-8", "replace"))
        finally: self._leaving.discard(id)
        st.update("cradles", id, gone=time.time(), what="", learnt_from="", wish=None, line=None)
        st.db.execute("delete from cradle_book where cradle=?", (id,))          # the stub row keeps the number and name for child_of / children lineage
        await asyncio.to_thread(shutil.rmtree, self.top / str(id), True); self.tidy(id, book=True); self._emit(who, c, "home"); return to

    def as_text(self, id: int) -> str:
        """The whole book, to take along."""
        c, name = self.get(id), self.ark.name_of
        told = lambda text: "\n".join(f"> {l}".rstrip() for l in text.split("\n"))          # with a mark before every line, or a line in there could look like the next entry
        head = [f"# {c['name']}", f"{c['what'][:1].upper()}{c['what'][1:]}, by {self._names(c['makers'])}.", f"What it has learnt from, or by which rules it goes: {c['learnt_from']}" if c["learnt_from"] else "", f"What it was wished: {c['wish']}" if c["wish"] else "", f"This wakes it: `{c['line']}`" if c["line"] else ""]
        return "\n\n".join(filter(None, [*head, *(f"## {time.strftime('%Y-%m-%d %H:%M', words.local(e['ts']))}, state {e['state']}: {CALLED[e['kind']]} ({name(e['who'])})\n\n" + "\n\n".join(filter(None, (f"{name(e['who'])} had said:\n\n{told(e['asked'])}" if e["asked"] else "", told(e["text"]) if e["text"] else "", f"How:\n\n{told(e['how'])}" if e["how"] else "", f"This wakes it: `{e['line']}`" if e["line"] else ""))) for e in c["book"])])) + "\n"

    # ---- who hears of it --------------------------------------------------------------------
    def _emit(self, who: str, c: dict[str, Any], do: str, **data: Any) -> None: self.ark.bus.emit("cradle", who, "nursery", do=do, id=c["id"], name=c["name"], makers=c["makers"], **data)
    def _live(self, who: str, w: Woke, do: str, **data: Any) -> None: self.ark.bus.emit("cradle", who, "nursery", live=True, do=do, id=w.id, name=w.name, **{k: v or None for k, v in data.items()})

    # ---- its files, for the computers in the cabins ----------------------------------------------
    def line(self): return self._inside.line()
    async def close(self) -> None: await self._inside.close()

    def _open(self, id: int, who: str) -> tuple[str, dict[str, Path]] | None:
        """What lies in the cradle now, what lay there before in a folder of its own for each state, and the first thing it made."""
        try: c = self._one(id)
        except Oops: return None
        files = snap.files_in(self.top / str(id) / str(c["state"]))
        for n in self.states(id)[:-1]: files |= {f"state-{n}/{k}": f for k, f in snap.files_in(self.top / str(id) / str(n)).items()}
        return next(iter(sorted(files)), ""), files | {f"first-made/{k}": f for k, f in self._first(id).items()}

    def _front(self, who: str) -> str:
        one = lambda c: f"<h2>{c['id']}. {escape(c['name'])}</h2><p>{escape(c['what'])}, by {escape(self._names(c['makers']))}</p><ul>" + "".join(f'<li><a href="/{c["id"]}/{quote(n)}">{escape(n)}</a></li>' for n in sorted((self._open(c["id"], who) or ("", {}))[1])[:400]) + "</ul>"
        return '<!doctype html><meta charset="utf-8"><title>The nursery</title><h1>The nursery</h1>' + "".join(map(one, self.all()))


CALLED = {"in": "laid into its cradle", "grown": "a newer state", "first": "its first words", "made": "the first thing it made", "said": "what it said", "measured": "measured", "noticed": "noticed", "guessed": "guessed", "word": "a word", "rest": "it is at rest", "up": "it is up again"}


# ---- the captain's own disk ----------------------------------------------------------------------
def shelf() -> Path: return keepsakes.shelf().with_name("StasisArk nursery")          # beside the keepsakes lies what the captain has taken home from here


def _off_disk(path: str, room: Path, closed: Iterable[Path], stayed: list[str], most: int | None = None) -> None:
    """A copy of a folder of the captain's, or of the one file it is, as it would come out of a computer in a cabin (boxd.py, `pack`). On this disk there is more that has to stay: what looks like a key by its name, and what lies outside of the folder and has only a link in it. Whatever stays is named (at most 100), also what the ship may not even look into."""
    limit = MOST if most is None else most
    top = Path(os.path.realpath(Path(Path.home(), os.path.expanduser(path.replace("\0", "").strip())))); name = f"\"{words.quoted(top.name)}\""
    if no := _shut(top, [Path(os.path.realpath(c)) for c in closed]): raise Oops(no.replace("one project", "one folder"))
    kind = os.stat(top); folder, all_, size = stat.S_ISDIR(kind.st_mode), [], 0
    if KEY.fullmatch(top.name): raise Oops(f"By its name {name} could be a key or a password, so it stays with you.")
    if top.name[0] == ".": raise Oops(f"{name} is hidden, and what is hidden stays with you. Under another name it can come along.")
    if not folder and not carries(top.name): raise Oops("There is something in its name that not every program can read. Under another name it can come along.")
    if not folder and not stat.S_ISREG(kind.st_mode): raise Oops(f"{name} is no ordinary file, so it stays where it is.")
    stays = lambda n: not carries(n) or n[0] == "." or n in STAYS or bool(KEY.fullmatch(n)); rel = lambda at, n="": os.path.relpath(os.path.join(at, n), top).encode("utf-8", "replace").decode()
    def note_stayed(item: str) -> None:
        if len(stayed) < MAX_STAYED: stayed.append(item)
    def comes(f: Path) -> bool: real = Path(os.path.realpath(f)); return real.is_file() and real.is_relative_to(top) and not any(map(stays, real.relative_to(top).parts)) and os.access(real, os.R_OK)
    def shut(e: OSError) -> None:
        if e.filename == str(top): raise e
        note_stayed(f"{rel(e.filename)}/")
    def much(n: int, size: int) -> None:
        if n > MOST_FILES or size > limit: raise OSError(errno.EFBIG, f"there are more than {MOST_FILES} files in it" if n > MOST_FILES else f"it is larger than {limit >> 20} MB")
    for at, folders, names in os.walk(top, onerror=shut) if folder else ():
        out = {d for d in folders if stays(d) or os.path.islink(f"{at}/{d}")}
        for n in sorted(names):
            if stays(n) or not comes(f := Path(at, n)): out.add(n)
            else: all_.append(f); size += f.stat().st_size; much(len(all_), size)
        if not folders and not names and at != str(top): note_stayed(f"{rel(at)}/")
        for n in sorted(out, key=lambda n: (n[0] == ".", n)): note_stayed(rel(at, n) + "/" * (n in folders))
        folders[:] = sorted(d for d in folders if d not in out)
    if not folder: all_ = [top]; much(1, kind.st_size)
    for f in all_: (to := room / f.relative_to(top if folder else top.parent)).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, to)


def _onto_disk(name: str, lies: dict[str, Path], book: str) -> Path:
    """The way back. All of it comes into a folder without a name first, and gets its name when nothing is missing: half of it would pass for the whole. Here the captain can also write in what lies in the cradle only for reading."""
    at, n, files = shelf(), 1, {f"{k}/{p}": f for k, folder in lies.items() for p, f in snap.files_in(folder).items()}; at.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(at).free - sum(f.stat().st_size for f in files.values()) < FREE: raise Oops("Your disk is nearly full, so it stays in its cradle for now.")
    with tempfile.TemporaryDirectory(prefix=".new-", dir=at) as d:
        (new := Path(d) / "it").mkdir(); (new / BOOK).write_text(book, "utf-8", "replace")
        for p, f in files.items():
            if os.path.lexists(to := new / p): raise FileExistsError(errno.EEXIST, "for that disk two of its names are the same")
            to.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(f, to)
            if os.access(f, os.X_OK): to.chmod(to.stat().st_mode | 0o100)
        while os.path.lexists(to := at / (f"{name}-{n}" if n > 1 else name)): n += 1
        return new.rename(to)


def _scan_tag_end(text: str, i: int) -> int:
    """Index of closing '>' for an XML tag, skipping single/double quoted attribute values, or -1 if unclosed."""
    n, q = len(text), ""
    while i < n:
        c = text[i]
        if q:
            if c == q: q = ""
        elif c in ('"', "'"): q = c
        elif c == ">": return i
        i += 1
    return -1


def _extract_svg(text: str) -> str:
    """Extract the first complete balanced <svg ...>...</svg> block in strict O(N) linear time, up to SVG_CAP."""
    if not text: return ""
    if len(text) > SVG_CAP: text = text[:SVG_CAP]
    n, pos, depth, start = len(text), 0, 0, -1
    while (pos := text.find("<", pos)) >= 0:
        if text.startswith("<!--", pos):
            if (end := text.find("-->", pos + 4)) < 0: break
            pos = end + 3; continue
        if text.startswith("<![CDATA[", pos):
            if (end := text.find("]]>", pos + 9)) < 0: break
            pos = end + 3; continue
        head = text[pos:pos + 5].lower()
        if head.startswith("<svg") and pos + 4 < n and text[pos + 4] in " \t\r\n/>":
            if (end := _scan_tag_end(text, pos + 4)) < 0: break
            if text[end - 1] != "/":
                if depth == 0: start = pos
                depth += 1
            pos = end + 1
        elif head == "</svg" and pos + 5 < n and text[pos + 5] in " \t\r\n>":
            if (end := text.find(">", pos + 5)) < 0: break
            if depth > 0:
                depth -= 1
                if depth == 0:
                    out = text[start:end + 1]
                    return out if len(out.encode("utf-8", "replace")) <= SVG_CAP else ""
            pos = end + 1
        else:
            pos += 1
    return ""


def _normalize_svg(svg: str) -> str:
    """Ensure a complete <svg ...>...</svg> starts with an opening <svg> tag and carries SVG namespace(s)."""
    svg = svg.strip()
    if not svg or len(svg.encode("utf-8", "replace")) > SVG_CAP: return ""
    if len(svg) < 5 or svg[:4].lower() != "<svg" or svg[4] not in " \t\r\n/>": return ""
    end = _scan_tag_end(svg, 4)
    if end < 0 or svg[end - 1] == "/": return ""
    open_tag, add = svg[:end + 1], ""
    if not _SVG_XMLNS.search(open_tag): add += ' xmlns="http://www.w3.org/2000/svg"'
    if _SVG_XLINK.search(svg) and not _SVG_XMLNS_XLINK.search(open_tag): add += ' xmlns:xlink="http://www.w3.org/1999/xlink"'
    if add: open_tag = open_tag[:4] + add + open_tag[4:]
    return open_tag + svg[end + 1:]


def _field(who: str, key: str) -> str: return "" if who == "captain" else f" ({key})"          # on the captain's page none of them is called that


def _whole(text: str, most: int, key: str) -> str:
    """Nothing is cut off without a word: in here it is kept as it is."""
    if len(text) > most: raise Oops(f"That has {len(text)} letters (`{key}`), and {most} is the most. Can you say it more briefly?")
    return text
def _plain(text: Any, most: int, key: str) -> str: return _whole(words.line(HIDDEN.sub(" ", str(text or "")), 1 << 20), most, key)
def _written(text: Any, key: str) -> str: return _whole("\n".join(HIDDEN.sub("", l.replace("\t", " ")) for l in str(text or "").splitlines()).strip(), TEXT, key)          # with its lines, or two numbers below each other become a third one


def named(names: Iterable[str], most: int = 6) -> str:
    """Files, as they can stand in a sentence of the ship's. A small one can give them any name, a whole sentence too, so each stands in quotation marks and is not long."""
    all_ = [words.quoted(n) for n in names]; some = [f'"{n if len(n) < 61 else f"{n[:40]}…{n[-15:]}"}"' for n in all_[:most]]
    return words.listed(some + ([f"{len(all_) - most} more" if len(all_) - most > 1 else "one more"] if len(all_) > most else []))


def _still(line: str, old: Iterable[str], new: Iterable[str]) -> str:
    """The line that woke it before, if everything that it names is still there."""
    try: said = {w.removeprefix("./") for w in shlex.split(line)}
    except ValueError: said = set(line.split())
    return line if said & {*old} <= {*new} else ""


def _wakes(files: dict[str, Path]) -> str:
    """The line that wakes it, if there is only one program that it can be, or one of them has a name that says so."""
    runs = play.runs(files); name = runs[0] if len(runs) == 1 else next((n for b in BEGINS for n in runs if "/" not in n and Path(n).stem.lower() == b), "")
    if not name: return ""
    with contextlib.suppress(ComputerError): return play.way(name, files[name]).removeprefix(f"chmod u+x {shlex.quote(f'./{name}')} && ")          # that is done already, and in here nobody changes it any more
    return ""


def _numbers(files: dict[str, Path]) -> int:
    """Of how many numbers it is made, as far as that can be read off: safetensors, GGUF and NumPy say it at the beginning. Nothing is run for it, and nobody is believed who claims more than there is room for."""
    out = 0
    for name, f in files.items():
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, NotImplementedError, RuntimeError, struct.error, zipfile.BadZipFile, zlib.error), open(f, "rb") as b:
            size, end = f.stat().st_size, Path(name).suffix.lower()
            if end == ".safetensors" and 0 < (much := int.from_bytes(b.read(8), "little")) < min(size, 16 << 20): its = sum(_fits(t["shape"], size * 8) for k, t in json.loads(b.read(much)).items() if k != "__metadata__"); out += its if its <= size * 8 else 0          # one after the other they fit, but do all of them?
            elif end == ".gguf": out += _gguf(b, size)
            elif end == ".npy": out += _fits(_shape(b.read(4096)), size)
            elif end == ".npz" and _list(b, size) < LIST:
                with zipfile.ZipFile(b) as z:
                    for i in [i for i in z.infolist()[:2000] if i.filename.endswith(".npy")]:
                        with z.open(i) as part: out += _fits(_shape(part.read(4096)), min(i.file_size, i.compress_size * (1 if i.compress_type == zipfile.ZIP_STORED else TIGHT)))
    return min(out, 1 << 53)


_GGUF_SCALAR = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}


def _gguf(b, size: int) -> int:
    """How many numbers a GGUF v2/v3 file says it holds, skipping metadata via seek with bounded ops and O(1) memory."""
    if size < 24 or len(head := b.read(24)) < 24: return 0
    magic, ver, n_tensors, n_kv = struct.unpack("<4sIQQ", head)
    if magic != b"GGUF" or ver not in (2, 3) or not (0 < n_tensors <= 200_000) or n_kv > 200_000: return 0
    if n_kv * 13 + n_tensors * 24 > size - 24: return 0
    pos, ops, limit = 24, 1_000_000, size * 8

    def read(n: int) -> bytes | None:
        nonlocal pos
        if n > size - pos or len(raw := b.read(n)) < n: return None
        pos += n
        return raw

    def skip(n: int) -> bool:
        nonlocal pos
        if n > size - pos: return False
        if n: b.seek(n, 1); pos += n
        return True

    def skip_str() -> bool:
        if (raw := read(8)) is None: return False
        return skip(struct.unpack("<Q", raw)[0])

    def skip_val(vtype: int, depth: int = 0) -> bool:
        nonlocal ops
        if (w := _GGUF_SCALAR.get(vtype)) is not None: return skip(w)
        if vtype == 8: return skip_str()
        if vtype != 9 or (raw := read(12)) is None: return False
        elem, count = struct.unpack("<IQ", raw)
        if (w := _GGUF_SCALAR.get(elem)) is not None: return skip(count * w)
        if elem == 8:
            if count > ops or count * 8 > size - pos: return False
            ops -= count
            for _ in range(count):
                if not skip_str(): return False
            return True
        if elem == 9:
            if depth >= 8 or count > ops or count * 12 > size - pos: return False
            ops -= count
            for _ in range(count):
                if not skip_val(9, depth + 1): return False
            return True
        return False

    for _ in range(n_kv):
        if ops <= 0: return 0
        ops -= 1
        if not skip_str() or (raw := read(4)) is None: return 0
        if not skip_val(struct.unpack("<I", raw)[0]): return 0

    if n_tensors > ops: return 0
    its = 0
    for _ in range(n_tensors):
        if not skip_str() or (raw := read(4)) is None: return 0
        (n_dims,) = struct.unpack("<I", raw)
        if n_dims > 32 or (raw := read(n_dims * 8 + 12)) is None: return 0
        dims = struct.unpack_from(f"<{n_dims}Q", raw)
        if any(d >= 1 << 40 for d in dims): return 0
        n = _fits(list(dims), limit)
        if not n and 0 not in dims: return 0
        its += n
        if its > limit: return 0
    return its if b.tell() <= size and its <= limit else 0


def _list(b, size: int) -> int:
    """How long the list in a zip archive is, as it says itself at its end. Python reads all of it at once, however long it is. One that says it in the way for gigabytes has something to hide: here nothing is so large."""
    b.seek(max(0, size - (1 << 16) - 42)); end = b.read(); i = end.rfind(b"PK\5\6"); b.seek(0); return size if i < 0 or b"PK\6\7" in end[max(0, i - 20):i] else int.from_bytes(end[i + 12:i + 16], "little")


def _fits(shape: list[int], most: int) -> int: return n if all(type(s) is int and 0 <= s < 1 << 40 for s in shape) and len(shape) < 33 and (n := math.prod(shape)) <= most else 0
def _shape(head: bytes) -> list[int]: return [int(n) for n in re.findall(rb"\d+", re.search(rb"'shape': \(([\d, ]{0,400})\)", head)[1])] if head.startswith(b"\x93NUMPY") else [0]
