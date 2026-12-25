"""The command line: what happens before anybody is awake."""

from __future__ import annotations

import fcntl
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time

import pytest

from stasisark import __main__ as cli
from stasisark.__main__ import main


@pytest.fixture
def place(tmp_path, monkeypatch):
    monkeypatch.setenv("ARK_HOME", str(tmp_path / "here")); monkeypatch.setenv("ARK_CONFIG", str(tmp_path / "config"))
    kept = tmp_path / "kept" / "data"; (kept / "crew" / "claude" / "home").mkdir(parents=True); (kept / "run").mkdir()
    (kept / "crew" / "claude" / "home" / "me.md").write_text("I like whales."); (kept / "crew" / "claude" / "link").symlink_to("/nowhere")
    db = sqlite3.connect(kept / "ark.db"); db.execute("create table x(y)"); db.commit(); db.close()
    s = socket.socket(socket.AF_UNIX); s.bind(str(kept / "crew" / "s")); s.close()
    return tmp_path


def test_a_kept_ship_sails_on(place, capsys):
    assert main(["restore", str(place / "kept")]) == 0
    here = place / "here"
    assert (here / "crew/claude/home/me.md").read_text() == "I like whales." and (here / "crew/claude/link").is_symlink() and not (here / "crew/s").exists()
    assert here.stat().st_mode & 0o777 == 0o700 and not (here / "run/ark.lock").exists()
    (here / "crew/claude/home/me.md").write_text("I like buses.")
    assert main(["restore", str(place / "kept")]) == 1 and "aboard already" in capsys.readouterr().err       # nobody is written over
    assert (here / "crew/claude/home/me.md").read_text() == "I like buses."


def test_only_a_ship_that_lies_still_is_copied(place, capsys):
    with open(place / "kept/data/run/ark.lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        assert main(["restore", str(place / "kept" / "data")]) == 1 and "sailing" in capsys.readouterr().err
    assert main(["restore", str(place / "nothing")]) == 1 and main(["restore"]) == 1 and not (place / "here/ark.db").exists()


def test_a_newer_program_comes_in_by_itself(place, monkeypatch, capsys):
    """The ship was left running, and its program has changed since. Whoever opens it gets the new one, unless that would wake somebody."""
    (place / "config").mkdir(); (place / "config" / "ark.toml").write_text(f'port = {8300 + os.getpid() % 500}\nwindow = "none"\n'); lock = place / "here" / "run" / "ark.lock"
    def pid(): return int(lock.read_text())
    try:
        assert main(["open"]) == 0; first = pid(); assert main(["open"]) == 0 and pid() == first and "newer" not in capsys.readouterr().out
        os.utime(lock, (time.time() - 1e7,) * 2); state = cli.ask(cli.config(cli.Paths())); assert not any(g["state"] == "awake" for g in state["seats"])
        monkeypatch.setattr(cli, "ask", lambda *a: {**state, "seats": [{"state": "awake"}]}); assert main(["open"]) == 0 and pid() == first and "`ark down`" in capsys.readouterr().out
        monkeypatch.undo(); monkeypatch.setenv("ARK_HOME", str(place / "here")); monkeypatch.setenv("ARK_CONFIG", str(place / "config"))
        assert main(["open"]) == 0 and pid() != first and "afresh" in capsys.readouterr().out and cli.ask(cli.config(cli.Paths()))
    finally: assert main(["down"]) == 0
    assert "Good night" in capsys.readouterr().out and not cli.sailing(lock)


def test_a_folder_full_of_somebody_elses_programs(place):
    """The girls write into folders the captain opens, and a program of theirs may well be called json.py."""
    ark = place / "ship"; (ark / ".venv/bin").mkdir(parents=True); shutil.copy(cli.PACKAGE.parent / "ark", ark); (ark / "stasisark").symlink_to(cli.PACKAGE); p = ark / ".venv/bin/python"; p.write_text(f'#!/bin/sh\nexec {sys.executable} "$@"\n'); p.chmod(0o755)
    hers = place / "songbook"; hers.mkdir(); (hers / "json.py").write_text("print('la la la')"); tools = place / "bin"; tools.mkdir(); [(tools / t).symlink_to(shutil.which(t)) for t in ("sh", "dirname", "readlink")]
    r = subprocess.run([str(ark / "ark"), "version"], cwd=hers, env={**os.environ, "PATH": str(tools)}, capture_output=True, text=True, timeout=30); assert r.stdout == f"{cli.__version__}\n", r.stderr


def test_words_too_many(place, capsys):
    with pytest.raises(SystemExit) as e: main(["down", "please", "now"])          # and nobody goes to bed over it
    assert e.value.code == 2 and "please now" in capsys.readouterr().err


def test_a_ship_that_is_not_there(place, capsys):
    assert main(["down"]) == 0 and "not running" in capsys.readouterr().out
    assert main(["help"]) == 0 and "ark restore" in capsys.readouterr().out
