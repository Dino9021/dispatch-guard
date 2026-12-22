#!/usr/bin/env python3
"""0.96.0: one claude-mem restart at a time per machine (guard_claude_mem_restart + the heal's claim).

ADR Memory/tasks/20261222-213623-claude-mem-restart-lock/ADR.md. The registration folder is redirected into scratch
with DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR (ADR D9), so the machine's real ~/.claude/dispatch-guard/claude-mem-restart.json
is never read or written. Every gate case goes through main().
"""

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import fresh_scratch, repo_path, scratch_dir  # noqa: E402
from test_guards import (bash, decision, fixture_repo, load_gate, project_cfg, reason,  # noqa: E402
                         run_gate, stamp_session, statelog)

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def t_matcher():
    sys.path.insert(0, repo_path("hooks"))
    import cmd_guards as G
    hits = {
        "npx claude-mem restart": "restart",
        "npx claude-mem restart; npx claude-mem status": "restart",
        "npx -y claude-mem@latest restart": "restart",
        "npx claude-mem@17.17.0 stop && npx claude-mem start": "stop",
        "claude-mem stop": "stop",
        "/Users/x/.local/bin/claude-mem restart": "restart",
        "\"/Users/x y/.local/bin/claude-mem\" stop": "stop",
        "bunx claude-mem restart": "restart",
        "npm exec claude-mem -- restart": "restart",
        "bun ~/.claude/plugins/cache/thedotmack/claude-mem/17.17.0/scripts/worker-service.cjs restart": "restart",
        "node /p/claude-mem/17.17.0/scripts/claude-mem-launcher.cjs stop": "stop",
        "cd ~ && npx claude-mem restart 2>&1 | tail -3": "restart",
        "& npx claude-mem stop": "stop",
        "& 'C:\\Users\\x y\\npm\\claude-mem.cmd' restart": "restart",
        "C:\\Users\\x\\npm\\claude-mem.cmd restart": "restart",
        "node C:\\Users\\x\\.claude\\claude-mem\\scripts\\worker-service.cjs restart": "restart",
        "/Users/x\\ y/bin/claude-mem restart": "restart",
    }
    misses = (
        "npx claude-mem start", "npx claude-mem status", "npx claude-mem doctor", "claude-mem --help",
        "ls ~/.claude/plugins/cache/thedotmack/claude-mem/17.17.0/scripts", "git restart",
        "grep -n restart ~/.claude-mem/logs/claude-mem-2026-12-22.log", "npx claude-memx restart",
        "Select-String 'claude-mem restart' C:\\x\\log.txt", "Get-Content C:\\x\\claude-mem restart",
        "echo stop", "systemctl restart nginx", "claude-mem-restart.json",
    )
    for cmd, want in hits.items():
        check(G.claude_mem_lifecycle(cmd) == want, "D1 matches %r -> %s" % (cmd, want))
    for cmd in misses:
        check(G.claude_mem_lifecycle(cmd) is None, "D1 does not match %r" % cmd)


