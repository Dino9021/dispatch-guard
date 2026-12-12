#!/usr/bin/env python3
"""The one path with no version number in it.

⛔ THE PROBLEM THIS EXISTS FOR. A marketplace install copies the plugin to

    ~/.claude/plugins/cache/dispatch-guard/dispatch-guard/<VERSION>/

and that path carries the version. Hooks are immune - `hooks.json` uses
`${CLAUDE_PLUGIN_ROOT}`, re-expanded every session - but everything else that names this
plugin holds a LITERAL path: `statusLine.command` in settings.json, the `Claude Usage Watcher`
task in tasks.json, and every command the gate hands to the model. ⇒ The next
`claude plugin update` moves the directory and all of them point at a version that is gone.

⚠ AND "THE PATH STILL EXISTS" IS NOT SAFE EITHER. Measured 2026-08-26: after an update the
OLD directory was LEFT IN PLACE, so a wired path still resolved, still ran, and quietly
executed the PREVIOUS version while everything reported healthy.

⇒ So nothing outside the plugin names a versioned path any more. They all name

    ~/.claude/dispatch-guard/run.sh     (or run.cmd)

which never changes, and which forwards into whichever copy is current.

⭐ TWO THINGS KEEP IT CURRENT, AND THE SECOND IS WHY THIS WORKS AT ALL:

  1. The gate rewrites it at session start whenever the recorded path is not the copy that
     is running. That covers every update, with nothing in anybody's settings touched.
  2. ⛔ THE SHIM ITSELF FALLS BACK. Between an update and the next session start there is a
     window where the recorded path is gone - and a VS Code watcher task opened at that
     moment would sit dead for hours, because nothing starts a Claude session to repair it.
     So the shim looks for the NEWEST installed copy on its own. That window is exactly
     where the silent failure used to live.

⛔ WHY IT IS TWO FILES. `bash` on a Windows PATH is usually NOT Git Bash - measured, it
resolves to the WSL launcher stub, which fails. Claude Code invokes its own bash and is fine;
a VS Code task goes through the user's default shell and is not. Same split as hooks/run.sh
and hooks/run.cmd, and for the same measured reason.
"""

import io
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.dirname(HERE)

# ⛔ 0.88.0: ONLY THE INSTALLED COPY MAY AIM THE LAUNCHER AT ITSELF (ADR
# Memory/tasks/20261212-100424-launcher-follows-installed). Until 0.87.1 every session pointed it
# at the copy IT ran, so a session started before an update pulled it back to the old copy each
# time it started or resumed - measured 2026-12-11/12: 0.87.1 <-> 0.86.2 seven times in a day, and
# the VS Code watcher task opened a 0.86.2 watcher at 09:48 because the launcher said so.
# ⇒ write() itself decides, because all five writers go through it (gate, statusline, task,
# resume schedule, resume arm). A copy in the plugin cache that installed_plugins.json does not
# name is SUPERSEDED: it aims the launcher at the installed copy instead of at itself.
# ⚠ It binds only code that has it: a session still running 0.87.1 or older keeps the old write().


def _config_base():
    """Where Claude Code keeps its config: $CLAUDE_CONFIG_DIR when set, else ~/.claude."""
    base = (os.environ.get("CLAUDE_CONFIG_DIR") or "").strip()
    return base or os.path.join(os.path.expanduser("~"), ".claude")


def norm(path):
    """One spelling per directory, so two names for the same copy compare equal."""
    return os.path.normcase(os.path.realpath(path)).replace("\\", "/").rstrip("/")


