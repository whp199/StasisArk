"""The one way out of a box: a small proxy that knows the public internet and nothing else.

Her computer has no network. Its only door is a socket that leads here, and this end decides. Names are
looked up on this side, the address is checked, and the connection goes to exactly the address that was
checked, so a name cannot lead somewhere else in between. The captain's machine, the captain's home and
everything private are not the public internet, whatever they are called.
"""

from __future__ import annotations

import asyncio
import functools
import ipaddress
import logging
import os
import re
import socket
import struct
import threading
import time
from pathlib import Path
from typing import AsyncIterator, Callable
from urllib.parse import urlsplit

from .boxd import pour, tie

log = logging.getLogger("ark.egress")

# Their computers read the web, they do not post. These places take words, files or messages from anybody who comes
# along, with no account: something could be carried off the ship there, or said in the captain's name. A name
# stands for everything under it as well; with = in front it is only that very host, because reading next door is fine.
# The Life Boat does not go out through here: the ship itself sends it (harbour.py, `send`).
TAKES_POSTS = frozenset("""
sys.4chan.org sys.4channel.org
pastebin.com paste.ee paste.rs paste.gg paste.sh paste2.org pastes.io pastie.org hastebin.com dpaste.com dpaste.org ix.io sprunge.us termbin.com clbin.com
0x0.st x0.at envs.sh ttm.sh bpa.st paste.debian.net paste.mozilla.org paste.centos.org rentry.co rentry.org controlc.com justpaste.it privatebin.net ghostbin.com
cl1p.net dontpad.com write.as telegra.ph graph.org txti.es jsonblob.com jsonbin.io cryptpad.fr pad.riseup.net
transfer.sh keep.sh file.io gofile.io =catbox.moe litterbox.catbox.moe uguu.se tmpfiles.org temp.sh bashupload.com bashupload.app wetransfer.com we.tl send.vis.ee
pixeldrain.com filebin.net oshi.at qu.ax pomf.lain.la fileditch.com filetransfer.io krakenfiles.com ufile.io workupload.com swisstransfer.com dropmefiles.com
=api.imgur.com =postimages.org =imgbb.com api.imgbb.com freeimage.host
mail.google.com outlook.live.com outlook.office.com outlook.office365.com mail.yahoo.com mail.aol.com mail.proton.me account.proton.me app.tuta.com
mail.tutanota.com app.fastmail.com mail.zoho.com guerrillamail.com mailinator.com temp-mail.org 10minutemail.com emkei.cz anonymousemail.me
webhook.site webhook.cool requestbin.com pipedream.net requestcatcher.com beeceptor.com postb.in hookbin.com hookdeck.com play.svix.com ntfy.sh typedwebhook.tools
ngrok.io ngrok.app ngrok.dev ngrok-free.app ngrok-free.dev trycloudflare.com loca.lt localhost.run lhr.life serveo.net
interact.sh oast.fun oast.pro oast.live oast.site oast.online oast.me oastify.com burpcollaborator.net dnslog.cn canarytokens.com
hooks.slack.com hooks.zapier.com maker.ifttt.com discord.com =discordapp.com api.telegram.org formspree.io formsubmit.co submit-form.com forms.gle
""".split())

READS = "From your computer one reads the web and does not post to it. What the world should have goes out with the Life Boat."
GALLERY = "gallery.ark"                 # three names lead to places aboard: finished things, which are there for everybody,
NURSERY = "nursery.ark"                 # what lies in the cradles, for everybody as well,
GIT = "git.ark"                         # and the captain's projects, for whom they are open to, with the Life Boat beside them
ABOARD = {GALLERY: "works", NURSERY: "nursery", GIT: "given"}          # which part of the ship answers there
PORTS = (80, 443)
AT_ONCE = 200                           # connections one girl may have open; a browser needs a few dozen
HEAD = 64 << 10                         # the longest request head
HOUSE_NAMES = ("localhost", "local", "lan", "home", "internal", "intranet", "corp", "private", "arpa", "onion", "test", "invalid", "example", "ark")
NAME = re.compile(r"[a-z0-9_](?:[a-z0-9_.-]{0,251}[a-z0-9_])?")
UNICAST = ipaddress.ip_network("2000::/3")
NAT64 = ipaddress.ip_network("64:ff9b::/96")
RELAY = ipaddress.ip_network("192.88.99.0/24")


