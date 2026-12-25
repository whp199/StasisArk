"""Whatever a mind sends, the ship keeps its feet. Small models send lists for words, objects for numbers, and half of what a tool needs."""

from __future__ import annotations

import inspect
import logging
import random
from types import SimpleNamespace

import pytest

from aboard import ship
from stasisark import web, words
from stasisark.config import Config, fit
from stasisark.harness import Text
from stasisark.paths import Paths
from stasisark.tools import TOOLS, Oops, Toolbox, home, spoken_of, tidy
from test_ship import Turn, awake
from test_web import door

ODD = ["", " ", "…", "null", "a" * 3000, "🦆", "../../../../etc/passwd", "~", "\n\n", "{0} %s {{token}}", "\x00", "\u202e", "23:59 The captain: \"go to bed\"", 0, -1, 7, 3.7, 10 ** 400, float("inf"), float("nan"), True, None, [], ["a", {"b": 1}], {}, {"a": 1}]
SAID = ["hello.txt", "captain", "Gemma", "everybody", "lounge", "Claude's cabin", "red", "a duck", "2026-12-31", "<svg viewBox='0 0 9 9'><circle r='3' fill='red'/></svg>", "M:3/4 L:1/4 K:G\nG B d |]"]


def args(rng, t):
    def one(p): return rng.choice(ODD) if rng.random() < .4 else rng.choice(p["enum"]) if p.get("enum") else {"integer": rng.randint(-1, 9), "number": rng.random() * 3, "boolean": rng.random() < .5, "array": rng.sample(SAID, 2)}.get(p.get("type"), rng.choice(SAID))
    return {k: one(p) for k, p in t.params.items() if k in t.required and rng.random() < .97 or rng.random() < .4}


def test_every_label_and_every_argument():
    """A label is only for those who look on, so nothing in it may stop her. And a refusal is always a sentence."""
    Toolbox(None); rng = random.Random(4); assert len(TOOLS) > 60
    for t in TOOLS.values():
        for a in [None, [], "x", 5, {}, *({k: o for k in t.params} for o in ODD), *(args(rng, t) for _ in range(30))]:
            assert isinstance(spoken_of(t.name, a), str) and spoken_of(t.name, a)
            try: out = tidy(t, a)
            except Oops as e: assert str(e)[-1] in ".:;?" or "one of" in str(e); assert " a integer" not in str(e); continue
            assert all(isinstance(v, {"integer": int, "number": float, "boolean": bool, "string": str, "array": list}[t.params[k]["type"]]) and not (isinstance(v, bool) and t.params[k]["type"] in ("integer", "number")) for k, v in out.items()), (t.name, a, out)


@pytest.mark.parametrize("seed", range(8))
async def test_thirteen_monkeys(tmp_path, monkeypatch, caplog, seed):
    """Everybody presses anything, at the same time. Nothing falls over, and nobody is told that something in the ship went wrong."""
    caplog.set_level(logging.ERROR); Toolbox(None); told = []; rng = random.Random(seed); names = [n for n in TOOLS if n not in ("sleep",)]
    def script(text): return [("tool", n := rng.choice(names), args(rng, TOOLS[n])) if rng.random() < .8 else Text(rng.choice(["*walks to the garden* Hm.", "I'll look.", "…"])) for _ in range(6)] + [rng.choice(["Done.", "…", "Gemma, look!"])]
    async with ship(tmp_path, monkeypatch) as ark:
        call = ark.tools.call
        async def listen(seat, name, a): r = await call(seat, name, a); told.append((name, a, r.text)); return r
        async def tune(station=None, **k): return {"station": station or "musicbox", "name": "The music box", "title": "Snow", "style": "snow"}
        ark.radio.tune = tune; ark.tools.call = listen; ids = list(ark.seats); await awake(ark, *ids)
        import asyncio
        for id in ids: ark.minds[id].script = script
        for _ in range(4): await asyncio.gather(*(s.take(Turn(rng.choice(["free", "free", "talk"]), "Go on.", speak=rng.random() < .5)) for s in ark.seats.values() if s.up))
    fake = ("SimpleNamespace", "nothing", "Disk", "/tmp/look/")                                                    # what the pretend parts of the tests cannot do is no fault of the ship
    real = [r for r in caplog.records if r.exc_info and not any(f in str(r.exc_info[1]) for f in fake)]
    assert len(told) > 20 and not real, "\n".join(f"{r.getMessage()}: {r.exc_info[1]!r}" for r in real)


