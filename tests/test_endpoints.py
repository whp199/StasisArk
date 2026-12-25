"""The accents of the servers, against stand-ins that speak each of them."""

import asyncio
import json
import time

import aiohttp
import pytest

from stasisark.config import Endpoint, Mind
from stasisark.endpoints import EndpointError, Endpoints, Sieve, find_calls, level, mend
from tests.mocks.openai_like import HANG_UP, Error, OpenAILike, Row, call, end, raw, say, think, usage, wait

TOOLS = [{"type": "function", "function": {"name": "look_around", "description": "See who is here.", "parameters": {"type": "object", "properties": {}}}},
         {"type": "function", "function": {"name": "say", "description": "Say it.", "parameters": {"type": "object", "properties": {"text": {"type": "string"}, "times": {"type": "integer"}, "to": {"type": "array"}}, "required": ["text"]}}}]
SHAPES = {t["function"]["name"]: t["function"]["parameters"]["properties"] for t in TOOLS}
PICTURE = {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}
HELLO = [{"role": "system", "content": "You are Gemma."}, {"role": "user", "content": "Hi!"}]


@pytest.fixture
async def at(ark):
    """Point an address of the ship at a stand-in, and get a mind that lives there."""
    async with aiohttp.ClientSession() as ark.http:
        ark.endpoints = Endpoints(ark)
        def moor(server: OpenAILike, model: str = "", **options) -> Mind:
            key = ark.paths.config / "key"; key.write_text("good\n")
            ark.config.endpoints["home"] = Endpoint("home", server.kind, server.base, gpu=server.kind != "openrouter", key_file=str(key))
            return Mind("loop", model or next(iter(server.models)), None, "home", options)
        yield moor


async def ask(ark, mind, messages=HELLO, tools=TOOLS, **kw) -> dict:
    """The whole answer, put together."""
    a = {"text": "", "thought": "", "calls": {}, "details": [], "order": []}
    async for p in ark.endpoints.chat(mind, messages, tools, **kw):
        a["order"].append(next(iter(p)))
        if "text" in p: a["text"] += p["text"]
        elif "thought" in p: a["thought"] += p["thought"]
        elif "was_thought" in p: a["thought"], a["text"] = a["thought"] + a["text"], ""
        elif "call" in p:
            c = a["calls"].setdefault(p["call"]["index"], {"name": "", "args": ""})
            c["name"] = p["call"]["name"] or c["name"]; c["args"] += p["call"]["args"] or ""
        else: a |= p
    a["calls"] = [(c["name"], json.loads(c["args"] or "{}")) for c in a["calls"].values()]
    return a


# ---- who is there ------------------------------------------------------------------------
async def test_every_list_reads_the_same(ark, at):
    async with OpenAILike("lmstudio", gem=Row(loaded=True, context=49152, efforts=["off", "on"], size=18000), other=Row(sees=False)) as s:
        at(s)
        gem, other = await ark.endpoints.models("home")
        assert (gem.id, gem.loaded, gem.instance, gem.context, gem.efforts, gem.sees, gem.size_mb) == ("gem", True, "gem", 49152, ["on", "off"], True, 18000)
        assert (other.loaded, other.instance, other.efforts, other.sees) == (False, "", ["on", "off"], False)
    async with OpenAILike("basalt", Qwen4=Row(loaded=True, efforts=["none", "low", "medium", "high"]), Glimmer=Row(state="loading"), Old=Row(extra={"asleep": True}), Gemma=Row(efforts=["none"])) as s:
        at(s)
        qwen, glimmer, old, gemma = await ark.endpoints.models("home")
        assert (qwen.loaded, qwen.context, qwen.efforts) == (True, 32768, ["none", "low", "medium", "high"])
        assert (glimmer.loaded, glimmer.state) == (False, "loading") and (old.loaded, old.state) == (False, "asleep") and gemma.efforts == ["on", "off"]
    async with OpenAILike("openrouter", **{"a/b": Row(context=163840, efforts=["high", "low"]), "c/d": Row()}) as s:
        at(s)
        a, c = await ark.endpoints.models("home")
        assert (a.context, a.longest, a.efforts, c.efforts) == (163840, 4096, ["low", "high"], ["on", "off"]) and a.prices[:2] == (0.000001, 0.000002)


