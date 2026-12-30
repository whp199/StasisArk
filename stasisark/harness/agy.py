"""Neon's mind: agy, Antigravity's command line, spoken to over the Agent Client Protocol.

`docs/HARNESSES.md` holds what was measured. The parts that shaped this file: a resumed session
keeps the persona it was born with, except for what is "appended", so all of hers is appended
and her agent file is empty; a turn that failed ends like a good one, with the reason written as
if she had said it; and when agy cannot reach the Ark's door, it does not mention it.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import time
from datetime import datetime
from typing import Any, Callable, Iterator, Sequence

from ..reason import reason
from .base import Allowance, Delta, Done, HarnessError, Image, Step, compaction, compaction_lead
from .cell import InCell, Telling, enter, keep
from .lines import Gone, Lines, Refused, Rpc

AGENT = """---
name: {who}
description: Lives on the Ark.
mainAgent: true
subagent: false
excludeDefaultComponents: true
inheritCustomizations: false
tools:
  - search_web
---
"""
SETTINGS = {"agentMode": "", "useG1Credits": False, "permissions": {"allow": ["mcp(ark/*)"]}}       # no automatic mode, no paid credits
ENV = {"AGY_CLI_DISABLE_AUTO_UPDATE": "1", "AGY_CLI_HIDE_ACCOUNT_INFO": "1",
       "AGY_CLI_MODEL_API_MAX_RETRIES": "2"}        # some ten seconds; left alone it tries for five minutes and says nothing
LOGS = "/mind/.gemini/antigravity-cli/log"          # kept in memory only, because the captain's address is in them
EFFORTS = ("low", "medium", "high", "xhigh")
WINDOWS = {"weekly": "week"}
LOOK = 10 * 60                                      # seconds between two looks at the plan
KNOCKS = 50                                         # tenths of a second agy has to come to the Ark's door
INLINE_IMAGE = 10_000                               # agy offloads MCP tool images over 10 KiB raw to a file under /mind that she cannot open
ITS_OWN = "\n⚠ "                                    # how agy begins when it speaks itself
EMPTY = re.compile(r"quota limit|(quota|usage limit) (reached|exhausted)|(exhausted your|out of) (quota|capacity)", re.I)      # it has many sentences for this


def with_effort(model: str, effort: str, offered: Sequence[str]) -> str:
    """agy has the effort in the model's name: `gemini-4-neon-high`. The nearest step this model has, or nothing if there is no such model."""
    base, _, now = model.rpartition("-")
    if now not in EFFORTS: base, now = model, "medium"
    want = EFFORTS.index(effort if effort in EFFORTS else now)
    steps = [e for e in EFFORTS if f"{base}-{e}" in offered]
    return f"{base}-{min(steps, key=lambda e: abs(EFFORTS.index(e) - want))}" if steps else model if model in offered else ""


def windows(told: dict[str, Any], model: str) -> list[Allowance]:
    """What `agy usage --json` says about the plan this model draws on, the tightest window last, where it is remembered."""
    out = []
    for group in (told.get("command") or {}).get("data", {}).get("groups") or []:
        if group["name"].startswith("Gemini") != model.startswith("gemini"): continue
        for b in group.get("buckets") or []:
            if (left := b.get("remaining_fraction")) is not None:
                out.append(Allowance(1 - left, datetime.fromisoformat(b["reset_time"]).timestamp() if b.get("reset_time") else None, WINDOWS.get(b.get("window"), b.get("window") or "")))
    return sorted(out, key=lambda a: a.used)


def blocks(text: str, images: Sequence[Image]) -> list[dict[str, Any]]:
    return [*({"type": "image", "mimeType": i.mime, "data": base64.b64encode(i.data).decode()} for i in images), {"type": "text", "text": text}]


class Acp(Rpc):
    """The answer to a prompt means that a turn is over, so it waits in line behind the words that came before it."""

    def __init__(self, *args):
        super().__init__(*args)
        self.prompts: set[int] = set()

    async def prompt(self, session: str, content: list[dict[str, Any]], *, wait: bool = False, on_unsent: Callable[[], None] | None = None) -> None:
        id = next(self._ids)
        waiting = self._waiting.setdefault(("taken", id), asyncio.get_running_loop().create_future()) if wait and self.prompts else None
        self.prompts.add(id)
        try:
            try: await self.send({"jsonrpc": "2.0", "id": id, "method": "session/prompt", "params": {"sessionId": session, "prompt": content}})
            except BaseException:
                self.prompts.discard(id)
                if on_unsent: on_unsent()
                raise
            if waiting:
                try: await asyncio.wait_for(waiting, 5)
                except TimeoutError: pass
        finally:
            self._waiting.pop(("taken", id), None)

    async def heard(self, msg: dict[str, Any]) -> None:
        if "method" in msg or msg.get("id") not in self.prompts: return await super().heard(msg)
        self.prompts.remove(msg["id"])
        for k in [k for k in self._waiting if isinstance(k, tuple) and k[0] == "taken"]:
            if k[1] not in self.prompts or not any(p < k[1] for p in self.prompts):
                w = self._waiting.pop(k)
                if not w.done(): w.set_result(None)
        self.inbox.put_nowait({"method": "answered", "params": {"last": not self.prompts, "error": msg.get("error"), **(msg.get("result") or {})}})


