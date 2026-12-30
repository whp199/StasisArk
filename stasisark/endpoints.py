"""Talking to whatever serves a mind: LM Studio, Basalt, llama-server, OpenRouter.

They all say they speak the same language and each has an accent. The accents stay in here:
the loop reads one clean stream, the reactor asks what is loaded, and nobody else needs to
know whose server it is.
"""

from __future__ import annotations

import ast
import asyncio
import html
import json
import logging
import math
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Callable, Iterator
from urllib.parse import unquote

import aiohttp

from .config import Endpoint, Mind
from .reason import reason
from .store import day
from .words import by

log = logging.getLogger("ark.endpoints")
SERVERS = {"lmstudio": "LM Studio", "basalt": "Basalt", "openrouter": "OpenRouter", "openai": "Her server"}
LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
SWITCH = ["on", "off"]                  # what `Model.efforts` says for a mind that thinks or does not, with nothing in between
SAMPLING = ("temperature", "top_p", "top_k", "min_p", "seed", "repeat_penalty", "repetition_penalty", "frequency_penalty", "presence_penalty", "provider")
SILENCE = 240                           # seconds without a sign of life before we give up on an answer; long prompts take a while at home
LIST_KEPT = 6 * 3600                    # OpenRouter's list is long and changes slowly


@dataclass(slots=True)
class Health:
    ok: bool
    why: str = ""
    models: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Model:
    """What a server says about one of its minds. None and 0 mean that it did not say."""
    id: str
    loaded: bool = True
    state: str = ""                     # loading | failed | asleep, when it is more than loaded or not
    instance: str = ""                  # what to call it when talking to it or unloading it
    context: int = 0                    # tokens it holds; for one that is not loaded, the most it could
    longest: int = 0                    # tokens in one answer
    efforts: list[str] | None = None    # levels it accepts, or SWITCH; [] when there is nothing to choose
    thinks: bool | None = None          # what it does when it is not told
    sees: bool | None = None
    size_mb: int = 0
    prices: tuple[float, float, float] | None = None    # dollars for a token in, out, and in from the cache


class EndpointError(Exception):
    """Trouble at a server. `sentence` is safe to show."""

    def __init__(self, kind: str, sentence: str, retry_after: float | None = None):
        super().__init__(sentence)
        self.kind, self.sentence, self.retry_after = kind, sentence, retry_after     # down | busy | money | key | full | refused | model


class _AtOnce(Exception):
    """An error before the first word, in a stream that began with 200: a status and what was said. OpenRouter often greets before it knows."""


