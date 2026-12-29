"""Shared GPU compute for the crew: isolated local shifts coordinated with the reactor, Google Colab cloud GPUs, and optional SSH targets.

Local GPU jobs take their turn through `Reactor.compute_shift`, unload any Ark-loaded local model
cleanly while running, run inside a networkless bubblewrap container that sees only the GPU devices,
her home, `/ark/shared` and an optional read-only ML venv, and stop at once when the captain asks
for the card back.

Google Colab (`kind = "colab"`, or enabled directly on the bridge via `colab_compute`) runs through
Google's official `google-colab-cli` (`colab`) on the host with isolated session state (`--config`),
never exposes host OAuth credentials inside any crew container, never touches the local GPU, and
always tears down its remote VM in `finally` so compute units are not leaked.

Optional SSH targets (such as a RunPod host) are configured by the captain under `[compute.<name>]`
in `ark.toml`. Keys stay on the host outside every container, and private diary/notes files are
never synced off the ship.
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import glob as globmod
import json
import logging
import os
import re
import secrets
import shlex
import shutil
import signal
import tarfile
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import boxd, memory, words
from .box import ETC, _bus, _paper, _why_not, cuda_dirs as _cuda_dirs, elsewhere, has, limits, nvidia_devices as _nvidia_devices, plain
from .browser import ComputerError
from .harbour import slug
from .reactor import ReactorBusy

log = logging.getLogger("ark.compute")

APPROVE_WAIT = 300                      # seconds to wait for a captain approval click when mode = "ask"
WAIT_SLICE = 110.0                      # max seconds one `gpu_run` / `check` call waits before handing off to background (safely below 180s MCP timeouts)
MAX_OUTPUT = 60_000                     # bytes kept from a compute job's stdout/stderr
MAX_UPLOAD = 256 << 20                  # bytes max for a synced project or cradle tarball uploaded to Colab
MAX_DOWNLOAD = 1024 << 20               # default bytes max extracted back from Colab (overridable via `colab_download_mb`)
_DEFAULT_MAX_DOWNLOAD = MAX_DOWNLOAD
USAGE_TTL = 120                         # seconds to cache `colab usage` output
SSH_OPTS = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3")
COLAB_GPU_ORDER = ("CPU", "T4", "L4", "G4", "A100", "H100")
COLAB_GPUS = frozenset(COLAB_GPU_ORDER[1:])
COLAB_TPUS = frozenset(("V5E1", "V6E1"))
SYNC_SKIP = frozenset({".git", "__pycache__", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache", ".ruff_cache"})

_COLAB_DRIVER = """import os, subprocess, sys
os.makedirs("/content/work", exist_ok=True)
if os.path.exists("/content/_ark_in.tar.gz"):
    subprocess.run(["tar", "-xzf", "/content/_ark_in.tar.gz", "-C", "/content/work"], check=True)
    os.remove("/content/_ark_in.tar.gz")
if os.path.exists("/content/_ark_cradle.tar.gz"):
    os.makedirs("/content/cradle", exist_ok=True)
    subprocess.run(["tar", "-xzf", "/content/_ark_cradle.tar.gz", "-C", "/content/cradle"], check=True)
    os.remove("/content/_ark_cradle.tar.gz")
r = subprocess.run(["bash", "/content/_ark_run.sh"], cwd="/content/work")
sys.exit(r.returncode)
"""

_COLAB_PACK = """import os, sys, tarfile
skip = {".git", "__pycache__", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache", ".ruff_cache"}
root, out, limit, total = "/content/work", "/content/_ark_out.tar.gz", %d, 0
with tarfile.open(out, "w:gz") as tf:
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in sorted(dirs) if d not in skip]
        for f in sorted(files):
            p = os.path.join(base, f)
            if os.path.islink(p) or not os.path.isfile(p): continue
            sz = os.path.getsize(p)
            if total + sz > limit: continue
            total += sz
            tf.add(p, arcname=os.path.relpath(p, root))
"""


@dataclass(slots=True)
class RemoteTarget:
    name: str
    kind: str                           # ssh | colab
    host: str = ""
    user: str = "root"
    port: int = 22
    key_file: str = ""
    dir: str = "/workspace/ark"
    gpu: str = "T4"
    tpu: str = ""
    gpus: tuple[str, ...] = ()
    high_mem: bool = False
    auth: str = "oauth2"
    about: str = ""
    ask: bool = False


@dataclass(slots=True)
class PendingJob:
    id: int
    who: str
    where: str
    command: str
    minutes: int
    ts: float = field(default_factory=time.time)
    decision: asyncio.Future = field(default_factory=lambda: asyncio.get_running_loop().create_future())


@dataclass(slots=True)
class GpuJob:
    id: int
    who: str
    seat: Any
    where: str
    kind: str                           # local | colab | ssh
    label: str
    command: str
    minutes: int
    hers: bool = False
    started: float = field(default_factory=time.monotonic)
    finished: float | None = None
    status: str = "running"             # running | done | error | stopped
    phase: str = "starting"
    cap: _Cap = field(default_factory=lambda: _Cap(MAX_OUTPUT))
    result: str = ""
    error: str = ""
    collected: bool = False
    detached: bool = False
    notified: bool = False
    waiters: int = 0
    colab_session: str = ""
    colab_endpoint: str = ""
    colab_auth: str = "oauth2"
    task: asyncio.Task | None = None

    @property
    def elapsed(self) -> float:
        return (self.finished if self.finished is not None else time.monotonic()) - self.started

    def tail(self, chars: int = 1800) -> str:
        raw = self.cap.bytes()
        if not raw: return ""
        text = plain(raw).strip()
        return text if len(text) <= chars else "…" + text[-chars:]


_CURRENT_JOB: contextvars.ContextVar[GpuJob | None] = contextvars.ContextVar("_CURRENT_JOB", default=None)
COLAB_HISTORY_DIR: Path | None = None   # optional test override for ~/.config/colab-cli/history


def _fmt_duration(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    if s < 60: return f"{s}s"
    m, rem = divmod(s, 60)
    return f"{m}m{rem:02d}s" if rem else f"{m}m"


def _wait_budget(seat, began: float | None = None) -> float:
    """Safe synchronous wait slice that stays well under the harness's MCP tool timeout (e.g. agy's 180s)."""
    waits = float(getattr(seat, "waits", None) or 900)
    spent = (time.monotonic() - began) if began is not None else 0.0
    cap = max(1.0, waits - 35.0 - spent)
    return min(float(WAIT_SLICE), cap)


def _colab_history_dir() -> Path:
    return COLAB_HISTORY_DIR if COLAB_HISTORY_DIR is not None else Path.home() / ".config" / "colab-cli" / "history"


def _ark_history_endpoints() -> set[str]:
    """Read Colab endpoints created by StasisArk from google-colab-cli's `ark-*.jsonl` history logs."""
    hdir = _colab_history_dir()
    if not hdir.is_dir():
        return set()
    found: set[str] = set()
    with contextlib.suppress(OSError):
        for p in hdir.glob("ark-*.jsonl"):
            if p.is_symlink() or not p.is_file():
                continue
            with contextlib.suppress(OSError):
                for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                    if not line.strip():
                        continue
                    with contextlib.suppress(ValueError):
                        ev = json.loads(line)
                        ep = ev.get("endpoint") if isinstance(ev, dict) and ev.get("event_type") == "session_created" else None
                        if isinstance(ep, str) and ep.strip():
                            found.add(ep.strip())
    return found


def _read_colab_endpoint(cfg_file: Path, session: str) -> str:
    """Read the server endpoint assigned to `session` from an isolated `colab` sessions.json file."""
    try:
        data = json.loads(cfg_file.read_text(encoding="utf-8"))
        entry = data.get(session) if isinstance(data, dict) else None
        if isinstance(entry, dict) and isinstance(entry.get("endpoint"), str):
            return entry["endpoint"].strip()
    except (OSError, ValueError):
        pass
    return ""


def _session_in_config(cfg_file: Path, session: str) -> bool:
    try:
        data = json.loads(cfg_file.read_text(encoding="utf-8"))
        return isinstance(data, dict) and session in data
    except (OSError, ValueError):
        return False


async def _shield_cleanup(coro) -> Any:
    """Run a cleanup coroutine to completion even if the enclosing task receives repeated cancellations."""
    task = asyncio.ensure_future(coro)
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True
    exc = None if task.cancelled() else task.exception()
    if cancelled:
        raise asyncio.CancelledError
    if exc is not None:
        raise exc
    return task.result() if not task.cancelled() else None


def _find_colab() -> str | None:
    """Locate Google's `colab` CLI, including ~/.local/bin where `uv tool install` places it."""
    path = os.pathsep.join(filter(None, (os.environ.get("PATH", os.defpath), str(Path.home() / ".local" / "bin"))))
    return shutil.which("colab", path=path)


