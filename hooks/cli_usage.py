"""Claude Code's own `/usage` as a fallback while the usage API fails (0.89.0).

ADR: Memory/tasks/20261212-103811-usage-cli-fallback/ADR.md (ACCEPTED, amendments M1-M7).
Owner, 2026-12-12: 「A, 5分鐘跑一次」 - only while the server blocks us, at most once every 5 minutes;
「先找VS Code 擴充套件自己附的那份 claude，不能用才找 cli」 - the extension's bundled program first, then the CLI;
and when neither exists, the VS Code watcher asks whether to install the CLI.

⛔ THE PLUGIN'S INVARIANT HOLDS HERE TOO: a missing number is safe, a confidently wrong LOW or stale-but-
fresh-looking one is not. So a reading is stored only when its age can be PROVEN: Claude Code keeps its
last answer in `<config>/.claude.json` -> `cachedUsageUtilization` with `fetchedAtMs`, and serves it again
within its cache lifetime (measured 2026-12-12: two runs 21 s apart printed identical resets_at strings,
microseconds included). The record's `ts` is that fetch time, never the time this child ran, and it must be
newer than the stored record's - which also covers "never overwrite a newer API figure" and "the same answer
again". Anything that cannot be verified writes nothing and says why in cli.status / fetch.log.

Files in the state directory:
  fetch.failing         the API's last attempt failed (removed by an API success, with cli.status)
  cli.claim             mtime = when the last child was started (the 5-minute spacing)
  cli-decide.lock       O_EXCL, held for microseconds while deciding (the fetch.lock pattern)
  cli-run.lock          held by the running child; younger than RUN_LOCK_STALE refuses another start
  cli.status            JSON: the last outcome, the program, how often that outcome repeated
  cli-usage/            the child's cwd and its settings.json ({"disableAllHooks": true})
  cli-install.declined  the person said no to installing the CLI - never asked again on this machine
  cli-install.asking    O_EXCL, one watcher asks at a time; stale after ASK_LOCK_STALE
"""

import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

SPACING = 300            # owner: 5 minutes
SPACING_SLOW = 3600      # after SLOW_AFTER identical non-ok outcomes in a row (round-1 R3)
SLOW_AFTER = 3
RUN_TIMEOUT = 90
RUN_LOCK_STALE = 180     # longer than RUN_TIMEOUT: a live child is never taken for dead
DECIDE_LOCK_STALE = 10
ASK_TIMEOUT = 120
ASK_LOCK_STALE = 600
RESET_SLACK = 120
WINDOW_SECS = {"five_hour": 5 * 3600, "seven_day": 7 * 86400}

FAILING = "fetch.failing"
CLAIM = "cli.claim"
STATUS = "cli.status"
DECIDE_LOCK = "cli-decide.lock"
RUN_LOCK = "cli-run.lock"
DECLINED = "cli-install.declined"
ASKING = "cli-install.asking"

INSTALL_POSIX = "curl -fsSL https://claude.ai/install.sh | bash"
INSTALL_WIN = "irm https://claude.ai/install.ps1 | iex"

# ⛔ M3: a DENY list of the PARENT SESSION'S identity, everything else inherited - an allow list strips
# login and platform variables (CLAUDE_CODE_OAUTH_TOKEN, CLAUDE_CODE_GIT_BASH_PATH, client certificates)
# and the fallback then never works for those people. Names measured from a live 2.1.345 session.
_DENY_EXACT = {"CLAUDECODE", "CLAUDE_PID", "CLAUDE_AGENT_SDK_VERSION", "CLAUDE_EFFORT",
               "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_EXECPATH",
               "CLAUDE_CODE_SESSION_ATTENDED"}
_DENY_PREFIX = ("CLAUDE_CODE_CHILD_", "CLAUDE_CODE_MESSAGING_")


# --------------------------------------------------------------------------- small helpers

def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write_json(path, obj):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        os.replace(tmp, path)
    except OSError:
        pass


