"""On somebody else's computer: a word wrong in the settings, half an installation, a disk that is full. The ship starts all the same, or says in a sentence why it does not."""

from __future__ import annotations

import errno
import os
import shutil
import socket
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from stasisark import __main__ as cli
from stasisark import doctor, reactor
from stasisark.config import Config, Endpoint, fit
from stasisark.harness import cell
from stasisark.paths import Paths
from tests.aboard import ship
from tests.mocks.openai_like import OpenAILike, Row

ROOT = Path(__file__).parents[1]


# ---- out of the captain's own backup ----------------------------------------------------

async def test_both_folders_out_of_a_backup(tmp_path, monkeypatch):
    """They were copied while everybody was up. On another computer, in another place, everybody is aboard again, and so are the moments in stasis."""
    (tmp_path / "was").mkdir()
    async with ship(tmp_path / "was", monkeypatch) as ark:
        (ark.seats["gemma"].home / "poem.txt").write_text("a poem"); ark.bus.emit("say", "captain", "lounge", text="Good evening, everybody")
        m = ark.stasis.keep("before the holidays", "captain"); subprocess.run(["cp", "-a", tmp_path / "was", tmp_path / "now"], check=True)
    shutil.rmtree(tmp_path / "was")
    async with ship(tmp_path / "now", monkeypatch) as ark:
        assert (ark.seats["gemma"].home / "poem.txt").read_text() == "a poem" and str(tmp_path / "now") in str(ark.seats["gemma"].home) and "Good evening, everybody" in [e.data["text"] for e in ark.store.events(types=["say"])]
        (ark.seats["gemma"].home / "poem.txt").unlink(); assert m.name in [x.name for x in ark.stasis.moments()] and ark.stasis.fetch(ark.stasis.moment(m.name), "home/gemma", "poem.txt") == "poem.txt"


# ---- settings written by hand -----------------------------------------------------------

def settings(tmp_path, text): (tmp_path / "config").mkdir(exist_ok=True); (tmp_path / "config/ark.toml").write_text(text); return Config(Paths(tmp_path / "data", tmp_path / "config"))

@pytest.mark.parametrize("wrong, name", [('port = "8167"', "port"), ("port = 0", "port"), ("port = true", "port"), ('pace = "fast"', "pace"), ("captain = 5", "captain"), ("watch_minutes = 0", "watch_minutes"), ("own_turns_a_day = -3", "own_turns_a_day"), ('endpoints = "x"', "endpoints"),
                                         ("[crew]\nqwen = 5", "crew"), ('radio = "loud"', "radio"), ('[endpoints.mine]\nurl = "http://127.0.0.1:9/v1"', "[endpoints.mine]"), ('[endpoints.mine]\nkind = "ollama"\nurl = "http://127.0.0.1:9/v1"', "[endpoints.mine]")])
def test_one_wrong_word(wrong, name, tmp_path):
    """It is left out and named. The right ones beside it count."""
    c = settings(tmp_path, f'ship = "Whale"\n{wrong}\n'); assert len(c.problems) == 1 and name in c.problems[0] and "left out" in c.problems[0]
    assert c["ship"] == "Whale" and c["port"] == 8167 and "mine" not in c.endpoints and len(c.seats) == len(settings(tmp_path, "").seats)


@pytest.mark.parametrize("text", [b"ship = Whale\n", b"\xff\xfe\x00nonsense"])
def test_a_page_that_is_no_page_of_settings(text, tmp_path):
    (tmp_path / "config").mkdir(); (tmp_path / "config/ark.toml").write_bytes(text); c = Config(Paths(tmp_path / "data", tmp_path / "config")); assert "could not be read" in c.problems[0] and c["port"] == 8167


def test_somebody_elses_page_on_the_port(tmp_path, monkeypatch, capsys):
    """Another program answers where the ship should be. It is not opened as if it were the ship, not asked how the girls are, and not stopped."""
    p = Paths(tmp_path / "data", tmp_path / "config"); p.make(); cfg = Config(p); args = SimpleNamespace(window=False, leave=False, now=False)
    monkeypatch.setattr(cli, "ask", lambda *a, **k: {"seats": [{"name": "Nobody", "state": "awake"}]}); monkeypatch.setattr(cli.subprocess, "Popen", lambda *a, **k: pytest.fail("nothing is started"))
    assert cli.cmd_open(p, cfg, args) == 1 and "Something else answers at" in (err := capsys.readouterr().err) and "port = …" in err
    assert cli.cmd_status(p, cfg, args) == 1 and "not running" in (said := "".join(capsys.readouterr())) and "Nobody" not in said