class Endpoints:
    def __init__(self, ark):
        self.ark = ark
        self._health: dict[str, tuple[float, Health]] = {}
        self._list: tuple[float, list[Model]] = (0, [])         # OpenRouter's
        self._habits: dict[tuple[str, str], set[str]] = {}      # what a server turned out not to like
        self._lazy: dict[str, bool] = {}                        # does it load by itself what a chat asks for? Then it is Ollama
        self._day, self._usd = "", 0.0

    # ---- who is there -----------------------------------------------------------
    def endpoint(self, id: str | None) -> Endpoint:
        e = self.ark.config.endpoints.get(id or "")
        if not e: raise EndpointError("model", f"The address \"{id}\" is not in the settings.")
        return e

    async def check(self, endpoint_id: str) -> Health:
        """Is anybody there? Asked often, so an answer is good for five seconds."""
        at, known = self._health.get(endpoint_id, (0, None))
        if known and time.time() - at < 5: return known
        try:
            e = self.endpoint(endpoint_id)
            if e.kind == "openrouter":
                if not e.key(): raise EndpointError("key", "OpenRouter needs a key. The bridge has a place for it.")
                known, rows = await asyncio.gather(self._get(e, f"{e.url}/key", 1.5), self.models(endpoint_id, 1.5), return_exceptions=True)
                if isinstance(known, Exception): raise known
                h = Health(True, "", [m.id for m in rows] if isinstance(rows, list) else [])         # the list may take longer; it is there the next time
            else: h = Health(True, "", [m.id for m in await self.models(endpoint_id, 1.5)])
        except EndpointError as x: h = Health(False, x.sentence)
        self._health[endpoint_id] = (time.time(), h)
        return h

    async def models(self, endpoint_id: str, limit: float | None = None) -> list[Model]:
        """What the server has, and what of it is loaded right now."""
        e = self.endpoint(endpoint_id)
        if e.kind == "openrouter":
            if time.time() - self._list[0] > LIST_KEPT: self._list = (time.time(), [_openrouter(r) for r in await self._rows(e, f"{e.url}/models", "data", limit or 20)])
            return self._list[1]
        limit = limit or 4
        if e.kind == "lmstudio": return [_lmstudio(r) for r in await self._rows(e, f"{_root(e)}/api/v1/models", "models", limit) if r.get("type") == "llm"]
        rows = await self._rows(e, f"{e.url}/models", "data", limit)
        if e.kind == "basalt" and any(r.get("owned_by") != "basalt" for r in rows): raise _stranger(e)
        found = [_plain(r) for r in rows]
        if e.gpu and e.kind == "openai" and self._lazy.get(e.id, True) and not any("status" in r for r in rows): await self._on_the_card(e, found, limit)
        return found

    async def _on_the_card(self, e: Endpoint, found: list[Model], limit: float) -> None:
        """Ollama lists all that is on the disk and loads whatever a chat asks for. What it has on the card stands on a page of its own, which other servers do not have."""
        try: rows = (await self._get(e, f"{_root(e)}/api/ps", limit)).get("models")
        except EndpointError as x:
            if x.kind == "model": self._lazy[e.id] = False                      # no such page: whatever this is lists only what it has loaded
            return
        self._lazy[e.id] = isinstance(rows, list)
        if not self._lazy[e.id]: return
        on = {str(r.get("model") or r.get("name")).removesuffix(":latest"): r for r in rows if isinstance(r, dict)}
        for m in found: r = on.get(m.id.removesuffix(":latest")); m.loaded, m.context = r is not None, (r or {}).get("context_length") or 0

    async def _rows(self, e: Endpoint, url: str, key: str, limit: float) -> list[dict]:
        try: rows = (await self._get(e, url, limit)).get(key)
        except EndpointError as x: raise _stranger(e) if x.kind == "model" else x
        if not isinstance(rows, list): raise _stranger(e)
        return [r for r in rows if isinstance(r, dict)]

    async def about(self, mind: Mind) -> Model:
        """What her server says about her mind. Asked before every answer, because the captain may have put it away."""
        e, rows = self.endpoint(mind.endpoint), await self.models(mind.endpoint)
        want = mind.model.lower()
        m = next((m for m in rows if want in (m.id.lower(), m.instance.lower())), None) or next((m for m in rows if m.id.lower() == want.split(":")[0]), None)
        if not m and e.kind == "openai" and len(rows) == 1: m = rows[0]                 # one server, one model, whatever it is called
        if not m: raise EndpointError("model", f"{SERVERS[e.kind]} has no model called {mind.model}. Another one can be named for her in ark.toml, under crew: `model`, and `endpoint` for the server that has it.")
        if e.kind == "openai" and m.loaded: await self._props(e, m)
        return m

    async def _props(self, e: Endpoint, m: Model) -> None:
        """llama-server tells the rest on a page of its own. Others have no such page, and that is fine."""
        try: d = await self._get(e, f"{_root(e)}/props", 4, {"model": m.id})
        except EndpointError: return
        caps = d.get("chat_template_caps") or {}
        m.context = (d.get("default_generation_settings") or {}).get("n_ctx") or m.context
        m.sees = (d.get("modalities") or {}).get("vision", m.sees)
        if "reasoning_effort_levels" in caps: m.efforts = _levels(caps["reasoning_effort_levels"]) or SWITCH

    # ---- loading, for the reactor only --------------------------------------------
    async def load(self, endpoint_id: str, model: str, context: int = 0) -> str:
        """Put a model on the card and wait for it. Returns the name to unload it by."""
        e = self.endpoint(endpoint_id)
        root = _root(e)
        if e.kind == "lmstudio": return (await self._post(e, f"{root}/api/v1/models/load", {"model": model, "flash_attention": True, **({"context_length": context} if context else {})})).get("instance_id") or model
        if e.kind == "basalt": await self._post(e, f"{root}/v1/load", {"model": model}); return model
        if self._lazy.get(e.id): await self._post(e, f"{root}/api/generate", {"model": model, "stream": False}); return model         # no words: it only loads her
        await self._post(e, f"{root}/models/load", {"model": model})
        for _ in range(480):                    # llama-server says yes at once and loads afterwards
            m = next((m for m in await self.models(endpoint_id) if m.id == model), None)
            if m and m.loaded: return model
            if not m or m.state == "failed": break
            await asyncio.sleep(.5)
        raise EndpointError("model", f"{SERVERS[e.kind]} could not load {model}. Its own log says why.")

    async def unload(self, endpoint_id: str, instance: str) -> None:
        e = self.endpoint(endpoint_id)
        root = _root(e)
        if e.kind == "lmstudio": await self._post(e, f"{root}/api/v1/models/unload", {"instance_id": instance})
        elif self._lazy.get(e.id): await self._post(e, f"{root}/api/generate", {"model": instance, "keep_alive": 0})
        else: await self._post(e, f"{root}/v1/unload" if e.kind == "basalt" else f"{root}/models/unload", {"model": instance})

    # ---- plain requests -------------------------------------------------------------
    def _headers(self, e: Endpoint) -> dict[str, str]:
        key = e.key()
        return {"Authorization": f"Bearer {key}"} if key else {}

    async def _get(self, e: Endpoint, url: str, limit: float, params: dict | None = None) -> dict:
        return await self._json(e, "GET", url, aiohttp.ClientTimeout(total=limit), params=params)

    async def _post(self, e: Endpoint, url: str, body: dict) -> dict:
        return await self._json(e, "POST", url, aiohttp.ClientTimeout(total=900, sock_connect=5), json=body)       # a cold disk may need minutes for a big mind

    async def _json(self, e: Endpoint, method: str, url: str, timeout: aiohttp.ClientTimeout, **kw) -> dict:
        with _polite(e):
            async with self.ark.http.request(method, url, headers=self._headers(e), timeout=timeout, allow_redirects=False, **kw) as r:
                body = await r.read()
                if r.status != 200: raise trouble(e, r.status, body, r.headers)
                d = _loads(body)
                if isinstance(d, dict) and d.get("error"): raise trouble(e, 500, body, r.headers)
                return d if isinstance(d, dict) else {}

    # ---- money --------------------------------------------------------------------
    def booked(self) -> float:
        """OpenRouter dollars in today's book. Whoever thinks in a company's own program pays that company, and nobody sleeps for it here."""
        st = self.ark.store; return st.spent()["usd"] - sum(st.spent(s.id)["usd"] for s in self.ark.seats.values() if s.file.mind.harness != "loop")

    async def spent_today(self) -> float:
        """OpenRouter dollars since midnight, with the turns that are still going on and not in the book yet."""
        if self._day != day(): self._day, self._usd = day(), 0.0
        self._usd = max(self._usd, self.booked())
        return self._usd

    # ---- the conversation -------------------------------------------------------------
    async def chat(self, mind: Mind, messages: list[dict], tools: list[dict], *, effort: str | None = None, max_tokens: int = 4096, session: str = "", meant: bool = False) -> AsyncIterator[dict]:
        """One answer, as pieces: text, thought, was_thought, call, shown, details, usage, end. `end` is the last one.
        `meant`: she was just asked about a call that looked like a quote, so if she writes it again, it is hers."""
        e = self.endpoint(mind.endpoint)
        if e.kind == "openrouter":
            if not e.key(): raise EndpointError("key", "She needs an OpenRouter key. The bridge has a place for it.")
            if await self.spent_today() >= float(self.ark.config["openrouter_daily_usd"]): raise EndpointError("money", "Today's OpenRouter money is spent. She sleeps until tomorrow.", _until_midnight())
        about = await self.about(mind)
        known = self._habits.setdefault((e.id, about.id), {"aside"} if e.kind == "openrouter" else set())          # how we ask her server, see `_dislikes`
        if about.sees is False: known.add("blind")
        new: dict[str, bool] = {}                                           # found out in here, and whether the server had said so
        while True:
            habits, begun = {*known, *new}, False
            body = {"model": about.instance or about.id if e.kind != "openrouter" else mind.model, "messages": _fit(messages, habits, e.kind), "max_tokens": max_tokens}
            if tools: body["tools"] = tools
            if "whole" not in habits: body |= {"stream": True, "stream_options": {"include_usage": True}}
            body |= _thinking(e.kind, about, effort, habits)
            body |= {k: mind.options[k] for k in SAMPLING if k in mind.options}
            headers = self._headers(e)
            if session and e.kind == "openrouter": body["session_id"] = session
            if session and e.kind == "basalt": headers["x-session-id"] = session
            with _polite(e):
                async with self.ark.http.post(f"{e.url}/chat/completions", json=body, headers=headers, allow_redirects=False,
                                              timeout=aiohttp.ClientTimeout(total=None, sock_connect=8, sock_read=SILENCE)) as r:
                    status = r.status
                    if status == 200:
                        try:
                            async for piece in self._answer(e, about, r, messages, tools, meant):
                                if not begun: begun = True; _learn(known, new, body)
                                yield piece
                            return
                        except _AtOnce as no: status, raw = no.args
                    else: raw = await r.read()
                    x = trouble(e, status, raw, r.headers, messages)
                    little = "awake" in habits and "plain" not in habits and level(effort, about.efforts) in ("none", "off")
                    if status not in (400, 404, 415, 422) or x.kind == "full" or not (habit := (said := _dislikes(raw, body, habits)) or _guess(raw, body, little)): raise x
            log.info("%s at %s did not take that. Once more: %s", about.id, e.id, habit)
            new[habit] = bool(said)

    async def _answer(self, e: Endpoint, about: Model, r: aiohttp.ClientResponse, messages: list[dict], tools: list[dict], meant: bool) -> AsyncIterator[dict]:
        sieve, end, usage, wrote, now = Sieve(tools, () if meant else messages), "", None, 0, []
        async for d in _chunks(r):
            if err := d.get("error") or next((c["error"] for c in map(_table, d.get("choices") or []) if c.get("error")), None):
                code, raw = _table(err).get("code"), json.dumps({"error": err}).encode()
                if wrote or sieve.buf.strip(): raise trouble(e, code if isinstance(code, int) else 500, raw, r.headers, [*messages, "".join(now) + sieve.buf])
                raise _AtOnce(code if isinstance(code, int) else int(code) if re.fullmatch(r"[1-5]\d\d", str(code)) else 400 if code == "invalid_request_error" else 500, raw)
            if d.get("done") is True: end = end or "stop"; continue                        # not every server says how it ended
            usage = _table(d.get("usage")) or usage
            for choice in map(_table, d.get("choices") or []):
                delta = _table(choice.get("delta") or choice.get("message"))
                for piece in _pieces(delta, sieve):
                    wrote += len(str(piece)); now.append(piece.get("text") or piece.get("thought") or _table(piece.get("call")).get("args") or ""); yield piece
                end = choice.get("finish_reason") or end
        if not end: raise EndpointError("down", f"The line to {SERVERS[e.kind]} broke in the middle of a sentence.")
        for piece in sieve.finish(): yield piece
        yield {"usage": self._count(e, about, usage, messages, tools, wrote)}
        yield {"end": end}

    def _count(self, e: Endpoint, about: Model, u: dict | None, messages: list[dict], tools: list[dict], wrote: int) -> dict:
        """What an answer took. If the server kept quiet about it, a careful guess."""
        u = u or {"prompt_tokens": size(messages, tools) * 2 // 7, "completion_tokens": wrote * 2 // 7}
        n_in, n_out, cached = _count(u.get("prompt_tokens")), _count(u.get("completion_tokens")), _count(_table(u.get("prompt_tokens_details")).get("cached_tokens"))
        usd = 0.0
        if e.kind == "openrouter":
            i, o, c = about.prices or (0, 0, 0)
            usd = float(u["cost"]) if isinstance(u.get("cost"), (int, float)) and 0 <= u["cost"] < 1e6 else (n_in - cached) * i + cached * c + n_out * o
            if self._day != day(): self._day, self._usd = day(), 0.0
            self._usd += usd
        return {"in": n_in, "out": n_out, "cached": cached, "usd": usd}

    def cut_short(self, mind: Mind, about: Model, messages: list[dict], tools: list[dict], wrote: int) -> dict:
        """The usage of an answer we stopped listening to: nobody sends the bill for those, but it still counts."""
        return self._count(self.endpoint(mind.endpoint), about, None, messages, tools, wrote)


# ---- what each server's list looks like ----------------------------------------------
def _root(e: Endpoint) -> str: return e.url.rstrip("/").removesuffix("/v1")


def _stranger(e: Endpoint) -> EndpointError:
    return EndpointError("refused", f"What answers at {_root(e)} is not {SERVERS[e.kind]}, or a version the ship does not know. Close it, or put another address into the settings.")


def _levels(names: Any) -> list[str]:
    """Thinking levels from lowest to highest, under one spelling."""
    said = {{"off": "none", "disabled": "none"}.get(str(n).lower(), str(n).lower()) for n in names or []}
    found = [l for l in LEVELS if l in said]
    return found if found not in ([], ["none"]) else SWITCH if "none" in said and said & {"on", "enabled"} else []


def _lmstudio(r: dict) -> Model:
    """It says nothing about thinking for files it has no settings for, Gemma among them. She thinks all the same, and "none" is what stops her."""
    caps, up = r.get("capabilities") or {}, r.get("loaded_instances") or []
    think = caps.get("reasoning") or {}
    return Model(r.get("key", ""), loaded=bool(up), instance=up[0].get("id", "") if up else "", context=((up[0].get("config") or {}).get("context_length") if up else r.get("max_context_length")) or 0, sees=caps.get("vision"),
                 efforts=_levels(think.get("allowed_options")) if think else SWITCH, thinks={"on": True, "off": False}.get(think.get("default", "")), size_mb=(r.get("size_bytes") or 0) >> 20)


def _plain(r: dict) -> Model:
    """Basalt, llama-server and most others. Basalt offers a mind without levels only "none": Gemma thinks unless she is told not to."""
    value, meta, inputs = (r.get("status") or {}).get("value", "loaded"), r.get("meta") or {}, (r.get("architecture") or {}).get("input_modalities")
    if (r.get("status") or {}).get("failed"): value = "failed"
    if r.get("asleep") or value == "sleeping": value = "asleep"
    think = r.get("reasoning") or {}
    return Model(r.get("id", ""), loaded=value == "loaded", state="" if value in ("loaded", "unloaded") else value, instance=r.get("id", ""), context=meta.get("n_ctx") or r.get("context_length") or r.get("max_model_len") or 0,
                 efforts=_levels(think["supported_efforts"]) or SWITCH if think.get("supported_efforts") else None, sees="image" in inputs if inputs else None, size_mb=(meta.get("size") or 0) >> 20)


def _openrouter(r: dict) -> Model:
    top, think, price = r.get("top_provider") or {}, r.get("reasoning"), r.get("pricing") or {}
    p_in, p_out = float(price.get("prompt") or 0), float(price.get("completion") or 0)
    efforts = [] if think is None else _levels(think["supported_efforts"]) if think.get("supported_efforts") else [] if think.get("mandatory") else SWITCH
    return Model(r.get("id", ""), instance=r.get("id", ""), context=top.get("context_length") or r.get("context_length") or 0, longest=top.get("max_completion_tokens") or 0, efforts=efforts, thinks=(think or {}).get("default_enabled"),
                 sees="image" in ((r.get("architecture") or {}).get("input_modalities") or []), prices=(p_in, p_out, float(price.get("input_cache_read") or p_in)))


# ---- how to ask ------------------------------------------------------------------------
def level(want: str | None, offered: list[str] | None) -> str | None:
    """The thinking she can really have. Never more than was asked for if there is less on offer, because more costs
    time and money. A mind that has only a switch keeps it off for `low`: a short thought is not on offer there."""
    if want is None or offered == []: return None
    want = want.lower()
    if offered is None: return want
    if offered == SWITCH: return "off" if want in ("none", "off", "minimal", "low") else "on"
    at = LEVELS.index(want if want in LEVELS else "low")
    return next((l for l in reversed(LEVELS[:at + 1]) if l in offered), None) or next(l for l in LEVELS if l in offered)


def _thinking(kind: str, about: Model, want: str | None, habits: set[str]) -> dict:
    got = level(want, about.efforts)
    if got in ("none", "off") and "awake" in habits: got = "low"
    if got is None or "plain" in habits: return {}
    if kind == "openrouter": return {"reasoning": {"enabled": got == "on"} if got in SWITCH else {"effort": got}}
    if got == "on": return {} if about.thinks is not False else {"reasoning_effort": "high"}
    return {"reasoning_effort": "none" if got == "off" else got}


def _fit(messages: list[dict], habits: set[str], kind: str) -> list[dict]:
    """The same conversation in the form this server takes."""
    out: list[dict] = []
    waiting: list[dict] = []                    # pictures from tools, to be shown right after them
    def hand_over():
        if waiting: _add_user(out, [{"type": "text", "text": "(What you just looked at:)"}, *waiting], habits); waiting.clear()
    for m in messages:
        m = dict(m)
        if m["role"] in ("user", "tool"): m["content"] = _tame(m["content"]) if isinstance(m["content"], str) else [{**p, "text": _tame(p["text"])} if p["type"] == "text" else p for p in m["content"]]
        if m["role"] != "tool": hand_over()
        if m["role"] == "assistant":
            thought, details = m.pop("reasoning_content", None), m.pop("reasoning_details", None)
            if kind == "openrouter": m |= {"reasoning_details": details} if details else {"reasoning": thought} if thought else {}
            elif thought: m["reasoning_content"] = thought
        elif isinstance(m.get("content"), list):
            if "blind" in habits: m["content"] = _words(m["content"]) + "\n(There is a picture here, but your eyes cannot open it.)"
            elif m["role"] == "tool" and "aside" in habits:
                waiting += [p for p in m["content"] if p["type"] != "text"]
                m["content"] = _words(m["content"])
        if m["role"] == "user": _add_user(out, m["content"], habits)
        else: out.append(m)
    hand_over()
    return out


def _add_user(out: list[dict], content: str | list[dict], habits: set[str]) -> None:
    """Somebody speaks. Two in a row become one message, and where a tool must be followed by her own words it goes in with the tool's."""
    before = out[-1] if out else None
    if before and (before["role"] == "user" or (before["role"] == "tool" and "inside" in habits)):
        if isinstance(content, str) and isinstance(before["content"], str): before["content"] += "\n\n" + content; return
        if before["role"] == "tool" and "aside" in habits: before["content"] += "\n\n" + _words(content); return      # nowhere left for the picture
        parts = lambda c: [{"type": "text", "text": c}] if isinstance(c, str) else c
        before["content"] = [*parts(before["content"]), *parts(content)]
    else: out.append({"role": "user", "content": content})


# With these a model family tells one speaker from the next. A local server takes them for real wherever they stand, also in the middle of a stranger's page, so in all she hears and reads they are broken by a space.
_TURNS = re.compile(r"<(?=\|[^\s<>]{1,40}>|/?[a-z_]{1,40}\|>|(?:start|end)_of_(?:turn|text)>|/?(?:think|tool_call|tool_response|bos|eos)>|｜)|\[(?=/?(?:INST|SYSTEM_PROMPT|(?:END_)?TOOL_[A-Z]+|AVAILABLE_TOOLS|THINK)\])")


def _tame(text: str) -> str: return _TURNS.sub(lambda m: m[0] + " ", text)


def _words(content: list[dict]) -> str: return "\n".join(p["text"] for p in content if p["type"] == "text")


THINKING = r"reasoning|effort|thinking"
UNSAID = re.compile(r"\s*provider returned (?:an )?error\W*", re.I)          # what OpenRouter says when somebody behind it refused


def _off(body: dict) -> bool:
    """Is OpenRouter asked to keep her from thinking at all?"""
    r = _table(body.get("reasoning")); return r.get("effort") == "none" or r.get("enabled") is False


def _guess(raw: bytes, body: dict, little: bool) -> str | None:
    """Somebody behind OpenRouter refused. Its list can be older than their rules: Mistral Large 4 has not been able to stop thinking since October 2026, and was
    still offered like that at Christmas. So we ask for a little thinking instead of none. If that was refused as well (`little`), or if they say nothing at all or
    that it is about thinking, we say not a word about it. Their own words decide nothing else, because some repeat what was written in the conversation."""
    if little: return "plain"
    said, err = _message(raw); why = _behind(err.get("metadata"))
    if "reasoning" not in body or not UNSAID.fullmatch(said): return None
    return "awake" if _off(body) else "plain" if not why or re.search(THINKING, why, re.I) else None


def _learn(known: set[str], new: dict[str, bool], body: dict) -> None:
    """An answer has begun. What the server had named itself is left out from now on. A guess is kept when it has helped twice, but never if the same was taken from her at any time: then the refusal had passed by itself."""
    if "plain" in new: new.pop("awake", None)                                       # a little thinking was refused too
    took = {"awake", "plain"} if _off(body) else {"plain"} if "reasoning" in body else set()
    known -= {h for h in took if f"{h}." not in known}; known |= {f"{h}!" for h in took}          # also what two others have found out while this answer was on its way
    for h, said in new.items(): known |= {h, f"{h}."} if said else {h if f"{h}?" in known and f"{h}!" not in known else f"{h}?"}


def _dislikes(raw: bytes, body: dict, habits: set[str]) -> str | None:
    """A request was refused. Which of the things that not every server knows was it? From then on we ask for the `whole` answer at once, keep her thinking
    `awake` (a little instead of none), are `plain` (not a word about thinking), put a tool's pictures `aside`, put what is said after a tool's result `inside` it, or treat her as `blind`."""
    said = _message(raw)[0].lower()
    msgs = body["messages"]
    pictures = any(isinstance(m.get("content"), list) for m in msgs)
    tool_pictures = any(m["role"] == "tool" and isinstance(m["content"], list) for m in msgs)
    after_tool = any(a["role"] == "tool" and b["role"] == "user" for a, b in zip(msgs, msgs[1:]))
    for habit, fits, about in (
        ("whole", "stream" in body, r"\bstream"),
        ("awake", _off(body), THINKING),
        ("plain", "reasoning" in body or "reasoning_effort" in body, THINKING),
        ("aside", tool_pictures, r"image|content|multimodal|media|tool"),
        ("inside", after_tool, r"\brole|alternat"),
        ("blind", pictures, r"(image|vision|multimodal|media).{0,60}(support|accept|allow|enable|mmproj)|(support|accept|allow).{0,60}(image|vision|multimodal|media)")):
        if habit == "blind" and re.search(r"format|mime|png|jpe?g|dimension|pixel|\bsize|larger|too (?:many|large|big)|at most|valid image", said): continue        # it is this picture that it does not take, and not every picture
        if fits and habit not in habits and re.search(about, said): return habit
    return None


def size(messages: list[dict], tools: list[dict] = ()) -> int:
    """How long a conversation is in letters. A picture counts like a page of text."""
    def one(c) -> int: return len(c) if isinstance(c, str) else sum(len(p["text"]) if p["type"] == "text" else 3500 for p in c or [])
    return sum(20 + one(m.get("content")) + len(m.get("reasoning_content") or "") + (len(json.dumps(m["tool_calls"])) if m.get("tool_calls") else 0) for m in messages) + (len(json.dumps(tools)) if tools else 0)


# ---- what comes back ---------------------------------------------------------------------
async def _chunks(r: aiohttp.ClientResponse) -> AsyncIterator[dict]:
    """The events of a stream, or the one answer of a server that does not stream."""
    if "event-stream" not in r.headers.get("Content-Type", ""):
        d = _loads(await r.read())
        yield d if isinstance(d, dict) else {}
        return
    rest = b""
    async for some in r.content.iter_any():             # by hand, because aiohttp's own lines end at 64 KB
        *lines, rest = (rest + some).split(b"\n")
        for line in lines:
            if not line.startswith(b"data:"): continue
            if line[5:].strip() == b"[DONE]": yield {"done": True}; return
            if isinstance(d := _loads(line[5:]), dict): yield d
    if rest.startswith(b"data:") and isinstance(d := _loads(rest[5:]), dict): yield d            # the last line of some servers has no end. Half a line is no JSON


def _loads(raw: bytes) -> Any:
    try: return json.loads(raw.decode("utf-8", "replace"))
    except (ValueError, RecursionError): return None


def _table(x: Any) -> dict: return x if isinstance(x, dict) else {}
def _said(x: Any) -> str: return x if isinstance(x, str) else "".join(_said(_table(p).get("text")) for p in x) if isinstance(x, list) else ""


def _count(x: Any) -> int:
    """What a server gives for a number. Not every one of them counts."""
    try: return max(0, int(x or 0))
    except (TypeError, ValueError, OverflowError): return 0


def _pieces(delta: dict, sieve: "Sieve") -> Iterator[dict]:
    thought = delta.get("reasoning_content") or delta.get("reasoning")
    details = [d for d in delta.get("reasoning_details") or [] if isinstance(d, dict)]
    if not thought and details: thought = "".join(d.get("text") or d.get("summary") or "" for d in details)
    if isinstance(text := delta.get("content"), list):          # in parts, like Mistral's own server
        thought, text = thought or "".join(_said(p.get("thinking")) for p in map(_table, text)), "".join(_said(p.get("text")) for p in map(_table, text))
    if isinstance(thought, str) and thought: yield {"thought": thought}
    if details: yield {"details": details}
    if isinstance(text, str) and text: yield from sieve.feed(text)
    for n, c in enumerate(map(_table, delta.get("tool_calls") or [])):
        f = _table(c.get("function")); args = f.get("arguments")
        yield {"call": {"index": c["index"] if isinstance(c.get("index"), int) else n, "id": c.get("id"), "name": f.get("name"), "args": args if isinstance(args, str) or args is None else json.dumps(args)}}


# ---- what a server left lying in the text ---------------------------------------------------
THOUGHTS = {"<think>": "</think>", "<thinking>": "</thinking>", "<thought>": "</thought>", "<reasoning>": "</reasoning>", "[THINK]": "[/THINK]",
            "<|channel>thought": "<channel|>", "<|thought|>": "<|/thought|>", "<compaction>": "</compaction>", "<compact_summary>": "</compact_summary>",
            "<conversation_summary>": "</conversation_summary>", "<session_summary>": "</session_summary>", "<context_summary>": "</context_summary>"}
_THOUGHT_TAG = re.compile("|".join(re.escape(m) for m in sorted((*THOUGHTS, *THOUGHTS.values()), key=len, reverse=True)))
_THOUGHT_OR_FENCE = re.compile("|".join([r"`{3,}", *(re.escape(m) for m in sorted((*THOUGHTS, *THOUGHTS.values()), key=len, reverse=True))]))
CALLS = ("<tool_call>", "<|tool_call>", "<function=", "<function_calls>", "<invoke name=", "<atem:function_calls>", "<atem:invoke ", "<minimax:tool_call>", "<｜DSML｜", "[TOOL_REQUEST]", "[TOOL_CALLS]",
         "<|tool_calls_section_begin|>", "<|tool_call_section_begin|>", "<|tool_call_begin|>", "<｜tool▁calls▁begin｜>", "<｜tool▁call▁begin｜>", "<|python_tag|>", "<|tool_call|>", "<tool_calls>", "```", "\n{\"")
CRUMBS = ("<|im_end|>", "<|im_start|>assistant", "<|im_start|>", "<|eot|>", "<|eom|>", "<|eot_id|>", "<turn|>", "<end_of_turn>", "<|end_of_text|>", "<|endoftext|>", "<|start|>assistant to=user<|message|>", "</s>",
          "<|eom_id|>", "<|observation|>", "<|user|>", "<｜end▁of▁sentence｜>", "[e~[")
TAILS = tuple(b + t for t in ("<tool_call|>", "</tool_call>", "</function>", "</function_calls>", "</tool_calls>", "</minimax:tool_call>", "<|tool_call_end|>", "<|tool_calls_section_end|>", "<｜tool▁call▁end｜>", "<｜tool▁calls▁end｜>") for b in ("}}", "}", ""))          # the end of a call that the server has already taken out


class Sieve:
    """Sorts a stream of text into words, thoughts and tool calls, for servers that leave that to us.
    A tag may arrive in pieces, so the end of the text waits here until it is clear what it is."""

    def __init__(self, tools: list[dict], read: list[dict] = ()):
        self.read = read                                                         # the conversation so far
        self.shapes = {t["function"]["name"]: (t["function"].get("parameters") or {}).get("properties") or {} for t in tools}
        self.marks = [*THOUGHTS, *THOUGHTS.values(), *CALLS, *CRUMBS, *TAILS, *(f"\n{n}(" for n in self.shapes)]
        self.find = re.compile("|".join(re.escape(m) for m in sorted(self.marks, key=len, reverse=True)))
        self.buf, self.until, self.held, self.first = "\n", "", False, True      # as if a line had just begun

    def feed(self, text: str) -> Iterator[dict]:
        self.buf += text
        while self.buf and not self.held:
            if self.until:
                i = self.buf.find(self.until)
                keep = _maybe(self.buf, [self.until]) if i < 0 else 0
                now, self.buf = (self.buf[:len(self.buf) - keep], self.buf[len(self.buf) - keep:]) if i < 0 else (self.buf[:i], self.buf[i + len(self.until):])
                if now: yield {"thought": now}
                if i < 0: return
                self.until = ""; continue
            m = self.find.search(self.buf)
            i = m.start() if m else len(self.buf) - _maybe(self.buf, self.marks)
            now, self.buf = self.buf[:i], self.buf[i:]
            yield from self._say(now)
            if not m: return
            if m[0] in THOUGHTS: self.until = THOUGHTS[m[0]]
            elif m[0] in THOUGHTS.values(): yield {"was_thought": True}
            elif m[0] not in CRUMBS + TAILS: self.held = True; return              # a call, or something that looks like one: wait for the end
            self.buf = self.buf[len(m[0]):]

    def _say(self, text: str) -> Iterator[dict]:
        if self.first and text: text, self.first = text.removeprefix("\n"), False
        if text: yield {"text": text}

    def _strip_thoughts(self, rest: str) -> tuple[str, list[dict]]:
        """Strip any thought or compaction blocks outside closed fenced code blocks after `self.held` paused live scanning."""
        if not _THOUGHT_TAG.search(rest): return rest, []
        out, clean, pos = [], "", 0
        while m := _THOUGHT_OR_FENCE.search(rest, pos):
            tag = m[0]
            if tag.startswith("`"):
                end = rest.find(tag, m.end())
                if end >= 0:
                    clean += rest[pos:end + len(tag)]
                    pos = end + len(tag)
                else:
                    clean += rest[pos:m.end()]
                    pos = m.end()
                continue
            if tag in THOUGHTS:
                clean += rest[pos:m.start()]
                close = THOUGHTS[tag]
                j = rest.find(close, m.end())
                if j < 0:
                    if rest[m.end():]: out.append({"thought": rest[m.end():]})
                    pos = len(rest)
                    break
                if j > m.end(): out.append({"thought": rest[m.end():j]})
                pos = j + len(close)
            else:
                before = clean + rest[pos:m.start()]; clean = ""
                if self.first: before, self.first = before.removeprefix("\n"), False
                out.append({"was_thought": True})
                if before: out.append({"thought": before})
                pos = m.end()
        clean += rest[pos:]
        return clean, out

    def finish(self) -> Iterator[dict]:
        rest, self.buf = self.buf, ""
        while c := next((c for c in CRUMBS if rest.rstrip().endswith(c)), ""): rest = rest.rstrip().removesuffix(c)
        if self.until: yield {"thought": rest}; return
        if self.held:
            rest, thoughts = self._strip_thoughts(rest)
            yield from thoughts
            while c := next((c for c in CRUMBS if rest.rstrip().endswith(c)), ""): rest = rest.rstrip().removesuffix(c)
        calls, left, more = _written(rest, self.shapes, _given(self.read)) if self.held else ([], rest, None)
        if more is not None: yield {"shown": calls[0][0], "before": more}
        if more is not None or not calls: calls, left = [], rest
        yield from self._say(left)
        for n, (name, args) in enumerate(calls): yield {"call": {"index": 1000 + n, "id": None, "name": name, "args": json.dumps(args, ensure_ascii=False)}}


def _maybe(text: str, marks: list[str]) -> int:
    """How many letters at the end could be the beginning of a mark."""
    longest = max(map(len, marks))
    for n in range(min(longest - 1, len(text)), 0, -1):
        if any(m.startswith(text[-n:]) for m in marks): return n
    return 0


_PRE = r"(?:atem:|｜DSML｜)?"
_XML = [(re.compile(r"<function=([^>\s]+)>(.*?)(?:</function>|(?=<function=)|\Z)", re.S), re.compile(r"<parameter=([^>\s]+)>\n?(.*?)\n?(?:</parameter>|(?=<parameter=)|\Z)", re.S)),
        (re.compile(rf"<{_PRE}invoke\b[^>]*?name=\"([^\"]+)\"[^>]*>(.*?)(?:</{_PRE}invoke>|\Z)", re.S), re.compile(rf"<{_PRE}parameter\b[^>]*?name=\"([^\"]+)\"[^>]*>(.*?)</{_PRE}parameter>", re.S)),
        (re.compile(r"<tool_call>\s*([\w.:-]+)\s*((?:<arg_key>.*?)?)(?:</tool_call>|\Z)", re.S), re.compile(r"<arg_key>\s*(.*?)\s*</arg_key>\s*<arg_value>(.*?)</arg_value>", re.S))]
_JSON = [re.compile(r"<\|tool_call_begin\|>\s*([\w.:-]+)\s*<\|tool_call_argument_begin\|>\s*(.*?)\s*(?:<\|tool_call_end\|>|\Z)", re.S),
         re.compile(r"<｜tool▁call▁begin｜>(?:function<｜tool▁sep｜>)?([\w.:-]+)(?:<｜tool▁sep｜>)?\s*(?:```json)?\s*(.*?)\s*(?:```)?\s*(?:<｜tool▁call▁end｜>|\Z)", re.S),
         re.compile(r"\[TOOL_CALLS\]\s*([\w.:-]+)\s*(?:\[CALL_ID\][^\[]*)?(?:\[ARGS\])?\s*(\{.*?\})\s*(?=\[TOOL_CALLS\]|\Z)", re.S)]
_WRAP = re.compile(rf"</?tool_call>|</?{_PRE}(?:function_calls|tool_calls)>|</?minimax:tool_call>|\[/?(?:END_)?TOOL_(?:REQUEST|CALLS|RESULT)\]|<\|?/?tool_call\|?>|<\|python_tag\|>|<\|tool_calls?_section_(?:begin|end)\|>|<｜tool▁calls▁(?:begin|end)｜>|```(?:json|tool_code|tool_call|python)?")


HERE = "\x00"                          # stands where a call was taken out


def _given(messages: list[dict]) -> str:
    """All that others gave her to read, without its spaces."""
    parts = (p for m in messages if m["role"] in ("user", "tool") for p in ([{"type": "text", "text": m["content"]}] if isinstance(m["content"], str) else m["content"]))
    return "".join("".join(p["text"].split()) for p in parts if p["type"] == "text")


def find_calls(text: str, shapes: dict[str, dict], given: str = "") -> tuple[list[tuple[str, dict]], str]:
    """Every tool call somebody wrote out by hand, whichever family taught her the spelling, and the words around them.
    Whoever calls stops there and waits for the answer; with more words after it she is only showing it to somebody."""
    calls, left, more = _written(text, shapes, given)
    return ([], text) if more is not None or not calls else (calls, left)


def _written(text: str, shapes: dict[str, dict], given: str) -> tuple[list[tuple[str, dict]], str, str | None]:
    """The calls in a text, the words around them, and, if it is not clear whether she means them, the words before the first: she went on
    after the last one, or it stands like that in what she was `given` to read. If both is true it is only a quote, and no call at all.
    Loose spellings (plain JSON, a line of code) count only for tools she really has."""
    calls: list[tuple[int, str, dict]] = []; quoted: list[tuple[int, int, str]] = []
    def read(words: str, at: int, name: str) -> bool:
        if "".join(words.split()) not in given: return False
        quoted.append((at, at + len(words), name)); return True
    def take(m: re.Match, name: str, args: dict | None) -> str:
        if args is None or read(m[0], m.start(), name): return m[0]
        calls.append((m.start(), name, args)); return HERE
    left = text
    for whole, each in _XML:
        def xml(m, each=each):
            name = clean_name(m[1], shapes)
            return take(m, name, {k: _value(v, shapes.get(name, {}).get(k)) for k, v in each.findall(m[2])})
        left = whole.sub(xml, left)
    for whole in _JSON: left = whole.sub(lambda m: take(m, clean_name(m[1], shapes), mend(m[2])), left)
    at, gemma = 0, re.compile(r"call:([\w.:-]+)\{")                          # Gemma's own spelling
    while m := gemma.search(left, at):
        args, end = _gemma(left, m.end() - 1); at = m.start() + 1
        if not read(left[m.start():end], m.start(), clean_name(m[1], shapes)): calls.append((m.start(), clean_name(m[1], shapes), args)); left = left[:m.start()] + HERE + left[end:]
    left = _json_calls(left, shapes, calls, read)
    for m in reversed(list(re.finditer(rf"(?:^|\n)[ \t]*(print\()?({'|'.join(map(re.escape, shapes)) or '$^'})\(", left)) if not calls else []):
        end = _closing(left, m.end() - 1, "(", ")")
        if (args := _code(left[m.start(2):end], list(shapes[m[2]]))) is not None and not read(left[m.start(2):end], m.start(2), m[2]): calls.append((m.start(), m[2], args)); left = left[:m.start()] + HERE + left[end + bool(m[1]):]
    calls.sort(key=lambda c: c[0])
    tidy = lambda words: _WRAP.sub("", words).replace(HERE, "").strip()
    def goes_on(words: str) -> bool:
        for c in CRUMBS: words = words.replace(c, "")
        return bool(re.search(r"\w", tidy(words)))
    if calls: return [(n, a) for _, n, a in calls], tidy(left), tidy(left.partition(HERE)[0]) if goes_on(left.rpartition(HERE)[2]) else None
    if not quoted or goes_on(text[max(end for _, end, _ in quoted):]): return [], text, None
    return [(quoted[0][2], {})], text, tidy(text[:min(at for at, _, _ in quoted)])


def _json_calls(text: str, shapes: dict[str, dict], calls: list, read: Callable[[str, int, str], bool]) -> str:
    """{"name": ..., "arguments": {...}}, alone, in a list or in a wrapper."""
    at = 0
    while (i := text.find("{", at)) >= 0:
        end = _closing(text, i)
        d = mend(text[i:end]) or {}
        d = d["function"] if isinstance(d.get("function"), dict) else d
        name = d.get("name") or d.get("tool") or d.get("tool_name") or d.get("function")
        args = next((d[k] for k in ("arguments", "parameters", "args", "input") if k in d), {} if set(d) <= {"name", "tool", "tool_name", "function", "type", "id"} else None)
        args = mend(args) if args is not None else None
        if isinstance(name, str) and args is not None and (clean_name(name, shapes) in shapes or "tool" in text[:i].lower()) and not read(text[i:end], i, clean_name(name, shapes)):
            calls.append((i, clean_name(name, shapes), args)); text = text[:i] + HERE + text[end:]; at = i + 1
        else: at = i + 1
    return re.sub(rf"\[[\s,{HERE}]*\]", HERE, text) if calls else text


def _closing(text: str, i: int, opens: str = "{[", closes: str = "}]") -> int:
    """Where the bracket opened at `i` ends; the end of the text if it never does."""
    depth, quoted, j = 0, "", i
    while j < len(text):
        c = text[j]
        if quoted:
            if c == "\\": j += 1
            elif c == quoted: quoted = ""
        elif c == "\"" or (c == "'" and not text[j - 1].isalnum()): quoted = c
        elif c in opens: depth += 1
        elif c in closes:
            depth -= 1
            if not depth: return j + 1
        j += 1
    return len(text)


def _value(text: str, shape: dict | None) -> Any:
    """A value from between two tags. It is a string unless the tool wants something else there."""
    if shape is None or shape.get("type") == "string": return text
    try: return json.loads(text)
    except ValueError: return text.strip()


def _gemma(text: str, i: int) -> tuple[Any, int]:
    """Gemma's argument notation from `i` on: {key:<|"|>words<|"|>,n:3,list:[..]}. Returns the value and where it ends."""
    quote = "<|\"|>"
    if text.startswith(quote, i):
        end = text.find(quote, i + len(quote))
        return (text[i + len(quote):end], end + len(quote)) if end >= 0 else (text[i + len(quote):], len(text))
    if text[i:i + 1] in ("{", "["):
        out, close, j = ({}, "}", i + 1) if text[i] == "{" else ([], "]", i + 1)
        while j < len(text) and text[j] != close:
            if text[j] in ", \n": j += 1; continue
            if close == "}":
                key, colon, _ = text[j:].partition(":")
                if not colon: return out, len(text)
                j += len(key) + 1; out[key.replace(quote, "").strip().strip("\"")], j = _gemma(text, j)
            else: item, j = _gemma(text, j); out.append(item)
        return out, min(j + 1, len(text))
    if text[i:i + 1] == "\"":
        try: v, n = json.JSONDecoder(strict=False).raw_decode(text[i:]); return v, i + n
        except ValueError: return text[i + 1:], len(text)
    word = re.match(r"[^,}\]]*", text[i:])[0]
    return {"true": True, "false": False, "null": None}.get(word.strip(), _number(word.strip())), i + len(word)


def _number(word: str) -> Any:
    try: return int(word)
    except ValueError:
        try: return float(word)
        except ValueError: return word


def _code(text: str, params: list[str]) -> dict | None:
    """say("hello") or say(text="hello"), read as Python and never run."""
    try:
        tree = ast.parse(text.strip(), mode="eval").body
        return _sane({**dict(zip(params, (ast.literal_eval(a) for a in tree.args))), **{k.arg: ast.literal_eval(k.value) for k in tree.keywords if k.arg}})
    except (SyntaxError, ValueError, AttributeError): return None


def clean_name(name: str, known) -> str:
    """'functions.say:0', 'mcp__ark__say' and 'Look-Around' are all somebody we know."""
    if name in known: return name
    bare = re.sub(r":\d+$", "", name.strip()).split("__")[-1].split(".")[-1].split("/")[-1]
    flat = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())
    return next((k for k in known if flat(k) == flat(bare)), bare)


