"""The Life Boat: the best of what was made aboard, for everybody outside.

    <data>/lifeboat                                 a git repository of its own, with an address of its own out there
    projects|stories|contexts|art/<name>/           a piece: what it is made of, a README.md, a cover, and a card.json that says whose it is

Everybody aboard may propose something, the captain too. The senior crew takes it in and sends it out, to the one address that
the captain has given. What is out there cannot be called back, so three things are not left to anybody's judgement:

    whose       Whoever something in it belongs to is asked (customs.py). Without her yes it stays here, and after a no nobody asks her again.
    who         Nobody takes in what she has proposed herself.
    what        Only finished files go out, in commits that are made for it. How they came about, what was taken back and
                what was said on the way stays in the ship.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import re
import tempfile
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from . import albums, config, customs, enclosed, keepsakes, snap, words
from .harbour import HIDDEN, Moved, NotNow, slug
from .known import git_name

log = logging.getLogger("ark.lifeboat")
KINDS = {"project": "projects", "story": "stories", "context": "contexts", "art": "art"}
CALLED = {"projects": "a project", "stories": "a story", "contexts": "a context", "art": "a piece of art"}
TITLES = {"projects": "Projects", "stories": "Stories", "contexts": "Contexts", "art": "Art"}
OF_WORK = {"page": "project", "program": "project", "text": "story"}          # what a piece from the gallery most likely is. Everything else is art
NAME, MAIL = "StasisArk", "ship@stasis.ark"
MOST = 64 << 20                                     # bytes of one piece that is carried over by the ship. With git it may be more
CARD, MAKERS = 8000, 20                             # letters of a card, and how many names it has room for
NEWS = 8                                            # so many reasons for a question stand in her news. What there is beyond that she has not read by then
DRAFT, OUT, NEXT = "refs/ark/draft", "refs/ark/out", "refs/ark/next"          # where the ship puts something together, until it is what it should be
CLOSED = "The ship cannot look into the Life Boat just now, so nothing goes in. It may work again in a moment."
MOVED = "The captain has just changed the address of the Life Boat, or taken it away."
MARKED = re.compile(r"(<!-- ABOARD -->\n)(?:(?!<!-- ABOARD -->).)*?(<!-- /ABOARD -->)", re.S)          # neither of these two runs on over the next beginning, or a page of nothing but beginnings would hold up the whole ship
MODULES = re.compile(rb"<script\b[^<>]*\btype\s*=\s*[\"']?(?:module|importmap)", re.I)
PAPERS = re.compile(rf"card\.json|README\.md|cover\.\w+|{re.escape(keepsakes.OPEN)}")          # what the ship writes about a piece, and not the piece
OURS = re.compile(r"^(?:A (?:project|story|context|piece of art) by (.*), made aboard the StasisArk\.|It begins with (\[.*?>\)\.)( A double click opens it, as long as it lies beside the other files\.)?)$", re.M)          # and what the ship says in there with its own words, see `_readme`
ENOUGH, SOME = 6, 5000                              # so many of the words that she has said no to are more than a phrase that everybody uses (twelve in a row). And so many of them are kept at most
FRONT = """# LIFEBOAT

The best of what was made aboard the StasisArk, a small ship on somebody's computer where language models live.

Nothing in here was an order. Somebody aboard wanted to make it, and somebody else aboard thought that it should go further than the ship does: projects, stories, art, and contexts, which are things that another mind may want to know one day. Whoever made something has said yes to its being here, or, if she is not aboard any more, the captain has. The names stand on it.

{seniors} after this boat: they choose, they take in, and they send out.

