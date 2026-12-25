"""The room an older sister's program runs in: what can be seen from inside, and what ends with it."""

import asyncio
import json
import os
import re
import shutil
import signal
import sys
from pathlib import Path

import pytest

from stasisark.config import Mind
from stasisark.harness import Delta, Done, HarnessError, cell
from stasisark.harness.lines import Lines

pytestmark = pytest.mark.skipif(not shutil.which("bwrap"), reason="bubblewrap is not installed")
PROBE = """
import ctypes, glob, json, os, socket
def tries(do):
    try: do(); return 'yes'
    except OSError as e: return e.strerror
print(json.dumps({
    'root': sorted(os.listdir('/')), 'homes': os.listdir('/home'), 'cwd': os.getcwd(), 'here': os.listdir('.'), 'mind': sorted(os.listdir('/mind')), 'env': dict(os.environ),
    'passwd': open('/etc/passwd').read(), 'etc': sorted(os.listdir('/etc')), 'processes': len(glob.glob('/proc/[0-9]*')), 'host': socket.gethostname(),
    'write in mind': tries(lambda: open('/mind/new', 'w').write('x')), 'write in root': tries(lambda: open('/new', 'w').write('x')), 'write in home': tries(lambda: open('new', 'w').write('x')),
    'zone': os.readlink('/etc/localtime') if os.path.islink('/etc/localtime') else '', 'run': os.path.exists('/run/user'),
    'another room': tries(lambda: (_ for _ in ()).throw(OSError(ctypes.get_errno(), os.strerror(ctypes.get_errno()))) if ctypes.CDLL(None, use_errno=True).unshare(0x10000000) else None),
}))
"""


async def inside(folder, code=PROBE, binds=(), env=None):
    c = await cell.enter(Lines, "claude", folder, ["/usr/bin/python3", "-I", "-c", code], env=env or {}, binds=binds, name="probe")
    told = await asyncio.wait_for(c.inbox.get(), 10)
    await c.stop()
    assert told is not None, c.last_words()
    return told


async def test_nothing_of_the_captain_can_be_seen(tmp_path, monkeypatch):
    monkeypatch.setenv("ARK_TEST_SECRET", "saffron")
    monkeypatch.setenv("https_proxy", "http://127.0.0.1:9")
    (tmp_path / "letter.txt").write_text("hers")
    seen = await inside(tmp_path)
    assert seen["homes"] == ["claude"] and seen["cwd"] == "/home/claude" and seen["here"] == [] and seen["mind"] == ["letter.txt"]
    assert "saffron" not in json.dumps(seen["env"]) and seen["env"]["USER"] == "claude" and seen["env"]["https_proxy"] == "http://127.0.0.1:9" and "127.0.0.1" in seen["env"]["no_proxy"]
    assert seen["passwd"].count("\n") == 1 and seen["passwd"].startswith("claude:") and seen["host"] == "claude-cabin" and seen["processes"] <= 3
    for thing in (Path.home().name, os.uname().nodename):
        assert not re.search(rf"\b{re.escape(thing)}\b", json.dumps({k: v for k, v in seen.items() if k != "etc"})), thing
    assert not seen["run"] and "machine-id" not in seen["etc"] and "fstab" not in seen["etc"]
    assert seen["write in mind"] == "yes" and (tmp_path / "new").exists() and "Read-only" in seen["write in root"] and "Read-only" in seen["write in home"]
    assert seen["another room"] != "yes"
    if os.path.islink("/etc/localtime"): assert seen["zone"] == os.path.realpath("/etc/localtime")


