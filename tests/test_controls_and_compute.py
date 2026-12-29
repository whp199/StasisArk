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


# ---- long-running GPU jobs: background handoff, check, stop, and shielded Colab cleanup ------
def _make_fake_colab(tmp_path: Path, *, exec_sleep: float = 0.0, stop_sleep: float = 0.0,
                     new_sleep_after_write: float = 0.0, out_tar: Path | None = None,
                     sessions_file: Path | None = None, marker_dir: Path | None = None,
                     endpoint: str = "m-s-test-ep1") -> tuple[Path, Path]:
    """Create a fake `colab` CLI script that logs calls, writes realistic sessions.json, and streams output."""
    import sys
    log_file = tmp_path / "colab_calls.jsonl"
    script = tmp_path / "fake_colab_bg.py"
    script.write_text(f"""#!{sys.executable}
import json, os, shutil, sys, time
args = sys.argv[1:]
with open({str(log_file)!r}, "a") as f:
    f.write(json.dumps(args) + "\\n")

cfg_path = None
i = 0
while i < len(args) and args[i].startswith("--"):
    if args[i] == "--config":
        cfg_path = args[i + 1]
    i += 2
cmd = args[i] if i < len(args) else ""
rest = args[i + 1:]

def opt(flag):
    for j, a in enumerate(rest):
        if a == flag and j + 1 < len(rest):
            return rest[j + 1]
    return ""

marker_dir = {str(marker_dir) if marker_dir else ""!r}
sessions_file = {str(sessions_file) if sessions_file else ""!r}

if cmd == "usage":
    print("Current balance: 1000.00 compute units\\nUsage rate: 1.32/hr\\nActive assignments: 1")
elif cmd == "sessions":
    if sessions_file and os.path.exists(sessions_file):
        sys.stdout.write(open(sessions_file).read())
    else:
        print("[colab] No active sessions found on server.")
elif cmd == "new":
    sess = opt("-s")
    if cfg_path and sess:
        with open(cfg_path, "w") as f:
            json.dump({{sess: {{"name": sess, "endpoint": {endpoint!r}, "url": "https://x", "token": "t"}}}}, f)
    if marker_dir:
        with open(os.path.join(marker_dir, "new_written"), "w") as f:
            f.write(cfg_path or "")
    if {new_sleep_after_write!r} > 0:
        time.sleep({new_sleep_after_write!r})
    print(f"[colab] Session READY.")
elif cmd == "upload":
    print("Uploaded")
elif cmd == "exec":
    body = open(rest[-1]).read()
    if "_ark_out.tar.gz" in body:
        print("Packed")
    else:
        print("Epoch 1 loss=0.50", flush=True)
        if marker_dir:
            with open(os.path.join(marker_dir, "exec_started"), "w") as f:
                f.write("1")
        if {exec_sleep!r} > 0:
            time.sleep({exec_sleep!r})
        print("Epoch 2 loss=0.05", flush=True)
elif cmd == "download":
    out_tar = {str(out_tar) if out_tar else ""!r}
    if out_tar:
        shutil.copyfile(out_tar, rest[-1])
elif cmd == "stop":
    sess = opt("-s")
    cfg_exists = bool(cfg_path and os.path.exists(cfg_path))
    if {stop_sleep!r} > 0:
        time.sleep({stop_sleep!r})
    if marker_dir:
        with open(os.path.join(marker_dir, "stopped"), "a") as f:
            f.write(f"sess={{sess}} CFG_EXISTS={{cfg_exists}}\\n")
    print(f"[colab] Stopped {{sess}}")
""")
    script.chmod(0o755)
    return script, log_file


