"""Settings: what ships with the Ark, then ark.toml, then what the captain set aboard."""

from __future__ import annotations

import copy
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .paths import PACKAGE, Paths

DEFAULTS: dict[str, Any] = {
    "captain": "Captain",
    "ship": "Stasis Ark",
    "port": 8167,                       # the ship; port + 1 serves the gallery from its own origin
    "pace": "easy",                     # calm | easy | lively: how long they rest between things
    "chatter": 0.65,                    # chance that a sister answers a sister
    "when_window_closes": "sleep",      # sleep | sail: does life go on when nobody is watching
    "watches_a_day_alone": 3,           # while sailing with the window closed
    "own_turns_a_day": 60,              # turns each girl may start by herself; answering is never counted
    "headroom": 0.5,                    # leave this much of a plan's allowance to the captain's own work
    "watch_minutes": 75,
    "reactor": "ask",                   # ask | auto | off: may the Ark load a local mind on the GPU
    "reactor_min_free_mb": 1500,        # leave at least this much of the card free
    "openrouter_daily_usd": 1.00,       # all girls together
    "endpoints": {
        "lmstudio": {"kind": "lmstudio", "url": "http://127.0.0.1:1234/v1", "gpu": True, "start": "lms server start"},
        "basalt": {"kind": "basalt", "url": "http://127.0.0.1:8080/v1", "gpu": True, "start": "~/bin/ai/Basalt/start-basalt.sh --lazy --vram-reserve-mib 1500"},
        "openrouter": {"kind": "openrouter", "url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY", "key_file": "openrouter.key"},
    },
    "crew": {},                         # per girl: any key of her file, for example crew.gemma.mind.model
}
KINDS = ("openai", "lmstudio", "basalt", "openrouter")

# The captain may change these from the bridge.
OPEN = {"captain", "ship", "pace", "chatter", "when_window_closes", "watches_a_day_alone", "own_turns_a_day", "headroom",
        "watch_minutes", "reactor", "openrouter_daily_usd", "crew"}
CHOICES = {"pace": ("calm", "easy", "lively"), "when_window_closes": ("sleep", "sail"), "reactor": ("ask", "auto", "off")}


def fit(changes: dict[str, Any]) -> dict[str, Any]:
    """What was set aboard, without what is not of the right kind. It is kept, and the ship must still start with it tomorrow."""
    def ok(k: str, v: Any) -> bool:
        if k in CHOICES: return v in CHOICES[k] if isinstance(v, str) else False
        if k == "crew": return isinstance(v, dict) and all(isinstance(x, dict) and isinstance(x.get("mind", {}), dict) for x in v.values())
        was, least = DEFAULTS[k], 1 if k == "watch_minutes" else 0          # a day without minutes is over before it begins
        return isinstance(v, str) if isinstance(was, str) else isinstance(v, (int, float)) and not isinstance(v, bool) and least <= v < 1e6
    return {k: v for k, v in changes.items() if k in OPEN and ok(k, v)}


@dataclass(slots=True)
class Mind:
    harness: str                        # claude | codex | agy | loop
    model: str = ""
    effort: str | None = None
    endpoint: str | None = None         # for the loop
    options: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def of(cls, d: dict[str, Any]) -> "Mind":
        d = dict(d)
        known = {k: d.pop(k) for k in ("harness", "model", "effort", "endpoint") if k in d}
        return cls(known.pop("harness", "loop"), options=d, **known)


@dataclass(slots=True)
class SeatFile:
    id: str
    name: str
    title: str
    kin: str
    berth: int
    color: str
    card: str
    stories: str
    mind: Mind
    cps: float = 32
    talkative: float = .6
    bodies: int = 1
    dreamy: bool = False
    aboard: bool = True


@dataclass(slots=True)
class Endpoint:
    id: str
    kind: str                           # openai | lmstudio | basalt | openrouter
    url: str
    key_env: str = ""
    key_file: str = ""
    gpu: bool = False
    start: str = ""

    def key(self) -> str | None:
        """Read when needed, never kept, never logged."""
        if self.key_env and (v := os.environ.get(self.key_env)): return v.strip()
        if self.key_file:
            try: return Path(self.key_file).expanduser().read_text().strip() or None
            except OSError: return None
        return None


def merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else copy.deepcopy(v)
    return out


