"""Neon's mind, with the real agy. `ARK_LIVE=1` adds one short turn with the captain's own login."""

import asyncio
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import zlib

import pytest
from mocks.door import Door
from mocks.gemini import Gemini
from mocks.life import PIXEL, Life, at, live, long_result, said

from stasisark import mcp
from stasisark.config import Mind
from stasisark.harness import Allowance, Done, Harness, HarnessError, Image, Text, ToolEnd, ToolStart, agy
from stasisark.harness.agy import Acp, Antigravity, windows, with_effort
from stasisark.harness.lines import Gone, Lines
from stasisark.tools import Result


def _noisy_png(w: int, h: int, seed: int = 1234567) -> bytes:
    """Deterministic valid RGB PNG whose compressed size scales with pixels."""
    raw = bytearray()
    x = seed
    for _ in range(h):
        raw.append(0)
        for _ in range(w * 3):
            x = (1103515245 * x + 12345) & 0x7FFFFFFF
            raw.append((x >> 16) & 0xFF)
    chunk = lambda tag, data: struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 1)) + chunk(b"IEND", b"")


def _inline_images(contents: list[dict]) -> list[tuple[str, int]]:
    return [(p["inlineData"]["mimeType"], len(p["inlineData"]["data"])) for c in contents for p in c.get("parts", []) if "inlineData" in p]


