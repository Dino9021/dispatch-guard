#!/usr/bin/env python3
"""Guards for commands that fail SILENTLY - where the wrong outcome and the right one
are byte-identical on screen.

The dispatch gate refuses concurrent, background, mass-spawn, plan-less and over-budget
DISPATCHES. This file is the second family: a `git commit` that lands on another session's
branch, a `git add -A` that sweeps somebody else's files in, a search whose errors were
silenced so "you looked in the wrong place" reads as "there is nothing there".

⭐ WHY THESE AND NOT A DOCUMENT. Every rule here was already written down, read, and broken
anyway - four of them in ONE session by the agent that had read them, two of them by the
agent that had WRITTEN them that morning. The sharpest case: the branch rule said "check
which branch you are on before every commit", and the agent DID run the command - chained as
`git rev-parse --abbrev-ref HEAD && git add -A && git commit …`. ⛔ `&&` asks only whether
the previous command SUCCEEDED, never whether its answer was ACCEPTABLE. The branch name
printed, scrolled past, and the commit landed on another session's branch.
⇒ An injected message is advice a model weighs against its task. A refused tool call is not.

FIVE THINGS THAT ARE EASY TO MISREAD
------------------------------------

1. EVERY PATH FAILS OPEN. A guard that raises is logged and skipped; the command runs. The
   gate's whole claim is that a broken gate never stops work, and this family does not get
   to weaken it. ⚠ The price is the same as before: an absent denial is not proof a guard
   ran, which is why every decision is logged - allow, deny, disabled and error alike.

2. AN UNSTAMPED SESSION IS ADVISORY ONLY, exactly as for the dispatch guards. A session that
   began before this version was installed gets logged and allowed. ⛔ Otherwise installing
   an update starts refusing `git add -A` in the middle of somebody's live session, which is
   the one thing the gate has always promised not to do.

3. STATE IS QUERIED, NEVER PARSED OUT OF THE COMMAND. The branch guard asks git which branch
   HEAD is on. The command string is used only as a cheap filter for WHICH question to ask -
   never as the answer.

4. NEVER `permissionDecision: "allow"` FOR A SHELL COMMAND. An "allow" from a hook suppresses
   the user's own permission prompt, so a warning that used it would silently hand every
   guarded command a free pass. Warnings therefore carry no decision at all - see warn().

5. THE BRANCH RECORD IS KEYED PER (SESSION, REPOSITORY). One session can work in two
   checkouts; a single record would report the first repository's branch as the "selected"
   one and refuse the first commit in the second. Measured in review, not in production -
   which is the only reason it is not in CHANGELOG.md as a defect.

Standard library only, like everything else here.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import time

# ⭐ EVERY GUARD HAS ITS OWN SWITCH, defaulting to on. A guard that cannot be turned off gets
# the whole plugin uninstalled the first time it is wrong, and these are heuristics over
# shell strings - they WILL be wrong sometimes. ⛔ Deliberately NOT one switch shared with
# the dispatch guards: somebody will want the dispatch gate without the git gate.
GUARD_DEFAULTS = {
    "guard_commit_branch": True,        # deny: commit on a branch this session did not pick
    "guard_add_all": True,              # deny: git add -A / . / --all
    "guard_commit_message_file": True,  # deny: git commit -m, name -F instead
    "guard_silenced_search": True,      # deny: a search with its errors silenced
    "guard_held_delete": True,          # deny: a delete Claude Code holds for the owner (0.75.8)
    "guard_relative_cd": True,          # warn: `cd <relative> && …`
    "guard_unattended_first": True,     # deny once: dispatch before unattended-work loaded
    "guard_unpushed": True,             # note: older unpushed commits on this branch
    # ⭐ THE TWO COWORK GUARDS (0.63.0) - rules about several sessions sharing one tree, from
    # the `cowork` skill. Both keep this file's contract: fail open, advisory when unstamped,
    # every decision logged, one switch each. ADR: Memory/tasks/20260919-204317-cowork-skill-and-hooks.
    "guard_append_only": True,          # deny: a rewrite of a file that declares itself append-only
    "guard_cowork_first": True,         # deny once: a write while a live peer shares this repo
    # ⭐ THE TWO CODEX GUARDS (0.76.0) - ADR Memory/tasks/20261110-164252-codex-usage-gate. The
    # decisions live in codex_usage.py; these rows only feed them the command.
    "codex_gate": True,                 # deny: a Codex call at a server-measured WAIT, or OFF
    "guard_reset_credit": True,         # deny: sending the method that spends a reset credit
    # 0.91.0, ADR Memory/tasks/20261212-150800-codexswitch-into-plugin: owner 「第一次擋下來」.
    "guard_codex_account": True,        # deny once per agent: a Codex call naming no account while CodexSwitch has some
    # 0.78.0, ADR Memory/tasks/20261112-074900-wake-checkin-enforced: owner 「強制」.
    "guard_wake_checkin": True,         # deny once: first write/commit after a resume, until checked in
    # 0.96.0, ADR Memory/tasks/20261222-213623-claude-mem-restart-lock: owner 「其他人…就不要處理」.
    "guard_claude_mem_restart": True,   # deny: a 2nd session's claude-mem restart/stop within 5 min of the 1st
    # 0.98.0, ADR Memory/tasks/20261225-140426-pkill-guard: owner 「要」.
    "guard_process_kill": True,         # deny: a pkill/killall that would hit VS Code, or with options after the pattern
}

# ⭐ HOW FRESH A PEER'S HEARTBEAT MUST BE to count it as live, in minutes. The gate touches
# `state/<sid>.alive` on every hook event, so a session idle at a prompt stops touching it -
# 15 is long enough to bridge a think, short enough that yesterday's sessions are gone.
# ⚠ Both directions fail open in the ADVISORY sense: an idle peer past 15 min is not counted
# (no nag), and a peer that exited keeps a fresh file for up to 15 min (one nag, once).
PEER_ALIVE_MIN = 15

# ⭐ WHICH SKILLS A SESSION MUST HAVE INVOKED BEFORE IT MAY DISPATCH ANYTHING - two booleans,
# and the split between them is the point.
#
# `dispatch-protocol` is what this plugin IS. It says how a wave is planned, laid out on disk
# and paced, and every mechanical part of it is what the gate enforces - so a session that
# dispatches without it is being refused by rules it never read. Required by default.
#
# ⛔ `unattended-work` IS NOT REQUIRED BY DEFAULT, and that is a correction. It shipped as a
# requirement in 0.22.0 and the owner reversed it for a good reason: a skill exists to give an
# agent a WAY OF WORKING, not to gate it, and this plugin's job is dispatch discipline rather
# than unattended operation. Someone who dispatches sub-tasks while watching the screen needs
# `dispatch-protocol` and has no use for the review rounds, the stall test or the exit bar.
# ⇒ Whether the two must travel together is now the owner's decision, in one switch.
#
# ⚠ THE REQUIREMENT REFUSES EVERY TIME, not once - unlike guard_unattended_first, which nags
# once and stands aside. It is defensible because the fix is always available to the agent:
# invoking a skill is a tool call it can make. ⛔ The residual risk is stated rather than
# hidden - if the skill registry itself is broken, that session cannot dispatch at all. The
# switches are the escape hatch and they belong to the OWNER: the refusal deliberately does
# NOT tell the agent to edit config, because a rule that names its own off switch is a rule
# that gets switched off. See the branch guard for the same decision.
GUARD_DEFAULTS["require_dispatch_protocol"] = True
GUARD_DEFAULTS["require_unattended_work"] = False

# The tools that run a shell. ⚠ BOTH, not just Bash: this harness also exposes a PowerShell
# tool, and `git add -A` through it does exactly the same damage.
SHELL_TOOLS = ("Bash", "PowerShell")

# ⚠ 3 SECONDS, and fail open past it. The hook's whole budget is 15s, and git blocks on
# `index.lock` for as long as another process holds it - so an unlucky moment must cost a
# skipped guard, never a stalled tool call.
GIT_TIMEOUT = 3

DETACHED = "(detached HEAD)"


# ------------------------------------------------------------------- shell string handling

# ⚠ NOT A SHELL PARSER, and it does not need to be. Splitting on the operators is enough to
# find "is there a `git commit` in here", which is the question the chained failure turned
# into. Quoting is not honoured; the cost is a possible false positive from an operator
# inside a quoted string, and the log is what makes that visible. `2>&1` is why a lone `&`
# is NOT a separator here.
_SPLIT = re.compile(r"&&|\|\||;|\||\n|\r")

# Wrappers to strip before asking "what is this segment's command?". ⛔ Without this a
# silenced `timeout 40 grep … 2>/dev/null` walks straight past a starts-with-grep test, and
# `timeout`-prefixed commands are not exotic - this repository's own checks are full of them.
_WRAPPER = re.compile(
    r"^(?:"
    r"[A-Za-z_][A-Za-z_0-9]*=(?:\"[^\"]*\"|'[^']*'|\S*)"     # VAR=value
    r"|timeout\s+-?-?\w*\s*[0-9.]+[smhd]?"
    r"|time|nohup|command|exec|sudo|env|builtin|\\"
    r")\s+")


def segments(command):
    """The command split on shell operators, stripped, empties dropped."""
    return [s.strip() for s in _SPLIT.split(command or "") if s.strip()]


def bare(segment):
    """A segment with leading wrappers, brackets and redirections-before-command removed."""
    s = (segment or "").lstrip("({ \t")
    for _ in range(6):                      # bounded: a pathological string must not loop
        m = _WRAPPER.match(s)
        if not m:
            break
        s = s[m.end():]
    return s


def command_of(payload):
    """The shell command in this payload, or "" when the tool does not run one."""
    if payload.get("tool_name") not in SHELL_TOOLS:
        return ""
    c = (payload.get("tool_input") or {}).get("command")
    return c if isinstance(c, str) else ""


# `git`, optionally with global options, then the subcommand. `-C <path>` and `-c k=v` take a
# value; anything else global is a flag. Written out rather than "git.*commit" because the
# loose form matches a commit message that merely MENTIONS git commit.
_GIT = r"^git(?:\.exe)?\s+(?:(?:-C|-c|--git-dir|--work-tree|--namespace)(?:\s+|=)\S+\s+|-\S+\s+)*"
_COMMIT = re.compile(_GIT + r"commit\b(?P<rest>.*)$", re.S)
_ADD = re.compile(_GIT + r"add\b(?P<rest>.*)$", re.S)
_GIT_GREP = re.compile(_GIT + r"grep\b", re.S)
# Branch-changing commands. ⚠ Used ONLY to decide whether to re-ask git; never as the answer.
_MOVED = re.compile(_GIT + r"(?:checkout|switch|worktree\s+add|restore\s+--source)\b", re.S)

# `-A`, `--all`, or a lone `.` as a whole argument. `git add ./one.py` is a named path and
# must NOT match, which is why the dot form is anchored on both sides.
_ADD_ALL = re.compile(r"(?:^|\s)(?:-[A-Za-z]*A[A-Za-z]*|--all|\.)(?:\s|$)")
# `-m`, `-am`, `--message`. ⚠ `--amend` must not match: the second dash is not preceded by
# whitespace, so the lead-in `(?:^|\s)-` cannot start there.
_DASH_M = re.compile(r"(?:^|\s)(?:-[A-Za-z]*m[A-Za-z]*|--message)(?:\s|=|$)")

# Errors thrown away. `$null` and `NUL` are the PowerShell and cmd spellings of the same act.
_SILENCED = re.compile(r"2\s*>\s*(?:/dev/null|\$null|NUL|nul)(?:\s|$)")
# ⚠ `-s` MEANS DIFFERENT THINGS, and the long flag does not. For grep `-s` is
# --no-messages; for ripgrep `-s` is --case-sensitive and silences nothing at all. Getting
# that backwards would refuse a correct command and teach the owner to switch the guard off,
# so `-s` is checked for grep only - while `--no-messages`, which means the same thing in
# both, is checked for both.
_S_FLAG_TOOLS = ("grep", "egrep", "fgrep")
_S_FLAG = re.compile(r"(?:^|\s)-[A-Za-z]*s[A-Za-z]*(?:\s|$)")
_LONG_QUIET = re.compile(r"(?:^|\s)--no-messages(?:\s|$)")
SEARCH_TOOLS = ("grep", "egrep", "fgrep", "rg", "find", "ls")


def _head(seg):
    """The command word of a bare segment, lowercased, extension dropped."""
    m = re.match(r"^([^\s]+)", seg)
    if not m:
        return ""
    w = m.group(1).replace("\\", "/").rsplit("/", 1)[-1].lower()
    return w[:-4] if w.endswith(".exe") else w


# ------------------------------------------------------------------------------- git state

def _git(root, args, timeout=GIT_TIMEOUT):
    """(returncode, stdout) - or (None, "") when git could not be run at all."""
    try:
        p = subprocess.Popen(["git", "-C", root] + list(args),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        out, _err = p.communicate(timeout=timeout)
    except Exception:
        return None, ""
    return p.returncode, (out or b"").decode("utf-8", "replace")


def current_branch(root):
    """The branch HEAD is on, DETACHED when there is none, or None when git cannot say.

    ⭐ `symbolic-ref` rather than `rev-parse --abbrev-ref`: in a repository with no commit
    yet, symbolic-ref still names the unborn branch and rev-parse fails outright - and a
    first commit is exactly when a wrong answer here is least welcome.

    ⚠ `-q` EXITS 1 FOR DETACHED HEAD AND FOR "NOT A REPOSITORY" ALIKE, so the two are told
    apart with a second question rather than guessed at. Detached HEAD is a real state a
    session can sit in; reporting it as "git is unusable" would silently disable the guard.
    """
    rc, out = _git(root, ["symbolic-ref", "--short", "-q", "HEAD"])
    if rc == 0:
        return out.strip() or DETACHED
    if rc is None:
        return None
    rc2, _ = _git(root, ["rev-parse", "--git-dir"])
    return DETACHED if rc2 == 0 else None


def _repo_key(root):
    """A short, stable id for a checkout. ⭐ The branch record is per (session, repository):
    one session can work in two checkouts, and a single record would call the first one's
    branch "selected" and refuse the first commit in the second."""
    norm = os.path.normcase(os.path.abspath(root or "."))
    return hashlib.md5(norm.encode("utf-8", "replace")).hexdigest()[:8]


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def _write(path, text):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    except OSError:
        return False


def branch_mark(ctx, root=None):
    return ctx["state"]("branch-%s" % _repo_key(root or ctx["root"]))


def record_branch(ctx, root=None, branch=None):
    """Record the branch this session is working on. Returns what was recorded, or None."""
    root = root or ctx["root"]
    b = branch if branch is not None else current_branch(root)
    if b is None:
        return None
    _write(branch_mark(ctx, root), b)
    return b


# ------------------------------------------------------------------------------- verdicts

DENY = "deny"
WARN = "warn"


def _v(kind, key, model, screen=None):
    return {"kind": kind, "key": key, "model": model, "screen": screen}


# --------------------------------------------------------------------------------- guards
# Every guard: (payload, ctx, segs) -> a verdict, or None to say nothing. `segs` is the list
# of BARE segments. Guards must not raise, but check() assumes they might.

def g_commit_branch(payload, ctx, segs):
    """A commit on a branch this session did not select.

    ⛔ THIS IS THE ONE THAT CAUSED REAL DAMAGE, and it is a PER-COMMIT condition, not a
    per-session one: in a shared working tree another session can `checkout` under you
    between two of your commits. Asking once at session start would have caught nothing.
    """
    if not any(_COMMIT.match(s) for s in segs):
        return None
    root = ctx["root"]
    actual = current_branch(root)
    if actual is None:
        # Not a git repository, or git is unusable right now. Nothing to compare against.
        ctx["log"]("CMD-ADVISORY(commit-branch: git cannot name a branch in %s)" % root)
        return None
    mark = branch_mark(ctx, root)
    recorded = _read(mark)
    if recorded is None:
        # ⭐ FIRST COMMIT IN THIS REPOSITORY FOR THIS SESSION: record and allow. Refusing
        # here would refuse a commit for a record nobody was ever told to create - the same
        # shape as the unstamped-session rule.
        _write(mark, actual)
        ctx["log"]("CMD-ADVISORY(commit-branch: recorded %s for %s)" % (actual, root))
        return None
    if recorded == actual:
        return None
    return _v(DENY, "guard_commit_branch",
              "dispatch gate: `git commit` REFUSED. This session selected branch `%s`; HEAD "
              "is on `%s` now, so another session moved this shared working tree under you. "
              "⛔ Do NOT switch it back - that breaks their work in flight. Commit from a "
              "throwaway clone instead: `git clone . ../dg-tmp`, commit and push there, then "
              "delete it. ⚠ Say this to the user before doing anything else: two sessions are "
              "sharing one working tree and it moved under you."
              # ⛔ NOT "each one needs its own worktree" - that sentence shipped until 0.62.0
              # and said the opposite of the owner's rule ("no worktree workaround") and of
              # the cowork skill ("do not give each session its own copy of the work"). One
              # shared tree, one owner of the irreversible operations, a throwaway clone for
              # the commit that cannot land here. Pinned by test_guards.py.
              % (recorded, actual),
              # ⭐ ON THE SCREEN TOO: this one means somebody else's branch nearly received
              # a commit, and only a person can decide how the two sessions share the tree.
              "dispatch-guard: `git commit` REFUSED - this session picked `%s`, the tree is "
              "on `%s`. Another session moved it. Nothing was committed." % (recorded, actual))


# ⚠ WIN review of 0.93.5: on Windows the same shells arrive as `bash.exe`, `sh.exe` or a full path, and
# PowerShell and cmd read commands from stdin too (`pwsh -Command - <<EOF`) - each slipped through as data.
_SHELLS = frozenset(("sh", "bash", "zsh", "dash", "ksh", "fish", "pwsh", "powershell", "cmd"))


_FIRST_WORD = re.compile(r"""\s*(?:"([^"]*)"|'([^']*)'|(\S+))""")