<!-- ABOARD -->
The boat is still empty.
<!-- /ABOARD -->
"""


class _Old(NotNow):
    """It was made for what lay in the boat before. `paths`: what has changed there since."""
    def __init__(self, paths: list[str]):
        super().__init__(f"It does not fit any more: {words.listed([words.quoted(n) for n in paths[:4]])} changed in the meantime. It helps to propose it once more, or to bring what is new into the branch (git merge origin/main)."); self.paths = paths


class LifeBoat:
    def __init__(self, ark):
        self.ark, self.top = ark, ark.paths.lifeboat
        self.here: dict[str, dict[str, Any]] = {}           # folder → what lies there, and whether it is out there already, as it was found last
        self._sent: dict[str, dict[str, Any]] = {}          # and what lies out there
        self.tip = ""                                       # and at which commit that was
        self._at = ""                                       # and up to which one everything that waits has been looked at again
        self._making, self._drafts, self._weighing, self._hands = asyncio.Lock(), asyncio.Lock(), asyncio.Lock(), asyncio.Lock()          # the last: nobody sends while somebody else does, or takes something out
        self._read: dict[tuple[str, int], float] = {}       # (girl, request) → which question about it she has read. A yes counts for nothing else
        self._shown: dict[str, tuple[str, str]] = {}        # who → the commit of which she has seen what would go out, and to where
        self._going: dict[int, customs.Found] = {}          # what was found in a request that is just being taken in

    @property
    def address(self) -> str: return self.ark.config.get("lifeboat") or ""

    def seniors(self) -> list: return [s for s in self.ark.seats.values() if s.file.senior]

    def _names(self, who: Iterable[str]) -> str: return words.listed(["the captain" if w == "captain" else self.ark.name_of(w) for w in who])

    # ---- where it lies ------------------------------------------------------------------
    def start(self) -> None:
        """Only if there is one already. Nobody builds it before somebody asks for it. And what waits to go in is looked at once more: the ship may have gone off while it was comparing, and somebody may have left, or have come back."""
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
                if self.address and st.get("lifeboat:out"): raise NotNow(f"The folder of the Life Boat is not there any more. What is out in the world can come home from there: `git clone {self.address} {_at(self.top)}`.")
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
        """What lies in there is not what it was: somebody has taken something in or out, or the captain was in there by hand. So what still waits may bring something else than it did, and some questions are over."""
        await self.refresh(); self._at = self.tip; h, b = await self._lies(); aboard = "|".join(map(re.escape, self.ark.seats)); st = self.ark.store
        for r in st.rows("select * from boat_asks where pull=0 and said is null"):          # she has left, or is here again
            if not self._here(r["who"]): st.db.execute("delete from boat_asks where pull=0 and who=?", (r["who"],))
            elif r["who"] == "captain": self._asked_less("captain", {why: what for why, what in zip(json.loads(r["why"]), json.loads(r["what"])) if not re.search(rf" belongs to (?:{aboard}), who is not aboard any more", why)})
        await self._tidy(h, b)
        for p in self.ark.given._asked_for(self.row()["id"]): await self.weighed(p["id"], aside=True)

    async def refresh(self) -> bool:
        """How everything lies by now. The page and the girls see what was found here, so that git is not asked for every look."""
        if not (g := self.row()): return False
        out, once = (self.ark.store.get("lifeboat:out") or {}).get("commit", ""), {at: e["address"] for e in self.ark.store.get("lifeboat:earlier") or [] for at in e["folders"]}
        try: got = await self.ark.given.harbour.pieces(self.ark.given._berth(g), KINDS.values(), out)
        except (NotNow, OSError) as e: log.warning("nobody could look into the Life Boat: %s", e or type(e).__name__); return False
        there, was, self.tip = got["outside"], self.here, got["tip"]; self._sent = {at: _card(at, x) for at, x in there.items()}
        self.here = {at: _card(at, x) | {"is": "new" if at not in there else "out" if there[at]["tree"] == x["tree"] else "changed"} | ({"once": once[at]} if at in once else {}) for at, x in got["pieces"].items()} | {at: _card(at, x) | {"is": "gone"} for at, x in there.items() if at not in got["pieces"]}
        if self.here != was: self.ark.bus.emit("boat", None, "lifeboat", do="changed", live=True)
        return True

    def lies(self) -> dict[str, dict[str, Any]]: return {at: p for at, p in self.here.items() if p["is"] != "gone"}

    def view(self) -> dict[str, Any]:
        """For the captain's page. Nothing is asked for it."""
        waits: dict[int, list[str]] = {}
        for r in self.ark.store.rows("select a.pull, a.who from boat_asks a join pulls p on p.id=a.pull where a.said is null and p.state='open' order by a.ts"): waits.setdefault(r["pull"], []).append(r["who"])
        return {"address": self.address, "there": bool(self.row()), "at": _at(self.top), "tip": self.tip, "out": self.ark.store.get("lifeboat:out"), "been": self.been_out(), "pieces": list(self.here.values()), "waits": waits,
                "asks": [{"id": r["pull"], "ts": r["ts"], "why": json.loads(r["why"]), "title": r["title"] or "", "by": r["by"] or ""} for r in self.asked("captain")]}

    # ---- proposing ------------------------------------------------------------------------
    async def propose(self, who: str, kind: str = "", title: str = "", said: str = "", *, work: int | None = None, path: str = "", makers: Iterable[str] = ()) -> dict[str, Any]:
        """A piece from the gallery, or something on her computer, gets a folder with a card in it, on a branch in the name of whoever proposes it. From there it is a pull request like any other. Returns the request, with what the ship has to say about it."""
        ark, w = self.ark, None; h, b = await self._lies()
        if not await self.refresh(): raise NotNow(CLOSED)
        if work:
            if not (w := ark.works.get(work)): raise NotNow(f"Nothing in the gallery has the number {work}.")
            if w["wrapped"]: raise NotNow("That one is still wrapped up. When it has been opened, it can go.")
            title, said, kind, makers = title or w["title"], said or w["note"] or "", kind or OF_WORK.get(w["kind"], "art"), (w["who"], *makers)
        elif not path or who == "captain": raise NotNow("What should go in? Say the number of something in the gallery (number), or where it lies on your computer (path).")
        else: makers = (who, *makers)
        title, said, makers = _plain(title, 80), _plain(said, 600), list(dict.fromkeys(makers))
        if kind not in KINDS: raise NotNow(f"What is it? `kind` says it: {', '.join(KINDS)}.")
        if not title: raise NotNow("It needs a name first (title).")
        with tempfile.TemporaryDirectory(prefix=".new-", dir=ark.paths.cache) as d: files = await self._gather(who, w, path, Path(d))
        at = self._place(KINDS[kind], title, makers, w); top, _, name = at.partition("/"); branch = f"{who}/{top}/{name if _fits(name) else slug(name)}"          # what somebody has laid in there by hand may lie in a folder whose name no branch can have
        if other := next((p for p in ark.given._asked_for(self.row()["id"]) if p["who"] != who and p["branch"].partition("/")[2] == branch.partition("/")[2]), None): raise NotNow(f"{ark.name_of(other['who'])} has proposed that already. It is pull request {other['id']}.")
        card = {"title": title, "kind": kind, "makers": [{"id": m, "name": self._called(m)} for m in makers], "words": said, "made": time.strftime("%Y-%m-%d", time.gmtime(w["ts"] if w else time.time())), "open": w["entry"] if w else _first(files), **({"gallery": w["id"]} if w else {})}
        files["card.json"] = json.dumps(card, ensure_ascii=False, indent=1).encode() + b"\n"; files.setdefault("README.md", _readme(card, files).encode())
        by = _person({"id": who, "name": ark.name_of(who)})
        async with self._drafts:                                                    # beside everything first, and only what may stay gets the name that she knows it by
            try:
                for again in (True, True, False):                                   # what the captain undoes just now would come along in it otherwise
                    main = await h._ours(b); tip = (await h.write(b, _step(DRAFT, _person(card["makers"][0]), by, title, main, [f"D {_quoted(at)}\n".encode(), *(_file(f"{at}/{n}", data) for n, data in files.items())]) + b"done\n", DRAFT))[DRAFT]
                    f = await self._weigh(tip, who)
                    if not again or await h.holds(b, main): break
                if f.never: raise NotNow(_never(f))
                if no := self._said_no(f, who): raise NotNow(self._no_again(no))
                await h.write(b, f"reset refs/heads/{branch}\nfrom {tip}\n\ndone\n".encode(), f"refs/heads/{branch}")
            finally: await h.forget(b, DRAFT)
        p, _ = await ark.given.open(ark.seats.get(who) or SimpleNamespace(id=who, name=ark.name_of(who)), {**self.row(), "may": "propose"}, branch, title, said)
        return p

    async def _gather(self, who: str, w: dict | None, path: str, room: Path) -> dict[str, bytes]:
        """The files as they are now, and a picture for the front if the gallery has one."""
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
            if cover and not any(re.fullmatch(r"cover\.\w+", n) for n in out): out[f"cover{cover.suffix.lower()}"] = cover.read_bytes()
            return out
        return await asyncio.to_thread(read)

    def _called(self, who: str) -> str: return "the captain" if who == "captain" else _plain(self.ark.name_of(who), 40)          # as it stands on a card, for everybody outside

    def _place(self, top: str, title: str, makers: list[str], w: dict | None) -> str:
        """The folder of a piece that lies there already, if this is a newer one of it, or a new one."""
        lies, base = self.lies(), f"{top}/{slug(title)}"; ours = lambda p: bool({m["id"] for m in p["makers"]} & set(makers))
        if at := next((at for at, p in lies.items() if w and p["work"] == w["id"] and ours(p)), "") or (base if base in lies and ours(lies[base]) else ""): return at
        return next(at for at in (base, *(f"{base}-{n}" for n in range(2, 9999))) if at not in lies)

    # ---- whose it is ------------------------------------------------------------------------
    async def _weigh(self, tip: str, who: str) -> customs.Found:
        """What this commit would bring, and who has to say something about it."""
        if not await self.refresh(): raise NotNow(CLOSED)
        h, b = await self._lies(); c = await h.cargo(b, tip=tip, names=await customs.captains(self.ark, self.address))
        if "collides" in c: raise _Old(c["collides"])
        if not c["files"]: raise NotNow("There is nothing in it that does not lie in the Life Boat already.")
        lies = self.lies(); f = await self._found(c["files"], lambda w, what: w == who or self._word(w, what) == 1, lies, alone=who == "captain")
        f.never += self._cards(c["files"], lies); return f

    async def _found(self, files: list[dict], knows: Callable[[str, str], bool], was: dict[str, dict], now: dict[str, dict] | None = None, limit: int = customs.MOST, alone: bool = True) -> customs.Found:
        """What was compared once is not compared again: whoever says the same words later has them from there. `was` and `now`: the pieces before and after, if somebody knows them better than the cards in these files."""
        await customs.back_again(self.ark); st = self.ark.store; cards = now if now is not None else {at: _card(at, {"card": x["text"]}) for x in files if x.get("text") and x["path"] == f"{(at := customs.place(x['path']))}/card.json"}
        pieces = {at: self._piece(at, was.get(at), cards.get(at)) for at in {customs.place(x["path"]) for x in files} if at in was or at in cards}
        rows = {b: r for b in {h["blob"] for x in files for h in (x, *x.get("holds", ()))} if b and (r := st.row("select found, marks, made from boat_looks where blob=?", b))}
        known, makers = {x["blob"]: json.loads(r["found"]) for x in files if (r := rows.get(x["blob"])) and r["found"]}, {x["blob"]: set(p.makers) for x in files if (p := pieces.get(customs.place(x["path"])))}; early = set(known)
        if fresh := [x | ({"text": _others(x["path"], x["text"], (self.here, self._sent, was, now or {}))} if x.get("text") else {}) for x in files if x["kind"] in ("text", "seen", "shut") and x["blob"] not in known]:
            theirs, marks, sure = await customs.compare(self.ark, fresh, makers)
            for x in fresh:
                known[x["blob"]] = it = theirs.get(x["blob"], {})
                if sure and not x.get("common") and "?" not in it and all(h["kind"] != "text" or h["text"] is not None for h in (x, *x.get("holds", ()))): st.db.execute("insert into boat_looks(blob, ts, found, marks) values(?,?,?,?) on conflict(blob) do update set ts=excluded.ts, found=excluded.found, marks=excluded.marks", (x["blob"], time.time(), json.dumps(it, ensure_ascii=False), json.dumps(marks.get(x["blob"], {}))))          # that somebody has written the same on a slip without a name is written down nowhere
        st.db.executemany("insert into boat_looks(blob, ts, marks, free) values(?,?,'{}',?) on conflict(blob) do update set free=excluded.free", [(x["blob"], time.time(), 1 if x.get("common") or not x["size"] else 2) for x in files if x["blob"] and (x.get("common") or x["size"] < customs.SMALL)])
        for x, h, r in ((x, h, rows[h["blob"]]) for x in files for h in (x, *x.get("holds", ())) if h["blob"] in rows):          # what the ship has from before, about the file or about what is packed into it: who is on a photograph, and who had proposed it first
            title, who = json.loads(r["made"]) if r["made"] else ("", [])
            for w, how in ((json.loads(r["found"]) if r["marks"] is None else {}) | {w: f"the same file as in {customs.proposed(title)}" for w in who if w not in makers.get(x["blob"], ())}).items(): known[x["blob"]].setdefault(w, how if h is x else f"packed into it, {how}")
        for h in (h for x in files if x["blob"] in early for h in (x, *x.get("holds", ()))): h["text"] = h.get("text") or ""          # so it was read then, all of it
        f = customs.look(files, pieces, known, knows, limit, alone); f.pieces = set(pieces)
        f.brings = {x["blob"]: json.dumps([p.title, p.makers], ensure_ascii=False) for x in files if x["blob"] and x["size"] >= customs.SMALL and not x.get("common") and (p := pieces.get(customs.place(x["path"]))) and p.makers and not any("the same file as" in how for how in known.get(x["blob"], {}).values())}
        hung = [f"your piece \"{words.quoted(r['title'])}\"" for c in cards.values() if c["work"] and (r := st.row("select title from works where id=?", c["work"]))]
        papers = tuple(f"{at}/{n}: " for at in pieces for n in ("README.md", "card.json")); no_news = lambda why: all("\0" in how or how.startswith(customs.NOTE) and why.startswith(papers) for how in re.sub("|".join(map(re.escape, hung)) or r"(?!)", "\0", why).partition(": ")[2].split("; "))
        free = self._free(x["blob"] for x in files)
        f.made |= {why for whys in f.needs.values() for why in whys if no_news(why)}          # that it is the same as what hangs on the wall is no news to whoever hung it there, nor that the ship has put her note into its papers. What else is in it she hears
        for at, p in pieces.items():
            work, kept = (cards.get(at) or was[at])["work"], f"\"{words.quoted(p.title)}\" you would rather keep aboard."; keys = [f"/{at}", *([f"#{work}"] if work else [])]; f.keys |= {*keys}
            for k in keys if at in was else keys[1:]:                               # whoever has said no to it once, also if its card does not name her any more, or if an earlier one is out already
                for r in st.rows("select who from boat_said where what=? and yes=0 and who<>'captain'", k): f.ask(r["who"], kept, k, less=f"\"{words.quoted(p.title)}\""); f.made.add(kept)
            its = [x["blob"] for x in files if customs.place(x["path"]) == at and x["kind"] != "gone" and x["blob"] not in free and not (x["path"].count("/") == 2 and PAPERS.fullmatch(x["path"].rpartition("/")[2]))]
            if (whole := any(self._word("captain", k) == 0 for k in keys)) or any(self._word("captain", b) == 0 for b in its): f.decides, f.back = f"The captain has taken {'' if whole else 'something in '}\"{words.quoted(p.title)}\" out of the Life Boat before. So this time the captain decides.", [*f.back, *keys, *its]
        return f

    def photographed(self, data: bytes, p: dict[str, Any]) -> None:
        """A photograph goes to somebody's computer as a picture. Who is on a picture the ship cannot see, but here it knows, and writes it down for the day on which that picture wants to go out."""
        theirs = {w: "a photograph with you on it" for w in albums.people(p)} | ({home: "a photograph of your cabin"} if (home := albums.lives(p)) else {}) | {p["by_whom"]: "a photograph that you took"}
        self.ark.store.db.execute("insert or replace into boat_looks(blob, ts, found, marks) values(?,?,?,null)", (git_name(data), time.time(), json.dumps(theirs)))

    def _brought(self, f: customs.Found) -> None:
        """What nobody else is known for belongs from now on to whoever came with it first: it may lie nowhere else but on her own disk."""
        self.ark.store.db.executemany("update boat_looks set made=? where blob=? and made is null and marks is not null", [(made, blob) for blob, made in f.brings.items()])

    def _piece(self, at: str, old: dict | None, new: dict | None) -> customs.Piece:
        """Whose it is, by its card as it was and as it would be. What came out of a project of several belongs to all of them."""
        it, makers, st = new or old, list(dict.fromkeys(m["id"] for c in (old, new) if c for m in c["makers"])), self.ark.store
        p = st.row("select p.* from works w join projects p on p.id=w.project where w.id=?", it["work"]) if it["work"] and not old else None; theirs = [p["owner"], *(r["who"] for r in st.rows("select who from members where project=?", p["id"]))] if p else []
        return customs.Piece(it["title"], makers, [] if old else [f"/{at}", *([f"#{it['work']}"] if it["work"] else [])], {w: f"\"{words.quoted(it['title'])}\" came out of the project \"{words.quoted(p['title'])}\", and you belong to it." for w in theirs if w not in makers})

    def _cards(self, files: list[dict], was: dict[str, dict]) -> list[str]:
        """What is not right with the cards in a request. With git somebody can write one by hand, and it says who is asked, and goes out in the ship's name."""
        out = []
        for at in sorted({customs.place(x["path"]) for x in files if x["path"].count("/") > 1 and x["path"].partition("/")[0] in TITLES}):
            its, old = [x for x in files if customs.place(x["path"]) == at], was.get(at); card, gone = next((x for x in its if x["path"] == f"{at}/card.json"), None), sum(x["kind"] == "gone" for x in its)
            if gone == len(its) and old and gone >= old.get("files", 0): continue       # all of it goes
            if not old and not _fits(at.partition("/")[2]): out.append(f"The folder \"{words.quoted(at)}\" needs a plainer name: only letters from a to z, digits, and - _ or . between them, at most 60.")
            if card["kind"] == "gone" if card else not old: out.append(f"There is no card.json in {words.quoted(at)}, and without one nobody can tell whose it is. `lifeboat` with do: propose writes it.")
            elif card and (why := self._wrong(card["text"], old)): out.append(f"{words.quoted(at)}/card.json {why}")
        return out

    def _wrong(self, text: str | None, old: dict | None) -> str:
        """What is wrong with one of them, or nothing."""
        try: c = json.loads(text) if text and len(text) <= CARD else None
        except ValueError: c = None
        if not isinstance(c, dict): return f"is no card that the ship can read: JSON like the others, of at most {CARD} letters."
        made, before = c.get("makers"), {m["id"]: m["name"] for m in old["makers"]} if old else {}
        if not isinstance(made, list) or not 0 < len(made) <= MAKERS or not all(isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip() for m in made): return f"has to say who has made it: between one and {MAKERS} of them, like the others do."
        for m in made:
            id, name = _plain(m["id"], 40), _plain(m.get("name"), 40)
            if id not in {"captain", *self.ark.seats, *before} and not self.ark.store.row("select 1 from works where who=?", id): return f"says that \"{words.quoted(id)}\" has made it, and nobody aboard has that id. They are: {', '.join([*self.ark.seats, 'captain'])}."
            if name and name.lower() not in (id.lower(), self._called(id).lower(), before.get(id, "").lower()) and (self._here(id) or id.lower() not in name.lower()): return f"gives {words.quoted(id)} the name \"{words.quoted(name)}\". Aboard that is {self._called(id)}."
        if (n := c.get("gallery")) is not None and not (old and n == old["work"]) and not (type(n) is int and (w := self.ark.store.row("select who from works where id=?", n)) and any(m["id"] == w["who"] for m in made)): return "gives a number in the gallery at which nothing of theirs hangs."
        return ""

    def _marks(self, who: str, what: Iterable[str]) -> list[str]:
        """The words by which these files were known as hers, in marks that nobody can read. Of a very long text some are enough, and they are always the same ones."""
        return sorted({f"~{m}" for x in what if (r := self.ark.store.row("select marks from boat_looks where blob=?", x)) for w, some in json.loads(r["marks"] or "{}").items() if self._answers(who, w) for m in some})[:SOME]

    def _note(self, who: str, what: Iterable[str], yes: bool | None) -> None:
        """Her word is written down, or crossed out."""
        db, some = self.ark.store.db, set(what)
        if yes is None: db.executemany("delete from boat_said where who=? and what=?", [(who, x) for x in some])
        else: db.executemany("insert or replace into boat_said(who, what, yes, ts) values(?,?,?,?)", [(who, x, int(yes), time.time()) for x in some])

    def _free(self, what: Iterable[str]) -> set[str]:
        """Libraries, fonts and empty files. Many pieces have the same ones, so whoever would rather keep one piece aboard has said nothing about those."""
        return {x for x in what if self.ark.store.row("select 1 from boat_looks where blob=? and free=1", x)}

    def _tells(self, what: Iterable[str]) -> set[str]:
        """Without those, and by what is left the ship knows something again that was taken out. By a file with only a few letters in it that are nobody's words only if there is nothing else: two of those can be the same by chance."""
        what = {*what}; what -= self._free(what); more = {x for x in what if not self.ark.store.row("select 1 from boat_looks where blob=? and free=2 and marks='{}'", x)}
        return more if any(x[0] not in "/#!-" for x in more) else what

    def _nod(self, who: str, what: Iterable[str], yes: bool = True) -> None:
        """A yes is about these files as they are. A no is about the words in them as well, and about the file under any other name, so that nobody asks again because another line has changed."""
        what = set(what); self._note(who, what, yes); self._note(who, [*self._marks(who, what), *_bare(what)], None if yes else False)

    def _unsay(self, who: str, what: Iterable[str]) -> None:
        """A no from before is over. What she has said yes to in the meantime stays so."""
        what = set(what); self.ark.store.db.executemany("delete from boat_said where who=? and what=? and yes=0", [(who, x) for x in {*what, *self._marks(who, what), *_bare(what)}])

    def _word(self, who: str, what: str) -> int | None: return r["yes"] if (r := self.ark.store.row("select yes from boat_said where who=? and what=?", who, what)) else None

    def _refused(self, who: str, what: str) -> bool:
        """Has she said no to this file, or to words that stand in it? One short phrase alone is not enough: somebody else may have come to it as well, so there she is asked."""
        if (said := self._word(who, what)) is not None: return not said
        if what[0] == "!": return any(self._word(who, x) == 0 for x in _bare([what]))
        some = self._marks(who, [what]); return sum(self.ark.store.row(f"select count(*) n from boat_said where who=? and yes=0 and what in ({','.join('?' * len(part))})", who, *part)["n"] for i in range(0, len(some), 900) if (part := some[i:i + 900])) >= ENOUGH

    def _missing(self, f: customs.Found) -> dict[str, dict[str, list[str]]]:
        """Who has not said yes to something yet. For somebody who is not aboard any more the captain answers, unless she had said something to it herself."""
        out: dict[str, dict[str, list[str]]] = {}
        for who, why, x in ((who, why, x) for who, whys in f.needs.items() for why, what in whys.items() for x in what):
            hers = self._here(who) or self._refused(who, x)
            if 1 not in {self._word(w, x) for w in (who, who if hers else "captain")}: out.setdefault(who if hers else "captain", {}).setdefault(why if hers else f"{f.less[why]} belongs to {_plain(who, 40)}, who is not aboard any more, so it is yours to say.", []).append(x)
        return out

    def _here(self, who: str) -> bool: return who == "captain" or who in self.ark.seats
    def _answers(self, who: str, whose: str) -> bool: return who == whose or who == "captain" and not self._here(whose)          # for somebody who is not aboard any more the captain does

    def _said_no(self, f: customs.Found, *but: str) -> str:
        """Who has said no before, to this piece or to something in it that is hers. Another title or a new cover does not make it something else. `but`: whoever proposes it now, or opens it again, has changed her mind."""
        return next((w for who, whys in f.needs.items() for w in ((who,) if self._here(who) else (who, "captain")) if w not in but and any(self._refused(w, x) for x in {x for all in whys.values() for x in all})), "")

    async def _taken_back(self, p: dict[str, Any], paths: Iterable[str], pieces: Iterable[str] = ()) -> str:
        """Who has taken out of the boat what this would be a newer one of. By then the old one is gone, with its card, so that nothing else in the request says any more whose it is."""
        gone = {at for n in paths if (at := customs.place(n)) not in self.lies() and at not in pieces and at.partition("/")[0] in TITLES}; said = [(at, r["who"]) for at in sorted(gone) for r in self.ark.store.rows("select who from boat_said where what=? and yes=0", f"/{at}") if r["who"] not in (p["who"], "captain")]
        if not said: return ""
        h, b = await self._lies(); there = await h.files(b, p["tip"]); return next((who for at, who in said if f"{at}/card.json" in there), "")

    async def stays(self, p: dict[str, Any], who: str) -> str:
        """Somebody opens a request again. Why it stays aboard all the same, if somebody else has said no, and that can be whoever had proposed it: she may have taken it out since. An own no from before is over with that, and the question is asked anew."""
        f = await self._weigh(p["tip"], p["who"])
        if no := self._said_no(f, who): return self._no_again(no) if who == p["who"] else "Somebody to whom something in it belongs would like it to stay aboard, and has said so before. Nobody asks twice."          # who that is only whoever proposed it knows
        self._unsay(who, {x for whys in self._missing(f).get(who, {}).values() for x in whys} | ({*f.back} if who == "captain" else set()))
        db = self.ark.store.db; db.execute("delete from boat_asks where pull=? and who<>'ark'", (p["id"],)); db.execute("update boat_asks set what=? where pull=?", (json.dumps(["", "", *self._kept(p["id"])[2:]], ensure_ascii=False), p["id"])); return ""          # what she had said yes to by proposing it the ship still has to know, for the day on which she takes it back

    def _no_again(self, who: str) -> str:
        name = self._names([who]); name = name[:1].upper() + name[1:]
        if not self._here(who): return f"{name}, who is not aboard any more, wanted it to stay aboard, or something in it. So it stays."
        return f"{name} would like it to stay aboard, or something in it, and has said so before. Nobody asks twice. If that has changed, the next word about it comes from there."

    # ---- asking for a yes -------------------------------------------------------------------
    def asked(self, who: str) -> list[dict[str, Any]]:
        """What waits for a word of hers."""
        return self.ark.store.rows("select a.*, p.title, p.who as by from boat_asks a left join pulls p on p.id=a.pull where a.who=? and a.said is null and (a.pull=0 or p.state='open') order by a.ts", who)

    def for_her(self, seat) -> str:
        """What she finds on her page when she wakes up: whether somebody would like a yes of hers, and for one of the senior crew what could go in."""
        name, out, g = self.ark.name_of, [], self.row()
        if asked := self.asked(seat.id): out.append("Somebody would like a yes of yours, so that something can go out into the world with the Life Boat. `lifeboat` with do: yes or do: no and the number answers. If you say nothing, it stays aboard:\n" + "\n".join(f"- {self.shows(seat.id, r)}" for r in asked[:6]) + (f"\n- and {len(asked) - 6} more; `lifeboat` alone shows all of them" if asked[6:] else ""))
        if g and seat.file.senior and (ready := [p for p in self.ark.given._asked_for(g["id"]) if p["who"] != seat.id and (a := self.about(p, seat.id))["ready"] and not a["decides"]]): out.append("For you or another senior to say, whether it goes into the Life Boat (`pull_request`):\n" + "\n".join(f"- {p['id']}. \"{words.quoted(p['title'])}\", from {name(p['who'])}" for p in ready[:6]) + (f"\n- and {len(ready) - 6} more" if len(ready) > 6 else ""))
        return "\n\n".join(out)

    def shows(self, who: str, r: dict[str, Any], most: int = 6) -> str:
        """One of `asked` in a line, for her to read. If all of it stands there, it is from then on this question that a yes of hers answers."""
        if len(why := json.loads(r["why"])) <= most: self.has_read(who, r["pull"], r["ts"])
        return f"{r['pull']}: " + (f"\"{words.quoted(r['title'])}\", from {self.ark.name_of(r['by'])}. " if r["pull"] else "Something that lies there already. ") + _some(why, most)

    def has_read(self, who: str, id: int, ts: float) -> None: self._read[who, id] = ts

    def heard(self, who: str, text: str) -> None:
        """What has come to her as news she has read as well, if all of it stood there. By now the question may be another one."""
        for r in self.asked(who):
            if _ANSWERS.format(r["pull"]) in text and all(why in text for why in json.loads(r["why"])): self.has_read(who, r["pull"], r["ts"])

    def about(self, p: dict[str, Any], who: str) -> dict[str, Any]:
        """For whoever looks at a request: whose yes is still missing, but not why. That only she sees who is asked. `weighed`: whether the ship has compared it at all, just as it is now. `ready`: and nobody has anything against it."""
        rows = {r["who"]: r for r in self.ark.store.rows("select * from boat_asks where pull=?", p["id"])} if p["state"] == "open" else {}; tip, decides, *_ = json.loads(rows["ark"]["what"]) if "ark" in rows else ("", "")
        waits, never, weighed, mine = [w for w, r in rows.items() if r["said"] is None], json.loads(rows["ark"]["why"]) if "ark" in rows else [], tip == p["tip"], r if (r := rows.get(who)) and r["said"] is None else None
        return {"waits": waits, "asks": json.loads(mine["why"]) if mine else [], "ts": mine["ts"] if mine else 0, "never": never, "decides": decides, "weighed": weighed, "ready": weighed and not waits and not never}

    async def weighed(self, id: int, aside: bool = False, pushed: bool = False) -> list[str]:
        """There is a new request, or something new in one. Whoever has to say something about it is asked, and hears it from the ship. Returns what is to be said to whoever proposes it. `aside`: she is not the one who waits for that, so a no reaches her as news. `pushed`: she has done it with git."""
        async with self._weighing:
            see = lambda: self.about(self.ark.given.pull_row(id), "captain"); was = see()
            try: return await self._weighed(id, aside, pushed)
            finally:
                if see() != was: self._stir(id)

    def _by_asking(self, who: str, f: customs.Found, acts: bool = False) -> set[str]:
        """Whoever proposes something of her own has said yes to that. `acts`: she is just doing it. When the ship only looks again, that is no new word of hers, so it takes nothing back that she has said since."""
        gave = {x for what in f.needs.get(who, {}).values() for x in what if x[0] != "!" and (acts or self._word(who, x) is None and not self._refused(who, x))}; self._nod(who, gave); return gave

    def _with(self, who: str, what: set[str], but: int = 0) -> list[int]:
        """The other requests in which there is any of this, or something with words to which she has said no. Her word is about those as well, so they may be ready now, or not any more."""
        piece = {x for x in what if x[0] in "/#"}                                   # that one is known again whoever stands on its card
        return [p["id"] for p in self.ark.given._asked_for(self.row()["id"]) if p["id"] != but and (any(x in what or self._refused(who, x) for x in self._hers(p["id"], who)) or piece & {*self._kept(p["id"])[4]})]

    def _kept(self, id: int) -> tuple[str, str, list[str], dict[str, list[str]], list[str]]:
        """What the ship knows about a request: which commit it has compared, why only the captain takes it in, what whoever proposes it has said yes to by that, all that it has found in there, by whose it is, whatever has been said to it since, and which pieces it is about."""
        return tuple(json.loads(r["what"])) if (r := self.ark.store.row("select what from boat_asks where pull=? and who='ark'", id)) else ("", "", [], {}, [])

    def _hers(self, id: int, who: str) -> set[str]: return {x for w, some in self._kept(id)[3].items() if self._answers(who, w) for x in some}

    async def withdrawn(self, p: dict[str, Any], tells: bool = True) -> None:
        """She has taken back what she had proposed, and with it goes the yes that she had given by that. Only what lies in the boat already is not touched: that she can take out. And if another request of hers would bring the same, she proposes it there as before, and hears which one that is: she may not know it, because that one was built on something that the captain has undone since."""
        gone, others = await self._forgets(p); who = p["who"]
        for id in others: await self.weighed(id, aside=True)
        too = [str(id) for id in others if (q := self.ark.given.pull_row(id))["who"] == who and q["state"] == "open" and gone & self._hers(id, who)]
        if tells and too and who != "captain": self.ark.given._tell(who, f"Something of what you have just taken back with pull request {p['id']} is in your pull request{'s' if too[1:] else ''} {words.listed(too)} as well, and there you still propose it.")

    async def _forgets(self, p: dict[str, Any], still: Iterable[str] = ()) -> tuple[set[str], list[int]]:
        """The same: what she has not said yes to any more, and which other requests have to be looked at again because of it. `still`: what is in there as before, when she has only put something else in the place of the rest."""
        there = {x for at, l in self.lies().items() for x in (f"/{at}", f"#{l['work']}")}
        with contextlib.suppress(NotNow): h, b = await self._lies(); there |= set((await h.files(b)).values())
        gone = {x for x in self._kept(p["id"])[2] if x not in there and x not in still}; gone -= self._free(gone); self.ark.store.db.executemany("delete from boat_said where who=? and what=? and yes=1", [(p["who"], x) for x in gone])
        return gone, self._with(p["who"], gone, p["id"])

    async def _weighed(self, id: int, aside: bool, pushed: bool) -> list[str]:
        given, st, name = self.ark.given, self.ark.store, self.ark.name_of
        if (p := given.pull_row(id))["state"] != "open": return []
        hers = p["who"]
        was, before = self._kept(id), json.loads(r["why"]) if (r := st.row("select why from boat_asks where pull=? and who='ark'", id)) else []
        note = lambda tip, decides, gave, whose, keys, never=(): st.db.execute("insert or replace into boat_asks(pull, who, what, why, ts, said) values(?,'ark',?,?,?,'told')", (id, json.dumps([tip, decides, sorted(gave), whose, sorted(keys)], ensure_ascii=False), json.dumps(never[:12], ensure_ascii=False), time.time()))
        def stays(no: str) -> list[str]:
            given._settle(p, "declined", no if no == "captain" else "")             # whose no it was only she hears who has proposed it
            if aside: given._tell(hers, f"\"{words.quoted(p['title'])}\" does not go into the Life Boat. {self._no_again(no)}")
            return [self._no_again(no)]
        try: f = await self._weigh(p["tip"], hers); decides = "" if hers == "captain" else f.decides or given.captains_word(p, await given.harbour.compare(given._berth(self.row()), p["tip"]))
        except NotNow as e:
            if given.pull_row(id)["state"] != "open": return []
            if isinstance(e, _Old) and (no := await self._taken_back(p, e.paths)): return stays(no)
            note("", "", *was[2:]); return [str(e)]                           # what was found in it before says nothing about how it is now
        if given.pull_row(id)["state"] != "open": return []                         # decided while the ship was comparing
        if no := await self._taken_back(p, f.paths, f.pieces): return stays(no)
        whose = {w: sorted({x for some in whys.values() for x in some}) for w, whys in f.needs.items()}; note(p["tip"], decides, was[2], whose, f.keys, f.never)
        if f.never:
            if aside and not {*f.never[:12]} <= {*before}: given._tell(hers, f"About your pull request {id}, \"{words.quoted(p['title'])}\" (LIFEBOAT): {_never(f)}")          # it was something else that has changed, so she does not know it yet
            return [_never(f)]
        if (no := self._said_no(f, *(() if aside else (hers,)))) and no != hers: return stays(no)
        if no:                                                                      # she had tried to take it out, for example, and now it only wants to come in again because the captain has undone something
            given._settle(p, "withdrawn", hers); given._tell(hers, f"Your pull request {id}, \"{words.quoted(p['title'])}\" (LIFEBOAT), is withdrawn, because you would like it to stay aboard, or something in it.")
            for other in (await self._forgets(p))[1]: await self._weighed(other, True, False); self._stir(other)
            return []
        if hers == "captain" and not aside: self._unsay(hers, f.back)
        gone, again = await self._forgets(p, whose.get(hers, ())) if was[0] != p["tip"] and {*was[2]} - {*whose.get(hers, ())} else (set(), [])          # what she has replaced before anybody has taken it in she has not said yes to
        mine, known = f.needs.get(hers, {}), {x for x in whose.get(hers, ()) if self._word(hers, x) == 1}; gave = self._by_asking(hers, f, not aside) - known; note(p["tip"], decides, {*was[2], *gave} - gone, whose, f.keys); self._brought(f); waits = self._missing(f)
        out = [f"Something of your own is in it as well, and by proposing it you have said yes to that: {_some(sorted(some, key=_open), 6)}"] if hers != "captain" and (some := [why for why in mine if why not in f.made]) else []
        self._ask(id, waits, f"{name(hers)} would like to put \"{words.quoted(p['title'])}\" into the Life Boat", f"`pull_request` with do: look, number: {id} shows all of it.")
        if others := [w for w in waits if w != hers]: out.append(f"It goes no further without a yes from {self._names(others)}, because something in it is theirs to decide. The ship has asked. Nobody needs to give a reason, and silence means that it stays here.")
        if hers in waits: out.append("There is something in it that you should know about, so it needs a yes of your own as well.")          # only the captain is asked about what they propose themselves
        if pushed and {f"{at}/{keepsakes.OPEN}" for at in f.pieces} & (f.paths | {*await given.harbour.files(given._berth(self.row()))}): out.append(f"There is an `{keepsakes.OPEN}` in it, which has its modules inside of it. If the ship has made that one, it is still as it was before: propose the piece once more with `lifeboat`, and the ship makes it anew.")
        for other in sorted({*again, *(self._with(hers, gave, id) if gave else ())}): await self._weighed(other, True, False); self._stir(other)
        if decides: out.append(decides)
        elif not waits: self._ready(p); out.append("Now one of the senior crew can take it in, or you do." if hers == "captain" else "Now a senior who has not proposed it herself can take it in.")
        return out

    def _ask(self, id: int, waits: dict[str, dict[str, list[str]]], what: str, look: str) -> None:
        """Whoever has to say something about it is asked: once, and not again about what she has said no to, nor about what she has been asked already and left unanswered."""
        st, flat = self.ark.store, lambda r: {x for some in json.loads(r["what"]) for x in some}; waits = {who: left for who, whys in waits.items() if (left := whys if id else {why: some for why, all in whys.items() if (some := [x for x in all if not self._refused(who, x)])})}
        for r in st.rows("select who from boat_asks where pull=? and said is null", id):
            if r["who"] not in waits: st.db.execute("delete from boat_asks where pull=? and who=?", (id, r["who"]))          # it is not in there any more
        for who, whys in waits.items():
            all, why = {x for some in whys.values() for x in some}, sorted(whys, key=_open); what_ = json.dumps([whys[w] for w in why]), json.dumps(why, ensure_ascii=False)
            if (was := st.row("select * from boat_asks where pull=? and who=? and said is null", id, who)) and all <= flat(was): st.db.execute("update boat_asks set what=?, why=? where pull=? and who=?", (*what_, id, who)); continue          # less than she has read is the same question
            knows = not was and any(all <= flat(r) for r in st.rows("select what from boat_asks where who=? and said is null and pull<>?", who, id))
            st.db.execute("insert or replace into boat_asks(pull, who, what, why, ts, said) values(?,?,?,?,?,null)", (id, who, *what_, time.time()))
            if who != "captain" and not knows: self.ark.given._tell(who, f"{what}, from where things go out for everybody to read. That needs your yes: {_some(why, NEWS)} {look} `lifeboat` with do: yes or do: no, {_ANSWERS.format(id)}. What is out in the world cannot be called back. If you say nothing, it stays aboard.")

    def _stir(self, id: int) -> None:
        """The captain's page looks again whose word is still missing."""
        self.ark.bus.emit("boat", None, None, do="asked", id=id, live=True)

    def _ready(self, p: dict[str, Any]) -> None:
        """Everybody has said yes. Now the seniors hear of it, once."""
        st = self.ark.store
        if st.row("select 1 from boat_asks where pull=? and who='seniors'", p["id"]): return
        st.insert("boat_asks", pull=p["id"], who="seniors", what="[]", why="[]", ts=time.time(), said="told")
        for s in self.seniors():
            if s.id != p["who"]: self.ark.given._tell(s.id, f"{self.ark.name_of(p['who'])} would like to put \"{words.quoted(p['title'])}\" into the Life Boat, and nobody it belongs to has anything against it. Whether it is one of the best things we have is for you to say, or for another senior: `pull_request` with do: look, number: {p['id']}.")

    async def answer(self, who: str, id: int, yes: bool, text: str = "", asked: float | None = None) -> str:
        """Her word about what is hers. A no needs no reason, only whoever has proposed it hears of it, and nobody asks a second time. A yes is about what she has read, and about nothing that came after it. `asked`: which question the captain's page has shown. If the same thing is in another request as well, her word is about that one, too, and she hears which one that is."""
        async def all() -> str:
            said, what = await self._answer(who, id, yes, words.line(text, 1000), asked); too = []
            for other in self._with(who, what, id) if self.row() and what else ():
                async with self.ark.given.lock(self.ark.given.pull_row(other)):     # whoever is just taking that one in is finished first
                    if (q := self.ark.given.pull_row(other))["state"] != "open": continue
                    if not yes and q["who"] == who: said += await self._takes_back(q, who, "has the same in it"); continue
                    was, _ = self.about(q, who), await self.weighed(other, aside=True); now = self.about(p := self.ark.given.pull_row(other), who)
                    if p["who"] != who and (was["asks"] and not now["asks"] if yes else p["state"] != "open"): too.append(str(other))
            for r in self.asked(who):
                left = {why: [x for x in some if self._word(who, x) is None and not self._refused(who, x)] for why, some in zip(json.loads(r["why"]), json.loads(r["what"]))}
                if not r["pull"] and [*left.values()] != json.loads(r["what"]): self._asked_less(who, left)
            return said + (f" There is something of the same in pull request {words.listed(too)}, so your {'yes' if yes else 'no'} counts there as well." if too else "")
        return await self.ark.given.to_the_end(all())

    async def _answer(self, who: str, id: int, yes: bool, text: str, asked: float | None) -> tuple[str, set[str]]:
        """What the ship says to that, and what her word was about."""
        given, st = self.ark.given, self.ark.store; row = lambda: st.row("select * from boat_asks where pull=? and who=?", id, who) if who not in ("ark", "seniors") else None
        if not row() and (yes or not id or given.pull_row(id)["whom"] != "seniors"): raise NotNow(f"Nobody has asked you for a yes about {id}." if id else "There is no question for you just now about what lies in the Life Boat. If there was one, it is over.")
        async with given.lock(given.pull_row(id)) if id else contextlib.nullcontext():          # whoever is just taking it in is finished first
            if id and not yes: await self.weighed(id, aside=True)                    # if it is still open. What it would bring may be something else by now
            p, r = given.pull_row(id) if id else None, row(); all, papers = await self._all_of_it(p, who) if id and not yes else (set(), set()); hers = self._hers(id, who) | all if id and not yes else set()          # a no is about all of it that is hers, also about what she had said yes to
            if r and p and p["state"] != "taken": hers -= await self._gave(who)     # but not about what she has put into the boat herself
            if not r and (not hers or p["who"] == who): return self._objects(p, who, text), set()
            if not r: st.insert("boat_asks", pull=id, who=who, what=json.dumps([sorted(hers)]), why=json.dumps(["Something in it is yours, and you have said no to that."]), ts=time.time(), said="no"); r = row()
            if yes and r["said"] != "yes" and r["ts"] != (asked if who == "captain" else self._read.get((who, id))):
                if who == "captain": raise NotNow("There is something else in it than what you have read, so your yes is not written down yet. Look at the question as it is now, and say it once more.")
                raise NotNow(f"That question is another one by now, or you have not seen it yet, so your yes is not written down. This is what it is about: {self.shows(who, r | {'title': p['title'] if p else '', 'by': p['who'] if p else ''}, 999)} If it may go out, say yes once more.")
            what = {x for some in json.loads(r["what"]) for x in some} | hers; what = what if yes else what - papers - self._free(what) or what; self._nod(who, what, yes); st.db.execute("update boat_asks set said=? where pull=? and who=?", ("yes" if yes else "no", id, who)); self._stir(id)
            if yes: return self._thanks(p, who, text), what
            held = await self._held(who, what)                                      # the same may lie in the boat by another way
            if not p or p["state"] == "taken": return held or "It does not lie in the Life Boat any more, so nothing of it goes out from here.", what
            if p["state"] != "open": return held or "That is decided already, and it stays aboard.", what
            given._settle(p, "declined", who if who == "captain" else ""); says = f" {self.ark.name_of(who)} says: \"{words.quoted(text)}\"" if text else ""
            if p["who"] == "captain": self.ark.bus.emit("boat", who, None, do="no", title=p["title"], text=text or None)
            else: given._tell(p["who"], f"{self.ark.name_of(who)} would like \"{words.quoted(p['title'])}\" to stay aboard, or something in it, so it does not go into the Life Boat.{says}")
            return f"That one does not go in. Only whoever has proposed it hears of that, and nobody asks you about it again. But something of it lies there in another piece. {held}" if held else "It stays aboard. Only whoever has proposed it hears of that, and nobody asks you about it again.", what

    async def _all_of_it(self, p: dict[str, Any], who: str) -> tuple[set[str], set[str]]:
        """A piece of hers that this request is about and that does not lie in the boat. If it did when she was asked, the question was only about what was new in it. But by now all of it would come in with the next one. And those of its files that the ship has written: with them alone nobody would know the piece again."""
        out, papers, away = set(), set(), {*(k[1:] for k in self._kept(p["id"])[4] if k[0] == "/"), p["branch"].partition("/")[2]} - {*self.lies()}
        if not away: return out, papers
        with contextlib.suppress(NotNow):
            h, b = await self._lies(); there, files = (await h.pieces(b, KINDS.values(), commit=p["tip"]))["pieces"], await h.files(b, p["tip"])
            for c in [_card(at, there[at]) for at in away if at in there]:
                if not any(self._answers(who, m["id"]) for m in c["makers"]): continue
                its = {path: blob for path, blob in files.items() if customs.place(path) == c["folder"]}; out |= {f"/{c['folder']}", *([f"#{c['work']}"] if c["work"] else []), *its.values()}
                papers |= {blob for path, blob in its.items() if path.count("/") == 2 and PAPERS.fullmatch(path.rpartition("/")[2]) and not self._marks(who, [blob])}
        return out, papers

    async def _gave(self, who: str) -> set[str]:
        """What she has put into the boat herself, or is just proposing for it: it lies there in a piece of her own, and with a yes of hers. That she can take out, or take back, whenever she likes."""
        its = {at: p for at, p in self.lies().items() if any(m["id"] == who for m in p["makers"])}; h, b = await self._lies()
        return {x for x in ({blob for path, blob in (await h.files(b)).items() if customs.place(path) in its} if its else set()) | {x for at, p in its.items() for x in (f"/{at}", f"#{p['work']}")} | {x for p in self.ark.given._asked_for(self.row()["id"]) if p["who"] == who for x in self._kept(p["id"])[2]} if self._word(who, x) == 1}

    def _thanks(self, p: dict[str, Any] | None, who: str, text: str) -> str:
        if not p or p["state"] == "taken": return "Thank you."
        if p["state"] != "open": return "Thank you. That request is closed by now, so it stays aboard. If somebody proposes it once more, your yes counts."
        if text: self.ark.given._write(p, who, text)
        if self.ark.store.row("select 1 from boat_asks where pull=? and said is null", p["id"]): return "Thank you. It still waits for a yes from somebody else."
        a = self.about(p, who)
        if a["decides"] or not a["weighed"]: return f"Thank you. {a['decides'] or 'The ship is still comparing what is new in it, and may have to ask once more.'}"
        self._ready(p); return "Thank you. Whether it goes in is now for the senior crew to say."

    def _objects(self, p: dict[str, Any], who: str, text: str) -> str:
        """Somebody would like it to stay aboard, and the ship knows of nothing in it that is hers. It may be wrong, so whoever decides hears of it and has to look once more."""
        if p["who"] == who and p["state"] == "open": raise NotNow("There is nothing in it any more that needs a yes of yours. If you would rather keep it aboard, take it back." if who == "captain" else f"That is your own question. `pull_request` with do: withdraw, number: {p['id']} takes it back.")
        if p["state"] != "open": raise NotNow("That one is not open any more." + (" It lies in the Life Boat, and whoever made it can take it out." if p["state"] == "taken" else ""))
        self.ark.given._write(p, who, f"No. {text}".strip()); self.ark.given.unseen(p["id"])
        found = "The ship has found nothing of yours in it, so that alone does not keep it aboard. But" if self.about(p, who)["weighed"] else "The ship cannot compare it just now, so it does not know whether something in it is yours. If there is, it asks you before that goes in. And"
        return f"{found} {self._names([p['who']])} and the senior crew have it from you now, and whoever takes it in has to look at it again first. If something in it is yours, tell them what: `pull_request` with do: say, number: {p['id']}."

    def _hers_there(self, who: str, blob: str, piece: dict | None) -> bool:
        """Is this file hers in that piece as well? The same one can lie in somebody else's, who had it first, or in every piece that is made with the same library, and her no is not about those."""
        r = self.ark.store.row("select found, made from boat_looks where blob=?", blob) or {"found": None, "made": None}
        return any(self._answers(who, w.lstrip("?")) for w in (*(m["id"] for m in (piece or {}).get("makers", ())), *json.loads(r["found"] or "{}"), *(json.loads(r["made"])[1] if r["made"] else ())) if w != "?")

    async def _held(self, who: str, what: set[str]) -> str:
        """She has said no to something that lies in there already, or nothing of it does. Whoever can take it out hears which piece it is, and she hears how it stands."""
        if not self.row(): return ""
        try:
            async with self._hands: h, b = await self._lies(); files = await h.files(b); there = await h.files(b, c) if (c := (self.ark.store.get("lifeboat:out") or {}).get("commit")) else {}; await self.refresh()          # if somebody is just sending it, it is out by then, and she hears that
        except NotNow: return "It is written down, and it does not go out like this."
        lies, given, name, said = self.lies(), self.ark.given, self.ark.name_of(who), []; hit = {path for path, blob in files.items() if f"!{blob} {path}" in what or blob in what and self._hers_there(who, blob, lies.get(customs.place(path)))}
        for at in [at for at in lies if f"/{at}" in what or any(customs.place(path) == at for path in hit)]:
            p, out = lies[at], lies[at]["is"] == "out"; title = f"\"{words.quoted(p['title'])}\""; makers = {m["id"] for m in p["makers"]}; how = "It is out in the world like this already." if out else "As long as it lies there, the boat cannot be sent."
            for w in makers - {who, "captain"}: given._tell(w, f"{name} would like something in {title} to stay aboard, and it lies in the Life Boat. {how} You can take it out (`lifeboat`, do: take_out), or propose one without that.")
            for s in self.seniors():
                if s.id not in (who, *makers): given._tell(s.id, f"Somebody to whom something in {title} belongs would like it to stay aboard, and it lies in the Life Boat. {how} Whoever made it can take it out, or the captain.")
            if who != "captain": self.ark.bus.emit("boat", None, None, do="held", title=p["title"], out=out)
            can, how = who in (*makers, "captain"), f" (`lifeboat`, do: take_out, piece: {at})" if who in makers and who != "captain" else ""
            said.append((f"{title} is out in the world already, and what was out there once cannot be called back." if out else f"{title} does not go out like this.") + f" {'You' if can else 'Whoever made it'} can take it out of the Life Boat{how}{'' if can else ', or the captain'}{', and with the next sending it is gone out there as well' if out else ''}.{'' if can else ' They have it from the ship now.'}")
        for path in sorted(path for path in hit if customs.place(path) not in lies):          # around the pieces, on the front page most of all. That is nobody's to take out
            out, title = there.get(path) == files[path], words.quoted(path); how = "It is out in the world like this already." if out else "As long as it lies there, the boat cannot be sent."
            for s in self.seniors():
                if s.id != who: given._tell(s.id, f"Somebody to whom something in {title} belongs would like it to stay aboard, and it lies in the Life Boat. {how} {_without(title)}")
            if who != "captain": self.ark.bus.emit("boat", None, None, do="held", title=path, out=out)
            said.append((f"What is yours in {title} is out in the world already, and what was out there once cannot be called back." if out else f"{title} does not go out like this.") + f" {_without(title)}" + ("" if who == "captain" else " They have it from the ship now."))
        return " ".join(said)

    async def may_go_in(self, p: dict[str, Any], who: str) -> None:
        """Raises NotNow with the reason if it cannot be taken in. Weighed again in this very moment, because she may have pushed something."""
        if p["who"] == who and who != "captain": raise NotNow("That is your own, and nothing goes into the Life Boat that only one of you has looked at. Another senior takes it in, or the captain.")
        f = await self._weigh(p["tip"], p["who"])
        if f.never: raise NotNow(_never(f))
        self._by_asking(p["who"], f)
        if waits := self._missing(f):
            await self.weighed(p["id"], aside=True)
            if self.ark.given.pull_row(p["id"])["state"] != "open": raise NotNow("Somebody to whom something in it belongs would like it to stay aboard, and has said so before.")
            raise NotNow("It needs your own yes first: there is something in it that you should know about." if list(waits) == [who] else f"It still waits for a yes from {self._names(waits)}. The ship has asked, and nobody has to hurry.")
        if f.decides and who != "captain": raise NotNow(f.decides)
        self._going[p["id"]] = f

    async def taken(self, p: dict[str, Any], who: str, text: str) -> None:
        """It lies in there now. Whoever something in it belongs to hears of it, also if she has said yes to it some time ago."""
        f, title, name, was = self._going.pop(p["id"], None) or customs.Found(), words.quoted(p["title"]), self.ark.name_of(who), self.lies(); await self.refresh(); h, b = await self._lies(); await self._tidy(h, b)
        if who == "captain": self._unsay(who, f.back)
        for at in f.pieces & was.keys() & self.here.keys():                         # whoever has said yes to standing on the card of something that lay there before has said yes to what lay there, too
            for w in {m["id"] for m in self.here[at]["makers"]} - {m["id"] for m in was[at]["makers"]}: w = w if self._here(w) else "captain"; self._note(w, [x for x in (f"/{at}", f"#{self.here[at]['work']}", *(blob for path, blob in (await h.files(b)).items() if customs.place(path) == at)) if self._word(w, x) is None and not self._refused(w, x)], True)
        its = [x for at in f.pieces if (x := self.here.get(at))]; before = any(x["is"] != "new" or "once" in x or x.get("been") for x in its); late = {w: no for w in {w if self._here(w) else "captain" for w in f.needs} if (no := {x for o, whys in f.needs.items() if self._answers(w, o) for some in whys.values() for x in some if self._refused(w, x)})}
        for w in {p["who"], *f.needs} - {who, "captain", *late}: self.ark.given._tell(w, f"{name} has taken \"{title}\" into the Life Boat. " + ("An earlier one has been out in the world already, and this one goes with the next sending. Until then whoever made it can still take it out" if before else "It goes out into the world the next time that the boat is sent. Until then whoever made it can still take it out, and nobody out there will ever have seen it") + " (`lifeboat`, do: take_out)." + (f" {name} says: \"{words.quoted(text)}\"" if text else ""))
        for w, no in late.items():                                                  # she had not said that yet when it was looked at for the last time
            if (said := await self._held(w, no)) and w == "captain": self.ark.bus.emit("boat", None, None, do="held", title=p["title"], out=False)
            elif said: self.ark.given._tell(w, f"{name} has taken \"{title}\" into the Life Boat just while you said no to something that is in it as well. {said}")

    # ---- what lies there ------------------------------------------------------------------
    async def take_out(self, who: str, at: str) -> str:
        """What somebody has made she can take back, at any time and without asking. And the captain can, because it goes out from their address. After that nothing of it comes in again without her yes, as far as the ship knows it again."""
        await self.home(); await self.refresh(); at = at.strip().strip("/").lower(); lies = self.lies()
        if not (p := next((p for f, p in lies.items() if f.lower() == at), None) or next((p for p in lies.values() if at in (p["folder"].partition("/")[2].lower(), p["title"].lower())), None)): raise NotNow(f"There is no {words.quoted(words.line(at, 60)) or 'such piece'} in the Life Boat. `lifeboat` alone shows what there is.")
        if who != "captain" and who not in (makers := [m["id"] for m in p["makers"]]): raise NotNow(f"\"{words.quoted(p['title'])}\" is {words.whose(self._names(makers) or 'somebody else')}. What you think of it you can tell them.")
        return await self.ark.given.to_the_end(self._take_out(who, p["folder"], words.quoted(p["title"])))

    async def _take_out(self, who: str, at: str, title: str) -> str:
        """The no first of all, and what somebody else has proposed in the meantime does not bring it back either, whether it could be taken out just now or not."""
        try: return await self._taken_out(who, at, title)
        finally:
            for q in self.ark.given._asked_for(g["id"]) if (g := self.row()) else ():
                if q["who"] != who: await self.weighed(q["id"], aside=True)

    async def _taken_out(self, who: str, at: str, title: str) -> str:
        given, name = self.ark.given, self.ark.name_of(who); me = _person({"id": who, "name": name})
        async with self._hands:                                                     # somebody may just have sent it out, or taken it out as well
            h, b = await self._lies(); sure = await self._got_through(h, b)
            for again in (True, True, False):                                       # a newer one of it may just be on its way in. Then all of it is taken out, as it lies there by then
                await self.refresh(); main = self.tip
                if not (p := self.lies().get(at)): raise NotNow(f"\"{title}\" is not in the Life Boat any more. Somebody has just taken it out.")
                keys, files, makers = [f"/{at}", *([f"#{p['work']}"] if p["work"] else [])], await h.files(b, main), [m["id"] for m in p["makers"]]; its = {path: blob for path, blob in files.items() if customs.place(path) == at}
                stays = {blob for path, blob in files.items() if (other := customs.place(path)) != at and (x := self.lies().get(other)) and (who == "captain" or any(m["id"] == who for m in x["makers"]))}          # what lies there in another piece of hers as well stays there
                if who == "captain": stays |= {x for q in given._asked_for(self.row()["id"]) if self.ark.store.row("select 1 from boat_asks where pull=? and who=? and said='yes'", q["id"], who) and not {*keys} & {*self._kept(q["id"])[4]} for x in self._hers(q["id"], who)}          # and what the captain has said yes to in another request is a yes still
                self._note(who, keys, False)                                        # first of all. If the rest does not work just now, it does not go out all the same
                try: tip = (await h.write(b, _step(NEXT, me, me, f"{p['title']} is taken out", main, [f"D {_quoted(at)}\n".encode()]) + b"done\n", NEXT))[NEXT]; await h.take(b, tip, words="", by=name, on=main); break
                except NotNow as e:
                    if again and isinstance(e, Moved): continue
                    if who == "captain": raise
                    self.ark.bus.emit("boat", who, None, do="stuck", title=p["title"], text=str(e))
                    raise NotNow(f"It cannot be taken out just now. {e} That is for the captain to do, who has heard from the ship that you would like it out." + (" Until then the boat is not sent." if p["is"] == "new" else "")) from None
                finally: await h.forget(b, NEXT)
            if who != "captain": self._note(who, {*its.values()} - stays, None)      # a yes from before does not bring it back
            else: self._note(who, self._tells({blob for path, blob in its.items() if not (path.count("/") == 2 and PAPERS.fullmatch(path.rpartition("/")[2]))} - stays), False)          # and by that it is known again
            await self.refresh(); await self._tidy(h, b)
        if was_out := p["is"] != "new": self.ark.bus.emit("boat", who, "lifeboat", do="out", title=p["title"])          # what nobody has seen out there goes without a word
        for w in {*makers, *(s.id for s in self.seniors() if was_out)} - {who, "captain"}: given._tell(w, f"{name} has taken \"{title}\" out of the Life Boat." + ((" Out there it can still be seen until a senior sends the boat out again (`lifeboat`, do: send)." if self.address else " Out there it can still be seen, and as long as the boat has no address the ship cannot change that.") if was_out else "") + (" Where you have it, it stays yours." if w in makers else ""))
        back = "" if who == "captain" else " Without a yes of yours nothing of it comes in again, as far as the ship knows it again: by the same file, or by seven words in a row."
        for q in given._asked_for(self.row()["id"]):                                # nor what she had proposed herself
            if q["who"] == who and await self._brings(q, at, {*keys, *self._tells(its.values())} - stays): back += await self._takes_back(q, who, "would have brought it back")
        if was_out and not self.address: return f"\"{title}\" is out of the Life Boat. Out there it can still be seen: the boat has no address any more, so nothing goes out from here that would take it away. That is for the captain to do, who can give the boat its address back, or take it away there.{back}"
        if was_out: return f"\"{title}\" is out of the Life Boat. Out there it goes the next time that the boat is sent. Whoever has a copy by then keeps it, and it can still be found in the history of that place: what was out in the world once cannot be called back.{back}"
        if "once" in p: return f"\"{title}\" is out of the Life Boat, and it has not been at the address that the boat has now. But it was sent to an earlier one, {p['once'].removesuffix('.git')}, and there it may still be.{back}"
        if p.get("been"): return f"\"{title}\" is out of the Life Boat again, before anybody has sent it out. But an earlier one was out in the world, and it can still be found in the history of that place.{back}"
        return f"\"{title}\" is out of the Life Boat again, " + ("and it has never left the ship." if sure else "but whether it has been out in the world the ship cannot tell: the last sending broke off, and the address does not answer just now.") + back

    async def _takes_back(self, q: dict[str, Any], who: str, why: str) -> str:
        """She does not want something to go out that she herself has just proposed in another request."""
        self.ark.given._settle(q, "withdrawn", who); await self.withdrawn(q, tells=False); return f" Your pull request {q['id']}, \"{words.quoted(q['title'])}\", {why}, so that is withdrawn."

    async def _brings(self, q: dict[str, Any], at: str, what: set[str]) -> bool:
        """Would this request bring any of these, or is it a newer one of what lay in this folder?"""
        try: f = await self._weigh(q["tip"], q["who"]); return any(customs.place(n) == at for n in f.paths) or any(x in what for w, whys in f.needs.items() if self._answers(q["who"], w) for some in whys.values() for x in some)
        except _Old as e: return any(customs.place(n) == at for n in e.paths)
        except NotNow: return q["branch"].partition("/")[2] == at                   # the ship cannot look just now, but so it has named the branch itself. Any other one it looks at again before it goes in

    async def _tidy(self, h, b) -> None:
        """Questions about something that does not lie in there any more are over."""
        st = self.ark.store; there = {x for path, blob in (await h.files(b)).items() for x in (blob, f"!{blob} {path}")} | {x for at, p in self.lies().items() for x in (f"/{at}", f"#{p['work']}")}
        for r in st.rows("select * from boat_asks where pull=0 and said is null"):
            self._asked_less(r["who"], {why: [x for x in all if x in there] for why, all in zip(json.loads(r["why"]), json.loads(r["what"]))})

    def _asked_less(self, who: str, left: dict[str, list[str]]) -> None:
        """Of what she was asked about something that lies in the boat, only this is still open."""
        st, left = self.ark.store, {why: some for why, some in left.items() if some}
        if left: st.db.execute("update boat_asks set why=?, what=? where pull=0 and who=?", (json.dumps(list(left), ensure_ascii=False), json.dumps(list(left.values())), who))
        else: st.db.execute("delete from boat_asks where pull=0 and who=?", (who,))
        self._stir(0)

    # ---- sending it out ---------------------------------------------------------------------
    async def waiting(self) -> dict[str, Any]:
        """What would go out now: everything that lies here otherwise than out there. Both sides are asked."""
        if not (to := self.address): raise NotNow("The Life Boat has no address any more, so nothing goes out. What was sent before may still be out there. Only the captain can give it a new one." if self.been_out() else "The Life Boat has no address out there yet, so everything stays aboard. Only the captain can give it one.")
        h, b = await self._lies(); base = await h.outside(b, to); got = await h.pieces(b, KINDS.values(), base)
        if self.address != to: raise NotNow(f"{MOVED} Look at it once more.")
        if not got["part"]: raise NotNow(f"Something has come in at the Life Boat's address that did not go out from here, and the ship writes over nothing. The captain can bring it home: `git -C {_at(self.top)} pull --no-rebase {to} main`.")
        await self._stands(base); here, there = ({at: _card(at, x) for at, x in got[k].items()} for k in ("pieces", "outside")); c = await h.cargo(b, since=base, names=await customs.captains(self.ark, to))
        if c["base"] != got["tip"]: raise NotNow("Something was just taken in. Try again in a moment.")
        f = await self._found([x for x in c["files"] if x["kind"] != "gone"], lambda w, what: self._word(w, what) == 1, there, here, limit=1 << 30); self._brought(f); waits, held = self._missing(f), {}
        for who, x in ((who, x) for who, whys in waits.items() for x in {x for some in whys.values() for x in some}):          # which of them is held up, and by whom
            for at in [x[1:]] if x[0] == "/" else [at for at, p in here.items() if x == f"#{p['work']}"] if x[0] == "#" else {customs.place(y["path"]) for y in c["files"] if y["blob"] and y["blob"] in (x, x[1:].partition(" ")[0])}: held.setdefault(at, {}).setdefault(who, []).append(self._refused(who, x))
        goes = [{**(here.get(at) or there[at]), "is": "gone" if at not in here else "new" if at not in there else "changed"} for at in sorted({*here, *there}) if here.get(at, {}).get("tree") != there.get(at, {}).get("tree")]
        return {"address": to, "commit": c["base"], "base": base, "front": got["front"], "here": here, "goes": goes, "rest": [x for x in c["files"] if "/".join(x["path"].split("/")[:2]) not in {*here, *there}], "never": f.never, "waits": waits, "held": [self._holds(at, here, who) for at, who in held.items()], "bytes": sum(x["size"] for x in c["files"] if x["kind"] != "gone")}

    def _holds(self, at: str, here: dict[str, dict], who: dict[str, list[bool]]) -> str:
        """Why a piece cannot go out just now, for whoever would like to send it. Who has said no stays between her and whoever made it."""
        title, no, ask = f"\"{words.quoted(here[at]['title'])}\"" if at in here else words.quoted(at), [w for w, said in who.items() if any(said)], [w for w, said in who.items() if not all(said)]
        out = [f"{'The captain' if no == ['captain'] else f'Somebody to whom something in {title} belongs'} would like {'something in ' + title if no == ['captain'] else 'it'} to stay aboard. {'Whoever made it can take it out, or the captain.' if at in here else _without(title)}"] if no else []
        return " ".join([*out, *([f"{title} waits for a yes from {self._names(ask)}."] if ask else [])])

    def been_out(self) -> bool: return bool(self.ark.store.get("lifeboat:out") or self.ark.store.get("lifeboat:earlier"))

    async def before(self, who: str) -> dict[str, Any]:
        """The same, for whoever would like to know, and only then can she send it. If there is something in it that still needs a yes, the ship asks for it now."""
        w = await self.waiting(); self._shown[who] = w["commit"], w["address"]
        if who == "captain" or self.ark.seats[who].file.senior: await self._ask_again(w)
        elif w["commit"] != self.tip: await self.refresh()
        return w

    async def _ask_again(self, w: dict[str, Any]) -> None:
        """About what lies in there, and not about what somebody has just taken out."""
        if w["commit"] != self.tip: await self.refresh()
        if w["commit"] == self.tip: self._ask(0, w["waits"], "Something is about to go out with the Life Boat", "`lifeboat` alone shows what lies in it."); self._stir(0)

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
        st.set("lifeboat:out", {"commit": last["commit"], "ts": time.time(), "by": who, "to": last["to"]}); st.db.execute("delete from boat_asks where pull=0"); await self.refresh()
        come, gone = [p for p in last["goes"] if p["is"] != "gone"], [p for p in last["goes"] if p["is"] == "gone"]
        self.ark.bus.emit("boat", who, "lifeboat", do="sent", n=len(come), titles=[p["title"] for p in come][:12], told=sorted({m for p in come if p["is"] == "new" for m in p["makers"]}), **({"gone": len(gone)} if gone else {}))
        for p in come:
            for m in {*p["makers"]} - {who} if p["is"] == "new" else (): self.ark.given._tell(m, f"{name} has sent the Life Boat out, and \"{words.quoted(p['title'])}\" is out in the world now: {last['to'].removesuffix('.git')}, in {words.quoted(p['folder'])}.")

    async def send(self, who: str, commit: str) -> dict[str, Any]:
        """Out it goes. `commit` is what was looked at, so that nothing goes that nobody has seen. To the end, even if whoever sends it is gone by then."""
        if who != "captain" and not self.ark.seats[who].file.senior: raise NotNow("The senior crew sends the Life Boat out. What you would like to see in it you can propose.")
        return await self.ark.given.to_the_end(self._send(who, commit.strip().lower()))

    async def _send(self, who: str, commit: str) -> dict[str, Any]:
        st = self.ark.store
        async with self._hands:
            w = await self.waiting(); h, b = await self._lies(); last, to = st.get("lifeboat:ready") or {}, w["address"]
            if not w["goes"] and not w["rest"]: raise NotNow("Everything that lies in the Life Boat is out there already." + (f" {self.ark.name_of(by)} sent it {words.ago(out['ts'])}." if (by := (out := st.get("lifeboat:out") or {}).get("by")) else ""))
            again = (last.get("main"), last.get("base"), last.get("to")) == (w["commit"], w["base"], to); looked = [w["commit"], *([last["looked"]] if again else [])]          # it was put together already, and only did not get through. What was looked at then is what goes now
            if len(commit) < 7 or not any(c.startswith(commit) for c in looked): raise NotNow(f"The Life Boat has changed since you looked, so it is not sent like this. Look at it once more; it stands at {w['commit'][:12]} now.")
            if self._shown.get(who) not in [(c, to) for c in looked]: raise NotNow("Look first at what would go out, as it is now: do: look. Nothing was sent just now.")
            if w["never"]: raise NotNow(f"{w['never'][0]} So nothing was sent just now.")
            if w["waits"]: await self._ask_again(w); raise NotNow(f"{' '.join(w['held'][:6]) or f'It waits for a yes from {self._names(w['waits'])}.'} So nothing was sent just now.")
            if not again:
                try:
                    said = await h.write(b, self._steps(who, w), OUT, NEXT)
                    if said[f"{OUT}^{{tree}}"] != said[f"{NEXT}^{{tree}}"]: log.error("%s and %s are not the same, and should be", said[OUT], said[NEXT]); raise NotNow("What was put together to go out is not what lies here, so nothing has gone out. That should not happen; please tell the captain.")
                    try: await h.take(b, said[NEXT], words="", by=self.ark.name_of(who), seen=w["commit"])          # if something was undone in the meantime, this does not bring it back
                    except Moved: raise NotNow("Something has just come into the Life Boat that does not go together with this, so nothing was sent. Look at it once more.") from None
                finally: await h.forget(b, OUT, NEXT)
                last = {"main": said[NEXT], "commit": said[OUT], "base": w["base"], "looked": w["commit"], "to": to}
            if self.address != to: raise NotNow(f"{MOVED} So nothing was sent just now.")
            st.set("lifeboat:ready", last := last | {"by": who, "goes": [{k: p[k] for k in ("folder", "title", "is")} | {"makers": [m["id"] for m in p["makers"]]} for p in w["goes"]]})
            await h.send(b, to, last["commit"]); await self._is_out(last)
        return w

    def _steps(self, who: str, w: dict[str, Any]) -> bytes:
        """One commit for every piece, in the names of those who made it, on top of what is out there. Then one for the rest. And one that joins them to what lies here, so that the ship knows them again."""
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
            if not (await h.pieces(b, KINDS.values(), at))["part"]: raise NotNow("There is something in that repository already that did not come from here. The Life Boat needs one of its own, and an empty one to begin with: without a README, a licence or anything else.")
            try: await h.outside(b, url, anybody=True); public = True
            except NotNow: public = False
            sure = await self._got_through(h, b); await self.refresh(); out, before = st.get("lifeboat:out") or {}, {e["address"]: e["folders"] for e in st.get("lifeboat:earlier") or []}
            if not sure: last = st.get("lifeboat:ready"); before[last["to"]] = sorted({*before.get(last["to"], ()), *(g["folder"] for g in last["goes"])}); st.set("lifeboat:ready", None)
            if (there := out.get("to")) and there != url: before[there] = sorted({*before.get(there, ()), *(at for at, p in self.here.items() if p["is"] != "new"), *(await h.pieces(b, KINDS.values(), out["commit"], ever=True))["been"]})          # what was sent there may still be there, whatever becomes of the boat, and what has gone from there stands in its history
            before.pop(url, None); st.set("lifeboat:earlier", [{"address": a, "folders": f} for a, f in before.items()])
            if (out.get("commit", ""), there) != (at, url): st.set("lifeboat:out", {"commit": at, "ts": time.time(), "to": url} if at else None)
            self.ark.set({"lifeboat": url}); await self.refresh(); changed()
        for s in self.seniors() if url != was else (): self.ark.given._tell(s.id, f"The captain has given the Life Boat an address: {url}. What you and the others take in there can go out now (`lifeboat`, do: send).")
        return self.view() | {"public": public}


