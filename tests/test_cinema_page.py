"""The captain's page for the cinema, and what a pasted link does there: its own code, run by node (cinema.mjs)."""

import pytest

from test_harbour_page import NODE, node

NAMES = node("--list", "cinema.mjs").stdout.splitlines() if NODE else ["(needs node)"]


@pytest.mark.skipif(not NODE, reason="needs node")
@pytest.mark.parametrize("name", NAMES)
def test_the_page(name): r = node(name, "cinema.mjs"); assert r.returncode == 0, r.stderr[-1500:]


def test_there_are_tests_for_the_page(): assert not NODE or len(NAMES) > 5, f"cinema.mjs did not even start: {node('--list', 'cinema.mjs').stderr[-600:]}"
