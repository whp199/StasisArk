"""What the window shows: the page's own code, run by node (stage.mjs)."""

import shutil
import subprocess
from pathlib import Path

import pytest

from stasisark import __main__ as cli

NODE, HERE = shutil.which("node"), Path(__file__).with_name("stage.mjs")


def node(name: str): return subprocess.run([NODE, str(HERE), name], capture_output=True, text=True, timeout=60)
NAMES = node("--list").stdout.splitlines() if NODE else ["(needs node)"]


@pytest.mark.skipif(not NODE, reason="needs node")
@pytest.mark.parametrize("name", NAMES)
def test_the_page(name): r = node(name); assert r.returncode == 0, r.stderr[-1500:]


def test_there_are_tests_for_the_page(): assert not NODE or len(NAMES) > 5, f"stage.mjs did not even start: {node('--list').stderr[-600:]}"


def test_a_window_that_chrome_remembers(monkeypatch):
    """Chrome forgets how large a window was if there are dots in the name of its address: the ship came back half a screen wide each time."""
    called = []; monkeypatch.setattr(cli.subprocess, "Popen", lambda a, **k: called.append(a)); monkeypatch.setenv("WAYLAND_DISPLAY", "x"); monkeypatch.setattr(cli.shutil, "which", lambda n: f"/bin/{n}"); monkeypatch.setattr(cli, "taken_by_another", lambda a: a.endswith(":9/"))
    cli.show("http://127.0.0.1:8167/", "app"); assert called == [["/bin/google-chrome-stable", "--app=http://localhost:8167/"]]
    cli.show("http://127.0.0.1:8167/", "browser"); assert called[1] == ["/bin/xdg-open", "http://127.0.0.1:8167/"], "in a tab the address is what it is"
    cli.show("http://127.0.0.1:9/", "app"); assert called[2][1] == "--app=http://127.0.0.1:9/", "somebody else has localhost there"
