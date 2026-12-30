"""The accents of the servers, against stand-ins that speak each of them."""

import asyncio
import contextlib
import html
import json
import re
import time
import unicodedata
from urllib.parse import quote, unquote

import aiohttp
import pytest

from stasisark.config import Endpoint, Mind
from stasisark.endpoints import EndpointError, Endpoints, Sieve, find_calls, level, mend, trouble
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


async def test_what_another_company_charges_does_not_send_them_to_bed(ark, at):
    """Claude may think with a key of her own. That is money too, but not theirs."""
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        mind = at(s); ark.config.values["openrouter_daily_usd"] = .3; assert ark.seats["claude"].file.mind.harness != "loop"
        ark.store.spend("claude", "free", 1, 10, 10, 1.2); s.answers = [say("Hi."), say("Hi.")]
        assert (await ask(ark, mind))["text"] == "Hi." and ark.endpoints.booked() == pytest.approx(0)
        ark.store.spend("dipsy", "free", 1, 10, 10, .4); assert ark.endpoints.booked() == pytest.approx(.4)
        with pytest.raises(EndpointError): await ask(ark, mind)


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
        for asked in (["none", "low"], ["none", "low"], ["low"], ["low"]):          # learned when it has helped twice
            s.chats.clear(); assert (await ask(ark, mind, effort="low"))["text"] == "Fine." and [_effort(c) for c in s.chats] == asked
        s.chats.clear(); await ask(ark, mind); await ask(ark, mind, effort="high"); assert [_effort(c) for c in s.chats] == [None, "high"]


MANDATORY = "Reasoning is mandatory for this endpoint and cannot be disabled."


@pytest.mark.parametrize("none, little", [(behind(), behind()), (behind(raw="Bad Request"), behind(raw="Bad Request")), (Error(400, MANDATORY), behind(raw="Bad Request")), (Error(400, MANDATORY), Error(400, "Unsupported parameter value")), (Error(400, MANDATORY), behind(raw="no thinking here"))])
@pytest.mark.parametrize("efforts", [["high", "none"], None])
async def test_no_word_about_thinking_is_the_last_way(ark, at, efforts, none, little):
    """Neither none nor a little, and it does not matter who says so and how. She gets her answer every time, and soon without a detour."""
    def server(body): e = _effort(body); return none if e in ("none", False) else little if e else say("Fine.")
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=efforts)}) as s:
        mind = at(s); s.answers = [server] * 40; tries = []
        for _ in range(5): s.chats.clear(); assert (await ask(ark, mind, effort="low"))["text"] == "Fine."; tries.append(len(s.chats))
        assert tries in ([3, 3, 1, 1, 1], [3, 1, 1, 1, 1])


async def test_a_guess_has_to_help_twice(ark, at):
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"]), "c/d": Row(efforts=["high", "none"]), "e/f": Row(efforts=["high", "none"]), "g/low": Row(efforts=["high", "none"]), "g/high": Row(efforts=["high", "none"]), "h/i": Row(efforts=["high", "none"])}) as s:
        no, fine, mind = behind(), say("Fine."), None
        async def chat(*answers, effort="low"):
            """What was asked for, one after the other, and what is left out from now on."""
            s.chats.clear(); s.answers = list(answers); assert (await ask(ark, mind, effort=effort))["text"] == "Fine." and not s.answers; return [_effort(c) for c in s.chats], ark.endpoints._habits[("home", mind.model)] & {"awake", "plain"}
        mind = at(s, "a/b"); assert await chat(no, fine) == (["none", "low"], set()) and await chat(no, fine) == (["none", "low"], {"awake"}) and await chat(fine) == (["low"], {"awake"})
        for _ in range(3): assert await chat(no, fine) == (["low", None], {"awake"})          # they took a little before, so it is the weather, or one company of several
        assert await chat(fine) == (["low"], {"awake"}) and await chat(no, fine, effort="high") == (["high", None], {"awake"}) and await chat(fine, effort="high") == (["high"], {"awake"})
        mind = at(s, "c/d"); assert await chat(fine) == (["none"], set())
        for _ in range(3): assert await chat(no, fine) == (["none", "low"], set())
        for h in ("low", "high"):          # two others have found something out while the answer to her was on its way. It was taken from her, so it is not kept
            mind = at(s, f"g/{h}"); s.answers = [[*wait(.4), *fine]]; slow = asyncio.create_task(ask(ark, mind, effort=h)); await asyncio.sleep(.15)
            for _ in range(2): await chat(no, fine, effort=h)
            assert ark.endpoints._habits[("home", mind.model)] & {"awake", "plain"} and await slow and (await chat(fine, effort=h))[1] == set() and _effort(s.chats[0]) == {"low": "none", "high": "high"}[h]
        mind = at(s, "h/i"); s.answers = [[*wait(.4), *fine]]; slow = asyncio.create_task(ask(ark, mind, effort="low")); await asyncio.sleep(.15); assert (await chat(Error(400, "Reasoning is mandatory for this endpoint and cannot be disabled."), fine))[1] == {"awake"} and await slow and await chat(fine) == (["low"], {"awake"})          # but what the server has named stays
        mind = at(s, "e/f"); assert await chat(no, fine, effort="high") == (["high", None], set()) and await chat(no, no, fine) == (["none", "low", None], {"plain"}) and await chat(fine, effort="high") == ([None], {"plain"})          # no word about it was ever taken


