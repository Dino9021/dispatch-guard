#!/usr/bin/env python3
"""0.98.0: a pkill/killall that would hit VS Code, or with options after the pattern (guard_process_kill).

ADR Memory/tasks/20261225-140426-pkill-guard/ADR.md. ⛔ Nothing here signals a process or runs pkill/killall: `pgrep` and
`ps` are replaced by a FAKE process table, and a check at the end proves the module never started anything else.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import fresh_scratch, repo_path, scratch_dir  # noqa: E402
from test_guards import (bash, decision, fixture_repo, load_gate, project_cfg, reason,  # noqa: E402
                         run_gate, stamp_session, statelog)

sys.path.insert(0, repo_path("hooks"))
import process_kill as P  # noqa: E402

FAILS = []
APP = "/Applications/Visual Studio Code.app/Contents/"
HELPER = APP + "Frameworks/Code Helper (Renderer).app/Contents/MacOS/Code Helper (Renderer)"
# pid: (uid, tty, executable, full command line, is an ancestor of the tool call)
TABLE = {
    100: ("501", "??", APP + "MacOS/Code", APP + "MacOS/Code", True),
    101: ("501", "??", HELPER, HELPER + " --type=renderer --user-data-dir=/Users/me/Code -n 501", False),
    102: ("501", "??", "/Users/me/.vscode/extensions/anthropic.claude-code-2/native-binary/claude", "claude --resume", False),
    200: ("501", "ttys003", "/bin/cat", "cat", False),
    201: ("501", "??", "/opt/homebrew/bin/node", "node server.js --port 9000", False),
    202: ("0", "??", "/usr/sbin/cupsd", "cupsd -l", False),
}
ASKED = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def fake_run(argv, timeout, cwd=None):
    """pgrep's macOS behaviour over TABLE, as far as these cases use it, and `ps`."""
    ASKED.append(list(argv))
    prog = os.path.basename(argv[0])
    if prog == "ps":
        return 0, "".join("%5d %5s %-8s %s\n" % (pid, r[0], r[1], r[2]) for pid, r in TABLE.items())
    assert prog == "pgrep", argv
    flags, uid, pats, i = set(), None, [], 1
    while i < len(argv):
        a = argv[i]
        i += 1
        if a == "--":
            pats = argv[i:]
            break
        if a in ("-u", "-U"):
            uid = argv[i]
            i += 1
        elif re.match(r"^-[afinovx]+$", a):
            flags |= set(a[1:])
        else:
            return 2, ""
    if not pats and uid is None:
        return 2, ""
    got = []
    for pid, (owner, _tty, exe, line, ancestor) in TABLE.items():
        text = line if "f" in flags else os.path.basename(exe)
        match = re.fullmatch if "x" in flags else re.search
        hit = (not pats or any(match(x, text, re.I if "i" in flags else 0) for x in pats)) and uid in (None, owner)
        if hit and (not ancestor or "a" in flags):
            got.append(pid)
    got = got[-1:] if "n" in flags else got
    return (0 if got else 1), "".join("%d\n" % x for x in got)


INCIDENT = "pkill -f 'cat$' -u $(id -u) -n"

