#!/usr/bin/env python3
"""0.95.0: claude-mem's lost-sign-in repair (hooks/claude_mem_check.py heal()).

ADR Memory/tasks/20261219-083712-claude-mem-keychain-heal/ADR.md. Fake claude-mem data dirs and logs; `security` and
claude-mem's launcher are replaced by recorders, so the real keychain and the real worker are never touched.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _debugpaths import fresh_scratch, repo_path, scratch_dir as _scratch_cm  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import claude_mem_check as C  # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def scratch_dir(name):
    with _scratch_cm(name) as d:
        return d


def stamp(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + ".123"


def fail_line(t, svc="Claude Code-credentials-0a1b2c3d", acct="someone", ec=44, sl=44):
    return ("[%s] [WARN ] [OAUTH ] macOS keychain lookup failed {service=%s, account=%s, exitCode=%s, errorCode=null, "
            "signal=null, stderr=security: SecKeychainSearchCopyNext: The specified item could not be found in the "
            "keychain., searchListExitCode=%s, searchListErrorCode=null}" % (stamp(t), svc, acct, ec, sl))


def ok_line(t):
    return "[%s] [INFO ] [OAUTH ] Injected fresh CLAUDE_CODE_OAUTH_TOKEN at spawn-time {source=keychain}" % stamp(t)


class World:
    def __init__(self, name, worker_start):
        d = scratch_dir(name)
        self.sdir = os.path.join(d, "state")
        self.ddir = os.path.join(d, "claude-mem")
        os.makedirs(os.path.join(self.ddir, "logs"), exist_ok=True)
        os.makedirs(self.sdir, exist_ok=True)
        self.calls, self.sec, self.sec_rc = [], [], 0
        self.set_worker(worker_start)

    def set_worker(self, t):
        with open(os.path.join(self.ddir, "worker.pid"), "w", encoding="utf-8") as f:
            json.dump({"pid": 1, "startedAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))}, f)

    def log(self, *lines, when=None):
        day = time.strftime("%Y-%m-%d", time.localtime(when or time.time()))
        with open(os.path.join(self.ddir, "logs", "claude-mem-%s.log" % day), "a", encoding="utf-8") as f:
            for l in lines:
                f.write(l + "\n")

    def heal(self, now, repair=True):
        def sec(args):
            self.sec.append(args)
            return self.sec_rc

        def run(args):
            self.calls.append(args[-1])
            return 0
        return C.heal(self.sdir, now=now, ddir=self.ddir, security=sec, run=run, exe="/fake/claude-mem", repair=repair)

    def state(self):
        return C._heal_state(self.sdir)


def main():
    fresh_scratch()
    os.environ.pop("DISPATCH_GUARD_CLAUDE_MEM_HEAL", None)     # test_all sets it for every other check
    now = float(int(time.time()))     # logs go to today's file; heal() reads yesterday's and today's
    w = World("basic", now - 3600)
    check(w.heal(now) == "quiet" and not w.calls, "no log -> nothing done")

    w.log(fail_line(now - 60))
    out = w.heal(now)
    check(out.startswith("repaired") and w.calls == ["stop", "start"], "fresh failure, item exists -> stop then start")
    check(w.sec and "-w" not in w.sec[0] and w.sec[0][:2] == ["security", "find-generic-password"],
          "the keychain is asked WITHOUT -w (existence only)")
    check(w.sec[0][3] == "Claude Code-credentials-0a1b2c3d" and w.sec[0][5] == "someone",
          "service and account come from claude-mem's own log line")
    note = C.take_note(w.sdir)
    check("stopped and started again" in note and C.take_note(w.sdir) == "", "the owner is told once")

    w.log(fail_line(now + 10))
    check(w.heal(now + 20) in ("uncured", "spaced") and w.calls == ["stop", "start"],
          "a failure right after the repair counts against it; no second repair within 30 minutes")
    check(w.state().get("uncured") == 1, "one uncured repair recorded")

    # the outcome is the FIRST [OAUTH ] line after the repair: an ok line, logged by the new worker
    w2 = World("healed", now - 3600)
    w2.log(fail_line(now - 60))
    w2.heal(now)
    check(w2.heal(now + 30) == "quiet" and w2.state().get("pending") is True, "no line yet after the repair -> pending")
    w2.set_worker(now + 5)
    w2.log(ok_line(now + 40))
    check(w2.heal(now + 50) == "healed" and w2.state().get("uncured") == 0, "first line after the repair is ok -> healed")

    # B2: two uncured repairs in a row -> stop for good
    w3 = World("stop", now - 3600)
    t = now
    for i in range(2):
        w3.log(fail_line(t - 30))
        w3.heal(t)                                   # repair
        w3.log(fail_line(t + 30))
        w3.heal(t + 40)                              # uncured
        t += 31 * 60
    w3.log(fail_line(t - 30))
    n0 = len(w3.calls)
    check(w3.heal(t) == "stopped" and len(w3.calls) == n0 and w3.state().get("uncured") == 2,
          "after two uncured repairs in a row: no third repair")
    check("連續兩次無效" in C.take_note(w3.sdir), "the owner is told the repair stopped")
    w3.log(ok_line(t + 60))
    w3.heal(t + 70)
    check(w3.state().get("uncured") == 0, "a success claude-mem logs by itself ends the stop")

    # the item really is missing -> no repair, tell /login
    w4 = World("missing", now - 3600)
    w4.sec_rc = 44
    w4.log(fail_line(now - 60))
    check(w4.heal(now) == "missing" and not w4.calls and "/login" in C.take_note(w4.sdir),
          "item really missing -> no repair, the owner is told to /login")

    # N2: only when BOTH exit codes are 44
    w5 = World("n2", now - 3600)
    w5.log(fail_line(now - 60, sl=1))
    check(w5.heal(now) == "quiet" and not w5.calls, "searchListExitCode not 44 -> nothing done")

    # N1: a hook line echoing the words is not claude-mem's own [OAUTH ] line
    w6 = World("n1", now - 3600)
    w6.log("[%s] [INFO ] [HOOK  ] PreToolUse Bash: grep 'macOS keychain lookup failed {service=Claude Code-credentials-"
           "0a1b2c3d, account=x, exitCode=44, searchListExitCode=44}' log" % stamp(now - 60))
    check(w6.heal(now) == "quiet" and not w6.calls, "an echoed hook line never triggers a repair")

    # N3: a failure logged before the current worker started
    w7 = World("n3", now - 30)
    w7.log(fail_line(now - 60))
    check(w7.heal(now) == "quiet" and not w7.calls, "a failure from before the current worker started is ignored")

    # stale failure
    w8 = World("old", now - 7200)
    w8.log(fail_line(now - 16 * 60))
    check(w8.heal(now) == "quiet" and not w8.calls, "a failure older than 15 minutes is not acted on")

    # the switch: tell, never repair
    w9 = World("off", now - 3600)
    w9.log(fail_line(now - 60))
    check(w9.heal(now, repair=False) == "repair-off" and not w9.calls and "claude-mem start" in C.take_note(w9.sdir),
          "claude_mem_heal false -> the owner is told how, nothing is restarted")

    # the gate's fork spacing
    sd = os.path.join(scratch_dir("due"), "state")
    real_inst, real_plat = C.installed, sys.platform
    C.installed = lambda env=None: True
    try:
        sys.platform = "darwin"
        a, b = C.heal_due(sd), C.heal_due(sd)
        check(a and not b, "the gate forks a check at most every 5 minutes")
        sys.platform = "linux"
        os.remove(os.path.join(sd, C.HEAL_SPAWN))
        check(not C.heal_due(sd), "not macOS -> never")
        sys.platform = "darwin"
        check(not os.path.exists(os.path.join(sd, C.HEAL_SPAWN)), "(the spawn mark is clear before the switch case)")
        os.environ["DISPATCH_GUARD_CLAUDE_MEM_HEAL"] = "0"
        with open(os.path.join(sd, C.HEAL_NOTE), "w", encoding="utf-8") as f:
            f.write("a real note")
        check(not C.heal_due(sd) and C.take_note(sd) == "" and os.path.exists(os.path.join(sd, C.HEAL_NOTE)),
              "DISPATCH_GUARD_CLAUDE_MEM_HEAL=0 -> no check, and a pending note is left for the owner")
        os.environ.pop("DISPATCH_GUARD_CLAUDE_MEM_HEAL", None)
        C.installed = lambda env=None: False
        check(not C.heal_due(sd), "claude-mem not installed -> never")
    finally:
        C.installed, sys.platform = real_inst, real_plat

    # the gate keeps ONE state per machine, never its own state directory
    gsrc = open(repo_path("hooks", "dispatch_gate.py"), encoding="utf-8").read()
    fork = gsrc[gsrc.index("def claude_mem_heal_fork("):gsrc.index("def owner_prompt(")]
    check("sdir = claude_mem_check.heal_dir()" in fork and "take_note(claude_mem_check.heal_dir())" in gsrc,
          "the gate forks and reads the note in the machine-wide directory")
    check(C.heal_dir() == os.path.join(os.path.expanduser("~"), ".claude", "dispatch-guard"),
          "the machine-wide directory is ~/.claude/dispatch-guard")

    # the launcher is claude-mem's own, never npx
    src = open(repo_path("hooks", "claude_mem_check.py"), encoding="utf-8").read()
    body = src[src.index("def launcher("):src.index("def item_exists(")]
    check("npx" not in body.replace("Never npx", ""), "the launcher lookup never uses npx")

    print("claude-mem heal %s (%d failed)" % ("OK" if not FAILS else "FAILED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