async def test_the_shared_login_can_be_renewed_and_nothing_beside_it_be_read(tmp_path):
    store, mind = tmp_path / "store", tmp_path / "mind"
    (store / "projects").mkdir(parents=True); mind.mkdir()
    (store / "projects" / "diary.txt").write_text("private"); (store / "history.jsonl").write_text("private"); (store / "auth.json").write_text("old")
    (store / "link").symlink_to(store / "history.jsonl")
    seen = await inside(mind, """
import glob, json, os
found = {p: (open(p).read() if os.access(p, os.R_OK) else None) for p in glob.glob('/login/**', recursive=True) if os.path.isfile(p)}
open('/login/auth.json.tmp', 'w').write('renewed'); os.replace('/login/auth.json.tmp', '/login/auth.json')
print(json.dumps(found))
""", cell.shared_login(store, ("auth.json", "auth.lock")))
    assert seen.pop("/login/auth.json") == "old" and "private" not in str(seen)
    assert (store / "auth.json").read_text() == "renewed" and (store / "history.jsonl").read_text() == "private"


async def test_her_token_and_our_folders_are_not_on_the_command_line(tmp_path):
    c = await cell.enter(Lines, "claude", tmp_path, ["/usr/bin/python3", "-I", "-c", "import sys; print('{}', flush=True); sys.stdin.read()"], env={"ARK_TOKEN": "saffron"}, name="probe")
    await asyncio.wait_for(c.inbox.get(), 10)
    line = Path(f"/proc/{c.proc.pid}/cmdline").read_text()
    await c.stop()
    assert "bwrap" in line and "saffron" not in line and str(tmp_path) not in line


async def test_it_does_not_outlive_the_ship(tmp_path):
    """The ship is killed without a chance to tidy up; her program must not go on living."""
    ship = await asyncio.create_subprocess_exec(sys.executable, "-c", f"""
import asyncio, sys
from pathlib import Path
from stasisark.harness import cell
from stasisark.harness.lines import Lines
async def main():
    c = await cell.enter(Lines, "claude", Path({str(tmp_path)!r}), ["/usr/bin/python3", "-I", "-c", "import time; print('{{}}', flush=True); time.sleep(600)"], env={{}}, name="probe")
    await c.inbox.get(); print(c.proc.pid, flush=True); await asyncio.sleep(600)
asyncio.run(main())
""", stdout=asyncio.subprocess.PIPE, cwd=Path(cell.__file__).parents[2])
    room = int(await asyncio.wait_for(ship.stdout.readline(), 10))
    family = [room, *(int(p) for p in Path(f"/proc/{room}/task/{room}/children").read_text().split())]
    ship.send_signal(signal.SIGKILL); await ship.wait()
    for _ in range(60):
        if not any(Path(f"/proc/{p}").exists() for p in family): break
        await asyncio.sleep(0.05)
    assert len(family) == 2 and not any(Path(f"/proc/{p}").exists() for p in family)


async def test_a_program_that_will_not_stop_is_ended(ark, monkeypatch):
    class Stubborn(cell.InCell):
        name = "Mule"
        async def wake(self): self.child = await Lines.start([sys.executable, "-u", "-c", "import time; print('{}'); time.sleep(600)"], env={})
        async def say(self, text, images, effort): self._listening = True
        async def hush(self): pass
        def hear(self, msg, tell): yield Delta("no")
    monkeypatch.setattr(cell, "STOPPING", 0.3)
    mule = Stubborn(ark, ark.seats["claude"], Mind("mule"))
    await mule.open("You are a mule.")
    steps = []
    async with asyncio.timeout(5):
        async for step in mule.turn("Stop."):
            steps.append(step)
            if isinstance(step, Delta): await mule.interrupt()
    assert steps == [Delta("no"), Done("stopped")] and not mule.child.alive
    await mule.close()


async def test_without_bubblewrap_it_says_what_to_install(tmp_path, monkeypatch):
    monkeypatch.setattr(cell.shutil, "which", lambda name, path=None: None)
    with pytest.raises(HarnessError, match="Install the package `bubblewrap`"): await inside(tmp_path)


def test_a_file_that_holds_a_token_is_for_the_captain_alone(tmp_path):
    cell.keep(tmp_path / "deep" / "mcp.json", "one"); cell.keep(tmp_path / "deep" / "mcp.json", "two")
    assert (tmp_path / "deep" / "mcp.json").read_text() == "two" and (tmp_path / "deep" / "mcp.json").stat().st_mode & 0o777 == 0o600 and len(os.listdir(tmp_path / "deep")) == 1