ORDER = (
    INCIDENT,
    "pkill cat -9", "pkill -f server.js -u 501", "killall node -9", "sudo pkill -f x -n", "pkill -f x -- -y",
    "cd /tmp && pkill -f 'x' -n", "for p in a b; do pkill -f $p x -n; done", "pkill -f \"$PATTERN\" -n",
    "sleep 1 & pkill -f x -n", "x=$(pkill -f x -n)", "stop() { pkill -f x -n; }; stop", "echo `pkill -f x -n`",
    "bash <<EOF\npkill -f x -n\nEOF",
)
VSCODE = (
    "pkill -f 'Code Helper'", "pkill -9 -f renderer", "pkill -HUP -f renderer", "pkill -hup -f renderer",
    "pkill -USR1 -f renderer", "pkill -sigkill -f renderer", "pkill -fi RENDERER", "pkill -f -- '--type='",
    "pkill -u $(id -u)", "pkill -u \"$UID\" -f .", "P='type=render'; pkill -f \"$P\"", "export P=render; pkill -f $P",
    "pkill \\\n  -f \\\n  renderer", "sudo -n pkill -f renderer", "sudo -u root pkill -f renderer", "env -i pkill -f renderer",
    "timeout -s KILL 5 pkill -f renderer", "2>/dev/null pkill -f renderer", "\\pkill -f renderer", "/usr/bin/pkill -f renderer",
    "nohup pkill -f renderer", "# don't wait\npkill -f renderer", "true # don't\npkill -f renderer",
    "cat <<< word\npkill -f renderer", "if pkill -f renderer; then echo x; fi", "case x in x) pkill -f renderer;; esac",
    "pkill claude", "pkill -$SIG -f renderer", "pkill -f renderer 2>&1 | tail -1", "pkill -f 'renderer|cat$'",
    "killall Code", "killall 'Code Helper (Renderer)'", "killall -9 claude", "killall -m 'C.de'", "killall -u 501",
    "killall -c Code -u 501",
    "(sleep 5; pkill -x Code) &", "nohup pkill -x Code",
)
FINE = (
    "pkill -n -u $(id -u) -f 'cat$'", "pkill -f server.js", "pkill -9 -f 'server.js --port 9000'", "pkill cat",
    "pkill -f server.js  # clear the -x leftovers", "pkill \\\n  -f \\\n  server.js", "pkill -f server.js > /tmp/x 2>&1",
    "pkill -x Code",                                # in the foreground pkill skips its own ancestors
    "pkill -f -- 'server.js' '--port 9000'",         # after `--` a dash word is a pattern on every system
    "pkill -0 -f renderer", "killall -0 Code", "killall -s Code", "killall -d Code", "killall -l", "killall", "killall node",
    "killall -t ttys003", "killall -u root", "pkill -f nothing-like-this",
    "grep -n pkill notes.md", "ssh host \"pkill -f Code -n\"", "adb shell pkill -f renderer -n", "echo 'pkill -f Code -n'",
    "man pkill", "command -v pkill", "which killall -a", "pgrep -fl renderer", "kill 200",
    "cat > x.md <<'EOF'\npkill -f Code -n\nEOF\necho done", "git log --grep=pkill -n 3",
)
NOT_ASKED = (
    "pkill -f \"$PATTERN\"", "pkill $OPTS renderer", "pkill -u \"$(cat uid)\" -f renderer", "pkill -g 0 renderer",
    "p=x; for p in Code node; do pkill -f \"$p\"; done", "pkill -f \"$(cat /tmp/pattern)\"", "pkill --bogus renderer",
    "killall \"$NAME\"", "P=$(date); pkill -f \"$P\"", "pkill",
)


def verdict(cmd):
    log = []
    import cmd_guards
    msg = P.judge(cmd, cmd_guards._heredoc_runs_shell(cmd), None, log.append)
    return ("order" if "AFTER the pattern" in (msg or "") else "vscode" if msg else
            "not-asked" if any("not-asked" in x for x in log) else "fine"), log


def t_table():
    for want, cmds in (("order", ORDER), ("vscode", VSCODE), ("fine", FINE), ("not-asked", NOT_ASKED)):
        for cmd in cmds:
            got, log = verdict(cmd)
            check(got == want, "%-9s %r%s" % (want, cmd, "" if got == want else "  <- got %s %s" % (got, log)))
    msg = P.judge(INCIDENT, False, None)
    check("pgrep -fl" in msg and "kill <PID>" in msg and "`-u`" in msg, "D5: the refusal names the word and the way on")
    check("guard_process_kill" not in msg, "D5: the refusal does not name its switch")


def t_question():
    del ASKED[:]
    verdict("pkill -9 -l -I -fu 501 'a b'")
    check(ASKED[0][1:] == ["-u", "501", "-f", "--", "a b"], "D3: pgrep is asked without signal, -l, -I: %s" % ASKED[0][1:])
    check(any("own group" in x for x in verdict("pkill -g 0 renderer")[1]), "N7: `-g 0` is not asked, and the log says why")
    del ASKED[:]
    verdict("(pkill -f zz) &")
    check("-a" in ASKED[0], "N1: in the background the ancestors are asked about too")
    P.PLATFORM = "linux"
    try:
        del ASKED[:]
        got, _ = verdict("pkill --euid 1000 --full zz")
        check(got != "order" and ASKED[0][1:] == ["--euid", "1000", "--full", "--", "zz"], "N6: a long option takes its value")
        got, _ = verdict("killall -s KILL Code")
        check(got == "vscode", "F6: `killall -s` sends a signal on Linux: %s" % got)
        check(P.is_vscode("/usr/share/code/code") and P.is_vscode("/home/u/.vscode-server/bin/abc/node"),
              "D3/N13: VS Code and its remote server on Linux")
    finally:
        P.PLATFORM = "darwin"
    check(not P.is_vscode("/opt/homebrew/bin/node") and not P.is_vscode("/Users/me/code"), "D3: node, a program named code: no")

    def slow(argv, timeout, cwd=None):
        raise P.subprocess.TimeoutExpired(argv, timeout)

    P._run = lambda argv, timeout, cwd=None: (1, "")
    try:                                                # Git for Windows has a `ps` without these options
        check(verdict("killall Code")[0] == "not-asked", "D6: a `ps` that refuses the question is not an answer")
    finally:
        P._run = fake_run
    P._run = slow
    try:
        check(verdict("pkill -f renderer")[0] == "not-asked", "D6: a question that times out -> allowed, logged")
        check(verdict(INCIDENT)[0] == "order", "D6: ... and the order rule needs no question")
    finally:
        P._run = fake_run


