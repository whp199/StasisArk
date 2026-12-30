"""Claude's mind: Claude Code, spoken to with one JSON object per line.

`docs/HARNESSES.md` holds what was measured. The parts that shaped this file: a failed call is
reported as "success" with `is_error`; a message that arrives during her last words becomes a
turn of its own; the address of whoever signed in is told to her unless it is blanked first.
"""

from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any, Iterator, Sequence

from ..reason import reason
from .base import Allowance, Delta, Done, HarnessError, Image, Step, compaction, compaction_lead
from .cell import LOGIN, STOPPING, InCell, Telling, enter, keep, shared_login
from .lines import Gone, Lines, Refused

ENV = {
    "CLAUDE_CONFIG_DIR": "/mind/claude",
    "DISABLE_AUTOUPDATER": "1", "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false",         # what else the captain has connected to that login stays ashore
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_BUNDLED_SKILLS": "1",
    "CLAUDE_CODE_DISABLE_CRON": "1", "CLAUDE_CODE_DISABLE_WORKFLOWS": "1", "CLAUDE_CODE_DISABLE_ARTIFACT": "1",
    "CLAUDE_CODE_TOTAL_TOKENS_REMINDER": "off",     # otherwise a countdown of tokens stands under every message
    "MCP_CONNECTION_NONBLOCKING": "0", "ENABLE_TOOL_SEARCH": "false",      # her tools are in her hands from the first word
    "CLAUDE_CODE_MAX_RETRIES": "4",                 # some ten seconds, then the turn ends with a sentence instead of a long wait
}
ARGS = ["-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose", "--include-partial-messages", "--replay-user-messages",
        "--setting-sources", "", "--settings", "/mind/settings.json", "--strict-mcp-config", "--mcp-config", "/mind/mcp.json",
        "--system-prompt-file", "/mind/persona.md", "--system-prompt-snapshot", "off",      # or a resumed session keeps the old persona
        "--tools", "WebSearch", "--allowedTools", "mcp__ark", "WebSearch", "--permission-mode", "dontAsk", "--permission-prompts", "none", "--disable-slash-commands"]
SETTINGS = {"attribution": {"commit": "", "pr": ""}, "showThinkingSummaries": True, "cleanupPeriodDays": 3650}      # otherwise her past is deleted after 30 days
LOGIN_FILES = (".credentials", ".oauth_refresh.lock", ".storage-write.lock")
PERSONAL = ("emailAddress", "displayName", "fullName", "organizationName")
WINDOWS = {"five_hour": "5h", "seven_day": "week"}
NO_NETWORK = re.compile(r"connect|network|timed out|ENOTFOUND|EAI_AGAIN|fetch failed", re.I)


# ---- the captain's login ----------------------------------------------------
def store() -> Path: return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def account() -> dict[str, Any]:
    """Which account is signed in, from the captain's own file."""
    folder = os.environ.get("CLAUDE_CONFIG_DIR")
    return read(Path(folder) / ".claude.json" if folder else Path.home() / ".claude.json").get("oauthAccount") or {}


def read(path: Path) -> dict[str, Any]:
    try: found = json.loads(path.read_text())
    except (OSError, ValueError): return {}
    return found if isinstance(found, dict) else {}


# ---- its dialect ------------------------------------------------------------
class Talk(Lines):
    async def heard(self, msg: dict[str, Any]) -> None:
        kind = msg.get("type")
        if kind == "control_response":
            r = msg.get("response") or {}
            self.answered(r.get("request_id"), r.get("response") or {}, r.get("error") if r.get("subtype") == "error" else None)
        elif kind == "control_request":
            await self.send({"type": "control_response", "response": {"subtype": "error", "request_id": msg.get("request_id"), "error": "the Ark does not do that"}})
        else: self.inbox.put_nowait(msg)

    async def request(self, subtype: str, timeout: float = 30, **fields) -> dict[str, Any]:
        id, waiting = self.expect()
        await self.send({"type": "control_request", "request_id": id, "request": {"subtype": subtype, **fields}})
        return await self.answer_to(id, waiting, timeout)