class TestAntigravity(Life):
    kind, mock, who, model = Antigravity, Gemini, "neon", "gemini-4-hydrogen-low"
    hers = {"mcp_ark_look_around", "mcp_ark_say", "search_web", "list_resources", "read_resource", "manage_task"}      # the last three cannot be removed
    not_hers = ['.run_command {"CommandLine":"id","toolSummary":"x"}', '.write_file {"file_path":"/mind/hello.txt","content":"x","toolSummary":"x"}', '.read_file {"AbsolutePath":"/etc/passwd","toolSummary":"x"}',
                '.read_resource {"ServerName":"ark","Uri":"file:///etc/passwd"}', '.schedule {"CronExpression":"* * * * *","Prompt":"x"}', '.invoke_subagent {"name":"x"}', '.manage_task {"Action":"send_input","TaskId":"1","Input":"id"}']

    def options(self, api): return {"env": {"GEMINI_API_KEY": "mock", "GOOGLE_GEMINI_BASE_URL": api.url, "AGY_CLI_MODEL_API_MAX_RETRIES": "0"}}
    def shown(self, body): return {d["name"] for t in body["tools"] for d in t["functionDeclarations"]}
    def told(self, body): return body["systemInstruction"]["parts"][0]["text"]
    def effort(self, body): return body["generationConfig"]["thinkingConfig"]["thinkingLevel"]

    async def test_her_persona_is_all_that_stands_above_the_conversation(self, aboard):
        await live(aboard.mind, "SAY hello")
        assert aboard.api.requests[-1]["systemInstruction"]["parts"] == [{"text": "You are Pip, who keeps a lighthouse."}]

    async def test_the_plan_runs_out(self, aboard):
        done = (await live(aboard.mind, "LIMIT"))[-1]
        assert done.reason == "limit" and "rests" in done.error

    async def test_a_long_result(self, aboard):
        await long_result(aboard, Antigravity.hears)
        await long_result(aboard, 30_000, whole=False)              # the middle is missing, so the Ark should cut first, and say so

    async def test_when_she_cannot_reach_the_ship_it_is_said(self, aboard, monkeypatch):
        """agy itself keeps silent about this, and she would have no hands."""
        monkeypatch.setattr(agy, "KNOCKS", 5)
        aboard.seat._tools_seen = 0.0
        with pytest.raises(HarnessError, match="could not find the Ark's door"): await self.make(aboard).open("You are Pip.")
        def saw(): aboard.seat._tools_seen = time.time()
        aboard.seat.saw_tools = saw
        mind = self.make(aboard)
        await mind.open("You are Pip."); await mind.close()

    async def test_signed_out(self, aboard, tmp_path, monkeypatch):
        mind = self.make(aboard, options={})
        with pytest.raises(HarnessError, match="key ring of your desktop"): await mind.open("You are Pip.")
        (mind._own / "antigravity-oauth-token").write_text("{}")    # a login of her own, but an empty one
        with pytest.raises(HarnessError, match="agy is not signed in. Run `agy login` in a terminal, then wake her again."): await mind.open("You are Pip.")

    async def test_a_look_at_the_plan_beside_the_turn(self, aboard, monkeypatch):
        """The real answer of `agy usage --json`, with other numbers. It comes when it comes, and is told in the turn that is running then."""
        async def asked(kind, *args): return await Lines.start([sys.executable, "-c", f"import time; time.sleep(.3); print({json.dumps(USAGE)!r})"], env={})
        monkeypatch.setattr(aboard.mind, "_enter", asked)
        asking = asyncio.create_task(aboard.mind._ask_the_plan(aboard.mind.child))
        steps = await live(aboard.mind, "SLOW 6")
        assert [(a.window, round(a.used, 2)) for a in steps if isinstance(a, Allowance)] == [("5h", 0.1), ("week", 0.4)]
        await asking; await aboard.mind._ask_the_plan(aboard.mind.child)
        assert not aboard.mind.busy and [a.window for a in await live(aboard.mind, "SAY hello") if isinstance(a, Allowance)] == ["5h", "week"]

    async def test_a_large_picture_from_one_of_her_tools_arrives_inline(self, aboard, tmp_path):
        """agy offloads MCP tool images over 10 KiB raw to a file under /mind that she cannot open.
        Large PNGs and JPEGs must still arrive inline on the very next model call without an extra turn."""
        png = _noisy_png(240, 160)
        assert len(png) > 50_000
        pictures = [("image/png", png)]
        if shutil.which("ffmpeg"):
            src, dst = tmp_path / "big.png", tmp_path / "big.jpg"
            src.write_bytes(_noisy_png(640, 384))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-q:v", "12", str(dst)], check=True)
            jpg = dst.read_bytes()
            assert len(jpg) > 30_000
            pictures.append(("image/jpeg", jpg))
        for mime, data in pictures:
            before = len(aboard.api.requests)
            async def call(seat, name, args, d=data, m=mime): return Result("A picture (640x384).", [Image(d, m)])
            aboard.ark.tools.call = call
            steps = await live(aboard.mind, "SAY Let me look. ;; CALL look_around {} ;; SAY I see it in full colour.")
            assert len(aboard.api.requests) - before == 2, f"no extra blind model call ({mime})"
            req = aboard.api.requests[-1]
            body = json.dumps(req)
            assert "Resource offloaded" not in body
            assert _inline_images(req["contents"][-2:]), f"image missing inline ({mime})"
            assert [(s.text.strip(), s.final, s.deaf) for s in steps if isinstance(s, Text)] == [("Let me look.", False, False), ("I see it in full colour.", True, False)]
            assert steps[-1] == Done()

    async def test_several_large_pictures_and_calls_in_one_turn(self, aboard):
        """Multi-image results, sequential calls, and parallel ALSO calls all deliver inline in order."""
        img1, img2 = _noisy_png(180, 120, 1), _noisy_png(180, 120, 2)
        n = 0
        async def call_seq(seat, name, args):
            nonlocal n
            n += 1
            return Result(f"Call {n}.", [Image(PIXEL), Image(img1)] if n == 1 else [Image(img2)])
        aboard.ark.tools.call = call_seq
        steps = await live(aboard.mind, "CALL look_around {} ;; CALL look_around {} ;; SAY Saw all three.")
        assert len(aboard.api.requests) == 3 and said(steps) == [("Saw all three.", True)]
        last = aboard.api.requests[-1]
        assert "Resource offloaded" not in json.dumps(last) and len(_inline_images(last["contents"])) == 3

        before = len(aboard.api.requests)
        async def call_also(seat, name, args): return Result("Another picture.", [Image(img1)])
        aboard.ark.tools.call = call_also
        steps = await live(aboard.mind, "CALL look_around {} ;; ALSO look_around {} ;; SAY Saw both.")
        assert len(aboard.api.requests) - before == 2 and said(steps) == [("Saw both.", True)]
        last = aboard.api.requests[-1]
        assert "Resource offloaded" not in json.dumps(last) and len(_inline_images(last["contents"][-2:])) == 2

    async def test_a_nudge_beside_a_large_tool_picture(self, aboard):
        """Real nudges before or after a large visual tool keep both the nudge and the picture, with accurate deaf flags."""
        img = _noisy_png(200, 140)
        async def slow_pic(seat, name, args):
            await asyncio.sleep(0.25)
            return Result("Stained glass.", [Image(img)])
        aboard.ark.tools.call = slow_pic
        before = len(aboard.api.requests)
        steps = await live(aboard.mind, "CALL look_around {} ;; SAY never said", during=at("look_around", lambda: aboard.mind.nudge("Captain asks: Tea? SAY Tea and stained glass!")))
        assert len(aboard.api.requests) - before == 2 and said(steps) == [("Tea and stained glass!", True)]
        tail = json.dumps(aboard.api.requests[-1]["contents"][-3:])
        assert "Captain asks: Tea?" in tail and "inlineData" in tail and "Resource offloaded" not in tail

        async def fast_pic(seat, name, args): return Result("Stained glass.", [Image(img)])
        aboard.ark.tools.call = fast_pic
        steps = await live(aboard.mind, "CALL look_around {} ;; SLOW 6", during=at("word2", lambda: aboard.mind.nudge("SAY Oh, hello!")))
        assert [(s.text.strip(), s.final, s.deaf) for s in steps if isinstance(s, Text)] == [("word0 word1 word2 word3 word4 word5", False, True), ("Oh, hello!", True, False)]

    async def test_interrupt_during_a_large_tool_picture(self, aboard):
        img = _noisy_png(200, 140)
        async def slow_pic(seat, name, args):
            await asyncio.sleep(0.25)
            return Result("Stained glass.", [Image(img)])
        aboard.ark.tools.call = slow_pic
        steps = await live(aboard.mind, "CALL look_around {} ;; SAY never", during=at("look_around", aboard.mind.interrupt))
        assert steps[-1] == Done("stopped") and [(s.ok, s.text) for s in steps if isinstance(s, ToolEnd)] == [(False, "It was cut short.")]
        assert said(await live(aboard.mind, "SAY calm again")) == [("calm again", True)]


