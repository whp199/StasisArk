"""Claude's mind, with the real Claude Code. `ARK_LIVE=1` adds one short turn with the captain's own login."""

import asyncio
import json
import os
import time
from types import SimpleNamespace

import pytest
from mocks.anthropic import Anthropic
from mocks.door import Door
from mocks.life import NOWHERE, Life, live, long_result, said, too_slow

from stasisark.config import Mind
from stasisark.harness import Allowance, Done, HarnessError, ToolEnd, ToolStart, cell, claude
from stasisark.harness.claude import ClaudeCode

pytestmark = pytest.mark.skipif(not cell.find("claude"), reason="claude is not installed")


class TestClaude(Life):
    kind, mock, who, model = ClaudeCode, Anthropic, "claude", "haiku"
    hers = {"mcp__ark__look_around", "mcp__ark__say", "WebSearch"}
    not_hers = ['.Bash {"command":"id"}', '.Write {"file_path":"/mind/hello.txt","content":"x"}', '.Read {"file_path":"/etc/passwd"}', '.Task {"description":"x","prompt":"x","subagent_type":"general-purpose"}', '.CronCreate {"cron":"* * * * *","prompt":"x"}']

    def options(self, api): return {"env": {"ANTHROPIC_BASE_URL": api.url, "ANTHROPIC_API_KEY": "mock", "CLAUDE_CODE_MAX_RETRIES": "0"}}
    def shown(self, body): return {t["name"] for t in body["tools"]}
    def told(self, body): return "\n".join(b["text"] for b in body["system"][1:])         # the first is a label for the bill
    def effort(self, body): return body.get("output_config")

    async def test_nobody_counts_her_tokens_aloud(self, aboard):
        await live(aboard.mind, "CALL look_around {} ;; SAY hello")
        assert "tokens left" not in json.dumps(aboard.api.requests)

    async def test_a_long_result_arrives_whole(self, aboard): await long_result(aboard, ClaudeCode.hears - 100)

    async def test_how_long_a_tool_may_take(self, aboard, monkeypatch): await too_slow(self, aboard, monkeypatch)

    async def test_a_key_costs_money_and_every_turn_says_how_much(self, aboard):
        await live(aboard.mind, "SAY one"); first = aboard.mind.usage.turn_usd
        await live(aboard.mind, "CALL look_around {} ;; SAY two"); second = aboard.mind.usage.turn_usd
        assert 0 < first < second < 3 * first

    async def test_a_search_does_not_count_as_her_own_words(self, aboard):
        steps = await live(aboard.mind, "SEARCH lighthouses ;; SAY Pretty.")
        assert said(steps) == [("Pretty.", True)]                   # the helper that reads the results writes too


# ---- the captain's plan ----
@pytest.fixture
async def plan(ark, tmp_path, monkeypatch):
    """A pretend home of the captain's Claude Code, signed in to a plan, and the company's server for it."""
    home = tmp_path / "captain"
    (home / "projects").mkdir(parents=True); (home / "projects" / "diary.txt").write_text("private")
    sign_in(home, hours=9)
    (home / ".claude.json").write_text(json.dumps({"oauthAccount": {"accountUuid": "00000000-0000-4000-8000-000000000001", "organizationUuid": "00000000-0000-4000-8000-000000000002", "emailAddress": "nobody@example.com",
        "displayName": "Nobody", "fullName": "Nobody Example", "organizationName": "nobody@example.com's Organization", "profileFetchedAt": 1700000000000}}))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home)); monkeypatch.setenv("https_proxy", NOWHERE)
    async with Anthropic() as api, Door(ark):
        mind = ClaudeCode(ark, ark.seats["claude"], Mind("claude", "haiku", options={"env": {"ANTHROPIC_BASE_URL": api.url}}))
        yield SimpleNamespace(home=home, api=api, mind=mind)
        await mind.close()


def sign_in(home, hours):
    (home / ".credentials.json").write_text(json.dumps({"claudeAiOauth": {"accessToken": "pretend", "refreshToken": "pretend", "expiresAt": int((time.time() + hours * 3600) * 1000), "scopes": ["user:inference", "user:profile"], "subscriptionType": "max"}}))


