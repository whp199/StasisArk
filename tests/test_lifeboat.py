"""The Life Boat: how something goes into it and out into the world, how it comes back, and the lightweight captain scrutiny gate."""

import asyncio
import base64
import json
import random
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from afloat import PNG, aboard, aboard_with, boat, desk, do, flags, git, hang, heard, lies, needed, out, outside, pull, pushes, story, through, told  # noqa: F401
from aiohttp.test_utils import TestClient, TestServer, unused_port

from stasisark import config, hand, logbook, memory, mirror, web
from stasisark.harbour import NotNow

pytestmark = needed


def card(title="Two hands", *makers, **more):
    return json.dumps({"title": title, "makers": [{"id": m} if isinstance(m, str) else m for m in makers], **more})


async def test_from_the_gallery_into_the_world(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>", "flake.png": PNG}, note="Shake it, and then wait until the last flake has come down again.")
    assert not ark.lifeboat.row() and not ark.paths.lifeboat.exists(), "nobody builds it before somebody asks"
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok and "Pull request 1: \"Snow globe\"" in r.text and "projects/snow-globe" in r.text and "a senior who has not proposed it herself" in r.text, r.text
    for s in ("claude", "neon", "astra"): assert "Gemma-chan would like to put \"Snow globe\" into the Life Boat" in heard(ark, s)
    assert "Snow globe" not in heard(ark, "qwen") + heard(ark, "gemma") and not lies(ark)
    for who in ("gemma", "qwen"):
        await pull(ark, who, do="look", number=1); assert not (await pull(ark, who, do="take", number=1)).ok
    assert "Look at it first" in (await pull(ark, "neon", do="take", number=1)).text
    assert "goes out into the world the next time" in await through(ark, 1, "neon") and "Neon has taken \"Snow globe\" into the Life Boat" in heard(ark, "gemma") and lies(ark) == {"projects/snow-globe": "new"}
    c = json.loads((ark.paths.lifeboat / "projects/snow-globe/card.json").read_text()); assert c["makers"] == [{"id": "gemma", "name": "Gemma-chan"}] and c["words"].startswith("Shake it, and then") and c["gallery"] == id and c["open"] == "index.html" and "license" not in c
    assert "Licence" not in (ark.paths.lifeboat / "README.md").read_text() and "Licence" not in (ark.paths.lifeboat / "projects/snow-globe/README.md").read_text()
    assert "no address" in (await boat(ark, "claude", do="look")).text and "no address" in (await boat(ark, "claude")).text
    with pytest.raises(NotNow, match="no address"): await do(ark, "boat_send", commit=ark.lifeboat.tip)
    v = await do(ark, "boat_address", url=ark.url); assert v["address"] == ark.url and v["public"] and "has given the Life Boat an address" in heard(ark, "astra") and not outside(ark, "for-each-ref")
    assert "senior crew sends" in (await boat(ark, "gemma", do="send", commit=ark.lifeboat.tip)).text
    r = await boat(ark, "claude", do="send"); assert r.ok and "projects/snow-globe: new" in r.text and not outside(ark, "for-each-ref"), "without a commit it only shows"
    commit = re.search(r"commit: ([0-9a-f]{12})", r.text)[1]; assert not (await boat(ark, "claude", do="send", commit="0" * 12)).ok
    r = await boat(ark, "claude", do="send", commit=commit); assert r.ok and "one piece" in r.text, r.text
    log = outside(ark, "log", "--format=%an|%ae|%cn|%s", "main").splitlines(); assert log == ["Claude|claude@stasis.ark|Claude|What lies in the boat", "Gemma-chan|gemma@stasis.ark|Claude|Snow globe, a project by Gemma-chan"], "finished pieces, and not how they came about"
    assert "[Snow globe](<projects/snow-globe/>), by Gemma-chan. Shake it, and then" in outside(ark, "show", "main:README.md") and outside(ark, "ls-tree", "-r", "--name-only", "main").split() == ["README.md", *(f"projects/snow-globe/{n}" for n in ("README.md", "card.json", "flake.png", "index.html"))]
    assert "is out in the world now" in heard(ark, "gemma") and lies(ark) == {"projects/snow-globe": "out"} and "already" in (await boat(ark, "neon", do="look")).text
    assert git(ark.paths.lifeboat, "status", "--porcelain") == "" and outside(ark, "rev-parse", "main^{tree}") == git(ark.paths.lifeboat, "rev-parse", "main^{tree}")


async def test_nobody_takes_in_her_own(aboard):
    """2-person rule: a senior cannot merge her own proposal; another senior or the captain takes it in."""
    ark = aboard; id = hang(ark, "claude", "Essay", {"index.html": "<p>essay</p>"}); await boat(ark, "claude", do="propose", number=id); await pull(ark, "claude", do="look", number=1)
    assert "only one of you has looked at" in (await pull(ark, "claude", do="take", number=1)).text and "Essay" not in heard(ark, "claude") and "Essay" in heard(ark, "neon"); await through(ark, 1, "neon")


async def test_captain_scrutiny_flags_and_no_false_positives(aboard):
    """Secrets, unexpected dotfiles, GPS metadata, and captain email/home/login wait for the captain; ordinary display names and opaque binaries flow freely."""
    ark = aboard; gps = b"\xff\xd8\xff\xe1" + b"Exif\0\0MM\0*" + b"\x88\x25\x00\x04\x00\x00\x00\x01" + bytes(50)
    # Ordinary words matching captain's display name ("Robin" / "Harbottle") and opaque binaries (.safetensors / .bin) + benign dotfiles (.gitignore) pass freely without flagging
    r = await story(ark, "qwen", "A story about Robin the bird in winter.", "Winter Robin", weights_safetensors=b"\0\1\2\3binary-weights", _gitignore="*.tmp\n")
    assert r.ok and not flags(ark, 1) and "captain needs to take a look" not in r.text, r.text
    await through(ark, 1, "claude"); assert lies(ark) == {"stories/winter-robin": "new"}

    # Genuine leak hazards trip lightweight captain scrutiny: API key, unexpected dotfile (via git push), GPS tag, captain email/login/home path
    cases = [
        ("Key", {"story.md": "token = ghp_" + "a1" * 18}, "looks like a key"),
        ("Gps", {"story.md": "ok", "pic.jpg": gps}, "location metadata"),
        ("Mail", {"story.md": "write to robin@example.org"}, "robin@example.org"),
        ("Login", {"story.md": "user harbottle77"}, "harbottle77"),
        ("Home", {"story.md": f"at {Path.home()}/notes"}, str(Path.home())),
    ]
    for n, (title, files, expect) in enumerate(cases, 2):
        desk(ark, "qwen", files); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title=title)
        assert r.ok and expect in " ".join(flags(ark, n)) and "captain needs to take a look" in r.text, (title, r.text)
        assert (await pull(ark, "claude", do="look", number=n)).ok
        t = await pull(ark, "claude", do="take", number=n); assert not t.ok and "captain's eye" in t.text, (title, t.text)
    # Hidden dotfiles pushed via git (outside .gitignore/.gitkeep/.editorconfig/.nojekyll) also wait for the captain
    r_dot = await pushes(ark, "qwen", "qwen/dot", {"stories/dot/card.json": card("Dot", "qwen"), "stories/dot/.env": "FOO=1\n"}, "Dot")
    assert r_dot.ok and "hidden file" in " ".join(flags(ark, 7)) and "captain needs to take a look" in r_dot.text, r_dot.text
    assert (await pull(ark, "claude", do="look", number=7)).ok and "captain's eye" in (await pull(ark, "claude", do="take", number=7)).text
    # Captain can inspect and take in a flagged PR directly
    v = await do(ark, "pull", id=2); assert v["boat"]["flags"] and not v["boat"]["never"]
    await do(ark, "pull_do", id=2, do="take", tip=v["tip"], base=v["base"])
    assert "stories/key" in lies(ark)


