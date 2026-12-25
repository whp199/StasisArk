#!/usr/bin/python3 -I
"""A terminal that stays open while she thinks. It lies on her computer as the command `terminal` (`box.py` puts it there).

    terminal ./rogue                    start a program in it, 80 letters wide and 24 lines high
    terminal 120x40 ./rogue             or as large as you like
    terminal                            what stands in it now
    terminal press Right Right:2 q      keys, one after the other, one of them held for two seconds; then what stands in it
    terminal type "hello" Enter         words, and a key
    terminal wait 5                     look again in five seconds
    terminal end                        shut it

Some programs want keys and draw all over the terminal: a game made of letters, an editor, a quiz that waits for an
answer. `shell` reads what comes out at the end, so it is no place for them. This one keeps the screen and shows it as text.
"""

import codecs
import collections
import fcntl
import itertools
import json
import os
import pty
import re
import select
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import termios
import time
import unicodedata



def helps(p: int) -> bool:
    """Is this a program of a sister who helps? All of hers stand below a process of their own (`stay` in boxd.py), whatever they say about themselves."""
    while p > 1:
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f, open(f"/proc/{p}/stat") as g: said, p = f.read(), int(g.read().rsplit(")", 1)[1].split()[1])
        except OSError: return True
        if said.endswith(b"/run/boxd.py\0"): return True
    return False


GUEST = helps(os.getpid())                                              # a sister who helps. She has a terminal of her own here, and nothing she starts outlives her command
AT, WIDE, TALL = "/tmp/.terminal" + "-guest" * GUEST, 80, 24
AT_HOME, AS = r"(?:~|\$\{?HOME\}?[\"']?|/home/[\w-]+|\.)/+", r"(?:\.(?:save|\d[\d_-]*))*"
PAGE = re.compile(rf"{AT_HOME}(?:diary|people|(?:notes|promises){AS}\.md)\b|(?<![\w/.-])(?:diary|people){AS}(?:\.?\*)?/|(?<![\w/-])(?:notes|promises){AS}(?:\.md\b|\.?\*)|(?<![\w/])(?:{AT_HOME})?\*\.md\b|\bcd\s+[\"']?(?:diary|people)\b")          # the same as in memory.py. Whoever may look at her screen sees nothing when the first line speaks of a page of hers
OWN = "only you see this, as with ~/diary"                              # by these words the ship knows such a screen, however much of it is cut off
WALK = "\ue000"                                                         # stands before a key that depends on what the program asked for
KEYS = {"enter": "\r", "return": "\r", "esc": "\x1b", "escape": "\x1b", "tab": "\t", "space": " ", "backspace": "\x7f", "plus": "+", "colon": ":",
        **{k: WALK + c for k, c in zip(("up", "down", "right", "left", "home", "end"), "ABCDHF")}, **{f"f{n}": "\x1bO" + c for n, c in zip(range(1, 5), "PQRS")},
        **{k: f"\x1b[{n}~" for k, n in {"insert": 2, "delete": 3, "del": 3, "pageup": 5, "pagedown": 6, "f5": 15, "f6": 17, "f7": 18, "f8": 19, "f9": 20, "f10": 21, "f11": 23, "f12": 24}.items()}}
MORE = {"shift": 1, "alt": 2, "ctrl": 4, "control": 4}
LINES = dict(zip("`abcdefghijklmnopqrstuvwxyz{|}~", "◆▒␉␌␍␊°±␤␋┘┐┌└┼⎺⎻─⎼⎽├┤┴┬│≤≥π≠£·"))      # the old way of drawing boxes
ORDER = re.compile(r"\x1b(?:\[(?:([<-?]?)([\d;:]*)([ -/]*)|[ -?]*)([@-~])|\][^\x07\x1b]*(?:\x07|\x1b\\)|[PX^_][^\x1b]*\x1b\\|([()*+])(.)|#.|([^\x1b\[\]PX^_()*+#]))", re.S)
BEGUN = re.compile(r"\x1b(?:\[[ -?]*|\][^\x07\x1b]*\x1b?|[PX^_][^\x1b]*\x1b?|[()*+#])?")
PLAIN = re.compile("[ -~]+")


