"""Everything a girl can do that touches the ship, in one registry.

The same functions are served over MCP to the older sisters and as plain function calls to
the younger ones. A tool answers with a sentence or two she can use. When something is
wrong it says what and what to try, because a refusal without a reason is a wall.
"""

from __future__ import annotations

import inspect
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Sequence

from .. import places, words
from ..bus import whole
from ..harness.base import Image
from ..places import fits

log = logging.getLogger("ark.tools")


@dataclass(slots=True)
class Result:
    text: str
    images: Sequence[Image] = ()
    ok: bool = True


class Oops(Exception):
    """Raise with a sentence she can act on."""


@dataclass(slots=True)
class Ctx:
    ark: Any
    seat: Any


@dataclass(slots=True)
class Tool:
    name: str
    about: str
    params: dict[str, dict[str, Any]]
    required: list[str]
    fn: Callable[..., Awaitable[Any]]
    group: str                          # social body rest computer web works hang projects pulls memory home making help fun photos feast wall chapel scripture lifeboat nursery, and older
    label: Callable[[dict[str, Any]], str] | str = ""     # what her sisters would say she is doing
    strict: bool = False                # what cannot be undone is not begun while one of her words is not understood

    @property
    def schema(self) -> dict[str, Any]:
        return {"type": "object", "properties": self.params, "required": self.required, "additionalProperties": False}


TOOLS: dict[str, Tool] = {}
_TYPES = {"string", "integer", "number", "boolean", "array", "object"}