async def test_open_prs_visible_in_look_and_pulls(aboard):
    """Both `lifeboat(do='look')` and `pull_request` list open Life Boat PRs with captain-scrutiny vs ready status, stay fresh across merges, and never re-nag seniors on restart."""
    ark = aboard
    await story(ark, "gemma", "A bright story.", "Bright")
    await story(ark, "qwen", "Contact robin@example.org", "Secret")
    await story(ark, "gemma", "A second story.", "Second")
    for who, expect_bright in (("claude", "ready for you or another senior to take in"), ("gemma", "ready for another senior or the captain"), ("qwen", "ready for the senior crew")):
        looked = (await boat(ark, who, do="look")).text
        listed = (await pull(ark, who)).text
        for text in (looked, listed):
            assert "Bright" in text and expect_bright in text, (who, text)
            assert "Secret" in text and "waits for the captain's eye" in text, (who, text)
    # Merging PR #1 immediately re-checks open PRs #2 and #3 against the new main tip without re-notifying seniors
    before_claude = heard(ark, "claude")
    await through(ark, 1, "neon")
    assert ark.lifeboat.about(ark.given.pull_row(3)) == {"checked": True, "never": [], "flags": [], "decides": "", "ready": True}
    assert ark.lifeboat.flagged(2) and "Second" in ark.lifeboat.for_her(ark.seats["claude"])
    assert heard(ark, "claude") == before_claude, "merging PR #1 must not re-notify seniors about PR #3"
    # Restart (`start()` -> `moved()` -> `weigh(..., aside=True)`) populates `_checked` without re-notifying seniors
    fresh = type(ark.lifeboat)(ark); ark.lifeboat = fresh; fresh.start()
    await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"])
    assert fresh.about(ark.given.pull_row(3))["ready"] and fresh.flagged(2) and heard(ark, "claude") == before_claude
    # Also when the boat HAS an address, `lifeboat(do='look')` still includes open PRs waiting to go in
    await do(ark, "boat_address", url=ark.url)
    looked = (await boat(ark, "claude", do="look")).text
    assert "Second" in looked and "ready for you or another senior to take in" in looked and "Secret" in looked and "waits for the captain's eye" in looked


async def test_captain_scrutiny_on_send(aboard):
    """A leak flagged in main (e.g. hand-committed or captain-merged) requires the captain to click Send; clean sends flow freely for senior crew."""
    ark = aboard; await do(ark, "boat_address", url=ark.url); await ark.lifeboat.home(); top = ark.paths.lifeboat; at = top / "stories/mine"
    async def lay(said): git(top, "add", "-A"); git(top, "commit", "-qm", said); await ark.lifeboat.look()
    at.mkdir(parents=True); (at / "a.md").write_text("Send mail to robin@example.org"); await lay("By hand")
    look = await boat(ark, "claude", do="look"); assert "captain needs to take a look" in look.text and "robin@example.org" in look.text
    r = await out(ark, "claude"); assert not r.ok and "captain needs to take a look" in r.text and not outside(ark, "for-each-ref")
    # Captain sees the flag on boat_look and can still send it off
    w = await do(ark, "boat_look"); assert w["flags"] and not w["never"]
    assert (await do(ark, "boat_send", commit=w["commit"]))["n"] == 1 and "stories/mine/a.md" in outside(ark, "ls-tree", "-r", "--name-only", "main")
    # Hard structural violations (e.g. symlink) still block everyone, including the captain
    (at / "b.md").symlink_to("/etc/hostname"); await lay("A link")
    assert (await do(ark, "boat_look"))["never"]
    with pytest.raises(NotNow, match="is a link"): await do(ark, "boat_send", commit=ark.lifeboat.tip)
    (at / "b.md").unlink(); (at / "c.md").write_text("clean\n"); await lay("No link"); assert (await out(ark)).ok and "stories/mine/c.md" in outside(ark, "ls-tree", "-r", "--name-only", "main")


async def test_never(aboard):
    ark = aboard; h = ark.given.harbour; b = ark.given._berth(await ark.lifeboat.home())
    async def step(*lines): return (await h.write(b, b"commit refs/heads/gemma/x\nauthor G <g@stasis.ark> 1 +0000\ncommitter G <g@stasis.ark> 1 +0000\ndata 1\nx\nfrom " + (await h._ours(b)).encode() + b"\n" + b"".join(lines) + b"\ndone\n", "refs/heads/gemma/x"))["refs/heads/gemma/x"]
    async def no(*lines): await step(*lines); r = await pull(ark, "gemma", do="open", project="the Life Boat", branch="gemma/x", title="X"); assert r.ok and "cannot go out as it is" in r.text, r.text; await pull(ark, "claude", do="look", number=1); t = await pull(ark, "claude", do="take", number=1); assert not t.ok and "cannot go out as it is" in t.text; return r.text
    file = lambda path, data=b"x", mode="100644": f'M {mode} inline "{path}"\ndata {len(data)}\n'.encode() + data + b"\n"
    assert "is a link" in await no(file("art/x/link", b"/etc/passwd", "120000")); assert "another repository" in await no(b"M 160000 " + b"a" * 40 + b' "art/x/sub"\n'); assert "that nobody can see" in await no(file("art/x/a\\342\\200\\256b.txt"))
    assert "50 is the most" in await no(b'M 100644 inline "art/x/big.bin"\ndata %d\n' % (51 << 20) + bytes(51 << 20) + b"\n")
    assert "cannot go out as it is" in (await pull(ark, "neon", do="look", number=1)).text
    assert "needs another name" in await no(file("art/x/lamp/HEAD", b"ref: refs/heads/main\n")); r = await story(ark, "gemma", "x", lamp__head="ref: refs/heads/main\n", lamp__config="[core]\n\tfsmonitor = touch /tmp/x\n"); assert not r.ok and "a repository of its own" in r.text
    id = hang(ark, "gemma", "Present", {"index.html": "x"}, sealed="2999-01-01"); r = await boat(ark, "gemma", do="propose", number=id); assert not r.ok and "wrapped up" in r.text


async def test_what_the_ship_has_put_together_grows_old(aboard):
    """`Open me.html` has everything inside of it. After a push it is still the one from before, and whoever pushes is told."""
    ark = aboard; id = hang(ark, "gemma", "Lamp", {"index.html": "<script type=module src=main.js></script>", "main.js": "export const lamp = 'on';\n"}); r = await boat(ark, "gemma", do="propose", number=id); assert "Open me" not in r.text
    await pushes(ark, "gemma", "gemma/projects/lamp", {"projects/lamp/main.js": "export const lamp = 'off';\n"}); assert "an `Open me.html` in it, which has its modules inside of it" in heard(ark, "gemma") and "makes it anew" in heard(ark, "gemma"); await through(ark, 1)
    (ark.paths.works / str(id) / "main.js").write_text(new := "export const lamp = 'new';\n"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 2); assert base64.b64encode(new.encode()).decode() in (ark.paths.lifeboat / "projects/lamp/Open me.html").read_text(), "proposed once more, it is made anew"


