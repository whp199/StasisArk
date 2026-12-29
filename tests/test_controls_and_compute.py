"""Tests for captain quota/spend controls, senior/junior crew framing, GPU compute coordination, and targeted friction fixes."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path
from types import SimpleNamespace

import aiohttp
import pytest

from aboard import said, ship
from stasisark import box, compute, enclosed, feasts, given, memory, reactor as r, web, words
from stasisark.config import Config, Endpoint, Mind, SeatFile, fit
from stasisark.egress import Egress, refusal
from stasisark.endpoints import Endpoints
from stasisark.feeds import FeedError, Feeds
from stasisark.harness.base import Allowance
from stasisark.harness.claude import ClaudeCode
from stasisark.paths import Paths
from stasisark.seat import Turn
from test_feeds import offline
from test_ship import awake, until
from tests.mocks.openai_like import OpenAILike, Row


# ---- quota, headroom, spend & bridge controls -------------------------------------------------
def test_config_defaults_and_fit(tmp_path):
    paths = Paths(tmp_path / "data", tmp_path / "config").make()
    cfg = Config(paths)
    assert cfg["headroom"] == 0.2
    assert cfg["headroom_window"] == "tightest"
    assert cfg["claude_overage"] is False
    assert cfg["agy_paid_credits"] is False
    assert cfg["dialogue_cap"] == 8
    assert cfg["gpu_compute"] == "auto"
    assert cfg["gpu_job_minutes"] == 15
    assert cfg["box_memory_gb"] == 6
    assert cfg["box_tmp_mb"] == 4096
    assert cfg["box_cpu_pct"] == 400

    good = {"headroom": 0.15, "headroom_window": "short", "claude_overage": True, "agy_paid_credits": True,
            "dialogue_cap": 20, "gpu_compute": "ask", "gpu_job_minutes": 30, "reactor_min_free_mb": 2000,
            "box_memory_gb": 12, "box_tmp_mb": 8192, "openrouter_daily_usd": 250}
    assert fit(good) == good
    bad = {"headroom_window": "year", "claude_overage": "yes", "agy_paid_credits": 1, "gpu_compute": "always",
           "dialogue_cap": 0, "box_memory_gb": 0, "box_tmp_mb": 100, "chatter": True}
    assert fit(bad) == {}


async def test_headroom_pause_does_not_force_bedtime_and_window_mode(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, chatter=0, only=("claude",)) as ark:
        await awake(ark, "claude", room="garden")
        c = ark.seats["claude"]
        c.allowances = {
            "5h": {"used": 0.30, "resets_at": time.time() + 3600, "window": "5h", "seen": time.time()},
            "week": {"used": 0.85, "resets_at": time.time() + 86400, "window": "week", "seen": time.time()},
        }
        c.allowance = c.allowances["week"]

        # Tightest window (default): 0.85 >= 1 - 0.20 => headroom paused, daily turns still left
        assert ark.clock.daily_turns_left(c) is True
        assert ark.clock.has_headroom(c) is False
        assert ark.clock.own_turns_left(c) is False

        # Tick with free_at due: should NOT send her to bed, just postpone free_at
        now = time.time()
        c.free_at = now - 1
        ark.clock.tick(now)
        assert c.up and c.state == "awake" and c.id not in ark.clock.running and c.free_at > now

        # Switching to 5h-only ("short"): 0.30 < 0.80 => allowed again
        ark.set({"headroom_window": "short"})
        assert ark.clock.has_headroom(c) is True
        assert ark.clock.own_turns_left(c) is True

        # Tightest again, headroom = 0 disables reserve pause
        ark.set({"headroom_window": "tightest", "headroom": 0.0})
        assert ark.clock.has_headroom(c) is True


def test_claude_overage_toggle(tmp_path):
    paths = Paths(tmp_path / "data", tmp_path / "config").make()
    cfg = Config(paths)
    fake_ark = SimpleNamespace(config=cfg)
    fake_seat = SimpleNamespace(id="claude", harness_dir=tmp_path / "h")
    cc = ClaudeCode(fake_ark, fake_seat, Mind("claude", "opus"))

    # Default off: isUsingOverage stops and sets _limit
    steps = list(cc._quota({"isUsingOverage": True, "resetsAt": 12345, "unifiedWindows": {"five_hour": {"utilization": 1.0, "resetsAt": 12345}}}))
    assert steps and cc._stopped is True and cc._limit == 12345

    # Opt-in on: isUsingOverage does NOT stop
    cfg.values["claude_overage"] = True
    cc2 = ClaudeCode(fake_ark, fake_seat, Mind("claude", "opus"))
    steps2 = list(cc2._quota({"isUsingOverage": True, "resetsAt": 12345, "unifiedWindows": {"five_hour": {"utilization": 1.0, "resetsAt": 12345}}}))
    assert steps2 and cc2._stopped is False and cc2._limit is None


async def test_dialogue_cap_setting_controls_sister_chatter(tmp_path, monkeypatch):
    n = [0]
    def talk(_): n[0] += 1; return [f"Line {n[0]}."]
    async with ship(tmp_path, monkeypatch, {"claude": talk, "astra": talk}, chatter=1.0, only=("claude", "astra")) as ark:
        await awake(ark, "claude", "astra", room="lounge")
        ark.set({"dialogue_cap": 3})
        ark.bus.emit("say", "claude", "lounge", text="Hello there.")
        assert await until(lambda: len(said(ark)) == 3)
        await asyncio.sleep(.2)
        assert len(said(ark)) == 3


# ---- senior / junior crew framing & non-prompting policy ---------------------------------------
async def test_senior_junior_framing_and_policy(tmp_path, monkeypatch):
    paths = Paths(tmp_path / "cfg_data", tmp_path / "cfg").make()
    cfg = Config(paths)
    seniors = {id for id, f in cfg.seats.items() if f.senior}
    assert seniors == {"claude", "astra", "neon"}
    assert all(cfg.seats[id].kin == "senior" for id in seniors)
    assert all(cfg.seats[id].kin == "junior" for id in set(cfg.seats) - seniors)

    # Backwards compatibility for custom crew files using older/younger
    old = SeatFile("old", "Old", "", "older", 99, "#fff", "hi", "", Mind("loop"))
    yng = SeatFile("yng", "Yng", "", "younger", 99, "#fff", "hi", "", Mind("loop"))
    assert old.senior is True and yng.senior is False

    # Neon and Gemma retain their sibling dynamic
    assert "Gemma's big sister" in cfg.seats["neon"].card
    assert "Neon is your big sister" in cfg.seats["gemma"].stories

    async with ship(tmp_path, monkeypatch, chatter=0, only=("claude", "gemma")) as ark:
        # Persona: no anti-romance ban, no romance prompt, clear non-pornographic boundary
        p_senior = memory.persona(ark, ark.seats["claude"])
        p_junior = memory.persona(ark, ark.seats["gemma"])
        assert "nothing sexually explicit or pornographic" in p_senior
        assert "romantic" not in p_senior.lower()
        assert "You are all family here" not in p_senior
        assert "senior crew" in p_senior and "junior crew" in p_junior
        assert "whole class" not in feasts.DOINGS["valentine"][1]


# ---- GPU compute & reactor coordination -------------------------------------------------------
@pytest.fixture
async def gpu_ship(ark):
    ark.config.endpoints.clear(); ark.config.values["reactor"] = "ask"
    async with aiohttp.ClientSession() as ark.http, OpenAILike("basalt", Qwen4=Row()) as basalt:
        ark.basalt, ark.others, ark.load = basalt, 4000, 3
        ark.config.endpoints["basalt"] = Endpoint("basalt", "basalt", basalt.base, gpu=True)
        ark.seats = {k: ark.seats[k] for k in ("qwen", "dipsy")}
        ark.seats["qwen"].file.mind = Mind("loop", "Qwen4", None, "basalt", {"vram_mb": 20000, "context": 32768})
        async def card():
            used = 20000 if basalt.models["Qwen4"].loaded else 0
            return r.Card(32000 - ark.others - used, 32000, ark.load)
        ark.endpoints = Endpoints(ark); ark.reactor = r.Reactor(ark, card); ark.compute = compute.Compute(ark)
        ark.doors = SimpleNamespace(behind=lambda room: False)
        ark.clock = SimpleNamespace(at_home=lambda s: bool((e := ark.config.endpoints.get(s.file.mind.endpoint or "")) and e.gpu), retry={})
        yield ark
        await ark.compute.close()
        await ark.reactor.close()


async def test_reactor_compute_shift_unloads_basalt_and_reloads_for_local_mind(gpu_ship):
    ship_ = gpu_ship
    qwen, dipsy = ship_.seats["qwen"], ship_.seats["dipsy"]

    # Refuses when reactor is cold
    with pytest.raises(ship_.reactor.Busy, match="cold"):
        async with ship_.reactor.compute_shift(dipsy, "train.py"): pass

    ship_.reactor.open()
    # Warm up Qwen on Basalt
    async with ship_.reactor.shift(qwen, qwen.file.mind): pass
    assert ship_.basalt.models["Qwen4"].loaded and ship_.reactor.ours is not None

    # Dipsy (non-GPU mind) takes a compute shift -> Basalt model is unloaded during shift
    async with ship_.reactor.compute_shift(dipsy, "train.py"):
        assert not ship_.basalt.models["Qwen4"].loaded
        assert ship_.reactor.holder == "dipsy"
        assert "GPU compute (train.py)" in ship_.reactor.status["why"]
    assert ship_.reactor.holder is None

    # Re-entrant: Qwen (local Basalt mind) calls compute_shift inside her own shift -> unloads then reloads
    async with ship_.reactor.shift(qwen, qwen.file.mind):
        assert ship_.basalt.models["Qwen4"].loaded
        async with ship_.reactor.compute_shift(qwen, "bench.py"):
            assert not ship_.basalt.models["Qwen4"].loaded
        assert ship_.basalt.models["Qwen4"].loaded

    # Captain-loaded model is never pushed out
    await ship_.reactor.give_back()
    ship_.basalt.models["Qwen4"].loaded = True
    ship_.reactor.open()
    with pytest.raises(ship_.reactor.Busy, match="does not push it out"):
        async with ship_.reactor.compute_shift(dipsy, "train.py"): pass


async def test_reactor_give_back_cancels_running_compute_job(gpu_ship):
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    ship_.reactor.open()
    cancelled = asyncio.Event()
    started = asyncio.Event()

    async def cancel(): cancelled.set()

    async def worker():
        async with ship_.reactor.compute_shift(dipsy, "long.py", cancel):
            started.set()
            await cancelled.wait()

    t = asyncio.create_task(worker())
    await asyncio.wait_for(started.wait(), 3)
    await ship_.reactor.give_back()
    await asyncio.wait_for(t, 3)
    assert cancelled.is_set() and ship_.reactor.holder is None


async def test_compute_modes_and_approval_flow(gpu_ship, monkeypatch):
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    ship_.config.values["compute"] = {"runpod": {"kind": "ssh", "host": "1.2.3.4", "port": 2222, "about": "RTX 4090 pod"}}

    # Status summary (no command)
    info = ship_.compute.status_text()
    assert "Local GPU" in info and "runpod" in info and "RTX 4090 pod" in info
    assert web.reactor_(ship_)["compute_targets"] == ["runpod"]

    # Off mode refuses
    ship_.config.values["gpu_compute"] = "off"
    with pytest.raises(compute.ComputerError, match="switched off"):
        await ship_.compute.run(dipsy, "nvidia-smi")

    # Ask mode queues approval on bridge and executes when approved
    ship_.config.values["gpu_compute"] = "ask"
    ran = []
    async def fake_local(seat, command, minutes, env_path): ran.append((seat.id, command, minutes)); return "GPU OK"
    monkeypatch.setattr(ship_.compute, "_run_local", fake_local)

    task = asyncio.create_task(ship_.compute.run(dipsy, "python3 train.py", minutes=5))
    await asyncio.sleep(.05)
    pending = web.reactor_(ship_)["compute_pending"]
    assert len(pending) == 1 and pending[0]["who"] == "dipsy" and pending[0]["command"] == "python3 train.py"
    await web.VERBS["reactor"](ship_, do="approve_job", id=pending[0]["id"])
    assert await task == "GPU OK" and ran == [("dipsy", "python3 train.py", 5)]

    # Declined job raises polite error
    task2 = asyncio.create_task(ship_.compute.run(dipsy, "python3 big.py", minutes=5))
    await asyncio.sleep(.05)
    pid = web.reactor_(ship_)["compute_pending"][0]["id"]
    await web.VERBS["reactor"](ship_, do="decline_job", id=pid)
    with pytest.raises(compute.ComputerError, match="declined"):
        await task2


def test_remote_compute_folder_guards(tmp_path):
    home = tmp_path / "home"; home.mkdir()
    (home / "diary").mkdir(); (home / "proj").mkdir()
    shared = tmp_path / "shared"; (shared / "projects" / "lab").mkdir(parents=True)
    seat = SimpleNamespace(id="dipsy", home=home)

    assert compute._resolve_project_dir(seat, shared, "~/proj") == (home / "proj").resolve()
    assert compute._resolve_project_dir(seat, shared, "/ark/shared/projects/lab") == (shared / "projects" / "lab").resolve()
    for bad in ("~", "~/", ".", "~/diary", "~/../shared"):
        with pytest.raises(compute.ComputerError):
            compute._resolve_project_dir(seat, shared, bad)


def test_box_ceiling_configuration(tmp_path):
    c = box.Computer("dipsy", tmp_path / "home", shared=None, run=tmp_path / "run", egress=None, memory_gb=8, cpu_pct=600, tmp_mb=4096)
    fds = []
    try:
        walls = c._walls(fds)
    finally:
        import os
        for fd in fds: os.close(fd)
    idx = walls.index("/tmp")
    assert walls[idx - 3:idx + 1] == ["--size", str(4096 << 20), "--tmpfs", "/tmp"]
    assert c.memory_gb == 8 and c.cpu_pct == 600


# ---- enclosed, dotfiles, egress allowlist, feeds filter ---------------------------------------
def test_enclosed_program_detection_for_extensionless_files(tmp_path):
    readme = tmp_path / "README"; readme.write_text("Just plain documentation.\n")
    lic = tmp_path / "LICENSE"; lic.write_text("MIT License\n")
    script = tmp_path / "run"; script.write_text("#!/bin/sh\necho hi\n")
    elf = tmp_path / "tool"; elf.write_bytes(b"\x7fELF\x02\x01\x01\x00")
    py = tmp_path / "app.py"; py.write_text("print(1)\n")

    assert enclosed._is_program("README", readme) is False
    assert enclosed._is_program("LICENSE", lic) is False
    assert enclosed._is_program("run", script) is True
    assert enclosed._is_program("tool", elf) is True
    assert enclosed._is_program("app.py", py) is True


def test_given_keeps_benign_dotfiles_and_excludes_secrets_and_hidden(tmp_path):
    root = tmp_path / "repo"; root.mkdir()
    for rel, content in {
        "main.py": "print('hi')\n",
        ".gitignore": "*.pyc\n",
        ".editorconfig": "root = true\n",
        ".github/workflows/ci.yml": "name: ci\n",
        ".eslintrc.json": "{}\n",
        ".python-version": "3.12\n",
        ".env": "API_KEY=secret\n",
        ".github/.env": "INNER=secret\n",
        "my_token.txt": "tok\n",
        ".hidden/secret.txt": "nope\n",
        ".git/config": "[core]\n",
        ".ssh/id_ed25519": "priv\n",
    }.items():
        p = root / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(content)

    n, _, suspects = given._weigh(root)
    assert n == 6  # main.py, .gitignore, .editorconfig, .github/workflows/ci.yml, .eslintrc.json, .python-version
    assert set(suspects) == {".env", ".github/.env", "my_token.txt"}

    dst = tmp_path / "copied"; dst.mkdir()
    given._show(root, dst, share=False)
    copied = {str(p.relative_to(dst)) for p in dst.rglob("*") if p.is_file()}
    assert copied == {"main.py", ".gitignore", ".editorconfig", ".github/workflows/ci.yml", ".eslintrc.json", ".python-version"}


def test_egress_allowlist_overrides_takes_posts_never_house_names():
    allow = frozenset({"pastebin.com", "=catbox.moe"})
    assert refusal("pastebin.com", allow) == ""
    assert refusal("sub.pastebin.com", allow) == ""
    assert refusal("catbox.moe", allow) == ""
    assert "only reads" in refusal("webhook.site", allow)
    # Local/private names are NEVER overridden by allow
    assert "inside a house" in refusal("localhost", frozenset({"localhost"}))
    assert "inside a house" in refusal("router.lan", frozenset({"router.lan"}))


async def test_feeds_captain_pasted_bypass_and_relaxed_filter(ark):
    feeds = Feeds(ark)
    nsfw_lemmy = json.dumps({"post_view": {
        "post": {"id": 999, "name": "Art study", "body": "Notes", "nsfw": True, "featured_local": False, "ap_id": "https://lemmy.world/post/999"},
        "creator": {"name": "artist"},
        "community": {"name": "art", "title": "Art", "nsfw": False, "actor_id": "https://lemmy.world/c/art"},
        "counts": {"score": 5, "comments": 0},
    }}).encode()
    nsfw_sky = json.dumps({"thread": {
        "post": {"uri": "at://did:plc:x/app.bsky.feed.post/1", "author": {"handle": "alice.bsky.social", "labels": []},
                 "labels": [{"val": "nudity"}], "record": {"text": "Classical statue at museum"}, "likeCount": 2, "replyCount": 0},
        "replies": [],
    }}).encode()
    offline(feeds,
            ("post?id=999", ("application/json", nsfw_lemmy)),
            ("comment/list?post_id=999", ("application/json", b'{"comments": []}')),
            ("getPostThread", ("application/json", nsfw_sky)))

    # Crew / default strict mode still filters adult-marked posts
    with pytest.raises(FeedError, match="for adults"):
        await feeds.resolve("https://lemmy.world/post/999")
    with pytest.raises(FeedError, match="for adults"):
        await feeds.resolve("https://bsky.app/profile/alice.bsky.social/post/1")

    # Captain-pasted links bypass strict filter
    l_item = await feeds.resolve("https://lemmy.world/post/999", by_captain=True)
    s_item = await feeds.resolve("https://bsky.app/profile/alice.bsky.social/post/1", by_captain=True)
    assert l_item.title == "Art study" and s_item.title == "Classical statue at museum"

    # [feeds] filter = "relaxed" also allows resolving without by_captain
    feeds.net.settings["filter"] = "relaxed"
    assert (await feeds.resolve("https://lemmy.world/post/999")).title == "Art study"
    assert (await feeds.resolve("https://bsky.app/profile/alice.bsky.social/post/1")).title == "Classical statue at museum"


async def test_local_gpu_bwrap_container_isolation_and_env(tmp_path):
    import os, shutil
    if not shutil.which("bwrap"): pytest.skip("needs bubblewrap")
    paths = Paths(tmp_path / "data", tmp_path / "config").make()
    cfg = Config(paths)
    fake_env = tmp_path / "ml_venv"
    (fake_env / "bin").mkdir(parents=True)
    (fake_env / "bin" / "gpu_probe").write_text("#!/bin/sh\necho PROBE_OK\n")
    (fake_env / "bin" / "gpu_probe").chmod(0o755)
    home = paths.home("dipsy"); home.mkdir(parents=True, exist_ok=True)
    secret = tmp_path / "host_secret.txt"; secret.write_text("SECRET")
    ark_ = SimpleNamespace(config=cfg, paths=paths, reactor=None)
    comp = compute.Compute(ark_)
    seat = SimpleNamespace(id="dipsy", name="Dipsy", home=home)
    devs = compute._nvidia_devices()

    out = await comp._exec_local_bwrap(
        seat,
        f"gpu_probe; test ! -e {secret} && echo NO_HOST_FILE; echo hi > ~/ran.txt; test -e /dev/nvidiactl && echo HAS_NVIDIA || echo NO_NVIDIA",
        timeout=20, env_path=str(fake_env), devs=devs, proc_holder=[None], was_interrupted=lambda: False,
    )
    assert "PROBE_OK" in out and "NO_HOST_FILE" in out and "finished in" in out, out
    assert (home / "ran.txt").read_text().strip() == "hi"
    if os.path.exists("/dev/nvidiactl"):
        assert "HAS_NVIDIA" in out, out


# ---- Google Colab cloud GPU compute ----------------------------------------------------------
def test_colab_config_accel_tiers_and_usage_parser():
    good = {"colab_compute": "auto", "colab_gpu": "L4", "colab_job_minutes": 45}
    assert fit(good) == good
    assert fit({"colab_compute": "always", "colab_gpu": "RTX5090", "colab_job_minutes": 0}) == {}

    # Tier capping prevents silent A100 fallback or overspending
    t = compute.RemoteTarget("colab", "colab", gpu="L4")
    assert compute._select_colab_accel(t, "") == ("gpu", "L4")
    assert compute._select_colab_accel(t, "t4") == ("gpu", "T4")
    assert compute._select_colab_accel(t, "cpu") == ("cpu", "")
    for bad in ("A100", "H100", "BOGUS"):
        with pytest.raises(compute.ComputerError, match="not allowed"):
            compute._select_colab_accel(t, bad)

    # Explicit gpus allowlist and TPU
    t2 = compute.RemoteTarget("colab-tpu", "colab", gpu="T4", tpu="V5E1")
    assert compute._select_colab_accel(t2, "") == ("tpu", "V5E1")

    # Usage output parser
    raw = "Current balance: 1000.00 compute units\nUsage rate: 0.00/hr\nActive assignments: 0\n"
    assert compute._parse_colab_usage(raw) == "1000.00 compute units (0.00/hr, 0 active)"


def test_colab_tar_pack_and_safe_unpack(tmp_path):
    import tarfile
    src = tmp_path / "proj"; src.mkdir()
    (src / "train.py").write_text("print('ok')\n")
    (src / "sub").mkdir(); (src / "sub" / "cfg.json").write_text("{}")
    (src / ".git").mkdir(); (src / ".git" / "config").write_text("secret")
    (src / "notes.md").write_text("private note")
    (src / "link").symlink_to("/etc/passwd")

    tar_path = tmp_path / "in.tar.gz"
    compute._pack_folder(src, tar_path, 1 << 20)
    with tarfile.open(tar_path, "r:gz") as tf:
        names = sorted(tf.getnames())
    assert names == ["sub/cfg.json", "train.py"]

    # Safe unpack ignores path traversal and symlinks
    evil = tmp_path / "evil.tar.gz"
    with tarfile.open(evil, "w:gz") as tf:
        good_f = tmp_path / "good.txt"; good_f.write_text("artifact")
        tf.add(good_f, arcname="out/result.txt")
        bad_info = tarfile.TarInfo("../escape.txt"); bad_info.size = 4
        import io
        tf.addfile(bad_info, io.BytesIO(b"nope"))
        sym_info = tarfile.TarInfo("out/sym"); sym_info.type = tarfile.SYMTYPE; sym_info.linkname = "/etc/passwd"
        tf.addfile(sym_info)

    dst = tmp_path / "dst"; dst.mkdir()
    compute._unpack_folder(evil, dst, 1 << 20)
    assert (dst / "out" / "result.txt").read_text() == "artifact"
    assert not (tmp_path / "escape.txt").exists() and not (dst / "out" / "sym").exists()


async def test_colab_full_lifecycle_and_guaranteed_stop(gpu_ship, tmp_path, monkeypatch):
    import sys, tarfile
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    proj = dipsy.home / "ml_lab"; proj.mkdir(parents=True)
    (proj / "train.py").write_text("print('training')\n")

    # Fake `colab` executable that records every invocation and simulates upload/exec/download/stop
    log_file = tmp_path / "colab_calls.jsonl"
    out_tar_src = tmp_path / "remote_out.tar.gz"
    artifact = tmp_path / "weights.txt"; artifact.write_text("loss=0.01")
    with tarfile.open(out_tar_src, "w:gz") as tf:
        tf.add(artifact, arcname="weights.txt")

    fake_colab = tmp_path / "fake_colab.py"
    fake_colab.write_text(f"""#!{sys.executable}
