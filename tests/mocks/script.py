"""What a pretend model does next is written in the prompt itself, on one line:

    THINK let me see ;; CALL look_around {} ;; SAY There are four lemons.

SAY text          words, in small pieces             SLOW n        n words, one every 0.1 s
THINK text        a thought before the next step     BIG n         one word of n letters
CALL tool {json}  a call of one of the Ark's tools; the next answer goes on from there. With a dot, `CALL .Bash {}`, it is a
                  tool the program may have of its own. ALSO is a second call in the same answer
SEARCH words      a web search, the way this provider does it
ERR status        an HTTP error                      LIMIT         the plan is used up
FULL              the conversation is too long       HANG          silence
"""

from __future__ import annotations

import asyncio
import json
import re

from aiohttp import web

LINE = re.compile(r"\b(?:SAY|SLOW|THINK|CALL|SEARCH|BIG|ERR|LIMIT|FULL|HANG)\b.*")


def plan(history: list[tuple[str, str]], search: str = "") -> list[tuple[str, str]]:
    """The steps of this one answer. `history` is (role, text), oldest first, with roles user, tool and model.
    `search` is the tool a search goes through, where it is one of the program's own."""
    at, line = 0, "SAY ok"
    for i, (role, text) in enumerate(history):
        if role == "user" and (m := LINE.search(text)): at, line = i, m[0]
    answers: list[list[tuple[str, str]]] = [[]]
    for step in line.split(" ;; "):
        word, _, rest = step.strip().partition(" ")
        if word == "SEARCH" and search: word, rest = "CALL", f".{search} {json.dumps({'query': rest})}"
        if answers[-1] and answers[-1][-1][0] in ("CALL", "ALSO") and word != "ALSO": answers.append([])
        answers[-1].append((word, rest))
    results = sum(role == "tool" for role, _ in history[at + 1:])
    for steps in answers:
        calls = sum(word in ("CALL", "ALSO") for word, _ in steps)
        if results < calls or not calls: return steps
        results -= calls
    return [("SAY", "done")]


def pieces(text: str, size: int = 24) -> list[str]: return [text[i:i + size] for i in range(0, len(text), size)] or [""]


class Server:
    """One pretend server on a free port. `requests` keeps every question the program asked, newest last."""

    def __init__(self):
        self.requests: list[dict] = []
        self.url = ""

    def app(self) -> web.Application: raise NotImplementedError

    async def __aenter__(self):
        self._runner = web.AppRunner(self.app(), shutdown_timeout=0.2)
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        return self

    async def __aexit__(self, *_): await self._runner.cleanup()


async def hang() -> None: await asyncio.sleep(3600)
async def nothing(request: web.Request) -> web.Response: return web.json_response({"error": {"message": "the mock has no such page"}}, status=404)