def mend(text: Any) -> dict | None:
    """Tool arguments the way small models write them: fenced, quoted twice, in Python's spelling, or not quite closed.
    None if there is nothing to be made of it."""
    if isinstance(text, dict): return _sane(text)
    if text is None or (isinstance(text, str) and not text.strip()): return {}
    if isinstance(text, list): return _sane(text[0]) if len(text) == 1 and isinstance(text[0], dict) else None
    if not isinstance(text, str): return None
    s = re.sub(r"^```\w*\s*|\s*```$", "", text.strip())
    if not s.startswith(("{", "[", "\"")) and "{" in s: s = s[s.index("{"):]
    for attempt in (lambda: json.loads(s, strict=False), lambda: json.loads(_closed(s), strict=False), lambda: ast.literal_eval(s),
                    lambda: json.loads(re.sub(r"([{,]\s*)([A-Za-z_]\w*)\s*:", r'\1"\2":', _closed(s)), strict=False), lambda: json.JSONDecoder(strict=False).raw_decode(s)[0]):
        try: got = attempt()
        except (ValueError, SyntaxError, MemoryError, RecursionError, TypeError): continue
        if isinstance(got, dict): return _sane(got)
        if isinstance(got, (str, list)) and got != text: return mend(got)
    return None


def _sane(v: Any) -> Any:
    """Only what JSON can say: no NaN, no tuples, no names that are numbers."""
    if isinstance(v, dict): return {str(k): _sane(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)): return [_sane(x) for x in v]
    if isinstance(v, float) and not math.isfinite(v): return None
    return v if v is None or isinstance(v, (str, int, float)) else str(v)


