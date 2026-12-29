# The parts in detail

How the bigger parts behave towards the rest of the ship: what one may call, what comes back, and what was
measured. `docs/ARCHITECTURE.md` is the map; this is for whoever wants to change one of these parts. The code
is right when the two disagree.

`ark` below is the object in `ark.py`. Its parts: `ark.paths` (`paths.Paths`), `ark.config`
(`config.Config`), `ark.store`, `ark.bus`, `ark.tools` (`tools.Toolbox`), `ark.seats: dict[str, Seat]`,
`ark.computers: dict[str, Computer]`, `ark.egress`, `ark.reactor`, `ark.works`, `ark.radio`, `ark.feeds`,
`ark.cinema`, `ark.http` (one shared `aiohttp.ClientSession`), `ark.captain`. A `Seat` has `.id .name .file (SeatFile)
.home (Path) .harness_dir (Path) .token (str, for MCP)`.

House style: Python 3.12+, only aiohttp besides the standard library. Short modules, plain
functions, dataclasses, type hints, one-line docstrings that say why. Long lines are fine
when they read well. No comment that only repeats the code. Never log a key, a token or a
letter's body. Every message that a girl or the captain may see is a plain sentence.

## safe.py

```python
def open_beneath(root: Path, rel: str, flags=os.O_RDONLY, mode=0o600) -> int   # fd; refuses links, devices, fifos and anything outside root
def read_beneath(root, rel, limit=16 << 20) -> bytes                            # at most the first `limit` bytes
def write_beneath(root, rel, data: bytes, mode=0o600) -> None                   # whole file at once, makes folders, replaces a link instead of following it
def tree(root, rel=".", limit=2000) -> list[Entry]                              # Entry(path, kind: file|dir|link, size, mtime); paths relative to root
```

The only way the daemon may touch a girl's home from outside her box. Every refusal is an `OSError`.

## egress.py

```python
class Egress:
    def __init__(self, ark=None): ...
    on_visit: Callable[[str, str], None] | None             # (who, host) for every connection made; taken from ark.on_visit if there is one
    async def door(self, who: str, folder: Path) -> None    # makes folder/web.sock (HTTP proxy: CONNECT and plain) for her box
    async def shut(self, who: str) -> None
    def online(self, who, yes: bool) -> None                # the captain can unplug her; open connections are cut
    def why(self, who, after: float = 0) -> str             # the last thing that did not work since then (time.time()): refused, no such site, no answer. A sentence, or ""
```

Public internet only. Refuses by resolved address: loopback, private, link-local, CGNAT, multicast, every
address or prefix of this machine (IPv6 too), and connects to the address it checked. Ports 80 and 443
only. Refuses hosts that take anonymous posts or uploads (`sys.4chan.org`, paste and file drops, web mail,
webhook catchers): one list at the top of the file with a sentence of why. The name inside a TLS hello is held to the
same list, so an allowed host cannot be used as a disguise, and a line that goes straight through (CONNECT) goes to a name and never to a bare number. Plain `http://` is for reading: GET, HEAD and OPTIONS. The Life Boat does not go out this way (`harbour.send`).

## boxd.py, box.py

`boxd.py` runs inside the box with `python3 -I`; standard library only.

```python
@dataclass Ran:  code: int | None; out: str; seconds: float; timed_out: bool; cwd: str
@dataclass Job:  id: int; name: str; command: str; started: float; running: bool; code: int | None
class ComputerError(OSError)                         # a plain sentence; an OSError so that code that deals with files deals with it too (it lives in browser.py)

class Computer:                                      # person: her name, for git; harness: a folder that must stay out of sight; egress=None: no internet at all
    def __init__(self, who: str, home: Path, *, shared: Path | None, run: Path, egress: Egress | None, person: str | None = None, harness: Path | None = None)
    running: bool
    cwd: str                                         # where her shell stands
    async def up(self) -> None                       # idempotent and quick when already up; raises ComputerError(sentence)
    async def down(self) -> None
    async def run(self, command: str, *, timeout: float = 60, on_output: Callable[[str], None] | None = None, guest: bool = False) -> Ran   # guest: somebody else is typing, and nothing goes on after the command
    async def job(self, command: str, name: str = "") -> Job
    def jobs(self) -> list[Job]
    async def job_tail(self, id: int, chars: int = 4000) -> str
    async def job_stop(self, id: int) -> None
    async def read(self, path: str, limit: int = 8 << 20) -> bytes      # at most the first `limit` bytes; FileNotFoundError, IsADirectoryError as usual
    async def write(self, path: str, data: bytes, *, append: bool = False) -> None
    async def ls(self, path: str = "~") -> list[Entry]
    async def take_out(self, path: str, dest: Path, *, limit: int = 64 << 20, skip=(), whole: bool = True) -> list[str]   # copy a file or what is in a folder into dest; returns relative names
    async def bring_in(self, src: Path, path: str) -> None
    async def screen(self) -> bytes                  # JPEG of her whole display (browser or any program with a window)
    def path(self, path: str) -> str                 # the same place as a whole path inside her box
    browser: Browser

async def self_check() -> list[tuple[str, bool, str]]                    # for the ship's doctor: name, works?, one sentence
```

- Every method that needs the computer switches it on first. If it goes off in the middle, `run` returns with a sentence in `out` and `code=None`;
  the others raise `ComputerError`. When a command failed because the door refused something, or because the memory was full, the last line of
  `out` says so. A command of more than 100 KB is not run; `run` answers with a sentence that says to put it in a file.
- `take_out` leaves hidden things and links to folders at home; a link to a file becomes that file. Too much raises `ComputerError`, and so does her whole home when `whole` is false (the gallery and letters: her diary lies in it).

- `run` is `bash -c` with stdout and stderr together, `TERM=dumb`, `CI=1`, no colours; `cd` sticks between calls; output over
  60 KB keeps its first and last part with a line saying what was cut; the whole process group dies on timeout.
- Paths: `~` and relative paths mean her home; `/ark/shared` is the shared folder, `/ark/shared/library` read only.
- Inside she is user `<id>` on host `<id>-cabin`, home `/home/<id>`. The captain's name, home and environment must not be
  visible. One known leak (`/proc/self/mountinfo`) is accepted and documented.
