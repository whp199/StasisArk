"""A real ship with pretend minds and nothing outside it, for testing life aboard."""

from __future__ import annotations

import collections
import contextlib
import random
from contextlib import asynccontextmanager
from types import SimpleNamespace

from stasisark import harness
from stasisark.ark import Ark
from stasisark.harness.fake import Fake
from stasisark.paths import Paths


class Disk:
    """Her computer, as far as these tests care."""
    running = False
    def __init__(self, *a): self.files, self.ran = {}, []
    async def up(self): self.running = True
    async def down(self): self.running = False
    def jobs(self): return []
    async def run(self, command, *, timeout=60, on_output=None, guest=False):
        self.ran.append(command)
        if on_output: on_output("hello\n")
        return SimpleNamespace(code=0, out="hello\n", seconds=.1, timed_out=False, cwd="~")
    async def read(self, path, limit=0):
        if path not in self.files: raise FileNotFoundError(path)
        return self.files[path]
    async def write(self, path, data, *, append=False): self.files[path] = (self.files.get(path, b"") if append else b"") + data


class Reactor:
    class Busy(Exception): pass
    status = {"holder": None}
    def __init__(self): self.ok = True
    def can_wake(self, seat): return (True, "") if self.ok else (False, "The reactor is cold.")
    @asynccontextmanager
    async def shift(self, seat, mind): yield
    async def give_back(self): pass


def item(**k):
    base = dict(source="hn", id="1", title="A thing", url="https://example.org/1", by="", text="", image="", video="", when=None, score="", replies=[], extra={})
    return SimpleNamespace(**{**base, **k})


def parts():
    async def nothing(*a, **k): return None
    async def same(item): return item
    return {"egress": SimpleNamespace(), "endpoints": SimpleNamespace(), "reactor": Reactor(), "feeds": SimpleNamespace(sources=lambda: [], expand=same), "cinema": SimpleNamespace(now=None, later=[], bill=lambda me=None: "", close=nothing),
            "works": SimpleNamespace(list=lambda *a, **k: [], frames=lambda who: [], hung=collections.Counter, order=lambda: {"n": 0, "broom": None, "asked": None}, app=lambda: None), "radio": SimpleNamespace(now=None, stations={}, tune=nothing), "computer": lambda ark, seat: Disk(), "look_glass": None}


@contextlib.asynccontextmanager
async def ship(tmp_path, monkeypatch, scripts=None, only=("claude", "gemma", "astra"), aboard=True, **settings):
    """`scripts`: seat id → function(text) → steps, as in harness/fake.py."""
    ark = Ark(Paths(tmp_path / "data", tmp_path / "config"), parts=parts())
    ark.config.values.update({"pace": "easy", **settings}); ark.quiet = False
    for id in list(ark.seats):
        if id not in only: del ark.seats[id]
        else: ark.seats[id].file.mind.endpoint = None; ark.seats[id].file.mind.harness = "fake"
    ark.floor.rng, ark.clock.rng = random.Random(1), random.Random(1)
    minds = {}
    def make(a, seat, mind): minds[seat.id] = m = Fake(a, seat, mind, (scripts or {}).get(seat.id)); return m
    monkeypatch.setattr(harness, "make", make)
    monkeypatch.setattr("stasisark.seat.harness.make", make)
    ark.minds = minds
    await ark.start()
    if aboard: ark.window(True)
    try: yield ark
    finally: await ark.close()


def said(ark, room=None): return [(e.who, e.data["text"]) for e in ark.store.events(types=["say"], room=room)]
