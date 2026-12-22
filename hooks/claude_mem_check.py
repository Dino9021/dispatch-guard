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

import datetime
import json
import os
import re
import shutil
import subprocess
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


# ------------------------------------------------------------------------------- the keychain repair (0.95.0)
# ADR Memory/tasks/20261219-083712-claude-mem-keychain-heal/ (owner 2026-12-19: 「只要遇到發生這種情況就要立即修復」).
# claude-mem's worker can lose Claude Code's sign-in while the keychain item EXISTS: its own lookup fails with exit 44
# and its observer stops ("reason=auth"). `claude-mem restart` does not cure it (the old worker spawns the new one);
# stop + start from a normal session does (measured 2026-12-19). ⛔ The SECOND exception to dispatch-guard's read-only
# rule for claude-mem: it controls the worker PROCESS, writes nothing of claude-mem's, and reads no secret - the
# keychain is asked only whether the item exists (`security find-generic-password` WITHOUT -w, exit code only).

HEAL_STATE = "claude-mem-heal.json"
HEAL_LOCK = "claude-mem-heal.lock"
HEAL_NOTE = "claude-mem-heal.note"
HEAL_SPAWN = "claude-mem-heal.spawn"
HEAL_SPAWN_EVERY = 300        # the gate forks a check at most every 5 minutes
HEAL_FRESH = 15 * 60          # a failure line older than this is not acted on
HEAL_EVERY = 30 * 60          # at most one repair every 30 minutes
HEAL_STOP_AFTER = 2           # uncured repairs in a row -> no more repairs (ADR review B2)
HEAL_TELL_EVERY = 24 * 3600
# claude-mem logs every observed command too: measured 2026-12-19, ~700 KB in under an hour. 2 MB keeps the
# last 15 minutes even then; a failure pushed out of it is simply not acted on (fail safe).
TAIL = 2 * 1024 * 1024
_LINE = re.compile(r"^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)(?:\.\d+)?\] \[(?:WARN|INFO) ?\] \[OAUTH ?\] (.*)$")
_FAIL = re.compile(r"^macOS keychain lookup failed \{service=(Claude Code-credentials(?:-[0-9a-f]+)?), "
                   r"account=([A-Za-z0-9._-]+), exitCode=44,.*\bsearchListExitCode=44\b")
_OK = "Injected fresh CLAUDE_CODE_OAUTH_TOKEN"


def data_dir():
    _here()
    import dispatch_gate as dg
    return os.path.dirname(dg.claude_mem_db())


def _tail(path):
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - TAIL))
            return f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []


def oauth_events(ddir, now):
    """[(epoch, "fail"|"ok", service, account)] from claude-mem's OWN [OAUTH ] lines - yesterday's log and today's,
    oldest first. Hook lines that merely echo a command carrying the same words never start with the [OAUTH ] tag."""
    out = []
    for d in (now - 86400, now):
        day = time.strftime("%Y-%m-%d", time.localtime(d))
        for line in _tail(os.path.join(ddir, "logs", "claude-mem-%s.log" % day)):
            m = _LINE.match(line)
            if not m:
                continue
            try:
                ts = time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))
            except ValueError:
                continue
            body = m.group(2)
            f = _FAIL.match(body)
            if f:
                out.append((ts, "fail", f.group(1), f.group(2)))
            elif body.startswith(_OK):
                out.append((ts, "ok", None, None))
    return out


def worker_started(ddir):
    """The current worker's start (epoch) from claude-mem's worker.pid, or None."""
    try:
        with open(os.path.join(ddir, "worker.pid"), encoding="utf-8") as f:
            s = json.load(f).get("startedAt")
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (OSError, ValueError, AttributeError, TypeError):
        return None


def launcher():
    """claude-mem's own installed launcher - the one its hooks call (`claude-mem start`). ⛔ Never npx (review B1)."""
    w = shutil.which("claude-mem")
    if w:
        return w
    p = os.path.join(os.path.expanduser("~"), ".local", "bin", "claude-mem")
    return p if os.path.isfile(p) and os.access(p, os.X_OK) else None


