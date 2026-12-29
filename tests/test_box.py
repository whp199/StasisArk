"""Her computer, tried out for real: every test puts up a box, and some try hard to get out of it."""

import asyncio
import getpass
import json
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from stasisark import box, memory, tools
from stasisark.boxd import frame
from stasisark.box import Computer, ComputerError
from stasisark.egress import Egress, own_networks

pytestmark = pytest.mark.skipif(not shutil.which("bwrap"), reason="needs bubblewrap")
live = pytest.mark.skipif(not os.environ.get("ARK_LIVE"), reason="needs the network or a lot of memory: ARK_LIVE=1")
DATA = Path(__file__).parent / "data/box"


def computer(tmp_path, who="gemma", **more) -> Computer:
    return Computer(who, tmp_path / "crew" / who, **{"shared": tmp_path / "shared", "run": tmp_path / "run", "egress": Egress(), "person": f"{who.title()}-chan", **more})


@pytest.fixture
async def gemma(tmp_path):
    c = computer(tmp_path)
    yield c
    await c.down()


def alive(pid: int) -> bool:
    """Still running, and not just waiting to be buried."""
    try: return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError: return False


def family(pid: int) -> set[int]:
    """This process and everything under it, as the host sees them."""
    out, todo = set(), [pid]
    while todo:
        p = todo.pop(); out.add(p)
        try: todo += [int(x) for t in Path(f"/proc/{p}/task").iterdir() for x in (t / "children").read_text().split()]
        except OSError: pass
    return out


async def until(true, seconds: float = 3) -> bool:
    end = time.monotonic() + seconds
    while not true() and time.monotonic() < end: await asyncio.sleep(.02)
    return true()


# ---- on and off ----
async def test_on_and_off_leaves_nothing(gemma, tmp_path):
    began = time.monotonic(); await gemma.up(); await gemma.up()
    assert time.monotonic() - began < 2 and gemma.running
    began = time.monotonic(); r = await gemma.run("echo hi")
    assert (r.code, r.out, r.timed_out, r.cwd) == (0, "hi\n", False, "/home/gemma") and time.monotonic() - began < .5
    await gemma.job("trap '' TERM; sleep 100", "stubborn")
    pids = family(gemma._process.pid)
    assert len(pids) >= 3
    await gemma.down()
    assert not gemma.running and not [p for p in pids if alive(p)] and not list((tmp_path / "run").rglob("*.sock"))
    assert not gemma.jobs()[0].running
    assert (await gemma.run("echo again")).out == "again\n"                      # it switches on by itself


async def test_many_at_once_switch_it_on_once(gemma):
    answers = await asyncio.gather(*(gemma.run(f"echo {i}; cat /proc/sys/kernel/random/boot_id; ls /proc | grep -c '^[0-9]'") for i in range(12)))
    assert [a.out.split()[0] for a in answers] == [str(i) for i in range(12)] and all(a.code == 0 for a in answers)


async def test_a_ship_that_is_killed_leaves_nothing(tmp_path):
    code = """
import asyncio, sys; sys.path.insert(0, sys.argv[2])
from pathlib import Path; from stasisark.box import Computer; from stasisark.egress import Egress
async def main():
    t = Path(sys.argv[1]); c = Computer("gemma", t / "home", shared=t / "shared", run=t / "run", egress=Egress())
    await c.up(); await c.job("setsid nohup sleep 300 & trap '' HUP TERM; sleep 301"); await c.run("sleep .1")
    print(c._process.pid, flush=True); await asyncio.sleep(60)
asyncio.run(main())"""
    ship = subprocess.Popen([sys.executable, "-c", code, str(tmp_path), str(Path(box.__file__).parent.parent)], stdout=subprocess.PIPE, text=True)
    pids = family(int(ship.stdout.readline()))
    assert len(pids) >= 4 and all(map(alive, pids))
    ship.kill(); ship.wait()
    assert await until(lambda: not [p for p in pids if alive(p)])
    c = Computer("gemma", tmp_path / "home", shared=tmp_path / "shared", run=tmp_path / "run", egress=Egress())       # and the next ship finds her computer in order
    assert (await c.run("echo here; test -S /run/ark/web.sock")).code == 0
    await c.down()


async def test_without_systemd(gemma, monkeypatch):
    monkeypatch.setattr(box, "_limits", []); await gemma.up()                                                # what `limits` finds on such a machine
    pids = family(gemma._process.pid); assert "ark.slice" not in Path(f"/proc/{gemma._process.pid}/cgroup").read_text()
    assert (await gemma.run("echo here")).out == "here\n"
    await gemma.down(); assert await until(lambda: not any(map(alive, pids)))


async def test_when_it_goes_off_in_the_middle(gemma):
    await gemma.up(); job = await gemma.job("sleep 50")
    running = asyncio.create_task(gemma.run("sleep 50")); await asyncio.sleep(.1)
    os.killpg(gemma._process.pid, signal.SIGKILL)
    r = await asyncio.wait_for(running, 3)
    assert r.code is None and "switched off" in r.out and not r.timed_out
    assert await until(lambda: not gemma.running and not job.running)
    assert (await gemma.run("echo back")).out == "back\n"


async def test_what_it_says_when_it_cannot_start(tmp_path, monkeypatch):
    with pytest.raises(ValueError): computer(tmp_path, "../gemma")
    with pytest.raises(ComputerError, match="folder of their own"): await computer(tmp_path, harness=tmp_path / "crew/gemma/.harness").up()
    monkeypatch.setattr(box, "has", lambda t, *a: None if t == "bwrap" else shutil.which(t))
    with pytest.raises(ComputerError, match="needs bubblewrap.*The captain can install it"): await computer(tmp_path).up()
    monkeypatch.undo(); monkeypatch.setattr(Computer, "_walls", lambda self, fds: ["--ro-bind", "/nowhere", "/usr"])
    c = computer(tmp_path)
    with pytest.raises(ComputerError, match="nowhere"): await c.up()
    assert not c.running and not list((tmp_path / "run").rglob("*.sock"))
    assert "user namespaces are off" in box._why_not("bwrap: setting up uid map: Permission denied")