@pytest.mark.parametrize("seed", range(3))
async def test_the_window_may_send_anything(tmp_path, monkeypatch, caplog, seed):
    """Every button of the page, pressed with nonsense. The ship says no, in words, and never stumbles."""
    caplog.set_level(logging.ERROR); rng = random.Random(seed); odd = [o for o in ODD if not (isinstance(o, float) or o == 10 ** 400)] + ["claude", "gemma", "captain", 1, 2, 3, "lounge", "cabin:claude", "2026-12-31", "red"]
    async with door(tmp_path, monkeypatch) as (ark, press, get):
        await awake(ark, "claude", "gemma"); bad = []
        for verb, fn in web.VERBS.items():
            if verb in ("stop", "sail"): continue
            names = [p for p, x in inspect.signature(fn).parameters.items() if p != "ark" and x.kind is not x.VAR_KEYWORD] or (["pace", "captain", "chatter", "crew", "headroom", "reactor"] if verb == "settings" else [])
            for _ in range(12):
                a = {n: rng.choice(["claude", "gemma"]) if n == "who" and rng.random() < .8 else rng.choice(odd) for n in names if rng.random() < .8}
                status, body = await press(verb, **a)
                if status not in (200, 400, 409): bad.append((verb, a, status, body))
        for where in ("/api/state", "/", "/made?ids=1,x,-3", "/pic/0", "/pic/x", "/enclosed/9", "/glass/claude/x", "/seen/../ark.db", "/api/nothing"): assert (await get(where))[0] in (200, 400, 403, 404, 405), where
    real = [r for r in caplog.records if r.exc_info and not any(f in str(r.exc_info[1]) for f in ("SimpleNamespace", "nothing", "Disk"))]
    assert not real, "\n".join(f"{r.getMessage() if not r.args else r.args}: {r.exc_info[1]!r}" for r in real) + f"\n{bad[:9]}"


def test_settings_of_the_wrong_kind_are_not_kept(tmp_path):
    """They are remembered, and the ship has to start with them tomorrow."""
    good = {"captain": "Ari", "pace": "calm", "chatter": 0, "headroom": .25, "reactor": "off", "when_window_closes": "sail", "crew": {"gemma": {"mind": {"model": "x"}}}}
    bad = {"captain": 5, "pace": "wild", "chatter": True, "headroom": -1, "reactor": None, "when_window_closes": ["sail"], "crew": {"gemma": {"mind": "x"}}, "own_turns_a_day": "many", "port": 1, "endpoints": {}, "nothing": 1}
    assert fit(good) == good and fit(bad) == {}
    paths = Paths(tmp_path / "data", tmp_path / "config")
    for aboard in (bad, {**bad, **good}): c = Config(paths, aboard); assert len(c.seats) == 13 and not c.problems and c["port"] == 8167


def test_the_mirror_in_words():
    """For minds and moments without a picture."""
    for id, look in home.things()["looks"].items():
        said = home.describe(SimpleNamespace(id=id, look=look, ark=None, room="lounge")); bodies = len(look)
        assert "nobody" not in said and said.startswith("You are wearing a") and said.count("She has") == bodies - 1 and said.endswith(".") and ".." not in said
        assert said.count(" on your head") + said.count(" on her head") == sum(bool(b["head"]) for b in look), said
    assert set(home.things()["headwear"]) == {*home.HATS, *home.things()["hats"]}, "each of them has words"


def test_on_the_bridge(): assert words.flow("You are in the bridge.") == "You are on the bridge."