async def test_gpu_run_quick_vs_long_colab_handoff_check_and_status(gpu_ship, tmp_path, monkeypatch):
    import tarfile
    ship_ = gpu_ship
    dipsy, qwen = ship_.seats["dipsy"], ship_.seats["qwen"]
    proj = dipsy.home / "ml_long"; proj.mkdir(parents=True)
    (proj / "train.py").write_text("print('train')\n")

    out_tar = tmp_path / "out.tar.gz"
    weights = tmp_path / "model.bin"; weights.write_text("TRAINED_WEIGHTS")
    with tarfile.open(out_tar, "w:gz") as tf:
        tf.add(weights, arcname="model.bin")

    ship_.config.values["colab_compute"] = "auto"
    ship_.config.values["colab_gpu"] = "T4"

    # 1. Quick job finishing inside WAIT_SLICE returns directly (100% backwards-compatible)
    fast_dir = tmp_path / "fast"; fast_dir.mkdir()
    fast_colab, _ = _make_fake_colab(fast_dir, exec_sleep=0.0, out_tar=out_tar)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fast_colab))

    quick = await ship_.compute.run(dipsy, "python3 train.py", where="colab", folder="~/ml_long", gpu="T4")
    assert "Epoch 2 loss=0.05" in quick and "runtime released" in quick and "still running" not in quick
    assert (proj / "model.bin").read_text() == "TRAINED_WEIGHTS"
    assert "no active or uncollected" in (await ship_.compute.check(dipsy)).lower()

    # 2. Long job exceeding WAIT_SLICE hands off cleanly to background without cancelling
    (proj / "model.bin").unlink()
    slow_dir = tmp_path / "slow"; slow_dir.mkdir()
    markers = slow_dir / "markers"; markers.mkdir()
    slow_colab, slow_log = _make_fake_colab(slow_dir, exec_sleep=0.75, out_tar=out_tar, marker_dir=markers)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(slow_colab))
    monkeypatch.setattr(compute, "WAIT_SLICE", 0.25)

    handoff = await ship_.compute.run(dipsy, "python3 train.py", where="colab", folder="~/ml_long", gpu="T4", minutes=10)
    assert "GPU job #" in handoff and "still running in the background" in handoff
    assert 'gpu_run(do="check")' in handoff and 'gpu_run(do="stop")' in handoff
    assert "Epoch 1 loss=0.50" in handoff

    # Overview shows caller's active tracked job, and never leaks it to another sister
    overview_dipsy = await ship_.compute.status_text_async(seat=dipsy)
    overview_qwen = await ship_.compute.status_text_async(seat=qwen)
    assert "Your GPU jobs:" in overview_dipsy and "Google Colab T4" in overview_dipsy and "running" in overview_dipsy
    assert "Your GPU jobs:" not in overview_qwen

    # Duplicate launch on the same target is refused while her job is still running
    with pytest.raises(compute.ComputerError, match="already have GPU job"):
        await ship_.compute.run(dipsy, "nvidia-smi", where="colab")

    # `do="check"` reattaches, waits for completion, and returns full output + downloaded files
    monkeypatch.setattr(compute, "WAIT_SLICE", 5.0)
    collected = await ship_.compute.check(dipsy)
    assert "Epoch 1 loss=0.50" in collected and "Epoch 2 loss=0.05" in collected and "runtime released" in collected
    assert (proj / "model.bin").read_text() == "TRAINED_WEIGHTS"

    calls = [json.loads(line) for line in slow_log.read_text().splitlines()]
    assert any("stop" in c for c in calls), "Colab VM must be stopped after background completion"
    assert "no active or uncollected" in (await ship_.compute.check(dipsy)).lower()


