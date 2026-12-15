#!/usr/bin/env python3
"""claude-mem's plan-usage pause thresholds: check, tell the owner once with the reason, apply on their yes (0.93.0).

ADR Memory/tasks/20261216-020000-claude-mem-threshold-notice/ (ACCEPTED). Owner 2026-12-16: check claude-mem's
thresholds, remind the owner with the reason, teach the change AND offer to make it, remember the answer, never ask
again. Run through the launcher: `bash ~/.claude/dispatch-guard/run.sh claude_mem_check.py --status|--apply|--decline|--undo`.

⛔ THE ONE WRITE INTO ANOTHER PLUGIN'S DATA (owner 「外掛自己改」, an exception to the 0.72.0 read-only rule): `--apply`
changes exactly the four plan thresholds in claude-mem's settings.json, only after the owner's yes. Nothing else of that
file is read into output or changed - it holds claude-mem's credentials. No copy of the file is made: only the four
previous values are kept, for `--undo`. The overage threshold (paid extra usage) is never touched.
"""

import json
import os
import sys
import time

KEYS = {   # key -> claude-mem's own default (17.10.0 worker-service.cjs)
    "CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR": 0.95,
    "CLAUDE_MEM_QUOTA_THRESHOLD_SEVEN_DAY": 0.93,
    "CLAUDE_MEM_QUOTA_THRESHOLD_SEVEN_DAY_OPUS": 0.93,
    "CLAUDE_MEM_QUOTA_THRESHOLD_SEVEN_DAY_SONNET": 0.92,
}
CHOICE = "claude-mem-threshold.json"
ASKED = "claude-mem-threshold.asked"
ASK_LOCK = "claude-mem-threshold.lock"
ASK_EVERY = 24 * 3600
LOCK_STALE = 60


def _here():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def installed(env=None):
    """A `claude-mem@*` key in Claude Code's installed_plugins.json (any scope). A leftover settings file is not enough."""
    env = os.environ if env is None else env
    base = env.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    try:
        with open(os.path.join(base, "plugins", "installed_plugins.json"), encoding="utf-8") as f:
            plugins = (json.load(f) or {}).get("plugins") or {}
        return any(str(k).startswith("claude-mem@") and v for k, v in plugins.items())
    except (OSError, ValueError, AttributeError):
        return False


def settings_path():
    """claude-mem's settings.json by claude-mem's own data-dir rule (dispatch_gate.claude_mem_db)."""
    _here()
    import dispatch_gate as dg
    return os.path.join(os.path.dirname(dg.claude_mem_db()), "settings.json")


def _load(path):
    with open(path, encoding="utf-8-sig") as f:
        d = json.load(f)
    return d if isinstance(d, dict) else {}


def _table(d):
    """Where claude-mem reads the keys: the `env` object when it holds any CLAUDE_MEM_* key, else the top level."""
    env = d.get("env")
    if isinstance(env, dict) and any(str(k).startswith("CLAUDE_MEM_") for k in env):
        return env
    return d


def _effective(raw, default):
    """claude-mem's rule (R_t): missing, empty, non-numeric or outside 0-1 -> the default (P4)."""
    s = "" if raw is None else str(raw).strip()
    if s == "":
        return default
    try:
        v = float(s)
    except ValueError:
        return default
    return v if 0 <= v <= 1 else default


def thresholds(path=None, env=None):
    """{key: (effective value, source)}; source is 'environment', 'file' or 'default'."""
    env = os.environ if env is None else env
    path = path or settings_path()
    try:
        table = _table(_load(path))
    except (OSError, ValueError):
        table = {}
    out = {}
    for k, dflt in KEYS.items():
        if env.get(k) not in (None, ""):
            out[k] = (_effective(env.get(k), dflt), "environment")        # P3: the environment wins
        elif k in table:
            out[k] = (_effective(table.get(k), dflt), "file")
        else:
            out[k] = (dflt, "default")
    return out