def _first_word(text):
    """The command word of a segment, a quoted one whole (`"C:/Program Files/Git/bin/bash.exe"`)."""
    m = _FIRST_WORD.match(text or "")
    return (m.group(1) or m.group(2) or m.group(3) or "") if m else ""


def _shell_name(word):
    """`C:/Program Files/Git/bin/bash.exe` -> `bash`: base name, lower case, without `.exe`."""
    name = os.path.basename(word.strip("\"'").replace("\\", "/")).lower()
    return name[:-4] if name.endswith(".exe") else name


def _heredoc_runs_shell(command):
    """True when a heredoc BODY in `command` is itself run as shell code (`bash <<EOF`, `… | sh`)."""
    for line in (command or "").splitlines():
        if not _HEREDOC.search(line):
            continue
        for seg in segments(line):
            word = _first_word(bare(seg))
            if word and _shell_name(word) in _SHELLS:
                return True
    return False


def g_add_all(payload, ctx, segs):
    """`git add -A` / `git add .` / `git add --all` in a tree somebody else may be editing.

    ⭐ 0.93.5 (owner 2026-12-19: 「修掉 add-all 誤擋 heredoc 的問題」): a heredoc BODY is data - a commit message
    that merely mentions the flag was refused. Bodies are dropped first, unless the heredoc is fed to a
    shell (`bash <<EOF`), where the body IS commands and is still checked."""
    cmd = command_of(payload)
    if cmd and _HEREDOC.search(cmd) and not _heredoc_runs_shell(cmd):
        segs = [bare(s) for s in segments(_strip_heredocs(cmd))]
    for s in segs:
        m = _ADD.match(s)
        if m and _ADD_ALL.search(m.group("rest")):
            return _v(DENY, "guard_add_all",
                      "dispatch gate: `git add -A` (or `.` / `--all`) is refused. Stage the "
                      "paths you changed, BY NAME. In a shared working tree this stages "
                      "whatever every other session has been editing - that is how two "
                      "unrelated files entered someone else's commit. It costs one flag.")
    return None


def g_commit_message_file(payload, ctx, segs):
    """`git commit -m` - the message loses characters to the shell, silently."""
    for s in segs:
        m = _COMMIT.match(s)
        if m and _DASH_M.search(m.group("rest")):
            return _v(DENY, "guard_commit_message_file",
                      "dispatch gate: `git commit -m` is refused. Write the message to a file "
                      "and use `git commit -F <path>`. A message on the command line loses "
                      "parentheses, backticks and `::` to the shell, and the damage is only "
                      "visible in `git log` afterwards - when it is already history.")
    return None


def g_silenced_search(payload, ctx, segs):
    """A search whose errors were thrown away.

    ⛔ That flag is exactly what converts "you searched the wrong place" into "there is
    nothing there". The two outputs are identical, and the second one is a conclusion.
    """
    for s in segs:
        head = _head(s)
        is_git_grep = bool(_GIT_GREP.match(s))
        if head not in SEARCH_TOOLS and not is_git_grep:
            continue
        why = None
        if _SILENCED.search(s):
            why = "its errors are redirected away"
        elif _LONG_QUIET.search(s):
            why = "`--no-messages` silences them"
        elif (head in _S_FLAG_TOOLS or is_git_grep) and _S_FLAG.search(s):
            why = "`-s` silences them"
        if why:
            return _v(DENY, "guard_silenced_search",
                      "dispatch gate: this search is refused because %s. Run it bare, READ the "
                      "error, and filter afterwards if the noise is real. A silenced search "
                      "returns the same empty output whether the path was wrong or the match "
                      "was absent - and only one of those is an answer." % why)
    return None


def g_relative_cd(payload, ctx, segs):
    """`cd <relative path> && …` - when the `cd` fails, the rest silently does not run.

    ⚠ WARN, NOT REFUSE, and the reason is a limit rather than a preference. The prompt for
    this guard allowed a refusal if the target's existence could be tested - it cannot. The
    shell's working directory PERSISTS between tool calls and the hook payload does not carry
    it, so the gate does not know what the relative path will be resolved against. Refusing
    on "not found under the payload cwd" would refuse correct commands. The existence test is
    still reported, as a hint, when it fails.
    """
    if len(segs) < 2:
        return None
    m = re.match(r"^cd\s+(?P<t>\"[^\"]+\"|'[^']+'|[^\s;&|]+)", segs[0])
    if not m:
        return None
    target = m.group("t").strip("\"'")
    if (target.startswith(("/", "~", "\\", "-", "$")) or re.match(r"^[A-Za-z]:", target)):
        return None                     # absolute, home, `cd -`, or a variable
    here = payload.get("cwd") or ctx.get("root") or "."
    seen = os.path.isdir(os.path.join(here, target.replace("/", os.sep)))
    return _v(WARN, "guard_relative_cd",
              "dispatch gate WARNING: `cd %s && …` uses a RELATIVE path. The shell's working "
              "directory persists between calls, so this can resolve somewhere else than last "
              "time - and when the `cd` fails, every later command in the chain does not run "
              "and prints a clean-looking nothing. %s Use an absolute path, or `cd … || exit 1`."
              % (target,
                 "⛔ It does not exist under %s right now." % here if not seen
                 else "(It does exist under %s.)" % here))


# ------------------------------------------------- deletes Claude Code holds for the owner (0.75.8)

# ⛔ THE DIALOG THIS PREVENTS IS CLAUDE CODE'S OWN, and bypassPermissions does not clear it. Measured
# 2026-10-21 on Claude Code 2.1.291 (headless, Windows): "Dangerous rm operation detected … This command
# changes directories before the removal, so the relative glob target cannot be statically resolved.
# This requires explicit approval and cannot be auto-allowed by permission rules." - and for the
# PowerShell tool "Remove-Item on system path 'out\*' is blocked". A wii session waited 7.3 h on one.
# ⇒ Refused here FIRST, with a rewrite that runs, so the agent fixes it instead of waiting for a person.
# Every matched shape was measured HELD and every pinned RAN shape passes (test_held_delete.py); an
# unmeasured shape is not matched. Re-probe after a Claude Code update - ADR
# Memory/tasks/20261021-105230-held-delete-guard (§6). shortcut: mirrors a harness check by string,
# so it goes stale when the harness changes; upgrade by re-running scratch/00-probes there.
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z_0-9]*)\1")
_HD_SKIP = frozenset(("time", "nohup", "command", "exec", "sudo", "env", "builtin"))
_CD_HEADS = frozenset(("cd", "pushd", "chdir"))
_PS_RM_HEADS = frozenset(("remove-item", "rm", "del", "ri"))
_PS_VALUE_PARAMS = frozenset(("-include", "-exclude", "-filter", "-erroraction", "-warningaction",
                              "-informationaction", "-errorvariable", "-outvariable", "-credential",
                              "-stream"))


def _strip_heredocs(command):
    """The command without heredoc BODIES: a body is data, never a `cd` or an `rm` (review N2, P6)."""
    out, end = [], None
    for line in (command or "").splitlines():
        if end is not None:
            if line.strip() == end:
                end = None
            continue
        out.append(line)
        m = _HEREDOC.search(line)
        if m:
            end = m.group(2)
    return "\n".join(out)


