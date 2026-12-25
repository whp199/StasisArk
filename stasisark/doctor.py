"""What works on this computer and what is missing, one line each."""

from __future__ import annotations

import asyncio
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

from .config import Config
from .paths import Paths
from .reactor import look_at_card
from .words import crew, flow, listed

PROGRAMS = {
    "bwrap": "Her computer runs in a bubblewrap container. Without it nobody has a computer. (package: bubblewrap)",
    "ffmpeg": "Needed for the radio, film stills and looking at pictures and sounds.",
    "yt-dlp": "Needed for YouTube: titles, captions and stills.",
    "Xvfb": "Her browser needs a virtual display. (package: xorg-server with xvfb, or xvfb)",
}
CLIS = {"claude": ("Claude Code", "claude auth login"), "codex": ("Codex", "codex login"), "agy": ("Antigravity", "agy login")}          # whether somebody has signed in to the last one stands in the desktop's keyring, where nobody but itself should look


async def no_engine() -> bool:
    """LM Studio has a helper without a window. An old one can answer and still have nothing to run a model with."""
    lms = shutil.which("lms") or shutil.which("lms", path=str(Path.home() / ".lmstudio/bin"))
    if not lms: return False
    p = await asyncio.create_subprocess_exec(lms, "runtime", "ls", stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try: out, _ = await asyncio.wait_for(p.communicate(), 8)
    except TimeoutError: p.kill(); return False
    return b"no runtimes" in out.lower()


async def numpy(cfg: Config) -> bool:
    """The ship herself needs no NumPy, but the radio does, and any Python that has it will do."""
    for p in dict.fromkeys(filter(None, (cfg.get("radio", {}).get("python"), sys.executable, shutil.which("python3"), "/usr/bin/python3"))):
        try: probe = await asyncio.create_subprocess_exec(p, "-P", "-c", "import numpy", stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        except OSError: continue
        if not await probe.wait(): return True
    return False


async def addresses(paths: Paths, cfg: Config, say) -> None:
    """Who answers for the younger sisters, and are their minds there?"""
    import aiohttp
    from .endpoints import SERVERS, EndpointError, Endpoints
    from .reactor import absent
    async with aiohttp.ClientSession() as http:
        ends = Endpoints(SimpleNamespace(config=cfg, http=http, store=None, paths=paths))
        for id, e in cfg.endpoints.items():
            girls = [s for s in cfg.seats.values() if s.mind.endpoint == id]
            if not girls: continue
            who, name, lost = listed([s.name for s in girls]), SERVERS[e.kind], {}
            if e.kind == "openrouter" and not e.key(): say(None, f"OpenRouter: no key yet, so {who} stay asleep. Paste one on the bridge, or put it in {e.key_file}."); continue
            h = await ends.check(id)
            for s in girls if h.ok else ():
                try: m = await ends.about(s.mind)
                except EndpointError as x: lost[s.name] = x.sentence; continue
                if m.state == "failed": lost[s.name] = f"{name} could not load {m.id}. Its own log says why."
            if h.ok and e.kind == "lmstudio" and await no_engine(): say(False, f"LM Studio's background helper answers, but it has no engine, so {who} cannot wake up. Close it with `lms daemon down`, open the LM Studio window and start its server there.")
            elif h.ok:
                if here := [s.name for s in girls if s.name not in lost]: say(True, f"{name} answers, for {listed(here)}")
                for girl, why in lost.items(): say(False, f"{girl}: {why}")
            elif e.start and absent(e): say(None, f"{absent(e)} So {who} cannot wake up. Another server or a smaller mind for somebody can be named in ark.toml; the README shows how.")
            elif e.start: say(None, f"{name} is not running. Press start on the reactor, and the ship starts it for {who}." + (" If that does not wake her, open the LM Studio window and start its server there." if e.kind == "lmstudio" else ""))
            else: say(None, f"{id} does not answer ({h.why.rstrip('.')}), so {who} cannot wake up yet.")


async def examine(paths: Paths, cfg: Config) -> int:
    lines: list[tuple[bool | None, str]] = []
    say = lambda ok, text: lines.append((ok, text)); crew([s.name for s in cfg.seats.values()])
    say(sys.version_info >= (3, 12), f"Python {sys.version.split()[0]}" + ("" if sys.version_info >= (3, 12) else ": the ship needs 3.12 or newer."))
    for name, why in PROGRAMS.items(): say(bool(shutil.which(name)), name if shutil.which(name) else f"{name} is missing. {why}")
    local = [s.name for s in cfg.seats.values() if (e := cfg.endpoints.get(s.mind.endpoint or "")) and e.gpu]
    if local and not (await look_at_card()).total: say(None, f"nvidia-smi does not answer, so the ship cannot see how full the graphics card is and loads nothing there. {listed(local)} can wake up only in a mind that you have loaded yourself, in LM Studio for example.")
    chrome = next((p for p in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser") if shutil.which(p)), None)
    from .browser import chrome as theirs
    if chrome and not theirs(): say(False, f"{chrome} is here, in {shutil.which(chrome)}, but the girls' computers cannot use that one. Ubuntu's snap is such a case. Install Google Chrome, or Chromium as an ordinary package.")
    else: say(bool(theirs()), chrome or theirs() or "No Chrome or Chromium found. The girls' browsers and the gallery's pictures need one.")
    if not await numpy(cfg): say(False, "NumPy is missing. The radio and the music box need it. (package: numpy, or python3-numpy)")
    from .harness import missing
    for id, s in cfg.seats.items():
        if s.mind.harness not in CLIS: continue
        name, login = CLIS[s.mind.harness]; why = missing(None, SimpleNamespace(id=id, harness_dir=paths.harness(id), file=s))
        say(None if why else True, f"{s.name}: {why}" if why else f"{name} for {s.name}" + (f", as soon as you have signed in there once: `{login}`" if s.mind.harness == "agy" else ""))
    try:
        from .box import self_check
        for name, ok, text in await asyncio.wait_for(self_check(), 60): say(ok, f"{name}: {text}" if text else name)
    except Exception as e: say(False, f"The test of her computer did not finish: {e or type(e).__name__}")
    try: await addresses(paths, cfg, say)
    except Exception as e: say(False, f"The addresses of the younger sisters could not be checked: {e or type(e).__name__}")
    for p in cfg.problems: say(False, p)
    for ok, text in lines: print({True: "  ✓ ", False: "  ✗ ", None: "  – "}[ok] + flow(text))
    bad = sum(ok is False for ok, _ in lines)
    print("\nEverything the ship needs is here." if not bad else f"\n{bad} thing{'s' if bad > 1 else ''} to fix, marked ✗. A – is only something that is off or not set up.")
    return 1 if bad else 0