async def test_a_quiet_port_and_a_stranger_are_told_apart(ark, at):
    async with OpenAILike("basalt", Qwen4=Row(loaded=True)) as s:
        at(s)
        assert (h := await ark.endpoints.check("home")).ok and h.models == ["Qwen4"]
    assert (await ark.endpoints.check("home")).ok                       # five seconds of trust
    ark.endpoints._health.clear()
    h = await ark.endpoints.check("home")
    assert not h.ok and h.why == "Basalt is not running."
    async with OpenAILike("openai", thing=Row(loaded=True)) as s:
        at(s); ark.config.endpoints["home"].kind = "basalt"
        with pytest.raises(EndpointError) as x: await ark.endpoints.models("home")
        assert x.value.kind == "refused" and "is not Basalt" in x.value.sentence
        ark.config.endpoints["home"].kind = "lmstudio"
        with pytest.raises(EndpointError) as x: await ark.endpoints.models("home")
        assert "is not LM Studio" in x.value.sentence
    assert "not in the settings" in (await ark.endpoints.check("nowhere")).why


async def test_openrouter_is_only_there_with_a_good_key(ark, at):
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        at(s)
        assert (h := await ark.endpoints.check("home")).ok and h.models == ["a/b"], "the captain picks minds from this list"
        for key, said in (("bad", "does not accept the key"), ("", "needs a key")):
            (ark.paths.config / "key").write_text(key); ark.endpoints._health.clear()
            h = await ark.endpoints.check("home")
            assert not h.ok and said in h.why


async def test_a_model_is_found_or_named(ark, at):
    async with OpenAILike("openai", tiny=Row(loaded=True, context=16384, efforts=["low", "high"])) as s:
        mind = at(s, "whatever-the-file-says")
        m = await ark.endpoints.about(mind)                              # one server, one model: that is the one
        assert (m.id, m.context, m.efforts, m.sees) == ("tiny", 16384, ["low", "high"], True)
        s.models["second"] = Row()
        with pytest.raises(EndpointError) as x: await ark.endpoints.about(mind)
        assert x.value.kind == "model" and "whatever-the-file-says" in x.value.sentence


# ---- one answer ---------------------------------------------------------------------------
@pytest.mark.parametrize("name", ["reasoning_content", "reasoning"])
async def test_a_stream_becomes_pieces(ark, at, name):
    async with OpenAILike("basalt", Qwen4=Row(loaded=True, efforts=["none", "low", "high"])) as s:
        mind = at(s, temperature=.8, vram_mb=20000)
        s.answers = [[*think("Who is awake?", name), *say("Let me see. "), *call("look_around", {}), *call("say", {"text": "Grüße, 妹妹!"}, index=1), *usage(prompt_tokens=900, completion_tokens=40, prompt_tokens_details={"cached_tokens": 800})]]
        a = await ask(ark, mind, effort="medium", max_tokens=700, session="day-1")
        assert a["thought"] == "Who is awake?" and a["text"] == "Let me see. " and a["calls"] == [("look_around", {}), ("say", {"text": "Grüße, 妹妹!"})]
        assert a["usage"] == {"in": 900, "out": 40, "cached": 800, "usd": 0.0} and a["end"] == "tool_calls" and a["order"][-2:] == ["usage", "end"]
        q = s.chats[0]
        assert q["reasoning_effort"] == "low" and q["max_tokens"] == 700 and q["temperature"] == .8 and "vram_mb" not in q and q["HEADERS"]["x-session-id"] == "day-1" and q["tools"] == TOOLS


async def test_openrouter_has_its_own_ways(ark, at):
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "low"]), "c/d": Row()}) as s:
        mind = at(s)
        detail = {"type": "reasoning.text", "text": "Hm.", "index": 0, "signature": "s"}
        s.answers = [[{"reasoning": "Hm.", "reasoning_details": [detail]}, *say("Hi."), *usage(prompt_tokens=10, completion_tokens=5, cost=.25)], say("Hi."), say("Hi.")]
        a = await ask(ark, mind, effort="medium", session="day-1")
        assert (a["thought"], a["text"], a["details"], a["usage"]["usd"]) == ("Hm.", "Hi.", [detail], .25)
        assert s.chats[0]["reasoning"] == {"effort": "low"} and s.chats[0]["session_id"] == "day-1" and s.chats[0]["HEADERS"]["Authorization"] == "Bearer good"
        await ask(ark, Mind("loop", "c/d", None, "home"), [*HELLO, {"role": "assistant", "content": "", "reasoning_content": "Hm.", "reasoning_details": [detail]}], effort="low")
        assert s.chats[1]["reasoning"] == {"enabled": False} and s.chats[1]["messages"][-1]["reasoning_details"] == [detail] and "reasoning_content" not in s.chats[1]["messages"][-1]
        assert await ark.endpoints.spent_today() == pytest.approx(.25 + 100 * .000001 + 20 * .000002)       # by the price list when no cost is named
        await ask(ark, mind)
        assert "reasoning" not in s.chats[2]