# ---- the walls ----
def addresses() -> list[str]:
    """This machine's own addresses in the networks it is in."""
    out = set()
    for n in own_networks():
        if n.version == 4 and n.num_addresses > 1:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect((str(n[1]), 9)); out.add(s.getsockname()[0])
    return sorted(out)


async def test_nothing_gets_out(gemma, tmp_path):
    outside = tmp_path / "secret.txt"; outside.write_text("the captain's")
    sister = tmp_path / "crew/claude"; sister.mkdir(parents=True)
    name = f"ark-test-{os.getpid()}"
    with socket.create_server(("0.0.0.0", 0)) as tcp, socket.socket(socket.AF_UNIX) as hidden:
        hidden.bind(f"\0{name}"); hidden.listen()
        host = {"paths": [str(p) for p in (Path.home(), outside, sister, tmp_path)], "words": [getpass.getuser(), socket.gethostname(), str(tmp_path)], "ports": [tcp.getsockname()[1]], "abstract": [name],
                "addresses": addresses()}
        await gemma.write("attack.py", (DATA / "attack.py").read_bytes())
        r = await gemma.run(f"python3 attack.py '{json.dumps(host)}'", timeout=50)
    assert r.code == 0, r.out
    assert json.loads(r.out) == []
    assert outside.read_text() == "the captain's" and (await gemma.run("echo still here")).code == 0


async def test_the_attack_would_notice_a_hole(gemma):
    """The same script in the same box, asked about things that really are within reach there."""
    await gemma.write("attack.py", (DATA / "attack.py").read_bytes())
    await gemma.job("python3 -c \"import socket, time; a = socket.create_server(('127.0.0.1', 4000)); b = socket.socket(socket.AF_UNIX); b.bind('\\0nearby'); b.listen(); print('open'); time.sleep(60)\"")
    host = {"paths": ["/usr/bin/env"], "words": ["Gemma-chan"], "ports": [4000], "abstract": ["nearby"], "addresses": []}
    r = await gemma.run(f"while ! ss -xl 2>/dev/null | grep -q nearby && [ $((i++)) -lt 40 ]; do sleep .05; done; python3 attack.py '{json.dumps(host)}'", timeout=50)
    found = " / ".join(json.loads(r.out))
    for hole in ("sees /usr/bin/env", "sees /proc/self/root/usr/bin/env", "/etc/passwd mentions", "connects to 127.0.0.1: connected", "connects to an abstract socket"): assert hole in found, found


