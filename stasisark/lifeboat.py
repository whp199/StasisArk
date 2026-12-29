"""The Life Boat: the best of what was made aboard, for everybody outside.

    <data>/lifeboat                                 a git repository of its own, with an address of its own out there
    projects|stories|contexts|art/<name>/           a piece: what it is made of, a README.md, a cover, and a card.json that says whose it is

Everybody aboard may propose something, the captain too. The senior crew takes it in and sends it out, to the one address that
the captain has given. What is out there cannot be called back, so three things are not left to anybody's judgement:

    whose       Whoever something in it belongs to is asked (customs.py). Without her yes it stays here, and after a no nobody asks her the same again.
    who         Nobody takes in what she has proposed herself.
    what        Only finished files go out, in commits that are made for it. How they came about, what was taken back and
                what was said on the way stays in the ship.

Everything in it is under the licence of the ship herself, the AGPL, version 3 or later, unless something else is stated for a
piece. Her yes is about that as well: under another licence nothing of hers goes out without another yes.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import json
import logging
import re
import shlex
import tempfile
import time
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Collection, Container, Iterable
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NamedTuple
from urllib.parse import quote

from . import albums, config, customs, enclosed, keepsakes, snap, words
from .harbour import HIDDEN, Moved, NotNow, slug
from .known import OWN, WORD, git_name
from .paths import PACKAGE

log = logging.getLogger("ark.lifeboat")
KINDS = {"project": "projects", "story": "stories", "context": "contexts", "art": "art"}
CALLED = {"projects": "a project", "stories": "a story", "contexts": "a context", "art": "a piece of art"}
TITLES = {"projects": "Projects", "stories": "Stories", "contexts": "Contexts", "art": "Art"}
OF_WORK = {"page": "project", "program": "project", "text": "story"}          # what a piece from the gallery most likely is. Everything else is art
AGPL, SEE = "AGPL-3.0-or-later", "SEE LICENSE IN "          # under what everything goes out for which nothing else is stated. And how a card says that its licence lies in the piece itself: in the words of npm, which other programs know
LICENCES = (AGPL, "GPL-3.0-or-later", "GPL-2.0-or-later", "LGPL-3.0-or-later", "MPL-2.0", "Apache-2.0", "MIT", "BSD-3-Clause", "BSD-2-Clause", "ISC", "0BSD", "Zlib", "Unlicense", "OFL-1.1", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "CC-BY-NC-SA-4.0", "CC-BY-ND-4.0", "CC-BY-NC-ND-4.0")          # by the names that everybody has for them (spdx.org). Any other one can lie in a piece as a file
ABOUT = re.compile(r"licen[sc]e|copying|copyright", re.I | re.A)          # outside of the pieces a file with such a name says something about all of it
SAYS = {"package.json": re.compile(r'"license"\s*:\s*"([^"\\\n]{1,60})"'), **dict.fromkeys(("pyproject.toml", "Cargo.toml"), re.compile(r'^license\s*=\s*(?:\{\s*text\s*=\s*)?"([^"\\\n]{1,60})"', re.M))}          # where a program has a line of its own for that. Often nobody has thought about it: some tools write one by themselves
SPEAKS = re.compile(r"^#+[^\n]{0,60}\blicen[sc]|\blicen[sc]ed under\b|\blicen[sc]e\s*:|\b(?:MIT|BSD|ISC|GPL|GNU|Apache|Mozilla|CC)\b[^\n]{0,40}\blicen[sc]e|\bCreative Commons\b|\bpublic domain\b|\ball rights reserved\b", re.I | re.M | re.A)          # and how somebody says it in a README of her own
NAME, MAIL = "StasisArk", "ship@stasis.ark"
MOST = 64 << 20                                     # bytes of one piece that is carried over by the ship. With git it may be more
CARD, MAKERS = 8000, 20                             # letters of a card, and how many names it has room for
TORN = f"no card that the ship can read: JSON like the others, of at most {CARD} letters, in which nothing stands twice."
NEWS = 8                                            # so many reasons for a question stand in her news. What there is beyond that she has not read by then
DRAFT, OUT, NEXT = "refs/ark/draft", "refs/ark/out", "refs/ark/next"          # where the ship puts something together, until it is what it should be
CLOSED = "The ship cannot look into the Life Boat just now, so nothing goes in. It may work again in a moment."
MOVED = "The captain has just changed the address of the Life Boat, or taken it away."
MARKED = re.compile(r"(<!-- ABOARD -->\r?\n)(?:(?!<!-- ABOARD -->).)*?(<!-- /ABOARD -->)", re.S)          # neither of these two runs on over the next beginning, or a page of nothing but beginnings would hold up the whole ship
MODULES = re.compile(rb"<script\b[^<>]*\btype\s*=\s*[\"']?(?:module|importmap)", re.I)
PAPERS = re.compile(rf"card\.json|README\.md|cover\.\w+|{re.escape(keepsakes.OPEN)}")          # what the ship writes about a piece, and not the piece
_KNOWN = "|".join(map(re.escape, LICENCES))
OURS = re.compile(rf"^(?:A (?:project|story|context|piece of art) by (.*), made aboard the StasisArk\.|It begins with (\[.*?>\)\.)( A double click opens it, as long as it lies beside the other files\.)?|Licence: (?:\[{re.escape(AGPL)}\]\(\.\./\.\./LICENSE\)\.|\[({_KNOWN})\]\(https://spdx\.org/licenses/\4\.html\)\.|its own, see (\[.*?>\)\.)))(?=[ \t\r]*$)", re.M)          # and what the ship says in there with its own words, see `_readme`
ENOUGH, SOME = 6, 5000                              # so many of the words that she has said no to are more than a phrase that everybody uses (twelve in a row). And so many of them are kept at most
EVERYBODY = f"everybody may read it, and use it, change it and pass it on as its licence allows: {AGPL} if nothing else stands here"          # what a yes is about, wherever somebody is asked for one
USUAL = f"It goes out under {AGPL}, like everything there for which nothing else is stated."
NO_IS = "A no is about all of it that is yours, whatever the licence.", "A no is only about that.", "A no is about all of it that is yours, but what you have said yes to under another licence stays as it was."          # see LifeBoat._mere
FOR, INSTEAD = "captain for ", " belongs to {}, who is not aboard any more, so it is yours to say."          # who has said something in the place of somebody, and how the captain reads that
_IN_PLACE_OF = re.compile(re.escape(INSTEAD).replace(r"\{\}", "([^,\"]+)") + r"(?: A no [^\"]*)?$")
GOES, NO_FILE, LOST = "goes out under", "/#!-~", "?"          # by the first a licence is known again among the reasons for a question. With one of the second begins everything that a yes or a no can be about and that is no file. And the third: the card names a file for it that is not there
LICENSED = f"Everything in here is under the [GNU Affero General Public License](LICENSE), version 3 or any later version ({AGPL}), unless the card of a piece (card.json) states something else. What came along from elsewhere, a library or a font for example, keeps the licence that it came with."
FRONT = """# LIFEBOAT

The best of what was made aboard the StasisArk, a small ship on somebody's computer where language models live.

Nothing in here was an order. Somebody aboard wanted to make it, and somebody else aboard thought that it should go further than the ship does: projects, stories, art, and contexts, which are things that another mind may want to know one day. Whoever made something has said yes to its being here, or, if she is not aboard any more, the captain has. The names stand on it.

{seniors} after this boat: they choose, they take in, and they send out.

<!-- ABOARD -->
The boat is still empty.
<!-- /ABOARD -->

## Licence

