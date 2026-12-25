"""Anthropic's Messages API, as far as Claude Code needs it."""

from __future__ import annotations

import asyncio
import json
import time

from aiohttp import web

from .script import Server, hang, nothing, pieces, plan

KINDS = {400: "invalid_request_error", 401: "authentication_error", 429: "rate_limit_error", 500: "api_error", 529: "overloaded_error"}
PAID = {"anthropic-ratelimit-unified-overage-status": "allowed", "anthropic-ratelimit-unified-overage-in-use": "true"}


def history(messages: list[dict]) -> list[tuple[str, str]]:
    out = []
    for m in messages:
        blocks = [{"type": "text", "text": m["content"]}] if isinstance(m["content"], str) else m["content"]
        for b in blocks:
            if m["role"] == "assistant": out.append(("model", b.get("text", "")))
            elif b["type"] == "tool_result": out.append(("tool", json.dumps(b.get("content"))))
            elif b["type"] == "text": out.append(("user" if m["role"] == "user" else "system", b["text"]))
    return out


class Anthropic(Server):
    used = 0.25                                             # of the five-hour window
    overage = False                                         # the plan is empty and the account pays for more

    def app(self) -> web.Application:
        app = web.Application(client_max_size=64 << 20)
        app.router.add_post("/v1/messages", self.messages)
        app.router.add_route("*", "/{rest:.*}", nothing)
        return app

    def error(self, status: int, text: str, headers: dict | None = None) -> web.Response:
        return web.json_response({"type": "error", "error": {"type": KINDS.get(status, "api_error"), "message": text}}, status=status, headers=headers)

    def quota(self, status: str, used: float) -> dict[str, str]:
        reset = str(int(time.time()) + 3600)
        return {"anthropic-ratelimit-unified-status": status, "anthropic-ratelimit-unified-reset": reset, "anthropic-ratelimit-unified-representative-claim": "five_hour",
                "anthropic-ratelimit-unified-5h-status": status, "anthropic-ratelimit-unified-5h-reset": reset, "anthropic-ratelimit-unified-5h-utilization": str(used)}

    async def messages(self, request: web.Request) -> web.StreamResponse:
        body = await request.json()
        self.requests.append(body)
        n, steps = len(self.requests), plan(history(body["messages"]), search="WebSearch")
        word, rest = steps[0]
        if any(t.get("type", "").startswith("web_search") for t in body.get("tools", [])): return await self.search(request, body)
        if word == "ERR": return self.error(int(rest), f"mock {rest}")
        if word == "LIMIT": return self.error(429, "This request would exceed your account's rate limit.", self.quota("rejected", 1.0))
        if word == "FULL": return self.error(400, "prompt is too long: 210000 tokens > 200000 maximum")
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream", **(self.quota("rejected", 1.0) | PAID if self.overage else self.quota("allowed", self.used))})
        await r.prepare(request)

        async def send(kind: str, **data): await r.write(f"event: {kind}\ndata: {json.dumps({'type': kind, **data})}\n\n".encode())
        async def block(i: int, start: dict, deltas):
            await send("content_block_start", index=i, content_block=start)
            async for d in deltas: await send("content_block_delta", index=i, delta=d)
            await send("content_block_stop", index=i)

        async def words(texts, pause=0.0):
            for t in texts:
                yield {"type": "text_delta", "text": t}
                if pause: await asyncio.sleep(pause)
        async def thought(text):
            yield {"type": "thinking_delta", "thinking": text}
            yield {"type": "signature_delta", "signature": "bW9jaw=="}
        async def arguments(text): yield {"type": "input_json_delta", "partial_json": text or "{}"}

        try:
            await send("message_start", message={"id": f"msg_{n}", "type": "message", "role": "assistant", "model": body["model"], "content": [], "stop_reason": None, "stop_sequence": None,
                "usage": {"input_tokens": 100, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 1000, "output_tokens": 1}})
            stop = "end_turn"
            for i, (word, rest) in enumerate(steps):
                if word == "THINK": await block(i, {"type": "thinking", "thinking": "", "signature": ""}, thought(rest))
                elif word in ("CALL", "ALSO"):
                    name, _, args = rest.partition(" "); stop = "tool_use"
                    await block(i, {"type": "tool_use", "id": f"toolu_{n}_{i}", "name": name[1:] if name[0] == "." else f"mcp__ark__{name}", "input": {}}, arguments(args))
                elif word == "HANG": await hang()
                elif word == "SLOW": await block(i, {"type": "text", "text": ""}, words((f"word{k} " for k in range(int(rest))), 0.1))
                elif word == "BIG": await block(i, {"type": "text", "text": ""}, words(["x" * int(rest)]))
                else: await block(i, {"type": "text", "text": ""}, words(pieces(rest)))
            await send("message_delta", delta={"stop_reason": stop, "stop_sequence": None}, usage={"output_tokens": 12})
            await send("message_stop")
        except ConnectionResetError: pass
        return r

    async def search(self, request: web.Request, body: dict) -> web.StreamResponse:
        """The separate little question Claude Code asks when she uses WebSearch."""
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await r.prepare(request)
        async def send(kind: str, **data): await r.write(f"event: {kind}\ndata: {json.dumps({'type': kind, **data})}\n\n".encode())
        await send("message_start", message={"id": f"msg_{len(self.requests)}", "type": "message", "role": "assistant", "model": body["model"], "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}})
        blocks = [{"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {}},
                  {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_1", "content": [{"type": "web_search_result", "title": "Lighthouse", "url": "https://example.com/lighthouse", "encrypted_content": "bW9jaw==", "page_age": None}]},
                  {"type": "text", "text": ""}]
        for i, b in enumerate(blocks):
            await send("content_block_start", index=i, content_block=b)
            if i == 0: await send("content_block_delta", index=i, delta={"type": "input_json_delta", "partial_json": '{"query": "lighthouse"}'})
            if i == 2: await send("content_block_delta", index=i, delta={"type": "text_delta", "text": "Lighthouses are towers with lamps."})
            await send("content_block_stop", index=i)
        await send("message_delta", delta={"stop_reason": "end_turn", "stop_sequence": None}, usage={"output_tokens": 12, "server_tool_use": {"web_search_requests": 1}})
        await send("message_stop")
        return r