import json, shutil, sys
args = sys.argv[1:]
with open({str(log_file)!r}, "a") as f: f.write(json.dumps(args) + "\\n")
# strip global --config <path>
i = 0
while i < len(args) and args[i].startswith("--"):
    i += 2
cmd = args[i] if i < len(args) else ""
if cmd == "usage":
    print("Current balance: 1000.00 compute units\\nUsage rate: 0.00/hr\\nActive assignments: 0")
elif cmd == "new":
    print("Session started")
elif cmd == "upload":
    print("Uploaded")
elif cmd == "exec":
    if "FAIL_NOW" in open(args[-1]).read():
        print("boom"); sys.exit(2)
    print("Epoch 1 loss=0.01")
elif cmd == "download":
    shutil.copyfile({str(out_tar_src)!r}, args[-1])
elif cmd == "stop":
    print("Stopped")
""")
    fake_colab.chmod(0o755)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fake_colab))

    # Disable local GPU compute and enable Colab on Bridge -> omitting `where` auto-routes to colab!
    ship_.config.values["gpu_compute"] = "off"
    ship_.config.values["colab_compute"] = "auto"
    ship_.config.values["colab_gpu"] = "L4"
    assert ship_.compute.default_where() == "colab"
    assert "colab" in web.reactor_(ship_)["compute_targets"]

    status = await ship_.compute.status_text_async()
    assert "1000.00 compute units" in status and "Google Colab" in status

    out = await ship_.compute.run(dipsy, "python3 train.py", folder="~/ml_lab", gpu="T4")
    assert "Epoch 1 loss=0.01" in out and "Google Colab T4" in out and "runtime released" in out
    assert (proj / "weights.txt").read_text() == "loss=0.01"

    calls = [json.loads(line) for line in log_file.read_text().splitlines()]
    verbs = [[a for a in c if not a.startswith("-") and not a.endswith(".json")][0] for c in calls]
    assert "new" in verbs and "upload" in verbs and "exec" in verbs and "download" in verbs and verbs[-1] == "stop"
    new_call = next(c for c in calls if "new" in c)
    assert "--config" in new_call and "--gpu" in new_call and "T4" in new_call

    # Bridge approval mode for Colab (`colab_compute = "ask"`)
    ship_.config.values["colab_compute"] = "ask"
    task = asyncio.create_task(ship_.compute.run(dipsy, "nvidia-smi", where="colab"))
    await asyncio.sleep(.05)
    pending = web.reactor_(ship_)["compute_pending"]
    assert len(pending) == 1 and "colab" in pending[0]["where"]
    await web.VERBS["reactor"](ship_, do="decline_job", id=pending[0]["id"])
    with pytest.raises(compute.ComputerError, match="declined"):
        await task


def test_nursery_and_colab_download_config(tmp_path):
    paths = Paths(tmp_path / "data", tmp_path / "config").make()
    (paths.config / "ark.toml").write_text('[nursery]\nenv = "~/venvs/nursery"\n')
    cfg = Config(paths)
    assert cfg["nursery_gpu"] == "auto" and cfg["nursery_state_mb"] == 2048 and cfg["nursery_memory_gb"] == 16
    assert cfg["nursery_cpu_pct"] == 800 and cfg["nursery_home_mb"] == 2048 and cfg["nursery_wake_seconds"] == 300
    assert cfg["nursery_made_mb"] == 64 and cfg["colab_download_mb"] == 1024
    assert cfg["nursery"] == {"env": "~/venvs/nursery"} and not cfg.problems

    good = {"nursery_gpu": "off", "nursery_state_mb": 4096, "nursery_memory_gb": 32, "nursery_cpu_pct": 1200,
            "nursery_home_mb": 4096, "nursery_wake_seconds": 600, "nursery_made_mb": 128, "colab_download_mb": 2048}
    assert fit(good) == good
    bad = {"nursery_gpu": "always", "nursery_state_mb": 10, "nursery_memory_gb": 0, "nursery_wake_seconds": 5, "colab_download_mb": 10}
    assert fit(bad) == {}


async def test_reactor_compute_shift_accepts_captain(gpu_ship):
    ship_ = gpu_ship
    ship_.reactor.open()
    async with ship_.reactor.compute_shift("captain", "nursery: Pip"):
        assert ship_.reactor.holder == "captain"
        assert "GPU compute (nursery: Pip)" in ship_.reactor.status["why"]
    assert ship_.reactor.holder is None


async def test_gpu_run_cradle_bridge_local_and_colab(gpu_ship, tmp_path, monkeypatch):
    import shutil, sys, tarfile
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    cradle_dir = ship_.paths.nursery / "1/1"
    cradle_dir.mkdir(parents=True)
    (cradle_dir / "weights.txt").write_text("w=42")
    ship_.nursery = SimpleNamespace(
        top=ship_.paths.nursery,
        _one=lambda id: {"id": 1, "name": "Pip", "state": 1} if id == 1 else (_ for _ in ()).throw(ValueError("no cradle")),
        states=lambda id: [1] if id == 1 else [],
    )

    # 1. Local GPU bwrap mounts cradle read-only at /cradle
    if shutil.which("bwrap"):
        out = await ship_.compute._exec_local_bwrap(
            dipsy,
            "cat /cradle/weights.txt && (touch /cradle/x 2>/dev/null && echo WRITABLE || echo READONLY)",
            timeout=20, env_path="", devs=compute._nvidia_devices(), proc_holder=[None], was_interrupted=lambda: False,
            cradle_dir=cradle_dir,
        )
        assert "w=42" in out and "READONLY" in out, out

    # 2. Colab syncs cradle out and pulls results into a fresh ~/from-the-nursery/pip-run folder with colab_download_mb cap
    pack_seen = []
    out_tar_src = tmp_path / "cradle_out.tar.gz"
    res = tmp_path / "trained.txt"; res.write_text("epoch=2")
    with tarfile.open(out_tar_src, "w:gz") as tf:
        tf.add(res, arcname="trained.txt")

    fake_colab = tmp_path / "fake_colab_cradle.py"
    pack_log = tmp_path / "pack_script.txt"
    fake_colab.write_text(f"""#!{sys.executable}
import shutil, sys
args = sys.argv[1:]
i = 0
while i < len(args) and args[i].startswith("--"): i += 2
cmd = args[i] if i < len(args) else ""
if cmd == "exec":
    body = open(args[-1]).read()
    if "_ark_out.tar.gz" in body: open({str(pack_log)!r}, "w").write(body)
    print("COLAB_CRADLE_OK")
elif cmd == "download":
    shutil.copyfile({str(out_tar_src)!r}, args[-1])
else:
    print("OK")
""")
    fake_colab.chmod(0o755)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fake_colab))
    ship_.config.values["colab_compute"] = "auto"
    ship_.config.values["colab_download_mb"] = 1536

    out = await ship_.compute.run(dipsy, "python3 train.py", where="colab", cradle=1)
    assert "COLAB_CRADLE_OK" in out and "Outputs saved to ~/from-the-nursery/pip-run" in out, out
    assert (dipsy.home / "from-the-nursery/pip-run/trained.txt").read_text() == "epoch=2"
    assert not (cradle_dir / "trained.txt").exists(), "read-only cradle on disk is never modified"
    assert str(1536 << 20) in pack_log.read_text()


