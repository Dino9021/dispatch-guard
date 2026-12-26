---
name: dispatch-protocol
description: Use BEFORE dispatching any sub-agent, planning a multi-agent wave, opening a task folder, or deciding whether there is enough usage budget left to continue. Covers task layout on disk, how many sub-tasks may run at once, what every prompt must contain, and how to read GO/PACE/STOP.
---

# Dispatching sub-tasks

A hook enforces the load-bearing parts and refuses the tool call — a refused dispatch is
the rule working, not a bug. Full mechanics and the honest enforcement gaps:
`../../PROTOCOL.md`.

## Task layout

Make your task folder inside the declared `task_root` (default `<repo>/Memory/tasks/`,
created by the gate at session start — do not pick another location or ask): 
`<YYYYMMDD-HHMMSS-task-name>/`, timestamp with hours-minutes-seconds. Everything the task
produces goes there: `prompts*.md` (every prompt, BEFORE any dispatch), `progress.md`
(written by the gate), `agent-NN-<subtask>.md` reports, external-model captures, handoffs,
`evidence/<NN>/` (what is kept) and `scratch/<NN>/` (never committed; possibly on this machine's
throwaway disk) - see below.
The filesystem is the handoff — chat output dies with the session. Never write a
credential, key, token or machine identifier into a folder that gets committed.

## Scratch files

**Every intermediate file a sub-task writes goes under its own scratch directory:
`<task_root>/<task>/scratch/<NN-agent-or-purpose>/`, or - on a machine whose config sets
`scratch_root` - `<scratch_root>/<repo-key>/<task>/scratch/<NN-agent-or-purpose>/` on that machine's
throwaway disk.** Probes, captured command output, half-built scripts, downloaded pages, generated
fixtures — all of it, and named for the sub-task or the question it belongs to. **The SessionStart note
and rule 8 of every sub-task prompt give the path in force NOW; when it differs from a stored work
order, rule 8 wins** and the report states the path actually used.

⛔ **Not the system temp directory, not the repository root, and never a path two sub-tasks
share.** Two agents given "somewhere temporary" pick the same place, and the second one wipes
the first one's evidence — so the run that failed is the one whose files are gone. Measured in
this repository's own checks, where every child process cleared a shared scratch directory on
startup and only the LAST one's files survived a full run.

⛔ **This binds the main session too, not only sub-tasks.** Claude Code's own system prompt
tells every session to "always use" its scratchpad directory for temporary files. That is the
harness's default, and this project rule overrides it: whatever a task produces, including what
YOU write yourself without dispatching anything (probes, captured output, notes, evidence), goes
in the task folder. The scratchpad is only for throwaway files that nothing will cite, such as a
commit-message file. Measured 2026-11-13: a main session (Apo-E1) wrote its task output to the
scratchpad because "the system default said so", so the project's evidence was not in
`Memory/tasks/`.

⛔ **`scratch/` is never committed; what is kept goes to `evidence/` (owner, 2026-11-25: 「scratch 應該要
ignore, 需要留的東西歸檔到其他路徑才對」).** Every project ignores `<task_root>/*/scratch/` - with the
default root, the `.gitignore` line is `Memory/tasks/*/scratch/`. The plugin does not write a project's
`.gitignore`; add the line yourself when it is missing.

