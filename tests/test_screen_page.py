"""Her computer on the captain's page, and the circles on the wall: the page's own code, run by node (screen.mjs)."""

import pytest

from test_gallery_page import NODE, node

PAGE = "screen.mjs"
NAMES = node("--list", PAGE).stdout.splitlines() if NODE else ["(needs node)"]


@pytest.mark.skipif(not NODE, reason="needs node")
@pytest.mark.parametrize("name", NAMES)
def test_the_page(name): r = node(name, PAGE); assert r.returncode == 0, r.stderr[-1500:]


def test_there_are_tests_for_the_page(): assert not NODE or len(NAMES) > 4, f"{PAGE} did not even start: {node('--list', PAGE).stderr[-600:]}"
