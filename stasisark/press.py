#!/usr/bin/python3 -I
"""Fingers for a program with a window. It lies on her computer as the command `press` (`box.py` puts it there).

    press Right Right space        keys, one after the other
    press Right:2 ctrl+s           held for two seconds; two at once
    press click 320,200            also double, rightclick, move, wheelup, wheeldown, and drag 10,10 300,200
    press type "hello there"       words
    press Up wait 1 Down           a second in between
    press windows                  what there is to press

Points are counted on the picture that `look_at screen` shows. It speaks to the X server itself, a page
of the protocol from 1987, because few computers have a program for this and every one has python.
"""

import os
import socket
import struct
import sys
import time

KEYS = {"enter": 0xFF0D, "return": 0xFF0D, "esc": 0xFF1B, "escape": 0xFF1B, "tab": 0xFF09, "space": 0x20, "backspace": 0xFF08, "delete": 0xFFFF, "del": 0xFFFF, "insert": 0xFF63, "home": 0xFF50, "end": 0xFF57,
        "left": 0xFF51, "up": 0xFF52, "right": 0xFF53, "down": 0xFF54, "pageup": 0xFF55, "pagedown": 0xFF56, "shift": 0xFFE1, "ctrl": 0xFFE3, "control": 0xFFE3, "alt": 0xFFE9, "super": 0xFFEB, "plus": 0x2B, "colon": 0x3A,
        **{f"f{n}": 0xFFBD + n for n in range(1, 13)}}
BUTTONS = {"click": 1, "double": 1, "rightclick": 3, "middleclick": 2, "wheelup": 4, "wheeldown": 5}
DOWN, UP, HAND_DOWN, HAND_UP, MOVE = 2, 3, 4, 5, 6


class Sorry(Exception): """Said to her as it stands."""