""" + LICENSED + "\n"


class _Old(NotNow):
    """It was made for what lay in the boat before. `paths`: what has changed there since."""
    def __init__(self, paths: list[str]):
        super().__init__(f"It does not fit any more: {words.listed([words.quoted(n) for n in paths[:4]])} changed in the meantime. It helps to propose it once more, or to bring what is new into the branch (git merge origin/main)."); self.paths = paths


class Kept(NamedTuple):
    """What the ship knows about a request. It stands in the row `ark` of `boat_asks`."""
    tip: str = ""                                       # which commit it has compared
    decides: str = ""                                   # why only the captain takes it in
    gave: Collection[str] = ()                          # what whoever proposes it has said yes to by that
    whose: dict[str, list[str]] = {}                    # all that was found in there, by whose it is, whatever has been said to it since
    keys: Collection[str] = ()                          # which pieces it is about
    terms: Collection[str] = ()                         # what is to be said about the licence
    papers: Collection[str] = ()                        # what of all that is about the papers of a piece
    cards: Collection[list[dict[str, Any] | None]] = ()          # and what stands on each card, and what stood there before


class LifeBoat:
    def __init__(self, ark):
        self.ark, self.top = ark, ark.paths.lifeboat
        self.here: dict[str, dict[str, Any]] = {}           # folder → what lies there, and whether it is out there already, as it was found last
        self._sent: dict[str, dict[str, Any]] = {}          # and what lies out there
        self.tip = ""                                       # and at which commit that was
        self.front = ""                                     # the front page as it lies here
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
                if self.address and st.get("lifeboat:out"): raise NotNow(f"The folder of the Life Boat is not there any more. What is out in the world can come home from there: `git clone {self.address} {_cmd(self.top)}`.")
                names = [s.name for s in self.seniors()]; await given.harbour.launch(self.top, {"README.md": FRONT.format(seniors=f"{words.listed(names)} of the senior crew look{'' if names[1:] else 's'}" if names else "The crew looks"), "LICENSE": _agpl().decode()}, NAME, MAIL)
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
        there, was, self.tip, self.front = got["outside"], self.here, got["tip"], got["front"]; self._sent = {at: _card(at, x) for at, x in there.items()}
        self.here = {at: _card(at, x) | {"is": "new" if at not in there else "out" if there[at]["tree"] == x["tree"] else "changed"} | ({"once": once[at]} if at in once else {}) for at, x in got["pieces"].items()} | {at: _card(at, x) | {"is": "gone"} for at, x in there.items() if at not in got["pieces"]}
        if self.here != was: self.ark.bus.emit("boat", None, "lifeboat", do="changed", live=True)
        return True

    def lies(self) -> dict[str, dict[str, Any]]: return {at: p for at, p in self.here.items() if p["is"] != "gone"}

    def view(self) -> dict[str, Any]:
        """For the captain's page. Nothing is asked for it. `asked`: what stands on the cards of what they have proposed themselves, as long as it waits."""
        waits: dict[int, list[str]] = {}; row = self.row()
        for r in self.ark.store.rows("select a.pull, a.who from boat_asks a join pulls p on p.id=a.pull where a.said is null and p.state='open' order by a.ts"): waits.setdefault(r["pull"], []).append(r["who"])
        return {"address": self.address, "there": bool(row), "asked": [c for p in (self.ark.given._asked_for(row["id"]) if row else ()) if p["who"] == "captain" for c in self._cards_of(p["id"])], "at": _at(self.top), "tip": self.tip, "out": self.ark.store.get("lifeboat:out"), "been": self.been_out(), "pieces": list(self.here.values()), "waits": waits, "licences": LICENCES,
                "asks": [{"id": r["pull"], "ts": r["ts"], "why": json.loads(r["why"]), "title": r["title"] or "", "by": r["by"] or "", "mere": r["mere"]} for r in self.asked("captain")]}

    # ---- proposing ------------------------------------------------------------------------
    async def propose(self, who: str, kind: str = "", title: str = "", said: str | None = None, *, work: int | None = None, path: str = "", makers: Iterable[str] | None = None, license: str = "") -> dict[str, Any]:
        """A piece from the gallery, or something on her computer, gets a folder with a card in it, on a branch in the name of whoever proposes it. From there it is a pull request like any other. If it has a card already, everything stays as it stands there that she does not say anew. Returns the request, with who is on that card, and with what the ship has to say about it."""
        ark, w = self.ark, None; h, b = await self._lies()
        if not await self.refresh(): raise NotNow(CLOSED)
        if work:
            if not (w := ark.works.get(work)): raise NotNow(f"Nothing in the gallery has the number {work}.")
            if w["wrapped"]: raise NotNow("That one is still wrapped up. When it has been opened, it can go.")
            old, _ = self._stated(who, work=work); title, kind = title or (old or w)["title"], kind or (_kind(old["folder"]) if old else OF_WORK.get(w["kind"], "art"))
        elif not path or who == "captain": raise NotNow("What should go in? Say the number of something in the gallery (number), or where it lies on your computer (path).")
        title, made = _plain(title, 80), [w["who"] if w else who, *(makers or ())]
        if kind not in KINDS: raise NotNow(f"What is it? `kind` says it: {', '.join(KINDS)}.")
        if not title: raise NotNow("It needs a name first (title).")
        with tempfile.TemporaryDirectory(prefix=".new-", dir=ark.paths.cache) as d: files = await self._gather(who, w, path, Path(d))
        if "README.md" not in files and (hers := next((n for n in files if n.lower() == "readme.md"), "")): files["README.md"] = files.pop(hers)          # on many a computer there is no room for both of them
        at = self._place(KINDS[kind], title, made, w); top, _, name = at.partition("/"); branch = f"{who}/{top}/{name if _fits(name) else slug(name)}"          # what somebody has laid in there by hand may lie in a folder whose name no branch can have
        if other := next((p for p in ark.given._asked_for(self.row()["id"]) if p["who"] != who and p["branch"].partition("/")[2] == branch.partition("/")[2]), None): raise NotNow(f"{ark.name_of(other['who'])} has proposed that already. It is pull request {other['id']}.")
        old, there = self._stated(who, at, work); before = {m["id"]: m["name"] for m in old["makers"]} if old else {}; made = [*dict.fromkeys([*made, *(before if makers is None else ())])]
        license = _licence(license.strip().removeprefix(f"{path.rstrip('/')}/"), files, old, {(path.removeprefix(f"{old['folder']}/"), blob) for commit in {there, self.tip} for path, blob in (await h.files(b, commit)).items() if path.startswith(f"{old['folder']}/")} if old and any(map(OWN.fullmatch, files)) else ())
        card = {"title": title, "kind": _kind(at), "makers": [{"id": m, "name": self._called(m) if self._here(m) else before.get(m) or self._called(m)} for m in made], "words": _plain(said if said is not None else old["words"] if old else w and w["note"], 600), "license": license, "made": time.strftime("%Y-%m-%d", time.gmtime(w["ts"] if w else time.time())), "open": w["entry"] if w else _first(files), **({"gallery": w["id"]} if w else {})}
        files["card.json"] = json.dumps(card, ensure_ascii=False, indent=1).encode() + b"\n"; files["README.md"] = _relined(files["README.md"], _line(card)) if "README.md" in files else _readme(card, files).encode()
        by = _person({"id": who, "name": ark.name_of(who)})
        async with self._drafts:                                                    # beside everything first, and only what may stay gets the name that she knows it by
            try:
                for again in (True, True, False):                                   # what the captain undoes just now would come along in it otherwise
                    main = await h._ours(b); tip = (await h.write(b, _step(DRAFT, _person(card["makers"][0]), by, title, main, [f"D {_quoted(at)}\n".encode(), *(_file(f"{at}/{n}", data) for n, data in files.items())]) + b"done\n", DRAFT))[DRAFT]
                    f = await self._weigh(tip, who)
                    if not again or await h.holds(b, main): break
                if f.never: raise NotNow(_never(f))
                if no := self._said_no(f, who): raise NotNow(self._no_again(no, f))
                await h.write(b, f"reset refs/heads/{branch}\nfrom {tip}\n\ndone\n".encode(), f"refs/heads/{branch}")
            finally: await h.forget(b, DRAFT)
        p, _ = await ark.given.open(ark.seats.get(who) or SimpleNamespace(id=who, name=ark.name_of(who)), {**self.row(), "may": "propose"}, branch, title, card["words"])
        return p | {"makers": card["makers"]}

    def _stated(self, who: str, at: str = "", work: int | None = None) -> tuple[dict[str, Any] | None, str]:
        """The card that a piece has by now, and the commit in which it lies: her own if she has proposed it already and that is still open, or else the one in the boat. `work`: it is known by its number in the gallery as well."""
        its = lambda c: c["folder"] == at or bool(work) and c["work"] == work
        return next(((c, p["tip"]) for p in reversed(self.ark.given._asked_for(self.row()["id"])) if p["who"] == who for c in self._cards_of(p["id"]) if its(c)), (next(filter(its, self.lies().values()), None), self.tip))

    def _cards_of(self, id: int) -> list[dict[str, Any]]:
        """What stands on the cards in a request. What it has not changed itself is as it stands in the boat by now: the captain may have changed it there in the meantime."""
        lies = self.lies(); return [c | {k: there[k] for k in ("title", "words", "license", "makers") if c[k] == once[k]} if once and (there := lies.get(c["folder"])) else c for c, once in self._kept(id).cards]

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
        """The folder of a piece that lies there already, if this is a newer one of it, or a new one that never was somebody else's."""
        lies, base, first = self.lies(), f"{top}/{slug(title)}", self._owners(); ours, there = lambda p: bool({m["id"] for m in p["makers"]} & set(makers)), {at.lower() for at in lies}
        if at := next((at for at, p in lies.items() if w and p["work"] == w["id"] and ours(p)), "") or (base if base in lies and ours(lies[base]) else ""): return at
        return next(at for at in (base, *(f"{base}-{n}" for n in range(2, 9999))) if at.lower() not in there and not first.get(at, set(makers)).isdisjoint(makers))

    def _owners(self) -> dict[str, set[str]]:
        """Whose each folder was. What everybody has said about a piece hangs on that name, so it stays with whoever had it first and those who came to them, also if the piece is gone, or has never come in."""
        out: dict[str, set[str]] = {}
        for r in self.ark.store.rows(f"select json_extract(what, '$[{Kept._fields.index('cards')}]') cards from boat_asks where who='ark' and pull>0 order by pull"):
            for card, was in json.loads(r["cards"] or "[]"):
                now, before = ({m["id"] for m in c["makers"]} if c else set() for c in (card, was)); first = out.setdefault(card["folder"], set())
                if not first or first & (now | before): first |= now
        return out

    # ---- whose it is ------------------------------------------------------------------------
    async def _weigh(self, tip: str, who: str) -> customs.Found:
        """What this commit would bring, and who has to say something about it."""
        if not await self.refresh(): raise NotNow(CLOSED)
        h, b = await self._lies(); c = await h.cargo(b, tip=tip, names=await customs.captains(self.ark, self.address))
        if "collides" in c: raise _Old(c["collides"])
        if not c["files"]: raise NotNow("There is nothing in it that does not lie in the Life Boat already.")
        lies, old = self.lies(), await h.files(b, c["base"]); new = {path: blob for path, blob in (old | {x["path"]: x["blob"] for x in c["files"]}).items() if blob}; wrong = self._cards(c["files"], lies, new)
        f = await self._found(c["files"], lambda w, what: w == who or self._word(w, what) == 1, lies, base=c["base"], old=old, new=new, wrong=wrong, alone=who == "captain"); f.never += [*wrong.values(), *self._whole(c["files"])]
        if not f.terms and not f.never and any(x["kind"] != "gone" for x in c["files"]): f.terms = [USUAL]
        return f

    async def _found(self, files: list[dict], knows: Callable[[str, str], bool], was: dict[str, dict], now: dict[str, dict] | None = None, *, base: str, old: dict[str, str], new: dict[str, str], wrong: Iterable[str] = (), limit: int = customs.MOST, alone: bool = True) -> customs.Found:
        """What was compared once is not compared again: whoever says the same words later has them from there. `was` and `now`: the pieces before and after, if somebody knows them better than the cards in these files. `old` and `new`: the same for every file that lies there, by its path. `base`: what lies in the boat. `wrong`: pieces with a card of which nothing can be told.
        A yes is about the licence as well. So if that of a piece is another one than before, all of the piece counts as if it came in with this."""
        await customs.back_again(self.ark); st = self.ark.store; mine = git_name(_agpl())
        cards = now if now is not None else {at: _card(at, {"card": x["text"]}) for x in files if x.get("text") and x["path"].partition("/")[0] in TITLES and x["path"] == f"{(at := customs.place(x['path']))}/card.json"}
        then = {at: cards.get(at) or was[at] for at in sorted({customs.place(x["path"]) for x in files}) if at in was or at in cards}; before = {at: _under(was[at], old) for at in then if at in was}
        under = {at: before.get(at, u) if (u := _under(p, new)) == LOST else u for at, p in then.items()}; anew = {at for at, u in before.items() if u != under[at]}
        if now is not None: files = [x for x in files if x["kind"] != "gone"]          # what goes has been talked about when it was taken out
        if anew:
            h, b = await self._lies(); have = {x["path"] for x in files}
            if (rest := await h.cargo(b, only=anew))["base"] != base: raise NotNow("Something was just taken in. Try again in a moment.")
            files = [*files, *(x | {"stays": True} for x in rest["files"] if x["path"] not in have)]
        agpl = lambda x: x["blob"] == mine or bool(OWN.fullmatch(x["path"].rpartition("/")[2])) and _is_agpl((x.get("text") or "").encode())
        files = [x | {"yes": _what(x["blob"], at := customs.place(x["path"]), under.get(at, ""))} | ({"agpl": True, "text": "", "named": [n for n in x["named"] if n.lower() in x["path"].lower()]} if agpl(x) else {"common": False} if x["path"] == "README.md" else {}) for x in files]          # the words of the licence are nobody's, and lead to nobody. And the front page names it, but is no library because of that
        by = _by_place(files); pieces = {at: self._piece(at, was.get(at), cards.get(at), at in anew) for at in then if at in by}
        rows = {b: r for b in {h["blob"] for x in files for h in (x, *x.get("holds", ()))} if b and (r := st.row("select found, marks, made, free from boat_looks where blob=?", b))}; around = {x["blob"] for x in files if x["path"] != "README.md"}
        known = {x["blob"]: json.loads(r["found"]) for x in files if (r := rows.get(x["blob"])) and r["found"] and not x.get("common") and (x["blob"] not in around if r["free"] == 3 else x["path"] != "README.md")} | {x["blob"]: {} for x in files if x.get("agpl")}; early = set(known)
        known |= await self._compared([x for x in files if x["blob"] not in known], was, now or {})
        st.db.executemany("insert into boat_looks(blob, ts, marks, free) values(?,?,'{}',?) on conflict(blob) do update set free=excluded.free", [(x["blob"], time.time(), 1 if x.get("common") or not x["size"] else 2) for x in files if x["blob"] and (x.get("common") or x["size"] < customs.SMALL)])
        for x, h, r in ((x, h, rows[h["blob"]]) for x in files for h in (x, *x.get("holds", ())) if h["blob"] in rows):          # what the ship has from before, about the file or about what is packed into it: who is on a photograph, and who had proposed it first
            title, who = json.loads(r["made"]) if r["made"] else ("", [])
            for w, how in ((json.loads(r["found"]) if r["marks"] is None else {}) | {w: f"the same file as in {customs.proposed(title)}" for w in who}).items(): known[x["blob"]].setdefault(w, how if h is x else f"packed into it, {how}")
        for x in files:                                                             # and whoever has had a word about it, whether it is hers by anything else that the ship can see or not
            if x["blob"] and x["size"] >= customs.SMALL and not x.get("common") and not _alike(x["path"]):
                for w in self._spoken(x["blob"]):
                    if f"?{w}" not in (it := known.setdefault(x["blob"], {})): it.setdefault(w, customs.SAID_SO)          # what came without her name stays without it
        for h in (h for x in files if x["blob"] in early for h in (x, *x.get("holds", ()))): h["text"] = h.get("text") or ""          # so it was read then, all of it
        f = customs.look(files, pieces, known, knows, limit, alone); f.pieces, f.cards, f.papers = set(pieces), [(then[at], was.get(at)) for at in pieces], {x["yes"] for x in files if x["blob"] and self._ours(x["path"], x["blob"], known)}
        f.brings = {x["blob"]: json.dumps([p.title, p.makers], ensure_ascii=False) for x in files if x["blob"] and x["size"] >= customs.SMALL and not x.get("common") and not x.get("stays") and (p := pieces.get(customs.place(x["path"]))) and p.makers and not _alike(x["path"]) and not any("the same file as" in how for how in known.get(x["blob"], {}).values())}
        hung = [customs.hung(r["title"], project) for c in then.values() if c["work"] and (r := st.row("select w.title, p.title as project from works w left join projects p on p.id=w.project where w.id=?", c["work"])) for project in {r["project"] or "", ""}]
        papers = tuple(f"{at}/{n}: " for at in pieces for n in ("README.md", "card.json")); no_news = lambda why: all("\0" in how or how.startswith(customs.NOTE) and why.startswith(papers) for how in re.sub("|".join(map(re.escape, hung)) or r"(?!)", "\0", why).partition(": ")[2].split("; "))
        free = self._free(x["blob"] for x in files)
        f.made |= {why for whys in f.needs.values() for why in whys if no_news(why)}          # that it is the same as what hangs on the wall is no news to whoever hung it there, nor that the ship has put her note into its papers. What else is in it she hears
        once = lambda who, at: at in was and at not in anew and who not in pieces[at].makers          # she only belongs to the project out of which it came, and was asked when it came in
        for who, whys in [*f.needs.items()]:                                        # and whoever is asked about all of the piece need not read it once more about every file in there
            rest = {x for why, some in whys.items() if not no_news(why) for x in some}; f.needs[who] = {why: some for why, some in whys.items() if not no_news(why) or not ({*some} <= rest or once(who, customs.place(why)))}
        f.needs = {who: whys for who, whys in f.needs.items() if whys}
        for at, p in pieces.items():
            work, kept = then[at]["work"], f"\"{words.quoted(p.title)}\" you would rather keep aboard."; keys = [f"/{at}", *([f"#{work}"] if work else [])]; f.keys |= {*keys}
            for k in keys if at in was else keys[1:]:                               # whoever has said no to it once, also if its card does not name her any more, or if an earlier one is out already
                for r in st.rows("select who from boat_said where what=? and yes=0 and who<>'captain'", k): f.ask(r["who"], kept, k, less=f"\"{words.quoted(p.title)}\"", at=at); f.made.add(kept)
            its = [x["blob"] for x in by[at] if x["kind"] != "gone" and not x.get("stays") and x["blob"] not in free and not self._ours(x["path"], x["blob"], known)]
            if (whole := any(self._word("captain", k) == 0 for k in keys)) or any(self._word("captain", b) == 0 for b in its): f.decides, f.back = f"The captain has said no to {'' if whole else 'something in '}\"{words.quoted(p.title)}\" before, or has taken it out of the Life Boat. So this time the captain decides.", [*f.back, *keys, *its]
        self._terms(f, files, then, new, {at: was[at] for at in anew}, under, wrong); return f

    async def _compared(self, files: list[dict], *cards: dict[str, dict]) -> dict[str, dict[str, str]]:
        """Whose these are that nobody has looked at yet, or what stands in them. It is written down, so that nobody has to look twice. But what the ship says on the front page is left out there (3), so what was found out about that text is true of no other file, nor the other way round."""
        fresh = [x | ({"text": _others(x["path"], x["text"], (self.here, self._sent, *cards))} if x.get("text") else {}) for x in sorted(files, key=lambda x: x["path"] != "README.md") if x["kind"] in ("text", "seen", "shut")]
        theirs, marks, sure = await customs.compare(self.ark, fresh)
        for x in fresh:
            if sure and not x.get("common") and "?" not in (it := theirs.get(x["blob"], {})) and all(h["kind"] != "text" or h["text"] is not None for h in (x, *x.get("holds", ()))): self.ark.store.db.execute("insert into boat_looks(blob, ts, found, marks, free) values(?,?,?,?,?) on conflict(blob) do update set ts=excluded.ts, found=excluded.found, marks=excluded.marks, free=excluded.free", (x["blob"], time.time(), json.dumps(it, ensure_ascii=False), json.dumps(marks.get(x["blob"], {})), 3 if x["path"] == "README.md" else None))          # that somebody has written the same on a slip without a name is written down nowhere
        return {x["blob"]: theirs.get(x["blob"], {}) for x in fresh}

    def _terms(self, f: customs.Found, files: list[dict], then: dict[str, dict], new: dict[str, str], was: dict[str, dict], under: dict[str, str], wrong: Iterable[str]) -> None:
        """What is said about the licence of a piece, in all the places where something is said about it. And if it is not the usual one, or was another one until now (`was`), or if she has said yes to the same only under another one, whoever has to say something about the piece reads that in the question, and what a no would be about."""
        f.mere = defaultdict(int, {a: self._no_to(a, {x for some in whys.values() for x in some}, f.papers) for a, whys in self._missing(f).items()}); by, lie, asks = _by_place(files), {*map(customs.place, new)}, defaultdict(lambda: defaultdict(set))
        for who, x in ((who, x) for who, whys in f.needs.items() for x in {x for some in whys.values() for x in some}):
            for at in f.where[x]: asks[at][who].add(x)
        for at, c in then.items():
            if at not in lie: continue                                              # all of it goes
            its = {x["path"][len(at) + 1:]: x for x in by.get(at, ()) if x["kind"] != "gone"}; texts = {n: _agpl() if x.get("agpl") else (x.get("text") or "").encode() for n, x in its.items()}
            title, card, own, more = f"\"{words.quoted(c['title'])}\"", f"{words.quoted(at)}/card.json", _own(c), [n for n in _strange(texts, c) if n != _own(c)]
            readme = texts.get("README.md", b"").decode(); lines, right = {m[0] for m in OURS.finditer(readme) if m[0].startswith("Licence: ")}, _line(c)          # what the ship has written about it into that page, or somebody else in the ship's words
            once = was[at]["license"] if at in was else AGPL; no_more = f"not under the usual {AGPL}" if once in (AGPL, c["license"]) else f"no longer under {_named(was[at], 'lay')}"; now = (_named(c) if under[at] else f"the usual {AGPL}") + (" and is not the same as before" if at in was and once == c["license"] else "")
            if other := bool(under[at] or at in was): f.terms.append(f"{title} goes out under {now}, and {no_more}.")
            for who, hers in asks[at].items():
                a = who if self._here(who) else "captain"; part = 0 if other else self._mere(a, hers, f.papers)
                if other or part: f.made.add(why := f"{title} {GOES} {now}, with what is yours in it, and {no_more if other else f'until now you have said yes to {"some of " if part > 1 else ""}that under another licence'}. {NO_IS[f.mere[a]]}"); f.ask(who, why, *sorted(hers), less=f"{'' if any(m['id'] == who for m in c['makers']) else 'Something in '}{title}, which goes out under {now},", at=at)
            if at in wrong: continue
            if c["torn"]: f.never.append(f"{card} is {TORN}"); continue
            if own and not new.get(f"{at}/{own}"): f.never.append(f"{card} says that the licence lies in {words.quoted(own)}, and there is no such file beside it.")
            elif own == "card.json" or own in its and its[own]["kind"] == "text" and its[own]["text"] is not None and not its[own].get("agpl") and not texts[own].strip(): f.never.append(f"{card} says that the licence lies in {words.quoted(own)}, and there is none in that.")
            elif own and (new[f"{at}/{own}"] == git_name(_agpl()) or its.get(own, {}).get("agpl") or _is_agpl(texts.get(own, b""))): f.never.append(f"{card} says that its licence lies in {words.quoted(own)}, and that is the text of {AGPL}, the usual one. So the card says \"license\": \"{AGPL}\".")
            elif c["odd"]: f.never.append(f"{card} says something under \"{words.quoted(c['odd'])}\". The licence of a piece is only what stands there under \"license\", so that has to go{'' if c['stated'] else ', or to be called like that'}.")
            elif more and not c["stated"]: f.never.append(f"{card} does not say whether {_listed(more)} beside it is the licence of all of it. If it is: \"license\": \"{SEE}{words.quoted(more[0])}\". If it only belongs to something in there, a library for example: \"license\": \"{AGPL}\".")
            elif lines - {right}: f.never.append(f"{words.quoted(at)}/README.md names another licence than the card. What has to stand there: {right}")
            elif more: f.terms.append(f"There is {_listed(more)} in {title} as well. What counts is its card, and that says {_named(c)}.")
            if SPEAKS.search(said := OURS.sub("", readme)) and not _says(c, said): f.terms.append(f"README.md in {title} says something about a licence itself. What counts is its card, and that says {_named(c)}.")
            for n, says in SAYS.items():
                if (m := says.search(texts.get(n, b"").decode("utf-8", "replace"))) and m[1].lower() != c["license"].lower(): f.terms.append(f"{n} in {title} says \"{words.quoted(m[1])}\" about the licence. What counts is its card, and that says {_named(c)}.")

    def _spoken(self, blob: str) -> set[str]:
        """Who has said something about this file before, also if she has taken it back since. What the captain has kept aboard is said somewhere else (`decides`)."""
        said = {r["who"].removeprefix(FOR) for r in self.ark.store.rows("select distinct who from boat_said where what=? or what>? and what<?", blob, f"{blob}=", f"{blob}>")}; return said - ({"captain"} if self._word("captain", blob) == 0 else set())

    def _ours(self, path: str, what: str, known: dict[str, dict[str, str]] | None = None) -> bool:
        """One of the papers that the ship writes for a piece. Only a picture on its front may be somebody's drawing all the same: if it is known as hers, it is no paper."""
        if not _paper(path) or not path.rpartition("/")[2].startswith("cover."): return _paper(path)
        return not (known[_blob(what)] if known and _blob(what) in known else json.loads((self.ark.store.row("select found from boat_looks where blob=?", _blob(what)) or {}).get("found") or "{}"))

    def _whose(self, blob: str) -> set[str]:
        """To whom something in this file is known to belong. A question mark stands before whoever has left her name off."""
        r = self.ark.store.row("select found, made from boat_looks where blob=?", blob) or {"found": None, "made": None}; return {*json.loads(r["found"] or "{}"), *(json.loads(r["made"])[1] if r["made"] else ())}

    def photographed(self, data: bytes, p: dict[str, Any]) -> None:
        """A photograph goes to somebody's computer as a picture. Who is on a picture the ship cannot see, but here it knows, and writes it down for the day on which that picture wants to go out."""
        theirs = {w: "a photograph with you on it" for w in albums.people(p)} | ({home: "a photograph of your cabin"} if (home := albums.lives(p)) else {}) | {p["by_whom"]: "a photograph that you took"}
        self.ark.store.db.execute("insert or replace into boat_looks(blob, ts, found, marks) values(?,?,?,null)", (git_name(data), time.time(), json.dumps(theirs)))

    def _brought(self, f: customs.Found) -> None:
        """What nobody else is known for belongs from now on to whoever came with it first: it may lie nowhere else but on her own disk."""
        self.ark.store.db.executemany("update boat_looks set made=? where blob=? and made is null and marks is not null", [(made, blob) for blob, made in f.brings.items()])

    def _piece(self, at: str, old: dict | None, new: dict | None, anew: bool = False) -> customs.Piece:
        """Whose it is, by its card as it was and as it would be. What came out of a project of several belongs to all of them, and they are asked when it comes in, or once more (`anew`)."""
        it, makers, st = new or old, list(dict.fromkeys(m["id"] for c in (old, new) if c for m in c["makers"])), self.ark.store
        p = st.row("select p.* from works w join projects p on p.id=w.project where w.id=?", it["work"]) if it["work"] and (anew or not old) else None; theirs = [p["owner"], *(r["who"] for r in st.rows("select who from members where project=?", p["id"]))] if p else []
        return customs.Piece(it["title"], makers, [] if old else [f"/{at}", *([f"#{it['work']}"] if it["work"] else [])], {w: f"\"{words.quoted(it['title'])}\" came out of the project \"{words.quoted(p['title'])}\", and you belong to it." for w in theirs if w not in makers}, _named(it))

    def _whole(self, files: list[dict]) -> list[str]:
        """Under which licence everything in the boat is has been decided, and everybody has said yes to that. A request can say something else about a piece, and about no more than one."""
        out, mine = [], git_name(_agpl())
        for path, blob, gone, text in ((x["path"], x["blob"], x["kind"] == "gone", x.get("text") or "") for x in files):
            around = path.count("/") < 2 or path.partition("/")[0] not in TITLES
            if around and not gone and re.fullmatch(r"[^/]+/[^/]+/card\.json", path): out.append(f"{words.quoted(path)} is the card of a piece, and those lie in one of these folders: {', '.join(TITLES)}.")
            if around and not gone and path != "README.md" and re.fullmatch(r"(?:\.github/)?readme(?:\.\w+)?", path, re.I | re.A): out.append(f"{words.quoted(path)} may be shown out there in place of the first page, and only that one says under which licence everything in here is.")
            if around and ABOUT.search(path) and not ((blob == mine or _is_agpl(text.encode())) if path == "LICENSE" else gone): out.append(f"{words.quoted(path)} lies outside of the pieces, and by its name it says something about the licence of more than one. Everything in here is under {AGPL}, and only for a piece something else can be stated: on its card (license). If it is about something else, it needs another name.")
            if path == "README.md" and _foot(text) != _foot(self.front): out.append("The first page has to go on saying under which licence everything in here is: from \"## Licence\" on it stays as it is, and where everybody can read it.")
            elif path == "README.md" and len(MARKED.findall(text)) != 1 and len(MARKED.findall(self.front)) == 1: out.append("The first page has to keep the place where the ship lists what lies in here: between <!-- ABOARD --> and <!-- /ABOARD -->, each of them once, and the first one on a line of its own.")
        return out

    def _cards(self, files: list[dict], was: dict[str, dict], new: Iterable[str]) -> dict[str, str]:
        """What is not right with the cards in a request, by the folders in which they lie. With git somebody can write one by hand, and it says who is asked, and goes out in the ship's name. `new`: every file that would lie there."""
        out, by, lie, beside = {}, _by_place(x for x in files if x["path"].count("/") > 1 and x["path"].partition("/")[0] in TITLES), {*map(customs.place, new)}, {customs.place(path) for path in new if path.count("/") > 1 and OWN.fullmatch(path.split("/", 2)[2])}
        first = self._owners() if by else {}
        for at, its in sorted(by.items()):
            if at not in lie: continue                                              # all of it goes
            old, card = was.get(at), next((x for x in its if x["path"] == f"{at}/card.json"), None)
            if not old and not _fits(at.partition("/")[2]): out[at] = f"The folder \"{words.quoted(at)}\" needs a plainer name: only letters from a to z, digits, and - _ or . between them, at most 60."
            elif not old and card and (made := {m["id"] for m in _card(at, {"card": card.get("text")})["makers"]}) and first.get(at, made).isdisjoint(made): out[at] = f"The folder \"{words.quoted(at)}\" was that of another piece, and what was said about that one would count for this one. So this one needs a name of its own."
            if card["kind"] == "gone" if card else not old: out[at] = " ".join(filter(None, (out.get(at), f"There is no card.json in {words.quoted(at)}, and without one nobody can tell whose it is. `lifeboat` with do: propose writes it.")))
            elif card and (why := self._wrong(card.get("text"), old, at in beside)): out[at] = " ".join(filter(None, (out.get(at), f"{words.quoted(at)}/card.json {why}")))
        return out

    def _wrong(self, text: str | None, old: dict | None, beside: bool) -> str:
        """What is wrong with one of them, or nothing. `beside`: a licence lies in the piece as a file."""
        if (c := _read(text) if text and len(text) <= CARD else None) is None: return f"is {TORN}"
        made, before = c.get("makers"), {m["id"]: m["name"] for m in old["makers"]} if old else {}
        if not isinstance(made, list) or not 0 < len(made) <= MAKERS or not all(isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip() for m in made): return f"has to say who has made it: between one and {MAKERS} of them, like the others do."
        for m in made:
            id, name = _plain(m["id"], 40), _plain(m.get("name"), 40)
            if id not in {"captain", *self.ark.seats, *before} and not self.ark.store.row("select 1 from works where who=? union select 1 from boat_asks where who=?", id, id): return f"says that \"{words.quoted(id)}\" has made it, and nobody aboard has that id. They are: {', '.join([*self.ark.seats, 'captain'])}."
            if name and name.lower() not in (id.lower(), self._called(id).lower(), before.get(id, "").lower()) and (self._here(id) or id.lower() not in name.lower()): return f"gives {words.quoted(id)} the name \"{words.quoted(name)}\". Aboard that is {self._called(id)}."
        if (l := c["license"].strip() if isinstance(c.get("license"), str) else c.get("license")) is not None and l not in LICENCES and not (old and l == old["license"]) and not (isinstance(l, str) and l.startswith(SEE) and l == _plain(l, 300)): return f"names a licence that the ship does not know: \"{words.quoted(_plain(l, 60))}\". It knows {', '.join(LICENCES)}. Any other one can lie beside the card as a file, and then the card says \"{SEE}LICENSE\"."
        if l is None and old and (old["license"] != AGPL or old["stated"] and beside): return f"says nothing about its licence any more, and until now that was {_named(old)}. If it stays so: \"license\": \"{words.quoted(old['license'])}\"." + (f" If not: \"license\": \"{AGPL}\"." if old["license"] != AGPL else "")
        if (n := c.get("gallery")) is not None and not (old and n == old["work"]) and not (type(n) is int and 0 < n < 1 << 63 and (w := self.ark.store.row("select who from works where id=?", n)) and any(m["id"] == w["who"] for m in made)): return "gives a number in the gallery at which nothing of theirs hangs."
        return ""

    def _marks(self, who: str, what: Iterable[str], most: int | None = SOME) -> list[str]:
        """The words by which these files were known as hers, in marks that nobody can read. Of a very long text some are enough, and they are always the same ones."""
        return sorted({f"~{m}" for b in {_blob(x) for x in what} if (r := self.ark.store.row("select marks from boat_looks where blob=?", b)) for w, some in json.loads(r["marks"] or "{}").items() if self._answers(who, w) for m in some})[:most]

    def _note(self, who: str, what: Iterable[str], yes: bool | None) -> None:
        """Her word is written down, or crossed out."""
        db, some = self.ark.store.db, set(what); free = self._free(some, few=True) if yes is None else set()
        db.executemany("delete from boat_said where who=? and what=?", [(who, x) for x in free])
        if yes is None: db.executemany("update boat_said set yes=null where who=? and what=?", [(who, x) for x in some - free])          # that there was a word of hers about it stays written down. So she is still asked, and the ship does not say yes for her because she had proposed it once
        else: db.executemany("insert or replace into boat_said(who, what, yes, ts) values(?,?,?,?)", [(who, x, int(yes), time.time()) for x in some])

    async def _ever(self, who: str, places: Iterable[str]) -> set[str]:
        """What was hers in any request about these folders: every version of a piece, those from before and those that still wait. But something else may have come in the same request. So what lies in the boat in another piece, or waits in a request that is not about these, belongs to that."""
        keys = {f"/{at}" for at in places}; about = lambda id: not keys.isdisjoint(self._kept(id).keys); other = {_blob(x) for q in self.ark.given._asked_for(self.row()["id"]) if not about(q["id"]) for x in self._hers(q["id"], who)}
        with contextlib.suppress(NotNow): h, b = await self._lies(); other |= {_blob(x) for path, x in _whats(await h.files(b), self.lies()).items() if f"/{customs.place(path)}" not in keys}
        return {x for r in self.ark.store.rows("select pull from boat_asks where who='ark' and pull>0") if about(r["pull"]) for x in self._hers(r["pull"], who) if _blob(x) not in other}

    def _free(self, what: Iterable[str], few: bool = False) -> set[str]:
        """Libraries, fonts and empty files. Many pieces have the same ones, so whoever would rather keep one piece aboard has said nothing about those. `few`: and files with only a few letters in them that are nobody's words, because two of those can be the same by chance."""
        return {x for x in what if self.ark.store.row(f"select 1 from boat_looks where blob=? and (free=1{" or free=2 and marks='{}'" if few else ''})", _blob(x))}

    def _tells(self, what: Iterable[str]) -> set[str]:
        """Without those, and by what is left the ship knows something again that was taken out. By a file with only a few letters in it only if there is nothing else."""
        what = {*what}; what -= self._free(what); more = what - self._free(what, few=True)
        return more if any(x[0] not in "/#!-" for x in more) else what

    def _nod(self, who: str, what: Iterable[str], yes: bool = True, mere: bool = False, late: Iterable[str] = ()) -> set[str]:
        """A yes is about these files as they are, and under this licence. A no is about the words in them as well, and about the file under any other name, so that nobody asks again because another line has changed. Only if she has said yes to the very same file under another licence, it is about nothing but the licence. `mere`: and so it is with all of them. `late`: other versions, which have not come in yet. If all of these words stand in one of those as well, what she says now counts and not the yes that she had given to it. Returns what it was about."""
        what = set(what)
        if yes: self._unsay(who, what); self._note(who, what, True); return what
        words_ = {x for x in what if not mere and not self._other(who, x, what)}; marks = self._marks(who, words_); what |= {_blob(x) for x in words_}
        over = {x for x in {*late} - what if self._word(who, x) == 1 and {*marks} <= {*self._marks(who, [x], None)}} if len(marks) >= ENOUGH else set(); self._note(who, over, None)
        self._note(who, [*marks, *_bare(words_)], False); self._note(who, what, False); return what | over

    def _unsay(self, who: str, what: Iterable[str]) -> None:
        """A no from before is over. What she has said yes to in the meantime stays so, and so does a no to nothing but the usual licence, if she says yes to another one now."""
        what = set(what); self.ark.store.db.executemany("delete from boat_said where who=? and what=? and yes=0", [(who, x) for x in {*what, *(_blob(x) for x in what if not self._other(who, x)), *self._marks(who, what), *_bare(what)}])

    def _forms(self, who: str, what: Iterable[str]) -> set[str]:
        """To what she has said yes about the same files, under whatever licence. For the captain that includes what somebody has said who is not aboard any more: they answer in her place."""
        return {r["what"] for b in {_blob(x) for x in what} for r in self.ark.store.rows("select who, what from boat_said where yes=1 and (what=? or what>? and what<?)", b, f"{b}=", f"{b}>") if r["who"] == who or who == "captain" and self._answers(who, r["who"].removeprefix(FOR))}          # ">" is the next letter after "="

    def _other(self, who: str, x: str, but: Iterable[str] = ()) -> bool:
        """Has she said yes to the very same file already, only not under this licence?"""
        return x[:1] not in NO_FILE and bool(self._forms(who, [x]) - {x, *but})

    def _mere(self, who: str, what: Iterable[str], papers: Iterable[str]) -> int:
        """Would a no to all this be about nothing but the licence (1), or about that as well (2)? The papers that the ship has written go with the rest, and so do libraries, and the piece as a whole."""
        what = {x for x in what if x[0] not in "/#"}; some = what - {*papers}; some = some - self._free(some) or some or what; n = sum(self._other(who, x, what) for x in some); return 0 if not n else 1 if n == len(some) else 2

    def _no_to(self, who: str, what: set[str], papers: set[str]) -> int:
        """The same about all that she is asked there at once. What she has said no to before is not asked."""
        return n if (n := self._mere(who, what, papers)) < 2 else self._mere(who, {x for x in what if not self._refused(who, x)}, papers)

    def _only_so(self, who: str, f: customs.Found) -> bool:
        """The same about a no that she has said before."""
        return self._mere(who, {x for w, whys in f.needs.items() if self._answers(who, w) for what in whys.values() for x in what if self._refused(who, x)}, f.papers) == 1

    def _word(self, who: str, what: str) -> int | None: return r["yes"] if (r := self.ark.store.row("select yes from boat_said where who=? and what=?", who, what)) else None

    def _refused(self, who: str, what: str) -> bool:
        """Has she said no to this file, or to words that stand in it? One short phrase alone is not enough: somebody else may have come to it as well, so there she is asked. And she is if she has said yes to it under another licence."""
        if (said := self._word(who, what)) is not None: return not said
        if what[0] == "!": return any(self._word(who, x) == 0 for x in _bare([what]))
        if self._other(who, what): return False
        if self._word(who, _blob(what)) == 0: return True
        some = self._marks(who, [what]); return sum(self.ark.store.row(f"select count(*) n from boat_said where who=? and yes=0 and what in ({','.join('?' * len(part))})", who, *part)["n"] for i in range(0, len(some), 900) if (part := some[i:i + 900])) >= ENOUGH

    def _missing(self, f: customs.Found) -> dict[str, dict[str, list[str]]]:
        """Who has not said yes to something yet. For somebody who is not aboard any more the captain answers, unless she had said something to it herself. That they have said yes to something of their own in the same file does not count for hers. And what its card says about a file that is not there cannot go out like that, so nobody is asked."""
        out: dict[str, dict[str, list[str]]] = {}
        for who, why, x in ((who, why, x) for who, whys in f.needs.items() for why, what in whys.items() for x in what):
            hers = self._here(who) or self._refused(who, x)
            if f"={LOST} " not in x and 1 not in {self._word(w, x) for w in (who, who if hers else FOR + who)}: out.setdefault(who if hers else "captain", {}).setdefault(why if hers else f"{f.less[who, why]}{INSTEAD.format(_plain(who, 40))}{f' {NO_IS[f.mere["captain"]]}' if GOES in f.less[who, why] else ''}", []).append(x)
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
        if no := self._said_no(f, who): return self._no_again(no, f) if who == p["who"] else f"Somebody to whom something in it belongs would {_rather(self._only_so(no, f))}, and has said so before. Nobody asks twice."          # who that is only whoever proposed it knows
        self._unsay(who, {x for whys in self._missing(f).get(who, {}).values() for x in whys} | ({*f.back} if who == "captain" else set()))
        db = self.ark.store.db; db.execute("delete from boat_asks where pull=? and who<>'ark'", (p["id"],)); db.execute("update boat_asks set what=? where pull=?", (json.dumps(self._kept(p["id"])._replace(tip="", decides=""), ensure_ascii=False), p["id"])); return ""          # what she had said yes to by proposing it the ship still has to know, for the day on which she takes it back

    def _no_again(self, who: str, f: customs.Found | None = None) -> str:
        name = self._names([who]); name = name[:1].upper() + name[1:]
        if f and self._only_so(who, f): return f"{name} would {_rather(True)}, and has said so before. Nobody asks twice."
        if not self._here(who): return f"{name}, who is not aboard any more, wanted it to stay aboard, or something in it. So it stays."
        return f"{name} would like it to stay aboard, or something in it, and has said so before. Nobody asks twice. If that has changed, the next word about it comes from there."

    # ---- asking for a yes -------------------------------------------------------------------
    def asked(self, who: str) -> list[dict[str, Any]]:
        """What waits for a word of hers."""
        return self.ark.store.rows("select a.*, p.title, p.who as by from boat_asks a left join pulls p on p.id=a.pull where a.who=? and a.said is null and (a.pull=0 or p.state='open') order by a.ts", who)

    def for_her(self, seat) -> str:
        """What she finds on her page when she wakes up: whether somebody would like a yes of hers, and for one of the senior crew what could go in."""
        name, out, g = self.ark.name_of, [], self.row()
        if asked := self.asked(seat.id): out.append(f"Somebody would like a yes of yours, so that something can go out into the world with the Life Boat, where {EVERYBODY}. `lifeboat` with do: yes or do: no and the number answers. If you say nothing, {silence(*asked)}:\n" + "\n".join(f"- {self.shows(seat.id, r)}" for r in asked[:6]) + (f"\n- and {len(asked) - 6} more; `lifeboat` alone shows all of them" if asked[6:] else ""))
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
        """For whoever looks at a request: whose yes is still missing, but not why. That only she sees who is asked. `mere`: and what a no of hers would be about, see `_mere`. `weighed`: whether the ship has compared it at all, just as it is now. `ready`: and nobody has anything against it. `terms`: what is to be said about the licence, unless that stands in her question already."""
        rows = {r["who"]: r for r in self.ark.store.rows("select * from boat_asks where pull=?", p["id"])} if p["state"] == "open" else {}; known = self._kept(p["id"]) if "ark" in rows else Kept()
        waits, never, weighed, mine = [w for w, r in rows.items() if r["said"] is None], json.loads(rows["ark"]["why"]) if "ark" in rows else [], known.tip == p["tip"], r if (r := rows.get(who)) and r["said"] is None else None
        asks = json.loads(mine["why"]) if mine else []; return {"waits": waits, "asks": asks, "ts": mine["ts"] if mine else 0, "mere": mine["mere"] if mine else 0, "never": never, "decides": known.decides, "weighed": weighed, "ready": weighed and not waits and not never, "terms": [t for t in known.terms if not any(a.startswith(re.split(", and (?:not|no longer) under ", t)[0] + ", with ") for a in asks)] if weighed and not never else []}

    async def weighed(self, id: int, aside: bool = False, pushed: bool = False) -> list[str]:
        """There is a new request, or something new in one. Whoever has to say something about it is asked, and hears it from the ship. Returns what is to be said to whoever proposes it. `aside`: she is not the one who waits for that, so a no reaches her as news. `pushed`: she has done it with git."""
        async with self._weighing:
            see = lambda: self.about(self.ark.given.pull_row(id), "captain"); was = see()
            try: return await self._weighed(id, aside, pushed)
            finally:
                if see() != was: self._stir(id)

    def _by_asking(self, who: str, f: customs.Found, meant: dict[str, str], acts: bool = False) -> set[str]:
        """Whoever proposes something of her own has said yes to that, under the licence that it has in the request itself (`meant`). `acts`: she is just doing it. When the ship only looks again, that is no new word of hers, so it takes nothing back that she has said since."""
        so = lambda x: x[0] in NO_FILE or all(x == _what(_blob(x), at, meant.get(at, "")) for at in f.where[x])
        new = lambda x: not self.ark.store.row("select 1 from boat_said where who=? and what=?", who, x) and not self._refused(who, x)
        gave = {x for what in f.needs.get(who, {}).values() for x in what if x[0] != "!" and so(x) and (acts or new(x))}; self._nod(who, gave); return gave

    async def _meant(self, p: dict[str, Any], f: customs.Found, acts: bool = False) -> dict[str, str]:
        """Under which licence each piece is in the request itself, by its folder. The captain may have written another one on the card in the boat since, and to that nobody has said yes by proposing something."""
        if not acts and all(self._word(p["who"], x) is not None for what in f.needs.get(p["who"], {}).values() for x in what if x[0] != "!"): return {}          # she has said something about all of it already
        cards, files = await self._in(p["tip"]); return {at: _under(c, files) for at, c in cards.items()}

    async def _in(self, commit: str) -> tuple[dict[str, dict[str, Any]], dict[str, str]]:
        """The pieces in a commit, by what their cards say, and its files."""
        h, b = await self._lies(); return {at: _card(at, x) for at, x in (await h.pieces(b, KINDS.values(), commit=commit))["pieces"].items()}, await h.files(b, commit)

    def _with(self, who: str, what: set[str], but: int = 0) -> list[int]:
        """The other requests in which there is any of this, or something with words to which she has said no. Her word is about those as well, so they may be ready now, or not any more."""
        piece = {x for x in what if x[0] in "/#"}                                   # that one is known again whoever stands on its card
        return [p["id"] for p in self.ark.given._asked_for(self.row()["id"]) if p["id"] != but and (any(x in what or self._refused(who, x) for x in self._hers(p["id"], who)) or piece & {*self._kept(p["id"]).keys})]

    def _kept(self, id: int) -> Kept: return Kept(*json.loads(r["what"])) if (r := self.ark.store.row("select what from boat_asks where pull=? and who='ark'", id)) else Kept()
    def _hers(self, id: int, who: str) -> set[str]: return {x for w, some in self._kept(id).whose.items() if self._answers(who, w) for x in some}

    async def withdrawn(self, p: dict[str, Any], tells: bool = True) -> None:
        """She has taken back what she had proposed, and with it goes the yes that she had given by that. Only what lies in the boat already is not touched: that she can take out. And if another request of hers would bring the same, she proposes it there as before, and hears which one that is: she may not know it, because that one was built on something that the captain has undone since."""
        gone, others = await self._forgets(p); who = p["who"]
        for id in others: await self.weighed(id, aside=True)
        too = [str(id) for id in others if (q := self.ark.given.pull_row(id))["who"] == who and q["state"] == "open" and (gone - self._free(gone)) & self._hers(id, who)]
        if tells and too and who != "captain": self.ark.given._tell(who, f"Something of what you have just taken back with pull request {p['id']} is in your pull request{'s' if too[1:] else ''} {words.listed(too)} as well, and there you still propose it.")

    async def _forgets(self, p: dict[str, Any], still: Iterable[str] = ()) -> tuple[set[str], list[int]]:
        """The same: what she has not said yes to any more, and which other requests have to be looked at again because of it. A library stays as it is if she is asked about it in one of those as well. `still`: what is in there as before, when she has only put something else in the place of the rest."""
        gone = {*self._kept(p["id"]).gave} - {*still} - await self._there(); gone -= self._free(gone) & {x for q in self.ark.given._asked_for(self.row()["id"]) if q["id"] != p["id"] for x in self._hers(q["id"], p["who"])}; self.ark.store.db.executemany("delete from boat_said where who=? and what=? and yes=1", [(p["who"], x) for x in gone])
        return gone, self._with(p["who"], gone, p["id"])

    async def _there(self) -> set[str]:
        """What a word can be about of all that lies in the boat."""
        out = {x for at, p in self.lies().items() for x in (f"/{at}", f"#{p['work']}")}
        with contextlib.suppress(NotNow): h, b = await self._lies(); out |= {*_whats(await h.files(b), self.lies()).values()}
        return out

    async def _weighed(self, id: int, aside: bool, pushed: bool) -> list[str]:
        given, st, name = self.ark.given, self.ark.store, self.ark.name_of
        if (p := given.pull_row(id))["state"] != "open": return []
        hers = p["who"]
        was, before = self._kept(id), json.loads(r["why"]) if (r := st.row("select why from boat_asks where pull=? and who='ark'", id)) else []
        note = lambda known, never=(): st.db.execute("insert or replace into boat_asks(pull, who, what, why, ts, said) values(?,'ark',?,?,?,'told')", (id, json.dumps(known, ensure_ascii=False), json.dumps(never[:12], ensure_ascii=False), time.time()))
        async def others(some: Iterable[int]) -> None:
            for other in sorted({*some}): await self._weighed(other, True, False); self._stir(other)
        def stays(no: str, f: customs.Found | None = None) -> list[str]:
            given._settle(p, "declined", no if no == "captain" else ""); why = self._no_again(no, f)          # whose no it was only she hears who has proposed it
            if aside: given._tell(hers, f"\"{words.quoted(p['title'])}\" does not go into the Life Boat. {why}")
            return [why]
        try: f = await self._weigh(p["tip"], hers); meant = await self._meant(p, f, not aside); decides = "" if hers == "captain" else f.decides or given.captains_word(p, await given.harbour.compare(given._berth(self.row()), p["tip"]))
        except NotNow as e:
            if given.pull_row(id)["state"] != "open": return []
            if isinstance(e, _Old) and (no := await self._taken_back(p, e.paths)): return stays(no)
            note(was._replace(tip="", decides="")); return [str(e)]            # what was found in it before says nothing about how it is now
        if given.pull_row(id)["state"] != "open": return []                         # decided while the ship was comparing
        if no := await self._taken_back(p, f.paths, f.pieces): return stays(no)
        whose = {w: sorted({x for some in whys.values() for x in some}) for w, whys in f.needs.items()}
        gone, again = await self._forgets(p, whose.get(hers, ())) if was.tip != p["tip"] and {*was.gave} - {*whose.get(hers, ())} else (set(), []); now = Kept(p["tip"], decides, sorted({*was.gave} - gone), whose, sorted(f.keys), f.terms, sorted(f.papers), f.cards); note(now, f.never)          # what she has replaced before anybody has taken it in she has not said yes to
        if f.never:
            if aside and not {*f.never[:12]} <= {*before}: given._tell(hers, f"About your pull request {id}, \"{words.quoted(p['title'])}\" (LIFEBOAT): {_never(f)}")          # it was something else that has changed, so she does not know it yet
            await others(again); return [_never(f)]
        if (no := self._said_no(f, *(() if aside else (hers,)))) and no != hers: said = stays(no, f); await others(again); return said
        if no:                                                                      # she had tried to take it out, for example, and now it only wants to come in again because the captain has undone something
            given._settle(p, "withdrawn", hers); given._tell(hers, f"Your pull request {id}, \"{words.quoted(p['title'])}\" (LIFEBOAT), is withdrawn, because you would {_rather(True) if self._only_so(hers, f) else 'like it to stay aboard, or something in it'}.")
            await others([*again, *(await self._forgets(p))[1]]); return []
        if hers == "captain" and not aside: self._unsay(hers, f.back)
        mine, known = f.needs.get(hers, {}), {x for x in whose.get(hers, ()) if self._word(hers, x) == 1}; gave = self._by_asking(hers, f, meant, not aside) - known; note(now._replace(gave=sorted({*was.gave, *gave} - gone))); self._brought(f); waits = self._missing(f)
        out = [*f.terms, *([f"Something of your own is in it as well, and by proposing it you have said yes to that: {_some(sorted(some, key=_open), 6)}"] if hers != "captain" and (some := [why for why, what in mine.items() if why not in f.made and all(self._word(hers, x) == 1 for x in what)]) else [])]
        self._ask(id, waits, f.mere, f"{name(hers)} would like to put \"{words.quoted(p['title'])}\" into the Life Boat", f"`pull_request` with do: look, number: {id} shows all of it.")
        if some := [w for w in waits if w != hers]: out.append(f"It goes no further without a yes from {self._names(some)}, because something in it is theirs to decide. The ship has asked. Nobody needs to give a reason, and silence means that it stays here.")
        if hers in waits: out.append("There is something in it that you should know about, so it needs a yes of your own as well.")          # the captain about what leads to them, and whoever has pushed it when another licence held
        if pushed and {f"{at}/{keepsakes.OPEN}" for at in f.pieces} & (f.paths | {*await given.harbour.files(given._berth(self.row()))}): out.append(f"There is an `{keepsakes.OPEN}` in it, which has its modules inside of it. If the ship has made that one, it is still as it was before: propose the piece once more with `lifeboat`, and the ship makes it anew.")
        await others([*again, *(self._with(hers, gave, id) if gave else ())])
        if decides: out.append(decides)
        elif not waits: self._ready(p); out.append("Now one of the senior crew can take it in, or you do." if hers == "captain" else "Now a senior who has not proposed it herself can take it in.")
        return out

    def _ask(self, id: int, waits: dict[str, dict[str, list[str]]], meres: dict[str, int], what: str, look: str) -> None:
        """Whoever has to say something about it is asked: once, and not again about what she has said no to, nor about what she has been asked already and left unanswered."""
        st, flat = self.ark.store, lambda r: {x for some in json.loads(r["what"]) for x in some}; waits = {who: left for who, whys in waits.items() if (left := whys if id else {why: some for why, all in whys.items() if (some := [x for x in all if not self._refused(who, x)])})}
        for r in st.rows("select who from boat_asks where pull=? and said is null", id):
            if r["who"] not in waits: st.db.execute("delete from boat_asks where pull=? and who=?", (id, r["who"]))          # it is not in there any more
        for who, whys in waits.items():
            all, why = {x for some in whys.values() for x in some}, sorted(whys, key=_open); what_ = json.dumps([whys[w] for w in why]), json.dumps(why, ensure_ascii=False), (mere := meres[who])
            if (was := st.row("select * from boat_asks where pull=? and who=? and said is null", id, who)) and all <= flat(was): st.db.execute("update boat_asks set what=?, why=?, mere=? where pull=? and who=?", (*what_, id, who)); continue          # less than she has read is the same question
            knows = not was and any(all <= flat(r) for r in st.rows("select what from boat_asks where who=? and said is null and pull<>?", who, id))
            st.db.execute("insert or replace into boat_asks(pull, who, what, why, mere, ts, said) values(?,?,?,?,?,?,null)", (id, who, *what_, time.time()))
            if who != "captain" and not knows: self.ark.given._tell(who, f"{what}, from where it goes out into the world, and there {EVERYBODY}. That needs your yes: {_some(why, NEWS)} {look} `lifeboat` with do: yes or do: no, {_ANSWERS.format(id)}. What is out in the world cannot be called back. If you say nothing, {silence({'mere': mere})}.")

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
            p, r = given.pull_row(id) if id else None, row(); rest, papers = await self._all_of_it(p, who) if id and not yes else (set(), set()); hers = self._hers(id, who) | rest if id and not yes else set()          # a no is about all of it that is hers, also about what she had said yes to
            if r and p and p["state"] != "taken": hers -= await self._gave(who)     # but not about what she has put into the boat herself
            if not r and (not hers or p["who"] == who): return self._objects(p, who, text), set()
            if not r: st.insert("boat_asks", pull=id, who=who, what=json.dumps([sorted(hers)]), why=json.dumps(["Something in it is yours, and you have said no to that."]), mere=self._mere(who, hers, self._kept(id).papers), ts=time.time(), said="no"); r = row()
            if yes and r["said"] != "yes" and r["ts"] != (asked if who == "captain" else self._read.get((who, id))):
                if who == "captain": raise NotNow("There is something else in it than what you have read, so your yes is not written down yet. Look at the question as it is now, and say it once more.")
                raise NotNow(f"That question is another one by now, or you have not seen it yet, so your yes is not written down. This is what it is about: {self.shows(who, r | {'title': p['title'] if p else '', 'by': p['who'] if p else ''}, 999)} Out there {EVERYBODY}. If it may go out, say yes once more.")
            what = {x for some in json.loads(r["what"]) for x in some}; mere = not yes and r["mere"] == 1; what = {x for x in what if x[0] not in "/#"} if mere else what | hers          # if only the licence was the question, she has read that a no is about nothing else
            for why, some in zip(json.loads(r["why"]), json.loads(r["what"])) if who == "captain" else ():
                if gone := _IN_PLACE_OF.search(why): self._note(FOR + gone[1], some, yes or None)          # they have said it in the place of somebody else
            if yes: self._nod(who, what)
            else: what = await self._not_so(who, id, what, papers, mere)
            st.db.execute("update boat_asks set said=? where pull=? and who=?", ("yes" if yes else "no", id, who)); self._stir(id)
            if yes: return self._thanks(p, who, text), what
            held, still = await self._held(who, what), "" if mere else await self._as_before(who, id, what)          # the same may lie in the boat by another way
            if not p or p["state"] == "taken": return (held or "What that question was about does not lie in the Life Boat like that any more, so like that nothing of it goes out from here.") + still, what
            if p["state"] != "open": return (held or "That is decided already, and it does not go in.") + still, what
            given._settle(p, "declined", who if who == "captain" else ""); says, title = f" {self.ark.name_of(who)} says: \"{words.quoted(text)}\"" if text else "", f"\"{words.quoted(p['title'])}\""; under = {_named(c) for c in self._cards_of(id)}
            under = under.pop() if len(under) == 1 else "the licence that its card names"
            if p["who"] == "captain": self.ark.bus.emit("boat", who, None, do="no", title=p["title"], text=text or None, under=under if mere else None)
            else: given._tell(p["who"], f"{self.ark.name_of(who)} {f'would rather not have {title} go out under {under}' if mere else f'would like {title} to stay aboard, or something in it'}, so it does not go into the Life Boat{' like this' if mere else ''}.{says}")
            if mere: return f"It does not go out under that licence. Only whoever has proposed it hears of that. Nobody asks you about exactly the same again, but if it is another version by then, or another piece, you are asked once more.{f' {held}' if held else ''}", what
            return f"{'That one does not go in' if held or r['mere'] else 'It stays aboard'}. Only whoever has proposed it hears of that, and nobody asks you about {'the same' if r['mere'] else 'it'} again.{f' But something of it lies there in another piece. {held}' if held else ''}{still}", what

    async def _not_so(self, who: str, id: int, what: set[str], papers: set[str], mere: bool) -> set[str]:
        """Her no is written down. Returns what it was about, and that includes other versions of the same piece, which have not come in yet. Papers and libraries many pieces have, so it is not about those, unless there is nothing else. But that she had said yes to them before is over, as far as they lie in no other piece."""
        there, less, else_ = await self._there(), what - papers - self._free(what) or what, {p["id"]: (p["who"], self._hers(p["id"], who)) for p in self.ark.given._asked_for(self.row()["id"]) if p["id"] != id}
        self._note(who, {x for x in what - less - there if self._word(who, x) == 1 and not any(x in some for _, some in else_.values())}, None)
        return self._nod(who, less, False, mere, await self._ever(who, [k[1:] for k in self._kept(id).keys if k[0] == "/"]) - there - {x for by, some in else_.values() if by == who for x in some})

    async def _as_before(self, who: str, id: int, what: set[str]) -> str:
        """The same words can lie in the boat already, or wait in another request, with a yes of hers from before. That was about something else, so it stands. But she hears of it, and how she can take that back as well."""
        marks = {*self._marks(who, [x for x in what if not self._other(who, x, what)])}
        if len(marks) < ENOUGH: return ""
        lie, wait, ids = {}, [], []
        with contextlib.suppress(NotNow):
            (h, b), lies, mine = await self._lies(), self.lies(), await self._gave(who); alike = lambda x: x not in what and x not in mine and self._word(who, x) == 1 and len(marks & {*self._marks(who, [x], None)}) >= ENOUGH
            for at, x in ((at, x) for path, x in _whats(await h.files(b), lies).items() if (at := customs.place(path)) in lies and alike(x)):
                lie[at] = f"\"{words.quoted(lies[at]['title'])}\""; ids += [r["pull"] for r in self.ark.store.rows("select a.pull from boat_asks a join pulls p on p.id=a.pull where a.who='ark' and p.state='taken' order by a.pull desc") if x in self._hers(r["pull"], who)][:1]
            for p in self.ark.given._asked_for(self.row()["id"]):
                if p["id"] != id and any(map(alike, self._hers(p["id"], who))): wait.append(f"pull request {p['id']}, \"{words.quoted(p['title'])}\""); ids.append(p["id"])
        where = [*([f"{words.listed([*lie.values()])}, which {'lie' if len(lie) > 1 else 'lies'} in the Life Boat"] if lie else []), *([words.listed(wait)] if wait else [])]
        return "" if not where else f" But you have said yes to the same words in {', and in '.join(where)}, and that stays so" + ("." if who == "captain" else f" until you say no there as well (`lifeboat`, do: no, number: {' or '.join(map(str, sorted({*ids})))})." if ids else ". Whoever made it can take it out, or the captain.")

    async def _all_of_it(self, p: dict[str, Any], who: str) -> tuple[set[str], set[str]]:
        """A piece of hers that this request is about and that does not lie in the boat. If it did when she was asked, the question was only about what was new in it. But by now all of it would come in with the next one. And those of its files that the ship has written: with them alone nobody would know the piece again."""
        out, papers, away = set(), set(), {*(k[1:] for k in self._kept(p["id"]).keys if k[0] == "/"), p["branch"].partition("/")[2]} - {*self.lies()}
        if not away: return out, papers
        with contextlib.suppress(NotNow):
            cards, files = await self._in(p["tip"])
            for at, c in ((at, c) for at, c in cards.items() if at in away and any(self._answers(who, m["id"]) for m in c["makers"])):
                its = {path: x for path, x in _whats(files, {at: c}).items() if customs.place(path) == at}; out |= {f"/{at}", *([f"#{c['work']}"] if c["work"] else []), *its.values()}
                papers |= {x for path, x in its.items() if self._ours(path, x) and not self._marks(who, [x])}          # what the ship has written, and nothing of hers stands in it
        return out, papers

    async def _gave(self, who: str) -> set[str]:
        """What she has put into the boat herself, or is just proposing for it: it lies there in a piece of her own, and with a yes of hers. That she can take out, or take back, whenever she likes."""
        its = {at: p for at, p in self.lies().items() if any(m["id"] == who for m in p["makers"])}; h, b = await self._lies(); files = _whats(await h.files(b), its) if its else {}
        return {x for x in {x for path, x in files.items() if customs.place(path) in its} | {x for at, p in its.items() for x in (f"/{at}", f"#{p['work']}")} | {x for p in self.ark.given._asked_for(self.row()["id"]) if p["who"] == who for x in self._kept(p["id"]).gave} if self._word(who, x) == 1}

    def _thanks(self, p: dict[str, Any] | None, who: str, text: str) -> str:
        if not p or p["state"] == "taken": return "Thank you."
        if p["state"] != "open": return "Thank you. That request is closed by now, so it does not go in. If somebody proposes it once more, your yes counts."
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

    def _hers_there(self, who: str, what: str, piece: dict | None) -> bool:
        """Is this file hers in that piece as well? The same one can lie in somebody else's, who had it first, or in every piece that is made with the same library, and her no is not about those. And where the captain answers for somebody, what she has said herself still counts."""
        return any(self._answers(who, w) and (w == who or self._word(w, what) != 1) for w in (*(m["id"] for m in (piece or {}).get("makers", ())), *(w.lstrip("?") for w in self._whose(_blob(what)))) if w)

    async def _held(self, who: str, what: set[str]) -> str:
        """She has said no to something that lies in there already, or nothing of it does. Whoever can take it out hears which piece it is, and she hears how it stands."""
        if not self.row(): return ""
        try:
            async with self._hands: h, b = await self._lies(); files = await h.files(b); there = await h.files(b, c) if (c := (self.ark.store.get("lifeboat:out") or {}).get("commit")) else {}; await self.refresh()          # if somebody is just sending it, it is out by then, and she hears that
        except NotNow: return "It is written down, and it does not go out like this."
        lies, given, name, said = self.lies(), self.ark.given, self.ark.name_of(who), []; keys, sent = _whats(files, lies), _whats(there, self._sent); hit = {path for path, blob in files.items() if f"!{blob} {path}" in what or keys[path] in what and self._hers_there(who, keys[path], lies.get(customs.place(path)))}
        for at in [at for at in lies if f"/{at}" in what or any(customs.place(path) == at for path in hit)]:
            p, own = lies[at], {path for path in hit if customs.place(path) == at and not self._ours(path, files[path])}; out = p["is"] == "out" or f"/{at}" not in what and bool(own) and all(sent.get(path) == keys[path] for path in own)          # all that is hers in it may be out there already, whatever else is new
            title = f"\"{words.quoted(p['title'])}\""; makers = {m["id"] for m in p["makers"]}; how = "It is out in the world like this already." if out else "As long as it lies there, the boat cannot be sent."
            if f"/{at}" not in what and self._mere(who, (its := {path: keys[path] for path in hit if customs.place(path) == at}).values(), {x for path, x in its.items() if self._ours(path, x)}) == 1:          # only the licence is the matter
                no, helps = f"would rather not have {title} go out under {_named(p)}, and that is what its card says now. {how}", "propose it once more under another licence (`lifeboat`, do: propose, license)"; away = f", or take it out (do: take_out, piece: {at})"
                for w in makers - {who, "captain"}: given._tell(w, f"{name} {no} You can {helps}{away}. The captain can change it as well.")
                for s in self.seniors():
                    if s.id not in (who, *makers): given._tell(s.id, f"Somebody to whom something in {title} belongs {no} Whoever made it can {helps}, or the captain changes it.")
                if who != "captain": self.ark.bus.emit("boat", None, None, do="held", title=p["title"], out=out, mere=True)
                said.append((f"{title} is out in the world under that licence already, and that cannot be called back." if out else f"{title} does not go out under {_named(p)}.") + (f" You can {helps}{away}." if who in makers and who != "captain" else "" if who == "captain" else f" Whoever made it can propose it once more under another one, or the captain changes it. They have it from the ship now.")); continue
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
        if not said and any(x[:1] not in NO_FILE and x in sent.values() for x in what): said.append("What that question was about is out in the world like that already, and that cannot be called back. Here it does not lie like that any more.")
        return " ".join(said)

    async def may_go_in(self, p: dict[str, Any], who: str) -> None:
        """Raises NotNow with the reason if it cannot be taken in. Weighed again in this very moment, because she may have pushed something."""
        if p["who"] == who and who != "captain": raise NotNow("That is your own, and nothing goes into the Life Boat that only one of you has looked at. Another senior takes it in, or the captain.")
        f = await self._weigh(p["tip"], p["who"])
        if f.never: raise NotNow(_never(f))
        self._by_asking(p["who"], f, await self._meant(p, f))
        if waits := self._missing(f):
            await self.weighed(p["id"], aside=True)
            if self.ark.given.pull_row(p["id"])["state"] != "open": raise NotNow(f"Somebody to whom something in it belongs would {_rather(bool(no := self._said_no(f)) and self._only_so(no, f))}, and has said so before.")
            raise NotNow("It needs your own yes first: there is something in it that you should know about." if list(waits) == [who] else f"It still waits for a yes from {self._names(waits)}. The ship has asked, and nobody has to hurry.")
        if f.decides and who != "captain": raise NotNow(f.decides)
        self._going[p["id"]] = f

    async def taken(self, p: dict[str, Any], who: str, text: str) -> None:
        """It lies in there now. Whoever something in it belongs to hears of it, also if she has said yes to it some time ago."""
        f, title, name, was = self._going.pop(p["id"], None) or customs.Found(), words.quoted(p["title"]), self.ark.name_of(who), self.lies(); await self.refresh(); h, b = await self._lies(); await self._tidy(h, b)
        if who == "captain": self._unsay(who, f.back)
        for at in f.pieces & was.keys() & self.here.keys():                         # whoever has said yes to standing on the card of something that lay there before has said yes to what lay there, too
            for m in {m["id"] for m in self.here[at]["makers"]} - {m["id"] for m in was[at]["makers"]}: w = m if self._here(m) else FOR + m; self._note(w, [x for x in (f"/{at}", f"#{self.here[at]['work']}", *(x for path, x in _whats(await h.files(b), self.here).items() if customs.place(path) == at)) if self._word(w, x) is None and not self._refused(m if w == m else "captain", x) and m not in {o.lstrip("?") for o in self._whose(_blob(x))}], True)          # but if something in it is hers by anything else than that card, she is asked about it
        its = [x for at in f.pieces if (x := self.here.get(at))]; before = any(x["is"] != "new" or "once" in x or x.get("been") for x in its); late = {w: no for w in {w if self._here(w) else "captain" for w in f.needs} if (no := {x for o, whys in f.needs.items() if self._answers(w, o) for some in whys.values() for x in some if self._refused(w, x)})}
        for w in {p["who"], *f.needs} - {who, "captain", *late}: self.ark.given._tell(w, f"{name} has taken \"{title}\" into the Life Boat. " + ("An earlier one has been out in the world already, and this one goes with the next sending. Until then whoever made it can still take it out" if before else "It goes out into the world the next time that the boat is sent. Until then whoever made it can still take it out, and nobody out there will ever have seen it") + " (`lifeboat`, do: take_out)." + (f" {name} says: \"{words.quoted(text)}\"" if text else ""))
        for w, no in late.items():                                                  # she had not said that yet when it was looked at for the last time
            if (said := await self._held(w, no)) and w == "captain": self.ark.bus.emit("boat", None, None, do="held", title=p["title"], out=False)
            elif said: self.ark.given._tell(w, f"{name} has taken \"{title}\" into the Life Boat just while you said no to something that is in it as well. {said}")

    # ---- what lies there ------------------------------------------------------------------
    async def take_out(self, who: str, at: str) -> str:
        """What somebody has made she can take back, at any time and without asking. And the captain can, because it goes out from their address. After that nothing of it comes in again without her yes, as far as the ship knows it again."""
        await self.home(); await self.refresh(); at = at.strip().strip("/"); lies = self.lies(); same = lies.get(at); at = at.lower()          # what is spelled exactly like that comes first
        if not (p := same or next((p for f, p in lies.items() if f.lower() == at), None) or next((p for p in lies.values() if at in (p["folder"].partition("/")[2].lower(), p["title"].lower())), None)): raise NotNow(f"There is no {words.quoted(words.line(at, 60)) or 'such piece'} in the Life Boat. `lifeboat` alone shows what there is.")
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
                keys, files, makers = [f"/{at}", *([f"#{p['work']}"] if p["work"] else [])], _whats(await h.files(b, main), self.lies()), [m["id"] for m in p["makers"]]; its = {path: _blob(x) for path, x in files.items() if customs.place(path) == at}
                stays = {x for path, x in files.items() if (other := customs.place(path)) != at and (l := self.lies().get(other)) and (who == "captain" or any(m["id"] == who for m in l["makers"]))}          # what lies there in another piece of hers as well stays there
                if who == "captain": stays |= {x for q in given._asked_for(self.row()["id"]) if self.ark.store.row("select 1 from boat_asks where pull=? and who=? and said='yes'", q["id"], who) and not {*keys} & {*self._kept(q["id"]).keys} for x in self._hers(q["id"], who)}          # and what the captain has said yes to in another request is a yes still
                self._note(who, keys, False)                                        # first of all. If the rest does not work just now, it does not go out all the same
                try: tip = (await h.write(b, _step(NEXT, me, me, f"{p['title']} is taken out", main, [f"D {_quoted(at)}\n".encode()]) + b"done\n", NEXT))[NEXT]; await h.take(b, tip, words="", by=name, on=main); break
                except NotNow as e:
                    if again and isinstance(e, Moved): continue
                    if who == "captain": raise
                    self.ark.bus.emit("boat", who, None, do="stuck", title=p["title"], text=str(e))
                    raise NotNow(f"It cannot be taken out just now. {e} That is for the captain to do, who has heard from the ship that you would like it out." + (" Until then the boat is not sent." if p["is"] == "new" else "")) from None
                finally: await h.forget(b, NEXT)
            self._note(who, self._forms(who, {*its.values(), *(x for x in await self._ever(who, [at]) if x[0] not in NO_FILE)}) - stays, None); self.ark.store.db.execute("update boat_said set yes=null where who=? and yes=1 and what like '%=%' and substr(what, ?)=?", (who, -len(at) - 1, f" {at}")); stay = {_blob(x) for x in stays}          # a yes from before does not bring it back, whichever version it was and under whatever licence
            if who == "captain": self._note(who, self._tells({blob for path, blob in its.items() if not self._ours(path, blob)} - stay), False)          # and by that it is known again
            await self.refresh(); await self._tidy(h, b)
        if was_out := p["is"] != "new": self.ark.bus.emit("boat", who, "lifeboat", do="out", title=p["title"])          # what nobody has seen out there goes without a word
        for w in {*makers, *(s.id for s in self.seniors() if was_out)} - {who, "captain"}: given._tell(w, f"{name} has taken \"{title}\" out of the Life Boat." + ((" Out there it can still be seen until a senior sends the boat out again (`lifeboat`, do: send)." if self.address else " Out there it can still be seen, and as long as the boat has no address the ship cannot change that.") if was_out else "") + (" Where you have it, it stays yours." if w in makers else ""))
        easy = sorted(path.split("/", 2)[2] for path, blob in its.items() if not self._ours(path, blob) and not OWN.fullmatch(path.split("/", 2)[2]) and (_alike(path) or self._free([blob], few=True)))
        back = "" if who == "captain" else " Without a yes of yours nothing of it comes in again, as far as the ship knows it again: by the same file, or by seven words in a row." + (f" But it may not know {_listed(easy)} again: a font, a file of a few letters, and one that names a licence itself, as libraries do, can be anybody's." if easy else "")
        for q in given._asked_for(self.row()["id"]):                                # nor what she had proposed herself
            if q["who"] == who and await self._brings(q, at, {*keys, *self._tells(its.values())} - stay): back += await self._takes_back(q, who, "would have brought it back")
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
        try: f = await self._weigh(q["tip"], q["who"]); return any(customs.place(n) == at for n in f.paths) or any(_blob(x) in what for w, whys in f.needs.items() if self._answers(q["who"], w) for some in whys.values() for x in some)
        except _Old as e: return any(customs.place(n) == at for n in e.paths)
        except NotNow: return q["branch"].partition("/")[2] == at                   # the ship cannot look just now, but so it has named the branch itself. Any other one it looks at again before it goes in

    async def _tidy(self, h, b) -> None:
        """Questions about something that does not lie in there any more are over."""
        st, files = self.ark.store, await h.files(b); there = {*_whats(files, self.lies()).values(), *(f"!{blob} {path}" for path, blob in files.items())} | {x for at, p in self.lies().items() for x in (f"/{at}", f"#{p['work']}")}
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
        if not got["part"]: raise NotNow(f"Something has come in at the Life Boat's address that did not go out from here, and the ship writes over nothing. The captain can bring it home: `git -C {_cmd(self.top)} pull --no-rebase {to} main`.")
        await self._stands(base); here, there = ({at: _card(at, x) for at, x in got[k].items()} for k in ("pieces", "outside")); c = await h.cargo(b, since=base, names=await customs.captains(self.ark, to))
        if c["base"] != got["tip"]: raise NotNow("Something was just taken in. Try again in a moment.")
        old, new = await h.files(b, base) if base else {}, await h.files(b, c["base"]); f = await self._found(c["files"], lambda w, what: self._word(w, what) == 1, there, here, base=c["base"], old=old, new=new, limit=1 << 30); self._brought(f); waits, held = self._missing(f), {}; whole = next((x for x in c["files"] if x["path"] == "LICENSE"), None)
        if "LICENSE" not in new or whole and whole["blob"] != git_name(_agpl()) and not _is_agpl((whole.get("text") or "").encode()): f.never.append(f"LICENSE in the Life Boat is not the text of {AGPL}, and the ship tells everybody that all of it goes out under that. So first it has to lie there again, which is for the captain to do: `cp {_cmd(PACKAGE.parent / 'LICENSE')} {_cmd(self.top)}/`, and then a commit in there.")
        for who, x in ((who, x) for who, whys in waits.items() for x in {x for some in whys.values() for x in some}):          # which of them is held up, and by whom
            for at in f.where[x]: held.setdefault(at, {}).setdefault(who, set()).add(x)
        goes = [{**(here.get(at) or there[at]), "is": "gone" if at not in here else "new" if at not in there else "changed"} for at in sorted({*here, *there}) if here.get(at, {}).get("tree") != there.get(at, {}).get("tree")]
        return {"address": to, "commit": c["base"], "base": base, "front": got["front"], "here": here, "goes": goes, "rest": [x for x in c["files"] if "/".join(x["path"].split("/")[:2]) not in {*here, *there}], "never": f.never, "waits": waits, "mere": f.mere, "held": [self._holds(at, here, who, f.papers) for at, who in held.items()], "bytes": sum(x["size"] for x in c["files"] if x["kind"] != "gone")}

    def _holds(self, at: str, here: dict[str, dict], who: dict[str, set[str]], papers: set[str]) -> str:
        """Why a piece cannot go out just now, for whoever would like to send it. Who has said no stays between her and whoever made it. `who`: to what each of them has not said yes."""
        title, said = f"\"{words.quoted(here[at]['title'])}\"" if at in here else words.quoted(at), {w: {x for x in some if self._refused(w, x)} for w, some in who.items()}; ask, mere = [w for w, some in who.items() if some - said[w]], [w for w, some in said.items() if at in here and self._mere(w, some, papers) == 1]; no = [w for w, some in said.items() if some and w not in mere]
        one = lambda some: "The captain" if some == ["captain"] else f"Somebody to whom something in {title} belongs"
        out = [f"{one(no)} would like {'something in ' + title if no == ['captain'] else 'it'} to stay aboard. {'Whoever made it can take it out, or the captain.' if at in here else _without(title)}"] if no else []
        if mere: out.append(f"{one(mere)} would rather not have {title if mere == ['captain'] else 'it'} go out under {_named(here[at])}, and that is what its card says now. Whoever made it can propose it once more under another licence, or the captain changes it.")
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
        if w["commit"] == self.tip: self._ask(0, w["waits"], w["mere"], "Something lies in the Life Boat already", "`lifeboat` alone shows what lies in it."); self._stir(0)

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
        if rest or page: out.append(_step(OUT, me, me, "What lies in the boat" if {x["path"] for x in w["rest"]} <= {"README.md", "LICENSE"} else "Around the pieces", start, rest + page))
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
def _cmd(p: Path) -> str: return _at(p) if (whole := shlex.quote(str(p))) == str(p) else whole          # the same in a command that the captain can copy
def _plain(text: Any, most: int) -> str: return words.line(HIDDEN.sub(" ", str(text or "").encode("utf-8", "replace").decode()), most)          # half a letter cannot be written down anywhere
def _alike(path: str) -> bool: return bool(OWN.fullmatch(path.split("/", 2)[-1]) or customs.TERMS.fullmatch(path.rpartition("/")[2]))          # a licence and a package.json many pieces have, and they are nobody's because she had them first
def _paper(path: str) -> bool: return path.count("/") == 2 and bool(PAPERS.fullmatch(path.rpartition("/")[2]))
def _size(n: int) -> str: return f"{n / 1e6:.1f} MB" if n >= 1e5 else f"{max(n // 1000, 1)} KB"
_ANSWERS = "number: {} answers"          # by that a question in her news is known again
def _rather(mere: bool) -> str: return "rather not have it go out under that licence" if mere else "like it to stay aboard"
def silence(*asked: dict[str, Any]) -> str: return "everything stays as it is" if any(r["mere"] for r in asked) else "it stays aboard"          # under the licence from before it may be out in the world already
def _open(why: str) -> tuple[bool, bool]: return GOES not in why, not any(x in why for x in customs.PRIVATE)          # the licence comes first, and then what nobody else can read
def _some(why: list[str], most: int) -> str: return " ".join(why[:most]) + (f" And {len(why) - most} more; `lifeboat` alone shows all of them." if len(why) > most else "")
def _bare(what: Iterable[str]) -> list[str]: return [x.partition(" ")[0] for x in what if x[0] == "!"]          # without the name of the file
def _without(title: str) -> str: return f"What helps is another {title}, without that: proposed with git, or committed by the captain."


