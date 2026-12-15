---
name: takeover
description: "Use when the owner asks THIS session to take over a role or task from an earlier session on this machine - 「請接手 <role>」, 「接手 <role>」, \"take over <role>\", \"continue <role>'s work\" - typically because the earlier session cannot continue (\"this session can't continue on your current sign-in\" after a sign-in change), crashed, or stopped at a usage limit. Reads the earlier session's transcript losslessly, takes the role's name, marks its handoff taken over, and continues the task."
---

# Take over a role from an earlier session

The earlier session's transcript on this machine is the lossless record: every message from the owner, every reply,
every tool call and result, and every context note it saw. Read it, take the role, carry on. You work under YOUR sign-in;
nothing about the earlier session is changed.

```bash
TK="bash ~/.claude/dispatch-guard/run.sh takeover.py"       # Windows: %USERPROFILE%\.claude\dispatch-guard\run.cmd takeover.py
```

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
6. **Tell the owner in a few lines** what you read, where the task stands, and what you do next - then continue it.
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

ADR: `Memory/tasks/20261216-005500-session-takeover/` in the dispatch-guard repository.