def _colab_env() -> dict[str, str]:
    path = os.pathsep.join(filter(None, (os.environ.get("PATH", os.defpath), str(Path.home() / ".local" / "bin"))))
    return {**os.environ, "PATH": path, "NO_COLOR": "1", "PYTHONUNBUFFERED": "1"}


def _parse_targets(raw: Any, cfg: Any = None) -> tuple[str, dict[str, RemoteTarget]]:
    """Read `[compute]` from config plus the Bridge-managed `colab` target when `colab_compute != 'off'`."""
    env_path = str(raw.get("env") or "").strip() if isinstance(raw, dict) else ""
    targets: dict[str, RemoteTarget] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            if not isinstance(v, dict): continue
            kind = str(v.get("kind") or "ssh").lower()
            if kind == "ssh" and isinstance(v.get("host"), str) and v["host"].strip():
                targets[k] = RemoteTarget(
                    name=k, kind="ssh", host=v["host"].strip(), user=str(v.get("user") or "root").strip(),
                    port=int(v.get("port") or 22), key_file=str(v.get("key_file") or "").strip(),
                    dir=str(v.get("dir") or "/workspace/ark").strip() or "/workspace/ark",
                    about=str(v.get("about") or "").strip(), ask=bool(v.get("ask", False)),
                )
            elif kind == "colab":
                gpu = str(v.get("gpu") or (cfg.get("colab_gpu", "T4") if cfg else "T4")).strip().upper()
                tpu = str(v.get("tpu") or "").strip().upper()
                gpus = tuple(str(x).strip().upper() for x in (v.get("gpus") or ()) if str(x).strip())
                auth = str(v.get("auth") or "oauth2").strip().lower()
                if auth not in ("oauth2", "adc"): auth = "oauth2"
                targets[k] = RemoteTarget(
                    name=k, kind="colab", gpu=gpu if gpu in COLAB_GPU_ORDER else "T4",
                    tpu=tpu if tpu in COLAB_TPUS else "", gpus=gpus,
                    high_mem=bool(v.get("high_mem", False)), auth=auth,
                    about=str(v.get("about") or f"Google Colab cloud GPU ({tpu or gpu})").strip(),
                    ask=bool(v.get("ask", False)),
                )
    if cfg and "colab" not in targets:
        mode = str(cfg.get("colab_compute") or "off").lower()
        if mode in ("auto", "ask"):
            gpu = str(cfg.get("colab_gpu") or "T4").strip().upper()
            if gpu not in COLAB_GPU_ORDER: gpu = "T4"
            targets["colab"] = RemoteTarget(
                name="colab", kind="colab", gpu=gpu,
                about=f"Google Colab cloud GPU (default & max: {gpu}, zero conflict with local crew)",
                ask=(mode == "ask"),
            )
    return env_path, targets


def _select_colab_accel(target: RemoteTarget, requested: str = "") -> tuple[str, str]:
    """Validate and select a Colab accelerator strictly against allowed tiers (preventing silent A100 fallback)."""
    if target.tpu and not requested.strip():
        return "tpu", target.tpu
    if target.gpus:
        allowed = tuple(dict.fromkeys(["CPU", *(g for g in target.gpus if g in COLAB_GPUS or g in COLAB_TPUS)]))
    else:
        idx = COLAB_GPU_ORDER.index(target.gpu) if target.gpu in COLAB_GPU_ORDER else 1
        allowed = COLAB_GPU_ORDER[:idx + 1]
    want = requested.strip().upper() or target.gpu or "CPU"
    if want in COLAB_TPUS and (want == target.tpu or want in allowed):
        return "tpu", want
    if want not in allowed:
        raise ComputerError(f"Accelerator {requested!r} is not allowed on {target.name}. Allowed: {', '.join(allowed)}.")
    return ("cpu", "") if want == "CPU" else ("gpu", want)


def _parse_colab_usage(text: str) -> str:
    """Distill `colab usage` output into one short line."""
    bal = re.search(r"Current balance:\s*([^\n]+)", text, re.I)
    rate = re.search(r"Usage rate:\s*([^\n]+)", text, re.I)
    active = re.search(r"Active assignments:\s*(\d+)", text, re.I)
    if not bal: return ""
    bits = [bal[1].strip()]
    if rate: bits.append(rate[1].strip())
    if active: bits.append(f"{active[1]} active")
    return f"{bits[0]} ({', '.join(bits[1:])})" if len(bits) > 1 else bits[0]


