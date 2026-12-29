"""The ship's memory: one SQLite file, small typed helpers, no ORM.

Everything runs on the event loop's thread. Writes are tiny, so that is fine and it
keeps the order of events honest.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Iterable, Iterator

from .bus import Event

BEHIND = "type in ('say','act','react','share','mood') and json_extract(data,'$.behind')"          # said, done or felt behind a shut door: it goes at the end of her day
HUSHED = "update events set data=json_replace(data,'$.why','','$.label','') where type in ('state','doing') and json_extract(data,'$.behind') and (json_extract(data,'$.why')<>'' or json_extract(data,'$.label')<>'')"          # and so do her own words for what she did in there. That she rested stays
SHUT_IN = "something you said behind a shut door"          # so the ship calls it if it finds words from there in something that wants to go out with the Life Boat (customs.py). In the evening it forgets where it had them from
UNSAID = tuple(f"update {t} set {c}=replace({c}, '{SHUT_IN}', 'something of yours') where instr({c}, '{SHUT_IN}')" for t, c in (("boat_looks", "found"), ("boat_asks", "why"), ("state", "value")))          # the last: the news that she has not read yet
LAST = "select max(coalesce((select max(id) from events),0), coalesce((select id from used where name='events'),0))"          # the highest number an event ever had. None is given twice, or a window would think it knows the second one already
SCHEMA = """
create table if not exists events(id integer primary key, ts real not null, type text not null, who text, room text, data text not null);
create table if not exists used(name text primary key, id integer not null);
create trigger if not exists events_used before delete on events begin insert into used values('events', old.id) on conflict(name) do update set id=max(id, excluded.id); end;
create index if not exists events_type on events(type, id);
create index if not exists events_who on events(who, id);
create table if not exists state(key text primary key, value text not null);
create table if not exists letters(id integer primary key, ts real, sender text, recipient text, subject text, body text, opens real, read real, reply_to integer, card integer, secret integer default 0, inside text);
create table if not exists notes(id integer primary key, ts real, who text, text text, off real);
create table if not exists shares(id integer primary key, ts real, who text, kind text, title text, url text, image text, comment text, data text);
create table if not exists projects(id integer primary key, slug text unique, title text, about text, owner text, status text, created real, updated real);
create table if not exists members(project integer, who text, primary key(project, who));
create table if not exists project_log(id integer primary key, project integer, ts real, who text, text text);
create table if not exists works(id integer primary key, ts real, who text, project integer, title text, note text, kind text, entry text, thumb text, sealed text, bytes integer, stored real, hung_for integer);          -- stored: since when it rests in the storeroom and not on the wall. hung_for: if it was put to another project since, the one it was hung for (0: none; below zero: it counts there only once it is back)
create table if not exists guestbook(id integer primary key, work integer, ts real, who text, loved text, change text, crossed text);   -- crossed: what stood there before
create table if not exists diary(id integer primary key, ts real, who text, day text, summary text, text text);
create table if not exists memories(id integer primary key, ts real, who text, about text, text text, source text, sure integer, event integer, gone real);
create table if not exists promises(id integer primary key, ts real, who text, to_whom text, text text, due text, done real);
create table if not exists ideas(id integer primary key, ts real, who text, to_whom text, text text, taken text, done real, said text);          -- taken: whoever likes it, one after the other, with commas between them. said: what they say about it, as json
create table if not exists slips(id integer primary key, ts real, who text, kind text, text text, seen real, done real);          -- who: null if she left her name off, and then ts is only the day
create table if not exists slip_words(id integer primary key autoincrement, slip integer, ts real, by_whom text, text text, done integer, told real);          -- autoincrement: a number that was taken back never comes again, and what is told is known by it
create table if not exists given(id integer primary key, ts real, updated real, slug text unique, name text, path text, kind text, branch text, about text, gone real, own text);          -- a folder of the captain's, open to somebody. own: it is none of theirs but the ship's, and everybody's
create table if not exists given_to(given integer, who text, may text, ts real, primary key(given, who));
create table if not exists pulls(id integer primary key autoincrement, ts real, updated real, pushed real, given integer, project integer, name text, who text, whom text, word text, title text, text text, branch text, tip text, state text, files integer default 0, plus integer default 0, minus integer default 0, data text, taken text, decided text, aside text, seen real);          -- aside: what lay in the branch when it was opened again, and is not in it
create table if not exists pull_words(id integer primary key, pull integer, ts real, who text, text text);
create index if not exists pull_words_pull on pull_words(pull);
create table if not exists boat_asks(pull integer, who text, what text, why text, ts real, said text, mere integer, primary key(pull, who));          -- who was asked whether something of hers may go out with the Life Boat, for which request (0: for what lies there already), and what she has said. mere: a no would be about nothing but the licence
create table if not exists boat_said(who text, what text, yes integer, ts real, primary key(who, what));          -- her word, for each file that it was about. A minus before it: that it may go away. An equals sign behind it: under which licence, in which piece
create index if not exists boat_said_what on boat_said(what, who);
create table if not exists boat_looks(blob text primary key, ts real, found text, marks text, made text, free integer);          -- whose words and files were found in it, as json, on the day it was first compared with what is aboard. marks: by which words, for each of them, in a form that nobody can read. None: it is a photograph, and the ship knows who is on it. made: with which piece it came first, and by whom that was, if nobody else was known to be its owner. free: 1 is a library, a font or an empty file. Many pieces have the same, so a no to one of them is not about that. 2 is one with only a few letters in it: by that alone nothing is known again that was taken out. 3 is the front page, where what the ship says is left out: if the same text comes as another file it is compared once more
create table if not exists made(id integer primary key, ts real, who text, kind text, name text, about text, art text);
create table if not exists chest(made integer, who text, ts real, giver text, primary key(made, who));
create table if not exists wants(id integer primary key, ts real, who text, text text, next text, touched real, done real, how text);
create table if not exists cards(id integer primary key, ts real, who text, text text);
create table if not exists days(id integer primary key, ts real, who text, name text, month integer, day integer, whom text, about text, gone real);
create table if not exists feast(id integer primary key, ts real, year integer, what text, who text, whom text, made integer, data text, opens real, done real, by_whom text);
create index if not exists feast_what on feast(what, year);
create table if not exists candles(id integer primary key, ts real, who text, text text);
create table if not exists tunes(id integer primary key, ts real, who text, name text, notes text, gone real);
create table if not exists photos(id integer primary key, ts real, by_whom text, room text, caption text, who text, file text, gone real);
create table if not exists albums(id integer primary key, ts real, who text, title text default '', about text default '', open text default 'all', together integer default 0, pages text default '[]', touched real, gone real);          -- open: "all", or for whom beside its maker
create table if not exists sessions(id integer primary key, who text, session text, started real, ended real, turns integer default 0, tokens integer default 0);
create table if not exists usage(day text, who text, kind text, turns integer default 0, tokens_in integer default 0, tokens_out integer default 0, usd real default 0, primary key(day, who, kind));
create virtual table if not exists lines using fts5(text, who unindexed, room unindexed, event unindexed, tokenize='porter unicode61');
create virtual table if not exists memory_index using fts5(text, who unindexed, ref unindexed, tokenize='porter unicode61');
"""

SPOKEN = {"say", "act", "note", "share", "work", "guest", "project"}


def day(ts: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def match(query: str) -> str:
    """Turn anything a person might type into a harmless full-text query."""
    words = re.findall(r"\w+", query.lower())[:12]
    return " OR ".join(f'"{w}"' for w in words)


class Store:
    def __init__(self, path: Path | str):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma journal_mode=wal")
        self.db.execute("pragma synchronous=normal"); self.db.execute("pragma secure_delete=on")          # what is thrown away is overwritten, and not only crossed out
        self.db.executescript(SCHEMA)
        self.db.execute("insert into lines(lines, rank) values('secure-delete', 1)")
        self._grow()

    def _grow(self) -> None:
        """A ship that was launched before some column existed gets it now."""
        plan = sqlite3.connect(":memory:"); plan.executescript(SCHEMA)
        for (table,) in plan.execute("select name from sqlite_master where type='table' and sql not like 'create virtual%'").fetchall():
            have = {c[1] for c in self.db.execute(f"pragma table_info({table})")}
            for _, name, kind, _, default, _ in plan.execute(f"pragma table_info({table})").fetchall():
                if name not in have: self.db.execute(f"alter table {table} add column {name} {kind}" + (f" default {default}" if default is not None else ""))
        plan.close()

    def close(self) -> None: self.db.close()

    def rows(self, sql: str, *args) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute(sql, args)]

    def row(self, sql: str, *args) -> dict[str, Any] | None:
        r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    def insert(self, table: str, **values) -> int:
        cols = ",".join(values)
        return self.db.execute(f"insert into {table}({cols}) values({','.join('?' * len(values))})", tuple(values.values())).lastrowid

    def update(self, table: str, id: int, **values) -> None:
        self.db.execute(f"update {table} set {','.join(f'{k}=?' for k in values)} where id=?", (*values.values(), id))

    # ---- small state --------------------------------------------------------
    def get(self, key: str, default: Any = None) -> Any:
        r = self.db.execute("select value from state where key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else default

    def set(self, key: str, value: Any) -> None:
        self.db.execute("insert into state values(?,?) on conflict(key) do update set value=excluded.value", (key, json.dumps(value)))

    # ---- events -------------------------------------------------------------
    def add_event(self, ev: Event) -> int:
        id = self.db.execute(f"insert into events(id,ts,type,who,room,data) values(({LAST})+1,?,?,?,?,?)", (ev.ts, ev.type, ev.who, ev.room, json.dumps(ev.data, ensure_ascii=False))).lastrowid
        if ev.type in SPOKEN:
            text = " ".join(str(ev.data[k]) for k in ("title", "text", "comment", "note", "loved", "change") if ev.data.get(k))
            if text:
                self.db.execute("insert into lines values(?,?,?,?)", (text, ev.who, ev.room, id))
        return id

    @staticmethod
    def _event(r) -> Event:
        return Event(r["type"], r["who"], r["room"], json.loads(r["data"]), r["ts"], r["id"])

    def events(self, after: int = 0, limit: int = 500, types: Iterable[str] | None = None, who: str | None = None, room: str | None = None, since: float | None = None, until: float | None = None) -> list[Event]:
        sql, args = "select * from events where id>?", [after]
        if types: types = list(types); sql += f" and type in ({','.join('?' * len(types))})"; args += types
        if who: sql += " and who=?"; args.append(who)
        if room: sql += " and room=?"; args.append(room)
        if since: sql += " and ts>=?"; args.append(since)
        if until: sql += " and ts<?"; args.append(until)
        return [self._event(r) for r in self.db.execute(sql + " order by id limit ?", (*args, limit))]

    def backwards(self, types: Iterable[str], who: str | None = None, since: float | None = None, before: int | None = None, words: Iterable[str] = (), beyond: Iterable[str] = ()) -> Iterator[Event]:
        """From the newest to the oldest, one at a time, for somebody who is looking for something and stops when they have it. `words`: only what has all of these in it somewhere, a rough sieve. `beyond`: kinds that go through it unasked."""
        types, beyond = list(types), list(beyond); sql, args = f"select * from events where type in ({','.join('?' * len(types))})", types
        if who: sql += " and who=?"; args.append(who)
        if since: sql += " and ts>=?"; args.append(since)
        if before: sql += " and id<?"; args.append(before)
        for w in words: sql += f" and (type in ({','.join('?' * len(beyond))}) or instr(lower(data),?))"; args += [*beyond, w]
        return (self._event(r) for r in self.db.execute(sql + " order by id desc", args))

    def last_events(self, n: int, types: Iterable[str] | None = None, room: str | None = None, before: int | None = None) -> list[Event]:
        """The newest `n`, oldest first."""
        sql, args = "select * from events where 1", []
        if types: types = list(types); sql += f" and type in ({','.join('?' * len(types))})"; args += types
        if room: sql += " and room=?"; args.append(room)
        if before: sql += " and id<?"; args.append(before)
        return [self._event(r) for r in reversed(self.db.execute(sql + " order by id desc limit ?", (*args, n)).fetchall())]

    def event(self, id: int) -> Event | None:
        r = self.db.execute("select * from events where id=?", (id,)).fetchone()
        return self._event(r) if r else None

    def unsay(self, room: str) -> None:
        """What was said and done in there while the door was shut is forgotten, as if it had never been written down."""
        gone = [r[0] for r in self.db.execute(f"select id from events where room=? and {BEHIND}", (room,))]
        for at in range(0, len(gone), 500):
            some = gone[at:at + 500]; these = ",".join("?" * len(some))
            self.db.execute(f"delete from lines where event in ({these})", some); self.db.execute(f"delete from events where id in ({these})", some)
        self.db.execute("update shares set comment='' where json_extract(data,'$.room')=? and json_extract(data,'$.behind')", (room,)); self.db.execute(f"{HUSHED} and room=?", (room,)); [self.db.execute(q) for q in UNSAID]
        self.db.execute("pragma wal_checkpoint(truncate)")          # also when nothing was said: in the -wal every slip without a name lies beside the turn in which it was written

    def last_id(self) -> int: return self.db.execute(LAST).fetchone()[0]

    def search_lines(self, query: str, limit: int = 12) -> list[Event]:
        q = match(query)
        if not q: return []
        return [e for r in self.db.execute("select event from lines where lines match ? order by rank limit ?", (q, limit)) if (e := self.event(r[0]))]

    # ---- counting what a mind costs -----------------------------------------
    def spend(self, who: str, kind: str, turns=0, tokens_in=0, tokens_out=0, usd=0.0) -> None:
        self.db.execute("""insert into usage values(?,?,?,?,?,?,?) on conflict(day,who,kind) do update set turns=turns+excluded.turns,
            tokens_in=tokens_in+excluded.tokens_in, tokens_out=tokens_out+excluded.tokens_out, usd=usd+excluded.usd""", (day(), who, kind, turns, tokens_in, tokens_out, usd))

    def spent(self, who: str | None = None, kind: str | None = None, on: str | None = None) -> dict[str, float]:
        sql, args = "select coalesce(sum(turns),0) turns, coalesce(sum(tokens_in),0) tokens_in, coalesce(sum(tokens_out),0) tokens_out, coalesce(sum(usd),0) usd from usage where day=?", [on or day()]
        if who: sql += " and who=?"; args.append(who)
        if kind: sql += " and kind=?"; args.append(kind)
        return dict(self.db.execute(sql, args).fetchone())

    # ---- memories -----------------------------------------------------------
    def remember(self, who: str, text: str, about: str = "", source: str = "seen", sure: bool = True, event: int | None = None) -> int:
        id = self.insert("memories", ts=time.time(), who=who, about=about, text=text, source=source, sure=int(sure), event=event)
        self.db.execute("insert into memory_index values(?,?,?)", (f"{about} {text}", who, f"m{id}"))
        return id

    def write_diary(self, who: str, summary: str, text: str) -> int:
        id = self.insert("diary", ts=time.time(), who=who, day=day(), summary=summary, text=text)
        self.db.execute("insert into memory_index values(?,?,?)", (f"{summary} {text}", who, f"d{id}"))
        return id

    def recall(self, who: str, query: str, limit: int = 8) -> list[dict[str, Any]]:
        q = match(query)
        if not q: return []
        out = []
        for r in self.db.execute("select ref from memory_index where memory_index match ? and who=? order by rank limit ?", (q, who, limit)):
            kind, id = r[0][0], int(r[0][1:])
            row = self.row(f"select * from {'memories' if kind == 'm' else 'diary'} where id=?", id)
            if row and not row.get("gone"): out.append({"kind": "memory" if kind == "m" else "diary", **row})
        return out
