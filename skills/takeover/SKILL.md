---
name: takeover
description: "Use when the owner asks THIS session to take over a role or task from an earlier session on this machine - 「請接手 <role>」, 「接手 <role>」, \"take over <role>\", \"continue <role>'s work\" - typically because the earlier session cannot continue (\"this session can't continue on your current sign-in\" after a sign-in change), crashed, or stopped at a usage limit. Also when this session is a copy made with /fork (its name was \"<role> (fork)\"), and when the owner tells everyone to take over in one session - 「請大家接手繼續」, 「請通知大家接手繼續」, \"everyone take over\": it then finds the project's other open sessions and passes the order on. Reads the earlier session's transcript losslessly, takes the role's name, marks its handoff taken over, and continues the task."
---

# Take over a role from an earlier session

The earlier session's transcript on this machine is the lossless record: every message from the owner, every reply,
every tool call and result, and every context note it saw. Read it, take the role, carry on. You work under YOUR sign-in;
nothing about the earlier session is changed.

```bash
TK="bash ~/.claude/dispatch-guard/run.sh takeover.py"       # Windows: %USERPROFILE%\.claude\dispatch-guard\run.cmd takeover.py
```

## The sign-in changed: read the usage once, by force (owner, 2026-12-26)

Check this in every takeover, before the first dispatch and before you say that usage cannot be read. The stored figure, the server's refusal and the waiting time
after it belong to the OLD account, so a plain read says NO-DATA or an old number although the new account can be read.

The sign-in changed when one of these is true: the owner says so; the earlier session ended with "this session can't continue on your current sign-in"; `find` said
`org different`; `usage.py --verdict` says NO-DATA or that the figure belongs to another account. Then run ONCE:

```bash
bash ~/.claude/dispatch-guard/run.sh usage.py --fetch-now --force
```

- No `fetch FAILED` in the output: usage is readable. Act on the last line (GO / PACE / STOP). No browser, no Playwright, no question to the owner about one.
- `fetch FAILED` (429, 403 ...): do not repeat it. Only now is a browser the next step: at the owner's next prompt the hook asks about the usage browser, or for a sign-in in it.
  Until then report usage as UNKNOWN and go on.
- Several sessions taking over: the figure is shared by the whole machine, so the lead runs it, once, before passing the order on. The others look at `usage.py --verdict`
  first and run it only if that still says NO-DATA. A handful of calls in a row makes the server refuse the new account too.

## This session is a copy (/fork)

The hook says so at the start, or the session's name was `<role> (fork)`. The whole earlier conversation is already in this session, so skip steps
1-3 below: nothing to find, nothing to read, no organization question.
1. Check the real state first (step 4 below): the original went on or was cut off after the copy was made. Read the role's current `HANDOFF.md` and board entry.
2. Rewrite the role's check-in with THIS session's id, and add the TAKEN OVER line to the handoff (step 5 below).
3. The name goes back to `<role>` by itself, as soon as the old window is closed. If it is still open, ask the owner once to close it.
4. Sign-in changed (the usual reason for a copy)? Read the usage by force, as in the section above.
5. Go on with the role's work.

## Everyone takes over (「請大家接手繼續」)

The owner says it in ONE session: that session leads. If the project has another representative and that one is open, send it the owner's words and let it lead.
1. `$TK everyone` prints this project's open sessions (role, name now, session id), marks a window whose copy is also open as `OLD WINDOW` and two windows with one role as
   `TWO WINDOWS` (ask the owner which goes on; send to neither until then), and names the roles used
   in the last 2 days that nobody has open.
