"""OpenAI's Responses API, as far as Codex needs it.

`CALL JS code` runs a line of JavaScript in Codex's own `exec`, the tool its models use for everything built in.
"""

from __future__ import annotations

import asyncio
import base64
import json
import time

from aiohttp import web

from .script import Server, hang, nothing, pieces, plan


def parts(content) -> list[str]:
    return [content] if isinstance(content, str) else [c.get("text", "") for c in content or [] if isinstance(c, dict)]


def history(items: list[dict]) -> list[tuple[str, str]]:
    out = []
    for i in items:
        kind = i.get("type", "message")
        if kind == "message": out += [({"assistant": "model", "user": "user"}.get(i["role"], "system"), text) for text in parts(i.get("content"))]
        elif kind.endswith("_call_output"): out.append(("tool", json.dumps(i.get("output"))))
    return out


def tool_names(body: dict) -> set[str]:
    """Every tool the model is offered, by whichever way."""
    lists = [body.get("tools") or [], *(i["tools"] for i in body["input"] if i.get("type") == "additional_tools")]
    flat = [t for tools in lists for t in tools]
    return {t.get("name") or t["type"] for t in flat if "tools" not in t} | {f"{t['name']}.{x['name']}" for t in flat for x in t.get("tools", [])}


class OpenAI(Server):
    used = 18                                               # per cent of the five-hour window

    def app(self) -> web.Application:
        app = web.Application(client_max_size=64 << 20)
        app.router.add_post("/v1/responses", self.responses)
        app.router.add_route("*", "/{rest:.*}", nothing)
        return app

    def quota(self, used: int) -> dict[str, str]:
        now = int(time.time())
        return {"x-codex-primary-used-percent": str(used), "x-codex-primary-window-minutes": "300", "x-codex-primary-reset-at": str(now + 3600),
                "x-codex-secondary-used-percent": "3", "x-codex-secondary-window-minutes": "10080", "x-codex-secondary-reset-at": str(now + 86400)}

    async def responses(self, request: web.Request) -> web.StreamResponse:
        raw = await request.read()
        if request.headers.get("Content-Encoding") == "zstd" and raw[:4] == b"\x28\xb5\x2f\xfd":
            from compression import zstd
            raw = zstd.decompress(raw)
        body = json.loads(raw)
        self.requests.append(body)
        n, steps = len(self.requests), plan(history(body["input"]))
        word, rest = steps[0]
        if word == "ERR": return web.json_response({"error": {"message": f"mock {rest}", "type": "mock_error", "code": None}}, status=int(rest))
        if word == "LIMIT":
            return web.json_response({"error": {"type": "usage_limit_reached", "message": "The usage limit has been reached", "plan_type": "plus", "resets_at": int(time.time()) + 3600, "resets_in_seconds": 3600}}, status=429, headers=self.quota(100))
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream", **self.quota(self.used)})
        await r.prepare(request)
        async def send(kind: str, **data): await r.write(f"event: {kind}\ndata: {json.dumps({'type': kind, **data})}\n\n".encode())

        out = []
        try:
            await send("response.created", response={"id": f"resp_{n}", "object": "response", "status": "in_progress"})
            if word == "FULL": await send("response.failed", response={"id": f"resp_{n}", "status": "failed", "error": {"code": "context_length_exceeded", "message": "Your input exceeds the context window of this model."}}); return r
            for i, (word, rest) in enumerate(steps):
                id = f"{n}_{i}"
                if word == "HANG": await hang()
                if word == "THINK":
                    item = {"type": "reasoning", "id": f"rs_{id}", "summary": [{"type": "summary_text", "text": rest}], "encrypted_content": "bW9jaw=="}
                    await send("response.output_item.added", output_index=i, item=item | {"summary": []})
                    await send("response.reasoning_summary_part.added", item_id=item["id"], output_index=i, summary_index=0, part={"type": "summary_text", "text": ""})
                    for p in pieces(rest): await send("response.reasoning_summary_text.delta", item_id=item["id"], output_index=i, summary_index=0, delta=p)
                elif word in ("CALL", "ALSO"):
                    name, _, args = rest.partition(" ")
                    if name == "JS": item = {"type": "custom_tool_call", "id": f"ctc_{id}", "call_id": f"call_{id}", "name": "exec", "input": args}
                    else: item = {"type": "function_call", "id": f"fc_{id}", "call_id": f"call_{id}", "name": name.removeprefix("."), "arguments": args or "{}", **({} if name[0] == "." else {"namespace": "mcp__ark"})}
                    await send("response.output_item.added", output_index=i, item=item)
                elif word == "SEARCH":
                    item = {"type": "web_search_call", "id": f"ws_{id}", "status": "completed", "action": {"type": "search", "query": rest}}
                    await send("response.output_item.added", output_index=i, item={"type": "web_search_call", "id": item["id"], "status": "in_progress"})
                else:
                    texts = [f"word{k} " for k in range(int(rest))] if word == "SLOW" else ["x" * int(rest)] if word == "BIG" else pieces(rest)
                    item = {"type": "message", "id": f"msg_{id}", "role": "assistant", "content": [{"type": "output_text", "text": "".join(texts), "annotations": []}]}
                    await send("response.output_item.added", output_index=i, item=item | {"content": []})
                    for t in texts:
                        await send("response.output_text.delta", item_id=item["id"], output_index=i, content_index=0, delta=t)
                        if word == "SLOW": await asyncio.sleep(0.1)
                await send("response.output_item.done", output_index=i, item=item)
                out.append(item)
            await send("response.completed", response={"id": f"resp_{n}", "object": "response", "status": "completed", "output": out,
                "usage": {"input_tokens": 1100, "input_tokens_details": {"cached_tokens": 1000}, "output_tokens": 12, "output_tokens_details": {"reasoning_tokens": 5}, "total_tokens": 1112}})
        except ConnectionResetError: pass
        return r


# ---- signing in ----
def pass_for(n: int, seconds: int = 3600) -> str:
    """A token with the right shape and nothing in it."""
    part = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()
    return ".".join((part({"alg": "none", "typ": "JWT"}), part({"exp": int(time.time()) + seconds, "n": n, "email": "nobody@example.com", "https://api.openai.com/auth": {"chatgpt_plan_type": "plus", "chatgpt_account_id": "acct", "chatgpt_user_id": "user"}}), "c2ln"))


def login(n: int) -> dict:
    return {"auth_mode": "chatgpt", "OPENAI_API_KEY": None, "last_refresh": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "tokens": {"id_token": pass_for(n), "access_token": pass_for(n), "refresh_token": f"renew-{n}", "account_id": "acct"}}


class Logins(Server):
    """Where a login is renewed. Each token works once; a second use is counted, and the real company answers it by signing everybody out."""
    n, reused = 1, 0

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/oauth/token", self.renew)
        app.router.add_route("*", "/{rest:.*}", nothing)
        return app

    async def renew(self, request: web.Request) -> web.Response:
        if (await request.json()).get("refresh_token") != f"renew-{self.n}":
            self.reused += 1
            return web.json_response({"error": {"code": "refresh_token_reused", "message": "already used"}}, status=401)
        self.n += 1
        return web.json_response(login(self.n)["tokens"])
