"""A child that speaks JSON lines: long lines, noise, questions, and every way of ending."""

import asyncio
import sys
import time

import pytest

from stasisark.harness import lines
from stasisark.harness.lines import Gone, Lines, Refused, Rpc

ECHO = "import sys, json\nfor line in sys.stdin: print(json.dumps({'got': len(line), 'tail': line[-12:-1]}), flush=True)"


async def child(code, kind=Lines, **env): return await kind.start([sys.executable, "-c", code], env=env, name="child")
async def hear(c, seconds=8): return await asyncio.wait_for(c.inbox.get(), seconds)


async def test_megabytes_in_one_line_both_ways():
    c = await child("import sys, json\nprint(json.dumps({'picture': 'x' * 2_000_000}), flush=True)\n" + ECHO)
    assert len((await hear(c))["picture"]) == 2_000_000
    await c.send({"picture": "y" * 2_000_000 + "end"})
    said = await hear(c)
    assert said["got"] > 2_000_000 and said["tail"].endswith('yend"}')
    await c.stop()
    assert c.proc.returncode == 0


async def test_a_line_beyond_all_measure_is_left_out_and_the_next_is_heard(monkeypatch):
    monkeypatch.setattr(lines, "LONGEST", 100_000)
    c = await child("print('{\"a\": \"' + 'x' * 1_000_000 + '\"}')\nprint('{\"b\": 2}', flush=True)")
    assert await hear(c) == {"b": 2} and await hear(c) is None


async def test_noise_does_not_disturb():
    c = await child("""
import sys, json
print('Welcome to the program!'); print('[1, 2]'); print(json.dumps({'first': 'ü – 灯台'}, ensure_ascii=False))
for _ in range(60): sys.stderr.write('grumble ' * 12_000 + chr(10))
sys.stderr.write('the lamp went out' + chr(10)); print(json.dumps({'second': 2}))
""", LANG="C.UTF-8", PYTHONIOENCODING="utf-8")
    assert await hear(c) == {"first": "ü – 灯台"} and await hear(c) == {"second": 2} and await hear(c) is None
    await c.stop()
    assert c.last_words() == "the lamp went out"


async def test_it_gets_no_more_of_our_environment_than_we_give(monkeypatch):
    monkeypatch.setenv("ARK_TEST_SECRET", "saffron")
    c = await child("import os, json; print(json.dumps(dict(os.environ)))", LAMP="green")
    seen = await hear(c)
    assert seen["LAMP"] == "green" and "saffron" not in seen.values()


# ---- questions and answers ----
PEER = """
import sys, json
say = lambda m: print(json.dumps(m), flush=True)
held = None
for line in sys.stdin:
    m = json.loads(line)
    if m.get('method') == 'slow': held = m['id']
    elif m.get('method') == 'quick': say({'jsonrpc': '2.0', 'id': m['id'], 'result': 'quick'}); say({'jsonrpc': '2.0', 'id': held, 'result': 'slow'})
    elif m.get('method') == 'bad': say({'jsonrpc': '2.0', 'id': m['id'], 'error': {'code': -7, 'message': 'the lamp is out'}})
    elif m.get('method') == 'ask': say({'jsonrpc': '2.0', 'id': 'q1', 'method': 'may/i', 'params': {}}); say({'jsonrpc': '2.0', 'method': 'news', 'params': {'n': 1}})
    elif m.get('method') == 'die': sys.stderr.write('ran out of oil'); sys.exit(3)
    elif m.get('id') == 'q1': say({'method': 'told', 'params': m})
"""


async def test_answers_find_their_questions():
    c = await child(PEER, Rpc)
    slow = asyncio.create_task(c.request("slow", {}))
    await asyncio.sleep(0.05)
    assert await c.request("quick", {}) == "quick" and await slow == "slow"
    with pytest.raises(Refused, match="the lamp is out") as e: await c.request("bad", {})
    assert e.value.code == -7
    with pytest.raises(Gone, match="did not answer"): await c.request("silence", {}, timeout=0.2)
    await c.stop()


async def test_a_question_of_its_own_is_always_answered():
    c = await child(PEER, Rpc)
    await c.notify("ask")
    assert (await hear(c))["method"] == "news"                  # the question itself is not for the turn
    assert (await hear(c))["params"]["error"]["code"] == -32601
    await c.stop()


# ---- ending ----
async def test_whoever_waits_is_told_when_it_dies():
    c = await child(PEER, Rpc)
    with pytest.raises(Gone, match="ran out of oil"): await c.request("die", {})
    assert await hear(c) is None and not c.alive and c.proc.returncode == 3
    with pytest.raises(Gone): await c.send({"anybody": "there"})


def lives(pid):
    try: return "\nState:\tZ" not in open(f"/proc/{pid}/status").read()
    except (FileNotFoundError, ProcessLookupError): return False


async def test_a_stubborn_child_ends_and_so_does_what_it_started(monkeypatch):
    c = await child("""
import json, os, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
helper = subprocess.Popen([sys.executable, '-c', 'import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(600)'])
print(json.dumps({'helper': helper.pid}), flush=True)
while True: time.sleep(1)
""")
    helper = (await hear(c))["helper"]
    began = time.monotonic()
    await c.stop(patience=0.2)
    assert time.monotonic() - began < 4 and c.proc.returncode == -9
    for _ in range(40):
        if not lives(helper): break
        await asyncio.sleep(0.05)
    assert not lives(helper)


async def test_killed_means_gone_at_once():
    c = await child(ECHO)
    c.kill()
    assert not c.alive
    assert await hear(c) is None