def _shell_segments(command, escape="\\"):
    """[(words, in_subshell)] - split on && || ; | newline and ( ) OUTSIDE quotes, words joined
    across adjacent quoted parts (`"$D"/*` is ONE word, review N3), raw text kept, `$(…)` kept whole."""
    segs, words, cur = [], [], ""
    quote, depth, sub, i, n = None, 0, 0, 0, len(command)
    seg_sub = [False]

    def end_word():
        nonlocal cur
        if cur:
            words.append(cur)
            cur = ""

    def end_seg():
        end_word()
        if words:
            segs.append((list(words), seg_sub[0]))
        del words[:]
        seg_sub[0] = sub > 0

    while i < n:
        c = command[i]
        if quote:
            cur += c
            if c == escape and quote == '"' and i + 1 < n:
                cur += command[i + 1]
                i += 1
            elif c == quote:
                quote = None
        elif depth:
            cur += c
            depth += (c == "(") - (c == ")")
        elif c == escape and i + 1 < n:
            cur += c + command[i + 1]
            i += 1
        elif c in "'\"":
            quote = c
            cur += c
        elif c == "$" and command[i + 1:i + 2] == "(":
            cur += "$("
            depth = 1
            i += 1
        elif command.startswith(("&&", "||"), i):
            end_seg()
            i += 1
        elif c in ";|\n\r":
            end_seg()
        elif c == "(" and not cur:
            end_seg()
            sub += 1
            seg_sub[0] = True
        elif c == ")" and sub:
            end_seg()
            sub -= 1
            seg_sub[0] = sub > 0
        elif c in " \t":
            end_word()
        else:
            cur += c
        i += 1
    end_seg()
    return segs


def _head_words(words):
    """The words from the command word on: leading VAR=value and wrappers dropped."""
    i = 0
    while i < len(words):
        w = words[i]
        if re.match(r"^[A-Za-z_][A-Za-z_0-9]*=", w) or w in _HD_SKIP:
            i += 1
        elif w == "timeout":
            i += 1
            while i < len(words) and (words[i].startswith("-") or re.match(r"^[0-9.]+[smhd]?$", words[i])):
                i += 1
        else:
            break
    return words[i:]


def _unresolvable_cd(words, in_subshell):
    """True for a directory change Claude Code cannot resolve (measured: relative cd/pushd, any
    `(cd …)` subshell, and on Windows an unquoted MSYS `/x/…` target). Anything else: False."""
    w = _head_words(words)
    if not w or w[0].lower() not in _CD_HEADS:
        return False
    if in_subshell:
        return True
    args = [a for a in w[1:] if not a.startswith(("-", ">", "<", "2>", "1>"))]
    if not args:
        return False
    t = args[0]
    if t[0] in "'\"$~" or re.match(r"^[A-Za-z]:", t):
        return False                    # quoted, variable, home, drive letter: resolvable or unmeasured
    if t.startswith("/"):
        return os.name == "nt" and bool(re.match(r"^/[A-Za-z](?:/|$)", t))
    return True


def _bare_star_word(word):
    """True when the word's last path component is an unquoted bare `*` (`out/*`, `*`, `"$D"/*`)."""
    if not (word == "*" or word.endswith("/*")):
        return False
    quote = None
    for c in word[:-1]:
        if quote:
            quote = None if c == quote else quote
        elif c in "'\"":
            quote = c
    return quote is None


def _held_rm(words):
    """An `rm` with a relative (or plain-`$`) bare-`*` argument - `"${VAR:?}"/*` is exempt (measured RAN)."""
    w = _head_words(words)
    if not w or w[0] != "rm":
        return None
    for a in w[1:]:
        if a.startswith("-") or not _bare_star_word(a):
            continue
        s = a.lstrip("'\"")
        if s.startswith("${") and ":?" in s.split("}")[0]:
            continue
        if s.startswith(("/", "~")) or re.match(r"^[A-Za-z]:", s):
            continue
        return a
    return None


# ⛔ A SECOND HOLD, WITH NO DIRECTORY CHANGE AT ALL (0.75.9). Measured 2026-10-22 on Claude Code 2.1.304
# (headless, macOS): in a command that defines a shell function or runs `eval`, Claude Code parses a
# single-quoted string AGAIN, and an `rm` after a separator in it (`&&` `||` `;` `|`, escaped or not)
# whose target is empty when its variable is - so `/` - is held: "... this rm is parsed again before it
# runs (it is inside a quoted string or after eval)". DevWK-Mac's mutation runner stopped on a sed
# replacement TEXT that way. Boundary, ~90 shapes HELD and RAN: ADDENDUM-0.75.9.md in the ADR folder above.
# shortcut: mirrors a harness parser quirk by regex; re-probe after a Claude Code update.
_FUNC_DEF = re.compile(r"(?:^|[\s;&|(){}])(?:function\s+[A-Za-z_][\w.:-]*|[A-Za-z_][\w.:-]*\s*\(\s*\))\s*\{")
_RP_SEP = re.compile(r"\\?&\\?&|\\?\|\\?\||\\?;|\\?\|")
_ROOT_TARGET = re.compile(r'^("?)\$(?:\{[A-Za-z_][A-Za-z_0-9]*\}|[A-Za-z_][A-Za-z_0-9]*)\1/\*?$')
_COMMENT = re.compile(r"(?m)(?:^|(?<=[\s;&|]))#.*$")
_KEYWORDS = frozenset(("then", "do", "else", "elif", "if", "while", "until", "!", "{"))


def _unquoted(command):
    """The command with quoted text dropped. A linear scan: the regex it replaces was quadratic on an
    unclosed `"` followed by many `\\"` (12-16 s on 100 KB, review R2 B1) - and a hook that times out allows."""
    out, q, i, n = [], None, 0, len(command)
    while i < n:
        c = command[i]
        if q:
            if c == "\\" and q == '"':
                i += 1
            elif c == q:
                q = None
        elif c in "'\"":
            q = c
            out.append(" ")
        elif c == "\\":
            out.append(command[i:i + 2])
            i += 1
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _single_quoted_value(word):
    """The word's shell value, or None when no single-quoted piece is in it (a double-quoted
    string is NOT parsed again - L07 RAN). `'a && '\\''b …'` is one value (U17 HELD)."""
    out, q, seen, i = [], None, False, 0
    while i < len(word):
        c = word[i]
        if q == "'":
            q = None if c == "'" else q
            if q:
                out.append(c)
        elif q == '"':
            if c == '"':
                q = None
            elif c == "\\" and word[i + 1:i + 2] in ('"', "\\", "$", "`"):
                i += 1
                out.append(word[i])
            else:
                out.append(c)
        elif c in "'\"":
            q, seen = c, seen or c == "'"
        elif c == "\\" and i + 1 < len(word):
            i += 1
            out.append(word[i])
        else:
            out.append(c)
        i += 1
    return "".join(out) if seen else None


def _reparsed_rm(command, segs):
    """The `rm …` text Claude Code parses again and holds (see above), else None."""
    # Function text inside quotes or a comment is not a definition (M01, N03, P01, O16 RAN); `eval` after
    # then/do/else is a command (P11 HELD).
    code = _COMMENT.sub("", _unquoted(command))
    heads = [_head_words(w) for w, _sub in segs]
    for h in heads:
        while h and h[0] in _KEYWORDS:
            h.pop(0)
    if not (_FUNC_DEF.search(code) or any(h and h[0] == "eval" for h in heads)):
        return None
    for words, _sub in segs:
        for word in words:
            text = _single_quoted_value(word)
            if text is not None:
                for chunk in _RP_SEP.split(text)[1:]:      # an rm opening the string itself RAN
                    w = chunk.split()
                    if w and w[0] == "rm" and any(_ROOT_TARGET.match(t) for t in w[1:]):
                        return chunk.strip()
    return None


# ⛔ A THIRD HOLD: TWO VARIABLES IT CANNOT RESOLVE (0.75.11). Measured 2026-10-22 on Claude Code 2.1.291
# (Windows, headless): "This command sets $D from `$S/$k`, which is the filesystem root when the variable
# in it is empty ... A `${D:?}` guard does not help, because $D is not empty." An rm target with TWO or
# more unchecked variables is held when any of them is one this command did not set before the rm (a
# `for` variable, an environment variable) or when a loop has already run (`done` before the rm - even
# variables set after it). Followed through a same-command D=. RAN: one variable (`"$X/a"`), both set
# earlier with no loop yet (`k=a && rm -rf "$S/$k"`), inside the loop body, every part `${x:?}`-checked.
# A Game session stopped on exactly this. Boundary: ADDENDUM-0.75.11.md in the ADR folder above.
# shortcut: mirrors a harness check by regex; re-probe after a Claude Code update.
_EXPANSION = re.compile(r"\$\{([A-Za-z_][A-Za-z_0-9]*)(:\?[^}]*)?\}|\$([A-Za-z_][A-Za-z_0-9]*)")
_ONE_VAR = re.compile(r"\$\{?([A-Za-z_][A-Za-z_0-9]*)(?::\?[^}]*)?\}?")


def _unresolved_rm(segs):
    """(rm argument, the expression it stands for) when Claude Code holds it as above, else None."""
    assigned, done_seen = {}, False
    for words, _sub in segs:
        h = _head_words(words)
        while h and h[0] in _KEYWORDS:
            h = _head_words(h[1:])
        if h and h[0] == "rm":
            for arg in h[1:]:
                if arg.startswith("-"):
                    continue
                one = _ONE_VAR.fullmatch(arg.strip("'\""))
                expr = assigned.get(one.group(1), arg) if one else arg
                unchecked = {m.group(1) or m.group(3) for m in _EXPANSION.finditer(expr) if not m.group(2)}
                if len(unchecked) >= 2 and (done_seen or not unchecked <= set(assigned)):
                    return arg, expr
        if h and h[0] == "done":
            done_seen = True
        for w in words:                         # assignments count from the NEXT segment on
            m = re.match(r"^([A-Za-z_][A-Za-z_0-9]*)=(.*)$", w, re.S)
            if m:
                assigned[m.group(1)] = m.group(2)
    return None


def _ps_held_remove(words):
    """A Remove-Item (or rm/del/ri) whose path argument ends in a bare `*` - relative or absolute."""
    if not words or words[0].lower() not in _PS_RM_HEADS:
        return None
    skip = False
    for a in words[1:]:
        if skip:
            skip = False
            continue
        low = a.lower()
        if low in _PS_VALUE_PARAMS:
            skip = True
            continue
        if a.startswith("-"):
            continue
        last = re.split(r"[\\/]", a.strip("'\""))[-1]
        if last == "*":
            return a
    return None


def _scratch_tool(ctx):
    """The scratch-delete command (0.75.12), version-free through the shim; a plain form if shim will not load."""
    try:
        import shim
        return shim.command(ctx.get("sdir") or os.path.expanduser("~/.claude/dispatch-guard"), "scratch_clean.py")
    except Exception:
        return "bash ~/.claude/dispatch-guard/run.sh scratch_clean.py"


def g_held_delete(payload, ctx, segs):
    """A delete Claude Code will stop for the owner to approve - refused first, with a rewrite."""
    cmd = command_of(payload)
    if payload.get("tool_name") == "PowerShell":
        for words, _sub in _shell_segments(cmd, escape="`"):
            hit = _ps_held_remove(words)
            if hit:
                ctx["log"]("CMD-HELD-DELETE %s" % " ".join(cmd.split())[:500])
                return _v(DENY, "guard_held_delete",
                          "dispatch gate: this delete is refused BEFORE Claude Code refuses it - Claude Code "
                          "blocks `Remove-Item` on a path ending in a bare `*` (`%s`) as a protected path. "
                          "Delete the SAME entries in ONE command: `Get-ChildItem <dir> | Remove-Item -Recurse "
                          "-Force` (add -Force to Get-ChildItem too if the original had -Force - it decides "
                          "whether hidden entries go). Remove any link inside first: never delete through a "
                          "link (rule 8)." % hit)
        return None
    stripped = _strip_heredocs(cmd)
    parts = _shell_segments(stripped)
    hit = _reparsed_rm(stripped, parts)
    if hit:
        ctx["log"]("CMD-HELD-DELETE(reparsed) %s" % " ".join(cmd.split())[:500])
        return _v(DENY, "guard_held_delete",
                  "dispatch gate: this command is refused BEFORE Claude Code stops for it. It defines a "
                  "shell function (or runs eval), and Claude Code then parses this quoted text AGAIN as a "
                  "command: `%s` - an rm whose target is `/` when its variable is empty. It holds that "
                  "for the owner's explicit approval even when the text is only data (a sed replacement, "
                  "a message); it cannot be auto-allowed, and the task waits until a person clicks. "
                  "Rewrite: put that text in a file with the Write tool and pass the file instead (e.g. "
                  "`sed -f <file>`), or move the function into a script file and run it. If the rm is "
                  "real, make its target unable to become `/`: `\"${VAR:?}\"/`, or a literal absolute "
                  "path. Never delete through a link (rule 8)." % hit[:120])
    lv = _unresolved_rm(parts)
    if lv:
        ctx["log"]("CMD-HELD-DELETE(unresolved) %s" % " ".join(cmd.split())[:500])
        return _v(DENY, "guard_held_delete",
                  "dispatch gate: this delete is refused BEFORE Claude Code stops for it. Claude Code holds "
                  "`rm … %s` (built from `%s`): two or more variables it cannot resolve - a `for` loop "
                  "variable, one this command did not set before the rm, or any variable once a loop has "
                  "run - which it reads as `/` when they are empty; a `${D:?}` on a variable set from them "
                  "does not help. It cannot be auto-allowed, and the task waits until a person clicks. "
                  "Rewrite with EVERY part checked: `rm -rf \"${S:?}/${k:?}\"` (or `D=\"${S:?}/${k:?}\"; "
                  "rm -rf \"$D\"`), or loop over literal absolute paths: `for d in /abs/a /abs/b; do rm -rf "
                  "\"$d\"; done`. For scratch, `%s %s` in the same place deletes the same thing with no "
                  "`rm` for Claude Code to stop on. Never delete through a link (rule 8)."
                  % (lv[0][:80], lv[1][:80], _scratch_tool(ctx), lv[0][:80]))
    if not any(_unresolvable_cd(w, sub) for w, sub in parts):
        return None
    for words, _sub in parts:
        hit = _held_rm(words)
        if hit:
            ctx["log"]("CMD-HELD-DELETE %s" % " ".join(cmd.split())[:500])
            return _v(DENY, "guard_held_delete",
                      "dispatch gate: this delete is refused BEFORE Claude Code stops for it. Claude Code "
                      "holds `rm … %s` (a bare `*`) in a command that also changes directory for the owner's "
                      "explicit approval - it cannot be auto-allowed, and the task waits until a person "
                      "clicks. Rewrite it to delete the SAME entries in ONE command: write the directory as "
                      "an absolute path (`rm -rf D:/abs/dir/*`, `rm -rf /abs/dir/*`), or name it through a "
                      "checked variable: `D=<dir> && rm -rf \"${D:?}\"/*`. For scratch, `%s %s` in the same "
                      "command deletes the same entries with no `rm` for Claude Code to stop on. ⛔ Do not "
                      "split it into two tool calls - the working directory can differ in the next one. "
                      "Remove any link inside first: never delete through a link (rule 8)."
                      % (hit, _scratch_tool(ctx), hit))
    return None