@pytest.mark.parametrize("kind, efforts", [("lmstudio", None), ("basalt", ["none"])])
async def test_gemma_thinks_unless_a_quick_word_is_wanted(ark, at, kind, efforts):
    """LM Studio does not say how she thinks, and Basalt only that she can be told not to."""
    async with OpenAILike(kind, gemma=Row(loaded=True, efforts=efforts)) as s:
        mind = at(s)
        for effort, sent in (("low", "none"), ("none", "none"), (None, None), ("high", None)):         # a quick word without thinking; left alone, she thinks
            await ask(ark, mind, effort=effort)
            assert s.chats[-1].get("reasoning_effort") == sent
        s.answers = [Error(400, "This model does not support reasoning_effort."), say("Hi.")]
        assert (await ask(ark, mind, effort="low"))["text"] == "Hi." and "reasoning_effort" not in s.chats[-1]


async def test_the_daily_money_is_a_wall(ark, at):
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        mind = at(s); ark.config.values["openrouter_daily_usd"] = .3
        s.answers = [[*say("Hi."), *usage(prompt_tokens=1, completion_tokens=1, cost=.31)]]
        await ask(ark, mind)
        with pytest.raises(EndpointError) as x: await ask(ark, mind)
        assert x.value.kind == "money" and 0 < x.value.retry_after <= 86400 and len(s.chats) == 1
        ark.endpoints = Endpoints(ark); ark.store.spend("dipsy", "free", 1, 10, 10, .4)       # another run of the ship: the book remembers
        with pytest.raises(EndpointError): await ask(ark, mind)
        assert len(s.chats) == 1


async def test_what_a_server_does_not_like_is_learned_once(ark, at):
    """It refuses everything it does not know, one thing at a time, as an old server would."""
    def picky(body):
        if "stream_options" in body: return Error(400, "Unrecognized request argument: stream_options")
        if "reasoning_effort" in body: return Error(422, "reasoning_effort: extra fields not permitted")
        if any(m["role"] == "tool" and isinstance(m["content"], list) for m in body["messages"]): return Error(400, "Invalid 'content': tool messages must be strings, not image parts")
        if any(isinstance(m["content"], list) for m in body["messages"]): return Error(400, "This model does not support image input")
        return [*say("Fine."), *call("say", {"text": "ok"})]
    talk = [*HELLO, {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "type": "function", "function": {"name": "see", "arguments": "{}"}}]}, {"role": "tool", "tool_call_id": "1", "content": [{"type": "text", "text": "A lemon."}, PICTURE]}]
    async with OpenAILike("openai", tiny=Row(loaded=True)) as s:
        mind = at(s); s.answers = [picky] * 9
        a = await ask(ark, mind, talk, effort="low")
        assert a["text"] == "Fine." and a["calls"] == [("say", {"text": "ok"})] and len(s.chats) == 5
        said = s.chats[-1]["messages"][-1]
        assert said["role"] == "tool" and said["content"].startswith("A lemon.") and "eyes cannot open it" in said["content"]
        await ask(ark, mind, talk, effort="low")
        assert len(s.chats) == 6                                          # and never asked again


OF_MISTRAL = json.dumps({"object": "error", "message": "reasoning_effort 'none' is not supported for mistral-large-4-0. Use 'low', 'medium' or 'high'.", "type": "invalid_request_error"})
OF_ITS_GATE = json.dumps({"detail": [{"type": "literal_error", "loc": ["body", "reasoning_effort"], "msg": "Input should be 'low', 'medium' or 'high'", "input": "none"}]})


def behind(**beside): return Error(400, "Provider returned error", more={"metadata": {"provider_name": "Mistral", **beside}})


