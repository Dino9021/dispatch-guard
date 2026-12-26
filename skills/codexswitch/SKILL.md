---
name: codexswitch
description: "Use BEFORE any Codex CLI call on a machine with several Codex accounts - to see which account still has 5h/7d quota, pick one, and run `codex exec` as that account through a literal CODEX_HOME prefix; and to recover when a Codex call fails with a quota or out-of-credits error. Also for \"switch Codex account\", \"which Codex account has quota left\", \"換 Codex 帳號\", \"Codex 額度\". dispatch-guard refuses an account-less Codex call once per agent while accounts are registered."
---

# CodexSwitch: run Codex as the account that still has quota

One Codex account = one `CODEX_HOME` folder holding its own login. You pick the account **per call** by writing
`CODEX_HOME=<folder>` in front of `codex`; nothing global (`~/.codex`) changes, so other sessions are unaffected.
The owner registers the accounts; you only read the list and choose.

The program ships with dispatch-guard and runs through its version-free launcher:

```bash
CS="bash ~/.claude/dispatch-guard/run.sh codexswitch.py"        # Windows: %USERPROFILE%\.claude\dispatch-guard\run.cmd codexswitch.py
```

⭐ **Why this matters:** while accounts are registered, dispatch-guard refuses your FIRST Codex call that names no account
(once per agent, sub-agents included). The refusal is the rule working: pick an account as below, or - if you really
mean the default login - send the same call again.

## Step 1. See which accounts have quota (cheap, cached)

```bash
$CS quota --json          # or `$CS quota` for a readable list
```

Accounts come back most-remaining first, ordered by the smaller of "5h left" and "7d left". Per account: `id`, `name`,
`codex_home`, `ok`, `five_left` / `week_left` (percent left), `five_reset` / `week_reset` (epoch seconds), `usable_left`
(the smaller of the two), `age_s` (age of the measurement), `error` (when `ok` is false).
- `source` says cache or just measured. A measurement younger than 300 s is reused; an older one is re-measured
  automatically. Do not refresh by hand.
- `--refresh` is only for "the previous call failed with a quota error"; never in a loop (it never re-measures sooner
  than 60 s anyway).
- `ok: false` / `UNKNOWN` = could not be measured (not logged in, probe failed): unusable.
- 0 left in either window = blocked until that window's reset.
- On Windows, `quota` also writes the `[windows] sandbox` setting Codex needs into each account folder.

## Step 2. Choose an account (a suggested rule; yours to adapt)

Take the first account with `ok: true` and `usable_left` of at least about 10. For a long job, prefer the larger
`week_left`. If every registered account is blocked, ask dispatch-guard about the default login
(`bash ~/.claude/dispatch-guard/run.sh usage.py --codex-verdict`); if that is blocked too, note the earliest reset in
your progress record, do other work, and try after it. Do not ask the owner.

## Step 3. Run Codex as that account - write the folder literally

```bash
CODEX_HOME=<codex_home exactly as printed> codex exec --skip-git-repo-check -s read-only -C <work dir> -o <task folder>/codex-NN-out.md - < <task folder>/codex-NN-prompt.md > <task folder>/codex-NN-log.txt 2>&1
```

- The absolute path exactly as `codex_home` printed it: no `~`, no `$VAR`, no subshell, no earlier `export`.
  dispatch-guard reads the account from the literal text of the command; anything else is "account unknown".
- Prefer this literal form over `$CS run <name> -- codex ...`: `run` sets the folder inside the program, so no gate can
  see which account the call uses.
- Everything else about calling Codex (prompt on stdin, `-C`, `-o`, logs, batching) follows your project's own Codex
  instructions and dispatch-guard's Codex verdict (`usage.py --codex-verdict --codex-home <folder>`).
- That call's sessions, logs and images go under the account's folder, not `~/.codex`, and are temporary: copy what the project needs into the
  project when the call returns (`dispatch-guard:dispatch-protocol`, "Codex's own copies are temporary").

## Step 4. If the call fails with a quota error

(`Your workspace is out of credits`, `usage_limit_reached`, `usageLimitExceeded`) that account is spent for now: run
`$CS quota --json --refresh` once, choose the next account (Step 2) and retry once. Write into your progress record
which account you left, which you switched to, and why. Do not keep cycling through accounts.

## Other read-only commands

```bash
$CS list              # id, name, logged in?, the literal CODEX_HOME
$CS path <name|id>    # print the folder
```

Which is the default account? `~/.codex` (what a bare `codex` uses) may be the same login as a registered account and
share its quota. Take the `quota` list as the truth for registered accounts; do not add the two up.

## Never

- run `register`, `remove` or the menu, log in, or delete anything - owner-only, in a terminal (the program refuses
  without one anyway);
- print, copy, move or commit any `auth.json`, or edit `registry.json` / `quota.json` by hand;
- use reset credits (dispatch-guard refuses that too);
- rotate accounts to get around limits: switch only as in Step 4;
- call Codex for a task the owner has not cleared for an external service.

Whether several accounts fit your provider's terms of service is the owner's to check.

## Where things live

Accounts: `<root>/<name>/` (its login, mode 0600), index `<root>/registry.json`, quota cache `<root>/quota.json`, where
`<root>` is `$CODEXSWITCH_ROOT` or `~/.codex-acct`. Registering and deleting accounts: README, "Several Codex accounts".
ADR: `Memory/tasks/20261212-150800-codexswitch-into-plugin/` in the dispatch-guard repository.
