"""What every mind looks like to the ship, whichever program it runs in."""

from __future__ import annotations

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
