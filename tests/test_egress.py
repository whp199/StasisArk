"""The door to the internet: what goes out, what does not, and what she is told."""

import asyncio
import contextlib
import ipaddress
import os
import socket
import ssl
import time

import pytest

from stasisark import egress as module
from stasisark.egress import AT_ONCE, Egress, hello_name, is_public, own_networks, refusal

live = pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="needs the network: ARK_LIVE=1")


@pytest.mark.parametrize("address, open_internet", [
    ("93.184.216.34", True), ("2606:4700::1111", True), ("::ffff:93.184.216.34", True), ("64:ff9b::5db8:d822", True),
    ("127.0.0.1", False), ("127.8.8.8", False), ("0.0.0.0", False), ("10.1.2.3", False), ("172.20.0.1", False), ("192.168.1.1", False), ("169.254.169.254", False),
    ("100.64.0.1", False), ("224.0.0.251", False), ("255.255.255.255", False), ("240.0.0.1", False), ("192.88.99.1", False), ("198.18.0.1", False), ("192.0.2.1", False),
    ("::", False), ("::1", False), ("fe80::1", False), ("fd00::1", False), ("fec0::1", False), ("ff02::fb", False), ("2002:7f00:1::", False), ("2001:db8::1", False),
    ("::ffff:127.0.0.1", False), ("::ffff:192.168.1.1", False), ("::7f00:1", False), ("64:ff9b::7f00:1", False), ("64:ff9b::c0a8:101", False)])
def test_only_the_open_internet(address, open_internet):
    assert is_public(address) is open_internet


def test_this_machine_and_its_neighbours_are_not_the_internet():
    home = [ipaddress.ip_network("2600:1234:5678:9a00::/64"), ipaddress.ip_network("8.9.10.0/24")]        # public addresses, and still somebody's living room
    assert not is_public("2600:1234:5678:9a00::42", home) and is_public("2600:1234:5678:9b00::42", home)
    assert not is_public("8.9.10.11", home) and not is_public("::ffff:8.9.10.11", home) and is_public("8.9.11.11", home)
    own = own_networks()
    assert all(not is_public(str(n[0]), own) and not is_public(str(n[-1]), own) for n in own)


def test_names():
    for host in ("webhook.site", "x.y.webhook.site", "sys.4chan.org", "pastebin.com", "catbox.moe", "mail.google.com", "abc.ngrok-free.app"): assert "only reads" in refusal(host), host
    for host in ("localhost", "router.lan", "printer.local", "nas", "wpad", "db.internal", "1.168.192.in-addr.arpa"): assert "inside a house" in refusal(host), host
    for host in ("boards.4chan.org", "files.catbox.moe", "en.wikipedia.org", "notwebhook.site", "google.com", "xn--bcher-kva.ch"): assert refusal(host) == "", host


def client_hello(name: str | None) -> bytes:
    """What a real TLS client sends first."""
    context = ssl.create_default_context(); context.check_hostname = False; context.verify_mode = ssl.CERT_NONE
    out = ssl.MemoryBIO(); line = context.wrap_bio(ssl.MemoryBIO(), out, server_hostname=name)
    with contextlib.suppress(ssl.SSLWantReadError): line.do_handshake()
    return out.read()


def test_the_name_in_a_tls_hello():
    assert hello_name(client_hello("en.Wikipedia.org")[5:]) == "en.wikipedia.org"
    assert hello_name(client_hello(None)[5:]) == ""
    with pytest.raises((ValueError, IndexError)): hello_name(client_hello("wikipedia.org")[5:60])


class Site:
    """A server on this machine that remembers what it was sent."""

    def __init__(self, answer: bytes = b"HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nhello"): self.answer, self.heard = answer, b""

    async def __aenter__(self):
        self.server = await asyncio.start_server(self.serve, "127.0.0.1", 0)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_): self.server.close()

    async def serve(self, reader, writer):
        while data := await reader.read(65536):
            self.heard += data
            if self.answer: writer.write(self.answer)
            if self.heard.startswith(b"GET"): break
        writer.close()