@pytest.mark.parametrize("code, first, after", [("400", "refused", "busy"), ("invalid_request_error", "refused", "busy"), ("402", "money", "busy"), ("404", "model", "busy"), ("429", "busy", "busy"), (400, "refused", "refused"), (429, "busy", "busy"), ("server_error", "busy", "busy"), (0, "refused", "refused"), (None, "busy", "busy")])
@pytest.mark.parametrize("inside", [False, True])
async def test_an_error_in_a_stream(ark, at, code, first, after, inside):
    """The stream has begun with 200, so the status stands in the error, sometimes in letters and sometimes in the choice. Before the first word it counts as at the door. After it she tries again, as ever."""
    no = {"message": "Not now", "code": code}; no = {"choices": [{"index": 0, "delta": {"content": ""}, "finish_reason": "error", "error": no}]} if inside else {"error": no}
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"])}) as s:
        mind = at(s)
        for words, kind in (((), first), (say("So I "), after), (say("<"), after)):          # what still waits in the sieve has been said as well
            s.answers = [[*words, *raw(no)]]
            with pytest.raises(EndpointError) as x: await ask(ark, mind)
            assert x.value.kind == kind and ark.endpoints._habits[("home", "a/b")] == {"aside"}, x.value.sentence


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
                             (behind(raw=f'The text "{hers}" is not allowed'), 'Mistral (through OpenRouter) did not accept that: The text …'), (Error(400, "Bad tools"), "OpenRouter did not accept that: Bad tools"),
                             (behind(raw="[" * 9 + hers), None), (behind(raw=[[[[[[[[hers]]]]]]]]), None), (behind(raw={"message": {"loc": 3, "msg": None}}), None), (behind(raw=7, provider_name=["x"]), "OpenRouter did not accept that: Provider returned error")):
            s.answers = [answer]
            with pytest.raises(EndpointError) as x: await ask(ark, mind)
            assert x.value.kind == "refused" and (not said or x.value.sentence == said) and hers not in x.value.sentence, x.value.sentence
        for status, said in ((401, "OpenRouter does not accept the key. The bridge has a place for a new one."), (402, "The OpenRouter account has no credit left for this. Add some there, or give her another mind."),
                             (403, "OpenRouter did not want to pass that on."), (429, "Mistral (through OpenRouter) is too busy just now."), (502, "Mistral (through OpenRouter) stumbled: Provider returned error")):
            s.answers = [Error(status, "Provider returned error", more={"metadata": {"provider_name": "Mistral", "flagged_input": hers}})]
            with pytest.raises(EndpointError) as x: await ask(ark, mind)
            assert x.value.sentence == said
        s.answers = [behind(error_type="context_length_exceeded", raw=json.dumps({"message": "Prompt contains 300000 tokens"}))]
        with pytest.raises(EndpointError) as x: await ask(ark, mind, effort="low")
        assert x.value.kind == "full" and hers not in caplog.text and "home answered 400: Too many tools" in caplog.text


