"""git.ark: projects of the captain's own, open to the girls.

    <data>/harbour/<slug>.git     the ship's copy: one branch of the captain's with its history, and beside it the branches the girls have pushed
    <data>/harbour/<slug>.*.half  a note, only while something changes in the captain's repository, in case the ship goes off in that moment
    <data>/lifeboat               the one repository of the ship's own (lifeboat.py). What was taken in there can go out, to one address and no other

The captain's folder is out of a girl's reach, even for looking. She clones the ship's copy and pushes to it, and git carries commits
between the two. So git works in two ways here. In the captain's repository it works as the captain, with their name and their settings,
and with everything switched off that a project could make run: hooks, filters, signing, questions. In the ship's copy lie things that a
girl has sent, so there it only ever works in a box: no network, no other files, and an end to everything.

The lower half of this file goes into that box, where there is nothing but the standard library.
"""

from __future__ import annotations

import asyncio
import contextlib
import errno
import fcntl
import functools
import inspect
import json
import logging
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import zlib
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field
from glob import escape, glob
from pathlib import Path
from typing import TYPE_CHECKING

from . import boxd, known as _known
from .known import JOINED, LONG, OWN, everybodys, git_name, legible, notes, prints, reads, sevens, shared, there, unpacked, views, written
from .safe import read_beneath
from .words import listed

if TYPE_CHECKING: from aiohttp import web

log = logging.getLogger("ark.harbour")
PIPE, QUIET = subprocess.PIPE, subprocess.DEVNULL

RIGHTS = ("look", "propose", "commit")
MOST = 200 << 20                        # bytes in one push
ROOM = 1 << 30                          # and in everything the girls have pushed to one project
QUESTION = 16 << 20                     # the longest question of somebody who fetches
AT_ONCE, HERS, THINK = 6, 3, 3          # calls that are answered at the same time, how many of them may be one girl's, and how many pull requests are looked at
PATIENCE, IDLE = 600, 60                # seconds for one call, and for a line on which nothing comes
MEMORY = 1536 << 20                     # what git may fill in its box
SLUG = re.compile(r"[a-z0-9][a-z0-9._-]{0,40}")
WHO = re.compile(r"[a-z][a-z0-9-]{0,30}")

# What git keeps of the captain's world, and what is off in their repository whatever their settings say.
THEIRS = ("HOME", "PATH", "USER", "LOGNAME", "EMAIL", "TZ", "XDG_CONFIG_HOME", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_CONFIG_NOSYSTEM", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")
ALONE = {"LC_ALL": "C.UTF-8", "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "false", "SSH_ASKPASS": "false", "GIT_EDITOR": "false", "GIT_PAGER": "cat"}
STILL = {"core.hooksPath": "/dev/null", "core.fsmonitor": "false", "log.showSignature": "false", "submodule.recurse": "false", "checkout.workers": "1", "gc.auto": "0", "maintenance.auto": "false", "advice.graftFileDeprecated": "false",
         **{f"hook.{event}.enabled": "false" for event in ("post-index-change", "reference-transaction", "post-checkout")}}
# In the box nobody has settings, so these are all there are.
ABOARD = {"core.hooksPath": "/hooks", "safe.directory": "*", "receive.fsckObjects": "true", "receive.maxInputSize": str(MOST + (8 << 20)), "receive.autogc": "false", "receive.denyDeletes": "false", "receive.denyNonFastForwards": "false",
          "receive.unpackLimit": "1", "gc.cruftPacks": "true",                  # what comes as a parcel stays one: unpacked, four megabytes can be fourteen gigabytes on the captain's disk, long before a hook is asked
          "gpg.program": "false", "gpg.ssh.program": "false", "gpg.x509.program": "false",
          "uploadpack.allowFilter": "true", "uploadpack.allowAnySHA1InWant": "true", "transfer.advertiseSID": "false", "gc.auto": "0", "gc.autoDetach": "false", "gc.packRefs": "false", "maintenance.auto": "false", "repack.updateServerInfo": "false", "advice.graftFileDeprecated": "false",
          "pack.threads": "3", "pack.windowMemory": "100m", "core.quotePath": "false"}

SYSTEM = {"bin", "boot", "dev", "etc", "lib", "lib32", "lib64", "lost+found", "proc", "root", "run", "sbin", "snap", "sys", "usr", "var"}
OUTSIDE = (("run", "media"), ("var", "home"), ("var", "mnt"))              # where disks and homes are on some systems
KEYRINGS = {".ssh", ".gnupg", ".aws", ".kube", ".password-store"}
SECRET = re.compile(r"\.env(?:\.(?!(?:example|sample|template|dist|defaults?|schema)$).+)?|(?!(?:example|sample|template)\.).+\.env|.+\.(?:pem|key|p12|pfx|p8|jks|keystore|kdbx?|ppk|ovpn|agekey)|id_(?:rsa|dsa|ecdsa|ed25519)(?:_sk)?|"
                    r"\.?(?:credentials?|secrets?|passwords?|passwd)(?:\.(?:json|ya?ml|toml|ini|cfg|xml|csv|txt|env|py|xlsx?))?|(?:client_secret|service[-_]?account).*\.json|\.?tokens?\.(?:json|txt)|[._]netrc|\.git-credentials|\.pgpass|\.npmrc|\.pypirc|"
                    r"\.htpasswd|\.dockercfg|kubeconfig|master\.key|wallet\.dat|secring\.gpg|cookies\.(?:txt|sqlite)|terraform\.tfstate|\.vault[-_]pass(?:word)?|"
                    r"(?:.+[-_. ])?(?:api|access|private|secret|auth)[-_. ]?(?:key|token)s?(?:\.(?:json|ya?ml|toml|ini|cfg|conf|txt|csv))?|.+[-_]token(?:\.(?:json|txt))?|keys?\.txt|auth\.json|logins?\.(?:json|txt|csv)", re.I)
TOKEN = (r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY|(AKIA|ASIA)[0-9A-Z]{16}|gh[pousr]_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40}|glpat-[0-9A-Za-z_-]{20}|sk-(ant|proj|or|svcacct)-[0-9A-Za-z_-]{24}|sk-[0-9A-Za-z]{40}|xox[abeprs]-[0-9A-Za-z-]{20}|"
         r"AIza[0-9A-Za-z_-]{35}|hf_[0-9A-Za-z]{34}|npm_[0-9A-Za-z]{36}|pypi-AgE[0-9A-Za-z_-]{50}|[rs]k_live_[0-9A-Za-z]{24}|SG\.[0-9A-Za-z_-]{22}\.|[0-9]{8,10}:AA[0-9A-Za-z_-]{33}")

AWAY = "The project's folder cannot be reached just now."
FULL = "There is not enough room left on the disk for it."
LONG = "There is a name in it that is too long for the disk, so it stays outside."
SHUT = "Something in the project's folder, or in its .git folder, cannot be written to, so nothing was changed. Perhaps it belongs to somebody else since a git was started there with sudo."
MOVED = "Something has changed in the project in this very moment. Nothing was touched; try once more."
BUSY = "Another git is at work in the project's folder just now. If there is none, an old one has left its lock behind: the file {} in the .git folder."
KEPT = b"git.ark, for a moment\n"          # what stands in the .keep of a parcel that has just come in
TORN = "It broke off half way, and the ship could not put everything back yet. Nothing that was there before is lost: `git status` in the project shows what has come in of it, and the ship tries once more when it starts again."
LOOKING = "You may look at this project (git clone, git fetch) but not push to it. If you would like to propose something, ask the captain."
NO = {                                  # what the box answers when it cannot do something, in words
    "gone": "That is not here any more. Perhaps the branch was deleted, or something newer was pushed over it.",
    "much": "That is too much to look at in one go. Smaller steps help: fewer files, or one thing at a time.",
    "apart": "It has no beginning in common with the branch it should go into, so git cannot tell what is new in it. It helps to start from a fresh clone and to put the changes on top of that.",
    "already": "Everything in it is in that branch already.",
    "modules": "git cannot make sense of the .gitmodules in it, and with that file in the project's folder git would not work there any more. When it is right, this works.",
    "nameless": "This takes a merge commit, and git does not know the captain's name yet. `git config --global user.name` and `git config --global user.email` tell it.",
}
BY_HAND = "It can come in as a branch, and then `git merge` does the rest."
# The way out. git takes along what the captain's own git knows about letting itself in, and nothing else of theirs.
WAYS = "https"                          # and only by this road
ABROAD = ("HOME", "PATH", "USER", "LOGNAME", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "GH_CONFIG_DIR", "GH_TOKEN", "GITHUB_TOKEN", "SSL_CERT_FILE", "SSL_CERT_DIR", *(n for name in ("http_proxy", "https_proxy", "no_proxy", "all_proxy") for n in (name, name.upper())))
STRICT = {"core.hooksPath": "/dev/null", "core.fsmonitor": "false", "http.followRedirects": "false", "credential.interactive": "false", "transfer.credentialsInUrl": "die", "push.gpgSign": "false", "push.followTags": "false", "push.recurseSubmodules": "no", "push.autoSetupRemote": "false"}
FAR = (                                 # what it says when it does not get there, and what that means
    (r"terminal prompts disabled|unable to get password|Authentication failed|could not read (?:Username|Password)|Invalid username|Permission to .* denied|error: 40[13]", "The address does not let the ship in. The ship has no key of its own and uses what the captain's git knows for that address; `gh auth login`, or any other credential helper of git's, opens the way."),
    (r"[Rr]epository (?:'[^']*' )?not found|error: 404|does not appear to be a git repository|does not exist", "There is no repository at that address, or it does not show itself to the captain's git."),
    (r"redirect|error: 30[1-8]", "That address leads on to another one. Perhaps the repository has a new name; the ship goes only where the captain has said."),
    (r"\[(?:remote )?rejected\]|pre-receive hook|protected branch|GH\d{3}", "The other side has refused it. Perhaps something new has come in there in this very moment, or a rule of that repository forbids it. Its own words are in the ship's log."),
)
GOING_ON = (("MERGE_HEAD", "a merge"), ("rebase-merge", "a rebase"), ("rebase-apply", "a rebase"), ("CHERRY_PICK_HEAD", "a cherry-pick"), ("REVERT_HEAD", "a revert"), ("sequencer", "a cherry-pick"), ("BISECT_LOG", "a bisect"))


class NotNow(Exception):
    """Why it cannot be done just now, and what would help. The captain reads it, or a girl, so it never names a folder of the captain's."""


class _Refused(NotNow):
    """git said no, for a reason that nobody has thought of here. Its own words may name folders, so they only go into the log."""
    def __init__(self, what: str, words: bytes):
        super().__init__("git did not manage that, and nothing was changed. Its own words are in the ship's log.")
        self.words = words.decode("utf-8", "replace").strip(); log.info("git %s: %s", what, self.words[-1500:])


class Moved(NotNow):
    """Something else has come in there in the meantime, and what is to go in was not made for that. With a fresh look it may work."""


class _Much(NotNow):
    """It says more than anybody wants to hear, or takes longer than anybody wants to wait."""
    def __init__(self): super().__init__("That took too long, so the ship has let go of it. Try again in a while.")


@dataclass(slots=True)
class Survey:
    """What lies in a folder that the captain thinks of sharing. It is only looked at."""
    path: str
    git: bool
    top: str = ""                       # the project's own folder, if `path` lies deeper in it
    name: str = ""
    branch: str = ""                    # what is checked out, "" when HEAD is detached
    branches: list[str] = field(default_factory=list)
    commits: int = 0
    files: int = 0
    bytes: int = 0
    changed: int = 0                    # files with changes that are not committed, new ones too
    authors: int = 0
    suspects: list[str] = field(default_factory=list)       # files that look like a secret. Their names, never what is in them
    past: list[str] = field(default_factory=list)           # the same for files that only the history remembers
    why_not: str = ""


@dataclass(slots=True)
class Berth:
    """One shared project, as the rest of the ship remembers it."""
    slug: str
    top: Path
    branch: str
    own: bool = False                   # the ship's own, and not one of the captain's


@dataclass(slots=True)
class Compare:
    """What a branch would bring. Whatever stands in it was written by somebody else: it is text, never markup."""
    base: str                           # the captain's branch as it is now
    tip: str
    commits: list[dict]                 # {id, who, when, title, text}, the oldest first
    more: int                           # and how many younger ones are not in the list
    files: list[dict]                   # {path, was, plus, minus, kind, gone, hollow, size, mode_changed}, the size only of what is not text. `hollow`: the name stays, and nothing of what was in it
    plus: int
    minus: int
    diff: str
    fits: bool
    collides: list[str]
    behind: int
    in_already: bool
    stirs: list[dict]                   # {path, why}
    whole: int = 0                      # how many files there are, because the list ends at 400
    goes: int = 0                       # and how many of all of them it takes away, or empties
    rest: list[str] = field(default_factory=list)           # the ids of the commits that are not in the list
    passing: list[dict] = field(default_factory=list)       # {path, size}: what is large and came and went between its commits. It is in no list of files, and stays in the history


@dataclass(slots=True)
class Taken:
    """What was done in the captain's repository, so that it can be undone. `at` is a folder of theirs, and not for a girl to read."""
    how: str                            # forward | merge | branch
    commit: str
    was: str
    into: str
    at: str
    same: dict[str, str] = field(default_factory=dict)      # the files that lay there already as they came in, and how they stood in the index before: mode and blob. Whoever undoes it leaves them where they are


# ---- git, and what it says ----------------------------------------------------------------

def _settings(words: dict[str, str] | list[tuple[str, str]]) -> dict[str, str]:
    """Settings that stand above every config file. In pairs, if one of them has to stand there more than once."""
    words = list(words.items() if isinstance(words, dict) else words)
    return {"GIT_CONFIG_COUNT": str(len(words)), **{f"GIT_CONFIG_KEY_{i}": k for i, (k, _) in enumerate(words)}, **{f"GIT_CONFIG_VALUE_{i}": v for i, (_, v) in enumerate(words)}}


def _as_captain(at: str, off: dict[str, str] = {}) -> dict[str, str]:
    """git as the captain has it, with nobody to ask and nothing to start. And it does not look above the folder: a project that has lost its .git must not turn into the one around it."""
    return {k: os.environ[k] for k in THEIRS if k in os.environ} | ALONE | {"GIT_CEILING_DIRECTORIES": os.path.dirname(at)} | _settings(STILL | off)


def _drivers(keys: Iterable[str]) -> dict[str, str]:
    """Every filter and every hook that stands in the captain's config, switched off."""
    off = {}
    for key in keys:
        kind, _, rest = key.partition("."); name, dot, _ = rest.rpartition(".")
        if dot and kind == "filter": off |= {f"filter.{name}.clean": "", f"filter.{name}.smudge": "", f"filter.{name}.process": "", f"filter.{name}.required": "false"}
        if dot and kind == "hook": off[f"hook.{name}.enabled"] = "false"
    return off


def _kill(p: asyncio.subprocess.Process) -> None:
    """The program and everything it has started. A box in its first moments has two halves, and if only the outer one goes, the inner one waits for it for ever and keeps the line open."""
    with contextlib.suppress(ProcessLookupError): p.returncode is None and os.killpg(p.pid, signal.SIGKILL)


async def _end(p: asyncio.subprocess.Process) -> None:
    """Nobody waits long for this either: a program that sleeps on a broken disk cannot even be ended."""
    if p.returncode is not None: return
    _kill(p)
    with contextlib.suppress(TimeoutError): await asyncio.wait_for(p.wait(), 1)


async def _hear(p: asyncio.subprocess.Process, say: bytes = b"", most: int = 32 << 20, seconds: float = 60, partly: bool = False) -> tuple[int, bytes, bytes]:
    """All that a program says, to its end. `partly`: what has come until the time is up is better than nothing."""
    out, err = bytearray(), bytearray()
    async def read(line, into):
        while piece := await line.read(1 << 16):
            into += piece
            if len(into) > most: raise _Much
    async def tell():
        with contextlib.suppress(OSError): p.stdin.write(say); await p.stdin.drain(); p.stdin.close()
    jobs = [asyncio.ensure_future(j) for j in (*([read(p.stdout, out)] if p.stdout else []), read(p.stderr, err), *([tell()] if p.stdin else []))]
    try:
        async with asyncio.timeout(seconds): await asyncio.gather(*jobs); await p.wait()
    except (_Much, TimeoutError):
        if not partly: raise _Much from None
    finally:
        for j in jobs: j.cancel()
        await _end(p)
    return p.returncode or 0, bytes(out), bytes(err)


async def _git(at: str | Path, *args: str, off: dict[str, str] = {}, env: dict[str, str] = {}, **how) -> tuple[int, bytes, bytes]:
    """git in a folder of the captain's, only to look."""
    return await _hear(await asyncio.create_subprocess_exec("git", "-C", str(at), *args, stdin=PIPE, stdout=PIPE, stderr=PIPE, env=_as_captain(str(at), off) | env, start_new_session=True), **how)


def _plain(name: str) -> str:
    """A name out of somebody's repository, so that it can stand in a sentence."""
    return "".join(c if c.isprintable() else "\ufffd" for c in name.encode("utf-8", "surrogateescape").decode("utf-8", "replace"))


def _some(names: Iterable[str], most: int = 6) -> str:
    names = list(dict.fromkeys(map(_plain, names)))
    return listed(names[:most] + ([f"{len(names) - most} more"] if len(names) > most else []))


