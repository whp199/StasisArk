"""The gallery. A thing that hangs here is finished: a copy of its own, looked at once to see that it opens.

    works/<id>/            the files, read-only
    works/<id>.<n>/        what hung there before, or was taken down: the back room, where nobody comes
    cache/works/<id>.*     a picture, the same small, the words on it, an easel for the captain; made again when they are gone
"""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import time
from html import escape
from pathlib import Path
from urllib.parse import quote

from . import snap, words
from .egress import Aboard
from .harness.base import Image
from .tools import Oops, Result
from .tools.social import when

NAME = "gallery.ark"                    # what the girls type to open a work on their own computers
MOST = 64 << 20                         # bytes
FILES = 1000
LONG = 6000                             # letters of a text that a visitor gets to read
WRAPPED = "a wrapped present"
FAMILY = {"image": "picture", "audio": "sound", "video": "film"}
PROSE = {"", ".txt", ".md", ".markdown", ".rst", ".org", ".csv", ".json", ".log"}
CALLED = {"page": "a page", "picture": "a picture", "sound": "a sound", "film": "a film", "text": "a text", "program": "a small program"}
HANDS = {"page": "This is one moment of it. `browse` {at} opens it on your own computer, where you can click and type in it like the captain does.", "program": "If you want to run it: `curl -LO http://{at}/{file}` on your own computer.",
         "sound": "If you want to know more of it: `curl -LO http://{at}/{file}` on your own computer, and `look_at` it there.", "film": "If you want to see more of it: `curl -LO http://{at}/{file}` on your own computer, and `look_at` it there."}
UNREADABLE = {"picture": "A browser cannot open that picture. PNG, JPEG, WebP, GIF, AVIF and SVG hang well.", "sound": "A browser cannot play that sound. MP3, OGG, Opus, FLAC and WAV hang well.", "film": "A browser cannot play that film. MP4 (H.264) and WebM hang well."}

# Whatever is not a page is put on an easel, to be photographed and for the captain to look at.
EASEL = """<!doctype html><meta charset="utf-8"><title></title><style>
html { height: 100%; display: grid; place-items: center } body { margin: 0; background: #fbf7ec; color: #2c2a33 }
img, video, canvas { display: block; max-width: 100vw; max-height: 100vh; object-fit: contain } img { width: 100vw; height: 100vh } audio { display: block; width: 88%; margin: 0 auto }
pre { box-sizing: border-box; width: 960px; min-height: 600px; margin: 0; padding: 44px 60px; white-space: pre-wrap; overflow-wrap: anywhere } .text { font: 24px/1.55 Georgia, 'Noto Serif', serif } .program { font: 18px/1.5 'JetBrains Mono', 'DejaVu Sans Mono', monospace }
</style><body>"""
LASTS = "const lasts = (what, s) => document.title = isFinite(s) ? `${what}, ${s >= 90 ? `${Math.floor(s / 60)} minutes ${Math.round(s % 60)} seconds` : `${s < 10 ? +s.toFixed(1) : Math.round(s)} seconds`} long.` : `${what}.`;"
ON_EASEL = {
    "picture": """<img src="{src}"><script>const i = document.images[0], place = () => {
      const w = i.naturalWidth, h = i.naturalHeight, fit = Math.min(innerWidth / w, innerHeight / h); if (!w || !innerWidth) return;      // a frame may begin without a size
      i.style.width = w * (fit < 1 || /svg$/i.test(i.src) ? fit : Math.max(1, Math.floor(fit / 2))) + 'px'; i.style.height = 'auto'; i.style.imageRendering = fit > 4 ? 'pixelated' : ''; };
      onresize = i.onload = place; place(); i.decode().then(place).finally(() => ready = true)</script>""",
    "sound": """<canvas width="960" height="360"></canvas><script>""" + LASTS + """(async () => {
      const b = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(await (await fetch('{src}')).arrayBuffer()), d = b.getChannelData(0), g = document.querySelector('canvas').getContext('2d'), n = 120, step = d.length / n;
      const tops = Array.from({length: n}, (_, i) => { let m = 0; for (let k = Math.floor(i * step); k < (i + 1) * step; k++) m = Math.max(m, Math.abs(d[k])); return m; }), most = Math.max(...tops, 1e-4);
      g.fillStyle = '#3f8f8a'; tops.forEach((m, i) => { const h = Math.max(6, m / most * 270); g.beginPath(); g.roundRect(30 + i * 7.5, 180 - h / 2, 5, h, 2.5); g.fill(); });
      lasts('A sound', b.duration); })().finally(() => ready = true)</script>""",
    "film": """<video muted preload="auto" src="{src}"></video><script>""" + LASTS + """const v = document.querySelector('video');
      v.onloadedmetadata = () => { lasts('A film', v.duration); v.currentTime = isFinite(v.duration) ? Math.min(v.duration * .3, 20) : 0; };
      v.onseeked = () => requestAnimationFrame(() => ready = true); v.onerror = () => { ready = true; throw 'no film'; };</script>""",
}
IN_FRAME = {"picture": ON_EASEL["picture"], "sound": ON_EASEL["sound"] + """<audio controls src="{src}"></audio>""", "film": """<video controls preload="auto" src="{src}"></video>"""}