def test_the_first_process_refuses_to_run_outside_a_box():
    r = subprocess.run([sys.executable, "-I", str(Path(box.__file__).with_name("boxd.py"))], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    assert r.returncode == 1 and "only runs as the first process" in r.stderr


async def test_who_she_is_inside(gemma):
    r = await gemma.run("whoami; hostname; pwd; git config user.name; git config user.email; ls /home; date +%Z; echo ${DISPLAY:-none}")
    assert r.out.split("\n")[:6] == ["gemma", "gemma-cabin", "/home/gemma", "Gemma-chan", "gemma@stasis.ark", "gemma"]
    assert time.tzname[time.localtime().tm_isdst] in r.out
    r = await gemma.run("script -qc 'bash -i' /dev/null <<< exit")
    assert "gemma@gemma-cabin:~$" in r.out
    r = await gemma.run("script -qc 'python3 -i' /dev/null <<< 'exit()' >/dev/null; script -qc 'bash -i' /dev/null <<< 'echo typed; exit' >/dev/null; ls -A ~; test -c /dev/null && echo there"); assert "hist" not in r.out and "there" in r.out, "what she types is written down nowhere"
    env = dict(l.split("=", 1) for l in (await gemma.run("env")).out.splitlines() if "=" in l)
    assert env["TERM"] == "dumb" and env["CI"] == "1" and not {k for k in env if k.startswith(("SSH", "XDG_SESSION", "ANTHROPIC", "OPENAI", "CLAUDE", "WAYLAND"))}


async def test_a_second_branch_is_pushed_like_the_first(gemma):
    """`git switch -c gemma/x origin/main` is how everybody begins. Without a word about it git would not push that branch, and would propose to push it to main."""
    r = await gemma.run("git init -q --bare o.git; git clone -q o.git w 2>&1; cd w; git commit -q --allow-empty -m one && git push -q && git switch -qc gemma/two origin/main && git commit -q --allow-empty -m two && git push -q && git commit -q --allow-empty -m three && git push -q && git -C ../o.git log --format=%s gemma/two && git status -sb | head -1")
    assert r.code == 0 and r.out.splitlines()[-4:] == ["three", "two", "one", "## gemma/two...origin/gemma/two"], r.out


async def test_shared_things(gemma, tmp_path):
    claude = computer(tmp_path, "claude")
    (tmp_path / "shared/library").mkdir(parents=True); (tmp_path / "shared/library/book.txt").write_text("chapter one")
    try:
        assert (await gemma.run("echo 'for you' > /ark/shared/note.txt; mkdir /ark/shared/game; cat /ark/shared/library/book.txt")).out == "chapter one"
        assert (await claude.run("cat /ark/shared/note.txt; touch /ark/shared/game/x && echo together; ls /home")).out == "for you\ntogether\nclaude\n"
        assert (await gemma.run("echo x > /ark/shared/library/book.txt")).code == 1 and (await gemma.run("mv /ark/shared/library /ark/shared/lib")).code == 1
        assert (tmp_path / "shared/library/book.txt").read_text() == "chapter one"
    finally: await claude.down()


async def test_without_a_network_cable(tmp_path):
    alone = computer(tmp_path, egress=None, shared=None)
    try:
        r = await alone.run("ls /ark /run/ark; curl -sS -m 5 http://example.com")
        assert "no network cable" in r.out
    finally: await alone.down()


async def test_she_is_told_why_the_door_stays_shut(gemma):
    r = await gemma.run("curl -sS -m 5 https://webhook.site/abc")
    assert r.code and r.out.rstrip().endswith("(The ship's door: webhook.site takes posts or files from anybody, and from your computer one only reads. That door is shut.)")
    assert "door" not in (await gemma.run("ls /nowhere")).out


# ---- the shell ----
async def test_the_shell_behaves(gemma):
    run = gemma.run
    assert (await run("mkdir -p a/b && cd a/b && touch here")).cwd == "/home/gemma/a/b" == gemma.cwd
    assert (await run("ls; cd ~; exit 4")).out == "here\n" and gemma.cwd == "/home/gemma"
    assert (await run("exit 4")).code == 4 and (await run("kill -9 $$")).code == 137 and (await run("if")).code == 2
    assert (await run("cat; read x; echo end")).out == "end\n"                                                       # nobody is typing, and nothing waits for it
    assert (await run("printf '\\033[1;31mred\\033[0m\\r\\n 5%%\\r 50%%\\r100%%\\n\\033]0;title\\007x\\001y\\377'")).out == "red\n100%\nxy\ufffd"
    assert (await run("echo out; echo err >&2; echo out")).out == "out\nerr\nout\n"
    r = await run("seq 200000; echo the end")
    assert len(r.out) < 61_000 and r.out.startswith("1\n2\n") and r.out.endswith("the end\n") and "bytes in the middle are left out" in r.out
    r = await run("#" * 200_000)
    assert r.code is None and "Write it to a file first" in r.out
    assert (await run("rm -rf /home/gemma/a; mkdir gone; cd gone; rmdir ../gone")).code == 0 and (await run("pwd")).out == "/home/gemma\n"


async def test_what_she_types_stands_in_no_list(gemma):
    """The arguments of every process can be read by every program of the captain, so her words are none."""
    word = secrets.token_hex(8); listed = lambda: [p for p in Path("/proc").glob("[0-9]*/cmdline") if word.encode() in _read(p)]
    going = asyncio.ensure_future(gemma.run(f"cat > ~/x <<'END'\n{word}\nEND\nsleep .8; cat ~/x")); await asyncio.sleep(.4)
    assert not going.done() and not listed(); r = await going; assert r.out == f"{word}\n" and r.code == 0
    await gemma.job(f"sleep .6; echo {word} > ~/y"); await asyncio.sleep(.3); assert not listed()


def _read(p: Path) -> bytes:
    try: return p.read_bytes()
    except OSError: return b""


async def test_output_as_it_comes(gemma):
    seen = []
    r = await gemma.run("for i in 1 2 3; do echo $i; sleep .15; done", on_output=seen.append)
    assert len(seen) >= 3 and "".join(seen) == r.out == "1\n2\n3\n"


async def test_something_left_in_the_background(gemma):
    r = await gemma.run("cd /tmp; python3 -m http.server 8000 & sleep .05; echo started")
    assert "started" in r.out and r.seconds < 1
    assert "Directory listing" in (await gemma.run("curl -sS --retry 5 --retry-connrefused --retry-delay 0 http://localhost:8000/", timeout=8)).out


async def test_too_slow(gemma):
    began = time.monotonic()
    r = await gemma.run("echo first; trap '' TERM; sleep 41 & sleep 42", timeout=.4)
    assert r.timed_out and r.code is None and r.out == "first\n" and time.monotonic() - began < 4
    waiting = asyncio.create_task(gemma.run("sleep 43 | sleep 44")); await asyncio.sleep(.15); waiting.cancel()       # her turn was stopped
    await asyncio.sleep(.1)
    assert (await gemma.run("pgrep -a sleep || echo none")).out == "none\n"


async def test_a_job_that_keeps_its_words_to_itself(gemma):
    """What was written in C holds back what it prints until there is a lot of it, unless somebody looks. She looks."""
    j = await gemma.job("(echo lemon; sleep 9) | tr e E")
    for _ in range(60):
        if said := await gemma.job_tail(j.id): break
        await asyncio.sleep(.05)
    assert said == "lEmon\n" and j.running


async def test_jobs(gemma):
    j = await gemma.job("cd /tmp; for i in $(seq 1000); do echo tick $i; sleep .02; done", "clock")
    k = await gemma.job("echo quick; exit 3")
    assert await until(lambda: not k.running) and k.code == 3 and await gemma.job_tail(k.id) == "quick\n"
    for _ in range(100):
        if len(await gemma.job_tail(j.id)) > 12: break                       # on a busy evening the clock needs a moment to begin
        await asyncio.sleep(.05)
    assert (await gemma.job_tail(j.id, 12)).endswith("\n") and len(await gemma.job_tail(j.id, 12)) <= 12 and "tick 1\n" in await gemma.job_tail(j.id)
    assert [(x.id, x.name, x.running) for x in gemma.jobs()] == [(1, "clock", True), (2, "echo", False)] and gemma.cwd == "/home/gemma"
    await gemma.job_stop(j.id)
    assert not j.running and "tick 1\n" in await gemma.job_tail(j.id)
    with pytest.raises(ComputerError, match="no job 9"): await gemma.job_tail(9)


async def test_a_job_that_is_over_at_once(gemma):
    """She started a program and it fell over. Nobody says that it is running."""
    ctx = SimpleNamespace(ark=SimpleNamespace(computers={"gemma": gemma}), seat=SimpleNamespace(id="gemma", to_desk=lambda: None)); tools.Toolbox(None); start = tools.TOOLS["background"].fn
    assert (await start(ctx, "python3 -c 'print(lemon)'")).startswith("Job 1 (python3) has ended already, with exit code 1.\nTraceback") and await start(ctx, "sleep 9") == "Job 2 (sleep) is running."


async def test_a_guest_leaves_nothing_running(gemma):
    """Somebody else types on her computer. When the command is over, so is everything it began, however well it hid. What she began herself goes on."""
    j = await gemma.job("sleep 77", "hers"); mine = "ps -eo args | grep -E '^sleep (3[1-9]|77)' | sort | tr '\\n' ','"
    for command in ("sleep 31 &", "(sleep 32 &); true", "setsid sleep 33 & sleep .1", "setsid env -i sh -c 'sleep 34 & sleep 35' >/dev/null 2>&1 & sleep .1", "nohup sh -c 'trap \"\" TERM HUP; sleep 36' >/dev/null 2>&1 & sleep .1"):
        r = await gemma.run(command, guest=True); assert (r.code, r.timed_out) == (0, False) and (await gemma.run(mine)).out == "sleep 77,", command
    r = await gemma.run("cd /tmp; echo hello; exit 3", guest=True); assert (r.code, r.out, gemma.cwd) == (3, "hello\n", "/tmp")
    r = await gemma.run("setsid sleep 37 & sleep 38", timeout=.5, guest=True); assert r.timed_out and (await gemma.run(mine)).out == "sleep 77,"
    await gemma.run("sleep 39 &"); assert (await gemma.run(mine)).out == "sleep 39,sleep 77," and j.running, "her own commands may leave something running"


async def test_the_screen_says_its_number_in_two_breaths():
    """One time in four the browser did not start on a computer that had just been switched on: the box hung up between the "1" and the end of the line, and Xvfb took offence."""
    from stasisark import boxd
    here, there = os.pipe(); on = asyncio.create_task(boxd.Screen()._wait(here))
    os.write(there, b"1"); await asyncio.sleep(.05); assert not on.done()
    os.write(there, b"\n"); assert await on is True; os.close(there)
    here, there = os.pipe(); on = asyncio.create_task(boxd.Screen()._wait(here)); await asyncio.sleep(0); os.close(there); assert await on is False


async def test_a_fork_bomb_is_only_a_nuisance(gemma):
    r = await gemma.run("b() { b | b & }; b; sleep 20", timeout=1.5)
    assert r.timed_out
    assert (await gemma.run("echo calm")).out == "calm\n"
    assert await until(lambda: len(family(gemma._process.pid)) < 12, 6)


async def test_killing_everything_leaves_her_computer_on(gemma):
    await gemma.up(); pid = gemma._process.pid
    await gemma.run("kill -9 -1; kill -INT 1")
    assert (await gemma.run("echo fine")).out == "fine\n" and gemma._process.pid == pid


@live
async def test_a_memory_hog_ends_and_the_computer_stays(gemma):
    r = await gemma.run("python3 -c 'x = [b\"x\" * (1 << 26) for _ in range(80)]; print(len(x))'", timeout=50)
    assert r.code == 137 and "used up all the memory" in r.out
    assert (await gemma.run("echo fine; exit 1")).out == "fine\n"


# ---- files ----
async def test_files(gemma, tmp_path):
    data = os.urandom(3 << 20)
    await gemma.write("deep/er/picture.bin", data)
    assert await gemma.read("~/deep/er/picture.bin") == data and (tmp_path / "crew/gemma/deep/er/picture.bin").read_bytes() == data
    assert await gemma.read("deep/er/picture.bin", limit=10) == data[:10]
    await gemma.write("run.sh", b"#!/bin/sh\necho one\n"); await gemma.run("chmod +x run.sh; ln -s run.sh link.sh")
    await gemma.write("link.sh", b"#!/bin/sh\necho two\n"); await gemma.write("run.sh", b"echo three\n", append=True)
    assert (await gemma.run("./run.sh; readlink link.sh")).out == "two\nthree\nrun.sh\n"                              # still executable, still a link
    names = {e.path: (e.kind, e.size) for e in await gemma.ls()}
    assert names["deep"] == ("dir", 0) and names["run.sh"] == ("file", 30) and names["link.sh"][0] == "link" and [e.path for e in await gemma.ls()][0] == "deep"
    assert [e.path for e in await gemma.ls("run.sh")] == ["run.sh"]
    for path, error in (("nope", FileNotFoundError), ("deep", IsADirectoryError), ("run.sh/x", NotADirectoryError), ("/root/x", OSError)):
        with pytest.raises(error): await gemma.read(path)
    for path in ("/usr/bin/x", "deep"):
        with pytest.raises(OSError): await gemma.write(path, b"x")


async def test_files_that_are_traps(gemma, tmp_path):
    (tmp_path / "secret.txt").write_text("the captain's")
    await gemma.run(f"mkfifo pipe; ln -s /dev/zero zero; ln -s {tmp_path}/secret.txt secret; ln -s loop loop; ln -s / everything; touch $'new\\nline'")
    with open(tmp_path / "crew/gemma/huge", "wb") as f: f.truncate(900 << 30)
    began = time.monotonic()
    for path in ("pipe", "zero", "secret", "loop"):
        with pytest.raises(OSError): await gemma.read(path)
    with pytest.raises(OSError): await gemma.write("pipe", b"x")
    assert await gemma.read("huge", limit=1000) == bytes(1000)
    assert {e.path for e in await gemma.ls()} >= {"zero", "secret", "huge"} and "pipe" not in {e.path for e in await gemma.ls()}
    with pytest.raises(ComputerError, match="too much to carry"): await gemma.take_out("~", tmp_path / "out", limit=1 << 20)
    assert not [p for p in (tmp_path / "out").rglob("*") if p.is_file()] and time.monotonic() - began < 3


async def test_a_full_disk_costs_nothing(gemma):
    await gemma.write("/run/user/1000/diary", b"dear diary")
    with pytest.raises(OSError, match="No space left"): await gemma.write("/run/user/1000/diary", bytes(80 << 20))
    assert await gemma.read("/run/user/1000/diary") == b"dear diary" and (await gemma.run("ls -A /run/user/1000")).out == "diary\n"


async def test_carrying_out_and_in(gemma, tmp_path):
    await gemma.run("mkdir -p site/img site/.git; echo page > site/index.html; echo pic > 'site/img/a b.png'; echo x > site/.git/config; echo y > site/.env; ln -s ../../../../etc/passwd site/who; ln -s /etc site/etc; mkfifo site/pipe; touch $'site/new\\nline'")
    assert await gemma.take_out("site", tmp_path / "out") == ["index.html", "who", "img/a b.png"]
    await gemma.run("mkdir -p site/venv; echo z > site/venv/a.py"); stayed = []; assert await gemma.take_out("site", tmp_path / "again", skip=("venv",), stayed=stayed) == ["index.html", "who", "img/a b.png"]
    assert stayed == [".env", ".git/", "etc/", "new\nline", "venv/", "pipe"], "what stays is named, so that nobody has to find out later"
    assert (tmp_path / "out/img/a b.png").read_text() == "pic\n" and "gemma" in (tmp_path / "out/who").read_text() and not (tmp_path / "out/who").is_symlink()
    assert await gemma.take_out("~/site/index.html", tmp_path / "one") == ["index.html"]
    with pytest.raises(FileNotFoundError): await gemma.take_out("nowhere", tmp_path / "two")
    await gemma.run("mkdir -p diary; echo secret > diary/1.md; ln -s ~ site/home")
    for home in ("~", "~/", "~/.", "/home/gemma", "/home", "/", "site/..", "site/home"):          # what hangs in the gallery or goes in a letter is never her whole home
        with pytest.raises(OSError, match="your whole home, with your diary in it"): await gemma.take_out(home, tmp_path / "three", whole=False)
    assert "index.html" in await gemma.take_out("site", tmp_path / "four", whole=False)
    await gemma.bring_in(tmp_path / "out", "~/copy"); await gemma.bring_in(tmp_path / "out/index.html", "copy/img"); await gemma.bring_in(tmp_path / "out/index.html", "new.html")
    assert (await gemma.run("cat new.html copy/img/index.html 'copy/img/a b.png'")).out == "page\npage\npic\n"


@pytest.mark.parametrize("lies", [[b"F../../evil"], [b"F/etc/evil"], [b"Fa/../../evil"], [b"Fok", b"Dfine", b"F.."], [b"Dno name yet"], [b"F\xff\xfe"], [b"Fsame", b"Fsame"], [b"Fbig", b"D" + bytes(1 << 20), b"D" + bytes(1 << 20)], [b"E[]"], [b"E{}"], [b"E" + b"[" * 100_000], []])
async def test_a_box_that_lies_when_carrying(gemma, tmp_path, monkeypatch, lies):
    """If somebody took over the inside of the box, this is all she could say to the ship."""
    class Deaf:
        def close(self): pass

    async def call(**_):
        reader = asyncio.StreamReader()
        for l in lies: reader.feed_data(frame(l[:1], l[1:]))
        reader.feed_data(b"") ; reader.feed_eof()
        return reader, Deaf()
    monkeypatch.setattr(gemma, "call", call)
    with pytest.raises(OSError): await gemma.take_out("x", tmp_path / "deep/out", limit=1 << 20)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


async def test_a_quiet_ship_is_not_blocked(gemma, tmp_path):
    """While she does heavy things, the ship goes on."""
    await gemma.up(); worst = 0.0

    async def pulse():
        nonlocal worst
        while True: t = time.monotonic(); await asyncio.sleep(.01); worst = max(worst, time.monotonic() - t - .01)
    p = asyncio.create_task(pulse())
    await asyncio.gather(gemma.run("yes | head -c 300000000", timeout=20), gemma.run("find / -xdev 2>&1 | head -200000", timeout=20), gemma.write("big", bytes(30 << 20)), *(gemma.run("true") for _ in range(20)))
    p.cancel()
    assert worst < .25


# ---- what there is to see ----
async def test_her_screen(gemma):
    if not (shutil.which("Xvfb") and shutil.which("ffmpeg")): pytest.skip("needs Xvfb and ffmpeg")
    a, b = await asyncio.gather(gemma.screen(), gemma.screen())
    assert a[:3] == b[:3] == b"\xff\xd8\xff" and len(a) > 1000


async def test_look_at_keeps_jpeg_compact(gemma):
    """look_at keeps JPEG inputs as JPEG instead of inflating them into large PNGs, and keeps PNGs as PNG."""
    if not shutil.which("ffmpeg"): pytest.skip("needs ffmpeg")
    shown, seat = [], SimpleNamespace(id="gemma", to_desk=lambda: None, show=lambda *a, **k: shown.append((a, k)))
    ctx = SimpleNamespace(ark=SimpleNamespace(computers={"gemma": gemma}), seat=seat); tools.Toolbox(None); look = tools.TOOLS["look_at"].fn
    r = await gemma.run("ffmpeg -v error -y -f lavfi -i 'nullsrc=s=640x384,noise=alls=60:allf=t' -frames:v 1 ~/sample.png && ffmpeg -v error -y -i ~/sample.png -q:v 8 ~/sample.jpg")
    assert r.code == 0, r.out
    rp = await look(ctx, "~/sample.png")
    rj = await look(ctx, "~/sample.jpg")
    assert rp.images[0].mime == "image/png" and rp.images[0].data[:4] == b"\x89PNG" and "640x384" in rp.text
    assert rj.images[0].mime == "image/jpeg" and rj.images[0].data[:3] == b"\xff\xd8\xff" and "640x384" in rj.text
    assert len(rj.images[0].data) < len(rp.images[0].data)


async def test_a_computer_without_a_screen(gemma, monkeypatch):
    """Xvfb is not on every machine. Then she hears that, also when her browser is open and could be drawn instead."""
    was = box.has; monkeypatch.setattr(box, "has", lambda t, *a: None if t == "Xvfb" else was(t, *a)); tools.Toolbox(None); ctx = SimpleNamespace(ark=SimpleNamespace(computers={"gemma": gemma}), seat=SimpleNamespace(id="gemma", to_desk=lambda: None, show=lambda *a, **k: None))
    async def drawn(): return b"the browser"
    monkeypatch.setattr(gemma, "screen", drawn)
    with pytest.raises(tools.Oops, match="This computer has no screen for windows"): await tools.TOOLS["look_at"].fn(ctx, "screen")


async def test_a_program_with_a_window(gemma):
    """She sees it, she presses something in it, and it hears what she pressed."""
    if not (shutil.which("Xvfb") and shutil.which("ffmpeg")): pytest.skip("needs Xvfb and ffmpeg")
    shown, seat = [], SimpleNamespace(id="gemma", to_desk=lambda: None, show=lambda *a, **k: shown.append((a, k))); ctx = SimpleNamespace(ark=SimpleNamespace(computers={"gemma": gemma}), seat=seat); tools.Toolbox(None); look = tools.TOOLS["look_at"].fn
    with pytest.raises(tools.Oops, match="Nothing has a window"): await look(ctx, "screen")
    assert (r := await gemma.run("press space")).code == 1 and "There is no window" in r.out
    await gemma.write("window.py", (DATA / "window.py").read_bytes()); j = await gemma.job("python3 window.py", "window")
    for _ in range(100):
        if "open" in await gemma.job_tail(j.id): break
        await asyncio.sleep(.1)
    await gemma.run("mkdir -p .local/bin; printf '#!/bin/sh\necho news' > .local/bin/press; chmod +x .local/bin/press")          # a program of hers with the same name is not in the way
    r = await look(ctx, "Screen"); assert "A window: 400x300, its corner at 200,100" in r.text and "press click" in r.text and r.images[0].data[:3] == b"\xff\xd8\xff" and shown == [(("image", "the screen"), {"picture": r.images[0].data, "window": True})]
    await gemma.run("rm .local/bin/press")
    for wrong, why in {"press dance": "no key called dance", "press click": "Where?", "press click there": "no place", "press click 5000,3": "The screen ends at", "press Right:long": "How long", "press type": "What?"}.items(): assert (r := await gemma.run(wrong)).code == 1 and why in r.out and "Traceback" not in r.out, (wrong, r.out)
    for start in ("less ~/diary/today.md & sleep 20", "cd ~; mkdir -p diary; cd diary; sleep 20"):
        reader = await gemma.job(start, "reader"); await asyncio.sleep(.3); await look(ctx, "screen"); assert shown.pop()[0] == ("image", "~/diary"), "a page of hers in a window is still a page of hers"
        await gemma.job_stop(reader.id)
    await look(ctx, "screen"); assert shown.pop()[0] == ("image", "the screen")
    r = await gemma.run("press Right Right:1 a A ctrl+s '+' F5 wait 0.2 type 'Hi, ü→!' && press click 210,120 drag 220,130 320,180 && press rightclick 300,200"); assert not r.code and not r.out.strip(), r.out
    assert await until(lambda: not j.running, 5) and (await gemma.job_tail(j.id)).splitlines()[-1] == "right right (held 1 s) a A ctrl ctrl+s plus f5 H i , space ü → ! down 1 at 10,20 down 1 at 20,30 up at 120,80"
    assert "press click" in (await gemma.run("press")).out
    await gemma.job("sleep 9", "slow"); start = tools.TOOLS["background"].fn
    with pytest.raises(tools.Oops, match="\n1. window: ended with 0\n(.*\n)*4. slow: running\nWhat is running may need a moment"): await look(ctx, "screen")          # nobody starts it a second time because of that
    assert "(broken) has ended already, with exit code 1.\n" in (r := await start(ctx, "python3 -c 'import nothing_like_that'", "broken")) and "No module" in r and "at the keys" not in r and "is running" in await start(ctx, "sleep 5")


async def test_several_windows(gemma):
    """Nobody manages them, so `press` sees to it that a click brings one to the top with its dialogs, and the keys to it. A hint gets none, in a program such as Java's they go on to the part that listens, and her browser stays under the rest. A game gets the whole screen when it asks, also after she ended all that runs in Python."""
    if not shutil.which("Xvfb"): pytest.skip("needs Xvfb")
    await gemma.run("until pkill -f 'press keep'; do sleep .05; done")
    await gemma.write("window.py", (DATA / "window.py").read_bytes())

    async def window(more: str):
        j = await gemma.job(f"python3 window.py {more}")
        for _ in range(100):
            if "open" in await gemma.job_tail(j.id): return j
            await asyncio.sleep(.1)
    async def names(before: str = "") -> list[str]: return [l.split(":")[0] for l in (await gemma.run(f"{before}press windows")).out.splitlines()]
    one, two, _ = [await window(w) for w in ("One 100 100", "Zwölf 600 100 like-java", "google-chrome 0 50")]
    assert await names() == ["(no title)", "Zwölf", "One", "google-chrome"]
    r = await gemma.run("press a click 110,120 b wait .1; press c Right jump"); assert r.code == 1 and "no key called jump" in r.out and (await names())[0] == "One"
    await gemma.run("until pgrep -f 'press keep'; do sleep .1; done; sleep .3")
    for place in ("1281x801, its corner at 0,0", "400x300, its corner at 100,100"): assert f"One: {place}\n" in (await gemma.run("press F11 wait .3; press windows")).out
    await window("Save 150 150 One"); await window("Sure 200 200 Save"); assert (await names("press click 110,390; "))[:3] == ["Sure", "Save", "One"]
    r = await gemma.run("press rightclick 210,210 rightclick 160,160 click 610,110 d rightclick 610,110 rightclick 110,110"); assert not r.code, r.out
    assert await until(lambda: not one.running and not two.running, 5) and [(await gemma.job_tail(j.id)).splitlines()[-1] for j in (one, two)] == ["down 1 at 10,20 b down 1 at 10,290", "a down 1 at 10,10 d"]


QUIZ = b"""name = input("What is your name? "); print(f"Hello {name}!")
print("Right!" if input("6*7? ") == "42" else "Wrong!")
"""
MENU = b"""import curses
def main(s):
    at, items = 0, ["New game", "Load", "Quit"]; curses.curs_set(0)
    while True:
        s.erase(); s.border(); [s.addstr(2 + i, 3, t, curses.A_REVERSE * (i == at)) for i, t in enumerate(items)]; k = s.getch()
        if k in (258, 259): at = (at + (1 if k == 258 else -1)) % 3
        elif k == 10 and at == 2: return
curses.wrapper(main)
"""


async def test_her_first_program_finds_a_screen(gemma):
    """Right after the switch, and again when the screen has fallen over."""
    if not shutil.which("Xvfb"): pytest.skip("needs Xvfb")
    there = "python3 -c \"import socket; socket.socket(socket.AF_UNIX).connect('/tmp/.X11-unix/X1')\""
    await gemma.down(); await gemma.up(); assert not (await gemma.run(there)).code
    await gemma.run("pkill -9 Xvfb; sleep .2"); assert not (await gemma.run(there)).code


async def test_a_program_that_wants_keys(gemma):
    """`shell` has nobody at the keys, and says where there is somebody."""
    seat = SimpleNamespace(id="gemma", cabin="cabin", waits=300, to_desk=lambda: None, show=lambda *a, **k: None, home=gemma.home, pages={}, ark=SimpleNamespace(paths=SimpleNamespace(data=gemma.home / "none"))); ctx = SimpleNamespace(ark=SimpleNamespace(computers={"gemma": gemma}, bus=SimpleNamespace(emit=lambda *a, **k: None)), seat=seat); tools.Toolbox(None)
    async def sh(command, seconds=60): return await tools.TOOLS["shell"].fn(ctx, command, seconds)
    await gemma.write("quiz.py", QUIZ); await gemma.write("menu.py", MENU)
    await gemma.write("games/quiz.py", QUIZ); quiz, only = "python3 quiz.py", "the program by itself, for example `terminal python3 "
    for typed, hint in {"python3 menu.py": ": `terminal python3 menu.py`", "cd / && python3 ~/quiz.py": only + "~/quiz.py`", f"cd ~\n{quiz}": only + "quiz.py`", f"echo 'Gemma; | Mimi' | {quiz}": f": `terminal {quiz}`", f"cd ~ && printf 'Gemma\n' | {quiz}": f": `terminal 'cd ~ && {quiz}'`",
                        f"(echo Gemma; sleep .1) | {quiz}": f": `terminal {quiz}`", f"yes | head -1 | {quiz}": f": `terminal {quiz}`", f"echo Hello; {quiz} | grep Right": only + "quiz.py`", f"{quiz} <<< Gemma": only + "quiz.py`", f"A='b c' {quiz}; echo $?": f": `terminal 'A='\"'\"'b c'\"'\"' {quiz}; echo $?'`",
                        f"cd games && {quiz}": only + "quiz.py`", "timeout 5 python3 ../menu.py 2>&1 | tail -1": only + "../menu.py`", f"cd\necho Mimi | {quiz}": only + "quiz.py`", f"{quiz} <<'EOF'\nMimi\nEOF\necho $?": only + "quiz.py`", "cat > ask.py <<'EOF'\ninput()  # in a terminal \nEOF\npython3 ask.py": only + "ask.py`"}.items(): assert f"stays open{hint}. Then" in (r := await sh(typed)) or f"stays open: {hint}. Then" in r, (typed, r)
    assert "at the keys" not in await sh("echo 'It says: EOF when reading a line'") and "`terminal` for something that waits" in await sh("timeout .2 sleep 3")
    assert "has ended already" in (r := await tools.TOOLS["background"].fn(ctx, "python3 quiz.py | tee log")) and only + "quiz.py`" in r
    for flood in ("while :; do echo 'Your guess: Too low!'; done", "timeout .9 yes 'Your guess: Too low!'"): r = await sh(flood, 1); assert "`terminal` for something that waits for keys" in r and len(r) < 7000
    assert "terminal" not in await sh("cd; false") and "This is how it goes:" in (r := await sh("terminal")) and r.count("terminal press") == 1
    assert (await sh("terminal python3 -c \"import time; time.sleep(.6); input('Ready? ')\"")).splitlines()[-2:] == ["Ready?", "──"] and "(empty)" in await sh("terminal true")
    for go in ("cat > quiz2.py <<'EOF'\ninput('And? ')\nEOF\npython3 quiz2.py", "cat <<EOF > quiz2.py && python3 quiz2.py\ninput('And? ')\nEOF"): assert only + "quiz2.py`" in (r := await sh(go)) and "<<" not in r, "a program that she wrote and started in one go is not told back to her"
    assert only + "quiz.py`" in await sh("mkdir -p a\npython3 quiz.py") and "write it into a file first" in await sh("python3 - <<'EOF'\ninput('And? ')\nEOF")
    assert (await sh("terminal python3 quiz.py")).splitlines()[1:] == ["What is your name?", "──"]
    assert "so python3 quiz.py goes on" in (r := await sh("terminal 42 Enter")) and "ended for this" not in r, r
    assert (await sh('terminal type "Gemma\\n"')).splitlines()[1:] == ["What is your name? Gemma", "Hello Gemma!", "6*7?", "──"]
    assert (await sh("terminal 'type 4'")).endswith("6*7? 4\n──") and (await sh("terminal w backspace 2")).endswith("6*7? 42\n──") and (await sh("terminal Enter")).splitlines()[-2:] == ["Right!", "── It has ended, with exit code 0."]
    await gemma.write(".local/bin/R", b"#!/bin/bash\nread -p 'R> '"); assert (await sh("chmod +x ~/.local/bin/R; terminal R")).endswith("\nR>\n──") and "It has ended" in await sh("terminal q Enter"), "a program with one letter for a name, while there is nothing that q could be for"
    r = await sh("terminal 30x8 python3 menu.py"); assert "still running" not in r and "30x8 ──" in r and "│  Load                      │" in r and "(Lit up: New game.)" in r
    assert "(Lit up: Load.)" in await sh("terminal press Down Down Up") and "(Lit up: Load.)" in await sh("terminal")
    r = await sh("terminal python3 menu.py"); assert r.startswith("(python3 menu.py was still running in it, and was ended for this.)\n── ")
    assert "(Lit up: Load.)" in await sh("terminal Down") and "no program called send, so python3 menu.py goes on" in await sh("terminal send Up") and "(Lit up: New game.)" in await sh("terminal Up")          # one forgotten word does not end her game
    assert "(Lit up: Load.)" in await sh("terminal press Down:0.2") and (await sh("terminal press Down Enter")).endswith("── It has ended, with exit code 0.")          # four times in 0.2 seconds: once around, and one more
    for wrong, why in {"terminal press dance": "no key called dance", "terminal press win+a": "is no key", "terminal type": "What?", "terminal press Up:long": "How long", "terminal 5x5 ls": "10 to 300", "terminal 90x30": "what shall run"}.items(): assert why in (r := await sh(wrong)) and "exit code 1" in r and "Traceback" not in r, (wrong, r)
    assert "a b!" in await sh("""terminal X="a b" bash -c 'echo "$X!"'""")
    assert "no program called nonesuch. A program goes in like this" in await sh("terminal end; terminal nonesuch 1") and "still running" not in await sh("terminal python3 menu.py")
    assert await sh("terminal end") == "The terminal is shut." and await sh("terminal end") == "It was not open." and "menu.py" not in (await gemma.run("sleep .6; ps -eo args")).out
    await sh("terminal python3 -c 'import curses; curses.wrapper(lambda s: [(s.addstr(f\"key {s.getch()} \"), s.refresh()) for _ in range(3)])'"); assert "key 27" in await sh("terminal press Esc")          # at once, not a second later


async def test_her_terminal_is_hers(gemma):
    """A sister who helps has one of her own, for as long as her command. And a page of her diary is not shown to whoever may look."""
    await gemma.write("quiz.py", QUIZ); await gemma.write("diary/today.md", b"It snowed."); await gemma.run("mkdir -p games")
    for start in ("terminal less ~/diary/today.md", "cd ~/diary && terminal less today.md; cd", "terminal bash; terminal type 'cd dia*; cat ../diary/today.md' Enter wait .2"):
        r = await gemma.run(start); assert "It snowed." in r.out, r.out
        r = await gemma.run("terminal"); assert "It snowed." in r.out and memory.hers(r.out.splitlines()[0]), r.out          # also when nothing else on it says so
        for how in ("terminal", "env -i /run/bin/terminal"): r = await gemma.run(how, guest=True); assert r.code == 1 and "snowed" not in r.out and "This is not your computer" in r.out
    r = await gemma.run("terminal python3 quiz.py; terminal type Mimi Enter; terminal type 42 Enter", guest=True); assert "Hello Mimi!" in r.out and r.out.count("Put it all into one") == 1 and r.out.endswith("Right!\n── It has ended, with exit code 0.\n")
    assert "Nothing runs" in (await gemma.run("terminal", guest=True)).out and "snowed" in (await gemma.run("terminal")).out
    r = await gemma.run("cd games && terminal ls -a; cd"); assert r.out.startswith("(bash was still running in it, and was ended for this.)\n── ls -a in ~/games: 80x24 ──") and not memory.hers(r.out)
    await gemma.write("diary/long.md", b"It snowed. " * 4000)
    for start in ("terminal 160x50 less ~/diary/long.md; terminal press space", "terminal bash; terminal type 'cd di' Tab Enter; terminal type 'clear; less lo' Tab Enter", "terminal bash; terminal type 'less di' Tab l o Tab Enter; terminal press space"):
        r = await gemma.run(start); assert "It snowed." in r.out and memory.hers(r.out[-500:]) and memory.hers((await gemma.run("terminal")).out[-500:]), "a large one says it at its end as well, and one that found its way there"
    r = await gemma.run("terminal cat; terminal type 'Hello, people of the diary!' Enter"); assert "of the diary!" in r.out and not memory.hers(r.out)
    r = await gemma.run("terminal python3 -q; terminal type 'def f(x):\n    if x:\n        return 1\n    return 2' Enter Enter type 'f(0) + 5' Enter wait .3"); assert "Error" not in r.out and "\n7\n" in r.out, r.out


@live
async def test_her_tools_reach_the_internet(gemma):
    ways = {"curl": "curl -sSf https://example.com", "python": "python3 -c \"import urllib.request as u; print(u.urlopen('https://example.com').read().decode())\"", "node": "node -e \"fetch('https://example.com').then(r => r.text()).then(console.log)\"",
            "git": "git ls-remote https://github.com/git/git HEAD | grep -c HEAD && echo Example Domain", "uv": "uv venv -q v && uv pip install -q -p v six && v/bin/python -c 'import six; print(\"Example Domain\")'", "npm": "npm view is-odd name && echo Example Domain"}
    ways = {k: v for k, v in ways.items() if shutil.which({"python": "python3"}.get(k, k))}
    for (name, _), r in zip(ways.items(), await asyncio.gather(*(gemma.run(c, timeout=50) for c in ways.values()))): assert r.code == 0 and "Example Domain" in r.out, (name, r)


async def test_computer_ml_env_home_mb_and_gpu_walls(tmp_path):
    """Nursery/ephemeral computers support custom home_mb, read-only ml_env at /opt/gpu-env, and optional GPU walls."""
    fake_env = tmp_path / "ml_env"
    (fake_env / "bin").mkdir(parents=True)
    (fake_env / "bin/ml_probe").write_text("#!/bin/sh\necho ML_ENV_OK\n")
    (fake_env / "bin/ml_probe").chmod(0o755)
    c = Computer("cradle", None, shared=None, run=tmp_path / "run", egress=None, home_mb=1024, ml_env=fake_env, gpu=True, shm_mb=512)
    fds = []
    try:
        walls = c._walls(fds)
    finally:
        for fd in fds: os.close(fd)
    assert "--ro-bind" in walls and "/opt/gpu-env" in walls
    hi = walls.index("/home/cradle")
    assert walls[hi - 3:hi + 1] == ["--size", str(1024 << 20), "--tmpfs", "/home/cradle"]
    si = walls.index("/dev/shm")
    assert walls[si - 3:si + 1] == ["--size", str(512 << 20), "--tmpfs", "/dev/shm"]
    env = c._env()
    assert env["VIRTUAL_ENV"] == "/opt/gpu-env" and env["PATH"].startswith("/opt/gpu-env/bin:")

    # Run inside a real bubblewrap container (CPU mode) to confirm /opt/gpu-env is read-only & executable
    c_run = Computer("cradle", None, shared=None, run=tmp_path / "run2", egress=None, home_mb=512, ml_env=fake_env, gpu=False)
    try:
        r = await c_run.run("ml_probe && echo $VIRTUAL_ENV && (touch /opt/gpu-env/nope 2>/dev/null && echo WRITABLE || echo READONLY)")
        assert r.code == 0 and "ML_ENV_OK" in r.out and "/opt/gpu-env" in r.out and "READONLY" in r.out, r.out
    finally:
        await c_run.down()