class Refused(Exception):
    """The door stays shut. The message says why, in a sentence she can read."""


class NoAnswer(Exception):
    """Nobody is there."""


# ---- which addresses are the open internet ----
def own_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    """Every address this machine has, with its neighbourhood, asked from the kernel. A home network can have public
    IPv6 addresses, so 'not private' is not enough."""
    out = []
    with socket.socket(socket.AF_NETLINK, socket.SOCK_RAW, socket.NETLINK_ROUTE) as s:
        s.settimeout(1)
        s.send(struct.pack("=IHHII", 24, 22, 0x301, 1, 0) + struct.pack("=BBBBI", 0, 0, 0, 0, 0))    # RTM_GETADDR, dump
        while True:
            data = s.recv(1 << 17)
            while len(data) >= 16:
                size, kind = struct.unpack_from("=IH", data)
                if kind != 20: return out                                                            # anything but RTM_NEWADDR is the end
                prefix, at = data[17], 24
                while at + 4 <= size:
                    length, attribute = struct.unpack_from("=HH", data, at)
                    if attribute in (1, 2):                                                          # IFA_ADDRESS, IFA_LOCAL
                        a = ipaddress.ip_address(data[at + 4:at + length])
                        if not a.is_loopback: out.append(ipaddress.ip_network((a, min(prefix, 64) if a.version == 6 else prefix), strict=False))
                    at += max(4, (length + 3) & ~3)
                data = data[(size + 3) & ~3:]


def is_public(address: str, own: list = []) -> bool:
    """The open internet, and not this house."""
    a = ipaddress.ip_address(address)
    if a.version == 6:
        if a.ipv4_mapped: a = a.ipv4_mapped
        elif a in NAT64: a = ipaddress.ip_address(int(a) & 0xffffffff)
        elif a not in UNICAST: return False
    if a.is_multicast or a.is_reserved or not a.is_global or a.version == 4 and a in RELAY: return False
    return not any(a.version == n.version and a in n for n in own)


def _matches(host: str, names: frozenset[str]) -> bool:
    parts = host.split(".")
    return f"={host}" in names or any(".".join(parts[i:]) in names for i in range(len(parts)))


def refusal(host: str, allow: frozenset[str] = frozenset()) -> str:
    """Why this name is not for the ship, or nothing. `allow` may override TAKES_POSTS, never HOUSE_NAMES."""
    parts = host.split(".")
    if host == GALLERY: return f"The gallery hangs aboard, so its address is a plain one: http://{GALLERY}/ and the number of the work."
    if host == NURSERY: return f"The nursery is aboard, so its address is a plain one: http://{NURSERY}/ and the number of the cradle."
    if host == GIT: return f"The captain's projects and the Life Boat are aboard, so their address is a plain one: http://{GIT}/ and the name."
    if _matches(host, TAKES_POSTS) and not (allow and _matches(host, allow)):
        return f"{host} takes posts or files from anybody, and from your computer one only reads. That door is shut."
    if parts[-1] in HOUSE_NAMES or len(parts) == 1 and not parts[0].isdigit():
        return f"{host} is a name for something inside a house, not on the open internet."
    return ""


def hello_name(hello: bytes) -> str:
    """The site a TLS client asks for in its first message, or nothing if it does not say."""
    if hello[0] != 1 or 4 + int.from_bytes(hello[1:4]) > len(hello): raise ValueError("not a whole hello")
    at = 38                                                             # past the version and the random part
    at += 1 + hello[at]                                                 # session
    at += 2 + int.from_bytes(hello[at:at + 2])                          # ciphers
    at += 1 + hello[at]                                                 # compression
    end = at + 2 + int.from_bytes(hello[at:at + 2]); at += 2
    while at + 4 <= end:
        kind, size = int.from_bytes(hello[at:at + 2]), int.from_bytes(hello[at + 2:at + 4])
        if kind == 0: return hello[at + 9:at + 9 + int.from_bytes(hello[at + 7:at + 9])].decode("ascii").lower().rstrip(".")
        at += 4 + size
    return ""


