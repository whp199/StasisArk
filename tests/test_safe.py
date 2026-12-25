"""Her home is hers, and it may hold traps. The ship must be able to read and write there without falling into one."""

from __future__ import annotations

import os
import time

import pytest

from stasisark.safe import open_beneath, read_beneath, tree, write_beneath


@pytest.fixture
def home(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "private/token").write_text("the captain's secret")
    h = tmp_path / "home"
    (h / "notes").mkdir(parents=True)
    (h / "notes/lemon.md").write_text("four lemons")
    return h


def test_reads_what_is_hers(home):
    assert read_beneath(home, "notes/lemon.md") == b"four lemons"
    assert read_beneath(home, "./notes//lemon.md", limit=4) == b"four"
    with pytest.raises(FileNotFoundError): read_beneath(home, "notes/none")
    with pytest.raises(IsADirectoryError): read_beneath(home, "notes")


@pytest.mark.parametrize("path", ["../private/token", "/etc/passwd", "notes/../../private/token", "cute.png", "door/token", "pipe", "socket", "loop", "a\0b"])
def test_is_not_led_outside(home, path):
    (home / "cute.png").symlink_to(home.parent / "private/token")
    (home / "door").symlink_to(home.parent / "private")
    (home / "loop").symlink_to("loop")
    os.mkfifo(home / "pipe"); os.mknod(home / "socket", 0o140600)
    began = time.monotonic()
    with pytest.raises((OSError, ValueError)): read_beneath(home, path)
    assert time.monotonic() - began < .5, "a pipe must not hold the ship up"


def test_an_endless_file_is_read_only_so_far(home):
    with open(home / "endless", "wb") as f: f.truncate(1 << 40)
    assert len(read_beneath(home, "endless", limit=3 << 20)) == 3 << 20


def test_writing_never_follows_a_link(home):
    token = home.parent / "private/token"
    (home / "me.md").symlink_to(token); (home / "door").symlink_to(token.parent)
    write_beneath(home, "me.md", b"I am Gemma")
    assert token.read_text() == "the captain's secret" and not (home / "me.md").is_symlink() and (home / "me.md").read_bytes() == b"I am Gemma"
    with pytest.raises(OSError): write_beneath(home, "door/token", b"x")
    with pytest.raises(OSError): os.close(open_beneath(home, "door/new", os.O_WRONLY | os.O_CREAT))
    assert sorted(p.name for p in token.parent.iterdir()) == ["token"]


def test_writing_makes_folders_and_leaves_no_drafts(home):
    write_beneath(home, "diary/2026/12-23.md", "quiet day, 雪".encode())
    assert read_beneath(home, "diary/2026/12-23.md").decode() == "quiet day, 雪"
    with pytest.raises(OSError): write_beneath(home, "diary/2026", b"over a folder")
    assert [p.name for p in (home / "diary").rglob("*")] == ["2026", "12-23.md"]


def test_the_tree_names_links_and_skips_traps(home):
    (home / "door").symlink_to("/"); os.mkfifo(home / "pipe"); open(os.fsencode(home) + b"/\xff", "w").close()
    assert [(e.path, e.kind, e.size) for e in tree(home)] == [("door", "link", 1), ("notes", "dir", 0), ("notes/lemon.md", "file", 11)]
    assert [e.path for e in tree(home, "notes")] == ["notes/lemon.md"]
    with pytest.raises(OSError): tree(home, "door")
    with pytest.raises(OSError): tree(home, "nowhere")


def test_a_huge_folder_costs_only_the_limit(home):
    (home / "many").mkdir(); (home / "zebra").mkdir()
    for i in range(300): (home / f"many/{i}").touch()
    seen = tree(home, limit=50)
    assert len(seen) == 50 and {"many", "notes", "zebra"} <= {e.path for e in seen}, "the nearest things come first"
