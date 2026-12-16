#!/usr/bin/env python3
"""0.93.0/0.93.2: claude-mem threshold question - hooks/claude_mem_check.py on a FAKE claude-mem install, and the
first-prompt wiring (ADR Amendment 1).

    python Tools/Debug/test_claude_mem_check.py

ADR Memory/tasks/20261216-020000-claude-mem-threshold-notice/. Never touches the real ~/.claude-mem: HOME, CLAUDE_CONFIG_DIR
and CLAUDE_MEM_DATA_DIR point into scratch.
"""

import json
import os
import stat
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import repo_path, scratch_dir  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import claude_mem_check as C  # noqa: E402

FAILS = []
SECRET = "cm-secret-token-do-not-print"


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def setup(d, installed=True, values=None):
    home, cfg, data, sdir = (os.path.join(d, x) for x in ("home", "cfg", "data", "state"))
    for p in (home, os.path.join(cfg, "plugins"), data, sdir):
        os.makedirs(p, exist_ok=True)
    with open(os.path.join(cfg, "plugins", "installed_plugins.json"), "w") as f:
        json.dump({"plugins": {"claude-mem@market": [{"scope": "user"}]} if installed else {}}, f)
    s = {"CLAUDE_MEM_CLOUD_SYNC_TOKEN": SECRET, "CLAUDE_MEM_PROVIDER": "claude"}
    s.update(values or {})
    path = os.path.join(data, "settings.json")
    with open(path, "w") as f:
        json.dump(s, f)
    os.chmod(path, 0o600)
    # Windows: VS Code's user folder is found through APPDATA, not HOME/USERPROFILE - without faking it the
    # SessionStart wiring below rewrote the REAL %APPDATA%\Code\User\tasks.json to point at this scratch home
    # (measured on Windows, 0.93.0 review). XDG_CONFIG_HOME is the same door on Linux.
    os.environ.update(HOME=home, USERPROFILE=home, APPDATA=os.path.join(home, "AppData", "Roaming"),
                      XDG_CONFIG_HOME=os.path.join(home, ".config"), CLAUDE_CONFIG_DIR=cfg, CLAUDE_MEM_DATA_DIR=data)
    for k in C.KEYS:
        os.environ.pop(k, None)
    return sdir, path


def seen(sdir, sid):
    return os.path.join(sdir, "state", sid + "." + C.SEEN)


def ask(sdir, sid, started=None, now=None):
    """The question's agent text for this session's countable owner prompt ("" = not asked)."""
    return C.prompt_notice(sdir, sid, started, seen(sdir, sid), now=now)[0]


