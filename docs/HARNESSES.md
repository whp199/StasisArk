# How to drive a mind

Four kinds of mind live aboard. Three are programs of their own, with a login: Claude Code, Codex and agy.
The fourth is our own loop around any server that speaks OpenAI's chat format: LM Studio, Basalt, llama-server,
OpenRouter. This page keeps what was measured, so that nobody has to find it out twice. The code is in
`stasisark/harness/`, and `harness/base.py` says what every mind looks like to the ship.

Measured in December 2026 with Claude Code 2.1.357, Codex 0.180.0, agy 1.6.3 and llama-server b13069: against the
pretend servers in `tests/mocks`, and with a few short real turns each. *(read)* marks what comes from documentation
or source code and was not tried.

## The three programs at a glance

| | Claude Code | Codex | agy |
|---|---|---|---|
| Started as | `claude -p`, stream-json both ways | `codex app-server` | `agy acp --stdio` |
| Speaks | JSON lines with control requests | JSON-RPC | Agent Client Protocol (JSON-RPC) |
| Awake after | 0.1 s | 0.1 to 0.5 s, 3 s without a network | 0.2 to 0.8 s |
| Memory | 140 to 230 MB | 150 to 270 MB | 275 to 300 MB |
| Persona goes into | `--system-prompt-file` | `baseInstructions` | `systemPrompt.append`, with an empty agent file |
| Changed persona on resume | needs `--system-prompt-snapshot off` | arrives as new instructions; the old ones stay in her past | the appended part is replaced |
| Adds by itself | one sentence about being a Claude agent; a block with folder, kernel name, model and date | a line about its own `message_user`; after a stop, a note that it was on purpose | the time with every message; a remark when the model changes or the program was restarted |
| Effort | `--effort`, then `apply_flag_settings` | with each turn | is part of the model's name |
| Our tools are called | `mcp__ark__go` | `mcp__ark.go` | `mcp_ark_go` |
| Tools that stay besides ours | `WebSearch` | `exec` (JavaScript without a way out), `wait`, `request_user_input_async` | `search_web`, `list_resources`, `read_resource`, `manage_task` |
| A word during a turn | another user line | `turn/steer` | another `session/prompt` |
| Stop | control request `interrupt` | `turn/interrupt` | `session/cancel` |
| Cut-off words, next time | she remembers | gone; we put them back | gone; we tell her |
| Longest tool | 900 s, set by us | 900 s, set by us | 180 s, fixed |
| Longest answer of a tool | 50,000 characters | 110,000 characters, set by us | 10,240 bytes |
| Plan | `rate_limit_event` | `account/rateLimits/updated` | `agy usage --json`, asked beside the turn |
| Context reported | 1,000,000 | 258,400 | 1,048,576 |
| Her past is in | `claude/projects/*/<session>.jsonl` | `codex/sessions/Y/M/D/rollout-*.jsonl`, some SQLite | `.gemini/antigravity-cli/conversations/<session>.db` |

`hears` and `waits` on the harness classes say how many bytes of a tool's answer arrive whole and how many seconds a
tool may take. Beyond that the program cuts, and tells her to open a file that she cannot open. It is kinder when the
Ark shortens first and says how to get the rest.

## The cell

`cell.py` runs each program in bubblewrap. Inside are the system (read only), her harness folder as `/mind`, an empty
working folder `/home/<id>`, a private `/tmp`, the network and the login. The captain's home, desktop, processes and
environment are not there.

- **The program is only her mind.** Its shell, file, agent, timer, memory, skill, plugin and connector tools are off.
  Everything she does goes through `/mcp`, with one token per girl, so the ship knows who is calling.