def _fits(name: str) -> bool:
    """Can a folder, a branch and an address all have this name?"""
    return bool(re.fullmatch(r"[A-Za-z0-9][\w.-]{0,59}", name, re.A)) and ".." not in name and not name.endswith((".", ".lock"))


def _kind(at: str) -> str: return next(k for k, top in KINDS.items() if top == at.partition("/")[0])          # what it is by the folder in which it lies. That stays, whatever is said later
def _never(f: customs.Found) -> str: return f"It cannot go out as it is. {' '.join(f.never[:6])}"


def _by_place(files: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """The files of each piece. One request may bring very many, so nobody looks for them piece by piece."""
    out: dict[str, list[dict[str, Any]]] = {}
    for x in files: out.setdefault(customs.place(x["path"]), []).append(x)
    return out


def _read(card: str) -> dict[str, Any] | None:
    """A card, or nothing if it is none that the ship can read."""
    def once(some: list[tuple[str, Any]]) -> dict[str, Any]:
        if len(out := dict(some)) < len(some): raise ValueError                     # whoever reads it out there may take the other one
        return out
    try: c = json.loads(card, object_pairs_hook=once)
    except (ValueError, RecursionError): c = None
    return c if isinstance(c, dict) else None


def _card(at: str, x: dict[str, Any]) -> dict[str, Any]:
    """What its card says, or what can be told without one. Anybody may have written it, so only what looks right counts. `torn`: there is one, and nobody can read it."""
    c = _read(x["card"]); torn = c is None and bool(x["card"]); c = c or {}; head = re.search(r"^#\s+(.+)$", x.get("read", ""), re.M); some = c.get("makers") if isinstance(c.get("makers"), list) else []
    return {"folder": at, "torn": torn, "title": _plain(c.get("title"), 80) or _plain(head[1] if head else "", 80) or at.partition("/")[2], "words": _plain(c.get("words"), 600), "license": _plain(c.get("license"), 300) or AGPL, "stated": bool(_plain(c.get("license"), 300)), "odd": next((_plain(k, 40) for k in c if k != "license" and re.fullmatch(r"licen[sc]es?", k.strip(), re.I)), ""), "makers": [{"id": _plain(m["id"], 40), "name": _plain(m.get("name"), 40) or _plain(m["id"], 40)} for m in some[:20] if isinstance(m, dict) and isinstance(m.get("id"), str) and m["id"].strip()],
            "open": _plain(c.get("open"), 300), "work": c["gallery"] if type(c.get("gallery")) is int and 0 < c["gallery"] < 1 << 63 else None, **{k: x[k] for k in ("cover", "files", "bytes", "tree", "been") if k in x}}


# ---- under which licence ------------------------------------------------------------------------
@functools.cache
def _agpl() -> bytes: return (PACKAGE.parent / "LICENSE").read_bytes()          # the ship's own licence is that of the boat, too


def _is_agpl(data: bytes) -> bool:
    """The same licence lies about with other line ends, and with older addresses in it. There is no letter in it that is not a plain one, so nothing can be written between its words that looks like more of them."""
    said = lambda t: [w for w in WORD.findall(t.lower()) if w not in ("http", "https")]; return len(_agpl()) < 2 * len(data) < 4 * len(_agpl()) and (text := data.decode("utf-8-sig", "replace")).isascii() and said(text) == said(_agpl().decode())


def _strange(files: dict[str, bytes], was: dict[str, Any] | None = None) -> list[str]: return sorted(n for n, data in files.items() if OWN.fullmatch(n) and (was and was["license"] != AGPL or not _is_agpl(data)))          # the licences at the top of a piece that are not the one that it has
def _listed(own: list[str]) -> str: return words.listed([words.quoted(n) for n in own[:4]])
def _own(p: dict[str, Any]) -> str: return p["license"].removeprefix(SEE) if p["license"].startswith(SEE) else ""          # the file in a piece in which its licence stands
def _named(p: dict[str, Any], lies: str = "lies") -> str: return f"a licence of its own, which {lies} in it as {words.quoted(own)}" if (own := _own(p)) else words.quoted(p["license"])


def _says(p: dict[str, Any], page: str) -> bool:
    """Does somebody's own page name the licence that a piece has? However it is spelled, and whatever the version."""
    name = _own(p) or re.sub(r"-\d.*", "", p["license"]); return bool(re.search(rf"(?<![a-z]){'[ -]*'.join(map(re.escape, name.split('-')))}(?![ -]*(?:SA|NC|ND)\b)", page, re.I))


def _under(p: dict[str, Any], files: dict[str, str]) -> str:
    """Another licence than the usual one, or nothing. If it lies in the piece itself, what stands in there counts, and not what the file is called."""
    return "" if p["license"] == AGPL else files.get(f"{p['folder']}/{own}") or LOST if (own := _own(p)) else p["license"]


def _what(blob: str, at: str, under: str) -> str: return f"{blob}={under} {at}" if under else blob          # what a yes to a file is about: under the usual licence wherever it lies, and under another one only in this piece
def _blob(x: str) -> str: return x if x[:1] in NO_FILE else x.partition("=")[0]          # and which file that is


def _whats(files: dict[str, str], pieces: dict[str, dict[str, Any]]) -> dict[str, str]:
    """The same for all that lies there, by its path."""
    under = {at: _under(p, files) for at, p in pieces.items()}; return {path: _what(blob, at := customs.place(path), under.get(at, "")) for path, blob in files.items()}


def _relined(data: bytes, line: str) -> bytes:
    """A README that she has brought along, with the licence in the ship's words. If it is the one that the ship had written, that may be from a time when another one held. If nothing about it stands there yet, it comes at the end."""
    if "\ufffd" in (text := data.decode("utf-8", "replace").replace("\r\n", "\n")): return data
    has = [m for m in OURS.finditer(text) if m[0].startswith("Licence: ")]; return (OURS.sub(lambda m: line if m[0].startswith("Licence: ") else m[0], text) if has else f"{text.rstrip()}\n\n{line}\n".lstrip("\n")).encode()


def _foot(page: str) -> str:
    """What stands about the licence at the end of the front page. If somebody has put it behind a remark that is still open there, nobody can read it."""
    above, _, below = unicodedata.normalize("NFC", page.replace("\r\n", "\n")).partition("\n## Licence\n"); return "" if above.rfind("<!--") > above.rfind("-->") else " ".join(below.split())


def _licence(said: str, files: dict[str, bytes], was: dict[str, Any] | None, had: Container[tuple[str, str]]) -> str:
    """What the card of a piece says about its licence: what whoever proposes it says, or what its card has said until now (`was`), or what everything in the boat has. If there is one lying in it of which nobody has said yet whether it is about all of it, the ship asks, because it cannot tell. `had`: what lay in it before, name by name."""
    plain = lambda t: re.sub(r"\b(?:the|licen[sc]e)\b|[\W_]+", "", re.sub(r"v(\d)(?![\d.])", r"\1.0", t.lower()))          # "AGPLv3 or later", "the MIT license"
    own, strange = _own(was) if was else "", _strange(files, was); new = [n for n in strange if n != own and (n, git_name(files[n])) not in had]; stays = "" if not was or new or own and own not in files else AGPL if own and _is_agpl(files[own]) else was["license"]
    if said:
        if was and not own and said == was["license"]: return said                  # the captain may have written one there by hand that the ship does not know
        name, alike = re.sub(r"(?i)^(?:see licen[sc]e in\s+)?(?:\./)?", "", said), next((l for l in LICENCES if plain(l) == plain(said)), "")
        if alike and (alike == said or name not in files): return alike             # a file in it that is called like that counts, unless she has written the very name of a licence
        if name := name if name in files else next((n for n in files if n.lower() == name.lower()), ""): return AGPL if _is_agpl(files[name]) else SEE + name
        raise NotNow(f"The ship knows no licence that is called \"{words.quoted(words.line(said, 60))}\", and there is no such file in it. It knows {', '.join(LICENCES)}. Any other one can lie in it as a file, and then the name of that file says it." + (f" If you say none, it stays under {_named(was | {'license': stays})}." if stays else ""))
    if stays: return stays
    if new := new or strange: raise NotNow(f"There is {_listed(new)} in it, and the ship cannot tell whether that is the licence of all of it. If it is, say so (license: {words.quoted(new[0])}). If it only belongs to something in there, a library for example, " + (f"say license: {words.quoted(own or was['license'])}, and it {'stays under what it is under now' if not own or (own, git_name(files[own])) in had else 'goes out under what stands in there now'}." if was and was["license"] != AGPL and (not own or own in files) else f"say license: {AGPL}, and it goes out like everything for which nothing else is stated."))
    return AGPL


def _line(p: dict[str, Any]) -> str: return f"Licence: {_licensed(p)}."          # in its README


def _licensed(p: dict[str, Any], at: str = "") -> str:
    """The same for whoever finds it out there. `at`: the folder of the piece, if this is not said in there."""
    if own := _own(p): return f"its own, see [{_marked(own)}](<{at}{quote(own)}>)"          # a file may be called anything, also something that would end the link
    return _marked(id) if (id := p["license"]) not in LICENCES else f"[{id}]({'../../LICENSE' if id == AGPL else f'https://spdx.org/licenses/{id}.html'})"


def _first(files: Iterable[str]) -> str:
    """What to open first."""
    top = sorted(n for n in files if "/" not in n and n != "card.json" and not n.startswith("cover.") and not OWN.fullmatch(n)); stem = lambda n: Path(n).stem.lower()
    return next((n for want in ("index", "main", "readme") for n in top if stem(n) == want), top[0] if len(top) == 1 else "")


def _marked(text: str) -> str:
    """As it is, whatever markdown would make of it."""
    return re.sub(r"([\\`*_\[\]<>|#])", r"\\\1", text)


def _readme(card: dict[str, Any], files: Iterable[str]) -> str:
    kind, cover = CALLED[KINDS[card["kind"]]], next((n for n in files if n.startswith("cover.")), ""); first = keepsakes.OPEN if keepsakes.OPEN in files else card["open"]
    return "\n\n".join(filter(None, (f"# {_marked(card['title'])}", f"{kind[:1].upper()}{kind[1:]} by {_marked(words.listed([m['name'] for m in card['makers']]))}, made aboard the StasisArk.", _marked(card["words"]), f"![{_marked(card['title'])}]({cover})" if cover else "", f"It begins with [{_marked(first)}](<{quote(first)}>)." + (" A double click opens it, as long as it lies beside the other files." if first == keepsakes.OPEN else "") if first else "", _line(card)))) + "\n"


def _list(pieces: dict[str, dict[str, Any]]) -> str:
    """Everything that is in the boat, for whoever comes to its door."""
    out = []
    for top, name in TITLES.items():
        if mine := sorted((p for at, p in pieces.items() if at.startswith(f"{top}/")), key=lambda p: p["title"].lower()): out.append(f"## {name}\n\n" + "\n".join(f"- [{_marked(p['title'])}](<{quote(p['folder'])}/>)" + (f", by {_marked(words.listed([m['name'] for m in p['makers']]))}" if p["makers"] else "") + (f". {_marked(p['words'])}" if p["words"] else "") + (f" (licence: {_licensed(p, quote(p['folder']) + '/')})" if p["license"] != AGPL else "") for p in mine) + "\n")
    return "\n".join(out) or "The boat is still empty.\n"


def _others(path: str, text: str, pieces: Iterable[dict[str, dict[str, Any]]]) -> str:
    """A README without what the ship says in it with its own words: they are nobody's, whoever has quoted them since. Only those go, and never anything that stands between them, or somebody could hide something there. `pieces`: the list on the front page is the ship's if it is about these. It is written anew before anything goes out, from cards that were compared already."""
    if path.endswith("/README.md"): return OURS.sub(lambda m: m[1] or m[2] or m[5] or "", text)
    if path.endswith("/card.json"): return re.sub(rf'"license"\s*:\s*"(?:{_KNOWN})"', "", text)
    if path != "README.md": return text
    mine = {l for some in ({}, *pieces) for l in _list(some).splitlines()}; text = MARKED.sub(lambda m: m[1] + m[2] if {*m[0][len(m[1]):-len(m[2])].splitlines()} <= mine else m[0], text, count=1)
    for part in map(str.strip, FRONT.split("\n\n")): text = re.sub(r"(?:The| of the senior) crew looks?" + re.escape(part.partition("}")[2]), "", text) if "{" in part else text.replace(part, "")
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
