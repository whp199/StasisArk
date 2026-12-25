"""Astra's mind, with the real codex. `ARK_LIVE=1` adds one short turn with the captain's own login."""

import asyncio
import contextlib
import json
import os
import time

import pytest
from mocks.door import Door
from mocks.life import Life, live, long_result, said, too_slow
from mocks.openai import Logins, OpenAI, login, parts, tool_names

from stasisark.config import Mind
from stasisark.harness import Allowance, Done, HarnessError, ToolEnd, ToolStart, cell
from stasisark.harness.codex import Codex
from stasisark.harness.lines import Refused

pytestmark = pytest.mark.skipif(not cell.find("codex"), reason="codex is not installed")


class TestCodex(Life):
    kind, mock, who, model = Codex, OpenAI, "astra", "gpt-6-luna"
    hers = {"mcp__ark.look_around", "mcp__ark.say", "functions.exec", "functions.wait", "functions.request_user_input_async"}      # the last three cannot be removed
    not_hers = ['.exec_command {"cmd":"id"}', '.shell {"command":["id"]}', '.view_image {"path":"/etc/passwd"}', '.spawn_agent {"message":"x"}']

    def options(self, api): return {"env": {"MOCK_KEY": "mock"}, "config": {"model_provider": "mock", "model_providers": {"mock": {"name": "mock", "base_url": f"{api.url}/v1", "wire_api": "responses", "env_key": "MOCK_KEY", "request_max_retries": 0, "stream_max_retries": 0}}}}
    def shown(self, body): return tool_names(body)
    def told(self, body): return "\n".join(t for i in body["input"] if i.get("role") == "developer" for t in parts(i.get("content")))
    def effort(self, body): return body["reasoning"]["effort"]

    async def script(self, aboard, code):
        """What a line of JavaScript in Codex's own `exec` gives back to the model."""
        await live(aboard.mind, f"CALL JS {code} ;; SAY Well.")
        return json.dumps([i for i in aboard.api.requests[-1]["input"] if i.get("type") == "custom_tool_call_output"][-1]["output"])

    async def test_the_tool_that_cannot_be_removed_opens_no_door(self, aboard):
        inside = await self.script(aboard, "text(ALL_TOOLS.map(t => t.name).join(' '))")
        assert "apply_patch" in inside and not any(w in inside for w in ("exec_command", "shell", "view_image", "spawn", "sleep", "browser"))
        refused = await self.script(aboard, r"text(await tools.apply_patch('*** Begin Patch\n*** Add File: /mind/hello.txt\n+x\n*** End Patch'))")
        assert "No execution environment" in refused and not (aboard.seat.harness_dir / "hello.txt").exists()

    async def test_the_plan_is_told_once_and_runs_out(self, aboard):
        steps = await live(aboard.mind, "CALL look_around {} ;; SAY Four lemons.")
        assert [(a.window, a.used) for a in steps if isinstance(a, Allowance)] == [("week", 0.03), ("5h", 0.18)]
        done = (await live(aboard.mind, "LIMIT"))[-1]
        assert done.reason == "limit" and 3500 < done.resets_at - time.time() < 3700 and "rests" in done.error

    async def test_a_long_result_arrives_whole(self, aboard): await long_result(aboard, Codex.hears)

    async def test_how_long_a_tool_may_take(self, aboard, monkeypatch): await too_slow(self, aboard, monkeypatch)


# ---- signing in ----
@pytest.fixture
def captains(tmp_path, monkeypatch):
    """A pretend home of the captain's Codex, with a pretend login in it."""
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9"); monkeypatch.setenv("CODEX_HOME", str(tmp_path / "captain"))
    (tmp_path / "captain").mkdir()
    (tmp_path / "captain" / "auth.json").write_text(json.dumps(login(1))); (tmp_path / "captain" / "history.jsonl").write_text("private")
    return tmp_path / "captain"


async def test_the_captains_login_is_shared_and_renewed_in_his_own_file(ark, captains):
    own = ark.seats["neon"].harness_dir / "codex"                   # and whoever has a login of her own keeps to it
    own.mkdir(); (own / "auth.json").write_text(json.dumps(login(99)))
    async with Logins() as page, Door(ark):
        mind = Mind("codex", "gpt-6-luna", options={"env": {"CODEX_REFRESH_TOKEN_URL_OVERRIDE": f"{page.url}/oauth/token", "CODEX_APP_SERVER_CHATGPT_BASE_URL": f"{page.url}/backend-api"}})
        astra, twin, loner = (Codex(ark, ark.seats[who], mind) for who in ("astra", "claude", "neon"))
        await asyncio.gather(*(who.open("You are Pip.") for who in (astra, twin, loner)))
        for who in (astra, twin, astra):            # each finds what the other renewed; nobody uses an old one again
            with contextlib.suppress(Refused): await who.child.request("account/read", {"refreshToken": True})      # it also asks for things this page does not have
            assert json.loads((captains / "auth.json").read_text())["tokens"]["refresh_token"] == f"renew-{page.n}"
        assert page.n > 1 and page.reused == 0
        assert sorted(os.listdir(captains))[:2] == ["auth.json", "auth.json.lock"] and (captains / "history.jsonl").read_text() == "private"
        assert not (own / "auth.json").is_symlink() and json.loads((own / "auth.json").read_text())["tokens"]["refresh_token"] == "renew-99"
        await asyncio.gather(*(who.close() for who in (astra, twin, loner)))


async def test_signed_out(ark, captains):
    (captains / "auth.json").unlink()
    async with Door(ark):
        with pytest.raises(HarnessError, match="Codex is not signed in. Run `codex login` in a terminal, then wake her again."): await Codex(ark, ark.seats["astra"], Mind("codex", "gpt-6-luna")).open("You are Pip.")


# ---- for real ----
@pytest.mark.skipif(os.environ.get("ARK_LIVE") != "1", reason="needs the captain's login; ARK_LIVE=1")
async def test_live(ark):
    async with Door(ark):
        mind = Codex(ark, ark.seats["astra"], Mind("codex", "gpt-6-luna", "low"))
        await mind.open("You are Pip, who keeps a lighthouse. You answer in one short sentence.")
        steps = await live(mind, "Use look_around once. Then search the web once for the height of the Eddystone Lighthouse. Then tell me the number of lemons and the height.")
        await mind.close()
    print(*steps, mind.usage, sep="\n")
    assert steps[-1] == Done() and any(isinstance(s, Allowance) for s in steps) and [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)][0] == ("look_around", True)
    assert ("web_search", False) in [(s.name, s.ours) for s in steps if isinstance(s, ToolStart)] and all(s.ok for s in steps if isinstance(s, ToolEnd))
    assert "four" in said(steps)[-1][0].lower() or "4" in said(steps)[-1][0]
