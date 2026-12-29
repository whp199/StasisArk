"""The captain's own folders, open to the girls the captain names, and the pull requests.

What git does is harbour.py's. This is what the rest of the ship knows about it: which folder is open to whom, who
has proposed what, what was said about it, and who hears of it.

Nothing of the captain's is ever put into a girl's computer so that she could write to it. A project with git is at
http://git.ark/<name> for her: she clones it, pushes a branch of her own, and asks. A folder without git she gets as
a copy to read, at /ark/captain/<name>, without what looks like a secret.

A sister's project in /ark/shared/projects can be asked for in the same way. The git in there is the girls' own, so
it runs on their computers and never out here (tools/pulls.py). The ship only remembers who asked whom.

And one repository is the ship's own: the Life Boat (lifeboat.py), from where things go out into the world. It lies in the
harbour like a project of the captain's, but it is open to everybody, and the senior crew takes things in there.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shlex
import shutil
import stat
import sys
import tempfile
import threading
import time
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Iterable

from . import words
from .bus import HALF as BROKEN
from .egress import Aboard
from .endpoints import SERVERS
from .harbour import GOOD, HIDDEN, HUGE, RIGHTS, SECRET as KNOWN, Berth, Harbour, NotNow, Taken, survey
from .paths import BROWSERS, PACKAGE
from .reactor import _env
from .stasis import CACHES, REGROWS, _Walk, because, lay

log = logging.getLogger("ark.given")
HOST = "git.ark"
MOST_FILES, MOST_BYTES = 20_000, 1 << 30            # of a folder without git, because everybody gets a copy
LOOKS_AGAIN = 60                                    # seconds between two looks at a folder without git
READS = 20                                          # seconds that such a look waits for one of them to be read
LEFT = re.compile(r"draft|coming|going|gone\.\d+")    # what a copy that was cut off leaves beside its place
MANY = 20                                            # files that a request takes away or empties: then the captain looks at it first
LISTED = "id, given, project, name, who, whom, word, title, branch, state, decided, taken, ts, updated, pushed, seen, files, plus, minus"          # a list does without the changes themselves, which can be 50 KB each
HALF = "gone is not null and slug not like '%~%'"     # a project that is only being opened. One that was closed has given its name back
MAY = {"look": "look at it", "propose": "propose changes", "commit": "propose changes and take them in"}
SECRET = re.compile(KNOWN.pattern + r"|\.env(\..*)?|.*\.(pem|key|p12|pfx|kdbx|keystore|jks|ovpn)|id_(rsa|dsa|ecdsa|ed25519).*|.*(credential|secret|password|passwd|token|(api|access|private)[-_ ]?key).*\.(json|txt|toml|ya?ml|ini|cfg|csv|md)|\.?netrc|\.pgpass|\.npmrc|\.pypirc|\.git-credentials|or-key|.*_token", re.I)
NO = {"declined": ("said no to something in it", "said no to this branch"), "undone": ("undone something in it", "undone something from this branch")}          # what a no of the captain's is about: a commit that is in there, or only the branch
LESS = {"look": "only look at it now", "propose": "propose changes now, but not take them in yourself any more"}          # after there was more


CALLED = ("claude", "codex", "agy", "ffmpeg", "ffprobe", "yt-dlp", "git", "bwrap", "nice", "sh", "node", "python3", "nvidia-smi", "lms", "ssh", "rsync", "colab", "gh", *BROWSERS, "xdg-open", "open")          # programs that this ship starts by their names alone


def _ways(p: str | Path) -> tuple[str, ...]:
    """Where it lies, and every place that a link on the way leads to. Whoever can change one of them can change what starts."""
    at = os.path.abspath(p); ways, here, rest, links = {at: None}, "/", at.split("/")[::-1], 0
    while rest:
        if (n := rest.pop()) in ("", "."): continue
        if n == "..": here = os.path.dirname(here); continue
        try: to = os.readlink(at := os.path.join(here, n))
        except (OSError, ValueError): here = at; continue                               # no link, or nothing there
        if (links := links + 1) > 40: break                                         # in a circle
        ways[at] = None; here = "/" if to.startswith("/") else here; rest += to.split("/")[::-1]
    return *ways, here


def _near(at: str) -> str:
    """If it lies in a project, its folder and all that is in there. Anywhere else it says nothing about its neighbours."""
    at, home = at if os.path.isdir(at) else os.path.dirname(at), str(Path.home())
    return f"{at}/" if any(os.path.lexists(a / ".git") for a in (Path(at), *Path(at).parents) if str(a) != home) else f"{at}/\0"


def _read(line: str) -> list[str]:
    """A line as a shell reads it, one time."""
    lex = shlex.shlex(line, posix=True, punctuation_chars=True); lex.whitespace_split = True; lex.commenters = ""
    try: return list(lex)
    except ValueError: return line.split()                                          # the reactor says it when something is wrong with it


def _named(start: str) -> Iterable[str]:
    """The places that a start command speaks of. A word can be a program that is called by its name, also behind `env` or `nice`, or lie in a folder that is spoken of as well, behind `cd`. What a script of the captain's starts in turn nobody can see from here."""
    said, path = {start: None}, _env()["PATH"]
    for _ in range(3): said |= dict.fromkeys(w for s in said for w in _read(s))             # for the reactor, a shell that it starts, and one in that
    told = [w for x in dict.fromkeys(x for s in said for x in (s, *re.split(r"[\s=:,`]+", s))) if (w := os.path.expanduser(os.path.expandvars(x)))]
    at = ["", *(w for w in told if w.startswith("/"))]; yield from at[1:]; yield from filter(None, (shutil.which(w, path=path) for w in told))
    for _ in range(2): at = [p for f in at for w in told if not w.startswith("/") and (f or "/" in w or "." in w) and os.path.lexists(p := os.path.join(f, w))]; yield from at          # "": where the ship was started. A mere word like `server` is no place there


