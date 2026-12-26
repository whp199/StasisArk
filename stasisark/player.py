#!/usr/bin/python3 -I
"""Shows a program to the captain, from inside the box it runs in. `box.py` puts it there and `play.py` holds the other end.

The program gets a terminal, and what stands in that goes to the ship: the lines that have changed, a few times
a second. If it opens a window, pictures of the window go there too. Keys and the mouse come back the same way.
Nothing in here is trusted by the ship, for the program runs as the same user and could pretend to be this file.
"""

from __future__ import annotations

import codecs
import collections
import fcntl
import json
import os
import pty
import re
import select
import signal
import socket
import struct
import subprocess
import termios
import time


def _lent(name: str):
    """The other two tools lie next to this one, without an ending that Python knows."""
    from importlib.machinery import SourceFileLoader
    from importlib.util import module_from_spec, spec_from_loader
    spec = spec_from_loader(name, SourceFileLoader(name, f"/run/bin/{name}")); m = module_from_spec(spec); spec.loader.exec_module(m)
    return m


if __name__ == "__main__": press, terminal = _lent("press"), _lent("terminal")
else: from . import press, terminal

INK, GROUND, KEPT = "#e9e6dc", "#1d1b26", 1000                              # KEPT: lines that have gone out at the top
BOLD, SLANTED, UNDER, WIDE, FAINT = 1, 2, 4, 8, 16
SIXTEEN = ("#4a4759", "#e8706a", "#7fc97f", "#e8bf5a", "#7aa7f0", "#c78be0", "#62c4c3", "#d6d2c4", "#8b879c", "#ff9a92", "#a5e6a0", "#ffdf8a", "#a6c6ff", "#e3b1f5", "#93e4e2", "#ffffff")


