"""Astra's mind: Codex, spoken to over its app-server's JSON-RPC.

`docs/HARNESSES.md` holds what was measured. The parts that shaped this file: her tools reach her as
plain functions only when they are named "direct only"; an interrupted answer is missing from
what she remembers unless it is put back; a refused login is only read again by a new process.
"""

from __future__ import annotations

import base64
import contextlib
import os
import time
import uuid
from pathlib import Path
from typing import Any, Iterator, Sequence

from ..reason import reason
from .base import Allowance, Delta, Done, HarnessError, Image, Step, compaction, compaction_lead
from .cell import LOGIN, STOPPING, InCell, Telling, enter, keep, shared_login
from .lines import Gone, Refused, Rpc

CONFIG = """
approval_policy = "never"
sandbox_mode = "read-only"
web_search = "live"
cli_auth_credentials_store = "file"
check_for_update_on_startup = false
project_doc_max_bytes = 0
tool_output_token_limit = 25000
include_permissions_instructions = false
include_apps_instructions = false
include_collaboration_mode_instructions = false
include_environment_context = false
suppress_unstable_features_warning = true
analytics.enabled = false
agents.enabled = false
skills.include_instructions = false
skills.bundled.enabled = false

[features]
{off}

[features.code_mode]
direct_only_tool_namespaces = ["mcp__ark"]

[mcp_servers.ark]
url = "{door}"
bearer_token_env_var = "ARK_TOKEN"
required = true
default_tools_approval_mode = "approve"
startup_timeout_sec = 30
tool_timeout_sec = {waits}
"""
OFF = ("shell_tool", "unified_exec", "shell_snapshot", "view_image", "image_generation", "apps", "plugins", "remote_plugin", "tool_suggest", "skill_mcp_dependency_install", "hooks",
       "memories", "goals", "sleep_tool", "computer_use", "browser_use", "browser_use_external", "in_app_browser", "daemon_auto_start", "daemon_updates", "statsig_gates",
       "instant_interrupt")                                     # with it, a word from somebody else would cut off and erase the sentence she is in
LOGIN_FILES = ("auth.json", "auth.lock")
WINDOWS = {300: "5h", 10080: "week"}
PATIENCE = 15                                                   # seconds without a network; left alone, Codex would wait for it all night


def store() -> Path: return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def words(text: str, images: Sequence[Image]) -> list[dict[str, Any]]:
    return [*({"type": "image", "url": f"data:{i.mime};base64,{base64.b64encode(i.data).decode()}"} for i in images), {"type": "text", "text": text, "text_elements": []}]


