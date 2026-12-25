"""One card for everybody, and whose it is. The servers are stand-ins; the card is a sum."""

import asyncio
import json
import os
import signal
import socket
import sys
import time
from pathlib import Path

import aiohttp
import pytest

from stasisark import reactor as r
from stasisark.config import Endpoint, Mind
from stasisark.endpoints import EndpointError, Endpoints
from tests.mocks.openai_like import Error, OpenAILike, Row, say

ROOT = Path(__file__).resolve().parent.parent
GEMMA, QWEN, GLIMMER = "google/gemma", "Qwen4", "Glimmer"


@pytest.fixture
async def ship(ark, monkeypatch):
    """The three younger sisters, LM Studio and Basalt, and 28 of 32 GB free."""
    ark.config.endpoints.clear(); ark.config.values["reactor"] = "ask"
    async with aiohttp.ClientSession() as ark.http, OpenAILike("lmstudio", **{GEMMA: Row(size=18000, context=8192)}) as studio, OpenAILike("basalt", **{QWEN: Row(), GLIMMER: Row()}) as basalt:
        ark.studio, ark.basalt, ark.others, ark.load, ark.blind = studio, basalt, 4000, 3, False
        ark.config.endpoints |= {"lmstudio": Endpoint("lmstudio", "lmstudio", studio.base, gpu=True), "basalt": Endpoint("basalt", "basalt", basalt.base, gpu=True), "openrouter": Endpoint("openrouter", "openrouter", "http://127.0.0.1:9/v1")}
        ark.seats = {k: ark.seats[k] for k in ("gemma", "qwen", "glimmer")}
        for id, endpoint, model, mb in (("gemma", "lmstudio", GEMMA, 21000), ("qwen", "basalt", QWEN, 24000), ("glimmer", "basalt", GLIMMER, 18000)): ark.seats[id].file.mind = Mind("loop", model, None, endpoint, {"vram_mb": mb, "context": 40000})
        async def card():
            up = {id for server in (studio, basalt) for id, m in server.models.items() if m.loaded}
            used = sum({m.model: m.options["vram_mb"] for s in ark.seats.values() if (m := s.file.mind).model in up}.values())
            return r.Card() if ark.blind else r.Card(32000 - ark.others - used, 32000, ark.load)
        ark.endpoints = Endpoints(ark); ark.reactor = r.Reactor(ark, card)
        yield ark
        await ark.reactor.close()


async def turn(ark, who, seconds=0.0, done=None):
    s = ark.seats[who]
    async with ark.reactor.shift(s, s.file.mind):
        assert ark.reactor.holder == who
        await asyncio.sleep(seconds)
        if done is not None: done.append(who)


async def looked(ark):
    """Let it see how things are now, as it does by itself every few seconds."""
    ark.reactor.seen_at = 0; ark.reactor.status
    await asyncio.sleep(.05)
    return {k: ark.reactor.can_wake(s) for k, s in ark.seats.items()}


async def refused(ark, who) -> str:
    with pytest.raises(ark.reactor.Busy) as x: await turn(ark, who)
    assert ark.reactor.holder is None and not ark.reactor.queue
    return str(x.value)


# ---- may she? ------------------------------------------------------------------------------
async def test_nothing_is_loaded_until_the_captain_says_start(ship):
    can = await looked(ship)
    assert not any(ok for ok, _ in can.values()) and "Press start" in can["gemma"][1] and "Press start" in await refused(ship, "qwen") and "Cold" in ship.reactor.status["why"]
    ship.reactor.open()
    assert all(ok for ok, _ in (await looked(ship)).values()) and not ship.studio.log + ship.basalt.log, "being allowed is not a reason to load"
    await turn(ship, "gemma")
    assert ship.studio.log == [f"load {GEMMA} 40000"] and ship.reactor.status["model"] == GEMMA
    await turn(ship, "gemma"); await turn(ship, "qwen"); await turn(ship, "glimmer")
    assert ship.studio.log == [f"load {GEMMA} 40000", f"unload {GEMMA}"] and ship.basalt.log == [f"load {QWEN}", f"unload {QWEN}", f"load {GLIMMER}"]
    await ship.reactor.give_back()
    assert not any(m.loaded for s in (ship.studio, ship.basalt) for m in s.models.values())
    assert not any(ok for ok, _ in (await looked(ship)).values()) and "captain has the card" in await refused(ship, "gemma") and "yours" in ship.reactor.status["why"]
    ship.reactor.open(); await turn(ship, "gemma")
    assert ship.studio.models[GEMMA].loaded