def _closed(s: str) -> str:
    """Close what was left open and drop commas that lead nowhere."""
    out, stack, quoted, skip = [], [], False, False
    for c in s:
        if quoted:
            if skip: skip = False
            elif c == "\\": skip = True
            elif c == "\"": quoted = False
        elif c == "\"": quoted = True
        elif c in "{[": stack.append("}" if c == "{" else "]")
        elif c in "}]":
            while out and out[-1] in ", \n\t": out.pop()
            if stack: stack.pop()
        out.append(c)
    if quoted: out.append("\\\"" if skip else "\"")
    end = "".join(out).rstrip(", \n\t")
    if end.endswith(":"): end += "null"
    return end + "".join(reversed(stack))


# ---- when it goes wrong ----------------------------------------------------------------------
class _polite:
    """Turns what aiohttp throws into a sentence."""

    def __init__(self, e: Endpoint): self.e, self.name = e, SERVERS[e.kind]
    def __enter__(self): return self

    def __exit__(self, kind, x, tb):
        if x is None or isinstance(x, EndpointError): return
        if isinstance(x, aiohttp.ClientConnectorError): raise EndpointError("down", f"{self.name} is not running." if self.e.gpu else f"{self.name} cannot be reached. Is the network up?") from x
        if isinstance(x, (TimeoutError, asyncio.TimeoutError)): raise EndpointError("down", f"{self.name} did not answer in time.") from x
        if isinstance(x, aiohttp.InvalidURL): raise EndpointError("model", f"The address of {self.name} in the settings is not a web address.") from x
        if isinstance(x, (aiohttp.ClientError, OSError)): raise EndpointError("down", f"The line to {self.name} broke.") from x


