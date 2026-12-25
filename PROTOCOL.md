# Sub-task dispatch protocol

**The rules an agent must follow live in `skills/dispatch-protocol/SKILL.md` — one live
copy.** This file holds the mechanics around them: file conventions, what the hook
enforces, the honest gaps, and how resume works.

## 1. Files in a task folder

`<task_root>/<YYYYMMDD-HHMMSS-task-name>/` — `task_root` defaults to `Memory/tasks` under
the repository root; the gate creates it at `SessionStart`. Override with
`dispatch.task_root` in `config.json` or `<repo>/.claude/dispatch-guard.json` (`null` =
compatibility detection: first existing of `Memory/tasks`, `.agent-tasks`, `tasks`).

| file | contents |
|---|---|
| `progress.md` | one row per sub-task: agent, model, status (`pending`/`running`/`done`/`failed`), output path. ⚠ A fifth status, `delegated` ("handed to another account"), was listed here until 0.63.2 with nothing that produced it; the owner withdrew that flow on 2026-09-21 |
| `prompts*.md` | every sub-task's full prompt, written before any dispatch — each stating its `subagent_type` **and the capability that prompt needs from it** (`← needs Write: it must create its own report`) |
| `agent-NN-<subtask>.md` | one report per sub-task, numbered to match `progress.md` |
| `PARALLEL-APPROVED` | present only when the owner approved concurrency |
| `HANDOFF.md` | required from PACE onward — past the soft threshold a dispatch is refused without a current one (`require_handoff_past_soft`, since 0.35.0; relaxed bands since 0.68.0) — and acted on at STOP; the resume's only input. ⛔ **It must say WHO the session is** — a role or call sign AND the session id. Since 0.69.0 the alarm wakes the window that armed it; only with `resume_headless: 1` and no window to wake is the resume a FRESH `claude -p` with a NEW id (never `--resume`: ~95k tokens/MB at zero cache read), and then the successor can only keep a name this file gives it. `handoff_warnings()` says so when it is missing |

## 2. The approval files

`PARALLEL-APPROVED` — recognised forms only: `parallel <n>`, `N=<n>`, `平行<n>`. Anything else — including a bare
integer — approves nothing. **Do not relax the parser**: the first version took the first
integer anywhere in the file, so a record starting with a date (`2026-08-26 owner approved
平行2`) parsed as 2026 and nearly granted sixteen concurrent sub-tasks.

The file is not a barrier — an agent can always write one itself (it has). It makes the act
deliberate and leaves a trace: it **expires** (`approval_ttl_min`, default 60), it is
scoped to the named task folder, and each use logs one line
(`APPROVAL-USED n=… age=… says='…'`) — read that line to tell an owner-given approval from
an inferred one. Only a literal count in an owner message is an approval.