- Limits per girl through a systemd user scope in `ark.slice` when there is one: 3 GB memory, 400% CPU, 1500 tasks. Without systemd run plain.
- Everything a box started must end when the Ark ends or `down()` is called. Clean stale sockets and locks on `up`.
- Nothing of hers may stop the daemon: every wait has a limit, every read has a size.

## browser.py

```python
@dataclass Page:  url: str; title: str; text: str; more: bool; shot: bytes | None; note: str = ""; quotes: bool = False       # quotes: the note repeats words of the page, so it is marked like them

class Browser:                                       # her Chrome, on her own display, in her box. Starts by itself, sleeps after ten idle minutes
    async def open(self, url: str) -> Page                 # http, https, or a page on her own computer: file:// or http://localhost:8000
    async def open_file(self, path: str) -> Page           # the same for a path in her box: ~/site/index.html
    async def errors(self) -> list[str]                    # what the scripts of the open page complained about
    async def click(self, ref: int) -> Page
    async def type(self, ref: int, text: str, enter: bool = False) -> Page
    async def scroll(self, to: str = "down") -> Page       # down up top bottom
    async def back(self) -> Page
    async def read(self, start: int = 0, limit: int = 6000) -> Page   # the text again from an offset
    async def shot(self, full: bool = False) -> bytes                 # JPEG, 1280x800
    def watch(self, fn: Callable[[bytes], None]) -> Callable[[], None] # live JPEG frames while somebody looks; returns stop
    async def pointer(self, kind: str, x: float, y: float, dy: float = 0) -> None   # the captain's hand: move down up click wheel, 0..1
    async def key(self, text: str = "", key: str = "") -> None
    current: tuple[str, str] | None                                   # (url, title)
    async def close(self) -> None
```

- `text` is what a person would read, in order, with things she can use numbered: `[12 link] Older posts`, `[3 box] Search`, `[4 button] Next`.
  Inside a sentence or a row a link is shorter: `a species of [13 small evergreen tree]`. The kinds are link, button, box, tick, choice, choose (a list to
  choose from), slider, file, tab, option, picture, video, audio, canvas and more. What a thing is set to follows it: `(on)`, `(chosen)`, `= "Lisbon"`,
  `(cannot be used now)`. Headings begin with `#`, lists with `-` or `1.`; a card of a few short lines is one line; pictures show their alt text.
- Long menus are folded: `[15 more] 43 more links`; clicking that unfolds them. A dialog that covers the page comes first, between `(In front of the page:)`
  and `(Behind it:)`. Small buttons that repeat on every line are left out, and a last line says which.
- Numbers stay valid until the page changes; those in frames from other sites begin at 10000. A number that is no good gives the page again with a note.
- `more` says that the text goes on; the text itself does not mention it. After `click` and `type` the text begins where something changed, after `back`
  where she had been reading, and for an address with a `#part` at that part.
- Forms that would be sent off (pages asked for with anything but GET) are stopped with a note, also in new windows. Two exceptions: to her own computer
  (localhost), and what the captain does there by hand (`pointer`, `key`). What the scripts of a page send by themselves is not stopped.
- Files and PDFs are not opened; the note has the command that fetches and reads them. Dialogs are answered with no, and the note says what they said.
  New windows open in the same tab.
- A headful Chrome on Xvfb (some sites refuse headless), which does not hide that it is steered (`navigator.webdriver` is true). If a site asks for proof that
  a person is there, `note` says so; never work around it.
- `click`, `scroll`, `back` and the like with nothing open give an empty `Page` with a note. Only a browser that cannot start at all raises `ComputerError`.
- A failed load is a `Page` with a `note`, not an exception.

## harness/claude.py, codex.py, agy.py (+ lines.py, cell.py)

`harness/base.py` is the contract. In addition:

- `cell.py` builds the container a CLI runs in: its own harness folder read-write, the login it needs and nothing else of the
  captain's, host network, no display. The CLI's own shell, file, agent, timer, memory, plugin and connector tools are off.
  What stays on: the Ark over MCP (`http://127.0.0.1:<port>/mcp`, `Authorization: Bearer <seat.token>`) and the CLI's own web search.
- `hears` and `waits` on the harness: how many bytes of a tool's answer reach her whole, and how many seconds a tool may take
  (Claude Code 50,000 and 900, Codex 100,000 and 900, agy 10,000 and 170). Beyond that the program cuts in its own words, so the Ark
  should shorten first and say how to get the rest.
- agy does not say when it cannot reach `/mcp`. Its harness reads `seat._tools_seen`, the time of the last `tools/list` with her token.
- The persona replaces the built-in system prompt. The captain's email and account must not reach her.
- Login is the captain's existing one, used the way `docs/HARNESSES.md` explains, unless the girl has her own.
- Keys in `[mind]` for these three: a table `[mind.env]` of variables for the CLI (a key of her own, another address), and for Codex
  `[mind.config]`, added to its configuration. `effort` may be left out; agy has it in the model's name.
- `ToolStart.name` has no prefix: `mcp__ark__go` becomes `go`. Web search is `ToolStart("...", "web_search", {...}, ours=False)`.
- `Text(final=True)` is the last text of the turn; text before a tool call is `final=False`.
- `usage` is current after every turn. `Allowance` is sent whenever the CLI tells us how much of the plan is gone, one for each
  window, the fullest one last.
- `Done(more=True)` when the moment was over before she was done; her next free moment then begins with a word about it. Only `loop` counts
  steps, so only it says this. A turn that ends with `stopped`, `limit` or `error` after she had begun to do something counts the same (`Seat.midway`).
- `Done("limit", resets_at=…)` for a plan limit; `Done("full")` when the context is full; `Done("error", sentence)` otherwise.
- `open` raises `HarnessError` with what the captain can do: "Codex is not signed in. Run `codex login` in a terminal." When the
  conversation to resume is really gone it raises `cell.Forgotten`, a `HarnessError` too. Only that one is a reason to begin a new day;
  the others may pass, and her day is still there.
- If the process dies between turns the next `turn` starts it again with the same session.

## endpoints.py, harness/loop.py, reactor.py