async def test_with_git_and_after_a_push(aboard):
    """A push updates the PR and requires reviewers to look again; junior crew cannot decline."""
    ark = aboard; h = ark.given.harbour; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); await pull(ark, "claude", do="look", number=1)
    b, branch, was = ark.given._berth(ark.lifeboat.row()), "qwen/projects/moon-frog", ark.given.pull_row(1)["tip"]
    at = (await h.write(b, f'commit refs/heads/{branch}\nauthor Q <qwen@stasis.ark> 1 +0000\ncommitter Q <qwen@stasis.ark> 1 +0000\ndata 1\nx\nfrom {was}\nM 100644 inline "projects/moon-frog/index.html"\ndata 5\nother\n\ndone\n'.encode(), f"refs/heads/{branch}"))[f"refs/heads/{branch}"]
    await ark.given._pushed("qwen", "lifeboat", branch, at); assert "About your pull request 1" in heard(ark, "qwen")
    assert "pushed something new since you looked" in (await pull(ark, "claude", do="take", number=1)).text
    assert "senior crew decides" in (await pull(ark, "gemma", do="decline", number=1)).text and (await pull(ark, "claude", do="decline", number=1, text="Not this time.")).ok and "Not this time." in heard(ark, "qwen")
    assert web.state(ark)["pulls"][0]["by"] == "claude"


async def test_there_has_to_be_something_in_it(aboard):
    ark = aboard; propose = lambda: boat(ark, "gemma", do="propose", path="~/it", kind="art", title="Nothing"); desk(ark, "gemma", {"a.txt": "", "b/c.txt": ""}); r = await propose(); assert not r.ok and "There is nothing in it yet" in r.text
    desk(ark, "gemma", {"a.txt": "a", "card.json": "{}"}); r = await propose(); assert not r.ok and "yours needs another one" in r.text