# ------------------------------------------------------- append-only records (cowork rule 3)

# ⭐ THE FILE DECLARES ITSELF. No configured path list: cowork's rule 3 is "one append-only
# shared record", and the record its four authors actually kept carries the word in its H1
# (`# cowork skill — 認領板（append-only）`). A list in config is one more thing that drifts.
# ⛔ THE FIRST HEADING, OR AN EXPLICIT COMMENT - NOT "ANYWHERE IN THE HEAD". Measured 2026-09-19
# over 21 979 files: the loose rule marked the skill's own SKILL.md (rule 1's prose) and the
# ADR that proposed it, both files that must be edited in place. The heading rule marked one.
APPEND_ONLY_HEAD = 2048
FILE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
_AO_WORD = re.compile(r"append[- ]only", re.I)
# ⛔ THE COMMENT MUST STAND ON A LINE OF ITS OWN. The first version matched it anywhere in the
# head - and the installed 0.63.0 hook then refused an Edit of the cowork skill's OWN reading
# copy, because its rule 3 mentions `<!-- append-only -->` in backticks within the first 2 KB.
# A document that DESCRIBES the marker is not a record that carries it (0.63.1, review D's
# session, found by the gate itself).
_AO_COMMENT = re.compile(r"^[ \t]*<!--\s*append[- ]only\s*-->[ \t]*$", re.I | re.M)
# A single `>` that is not half of `>>`, optional space, then EITHER a double-quoted token,
# a single-quoted token, or a bare one. `2>x` and `&>x` truncate too and are meant to match;
# `2>&1` yields `&1`, which is no file. ⛔ Three alternations, not one optional quote with a
# backreference: the first version (0.63.0 as committed) wrote `([\"']?)([^\s\"']+)\1`, whose
# middle group excluded whitespace - so a quoted path CONTAINING A SPACE, the one case where
# the quotes are needed, never matched, and `echo x > "board dir/BOARD.md"` truncated a marked
# file with CMD-ALLOW. Found by code review A, 2026-09-21, against 17 shapes.
_REDIRECT = re.compile(r"""(?<!>)>(?!>)\s*(?:"([^"]+)"|'([^']+)'|([^\s"'|;&]+))""")
# A leading `cd <dir>` in the SAME command: later segments resolve against it INSTEAD of the
# payload cwd - that is where they run. Code review A measured `cd board && echo x > BOARD.md`
# passing with only the relative-cd WARN. ⛔ Same three alternations as _REDIRECT: review C
# measured the first version (optional quote + backreference) blind to `cd "board dir" && …`,
# the exact shape F1 condemned one commit earlier. ⚠ Only the FIRST segment's cd is honoured;
# `cd a && cd .. && …`, `pushd`, `cd --` and `(cd x && …)` are unseen - PROTOCOL.md §4.
# ⚠ EVERY leading cd segment is honoured in sequence (0.63.1): review D measured
# `cd board && cd .. && echo x > BOARD.md` refused on board/BOARD.md when only the first was.
# Case-insensitive, and the PowerShell spellings too - `CD`, `Set-Location`, `sl`, `chdir`,
# `pushd` all resolved against the payload cwd before (review D, D4).
_CD_FIRST = re.compile(r"""^(?:cd|chdir|sl|set-location|pushd)\s+(?:"([^"]+)"|'([^']+)'|([^\s"'|;&]+))\s*$""",
                       re.I)
# YAML frontmatter at the top of a file: skipped before looking for the first `#` line, so a
# `# comment` inside the block is not read as the file's first heading (review A, F7).
# ⛔ Only when the block looks like YAML - the first non-blank, non-comment line after the
# opening `---` is a key. Review C measured the unguarded version eating a Markdown horizontal
# rule on line 1 together with the marked H1 below it; review D measured the key-on-line-2
# version NOT skipping frontmatter that begins with a `# generated` comment, whose comment then
# became the file's "first heading" in both directions (false mark, and a hidden real H1).
_FRONTMATTER = re.compile(
    r"\A---\r?\n(?=(?:[ \t]*(?:#[^\n]*)?\r?\n)*[ \t]*[A-Za-z_][\w.-]*\s*:).*?\r?\n---\r?\n", re.S)
UNREADABLE = "unreadable"   # append_only_marker's answer when the file cannot be opened
# A token the gate cannot expand: a variable, a glob, a home. Skipped and logged, never guessed.
_UNRESOLVABLE = re.compile(r"[$%~*?\[\]{}]")
_QUOTED_TOKEN = re.compile(r"\"[^\"]*\"|'[^']*'|\S+")
AO_SKIP = "skip"        # an input shape the rule cannot judge: allowed, and logged as such


def append_only_marker(path):
    """The line that declares `path` append-only; None when unmarked; UNREADABLE when the
    file could not be opened - so the callers can LOG that, because "could not read" and
    "unmarked" must not look the same (review A, F6).

    Marked when, inside the first APPEND_ONLY_HEAD bytes, EITHER an HTML comment
    `<!-- append-only -->` appears OR the first line that starts with `#` contains the words.
    A leading YAML frontmatter block is skipped first. ⚠ Any heading level counts, and so does
    a `#` line inside a leading code fence - both are the narrowing steps the ADR names if a
    false refusal is ever measured (R1).
    """
    if not os.path.isfile(path):
        return None                       # absent is "unmarked", not "unreadable"
    try:
        with open(path, "rb") as f:
            head = f.read(APPEND_ONLY_HEAD).decode("utf-8-sig", "replace")
    except (OSError, ValueError):
        return UNREADABLE
    m = _AO_COMMENT.search(head)
    if m:
        return m.group(0).strip()
    head = _FRONTMATTER.sub("", head, count=1)
    for line in head.splitlines():
        if line.lstrip().startswith("#"):
            return line.strip() if _AO_WORD.search(line) else None
    return None


def _norm(text):
    """CRLF folded to LF and a BOM dropped - the two ways a tool re-encodes what it read."""
    if isinstance(text, bytes):
        text = text.decode("utf-8-sig", "replace")
    return text.replace("\r\n", "\n").lstrip("﻿")


def _edit_reason(current, edit):
    """None when this Edit APPENDS to `current`; AO_SKIP on a shape it cannot judge; else why not.

    ⭐ Both operands rstrip()ed, so an old_string with or without its trailing newline is the
    same anchor. ⛔ An anchor that ALSO occurs earlier is refused whether or not `replace_all`
    is set: with it, every earlier copy is rewritten; without it, the tool edits ONE occurrence
    and the guard cannot tell which - the Edit tool's own rule is that old_string must be
    unique, so this can never refuse an Edit the tool would perform (review A, F3; the first
    version keyed on `replace_all` alone, ADR round 1 N4).
    """
    old, new = edit.get("old_string"), edit.get("new_string")
    if not isinstance(old, str) or not isinstance(new, str):
        return AO_SKIP
    raw = _norm(old)
    o, n, c = raw.rstrip(), _norm(new).rstrip(), current.rstrip()
    if not o or not c.endswith(o):
        return "the Edit's old_string is not the end of the file, so it changes an earlier entry"
    if not n.startswith(o):
        return ("the Edit's new_string does not start with its old_string, so it rewrites the "
                "anchor instead of adding after it")
    # ⛔ THE RAW operand is counted, not the rstripped one: review C measured the rstripped count
    # refusing `old_string="---\n"` on a file `see A---B\nfoo\n---\n`, where the tool itself
    # counts ONE match and would perform the Edit. The tool's uniqueness test is on exact bytes.
    if current.count(raw) > 1:
        return ("the anchor occurs %d times - the tool edits one occurrence and the guard cannot "
                "tell which, and with `replace_all` every earlier one would be rewritten. Make "
                "the anchor longer (the whole last entry, not its last line)" % current.count(raw))
    # ⛔ AND THE ONE OCCURRENCE MUST BE AT THE END. Review D measured a file whose last line
    # repeats an earlier line's TEXT but lacks the trailing newline: the raw count is 1 (only the
    # earlier copy carries the `\n`), the rstripped suffix test passes, and the tool inserts in
    # the MIDDLE. The other half of review C's c1 fix, taken now (0.63.1).
    at = current.find(raw)
    if at >= 0 and current[at + len(raw):].strip():
        return ("the anchor's one occurrence is not at the end of the file, so the Edit would "
                "insert in the middle - include the file's final line in the anchor")
    return None


def file_tool_reason(path, tool, tool_input):
    """Why this file-tool call is NOT an append to `path`: None when it is, AO_SKIP when the
    shape cannot be judged, otherwise one sentence for the refusal."""
    try:
        with open(path, "rb") as f:
            current = _norm(f.read())
    except OSError:
        return AO_SKIP
    if tool == "Write":
        content = tool_input.get("content")
        if not isinstance(content, str):
            return AO_SKIP
        if _norm(content).rstrip().startswith(current.rstrip()):
            return None
        return "a Write replaces the file, and this content does not start with the file's current text"
    if tool == "Edit":
        return _edit_reason(current, tool_input)
    if tool == "MultiEdit":
        # ⚠ Defensive: not in every harness's tool list. Every element must itself be an append
        # to the file AS IT STANDS after the elements before it - so only trailing appends pass.
        edits = tool_input.get("edits")
        if not isinstance(edits, list) or not edits:
            return AO_SKIP
        work = current
        for e in edits:
            if not isinstance(e, dict):
                return AO_SKIP
            why = _edit_reason(work, e)
            if why:
                return why
            o, n, c = _norm(e["old_string"]).rstrip(), _norm(e["new_string"]).rstrip(), work.rstrip()
            work = c[:len(c) - len(o)] + n
        return None
    return AO_SKIP                        # NotebookEdit, and anything newer than this file


def _ao_verdict(path, marker, tool, why):
    return _v(DENY, "guard_append_only",
              "dispatch gate: %s REFUSED - `%s` declares itself append-only (%s), and %s. An "
              "append-only record may only GROW: correct an earlier entry by appending a new one "
              "that says what was wrong, never by rewriting it. Append with `>>`, `tee -a`, "
              "`Add-Content`, or an Edit whose old_string is the file's last ENTRY (long enough "
              "to occur once) and whose new_string starts with it; then check "
              "`after == before + body`. ⚠ A copy of this "
              "file inherits the marker - snapshot to a NEW name, and never copy back onto it."
              % (tool, path, marker, why),
              "dispatch-guard: %s on append-only `%s` refused. Nothing was written."
              % (tool, os.path.basename(path)))


def _tokens(seg):
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'" else t
            for t in _QUOTED_TOKEN.findall(seg)]


def _ps_path(args, names=("-path", "-filepath", "-literalpath")):
    """The paths a PowerShell file cmdlet may act on: the values of the named parameters, else
    EVERY positional argument - `Set-Content -Value x file` puts the value first, and the
    caller's isfile+marker test discards a value that is not a file for free (review A, F4)."""
    low = [a.lower() for a in args]
    named = [args[i + 1] for i, a in enumerate(low) if a in names and i + 1 < len(args)]
    return named or [a for a in args if not a.startswith("-")]


