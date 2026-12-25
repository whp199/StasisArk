"""The Ark's own door, the way the daemon opens it, in front of the pretend ship from conftest."""

from __future__ import annotations

from aiohttp import web

from stasisark import mcp

from .script import Server


class Door(Server):
    def __init__(self, ark):
        super().__init__()
        self.ark = ark

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_route("*", "/mcp", mcp.handler(self.ark))
        return app

    async def __aenter__(self):
        await super().__aenter__()
        self.ark.port = self.port
        return self