class Given:
    MAY = MAY

    def __init__(self, ark):
        self.ark, self.harbour = ark, Harbour(ark.paths.data / "harbour")
        self.folder = ark.paths.data / "harbour" / "open"
        self.aboard = Aboard(lambda: self.harbour.app(self._find, self._pushed, self._front, self._waits))
        self.away: dict[int, str] = {}                      # given → why the folder cannot be reached just now
        self._starts: list[tuple[str, str]] = []            # where that lies what this ship starts, and what it is, see `runs`
        self._leads: dict[str, tuple[str, ...]] = {}        # folder → where it lies by now, if a link stands in its place
        self._asked: dict[Any, asyncio.Future] = {}         # what a disk was asked, as long as it has not answered
        self._looking: asyncio.Task | None = None
        self._marks: dict[tuple[int, str], str] = {}; self._looked = 0.0          # (given, girl) → how the folder looked when she got her copy
        self._laying: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)          # name → one copy after the other: two at once take each other's draft away, and half of the folder is all she would have
        self._reading: dict[int, asyncio.Task] = {}         # given → the copy that a look has begun, as long as it is not through
        self._bases: dict[int, str] = {}                    # given → where the captain's branch stood when we last asked what has come into it
        self._locks: dict[Any, asyncio.Lock] = {}
        self._going: set[asyncio.Future] = set()            # what goes on to its end, even if nobody waits for it any more
        self._seen: dict[tuple[int, str], tuple[str, str]] = {}          # (request, girl) → the commit she has looked at, and where the captain's branch stood then

    def start(self) -> None:
        """Before any computer is switched on: the folder she sees has to be there by then, even if there is nothing in it. And nothing may lie in it that is not open to her, whatever a ship that was cut off, or a way back to another day, has left there."""
        half = [r["slug"] for r in self.ark.store.rows(f"select slug from given where {HALF}")]; self.ark.store.db.execute(f"delete from given where {HALF}"); rows = self._rows()
        for p in self.ark.store.rows("select * from pulls where state='open' and given in (select id from given where gone is not null)"): self._settle(p, "closed", "captain")          # she went off while it was being closed
        for who in self.ark.seats:
            (at := self.place(who)).mkdir(parents=True, exist_ok=True); hers = {g["slug"] for g in rows if g["kind"] == "folder" and who in g["to"]}
            for left in [p for p in at.iterdir() if p.name not in hers]: shutil.rmtree(_out(left, self.folder.parent), True)
        self.ark.spawn(self._see(), "given"); self.ark.spawn(self._moor(half), "given")

    async def _moor(self, half: Iterable[str] = ()) -> None:
        """The copies of what is open are put right, and those of what was closed go, or was never quite open, if the ship went off before that."""
        for slug in {*half, *(r["slug"].rpartition("~")[0] for r in self.ark.store.rows("select slug from given where gone is not null and kind='git' and slug like '%~%'"))}:
            if (self.harbour.folder / f"{slug}.git").is_dir() and not self.ark.store.row("select 1 from given where slug=?", slug):          # somebody may be opening another one under that name by now
                try: await self.harbour.cast_off(slug)
                except Exception as e: log.warning("the copy of %s is still there: %s", slug, e or type(e).__name__)
        for g in self._rows():
            if g["kind"] == "git" and not g["own"]: await self._tie_up(g)

    async def _tie_up(self, g: dict) -> None:
        if not self._still(g["id"]): return                                         # closed in the meantime, and nothing of it may come back
        try: await self.harbour.moor(self._berth(g)); self.away.pop(g["id"], None)
        except Exception as e: self.away[g["id"]] = str(e) if isinstance(e, NotNow) else "The ship could not make its copy of it. Why, stands in the log."; log.warning("%s cannot be moored: %s", g["slug"], e or type(e).__name__)

    async def finish(self) -> None:
        """What is just being taken in is still written down. Before any computer goes off: a sister's project is merged on one, and half of the files would be the old ones."""
        if self._going: await asyncio.wait(self._going, timeout=8)

    async def close(self) -> None: await self.finish(); await self.aboard.close()

    def line(self): return self.aboard.line()

    def place(self, who: str) -> Path: return self.folder / who                         # what she sees as /ark/captain

    # ---- what is open to whom ----
    def _rows(self) -> list[dict[str, Any]]:
        rows, to = self.ark.store.rows("select * from given where gone is null order by updated desc"), {}
        for r in self.ark.store.rows("select * from given_to"): to.setdefault(r["given"], {})[r["who"]] = r["may"]
        every = {s.id: "commit" if s.file.senior else "propose" for s in self.ark.seats.values()}          # in what is the ship's own. Nobody gives that right, and nobody takes it away
        return [{**r, "to": dict(every) if r["own"] else self._at_most(r["path"], {w: m for w, m in to.get(r["id"], {}).items() if w in self.ark.seats})} for r in rows]

    def runs(self, top: str | Path) -> str:
        """What this ship starts with the captain's rights and in no box, if that folder has a part in it: the ship itself, a station of the radio, a server for the minds at home, a program that is called by its name, or what the settings say. As it was found at the last look: no disk is asked here, because the page wants to know it all the time."""
        tops = [os.path.join(x, "") for x in self._leads.get(str(top), (str(top),))]
        there = list(dict.fromkeys(name for p, name in self._starts if any(p.startswith(t) or t.startswith(p) for t in tops))); return words.listed(there) if there else ""

    async def _see(self) -> bool:
        """Has a look at what this ship starts, and says whether every disk has answered."""
        if (found := await self._ask("what it starts", self._starting)) is None: return False
        if found != self._starts:
            was = [(g, self.runs(g["path"])) for g in self._rows()]; self._starts = found
            for g, before in was:
                if self.runs(g["path"]) != before: self._emit("given", id=g["id"], name=g["name"], do="changed", live=True)          # nobody did anything, but an open page says it otherwise
        return True

    def _starting(self) -> list[tuple[str, str]]:
        """Where all that lies, and what it is. It asks many a disk, so it is for a thread of its own."""
        radio, kept, path = self.ark.config.get("radio", {}), self.ark.paths.config, f"{_env()['PATH']}:{Path.home()}/.local/bin"
        whole = [(PACKAGE.parent, "the ship itself"), *((s.folder, s.name) for s in (list(self.ark.radio.stations.values()) if self.ark.radio else ()) if s.id != "musicbox")]
        parts = [(p, "the ship itself") for p in filter(os.path.isabs, (sys.executable or "", *sys.path))]          # and all that its Python reads
        parts += [(p, SERVERS[e.kind] if e.kind != "openai" else "a server for the minds at home") for e in list(self.ark.config.endpoints.values()) for p in _named(e.start)]
        parts += [(shutil.which(x) or os.path.expanduser(x), "the Python of the radio") for x in [radio.get("python")] if isinstance(x, str) and x]
        parts += [(f, "its settings") for f in (kept / "ark.toml", *(kept / "crew").glob("*.toml"))]
        parts += [(p, "programs that it calls by their names") for p in (*filter(None, (shutil.which(n, path=path) for n in CALLED)), *(d for d in path.split(":") if d.startswith("/")))]
        return list(dict.fromkeys([(os.path.join(x, ""), name) for p, name in whole for x in _ways(p)] + [(_near(x), name) for p, name in parts for x in _ways(p)]))

    async def _ask(self, what: Any, question: Callable[[], Any]) -> Any:
        """A disk that does not answer is asked once, on a thread of its own, and not again every minute: after a quarter of an hour nobody aboard would get a thread any more. Whoever asks the same in the meantime gets the same answer. None: there is none yet."""
        if not (t := self._asked.get(what)) or t.done():
            loop = asyncio.get_running_loop(); t = self._asked[what] = loop.create_future()
            def ask() -> None:
                try: said = question()
                except Exception: said = None; log.exception("nobody could look: %s", what)
                with contextlib.suppress(RuntimeError): loop.call_soon_threadsafe(lambda: t.done() or t.set_result(said))          # the ship has closed in the meantime
            threading.Thread(target=ask, daemon=True, name=f"disk: {what}").start()
        await asyncio.wait({t}, timeout=5)
        if t.done() and self._asked.get(what) is t: del self._asked[what]
        return t.result() if t.done() else None

    def _at_most(self, top: str, to: dict[str, str]) -> dict[str, str]:
        """Whoever could change what the ship starts, and nobody looked, would have left her computer. So nobody takes anything in there but the captain, and `commit` is `propose`."""
        return {w: "propose" if m == "commit" else m for w, m in to.items()} if "commit" in to.values() and self.runs(top) else to

    def _still(self, id: int) -> dict[str, Any] | None: return next((g for g in self._rows() if g["id"] == id), None)

    def _row(self, id: int) -> dict[str, Any]:
        if g := self._still(id): return g
        raise NotNow("That is not open to anybody any more.")

    def _captains(self, id: int) -> dict[str, Any]:
        if (g := self._row(id))["own"]: raise NotNow("The Life Boat is everybody's, so it stays open to everybody. Without an address nothing goes out from there.")
        return g

    @staticmethod
    def _berth(g: dict) -> Berth: return Berth(g["slug"], Path(g["path"]), g["branch"], bool(g["own"]))

    def rows(self) -> list[dict[str, Any]]:
        """For the captain's page."""
        waits = {r["given"]: r["n"] for r in self.ark.store.rows("select given, count(*) n from pulls where state='open' group by given")}
        return [{k: g[k] for k in ("id", "name", "kind", "branch", "about", "to", "ts", "slug")} | {"path": _short(Path(g["path"])), "open": waits.get(g["id"], 0), "away": self.away.get(g["id"], ""), "runs": self.runs(g["path"]) if g["kind"] == "git" else ""} for g in self._rows() if not g["own"]]

    def open_to(self, who: str) -> list[dict[str, Any]]:
        """For her: what is open to her, and what she may do there. Of the captain's, and the Life Boat, which is `own`."""
        mine = [g for g in self._rows() if who in g["to"]]; names = [g["name"] for g in mine]
        return [{**g, "may": g["to"][who], "at": f"http://{HOST}/{g['slug']}" if g["kind"] == "git" else f"/ark/captain/{g['slug']}", "called": g["name"] + (f" (branch {g['branch']})" if g["branch"] and names.count(g["name"]) > 1 else "")} for g in mine]

    async def meant(self, who: str, some: list[dict[str, Any]], branch: str) -> dict[str, Any]:
        """Two branches of one project have the same name. Then it is the one that she has pushed to."""
        for g in some if some[1:] else []:
            if g["kind"] == "git" and any(b["name"] in (branch, f"{who}/{branch}") for b in await self.harbour.branches(self._berth(g), who)): return g
        return some[0]

    def _find(self, who: str, slug: str) -> tuple[Berth, str] | None:
        mine, bare = [g for g in self.open_to(who) if g["kind"] == "git"], lambda n: re.sub(r"[^a-z0-9]", "", n.lower())
        g = next((g for g in mine if g["slug"] == slug), None) or next((g for how in ("slug", "name") for g in sorted(mine, key=lambda g: g["id"]) if bare(slug) == bare(g[how])), None)          # junglekit is jungle-kit, and stays it when a second branch of JungleKit is opened: she may have a clone from there
        return (self._berth(g), g["may"]) if g else None

    def _waits(self, who: str, slug: str) -> dict[str, int]:
        """What she has asked for there already: branch and request."""
        return {p["branch"]: p["id"] for g in self._rows() if g["slug"] == slug for p in self._asked_for(g["id"]) if p["who"] == who}

    def _front(self, who: str) -> str:
        hers = self.open_to(who); mine = [g for g in hers if g["kind"] == "git"]; read = "".join(f"\nOnly to read, and without git: {g['at']}\n" for g in hers if g["kind"] == "folder")
        way = lambda g: f"  git clone {g['at']}    you can {MAY[g['may']]}" + (f", branch {g['branch']}" if g["called"] != g["name"] else "") + (f". {words.line(g['about'], 200)}" if g["about"] else ""); boat = "".join(f"\nThe Life Boat, from where things go out into the world:\n\n{way(g)}\n" for g in mine if g["own"])
        if not (mine := [g for g in mine if not g["own"]]): return (f"No git project of the captain's is open to you just now.\n{read}" if read else "Nothing of the captain's is open to you just now.\n") + boat
        return "These projects of the captain's are open to you:\n\n" + "\n".join(map(way, mine)) + f"\n{read}{boat}"

    # ---- choosing a folder ----
    def folders(self, under: str = "") -> dict[str, Any]:
        """To walk through with the mouse. Folders only, and none of the hidden ones."""
        home = Path.home()
        try: at = Path(under or "~").expanduser()
        except RuntimeError: raise NotNow("There is no such folder.") from None          # ~somebody
        at = at if at.is_absolute() else home / at
        try: here = sorted((e for e in os.scandir(at) if not e.name.startswith(".") and e.is_dir()), key=lambda e: e.name.lower())
        except OSError as e: raise NotNow(f"{_short(at)} cannot be opened: {(e.strerror or 'no').lower()}.") from None
        return {"at": _short(at), "up": _short(at.parent) if at.parent != at else "", "here": [{"name": e.name, "git": os.path.exists(os.path.join(e.path, ".git"))} for e in here[:500]]}

    async def survey(self, path: str, branch: str = "") -> dict[str, Any]:
        """What lies in a folder the captain thinks of opening. Nothing is changed by it."""
        p = self.ark.paths; s = await survey(path, branch=branch, closed=(p.data, p.config)); await self._see(); s.branch = branch or s.branch if s.git else ""          # the page opens the branch that stands here, so it has to be the one that was asked for
        out = {k: getattr(s, k) for k in s.__slots__} | {"outside": [x.name for x in self.ark.seats.values() if self._outside(x)], "open": next((g["id"] for g in self._rows() if (g["path"], g["branch"]) == (s.top or s.path, s.branch)), 0), "runs": self.runs(s.top or s.path) if s.git else ""}
        if BROKEN.search(s.top or s.path): out["why_not"] = s.why_not or "There are letters in its name, or in that of a folder around it, that no program can read any more, so the ship cannot write it down. With another name it would do."
        elif not s.git and not s.why_not:
            files, size, left = await asyncio.to_thread(_weigh, Path(s.path)); out |= {"files": files, "bytes": size, "suspects": left[:200]}
            if files > MOST_FILES or size > MOST_BYTES: out["why_not"] = f"There is no git in it, so everybody would get a copy, and {f'more than {MOST_FILES:,} files are too many' if files > MOST_FILES else f'{size / (1 << 30):.1f} GB are too much'} for that. A smaller folder in it would do, or `git init`."
        return out

    def _outside(self, s) -> bool:
        """Does what she reads go to somebody else's computer?"""
        from .memory import _where
        from urllib.parse import urlsplit
        e = self.ark.config.endpoints.get(s.file.mind.endpoint or "")
        return _where(urlsplit(e.url).hostname or "" if e else "") == words.MIND_AWAY

    async def give(self, path: str, to: dict[str, str], branch: str = "", about: str = "") -> dict[str, Any]:
        to, st = self._rights(to), self.ark.store
        if not to: raise NotNow("Say to whom.")
        s = await self.survey(path, branch)
        if s["why_not"]: raise NotNow(s["why_not"])
        to = self._at_most(s["top"] or s["path"], to)
        top, kind, branch = s["top"] or s["path"], "git" if s["git"] else "folder", branch or s["branch"] if s["git"] else ""
        if s["git"] and not branch: raise NotNow("No branch is checked out in there. Say which one it should be.")
        if st.row(f"select 1 from given where path=? and branch=? and (gone is null or {HALF})", top, branch): raise NotNow("That one is open to them already. You can change who may do what.")
        slug = base = s["name"] or "project"; n = 2
        while st.row("select 1 from given where slug=?", slug): slug = f"{base}-{n}"; n += 1
        id = st.insert("given", ts=(now := time.time()), updated=now, slug=slug, name=Path(top).name, path=top, kind=kind, branch=branch, about=words.line(about, 400), gone=now)          # nobody's until the ship has her copy: that takes its time with a large one, and she may go off in the middle
        try:
            if kind == "git": await self.harbour.cast_off(slug); await self.harbour.moor(self._berth(st.row("select * from given where id=?", id)))          # what may still lie there under this name was another project, with branches that are none of their business
        except BaseException: st.db.execute("delete from given where id=?", (id,)); raise
        self._entitle(id, to); st.update("given", id, gone=None)
        if kind == "folder":
            try: await self._laid(id)
            except BaseException: self._entitle(id, {}); st.db.execute("delete from given where id=?", (id,)); self._clear(slug, to); raise
        g = self._row(id); self._say_open(g, list(to)); self._emit("given", id=id, name=g["name"], do="opened"); return {"id": id}

    async def regive(self, id: int, to: dict[str, str] | None = None, about: str | None = None) -> None:
        if to is not None: await self._see()
        g, st = self._captains(id), self.ark.store
        if about is not None: st.update("given", id, about=words.line(about, 400), updated=time.time())
        if to is not None:
            to = self._at_most(g["path"], self._rights(to)); self._entitle(id, to); new = [w for w in to if w not in g["to"]]; asked = self._asked_for(id)
            for w in g["to"]:                                                       # first what somebody may not do any more, whatever becomes of the rest
                if w not in to: self._closed(g, w, [p for p in asked if p["who"] == w], "The captain still has")
                elif g["to"][w] != to[w]: self._tell(w, f"In the captain's project {g['name']} you can {LESS[to[w]] if RIGHTS.index(to[w]) < RIGHTS.index(g['to'][w]) else f'{MAY[to[w]]} now'}.")
            if g["kind"] == "folder" and new:
                try: await self._laid(id)
                except NotNow:
                    if now := self._still(id): self._entitle(id, {w: m for w, m in now["to"].items() if w not in new}); self._clear(g["slug"], new)
                    self._emit("given", id=id, name=g["name"], do="changed"); raise
            now = self._row(id); self._say_open(now, [w for w in new if w in now["to"]])
        self._emit("given", id=id, name=g["name"], do="changed")

    async def take_back(self, id: int) -> None:
        g, st = self._captains(id), self.ark.store
        st.update("given", id, gone=time.time(), slug=f"{g['slug']}~{id}")                 # the name is free again
        for p in (asked := self._asked_for(id)): self._settle(p, "closed", "captain")
        for w in dict.fromkeys([*g["to"], *(p["who"] for p in asked)]): self._closed(g, w, [p for p in asked if p["who"] == w], "With it went")          # also somebody who had no right to it any more, and still had asked for something
        self.away.pop(id, None); self._emit("given", id=id, name=g["name"], do="closed")
        if g["kind"] == "git":                                                      # last, because it waits for whatever git is doing there just now
            try: await self.harbour.cast_off(g["slug"])
            except Exception as e: log.warning("the copy of %s goes at the next start: %s", g["slug"], e or type(e).__name__)

    def _entitle(self, id: int, to: dict[str, str]) -> None:
        st = self.ark.store; st.db.execute("begin")                                 # all of it or nothing, if she goes off in the middle
        try:
            st.db.execute("delete from given_to where given=?", (id,))
            for who, may in to.items(): st.insert("given_to", given=id, who=who, may=may, ts=time.time())
        except BaseException: st.db.execute("rollback"); raise
        st.db.execute("commit")

    def _rights(self, to: dict[str, str]) -> dict[str, str]:
        for who, may in to.items():
            if who not in self.ark.seats: raise NotNow("Nobody aboard has that name.")
            if may not in RIGHTS: raise NotNow(f"She can {', '.join(RIGHTS)}, and {may} is none of these.")
        return dict(to)

    def _say_open(self, g: dict, to: list[str]) -> None:
        for who in to:
            may = g["to"][who]
            if g["kind"] == "folder": line = f"The captain has opened a folder to you: {g['name']}. A copy to read lies at /ark/captain/{g['slug']}, and it follows what the captain changes."
            else: line = f"The captain has opened a project to you: {g['name']}, branch {g['branch']}. `git clone http://{HOST}/{g['slug']}` brings it to your computer, and you can {MAY[may]}." + ("" if may == "look" else " `pull_request` says how.")
            self._tell(who, line + (f" The captain says about it: \"{words.quoted(g['about'])}\"" if g["about"] else ""))

    def _asked_for(self, id: int) -> list[dict[str, Any]]: return self.ark.store.rows("select * from pulls where given=? and state='open' order by id", id)

    def _closed(self, g: dict, who: str, asked: list[dict], what: str) -> None:
        other = next((x for x in self._rows() if x["id"] != g["id"] and x["path"] == g["path"] and who in x["to"]), None)          # the same project, open to her at another branch. Or as a copy to read from before it had git, and that one has no branch
        still = "" if not other else f" Its branch {other['branch']} still is." if other["branch"] and g["branch"] else f" With git it still is: http://git.ark/{other['slug']}." if other["branch"] else f" The copy to read still is: /ark/captain/{other['slug']}."
        self._tell(who, f"The captain's {'project' if g['kind'] == 'git' else 'folder'} {g['name']}" + (f", branch {g['branch']}," if other and other["branch"] and g["branch"] else "") + f" is not open to you any more.{still}" + (" What you have cloned is yours to keep." if g["kind"] == "git" else "") + (f" {what} your pull request{'s' if asked[1:] else ''} {words.listed([_called(p, True) for p in asked])}." if asked else ""))
        if g["kind"] == "folder": self._marks.pop((g["id"], who), None); self._clear(g["slug"], [who])

    def _tell(self, who: str, line: str) -> None:
        if (s := self.ark.seats.get(who)) and s.boarded: s.news.append(f"{words.clock()} ({line})"); s.save()

    def _emit(self, type: str, who: str = "captain", **data) -> None: self.ark.bus.emit(type, who, None, **data | ({"title": HIDDEN.sub("", data["title"])} if "title" in data else {}))          # it stands in the middle of a sentence of the logbook

    # ---- a folder without git ----
    def beat(self) -> None:
        """Now and then: has something changed in the folders without git, and are the others still there? One look at a time, however long it takes."""
        if (now := time.time()) - self._looked < LOOKS_AGAIN or self._looking and not self._looking.done(): return
        self._looked = now
        if rows := self._rows(): self._looking = self.ark.spawn(self._look_again(rows), "given")

    async def _look_again(self, rows: list[dict]) -> None:
        now = lambda g: (self.away.get(g["id"], ""), self.runs(g["path"]))
        for g in rows:
            was = now(g)
            try: await self._look_at(g)
            except NotNow as e: self.away[g["id"]] = str(e)
            except Exception: log.exception("nobody could look at %s", g["slug"])     # and the others all the same
            if not self._still(g["id"]): self.away.pop(g["id"], None)                   # closed in the meantime
            elif now(g) != was: self._emit("given", id=g["id"], name=g["name"], do="changed")
        await self._see()

    async def _look_at(self, g: dict) -> None:
        gone = f"{_short(Path(g['path']))} is not there just now."
        if not await self._there(g): self.away[g["id"]] = gone; return
        if g["kind"] == "folder":
            if any((s := self.ark.seats.get(w)) and s.up for w in g["to"]): await self._read(g); self.away.pop(g["id"], None)
            elif self.away.get(g["id"]) == gone: del self.away[g["id"]]
        elif why := await self.harbour.astray(self._berth(g)): self.away[g["id"]] = why
        else:
            if g["id"] in self.away or not (self.harbour.folder / f"{g['slug']}.git").is_dir(): await self._tie_up(g)          # it could not be reached when the ship started, and now it can
            await self._follow(g)
            if g["own"]: await self.ark.lifeboat.look()

    async def _read(self, g: dict) -> None:
        """A disk can stop answering in the middle of it as well. Then it is not read a second time, and the others get their look all the same."""
        async def read() -> NotNow | None:
            try: await self._laid(g["id"])
            except NotNow as e: return e
            finally: del self._reading[g["id"]]
        t = self._reading.get(g["id"]) or self._reading.setdefault(g["id"], self.ark.spawn(read(), "given")); await asyncio.wait({t}, timeout=READS)
        if not t.done(): raise NotNow(f"It takes very long to read {_short(Path(g['path']))} just now. What they had of it before, they still have.")
        if why := t.result(): raise why

    async def _there(self, g: dict) -> bool:
        """Is the folder there, and if so, where does it lie by now?"""
        if ways := await self._ask(g["id"], lambda: _ways(g["path"]) if os.path.isdir(g["path"]) else ()): self._leads[g["path"]] = ways
        return bool(ways)

    async def _follow(self, g: dict) -> None:
        """What the captain has taken in with their own git is taken in as well, also if it lay there as a branch before. And a push that was not written down, because the ship went off in that very moment, is found here."""
        if waits := self._asked_for(g["id"]):
            there = {b["name"]: b["tip"] for b in await self.harbour.branches(self._berth(g))}
            for p in waits:
                if (tip := there.get(p["branch"], p["tip"])) != p["tip"] and p["aside"] not in (tip, "?"): await self._pushed(p["who"], g["slug"], p["branch"], tip)          # one that is not there at all may be gone because the ship had to make its copy anew
        base, met, other = "", set(), False
        for p in self._asked_for(g["id"]) + [p for p in self._taken_in(g["id"]) if _how(p) == "branch"]:
            try: c = await self.harbour.compare(self._berth(g), p["tip"])
            except NotNow: continue
            if not base and c.base == self._bases.get(g["id"]): return                  # their branch has not moved
            met.add(base := c.base)
            if c.in_already: await self._found_in(p["id"], g, c)
            else: other |= self._as_of_now(p["id"], c)
        if len(met) == 1: self._bases[g["id"]] = base                                # if it moved while we were asking, the first ones are asked once more
        if other: self._emit("given", id=g["id"], name=g["name"], do="changed")

    async def _found_in(self, id: int, g: dict, c) -> bool:
        async with self.lock(p := self.pull_row(id)):
            p = self.pull_row(id)
            if p["state"] != "open" and _how(p) != "branch" or not p["files"] or p["tip"] != c.tip: return False          # taken in by the button in the meantime, or a branch with nothing in it, or she has pushed something that is not in yet
            self._settle(p, "taken", "captain", {"how": "hand", "commit": c.base, "was": "", "into": g["branch"], "at": ""})
            self._others(p, "captain", f"Everything in your pull request {_called(p)} is in {g['branch']} now.{self._brings(g, p['who'])}"); return True          # with the captain's own git, or together with another one: nobody knows

    def _taken_in(self, id: int) -> list[dict[str, Any]]: return self.ark.store.rows("select * from pulls where given=? and state='taken' and updated>? order by id", id, time.time() - 90 * 86400)

    async def _went_out(self, g: dict, who: str, came: list[dict]) -> None:
        """Something was undone. What had only come in together with it is open again."""
        for p in came:
            async with self.lock(p):
                try: out = await self._lost(p := self.pull_row(p["id"]), g)
                except NotNow: continue
                if not out or not self._still(g["id"]): continue
                self._settle(p, "open", who, do="undone"); self._others(p, "captain", f"Your pull request {_called(p)} is not in {g['branch']} any more, so it is open again.{await self._since(g, p)}")
                if g["own"]: await self.ark.lifeboat.weighed(p["id"], aside=True)          # somebody may have said no since then

    async def _lost(self, p: dict, g: dict, c: Any = None) -> bool:
        """It was taken in, and the ship does not find it in the captain's branch any more: `git reset`, or a history that was written anew. Or it lay there as a branch of its own, and that one was deleted. `c`: how it compares, if somebody has just asked."""
        if not (how := _how(p)): return False
        t, b = json.loads(p["taken"]), self._berth(g)
        if how == "branch": return await self.harbour.gone(b, t["into"]) and not (c or await self.harbour.compare(b, p["tip"])).in_already          # merged and then tidied away is not lost
        return not (c and c.in_already) and not await self.harbour.holds(b, t["commit"]) and not (c or await self.harbour.compare(b, p["tip"])).in_already

    def _brings(self, g: dict, who: str, out: bool = False) -> str:
        """She stands on the branch she has pushed, and there `git pull` finds nothing new. `out`: it was undone, and in her clone `git pull` does not take it out again. Whoever has no right to it any more is told nothing that would not work."""
        if who not in (self._still(g["id"]) or {"to": {}})["to"]: return ""
        b = shlex.quote(g["branch"]); return f" If you have pulled it already, `git switch {b} && git fetch && git reset --keep origin/{b}` takes it out of your clone as well." if out else f" {brings(g)} brings that to you."

    async def _laid(self, id: int) -> None:
        try: await self._lay_out(id)
        except OSError as e: log.warning("folder %d was not laid out: %s", id, e); raise NotNow(f"It could not be copied for them: {because(e)}.") from None

    async def _lay_out(self, id: int) -> None:
        """A copy for everybody it is open to. Hers is bound into her computer read-only, and stays the same folder there. Before each of them it is asked again to whom it is open, because the captain may close it in the middle."""
        if not (g := self._still(id)): return
        async with self._laying[g["slug"]]:                                         # a lock for each: the disk of one may not answer, and that is nothing to the others
            if not (g := self._still(id)): return
            top, seen = Path(g["path"]), _Show(); mark = await asyncio.to_thread(seen.mark, top)
            if seen.files > MOST_FILES or seen.bytes > MOST_BYTES: raise NotNow(f"With more than {f'{MOST_FILES:,} files' if seen.files > MOST_FILES else f'{MOST_BYTES >> 30} GB'} in it, it has become too big for a copy for everybody. What they had of it before, they still have.")
            hers = lambda who: (now := self._still(id)) and who in now["to"]
            for who in g["to"]:
                at = self.place(who) / g["slug"]
                if not hers(who) or mark == self._marks.get((id, who)) and at.is_dir(): continue
                try: at.mkdir(parents=True, exist_ok=True); await asyncio.to_thread(lambda: _show(top, at, self.ark.stasis.shares)); self._marks[id, who] = mark
                except OSError:
                    if hers(who): raise                                             # otherwise it was taken away from under our hands, and that is as it should be

    def _clear(self, slug: str, whose) -> None:
        """What she may not see any more is out of her sight at once. And it is looked for once more when nobody is laying anything out: it may have been just about to come."""
        old = [_out(self.place(w) / slug, self.folder.parent) for w in whose]
        async def sweep() -> None:
            for p in old: await asyncio.to_thread(shutil.rmtree, p, True)
            async with self._laying[slug]:
                for at in [self.place(w) / slug for w in whose if not any(g["slug"] == slug and g["kind"] == "folder" for g in self.open_to(w))]:
                    for p in (at, *(p for p in at.parent.glob(f".{slug}.*") if LEFT.fullmatch(p.name[len(slug) + 2:]))): await asyncio.to_thread(shutil.rmtree, _out(p, self.folder.parent), True)
        self.ark.spawn(sweep(), "given")

    # ---- pull requests ----
    def pulls(self) -> list[dict[str, Any]]:
        """Open ones, and the last twenty that are done: of the captain's, of the Life Boat's, and of those between the girls."""
        rows = [p for which, most in (("state='open'", 200), ("state<>'open' and whom='captain'", 20), ("state<>'open' and whom='seniors'", 20), ("state<>'open' and whom not in ('captain','seniors')", 20)) for p in self.ark.store.rows(f"select {LISTED} from pulls where {which} order by updated desc limit {most}")]
        return [self._view(p) for p in rows]

    def _view(self, p: dict) -> dict[str, Any]:
        st = self.ark.store; n = st.row("select count(*) n, max(ts) last from pull_words where pull=?", p["id"])
        return {k: p[k] for k in ("id", "given", "project", "who", "title", "state", "ts", "updated", "files", "plus", "minus", "branch")} | {
            "on": p["name"], "to": p["whom"], "by": self._aloud(p, p["decided"] or ""), "how": _how(p), "words": n["n"], "fresh": p["whom"] == "captain" and max(p["pushed"] or p["ts"], st.row("select coalesce(max(ts),0) t from pull_words where pull=? and who<>'captain'", p["id"])["t"]) > (p["seen"] or 0)}

    def pull_row(self, id: int) -> dict[str, Any]:
        if p := self.ark.store.row("select * from pulls where id=?", id): return p
        raise NotNow(f"There is no pull request {id}.")

    def for_her(self, who: str) -> list[dict[str, Any]]:
        """What she asked for, and what somebody asked of her: open, or settled in the last three days."""
        rows = self.ark.store.rows(f"select {LISTED} from pulls where (who=? or whom=?) and (state='open' or updated>?) order by state='open' desc, updated desc limit 40", who, who, time.time() - 3 * 86400)
        return [p for i, p in enumerate(rows) if i < 12 or p["state"] == "open"]     # what waits is not left out without a word

    def may_take(self, who: str) -> list[dict[str, Any]]:
        """What waits in the projects into which she may take something herself, from somebody else."""
        ids = lambda own: [g["id"] for g in self._rows() if g["to"].get(who) == "commit" and bool(g["own"]) == own]
        return [p for some in (ids(False), ids(True)) for p in self.ark.store.rows(f"select {LISTED} from pulls where state='open' and who<>? and given in ({','.join('?' * len(some))}) order by updated desc limit 20", who, *some)]          # each a twenty of its own: what waits for the boat does not hide what waits in a project

    def talk(self, id: int) -> list[dict[str, Any]]: return self.ark.store.rows("select who, ts, text from pull_words where pull=? order by id", id)

    async def open(self, seat, g: dict, branch: str, title: str, text: str) -> tuple[dict[str, Any], bool]:
        """She proposes a branch she has pushed. Whether it is a new request: for a branch that waits already only the words are new."""
        if g["may"] == "look": raise NotNow(f"In {g['name']} you can only look. If you have an idea for it, tell the captain.")
        b, name = self._berth(g), branch if branch.startswith(f"{seat.id}/") else f"{seat.id}/{branch}"
        there = {x["name"]: x["tip"] for x in await self.harbour.branches(b, seat.id)}
        if name not in there:
            raise NotNow(f"There is no branch {name} at {HOST}/{g['slug']} yet." + (f" Yours there: {', '.join(list(there)[:8])}." if there else "") + f" Commit your work and push it first: git push origin HEAD:{name if GOOD.fullmatch(name) else f'{seat.id}/what-it-is'}")          # she types this into a terminal, and "gemma/x -> main" would be more than a name there
        c = await self.harbour.compare(b, there[name])
        if c.in_already: raise NotNow(f"Everything in {name} is in {g['branch']} already, so there is nothing to take.")
        if not g["own"] and (self._still(g["id"]) or g | {"to": {}})["to"].get(seat.id, "look") == "look": raise NotNow(f"The captain has just closed {g['name']} to you, or lets you only look at it now, so nothing was asked.")
        st, now, whom = self.ark.store, time.time(), "seniors" if g["own"] else "captain"; size = _measured(c)
        if old := st.row("select * from pulls where given=? and branch=? and state='open'", g["id"], name):
            async with self.lock(old):
                if waits := (old := self.pull_row(old["id"]))["state"] == "open":
                    if new := _anew(old, there[name], title, text): st.update("pulls", old["id"], title=title or old["title"], text=text or old["text"], updated=now, pushed=now, aside=None)
                    c = await self._weigh_again(old["id"], g, name) or c
            if not waits: return await self.open(seat, g, branch, title, text)          # it was decided in this very moment
            if new: self._emit("pull", seat.id, id=old["id"], on=g["name"], to=whom, title=title or old["title"], do="pushed")
            said = await self.ark.lifeboat.weighed(old["id"]) if g["own"] else []; return self.pull_row(old["id"]) | {"compare": c, "said": said}, False
        id = st.insert("pulls", ts=now, updated=now, pushed=now, given=g["id"], name=g["name"], who=seat.id, whom=whom, title=title, text=text, branch=name, state="open", **size)
        self._emit("pull", seat.id, id=id, on=g["name"], to=whom, title=title, do="opened"); said = await self.ark.lifeboat.weighed(id) if g["own"] else []; return self.pull_row(id) | {"compare": c, "said": said}, True

    def opened(self, seat, project: dict, branch: str, title: str, text: str, tip: str, files: list[dict], diff: str) -> dict[str, Any]:
        """A sister's project, or one they share. What git says about it was asked on her own computer."""
        st, now, size = self.ark.store, time.time(), _counted(tip, files, diff)
        if old := st.row("select * from pulls where project=? and branch=? and state='open'", project["id"], branch):
            id = old["id"]; new = _anew(old, tip, title, text); st.update("pulls", id, **size, **({"title": title or old["title"], "text": text or old["text"], "updated": now, "pushed": now} if new else {}))
            if not new: return self.pull_row(id)
        else: id = st.insert("pulls", ts=now, updated=now, pushed=now, project=project["id"], name=project["title"], who=seat.id, whom=project["owner"], title=title, text=text, branch=branch, state="open", **size)
        self._emit("pull", seat.id, id=id, on=project["title"], to=project["owner"], title=title, do="pushed" if old else "opened")
        if project["owner"] != seat.id: self._tell(project["owner"], f"{seat.name} {'has changed the pull request for' if old else 'asks you to take something into'} your project \"{words.quoted(project['title'])}\": \"{words.quoted(title)}\". `pull_request` look {id} shows it, and it is your decision.")
        return self.pull_row(id)

    def looked(self, p: dict, project: dict, tip: str, files: list[dict], diff: str) -> dict[str, Any]:
        """A sister's project again: whoever looks has asked git on her own computer, and that is what counts. What the other computer once said about it may be anything."""
        if (p := self.pull_row(p["id"]))["state"] != "open": return p                   # decided while git was looking
        if tip != p["tip"] and files and (s := self.ark.seats.get(p["who"])): return self.opened(s, project, p["branch"], p["title"], p["text"], tip, files, diff)
        if files or tip != p["tip"] or not p["files"]: self.ark.store.update("pulls", p["id"], **_counted(tip, files, diff))          # also if there is nothing in it any more: she has put her branch back to where the project stands, and what was in it before is not in there
        else: self._settle(p, "taken", p["whom"], {"how": "hand", "commit": tip, "was": "", "into": p["name"], "at": ""}); self._others(p, "", f"The pull request {_called(p)} is taken in: somebody has merged it with git.")
        return self.pull_row(p["id"])

    async def _pushed(self, who: str, slug: str, branch: str, tip: str) -> None:
        """Something has arrived at git.ark. If somebody was asked to take that branch, they are asked for the new one now. But what is just being taken in stays what it was, and is what was there before."""
        g = next((g for g in self._rows() if g["slug"] == slug), None)
        for p in self.ark.store.rows("select * from pulls where given=? and branch=? and state='open'", g["id"], branch) if g else ():
            async with self.lock(p):
                if (p := self.pull_row(p["id"]))["state"] != "open":
                    if tip and p["state"] in ("taken", "declined") and p["decided"] != who: self._tell(who, f"What you have just pushed to {branch} came after {self.ark.name_of(p['decided']) if p['decided'] else 'somebody'} had decided about your pull request {_called(p)}, so it is not in that one. If it should go in as well, ask once more.")
                    continue
                if not tip:
                    self._settle(p, "withdrawn", who)
                    if g["own"]: await self.ark.lifeboat.withdrawn(p)
                    self._tell(p["who"], f"The branch {branch} is gone, and your pull request {_called(p)} is withdrawn with it."); continue
                self.ark.store.update("pulls", p["id"], tip=tip, updated=(now := time.time()), pushed=now, aside=None); await self._weigh_again(p["id"], g, branch, p["tip"])          # first the commit, because the rest can go wrong
            self._emit("pull", who, id=p["id"], on=p["name"], to=p["whom"], title=p["title"], do="pushed")
            if g["own"]: self._tell(who, f"About your pull request {_called(p)}, with what you have just pushed: {' '.join(await self.ark.lifeboat.weighed(p['id'], pushed=True))}")

    async def _weigh_again(self, id: int, g: dict, branch: str, was: str = ""):
        """What is in that branch by now goes into the request. `was`: the commit it was about until now. If that one is in the captain's branch already, and nothing new has come on top of it, the request stays with it: about a branch with nothing in it nobody would ever find out that it came in."""
        try: c = await self.harbour.compare(self._berth(g), branch); there = c.in_already and was and self.pull_row(id)["files"] and await self.harbour.holds(self._berth(g), was)
        except Exception as e: log.info("pull request %d cannot be measured: %s", id, e or type(e).__name__); return None
        if there: self._bases.pop(g["id"], None)
        self.ark.store.update("pulls", id, **({"tip": was} if there else _measured(c))); return c

    def _as_of_now(self, id: int, c) -> bool:
        """What an open request brings is something else when the captain's branch has moved: a part of it has come in with another one, or was turned back there and comes with it now. Are its numbers others than before?"""
        p, new = self.pull_row(id), _measured(c)
        if p["state"] != "open" or p["tip"] != c.tip or c.in_already or all(p[k] == v for k, v in new.items()): return False
        self.ark.store.update("pulls", id, **new); return any(p[k] != new[k] for k in ("files", "plus", "minus"))

    def _settle(self, p: dict, state: str, who: str, taken: Any = None, do: str = "") -> None:
        self.ark.store.update("pulls", p["id"], state=state, updated=time.time(), taken=json.dumps(taken) if taken else None, decided=who if state != "open" else None, **({"word": do or state} if who == "captain" and (do or state) != "closed" else {}))          # the captain's last word about it stays, whatever becomes of it. That a project was closed is none
        if state == "open": self._bases.pop(p["given"], None)                       # it is asked about again, also if their branch comes back to where it stood
        self._emit("pull", self._aloud(p, who) or None, id=p["id"], on=p["name"], to=p["whom"], title=p["title"], do=do or state, **({"how": taken["how"]} if taken else {}))

    def _aloud(self, p: dict, who: str) -> str:
        """Who has decided, for everybody to see. About the Life Boat somebody may have said no because something in it is hers, and that stays between her and whoever has asked."""
        return "" if p["whom"] == "seniors" and who != p["who"] and who in self.ark.seats and not self.ark.seats[who].file.senior else who

    def lock(self, p: dict) -> asyncio.Lock:
        """Whoever decides about a request, or changes what it is about, does it alone. A sister's project is one folder for all of its requests, so there it is one after the other."""
        return self._locks.setdefault(p["project"] and ("project", p["project"]) or p["id"], asyncio.Lock())

    async def to_the_end(self, work) -> Any:
        """What has been begun in somebody's project is finished and written down, even if whoever began it has gone: a girl who was stopped, a ship that closes."""
        t = asyncio.ensure_future(work); self._going.add(t); t.add_done_callback(self._going.discard)
        return await asyncio.shield(t)

    async def pull(self, id: int, who: str = "captain") -> dict[str, Any]:
        """Everything about one, for the captain's page."""
        p, st = self.pull_row(id), self.ark.store
        if who == "captain":
            new = self._view(p)["fresh"]; st.update("pulls", id, seen=time.time()); p = self.pull_row(id)
            if new: self._emit("given", do="seen", live=True)                        # another window still says that something new is there
        taken = json.loads(p["taken"]) if p["taken"] else None
        out = self._view(p) | {"text": p["text"] or "", "tip": p["tip"], "talk": self.talk(id), "lost": False, "taken": taken and {k: v for k, v in taken.items() if k != "same"} | {"at": _short(Path(taken["at"])) if taken["at"] else ""}, "can_undo": False, "command": "", "commits": [], "more": 0, "files": [], "diff": "", "fits": True, "collides": [], "behind": 0, "in_already": False, "stirs": [], "whole": p["files"], "goes": 0, "passing": [], "base": "", "why": ""}
        if p["project"]: d = json.loads(p["data"] or "{}"); return out | {"files": d.get("files", []), "diff": d.get("diff", "")}
        g = next((g for g in self._rows() if g["id"] == p["given"]), None)
        if g and g["own"]: out["boat"] = self.ark.lifeboat.about(p, who)
        if not g or who != "captain" and who not in g["to"]: return out | {"why": self._over(p, who)}          # what is around her changes is the captain's, and as it is now
        b = self._berth(g)
        try:
            c = await self.harbour.compare(b, p["tip"], "" if p["state"] == "open" else json.loads(p["data"] or "{}").get("base", ""))          # what is done still shows what it has changed
            if c.in_already and (p["state"] == "open" or _how(p) == "branch") and await self._found_in(id, g, c): return await self.pull(id, who)
            self._as_of_now(id, c); out |= {k: getattr(c, k) for k in ("commits", "more", "files", "plus", "minus", "diff", "fits", "collides", "behind", "in_already", "stirs", "whole", "goes", "passing", "base", *(["rest"] if who != "captain" else []))}
            out["lost"] = await self._lost(p, g, c); out["can_undo"] = bool(taken) and not out["lost"] and taken["how"] != "hand" and (taken["how"] == "branch" or c.base == taken["commit"])
            if p["state"] == "open" and c.fits: out["why"] = too_many(c)          # or the card says that it fits, and the button can only refuse
        except NotNow as e: out["why"] = str(e)
        if g["own"] and p["state"] == "open" and out["fits"] and not out["in_already"] and not out["why"] and not out["boat"]["weighed"]: await self.ark.lifeboat.weighed(id, aside=True); out["boat"] = self.ark.lifeboat.about(self.pull_row(id), who)          # something was in the way when it came. Whoever looks makes the ship try again
        now, then = self.pull_row(id), self._still(g["id"])
        if (now["state"], now["tip"], now["taken"]) != (p["state"], p["tip"], p["taken"]) or not then or who != "captain" and who not in then["to"]: return await self.pull(id, who)          # decided, pushed to or closed while git was looking
        if not out["why"]: self.saw(id, who, p["tip"], out["base"])
        if p["state"] == "open": out["command"] = f"git -C {shlex.quote(g['path'])} fetch {shlex.quote(str(self.harbour.folder / (g['slug'] + '.git')))} {p['tip'] if g['own'] else shlex.quote(p['branch'])}"
        return out

    def _over(self, p: dict, who: str) -> str:
        """The project was closed, or she has no right to it any more. Or it was closed and is open again, perhaps because its branch has another name now: then it is open, and only what was asked before that is past."""
        was, them = self.ark.store.row("select path, branch, gone from given where id=?", p["given"]), "them" if who == "captain" else "you"
        now = [g for g in self._rows() if was and g["path"] == was["path"] and (who == "captain" or who in g["to"])]
        if any(was["gone"] and g["ts"] >= was["gone"] for g in now): return f"{p['name']} was closed since then and opened again. This one is from before that, so there is nothing left to see in it here." + (" What is still in your clone you can push once more, and ask again." if p["who"] == who and p["state"] != "taken" else "")
        return f"The branch {was['branch']} of {p['name']} is not open to {them} any more." if now and was["branch"] else f"{p['name']} is not open to {them} any more."

    def saw(self, id: int, who: str, tip: str, base: str = "") -> None:
        """Only what was really laid before her counts, and not that she has asked for it."""
        if who != "captain": self._seen[id, who] = tip, base

    def has_looked(self, p: dict, who: str, tip: str) -> None:
        """What a sister takes in is what she has seen, and not what was pushed over it a moment ago."""
        if p["who"] == who or (seen := self._seen.get((p["id"], who), ("",))[0]) == tip: return
        raise NotNow(f"{self.ark.name_of(p['who'])} has pushed something new since you looked. Look at it again first (do: look, number: {p['id']}); nothing is taken in yet." if seen else f"Look at it first, as it is now: do: look, number: {p['id']}. Nothing is taken in yet.")

    def unseen(self, id: int) -> None:
        """Something was said about it that everybody who decides should know. So whoever has looked looks once more."""
        for k in [k for k in self._seen if k[0] == id]: del self._seen[k]

    async def act(self, id: int, do: str, who: str = "captain", text: str = "", tip: str = "", base: str = "") -> None:
        """What somebody does about a request, whether it is the captain or whoever has the right to."""
        if do == "say": return self._say(self.pull_row(id), who, text.strip()[:4000])          # that never has to wait
        async def alone() -> None:
            async with self.lock(self.pull_row(id)): await self._act(self.pull_row(id), do, who, words.line(text, 2000), tip, base)
        await self.to_the_end(alone())

    def _say(self, p: dict, who: str, text: str) -> None:
        if not text: raise NotNow("There is nothing written yet.")
        self._write(p, who, text)

    async def _act(self, p: dict, do: str, who: str, text: str, tip: str, base: str = "") -> None:
        name = self.ark.name_of(who)
        if do in ("take", "branch") and p["state"] != "open": raise NotNow({"taken": "It is taken in already.", "declined": "It was declined. Open it again first." if who == "captain" else f"It was declined. The captain can open it again, or {'you ask' if p['who'] == who else f'{self.ark.name_of(p['who'])} asks'} once more.", "withdrawn": "It was withdrawn.", "closed": "The project was closed, and this has ended with it."}[p["state"]])
        if do == "reopen":
            g = p["given"] and self._row(p["given"])
            if p["state"] != "declined" and not (g and await self._lost(p, g)): raise NotNow("Only what was declined, or what is not in the project any more, can be opened again.")
            if g: self._row(g["id"])                                                # still open, after all that looking
            if again := self.ark.store.row("select id from pulls where given is ? and project is ? and branch=? and state='open'", p["given"], p["project"], p["branch"]): raise NotNow(f"{self.ark.name_of(p['who'])} has asked for that branch once more since then. That is pull request {again['id']}.")
            if g and g["own"] and (no := await self.ark.lifeboat.stays(p, who)): raise NotNow(no)
            if text: self._write(p, who, text)
            self._settle(p, "open", who, do="reopened"); self._others(p, who, f"{name} has opened your pull request {_called(p)} again.{await self._since(g, p)}"); self._decided(p, who, f"{name} has opened the pull request {_called(p)} again, which you had {'declined' if p['state'] == 'declined' else 'taken in'}."); await self._newest(p)
            if g and g["own"]: await self.ark.lifeboat.weighed(p["id"], aside=True)
            return
        if do == "decline":
            if p["state"] != "open": raise NotNow("It is not open any more.")
            self._settle(p, "declined", who)
            if text: self._write(p, who, text, quiet=True)
            self._others(p, who, f"{name} did not take in your pull request {_called(p)} this time." + (f" {name} says: \"{words.quoted(text)}\"" if text else "")); return
        if do == "withdraw":
            if p["who"] != who: raise NotNow("Only who asked can take the question back.")
            if p["state"] != "open": raise NotNow("It is not open any more.")
            self._settle(p, "withdrawn", who)
            if p["whom"] == "seniors": await self.ark.lifeboat.withdrawn(p)
            if text: self._write(p, who, text, quiet=True)
            self._others(p, who, f"{name} has taken back the pull request {_called(p)}." + (f" {name} says: \"{words.quoted(text)}\"" if text else "")); return
        if do not in ("take", "branch", "undo"): raise NotNow("That cannot be done with a pull request.")
        if p["project"]: raise NotNow("This one is between the girls: whoever's project it is takes it in, on her own computer.")
        g = self._row(p["given"]); b = self._berth(g)
        if do == "undo":
            if not (how := _how(p)): raise NotNow("There is nothing to undo.")
            if how == "hand": raise NotNow("As far as the ship knows it did not come in with this button, so there is nothing here to undo. Your own git can.")          # it did, if she went off before that was written down
            came = [q for q in self._taken_in(g["id"]) if _how(q) == "hand" and await self.harbour.holds(b, json.loads(q["taken"])["commit"])]          # what else is in, and may go out with it
            await self.harbour.undo(b, t := Taken(**json.loads(p["taken"]))); still = bool(self._still(g["id"])); self._settle(p, "open" if still else "closed", who, do="undone")          # closed in this very moment: then it has ended with the project
            now, out = "open again" if still else "not in there any more", f"the branch {t.into} is gone from the captain's project." if how == "branch" else f"{'the Life Boat' if g['own'] else g['branch']} is as it was before."; says = f" {name} says: \"{words.quoted(text)}\"" if text else ""; back = lambda w: "" if how == "branch" else self._brings(g, w, out=True)          # what was only a branch beside it has never been in her clone
            self._others(p, who, f"{name} has undone it: your pull request {_called(p)} is {now}, and {out}{await self._since(g, p) if still else ''}{back(p['who'])}{says}")
            self._decided(p, who, f"{name} has undone it: the pull request {_called(p)}, which you had taken in, is {now}, and {out}{back(p['decided'])}{says}")
            if text: self._write(p, who, text, quiet=True)
            if came: self.ark.spawn(self._went_out(g, who, came), "given")
            await self._newest(p)
            if g["own"]: await self.ark.lifeboat.moved()
            return
        may = lambda at="": None
        if g["own"]:
            if do == "branch": raise NotNow("Into the Life Boat things go as they are, or not at all.")
            if who != "captain" and g["to"].get(who) != "commit": raise NotNow("Into the Life Boat the senior crew takes things in. What you think of it you can `say`.")
            if who != "captain": self.has_looked(p, who, p["tip"]); base = self._seen.get((p["id"], who), ("", ""))[1]
            await self.ark.lifeboat.may_go_in(p, who)
            if who != "captain" and (why := self.captains_word(p, await self.harbour.compare(b, p["tip"]))): raise NotNow(why)
        elif who != "captain":
            if not await self._see(): raise NotNow(f"A disk does not answer just now, so the ship cannot tell whether it starts something out of {g['name']} itself. Until it can, the captain takes things in there. What you think of it you can `say`.")
            def may(at: str = "") -> None:                                          # `at`: the folder in which files would change. It can be another one than was opened, if the repository has several
                if self._row(p["given"])["to"].get(who) != "commit" or at and self.runs(at): raise NotNow(f"Into {g['name']} the captain takes things in. What you think of it you can `say`.")
            may()
            if do == "branch": raise NotNow("That is for the captain to do.")
            self.has_looked(p, who, p["tip"]); base = self._seen.get((p["id"], who), ("", ""))[1]
            c = await self.harbour.compare(b, p["tip"])
            if why := self.captains_word(p, c): raise NotNow(f"{why} It is on the board already.")
            may()                                                                   # and still now, after all that looking. And once more when it is her turn: somebody else may be taking something in
        if tip and tip != p["tip"]: raise NotNow(f"{self.ark.name_of(p['who'])} has pushed something new since you looked. Have a look at that first; nothing is taken in yet.")
        message = f"{p['title']}\n\n{p['text'] or ''}".strip() + f"\n\nPull request {p['id']} by {self.ark.name_of(p['who'])}, on the StasisArk" + (f", taken in by {name}" if who != "captain" else "")
        taken = await (self.harbour.take(b, p["tip"], words=message, by=name, still=may, seen=base) if do == "take" else self.harbour.as_branch(b, p["tip"], p["branch"], seen=base))
        done = {k: v for k, v in asdict(taken).items() if k != "same" or v}          # an earlier ship knows nothing of that one
        if done["was"]: self.ark.store.update("pulls", p["id"], data=json.dumps({"base": done["was"]}))          # what it has brought is what is new since there, and their branch may have moved after it was measured
        self._settle(p, "taken", who, done)
        if text: self._write(p, who, text, quiet=True)
        if g["own"]: await self.ark.lifeboat.taken(p, who, text); return
        self._others(p, who, f"{name} has taken in your pull request {_called(p)}" + (f": it is in {taken.into} now.{self._brings(g, p['who'])}" if do == "take" else f" as a branch of its own, {taken.into}.") + (f" {name} says: \"{words.quoted(text)}\"" if text else ""))

    def captains_word(self, p: dict, c) -> str:
        """Why not even somebody with commit access takes this in alone, or nothing. What the captain has said no to, or has taken out again, does not come in by asking once more, under another number, nor by putting something else on top of it. It is a no among friends and not a wall: the same thing written anew on another branch is not recognised. In the Life Boat the same folder is the same thing, whoever proposes it."""
        if p["whom"] == "captain" and (why := first_the_captain(c)): return why
        if p["word"] == "undone": return "The captain has undone it before. So this time the captain decides."
        there, last, boat = {c.tip, *(x["id"] for x in c.commits), *c.rest}, True, p["whom"] == "seniors"
        for q in self.ark.store.rows(f"select q.id, q.title, q.tip, q.word, {'substr(q.branch, instr(q.branch, char(47)) + 1)' if boat else 'q.branch'}=? and a.branch=b.branch as same from pulls q, given a, given b where q.given=a.id and a.path=b.path and b.id=? and q.id<>? and q.word is not null order by q.id desc", p["branch"].partition("/")[2] if boat else p["branch"], p["given"], p["id"]):          # also if the project was closed and opened again since then
            if (no := NO.get(q["word"])) and ((it := q["tip"] in there) or last and q["same"]): return f"The captain has {no[not it]} before: that was pull request {_called(q, True)}. So this time the captain decides."
            if q["same"]: last = False                                              # what they said last about that branch counts
        return ""

    async def _newest(self, p: dict) -> None:
        """While a request is not open nobody is told what she pushes. When it is open again it is about what lies in her branch by now. Only in the Life Boat it stays with what she had proposed: what she has pushed there since, or has taken back again, she has not said yes to."""
        if p["given"] and (g := self._still(p["given"])) and (c := await self._weigh_again(p["id"], g, p["tip"] if g["own"] else p["branch"], p["tip"])) and c.tip != p["tip"]: self.ark.store.update("pulls", p["id"], pushed=time.time())

    async def _since(self, g: dict | None, p: dict) -> str:
        """That something else lies in her branch by now than what is open again. Only in the Life Boat that is not in it, and there it is written down, so that nobody takes it for a push that the ship has missed."""
        if not g or not g["own"]: return ""
        try: now = next((x["tip"] for x in await self.harbour.branches(self._berth(g), p["who"]) if x["name"] == p["branch"]), p["tip"])
        except NotNow: now = "?"
        self.ark.store.update("pulls", p["id"], aside=now if now != p["tip"] else None)
        return f" The request is as you had proposed it then: what lies in {p['branch']} by now is not in it. If that should go in, ask for it once more." if now not in (p["tip"], "?") else ""

    def taken_by_her(self, p: dict, who: str, commit: str, text: str, *what) -> None:
        """A sister's project: the merge was made on her computer, and this is the news of it. `what`: the commit that went in, its files and the diff, whatever was pushed in the meantime."""
        self.ark.store.update("pulls", p["id"], **_counted(*what)); self._settle(p, "taken", who, {"how": "merge", "commit": commit, "was": "", "into": p["name"], "at": ""})
        if text: self._write(p, who, text, quiet=True)
        says = f" {self.ark.name_of(who)} says: \"{words.quoted(text)}\"" if text else ""; self._others(p, who, f"{self.ark.name_of(who)} has taken in your pull request {_called(p)}.{says}", f"{self.ark.name_of(who)} has taken the pull request {_called(p)} by {self.ark.name_of(p['who'])} into your project.{says}")

    def _write(self, p: dict, who: str, text: str, quiet: bool = False) -> None:
        st = self.ark.store; st.insert("pull_words", pull=p["id"], ts=time.time(), who=who, text=text); st.update("pulls", p["id"], updated=time.time())
        if quiet: return
        self._emit("pull", who, id=p["id"], on=p["name"], to=p["whom"], title=p["title"], do="said")
        self._others(p, who, f"{self.ark.name_of(who)} wrote about the pull request {_called(p)}: \"{words.quoted(text[:600])}\" (To answer: `pull_request`, do: say, number: {p['id']}.)", said=True)

    def _others(self, p: dict, who: str, line: str, asked: str = "", said: bool = False) -> None:
        """Whoever asked and whoever was asked, but not the one who did it. The captain sees it on the board. `asked`: what to say to the second of them, for whom it is not her own. About the Life Boat nobody was asked in particular, so there it is whoever has said something, and if this is something that was `said`, the seniors, who decide."""
        for w in {p["who"], p["whom"]} - {who, "captain"}: self._tell(w, asked if asked and w != p["who"] else line)
        for w in ({t["who"] for t in self.talk(p["id"])} | ({s.id for s in self.ark.lifeboat.seniors()} if said else set())) - {who, p["who"], "captain"} if p["whom"] == "seniors" else (): self._tell(w, re.sub(r"\b([Yy])our pull request", lambda m: f"{'T' if m[1] == 'Y' else 't'}he pull request", line, count=1))          # the first one is the ship's own word, before anybody's title

    def _decided(self, p: dict, who: str, line: str) -> None:
        """A sister who may commit had decided about it, and now it is otherwise."""
        if p["decided"] and p["decided"] not in (who, p["who"], p["whom"], "captain"): self._tell(p["decided"], line)