async def test_gpu_run_wait_false_detached_notification_and_mcp_disconnect(gpu_ship, tmp_path, monkeypatch):
    import tarfile
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    proj = dipsy.home / "ml_bg"; proj.mkdir(parents=True)
    (proj / "train.py").write_text("print('ok')\n")

    out_tar = tmp_path / "bg_out.tar.gz"
    res = tmp_path / "result.txt"; res.write_text("BG_DONE")
    with tarfile.open(out_tar, "w:gz") as tf:
        tf.add(res, arcname="result.txt")

    ship_.config.values["colab_compute"] = "auto"
    bg_dir = tmp_path / "bg"; bg_dir.mkdir()
    markers = bg_dir / "markers"; markers.mkdir()
    fake_colab, log_file = _make_fake_colab(bg_dir, exec_sleep=0.35, out_tar=out_tar, marker_dir=markers)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fake_colab))

    # 1. `wait=False` starts in background immediately and notifies via seat.news when finished detached
    dipsy.news = []
    dipsy.state = "awake"
    dipsy.busy = False
    dipsy.free_at = time.time() + 600
    started = await ship_.compute.run(dipsy, "python3 train.py", where="colab", folder="~/ml_bg", wait=False)
    assert "started in the background" in started

    # Wait until the background job finishes while nobody is awaiting `check`
    assert await until(lambda: all(j.status != "running" for j in ship_.compute._jobs.values()), 5)
    assert any("finished" in n and 'gpu_run(do="check", job=' in n for n in dipsy.news), dipsy.news
    assert dipsy.free_at <= time.time() + 20

    # Status overview shows uncollected finished job until `check()` collects it
    status = ship_.compute.status_text(seat=dipsy)
    assert "uncollected" in status
    final = await ship_.compute.check(dipsy)
    assert "Epoch 2 loss=0.05" in final and "runtime released" in final
    assert (proj / "result.txt").read_text() == "BG_DONE"

    # 2. Simulated MCP client disconnect (CancelledError on the waiter) does NOT cancel the running job!
    (proj / "result.txt").unlink()
    for f in markers.iterdir(): f.unlink()
    nudges = []
    async def fake_nudge(text, **kw): nudges.append(text); return True
    dipsy.nudge = fake_nudge

    waiter = asyncio.create_task(ship_.compute.run(dipsy, "python3 train.py", where="colab", folder="~/ml_bg"))
    assert await until(lambda: (markers / "exec_started").exists(), 5)
    waiter.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter

    # Background task keeps running cleanly, completes, nudges, and lets `check` collect output & files
    assert await until(lambda: all(j.status != "running" for j in ship_.compute._jobs.values()), 5)
    assert any("finished" in n for n in nudges), nudges
    collected = await ship_.compute.check(dipsy)
    assert "Epoch 2 loss=0.05" in collected and (proj / "result.txt").read_text() == "BG_DONE"


