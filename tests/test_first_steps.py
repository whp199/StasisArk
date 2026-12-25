"""Somebody has just brought the ship home and does what the README says: signs in, names another mind, adds a girl, puts a folder into a letter."""

import base64
import re
import time
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web as http

from stasisark import __main__ as cli
from stasisark import enclosed, harness, memory, web, words
from stasisark.config import Config, Mind
from stasisark.endpoints import Endpoints
from stasisark.harness import cell, claude, codex
from stasisark.harness.fake import Fake
from stasisark.paths import Paths
from tests.aboard import ship
from tests.mocks.openai_like import OpenAILike, Row
from tests.test_another_computer import settings
from tests.test_ship import until

README = (Path(__file__).parents[1] / "README.md").read_text()
MAKE = harness.make
EXAMPLES = re.findall(r"```toml\n(.*?)```", README, re.S)


def test_every_example_in_the_readme_is_one_the_ship_understands(tmp_path):
    assert len(EXAMPLES) >= 3
    for text in EXAMPLES:
        if "name = " in text: (tmp_path / "config/crew").mkdir(parents=True, exist_ok=True); (tmp_path / "config/crew/ida.toml").write_text(text); c = settings(tmp_path, ""); assert c.seats["ida"].name == "Ida" and c.seats["ida"].card
        else: c = settings(tmp_path, text)
        assert not c.problems, text
        wanted = tomllib.loads(text); ports = [re.search(r":(\d+)/", e.url)[1] for e in c.endpoints.values() if "127.0.0.1" in e.url]; assert len(set(ports)) == len(ports), "two servers on one port"
        for id, girl in wanted.get("crew", {}).items(): assert girl.get("aboard", True) == (id in c.seats)


@pytest.mark.parametrize("name, text, why", [("Ida", 'name = "Ida"\n[mind]\nharness = "claude"\n', "small letters"), ("my ida", 'name = "Ida"\n[mind]\nharness = "claude"\n', "small letters"), ("ida", 'name = "Ida"\n', "mind"), ("ida", "name = Ida\n", ""), ("ida", 'name = "Ida"\nberth = "last"\n[mind]\nharness = "claude"\n', "last"), ("ida", 'name = "Ida"\ncard = 5\n[mind]\nharness = "claude"\n', "")])
def test_a_girl_whose_page_is_not_right_stays_ashore(tmp_path, name, text, why):
    """The others sail, and the captain reads which page it is."""
    (tmp_path / "config/crew").mkdir(parents=True); (tmp_path / f"config/crew/{name}.toml").write_text(text); c = settings(tmp_path, ""); assert len(c.seats) == 13 and len(c.problems) == 1 and f"{name}.toml" in c.problems[0] and why in c.problems[0]


@pytest.mark.parametrize("line, left", [("key_file = 5", True), ("start = true", True), ('gpu = "yes"', True), ('start = "true"', False)])
def test_one_wrong_word_about_a_server(tmp_path, line, left):
    c = settings(tmp_path, f'[endpoints.mine]\nkind = "openai"\nurl = "http://127.0.0.1:9/v1"\n{line}\n'); assert "mine" in c.endpoints and bool(c.problems) == left and all(line.split(" ")[0] in p for p in c.problems)


def test_the_key_lies_beside_the_settings(tmp_path, monkeypatch):
    """A rehearsal ship has settings of its own, and a key of its own as well."""
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False); c = settings(tmp_path, ""); assert Path(c.endpoints["openrouter"].key_file) == tmp_path / "config/openrouter.key" and c.endpoints["openrouter"].key() is None
    c = settings(tmp_path, f'[endpoints.openrouter]\nkey_file = "{tmp_path}/elsewhere"\n'); (tmp_path / "elsewhere").write_text("sk-or-x\n"); assert c.endpoints["openrouter"].key() == "sk-or-x"
    monkeypatch.delenv("ARK_CONFIG", raising=False); assert Path(Config(Paths(tmp_path / "data", Path.home() / ".config/stasisark")).endpoints["openrouter"].key_file) == Path.home() / ".config/stasisark/openrouter.key"


# ---- signed in or not ---------------------------------------------------------------------