def _called(p: dict, short: bool = False) -> str: return f"{p['id']}, \"{words.quoted(p['title'])}\"" + ("" if short else f" ({words.quoted(p['name'])})")


def _anew(p: dict, tip: str, title: str, text: str) -> bool:
    """Somebody asks for the same branch once more. Is there anything new in it? Otherwise nobody is told that something has changed."""
    return tip != p["tip"] or bool(title) and title != p["title"] or bool(text) and text != p["text"]


def _how(p: dict) -> str:
    """How it was taken in: "forward", "merge", as a "branch", or by "hand". Nothing if it is not."""
    return json.loads(p["taken"] or "{}").get("how", "") if p["state"] == "taken" else ""


def brings(g: dict) -> str: return f"`git switch {shlex.quote(g['branch'])} && git pull`"


def too_many(c) -> str: return f"It changes {c.whole:,} files, and more than {HUGE[0]:,} are not taken in in one go. It can come as a branch, or in smaller steps." if c.whole > HUGE[0] else ""


def first_the_captain(c) -> str:
    """What not even somebody with commit access takes in alone."""
    if c.stirs: why = f"Some of it runs by itself, or tells other programs what to do: {'; '.join(words.quoted(f'{x['path']} ({x['why']})'[:200]) for x in c.stirs[:6])}."
    elif c.goes >= MANY: why = f"It takes {c.goes} files away, or what is in them."
    else: return ""
    return f"{why} That the captain looks at before it goes in."