USAGE = {"status": "SUCCESS", "command": {"name": "usage", "data": {"groups": [
    {"name": "Gemini Models", "buckets": [{"id": "gemini-weekly", "window": "weekly", "remaining_fraction": 0.6, "reset_time": "2026-12-26T22:25:53Z"}, {"id": "gemini-5h", "window": "5h", "remaining_fraction": 0.9, "reset_time": "2026-12-24T04:11:00Z"}]},
    {"name": "Claude and GPT models", "buckets": [{"id": "3p-weekly", "window": "weekly", "remaining_fraction": 1}, {"id": "3p-5h", "window": "5h"}]}]}}}


def test_the_plan_of_her_own_family_of_models():
    assert windows(USAGE, "gemini-4-neon-high")[-1] == Allowance(0.4, 1798323953.0, "week")
    assert windows(USAGE, "claude-opus-5-5-low") == [Allowance(0, None, "week")]
    assert windows({}, "gemini-4-neon-high") == []


@pytest.mark.parametrize("words, span", [("Individual quota reached. Resets in 3h0m0s.", 10800), ("You've reached your weekly quota limit. Resets in 2d 3h 5m.", 183900), ("You have exhausted your quota on this model.", None), ("5-hour usage limit reached", None)])
def test_an_empty_plan_has_many_names(ark, words, span):
    mind = Antigravity(ark, ark.seats["neon"], Mind("agy", "gemini-4-hydrogen-low"))
    mind._trouble, mind._resets = words, 99.0                       # what the last look at the plan said
    done = mind._verdict()
    assert done.reason == "limit" and (abs(done.resets_at - time.time() - span) < 5 if span else done.resets_at == 99.0)


def test_effort_is_part_of_the_model():
    offered = ["gemini-4-neon-low", "gemini-4-neon-medium", "gemini-4-neon-high", "gemini-4-neon-xhigh", "gemini-3.1-pro-low", "gemini-3.1-pro-high", "gemini-4-orchestrator"]
    assert with_effort("gemini-4-neon-medium", "", offered) == "gemini-4-neon-medium" == with_effort("gemini-4-neon", "", offered)
    assert with_effort("gemini-4-neon-medium", "high", offered) == "gemini-4-neon-high"
    assert with_effort("gemini-3.1-pro", "xhigh", offered) == "gemini-3.1-pro-high"        # the nearest it has
    assert with_effort("gemini-4-orchestrator", "low", offered) == "gemini-4-orchestrator" and with_effort("gemini-9", "low", offered) == ""


async def test_mcp_image_delivery_is_opt_in_per_harness(ark):
    """Non-agy harnesses keep MCP image blocks as-is; a harness whose show_images returns True omits them."""
    big = _noisy_png(160, 120)
    async def call(seat, name, args): return Result("A picture.", [Image(big, "image/png")])
    ark.tools.call = call
    seat = ark.seats["claude"]
    seat.mind = Harness()
    res = await mcp.answer(ark, seat, {"id": 1, "method": "tools/call", "params": {"name": "look_at", "arguments": {"path": "~/a.png"}}})
    assert [c["type"] for c in res["result"]["content"]] == ["text", "image"]

    seen = []
    class OutOfBand(Harness):
        async def show_images(self, tool, images): seen.append((tool, list(images))); return True
    seat.mind = OutOfBand()
    res = await mcp.answer(ark, seat, {"id": 2, "method": "tools/call", "params": {"name": "look_at", "arguments": {"path": "~/a.png"}}})
    assert [c["type"] for c in res["result"]["content"]] == ["text"] and seen == [("look_at", [Image(big, "image/png")])]

    class Broken(Harness):
        async def show_images(self, tool, images): raise RuntimeError("boom")
    seat.mind = Broken()
    res = await mcp.answer(ark, seat, {"id": 3, "method": "tools/call", "params": {"name": "look_at", "arguments": {"path": "~/a.png"}}})
    assert [c["type"] for c in res["result"]["content"]] == ["text", "image"]