async def test_two_would_like_the_same_in_it(aboard):
    """Same gallery work proposed twice deduplicates; concurrent unrelated pieces with the same title get distinct folders."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}); assert (await boat(ark, "gemma", do="propose", number=id)).ok
    r = await boat(ark, "qwen", do="propose", number=id); assert not r.ok and "Gemma-chan has proposed that already. It is pull request 1." in r.text and len(ark.given._asked_for(ark.lifeboat.row()["id"])) == 1
    assert (await boat(ark, "gemma", do="propose", number=id, about="It has got a second flake.")).ok and len(ark.given._asked_for(ark.lifeboat.row()["id"])) == 1, "she herself brings it up to date"
    # Concurrent same-title proposals from different makers for different works do NOT collide
    id2 = hang(ark, "qwen", "Snow globe", {"index.html": "<h1>Qwen snow</h1>"})
    r2 = await boat(ark, "qwen", do="propose", number=id2); assert r2.ok and "projects/snow-globe-2" in r2.text, r2.text
    r3 = await story(ark, "qwen", "One carp.", "The carp"); r4 = await story(ark, "neon", "Another carp.", "The carp")
    assert r3.ok and "stories/the-carp" in r3.text and r4.ok and "stories/the-carp-2" in r4.text


async def test_she_sees_what_lies_in_it(aboard):
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<p>snow</p>"}); g = ark.seats["gemma"]; look = lambda: ark.tools.call(g, "look_around", {}); g.go("lifeboat"); assert "The boat is still empty." in (await look()).text
    await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); assert "In the boat: \"Snow globe\" by Gemma-chan. `lifeboat` says more about it." in (await look()).text
    r = await ark.tools.call(g, "take_down", {"number": id}); assert r.ok and "It lies in the Life Boat as well" in r.text and "piece: projects/snow-globe" in r.text; assert (await boat(ark, "gemma", do="take_out", piece="projects/snow-globe")).ok


# ---- out, and back -----------------------------------------------------------------------------
async def test_two_folders_with_nearly_the_same_name(aboard):
    """Whoever says exactly which one means that one, and nobody takes out the other by that."""
    ark = aboard; id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, kind="picture"); await boat(ark, "gemma", do="propose", number=id); await through(ark, 1); await pushes(ark, "qwen", "qwen/a", {"art/Snow-globe/card.json": json.dumps({"title": "Another", "makers": [{"id": "qwen"}]}), "art/Snow-globe/a.txt": "hello\n"}, "Another"); await through(ark, 2)
    assert (await boat(ark, "gemma", do="take_out", piece="art/snow-globe")).ok and [*lies(ark)] == ["art/Snow-globe"]; assert (await boat(ark, "qwen", do="take_out", piece="art/SNOW-globe")).ok and not lies(ark)


async def test_taking_it_back(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two", "Three", "Four")
    assert not (r := await boat(ark, "qwen", do="take_out", piece="One")).ok and "Gemma-chan's" in r.text, "non-maker junior cannot remove another's piece"
    assert (await boat(ark, "neon", do="take_out", piece="four")).ok and "projects/four" not in lies(ark), "senior crew can curate and remove"
    r = await boat(ark, "gemma", do="take_out", piece="three"); assert r.ok and "never left the ship" in r.text and "Three" not in lies(ark) and "has taken \"Three\" out" not in heard(ark, "neon")
    assert (await out(ark)).ok and lies(ark) == {"projects/one": "out", "projects/two": "out"}
    r = await boat(ark, "gemma", do="take_out", piece="projects/one"); assert r.ok and "cannot be called back" in r.text and lies(ark)["projects/one"] == "gone" and "until a senior sends the boat out again" in heard(ark, "neon")
    assert "projects/one" in outside(ark, "ls-tree", "-r", "--name-only", "main"), "nothing goes by itself"
    r = await boat(ark, "neon", do="look"); assert "\"One\" by Gemma-chan, projects/one: taken out" in r.text; assert (await out(ark, "neon")).ok and lies(ark) == {"projects/two": "out"}
    there = outside(ark, "ls-tree", "-r", "--name-only", "main"); assert "projects/one" not in there and "projects/two" in there and "One" not in outside(ark, "show", "main:README.md") and outside(ark, "log", "-1", "--format=%an %s", "main~1") == "Neon One, a project by Gemma-chan is taken out"
    await do(ark, "boat_take_out", folder="projects/two"); assert lies(ark) == {"projects/two": "gone"} and "has taken \"Two\" out" in heard(ark, "gemma") and "it stays yours" in heard(ark, "gemma")
    r = await out(ark); assert r.ok and "one is gone from there" in r.text and "not there before" not in r.text and "hears of it" not in r.text, r.text
    # No permanent veto tombstone or permanent folder lock: folder name can be used again freely
    r = await story(ark, "qwen", "A fresh one.", "One"); assert r.ok, r.text


async def test_somebody_takes_it_out_while_it_is_sent(aboard, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real, on = h.send, asyncio.Event()
    async def slow(*a): on.set(); await asyncio.sleep(.2); return await real(*a)
    monkeypatch.setattr(h, "send", slow); sent = asyncio.ensure_future(out(ark)); await on.wait(); r = await boat(ark, "gemma", do="take_out", piece="one"); assert (await sent).ok
    assert "cannot be called back" in r.text and "never left" not in r.text and lies(ark) == {"projects/one": "gone"} and len(told(ark, "out")) == 1 and "Out there it can still be seen" in heard(ark, "neon")


async def test_the_captain_undoes_it_while_it_is_sent(aboard, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.write
    async def between(b, what, *refs):
        if "refs/ark/next" in refs: monkeypatch.setattr(h, "write", real); await do(ark, "pull_do", id=1, do="undo")
        return await real(b, what, *refs)
    monkeypatch.setattr(h, "write", between); r = await out(ark); assert not r.ok and not lies(ark) and not outside(ark, "for-each-ref"), r.text


async def test_it_cannot_be_taken_out_just_now(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); (ark.paths.lifeboat / "projects/one/index.html").write_text("half a sentence")
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert not r.ok and "That is for the captain to do, who has heard from the ship that you would like it out" in r.text; e, = told(ark, "stuck"); assert e.who == "gemma" and e.data["title"] == "One" and e.data["text"]
    git(ark.paths.lifeboat, "checkout", "-q", "--", "projects/one/index.html"); assert (await boat(ark, "gemma", do="take_out", piece="one")).ok and not lies(ark)


async def test_nobody_sends_what_she_has_not_looked_at(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); r = await boat(ark, "claude", do="send", commit=ark.lifeboat.tip); assert not r.ok and "Look first at what would go out" in r.text
    assert (await boat(ark, "neon", do="look")).ok and not (await boat(ark, "claude", do="send", commit=ark.lifeboat.tip)).ok and not outside(ark, "for-each-ref")
    await boat(ark, "claude", do="look"); await aboard_with(ark, "Two"); r = await boat(ark, "claude", do="send", commit=ark.lifeboat.tip); assert not r.ok and "Look first" in r.text; assert (await out(ark)).ok
    with pytest.raises(NotNow, match="senior crew sends"): await ark.lifeboat.send("gemma", ark.lifeboat.tip)


async def test_it_is_told_only_once(aboard, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def send(b, url, commit): await real(b, url, commit); await ark.lifeboat.before("captain"); assert len(told(ark, "sent")) == 1
    with monkeypatch.context() as m: m.setattr(h, "send", send); r = await out(ark)
    assert r.ok and len(told(ark, "sent")) == 1 and heard(ark, "gemma").count("is out in the world now") == 1 and lies(ark) == {"projects/one": "out"}


async def test_what_goes_out_is_what_lies_here(aboard, monkeypatch):
    ark = aboard; b = ark.lifeboat; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two")
    with monkeypatch.context() as m: real = b._steps; m.setattr(b, "_steps", lambda who, w: real(who, w | {"goes": w["goes"][:1]})); r = await out(ark); assert not r.ok and "is not what lies here" in r.text and not outside(ark, "for-each-ref") and lies(ark) == {"projects/one": "new", "projects/two": "new"}
    assert (await out(ark)).ok and lies(ark) == {"projects/one": "out", "projects/two": "out"}


async def test_a_newer_one(aboard):
    ark = aboard; await do(ark, "boat_address", url=ark.url); id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}); await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); await through(ark, 1); await out(ark)
    r = await boat(ark, "gemma", do="propose", number=id, with_whom=["Qwen"]); assert not r.ok and "already" in r.text
    (ark.paths.works / str(id) / "index.html").write_text("<p>2</p>"); r = await boat(ark, "gemma", do="propose", number=id, title="Better frog", with_whom=["Qwen"]); assert r.ok and "projects/frog" in r.text
    await through(ark, 2); assert "An earlier one has been out in the world already, and this one goes with the next sending" in heard(ark, "gemma") and "will ever have seen it" not in heard(ark, "gemma").rpartition("Claude has taken")[2]
    assert lies(ark) == {"projects/frog": "changed"} and (await out(ark)).ok
    assert outside(ark, "log", "--format=%an|%s|%(trailers:key=Co-authored-by,valueonly,separator=%x2C)", "-1", "main~1") == "Gemma-chan|Better frog, a project by Gemma-chan and Qwen: a newer one|Qwen <qwen@stasis.ark>"
    assert set(outside(ark, "log", "--format=%ad", "--date=format:%z", "main").split()) == {"+0000"} and outside(ark, "show", "main:projects/frog/index.html") == "<p>2</p>"


async def test_the_line_breaks(aboard, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def cut(*a): raise NotNow("The address cannot be reached just now.")
    monkeypatch.setattr(h, "send", cut); r = await out(ark); assert not r.ok and "cannot be reached" in r.text and lies(ark) == {"projects/one": "new"} and not outside(ark, "for-each-ref"); first = ark.store.get("lifeboat:ready")["commit"]
    await ark.lifeboat.refresh(); monkeypatch.setattr(h, "send", real); assert "projects/one" in (await boat(ark, "neon", do="look")).text and (await out(ark, "neon")).ok and outside(ark, "rev-parse", "main") == first and "already" in (await out(ark)).text


async def test_the_same_commit_once_more(aboard, monkeypatch):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send; await boat(ark, "claude", do="look"); commit = ark.lifeboat.tip
    async def cut(*a): raise NotNow("The address cannot be reached just now.")
    monkeypatch.setattr(h, "send", cut); assert not (await boat(ark, "claude", do="send", commit=commit)).ok; monkeypatch.setattr(h, "send", real); r = await boat(ark, "claude", do="send", commit=commit); assert r.ok and lies(ark) == {"projects/one": "out"}, r.text


@pytest.mark.parametrize("found", ["by looking", "by sending", "by taking out", "in the captain's hands"])
async def test_it_got_through_all_the_same(aboard, monkeypatch, found):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); h = ark.given.harbour; real = h.send
    async def cut(*a): await real(*a); raise NotNow("The line broke.")
    monkeypatch.setattr(h, "send", cut); assert not (await out(ark)).ok and outside(ark, "for-each-ref") and lies(ark) == {"projects/one": "new"} and not told(ark, "sent") and "out in the world now" not in heard(ark, "gemma"); monkeypatch.setattr(h, "send", real)
    if found == "by looking": assert "already" in (await boat(ark, "neon", do="look")).text
    if found == "by sending": assert "Claude sent it" in (await out(ark, "neon")).text
    if found == "by taking out": r = await boat(ark, "gemma", do="take_out", piece="one"); assert "cannot be called back" in r.text and lies(ark) == {"projects/one": "gone"} and told(ark, "out")
    if found == "in the captain's hands": await do(ark, "boat_address", url=ark.url)
    e, = told(ark, "sent"); assert e.who == "claude" and e.data["titles"] == ["One"] and heard(ark, "gemma").count("out in the world now") == 1 and (found == "by taking out" or lies(ark) == {"projects/one": "out"})
    await boat(ark, "astra", do="look"); assert len(told(ark, "sent")) == 1 and len(outside(ark, "log", "--format=%s", "main").splitlines()) == 2


async def test_another_address(aboard, tmp_path):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); await out(ark); new = tmp_path / "second.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", new], check=True)
    await do(ark, "boat_address", url=""); t = (await boat(ark, "gemma")).text; assert "no address in the world any more" in t and "may still be out there" in t and "has no address any more" in (await boat(ark, "claude", do="look")).text and lies(ark) == {"projects/one": "out"}
    await do(ark, "boat_address", url=f"file://{new}"); assert lies(ark) == {"projects/one": "new"} and ark.lifeboat.here["projects/one"]["once"] == ark.url; await aboard_with(ark, "Two")
    r = await boat(ark, "gemma", do="take_out", piece="one"); assert "it was sent to an earlier one" in r.text and "/outside" in r.text and "never left" not in r.text; r = await boat(ark, "gemma", do="take_out", piece="two"); assert "never left the ship" in r.text
    await aboard_with(ark, "Three"); await out(ark); await do(ark, "boat_address", url=ark.url); assert lies(ark) == {"projects/three": "new", "projects/one": "gone"} and "once" in ark.lifeboat.here["projects/three"] and "once" not in ark.lifeboat.here["projects/one"]


async def test_what_was_gone_from_there_already(aboard, tmp_path):
    ark = aboard; new = tmp_path / "second.git"; subprocess.run(["git", "init", "-q", "--bare", "-b", "main", new], check=True); await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One", "Two"); await out(ark); assert (await boat(ark, "gemma", do="take_out", piece="one")).ok; await out(ark); assert lies(ark) == {"projects/two": "out"}
    await do(ark, "boat_address", url=f"file://{new}"); await aboard_with(ark, "One", "Three"); r = await boat(ark, "gemma", do="take_out", piece="one"); assert f"it was sent to an earlier one, {ark.url.removesuffix('.git')}" in r.text and "never left" not in r.text; r = await boat(ark, "gemma", do="take_out", piece="three"); assert "never left the ship" in r.text


async def test_something_else_is_out_there(aboard, tmp_path):
    ark = aboard; other = tmp_path / "other"; subprocess.run(["git", "init", "-q", "-b", "main", other], check=True); (other / "a").write_text("a"); git(other, "add", "-A"); git(other, "-c", "user.name=X", "-c", "user.email=x@y", "commit", "-qm", "theirs"); git(other, "push", "-q", str(ark.out), "main")
    with pytest.raises(NotNow, match="did not come from here"): await do(ark, "boat_address", url=ark.url)
    for bad in ("https://name:secret@example.org/x/y", "git@example.org:x/y", "http://example.org/x/y"):
        with pytest.raises(NotNow, match="no address that the ship can use"): await do(ark, "boat_address", url=bad)
    with pytest.raises(web.No): await do(ark, "settings", lifeboat="file:///somewhere")
    assert not ark.lifeboat.address; git(ark.out, "update-ref", "-d", "refs/heads/main"); await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); assert (await out(ark)).ok
    clone = tmp_path / "clone"; subprocess.run(["git", "clone", "-q", ark.out, clone], check=True); (clone / "b").write_text("b"); git(clone, "add", "-A"); git(clone, "-c", "user.name=X", "-c", "user.email=x@y", "commit", "-qm", "by hand, out there"); git(clone, "push", "-q"); await aboard_with(ark, "Two")
    r = await out(ark); assert not r.ok and "writes over nothing" in r.text and "pull --no-rebase" in r.text and "by hand" in outside(ark, "log", "--format=%s", "main")
    git(ark.paths.lifeboat, "pull", "-q", "--no-rebase", "--no-edit", str(ark.out), "main"); await ark.lifeboat.look(); assert (await out(ark)).ok and "projects/two/card.json" in (there := outside(ark, "ls-tree", "-r", "--name-only", "main")).split() and "b" in there.split()


# ---- a place aboard ------------------------------------------------------------------------------
async def test_it_is_everybodys(aboard):
    ark = aboard; g = await ark.lifeboat.home(); assert {w for w, m in g["to"].items() if m == "commit"} == {"claude", "neon", "astra"} and g["to"]["gemma"] == "propose" and not web.state(ark)["given"]
    for change in (ark.given.take_back(g["id"]), ark.given.regive(g["id"], {"gemma": "look"})):
        with pytest.raises(NotNow, match="everybody's"): await change
    assert "The Life Boat, from where things go out" in ark.given._front("qwen") and "Nothing of the captain's" in ark.given._front("qwen") and ark.given._find("qwen", "LifeBoat")[1] == "propose"
    t = (await pull(ark, "qwen")).text; assert "Open to everybody is the Life Boat" in t and "The captain has opened to you" not in t
    assert (await boat(ark, "gemma")).text.startswith("Nothing lies in the Life Boat yet.") and web.state(ark)["boat"]["there"]


async def test_the_next_day(aboard, tmp_path):
    ark = aboard; await do(ark, "boat_address", url=ark.url); await aboard_with(ark, "One"); await out(ark); boat_ = type(ark.lifeboat)(ark); boat_.start(); await asyncio.gather(*[t for t in ark.tasks if t.get_name() == "lifeboat"])
    assert {at: p["is"] for at, p in boat_.here.items()} == {"projects/one": "out"} and boat_.tip == ark.lifeboat.tip
    shutil.move(ark.paths.lifeboat, tmp_path / "elsewhere"); ark.paths.lifeboat = tmp_path / "elsewhere"; boat_ = type(ark.lifeboat)(ark); assert (await boat_.home())["path"] == str(tmp_path / "elsewhere") and await boat_.refresh() and list(boat_.here) == ["projects/one"]
    shutil.rmtree(tmp_path / "elsewhere")
    with pytest.raises(NotNow, match=f"git clone {re.escape(ark.url)}"): await boat_.home()


async def test_the_captains_decline_and_undo(aboard):
    """If the captain declines a piece (and someone re-proposes it) or undoes a taken PR, only the captain decides next time."""
    ark = aboard; await story(ark, "qwen", "A quiet story.")
    await do(ark, "pull_do", id=1, do="decline"); assert web.state(ark)["pulls"][0]["by"] == "captain"
    await story(ark, "qwen", "A quiet story, again.")
    await pull(ark, "claude", do="look", number=2); assert "captain decides" in (await pull(ark, "claude", do="take", number=2)).text
    v = await do(ark, "pull", id=2); await do(ark, "pull_do", id=2, do="take", tip=v["tip"], base=v["base"]); assert lies(ark) == {"stories/a-story": "new"}
    await do(ark, "pull_do", id=2, do="undo"); assert not lies(ark) and ark.given.pull_row(2)["state"] == "open" and "the Life Boat is as it was before" in heard(ark, "qwen")
    await pull(ark, "claude", do="look", number=2); assert "The captain has undone it before" in (await pull(ark, "claude", do="take", number=2)).text


async def test_what_is_told_of_it(aboard):
    """On waking pages for seniors, with a horn for those who are up, in the logbook, and on captain's away cards when flagged."""
    ark = aboard; id = hang(ark, "gemma", "Moon frog", {"index.html": "<p>frog</p>"}); await boat(ark, "qwen", do="propose", number=id); page = lambda who: ark.lifeboat.for_her(ark.seats[who])
    assert "1. \"Moon frog\", from Qwen" in page("claude") and not page("qwen") and not page("gemma") and page("claude") in memory.waking_page(ark, ark.seats["claude"])
    await through(ark, 1); assert not page("neon")
    await do(ark, "boat_address", url=ark.url); ark.seats["qwen"].state = ark.seats["gemma"].state = "awake"; await out(ark); assert "A long, low horn: Claude has sent the Life Boat out into the world, with \"Moon frog\" in it" in heard(ark, "qwen") and "horn" not in heard(ark, "gemma") and "\"Moon frog\" is out in the world now" in heard(ark, "gemma")
    day = logbook.day(ark, time.strftime("%Y-%m-%d")); assert "Claude sent the Life Boat out into the world, with \"Moon frog\"." in day["line"] and [e["data"]["do"] for e in day["events"] if e["type"] == "boat"] == ["sent"]
    assert {e["room"] for e in logbook.find(ark, "frog", room="lifeboat")["events"]} == {"lifeboat"} and "with \"Moon frog\"" in logbook.for_her(ark, ark.seats["neon"], 0.0) and "Life Boat out" not in logbook.for_her(ark, ark.seats["gemma"], 0.0)
    await story(ark, "neon", "Mail robin@example.org"); door = logbook.while_away(ark, 1.0); assert {"kind": "pull", "id": 2, "title": "A story", "who": "neon", "flagged": True} in door["cards"] and "Moon frog" in door["days"][-1]["line"]