def append_only_targets(seg):
    """The paths a bare segment would TRUNCATE, REWRITE IN PLACE or REMOVE - never the ones it
    appends to or reads.

    ⚠ Destination operand ONLY for cp: copying the record OUT is the `before` step of the
    append check the refusal itself recommends. ⛔ For mv, SOURCE operands too - a move is a
    removal at the source (review A, F5). ⚠ Quoting is not honoured by `segments()`, so a `>`
    inside a quoted string is seen; its token is then prose that resolves to no file.
    """
    out = [next(g for g in m.groups() if g) for m in _REDIRECT.finditer(seg)]
    toks = _tokens(seg)
    if not toks:
        return out
    head = _head(seg)
    args = toks[1:]
    pos = [a for a in args if not a.startswith("-")]
    if head == "tee":
        if not any(a == "--append" or (a.startswith("-") and not a.startswith("--")
                                       and "a" in a[1:]) for a in args):
            out += pos
    elif head == "sed":
        if any(a == "-i" or a.startswith("-i") or a.startswith("--in-place") for a in args) and pos:
            out.append(pos[-1])
    elif head in ("rm", "truncate", "del", "erase"):
        out += pos
    elif head in ("mv", "move") and len(pos) >= 2:
        out += pos
    elif head in ("cp", "copy") and len(pos) >= 2:
        out.append(pos[-1])
    elif head in ("clear-content", "remove-item"):
        out += _ps_path(args)
    elif head in ("set-content", "out-file"):
        if not any(a.lower().startswith("-append") for a in args):
            out += _ps_path(args)
    elif head in ("move-item", "rename-item"):
        # ⛔ EVERY non-flag token, exactly the mv branch - source AND destination, positional or
        # named. Review D measured `Rename-Item board/BOARD.md -NewName old.md` (the ordinary
        # spelling) ALLOWED under a named-OR-positional rule: once one parameter was named the
        # positional source was dropped. A named value is itself a non-flag token, and the
        # caller's isfile+marker test discards a value that is not a file (0.63.1, D1).
        out += pos
    elif head == "copy-item":
        dest = _ps_path(args, ("-destination",))
        out += dest if any(a.lower() == "-destination" for a in args) else dest[-1:]
    return out


def g_append_only(payload, ctx, segs):
    """A shell command that would truncate, rewrite in place or remove a file that declares
    itself append-only. The file-tool half is check_file_tool(); both share the rule above."""
    base = payload.get("cwd") or ctx.get("root") or "."
    rest = list(segs)
    while rest:
        m = _CD_FIRST.match(rest[0])
        if not m:
            break
        target = next(g for g in m.groups() if g)
        if _UNRESOLVABLE.search(target):
            break
        # `cd x && …`: later segments run in x, so x REPLACES the base. ⛔ Not "try both":
        # review C measured `cd sub && echo x > BOARD.md` refused on the cwd's BOARD.md, a
        # file the command never touches. Every leading cd is applied in turn (review D, D3).
        base = os.path.normpath(target if os.path.isabs(target) else os.path.join(base, target))
        rest.pop(0)
    for s in rest:
        for tok in append_only_targets(s):
            if _UNRESOLVABLE.search(tok):
                # ⭐ AN ALLOW, AND NAMED AS ONE. The skip is logged under CMD-ALLOW so the
                # terminal-isolation check reads it as a live session's traffic, which it is.
                ctx["log"]("CMD-ALLOW(guard_append_only unresolved) %s" % tok[:60])
                continue
            p = tok if os.path.isabs(tok) else os.path.join(base, tok)
            if not os.path.isfile(p):
                continue
            marker = append_only_marker(p)
            if marker == UNREADABLE:
                ctx["log"]("CMD-ALLOW(guard_append_only unreadable) %s" % p[-60:])
            elif marker:
                return _ao_verdict(p, marker, "this command",
                                   "it would truncate, rewrite or remove it (`%s`)" % s[:60])
    return None


# --------------------------------------------------- a live peer in this tree (cowork rule 1)

def _minutes(value, default):
    """A positive number of minutes out of a config value, else `default`."""
    if isinstance(value, bool):
        return default
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return v if v > 0 else default


def peer_sessions(ctx, now=None):
    """[(sid, alive_age_s, start_age_s)] for every OTHER session whose `.alive` is within
    `peer_alive_min` and whose START cwd resolves to this call's repository root.

    ⭐ `start_age_s` (0.63.2) is how long ago that session was stamped, from the `.start`
    file's mtime; -1 when unreadable. It is what the DENY log line carries so the owner can
    later tell a live peer from the ghost of a session that has exited but whose `.alive`
    nobody clears - the first real firing (2026-09-21) was most likely this session's own
    pre-restart self. Collected, not yet acted on: Memory/PENDING.md.

    ⭐ NORMCASE ON BOTH SIDES. Measured 2026-09-19: 3 of 118 real `.start` files spell the drive
    `C:` and the rest `c:`, two of the three in one repository - without normcase those peers
    are invisible to each other. ⚠ This session's root follows the payload cwd; a peer's is its
    START cwd. In a marked tree both resolve to the same directory; in a marker-less tree two
    sessions in different subdirectories are NOT peers (a false negative, stated in the ADR).
    ⚠ `.alive` files are pruned by COUNT at session start (dispatch_gate.STATE_KEEP_ALIVE), so a
    live peer beyond the newest 20 is not seen either. Sub-agents share the parent's id and are
    never peers.
    """
    cfg = ctx.get("cfg") or {}
    limit = _minutes(cfg.get("peer_alive_min"), PEER_ALIVE_MIN) * 60
    now = time.time() if now is None else now
    mine = ctx["state"]("alive")
    state_dir = os.path.dirname(mine)
    root = os.path.normcase(os.path.abspath(ctx["root"]))
    peers = []
    try:
        names = os.listdir(state_dir)
    except OSError:
        return peers
    for n in names:
        if not n.endswith(".alive") or n == os.path.basename(mine):
            continue
        sid = n[:-len(".alive")]
        try:
            age = now - os.path.getmtime(os.path.join(state_dir, n))
        except OSError:
            continue
        if age > limit:
            continue
        cwd = ctx["session_cwd"](sid)
        if not cwd:
            continue                      # a pre-0.56 stamp: no cwd recorded, not counted
        if os.path.normcase(os.path.abspath(ctx["repo_root"](cwd))) == root:
            try:
                start_age = now - os.path.getmtime(os.path.join(state_dir, sid + ".start"))
            except OSError:
                start_age = -1
            peers.append((sid, age, start_age))
    return peers


def cowork_first(payload, ctx, enabled=True, what="write to this tree"):
    """Refuse ONE write or commit when another live session shares this repository and this
    session never invoked the `cowork` skill. The same six properties as unattended_first():
    silent once the skill was seen, one mark, off switch logs and does not spend the mark.

    ⚠ ONCE, not until loaded: a Write happens hundreds of times a session, and a skill that
    fails to load would otherwise stop all work. Whether one refusal changes behaviour is NOT
    measured - the ADR's R5 reads the answer out of the gate log.
    """
    if skill_seen(ctx, "cowork"):
        return None
    mark = ctx["state"]("cowork-nagged")
    if os.path.exists(mark):
        return None
    peers = peer_sessions(ctx)
    if not peers:
        return None
    n = len(peers)
    youngest = int(min(age for _, age, _s in peers))
    if not enabled:
        ctx["log"]("CMD-DISABLED(guard_cowork_first) would have refused: %d live peer(s)" % n)
        return None
    # ⭐ THE EVIDENCE LINE (0.63.2), written before the refusal so the two are adjacent in the
    # log: this session's own age, and each peer's heartbeat age and start age. A peer whose
    # heartbeat is OLDER than this session is one that has not moved since this session began -
    # the shape of a ghost. Tools/Debug/cowork_nag_report.py reads these lines back.
    try:
        mine = time.time() - os.path.getmtime(ctx["state"]("start"))
    except OSError:
        mine = -1
    ctx["log"]("COWORK-PEERS sid=%s mine=%ds %s" % (
        str(ctx.get("sid") or "?")[:8], mine,
        " ".join("%s:alive=%ds,start=%ds" % (sid[:8], a, s) for sid, a, s in peers)))
    _write(mark, "1")
    plural = "" if n == 1 else "s"
    return _v(DENY, "guard_cowork_first",
              "dispatch gate: refused ONCE - %d other live session%s %s working in this "
              "repository (youngest heartbeat %ds ago), and this session never invoked the "
              "`cowork` skill. Invoke `dispatch-guard:cowork` now, then retry; the next call is "
              "allowed either way. It says how to claim work before producing it, register "
              "yourself, write to the shared record, and never overwrite a peer - all of which "
              "apply to the %s you are about to make."
              % (n, plural, "is" if n == 1 else "are", youngest, what),
              "dispatch-guard: first write refused - %d other session%s live in this repository "
              "and the agent had not loaded the cowork skill. It is being asked to load it. "
              "This happens at most once per session." % (n, plural))


def g_cowork_first_commit(payload, ctx, segs):
    """The shell half of cowork_first: a `git commit` is the irreversible operation cowork's
    ownership rule is about."""
    if not any(_COMMIT.match(s) for s in segs):
        return None
    cfg = ctx.get("cfg") or {}
    return cowork_first(payload, ctx,
                        enabled=cfg.get("guard_cowork_first", GUARD_DEFAULTS["guard_cowork_first"]),
                        what="commit")


# ------------------------------------------------- re-check-in after a resume (0.78.0)

# ⛔ D8 (ADR 20261001-085000) said "a reminder, not a refusal". Measured 2026-11-12: a resumed session
# read the reminder and skipped it twice; the owner chose to enforce. ADR
# Memory/tasks/20261112-074900-wake-checkin-enforced. The mark is written by dispatch_gate.cowork_wake_note
# only at an attended SessionStart resume with a live peer or cowork used (E1).
WAKE_MARK = "wake-checkin-due"
_BOARD_DIRS = ("checkin", "cowork")


def _checkin_rel(ctx, path):
    """True when `path` is a check-in path (E3): inside cowork_checkin_dir, else inside this repository
    with a `checkin`/`cowork` directory component, `skills/` excluded."""
    root = os.path.normcase(os.path.abspath(ctx.get("root") or "."))
    p = os.path.normcase(os.path.abspath(path or ""))
    if not p.startswith(root + os.sep):
        return False
    rel = p[len(root) + 1:].replace("\\", "/")
    folder = ((ctx.get("cfg") or {}).get("cowork_checkin_dir") or "").strip().strip("/\\")
    if folder:
        return rel.lower().startswith(folder.replace("\\", "/").lower() + "/")
    parts = rel.lower().split("/")
    return parts[0] != "skills" and any(d in parts[:-1] for d in _BOARD_DIRS)


def _checkin_pathspecs(ctx):
    folder = ((ctx.get("cfg") or {}).get("cowork_checkin_dir") or "").strip().strip("/\\")
    if folder:
        return [folder.replace("\\", "/")]
    return [":(glob,icase)**/%s/**" % d for d in _BOARD_DIRS] + [":(exclude)skills/**"]


def _committed_checkin(ctx, sid):
    """True / False: does the working tree or index add a line with `sid` under a check-in path (E2,
    R1-B1: the hook runs before `git add` in a chained commit)? None when git cannot say."""
    root, specs = ctx["root"], _checkin_pathspecs(ctx)
    rc, out = _git(root, ["diff", "HEAD", "-U0", "--"] + specs)
    if rc != 0:
        return None
    if any(l.startswith("+") and not l.startswith("+++") and sid in l for l in out.splitlines()):
        return True
    rc, out = _git(root, ["ls-files", "--others", "--exclude-standard", "--"] + specs)
    if rc != 0:
        return None
    for rel in out.splitlines():                  # a new, untracked check-in file
        text = _read(os.path.join(root, rel))
        if text and sid in text:
            return True
    return False


def _wake_refusal(ctx, why, what):
    sid = ctx.get("sid") or "?"
    return _v(DENY, "guard_wake_checkin",
              "dispatch gate: %s refused ONCE - this session was resumed (%s) and has not re-checked-in. "
              "Re-read the shared board; if this role's check-in does not carry session id `%s` and its "
              "current runtime name (and [ref] for same-machine peers), rewrite it now - a board write "
              "carrying that id is allowed. If the check-in is already current, retry this call: it is "
              "allowed either way." % (what, why or "resumed", sid),
              "dispatch-guard: first write after a resume refused once - the agent is asked to re-check-in.")


def wake_checkin(payload, ctx, is_checkin, what):
    """The shared decision. `is_checkin` is True / False / None (cannot tell -> no verdict, mark kept)."""
    if payload.get("agent_id"):
        return None                               # a sub-agent's call; the mark stays for the parent
    mark = ctx["state"](WAKE_MARK)
    if not os.path.exists(mark):
        return None
    cfg = ctx.get("cfg") or {}
    enabled = _truthy(cfg.get("guard_wake_checkin"), GUARD_DEFAULTS["guard_wake_checkin"])
    if is_checkin is None:
        ctx["log"]("CMD-ALLOW(guard_wake_checkin git-unreadable) mark kept")
        return None
    if is_checkin:
        if enabled:
            os.remove(mark)
            ctx["log"]("WAKE-CHECKIN-DONE %s" % what)
        return None
    v = _wake_refusal(ctx, _read(mark), what)
    if enabled:
        try:
            os.remove(mark)
        except OSError:
            pass
    return v


