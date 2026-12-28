"""Shared GPU compute for the crew: isolated local shifts coordinated with the reactor, and optional remote targets.

Local GPU jobs take their turn through `Reactor.compute_shift`, unload any Ark-loaded local model
cleanly while running, run inside a networkless bubblewrap container that sees only the GPU devices,
her home, `/ark/shared` and an optional read-only ML venv, and stop at once when the captain asks
for the card back.

Optional remote targets (such as a RunPod SSH host) are configured by the captain under
`[compute.<name>]` in `ark.toml`. Keys and connection details stay on the host outside every container,
and private diary/notes files are never synced off the ship.
"""

from __future__ import annotations

import asyncio
import contextlib
import glob as globmod
import logging
import os
import re
import secrets
import shlex
import shutil
import signal
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import boxd, memory, words
from .box import ETC, _bus, _paper, _why_not, elsewhere, has, limits, plain
from .browser import ComputerError
from .reactor import ReactorBusy

log = logging.getLogger("ark.compute")

APPROVE_WAIT = 300                      # seconds to wait for a captain approval click when gpu_compute = "ask"
MAX_OUTPUT = 60_000                     # bytes kept from a compute job's stdout/stderr
SSH_OPTS = ("-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=3")


@dataclass(slots=True)
class RemoteTarget:
    name: str
    kind: str                           # ssh
    host: str = ""
    user: str = "root"
    port: int = 22
    key_file: str = ""
    dir: str = "/workspace/ark"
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


def _parse_targets(raw: Any) -> tuple[str, dict[str, RemoteTarget]]:
    """Read `[compute]` from config: optional shared read-only `env`, and any `[compute.<name>]` remotes."""
    if not isinstance(raw, dict): return "", {}
    env_path = str(raw.get("env") or "").strip()
    targets: dict[str, RemoteTarget] = {}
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
    return env_path, targets


def _nvidia_devices() -> list[str]:
    """Host GPU device nodes to expose inside the local GPU compute sandbox."""
    devs = sorted(set(globmod.glob("/dev/nvidia*")))
    if os.path.exists("/dev/dri"): devs.append("/dev/dri")
    return devs


def _cuda_dirs() -> list[str]:
    """Read-only CUDA toolkit paths under /usr/local or /opt if present."""
    out: list[str] = []
    for pat in ("/usr/local/cuda", "/usr/local/cuda-*", "/opt/cuda", "/opt/cuda-*"):
        for p in sorted(globmod.glob(pat)):
            if os.path.isdir(p) and p not in out: out.append(p)
    return out