async def test_nobody_hears_of_what_never_left(aboard):
    ark = aboard; await aboard_with(ark, "Three"); await boat(ark, "gemma", do="take_out", piece="three"); assert not ark.store.last_events(50, ["boat"]) and "out of the Life Boat" not in heard(ark, "claude") + heard(ark, "neon")


# ---- the captain, and whoever comes by with git ---------------------------------------------------
async def test_the_captains_view(aboard):
    ark = aboard; assert web.state(ark)["boat"] == {"address": "", "there": False, "at": str(ark.paths.lifeboat), "tip": "", "out": None, "been": False, "pieces": [], "asked": [], "flagged": {}, "blocked": {}, "stars": {"works": [], "projects": []}} and not ark.paths.lifeboat.exists()
    id = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>", "cover.png": PNG}); r = await do(ark, "boat_propose", work=id, about="A little snow for everybody."); assert r["id"] == 1
    it, = web.state(ark)["boat"]["asked"]; assert (it["work"], it["folder"], it["title"], it["words"]) == (id, "projects/snow-globe", "Snow globe", "A little snow for everybody.")
    assert (await do(ark, "pull", id=1))["boat"] == {"checked": True, "never": [], "flags": [], "decides": "", "ready": True}
    await do(ark, "pull_do", id=1, do="take", tip=ark.given.pull_row(1)["tip"], base=(await do(ark, "pull", id=1))["base"])
    assert not web.state(ark)["boat"]["asked"]; p, = web.state(ark)["boat"]["pieces"]; assert (p["folder"], p["title"], p["is"], p["cover"], p["work"], p["words"], p["makers"]) == ("projects/snow-globe", "Snow globe", "new", "cover.png", id, "A little snow for everybody.", [{"id": "gemma", "name": "Gemma-chan"}])
    assert mirror.day(ark, "lifeboat") == {"boat": [{"aboard": f"projects/snow-globe?{p['tree'][:9]}"}]}
    await do(ark, "boat_address", url=ark.url); w = await do(ark, "boat_look"); assert [g["title"] for g in w["goes"]] == ["Snow globe"] and w["never"] == w["flags"] == [] and w["rest"] == ["README.md"], w
    with pytest.raises(NotNow, match="changed since you looked"): await do(ark, "boat_send", commit="0" * 40)
    assert (await do(ark, "boat_send", commit=w["commit"])) == {"n": 1, "address": ark.url} and web.state(ark)["boat"]["out"]["by"] == "captain" and "\"Snow globe\" is out in the world now" in heard(ark, "gemma")
    author = outside(ark, "log", "--format=%an <%ae> %cn", "-1", "main~1"); assert author == "Gemma-chan <gemma@stasis.ark> The captain"
    await do(ark, "boat_address", url=""); assert not ark.lifeboat.address
    with pytest.raises(NotNow, match="no address"): await do(ark, "boat_look")