@pytest.mark.parametrize("kind, module, file, login", [("claude", claude, ".credentials.json", "claude auth login"), ("codex", codex, "auth.json", "codex login")])
async def test_nobody_has_signed_in(tmp_path, monkeypatch, kind, module, file, login):
    """The bridge says so before anybody has pressed the bell, and whoever presses it reads why nothing happens."""
    who = {"claude": "claude", "codex": "astra"}[kind]; monkeypatch.setattr(module, "store", lambda: tmp_path / "login"); monkeypatch.setattr(cell, "find", lambda command: ([], f"/usr/bin/{command}"))
    async with ship(tmp_path, monkeypatch, only=(who,), chatter=0) as ark:
        monkeypatch.setattr(harness, "make", MAKE); ark.endpoints = SimpleNamespace(check=_nothing); s = ark.seats[who]; s.file.mind = Mind(kind); assert login in harness.missing(ark, s) and login in (await web.VERBS["minds"](ark))["seats"][who]["why"]
        (tmp_path / "login").mkdir(); (tmp_path / "login" / file).write_text("{}"); assert harness.missing(ark, s) == "" and not (await web.VERBS["minds"](ark))["seats"][who]["why"]


async def test_an_ordinary_night_is_nothing_in_the_way(tmp_path, monkeypatch):
    """The bridge lists who can be reached, and why not. Being asleep is no reason."""
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        ark.endpoints = SimpleNamespace(check=_nothing); c = ark.seats["claude"]; c.boarded = 1; c.set_state("asleep", time.time() + 3600, "It has been a full day.")
        async def why(): return (await web.VERBS["minds"](ark))["seats"]["claude"]["why"]
        assert await why() == ""
        ark.clock.breath[ark.clock._plan(c)] = (time.time() + 999, "Claude's plan needs a breather until 15:00."); assert await why() == "Claude's plan needs a breather until 15:00."
        ark.clock.breath.clear(); c.set_state("stasis", None, "Claude Code is not signed in."); assert await why() == "Claude Code is not signed in."


async def test_every_time_the_captain_calls(tmp_path, monkeypatch):
    """The state does not change, and still the captain hears the reason each time and not only the first."""
    async def no(self, persona, resume=None): raise harness.HarnessError("Claude Code is not signed in.")
    monkeypatch.setattr(Fake, "open", no)
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        heard = []; ark.bus.listen(lambda e: heard.append(e.data["text"]) if e.type == "ship" else None)
        for _ in range(3): heard.clear(); assert ark.clock.call_up("claude")[0] and await until(lambda: any("not signed in" in t for t in heard), 4)


