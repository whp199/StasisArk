"""Things people found and put a number on.

Every item from outside gets one number that means the same to everybody, so "open 41" works
in Gemma's hands as well as in Claude's, and the captain can say "what's that 41?".
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import asdict, fields
from typing import Any

from . import albums, words
from .harness import Image

log = logging.getLogger("ark.finds")
KEEP = 21 * 86400                       # forgotten after three weeks unless somebody shared it

SCHEMA = """
create table if not exists items(id integer primary key, ts real, source text, key text, data text, opened integer default 0, unique(source, key));
"""


class Finds:
    def __init__(self, ark):
        self.ark = ark
        ark.store.db.executescript(SCHEMA); self.leafed: set[int] = set()      # what the captain leafed through
        ark.store.db.execute("delete from items where ts<? and id not in (select id from shares)", (time.time() - KEEP,))

    def number(self, item) -> int:
        """The item's number; the same post always gets the same one."""
        db, data = self.ark.store.db, json.dumps(asdict(item), ensure_ascii=False)
        r = db.execute("select id from items where source=? and key=?", (item.source, str(item.id or item.url))).fetchone()
        if r:
            db.execute("update items set ts=?, data=case when opened and source<>? then data else ? end where id=?", (time.time(), albums.TABLE, data, r[0]))
            return r[0]
        top = db.execute("select max(coalesce((select max(id) from items),0), coalesce((select max(id) from shares),0), coalesce((select id from used where name='items'),0))").fetchone()[0]
        return db.execute("insert into items(id,ts,source,key,data) values(?,?,?,?,?)", (top + 1, time.time(), item.source, str(item.id or item.url), data)).lastrowid

    def get(self, n: int):
        from .feeds import Item
        r = self.ark.store.row("select data from items where id=?", n)
        if not r: return None
        known = {f.name for f in fields(Item)}
        d = {k: v for k, v in json.loads(r["data"]).items() if k in known}
        d["replies"] = [tuple(x) for x in d.get("replies") or []]
        d |= {k: words.line(d.get(k), 300) for k in ("title", "by")}               # a stranger wrote them, and a line of its own would look like news of the ship
        return Item(**d)

    def for_captain(self, n: int):
        """What lies or lay on the table, and what the captain found in the feeds. A bare number says nothing, because somebody may have looked it up for herself."""
        return self.get(n) if n in self.leafed or self.ark.store.row("select 1 from shares where id=? and json_extract(data,'$.behind') is null", n) else None

    def for_her(self, seat, n: int) -> bool:
        """Numbers can be counted up. A picture of the captain's that was shown in a cabin is for those who were there."""
        r = self.ark.store.row("select who, data from shares where id=? and url=''", n); d = json.loads(r["data"] or "{}") if r else {}
        return "for" not in d or seat.id in d["for"] or seat.room == d["room"] and (not (p := self.photo(n)) or albums.may_give(self.ark, r["who"], p, {seat.id}))          # who comes in later sees a photograph of a cabin only if she who lives there laid it down

    def photo(self, n: int) -> dict[str, Any] | None:
        """The photograph that this number on the table is, if it is one."""
        r = self.ark.store.row("select key from items where id=? and source=?", n, albums.TABLE); return self.ark.store.row("select * from photos where id=?", int(r["key"][6:])) if r else None

    def forget(self, source: str, key: str) -> list[int]:
        """Off the table and out of the book, with its picture. Its number there is not given again. Returns the numbers it had."""
        db, its = self.ark.store.db, "type='share' and json_extract(data,'$.id')=?"; rows = self.ark.store.rows("select id, json_extract(data,'$.image') image from items where source=? and key=?", source, key)
        for r in rows:
            for gone in (f"delete from lines where event in (select id from events where {its})", f"delete from events where {its}", "delete from shares where id=?", "delete from items where id=?", "insert into used values('items', ?) on conflict(name) do update set id=max(id, excluded.id)"): db.execute(gone, (r["id"],))
            self.ark.floor.shown.pop(r["id"], None)
            if (r["image"] or "").startswith("/seen/") and not self.ark.store.row("select 1 from items where json_extract(data,'$.image')=?", r["image"]): (self.ark.paths.cache / "seen" / r["image"].rpartition("/")[2]).unlink(missing_ok=True)          # two photographs that are alike have one file
        return [r["id"] for r in rows]

    async def open(self, n: int):
        """With its text and replies, fetched once."""
        item = self.get(n)
        if item is None: return None
        if not self.ark.store.row("select 1 from items where id=? and opened", n):
            item = await self.ark.feeds.expand(item)
            self.ark.store.db.execute("update items set data=?, opened=1 where id=?", (json.dumps(asdict(item), ensure_ascii=False), n))
        return item

    def words(self, item, limit: int = 6000) -> str:
        """How it reads to somebody who opens it. Everything in it was written by strangers."""
        head = f"\"{item.title}\"" + (f" by {item.by}" if item.by else "") + f", from {item.source}" + (f" ({item.score})" if item.score else "")
        if item.when: head += f", {words.ago(item.when)}"
        out, size = [*([] if item.extra.get("ours") else [words.MARKED]), head, *([item.url] if item.url else [])], 0
        if item.text: out.append(item.text[:limit]); size = min(len(item.text), limit)
        if item.replies:
            out.append("People answered:")
            for who, text in item.replies:
                if size > limit * 1.3: out.append("(…and more.)"); break
                out.append(f"- {who or 'somebody'}: {text[:600]}"); size += min(len(text), 600)
        if not item.text and not item.replies and item.extra.get("note"): out.append(str(item.extra["note"]))
        return "\n".join(out)

    async def picture(self, item) -> Image | None:
        """The picture that goes with it, small. None if there is none or it takes too long."""
        if not item.image or item.extra.get("veiled"): return None
        try:
            if item.image.startswith("/seen/"): path = self.ark.paths.cache / "seen" / item.image.rpartition("/")[2]          # only the name: a stranger may have written the rest
            else: path = await asyncio.wait_for(self.ark.feeds.cached(item.image), 8)
            if not path: return None
            data = await asyncio.to_thread(path.read_bytes)
            return Image(data, mime(data)) if len(data) < 1_500_000 else None
        except Exception as e:
            log.info("no picture for %s: %s", item.url, type(e).__name__); return None

    async def share(self, who: str, room: str, n: int, comment: str = "") -> dict[str, Any]:
        """Put it on the table where people are."""
        item = self.get(n)
        if p := self.photo(n): albums.may_lie(self.ark, who, room, p["id"])
        ark, now, inside = self.ark, time.time(), room.startswith("cabin:")
        r = ark.store.row("select data from shares where id=?", n); was = json.loads(r["data"] or "{}") if r else {}
        if not (inside and r and not (was.get("room") or "").startswith("cabin:")):                 # what lies on the table stays there, also when somebody is shown it in a cabin
            there = {"for": sorted({*was.get("for", ()), who, *(s.id for s in ark.seats.values() if s.up and s.room == room)})} if inside else {}
            behind = {"behind": True} if ark.doors.behind(room) and (not r or was.get("behind")) else {}
            ark.store.db.execute("insert or replace into shares(id,ts,who,kind,title,url,image,comment,data) values(?,?,?,?,?,?,?,?,?)",
                (n, now, who, "video" if item.video else "page", item.title, item.url, item.image, comment, json.dumps({"room": room, **behind, **there})))
        ark.bus.emit("share", who, room, id=n, kind="video" if item.video else "page", title=item.title, url=item.url, image=item.image or None, by=item.by or None,
            source=item.source, veiled=item.extra.get("veiled") or None, comment=comment or None)
        return ark.store.row("select * from shares where id=?", n)

    def on_table(self, limit: int = 6, days: float = 2) -> list[dict[str, Any]]:
        return self.ark.store.rows("select * from shares where ts>? and coalesce(json_extract(data,'$.room'),'') not like 'cabin:%' order by ts desc limit ?", time.time() - days * 86400, limit)


def mime(data: bytes) -> str:
    if data[:3] == b"\xff\xd8\xff": return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP": return "image/webp"
    if data[:4] == b"GIF8": return "image/gif"
    return "image/png"