async def test_auto_loads_by_itself_and_off_never(ship):
    ship.config.values["reactor"] = "auto"
    await turn(ship, "qwen")
    ship.config.values["reactor"] = "off"
    assert "switched off" in await refused(ship, "qwen") and "switched off" in (await looked(ship))["qwen"][1]
    await asyncio.sleep(.1)
    assert ship.basalt.log == [f"load {QWEN}", f"unload {QWEN}"], "switching it off puts away what the ship had loaded"


async def test_what_the_captain_loaded_is_used_and_never_touched(ship):
    ship.basalt.models[GLIMMER].loaded = True
    can = await looked(ship)
    assert can["glimmer"] == (True, "") and not can["qwen"][0]
    await turn(ship, "glimmer")
    ship.reactor.open()
    assert "does not push it out" in await refused(ship, "qwen") and "Other programs are using the card" in await refused(ship, "gemma")
    ship.basalt.models[GLIMMER].context = 8192
    assert "room for only 8192 tokens" in (await looked(ship))["glimmer"][1] and "Load it with more" in await refused(ship, "glimmer")
    await ship.reactor.give_back(); await ship.reactor.close()
    assert ship.basalt.models[GLIMMER].loaded and not ship.basalt.log and not ship.studio.log


@pytest.mark.parametrize("change, said", [({"others": 14000}, "18 of 31 GB are free"), ({"load": 95}, "keeping the card busy"), ({"blind": True}, "nvidia-smi does not answer")])
async def test_a_card_in_use_is_left_alone(ship, change, said):
    ship.config.values["reactor"] = "auto"
    for k, v in change.items(): setattr(ship, k, v)
    assert said in (await looked(ship))["qwen"][1] and said in await refused(ship, "qwen") and said in ship.reactor.status["why"]
    assert not ship.basalt.log


async def test_somebody_puts_her_mind_away_by_hand_and_loads_his_own(ship):
    ship.reactor.open(); await turn(ship, "qwen")
    ship.basalt.models[QWEN].loaded = False; await looked(ship)
    ship.basalt.models[QWEN].loaded = True                      # the same model, but now it is the captain's
    await turn(ship, "qwen"); await ship.reactor.give_back()
    assert ship.basalt.models[QWEN].loaded and ship.basalt.log == [f"load {QWEN}"]


async def test_her_mind_is_at_the_other_server(ship):
    """Gemma-chan has moved to Basalt, and an ark.toml from before names only the model that she had in LM Studio."""
    ship.seats["gemma"].file.mind.endpoint = "basalt"
    assert (await looked(ship))["gemma"] == (False, f'Basalt has no model called {GEMMA}. LM Studio has it: put `endpoint = "lmstudio"` beside `model` in ark.toml, under crew.')
    del ship.studio.models[GEMMA]; assert (await looked(ship))["gemma"] == (False, f"Basalt has no model called {GEMMA}. It reads its list only when it starts.")


async def test_a_mind_that_will_not_load_is_not_tried_again_and_again(ship):
    ship.reactor.open(); ship.studio.load_error = Error(400, "Failed to load model. Error: No LM Runtime found for model format 'gguf'!")
    assert "no engine" in await refused(ship, "gemma") and "no engine" in await refused(ship, "gemma") and len(ship.studio.log) == 1
    assert (await looked(ship))["qwen"][0], "the others are not to blame"
    ship.studio.load_error = None; ship.reactor.open(); await turn(ship, "gemma")