2. Take over your own role first, in a minute or two (the section above, or the steps below), the forced usage read after a sign-in change included: you run it for everyone.
3. `ListAgents`, then one `SendMessage` to every other role on the list, never to an `OLD WINDOW`. Use the name as listed now, `(fork)` included, with its `[ref]` when it is not
   unique. Say: the owner's words verbatim, when and in which session they were said; "you are <role>: go on from your HANDOFF.md"; the first thing to do; and, when you ran the forced usage read, its result and "do not run it again". Only to a row marked `copy`,
   add "follow `dispatch-guard:takeover`, 'This session is a copy', first": a session that was never copied must not mark its own handoff as taken over. Your message also makes the hook restore that session's name.
4. When the owner's words include 無人值守 or the like, tell each to load `dispatch-guard:unattended-work` itself.
5. Collect the answers. Tell the owner: who goes on, and which roles have no open window (the owner opens those with /fork or a new session).

Only this project's sessions, unless the owner names others. **A relayed order continues work a role already had; it approves nothing that waits for the owner's own yes** (a release, a payment,
a deletion the owner was asked about): that stays waiting.

## Steps

1. **Find it.** `$TK find <role>` lists the sessions on this machine that held that name (any name they ever had,
   including the `<name>_` a resume uses), newest first, with `org same|different|unknown` and `LIVE?` when its
   transcript was written in the last 5 minutes. Take the newest one that is not you. If it says `LIVE?`, ask the owner
   to close that tab first (two open sessions cannot share a name). If several fit, ask the owner which.
2. **Organization.** `org same` -> go on. `different` or `unknown` -> ask the owner in plain words: "the earlier
   session's content will be read into this session, and this session's organization's admins may be able to see it -
   all right?" Only after the owner says yes in this conversation, add `--org-confirmed` to the commands below.
   `unknown` is common (many transcripts carry no owner entry): ask it as a normal question, not an error.
3. **Read, newest first.** `$TK tail <session id> 5` - the last turns verbatim, how the session ended, and the
   HANDOFF.md files it wrote. Then read the first of those HANDOFF.md files (they live in each task's own folder; the
   tail lists them). Then `$TK index <session id>` (one line per turn) and `$TK show <session id> <from>-<to>` for any
   turn the handoff or the index points at, until the task's state is clear. `--full` prints long results whole;
   `--sidechain` adds sub-agent transcripts.
4. **If it ended mid-action** (`LAST ACTION HAD NO RESULT`, `THE LAST TURN HAS NO FINAL REPLY`): check the real state
   first - did the file change, did the commit land and get pushed, is the process still running - before redoing or
   assuming it done.
5. **Take the role.**
   - The project keeps cowork check-ins (`cowork_checkin_dir`): rewrite the role's check-in file with THIS session's id
     (and remove this id from any other check-in). The role's name follows at the owner's next prompt.
   - No check-in folder: `$TK claim-name <role name>` - this session is named so at the owner's next prompt, once no
     other open session holds the name.
   - In every HANDOFF.md the earlier session wrote, add one line:
     `⛔ TAKEN OVER <YYYY-MM-DD HH:MM> by <role> (session <your id>) — do not resume.` (so its armed alarm stands down).
6. **Sign-in changed?** Read the usage by force ("The sign-in changed" above).
7. **Tell the owner in a few lines** what you read, where the task stands, and what you do next - then continue it.
   Write a fresh HANDOFF.md of your own early.

## Notes

- With the SAME sign-in, resuming the earlier session itself is the plain route; takeover is for when it cannot
  continue.
- Only sessions on THIS machine (their transcripts are local). Transcripts older than Claude Code's cleanup period
  (about 30 days by default) are gone: `find --days N` looks further back, `--deep` reads whole files,
  `--config-dir <dir>` adds another Claude config folder.
- Nothing of the conversation is filtered (owner, 2026-12-16); only a value under a credential-like key (token, secret,
  password, api key) is shown as `<redacted>`.
- Never edit, copy or move a transcript, and never try to make the earlier session continue under another sign-in.

ADRs: `Memory/tasks/20261216-005500-session-takeover/` and `Memory/tasks/20261226-101500-fork-takeover/` in the dispatch-guard repository.