class Compute:
    def __init__(self, ark):
        self.ark = ark
        self._pending: dict[int, PendingJob] = {}
        self._next_id = 0
        self._running: set[asyncio.subprocess.Process] = set()

    def _spec(self) -> tuple[str, dict[str, RemoteTarget]]:
        return _parse_targets(self.ark.config.get("compute"))

    def target_names(self) -> list[str]:
        return list(self._spec()[1])

    def pending_view(self) -> list[dict[str, Any]]:
        return [{"id": p.id, "who": p.who, "where": p.where, "command": p.command[:240], "minutes": p.minutes, "ts": p.ts}
                for p in self._pending.values() if not p.decision.done()]

    def decide(self, id: int, allow: bool) -> bool:
        p = self._pending.get(id)
        if not p or p.decision.done(): return False
        p.decision.set_result(bool(allow))
        return True

    async def close(self) -> None:
        for p in list(self._pending.values()):
            if not p.decision.done(): p.decision.set_result(False)
        self._pending.clear()
        for proc in list(self._running):
            await _kill_proc(proc)

    def status_text(self) -> str:
        """Human-readable summary of available GPU compute for a crew member."""
        mode = self.ark.config.get("gpu_compute", "auto")
        max_min = int(self.ark.config.get("gpu_job_minutes", 15))
        env_path, targets = self._spec()
        lines = []
        r = self.ark.reactor.status if self.ark.reactor else {}
        card = f"{r.get('free_mb', 0) / 1024:.1f} GB free of {r.get('total_mb', 0) / 1024:.1f} GB" if r.get("total_mb") else "card status not visible"
        how = {"auto": "available when the reactor is started", "ask": "available with captain approval on the bridge", "off": "switched off on the bridge"}.get(mode, mode)
        lines.append(f"Local GPU (`where: local`): {how} (up to {max_min} minutes per job; {card}; reactor is {'started' if r.get('open') or r.get('mode') == 'auto' else 'cold'}).")
        if env_path and Path(env_path).expanduser().is_dir():
            lines.append("A shared read-only ML environment is mounted at /opt/gpu-env (on PATH).")
        else:
            lines.append("Local GPU jobs have your home folder (~), /ark/shared, and CUDA devices, with no internet; install packages into a venv in your cabin `shell` first.")
        if targets:
            lines.append("External compute targets:")
            for t in targets.values():
                lines.append(f"- `{t.name}` ({t.kind}): {t.about or t.host}")
        else:
            lines.append("No external GPU targets (like a RunPod) are configured yet. If a project needs one, ask the captain in a letter or put a wish in the suggestion box.")
        return "\n".join(lines)

    async def run(self, seat, command: str, *, where: str = "local", minutes: int | None = None, folder: str = "") -> str:
        """Run a GPU compute command on the local card or a configured remote target."""
        command = command.replace("\0", "").strip()
        if not command: raise ComputerError("Say what command to run.")
        if len(command.encode()) > 100_000: raise ComputerError("That command is too long. Write it to a script file first, then run the file.")
        max_min = max(1, int(self.ark.config.get("gpu_job_minutes", 15)))
        want_min = max(1, min(int(minutes or max_min), max_min if where == "local" else 240))
        env_path, targets = self._spec()
        where = (where or "local").strip()

        if where == "local":
            mode = self.ark.config.get("gpu_compute", "auto")
            if mode == "off": raise ComputerError("Local GPU compute is switched off in the bridge settings. Ask the captain if you would like to borrow the card.")
            if mode == "ask": await self._ask_captain(seat, where, command, want_min)
            return await self._run_local(seat, command, want_min, env_path)

        target = targets.get(where)
        if not target:
            known = ", ".join(["local", *targets])
            raise ComputerError(f"There is no compute target called {where}. Available: {known}. For a new remote GPU (like a RunPod), ask the captain.")
        if target.ask or self.ark.config.get("gpu_compute") == "ask":
            await self._ask_captain(seat, where, command, want_min)
        return await self._run_ssh(seat, target, command, want_min, folder)

    async def _ask_captain(self, seat, where: str, command: str, minutes: int) -> None:
        self._next_id += 1
        job = PendingJob(self._next_id, seat.id, where, command, minutes)
        self._pending[job.id] = job
        short_cmd = " ".join(command.split())[:120]
        self.ark.bus.emit("ship", "ark", None, text=f"{seat.name} asks to borrow {'the GPU' if where == 'local' else where} ({minutes} min): `{short_cmd}` — allow or decline on the bridge.", level="info", about=seat.id)
        try:
            ok = await asyncio.wait_for(job.decision, APPROVE_WAIT)
        except TimeoutError:
            raise ComputerError("The captain did not answer the GPU request in time. Try again when they are at the bridge.") from None
        finally:
            self._pending.pop(job.id, None)
        if not ok:
            raise ComputerError("The captain declined that GPU request for now.")

    # ---- local GPU shift --------------------------------------------------------
    async def _run_local(self, seat, command: str, minutes: int, env_path: str) -> str:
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
            if p := proc_holder[0]: await _kill_proc(p)

        label = " ".join(command.split())[:60]
        try:
            async with self.ark.reactor.compute_shift(seat, label, cancel):
                return await self._exec_local_bwrap(seat, command, minutes * 60, env_path, devs, proc_holder, lambda: interrupted)
        except ReactorBusy as e:
            raise ComputerError(str(e)) from None

    async def _exec_local_bwrap(self, seat, command: str, timeout: float, env_path: str, devs: list[str], proc_holder: list, was_interrupted) -> str:
        fds: list[int] = []
        began = time.monotonic()
        under = await limits(int(self.ark.config.get("box_memory_gb", 6)) * 2, int(self.ark.config.get("box_cpu_pct", 400)))
        scope = [*under, f"--unit=ark-gpu-{seat.id}-{secrets.token_hex(4)}", f"--description={seat.name}'s GPU compute job", "--"] if under else []
        try:
            walls = self._local_walls(seat, fds, env_path, devs)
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

        timed_out, cap = False, _Cap(MAX_OUTPUT)
        try:
            if p.stdin:
                p.stdin.write((command + "\n").encode("utf-8"))
                p.stdin.close()
            await asyncio.wait_for(cap.read(p.stdout), timeout)
            await asyncio.wait_for(p.wait(), 5)
        except TimeoutError:
            timed_out = True
            await _kill_proc(p)
        except asyncio.CancelledError:
            await _kill_proc(p)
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

    def _local_walls(self, seat, fds: list[int], env_path: str, devs: list[str]) -> list[str]:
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
    async def _run_ssh(self, seat, target: RemoteTarget, command: str, minutes: int, folder: str) -> str:
        if not shutil.which("ssh"): raise ComputerError("Remote compute needs `ssh` on the host machine.")
        local_dir = _resolve_project_dir(seat, self.ark.paths.shared, folder) if folder else None
        ssh_base = ["ssh", *SSH_OPTS, "-p", str(target.port)]
        if target.key_file:
            kf = Path(target.key_file).expanduser()
            if not kf.is_file(): raise ComputerError(f"The SSH key for {target.name} is missing on the host. Tell the captain.")
            ssh_base += ["-i", str(kf)]
        dest = f"{target.user}@{target.host}"
        remote_dir = f"{target.dir.rstrip('/')}/{seat.id}" + (f"/{local_dir.name}" if local_dir else "")
        began = time.monotonic()

        # Sync project folder out (without private diary/notes or .git)
        if local_dir:
            await _ssh_push(ssh_base, dest, local_dir, remote_dir)

        # Run command remotely via stdin
        run_cmd = f"mkdir -p {shlex.quote(remote_dir)} && cd {shlex.quote(remote_dir)} && bash -s"
        p = await asyncio.create_subprocess_exec(
            *ssh_base, dest, run_cmd,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        self._running.add(p)
        timed_out, cap = False, _Cap(MAX_OUTPUT)
        try:
            if p.stdin:
                p.stdin.write((command + "\n").encode("utf-8"))
                p.stdin.close()
            await asyncio.wait_for(cap.read(p.stdout), minutes * 60)
            await asyncio.wait_for(p.wait(), 10)
        except TimeoutError:
            timed_out = True
            await _kill_proc(p)
        finally:
            self._running.discard(p)

        raw = cap.bytes()

        # Pull outputs back into her project folder
        pull_note = ""
        if local_dir and not timed_out:
            try: await _ssh_pull(ssh_base, dest, remote_dir, local_dir)
            except ComputerError as e: pull_note = f"\n(Syncing files back failed: {e})"

        elapsed = time.monotonic() - began
        text = plain(raw).rstrip()
        if timed_out:
            return "\n".join(x for x in (text, f"(stopped after {minutes} minutes on {target.name})") if x)
        tail = f"(exit code {p.returncode}, {elapsed:.1f}s on {target.name})" if p.returncode else f"(finished in {elapsed:.1f}s on {target.name})"
        return "\n".join(x for x in (text or "(no output)", tail) if x) + pull_note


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
        # Make remote dir first
        mk = await asyncio.create_subprocess_exec(*ssh_base, dest, f"mkdir -p {shlex.quote(remote_dir)}", stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, err = await asyncio.wait_for(mk.communicate(), 30)
        if mk.returncode: raise ComputerError(f"Could not reach {dest}: {err.decode('utf-8', 'replace').strip()[:200]}")
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, err = await asyncio.wait_for(p.communicate(), 120)
        if p.returncode: raise ComputerError(f"Could not sync folder to {dest}: {err.decode('utf-8', 'replace').strip()[:200]}")
        return
    raise ComputerError("Remote folder sync needs `rsync` installed on the host machine.")


async def _ssh_pull(ssh_base: list[str], dest: str, remote_dir: str, local_dir: Path) -> None:
    if shutil.which("rsync"):
        cmd = ["rsync", "-az", "--exclude=.git", "--exclude=__pycache__", "--exclude=.venv", "--exclude=venv",
               "-e", shlex.join(ssh_base), f"{dest}:{remote_dir}/", f"{local_dir}/"]
        p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, err = await asyncio.wait_for(p.communicate(), 120)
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