class Compute:
    def __init__(self, ark):
        self.ark = ark
        self._pending: dict[int, PendingJob] = {}
        self._next_id = 0
        self._jobs: dict[int, GpuJob] = {}
        self._next_job_id = 0
        self._closing = False
        self._running: set[asyncio.subprocess.Process] = set()
        self._active_colab: dict[str, tuple[str, list[str], str, str, str]] = {}
        self._colab_usage_cache: tuple[float, str] = (0.0, "")

    def _colab_download_limit(self) -> int:
        return MAX_DOWNLOAD if MAX_DOWNLOAD != _DEFAULT_MAX_DOWNLOAD else int(self.ark.config.get("colab_download_mb", 1024)) << 20

    def _resolve_cradle(self, cradle: int, state: int | None = None) -> tuple[dict[str, Any], int, Path]:
        nursery = getattr(self.ark, "nursery", None)
        if not nursery: raise ComputerError("This ship has no nursery.")
        try: c = nursery._one(cradle)
        except Exception as e: raise ComputerError(str(e)) from None
        theirs = nursery.states(cradle)
        n = state or c["state"]
        if n not in theirs:
            raise ComputerError(f"There is no state {n} of \"{c['name']}\" in the nursery.")
        at = nursery.top / str(cradle) / str(n)
        if not at.is_dir():
            raise ComputerError(f"What lay in cradle {cradle} (state {n}) is not there any more.")
        return c, n, at

    def _spec(self) -> tuple[str, dict[str, RemoteTarget]]:
        return _parse_targets(self.ark.config.get("compute"), self.ark.config)

    def target_names(self) -> list[str]:
        return list(self._spec()[1])

    def default_where(self) -> str:
        _, targets = self._spec()
        if self.ark.config.get("gpu_compute", "auto") == "off" and "colab" in targets:
            return "colab"
        return "local"

    def cached_colab_usage(self) -> str:
        """Non-blocking cached Colab balance string for the Bridge reactor panel."""
        _, targets = self._spec()
        if not any(t.kind == "colab" for t in targets.values()): return ""
        at, text = self._colab_usage_cache
        if time.monotonic() - at > USAGE_TTL:
            with contextlib.suppress(RuntimeError):
                asyncio.get_running_loop().create_task(self.colab_usage())
        return text

    async def colab_usage(self, auth: str = "oauth2") -> str:
        """Fetch and cache `colab usage` balance when a Colab target is active."""
        at, cached = self._colab_usage_cache
        if cached and time.monotonic() - at < USAGE_TTL: return cached
        colab = _find_colab()
        if not colab: return ""
        try:
            args = [colab, *(["--auth", auth] if auth != "oauth2" else []), "usage"]
            p = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, env=_colab_env())
            out, _ = await asyncio.wait_for(p.communicate(), 10)
            parsed = _parse_colab_usage(out.decode("utf-8", "replace")) if p.returncode == 0 else ""
            self._colab_usage_cache = (time.monotonic(), parsed)
            return parsed
        except (OSError, TimeoutError):
            self._colab_usage_cache = (time.monotonic(), "")
            return ""

    def pending_view(self) -> list[dict[str, Any]]:
        return [{"id": p.id, "who": p.who, "where": p.where, "command": p.command[:240], "minutes": p.minutes, "ts": p.ts}
                for p in self._pending.values() if not p.decision.done()]

    def decide(self, id: int, allow: bool) -> bool:
        p = self._pending.get(id)
        if not p or p.decision.done(): return False
        p.decision.set_result(bool(allow))
        return True

    async def close(self) -> None:
        self._closing = True
        for p in list(self._pending.values()):
            if not p.decision.done(): p.decision.set_result(False)
        self._pending.clear()
        tasks = [j.task for j in self._jobs.values() if j.task and not j.task.done()]
        for t in tasks:
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if self._running:
            procs = list(self._running)
            await _shield_cleanup(asyncio.gather(*(_kill_proc(p) for p in procs), return_exceptions=True))
        if self._active_colab:
            entries = list(self._active_colab.items())
            async def _stop_residual(session: str, entry: tuple[str, list[str], str, str, str]) -> None:
                colab, base_args, auth, _, endpoint = entry
                try:
                    ok = await _colab_stop(colab, base_args, session, endpoint=endpoint, auth=auth)
                    if ok and endpoint:
                        self._forget_colab_endpoint(endpoint)
                finally:
                    self._active_colab.pop(session, None)
            await _shield_cleanup(asyncio.gather(*(_stop_residual(s, e) for s, e in entries), return_exceptions=True))

    def _is_local_mind(self, seat) -> bool:
        """True when the caller's own mind runs on this machine's local GPU."""
        clock = getattr(self.ark, "clock", None)
        if clock and callable(getattr(clock, "at_home", None)):
            return bool(clock.at_home(seat))
        mind = getattr(getattr(seat, "file", None), "mind", None)
        endpoints = getattr(self.ark.config, "endpoints", None)
        ep = endpoints.get(getattr(mind, "endpoint", None) or "") if mind and isinstance(endpoints, dict) else None
        return bool(ep and ep.gpu)

    def _colab_store_map(self) -> dict[str, dict[str, Any]]:
        store = getattr(self.ark, "store", None)
        if not store or not callable(getattr(store, "get", None)):
            return {}
        with contextlib.suppress(Exception):
            val = store.get("colab:endpoints", {})
            if isinstance(val, dict):
                return dict(val)
        return {}

    def _remember_colab_endpoint(self, endpoint: str, session: str, who: str) -> None:
        if not endpoint:
            return
        store = getattr(self.ark, "store", None)
        if not store or not callable(getattr(store, "set", None)):
            return
        with contextlib.suppress(Exception):
            cur = self._colab_store_map()
            cur[endpoint] = {"session": session, "who": who, "ts": time.time()}
            if len(cur) > 200:
                for old in sorted(cur, key=lambda k: cur[k].get("ts", 0))[:-200]:
                    cur.pop(old, None)
            store.set("colab:endpoints", cur)

    def _forget_colab_endpoint(self, endpoint: str) -> None:
        if not endpoint:
            return
        store = getattr(self.ark, "store", None)
        if not store or not callable(getattr(store, "set", None)):
            return
        with contextlib.suppress(Exception):
            cur = self._colab_store_map()
            if cur.pop(endpoint, None) is not None:
                store.set("colab:endpoints", cur)

    def _prune_colab_store(self, keep_endpoints: set[str]) -> None:
        store = getattr(self.ark, "store", None)
        if not store or not callable(getattr(store, "set", None)):
            return
        with contextlib.suppress(Exception):
            cur = self._colab_store_map()
            fresh = {ep: meta for ep, meta in cur.items() if ep in keep_endpoints}
            if len(fresh) != len(cur):
                store.set("colab:endpoints", fresh)

    def _seat_jobs(self, who: str) -> list[GpuJob]:
        """Active running jobs first, then uncollected finished jobs (newest first)."""
        running = sorted((j for j in self._jobs.values() if j.who == who and j.status == "running"), key=lambda j: -j.id)
        waiting = sorted((j for j in self._jobs.values() if j.who == who and j.status != "running" and not j.collected), key=lambda j: -j.id)
        return [*running, *waiting]

    def _running_for(self, who: str, where: str = "") -> GpuJob | None:
        for j in sorted(self._jobs.values(), key=lambda x: -x.id):
            if j.who == who and j.status == "running" and (not where or j.where == where):
                return j
        return None

    def _find_job(self, who: str, *, where: str = "", job_id: int | None = None) -> GpuJob | None:
        if job_id is not None:
            j = self._jobs.get(job_id)
            return j if j and j.who == who else None
        where = (where or "").strip()
        for j in self._seat_jobs(who):
            if not where or j.where == where:
                return j
        return None

    def _other_colab_active(self, who: str) -> bool:
        if any(j.who != who and j.kind == "colab" and j.status == "running" for j in self._jobs.values()):
            return True
        return any(owner != who for _, _, _, owner, _ in self._active_colab.values())

    def _prune_jobs(self) -> None:
        collected = [jid for jid, j in sorted(self._jobs.items()) if j.status != "running" and j.collected]
        for jid in collected[:-40]:
            self._jobs.pop(jid, None)
        uncollected = [jid for jid, j in sorted(self._jobs.items()) if j.status != "running" and not j.collected]
        for jid in uncollected[:-100]:
            self._jobs.pop(jid, None)

    def peek(self, seat, *, where: str = "", job_id: int | None = None) -> tuple[bool, str]:
        """Return `(hers, shown_where)` for screen privacy before checking or stopping a job."""
        j = self._find_job(seat.id, where=where, job_id=job_id)
        if j: return j.hers, j.where
        return False, (where or "").strip() or self.default_where()

    def status_text(self, colab_bal: str = "", seat=None) -> str:
        """Human-readable summary of available GPU compute (and the caller's tracked jobs) for a crew member."""
        mode = self.ark.config.get("gpu_compute", "auto")
        max_min = int(self.ark.config.get("gpu_job_minutes", 15))
        env_path, targets = self._spec()
        lines = []
        if seat is not None and (mine := self._seat_jobs(seat.id)):
            lines.append("Your GPU jobs:")
            multi = len(mine) > 1
            for j in mine:
                ref = f", job={j.id}" if multi else ""
                if j.status == "running":
                    lines.append(f'- Job #{j.id} ({j.label}): running ({j.phase}, {_fmt_duration(j.elapsed)} / {j.minutes}m). Call `gpu_run(do="check"{ref})` to wait for results or `gpu_run(do="stop"{ref})` to cancel.')
                elif j.status == "error":
                    lines.append(f'- Job #{j.id} ({j.label}): failed after {_fmt_duration(j.elapsed)} (uncollected). Call `gpu_run(do="check"{ref})` to see what went wrong.')
                else:
                    lines.append(f'- Job #{j.id} ({j.label}): {j.status} in {_fmt_duration(j.elapsed)} (uncollected). Call `gpu_run(do="check"{ref})` to collect output and files.')
        r = self.ark.reactor.status if self.ark.reactor else {}
        card = f"{r.get('free_mb', 0) / 1024:.1f} GB free of {r.get('total_mb', 0) / 1024:.1f} GB" if r.get("total_mb") else "card status not visible"
        how = {"auto": "available when the reactor is started", "ask": "available with captain approval on the bridge", "off": "switched off on the bridge"}.get(mode, mode)
        lines.append(f"Local GPU (`where: local`): {how} (up to {max_min} minutes per job; {card}; reactor is {'started' if r.get('open') or r.get('mode') == 'auto' else 'cold'}).")
        if mode != "off":
            if env_path and Path(env_path).expanduser().is_dir():
                lines.append("A shared read-only ML environment is mounted at /opt/gpu-env (on PATH).")
            else:
                lines.append("Local GPU jobs have your home folder (~), /ark/shared, and CUDA devices, with no internet; install packages into a venv in your cabin `shell` first.")
        if targets:
            lines.append("Cloud / external compute targets (zero conflict with local crew):")
            for t in targets.values():
                if t.kind == "colab":
                    bal = f" — balance: {colab_bal}" if colab_bal else ""
                    ask = " [requires captain approval]" if t.ask else ""
                    lines.append(f"- `{t.name}` (Google Colab): {t.about}{bal}{ask}. Pass `folder` (e.g. ~/my_project) or `cradle` (from the nursery) to sync files out and pull results back.")
                else:
                    lines.append(f"- `{t.name}` ({t.kind}, e.g. RunPod): {t.about or t.host}. Pass `folder` or `cradle` to sync files out and pull results back.")
        else:
            lines.append("No cloud/external GPU targets (Google Colab or RunPod) are enabled yet. The captain can enable Google Colab on the bridge or configure a RunPod/SSH target in ark.toml.")
        lines.append('Long jobs continue cleanly in the background if they take longer than ~2 minutes; use `gpu_run(do="check")` to wait and collect results or `gpu_run(do="stop")` to cancel (or clear an orphaned Colab session).')
        lines.append("Tip: pass `cradle` (and optional `state`) to mount a nursery cradle read-only at `/cradle` on local GPU, or sync it directly to Colab/RunPod.")
        return "\n".join(lines)

    async def status_text_async(self, seat=None) -> str:
        _, targets = self._spec()
        colab_t = next((t for t in targets.values() if t.kind == "colab"), None)
        bal = await self.colab_usage(colab_t.auth) if colab_t else ""
        return self.status_text(bal, seat=seat)

    async def run(self, seat, command: str, *, where: str = "", minutes: int | None = None, folder: str = "", gpu: str = "", cradle: int | None = None, state: int | None = None, wait: bool = True) -> str:
        """Run a GPU compute command on the local card, Google Colab, or a configured SSH/RunPod target.

        Long-running jobs run in a managed background task and hand off cleanly before client MCP timeouts
        so the remote runtime is never orphaned; call `check` to collect or `stop` to cancel.
        """
        if self._closing:
            raise ComputerError("The ship is shutting down, so no new GPU jobs can start.")
        began = time.monotonic()
        command = command.replace("\0", "").strip()
        if not command: raise ComputerError("Say what command to run.")
        if len(command.encode()) > 100_000: raise ComputerError("That command is too long. Write it to a script file first, then run the file.")
        cradle_info = self._resolve_cradle(cradle, state) if cradle is not None else None
        env_path, targets = self._spec()
        where = (where or "").strip() or self.default_where()

        if existing := self._running_for(seat.id, where):
            raise ComputerError(
                f"You already have GPU job #{existing.id} running on {existing.label} ({_fmt_duration(existing.elapsed)} elapsed, phase: {existing.phase}). "
                f'Call `gpu_run(do="check", job={existing.id})` to wait for its results or `gpu_run(do="stop", job={existing.id})` to stop it first.'
            )

        sync_local = False
        if where == "local":
            max_min = max(1, int(self.ark.config.get("gpu_job_minutes", 15)))
            want_min = max(1, min(int(minutes or max_min), max_min))
            mode = self.ark.config.get("gpu_compute", "auto")
            if mode == "off":
                hint = f" Use `where: {next(iter(targets))}` instead." if targets else " Ask the captain if you would like to borrow the card."
                raise ComputerError(f"Local GPU compute is switched off in the bridge settings.{hint}")
            sync_local = self._is_local_mind(seat)
            if sync_local and not wait:
                raise ComputerError("Your own mind shares the local graphics card, so local GPU jobs cannot run in the background while you keep thinking. Omit `wait: false` (it will run to completion and reload your mind cleanly) or use Google Colab / another external target.")
            if mode == "ask": await self._ask_captain(seat, where, command, want_min)
            kind, label = "local", "local GPU"
            def runner():
                if cradle_info: return self._run_local(seat, command, want_min, env_path, cradle_dir=cradle_info[2])
                return self._run_local(seat, command, want_min, env_path)
        else:
            target = targets.get(where)
            if not target:
                known = ", ".join(["local", *targets])
                raise ComputerError(f"There is no compute target called {where}. Available: {known}. Ask the captain to enable Google Colab on the bridge or configure a RunPod/SSH target.")
            if target.kind == "colab":
                max_min = max(1, int(self.ark.config.get("colab_job_minutes", 30)))
                want_min = max(1, min(int(minutes or max_min), max_min))
                accel_kind, accel_val = _select_colab_accel(target, gpu)
                if target.ask:
                    await self._ask_captain(seat, f"{where} ({accel_val or 'CPU'})", command, want_min)
                kind, label = "colab", f"Google Colab {accel_val or 'CPU'}"
                def runner():
                    return self._run_colab(seat, target, command, want_min, folder, accel_kind, accel_val, cradle_info=cradle_info)
            else:
                max_min = 240
                want_min = max(1, min(int(minutes or int(self.ark.config.get("gpu_job_minutes", 15))), max_min))
                if target.ask or self.ark.config.get("gpu_compute") == "ask":
                    await self._ask_captain(seat, where, command, want_min)
                kind, label = "ssh", target.name
                def runner():
                    return self._run_ssh(seat, target, command, want_min, folder, cradle_info=cradle_info)

        if self._closing:
            raise ComputerError("The ship is shutting down, so no new GPU jobs can start.")
        if existing := self._running_for(seat.id, where):
            raise ComputerError(
                f"You already have GPU job #{existing.id} running on {existing.label} ({_fmt_duration(existing.elapsed)} elapsed, phase: {existing.phase}). "
                f'Call `gpu_run(do="check", job={existing.id})` to wait for its results or `gpu_run(do="stop", job={existing.id})` to stop it first.'
            )

        self._next_job_id += 1
        job = GpuJob(
            id=self._next_job_id, who=seat.id, seat=seat, where=where, kind=kind, label=label,
            command=command, minutes=want_min, hers=memory.hers(command, folder),
        )
        self._jobs[job.id] = job
        job.task = asyncio.get_running_loop().create_task(self._drive_job(job, runner), name=f"gpu:{seat.id}:{job.id}")

        if sync_local:
            # A local-GPU mind's own model is unloaded during `reactor.compute_shift`, so never detach into the background
            job.waiters += 1
            try:
                await asyncio.shield(job.task)
            except asyncio.CancelledError:
                if not job.task.done():
                    job.task.cancel()
                    await _shield_cleanup(asyncio.gather(job.task, return_exceptions=True))
                job.collected = True
                self._prune_jobs()
                raise
            finally:
                job.waiters = max(0, job.waiters - 1)
            return self._collect(job)

        if not wait:
            job.waiters += 1
            cancelled = False
            try:
                await asyncio.sleep(0)
            except asyncio.CancelledError:
                cancelled = True
                job.detached = True
                raise
            finally:
                job.waiters = max(0, job.waiters - 1)
                if cancelled:
                    self._maybe_schedule_notify(job)
            if job.task.done():
                return self._collect(job)
            job.detached = True
            return self._running_report(job, started_bg=True)

        return await self._await_slice(job, _wait_budget(seat, began))

    async def check(self, seat, *, where: str = "", job_id: int | None = None) -> str:
        """Wait up to one safe slice for a running GPU job, or collect a finished job's output and files."""
        began = time.monotonic()
        j = self._find_job(seat.id, where=where, job_id=job_id)
        if not j:
            if job_id is not None:
                raise ComputerError(f"There is no GPU job #{job_id} of yours.")
            return "You have no active or uncollected GPU job right now."
        if j.status != "running" or not j.task or j.task.done():
            if j.collected:
                return f"GPU job #{j.id} ({j.label}) already finished ({j.status}) and its output was collected."
            return self._collect(j)
        return await self._await_slice(j, _wait_budget(seat, began))

    async def stop(self, seat, *, where: str = "", job_id: int | None = None) -> str:
        """Cancel the caller's active GPU job (releasing its runtime cleanly), or clear an orphaned Colab session."""
        where = (where or "").strip()
        if job_id is not None:
            j = self._jobs.get(job_id)
            if not j or j.who != seat.id:
                raise ComputerError(f"There is no GPU job #{job_id} of yours.")
            if j.status != "running" or not j.task or j.task.done():
                return f"GPU job #{j.id} ({j.label}) has already ended ({j.status})."
            return await self._cancel_job(j)

        running = [j for j in sorted(self._jobs.values(), key=lambda x: -x.id) if j.who == seat.id and j.status == "running" and (not where or j.where == where)]
        if len(running) > 1:
            listed = ", ".join(f"#{j.id} ({j.where})" for j in running)
            raise ComputerError(f"You have multiple active GPU jobs: {listed}. Pass `job` or `where` to say which one to stop.")
        if len(running) == 1:
            return await self._cancel_job(running[0])

        _, targets = self._spec()
        if where == "local":
            return "You have no active local GPU job running right now."
        if where:
            target = targets.get(where)
            if not target:
                known = ", ".join(["local", *targets])
                raise ComputerError(f"There is no compute target called {where}. Available: {known}.")
            if target.kind != "colab":
                return f"You have no active GPU job running on {where} right now."
        else:
            target = next((t for t in targets.values() if t.kind == "colab"), None)
            if not target:
                return "You have no active GPU job running right now."

        if self._other_colab_active(seat.id):
            raise ComputerError("You have no active GPU job, and another crewmate currently has an active Colab job running, so the ship will not stop remote Colab sessions right now.")
        return await self._stop_orphaned_colab(target, seat.id)

    async def _cancel_job(self, job: GpuJob) -> str:
        task = job.task
        if task and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if job.status in ("done", "error"):
            return self._collect(job)
        job.collected = True
        self._prune_jobs()
        release = " and released the Colab runtime" if job.kind == "colab" else ""
        tail = job.tail(1500)
        msg = f"Stopped GPU job #{job.id} ({job.label}) after {_fmt_duration(job.elapsed)}{release}."
        return f"{tail}\n{msg}" if tail else msg

    def _maybe_schedule_notify(self, job: GpuJob) -> None:
        if job.task and job.task.done() and not self._closing and not job.collected and job.waiters == 0 and job.status != "stopped" and not job.notified:
            job.notified = True
            asyncio.get_running_loop().create_task(self._notify_finished(job), name=f"gpu-notify:{job.who}:{job.id}")

    async def _await_slice(self, job: GpuJob, slice_sec: float) -> str:
        assert job.task is not None
        job.waiters += 1
        cancelled = False
        try:
            done, _ = await asyncio.wait({job.task}, timeout=max(0.0, slice_sec))
        except asyncio.CancelledError:
            # The caller's MCP request disconnected or timed out — keep the background job alive so it finishes and cleans up!
            cancelled = True
            job.detached = True
            raise
        finally:
            job.waiters = max(0, job.waiters - 1)
            if cancelled:
                self._maybe_schedule_notify(job)
        if done or job.task.done():
            return self._collect(job)
        job.detached = True
        return self._running_report(job)

    def _collect(self, job: GpuJob) -> str:
        job.collected = True
        self._prune_jobs()
        if job.status == "error":
            raise ComputerError(job.error or "The GPU job failed.")
        return job.result

    def _running_report(self, job: GpuJob, *, started_bg: bool = False) -> str:
        verb = "started in the background" if started_bg else "is still running in the background"
        lines = [f"GPU job #{job.id} ({job.label}) {verb} ({_fmt_duration(job.elapsed)} elapsed, {job.minutes}m limit, phase: {job.phase})."]
        if tail := job.tail(1800):
            lines.append(f"Latest output:\n{tail}")
        lines.append('Call `gpu_run(do="check")` to wait for it to finish and collect its output and files, or `gpu_run(do="stop")` to stop it and release the runtime.')
        return "\n".join(lines)

    async def _drive_job(self, job: GpuJob, runner) -> None:
        token = _CURRENT_JOB.set(job)
        try:
            job.result = await runner()
            job.status = "done"
            job.phase = "done"
        except asyncio.CancelledError:
            job.status = "stopped"
            job.phase = "stopped"
            tail = job.tail(2000)
            release = "; runtime released" if job.kind == "colab" else ""
            note = f"(stopped after {_fmt_duration(job.elapsed)} on {job.label}{release})"
            job.result = "\n".join(x for x in (tail, note) if x)
        except ComputerError as e:
            job.status = "error"
            job.phase = "failed"
            job.error = str(e)
        except Exception as e:
            log.exception("GPU job #%s (%s) failed unexpectedly", job.id, job.who)
            job.status = "error"
            job.phase = "failed"
            job.error = f"The GPU job stopped unexpectedly ({type(e).__name__}: {e})."
        finally:
            job.finished = time.monotonic()
            _CURRENT_JOB.reset(token)
            self._prune_jobs()
            if not self._closing and job.detached and not job.collected and job.waiters == 0 and job.status != "stopped" and not job.notified:
                job.notified = True
                await self._notify_finished(job)

    async def _notify_finished(self, job: GpuJob) -> None:
        if self._closing:
            return
        with contextlib.suppress(Exception):
            seat = job.seat
            if job.status == "error":
                notice = f'(Your GPU job #{job.id} on {job.label} stopped with an error after {_fmt_duration(job.elapsed)}. Call `gpu_run(do="check", job={job.id})` to see what went wrong.)'
            else:
                notice = f'(Your GPU job #{job.id} on {job.label} finished after {_fmt_duration(job.elapsed)}. Call `gpu_run(do="check", job={job.id})` to collect its output and files.)'
            nudged = False
            if callable(getattr(seat, "nudge", None)):
                with contextlib.suppress(Exception):
                    nudged = bool(await seat.nudge(notice))
            if not nudged and isinstance(getattr(seat, "news", None), list):
                seat.news = [*seat.news[-59:], f"{words.clock()} {notice}"]
                if getattr(seat, "state", None) == "awake" and not getattr(seat, "busy", False) and isinstance(getattr(seat, "free_at", None), (int, float)):
                    seat.free_at = min(seat.free_at, time.time() + 15)

    async def _stop_orphaned_colab(self, target: RemoteTarget, who: str) -> str:
        colab = _find_colab()
        if not colab:
            raise ComputerError("Google Colab CLI (`colab`) is not installed on the host. The captain can install it with `uv tool install google-colab-cli`.")
        env = _colab_env()
        auth_args = ["--auth", target.auth] if target.auth != "oauth2" else []
        code, out = await self._run_colab_step([colab, *auth_args, "sessions"], timeout=25, env=env)
        text = plain(out).strip()
        if code != 0:
            raise ComputerError(f"Could not check remote Colab sessions: {text[-300:] or f'exit code {code}'}")

        # `colab sessions` formats each server assignment as: [name] endpoint | Hardware: X | Shape: Y | Variant: Z
        found = re.findall(r"^\[([^\]]+)\]\s+(\S+)\s+\|\s*Hardware:", text, re.M)
        tracked_endpoints = {ep for _, _, _, _, ep in self._active_colab.values() if ep}
        live_endpoints = {ep for _, ep in found}
        self._prune_colab_store(live_endpoints | tracked_endpoints)
        if not found:
            self._colab_usage_cache = (0.0, "")
            return "You have no active GPU job, and no active Colab sessions were found on the server."

        # Only stop sessions with verified StasisArk provenance (ark-* name, persisted store, or ark-*.jsonl CLI history).
        # Never touch unknown `[?]` or named non-Ark runtimes (e.g. the captain's own browser/VS Code/CLI sessions).
        ark_endpoints = set(self._colab_store_map()) | _ark_history_endpoints()
        orphans = [(name, ep) for name, ep in found if ep not in tracked_endpoints and (name.startswith("ark-") or ep in ark_endpoints)]
        external = [(name, ep) for name, ep in found if ep not in tracked_endpoints and not (name.startswith("ark-") or ep in ark_endpoints)]

        if not orphans:
            if external:
                n = len(external)
                named = [name for name, _ in external if name != "?"]
                detail = f" ({', '.join(named)})" if named else ""
                return (
                    f"You have no active GPU job, and no orphaned StasisArk Colab sessions were found "
                    f"({n} external Colab session{'' if n == 1 else 's'}{detail} active outside the ship "
                    f"{'was' if n == 1 else 'were'} left alone; ask the captain if one needs to be stopped)."
                )
            return "You have no active GPU job; all active Colab sessions belong to running jobs."

        stopped, failed = [], []
        for _, ep in orphans:
            if self._other_colab_active(who) or any(e == ep for _, _, _, _, e in self._active_colab.values()):
                raise ComputerError("Another crewmate started an active Colab job in the meantime, so the ship stopped clearing remote sessions.")
            ok = await _shield_cleanup(_colab_stop(colab, auth_args, ep, auth=target.auth))
            if ok:
                self._forget_colab_endpoint(ep)
                stopped.append(ep)
            else:
                failed.append(ep)

        self._colab_usage_cache = (0.0, "")
        if stopped and not failed:
            s = "" if len(stopped) == 1 else "s"
            extra = ""
            if external:
                n = len(external)
                extra = f" (Left {n} external Colab session{'' if n == 1 else 's'} outside the ship alone.)"
            return f"Cleared {len(stopped)} orphaned Colab session{s} ({', '.join(stopped)}). You can start a fresh Colab job now.{extra}"
        if stopped:
            return f"Cleared {len(stopped)} orphaned Colab session(s) ({', '.join(stopped)}), but could not stop {', '.join(failed)}."
        raise ComputerError(f"Found orphaned Colab session(s) ({', '.join(failed)}), but stopping them failed.")

    async def _ask_captain(self, seat, where: str, command: str, minutes: int) -> None:
        self._next_id += 1
        job = PendingJob(self._next_id, seat.id, where, command, minutes)
        self._pending[job.id] = job
        short_cmd = " ".join(command.split())[:120]
        self.ark.bus.emit("ship", "ark", None, text=f"{seat.name} asks to borrow {'the GPU' if where == 'local' else where} ({minutes} min): `{short_cmd}` — allow or decline on the bridge.", level="info", about=seat.id)
        wait_cap = min(APPROVE_WAIT, max(10.0, float(getattr(seat, "waits", None) or 900) - 25.0))
        try:
            ok = await asyncio.wait_for(job.decision, wait_cap)
        except TimeoutError:
            raise ComputerError("The captain did not answer the GPU request in time. Try again when they are at the bridge.") from None
        finally:
            self._pending.pop(job.id, None)
        if not ok:
            raise ComputerError("The captain declined that GPU request for now.")

    # ---- Google Colab cloud GPU -------------------------------------------------
    async def _run_colab(self, seat, target: RemoteTarget, command: str, minutes: int, folder: str, accel_kind: str, accel_val: str, *, cradle_info: tuple[dict[str, Any], int, Path] | None = None) -> str:
        colab = _find_colab()
        if not colab:
            raise ComputerError("Google Colab CLI (`colab`) is not installed on the host. The captain can install it with `uv tool install google-colab-cli`.")
        local_dir = _resolve_project_dir(seat, self.ark.paths.shared, folder) if folder else None
        dl_limit = self._colab_download_limit()
        session = f"ark-{seat.id}-{secrets.token_hex(4)}"
        env = _colab_env()
        began = time.monotonic()
        job = _CURRENT_JOB.get()
        if job:
            job.colab_session = session
            job.colab_auth = target.auth
            job.phase = "starting Colab runtime"

        tmp_path = Path(tempfile.mkdtemp(prefix="ark-colab-"))
        cfg_file = tmp_path / "sessions.json"
        base_args = ["--config", str(cfg_file), *(["--auth", target.auth] if target.auth != "oauth2" else [])]
        created = False
        endpoint = ""
        timed_out = False
        exec_code: int | None = 0
        exec_out = b""
        pull_note = ""

        self._active_colab[session] = (colab, base_args, target.auth, seat.id, "")
        try:
            # 1. Provision isolated remote Colab VM
            new_args = [colab, *base_args, "new", "-s", session]
            if accel_kind == "gpu": new_args += ["--gpu", accel_val]
            elif accel_kind == "tpu": new_args += ["--tpu", accel_val]
            if target.high_mem: new_args.append("--high-mem")
            code, out = await self._run_colab_step(new_args, timeout=120, env=env)
            endpoint = _read_colab_endpoint(cfg_file, session)
            if endpoint:
                self._remember_colab_endpoint(endpoint, session, seat.id)
            if code != 0:
                msg = plain(out).strip()[-500:] or f"exit code {code}"
                raise ComputerError(f"Could not start a Google Colab runtime ({accel_val or 'CPU'}): {msg}")

            created = True
            self._active_colab[session] = (colab, base_args, target.auth, seat.id, endpoint)
            if job: job.colab_endpoint = endpoint

            # 2. Upload project folder and/or nursery cradle tarball
            work_src = local_dir or (cradle_info[2] if cradle_info else None)
            if work_src:
                if job: job.phase = "uploading files"
                in_tar = tmp_path / "in.tar.gz"
                await asyncio.to_thread(_pack_folder, work_src, in_tar, max(MAX_UPLOAD, dl_limit))
                uc, uo = await self._run_colab_step([colab, *base_args, "upload", "-s", session, str(in_tar), "/content/_ark_in.tar.gz"], timeout=180, env=env)
                if uc != 0:
                    raise ComputerError(f"Could not upload project folder to Colab: {plain(uo).strip()[-300:]}")
            if local_dir and cradle_info:
                if job: job.phase = "uploading cradle"
                c_tar = tmp_path / "cradle.tar.gz"
                await asyncio.to_thread(_pack_folder, cradle_info[2], c_tar, max(MAX_UPLOAD, dl_limit))
                uc, uo = await self._run_colab_step([colab, *base_args, "upload", "-s", session, str(c_tar), "/content/_ark_cradle.tar.gz"], timeout=180, env=env)
                if uc != 0:
                    raise ComputerError(f"Could not upload nursery cradle to Colab: {plain(uo).strip()[-300:]}")

            # 3. Upload shell script and execute via driver (exact exit-code propagation, no IPython escaping bugs)
            if job: job.phase = "uploading script"
            run_sh = tmp_path / "run.sh"
            run_sh.write_text(command + "\n", encoding="utf-8")
            uc, uo = await self._run_colab_step([colab, *base_args, "upload", "-s", session, str(run_sh), "/content/_ark_run.sh"], timeout=60, env=env)
            if uc != 0:
                raise ComputerError(f"Could not upload command script to Colab: {plain(uo).strip()[-300:]}")

            driver = tmp_path / "driver.py"
            driver.write_text(_COLAB_DRIVER, encoding="utf-8")
            if job: job.phase = "running"
            exec_args = [colab, *base_args, "exec", "-s", session, "--timeout", str(minutes * 60), "-f", str(driver)]
            exec_code, exec_out, timed_out = await self._run_colab_exec(exec_args, timeout=minutes * 60 + 30, env=env, cap=job.cap if job else None)

            # 4. Pack and download outputs back into her project folder (or a fresh ~/from-the-nursery/<slug>-run folder)
            if work_src and not timed_out:
                if job: job.phase = "downloading outputs"
                pack_py = tmp_path / "pack.py"
                pack_py.write_text(_COLAB_PACK % dl_limit, encoding="utf-8")
                pc, po = await self._run_colab_step([colab, *base_args, "exec", "-s", session, "--timeout", "120", "-f", str(pack_py)], timeout=130, env=env)
                if pc == 0:
                    out_tar = tmp_path / "out.tar.gz"
                    dc, do = await self._run_colab_step([colab, *base_args, "download", "-s", session, "/content/_ark_out.tar.gz", str(out_tar)], timeout=240, env=env)
                    if dc == 0 and out_tar.is_file():
                        if local_dir:
                            await asyncio.to_thread(_unpack_folder, out_tar, local_dir, dl_limit)
                        else:
                            pull_dir, pull_label = _fresh_run_dir(seat.home, slug(cradle_info[0]["name"]))
                            await asyncio.to_thread(_unpack_folder, out_tar, pull_dir, dl_limit)
                            pull_note = f"\n(Outputs saved to {pull_label}.)"
                    else:
                        pull_note = f"\n(Downloading outputs from Colab failed: {plain(do).strip()[-200:]})"
                else:
                    pull_note = f"\n(Packing outputs on Colab failed: {plain(po).strip()[-200:]})"
        finally:
            # 5. ALWAYS release the Colab VM before deleting `cfg_file`, shielded against CancelledError
            if job: job.phase = "releasing runtime"
            async def _cleanup() -> None:
                try:
                    ep = endpoint or _read_colab_endpoint(cfg_file, session)
                    if ep:
                        self._remember_colab_endpoint(ep, session, seat.id)
                    if created or ep or _session_in_config(cfg_file, session):
                        stopped = await _colab_stop(colab, base_args, session, endpoint=ep, auth=target.auth)
                        if stopped and ep:
                            self._forget_colab_endpoint(ep)
                finally:
                    self._active_colab.pop(session, None)
                    self._colab_usage_cache = (0.0, "")
                    shutil.rmtree(tmp_path, ignore_errors=True)
            await _shield_cleanup(_cleanup())

        elapsed = time.monotonic() - began
        text = plain(exec_out).rstrip()
        label = f"Google Colab {accel_val or 'CPU'}"
        if timed_out:
            return "\n".join(x for x in (text, f"(stopped after {minutes} minutes on {label}; runtime released)") if x)
        tail = f"(exit code {exec_code}, {elapsed:.1f}s on {label}; runtime released)" if exec_code else f"(finished in {elapsed:.1f}s on {label}; runtime released)"
        return "\n".join(x for x in (text or "(no output)", tail) if x) + pull_note

    async def _run_colab_step(self, argv: list[str], *, timeout: float, env: dict[str, str]) -> tuple[int, bytes]:
        p = await asyncio.create_subprocess_exec(
            *argv, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            env=env, start_new_session=True,
        )
        self._running.add(p)
        cap = _Cap(MAX_OUTPUT)
        try:
            await asyncio.wait_for(cap.read(p.stdout), timeout)
            await asyncio.wait_for(p.wait(), 10)
            return p.returncode or 0, cap.bytes()
        except TimeoutError:
            await _shield_cleanup(_kill_proc(p))
            return 124, cap.bytes() + b"\n(timed out)"
        except asyncio.CancelledError:
            await _shield_cleanup(_kill_proc(p))
            raise
        finally:
            self._running.discard(p)

    async def _run_colab_exec(self, argv: list[str], *, timeout: float, env: dict[str, str], cap: _Cap | None = None) -> tuple[int | None, bytes, bool]:
        p = await asyncio.create_subprocess_exec(
            *argv, stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            env=env, start_new_session=True,
        )
        self._running.add(p)
        cap, timed_out = cap or _Cap(MAX_OUTPUT), False
        try:
            await asyncio.wait_for(cap.read(p.stdout), timeout)
            await asyncio.wait_for(p.wait(), 10)
        except TimeoutError:
            timed_out = True
            await _shield_cleanup(_kill_proc(p))
        except asyncio.CancelledError:
            await _shield_cleanup(_kill_proc(p))
            raise
        finally:
            self._running.discard(p)
        return p.returncode, cap.bytes(), timed_out

    # ---- local GPU shift --------------------------------------------------------
    async def _run_local(self, seat, command: str, minutes: int, env_path: str, *, cradle_dir: Path | None = None) -> str:
        if not self.ark.reactor or not hasattr(self.ark.reactor, "compute_shift"):
            raise ComputerError("Local GPU compute is not available on this reactor.")
        if not has("bwrap"): raise ComputerError("GPU compute needs bubblewrap (bwrap), which is not installed.")
        devs = _nvidia_devices()
        if not devs: raise ComputerError("No NVIDIA GPU device was found on this machine.")

        proc_holder: list[asyncio.subprocess.Process | None] = [None]
        interrupted = False

        async def cancel() -> None:
            nonlocal interrupted
            interrupted = True
            if p := proc_holder[0]: await _shield_cleanup(_kill_proc(p))

        label = " ".join(command.split())[:60]
        job = _CURRENT_JOB.get()
        if job: job.phase = "waiting for local GPU"
        try:
            async with self.ark.reactor.compute_shift(seat, label, cancel):
                return await self._exec_local_bwrap(seat, command, minutes * 60, env_path, devs, proc_holder, lambda: interrupted, cradle_dir=cradle_dir)
        except ReactorBusy as e:
            raise ComputerError(str(e)) from None

    async def _exec_local_bwrap(self, seat, command: str, timeout: float, env_path: str, devs: list[str], proc_holder: list, was_interrupted, *, cradle_dir: Path | None = None) -> str:
        fds: list[int] = []
        began = time.monotonic()
        job = _CURRENT_JOB.get()
        if job: job.phase = "running"
        under = await limits(int(self.ark.config.get("box_memory_gb", 6)) * 2, int(self.ark.config.get("box_cpu_pct", 400)))
        scope = [*under, f"--unit=ark-gpu-{seat.id}-{secrets.token_hex(4)}", f"--description={seat.name}'s GPU compute job", "--"] if under else []
        try:
            walls = self._local_walls(seat, fds, env_path, devs, cradle_dir=cradle_dir)
            fds.append(_paper("\0".join(walls) + "\0"))
            p = await asyncio.create_subprocess_exec(
                *scope, "/usr/bin/env", "-i", has("bwrap"), "--args", str(fds[-1]), "--", "/bin/bash", "-s",
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                pass_fds=fds, env=_bus(), start_new_session=True,
            )
            proc_holder[0] = p
            self._running.add(p)
        except BaseException:
            for fd in fds: os.close(fd)
            raise
        for fd in fds: os.close(fd)

        timed_out, cap = False, job.cap if job else _Cap(MAX_OUTPUT)
        try:
            if p.stdin:
                p.stdin.write((command + "\n").encode("utf-8"))
                p.stdin.close()
            await asyncio.wait_for(cap.read(p.stdout), timeout)
            await asyncio.wait_for(p.wait(), 5)
        except TimeoutError:
            timed_out = True
            await _shield_cleanup(_kill_proc(p))
        except asyncio.CancelledError:
            await _shield_cleanup(_kill_proc(p))
            raise
        finally:
            self._running.discard(p)
            proc_holder[0] = None

        raw = cap.bytes()

        elapsed = time.monotonic() - began
        text = plain(raw).rstrip()
        if was_interrupted():
            return "\n".join(x for x in (text, f"(stopped after {elapsed:.0f}s because the captain asked for the card back)") if x)
        if timed_out:
            return "\n".join(x for x in (text, f"(stopped after {timeout / 60:.0f} minutes; break the run into shorter checkpoints or ask the captain to raise the GPU job limit)") if x)
        if p.returncode and not text and b"bwrap:" in raw:
            raise ComputerError(_why_not(raw.decode("utf-8", "replace")))
        tail = f"(exit code {p.returncode}, {elapsed:.1f}s on local GPU)" if p.returncode else f"(finished in {elapsed:.1f}s on local GPU)"
        return "\n".join(x for x in (text or "(no output)", tail) if x)

    def _local_walls(self, seat, fds: list[int], env_path: str, devs: list[str], *, cradle_dir: Path | None = None) -> list[str]:
        me, home = seat.id, f"/home/{seat.id}"
        person = re.sub(r"[^\w .'-]", "", seat.name or me)
        tmp_mb = max(4096, int(self.ark.config.get("box_tmp_mb", 4096)))

        def see(path: str, at: str | None = None) -> list[str]: return ["--ro-bind", path, at or path] if os.path.exists(path) else []
        def text(path: str, content: str, mode: str = "0444") -> list[str]: fds.append(_paper(content)); return ["--perms", mode, "--ro-bind-data", str(fds[-1]), path]
        def drawer(path: str, mode: str, size: int) -> list[str]: return ["--perms", mode, "--size", str(size << 20), "--tmpfs", path]

        a = ["--unshare-user", "--disable-userns", "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--unshare-net", "--die-with-parent", "--new-session",
             "--uid", "1000", "--gid", "1000", "--hostname", f"{me}-gpu", "--clearenv", *see("/usr")]
        for d in ("/bin", "/sbin", "/lib", "/lib32", "/lib64"): a += ["--symlink", os.readlink(d), d] if os.path.islink(d) else see(d)
        for d in elsewhere(): a += see(d)
        for d in _cuda_dirs(): a += see(d)
        for f in ETC: a += see(f"/etc/{f}")
        zone = os.path.realpath("/etc/localtime")
        a += ["--symlink", zone, "/etc/localtime"] if zone.startswith("/usr/") else see(zone, "/etc/localtime")
        a += text("/etc/passwd", f"root:x:0:0:root:/root:/bin/false\n{me}:x:1000:1000:{person}:{home}:/bin/bash\nnobody:x:65534:65534:nobody:/:/bin/false\n")
        a += text("/etc/group", f"root:x:0:\n{me}:x:1000:\nnobody:x:65534:\n")
        a += text("/etc/hosts", f"127.0.0.1 localhost {me}-gpu\n::1 localhost\n")
        a += ["--proc", "/proc", "--dev", "/dev", *drawer("/dev/shm", "1777", 2048), *drawer("/tmp", "1777", tmp_mb), *drawer("/var/tmp", "1777", 512)]
        for dev in devs: a += ["--dev-bind", dev, dev]
        a += ["--bind", str(seat.home.resolve()), home]
        shared = self.ark.paths.shared
        if shared and shared.exists():
            a += ["--bind", str(shared.resolve()), "/ark/shared"]
            if (shared / "library").exists(): a += ["--ro-bind", str((shared / "library").resolve()), "/ark/shared/library"]
        if cradle_dir and cradle_dir.is_dir():
            a += see(str(cradle_dir.resolve()), "/cradle")
        path_parts = [f"{home}/.local/bin"]
        if env_path and (ep := Path(env_path).expanduser()).is_dir():
            a += ["--ro-bind", str(ep.resolve()), "/opt/gpu-env"]
            path_parts.insert(0, "/opt/gpu-env/bin")
        for cdir in _cuda_dirs():
            if os.path.isdir(f"{cdir}/bin"): path_parts.append(f"{cdir}/bin")
        path_parts += ["/usr/local/bin", "/usr/bin", "/bin"]
        env = {
            "HOME": home, "USER": me, "LOGNAME": me, "SHELL": "/bin/bash", "PATH": ":".join(path_parts),
            "LANG": "C.UTF-8", "TMPDIR": "/tmp", "TERM": "dumb", "CI": "1", "NO_COLOR": "1", "PYTHONUNBUFFERED": "1",
            "HISTFILE": "", "PYTHON_HISTORY": "/dev/null",
        }
        if env_path and Path(env_path).expanduser().is_dir(): env["VIRTUAL_ENV"] = "/opt/gpu-env"
        for k, v in env.items(): a += ["--setenv", k, v]
        if wall := boxd.wall_filter(): fds.append(_paper(wall)); a += ["--seccomp", str(fds[-1])]
        return [*a, "--chdir", home, "--remount-ro", "/"]

    # ---- remote compute (RunPod / SSH) ------------------------------------------
    async def _run_ssh(self, seat, target: RemoteTarget, command: str, minutes: int, folder: str, *, cradle_info: tuple[dict[str, Any], int, Path] | None = None) -> str:
        if not shutil.which("ssh"): raise ComputerError("Remote compute needs `ssh` on the host machine.")
        local_dir = _resolve_project_dir(seat, self.ark.paths.shared, folder) if folder else None
        ssh_base = ["ssh", *SSH_OPTS, "-p", str(target.port)]
        if target.key_file:
            kf = Path(target.key_file).expanduser()
            if not kf.is_file(): raise ComputerError(f"The SSH key for {target.name} is missing on the host. Tell the captain.")
            ssh_base += ["-i", str(kf)]
        dest = f"{target.user}@{target.host}"
        sub = local_dir.name if local_dir else f"cradle-{cradle_info[0]['id']}-{cradle_info[1]}" if cradle_info else ""
        remote_dir = f"{target.dir.rstrip('/')}/{seat.id}" + (f"/{sub}" if sub else "")
        began = time.monotonic()

        # Sync project folder and/or nursery cradle out (without private diary/notes or .git)
        job = _CURRENT_JOB.get()
        if local_dir:
            if job: job.phase = "uploading files"
            await _ssh_push(ssh_base, dest, local_dir, remote_dir)
            if cradle_info: await _ssh_push(ssh_base, dest, cradle_info[2], f"{remote_dir}/cradle")
        elif cradle_info:
            if job: job.phase = "uploading files"
            await _ssh_push(ssh_base, dest, cradle_info[2], remote_dir)

        # Run command remotely via stdin
        if job: job.phase = "running"
        run_cmd = f"mkdir -p {shlex.quote(remote_dir)} && cd {shlex.quote(remote_dir)} && bash -s"
        p = await asyncio.create_subprocess_exec(
            *ssh_base, dest, run_cmd,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        self._running.add(p)
        timed_out, cap = False, job.cap if job else _Cap(MAX_OUTPUT)
        try:
            if p.stdin:
                p.stdin.write((command + "\n").encode("utf-8"))
                p.stdin.close()
            await asyncio.wait_for(cap.read(p.stdout), minutes * 60)
            await asyncio.wait_for(p.wait(), 10)
        except TimeoutError:
            timed_out = True
            await _shield_cleanup(_kill_proc(p))
        except asyncio.CancelledError:
            await _shield_cleanup(_kill_proc(p))
            raise
        finally:
            self._running.discard(p)

        raw = cap.bytes()

        # Pull outputs back into her project folder (or a fresh ~/from-the-nursery/<slug>-run folder)
        pull_note = ""
        if (local_dir or cradle_info) and not timed_out:
            if job: job.phase = "downloading outputs"
            try:
                if local_dir:
                    await _ssh_pull(ssh_base, dest, remote_dir, local_dir, exclude=("/cradle/",) if cradle_info else ())
                else:
                    pull_dir, pull_label = _fresh_run_dir(seat.home, slug(cradle_info[0]["name"]))
                    await _ssh_pull(ssh_base, dest, remote_dir, pull_dir)
                    pull_note = f"\n(Outputs saved to {pull_label}.)"
            except ComputerError as e: pull_note = f"\n(Syncing files back failed: {e})"

        elapsed = time.monotonic() - began
        text = plain(raw).rstrip()
        if timed_out:
            return "\n".join(x for x in (text, f"(stopped after {minutes} minutes on {target.name})") if x)
        tail = f"(exit code {p.returncode}, {elapsed:.1f}s on {target.name})" if p.returncode else f"(finished in {elapsed:.1f}s on {target.name})"
        return "\n".join(x for x in (text or "(no output)", tail) if x) + pull_note


async def _colab_stop(colab: str, base_args: list[str], session: str, *, endpoint: str = "", auth: str = "oauth2") -> bool:
    """Release a Colab VM unconditionally, falling back to endpoint unassign if the local config stop fails."""
    async def _try(argv: list[str]) -> bool:
        with contextlib.suppress(OSError):
            p = await asyncio.create_subprocess_exec(
                *argv,
                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                env=_colab_env(), start_new_session=True,
            )
            try:
                await asyncio.wait_for(p.wait(), 25)
                return p.returncode == 0
            except TimeoutError:
                await _kill_proc(p)
        return False

    if await _try([colab, *base_args, "stop", "-s", session]):
        return True
    if endpoint and endpoint != session:
        auth_args = ["--auth", auth] if auth != "oauth2" else []
        return await _try([colab, *auth_args, "stop", "-s", endpoint])
    return False


def _pack_folder(local_dir: Path, dest_tar: Path, limit: int) -> None:
    """Pack a project subfolder into a tarball, skipping caches, symlinks, and private diary/notes files."""
    total = 0
    with tarfile.open(dest_tar, "w:gz") as tf:
        for base, dirs, files in os.walk(local_dir, followlinks=False):
            dirs[:] = [d for d in sorted(dirs) if d not in SYNC_SKIP and not memory.HERS.fullmatch(d)]
            for f in sorted(files):
                if memory.HERS.fullmatch(f): continue
                p = Path(base) / f
                if p.is_symlink() or not p.is_file(): continue
                sz = p.stat().st_size
                if total + sz > limit:
                    raise ComputerError(f"That project folder is larger than {limit >> 20} MB to upload. Leave out large data files or caches.")
                total += sz
                tf.add(p, arcname=str(p.relative_to(local_dir)))


def _unpack_folder(src_tar: Path, local_dir: Path, limit: int) -> None:
    """Extract only safe regular files from a remote tarball into `local_dir` (no path traversal, symlinks, or oversized dumps)."""
    root = local_dir.resolve()
    total = 0
    with tarfile.open(src_tar, "r:*") as tf:
        for m in tf.getmembers():
            if not m.isfile(): continue
            parts = Path(m.name).parts
            if not parts or m.name.startswith("/") or ".." in parts or any(p in SYNC_SKIP for p in parts): continue
            if m.size < 0 or total + m.size > limit: continue
            dest = (root / m.name).resolve()
            if not dest.is_relative_to(root) or dest == root: continue
            if any(p.is_symlink() for p in (dest, *dest.parents) if p != root and p.is_relative_to(root)): continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            src = tf.extractfile(m)
            if not src: continue
            with src, open(dest, "wb") as out:
                while chunk := src.read(65536):
                    total += len(chunk)
                    if total > limit: break
                    out.write(chunk)


def _fresh_run_dir(home: Path, name: str) -> tuple[Path, str]:
    """Allocate a fresh non-colliding folder under ~/from-the-nursery/<slug>-run for remote cradle outputs."""
    base = home / "from-the-nursery"
    base.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        leaf = f"{name}-run" if n == 1 else f"{name}-run-{n}"
        cand = base / leaf
        if not os.path.lexists(cand):
            cand.mkdir(parents=True, exist_ok=False)
            return cand, f"~/from-the-nursery/{leaf}"
        n += 1


def _resolve_project_dir(seat, shared: Path | None, folder: str) -> Path:
    """Resolve a folder to sync with remote compute. Never her whole home, diary, or notes."""
    raw = folder.strip()
    if raw in ("", "~", "~/", ".", "./", f"/home/{seat.id}", f"/home/{seat.id}/"):
        raise ComputerError("Pick a project subfolder to sync (like ~/my_project), not your whole home.")
    if raw.startswith("/ark/shared/") and shared:
        cand = (shared / raw.removeprefix("/ark/shared/")).resolve()
        root = shared.resolve()
    else:
        rel = re.sub(r"^~(?=/|$)", "", raw).lstrip("/")
        if rel.startswith(f"home/{seat.id}/"): rel = rel.removeprefix(f"home/{seat.id}/")
        cand = (seat.home / rel).resolve()
        root = seat.home.resolve()
    if not cand.is_relative_to(root) or cand == root:
        raise ComputerError("Pick a project subfolder inside your home or /ark/shared.")
    top = cand.relative_to(root).parts[0]
    if root == seat.home.resolve() and memory.HERS.fullmatch(top):
        raise ComputerError("Your diary and private notes stay aboard and are not synced to external compute.")
    if not cand.is_dir():
        raise ComputerError(f"There is no folder {folder}.")
    return cand


async def _ssh_push(ssh_base: list[str], dest: str, local_dir: Path, remote_dir: str) -> None:
    if shutil.which("rsync"):
        cmd = ["rsync", "-az", "--exclude=.git", "--exclude=__pycache__", "--exclude=.venv", "--exclude=venv",
               "-e", shlex.join(ssh_base), f"{local_dir}/", f"{dest}:{remote_dir}/"]
        mk = await asyncio.create_subprocess_exec(*ssh_base, dest, f"mkdir -p {shlex.quote(remote_dir)}", stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, start_new_session=True)
        try:
            _, err = await asyncio.wait_for(mk.communicate(), 30)
        except (TimeoutError, asyncio.CancelledError):
            await _shield_cleanup(_kill_proc(mk))
            raise
        if mk.returncode: raise ComputerError(f"Could not reach {dest}: {err.decode('utf-8', 'replace').strip()[:200]}")
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, start_new_session=True)
        try:
            _, err = await asyncio.wait_for(p.communicate(), 120)
        except (TimeoutError, asyncio.CancelledError):
            await _shield_cleanup(_kill_proc(p))
            raise
        if p.returncode: raise ComputerError(f"Could not sync folder to {dest}: {err.decode('utf-8', 'replace').strip()[:200]}")
        return
    raise ComputerError("Remote folder sync needs `rsync` installed on the host machine.")