`ark.endpoints` and `ark.reactor` are made with `Endpoints(ark)` and `Reactor(ark)`, inside a running event loop and after `ark.http`.

```python
class Endpoints:
    async def check(self, endpoint_id) -> Health                 # Health(ok, why, models: list[str]); 1.5 s at most; cached 5 s
    async def models(self, endpoint_id, limit=None) -> list[Model]   # in `limit` seconds; Model(id, loaded, state, instance, context, longest, efforts, thinks, sees, size_mb, prices)
    async def about(self, mind) -> Model                         # what her server says about her mind right now
    async def chat(self, mind, messages, tools, *, effort=None, max_tokens=4096, session="", meant=False) -> AsyncIterator[dict]   # normalised pieces, see below
    async def load(self, endpoint_id, model, context=0) -> str   # for the reactor only; returns the name to unload it by
    async def unload(self, endpoint_id, instance) -> None
    async def spent_today(self) -> float                         # OpenRouter dollars, from our own count
```

`messages` and `tools` are in OpenAI's form. Pieces: `{"text": str}`, `{"thought": str}`, `{"was_thought": True}` (all text so far was thinking after all),
`{"call": {"index", "id"?, "name"?, "args"?}}`, `{"shown": name, "before": str}` (a call written by hand that may be only a quote, because more words follow or because it stands like that in what she was given to read; it is not made, and the loop asks her once; `before` is what stood between the last `text` and the call), `{"details": [..]}` (OpenRouter's form of a thought, to be sent back as it is), `{"usage": {"in","out","cached","usd"}}`,
`{"end": reason}`, which is the last. Trouble raises `EndpointError(kind, sentence, retry_after)` with kind `down | busy | money | key | full | refused | model`.

A request for a model that is not loaded makes LM Studio, Basalt and Ollama load it, and Basalt throws out another one for it. So nothing calls `chat` for a mind
on the GPU without holding a shift, and the loop asks `about` before every answer. Ollama lists what is on the disk; what is on the card stands at `/api/ps`, and
`models` puts the two together.

What a cut answer cost is on the bill too: OpenRouter charges for it, so `spent_today` counts what was read and written until then.

Every server speaks this language with an accent. A null where a table belongs, calls without a number, a last line without an end, a `[DONE]` after which
nobody said how it ended, and words that come in parts (Mistral's own server) are all understood; only a line that really breaks off is a broken line.
What a server refuses is left out from then on, for that model and as long as the ship runs, if an answer came that way. When OpenRouter says no more than "Provider returned
error", `chat` asks once more with a little thinking instead of none, and then without a word about thinking. That is a guess, so it is kept only when it has helped twice,
and never if the same was taken from her at any time while the ship runs: then it is the weather, or one company of several. The words of the company behind OpenRouter say why,
and if they speak of thinking, that word is left out. They decide nothing else: a "too many tokens" of theirs is a pause and no full head, and their limit is not that of the
captain's key.
Of an error only as much is shown and logged as is surely not hers: from a quotation with spaces in it on nothing (`reason.py`), and nothing at all if three words in a row of
it, or a whole message of two, stand in the conversation too, also as JSON, a web address, HTML or Python write them. In a script without spaces every letter counts as a word.

```python
class Reactor:                                       # the one GPU
    Busy = ReactorBusy                               # str(x) is a sentence
    def shift(self, seat, mind) -> AsyncContextManager   # waits for the card, loads her model, holds it for the turn; raises ReactorBusy. She may enter it twice
    status: dict                                     # {"holder": seat id | None, "model", "free_mb", "total_mb", "queue": [ids], "mode", "why", "open": bool}
    def open(self) -> None                           # the captain presses start
    async def give_back(self) -> None                # "give me the GPU": stop her, unload everything the Ark loaded, stop servers it started, take no shifts until `open()`
    async def close(self) -> None                    # the same when the ship stops, in less than twelve seconds
    def can_wake(self, seat) -> tuple[bool, str]     # from the last look, so it may be asked every second
    def wanted(self, seat_id) -> bool                # somebody else has waited long for the card
```

- `ask` mode: the Ark never loads a model by itself; it uses one that is already loaded, or loads after the captain pressed "start the reactor"
  (`open()`), for this run of the ship. `auto`: loads when enough of the card is free. `off`: never, not even to use one that is loaded.
- Never evict a model the Ark did not load. Never load when other programs need the card (check free memory first, every time).
- One local mind at a time; turns for the loaded one go first, but nobody waits more than a few minutes. Unload after ten idle minutes.
- `endpoint.start` is run only after `open()`, when the first girl who needs that server wakes up, in its own process group, with its output in
  `paths.logs/<endpoint>.log`. The Ark stops the servers it started and no others. If the ship is killed, Basalt goes with it;
  LM Studio lives in a helper of its own and stays.
- Keys in `[mind]` for a local mind: `vram_mb` (what must be free besides `reactor_min_free_mb`; without it a guess from the size of the file, or 20000) and
  `context` (tokens to load her with where the server lets us choose, and the most she carries around anywhere; 64000 without it). `temperature`, `top_p`, `top_k`,
  `min_p`, `seed`, the penalties and `provider` go to the server as they are.

`Loop(Harness)` runs the younger sisters: system prompt, history, tool rounds (at most 24), images in tool results, message slipped in between rounds
(`nudge`), stop at any chunk. Rules in `docs/HARNESSES.md`. History is kept as JSON lines in `seat.harness_dir/sessions/<id>.jsonl` and survives a
restart; when the day is over it goes (`harness.forget`). Old tool results are shortened when the context passes 60%. It uses `ark.tools.for_seat(seat)` afresh every round
(tools change with the room) and `ark.tools.call`. Money and tokens are counted by the caller from `usage`. How a turn can end:
`end` (`error` says so when it was a loop guard), `stopped` (also when her mind was unloaded in the middle), `limit` (the daily money), `full`, `error`.
What she wrote before a nudge reached her is not a `Text` step, so the next `Text` is her answer to it (in a turn with `speak` both are).

## snap.py

```python
@dataclass Snap:  image: bytes (JPEG); title: str; errors: list[str]; blank: bool; small: bytes (JPEG, at most 480 wide); text: str; notes: list[str]
class SnapError(Exception)                           # a plain sentence: no Chrome here, too slow, does not open

async def snap(folder: Path, entry: str, *, size=(1280, 800), wait=1.5, ready="", fit=False) -> Snap      # a finished folder, under the gallery's own rules
async def snap_url(url: str, *, size=(1280, 800), wait=1.5, ready="", fit=False) -> Snap                  # a page of a server of ours: http://127.0.0.1 or localhost only
def shelf(find: Callable[[int, str], tuple[str, dict[str, Path]] | None], inside="", front=None) -> web.Application      # the second origin; find(id, who) gives the first page and the files
```

The darkroom: a new box and a new headless Chrome for every picture, 20 s at most (up to 50 while the computer is busy), two at a time. In the box there is no network, no home and nothing
of the captain's environment. `snap` serves the folder in there exactly as the gallery does later, so what works in the picture works on the wall. `snap_url`
reaches the one port in its address and nothing else, so a frame from another port stays empty in the photograph.

- `ready` is an expression in the page to wait for, `wait` the seconds after that. `fit` cuts the picture to the body.
- `errors` are sentences for whoever made the page: script errors with file and line, missing files, things it wants from the internet, closed storage, a
  page that froze. `notes` are things that will not work but spoil nothing: `alert`, forms, a font from elsewhere, what it wrote to its console.
- `blank` means one colour from edge to edge, looked at twice with some seconds between.

## stasis.py

```python
class Stasis:                                             # Stasis(paths, program=None)
    def moments(self) -> list[Moment]                     # the latest first. Moment(name, ts, why, by: "ship"|"captain", parts: {part: name of the copy}, marks)
    def moment(self, name) -> Moment                      # or enough of its name
    def keep(self, why="", by="ship", parts=None, into=None) -> Moment | None      # None: nothing has changed, or less than 10 GB are free. `into`: the rest of a moment that was begun
    def thin(self, now=None) -> None                      # all of the last day, then one a day, for two weeks; the captain's own stay, the last copy of every part, twelve programs, and what a moment needs whose file cannot be read just now
    def let_go(self, name) -> None
    def back(self, name, *parts) -> Moment                # what lay there until now, as a moment of its own
    def versions(self, part, rel) -> list[tuple[Moment, os.stat_result]]           # one file or folder: in which moments, each version once
    def fetch(self, moment, part, rel) -> str             # out of a moment to its old place, or beside what is there now; says where
    def forget(self, who, rel) -> int                     # out of every copy of her files
class NoWay(ValueError)                                   # a plain sentence
```

Everything here can take seconds, so the ship calls it on a thread. One at a time, by a lock that also holds between programs (`ark stasis`
beside the running ship). Parts: `ship program shared home/<id>`; the copies lie in `stasis/<part>/<name>/`, the moments in `stasis/moments/<name>.json`.
Caches stay out (`.cache`, `__pycache__`, in a home also folders with a `CACHEDIR.TAG`), histories of what somebody typed, and what can be fetched again (`node_modules`, `.venv` and the like) as soon as a part has more
than 30,000 files or the disk cannot share data; there also files above 64 MB. No key is ever copied. `back` for `ship` and `program` wants the ship at rest.
The Life Boat (`lifeboat/`) is in no part and stays as it is, whatever goes back: it is a git repository, and what is out in the world can only go on from where it stands.

## given.py

```python
class Given:                                                                  # ark.given
    # for the captain's page (web.py: folders survey open_folder change_folder close_folder pull pull_do)
    def rows(self) -> list[dict];  def pulls(self) -> list[dict]               # state.given, state.pulls. A request is open, taken, declined, withdrawn, or closed with its project; `by`: whose doing that was, `how` it came in: forward, merge, hand, or only as a branch
    def folders(self, under="") -> dict;  async def survey(self, path, branch="") -> dict           # `branch` in it is the one that was asked for, or else what is checked out. `open`: the number under which it is open already, or 0
    async def give(self, path, to: dict[who, right], branch="", about="") -> dict
    async def regive(self, id, to=None, about=None);  async def take_back(self, id)
    async def pull(self, id, who="captain") -> dict                            # everything about one request, compared with the branch as it is now. `whole` files, of which it takes `goes` away, and the first 400 in `files`. `lost`: it was taken in, and the branch was turned back since
    async def act(self, id, do, who="captain", text="", tip="", base="")       # take branch decline reopen say withdraw undo. `tip`: what was looked at; if there is something newer, nothing happens. `base`: where the captain's branch stood then; if that is not in it any more, nothing happens either
    # for the girls
    def runs(self, top) -> str                                                 # what the ship itself starts and that folder has a part in, in words, or "", as the last look has found it. There nobody but the captain takes anything in; it stands in `rows` and `survey` as well
    def open_to(self, who) -> list[dict];  def for_her(self, who) -> list[dict]
    async def open(self, seat, given, branch, title, text) -> tuple[dict, bool]           # the captain's project; and whether the request is a new one
    def opened(self, seat, project, branch, title, text, tip, files, diff) -> dict        # a sister's, measured on her own computer (tools/pulls.py)
    def looked(self, pull, project, tip, files, diff) -> dict                  # a sister's again: what counts is what git says on the computer of whoever looks
    def has_looked(self, pull, who, tip)                                       # NotNow, unless this very commit is what she has seen (or her own)
    def captains_word(self, pull, compare) -> str                              # why this waits for the captain, whoever has commit access: it runs something, takes much away, or the captain has said no to a commit in it before or has undone it, or has done so with that branch (`pulls.word`: their last word about a request)
    def lock(self, pull);  async def to_the_end(self, work)                    # whoever changes a request does it alone (no lock is asked for inside another), and what has been begun in somebody's project is written down even if whoever began it has gone
    async def finish(self);  async def close(self)                             # when the ship stops: `finish` before any computer goes off, because a sister's project is merged on one
```

Every refusal is a `harbour.NotNow` with a sentence. A file that the captain has simply laid there exactly as it would come in is in nobody's way: git's index hears of it, the file is not touched, and `undo` leaves it lying there (`Taken.same`: how it stood in the index before). It is in the way as ever if anything of it is staged, if a file or a folder of its name comes or goes as well (on some disks `README` and `readme` are one file), if a `.gitattributes` that counts for it changes, or if git does not look at the whole folder. The way back needs the same branch in the same folder. If git was told that only since then, the undo is left to the captain. Whoever is concerned hears of everything in her news; the captain sees it on the board. A request
that waits follows its branch: a push is in it at once, and a deleted branch withdraws it. A push that the ship has missed, because she went off or the request was settled just then, is in it as soon as she starts or it is opened again. Only in the Life Boat what is opened again is as it was proposed then: what lay in her branch by that time (`pulls.aside`) comes in when she asks for it or pushes once more. Whoever has no right to the project any more sees nothing of it, not even in her own request.

`egress.Aboard(make)` is a web application that only the proxy can call, by a pair of sockets. `ABOARD` names the two places. For `git.ark` alone a `POST` goes through, and its body
is read to the end that its head names and sent on in our own words, so that a second request hidden behind it, with somebody else's name on it, goes nowhere.

## lifeboat.py, customs.py

```python
class LifeBoat:                                                               # ark.lifeboat
    here: dict[folder, dict]                                                   # what its cards say, and `is`: new, out, changed (a newer one waits here), gone (out there still)
    def row(self) -> dict | None;  async def home(self) -> dict                # its line in `given` (own='lifeboat'). `home` builds it, the first time that anybody asks for it
    async def look(self);  async def refresh(self) -> bool                     # every minute: has its main moved? And how everything lies by now, into `here`
    def view(self) -> dict                                                     # state.boat: address, `tip` (the commit that lies here), out, `been` (has anything ever been sent?), pieces (with `once`, if an earlier address may still have it), `asked` (what stands on the cards of what the captain has proposed, as long as it waits), `licences` (the names that the ship knows, first the one that everything has), `waits` (request → whose yes is missing), `asks` (what waits for a word of the captain's, since when: `ts`, and `mere`, what a no would be about: 0 all of it, 1 nothing but the licence, 2 all of it but what has a yes under another licence)
    async def propose(self, who, kind="", title="", said=None, *, work=None, path="", makers=None, license="") -> dict           # a pull request with whom='seniors', `makers` (who is on the card), and `said`: what the ship has to say about it to whoever proposes it. `license`: the name of one, or of a file in it. What is left out stays as it stands on the card: on that of an open request of hers, or else on the one in the boat. What the request has not changed counts as it stands in the boat by now
    async def weighed(self, id, aside=False, pushed=False) -> list[str]        # something is new in a request: it is compared, and whoever has to say something about it is asked. `aside`: whoever has proposed it does not wait for that, so a no reaches her as news
    async def withdrawn(self, pull, tells=True)                                # whoever takes back what she has proposed takes back the yes that she had given by that. What is in another open request of hers as well she still proposes there, and she hears which one that is
    async def moved(self)                                                      # what lies in there is not what it was: everything that waits is weighed again, and questions about what is gone are over
    def about(self, pull, who) -> dict                                         # for whoever looks at a request: waits, asks (what she is asked herself, with `ts` and `mere` as in `view`), never, decides (why only the captain takes it in), weighed (is it compared as it is now?), ready, terms (what in it goes out under another licence than the rest, in sentences, unless they stand in the question)
    def asked(self, who) -> list[dict];  def has_read(self, who, id, ts)       # what waits for a word of hers. id 0: about something that lies there already
    async def answer(self, who, id, yes, text="", asked=None) -> str           # a yes counts only for the question that she has read (`has_read`), and the captain's for the one that the page has shown (`asked`, its `ts`)
    async def may_go_in(self, pull, who);  async def taken(self, pull, who, text);  async def stays(self, pull, who) -> str           # what given.py asks before it takes one in, says when it has, and asks before one is opened again
    async def take_out(self, who, at) -> str                                   # whoever has made it, or the captain. Her no is written down first of all
    async def waiting(self) -> dict;  async def before(self, who) -> dict      # what would go out now: commit, goes, rest, never, waits, `held` (the same in sentences, for whoever would like to send it), bytes. Both sides are asked. `before` asks those whose yes is missing as well
    async def send(self, who, commit) -> dict                                  # a senior or the captain, and only the commit that was looked at
    async def give_address(self, url) -> dict                                  # the captain alone (web.py, `boat_address`). "" shuts the way out

customs.compare(ark, files) -> (theirs, marks, sure)                           # blob → who → how she knows it again ("?" before a name, or alone: it came without one). The same words as marks that nobody can read. And whether everything could be looked at just now.
customs.look(files, pieces, theirs, knows, limit, alone) -> Found              # never: why it cannot go out, whoever says yes. needs: who → why → what
customs.captains(ark, address) -> list[str]                                    # what leads to the captain
known.shared(name, text, rows, every) -> {name of a text: its sevens}          # what a file has in common with each of these texts. The same in the ship and in the harbour's box, so this page knows nothing but the standard library
```

Every pattern in `known.py`, `customs.py`, `lifeboat.py` and `keepsakes.py` runs over files that somebody else has written, and a pattern holds the whole ship while it runs: so none of them may need longer
than the text is long.

A yes is about a `what`: the name that git has for what is in a file (`<blob>`), its going away (`-<blob>`), something that nobody says yes to by merely proposing it (`!<blob> <path>`), or a
piece as a whole (`/<folder>`, `#<number in the gallery>`). If the piece goes out under another licence than the usual one, it is `<blob>=<licence> <folder>`: this file, in this piece, under that licence, by its name or by the name that git has for what stands in its file. So whoever has said yes to one of them has
not said yes to the other, and if the licence of a piece changes, all of it counts as if it came in anew. By proposing something she says yes to it under the licence that it has in her own request. A no is about the marks of the words as well (`~<mark>`) and about the file under whatever licence, but if she has said yes to the very same file under another one, only
about the licence (`mere`: 1 if that is so with all of it, 2 with some of it; the event `held` has it too, and in `no` stands as `under` which licence it is about). If that is so with all that a question is about, a no takes nothing else back in that request, and her silence means that everything stays as it is. What the ship writes itself, the card and the README, does not count there, because another licence makes other files of them. All this is written down in `boat_said` (`yes`: 1, 0, or null for a word that was taken back, because whoever has had one about a file has a say about it again; `who`: also `captain for <id>`, what the captain has said in the place of somebody who is not aboard any more), whom the ship has asked in `boat_asks`, and what was found in a file in `boat_looks`, so that nothing is compared twice.

In the row `ark` of a request in `boat_asks` stands as json (`lifeboat.Kept`) which commit the ship has compared, why only the captain decides, what was a yes by proposing, whose is what in it, which pieces it is about, what goes out under another licence (in sentences), which of all that are papers that the ship writes, and each card in it with the one that stood in the boat before. What she puts something else in the place of before it went in was no yes.
In `boat_looks` stands as `found` whose it is and how the ship knows that (several reasons one below the other), as `made` by whom a file came first if nobody else was known for it, and as `free` whether it is one that many pieces have (1: a library, a font, an empty file), about which a no to one of them says nothing, has only a few letters in it (2), by which alone nothing is known again that was taken out, or was compared as the front page (3), without what the ship
says there, so that as another file it is compared once more. A number in the gallery is given only once (`works:last`), also after the ship has gone back to an earlier day, because it may stand on a card in the boat. A piece of 64 MB is the most that the ship carries over by itself, 200 MB the most that comes in with one request, and 50 MB the most for a single file.

`harbour.py` has the hands for it. In a box without a network, like everything else in there: `cargo` (file by file, what a commit would bring, or with `only` what lies in some folders), `pieces` (what lies there, with its cards, and `been`: whether an earlier one was out there; with `ever` all that have ever been, and with `commit` as they are in that one), `alike` (which words of these texts stand in it, on the captain's branch or, with `all`, on any), `write` (commits in the words of
`git fast-import`). And with one: `outside` (where `main` stands at that address) and `send`. `_abroad` starts git from nothing, with the captain's `credential.*` and `http.*` and none of their other settings.

## albums.py

```python
take(ark, by, room, caption) -> int                       # a photograph: who is in the room, how they look, the room, the hour, and whether the captain stood outside a shut door. Its number is never given again
photo(ark, who, n) -> dict                                # or Oops, which says no more than `who` may know
box(ark, who, n, before, about="") -> list[dict]          # the newest first, only what `who` may see; `about`: words that all have to fit
change(ark, who, album | None, title=, about=, open=, together=, photos=[(n, words | None)], take_out=, order=) -> dict      # None makes a new one. All of it or nothing
throw_away(ark, who, n); burn(ark, who, album)            # the photograph everywhere; the album, and its photographs stay
await lay_out(ark, who, room, photo, say) -> int          # onto the table
```

`open` is `"all"`, or the ids of those it is for beside its maker, or empty. What `who` may see is `eyes` (the picture itself) or an album
that `who` may look at. A cabin picture that a wider album would show to more people is refused unless whoever changes it lives there.

## works.py

```python
class Works:
    async def hang(self, seat, path: str, title: str, note: str = "", project: int | None = None, sealed: str | None = None, instead_of: int | None = None) -> dict   # the view, and "remarks": list[str]
    def take_down(self, id, who: str) -> dict                 # only her own; the number is never given to anything else
    def get(self, id) -> dict | None;  def list(self, limit=60, who=None, before=…, project=None, stored=False) -> list[dict]      # the wall; with `stored` the storeroom, with None both
    def tidy(self, ids, who, do, project=None) -> list[dict]  # only her own, all of them or none: "store", "hang", or "project"
    def frames(self, who) -> list[dict]                       # what of hers takes a place of its own on the wall
    def hung(self) -> Counter                                 # how many pieces of each project hang there, wrapped ones left out
    def please(self) -> list[str]                             # the captain asks everybody to look through their own; who was asked
    def order(self) -> dict                                   # {"n": how much rests in the storeroom, "broom": {"who", "ts"} | None, "asked"}
    async def look(self, id, visitor: str) -> Result          # what a visitor sees: note, text or words, a picture of it, the guestbook. Remembers the visit
    def visit(self, id, who: str) -> None                     # the same memory for somebody who looked in another way
    def sign(self, id, who, loved: str, change: str | None) -> None
    def thumb(self, id) -> Path | None                        # the small picture, if it may be seen
    def unwrap(self) -> None                                  # opens what is due; the clock calls it about once a minute, everything above does too
    def app(self) -> web.Application                           # the second origin: /<id>/<file>
    async def line(self) -> tuple[StreamReader, StreamWriter]  # the same walls for the computers in the cabins, as http://gallery.ark (see below)
```

A view is `id ts who project title note kind entry thumb bytes signed stored path wrapped sealed opens`: `kind` is `page picture sound film text program`, `thumb` a path below
`ark.paths.cache`, `signed` how many have written in the guestbook, `path` what comes after the gallery's origin (`/<id>/`), `opens` a time or `"together"`. `get` adds
`files` and, for a text or a program, `text` and `runs`: which of the files can be run (`play.py`). Of a wrapped work everybody but the maker sees the paper: title "a wrapped present", kind `wrapped`, no note, project, thumb or path;
`get` and `list` always show it that way.

Copies out of her computer with `take_out`, so a finished thing never changes. A thing is a page (`index.html` or one `.html`), a picture, a
sound, a film, a text, or a program: one file, a folder that begins in `main`, or a project with its `project.godot`, `package.json`, `Cargo.toml` or `go.mod`. It is shown as text, and the captain can run it
(`play.py`); with it in that box lie the other texts and programs by the same hand or from the same project (`with_it`), because one often needs another. It must open: pages are loaded in a box without internet, a picture is taken, script errors
and blank pages are reported to her as a sentence and the work is not hung. At most 64 MB. `sealed="2026-12-24T18:00"` or `sealed="together"` keeps
it wrapped until then, or until every member of the project has hung theirs. Hanging emits `work` (without the title while it is wrapped), opening
emits `work` with the title and `action="opened"`, signing emits `guest`. Signing needs a visit: `visited:<who>` in the store, written by `look`, by `visit`, and for
the captain by opening the work in the window. Served with
`Content-Security-Policy: sandbox allow-scripts allow-pointer-lock; default-src 'self' 'unsafe-inline' 'unsafe-eval' data: blob:; connect-src 'self' data: blob:`, `X-Content-Type-Options`,
no cookies, only finished files, only `GET`. `/<id>/` leads to `/<id>.<key>/<first page>`. The key is new with every start of the ship and no web site can guess it, so none
can read what hangs here. Link to `/<id>/`, never to an address with a key.

`instead_of` an older work of hers the new one takes over its number, its guestbook and, if she says nothing else, its card. What hung there goes to `works/<id>.<n>/`,
where nobody comes. Everybody has to look again before she signs again, and gets a new page; the event has `again=True`. The same title twice without `instead_of` is
refused with a sentence that explains it. `take_down` leaves the place empty and emits `work` with `action="down"`.

The wall is kept tidy by asking, never by a rule. What came out of one project hangs together (`together`; on the page `frames` in `shows.js`), so ten pieces take one place. What has had its time
rests in the storeroom (`works.stored`: since when): off the wall, but with its number, its guestbook and its visitors, and `hang` brings it back. Only whoever made it can move it. What a
present waits for with `"together"` is what was hung for its project; a piece that was only put there does not count, and one that was moved away while a present was waiting still does (`works.hung_for`). The captain can ask,
once in six hours, and that is a line in the news of everybody who has something on the wall. It wakes nobody. Who tidied last has the golden broom (`broom` in the store). Putting something into the
storeroom or to its project emits `tidy` with `do`, `ids`, `title` and, if the broom goes to somebody else with it, `broom=True`. The ship says a word about it when somebody hangs something and has more
than `FULL` places already, and `hand.py` deals a card about it now and then.

For the girls the gallery is a site aboard: `http://gallery.ark/8` in the browser or with curl, under the same policy as for the captain. `egress.py` knows that one name,
asks `works.line()` and says who is calling (`X-Visitor`, taken off whatever came in). There is no socket and no port to reach it by, it is never looked up outside, and it
does not count as an address the ship has called. Opening a work there is a visit.

In a frame, `/<id>/` of a picture, a sound or a film is an easel page: it fits the picture to the frame and has a player for the others, and nothing plays by itself.
Of a text or a program it is the bare text, so the page shows `text` from `get` instead.

## radio.py

```python
@dataclass Station:  id, name, about: str; folder: Path; styles: list; ok: bool; why: str
    # styles: words, or for the music box its tunes, {"id", "name", "by", "group", "today": bool}, those that fit today first
    def style(self, said: str | None) -> str         # what somebody asked for → what the engine knows; Oops with what there is instead
    def tells(self, style) -> str; def offers(self) -> str; def ready(self, style, seed) -> None     # about this style; all styles in a line; just before the engine needs it
class Radio:
    stations: dict[str, Station]                     # stasiskit, junglekit: found if the folders exist. musicbox: always there
    async def tune(self, station: str | None, *, style=None, seed: int | None = None, by=None) -> dict | None   # None = off
    async def next(self, by=None) -> dict | None                                                               # another track, or another of the quiet mixes
    async def stream(self, request) -> web.StreamResponse                                               # audio for the page; one encoder, many listeners
    now: dict | None                                 # {"station", "name", "style", "about", "seed", "since", "playing", "title"}, JungleKit also "key", "bpm", "section", "coming", the music box "by"
    def tell(self, by, **more) -> None               # a stored `radio` event about something else than the dial: what is on, and `more`
```

Nothing runs while nobody listens: the engine rests after ten seconds without a listener (`playing: False`, the dial stays) and starts again with the next one.
A set is a number: same station, style and seed give the same music from its beginning. Without a seed every start is another evening.
Trouble is an `Oops` with a sentence. StasisKit's mixes and their names are the Ark's own, since it has no records to name.

- `stream` is MP3 without an end. It goes on when the station changes, ends when the radio is turned off, and is 503 while it is off. A page that pauses should let go of the address
  (`removeAttribute("src")`), or the music goes on for nobody until its buffers are full. If the stream ends while `now` is set, connect again.
- `radio` is stored when somebody turns the dial and only `live=True` when the music itself moves on. When an engine dies the radio is off and a `ship` event says why.
- `[radio]` in `ark.toml`: `stasiskit`, `junglekit` (folders), `python` (a Python that has NumPy; found by itself if there is one).
- The engines run niced, without a sound card, with a home of their own in `cache/radio`.

### The music box: tunes.py

```python
read(text, name="") -> Score                         # NotATune with a sentence about the bar that is wrong. At most 400 notes and three minutes, repeats included
look(score) -> str                                   # how it runs, in words
find(ark, said) -> list[Tune]                        # one if that is its name, else all that have these words in name, maker, group or feasts
today(ark) -> (list[Tune], list[Tune])               # what belongs to this day, and what to the weeks around it
programme(ark, first="", seed=0) -> list[Tune]       # what the box plays by itself, in order
save(ark, who, name, notes) -> (Tune, bool)          # into the table `tunes`; True if it took the place of her own old one
@dataclass Tune:  id, name, by, checked, feasts: tuple[str, ...], group, notes, quiet: bool; score
```

- A tune is text in a small part of ABC, the letters folk musicians use. `tunes.HOW` explains it, `tunes.EXAMPLE` is one. `feasts` are ids from `holidays.py`, and `birthday`, `nation:US`.
- Tunes that were in the box from the start are in `TUNES`, each with the scores it was compared with in `checked`. Add one only after the same comparison, and only the notes: an old melody is free, somebody's edition may not be.
- The style is the id of a tune, `tune-7` for number 7 in the table. Whoever asks for nothing gets what fits the day. After the first tune the box goes on by itself: the engine reads `cache/radio/box/programme.json` before every tune,
  and the ship writes that anew whenever a tune begins. The seed is only the order; a tune sounds the same every time.
- The crew's tool is `music_box`. A new tune is an `act` in the room and a `radio` event with `wrote` (its name) and `tune` (its id).

## feeds/, cinema.py

```python
@dataclass Item:  source, id, title, url, by, text, image, video, when: float | None, score: str, replies: list[tuple[str, str]], extra: dict
class FeedError(Oops)                                # a sentence for whoever asked; .status is what the site answered, 0 if it said nothing
class Closed(FeedError)                              # the site does not want programs to read it

class Feeds:
    def sources(self) -> list[dict]                  # {"id", "name", "query": what it takes, "needs", "browse", "start", "ok", "why"}
    async def fetch(self, source: str, query: str = "", limit: int = 12) -> list[Item]     # at most 40, never empty: nothing found is a FeedError
    async def expand(self, item: Item) -> Item       # text and replies filled in
    async def resolve(self, url: str) -> Item        # whatever was pasted: a link, a data: picture, or only words
    async def cached(self, url: str) -> Path         # the ship's own small copy of a picture: JPEG or PNG, at most 768 pixels
    async def picture(self, url: str) -> Image       # the same copy, for a mind
    async def close(self) -> None                    # when the ship stops

@dataclass Moment:  t0, t1, captions: str, frames: list[Image], times: list[float], note: str

class Cinema:
    now: dict | None                                 # {"id", "item": Item, "t", "playing", "reel", "by", "audience": [ids], "seconds", "at", "shape", "ready", "has", "perceived", "why"}
    later: list[dict]                                # the programme: {"url", "title", "by"}, "at" if it goes on from there, "aside" if it was on already and made room. Kept when the ship stops
    async def plan(self, url, by) -> (Item, int)     # the polite way: on the projector if that is free, otherwise on the programme. How many films come first. Already if it is on, or waits there (then .waits is its title)
    async def wish(self, url) -> str                 # the captain's way: at once, or after a film that is running. Then the answer is its title. Already if it is the one that is on
    async def invite(self, url, by, aside=False, waited=None, who=None, free=False, asked=0.0) -> dict | None     # puts it on now; captions and stills follow in the background. FeedError if it is no film. aside: what is on is laid aside, and the same film stays as it is.
                                                     # waited: its entry on the programme. who: did it, if not `by`. free: only if nothing else is on when it has been found. asked: when it was wanted. Answers what is on then
    async def next(self, n=0, who=None) -> dict | None;  def drop(self, n, by) -> str;  async def never_mind(self, by) -> str;  def bill(self, me=None) -> str
    async def tick(self, t: float, playing: bool, over=False, reel=0) -> None    # from the page: every second or two while it plays, and at once when it stops
    def stuck(self, code: int = 0, reel=0) -> None   # from the page: the player could not show it (YouTube's error number, 0 if there is none)
    async def end(self) -> None
    def moment(self, t0, t1) -> Moment               # what there was to see and hear. Holds everything up for 30 to 100 ms
```

Reading only. One queue, one cache and one honest name for the whole ship; it waits between requests to one site and gives up quickly with a sentence.
Outside text is marked as such by the caller. It has its own way out instead of `ark.http`, because a link can point anywhere: https only, public
addresses only, and it connects to the address it checked, also after a redirect. No cookies, no login.

- `needs`: it can do nothing without a query. `browse`: it may be offered to somebody who did not ask, with `start` as the query (one of several, by chance).
  YouTube is never offered: reading it with yt-dlp is against its terms, so that happens only when somebody asks for it.
- In `ark.toml`: `[feeds] boards = ["g"]` adds 4chan boards to the ones marked worksafe, `client = "..."` changes the name at the door, which says nothing about whose it is.
- Reddit and Instagram are sources with `ok` false and a `why`. Nothing is sent to them; from a pasted link comes only what the link itself says.
- `Item.image` is an https address or `/cache/pictures/<file>`; `cached` takes both. `Item.url` may be the thing people talk about, then `extra["talk"]` is where they do.
- `Item.extra` has what only some have. `note`: what is missing here and why, in a sentence. `only_link`: nothing is known but the link. `veiled`: blur the picture until the
  captain clicks. `alt`: what its author says is on the picture. `sound`: an address for `<audio>`. `embed` false: the film may not play in our page. `frame`: the site's own
  frame for one post. `at`: the second a link points to. `chapters`: `[(second, title)]`. `rss`: where a page has its newest entries. For the cinema: `seconds`, `shape`
  (width by height as it should look), `captions`, `writer`. To show if you like: `site from board community tags channel link about museum kind`.

The cinema shows YouTube, archive.org and links that go straight to a video file. Nothing of a film is kept after it ends.

- `has` says what reaches the crew ("captions and a still every 5 seconds, no sound"), `perceived` the same as a sentence with the reason if something is missing. `ready` is
  false while captions and stills are still coming. `why` says why the page cannot play it; then `item.extra["embed"]` is false and the page offers the captain's own browser.
- `Moment.captions` is never empty: lines like `[1:12] words`, or one line in brackets that says why there are none. `frames` is one JPEG with up to three stills, at most 320 wide, the
  earliest on top, from the seconds in `times` (the stills one by one if ffmpeg could not join them); `note` says so in words for whoever is shown it. The page's clock leads, so `t1` may lie a little ahead of it.
- Events: `watch` with `action` plan, drop, invite, start, play, pause, seek, over or end, `id`, `title`, and `t` (`url` for invite and plan; `later` true for an end that only lays it aside). Live `cinema`: `id t playing over title ready has perceived embed why`.
- No tick for ten seconds means the window is closed: `playing` turns false. When a film is over the lights come on for a while; then the next on the programme goes on the projector.
- A sister never pushes a film off the projector: hers goes on the programme. The captain may put one on now. What was on is laid aside then: it comes next and goes on from where it stopped,
  unless it was all but over, or the captain had picked it less than a minute ago, for then it was the wrong one. If a film on the programme is put on by a link, it goes on from its place too.
- Eight films can be planned, and what is laid aside comes on top. The programme holds sixteen in all: the captain can fill them, and if it gets too much, what the captain laid aside longest goes first.
- To find a film can take seconds. It stays on the programme until it is on the screen, and what comes by itself never pushes off what somebody has put on meanwhile.
- Every showing has a number, `reel`, and its player says it with every tick. The film before may still be on its way out, and its clock is not for this one. A page that knows no number may leave it out.
- A link to a film that the captain pastes or drops in the cinema goes on the screen (`FILM` in `web/ui/film.js` says which links those are); in every other room it is shared. If one is running it
  goes on the programme, and the captain can still say: now. One that cannot be shown comes back into the field, and can be shared from there if the ship can find it at all.
- The Internet Archive is searched only in the collections people look after. Without words it offers cartoons, silent films and NASA; propaganda films are left out of every list.