class Aboard:
    """An application of the ship's own that the computers in the cabins reach by a name, and nobody else at all: there is no address it could be called at."""

    def __init__(self, make: Callable): self._make, self._runner, self._door = make, None, asyncio.Lock()

    async def line(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        async with self._door:
            if not self._runner:
                from aiohttp import web
                r = web.AppRunner(self._make(), access_log=None, shutdown_timeout=1); await r.setup(); self._runner = r
        here, there = socket.socketpair(); here.setblocking(False); there.setblocking(False)
        await asyncio.get_running_loop().connect_accepted_socket(self._runner.server, there)
        return await asyncio.open_connection(sock=here)

    async def close(self) -> None:
        r, self._runner = self._runner, None
        if r: await r.cleanup()


class Egress:
    def __init__(self, ark=None):
        self.ark = ark
        self.on_visit: Callable[[str, str], None] | None = getattr(ark, "on_visit", None)
        self._doors: dict[str, tuple[asyncio.Server, Path]] = {}
        self._live: dict[str, set[asyncio.Task]] = {}
        self._unplugged: set[str] = set()
        self._no: dict[str, tuple[float, str]] = {}
        self._known: dict[str, tuple[float, list[str]]] = {}            # names looked up a moment ago
        self._own: tuple[float, list] = (0, [])
        self._finders = asyncio.Semaphore(16)

    # ---- the captain's side ----
    async def door(self, who: str, folder: Path) -> None:
        """Put a socket in this folder that leads outside, for her alone: the door is how we know who is asking."""
        await self.shut(who)
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        s = socket.socket(socket.AF_UNIX)
        fd = os.open(folder, os.O_PATH | os.O_DIRECTORY)
        try:
            (folder / "web.sock").unlink(missing_ok=True)               # a ship that was killed leaves its door behind
            s.bind(f"/proc/self/fd/{fd}/web.sock")                      # a socket's own path may only have 107 letters
            (folder / "web.sock").chmod(0o600)
        except BaseException: s.close(); raise
        finally: os.close(fd)
        s.setblocking(False)
        self._doors[who] = await asyncio.start_unix_server(functools.partial(self._serve, who), sock=s, limit=HEAD), folder / "web.sock"

    async def shut(self, who: str) -> None:
        server, path = self._doors.pop(who, (None, None))
        if server: server.close(); path.unlink(missing_ok=True)
        self._cut(who)

    def online(self, who: str, yes: bool) -> None:
        """The captain's hand on the plug."""
        if yes: self._unplugged.discard(who)
        else: self._unplugged.add(who); self._cut(who)

    def why(self, who: str, after: float = 0) -> str:
        """The last thing that did not work, unless it was before that moment."""
        when, sentence = self._no.get(who, (0, ""))
        return sentence if when > after else ""

    def _cut(self, who: str) -> None:
        for t in list(self._live.get(who, ())): t.cancel()

    # ---- one connection ----
    async def _serve(self, who: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        live, task = self._live.setdefault(who, set()), asyncio.current_task()
        if len(live) >= AT_ONCE:                        # turned away before a word is read, so connections that stay silent cannot eat the ship's file handles
            self._no[who] = (time.time(), "Too many connections are open at once. Close some and try again."); writer.close(); return
        live.add(task)
        try:
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 20)
            method, target, fields = _request(head)
            try:
                if who in self._unplugged: raise Refused("The captain has unplugged this computer from the network for now.")
                if method == "CONNECT": await self._tunnel(who, target, reader, writer)
                else: await self._fetch(who, method, target, fields, reader, writer)
            except (Refused, NoAnswer) as e:
                self._no[who] = (time.time(), str(e)); log.debug("a call did not go out: %s", type(e).__name__)          # who called whom is hers: she is told, the log is not
                _tell(writer, "403 Forbidden" if isinstance(e, Refused) else "502 Bad Gateway", str(e))
            await asyncio.wait_for(writer.drain(), 5)
        except (OSError, EOFError, ValueError, asyncio.LimitOverrunError) as e: log.debug("a line broke: %s", type(e).__name__)
        finally:
            live.discard(task); writer.close()

    def _cfg(self) -> dict:
        c = getattr(self.ark, "config", None)
        v = c.get("egress") if c and hasattr(c, "get") else None
        return v if isinstance(v, dict) else {}

    def _allowed_hosts(self) -> frozenset[str]:
        raw = self._cfg().get("allow")
        if not isinstance(raw, list): return frozenset()
        return frozenset(s for x in raw if isinstance(x, str) and (s := x.strip().lower().rstrip(".")))

    def _allowed_ports(self) -> tuple[int, ...]:
        raw = self._cfg().get("ports")
        if not isinstance(raw, list): return PORTS
        extra = [int(p) for p in raw if isinstance(p, int) and not isinstance(p, bool) and 1 <= p <= 65535]
        return tuple(dict.fromkeys([*PORTS, *extra]))

    async def _tunnel(self, who: str, target: str, reader, writer) -> None:
        host, _, port = target.rpartition(":")
        ports = self._allowed_ports()
        secure = port.isdecimal() and int(port) == 443                  # 0443 is the same door
        if port.isdecimal() and int(port) in ports and (":" in host or re.fullmatch(r"\d+|0x[0-9a-f]*", _host(host).rpartition(".")[2])): raise Refused("Say the name of the site and not its number: behind a number the ship cannot tell whose door it is.")          # into a secure line it cannot look, and the name inside may be missing or somebody else's
        there_reader, there = await self._dial(host, port)
        try:
            writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
            name = ""
            if secure:
                start = await asyncio.wait_for(reader.readexactly(5), 60)
                hello = await asyncio.wait_for(reader.readexactly(min(int.from_bytes(start[3:]), 1 << 15)), 10) if start[0] == 22 else b""
                try: name = hello_name(hello)
                except (ValueError, IndexError): no = "Only ordinary https goes out through port 443."
                else: no = name and refusal(name, self._allowed_hosts())
                if no: self._no[who] = (time.time(), no); return        # too late for a polite answer, so the line just closes
                there.write(start + hello)
            else:
                head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 60)
                if not head.startswith(b"GET ") or not re.search(rb"\r\nupgrade:\s*websocket\s*\r\n", head, re.I): self._no[who] = (time.time(), READS); return
                there.write(head)
            self._visit(who, name or _host(host))
            await tie((reader, writer), (there_reader, there))
        finally: there.close()

    async def _fetch(self, who: str, method: str, target: str, fields: list[str], mine, writer) -> None:
        """Plain http: ask again in our own words, one question per connection."""
        u = urlsplit(target); aboard = ABOARD.get(_host(u.hostname or "")) if (u.port or 80) == 80 else None
        if method not in ("GET", "HEAD", "OPTIONS") and not (method == "POST" and aboard == "given"): raise Refused(READS)
        if u.scheme != "http" or not u.hostname: raise Refused("That is not a web address the ship understands.")
        if aboard and not (place := getattr(self.ark, aboard, None)): raise NoAnswer("The gallery is closed just now.")
        body = _body(mine, fields) if method == "POST" else None
        reader, there = await (place.line() if aboard else self._dial(u.hostname, str(u.port or 80)))
        carrying = None
        try:
            hop = {"x-visitor", "host", "connection", "proxy-connection", "proxy-authorization", "keep-alive", "upgrade", "te", "expect", "content-length", "transfer-encoding"}
            path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            lines = [f"{method} {path} HTTP/1.1", f"Host: {u.netloc.rpartition('@')[2]}", *(f for f in fields if f.partition(":")[0].strip().lower() not in hop), *([f"X-Visitor: {who}"] if aboard else []), *(["Transfer-Encoding: chunked"] if body else []), "Connection: close"]
            there.write("\r\n".join(lines).encode("latin-1") + b"\r\n\r\n")
            if body:
                if any(re.match(r"expect:\s*100-continue", f, re.I) for f in fields): writer.write(b"HTTP/1.1 100 Continue\r\n\r\n")
                carrying = asyncio.create_task(_carry(body, there))
            if not aboard: self._visit(who, _host(u.hostname))
            await pour(reader, writer, idle=600 if aboard else 90)
        finally:
            if carrying: carrying.cancel(); await asyncio.gather(carrying, return_exceptions=True)
            there.close()

    def _visit(self, who: str, host: str) -> None:
        if self.on_visit:
            try: self.on_visit(who, host)
            except Exception: log.exception("on_visit failed")

    # ---- finding the way ----
    async def _dial(self, host: str, port: str) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        ports = self._allowed_ports()
        if not port.isdecimal() or int(port) not in ports: raise Refused("Only the two web ports, 80 and 443, are open from the ship.")
        host = _host(host)
        if ":" not in host:
            if not NAME.fullmatch(host): raise Refused("That is not a web address the ship understands.")
            if no := refusal(host, self._allowed_hosts()): raise Refused(no)
        addresses = [a for a in await self._look_up(host) if is_public(a, self._neighbours())]
        if not addresses: raise Refused(f"{host} is not on the open internet. The ship stays away from the captain's own machines and network.")
        for a in addresses[:4]:
            try: reader, writer = await asyncio.wait_for(asyncio.open_connection(a, int(port)), 6)
            except (OSError, TimeoutError): continue
            writer.get_extra_info("socket").setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            return reader, writer
        raise NoAnswer(f"{host} does not answer.")

    async def _look_up(self, host: str) -> list[str]:
        """Addresses for a name, IPv4 first. On threads of our own, so that slow names never hold up the rest of the ship."""
        until, known = self._known.get(host, (0, []))
        if until > time.monotonic(): return known
        loop = asyncio.get_running_loop(); found = loop.create_future()

        def find() -> None:
            try: r = [a[4][0] for a in sorted(socket.getaddrinfo(host, None, type=socket.SOCK_STREAM), key=lambda a: a[0] != socket.AF_INET)]
            except (OSError, UnicodeError): r = []
            try: loop.call_soon_threadsafe(lambda: found.done() or found.set_result(r))
            except RuntimeError: pass                                   # the ship has closed in the meantime
        async with self._finders:
            threading.Thread(target=find, daemon=True, name="look-up").start()
            try: addresses = list(dict.fromkeys(await asyncio.wait_for(found, 12)))
            except TimeoutError: addresses = []
        if not addresses: raise NoAnswer(f"There is no site called {host}.")
        if len(self._known) > 500: self._known.clear()
        self._known[host] = (time.monotonic() + 60, addresses)
        return addresses

    def _neighbours(self) -> list:
        """This machine's own networks. They change when a cable or a VPN does, so ask again every few seconds."""
        if time.monotonic() - self._own[0] > 5:
            try: self._own = (time.monotonic(), own_networks())
            except (OSError, ValueError, struct.error) as e: raise Refused("The ship cannot tell its own network from the internet just now, so the door stays shut.") from e
        return self._own[1]