def _param(spec: str | dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """'integer?: how many' → an optional integer. 'a|b|c: which' → one of three words."""
    if isinstance(spec, dict):
        spec = dict(spec); need = spec.pop("need", True)
        return spec, need
    kind, _, about = spec.partition(":")
    need = not kind.endswith("?"); kind = kind.rstrip("?").strip()
    if "|" in kind: return {"type": "string", "enum": kind.split("|"), "description": about.strip()}, need
    if kind == "strings": return {"type": "array", "items": {"type": "string"}, "description": about.strip()}, need
    assert kind in _TYPES, f"unknown type {kind!r}"
    return {"type": kind, "description": about.strip()}, need


def tool(name: str, about: str, params: dict[str, Any] | None = None, *, group: str, label: Callable | str = "", strict: bool = False):
    def add(fn):
        shaped = {k: _param(v) for k, v in (params or {}).items()}
        TOOLS[name] = Tool(name, about.strip(), {k: p for k, (p, _) in shaped.items()}, [k for k, (_, need) in shaped.items() if need], fn, group, label, strict)
        return fn
    return add


ONE = {"integer": "a whole number", "number": "a number", "array": "a list", "boolean": "true or false"}
YES, NO = ("true", "yes", "1", "on"), ("false", "no", "0", "off", "")


def spoken_of(name: str, args: Any) -> str:
    """What she is doing, for whoever may see it. A mind can send anything at all, and that must not stop her."""
    t, plain = TOOLS.get(name), name.replace("_", " ")
    if not t or not t.label: return plain
    try: return str(t.label(args) if callable(t.label) else t.label)
    except Exception: return plain


def _listed(v: Any) -> Any:
    """A list that comes written out as a piece of text: '["3", "4"]'."""
    if not isinstance(v, str) or not v.strip().startswith("["): return v
    try: return w if isinstance(w := json.loads(v), list) else v
    except ValueError: return v


def tidy(t: Tool, args: Any) -> dict[str, Any]:
    """Small models send '5' for 5, and leave things out. Be generous, then be clear."""
    if args is None: args = {}
    if not isinstance(args, dict): raise Oops(f"{t.name} takes named arguments: {', '.join(t.params) or 'none'}.")
    if t.strict and (odd := [str(k) for k in args if k not in t.params]): raise Oops(f"{t.name} knows nothing about {' or '.join(odd)}, so nothing is done yet. It takes: {', '.join(t.params)}.")
    out = {}
    for k, v in whole(args).items():                                    # half an emoji goes into no file and no book
        p = t.params.get(k)
        if p is None or v is None: continue
        want, few = p.get("type"), p.get("enum")
        if isinstance(v, str) and (few or want in ("integer", "number")):
            v = v.strip().removeprefix("#")
            if v.lower() in ("", "null", "none") and v.lower() not in (few or ()) and k not in t.required: continue          # some fill in every field there is, and those they do not need with nothing
        try:
            if want in ("integer", "number"):
                if isinstance(v, bool) or not abs(n := float(v)) < 2 ** 53: raise ValueError
                v = int(n) if want == "integer" else n
            elif want == "boolean":
                if isinstance(v, str) and (v := v.strip().lower()) not in YES + NO: raise ValueError
                v = v in YES if isinstance(v, str) else bool(v)
            elif want == "string" and not isinstance(v, str): v = str(v)
            elif want == "array": v = _listed(v); v = [s for x in (v if isinstance(v, list) else [v]) for s in (x.split(",") if isinstance(x, str) and not isinstance(v, list) else [x])]; v = [str(x).strip() if p["items"]["type"] == "string" else x for x in v if str(x).strip()]
        except (TypeError, ValueError, OverflowError): raise Oops(f"{k} should be {ONE.get(want, want)}.") from None
        if few and v not in few:
            low = {a.lower(): a for a in few}
            if str(v).lower() not in low: raise Oops(f"{k} should be one of: {', '.join(few)}.")
            v = low[str(v).lower()]
        out[k] = v
    if missing := [k for k in t.required if k not in out]:
        raise Oops(f"{t.name} also needs {' and '.join(missing)}.")
    return out


def shorten(text: str, most: int) -> str:
    """Her own program would cut a long answer off and point her to a file she cannot open. So the ship cuts first, in the middle, and says so."""
    raw = text.encode()
    if len(raw) <= most: return text
    head, end = raw[:(most - 300) * 2 // 3].decode("utf-8", "ignore"), raw[-(most - 300) // 3:].decode("utf-8", "ignore")
    return f"{head}\n(… {len(text) - len(head) - len(end)} letters left out here, because it is more than you can take in at once. `read_file` takes a long file in parts, and a command can write into a file first …)\n{end}"


def sentences() -> tuple[type[Exception], ...]:
    """Errors whose message is already a sentence for whoever asked."""
    from ..browser import ComputerError
    from ..feasts import NotNow
    from ..harbour import NotNow as NotInGit
    from ..snap import SnapError
    return Oops, NotNow, NotInGit, ComputerError, SnapError


def _put_away(seat, t) -> str:
    return "\n(Somebody else is typing on your computer this moment. Until that is done, your diary and your notes are put away.)" if seat.strangers and t.group == "computer" else ""


def _carried(ark, seat, before: str, shut: bool) -> str:
    """A tree, a film, a chair next to somebody: what she did has taken her to another room. Whoever is there hears what she writes last, so she is told."""
    if seat.room == before: return ""
    here = ark.company(seat)
    if seat.turn: seat.turn.near, seat.turn.at = seat._captain_near(), seat.room
    return f"\n(You are in {places.name(ark, seat.room, seat.id)} now, {'with ' + words.listed(here) if here else 'alone'}.{' The door of your cabin is open again.' if shut else ''}){seat.hint()}"


AS_IT_IS = {"computer", "older", "web", "scripture", "pulls", "nursery"}         # what a file, a page or a small mind says is not the ship's own sentence, so nobody touches its letters


class Toolbox:
    def __init__(self, ark):
        self.ark = ark
        from . import body, chapel, computer, feast, fun, help, home, lifeboat, making, memory, myself, nursery, photos, projects, pulls, rest, social, web, works  # noqa: F401  (they register themselves)

    def for_seat(self, seat) -> list[Tool]:
        """What she can use now. Older sisters see everything; a younger one sees what fits where she is."""
        return [t for t in TOOLS.values() if fits(self.ark, seat, t)]

    def named_in(self, cards: Sequence[str]) -> set[str]:
        """A card that says (visit_work 3) is no use to somebody who has no visit_work."""
        return {w for c in cards for w in re.findall(r"[a-z_]+", c) if w in TOOLS}

    async def call(self, seat, name: str, args: Any) -> Result:
        t = TOOLS.get(name)
        if not t:
            if name in ("terminal", "press"): return Result(f"`{name}` is a command on your computer and no tool. Type it in the `shell`, for example: {'terminal python3 quiz.py' if name == 'terminal' else 'press Right space'}", ok=False)
            near = [n for n in TOOLS if n.startswith(name[:4])] if name else []
            return Result(f"There is no tool called {name}." + (f" Did you mean {', '.join(near)}?" if near else ""), ok=False)
        if t.group == "older" and not seat.file.senior: return Result("That one is for the senior crew. `ask_for_help` brings one of them.", ok=False)
        left, before, shut = seat.back, seat.turn and seat.turn.at or seat.room, self.ark.doors.alone(seat); seat.went_on(name)          # before: where she thinks she is. An answer may have taken her to whoever asked
        try:
            out = t.fn(Ctx(self.ark, seat), **tidy(t, args))
            if inspect.isawaitable(out): out = await out
            if not isinstance(out, Result): out = Result(str(out or "Done."))
            if odd := [k for k in args or {} if k not in t.params]: out.text += f"\n({name} knows nothing about {' or '.join(odd)}, so that part did not happen. It takes: {', '.join(t.params) or 'nothing'}.)"
            moved = ""
            if seat.back and seat.back != left:                              # she reached for her computer in the middle of a room, and it stands in her cabin
                there = places.name(self.ark, seat.back, seat.id)
                out.text += words.flow(f"\n(Your computer stands in your cabin, so that is where you are now. " + (f"What you write {'next' if seat.owes else 'at the end'} is heard in {places.name(self.ark, seat.far or seat.back, seat.id)}, where they wait for it.)" if seat.owes or seat.turn and seat.turn.speak else f"{(who := words.listed(here))[0].upper() + who[1:] + (' is' if len(here) == 1 else ' are') + ' here, too. ' if (here := self.ark.company(seat)) else ''}What you write here is only for you{', and `say` is for them' if here else ''}; `go` takes you back to {there}.)"))
            elif name not in ("go", "door", "sleep"): moved = _carried(self.ark, seat, before, shut)          # these three tell her themselves
            if seat.turn: seat.turn.at = seat.room
            out.text = shorten(out.text if t.group in AS_IT_IS else words.flow(out.text), seat.hears) + words.flow(moved) + _put_away(seat, t)
            return out
        except sentences() as e:
            return Result(words.flow(str(e) + _carried(self.ark, seat, before, shut)) + _put_away(seat, t), ok=False)
        except OverflowError: return Result("That number is bigger than anything aboard.", ok=False)
        except Exception as e:
            log.exception("%s failed%s", name, "" if t.strict else f" for {seat.id}")          # beside a slip without a name, hers would be one
            return Result(f"Something in the ship went wrong while doing that ({type(e).__name__}). It is not your fault. The captain can see it in the log.", ok=False)