@pytest.mark.parametrize("words", [{"raw": OF_MISTRAL}, {"raw": OF_ITS_GATE}, {"raw": "Bad Request"}, {"provider_code": "invalid_request_error"}, {}], ids=["says why", "says where", "says little", "a code", "says nothing"])
@pytest.mark.parametrize("stream", [False, True], ids=["at the door", "after a greeting"])
async def test_a_mind_that_cannot_stop_thinking(ark, at, words, stream):
    """OpenRouter's list says that she can, and the company behind it does not take that any more. Whoever spoke to her got no answer, and in her free moments she was well."""
    def strict(body):
        if _effort(body) != "none": return say("Fine.")
        no = behind(**words); return raw({"error": {"message": no.message, "code": no.status, **no.more}}) if stream else no
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"])}) as s:
        mind = at(s); s.answers = [strict] * 9
        assert (await ask(ark, mind, effort="low"))["text"] == "Fine." and [_effort(c) for c in s.chats] == ["none", "low"]
        assert (await ask(ark, mind, effort="low"))["text"] == "Fine." and [_effort(c) for c in s.chats[2:]] == ["low"]          # learned once
        await ask(ark, mind); await ask(ark, mind, effort="high"); assert [_effort(c) for c in s.chats[3:]] == [None, "high"]


async def test_no_word_about_thinking_is_the_last_way(ark, at):
    """What we ask for instead may be turned into the same thing on the way."""
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"]), "c/d": Row()}) as s:
        for model, first in (("a/b", "none"), ("c/d", False)):
            mind = at(s, model); s.chats.clear(); s.answers = [lambda body: behind(raw=OF_MISTRAL) if "reasoning" in body else say("Fine.")] * 9
            assert (await ask(ark, mind, effort="low"))["text"] == "Fine." and [_effort(c) for c in s.chats] == [first, "low", None]
            await ask(ark, mind, effort="low"); assert _effort(s.chats[-1]) is None and len(s.chats) == 4


async def test_a_wrong_guess_is_forgotten(ark, at):
    """Something else was the matter, and nobody says what. The next time she may answer without thinking first, as before."""
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"])}) as s:
        mind = at(s); s.answers = [behind()] * 3
        with pytest.raises(EndpointError) as x: await ask(ark, mind, effort="low")
        assert x.value.kind == "refused" and [_effort(c) for c in s.chats] == ["none", "low", None]
        assert (await ask(ark, mind, effort="low"))["text"] == "ok" and _effort(s.chats[-1]) == "none"
        s.answers = [behind()]
        with pytest.raises(EndpointError): await ask(ark, mind)
        assert len(s.chats) == 5                                            # nothing was said about thinking, so there is nothing to guess


async def test_who_refused_and_why(ark, at, caplog):
    """The company behind OpenRouter is named, with its own words, and what it repeats of the conversation is not."""
    hers = "I never told anybody that I am afraid of the lemon tree"; caplog.set_level("INFO")
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        mind = at(s)
        for answer, said in ((behind(raw=json.dumps({"detail": [{"loc": ["body", "messages", 3, "content"], "msg": "Field required", "input": {"text": hers}}]})), "Mistral (through OpenRouter) did not accept that: body.messages.3.content: Field required"),
                             (behind(raw=json.dumps({"error": json.dumps({"message": "Too many tools"})})), "Mistral (through OpenRouter) did not accept that: Too many tools"),
                             (behind(raw=json.dumps({"input": hers})), "Mistral (through OpenRouter) did not accept that: Provider returned error"),
                             (behind(raw=f'The text "{hers}" is not allowed'), 'Mistral (through OpenRouter) did not accept that: The text … is not allowed'), (Error(400, "Bad tools"), "OpenRouter did not accept that: Bad tools"),
                             (behind(raw="[" * 9 + hers), None), (behind(raw=[[[[[[[[hers]]]]]]]]), None), (behind(raw={"message": {"loc": 3, "msg": None}}), None), (behind(raw=7, provider_name=["x"]), "OpenRouter did not accept that: Provider returned error")):
            s.answers = [answer]
            with pytest.raises(EndpointError) as x: await ask(ark, mind)
            assert x.value.kind == "refused" and (not said or x.value.sentence == said) and hers not in x.value.sentence, x.value.sentence
        for status, said in ((401, "OpenRouter does not accept the key. The bridge has a place for a new one."), (402, "The OpenRouter account has no credit left for this. Add some there, or give her another mind."),
                             (403, "OpenRouter did not want to pass that on."), (429, "Mistral (through OpenRouter) is too busy just now."), (502, "Mistral (through OpenRouter) stumbled: Provider returned error")):
            s.answers = [Error(status, "Provider returned error", more={"metadata": {"provider_name": "Mistral", "flagged_input": hers}})]
            with pytest.raises(EndpointError) as x: await ask(ark, mind)
            assert x.value.sentence == said
        s.answers = [behind(raw=json.dumps({"message": "Prompt contains 300000 tokens, which is too many tokens for the maximum context length of 262144 tokens"}))]
        with pytest.raises(EndpointError) as x: await ask(ark, mind, effort="low")
        assert x.value.kind == "full" and hers not in caplog.text and "home answered 400: Too many tools" in caplog.text