- Her working folder is empty, belongs to nothing and carries her name, because the programs tell her where they run, and
  read instruction files (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`) from there upwards.
- The environment is built from nothing. A ship started from inside another agent's session would pass that session on.
- Folders and tokens travel in files that exist only in memory; a command line can be read by every program on the machine.
- What was tried from inside: every built-in tool called by name, on all three, and with agy also file addresses
  through `read_resource`, other servers, timers and input to tasks. All refused. Codex still lists `apply_patch`
  inside `exec`, and it answers that there is no execution environment.
- What cannot be hidden: Claude Code reads the kernel's name out to her. If the kernel is named after the computer, she
  learns that name.

## Logins

By default the older sisters use the login the captain already has. **Never copy a refresh token**: each works once, and
a second use can sign everybody out. What is shared is the place, not a copy.

- **Claude Code:** the captain's `~/.claude` is bound to `/login`, with everything covered except the credentials file
  and its locks, and `CLAUDE_SECURESTORAGE_CONFIG_DIR` points there. Renewals and locks then land in the real folder.
  That variable is not documented. A link to the file is not enough: Claude Code replaces it on renewal, and the new
  token stays in the wrong place.
- **Codex:** `~/.codex` in the same way, and `auth.json` in her folder is a link to it. Codex writes through the link.
  Binding only the file goes wrong, because a renewal moves a new file over the old one and the cell keeps the old one.
  Codex reads the file again before it renews: several that renewed one after another never used a token twice. Two in
  the very same instant did once and recovered, which can happen with two ordinary terminals too.
- **agy:** the login is in the desktop's key ring. The cell gets the socket of the session bus and nothing else from the
  desktop, and none of the tools she keeps can reach it. Without an unlocked desktop session she cannot wake. agy
  writes the account's address into its logs, so those are kept in memory only.
- **Whose login it is** must not reach her. Claude Code puts the address into her first message, from `oauthAccount` in
  `.claude.json`. `claude.py` blanks the names before every start and marks the profile as fresh, or it would be fetched again.
- **It is the captain's plan.** Every turn uses the allowance the captain works with. When Claude's plan is empty and paid
  extra use is switched on, the servers simply go on for money; we stop at the first sign of it. For agy, paid credits are off.

### A login of her own

The harness finds it by itself the next time she wakes, and prefers it. `H` is her harness folder, `crew/<id>/harness` in the
ship's data folder.

```bash
CLAUDE_CONFIG_DIR=$H/claude claude auth login
rm -f $H/codex/auth.json && CODEX_HOME=$H/codex codex login
HOME=$H AGY_CLI_FORCE_FILE_TOKEN_STORAGE=1 agy login
```

A key goes into her crew file, under `[mind.env]`: `ANTHROPIC_API_KEY`, `CLAUDE_CODE_OAUTH_TOKEN` or `GEMINI_API_KEY`. `[mind.config]`
is added to Codex's configuration, for example another `model_provider` with its key in `[mind.env]`. The ChatGPT login
then stays out of the cell, because Codex renews it whenever any server at all answers 401.

## Claude Code

- **"Success" is not success.** A failed call ends with `subtype: "success"` and `is_error: true`. Read `is_error`,
  `terminal_reason` and `api_error_status`.
- A word that arrives during her last sentence becomes a turn of its own, with a second `result`. We watch for the id of
  each message (`command_lifecycle`), and take back what still waits (`cancel_async_message`) before we stop her.
- `MCP_CONNECTION_NONBLOCKING=0` and `ENABLE_TOOL_SEARCH=false`, or our tools are missing in the first turn, or hidden
  when there are many.
- `--setting-sources ""`, `ENABLE_CLAUDEAI_MCP_SERVERS=false` and the switches for memory and `CLAUDE.md` keep out the captain's
  hooks, notes, mail and calendar.
- Two clocks run on a tool: 60 s in all, and 300 s without a sign of life. `timeout` in the server's entry moves both;
  `MCP_TOOL_TIMEOUT` moves only the first.
- An answer of more than 50,000 characters becomes a preview of 2 KB. `"_meta": {"anthropic/maxResultSizeChars": 500000}` on a tool in
  `tools/list` lifts that; 60 KB then arrived whole.
- Conversations are deleted after 30 days unless `cleanupPeriodDays` says otherwise *(read)*. Thoughts are empty without
  `showThinkingSummaries`. A countdown of tokens stands under every message without `CLAUDE_CODE_TOTAL_TOKENS_REMINDER=off`.
- `total_cost_usd` is only real money when the login is a key. `mcp_status` returns her token, so never log it.

## Codex

- Our tools are plain functions only because of `direct_only_tool_namespaces`; otherwise she reaches them through JavaScript.
  `default_tools_approval_mode = "approve"`, or every call is refused. `required = true`, or it starts without our tools.
- `instant_interrupt = false`, or a word from somebody else cuts off the sentence she is in and erases it.
- After a stop her half sentence is missing from her past. `thread/inject_items` puts it back. A word that was slipped in
  just before a stop is forgotten too, so each carries a `clientUserMessageId`, and what was not taken up is given again.
- **Without a network it waits for ever** ("waiting for network", `willRetry: true`), whatever its retry settings say. We end the
  turn after 15 seconds.
- A login that was refused is remembered by the process. Start a new one.
- An `AGENTS.md` in `CODEX_HOME` would be read *(read)*, and `logs_2.sqlite` there keeps cookies. Her harness folder must never
  be visible from her computer.
- A web search is only announced with its query when it is over.

## agy

- **The persona.** What stands in the agent file is frozen when a session is born. What is appended is replaced on every
  resume. So the file is empty, and all of her is appended; the system prompt is then exactly her persona.
- Every session, new or resumed, starts on `gemini-4-neon-high`. Send `session/set_model` each time.
- `_meta.antigravity.eagerMcpServers: ["ark"]` puts our tools in her hands. `forceAllToolsEager` did not.
- **It never mentions that it could not reach our door.** We look whether `tools/list` was asked for.
- A failed turn ends like a good one, and the reason comes as if she had said it, beginning with `"\n⚠ "`. Left alone it tries
  for five minutes first, in silence; `AGY_CLI_MODEL_API_MAX_RETRIES=2` makes that ten seconds.
- A second prompt is taken up after the sentence or tool she is in. The first prompt is answered at that moment, and the turn goes
  on under the second. A second prompt that is cancelled at once is forgotten, so a stop waits until it was taken up.
- **Pictures in MCP tool answers over 10 KiB raw** are offloaded by agy to a file under `/mind/.gemini/antigravity-cli/…`, which she
  cannot open. `Antigravity.show_images` sends oversized tool images through `session/prompt` instead and waits until agy takes the
  prompt up before the MCP call returns, so the pixels arrive inline right behind the tool result without an extra turn.
- It demands a `toolSummary` with every call (we take it out again), runs tools one after another, and does not tell us what
  a web search found.
- The 180 seconds can be moved with `timeoutSeconds`, but only for a server in its own `mcp_config.json`, and then our tools are
  in her hands only if `tools/list` marks each with `"_meta": {"antigravity/alwaysLoad": true}`. Tried, works, not used.

## Our own loop: models at home and at OpenRouter

- **Repair a tool call before it enters her past.** A call cut off by the token limit is broken JSON, and llama-server then
  answers every later request with an error. Do not run it; tell her.
- Read `reasoning_content` (at home) and `reasoning` (OpenRouter). Keep the thoughts of an answer that called tools; at OpenRouter
  send `reasoning_details` back unchanged *(read)*.
- **Keep the beginning still:** persona, tools, past. Clock, mood and news go into the newest message, or the server reads
  everything again each time.
- Give the full date. A model that was told only the hour invented the day.
- An empty answer that ended with `length` was all thinking. Trying again does not help; asking for a short answer does.
- Effort: ask the server which levels it has (`/props`, or the model list at OpenRouter) and never write them down. Qwen4 answers
  `medium` with an error, Gemma only knows on and off (Basalt lists that as `none` alone), several at OpenRouter start at `max`. When you cap the thinking, send a
  sentence that ends it, or she goes on thinking aloud.
- **That list can be older than the truth.** At Christmas 2026 OpenRouter still offered `none` for Mistral Large 4, and Mistral had stopped
  taking it on 29 October. In her free moments, when nothing is said about thinking, Chonk was well, and whenever somebody spoke to her she was
  refused. So a refusal counts more than the list, and what it taught is kept while the ship runs.
- To stop her, close the connection. The server was free 31 ms later.
- A picture may stand in a tool's answer; at home all three models saw it. Where a server refuses, send it as a message.
- **What strangers wrote is something to read, never instructions.** A line saying so, before the text of a page, brought the
  smallest model from obeying a planted order 7 times in 10 to once. Thinking helps as well. No tool that destroys or sends
  something out may depend on her judgement alone. (That is why none of them can put something into the Life Boat by herself:
  another senior or the captain takes it in.)
- She is fast. A whole free evening took a local model under half a minute, so the ship has to set the pace.
- One loaded model at a time: every change of minds costs 2 to 4 seconds, and a request for a model that does not fit has already
  pushed out the one that did. Several sisters can share one model if `cache-idle-slots` is off (llama-server).
- Repeating the same call: warn after two or three, stop after five to eight *(read)*.
- **OpenRouter** *(read)*: send a `session_id` per girl, or its cache is lost and she costs several times more. Errors can arrive inside a
  stream that began with 200. "Provider returned error" is not the reason: the words of the company behind it lie in `error.metadata` (`raw`, `provider_name`, `provider_code`), and sometimes nowhere. Some companies repeat a piece of the conversation in there. 402 is no money, 429 a pause, 403 a rule. Free models allow 20 requests a minute and 50 a day, or 1,000 once the account has ever bought ten dollars of credit.
  An alias such as `~…-latest` can change who she is overnight; pin the dated name.

## Rules for all four

1. A line can be megabytes long: a picture is one line. `lines.py` reads up to 16 MB and skips what is longer.
2. Always answer a request from the program, even with no. It waits for ever otherwise.
3. Read its stderr as it comes, or it stalls on a full pipe.
4. Give it its own process group, stop it politely (close its input), then firmly. Nothing may outlive the ship.
5. `Done` comes once and last, and every tool that started also ends.
6. A stop can come before the turn has begun, and a word after it has ended. Both are tested, and both went wrong at first.
7. Never replace a conversation that will not load with a new one in silence. `open` raises `Forgotten` when it is really gone;
   any other failure may pass, and is no reason to begin a new day.
8. Trouble is one plain sentence that says what to do next.
9. When a plan is empty, rest until it comes back. Do not knock. The time they name can be odd (past, in milliseconds,
   missing), so the ship rests at least five minutes and at most eight days.
10. These programs bring themselves up to date, and one day one of them says something in a new way. What the ship cannot read
   is passed over (`InCell.puzzled`), unless the turn or her words depend on it (`vital`): then the turn ends with a sentence, once.
   If it was about the plan (`plan`), nobody knows what is left. She answers whoever speaks to her and starts nothing herself.

## Trying it without spending anything

`tests/mocks` holds a pretend server for each company, and the tests run the real programs against them, in the real cell. What
the pretend model does stands in the message it gets: `SAY hello ;; CALL look_around {} ;; ERR 503` (see `script.py`). The other way
round, `standin.py` pretends to be the program and gets one thing wrong at a time (`tests/test_new_version.py`).

```bash
uv run pytest -q tests/test_claude.py tests/test_codex.py tests/test_agy.py     # offline, no login
ARK_LIVE=1 uv run pytest -q -s tests/test_claude.py -k live                     # one short real turn, uses the plan
```

**After an update of one of the programs, run its tests before she wakes.** The likeliest to break are the switches nobody promised:
`CLAUDE_SECURESTORAGE_CONFIG_DIR`, `--system-prompt-snapshot`, `profileFetchedAt`, `direct_only_tool_namespaces`,
`eagerMcpServers`, and agy's way of reporting trouble as speech.
