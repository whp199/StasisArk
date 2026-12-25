"""Her browser: a real Chrome in her box, read aloud in words that small models follow.

Chrome is steered over the line that started it, so nothing else can steer it. A page is read by a script in
a world of its own, which the page can neither see nor change: it writes down what a person would read, in
order, and gives a number to everything that can be used. The ship reads the web and does not write to it, so
forms that would be sent off are stopped here. Everything a page says is a stranger's word.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
import logging
import os
import re
import shlex
import shutil
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable
from urllib.parse import quote, unquote, urlsplit

from . import words
from .boxd import PIECE, hear

log = logging.getLogger("ark.browser")

WIDTH, HEIGHT = 1280, 800
WINDOW = 6000                           # letters of a page shown at once
STILL = 300                             # milliseconds without anything new until a page counts as settled
NAP = 600                               # seconds without use until the browser goes to sleep
FRAMES = 12                             # pictures a second for somebody who watches
MOST_NOTES = 60                         # notes kept for one step; a page that loops forms or alerts cannot grow the list past this
LARGEST = 64 << 20                      # of one message from Chrome
CHROMES = ("/opt/google/chrome/chrome", "/opt/google/chrome-beta/chrome", "/usr/lib/chromium/chromium", "/usr/lib64/chromium/chromium", "/usr/lib/chromium/chrome",
           "/usr/lib64/chromium-browser/chromium-browser", "/usr/lib64/chromium-browser/chrome", "/usr/lib/chromium-browser/chromium-browser", "/usr/bin/chromium")
HOUSEKEEPING = "update.googleapis.com;clients2.google.com;clientservices.googleapis.com;optimizationguide-pa.googleapis.com;*.gvt1.com"         # Chrome's own errands. It is told to reach these without the ship's door, and there is no other way out
SWITCHES = f"""--remote-debugging-pipe --no-first-run --no-default-browser-check --kiosk --window-position=0,0 --window-size={WIDTH},{HEIGHT} --password-store=basic
--proxy-server=http://127.0.0.1:3128 --proxy-bypass-list={HOUSEKEEPING} --enable-unsafe-swiftshader --mute-audio --autoplay-policy=document-user-activation-required --disk-cache-size=150000000
--disable-site-isolation-trials --renderer-process-limit=4 --disable-back-forward-cache --disable-renderer-backgrounding --disable-hang-monitor
--disable-background-networking --disable-component-update --disable-component-extensions-with-background-pages --disable-default-apps --disable-domain-reliability --disable-extensions --disable-sync
--disable-field-trial-config --disable-breakpad --metrics-recording-only --no-pings --disable-search-engine-choice-screen --hide-crash-restore-bubble --disable-print-preview --noerrdialogs
--disable-notifications --deny-permission-prompts --propagate-iph-for-testing
--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication,NetworkTimeServiceQuerying,SafeBrowsingHashPrefixRealTimeLookups,PreconnectToSearch,AimEnabled""".split()

PREFERENCES = {"plugins": {"always_open_pdf_externally": True}, "net": {"network_prediction_options": 2}, "browser": {"enable_spellchecking": False}, "spellcheck": {"dictionaries": []}}       # a PDF is a file; nothing is fetched on a guess, and no dictionary either
UNSENT = "The ship does not send forms out, so this one was not sent."
HUMAN = "This site wants proof that a person is there. That is not something to get around: leave it be, and look for the same thing somewhere else."
KEYS = {"Enter": 13, "Tab": 9, "Backspace": 8, "Escape": 27, " ": 32, "PageUp": 33, "PageDown": 34, "End": 35, "Home": 36, "ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40, "Delete": 46, "Shift": 16, "Control": 17, "Alt": 18}


class ComputerError(OSError):
    """Something about her computer, as a sentence she or the captain can read."""


@dataclass(slots=True)
class Page:
    url: str
    title: str
    text: str
    more: bool                          # the text goes on
    shot: bytes | None
    note: str = ""
    quotes: bool = False                # the note repeats words of the page, so it is not the ship's alone


class _Gone(Exception): """Chrome is not there any more."""
class _No(Exception): """Chrome did not do it, usually because the page changed underneath."""


def chrome() -> str | None: return next((c for c in CHROMES if os.access(c, os.X_OK)), None)


class _Wire:
    """Chrome's remote control: JSON, with a zero byte after each message."""

    def __init__(self, reader, writer, on_event: Callable[[str, dict, str], None], on_end: Callable[[], None]):
        self.reader, self.writer, self.on_event, self.on_end = reader, writer, on_event, on_end
        self.waiting: dict[int, asyncio.Future] = {}
        self.count, self.open = 0, True
        self.task = asyncio.create_task(self._listen())

    async def send(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 15) -> dict:
        if not self.open: raise _Gone
        self.count += 1; n = self.count
        answer = self.waiting[n] = asyncio.get_running_loop().create_future()
        self.writer.write(json.dumps({"id": n, "method": method, "params": params or {}, **({"sessionId": session} if session else {})}).encode() + b"\0")
        try: return await asyncio.wait_for(answer, timeout)
        except TimeoutError: raise _No(f"{method} took too long") from None
        finally: self.waiting.pop(n, None)

    async def _listen(self) -> None:
        held = bytearray()
        try:
            while data := await self.reader.read(PIECE):
                looked = len(held); held += data
                while (end := held.find(0, looked)) >= 0:
                    message = json.loads(held[:end]); del held[:end + 1]; looked = 0
                    self._heard(message)
                if len(held) > LARGEST: break
        except (OSError, ValueError, RecursionError) as e: log.warning("the line to a browser broke: %r", e)
        finally: self.close()

    def _heard(self, m: dict) -> None:
        if (f := self.waiting.get(m.get("id"))) and not f.done():
            if "error" in m: f.set_exception(_No(str(m["error"].get("message"))[:300]))
            else: f.set_result(m.get("result") or {})
        elif "method" in m:
            try: self.on_event(m["method"], m.get("params") or {}, m.get("sessionId", ""))
            except Exception: log.exception("%s could not be handled", m["method"])

    def close(self) -> None:
        if not self.open: return
        self.open = False; self.writer.close(); self.task.cancel()
        for f in self.waiting.values(): f.done() or f.set_exception(_Gone())
        self.on_end()