# ---- before something is shared -----------------------------------------------------------

def slug(name: str) -> str:
    """JungleKit becomes jungle-kit: a name that can stand in an address."""
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "-", name.replace("ß", "ss"))
    name = re.sub(r"[^a-z0-9._-]+|\.\.+|--+", "-", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower())
    name = name.strip("._-").removesuffix(".git"); whole = name[:41].rpartition("-")[0]          # a long one ends with a whole word, if that leaves enough of it
    return (name if len(name) <= 40 else whole if len(whole) > 20 else name[:40]).strip("._-") or "project"


def _shut(at: Path, closed: Iterable[Path]) -> str:
    """Why this folder stays shut, whatever lies in it."""
    home = Path.home().resolve()
    if at == home: return "That is your whole home. Choose one project in it."
    if home.is_relative_to(at): return "Your whole home lies in there. Choose one project."
    if any(at.is_relative_to(c) or c.is_relative_to(at) for c in closed): return "The ship keeps its own things in there, so that stays closed."
    if KEYRINGS & set(at.parts) or at.is_relative_to(home) and at.relative_to(home).parts[0].startswith("."): return "Hidden folders like that one hold keys and settings, so they stay closed."
    if at.parts[1] in SYSTEM and not at.is_relative_to(home) and at.parts[1:3] not in OUTSIDE or at == Path("/tmp"): return "That folder belongs to the system."
    return ""


def _walk(at: Path, s: Survey) -> None:
    """A folder without git: only names and sizes, and not for longer than a moment."""
    until = time.monotonic() + 2
    for where, _, names in os.walk(at):
        for n in names:
            with contextlib.suppress(OSError): s.bytes += st.st_size if stat.S_ISREG((st := os.lstat(f"{where}/{n}")).st_mode) else 0
            if SECRET.fullmatch(n) and len(s.suspects) < 20: s.suspects.append(_plain(os.path.relpath(f"{where}/{n}", at)))
        s.files += len(names)
        if time.monotonic() > until: return


async def survey(path: str, *, branch: str = "", closed: Iterable[Path] = ()) -> Survey:
    """Look at what lies there, and change nothing. `closed`: the ship's own folders. The numbers belong to the asked `branch`, or else to what is checked out."""
    try: at, closed = await asyncio.to_thread(lambda: (Path(Path.home(), os.path.expanduser(path.strip())).resolve(), [Path(c).resolve() for c in closed]))
    except (OSError, ValueError, RuntimeError): return Survey(path, False, why_not="There is no such folder.")
    s = Survey(str(at), False, name=slug(at.name)); there, folder = await asyncio.to_thread(lambda: (at.exists(), at.is_dir()))
    s.why_not = _shut(at, closed) or ("" if folder else "That is a file, not a folder." if there else "There is no such folder.")
    if s.why_not: return s
    below_home = {"GIT_CEILING_DIRECTORIES": str(Path.home().resolve())}                    # a home that is a repository itself is not the project of everything in it
    try:
        code, out, err = await _git(at, "rev-parse", "--is-bare-repository", "--is-inside-git-dir", "--is-shallow-repository", env=below_home, seconds=15)
        if code:
            if b"dubious ownership" in err: s.git, s.why_not = True, "That folder belongs to somebody else on this computer, so git does not touch it. `git config --global --add safe.directory`, with the folder behind it, says that you trust it."
            elif await asyncio.to_thread(os.path.lexists, at / ".git"): s.git, s.why_not = True, "There is a .git in it, but git cannot read it."
            else: await asyncio.to_thread(_walk, at, s)
            return s
        s.git = True; bare, inside, shallow = (x == b"true" for x in out.split())
        if bare or inside: s.why_not = "That is git's own drawer, without the files. Share the folder in which you work on it."; return s
        s.top = os.fsdecode((await _git(at, "rev-parse", "--show-toplevel", env=below_home, seconds=15))[1][:-1])
        if not s.top: s.why_not = "There is a .git in it, but git cannot read it."; return s
        s.name = slug(Path(s.top).name)
        names = (await _git(s.top, "config", "-z", "--name-only", "--get-regexp", r"^(filter|hook)\.|^extensions\.partialclone$|^remote\..*\.promisor$", seconds=15))[1]
    except _Much: s.why_not = AWAY; return s
    except OSError: s.why_not = "Sharing a project needs git, and it is not on this computer."; return s
    if not await asyncio.to_thread(os.path.lexists, f"{s.top}/.git"): s.why_not = "Its files are in one folder and its .git in another, and the ship cannot work with that."; return s
    if s.top != s.path and (no := _shut(Path(s.top), closed)): s.why_not = no; return s
    if shallow: s.why_not = "Only the latest part of its history is here (a shallow clone). `git fetch --unshallow` brings the rest."; return s
    if re.search(rb"(?:^|\0)(?:extensions|remote)\.", names): s.why_not = "Some of its files are still only on the server it came from (a partial clone). A whole clone of it can be shared."; return s

    off = _drivers(os.fsdecode(names).split("\0"))
    async def ask(*args: str, **how) -> bytes:
        try: return (await _git(s.top, *args, off=off, **{"seconds": 20, "most": 64 << 20, **how}))[1]
        except _Much: return b""
    head, listing = await asyncio.gather(ask("symbolic-ref", "-q", "HEAD"), ask("for-each-ref", "--sort=-committerdate", "--format=%(refname)", "refs/heads/"))
    text = lambda b: b.decode("utf-8", "surrogateescape"); every = [text(b).removeprefix("refs/heads/") for b in listing.split(b"\n") if b]
    s.branches = [b for b in every if _plain(b) == b][:60]; s.branch = now if (now := text(head).strip().removeprefix("refs/heads/")) in s.branches or now in every else ""
    if branch and branch not in every: s.why_not = f"There is no branch called {_plain(branch)} in it."; return s
    of = f"refs/heads/{branch or s.branch}" if branch or s.branch else "HEAD"
    if not every and not await ask("rev-parse", "-q", "--verify", "HEAD^{commit}"): s.why_not = "There is no commit in it yet. After the first one it can be shared."; return s
    count, tree, wrote, dirty, keys, gone = await asyncio.gather(
        ask("rev-list", "--count", of), ask("ls-tree", "-r", "-l", "-z", of), ask("log", "--format=%an", of, partly=True), ask("status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all", "--ignore-submodules=dirty"),
        ask("grep", "-l", "-z", "-I", "-E", "--no-color", "-e", TOKEN, of, partly=True), ask("log", "-z", "--format=", "--name-only", "--no-renames", "--diff-filter=D", of, partly=True))
    def tell() -> None:                                                             # with 100,000 names in it that takes half a second, and nobody else waits for it
        rows = [r.partition(b"\t") for r in tree.split(b"\0") if r]; here = {text(r[2]) for r in rows}
        s.commits, s.files, s.bytes = int(count or 0), len(rows), sum(int(n) for r in rows if (n := r[0].split()[-1]).isdigit())
        s.authors, s.changed = len(set(wrote.splitlines())), sum(1 for x in dirty.split(b"\0") if x)
        secret = lambda names: [n for n in names if SECRET.fullmatch(n.rpartition("/")[2])]
        s.suspects = [_plain(n) for n in dict.fromkeys([*secret(text(r[2]) for r in rows), *(text(k).removeprefix(f"{of}:") for k in keys.split(b"\0") if k)])][:200]
        s.past = [_plain(n) for n in dict.fromkeys(secret(text(g).strip("\n") for g in gone.split(b"\0"))) if n not in here][:200]
    await asyncio.to_thread(tell); return s


# ---- the box ---------------------------------------------------------------------------------

