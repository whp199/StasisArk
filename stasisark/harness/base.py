"""What every mind looks like to the ship, whichever program it runs in."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, AsyncIterator, Sequence


@dataclass(slots=True)
class Image:
    data: bytes
    mime: str = "image/png"


# ---- steps of a turn, in the order they happen ------------------------------
@dataclass(slots=True)
class Delta:
    """Words arriving. For her own screen only."""
    text: str
    kind: str = "text"                  # text | thought


@dataclass(slots=True)
class Text:
    """A finished piece of writing. `final` marks the last one, after all her tools."""
    text: str
    final: bool = False
    deaf: bool = False                  # written before she had heard what was slipped in, so it is no answer to that
    aside: bool = False                 # internal/pre-say note: muttered, never spoken aloud as room speech


@dataclass(slots=True)
class ToolStart:
    id: str
    name: str                           # without any mcp prefix; ours are the names in the registry
    args: dict[str, Any] = field(default_factory=dict)
    ours: bool = True                   # False for a tool that belongs to her own program, such as web search


@dataclass(slots=True)
class ToolEnd:
    id: str
    ok: bool = True
    text: str = ""


@dataclass(slots=True)
class Allowance:
    """How much of a plan is gone, 0 to 1, and when it comes back."""
    used: float
    resets_at: float | None = None
    window: str = ""                    # "5h", "week"


@dataclass(slots=True)
class Done:
    """Always the last step, always exactly one."""
    reason: str = "end"                 # end | stopped | limit | error | full
    error: str = ""                     # one plain sentence, safe to show
    resets_at: float | None = None
    more: bool = False                  # the moment was over, and she was in the middle of something


HEAD = 200_000                          # tokens that count as a full head, however much a mind could hold
Step = Delta | Text | ToolStart | ToolEnd | Allowance | Done

# Compaction / session-handoff summaries (harness or model-native) must never leak as speech.
_COMPACT_TAGS = ("compaction", "compact_summary", "conversation_summary", "session_summary", "context_summary")
_COMPACT_LINE_TAG = re.compile(rf"(?im)^\s*<(?:{'|'.join(_COMPACT_TAGS)})\b[^>]*>")
_COMPACT_PAIR_CLOSE = re.compile(rf"(?<!`)</({'|'.join(_COMPACT_TAGS)})>", re.I)
_COMPACT_PRELUDE = re.compile(r"(?:this session is being continued from a previous conversation|the summary below covers the earlier portion of the conversation|the summary must be in the thinking block)", re.I)
_ANALYSIS_OPEN = re.compile(r"<analysis\b[^>]*>", re.I)
_ANALYSIS_CLOSE_SUMMARY = re.compile(r"</analysis>\s*<summary\b[^>]*>", re.I)
_COMPACT_TITLE = re.compile(r"(?:^|\n|[.!?]\s*)#{1,3}\s*(?:narrative|conversation|session|context|compaction|handoff)\s+summary\b", re.I)
_COMPACT_LEAD = re.compile(
    r"^\s*(?:#{1,3}\s*(?:narrative|conversation|session|context|compaction|handoff)\s+summary\b"
    r"|#{1,4}\s*(?:1\.\s*)?primary\s+request\b)",
    re.I,
)
_COMPACT_STRONG = re.compile(
    r"(?im)^(?:#{1,4}\s*|\*\*)(?:\d+\.\s*)?"
    r"(?:primary\s+request(?:\s+and\s+intent)?"
    r"|all\s+user\s+messages"
    r"|pending\s+user\s+asks"
    r"|files\s+and\s+code(?:\s+(?:state|sections))?"
    r"|critical\s+context\s*(?:&|and)\s*relevant\s+files"
    r"|errors\s*,\s*hurdles\s*,?\s*(?:&|and)\s*fixes"
    r"|key\s+[^\n*]{1,28}/\s*technical\s+(?:work|concepts|details)"
    r"|constraints\s*(?:&|and)\s*preferences"
    r"|optional\s+next\s+steps?)\b"
)
_COMPACT_WEAK = re.compile(
    r"(?im)^(?:#{1,4}\s*|\*\*)(?:\d+\.\s*)?"
    r"(?:key\s+technical\s+(?:work|concepts|details)"
    r"|errors\s*(?:&|and)\s*fixes"
    r"|problem\s+solving"
    r"|completed\s+work"
    r"|pending\s+tasks"
    r"|current\s+(?:state|work|status)"
    r"|next\s+steps?"
    r"|key\s+decisions)\b"
)
_NUMBERED_HEADING = re.compile(r"(?m)^#{2,4}\s+\d+\.\s+\S")
_HEADING = re.compile(r"(?m)^\s*#{1,6}\s+\S")
_BULLET = re.compile(r"(?m)^\s*(?:[-*•]\s+|\d+[.)]\s+)\S")


def _has_compaction_tag(text: str) -> bool:
    if (m := _COMPACT_LINE_TAG.search(text)) and ("\n" in text[m.end():] or len(text) >= 80): return True
    for m in _COMPACT_PAIR_CLOSE.finditer(text):
        if re.search(rf"(?i)(?<!`)<{m[1]}\b[^>]*>", text[:m.start()]): return True
    return False


def _has_analysis_summary(text: str) -> bool:
    m = _ANALYSIS_CLOSE_SUMMARY.search(text)
    return bool(m and _ANALYSIS_OPEN.search(text, 0, m.start()))


def compaction(text: str) -> bool:
    """Does this look like a context-compaction / session-handoff summary rather than room speech?"""
    if not text: return False
    if _has_compaction_tag(text) or _COMPACT_PRELUDE.search(text) or _has_analysis_summary(text): return True
    if len(text) < 40: return False
    strong = len(_COMPACT_STRONG.findall(text))
    total = strong + len(_COMPACT_WEAK.findall(text))
    if strong >= 2 or (strong >= 1 and total >= 3): return True
    if _COMPACT_TITLE.search(text) and (strong >= 1 or total >= 2 or len(_NUMBERED_HEADING.findall(text)) >= 3): return True
    return False


def compaction_lead(text: str) -> bool:
    """Could the very beginning of a stream be the opening heading of a compaction summary?"""
    return bool(text and _COMPACT_LEAD.match(text))


def scratchpad(text: str, *, strict: bool = False) -> bool:
    """Headed, bulleted, or long multi-line notes before a tool call: internal scratchpad, not 'I'll go and look!'."""
    s = text.strip()
    if _HEADING.search(s) or len(_BULLET.findall(s)) >= 3: return True
    if strict: return False
    lines = sum(1 for l in s.splitlines() if l.strip())
    return lines >= 8 or (len(s) > 700 and lines >= 4)


