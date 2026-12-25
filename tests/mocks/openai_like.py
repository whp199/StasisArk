"""Stand-ins for LM Studio, Basalt, llama-server and OpenRouter. What they answer is written in the test:

    server.answers = [[*think("Who is here?"), *call("look_around", {})], say("Four lemons.")]

One entry for one question. An entry is a list of pieces of a stream, an `Error`, or a function that gets
the request and returns either. When there are no more, the server says "ok".
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any

from aiohttp import web

from .script import Server, pieces


@dataclass
class Error:
    """An answer that is an HTTP error."""
    status: int
    message: str = "mock trouble"
    headers: dict[str, str] = field(default_factory=dict)
    more: dict[str, Any] = field(default_factory=dict)


@dataclass
class Row:
    """A model this server has."""
    loaded: bool = False
    context: int = 32768
    efforts: list[str] | None = None
    sees: bool = True
    size: int = 0
    state: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


# ---- pieces of a stream ----------------------------------------------------------------
def say(text: str, size: int = 7) -> list[dict]: return [{"content": p} for p in pieces(text, size)]
def think(text: str, name: str = "reasoning_content") -> list[dict]: return [{name: p} for p in pieces(text, 9)]


def call(name: str, args: dict | str, id: str | None = "", index: int = 0) -> list[dict]:
    """Id and name first, then the arguments in bits without either, as llama-server sends them."""
    text = args if isinstance(args, str) else json.dumps(args)
    first = {"index": index, "type": "function", "function": {"name": name, "arguments": ""}, **({"id": id or f"id-{name}-{index}"} if id is not None else {})}
    return [{"tool_calls": [first]}, *({"tool_calls": [{"index": index, "function": {"arguments": p}}]} for p in pieces(text, 5))]


def end(reason: str) -> list[dict]: return [{"END": reason}]
def usage(**counts) -> list[dict]: return [{"USAGE": counts}]
def raw(chunk: dict) -> list[dict]: return [{"RAW": chunk}]
def wait(seconds: float) -> list[dict]: return [{"WAIT": seconds}]
HANG_UP = [{"HANG_UP": True}]


class OpenAILike(Server):
    def __init__(self, kind: str = "openai", **models: Row):
        super().__init__()
        self.kind, self.models = kind, models or {"tiny": Row(loaded=True)}
        self.answers: list[Any] = []
        self.log: list[str] = []            # loads and unloads, in order
        self.load_error: Error | None = None
        self.load_time = 0.0
        self.gone = 0                       # answers that nobody listened to until the end

    @property
    def base(self) -> str: return f"{self.url}/api/v1" if self.kind == "openrouter" else f"{self.url}/v1"
    @property
    def chats(self) -> list[dict]: return self.requests

    def app(self) -> web.Application:
        app = web.Application(client_max_size=64 << 20)
        chat = {"openrouter": "/api/v1/chat/completions"}.get(self.kind, "/v1/chat/completions")
        app.router.add_post(chat, self.chat)
        if self.kind == "lmstudio":
            app.router.add_get("/api/v1/models", self.list_lmstudio)
            app.router.add_post("/api/v1/models/load", self.load); app.router.add_post("/api/v1/models/unload", self.unload)
            app.router.add_route("*", "/{rest:.*}", self.shrug)
        elif self.kind == "openrouter":
            app.router.add_get("/api/v1/models", self.list_plain); app.router.add_get("/api/v1/key", self.key)
        else:
            app.router.add_get("/v1/models", self.list_plain); app.router.add_get("/props", self.props)
            load, unload = ("/v1/load", "/v1/unload") if self.kind == "basalt" else ("/models/load", "/models/unload")
            app.router.add_post(load, self.load); app.router.add_post(unload, self.unload)
        return app

    async def shrug(self, r: web.Request) -> web.Response: return web.json_response({"error": f"Unexpected endpoint or method. ({r.method} {r.path}). Returning 200 anyway"})        # its own words

    # ---- lists ---------------------------------------------------------------------------
    async def list_lmstudio(self, _) -> web.Response:
        return web.json_response({"models": [{"type": "embedding", "key": "nomic", "loaded_instances": [], "max_context_length": 2048}, *({
            "type": "llm", "key": id, "size_bytes": m.size << 20, "max_context_length": 262144, "loaded_instances": [{"id": id, "config": {"context_length": m.context, "parallel": 4}}] if m.loaded else [],
            "capabilities": {"vision": m.sees, "trained_for_tool_use": True, **({"reasoning": {"allowed_options": m.efforts, "default": "on"}} if m.efforts else {})}, **m.extra} for id, m in self.models.items())]})

    async def list_plain(self, _) -> web.Response:
        def row(id: str, m: Row) -> dict:
            d = {"id": id, "object": "model", "owned_by": self.kind, "architecture": {"input_modalities": ["text", *(["image"] if m.sees else [])]}}
            if self.kind == "openrouter": return d | {"context_length": m.context, "top_provider": {"context_length": m.context, "max_completion_tokens": 4096}, "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                                                      "reasoning": {"mandatory": False, **({"supported_efforts": m.efforts} if m.efforts else {})}} | m.extra
            d |= {"status": {"value": m.state or ("loaded" if m.loaded else "unloaded")}}
            if self.kind == "basalt": d |= {"context_length": m.context, "meta": {"n_ctx": m.context}, "reasoning": {"supported_efforts": m.efforts or []}}
            elif m.loaded: d |= {"context_length": 262144, "meta": {"n_ctx": m.context, "n_ctx_train": 262144}}         # llama-server: what it was trained for, and what it has now
            return d | m.extra
        return web.json_response({"object": "list", "data": [row(id, m) for id, m in self.models.items()]})

    async def props(self, r: web.Request) -> web.Response:
        m = self.models.get(r.query.get("model", ""))
        if self.kind != "openai" or not m: return web.json_response({"error": {"message": "not found"}}, status=404)
        return web.json_response({"default_generation_settings": {"n_ctx": m.context}, "modalities": {"vision": m.sees}, "chat_template_caps": {"reasoning_effort_levels": m.efforts or []}})

    async def key(self, r: web.Request) -> web.Response:
        if r.headers.get("Authorization") != "Bearer good": return self.fail(Error(401, "User not found."))
        return web.json_response({"data": {"limit_remaining": None, "usage_daily": 0.1}})

    # ---- loading ----------------------------------------------------------------------------
    async def load(self, r: web.Request) -> web.Response:
        id = (body := await r.json())["model"]
        self.log.append(f"load {id}" + (f" {body['context_length']}" if "context_length" in body else ""))
        if self.load_error: return self.fail(self.load_error)
        m = self.models[id]; m.state = "loading"
        await asyncio.sleep(self.load_time)
        if self.kind == "basalt":
            for other in self.models.values(): other.loaded = False
        m.loaded, m.state, m.context = True, "", body.get("context_length", m.context)
        return web.json_response({"status": "loaded", "instance_id": id})

    async def unload(self, r: web.Request) -> web.Response:
        body = await r.json(); id = body.get("instance_id") or body.get("model")
        self.log.append(f"unload {id}"); self.models[id].loaded = False
        return web.json_response({"status": "unloaded"})

    # ---- talking ------------------------------------------------------------------------------
    def fail(self, e: Error) -> web.Response: return web.json_response({"error": {"message": e.message, "code": e.status, **e.more}}, status=e.status, headers=e.headers)

    async def chat(self, request: web.Request) -> web.StreamResponse:
        body = await request.json()
        self.requests.append(body | {"HEADERS": dict(request.headers)})
        if (m := self.models.get(body["model"])) and not m.loaded and self.kind in ("lmstudio", "basalt"): self.log.append(f"loaded behind our back {body['model']}")      # what the real ones do
        answer = self.answers.pop(0) if self.answers else say("ok")
        if callable(answer): answer = answer(body)
        if isinstance(answer, Error): return self.fail(answer)
        calls = any("tool_calls" in p for p in answer)
        counts = next((p["USAGE"] for p in answer if "USAGE" in p), {"prompt_tokens": 100, "completion_tokens": 20})
        reason = next((p["END"] for p in answer if "END" in p), "tool_calls" if calls else "stop")
        if not body.get("stream"): return self.whole(body, answer, reason, counts)
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await r.prepare(request)
        async def send(d: dict): await r.write(f"data: {json.dumps({'id': 'chatcmpl-1', 'object': 'chat.completion.chunk', 'model': body['model'], **d})}\n\n".encode())
        try:
            await r.write(b": keep-alive\n\n")
            await send({"choices": [{"index": 0, "delta": {"role": "assistant", "content": None}, "finish_reason": None}]})
            for p in answer:
                if "WAIT" in p: await asyncio.sleep(p["WAIT"])
                elif "RAW" in p: await send(p["RAW"])
                elif "HANG_UP" in p: request.transport.close(); return r
                elif "END" not in p and "USAGE" not in p: await send({"choices": [{"index": 0, "delta": p, "finish_reason": None}]})
            await send({"choices": [{"index": 0, "delta": {}, "finish_reason": reason}]})
            if counts: await send({"choices": [], "usage": counts})
            await r.write(b"data: [DONE]\n\n")
        except (ConnectionError, asyncio.CancelledError): self.gone += 1; raise
        return r

    def whole(self, body: dict, answer: list[dict], reason: str, counts: dict) -> web.Response:
        calls: dict[int, dict] = {}
        for p in answer:
            for c in p.get("tool_calls", []):
                have = calls.setdefault(c["index"], {"id": c.get("id"), "type": "function", "function": {"name": "", "arguments": ""}})["function"]
                have["name"] += c["function"].get("name", ""); have["arguments"] += c["function"]["arguments"]
        message = {"role": "assistant", "content": "".join(p.get("content") or "" for p in answer), **({"tool_calls": list(calls.values())} if calls else {})}
        return web.json_response({"id": "1", "object": "chat.completion", "model": body["model"], "choices": [{"index": 0, "message": message, "finish_reason": reason}], "usage": counts})


if __name__ == "__main__":              # as a program of its own, for whoever has to start one: python -m tests.mocks.openai_like basalt 18080 Qwen4 Glimmer
    import sys
    kind, port, *names = sys.argv[1:]
    web.run_app(OpenAILike(kind, **{n: Row() for n in names}).app(), host="127.0.0.1", port=int(port), print=lambda *_: print("up", flush=True))