def _kind(path: Path) -> str | None:
    family = snap.type_of(path).split("/")[0]
    return FAMILY.get(family) or (("text" if path.suffix.lower() in PROSE else "program") if snap.is_text(path) else None)


def _what(files: dict[str, Path]) -> tuple[str, str]:
    """What kind of thing this is, and which file to open first."""
    top = [n for n in files if "/" not in n]
    pages = [n for n in top if n.lower().endswith((".html", ".htm"))]
    first = next((n for n in pages if n.lower().startswith("index.")), pages[0] if len(pages) == 1 else None)
    if first: return "page", first
    if pages: raise Oops(f"There are several pages in there: {words.listed(sorted(pages)[:5])}. Call the one that opens first index.html.")
    first = next(iter(files)) if len(files) == 1 else next((n for stem in ("main", "app", "readme") for n in top if Path(n).stem.lower() == stem), None)
    kind = _kind(files[first]) if first else None
    if not kind: raise Oops("The gallery takes a page (a folder with an index.html), one picture, one sound, one film, one text, or a small program that begins in a file called main. This is none of those. A whole project can go to somebody in a letter instead (write_letter, enclose).")
    return kind, first


class Works:
    def __init__(self, ark):
        self.ark, self.cache, self._inside = ark, ark.paths.cache / "works", Aboard(lambda: snap.shelf(self._open, NAME, self._front))
        self.cache.mkdir(parents=True, exist_ok=True)
        for left in ark.paths.works.glob(".new-*"): shutil.rmtree(left, ignore_errors=True)       # the ship went off in the middle

    # ---- hanging ------------------------------------------------------------------
    async def hang(self, seat, path: str, title: str, note: str = "", project: int | None = None, sealed: str | None = None, instead_of: int | None = None) -> dict:
        """A copy out of her computer, photographed and put on the wall. `instead_of` an older one of hers it takes over the number and the guestbook. Raises Oops with what to put right if it does not open."""
        st, at = self.ark.store, self.ark.paths.works
        title, note = " ".join(title.split())[:80], (note or "").strip()[:600]
        if not title: raise Oops("It needs a name first.")
        was = self._hers(instead_of, seat.id) if instead_of is not None else None
        if not was and (same := next((w for w in st.rows("select id, title from works where who=? order by id desc", seat.id) if w["title"].lower() == title.lower()), None)):
            raise Oops(f"Number {same['id']}, \"{same['title']}\", is yours too. With instead_of: {same['id']} this one takes its place, and the guestbook stays. If both are to hang, give this one a name of its own.")
        if was and project is None: project = was["project"]
        if project is not None: self._part_of(project, seat.id)
        sealed = self._until(sealed, project)
        if was:
            if sealed and not self._wrapped(was): raise Oops(f"Everybody has seen number {was['id']} already, so it cannot be wrapped up again. Hang this one beside it, under a name of its own.")
            sealed, note = sealed or was["sealed"], note or was["note"] or ""
        with tempfile.TemporaryDirectory(prefix=".new-", dir=at) as d:
            room = Path(d) / "room"
            try: await self.ark.computers[seat.id].take_out(path, room, limit=MOST, whole=False)
            except FileNotFoundError: raise Oops(f"There is nothing at {path}.") from None
            except OSError as e: raise Oops(f"{path} cannot be carried out: {e.strerror}." if e.strerror else str(e)) from None
            files = snap.files_in(room)
            if not any(f.stat().st_size for f in files.values()): raise Oops(f"There is nothing in {path} yet.")
            if len(files) > FILES: raise Oops(f"There are {len(files)} files in there. Hang only what the thing needs, at most {FILES}.")
            kind, entry = _what(files)
            shot = await self._photograph(kind, entry, room, Path(d))
            _must_open(kind, shot, len(files))
            for f in files.values(): f.chmod(0o444)
            id = was["id"] if was else 1 + max([st.row("select coalesce(max(id), 0) n from works")["n"], *(int(n) for p in at.iterdir() if (n := p.name.split(".")[0]).isdigit())])       # a number is used once
            if was: self._hers(id, seat.id); self._put_by(id)                       # it may have been taken down while the picture was made
            room.rename(at / str(id))
        self._keep(id, kind, shot)
        row = dict(ts=time.time(), who=seat.id, project=project, title=title, note=note or None, kind=kind, entry=entry, thumb=f"works/{id}-small.jpg" if shot else None, sealed=sealed, bytes=sum(f.stat().st_size for f in snap.files_in(at / str(id)).values()))
        if was: st.update("works", id, **row)
        else: st.insert("works", id=id, **row)
        shut = self._wrapped({"id": id, "sealed": sealed})
        self.ark.bus.emit("work", seat.id, "gallery", id=id, title=WRAPPED if shut else title, kind="wrapped" if shut else kind, again=True if was else None)
        self.unwrap()
        return {**self._view(self._row(id), seat.id), "remarks": shot.notes if shot else []}

    def take_down(self, id: int, who: str) -> dict:
        """What she has shown is hers to take back."""
        w = self._hers(id, who); title = WRAPPED if self._wrapped(w) else w["title"]
        self._put_by(id); self.ark.store.db.execute("delete from works where id=?", (id,))
        self.ark.bus.emit("work", who, "gallery", id=id, title=title, kind=w["kind"], action="down")
        return w

    def _hers(self, id: int, who: str) -> dict:
        if not (w := self._row(id)): raise Oops(f"Nothing in the gallery has the number {id}.")
        if w["who"] != who: raise Oops(f"Number {id} is {words.whose(self.ark.name_of(w['who']))}, so that is not for you to do.")
        return w

    def _put_by(self, id: int) -> None:
        """What hung there goes to the back room. And whoever has seen it has not seen what comes in its place."""
        at, old = self.ark.paths.works, self.ark.paths.works / str(id)
        if old.exists(): old.rename(at / f"{id}.{1 + sum(1 for _ in at.glob(f'{id}.*'))}")
        for f in (*self.cache.glob(f"{id}.*"), self.cache / f"{id}-small.jpg"): f.unlink(missing_ok=True)
        for who in (*self.ark.seats, "captain"):
            if id in (seen := self.ark.store.get(f"visited:{who}", [])): self.ark.store.set(f"visited:{who}", [n for n in seen if n != id])

    def _part_of(self, project: int, who: str) -> None:
        p = self.ark.store.row("select title from projects where id=?", project)
        if not p: raise Oops(f"There is no project {project}. `projects` shows the board.")
        if who not in self._members(project): raise Oops(f"You are not part of \"{p['title']}\" yet. Join it first, or hang this without its number.")

    def _members(self, project: int) -> set[str]: return {r["who"] for r in self.ark.store.rows("select who from members where project=?", project)}

    def _until(self, said: str | None, project: int | None) -> str | None:
        """When it opens, as it is kept: a time, or "together"."""
        if not (said or "").strip(): return None
        if said.strip().lower() == "together":
            if project is None or len(self._members(project)) < 2: raise Oops("Together with whom? Give the number of a project that somebody else is in too.")
            return "together"
        at, now = when(said), time.time()
        if not at: raise Oops("Until when? Write a date like 2027-01-01 or 2026-12-24T18:00, or \"together\".")
        if at <= now: raise Oops("That moment has already passed. Give a later one, or hang it unwrapped.")
        if at > now + 366 * 86400: raise Oops("That is more than a year of looking at wrapping paper. Give an earlier date.")
        return time.strftime("%Y-%m-%dT%H:%M", time.localtime(at))

    async def _photograph(self, kind: str, entry: str, room: Path, near: Path) -> snap.Snap | None:
        try:
            if kind == "page": return await snap.snap(room, entry)
            easel = near / "easel"; easel.mkdir()
            thing = f"thing{Path(entry).suffix.lower()}"
            if kind in ON_EASEL: os.link(room / entry, easel / thing); body = ON_EASEL[kind].replace("{src}", thing)
            else: body = f'<pre class="{kind}">{escape(_read(room / entry, 5000))}</pre><script>ready = true</script>'
            (easel / "easel.html").write_text(EASEL + body)
            return await snap.snap(easel, "easel.html", ready="window.ready", wait=.1, fit=True)
        except snap.SnapError as e:
            if kind != "page": return None      # it hangs without a picture
            raise Oops(f"Nobody can check just now whether the page opens, so it is not hung. {e} Tell the captain.") from None

    def _keep(self, id: int, kind: str, shot: snap.Snap | None) -> None:
        if not shot: return
        (self.cache / f"{id}.jpg").write_bytes(shot.image)
        (self.cache / f"{id}-small.jpg").write_bytes(shot.small)
        (self.cache / f"{id}.txt").write_text(shot.text if kind == "page" else shot.title)

    # ---- wrapping -----------------------------------------------------------------
    def _wrapped(self, w: dict) -> bool: return bool(w["sealed"]) and not self.ark.store.get(f"opened:{w['id']}")

    def _due(self, w: dict) -> bool:
        if w["sealed"] != "together": return when(w["sealed"]) <= time.time()
        return self._members(w["project"]) <= {r["who"] for r in self.ark.store.rows("select distinct who from works where project=?", w["project"])}

    def unwrap(self) -> None:
        """Open every present whose moment has come. Cheap; the clock may call it as often as it likes."""
        for w in self.ark.store.rows("select * from works where sealed is not null"):
            if self._wrapped(w) and self._due(w):
                self.ark.store.set(f"opened:{w['id']}", time.time())
                self.ark.bus.emit("work", w["who"], "gallery", id=w["id"], title=w["title"], kind=w["kind"], action="opened")

    # ---- looking --------------------------------------------------------------------
    def _row(self, id: int) -> dict | None:
        return self.ark.store.row("select w.*, (select count(*) from guestbook where work=w.id) signed from works w where id=?", id)

    def _view(self, w: dict, viewer: str | None = None) -> dict:
        """What everybody may know. Of a wrapped thing that is the wrapping, except for its maker."""
        shut = self._wrapped(w)
        out = {**w, "path": f"/{w['id']}/", "wrapped": shut, "sealed": w["sealed"] if shut else None, "opens": (w["sealed"] if w["sealed"] == "together" else when(w["sealed"])) if shut else None}
        return out if not shut or viewer == w["who"] else {**out, "title": WRAPPED, "note": None, "kind": "wrapped", "entry": None, "path": None, "thumb": None, "bytes": 0}

    def list(self, limit: int = 60, who: str | None = None, before: int = 1 << 60) -> list[dict]:
        self.unwrap()
        return [self._view(w) for w in self.ark.store.rows("select w.*, (select count(*) from guestbook where work=w.id) signed from works w where (? is null or who=?) and id<? order by id desc limit ?", who, who, before, limit)]

    def get(self, id: int) -> dict | None:
        """One of them, with the names of its files and, for a text or a program, what it says."""
        self.unwrap()
        if not (w := self._row(id)): return None
        v = self._view(w)
        if v["wrapped"]: return v
        room = self.ark.paths.works / str(id)
        return {**v, "files": sorted(snap.files_in(room)), "text": _read(room / w["entry"], 40_000) if w["kind"] in ("text", "program") else None}

    def thumb(self, id: int) -> Path | None:
        w = self.get(id)
        f = self.ark.paths.cache / w["thumb"] if w and w["thumb"] else None
        return f if f and f.is_file() else None

    def visit(self, id: int, who: str) -> None:
        """Remember that somebody really stood in front of it."""
        seen = self.ark.store.get(f"visited:{who}", [])
        if id not in seen: self.ark.store.set(f"visited:{who}", (seen + [id])[-500:])

    async def look(self, id: int, visitor: str) -> Result:
        self.unwrap()
        st, name = self.ark.store, self.ark.name_of
        if not (w := self._row(id)): raise Oops(f"Nothing in the gallery has the number {id}.")
        mine, shut = w["who"] == visitor, self._wrapped(w)
        until = "when everybody in the project has hung theirs" if w["sealed"] == "together" else f"on {words.when(when(w['sealed']))}" if shut else ""
        if shut and not mine: return Result(f"Number {id} is a present from {name(w['who'])}, still wrapped. It opens {until}. Shaking it tells you nothing.")
        if not mine: self.visit(id, visitor)
        picture, about = await self._seen(w)
        out = [f"\"{w['title']}\", {CALLED[w['kind']]} by {'you' if mine else name(w['who'])}, hung {words.ago(w['ts'])}." + (f" The others see only the paper. It opens {until}." if shut else "")]
        if w["note"]: out.append(f"The card says: \"{words.quoted(w['note'])}\"")
        out.append(about)
        pages = st.rows("select * from guestbook where work=? order by id", id)
        if pages: out.append("In the guestbook:\n" + "\n".join(f"- {name(g['who'])}, {words.ago(g['ts'])}{', of the one that hung here before' if g['ts'] < w['ts'] else ''}, loved: \"{words.quoted(g['loved'])}\"" + (f" One thing to change: \"{words.quoted(g['change'])}\"" if g["change"] else "") + (f" (Crossed out before it: \"{words.quoted(g['crossed'])}\")" if g["crossed"] else "") for g in pages))
        elif not shut: out.append("The guestbook is still empty.")
        if not mine and w["kind"] in HANDS: out.append(HANDS[w["kind"]].format(at=f"{NAME}/{id}", file=quote(w["entry"])))
        if not mine and visitor not in {g["who"] for g in pages if g["ts"] >= w["ts"]}: out.append(f"If you like, write in it (sign_guestbook {id}): what you loved, and one thing you would change.")
        return Result("\n\n".join(out), [Image(picture, "image/jpeg")] if picture else [])

    async def _seen(self, w: dict) -> tuple[bytes | None, str]:
        """The picture a visitor gets, and what there is to know without eyes."""
        room, base = self.ark.paths.works / str(w["id"]), self.cache / str(w["id"])
        if w["kind"] in ("text", "program"):
            text, others = _read(room / w["entry"], LONG + 1), [n for n in sorted(snap.files_in(room)) if n != w["entry"]]
            more = f"\n(It goes on. These are the first {LONG} letters.)" if len(text) > LONG else ""
            return None, f"{w['entry']}:\n{text[:LONG]}{more}" + (f"\n(With it: {words.listed(others[:12])}.)" if others else "")
        if not base.with_suffix(".jpg").is_file():
            with tempfile.TemporaryDirectory(prefix=".new-", dir=self.ark.paths.works) as d:
                try: self._keep(w["id"], w["kind"], await self._photograph(w["kind"], w["entry"], room, Path(d)))
                except Oops: pass               # the thing itself is still there for the captain
        picture = base.with_suffix(".jpg").read_bytes() if base.with_suffix(".jpg").is_file() else None
        said = base.with_suffix(".txt").read_text().strip() if picture else ""
        match w["kind"]:
            case "page": about = f"The words on it:\n{said[:LONG]}" if said else "There are no words on it."
            case "sound": about = f"{said} You cannot hear it from here; the picture shows how loud it is from beginning to end."
            case "film": about = f"{said} The picture is one moment of it."
            case _: about = "You stand in front of it for a while."
        return picture, about if picture else about + " (There is no picture of it to show you just now.)"

    # ---- the guestbook ----------------------------------------------------------------
    def sign(self, id: int, who: str, loved: str, change: str | None = None) -> bool:
        """One page each: what you loved, and one thing you would change. Whoever signs again crosses the first one out; True then. A newer version of the work gets a new page."""
        self.unwrap()
        st, loved, change = self.ark.store, (loved or "").strip()[:1000], (change or "").strip()[:1000] or None
        if not (w := self._row(id)): raise Oops(f"Nothing in the gallery has the number {id}.")
        if w["who"] == who: raise Oops("That one is yours. The guestbook is for the others.")
        if self._wrapped(w): raise Oops("It is still wrapped. The guestbook opens with it.")
        if id not in st.get(f"visited:{who}", []): raise Oops("Go and look at it first." + ("" if who == "captain" else f" (visit_work {id})"))
        if not loved: raise Oops("Say what you loved, and be particular: one line, one moment, one colour.")
        old = st.row("select * from guestbook where work=? and who=? and ts>=? order by id desc", id, who, w["ts"])
        if old and (old["loved"], old["change"]) == (loved, change): raise Oops("That is what you wrote there already.")
        if old: st.update("guestbook", old["id"], ts=time.time(), loved=loved, change=change, crossed=" ".join(x for x in (old["crossed"], old["loved"], old["change"]) if x)[-1500:])
        else: st.insert("guestbook", work=id, ts=time.time(), who=who, loved=loved, change=change)
        self.ark.bus.emit("guest", who, "gallery", work=id, title=w["title"], loved=loved, change=change, **({"again": True} if old else {}))
        return bool(old)

    # ---- for a browser: the captain's, or one of theirs ----------------------------------
    def app(self): return snap.shelf(self._open)

    def line(self):
        """These walls as http://gallery.ark, for the computers in the cabins."""
        return self._inside.line()

    async def close(self) -> None: await self._inside.close()

    def _front(self, who: str) -> str:
        one = lambda w: f'<li value="{w["id"]}"><a href="/{w["id"]}/">{escape(w["title"])}</a>, {CALLED[w["kind"]]} by {escape(self.ark.name_of(w["who"]))}' + (f"<br>{escape(w['note'])}" if w["note"] else "")
        return '<!doctype html><meta charset="utf-8"><title>The gallery</title><h1>The gallery</h1><ol>' + "".join(one(w) for w in self.list(200) if not w["wrapped"]) + "</ol>"

    def _open(self, id: int, who: str) -> tuple[str, dict[str, Path]] | None:
        self.unwrap()
        w = self._row(id)
        if not w or self._wrapped(w): return None
        if w["who"] != who: self.visit(id, who)
        files = snap.files_in(self.ark.paths.works / str(id))
        if w["kind"] not in IN_FRAME: return w["entry"], files
        easel = self.cache / f"{id}.html"       # a browser would leave a bare picture in the corner
        if not easel.is_file(): easel.write_text(EASEL + IN_FRAME[w["kind"]].replace("{src}", quote(w["entry"])))
        return "easel.html", {**files, "easel.html": easel}


def _read(path: Path, most: int) -> str:
    with open(path, encoding="utf-8", errors="replace") as f: return f.read(most)


def _must_open(kind: str, shot: snap.Snap | None, files: int) -> None:
    if not shot: return
    if kind != "page":
        if shot.errors and kind in UNREADABLE: raise Oops(UNREADABLE[kind])
        return
    wrong = shot.errors or (["It stays empty: one colour from edge to edge, even after four seconds. If it waits for a click or a key, let the first screen say so."] if shot.blank else [])
    if not wrong: return
    whole = " There is a single file in it. If others belong to it, hang the folder they are in." if files == 1 and any("no such file" in w for w in wrong) else ""
    raise Oops("It is not hung yet. This is what a visitor would run into:\n" + "\n".join(f"- {w}" for w in wrong) + f"\nIn the gallery a work has only its own folder.{whole} Put it right and hang it again.")
