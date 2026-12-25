"""Neon's mind, with the real agy. `ARK_LIVE=1` adds one short turn with the captain's own login."""

import asyncio
import json
import os
import sys
import time

import pytest
from mocks.door import Door
from mocks.gemini import Gemini
from mocks.life import Life, live, long_result, said

from stasisark.config import Mind
from stasisark.harness import Allowance, Done, HarnessError, ToolEnd, ToolStart, agy
from stasisark.harness.agy import Antigravity, windows, with_effort
from stasisark.harness.lines import Lines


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