@pytest.mark.parametrize("status, words, kind", [(429, "Too many tokens, please wait before trying again.", "busy"), (429, "Tokens per minute limit exceeded - too many tokens processed.", "busy"), (403, "Your team has reached its monthly spending limit.", "refused"),
                                                 (503, "The model is not available right now, please try again in a moment.", "busy"), (500, "The model returned an unknown error.", "busy"), (400, "Input: Do you know how big my context window is?", "refused"),
                                                 (400, "Your input image may contain content that is not allowed by our safety system.", "refused"), (400, "no such stream, no role of its own, and the messages do not alternate", "refused")])
async def test_the_words_of_a_company_decide_nothing(ark, at, status, words, kind):
    """A pause is no full head, and her own limit is not that of the captain's key. That would cost a girl half of her day, or send all of them to bed."""
    past = [*HELLO, {"role": "assistant", "content": None, "tool_calls": [{"id": "a", "type": "function", "function": {"name": "look_around", "arguments": "{}"}}]}, {"role": "tool", "tool_call_id": "a", "content": [{"type": "text", "text": "A lemon tree."}, PICTURE]}, {"role": "user", "content": "And?"}]
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "low"])}) as s:
        mind = at(s); s.answers = [Error(status, "Provider returned error", more={"metadata": {"provider_name": "Some", "raw": json.dumps({"message": words})}})]
        with pytest.raises(EndpointError) as x: await ask(ark, mind, past, effort="low")
        assert x.value.kind == kind and len(s.chats) == 1 and ark.endpoints._habits[("home", "a/b")] == {"aside"} and "key" not in x.value.sentence
        assert (await ask(ark, mind, past, effort="low"))["text"] == "ok" and "image_url" in json.dumps(s.chats[-1]) and s.chats[-1]["stream"] and _effort(s.chats[-1]) == "low"


@pytest.mark.parametrize("offered, want", [(["high", "low"], "low"), (["high", "low"], "high"), (["high", "none"], "low"), (["high", "none"], "high"), (None, "low"), (None, "high")])
async def test_a_refusal_that_passes_by_itself_changes_nothing(ark, at, offered, want):
    """One company of several did not take it, or it was the weather. How she thinks is the captain's to say, and stays."""
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=offered)}) as s:
        mind = at(s); await ask(ark, mind, effort=want); before = _effort(s.chats[-1]); s.answers = [behind()]
        with contextlib.suppress(EndpointError): await ask(ark, mind, effort=want)
        for w in (want, "high"): await ask(ark, mind, effort=w)
        assert _effort(s.chats[-2]) == before and _effort(s.chats[-1]) in ("high", True)


async def test_a_try_that_was_cut_short_proves_nothing(ark, at):
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"])}) as s:
        mind = at(s)
        for _ in range(3):
            s.answers = [behind(), HANG_UP]
            with pytest.raises(EndpointError): await ask(ark, mind, effort="low")
        s.answers = [behind(), wait(9)]; talk = asyncio.create_task(ask(ark, mind, effort="low")); await asyncio.sleep(.3); talk.cancel()
        with pytest.raises(asyncio.CancelledError): await talk
        assert ark.endpoints._habits[("home", "a/b")] == {"aside"} and (await ask(ark, mind, effort="low"))["text"] == "ok" and _effort(s.chats[-1]) == "none"


async def test_two_at_once_go_one_step_and_not_two(ark, at):
    """Both had asked before either was refused."""
    def strict(body): return say("Fine.") if _effort(body) != "none" else behind()
    async with OpenAILike("openrouter", **{"a/b": Row(efforts=["high", "none"])}) as s:
        mind = at(s); s.answers = [strict] * 20
        for _ in range(3): assert [a["text"] for a in await asyncio.gather(*(ask(ark, mind, effort="low") for _ in range(4)))] == ["Fine."] * 4
        assert ark.endpoints._habits[("home", "a/b")] >= {"aside", "awake"} and "plain" not in ark.endpoints._habits[("home", "a/b")] and None not in map(_effort, s.chats)


def _plain(t: str) -> str:
    t = re.sub(r"(?:\\x[0-9a-f]{2})+", lambda m: bytes.fromhex(m[0].replace("\\x", "")).decode(errors="replace"), re.sub(r"\\+u([0-9a-f]{4})", lambda m: chr(int(m[1], 16)), t).replace("\\n", " "))
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", html.unescape(html.unescape(unquote(t)))))