class Codex(InCell):
    name, command, login = "Codex", "codex", "codex login"
    vital, plan = ("turn/started", "item/completed", "turn/completed"), "account/rateLimits/updated"
    hears = 100_000

    def __init__(self, ark, seat, mind):
        super().__init__(ark, seat, mind)
        self._own = self.folder / "codex"
        self._turn = self._half = self._unkept = ""         # the running turn; words of an unfinished answer; the same words after an interruption
        self._total = 0
        self._alone: float | None = None                    # since when it has been trying to reach its servers
        self._gave_up = False
        self._told: dict[str, float] = {}                   # how full each window was when we last said so
        self._resets: float | None = None
        self._compacting = False

    def kept(self, session: str) -> bool: return any(self._own.glob(f"sessions/*/*/*/rollout-*{session}*"))

    def _hers(self) -> bool:
        """A login of her own, or another provider, with its own key in `env`."""
        auth = self._own / "auth.json"; return "model_provider" in (self.mind.options.get("config") or {}) or (auth.is_file() and not auth.is_symlink() and auth.stat().st_size > 0)

    def lacks(self) -> str: return super().lacks() or ("" if self._hers() or (store() / "auth.json").exists() else self.signed_out)

    async def wake(self) -> None:
        binds, path = self.program()
        config, auth = dict(self.mind.options.get("config") or {}), self._own / "auth.json"
        env = {"CODEX_HOME": "/mind/codex", "ARK_TOKEN": self.seat.token, **self.extra}
        elsewhere = "model_provider" in config
        if not self._hers():
            if not (store() / "auth.json").exists(): raise HarnessError(self.signed_out)
            binds += shared_login(store(), LOGIN_FILES)
            self._own.mkdir(parents=True, exist_ok=True)
            auth.unlink(missing_ok=True); auth.symlink_to(f"{LOGIN}/auth.json")
        keep(self._own / "config.toml", CONFIG.format(door=self.door, waits=self.waits, off="\n".join(f"{name} = false" for name in OFF)))
        self.child = await enter(Rpc, self.seat.id, self.folder, [path, "app-server"], env=env, binds=binds, name=self.name)
        about = {"model": self.mind.model or None, "cwd": f"/home/{self.seat.id}", "baseInstructions": self.persona, "config": config}
        try:
            await self.child.request("initialize", {"clientInfo": {"name": "client", "version": "1"}, "capabilities": {"experimentalApi": True}})
            await self.child.notify("initialized")
            if not elsewhere and not await self._signed_in(): raise HarnessError(self.signed_out)
            if self.session and self.kept(self.session): there = await self.child.request("thread/resume", {"threadId": self.session, "excludeTurns": True, **about})
            else: there = await self.child.request("thread/start", {"environments": [], **about})
        except (Gone, Refused, HarnessError) as e:
            await self.close()
            raise e if isinstance(e, HarnessError) else HarnessError(f"Codex did not start: {str(e)[:300] or 'it gave no reason'}.") from e
        self.session, self._total = there["thread"]["id"], 0

    async def _signed_in(self) -> bool:
        try: there = await self.child.request("account/read", {})
        except Refused as e: return "401" not in str(e)         # without a network this cannot be known yet
        return bool(there.get("account")) or not there.get("requiresOpenaiAuth")

    # ---- a turn ----
    async def say(self, text: str, images: Sequence[Image], effort: str | None) -> None:
        self._turn, self._half, self._alone, self._gave_up, self._compacting = "", "", None, False, False
        self._told.clear()
        if self._unkept:
            with contextlib.suppress(Refused):
                await self.child.request("thread/inject_items", {"threadId": self.session, "items": [{"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": self._unkept}]}]})
            self._unkept = ""
        await self.child.request("turn/start", {"threadId": self.session, "environments": [], "effort": effort or self.mind.effort, "summary": "auto", "input": self.missed() + words(text, images)})

    async def nudge(self, text: str, images: Sequence[Image] = ()) -> bool:
        if not self._listening or self._stopped: return False
        id = str(uuid.uuid4())
        self._unread[id] = words(text, images)
        try: await self.child.request("turn/steer", {"threadId": self.session, "expectedTurnId": self._turn, "clientUserMessageId": id, "input": self._unread[id]}, timeout=STOPPING)
        except (Gone, Refused):
            self._unread.pop(id, None)
            return False
        return True

    async def hush(self) -> None: await self.child.request("turn/interrupt", {"threadId": self.session, "turnId": self._turn}, timeout=STOPPING)

    def hear(self, m: dict[str, Any], tell: Telling) -> Iterator[Step]:
        method, p = m["method"], m.get("params") or {}
        if method == "turn/started": self._turn, self._listening, self._compacting = p["turn"]["id"], True, False
        elif method == "account/rateLimits/updated": yield from self._quota(p["rateLimits"])
        elif method == "turn/completed" and p["turn"]["id"] == self._turn:
            if self._half and not self._compacting and not compaction(self._half):
                self._unkept = self._half
                yield from tell.words(self._half)
            self._half, self._compacting = "", False
            yield self._verdict(p["turn"])
        elif p.get("turnId") != self._turn: return
        elif method == "error" and p.get("willRetry"): self._try_again(p["error"])
        elif method == "item/agentMessage/delta":
            if self._compacting: return
            self._half += p["delta"]
            if not compaction(self._half) and not compaction_lead(self._half): yield Delta(p["delta"])
        elif method == "item/reasoning/summaryTextDelta": yield Delta(p["delta"], "thought")
        elif method == "item/reasoning/summaryPartAdded" and p.get("summaryIndex"): yield Delta("\n\n", "thought")
        elif method == "item/started" and p["item"]["type"] == "contextCompaction": self._compacting = True
        elif method == "item/started" and p["item"]["type"] == "userMessage":
            if p["item"].get("clientId") in self._unread: tell.was = True; yield from tell._let_go()          # what she has said so far was said without it, so it is told first
            self._unread.pop(p["item"].get("clientId"), None)
        elif method == "item/started" and p["item"]["type"] == "mcpToolCall": yield from tell.start(p["item"]["id"], p["item"]["tool"], p["item"].get("arguments") or {}, p["item"]["server"] == "ark")
        elif method == "item/completed": yield from self._finished(p["item"], tell)
        elif method == "thread/tokenUsage/updated": self._count(p["tokenUsage"])

    def _try_again(self, error: dict[str, Any]) -> None:
        """Codex counts its attempts when a server answers with trouble, but it waits without end for a network."""
        now = time.monotonic()
        self._alone = None if trouble(error)[1] else self._alone or now
        if self._alone and now - self._alone > PATIENCE and not self._stopped: self._stopped = self._gave_up = True

    def _finished(self, item: dict[str, Any], tell: Telling) -> Iterator[Step]:
        kind, self._alone = item["type"], None
        if kind == "contextCompaction":
            self._compacting = False
            return
        if kind == "agentMessage":
            self._half = ""
            if self._compacting or item.get("phase") == "compaction" or item.get("isCompactSummary"): return
            text = item.get("text") or "\n".join(q.get("question", "") for q in item.get("questions") or [])
            if not compaction(text): yield from tell.words(text)
        elif kind == "mcpToolCall":
            said = "\n".join(c.get("text", "") for c in (item.get("result") or {}).get("content") or [] if c.get("type") == "text")
            yield from tell.end(item["id"], item.get("status") == "completed", said or (item.get("error") or {}).get("message", ""))
        elif kind == "webSearch":                               # what she looked for is only known when it is over
            action = item.get("action") or {}
            yield from tell.start(item["id"], "web_search", {"query": item.get("query") or action.get("url") or ""}, ours=False)
            yield from tell.end(item["id"], True, "\n".join(f"{r.get('title', '')} {r.get('url', '')}".strip() for r in item.get("results") or []))

    def _count(self, u: dict[str, Any]) -> None:
        last, total = u["last"], u["total"]["totalTokens"]
        self.usage.context_tokens, self.usage.context_limit = last["totalTokens"], u.get("modelContextWindow") or self.usage.context_limit
        if total != self._total: self.usage.turn_in += last["inputTokens"]; self.usage.turn_out += last["outputTokens"]
        self._total = total

    def _quota(self, limits: dict[str, Any]) -> Iterator[Step]:
        """After every answer Codex repeats this; only news is passed on, the tightest window last, where it is remembered."""
        for w in sorted((w for w in (limits.get("primary"), limits.get("secondary")) if w), key=lambda w: w["usedPercent"]):
            minutes, self._resets = w.get("windowDurationMins") or 0, w.get("resetsAt")
            window = WINDOWS.get(minutes, f"{minutes // 60}h")
            if self._told.get(window) != w["usedPercent"]:
                self._told[window] = w["usedPercent"]
                yield Allowance(w["usedPercent"] / 100, w.get("resetsAt"), window)

    def _verdict(self, turn: dict[str, Any]) -> Done:
        if turn["status"] == "interrupted": return Done("error", self.offline) if self._gave_up else Done("stopped")
        if turn["status"] != "failed": return Done()
        error = turn.get("error") or {}
        why, status = trouble(error)
        if why == "usageLimitExceeded": return Done("limit", "Codex's plan is used up for now. She rests until it comes back.", self._resets)
        if why == "contextWindowExceeded": return Done("full", "Her head is full. A new session, with her diary at hand, clears it.")
        if why == "unauthorized" or status in (401, 403): return Done("error", self.signed_out)
        if why == "modelNotFound" or status == 404: return Done("error", f"This login has no model called {self.mind.model}. Choose another one for her.")
        if why == "rateLimitExceeded" or status == 429: return Done("error", "OpenAI's servers ask for a pause. Try again in a minute.")
        if why in ("serverOverloaded", "internalServerError") or (status or 0) >= 500: return Done("error", "OpenAI's servers are having trouble. Try again in a few minutes.")
        if not status and why in ("httpConnectionFailed", "responseStreamConnectionFailed", "responseStreamDisconnected"): return Done("error", self.offline)
        return Done("error", f"Codex could not finish this turn ({reason(error.get('message') or why)}). Try again.")


def trouble(error: dict[str, Any]) -> tuple[str | None, int | None]:
    """What kind it is, and the server's own number for it if a server answered at all."""
    why = error.get("codexErrorInfo")
    return next(((k, (v or {}).get("httpStatusCode")) for k, v in why.items()), (None, None)) if isinstance(why, dict) else (why, None)