async def test_she_is_not_told_who_pays(plan, monkeypatch):
    await plan.mind.open("You are Pip."); await live(plan.mind, "SAY hello")
    assert "nobody" not in json.dumps(plan.api.requests).lower() and plan.mind.usage.turn_usd == 0
    monkeypatch.setattr(claude, "PERSONAL", ())                     # and without our care she would be
    await plan.mind.open("You are Pip."); await live(plan.mind, "SAY hello")
    assert "nobody@example.com" in json.dumps(plan.api.requests[-1])


async def test_the_plan_is_told_and_runs_out(plan):
    await plan.mind.open("You are Pip.")
    assert [(a.window, a.used) for a in await live(plan.mind, "SAY hello") if isinstance(a, Allowance)] == [("5h", 0.25)]
    done = (await live(plan.mind, "LIMIT"))[-1]
    assert done.reason == "limit" and 3500 < done.resets_at - time.time() < 3700 and "rests" in done.error
    assert said(await live(plan.mind, "SAY rested")) == [("rested", True)]


async def test_when_the_plan_is_empty_the_captain_does_not_pay_for_more(plan):
    await plan.mind.open("You are Pip.")
    plan.api.overage = True
    steps = await live(plan.mind, "CALL look_around {} ;; CALL look_around {} ;; CALL look_around {} ;; SAY that was dear")
    assert steps[-1].reason == "limit" and len(plan.api.requests) <= 2


async def test_the_login_is_renewed_where_the_captain_keeps_it(plan):
    """The real page for renewals is out of reach here, but whoever renews takes a lock first, and the lock must be the captain's."""
    sign_in(plan.home, hours=-1)
    seen = set()
    async def watch():
        while True: seen.update(os.listdir(plan.home)); await asyncio.sleep(0.001)
    watching = asyncio.create_task(watch())
    await plan.mind.open("You are Pip."); await live(plan.mind, "SAY hello")
    watching.cancel()
    assert any(".oauth_refresh.lock" in name for name in seen)
    assert not list(plan.mind.folder.rglob(".credentials*")) and (plan.home / "projects" / "diary.txt").read_text() == "private"


async def test_a_login_of_her_own_is_enough(plan):
    own = plan.mind.folder / "claude"
    own.mkdir(); sign_in(own, hours=9); (plan.home / ".credentials.json").unlink()
    await plan.mind.open("You are Pip.")
    assert said(await live(plan.mind, "SAY hello")) == [("hello", True)] and "nobody" not in json.dumps(plan.api.requests).lower()


async def test_signed_out(plan):
    (plan.home / ".credentials.json").unlink()
    with pytest.raises(HarnessError, match="Claude Code is not signed in. Run `claude auth login` in a terminal, then wake her again."): await plan.mind.open("You are Pip.")
    (plan.home / ".credentials.json").write_text("{}")
    with pytest.raises(HarnessError, match="not signed in"): await plan.mind.open("You are Pip.")


# ---- for real ----
@pytest.mark.skipif(os.environ.get("ARK_LIVE") != "1", reason="needs the captain's login; ARK_LIVE=1")
async def test_live(ark):
    async with Door(ark):
        mind = ClaudeCode(ark, ark.seats["claude"], Mind("claude", "haiku", "low"))
        await mind.open("You are Pip, who keeps a lighthouse. You answer in one short sentence.")
        steps = await live(mind, "Use look_around once. Then search the web once for the height of the Eddystone Lighthouse. Then tell me the number of lemons and the height.")
        await mind.close()
    print(*steps, mind.usage, sep="\n")
    assert steps[-1] == Done() and any(isinstance(s, Allowance) for s in steps) and [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)][0] == ("look_around", True)
    assert ("web_search", False) in [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)] and all(s.ok for s in steps if isinstance(s, ToolEnd))
    assert "four" in said(steps)[-1][0].lower() or "4" in said(steps)[-1][0]
