#!/usr/bin/env python3
"""Naming a cowork session after its role (0.77.0, hooks/role_title.py).

    python Tools/Debug/test_role_title.py

ADR: Memory/tasks/20261111-213912-auto-role-identity/ADR.md (rev 4). Cases: off without both keys; role
found by session id; title returned only when it differs; SessionStart only on resume; ambiguity;
D5 line; bad names; collision guard (live vs dead holder, unreadable registry); headless; and one end
to end run of the hook as Claude Code runs it.
⚠ Uses fixture directories and a fixture registry only; never ~/.claude.
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _debugpaths import fresh_scratch, repo_path, scratch_dir  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import role_title as rt  # noqa: E402

SID = "11111111-2222-3333-4444-555555555555"
CFG = {"cowork_checkin_dir": "Memory/checkin", "cowork_name_format": "Game-{role}"}
DEAD_PID = 999999


def repo_with(d, files):
    cdir = os.path.join(d, "Memory", "checkin")
    os.makedirs(cdir, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(cdir, name), "w", encoding="utf-8") as f:
            f.write(text)
    return d


def registry(d, entries):
    reg = os.path.join(d, "cfg")
    os.makedirs(os.path.join(reg, "sessions"), exist_ok=True)
    for i, e in enumerate(entries):
        with open(os.path.join(reg, "sessions", "%d.json" % i), "w", encoding="utf-8") as f:
            json.dump(e, f)
    return reg


def ups(title=None, sid=SID):
    p = {"hook_event_name": "UserPromptSubmit", "session_id": sid}
    if title is not None:
        p["session_title"] = title
    return p


def start(source, title=None):
    p = {"hook_event_name": "SessionStart", "session_id": SID, "source": source}
    if title is not None:
        p["session_title"] = title
    return p


def main():
    fresh_scratch()
    n = 0
    with scratch_dir("decide") as d:
        root = repo_with(d, {"G1.md": "- session id: `%s`\n" % SID, "G2.md": "- session id: `other`\n"})
        reg = registry(d, [{"sessionId": "zzz", "name": "Game-G2", "pid": os.getpid()}])
        t = lambda p, cfg=CFG, att=True, r=reg: rt.decide(p, root, cfg, attended=att, config_dir=r)

        # off unless both keys, and only when the format names {role}
        for cfg in ({}, {"cowork_checkin_dir": "Memory/checkin"}, {"cowork_name_format": "Game-{role}"},
                    {"cowork_checkin_dir": "Memory/checkin", "cowork_name_format": "Game"}):
            assert t(ups("x"), cfg) == (None, "", None), cfg
        n += 1
        # UPS: differs -> set; equal -> nothing at all
        title, line, _ = t(ups("title-probe-c2"))
        assert title == "Game-G1" and "role G1" in line, (title, line)
        assert t(ups("Game-G1")) == (None, "", None)
        assert t(ups())[0] == "Game-G1", "an absent title differs"
        n += 1
        # SessionStart: resume sets when differing; startup never sets; compact/clear say nothing
        assert t(start("resume", "Old-Name"))[0] == "Game-G1"
        title, line, _ = t(start("resume", "Game-G1"))
        assert title is None and "its name is Game-G1" in line
        assert t(start("startup"))[0] is None and "role G1" in t(start("startup"))[1]
        assert t(start("compact", "x")) == (None, "", None) and t(start("clear", "x")) == (None, "", None)
        n += 1
        # headless: nothing, ever
        assert t(ups("x"), att=False) == (None, "", None) and t(start("resume", "x"), att=False) == (None, "", None)
        n += 1
        # no check-in: D5 at SessionStart only
        title, line, _ = t(start("startup", None) | {"session_id": "nobody"})
        assert title is None and "no cowork check-in" in line and "nobody" in line, line
        assert t(ups("x", sid="nobody")) == (None, "", None)
        n += 1
        # collision: a live holder blocks; a dead one does not; own entry ignored; unreadable fails closed
        reg2 = registry(os.path.join(d, "r2"), [{"sessionId": "zzz", "name": "Game-G1", "pid": os.getpid()}])
        title, line, once = t(ups("x"), r=reg2)
        assert title is None and "already holds the name Game-G1" in line and once == "role-taken", line
        reg3 = registry(os.path.join(d, "r3"), [{"sessionId": "zzz", "name": "Game-G1", "pid": DEAD_PID},
                                                {"sessionId": SID, "name": "Game-G1", "pid": os.getpid()}])
        assert t(ups("x"), r=reg3)[0] == "Game-G1", "a dead holder or this session's own entry must not block"
        title, line, once = t(ups("x"), r=os.path.join(d, "missing"))
        assert title is None and "could not be read" in line and once == "role-noregistry"
        n += 1
    with scratch_dir("ambiguous") as d:
        root = repo_with(d, {"G1.md": SID, "G3.md": "previous holder " + SID, "bad role.md": "x"})
        title, line, _ = rt.decide(ups("x"), root, CFG, config_dir=registry(d, []))
        assert title is None and "G1.md" in line and "G3.md" in line, line
        assert rt.find_role(os.path.join(root, "Memory", "checkin"), SID) == ("", ["G1.md", "G3.md"])
        root2 = repo_with(os.path.join(d, "b"), {"bad role.md": SID})
        title, line, _ = rt.decide(ups("x"), root2, CFG, config_dir=registry(d, []))
        assert title is None and "letters, digits" in line, line
        n += 1
    with scratch_dir("end-to-end") as d:
        root = repo_with(d, {"G1.md": SID})
        os.makedirs(os.path.join(root, ".claude"), exist_ok=True)
        with open(os.path.join(root, ".claude", "dispatch-guard.json"), "w", encoding="utf-8") as f:
            json.dump(CFG, f)
        open(os.path.join(root, ".git"), "w").close()        # a repo marker for repo_root()
        env = dict(os.environ, CLAUDE_CONFIG_DIR=registry(d, []), CLAUDE_CODE_SESSION_ATTENDED="1",
                   CLAUDE_DISPATCH_DIR=os.path.join(d, "state"))
        payload = dict(ups("title-probe-c2"), cwd=root)
        r = subprocess.run([sys.executable, repo_path("hooks", "role_title.py")], input=json.dumps(payload),
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        assert r.returncode == 0, r.stderr
        out = json.loads(r.stdout)["hookSpecificOutput"]
        assert out == {"hookEventName": "UserPromptSubmit", "sessionTitle": "Game-G1",
                       "additionalContext": out.get("additionalContext")} and "role G1" in out["additionalContext"], out
        payload = dict(ups("Game-G1"), cwd=root)
        r = subprocess.run([sys.executable, repo_path("hooks", "role_title.py")], input=json.dumps(payload),
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        assert r.returncode == 0 and r.stdout.strip() == "", "an equal title must print nothing: %r" % r.stdout
        n += 1
    # 0.79.0 (ADR Memory/tasks/20261112-144435-owner-name-restore): the owner's name, no setting.
    with scratch_dir("restore-unit") as d:
        rs = rt.restore_start
        assert rs(start("resume", "DispatchGuard-Mac"), "") == ("DispatchGuard-Mac_", "DispatchGuard-Mac")
        assert rs(start("resume"), "") == (None, ""), "no stored title: nothing to restore"
        assert rs(start("resume", "has space"), "") == (None, ""), "spaces are not restorable (0.72.1)"
        assert rs(start("resume", "名字"), "") == (None, "")
        assert rs(start("resume", "a_b-1"), "") == ("a_b-1_", "a_b-1"), "an inner underscore is fine"
        # a temp name left by a run with no prompt is stripped ONLY when this session remembered N
        assert rs(start("resume", "Win_"), "Win") == ("Win_", "Win")
        assert rs(start("resume", "Foo_"), "") == ("Foo__", "Foo_"), "an owner's own `Foo_` is kept"
        assert rs(start("resume", "Old"), "", role="Game-G1") == ("Game-G1_", "Game-G1"), "role name wins"
        n += 1
        rp = lambda cur, r: rt.restore_prompt(ups(cur), "Game-G1", SID, config_dir=r)
        free = registry(os.path.join(d, "free"), [{"sessionId": "zzz", "name": "Other", "pid": os.getpid()}])
        assert rp("Game-G1_", free) == ("Game-G1", "", None)
        assert rp("Renamed", free) == (None, "", None), "an owner rename in between wins"
        taken = registry(os.path.join(d, "taken"), [{"sessionId": "zzz", "name": "Game-G1", "pid": os.getpid()}])
        title, line, once = rp("Game-G1_", taken)
        assert title is None and "keeps Game-G1_" in line and once == "restore-taken", line
        title, line, once = rp("Game-G1_", os.path.join(d, "missing"))
        assert title is None and "could not be read" in line and once == "restore-noregistry", line
        n += 1
    with scratch_dir("restore-e2e") as d:
        root = os.path.join(d, "repo")                       # NO .claude/dispatch-guard.json: no setting
        os.makedirs(root)
        open(os.path.join(root, ".git"), "w").close()
        state = os.path.join(d, "state")
        env = dict(os.environ, CLAUDE_CONFIG_DIR=registry(d, []), CLAUDE_CODE_SESSION_ATTENDED="1",
                   CLAUDE_DISPATCH_DIR=state, PYTHONIOENCODING="utf-8")      # as run.sh and run.cmd start every hook

        def hook(payload, env_=env):
            r = subprocess.run([sys.executable, repo_path("hooks", "role_title.py")],
                               input=json.dumps(dict(payload, cwd=root)), capture_output=True, text=True, encoding="utf-8",
                               env=env_, timeout=60)
            assert r.returncode == 0, r.stderr
            return json.loads(r.stdout)["hookSpecificOutput"] if r.stdout.strip() else None

        out = hook(start("resume", "DispatchGuard-Mac"))
        assert out and out.get("sessionTitle") == "DispatchGuard-Mac_", out
        out = hook(ups("DispatchGuard-Mac_"))
        assert out and out.get("sessionTitle") == "DispatchGuard-Mac", out
        assert hook(ups("DispatchGuard-Mac")) is None, "a second prompt must change nothing"
        # a temp name left behind (closed before any prompt) comes back as N, not N_
        assert hook(start("resume", "DispatchGuard-Mac"))["sessionTitle"] == "DispatchGuard-Mac_"
        assert hook(start("resume", "DispatchGuard-Mac_"))["sessionTitle"] == "DispatchGuard-Mac_"
        assert hook(ups("DispatchGuard-Mac_"))["sessionTitle"] == "DispatchGuard-Mac"
        # an owner rename between start and prompt wins
        hook(start("resume", "A-Name"))
        assert hook(ups("Owner-New")) is None
        assert hook(ups("Owner-New")) is None, "the pending restore must be gone after the rename"
        # 0.99.0: a /fork takes its name back - at once when nobody holds it, whatever number the copy has
        for src, was in (("resume", "CE-1 (fork)"), ("fork", "CE-1 (fork 2)"), ("resume", "CE-1_ (fork)"),
                         ("resume", "CE-1 (fork) (fork 3)")):
            out = hook(start(src, was))
            assert out and out.get("sessionTitle") == "CE-1" and SID in out["additionalContext"], (was, out)
        assert hook(ups("CE-1 (fork)"))["sessionTitle"] == "CE-1", "a copy already open when the plugin is updated"
        for keep in ("CE-1 (forked)", "CE 1 (fork)", "(fork)", "CE-1(fork)", "CE-1 (fork x)"):
            assert not (hook(ups(keep)) or {}).get("sessionTitle"), keep
        for src, was in (("resume", "My Role (fork)"), ("resume", "\u4e3b\u63a7 (fork)"), ("fork", "CE-1"), ("fork", None)):
            out = hook(start(src, was))
            assert out and "sessionTitle" not in out and "is a copy" in out["additionalContext"], (was, out)
        assert hook(start("startup", "CE-1 (fork)")) is None
        assert hook(dict(start("resume", "CE-1 (fork)"), agent_id="a1")) is None
        assert hook(start("resume", "CE-1 (fork)"), env_=dict(env, CLAUDE_CODE_SESSION_ATTENDED="0")) is None
        # the original is still open, as N or (reloaded, not prompted yet) as N_: wait, say it once and only at a prompt
        for i, held in enumerate(("CE-1", "CE-1_")):
            sid = "%d2222222-0000-0000-0000-000000000000" % (i + 1)
            busy = registry(os.path.join(d, "busy%d" % i), [{"sessionId": "old", "name": held, "pid": os.getpid()}])
            env2 = dict(env, CLAUDE_CONFIG_DIR=busy)
            out = hook(dict(start("resume", "CE-1 (fork)"), session_id=sid), env_=env2)
            assert "sessionTitle" not in out and "after the old window has closed" in out["additionalContext"], out
            out = hook(ups("CE-1 (fork)", sid), env_=env2)
            assert "sessionTitle" not in out and "close the old window" in out["additionalContext"], out
            assert hook(ups("CE-1 (fork)", sid), env_=env2) is None, "said twice"
            assert hook(ups("Owner-New", sid), env_=env2) is None, "the owner's own name wins"
            os.remove(os.path.join(busy, "sessions", "0.json"))
            assert hook(ups("CE-1 (fork)", sid), env_=env2)["sessionTitle"] == "CE-1", "the old window has closed"
        out = hook(ups("CE-1 (fork)"), env_=dict(env, CLAUDE_CONFIG_DIR=os.path.join(d, "none")))
        assert "sessionTitle" not in out and "could not be read" in out["additionalContext"], out
        # with the role keys, the role a check-in gives this id goes first; without a check-in the copy is told what it is
        cfgp = os.path.join(root, ".claude", "dispatch-guard.json")
        os.makedirs(os.path.dirname(cfgp), exist_ok=True)
        with open(cfgp, "w", encoding="utf-8") as f:
            json.dump(CFG, f)
        out = hook(start("resume", "Game-S4 (fork)"))
        assert out["sessionTitle"] == "Game-S4" and "ask in one sentence" not in out["additionalContext"], out
        repo_with(root, {"S7.md": "id " + SID})
        assert hook(ups("Game-S4 (fork)"))["sessionTitle"] == "Game-S7"
        os.remove(cfgp)
        # never: a startup, a sub-agent, a headless session, compaction
        assert hook(start("startup", "X")) is None
        assert hook(dict(start("resume", "X"), agent_id="a1")) is None
        assert hook(start("resume", "X"), env_=dict(env, CLAUDE_CODE_SESSION_ATTENDED="0")) is None
        assert hook(start("compact", "X")) is None
        n += 1
    print("role title: %d groups passed" % n)


if __name__ == "__main__":
    main()
