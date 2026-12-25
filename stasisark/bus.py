"""The one stream that everything aboard reads."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, AsyncIterator, Callable

log = logging.getLogger("ark.bus")
HALF = re.compile("[\ud800-\udfff]")


def whole(x: Any) -> Any:
    """An emoji that came in two halves is one again, and a half without its other half becomes a question mark: neither the book nor the page can hold a half."""
    if isinstance(x, str): return x.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace") if HALF.search(x) else x
    if isinstance(x, dict): return {k: whole(v) for k, v in x.items()}
    return [whole(v) for v in x] if isinstance(x, list) else x


@dataclass(slots=True)
class Event:
    type: str
    who: str | None = None
    room: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
    ts: float = 0.0
    id: int | None = None           # None: live only, never stored

    def dict(self) -> dict[str, Any]: return asdict(self)


class Bus:
    def __init__(self, store):
        self.store = store
        self._listeners: list[Callable[[Event], None]] = []
        self._queues: set[asyncio.Queue] = set()
        self.veil: Callable[[str, str], bool] | None = None      # does this kind of thing, in this room, happen out of the captain's sight? (doors.py)

    def emit(self, type: str, who: str | None = None, room: str | None = None, *, live: bool = False, **data) -> Event:
        ev = Event(type, who, room, {k: whole(v) for k, v in data.items() if v is not None}, time.time())
        if room and self.veil and self.veil(type, room): ev.data["behind"] = True         # it happened behind a shut door, and stays there
        if not live:
            ev.id = self.store.add_event(ev)
        for q in list(self._queues):                # the windows first: what a listener does about it comes after it, and a page passes over whatever arrives with an older number
            if q.full():                            # a stalled window reconnects and catches up from the store
                self._queues.discard(q)
                while not q.empty(): q.get_nowait()
                q.put_nowait(None)
            else:
                q.put_nowait(ev)
        for fn in list(self._listeners):
            try:
                fn(ev)
            except Exception:                       # one bad listener must not silence the ship
                log.exception("a listener failed on %s", type)
        return ev

    def listen(self, fn: Callable[[Event], None]) -> Callable[[], None]:
        self._listeners.append(fn)
        return lambda: fn in self._listeners and self._listeners.remove(fn)

    async def stream(self, after: int | None = None) -> AsyncIterator[Event]:
        """Stored events after `after`, then everything live, with no gap between."""
        q: asyncio.Queue = asyncio.Queue(4000)
        self._queues.add(q)
        try:
            seen = after or 0
            if after is not None:
                while missed := self.store.events(after=seen, limit=2000):
                    for ev in missed:
                        seen = ev.id
                        yield ev
            while (ev := await q.get()) is not None:
                if ev.id is None or ev.id > seen:
                    yield ev
        finally:
            self._queues.discard(q)
