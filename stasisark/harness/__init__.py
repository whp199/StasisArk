"""Minds. `make` picks the program a girl thinks in, and `forget` throws away what was said in a day that is over."""

from __future__ import annotations

import shutil
from pathlib import Path

from .base import Allowance, Delta, Done, Forgotten, Harness, HarnessError, Image, Step, Text, ToolEnd, ToolStart, Usage, compaction, scratchpad

__all__ = ["Allowance", "Delta", "Done", "Forgotten", "Harness", "HarnessError", "Image", "Step", "Text", "ToolEnd", "ToolStart", "Usage", "compaction", "forget", "make", "scratchpad"]

# Where the programs keep their conversations, below her harness folder. Her login, her settings and the lists of models lie beside them and stay.
PAST = ("sessions", ".cache/claude-cli-nodejs",
        *(f"claude/{n}" for n in ("projects", "sessions", "todos", "tasks", "file-history", "shell-snapshots", "session-env", "debug", "history.jsonl")),
        *(f"codex/{n}" for n in ("sessions", "archived_sessions", "*.sqlite*", "history.jsonl", "shell_snapshots", "log")),
        *(f".gemini/antigravity-cli/{n}" for n in ("conversations", "brain", "annotations", "implicit", "media_cas", "log", "crashes", "history.jsonl", "conversation_summaries.db*", "cache/conversation_metadata.json")))


def forget(folder: Path) -> None:
    """Every thought, every command, every picture she was shown. Only while no program has it open."""
    for p in [p for name in PAST for p in folder.glob(name)]:
        if any((folder / up).is_symlink() for up in p.relative_to(folder).parents if up.name): continue          # a link leads to somebody else's folder, perhaps the captain's own
        if p.is_dir() and not p.is_symlink(): shutil.rmtree(p)
        else: p.unlink(missing_ok=True)


def missing(ark, seat) -> str:
    """What can be seen to stand in the way of waking her without starting anything: her program is not here, or nobody has signed in to it."""
    return make(ark, seat, seat.file.mind).lacks()


def make(ark, seat, mind) -> Harness:
    if mind.harness == "claude":
        from .claude import ClaudeCode as kind
    elif mind.harness == "codex":
        from .codex import Codex as kind
    elif mind.harness == "agy":
        from .agy import Antigravity as kind
    elif mind.harness == "fake":
        from .fake import Fake as kind
    else:
        from .loop import Loop as kind
    return kind(ark, seat, mind)