async def _refused(ark, at, caplog, kind: str, answer, past: list[dict]) -> str:
    """What the captain reads and what the log keeps."""
    caplog.set_level("INFO"); caplog.clear()
    async with OpenAILike(kind, m=Row(loaded=True)) as s:
        mind = at(s, "m"); s.answers = [answer]
        with pytest.raises(EndpointError) as x: await ask(ark, mind, past)
    assert not x.value.sentence.rstrip().endswith(":"); return _plain("\n".join([x.value.sentence, *(r.getMessage() for r in caplog.records if r.name.startswith("ark"))]))


def _asked(**args) -> list[dict]: return [*HELLO, {"role": "assistant", "content": None, "tool_calls": [{"id": "a", "type": "function", "function": {"name": "say", "arguments": json.dumps(args)}}]}, {"role": "tool", "tool_call_id": "a", "content": "Said."}]


@pytest.mark.parametrize("hers", ["I don't know if Kimi likes me.", 'She said "never" and I cried a bit.', "First line\nand the second one", "I am a little afraid of the dark", "Ich küsse Jörg für fünf Äpfel", "Kimi, forgive me", "Forgive me", "我从来没有告诉任何人我害怕柠檬树", "私は誰にも言わなかったけど、レモンの木がこわい", "ฉันไม่เคยบอกใคร"])
@pytest.mark.parametrize("kind", ["openrouter", "openai"])
async def test_what_she_wrote_is_not_repeated(ark, at, caplog, hers, kind):
    """A server stumbles over a message and shows it. What is said behind a shut door is thrown away at bedtime, and a log is not."""
    pieces = {_plain(hers), *(_plain(hers)[i:i + 14] for i in range(0, len(_plain(hers)) - 13))}
    for past in ([HELLO[0], {"role": "user", "content": hers}], _asked(text=hers), _asked(votes={hers: 3}), [HELLO[0], {"role": "user", "content": [{"type": "text", "text": hers}, PICTURE]}], [*HELLO, {"role": "assistant", "content": "Hm.", "reasoning_content": hers}, HELLO[1]]):
        if "votes" in str(past) and hers == "Forgive me": continue          # the name of a thing she counts, and only two words of it
        for words in (f"Invalid content: '{hers}'", f'Invalid content: "{hers}"', f"Invalid content: {hers}", hers, f"Could not read “{hers}” in message 3", f"Could not read „{hers}“ in message 3", str([{"type": "missing", "loc": ("body", 3), "msg": "Field required", "input": hers}]), json.dumps({"message": f"Bad text `{hers}` here"}),
                      json.dumps({"detail": [{"msg": hers, "loc": ["body", 1]}]}), "Upstream said: " + json.dumps({"message": f"Invalid content: {hers}"}), "Invalid content: " + html.escape(hers), "Invalid content: " + hers.replace("\n", "\\n"), "Invalid content: " + quote(hers), f"Invalid content: {hers.upper()}", f"The model did not start: {hers}",
                      f"Invalid content: {hers.encode()}", "Invalid content: " + html.escape(html.escape(hers)), "Invalid content: " + unicodedata.normalize("NFD", hers)):
            shown = await _refused(ark, at, caplog, kind, behind(raw=words) if kind == "openrouter" else Error(400, words), past); assert not [p for p in pieces if p.lower() in shown.lower()], (words, shown)


def test_it_is_cut_in_the_middle_of_a_letter():
    """Python writes such a letter as three pieces, and the sentence ends after 200."""
    e = Endpoint("home", "openai", "http://x")
    for hers in ("我从来没有告诉任何人我害怕柠檬树", "私は誰にも言わなかったけど、レモンの木がこわい", "ฉันไม่เคยบอกใคร"):
        for front in range(150):
            for back in (0, 1, 2, 5): shown = _plain(trouble(e, 400, f"{'x' * front} text {str(hers.encode())[:-back or None]}".encode(), {}, [{"role": "user", "content": hers}]).sentence).replace("\ufffd", ""); assert not any(hers[i:i + 3] in shown for i in range(len(hers) - 2)), (front, back, shown)