def g_wake_checkin(payload, ctx, segs):
    """The commit half: a `git commit` while the mark stands."""
    if not any(_COMMIT.match(s) for s in segs):
        return None
    if payload.get("agent_id") or not os.path.exists(ctx["state"](WAKE_MARK)):
        return None
    return wake_checkin(payload, ctx, _committed_checkin(ctx, ctx.get("sid") or "\0"), "commit")


def f_wake_checkin(payload, ctx, tool, path, tool_input):
    """The file-tool half: a write is a check-in when it lands on a check-in path AND carries the id."""
    if payload.get("agent_id") or not os.path.exists(ctx["state"](WAKE_MARK)):
        return None
    sid = ctx.get("sid") or "\0"
    texts = [tool_input.get("content"), tool_input.get("new_string"), tool_input.get("new_source")]
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        texts += [e.get("new_string") for e in edits if isinstance(e, dict)]
    ok = _checkin_rel(ctx, path) and any(isinstance(t, str) and sid in t for t in texts)
    return wake_checkin(payload, ctx, ok, "%s to `%s`" % (tool, os.path.basename(path or "?")))


# ------------------------------------------------------------------- the Codex guards (0.76.0)

def _shell(payload):
    return "powershell" if payload.get("tool_name") == "PowerShell" else "bash"


def g_codex_gate(payload, ctx, segs):
    """A Codex call while the account is at its usage limit (server-measured), or switched off.

    ⭐ Reads the cache only; a stale one starts a detached refresher - unless this switch is off,
    which is why the guard reads its own switch FIRST (it is still called when disabled, so the
    log can say what it would have refused)."""
    import codex_usage
    cmd = command_of(payload)
    if "codex" not in cmd.lower() or not codex_usage.codex_calls(cmd, _shell(payload)):
        return None
    cfg = ctx.get("cfg") or {}
    enabled = _truthy(cfg.get("codex_gate"), GUARD_DEFAULTS["codex_gate"])
    # ⭐ 0.85.0: the command decides which account each call is judged by (ADR 20261205-151454 D6)
    got = codex_usage.gate(ctx["sdir"], enabled=enabled, command=cmd, shell=_shell(payload))
    if not got:
        return None
    return _v(DENY, "codex_gate", got[0], got[1])


def g_codex_account(payload, ctx, segs):
    """A Codex call that names no account while CodexSwitch has accounts registered: refused ONCE per agent (0.91.0).

    Owner 2026-12-12: an agent told to use Codex called the default login instead of picking an account by quota, and
    chose 「第一次擋下來」 - the first account-less call of each agent is refused with what to do; sent again it goes
    through (the default login on purpose). Per AGENT: a sub-agent shares its parent's session id, so the mark carries
    `agent_id` (round-1 B2). Not refused: an UNKNOWN home (export, variable - `call_homes`), `login`/`logout`/`--help`,
    a hook environment that sets CODEX_HOME, Codex switched off, no registry. The mark is spent only when enabled and
    only when it could be written (round 1 N2, round 2 M1)."""
    import codex_usage
    cmd = command_of(payload)
    if "codex" not in cmd.lower() or os.environ.get("CODEX_HOME"):
        return None
    if codex_usage.is_off(codex_usage.codex_config(ctx["sdir"])):
        return None
    bare = [a for a, h in codex_usage.call_homes(cmd, _shell(payload))
            if h is None and not (a and a[0] in ("login", "logout")) and "--help" not in a and "-h" not in a]
    if not bare:
        return None
    import codexswitch
    n = codexswitch.registered_accounts()
    if not n:
        return None
    agent = payload.get("agent_id")
    mark = ctx["state"]("codex-account-nagged" + ("-" + re.sub(r"[^A-Za-z0-9_-]", "_", str(agent))[:64] if agent else ""))
    if os.path.exists(mark):
        return None
    cfg = ctx.get("cfg") or {}
    msg = ("dispatch gate: refused ONCE - this Codex call names no account, and %d Codex account%s %s registered on "
           "this machine with CodexSwitch. Pick one by its quota first: load the `dispatch-guard:codexswitch` skill, run "
           "`bash ~/.claude/dispatch-guard/run.sh codexswitch.py quota --json` (Windows: "
           "`%%USERPROFILE%%\\.claude\\dispatch-guard\\run.cmd codexswitch.py quota --json`), then call Codex as "
           "`CODEX_HOME=<codex_home exactly as printed> codex ...`. To use the default login on purpose, send the "
           "same call again: it is allowed. This happens once per agent."
           % (n, "" if n == 1 else "s", "is" if n == 1 else "are"))
    screen = ("dispatch-guard: a Codex call without an account was refused once; the agent is asked to pick an account "
              "by quota with CodexSwitch.")
    if not _truthy(cfg.get("guard_codex_account"), GUARD_DEFAULTS["guard_codex_account"]):
        return _v(DENY, "guard_codex_account", msg, screen)   # logged as CMD-DISABLED; the mark is not spent
    if not _write(mark, "1"):
        ctx["log"]("CODEX-ACCOUNT mark not writable - allowed (agent=%s)" % (agent or "main"))
        return None
    ctx["log"]("CODEX-ACCOUNT refused once agent=%s accounts=%d" % (agent or "main", n))
    return _v(DENY, "guard_codex_account", msg, screen)


_RESET_REFUSAL = ("dispatch gate: REFUSED - this would spend one of the Codex account's free reset "
                  "credits. The owner's decision: never use them. When Codex is at its limit, "
                  "carry on without it until the reset time the Codex verdict names.")


def g_reset_credit(payload, ctx, segs):
    """A shell command that names the reset-credit method and is not purely reads (ADR D8)."""
    import codex_usage
    if codex_usage.shell_sends_reset(command_of(payload), _shell(payload)):
        return _v(DENY, "guard_reset_credit", _RESET_REFUSAL)
    return None


def f_reset_credit(payload, ctx, tool, path, tool_input):
    """A file write that sends the reset-credit method as a JSON-RPC method value (ADR D8)."""
    import codex_usage
    texts = [tool_input.get("content"), tool_input.get("new_string"), tool_input.get("new_source")]
    edits = tool_input.get("edits")
    if isinstance(edits, list):
        texts += [e.get("new_string") for e in edits if isinstance(e, dict)]
    if any(codex_usage.sends_reset(t) for t in texts):
        return _v(DENY, "guard_reset_credit", _RESET_REFUSAL)
    return None


# --------------------------------------------------------------------- the file-tool guards
# Same shape as the shell guards, with the tool, the resolved path and the tool_input passed
# in: (payload, ctx, tool, path, tool_input) -> a verdict or None.

def f_append_only(payload, ctx, tool, path, tool_input):
    if not path or not os.path.isfile(path):
        return None                       # creating a file is always an append
    marker = append_only_marker(path)
    if marker == UNREADABLE:
        ctx["log"]("CMD-ALLOW(guard_append_only unreadable) %s" % path[-60:])
        return None
    if not marker:
        return None
    why = file_tool_reason(path, tool, tool_input)
    if why is None:
        return None
    if why == AO_SKIP:
        ctx["log"]("CMD-ALLOW(guard_append_only %s shape not judged) %s" % (tool, path[-60:]))
        return None
    return _ao_verdict(path, marker, tool, why)


def f_cowork_first(payload, ctx, tool, path, tool_input):
    cfg = ctx.get("cfg") or {}
    return cowork_first(payload, ctx,
                        enabled=cfg.get("guard_cowork_first", GUARD_DEFAULTS["guard_cowork_first"]),
                        what="%s to `%s`" % (tool, os.path.basename(path or "?")))


# ------------------------------------------------------------- WindowServer mach ports (0.93.4)
# ⭐ ADR Memory/tasks/20261218-221500-windowserver-port-gate (owner 2026-12-18: 「快到上限時自動擋住瀏覽器
# 測試」, 「如果到了門檻會通知所有代理停的話，就不要禁止 CE-3 他們用的工具」). macOS ends the whole login
# session when WindowServer runs out of mach ports, and the count never falls until a logout. So:
# at `windowserver_ports_warn` every session is told; at `windowserver_ports_stop` every session is
# told to stop (dispatch_gate.ws_ports_note, on EVERY tool). ⭐ 0.93.5 (Amendment 2, owner 2026-12-19:
# 「拿掉擋瀏覽器指令」): nothing is refused any more - browser work was a minority of the growth. The
# switch `guard_windowserver_ports` keeps its name and now switches the notice only.
# ⛔ FAILS OPEN: not macOS, no WindowServer, `top` failing or printing something unparsable - allow,
# and log `CMD-ADVISORY(windowserver: …)`. A broken measurement never stops work.
GUARD_DEFAULTS["guard_windowserver_ports"] = True
GUARD_DEFAULTS["windowserver_ports_warn"] = 150000
GUARD_DEFAULTS["windowserver_ports_stop"] = 200000
WS_CACHE = "windowserver-ports.json"    # machine-wide, in the state folder
WS_TTL = 60                             # seconds a reading (or a failure) is reused
WS_TIMEOUT = 5                          # seconds before `top` is killed
WS_LIMIT = 305834                       # 0x4aaaa, from the exit code users report; no Apple source
# ⭐ INJECTABLE for the checks: the platform, and the runner that executes pgrep and top.
WS_PLATFORM = sys.platform


def _ws_run_default(argv):
    return subprocess.run(argv, capture_output=True, text=True, timeout=WS_TIMEOUT)


WS_RUN = _ws_run_default


def ws_enabled(cfg):
    return _truthy((cfg or {}).get("guard_windowserver_ports"),
                   GUARD_DEFAULTS["guard_windowserver_ports"])


def ws_thresholds(cfg):
    """(warn, stop) as positive integers; a value that is not one falls back to its default."""
    out = []
    for key in ("windowserver_ports_warn", "windowserver_ports_stop"):
        v = (cfg or {}).get(key)
        try:
            n = int(v)
            if isinstance(v, bool) or n <= 0 or n != float(v):
                raise ValueError(v)
        except (TypeError, ValueError):
            n = GUARD_DEFAULTS[key]
        out.append(n)
    return out[0], out[1]


_WS_NUM = re.compile(r"^\s*(\d+)\s*([KkMm])?\s*[+-]?\s*$")


def ws_parse(text):
    """The port count from `top -l 1 -pid N -stats ports`, or None. The value is the line after
    the `#PORTS` header: an integer, optionally with K/M and top's +/- trend mark."""
    lines = [ln for ln in str(text or "").splitlines() if ln.strip()]
    for i, ln in enumerate(lines):
        if ln.strip().lstrip("#").strip().upper() == "PORTS" and i + 1 < len(lines):
            m = _WS_NUM.match(lines[i + 1])
            if not m:
                return None
            mult = {"k": 1000, "m": 1000000}.get((m.group(2) or "").lower(), 1)
            return int(m.group(1)) * mult
    return None


def _pid_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except PermissionError:
        return True                     # it exists; it is another user's (WindowServer is)
    except (OSError, ValueError, TypeError):
        return False


def _ws_measure():
    """(pids, ports, error) - measured now. ⚠ Every failure is an error string, never a raise."""
    try:
        r = WS_RUN(["pgrep", "-x", "WindowServer"])
        pids = sorted(int(x) for x in (r.stdout or "").split() if x.isdigit())
    except Exception as exc:
        return [], None, "pgrep failed: %r" % (exc,)
    if not pids:
        return [], None, "no WindowServer pid"
    best = None
    for pid in pids:
        try:
            r = WS_RUN(["top", "-l", "1", "-pid", str(pid), "-stats", "ports"])
        except subprocess.TimeoutExpired:
            return pids, None, "top timed out"
        except Exception as exc:
            return pids, None, "top failed: %r" % (exc,)
        if r.returncode != 0:
            return pids, None, "top rc=%s" % (r.returncode,)
        n = ws_parse(r.stdout)
        if n is None:
            return pids, None, "unparsable top output"
        best = n if best is None else max(best, n)
    return pids, best, None


def ws_reading(sdir, cfg, now=None):
    """{"pids", "ports", "error"} - the machine's WindowServer port count, cached for WS_TTL
    seconds in the state folder - or None when this guard is off or this is not macOS.

    ⭐ The switch is read FIRST: switched off, nothing is measured at all.
    ⭐ A cached reading is reused only while it is younger than WS_TTL (a timestamp in the future
    counts as stale) and every pid it names is still running - a logout starts a new WindowServer.
    A failure is cached too, so a broken `top` costs one attempt a minute, not one per tool call."""
    if not ws_enabled(cfg) or WS_PLATFORM != "darwin":
        return None
    now = time.time() if now is None else now
    path = os.path.join(sdir, WS_CACHE)
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        age = now - float(c["ts"])
        pids = [int(p) for p in c.get("pids") or []]
        if 0 <= age < WS_TTL and all(_pid_alive(p) for p in pids):
            return {"pids": pids, "ports": c.get("ports"), "error": c.get("error")}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    pids, ports, error = _ws_measure()
    rec = {"ts": now, "pids": pids, "ports": ports, "error": error}
    try:
        os.makedirs(sdir, exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rec, f)
        os.replace(tmp, path)
    except OSError:
        pass
    return {"pids": pids, "ports": ports, "error": error}