def test_what_is_right_counts(tmp_path):
    c = settings(tmp_path, 'port = 9000\npace = "calm"\n[endpoints.mine]\nid = "x"\nkind = "openai"\nurl = "http://127.0.0.1:9/v1"\n[endpoints.lmstudio]\nstart = ""\n[crew.gemma.mind]\nmodel = "small"\nendpoint = "mine"\n[crew.qwen]\naboard = false\n')
    assert not c.problems and c["port"] == 9000 and c.endpoints["mine"].id == "mine" and c.endpoints["lmstudio"].start == "" and c.endpoints["lmstudio"].url and "qwen" not in c.seats
    assert (m := c.seats["gemma"].mind).model == "small" and "vram_mb" not in m.options, "the size was measured for the model she had before"
    assert "vram_mb" in settings(tmp_path, "").seats["gemma"].mind.options and fit({"watch_minutes": 0}) == {} and fit({"watch_minutes": 5})


async def test_the_doctor_names_a_mind_that_is_not_there(tmp_path):
    """Basalt answers and has Qwen, but nobody put Gemma-chan's mind on its list."""
    async with OpenAILike("basalt") as s:
        c, said = settings(tmp_path, f'[endpoints.basalt]\nurl = "{s.base}"\n'), []; c.seats = {id: c.seats[id] for id in ("gemma", "qwen")}; s.models[c.seats["qwen"].mind.model] = Row()
        await doctor.addresses(Paths(tmp_path / "data", tmp_path / "config"), c, lambda *line: said.append(line))
        assert said == [(True, "Basalt answers, for Qwen"), (False, f"Gemma-chan: Basalt has no model called {c.seats['gemma'].mind.model}. Another one can be named for her in ark.toml, under crew: `model`, and `endpoint` for the server that has it.")] and not s.log
        said.clear(); s.models[c.seats["gemma"].mind.model] = Row(state="failed")          # it is on the list, and Basalt could not load it
        await doctor.addresses(Paths(tmp_path / "data", tmp_path / "config"), c, lambda *line: said.append(line))
        assert said == [(True, "Basalt answers, for Qwen"), (False, f"Gemma-chan: Basalt could not load {c.seats['gemma'].mind.model}. Its own log says why.")]


async def test_the_page_can_say_what_is_wrong(tmp_path, monkeypatch):
    from stasisark import web
    (tmp_path / "config").mkdir(); (tmp_path / "config/ark.toml").write_text('pace = "fast"\n')
    async with ship(tmp_path, monkeypatch, chatter=0) as ark: assert "pace" in web.state(ark)["problems"][0] and not [e for e in ark.store.events(types=["ship"]) if "pace" in str(e.data)]


# ---- why there is no ship -----------------------------------------------------------------

@pytest.fixture
def place(tmp_path, monkeypatch):
    monkeypatch.setenv("ARK_HOME", str(tmp_path / "data")); monkeypatch.setenv("ARK_CONFIG", str(tmp_path / "config")); return tmp_path


@pytest.mark.parametrize("e, said", [(sqlite3.DatabaseError("file is not a database"), "is damaged"), (sqlite3.OperationalError("database or disk is full"), "is full"), (OSError(errno.ENOSPC, "No space left on device"), "is full"), (PermissionError(errno.EACCES, "Permission denied", "/x/y"), "Permission denied (/x/y)")])
def test_a_reason_in_one_sentence(e, said, place): assert said in (why := cli.cannot(e, Paths())) and str(place) in why and "\n" not in why


def test_a_memory_that_cannot_be_read(place, capsys):
    (place / "data").mkdir(); (place / "data/ark.db").write_bytes(b"this was a database once" * 200)
    r = subprocess.run([cli.sys.executable, "-m", "stasisark", "up"], env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True, timeout=30)
    assert r.returncode == 1 and "is damaged" in r.stderr and "ark stasis back" in r.stderr.splitlines()[-1] and (place / "data/ark.db").read_bytes().startswith(b"this was"), "and nothing of it is thrown away"


def test_a_file_where_the_folder_should_be(place, capsys): (place / "data").write_text("hello"); assert cli.main(["up"]) == 1 and "ARK_HOME" in capsys.readouterr().err


def test_somebody_elses_ship_is_not_opened(place, monkeypatch, capsys):
    """Two people on one computer: the other one's ship answers at the same address."""
    monkeypatch.setattr(cli, "ask", lambda *a: {"ship": "Whale", "seats": []}); monkeypatch.setattr(cli, "show", lambda *a: pytest.fail("that window is somebody else's"))
    assert cli.main(["open"]) == 1 and "another `port" in capsys.readouterr().err and cli.main(["status"]) == 1