def t_claim(d):
    sys.path.insert(0, repo_path("hooks"))
    import claude_mem_check as C
    now = 1_800_000_000.0
    p = os.path.join(d, C.RESTART_FILE)
    got, rec = C.restart_claim(d, "s1", "restart", "agent", now=now)
    check(got == "claimed" and os.path.isfile(p), "D2: the first claim creates the file")
    with open(p, encoding="utf-8") as f:
        rec = json.load(f)
    check(rec.get("session") == "s1" and rec.get("what") == "restart" and rec.get("by") == "agent"
          and abs(rec.get("at") - now) < 1, "D2: the record holds session, what, by, at")
    got, rec = C.restart_claim(d, "s2", "restart", "agent", now=now + 10)
    check(got == "held" and rec.get("session") == "s1", "D3: another session inside the window is held off")
    got, _ = C.restart_claim(d, "s1", "stop", "agent", now=now + 20)
    check(got == "own", "D3: the registering session itself is never held off")
    got, rec = C.restart_claim(d, "s2", "restart", "agent", now=now + C.RESTART_WINDOW + 1)
    check(got == "claimed", "D2: after the window another session may claim")
    with open(p, encoding="utf-8") as f:
        check(json.load(f).get("session") == "s2", "D2: ... and the file now names it")
    with open(p, "w", encoding="utf-8") as f:
        f.write("{garbled")
    got, _ = C.restart_claim(d, "s3", "restart", "agent", now=now + 1000)
    check(got == "claimed", "D3: unreadable content counts as absent")
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"at": now + 99999, "session": "s9"}, f)
    got, _ = C.restart_claim(d, "s4", "restart", "agent", now=now + 2000)
    check(got == "claimed", "D3: a time in the future counts as absent")
    # WIN review of 0.96.0: three ways two simultaneous sessions both got through.
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"at": now + 0.005, "session": "s1"}, f)
    got, rec = C.restart_claim(d, "s2", "restart", "agent", now=now)
    check(got == "held" and rec.get("session") == "s1", "race: a record published 5 ms after our clock read is fresh")
    real, calls = os.remove, []

    def stale():
        calls.clear()
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"at": now - 9999, "session": "old"}, f)

    def busy_once(path, *a, **k):
        if path == p and not calls:
            calls.append(1)
            raise PermissionError(13, "in use", path)
        return real(path, *a, **k)

    def overtaken(path, *a, **k):
        real(path, *a, **k)
        if path == p and not calls:
            calls.append(1)
            C._publish(d, {"at": now, "session": "fast"})

    try:
        stale()
        os.remove = busy_once
        got, _ = C.restart_claim(d, "s2", "restart", "agent", now=now)
        check(got == "claimed" and calls, "race: a stale record in use (NTFS) is retried, not failed open")
        stale()
        os.remove = overtaken
        got, rec = C.restart_claim(d, "s2", "restart", "agent", now=now)
        check(got == "held" and rec.get("session") == "fast", "race: overtaken while replacing a stale record -> held")
    finally:
        os.remove = real
    nod = os.path.join(d, "no-such", "deeper")
    with open(os.path.join(d, "no-such"), "w") as f:
        f.write("a file where the folder should be")
    got, _ = C.restart_claim(nod, "s5", "restart", "agent", now=now)
    check(got == "error", "D6: a folder that cannot be made -> error (the caller fails open)")