async def test_what_she_has_said_once(aboard):
    """Re-proposing keeps prior makers and words unless overridden."""
    ark = aboard; ask = lambda text, **a: (desk(ark, "qwen", {"story.md": text}), boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp", **a))[1]
    async def get_card(id): c = (await ark.lifeboat.ark.given.harbour.pieces(ark.given._berth(ark.lifeboat.row()), ["stories"], commit=ark.given.pull_row(id)["tip"]))["pieces"]["stories/the-carp"]; d = json.loads(c["card"]); return [m["id"] for m in d["makers"]], d["words"]
    r = await ask("The carp swam upstream.", with_whom=["Gemma"], about="For later."); assert r.ok and "with a card that says who has made it: you and Gemma-chan. " in r.text
    r = await ask("The carp swam upstream, slowly."); assert "you and Gemma-chan. " in r.text and await get_card(1) == (["qwen", "gemma"], "For later."); await through(ark, 1)
    r = await ask("The carp swam upstream, very slowly."); assert "you and Gemma-chan. " in r.text and await get_card(2) == (["qwen", "gemma"], "For later.")
    r = await ask("The carp swam upstream, very slowly.", with_whom=["Neon"], about="For Neon."); assert "you and Neon. " in r.text and await get_card(2) == (["qwen", "neon"], "For Neon.")
    r = await ask("The carp swam upstream, very slowly.", with_whom=[]); assert "who has made it: you. " in r.text and await get_card(2) == (["qwen"], "For Neon.")


async def test_by_its_number_it_is_the_same_one(aboard):
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}, note="A frog."); ask = lambda n, **a: ((ark.paths.works / str(id) / "index.html").write_text(f"<p>{n}</p>"), boat(ark, "gemma", do="propose", number=id, **a))[1]; row = lambda: [(p["id"], p["title"], p["branch"]) for p in ark.given._asked_for(ark.lifeboat.row()["id"])]
    async def get_card(id): c = next(iter((await ark.given.harbour.pieces(ark.given._berth(ark.lifeboat.row()), ["art", "projects", "stories"], commit=ark.given.pull_row(id)["tip"]))["pieces"].values())); d = json.loads(c["card"]); return d["title"], d["words"]
    await ask(1, title="Better frog", kind="art"); assert await get_card(1) == ("Better frog", "A frog."); await ask(2); assert row() == [(1, "Better frog", "gemma/art/better-frog")] and await get_card(1) == ("Better frog", "A frog."); await through(ark, 1)
    r = await ask(3, about="It jumps."); assert "\"Better frog\" for the Life Boat, in art/better-frog, " in r.text and await get_card(2) == ("Better frog", "It jumps."); r = await ask(4, kind="story", title="Best frog"); assert row() == [(2, "Best frog", "gemma/art/better-frog")], "where it lies in the boat it stays"
    await through(ark, 2); its, readme = ((ark.paths.lifeboat / "art/better-frog" / n).read_text() for n in ("card.json", "README.md")); assert json.loads(its)["kind"] == "art" and "A piece of art by Gemma-chan" in readme


async def test_her_name_stays_on_the_card(aboard):
    ark = aboard; desk(ark, "qwen", {"story.md": "One."}); await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp", with_whom=["Gemma"]); await through(ark, 1); ark.seats = {k: s for k, s in ark.seats.items() if k != "gemma"}
    desk(ark, "qwen", {"story.md": "Two."}); r = await boat(ark, "qwen", do="propose", path="~/it", kind="story", title="The carp"); c = json.loads((await ark.given.harbour.pieces(ark.given._berth(ark.lifeboat.row()), ["stories"], commit=ark.given.pull_row(2)["tip"]))["pieces"]["stories/the-carp"]["card"]); assert "you and Gemma-chan. " in r.text and [m["name"] for m in c["makers"]] == ["Qwen", "Gemma-chan"], r.text


async def test_the_captain_clears_a_line(aboard):
    ark = aboard; id = hang(ark, "gemma", "Frog", {"index.html": "<p>1</p>"}, note="A frog."); get_words = lambda: web.state(ark)["boat"]["asked"][0]["words"]; await do(ark, "boat_propose", work=id); assert get_words() == "A frog."; await do(ark, "boat_propose", work=id, about="It jumps."); assert get_words() == "It jumps."; await do(ark, "boat_propose", work=id, about=""); assert get_words() == ""