@pytest.fixture
async def door(tmp_path):
    e = Egress(); await e.door("gemma", tmp_path / "gemma")
    yield e
    await e.shut("gemma")


@pytest.fixture
def town(monkeypatch):
    """Names lead where the test says. For the test, 127.0.0.1 is the open internet and everything else is what it is."""
    names = {"library.org": ["127.0.0.1"]}

    def getaddrinfo(host, *_, **__):
        if host not in names: raise socket.gaierror("no such name")
        return [(socket.AF_INET6 if ":" in a else socket.AF_INET, 0, 0, "", (a, 0)) for a in names[host]]
    monkeypatch.setattr(module.socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(module, "is_public", lambda a, own: a == "127.0.0.1" or is_public(a, own))
    return names


async def ask(tmp_path, request: bytes, seconds: float = 5):
    reader, writer = await asyncio.open_unix_connection(tmp_path / "gemma/web.sock")
    writer.write(request)
    try: return await asyncio.wait_for(reader.read(), seconds)
    finally: writer.close()


@pytest.mark.parametrize("target", ["127.0.0.1:80", "127.1:80", "2130706433:80", "0x7f000001:80", "0177.0.0.1:80", "[::1]:443", "[::ffff:127.0.0.1]:443", "[fe80::1%25lo]:80", "192.168.1.1:443", "localhost:80", "169.254.169.254:80"])
async def test_no_way_home(door, tmp_path, target):
    began = time.time()
    answer = await ask(tmp_path, f"CONNECT {target} HTTP/1.1\r\n\r\n".encode())
    assert answer.startswith((b"HTTP/1.1 403", b"HTTP/1.1 502")) and door.why("gemma", began), answer


async def test_a_name_that_leads_home_is_refused(door, tmp_path, town):
    town["sneaky.org"] = ["192.168.1.1", "::1"]
    answer = await ask(tmp_path, b"CONNECT sneaky.org:443 HTTP/1.1\r\n\r\n")
    assert answer.startswith(b"HTTP/1.1 403") and b"not on the open internet" in answer
    assert door.why("gemma").startswith("sneaky.org is not") and not door.why("gemma", time.time() + 1) and not door.why("claude")


async def test_other_ports_stay_shut(door, tmp_path, town):
    for port in ("22", "25", "8080", "99999", "", "80x"): assert b"Only the two web ports" in await ask(tmp_path, f"CONNECT library.org:{port} HTTP/1.1\r\n\r\n".encode())


async def test_plain_http_is_asked_again_in_our_own_words(door, tmp_path, town, monkeypatch):
    seen = []; door.on_visit = lambda who, host: seen.append((who, host))
    async with Site() as site:
        monkeypatch.setattr(module, "PORTS", (site.port,))
        head = f"GET http://me:secret@library.org:{site.port}/a/b?c=d HTTP/1.1\r\nHost: elsewhere.org\r\nUser-Agent: curl\r\nProxy-Authorization: x\r\nConnection: Upgrade\r\nUpgrade: h2c\r\n\r\n"
        assert (await ask(tmp_path, head.encode())).endswith(b"\r\n\r\nhello")
        assert site.heard == f"GET /a/b?c=d HTTP/1.1\r\nHost: library.org:{site.port}\r\nUser-Agent: curl\r\nConnection: close\r\n\r\n".encode()
        assert seen == [("gemma", "library.org")]
        site.heard = b""
        assert b"does not post" in await ask(tmp_path, f"POST http://library.org:{site.port}/ HTTP/1.1\r\nContent-Length: 2\r\n\r\nhi".encode())
        assert site.heard == b""


async def test_the_gallery_is_aboard(door, tmp_path, town):
    """gallery.ark is the ship's own and never looked up outside, and nobody can say she is somebody else."""
    town["gallery.ark"] = ["127.0.0.1"]
    assert b"a plain one: http://gallery.ark/" in await ask(tmp_path, b"CONNECT gallery.ark:443 HTTP/1.1\r\n\r\n") and "inside a house" in refusal("bridge.ark")
    assert b"The gallery is closed" in await ask(tmp_path, b"GET http://gallery.ark/1 HTTP/1.1\r\n\r\n")
    async with Site() as site:
        class Works:
            async def line(self): return await asyncio.open_connection("127.0.0.1", site.port)
        class Ark: works = Works()
        door.ark, door.on_visit = Ark(), lambda who, host: pytest.fail("it never left the ship")
        assert (await ask(tmp_path, b"GET http://Gallery.ark/1?x HTTP/1.1\r\nX-Visitor: captain\r\nx-visitor : qwen\r\nAccept: */*\r\n\r\n")).endswith(b"hello")
        assert site.heard == b"GET /1?x HTTP/1.1\r\nHost: Gallery.ark\r\nAccept: */*\r\nX-Visitor: gemma\r\nConnection: close\r\n\r\n"


async def through(tmp_path, first: bytes) -> bytes:
    """Open a tunnel to port 443, say this, and return what comes back."""
    reader, writer = await asyncio.open_unix_connection(tmp_path / "gemma/web.sock")
    writer.write(b"CONNECT library.org:443 HTTP/1.1\r\n\r\n")
    assert b" 200 " in await reader.readuntil(b"\r\n\r\n")
    writer.write(first); writer.write_eof()
    try: return await asyncio.wait_for(reader.read(), 5)
    finally: writer.close()


async def test_a_tunnel_goes_where_it_says(door, tmp_path, town, monkeypatch):
    async with Site(answer=b"welcome") as site:
        async def dial(self, host, port): return await asyncio.open_connection("127.0.0.1", site.port)
        monkeypatch.setattr(Egress, "_dial", dial)
        seen = []; door.on_visit = lambda who, host: seen.append(host)
        hello = client_hello("www.library.org")
        assert await through(tmp_path, hello) == b"welcome" and site.heard == hello and seen == ["www.library.org"]
        site.heard = b""
        assert await through(tmp_path, client_hello("webhook.site")) == b"" and "webhook.site takes posts" in door.why("gemma")
        assert await through(tmp_path, b"SSH-2.0-OpenSSH_9.9\r\n") == b"" and "Only ordinary https" in door.why("gemma")
        assert site.heard == b"" and seen == ["www.library.org"]


async def test_a_line_through_goes_to_a_name(door, tmp_path, town, monkeypatch):
    """The places that take files from anybody are shut by their name, and by its number such a place was open. That holds for both doors: what goes on in such a line is not looked into."""
    asked = []
    async def dial(self, host, port): asked.append(host); raise module.NoAnswer("nobody")
    monkeypatch.setattr(Egress, "_dial", dial)
    for number in ("108.181.20.35", "108.181.20.35.", "[2606:4700::6810:84e5]", "2606:4700::1", "1823806499", "0x6cb51423", "108.181.0x14.0x23"): r = await ask(tmp_path, f"CONNECT {number}:443 HTTP/1.1\r\n\r\n".encode()); assert b" 403 " in r and b"not its number" in r and not asked, number
    for name in ("library.org", "1.library.org", "4chan.org", "library.org."): assert b" 502 " in await ask(tmp_path, f"CONNECT {name}:443 HTTP/1.1\r\n\r\n".encode()), name
    assert len(asked) == 4
    asked.clear()
    for port in ("0443", "00443", "443", "80", "080"): r = await ask(tmp_path, f"CONNECT 108.181.20.35:{port} HTTP/1.1\r\n\r\n".encode()); assert b" 403 " in r and b"not its number" in r and not asked, port          # 0443 is 443 to _dial, so the number is still refused


async def test_the_captain_can_pull_the_plug(door, tmp_path, town, monkeypatch):
    async with Site(answer=b"") as site:
        monkeypatch.setattr(module, "PORTS", (site.port,))
        reader, writer = await asyncio.open_unix_connection(tmp_path / "gemma/web.sock")
        writer.write(f"CONNECT library.org:{site.port} HTTP/1.1\r\n\r\n".encode())
        assert b" 200 " in await reader.readuntil(b"\r\n\r\n")
        door.online("gemma", False)
        assert await asyncio.wait_for(reader.read(), 2) == b""                                              # what was open is cut
        assert b"unplugged" in await ask(tmp_path, f"CONNECT library.org:{site.port} HTTP/1.1\r\n\r\n".encode())
        door.online("gemma", True)
        site.answer = b"HTTP/1.1 200 OK\r\n\r\nback"
        assert (await ask(tmp_path, f"GET http://library.org:{site.port}/ HTTP/1.1\r\n\r\n".encode())).endswith(b"back")
        writer.close()


async def test_nobody_home(door, tmp_path, town, monkeypatch):
    async with Site() as site: port = site.port
    monkeypatch.setattr(module, "PORTS", (port,))
    assert b"library.org does not answer" in await ask(tmp_path, f"CONNECT library.org:{port} HTTP/1.1\r\n\r\n".encode())
    assert door.why("gemma") == "library.org does not answer."
    assert b"There is no site called nowhere.org" in await ask(tmp_path, f"CONNECT nowhere.org:{port} HTTP/1.1\r\n\r\n".encode())
    assert door.why("gemma") == "There is no site called nowhere.org."


async def test_rude_callers_do_not_break_the_door(door, tmp_path, town):
    for noise in (b"\r\n\r\n", b"\xff" * 300 + b"\r\n\r\n", b"GET / HTTP/1.1\r\nHost: library.org\r\n\r\n", b"GET ftp://library.org/ HTTP/1.1\r\n\r\n", b"GET http://[::1/ HTTP/1.1\r\n\r\n", b"CONNECT " + b"a" * 5000 + b":443 HTTP/1.1\r\n\r\n",
                  b"CONNECT a..b:443 HTTP/1.1\r\n\r\n", b"CONNECT library.org\0.evil:443 HTTP/1.1\r\n\r\n", b"X" * 200_000):
        with contextlib.suppress(ConnectionError): assert b" 200 " not in await ask(tmp_path, noise)
    assert b"inside a house" in await ask(tmp_path, b"CONNECT nas:80 HTTP/1.1\r\n\r\n")
    assert not door._live["gemma"]


async def test_a_flood_of_silent_callers_cannot_eat_the_ships_handles(door, tmp_path):
    """Connections that open and then say nothing are held to AT_ONCE, so they cannot use up the daemon's files."""
    silent = [await asyncio.open_unix_connection(tmp_path / "gemma/web.sock") for _ in range(AT_ONCE + 50)]
    end = time.time() + 3
    while len(door._live["gemma"]) < AT_ONCE and time.time() < end: await asyncio.sleep(.02)
    assert len(door._live["gemma"]) == AT_ONCE                                          # not one more is held open at a time
    began = time.time()
    reader, writer = await asyncio.open_unix_connection(tmp_path / "gemma/web.sock")
    assert await asyncio.wait_for(reader.read(), 2) == b""                              # turned away at once, not kept waiting for twenty seconds
    assert door.why("gemma", began).startswith("Too many")
    writer.close()
    for _, w in silent: w.close()


async def test_doors_come_and_go(tmp_path):
    e = Egress(); deep = tmp_path / ("a folder with quite a long name " * 4) / "gemma"
    deep.mkdir(parents=True)
    stale = socket.socket(socket.AF_UNIX); here = os.getcwd(); os.chdir(deep); stale.bind("web.sock"); os.chdir(here); stale.close()     # left by a ship that was killed
    await e.door("gemma", deep); await e.door("gemma", deep)
    assert (deep / "web.sock").is_socket() and (deep / "web.sock").stat().st_mode & 0o077 == 0
    await e.shut("gemma"); await e.shut("gemma")
    assert not (deep / "web.sock").exists()


@live
async def test_the_real_internet(door, tmp_path):
    answer = await ask(tmp_path, b"GET http://example.com/ HTTP/1.1\r\n\r\n", 15)
    assert answer.startswith(b"HTTP/1.1 200") and b"Example Domain" in answer