def choice(sdir):
    try:
        with open(os.path.join(sdir, CHOICE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("choice") else None
    except (OSError, ValueError):
        return None


def _save_choice(sdir, rec):
    os.makedirs(sdir, exist_ok=True)
    tmp = os.path.join(sdir, CHOICE + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f)
    os.replace(tmp, os.path.join(sdir, CHOICE))


def status(sdir, path=None, env=None):
    if not installed(env):
        return "not-installed", {}
    c = choice(sdir)
    t = thresholds(path, env)
    if all(v == 1 for v, _s in t.values()):
        return "ok", t
    if c:
        return "answered", t
    return "pauses-early", t


def _write_atomic(path, d):
    """Temp file in the same directory, fsync, replace; the original mode kept; a symlink resolved first."""
    real = os.path.realpath(path)
    mode = os.stat(real).st_mode & 0o777
    tmp = real + ".dg-tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def apply(sdir, path=None, env=None):
    env = os.environ if env is None else env
    c = choice(sdir)
    if c and c.get("choice") == "applied":
        return 0, "already answered: applied on %s. Undo: run.sh claude_mem_check.py --undo" % c.get("at")
    if not installed(env):
        return 1, "claude-mem is not installed; nothing to change."
    path = path or settings_path()
    overridden = [k for k in KEYS if env.get(k) not in (None, "")]
    if overridden:
        return 1, ("not changed: the environment sets %s, which overrides claude-mem's settings file - a change to the "
                   "file would not take effect. Change or remove that variable instead." % ", ".join(overridden))
    d = _load(path)
    table = _table(d)
    before = {k: table.get(k) for k in KEYS}                 # None = absent (claude-mem's default)
    for k in KEYS:
        table[k] = "1"
    _write_atomic(path, d)
    check = _table(_load(path))
    if any(str(check.get(k)) != "1" for k in KEYS):
        return 1, ("the file changed under us (claude-mem may have written it at the same moment); nothing recorded - "
                   "run --apply again.")
    _save_choice(sdir, {"choice": "applied", "at": time.strftime("%Y-%m-%d %H:%M"), "before": before})
    return 0, ("set the four claude-mem pause thresholds to 1 in %s (other settings untouched). Now restart claude-mem: "
               "npx claude-mem restart. Undo any time: run.sh claude_mem_check.py --undo" % path)


def decline(sdir):
    c = choice(sdir)
    if c:
        return 0, "already answered: %s on %s." % (c.get("choice"), c.get("at"))
    _save_choice(sdir, {"choice": "declined", "at": time.strftime("%Y-%m-%d %H:%M")})
    return 0, "recorded: no. This machine will not be asked again."


def undo(sdir, path=None):
    c = choice(sdir)
    if not c or c.get("choice") != "applied" or not isinstance(c.get("before"), dict):
        return 1, "nothing to undo: dispatch-guard did not change claude-mem's thresholds on this machine."
    path = path or settings_path()
    d = _load(path)
    table = _table(d)
    for k, v in c["before"].items():
        if k not in KEYS:
            continue
        if v is None:
            table.pop(k, None)
        else:
            table[k] = v
    _write_atomic(path, d)
    _save_choice(sdir, {"choice": "declined", "at": time.strftime("%Y-%m-%d %H:%M"), "undone": True})
    return 0, "restored claude-mem's previous thresholds. Restart claude-mem: npx claude-mem restart"


# ------------------------------------------------------------------------------- the reminder (D2, D3, owner amendment)

def _claim(sdir, now):
    """True for exactly one of many simultaneous starts, at most once per ASK_EVERY (R2-5)."""
    os.makedirs(sdir, exist_ok=True)
    lock = os.path.join(sdir, ASK_LOCK)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.close(fd)
    except (FileExistsError, PermissionError):
        # Windows: creating a file another start is deleting at that moment fails as PermissionError
        # (delete pending), not FileExistsError - measured, 1 run in 5 with 12 threads (0.93.0 WIN review).
        try:
            if now - os.path.getmtime(lock) < LOCK_STALE:
                return False
            os.remove(lock)
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
        except OSError:
            return False
    try:
        asked = os.path.join(sdir, ASKED)
        try:
            if now - os.path.getmtime(asked) < ASK_EVERY:
                return False
        except OSError:
            pass
        with open(asked, "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
        return True
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def notice(sdir, enabled=True, now=None, path=None, env=None):
    """(context for the agent, screen line) or ("", "") - for an attended SessionStart without agent_id."""
    now = now or time.time()
    if not enabled:
        return "", ""
    st, t = status(sdir, path, env)
    if st != "pauses-early" or not _claim(sdir, now):
        return "", ""
    path = path or settings_path()
    vals = ", ".join("%s = %s%s" % (k.replace("CLAUDE_MEM_QUOTA_THRESHOLD_", ""), ("%g" % v),
                                    " (environment)" if s == "environment" else "") for k, (v, s) in t.items())
    ctx = (
        " dispatch-guard: ASK THE OWNER ONCE (in the owner's language, plain words; skip it if the owner has declared "
        "this run unattended) about claude-mem's pause thresholds. Say why: claude-mem pauses its memory capture before "
        "the plan is used up - at about 92-95%% of a usage window (now: %s), and at 85%% or more in the last 15 minutes "
        "before a 5-hour reset. Each pause lasts about 30 minutes and does not end when the window resets or the sign-in "
        "changes; what happens meanwhile is never summarised, and claude-mem's own docs say those gaps are not filled in "
        "later. dispatch-guard already slows agents as usage rises, so setting the thresholds to 1 (pause only when a "
        "window is used up) loses less memory. Trade-off: claude-mem may then use the last of the allowance the owner's "
        "own work needs, and the 15-minute rule cannot be switched off. "
        "TEACH the change: in %s set CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR, _SEVEN_DAY, _SEVEN_DAY_OPUS and "
        "_SEVEN_DAY_SONNET to \"1\" (leave _OVERAGE alone - it is paid extra usage), then run `npx claude-mem restart`. "
        "AND ASK whether dispatch-guard should make the change. Yes -> `bash ~/.claude/dispatch-guard/run.sh "
        "claude_mem_check.py --apply`, then `npx claude-mem restart`. No -> `... claude_mem_check.py --decline`. Either "
        "answer, or the owner editing the file themselves, ends the question on this machine for good; undo: "
        "`--undo`." % (vals, path))
    screen = ("claude-mem pauses its memory capture before your plan is used up; the agent will explain and ask once "
              "whether to change its thresholds.")
    return ctx, screen


def main(av):
    _here()
    import usage
    sdir = usage.state_dir([])
    if "--apply" in av:
        rc, msg = apply(sdir)
    elif "--decline" in av:
        rc, msg = decline(sdir)
    elif "--undo" in av:
        rc, msg = undo(sdir)
    else:
        st, t = status(sdir)
        c = choice(sdir)
        print(st + ("" if not c else "  (answered %s on %s)" % (c.get("choice"), c.get("at"))))
        for k, (v, s) in t.items():
            print("  %s = %g  (%s)" % (k, v, s))
        return 0
    print(msg)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
