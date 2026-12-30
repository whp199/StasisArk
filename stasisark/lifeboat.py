"""The Life Boat: the best of what was made aboard, for everybody outside.

    <data>/lifeboat                                 a git repository of its own, with an address of its own out there
    projects|stories|contexts|art/<name>/           a piece: what it is made of, a README.md, a cover, and a card.json that says whose it is

Everybody aboard may propose something, the captain too. The senior crew takes it in and sends it out, to the one address that
the captain has given. Two simple rules keep it clean:

    who         Nobody takes in what she has proposed herself: another senior takes it in, or the captain.
    what        Only finished files go out, in commits made for it (stripped addresses and UTC timestamps). Anything that trips
                the lightweight leak check (keys, hidden dotfiles, GPS metadata, or the captain's email, login or home path)
                waits for the captain's eye before going in or going out.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import pwd
import re
import shlex
import tempfile
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from . import config, enclosed, keepsakes, snap, words
from .harbour import HEAVY, HIDDEN, SECRET, Moved, NotNow, _git, slug

log = logging.getLogger("ark.lifeboat")
KINDS = {"project": "projects", "story": "stories", "context": "contexts", "art": "art"}
CALLED = {"projects": "a project", "stories": "a story", "contexts": "a context", "art": "a piece of art"}
TITLES = {"projects": "Projects", "stories": "Stories", "contexts": "Contexts", "art": "Art"}
OF_WORK = {"page": "project", "program": "project", "text": "story"}          # what a piece from the gallery most likely is. Everything else is art
NAME, MAIL = "StasisArk", "ship@stasis.ark"
MOST, LIMIT = 64 << 20, 200 << 20                   # max bytes copied from a cabin; max total bytes in one pull request
CARD, MAKERS = 8000, 20                             # letters of a card, and how many names it has room for
TORN = f"no card that the ship can read: JSON like the others, of at most {CARD} letters, in which nothing stands twice."
HARMLESS = {".gitignore", ".gitkeep", ".editorconfig", ".nojekyll"}
NOBODY = {"root", "user", "captain", "admin", "ubuntu", "guest"}
DRAFT, OUT, NEXT = "refs/ark/draft", "refs/ark/out", "refs/ark/next"
CLOSED = "The ship cannot look into the Life Boat just now, so nothing goes in. It may work again in a moment."
MOVED = "The captain has just changed the address of the Life Boat, or taken it away."
MARKED = re.compile(r"(<!-- ABOARD -->\r?\n)(?:(?!<!-- ABOARD -->).)*?(<!-- /ABOARD -->)", re.S)
MODULES = re.compile(rb"<script\b[^<>]*\btype\s*=\s*[\"']?(?:module|importmap)", re.I)
FRONT = """# LIFEBOAT

The best of what was made aboard the StasisArk, a small ship on somebody's computer where language models live.

Nothing in here was an order. Somebody aboard wanted to make it, and somebody else aboard thought that it should go further than the ship does: projects, stories, art, and contexts, which are things that another mind may want to know one day. The names stand on it.

{seniors} after this boat: they choose, they take in, and they send out.