def _effort(body: dict):
    r = body.get("reasoning"); return r and r.get("effort", r.get("enabled"))


async def test_pictures_from_tools_and_people_find_their_place(ark, at):
    talk = [*HELLO, {"role": "assistant", "content": "", "tool_calls": [{"id": i, "type": "function", "function": {"name": "see", "arguments": "{}"}} for i in "12"]},
            {"role": "tool", "tool_call_id": "1", "content": [{"type": "text", "text": "A lemon."}, PICTURE]}, {"role": "tool", "tool_call_id": "2", "content": "Nothing."}, {"role": "user", "content": "[Neon] Look!"}]
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        await ask(ark, at(s), talk)
        *_, one, two, person = s.chats[0]["messages"]
        assert one["content"] == "A lemon." and two["content"] == "Nothing."
        assert person["role"] == "user" and person["content"] == [{"type": "text", "text": "(What you just looked at:)"}, PICTURE, {"type": "text", "text": "[Neon] Look!"}]
    async with OpenAILike("openai", tiny=Row(loaded=True)) as s:            # Mistral's template wants the assistant to speak after a tool
        s.answers = [Error(400, "After the optional system message, conversation roles must alternate user/assistant"), say("ok")]
        await ask(ark, at(s), talk)
        assert [m["role"] for m in s.chats[1]["messages"]] == ["system", "user", "assistant", "tool", "tool"] and s.chats[1]["messages"][-1]["content"] == "Nothing.\n\n[Neon] Look!"
    async with OpenAILike("basalt", blind=Row(loaded=True, sees=False)) as s:
        await ask(ark, at(s), talk)
        assert "eyes cannot open it" in s.chats[0]["messages"][3]["content"]


# ---- trouble --------------------------------------------------------------------------------
@pytest.mark.parametrize("kind, answer, want, said", [
    ("openrouter", Error(401, "User not found."), "key", "new one"),
    ("openrouter", Error(402, "Insufficient credits"), "money", "no credit"),
    ("openrouter", Error(402, "Too many answers in flight", {"Retry-After": "7"}), "busy", "counting"),
    ("openrouter", Error(403, "Key limit exceeded (total limit)"), "money", "own limit"),
    ("openrouter", Error(403, "Input was flagged by moderation"), "refused", "did not want"),
    ("openrouter", Error(429, "Rate limit exceeded", {"Retry-After": "3"}), "busy", "too busy"),
    ("openrouter", Error(429, "Rate limit exceeded: free-models-per-day", more={"metadata": {"headers": {"X-RateLimit-Reset": str((time.time() + 7200) * 1000)}}}), "busy", "wait until"),
    ("openrouter", Error(400, "max_tokens is too large. This model supports at most 4096 output tokens, the maximum number of tokens"), "refused", "did not accept"),
    ("openrouter", Error(404, "No endpoints found for a/b."), "model", "No endpoints"),
    ("openrouter", Error(400, "This endpoint's maximum context length is 163840 tokens. However, you requested about 200000 tokens"), "full", "longer than"),
    ("basalt", Error(400, "request exceeds the context window (40000 > 32768)"), "full", "longer than"),
    ("basalt", Error(503, "server is starting", {"Retry-After": "2"}), "busy", "too busy"),
    ("basalt", Error(409, "model_busy"), "busy", "too busy"),
    ("basalt", Error(503, "a/b did not load: the engine needs 25.1 GiB, and 22.9 GiB are free"), "model", "could not load her mind: the engine needs 25.1 GiB"),
    ("openai", Error(400, "the request exceeds the available context size", more={"type": "exceed_context_size_error"}), "full", "longer than"),
    ("lmstudio", Error(400, "Failed to load model \"gem\". Error: No LM Runtime found for model format 'gguf'!"), "model", "lms daemon down"),
    ("basalt", raw({"error": {"message": "the engine stopped", "code": 500}}), "busy", "stumbled"),
    ("openrouter", [*say("So I"), *raw({"error": {"message": "Provider overloaded", "code": 503}, "choices": [{"index": 0, "delta": {"content": ""}, "finish_reason": "error"}]})], "busy", "too busy"),
    ("basalt", [*say("So I"), *HANG_UP], "down", "line to Basalt broke")])