@functools.cache
def _system() -> tuple[str, ...]:
    """A read-only system with git and Python in it, an empty home, no network and no trace of the captain. Without --new-session: it has a session of its own from the start, and _kill has to reach all of it."""
    if not (bwrap := shutil.which("bwrap")) or not shutil.which("git"): raise NotNow("Sharing a project needs git and bubblewrap (the program bwrap), and one of them is not on this computer.")
    if tuple(map(int, re.findall(r"\d+", subprocess.run(["git", "--version"], capture_output=True, text=True).stdout)[:2])) < (2, 38): raise NotNow("Sharing a project needs git 2.38 or newer, and the one on this computer is older.")
    python = Path(sys.base_prefix)
    a = [bwrap, "--unshare-all", "--die-with-parent", "--hostname", "harbour", "--clearenv", "--ro-bind", "/usr", "/usr", "--proc", "/proc", "--dev", "/dev", "--size", str(512 << 20), "--tmpfs", "/tmp"]
    for d in ("bin", "sbin", "lib", "lib64", "lib32"):
        if os.path.islink(f"/{d}"): a += ["--symlink", os.readlink(f"/{d}"), f"/{d}"]
        elif os.path.isdir(f"/{d}"): a += ["--ro-bind", f"/{d}", f"/{d}"]
    for p in ("/etc/ld.so.cache", "/etc/alternatives", *([str(python)] if not python.is_relative_to("/usr") else [])): a += ["--ro-bind-try", p, p]
    env = {"HOME": "/tmp", "PATH": "/usr/bin:/bin:/usr/local/bin", "GIT_DIR": "/repo", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_DEFAULT_REF_FORMAT": "files", **ALONE, **_settings(ABOARD)}
    return (*a, "--symlink", str(python / "bin" / f"python{sys.version_info[0]}.{sys.version_info[1]}"), "/python", *(w for k, v in env.items() for w in ("--setenv", k, v)))


@functools.cache
def _inside() -> bytes:
    """What goes into the box: by what something is known again (known.py), and the lower half of this file. git finds it there under the names of its hooks, too."""
    return b"#!/python -I\n" + Path(_known.__file__).read_bytes() + b"\nimport json, subprocess, sys, unicodedata\nfrom glob import glob\n#" + Path(__file__).read_bytes().split(b"\n# ---- inside the box", 1)[1]


def _paper(content: bytes) -> int:
    """A file that exists only as an open fd, so the box learns nothing about where it came from."""
    fd = os.memfd_create("ark")
    os.write(fd, content); os.lseek(fd, 0, os.SEEK_SET)
    return fd


async def _aboard(repo: Path, *cmd: str, write: bool = False, still: tuple[str, ...] = ("config", "hooks", "HEAD"), out: str = "", env: dict[str, str] = {}, fds: tuple[int, ...] = (), **lines) -> asyncio.subprocess.Process:
    """Start something in a box in which there is only this one repository. `write`: something may be added to it, though never to what is `still`. `out`: a folder for what comes of it."""
    if not repo.is_dir(): raise NotNow("This project is not open aboard any more.")
    papers = [_paper(_inside())]
    a = [*_system(), "--perms", "0555", "--ro-bind-data", str(papers[0]), "/harbour", "--symlink", "/harbour", "/hooks/pre-receive", "--symlink", "/harbour", "/hooks/post-receive", "--bind" if write else "--ro-bind", str(repo), "/repo"]
    a += [*(w for n in still if write for w in ("--ro-bind-try", f"{repo}/{n}", f"/repo/{n}")), *(["--bind", out, "/out"] if out else []), *(w for k, v in env.items() for w in ("--setenv", k, v))]
    if wall := boxd.wall_filter(): papers.append(_paper(wall)); a += ["--seccomp", str(papers[-1])]
    limits = f"ulimit -c 0; ulimit -d {MEMORY >> 10}; ulimit -f {4 << 21}; ulimit -t {PATIENCE // 2}; exec \"$@\""
    start = asyncio.create_subprocess_exec(*a, "--remount-ro", "/", "--chdir", "/repo", "/bin/sh", "-c", limits, "sh", *cmd, pass_fds=(*papers, *fds), env={}, start_new_session=True, **{"stdin": PIPE, "stdout": PIPE, "stderr": PIPE, **lines})
    t = asyncio.Task(start, loop=asyncio.get_running_loop(), eager_start=True)      # when this line is done the box has begun, and has its papers
    for fd in papers: os.close(fd)
    try: return await asyncio.shield(t)
    except asyncio.CancelledError: t.add_done_callback(lambda t: t.cancelled() or t.exception() or _kill(t.result())); raise          # whoever is called away in this very moment leaves no half box behind


# ---- the captain's repository, when something is changed in it ------------------------------------

class _Theirs:
    """The captain's repository, for the few moments in which the ship lends a hand there. All of it runs in a thread and waits for nobody: what has begun is finished, even if whoever asked for it has gone."""

    def __init__(self, top: str | Path, note: Path):
        self.top, self.off, self.woven, self.note = os.path.realpath(top), {}, set(), note
        self.struck = self.began = self.staged = self.torn = False                  # was the last git killed, has it written into the folder, has the index heard of what lies there already, and does something of that still lie there?
        try: here, self.own, self.common, self.objects = self.paths("--show-toplevel", "--absolute-git-dir", "--git-common-dir", "--git-path", "objects")
        except (_Refused, ValueError): here = ""
        if here != self.top: raise NotNow(AWAY)
        self.quiet(self.top); self.tables = os.path.isdir(f"{self.common}/reftable")
        if os.path.exists(note): self.mend(True); self.torn = False
        for f in (f"{self.objects}/pack/tmp_ark", *glob(f"{escape(self.objects)}/pack/pack-*.keep")):         # what a ship has left that went off in the middle
            with contextlib.suppress(OSError):
                if not f.endswith(".keep") or Path(f).read_bytes() == KEPT: os.unlink(f)

    def __call__(self, *args: str, at: str = "", say=b"", fine: tuple[int, ...] = (0,), then=None, **env: str) -> bytes:
        """git, to its end. In a session of its own, because Ctrl+C in the ship's terminal must not catch it with half of the files written. `then`: the line of another git that waits for the word to commit. A shell says it, so it is said even if the ship is gone by then."""
        at = at or self.top; say = {"input": say} if isinstance(say, bytes) else {"stdin": say}; cmd = ["git", "-C", at, *args]
        if then: cmd = ["/bin/sh", "-c", '"$@" >&2 && printf "commit\\0"', "sh", *cmd]
        for wait in (.05, .1, .2, .4, .8, 0):                                       # an editor that asks how things stand holds the index for a few moments
            p = subprocess.run(cmd, **say, stdout=then or PIPE, stderr=PIPE, env=_as_captain(at, self.off) | env, start_new_session=True)
            if not wait or p.returncode != 128 or b"index.lock': File exists" not in p.stderr: break
            time.sleep(wait)
        self.struck = p.returncode < 0 or p.returncode > 128
        if p.returncode not in fine: raise self.refused(args[0], p.stderr)
        return p.stdout

    def refused(self, what: str, words: bytes) -> NotNow:
        """What git says when it breaks off, as a sentence if it is one of the things that happen."""
        no, disk = _Refused(what, words), os.statvfs(self.top)
        if disk.f_bavail * disk.f_frsize < 1 << 20 or re.search(rb"No space left on device|Out of diskspace|Disk quota exceeded", words): return NotNow(FULL)          # it does not always say why it cannot write
        if re.search(rb"Permission denied|Read-only file system|insufficient permission", words): return NotNow(SHUT)
        return NotNow(BUSY.format(_plain(lock[1]))) if (lock := re.search(r"/([^/']+\.lock)': File exists", no.words)) else no

    def paths(self, *what: str, at: str = "") -> list[str]: return os.fsdecode(self("rev-parse", "--path-format=absolute", *what, at=at)).split("\n")[:-1]

    def quiet(self, at: str) -> None:
        """Whatever the settings that count in this folder would start is off from now on. The files of these filters are `woven`: they cannot do without."""
        said = [os.fsdecode(x).partition("\n")[::2] for x in self("config", "-z", "--get-regexp", r"^(filter|hook)\.", at=at, fine=(0, 1)).split(b"\0") if x]
        self.off |= _drivers(k for k, _ in said); self.woven |= {k[7:].rpartition(".")[0] for k, v in said if k.startswith("filter.") and k.endswith((".smudge", ".process")) and v not in ("", "cat")}

    # ---- how things stand ----
    def spot(self, branch: str) -> tuple[str, str]:
        """The commit this branch is at, and the folder in which it is checked out, or "". NotNow as long as something is going on there."""
        ref, name = f"refs/heads/{branch}", _plain(branch)
        rows = {os.fsdecode(r[0]): r[1:] for r in (l.split(b"\0") for l in self("for-each-ref", "--format=%(refname)%00%(objectname)%00%(symref)", ref).splitlines())}
        if ref not in rows: raise NotNow(f"There is no branch called {name} in the project any more.")
        if rows[ref][1]: raise NotNow(f"{name} is only a second name for another branch in this project, so nothing can be taken in there.")
        where = self.where(ref)
        if len(where) > 1: raise NotNow(f"{name} is checked out in two folders at once. When one of them has switched to another branch, this works.")
        for folder in {self.own, *where}: self._calm(folder)
        trees = f"{self.common}/worktrees"
        for folder in (self.common, *(f"{trees}/{n}" for n in (os.listdir(trees) if os.path.isdir(trees) else ()))):
            says = lambda n: Path(folder, n).read_bytes().split() if os.path.isfile(f"{folder}/{n}") else []
            if os.fsencode(ref) in [*says("rebase-merge/head-name"), *says("rebase-apply/head-name"), *says("rebase-merge/update-refs")] or os.fsencode(branch) in says("BISECT_START"):
                raise NotNow(f"{name} is in the middle of a rebase or a bisect in another folder. When that is finished or given up, this works.")
        for wait in (.1, .2, .4, .8, 0):
            if not any(os.path.lexists(f"{folder}/index.lock") for folder in where): break
            if not wait: raise NotNow(BUSY.format("index.lock"))
            time.sleep(wait)
        if (at := next(iter(where.values()), "")) not in ("", self.top): self.quiet(at)
        return rows[ref][0].decode(), at

    def where(self, ref: str) -> dict[str, str]:
        """The folders in which this branch is checked out, by their git folders."""
        out, name = {}, _plain(ref.removeprefix("refs/heads/"))
        for block in self("worktree", "list", "--porcelain", "-z").split(b"\0\0"):
            tree = dict(os.fsdecode(line).partition(" ")[::2] for line in block.split(b"\0") if line)
            if tree.get("branch") != ref: continue
            if "prunable" in tree or not os.path.isdir(tree["worktree"]): raise NotNow(f"{name} is checked out in a second folder that is not there just now. If it is gone for good, `git worktree prune` tells git so.")
            try:
                own = self.own if tree["worktree"] == self.top else self.paths("--absolute-git-dir", at=tree["worktree"])[0]
                out[own] = self.top if own == self.own else self.paths("--show-toplevel", at=tree["worktree"])[0]           # git does not always know where the first folder really is: for a submodule it names its own drawer
            except _Refused: raise NotNow(f"{name} is checked out in a folder that the ship cannot find.") from None
        return out

    def _calm(self, folder: str) -> None:
        for name, what in GOING_ON:
            if os.path.lexists(f"{folder}/{name}") or self.tables and name.endswith("_HEAD") and self("rev-parse", "-q", "--verify", name, fine=(0, 1), GIT_DIR=folder):
                raise NotNow(f"The project's folder is in the middle of {what}. When that is finished or given up, this works.")

    def changes(self, was: str, to: str, **near: str) -> list[tuple[str, str, str, str]]:
        """Every file that differs: (mode before, mode after, blob after, path). A mode of zeros is a file that is not there."""
        words = self("diff-tree", "-r", "-z", "--raw", "--no-renames", was, to, **near).split(b"\0")
        out = [(was[1:], now, blob, os.fsdecode(path)) for (was, now, _, blob, _), path in ((head.decode().split(), path) for head, path in zip(words[::2], words[1::2]))]
        if any(step in ("", ".", "..", ".git") for *_, path in out for step in path.split("/")): raise NotNow("There are names in it that lead out of the project, so it stays outside.")
        return out

    def way(self, at: str, changes: list[tuple[str, str, str, str]]) -> list[str]:
        """NotNow if something that git does not keep lies where a file will come: over an ignored one it would write without a word. Returns the folders that will be new."""
        goes, comes, kind, way, new = {p for _, now, _, p in changes if now == NONE}, [(p, old, now, blob) for old, now, blob, p in changes if now != NONE], _kinds(at), [], []
        def strange(d: str) -> bool:
            """Is there anything in this folder that git would not put away itself?"""
            return any(os.path.relpath(f"{w}/{n}", at) not in goes for w, folders, names in os.walk(f"{at}/{d}") for n in (*names, *(f for f in folders if os.path.islink(f"{w}/{f}"))))
        for p, old, now, blob in comes:
            new += [q for q in _above(p) if kind(q) != stat.S_IFDIR]
            if road := next((q for q in _above(p) if kind(q) not in (0, stat.S_IFDIR)), None): way += [road] if road not in goes else []
            elif kind(p) == stat.S_IFDIR: way += [f"{p}/"] if (os.listdir(f"{at}/{p}") if old == "160000" else strange(p)) and now != old and not (now == "160000" and self.library(f"{at}/{p}") == blob) else []
            elif kind(p) and old == NONE: way.append(p)
        if way: raise NotNow(f"Something that git does not keep is in the way: {_some(way)}. Nothing was touched. When it is moved or has another name, this works.")
        return sorted(set(new), key=len, reverse=True)

    def library(self, at: str) -> str:
        """The commit at which another repository in the project is checked out, or "". Taking something in leaves its folder alone, so on the way back it may still lie there as it was."""
        return self("rev-parse", "-q", "--verify", "HEAD", at=at, fine=(0, 1, 128)).decode().strip() if os.path.lexists(f"{at}/.git") else ""

    def already(self, at: str, changes: list[tuple[str, str, str, str]], rows: list[tuple[str, str]]) -> list[str]:
        """The files that lie there exactly as they would come in. Nobody has to touch them, so they are in nobody's way. That goes only for what the captain has simply laid there: nothing of it is staged, nothing else of its name comes or goes, the rules for line ends stay as they are, and git looks at all of that folder. Everything else is in the way, as anything is that stands in no commit."""
        xy, kind, names, there, one = {p: xy for xy, p in rows}, _kinds(at), {p for *_, p in changes}, {}, defaultdict(int); roads = {q for p in names for q in _above(p)}
        def self_(f: str) -> tuple[int, int] | None:
            with contextlib.suppress(OSError, ValueError): st = os.lstat(f); return st.st_dev, st.st_ino
        for q in names | roads: one[self_(f"{at}/{q}")] += 1
        def twice(q: str) -> bool:
            """Does it answer to another name as well? On a disk that does not tell README from readme, or two ways to write an ü, what comes may be the very file that goes."""
            up, _, name = f"{at}/{q}".rpartition("/"); me = self_(f"{at}/{q}"); return one[me] > 1 or name != name.swapcase() and self_(f"{up}/{name.swapcase()}") == me
        @functools.cache
        def folder(q: str) -> bool: return kind(q) == stat.S_IFDIR and not twice(q) and not os.path.lexists(f"{at}/{q}/.git")
        for old, now, blob, p in changes:
            if now == NONE or xy.get(p, "??" if old == NONE else "") not in ("??", " M") or p in roads or not names.isdisjoint(_above(p)) or re.search(r'^"|[\r\n]', p): continue
            with contextlib.suppress(OSError):                                          # a name that the disk cannot have is told of further down
                if all(map(folder, _above(p))) and kind(p) == stat.S_IFREG and now == ("100755" if os.lstat(f"{at}/{p}").st_mode & 0o100 else "100644") and not twice(p): there[p] = blob
        if not there or self.unseen(at, there): return []
        said = self("hash-object", "--stdin-paths", at=at, say=b"".join(os.fsencode(f"{p}\n") for p in there), fine=(0, 128)).decode().split()          # as git would keep it, line ends and all
        alike = [p for (p, blob), got in zip(there.items(), said) if got == blob]; rules = {p.rpartition("/")[0] for p in names.difference(alike) | {p for p, x in xy.items() if x[1] == "D"} if p.rpartition("/")[2] == ".gitattributes"}
        return [p for p in alike if rules.isdisjoint(("", *_above(p)))]

    def unseen(self, at: str, names: Iterable[str]) -> list[str]:
        """At which of these does git not look, or not always? Where only a part of the project is checked out it takes away whatever it knows outside of that part, and it can be told to look away from a single file."""
        if self("config", "--type=bool", "--get", "core.sparseCheckout", at=at, fine=(0, 1)).strip() == b"true": return sorted(names)
        return sorted({os.fsdecode(x[2:]) for x in self("ls-files", "-v", "-z", at=at).split(b"\0") if x and x[:1] != b"H"}.intersection(names))

    def index(self, at: str, names: Iterable[str], to: str) -> dict[str, str]:
        """How these files stand in the index: mode and blob, all of it zeros if they do not, and None if something else stands there above or below one of them. Written over that, it would be gone."""
        if not (out := dict.fromkeys(names, f"{NONE} {'0' * len(to)}")): return out
        roads = {q for p in out for q in _above(p)}
        for head, _, p in (os.fsdecode(x).partition("\t") for x in self("ls-files", "-s", "-z", at=at).split(b"\0")):
            if p in out: out[p] = out[p] and head.rpartition(" ")[0]
            elif p in roads: out |= {q: None for q in out if q.startswith(f"{p}/")}
            else: out |= {q: None for q in _above(p) if q in out}
        return out

    def stage(self, at: str, lines: dict[str, str]) -> None:
        """Only the index hears of it. The files are not touched, whatever is in them."""
        if lines: self("update-index", "-z", "--index-info", at=at, say=b"".join(os.fsencode(f"{line}\t{p}\0") for p, line in lines.items())); self("update-index", "--refresh", at=at, fine=(0, 1))

    @contextlib.contextmanager
    def around(self, was: str, to: str, same: Iterable[str], near: dict[str, str] = {}):
        """Where git starts from if it is not to look at some of the files: as if those had always been what they are going to be. And where it finds that."""
        if not same: yield was, near; return
        with tempfile.TemporaryDirectory(prefix="ark-") as room:
            os.mkdir(f"{room}/objects"); env = {"GIT_INDEX_FILE": f"{room}/index", "GIT_OBJECT_DIRECTORY": f"{room}/objects", "GIT_ALTERNATE_OBJECT_DIRECTORIES": _listed(self.objects)}; quiet = "-c", "core.splitIndex=false"
            self(*quiet, "read-tree", was, **env); self(*quiet, "update-index", "-z", "--index-info", say=b"".join(os.fsencode(f"{now} {blob}\t{p}\0") for _, now, blob, p in self.changes(was, to, **near) if p in same), **env)
            yield self(*quiet, "write-tree", "--missing-ok", **env).decode().strip(), {"GIT_ALTERNATE_OBJECT_DIRECTORIES": ":".join((_listed(f"{room}/objects"), *near.values()))}

    def steering(self, at: str) -> set[str]:
        """The files in this folder from which the captain's git takes its settings, and the folders on the way there: their config may include one of the project's, and in a project of dotfiles it is their own.
        If one of them changed half way, git would go on as somebody else wants it: with other programs, or not at all, so that nothing could be put back."""
        said, home = [os.fsdecode(x) for x in self("config", "-z", "--show-origin", "--list", at=at).split(b"\0")[:-1]], os.path.expanduser("~")
        places = {os.environ.get("GIT_CONFIG_GLOBAL") or f"{home}/.gitconfig", f"{os.environ.get('XDG_CONFIG_HOME') or f'{home}/.config'}/git/config"}
        for origin, (key, _, value) in zip(said[::2], (x.partition("\n") for x in said[1::2])):
            if origin.startswith("file:"): places.add(f := os.path.join(at, origin[5:]))
            if origin.startswith("file:") and key.startswith("include") and key.endswith(".path"): places.add(os.path.join(os.path.dirname(f), os.path.expanduser(value)))
        inside = {os.path.relpath(q, at) for p in places for q in (os.path.normpath(p), os.path.realpath(p))}
        return inside | {q for p in inside for q in _above(p)}

    def filters(self, at: str, comes: set[str], all_of_it: set[str], by_hand: str) -> None:
        """NotNow if a file would have to go through a program on its way. A new pointer of git-lfs can come as it is, but where the picture itself lies in the folder a pointer would take its place, and git would not even show that."""
        said = self("check-attr", "-z", "--stdin", "filter", at=at, say=b"\0".join(map(os.fsencode, all_of_it))).split(b"\0") if self.woven and all_of_it else []
        def itself(p: str) -> bool:
            if not os.path.isfile(f"{at}/{p}"): return False
            with open(f"{at}/{p}", "rb") as f: return f.read(8) not in (b"", b"version ")
        if woven := [p for p, by in ((os.fsdecode(p), os.fsdecode(by)) for p, by in zip(said[::3], said[2::3])) if by in self.woven and (itself(p) if by == "lfs" else p in comes)]:
            raise NotNow(f"{_some(woven)} would have to go through a program on the way into the project's folder (a filter in the settings of git), and the ship starts none. {by_hand}")

    def clear(self, at: str, changes: list[tuple[str, str, str, str]], was: str, to: str, room: str, near: dict[str, str], by_hand: str = BY_HAND, back: dict[str, str] = {}) -> dict[str, tuple[str, str]]:
        """NotNow if a single byte would be touched that is not in a commit, or if git could not finish what it begins. Returns the files that nobody has to touch, and how they stand in the index now and then: they lie there already as they will be. Or, on the way `back`, as they lay there before any of it."""
        rows = [(os.fsdecode(r[:2]), os.fsdecode(r[3:])) for r in self("status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=no", "--ignore-submodules=dirty", at=at).split(b"\0") if r]
        if any("U" in xy or xy in ("AA", "DD") for xy, _ in rows): raise NotNow("There are conflicts in the project's folder that nobody has settled yet. When they are, this works.")
        comes, all_of_it = {p for _, now, _, p in changes if now != NONE}, {p for *_, p in changes}
        self.filters(at, comes, all_of_it, by_hand)                                     # before the changes, because without its filter a picture of git-lfs can look like one
        alike, clean, back = set(self.already(at, changes, rows)), all_of_it - {p for _, p in rows}, {p: line for p, line in back.items() if os.path.lexists(f"{at}/{p}")}
        if back and (away := self.unseen(at, back)): raise NotNow(f"{_some(away)} lay there before it came in and would stay there. But since then git was told not to look at the whole folder any more, and then the ship cannot promise that. Nothing was touched. {by_hand}")
        will = {p: f"{now} {blob}" for _, now, blob, p in changes if p in alike} | {p: line for p, line in back.items() if p in clean}
        same = {p: (now, will[p]) for p, now in self.index(at, will, to).items()}
        changes = [c for c in changes if c[3] not in same]; all_of_it -= set(same)
        roads, there = {q for p in comes for q in _above(p)}, {p for old, now, blob, p in changes if old == now == "160000" and (" M", p) in rows and self.library(f"{at}/{p}") == blob}
        if mine := [p for _, p in rows if p not in there and p not in same and (p in all_of_it or p in roads or any(q in comes for q in _above(p)))]: raise NotNow(_dirty(mine))          # `comes` is still all that comes, also what lies there already: a file and a folder of one name cannot stand in the index together
        if any(now is None for now, _ in same.values()): raise NotNow(MOVED)
        if steers := sorted(all_of_it & self.steering(at)): raise NotNow(f"The captain's git takes its own settings from {_some(steers)}, so the ship does not change that while git is at work. {by_hand}")
        self.way(at, changes); kind = _kinds(at)
        for d in {next((q for q in reversed(_above(p)) if kind(q) == stat.S_IFDIR), "") for *_, p in changes}:
            if not os.access(f"{at}/{d}", os.W_OK | os.X_OK): raise NotNow(f"The project's folder {f'{_plain(d)} ' if d else ''}cannot be written to. Nothing was touched.")
        # What git itself thinks of it: on a copy of its index, and without writing anything.
        index, copy = self.paths("--git-path", "index", at=at)[0], f"{room}/index"
        if not os.path.exists(index): raise NotNow("The files of the project are not in its folder yet (nothing is checked out), so nothing can be changed there.")
        shutil.copyfile(index, copy); self("-c", "core.splitIndex=false", "update-index", "-q", "--refresh", at=at, fine=(0, 1), GIT_INDEX_FILE=copy)
        with self.around(was, to, same, near) as (start, near): self.turn(at, start, to, "-n", GIT_INDEX_FILE=copy, **near)
        return same

    # ---- changing something: all of it or nothing ----
    def unpack(self, room: str, *how: str) -> dict[str, str]:
        """The new commits in a room of their own, where the captain's git can look at them. Returns the way there."""
        os.mkdir(f"{room}/objects")
        with open(f"{room}/pack", "rb") as f: self("index-pack", "--stdin", *how, say=f, GIT_OBJECT_DIRECTORY=f"{room}/objects", GIT_ALTERNATE_OBJECT_DIRECTORIES=_listed(self.objects))
        return {"GIT_ALTERNATE_OBJECT_DIRECTORIES": _listed(f"{room}/objects")}

    def bring(self, room: str) -> Callable[..., None]:
        """And now they come in. Returns what takes them out again, or only the .keep: without it the captain's own housekeeping would throw them away as long as no branch points to them.
        They are copied, because a git that has to break off here, on a full disk for example, leaves all it has written under a name that nobody knows."""
        new, there = [], f"{self.objects}/pack"; draft = f"{there}/tmp_ark"
        def back(end: str = "") -> None:
            for f in (draft, *reversed(new), str(self.note)):
                if f.endswith(end): Path(f).unlink(missing_ok=True)
        try:
            os.makedirs(there, exist_ok=True); self.note.touch()                     # from now on something lies there that the next start would have to put away
            for f in glob(f"{escape(room)}/objects/pack/pack-*.pack"): Path(f).with_suffix(".keep").write_bytes(KEPT)
            for f in sorted(glob(f"{escape(room)}/objects/pack/pack-*"), key=lambda f: ("keep", "pack", "rev", "idx").index(f.rpartition(".")[2])):          # git finds a parcel by its index, so that comes last
                if os.path.exists(to := f"{there}/{os.path.basename(f)}"): continue
                shutil.copy(f, draft)
                with open(draft, "rb") as d: os.fsync(d.fileno())
                os.rename(draft, to); new.append(to)
        except BaseException: back(); raise
        return back

    def move(self, ref: str, was: str, to: str, why: str, at: str = "", changes: list = [], same: dict[str, tuple[str, str]] = {}) -> None:
        """The branch, and the files where it is checked out: both or neither. What lies there already as it will be (`same`) is only written into the index."""
        try: self._both(ref, was, to, why, at, [c for c in changes if c[3] not in same], same)
        except BaseException:
            if self.mend(): return
            if self.torn: raise NotNow(TORN) from None
            raise
        self.note.unlink(missing_ok=True)

    def _both(self, ref: str, was: str, to: str, why: str, at: str, changes: list, same: dict[str, tuple[str, str]]) -> None:
        """git holds the branch while the files change, and lets go of it when they are there. The ship may be ended at any moment of this: what has begun goes on without it. And in case git is ended too, there is a note of what it was at."""
        step = b"update " + os.fsencode(ref) + f"\0{to}\0{was}\0".encode() if to.strip("0") else b"delete " + os.fsencode(ref) + f"\0{was}\0".encode()
        plan = [self.common, *(self.paths("--absolute-git-dir", at=at) if at else [""]), ref, was, to, at, self.way(at, changes) if at else [], same]
        with self.around(was, to, same) as (start, near), open(self.note, "w") as note, subprocess.Popen(["git", "-C", at or self.top, "update-ref", "--stdin", "-z", "-m", why], stdin=PIPE, stdout=PIPE, stderr=PIPE, bufsize=0, env=_as_captain(at or self.top, self.off), pass_fds=(note.fileno(),), start_new_session=True) as p:
            fcntl.flock(note, fcntl.LOCK_EX); json.dump(plan, note); note.flush(); os.fsync(note.fileno())          # as long as this git lives the note is taken
            def heard(words: bytes = b"") -> bool:
                with contextlib.suppress(OSError):
                    p.stdin.write(words)
                    if p.stdout.readline().endswith(b": ok\n"): return True
                p.stdin.close(); self.struck = p.wait() < 0; return False
            if not heard(b"start\0") or not heard(step + b"prepare\0"):
                no = self.refused("update-ref", p.stderr.read()); raise NotNow(MOVED) if isinstance(no, _Refused) and re.search("but expected|already exists", no.words) else no
            if list(self.where(ref).values()) != ([at] if at else []): raise NotNow(MOVED)
            if at and (changes or same):
                self("update-index", "--refresh", at=at, fine=(0, 1)); self.way(at, changes)          # once more, because the captain goes on working while all this happens
                if any(line != same[p][0] for p, line in self.index(at, same, to).items()): raise NotNow(MOVED)
                self.began, self.staged = True, bool(same); self.stage(at, {p: will for p, (_, will) in same.items()}); self.turn(at, start, to, then=p.stdin, **near)
            if not heard(b"" if at and (changes or same) else b"commit\0"): raise _Refused("update-ref", b"everything was ready, and then it did not commit")

    def mend(self, later: bool = False) -> bool:
        """Something was ended in the middle: git gave up or was ended itself, or (`later`) the whole ship was, and this is the next one. Has the branch moved after all? If not, what git has written goes back to what it was, and the locks that it has left behind go too."""
        if not os.path.exists(self.note): return False
        with open(self.note) as note:
            for wait in (*[.1] * 600, 0):
                try: fcntl.flock(note, fcntl.LOCK_EX | fcntl.LOCK_NB); break
                except BlockingIOError:                                             # a git that has outlived the ship is still at it, and will finish
                    if not wait: raise NotNow(BUSY.format("index.lock")) from None
                    time.sleep(wait)
            said, then, now = note.read(), os.fstat(note.fileno()).st_mtime, ""
        try: common, own, ref, was, to, at, new, same = [*(json.loads(said or "null") or [""] * 7), {}][:8]          # an earlier ship has written seven of them
        except ValueError: common = to = ""
        if common == self.common:
            for lock in (f"{common}/{ref}.lock", f"{own}/HEAD.lock", f"{common}/reftable/tables.list.lock", f"{own}/reftable/tables.list.lock", f"{own}/index.lock", *(() if to.strip("0") else (f"{common}/packed-refs.lock",))):
                with contextlib.suppress(OSError):                                  # not every lock is git's own from that moment: a commit of the captain's that waits for its message has filled one in and closed it
                    st = os.lstat(lock)
                    if then - 3 < st.st_mtime < then + 60 and (self.struck or later and not (st.st_size and lock.endswith("/index.lock"))) and not _held(lock): os.unlink(lock)
            self.torn = True
            try:
                if at not in ("", self.top): self.quiet(at)
                now = self("rev-parse", "-q", "--verify", ref, fine=(0, 1)).decode().strip() or "0" * len(to)
                if now == was and (later or self.began or self.staged) and self.where(ref) == {own: at}:          # if the captain has gone somewhere else since, or begun something, everything there is theirs
                    self._calm(own)
                    if later or self.began: self._back(at, was, to, new, then, same)
                    self.stage(at, {p: same[p][0] for p, line in self.index(at, same, to).items() if line == same[p][1]})
                self.torn = False
            except NotNow as e: log.warning("something broke off half way in the captain's project, and it could not be put back: %s", e)
        if later or not self.torn: self.note.unlink(missing_ok=True)
        return bool(now) and now == to

    def turn(self, at: str, was: str, to: str, *how: str, then=None, **env: str) -> None:
        """The files from one commit to the other. git looks first whether one of them has changes, and then it writes."""
        try: self(*(("-c", "core.splitIndex=false") if how else ()), "read-tree", *how, "-m", "-u", "--no-recurse-submodules", was, to, at=at, then=then, **env)
        except _Refused as e:
            if names := re.findall(r"^error: (?:Entry|Updating|Untracked working tree file) '(.+)' (?:not|would) ", e.words, re.M): self.began = False; raise NotNow(_dirty(names)) from None
            raise

    def _back(self, at: str, was: str, to: str, new: list[str], then: float, same: Iterable[str]) -> None:
        """If git was done with the files and only the branch has not moved, it can go all the way back itself. If it broke off with some of them written (a full disk, or a file that nobody may change), its index still knows how things were.
        Then only what is git's own from this very moment is put right: a file that has gone, or the beginning of the new one. Whatever else lies there the captain has just saved, and it stays."""
        if not (changes := [c for c in self.changes(was, to) if c[3] not in same]): return
        if self("diff-index", "--cached", "--name-only", was, "--", changes[0][3], at=at, GIT_LITERAL_PATHSPECS="1"):
            with self.around(to, was, same) as (start, near): return self.turn(at, start, was, **near)
        def half(p: str, blob: str) -> bool:
            f = f"{at}/{p}"
            try:
                if not then - 3 < os.lstat(f).st_mtime < then + 600: return False          # the clock of a memory stick only knows every second second
                return self("cat-file", "blob", blob) == os.fsencode(os.readlink(f)) if os.path.islink(f) else self("cat-file", "--filters", f"--path={p}", blob, at=at).startswith(Path(f).read_bytes())
            except (OSError, NotNow): return False
        for old, now, blob, p in changes:
            if old == NONE and now != "160000" and half(p, blob): os.unlink(f"{at}/{p}")
        for d in new:
            with contextlib.suppress(OSError): os.rmdir(f"{at}/{d}")
        self("update-index", "-q", "--refresh", at=at, fine=(0, 1, 128)); had = {p: (now, blob) for old, now, blob, p in changes if old not in (NONE, "160000")}
        torn = [p for p in map(os.fsdecode, self("diff-files", "-z", "--name-only", "--ignore-submodules", at=at).split(b"\0")) if p in had and (not os.path.lexists(f"{at}/{p}") or had[p][0] != NONE and half(p, had[p][1]))]
        for how in (("-u",), ()) if torn else ():                                     # the second time without a word in the index: somebody may hold its lock
            try: self("checkout-index", "-f", *how, "-z", "--stdin", at=at, say=b"\0".join(map(os.fsencode, torn))); break
            except NotNow:
                if not how: raise

    # ---- what is done here ----
    def who(self) -> dict[str, str]:
        """The captain's name for a commit, exactly as their own git would write it. Nothing if it does not know one."""
        out = {}
        for x in ("AUTHOR", "COMMITTER"):
            try: m = re.fullmatch(r"(.*) <(.*)> (\d+ [+-]\d{4})\n", self("var", f"GIT_{x}_IDENT").decode("utf-8", "replace"))
            except _Refused: return {}
            out |= {f"GIT_{x}_{k}": v for k, v in zip(("NAME", "EMAIL", "DATE"), m.groups())}
        return out

    def take(self, branch: str, was: str, at: str, got: dict, room: str, why: str) -> dict[str, str]:
        """First everything is looked at from outside, with the new commits still in a room of their own. Then they come in, and the branch moves. Returns what lay there already, for the way back."""
        if self.spot(branch) != (was, at): raise NotNow(MOVED)
        to, near = got["commit"], self.unpack(room, "--strict")
        parents = self("rev-list", "--parents", "-n", "1", to, **near).decode().split()[1:]
        if to != got["tip"] if got["how"] == "forward" else parents != [was, got["tip"]]: raise _Refused("rev-list", b"this is not what was looked at")
        self("merge-base", "--is-ancestor", was, to, **near); self("rev-list", "--objects", "--quiet", to, "--not", was, **near)
        changes, same = self.changes(was, to, **near), {}
        if at:
            if (disk := os.statvfs(at)).f_bavail * disk.f_frsize < 2 * got["bytes"] + (32 << 20): raise NotNow(FULL)
            same = self.clear(at, changes, was, to, room, near)
        back = self.bring(room)
        try: self.move(f"refs/heads/{branch}", was, to, why, at, changes, same)
        except BaseException: self.torn or back(); raise
        back(".keep"); return {p: now for p, (now, _) in same.items()}

    def free(self, name: str) -> str:
        """The ref for a new branch of this name. NotNow if there cannot be one."""
        ref = f"refs/heads/{name}"
        if not name or _plain(name) != name or self("check-ref-format", "--branch", name, fine=(0, 128)).decode().rstrip("\n") != name: raise NotNow(f"{_plain(name) or 'Nothing'} cannot be the name of a branch.")
        have = [os.fsdecode(r).removeprefix("refs/heads/") for r in self("for-each-ref", "--format=%(refname)", "refs/heads/").splitlines()]
        if clash := next((n for n in have if n == name or n.startswith(f"{name}/") or name.startswith(f"{n}/")), None): raise NotNow(f"There is a branch called {_plain(clash)} in the project already. When that one has another name (`git branch -m {_plain(clash)} another-name`), this works.")
        if self.where(ref): raise NotNow(f"The project's folder is just about to begin a branch called {name}. After a switch to another branch this works.")
        return ref

    def plant(self, name: str, tip: str, room: str, why: str) -> None:
        """A new branch and nothing else."""
        ref, _ = self.free(name), self.unpack(room); back = self.bring(room)
        try: self("rev-list", "--objects", "--quiet", tip, "--not", "--branches"); self.move(ref, "0" * len(tip), tip, why)
        except BaseException: self.torn or back(); raise
        back(".keep")

    def undo(self, t: Taken) -> None:
        ref, name = f"refs/heads/{t.into}", _plain(t.into)
        if t.how == "branch":
            if self("rev-parse", "-q", "--verify", ref, fine=(0, 1)).decode().strip() != t.commit: raise NotNow(f"{name} has moved on since then, or it is gone already, so it stays as it is.")
            if self.where(ref): raise NotNow(f"{name} is checked out just now. After a switch to another branch it can go.")
            return self.move(ref, t.commit, "0" * len(t.commit), "taken back")
        now, at = self.spot(t.into)
        steps = [x.split() for x in self("rev-list", "--parents", f"{t.was}..{t.commit}", fine=(0, 128)).decode().splitlines()]
        how = f"git revert -m 1 {t.commit[:12]}" if t.how == "merge" else f"git revert {t.commit[:12]}" if len(steps) == 1 else f"git diff {t.commit[:12]} {t.was[:12]} | git apply --3way" if any(len(x) > 2 for x in steps) else f"git revert {t.was[:12]}..{t.commit[:12]}"          # a merge of hers in between has no side that `git revert` could go back to by itself
        if not self("for-each-ref", "--format=x", "--contains", t.commit, ref, fine=(0, 128, 129)): raise NotNow(f"{name} was turned back or written anew since then, so there is nothing here to undo.")
        if now != t.commit: raise NotNow(f"Something has come after it on {name}. `{how}` takes it back.")
        if t.same and at != t.at: raise NotNow(f"{_some(sorted(t.same))} lay in the folder before it came in, and {name} is " + (f"checked out in another place since then. `{how}` takes it back." if at else "not checked out there just now. When it is again, this works."))          # git would not know that these are to stay
        changes = self.changes(t.commit, t.was)
        with tempfile.TemporaryDirectory(prefix="ark-") as room: same = self.clear(at, changes, t.commit, t.was, room, {}, f"`{how}` takes it back.", t.same if at == t.at else {}) if at else {}
        self.move(ref, t.commit, t.was, "taken back", at, changes, same)


def _far(what: str, words: bytes) -> NotNow:
    """Why git did not get to the other side, as a sentence. Nothing here has changed by it."""
    no = _Refused(what, words)
    return NotNow(next((why for said, why in FAR if re.search(said, no.words)), "The address cannot be reached just now. Nothing here has changed, and it can be tried again at any time."))


def _above(path: str) -> list[str]:
    """The folders on the way to it, from the top."""
    return [path[:i] for i, c in enumerate(path) if c == "/"]


def _kinds(at: str) -> Callable[[str], int]:
    """What lies where in this folder: a file, a folder, a link, or 0 for nothing. Every place is looked at once."""
    @functools.cache
    def kind(p: str) -> int:
        try: return stat.S_IFMT(os.lstat(f"{at}/{p}").st_mode)
        except (FileNotFoundError, NotADirectoryError): return 0
    return kind


def _dirty(names: Iterable[str]) -> str: return f"There are changes in {_some(names)} that are not committed yet, and this would touch the same. Nothing was changed. Commit them or put them aside, and then try once more."


def _held(path: str) -> bool:
    """Has a program that is running just now this file open?"""
    for f in glob("/proc/[0-9]*/fd/*"):
        with contextlib.suppress(OSError):
            if os.readlink(f) == path: return True
    return False


def _listed(path: str) -> str:
    """A folder in a list whose parts are divided by colons."""
    return '"' + path.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---- the harbour ----------------------------------------------------------------------------------

class Harbour:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self._locks, self._pushes = defaultdict(asyncio.Lock), defaultdict(set)
        self._places, self._hers, self._thinking = asyncio.Semaphore(AT_ONCE), defaultdict(lambda: asyncio.Semaphore(HERS)), asyncio.Semaphore(THINK)
        self._hand, self._going, self._own = asyncio.Lock(), set(), {}
        self._whose: dict[str, Berth] = {}                                          # name → the project whose copy lies there: a name that is free again may belong to another one by now
        for left in self.folder.glob(".new-*") if self.folder.is_dir() else (): shutil.rmtree(left, ignore_errors=True)       # the ship went off in the middle

    def _repo(self, slug: str) -> Path:
        if not SLUG.fullmatch(slug): raise ValueError(f"{slug!r} cannot be the name of a project")
        return self.folder / f"{slug}.git"

    def _note(self, b: Berth) -> Path: return self.folder / f"{b.slug}.{zlib.crc32(os.fsencode(b.top)):08x}.half"

    def _theirs(self, b: Berth) -> _Theirs: return _Theirs(b.top, self._note(b))

    def _later(self, work: Awaitable) -> asyncio.Future:
        """Something that goes on when nobody waits for it any more."""
        t = asyncio.ensure_future(work); self._going.add(t); t.add_done_callback(self._going.discard)
        return t

    # ---- keeping the ship's copy ----
    async def moor(self, b: Berth) -> None:
        """Make the ship's copy, or put it right if it is there already."""
        repo, ref = self._repo(b.slug), f"refs/heads/{b.branch}"; _system()
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self._note(b).exists():                                                  # the ship went off while something was taken in or undone there
            with contextlib.suppress(NotNow): await self._by_hand(asyncio.to_thread(self._theirs, b))
        async with self._locks[b.slug]:
            while self._pushes[b.slug]: await asyncio.sleep(.05)
            self._whose[b.slug] = b
            kind, shallow = ((await self._look(b, "--show-object-format", "--is-shallow-repository")).decode().split() + ["", ""])[:2]; theirs = await self._tip(b)
            if shallow == "true": raise NotNow("Only the latest part of the project's history is here (a shallow clone). `git fetch --unshallow` brings the rest.")
            missing = f"There is no branch called {_plain(b.branch)} in the project." if kind else AWAY
            if repo.is_dir() and (bad := await self._bad(repo, kind)): log.warning("the ship's copy of %s is put aside: %s", b.slug, bad); repo.rename(self.folder / f"{b.slug}.{time.strftime('%Y%m%d-%H%M%S')}.old")
            if not repo.is_dir():
                if not theirs: raise NotNow(missing)
                return await self._build(b, repo, kind, theirs)
            await self._sweep(repo)
            old = os.fsdecode(read_beneath(repo, "HEAD", 1000)).strip().removeprefix("ref: ")          # read and not asked for, because git would follow it into a branch that is broken
            if old != ref:                                                          # another branch is shared now. The one before leaves, and with it what only belonged to it
                if not theirs: raise NotNow(missing)
                await self._ask(repo, "update-ref", "-d", old, write=True)
                await self._carry(b, repo, theirs, ""); await self._ask(repo, "symbolic-ref", "HEAD", ref, write=True, still=("config", "hooks"))
                await self._ask(repo, "gc", "-q", "--prune=now", write=True, seconds=PATIENCE)
        await self.fresh(b); await self._tidy(repo)

    async def _build(self, b: Berth, repo: Path, kind: str, theirs: str) -> None:
        draft = Path(tempfile.mkdtemp(prefix=".new-", dir=self.folder)); env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_DEFAULT_REF_FORMAT": "files"}
        try:
            code, _, err = await _hear(await asyncio.create_subprocess_exec("git", "init", "-q", "--bare", "--template=", f"--object-format={kind}", f"--initial-branch={b.branch}", str(draft), stdin=PIPE, stdout=PIPE, stderr=PIPE, env=env, start_new_session=True))
            if code: raise _Refused("init", err)
            (draft / "hooks").mkdir(exist_ok=True); await self._carry(b, draft, theirs, ""); draft.rename(repo)
        except BaseException: await asyncio.to_thread(shutil.rmtree, draft, True); raise

    async def cast_off(self, slug: str) -> None:
        """Take the ship's copy away. The captain's folder, and what the girls have cloned, stay as they are."""
        repo = self._repo(slug)
        async with self._locks[slug]:
            if repo.is_dir(): old = Path(tempfile.mkdtemp(prefix=".new-", dir=self.folder)); repo.rename(old / "old"); await asyncio.to_thread(shutil.rmtree, old, True)

    async def fresh(self, b: Berth) -> bool:
        """Has the captain's branch moved? Then what is new comes over. If their folder is away, what is here is what there is."""
        try:
            theirs = await self._tip(b)
            if not theirs or theirs == await self._ours(b): return False
            async with self._locks[b.slug]:
                if self._whose.get(b.slug, b) != b or theirs == (ours := await self._ours(b)): return False
                await self._carry(b, self._repo(b.slug), theirs, ours)
            self._later(self._tidy(self._repo(b.slug))); return True
        except (NotNow, OSError) as e: log.info("%s stays as it is: %s", b.slug, e or type(e).__name__); return False

    async def _look(self, b: Berth, *args: str) -> bytes:
        """A short question to the captain's repository. Nothing if there is no answer, or if it is another one that answers."""
        try: code, out, _ = await _git(b.top, "rev-parse", "--show-toplevel", *args, seconds=5)
        except (_Much, OSError): return b""
        top, _, said = out.partition(b"\n")
        return b"" if code or os.fsdecode(top) != str(b.top) and os.fsdecode(top) != await asyncio.to_thread(os.path.realpath, b.top) else said

    async def _tip(self, b: Berth) -> str: return (await self._look(b, "-q", "--verify", f"refs/heads/{b.branch}^{{commit}}")).decode().strip()

    async def _ours(self, b: Berth) -> str:
        """Where the captain's branch is in the ship's copy, or "" if what stands there is no commit."""
        try: at = read_beneath(self._repo(b.slug), f"refs/heads/{b.branch}", 100).decode().strip()
        except FileNotFoundError: return (await self._ask(self._repo(b.slug), "rev-parse", "-q", "--verify", f"refs/heads/{b.branch}", fine=(0, 1))).decode().strip()
        except (OSError, ValueError): at = ""
        return at if HEX.fullmatch(at) else ""

    async def _carry(self, b: Berth, repo: Path, theirs: str, ours: str) -> None:
        """The captain's git packs what is new on that branch, and only that. Another one, in the box, takes it up. Between them there is nothing but a pipe."""
        both = ours if ours and await self._look(b, "-q", "--verify", f"{ours}^{{commit}}") else ""
        for known in dict.fromkeys((both, "")):                                     # if a clean-up has taken half of what the two once had in common, everything comes
            r, w = os.pipe()
            try:
                take = await _aboard(repo, "/bin/sh", "-c", 'git index-pack --stdin --fix-thin >/dev/null && { [ "$3" ] || rm -f "$1"; git update-ref "$1" "$2"; }', "sh", f"refs/heads/{b.branch}", theirs, ours, write=True, stdin=r)          # git does not write over a ref that is broken
                give = await asyncio.create_subprocess_exec("git", "-C", str(b.top), "pack-objects", "--revs", "--stdout", "-q", "--delta-base-offset", *(["--thin"] if known else []), stdin=PIPE, stdout=w, stderr=PIPE, env=_as_captain(str(b.top)), start_new_session=True)
            finally: os.close(r); os.close(w)
            (gave, _, why), (took, _, no) = await asyncio.gather(_hear(give, f"{theirs}\n{f'^{known}' if known else ''}\n".encode(), seconds=PATIENCE), _hear(take, seconds=PATIENCE))
            if not gave and not took: return
        raise _Refused("pack-objects", why + no)

    async def _bad(self, repo: Path, kind: str) -> str:
        """Why this copy is of no use any more."""
        code, out, err = await _hear(await _aboard(repo, "git", "rev-parse", "--show-object-format"))
        return err.decode("utf-8", "replace")[-300:] or "it is broken" if code else f"the project keeps its commits as {kind} now" if kind and out.decode().strip() != kind else ""

    async def _sweep(self, repo: Path) -> None:
        """What a push or a ship that was ended has left in the middle goes, while nobody is pushing. From inside the box: whoever has taken over git in there could lay a link that leads to the captain's own files."""
        if self._pushes[repo.name.removesuffix(".git")]: return
        await _hear(await _aboard(repo, "/bin/sh", "-c", 'rm -f gc.pid; find objects -maxdepth 2 -name "tmp_*" ! -newermt "3 seconds ago" -exec rm -rf {} +; find . -name "*.lock" ! -newermt "3 seconds ago" -delete', write=True))

    async def _tidy(self, repo: Path) -> None:
        """git's own housekeeping, when there is something to do. What nobody points at any more stays for a season."""
        async with self._locks[repo.name.removesuffix(".git")]:
            with contextlib.suppress(NotNow, OSError): await self._sweep(repo); await self._ask(repo, "-c", "gc.auto=3000", "-c", "gc.autoPackLimit=40", "gc", "--auto", "-q", "--prune=90.days.ago", write=True, seconds=PATIENCE)

    async def _full(self, b: Berth) -> bool:
        """Is there no room left for what the girls push to this project?"""
        repo = self._repo(b.slug)
        def size(f: str) -> int:
            try: return os.lstat(f).st_size
            except OSError: return 0                                                # another push has just put it away
        def weight() -> int: return sum(size(f"{w}/{n}") for w, _, names in os.walk(repo / "objects") for n in names)
        async def over() -> bool:
            if (whole := await asyncio.to_thread(weight)) < ROOM: return False
            if (own := self._own.get(b.slug, ("", 0)))[0] != (tip := await self._ours(b)): own = self._own[b.slug] = tip, int(await self._ask(repo, "rev-list", "--objects", "--disk-usage", tip, seconds=PATIENCE))
            return whole - own[1] > ROOM
        if not await over(): return False
        await self._sweep(repo); await self._ask(repo, "gc", "-q", "--prune=1.hour.ago", write=True, seconds=PATIENCE)          # an hour, because somebody may be pushing in this very moment
        return await over()

    async def _ask(self, repo: Path, *args: str, write: bool = False, still: tuple[str, ...] = ("config", "hooks", "HEAD"), fine: tuple[int, ...] = (0,), **how) -> bytes:
        """What git says about the ship's copy, in a box as always."""
        code, out, err = await _hear(await _aboard(repo, "git", *args, write=write, still=still), **how)
        if code not in fine: raise _Refused(args[0], err)
        return out

    async def _think(self, b: Berth, what: str, job: dict, out: str = "", seconds: float = 40) -> dict:
        """The lower half of this file at work. What it cannot do comes back as a word and goes on as a sentence."""
        async with self._thinking:
            try: code, said, err = await _hear(await _aboard(self._repo(b.slug), "/python", "-I", "/harbour", what, out=out), json.dumps(job).encode(), seconds=seconds, most=64 << 20)
            except _Much: raise NotNow(NO["much"]) from None
        if code: log.warning("the box could not %s: %s", what, err.decode("utf-8", "replace")[-1500:]); raise NotNow(NO["much"])
        answer = json.loads(said)
        if "no" in answer: raise NotNow(NO.get(answer["no"], NO["gone"]))
        if out and "collides" not in answer:                                       # git may have been talked into something in there, so what comes out has to be a file
            if not stat.S_ISREG(os.lstat(f"{out}/pack").st_mode): raise NotNow(NO["gone"])
            os.rename(f"{out}/pack", f"{out}/../pack")
        return answer

    # ---- what the girls propose ----
    async def compare(self, b: Berth, tip: str, since: str = "") -> Compare:
        """What this branch or commit would bring to the captain's branch as it is now. With `since`, an earlier commit of that branch: what it brought to that one, though whether it fits is still said of today."""
        await self.fresh(b)
        return Compare(**await self._think(b, "compare", {"branch": b.branch, "tip": tip, "since": since}))

    async def branches(self, b: Berth, who: str = "") -> list[dict]:
        """The girls' branches, the latest first."""
        if who and not WHO.fullmatch(who): return []
        out = await self._ask(self._repo(b.slug), "for-each-ref", "--sort=-committerdate", "--format=%(refname:lstrip=2)%00%(objectname)%00%(committerdate:unix)%00%(contents:subject)", f"refs/heads/{who}")
        rows = [r.split("\0") for r in out.decode("utf-8", "replace").split("\n") if r]
        return [{"name": name, "tip": tip, "who": name.partition("/")[0], "when": int(when or 0), "title": _shown(title.encode())[:300]} for name, tip, when, title in rows if name != b.branch]

    async def astray(self, b: Berth) -> str:
        """Why the captain's branch cannot be found, or nothing if it is where it was."""
        if await self._tip(b): return ""
        return f"There is no branch called {_plain(b.branch)} in the project any more, so they still get it as it was. If it has another name now, close the project to them and open it again." if await self._look(b, "--git-dir") else AWAY

    async def holds(self, b: Berth, commit: str, at: str = "") -> bool:
        """Is this commit part of the captain's branch as it is now, or as it was `at` a commit? They may have turned it back or written it anew."""
        try: return bool(HEX.fullmatch(commit)) and not await self._ask(self._repo(b.slug), "rev-list", "-n", "1", commit, "--not", at or f"refs/heads/{b.branch}")
        except NotNow: return False

    async def _as_seen(self, b: Berth, seen: str, now: str) -> None:
        """Whoever takes something in has seen what it brings to the captain's branch as it stood then. If that place is not in the branch any more, it brings what was there as well: the branch of a request goes on where the one before it ended."""
        if seen and seen != now and not await self.holds(b, seen, now): raise NotNow(f"{_plain(b.branch)} was turned back since you looked, or written anew, so this may bring more than you have seen. Have a look at it as it is now; nothing is taken in yet.")

    async def gone(self, b: Berth, name: str) -> bool:
        """Has the captain deleted a branch that was laid there for them? If nobody answers in that folder, nobody knows."""
        return not await self._look(b, "-q", "--verify", f"refs/heads/{name}") and bool(await self._look(b, "--git-dir"))

    async def take(self, b: Berth, tip: str, *, words: str, by: str, still: Callable[[str], None] = lambda at: None, seen: str = "", on: str = "") -> Taken:
        """Into the captain's branch, and into their files where it is checked out. `words` is the message if it takes a merge commit, and `by` stands in git's own diary (git reflog). `still` is asked when it is really about to happen, with the folder in which files will change, and says NotNow if it may not any more: another one can take its time before it. `seen`: where the captain's branch stood when it was looked at."""
        return await self._by_hand(self._take(b, tip, words, by, still, seen, on))

    async def as_branch(self, b: Berth, tip: str, name: str, seen: str = "") -> Taken:
        """Only a new branch in the captain's repository. No file of theirs is touched, so it may happen at any time."""
        return await self._by_hand(self._as_branch(b, tip, name, seen))

    async def undo(self, b: Berth, t: Taken) -> None:
        """Take it back, as long as nothing has come after it."""
        async def back() -> None: await asyncio.to_thread(lambda: self._theirs(b).undo(t)); await self.fresh(b)
        await self._by_hand(back())

    async def _by_hand(self, work: Awaitable):
        """One at a time, and to the end: somebody who closes the page in the middle must not leave half of it behind."""
        async def go():
            async with self._hand:
                try: return await work
                except OSError as e: log.warning("in the captain's project: %s", e); raise NotNow({errno.ENOSPC: FULL, errno.EDQUOT: FULL, errno.ENAMETOOLONG: LONG, errno.EACCES: SHUT, errno.EPERM: SHUT, errno.EROFS: SHUT}.get(e.errno, AWAY)) from None
        return await asyncio.shield(self._later(go()))

    async def _take(self, b: Berth, tip: str, words: str, by: str, still: Callable[[str], None], seen: str, on: str) -> Taken:
        if not HEX.fullmatch(tip): raise NotNow("Only a whole commit id can be taken in.")
        git = await asyncio.to_thread(self._theirs, b)
        (was, at), name = await asyncio.to_thread(git.spot, b.branch), await asyncio.to_thread(git.who)
        await self.fresh(b)
        if await self._ours(b) != was: raise NotNow("The ship could not bring its copy of the project up to date. Try once more in a moment.")
        await self._as_seen(b, seen, was)
        if on and on != was: raise Moved(f"Something has just come into {_plain(b.branch)}, or was taken back there.")
        with tempfile.TemporaryDirectory(prefix=".new-", dir=self.folder) as room:
            os.mkdir(f"{room}/out"); got = await self._think(b, "merge", {"was": was, "tip": tip, "words": words.strip() or "Take in a pull request", "name": name}, f"{room}/out", PATIENCE)
            if "collides" in got: raise Moved(f"It does not fit any more{f': both sides have changed {_some(got["collides"])}' if got['collides'] else ''}. It helps to merge {_plain(b.branch)} into the other branch, settle it there and push that again.")
            if got.get("how") not in ("forward", "merge") or not HEX.fullmatch(str(got.get("commit"))): raise NotNow(NO["gone"])         # it goes on to the captain's git, so it has to be what it says
            still(at and await asyncio.to_thread(os.path.realpath, at)); same = await asyncio.to_thread(git.take, b.branch, was, at, got | {"tip": tip}, room, f"pull request taken in by {_plain(by)[:60]}")
        await self.fresh(b)
        return Taken(got["how"], got["commit"], was, b.branch, at if got["files"] else "", same)

    async def _as_branch(self, b: Berth, tip: str, name: str, seen: str) -> Taken:
        if not HEX.fullmatch(tip): raise NotNow("Only a whole commit id can become a branch.")
        git = await asyncio.to_thread(self._theirs, b); await asyncio.to_thread(git.free, name); await self.fresh(b); await self._as_seen(b, seen, await self._ours(b))
        with tempfile.TemporaryDirectory(prefix=".new-", dir=self.folder) as room:
            os.mkdir(f"{room}/out"); await self._think(b, "pack", {"was": await self._ours(b) if await self._tip(b) else "", "tip": tip}, f"{room}/out", PATIENCE)
            await asyncio.to_thread(git.plant, name, tip, room, "a pull request, as a branch")
        return Taken("branch", tip, "", name, "")

    # ---- what goes out into the world (lifeboat.py) --------------------------------------------------------
    async def launch(self, top: Path, files: dict[str, str], name: str, mail: str) -> None:
        """A repository of the ship's own, with its first commit. It has a name of its own as well: things are merged in there, and the captain's name and address have no part in that."""
        if top.exists() and any(top.iterdir()): raise NotNow("There is something in the ship's folder for it already, and that is no git repository.")
        top.parent.mkdir(parents=True, exist_ok=True); draft = Path(tempfile.mkdtemp(prefix=f".new-{top.name}-", dir=top.parent))
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_DEFAULT_REF_FORMAT": "files", "TZ": "UTC"}
        try:
            for n, text in files.items(): (draft / n).write_text(text, "utf-8")
            for how in (["init", "-q", "--template=", "--object-format=sha1", "--initial-branch=main"], ["config", "user.name", name], ["config", "user.email", mail], ["add", "-A"], ["commit", "-q", "-m", "The first plank"]):
                code, _, err = await _hear(await asyncio.create_subprocess_exec("git", "-C", str(draft), *how, stdin=PIPE, stdout=PIPE, stderr=PIPE, env=env, start_new_session=True))
                if code: raise _Refused(how[0], err)
            draft.rename(top)
        except BaseException: await asyncio.to_thread(shutil.rmtree, draft, True); raise

    async def cargo(self, b: Berth, *, tip: str = "", since: str = "", names: Iterable[str] = (), only: Iterable[str] = ()) -> dict:
        """File by file, what would come into the ship's own repository with this commit, or without one what there is in it that is not in `since` yet, or `only` in these folders: how big it is, what kind of thing, what stands in it, and whether something in it looks like a key or is one of these `names`."""
        await self.fresh(b)
        return await self._think(b, "cargo", {"branch": b.branch, "tip": tip, "since": since, "names": sorted(set(names)), "only": sorted(only), "secret": TOKEN}, seconds=PATIENCE)

    async def pieces(self, b: Berth, folders: Iterable[str], since: str = "", ever: bool = False, commit: str = "") -> dict:
        """What is in there, or in a commit, each with its card, and the same for the commit `since`. `ever`: and in `been` whatever has stood there at any time until then."""
        await self.fresh(b)
        return await self._think(b, "pieces", {"branch": b.branch, "folders": list(folders), "since": since, "ever": ever, "commit": commit})

    async def files(self, b: Berth, commit: str = "") -> dict[str, str]:
        """Every file of the captain's branch as it is now, or of a commit, and the name that git has for what is in it."""
        out = await self._ask(self._repo(b.slug), "ls-tree", "-r", "-z", commit or f"refs/heads/{b.branch}", seconds=PATIENCE, most=256 << 20)          # with a --format of ours git would put a name with a quote in it between quotes, whatever -z says
        return {path: head.split()[2] for head, _, path in (l.partition("\t") for l in _text(out).split("\0") if l)}

    async def alike(self, b: Berth, files: Iterable[str], texts: dict[str, str], all: bool = False) -> dict:
        """What of these the captain's branch knows, as it is now or was at any time. `same`: the files, by the name that git has for what is in one. `like`: the texts in which some of its words stand: out of which of its files, with the marks of the words, and how each of these places begins. `all`: on every branch, also what only waits to be taken in."""
        return await self._think(b, "alike", {"branch": b.branch, "files": sorted(files), "texts": texts, "all": all}, seconds=PATIENCE)

    @staticmethod
    async def knows(top: str | Path, files: Iterable[str]) -> set[str] | None:
        """Which of these files the captain's own repository has, on any branch and at any time, whether it is open to somebody or not. None: it cannot be asked just now, or it is not there any more."""
        try: code, out, _ = await _git(top, "cat-file", "--batch-check=%(objectname) %(objecttype)", say="".join(f"{f}\n" for f in files).encode(), seconds=20)
        except (_Much, OSError): return None
        return None if code else {l.split()[0] for l in out.decode("utf-8", "replace").splitlines() if l.endswith(" blob")}

    async def write(self, b: Berth, what: bytes, *refs: str) -> dict[str, str]:
        """Commits that the ship has put together itself, in the words of git fast-import. They go into the ship's copy and nowhere else, over whatever stood at these refs before. Returns where these refs are then, and for each `ref^{tree}` its tree."""
        async with self._locks[b.slug]:
            code, _, err = await _hear(await _aboard(self._repo(b.slug), "/bin/sh", "-c", "git fast-import --quiet --done --force >/dev/null || { rm -f fast_import_crash_*; exit 1; }", write=True), what, seconds=PATIENCE)
            if code: raise _Refused("fast-import", err)
        said = (await self._ask(self._repo(b.slug), "rev-parse", *(x for r in refs for x in (r, f"{r}^{{tree}}")))).decode().split()
        return dict(zip((x for r in refs for x in (r, f"{r}^{{tree}}")), said))

    async def forget(self, b: Berth, *refs: str) -> None:
        for r in refs:
            with contextlib.suppress(NotNow): await self._ask(self._repo(b.slug), "update-ref", "-d", r, write=True)

    async def _abroad(self, b: Berth, *args: str, anybody: bool = False, seconds: float = IDLE) -> tuple[int, bytes, bytes]:
        """git on its way out of the ship: from nothing, with the captain's own settings for how to get to an address and how to be let in there. No question is asked, no hook runs, no other road is taken. `anybody`: without any of that, as a stranger comes."""
        said = [] if anybody else (await _git(b.top, "config", "-z", "--get-regexp", r"^(credential|http)\."))[1].split(b"\0")
        theirs = [(k, v if line else "true") for k, line, v in (os.fsdecode(x).partition("\n") for x in said if x)]
        env = {k: os.environ[k] for k in ABROAD if k in os.environ and not (anybody and k in ("GH_TOKEN", "GITHUB_TOKEN"))} | ALONE | ({"HOME": "/nonexistent"} if anybody else {}) | {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": WAYS, "GCM_INTERACTIVE": "never", "GIT_CEILING_DIRECTORIES": str(b.top.parent)} | _settings([*theirs, *STRICT.items()])
        try: return await _hear(await asyncio.create_subprocess_exec("git", "-C", str(b.top), *args, stdin=PIPE, stdout=PIPE, stderr=PIPE, env=env, start_new_session=True), seconds=seconds)
        except _Much: return 128, b"", b"nothing was heard for too long"

    async def outside(self, b: Berth, url: str, anybody: bool = False) -> str:
        """The commit at which `main` stands at this address, or "" if there is nothing in that repository yet. `anybody`: as somebody sees it whom nobody there knows."""
        code, out, err = await self._abroad(b, "ls-remote", "--", url, anybody=anybody)
        if code: raise _far("ls-remote", err)
        there = dict(line.split("\t", 1)[::-1] for line in out.decode("utf-8", "replace").splitlines() if "\t" in line); at = there.get("refs/heads/main", "")
        if there and not HEX.fullmatch(at): raise NotNow("There is something in that repository, but no branch called main, and that is the one the Life Boat goes to.")
        return at

    async def send(self, b: Berth, url: str, commit: str) -> None:
        """This commit, with everything that it stands on, becomes `main` at that address. Never with force: if something has come in there that is not in here, it is refused. And what counts is what stands there afterwards, whatever git has said."""
        code, out, err = await self._abroad(b, "push", "--porcelain", "--no-verify", "--no-signed", "--no-follow-tags", "--recurse-submodules=no", "--", url, f"{commit}:refs/heads/main", seconds=PATIENCE)
        if code and not re.search(rb"too long|hung up|reset", err): raise _far("push", out + err)          # "rejected" stands in the one, and why in the other
        if await self.outside(b, url) != commit: raise _far("push", out + err)

    # ---- http://git.ark -------------------------------------------------------------------------------
    def app(self, find: Callable[[str, str], tuple[Berth, str] | None], pushed: Callable[[str, str, str, str], Awaitable[None] | None], front: Callable[[str], str], waits: Callable[[str, str], dict[str, int]] = lambda who, slug: {}) -> web.Application:
        """The address the girls know. `find` says which project somebody means and what she may do there, `pushed` hears of every branch that has moved, `front` is what stands at the door, and `waits` which of her branches there somebody was asked to take already. The ship itself says who is asking (X-Visitor)."""
        from aiohttp import web

        def enter(request) -> tuple[str, Berth, str]:
            who, name = request.headers.get("X-Visitor", ""), request.match_info["slug"].removesuffix(".git").lower()          # she types the name as the captain writes it
            found = find(who, name) if WHO.fullmatch(who) and SLUG.fullmatch(name) else None
            if not found: raise web.HTTPNotFound(text=f"There is no project with that name here for you.\n\n{front(who)}")
            return who, *found

        def still(request, push: bool) -> Berth:
            """Asked twice, because she may have to wait for her turn: by then it can be closed to her, or another project can have that name."""
            _, b, right = enter(request)
            if push and right not in RIGHTS[1:]: raise web.HTTPForbidden(text=f"{LOOKING}\n")
            return b

        @contextlib.asynccontextmanager
        async def turn(who: str):
            """A few at a time, and nobody takes all the places."""
            async with contextlib.AsyncExitStack() as places:
                try:
                    async with asyncio.timeout(IDLE):
                        for s in (self._hers[who], self._places): await places.enter_async_context(s)
                except TimeoutError: raise web.HTTPServiceUnavailable(text="The harbour is busy just now. Try again in a moment.\n") from None
                yield

        async def door(request):
            text = front(request.headers.get("X-Visitor", ""))
            return web.Response(text=text, content_type="text/html" if text.lstrip().startswith("<") else "text/plain")

        async def lost(request): raise web.HTTPNotFound(text=f"Nothing is at that address. A project is at http://{request.host}/ and its name, with nothing before the name and nothing behind it.\n\n{front(request.headers.get('X-Visitor', ''))}")

        async def about(request):
            _, b, right = enter(request)
            return web.Response(text=f"{b.slug} is {'the Life Boat, from where things go out into the world' if b.own else 'a project of the captain\'s'}.\n\n    git clone http://{request.host}/{b.slug}\n\n{LOOKING if right not in RIGHTS[1:] else f'{b.branch} moves by pull request. Push your work to a branch that begins with your own name, then use pull_request.'}\n")

        async def refs(request):
            """The first question of every git: what is there?"""
            who, *_ = enter(request); service = request.query.get("service", "")
            if service not in ("git-upload-pack", "git-receive-pack"): raise web.HTTPForbidden(text="This is a place for git, and only its newer way of talking is understood.\n")
            still(request, push := service == "git-receive-pack")
            async with turn(who):
                b = still(request, push)
                await asyncio.wait([self._later(self.fresh(b))], timeout=IDLE); b = still(request, push)          # if a great deal is new it goes on without her, and she gets what is here. If it is still open to her by then
                try: code, out, err = await _hear(await _aboard(self._repo(b.slug), "git", service[4:], "--stateless-rpc", "--http-backend-info-refs", ".", env=_speaks(request)), seconds=IDLE)
                except _Much: code, out, err = 1, b"", b"too much"
            if code: log.warning("git does not say what there is in %s: %s", b.slug, err.decode("utf-8", "replace")[-500:]); raise web.HTTPServiceUnavailable(text="The project cannot be opened just now. Tell the captain.\n")
            return web.Response(body=out if out.startswith(b"000eversion 2") else _line(f"# service={service}\n".encode()) + b"0000" + out, headers=STALE | {"Content-Type": f"application/x-{service}-advertisement"})

        async def talk(request):
            """And the second: give me this, or take that."""
            who, *_ = enter(request); what = request.match_info["service"]
            if request.content_type != f"application/x-git-{what}-request": raise web.HTTPUnsupportedMediaType(text="This is a place for git.\n")
            still(request, push := what == "receive-pack")
            async with turn(who): b = still(request, push); return await (self._pushed(request, b, who, pushed, waits(who, b.slug)) if push else self._serve(request, b, what, _speaks(request)))

        @web.middleware
        async def plainly(request, handler):
            try: answer = await handler(request)
            except NotNow as e: answer = web.HTTPServiceUnavailable(text=f"{e}\n")
            except web.HTTPException as e: answer = e
            if _packed(request) and not request.content.is_eof():                  # aiohttp would unpack the rest of it for ten seconds more, and nobody else aboard would get a turn
                with contextlib.suppress(ConnectionError): await answer.prepare(request); await answer.write_eof()
                request.protocol.force_close()
            if isinstance(answer, web.HTTPException): raise answer
            return answer

        app = web.Application(middlewares=[plainly])
        app.router.add_get("/", door); app.router.add_get("/{slug:[^/]+}{_:/?}", about); app.router.add_get("/{slug:[^/]+}/info/refs", refs); app.router.add_post("/{slug:[^/]+}/git-{service:(?:upload|receive)-pack}", talk); app.router.add_get("/{all:.*}", lost)
        return app

    async def _pushed(self, request, b: Berth, who: str, pushed: Callable, waits: dict[str, int]) -> web.StreamResponse:
        """A push. The hooks decide (see the lower half), and what they have let in, they tell the ship on a line of its own."""
        repo, pushes, me = self._repo(b.slug), self._pushes[b.slug], object()
        async with self._locks[b.slug]:
            full = await self._full(b)
            if not full: r, w = os.pipe(); os.set_blocking(r, False); pushes.add(me)
        if full:
            from aiohttp import web
            with contextlib.suppress(TimeoutError): await asyncio.wait_for(_feed(request, None, MOST, []), PATIENCE)
            sentence = f"There is no room left for {b.slug} aboard. Deleting branches that you do not need any more makes some, an hour later: git push origin --delete {who}/old-branch"
            return web.Response(body=_sorry(sentence, True), headers=STALE | {"Content-Type": "application/x-git-receive-pack-result"})
        async def then() -> None:
            """She hears that it has worked after the ship has heard it."""
            pushes.discard(me); said = b""
            with contextlib.suppress(BlockingIOError):
                while piece := os.read(r, 1 << 16): said += piece
            for line in said.decode("utf-8", "replace").splitlines():
                _, tip, ref = line.split(" ", 2); name = ref.removeprefix("refs/heads/")
                if refused(ref, who, b.branch) or not HEX.fullmatch(tip): continue
                try:
                    if inspect.isawaitable(done := pushed(who, b.slug, name, tip if tip.strip("0") else "")): await done
                except Exception: log.exception("a push was not passed on")
        try: return await self._serve(request, b, "receive-pack", {"ARK_WHO": who, "ARK_BRANCH": b.branch, "ARK_SLUG": b.slug, "ARK_WAITS": json.dumps(waits), "ARK_TOLD": str(w)}, w, then)
        finally: pushes.discard(me); os.close(r)

    async def _serve(self, request, b: Berth, what: str, env: dict[str, str], told: int | None = None, then: Callable[[], Awaitable[None]] | None = None) -> web.StreamResponse:
        """One question to git and its answer, both as they come. Neither ever lies in the ship's memory as a whole."""
        from aiohttp import web
        push, sent, gone, wrong, kind = what == "receive-pack", None, False, [], STALE | {"Content-Type": f"application/x-git-{what}-result"}
        try: p = await _aboard(self._repo(b.slug), "git", what, "--stateless-rpc", ".", write=push, env=env, fds=(told,) if told is not None else (), stderr=QUIET)
        finally:
            if told is not None: os.close(told)
        feed = asyncio.ensure_future(_feed(request, p, MOST if push else QUESTION, wrong))
        try:
            async with asyncio.timeout(PATIENCE):
                while piece := await p.stdout.read(boxd.PIECE):
                    if wrong or gone: continue
                    try:
                        if not sent: sent = web.StreamResponse(headers=kind); await sent.prepare(request)
                        await asyncio.wait_for(sent.write(piece), IDLE)
                    except (ConnectionError, TimeoutError): gone = True; push or _kill(p)         # nobody listens any more. What she has pushed counts all the same
                if (code := await p.wait()) < 0 or code > (0 if push else 128): wrong.append("git aboard did not manage that. Try again, and if it stays like this, tell the captain.")
                if then: await then()                                               # before she has said her last word: she could keep that to herself, and the branch has moved already
                await feed
        except TimeoutError: wrong.append("That took too long, so the ship has let go of it. Smaller steps help.")
        finally: feed.cancel(); await _end(p)
        if then: await then()                                                       # once more, in case the time was up in between
        if push: self._later(self._tidy(self._repo(b.slug)))
        if not sent: return web.Response(body=_sorry(wrong[0], push) if wrong else b"", headers=kind)
        if (wrong or gone) and request.transport: request.transport.abort()           # an answer that has broken off must not look like a whole one: git would wait for the rest of it for ever
        return sent


STALE = {"Cache-Control": "no-cache, max-age=0, must-revalidate", "Pragma": "no-cache", "Expires": "Fri, 01 Jan 1980 00:00:00 GMT"}


def _packed(request) -> bool: return "Content-Encoding" in request.headers


async def _feed(request, p: asyncio.subprocess.Process | None, most: int, wrong: list[str]) -> None:
    """What she sends goes into the box as it comes. If something is wrong with it, first the ship knows why and then git hears no more: half a parcel it refuses by itself, and what it has whole it finishes. Nobody ends it in the middle, or she could choose the moment.
    Whatever is not wanted any more is read all the same, because her own git only listens when it has said everything."""
    size, wanted = 0, p is not None
    def no(why: str) -> None:
        wrong.append(why); p and p.stdin.close()
    while size < (most if _packed(request) else 10 * most):                            # git packs small questions, never big ones
        try: piece = await asyncio.wait_for(request.content.readany(), IDLE)
        except TimeoutError: return no(f"Nothing came for {IDLE} seconds, so the line was closed. Try again.")
        except Exception as e: log.debug("a line broke: %s", type(e).__name__); return no("What came was damaged on its way. Try again.")
        if not piece: break
        size += len(piece)
        if size > most and not wrong: no(f"That is more than {most >> 20} MB at once. Big files do not belong into git, and what is left can come in several steps.")
        if wrong or not wanted: await asyncio.sleep(0); continue                       # a packed body that swells always has more at hand, and the rest of the ship wants its turn
        try: p.stdin.write(piece); await p.stdin.drain()
        except OSError: wanted = False
    if p and not wrong: p.stdin.close()


def _speaks(request) -> dict[str, str]:
    """Which of git's ways of talking she would like."""
    return {"GIT_PROTOCOL": v} if re.fullmatch(r"[a-z0-9=:.-]{1,100}", v := request.headers.get("Git-Protocol", "")) else {}


def _line(data: bytes) -> bytes: return b"%04x" % (len(data) + 4) + data


def _sorry(sentence: str, push: bool) -> bytes:
    """A refusal in git's own language, so that her git can show it to her."""
    return _line(b"\2" + sentence.encode() + b"\n") + _line(b"\1" + _line(b"unpack refused\n") + b"0000") + b"0000" if push else _line(b"ERR " + sentence.encode())


# ---- inside the box -------------------------------------------------------------------------------
# This half goes in alone, so it knows nothing of what stands above. The ship knows both.

HEX = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
NONE = "000000"                         # the mode of a file that is not there
EMPTY = {"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391", "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813"}          # what git calls a file with nothing in it, in both of its ways of counting
COMMITS, FILES, DIFF = 100, 400, 300_000                    # what is shown of a pull request at most
HUGE = 20_000, 1 << 30                  # files and bytes: more than that is not taken in
BRANCHES = 200                          # of one girl in one project
LARGE = 1 << 20                         # bytes of something that comes along and is not in the list of files
FILE, SWELL, LEAVES = 100 << 20, 2 << 30, 100_000           # one file, a whole push when it is unpacked, and how many more files than the captain's project a branch may have
HEAVY, READS = 50 << 20, 4 << 20        # bytes: a file that is too heavy to go out is not even opened, and so many letters of what goes out are handed on, to be compared with what was said aboard
TEXTS, OLDER = 32 << 20, 200_000        # letters of a project in which such words are looked for, and among how many files, as they are now and as they were before
GOOD = re.compile(r"\w[\w.+@=-]*(?:/[\w.+@=-]+)+")          # the captain may paste such a name into a terminal
TURNED = re.compile("[\u202a-\u202e\u2066-\u2069]")
HIDDEN = re.compile("[\0-\x1f\x7f-\x9f\xad\u061c\u200b\u200e\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0000-\U000e0fff]")

SEEN = re.compile(rb"\x89PNG|\xff\xd8\xff|GIF8|BM|\x00\x00\x01\x00|RIFF.{4}(?:WEBP|WAVE|AVI )|.{4}ftyp|ID3|\xff[\xf1-\xf3\xf9-\xfb]|OggS|fLaC|MThd|\x1aE\xdf\xa3|wOF[F2]|\x00\x01\x00\x00|OTTO|true\x00|ttcf|glTF", re.S)          # how pictures, sounds, films, letters and shapes begin: somebody can look at them, or listen
PLACE = re.compile(rb"\x88\x25\x00\x04\x00\x00\x00\x01|\x25\x88\x04\x00\x01\x00\x00\x00|\xa9xyz|quicktime\.location|GPSL(?:at|ong)itude")          # what a camera writes into a photograph or a film when it knows where it was taken

STIRS = [(re.compile(rf"(?:.*/)?(?:{names})", re.I | re.S), why) for names, why in (
    (r"\.husky/.+|\.?git-?hooks/.+|hooks/(?:pre|post|commit|prepare|update|applypatch|fsmonitor)[\w-]*|\.?lefthook(?:-local)?\.(?:ya?ml|toml|json)|\.lefthook/.+|\.pre-commit-config\.ya?ml|\.overcommit\.yml", "git may run it by itself, at a commit or a merge"),
    (r"\.gitattributes", "tells git what to do with files: filters, merges, what is shown in a diff"),
    (r"\.gitmodules", "brings in another repository"),
    (r"[\w.-]*gitconfig[\w.-]*|git/config|\.lfsconfig", "steers git"),
    (r"(?-i:HEAD)", "can make git take the folder around it for a repository of its own, with settings that start programs"),
    (r"(?:\.|dot_)?(?:bashrc|bash_profile|bash_login|bash_aliases|profile|zshrc|zshenv|zprofile|zlogin|xinitrc|xprofile|xsession)|config\.fish", "a shell runs it every time it starts, if it is where the shell looks"),
    (r"\.envrc", "direnv runs it when you enter the folder"),
    (r"\.vscode/(?:tasks|settings|launch|extensions|mcp)\.json|.+\.code-workspace", "steers VS Code, which can start programs from it"),
    (r"\.idea/.+|\.zed/.+|\.devcontainer(?:/.+|\.json)|\.exrc|\.n?vimrc|\.nvim\.lua|\.dir-locals\.el|.+\.sublime-project", "steers an editor, which can start programs from it"),
    (r"(?:claude|agents?|gemini|qwen|skill)(?:\.local)?\.md|\.(?:claude|codex|cursor|gemini|agents?|aider|kiro|windsurf)/.+|\.cursorrules|\.windsurfrules|copilot-instructions\.md|\.mcp\.json|\.aider\.conf\.yml", "an assistant such as Claude Code takes it as instructions"),
    (r"\.github/(?:workflows|actions)/.+|\.(?:gitea|forgejo)/workflows/.+|\.gitlab-ci\.yml|\.circleci/.+|\.travis\.yml|azure-pipelines\.yml|jenkinsfile", "runs on a server after your next push"),
    (r"conftest\.py", "pytest runs it by itself"),
    (r"sitecustomize\.py|usercustomize\.py|.+\.pth", "Python runs it every time it starts"),
    (r"setup\.py|setup\.cfg|pyproject\.toml|noxfile\.py|tox\.ini|composer\.json", "decides what runs when the project is installed or tested"),
    (r"(?:gnu)?makefile(?:\.(?:am|in|inc))?|.+\.mk|\.?justfile|taskfile\.ya?ml|cmakelists\.txt|.+\.cmake|meson\.build|configure(?:\.ac)?|rakefile|gemfile|gradlew(?:\.bat)?|gradle/wrapper/.+|.+\.gradle(?:\.kts)?|pom\.xml|mvnw(?:\.cmd)?|\.mvn/.+|build\.(?:xml|sbt|zig)|binding\.gyp|sconstruct|sconscript|wscript|(?-i:BUILD|WORKSPACE|MODULE|BUCK)|.+\.(?:bzl|bazel)|\.bazelrc|gulpfile\..+|gruntfile\..+|[\w-]+\.config\.[cm]?[jt]s", "runs when the project is built"),
    (r"build\.rs|\.cargo/config(?:\.toml)?", "cargo runs it while it builds"),
    (r"\.npmrc|\.yarnrc(?:\.yml)?|\.pnpmfile\.c?js|bunfig\.toml", "steers how packages are installed"),
    (r"\.gdbinit|\.lldbinit|\.pdbrc", "a debugger runs it when it starts in that folder"),
    (r"dockerfile(?:\..+)?|(?:docker-)?compose(?:\..+)?\.ya?ml|vagrantfile", "says what runs in a container"),
)]


class _No(Exception):
    """A word for the ship: why there is no answer."""


def _ask(*args: str, say: bytes = b"", fine: tuple[int, ...] = (0,), most: int = 48 << 20, **env: str) -> bytes:
    """What git says, to its end or until it is too much."""
    fd = os.memfd_create("say"); os.write(fd, say); os.lseek(fd, 0, os.SEEK_SET)
    p = subprocess.Popen(["git", *args], stdin=fd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=os.environ | env); os.close(fd)
    out = p.stdout.read(most + 1)
    if len(out) > most: p.kill(); raise _No("much")
    if p.wait() not in fine: raise _No("much")
    return out


def _text(b: bytes) -> str: return b.decode("utf-8", "replace")


def _shown(b: bytes) -> str:
    """A name or a title: one line, and nothing in it that hides, turns the letters around or speaks to a terminal."""
    return HIDDEN.sub("\ufffd", _text(b))


def _commit(name: str) -> str:
    if not (at := _ask("rev-parse", "-q", "--verify", f"{name}^{{commit}}", fine=(0, 1, 128)).decode().strip()): raise _No("gone")
    return at


def _nothing() -> str: return _ask("hash-object", "-t", "tree", "--stdin").decode().strip()


def _in(old: str, new: str) -> bool: return _ask("rev-list", "-n", "1", old, "--not", new) == b""


def _differ(old: str, new: str, *how: str, only: Iterable[str] = ()) -> list[dict]:
    """The files that are not the same, each with the lines that come and go, in the order in which git shows them. `only`: in these folders."""
    words = _ask("diff-tree", "-r", "-z", "--raw", "--numstat", *how, old, new, "--", *(f":(literal){at}" for at in only)).split(b"\0"); out, i = [], 0
    while words[i].startswith(b":"):
        was, now, a, b, kind = words[i][1:].decode().split(); two = kind[0] in "RC"
        out.append({"kind": kind[0], "was": words[i + 1], "path": words[i + 1 + two], "modes": (was, now), "blobs": (a, b)}); i += 2 + two
    for f in out:
        plus, minus, name = words[i].split(b"\t", 2); i += 1 if name else 3
        f |= {"plus": int(plus) if plus.isdigit() else 0, "minus": int(minus) if minus.isdigit() else 0, "binary": plus == b"-"}
    return out


def _blobs(ids: list[str], most: int = 1 << 20) -> dict[str, bytes]:
    """What is in a few small files."""
    sizes = [l.split() for l in _ask("cat-file", "--batch-check", say="".join(f"{i}\n" for i in ids[:1000]).encode()).splitlines()]
    want = [s[0].decode() for s in sizes if len(s) == 3 and s[1] == b"blob" and int(s[2]) <= most]
    rest, out = _ask("cat-file", "--batch", say="".join(f"{w}\n" for w in want).encode()), {}
    while rest: head, _, rest = rest.partition(b"\n"); id, _, size = head.split(); out[id.decode()] = rest[:int(size)]; rest = rest[int(size) + 1:]
    return out


def _package(old: bytes, new: bytes) -> str:
    """package.json: what npm would run or bring now, and did not before."""
    def read(text: bytes) -> tuple[dict, dict]:
        d = json.loads(text or b"{}"); return dict(d.get("scripts") or {}), {k: v for part in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies") for k, v in dict(d.get(part) or {}).items()}
    try: (was, had), (now, has) = read(old), read(new)
    except (ValueError, TypeError, AttributeError, RecursionError): return "says what npm runs, and it cannot be read here"
    scripts, packages = [k for k, v in now.items() if was.get(k) != v], [k for k, v in has.items() if had.get(k) != v]
    some = lambda names: ", ".join(str(n)[:60] for n in names[:6]) + (f" and {len(names) - 6} more" if len(names) > 6 else "")
    return "; ".join(filter(None, (scripts and f"changes what npm runs: {some(scripts)}", packages and f"npm would install other packages: {some(packages)}")))


def _stirs(files: list[dict]) -> list[dict]:
    """What in it runs by itself, or tells a program what to do."""
    npm = lambda f: f["path"].rpartition(b"/")[2].lower() == b"package.json"
    ids = [b for f in files if f["modes"][1] == "120000" or npm(f) for b in f["blobs"] if b.strip("0")]; blobs, out = _blobs(ids) if ids else {}, []
    for f in files:
        (was, now), path, new = f["modes"], _text(f["path"]), blobs.get(f["blobs"][1], b"?")
        if now == NONE: continue
        why = [w for names, w in STIRS if names.fullmatch(path) or now == "120000" and any(names.fullmatch(f"{path}/{x}") for x in ("x", "config", "pre-commit", "tasks.json", "workflows/x"))][:1]          # a link can stand for a whole folder
        if npm(f) and now != "120000": why = [_package(blobs.get(f["blobs"][0], b""), new)]
        if now == "160000": why = ["another repository in this place"]
        if now == "120000":
            to = _text(new); leads = to.startswith("/") or os.path.normpath(os.path.join(os.path.dirname(path), to)).split("/")[0] in ("..", ".git"); winds = ".." in to.lstrip("./").split("/")          # up again after going down: with another link on its way that can end anywhere
            why = [f"a link that {'leads' if leads else 'may lead'} out of the project, to {_shown(new)[:200]}"] if leads or winds else why
        if now == "100755" and was != now: why.append("can be started like a program now")
        if why := "; ".join(filter(None, why)): out.append({"path": _shown(f["path"]), "why": why})
    return out[:FILES]


def _patch(files: list[dict], old: str, new: str, *how: str) -> tuple[str, list[str]]:
    """The diff in whole files, as many as fit, so the longest stay out. And the names of those with letters in them that turn the reading direction around."""
    p = subprocess.Popen(["git", "diff-tree", "-r", "-p", "--no-color", "--no-ext-diff", "--no-textconv", *how, old, new], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    sizes, parts, at, twice, read = [0] * len(files), [b""] * len(files), -1, False, 0
    for line in p.stdout:
        if line.startswith(b"diff --git "):
            if twice: twice = False                             # a file that becomes a link is shown as one that goes and one that comes
            else: at += 1; twice = files[at]["kind"] == "T"
        read += len(line); sizes[at] += len(line) if read < 64 << 20 else DIFF
        if sizes[at] <= DIFF: parts[at] += line
        if read >= 64 << 20: break                              # nobody reads as far as that
    p.kill(); room, shown = DIFF, set()
    for n in sorted(range(len(files[:FILES])), key=lambda n: sizes[n]):
        if 0 < sizes[n] <= room: room -= sizes[n]; shown.add(n)
    out = [_text(parts[n]) for n in sorted(shown)] + [f"Left out here, because it is long: {_shown(f['path'])} (+{f['plus']} -{f['minus']}{', taken away' if f['modes'][1] == NONE else ''})\n" for n, f in enumerate(files[:FILES]) if n not in shown]
    return "".join(out) + (f"Left out here, because there are so many: {len(files) - FILES} more files\n" if len(files) > FILES else ""), [_shown(files[n]["path"]) for n in sorted(shown) if TURNED.search(_text(parts[n]))]


def _merged(was: str, tip: str) -> tuple[str, list[str] | None]:
    """What comes of the two together: a tree, or the files that do not fit. The captain's own attributes count, not the ones that would come in with it."""
    p = subprocess.run(["git", "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", was, tip], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=os.environ | {"GIT_ATTR_SOURCE": was})
    if p.returncode not in (0, 1): raise _No("much")
    tree, *names = p.stdout.split(b"\0")
    return tree.decode(), list(dict.fromkeys(_shown(n) for n in names if n)) if p.returncode else None


def _passing(old: str, tip: str, end: str) -> list[dict]:
    """What is large and is not there any more at the end. No list of files knows of it, and yet it comes along with the commits and stays in the history for good. With thousands of commits nobody looks through them all: that would take as long as everything else together."""
    try:
        all = dict(l.partition(b" ")[::2] for l in _ask("rev-list", "--objects", tip, "--not", old).splitlines()); rows = [l.split() for l in _ask("cat-file", "--batch-check", say=b"".join(i + b"\n" for i in all)).splitlines()]
        big = {r[0]: int(r[2]) for r in rows if r[1] == b"blob" and int(r[2]) >= LARGE}; there = set(_ask("ls-tree", "-r", "--format=%(objectname)", end).split()) if big else set()
    except _No: return []                                       # so many that nobody counts them
    return [{"path": _shown(all[i]), "size": n} for i, n in sorted(big.items(), key=lambda x: -x[1]) if i not in there][:20]


def compare(job: dict) -> dict:
    """Everything that is worth knowing about a branch before it is taken in."""
    base, name, os.environ["GIT_ATTR_SOURCE"] = _commit(f"refs/heads/{job['branch']}"), str(job["tip"]), (nothing := _nothing())           # whoever writes "* -diff" into .gitattributes hides nothing by it
    try: tip = _commit(f"refs/heads/{name}")
    except _No:
        if not re.fullmatch(r"[0-9a-f]{7,64}", name): raise
        tip = _commit(name)
    old = _commit(str(job.get("since") or base)); ids = _ask("rev-list", "--topo-order", "--reverse", f"{old}..{tip}").decode().split()
    words = _ask("log", "--no-walk=unsorted", "--stdin", "-z", "--format=%H%x00%an%x00%at%x00%s%x00%b", say="".join(f"{i}\n" for i in ids[:COMMITS]).encode()).split(b"\0") if ids else []
    commits = [{"id": i.decode(), "who": _shown(w)[:200], "when": int(t or 0), "title": _shown(s)[:300], "text": "\n".join(map(_shown, b.strip().expandtabs(4).splitlines()))[:4000]} for i, w, t, s, b in zip(*[iter(words)] * 5)]
    def meet(was: str) -> tuple[str, str, list[str] | None]: return (fork := _ask("merge-base", was, tip, fine=(0, 1)).decode().strip()), *(("", []) if not fork else ("", None) if fork == was else _merged(was, tip))
    fork, tree, collides = meet(base); root, both, clash = meet(old) if old != base else (fork, tree, collides)
    (start, end), how = (old, both) if both and clash is None else (root or nothing, tip), ("-M", "-l400")          # what taking it in would do to the captain's branch. Two histories can have more than one place in common, and seen from only one of them a change stays hidden
    files = _differ(start, end, *how); diff, turned = _patch(files, start, end, *how)
    stirs = _stirs(files) + [{"path": n, "why": "has hidden letters in it that turn the reading direction around, so it may do something else than it seems to say"} for n in turned]
    odd = [f["blobs"][1] for f in files[:FILES] if f["binary"]]; sizes = {s[0].decode(): int(s[2]) for s in map(bytes.split, _ask("cat-file", "--batch-check", say="".join(f"{i}\n" for i in odd).encode()).splitlines()) if len(s) == 3} if odd else {}          # lines say nothing about a file without any, and it may have a hundred megabytes
    kind = lambda f: "module" if "160000" in f["modes"] else "link" if "120000" in f["modes"] else "binary" if f["binary"] else "text"
    hollow = lambda f: f["modes"][0].startswith("100") and f["blobs"][0] not in EMPTY and (f["modes"][1] in ("120000", "160000") or f["modes"][1] != NONE and f["blobs"][1] in EMPTY)          # emptied, or a link now: as gone as if it had been taken away
    return {"base": base, "tip": tip, "commits": commits, "more": len(ids) - len(commits), "rest": ids[COMMITS:], "plus": sum(f["plus"] for f in files), "minus": sum(f["minus"] for f in files), "diff": diff, "stirs": stirs,
            "whole": len(files), "goes": sum(f["modes"][1] == NONE or hollow(f) for f in files),
            "files": [{"path": _shown(f["path"]), "was": _shown(f["was"]) if f["was"] != f["path"] else "", "plus": f["plus"], "minus": f["minus"], "kind": kind(f), "gone": f["modes"][1] == NONE, "hollow": hollow(f), "size": sizes.get(f["blobs"][1], 0), "mode_changed": {"100644", "100755"} == set(f["modes"])} for f in files[:FILES]],
            "fits": bool(fork) and collides is None, "collides": collides or [], "behind": int(_ask("rev-list", "--count", f"{tip}..{base}")), "in_already": _in(tip, base) or tree == _ask("rev-parse", f"{base}^{{tree}}").decode().strip(), "passing": _passing(old, tip, end) if 0 < len(ids) <= 5000 else []}


def merge(job: dict) -> dict:
    """What the captain's branch would be, and a pack of everything that is new to it. Nothing is changed here either: new trees lie in the box and go with it."""
    was, tip = _commit(job["was"]), _commit(job["tip"]); how, to = "forward", tip
    if _in(tip, was): raise _No("already")
    if not _in(was, tip):
        if not _ask("merge-base", was, tip, fine=(0, 1)): raise _No("apart")
        tree, collides = _merged(was, tip)
        if collides is not None: return {"collides": collides}
        if tree == _ask("rev-parse", f"{was}^{{tree}}").decode().strip(): raise _No("already")
        if not job["name"]: raise _No("nameless")
        how, to = "merge", _ask("commit-tree", tree, "-p", was, "-p", tip, "-F", "-", say=job["words"].replace("\0", "").encode("utf-8", "replace") + b"\n", **job["name"]).decode().strip()
    files = _differ(was, to, "--no-renames"); ids = "".join(f"{f['blobs'][1]}\n" for f in files if f["modes"][1] not in (NONE, "160000"))
    size = sum(map(int, _ask("cat-file", "--batch-check=%(objectsize)", say=ids.encode()).split()))
    if len(files) > HUGE[0] or size > HUGE[1]: raise _No("much")
    if any(f["path"] == b".gitmodules" or f["modes"][1] == "160000" for f in files): _modules(to)
    pack({"was": was, "tip": to})
    return {"how": how, "commit": to, "files": len(files), "bytes": size}


def _each(ids: list[str]):
    """What is in all these files, one after the other, because together they may not fit in here."""
    fd = os.memfd_create("say"); os.write(fd, "".join(f"{i}\n" for i in ids).encode()); os.lseek(fd, 0, os.SEEK_SET)
    p = subprocess.Popen(["git", "cat-file", "--batch"], stdin=fd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); os.close(fd)
    for _ in ids:
        if len(head := p.stdout.readline().split()) != 3: raise _No("gone")
        yield p.stdout.read(int(head[2])); p.stdout.read(1)
    p.wait()


def cargo(job: dict) -> dict:
    """What would come into the ship's own repository, or go out of it, file by file. Whose it is and whether it may, the ship decides (customs.py). Here is only said what is there."""
    base, os.environ["GIT_ATTR_SOURCE"] = _commit(f"refs/heads/{job['branch']}"), (nothing := _nothing())
    old, new = _commit(job["since"]) if job["since"] else nothing, base
    if job["tip"]:
        old, new = base, (tip := _commit(job["tip"]))
        if not _in(base, tip):
            if not _ask("merge-base", base, tip, fine=(0, 1)): raise _No("apart")
            new, collides = _merged(base, tip)
            if collides is not None: return {"collides": collides}
    files = _differ(old, new, "--no-renames", only=job["only"]); comes = sorted({f["blobs"][1] for f in files if f["modes"][1] not in (NONE, "160000", "120000")})
    if len(files) > HUGE[0]: raise _No("much")
    size = dict(zip(comes, map(int, _ask("cat-file", "--batch-check=%(objectsize)", say="".join(f"{i}\n" for i in comes).encode()).split())))
    names, key, here, room = sorted({unicodedata.normalize("NFC", n) for n in job["names"] if n}, key=len, reverse=True), re.compile(job["secret"].encode()), {}, [READS, READS]
    said = re.compile("|".join(re.escape(n) if JOINED.search(n) else rf"(?<![^\W_]){re.escape(n)}(?![^\W_])" for n in names), re.I) if names else None
    raw = re.compile(rb"(?<![0-9A-Za-z])(?:" + b"|".join(re.escape(n.encode(how)) for n in names if len(n) > 3 for how in ("utf-8", "utf-16-le")) + rb")(?![0-9A-Za-z])", re.I) if any(len(n) > 3 for n in names) else None          # three letters stand somewhere in every picture
    known = {n.lower(): n for n in names}; first = {f["blobs"][1] for f in files if OWN.fullmatch(_text(f["path"]).rpartition("/")[2])}; light = sorted((i for i in comes if size[i] <= HEAVY), key=size.get)          # what a licence says has to be known, however much there is to read besides. So those have a room of their own, and one that is very long takes nothing from the rest
    def look(data: bytes) -> dict:
        """One file, or something that is packed into one."""
        plain = legible(data); text = unicodedata.normalize("NFC", _text(data)) if plain else written(data) or None; more = b"" if text else notes(data)
        hits = [m.group() for t in views(text) for m in said.finditer(t)] if text and said else [m.group().decode("utf-16-le" if b"\0" in m.group() else "utf-8", "replace") for d in (data, more) for m in raw.finditer(d)] if raw and text is None else []
        return {"kind": "text" if plain else "seen" if SEEN.match(data) else "shut", "also": git_name(data, "sha256"), "key": bool(key.search(data)), "place": not plain and any(PLACE.search(d) for d in (data, more)), "text": text, "common": everybodys(data, text), "named": {known.get(n.lower(), n) for n in hits}}
    for i, data in zip(light, _each(light)):
        it = here[i] = look(data); it["holds"] = holds = [look(x) | {"blob": git_name(x), "size": len(x)} for x in unpacked(data)] if it["kind"] == "text" else []
        for x in holds: it["key"] |= x["key"]; it["place"] |= x["place"]; it["named"] |= x["named"]
        for x in (it, *holds):
            x["named"] = sorted(x["named"])
            if x["text"]:
                room[i in first] -= len(x["text"])
                if room[i in first] < 0: x["text"] = None
    out = []
    for f in files:
        (was, now), (gone, blob), path = f["modes"], f["blobs"], unicodedata.normalize("NFC", _text(f["path"]))
        it = {"path": path, "odd": _shown(f["path"]) != path or "\ufffd" in path, "mode": now, "blob": blob if now != NONE else "", "old": gone if was != NONE else "", "size": size.get(blob, 0)}
        out.append(it | ({"kind": "gone"} if now == NONE else {"kind": "link"} if now == "120000" else {"kind": "module"} if now == "160000" else here.get(blob, {"kind": "heavy"})) | {"named": sorted({*here.get(blob, {}).get("named", ()), *({known.get(m.group().lower(), m.group()) for m in said.finditer(path)} if said and now != NONE else ())})})
    return {"base": base, "files": out}


def pieces(job: dict) -> dict:
    """What lies in the ship's own repository: every piece has a folder of its own in one of these, with a card in it. And how the same looks at another commit, if that one is a part of it. `been`: it is not there now, but it was once, and stands in its history."""
    here, since = _commit(job["commit"] or f"refs/heads/{job['branch']}"), str(job["since"])
    def held(at: str) -> dict:
        out, papers = {}, {}
        for head, _, path in (r.partition(b"\t") for r in _ask("ls-tree", "-r", "-t", "-l", "-z", at, "--", *job["folders"]).split(b"\0") if r):
            _, kind, id, size = head.decode().split(); steps = _text(path).split("/", 2); where = "/".join(steps[:2])
            if kind == "tree" and len(steps) == 2: out[where] = {"tree": id, "files": 0, "bytes": 0, "cover": "", "card": "", "read": ""}
            elif kind == "blob" and len(steps) == 3:
                it, name = out[where], steps[2]; it["files"] += 1; it["bytes"] += int(size)
                if name in ("card.json", "README.md"): papers[where, "card" if name == "card.json" else "read"] = id
                elif not it["cover"] and re.fullmatch(r"cover\.(?:jpe?g|png|webp|gif|avif|svg)", name, re.I): it["cover"] = name
        ids = sorted(set(papers.values())); texts = {k: v for n in range(0, len(ids), 1000) for k, v in _blobs(ids[n:n + 1000], 64 << 10).items()}
        for (where, what), id in papers.items(): out[where][what] = unicodedata.normalize("NFC", _text(texts.get(id, b"")))[:8000 if what == "read" else None]
        return out
    try: part = not since or _in(_commit(since), here)
    except _No: part = False
    lies, there = held(here), held(since) if since and part else {}; names = job["folders"] if job["ever"] else [at for at in lies if at not in there]
    been = {"/".join(n[:2]) for n in (_text(x).split("/", 2) for x in _ask("log", "-m", "--format=", "--name-only", "--no-renames", "-z", since, "--", *names).split(b"\0")) if len(n) == 3} if since and part and names else set()
    return {"tip": here, "been": sorted(been), "front": _text(_ask("cat-file", "blob", f"{here}:README.md", fine=(0, 128))), "pieces": {at: x | {"been": at in been} for at, x in lies.items()}, "outside": there, "part": part}


def alike(job: dict) -> dict:
    """What of these the captain's branch knows, see Harbour.alike. git names what is new first."""
    want, same, like, here = {f.encode() for f in job["files"]}, set(), {}, {}; which = "--branches" if job["all"] else _commit(f"refs/heads/{job['branch']}")
    hers = {b: set().union(*map(sevens, views(t))) for b, t in job["texts"].items()}; every, room = set().union(*hers.values()), TEXTS
    p = subprocess.Popen(["git", "rev-list", "--objects", which], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for id, _, path in (l.rstrip(b"\n").partition(b" ") for l in p.stdout):
        if id in want: same.add(id.decode())
        if every and path and len(here) < OLDER: here.setdefault(id.decode(), _text(path))
    if p.wait(): raise _No("much")
    sizes = (l.split() for l in _ask("cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)", say="".join(f"{id}\n" for id in here).encode(), most=64 << 20).decode().splitlines())
    light = [id for id, kind, size in sizes if kind == "blob" and 40 < int(size) <= (HEAVY if os.path.splitext(here[id])[1].lower() in LONG else LARGE)]
    for id, data in zip(light, _each(light)):
        if not (text := reads(here[id], data)): continue
        if (room := room - len(text[1])) < 0: break
        for b, some in shared(*text, hers, every).items(): like.setdefault(b, {})[id] = some
    return {"same": sorted(same), "like": {b: [[[id, here[id], list(prints(views(job["texts"][b]), some)) if job["all"] else []] for id, some in at.items()], there(views(job["texts"][b]), set().union(*at.values()))] for b, at in like.items()}}


def _modules(commit: str) -> None:
    """As soon as there is another repository in a project git looks into .gitmodules at every other step, and if a word in it is wrong it does nothing at all any more, not even undo."""
    os.mkdir("/tmp/bare"); there = {"GIT_WORK_TREE": "/tmp/bare", "GIT_INDEX_FILE": "/tmp/index"}; _ask("read-tree", commit, **there); _ask("checkout-index", ".gitmodules", fine=(0, 1), **there)          # as a file, because git is less strict with one that it only finds in a commit
    try: _ask("status", "--porcelain", "-uno", most=1 << 28, **there)
    except _No: raise _No("modules") from None


def pack(job: dict) -> dict:
    """One commit with everything behind it that the captain does not have."""
    with open("/out/pack", "xb") as f: subprocess.run(["git", "pack-objects", "--revs", "--stdout", "-q", "--delta-base-offset"], input=f"{_commit(job['tip'])}\n{f'^{job["was"]}' if job['was'] else ''}\n".encode(), stdout=f, check=True)
    return {}


def refused(ref: str, who: str, branch: str) -> str:
    """Why nothing may be pushed under this name, or nothing."""
    name = ref.removeprefix("refs/heads/"); first, _, rest = name.partition("/")
    if name == ref: return "Only branches can be pushed here, no tags and nothing else."
    if name == branch: return f"{branch} moves by pull request, and not by a push. Push yours under your own name: git push origin HEAD:{who}/a-short-name"
    if first != who or not rest: return f"Your branches begin with your own name, and {name} does not. This works: git push origin HEAD:{who}/a-short-name"
    if not GOOD.fullmatch(name) or len(name) > 120: return "The name of a branch may have letters, digits and - _ . in it, and not more than 120 of them."
    return ""


def _heavy(tips: list[str], branch: str) -> str:
    """Why it is too much, although the parcel is small, or nothing. Two megabytes of zeros can be two gigabytes, and ten folders in one another ten billion files."""
    needed = _ask("rev-list", "--objects", *tips, "--not", "--all", most=256 << 20)
    spare = {l.split()[1] for f in glob(f"{os.environ.get('GIT_QUARANTINE_PATH')}/pack/*.idx") for l in _ask("show-index", say=open(f, "rb").read(), most=256 << 20).splitlines()} - {l.partition(b" ")[0] for l in needed.splitlines()}
    if spare and b" missing\n" in _ask("cat-file", "--batch-check", say=b"\n".join(spare) + b"\n", most=256 << 20, GIT_OBJECT_DIRECTORY="/repo/objects", GIT_ALTERNATE_OBJECT_DIRECTORIES=""): return "There are things in it that no branch needs. An ordinary git push does not send such things."
    new = [l.partition(b" ")[::2] for l in _ask("cat-file", "--batch-check=%(objectsize) %(rest)", say=needed, most=256 << 20).splitlines()]
    if big := next(((name, int(size)) for size, name in new if int(size) > FILE), None): return f"{_text(big[0]) or 'Something in it'} has {big[1] >> 20} MB. A single file may have {FILE >> 20} MB here."
    if sum(int(size) for size, _ in new) > SWELL: return f"Unpacked, that is more than {SWELL >> 30} GB. What is left can come in several steps."
    for tip in tips:
        try: _ask("ls-tree", "-r", "--format=x", tip, most=2 * LEAVES)
        except _No:
            try: _ask("ls-tree", "-r", "--format=x", tip, most=2 * LEAVES + len(_ask("ls-tree", "-r", "--format=x", f"refs/heads/{branch}", most=1 << 28)))
            except _No: return "There are far more files in it than in the project itself."
    try: _ask("log", "--format=", "--name-only", "--no-renames", "--diff-merges=first-parent", *tips, "--not", "--all", most=64 << 20)          # and on the way there: whoever asks for the history gets them all
    except _No: return "Its commits change far more files than there are in the project itself."
    return ""


def pre_receive() -> None:
    """git asks here before anything of a push is kept. Whatever is printed, she reads after `remote:`."""
    who, branch, rows = os.environ["ARK_WHO"], os.environ["ARK_BRANCH"], []
    for line in sys.stdin.buffer:
        rows.append(_text(line).rstrip("\n").split(" ", 2))
        if len(rows) > 50: sys.exit("Those are a lot of branches at once. Push the ones that matter, one after the other.")
    if any(len(r) < 3 or not HEX.fullmatch(r[0]) or not HEX.fullmatch(r[1]) for r in rows): sys.exit("The name of a branch cannot have a line break in it.")          # what comes after the break would go on to git as if git had said it, and `--output=…` empties a file
    if no := list(dict.fromkeys(filter(None, (refused(ref, who, branch) for *_, ref in rows)))): sys.exit("\n".join(no[:5]))
    fresh, have = sum(not old.strip("0") for old, *_ in rows), len(_ask("for-each-ref", "--format=x", f"refs/heads/{who}").split())
    if fresh and have + fresh > BRANCHES: sys.exit(f"You have {have} branches in this project already. Delete some that you do not need any more: git push origin --delete {who}/old-branch")
    tips = [new for _, new, _ in rows if new.strip("0")]
    try: no = _heavy(tips, branch) if tips else ""
    except _No: no = "That is too much for one push. What is left can come in several steps."
    if no: sys.exit(no)


def post_receive() -> None:
    """And here when it is kept. The ship hears of it on a line of its own, she in words."""
    said, waits = sys.stdin.buffer.read(), json.loads(os.environ.get("ARK_WAITS") or "{}"); os.write(int(os.environ["ARK_TOLD"]), said)
    for _, new, ref in (l.split(" ", 2) for l in _text(said).splitlines()):
        name = ref.removeprefix("refs/heads/")
        print(f"{name} is gone." if not new.strip("0") else f"{name} is here, and pull request {waits[name]} goes with it, unless somebody has just decided about it." if name in waits else f"{name} is here. When it is ready, propose it with pull_request: project {os.environ['ARK_SLUG']}, branch {name}.")


if __name__ == "__main__":
    called = os.path.basename(sys.argv[0])
    if called != "harbour": sys.excepthook = lambda *_: print("git aboard did not manage that. Try again, and if it stays like this, tell the captain.", file=sys.stderr)          # a traceback would tell her where things lie
    if called == "pre-receive": pre_receive()
    elif called == "post-receive": post_receive()
    else:
        os.mkdir("/tmp/made"); n = int(os.environ["GIT_CONFIG_COUNT"])          # whatever git makes here lies in the box, and it finds the rest next door
        os.environ |= {"GIT_OBJECT_DIRECTORY": "/tmp/made", "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/repo/objects", "GIT_CONFIG_COUNT": f"{n + 1}", f"GIT_CONFIG_KEY_{n}": "core.bigFileThreshold", f"GIT_CONFIG_VALUE_{n}": "8m"}
        try: answer = {"compare": compare, "merge": merge, "pack": pack, "cargo": cargo, "pieces": pieces, "alike": alike}[sys.argv[1]](json.load(sys.stdin))
        except _No as no: answer = {"no": str(no)}
        print(json.dumps(answer), flush=True)