async def test_a_key_that_lay_in_the_environment_is_named(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-pretend")
    async with ship(tmp_path, monkeypatch, only=("claude",), chatter=0) as ark:
        ark.endpoints = SimpleNamespace(check=_nothing); m = await web.VERBS["minds"](ark); assert m["endpoints"]["openrouter"]["found"] == "OPENROUTER_API_KEY" and "sk-or-pretend" not in str(m)
        monkeypatch.delenv("OPENROUTER_API_KEY"); assert (await web.VERBS["minds"](ark))["endpoints"]["openrouter"]["found"] == ""


async def _nothing(id): return SimpleNamespace(ok=False, why="nobody asked", models=[])


# ---- other servers ------------------------------------------------------------------------

class Ollama(OpenAILike):
    """It lists what is on the disk, and loads whatever a chat asks for."""
    def app(self):
        app = super().app(); app.router.add_get("/api/ps", self.ps); app.router.add_post("/api/generate", self.generate); return app
    async def ps(self, _): return http.json_response({"models": [{"name": id, "model": id, "context_length": m.context} for id, m in self.models.items() if m.loaded]})
    async def generate(self, r): d = await r.json(); self.models[d["model"]].loaded = d.get("keep_alive") != 0; self.log.append(("load " if d.get("keep_alive") != 0 else "unload ") + d["model"]); return http.json_response({"model": d["model"], "done": True})
    async def list_plain(self, _): return http.json_response({"object": "list", "data": [{"id": id, "object": "model", "owned_by": "library"} for id in self.models]})


async def test_ollama_loads_nothing_unasked(ark, tmp_path):
    """The list says what is on the disk and not what is on the card, and the card belongs to the captain until start is pressed."""
    import aiohttp
    async with Ollama("openai", **{"gemma4:31b": Row(context=49152), "tiny": Row(loaded=True)}) as server, aiohttp.ClientSession() as ark.http:
        ark.config = settings(tmp_path, f'[endpoints.ollama]\nkind = "openai"\nurl = "{server.base}"\ngpu = true\n'); ends = Endpoints(ark); on = lambda ms: {m.id: (m.loaded, m.context) for m in ms}
        assert on(await ends.models("ollama")) == {"gemma4:31b": (False, 0), "tiny": (True, 32768)}
        assert await ends.load("ollama", "gemma4:31b") == "gemma4:31b" and server.log == ["load gemma4:31b"] and on(await ends.models("ollama"))["gemma4:31b"] == (True, 49152)
        await ends.unload("ollama", "gemma4:31b"); assert server.log[-1] == "unload gemma4:31b" and not on(await ends.models("ollama"))["gemma4:31b"][0]
    async with OpenAILike("openai", **{"tiny": Row(loaded=True)}) as server, aiohttp.ClientSession() as ark.http:           # one that has no such page counts as before
        ark.config = settings(tmp_path, f'[endpoints.plain]\nkind = "openai"\nurl = "{server.base}"\ngpu = true\n'); assert [m.loaded for m in await Endpoints(ark).models("plain")] == [True]


HERE, NEAR, AWAY = words.MIND_HOME, words.MIND_NEAR, words.MIND_AWAY

@pytest.mark.parametrize("host, where", [("127.0.0.1", HERE), ("localhost", HERE), ("::1", HERE), ("192.168.1.20", NEAR), ("10.0.0.3", NEAR), ("100.100.1.2", NEAR), ("fd00::12", NEAR), ("nas", NEAR), ("bigbox.local", NEAR), ("openrouter.ai", AWAY), ("1.1.1.1", AWAY), ("2606:4700::1111", AWAY), ("", AWAY)])
def test_here_or_in_the_house_or_far_away(host, where): assert memory._where(host) == where


@pytest.mark.parametrize("url, where", [("http://127.0.0.1:1234/v1", HERE), ("http://[::1]:1234/v1", HERE), ("http://192.168.1.7:1234/v1", NEAR), ("https://example.org/v1", AWAY)])
async def test_she_knows_where_her_mind_runs(tmp_path, monkeypatch, url, where):
    """Not by whether the graphics card has to do with it, but by the address."""
    (tmp_path / "config").mkdir(); (tmp_path / "config/ark.toml").write_text(f'[endpoints.mine]\nkind = "openai"\nurl = "{url}"\n')
    async with ship(tmp_path, monkeypatch, only=("gemma",), chatter=0) as ark: ark.seats["gemma"].file.mind.endpoint = "mine"; page = memory.persona(ark, ark.seats["gemma"]); assert [w in page for w in (HERE, NEAR, AWAY)] == [w == where for w in (HERE, NEAR, AWAY)]


# ---- a folder in a letter -----------------------------------------------------------------

def put_in(*names): return [{"name": n, "data": base64.b64encode(n.encode()).decode()} for n in names]

async def test_a_whole_folder_from_the_captain(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("gemma",), chatter=0) as ark:
        l = await web.VERBS["letter"](ark, "gemma", "The garden game", "Have a look.", files=put_in("garden/index.html", "garden/js/a.js", "garden/js/deep/b.js", "garden/../../../.ssh/id")); row = ark.store.row("select * from letters where id=?", l["id"])
        it = ark.enclosed._of(row); at = ark.enclosed.folder(row); inside = {str(p.relative_to(at)) for p in at.rglob("*") if p.is_file()}; assert it["name"] == "garden" and it["folder"] and inside >= {"index.html", "js/a.js", "js/deep/b.js"}
        assert not list(tmp_path.rglob(".ssh")) and all(p.is_relative_to(ark.paths.data) for p in tmp_path.rglob("id"))
        two = await web.VERBS["letter"](ark, "gemma", "Two files", "And these.", files=put_in("a.txt", "b.txt")); assert ark.enclosed._of(ark.store.row("select * from letters where id=?", two["id"]))["name"] == "2 files"


async def test_a_letter_that_does_not_go_out_leaves_nothing_behind(tmp_path, monkeypatch):
    async with ship(tmp_path, monkeypatch, only=("gemma",), chatter=0) as ark:
        letter = web.VERBS["letter"]
        for a, more, why in ((("nobody", "x", "y"), {}, "Nobody aboard"), (("gemma", "x", "y" * 20001), {}, "fit into one letter"), (("gemma", "x", "y"), {"files": put_in(*(f"f/{n}" for n in range(web.MOST_FILES + 1)))}, "is the most that fits"), (("gemma", "x", "y"), {"files": [{"name": 5, "data": ""}]}, "could not be read")):
            with pytest.raises(web.No, match=why): await letter(ark, *a, **{"files": put_in("a.txt"), **more})
        assert not list(ark.enclosed.at.iterdir()) and not ark.store.row("select 1 from letters")


def test_stopping_the_ship_promises_nothing_else(tmp_path, monkeypatch, capsys):
    """Nobody goes to bed when it stops, so it does not say so."""
    monkeypatch.setenv("ARK_HOME", str(tmp_path / "data")); monkeypatch.setenv("ARK_CONFIG", str(tmp_path / "config")); assert cli.main(["down"]) == 0 and "not running" in capsys.readouterr().out
    assert "to bed" not in cli.HELP and not re.search(r"ark down.*bed", README)