async def test_trouble_has_a_kind_and_a_sentence(ark, at, kind, answer, want, said):
    async with OpenAILike(kind, **{"a/b": Row(loaded=True)}) as s:
        mind = at(s); s.answers = [answer]
        with pytest.raises(EndpointError) as x: await ask(ark, mind)
        assert x.value.kind == want and said in x.value.sentence and len(s.chats) == 1
        if isinstance(answer, Error) and answer.headers: assert x.value.retry_after == float(answer.headers["Retry-After"])


async def test_no_answer_is_noticed(ark, at, monkeypatch):
    monkeypatch.setattr("stasisark.endpoints.SILENCE", .3)
    async with OpenAILike("basalt", a=Row(loaded=True)) as s:
        mind = at(s); s.answers = [[*say("Hm"), *wait(20)]]
        t = time.time()
        with pytest.raises(EndpointError) as x: await ask(ark, mind)
        assert x.value.kind == "down" and "in time" in x.value.sentence and time.time() - t < 3


# ---- loading ----------------------------------------------------------------------------------
@pytest.mark.parametrize("kind", ["lmstudio", "basalt", "openai"])
async def test_loading_and_unloading(ark, at, kind):
    async with OpenAILike(kind, a=Row(), b=Row()) as s:
        at(s); s.load_time = .1
        name = await ark.endpoints.load("home", "b", 32768)
        assert [m.loaded for m in await ark.endpoints.models("home")] == [False, True]
        await ark.endpoints.unload("home", name)
        assert not any(m.loaded for m in await ark.endpoints.models("home")) and s.log == ["load b 32768" if kind == "lmstudio" else "load b", "unload b"]


# ---- thinking levels ----------------------------------------------------------------------------
@pytest.mark.parametrize("want, offered, got", [
    (None, ["low"], None), ("low", [], None), ("low", None, "low"), ("medium", ["low", "high"], "low"), ("none", ["low", "high"], "low"), ("max", ["none", "high"], "high"),
    ("low", ["on", "off"], "off"), ("medium", ["on", "off"], "on"), ("minimal", ["none", "low"], "none"), ("strange", ["low", "high"], "low")])
def test_level_is_never_more_than_asked_if_there_is_less(want, offered, got): assert level(want, offered) == got