def test_a_door_that_is_taken(place):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); s.listen(); port = s.getsockname()[1]; (place / "config").mkdir(); (place / "config/ark.toml").write_text(f'port = {port}\nwindow = "none"\n' + "".join(f"[crew.{p.stem}]\naboard = false\n" for p in (ROOT / "stasisark/crew").glob("*.toml")))
        r = subprocess.run([cli.sys.executable, "-m", "stasisark", "up"], env={**os.environ, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True, timeout=40)
    assert r.returncode == 1 and f"She needs two ports, {port} and {port + 1}" in r.stderr and "Traceback" not in r.stderr.splitlines()[-1]


# ---- `./ark` without uv -------------------------------------------------------------------------

PYTHON = """#!/bin/sh
[ "$1" = -P ] && shift
case "$1 $2" in
"-c import sys;"*) exit ${OLD:-0};;
"-V "*) echo "Python 3.9.2";;
"-m venv") mkdir -p "$4/bin"; cat > "$4/bin/python" <<'X'
#!/bin/sh
d=$(dirname "$0")
[ "$1" = -P ] && shift
[ "$1" = -c ] && { [ -e "$d/whole" ]; exit; }
shift; echo "aboard: $*"
X
cat > "$4/bin/pip" <<'X'
#!/bin/sh
[ -n "$OFFLINE" ] && exit 1
touch "$(dirname "$0")/whole"
X
chmod +x "$4/bin/python" "$4/bin/pip"; echo made >> "$4/../made";;
esac
"""

@pytest.fixture
def ashore(tmp_path):
    """A computer without uv, whose python3 is ours. `ark(…)` runs the real script there."""
    tools, here = tmp_path / "bin", tmp_path / "here"; tools.mkdir(); here.mkdir(); shutil.copy2(ROOT / "ark", here / "ark")
    for t in ("sh", "dirname", "readlink", "mkdir", "cat", "chmod", "touch", "env"): (tools / t).symlink_to(shutil.which(t))
    (tools / "python3").write_text(PYTHON); (tools / "python3").chmod(0o755)
    def ark(*args, **env): return subprocess.run([str(here / "ark"), *args], env={"PATH": str(tools), "HOME": str(tmp_path), **env}, capture_output=True, text=True, timeout=20)
    return here, ark


def test_the_first_time_without_the_internet(ashore):
    """The first try leaves half a .venv. The next one mends it, and after that nothing is made again."""
    here, ark = ashore; r = ark(OFFLINE="1"); assert r.returncode == 1 and "takes the internet" in r.stderr and "aboard" not in r.stdout and (here / ".venv/bin/python").exists()
    assert (r := ark("status")).returncode == 0 and r.stdout.strip() == "aboard: stasisark status" and ark().stdout.strip() == "aboard: stasisark" and (here / "made").read_text() == "made\nmade\n"


def test_an_old_python(ashore): r = ashore[1](OLD="1"); assert r.returncode == 1 and "needs Python 3.12" in r.stderr and "Python 3.9.2" in r.stderr and not (ashore[0] / ".venv").exists()


# ---- what is installed, and where -----------------------------------------------------------------

def test_a_program_from_npm(tmp_path, monkeypatch):
    """nvm keeps node and what npm installs in the captain's home. Both come into the cell (npm's packages all together, because they need each other), and nothing else of that home does."""
    node = tmp_path / ".nvm/versions/node/v26"; whole = node / "lib/node_modules/@openai/codex"; (whole / "bin").mkdir(parents=True); (node / "bin").mkdir(); (node / "bin/node").write_text("#!/bin/sh\n"); (whole / "bin/codex.js").write_text("#!/usr/bin/env node\n")
    for f in (node / "bin/node", whole / "bin/codex.js"): f.chmod(0o755)
    (node / "bin/codex").symlink_to("../lib/node_modules/@openai/codex/bin/codex.js"); monkeypatch.setenv("PATH", str(node / "bin")); monkeypatch.setenv("HOME", str(tmp_path))
    binds, there = cell.find("codex"); assert there == "/cli/node_modules/@openai/codex/bin/codex.js" and binds == ["--ro-bind", str(node / "bin/node"), "/cli/bin/node", "--ro-bind", str(node / "lib/node_modules"), "/cli/node_modules"]
    monkeypatch.setenv("PATH", "/nowhere"); assert cell.find("no-such-program") is None


async def test_what_is_missing_has_a_name(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0) as ark:
        from stasisark import harness
        c = ark.seats["claude"]; c.file.mind.harness = "claude"; monkeypatch.undo(); monkeypatch.setattr(cell, "find", lambda command: None); assert "is not installed here" in harness.missing(ark, c)
    assert "Basalt is not where the ship looks for it" in reactor.absent(Endpoint("b", "basalt", "http://127.0.0.1:1/v1", start="~/nowhere/start-basalt.sh --lazy")) and not reactor.absent(Endpoint("b", "basalt", "http://127.0.0.1:1/v1", start="sh -c true"))


async def test_any_python_with_numpy_will_do(tmp_path, monkeypatch):
    def python(name, code): p = tmp_path / name; p.write_text(f"#!/bin/sh\nexit {code}\n"); p.chmod(0o755); return str(p)
    with_it, without = python("a", 0), python("b", 1); monkeypatch.setattr(doctor.sys, "executable", without); monkeypatch.setattr(doctor.shutil, "which", lambda *a, **k: without)
    c = Config(Paths(tmp_path / "data", tmp_path / "config")); c.values["radio"] = {"python": with_it}; assert await doctor.numpy(c)