<!-- ABOARD -->
The boat is still empty.
<!-- /ABOARD -->
"""


@dataclass(slots=True)
class Found:
    """Result of the lightweight structural + leak check on a commit or push."""
    never: list[str] = field(default_factory=list)          # hard structural blocks: nobody can merge or send
    flags: list[str] = field(default_factory=list)          # captain-scrutiny warnings: secrets, dotfiles, GPS, captain email/home/login
    pieces: set[str] = field(default_factory=set)
    paths: set[str] = field(default_factory=set)


class _Old(NotNow):
    """It was made for what lay in the boat before. `paths`: what has changed there since."""
    def __init__(self, paths: list[str]):
        super().__init__(f"It does not fit any more: {words.listed([words.quoted(n) for n in paths[:4]])} changed in the meantime. It helps to propose it once more, or to bring what is new into the branch (git merge origin/main)."); self.paths = paths


async def _captains(ark, address: str = "") -> list[str]:
    """Machine and contact strings that should not leak out by accident: home path, OS login, and git email addresses (never display-name words)."""
    login, mail = "", []
    with contextlib.suppress(KeyError): login = pwd.getpwuid(os.getuid()).pw_name
    for at, where in ((Path.home(), ["--global"]), *((g["path"], []) for g in ark.given._rows() if g["kind"] == "git" and not g["own"])):
        with contextlib.suppress(NotNow, OSError):
            mail += (await _git(at, "config", *where, "--includes", "--get-all", "user.email", seconds=5))[1].decode("utf-8", "replace").split("\n")
    public = set(re.findall(r"[\w-]+", address.lower()))
    out = {str(Path.home()).strip()} | {m.strip() for m in mail if "@" in m and len(m.strip()) > 3}
    if login and len(login) > 2 and login.lower() not in NOBODY | public: out.add(login)
    return sorted(s for s in out if s and s.lower() not in NOBODY)


class LifeBoat:
    def __init__(self, ark):
        self.ark, self.top = ark, ark.paths.lifeboat
        self.here: dict[str, dict[str, Any]] = {}           # folder -> card + status (`new`, `out`, `changed`, `gone`)
        self.tip = ""
        self.front = ""
        self._at = ""
        self._making, self._drafts, self._weighing, self._hands = asyncio.Lock(), asyncio.Lock(), asyncio.Lock(), asyncio.Lock()
        self._shown: dict[str, tuple[str, str]] = {}        # who -> (commit, address) last shown by `before`
        self._checked: dict[int, dict[str, Any]] = {}       # pull_id -> latest stateless check result
        self._told: set[int] = set()                        # pull_ids already announced to senior crew

    @property
    def address(self) -> str: return self.ark.config.get("lifeboat") or ""

    def seniors(self) -> list: return [s for s in self.ark.seats.values() if s.file.senior]

    def _names(self, who: Iterable[str]) -> str: return words.listed(["the captain" if w == "captain" else self.ark.name_of(w) for w in who])

    # ---- where it lies ------------------------------------------------------------------
    def start(self) -> None:
        """Only if there is one already. Nobody builds it before somebody asks for it."""
        async def look() -> None:
            try: await self.home(); await self.moved()
            except NotNow as e: log.warning("%s", e)
        if self.row() or (self.top / ".git").exists(): self.ark.spawn(look(), "lifeboat")

    def row(self) -> dict[str, Any] | None:
        """It lies in the harbour beside the captain's projects, and everybody has a right to it."""
        return next((g for g in self.ark.given._rows() if g["own"]), None)

    async def home(self) -> dict[str, Any]:
        """The same, and the first time that anybody asks for it, it is built."""
        given, st = self.ark.given, self.ark.store
        async with self._making:
            if new := not (self.top / ".git").exists():
                if self.address and st.get("lifeboat:out"): raise NotNow(f"The folder of the Life Boat is not there any more. What is out in the world can come home from there: `git clone {self.address} {_cmd(self.top)}`.")
                names = [s.name for s in self.seniors()]; await given.harbour.launch(self.top, {"README.md": FRONT.format(seniors=f"{words.listed(names)} of the senior crew look{'' if names[1:] else 's'}" if names else "The crew looks")}, NAME, MAIL)
            if not (g := self.row()):
                name = next(n for n in ("lifeboat", "life-boat", *(f"lifeboat-{i}" for i in range(2, 999))) if not st.row("select 1 from given where slug=?", n)); await given.harbour.cast_off(name); new = True
                st.insert("given", ts=(now := time.time()), updated=now, slug=name, name="LIFEBOAT", path=str(self.top), kind="git", branch="main", about="The best of what was made aboard, for everybody outside.", own="lifeboat"); g = self.row()
            elif g["path"] != str(self.top): st.update("given", g["id"], path=str(self.top)); g, new = self.row(), True          # the ship's data have moved
            if new or g["id"] in given.away or not (given.harbour.folder / f"{g['slug']}.git").is_dir(): await given._tie_up(g)
            if why := given.away.get(g["id"]): raise NotNow(f"The Life Boat cannot be reached just now. {why}")
        return g

    async def _lies(self): g = await self.home(); return self.ark.given.harbour, self.ark.given._berth(g)

    async def look(self) -> None:
        """Every minute: has somebody done something in there with git, by hand?"""
        if not (g := self.row()): return
        h, b = self.ark.given.harbour, self.ark.given._berth(g); await h.fresh(b)
        if await h._ours(b) != self._at: await self.moved()

    async def moved(self) -> None:
        """Main moved (merge, undo, take_out, or hand edit): refresh and re-check open PRs."""
        await self.refresh(); self._at = self.tip
        if not (g := self.row()): return
        open_ = self.ark.given._asked_for(g["id"]); live = {p["id"] for p in open_}
        for id in [k for k in self._checked if k not in live]: self._checked.pop(id, None); self._told.discard(id)
        for p in open_: await self.weigh(p["id"], aside=True)

    async def refresh(self) -> bool:
        """How everything lies by now. The page and the girls see what was found here, so that git is not asked for every look."""
        if not (g := self.row()): return False
        out, once = (self.ark.store.get("lifeboat:out") or {}).get("commit", ""), {at: e["address"] for e in self.ark.store.get("lifeboat:earlier") or [] for at in e["folders"]}
        try: got = await self.ark.given.harbour.pieces(self.ark.given._berth(g), KINDS.values(), out)
        except (NotNow, OSError) as e: log.warning("nobody could look into the Life Boat: %s", e or type(e).__name__); return False
        there, was, self.tip, self.front = got["outside"], self.here, got["tip"], got["front"]
        self.here = {at: _card(at, x) | {"is": "new" if at not in there else "out" if there[at]["tree"] == x["tree"] else "changed"} | ({"once": once[at]} if at in once else {}) for at, x in got["pieces"].items()} | {at: _card(at, x) | {"is": "gone"} for at, x in there.items() if at not in got["pieces"]}
        if self.here != was: self.ark.bus.emit("boat", None, "lifeboat", do="changed", live=True)
        return True

    def lies(self) -> dict[str, dict[str, Any]]: return {at: p for at, p in self.here.items() if p["is"] != "gone"}

    def flagged(self, id: int) -> bool:
        return bool((e := self._checked.get(id)) and e["flags"] and e["base"] == self.tip and (p := self.ark.given.pull_row(id)) and e["tip"] == p["tip"])

    def starred(self) -> dict[str, list[dict[str, Any]]]:
        """Starred gallery works and projects not yet in the Life Boat, with any open Life Boat PR numbers."""
        st = self.ark.store
        wrapped = self.ark.works._wrapped if self.ark.works else (lambda w: bool(w["sealed"]) and not st.get(f"opened:{w['id']}"))
        aboard = {p["work"] for p in self.lies().values() if p.get("work")}
        proposed: dict[int, int] = {}
        if g := self.row():
            for p in self.ark.given._asked_for(g["id"]):
                for c in self._cards_of(p["id"]):
                    if c["work"]: proposed[c["work"]] = p["id"]
        works = []
        for w in st.rows("select * from works where starred is not null order by starred desc, id desc"):
            if wrapped(w) or w["id"] in aboard: continue
            works.append({"id": w["id"], "title": w["title"], "who": w["who"], "kind": w["kind"], "note": w["note"] or "", "thumb": w["thumb"], "ts": w["ts"], "stored": w["stored"], "project": w["project"], "starred": w["starred"], "pull": proposed.get(w["id"])})
        projects = []
        for p in st.rows("select * from projects where starred is not null order by starred desc, id desc"):
            p_works = [w for w in st.rows("select * from works where project=? order by id desc", p["id"]) if not wrapped(w)]
            if p_works and all(w["id"] in aboard for w in p_works): continue
            members = [r["who"] for r in st.rows("select who from members where project=?", p["id"])]
            projects.append({"id": p["id"], "slug": p["slug"], "title": p["title"], "about": p["about"] or "", "owner": p["owner"], "with": list(dict.fromkeys([p["owner"], *members])), "status": p["status"], "starred": p["starred"],
                             "works": [{"id": w["id"], "title": w["title"], "who": w["who"], "kind": w["kind"], "note": w["note"] or "", "thumb": w["thumb"], "ts": w["ts"], "stored": w["stored"], "pull": proposed.get(w["id"])} for w in p_works if w["id"] not in aboard]})
        return {"works": works, "projects": projects}

    def view(self) -> dict[str, Any]:
        """For the captain's page. Nothing is asked for it."""
        row = self.row(); open_ = self.ark.given._asked_for(row["id"]) if row else []
        flagged = {p["id"]: e["flags"] for p in open_ if (e := self._checked.get(p["id"])) and e["tip"] == p["tip"] and e["base"] == self.tip and e["flags"]}
        blocked = {p["id"]: e["never"] for p in open_ if (e := self._checked.get(p["id"])) and e["tip"] == p["tip"] and e["base"] == self.tip and e["never"]}
        asked = [c for p in open_ if p["who"] == "captain" and (e := self._checked.get(p["id"])) for c in e["cards"]]
        return {"address": self.address, "there": bool(row), "asked": asked, "at": _at(self.top), "tip": self.tip, "out": self.ark.store.get("lifeboat:out"), "been": self.been_out(), "pieces": list(self.here.values()), "flagged": flagged, "blocked": blocked, "stars": self.starred()}

    # ---- proposing ------------------------------------------------------------------------
    async def propose(self, who: str, kind: str = "", title: str = "", said: str | None = None, *, work: int | None = None, path: str = "", makers: Iterable[str] | None = None) -> dict[str, Any]:
        """A piece from the gallery, or something on her computer, gets a folder with a card in it, on a branch in the name of whoever proposes it. From there it is a pull request like any other."""
        ark, w = self.ark, None; h, b = await self._lies()
        if not await self.refresh(): raise NotNow(CLOSED)
        if work:
            if not (w := ark.works.get(work)): raise NotNow(f"Nothing in the gallery has the number {work}.")
            if w["wrapped"]: raise NotNow("That one is still wrapped up. When it has been opened, it can go.")
            old = self._stated(who, work=work); title, kind = title or (old or w)["title"], kind or (_kind(old["folder"]) if old else OF_WORK.get(w["kind"], "art"))
        elif not path or who == "captain": raise NotNow("What should go in? Say the number of something in the gallery (number), or where it lies on your computer (path).")
        title, made = _plain(title, 80), [w["who"] if w else who, *(makers or ())]
        if kind not in KINDS: raise NotNow(f"What is it? `kind` says it: {', '.join(KINDS)}.")
        if not title: raise NotNow("It needs a name first (title).")
        if work and (dup := self._open_work(work, exclude=who)): raise NotNow(f"{ark.name_of(dup['who'])} has proposed that already. It is pull request {dup['id']}.")
        with tempfile.TemporaryDirectory(prefix=".new-", dir=ark.paths.cache) as d: files = await self._gather(who, w, path, Path(d))
        if "README.md" not in files and (hers := next((n for n in files if n.lower() == "readme.md"), "")): files["README.md"] = files.pop(hers)
        at = self._place(who, KINDS[kind], title, made, w); top, _, name = at.partition("/"); branch = f"{who}/{top}/{name if _fits(name) else slug(name)}"
        old = self._stated(who, at, work); before = {m["id"]: m["name"] for m in old["makers"]} if old else {}; made = [*dict.fromkeys([*made, *(before if makers is None else ())])]
        card = {"title": title, "kind": _kind(at), "makers": [{"id": m, "name": self._called(m) if self._here(m) else before.get(m) or self._called(m)} for m in made], "words": _plain(said if said is not None else old["words"] if old else w and w["note"], 600), "made": time.strftime("%Y-%m-%d", time.gmtime(w["ts"] if w else time.time())), "open": w["entry"] if w else _first(files), **({"gallery": w["id"]} if w else {})}
        files["card.json"] = json.dumps(card, ensure_ascii=False, indent=1).encode() + b"\n"
        if "README.md" not in files: files["README.md"] = _readme(card, files).encode()
        by = _person({"id": who, "name": ark.name_of(who)})
        async with self._drafts:
            try:
                for again in (True, True, False):
                    main = await h._ours(b); tip = (await h.write(b, _step(DRAFT, _person(card["makers"][0]), by, title, main, [f"D {_quoted(at)}\n".encode(), *(_file(f"{at}/{n}", data) for n, data in files.items())]) + b"done\n", DRAFT))[DRAFT]
                    f, _ = await self._weigh_pull(tip)
                    if not again or await h.holds(b, main): break
                if f.never: raise NotNow(_never(f))
                await h.write(b, f"reset refs/heads/{branch}\nfrom {tip}\n\ndone\n".encode(), f"refs/heads/{branch}")
            finally: await h.forget(b, DRAFT)
        p, _ = await ark.given.open(ark.seats.get(who) or SimpleNamespace(id=who, name=ark.name_of(who)), {**self.row(), "may": "propose"}, branch, title, card["words"])
        return p | {"makers": card["makers"]}

    def _open_work(self, work: int, exclude: str = "") -> dict[str, Any] | None:
        """An open pull request from someone else for the same gallery work, if any."""
        if not (g := self.row()): return None
        existing = next((at for at, p in self.lies().items() if p["work"] == work), "")
        for p in self.ark.given._asked_for(g["id"]):
            if p["who"] == exclude: continue
            if any(c["work"] == work for c in self._cards_of(p["id"])) or existing and p["branch"].partition("/")[2] == existing: return p
        return None

    def _stated(self, who: str, at: str = "", work: int | None = None) -> dict[str, Any] | None:
        """The card that a piece has by now: in her own open request first, or else in the boat."""
        its = lambda c: c["folder"] == at or bool(work) and c["work"] == work
        if g := self.row():
            if found := next((c for p in reversed(self.ark.given._asked_for(g["id"])) if p["who"] == who for c in self._cards_of(p["id"]) if its(c)), None): return found
        return next(filter(its, self.lies().values()), None)

    def _cards_of(self, id: int) -> list[dict[str, Any]]:
        return list((self._checked.get(id) or {}).get("cards") or ())

    async def _gather(self, who: str, w: dict | None, path: str, room: Path) -> dict[str, bytes]:
        """The files as they are now, and a raster cover if the gallery has one."""
        ark, cover = self.ark, None
        if w: files = snap.files_in(ark.paths.works / str(w["id"])); cover = next((f for f in (ark.paths.cache / "works" / f"{w['id']}.jpg", ark.works.thumb(w["id"])) if f and f.is_file()), None)
        else:
            try: await ark.computers[who].take_out(path, room / "in", limit=MOST, skip=(".git", *enclosed.LEFT_OUT), whole=False)
            except FileNotFoundError: raise NotNow(f"There is nothing at {path}.") from None
            files = snap.files_in(room / "in")
        if not any(f.stat().st_size for f in files.values()): raise NotNow("There is nothing in it yet.")
        if "card.json" in files: raise NotNow("There is a card.json in it already. That is the name of the card which the Life Boat puts there, so yours needs another one.")
        def read() -> dict[str, bytes]:
            out = {n: f.read_bytes() for n, f in sorted(files.items())}; page = w["entry"] if w else _first(out)
            if page.lower().endswith((".html", ".htm")) and keepsakes.OPEN not in out and MODULES.search(out[page]): out[keepsakes.OPEN] = keepsakes.alone(files, page).encode("utf-8", "replace")          # out there a double click has to open it, and no browser reads modules from a bare file
            if cover and not any(re.fullmatch(r"cover\.(?:jpe?g|png|webp|gif|avif)", n, re.I) for n in out): out[f"cover{cover.suffix.lower()}"] = cover.read_bytes()
            return out
        return await asyncio.to_thread(read)

    def _called(self, who: str) -> str: return "the captain" if who == "captain" else _plain(self.ark.name_of(who), 40)
    def _here(self, who: str) -> bool: return who == "captain" or who in self.ark.seats

    def _place(self, who: str, top: str, title: str, makers: list[str], w: dict | None) -> str:
        """The folder for a piece: updates an existing piece or own open PR, and disambiguates concurrent open PRs from other makers cleanly."""
        lies, base, ours = self.lies(), f"{top}/{slug(title)}", lambda p: bool({m["id"] for m in p["makers"]} & set(makers))
        if own := self._stated(who, base, w["id"] if w else None):
            if own["folder"] not in lies or ours(lies[own["folder"]]): return own["folder"]
        if at := next((at for at, p in lies.items() if w and p["work"] == w["id"] and ours(p)), "") or (base if base in lies and ours(lies[base]) else ""): return at
        taken = {at.lower() for at in lies}
        if g := self.row():
            for p in self.ark.given._asked_for(g["id"]):
                if p["who"] != who:
                    taken.add(p["branch"].partition("/")[2].lower())
                    taken.update(c["folder"].lower() for c in self._cards_of(p["id"]))
        return next(at for at in (base, *(f"{base}-{n}" for n in range(2, 9999))) if at.lower() not in taken)

    # ---- lightweight scrutiny ---------------------------------------------------------------
    async def _weigh_pull(self, tip: str) -> tuple[Found, list[dict[str, Any]]]:
        """Stateless structural + leak check for one candidate commit."""
        if not await self.refresh(): raise NotNow(CLOSED)
        h, b = await self._lies(); c = await h.cargo(b, tip=tip, names=await _captains(self.ark, self.address))
        if "collides" in c: raise _Old(c["collides"])
        if not c["files"]: raise NotNow("There is nothing in it that does not lie in the Life Boat already.")
        lies, old = self.lies(), await h.files(b, c["base"])
        new = {path: blob for path, blob in (old | {x["path"]: x["blob"] for x in c["files"]}).items() if blob}
        f = self._check(c["files"], lies, new, limit=LIMIT, check_cards=True)
        cards = [_card(at, {"card": x["text"]}) for x in c["files"] if x["kind"] != "gone" and x.get("text") and x["path"].partition("/")[0] in TITLES and x["path"] == f"{(at := _place_of(x['path']))}/card.json"]
        return f, cards

    def _check(self, files: list[dict], was: dict[str, dict], new: dict[str, str], *, limit: int, check_cards: bool) -> Found:
        """Hard structural blocks (`never`) and lightweight captain-scrutiny flags (`flags`)."""
        f = Found(paths={x["path"] for x in files if x["kind"] != "gone"})
        if (total := sum(x["size"] for x in files if x["kind"] != "gone")) > limit: f.never.append(f"Together that is {total >> 20} MB, and {limit >> 20} is the most that goes in one step.")
        for x in files:
            path, kind, gone = x["path"], x["kind"], x["kind"] == "gone"; name, last, at = words.quoted(path), path.rpartition("/")[2], _place_of(path)
            if x["odd"] and not gone: f.never.append(f"There are letters in the name of {name} that nobody can see, or read.")
            if kind == "link": f.never.append(f"{name} is a link, and out there it would lead nowhere, or somewhere else."); continue
            if kind == "module": f.never.append(f"{name} is another repository. Out there it would be an empty folder."); continue
            if kind == "heavy": f.never.append(f"{name} has {x['size'] >> 20} MB. {HEAVY >> 20} is the most that a single file may have out there."); continue
            if last.lower() == "head" and not gone: f.never.append(f"{name} needs another name. With a file called HEAD, git can take the folder around it for a repository of its own, with settings that start programs.")
            if path.count("/") > 1 and path.partition("/")[0] in TITLES: f.pieces.add(at)
            if gone: continue
            if x["key"] or SECRET.fullmatch(last): f.flags.append(f"{name}: looks like a key, password, or secret.")
            if any(s.startswith(".") and s not in HARMLESS for s in path.split("/")): f.flags.append(f"{name}: a hidden file.")
            if x.get("place"): f.flags.append(f"{name}: contains location metadata (GPS).")
            if x["named"]: f.flags.append(f"{name}: contains something that points to the captain's machine or email ({words.listed([words.quoted(n) for n in x['named'][:4]])}).")
            if check_cards:
                if (path.count("/") < 2 or path.partition("/")[0] not in TITLES) and re.fullmatch(r"[^/]+/[^/]+/card\.json", path): f.never.append(f"{name} is the card of a piece, and those lie in one of these folders: {', '.join(TITLES)}.")
                if path == "README.md" and x.get("text") is not None and len(MARKED.findall(x["text"])) != 1 and len(MARKED.findall(self.front)) == 1: f.never.append("The first page has to keep the place where the ship lists what lies in here: between <!-- ABOARD --> and <!-- /ABOARD -->, each of them once, and the first one on a line of its own.")
        if check_cards: f.never.extend(self._cards(files, was, new).values())
        return f

    def _cards(self, files: list[dict], was: dict[str, dict], new: Iterable[str]) -> dict[str, str]:
        """Validate piece folders and card.json on pull requests."""
        out, by, lie = {}, _by_place(x for x in files if x["path"].count("/") > 1 and x["path"].partition("/")[0] in TITLES), {*_places(new)}
        for at, its in sorted(by.items()):
            if at not in lie: continue
            old, card = was.get(at), next((x for x in its if x["path"] == f"{at}/card.json"), None)
            if not old and not _fits(at.partition("/")[2]): out[at] = f"The folder \"{words.quoted(at)}\" needs a plainer name: only letters from a to z, digits, and - _ or . between them, at most 60."
            if card["kind"] == "gone" if card else not old: out[at] = " ".join(filter(None, (out.get(at), f"There is no card.json in {words.quoted(at)}, and without one nobody can tell whose it is. `lifeboat` with do: propose writes it.")))
            elif card and (why := self._wrong(card.get("text"), old)): out[at] = " ".join(filter(None, (out.get(at), f"{words.quoted(at)}/card.json {why}")))
        return out

    def _wrong(self, text: str | None, old: dict | None) -> str:
        """What is wrong with a card.json, or nothing."""
        if (c := _read(text) if text and len(text) <= CARD else None) is None: return f"is {TORN}"
        made, before = c.get("makers"), {m["id"]: m["name"] for m in old["makers"]} if old else {}
        if not isinstance(made, list) or not 0 < len(made) <= MAKERS or not all(isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip() for m in made): return f"has to say who has made it: between one and {MAKERS} of them, like the others do."
        for m in made:
            id, name = _plain(m["id"], 40), _plain(m.get("name"), 40)
            if id not in {"captain", *self.ark.seats, *before} and not self.ark.store.row("select 1 from works where who=?", id): return f"says that \"{words.quoted(id)}\" has made it, and nobody aboard has that id. They are: {', '.join([*self.ark.seats, 'captain'])}."
            if name and name.lower() not in (id.lower(), self._called(id).lower(), before.get(id, "").lower()) and (self._here(id) or id.lower() not in name.lower()): return f"gives {words.quoted(id)} the name \"{words.quoted(name)}\". Aboard that is {self._called(id)}."
        if (n := c.get("gallery")) is not None and not (old and n == old["work"]) and not (type(n) is int and 0 < n < 1 << 63 and (w := self.ark.store.row("select who from works where id=?", n)) and any(m["id"] == w["who"] for m in made)): return "gives a number in the gallery at which nothing of theirs hangs."
        return ""

    def for_her(self, seat) -> str:
        """For senior crew on their waking page: open Life Boat PRs ready for review."""
        if not seat.file.senior or not (g := self.row()): return ""
        ready = [p for p in self.ark.given._asked_for(g["id"]) if p["who"] != seat.id and (a := self.about(p))["ready"] and not a["decides"]]
        if not ready: return ""
        return "For you or another senior to say, whether it goes into the Life Boat (`pull_request`):\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\", from {self.ark.name_of(p['who'])}" for p in ready[:6]) + (f"\n- and {len(ready) - 6} more" if len(ready) > 6 else "")

    def about(self, p: dict[str, Any]) -> dict[str, Any]:
        """Status of a Life Boat pull request for UI and tools."""
        e = self._checked.get(p["id"]) if p["state"] == "open" else None
        tip = p.get("tip") if "tip" in p else (self.ark.given.pull_row(p["id"])["tip"] if e else "")
        checked = bool(e and e["tip"] == tip and e["base"] == self.tip)
        return {"checked": checked, "never": e["never"] if checked else [], "flags": e["flags"] if checked else [], "decides": e["decides"] if checked else "", "ready": checked and not e["never"]}

    async def weigh(self, id: int, aside: bool = False, pushed: bool = False) -> list[str]:
        """Check a Life Boat pull request and notify senior crew once if ready."""
        async with self._weighing:
            given = self.ark.given
            if (p := given.pull_row(id))["state"] != "open": self._checked.pop(id, None); return []
            was = self.about(p)
            try: f, cards = await self._weigh_pull(p["tip"])
            except NotNow as e:
                self._checked.pop(id, None)
                if self.about(p) != was: self._stir(id)
                return [str(e)]
            if (p := given.pull_row(id))["state"] != "open": self._checked.pop(id, None); return []
            decides = ""
            if f.flags: decides = f"Something in it needs the captain's eye before it goes in: {' '.join(f.flags[:4])}"
            elif p["who"] != "captain":
                try: decides = given.captains_word(p, await given.harbour.compare(given._berth(self.row()), p["tip"]))
                except NotNow: decides = ""
            self._checked[id] = {"tip": p["tip"], "base": self.tip, "never": f.never, "flags": f.flags, "decides": decides, "cards": cards}
            if self.about(p) != was: self._stir(id)
            if f.never: return [_never(f)]
            out: list[str] = []
            if f.flags: out.append(f"Before this goes in, the captain needs to take a look at it: {' '.join(f.flags[:4])} You can remove what tripped the check and push again, or leave it for the captain.")
            elif decides: out.append(decides)
            else:
                if not aside: self._notify_seniors(p)
                out.append("Now one of the senior crew can take it in, or you do." if p["who"] == "captain" else "Now a senior who has not proposed it herself can take it in.")
            if pushed and {f"{at}/{keepsakes.OPEN}" for at in f.pieces} & (f.paths | {*await given.harbour.files(given._berth(self.row()))}):
                out.append(f"There is an `{keepsakes.OPEN}` in it, which has its modules inside of it. If the ship has made that one, it is still as it was before: propose the piece once more with `lifeboat`, and the ship makes it anew.")
            return out

    def _stir(self, id: int) -> None:
        self.ark.bus.emit("boat", None, None, do="checked", id=id, live=True)

    def _notify_seniors(self, p: dict[str, Any]) -> None:
        if p["id"] in self._told: return
        self._told.add(p["id"])
        for s in self.seniors():
            if s.id != p["who"]: self.ark.given._tell(s.id, f"{self.ark.name_of(p['who'])} would like to put \"{words.quoted(p['title'])}\" into the Life Boat. Whether it is one of the best things we have is for you to say, or for another senior: `pull_request` with do: look, number: {p['id']}.")

    async def may_go_in(self, p: dict[str, Any], who: str) -> None:
        """Raises NotNow if it cannot be taken in: enforces 2-person rule, structural checks, and captain scrutiny on flagged PRs."""
        if p["who"] == who and who != "captain": raise NotNow("That is your own, and nothing goes into the Life Boat that only one of you has looked at. Another senior takes it in, or the captain.")
        f, _ = await self._weigh_pull(p["tip"])
        if f.never: raise NotNow(_never(f))
        if f.flags and who != "captain": raise NotNow(f"This needs the captain's eye before it goes in: {' '.join(f.flags[:4])} Remove what tripped the check, or leave it for the captain to take in.")

    async def taken(self, p: dict[str, Any], who: str, text: str) -> None:
        """It lies in there now. Notify the proposer and piece makers."""
        entry = self._checked.pop(p["id"], None); self._told.discard(p["id"])
        title, name = words.quoted(p["title"]), self.ark.name_of(who)
        await self.moved()
        folders = {c["folder"] for c in (entry or {}).get("cards", ())} or {p["branch"].partition("/")[2]}
        its = [x for at in folders if (x := self.here.get(at))]
        before = any(x["is"] != "new" or "once" in x or x.get("been") for x in its)
        makers = {m["id"] for x in its for m in x["makers"]}
        for w in ({p["who"], *makers} & set(self.ark.seats)) - {who}:
            self.ark.given._tell(w, f"{name} has taken \"{title}\" into the Life Boat. " + ("An earlier one has been out in the world already, and this one goes with the next sending. Until then it can still be taken out" if before else "It goes out into the world the next time that the boat is sent. Until then it can still be taken out, and nobody out there will ever have seen it") + " (`lifeboat`, do: take_out)." + (f" {name} says: \"{words.quoted(text)}\"" if text else ""))

    # ---- taking something out --------------------------------------------------------------
    async def take_out(self, who: str, at: str) -> str:
        """A maker, a senior, or the captain can take a piece back out of the Life Boat at any time."""
        await self.home(); await self.refresh(); at = at.strip().strip("/"); lies = self.lies(); same = lies.get(at); low = at.lower()
        if not (p := same or next((p for f, p in lies.items() if f.lower() == low), None) or next((p for p in lies.values() if low in (p["folder"].partition("/")[2].lower(), p["title"].lower())), None)): raise NotNow(f"There is no {words.quoted(words.line(at, 60)) or 'such piece'} in the Life Boat. `lifeboat` alone shows what there is.")
        is_senior = who in self.ark.seats and self.ark.seats[who].file.senior
        if who != "captain" and not is_senior and who not in (makers := [m["id"] for m in p["makers"]]): raise NotNow(f"\"{words.quoted(p['title'])}\" is {words.whose(self._names(makers) or 'somebody else')}. What you think of it you can tell them.")
        return await self.ark.given.to_the_end(self._taken_out(who, p["folder"], words.quoted(p["title"])))

    async def _taken_out(self, who: str, at: str, title: str) -> str:
        given, name = self.ark.given, self.ark.name_of(who); me = _person({"id": who, "name": name})
        async with self._hands:
            h, b = await self._lies(); sure = await self._got_through(h, b)
            for again in (True, True, False):
                await self.refresh(); main = self.tip
                if not (p := self.lies().get(at)): raise NotNow(f"\"{title}\" is not in the Life Boat any more. Somebody has just taken it out.")
                makers = [m["id"] for m in p["makers"]]
                try: tip = (await h.write(b, _step(NEXT, me, me, f"{p['title']} is taken out", main, [f"D {_quoted(at)}\n".encode()]) + b"done\n", NEXT))[NEXT]; await h.take(b, tip, words="", by=name, on=main); break
                except NotNow as e:
                    if again and isinstance(e, Moved): continue
                    if who == "captain": raise
                    self.ark.bus.emit("boat", who, None, do="stuck", title=p["title"], text=str(e))
                    raise NotNow(f"It cannot be taken out just now. {e} That is for the captain to do, who has heard from the ship that you would like it out.") from None
                finally: await h.forget(b, NEXT)
            await self.moved()
        if was_out := p["is"] != "new": self.ark.bus.emit("boat", who, "lifeboat", do="out", title=p["title"])
        for w in ({*makers, *(s.id for s in self.seniors() if was_out)} & set(self.ark.seats)) - {who}:
            given._tell(w, f"{name} has taken \"{title}\" out of the Life Boat." + ((" Out there it can still be seen until a senior sends the boat out again (`lifeboat`, do: send)." if self.address else " Out there it can still be seen, and as long as the boat has no address the ship cannot change that.") if was_out else "") + (" Where you have it, it stays yours." if w in makers else ""))
        if was_out and not self.address: return f"\"{title}\" is out of the Life Boat. Out there it can still be seen: the boat has no address any more, so nothing goes out from here that would take it away. That is for the captain to do, who can give the boat its address back, or take it away there."
        if was_out: return f"\"{title}\" is out of the Life Boat. Out there it goes the next time that the boat is sent. Whoever has a copy by then keeps it, and it can still be found in the history of that place: what was out in the world once cannot be called back."
        if "once" in p: return f"\"{title}\" is out of the Life Boat, and it has not been at the address that the boat has now. But it was sent to an earlier one, {p['once'].removesuffix('.git')}, and there it may still be."
        if p.get("been"): return f"\"{title}\" is out of the Life Boat again, before anybody has sent it out. But an earlier one was out in the world, and it can still be found in the history of that place."
        return f"\"{title}\" is out of the Life Boat again, " + ("and it has never left the ship." if sure else "but whether it has been out in the world the ship cannot tell: the last sending broke off, and the address does not answer just now.")

    # ---- sending it out ---------------------------------------------------------------------
    async def waiting(self) -> dict[str, Any]:
        """What would go out now: everything that lies here otherwise than out there. Both sides are asked."""
        if not (to := self.address): raise NotNow("The Life Boat has no address any more, so nothing goes out. What was sent before may still be out there. Only the captain can give it a new one." if self.been_out() else "The Life Boat has no address out there yet, so everything stays aboard. Only the captain can give it one.")
        h, b = await self._lies(); base = await h.outside(b, to); got = await h.pieces(b, KINDS.values(), base)
        if self.address != to: raise NotNow(f"{MOVED} Look at it once more.")
        if not got["part"]: raise NotNow(f"Something has come in at the Life Boat's address that did not go out from here, and the ship writes over nothing. The captain can bring it home: `git -C {_cmd(self.top)} pull --no-rebase {to} main`.")
        await self._stands(base); here, there = ({at: _card(at, x) for at, x in got[k].items()} for k in ("pieces", "outside")); c = await h.cargo(b, since=base, names=await _captains(self.ark, to))
        if c["base"] != got["tip"]: raise NotNow("Something was just taken in. Try again in a moment.")
        new = await h.files(b, c["base"]); f = self._check(c["files"], there, new, limit=1 << 30, check_cards=False)
        goes = [{**(here.get(at) or there[at]), "is": "gone" if at not in here else "new" if at not in there else "changed"} for at in sorted({*here, *there}) if here.get(at, {}).get("tree") != there.get(at, {}).get("tree")]
        return {"address": to, "commit": c["base"], "base": base, "front": got["front"], "here": here, "goes": goes, "rest": [x for x in c["files"] if _place_of(x["path"]) not in {*here, *there}], "never": f.never, "flags": f.flags, "bytes": sum(x["size"] for x in c["files"] if x["kind"] != "gone")}

    def been_out(self) -> bool: return bool(self.ark.store.get("lifeboat:out") or self.ark.store.get("lifeboat:earlier"))

    async def before(self, who: str) -> dict[str, Any]:
        """What would go out now, recorded so `send` only sends what `who` actually looked at."""
        w = await self.waiting(); self._shown[who] = w["commit"], w["address"]
        if w["commit"] != self.tip: await self.refresh()
        return w

    async def _stands(self, commit: str) -> None:
        """What is out there, whoever has told us. If the line broke at the last sending, this is how the ship hears that it got through."""
        out, last = self.ark.store.get("lifeboat:out") or {}, self.ark.store.get("lifeboat:ready") or {}
        if not commit or (out.get("commit"), out.get("to")) == (commit, self.address): return
        if (last.get("commit"), last.get("to")) == (commit, self.address): await self._is_out(last); return
        self.ark.store.set("lifeboat:out", {"commit": commit, "ts": time.time(), "to": self.address}); await self.refresh()

    async def _got_through(self, h, b) -> bool:
        """If the last sending broke off, has it got through all the same? Whether the ship can tell."""
        if not (last := self.ark.store.get("lifeboat:ready")): return True
        try: there = await h.outside(b, last["to"])
        except NotNow: return False
        if there == last["commit"]: await self._is_out(last)
        else: self.ark.store.set("lifeboat:ready", None)
        return True

    async def _is_out(self, last: dict[str, Any]) -> None:
        """It is out in the world, and now it is said: right after the sending, or whenever the ship finds out."""
        st, who, name = self.ark.store, last["by"], self.ark.name_of(last["by"])
        st.set("lifeboat:ready", None)
        if (st.get("lifeboat:out") or {}).get("commit") == last["commit"]: return
        st.set("lifeboat:out", {"commit": last["commit"], "ts": time.time(), "by": who, "to": last["to"]}); await self.refresh()
        come, gone = [p for p in last["goes"] if p["is"] != "gone"], [p for p in last["goes"] if p["is"] == "gone"]
        self.ark.bus.emit("boat", who, "lifeboat", do="sent", n=len(come), titles=[p["title"] for p in come][:12], told=sorted({m for p in come if p["is"] == "new" for m in p["makers"]}), **({"gone": len(gone)} if gone else {}))
        for p in come:
            for m in ({*p["makers"]} & set(self.ark.seats)) - {who} if p["is"] == "new" else ():
                self.ark.given._tell(m, f"{name} has sent the Life Boat out, and \"{words.quoted(p['title'])}\" is out in the world now: {last['to'].removesuffix('.git')}, in {words.quoted(p['folder'])}.")

    async def send(self, who: str, commit: str) -> dict[str, Any]:
        """Out it goes. `commit` is what was looked at, so that nothing goes that nobody has seen."""
        if who != "captain" and not self.ark.seats[who].file.senior: raise NotNow("The senior crew sends the Life Boat out. What you would like to see in it you can propose.")
        return await self.ark.given.to_the_end(self._send(who, commit.strip().lower()))

    async def _send(self, who: str, commit: str) -> dict[str, Any]:
        st = self.ark.store
        async with self._hands:
            w = await self.waiting(); h, b = await self._lies(); last, to = st.get("lifeboat:ready") or {}, w["address"]
            if not w["goes"] and not w["rest"]: raise NotNow("Everything that lies in the Life Boat is out there already." + (f" {self.ark.name_of(by)} sent it {words.ago(out['ts'])}." if (by := (out := st.get("lifeboat:out") or {}).get("by")) else ""))
            again = (last.get("main"), last.get("base"), last.get("to")) == (w["commit"], w["base"], to); looked = [w["commit"], *([last["looked"]] if again else [])]
            if len(commit) < 7 or not any(c.startswith(commit) for c in looked): raise NotNow(f"The Life Boat has changed since you looked, so it is not sent like this. Look at it once more; it stands at {w['commit'][:12]} now.")
            if self._shown.get(who) not in [(c, to) for c in looked]: raise NotNow("Look first at what would go out, as it is now: do: look. Nothing was sent just now.")
            if w["never"]: raise NotNow(f"{w['never'][0]} So nothing was sent just now.")
            if w["flags"] and who != "captain": raise NotNow(f"Before this goes out, the captain needs to take a look at it: {' '.join(w['flags'][:4])} So nothing was sent just now.")
            if not again:
                try:
                    said = await h.write(b, self._steps(who, w), OUT, NEXT)
                    if said[f"{OUT}^{{tree}}"] != said[f"{NEXT}^{{tree}}"]: log.error("%s and %s are not the same, and should be", said[OUT], said[NEXT]); raise NotNow("What was put together to go out is not what lies here, so nothing has gone out. That should not happen; please tell the captain.")
                    try: await h.take(b, said[NEXT], words="", by=self.ark.name_of(who), seen=w["commit"])
                    except Moved: raise NotNow("Something has just come into the Life Boat that does not go together with this, so nothing was sent. Look at it once more.") from None
                finally: await h.forget(b, OUT, NEXT)
                last = {"main": said[NEXT], "commit": said[OUT], "base": w["base"], "looked": w["commit"], "to": to}
            if self.address != to: raise NotNow(f"{MOVED} So nothing was sent just now.")
            st.set("lifeboat:ready", last := last | {"by": who, "goes": [{k: p[k] for k in ("folder", "title", "is")} | {"makers": [m["id"] for m in p["makers"]]} for p in w["goes"]]})
            await h.send(b, to, last["commit"]); await self._is_out(last)
        return w

    def _steps(self, who: str, w: dict[str, Any]) -> bytes:
        """One commit for every piece, in the names of those who made it, on top of what is out there. Then one for the rest. And one that joins them to what lies here."""
        me, ship, out, start = _person({"id": who, "name": self.ark.name_of(who)}), _person({"id": "ship", "name": NAME}), [], w["base"]
        for p in w["goes"]:
            at, stays, made = p["folder"], p["is"] != "gone", p["makers"] or [{"id": "ship", "name": NAME}]
            said = f"{p['title']}, {CALLED[at.partition('/')[0]]} by {words.listed([m['name'] for m in made])}" + {"new": "", "changed": ": a newer one", "gone": " is taken out"}[p["is"]] + "".join(f"\n{'' if n else chr(10)}Co-authored-by: {_person(m, now=False)}" for n, m in enumerate(made[1:]))
            out.append(_step(OUT, _person(made[0]) if stays else me, me, said, start, [f"D {_quoted(at)}\n".encode(), *([f"M 040000 {p['tree']} {_quoted(at)}\n".encode()] if stays else [])])); start = ""
        front = MARKED.sub(lambda m: m[1] + _list(w["here"]) + m[2], w["front"], count=1); page = [_file("README.md", front.encode())] if front != w["front"] else []
        rest = [f"D {_quoted(x['path'])}\n".encode() if x["kind"] == "gone" else f"M {x['mode']} {x['blob']} {_quoted(x['path'])}\n".encode() for x in w["rest"]]
        if rest or page: out.append(_step(OUT, me, me, "What lies in the boat" if {x["path"] for x in w["rest"]} <= {"README.md"} else "Around the pieces", start, rest + page))
        return b"".join([*out, _step(NEXT, ship, ship, "What has gone out", w["commit"], page, merge=OUT), b"done\n"])

    async def give_address(self, url: str) -> dict[str, Any]:
        """The captain gives it an address, or takes it away again. It has to be a repository that lets the ship in, and in which there is nothing that did not come from here."""
        url, was, st = url.strip().rstrip("/"), self.address, self.ark.store; changed = lambda: self.ark.bus.emit("boat", None, "lifeboat", do="changed", live=True)
        if not url: self.ark.set({"lifeboat": ""}); changed(); return self.view()
        if not config.ADDRESS.fullmatch(url): raise NotNow("That is no address that the ship can use. It looks like https://github.com/somebody/LIFEBOAT, without a name or a password in it.")
        async with self._hands:
            h, b = await self._lies(); at = await h.outside(b, url)
            if not (await h.pieces(b, KINDS.values(), at))["part"]: raise NotNow("There is something in that repository already that did not come from here. The Life Boat needs one of its own, and an empty one to begin with: without a README or anything else.")
            try: await h.outside(b, url, anybody=True); public = True
            except NotNow: public = False
            sure = await self._got_through(h, b); await self.refresh(); out, before = st.get("lifeboat:out") or {}, {e["address"]: e["folders"] for e in st.get("lifeboat:earlier") or []}
            if not sure: last = st.get("lifeboat:ready"); before[last["to"]] = sorted({*before.get(last["to"], ()), *(g["folder"] for g in last["goes"])}); st.set("lifeboat:ready", None)
            if (there := out.get("to")) and there != url: before[there] = sorted({*before.get(there, ()), *(at for at, p in self.here.items() if p["is"] != "new"), *(await h.pieces(b, KINDS.values(), out["commit"], ever=True))["been"]})
            before.pop(url, None); st.set("lifeboat:earlier", [{"address": a, "folders": f} for a, f in before.items()])
            if (out.get("commit", ""), there) != (at, url): st.set("lifeboat:out", {"commit": at, "ts": time.time(), "to": url} if at else None)
            self.ark.set({"lifeboat": url}); await self.refresh(); changed()
        for s in self.seniors() if url != was else (): self.ark.given._tell(s.id, f"The captain has given the Life Boat an address: {url}. What you and the others take in there can go out now (`lifeboat`, do: send).")
        return self.view() | {"public": public}