def _measured(c) -> dict[str, Any]:
    """What is written down of a comparison. With the commit it was compared with, the changes can be shown again when they are long taken in."""
    return {"tip": c.tip, "files": max(c.whole, len(c.files)), "plus": c.plus, "minus": c.minus, "data": json.dumps({"base": c.base})}


def _counted(tip: str, files: list[dict], diff: str) -> dict[str, Any]:
    """The same for a sister's project, where nobody but the girls' own git can say it. So it is kept as it was."""
    return {"tip": tip, "files": len(files), "plus": sum(f["plus"] for f in files), "minus": sum(f["minus"] for f in files), "data": json.dumps({"files": files[:400], "diff": diff}, ensure_ascii=False)}


def _short(p: Path) -> str:
    home = str(Path.home())
    return "~" + s[len(home):] if (s := str(p)) == home or s.startswith(home + "/") else s


# Standard repository/editor/CI dotfiles that are safe to include in a shared non-git folder copy (secrets in SECRET are always excluded first).
BENIGN_DOT = re.compile(
    r"\.(?:git(?:ignore|attributes|modules|keep|hub|lab(?:-ci\.yml)?)|editorconfig|dockerignore|mailmap|browserslistrc|"
    r"(?:python|node|ruby|java|go)-version|nvmrc|tool-versions|mise\.toml|clang-(?:format|tidy)|"
    r"flake8|ruff\.toml|pylintrc|coveragerc|isort\.cfg|mypy\.ini|pytest\.ini|pre-commit-config\.ya?ml|rustfmt\.toml|"
    r"eslint(?:rc(?:\.[^/]+)?|ignore)|prettier(?:rc(?:\.[^/]+)?|ignore)|stylelintrc(?:\.[^/]+)?|babelrc(?:\.[^/]+)?|swcrc|"
    r"luacheckrc|shellcheckrc|yamllint(?:\.[^/]+)?|markdownlint(?:\.[^/]+)?|vscode|devcontainer|circleci|gitea|forgejo|cargo)$",
    re.I,
)


