"""A mind made of a script, for tests and for trying the ship without waking anyone.

`script` is called with the text of each turn and yields steps, or strings (spoken as the
final text), or ("tool", name, args), which really calls the tool.
"""

from __future__ import annotations

import asyncio
import inspect
import itertools
from typing import Any, AsyncIterator, Callable, Sequence

from .base import Done, Harness, Image, Step, Text, ToolEnd, ToolStart

_ids = itertools.count(1)


class Fake(Harness):
    def __init__(self, ark, seat, mind=None, script: Callable[..., Any] | None = None):
        super().__init__()
        self.ark, self.seat, self.script = ark, seat, script or (lambda text: ["..."])
        self.persona, self.heard, self.nudges = "", [], []
        self._stop = False

    async def open(self, persona: str, resume: str | None = None) -> None:
        self.persona, self.session = persona, resume or f"fake-{next(_ids)}"

    async def turn(self, text: str, images: Sequence[Image] = (), *, effort: str | None = None) -> AsyncIterator[Step]:
        self.heard.append(text); self._stop = False
        self.usage.context_tokens += len(text) // 4 + 50
        steps = self.script(text)
        if inspect.isawaitable(steps): steps = await steps
        for step in steps or []:
            await asyncio.sleep(0)
            if self._stop: yield Done("stopped"); return
            if isinstance(step, str): yield Text(step, final=True)
            elif isinstance(step, tuple) and step[0] == "tool":
                id = f"t{next(_ids)}"; yield ToolStart(id, step[1], step[2])
                r = await self.ark.tools.call(self.seat, step[1], step[2]); yield ToolEnd(id, r.ok, r.text)
            elif isinstance(step, Done): yield step; return
            elif isinstance(step, (int, float)): await asyncio.sleep(step)
            else: yield step
        yield Done()

    async def nudge(self, text, images=()): self.nudges.append(text); return True
    async def interrupt(self): self._stop = True