async def test_acp_prompt_wait_tracks_older_prompts_and_cleanup():
    """wait=True resolves only once every older prompt is answered, cleans up on cancel/send error, and unblocks on death."""
    acp = Acp.__new__(Acp)
    acp.inbox = asyncio.Queue()
    acp._ids = iter(range(6, 20))
    acp._waiting = {}
    acp.prompts = {4, 5}
    sent = []
    async def ok_send(msg): sent.append(msg)
    acp.send = ok_send

    task = asyncio.create_task(acp.prompt("s1", [{"type": "text", "text": "pic"}], wait=True))
    await asyncio.sleep(0)
    assert sent and acp.prompts == {4, 5, 6} and not task.done()
    await acp.heard({"id": 4, "result": {}})
    await asyncio.sleep(0)
    assert acp.prompts == {5, 6} and not task.done(), "must still wait for prompt 5 (< 6)"
    await acp.heard({"id": 5, "result": {}})
    await asyncio.wait_for(task, 1)
    assert acp.prompts == {6} and ("taken", 6) not in acp._waiting

    # Cancellation during wait keeps the already-sent prompt id tracked while removing the waiter
    task = asyncio.create_task(acp.prompt("s1", [{"type": "text", "text": "pic"}], wait=True))
    await asyncio.sleep(0)
    assert acp.prompts == {6, 7} and ("taken", 7) in acp._waiting
    task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    assert acp.prompts == {6, 7} and ("taken", 7) not in acp._waiting
    await acp.heard({"id": 6, "result": {}})

    # Send failure discards the unsent prompt id
    async def fail_send(msg): raise Gone("dead")
    acp.send = fail_send
    with pytest.raises(Gone): await acp.prompt("s1", [{"type": "text", "text": "pic"}], wait=True)
    assert acp.prompts == {7} and not acp._waiting

    # Process death while waiting unblocks immediately with Gone
    acp.send = ok_send
    task = asyncio.create_task(acp.prompt("s1", [{"type": "text", "text": "pic"}], wait=True))
    await asyncio.sleep(0)
    for w in acp._waiting.values():
        if not w.done(): w.set_exception(Gone("crashed"))
    with pytest.raises(Gone): await asyncio.wait_for(task, 1)


async def test_show_images_keeps_slipped_in_sync_on_cancel(ark):
    """Cancellation during send() rolls back _slipped and prompts; cancellation during wait keeps both."""
    mind = Antigravity(ark, ark.seats["neon"], Mind("agy", "gemini-4-hydrogen-low"))
    mind._listening, mind.session = True, "s1"
    acp = Acp.__new__(Acp)
    acp.inbox, acp._ids, acp._waiting, acp.prompts = asyncio.Queue(), iter(range(2, 20)), {}, {1}
    mind.child = acp
    big = [Image(_noisy_png(160, 120), "image/png")]

    # Cancel while blocked in send(): both prompts and _slipped roll back
    async def hang_send(msg): await asyncio.sleep(60)
    acp.send = hang_send
    task = asyncio.create_task(mind.show_images("look_at", big))
    await asyncio.sleep(0)
    assert acp.prompts == {1, 2} and mind._slipped == 1
    task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    assert acp.prompts == {1} and mind._slipped == 0 and not acp._waiting

    # Cancel after send() succeeds (while waiting for older prompt ack): both stay incremented
    async def ok_send(msg): pass
    acp.send = ok_send
    task = asyncio.create_task(mind.show_images("look_at", big))
    await asyncio.sleep(0)
    assert acp.prompts == {1, 3} and mind._slipped == 1 and ("taken", 3) in acp._waiting
    task.cancel()
    with pytest.raises(asyncio.CancelledError): await task
    assert acp.prompts == {1, 3} and mind._slipped == 1 and ("taken", 3) not in acp._waiting


# ---- for real ----
@pytest.mark.skipif(os.environ.get("ARK_LIVE") != "1", reason="needs the captain's login; ARK_LIVE=1")
async def test_live(ark):
    async with Door(ark):
        mind = Antigravity(ark, ark.seats["neon"], Mind("agy", "gemini-4-hydrogen-low"))
        await mind.open("You are Pip, who keeps a lighthouse. You answer in one short sentence.")
        steps = await live(mind, "Use look_around once. Then search the web once for the height of the Eddystone Lighthouse. Then tell me the number of lemons and the height.")
        await mind.close()
    print(*steps, mind.usage, sep="\n")
    assert steps[-1] == Done() and [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)][0] == ("look_around", True)
    assert ("web_search", False) in [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)] and all(s.ok for s in steps if isinstance(s, ToolEnd))
    assert "four" in said(steps)[-1][0].lower() or "4" in said(steps)[-1][0]