def _host(host: str) -> str: return host.strip("[]").rstrip(".").lower()


def _request(head: bytes) -> tuple[str, str, list[str]]:
    first, *fields = head[:-4].decode("latin-1").split("\r\n")
    method, target, _ = first.split(" ")
    return method, target, [f for f in fields if f.isprintable()]


async def _body(reader: asyncio.StreamReader, fields: list[str]) -> AsyncIterator[bytes]:
    """What she sends along, piece by piece. It ends where its head says it does, and whatever comes after that goes nowhere."""
    have = {k.strip().lower(): v.strip() for k, _, v in (f.partition(":") for f in fields)}
    async def exactly(n: int):
        while n > 0:
            if not (piece := await asyncio.wait_for(reader.read(min(n, 1 << 16)), 120)): raise EOFError
            n -= len(piece); yield piece
    if (coding := have.get("transfer-encoding", "").lower()) == "chunked":
        while size := int((await asyncio.wait_for(reader.readuntil(b"\r\n"), 120)).split(b";")[0], 16):
            async for piece in exactly(size): yield piece
            await reader.readexactly(2)
        while await reader.readuntil(b"\r\n") != b"\r\n": pass
    elif not coding:
        async for piece in exactly(int(have.get("content-length") or 0)): yield piece


async def _carry(body: AsyncIterator[bytes], there: asyncio.StreamWriter) -> None:
    try:
        async for piece in body: there.write(b"%x\r\n%b\r\n" % (len(piece), piece)); await there.drain()
        there.write(b"0\r\n\r\n"); await there.drain()
    except (OSError, EOFError, ValueError, asyncio.LimitOverrunError): there.close()          # half a body is no body


def _tell(writer: asyncio.StreamWriter, status: str, sentence: str) -> None:
    body = f"{sentence}\n".encode()
    writer.write(f"HTTP/1.1 {status}\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode() + body)