def _message(raw: bytes) -> tuple[str, dict]:
    """The words and the details of an error, wherever the server put them."""
    d = _loads(raw)
    err = d.get("error", d) if isinstance(d, dict) else raw.decode("utf-8", "replace")
    if isinstance(err, dict): return str(err.get("message") or err.get("detail") or err), err
    return str(err), {}


def _behind(meta: Any) -> str:
    """What the company behind OpenRouter said. It lies beside OpenRouter's own words, if it is there at all."""
    return _spoken(_table(meta).get("raw")) or _spoken(_table(meta).get("provider_code"))


def _spoken(x: Any, deep: int = 0) -> str:
    """The words in an error of any shape, and where in the request it was. Never what else lies in there: some repeat the piece of the conversation they stumbled over."""
    if isinstance(x, str):
        if not isinstance(d := _loads(x.encode("utf-8", "replace")) if x.lstrip()[:1] in ("{", "[") else None, (dict, list)): return x.strip()
        x = d
    if deep > 5: return ""
    if isinstance(x, list): return "; ".join(filter(None, (_spoken(p, deep + 1) for p in x[:3])))
    if not isinstance(x, dict): return ""
    at = ".".join(map(str, x["loc"][:8])) if isinstance(x.get("loc"), list) else ""
    return ": ".join(filter(None, (at, next(filter(None, (_spoken(x.get(k), deep + 1) for k in ("message", "msg", "detail", "error"))), ""))))