# ---- cards and commits --------------------------------------------------------------------------
def _at(p: Path) -> str: return keepsakes._tilde(p) if p.is_relative_to(Path.home()) else str(p)
def _cmd(p: Path) -> str: return _at(p) if (whole := shlex.quote(str(p))) == str(p) else whole
def _plain(text: Any, most: int) -> str: return words.line(HIDDEN.sub(" ", str(text or "").encode("utf-8", "replace").decode()), most)
def _size(n: int) -> str: return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(n // 1000, 1)} KB"
def _place_of(path: str) -> str: return "/".join(path.split("/")[:2])
def _places(paths: Iterable[str]) -> set[str]: return {_place_of(p) for p in paths}


def _fits(name: str) -> bool:
    """Can a folder, a branch and an address all have this name?"""
    return bool(re.fullmatch(r"[A-Za-z0-9][\w.-]{0,59}", name, re.A)) and ".." not in name and not name.endswith((".", ".lock"))


def _kind(at: str) -> str: return next(k for k, top in KINDS.items() if top == at.partition("/")[0])
def _never(f: Found) -> str: return f"It cannot go out as it is. {' '.join(f.never[:6])}"


def _by_place(files: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for x in files: out.setdefault(_place_of(x["path"]), []).append(x)
    return out


def _read(card: str) -> dict[str, Any] | None:
    """A card, or nothing if it is none that the ship can read."""
    def once(some: list[tuple[str, Any]]) -> dict[str, Any]:
        if len(out := dict(some)) < len(some): raise ValueError
        return out
    try: c = json.loads(card, object_pairs_hook=once)
    except (ValueError, RecursionError): c = None
    return c if isinstance(c, dict) else None


def _card(at: str, x: dict[str, Any]) -> dict[str, Any]:
    """What its card says, or what can be told without one. Anybody may have written it, so only what looks right counts."""
    c = _read(x["card"]) or {}; head = re.search(r"^#\s+(.+)$", x.get("read", ""), re.M); some = c.get("makers") if isinstance(c.get("makers"), list) else []
    return {"folder": at, "title": _plain(c.get("title"), 80) or _plain(head[1] if head else "", 80) or at.partition("/")[2], "words": _plain(c.get("words"), 600),
            "makers": [{"id": _plain(m["id"], 40), "name": _plain(m.get("name"), 40) or _plain(m["id"], 40)} for m in some[:20] if isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip()],
            "open": _plain(c.get("open"), 300), "work": c["gallery"] if type(c.get("gallery")) is int and 0 < c["gallery"] < 1 << 63 else None, **{k: x[k] for k in ("cover", "files", "bytes", "tree", "been") if k in x}}


def _first(files: Iterable[str]) -> str:
    """What to open first."""
    top = sorted(n for n in files if "/" not in n and n != "card.json" and not n.startswith("cover.")); stem = lambda n: Path(n).stem.lower()
    return next((n for want in ("index", "main", "readme") for n in top if stem(n) == want), top[0] if len(top) == 1 else "")


def _marked(text: str) -> str:
    """As it is, whatever markdown would make of it."""
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", text)


def _readme(card: dict[str, Any], files: Iterable[str]) -> str:
    kind, cover = CALLED[KINDS[card["kind"]]], next((n for n in files if n.startswith("cover.")), ""); first = keepsakes.OPEN if keepsakes.OPEN in files else card["open"]
    return "\n\n".join(filter(None, (f"# {_marked(card['title'])}", f"{kind[:1].upper()}{kind[1:]} by {_marked(words.listed([m['name'] for m in card['makers']]))}, made aboard the StasisArk.", _marked(card["words"]), f"![{_marked(card['title'])}]({cover})" if cover else "", f"It begins with [{_marked(first)}](<{quote(first)}>)." + (" A double click opens it, as long as it lies beside the other files." if first == keepsakes.OPEN else "") if first else ""))) + "\n"


def _list(pieces: dict[str, dict[str, Any]]) -> str:
    """Everything that is in the boat, for whoever comes to its door."""
    out = []
    for top, name in TITLES.items():
        if mine := sorted((p for at, p in pieces.items() if at.startswith(f"{top}/")), key=lambda p: p["title"].lower()): out.append(f"## {name}\n\n" + "\n".join(f"- [{_marked(p['title'])}](<{quote(p['folder'])}/>)" + (f", by {_marked(words.listed([m['name'] for m in p['makers']]))}" if p["makers"] else "") + (f". {_marked(p['words'])}" if p["words"] else "") for p in mine) + "\n")
    return "\n".join(out) or "The boat is still empty.\n"


def _person(m: dict[str, str], now: bool = True) -> str:
    """A name for a commit. The address leads nowhere, and the hour is the world's and not the captain's."""
    id = re.sub(r"[^a-z0-9-]", "", m["id"].lower()) or "somebody"; name = re.sub(r"[<>\s]+", " ", _plain(m["name"], 60)).strip() or id
    return f"{'The captain' if id == 'captain' else name} <{id}@stasis.ark>" + (f" {int(time.time())} +0000" if now else "")


def _quoted(path: str) -> str: return '"' + path.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
def _file(path: str, data: bytes) -> bytes: return f"M 100644 inline {_quoted(path)}\ndata {len(data)}\n".encode() + data + b"\n"


def _step(ref: str, who: str, by: str, said: str, start: str, changes: list[bytes], merge: str = "") -> bytes:
    """One commit, in the words of git fast-import. Without a `start` it goes on from the one before it, or from nothing."""
    said = said.encode("utf-8", "replace") + b"\n"
    return f"commit {ref}\nauthor {who}\ncommitter {by}\ndata {len(said)}\n".encode() + said + (f"from {start}\n".encode() if start else b"") + (f"merge {merge}\n".encode() if merge else b"") + b"".join(changes) + b"\n"