# ---- the sieve ------------------------------------------------------------------------------------
SAY = {"text": "Hello, \"you\"!\nTwo lines {and} [more]."}
J = json.dumps(SAY)
SPELLINGS = {
    "qwen": f"<tool_call>\n<function=say>\n<parameter=text>\n{SAY['text']}\n</parameter>\n</function>\n</tool_call>",
    "qwen, never closed": f"<tool_call>\n<function=say>\n<parameter=text>\n{SAY['text']}\n</parameter>\n",
    "hermes": f'<tool_call>\n{{"name": "say", "arguments": {J}}}\n</tool_call>',
    "gemma": f"<|tool_call>call:say{{text:<|\"|>{SAY['text']}<|\"|>}}<tool_call|>",
    "muse": f"<atem:function_calls>\n<atem:invoke name=\"say\">\n<atem:parameter name=\"text\">{SAY['text']}</atem:parameter>\n</atem:invoke>\n</atem:function_calls>",
    "minimax": f"<minimax:tool_call>\n<invoke name=\"say\">\n<parameter name=\"text\">{SAY['text']}</parameter>\n</invoke>\n</minimax:tool_call>",
    "deepseek": f"<｜DSML｜function_calls>\n<｜DSML｜invoke name=\"say\">\n<｜DSML｜parameter name=\"text\" string=\"true\">{SAY['text']}</｜DSML｜parameter>\n</｜DSML｜invoke>\n</｜DSML｜function_calls>",
    "older deepseek": f"<｜tool▁calls▁begin｜><｜tool▁call▁begin｜>function<｜tool▁sep｜>say\n```json\n{J}\n```<｜tool▁call▁end｜><｜tool▁calls▁end｜>",
    "mistral": f"[TOOL_CALLS]say[ARGS]{J}",
    "older mistral": f'[TOOL_CALLS][{{"name": "say", "arguments": {J}}}]',
    "glm": f"<tool_call>say\n<arg_key>text</arg_key>\n<arg_value>{SAY['text']}</arg_value>\n</tool_call>",
    "kimi": f"<|tool_calls_section_begin|><|tool_call_begin|>functions.say:0<|tool_call_argument_begin|>{J}<|tool_call_end|><|tool_calls_section_end|>",
    "lm studio": f'[TOOL_REQUEST]{{"name": "say", "arguments": {J}}}[END_TOOL_REQUEST]',
    "fenced": f'```json\n{{"tool": "say", "parameters": {J}}}\n```',
    "bare": f'\n{{"name": "mcp__ark__say", "arguments": {json.dumps(J)}}}',
    "python": f"\nsay({SAY['text']!r})",
    "python in a fence": f"```tool_code\nprint(say(text={SAY['text']!r}))\n```",
    # what a server leaves behind them, and sections that were never opened
    "hermes, and the end of her turn": f'<tool_call>\n{{"name": "say", "arguments": {J}}}\n</tool_call><|im_end|>',
    "gemma, and the end of her turn": f"<|tool_call>call:say{{text:<|\"|>{SAY['text']}<|\"|>}}<tool_call|><turn|>",
    "glm, and what follows": f"<tool_call>say\n<arg_key>text</arg_key>\n<arg_value>{SAY['text']}</arg_value>\n</tool_call><|observation|>",
    "mistral, and the end": f"[TOOL_CALLS]say[ARGS]{J}</s>",
    "mistral, with a number": f"[TOOL_CALLS]say[CALL_ID]D681PevKs[ARGS]{J}",
    "kimi without a section": f"<|tool_call_begin|>functions.say:0<|tool_call_argument_begin|>{J}<|tool_call_end|>",
    "kimi, another section": f"<|tool_call_section_begin|><|tool_call_begin|>functions.say:0<|tool_call_argument_begin|>{J}<|tool_call_end|><|tool_call_section_end|><|im_end|>",
    "deepseek, and the end": f"<｜tool▁calls▁begin｜><｜tool▁call▁begin｜>say<｜tool▁sep｜>{J}<｜tool▁call▁end｜><｜tool▁calls▁end｜><｜end▁of▁sentence｜>",
    "minimax, and the end": f"<minimax:tool_call>\n<invoke name=\"say\">\n<parameter name=\"text\">{SAY['text']}</parameter>\n</invoke>\n</minimax:tool_call>[e~[",
}


def run(text: str, n: int) -> dict:
    s, a = Sieve(TOOLS), {"text": "", "thought": "", "calls": []}
    for p in [p for i in range(0, len(text), n) for p in s.feed(text[i:i + n])] + list(s.finish()):
        if "text" in p: a["text"] += p["text"]
        elif "thought" in p: a["thought"] += p["thought"]
        elif "was_thought" in p: a["thought"], a["text"] = a["thought"] + a["text"], ""
        else: a["calls"].append((p["call"]["name"], json.loads(p["call"]["args"])))
    return a


@pytest.mark.parametrize("n", [1, 4, 10_000])
@pytest.mark.parametrize("how", SPELLINGS)
def test_a_call_written_out_by_hand_is_a_call(how, n):
    a = run(f"<think>Shall I? {{yes}}</think>Good morning.\n{SPELLINGS[how]}", n)
    assert a["calls"] == [("say", SAY)] and a["thought"] == "Shall I? {yes}" and a["text"].strip() == "Good morning."


@pytest.mark.parametrize("n", [1, 4, 10_000])
def test_the_end_of_a_call_that_the_server_took_out_is_not_said(n):
    """Gemma wrote one bracket too many, Basalt took the call out and left the rest, and she said it aloud: }<tool_call|>"""
    for crumb in ("}<tool_call|>", "<tool_call|>", "}}<tool_call|>", "</tool_call>", "}</tool_call>", "</function></tool_call>", "<|tool_call_end|><|tool_calls_section_end|>"): assert run(crumb, n)["text"].strip() == "", crumb
    assert run("There. }<tool_call|>\nAll done {really}.", n)["text"] == "There. \nAll done {really}."
    assert run(f"Look at this.\n{SPELLINGS['gemma']}", n)["calls"] == [("say", SAY)]