class Display:
    real = False                                                          # `main` reads her words once before it presses any of them

    def __init__(self, name: str):
        for left in reversed(range(20)):                                  # a computer that was switched on just now has its screen a moment later
            self.s = socket.socket(socket.AF_UNIX); self.s.settimeout(5)
            try: self.s.connect(f"/tmp/.X11-unix/X{name.split(':')[-1].split('.')[0] or 0}"); break
            except OSError:
                if not left or not os.environ.get("DISPLAY"): raise Sorry("This computer has no screen for windows.") from None
                time.sleep(.1)
        self.s.sendall(struct.pack("<BxHHHHxx", 0x6C, 11, 0, 0, 0)); ok, _, more = struct.unpack("<BBxx2xH", self._get(8)); d = self._get(4 * more)
        if ok != 1: raise Sorry("The screen of this computer does not answer.")
        vendor, formats = struct.unpack_from("<H", d, 16)[0], d[21]; self.low, self.high, (self.base,) = d[26], d[27], struct.unpack_from("<I", d, 4)
        self.root, = struct.unpack_from("<I", d, 32 + (vendor + 3 & ~3) + 8 * formats); self.wide, self.tall = struct.unpack_from("<HH", d, 32 + (vendor + 3 & ~3) + 8 * formats + 20)
        self.n, self.late, name = 0, [], b"XTEST"
        r = self.ask(98, 0, struct.pack("<Hxx", len(name)) + name + b"\0" * 3)
        if not r[8]: raise Sorry("The screen of this computer cannot be pressed (it has no XTEST).")
        self.test = r[9]

    def _get(self, n: int) -> bytes:
        out = b""
        while len(out) < n:
            if not (piece := self.s.recv(n - len(out))): raise Sorry("The screen went off.")
            out += piece
        return out

    def tell(self, code: int, detail: int, rest: bytes = b"") -> None: self.n += 1; self.s.sendall(struct.pack("<BBH", code, detail, 1 + len(rest) // 4) + rest)

    def ask(self, code: int, detail: int = 0, rest: bytes = b"") -> bytes:
        self.tell(code, detail, rest)
        while True:
            head = self._get(32); 1 < head[0] != 35 and self.late.append(head); body = self._get(4 * struct.unpack_from("<I", head, 4)[0]) if head[0] in (1, 35) else b""
            if struct.unpack_from("<H", head, 2)[0] == self.n & 0xFFFF and head[0] < 2:
                if head[0] == 0: raise Sorry("The window is gone.")
                return head + body

    def done(self) -> None: self.ask(43)                                  # an answer to anything means that all before it has been done

    # ---- windows and keys ----
    def windows(self) -> list[tuple[int, int, int, int, int, bool]]:
        """Number, place and size of whatever can be seen, the one on top first, and whether the keys are not for it: a hint, an open menu, or her browser, which has tools of its own and goes under everything else."""
        out, under = [], []
        r = self.ask(15, 0, struct.pack("<I", self.root)); n, = struct.unpack_from("<H", r, 16)
        for w in reversed(struct.unpack_from(f"<{n}I", r, 32)):
            try: about, place = self.ask(3, 0, struct.pack("<I", w)), self.ask(14, 0, struct.pack("<I", w))
            except Sorry: continue                                        # it closed just now
            x, y, wide, tall = struct.unpack_from("<hhHH", place, 12)
            if about[26] == 2 and wide > 8 and tall > 8 and x < self.wide and y < self.tall and x + wide > 0 and y + tall > 0: (under if self.told(w, 67).startswith((b"google-chrome", b"chromium")) else out).append((w, x, y, wide, tall, about[27] == 1 and wide * tall < self.wide * self.tall))
        if not out: return under
        for w, *_ in under: self.lay(w, 1)
        return out + [(*u[:5], True) for u in under]

    def lay(self, w: int, where: int) -> None: self.tell(12, 0, struct.pack("<IHxxI", w, 64, where))          # 0 on top of the others, 1 under them

    def atom(self, name: bytes) -> int: return struct.unpack_from("<I", self.ask(16, 0, struct.pack("<Hxx", len(name)) + name + b"\0" * (-len(name) % 4)), 8)[0]

    def told(self, w: int, what: int) -> bytes:
        """What a window says about itself."""
        try: r = self.ask(20, 0, struct.pack("<IIIII", w, what, 0, 0, 40))
        except Sorry: return b""
        return r[32:32 + struct.unpack_from("<I", r, 16)[0] * (r[1] // 8)]

    def numbers(self, w: int, what: int) -> tuple[int, ...]: n = self.told(w, what); return struct.unpack(f"<{len(n) // 4}I", n)

    def title(self, w: int) -> str: return "".join(c for c in (self.told(w, self.atom(b"_NET_WM_NAME")) or self.told(w, 39)).decode("utf-8", "replace") if c.isprintable())          # in the old name (39) most programs write their ü in another way

    def front(self) -> None:
        """The keys go to the window on top, but not to a hint or a menu that hangs over it. Where a part of the window has them already, they stay."""
        if not self.real or not (there := self.windows()): return
        w = next((w for w, *_, hangs in there if not hangs), there[0][0]); at, = struct.unpack_from("<I", self.ask(43), 8)
        try:
            while at > 1 and at != w and (up := struct.unpack_from("<I", self.ask(15, 0, struct.pack("<I", at)), 12)[0]) not in (0, self.root): at = up
        except Sorry: at = 0
        if at == w: return
        self.tell(42, 1, struct.pack("<II", w, 0)); ways, take = self.atom(b"WM_PROTOCOLS"), self.atom(b"WM_TAKE_FOCUS")
        if take in self.numbers(w, ways): self.tell(25, 0, struct.pack("<IIBBHIII16x", w, 0, 33, 32, 0, w, ways, take))          # Java wants to be asked
        self.rest(.05)

    def lift(self) -> None:
        """What is clicked comes to the top, and its dialogs stay above it."""
        if not self.real: return
        there = self.windows(); up = [struct.unpack_from("<I", self.ask(38, 0, struct.pack("<I", self.root)), 12)[0]]
        if any(w == up[0] and not hangs for w, *_, hangs in there):
            for w, *_ in reversed(there): up += [w] if {*up} & {*self.numbers(w, 68)} else []          # also the dialog of a dialog
            for w in up: self.lay(w, 0)
        self.front()

    def board(self) -> None:
        """Which key makes which letter."""
        r = self.ask(101, 0, struct.pack("<BBxx", self.low, self.high - self.low + 1)); per = r[1]; all_ = struct.unpack_from(f"<{(len(r) - 32) // 4}I", r, 32); self.per = per
        self.where, self.free = {}, []
        for i in range(0, len(all_) - per + 1, per):
            if not any(all_[i:i + per]): self.free.append(self.low + i // per)
            for level in (1, 0):
                if per > level and all_[i + level]: self.where[all_[i + level]] = (self.low + i // per, level)
            if per and (c := all_[i]) and not (per > 1 and all_[i + 1]) and c < 256 and chr(c).isalpha(): self.where.setdefault(ord(chr(c).upper()), (self.low + i // per, 1))

    def key(self, sym: int) -> tuple[int, int]:
        """The key for it, and whether shift belongs to it. A letter that is on no key gets one."""
        if sym not in self.where:
            if not self.free: raise Sorry("There is no key left for that letter.")
            k = self.free.pop(); self.tell(100, 1, struct.pack("<BBxx", k, self.per) + struct.pack("<I", sym) * self.per); self.done(); time.sleep(.05); self.where[sym] = (k, 0)
        return self.where[sym]

    def fake(self, kind: int, detail: int = 0, x: int = 0, y: int = 0) -> None:
        if self.real: self.tell(self.test, 2, struct.pack("<BBxxII8xhh8x", kind, detail, 0, 0, x, y))

    def to(self, x: int, y: int) -> None:
        """So many steps from where it is, because a game that holds the pointer counts steps. If it took hold only just now the first ones lead astray, so there is a second look."""
        for _ in range(2):
            a, b = struct.unpack_from("<hh", self.ask(38, 0, struct.pack("<I", self.root)), 16)
            if (a, b) != (x, y): self.fake(MOVE, 1, x - a, y - b)

    def rest(self, seconds: float) -> None:
        if self.real: self.done(); time.sleep(seconds)


def sym(name: str) -> int:
    if len(name) == 1: return ord(name) if ord(name) < 256 else 0x1000000 + ord(name)
    if name.lower() not in KEYS: raise Sorry(f"There is no key called {name}. A single letter is its own name; the others are {', '.join(k for k in KEYS if k not in ('return', 'escape', 'del', 'control') and not k[1:].isdigit())} and f1 to f12. Words go in one piece: type \"hello there\".")
    return KEYS[name.lower()]


def seconds(text: str) -> float:
    try: return min(30, max(0, float(text)))
    except ValueError: raise Sorry(f"How long is {text!r}? For two seconds it is Right:2.") from None


def point(text: str, d: Display) -> tuple[int, int]:
    try: x, y = (round(float(p)) for p in text.replace("x", ",").split(","))
    except ValueError: raise Sorry(f"{text!r} is no place. A place is two numbers, across and down: 320,200.") from None
    if not (0 <= x < d.wide and 0 <= y < d.tall): raise Sorry(f"The screen ends at {d.wide - 1},{d.tall - 1}.")
    return x, y


def keep() -> None:
    """Runs beside the screen from the start (`boxd.py`), and does the one thing that games ask of somebody who manages windows: the whole screen, and the old place again afterwards."""
    d = Display(":1"); d.s.settimeout(None); state, full, before = d.atom(b"_NET_WM_STATE"), d.atom(b"_NET_WM_STATE_FULLSCREEN"), {}
    d.tell(2, 0, struct.pack("<III", d.root, 0x800, 0x80000)); d.done()
    while True:
        e = d.late.pop(0) if d.late else d._get(32); w, kind, how, *what = struct.unpack_from("<5I", e, 4)
        if e[0] & 127 == 33 and kind == state and full in what: wants = how == 1 or how == 2 and w not in before          # it is on the screen already, and asks
        elif e[0] & 127 == 19 and full in d.numbers(w := kind, state): wants = True                                       # it came like this
        else: e[0] & 127 == 17 and before.pop(kind, None); continue
        if wants == (w in before) or d.told(w, 67).startswith((b"google-chrome", b"chromium")): continue
        try: place = (0, 0, d.wide, d.tall) if wants else before.pop(w); before |= {w: struct.unpack_from("<hhHH", d.ask(14, 0, struct.pack("<I", w)), 12)} if wants else {}
        except Sorry: continue
        d.tell(18, 0, struct.pack("<IIIBxxxI", w, state, 4, 32, int(wants)) + struct.pack("<I", full) * wants); d.tell(12, 0, struct.pack("<IHxxiiII", w, 15, *place))


def main(words: list[str]) -> str:
    if not words or words[0] in ("-h", "--help", "help"): return __doc__.split("\n\n")[1]
    if words == ["keep"]: keep()
    d = Display(os.environ.get("DISPLAY", ":1")); there = d.windows()
    if words == ["windows"]: return "\n".join(f"{d.title(w) or '(no title)'}: {wide}x{tall}, its corner at {x},{y}" for w, x, y, wide, tall, _ in there) or "There is no window on the screen."
    if not there: raise Sorry("There is no window on the screen. `background` starts a program, and its window needs a moment. What runs in `terminal` has keys of its own: terminal press Enter")
    d.board()
    for d.real in (False, True): go(d, list(words))                       # when one of them makes no sense, nothing has been pressed yet
    d.done(); return ""


def go(d: Display, left: list[str]) -> None:
    def keys(syms: list[int], hold: float) -> None:
        them = [d.key(s) for s in syms]; codes = ([d.key(KEYS["shift"])[0]] if any(up for _, up in them) and KEYS["shift"] not in syms else []) + [k for k, _ in them]
        for k in codes: d.fake(DOWN, k)
        d.rest(hold)
        for k in reversed(codes): d.fake(UP, k)
        d.rest(.03)
    while left:
        word = left.pop(0)
        if word in BUTTONS or word in ("move", "drag"):
            if word not in ("wheelup", "wheeldown") or left and "," in left[0]:
                if not left: raise Sorry(f"Where? For example: press {word} 320,200")
                x, y = point(left.pop(0), d); d.to(x, y); d.rest(.05)
            if word != "move" and "wheel" not in word: d.lift()
            if word == "drag":
                if not left: raise Sorry("Where to? For example: press drag 10,10 300,200")
                to = point(left.pop(0), d); d.fake(HAND_DOWN, 1)
                for i in range(1, 13): d.to(x + (to[0] - x) * i // 12, y + (to[1] - y) * i // 12); d.rest(.02)
                d.fake(HAND_UP, 1)
            for _ in range({"move": 0, "drag": 0, "double": 2}.get(word, 1)): d.fake(HAND_DOWN, BUTTONS[word]); d.rest(.04); d.fake(HAND_UP, BUTTONS[word]); d.rest(.05)
        elif word == "type":
            if not left: raise Sorry("What? For example: press type \"hello there\"")
            d.front()
            for c in left.pop(0): keys([KEYS["enter"] if c == "\n" else KEYS["tab"] if c == "\t" else sym(c)], .01)
        elif word == "wait": d.rest(seconds(left.pop(0) if left else "1"))
        else:
            name, _, hold = word.partition(":") if len(word) > 1 else (word, "", ""); d.front(); keys([sym(n) for n in (name.split("+") if len(name) > 1 else [name])], seconds(hold) if hold else .04)


if __name__ == "__main__":
    try: said = main(sys.argv[1:])
    except Sorry as e: sys.exit(str(e))
    except (OSError, struct.error): sys.exit("The screen of this computer does not answer.")
    if said: print(said)
