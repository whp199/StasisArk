"""A child process that speaks one JSON object per line, both ways.

Every rule here comes from something that went wrong: one line can be megabytes long (a
picture comes as one line), a child stalls when nobody reads its stderr, a request from the
child that is never answered leaves it waiting for ever, and what a child started must die
with it.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import os
import signal
from collections import deque
from typing import Any, Mapping, Sequence

log = logging.getLogger("ark.lines")
LONGEST = 16 << 20                      # bytes in one line; asyncio's own limit of 64 KB would end the talk


class Gone(Exception):
    """The child has ended, or has stopped listening."""


class Refused(Exception):
    """The child answered a request with an error."""

    def __init__(self, error: Any):
        self.error = error if isinstance(error, dict) else {"message": str(error)}
        self.code = self.error.get("code")
        super().__init__(str(self.error.get("message") or self.error))


class Lines:
    """`inbox` holds what the child said, oldest first, and None when it has ended."""

    def __init__(self, proc: asyncio.subprocess.Process, name: str):
        self.proc, self.name = proc, name
        self.inbox: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        self.grumbles: deque[str] = deque(maxlen=30)        # the end of its stderr, for when it dies
        self._ids = itertools.count(1)
        self._waiting: dict[Any, asyncio.Future] = {}
        self._writing = asyncio.Lock()
        self._doomed = False
        self._readers = [asyncio.create_task(self._hear()), asyncio.create_task(self._drain())]

    @classmethod
    async def start(cls, argv: Sequence[str], *, env: Mapping[str, str], name: str = "", pass_fds: Sequence[int] = ()) -> "Lines":
        """Its own process group, and nothing of our environment but what `env` holds."""
        pipe = asyncio.subprocess.PIPE
        proc = await asyncio.create_subprocess_exec(*argv, env=dict(env), stdin=pipe, stdout=pipe, stderr=pipe, limit=LONGEST, start_new_session=True, pass_fds=tuple(pass_fds))
        return cls(proc, name or argv[0])

    @property
    def alive(self) -> bool: return not self._doomed and self.proc.returncode is None and not self._readers[0].done()

    # ---- listening ----------------------------------------------------------
    async def _hear(self) -> None:
        while True:
            try: line = await self.proc.stdout.readline()
            except ValueError:
                log.warning("%s sent a line of more than %d MB; it was left out", self.name, LONGEST >> 20)
                continue
            if not line: break
            try: msg = json.loads(line)
            except (ValueError, RecursionError): continue   # a banner, or the tail of a line that was too long
            if not isinstance(msg, dict): continue
            try: await self.heard(msg)
            except Gone: break                              # it asked something and was gone before the answer
            except Exception as e: log.warning("%s said something in a way the ship does not understand (%s)", self.name, type(e).__name__)
        if self.proc.returncode is None: await self._end(5)
        for waiting in self._waiting.values():
            if not waiting.done(): waiting.set_exception(Gone(self.last_words()))
        self._waiting.clear()
        self.inbox.put_nowait(None)

    async def _drain(self) -> None:
        while chunk := await self.proc.stderr.read(4096):
            self.grumbles.extend(line for line in chunk.decode(errors="replace").splitlines() if line.strip())

    async def heard(self, msg: dict[str, Any]) -> None:
        """A dialect with questions and answers takes those out here; the rest is for the turn."""
        self.inbox.put_nowait(msg)

    def last_words(self) -> str: return self.grumbles[-1].strip()[:300] if self.grumbles else ""

    # ---- talking ------------------------------------------------------------
    async def send(self, msg: dict[str, Any]) -> None:
        if not self.alive: raise Gone(self.last_words())
        async with self._writing:
            try:
                self.proc.stdin.write(json.dumps(msg, ensure_ascii=False).encode(errors="replace") + b"\n")
                await asyncio.wait_for(self.proc.stdin.drain(), 30)
            except (ConnectionError, TimeoutError, RuntimeError) as e: raise Gone(self.last_words()) from e

    def expect(self) -> tuple[int, asyncio.Future]:
        id = next(self._ids)
        self._waiting[id] = asyncio.get_running_loop().create_future()
        return id, self._waiting[id]

    def answered(self, id: Any, result: Any = None, error: Any = None) -> None:
        waiting = self._waiting.pop(id, None)
        if waiting is None or waiting.done(): return
        if error is not None: waiting.set_exception(Refused(error))
        else: waiting.set_result(result)

    async def answer_to(self, id: int, waiting: asyncio.Future, timeout: float) -> Any:
        try: return await asyncio.wait_for(waiting, timeout)
        except TimeoutError: raise Gone(f"{self.name} did not answer") from None
        finally: self._waiting.pop(id, None)

    # ---- ending -------------------------------------------------------------
    async def stop(self, patience: float = 5) -> None:
        """Close its ears and let it finish; then ask; then insist."""
        try: self.proc.stdin.close()
        except (OSError, RuntimeError): pass
        await self._end(patience)
        await asyncio.wait(self._readers, timeout=2)

    async def _end(self, patience: float) -> None:
        for sig, wait in ((None, patience), (signal.SIGTERM, 2), (signal.SIGKILL, 5)):
            if sig: self.kill(sig)
            try:
                await asyncio.wait_for(self.proc.wait(), wait)
                return
            except TimeoutError: pass
        log.error("%s will not end (process %d)", self.name, self.proc.pid)

    def kill(self, sig: int = signal.SIGKILL) -> None:
        """The whole group, so that nothing it started lives on."""
        self._doomed = True
        try: os.killpg(self.proc.pid, sig)
        except ProcessLookupError: pass


class Rpc(Lines):
    """JSON-RPC, the way `codex app-server` and `agy acp` speak it."""

    async def heard(self, msg: dict[str, Any]) -> None:
        id, method = msg.get("id"), msg.get("method")
        if method is None:
            if id is not None: self.answered(id, msg.get("result"), msg.get("error"))
        elif id is not None:
            await self.send({"jsonrpc": "2.0", "id": id, **self.asked(method, msg.get("params") or {})})
        else: self.inbox.put_nowait(msg)

    def asked(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """The child wants something from us. The answer is always given, and unless a dialect knows better it is no."""
        return {"error": {"code": -32601, "message": f"the Ark does not do {method}"}}

    async def request(self, method: str, params: dict[str, Any], timeout: float = 60) -> Any:
        id, waiting = self.expect()
        await self.send({"jsonrpc": "2.0", "id": id, "method": method, "params": params})
        return await self.answer_to(id, waiting, timeout)

    async def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        await self.send({"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {})})
