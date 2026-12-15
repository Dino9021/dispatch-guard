#!/usr/bin/env python3
"""0.93.0: claude-mem threshold notice - hooks/claude_mem_check.py on a FAKE claude-mem install, and the SessionStart wiring.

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


def main():
    saved = {k: os.environ.get(k) for k in ["HOME", "USERPROFILE", "APPDATA", "XDG_CONFIG_HOME", "CLAUDE_CONFIG_DIR",
                                            "CLAUDE_MEM_DATA_DIR"] + list(C.KEYS)}
    try:
        with scratch_dir("cmcheck") as top:
            run = os.path.join(top, "run-%d-%d" % (os.getpid(), int(time.time())))

            d = os.path.join(run, "a")
            sdir, path = setup(d, installed=False)
            check(C.status(sdir)[0] == "not-installed" and C.notice(sdir) == ("", ""), "not installed -> nothing")

            d = os.path.join(run, "b")
            sdir, path = setup(d)
            st, t = C.status(sdir)
            check(st == "pauses-early" and t["CLAUDE_MEM_QUOTA_THRESHOLD_FIVE_HOUR"] == (0.95, "default"),
                  "defaults -> pauses-early (95%)")
            ctx, screen = C.notice(sdir)
            check("ASK THE OWNER ONCE" in ctx and "TEACH the change" in ctx and "--apply" in ctx and path in ctx,
                  "notice: teaches the change, offers --apply, names the file (owner amendment)")
            check(SECRET not in ctx and SECRET not in screen, "notice: never prints another settings value")
            check(screen and "ask once" in screen, "notice: one screen line")
            check(C.notice(sdir) == ("", ""), "notice: not again within 24 h")
            old = time.time() - C.ASK_EVERY - 5
            os.utime(os.path.join(sdir, C.ASKED), (old, old))
            check(C.notice(sdir)[0] != "", "notice: again after 24 h while unanswered")

            # many simultaneous starts -> exactly one reminder (R2-5)
            os.utime(os.path.join(sdir, C.ASKED), (old, old))
            got, errs = [], []

            def one():
                try:
                    got.append(C.notice(sdir)[0] != "")
                except Exception as exc:          # a start that crashes is a failure, not a start that kept quiet
                    errs.append(repr(exc))
            ths = [threading.Thread(target=one) for _ in range(12)]
            [t.start() for t in ths]
            [t.join() for t in ths]
            check(sum(got) == 1 and not errs, "notice: 12 simultaneous starts -> exactly one reminder (%d), no crash %s"
                  % (sum(got), errs[:1]))

            # P4: claude-mem's own value rule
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
            check(C.status(sdir)[0] == "ok" and C.notice(sdir) == ("", ""), "after apply: ok, never asked again")
            check(C.apply(sdir)[1].startswith("already answered"), "apply again: no-op")
            # --undo
            rc, msg = C.undo(sdir)
            after = json.load(open(path))
            check(rc == 0 and not any(k in after for k in C.KEYS) and after["CLAUDE_MEM_CLOUD_SYNC_TOKEN"] == SECRET,
                  "undo: the previous (absent) values restored")
            check(C.notice(sdir) == ("", ""), "after undo: still never asked again (answered)")

            # --decline
            d = os.path.join(run, "c")
            sdir, path = setup(d)
            check(C.decline(sdir)[0] == 0 and C.choice(sdir)["choice"] == "declined", "decline: recorded")
            os.utime(os.path.join(sdir, C.CHOICE), None)
            check(C.notice(sdir) == ("", ""), "after decline: never asked")

            # the owner edits the file themselves -> ok, never asked
            d = os.path.join(run, "e")
            sdir, path = setup(d, values={k: "1" for k in C.KEYS})
            check(C.status(sdir)[0] == "ok" and C.notice(sdir) == ("", ""), "owner set 1 themselves -> never asked")

            # the switch
            d = os.path.join(run, "f")
            sdir, path = setup(d)
            check(C.notice(sdir, enabled=False) == ("", ""), "switch off -> nothing")

            # the SessionStart wiring: an attended start gets the question and a screen line; a sub-agent does not
            d = os.path.join(run, "w")
            sdir, path = setup(d)
            os.environ.setdefault("CODEXSWITCH_ROOT", os.path.join(d, "no-codexswitch"))
            from test_guards import load_gate, run_gate
            gate = load_gate(sdir)
            gate.attended = lambda: True
            root = os.path.join(d, "repo")
            os.makedirs(root)
            r = run_gate(gate, {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s-w", "cwd": root})
            ctx = (r.get("hookSpecificOutput") or {}).get("additionalContext", "") if isinstance(r, dict) else ""
            check("ASK THE OWNER ONCE" in ctx and "claude-mem pauses" in (r.get("systemMessage") or ""),
                  "wiring: an attended SessionStart carries the question and a screen line")
            os.remove(os.path.join(sdir, C.ASKED))
            r = run_gate(gate, {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s-w2", "cwd": root,
                                "agent_id": "sub"})
            ctx = (r.get("hookSpecificOutput") or {}).get("additionalContext", "") if isinstance(r, dict) else ""
            check("ASK THE OWNER ONCE" not in ctx, "wiring: a sub-agent start is never asked")

            # ⛔ MUTATION: without the choice check the answered machine would be asked again
            d = os.path.join(run, "g")
            sdir, path = setup(d)
            C.decline(sdir)
            real = C.status

            def no_choice(s, p=None, e=None):
                st, t = real(s, p, e)
                return ("pauses-early" if st == "answered" else st), t
            C.status = no_choice
            try:
                check(C.notice(sdir)[0] != "", "mutation: dropping the choice check asks again (the guard is real)")
            finally:
                C.status = real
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