async def test_gpu_run_stop_own_job_orphans_and_sister_protection(gpu_ship, tmp_path, monkeypatch):
    ship_ = gpu_ship
    dipsy, qwen = ship_.seats["dipsy"], ship_.seats["qwen"]
    ship_.config.values["colab_compute"] = "auto"

    run_dir = tmp_path / "stop_test"; run_dir.mkdir()
    markers = run_dir / "markers"; markers.mkdir()
    sessions_file = run_dir / "sessions.txt"
    fake_colab, log_file = _make_fake_colab(
        run_dir, exec_sleep=10.0, sessions_file=sessions_file, marker_dir=markers, endpoint="m-s-live-1",
    )
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fake_colab))

    # 1. `do="stop"` cancels caller's own active job and releases Colab runtime cleanly
    await ship_.compute.run(dipsy, "python3 long_train.py", where="colab", wait=False)
    assert await until(lambda: (markers / "exec_started").exists(), 5)
    stopped = await ship_.compute.stop(dipsy)
    assert "Stopped GPU job" in stopped and "released the Colab runtime" in stopped
    assert not ship_.compute._active_colab
    assert (markers / "stopped").exists()

    # 2. Refuses to stop another sister's active in-flight Colab job (by id, default, or where="colab")
    (markers / "exec_started").unlink()
    await ship_.compute.run(qwen, "python3 sister_job.py", where="colab", wait=False)
    assert await until(lambda: (markers / "exec_started").exists(), 5)
    qwen_job = ship_.compute._running_for(qwen.id, "colab")
    assert qwen_job is not None

    with pytest.raises(compute.ComputerError, match="no GPU job"):
        await ship_.compute.stop(dipsy, job_id=qwen_job.id)
    with pytest.raises(compute.ComputerError, match="another crewmate"):
        await ship_.compute.stop(dipsy)
    with pytest.raises(compute.ComputerError, match="another crewmate"):
        await ship_.compute.stop(dipsy, where="colab")
    assert qwen_job.status == "running"

    # Qwen stops her own job cleanly
    assert "Stopped GPU job" in await ship_.compute.stop(qwen)
    assert not ship_.compute._active_colab

    # 3. With no sister running Colab, `do="stop"` clears ONLY verified Ark orphans (persisted store or ark-*.jsonl history)
    # and NEVER touches unknown `[?]` (captain's browser/VS Code notebooks) or named non-Ark sessions!
    hist_dir = run_dir / "colab_history"; hist_dir.mkdir()
    monkeypatch.setattr(compute, "COLAB_HISTORY_DIR", hist_dir)
    # Pre-patch Ark orphan known via google-colab-cli's `ark-*.jsonl` history log (Slip #694 scenario)
    (hist_dir / "ark-neon-deadbeef.jsonl").write_text(
        json.dumps({"event_type": "session_created", "endpoint": "m-s-hist-orphan"}) + "\n"
    )
    # Post-patch Ark orphan known via persisted `ark.store["colab:endpoints"]`
    ship_.compute._remember_colab_endpoint("m-s-store-orphan", "ark-dipsy-1111", "dipsy")
    ship_.compute._remember_colab_endpoint("m-s-already-gone", "ark-dipsy-0000", "dipsy")

    log_file.write_text("")
    sessions_file.write_text(
        "[colab] Pruned 1 stale local session(s) | info\n"
        "[?] m-s-hist-orphan | Hardware: T4 | Shape: STANDARD | Variant: GPU\n"
        "[?] m-s-store-orphan | Hardware: T4 | Shape: STANDARD | Variant: GPU\n"
        "[?] m-s-captain-browser | Hardware: A100 | Shape: HIGH_RAM | Variant: GPU\n"
        "[captain-nb] m-s-cap-l4 | Hardware: L4 | Shape: STANDARD | Variant: GPU\n"
    )
    cleared = await ship_.compute.stop(dipsy, where="colab")
    assert "Cleared 2 orphaned Colab sessions" in cleared
    assert "m-s-hist-orphan" in cleared and "m-s-store-orphan" in cleared
    assert "Left 2 external Colab sessions" in cleared
    calls = [json.loads(line) for line in log_file.read_text().splitlines()]
    assert any("sessions" in c for c in calls)
    assert any("stop" in c and "m-s-hist-orphan" in c for c in calls)
    assert any("stop" in c and "m-s-store-orphan" in c for c in calls)
    assert not any("m-s-captain-browser" in c for c in calls), "Must never stop unknown `[?]` browser/VS Code Colab session"
    assert not any("m-s-cap-l4" in c for c in calls), "Must never stop captain's external named Colab session"
    assert not any("--all" in c for c in calls), "Must never run `colab stop --all`"
    # Persisted store pruned both stopped and already-gone endpoints
    assert ship_.compute._colab_store_map() == {}

    # When ONLY unknown `[?]` / external sessions remain, nothing is stopped and they are reported as external
    log_file.write_text("")
    sessions_file.write_text(
        "[?] m-s-captain-browser | Hardware: A100 | Shape: HIGH_RAM | Variant: GPU\n"
        "[captain-nb] m-s-cap-l4 | Hardware: L4 | Shape: STANDARD | Variant: GPU\n"
    )
    ext_msg = await ship_.compute.stop(dipsy, where="colab")
    assert "no orphaned StasisArk Colab sessions were found" in ext_msg and "left alone" in ext_msg
    calls = [json.loads(line) for line in log_file.read_text().splitlines()]
    assert not any("stop" in c for c in calls)

    # When server has no active sessions at all
    sessions_file.write_text("[colab] No active sessions found on server.\n")
    none_msg = await ship_.compute.stop(dipsy, where="colab")
    assert "no active Colab sessions were found" in none_msg

    # When `colab sessions` fails (even with "No such command"), raises cleanly and NEVER falls back to `colab stop --all`
    bad_colab = run_dir / "bad_colab.py"
    bad_log = run_dir / "bad_calls.jsonl"
    import sys
    bad_colab.write_text(f"""#!{sys.executable}
import json, sys
with open({str(bad_log)!r}, "a") as f: f.write(json.dumps(sys.argv[1:]) + "\\n")
print("No such command 'sessions'.", file=sys.stderr)
sys.exit(2)
""")
    bad_colab.chmod(0o755)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(bad_colab))
    with pytest.raises(compute.ComputerError, match="Could not check remote Colab sessions"):
        await ship_.compute.stop(dipsy, where="colab")
    bad_calls = [json.loads(line) for line in bad_log.read_text().splitlines()]
    assert not any("stop" in c for c in bad_calls)