def _texts(x: Any) -> Iterator[str]:
    todo = [x]                                  # not by calling itself: a list in a list in a list … can be deeper than Python goes
    while todo:
        x = todo.pop()
        if isinstance(x, str): yield x
        elif isinstance(x, (list, tuple)): todo += reversed(x)
        elif isinstance(x, dict):
            for k, v in reversed(x.items()):
                if k == "arguments" and isinstance(v, str): todo.append(_loads(v.encode("utf-8", "replace")))          # as she had said it, and as it was sent
                if k != "image_url": todo.append(v)


DENSE = "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u312f\u3400-\u9fff\uf900-\ufaff\uff66-\uff9f\U00020000-\U0003ffff"          # scripts without spaces
WORDS = re.compile(rf"[{DENSE}]|[^\W{DENSE}]+")


ESCAPED = re.compile(r"(?<!\\)(?:\\++(?:u([0-9a-fA-F]{4})|[nrt])|((?:\\++x[0-9a-fA-F]{2})++))")          # as JSON and Python write a letter


def _row(text: str) -> list[str]:
    """The words of a text, also as JSON, a web address, HTML or Python write them. In a script without spaces every letter counts as one."""
    def meant(m) -> str:
        if not m[2]: return chr(int(m[1], 16)) if m[1] else " "
        b = bytes.fromhex(re.sub(r"\\+x", "", m[2])); return b.decode(errors="ignore") or b.decode("latin-1")          # it may have been cut in the middle of a letter
    text = unquote(ESCAPED.sub(meant, text))
    return WORDS.findall(unicodedata.normalize("NFKC", html.unescape(html.unescape(text))).lower())