# ---- a folder without git, as she gets it ------------------------------------------------------
class _Show(_Walk):
    """Without hidden things (except benign repo dotfiles), caches, what looks like a secret by its name, and links that lead out: they would tell her how the captain's disk is laid out."""

    def __init__(self, big: int = 0): super().__init__(REGROWS | CACHES, big); self.secrets: list[str] = []

    def inside(self, folder: int, top: bool):
        out = []
        if self.files > MOST_FILES: return out                                      # too many already, and there may be millions
        for name, s in super().inside(folder, top):
            if SECRET.fullmatch(name): self.secrets.append(f"{os.readlink(f'/proc/self/fd/{folder}')}/{name}")
            elif (not name.startswith(".") or BENIGN_DOT.fullmatch(name)) and not (stat.S_ISLNK(s.st_mode) and ((to := os.readlink(name, dir_fd=folder)).startswith("/") or ".." in to.split("/"))): out.append((name, s))
        return out


def _out(at: Path, room: Path) -> str:
    """Out of her sight in a single step, however much it is. Returns what is to be thrown away then."""
    with contextlib.suppress(OSError):
        new = tempfile.mkdtemp(prefix=".new-", dir=room)
        try: at.rename(f"{new}/old"); return new
        except OSError: os.rmdir(new)
    return str(at)


def _weigh(top: Path) -> tuple[int, int, list[str]]:
    w = _Show(); w.mark(top); home = os.path.realpath(top); return w.files, w.bytes, [os.path.relpath(s, home) for s in w.secrets]


def _show(top: Path, at: Path, share: bool) -> None:
    """Beside its place first, then in one go, because she may be reading in there."""
    draft = at.parent / f".{at.name}.draft"; shutil.rmtree(draft, ignore_errors=True)
    try: _Show().copy(top, draft, share); lay(draft, at, frozenset(), share)
    finally: shutil.rmtree(draft, ignore_errors=True)
