"""A pretend ship for testing one part at a time."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from stasisark.bus import Bus  # noqa: E402
from stasisark.config import Config  # noqa: E402
from stasisark.paths import Paths  # noqa: E402
from stasisark.seat import SHE, THEY  # noqa: E402
from stasisark.store import Store  # noqa: E402
from stasisark.tools import Result, Tool  # noqa: E402


class StubTools:
    """Two harmless tools, and a list of every call."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict]] = []
        obj = lambda **p: {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}
        self.tools = [
            SimpleNamespace(name="look_around", about="See who is here.", schema=obj(), params={}, required=[]),
            SimpleNamespace(name="say", about="Say something aloud.", schema=obj(text={"type": "string", "description": "your words"}), params={}, required=["text"]),
        ]

    def for_seat(self, seat) -> list[Tool]: return self.tools

    async def call(self, seat, name, args) -> Result:
        self.calls.append((seat.id, name, args))
        if name == "look_around": return Result("You are in the lounge. Gemma is asleep on the sofa. The lemon tree has four lemons.")
        if name == "say": return Result("You said it.") if args.get("text") else Result("say also needs text.", ok=False)
        return Result(f"There is no tool called {name}.", ok=False)


class StubArk:
    def __init__(self, tmp: Path):
        self.paths = Paths(tmp / "data", tmp / "config").make()
        self.config = Config(self.paths)
        self.store = Store(self.paths.db)
        self.bus = Bus(self.store)
        self.tools = StubTools()
        self.port = self.config["port"]
        self.http = None                       # tests that need it set an aiohttp.ClientSession
        self.captain = SimpleNamespace(name="Captain", room="lounge", aboard=True)
        self.computers, self.seats = {}, {}
        for id, f in self.config.seats.items():
            home, harness = self.paths.home(id), self.paths.harness(id)
            home.mkdir(parents=True, exist_ok=True); harness.mkdir(parents=True, exist_ok=True)
            self.seats[id] = SimpleNamespace(id=id, name=f.name, file=f, home=home, harness_dir=harness, token=f"token-{id}", room="lounge", saw_tools=lambda: None, they=THEY if f.bodies > 1 else SHE)

    def spawn(self, coro, name: str = ""): return asyncio.get_running_loop().create_task(coro, name=name or None)

    def name_of(self, id: str) -> str: return self.seats[id].name if id in self.seats else "the captain"

    def by_token(self, token: str): return next((s for s in self.seats.values() if s.token == token), None)


@pytest.fixture
def ark(tmp_path):
    a = StubArk(tmp_path)
    yield a
    a.store.close()