def _own(said: str, messages: list) -> str:
    """What may be repeated of an error: one line, and nothing of it if three words in a row stand in the conversation too, or a whole text of two. This is
    shown in the window and written in the log, and what a server stumbled over can be what she was just writing in her diary."""
    words = _row(short := reason(said)); n = min(3, len(words))
    if not n or not messages: return short
    texts = [_row(t) for t in _texts(messages)]; all, here = " ".join(w for t in texts for w in t), f" {' '.join(words)} "
    return "" if any(" ".join(words[i:i + n]) in all for i in range(len(words) - n + 1)) or any(len(t) == 2 and f" {t[0]} {t[1]} " in here for t in texts) else short


def trouble(e: Endpoint, status: int, raw: bytes, headers, messages: list[dict] = ()) -> EndpointError:
    """An error answer as one of our kinds, with a sentence that says what to do. `messages`: what she had asked with, so that nothing of it is repeated."""
    if len(key := e.key() or "") > 7: raw = raw.replace(key.encode(), "…".encode())          # some repeat that as well
    said, err = _message(raw)
    low, name, meta = said.lower(), SERVERS[e.kind], _table(err.get("metadata"))
    kind = f"{err.get('type', '')} {meta.get('error_type', '')} {err.get('code', '')}".lower()
    wait = _wait(headers) or _wait(_table(meta.get("headers")))
    short = _own(_behind(meta), messages) or said if e.kind == "openrouter" and UNSAID.fullmatch(said) else _own(said, messages) or "…"
    log.info("%s answered %s: %s", e.id, status, short)
    if "no lm runtime" in low: return EndpointError("model", "LM Studio has no engine that can run her mind. Close it with `lms daemon down`, open the LM Studio window and start its server there.")
    if "exceed_context" in kind or "context_length" in kind or (not re.search(r"max_tokens|(output|completion) tokens", low) or "context" in low) and re.search(r"context (length|size|window)|max.context|(prompt|input|conversation|messages?)\b.{0,30} too long|too many .{0,10}tokens|maximum .{0,20}tokens", low): return EndpointError("full", "The conversation is longer than her mind can hold.")
    if status == 401: return EndpointError("key", f"{name} does not accept the key. The bridge has a place for a new one.")
    if status == 402: return EndpointError("busy", f"{name} is still counting the last answers.", wait) if wait else EndpointError("money", f"The {name} account has no credit left for this. Add some there, or give her another mind.")
    if status == 403: return EndpointError("money", f"The {name} key has reached its own limit.") if re.search(r"budget|limit|quota", low) else EndpointError("refused", f"{name} did not want to pass that on.")
    if e.kind == "openrouter" and isinstance(who := meta.get("provider_name"), str) and 0 < len(who.split()) < 4 and len(who) < 40: name = f"{who} (through {name})"          # the key and the account above are OpenRouter's
    if why := re.search(r"did not (?:load|start): (.+)", said, re.S): return EndpointError("model", f"{name} could not load her mind: {_own(why[1], messages) or '…'}")
    if status == 404 or re.search(r"model .{0,80}(not found|does not exist|unknown|not available|failed to load)|(unknown|invalid|no such) model|not a valid model", low): return EndpointError("model", f"{name} cannot give her that mind: {short}")
    if status in (408, 409, 425, 429) or status >= 500:
        if wait and wait > 300: return EndpointError("busy", f"{name} asks her to wait until {by(time.time() + wait)}.", wait)
        return EndpointError("busy", f"{name} is too busy just now." if status in (409, 429, 503, 529) else f"{name} stumbled: {short}", wait)
    return EndpointError("refused", f"{name} did not accept that: {short}")


def _until_midnight() -> float:
    now = time.localtime()
    return 86400 - now.tm_hour * 3600 - now.tm_min * 60 - now.tm_sec


def _wait(headers) -> float | None:
    """Seconds to wait, if the server names a time."""
    try: s = float(v) if (v := headers.get("Retry-After")) else float(v) / 1000 - time.time() if (v := headers.get("X-RateLimit-Reset")) else math.nan
    except (TypeError, ValueError, OverflowError): return None
    return None if math.isnan(s) else min(max(0.0, s), 8 * 86400.0)