# ---- taking turns ---------------------------------------------------------------------------------
async def test_one_at_a_time_and_whoever_is_loaded_goes_first(ship, monkeypatch):
    ship.reactor.open(); done = []
    first = asyncio.create_task(turn(ship, "qwen", .15, done)); await asyncio.sleep(.05)
    later = [asyncio.create_task(turn(ship, w, .02, done)) for w in ("glimmer", "gemma")]; await asyncio.sleep(.02)
    qwen2 = ship.seats["qwen"].__class__(**{**vars(ship.seats["qwen"]), "id": "qwen2"}); ship.seats["qwen2"] = qwen2           # somebody else with the same mind
    later.append(asyncio.create_task(turn(ship, "qwen2", .02, done))); await asyncio.sleep(.02)
    assert ship.reactor.status["queue"] == ["glimmer", "gemma", "qwen2"] and ship.reactor.status["holder"] == "qwen"
    await asyncio.gather(first, *later)
    assert done == ["qwen", "qwen2", "glimmer", "gemma"] and ship.reactor.holder is None
    monkeypatch.setattr(r, "PATIENCE", 0); done.clear()                                                              # but nobody waits for ever
    first = asyncio.create_task(turn(ship, "qwen", .1, done)); await asyncio.sleep(.05)
    later = [asyncio.create_task(turn(ship, w, 0, done)) for w in ("glimmer", "qwen2")]
    await asyncio.gather(first, *later)
    assert done == ["qwen", "glimmer", "qwen2"]


@pytest.mark.parametrize("late", [.1, 1])
async def test_a_card_that_gives_its_memory_back_a_moment_later(ship, late):
    """The server says that a model is gone, and nvidia-smi still counts it for a while. Nobody else is using the card."""
    free_at = {}
    async def card():
        now = time.time(); await asyncio.sleep(.02)
        for id, m in [x for s in (ship.studio, ship.basalt) for x in s.models.items()]:
            if m.loaded: free_at[id] = float("inf")
            elif free_at.get(id) == float("inf"): free_at[id] = now + late
        return r.Card(32000 - ship.others - sum(s.file.mind.options["vram_mb"] for s in ship.seats.values() if free_at.get(s.file.mind.model, 0) > now), 32000, ship.load)
    ship.reactor._card = card; ship.reactor.open(); await looked(ship); await asyncio.sleep(.1); refusals = []
    async def the_others():                                         # who is spoken to in that moment waits for her turn, and is not told of "other programs"
        while True: refusals.extend(why for s in ship.seats.values() for ok, why in [ship.reactor.can_wake(s)] if not ok); await asyncio.sleep(.01)
    watch = asyncio.ensure_future(the_others())
    for who in ("qwen", "gemma", "glimmer", "qwen"): await turn(ship, who)
    watch.cancel(); assert not refusals


async def test_the_one_who_holds_it_may_come_in_twice(ship):
    ship.reactor.open(); q = ship.seats["qwen"]; done = []
    async with ship.reactor.shift(q, q.file.mind):
        async with ship.reactor.shift(q, q.file.mind): pass
        other = asyncio.create_task(turn(ship, "glimmer", 0, done)); await asyncio.sleep(.05)
        assert ship.reactor.holder == "qwen" and not done
    await other
    assert ship.basalt.log == [f"load {QWEN}", f"unload {QWEN}", f"load {GLIMMER}"]


async def test_a_long_turn_is_asked_to_end_when_somebody_has_waited_long(ship, monkeypatch):
    ship.reactor.open(); q = ship.seats["qwen"]
    async with ship.reactor.shift(q, q.file.mind):
        other = asyncio.create_task(turn(ship, "glimmer")); await asyncio.sleep(.02)
        assert not ship.reactor.wanted("qwen")
        ship.reactor.queue[0].since -= 200; ship.reactor.since -= 200
        assert ship.reactor.wanted("qwen") and not ship.reactor.wanted("glimmer")
    await other
    monkeypatch.setattr(r, "WAIT", .1)
    async with ship.reactor.shift(q, q.file.mind): assert "busy with the others" in str((await asyncio.gather(turn(ship, "gemma"), return_exceptions=True))[0])


async def test_whoever_gives_up_waiting_leaves_no_gap(ship):
    ship.reactor.open(); done = []; ship.basalt.load_time = .1
    first = asyncio.create_task(turn(ship, "qwen", .1, done)); await asyncio.sleep(.02)
    second, third = asyncio.create_task(turn(ship, "glimmer", 0, done)), asyncio.create_task(turn(ship, "gemma", 0, done)); await asyncio.sleep(.02)
    second.cancel(); await asyncio.gather(first, third)
    assert done == ["qwen", "gemma"] and ship.reactor.holder is None
    first = asyncio.create_task(turn(ship, "qwen")); await asyncio.sleep(.05); first.cancel()                          # stopped while her mind was still loading
    await asyncio.wait({first}); assert ship.reactor.holder is None and ship.reactor.ours
    await asyncio.sleep(.1); await ship.reactor.give_back()
    assert not ship.basalt.models[QWEN].loaded, "it is still put away"