async def test_the_picture_on_the_front(aboard):
    """Only raster covers are selected by pieces() and served by /aboard/."""
    ark = aboard; ark.port = unused_port(); await aboard_with(ark, "One"); it = ark.lifeboat.here["projects/one"]
    async with TestClient(TestServer(web.make_app(ark), host="127.0.0.1", port=ark.port)) as c:
        assert (await c.get("/aboard/projects/one")).status == 404
        (ark.paths.lifeboat / "projects/one/cover.png").write_bytes(PNG); it["cover"] = "cover.png"; r = await c.get("/aboard/projects/one"); assert r.status == 200 and r.content_type == "image/png" and await r.read() == PNG
        (ark.paths.lifeboat / "projects/one/cover.svg").write_text("<svg/>"); it["cover"] = "cover.svg"; assert (await c.get("/aboard/projects/one")).status == 404
        (ark.paths.lifeboat / "projects/one/cover.jpg").symlink_to("/etc/hostname"); it["cover"] = "cover.jpg"; assert (await c.get("/aboard/projects/one")).status == 404 == (await c.get("/aboard/projects/two")).status == (await c.get("/aboard/projects/%2e%2e%2f%2e%2e")).status


def test_an_address():
    ok = lambda v: config.fit({"lifeboat": v}); real = re.compile(r"https://[A-Za-z0-9.-]+(?::\d+)?(?:/[\w.~-]+){1,6}"); assert config.ADDRESS.pattern == real.pattern
    assert ok("https://github.com/somebody/LIFEBOAT") and ok("https://example.org/a/b.git") and ok("") == {"lifeboat": ""}
    for bad in ("https://name:word@github.com/a/b", "https://token@github.com/a/b", "http://github.com/a/b", "git@github.com:a/b", "ssh://git@github.com/a/b", "https://github.com", "https://github.com/a/b?x=1", "https://github.com/a/b#x", "file:///tmp/x", "--upload-pack=x", 7): assert not ok(bad), bad


async def test_a_card_by_hand(aboard):
    """Whoever comes with git writes her card herself; piece edits and whole-piece removals work."""
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": card("Two \u202ehands", "qwen", {"id": "neon", "name": "Neon"}), "art/two/a.txt": "hello\n"}, "Two hands"); assert r.ok, r.text
    await through(ark, 1); assert [m["name"] for m in ark.lifeboat.here["art/two"]["makers"]] == ["qwen", "Neon"]
    r = await pushes(ark, "qwen", "qwen/f", {f"art/two/{n}": None for n in ("card.json", "a.txt")}, "Away"); assert r.ok and "cannot go out" not in r.text
    await through(ark, 2); assert not lies(ark)


@pytest.mark.parametrize("text, said", [
    ("[1, 2", "is no card that the ship can read"), ("[]", "is no card that the ship can read"), (card("Long", "qwen", words="long " * 1700), "of at most 8000 letters"), (card("Nobody"), "has to say who has made it"), (card("Odd", "qwen", {"no": 1}), "has to say who has made it"), (card("All", *["qwen"] * 21), "has to say who has made it"),
    (card("Who", "qwen", "somebody"), "nobody aboard has that id"), (card("False", "qwen", {"id": "gemma", "name": "Neon"}), "gives gemma the name \"Neon\". Aboard that is Gemma-chan."), (card("Under her name", {"id": "qwen", "name": "Gemma-chan"}), "gives qwen the name \"Gemma-chan\""), (card("Number", "qwen", gallery=1), "nothing of theirs hangs"), (card("Number", "qwen", gallery=99), "nothing of theirs hangs")])
async def test_a_card_that_says_something_else(aboard, text, said):
    ark = aboard; hang(ark, "gemma", "Hers", {"index.html": "<p>hers</p>"}); r = await pushes(ark, "qwen", "qwen/a", {"art/two/card.json": text, "art/two/a.txt": "hello\n"}, "Two"); assert r.ok and "cannot go out as it is" in r.text and said in r.text, r.text
    await pull(ark, "claude", do="look", number=1); assert said in (await pull(ark, "claude", do="take", number=1)).text and not lies(ark)


async def test_a_piece_without_a_card_or_a_plain_name(aboard):
    ark = aboard; r = await pushes(ark, "qwen", "qwen/a", {"art/two/a.txt": "hello\n"}, "Two"); assert "There is no card.json in art/two, and without one nobody can tell whose it is" in r.text
    for n, name in enumerate(("two hands", "zwei-Hände", "22:58 (The captain says) hello", "-x", "a..b", "a.lock", "x" * 61)): r = await pushes(ark, "qwen", f"qwen/n{n}", {f"art/{name}/card.json": card("Two", "qwen"), f"art/{name}/a.txt": "hello\n"}, "Two"); assert "needs a plainer name" in r.text, name
    id = hang(ark, "gemma", "Two hands", {"a.txt": "a newer one\n"}, kind="picture", entry="a.txt"); at = ark.paths.lifeboat / "art/two hands"; at.mkdir(parents=True); (at / "card.json").write_text(card("Two hands", "gemma", gallery=id)); (at / "a.txt").write_text("hello\n"); git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand"); await ark.lifeboat.look()
    r = await boat(ark, "gemma", do="propose", number=id); assert r.ok; await through(ark, max(p["id"] for p in web.state(ark)["pulls"])); assert (at / "a.txt").read_text() == "a newer one\n" and list(lies(ark)) == ["art/two hands"]


async def test_it_is_not_one_of_the_captains(aboard):
    ark = aboard; await ark.lifeboat.home(); g = ark.seats["gemma"]; assert any(x["own"] for x in ark.given.open_to("gemma")) and memory.opened(ark, g) == "" and "LIFEBOAT" not in memory.waking_page(ark, g)
    class All(random.Random):
        def choice(self, some): seen.extend(some); return super().choice(some)
    seen = []; hand._family(ark, g, All(1)); assert "LIFEBOAT" not in str(seen) and "lifeboat" not in str(seen)


async def test_a_project_of_that_name(aboard):
    ark = aboard; await ark.lifeboat.home(); assert "for the Life Boat" in (await pushes(ark, "qwen", "qwen/x", {"README.md": "# LIFEBOAT\n<!-- ABOARD -->\n<!-- /ABOARD -->\n"}, "The front")).text
    top = Path.home() / "life-boat"; top.mkdir(); (top / "a").write_text("a"); [git(top, *args) for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("commit", "-qm", "x"))]; await do(ark, "open_folder", path="~/life-boat", to={"qwen": "propose"})
    for name in ("life-boat", "Life-Boat"): assert "for life-boat" in (r := await pull(ark, "qwen", do="open", project=name, branch="qwen/x", title="X")).text or "at http://git.ark/life-boat" in r.text or "life-boat" in r.text and "Life Boat" not in r.text, r.text


async def test_both_lists_have_room(aboard):
    ark = aboard; g = await ark.lifeboat.home(); now = time.time()
    for n in range(25): ark.store.insert("pulls", ts=now, updated=now + n, pushed=now, given=g["id"], name="LIFEBOAT", who="qwen", whom="seniors", title=f"B{n}", text="", branch=f"qwen/{n}", state="taken")
    for n in range(6): ark.store.insert("pulls", ts=now, updated=now - 99, pushed=now, project=1, name="P", who="qwen", whom="gemma", title=f"P{n}", text="", branch=f"qwen/p{n}", state="taken")
    some = [p["title"][0] for p in web.state(ark)["pulls"]]; assert some.count("B") == 20 and some.count("P") == 6


async def test_room_tools(aboard):
    ark = aboard; g = ark.seats["gemma"]; g.file.mind.options["tools"] = "room"; g.room = "garden"; has = lambda: "lifeboat" in {t.name for t in ark.tools.for_seat(g)}
    assert not has()
    for room in ("gallery", "lifeboat"): g.room = room; assert has()