async def test_colab_shielded_cleanup_under_repeated_cancellation_and_mid_new(gpu_ship, tmp_path, monkeypatch):
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    target = compute.RemoteTarget("colab", "colab", gpu="T4")

    # 1. Repeated CancelledError during `colab stop` must still finish stop BEFORE deleting sessions.json
    d1 = tmp_path / "shield1"; d1.mkdir()
    m1 = d1 / "markers"; m1.mkdir()
    fc1, _ = _make_fake_colab(d1, exec_sleep=10.0, stop_sleep=0.25, marker_dir=m1, endpoint="m-s-shield-1")
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fc1))

    t1 = asyncio.create_task(ship_.compute._run_colab(dipsy, target, "sleep 10", 5, "", "gpu", "T4"))
    assert await until(lambda: (m1 / "exec_started").exists(), 5)
    t1.cancel()
    await asyncio.sleep(0.05)
    t1.cancel()
    await asyncio.sleep(0.05)
    t1.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t1

    assert (m1 / "stopped").exists(), "colab stop must complete even under repeated CancelledError"
    assert "CFG_EXISTS=True" in (m1 / "stopped").read_text(), "sessions.json must remain on disk until colab stop finishes"
    cfg_path = Path((m1 / "new_written").read_text())
    assert not cfg_path.parent.exists(), "temp dir must be deleted after colab stop finishes"
    assert not ship_.compute._active_colab

    # 2. Cancellation mid-`colab new` right after sessions.json is written still stops the assigned runtime
    d2 = tmp_path / "shield2"; d2.mkdir()
    m2 = d2 / "markers"; m2.mkdir()
    fc2, _ = _make_fake_colab(d2, new_sleep_after_write=5.0, marker_dir=m2, endpoint="m-s-midnew-1")
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fc2))

    t2 = asyncio.create_task(ship_.compute._run_colab(dipsy, target, "echo hi", 5, "", "gpu", "T4"))
    assert await until(lambda: (m2 / "new_written").exists(), 5)
    t2.cancel()
    with pytest.raises(asyncio.CancelledError):
        await t2

    assert (m2 / "stopped").exists(), "session written during `colab new` must still be stopped on cancellation"
    assert "CFG_EXISTS=True" in (m2 / "stopped").read_text()
    assert not ship_.compute._active_colab


async def test_gpu_run_tool_end_to_end_and_agy_wait_budget(tmp_path, monkeypatch):
    # Wait budget always stays well below agy's 180s MCP timeout (waits = 170), even after captain approval delay
    agy_seat = SimpleNamespace(id="neon", waits=170)
    assert compute._wait_budget(agy_seat) <= 120.0
    assert compute._wait_budget(agy_seat, began=time.monotonic() - 100.0) <= 36.0

    # End-to-end via real Ark Toolbox `gpu_run`
    tdir = tmp_path / "tool_e2e"; tdir.mkdir()
    markers = tdir / "markers"; markers.mkdir()
    fake_colab, _ = _make_fake_colab(tdir, exec_sleep=0.5, marker_dir=markers)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fake_colab))
    monkeypatch.setattr(compute, "WAIT_SLICE", 0.2)

    async with ship(tmp_path / "ship", monkeypatch, chatter=0, only=("neon",)) as ark_:
        await awake(ark_, "neon", room="lounge")
        neon = ark_.seats["neon"]
        ark_.config.values["colab_compute"] = "auto"

        r0 = await ark_.tools.call(neon, "gpu_run", {})
        assert r0.ok and "Google Colab" in r0.text

        r1 = await ark_.tools.call(neon, "gpu_run", {"command": "python3 train.py", "where": "colab", "minutes": 10})
        assert r1.ok and "still running in the background" in r1.text

        r_status = await ark_.tools.call(neon, "gpu_run", {})
        assert r_status.ok and "Your GPU jobs:" in r_status.text and "running" in r_status.text

        r_bad = await ark_.tools.call(neon, "gpu_run", {"do": "check", "command": "echo nope"})
        assert not r_bad.ok and "leave `command` empty" in r_bad.text

        monkeypatch.setattr(compute, "WAIT_SLICE", 5.0)
        r2 = await ark_.tools.call(neon, "gpu_run", {"do": "check"})
        assert r2.ok and "Epoch 2 loss=0.05" in r2.text and "runtime released" in r2.text

        # Start with wait=False and stop via `gpu_run(do="stop")`
        (markers / "exec_started").unlink(missing_ok=True)
        r3 = await ark_.tools.call(neon, "gpu_run", {"command": "sleep 30", "where": "colab", "wait": False})
        assert r3.ok and "started in the background" in r3.text
        assert await until(lambda: (markers / "exec_started").exists(), 5)
        r4 = await ark_.tools.call(neon, "gpu_run", {"do": "stop"})
        assert r4.ok and "Stopped GPU job" in r4.text and "released the Colab runtime" in r4.text

        # Ship shutdown (`compute.close()`) cancels any still-running background Colab job and releases its VM
        (markers / "exec_started").unlink(missing_ok=True)
        (markers / "stopped").unlink(missing_ok=True)
        r5 = await ark_.tools.call(neon, "gpu_run", {"command": "sleep 30", "where": "colab", "wait": False})
        assert r5.ok and "started in the background" in r5.text
        assert await until(lambda: (markers / "exec_started").exists(), 5)
        await ark_.compute.close()
        assert (markers / "stopped").exists(), "compute.close() must stop active background Colab runtimes"
        assert not ark_.compute._active_colab