def t_gate(d):
    with scratch_dir("cmr-state") as sdir, scratch_dir("cmr-repo") as root, scratch_dir("cmr-reg") as reg:
        fixture_repo(root)
        gate = load_gate(sdir)
        import claude_mem_check as C
        import cmd_guards
        saved_env = os.environ.get("DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR")
        os.environ["DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR"] = reg
        regfile = os.path.join(reg, C.RESTART_FILE)
        try:
            def call(cmd, sid, agent=None):
                stamp_session(gate, sdir, sid)
                p = bash(root, cmd, sid=sid)
                if agent:
                    p["agent_id"] = agent
                return run_gate(gate, p)

            check(decision(call("npx claude-mem status", "a")) is None, "status: not refused, nothing registered")
            check(not os.path.exists(regfile), "status: no registration written")
            check(decision(call("npx claude-mem restart; npx claude-mem status", "a")) is None,
                  "first restart: allowed")
            check(os.path.isfile(regfile), "first restart: registered")
            r = call("npx claude-mem restart", "b")
            check(decision(r) == "deny", "a second session's restart inside 5 minutes: refused")
            check("already" in reason(r) and "claude-mem status" in reason(r) and "/login" in reason(r),
                  "D4: the refusal says someone is on it, how to check, and the /login case")
            check("CMD-DENY(guard_claude_mem_restart)" in statelog(sdir), "D6: the refusal is logged")
            check(decision(call("npx claude-mem stop", "b")) == "deny", "D1: stop from another session: refused")
            check(decision(call("npx claude-mem start", "b")) is None, "F3: start is never refused")
            check(decision(call("npx claude-mem restart", "a")) is None, "D3: the registering session again: allowed")
            check(decision(call("npx claude-mem restart", "a", agent="sub-1")) is None,
                  "D3: its sub-agent (same session id): allowed")
            with project_cfg(root, guard_claude_mem_restart=False):
                check(decision(call("npx claude-mem restart", "c")) is None, "switch off: allowed")
            check("CMD-DISABLED(guard_claude_mem_restart)" in statelog(sdir), "switch off: logged as disabled")
            with open(regfile, encoding="utf-8") as f:
                check(json.load(f).get("session") == "a", "switch off: a refused-or-disabled call registers nothing")
            # The window ends: age the file.
            with open(regfile, encoding="utf-8") as f:
                rec = json.load(f)
            rec["at"] = time.time() - C.RESTART_WINDOW - 5
            with open(regfile, "w", encoding="utf-8") as f:
                json.dump(rec, f)
            check(decision(call("npx claude-mem restart", "b")) is None, "after 5 minutes: another session may restart")
            with open(regfile, encoding="utf-8") as f:
                check(json.load(f).get("session") == "b", "after 5 minutes: the file names the new session")
            # Fail open: a registration folder that cannot be written.
            os.environ["DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR"] = os.path.join(regfile, "not-a-dir")
            check(decision(call("npx claude-mem restart", "e")) is None, "D6: unwritable registration -> allowed")
            check("CLAUDE-MEM-RESTART" in statelog(sdir), "D6: ... and logged")
            os.environ["DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR"] = reg
            # ⛔ MUTATION: without the guard row the second session is not refused.
            saved = cmd_guards.GUARDS
            cmd_guards.GUARDS = tuple(g for g in saved if g[0] != "guard_claude_mem_restart")
            try:
                check(decision(call("npx claude-mem restart", "f")) is None, "mutation: no guard row -> not refused")
            finally:
                cmd_guards.GUARDS = saved
            check(decision(call("npx claude-mem restart", "f")) == "deny", "mutation control: with the row -> refused")
        finally:
            if saved_env is None:
                os.environ.pop("DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR", None)
            else:
                os.environ["DISPATCH_GUARD_CLAUDE_MEM_RESTART_DIR"] = saved_env


def t_heal(d):
    """D5: the keychain repair claims the same registration and stands aside while another session holds it."""
    sys.path.insert(0, HERE)
    import test_claude_mem_heal as H
    import claude_mem_check as C
    now = time.time()
    w = H.World("cmr-heal", worker_start=now - 3600)
    w.log(H.fail_line(now - 60))
    # Another session registered a restart 30 s ago.
    with open(os.path.join(w.sdir, C.RESTART_FILE), "w", encoding="utf-8") as f:
        json.dump({"at": now - 30, "session": "someone-else", "what": "restart", "by": "agent"}, f)
    out = w.heal(now)
    check(out == "deferred" and w.calls == [], "D5: heal stands aside while another session's restart is fresh (%s)" % out)
    check(not w.state().get("repairs"), "D5: ... and counts no repair")
    out = w.heal(now + C.RESTART_WINDOW + 1)
    check(out.startswith("repaired") and w.calls == ["stop", "start"], "D5: after the window the heal repairs")
    with open(os.path.join(w.sdir, C.RESTART_FILE), encoding="utf-8") as f:
        rec = json.load(f)
    check(rec.get("by") == "heal" and rec.get("session") == C.HEAL_SESSION, "D5: the heal registered itself")


def main():
    fresh_scratch()
    t_matcher()
    with scratch_dir("cmr-claim") as d:
        t_claim(d)
    with scratch_dir("cmr-gate") as d:
        t_gate(d)
    with scratch_dir("cmr-heal-root") as d:
        t_heal(d)
    print()
    print("%d failure(s)" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