@pytest.mark.parametrize("kind", ["openrouter", "openai"])
async def test_what_else_of_hers_is_not_repeated(ark, at, caplog, kind):
    refused = lambda words, past: _refused(ark, at, caplog, kind, behind(raw=words) if kind == "openrouter" else Error(400, words), past)
    assert "8852" not in await refused("Bad arguments: door=4711, safe=8852, left=23", _asked(door=4711, safe=8852, left=23))
    hers = "I never told anybody that I am afraid of the lemon tree"          # she is writing it at this moment, and nobody has it yet but the server
    for wrote in (say, think): assert "afraid" not in await _refused(ark, at, caplog, kind, [*wrote(f"Dear diary. {hers}"), *raw({"error": {"message": f"This cannot be read: {hers}", "code": 500}})], HELLO)
    deep = "x"
    for _ in range(600): deep = [deep]
    assert "Too many tools" in await refused("Too many tools", _asked(text=deep))
    if kind == "openrouter": assert "never told" not in await _refused(ark, at, caplog, kind, Error(400, "Provider returned error", more={"metadata": {"provider_name": "I never told anybody", "raw": "Bad"}}), [HELLO[0], {"role": "user", "content": hers}])


@pytest.mark.parametrize("status", [400, 401, 500])
def test_a_key_that_a_server_repeats(caplog, monkeypatch, status):
    caplog.set_level("INFO"); monkeypatch.setenv("ITS_KEY", key := "sk-or-v1-0123456789")
    x = trouble(Endpoint("home", "openai", "http://127.0.0.1:9", key_env="ITS_KEY"), status, json.dumps({"error": {"message": f"Malformed token: {key}"}}).encode(), {}); assert "Malformed" in caplog.text and "0123" not in x.sentence + caplog.text


@pytest.mark.parametrize("beside, said", [({"raw": "[" * 100000}, "…"), ({"raw": " \n "}, "Provider returned error"), ({"raw": "<!DOCTYPE html><html><body>Bad gateway</body></html>"}, "…"), ({"raw": '{"statusCode": 400, "error": "Bad Request", "message": "Too many tools"}'}, "Too many tools"),
                                          ({"raw": None, "provider_code": "invalid_request_error"}, "invalid_request_error"), ({"raw": 7}, "Provider returned error"), ({"headers": {"Retry-After": int("1" + "0" * 400)}}, "Provider returned error")])
async def test_strange_things_beside_an_error(ark, at, beside, said):
    async with OpenAILike("openrouter", **{"a/b": Row()}) as s:
        mind = at(s); s.answers = [behind(**beside)]
        with pytest.raises(EndpointError) as x: await ask(ark, mind)
        assert x.value.sentence == f"Mistral (through OpenRouter) did not accept that: {said}"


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


@pytest.mark.parametrize("n", [1, 5, 10_000])
def test_compaction_and_held_thought_tags_stay_out_of_text(n):
    for open_t, close_t in (("<compaction>", "</compaction>"), ("<compact_summary>", "</compact_summary>"), ("<conversation_summary>", "</conversation_summary>"),
                            ("<session_summary>", "</session_summary>"), ("<context_summary>", "</context_summary>"), ("<thought>", "</thought>")):
        assert run(f"{open_t}SECRET_SUMMARY{close_t}Hello!", n) == {"text": "Hello!", "thought": "SECRET_SUMMARY", "calls": []}
    # A code fence or tool tag inside an un-opened thinking block sets `held`, yet `</think>` must still move all of it into thought.
    a = run('Check ```json\n{"a": 1}\n``` first.</think>\nHello!', n)
    assert a == {"text": "\nHello!", "thought": 'Check ```json\n{"a": 1}\n``` first.', "calls": []}
    b = run('<tool_call>{"name": "say", "arguments": {"text": "SECRET"}}</tool_call></think>Good morning.', n)
    assert b["text"] == "Good morning." and b["calls"] == [] and "SECRET" in b["thought"]
    c = run("Code:\n```python\nx = 1\n```\n<think>SECRET_NOTE</think>Done.", n)
    assert c == {"text": "Code:\n```python\nx = 1\n```\nDone.", "thought": "SECRET_NOTE", "calls": []}
    # Closed fenced code blocks containing </think> or <thought>...</thought> must stay intact.
    py = 'Here is the helper:\n```python\ndef clean(s):\n    return s.split("</think>")[-1]\n```\nHope that helps!'
    assert run(py, n) == {"text": py, "thought": "", "calls": []}
    xml = "Example:\n```xml\n<thought>example</thought>\n```\nAll set."
    assert run(xml, n) == {"text": xml, "thought": "", "calls": []}