def main():
    saved = {k: os.environ.get(k) for k in ["HOME", "USERPROFILE", "APPDATA", "XDG_CONFIG_HOME", "CLAUDE_CONFIG_DIR",
                                            "CLAUDE_MEM_DATA_DIR", "CLAUDE_CODE_SESSION_ATTENDED"] + list(C.KEYS)}
    os.environ.pop("CLAUDE_CODE_SESSION_ATTENDED", None)
    try:
        with scratch_dir("cmcheck") as top:
            run = os.path.join(top, "run-%d-%d" % (os.getpid(), int(time.time())))

            d = os.path.join(run, "a")
            sdir, path = setup(d, installed=False)
            check(C.status(sdir)[0] == "not-installed" and ask(sdir, "a-1") == "", "not installed -> nothing")

            d = os.path.join(run, "b")
            sdir, path = setup(d)
            st, t = C.status(sdir)
            check(st == "pauses-early" and t["CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR"] == (0.95, "default"),
                  "defaults -> pauses-early (95%)")
            t0 = time.time()
            ctx, screen, line = C.prompt_notice(sdir, "s-one", t0 - 60, seen(sdir, "s-one"), now=t0)
            check("ASK THE OWNER NOW" in ctx and "TEACH the change" in ctx and "--apply" in ctx and path in ctx,
                  "ask: teaches the change, offers --apply, names the file (owner amendment)")
            check("unattended" not in ctx, "A1-7: no 'skip if unattended' clause for the agent - the gate decides")
            check(SECRET not in ctx and SECRET not in screen, "ask: never prints another settings value")
            check("92-95%" in screen and "助理現在會問你" in screen, "A1-5: the question itself on the screen, both languages")
            check(line.startswith("CLAUDE-MEM-ASKED sid=s-one") and "prev=none" in line, "A1-6: the ask is logged")
            check(json.load(open(os.path.join(sdir, C.ASKED)))["sid"] == "s-one", "A1-4: the record names the session")
            check(ask(sdir, "s-one", t0 - 60) == "", "A1-3: never twice in one session")
            check(ask(sdir, "s-two", t0 - 30) == "", "A1-4: a session started before the ask stays silent")
            check(ask(sdir, "s-three", t0 + 5, now=t0 + 10) != "", "A1-4: a session started after the ask asks again")
            check(ask(sdir, "s-four", None, now=t0 + 20) == "", "A1-4: unknown start -> not new")
            check(ask(sdir, "s-five", t0, now=t0 + C.ASK_EVERY + 30) != "", "N5: the 24 h backstop")

            # a 0.93.0 record (plain text, by mtime) on upgrade
            d = os.path.join(run, "legacy")
            sdir, path = setup(d)
            with open(os.path.join(sdir, C.ASKED), "w") as f:
                f.write("2026-12-16 07:33:06")
            old = time.time() - 3600
            os.utime(os.path.join(sdir, C.ASKED), (old, old))
            ctx, screen, line = C.prompt_notice(sdir, "s-up", time.time() - 60, seen(sdir, "s-up"))
            check(ctx != "" and "prev=legacy" in line, "N3: a 0.93.0 record is read by mtime; a newer session asks")

            # many simultaneous first prompts (sessions started together) -> exactly one question
            d = os.path.join(run, "many")
            sdir, path = setup(d)
            together = time.time() - 120
            got, errs = [], []

            def one(i):
                try:
                    got.append(ask(sdir, "m-%02d" % i, together) != "")
                except Exception as exc:          # a prompt that crashes is a failure, not one that kept quiet
                    errs.append(repr(exc))
            ths = [threading.Thread(target=one, args=(i,)) for i in range(12)]
            [t.start() for t in ths]
            [t.join() for t in ths]
            check(sum(got) == 1 and not errs, "12 simultaneous first prompts -> exactly one question (%d), no crash %s"
                  % (sum(got), errs[:1]))

            # P4: claude-mem's own value rule
            sdir, path = setup(os.path.join(run, "b2"))
            for raw, want in (("1", 1.0), ("100", 0.95), ("", 0.95), ("abc", 0.95), ("0.5", 0.5)):
                check(C._effective(raw, 0.95) == want, "P4: %r -> %g" % (raw, want))
            # P3: the environment wins, and --apply refuses then
            os.environ["CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR"] = "0.9"
            rc, msg = C.apply(sdir)
            check(rc == 1 and "environment" in msg and C.choice(sdir) is None, "P3: an environment override -> not applied")
            os.environ.pop("CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR")

            # --apply
            mode_before = stat.S_IMODE(os.stat(path).st_mode)   # Windows keeps only a read-only bit (0o666)
            rc, msg = C.apply(sdir)
            after = json.load(open(path))
            check(rc == 0 and all(after[k] == "1" for k in C.KEYS), "apply: the four keys set to \"1\"")
            check(after["CLAUDE_MEM_CLOUD_SYNC_TOKEN"] == SECRET and after["CLAUDE_MEM_PROVIDER"] == "claude"
                  and "CLAUDE_MEM_QUOTA_THRESHOLD_OVERAGE" not in after, "apply: other keys untouched, overage untouched")
            check(stat.S_IMODE(os.stat(path).st_mode) == mode_before and (os.name == "nt" or mode_before == 0o600),
                  "apply: the file mode (0600; on Windows the read-only bit) kept")
            check(SECRET not in msg, "apply: never prints a settings value")
            check(not [f for f in os.listdir(os.path.dirname(path)) if f != "settings.json"], "apply: no copy of the file left")
            check(C.status(sdir)[0] == "ok" and ask(sdir, "ap-1", time.time()) == "", "after apply: ok, never asked again")
            check(C.apply(sdir)[1].startswith("already answered"), "apply again: no-op")
            # --undo
            rc, msg = C.undo(sdir)
            after = json.load(open(path))
            check(rc == 0 and not any(k in after for k in C.KEYS) and after["CLAUDE_MEM_CLOUD_SYNC_TOKEN"] == SECRET,
                  "undo: the previous (absent) values restored")
            check(ask(sdir, "ap-2", time.time()) == "", "after undo: still never asked again (answered)")

            # --decline
            d = os.path.join(run, "c")
            sdir, path = setup(d)
            check(C.decline(sdir)[0] == 0 and C.choice(sdir)["choice"] == "declined", "decline: recorded")
            check(ask(sdir, "dc-1", time.time()) == "", "after decline: never asked")

            # the owner edits the file themselves -> ok, never asked
            d = os.path.join(run, "e")
            sdir, path = setup(d, values={k: "1" for k in C.KEYS})
            check(C.status(sdir)[0] == "ok" and ask(sdir, "e-1", time.time()) == "", "owner set 1 themselves -> never asked")

            # the switch
            d = os.path.join(run, "f")
            sdir, path = setup(d)
            check(C.prompt_notice(sdir, "f-1", time.time(), seen(sdir, "f-1"), enabled=False)[0] == "", "switch off -> nothing")

            # the gate wiring: UserPromptSubmit asks at the owner's first prompt; SessionStart no longer does
            d = os.path.join(run, "w")
            sdir, path = setup(d)
            os.environ.setdefault("CODEXSWITCH_ROOT", os.path.join(d, "no-codexswitch"))
            from test_guards import load_gate, run_gate
            gate = load_gate(sdir)
            root = os.path.join(d, "repo")
            os.makedirs(root)

            def ctx_of(r):
                return (r.get("hookSpecificOutput") or {}).get("additionalContext", "") if isinstance(r, dict) else ""

            def screen_of(r):
                return (r.get("systemMessage") or "") if isinstance(r, dict) else ""

            def start(sid, **kw):
                return run_gate(gate, dict({"hook_event_name": "SessionStart", "source": "startup", "session_id": sid,
                                            "cwd": root}, **kw))

            def prompt(sid, text="please fix the build", **kw):
                return run_gate(gate, dict({"hook_event_name": "UserPromptSubmit", "session_id": sid, "cwd": root,
                                            "prompt": text}, **kw))
            r = start("w-1")
            check("ASK THE OWNER" not in ctx_of(r) and "claude-mem" not in screen_of(r),
                  "wiring: SessionStart no longer asks (Amendment 1)")
            check(not isinstance(r, str), "wiring: SessionStart output is one JSON object (no stray print)")
            r = prompt("w-1", "<cross-session-message from=\"x\">hi from a peer</cross-session-message>")
            check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-1")),
                  "wiring: a peer's message neither asks nor counts")
            r = prompt("w-1", "<task-notification><task-id>x</task-id></task-notification>")
            check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-1")),
                  "wiring: a task notification neither asks nor counts")
            r = prompt("w-1", "dispatch-guard wake: resume the task")
            check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-1")),
                  "wiring: a gate wake prompt neither asks nor counts")
            r = prompt("w-1", agent_id="sub-1")
            check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-1")),
                  "wiring: a sub-agent's prompt neither asks nor counts")
            r = prompt("w-1")
            check("ASK THE OWNER NOW" in ctx_of(r) and "92-95%" in screen_of(r),
                  "wiring: the owner's first prompt carries the question, to the agent and on the screen")
            r = prompt("w-1", "and the tests too")
            check("ASK THE OWNER" not in ctx_of(r), "wiring: the second prompt of the session does not ask")
            r = start("w-2")
            r = prompt("w-2", "做完再叫我")
            check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-2")),
                  "wiring: an unattended-declared session neither asks nor counts (the gate decides, A1-7)")
            gate.attended = lambda: False
            try:
                start("w-3")
                r = prompt("w-3")
                check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-3")),
                      "wiring: a headless session neither asks nor counts")
            finally:
                gate.attended = lambda: True
            logs = [p for p in (os.path.join(root, ".claude", "dispatch_gate.log"), os.path.join(sdir, "dispatch_gate.log"))
                    if os.path.exists(p)]          # a folder with no repository marker logs to the state dir
            check(any("CLAUDE-MEM-ASKED sid=w-1" in open(p, encoding="utf-8").read() for p in logs),
                  "A1-6: the gate log names the session that was asked")

            # B1: the PACE first-warning prompt and STOP are not counted; the already-warned PACE prompt asks
            real_verdict, real_arm, real_stand = gate.usage.verdict, gate.arm_from_handoff, gate.stand_down_resume
            gate.arm_from_handoff = lambda *a, **k: ""
            gate.stand_down_resume = lambda *a, **k: ""
            try:
                gate.usage.verdict = lambda *a, **k: {"verdict": "STOP", "pct": 97, "text": "STOP (test)",
                                                      "resets_clock": "12:00"}
                time.sleep(0.05)
                start("w-5")
                r = prompt("w-5")
                check("ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-5")),
                      "B1: at STOP the prompt neither asks nor counts")
                gate.usage.verdict = lambda *a, **k: {"verdict": "PACE", "pct": 85, "text": "PACE (test)",
                                                      "resets_clock": "12:00"}
                time.sleep(0.05)
                start("w-4")
                r = prompt("w-4")
                check("PACE at" in ctx_of(r) and "ASK THE OWNER" not in ctx_of(r) and not os.path.exists(seen(sdir, "w-4")),
                      "B1: the PACE first-warning prompt keeps its line first and neither asks nor counts")
                r = prompt("w-4", "next step please")
                check("ASK THE OWNER NOW" in ctx_of(r) and "92-95%" in screen_of(r),
                      "B1: the next (already-warned) PACE prompt asks")
                # MAC review of 0.93.2: with another screen note on the same prompt, the question starts its own line
                gate.usage.verdict = lambda *a, **k: {"verdict": "GO", "pct": 10, "text": "GO (test)"}
                gate.stand_down_resume = lambda *a, **k: " alarm cancelled (test note)."
                time.sleep(0.05)
                start("w-6")
                r = prompt("w-6")
                check("alarm cancelled (test note).\ndispatch-guard: claude-mem" in screen_of(r),
                      "screen: the question starts its own line after another note")
            finally:
                gate.usage.verdict, gate.arm_from_handoff, gate.stand_down_resume = real_verdict, real_arm, real_stand

            # B2: a compaction rewrites the session's start; the mark keeps it silent
            d = os.path.join(run, "g")
            sdir, path = setup(d)
            ts = time.time() - 100
            ask(sdir, "g-1", ts)
            check(ask(sdir, "g-1", time.time() + 5, now=time.time() + 10) == "",
                  "B2: after a compaction (start rewritten) the same session stays silent")
            # ⛔ MUTATION 1: without the per-session mark that session would ask twice
            sdir, path = setup(os.path.join(run, "g2"))
            real_mark = C._mark
            C._mark = lambda p, w: None
            try:
                ask(sdir, "g-2", ts)
                check(ask(sdir, "g-2", time.time() + 5, now=time.time() + 10) != "",
                      "mutation: no per-session mark -> the same session asks twice (the mark is the guard)")
            finally:
                C._mark = real_mark
            # ⛔ MUTATION 2: without the machine record a together-started session would ask
            sdir, path = setup(os.path.join(run, "h"))
            ask(sdir, "h-1", ts)
            check(ask(sdir, "h-2", ts) == "", "together-started session silent (baseline)")
            real_record = C._record
            C._record = lambda s: None
            try:
                check(ask(sdir, "h-3", ts) != "", "mutation: no record -> a together-started session asks (the record is the guard)")
            finally:
                C._record = real_record
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("")
    if FAILS:
        print("test_claude_mem_check: %d FAILED" % len(FAILS))
        return 1
    print("test_claude_mem_check: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