async def test_gpu_run_local_background_handoff_stop_and_delayed_error(gpu_ship, monkeypatch):
    ship_ = gpu_ship
    dipsy = ship_.seats["dipsy"]
    ship_.reactor.open()
    monkeypatch.setattr(compute, "WAIT_SLICE", 0.15)

    # 1. Local GPU long job hands off at WAIT_SLICE and `do="stop"` releases reactor.compute_shift
    started = asyncio.Event()
    async def slow_local(seat, command, minutes, env_path):
        async with ship_.reactor.compute_shift(seat, "slow-local"):
            started.set()
            await asyncio.sleep(10)
            return "DONE"
    monkeypatch.setattr(ship_.compute, "_run_local", slow_local)

    handoff = await ship_.compute.run(dipsy, "python3 local_train.py", where="local", minutes=5)
    assert "still running in the background" in handoff and "local GPU" in handoff
    assert started.is_set() and ship_.reactor.holder == "dipsy"

    stopped = await ship_.compute.stop(dipsy, where="local")
    assert "Stopped GPU job" in stopped and "local GPU" in stopped
    assert ship_.reactor.holder is None

    # 2. Delayed ComputerError after background handoff notifies seat and surfaces on `do="check"`
    dipsy.news = []
    async def failing_local(seat, command, minutes, env_path):
        await asyncio.sleep(0.3)
        raise compute.ComputerError("CUDA out of memory")
    monkeypatch.setattr(ship_.compute, "_run_local", failing_local)

    handoff2 = await ship_.compute.run(dipsy, "python3 oom.py", where="local", minutes=5)
    assert "still running in the background" in handoff2
    assert await until(lambda: all(j.status != "running" for j in ship_.compute._jobs.values()), 5)
    assert any("stopped with an error" in n for n in dipsy.news), dipsy.news
    assert "failed" in ship_.compute.status_text(seat=dipsy)

    with pytest.raises(compute.ComputerError, match="CUDA out of memory"):
        await ship_.compute.check(dipsy)
    assert "no active or uncollected" in (await ship_.compute.check(dipsy)).lower()