**`MODEL-APPROVED` (0.70) is the same shape, for a model above `max_model_price`.** Forms:
`model <name>`, `MODEL=<name>`, `模型 <name>`. The name is PRICED (`model_price()`) and becomes
the ceiling for that dispatch — at or below the approved model passes, so an approved `fable`
also covers the `opus` the agent falls back to — and a name that does not price (`mythos`, a
typo) is logged `MODEL-APPROVAL-UNKNOWN` and **ignored**, never a pass for every model (the
ADR's round-2 blocker: this file an agent can write itself). Same session, same
`approval_ttl_min`, same task-folder scope, one `MODEL-APPROVAL-USED model=… approved=…
age=… says='…'` line per use. It cannot be pre-staged for a fresh headless run (it must be
newer than the session), and its reach is every dispatch in that folder at or below that price
for the TTL. Only the owner's words naming a model are an approval; the attended route needs no
file — the permission dialog is the owner's act (§3).

## 3. What the hook enforces

`hooks/dispatch_gate.py` runs on `SessionStart`, `UserPromptSubmit`, `PreToolUse`, `Stop`,
`PostToolUse`, `PostToolUseFailure`, `SubagentStop`, and binds sub-tasks at every depth (their dispatches hit the same hook).

| behaviour | mechanism |
|---|---|
| (N+1)th concurrent sub-task refused | N atomic `O_CREAT\|O_EXCL` slot claims, released on `PostToolUse` — **and on `PostToolUseFailure`**, and for an `Agent` call the harness launched in the background (`isAsync: true`, the default since Claude Code 2.1.299) on that agent's `SubagentStop` once no background work of its own is still running (0.75.7, `Memory/tasks/20261021-094254-harness-background-agents/`), or at once on a successful `TaskStop` of that agent (0.78.1, `Memory/tasks/20261112-1440-taskstop-release/`). `PostToolUseFailure` is the event a FAILED tool call fires instead (measured against Claude Code 2.1.251: same `tool_use_id`, and `PostToolUse` never arrives). ⚠ A dispatch that dies with no event at all keeps its slot until `slot_ttl_min` (default 30) reclaims it, and until then the refusal reads exactly like the rule working. Two such cases are known: the whole turn lost to an API error, and an `Agent` call with an invalid `subagent_type`, which fires **neither** terminal event while the turn carries on (measured 2026-09-02). ⭐ So the refusal names every holder, its age, and the minute it clears itself: the answer is to wait, never to delete a slot file. ⛔ And the refusal prints even when that note cannot be built — the note goes through `safe_held_slots_note()`, which logs `HELD-NOTE-FAILED` and returns blank, because a hook that crashes before it prints has ALLOWED the call (0.56.1 did exactly that with a huge `slot_ttl_min`). ⚠ Needs Claude Code **2.0.56** or later: an earlier build does not know `PostToolUseFailure`, and one unknown event name silences every hook of the plugin. The 0.70 ask route — `permissionDecision: "ask"` honoured, `updatedInput` riding along with it, `agent_id` present in a sub-agent's payload — was measured on **2.1.278** (`Memory/tasks/20261006-105702-over-price-ask/PROBES.md`) |
| background dispatch refused | `run_in_background` in the tool input |
| dispatch before a plan was written this session refused | newest `prompts*.md` vs session start stamp |
| mass-spawn tools refused | deny by tool name |
| dispatch refused at the hard usage threshold — and in the NET zone, a STOP relaxed to GO near the reset, where the session keeps working but dispatches nothing | the verdict; the NET zone through `relaxed_stop` (the refusal tells the agent to rewrite HANDOFF.md and continue itself) |
| past the soft threshold, a dispatch refused without a current `HANDOFF.md` in its task folder — at PACE, STOP, and both bands relaxed near the reset (0.35.0; relaxed bands 0.68.0) | `require_handoff_past_soft`, default true. `handoff_state()` judges the file named by the prompt's task folder: present, at least 200 characters, and newer than the session stamp; missing, placeholder and stale are refused with different messages because the remedies differ. A prompt that names no task folder skips this check (the plan check has already refused it). ⚠ With `brake_on_usage` on, a dispatch at plain STOP is refused earlier by the usage brake, so this refusal is what an agent MEETS from PACE onward |
| a resume is armed when a turn ENDS at PACE/STOP with a HANDOFF.md this session wrote | the `Stop` hook and every PACE/STOP `UserPromptSubmit` call `arm_from_handoff()`: the candidates are the task folders whose HANDOFF.md THIS session wrote — recorded on `PostToolUse` from the Write/Edit `file_path` or a Bash redirect (`state/<sid>.handoff-written`), never inferred from mtime (a `git checkout` gives every tracked file mtime=now; measured) — then `handoff_state()` must say "ok" (present, ≥ 200 chars, mtime ≥ the session stamp); no stamp or no recorded write → nothing, logged; the newest usable wins; `maybe_auto_arm()`'s guards (de-dup on THIS session's `resume/<session>.json`, 300 s spawn floor, off switch) apply; one `systemMessage` names the folder and the wake time. ⚠ A PACE prompt KEEPS the alarm; a GO prompt cancels it (`stand_down_resume`) and clears the spawn floor so the next PACE turn end can re-arm. ADR `Memory/tasks/20260902-142400-auto-arm-on-stop/` |
| one of this plugin's skills invoked → `⭐ <skill> ACTIVE — dispatch-guard saw the skill invoked` on the screen (0.71.0) | `PostToolUse` on `Skill`, right after the invocation is recorded: a `systemMessage` for `dispatch-protocol`, `unattended-work` and `cowork`, spelled bare or with the `dispatch-guard:` prefix — never for another plugin's skill sharing a bare name. ⭐ It proves the CALL happened, nothing more; the `ACTIVE` line `unattended-work` has the agent print is the agent's claim (measured 2026-10-07: printed twice with no `Skill` call). Since 0.72.1 `cowork`'s line, on the same line, adds the tip `/rename <project>-<role>` for the PERSON (only a person can run it): measured in this machine's transcripts, `/rename` sets the name peers message within seconds, the default `<project>-<xx>` changed its last two characters while sessions slept, and a name with a space was not used. Since 0.72.2 the tip ends with the session's current name, read from Claude Code's session registry `<CLAUDE_CONFIG_DIR or ~/.claude>/sessions/*.json` (the entry whose `sessionId` is this payload's, newest `updatedAt` first; only `*.json`, never the `*.key` files beside them, nothing logged) — an undocumented format (measured on Claude Code 2.1.296: `name`, `nameSource` `derived` / `user`), so anything unreadable says "could not be read", never a guess. Log `SKILL-ACTIVE-NOTICE <skill>` |
| the session's OWN model costing more than `max_model_price` is asked about once per start, and at every later switch onto such a model (0.86.0; a `/model` switch in mid-session since 0.86.1; ADR `Memory/tasks/20261210-212950-session-model-price-reminder/`) | at the gate's ALLOW exits of the first PreToolUse after a `startup`/`resume` SessionStart (which writes `state/<sid>.model-epoch`; compact does not, and clear writes an already-settled one only for an id that has none, since /clear may hand out a new id): the newest assistant `message.model` in the transcript's last 256 KiB, priced with the same table. Over it: `permissionDecision: "ask"` when attended, not declared unattended and `permission_mode` is not `dontAsk`; otherwise a `systemMessage` plus `additionalContext` note. Never a deny, never on `Agent`/`Task`, never for a sub-agent (`agent_id`); any other decision of the gate on that call stands and does not use it up. Settled by an exclusive `state/<sid>.model-checked-<epoch>` marker that names the model; after that every PreToolUse that reaches an ALLOW exit (so not `Agent`/`Task`, not a sub-agent's, not a refused call) compares the newest model with it (about 1 ms), and a different one is a switch: it is checked the same way, claimed by an exclusive `state/<sid>.model-switch-<epoch>-<n>` file (parallel calls give one dialog) and written into the marker as the model now in use (atomically; an empty read waits for the next call, and a claim whose marker never caught up - a crash in between - is adopted, so the start does not go silent) - so a switch back onto a dear model approved earlier is asked about again, while the settled marker /clear writes adopts the first model it sees without asking. Logs `MODEL-REMIND-OK` / `-ASK` / `-NOTE` / `-UNPRICED` / `-FAILED` |
| a switch onto a model above `max_model_price` holds the next prompt once; a dear start is warned; the second prompt of an unsettled dear start is held once (0.87.0; ADR `Memory/tasks/20261211-130500-price-check-at-prompt/`) | `PostModelSwitch` (no sub-agent) records `state/<sid>.model-current` = `<to_model>\n<epoch>` (`MODEL-SWITCHED`). UserPromptSubmit, when the session can answer (attended, not declared unattended, `permission_mode` not `dontAsk`): the model is that record when it belongs to this start, else the transcript's newest; over the limit and the start not settled for it (no marker, or one naming another model; a /clear adoption counts as settled) -> `decision: block` once with the price (`MODEL-PROMPT-HELD`, `model-prompt-held`); the next prompt on that model settles the start through `model_reminder`'s own claim, silently (`MODEL-REMIND-RESENT`); an unwritable hold record holds nothing. SessionStart startup/resume/clear drops both files. Start warning: the SessionStart payload's own `model` first (it includes `--model`); without it, startup reads `ANTHROPIC_MODEL`, else the settings `model` (project local, project, user), resume the transcript; over the limit -> the `systemMessage` carries the warning in the price frame on lines of its own (`MODEL-START-WARN`). All three price texts (the hold, the first-tool dialog, the start warning) wear one frame since 0.87.1: a bar of 3 U+1F4B2 + 21 U+1F7E5 + 3 U+1F4B2 above and below, each line opened by 3 U+1F6D1 and a space and closed by 2 U+1F4B8 - colour emoji are the only styling VS Code keeps in hook text. ⛔ `PreModelSwitch` is not registered: measured in VS Code 2.1.341, its `ask` refused the switch outright, with no dialog. Never a deny; never for a sub-agent |
| a claude-mem memory search with no project is scoped to this session's project (0.72.0) | `guard_claude_mem_project`, default true. PreToolUse on `mcp__plugin_claude-mem_<server>__search` / `__timeline` (or a server named `claude-mem`; `plugin_claude-mem-cowork_…` does not match): no `project` → the project claude-mem recorded for this session, read read-only from its database's `sdk_sessions` by the payload's `session_id`, returned as `updatedInput` with **no** `permissionDecision` — measured, the permission prompt is left as it was, while `allow` would skip it (task `Memory/tasks/20261007-081315-claude-mem-search-project-scope/`). The open is `mode=ro`, plus `immutable=1` unless both `-wal` and `-shm` already exist: measured, a plain `mode=ro` open of a WAL database without them creates both. A named `project` is kept; `project: "*"` is removed — on **any** claude-mem tool, since the gate's own note teaches it and claude-mem matches a literal `*` against nothing; an anchored `timeline` and a call with `projects` get no project filled; the model is told once per session and agent. No claude-mem → the rule never matches, nothing is read or written. PostToolUse logs `CLAUDE-MEM-SCOPE-APPLIED` / `-DROPPED` for a completed call. Logs `CLAUDE-MEM-SCOPED`, `-ALL-PROJECTS`, `-PROJECT-KEPT`, `-ANCHORED`, `-PROJECT-UNKNOWN`, `-SCOPE-OFF`, `-SCOPE-FAILED`, and `ADVISORY(no-session-stamp) CLAUDE-MEM` before the session stamp |
| every dispatch refused until `dispatch-protocol` has been invoked | `require_dispatch_protocol`, default true; the `Skill` call is recorded on `PostToolUse`. `require_unattended_work` (default **false**) adds the second skill |
| a sub-agent's model costing more than the limit is **asked about, approved, or refused** (0.70; refused outright before) | `tool_input.model` priced with the catalog's published `pricing` tier, per MODEL — `max_model_price`, default **4** ($/M input) — since 0.86.0 the plugin setting (`CLAUDE_PLUGIN_OPTION_MAX_MODEL_PRICE`; absent, non-numeric, 0 or negative → 4; a `config.json` value is ignored and logged `CONFIG-IGNORED`) — narrowed by the `availableModels` settings allowlist (only when one is set). ⭐ Over it: a `MODEL-APPROVED` in the task folder (§2) → allowed; else `over_price` `auto` (default) → `permissionDecision: "ask"` — emitted at the END of the chain, so every other check runs first and the protocol block rides in `updatedInput` — when a person can answer, i.e. `CLAUDE_CODE_SESSION_ATTENDED` is not `0` AND the owner did not declare the run unattended (the `unattended-declared` marker, below); otherwise `deny`, as before. `ask` ignores the declaration; `deny` is the pre-0.70 behaviour. A model the gate cannot price is refused, never asked about. Measured 2026-10-06 (`Memory/tasks/20261006-105702-over-price-ask/PROBES.md`): a hook's `ask` is DENIED by the harness wherever nobody can answer (print mode, any permission mode, inside sub-agents), PROMPTS where a host can — `bypassPermissions` included — and the approved call runs with the updated input. Logs: `ASK-ELIGIBLE(model … attended=… declared=… over_price=…)` when the branch is chosen, `ASK-EMITTED(model … slots=…)` when the dialog actually goes out (a later check — plan, handoff, slots — can still refuse in between), `MODEL-APPROVAL-USED`. ⭐ The same limit is in `dispatch-protocol`, and the live table reaches the session's opening context and the injected block, so an agent reads them BEFORE choosing |
| a sub-agent returns without the file its prompt demanded → a note on screen and to the model | `guard_agent_report_file`, default true. The paths a prompt says to CREATE (a whole-word creation verb, then a `.md` path, within the same sentence **and** at most one line break) are resolved at `PreToolUse` and stashed in the slot; `PostToolUse` stats them (for a background launch: its final `SubagentStop`, on screen only). ⛔ **Advisory, never a refusal.** This half needs no knowledge of any agent's tool list, so it cannot go stale, and it catches an agent that COULD write and did not |
| a read-only `subagent_type` paired with a prompt that demands a file → a warning before it runs | same switch. A dated snapshot of the built-in read-only types, plus `tools:` read from `.claude/agents/<name>.md`; ⭐ **an unknown type says nothing at all**. ⚠ Names, not a rule derived from tool lists: `Explore` holds `Bash`, so a tool-list rule would have missed the incident this exists for |
| at PACE or STOP, one note on EVERY tool call — not only on a dispatch or a user prompt | `guard_wind_down`, default true. ⛔ **Advisory, never a refusal**, and once per level per agent (keyed by `agent_id`, because a sub-agent's payload carries the PARENT's `session_id`). It reads `usage.level()`, which is the verdict WORD without the burn projection — measured 0.471 ms against `verdict()`'s 28.99 ms. ⭐ It exists because the two places this used to fire from are both ABSENT from the kind of run that exhausts a window: measured 2026-08-31, 0% to 100% in 85 minutes with **zero** dispatches and no user prompt |
| a resume is armed even when the session never dispatched | the gate writes its own `HANDOFF.md` into `<state>/handoffs/<session>/` and arms against that absolute path. ⛔ **Into the plugin's state directory, never the repository** — `repo_root()` follows the shell's `cd` in a marker-less tree, so "one file" would have been N files in N directories. ⚠ It carries a banner saying no agent wrote it: measured, a 390-byte stub passes every mechanical check, so the banner is the only thing that tells a later session which kind it is |
| protocol reaches every sub-task prompt | the gate prepends it |
| every dispatch's outcome appended to `progress.md` | the gate writes it (append-only, never replacing the sub-task's own report) |

