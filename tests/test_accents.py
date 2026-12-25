"""Servers that speak the common language with an accent. She is understood all the same, and so are they."""

import json

import aiohttp
import pytest
from aiohttp import web

from stasisark.config import Endpoint, Mind
from stasisark.endpoints import Endpoints
from stasisark.harness import Delta, Done, Text, ToolStart, loop, make
from tests.mocks.openai_like import OpenAILike, Row
from tests.test_loop import Card

STREAM, DONE = {"Content-Type": "text/event-stream"}, b"data: [DONE]\n\n"


def line(delta, finish=None, **more): return b"data: " + json.dumps({"choices": [{"index": 0, "delta": delta, "finish_reason": finish}], **more}).encode() + b"\n\n"
def call(**k): return {"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": "act", "arguments": "{\"what\": \"waves\"}"}, **k}]}


HELLO, STOP = line({"content": "Hello."}), line({}, "stop")
SAID = {        # what comes over the wire; she says "Hello." each time
    "as it should be": [HELLO, STOP, DONE],
    "the last line has no end": [HELLO, STOP.rstrip()],
    "it never says how it ended": [HELLO, DONE],
    "windows line ends": [x.replace(b"\n", b"\r\n") for x in (HELLO, STOP, DONE)],
    "an empty delta": [b'data: {"choices": [{"index": 0, "delta": null}]}\n\n', HELLO, STOP, DONE],
    "an empty choice": [b'data: {"choices": [null]}\n\n', HELLO, STOP, DONE],
    "in parts": [line({"content": [{"type": "thinking", "thinking": [{"type": "text", "text": "Hm."}]}]}), line({"content": [{"type": "text", "text": "Hel"}, {"type": "text", "text": "lo."}]}), STOP, DONE],
    "a tool without a name": [line(call(function=None)), HELLO, STOP, DONE],
    "a tool that is nothing": [line({"tool_calls": [None]}), HELLO, STOP, DONE],
    "it counts in words": [HELLO, line({}, "stop", usage={"prompt_tokens": "ten", "completion_tokens": None, "prompt_tokens_details": 3}), DONE],
    "it counts without a table": [HELLO, line({}, "stop", usage=12), DONE],
}


class Raw(OpenAILike):
    status, headers, wire = 200, STREAM, ()

    async def chat(self, request):
        self.requests.append(await request.json())
        r = web.StreamResponse(status=self.status, headers=self.headers); await r.prepare(request)
        for p in self.wire: await r.write(p)
        return r


@pytest.fixture
async def home(ark, monkeypatch):
    monkeypatch.setattr(loop, "TRIES", (.01, .02)); ark.config.endpoints.clear()
    async with aiohttp.ClientSession() as ark.http, Raw("basalt", Qwen4=Row(loaded=True)) as s:
        ark.endpoints, ark.reactor = Endpoints(ark), Card(); ark.config.endpoints["home"] = Endpoint("home", "basalt", s.base, gpu=True); yield s


async def hear(ark) -> list:
    m = make(ark, ark.seats["qwen"], Mind("loop", "Qwen4", "low", "home")); await m.open("You are Qwen.")
    return [s async for s in m.turn("Hello!")]


@pytest.mark.parametrize("wire", SAID.values(), ids=SAID)
async def test_she_is_understood(ark, home, wire):
    home.wire = wire; steps = await hear(ark)
    assert [s.text for s in steps if isinstance(s, Text)] == ["Hello."] and steps[-1].reason == "end" and len(home.chats) == 1
    assert "".join(s.text for s in steps if isinstance(s, Delta) and s.kind == "thought") == ("Hm." if wire is SAID["in parts"] else "")


@pytest.mark.parametrize("index", [None, "0", 0])
async def test_a_call_without_a_number(ark, home, index):
    """Two calls that are both number nothing are still two."""
    home.wire = [line(call(index=index)), line(call(index=index, id="c2")), line({}, "tool_calls"), DONE]; m = make(ark, ark.seats["qwen"], Mind("loop", "Qwen4", "low", "home")); await m.open("You are Qwen."); did = []
    async for s in m.turn("Hello!"):
        if isinstance(s, ToolStart): did.append((s.name, s.args)); home.wire = SAID["as it should be"]
    assert did == [("act", {"what": "waves"})] * 2


@pytest.mark.parametrize("wire", [[HELLO], [HELLO, b'data: {"choi'], []], ids=["half an answer", "half a line", "nothing"])
async def test_a_line_that_broke_is_not_an_answer(ark, home, wire):
    home.wire = wire; steps = await hear(ark); assert isinstance(steps[-1], Done) and steps[-1].reason == "error" and "broke in the middle" in steps[-1].error and len(home.chats) == 3


@pytest.mark.parametrize("status, headers, said, reads", [
    (429, {"Retry-After": "inf"}, b"{}", "asks her to wait until "), (429, {"Retry-After": "99999999999999"}, b"{}", "asks her to wait until "), (429, {"Retry-After": "nan"}, b"{}", "too busy"),
    (429, {}, b'{"error": ["busy"]}', "too busy"), (400, {}, b'{"error": {"message": "x", "metadata": "raw"}}', "did not accept that: x"), (400, {}, b'{"error": {"message": null, "code": {"a": 1}}}', "did not accept that")])
async def test_an_odd_refusal_is_still_a_sentence(ark, home, status, headers, said, reads):
    home.status, home.headers, home.wire = status, headers, [said]; end = (await hear(ark))[-1]; assert end.reason in ("error", "limit") and reads in end.error and "went wrong" not in end.error