class Antigravity(InCell):
    name, command, login = "agy", "agy", "agy login"
    vital, plan = ("agent_message_chunk", "answered"), "plan"
    hears, waits = 10_000, 170

    def __init__(self, ark, seat, mind):
        super().__init__(ark, seat, mind)
        self._own = self.folder / ".gemini" / "antigravity-cli"
        self._model, self._offered = "", []
        self._at = self._said = ""              # the message she is in, and its words so far
        self._slipped = self._taken = self._knew = 0        # nudges of this turn: sent, taken up, and taken up when that message began
        self._unkept = ""                       # words that were cut off; agy forgets them
        self._trouble = ""                      # why the turn failed, in agy's words
        self._looked, self._looking = 0.0, None
        self._news: dict[str, Any] | None = None        # a look at the plan that came back between two turns
        self._resets: float | None = None
        self._compacting = False

    def kept(self, session: str) -> bool: return (self._own / "conversations" / f"{session}.db").exists()

    # ---- starting ----
    def lacks(self) -> str:
        if no := super().lacks(): return no
        try: self._way_in(); return ""
        except HarnessError as e: return str(e)

    def _way_in(self) -> tuple[list[str], dict[str, str]]:
        """Her own login if she has one; else the captain's, which lives in the desktop's key ring behind the session bus."""
        if "GEMINI_API_KEY" in self.extra: return [], {}
        if (self._own / "antigravity-oauth-token").exists(): return [], {"AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1"}
        bus = os.environ.get("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{os.getuid()}/bus").partition("path=")[2].partition(",")[0]
        if not os.path.exists(bus): raise HarnessError("agy keeps its login in the key ring of your desktop, and the ship cannot reach that. Start the ship from your desktop, then wake her again.")
        return ["--ro-bind", bus, "/run/bus"], {"DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/bus"}

    async def _enter(self, kind: type[Lines], *args: str) -> Any:
        binds, path = self.program()
        way, env = self._way_in()
        return await enter(kind, self.seat.id, self.folder, [path, *args], env={**ENV, **env, **self.extra}, binds=[*binds, *way, "--tmpfs", LOGS], name=self.name)

    async def wake(self) -> None:
        who, since = self.seat.id, time.time()
        keep(self.folder / ".gemini" / "config" / "agents" / f"{who}.md", AGENT.format(who=who))
        use_credits = bool(getattr(self.ark, "config", {}).get("agy_paid_credits"))
        keep(self._own / "settings.json", json.dumps({**SETTINGS, "useG1Credits": use_credits, "trustedWorkspaces": [f"/home/{who}"], **({"modelProvider": "gemini"} if "GEMINI_API_KEY" in self.extra else {})}))
        self.child = await self._enter(Acp, "acp", "--stdio", "--disable-telemetry", "--include-default-customizations=false", "--log-file", f"{LOGS}/acp.log", "--agent", who)
        about = {"cwd": f"/home/{who}", "mcpServers": [{"type": "http", "name": "ark", "url": self.door, "headers": [{"name": "Authorization", "value": f"Bearer {self.seat.token}"}]}],
                 "_meta": {"antigravity": {"eagerMcpServers": ["ark"], "systemPrompt": {"append": self.persona}}}}
        try:
            await self.child.request("initialize", {"protocolVersion": 1, "clientCapabilities": {}, "clientInfo": {"name": "client", "version": "1"}})
            if self.session and self.kept(self.session): there = await self.child.request("session/resume", {"sessionId": self.session, **about})
            else: there = await self.child.request("session/new", about)
            self.session, self._model, self._offered = there["sessionId"], "", [m["modelId"] for m in there["models"]["availableModels"]]
            await self._think_with("")
            if not await self._door_found(since): raise HarnessError(f"{self.name} started but could not find the Ark's door. Restart the ship.")
        except (Gone, Refused, HarnessError) as e:
            await self.close()
            if isinstance(e, HarnessError): raise
            raise HarnessError(self.signed_out if getattr(e, "code", None) == -32000 else f"{self.name} did not start: {str(e)[:300] or 'it gave no reason'}.") from e

    async def _door_found(self, since: float) -> bool:
        """The seat knows when her tools were last asked for. If nobody asked, agy did not get through."""
        for _ in range(KNOCKS):
            if getattr(self.seat, "_tools_seen", since) >= since: return True
            await asyncio.sleep(0.1)
        return False

    async def _think_with(self, effort: str) -> None:
        want = with_effort(self.mind.model or "gemini-4-neon-medium", effort or self.mind.effort, self._offered)
        if not want: raise HarnessError(f"This login has no model called {self.mind.model}. Choose another one for her.")
        if want != self._model: await self.child.request("session/set_model", {"sessionId": self.session, "modelId": want})
        self._model = want

    # ---- a turn ----
    async def say(self, text: str, images: Sequence[Image], effort: str | None) -> None:
        self._at = self._said = self._trouble = ""; self._slipped = self._taken = 0; self._compacting = False
        await self._think_with(effort or "")
        if self._news: self.child.inbox.put_nowait(self._news)
        self._news = None
        if self._unkept: text = f"(You were stopped while you were saying: \"{self._unkept}\")\n\n{text}"
        self._look_at_the_plan()
        await self.child.prompt(self.session, blocks(text, images))
        self._listening, self._unkept = True, ""

    def _unslip(self) -> None: self._slipped -= 1

    async def nudge(self, text: str, images: Sequence[Image] = ()) -> bool:
        """A second prompt joins the first as soon as the sentence or tool she is in has ended."""
        if not self._listening or self._stopped or not self.child.prompts: return False
        self._slipped += 1
        try: await self.child.prompt(self.session, blocks(text, images), on_unsent=self._unslip)
        except Gone: return False
        return True

    async def show_images(self, tool: str, images: Sequence[Image]) -> bool:
        """agy offloads MCP tool images larger than 10 KiB to a file under /mind that she cannot read.
        Slip them in through session/prompt instead, and wait until agy takes the prompt up so the
        pixels arrive right after the tool result without an extra blind turn."""
        if not images or all(len(i.data) <= INLINE_IMAGE for i in images): return False
        if not self._listening or self._stopped or not (self.child and self.child.prompts): return False
        note = f"(The picture from `{tool}`.)" if len(images) == 1 else f"({len(images)} pictures from `{tool}`.)"
        self._slipped += 1
        try: await self.child.prompt(self.session, blocks(note, images), wait=True, on_unsent=self._unslip)
        except Gone: return False
        return True

    @property
    def unheard(self) -> bool: return bool(self.child and len(self.child.prompts) > 1) or bool(self._said) and self._knew < self._slipped or self._tell.early

    async def hush(self) -> None:
        """A nudge that agy has not taken up yet would be lost, so it gets a moment: then the prompt before it is answered."""
        for _ in range(50):
            if len(self.child.prompts) < 2: break
            await asyncio.sleep(0.02)
        await self.child.notify("session/cancel", {"sessionId": self.session})

    def called(self, msg: dict[str, Any]) -> str: return str(((msg.get("params") or {}).get("update") or {}).get("sessionUpdate") or "") or super().called(msg)

    def between(self, msg: dict[str, Any] | None) -> None:
        if msg and msg["method"] == "plan": self._news = msg

    def hear(self, m: dict[str, Any], tell: Telling) -> Iterator[Step]:
        method, p = m["method"], m["params"]
        if method == "session/update": yield from self._update(p["update"], tell)
        elif method == "answered": yield from self._answered(p, tell)
        elif method == "plan":
            seen = windows(p["told"], self._model)
            if seen: self._resets = seen[-1].resets_at          # the first that will run out
            yield from seen

    def _update(self, u: dict[str, Any], tell: Telling) -> Iterator[Step]:
        kind = u["sessionUpdate"]
        if kind == "compaction_start" or (kind == "status" and u.get("status") == "compacting") or (kind == "compaction" and u.get("status") in ("started", "in_progress", "compacting")):
            self._compacting = True; return
        if kind in ("compaction_end", "compact_boundary", "compaction") or (kind == "status" and u.get("status") != "compacting"):
            self._compacting = False; return
        if kind == "agent_message_chunk":
            content = u.get("content") or {}
            text = content.get("text", "")
            if text.startswith(ITS_OWN): self._trouble = text.strip(ITS_OWN); return
            if self._compacting or u.get("isCompaction") or u.get("isCompactSummary") or content.get("type") == "compaction": return
            if u.get("messageId") != self._at:
                yield from self._message_ends(tell); yield from tell._let_go()          # another one begins, so that was not her last
                self._at, self._knew, text = u.get("messageId", ""), self._taken, text.lstrip("\n")
            self._said += text
            if text and not compaction(self._said) and not compaction_lead(self._said): yield Delta(text)
        elif kind == "agent_thought_chunk":
            if text := u["content"].get("text", "").removeprefix("****\n"): yield Delta(text, "thought")
        elif kind == "tool_call":
            self._compacting = False
            yield from self._message_ends(tell)
            args = {k: v for k, v in (u.get("rawInput") or {}).items() if k not in ("toolSummary", "toolAction")}       # asked for by agy, for its own display
            name = u["name"].removeprefix("mcp_ark_")
            yield from tell.start(u["toolCallId"], "web_search" if name == "search_web" else name, args, name != u["name"])
        elif kind == "usage_update" and u.get("used"): self.usage.context_tokens, self.usage.context_limit = u["used"], u.get("size") or self.usage.context_limit
        if kind.startswith("tool_call") and u.get("status") in ("completed", "failed"):
            said = "\n".join((c.get("content") or {}).get("text", "") for c in u.get("content") or [])
            yield from tell.end(u["toolCallId"], u["status"] == "completed", said or str(u.get("rawOutput") or ""))

    def _message_ends(self, tell: Telling) -> Iterator[Step]:
        if self._said and not compaction(self._said): yield from tell.words(self._said, self._knew < self._slipped)      # agy says that a message is over only when the next one begins
        self._at = self._said = ""

    def _answered(self, r: dict[str, Any], tell: Telling) -> Iterator[Step]:
        u = r.get("usage") or {}
        self.usage.turn_in += sum(u.get(k) or 0 for k in ("inputTokens", "cachedReadTokens", "cachedWriteTokens"))
        self.usage.turn_out += sum(u.get(k) or 0 for k in ("outputTokens", "thoughtTokens"))
        self._compacting = False
        if r["error"]: self._trouble = str(r["error"].get("message") or r["error"])
        if not r["last"]: self._taken += 1; return              # a nudge took over; the turn goes on under its name
        stopped = r.get("stopReason") == "cancelled"
        if stopped and not compaction(self._said): self._unkept = self._said.strip()
        yield from self._message_ends(tell)
        yield Done("stopped") if stopped else self._verdict() if self._trouble else Done()

    def _verdict(self) -> Done:
        why = self._trouble
        status = int(m[1]) if (m := re.search(r"\bError (\d{3})\b", why)) else 0
        if EMPTY.search(why): return Done("limit", "agy's plan is used up for now. She rests until it comes back.", resets(why) or self._resets)
        if re.search(r"token count.*exceeds|context (window|length)|prompt is too long", why, re.I): return Done("full", "Her head is full. A new session, with her diary at hand, clears it.")
        if status == 401 or re.search(r"not logged in|authentication required", why, re.I): return Done("error", self.signed_out)
        if status == 404: return Done("error", f"This login has no model called {self.mind.model}. Choose another one for her.")
        if status == 429: return Done("error", "Google's servers ask for a pause. Try again in a minute.")
        if status >= 500: return Done("error", "Google's servers are having trouble. Try again in a few minutes.")
        if not status and re.search(r"network|connect", why, re.I): return Done("error", self.offline)
        return Done("error", f"agy could not finish this turn ({reason(why)}). Try again.")

    # ---- the plan ----
    def _look_at_the_plan(self) -> None:
        """Beside the turn, now and then. It asks no model, so it costs nothing."""
        if "GEMINI_API_KEY" in self.extra or time.time() - self._looked < LOOK or (self._looking and not self._looking.done()): return
        self._looked, self._looking = time.time(), asyncio.create_task(self._ask_the_plan(self.child))

    async def _ask_the_plan(self, child: Acp) -> None:
        asked = await self._enter(Lines, "usage", "--json")
        try: told = await asyncio.wait_for(asked.inbox.get(), 30)
        except TimeoutError: return
        finally: await asked.stop()
        child.inbox.put_nowait({"method": "plan", "params": {"told": told or {}}})

    async def close(self) -> None:
        if self._looking and not self._looking.done():
            self._looking.cancel()
            await asyncio.wait({self._looking})
        await super().close()


def resets(why: str) -> float | None:
    """'Resets in 3h0m0s' as a time of day."""
    m = re.search(r"resets? (?:in )?(?:(\d+)d)?\s*(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+)s)?", why, re.I)
    span = sum(int(n or 0) * size for n, size in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0
    return time.time() + span if span else None