def installed_copies(base=None, spelling=False):
    """Every installPath Claude Code records for this plugin, user scope first; None if unknown.

    norm()-ed for comparing; with `spelling`, as Claude Code wrote them (forward slashes) - the
    form a launcher records, because norm() lowercases on Windows (WIN review of 0.88.0, W1).

    ⚠ None - not an empty list - for a missing, unreadable or odd-shaped file: the caller then
    keeps the behaviour from before 0.88.0 (fail open), because guessing "superseded" from a file
    we cannot read would freeze the launcher on whatever it holds.
    """
    path = os.path.join(base or _config_base(), "plugins", "installed_plugins.json")
    try:
        with io.open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    plugins = data.get("plugins") if isinstance(data, dict) else None
    if not isinstance(plugins, dict):
        return None
    user, other = [], []
    for key, entries in plugins.items():
        if not (isinstance(key, str) and key.startswith("dispatch-guard@")):
            continue
        for entry in entries if isinstance(entries, list) else []:
            where = entry.get("installPath") if isinstance(entry, dict) else None
            if isinstance(where, str) and where.strip():
                where = where.replace("\\", "/").rstrip("/") if spelling else norm(where)
                (user if entry.get("scope") == "user" else other).append(where)
    return (user + other) or None


def superseded(plugin_dir, base=None):
    """True when `plugin_dir` is a cached copy Claude Code no longer names as installed.

    A development checkout or a --plugin-dir copy (not under <base>/plugins/cache/) is never
    superseded, and neither is anything while installed_plugins.json cannot be read.
    """
    base = base or _config_base()
    installed = installed_copies(base)
    if not installed:
        return False
    me = norm(plugin_dir)
    return me.startswith(norm(os.path.join(base, "plugins", "cache")) + "/") and me not in installed


def installed_target(base=None):
    """The installed copy the launcher should name, or None when none is usable on disk."""
    runner = "run.cmd" if os.name == "nt" else "run.sh"
    # ⛔ Claude Code's own spelling, not norm()'s: on Windows norm() lowercases, and a launcher
    # holding "c:/users/..." made the next installed session write "C:/Users/..." back (a logged
    # SHIM-REPOINTED each way) and made install.py --status, which compares exactly, warn falsely.
    for where in installed_copies(base, spelling=True) or []:
        if os.path.isfile(os.path.join(where, "hooks", runner)):
            return where
    return None