async def _ssh_pull(ssh_base: list[str], dest: str, remote_dir: str, local_dir: Path, *, exclude: tuple[str, ...] = ()) -> None:
    if shutil.which("rsync"):
        cmd = ["rsync", "-az", "--exclude=.git", "--exclude=__pycache__", "--exclude=.venv", "--exclude=venv",
               *(f"--exclude={e}" for e in exclude),
               "-e", shlex.join(ssh_base), f"{dest}:{remote_dir}/", f"{local_dir}/"]
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, start_new_session=True)
        try:
            _, err = await asyncio.wait_for(p.communicate(), 120)
        except (TimeoutError, asyncio.CancelledError):
            await _shield_cleanup(_kill_proc(p))
            raise
        if p.returncode: raise ComputerError(f"Could not sync results back: {err.decode('utf-8', 'replace').strip()[:200]}")


class _Cap:
    """Keep the beginning and end of stdout/stderr even if the job times out or is cancelled."""
    def __init__(self, limit: int):
        self.half, self.head, self.tail, self.dropped = limit // 2, bytearray(), bytearray(), 0

    async def read(self, stream: asyncio.StreamReader | None) -> None:
        if not stream: return
        while chunk := await stream.read(16384):
            if len(self.head) < self.half:
                take = min(len(chunk), self.half - len(self.head))
                self.head += chunk[:take]
                chunk = chunk[take:]
            if chunk:
                self.tail += chunk
                if len(self.tail) > self.half:
                    excess = len(self.tail) - self.half
                    self.dropped += excess
                    del self.tail[:excess]

    def bytes(self) -> bytes:
        if self.dropped:
            return bytes(self.head) + f"\n(… {self.dropped} bytes in the middle are left out …)\n".encode() + bytes(self.tail)
        return bytes(self.head) + bytes(self.tail)


async def _kill_proc(p: asyncio.subprocess.Process) -> None:
    if p.returncode is not None: return
    for sig, wait in ((signal.SIGTERM, 2.0), (signal.SIGKILL, 2.0)):
        with contextlib.suppress(ProcessLookupError, PermissionError): os.killpg(p.pid, sig)
        with contextlib.suppress(ProcessLookupError): p.send_signal(sig)
        with contextlib.suppress(TimeoutError): await asyncio.wait_for(p.wait(), wait); return