def shade(n: int) -> str:
    """One of the 256 colours."""
    if n < 16: return SIXTEEN[max(0, n)]
    if n > 231: return "#" + f"{8 + 10 * (min(n, 255) - 232):02x}" * 3
    return "#" + "".join(f"{0 if not c else 55 + 40 * c:02x}" for c in ((n - 16) // 36, (n - 16) // 6 % 6, (n - 16) % 6))


class Paper(terminal.Screen):
    """The girls' terminal, in colour, and with a memory for what has gone out at the top."""
    def reset(self) -> None: self.gone = getattr(self, "gone", collections.deque(maxlen=KEPT)); super().reset()

    @property
    def under(self) -> tuple[str, str, int]:
        ink, ground, how = self.colour or ("", "", 0)
        return (ground or GROUND, ink or INK, how) if self.turned else (ink, ground, how)

    def roll(self, n: int, top: int | None = None) -> None:
        if n > 0 and top is None and not self.top and self.other is None: self.gone.extend(map(runs, self.rows[:n]))
        super().roll(n, top)

    def paint(self, given: str) -> None:
        ink, ground, how = self.colour or ("", "", 0); codes = iter(given.split(";"))
        for whole in codes:
            c, *more = whole.split(":"); n = int(c[:4]) if c.isdigit() else 0
            if n in (38, 48, 58):
                more = [m for m in more if m] or (lambda kind: [kind, *(next(codes, "") for _ in range({"5": 1, "2": 3}.get(kind, 0)))])(next(codes, ""))
                kind, *of = [min(255, int(m[:4])) if m.isdigit() else 0 for m in more] or [0]
                colour = shade(of[0]) if kind == 5 and of else "#" + "".join(f"{v:02x}" for v in of[-3:]) if kind == 2 and len(of) > 2 else ""
                if n == 38: ink = colour
                elif n == 48: ground = colour
            elif n == 0: ink, ground, how, self.turned = "", "", 0, False
            elif n in (1, 2, 3, 4): how |= {1: BOLD, 2: FAINT, 3: SLANTED, 4: UNDER}[n] if more != ["0"] else 0
            elif n in (22, 23, 24): how &= ~{22: BOLD | FAINT, 23: SLANTED, 24: UNDER}[n]
            elif n in (7, 27): self.turned = n == 7
            elif n == 39: ink = ""
            elif n == 49: ground = ""
            elif 30 <= n <= 37 or 90 <= n <= 97: ink = SIXTEEN[n - 30 if n < 90 else n - 82]
            elif 40 <= n <= 47 or 100 <= n <= 107: ground = SIXTEEN[n - 40 if n < 100 else n - 92]
        self.colour = (ink, ground, how) if ink or ground or how else ""


def runs(row: list) -> list[list]:
    """A line as pieces of one look each: the letters, their colour, what lies under them, and how they are written. A wide letter is a piece of its own, because no font can be trusted to make it two places wide."""
    out: list[list] = []
    for c, look in row:
        if not c: continue
        ink, ground, how = look or ("", "", 0); wide = terminal.two(c[0])
        if out and not wide and out[-1][1:] == [ink, ground, how]: out[-1][0] += c
        else: out.append([c, ink, ground, how | WIDE * wide])
    while out and not out[-1][0].strip(" ") and not out[-1][2]: out.pop()
    if out and not out[-1][2] and not out[-1][3] & UNDER: out[-1][0] = out[-1][0].rstrip(" ")
    return out


class Window:
    """What the program has opened on the screen of this computer, and the captain's hands in it."""
    def __init__(self):
        self.d = self.eye = None; self.at, self.seen, self.last, self.held, self.own = None, b"", b"", {}, False
        if not os.environ.get("ARK_XSERVER"): return
        try: self.d = press.Display(":1"); self.d.board(); self.d.real = True
        except (press.Sorry, OSError, struct.error): self.d = None

    def look(self) -> bool:
        """Is there a window, and is it still where it was? True if something about that has changed."""
        if not self.d: return False
        try: there = self.d.windows()
        except (press.Sorry, OSError, struct.error): self.d, there = None, []
        at, self.own = None, any(not self.d.told(w, 67).startswith((b"google-chrome", b"chromium")) for w, *_ in there)
        if there:
            x, y = max(0, min(w[1] for w in there)), max(0, min(w[2] for w in there)); at = x, y, min(1280, max(w[1] + w[3] for w in there)) - x, min(800, max(w[2] + w[4] for w in there)) - y
            if at[2] < 16 or at[3] < 16: at = None
        if at == self.at and (not at or self.eye.poll() is None): return False
        first, self.at = not self.at, at; self.shut()
        if at:
            self.eye = subprocess.Popen(["ffmpeg", "-v", "error", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "15", "-video_size", f"{at[2]}x{at[3]}", "-i", f":1+{at[0]},{at[1]}", "-q:v", "4", "-f", "mjpeg", "pipe:1"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            os.set_blocking(self.eye.stdout.fileno(), False)
            if first: self.do(self.d.front)
        return True

    def shut(self) -> None:
        if self.eye: self.eye.kill(); self.eye.wait(); self.eye.stdout.close()
        self.eye, self.seen, self.last = None, b"", b""

    def picture(self) -> bytes | None:
        """The newest whole picture, if it shows something else than the one before."""
        try: piece = os.read(self.eye.stdout.fileno(), 1 << 20)
        except BlockingIOError: return None
        self.seen += piece
        if not piece: time.sleep(.05)
        whole, end, rest = self.seen.rpartition(b"\xff\xd9")
        if not end: return None
        self.seen = rest; new = whole[whole.rfind(b"\xff\xd8\xff"):] + end
        if new == self.last or len(new) > 1_000_000: return None
        self.last = new
        return new

    def do(self, what, *of) -> None:
        try: what(*of)
        except (press.Sorry, OSError, struct.error): pass

    def hand(self, kind: str, *of) -> None:
        if self.d and self.at: self.do(getattr(self, f"_{kind}"), *of)

    def _down(self, name: str) -> None:
        code, up = self.d.key(press.sym(name)); shift = self.d.key(press.KEYS["shift"])[0]
        if code in self.held: return
        alone = up and shift not in self.held                                # a capital letter without the shift key: a keyboard with its lock on
        if alone: self.d.fake(press.DOWN, shift)
        self.held[code] = alone; self.d.fake(press.DOWN, code); self.d.done()

    def _up(self, name: str) -> None: self._let(self.d.key(press.sym(name))[0])

    def _let(self, code: int) -> None:
        if code not in self.held: return
        self.d.fake(press.UP, code)
        if self.held.pop(code): self.d.fake(press.UP, self.d.key(press.KEYS["shift"])[0])
        self.d.done()

    def _loose(self) -> None:
        """The captain looks elsewhere. No key stays down behind their back."""
        for code in list(self.held): self._let(code)

    def _to(self, x: float, y: float) -> None: self.d.to(self.at[0] + round(min(1, max(0, float(x))) * (self.at[2] - 1)), self.at[1] + round(min(1, max(0, float(y))) * (self.at[3] - 1)))
    def _click(self, x: float, y: float, button: int, down: bool) -> None:
        self._to(x, y)
        if down: self.d.lift()
        self.d.fake(press.HAND_DOWN if down else press.HAND_UP, button if button in (1, 2, 3) else 1); self.d.done()
    def _wheel(self, n: int) -> None:
        for _ in range(min(10, abs(int(n)))): self.d.fake(press.HAND_DOWN, 5 if n > 0 else 4); self.d.fake(press.HAND_UP, 5 if n > 0 else 4)


def doors() -> set[int]:
    """Where a program in this computer waits for visitors: many a game in Node is a small web server."""
    out = set()
    for f in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(f) as lines: out |= {int(l.split()[1].rpartition(":")[2], 16) for l in list(lines)[1:] if l.split()[3] == "0A"}
        except (OSError, ValueError, IndexError): pass
    return out - {3128}


def answers(port: int) -> bool:
    """Is it a page that waits there? Other programs open doors as well, for themselves."""
    try:
        with socket.create_connection(("127.0.0.1", port), 1) as s: s.settimeout(1); s.sendall(b"GET / HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nAccept: text/html\r\nConnection: close\r\n\r\n" % port); return s.recv(5) == b"HTTP/"
    except OSError: return False


def visit(browser: str, port: int) -> subprocess.Popen:
    """A browser with nothing around the page. Its own walls need what `shell_filter` forbids, and in here it can reach nothing but this one program."""
    return subprocess.Popen([browser, "--no-sandbox", "--user-data-dir=/tmp/browser", "--no-first-run", "--no-default-browser-check", "--kiosk", "--window-position=0,0", "--window-size=1280,800", "--password-store=basic", "--test-type", "--disable-gpu-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
        "--disable-background-networking", "--disable-component-update", "--disable-sync", "--disable-extensions", "--noerrdialogs", "--disable-dev-shm-usage", "--disable-features=Translate,MediaRouter,OptimizationHints", "--proxy-server=direct://", f"http://127.0.0.1:{port}/"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _all(line: socket.socket, n: int) -> bytes:
    out = b""
    while len(out) < n:
        if not (piece := line.recv(n - len(out))): raise EOFError
        out += piece
    return out


def hear(line: socket.socket) -> dict: head = _all(line, 5); return json.loads(_all(line, int.from_bytes(head[1:], "big")))


def tell(line: socket.socket, kind: bytes, data) -> None:
    if not isinstance(data, bytes): data = json.dumps(data).encode()
    line.sendall(kind + len(data).to_bytes(4, "big") + data)


def begin(command: str, wide: int, tall: int) -> tuple[int, int]:
    pid, tty = pty.fork()
    if pid: os.set_blocking(tty, False); return pid, tty
    os.closerange(3, 256)
    for k in ("NO_COLOR", "CI", "PAGER", "GIT_PAGER"): os.environ.pop(k, None)
    os.environ.update(TERM="xterm-256color", COLORTERM="truecolor", COLUMNS=str(wide), LINES=str(tall)); fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", tall, wide, 0, 0))
    os.execv("/bin/bash", ["bash", "-c", command])


def typed(screen: Paper, keys: list) -> bytes:
    """What the terminal gets for the captain's keys: the name of a key, or {"text"} for something that was pasted."""
    out = ""
    for k in keys:
        if isinstance(k, dict): t = re.sub(r"\r?\n", "\r", str(k.get("text", ""))); out += f"\x1b[200~{t}\x1b[201~" if screen.pastes else t; continue
        try: out += "".join(s for s, _ in terminal.stroke(str(k)))
        except terminal.Sorry: pass
    return "".join(f"\x1b{'O' if screen.walks else '['}{k[1]}" if k[0] == terminal.WALK else k for k in re.findall(f"{terminal.WALK}[A-Z]|[^{terminal.WALK}]+", out)).encode("utf-8", "replace")


def main() -> None:
    line = socket.socket(fileno=3); ask = hear(line); wide, tall = int(ask["wide"]), int(ask["tall"])
    pid, tty = begin(ask["command"], wide, tall); screen, letters, window = Paper(wide, tall), codecs.getincrementaldecoder("utf-8")("replace"), Window()
    browser, guest, tries, before_us = str(ask.get("browser") or ""), None, 40, doors()
    sent: list = [None] * tall; owed, over, ended, fresh, due, glance, before, since, spoke = b"", None, 0.0, True, 0.0, 0.0, None, 0.0, 0.0
    while True:
        now = time.monotonic()
        if now >= glance:
            glance = now + .3
            if window.look(): tell(line, b"W", {"size": window.at[2:] if window.at else None})
            if guest and window.own: guest.terminate(); guest = None; browser = ""          # it has a window after all
            elif browser and tries and over is None and not guest and not window.at and (new := doors() - before_us):
                tries -= 1; port = next(filter(answers, sorted(new)), 0); guest = visit(browser, port) if port else None
            if over is None:
                gone, how = os.waitpid(pid, os.WNOHANG)
                if gone: over, ended, fresh = os.waitstatus_to_exitcode(how), now, True
        place = (screen.x, screen.y, screen.seen)
        if (fresh or place != before) and now >= due and (now >= spoke + .012 or now >= since + .08):          # not in the middle of a picture made of letters, which is wiped away and written again
            past, rows = list(screen.gone), {}; screen.gone.clear(); fresh, before = False, place
            for y, row in enumerate(map(runs, screen.rows)):
                if row != sent[y]: rows[y] = sent[y] = row
            due = now + .04 + len(past) / 1000                              # whoever prints without an end is shown more rarely, or the page could do nothing else
            tell(line, b"T", {"rows": rows, "past": past, "at": place, "over": over})
        if over is not None and not window.at and now > ended + 1: return    # nothing more will come
        ears = [line, *([tty] if tty >= 0 else []), *([window.eye.stdout] if window.eye else [])]
        said, room, _ = select.select(ears, [tty] if owed and tty >= 0 else [], [], max(0, min(glance, max(due, min(spoke + .012, since + .08)) if fresh else glance) - time.monotonic()))
        if room:
            try: owed = owed[os.write(tty, owed):]
            except BlockingIOError: pass
            except OSError: owed = b""
        if tty in said:
            try: data = os.read(tty, 1 << 15)
            except BlockingIOError: data = None
            except OSError: data = b""
            if data: spoke = time.monotonic(); since = since if fresh else spoke; screen.feed(letters.decode(data)); owed += "".join(screen.answers).encode(); screen.answers.clear(); fresh = True
            elif data == b"": os.close(tty); tty = -1; glance = 0            # everybody has let go of the line
        if window.eye and window.eye.stdout in said and (new := window.picture()): tell(line, b"P", new)
        if line in said:
            for k in hear(line).get("do", []):
                if k[0] == "keys": owed = (owed + typed(screen, k[1:]))[-100_000:]
                elif k[0] in ("down", "up", "loose", "to", "click", "wheel"): window.hand(*k)


if __name__ == "__main__":
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try: main()
    except (EOFError, OSError): pass                                        # the ship has hung up, and with that everything in here is over
