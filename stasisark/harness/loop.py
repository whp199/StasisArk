"""A body for a mind that comes without one: the younger sisters' own harness.

It does for any OpenAI-compatible address what the big programs do for their models: keeps
the conversation, runs the tools, forgives small mistakes, and knows when to stop.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import itertools
import json
import logging
import os
import random
import re
import secrets
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Sequence

from ..endpoints import EndpointError, Model, clean_name, mend, size
from ..reactor import ReactorBusy
from .base import Delta, Done, Forgotten, Harness, HarnessError, Image, Step, Text, ToolEnd, ToolStart, compaction, compaction_lead

log = logging.getLogger("ark.loop")
ROUNDS = 24                             # answers in one turn; the last one is for words only
ANSWER = 8192                           # tokens in one answer, thinking included
CONTEXT = 64_000                        # tokens of conversation, even if she could hold more: it is read again after every change of minds, and elsewhere it costs money
CROWDED, FULL = .6, .85                 # of her context: shorten old results, then forget the oldest part
RESULT = 24_000                         # letters of one tool result
TOOL_TIME = 900                         # seconds; every tool has its own limit, this is for one that forgot
TRIES = (1, 4, 12)                      # seconds before asking a busy server again
KEPT = 12                               # conversations on disk, until the day is over

UNDONE = "(This was not done: the moment ended first.)"
CUT = "(Your answer was cut off in the middle of this, so nothing was done. Do it in smaller pieces: the first part now, then add the rest.)"
AGAIN = "(That is the same thing {n} times in a row. If you are waiting for something, leave it for later. If it does not work, try it another way or ask for help.)"
PLAYS = re.compile(r"(?:click|type_in|scroll|see_page|look_at|wake_cradle) |shell .*\b(?:press|terminal)\b")          # the same key in a game, the same button, further down a page, the same word to a small one in the nursery: that is no circle, as long as something else comes of it
LAST = "(This moment is nearly over, so no more tools for now. Say in a sentence or two how far you got. You can go on another time.)"
SILENT = "(Nobody heard anything from you just now. If there was something you meant to say or do, go ahead. If not, write only …)"
TOO_LONG = "(You thought for so long that there was no room left for anything else. Say or do the next thing now, in a few words.)"
GO_ON = "(Good. Now go on with what you were doing, if you like. If you were done, write only …)"
SHOWN = "(Your `{name}` looked like something you only show or repeat, so nothing was done. If you meant it, call the tool now and end there. If not, write only …, and what you wrote is said as it stands.)"
COMPACT_RETRY = "(No summary is needed — the ship keeps your context. Reply normally in a sentence or two, or write only …)"
SLIPPED = "(The middle of this day has slipped your mind. What you wrote down is still there.)"


@dataclass(slots=True)
class Call:
    id: str
    name: str
    args: dict[str, Any] | None         # None: could not be read
    cut: bool = False


@dataclass(slots=True)
class Answer:
    text: str = ""
    thought: str = ""
    details: list[dict] = field(default_factory=list)       # OpenRouter's form of a thought, sent back as it came
    calls: list[Call] = field(default_factory=list)
    shown: str = ""                     # a tool whose call stands in her text, and it is not clear whether she means it …
    before: str = ""                    # … and the words before it
    end: str = ""
    compacted: bool = False             # model emitted a compaction / handoff summary instead of a reply


class Loop(Harness):
    def __init__(self, ark, seat, mind):
        super().__init__()
        self.ark, self.seat, self.mind = ark, seat, mind
        self.persona = ""
        self.history: History | None = None
        self._work: asyncio.Task | None = None
        self._nudges: list[tuple[str, Sequence[Image]]] = []
        self._listening = False
        self._last_call, self._same, self._came = None, 0, None
        self._rests = 0                 # how often she has sat down to rest in this turn, since somebody last spoke to her
        self._ratio = 2 / 7             # tokens in a letter, until the server has counted some

    @property
    def endpoint(self): return self.ark.config.endpoints.get(self.mind.endpoint or "")

    async def open(self, persona: str, resume: str | None = None) -> None:
        if not self.endpoint: raise HarnessError(f"Her address \"{self.mind.endpoint}\" is not in the settings.")
        folder = self.seat.harness_dir / "sessions"
        folder.mkdir(parents=True, exist_ok=True)
        self.history = History.load(folder, resume) if resume else History.new(folder, self.mind.model)
        self.persona, self.session = persona, self.history.id
        self.usage.context_tokens = int(size(self.history.wire(persona, pictures=False)) * self._ratio)

    async def turn(self, text: str, images: Sequence[Image] = (), *, effort: str | None = None) -> AsyncIterator[Step]:
        steps: asyncio.Queue[Step] = asyncio.Queue(); self._told = steps.join
        self.usage.turn_in, self.usage.turn_out, self.usage.turn_usd = 0, 0, 0.0
        self._hear()                    # something may have come in at the very end of the last turn
        self.history.add(role="user", text=text, pictures=self.history.keep(images))
        self._listening, self._last_call, self._same, self._rests = True, None, 0, 0
        self._work = asyncio.create_task(self._live(steps.put_nowait, effort), name=f"loop:{self.seat.id}")
        self._work.add_done_callback(lambda t: steps.put_nowait(Done("stopped")) if t.cancelled() else None)      # stopped before it could even begin
        try:
            while True:
                step = await steps.get()
                yield step
                steps.task_done()
                if isinstance(step, Done): return
        finally:
            self._listening = False
            self._work.cancel()
            await asyncio.wait({self._work}, timeout=5)

    async def nudge(self, text: str, images: Sequence[Image] = ()) -> bool:
        if self._listening: self._nudges.append((text, images))
        return self._listening

    @property
    def unheard(self) -> bool: return bool(self._nudges)

    async def interrupt(self) -> None:
        if self._work: self._work.cancel()

    async def close(self) -> None:
        if self._work and not self._work.done(): self._work.cancel(); await asyncio.wait({self._work}, timeout=5)

    # ---- one turn -----------------------------------------------------------------
    async def _live(self, put: Callable[[Step], None], effort: str | None) -> None:
        """Whatever happens in here, `Done` comes once and comes last."""
        try:
            async with self.ark.reactor.shift(self.seat, self.mind) if self.endpoint.gpu else contextlib.nullcontext(): done = await self._rounds(put, effort)
        except asyncio.CancelledError: done = Done("stopped")
        except ReactorBusy as x: done = Done("error", str(x))
        except EndpointError as x:
            if x.kind == "money": done = Done("limit", x.sentence, time.time() + x.retry_after if x.retry_after else None)
            else: done = Done("full" if x.kind == "full" else "error", x.sentence)
        except Exception as x:
            log.exception("%s lost her thread", self.seat.id)
            done = Done("error", f"Something in the ship went wrong while she was thinking ({type(x).__name__}). The log has the rest.")
        self._listening = False
        put(done)

    async def _rounds(self, put: Callable[[Step], None], effort: str | None) -> Done:
        """Ask, do what she wants done, ask again, until she has nothing more to do."""
        gpu, aloud = self.endpoint.gpu, bool(getattr(getattr(self.seat, "turn", None), "speak", False))      # aloud: somebody waits for her words
        said = warned = prompted = busy = owes = asked = False; held: Answer | None = None
        for n in itertools.count(1):
            if self._nudges: await self._told()           # what she wrote before she heard it has been told by then
            owes = self._hear() or owes
            about = await self._patiently(lambda: self.ark.endpoints.about(self.mind))
            if gpu and not about.loaded: return Done("stopped", "Her mind was put away in the middle of the turn.")       # asking now would load it behind the captain's back
            last = n >= ROUNDS or (gpu and self.ark.reactor.wanted(self.seat.id))
            if last and n > 1 and not warned: warned = True; self.history.add(role="user", text=LAST)
            a = await self._patiently(lambda: self._ask(put, about, effort, meant=held is not None))
            if a.compacted:
                log.warning("%s emitted a compaction summary instead of a reply; suppressed", self.seat.id)
                if not a.calls:
                    if self._nudges and not last: held = None; continue
                    if not (aloud and not said) or prompted or last: return Done()
                    held, prompted = None, True; self.history.add(role="user", text=COMPACT_RETRY); continue
                a.text = ""
            if a.text or a.calls: self.history.answer(a)
            if a.shown and not (a.calls or asked or last or self._nudges):          # meant, or only shown? Nobody hears it before she has said which
                held, asked = a, True; self.history.add(role="user", text=SHOWN.format(name=a.shown)); continue
            if held: a.text, held = (a.text or held.before) if a.calls else held.text, None
            said = said or bool(a.text) or any(c.name == "say" for c in a.calls)
            back = owes and busy and not a.calls                # she has answered somebody, and may go back to what she was doing
            over = (last and (not self._nudges or n > ROUNDS + 2)) or not (last or a.calls or self._nudges or back)
            # What she wrote before she heard somebody must not pass for the answer to them, unless she was talking to people anyway.
            if a.text and not (self._nudges and (a.calls or not aloud)): put(Text(a.text, final=over, deaf=bool(self._nudges), aside=not last and any(c.name == "say" for c in a.calls)))
            if last and over: return Done(more=busy or bool(a.calls))
            busy, owes = bool(a.calls), owes and not a.text
            if busy: await self._told()         # her words come before her deeds: "come along!" is said here, and then she goes
            for c in a.calls if not last else ():
                if why := await self._use(put, c): return Done("end", why)
            if busy and not last and a.calls[-1].name == "rest" and not self._nudges and self._rests >= (1 if aloud and said else 2) and (said or not aloud): return Done()          # she has said her word and sat down. Some minds, asked what comes next, look around, say it all again and sit down again, twenty times over
            if back: self.history.add(role="user", text=GO_ON)
            if not over: continue
            if a.text or not (a.end == "length" or (aloud and not said) or (n == 1 and a.thought)): return Done()
            if prompted: return Done("error", "She thought for so long that no words came out. Less effort in her settings may help.") if a.end == "length" else Done()
            prompted = True; self.history.add(role="user", text=TOO_LONG if a.end == "length" else SILENT)
            if a.end == "length": effort = "none"

    def _hear(self) -> bool:
        """What was said to her meanwhile becomes part of the conversation."""
        heard, self._nudges = self._nudges, []
        if heard: self._rests = 0
        for text, images in heard: self.history.add(role="user", text=text, pictures=self.history.keep(images))
        return bool(heard)

    async def _patiently(self, ask: Callable) -> Any:
        """Ask again when a server is only busy or the line dropped, and tidy up when the conversation is the problem."""
        waits, tidied = list(TRIES), False
        while True:
            try: return await ask()
            except EndpointError as x:
                if not tidied and ((x.kind == "full" and self.history.shorten(2) | self.history.forget()) or (x.kind == "refused" and self.history.shorten(0))): tidied = True; continue
                wait = max(x.retry_after or 0, waits.pop(0)) if waits else 99
                if x.kind not in ("busy", "down") or wait > 60: raise
                log.info("%s waits %.0f s: %s", self.seat.id, wait, x.sentence)
            await asyncio.sleep(wait * random.uniform(1, 1.3))

    # ---- one answer -----------------------------------------------------------------
    async def _ask(self, put: Callable[[Step], None], about: Model, effort: str | None, meant: bool = False) -> Answer:
        tools = [{"type": "function", "function": {"name": t.name, "description": t.about, "parameters": t.schema}} for t in self.ark.tools.for_seat(self.seat)]
        room = self._room(about, tools)
        if room < 600:
            if len(self.history.messages) < 4: raise EndpointError("model", f"Her mind was loaded with room for only {self.usage.context_limit} tokens, and a day does not fit into that. Load it with 32000 or more, or let the ship load it.")
            raise EndpointError("full", "Her head is full for today.")
        messages = self.history.wire(self.persona)
        a, parts, voice, usage, once, n = Answer(), Parts(), self._voice(), None, None, 0
        try:
            async with contextlib.aclosing(self.ark.endpoints.chat(self.mind, messages, tools, effort=effort or self.mind.effort, max_tokens=min(ANSWER, about.longest or ANSWER, room - 200), session=self.session, meant=meant)) as stream:
                async for p in stream:
                    n += 1
                    if "text" in p:
                        now = voice.feed(p["text"]); a.text += now; seen = a.text + voice.hold
                        if not a.compacted and compaction(seen): a.compacted = True
                        if a.compacted:
                            if len(seen) >= 200: a.text = seen; a.end = "stop"; break
                        elif now and not compaction_lead(seen): put(Delta(now))
                    elif "thought" in p: a.thought += p["thought"]; put(Delta(p["thought"], "thought"))
                    elif "was_thought" in p: a.thought += a.text + voice.hold; a.text, voice, a.compacted = "", self._voice(), False
                    elif "call" in p: parts.add(**p["call"])
                    elif "shown" in p: a.shown, a.before = p["shown"], f"{a.text}{voice.hold}{p['before']}".strip()
                    elif "details" in p: _join(a.details, p["details"])
                    elif "usage" in p: usage = p["usage"]
                    elif "end" in p: a.end = p["end"]
                    if voice.cut or (n % 40 == 0 and (once := _once(a.text or a.thought))): a.end = "stop"; break      # closing the line stops the server too
        except BaseException:           # the captain said stop, or the line broke. What was read and written until then is on the bill all the same
            if n: self._book(usage or self.ark.endpoints.cut_short(self.mind, about, messages, tools, len(a.text) + len(a.thought)), size(messages, tools))
            raise
        if not a.compacted and (now := voice.feed("", end=True)):
            a.text += now
            if compaction(a.text): a.compacted = True
            else: put(Delta(now))
        a.text = (once if once and a.text else a.text).strip()
        if compaction(a.text): a.compacted = True
        a.calls = [] if a.compacted else parts.calls({t["function"]["name"]: t["function"]["parameters"] for t in tools}, a.end == "length")
        self._book(usage or self.ark.endpoints.cut_short(self.mind, about, messages, tools, len(a.text) + len(a.thought)), size(messages, tools))
        if a.compacted: a.text = ""
        return a

    def _room(self, about: Model, tools: list[dict]) -> int:
        """Tokens left for an answer, after tidying up if it is getting crowded."""
        limit = min(about.context or 32_768, int(self.mind.options.get("context", CONTEXT)))
        self.usage.context_limit = limit
        used = lambda: int(size(self.history.wire(self.persona, pictures=False), tools) * self._ratio)
        for keep in (8, 4, 2):
            if used() > limit * CROWDED: self.history.shorten(keep)
        while used() > limit * FULL and self.history.forget(): pass
        return limit - used()

    def _book(self, u: dict, letters: int) -> None:
        self.usage.turn_in += u["in"]; self.usage.turn_out += u["out"]; self.usage.turn_usd += u["usd"]
        self.usage.context_tokens = u["in"] + u["out"]
        if u["in"]: self._ratio = min(.6, max(.15, u["in"] / max(1, letters)))

    def _voice(self) -> "OwnVoice":
        return OwnVoice(_names(self.seat), {"captain", "the captain", self.ark.captain.name}.union(*(_names(s) for s in self.ark.seats.values() if s.id != self.seat.id)))

    # ---- one thing done ---------------------------------------------------------------
    async def _use(self, put: Callable[[Step], None], call: Call) -> str:
        """Do what she asked for. Returns why the turn should end here, if it should."""
        key = (call.name, json.dumps(call.args, sort_keys=True))
        self._last_call, self._same = key, self._same + 1 if key == self._last_call else 1
        if self._same >= 5: return "She did the same thing five times in a row, so the ship ended the moment there."
        put(ToolStart(call.id, call.name, call.args or {}))
        ok, text, images = False, UNDONE, ()
        try:
            await self._told()              # the ship has seen everything she wrote before the deed is done
            if call.args is None: text = CUT if call.cut else f"The arguments of {call.name} could not be read. Send them as one JSON object, for example {self._example(call.name)}."
            else: r = await asyncio.wait_for(self.ark.tools.call(self.seat, call.name, call.args), TOOL_TIME); ok, text, images = r.ok, r.text, r.images
        except TimeoutError: text = "This took so long that the ship let go of it. Try something smaller."
        finally:                        # also when she is stopped in the middle of it
            text = _trim(text, min(RESULT, max(2000, int(self.usage.context_limit * .7))))
            put(ToolEnd(call.id, ok, text))
            if ok and call.name == "rest": self._rests += 1
            if PLAYS.match(" ".join(key)) and (came := (text, [i.data for i in images])) != self._came: self._came, self._same = came, 1
            self.history.add(role="tool", id=call.id, name=call.name, text=f"{text}\n\n{AGAIN.format(n=self._same)}" if self._same >= 3 else text, pictures=self.history.keep(images))
        return ""

    def _example(self, name: str) -> str:
        t = next((t for t in self.ark.tools.for_seat(self.seat) if t.name == name), None)
        return json.dumps({k: "…" for k in (t.required if t else [])}, ensure_ascii=False)


# ---- the conversation ------------------------------------------------------------------
class History:
    """One conversation, a message a line on disk, with its pictures as files beside it.

    What a tool was asked is kept as an object and never as text, so nothing broken can be
    sent: one bad line in there and a server refuses her for the rest of the day.
    """

    def __init__(self, folder: Path, id: str):
        self.id, self.file, self.shelf = id, folder / f"{id}.jsonl", folder / id
        self.head: dict[str, Any] = {"role": "head"}
        self.messages: list[dict[str, Any]] = []

    @classmethod
    def new(cls, folder: Path, model: str) -> "History":
        for old in sorted(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)[:-KEPT + 1]: old.unlink(missing_ok=True); shutil.rmtree(old.with_suffix(""), ignore_errors=True)
        h = cls(folder, f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}")
        h.head |= {"model": model, "started": time.time()}
        h.rewrite()
        return h

    @classmethod
    def load(cls, folder: Path, id: str) -> "History":
        h = cls(folder, re.sub(r"[^\w-]", "", id))
        try: lines = h.file.read_text("utf-8", "replace").split("\n")
        except OSError: raise Forgotten("Her last conversation is not on the disk any more.") from None
        found = []
        for line in lines:
            with contextlib.suppress(ValueError):               # a line may be cut off where the ship went down
                if isinstance(m := json.loads(line), dict) and m.get("role") in ("head", "user", "assistant", "tool"): found.append(m)
        if not found: raise Forgotten("Her last conversation cannot be read.")
        h.head = next((m for m in found if m["role"] == "head"), h.head)
        h.messages = [m for m in found if m["role"] != "head"]
        h.rewrite()
        return h

    def rewrite(self) -> None:
        new = self.file.with_suffix(".new")
        new.write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in (self.head, *self.messages)), "utf-8", "replace")
        os.replace(new, self.file)

    def add(self, **m) -> None:
        m = {k: v for k, v in m.items() if v or k in ("role", "text")}
        self.messages.append(m)
        with self.file.open("a", encoding="utf-8", errors="replace") as f: f.write(json.dumps(m, ensure_ascii=False) + "\n")

    def answer(self, a: Answer) -> None:
        """Her own words. A thought is kept as long as it led to something she did; some models need it back."""
        self.add(role="assistant", text=a.text, thought=a.thought if a.calls else "", details=a.details if a.calls else [], calls=[{"id": c.id, "name": c.name, "args": c.args or {}} for c in a.calls])

    def keep(self, images: Sequence[Image]) -> list[dict]:
        out = []
        for img in images:
            self.shelf.mkdir(exist_ok=True)
            name = f"{secrets.token_hex(6)}.{img.mime.split('/')[-1]}"
            (self.shelf / name).write_bytes(img.data)
            out.append({"file": name, "mime": img.mime})
        return out

    def wire(self, persona: str, pictures: bool = True) -> list[dict]:
        """The way a server wants it: every call answered, once, right after it was made. Without `pictures` only their places are kept, for measuring."""
        out: list[dict] = [{"role": "system", "content": persona}]
        waiting: dict[str, None] = {}
        def settle(): out.extend({"role": "tool", "tool_call_id": id, "content": UNDONE} for id in waiting); waiting.clear()
        for m in self.messages:
            if m["role"] == "tool":
                if m.get("id") in waiting: del waiting[m["id"]]; out.append({"role": "tool", "tool_call_id": m["id"], "content": self._content(m, pictures)})
                continue
            settle()
            if m["role"] == "user": out.append({"role": "user", "content": self._content(m, pictures)}); continue
            calls = m.get("calls") or []
            text = m.get("text") or ""
            if compaction(text): text = "" if calls else "…"          # never feed a prior compaction dump back as an assistant exemplar
            out.append({"role": "assistant", "content": text})
            if calls: out[-1] |= {"tool_calls": [{"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}} for c in calls]}
            if m.get("thought"): out[-1]["reasoning_content"] = m["thought"]
            if m.get("details"): out[-1]["reasoning_details"] = m["details"]
            waiting |= dict.fromkeys(c["id"] for c in calls)
        settle()
        return out

    def _content(self, m: dict, pictures: bool) -> str | list[dict]:
        if not m.get("pictures"): return m.get("text") or ""
        parts = [{"type": "text", "text": m.get("text") or "(a picture)"}]
        for p in m["pictures"]:
            if not pictures: parts.append({"type": "image_url"}); continue
            with contextlib.suppress(OSError): parts.append({"type": "image_url", "image_url": {"url": f"data:{p['mime']};base64,{base64.b64encode((self.shelf / p['file']).read_bytes()).decode()}"}})
        return parts if len(parts) > 1 else parts[0]["text"]

    # Both of these change the past, and a server has to read everything after the change
    # again. So they are for when it is needed, and then they make room for a good while.
    def shorten(self, keep: int) -> bool:
        """Old results down to a few lines, old thoughts and pictures gone. The last `keep` messages stay as they are, but with 0 even their pictures go."""
        changed = False
        for m in self.messages[:-keep] if keep else self.messages:
            if m.pop("pictures", None): m["text"] = f"{m.get('text', '')}\n(There was a picture here.)"; changed = True
            if keep and (m.pop("thought", None), m.pop("details", None)) != (None, None): changed = True
            if keep and m["role"] == "tool" and len(m.get("text", "")) > 700: m["text"] = m["text"][:500].rstrip() + "\n(… shortened, to keep your head clear. Look again if you need it.)"; changed = True
        if changed: self.rewrite()
        return changed

    def forget(self) -> bool:
        """The oldest half goes. How the day began stays, and what she was asked last."""
        first, rest = self.messages[:1], self.messages[1:]
        if len(rest) < 4: return False
        weight = [len(json.dumps(m)) for m in rest]
        cut = next(i for i in range(len(rest) + 1) if sum(weight[:i]) * 2 >= sum(weight))
        cut = min(cut, len(rest) - 2)
        while cut < len(rest) and rest[cut]["role"] == "tool": cut += 1         # never between a call and its answer
        first[0]["text"] = first[0].get("text", "").removesuffix(f"\n\n{SLIPPED}") + f"\n\n{SLIPPED}"
        asked = [m for m in rest[:cut] if m["role"] == "user"][-1:] if not any(m["role"] == "user" for m in rest[cut:]) else []
        self.messages = first + asked + rest[cut:]
        self.rewrite()
        return True


# ---- putting an answer together ------------------------------------------------------------
class Parts:
    """Tool calls arrive in bits, and every server cuts them its own way."""

    def __init__(self):
        self.bits: list[dict[str, Any]] = []
        self.at: dict[int, dict[str, Any]] = {}

    def add(self, index: int, id: str | None = None, name: str | None = None, args: str | None = None) -> None:
        p = self.at.get(index)
        if p is None or (id and name and p["id"] and id != p["id"]):            # some count every call as number 0
            p = self.at[index] = {"id": "", "name": "", "args": "", "hand": index >= 1000}; self.bits.append(p)
        p["id"] = p["id"] or id or ""
        if name: p["name"] = name if name.startswith(p["name"]) else p["name"] + name           # whole, in bits, or repeated every time
        p["args"] += args or ""

    def calls(self, shapes: dict[str, dict], cut_off: bool) -> list[Call]:
        out: list[Call] = []
        for i, p in enumerate(self.bits):
            if not p["name"]: continue
            name, args, cut = clean_name(p["name"], shapes), mend(p["args"]), cut_off and i == len(self.bits) - 1 and (p["hand"] or not _whole(p["args"]))     # one written by hand was mended already
            need = shapes.get(name, {}).get("required") or []
            if args is None and len(need) == 1 and not cut and not p["args"].lstrip().startswith(("{", "[")): args = {need[0]: p["args"].strip().strip("\"")}       # say: hello
            id = p["id"] if p["id"] and all(c.id != p["id"] for c in out) else secrets.token_hex(5)[:9]         # nine letters, because Mistral insists
            out.append(Call(id, name, None if cut else args, cut))
        return out


def _whole(text: str) -> bool:
    try: json.loads(text or "{}"); return True
    except ValueError: return False


def _join(have: list[dict], new: list[dict]) -> None:
    """Pieces of the same thought become one again."""
    for d in new:
        same = have[-1] if have and all(have[-1].get(k) == d.get(k) for k in ("type", "index")) else None
        if not same: have.append(dict(d)); continue
        for k, v in d.items():
            if k in ("text", "summary", "data") and isinstance(v, str) and isinstance(same.get(k), str): same[k] += v
            elif v is not None: same[k] = v


def _trim(text: str, limit: int) -> str:
    if len(text) <= limit: return text
    return f"{text[:limit * 2 // 3]}\n\n(… {len(text) - limit} letters left out here …)\n\n{text[-(limit // 3):]}"


def _once(text: str, tail: int = 1200) -> str | None:
    """If she has been saying the same few words over and over: the text with only the first of them. Small minds lose their way like that."""
    t = text[-tail:]
    p = next((p for p in range(1, tail // 4) if t[p:] == t[:-p]), 0) if len(t) == tail else 0
    if not p: return None
    i = len(text) - p
    while i and text[i - 1] == text[i - 1 + p]: i -= 1
    return text[:i + p]


def _names(seat) -> set[str]:
    """What people call her."""
    base = re.sub(r"^the\s+", "", seat.name, flags=re.I)
    return {seat.name, base, base.split("-")[0], seat.id}


class OwnVoice:
    """Lets her own words through and stops where she begins to write somebody else's.

    She reads `16:53 Gemma-chan: "..."`, `[Gemma, lounge]` and `(Gemma-chan comes in.)` all
    day, and a small mind likes to go on with the pattern.
    """

    def __init__(self, hers: set[str], others: set[str]):
        one_of = lambda names: r"\*{0,2}(?:" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?!\w|['’])\*{0,2}"
        clock, them, her = r"\d{1,2}[:.]\d\d\s+", one_of(others), one_of(hers)
        self.label = re.compile(rf"\s*(?:(?:{clock})?\[\s*{them}\s*(?:[,·][^\]\n]*)?\](?!\()|{clock}\(\s*{them}|\[[^\]\n]*·[^\]\n]*·[^\]\n]*\](?!\())", re.I)
        self.timed = re.compile(rf"\s*{clock}{them}\s*:\*{{0,2}}\s*[\"“]", re.I)
        self.quoted, self.script = re.compile(rf"\s*{them}\s*:\*{{0,2}}\s*[\"“]", re.I), re.compile(rf"\s*(?:{clock})?{them}\s*:", re.I)
        self.own = re.compile(rf"\s*(?:(?:{clock})?\[\s*{her}[^\]\n]*\]|(?:{clock})?{her}\s*:(?:\*\*)?)[ \t]*", re.I)
        self.enough = max(map(len, hers | others)) + 14
        self.hold, self.fresh, self.cut = "", True, False
        self.said = self.signed = self.told = False
        self.line = ""

    def feed(self, text: str, end: bool = False) -> str:
        """What can be let through by now. The beginning of a line waits until it is clear whose it is."""
        self.hold += text
        out = ""
        while self.hold and not self.cut:
            line, newline, rest = self.hold.partition("\n")
            if not self.fresh:
                out += line + newline; self.hold, self.fresh = rest, bool(newline); self.line += line
                if newline:             # "Here is the play:" says whose lines come next, until she goes on in her own words
                    if self.line.rstrip(" *").endswith(":"): self.told = True
                    elif self.line.strip() and not self.script.match(self.line) and not self.line.lstrip().startswith("```"): self.told = False
                    self.line = ""
                continue
            if not (end or newline or ("]" in line[:-1] or len(line) > 160 if line.lstrip().startswith("[") else len(line) >= self.enough)): break
            if self.somebody_else(line, self.said or bool(out.strip())): self.cut = True; break
            if m := self.own.match(line): self.hold, self.signed = self.hold[m.end():], True
            self.fresh = False
        self.said = self.said or bool(out.strip())
        return out

    def somebody_else(self, line: str, said: bool) -> bool:
        """"Gemma: catch!" is a fine thing to begin with, and "Gemma: a new beret" may be a list of presents.
        After her own words, with quotes or in a play where she has a part herself, it is Gemma who speaks."""
        if self.label.match(line): return True
        return not self.told and bool(self.timed.match(line) or (said and (self.quoted.match(line) or (self.signed and self.script.match(line)))))