def ws_level(sdir, cfg, log=None, now=None):
    """(level, reading): level is None, "warn" or "stop". A failed measurement is None, logged."""
    r = ws_reading(sdir, cfg, now=now)
    if not r:
        return None, r
    if r.get("ports") is None:
        if log:
            log("CMD-ADVISORY(windowserver: %s)" % (r.get("error") or "no reading"))
        return None, r
    warn, stop = ws_thresholds(cfg)
    n = r["ports"]
    return ("stop" if n >= stop else "warn" if n >= warn else None), r


def ws_stop_text(n, sub_agent=False):
    """What every agent is told at the stop threshold - the owner's standing "everyone stop" order."""
    head = ("dispatch-guard: WindowServer is at %d of ~%d mach ports. At the limit macOS ends the "
            "whole login session, killing every app and every Claude session; only a logout and "
            "login give the ports back. This is the owner's standing order to stop: " % (n, WS_LIMIT))
    if sub_agent:
        return head + ("finish the unit you were assigned without starting anything beyond it, "
                       "and report back to your dispatcher.")
    return head + ("stop the \"everyone stop\" way - finish what is already running without "
                   "interrupting it, start nothing new, write the task's HANDOFF.md, tell the owner "
                   "in one line that work waits for a logout, and end the turn.")


def ws_warn_text(n, stop):
    return ("dispatch-guard: WindowServer is at %d of ~%d mach ports, and the count only falls at a "
            "logout. At %d every session is told to stop. Start no new batch you can avoid." %
            (n, WS_LIMIT, stop))


def ws_screen(level, n, stop):
    if level == "stop":
        return ("dispatch-guard: WindowServer at %d ports (limit ~%d) - work stops; log out and "
                "back in to reset it." % (n, WS_LIMIT))
    return ("dispatch-guard: WindowServer at %d ports (limit ~%d) - at %d work stops; log out and "
            "back in to reset it." % (n, WS_LIMIT, stop))


# ------------------------------------------------- one claude-mem restart at a time (0.96.0)
# ADR Memory/tasks/20261222-213623-claude-mem-restart-lock/. The registration itself lives in claude_mem_check.

_CM_RUNNERS = frozenset(("npx", "bunx", "pnpx"))
_CM_EXEC = frozenset(("npm", "pnpm", "yarn"))
_CM_NODES = frozenset(("node", "bun"))
_CM_SCRIPTS = ("worker-service.cjs", "claude-mem-launcher.cjs")


def _cm_words(seg):
    import shlex
    # PowerShell: the call operator (`& npx ...`), and `C:\x\y`, whose backslashes a posix split would eat.
    seg = re.sub(r"\\(?=\w|\.)", "/", re.sub(r"^&\s*", "", seg))
    try:
        return shlex.split(seg, posix=True)
    except ValueError:
        return seg.split()


def _cm_base(word):
    w = word.replace("\\", "/").rsplit("/", 1)[-1].lower()
    for ext in (".exe", ".cmd", ".ps1"):
        if w.endswith(ext):
            return w[:-len(ext)]
    return w


def _cm_pkg(word):
    """`claude-mem`, `claude-mem@latest`, `claude-mem@17.17.0` - and nothing else."""
    return re.match(r"^claude-mem(?:@[\w.^~<>=*-]+)?$", word.lower()) is not None


def claude_mem_lifecycle(command):
    """'restart' or 'stop' when a segment's COMMAND runs claude-mem with that subcommand, else None (ADR D1).

    ⛔ Only the command word counts: `grep "claude-mem restart" log` must neither be refused nor register (review N3)."""
    for seg in segments(command):
        w = _cm_words(bare(seg))
        if not w:
            continue
        head, rest = _cm_base(w[0]), None
        if head == "claude-mem":
            rest = w[1:]
        elif head in _CM_RUNNERS or (head in _CM_EXEC and len(w) > 1 and w[1] in ("exec", "dlx", "x")):
            i = 1 if head in _CM_RUNNERS else 2
            while i < len(w) and w[i].startswith("-"):
                i += 1
            if i < len(w) and _cm_pkg(w[i]):
                rest = w[i + 1:]
        elif head in _CM_NODES:
            i = 1
            while i < len(w) and w[i].startswith("-"):
                i += 1
            if i < len(w) and _cm_base(w[i]) in _CM_SCRIPTS:
                rest = w[i + 1:]
        if rest is None:
            continue
        rest = [a for a in rest if not a.startswith("-")]
        if rest and rest[0] == "worker":
            rest = rest[1:]
        if rest and rest[0] in ("restart", "stop"):
            return rest[0]
    return None


def g_claude_mem_restart(payload, ctx, segs):
    """A second session's claude-mem restart/stop within 5 minutes of the first: refused (ADR D1-D8)."""
    what = claude_mem_lifecycle(command_of(payload))
    if not what:
        return None
    import claude_mem_check as C
    cfg = ctx.get("cfg") or {}
    enabled = _truthy(cfg.get("guard_claude_mem_restart"), GUARD_DEFAULTS["guard_claude_mem_restart"])
    sid = ctx.get("sid") or payload.get("session_id") or ""
    rdir = C.restart_dir()
    word, rec = C.restart_claim(rdir, sid, what, "agent", peek=not enabled)
    if word == "error":
        ctx["log"]("CLAUDE-MEM-RESTART error (registration not usable) - allowed: %s sid=%s" % (what, sid))
        return None
    if word != "held":
        if enabled:
            ctx["log"]("CLAUDE-MEM-RESTART %s: %s sid=%s" % (word, what, sid))
        return None
    at = float(rec.get("at") or 0)
    until = time.strftime("%H:%M:%S", time.localtime(at + C.RESTART_WINDOW))
    msg = ("dispatch gate: REFUSED - claude-mem is already being restarted: session %s registered `claude-mem %s` at "
           "%s (%d s ago) in %s. Only one session restarts claude-mem at a time (several restarts at once crashed the "
           "VS Code extension host on 2026-12-22). Do NOT restart or stop it yourself. Wait about a minute, then run "
           "`npx claude-mem status`. `claude-mem start` is allowed: it starts a stopped worker and never restarts a "
           "live one. If the worker is still down after %s, you may restart it then. If claude-mem's log says the "
           "login \"reached its time limit\", no restart can help: tell the owner to /login."
           % (rec.get("session") or "?", rec.get("what") or "restart",
              time.strftime("%H:%M:%S", time.localtime(at)), max(0, int(time.time() - at)),
              os.path.join(rdir, C.RESTART_FILE), until))
    screen = ("dispatch-guard: another session is already restarting claude-mem; this session's restart was refused "
              "(allowed again after %s)." % until)
    return _v(DENY, "guard_claude_mem_restart", msg, screen)


# ------------------------------------------------- a pkill/killall that would hit VS Code (0.98.0)

def g_process_kill(payload, ctx, segs):
    """`pkill`/`killall` with an option after the pattern, or one that would hit VS Code. The work is in process_kill."""
    cmd = command_of(payload)
    if "pkill" not in cmd and "killall" not in cmd:
        return None
    import process_kill
    if payload.get("tool_name") == "PowerShell":
        cmd = process_kill.from_powershell(cmd)
    msg = process_kill.judge(cmd, _heredoc_runs_shell(cmd), payload.get("cwd"), lambda s: ctx["log"](redact(s)))
    return _v(DENY, "guard_process_kill", msg) if msg else None


# ⭐ THE TABLE IS THE GUARD LIST. Ordered most-damaging first, and the first verdict wins:
# one refusal an agent can act on beats four it has to unpick. Deleting an entry disables
# that guard completely, which is how the checks in Tools/Debug/test_guards.py mutation-test
# each one - remove the row, drive the same payload through main(), watch the check fail.
# ⚠ The cowork nag sits BEFORE the relative-cd WARNING: a warning is also a verdict, and the
# first verdict wins, so a `cd x && git commit` would otherwise never reach the nag.
GUARDS = (
    # ⭐ FIRST: spending a reset credit is the one action here nothing can undo.
    ("guard_reset_credit", g_reset_credit),
    ("guard_commit_branch", g_commit_branch),
    ("guard_add_all", g_add_all),
    ("guard_commit_message_file", g_commit_message_file),
    ("guard_append_only", g_append_only),
    ("guard_silenced_search", g_silenced_search),
    ("guard_cowork_first", g_cowork_first_commit),
    # 0.78.0: after cowork_first (load the skill first), before relative_cd (whose warning would win).
    ("guard_wake_checkin", g_wake_checkin),
    # ⚠ BEFORE the relative-cd WARNING, like the cowork nag: `cd x && rm -f out/*` is its main
    # shape and would otherwise stop at the warning (review N4).
    ("guard_held_delete", g_held_delete),
    # Before the relative-cd WARNING, for the same reason: `cd x && codex exec …` (ADR D7).
    # 0.91.0: the account question first - a refused call needs no usage verdict.
    ("guard_codex_account", g_codex_account),
    ("codex_gate", g_codex_gate),
    # 0.98.0: before the claude-mem row (a refused command must not register there) and the relative-cd WARNING.
    ("guard_process_kill", g_process_kill),
    # 0.96.0 ADR 20261222-213623 D8: after EVERY refusing guard (a refused command must not register and hold the
    # other sessions off with nothing restarted), before the relative-cd WARNING (which would win first).
    ("guard_claude_mem_restart", g_claude_mem_restart),
    ("guard_relative_cd", g_relative_cd),
)

# The file-tool table. `Write`, `Edit`, `MultiEdit`, `NotebookEdit` reach these from main().
FILE_GUARDS = (
    ("guard_reset_credit", f_reset_credit),
    ("guard_append_only", f_append_only),
    ("guard_cowork_first", f_cowork_first),
    ("guard_wake_checkin", f_wake_checkin),
)


# ---------------------------------------------------------------------------- entry points

def _run(guards, ctx, label, call):
    """Drive one guard table. Returns the first verdict, or None after logging the allow.

    ⛔ LOGS EVERY DECISION - allow, deny, disabled and error alike. "No denial appeared" and
    "no guard ever ran" must not look the same in the log, because that is precisely how this
    plugin was silently advisory for five releases.
    """
    cfg = ctx.get("cfg") or {}
    off = []
    for key, fn in guards:
        enabled = cfg.get(key, GUARD_DEFAULTS.get(key, True))
        if not enabled:
            off.append(key)
        try:
            v = call(fn)
        except Exception as exc:
            # ⛔ FAIL OPEN, LOUDLY IN THE LOG AND SILENTLY ON SCREEN. A guard that breaks
            # must not block work; a guard that breaks unnoticed must not happen either.
            ctx["log"]("CMD-GUARD-ERROR(%s) %r" % (key, exc))
            continue
        if not v:
            continue
        if not enabled:
            # ⭐ RUN EVEN WHEN OFF, so the log says what the off switch actually cost. A
            # disabled guard that stays quiet is invisible; this one at least leaves a trace.
            ctx["log"]("CMD-DISABLED(%s) would have refused: %s" % (key, label))
            continue
        ctx["log"]("CMD-%s(%s) %s" % (v["kind"].upper(), key, label))
        return v
    ctx["log"]("CMD-ALLOW(checked=%d off=%s) %s"
               % (len(guards), ",".join(off) or "-", label))
    return None


def redact(cmd):
    """The command as logged: a CODEX_HOME value is a user's path, so it never reaches a log (0.85.0, ADR D9)."""
    return re.sub(r"(CODEX_HOME\s*=\s*)(\"[^\"]*\"|'[^']*'|\S+)", r"\1<path>", cmd, flags=re.I)


def check(payload, ctx):
    """Run the command guards over a PreToolUse payload. Returns a verdict or None."""
    cmd = command_of(payload)
    if not cmd:
        return None
    if not ctx.get("stamped"):
        # See point 2 in the module docstring: never mid-flight in a session already running.
        ctx["log"]("CMD-ADVISORY(no-session-stamp) %s" % redact(cmd)[:60])
        return None
    segs = [bare(s) for s in segments(cmd)]
    return _run(GUARDS, ctx, redact(cmd)[:60], lambda fn: fn(payload, ctx, segs))