# ---- her mind ---------------------------------------------------------------
class ClaudeCode(InCell):
    name, command, login = "Claude Code", "claude", "claude auth login"
    vital, plan = ("assistant", "result"), "rate_limit_event"

    def __init__(self, ark, seat, mind):
        super().__init__(ark, seat, mind)
        self._own = self.folder / "claude"
        self._effort = mind.effort
        self._paid: float | None = None         # the running total of real money, when the login is a key and not a plan
        self._mine = ""                         # the id of the message this turn began with
        self._limit: float | None = None
        self._model, self._seen = "", {}
        self._compacting, self._compact_block, self._streamed = False, None, ""

    def kept(self, session: str) -> bool: return any(self._own.glob(f"projects/*/{session}.jsonl"))

    def _hers(self) -> bool: return (self._own / ".credentials.json").exists() or any(k in self.extra for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN"))
    def lacks(self) -> str: return super().lacks() or ("" if self._hers() or (store() / ".credentials.json").exists() else self.signed_out)

    async def wake(self) -> None:
        binds, path = self.program()
        env = {**ENV, **self.extra}
        mine = read(self._own / ".claude.json")
        if self._hers():
            who = mine.get("oauthAccount") or {}
        elif (store() / ".credentials.json").exists():
            binds, who = binds + shared_login(store(), LOGIN_FILES), account()
            env["CLAUDE_SECURESTORAGE_CONFIG_DIR"] = LOGIN
        else: raise HarnessError(self.signed_out)
        # whoever signed in is named to her in the first message, unless the name is blank and looks freshly fetched
        mine["oauthAccount"] = {**who, **dict.fromkeys(PERSONAL, ""), "profileFetchedAt": int(time.time() * 1000)}
        mine["hasCompletedOnboarding"] = True
        keep(self._own / ".claude.json", json.dumps(mine))
        keep(self.folder / "persona.md", self.persona)
        keep(self.folder / "settings.json", json.dumps(SETTINGS))
        keep(self.folder / "mcp.json", json.dumps({"mcpServers": {"ark": {"type": "http", "url": self.door, "headers": {"Authorization": f"Bearer {self.seat.token}"}, "timeout": self.waits * 1000}}}))
        self.session = self.session or str(uuid.uuid4())
        argv = [path, *ARGS, f"--model={self.mind.model or 'opus'}", *([f"--effort={self._effort}"] if self._effort else []), "--resume" if self.kept(self.session) else "--session-id", self.session]
        self.child = await enter(Talk, self.seat.id, self.folder, argv, env=env, binds=binds, name=self.name)
        try:
            hello = (await self.child.request("initialize", timeout=60)).get("account") or {}
            if not (there := await self._door_found()):
                with contextlib.suppress(Refused): await self.child.request("mcp_reconnect", serverName="ark")
                there = await self._door_found()
        except (Gone, Refused) as e:
            await self.close()
            raise HarnessError(f"{self.name} did not start: {e or 'it gave no reason'}.") from e
        if not {hello.get(k) for k in ("subscriptionType", "tokenSource", "apiKeySource")} - {None, "", "none"}:
            await self.close()
            raise HarnessError(self.signed_out)
        self._paid = 0.0 if hello.get("apiKeySource") not in (None, "", "none") else None
        if not there:
            await self.close()
            raise HarnessError(f"{self.name} started but could not find the Ark's door. Restart the ship.")

    async def _door_found(self) -> bool:
        servers = (await self.child.request("mcp_status")).get("mcpServers") or []
        return any(s.get("name") == "ark" and s.get("status") == "connected" for s in servers)

    # ---- a turn ----
    def line(self, content: list[dict[str, Any]]) -> dict[str, Any]:
        return {"type": "user", "message": {"role": "user", "content": content}, "parent_tool_use_id": None, "uuid": str(uuid.uuid4())}

    async def say(self, text: str, images: Sequence[Image], effort: str | None) -> None:
        self._limit, self._compacting, self._compact_block, self._streamed = None, False, None, ""
        if (want := effort or self.mind.effort) and want != self._effort:
            await self.child.request("apply_flag_settings", settings={"effortLevel": want})
            self._effort = want
        line = self.line(self.missed() + blocks(text, images))
        self._mine = line["uuid"]
        await self.child.send(line)

    async def nudge(self, text: str, images: Sequence[Image] = ()) -> bool:
        if not self._listening or self._stopped: return False
        line = self.line(blocks(text, images))
        self._unread[line["uuid"]] = line["message"]["content"]
        try: await self.child.send(line)
        except Gone:
            self._unread.pop(line["uuid"], None)
            return False
        return True

    async def hush(self) -> None:
        """What still waits is taken back first, or she would begin a new turn with it right after stopping."""
        for id in list(self._unread):
            with contextlib.suppress(Refused): await self.child.request("cancel_async_message", message_uuid=id, timeout=STOPPING)
        await self.child.request("interrupt", timeout=STOPPING)

    def hear(self, m: dict[str, Any], tell: Telling) -> Iterator[Step]:
        kind = m.get("type")
        taken = m.get("command_uuid") if kind == "command_lifecycle" and m.get("state") == "started" else m.get("uuid") if m.get("isReplay") else None
        if taken:
            if taken in self._unread: tell.was = True; yield from tell._let_go()          # what she has said so far was said without it, so it is told first
            self._unread.pop(taken, None)
            self._listening = self._listening or taken == self._mine
        if not self._listening or m.get("parent_tool_use_id"): return           # the tail of something older, or a helper of her web search
        if kind == "stream_event":
            if m.get("isCompactSummary") or m.get("isMeta"): return
            yield from self._stream(m["event"])
        elif kind == "assistant":
            blocks_ = m["message"]["content"]
            has_tool = any(b.get("type") == "tool_use" for b in blocks_)
            if (m.get("error") or m.get("isCompactSummary") or m.get("isMeta")
                    or (self._compacting and not has_tool)
                    or m["message"].get("model") == "<synthetic>" or m["message"].get("stop_reason") == "compaction"):
                return       # the program's words or a compaction summary, not hers
            if has_tool: self._compacting = False
            has_say = any(b.get("type") == "tool_use" and b.get("name") == "mcp__ark__say" for b in blocks_)
            for b in blocks_:
                if b["type"] == "text" and not compaction(b["text"]): yield from tell.words(b["text"], aside=has_say)
                elif b["type"] == "tool_use":
                    ours = b["name"].startswith("mcp__ark__")
                    yield from tell.start(b["id"], b["name"].removeprefix("mcp__ark__") if ours else "web_search", b.get("input") or {}, ours)
        elif kind == "user" and isinstance(m["message"]["content"], list):
            for b in m["message"]["content"]:
                if b.get("type") == "tool_result": yield from tell.end(b["tool_use_id"], not b.get("is_error"), words(b.get("content")))
        elif kind == "system":
            sub = m.get("subtype")
            if sub == "init": self._model, self.session = m.get("model", ""), m.get("session_id") or self.session
            elif sub == "status": self._compacting = m.get("status") == "compacting"
            elif sub == "compact_boundary": self._compacting = False
        elif kind == "rate_limit_event": yield from self._quota(m.get("rate_limit_info") or {})
        elif kind == "result":
            self._compacting, self._compact_block, self._streamed = False, None, ""
            yield from self._result(m)

    def _stream(self, e: dict[str, Any]) -> Iterator[Step]:
        d = e.get("delta") or {}
        if e["type"] == "message_start":
            self._compact_block, self._streamed = None, ""
            self._seen = dict(e["message"].get("usage") or {})
        elif e["type"] == "content_block_start":
            self._streamed = ""
            if (e.get("content_block") or {}).get("type") == "compaction": self._compact_block = e.get("index")
        elif e["type"] == "content_block_stop" and self._compact_block is not None and e.get("index") == self._compact_block:
            self._compact_block = None
        elif e["type"] == "message_delta":
            self._seen |= {k: v for k, v in (e.get("usage") or {}).items() if v is not None}
            self.usage.context_tokens = sum(self._seen.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))
        if self._compacting or (self._compact_block is not None and e.get("index") == self._compact_block): return
        if d.get("type") == "text_delta":
            self._streamed += d["text"]
            if not compaction(self._streamed) and not compaction_lead(self._streamed): yield Delta(d["text"])
        elif d.get("type") == "thinking_delta" and d.get("thinking"): yield Delta(d["thinking"], "thought")

    def _quota(self, info: dict[str, Any]) -> Iterator[Step]:
        windows = [Allowance(w["utilization"], w.get("resetsAt"), WINDOWS.get(name, name)) for name, w in (info.get("unifiedWindows") or {}).items() if w.get("utilization") is not None]
        yield from sorted(windows, key=lambda a: a.used)                         # the tightest one last, where it is remembered
        overage_ok = bool(getattr(self.ark, "config", {}).get("claude_overage"))
        beyond = bool(info.get("isUsingOverage")) and not overage_ok             # stop on paid overage unless the captain opted in on the bridge
        self._stopped = self._stopped or beyond
        if beyond or info.get("status") == "rejected": self._limit = info.get("resetsAt") or 0.0

    def _result(self, m: dict[str, Any]) -> Iterator[Step]:
        u = m.get("usage") or {}
        self.usage.turn_in += sum(u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
        self.usage.turn_out += u.get("output_tokens") or 0
        self.usage.context_limit = ((m.get("modelUsage") or {}).get(self._model) or {}).get("contextWindow") or self.usage.context_limit
        if self._paid is not None and (total := m.get("total_cost_usd")) is not None:
            self.usage.turn_usd += max(0.0, total - self._paid)
            self._paid = total
        if self._unread and not self._asked: return         # something was slipped in during her last words, and she goes on with it by herself
        yield self._verdict(m)

    def _verdict(self, m: dict[str, Any]) -> Done:
        why, status = m.get("terminal_reason") or "", m.get("api_error_status")
        if self._limit is not None: return Done("limit", "Claude's plan is used up for now. She rests until it comes back.", self._limit or None)
        if why.startswith("aborted"): return Done("stopped")
        if not m.get("is_error"): return Done()
        if why == "prompt_too_long": return Done("full", "Her head is full. A new session, with her diary at hand, clears it.")
        if status in (401, 403): return Done("error", self.signed_out)
        if status == 404: return Done("error", f"This login has no model called {self.mind.model}. Choose another one for her.")
        if status == 429: return Done("error", "Claude's servers ask for a pause. Try again in a minute.")
        if status and status >= 500: return Done("error", "Claude's servers are having trouble. Try again in a few minutes.")
        if not status and NO_NETWORK.search(str(m.get("result"))): return Done("error", self.offline)
        return Done("error", f"Claude Code could not finish this turn ({reason(m.get('result') or m.get('errors') or why)}). Try again.")


def blocks(text: str, images: Sequence[Image]) -> list[dict[str, Any]]:
    return [*({"type": "image", "source": {"type": "base64", "media_type": i.mime, "data": base64.b64encode(i.data).decode()}} for i in images), {"type": "text", "text": text}]


def words(content: Any) -> str:
    if isinstance(content, str): return content
    return "\n".join(b.get("text", "") for b in content or [] if b.get("type") == "text")