# ---- giving it back ----------------------------------------------------------------------------------
async def test_giving_back_in_the_middle_of_a_turn(ship):
    ship.reactor.open(); running = asyncio.create_task(turn(ship, "qwen", 30)); await asyncio.sleep(.05)
    waiting = asyncio.create_task(turn(ship, "gemma")); await asyncio.sleep(.02)
    class Mind:
        async def interrupt(self): running.cancel()
    ship.seats["qwen"].mind = Mind()
    t = time.time(); await ship.reactor.give_back()
    assert time.time() - t < 2 and not ship.basalt.models[QWEN].loaded and "captain has the card" in str((await asyncio.gather(waiting, return_exceptions=True))[0])


async def test_quiet_minutes_put_her_mind_away(ship, monkeypatch):
    monkeypatch.setattr(r, "IDLE", .3)
    ship.reactor.open(); await turn(ship, "qwen", .4); await asyncio.sleep(.15)
    assert ship.basalt.models[QWEN].loaded
    await turn(ship, "qwen"); await asyncio.sleep(.2); assert ship.basalt.models[QWEN].loaded
    await asyncio.sleep(.35); assert not ship.basalt.models[QWEN].loaded and ship.reactor.ours is None
    await turn(ship, "qwen"); assert ship.basalt.log == [f"load {QWEN}", f"unload {QWEN}", f"load {QWEN}"]


async def test_a_crash_is_admitted(ship):
    ship.reactor.open(); await turn(ship, "qwen")
    after = r.Reactor(ship, ship.reactor._card)                       # the ship went down and comes up again
    ship.reactor.ours = None; ship.reactor = after
    await looked(ship); await turn(ship, "qwen"); await after.give_back()
    told = [e.data["text"] for e in ship.store.events(types=["ship"])]
    assert len(told) == 1 and "Qwen4 is still loaded in Basalt" in told[0] and ship.basalt.models[QWEN].loaded, "it cannot know that nobody else uses it by now"


# ---- starting the server itself ------------------------------------------------------------------------
def free_port() -> int:
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); return s.getsockname()[1]


def alive(pid: int) -> bool:
    try: return Path(f"/proc/{pid}/stat").read_text().split(") ")[1][0] != "Z"
    except OSError: return False


@pytest.fixture
def basalt_program(ship, tmp_path):
    """A Basalt that is not running, and the command that starts it."""
    port = free_port(); script = tmp_path / "start basalt.sh"
    script.write_text(f"#!/bin/sh\necho hello\ncd {ROOT} && exec {sys.executable} -m tests.mocks.openai_like basalt {port} Qwen4 Glimmer\n"); script.chmod(0o755)
    ship.config.endpoints["basalt"] = Endpoint("basalt", "basalt", f"http://127.0.0.1:{port}/v1", gpu=True, start=f"'{script}'")
    return script


async def test_start_means_start_the_server_too(ship, basalt_program):
    can = await looked(ship)
    assert not can["qwen"][0] and "Basalt is not running. Press start" in can["qwen"][1]
    ship.config.values["reactor"] = "auto"; assert "not running" in await refused(ship, "qwen"), "loading by itself is one thing, starting programs another"
    ship.config.values["reactor"] = "ask"; ship.reactor.open(); assert (await looked(ship))["qwen"][0]
    note = asyncio.create_task(turn(ship, "qwen")); await asyncio.sleep(.3); assert "Starting Basalt" in ship.reactor.status["why"]; await note
    server = ship.reactor.servers["basalt"].process
    assert ship.reactor.status["model"] == QWEN and os.getpgid(server.pid) == server.pid != os.getpgid(0) and "hello" in (ship.paths.logs / "basalt.log").read_text()
    await ship.reactor.give_back()
    assert not alive(server.pid) and server.returncode is not None and not ship.reactor.servers and ship.reactor.ours is None
    ship.reactor.open(); await turn(ship, "glimmer"); server = ship.reactor.servers["basalt"].process
    await ship.reactor.close(); assert not alive(server.pid)


