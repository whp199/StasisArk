"""Google's Gemini API, as far as agy needs it. agy is sent here by a pretend API key, so no login is involved.

agy asks the model for a `toolSummary` with every call of an MCP tool, and refuses a call without one.
"""

from __future__ import annotations

import asyncio
import json

from aiohttp import web

from .script import Server, hang, nothing, pieces, plan


KINDS = {400: "INVALID_ARGUMENT", 401: "UNAUTHENTICATED", 404: "NOT_FOUND", 429: "RESOURCE_EXHAUSTED", 503: "UNAVAILABLE"}


def history(contents: list[dict]) -> list[tuple[str, str]]:
    out = []
    for c in contents:
        for p in c.get("parts", []):
            if "functionResponse" in p: out.append(("tool", json.dumps(p["functionResponse"])))
            elif c.get("role") == "model": out.append(("model", p.get("text", "")))
            elif "text" in p: out.append(("user", p["text"].partition("</USER_REQUEST>")[0]))      # what follows is agy's own remark about the time
    return out


class Gemini(Server):
    def app(self) -> web.Application:
        app = web.Application(client_max_size=64 << 20)
        app.router.add_post("/{path:.*}", self.generate)
        app.router.add_get("/{path:.*}", nothing)
        return app

    def error(self, status: int, text: str, **more) -> web.Response:
        return web.json_response({"error": {"code": status, "message": text, "status": KINDS.get(status, "INTERNAL"), **more}}, status=status)

    async def generate(self, request: web.Request) -> web.StreamResponse:
        body = await request.json()
        if "streamGenerateContent" not in request.path:                 # the separate little question agy asks when she uses search_web
            return web.json_response({"candidates": [{"content": {"role": "model", "parts": [{"text": "Lighthouses are towers with lamps."}]}, "finishReason": "STOP", "index": 0,
                "groundingMetadata": {"groundingChunks": [{"web": {"uri": "https://example.com/lighthouse", "title": "Lighthouse"}}]}}]})
        if "tools" in body:
            self.requests.append(body | {"model": request.path.rpartition("/")[2].partition(":")[0]})
            steps = plan(history(body["contents"]), search="search_web")
        else: steps = [("SAY", "A title")]                              # agy asks for one on the side
        word, rest = steps[0]
        if word == "LIMIT": return self.error(429, "Individual quota reached. Resets in 3h0m0s.", details=[{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "QUOTA_EXHAUSTED", "domain": "cloudcode-pa.googleapis.com", "metadata": {"quotaResetDelay": "3h0m0s"}}])
        if word == "FULL": return self.error(400, "The input token count (1050000) exceeds the maximum number of tokens allowed (1048576).")
        if word == "ERR": return self.error(int(rest), f"mock {rest}")
        r = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await r.prepare(request)

        async def part(p: dict, **more):
            await r.write(b"data: " + json.dumps({"candidates": [{"content": {"role": "model", "parts": [p]}, "index": 0, **more}], "modelVersion": "mock",
                "usageMetadata": {"promptTokenCount": 1100, "cachedContentTokenCount": 1000, "candidatesTokenCount": 12, "totalTokenCount": 1112}}).encode() + b"\r\n\r\n")
        try:
            for i, (word, rest) in enumerate(steps):
                if word == "HANG": await hang()
                elif word == "THINK": await part({"text": rest, "thought": True})
                elif word in ("CALL", "ALSO"):
                    name, _, args = rest.partition(" ")
                    own = name[0] == "."
                    await part({"functionCall": {"name": name[1:] if own else f"mcp_ark_{name}", "args": json.loads(args or "{}") | ({} if own else {"toolSummary": "A small thing"})}, "thoughtSignature": "bW9jaw=="})
                elif word == "SLOW":
                    for k in range(int(rest)): await part({"text": f"word{k} "}); await asyncio.sleep(0.1)
                else:
                    for t in ["x" * int(rest)] if word == "BIG" else pieces(rest): await part({"text": t})
            await part({"text": ""}, finishReason="STOP")
        except ConnectionResetError: pass
        return r
