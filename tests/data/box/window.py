"""A window that writes down what is pressed in it, until it is clicked with the right button. It borrows its X from the command that presses.

`window.py NAME X Y`, and after that perhaps the name of the window it is a dialog of, or `like-java`: then a tiny part of it hears the keys, which it wants to be asked about, and a hint hangs over it."""
import importlib.machinery, importlib.util, struct, sys
loader = importlib.machinery.SourceFileLoader("press", "/run/bin/press"); press = importlib.util.module_from_spec(importlib.util.spec_from_loader("press", loader)); loader.exec_module(press)
d = press.Display(":1"); me = d.base | 1; d.s.settimeout(25); name, x, y, *more = sys.argv[1:] or ("A window", 200, 100); java = more == ["like-java"]
def say(what, kind, size, data): d.tell(18, 0, struct.pack("<IIIBxxxI", me, what, kind, size, len(data) * 8 // size) + data + b"\0" * (-len(data) % 4))
d.tell(1, 0, struct.pack("<IIhhHHHHIIII", me, d.root, int(x), int(y), 400, 300, 0, 1, 0, 0x802, 0x2060C0, 0x4C if java else 0x4F))          # it wants to hear of keys, buttons and the pointer
say(39, 31, 8, name.encode("latin-1")); say(d.atom(b"_NET_WM_NAME"), d.atom(b"UTF8_STRING"), 8, name.encode()); say(67, 31, 8, name.encode()); d.tell(8, 0, struct.pack("<I", me))
if java:
    d.tell(1, 0, struct.pack("<IIhhHHHHIII", me + 1, me, -1, -1, 1, 1, 0, 1, 0, 0x800, 3)); d.tell(8, 0, struct.pack("<I", me + 1)); d.tell(42, 1, struct.pack("<II", me + 1, 0)); say(d.atom(b"WM_PROTOCOLS"), 4, 32, struct.pack("<I", d.atom(b"WM_TAKE_FOCUS")))
    d.tell(1, 0, struct.pack("<IIhhHHHHIIII", me + 2, d.root, int(x) + 50, int(y) + 200, 90, 20, 0, 1, 0, 0x202, 0xFFFFC0, 1)); d.tell(8, 0, struct.pack("<I", me + 2))
elif more: say(68, 33, 32, struct.pack("<I", next(w for w, *_ in d.windows() if d.title(w) == more[0])))
d.done(); print("open", flush=True)
said, moved = [], False; d.board(); f11, wish, full = d.where[press.KEYS["f11"]][0], d.atom(b"_NET_WM_STATE"), d.atom(b"_NET_WM_STATE_FULLSCREEN")
while True:
    e = d._get(32); kind, detail, (when,), (x, y), (state,) = e[0] & 127, e[1], struct.unpack_from("<I", e, 4), struct.unpack_from("<hh", e, 24), struct.unpack_from("<H", e, 28)
    if (kind, detail) == (2, f11): d.tell(25, 0, struct.pack("<IIBBHIIII12x", d.root, 0x180000, 33, 32, 0, me, wish, 2, full))          # it asks for the whole screen, or for its old place
    elif kind in (2, 3): said.append((kind, detail, when, state))
    elif kind == 4 and detail == 3: break
    elif kind in (4, 5): said.append((kind, detail, f"{x},{y}", moved)); moved = False
    elif kind == 6: moved = True
    elif kind == 33: d.tell(42, 1, struct.pack("<II", me + 1, 0))
d.board(); names = {}
for sym, (key, up) in d.where.items(): names.setdefault((key, up), sym)
for i in reversed(range(len(said) - 1)):          # a key that is held repeats itself, and says so by going up and down in the same moment
    if said[i][0] == 3 and said[i + 1][:3] == (2, *said[i][1:3]): del said[i:i + 2]
since, out = {}, []
for kind, a, b, c in said:
    if kind == 2: since[a] = b; sym = names.get((a, c & 1)) or names.get((a, 0)); out.append(("ctrl+" if c & 4 else "") + (next((k for k, v in press.KEYS.items() if v == sym), "") or chr(sym - 0x1000000 if sym > 0xFFFF else sym)))
    elif kind == 3 and b - since.get(a, b) > 500: out.append(f"(held {(b - since[a]) / 1000:.0f} s)")
    elif kind == 4: out.append(f"down {a} at {b}")
    elif kind == 5 and c: out.append(f"up at {b}")
print(" ".join(o for o in out if o != "shift"), flush=True)