⭐ **Scratch on the machine's throwaway disk (0.83.0; owner 2026-11-25).** Set `"scratch_root"` in the
PER-MACHINE `~/.claude/dispatch-guard/config.json` (a repository's own config is never read for it) to a
fully qualified folder on the cache disk - not at a drive root (`D:\Cache\dg-scratch`, not `D:\scratch`),
no folder named `scratch` in it - and create the empty marker file `.dispatch-guard-scratch-root` inside it.
The plugin never creates the root or the marker. Each repository gets `<repo-key>` = folder name plus a
hash of its path, with a `.repo` file naming its owner; a moved checkout gets a new key and its old
scratch stays behind on the cache disk.
- `scratch_root` not set at all: the first dispatch of each session tells the owner on screen why it
  matters and suggests a folder (the repository's drive on Windows when it is not the system drive;
  on macOS/Linux a cache folder on another disk, such as `~/.cache` on a separate volume). Advice only.
- Root folder absent (disk not mounted): scratch falls back to the repository's `<task>/scratch/`, with
  a note.
- **Any other problem STOPS: every dispatch is refused and the owner is told** - the root exists without
  its marker (the disk is unmounted and something wrote onto the system disk at the mount point, or the
  marker was never made), the value is not a fully qualified path, it is itself a link, it is inside the
  repository, or the key belongs to another checkout. Tell the owner the message and wait.
- An agent never creates the root or anything above `<repo-key>`: when that folder is missing it uses
  the repository's scratch. A disk that disappears in the middle of a run can still catch writes on the
  system disk; the next dispatch then stops (the owner accepted this residual).
- In a permission mode other than bypassPermissions, writes outside the working directory may ask:
  add the root to `permissions.additionalDirectories`. A Codex run that must write scratch needs
  `--add-dir <that folder>`.
ADR `Memory/tasks/20261125-203407-scratch-root-on-cache-disk/`.

⭐ **Keep the evidence, delete the build.** What the sub-task ran, probes, small fixtures, diffs - and
anything its report cites or a finding depends on (a mutation fixture, the copy a claim was measured
on), whatever its size - is kept: it is the only way to answer "what did that agent actually see?"
after it is gone. **Kept means copied to `<task_root>/<task>/evidence/<NN-agent-or-purpose>/`** - the
same `<NN>` name as its scratch directory, files that refer to each other keeping their layout.
**Copy it as `<name>.partial`, check it is complete, rename it to `<name>`, THEN write the citation**,
and cite the `evidence/` path; never overwrite an existing evidence file - pick a new name. A report
cut off halfway must never point at an incomplete file; a leftover `.partial` is cited by nothing and
is ignored (`.gitignore`: `Memory/tasks/**/*.partial`). Each producer copies its own - a sub-task its
own `scratch/<NN>/`, the main session its own files. What stays in `scratch/` is kept by
nobody; it is still deleted only with `scratch_clean.py` below.

⛔ **No credential, key, token or machine identifier goes into `evidence/`** - it is committed. Such a
capture stays in `scratch/` and the report records the finding without it, or a redacted copy goes to
`evidence/`.

⭐ **A log goes once its result is recorded (owner, 2026-11-14: 「log 只是為了萬一中斷時能看到進度」).** A
log - a `*.log`, `codex-NN-log.txt`, a captured stdout/stderr of a build, test or tool run - exists to
show progress if the run is cut off. When THAT run's result is written into its report, data table or
`progress.md`, whoever started the run deletes the log: first copy in anything only the log holds (a
number, the failing line, a Codex session id, tokens used), then delete the single file by its absolute
path (`rm "<path>"`, PowerShell `Remove-Item -LiteralPath "<path>"`) - never a glob or a directory.
A log a report, a pending item or a committed file names by path is evidence: it is copied to
`evidence/` like any other (copy, check, rename, then cite); a log git already tracks is left alone; in a repository that
commits task folders, delete it before the commit.
ADR `Memory/tasks/20261114-105000-delete-logs-after-report/`.

⛔ **What can be rebuilt does NOT stay.** A copy of a project, dependency folders and build output
(`node_modules`, `.build`, `DerivedData`, `SourcePackages`, `ModuleCache`, `target`, `dist`,
`build`) that nothing in the report points at is deleted by the sub-task AFTER its report is
written, ONLY inside its own `scratch/<subtask>/` - never the repository's folders, never another
sub-task's - and the report says what was built, how large, and that it was deleted. When a
sub-task returns, the dispatcher checks THAT sub-task's scratch size (`du -sh`, at the path its report
names) and deletes leftovers of that kind there, after reading the report. Measured 2026-10-20: one project's sub-tasks kept review
copies of an iOS build and its scratch reached 37 GiB in three days. Nobody else cleans it.

⛔ **Never delete through a link.** Remove the link itself first - on Windows `rmdir` the junction,
on macOS/Linux `unlink` it (or `rm` without a trailing slash) - and never delete with `find -L` or a
glob that follows links: a recursive delete through a link empties the folder it points at.

⛔ **In a command that also changes directory, never `rm` a relative `dir/*`.** Claude Code stops that
shape for the owner's explicit approval - bypassPermissions does not clear it - and the run waits for a
person (measured 2026-10-21: one session waited 7.3 hours). Write the directory absolutely, or
`D=<dir> && rm -rf "${D:?}"/*`, in ONE command; in PowerShell `Get-ChildItem <dir> | Remove-Item
-Recurse -Force`, never `Remove-Item <dir>\*`. The gate refuses the held shapes first
(`guard_held_delete`, 0.75.8), so a refusal there is the rule working.