def _touch(path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    except OSError:
        pass


def _age(path, now=None):
    try:
        return (now or time.time()) - os.path.getmtime(path)
    except OSError:
        return None


def _log(sdir, text):
    try:
        with open(os.path.join(sdir, "fetch.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def token_override():
    """M2: with $ANTHROPIC_TOKEN set the API reads THAT token's account and the program reads the
    Claude Code login - two accounts into one file. No fallback then."""
    return bool(os.environ.get("ANTHROPIC_TOKEN"))


def config_json_path(env=None):
    """Where Claude Code keeps its state: `$CLAUDE_CONFIG_DIR/.claude.json` when that is set (measured
    2026-12-12: then `~/.claude.json` did not hold the usage cache), else `~/.claude.json`."""
    env = os.environ if env is None else env
    base = env.get("CLAUDE_CONFIG_DIR")
    if base:
        return os.path.join(base, ".claude.json")
    return os.path.join(os.path.expanduser("~"), ".claude.json")


def child_env(env=None):
    env = dict(os.environ if env is None else env)
    for k in list(env):
        if k in _DENY_EXACT or k.startswith(_DENY_PREFIX):
            del env[k]
    return env


# --------------------------------------------------------------------------- which program

def _version_key(path):
    m = re.search(r"anthropic\.claude-code-(\d+(?:\.\d+)*)", path.replace("\\", "/"))
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def find_programs(home=None, which=shutil.which):
    """[(path, via)] in the owner's order: the newest VS Code extension's bundled program (by NUMERIC
    version, across .vscode / .vscode-insiders / .vscode-server), then `claude` on PATH, then the
    installer's documented location (it does not edit PATH). Duplicates (same real file) dropped."""
    home = home or os.path.expanduser("~")
    exe = "claude.exe" if os.name == "nt" else "claude"
    bundled = []
    for d in (".vscode", ".vscode-insiders", ".vscode-server"):
        pat = os.path.join(home, d, "extensions", "anthropic.claude-code-*",
                           "resources", "native-binary", exe)
        bundled.extend(p for p in glob.glob(pat) if os.path.isfile(p))
    bundled.sort(key=_version_key, reverse=True)
    out = [(p, "bundled") for p in bundled[:1]]
    w = which("claude")
    if w:
        out.append((w, "path"))
    local = os.path.join(home, ".local", "bin", exe)
    if os.path.isfile(local):
        out.append((local, "path"))
    seen, uniq = set(), []
    for p, via in out:
        key = os.path.normcase(os.path.realpath(p))
        if key not in seen:
            seen.add(key)
            uniq.append((p, via))
    return uniq


# --------------------------------------------------------------------------- the trigger (D1)

def note_api(sdir, ok):
    """Called by ensure_fresh() after every fetch(): a failure marks fetch.failing; a success removes it
    and cli.status, so the 5-minute spacing starts again from scratch next time."""
    path = os.path.join(sdir, FAILING)
    if ok:
        for name in (FAILING, STATUS):
            try:
                os.remove(os.path.join(sdir, name))
            except OSError:
                pass
    elif not os.path.exists(path):
        _touch(path)


def _spacing(status):
    if (isinstance(status, dict) and status.get("outcome") != "ok"
            and int(status.get("repeat") or 0) >= SLOW_AFTER):
        return SPACING_SLOW
    return SPACING


def _decide(sdir, now):
    run_age = _age(os.path.join(sdir, RUN_LOCK), now)
    if run_age is not None and run_age < RUN_LOCK_STALE:
        return False                                   # a child is still running
    claim_age = _age(os.path.join(sdir, CLAIM), now)
    if claim_age is not None and claim_age < _spacing(_read_json(os.path.join(sdir, STATUS))):
        return False
    _touch(os.path.join(sdir, CLAIM))
    return True


def due(sdir, cfg, prev, now=None):
    """Should a child be started NOW? True at most once per spacing, across every process.

    ⛔ ASKED ON EVERY ensure_fresh() CALL, including the ones the API claim refuses: during a 429 streak
    the claim backoff stops fetch() for up to 30 minutes, so a trigger on "a fetch just failed" would run
    every 30 minutes, not every 5 (round-1 B1, measured by simulation)."""
    now = now or time.time()
    if token_override() or not os.path.exists(os.path.join(sdir, FAILING)):
        return False
    ts = prev.get("ts") if isinstance(prev, dict) else None
    if isinstance(ts, (int, float)) and now - ts / 1000.0 < cfg.get("fetch_seconds", 150):
        return False
    lock = os.path.join(sdir, DECIDE_LOCK)
    for _ in range(2):
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            a = _age(lock, now)
            if a is not None and a < DECIDE_LOCK_STALE:
                return False
            try:
                os.remove(lock)
            except OSError:
                return False
            continue
        except OSError:
            return False
        try:
            return _decide(sdir, now)
        finally:
            try:
                os.remove(lock)
            except OSError:
                pass
    return False


def start(sdir, usage_py):
    """A DETACHED child, every handle on DEVNULL (a statusline's stdout is a pipe Claude Code reads to
    EOF - an inheriting child would hold it ~20 s), in its own session. Never waited for."""
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
          "stderr": subprocess.DEVNULL, "cwd": sdir}
    if os.name == "nt":
        # ⚠ NOT DETACHED_PROCESS: without a console of its own the program it starts would open a
        # visible console window. CREATE_NO_WINDOW gives it a hidden one that the program inherits.
        kw["creationflags"] = (getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                               | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, usage_py, "--cli-usage", "--dir", sdir], **kw)


def maybe_start(sdir, cfg, prev, usage_py):
    """ensure_fresh()'s one call. Never raises: a broken fallback must leave the API path untouched."""
    try:
        if due(sdir, cfg, prev):
            start(sdir, usage_py)
            return True
    except Exception:
        pass
    return False


# --------------------------------------------------------------------------- the child (D3-D5, M1)

def _run_program(prog, sdir):
    """(rc, stdout) or (None, why). The program runs in its own process group, killed whole on timeout."""
    cwd = os.path.join(sdir, "cli-usage")
    os.makedirs(cwd, exist_ok=True)
    settings = os.path.join(cwd, "settings.json")
    # ⚠ A FILE, not inline JSON: an npm `claude.cmd` re-parses quotes on Windows.
    _write_json(settings, {"disableAllHooks": True})
    cmd = [prog, "-p", "/usage", "--output-format", "stream-json", "--verbose",
           "--no-session-persistence", "--strict-mcp-config", "--settings", settings]
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL,
          "cwd": cwd, "env": child_env()}
    if os.name == "nt":
        kw["creationflags"] = (getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                               | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        kw["start_new_session"] = True
    try:
        p = subprocess.Popen(cmd, **kw)
    except OSError as exc:
        return None, "cannot start (%s)" % exc.__class__.__name__
    try:
        out, _ = p.communicate(timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        _kill_tree(p)
        return None, "timeout"
    return p.returncode, out.decode("utf-8", "replace")


def _kill_tree(p):
    try:
        if os.name == "nt":
            subprocess.call(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
        else:
            import signal
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        try:
            p.kill()
        except Exception:
            pass
    try:
        p.wait(timeout=10)
    except Exception:
        pass


def parse_stream(text):
    """(rows, None) from the stream-json output, or (None, classified reason). Never the program's own
    message text (M5: it can carry the organisation's name)."""
    rows, result = None, None
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if not isinstance(msg, dict):
            continue
        rep = msg.get("usage_report")
        if isinstance(rep, dict):
            lim = (rep.get("rate_limits") or {}).get("limits") if isinstance(
                rep.get("rate_limits"), dict) else None
            if isinstance(lim, list):
                rows = [r for r in lim if isinstance(r, dict)]
        if msg.get("type") == "result":
            result = msg
    if not isinstance(result, dict):
        return None, "no-result"
    if result.get("subtype") != "success" or result.get("is_error") is not False:
        return None, "result-%s" % re.sub(r"[^a-z_]", "", str(result.get("subtype") or "error"))[:30]
    if not rows:
        return None, "unparsed"
    return rows, None


def _row(rows, kind):
    for r in rows:
        if r.get("kind") == kind:
            return r
    return None


def build_record(rows, U):
    """The API-shaped record, through the EXISTING _api_window / _scoped_window, or (None, why)."""
    sess, week = _row(rows, "session"), _row(rows, "weekly_all")
    if not sess or not isinstance(sess.get("percent"), (int, float)):
        return None, "unparsed"
    data = {"limits": rows,
            "five_hour": {"utilization": sess.get("percent"), "resets_at": sess.get("resets_at")}}
    if week and isinstance(week.get("percent"), (int, float)):
        data["seven_day"] = {"utilization": week.get("percent"), "resets_at": week.get("resets_at")}
    five = U._api_window(data["five_hour"], U._whole_percent(data, "five_hour"))
    if not five:
        return None, "unparsed"
    rec = {"five_hour": five}
    seven = U._api_window(data.get("seven_day"), U._whole_percent(data, "seven_day"))
    if seven:
        rec["seven_day"] = seven
    scoped = U._scoped_window(data)
    if scoped:
        rec["scoped"] = scoped
    return rec, None


def check_resets(rows, now, U):
    """D5 (a): a reset in the past, or further ahead than the window is long, is not this window.
    A row with NO resets_at (the API sends null beside 0 %) is accepted, as the API path does."""
    for kind, key in (("session", "five_hour"), ("weekly_all", "seven_day")):
        r = _row(rows, kind)
        raw = r.get("resets_at") if r else None
        if raw is None:
            continue
        ep = U._iso_epoch(raw)
        if ep is None or ep <= now or ep > now + WINDOW_SECS[key] + RESET_SLACK:
            return "bad-reset"
    return None


def cache_time(rows, cfg_json):
    """M1: (fetched_epoch, None) when Claude Code's own cache holds THIS answer, else (None, why).
    ⛔ Only `fetchedAtMs` and `utilization.limits[].resets_at` are looked at; nothing else of that file
    (it holds account identifiers) is kept, logged or stored."""
    d = _read_json(cfg_json)
    if not isinstance(d, dict):
        return None, "unverified"
    c = d.get("cachedUsageUtilization")
    if not isinstance(c, dict):
        return None, "unverified"
    fetched = c.get("fetchedAtMs")
    util = c.get("utilization")
    lim = util.get("limits") if isinstance(util, dict) else None
    if not isinstance(fetched, (int, float)) or isinstance(fetched, bool) or not isinstance(lim, list):
        return None, "unverified"
    mine = _row(rows, "session")
    theirs = _row([r for r in lim if isinstance(r, dict)], "session")
    if not mine or not theirs or mine.get("resets_at") != theirs.get("resets_at"):
        return None, "cache-mismatch"
    return fetched / 1000.0, None


def check_not_lower(rec, prev, U):
    """D5 (b): in the SAME window, a figure lower than the stored one is refused - a replayed old
    reading is the only way it can drop."""
    if not isinstance(prev, dict):
        return None
    for key in ("five_hour", "seven_day"):
        new, old = rec.get(key), prev.get(key)
        if not (isinstance(new, dict) and isinstance(old, dict)):
            continue
        a, b = new.get("resets_at"), old.get("resets_at")
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            continue
        if abs(a - b) <= RESET_SLACK and (new.get("used_percentage") or 0) < (
                old.get("used_percentage") or 0):
            return "lower-in-window"
    return None


def evaluate(rows, sdir, cfg, U, now, cfg_json):
    """Every guard, in order. (record, None) to store, or (None, outcome)."""
    rec, why = build_record(rows, U)
    if why:
        return None, why
    why = check_resets(rows, now, U)
    if why:
        return None, why
    fetched, why = cache_time(rows, cfg_json)
    if why:
        return None, why
    fetched = min(fetched, now)
    if now - fetched > cfg.get("stale_min", 15) * 60:
        return None, "old-answer"
    # ⛔ RE-READ just before writing: the API may have answered while the program ran.
    prev = U.read_json(cfg["token_usage_file"], None)
    why = check_not_lower(rec, prev, U)
    if why:
        return None, why
    ts = int(fetched * 1000)
    pts = prev.get("ts") if isinstance(prev, dict) else None
    if isinstance(pts, (int, float)) and pts >= ts:
        return None, "not-newer"     # a newer API figure, the same answer again, or older (M1)
    rec["ts"] = ts
    rec["source"] = "cli"
    return (rec, prev), None


# A GUARD refused the reading: the program worked, the answer was not stored. Never a reason to try
# another program next time (D2's skip is for a program that FAILED), and logged as "refused".
GUARD_OUTCOMES = {"unverified", "cache-mismatch", "old-answer", "not-newer", "lower-in-window",
                  "bad-reset"}


def _finish(sdir, via, prog, outcome, rec=None):
    spath = os.path.join(sdir, STATUS)
    old = _read_json(spath) or {}
    repeat = int(old.get("repeat") or 0) + 1 if old.get("outcome") == outcome else 1
    failed = outcome not in GUARD_OUTCOMES and outcome != "ok"
    _write_json(spath, {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "outcome": outcome,
                        "via": via, "program": prog, "repeat": repeat,
                        "skip": prog if (failed and prog) else None})
    if outcome == "ok" and rec:
        five, seven = rec.get("five_hour") or {}, rec.get("seven_day") or {}
        _log(sdir, "CLI /usage via %s ok 5h %s%% 7d %s%%" % (
            via, _pct(five.get("used_percentage")), _pct(seven.get("used_percentage"))))
    elif repeat == 1:                 # a repeated identical outcome is logged once, when it changes
        _log(sdir, "CLI /usage via %s %s: %s" % (via or "-", "failed" if failed else "refused",
                                                  outcome))


def _pct(v):
    return "%d" % round(v) if isinstance(v, (int, float)) else "--"


def run(sdir, cfg, U, now=None, cfg_json=None, programs=None):
    """`usage.py --cli-usage --dir <sdir>`: one run of the program, stored only if every guard passes.
    ⛔ Never calls ensure_fresh() - no recursion, besides disableAllHooks."""
    lock = os.path.join(sdir, RUN_LOCK)
    try:
        os.makedirs(sdir, exist_ok=True)
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        a = _age(lock)
        if a is not None and a < RUN_LOCK_STALE:
            return "busy"
        _touch(lock)
    except OSError:
        return "busy"
    via, prog, outcome, rec = None, None, None, None
    try:
        _touch(lock)
        progs = find_programs() if programs is None else programs
        if not progs:
            outcome = "no-program"
            return outcome
        skip = (_read_json(os.path.join(sdir, STATUS)) or {}).get("skip")
        pick = [x for x in progs if x[0] != skip] or progs
        prog, via = pick[0]
        rc, out = _run_program(prog, sdir)
        if rc is None:
            outcome = out
            return outcome
        rows, why = parse_stream(out)
        if why:
            outcome = why if rc == 0 else "rc %s %s" % (rc, why)
            return outcome
        got, why = evaluate(rows, sdir, cfg, U, now or time.time(),
                            cfg_json or config_json_path())
        if why:
            outcome = why
            return outcome
        rec, prev = got
        U._write_record(sdir, cfg, rec, prev)
        outcome = "ok"
        return outcome
    finally:
        _finish(sdir, via, prog, outcome or "error", rec)
        try:
            os.remove(lock)
        except OSError:
            pass


# --------------------------------------------------------------------------- install prompt (D6, M6)

def _ask(prompt, timeout):
    """One line from the terminal, or None on timeout. Never a blocking read."""
    sys.stdout.write(prompt)
    sys.stdout.flush()
    if os.name == "nt":
        import msvcrt
        buf, end = "", time.time() + timeout
        while time.time() < end:
            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\r", "\n"):
                    sys.stdout.write("\n")
                    return buf
                buf += ch
                sys.stdout.write(ch)
                sys.stdout.flush()
            else:
                time.sleep(0.1)
        return None
    import select
    r, _, _ = select.select([sys.stdin], [], [], timeout)
    if not r:
        return None
    return sys.stdin.readline()


def install_prompt(sdir, programs=None, ask=_ask, isatty=None, runner=subprocess.call):
    """At watcher start, when NO program exists: ask once whether to install the Claude Code CLI.
    Returns one line to print after the screen clear (the installer's output is wiped by it), or None."""
    progs = find_programs() if programs is None else programs
    if progs:
        return None
    how = INSTALL_WIN if os.name == "nt" else INSTALL_POSIX
    declined = os.path.join(sdir, DECLINED)
    if os.path.exists(declined):
        return None
    tty = isatty if isatty is not None else _stdin_tty()
    if not tty:
        return ("dispatch-guard: no Claude Code program found - the usage fallback is off. "
                "Install the CLI: %s" % how)
    lock = os.path.join(sdir, ASKING)
    try:
        os.makedirs(sdir, exist_ok=True)
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        a = _age(lock)
        if a is None or a < ASK_LOCK_STALE:
            return None                                  # another watcher is asking
        _touch(lock)
    except OSError:
        return None
    try:
        print("dispatch-guard: no Claude Code program found (no VS Code extension binary, no claude CLI).")
        print("Without one, the usage line shows -- whenever the usage server refuses us.")
        ans = ask("Install the Claude Code CLI now? Click this panel, type y and Enter "
                  "[y/N] (no answer in %d s = ask again next time): " % ASK_TIMEOUT, ASK_TIMEOUT)
        if ans is None:
            print("")
            return "dispatch-guard: no answer - will ask again next time. Install by hand: %s" % how
        if ans.strip().lower() in ("y", "yes"):
            if os.name == "nt":
                cmd = ["powershell", "-NoProfile", "-Command", INSTALL_WIN]
            else:
                cmd = ["sh", "-c", INSTALL_POSIX]
            try:
                rc = runner(cmd)
            except OSError as exc:
                rc = exc.__class__.__name__
            ok = rc == 0
            return "dispatch-guard: Claude Code CLI install %s%s" % (
                "finished" if ok else "FAILED (%s)" % rc,
                "" if ok else " - install by hand: %s" % how)
        _touch(declined)
        return ("dispatch-guard: not installing (never asked again here; delete %s to be asked). "
                "Install by hand: %s" % (declined, how))
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


def _stdin_tty():
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except Exception:
        return False
