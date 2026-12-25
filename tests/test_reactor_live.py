"""The real servers and the real card: ARK_LIVE=1, and only when nobody else needs it. Everything is put back afterwards."""

import asyncio
import os
import socket
import struct
import time
import zlib
from types import SimpleNamespace

import aiohttp
import pytest

from stasisark.config import Endpoint
from stasisark.endpoints import EndpointError, Endpoints
from stasisark.harness import Delta, Done, Image, Text, ToolEnd, make
from stasisark.reactor import Reactor, look_at_card
from stasisark.tools import Result

pytestmark = pytest.mark.skipif(os.environ.get("ARK_LIVE") != "1", reason="needs the card: ARK_LIVE=1")
START = "~/bin/ai/Basalt/start-basalt.sh --lazy --vram-reserve-mib 1500 --totals-file none --port"


def painting() -> Image:
    """The upper half yellow, the lower half blue."""
    rows = b"".join(b"\0" + (b"\xff\xd2\x1e" if y < 128 else b"\x1e\x46\xd2") * 256 for y in range(256))
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return Image(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


@pytest.fixture
async def ship(ark):
    before = await look_at_card()
    if before.load > 60 or before.free < 26_000: pytest.skip(f"somebody is using the card: {before}")
    ark.tools.tools.append(SimpleNamespace(name="look_at_painting", about="Look at the painting over the sofa.", schema={"type": "object", "properties": {}}, params={}, required=[]))
    usual = ark.tools.call
    async def call(seat, name, args): return Result("It has no title.", [painting()]) if name == "look_at_painting" else await usual(seat, name, args)
    ark.tools.call = call
    async with aiohttp.ClientSession() as ark.http:
        ark.endpoints, ark.reactor = Endpoints(ark), Reactor(ark)
        ark.reactor.open()
        yield ark
        await ark.reactor.close()
    await asyncio.sleep(1); after = await look_at_card()
    assert after.free > before.free - 1000, (before, after)


async def visit(ark, who: str) -> None:
    """One question that needs a look around, one that needs what she heard, and one that needs her eyes."""
    s = ark.seats[who]; mind = make(ark, s, s.file.mind); t = time.time()
    await mind.open(f"You are {s.name}, one of the sisters aboard a small ship. When somebody talks to you, answer in one or two short sentences. Use your tools to find things out.")
    try:
        for ask, want in (("[17:30 · the lounge]\nCaptain: \"Look around, please. How many lemons does the lemon tree have?\"", ("four", "4")), ("Captain: \"And who is on the sofa?\"", ("gemma",)),
                          ("Captain: \"Look at the painting over the sofa. Which colour is at the top, and which at the bottom?\"", ("yellow", "gold"))):
            steps = [step async for step in mind.turn(ask, effort="low")]
            said = " ".join(x.text for x in steps if isinstance(x, Text) and x.final)
            print(f"{time.time() - t:5.1f} s {who}: {said!r}, {mind.usage}, free {ark.reactor.card.free}")
            if steps[-1].reason == "error" and "no engine" in steps[-1].error: pytest.skip(steps[-1].error)
            assert steps[-1] == Done() and any(w in said.lower() for w in want) and all(x.ok for x in steps if isinstance(x, ToolEnd))
            assert "".join(x.text for x in steps if isinstance(x, Delta) and x.kind == "text").strip()
        assert "blue" in said.lower(); print(f"        what the servers did not like: {ark.endpoints._habits}")
        assert ("look_around" in [c[1] for c in ark.tools.calls if c[0] == who]) or who == "gemma"
    finally: await mind.close()


async def test_basalt_from_start_to_stop(ship):
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    ship.config.endpoints["basalt"] = Endpoint("basalt", "basalt", f"http://127.0.0.1:{port}/v1", gpu=True, start=f"{START} {port}")
    for who in ("gemma", "glimmer", "qwen"): await visit(ship, who)          # one start, and two changes of minds
    server = ship.reactor.servers["basalt"].process
    async with ship.reactor._lock: await ship.reactor._unload()
    await asyncio.sleep(1); print("put away, server still up:", await look_at_card())
    assert (await look_at_card()).free > 25_000 and server.returncode is None
    await ship.reactor.give_back()
    assert server.returncode is not None
    with pytest.raises(EndpointError): await ship.endpoints.models("basalt")


async def test_lm_studio_if_it_runs(ship):
    if not (h := await ship.endpoints.check("lmstudio")).ok: pytest.skip(h.why)
    await visit(ship, "gemma")
    await ship.reactor.give_back()
    assert not any(m.loaded for m in await ship.endpoints.models("lmstudio"))