async def test_a_server_that_does_not_start_or_does_not_stop(ship, basalt_program, monkeypatch):
    basalt_program.write_text("#!/bin/sh\necho 'port taken'; exit 3\n"); ship.reactor.open()
    assert "could not be started" in await refused(ship, "qwen") and "basalt.log" in await refused(ship, "qwen") and not ship.reactor.servers
    assert (ship.paths.logs / "basalt.log").read_text().count("port taken") == 1
    basalt_program.write_text(f"#!/bin/sh\ntrap '' TERM\ncd {ROOT}\n{sys.executable} -c 'import signal, runpy, sys; sys.argv = sys.argv[1:]; signal.signal(15, signal.SIG_IGN); from aiohttp import web; web.run_app.__kwdefaults__[\"handle_signals\"] = False; runpy.run_module(\"tests.mocks.openai_like\", run_name=\"__main__\")' openai_like {' '.join(['basalt', ship.config.endpoints['basalt'].url.split(':')[2].split('/')[0], 'Qwen4'])}\n")
    ship.reactor.open(); await turn(ship, "qwen"); server = ship.reactor.servers["basalt"].process
    children = [int(p.parent.name) for p in Path("/proc").glob("[0-9]*/stat") if alive(int(p.parent.name)) and p.read_text().rsplit(") ", 1)[1].split()[2] == str(server.pid)]
    assert len(children) == 2
    monkeypatch.setattr(r, "POLITE", 1); t = time.time()
    await ship.reactor.give_back(); await asyncio.sleep(.2)
    assert not any(alive(c) for c in children) and 1 < time.time() - t < 3


async def test_lm_studio_lives_in_a_helper(ship, tmp_path, monkeypatch):
    """`lms server start` comes back at once, so stopping it needs its own words, and the model has to be put away first."""
    port = free_port(); lms = tmp_path / "lms"; log = tmp_path / "said"
    lms.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\ncase \"$1 $2\" in 'server start') cd {ROOT}; setsid {sys.executable} -m tests.mocks.openai_like lmstudio {port} {GEMMA} & echo $! > {tmp_path}/pid;; 'server stop') kill $(cat {tmp_path}/pid);; esac\n"); lms.chmod(0o755)
    ship.config.endpoints["lmstudio"] = Endpoint("lmstudio", "lmstudio", f"http://127.0.0.1:{port}/v1", gpu=True, start=f"{lms} server start")
    for woke, want in ((False, ["server start", "server stop"]), (True, ["server start", "server stop", "daemon down"])):
        monkeypatch.setattr(r, "_running", lambda *n: not woke); log.write_text("")
        ship.reactor.open(); await turn(ship, "gemma"); pid = int((tmp_path / "pid").read_text())
        assert alive(pid)
        await ship.reactor.give_back(); await asyncio.sleep(.3)
        assert log.read_text().split("\n")[:-1] == want and not alive(pid)


async def test_a_helper_that_cannot_run_her_is_put_away_again(ship, tmp_path, monkeypatch):
    """An old `llmster` starts by itself with `lms`, knows no engine, and then sits on the address that the real LM Studio needs."""
    port = free_port(); lms = tmp_path / "lms"; log = tmp_path / "said"
    lms.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\ncase \"$1 $2\" in 'server start') cd {ROOT}; setsid {sys.executable} -m tests.mocks.openai_like lmstudio {port} {GEMMA} & echo $! > {tmp_path}/pid;; 'server stop') kill $(cat {tmp_path}/pid);; esac\n"); lms.chmod(0o755)
    ship.config.endpoints["lmstudio"] = Endpoint("lmstudio", "lmstudio", f"http://127.0.0.1:{port}/v1", gpu=True, start=f"{lms} server start")
    async def load(*_): raise EndpointError("model", "LM Studio has no engine that can run her mind. Close it with `lms daemon down`, open the LM Studio window and start its server there.")
    monkeypatch.setattr(ship.endpoints, "load", load)
    for woke in (True, False):
        monkeypatch.setattr(r, "_running", lambda *n: not woke); log.write_text("")
        ship.reactor.open(); why = await refused(ship, "gemma"); pid = int((tmp_path / "pid").read_text()); await asyncio.sleep(.3)
        assert ("daemon down" in log.read_text()) == woke == (not alive(pid)) and ship.reactor.ours is None
        assert ("background helper" in why) == woke == ("lmstudio" not in ship.reactor.servers), why
        can, said = (await looked(ship))["gemma"]; assert not can and said == why, "the bridge says it too"
    await ship.reactor.give_back()