def t_gate():
    with scratch_dir("pk-state") as sdir, scratch_dir("pk-repo") as root:
        fixture_repo(root)
        gate = load_gate(sdir)
        import cmd_guards

        def call(cmd, sid="a", stamped=True, tool="Bash"):
            if stamped:
                stamp_session(gate, sdir, sid)
            return run_gate(gate, bash(root, cmd, sid=sid, tool=tool))

        r = call(INCIDENT)
        check(decision(r) == "deny" and "AFTER the pattern" in reason(r), "gate: the incident's exact command is refused")
        r = call("pkill -f renderer")
        check(decision(r) == "deny" and "VS Code" in reason(r), "gate: a pkill that hits VS Code is refused")
        check(decision(call("cd sub && pkill -f renderer")) == "deny", "gate: judged before the relative-cd warning")
        check(decision(call("pkill `\n -f server.js", tool="PowerShell")) is None, "gate: PowerShell line continuation")
        for cmd in ("gh pr create --body @'\nfix: don't kill\n\npkill -f x -n\n'@", "$t = @\"\nsay \"hi\n\npkill -f x -n\n\"@\nsc a.md $t",
                    "<#\npkill -f x -n\n#>\nGet-Date", "$d = \"C:\\a\\\"\nWrite-Output \"b\npkill -f x -n\n\""):
            check(decision(call(cmd, tool="PowerShell")) is None, "gate: PowerShell text that only mentions it: %r" % cmd)
        check(decision(call("$t = @'\ndon't\n'@\r\npkill -f x -n", tool="PowerShell")) == "deny",
              "gate: a real pkill after a PowerShell here-string is still refused")
        check(decision(call("pkill -n -u $(id -u) -f 'cat$'")) is None, "gate: the same intent in the right order passes")
        log = statelog(sdir)
        check("CMD-DENY(guard_process_kill)" in log and "PROCESS-KILL order late=-u" in log
              and "PROCESS-KILL vscode hits=" in log, "N12: reason, words and hits are logged")
        check(decision(call(INCIDENT, sid="old", stamped=False)) is None, "an unstamped session is advisory only")
        with project_cfg(root, guard_process_kill=False):
            check(decision(call(INCIDENT)) is None, "switch off: allowed")
        check("CMD-DISABLED(guard_process_kill)" in statelog(sdir), "switch off: logged as disabled")
        # ⛔ MUTATION: without the guard row the incident passes.
        saved = cmd_guards.GUARDS
        cmd_guards.GUARDS = tuple(g for g in saved if g[0] != "guard_process_kill")
        try:
            check(decision(call(INCIDENT)) is None, "mutation: no guard row -> not refused")
        finally:
            cmd_guards.GUARDS = saved
        check(decision(call(INCIDENT)) == "deny", "mutation control: with the row -> refused")
        keys = [g[0] for g in cmd_guards.GUARDS]
        check(keys.index("guard_process_kill") < keys.index("guard_claude_mem_restart"),
              "D6: judged before the claude-mem row registers anything")


def main():
    for stream in (sys.stdout, sys.stderr):             # run by hand on a legacy Windows console
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    fresh_scratch()
    saved = P._run, P.PLATFORM, P.shutil.which, P._builtin_vars, P._known_substitution
    P._run, P.PLATFORM = fake_run, "darwin"
    P.shutil.which = lambda name, *a, **k: "/usr/bin/" + name if name == "pgrep" else saved[2](name, *a, **k)
    # Windows has no getuid: pin the values the cases use, so the same table is checked on every machine.
    P._builtin_vars = lambda: {"UID": "501", "EUID": "501", "USER": "me", "HOME": "/Users/me"}
    P._known_substitution = lambda inner: "501" if inner.strip() == "id -u" else None
    P._uid = lambda user: user if user.isdigit() else {"root": "0", "me": "501"}.get(user)
    try:
        t_table()
        t_question()
        t_gate()
    finally:
        P._run, P.PLATFORM, P.shutil.which, P._builtin_vars, P._known_substitution = saved
    ran = {os.path.basename(a[0]) for a in ASKED}
    check(ran <= {"pgrep", "ps"}, "⛔ only pgrep and ps are ever started: %s" % sorted(ran))
    with open(P.__file__, encoding="utf-8") as f:
        check(len(re.findall(r"subprocess\.(?:run|Popen|call)|os\.(?:kill|system|popen)", f.read())) == 1,
              "⛔ the module starts programs in one place and never signals")
    print()
    print("%d failure(s)" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