@dataclass(slots=True)
class Usage:
    context_tokens: int = 0             # how full her head is
    context_limit: int = 200_000
    turn_in: int = 0
    turn_out: int = 0
    turn_usd: float = 0.0               # money actually charged; 0 on a plan or at home

    @property
    def full(self) -> float: return self.context_tokens / max(1, min(self.context_limit, HEAD))      # some could hold a million; a day that long only makes every sentence dear


class HarnessError(Exception):
    """Could not wake her. The message is a plain sentence for the captain."""


class Forgotten(HarnessError):
    """The conversation to carry on with is really gone. Any other trouble may pass, and then her day goes on where it was."""


class Harness:
    """One mind, one conversation. Not reentrant: one turn at a time."""

    session: str | None = None          # what to pass to `open` to carry on later
    usage: Usage
    hears: int = 50_000                 # bytes of a tool's answer that reach her whole
    waits: int = 900                    # seconds a tool may take

    def __init__(self): self.usage = Usage()

    def lacks(self) -> str:
        """What can be seen to be missing without starting anything, as a sentence."""
        return ""

    async def open(self, persona: str, resume: str | None = None) -> None:
        """Start the mind. If `resume` cannot be loaded raise Forgotten; never quietly begin a new life."""
        raise NotImplementedError

    def turn(self, text: str, images: Sequence[Image] = (), *, effort: str | None = None) -> AsyncIterator[Step]:
        raise NotImplementedError

    async def nudge(self, text: str, images: Sequence[Image] = ()) -> bool:
        """Slip a message into the running turn. False if there is none or it cannot be done."""
        return False

    async def show_images(self, tool: str, images: Sequence[Image]) -> bool:
        """Deliver tool images out of band when the harness cannot inline them in an MCP response."""
        return False

    @property
    def unheard(self) -> bool:
        """Is something that was slipped in still on its way to her? Then what she writes now is not about it."""
        return bool(getattr(self, "_unread", None))

    async def interrupt(self) -> None: ...
    async def close(self) -> None: ...