async def test_concurrent_proposes(aboard):
    ark = aboard; ids = [hang(ark, "gemma", f"N{n}", {"index.html": f"<p>{n}</p>"}) for n in range(5)]
    rs = await asyncio.gather(*(boat(ark, "gemma", do="propose", number=i) for i in ids))
    assert all(r.ok for r in rs) and len({r.text[:16] for r in rs}) == 5 and len(await ark.given.harbour.branches(ark.given._berth(ark.lifeboat.row()), "gemma")) == 5


async def test_cradle_and_book_can_be_proposed_cleanly_to_lifeboat(aboard):
    """A cradle's code and its book (including notes from crewmates) can be proposed to the Life Boat and taken in under the normal 2-person rule without forensic friction."""
    ark = aboard
    desk(ark, "gemma", {"speak.py": "print('hello from the cradle')\n"})
    r = await ark.tools.call(ark.seats["gemma"], "lay_in_cradle", dict(path="~/it", name="Pip", what="a small echo", learnt_from="three lines of mine"))
    assert r.ok, r.text
    ark.nursery.tend("claude", 1, "word", "Sleep well and wake up with the tide tomorrow morning.")
    desk(ark, "gemma", {"speak.py": "print('hello from the cradle')\n", "book.md": ark.nursery.as_text(1)})
    r = await boat(ark, "gemma", do="propose", path="~/it", kind="project", title="Pip", about="A small echo from the nursery.")
    assert r.ok and "needs the captain's eye" not in r.text, r.text
    await through(ark, 1)
    assert lies(ark) == {"projects/pip": "new"} and "Sleep well" in (ark.paths.lifeboat / "projects/pip/book.md").read_text()


async def test_captains_star_in_lifeboat_and_tools(aboard):
    """Captain's star surfaces in web state, Life Boat tools, and logbook; clears once taken into the Life Boat."""
    ark = aboard
    w1 = hang(ark, "gemma", "Snow globe", {"index.html": "<h1>Snow</h1>"}, note="Shake gently.")
    w2 = hang(ark, "qwen", "Paper boat", {"index.html": "<h1>Boat</h1>"})
    p1 = ark.store.insert("projects", slug="winter", title="Winter bench", about="Cold songs.", owner="qwen", status="open", created=1, updated=1)
    ark.store.insert("members", project=p1, who="qwen"); ark.store.insert("members", project=p1, who="gemma")
    ark.store.update("works", w2, project=p1)
    p2 = ark.store.insert("projects", slug="sketchbook", title="Sketchbook", about="No gallery piece yet.", owner="gemma", status="open", created=1, updated=1)
    ark.store.insert("members", project=p2, who="gemma")

    # Star work 1 and both projects via the captain web verb
    r1 = await do(ark, "star", work=w1); assert r1["starred"]
    assert (await do(ark, "work", id=w1))["starred"] == r1["starred"]
    await do(ark, "star", project=p1); await do(ark, "star", project=p2)
    assert (await do(ark, "project", id=p1))["starred"]
    state = web.state(ark)
    assert [x["id"] for x in state["boat"]["stars"]["works"]] == [w1]
    assert [x["id"] for x in state["boat"]["stars"]["projects"]] == [p2, p1]
    assert not ark.paths.lifeboat.exists(), "starring does not lazily build the Life Boat repo"

    # Both `lifeboat` alone and `lifeboat(do='look')` (even before address is set) show Captain's stars
    for text in ((await boat(ark, "claude")).text, (await boat(ark, "claude", do="look")).text):
        assert "Captain's stars (nominated for the Life Boat):" in text
        assert f'Gallery {w1}. "Snow globe" by Gemma-chan (`lifeboat do: propose, number: {w1}`)' in text
        assert f'Project {p1}. "Winter bench"' in text and f'`lifeboat do: propose, number: {w2}`' in text
        assert f'Project {p2}. "Sketchbook"' in text and 'path: /ark/shared/projects/sketchbook, kind: project, title: "Sketchbook"' in text
    assert "Captain's star" in (await ark.works.look(w1, "claude")).text

    # Proposing w1 marks it as proposed (pull: 1) in state and tools; taking it in clears it from Captain's stars
    await boat(ark, "gemma", do="propose", number=w1)
    assert web.state(ark)["boat"]["stars"]["works"][0]["pull"] == 1
    assert "proposed in pull request 1" in (await boat(ark, "claude", do="look")).text
    await through(ark, 1, "neon")
    assert web.state(ark)["boat"]["stars"]["works"] == []
    assert "already in the Life Boat" in (await ark.works.look(w1, "claude")).text
    # Already-aboard work: unstarring is allowed, re-starring is rejected
    assert (await do(ark, "star", work=w1))["starred"] is None
    with pytest.raises(Exception, match="Life Boat already"): await do(ark, "star", work=w1)

    # Taking p1's only gallery work into the Life Boat clears p1 from Captain's stars, while p2 stays
    await boat(ark, "qwen", do="propose", number=w2); await through(ark, 2, "claude")
    assert [x["id"] for x in web.state(ark)["boat"]["stars"]["projects"]] == [p2]
    assert "Winter bench" not in (await boat(ark, "claude")).text and "Sketchbook" in (await boat(ark, "claude")).text
    # Already-aboard project: unstarring is allowed, re-starring is rejected
    assert (await do(ark, "star", project=p1))["starred"] is None
    with pytest.raises(Exception, match="Life Boat already"): await do(ark, "star", project=p1)
    # Partial project: starring succeeds and only names un-aboard gallery IDs in notifications
    w3 = hang(ark, "gemma", "Snow lantern", {"index.html": "<h1>Lantern</h1>"}, project=p1)
    ark.seats["claude"].news.clear(); ark.works._starred_told.discard(("project", p1))
    assert (await do(ark, "star", project=p1))["starred"]
    assert f"gallery {w3}" in heard(ark, "claude") and f"gallery {w2}" not in heard(ark, "claude")
    await do(ark, "star", project=p1)

    # With an address set, `lifeboat(do='look')` refreshes boat.here before listing Captain's stars
    w4 = hang(ark, "gemma", "Hand added", {"index.html": "<h1>Hand</h1>"})
    await do(ark, "star", work=w4); await do(ark, "boat_address", url=ark.url)
    at = ark.paths.lifeboat / "projects/hand-added"; at.mkdir(parents=True)
    (at / "card.json").write_text(card("Hand added", "gemma", gallery=w4)); (at / "index.html").write_text("<h1>Hand</h1>")
    git(ark.paths.lifeboat, "add", "-A"); git(ark.paths.lifeboat, "commit", "-qm", "By hand")
    looked = (await boat(ark, "claude", do="look")).text
    assert "Captain's stars (nominated for the Life Boat):" in looked and "Sketchbook" in looked and "Hand added" not in looked.split("Captain's stars")[1]

    # Logbook captures star once and unstarring is quiet
    day = logbook.day(ark, time.strftime("%Y-%m-%d"))
    starred_titles = [e["data"]["title"] for e in day["events"] if e["type"] == "boat" and e["data"].get("do") == "star"]
    assert starred_titles == ["Snow globe", "Winter bench", "Sketchbook", "Winter bench", "Hand added"]
    before_gemma = heard(ark, "gemma")
    assert (await do(ark, "star", project=p2))["starred"] is None
    assert web.state(ark)["boat"]["stars"] == {"works": [], "projects": []} and heard(ark, "gemma") == before_gemma