def check_file_tool(payload, ctx):
    """Run the file-tool guards over a PreToolUse payload for Write/Edit/MultiEdit/NotebookEdit.

    ⭐ THE SAME CONTRACT AS check(): every decision logged, advisory when the session is
    unstamped, and a guard that raises is logged and skipped. A relative `file_path` resolves
    against the payload's cwd - the only cwd the gate has.
    """
    tool = payload.get("tool_name")
    if tool not in FILE_TOOLS:
        return None
    tool_input = payload.get("tool_input") or {}
    path = tool_input.get("file_path")
    path = str(path) if path else ""
    if path and not os.path.isabs(path):
        path = os.path.join(payload.get("cwd") or ctx.get("root") or ".", path)
    label = "%s %s" % (tool, path[-60:] if path else "(no path)")
    if not ctx.get("stamped"):
        ctx["log"]("CMD-ADVISORY(no-session-stamp) %s" % label)
        return None
    return _run(FILE_GUARDS, ctx, label, lambda fn: fn(payload, ctx, tool, path, tool_input))


def skill_slug(name):
    """The bare skill name, lowercased and safe to use in a filename.

    ⚠ THE SAME SKILL ARRIVES UNDER SEVERAL NAMES. A plugin skill is invoked as
    `dispatch-guard:unattended-work`, a directory-scoped one as `apps/web:deploy`, and a plain
    one as `unattended-work`. Stripping the plugin and directory prefixes makes all three the
    same mark - otherwise "the skill is loaded" depends on how it was spelled.
    """
    bare = str(name or "").strip().lower().replace("\\", "/")
    bare = bare.rsplit("/", 1)[-1].rsplit(":", 1)[-1]
    return "".join(c if (c.isalnum() or c in "-_") else "-" for c in bare)[:48].strip("-")


def skill_seen(ctx, name):
    """Did this session invoke that skill?"""
    slug = skill_slug(name)
    return bool(slug) and os.path.exists(ctx["state"]("skill-seen-%s" % slug))


def note_skill(payload, ctx):
    """Record that this session invoked a skill. PostToolUse only.

    ⚠ POST, NOT PRE: a Skill call the user denied is not an invocation, and PreToolUse fires
    before anyone has agreed to anything.

    ⭐ EVERY skill, not only `unattended-work`. One mark per skill costs nothing, prune_state
    clears them with the rest of the session's state, and it means `require_skills` can name
    anything without a second recording path.
    """
    if payload.get("tool_name") != "Skill":
        return False
    name = str((payload.get("tool_input") or {}).get("skill") or "")
    slug = skill_slug(name)
    if not slug:
        return False
    _write(ctx["state"]("skill-seen-%s" % slug), name)
    # ⭐ THE SESSION ID RIDES ON THE LINE (0.63.2). The state log is one file for every session
    # on the machine, and Tools/Debug/cowork_nag_report.py pairs a refusal with the skill load
    # that answered it - by time alone, review 01 measured two refusals a second apart and one
    # load reported as 2/2 loaded. No code parses this line; test_guards tests the word in a
    # systemMessage, not here.
    ctx["log"]("SKILL-SEEN %s sid=%s" % (name, str(ctx.get("sid") or "?")[:8]))
    return True


def _truthy(value, default):
    """A config boolean that survives being written as a string. `"false"` means false."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("false", "0", "no", "off", ""):
        return False
    if text in ("true", "1", "yes", "on"):
        return True
    return default


def required_skills(cfg):
    """The skills this session must have invoked before dispatching. [] = the check is off.

    ⭐ INDEPENDENT OF `announce_unattended_work` since 0.70.1. Until then that switch also
    removed `unattended-work` from this list, on the reading that "no reminder" meant "I do
    not want this skill". With 0.70 the owner's own words (unattended_words) say when the
    skill is wanted, so the reminder switch means only what it says: no SessionStart
    reminder. One meaning per switch, the other way round. `dispatch-protocol` has no such
    switch; it is the one this plugin cannot sensibly work without.
    """
    names = []
    if _truthy(cfg.get("require_dispatch_protocol"), True):
        names.append("dispatch-protocol")
    if _truthy(cfg.get("require_unattended_work"), False):
        names.append("unattended-work")
    return names


def skills_refusal(payload, ctx, cfg):
    """Refuse this dispatch while any required skill has not been invoked. Returns a verdict.

    ⚠ Repeats for as long as one is missing - see GUARD_DEFAULTS' comment on
    `require_dispatch_protocol` for why that is the point rather than an oversight, and where
    the escape hatch lives.
    """
    need = required_skills(cfg)
    if not need:
        ctx["log"]("REQUIRE-SKILLS-OFF")
        return None
    missing = [n for n in need if not skill_seen(ctx, n)]
    if not missing:
        return None
    calls = ", ".join("`dispatch-guard:%s`" % skill_slug(n) for n in missing)
    ctx["log"]("REQUIRE-SKILLS missing=%s" % ",".join(skill_slug(n) for n in missing))

    # ⛔ THE ONE ASSUMPTION UNDER THIS RULE THAT CANNOT BE MEASURED FROM OUTSIDE: that the
    # harness fires PreToolUse/PostToolUse for the `Skill` tool at all. The shipped binary has
    # no exemption list, no special case for Skill, and a dispatch generic over the tool name -
    # but "no evidence against" is not proof, and if it were wrong this rule would refuse every
    # dispatch in every session for ever. ⇒ So the failure is made to REPORT ITSELF rather than
    # look like the rule working: after a few refusals in one session the message stops
    # assuming the agent is at fault and names the other possibility. An absent signal must
    # never be indistinguishable from a working one - that is this whole plugin's thesis.
    tries_path = ctx["state"]("require-skills-tries")
    prior = _read(tries_path) or "0"
    tries = (int(prior) if prior.isdigit() else 0) + 1
    _write(tries_path, str(tries))
    stuck = ("" if tries < 3 else
             " ⛔ THIS IS REFUSAL %d IN THIS SESSION. If you HAVE invoked those skills and this "
             "keeps repeating, then this harness is not reporting `Skill` calls to the hook, and "
             "no amount of retrying will clear it. STOP and tell the user exactly that, in plain "
             "words, so they can release it." % tries)
    stuck_screen = ("" if tries < 3 else
                    " ⛔ %d refusals in this session. If the agent says it DID load them, the "
                    "harness is not reporting `Skill` calls to the hook - look for a "
                    "`SKILL-SEEN` line in .claude/dispatch_gate.log, and if there is none, set "
                    "`require_dispatch_protocol: false`." % tries)
    # ⚠ WHY EACH SKILL IS NEEDED, but only for the ones actually missing. Naming a skill the
    # session already loaded reads as the gate not knowing what it has, and an agent that
    # believes the gate is confused works around it instead of complying.
    WHY = {
        "dispatch-protocol": "`dispatch-protocol` is how a wave is planned, laid out on disk "
                             "and paced - and every mechanical part of it is what this gate "
                             "enforces, so without it you are being refused by rules you "
                             "never read",
        "unattended-work": "`unattended-work` is how the work is reviewed, when you may "
                           "proceed without the owner, and the exit bar before handing back",
    }
    why = ". ".join(WHY[s] for s in (skill_slug(n) for n in missing) if s in WHY)
    return _v(DENY, "require_skills",
              "dispatch gate: dispatch REFUSED - this session has not invoked %s. Invoke %s "
              "now, then dispatch again. ⚠ This refusal REPEATS until it is loaded; it is not "
              "a one-off, so do not retry the dispatch unchanged. %s. ⛔ If it will not load, "
              "STOP and tell the user in plain words - only they can change what this gate "
              "requires, and you must not work around it.%s"
              % (calls.replace(", ", " and "), calls, why or "They are not optional extras",
                 stuck),
              "dispatch-guard: dispatch REFUSED - %s not loaded in this session. Nothing was "
              "dispatched. The agent is being asked to invoke %s. ⚠ Every dispatch is refused "
              "until it does; if the skill cannot load, set `require_dispatch_protocol: false` "
              "in config.json to release it.%s"
              % (", ".join(skill_slug(s) for s in missing), calls, stuck_screen))


def unattended_first(payload, ctx, enabled=True):
    """Refuse ONE dispatch when this session never invoked `unattended-work`.

    ⭐ RUNS EVEN WHEN `enabled` IS FALSE, and logs instead of refusing - the same rule the
    five command guards follow. A guard that switches off silently is indistinguishable in the
    log from a guard that ran and found nothing, which defeats the reason every decision here
    is written down. ⚠ And when it is off the nag mark is NOT written: leaving the mark would
    spend the one refusal while nobody was listening, so switching the guard back on later
    would find it already used.

    ⭐ WHY IT EXISTS. The plugin already prints a SessionStart reminder naming the skill and
    asking for its ACTIVE line. Measured 2026-08-27: the reminder was ignored for an entire
    session and nothing noticed. The dispatch is where it starts to matter, and PreToolUse is
    the only place a call can be refused.

    ⚠ ONCE, then allow for the rest of the session. A skill that fails to load - a renamed
    plugin, a broken registry - would otherwise deadlock the session at its first dispatch,
    and a guard that can brick a session is a guard people remove.

    ⭐ INDEPENDENT OF `announce_unattended_work` since 0.70.1 (owner, 2026-10-06: the
    SessionStart reminder goes off, the trigger words stay). Until then the reminder switch
    also silenced this nag, on the reading that "no reminder" meant "I do not want this
    skill"; now the owner's declaration is what says the skill is wanted, and the reminder
    switch means only what it says.
    """
    if skill_seen(ctx, "unattended-work"):
        return None
    # ⭐ 0.70 (owner, 2026-10-06): only a run the OWNER declared unattended - in their own words,
    # recorded by the gate on the prompt that said so - asks for the skill before its first
    # dispatch. Every other session is neither refused nor nagged. The per-session nag had
    # loaded the skill in 25 of the 26 sessions that dispatched here in 14 days, which made
    # "the skill is loaded" worthless as a sign that nobody is watching (ADR 20261006-105702 D7).
    declared = ctx["state"]("unattended-declared")
    if not os.path.exists(declared):
        ctx["log"]("CMD-ALLOW(guard_unattended_first no declaration)")
        return None
    try:
        with open(declared, encoding="utf-8") as f:
            word = f.read().strip()[:40] or "?"
    except OSError:
        word = "?"
    mark = ctx["state"]("unattended-nagged")
    if os.path.exists(mark):
        return None
    if not enabled:
        ctx["log"]("CMD-DISABLED(guard_unattended_first) would have refused this dispatch")
        return None
    _write(mark, "1")
    return _v(DENY, "guard_unattended_first",
              "dispatch gate: dispatch refused ONCE - the owner declared this run unattended "
              "(%r) and this session never invoked the `unattended-work` skill. Invoke "
              "`dispatch-guard:unattended-work` now, then dispatch again; "
              "the next dispatch is allowed either way. It governs review rounds, the stall "
              "test, when you may proceed without the owner, and the exit bar - all of which "
              "apply to what you are about to dispatch." % (word,),
              "dispatch-guard: first dispatch refused - the owner declared this run unattended "
              "and the agent had not loaded the unattended-work skill. It is being asked to "
              "load it now. This happens at most once per session.")


def after_command(payload, ctx):
    """PostToolUse for a shell command: keep the branch record honest, and flag unpushed work.

    Returns advisory text for the model, or None. Never refuses - PostToolUse cannot.
    """
    cmd = command_of(payload)
    if not cmd:
        return None
    segs = [bare(s) for s in segments(cmd)]
    cfg = ctx.get("cfg") or {}
    out = []

    # ⭐ A BRANCH THIS SESSION CHOSE ITSELF IS LEGITIMATE, so the record follows it. The
    # command string only decides whether to ASK; the recorded value comes from git.
    if any(_MOVED.match(s) for s in segs):
        b = record_branch(ctx)
        ctx["log"]("BRANCH-RECORDED %s" % b if b else "BRANCH-RECORD-FAILED")

    if any(_COMMIT.match(s) for s in segs):
        enabled = cfg.get("guard_unpushed", GUARD_DEFAULTS["guard_unpushed"])
        rc, txt = _git(ctx["root"], ["rev-list", "--count", "@{u}..HEAD"])
        if rc != 0:
            # ⚠ NO UPSTREAM IS A NORMAL STATE - a new branch before its first push. Saying
            # nothing is right; letting it reach the generic error handler would spam
            # CMD-GUARD-ERROR on every commit and poison the log the guards exist to protect.
            ctx["log"]("CMD-ADVISORY(unpushed: no upstream for HEAD)")
        else:
            try:
                n = int(txt.strip() or "0")
            except ValueError:
                n = 0
            if n >= 2:
                msg = ("dispatch gate: %d commits on this branch are NOT pushed, including "
                       "ones older than the one you just made. Push now - a fix that is not "
                       "pushed never reaches anybody." % n)
                if enabled:
                    ctx["log"]("CMD-NOTE(guard_unpushed n=%d)" % n)
                    out.append(msg)
                else:
                    ctx["log"]("CMD-DISABLED(guard_unpushed) would have noted n=%d" % n)
            else:
                ctx["log"]("CMD-ALLOW(guard_unpushed n=%d)" % n)
    return " ".join(out) or None