def item_exists(service, account, runner=None):
    """Exit code of `security find-generic-password -s <service> -a <account>` - NO -w: the secret is never read, and
    its output is discarded unseen."""
    if runner:
        return runner(["security", "find-generic-password", "-s", service, "-a", account])
    try:
        return subprocess.run(["security", "find-generic-password", "-s", service, "-a", account],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20).returncode
    except (OSError, subprocess.TimeoutExpired):
        return None


def _run_launcher(exe, cmd, runner=None):
    if runner:
        return runner([exe, cmd])
    try:
        return subprocess.run([exe, cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, cwd=os.path.expanduser("~"), timeout=120).returncode
    except (OSError, subprocess.TimeoutExpired):
        return None


def _heal_state(sdir):
    try:
        with open(os.path.join(sdir, HEAL_STATE), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(sdir, name, obj):
    os.makedirs(sdir, exist_ok=True)
    tmp = os.path.join(sdir, name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f) if not isinstance(obj, str) else f.write(obj)
    os.replace(tmp, os.path.join(sdir, name))


def _tell(sdir, st, key, text, now, every=0):
    """Leave one line for the owner (shown at the next prompt); `every` > 0 repeats it at most that often."""
    last = (st.get("told") or {}).get(key)
    if every == 0 and last or every and last and now - last < every:
        return
    st.setdefault("told", {})[key] = now
    _write(sdir, HEAL_NOTE, text)


def heal(sdir, now=None, ddir=None, security=None, run=None, exe=None, repair=True):
    """One check, and the repair when it is due. Returns the outcome word (also logged by the caller)."""
    now = now or time.time()
    ddir = ddir or data_dir()
    st = _heal_state(sdir)
    events = oauth_events(ddir, now)
    out = "quiet"
    # 1. The outcome of the last repair: the FIRST [OAUTH ] line after it, whenever it came (review B2).
    rep_at = st.get("repair_at")
    if rep_at and st.get("pending"):
        after = [e for e in events if e[0] >= rep_at]
        if after:
            st["pending"] = False
            if after[0][1] == "ok":
                st["uncured"] = 0
                out = "healed"
                _tell(sdir, st, "healed-%d" % int(rep_at), "dispatch-guard: claude-mem 的背景程式已重新啟動，記憶恢復儲存。\n"
                      "dispatch-guard: claude-mem's worker was restarted and is saving memories again.", now)
            else:
                st["uncured"] = int(st.get("uncured") or 0) + 1
                out = "uncured"
    # A success line logged by claude-mem itself ends a stop (the owner, or claude-mem, fixed it).
    if events and events[-1][1] == "ok" and not st.get("pending"):
        st["uncured"] = 0
    # 2. Is a repair due?
    last = events[-1] if events else None
    started = worker_started(ddir)
    due = (last and last[1] == "fail" and now - last[0] < HEAL_FRESH
           and (started is None or last[0] >= started) and not st.get("pending"))
    if due:
        if int(st.get("uncured") or 0) >= HEAL_STOP_AFTER:
            out = "stopped"
            _tell(sdir, st, "stopped", "dispatch-guard: claude-mem 讀不到 Claude Code 的登入，自動修復連續兩次無效，已停止重試。"
                  "請執行 `claude-mem stop` 再 `claude-mem start`，或在 Claude Code 重新 /login。\n"
                  "dispatch-guard: claude-mem cannot read Claude Code's sign-in and two automatic repairs did not cure it; "
                  "no more retries. Run `claude-mem stop` then `claude-mem start`, or /login again.", now, HEAL_TELL_EVERY)
        elif st.get("repair_at") and now - st["repair_at"] < HEAL_EVERY:
            out = "spaced"
        else:
            rc = item_exists(last[2], last[3], security)
            if rc == 44:
                out = "missing"
                _tell(sdir, st, "missing", "dispatch-guard: claude-mem 讀不到 Claude Code 的登入，而登入資料確實不在鑰匙圈裡。"
                      "請在 Claude Code 執行 /login。\n"
                      "dispatch-guard: claude-mem cannot read Claude Code's sign-in, and it really is missing from the "
                      "keychain. Run /login in Claude Code.", now, HEAL_TELL_EVERY)
            elif rc != 0:
                out = "check-rc-%s" % rc
            elif not repair:                                   # switch `claude_mem_heal` off: tell, never repair
                out = "repair-off"
                _tell(sdir, st, "repair-off", "dispatch-guard: claude-mem 讀不到 Claude Code 的登入（登入資料還在）。"
                      "請執行 `claude-mem stop` 再 `claude-mem start`。\n"
                      "dispatch-guard: claude-mem lost Claude Code's sign-in (which is still there). Run `claude-mem stop` "
                      "then `claude-mem start`.", now, HEAL_TELL_EVERY)
            else:
                exe = exe or launcher()
                # 0.96.0 ADR 20261222-213623 D5: claim the one-per-machine restart registration right before acting.
                # Production sdir is heal_dir(), the same folder the gate's guard uses (restart_dir()).
                claim = restart_claim(sdir, HEAL_SESSION, "stop+start", "heal", now)[0] if exe else None
                if not exe:
                    out = "no-launcher"
                elif claim == "held":
                    out = "deferred"
                else:
                    a = _run_launcher(exe, "stop", run)
                    b = _run_launcher(exe, "start", run)
                    st.update({"repair_at": now, "pending": True, "repairs": int(st.get("repairs") or 0) + 1})
                    out = "repaired stop=%s start=%s" % (a, b)
                    _tell(sdir, st, "repair-%d" % int(now), "dispatch-guard: claude-mem 讀不到 Claude Code 的登入（但登入資料還在），"
                          "已自動把它的背景程式停止再啟動。\n"
                          "dispatch-guard: claude-mem had lost Claude Code's sign-in (which is still there); its worker was "
                          "stopped and started again automatically.", now)
    _write(sdir, HEAL_STATE, st)
    return out


# ------------------------------------------------------------ one restart at a time (0.96.0)
# ADR Memory/tasks/20261222-213623-claude-mem-restart-lock/ (owner 2026-12-22: 「做一個登記或 flag 檔，要幫忙重開
# claude-mem 的人先去登記或建立那個檔，其他人根據那個檔案的時間估算如果是最近建立的就代表有人在處理了，就不要處理」).
# Five sessions restarted claude-mem within two minutes on 2026-12-22 and the VS Code extension host crashed 27 ms
# after the last forced shutdown. One registration file per machine; the gate's guard_claude_mem_restart and the heal
# above both claim it before they restart or stop the worker.

RESTART_FILE = "claude-mem-restart.json"
RESTART_LOCK = "claude-mem-restart.lock"
RESTART_WINDOW = 300          # seconds a registration holds other sessions off (ADR D7)
RESTART_LOCK_STALE = 30
RESTART_SKEW = 60             # a record this far ahead of the reader's clock is still fresh
RESTART_RETRY = 1.0           # seconds to retry a busy file before failing open
HEAL_SESSION = "dispatch-guard-heal"


def restart_dir(env=None):
    """Where the registration lives: DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR (tests), else heal_dir() (ADR D9)."""
    env = os.environ if env is None else env
    return env.get("DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR", "").strip() or heal_dir()


def restart_read(rdir, now=None):
    """The registration if it is FRESH (inside the window), else None. An OSError other than "not there" is raised:
    on Windows a file somebody is removing cannot be opened, and that is "busy", never "absent"."""
    now = now or time.time()
    try:
        with open(os.path.join(rdir, RESTART_FILE), encoding="utf-8") as f:
            rec = json.load(f)
        at = float(rec.get("at"))
    except (FileNotFoundError, NotADirectoryError, ValueError, TypeError, AttributeError):
        return None
    # ⛔ `now` was read BEFORE the file, so a record published in between is a few ms "in the future" and is fresh.
    return rec if -RESTART_SKEW <= now - at < RESTART_WINDOW else None


def _publish(rdir, rec):
    """Create the registration WITH its content in one step: write a private temp file, hard-link it into place.

    ⛔ Never O_EXCL-then-write: a reader in between sees an empty file, takes it for garbage and replaces it (ADR review
    B1). os.link fails when the target exists, so exactly one creator wins. Raises FileExistsError when it lost."""
    tmp = os.path.join(rdir, "%s.%d.%d.tmp" % (RESTART_FILE, os.getpid(), int(time.time() * 1e6)))
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(rec, f)
    try:
        os.link(tmp, os.path.join(rdir, RESTART_FILE))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def _claim_once(rdir, new, now):
    """One try to register. True = registered; False or an OSError = somebody else is at it, look again."""
    path, lock = os.path.join(rdir, RESTART_FILE), os.path.join(rdir, RESTART_LOCK)
    try:
        _publish(rdir, new)
        return True
    except FileExistsError:
        pass
    # A file is there but not fresh (stale, garbled, far future) - or another session published a moment ago.
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        if time.time() - os.path.getmtime(lock) >= RESTART_LOCK_STALE:
            os.remove(lock)
        return False
    try:
        # ⛔ Remove only a file seen to exist under the mutex: one published after an "absent" read is a fresh one.
        if not os.path.exists(path) or restart_read(rdir, now) is not None:
            return False
        os.remove(path)
        _publish(rdir, new)
        return True
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def restart_claim(rdir, sid, what, by, now=None, peek=False):
    """Claim the one-per-machine restart registration. Returns (word, record):

    claimed - this caller is now registered; own - a fresh registration of this same session (time NOT moved);
    held - another session's fresh registration (record returned); free - peek only, nothing fresh is in the way;
    error - the folder or file could not be used (the caller fails open, ADR D6).
    ⚠ Any OSError is retried for RESTART_RETRY seconds first: on NTFS a file another session has open cannot be
    removed, and failing open at once let 8 of 8 simultaneous sessions through (WIN review of 0.96.0)."""
    now = now or time.time()
    sid = str(sid or "")
    new = {"at": now, "session": sid, "what": what, "by": by}
    give_up = time.monotonic() + RESTART_RETRY
    while True:
        try:
            rec = restart_read(rdir, now)
            if rec is not None:
                return ("own" if str(rec.get("session")) == sid else "held"), rec
            if peek:
                return "free", None
            os.makedirs(rdir, exist_ok=True)
            if _claim_once(rdir, new, now):
                return "claimed", new
        except OSError:
            pass
        if time.monotonic() >= give_up:
            return "error", None
        time.sleep(0.02)


def heal_locked(sdir, **kw):
    """heal() under an O_EXCL lock, so two forked checks never repair at once."""
    lock = os.path.join(sdir, HEAL_LOCK)
    now = time.time()
    try:
        os.makedirs(sdir, exist_ok=True)
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        try:
            if now - os.path.getmtime(lock) < 600:
                return "busy"
            os.remove(lock)
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except OSError:
            return "busy"
    except OSError:
        return "busy"
    try:
        return heal(sdir, **kw)
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def heal_dir():
    """ONE place per machine for the repair's state, whatever state directory a session (or a test) uses.

    claude-mem's worker is one per machine, so its spacing, its two-repair stop and its lock are too: a per-session (or
    per-test) directory would give each its own 30 minutes and its own two repairs, and the real worker could be
    restarted many times over.
    """
    return os.path.join(os.path.expanduser("~"), ".claude", "dispatch-guard")


def heal_off(env=None):
    """DISPATCH_GUARD_CLAUDE_MEM_HEAL=0: nothing at all - no check, no note taken (the test suite sets it)."""
    env = os.environ if env is None else env
    return env.get("DISPATCH_GUARD_CLAUDE_MEM_HEAL", "").strip() == "0"


def heal_due(sdir, now=None):
    """The gate's question: fork a check now? macOS, claude-mem installed, at most every 5 minutes."""
    now = now or time.time()
    if sys.platform != "darwin" or heal_off() or not installed():
        return False
    p = os.path.join(sdir, HEAL_SPAWN)
    try:
        if now - os.path.getmtime(p) < HEAL_SPAWN_EVERY:
            return False
    except OSError:
        pass
    try:
        os.makedirs(sdir, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(str(now))
    except OSError:
        return False
    return True


def take_note(sdir):
    """The line left for the owner, once: read and removed."""
    if heal_off():
        return ""
    p = os.path.join(sdir, HEAL_NOTE)
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read().strip()
        os.remove(p)
        return text
    except OSError:
        return ""


def main(av):
    _here()
    import usage
    sdir = usage.state_dir(av)
    if "--heal" in av:
        out = heal_locked(sdir, repair="--no-repair" not in av)
        if out not in ("quiet", "busy"):
            import dispatch_gate as dg
            dg.log(None, "CLAUDE-MEM-HEAL %s" % out)       # the state-directory copy only: no repository here
        return 0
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
