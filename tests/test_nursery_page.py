"""The nursery on the captain's page: its own code, run by node (nursery.mjs)."""

import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")


def node(name: str, page: str = "nursery.mjs"): return subprocess.run([NODE, str(Path(__file__).with_name(page)), name], capture_output=True, text=True, timeout=60)
NAMES = node("--list").stdout.splitlines() if NODE else ["(needs node)"]


@pytest.mark.skipif(not NODE, reason="needs node")
@pytest.mark.parametrize("name", NAMES)
def test_the_page(name): r = node(name); assert r.returncode == 0, r.stderr[-1500:]


def test_there_are_tests_for_the_page(): assert not NODE or len(NAMES) > 5, f"nursery.mjs did not even start: {node('--list').stderr[-600:]}"
