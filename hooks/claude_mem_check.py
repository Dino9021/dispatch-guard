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


# ------------------------------------------------------------------------------- the question (ADR Amendment 1)
# 0.93.2: asked at the OWNER'S FIRST PROMPT of a session, on the screen and to the agent - no longer at SessionStart.
# Apo-A1 2026-12-16: the 0.93.0 SessionStart notice was marked "asked" the moment it reached the one session that
# started first, and that agent skipped it under the notice's own "skip if unattended" clause while the owner was typing.
# Now the GATE decides whose prompt counts (dispatch_gate.claude_mem_prompt); this module decides whether THIS session
# asks: never twice in one session (SEEN mark), one of several sessions started together (the record names the session
# asked and when), and again in a session started after that until the owner answers.

SEEN = "claude-mem-asked"          # state/<sid>.claude-mem-asked: this session has decided (asked or skipped), for good


def _record(sdir):
    """The machine's last ask: {"sid", "at"} (epoch seconds), or None. A 0.93.0 record (plain text) is read by its
    mtime, with no sid (N3)."""
    p = os.path.join(sdir, ASKED)
    try:
        with open(p, encoding="utf-8") as f:
            raw = f.read().strip()
    except OSError:
        return None
    try:
        d = json.loads(raw)
        if isinstance(d, dict) and isinstance(d.get("at"), (int, float)):
            return {"sid": str(d.get("sid") or ""), "at": float(d["at"])}
    except ValueError:
        pass
    try:
        return {"sid": "", "at": os.path.getmtime(p)}
    except OSError:
        return None


def _lock(sdir, now):
    """True when this caller holds the lock (O_EXCL). A held lock - or, on Windows, one being deleted at that moment,
    which fails as PermissionError (delete pending) - is someone else's."""
    os.makedirs(sdir, exist_ok=True)
    lock = os.path.join(sdir, ASK_LOCK)
    for _ in range(2):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except (FileExistsError, PermissionError):
            try:
                if now - os.path.getmtime(lock) < LOCK_STALE:
                    return False
                os.remove(lock)            # a stale lock left by a crash
            except OSError:
                return False
    return False


def _mark(seen_path, why):
    try:
        os.makedirs(os.path.dirname(seen_path), exist_ok=True)
        with open(seen_path, "w", encoding="utf-8") as f:
            f.write(why)
    except OSError:
        pass


def _texts(t, path):
    vals = ", ".join("%s = %s%s" % (k.replace("CLAUDE_MEM_QUOTA_THRESHOLD_", ""), ("%g" % v),
                                    " (environment)" if s == "environment" else "") for k, (v, s) in t.items())
    ctx = (
        " dispatch-guard: ASK THE OWNER NOW, BEFORE doing their request - with AskUserQuestion, in the owner's "
        "language, plain words - about claude-mem's pause thresholds; then do the request. The question is also on the "
        "owner's screen. Say why: claude-mem pauses its memory capture before the plan is used up - at about 92-95%% of "
        "a usage window (now: %s), and at 85%% or more in the last 15 minutes before a 5-hour reset. Each pause lasts "
        "about 30 minutes and does not end when the window resets or the sign-in changes; what happens meanwhile is "
        "never summarised, and claude-mem's own docs say those gaps are not filled in later. dispatch-guard already "
        "slows agents as usage rises, so setting the thresholds to 1 (pause only when a window is used up) loses less "
        "memory. Trade-off: claude-mem may then use the last of the allowance the owner's own work needs, and the "
        "15-minute rule cannot be switched off. "
        "TEACH the change: in %s set CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR, _SEVEN_DAY, _SEVEN_DAY_OPUS and "
        "_SEVEN_DAY_SONNET to \"1\" (leave _OVERAGE alone - it is paid extra usage), then run `npx claude-mem restart`. "
        "AND ASK whether dispatch-guard should make the change. Yes -> `bash ~/.claude/dispatch-guard/run.sh "
        "claude_mem_check.py --apply`, then `npx claude-mem restart`. No -> `... claude_mem_check.py --decline`. Either "
        "answer, or the owner editing the file themselves, ends the question on this machine for good; undo: "
        "`--undo`. Unanswered, it comes back in the next new session." % (vals, path))
    screen = ("dispatch-guard: claude-mem 在方案用量約 92-95% 時就暫停記憶（還沒用完）。要改成用完才暫停嗎？助理現在會問你；"
              "回答後這台不再問。\n"
              "dispatch-guard: claude-mem pauses its memory capture at about 92-95% of your plan, before it is used "
              "up. Change it to pause only when used up? The agent asks you now; once answered, this machine never "
              "asks again.")
    return ctx, screen


def prompt_notice(sdir, sid, started, seen_path, enabled=True, now=None, path=None, env=None):
    """(context for the agent, screen text, log line) for the owner's prompt the gate has already judged countable
    (dispatch_gate.claude_mem_prompt). `started` = this session's last start (epoch seconds) or None."""
    now = now or time.time()
    if not enabled or not sid or os.path.exists(seen_path):
        return "", "", ""
    st, t = status(sdir, path, env)
    if st != "pauses-early":
        _mark(seen_path, st)
        return "", "", ""
    if not _lock(sdir, now):
        _mark(seen_path, "skipped: another session was asking")
        return "", "", "CLAUDE-MEM-SKIPPED sid=%s why=locked" % sid[:8]
    try:
        rec = _record(sdir)
        new = started is not None and rec is not None and started > rec["at"]
        ask = rec is None or new or now - rec["at"] >= ASK_EVERY
        if not ask:
            _mark(seen_path, "skipped: asked in %s" % (rec["sid"][:8] or "an earlier session"))
            return "", "", ("CLAUDE-MEM-SKIPPED sid=%s why=%s" % (
                sid[:8], ("asked-by:" + rec["sid"][:8]) if rec["sid"] else "not-new"))
        tmp = os.path.join(sdir, ASKED + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"sid": sid, "at": now}, f)
        os.replace(tmp, os.path.join(sdir, ASKED))
        _mark(seen_path, "asked")
    finally:
        try:
            os.remove(os.path.join(sdir, ASK_LOCK))
        except OSError:
            pass
    ctx, screen = _texts(t, path or settings_path())
    line = "CLAUDE-MEM-ASKED sid=%s started=%s prev=%s" % (
        sid[:8], time.strftime("%H:%M:%S", time.localtime(started)) if started else "?",
        "none" if rec is None else (rec["sid"][:8] or "legacy"))
    return ctx, screen, line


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