# ---- cards and commits --------------------------------------------------------------------------
def _at(p: Path) -> str: return keepsakes._tilde(p) if p.is_relative_to(Path.home()) else str(p)
def _plain(text: Any, most: int) -> str: return words.line(HIDDEN.sub(" ", str(text or "")), most)
def _size(n: int) -> str: return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(n // 1000, 1)} KB"
_ANSWERS = "number: {} answers"          # by that a question in her news is known again
def _open(why: str) -> bool: return not any(x in why for x in customs.PRIVATE)          # what nobody else can read comes first
def _some(why: list[str], most: int) -> str: return " ".join(why[:most]) + (f" And {len(why) - most} more; `lifeboat` alone shows all of them." if len(why) > most else "")
def _bare(what: Iterable[str]) -> list[str]: return [x.partition(" ")[0] for x in what if x[0] == "!"]          # without the name of the file
def _without(title: str) -> str: return f"What helps is another {title}, without that: proposed with git, or committed by the captain."


def _fits(name: str) -> bool:
    """Can a folder, a branch and an address all have this name?"""
    return bool(re.fullmatch(r"[A-Za-z0-9][\w.-]{0,59}", name, re.A)) and ".." not in name and not name.endswith((".", ".lock"))


def _never(f: customs.Found) -> str: return f"It cannot go out as it is. {' '.join(f.never[:6])}"


def _card(at: str, x: dict[str, Any]) -> dict[str, Any]:
    """What its card says, or what can be told without one. Anybody may have written it, so only what looks right counts."""
    try: c = json.loads(x["card"])
    except ValueError: c = {}
    c = c if isinstance(c, dict) else {}; head = re.search(r"^#\s+(.+)$", x.get("read", ""), re.M); some = c.get("makers") if isinstance(c.get("makers"), list) else []
    return {"folder": at, "title": _plain(c.get("title"), 80) or _plain(head[1] if head else "", 80) or at.partition("/")[2], "words": _plain(c.get("words"), 600), "makers": [{"id": _plain(m["id"], 40), "name": _plain(m.get("name"), 40) or _plain(m["id"], 40)} for m in some[:20] if isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip()],
            "open": _plain(c.get("open"), 300), "work": c["gallery"] if type(c.get("gallery")) is int else None, **{k: x[k] for k in ("cover", "files", "bytes", "tree", "been") if k in x}}


def _first(files: Iterable[str]) -> str:
    """What to open first."""
    top = sorted(n for n in files if "/" not in n and n not in ("card.json",) and not n.startswith("cover.")); stem = lambda n: Path(n).stem.lower()
    return next((n for want in ("index", "main", "readme") for n in top if stem(n) == want), top[0] if len(top) == 1 else "")


def _marked(text: str) -> str:
    """As it is, whatever markdown would make of it."""
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", text)


def _readme(card: dict[str, Any], files: Iterable[str]) -> str:
    kind, cover = CALLED[KINDS[card["kind"]]], next((n for n in files if n.startswith("cover.")), ""); first = keepsakes.OPEN if keepsakes.OPEN in files else card["open"]
    return "\n\n".join(filter(None, (f"# {_marked(card['title'])}", f"{kind[:1].upper()}{kind[1:]} by {_marked(words.listed([m['name'] for m in card['makers']]))}, made aboard the StasisArk.", _marked(card["words"]), f"![{_marked(card['title'])}]({cover})" if cover else "", f"It begins with [{_marked(first)}](<{first}>)." + (" A double click opens it, as long as it lies beside the other files." if first == keepsakes.OPEN else "") if first else ""))) + "\n"


def _list(pieces: dict[str, dict[str, Any]]) -> str:
    """Everything that is in the boat, for whoever comes to its door."""
    out = []
    for top, name in TITLES.items():
        if mine := sorted((p for at, p in pieces.items() if at.startswith(f"{top}/")), key=lambda p: p["title"].lower()): out.append(f"## {name}\n\n" + "\n".join(f"- [{_marked(p['title'])}](<{p['folder']}/>)" + (f", by {_marked(words.listed([m['name'] for m in p['makers']]))}" if p["makers"] else "") + (f". {_marked(p['words'])}" if p["words"] else "") for p in mine) + "\n")
    return "\n".join(out) or "The boat is still empty.\n"


def _others(path: str, text: str, pieces: Iterable[dict[str, dict[str, Any]]]) -> str:
    """A README without what the ship says in it with its own words: they are nobody's, whoever has quoted them since. Only those go, and never anything that stands between them, or somebody could hide something there. `pieces`: the list on the front page is the ship's if it is about these. It is written anew before anything goes out, from cards that were compared already."""
    if path.endswith("/README.md"): return OURS.sub(lambda m: m[1] or m[2] or "", text)
    if path != "README.md": return text
    mine = {l for some in ({}, *pieces) for l in _list(some).splitlines()}; text = MARKED.sub(lambda m: m[1] + m[2] if {*m[0].splitlines()[1:-1]} <= mine else m[0], text, count=1)
    for part in FRONT.split("\n\n"): text = re.sub(r"(?:The| of the senior) crew looks?" + re.escape(part.partition("}")[2]), "", text) if "{" in part else text.replace(part, "")
    return text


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