def test_several_calls_and_other_types():
    two = "<|tool_call>call:say{text:<|\"|>a<|\"|>,times:3,to:[<|\"|>neon<|\"|>,<|\"|>xia<|\"|>]}<tool_call|><|tool_call>call:look_around{}<tool_call|>"
    assert run(two, 3)["calls"] == [("say", {"text": "a", "times": 3, "to": ["neon", "xia"]}), ("look_around", {})]
    two = "<tool_call><function=say><parameter=text>7</parameter><parameter=times>3</parameter><parameter=to>[\"neon\"]</parameter></function></tool_call>\n<tool_call><function=look_around></function></tool_call>"
    assert run(two, 3)["calls"] == [("say", {"text": "7", "times": 3, "to": ["neon"]}), ("look_around", {})]
    assert run('[{"name": "say", "arguments": {"text": "a"}}, {"name": "look_around"}]'.join(["```json\n", "\n```"]), 5)["calls"] == [("say", {"text": "a"}), ("look_around", {})]


@pytest.mark.parametrize("text", [
    "Here you go:\n```python\ndef f(x):\n    return {\"name\": x}\n```\nDoes that help?", "I would say(\"hello\") if I were you.", "Data:\n{\"name\": \"lemon\", \"count\": 4}\nThat is all.",
    "a < b and b <c> d, [TOOL] <thing", "She wrote \"<\" and then <3", "```\nsay nothing\n```", "\n\nTwo empty lines first."])
@pytest.mark.parametrize("n", [1, 7, 10_000])
def test_ordinary_text_comes_through_untouched(text, n):
    assert run(text, n) == {"text": text, "thought": "", "calls": []}


@pytest.mark.parametrize("n", [1, 5, 10_000])
def test_thinking_that_was_left_in_the_text(n):
    assert run("I was here first.</think>\nHello!", n) == {"text": "\nHello!", "thought": "I was here first.", "calls": []}        # the opening tag was in the prompt
    assert run("<|channel>thought\nHm.<channel|>Hello!<turn|>", n) == {"text": "Hello!", "thought": "\nHm.", "calls": []}
    assert run("[THINK]Hm.[/THINK]Hello!<|im_end|>", n) == {"text": "Hello!", "thought": "Hm.", "calls": []}
    assert run("<think>never closed", n) == {"text": "", "thought": "never closed", "calls": []}


def test_unknown_tools_in_loose_spelling_stay_text():
    assert find_calls('{"name": "launch", "arguments": {}}', SHAPES) == ([], '{"name": "launch", "arguments": {}}')
    assert find_calls('<tool_call>{"name": "launch", "arguments": {}}</tool_call>', SHAPES) == ([("launch", {})], "")       # clearly meant as one: she is told that there is no such tool


# ---- mending ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("text, want", [
    ("", {}), ("{}", {}), (None, {}), ('{"a": 1}', {"a": 1}), ('"{\\"a\\": 1}"', {"a": 1}), ('```json\n{"a": 1}\n```', {"a": 1}), ("{'a': 'it', 'b': True, 'c': None}", {"a": "it", "b": True, "c": None}), ('{"a": 1,}', {"a": 1}),
    ('{"a": "one\ntwo"}', {"a": "one\ntwo"}), ('{"a": "cut o', {"a": "cut o"}), ('{"a": [1, 2', {"a": [1, 2]}), ('{"a": 1, "b":', {"a": 1, "b": None}), ("{a: 1, b: \"x\"}", {"a": 1, "b": "x"}), ('{"a": 1}{"b": 2}', {"a": 1}),
    ('Sure: {"a": 1}', {"a": 1}), ('{"a": NaN}', {"a": None}), ("hello", None), ("[1, 2]", None)])
def test_arguments_are_mended(text, want): assert mend(text) == want


async def test_a_closed_line_stops_the_server(ark, at):
    async with OpenAILike("basalt", a=Row(loaded=True)) as s:
        mind = at(s); s.answers = [[*say("one "), *wait(.1), *(p for _ in range(200) for p in [*say("two "), *wait(.02)])]]
        answer = ark.endpoints.chat(mind, HELLO, TOOLS)
        async for p in answer: break
        await answer.aclose()
        for _ in range(50):
            if s.gone: break
            await asyncio.sleep(.05)
        assert s.gone == 1
        u = ark.endpoints.cut_short(mind, await ark.endpoints.about(mind), HELLO, TOOLS, 70)
        assert u["out"] == 20 and u["in"] > 50


async def test_a_plain_answer_from_a_server_that_does_not_stream(ark, at):
    async with OpenAILike("openai", tiny=Row(loaded=True)) as s:
        mind = at(s); s.answers = [Error(400, "streaming is not supported"), [*say("Hi. "), *call("say", {"text": "x"}), *end("tool_calls")]]
        a = await ask(ark, mind)
        assert a["text"] == "Hi. " and a["calls"] == [("say", {"text": "x"})] and "stream" not in s.chats[1]
