"""The door the older sisters' own programs come through: MCP over plain HTTP.

One address, one token per girl, so the ship always knows who is calling. Answers are
ordinary JSON; there is nothing to stream.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from typing import Any

from aiohttp import web

from . import __version__

log = logging.getLogger("ark.mcp")
LONG = {"anthropic/maxResultSizeChars": 500_000}         # Claude Code would show her only the first page of a long answer
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def _error(id, code, message): return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


async def _in_order(seat, name: str) -> None:
    """Her program says what she does before it does it, but its two ways into the ship are not equally fast. What she wrote
    before the deed has to be told first, or it comes out in the room where the deed takes her."""
    for _ in range(60):
        if not getattr(seat, "turn", None): return
        if r := next((r for r in seat.recent if r["name"] == name and r["ok"] is None and not r.get("begun")), None): r["begun"] = True; return
        await asyncio.sleep(.01)


async def answer(ark, seat, msg: dict[str, Any]) -> dict[str, Any] | None:
    id, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if method is None or id is None: return None            # a notification or a reply: nothing to say
    if method == "initialize":
        asked = params.get("protocolVersion")
        result = {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {"listChanged": False}}, "serverInfo": {"name": "ark", "title": "Stasis Ark", "version": __version__}}
    elif method == "ping": result = {}
    elif method == "tools/list":
        seat.saw_tools()                                    # agy says nothing when it cannot reach us; this is how we know it did
        result = {"tools": [{"name": t.name, "description": t.about, "inputSchema": t.schema, "_meta": LONG} for t in ark.tools.for_seat(seat)]}
    elif method == "tools/call":
        name = params.get("name", "")
        await _in_order(seat, name)
        r = await ark.tools.call(seat, name, params.get("arguments"))
        show = getattr(getattr(seat, "_active_mind", None) or getattr(seat, "mind", None), "show_images", None)
        shown = False
        if r.images and show:
            try: shown = bool(await show(name, r.images))
            except Exception: log.warning("show_images failed for %s (%s)", name, seat.id, exc_info=True)
        content = [{"type": "text", "text": r.text}] + ([] if shown else [{"type": "image", "data": base64.b64encode(i.data).decode(), "mimeType": i.mime} for i in r.images])
        result = {"content": content, "isError": not r.ok}
    elif method in ("resources/list", "prompts/list", "resources/templates/list"):
        result = {{"resources/list": "resources", "prompts/list": "prompts"}.get(method, "resourceTemplates"): []}
    else: return _error(id, -32601, f"no such method: {method}")
    return {"jsonrpc": "2.0", "id": id, "result": result}


def handler(ark):
    async def mcp(request: web.Request) -> web.StreamResponse:
        kind, _, token = request.headers.get("Authorization", "").partition(" ")
        seat = ark.by_token(token) if kind.lower() == "bearer" else None
        if seat is None: return web.json_response(_error(None, -32001, "who is there?"), status=401)
        if request.method == "GET": return web.Response(status=405, headers={"Allow": "POST"})
        if request.method == "DELETE": return web.Response(status=204)
        try: msg = await request.json()
        except ValueError: return web.json_response(_error(None, -32700, "that was not JSON"), status=400)
        if isinstance(msg, list):
            out = [r for m in msg if (r := await answer(ark, seat, m))]
            return web.json_response(out) if out else web.Response(status=202)
        r = await answer(ark, seat, msg)
        return web.json_response(r) if r else web.Response(status=202)
    return mcp