### Commands that fail silently

Same hook, same fail-open contract, **separate switches** — one key per guard, all defaulting
to `true`, read from the same places as the keys above (so `dispatch.*` in
`<repo>/.claude/dispatch-guard.json` sets them per project). Deliberately not one shared
switch: somebody will want the dispatch gate without the git gate.

| behaviour | key | mechanism |
|---|---|---|
| a `git commit` on a branch this session did not select is refused | `guard_commit_branch` | the branch recorded at `SessionStart` versus `git symbolic-ref` **now**, per commit — and matched anywhere in a compound command, because the measured failure was `A && git commit …` |
| `git add -A` / `.` / `--all` refused | `guard_add_all` | stage the paths you changed, by name |
| `git commit -m` refused | `guard_commit_message_file` | `-F <path>`; a message on the command line loses `()`, backticks and `::` to the shell |
| a search with its errors silenced is refused | `guard_silenced_search` | `2>/dev/null`, `2>$null`, `--no-messages`, and `-s` for grep only (for `rg`, `-s` means `--case-sensitive`) |
| a delete that **Claude Code itself holds for the owner** is refused first, with a rewrite (0.75.8) | `guard_held_delete` | Bash: `rm` of a relative bare-`*` path (`dir/*`, `*`, `./dir/*`, `"$D"/*`) in a command that also changes directory to a target Claude Code cannot resolve (relative `cd`/`pushd`, a `(cd …)` subshell, an MSYS `/d/…` target on Windows); PowerShell: `Remove-Item`/`rm`/`del`/`ri` of a path ending in a bare `*`. Heredoc bodies and quoted strings are data. Pattern globs (`dir/*.log`), absolute paths, `"${D:?}"/*` and quoted drive-letter `cd` pass — Claude Code runs them. Mirrors a Claude Code check measured on 2.1.291 (bypassPermissions does not clear it; one session waited 7.3 h): re-probe after an update |
| the **first** dispatch of a run the owner DECLARED unattended is refused when `unattended-work` was never invoked (0.70 — before, every session) | `guard_unattended_first`, `unattended_words` | the owner's prompt containing one of `unattended_words` (無人職守, 無人值守, 無人模式, 自動模式, 做完再叫我, `unattended` as a whole word not followed by `-` or `.` and a word character, so `unattended-work` and `unattended.py` do not count — the unattended-work skill's own trigger words, and a test keeps the gate's list a subset of the skill's) writes the session marker `unattended-declared` (log `UNATTENDED-DECLARED word=…`; it lasts until the session is started or restarted - 0.86.2, ADR `Memory/tasks/20261211-102234-unattended-cleared-at-start/` - and is re-written by the next prompt that says the word), and that prompt's hook output asks the model for the skill; the `Skill` call is recorded on `PostToolUse`; refused once, then allowed. An undeclared session is neither refused nor nagged (`CMD-ALLOW(guard_unattended_first no declaration)`). ⭐ Why the words and not "the skill is loaded": the nag itself had loaded the skill in 25 of the 26 sessions that dispatched here in 14 days, so it could not mean absence (owner, 2026-10-06) |
| a **Codex call** is refused while the Codex account is at its usage limit, measured from the Codex server, or while the owner switched Codex off (0.76.0) | `codex_gate` | reads `codex_usage.json` only, never probes inline; a stale cache starts `usage.py --codex-refresh` detached (at most once per 30 s, never when the switch is off). A call is `codex` (`codex.exe`/`.cmd`/`.ps1`, any path) in command position: at the start, after `;` `&&` `\|\|` `\|` `&` `(` a newline or a shell keyword, PowerShell's `&`/`.`, or inside `$( )` / backticks (3 levels) — comments, single-quoted text and quoted heredocs are data, unquoted heredoc bodies are scanned for substitutions. Passes: `--version`, `-V`, `-h`, `--help`, `help`, `login status`, `app-server generate-json-schema`. Not seen (allowed): `$VAR exec`, `bash -c '…'`, `xargs`, `sudo -u x codex`. The refusal names the reset time and says not to ask the owner. See section 8 |
| a **Codex call that names no account**, while CodexSwitch has accounts registered on this machine, is refused ONCE per agent (0.91.0; owner 「第一次擋下來」) | `guard_codex_account` | only a call whose home is the default (no `CODEX_HOME`; an `export`/variable form is "unknown" and passes); `login`, `logout`, `--help`, `--version` pass; not when the hook's own environment sets `CODEX_HOME`, when Codex is switched off, or with no or a garbled `<root>/registry.json`. The mark is per agent (`agent_id`), spent only when enabled and written. The refusal says to run `codexswitch.py quota --json` and call as `CODEX_HOME=<codex_home> codex ...`; sent again, the call goes through |
| sending the method that **spends a Codex reset credit** is refused, at every verdict (0.76.0; owner: never use them) | `guard_reset_credit` | shell: the command names the method's full path and some command in it is not a read (`grep` `rg` `cat` `head` `tail` `less` `more` `wc` `ls` `echo` `printf` `type` `select-string` `get-content`, `git grep/log/show/diff`); files: `Write`/`Edit`/`MultiEdit`/`NotebookEdit` text matching `method … : … <the method>` as a JSON-RPC value. Prose that names it passes. Best effort: a program that reads the method from a file is unseen |
| a **second session's claude-mem restart or stop within 5 minutes of the first** is refused (0.96.0; owner 「其他人…就不要處理」) | `guard_claude_mem_restart` | one registration per machine, `~/.claude/dispatch-guard/claude-mem-restart.json` (`DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR` overrides the folder): the first `restart`/`stop` is allowed and registered by the gate; another session id is refused until 5 minutes after the first registration (the holder's retry does not move the time); the holder and its sub-agents pass. Matched on the segment's command word only: `claude-mem` (any path, `.exe`/`.cmd`), `npx`/`bunx`/`pnpx`, `npm\|pnpm\|yarn exec\|dlx\|x` with options and `@version`, `worker restart\|stop`, `node`/`bun` running `worker-service.cjs` or `claude-mem-launcher.cjs`. `start`, `status` pass. Published with a hard link (one winner); a stale, garbled or future record is replaced under `claude-mem-restart.lock`. A busy file is retried for 1 s, then it fails open, logged `CLAUDE-MEM-RESTART error`; the off switch registers nothing. The keychain repair registers as `dispatch-guard-heal` and defers (`CLAUDE-MEM-HEAL deferred`). Placed after every refusing guard, so a refused command never registers. ADR `Memory/tasks/20261222-213623-claude-mem-restart-lock/` |
| `cd <relative> && …` warned | `guard_relative_cd` | `additionalContext` with **no** permission decision — an `allow` from a hook would suppress the user's own permission prompt |
| macOS: **WindowServer's mach-port count** near its limit (0.93.4; owner 「快到上限時自動擋住瀏覽器測試」, and: tell every agent at the threshold, ban no other tool) - at `windowserver_ports_warn` (150 000) every session is warned, at `windowserver_ports_stop` (200 000) every session is told to stop the "everyone stop" way. **Nothing is refused** (0.93.5: the 0.93.4 browser-command refusal was removed - owner 「拿掉擋瀏覽器指令」, browser work was a minority of the growth) | `guard_windowserver_ports` | The notice rides on EVERY tool's PreToolUse (beside the wind-down), once per session + `agent_id` + WindowServer pid + level, and on every prompt at the stop level; a sub-agent is told to finish its unit and report back. A refusal by another guard on the same call carries the notice (0.93.5). The switch now turns the notice off; it is not a `GUARDS` row, so `CMD-ALLOW off=` never lists it - switched off shows only as no `WINDOWSERVER(...)` lines. Measured with `top -l 1 -pid <pid> -stats ports` at most once a minute machine-wide (`windowserver-ports.json` in the state folder; a dead pid drops the cache). ⛔ Fails open: not macOS, no pid, `top` failing or unparsable - allowed, logged `CMD-ADVISORY(windowserver: …)`. Only a logout gives the ports back. ⚠ A session running when the update is installed keeps its old hooks until it restarts. ADR `Memory/tasks/20261218-221500-windowserver-port-gate/` (Amendment 2) |
| unpushed commits older than the one just made are reported | `guard_unpushed` | `git rev-list --count @{u}..HEAD` on `PostToolUse`; advisory only |
| a **rewrite of a file that declares itself append-only** is refused — `Write`, `Edit`, `MultiEdit` and the shell alike (0.63.0, the `cowork` skill's rule 3) | `guard_append_only` | the file's first heading contains `append-only` / `append only`, or an `<!-- append-only -->` comment stands on a line of its own, within its first 2 048 bytes — body text does not count, and neither does the comment mentioned inline (0.63.1: the 0.63.0 rule marked the cowork skill's own reading copy, whose rule 3 quotes the comment in backticks). A `Write` must start with the file's current text; an `Edit`'s `old_string` must be the end of the file, its `new_string` must start with it, and an `old_string` that occurs more than once is refused with or without `replace_all` (the tool edits one occurrence; the guard cannot tell which); in the shell, `> path` (quoted paths included), `sed -i`, `tee` without `-a`, `rm`, `truncate`, `cp` **onto** it, `mv` **from or onto** it, `Set-Content`, `Out-File` without `-Append`, `Clear-Content`, `Remove-Item`, `Move-Item` / `Rename-Item` (every operand, positional or named), `Copy-Item` **onto** it, plus `del`, `erase`, `move`, `copy` and the `2>` / `&>` redirects, with every leading `cd` / `Set-Location` / `pushd` REPLACING the cwd in turn when the path is resolved. An `Edit`'s single anchor occurrence must also be at the END of the file (a raw-unique anchor that is an earlier line would insert mid-file). `>>`, `tee -a`, `Add-Content`, reads and copies **out** pass; an unreadable file is logged `CMD-ALLOW(guard_append_only unreadable)` and allowed. A token the gate cannot expand (`$VAR`, `~`, a glob) is logged `CMD-ALLOW(guard_append_only unresolved)` and allowed |
| the **first write (any file tool) or commit** of a session that shares this repository with a **live peer** is refused **once**, until `cowork` is invoked (0.63.0) | `guard_cowork_first`, `peer_alive_min` (15) | another session's `state/<sid>.alive` younger than `peer_alive_min` minutes, whose recorded start `cwd` resolves (`normcase`d) to this call's repository root. Refused once per session (`state/<sid>.cowork-nagged`), then allowed; silent once the `Skill` call was recorded; the off switch logs `CMD-DISABLED` and does not spend the mark. Sub-agents share the parent's id and are never peers |
| after an **attended resume**, the first write or commit that is **not a re-check-in** is refused **once** (0.78.0; owner: 「強制」, because the injected reminder was measured to be skipped) | `guard_wake_checkin` | `cowork_wake_note` writes `state/<sid>.wake-checkin-due` at a SessionStart `source: resume` with a live peer or `cowork` used, when `CLAUDE_CODE_SESSION_ATTENDED` is not `0` and the payload has no `agent_id`; `/clear`, compaction, the alarm and idle gaps get the reminder only. A check-in is a board write carrying this session's id: a file-tool write to a path inside `cowork_checkin_dir` (else any repository path with a `checkin`/`cowork` component, `skills/` excluded) whose new text holds the id, or a `git commit` whose `git diff HEAD -U0` over those paths (working tree AND index, since the hook runs before a chained `git add`) adds a line with the id, or an untracked new file there that holds it. Anything else: the mark is removed and the call refused once. A git error keeps the mark and allows. Shell writes are not gated until the commit. ADR `Memory/tasks/20261112-074900-wake-checkin-enforced/` |

State is **queried, never parsed out of the command**: the branch guard asks git which branch
HEAD is on, and the command string only decides which question to ask. Every decision is
logged — `CMD-DENY`, `CMD-WARN`, `CMD-ALLOW(checked=… off=…)`, `CMD-DISABLED`,
`CMD-GUARD-ERROR` — because "no denial appeared" and "no guard ever ran" must not look the
same.

The brake sits on the dispatch because a refused tool call is not advice a model can weigh
away. The gate never blocks because the gate itself broke: every failure path exits 0 and
logs to `.claude/dispatch_gate.log` (fallback `%TEMP%/dispatch_gate_error.log`).

## 4. NOT enforced — the honest gaps

| gap | what to do |
|---|---|
| no usage data = no brake | usually self-clears (the gate forks a background refresh); every session saying NO-DATA = the fetch is failing — run `usage.py --fetch-now` |
| a prompt naming no task folder gets only a loose plan check | name the output file in every prompt |
| a prompt naming several task folders passes if any has a fresh plan | a narrowing, not an exact test |
| the plan check is a timestamp, not a reading | it catches forgetting, not cheating |
| the gate is per session | deliberate. Two sessions sharing one working tree is the `cowork` skill's subject — **one tree, one owner of the irreversible operations, a throwaway clone for a commit that cannot land here**; never a worktree per session (the owner's rule, and until 0.62.0 the branch guard's message said the opposite). The two cowork guards above cover the two rules a hook can see. ⛔ Across MACHINES they cover nothing: the heartbeat is a file in THIS machine's state directory, so a session on another machine is never a peer — the cross-machine rules (`cowork` rule 13, `reference/cross-machine.md`, 0.64.0) are advice with no gate behind them |
| a marked append-only file cannot be truncated, rewritten in place, moved or removed **by name** through the tools; a **copy inherits the marker**, so a second snapshot to the same name is refused | that is the rule — snapshot to a NEW name; the owner's own editor is unaffected, this is a hook on Claude Code's tool calls only |
| a program that rewrites an append-only file in place (`python fix.py board.md`, `dd of=`), removing the DIRECTORY that holds it (`rm -rf board`), or `cp X board/` / `mv X board/` with a directory destination, all pass unseen | the guard reads shell operators and file-tool inputs, never what a program does or what a directory contains — measured by code reviews A and C, 2026-09-21 |
| every LEADING `cd` / `chdir` / `sl` / `Set-Location` / `pushd` segment is applied in turn (case-insensitive) and REPLACES the directory the path resolves against; `cd -- x`, a subshell `(cd x && …)`, and a `cd` that FAILS followed by `;` or `\|\|` (the rest then runs in the OLD cwd) are unseen | a miss in the old cwd, never a false refusal (reviews C b3, D D3/D4/D5). A quoted redirect path containing `;` or `\|` is split by the operator splitter before the redirect regex sees it (review C, a1) |
| the frontmatter skip fires only when the block looks like YAML — after the opening `---`, blank and `#` comment lines, then a `key:` line; a Markdown `---` rule on line 1 followed by the marked H1 is therefore NOT skipped and the file IS marked. ⚠ An UNCLOSED frontmatter runs to the first later `---` line inside the 2 048-byte head and swallows what is between — on a `---`-separated board that can be the H1 | the `<!-- append-only -->` comment is the escape hatch that ignores all of it (reviews C e1, D D7/D8) |
| PowerShell's short aliases `ri`, `mi`, `rni`, `cpi`, `sc`, `clc` are unseen; `del`, `erase`, `move`, `copy` and the `2>` / `&>` redirects ARE seen but the user documents (SKILL.md) name only the shapes a reader would look for | the shell-string guard covers spelled-out cmdlets and POSIX names; the log names every allow (review D, D11) |
| the peer test sees only SAME-MACHINE peers — `.alive` lives in this machine's state directory, so a session on another machine never nags (0.64.0); within one machine it sees this session's root from the payload `cwd` (which follows `cd`) and a peer's from its START cwd; `.alive` files are pruned by count (20) at session start; an exited peer stays "live" for up to `peer_alive_min` | false negatives in a marker-less tree and beyond 20 sessions; one nag against a peer that just left — once, and R2/R5 in the ADR say what would change it |
| sessions started before the plugin was enabled are advisory only | self-heals next session |
| waking the live session (resume route A) can only be reminded, never enforced | act on the line `resume.py --arm` prints. ⭐ Route B (the OS task) IS enforced since 0.58.0: the `Stop` hook arms it for this session's fresh HANDOFF.md |
| the `Stop` hook does not fire on a user interrupt; a Bash write whose HANDOFF.md path is hidden in a shell variable is not recorded; the record holds a folder NAME, so a same-named folder in another tree could satisfy it | the next PACE/STOP prompt arms; the file tool is the documented route (unseen = nothing armed, logged); two arms for one folder de-duplicate through this session's `resume/<session>.json` |
| the alarm-cancel check runs only on `SessionStart`/`UserPromptSubmit` | an alarm can fire early inside a `PreToolUse`-only gap |
| the wind-down does not fire for a FAILED tool call | `PostToolUse` does not run for one. The gate does register `PostToolUseFailure` (since 0.56.1), but that branch only releases the dispatch's slot and records `FAILED:` in `progress.md`; it prints nothing, so the wind-down still does not fire there. ⚠ The note is on `PreToolUse` precisely so a failing loop still hears it, but a tool that fails after its `PreToolUse` produces no second chance |
| nothing prunes `<state>/handoffs/` | one small directory per session that reaches STOP without writing its own handoff |
| `NO-DATA` keeps the armed alarm | deliberate: not knowing is no reason to discard a backup |
| the full STOP→resume chain has never been staged end to end in one run | every stage measured individually |
| the command guards read a shell **string**, not a parsed shell | an operator or the words `git commit` inside a quoted heredoc can produce a false positive — the log names the command it refused |
| `git commit -a` / `-am` stages everything tracked and the add-all guard does not see it | `-am` is caught by the `-m` guard; a bare `-a` is not caught at all |
| `git -C <other-repo> commit` is judged against the branch of the session's OWN repository | the guard compares one checkout, the one the payload's `cwd` resolves to |
| the branch guard is satisfied by switching the shared tree | deliberate — a branch this session selects is legitimate; every switch is logged (`BRANCH-RECORDED`) |
| the relative-`cd` guard warns and never refuses | the shell's working directory persists between tool calls and the payload does not carry it, so the gate cannot test what the path will resolve against |
| the `unattended-work` check refuses ONE dispatch, then stops — and only in a run the owner declared unattended (0.70) | otherwise a broken skill loader deadlocks the session. Independent of `announce_unattended_work` since 0.70.1 (that switch silences only the SessionStart reminder; until then it silenced this nag and removed the skill from `require_unattended_work` too). ⚠ It is what asks for that skill in a declared run, since `require_unattended_work` is false. Turn that on and this never fires — the hard rule answers first |
| claude-mem's pause thresholds (0.93.0; 0.93.2 at the owner's first prompt) - asked once, written only on the owner's yes | `claude_mem_notice`, default true. 0.93.2 (ADR Amendment 1): the OWNER'S first prompt of a session (UserPromptSubmit; attended, no `agent_id`, not unattended-declared, not a peer message / task notification / gate wake prompt, not the PACE first-warning prompt or STOP - those are not counted), decided once per session (`state/<sid>.claude-mem-asked`); the machine record `claude-mem-threshold.asked` = `{sid, at}` under an O_EXCL lock, so only one of several sessions started together asks and a session started after it asks again until answered; on screen and to the agent; logged `CLAUDE-MEM-ASKED` / `CLAUDE-MEM-SKIPPED`. Before 0.93.2: an attended SessionStart without `agent_id`, claude-mem installed (`claude-mem@*` in `installed_plugins.json`), its four plan thresholds' effective values (claude-mem's own rule; an environment variable wins) not all 1, no recorded answer, and no reminder on this machine in 24 h (an O_EXCL claim): the agent is told to explain, teach the change and ask; a screen line too. `claude_mem_check.py --apply` (after the owner's yes) is the ONE write dispatch-guard makes into a claude-mem file: the four `CLAUDE_MEM_QUOTA_THRESHOLD_*` keys set to `"1"`, atomic, mode kept, no copy of the file, previous values kept for `--undo`; the overage key is never touched; refused when an environment variable overrides a key. `--decline`, an applied or undone choice, or thresholds already 1 end the question for good. ADR `Memory/tasks/20261216-020000-claude-mem-threshold-notice/` |
| claude-mem's lost-sign-in repair (0.95.0, macOS only) - stops and starts claude-mem's worker | `claude_mem_heal`, default true. The gate forks `claude_mem_check.py --heal` detached, at most every 5 minutes (`claude-mem-heal.spawn`), when claude-mem is installed. Trigger: the newest of claude-mem's own `[OAUTH ]` lines (yesterday's and today's `<data dir>/logs/claude-mem-*.log`, last 2 MB) is `macOS keychain lookup failed` with `exitCode=44` AND `searchListExitCode=44`, within 15 minutes, at or after the current worker's `startedAt` (`worker.pid`). Then `security find-generic-password -s <service> -a <account>` with no `-w` (existence only; owner approval 2026-12-19): 44 -> no repair, the owner is told to `/login`; 0 -> claude-mem's installed launcher (`claude-mem` on PATH or `~/.local/bin/claude-mem`, never npx) `stop` then `start`. A repair is judged by claude-mem's first `[OAUTH ]` line after it; at most one repair every 30 minutes; after 2 uncured repairs in a row none until claude-mem logs a success by itself. State `claude-mem-heal.json`, the lock, the spawn mark and the note live in `~/.claude/dispatch-guard/` - ONE per machine like claude-mem's worker, whatever the session's state directory, so no number of sessions or test runs multiplies the repairs; `DISPATCH_GUARD_CLAUDE_MEM_HEAL=0` turns all of it off (the test suite sets it); the owner is told at the next prompt (`claude-mem-heal.note`, screen and agent); logged `CLAUDE-MEM-HEAL`. `claude_mem_heal: false` tells, never restarts. It writes no claude-mem file. ADR `Memory/tasks/20261219-083712-claude-mem-keychain-heal/` |
| the scratch disk (0.97.0; owner 2026-12-25) - the only thing here that can DELETE files nobody asked about in that moment | Layer 1: a main session's Write/Edit/redirect of `<task_root>/<task>/HANDOFF.md` or `RESULT.md` adds a note listing that task's units under `scratch_root` (`scratch_note`, default true; >= 100 MiB, again at +1 GiB; the walk stops at 2 s). Layer 2: the gate forks `scratch_expire.py --run` detached, hourly (every 10 min while the wait runs), only where the machine's config names `scratch_root` or `temp_expire_dirs`. Under `scratch_low_gib` 30 every session and agent is told once (screen line for the owner); 60 min after the FIRST notice of this low period (`scratch-expire.told`; a gap over 2 h between runs starts a new period) `scratch_emergency: "delete"` deletes units untouched for `scratch_min_age_days` 3 (newest mtime or ctime of anything inside), oldest first, until `scratch_target_gib` 50; it stops when 20 GiB of deletions freed under 1 GiB (until the disk has recovered), or when the mode is switched off. Default `"list"` writes `scratch-expire-would-delete.txt` and deletes nothing. `temp_expire_dirs` (default none) with `temp_expire` `"list"`/`"delete"`/`"off"`: once a day, entries untouched for `temp_expire_days` 7, whole or not at all; only `claude-<uid>/<project>/<session>` is opened; loose `*.lock` / `*.pid` files stay. ⚠ A temp entry only READ for 7 days goes. Never: a `.dispatch-guard-keep` folder, through a link, into another mounted volume, a folder with a socket, git-tracked files, a root without its marker. ⛔ All deleting keys are read from the per-machine `config.json` only. A folder that is only READ for 3 days looks unused: mark it. With no session running nothing runs. Log `scratch-expire.log`; `scratch_expire.py --status` / `--dry-run`. ADR `Memory/tasks/20261225-120541-cache-disk-expiry/` |
| the claude-mem scope (0.72.0) reads claude-mem's **internal schema** | `sdk_sessions.content_session_id` and `.project` in claude-mem 13.34.2. A later claude-mem that renames them makes the lookup fail: logged `CLAUDE-MEM-PROJECT-UNKNOWN … sqlite OperationalError: no such table: sdk_sessions` (or `no such column`; a held lock reads `database is locked`), the call left unscoped (fail open). Chosen over re-implementing claude-mem's naming rule, which would disagree silently whenever claude-mem changes it |
| claude-mem searches that stay unscoped (0.72.0) | a session claude-mem has not recorded (3% of recent sessions on the owner's machine had no row); claude-mem's server runtime (no local row — and there a removed `*` reaches the server, which scopes it to its own `CLAUDE_MEM_SERVER_PROJECT_ID`, not to every project; a server session that fell back to the worker does have a row, gets the project, and is then answered by the worker); a tool name outside `plugin_claude-mem_…` / `claude-mem`; `npx claude-mem search` and the claude-mem-cowork plugin's Bash search (neither can take a project); a project the model names, even a wrong one or claude-mem's own `my-project` placeholder — kept as given, since claude-mem resolves names across seven columns and dispatch-guard cannot tell "unknown" from "another project". With the guard off or before the session stamp, `project: "*"` reaches claude-mem as a literal project name (what claude-mem returns for it was not measured) |
| the claude-mem scope's prompt behaviour was measured through the SDK host, not the interactive UI | `updatedInput` with no decision kept the permission request (manual mode) and showed the scoped input; another PreToolUse hook returning its own decision on the same call was not measured — `CLAUDE-MEM-SCOPE-DROPPED` is the line that would show the scope being displaced |
| the over-price **dialog itself** (0.70) is unmeasured in the interactive UI | the SDK host route was measured (PROBES.md P6b/P6c); the VS Code / terminal dialog, its rendering of a multi-KB `updatedInput.prompt`, and whether it shows `permissionDecisionReason` are what the first real over-price dispatch in an attended session will show. If the dialog never appears the result is today's behaviour: the harness denies the ask (ADR R1) |
| a denied, interrupted or auto-denied ask fires **no Post event** (measured, PROBES.md P7), so its slot has no release | the slot is marked `asked`; the next parent-level dispatch (no `agent_id` in the payload) releases any `asked` slot older than **10 s** (`RELEASE(ask unresolved) id=… age=…s`) and goes on; a sibling dispatch of the same message, inside the window, is refused slots-full as always. The window is a heuristic with no sibling timing behind it; `slot_ttl_min` is the backstop, and `RELEASE-MISS(returned, no slot held) id=…` on a later return is the line that says the window was wrong (ADR R2) |
| an attended session whose owner is away and never declared the run unattended **stalls at the dialog** until they return | the declaration is the owner's words (`unattended_words`), per session, never cleared by a later prompt (a mid-run message adds work, it does not end the run) but ended by a session start or restart (0.86.2: SessionStart `startup`/`resume` removes the marker, logs `UNATTENDED-CLEARED` and says so on screen; compact and /clear do not; the 7-day state sweep also removes a stale one); to be asked again that session, name a cheaper model, write `MODEL-APPROVED`, or set `over_price: "ask"`. A false match — the word in another sense — costs a refusal, which is the pre-0.70 behaviour (ADR R3) |
| the skill requirement CAN deadlock a session if the skill registry is broken | stated rather than hidden: that is what `require_dispatch_protocol: false` is for, and it belongs to the owner. The refusal does not name it, because a rule that names its own off switch gets switched off. ⭐ From the third refusal in a session the message names the other possibility — that the harness is not reporting `Skill` calls at all |
| the gate cannot tell an INVOKED skill from an ADOPTED one | the `Skill` tool call is recorded, and since 0.71.0 announced on the screen (`⭐ <skill> ACTIVE`); whether the agent then followed the skill is not knowable from a hook. `unattended-work`'s own ACTIVE line, printed by the agent, is a claim and not proof — a model printed it twice on 2026-10-07 with no `Skill` call, in a resumed session repeating its own history |
| the demanded-file check reads a prompt with a REGEX, and a deliberately conservative one | a whole-word creation verb, then a `.md` path within 200 characters — the reach stops at the end of the sentence or after one line break, whichever comes first. A bare filename resolves against the dispatch's own task folder. A `.md` right after `>` / `>>` / `\| tee`, or inside a backtick span that contains `>` or `\|`, is a shell example's target and does not count (0.63.2). ⭐ Measured against this repository's 35 real work orders: **58 paths, every one a genuine report file, no false positives**; the first version, which scanned line by line, saw two of eighteen. ⚠ Still missed: "Create **that file**" with the path named on an earlier line; a path inside a backtick span whose `>` sits in prose between two other spans; and a shell example with no operator (`Set-Content board.md`, `python w.py board.md`, `cp a.md board.md`), which still reads as a demand. That direction is chosen — a missed path costs nothing, a false alarm gets the guard switched off |
| an agent that writes its report SOMEWHERE ELSE is reported as missing | correct, and the note says the summary is unverified rather than that the agent failed |
| neither half ever refuses | deliberate. A read-only agent whose prompt merely names a path to READ is legitimate, and denying that would make the gate wrong more often than the dispatcher is |
| the read-only type table is a dated snapshot | `Explore`, `Plan`, `claude-code-guide`, `statusline-setup`, `feature-dev:code-{architect,explorer,reviewer}`, taken 2026-08-31. A type defined in `.claude/agents/` is read from its `tools:` line instead; anything else is UNKNOWN and warns about nothing. The `PostToolUse` half covers it regardless |
| the model ceiling sees only an EXPLICIT `tool_input.model` | a model pinned in an agent definition's frontmatter, or a `subagent_type` default, is invisible to the hook |
| an omitted model inherits the SESSION's model, whatever that is | deliberate — it is the model the owner chose; run the session below the ceiling if that matters |
| `subagent_type: "fork"` always inherits the parent model | a ceiling cannot lower it |
| a model this plugin has never heard of is refused, not ranked | the safe direction for a cost guard. ⚠ A model whose FAMILY is known but whose version is not is priced through its family, and the assumption is logged (`MODEL-PRICE-ASSUMED`) |
| a documented price table can drift from the enforced one | which is why the skill carries no price literal any more: `Tools/Debug/test_guards.py` (`case_skill_price_table`) asserts that no `$` figure other than the default ceiling is typed into `skills/dispatch-protocol/SKILL.md` or its zh-TW copy, that both name `max_model_price` and `model_pricing`, and that the injected block carries no literal and still interpolates the live table |
| the `[1m]` long-context suffix is stripped, not charged for | the catalog publishes one `pricing` tier per model and none for the long-context variant, and the harness's own accounting buckets a long-context request separately without multiplying its price — so there is no published number to use, and this gate invents none |
| a model the published page no longer lists is priced through its **family**, which can UNDERSTATE it | `claude-3-5-sonnet` and `claude-3-7-sonnet` were dropped from the pricing page when they retired. They price through `sonnet`, which is now $2, while their real price was $3. ⇒ Under a $2 ceiling they would pass. The assumption is logged (`MODEL-PRICE-ASSUMED`) rather than hidden, and the alternative — pricing an unseen version at the family's DEAREST ever — would refuse a genuinely new, cheaper model on its release day |
| the table records **base input only** | one model has many prices: batch is half, fast mode is $10/$50, `inference_geo:"us"` is ×1.1, Bedrock and Vertex bill separately, and prompt caching writes at 1.25×/2× and reads at 0.1×. The ceiling compares base input, and `model_pricing.json` says so in its own header |
| a model outside `availableModels` is NOT refused for that reason alone | Claude Code substitutes rather than failing, and every substitution is a step DOWN in cost — availability tightens the ceiling, it is not a second rule |
| the `model_access` entitlement from `GET /api/claude_cli/bootstrap` is not read | deliberate: a second endpoint with its own auth, for a list that `availableModels` already gives away for free |
| a command run in a session with no start stamp is advisory for these guards too | deliberate, and the same rule as for dispatch: installing an update must not start refusing commands inside a live session |

⭐ **THE LOG IS WRITTEN TWICE, AND THE SECOND COPY IS THE ONE TO READ.** `repo_root()`
walks up from the payload's `cwd` for `CLAUDE.md`, `AGENTS.md` or `.git`; a project with
none of the three falls through to the cwd itself, which the Bash tool's `cd` moves
between calls. Measured 2026-09-01: one session's log arrived as **four fragments in four
directories**, each with a stray `.claude/` beside it, and the hour that mattered looked
empty in the one place anybody would look. ⇒ Every line also goes to
`<state>/dispatch_gate.log`, which never moves.

**An absent denial is not proof the gate ran.** A log full of
`ADVISORY(no-session-stamp)` means it enforces nothing and looks identical to a log where
nobody broke a rule; `GATE-ERROR` lines mean it is failing open (a pre-branch `NameError`
once made it advisory in every session while all self-checks stayed green — the log was
the only trace; affected releases in [CHANGELOG.md](CHANGELOG.md)). When the answer
matters, read the log.

## 5. Resume after a STOP

Arm both routes; a heartbeat makes the OS-scheduled run stand down if the session that
armed it was active AFTER the reset it was armed for (a route-A wake counts), or its handoff
says `TAKEN OVER` (0.66.0; "active in the last 30 minutes" before that cancelled every alarm
armed near a reset, and before 0.60.0 ANY active session stood every alarm down). In the NET
zone (a STOP relaxed near the reset) the gate arms each session's resume from its own HANDOFF.md
the first time it tells it, and its note says whether that session has one - write HANDOFF.md
when it says you have none. Since 0.67.0 the same arming applies to a PACE relaxed near the reset:
a dispatch needs a current HANDOFF.md (0.68.0), the note says once per window that it is not a
wind-down and how to cancel this session's alarm, and a GO that is only a relaxed PACE (or a relaxed
STOP) keeps the alarm. Since 0.68.0 every arm text the model reads asks it to schedule its OWN one-shot
CronCreate wake (the exact cron, after the reset and before the OS alarm), and every woken run checks
first: nothing left for its task, one line, stop. Since 0.69.0 the OS alarm WAKES the window that armed
it - one message by its local messaging address (recorded at arm time), sent by a `claude -p` that has
no tool but SendMessage - and never runs the work in the background: a closed window, a wake not acted
on, or an alarm armed without a window is told to the next session instead (`resume_headless: 1` brings
back the pre-0.69 headless run for an alarm with no window). A
session woken by its alarm, by a prompt after `wake_gap_min` (30) idle minutes, or after a resume /
clear / compaction is told, when a peer shares the repository or it used cowork, to re-check-in on the
cowork board first.
On `SessionStart`/`UserPromptSubmit` the gate cancels an armed alarm when the verdict is back to
a plain GO (early reset, or a changed account) and says so — repeat that
line to the user. If the account changed while an alarm is armed, its time is meaningless:
have the user run `resume.py --cancel --session <that session's id>` (`resume.py --status` shows `⛔ STALE` and prints
the exact command; a bare `--cancel` clears EVERY session's alarm). Arming runs the
scheduler's own line once under the scheduler's PATH and refuses an alarm that cannot start
(announced to the next session); `resume.py --status` prints Task Scheduler's own last result
on a `scheduler:` line (0.65.3 - until then, on Windows without `bash` on PATH, no scheduled
resume ever started). The
transcript is a fallback, not a plan — the resumed run reads parts of it only when
`HANDOFF.md` leaves it unable to act.

## 6. Model choice and resuming a batch

Pick the cheapest capable model per sub-task; a cheaper model stretches the same allowance
across more sub-tasks. To resume an interrupted batch: read `progress.md` first — `done`
items are reused from their output files, only `failed`/unfinished items re-dispatched, one
at a time, no approval needed.

## 7. Fan-out skills

Some widely-installed skills and tool descriptions dispatch concurrently by design. This
protocol outranks them: the gate refuses the second dispatch and the skill stops part-way.
Recognise it — re-run sequentially or get a count — instead of debugging the gate.

## 8. Codex verdict

Before using the Codex CLI, ask once:

    bash ~/.claude/dispatch-guard/run.sh usage.py --codex-verdict          # add --json for a program

It reads the Codex server (`codex app-server` → `account/rateLimits/read`, no model call), cached
machine-wide in the state dir for 60 s (GO, PACE) or 5 min (WAIT, UNAVAILABLE).

⭐ **Several Codex accounts (0.85.0).** A call that selects an account with an inline, absolute
`CODEX_HOME=<dir> codex ...` is judged by THAT account: the gate reads that home's own cache, and

    bash ~/.claude/dispatch-guard/run.sh usage.py --codex-verdict --codex-home <dir>   # --json too

returns its verdict. The text starts `Codex [<dir>]:` and the JSON carries `"home"` - check it, an
older plugin ignores the flag and answers for the default account. Only the inline absolute form
counts: CODEX_HOME written any other way (an earlier `export`, `~`, a relative path, a variable,
PowerShell `$env:`, `cmd` `set`) makes the call "account unknown", which is never refused on usage
(OFF still refuses). A named home that is unusable - the directory does not exist, or it is not logged
in - is `UNAVAILABLE no-account` / `not-logged-in` for that account only: use another account, do not
ask the owner. Owner notices come only from the default account; OFF is global. A bad `--codex-home`
(missing, relative) exits 64. No person's account or path is built in; the built-in paths are Codex's default
`~/.codex` and, since 0.91.0, CodexSwitch's own account root `~/.codex-acct` (`$CODEXSWITCH_ROOT` overrides it; owner
2026-12-12, ADR `Memory/tasks/20261212-150800-codexswitch-into-plugin/`, amending ADR 20261205-151454 D9).

⭐ **CodexSwitch ships with the plugin (0.91.0).** `bash ~/.claude/dispatch-guard/run.sh codexswitch.py quota --json`
lists the registered accounts by remaining quota; the `codexswitch` skill says how to pick one and call Codex as it.
While at least one account is registered, `guard_codex_account` refuses an agent's FIRST Codex call that names no
account (once per agent - a sub-agent counts on its own; sent again it goes through), with what to do instead.

⛔ **Windows: a Codex home needs `[windows] sandbox` (0.87.0).** Measured 2026-12-11 (codex-cli
0.170/0.172, Windows Server 2022): a home whose `config.toml` has no `[windows]` section - every
CodexSwitch account home did - runs with "Windows sandbox selection: disabled", and with approval
`never` Codex refuses EVERY command (`rejected: blocked by policy` in the log), yet exits 0 and writes a
confident reply that read nothing. On Windows the verdict line then ends with
`| windows sandbox: MISSING ...` (JSON `windows_sandbox_missing: true`; the word and exit code do not
change). Then add `-c 'windows.sandbox="elevated"'` to the call (CodexSwitch's `quota` writes the
setting into its homes). ⛔ **After every Codex run on Windows, `grep -c "blocked by policy" <log>` must
be 0** - otherwise the reply is not a review, whatever it says.

⛔ **Trust the answer only when its first line starts with `Codex:`** (with `--json`: the object
has `word` and `notice` keys). A plugin older than 0.76.0 does not know the flag and prints the
CLAUDE verdict instead, with overlapping exit codes (0 GO in both, 2 STOP there and WAIT here) —
measured on 0.75.17. Anything else, or exit 127 (no plugin), counts as `UNAVAILABLE not-installed`.

Act on the word:

| word (exit code) | what to do |
|---|---|
| `GO` (0) | use Codex |
| `PACE` (1) | small calls only, no large job — the account is shared by every session on every machine |
| `WAIT <time>` (2) | carry on without Codex, **do not ask the owner**, use it again after `<time>`; the next verdict re-reads the server. `WAIT (reset time unknown)` re-checks every 5 minutes |
| `UNAVAILABLE not-installed` / `not-logged-in` (3) | carry on without Codex; tell the owner once and ask whether to keep trying |
| `UNAVAILABLE probe-failed` (3) | the usage check is broken, not Codex: **use Codex anyway** — the call succeeds or fails on its own |
| `OFF` (4) | do not use Codex until the owner switches it back on |

⭐ **Other Codex limits (0.76.1).** The server may list more than one limit. ⭐ **Image generation
has its own limit that the server does NOT list (0.76.3, measured 2026-11-11):** `image_gen` fails
with `image generation failed: http 429 ... usage_limit_reached ... resets_at` while the main limit
is far from full. The verdict reads that error from Codex's session logs (`$CODEX_HOME/sessions`,
the last 24 h) and appends `| limit image generation: WAIT until <time>`, until `resets_at` passes
or `image_gen` produces an image again. (0.76.2 said images were charged to the main limit - wrong:
it counted image calls without reading their errors.) The word above is the main `codex` limit's, and only it decides the exit
code and the gate. Each other limit the server lists is appended to the same line:
`| limit <label>: <WORD>[ until <time>] - <action>`. `<label>` is the limit's name, or its id when
it has none. At `WAIT`, do not use what that limit covers until that time, do not ask the owner,
and keep using other calls. Programs read `--json` → `limits`: `{limit_id, label, word, until,
until_text, detail, main}`, with the main limit first. Such a limit is reported, never refused: a
command line cannot show which limit a call will spend. A call that fails with
`usageLimitExceeded` names its own `limitId` and `resetsAt` — that failure is the reliable signal
for a limit the verdict does not list. ⚠ Exception, measured: once the main `codex` limit is spent,
calls fall over to `limitId: premium` (`workspace_member_credits_depleted`, "Your workspace is out
of credits") when the workspace has no credits. That is the MAIN limit at `WAIT`, not a separate
quota and not something to ask anyone to refill: re-ask the verdict and use Codex after its time.

⭐ **The owner hears each state once per machine.** The first verdict or gate refusal that sees
a new state prints `TELL THE OWNER: …` (the gate: a screen line); every later one prints
`(already told on this machine - say nothing)` — then say nothing. A state is `WAIT`, `OFF` or
one `UNAVAILABLE` reason, never a time: a WAIT whose reset time moves is still the same WAIT.
GO clears WAIT and OFF at once, UNAVAILABLE after an hour of GO.

⛔ **The verdict fails closed, the gate fails open.** A verdict that cannot be measured is never
GO — it is UNAVAILABLE. The gate (`codex_gate`, section 3) refuses only a server-measured WAIT
or OFF and lets everything else through; `guard_codex_account` (0.91.0) adds the one-time account question above, never a
usage refusal. Codex's own session log never makes a WAIT: a failed
probe is `UNAVAILABLE probe-failed`, with `(last session log: limit until <time>)` as a note.

⛔ **Never spend a reset credit.** The account holds free "full reset" credits; the owner's
decision is never to use them, and `guard_reset_credit` refuses sending the method.

Settings, in the state `config.json` only (machine-wide, never per project): `codex.enabled`
(false → OFF), `codex.path` (where the CLI is; otherwise PATH, then the newest VS Code ChatGPT
extension's `bin/<platform>/codex`), `codex.pace_pct` (default 90). ADR:
`Memory/tasks/20261110-164252-codex-usage-gate/ADR.md`.