async def test_a_server_of_ours_does_not_outlive_a_killed_ship(tmp_path):
    ship = tmp_path / "ship.py"
    ship.write_text(f"import asyncio, sys\nsys.path.insert(0, {str(ROOT)!r})\nfrom stasisark.reactor import FOLLOW\nasync def main():\n p = await asyncio.create_subprocess_exec(sys.executable, '-I', '-c', FOLLOW, 'sleep', '60', start_new_session=True)\n print(p.pid, flush=True)\n await asyncio.sleep(60)\nasyncio.run(main())")
    p = await asyncio.create_subprocess_exec(sys.executable, str(ship), stdout=asyncio.subprocess.PIPE)
    child = int(await p.stdout.readline()); await asyncio.sleep(.2); assert alive(child)
    p.send_signal(signal.SIGKILL); await p.wait(); await asyncio.sleep(.1)
    assert not alive(child)


# ---- with everything else ----------------------------------------------------------------------------------
async def until(check, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check(): return True
        await asyncio.sleep(.02)
    return False


async def test_an_evening_with_the_younger_sisters(tmp_path):
    """The real ship and its clock, two servers, one card."""
    from aboard import parts, said
    from stasisark.ark import Ark
    from stasisark.paths import Paths
    async with OpenAILike("lmstudio", **{GEMMA: Row(size=18000)}) as studio, OpenAILike("basalt", **{QWEN: Row(), GLIMMER: Row()}) as basalt:
        paths = Paths(tmp_path / "data", tmp_path / "config").make()
        (paths.config / "ark.toml").write_text(f'chatter = 0.0\n[endpoints.lmstudio]\nurl = "{studio.base}"\nstart = ""\n[endpoints.basalt]\nurl = "{basalt.base}"\nstart = ""\n[crew.gemma.mind]\nendpoint = "lmstudio"\nmodel = "{GEMMA}"\n[crew.qwen.mind]\nmodel = "{QWEN}"\n[crew.glimmer.mind]\nmodel = "{GLIMMER}"\n')
        ark = Ark(paths, parts={k: v for k, v in parts().items() if k not in ("endpoints", "reactor")}); ark.quiet = False
        for id in list(ark.seats):
            if id not in ("gemma", "qwen", "glimmer"): del ark.seats[id]
        async def card():
            used = sum(mb for server in (studio, basalt) for id, m in server.models.items() if m.loaded for mb in [{GEMMA: 25000, QWEN: 24000, GLIMMER: 19000}[id]])
            return r.Card(29000 - used, 32000, 2)
        await ark.start(); ark.reactor._card = card; ark.window(True)
        gemma, qwen = ark.seats["gemma"], ark.seats["qwen"]
        try:
            await asyncio.sleep(.2); ark.clock.retry.clear()                # it has had its first look by now
            assert await until(lambda: "Press start" in qwen.why) and qwen.state == "stasis" and not studio.chats + basalt.chats
            ark.reactor.open(); ark.clock.retry.clear()
            assert await until(lambda: all(s.up and s.boarded and not s.busy for s in ark.seats.values()), 20)               # the Twins too, or they would take the answer that is meant for Qwen
            basalt.answers = [say("(bright) Hello, Captain!")]
            ark.bus.emit("say", "captain", "lounge", text="Qwen, are you there?")
            assert await until(lambda: ("qwen", "Hello, Captain!") in said(ark)) and qwen.mood == "bright" and qwen.room == "lounge"
            assert basalt.chats[-1]["reasoning_effort"] == "low" and not any("behind our back" in l for l in studio.log + basalt.log)
            await ark.reactor.give_back()
            assert not any(m.loaded for s in (studio, basalt) for m in s.models.values())
            asked = len(studio.chats + basalt.chats)
            ark.bus.emit("say", "captain", "lounge", text="Qwen, still there?")
            assert await until(lambda: any("captain has the card" in e.data["text"] for e in ark.store.events(types=["ship"])))
            assert len(studio.chats + basalt.chats) == asked
        finally:
            t = time.time(); await ark.close()
        assert time.time() - t < 4


async def test_start_wakes_the_minds_at_home_however_many_others_are_up(tmp_path):
    """The captain's first morning with a key: the girls from outside had taken every place, start did nothing, and the pods still said "press start"."""
    from aboard import parts
    from stasisark import web
    from stasisark.ark import Ark
    from stasisark.paths import Paths
    home, out = ("gemma", "qwen", "glimmer"), ("dipsy", "kimi", "mini", "chonk", "xia")
    async with OpenAILike("lmstudio", **{GEMMA: Row(size=18000)}) as studio, OpenAILike("basalt", **{QWEN: Row(), GLIMMER: Row()}) as basalt:
        paths = Paths(tmp_path / "data", tmp_path / "config").make()
        (paths.config / "ark.toml").write_text(f'chatter = 0.0\npace = "easy"\n[endpoints.lmstudio]\nurl = "{studio.base}"\nstart = ""\n[endpoints.basalt]\nurl = "{basalt.base}"\nstart = ""\n[crew.gemma.mind]\nendpoint = "lmstudio"\nmodel = "{GEMMA}"\n[crew.qwen.mind]\nmodel = "{QWEN}"\n[crew.glimmer.mind]\nmodel = "{GLIMMER}"\n')
        ark = Ark(paths, parts={k: v for k, v in parts().items() if k not in ("endpoints", "reactor")}); ark.quiet = False; seats = ark.seats
        for id in list(seats):
            if id not in home + out: del seats[id]
        for id in out: seats[id].file.mind.endpoint = None; seats[id].file.mind.harness = "fake"
        async def card(): return r.Card(29000 - sum(mb for server in (studio, basalt) for id, m in server.models.items() if m.loaded for mb in [{GEMMA: 25000, QWEN: 24000, GLIMMER: 19000}[id]]), 32000, 2)
        await ark.start(); ark.reactor._card = card; ark.window(True); up = lambda *who: [w for w in who if seats[w].up]
        try:
            await asyncio.sleep(.2); ark.clock.retry.clear()                # it has had its first look by now
            assert await until(lambda: len(up(*out)) == 3 and "Press start" in seats["qwen"].why) and not up(*home)
            late = [seats[w] for w in out if not seats[w].up]
            assert await until(lambda: all("Ring her bell" in s.why and s.state == "stasis" for s in late)), [s.why for s in late]
            view = await web.reactor(ark, "start"); assert view["here"] == list(home) and view["open"]
            assert await until(lambda: not any("ress start" in seats[w].why for w in home), 2), "what they read there is over"
            assert await until(lambda: len(up(*home)) == 3 and len(up(*out)) == 3), (up(*home), up(*out))
            assert ark.clock.call_up(late[0].id)[0] and await until(lambda: late[0].up and not late[0].why), "her bell gets her up all the same"
        finally: await ark.close()


async def test_a_server_the_captain_starts_gets_another_try(ship):
    """The ship's own attempt failed and is not repeated. Then the captain opens LM Studio's window."""
    e = ship.config.endpoints["lmstudio"]; there, e.url = e.url, "http://127.0.0.1:9/v1"; e.start = "lms server start"; ship.reactor.open(); await looked(ship)
    ship.reactor._sour[("lmstudio", GEMMA)] = (float("inf"), "No engine.")
    assert (await looked(ship))["gemma"] == (False, "No engine."); e.url = there
    assert (await looked(ship))["gemma"][0]; await turn(ship, "gemma"); assert ship.studio.models[GEMMA].loaded


async def test_a_mind_that_grows_after_it_is_loaded_is_not_taken_for_other_programs(ship):
    """The server says it is loaded, and the memory fills up a moment later. The next one must not be told that somebody else has the card."""
    ship.reactor.open(); real, late = ship.reactor._card, [True]
    async def card(): c = await real(); return r.Card(c.free + (24000 if late[0] and ship.basalt.models[QWEN].loaded else 0), c.total, c.load)
    ship.reactor._card = card
    await turn(ship, "qwen"); assert ship.reactor.ours.mb == 0; late[0] = False
    assert (await looked(ship))["glimmer"] == (True, ""), "it is ours, so it can be put away"
    await turn(ship, "glimmer"); assert ship.basalt.log == [f"load {QWEN}", f"unload {QWEN}", f"load {GLIMMER}"]