class Browser:
    """One tab. Every call gives back the page as it is afterwards."""

    def __init__(self, computer):
        self.computer = computer
        self.current: tuple[str, str] | None = None
        self.awake = False
        self._lock = asyncio.Lock()
        self._watchers: dict[object, Callable[[bytes], None]] = {}
        self._errors: list[str] = []
        self._tasks: set[asyncio.Task] = set()
        self._used = self._hand = 0.0
        self._places: dict[str, int] = {}                       # how far she had read, by address
        self._start_afresh()

    def _start_afresh(self) -> None:
        self._wire: _Wire | None = None
        self._session = self._main = ""
        self._moving, self._ready, self._loaded = asyncio.Event(), asyncio.Event(), asyncio.Event()
        self._notes: list[str] = []; self._quotes = False
        self._said: list[tuple[str, int, int]] = []             # the lines of the page: text, which place in the page, which frame
        self._text, self._at, self._document, self._address = "", 0, "", ""
        self._frames: list[str] = []                            # frames from elsewhere that were read too
        self._fetching: set[str] = set()                        # what the page is waiting for
        self._windows: dict[str, asyncio.Future] = {}           # new windows, held at the door until it is clear where they want to go
        self._popup, self._missed, self._picture, self._casting, self._beat, self._held = "", "", b"", False, 0.0, False

    # ---- what she can do ----
    async def open(self, url: str) -> Page:
        url = url.strip()
        if not re.match(r"[a-z][a-z0-9+.-]*:", url, re.I) or re.match(r"[\w.-]+:\d+(/|$)", url): url = ("http://" if _here("http://" + url) else "https://") + url
        if not re.match(r"(https?|file):", url, re.I): return Page(url, "", "", False, None, "The browser opens addresses that begin with http or https, and files on the cabin's computer.")
        if not url.lower().startswith("file:") and not re.fullmatch(r"\S+", _host(url)): return Page(url, "", "", False, None, "That is not an address. One looks like this: https://en.wikipedia.org/wiki/Lemon")
        return await self._do(lambda: self._open(url), fresh=True)

    async def open_file(self, path: str) -> Page: return await self.open("file://" + quote(self.computer.path(path)))
    async def click(self, ref: int) -> Page: return await self._do(lambda: self._click(ref))
    async def type(self, ref: int, text: str, enter: bool = False) -> Page: return await self._do(lambda: self._type(ref, text, enter))
    async def scroll(self, to: str = "down") -> Page: return await self._do(lambda: self._scroll(to))
    async def back(self) -> Page: return await self._do(self._back)
    async def read(self, start: int = 0, limit: int = WINDOW) -> Page: return await self._do(lambda: self._page(start, limit))
    async def errors(self) -> list[str]: return list(self._errors)

    async def shot(self, full: bool = False) -> bytes:
        async with self._lock:
            self._used = time.monotonic()
            try:
                if not self.awake: await self._wake(); await (self._open(self.current[0]) if self.current else asyncio.sleep(0))
                return await self._shoot(full)
            except (_Gone, _No) as e: raise ComputerError("The browser could not take a picture just now. Try again in a moment.") from e

    async def _do(self, act: Callable[[], Awaitable[Page]], fresh: bool = False) -> Page:
        """One thing at a time, with Chrome awake and somebody to say so when it is not."""
        async with self._lock:
            self._used = time.monotonic(); self._notes = []; self._quotes = False; self._hand = 0.0          # from here on it is her hand, not the captain's
            if not self.current and not fresh: return Page("", "", "", False, None, "Nothing is open in the browser yet. Open an address first.")
            try:
                if not self.awake:
                    await self._wake()
                    if not fresh: self._notes.append("The browser had gone to sleep, so the page was opened again. The numbers are new."); return await self._open(self.current[0])
                return await act()
            except _Gone: note = "The browser stopped in the middle of that. It starts afresh the next time it is used."
            except _No:
                log.info("a page did not answer"); note = "The page did not answer. Try again, or open another one."
                if self._wire and not await self._try("Runtime.evaluate", {"expression": "1"}):         # a script in it never ends. It would hold up every page after it, too
                    self._notes = []; note = "A script that never ends held up the browser, so it was closed. It starts afresh the next time it is used."
                    if self._wire: self._wire.close()
            finally: self._used = time.monotonic()
            return Page(*(self.current or ("", "")), "", False, None, " ".join([*self._notes, note]))

    async def _open(self, url: str) -> Page:
        self._still()
        try: r = await self._send("Page.navigate", {"url": url}, timeout=30)
        except _No:
            await self._try("Page.stopLoading")
            return Page(url, "", "", False, None, f"{_site(url)} takes too long to answer.")
        if trouble := r.get("errorText"):
            if trouble == "net::ERR_ABORTED": await asyncio.sleep(.1)           # it was a file, or a form, and the reason is on its way
            return Page(url, "", "", False, None, " ".join(self._notes) or (self._trouble(url, trouble) if trouble != "net::ERR_ABORTED" else "There was nothing to show at that address."))
        await self._settle()
        if not await self._try("Runtime.evaluate", {"expression": "1"}): raise _No("a script in it never ends")
        await self._try_ark("hush()")
        return await self._arrived(await self._read())

    async def _arrived(self, r: dict) -> Page:
        """A new page from its top, or from the place its address points to."""
        return await self._page(self._offset(r["aim"] or ("#" in r["url"] and await self._try_ark("seen()")) or None, 0), read=r)

    async def _click(self, ref: int) -> Page:
        what = await self._find(ref)
        if isinstance(what, Page): return what
        frame, about = what
        if about["kind"] == "more": await self._ark(f"unfold({ref})", frame); return await self._after(ref, about["place"])
        if about["kind"] == "choose": self._quotes = True; return await self._page(self._at, note=f"[{ref}] is a list to choose from: {about['choices']}. Type the one you want into it.")
        if about["kind"] == "file": return await self._page(self._at, note="The ship does not send files out.")
        async with self._listening():
            await self._press(ref, frame)
            await self._settle()
        return await self._after(ref)

    async def _type(self, ref: int, text: str, enter: bool) -> Page:
        what = await self._find(ref)
        if isinstance(what, Page): return what
        frame, _ = what
        async with self._listening():
            done = await self._ark(f"fill({ref}, {json.dumps(text)})", frame)
            if done.get("no"): self._quotes = True; return await self._page(self._at, note=done["no"])
            if done.get("keys"):                                                # an ordinary box: type as fingers do, so the page notices
                if text[:-1]: await self._send("Input.insertText", {"text": text[:-1]})
                await self._stroke(text[-1:] or "Backspace")
            if enter: await self._stroke("Enter")
            await self._settle()
        return await self._after(ref)

    async def _scroll(self, to: str) -> Page:
        await self._read()
        length = len(self._text)
        at = {"down": self._at + len(self._window(self._at, WINDOW)[0]) + 1, "up": max(0, self._at - WINDOW), "top": 0, "bottom": max(0, length - WINDOW)}.get(to)
        if at is None: return await self._page(self._at, note="It scrolls down, up, top or bottom.")
        if at < length:
            if at and self._text[at - 1] != "\n": at = self._text.find("\n", at) + 1 or at         # begin with a whole line
            place = self._place(at)
            await self._ark(f"show({place})" if at else "top()")
            await self._ark(f"quiet({STILL}, 1500)", timeout=5)                    # some pages only fill in what is being looked at
            r = await self._read()
            return await self._page(self._offset(place, at), read=r)
        before = {t for t, _, _ in self._said}
        async with self._listening(): await self._ark("bottom()"); await self._settle(STILL + 200)
        r = await self._read()                                                  # the end, unless the page has grown. It may have grown in the middle, so look for the longest piece that is new
        pieces: list[list[int]] = [[]]
        for i, (text, _, _) in enumerate(self._said):
            if text not in before: pieces[-1].append(i)
            elif text and pieces[-1]: pieces.append([])
        most = max(pieces, key=lambda piece: sum(len(self._said[i][0]) for i in piece))
        if sum(len(self._said[i][0]) for i in most) < 60: return await self._page(self._at, note="This is the end of the page.", read=r)
        return await self._page(self._start_of(most[0]), read=r)

    async def _back(self) -> Page:
        past = await self._send("Page.getNavigationHistory")
        before = [e for e in past["entries"][:past["currentIndex"]] if e["url"] != "about:blank"]
        if not before: return await self._page(self._at, note="There is no page before this one.")
        self._still()
        await self._send("Page.navigateToHistoryEntry", {"entryId": before[-1]["id"]})
        await _wait(self._moving, 1)
        await self._settle()
        r = await self._read()
        return await self._page(self._text.rfind("\n", 0, self._places.get(r["url"], 0)) + 1, read=r)

    # ---- the captain looks over her shoulder ----
    def watch(self, fn: Callable[[bytes], None]) -> Callable[[], None]:
        """Pictures as they change, for as long as somebody looks. Does not wake a sleeping browser."""
        key = object(); self._watchers[key] = fn
        if self.awake: self._later(self._cast())

        def stop() -> None:
            self._watchers.pop(key, None)
            if self._watchers: return
            self._picture = b""                                                 # by the next time it would be an old one
            if self._casting and self.awake: self._casting = False; self._tell("Page.stopScreencast")
        return stop

    async def pointer(self, kind: str, x: float, y: float, dy: float = 0) -> None:
        """The captain's own hand on her mouse. x and y go from 0 to 1."""
        if not self.awake: return
        self._used = self._hand = time.monotonic()
        if kind in ("down", "up"): self._held = kind == "down"
        at = {"x": round(max(0, min(1, x)) * (WIDTH - 1)), "y": round(max(0, min(1, y)) * (HEIGHT - 1))}
        for type_ in {"move": ["mouseMoved"], "down": ["mousePressed"], "up": ["mouseReleased"], "click": ["mouseMoved", "mousePressed", "mouseReleased"], "wheel": ["mouseWheel"]}.get(kind, []):
            more = {"deltaX": 0, "deltaY": dy} if kind == "wheel" else {"button": "left", "clickCount": 1} if type_ != "mouseMoved" else {"button": "left", "buttons": 1} if self._held else {}
            await self._try("Input.dispatchMouseEvent", {"type": type_, **at, **more})

    async def key(self, text: str = "", key: str = "") -> None:
        if not self.awake: return
        self._used = self._hand = time.monotonic()
        with contextlib.suppress(_No, _Gone):
            if key or len(text) == 1: await self._stroke(key or text)
            elif text: await self._send("Input.insertText", {"text": text[:5000]})

    async def _cast(self) -> None:
        if self._picture or not self._casting:
            with contextlib.suppress(_No, _Gone): self._show(self._picture or await self._shoot())
        if not self._casting and self._watchers:
            self._casting = True
            await self._try("Page.startScreencast", {"format": "jpeg", "quality": 60, "maxWidth": WIDTH, "maxHeight": HEIGHT})

    def _show(self, picture: bytes) -> None:
        self._picture = picture
        for fn in list(self._watchers.values()):
            try: fn(picture)
            except Exception: log.exception("somebody who watches had trouble")

    # ---- waking and sleeping ----
    async def _wake(self) -> None:
        if not (exe := chrome()): raise ComputerError("There is no Chrome or Chromium on this machine, so the browser cannot open. The captain can install one.")
        self._start_afresh()
        profile = "/tmp/browser"                               # in memory: where she has been, what she typed and what she saw there is written on no disk
        await self.computer.write(f"{profile}/Default/Preferences", json.dumps(PREFERENCES).encode())
        reader, writer = await self.computer.call(do="browser", argv=[exe, f"--user-data-dir={profile}", *SWITCHES, "about:blank"], profile=profile)
        try:
            async with asyncio.timeout(25):
                kind, data = await hear(reader)
                if kind != b"J": raise ComputerError(f"The browser did not start: {str(json.loads(data).get('text'))[:200]}")
                self._wire = _Wire(reader, writer, self._event, self._off)
                self._main = next(t["targetId"] for t in (await self._wire.send("Target.getTargets", timeout=20))["targetInfos"] if t["type"] == "page")
                self._session = (await self._wire.send("Target.attachToTarget", {"targetId": self._main, "flatten": True}))["sessionId"]
                await asyncio.gather(*(self._send(m, p) for m, p in (("Page.enable", {}), ("Page.bringToFront", {}), ("Runtime.enable", {}), ("Log.enable", {}), ("Page.setInterceptFileChooserDialog", {"enabled": True}),
                    ("Fetch.enable", {"patterns": [{"urlPattern": "*", "resourceType": "Document"}], "handleAuthRequests": True}), ("Page.addScriptToEvaluateOnNewDocument", {"source": "window.print = () => {}"}))),
                    self._wire.send("Target.setDiscoverTargets", {"discover": True}),
                    self._wire.send("Target.setAutoAttach", {"autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True, "filter": [{"type": "page"}]}), self._wire.send("Browser.setDownloadBehavior", {"behavior": "deny", "eventsEnabled": True}))
        except BaseException as e:                                              # also when she is stopped while it starts: no Chrome may be left behind
            if self._wire: self._wire.close()
            writer.close()
            if not isinstance(e, (_Gone, _No, EOFError, TimeoutError, StopIteration, ValueError, KeyError)): raise
            log.warning("%s's browser did not start: %r", self.computer.who, e)
            raise ComputerError("The browser did not start. Try again in a moment. If it happens again, the reason stands in /tmp/browser.log on the cabin's computer.") from None
        self.awake, self._used = True, time.monotonic()
        self._later(self._doze(self._wire))
        if self._watchers: self._later(self._cast())

    async def _doze(self, wire: _Wire) -> None:
        while self.awake and self._wire is wire:
            left = self._used + NAP - time.monotonic()
            if left <= 0 and not self._watchers and not self._lock.locked(): return await self.close()
            await asyncio.sleep(max(1, left))

    async def close(self) -> None:
        """Ask it to close, so it can put its things away. The line goes either way, and Chrome with it."""
        if not (wire := self._wire): return
        with contextlib.suppress(_Gone, _No): await wire.send("Browser.close", timeout=1.5)
        with contextlib.suppress(TimeoutError, asyncio.CancelledError): await asyncio.wait_for(asyncio.shield(wire.task), 1.5)
        wire.close()

    def _off(self) -> None: self.awake, self._casting, self._wire = False, False, None

    # ---- talking to Chrome ----
    async def _send(self, method: str, params: dict | None = None, timeout: float = 15, session: str | None = None) -> dict:
        if not self._wire: raise _Gone
        return await self._wire.send(method, params, self._session if session is None else session, timeout)

    async def _try(self, method: str, params: dict | None = None, session: str | None = None) -> dict:
        try: return await self._send(method, params, 5, session)
        except (_Gone, _No) as e: log.debug("%s: %r", method, e); return {}

    def _tell(self, method: str, params: dict | None = None, session: str | None = None) -> None: self._later(self._try(method, params, session))
    def _later(self, job) -> None: t = asyncio.create_task(job); self._tasks.add(t); t.add_done_callback(self._tasks.discard)

    def _say(self, note: str) -> None:
        """Remember a note, unless a looping page has already said more than enough."""
        if len(self._notes) < MOST_NOTES: self._notes.append(note)

    async def _ark(self, call: str, frame: str = "", timeout: float = 10) -> Any:
        """Ask our reader inside the page."""
        world = (await self._send("Page.createIsolatedWorld", {"frameId": frame or self._main, "worldName": "ark"}))["executionContextId"]
        r = await self._send("Runtime.evaluate", {"expression": f"{READER}\nark.{call}", "contextId": world, "returnByValue": True, "awaitPromise": True}, timeout)
        if "exceptionDetails" in r: raise _No(f"{call[:60]}: {str(r['exceptionDetails'].get('exception', {}).get('description'))[:300]}")
        return r["result"].get("value")

    async def _try_ark(self, call: str, frame: str = "", timeout: float = 5) -> Any:
        try: return await self._ark(call, frame, timeout)
        except _No as e: log.debug("%s", e); return None

    # ---- waiting until a page has settled ----
    def _still(self) -> None: self._moving.clear(); self._fetching.clear(); self._popup = ""; self._began = time.time()

    @contextlib.asynccontextmanager
    async def _listening(self):
        """While she does something, notice what the page asks its server for. Not all the time, because it is a lot of talk."""
        self._still(); await self._try("Network.enable", {"maxTotalBufferSize": 0, "maxResourceBufferSize": 0})
        try: yield
        finally: self._tell("Network.disable")

    def _door(self) -> str:
        """What the ship's door said since she began this."""
        return self.computer.egress.why(self.computer.who, self._began) if self.computer.egress else "This computer has no network cable."

    async def _settle(self, still: int = 0) -> None:
        """Wait for the page, and for the scripts that fill it: until nothing new has come for a moment and nothing is on its way."""
        until = time.monotonic() + 25
        while time.monotonic() < until:
            if self._popup: url, self._popup = self._popup, ""; await self._try("Page.navigate", {"url": url})
            if not await _wait(self._ready, 15): self._notes.append("The page is still loading. This is what there is so far."); return
            await _wait(self._loaded, 3)
            self._moving.clear()
            calm, moving = asyncio.ensure_future(self._try_ark(f"quiet({still or STILL}, 2500)", timeout=6)), asyncio.ensure_future(self._moving.wait())
            try: await asyncio.wait({calm, moving}, return_when=asyncio.FIRST_COMPLETED)
            finally: calm.cancel(); moving.cancel()
            if not self._moving.is_set() and not self._fetching: return
            if not self._moving.is_set(): until = min(until, time.monotonic() + 3)              # it asked its server for something: a little longer

    # ---- reading ----
    async def _read(self) -> dict:
        """Everything on the page, as numbered lines."""
        for attempt in range(3):                                                # the page may move on while we read it
            try: r = await self._ark("read()"); break
            except _No:
                if attempt == 2: raise
                await asyncio.sleep(.2); await _wait(self._ready, 8)
        said, self._frames = [], []
        for text, place, frame in r["lines"]:
            if not frame: said.append((text, place, 0)); continue
            if len(self._frames) < 3 and (inner := await self._elsewhere(frame)): said += inner
        self._said = said
        self._text = "\n".join(t for t, _, _ in said)
        self._document, self._address = r["id"], r["url"]
        if r["url"].startswith("chrome-error:"): r["text"] = self._text
        else: self.current = (r["url"], r["title"])
        return r

    async def _elsewhere(self, holder: int) -> list[tuple[str, int, int]]:
        """A frame that belongs to another site. Cookie questions often live in one."""
        try:
            world = (await self._send("Page.createIsolatedWorld", {"frameId": self._main, "worldName": "ark"}))["executionContextId"]
            element = (await self._send("Runtime.evaluate", {"expression": f"ark.spot({holder})", "contextId": world}))["result"]["objectId"]
            frame = (await self._send("DOM.describeNode", {"objectId": element}))["node"]["frameId"]
            r = await self._ark(f"read({(len(self._frames) + 1) * 10000})", frame, 4)
        except (_No, KeyError): return []
        self._frames.append(frame)
        return [(t, place, len(self._frames)) for t, place, inner in r["lines"] if not inner]

    async def _page(self, at: int = 0, limit: int = WINDOW, note: str = "", read: dict | None = None) -> Page:
        r = read or await self._read()
        if note: self._notes.append(note)
        if r["url"].startswith("chrome-error:"):
            wanted = self._missed or r["url"]
            return Page(wanted, "", "", False, None, " ".join([*self._notes, self._trouble(wanted, (re.search(r"\b(ERR|DNS)_\w+", r["text"]) or [""])[0])]))
        if r["status"] in (403, 502, 503) and self._text.strip() == self._door(): return Page(r["url"], "", "", False, None, self._door())
        if r["human"]: self._notes.append(HUMAN)
        elif r["status"] >= 400: self._notes.append(f"The site answered with an error ({r['status']}{': there is no such page' if r['status'] in (404, 410) else ': it does not let the ship in' if r['status'] in (401, 403, 429) else ''}).")
        elif not self._text.strip() and not self._notes: self._notes.append("There is nothing to read on this page. A picture of it may say more.")
        text, more = self._window(at, limit)
        self._places.pop(r["url"], None); self._places[r["url"]] = self._at
        if len(self._places) > 100: del self._places[next(iter(self._places))]
        shot = None
        with contextlib.suppress(_No, _Gone): shot = await self._shoot(timeout=3)
        return Page(r["url"], r["title"], text, more, shot, " ".join(dict.fromkeys(self._notes)), self._quotes)

    async def _after(self, ref: int, place: int | None = None) -> Page:
        """What there is to see after she used something: a new page, or else the part that changed."""
        before, document, url = [t for t, _, _ in self._said], self._document, self._address
        near = next((i for i, t in enumerate(before) if re.search(rf"\[{ref}[ \]]", t)), 0)
        r = await self._read()
        if r["id"] != document or r["url"].partition("#")[0] != url.partition("#")[0]: return await self._arrived(r)
        if place is not None: return await self._page(self._offset(place, self._at), read=r)
        if (new := self._news(before, near)) is not None: return await self._page(self._start_of(max(0, new - 1)), read=r)
        if r["url"] != url: return await self._arrived(r)                       # a jump within the page
        return await self._page(self._at, note="" if self._notes or len(before) != len(self._said) else "Nothing on the page changed.", read=r)

    def _window(self, at: int, limit: int) -> tuple[str, bool]:
        """A piece of the text that ends at the end of a line, or at least of a sentence."""
        text = self._text; at = max(0, min(at, len(text))); end = at + max(200, limit)
        if end < len(text):
            half = at + limit // 2
            end = next((e for e in (text.rfind("\n", half, end), text.rfind(". ", half, end) + 1, text.rfind(" ", half, end)) if e > half), end)
        self._at = at
        return text[at:end].strip("\n"), bool(text[end:].strip())

    def _news(self, before: list[str], near: int = 0) -> int | None:
        """The first line that was not there before: in front of the page, or from the thing she used onwards, or anywhere. Some pages tick by themselves."""
        old = set(before); new = [i for i, (t, _, _) in enumerate(self._said) if t.strip() and t not in old]
        if not new or self._said[new[0]][0].startswith("(In front of"): return new[0] if new else None
        return next((i for i in new if i >= near), new[0])

    def _start_of(self, line: int) -> int: return sum(len(t) + 1 for t, _, _ in self._said[:line])

    def _place(self, at: int) -> int:
        """The element where this part of the text stands."""
        for text, place, frame in self._said:
            if at < len(text) + 1 and place and not frame: return place
            at -= len(text) + 1
        return 0

    def _offset(self, place: int | None, otherwise: int) -> int:
        return next((self._start_of(i) for i, (_, p, f) in enumerate(self._said) if place and p == place and not f), otherwise)

    async def _shoot(self, full: bool = False, timeout: float = 8) -> bytes:
        how: dict[str, Any] = {"format": "jpeg", "quality": 80, "optimizeForSpeed": True}
        if full:
            size = (await self._send("Page.getLayoutMetrics"))["cssContentSize"]
            how |= {"captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": WIDTH, "height": max(HEIGHT, min(8000, size["height"])), "scale": 1}}
        return base64.b64decode((await self._send("Page.captureScreenshot", how, timeout))["data"])

    # ---- using ----
    async def _find(self, ref: int) -> Page | tuple[str, dict]:
        """Which frame a number is in and what it stands for, or the page again when the number is no good."""
        frame = self._frames[ref // 10000 - 1] if 0 < ref // 10000 <= len(self._frames) else ""
        document = self._document
        if document and document != await self._ark("id"): return await self._page(note="The page has changed in the meantime. This is how it looks now, with new numbers.")
        if not document: return await self._page(note="Read the page first; these are the numbers.")
        about = await self._try_ark(f"about({int(ref)})", frame)
        if not about: return await self._page(self._at, note=f"There is no number {ref} here now. These are the numbers.")
        return frame, about

    async def _press(self, ref: int, frame: str) -> None:
        """A real click in the middle of it. When something lies on top, the page is told that it was clicked."""
        try:
            world = (await self._send("Page.createIsolatedWorld", {"frameId": frame or self._main, "worldName": "ark"}))["executionContextId"]
            element = (await self._send("Runtime.evaluate", {"expression": f"ark.get({ref})", "contextId": world}))["result"]["objectId"]
            await self._send("DOM.scrollIntoViewIfNeeded", {"objectId": element})
            quads = (await self._send("DOM.getContentQuads", {"objectId": element}))["quads"]
            x, y = next((sum(q[::2]) / 4, sum(q[1::2]) / 4) for q in quads if abs(q[2] - q[0]) >= 2 and abs(q[5] - q[1]) >= 2 and 0 <= sum(q[::2]) / 4 < WIDTH and 0 <= sum(q[1::2]) / 4 < HEIGHT)
            if not frame and not await self._ark(f"free({ref}, {x}, {y})"): raise _No("something is on top of it")
        except (_No, KeyError, StopIteration): await self._ark(f"get({ref}).click()", frame); return
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            await self._send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **({} if kind == "mouseMoved" else {"button": "left", "clickCount": 1})})

    async def _stroke(self, key: str) -> None:
        letter = len(key) == 1
        text = {"Enter": "\r", "Tab": ""}.get(key, key if letter else "")
        about = {"key": key, "code": f"Key{key.upper()}" if key.isascii() and key.isalpha() and letter else f"Digit{key}" if key.isdigit() else "Space" if key == " " else "" if letter else key,
                 "windowsVirtualKeyCode": KEYS.get(key) or (ord(key.upper()) if letter and key.isascii() and key.isalnum() else 0)}
        await self._send("Input.dispatchKeyEvent", {"type": "keyDown" if text else "rawKeyDown", **about, **({"text": text} if text else {})})
        await self._send("Input.dispatchKeyEvent", {"type": "keyUp", **about})

    # ---- what Chrome tells us ----
    def _event(self, method: str, p: dict, session: str) -> None:
        if session and session != self._session:
            if method == "Fetch.requestPaused" and (going := self._windows.get(session)) and not going.done(): going.set_result(p["request"])
        elif handle := getattr(self, "_on_" + method.replace(".", "_"), None): handle(p)

    def _on_Page_frameStartedLoading(self, p) -> None:
        if p["frameId"] == self._main: self._ready.clear(); self._loaded.clear(); self._moving.set()

    def _on_Page_frameStoppedLoading(self, p) -> None:
        if p["frameId"] == self._main: self._ready.set(); self._loaded.set()

    def _on_Page_domContentEventFired(self, p) -> None: self._ready.set()
    def _on_Page_loadEventFired(self, p) -> None: self._ready.set(); self._loaded.set()

    def _on_Page_frameNavigated(self, p) -> None:
        if p["frame"].get("parentId"): return
        self._missed = p["frame"].get("unreachableUrl", "")

    def _on_Network_requestWillBeSent(self, p) -> None:
        if p.get("type") in ("XHR", "Fetch", "Script"): self._fetching.add(p["requestId"])

    def _on_Network_loadingFinished(self, p) -> None: self._fetching.discard(p["requestId"])
    def _on_Network_loadingFailed(self, p) -> None: self._fetching.discard(p["requestId"])

    def _on_Target_targetInfoChanged(self, p) -> None:
        t = p["targetInfo"]
        if t["targetId"] == self._main and t["url"] and not t["url"].startswith(("about:blank", "chrome-error:")): self.current = (t["url"], t["title"])

    def _on_Page_windowOpen(self, p) -> None:
        self._moving.set()
        if p["url"].startswith("file:") and self._address.startswith("file:"): self._instead(p["url"])

    def _on_Target_attachedToTarget(self, p) -> None:
        if (target := p["targetInfo"]["targetId"]) != self._main: self._fetching.add(target); self._later(self._usher(p["sessionId"], target))

    def _instead(self, url: str) -> None:
        """Go there in this tab: as part of what she is doing, or at once when it was the captain's own click."""
        if self._lock.locked(): self._popup = url
        else: self._tell("Page.navigate", {"url": url})

    async def _usher(self, session: str, target: str) -> None:
        """There is one tab. A new window starts frozen: see what it asks for first, close it before that leaves, and go there in this tab."""
        going = self._windows[session] = asyncio.get_running_loop().create_future()
        with contextlib.suppress(TimeoutError, _No, _Gone):
            await self._send("Fetch.enable", {}, 3, session)
            self._tell("Runtime.runIfWaitingForDebugger", session=session)              # answers only when the window has gone where it wants
            wanted = await asyncio.wait_for(going, 1.5)
            if wanted["method"] != "GET": self._say(UNSENT)
            elif wanted["url"].startswith("http"): self._instead(wanted["url"])
        self._windows.pop(session, None); self._fetching.discard(target); self._moving.set()
        await self._try("Target.closeTarget", {"targetId": target}, "")

    def _on_Fetch_requestPaused(self, p) -> None:
        """Only pages come by here. Reading is fine; sending a form is not, unless it stays on her own computer or the captain does it."""
        r, id = p["request"], {"requestId": p["requestId"]}
        if r["method"] in ("GET", "HEAD") or _here(r["url"]) or time.monotonic() - self._hand < 20: return self._tell("Fetch.continueRequest", id)
        self._say(UNSENT)
        self._tell("Fetch.failRequest", {**id, "errorReason": "Aborted"})

    def _on_Fetch_authRequired(self, p) -> None:
        self._say("The site asks for a name and a password, which the ship does not have.")
        self._tell("Fetch.continueWithAuth", {"requestId": p["requestId"], "authChallengeResponse": {"response": "CancelAuth"}})

    def _on_Browser_downloadWillBegin(self, p) -> None:
        name, url = re.sub(r"[^\w. -]", "_", p.get("suggestedFilename") or "file"), p["url"]
        pdf, local = name.lower().endswith(".pdf") and shutil.which("pdftotext", path="/usr/bin"), url.startswith("file:")
        file = shlex.quote(unquote(urlsplit(url).path) if local else name)
        fetch = "" if local else f"curl -sSLo {file} {shlex.quote(url)}"
        how = " && ".join(x for x in (fetch, f"pdftotext -layout {file} -" if pdf else "") if x) if url.startswith(("http", "file:")) and len(url) < 2000 else ""
        self._say(f"That is a file ({name}), and the browser only shows pages." + (f" In the shell: `{how}`" if how else "")); self._moving.set()

    def _on_Page_fileChooserOpened(self, p) -> None: self._say("The ship does not send files out.")

    def _on_Page_javascriptDialogOpening(self, p) -> None:
        leaving = p["type"] == "beforeunload"
        if not leaving: self._quotes = True; self._say(f"The page {'said' if p['type'] == 'alert' else 'asked, and got no for an answer'}: \"{words.quoted(p['message'])[:300]}\"")
        self._tell("Page.handleJavaScriptDialog", {"accept": leaving})

    def _on_Page_screencastFrame(self, p) -> None:
        picture = base64.b64decode(p["data"]); same = picture == self._picture             # some pages redraw all the time and nothing changes
        if self._watchers and not same: self._show(picture)
        loop = asyncio.get_running_loop(); self._beat = max(loop.time(), self._beat + (.5 if same else 1 / FRAMES))          # Chrome waits for a nod before it sends more
        loop.call_at(self._beat, lambda: self.awake and self._tell("Page.screencastFrameAck", {"sessionId": p["sessionId"]}))

    def _on_Inspector_targetCrashed(self, p) -> None:
        if self._wire: self._wire.close()

    def _on_Runtime_executionContextsCleared(self, p) -> None: self._errors = []

    def _on_Runtime_exceptionThrown(self, p) -> None:
        d = p["exceptionDetails"]
        self._complain((d.get("exception") or {}).get("description", "").split("\n    at ")[0] or d.get("text", ""), d.get("url"), d.get("lineNumber"))

    def _on_Runtime_consoleAPICalled(self, p) -> None:
        if p["type"] in ("error", "assert"): self._complain(" ".join(str(a.get("value", a.get("description", ""))) for a in p["args"]))

    def _on_Log_entryAdded(self, p) -> None:
        e = p["entry"]
        if e["level"] == "error" and "favicon" not in e.get("url", ""): self._complain(e["text"], e.get("url"), e.get("lineNumber"))

    def _complain(self, what: str, url: str | None = None, line: int | None = None) -> None:
        file = (url or "").rpartition("/")[2].partition("?")[0]
        if what and len(self._errors) < 50: self._errors.append(what.strip()[:500] + (f" ({file}{f', line {line + 1}' if line is not None else ''})" if file else ""))

    def _trouble(self, url: str, code: str) -> str:
        """Why a page did not open, in words."""
        code, site = code.removeprefix("net::"), _site(url)
        if "TUNNEL" in code or "PROXY" in code:
            return self._door() or f"{site} does not answer."
        if "FILE_NOT_FOUND" in code: return f"There is no file {urlsplit(url).path}."
        if "REFUSED" in code: return f"Nothing answers at {site}." + (" Is the server running?" if _here(url) else "")
        if "CERT" in code or "SSL" in code: return f"The secure connection to {site} is not in order, so the browser did not open it."
        if "NAME_NOT" in code or "ADDRESS" in code: return f"There is no site called {site}."
        return {"ERR_TOO_MANY_REDIRECTS": f"{site} sends the browser round in circles.", "ERR_TIMED_OUT": f"{site} takes too long to answer."}.get(code, f"{site} hung up without an answer. ({code or 'no reason given'})")


async def _wait(event: asyncio.Event, seconds: float) -> bool:
    with contextlib.suppress(TimeoutError): await asyncio.wait_for(event.wait(), seconds)
    return event.is_set()


def _site(url: str) -> str:
    try: return urlsplit(url).netloc.rpartition("@")[2] or url[:80]
    except ValueError: return url[:80]


def _host(url: str) -> str:
    """The host in an address, or nothing when it is none."""
    try: return urlsplit(url).hostname or ""
    except ValueError: return ""


def _here(url: str) -> bool: return _host(url) in ("localhost", "127.0.0.1", "::1")           # on her own computer


# ---- the reader. It runs inside the page and writes down what a person would read ----
READER = r"""
globalThis.ark ??= (() => {
const numbers = new WeakMap(), things = new Map(), unfolded = new WeakSet(), places = new WeakMap(), spots = new Map();
const words = s => s.split(/\s+/).filter(Boolean);
const SKIP = new Set(words('script style template noscript head link meta object embed datalist source track param area map colgroup'));
const CONTROL = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[onclick],[contenteditable]:not([contenteditable=false]),' + words('button link tab menuitem menuitemcheckbox menuitemradio option checkbox radio switch textbox searchbox combobox slider').map(r => `[role=${r}]`).join();
const MENU = 'nav,footer,header,aside,' + words('navigation contentinfo banner menubar complementary').map(r => `[role=${r}]`).join();
let next = 1, place = 0, stop = 0, room = 0, front = [], players = new Map();

// ---- words ----
const plain = s => String(s ?? '').replace(/[\u00ad\u200b\u200e\u200f\u202a-\u202e\u2060-\u206f\ufeff\ue000-\uf8ff\u{e0000}-\u{e01ef}]/gu, '');       // signs that nobody sees. Some pages hide words for machines in them
const clean = s => plain(s).replace(/\s+/g, ' ');
const tidy = s => clean(s).trim();
const cut = (s, n) => s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s;
const real = s => /\p{L}{2}/u.test(s) && !/^(\d+ )?\w+ ago$/.test(s);                     // more than a number, a time or a sign
const time = s => isFinite(s) ? (s >= 3600 ? Math.floor(s / 3600) + ':' + String(Math.floor(s / 60) % 60).padStart(2, 0) : Math.floor(s / 60)) + ':' + String(Math.floor(s % 60)).padStart(2, 0) : 'live';
const kids = el => el.shadowRoot ? el.shadowRoot.childNodes : el.localName === 'slot' && el.assignedNodes().length ? el.assignedNodes() : el.childNodes;
const bare = el => tidy([...kids(el)].map(n => n.nodeType === 3 ? n.data : n.nodeType === 1 && !n.matches('select,textarea,script,style,button,input') ? bare(n) : '').join(' '));
const attr = (el, ...names) => names.map(n => tidy(el.getAttribute(n))).find(Boolean) || '';
const name = el => tidy((el.getAttribute('aria-labelledby') || '').split(/\s+/).map(i => i && el.getRootNode().getElementById?.(i)).filter(Boolean).map(bare).join(' ')) || attr(el, 'aria-label') || tidy([...(el.labels || [])].map(bare).join(' '));

// ---- lines in the making. A line is a list of pieces: text, or something with a kind that can be used ----
class Lines {
  all = []; now = null;
  add(piece, el) { this.now ??= { before: '', h: 0, parts: [], el }; this.now.parts.push(piece); }
  text(s, el) { s = clean(s); if (s.trim() || this.now && s) { this.add(s, el); room -= s.length; } }
  space() { this.now?.parts.push(' '); }
  end() { if (this.now && has(this.now)) this.all.push(this.now); this.now = null; }
  put(lines) { this.end(); for (const l of lines) this.all.push(l); }
}
const has = l => l.raw || l.frame || l.parts.some(p => typeof p !== 'string' || p.trim());
const said = l => tidy(l.parts.map(p => typeof p === 'string' ? p : p.kind === 'picture' ? '' : p.label || '').join(''));
const usable = lines => lines.flatMap(l => l.parts.filter(p => p.kind && p.kind !== 'picture'));
const long = lines => lines.reduce((n, l) => n + said(l).length, 0);
const into = fn => { const o = new Lines(); fn(o); o.end(); return o.all; };

function join(lines, between) {                     // several lines as one
  const parts = [];
  for (const l of lines) {
    const last = parts.length ? parts.at(-1) : null, first = l.parts.find(p => typeof p !== 'string' || p.trim());
    if (last != null) parts.push(typeof last === 'string' && /[:·|/•–—-]\s*$/.test(last) || typeof first === 'string' && /^\s*[,.;:)·|/•]/.test(first) ? ' ' : between);
    parts.push(...l.parts);
  }
  return { before: '', h: 0, parts, el: lines[0].el };
}
function rows(lines, wide = 200) {                  // short things side by side
  const out = []; let row = [], n = 0;
  for (const l of lines) { const w = said(l).length + 6; if (row.length && n + w > wide) { out.push(join(row, ' · ')); row = []; n = 0; } row.push(l); n += w; }
  if (row.length) out.push(join(row, ' · '));
  return out;
}
function card(lines) {                              // a small thing of a few short lines is one line. Of a longer one, only what stands above its text
  if (lines.length < 2 || !usable(lines).length || lines.some(l => l.raw || l.frame)) return lines;
  if (lines.length < 14 && long(lines) < (lines.length < 5 ? 640 : 320)) return [join(lines, ' · ')];
  const top = lines.findIndex(l => l.h && (l.h < 3 || !usable([l]).length) || l.before || said(l).length > 80);
  return top > 1 && top < 5 ? [join(lines.slice(0, top), ' · '), ...lines.slice(top)] : lines;
}

// ---- what is there to be seen ----
function hidden(el, s) {
  if (s.display === 'none') return true;
  if (el === document.body || el === document.documentElement) return false;
  const loose = s.position === 'absolute' || s.position === 'fixed', clips = s.overflowX !== 'visible' || s.overflowY !== 'visible';
  if (loose && (/^rect\([01]px,? [01]px/.test(s.clip) || /^inset\((50|100)%/.test(s.clipPath) || s.opacity === '0' && !el.matches(CONTROL))) return true;
  if (!loose && !clips) return false;
  const r = el.getBoundingClientRect();
  return clips && (r.width < 2 || r.height < 2) || loose && (r.width > 0 && r.right + scrollX <= 0 || r.height > 0 && r.bottom + scrollY <= 0);
}
const gone = el => { const s = getComputedStyle(el); return s.visibility !== 'visible' || hidden(el, s); };
const big = (el, part) => { const r = el.getBoundingClientRect(); return r.width * r.height > innerWidth * innerHeight * part; };
const infront = (el, s) => el.matches('dialog[open],[role=dialog],[role=alertdialog],[aria-modal=true]') ? tidy(el.textContent) !== ''
  : s.position === 'fixed' && parseInt(s.zIndex) > 0 && big(el, .1) && !el.matches(MENU) && !el.querySelector('nav,[role=navigation],main') && el.textContent.length < document.body.textContent.length / 2;
const alike = el => {                               // the same kind of block again and again: how it is displayed
  const count = {}; let n = 0, most = 0, usual = null;
  for (const c of el.children) if (!SKIP.has(c.localName)) { n++; const k = c.localName + '.' + (c.classList[0] || ''); count[k] = (count[k] || 0) + 1; if (count[k] > most) { most = count[k]; usual = c; } }
  const as = most >= 3 && most >= n * .6 ? getComputedStyle(usual).display : 'none';
  return /^(inline|contents|none)$/.test(as) ? '' : as;
};

function walk(el, out) {
  const tag = el.localName;
  if (SKIP.has(tag) || performance.now() > stop || room < 0) return;
  const s = getComputedStyle(el);
  if (tag === 'label' && el.control) return labelled(el, s, out);
  if (hidden(el, s) || el.getAttribute('aria-hidden') === 'true' && !real(tidy(el.textContent)) && !el.matches('a[href]') || el.getAttribute('role') === 'tooltip') return;
  if (/icon|symbol|awesome|glyph/i.test(s.fontFamily.split(',')[0]) && !el.children.length) return;
  if (el.matches('.mw-editsection,sup.reference,.mw-cite-backlink')) return;             // on every encyclopedia page, hundreds of times
  if (infront(el, s) && !front.busy) { front.busy = true; front.push(...into(o => content(el, tag, s, o))); front.busy = false; return; }
  content(el, tag, s, out);
}

function content(el, tag, s, out) {
  if (players.has(el)) return player(players.get(el), el, out);
  if (el.matches(CONTROL)) return control(el, s, out);
  const make = PLAIN[tag];
  if (make) return make(el, s, out);
  if (el.matches('.katex,mjx-container')) return PLAIN.math(el, s, out);
  if (el.getAttribute('role') === 'heading') return heading(el, +el.getAttribute('aria-level') || 3, s, out);
  if (el.matches(MENU)) return out.put(fold(el, into(o => inside(el, s, o))));
  if (s.cursor === 'pointer' && !el.querySelector(CONTROL) && el.parentElement && getComputedStyle(el.parentElement).cursor !== 'pointer' && tidy(el.textContent).length < 120 && tidy(el.textContent)) return press(el, 'button', s, out);
  if (/^(inline|contents|ruby)$/.test(s.display)) {
    const wide = parseFloat(s.marginLeft) + parseFloat(s.paddingLeft) > 2, after = parseFloat(s.marginRight) + parseFloat(s.paddingRight) > 2;
    if (wide) out.space();
    inside(el, s, out);
    if (after) out.space();
  } else if (s.display.startsWith('inline')) { out.space(); inside(el, s, out); out.space(); }
  else { out.end(); inside(el, s, out); out.end(); }
}

function inside(el, s, out) {
  const keep = /pre|break-spaces/.test(s.whiteSpace), seen = s.visibility === 'visible' && parseFloat(s.fontSize) > 2;
  const text = (n, o) => { if (seen) keep ? n.data.split('\n').forEach((t, i) => { if (i) o.end(); o.text(t, el); }) : o.text(n.data, el); };
  const many = alike(el), across = /flex/.test(s.display) && !s.flexDirection.startsWith('column') || /grid/.test(s.display) || many.startsWith('inline');
  if (!across && !many) { for (const n of kids(el)) n.nodeType === 3 ? text(n, out) : n.nodeType === 1 && walk(n, out); return; }
  const parts = []; let cards = false;
  for (const n of kids(el)) {
    let lines = n.nodeType === 3 ? into(o => text(n, o)) : n.nodeType === 1 ? into(o => walk(n, o)) : [];
    if (many && lines.length > 1) { const one = card(lines); if (one !== lines) { one.forEach((l, i) => { if (!l.h) l.before = (i ? '  ' : '- ') + l.before; }); cards = true; } lines = one; }
    if (lines.length) parts.push(lines);
  }
  if (across && !cards && parts.every(p => p.length === 1 && !p[0].h && !p[0].raw && !p[0].frame)) {
    const lines = rows(parts.flat());
    if (lines.length === 1 && s.display.startsWith('inline')) for (const p of lines[0].parts) out.add(p, el); else out.put(lines);
  } else out.put(parts.flat());
}

// ---- plain things ----
const heading = (el, h, s, out) => { const lines = into(o => inside(el, s, o)); if (lines.length) out.put([{ ...join(lines, ' '), h: Math.min(h, 6) }]); };
const picture = (el, s, out) => {
  const alt = attr(el, 'alt', 'aria-label'), r = el.getBoundingClientRect();
  if (/math-fallback/.test(el.className)) return out.text(alt.replace(/^\{\\displaystyle (.*)\}$/, '$1'), el);
  if (alt.length > 1 || !el.hasAttribute('alt') && r.width > 100 && r.height > 60) out.add({ kind: 'picture', label: cut(alt, 160) }, el);
};
const list = (el, s, out) => {
  let n = el.start ?? 1; const all = [];
  for (const c of kids(el)) {
    if (c.nodeType !== 1) continue;
    const lines = card(into(o => walk(c, o))); if (!lines.length) continue;
    const sign = el.localName === 'ol' ? `${c.value || n}. ` : '- '; n++;
    if (!lines[0].h) lines.forEach((l, i) => l.before = (i ? '  ' : sign) + l.before);
    all.push(lines);
  }
  const small = all.length > 7 && all.every(l => l.length === 1 && l[0].parts.filter(p => p !== ' ').length === 1 && usable(l).length && said(l[0]).length < 40);
  out.put(small ? rows(all.flat()) : all.flat());
};
const PLAIN = {
  br: (el, s, out) => out.end(), hr: (el, s, out) => out.end(), wbr() {}, img: picture, ul: list, ol: list, menu: list,
  svg(el, s, out) {
    const label = attr(el, 'aria-label') || tidy(el.querySelector(':scope > title')?.textContent), text = [...el.querySelectorAll('text')].map(t => tidy(t.textContent)).filter(Boolean);
    if (label && (big(el, .01) || el.getAttribute('role') === 'img') || text.length) out.add({ kind: 'picture', label: cut([label, ...text].filter(Boolean).join(' · '), 400) }, el);
  },
  canvas(el, s, out) { const r = el.getBoundingClientRect(); if (r.width > 40 && r.height > 40) out.add({ kind: 'canvas', el, label: attr(el, 'aria-label', 'title') || `a drawing area, ${Math.round(r.width)} by ${Math.round(r.height)}` }, el); },
  math: (el, s, out) => out.text(tidy(el.querySelector('annotation[encoding="application/x-tex"]')?.textContent || el.getAttribute('alttext') || el.textContent), el),
  sup: (el, s, out) => { if (/^[-+−]?(\d+|[a-z])$/i.test(tidy(el.textContent))) out.add('^', el); inside(el, s, out); },
  s: (el, s, out) => { out.add('~~', el); inside(el, s, out); out.add('~~', el); },
  code: (el, s, out) => { out.add('`', el); inside(el, s, out); out.add('`', el); },
  pre(el, s, out) {
    if (el.querySelector('a[href]') || el.closest('a,button')) { out.end(); inside(el, s, out); return out.end(); }
    const text = plain(el.innerText).replace(/\s+$/, ''), alone = el.parentElement === document.body && document.body.children.length === 1;
    if (text.trim()) { room -= text.length; out.put((alone ? text.split('\n') : ['```', ...text.split('\n'), '```']).map(t => ({ before: '', h: 0, parts: [t], el, raw: true }))); }
  },
  figure(el, s, out) {                               // a picture and what it says underneath belong together
    const lines = into(o => inside(el, s, o)), first = lines[0]?.parts.find(p => typeof p !== 'string' || p.trim());
    out.put(lines.length === 2 && (first?.picture || first?.kind === 'picture') && !lines[1].raw && !lines[1].frame ? [join(lines, ' ')] : lines);
  },
  blockquote(el, s, out) { const lines = into(o => inside(el, s, o)); lines.forEach(l => l.before = '> ' + l.before); out.put(lines); },
  details(el, s, out) { out.end(); if (el.open) inside(el, s, out); else { const c = el.querySelector(':scope > summary'); if (c) walk(c, out); } out.end(); },
  table(el, s, out) {
    const all = [...el.rows].filter(r => getComputedStyle(r).display !== 'none');
    const data = !el.querySelector('table') && (el.caption || el.tHead || /^(grid|table)$/.test(el.getAttribute('role')) || all.some(r => [...r.cells].some(c => c.localName === 'th')));
    out.end(); if (el.caption) { walk(el.caption, out); out.end(); }
    for (const r of all) {
      const cells = [...r.cells].map(c => into(o => walk(c, o))), full = cells.filter(c => c.length);
      if (!full.length) continue;
      if (!data) out.put(full.every(c => c.length === 1) ? [join(full.flat(), ' ')] : full.flat());
      else if (long(cells.flat()) < 500 || full.every(c => c.length === 1)) { while (!cells.at(-1).length) cells.pop(); out.put([join(cells.map(c => c.length ? join(c, ', ') : { parts: [''], el: r }), ' | ')]); }
      else out.put(full.flat());
    }
  },
  iframe(el, s, out) {
    const r = el.getBoundingClientRect(); if (r.width < 200 || r.height < 60) return;
    const inner = el.contentDocument?.body;
    if (inner) { out.end(); walk(inner, out); out.end(); } else if (big(el, .12)) out.put([{ before: '', h: 0, parts: [], el, frame: true }]);
  },
  video: (el, s, out) => player(el, el, out), audio: (el, s, out) => player(el, el, out),
};
PLAIN.del = PLAIN.strike = PLAIN.s; PLAIN.kbd = PLAIN.samp = PLAIN.code; PLAIN.frame = PLAIN.iframe;
for (const h of [1, 2, 3, 4, 5, 6]) PLAIN['h' + h] = (el, s, out) => heading(el, h, s, out);
const player = (el, around, out) => out.add({ kind: el.localName, el, label: cut(attr(el, 'aria-label', 'title') || attr(around, 'aria-label', 'title'), 100), state: ` (${el.paused ? 'paused' : 'playing'}, ${time(el.currentTime)} of ${time(el.duration)})` }, el);

// ---- things she can use ----
function kind(el) {
  const tag = el.localName, role = el.getAttribute('role') || '';
  if (tag === 'select') return 'choose';
  if (tag === 'input') return { checkbox: 'tick', radio: 'choice', submit: 'button', button: 'button', reset: 'button', image: 'button', range: 'slider', file: 'file' }[el.type] || 'box';
  if (tag === 'textarea' || el.isContentEditable || /^(textbox|searchbox)$/.test(role)) return 'box';
  if (/checkbox|switch/.test(role)) return 'tick';
  if (/radio/.test(role)) return 'choice';
  if (/^(tab|option|slider)$/.test(role)) return role;
  return tag === 'a' && el.hasAttribute('href') || role === 'link' ? 'link' : 'button';
}
const state = el => (el.disabled || el.getAttribute('aria-disabled') === 'true' ? ' (cannot be used now)' : '') + (el.localName === 'summary' ? el.parentElement.open ? ' (open)' : ' (closed)' : el.getAttribute('aria-expanded') === 'true' ? ' (open)' : '')
  + (['aria-pressed', 'aria-selected'].some(a => el.getAttribute(a) === 'true') ? ' (chosen)' : '');
const options = el => [...el.options].filter(o => !o.disabled).map(o => tidy(o.label));
const some = (all, n) => all.slice(0, n).join(', ') + (all.length > n ? ` and ${all.length - n} more` : '');

function field(el, what, out, shown = el) {         // `shown` is what stands for it on the page when the thing itself is hidden
  const hint = attr(el, 'placeholder', 'aria-placeholder'), label = name(el) || hint || attr(el, 'title') || (real(attr(el, 'name')) ? attr(el, 'name').replace(/[-_]+/g, ' ') : '');
  let is = '';
  if (what === 'box') { const v = tidy(el.isContentEditable ? el.innerText : el.value); is = el.type === 'password' ? (v ? ' (filled in)' : '') : v ? ` = "${cut(v, 200)}"` : hint && hint !== label ? ` ("${cut(hint, 60)}")` : ''; }
  else if (what === 'choose') { const all = options(el); is = ` = "${[...el.selectedOptions].map(o => tidy(o.label)).join(', ')}"` + (all.length > 1 ? ` (choices: ${some(all, 8)})` : ''); }
  else if (what === 'tick') is = (el.checked ?? el.getAttribute('aria-checked') === 'true') ? ' (on)' : ' (off)';
  else if (what === 'choice') is = (el.checked ?? el.getAttribute('aria-checked') === 'true') ? ' (chosen)' : '';
  else if (what === 'slider') is = ` = ${el.value ?? el.getAttribute('aria-valuenow')} (${el.min || el.getAttribute('aria-valuemin') || 0} to ${el.max || el.getAttribute('aria-valuemax') || 100})`;
  out.add({ kind: what, el: shown, label: cut(label || (shown.children.length || what !== 'tick' && what !== 'choice' ? '' : tidy(shown.textContent)), 120), state: is + state(el) }, shown);
}
function labelled(el, s, out) {                     // the words belong to a box, and the box brings them along
  if (hidden(el, s)) return;
  const c = el.control, what = c.matches('input:not([type=hidden]),select,textarea') && kind(c);
  if (what && gone(c) && what !== 'button') return field(c, what, out, el);
  if (el.contains(c)) { if (s.display.startsWith('inline')) out.space(); else out.end(); for (const x of el.querySelectorAll('input,select,textarea,button')) walk(x, out); if (!s.display.startsWith('inline')) out.end(); }
}
function control(el, s, out) {
  const what = kind(el), block = !/^(inline|contents)/.test(s.display);
  if (s.visibility !== 'visible') return inside(el, s, out);
  if (block) out.end();
  if (what === 'link' || what === 'button' || what === 'tab' || what === 'option') press(el, what, s, out);
  else if (!/checkbox|switch|radio/.test(el.getAttribute('role')) || !el.querySelector('input,select')) field(el, what, out);
  else inside(el, s, out);
  if (block) out.end(); else if (s.display !== 'inline') out.space();
}
function press(el, what, s, out) {                  // a link or a button, with whatever stands on it
  const lines = into(o => inside(el, s, o)).filter(has), inner = lines.filter(l => said(l)), text = inner.map(said).join(' ');
  const alt = lines.flatMap(l => l.parts).filter(p => p.kind === 'picture').map(p => p.label).find(Boolean) || '', told = attr(el, 'aria-label', 'title') || (el.localName === 'input' ? tidy(el.value || el.alt || el.type) : '');
  const it = { kind: what, el, text, href: what === 'link' ? String(el.href?.baseVal ?? el.href ?? '') : '', state: state(el), icon: !text, picture: !text && (alt !== '' || lines.length > 0 || !!el.querySelector('img,video,canvas')) };
  if (inner.length > 1 && text.length > 60 || inner.some(l => l.raw)) {                 // a whole card that can be clicked: the number goes to its title
    const main = inner.find(l => l.h) || inner.find(l => real(said(l)) && said(l).length > 12) || inner.find(l => real(said(l))) || inner[0];
    it.label = it.text = cut(said(main), 160); main.parts = [it, ...main.parts.filter(p => p.kind && p.kind !== 'picture')]; main.raw = false;
    return out.put(lines);
  }
  it.label = cut(!text ? told || alt : real(text) || !told || told === text || !/[\p{L}\p{N}]/u.test(text) ? text : text.length > 2 && told.includes(text) ? told : `${text} (${told})`, 160);
  if (!it.label && what !== 'link') it.label = tidy(el.name || el.id).replace(/[-_]+/g, ' ');
  if (it.label || lines.length || el.querySelector('img')) out.add(it, el);
}

// ---- long menus ----
const more = (el, count) => ({ kind: 'more', el, count, label: `${count} more links` });
function fold(el, lines) {
  const all = usable(lines), links = all.filter(p => p.kind === 'link'), rest = all.filter(p => p.kind !== 'link' && p.kind !== 'more');
  if (unfolded.has(el)) return lines;
  if (links.length < (el.matches('aside,[role=complementary]') ? 16 : 8)) return lines.every(l => !l.h && !l.raw && said(l).length < 60) ? rows(lines) : lines;
  const as = p => ({ before: '', h: 0, parts: [p], el: p.el || el });
  return rows([...rest.slice(0, 8), ...links.slice(0, 5), more(el, all.reduce((n, p) => n + (p.count || 0), links.length - 5))].map(as), 400);
}
function shorten(lines) {
  const seen = new Map(), icons = {};
  for (const l of lines) l.parts = l.parts.filter(p => !(p.kind === 'button' && p.icon && l.parts.some(q => q.kind === 'link' && q.label === p.label)));       // a face beside the name it belongs to
  for (const l of lines) {                           // forty small links in a row are a menu, whatever the page calls them
    const links = l.parts.filter(p => p.kind === 'link'), other = l.parts.filter(p => typeof p === 'string').join('').length;
    if (links.length > 20 && !unfolded.has(l.el) && links.reduce((n, p) => n + p.label.length, 0) < links.length * 25 && other < links.length * 6) l.parts = [...l.parts.slice(0, l.parts.indexOf(links[4]) + 1), ' · ', more(l.el, links.length - 5)];
  }
  lines.forEach((l, i) => l.parts.forEach((p, j) => {
    if (p.icon && !p.picture) icons[p.label] = (icons[p.label] || 0) + 1;
    if (p.kind !== 'link' || !p.href) return;        // two links to one place, close together: the one with a name gets the number
    const was = seen.get(p.href), me = { l, i, j, p };
    if (!was || i - was.i > 8) return seen.set(p.href, me);
    const worth = p => p.icon || !real(p.label) ? 0 : p.label.length < 10 ? 1 : 2, loser = worth(was.p) < worth(p) ? was : me;
    loser.l.parts[loser.j] = loser.p.text;
    if (loser === was) seen.set(p.href, me); else was.i = i;
  }));
  const often = Object.keys(icons).filter(k => icons[k] > 5);
  if (often.length) for (const l of lines) l.parts = l.parts.map(p => p.icon && !p.picture && often.includes(p.label) ? '' : p);
  return often.filter(Boolean).map(k => `${icons[k]} times "${k}"`);
}

// ---- writing it down ----
function numbered(p) {
  const key = p.kind === 'more' ? 'more' : 'use'; let n = numbers.get(p.el); if (!n) numbers.set(p.el, n = {});
  if (!n[key]) { n[key] = next++; things.set(n[key], { el: new WeakRef(p.el), kind: p.kind }); }
  return n[key];
}
function written(l) {
  if (l.raw) return l.before + l.parts.join('');
  const alone = l.parts.filter(p => typeof p !== 'string' || p.trim()).length === 1, beside = clean(l.parts.filter(p => typeof p === 'string').join('')); let s = '';
  for (const p of l.parts) {
    if (typeof p === 'string') s += p;
    else if (p.kind === 'picture') s += p.label ? `(picture: ${p.label})` : '(picture)';
    else if (p.kind !== 'link') s += `[${numbered(p)} ${p.kind}]${p.label ? ' ' + p.label : ''}${p.state || ''}` + (alone ? '' : ' ');
    else if (p.picture) { const told = p.label && !beside.includes(p.label) ? p.label : ''; s += alone ? `[${numbered(p)} picture] ${told}` : !s.trim() && real(beside) ? `[${numbered(p)} link] ${told && told + ' · '}` : told ? `[${numbered(p)} picture: ${told}]` : `[${numbered(p)} picture]`; }
    else s += alone ? `[${numbered(p)} link] ${p.label}` : p.label ? `[${numbered(p)} ${p.label}]` : `[${numbered(p)} link]`;
  }
  s = clean(s).trim().replace(/ (?=[,.;)](\s|$))/g, '').replace(/^[·|]\s*|\s*[·|]$/g, '').replace(/([·|]\s*){2,}/g, m => m[0] + ' ').replace(/`\s*`|~~\s*~~/g, '').replace(/^(\[\d+ link\]) · /, '$1 ');
  return s && l.before + (l.h ? '#'.repeat(l.h) + ' ' : '') + s;
}
const spotted = el => { let n = places.get(el); if (!n) { places.set(el, n = ++place); spots.set(n, new WeakRef(el)); } return n; };
const note = text => ({ before: '', h: 0, parts: [text], el: document.documentElement });

function read(from = 0) {
  stop = performance.now() + 1500; room = 4e5; front = []; players = new Map(); next = Math.max(next, from);
  for (const v of document.querySelectorAll('video')) {
    const r = v.getBoundingClientRect(); if (r.width < 200 || gone(v)) continue;
    let a = v; for (let p; p = a.parentElement; a = p) { const q = p.getBoundingClientRect(); if (q.width > r.width * 1.15 || q.height > r.height * 1.3) break; }
    players.set(a, v);
  }
  const root = document.body || document.documentElement; let lines = !root ? [] : into(o => root.localName === 'svg' ? PLAIN.svg(root, null, o) : root.localName === 'frameset' ? [...root.children].forEach(f => PLAIN.frame(f, null, o)) : walk(root, o));
  if (front.length) lines = [note('(In front of the page:)'), ...front, note('(Behind it:)'), ...lines];
  const left = shorten(lines), out = [], goal = location.hash && document.querySelector(':target'); let last = '', aim = 0;
  for (const l of lines) {
    if (l.frame) { out.push(['', 0, spotted(l.el)]); continue; }
    const text = written(l); if (!text || text === last && !l.raw) continue;
    if (l.h && l.h < 4 && out.length) out.push(['', 0, 0]);
    out.push([text, spotted(l.el), 0]); last = text;
    if (goal && !aim && (goal === l.el || goal.compareDocumentPosition(l.el) & 4 || l.el.contains(goal) && l.el.textContent.length < 2000)) aim = spotted(l.el);
  }
  if (left.length) out.push([`(Left out, because they repeat: ${left.join(', ')}.)`, 0, 0]);
  if (room < 0 || performance.now() > stop) out.push(['(The page is so long that the rest was not read.)', 0, 0]);
  const short = out.reduce((n, l) => n + l[0].length, 0) < 3000, guard = document.querySelector('#challenge-form,#challenge-stage,#px-captcha,iframe[src*="challenges.cloudflare.com"],iframe[src*="hcaptcha.com"],iframe[src*="recaptcha/api2/bframe"],iframe[src*="captcha-delivery.com"],form[action*="sorry/index"]');
  const human = short && (!!guard && !gone(guard) || /^(just a moment|attention required|verify you are human|are you (a )?(human|robot)|robot check|pardon our interruption)/i.test(document.title));
  return { id, url: location.href, title: tidy(document.title), lines: out, aim, human, status: performance.getEntriesByType('navigation')[0]?.responseStatus || 0 };
}

// ---- using it ----
const id = Math.random().toString(36).slice(2);
const get = n => { const el = things.get(n)?.el.deref(); return el?.isConnected ? el : null; };
const spot = n => spots.get(n)?.deref();
function about(n) {
  const el = get(n); if (!el) return null;
  const a = el.closest?.('[target]'); if (a && !/^_(self|top|parent)$/i.test(a.target)) a.removeAttribute('target');     // there is only one tab
  return { kind: things.get(n).kind, place: places.get(el) || 0, choices: el.options ? some(options(el), 60) : '' };
}
function unfold(n) { const el = get(n); spotted(el); for (let a = el; a; a = a.parentElement) if (a === el || a.matches(MENU)) unfolded.add(a); }      // or the menu around it folds it again
function free(n, x, y) {                             // is it really this that a finger would touch here?
  const el = get(n); let hit = document.elementFromPoint(x, y);
  while (hit?.shadowRoot) { const inner = hit.shadowRoot.elementFromPoint(x, y); if (!inner || inner === hit) break; hit = inner; }
  for (let a = hit; a; a = a.parentNode || a.host) if (a === el) return true;
  return !!hit && (el.contains(hit) || hit.localName === 'label' && hit.control === el);
}
const tell = el => { for (const e of ['input', 'change']) el.dispatchEvent(new Event(e, { bubbles: true })); };
function fill(n, text) {
  let el = get(n); const what = things.get(n).kind, same = s => tidy(s).toLowerCase();
  if (el.localName === 'label') el = el.control;
  if (!['box', 'choose', 'slider', 'tick', 'choice'].includes(what)) { const inner = el.querySelector?.('input:not([type=hidden]),textarea,[contenteditable]'); if (!inner) return { no: `[${n}] is not something to type into.` }; el = inner; }
  if (el.localName === 'select') {
    const all = [...el.options], hit = all.find(o => same(o.label) === same(text)) || all.find(o => o.value === text) || all.find(o => same(o.label).startsWith(same(text))) || all.find(o => same(o.label).includes(same(text)));
    if (!hit || !tidy(text)) return { no: `"${text}" is not one of the choices: ${some(options(el), 60)}.` };
    el.focus(); el.value = hit.value; hit.selected = true; tell(el); return {};
  }
  if (what === 'tick' || what === 'choice') { if (!!el.checked !== !/^(off|no|false|0|)$/i.test(text.trim())) el.click(); return {}; }
  if (el.disabled || el.readOnly) return { no: `[${n}] cannot be changed now.` };
  if (el.localName === 'input' && /^(date|time|datetime-local|month|week|range|color)$/.test(el.type)) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(el, text.trim()); tell(el);
    return el.value || !text.trim() ? {} : { no: `[${n}] wants ${{ date: 'a date like 2026-12-24', time: 'a time like 18:30', color: 'a colour like #ff8800', month: 'a month like 2026-12', week: 'a week like 2026-W52' }[el.type] || 'a date and a time like 2026-12-24T18:30'}.` };
  }
  el.scrollIntoView({ block: 'center', behavior: 'instant' }); el.focus();
  if (el.select) el.select(); else { const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }
  return { keys: true };
}
const stuck = el => { for (let a = el; a; a = a.parentElement) if (/fixed|sticky/.test(getComputedStyle(a).position)) return true; return false; };
const wheel = () => {                               // what would move if somebody turned the wheel in the middle of the window
  for (let a = document.elementFromPoint(innerWidth / 2, innerHeight / 2); a; a = a.parentElement || a.getRootNode().host)
    if (a !== document.body && a.scrollHeight > a.clientHeight + 20 && /auto|scroll/.test(getComputedStyle(a).overflowY)) return a;
  return document.scrollingElement || document.documentElement;
};
const drawn = () => new Promise(done => { requestAnimationFrame(() => requestAnimationFrame(done)); setTimeout(done, 100); });
async function bottom() {                            // window by window, because some things only load when they come into sight
  const w = wheel();
  for (let i = 0; i < 25 && w.scrollTop + w.clientHeight < w.scrollHeight - 5; i++) { w.scrollBy({ top: w.clientHeight * .9, behavior: 'instant' }); await drawn(); }
  w.scrollTo({ top: w.scrollHeight, behavior: 'instant' });
}
return {
  id, read, get, spot, about, unfold, free, fill, bottom, top() { wheel().scrollTo({ top: 0, behavior: 'instant' }); },
  show(n) { spot(n)?.scrollIntoView({ block: 'start', behavior: 'instant' }); },
  seen() {                                            // which line is at the top of the window, when the page has been scrolled
    let best = null; if (wheel().scrollTop < 1) return null;
    for (const [n, r] of spots) { const el = r.deref(); if (!el?.isConnected) continue; const y = el.getBoundingClientRect().top; if (y > -40 && (!best || y < best[1]) && !stuck(el)) best = [n, y]; }
    return best?.[0] ?? null;
  },
  hush() { for (const m of document.querySelectorAll('video,audio')) if (!m.paused) m.pause(); },
  quiet: (still, most) => new Promise(done => {     // resolves when nothing has been added for a while. A clock that ticks is not news
    const end = () => { o.disconnect(); clearTimeout(t); clearTimeout(all); done(true); }; let t = setTimeout(end, still); const all = setTimeout(end, most);
    const o = new MutationObserver(ms => { if (ms.some(m => [...m.addedNodes].some(n => n.nodeType === 1 || n.data?.length > 40))) { clearTimeout(t); t = setTimeout(end, still); } }); o.observe(document, { childList: true, subtree: true });
  }),
};
})();
"""