⭐ **Delete scratch with the shipped tool, not `rm` (0.75.12):**
`bash ~/.claude/dispatch-guard/run.sh scratch_clean.py <path>...` deletes each path whole;
`--build <dir>` deletes only the build folders named above; `--dry-run` shows the plan. A command that
calls it has no `rm`, so Claude Code's dangerous-rm checks - which stopped runs for hours on a `cd` plus
a relative glob, and on a target built from loop variables - never fire. It refuses anything not at
least two levels below a `scratch` folder (one below a `scratchpad`), a `..` path, a path reached
through a link, and anything git tracks; it removes a link inside a deleted tree as a link. Its last
line, `scratch_clean: <n> deleted, …`, is the evidence for the report - no last line means it did not
run. Under a configured `scratch_root` it deletes only `<root>/<key>/<task>/scratch/<NN>/<thing>`, checks
for links from `<key>` down, and refuses everything there while the root is not usable. Copy a build log - or a bundle such as an `.xcresult`, whole - that a finding depends on out of
the build folder into `evidence/<NN>/` before `--build`; the build folder itself is never kept.

⭐ **Your finished task's scratch: you clean it (0.97.0; owner 2026-12-25).** With `scratch_root` set, writing your
task's `HANDOFF.md` or `RESULT.md` brings a note listing what that task left there (100 MiB or more, once, again
when it has grown by 1 GiB). You know what those files are, so act on it: task not finished → delete only what is
no longer needed, never a running sub-agent's folder; copy cited evidence to `evidence/<NN>/`; put an empty file named
**`.dispatch-guard-keep`** in a folder that must stay (in the sub-task folder, in `scratch/` or in the task folder);
delete the rest with `scratch_clean.py --unit <scratch/NN>...`, which takes whole sub-task folders, under the
configured root only. `scratch_clean.py` refuses a marked folder. ADR `Memory/tasks/20261225-120541-cache-disk-expiry/`.

⚠ **Say both paths in the prompt** - its scratch folder as the SessionStart note gives it, and
`evidence/<NN>/`. A sub-task cannot infer them, and an agent told only "write your report to X" will put
everything else wherever it likes. The prompt file is also the record of where the scratch went.