def _log(sdir, message):
    """One line in the state directory's gate log - the copy that never moves (see the gate's log())."""
    try:
        with io.open(os.path.join(sdir, "dispatch_gate.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), message))
    except OSError:
        pass

SH = "run.sh"
CMD = "run.cmd"
# ⚠ The marker is what tells "a shim this plugin wrote" from "a file somebody put here".
# Nothing is ever overwritten without it.
MARK = "dispatch-guard shim - generated, do not edit"

_SH = """#!/bin/sh
# %(mark)s
# Forwards into the installed plugin, whatever version that is today.
#   %(usage)s
DG="%(plugin)s"
if [ ! -f "$DG/hooks/run.sh" ]; then
  # ⛔ The recorded copy is gone - an update moved it and no session has run since. Take the
  # NEWEST installed one rather than failing: a dead watcher task is silent for hours.
  for c in "$HOME"/.claude/plugins/cache/dispatch-guard/dispatch-guard/*/hooks/run.sh; do
    [ -f "$c" ] || continue
    if [ -z "$best" ] || [ "$c" -nt "$best" ]; then best="$c"; fi
  done
  [ -n "$best" ] && DG=$(dirname "$(dirname "$best")")
fi
if [ ! -f "$DG/hooks/run.sh" ]; then
  echo "dispatch-guard: no installed copy found. Reinstall, or run install.py --all." >&2
  exit 0
fi
script="$1"
shift
exec sh "$DG/hooks/run.sh" "$DG/hooks/$script" "$@"
"""

_CMD = """@echo off
setlocal enabledelayedexpansion
rem %(mark)s
rem Forwards into the installed plugin, whatever version that is today.
rem   %(usage)s
set "DG=%(plugin_win)s"
if not exist "%%DG%%\\hooks\\run.cmd" (
  rem The recorded copy is gone. /o-d is newest first, so the first hit is the current one.
  set "CACHE=%%USERPROFILE%%\\.claude\\plugins\\cache\\dispatch-guard\\dispatch-guard"
  if exist "!CACHE!" (
    for /f "delims=" %%%%D in ('dir /b /ad /o-d "!CACHE!"') do (
      if not defined FOUND if exist "!CACHE!\\%%%%D\\hooks\\run.cmd" set "FOUND=!CACHE!\\%%%%D"
    )
  )
  if defined FOUND set "DG=!FOUND!"
)
if not exist "%%DG%%\\hooks\\run.cmd" (
  echo dispatch-guard: no installed copy found. Reinstall, or run install.py --all. 1>&2
  exit /b 0
)
set "SCRIPT=%%~1"
shift
set "REST="
:collect
if "%%~1"=="" goto go
set "REST=!REST! %%1"
shift
goto collect
:go
call "%%DG%%\\hooks\\run.cmd" "%%DG%%\\hooks\\!SCRIPT!"!REST!
"""

USAGE = 'bash "<state>/run.sh" usage.py --statusline'


def paths(sdir):
    return os.path.join(sdir, SH), os.path.join(sdir, CMD)


def recorded(sdir):
    """The plugin directory the shim currently forwards to, or None.

    ⚠ Read out of the FILE rather than remembered, because the question this answers is
    "does the shim on disk point at the copy that is running?" - and only the file knows.
    """
    try:
        with io.open(paths(sdir)[0], encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    if MARK not in text:
        return None
    for line in text.splitlines():
        if line.startswith('DG="') and line.endswith('"'):
            return line[4:-1]
    return None


def write(sdir, plugin_dir=PLUGIN_DIR, who="?", base=None):
    """Write both shims, pointed at `plugin_dir`. Returns (previous, now), or None.

    ⛔ RETURNS None WHEN NOTHING CHANGED, so a caller can report a repair without reporting
    a no-op every session. ⚠ And it refuses to overwrite a file that is not ours - the state
    directory is the user's, and a `run.sh` somebody else put there is not this plugin's to
    replace.

    ⛔ 0.88.0: a SUPERSEDED copy (see superseded()) aims the launcher at the installed copy, not
    at itself; with no usable installed copy on disk it leaves the launcher alone. Every change is
    logged HERE, with `who`, because four of the five writers never logged one (ADR round 1, F1).
    A call that changes nothing logs nothing, so eight stale sessions resuming all day add no lines.
    """
    note = ""
    if superseded(plugin_dir, base):
        target = installed_target(base)
        if not target:
            if norm(recorded(sdir) or plugin_dir) != norm(plugin_dir):
                _log(sdir, "SHIM-KEPT %s (superseded %s by %s; no installed copy on disk)"
                     % (recorded(sdir), plugin_dir, who))
            return None
        note = " (superseded %s)" % plugin_dir.replace("\\", "/").rstrip("/")
        plugin_dir = target
    plugin = plugin_dir.replace("\\", "/").rstrip("/")
    before = recorded(sdir)
    sh_path, cmd_path = paths(sdir)
    for path in (sh_path, cmd_path):
        if os.path.exists(path):
            try:
                with io.open(path, encoding="utf-8") as f:
                    if MARK not in f.read():
                        return None      # somebody else's file; never clobbered
            except OSError:
                return None
    if before == plugin or (before and norm(before) == norm(plugin)):
        return None                       # the same directory, however it is spelled
    fields = {"mark": MARK, "usage": USAGE, "plugin": plugin,
              "plugin_win": plugin.replace("/", "\\")}
    try:
        os.makedirs(sdir, exist_ok=True)
        # ⭐ Newlines pinned per file. A .cmd with LF endings fails on cmd.exe in ways that
        # read as a syntax error in the user's own script, and a .sh with CRLF fails with
        # "bad interpreter: /bin/sh^M". Both are measured classics, neither is obvious.
        with io.open(sh_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(_SH % fields)
        with io.open(cmd_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(_CMD % fields)
        try:
            os.chmod(sh_path, 0o755)
        except OSError:
            pass
    except OSError:
        return None
    _log(sdir, "SHIM-REPOINTED %s -> %s by %s%s" % (before, plugin, who, note))
    return before, plugin


def command(sdir, script, *args):
    """The command line a MESSAGE should name, with no version number in it.

    ⛔ FOR TEXT A SESSION READS, NEVER FOR SOMETHING THE OS RUNS. `bash` is right inside Claude
    Code, which brings its own; anything else must use scheduled() below.
    """
    sh = paths(sdir)[0].replace("\\", "/")
    return 'bash "%s" %s' % (sh, " ".join([script] + list(args)))


def scheduled(sdir, script, *args, headless=False):
    """The command line the OS SCHEDULER runs: nothing may be assumed on PATH but the shell.

    ⛔ command() WAS USED HERE, AND NO SCHEDULED RESUME EVER STARTED. Measured 2026-09-28 on a
    Windows Server 2022 machine: its PATH has `Git\\cmd` and `Git\\mingw64\\bin` but no directory
    holding `bash.exe`, so every task fired on time and failed with 0x80070002 (file not found)
    before resume.py could log a word - eight tasks from 09-22 to 09-28, none of them visible
    anywhere. Claude Code finds its own bash; Task Scheduler and `at` do not.
    ⇒ Windows: run.cmd, which needs only cmd.exe. POSIX: `sh`, which `at` itself runs under.
    ⚠ What run.cmd still needs is a Python on the SCHEDULER's PATH, so resume.py executes this
    exact line once at arm time (launch_probe) instead of trusting it.
    ⭐ `headless` (Windows): wrapped in `conhost.exe --headless`. An "Interactive only" task that
    runs a console program opens a console WINDOW on the user's desktop - measured 2026-09-28 -
    for the whole of a resume that can take hours, and closing it kills the resume. Headless
    conhost runs the same program with no window (measured, build 20348). Older conhost builds
    may not know the flag, so resume.py probes this form first and falls back to the plain one.
    """
    sh_path, cmd_path = paths(sdir)
    rest = " ".join([script] + list(args))
    if os.name == "nt":
        return '%s"%s" %s' % ("conhost.exe --headless " if headless else "",
                               cmd_path.replace("/", "\\"), rest)
    return 'sh "%s" %s' % (sh_path, rest)


def _selftest_superseded(tempfile, shutil):
    """0.88.0: a superseded cached copy aims the launcher at the installed one, and says so.

    ⛔ A FAKE CONFIG BASE, never the live one: run from a cached copy, the live
    installed_plugins.json would make this very copy superseded (ADR round 2, N8).
    """
    base = tempfile.mkdtemp(prefix="dg-shim-base-")
    sdir = tempfile.mkdtemp(prefix="dg-shim-state-")
    dev = tempfile.mkdtemp(prefix="dg-shim-dev-")
    saved = os.environ.get("CLAUDE_CONFIG_DIR")
    try:
        cache = os.path.join(base, "plugins", "cache", "dispatch-guard", "dispatch-guard")
        old, new = os.path.join(cache, "0.0.1"), os.path.join(cache, "0.0.2")
        for d in (old, new):
            os.makedirs(os.path.join(d, "hooks"))
            for runner in ("run.sh", "run.cmd"):
                io.open(os.path.join(d, "hooks", runner), "w").close()
        listing = os.path.join(base, "plugins", "installed_plugins.json")

        def install(where):
            with io.open(listing, "w", encoding="utf-8") as f:
                json.dump({"version": 2, "plugins": {"dispatch-guard@dispatch-guard": [
                    {"scope": "user", "installPath": where, "version": "x"}]}}, f)

        def lines():
            try:
                with io.open(os.path.join(sdir, "dispatch_gate.log"), encoding="utf-8") as f:
                    return f.read().splitlines()
            except OSError:
                return []

        # ⭐ FAIL OPEN: no listing at all is the behaviour from before 0.88.0.
        assert not superseded(old, base), "no installed_plugins.json must mean not superseded"
        install(new)
        assert superseded(old, base), "a cached copy the listing does not name is superseded"
        assert not superseded(new, base), "the installed copy was called superseded"
        assert not superseded(dev, base), "a copy outside the cache was called superseded"

        # ⛔ THE POINT OF THE RELEASE: the stale copy aims the launcher at the INSTALLED copy.
        got = write(sdir, old, who="test", base=base)
        # ⛔ Claude Code's spelling, not norm()'s (W1: norm() lowercases on Windows)
        spelt = new.replace("\\", "/").rstrip("/")
        assert got and got[1] == spelt, "a superseded copy did not aim at the installed: %r" % (got,)
        assert recorded(sdir) == spelt
        assert any("SHIM-REPOINTED" in l and "by test" in l and "(superseded" in l for l in lines()), \
            "the redirect was not logged: %r" % lines()
        # ⭐ A no-op logs nothing (ADR round 2, N7): eight stale sessions resume all day.
        n = len(lines())
        assert write(sdir, old, who="test", base=base) is None and len(lines()) == n, \
            "an unchanged launcher was rewritten or logged"
        # ⭐ the same directory spelt another way is a no-op, not a rewrite (W1)
        assert write(sdir, new.upper() if os.name == "nt" else new, who="test", base=base) is None \
            and len(lines()) == n, "a different spelling of the same copy rewrote the launcher"
        # a development copy still points the launcher at itself (a developer's deliberate act)
        assert write(sdir, dev, who="dev", base=base), "a dev copy no longer repoints"
        assert recorded(sdir) == dev.replace("\\", "/").rstrip("/")

        # ⛔ $CLAUDE_CONFIG_DIR is where Claude Code keeps the listing when it is set.
        os.environ["CLAUDE_CONFIG_DIR"] = base
        assert superseded(old), "CLAUDE_CONFIG_DIR was not honoured"
        if saved is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = saved

        # an installed copy that is not on disk: the launcher is left alone, and that is logged
        install(os.path.join(cache, "0.0.3-gone"))
        assert write(sdir, old, who="test", base=base) is None
        assert recorded(sdir) == dev.replace("\\", "/").rstrip("/"), "the launcher moved anyway"
        assert any("SHIM-KEPT" in l for l in lines()), "the refusal was not logged"

        # ⭐ an unreadable listing fails open too
        with io.open(listing, "w", encoding="utf-8") as f:
            f.write("{not json")
        assert not superseded(old, base), "a garbage listing must mean not superseded"
        print("  superseded copies: aimed at the installed copy, logged, fail open")
    finally:
        if saved is None:
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
        else:
            os.environ["CLAUDE_CONFIG_DIR"] = saved
        for d in (base, sdir, dev):
            shutil.rmtree(d, ignore_errors=True)


def _selftest():
    import shutil
    import subprocess
    import sys
    import tempfile

    tmp = tempfile.mkdtemp(prefix="dg-shim-")
    try:
        assert recorded(tmp) is None, "an empty directory must record nothing"
        got = write(tmp, PLUGIN_DIR)
        assert got == (None, PLUGIN_DIR.replace("\\", "/").rstrip("/")), got
        sh_path, cmd_path = paths(tmp)
        assert os.path.isfile(sh_path) and os.path.isfile(cmd_path)
        assert recorded(tmp) == PLUGIN_DIR.replace("\\", "/").rstrip("/")
        # ⭐ NOTHING CHANGED MEANS None, so a caller can report a repair without announcing a
        # no-op every session.
        assert write(tmp, PLUGIN_DIR) is None, "an unchanged shim must report no change"

        # ⛔ LINE ENDINGS ARE NOT COSMETIC HERE. A .cmd with LF fails on cmd.exe in ways that
        # read as a syntax error in the user's own script; a .sh with CRLF fails with
        # "bad interpreter: /bin/sh^M". Read as BYTES, because text mode hides exactly this.
        sh_bytes = io.open(sh_path, "rb").read()
        cmd_bytes = io.open(cmd_path, "rb").read()
        assert b"\r\n" not in sh_bytes, "run.sh must not carry CRLF"
        assert b"\r\n" in cmd_bytes, "run.cmd must carry CRLF"

        # ⛔ AND IT MUST ACTUALLY FORWARD. Everything above checks a file was written; this
        # is the only line that checks the file WORKS. Measured against the real plugin.
        out = subprocess.run(["bash", sh_path, "usage.py", "--verdict", "--dir", tmp],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=90)
        text = (out.stdout or b"").decode("utf-8", "replace")
        assert "NO-DATA" in text or "GO" in text or "PACE" in text or "STOP" in text, \
            "the shim did not forward: %r / %r" % (text[:200],
                                                   (out.stderr or b"")[:200])

        # ⛔ THE FALLBACK IS THE POINT OF THE WHOLE FILE, so it is executed rather than read.
        # Aim the shim at a directory that does not exist - which is exactly what an update
        # leaves behind - and it must still find an installed copy and run.
        write(tmp, os.path.join(tmp, "gone-0.0.0"))
        cache = os.path.join(os.path.expanduser("~"), ".claude", "plugins", "cache",
                             "dispatch-guard", "dispatch-guard")
        if os.path.isdir(cache) and os.listdir(cache):
            out2 = subprocess.run(["bash", sh_path, "usage.py", "--verdict", "--dir", tmp],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=90)
            t2 = (out2.stdout or b"").decode("utf-8", "replace")
            assert "NO-DATA" in t2 or "GO" in t2 or "PACE" in t2 or "STOP" in t2, \
                "the fallback did not find an installed copy: %r / %r" % (
                    t2[:200], (out2.stderr or b"")[:200])
            print("  fallback: exercised against %s" % cache)
        else:
            # ⛔ SAID OUT LOUD. A check that skips quietly reports the same "OK" as one that
            # ran, and this is the branch that only matters on somebody else's machine.
            print("  ⚠ fallback NOT exercised - no marketplace install at %s" % cache)

        # ⛔ A FILE THIS PLUGIN DID NOT WRITE IS NEVER CLOBBERED. The state directory is the
        # user's. Mutation-checked: without the marker test, this overwrites their file.
        other = tempfile.mkdtemp(prefix="dg-shim-other-")
        with io.open(os.path.join(other, SH), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho somebody else's launcher\n")
        assert write(other, PLUGIN_DIR) is None, "it overwrote a file it did not write"
        with io.open(os.path.join(other, SH), encoding="utf-8") as f:
            assert "somebody else" in f.read(), "the other file was replaced"
        shutil.rmtree(other, ignore_errors=True)

        _selftest_superseded(tempfile, shutil)

        assert "run.sh" in command(tmp, "usage.py", "--verdict")
        assert "usage.py --verdict" in command(tmp, "usage.py", "--verdict")
        # ⛔ THE SCHEDULER'S LINE MUST NOT START WITH `bash` - see scheduled().
        line = scheduled(tmp, "usage.py", "--verdict")
        assert not line.startswith("bash"), line
        assert (CMD if os.name == "nt" else SH) in line and "usage.py --verdict" in line, line
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("shim selftest OK")
    return 0


if __name__ == "__main__":
    import sys
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if "--selftest" in sys.argv[1:]:
        sys.exit(_selftest())
    sys.path.insert(0, HERE)
    import usage
    d = usage.state_dir(sys.argv[1:])
    got = write(d, PLUGIN_DIR, who="cli")
    print("shim: %s" % paths(d)[0])
    print("cmd : %s" % paths(d)[1])
    print("-> %s" % (recorded(d) or "(not written)"))
    print("changed" if got else "already current")