class Config:
    def __init__(self, paths: Paths, aboard: dict[str, Any] | None = None):
        self.paths = paths
        self.problems: list[str] = []
        by_hand: dict[str, Any] = {}
        f = paths.config / "ark.toml"
        if f.exists():
            try: by_hand = self._by_hand(tomllib.loads(f.read_text(encoding="utf-8")))
            except (OSError, ValueError) as e: self.problems.append(f"ark.toml could not be read ({e}), so it was left out.")        # ValueError: not TOML, or not even text
        self.values = merge(merge(DEFAULTS, by_hand), fit(aboard or {}))
        self.endpoints = {id: Endpoint(id=id, **{k: v for k, v in e.items() if k in Endpoint.__slots__ and k != "id"}) for id, e in self.values["endpoints"].items()}
        for e in self.endpoints.values(): e.key_file = e.key_file and str(paths.config / Path(e.key_file).expanduser())         # beside ark.toml, wherever that is
        self.seats: dict[str, SeatFile] = {}
        folders = [PACKAGE / "crew", paths.config / "crew"]
        files = {p.stem: p for d in folders if d.is_dir() for p in sorted(d.glob("*.toml"))}
        for id, p in files.items():
            try:
                if not re.fullmatch(r"[a-z][a-z0-9-]{0,30}", id): raise ValueError("the name of the file is her name on her computer: small letters, digits and - only")
                raw, mine = tomllib.loads(p.read_text(encoding="utf-8")), self.values["crew"].get(id, {})
                if mine.get("mind", {}).get("model", raw["mind"].get("model")) != raw["mind"].get("model"): raw["mind"].pop("vram_mb", None)       # it was measured for the other model; the size of the new one's file says more
                raw = merge(raw, mine)
                self.seats[id] = SeatFile(id=id, name=raw["name"], title=raw.get("title", ""), kin=raw.get("kin", "younger"), berth=int(raw.get("berth", 99)),
                    color=raw.get("color", "#8899bb"), card=raw.get("card", "").strip(), stories=raw.get("stories", "").strip(), mind=Mind.of(raw["mind"]),
                    cps=raw.get("cps", 32), talkative=raw.get("talkative", .6), bodies=raw.get("bodies", 1), dreamy=raw.get("dreamy", False), aboard=raw.get("aboard", True))
            except (OSError, KeyError, TypeError, ValueError, AttributeError) as e:
                self.problems.append(f"{p.name} could not be read ({e}), so she is not aboard.")
        self.seats = dict(sorted(((k, s) for k, s in self.seats.items() if s.aboard), key=lambda kv: (kv[1].berth, kv[0])))

    def _by_hand(self, said: dict[str, Any]) -> dict[str, Any]:
        """What the ship can work with. The rest is left out and named, because one wrong word must not keep her in the dock."""
        good: dict[str, Any] = {}
        def out(what: str) -> None: self.problems.append(f"ark.toml: {what}, so it was left out.")
        for k, v in said.items():
            was, table = DEFAULTS.get(k), isinstance(v, dict)
            if k in ("crew", "endpoints") and table: good[k] = {}; continue                     # one by one below
            if k in OPEN: ok = k in fit({k: v})
            elif k == "port": ok = type(v) is int and 0 < v < 65535
            elif isinstance(was, int): ok = type(v) in (int, float) and v >= 0
            else: ok = table or k not in ("endpoints", "radio", "feeds")
            if ok: good[k] = v
            else: out(f"`{k} = {v!r}` is not something the ship can use")
        for id, who in said["crew"].items() if "crew" in good else ():
            if fit({"crew": {id: who}}): good["crew"][id] = who
            else: out(f"[crew.{id}] is not a table, or its mind is not")
        for id, e in said["endpoints"].items() if "endpoints" in good else ():
            whole = {**DEFAULTS["endpoints"].get(id, {}), **e} if isinstance(e, dict) else {}
            if whole.get("kind") not in KINDS or not isinstance(whole.get("url"), str):
                out(f"[endpoints.{id}] needs a `url` and a `kind`, one of {', '.join(KINDS)} (openai for llama.cpp, Ollama, vLLM and most others)"); continue
            wrong = [k for k in ("key_env", "key_file", "start", "gpu") if k in e and type(e[k]) is not (bool if k == "gpu" else str)]
            for k in wrong: out(f"[endpoints.{id}] `{k} = {e[k]!r}` is not something the ship can use")
            good["endpoints"][id] = {k: v for k, v in e.items() if k not in wrong}
        return good

    def __getitem__(self, key: str) -> Any: return self.values[key]
    def get(self, key: str, default: Any = None) -> Any: return self.values.get(key, default)