⭐ **An existing project that tracked scratch before 2026-11-25:** by DEFAULT, add the ignore line and
change nothing already tracked - legacy evidence keeps its path and every citation of it still works,
and a log git already tracks is left alone. New scratch files simply stop being tracked. Untracking
legacy scratch is OPTIONAL and needs that project's owner's approval; then, in this order:
1. list every tracked path under scratch - files directly in `scratch/` as well as directories;
2. search every tracked file and `Memory/PENDING.md` for each path, with `/` AND `\` separators, and
   for each file's basename (`git grep -F`); any hit counts as cited;
3. a cited path, or one you cannot settle, STAYS tracked where it is - legacy evidence is not moved,
   because moving breaks the citations already written;
4. `git rm -r --cached` only what is clearly uncited, build output included only after step 2 (the
   files stay on disk);
5. check what a fresh clone of the result contains before you push.
ADR `Memory/tasks/20261125-201217-scratch-always-ignored/`.

## Choose the model BEFORE you dispatch

Pick the cheapest model that can do the unit. `max_model_price` (default **4**) is the most a
sub-agent's model may cost in US dollars per million **input** tokens. ⭐ Since 0.86.0 it is a
**plugin setting** (`/plugin` → Manage → dispatch-guard's gear), not a `config.json` key - a
`config.json` value is ignored and logged - and the same number is the ceiling for the
**session's own model**: at the first tool call after a start or resume, a session whose model
costs more is reminded once (a dialog when a person can answer, otherwise a note; never a
refusal); every `/model` switch in mid-session onto a model over it is reminded the same way - since 0.87.0
by holding the next prompt once before that model answers, with a start warning and a held second
prompt for a dear start. Above it the gate refuses
— or, when a person can answer, puts the dispatch to the owner as a permission dialog with the
price in it (`over_price`, 0.70): in a run the owner declared unattended (their prompt said
無人職守, 無人值守, 無人模式, 自動模式, 做完再叫我 or unattended) it is refused, because a dialog nobody answers
stalls the run, and a `MODEL-APPROVED` file in the task folder written from the owner's own
words (`model fable`) lets a named model through without a dialog. So decide here, not after a
refusal — and never write that file from anything but the owner's words.

⭐ **The prices are deliberately NOT written into this file.** A table typed into a skill goes
stale until somebody ships a plugin update, and this repository shipped exactly that defect —
its typed-in table overcharged Claude Haiku 3.5 against the published price for months. The
live table is parsed from Anthropic's published pricing page into `model_pricing.json` and
refreshed in the background.

⇒ **It reaches you before you choose, two ways, with no lookup:**

- the **session's opening context** names the families you may dispatch and the ones you may
  not, with their current prices;
- **rule 7 of the block prepended to every sub-task prompt** carries the same list, so an
  agent that dispatches further is bound by the same numbers.

To read the whole table yourself:
`bash <plugin>/hooks/run.sh <plugin>/hooks/model_pricing.py --show`

⚠ A family is not one price. Naming an **old version** can cost several times what naming the
family costs — the retired opus is three times the current one. Prefer the bare family alias.

⛔ `best` resolves to **fable**, the dearest selectable family. `opusplan` resolves to opus. An
`[1m]` suffix does not change the price. `mythos` is priced but no session can select it by
alias. **Omitting `model` is always allowed** and inherits the session's model — that is the
safe default, and it means there is always a legal dispatch.

⚠ If the opening context says no price table is readable, the ceiling is **not being enforced**
that session. Do not report it as active.

## The six refusals

1. **Two dispatches at once.** Sequential needs no permission and is the default;
   concurrency needs the owner's approval recorded as `PARALLEL-APPROVED` in the task
   folder, stating the count as `parallel N`, `N=<n>` or `平行N` (bare integers are not
   accepted).
2. **Asking for a background dispatch** (`run_in_background: true`) — the owner's rule is
   foreground, waited for. ⚠ Claude Code 2.1.299 and later run an `Agent` call in the background
   BY THEMSELVES (the result says "Async agent launched"). That is not refused: the gate keeps its
   slot until the agent finishes (0.75.7). So treat it as a dispatch still running — dispatch nothing
   next and touch nothing it works on until its task-notification says it **finished**; one saying
   it is "waiting on its own background work" is not the end.
   ⛔ **But waiting is not sleeping: before you end a turn while such an agent holds its slot, arm a
   self-wake** (ScheduleWakeup or CronCreate, about 30 minutes). Nothing else wakes you — the
   "finished" notice comes only when the job the agent waits on exits, and a job that never exits
   sends none. Measured 2026-10-28: an agent wrote its report, then waited on a poll loop whose
   pattern never matched (`until grep -q "^real" …`; zsh's `time` prints no `real` line); the
   dispatcher ended its turn with no wake and slept almost 8 hours, until the owner typed.
   ⭐ **On a "waiting on its own background work" notice, look before you wait:** does the report
   file its prompt named exist, and what is the waited-on job? Report written and the job only a
   wait or poll loop → stop that job (its "finished" notice follows within about a minute) and
   treat the agent as done. Otherwise arm the wake and wait.
3. **Dispatching before the plan is on disk** (`prompts*.md` newer than session start).
4. **Any mass-spawn tool.** No approval path.
5. **Dispatching when usage says STOP.**
6. **A model above `max_model_price`** — refused, or put to the owner as a dialog when a person
   can answer (see the model section above). Do not raise the limit; it is the owner's setting
   (the plugin's gear, never `config.json`).

Three ways agents talk themselves past rule 1 — none is an exception: "it is only a
review" (**two reviewers is two dispatches** — the second reviewer waits); "this case is
special" (only a literal count in an owner message is approval; "do them together" is a
request, not an approval); "I'll background it and collect later" (refusal 2).

**An approved N means N ALIVE AT ONCE, run as batches of N** (dispatch N, wait for all N,
next batch — not a rolling window). Approvals expire (60 min default) and are scoped to the
named task folder. ⚠ For agents the harness runs in the background the gate frees each slot as
its own agent finishes, so the batch rule is kept by YOU, not by the gate.

**Asking for a count:** write the plan and prompts, tell the owner the total and that they
can approve a count, then **start sequentially immediately** — never stall waiting.

## Every prompt

1. **Stands completely alone** — the agent has none of your context; every path,
   constraint, and acceptance criterion in the body.
2. **Ends by naming its output file** under the task folder (also how the gate finds the
   right plan).
3. **Requires the report to be written AS THE AGENT GOES** — create the file first, append
   each finding. An agent that dies before its final write produced nothing.
4. **Names the `subagent_type` AND the capability this prompt needs from it** —
   `type: general-purpose  ← needs Write: this prompt requires it to create its own report`.
   The type name alone carries no information; the capability clause cannot be written
   without checking that type's tool list first.

⛔ **Rule 3 is only a rule for an agent that HAS a way to write.** Measured 2026-08-31: a
round-2 ADR review was dispatched as `Explore`, a read-only type. It could not create its
report, so it returned the whole review as its final message — and its verification table and
five of its findings were **permanently lost**, because they sat in an intermediate turn the
dispatcher never received. The dispatch named the model and never the type, so the mismatch
had nowhere to become visible.

⚠ **Do not trust a list of read-only types typed into a file** — agent types are user- and
plugin-defined (`.claude/agents/*.md` frontmatter, SDK `agents`), so any snapshot here rots
and then lies. Read the tool list the session declares for that type. A type carrying only
`Bash` writes through the shell and is fine.

⭐ **The gate now checks this for you, and it is the half that holds.** When a sub-agent
returns, the gate stats the files its prompt told it to create and says so if one is missing —
it needs no knowledge of any agent's tool list, and it also catches an agent that *could*
write and did not. ⚠ **Advisory, not a refusal**, and its prompt-reading is a conservative
regex: a phrasing it does not recognise is silently missed, so `ls` the file yourself when the
answer matters. If an agent returns content that belonged on disk, transcribe it verbatim into
the task folder in the next turn, and say **in the file** that it was transcribed and what is
missing.

## Usage: act on the word, never the numbers

Run `<plugin>/hooks/usage.py --verdict` before a wave. **GO** = dispatch freely. **PACE** =
finish what is in flight and start no new batch. The hook's line reads `PACE at <pct>% - no new
batch`, and batch there means a new wave or a new heavy block, sequential ones included — not
only the owner-approved concurrent group that the approval paragraph under rule 1 calls batches
of N. In flight means a sub-task already running, or the remaining prompts of a wave that was on
disk before the PACE line first appeared; a sub-task planned after that line is a new batch,
whatever it is called. A dispatch that completes work in flight is still allowed, and from PACE
onward (relaxed bands included) the gate lets it through only when a current `HANDOFF.md` is in
the task folder (`require_handoff_past_soft`, since 0.35.0; relaxed bands since 0.68.0).
**STOP** = wrap up, write or update `HANDOFF.md`, arm a resume (both routes the gate prints),
end the turn. **NO-DATA** = report usage as UNKNOWN, never a number. Never compute headroom
from raw percentages.

⭐ **The line sometimes ADDS when the window empties at the recent rate.** At GO it reads
`ℹ At the current rate the 5h window would be SPENT in ~N min - M min BEFORE it resets. That
figure only sizes the NEXT block; GO stands.` Only at PACE/STOP does it read `⛔ … is SPENT in
~N min … Plan for the gap, not for the reset.` And while the window is younger than
`burn_note_min_age_min` (30 minutes) it says nothing at all — see below for why (0.63.2).

⛔ **N NEVER WINDS YOU DOWN.** Handing over — wrapping up and ending the turn so the resume
takes over; the alarm the gate arms by itself at a PACE turn end is not that — is triggered by
the word **STOP**, and by nothing else: not by N, and not by PACE either, which means start no
new batch and nothing more. (`HANDOFF.md` itself comes before STOP: from PACE onward a dispatch
needs it on disk, see above.) N answers exactly one question: **does the block I am about to
START fit inside N?** It fits → start it. It does not → start a smaller one. That is the whole
of it. **At GO you keep working, however small N is.**

⭐ **One carve-out near the reset, and it is not a hand-over.** A PACE or STOP can be RELAXED to GO
when the window resets soon and the budget should last (the verdict line says `Relaxed near the
reset` or `NET`). You keep working there - and at a relaxed PACE you may still dispatch, once a current
`HANDOFF.md` exists (0.68.0 refuses a dispatch without one) - and the gate arms your resume from that
file FIRST (owner, 2026-10-01; 0.67.0). An alarm that rings after you survived the reset stands itself
down if this session fired a hook after the reset; one you no longer want is cancelled with
`resume.py --cancel --session <your id>`.

⭐ **The alarm wakes THIS session (0.68.0 / 0.69.0).** Since 0.69.0 the OS alarm itself wakes your window:
it sends it one message by its local messaging address and never runs the work in the background (no
window to wake - closed, or armed without one - and it only tells the next session). The one-shot
CronCreate wake the gate's arm line asks you to schedule wakes you a minute earlier; either way, when you
wake, the gate cancels your alarm. A woken session re-reads its HANDOFF.md, checks what is still
unfinished for THAT task, and if nothing is left says so in one line and stops: no looking for other work.

⚠ **N SHOUTS LOUDEST WHERE IT IS LEAST TRUSTWORTHY.** The rate is anchored at the window's own
open, so a young window makes any spend look steep. Measured 2026-09-14: at **10% used, 10
minutes in**, the line fired with `SPENT in ~90 min`; the **same 10%, 45 minutes in**, printed
nothing at all. The ⛔ was loudest exactly where the headroom was largest — which is why, since
0.63.2, the first 30 minutes of a window print no burn sentence and a GO line carries ℹ, not ⛔.

⭐ **The brake reads the PERCENTAGE, never this figure** — a deliberate decision, recorded by
the owner on 2026-08-29 and pinned by a check in `usage.py`: the burn figure is *a sentence,
never a decision*. An agent that stops on N is enforcing a rule the plugin itself refuses to
enforce. Do not compute N yourself either; read the number the line prints.

## HANDOFF.md after a STOP

Written from PACE onward — the gate requires a current one before any dispatch there — and
read after the STOP: the only thing the next run gets (a transcript re-read costs ~95k
tokens/MB with zero cache; a 3 KB handoff ~800). Seven sections: **WHO YOU ARE** · Goal (standalone) · Done
(with every output path) · Next step (nothing left to decide) · Tried and failed (with
reasons) · Decided (not to be re-litigated) · Every path, command and branch. No backward
references; never "continue the previous work".

⛔ **WHO YOU ARE IS FIRST, AND IT IS NOT OPTIONAL — even when nothing is collaborating.**
Name the session: the role or call sign it answers to, and its session id. Since 0.69.0 the alarm wakes
the same window; only with `resume_headless: 1` and no window to wake is a resume a
**FRESH** `claude -p` with a **NEW** session id — never `--resume`, because re-sending a
transcript costs ~95k tokens/MB at zero cache read — so the successor cannot know who it is
continuing unless this file says so. With several sessions working together the cost is
sharper: a fleet keyed on session ids sees one member vanish and a stranger arrive. Write it
even for solo work — you do not know today which run will be collaborating tomorrow, and the
scheduler cannot invent a name that is not on disk. The plugin carries the predecessor's id
into the woken run and tells it to keep the name it finds here; if there is no name, there
is nothing to keep.

⛔ **TAKING OVER SOMEBODY ELSE'S TASK? SAY SO IN THEIR HANDOFF, IMMEDIATELY.** Add one line
the moment you pick the work up — not when you finish, not at your own wind-down:

```
⛔ TAKEN OVER 2026-09-18T11:30 by <your role> (session <id>) — do not resume.
```

The session that armed that task's resume is usually the one that DIED, so nothing else can
tell its alarm that the work is already in hand: it wakes at the reset and spends a whole
window producing a duplicate. `do_run` reads the handoff anyway, finds this line, and stands
down. ⚠ **The timestamp is required and must be `YYYY-MM-DDTHH:MM` or `YYYY-MM-DD HH:MM`** —
a line with no parsable timestamp, or one older than the moment the alarm was armed, is
IGNORED and the resume runs. That is deliberate: redoing work wastes a window, refusing to
run loses it, so anything ambiguous runs.

⛔ **WHEN THE OWNER SAYS STOP, LAND WHAT IS IN FLIGHT, START NOTHING, THEN HAND OVER** (owner,
2026-12-17: 「當擁有者說『大家停下來』時：要求每個 Session 等手邊的任務或子代理做完才停，不中途打斷，也不開新的
工作」). This applies to 大家停下來, "everyone stop", "stop and write a handoff" or the same in any words, whether
the owner says it to you or a coordinator relays the owner's words.
- **Wait for what is already started, and interrupt none of it.** That means a sub-agent already dispatched
  (wait for its result; a harness-backgrounded one counts until its "finished" notice, and refusal 2's
  self-wake applies while you wait), a command already running (a build, a test, a Codex run), and the
  change you are part-way through. Bring that change to a consistent state, committed and pushed where that
  is the project's practice. Do not stop a running agent, do not kill a command, and leave no file half-written.
- **Start nothing new.** No new sub-agent, no new task, no command beyond what landing the current
  work needs. Unlike PACE, the remaining prompts of a wave are NOT in flight here: they go into the
  handoff's Next step.
- **Then write `HANDOFF.md`** in your own task folder (the seven sections above). Tell the owner in one line
  that you have stopped and where the handoff is, and end the turn.
- **If what is in flight will take long, say so at once**: one line naming it and roughly how long it
  will take. Keep waiting. Only the owner saying "stop now" (立刻停) overrides the wait.
- With several sessions, `dispatch-guard:cowork` "When the owner says everyone stop" adds who relays the order
  and how each session reports that it has stopped.

⭐ Since 0.58.0 the gate arms the resume ITSELF when your turn
ends (or on your next prompt) at PACE/STOP, for the HANDOFF.md this session wrote — a line on
the screen says so. Check with `resume.py --status`; if it says none is armed, run
`resume.py --arm --task <task>` yourself. The 200-character floor catches EMPTY, not BAD —
quality is yours.

## External model runs

The gate cannot see them, so this rule is kept by you: capture the prompt, the log, and the
output **verbatim** into the task folder while the run is in progress (the supervisor captures — the
tool cannot). Record the verdict in `progress.md`, never by editing the output file. Once the result is
recorded - with anything only the log holds, such as the session id - delete the log (the log rule
above). Keep the prompt and the final output. Same wording as the global user-CLAUDE.md.

### Codex's own copies are temporary: take what you need when the call returns (owner, 2026-12-26)

Codex keeps its own copy of every session (`<Codex home>/sessions`) and of every image it draws (`<Codex home>/generated_images/<session id>`),
in `~/.codex` and in each registered account's folder. Nobody else cleans them, and in six weeks they took 100 GB of one machine's disk.
- **When the call returns**, copy what the project needs - the answer, the images - to a path INSIDE the project, check it, and cite that path.
  Never cite, link to or build from a file under a Codex home: it will be gone.
- **Session logs:** keep the 3 most recent days THAT HAVE RECORDS, per Codex home (not the last 3 calendar days). `codex exec resume` works
  only that far back; what must outlive it goes into the progress record.
- **Images:** keep an image folder until it has been untouched for 3 days. A project that needs longer copies its images out before that.
- **Your project's sessions delete your project's old ones; dispatch-guard never does it for you.** Run it in your project's folder:
  `bash ~/.claude/dispatch-guard/run.sh codex_clean.py` shows what would go, `--delete` deletes it for good (`--keep <id>` leaves one out). It keeps
  what the two rules above keep, and a call that was continued after its first turn, and never touches another project's. Never delete files under a Codex home by hand. With several sessions in one
  project, one of them runs it.

### Disk space: the project cleans, the plugin only reminds (owner, 2026-12-26)

A full disk loses data and breaks work that cannot be repaired. Only the project knows what it still needs, so dispatch-guard deletes nothing by
itself; each project's sessions do. `scratch/` on the throwaway disk is not the only place that fills up.
- **When a task ends, and whenever space is short**, delete YOUR project's leftovers: build output and dependency folders nobody is using now
  (`node_modules`, `.build`, `build`, `dist`, `DerivedData`, `Pods`) and old `<task_root>/*/scratch/` folders, after copying out what a report
  cites. Look before you delete (size, last use, `git ls-files`, who cites it). Never touch another project's folder, a running build's output,
  or anything git tracks. Report how much was freed.
- **Nothing left to delete?** Then the free share of the disk decides (the gate tells every session when it falls to one of these):
  - **30% or less, and again at 20% or less:** warn the owner, naming the disk, what is free and what is using it.
  - **10% or less: stop.** Finish what is in flight, commit your state, write `HANDOFF.md` in your task folder, start no new task, and ask the
    owner to make room now. (Whoever tells a session to stop, for any reason, asks for the `HANDOFF.md` too: owner, 2026-12-26.)

## If you are the one who was dispatched

Do your unit at full quality — pacing is the dispatcher's decision, never self-throttle.
These rules bind anything YOU dispatch, at every depth; the same hook fires.