class Sorry(Exception): """Said to her as it stands."""


def home(text: str) -> str: return re.sub(rf"(?<![\w/]){re.escape(os.environ.get('HOME') or '/home')}(?=/|$)", "~", text)


def two(c: str) -> bool: return unicodedata.east_asian_width(c) in "WF"          # these letters take two places


class Screen:
    """What a terminal would show. A place is a letter and what lies under it; the second place of a wide letter is empty."""
    def __init__(self, wide: int = WIDE, tall: int = TALL):
        self.wide, self.tall = wide, tall; self.reset()

    def reset(self) -> None:
        self.x = self.y = 0; self.colour, self.turned, self.other, self.rest, self.last, self.answers = "", False, None, "", " ", []; self.walks, self.pastes, self.seen = False, False, True
        self.soft(); self.rows = [self.line() for _ in range(self.tall)]; self.keep()

    def soft(self) -> None: self.top, self.low, self.full, self.wraps, self.pushes, self.sets, self.set = 0, self.tall - 1, False, True, False, {"(": "B", ")": "B"}, "("

    def keep(self) -> None: self.kept = self.x, self.y, self.full, self.colour, self.turned, dict(self.sets), self.set

    @property
    def under(self) -> str: return "turned" if self.turned else self.colour

    def line(self) -> list[tuple[str, str]]: return [(" ", self.colour)] * self.wide

    def feed(self, text: str) -> None:
        text, self.rest, at = self.rest + text, "", 0
        while at < len(text):
            c = text[at]
            if c == "\x1b":
                if m := ORDER.match(text, at): self.order(m); at = m.end()
                else:
                    end = BEGUN.match(text, at).end()
                    if end == len(text) and end - at < 1 << 20: self.rest = text[at:]; return          # the end of it is still to come
                    at = max(at + 1, end - (text[end - 1] == "\x1b"))              # nobody knows what that was to be
            elif " " <= c <= "~" and self.wraps and not self.pushes and self.sets[self.set] != "0": m = PLAIN.match(text, at); self.write(m.group()); at = m.end()
            else:
                if c < " ": self.control(c)
                elif not "\x7f" <= c < "\xa0": self.put(LINES.get(c, c) if self.sets[self.set] == "0" else c)
                at += 1

    def write(self, words: str) -> None:
        """Ordinary letters, many at once."""
        self.last = words[-1]
        while words:
            if self.full: self.x = 0; self.down()
            row, piece = self.rows[self.y], words[:self.wide - self.x]; words = words[len(piece):]; self.over(row, self.x, self.x + len(piece)); row[self.x:self.x + len(piece)] = [(c, self.under) for c in piece]
            self.x += len(piece); self.full = self.x >= self.wide; self.x -= self.full

    def put(self, c: str) -> None:
        if unicodedata.category(c) in ("Mn", "Me") or c in "\u200b\u200c\u200d\u2060\ufeff":          # it sits on the letter before
            row, x = self.rows[self.y], self.x if self.full else self.x - 1
            if x > 0 and not row[x][0]: x -= 1
            if x >= 0: row[x] = (row[x][0] + c, row[x][1])
            return
        room = 1 + two(c)
        if self.full or self.x + room > self.wide:
            if self.wraps: self.x = 0; self.down()
            elif room == 2: return                                      # no place for it
        row = self.rows[self.y]; self.last = c
        if self.pushes: self.push(row, room)
        self.over(row, self.x, self.x + room); row[self.x] = (c, self.under)
        if room == 2: row[self.x + 1] = ("", self.under)
        self.x += room; self.full = self.x >= self.wide; self.x -= self.full

    @staticmethod
    def over(row: list, a: int, b: int) -> None:
        """Something is written from a to b. Nobody keeps half a wide letter."""
        if a and not row[a][0]: row[a - 1] = (" ", row[a - 1][1])
        if b < len(row) and not row[b][0]: row[b] = (" ", row[b][1])

    def push(self, row: list, n: int) -> None:
        self.over(row, self.x, self.x); row[self.x:] = ([(" ", self.colour)] * n + row[self.x:])[:self.wide - self.x]
        if two(row[-1][0][:1] or " "): row[-1] = (" ", row[-1][1])

    def control(self, c: str) -> None:
        if c in "\n\v\f": self.down()
        elif c == "\r": self.go(0, self.y)
        elif c == "\b": self.go(self.x - 1, self.y)
        elif c == "\t" and not self.full: self.go((self.x // 8 + 1) * 8, self.y)
        elif c in "\x0e\x0f": self.set = ")" if c == "\x0e" else "("

    def go(self, x: int, y: int) -> None: self.x, self.y, self.full = max(0, min(self.wide - 1, x)), max(0, min(self.tall - 1, y)), False

    def down(self) -> None:
        self.full = False
        if self.y == self.low: self.roll(1)
        elif self.y < self.tall - 1: self.y += 1

    def roll(self, n: int, top: int | None = None) -> None:
        """Up by n lines between `top` and the lower edge, or down if n is less than nothing."""
        top = self.top if top is None else top; part = self.rows[top:self.low + 1]; n = max(-len(part), min(len(part), n)); new = [self.line() for _ in range(abs(n))]
        self.rows[top:self.low + 1] = part[n:] + new if n > 0 else new + part[:len(part) + n]

    def order(self, m: re.Match) -> None:
        kind, given, middle, end, which, letters, single = m.groups()
        if which: self.sets[which] = letters
        elif single: self.short(single)
        elif middle == "!" and end == "p": self.soft(); self.colour, self.turned = "", False
        elif given is None or middle: pass                              # a word (the title of a window, a link), or none that anybody knows
        elif kind: self.mode([int(p[:6] or 0) for p in given.split(";") if p.isdigit() or not p], end == "h") if kind == "?" and end in "hl" else self.answers.append("\x1b[>0;10;1c") if kind == ">" and end == "c" else None
        elif end == "m": self.paint(given)
        else: self.long(end, [int(p[:6]) if p.isdigit() else 0 for p in re.split("[;:]", given)])

    def short(self, c: str) -> None:
        if c == "7": self.keep()
        elif c == "8": self.back()
        elif c == "D": self.down()
        elif c == "E": self.go(0, self.y); self.down()
        elif c == "M": self.roll(-1) if self.y == self.top else self.go(self.x, self.y - 1)
        elif c == "c": self.reset()

    def back(self) -> None: self.x, self.y, self.full, self.colour, self.turned, sets, self.set = self.kept; self.sets = dict(sets)

    def mode(self, n: list[int], on: bool) -> None:
        for p in n:
            if p == 1: self.walks = on
            elif p == 7: self.wraps = on
            elif p == 25: self.seen = on
            elif p == 2004: self.pastes = on
            elif p in (47, 1047, 1049):                                 # a second screen, for programs that give the first one back
                if on and self.other is None:
                    if p == 1049: self.keep()
                    self.other = self.rows; self.rows = [self.line() for _ in range(self.tall)]
                elif not on:
                    if self.other: self.rows, self.other = self.other, None
                    if p == 1049: self.back()

    def long(self, end: str, n: list[int]) -> None:
        one, row, none = max(1, n[0]), self.rows[self.y], (" ", self.colour)
        if end in "AF": self.go(self.x if end == "A" else 0, max(self.y - one, self.top if self.y >= self.top else 0))
        elif end in "BEe": self.go(0 if end == "E" else self.x, min(self.y + one, self.low if self.y <= self.low else self.tall - 1))
        elif end in "Ca": self.go(self.x + one, self.y)
        elif end == "D": self.go(self.x - one, self.y)
        elif end in "G`": self.go(one - 1, self.y)
        elif end == "d": self.go(self.x, one - 1)
        elif end in "Hf": self.go((n[1] if len(n) > 1 else 1) - 1, one - 1)
        elif end == "I": self.go((self.x // 8 + one) * 8, self.y)
        elif end == "Z": self.go((-(-self.x // 8) - one) * 8, self.y)
        elif end == "J" and n[0] < 3:
            if n[0] < 2: self.wipe(n[0])
            for y in (range(self.y + 1, self.tall), range(self.y), range(self.tall))[n[0]]: self.rows[y] = self.line()
        elif end == "K" and n[0] < 3: self.wipe(n[0])
        elif end in "LM":
            if self.top <= self.y <= self.low: self.roll(-one if end == "L" else one, self.y); self.go(0, self.y)
        elif end == "@": self.full = False; self.push(row, min(one, self.wide))
        elif end == "P":
            self.full = False; self.over(row, self.x, min(self.wide, self.x + one)); row[self.x:] = (row[self.x + one:] + [none] * self.wide)[:self.wide - self.x]
        elif end == "X": b = min(self.wide, self.x + one); self.full = False; self.over(row, self.x, b); row[self.x:b] = [none] * (b - self.x)
        elif end == "S": self.roll(one)
        elif end == "T" and len(n) == 1: self.roll(-one)
        elif end == "b":
            for _ in range(min(one, self.wide * self.tall)): self.put(self.last)
        elif end == "r":
            low = min(self.tall, n[1] if len(n) > 1 and n[1] else self.tall) - 1
            if low > one - 1: self.top, self.low = one - 1, low; self.go(0, 0)
        elif end == "s": self.keep()
        elif end == "u": self.back()
        elif end in "hl" and 4 in n: self.pushes = end == "h"
        elif end == "n" and n[0] == 6: self.answers.append(f"\x1b[{self.y + 1};{self.x + 1}R")
        elif end == "n" and n[0] == 5: self.answers.append("\x1b[0n")
        elif end == "c": self.answers.append("\x1b[?1;2c")

    def wipe(self, how: int) -> None:
        """The line after her, before her, or all of it."""
        a, b = ((self.x + self.full, self.wide), (0, self.x + 1), (0, self.wide))[how]; row = self.rows[self.y]
        if a < b: self.over(row, a, b); row[a:b] = [(" ", self.colour)] * (b - a)

    def paint(self, given: str) -> None:
        codes = iter(given.split(";"))
        for whole in codes:
            c = whole.partition(":")[0] or "0"; full = whole
            if c in ("38", "48", "58") and ":" not in whole: how = next(codes, ""); full = ";".join([c, how, *(next(codes, "") for _ in range({"5": 1, "2": 3}.get(how, 0)))])
            if c == "0": self.colour, self.turned = "", False
            elif c in ("7", "27"): self.turned = c == "7"
            elif c == "49": self.colour = ""
            elif c in ("40", "41", "42", "43", "44", "45", "46", "47", "48", *map(str, range(100, 108))): self.colour = full

    def text(self) -> str:
        n = collections.Counter(u for row in self.rows for _, u in row); usual = n.most_common(1)[0][0]; ground = "" if n[""] * 4 > n[usual] else usual
        rows, patches, left = [[c for c, _ in row] for row in self.rows], [], {(y, x): u for y, row in enumerate(self.rows) for x, (_, u) in enumerate(row) if u != ground}
        while left:                                                     # what lies together in one colour
            at, u = left.popitem(); patch = [at]
            for y, x in patch: patch += [p for p in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)) if left.get(p) == u and left.pop(p) == u]
            patches.append((sorted(patch), (u, len(patch)), any(rows[y][x].strip() for y, x in patch)))
        worded = {kind for _, kind, words in patches if words}
        for patch, kind, _ in patches:                                  # without a letter it is paint: the walls of a maze, the stones of a puzzle. But a board has empty squares, too
            for y, x in patch if kind not in worded else (): rows[y][x] = "█"
        lines = ["".join(row).rstrip() for row in rows]
        while lines and not lines[-1]: lines.pop()
        # what is lit up: the chosen line of a menu, which a text without colours would not show. A large patch is a box, not a light
        lit = list(dict.fromkeys(p for patch, _, words in sorted(patches) if words and len(patch) <= 2 * self.wide for _, them in itertools.groupby(patch, lambda at: at[0]) if re.search(r"[^\s\u2500-\u259f]", p := "".join(rows[y][x] for y, x in them).strip())))
        return "\n".join(lines) + (f"\n(Lit up: {', '.join(lit)}.)" if lit and len(lit) <= 6 and sum(map(len, lit)) <= 200 else "")


# ---- the one that stays -------------------------------------------------------------------
def stay(command: str, wide: int, tall: int, ready: int) -> None:
    """Holds the program and its screen until somebody ends it."""
    pid, line = pty.fork()
    if not pid:
        for k in ("NO_COLOR", "CI", "PAGER", "GIT_PAGER"): os.environ.pop(k, None)          # here somebody can turn a page, and write in an editor
        os.environ.update(TERM="xterm-256color", COLUMNS=str(wide), LINES=str(tall), ESCDELAY="25", EDITOR=next(filter(shutil.which, ("nano", "vim", "vi")), "nano")); fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", tall, wide, 0, 0)); os.execv("/bin/bash", ["bash", "-c", command])
    os.set_blocking(line, False); s = socket.socket(socket.AF_UNIX); s.bind(AT); s.listen(4); os.write(ready, b"!"); os.close(ready)
    screen, letters, over, owed = Screen(wide, tall), codecs.getincrementaldecoder("utf-8")("replace"), None, b""
    here = home(os.getcwd()); own = bool(PAGE.search(home(command) + " " + here))

    def ahead() -> str:
        """What the program in front was called with, and where it stands by now."""
        try:
            p = os.tcgetpgrp(line)
            with open(f"/proc/{p}/cmdline", errors="replace") as f: return home(f.read().replace("\0", " ") + " " + os.readlink(f"/proc/{p}/cwd"))
        except OSError: return ""

    def listen(seconds: float) -> bool:
        """Whatever the program has to say within that time. False if it kept quiet."""
        nonlocal over, owed
        if over is not None: time.sleep(min(seconds, .05)); return False
        if owed:
            try: owed = owed[os.write(line, owed):]
            except BlockingIOError: pass
            except OSError: owed = b""
        data, spoke = b"", bool(select.select([line], [], [], seconds)[0])
        if spoke:
            try: data = os.read(line, 1 << 16)
            except BlockingIOError: return True
            except OSError: time.sleep(.05)                             # everybody has let go of the line
        if data: screen.feed(letters.decode(data)); owed += "".join(screen.answers).encode(); screen.answers.clear(); return True
        gone, how = os.waitpid(pid, os.WNOHANG)
        if gone: over = os.waitstatus_to_exitcode(how)
        return spoke and not gone

    def settle(most: float) -> None:
        """Until it has been quiet for a moment, or for as long as that. A game never is."""
        began = time.monotonic()
        while over is None and time.monotonic() < began + 3 * most and not screen.text(): listen(.1)          # java, go and a large library think before they say anything
        began = time.monotonic()
        while (now := time.monotonic()) < began + most and (listen(min(.12, began + most - now)) or now < began + .15): pass
    while True:                                                         # also when it has ended: what it said last is there until she shuts it or starts the next
        if s not in select.select([s, *([line] if over is None else [])], [], [], 5)[0]: listen(0); time.sleep(.005); continue          # with nobody looking it need not run at full speed
        c, _ = s.accept(); c.settimeout(5)
        if not GUEST and helps(struct.unpack("3i", c.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[0]): c.close(); continue
        try:
            ask = json.loads(c.makefile("rb").readline())
            if ask["do"] == "end": c.sendall(json.dumps({"over": over, "command": command}).encode()); break
            for keys, wait in ask["keys"]:
                if screen.pastes and re.search(r"\r[ \t]", keys): keys = re.sub(r"(?s)(.*[^\r])", "\x1b[200~\\1\x1b[201~", keys, count=1)          # lines that go in all at once: a program that indents by itself would do it twice
                if keys: owed += "".join(f"\x1b{'O' if screen.walks else '['}{k[1]}" if k[0] == WALK else k for k in re.findall(f"{WALK}[A-Z]|[^{WALK}]+", keys)).encode()
                end = time.monotonic() + wait
                while (left := end - time.monotonic()) > 0: listen(left)
            settle(ask["most"]); own = own or bool(PAGE.search(home(" ".join(k for k, _ in ask["keys"])) + " " + ahead()))
            c.sendall(json.dumps({"text": screen.text(), "wide": wide, "tall": tall, "x": screen.x + 1, "y": screen.y + 1, "seen": screen.seen, "over": over, "command": command, "here": here, "own": own}).encode())
        except (OSError, ValueError, KeyError, TypeError): pass
        finally: c.close()
    s.close()
    try: os.unlink(AT)
    except OSError: pass
    if over is None:
        for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGKILL):
            try: os.killpg(pid, sig)
            except OSError: break
            time.sleep(.15)
            try: os.waitpid(pid, os.WNOHANG)
            except OSError: pass


def begin(command: str, wide: int, tall: int) -> str:
    """Opens it, and says what had to go for that."""
    was = call({"do": "end"})
    for _ in range(40 if was else 0):
        if not os.path.lexists(AT): break
        time.sleep(.05)
    if os.path.lexists(AT): os.unlink(AT)
    here, there = os.pipe()
    if not os.fork():
        os.setsid(); null = os.open("/dev/null", os.O_RDWR)
        if os.fork(): os._exit(0)
        os.close(here)
        for fd in (0, 1, 2): os.dup2(null, fd)
        try: stay(command, wide, tall, there)
        finally: os._exit(0)
    os.close(there); os.wait()
    if os.read(here, 1) != b"!": raise Sorry("The terminal does not open.")
    return f"({was['command'][:60]} was still running in it, and was ended for this.)\n" if was and was["over"] is None else ""


def call(ask: dict) -> dict:
    s = socket.socket(socket.AF_UNIX); s.settimeout(90)
    try:
        s.connect(AT); s.sendall(json.dumps(ask).encode() + b"\n"); out = b""
        while piece := s.recv(1 << 16): out += piece
        return json.loads(out or b"{}")
    except (OSError, ValueError): return {}


def stroke(word: str) -> list[tuple[str, float]]:
    """What a key sends, and how long it takes: Right, ctrl+c, or Right:2 for two seconds."""
    name, _, hold = word.partition(":") if len(word) > 1 else (word, "", ""); *others, last = name.split("+") if len(name) > 1 else [name]; low = last.lower()
    if len(last) != 1 and low not in KEYS: raise Sorry(f"There is no key called {last}. A single letter is its own name; the others are {', '.join(k for k in KEYS if k not in ('return', 'escape', 'del') and not k[1:].isdigit())} and f1 to f12. Words go in one piece: type \"hello there\".")
    if any(p.lower() not in MORE for p in others): raise Sorry(f"{word} is no key. Two at once look like this: ctrl+s, alt+x, shift+Tab.")
    out, more = last if len(last) == 1 else KEYS[low], sum({MORE[p.lower()] for p in others})
    if more and (m := re.fullmatch(rf"(?:{WALK}|\x1bO)([A-Z])|\x1b\[(\d+)~", out)): out = f"\x1b[1;{more + 1}{m[1]}" if m[1] else f"\x1b[{m[2]};{more + 1}~"          # the way xterm tells it
    elif more:
        if more & 1: out = "\x1b[Z" if out == "\t" else out.upper()
        if more & 4:
            if not re.fullmatch(r"[@-_a-z \r\t\x1b/\x7f]", out): raise Sorry(f"{word} is no key in a terminal.")
            out = {"/": "\x1f", "\x7f": "\b"}.get(out) or chr(ord(out.upper()) & 31)
        if more & 2: out = "\x1b" + out
    if not hold: return [(out, .6 if out == "\x1b" else .03)]          # what comes too soon after Esc is taken for alt and that key
    try: return [(out, .05)] * max(1, round(min(20, float(hold)) / .05))
    except ValueError: raise Sorry(f"How long is {hold!r}? For two seconds it is {name}:2.") from None


def busy() -> str:
    """What runs in the terminal just now."""
    r = call({"do": "look", "keys": [], "most": 0}); return r["command"][:60] if r and r["over"] is None else ""


def for_it(word: str) -> bool:
    """Does that go to the program in the terminal? Otherwise it is one that shall be started. `w` and `R` can be both."""
    try: return word in ("press", "type", "wait") or bool(stroke(word) and (len(word) > 1 or busy()))
    except Sorry: return False


def main(words: list[str]) -> str:
    usage = __doc__.split("\n\n")[1]
    if words and words[0] in ("-h", "--help", "help"): return usage
    if words == ["end"]: return "The terminal is shut." if call({"do": "end"}) else "It was not open."
    keys, most, before = [], .4, ""
    if len(words) == 1 and " " in words[0].strip() and for_it(words[0].split()[0]):          # all of it in one pair of quotes
        try: words = shlex.split(words[0])
        except ValueError: words = words[0].split()
    if words and for_it(words[0]):
        left = list(words)
        while left:
            word = left.pop(0)
            if word == "type":
                if not left: raise Sorry("What? For example: terminal type \"hello there\" Enter")
                keys.append((re.sub(r"\r?\n|\\n\Z", "\r", left.pop(0)), .05))          # a line ends with Enter, also when somebody wrote \n for it
            elif word == "wait":
                try: keys.append(("", min(50, max(0, float(left.pop(0) if left else 1)))))
                except ValueError: raise Sorry("How long? For two seconds it is: wait 2") from None
            elif word != "press": keys += stroke(word)
    elif words:
        size = re.fullmatch(r"(\d+)x(\d+)", words[0]); wide, tall = map(int, size.groups()) if size else (WIDE, TALL); words = words[bool(size):]
        if not words: raise Sorry("And what shall run in it? For example: terminal 120x40 ./rogue")
        if not (10 <= wide <= 300 and 2 <= tall <= 100): raise Sorry("It can be 10 to 300 letters wide and 2 to 100 lines high.")
        if re.fullmatch(r"[\w.+:-]+", first := (words[0].split() or [""])[0]) and subprocess.run(["bash", "-c", 'type -- "$1"', "", first], capture_output=True).returncode:          # a slip must not end her game
            raise Sorry(f"There is no program called {first}" + (f", so {on} goes on. Words for it are typed like this: terminal type {first} Enter" if (on := busy()) else ". A program goes in like this: terminal python3 quiz.py. Keys: terminal press Down Enter. Words: terminal type \"yes\" Enter"))
        before = begin(words[0] if len(words) == 1 else " ".join(re.sub(r"(?s)(\w+=)?(.*)", lambda m: (m[1] or "") + shlex.quote(m[2]), w, count=1) for w in words), wide, tall); most = 1.2
    r = call({"do": "look", "keys": keys, "most": most})
    alone = "\nThis is not your computer: nothing of yours goes on here when your command is over. Put it all into one: terminal ./quiz; terminal type 42 Enter" if GUEST else ""
    if not r: raise Sorry("Nothing runs in the terminal just now. This is how it goes:\n" + usage + alone)
    over = "" if r["over"] is None else f" It was stopped by signal {-r['over']}." if r["over"] < 0 else f" It has ended, with exit code {r['over']}."
    where = f" in {r['here']}" * (r["here"] != "~") + f", {OWN}" * r["own"]; cursor = f", the cursor at {r['x']},{r['y']}" if r["seen"] and not over else ""
    return f"{before}── {r['command'][:60]}{where}: {r['wide']}x{r['tall']}{cursor} ──\n{r['text'] or '(empty)'}\n──{f' {OWN} ──' * r['own']}{over}{alone if most > 1 and not over else ''}"


if __name__ == "__main__":
    try: print(main(sys.argv[1:]))
    except Sorry as e: sys.exit(str(e))