async def test_gpu_run_at_home_sister_sync_local_and_review_regressions(gpu_ship, tmp_path, monkeypatch):
    from stasisark import tools as tools_mod
    ship_ = gpu_ship
    qwen, dipsy = ship_.seats["qwen"], ship_.seats["dipsy"]
    ship_.reactor.open()
    monkeypatch.setattr(compute, "WAIT_SLICE", 0.1)

    # 1. Local-GPU (`at_home`) sister on `where="local"` runs synchronously (never detaches while her LLM is unloaded!)
    with pytest.raises(compute.ComputerError, match="shares the local graphics card"):
        await ship_.compute.run(qwen, "python3 train.py", where="local", wait=False)

    async def slow_local_qwen(seat, command, minutes, env_path):
        async with ship_.reactor.compute_shift(seat, "qwen-local"):
            assert not ship_.basalt.models["Qwen4"].loaded
            await asyncio.sleep(0.25)  # > WAIT_SLICE (0.1s)
            return "QWEN_LOCAL_DONE"
    monkeypatch.setattr(ship_.compute, "_run_local", slow_local_qwen)

    async with ship_.reactor.shift(qwen, qwen.file.mind):
        assert ship_.basalt.models["Qwen4"].loaded
        out = await ship_.compute.run(qwen, "python3 train.py", where="local")
        assert out == "QWEN_LOCAL_DONE"
        assert ship_.basalt.models["Qwen4"].loaded, "Local LLM must be reloaded cleanly before returning"

    # Cancelling an `at_home` sister's synchronous local job aborts the compute task and releases the reactor shift
    local_started = asyncio.Event()
    async def hanging_local(seat, command, minutes, env_path):
        async with ship_.reactor.compute_shift(seat, "hang"):
            local_started.set()
            await asyncio.sleep(10)
            return "NEVER"
    monkeypatch.setattr(ship_.compute, "_run_local", hanging_local)

    q_task = asyncio.create_task(ship_.compute.run(qwen, "python3 hang.py", where="local"))
    await asyncio.wait_for(local_started.wait(), 3)
    assert ship_.reactor.holder == "qwen"
    q_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await q_task
    assert ship_.reactor.holder is None

    # Meanwhile `at_home` sister on Colab STILL gets full background handoff
    ship_.config.values["colab_compute"] = "auto"
    cdir = tmp_path / "qwen_colab"; cdir.mkdir()
    cmarkers = cdir / "m"; cmarkers.mkdir()
    fc, _ = _make_fake_colab(cdir, exec_sleep=0.4, marker_dir=cmarkers)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fc))
    q_bg = await ship_.compute.run(qwen, "python3 train.py", where="colab")
    assert "still running in the background" in q_bg
    monkeypatch.setattr(compute, "WAIT_SLICE", 5.0)
    assert "Epoch 2 loss=0.05" in await ship_.compute.check(qwen)

    # 2. Same-tick waiter cancel + completion never loses completion notice; wait=False sleep(0) cancel also notifies
    dipsy.news = []
    dipsy.state = "awake"
    dipsy.busy = False
    dipsy.free_at = time.time() + 600
    done_ev = asyncio.Event()
    async def controlled_local(seat, command, minutes, env_path):
        await done_ev.wait()
        return "TICK_OK"
    monkeypatch.setattr(ship_.compute, "_run_local", controlled_local)

    w = asyncio.create_task(ship_.compute.run(dipsy, "echo tick", where="local"))
    await asyncio.sleep(0.02)
    done_ev.set()
    w.cancel()
    with pytest.raises(asyncio.CancelledError):
        await w
    assert await until(lambda: any("finished" in n for n in dipsy.news), 3)
    assert len([n for n in dipsy.news if "finished" in n]) == 1
    assert await ship_.compute.check(dipsy) == "TICK_OK"

    # Also `wait=False` cancelled right during `sleep(0)` still sets detached and notifies on completion
    dipsy.news = []
    done_ev2 = asyncio.Event()
    async def controlled_local2(seat, command, minutes, env_path):
        await done_ev2.wait()
        return "BG_CANCEL_OK"
    monkeypatch.setattr(ship_.compute, "_run_local", controlled_local2)
    w2 = asyncio.create_task(ship_.compute.run(dipsy, "echo bg", where="local", wait=False))
    await asyncio.sleep(0)
    w2.cancel()
    with pytest.raises(asyncio.CancelledError):
        await w2
    done_ev2.set()
    assert await until(lambda: any("finished" in n for n in dipsy.news), 3)
    assert await ship_.compute.check(dipsy) == "BG_CANCEL_OK"

    # 3. `_cancel_job` does NOT swallow result if job finishes right as `stop()` cancels it
    in_finally = asyncio.Event()
    release_finally = asyncio.Event()
    async def race_local(seat, command, minutes, env_path):
        try:
            await asyncio.sleep(0.02)
            return "FINISHED_RIGHT_BEFORE_STOP"
        finally:
            in_finally.set()
            await compute._shield_cleanup(release_finally.wait())
    monkeypatch.setattr(ship_.compute, "_run_local", race_local)
    await ship_.compute.run(dipsy, "echo race", where="local", wait=False)
    await asyncio.wait_for(in_finally.wait(), 3)
    # Job is in its shielded finally (runner will return "FINISHED_RIGHT_BEFORE_STOP" before cancel unwinds?)
    # Or directly when runner already set status="done" while task is still finishing _notify_finished:
    release_finally.set()
    assert await until(lambda: all(j.status != "running" for j in ship_.compute._jobs.values()), 3)
    race_job = next(j for j in ship_.compute._jobs.values() if j.command == "echo race")
    assert race_job.status == "done" and not race_job.collected
    assert await ship_.compute._cancel_job(race_job) == "FINISHED_RIGHT_BEFORE_STOP"
    assert race_job.collected is True

    # 4. Duplicate job race across `_ask_captain` is blocked by re-checking after approval
    ship_.config.values["gpu_compute"] = "ask"
    hold_local = asyncio.Event()
    async def block_local(seat, command, minutes, env_path):
        await hold_local.wait()
        return "FIRST_OK"
    monkeypatch.setattr(ship_.compute, "_run_local", block_local)
    t_a = asyncio.create_task(ship_.compute.run(dipsy, "echo first", where="local", wait=False))
    t_b = asyncio.create_task(ship_.compute.run(dipsy, "echo second", where="local", wait=False))
    await asyncio.sleep(0.05)
    assert len(ship_.compute._pending) == 2
    ids = sorted(ship_.compute._pending)
    ship_.compute.decide(ids[0], True)
    ship_.compute.decide(ids[1], True)
    res_a, res_b = await asyncio.gather(t_a, t_b, return_exceptions=True)
    ok_res = [r for r in (res_a, res_b) if isinstance(r, str)]
    err_res = [r for r in (res_a, res_b) if isinstance(r, compute.ComputerError)]
    assert len(ok_res) == 1 and len(err_res) == 1 and "already have GPU job" in str(err_res[0])
    hold_local.set()
    assert await ship_.compute.check(dipsy, where="local") == "FIRST_OK"
    ship_.config.values["gpu_compute"] = "auto"

    # 5. Multi-job `status_text` includes `job=N` hints; `waits=None` safe; `_gpu_label` normalizes case
    from stasisark.tools import computer as _computer_tools  # noqa: F401
    assert compute._wait_budget(SimpleNamespace(waits=None)) == compute.WAIT_SLICE
    assert tools_mod.spoken_of("gpu_run", {"do": "STOP"}) == "stopping a GPU job"
    assert tools_mod.spoken_of("gpu_run", {"do": " Check "}) == "checking a GPU job"

    hold2 = asyncio.Event()
    async def local_hold(seat, command, minutes, env_path):
        await hold2.wait()
        return "LOCAL_DONE"
    monkeypatch.setattr(ship_.compute, "_run_local", local_hold)
    # One finished uncollected Colab job + one running local job => multi-job status includes `job=N`
    fc_fast, _ = _make_fake_colab(tmp_path / "mfast" if (tmp_path / "mfast").mkdir() or True else tmp_path, exec_sleep=0.05)
    monkeypatch.setattr(compute, "_find_colab", lambda: str(fc_fast))
    await ship_.compute.run(dipsy, "echo colab", where="colab", wait=False)
    assert await until(lambda: any(j.where == "colab" and j.status == "done" and not j.collected for j in ship_.compute._jobs.values()), 5)
    await ship_.compute.run(dipsy, "echo local", where="local", wait=False)
    st = ship_.compute.status_text(seat=dipsy)
    assert 'gpu_run(do="check", job=' in st and 'gpu_run(do="stop", job=' in st
    hold2.set()
    await ship_.compute.check(dipsy, where="local")
    await ship_.compute.check(dipsy, where="colab")

    # 6. `Compute.close()` stops multiple residual `_active_colab` entries concurrently and rejects late `run()`
    rdir = tmp_path / "residual"; rdir.mkdir()
    rm = rdir / "m"; rm.mkdir()
    fc_res, _ = _make_fake_colab(rdir, stop_sleep=0.1, marker_dir=rm)
    ship_.compute._active_colab["ark-dipsy-r1"] = (str(fc_res), [], "oauth2", "dipsy", "m-s-r1")
    ship_.compute._active_colab["ark-qwen-r2"] = (str(fc_res), [], "oauth2", "qwen", "m-s-r2")
    ship_.compute._remember_colab_endpoint("m-s-r1", "ark-dipsy-r1", "dipsy")
    ship_.compute._remember_colab_endpoint("m-s-r2", "ark-qwen-r2", "qwen")
    await ship_.compute.close()
    assert not ship_.compute._active_colab
    stopped_text = (rm / "stopped").read_text()
    assert "ark-dipsy-r1" in stopped_text and "ark-qwen-r2" in stopped_text
    assert ship_.compute._colab_store_map() == {}
    with pytest.raises(compute.ComputerError, match="shutting down"):
        await ship_.compute.run(dipsy, "echo late", where="local")





