#!/usr/bin/env python3
"""0.92.0: session takeover - hooks/takeover.py on SYNTHETIC transcripts, and role_title's takeover-name path.

    python Tools/Debug/test_takeover.py

ADR Memory/tasks/20261216-005500-session-takeover/. No real transcript is read: a fake config dir in scratch holds
made-up sessions; the current sign-in's organization comes from a fake profile through CLAUDE_CONFIG_DIR / HOME.
"""

import io
import json
import os
import subprocess
import sys
import time
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import repo_path, scratch_dir  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import takeover as T  # noqa: E402
import role_title as R  # noqa: E402

FAILS = []
ORG_A, ORG_B = "org-aaaa-1111", "org-bbbb-2222"
SECRET = "sk-should-never-print-0000"


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def write_session(cfg, sid, entries, cwd_key="-tmp-proj"):
    d = os.path.join(cfg, "projects", cwd_key)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, sid + ".jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return p


def user(text, ts="2026-12-16T00:00:00Z"):
    return {"type": "user", "timestamp": ts, "cwd": "/tmp/proj", "message": {"role": "user", "content": text}}


def assistant(*blocks, ts="2026-12-16T00:00:05Z"):
    return {"type": "assistant", "timestamp": ts, "message": {"role": "assistant", "content": list(blocks)}}


def result(tid, text):
    return {"type": "user", "timestamp": "2026-12-16T00:00:06Z",
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": text}]}}


def sample():
    return [
        {"type": "session-owner", "accountUuid": "acct-1", "organizationUuid": ORG_A, "sessionId": "s-old"},
        {"type": "custom-title", "customTitle": "CaseA-1"},
        user("please build the report <system-reminder>context the agent saw: owner@example.invalid</system-reminder>"),
        assistant({"type": "text", "text": "Building it."},
                  {"type": "tool_use", "id": "t1", "name": "Write",
                   "input": {"file_path": "/tmp/proj/report.md", "content": "x", "api_key": SECRET}}),
        result("t1", "written"),
        {"type": "attachment", "timestamp": "2026-12-16T00:01:00Z",
         "attachment": {"type": "queued_command", "prompt": "also add a chart", "origin": {"kind": "user"}}},
        assistant({"type": "text", "text": "Chart added."}),
        {"type": "attachment", "attachment": {"type": "session_context", "context": {"userEmail": "owner@example.invalid",
                                                                                    "token": SECRET}}},
        user("<cross-session-message from=\"x\">peer says hi</cross-session-message>"),
        assistant({"type": "text", "text": "Noted."}),
        {"type": "custom-title", "customTitle": "CaseA-1_"},
        user("commit it now"),
        assistant({"type": "tool_use", "id": "t2", "name": "Bash", "input": {"command": "git commit -F msg"}}),
    ]


def run(av):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = T.main(av)
    return rc, buf.getvalue()


def main():
    with scratch_dir("takeover") as top:
        d = os.path.join(top, "run-%d-%d" % (os.getpid(), int(time.time())))   # a fresh tree every run
        os.makedirs(d)
        cfg = os.path.join(d, "cfg")
        os.makedirs(cfg)
        home = os.path.join(d, "home")
        os.makedirs(home)
        saved = {k: os.environ.get(k) for k in ("CLAUDE_CONFIG_DIR", "HOME", "USERPROFILE", "CLAUDE_CODE_SESSION_ID")}
        # Windows: expanduser("~") reads USERPROFILE and ignores HOME (measured on Python 3.14), so both are set -
        # without it the real profile and ~/.claude/projects of the machine running the test are read.
        os.environ.update(CLAUDE_CONFIG_DIR=cfg, HOME=home, USERPROFILE=home, CLAUDE_CODE_SESSION_ID="s-new")
        try:
            with open(os.path.join(cfg, ".claude.json"), "w") as f:
                json.dump({"oauthAccount": {"organizationUuid": ORG_A, "emailAddress": "x@example.invalid"}}, f)
            p = write_session(cfg, "s-old", sample())
            entries = sample()
            entries[1] = {"type": "custom-title", "customTitle": "Other-9"}
            entries[10] = {"type": "custom-title", "customTitle": "Other-9_"}
            write_session(cfg, "s-other", entries)
            # find
            rc, out = run(["find", "CaseA-1"])
            check(rc == 0 and "s-old" in out and "s-other" not in out, "find: by a name the session held")
            os.utime(p, None)
            with open(p) as f:
                lines = f.read().splitlines()
            with open(p, "w") as f:
                f.write("\n".join(l for l in lines if '"CaseA-1"' not in l) + "\n")
            rc, out = run(["find", "CaseA-1"])
            check(rc == 0 and "s-old" in out, "find: by the N_ temporary name alone (R2-3)")
            rc, out = run(["find", "s-old"])
            check(rc == 0 and "s-old" in out, "find: by session id")
            rc, out = run(["find", "Nobody-0"])
            check(rc == 1 and "cleanup period" in out, "find: nothing found says why")
            # org
            check(run(["org", "s-old"])[1].strip() == "same", "org: same organization")
            check(ORG_A not in run(["org", "s-old"])[1], "org: never prints an id")
            with open(os.path.join(cfg, ".claude.json"), "w") as f:
                json.dump({"oauthAccount": {"organizationUuid": ORG_B}}, f)
            check(run(["org", "s-old"])[1].strip() == "different", "org: different organization")
            rc, out = run(["index", "s-old"])
            check(rc == 3 and "--org-confirmed" in out, "org: different -> refused until the owner confirms")
            rc, out = run(["index", "s-old", "--org-confirmed"])
            check(rc == 0, "org: --org-confirmed proceeds")
            with open(os.path.join(home, ".claude.json"), "w") as f:
                json.dump({"oauthAccount": {"organizationUuid": ORG_A}}, f)
            check(run(["org", "s-old"])[1].strip() == "unknown", "F1: two profiles that disagree -> unknown")
            os.remove(os.path.join(home, ".claude.json"))
            with open(os.path.join(cfg, ".claude.json"), "w") as f:
                json.dump({"oauthAccount": {"organizationUuid": ORG_A}}, f)
            # index / show / tail - lossless
            rc, out = run(["index", "s-old"])
            check(rc == 0 and "[human] please build the report" in out and "[human] also add a chart" in out
                  and "[peer]" in out and "wrote /tmp/proj/report.md" in out, "index: human, queued and peer turns")
            rc, out = run(["show", "s-old", "1-4", "--full"])
            check("Building it." in out and "Chart added." in out and "Noted." in out, "show: assistant replies verbatim")
            check("owner@example.invalid" in out, "owner: nothing of the conversation or its context is filtered")
            check(SECRET not in out and "<redacted>" in out, "the credential floor: a key/token value is never printed")
            rc, out = run(["tail", "s-old", "1"])
            check("LAST ACTION HAD NO RESULT: tool: Bash git commit -F msg" in out, "R2-9: an unanswered last action")
            check("NO FINAL REPLY" in out, "R2-9: a turn cut off without a reply")
            with open(p, "a") as f:
                f.write('{"type": "user", "trunc')
            rc, out = run(["tail", "s-old", "1"])
            check("1 partial line(s) skipped" in out, "R2-7: a partial last line is skipped and counted")
            # subagents
            sub = os.path.join(os.path.splitext(p)[0], "subagents")
            os.makedirs(sub)
            with open(os.path.join(sub, "agent-1.jsonl"), "w") as f:
                f.write(json.dumps(user("sub-agent task text")) + "\n")
            check("sub-agent task text" not in run(["index", "s-old"])[1], "sidechain: off by default")
            check("sub-agent task text" in run(["index", "s-old", "--sidechain"])[1], "sidechain: --sidechain adds it")
            # claim-name
            sdir = os.path.join(d, "state")
            os.environ["CLAUDE_DISPATCH_DIR"] = sdir
            try:
                rc, out = run(["claim-name", "bad name"])
                check(rc == 2, "claim-name: refuses a name outside letters, digits and hyphens")
                rc, out = run(["claim-name", "CaseA-1"])
                import dispatch_gate as dg
                mark = dg.state_path(sdir, "s-new", "takeover-name")
                check(rc == 0 and open(mark).read() == "CaseA-1", "claim-name: writes the marker for this session")
            finally:
                os.environ.pop("CLAUDE_DISPATCH_DIR", None)
            # role_title.takeover_prompt with a fake session registry
            reg = os.path.join(d, "reg")
            os.makedirs(os.path.join(reg, "sessions"))
            pl = {"session_id": "s-new", "session_title": "untitled"}
            title, line, once, done = R.takeover_prompt(pl, "CaseA-1", "s-new", config_dir=reg)
            check(title == "CaseA-1" and done, "role_title: names the session when no live session holds the name")
            with open(os.path.join(reg, "sessions", "1.json"), "w") as f:
                json.dump({"sessionId": "s-old", "name": "CaseA-1", "pid": os.getpid()}, f)
            title, line, once, done = R.takeover_prompt(pl, "CaseA-1", "s-new", config_dir=reg)
            check(title is None and not done and "close that tab" in line, "role_title: waits while the old tab is live")
            title, line, once, done = R.takeover_prompt({"session_title": "CaseA-1"}, "CaseA-1", "s-new", config_dir=reg)
            check(title is None and done, "role_title: already named -> marker done")
            # HANDOFF.md files the old session wrote, found from its own Write calls
            hf = os.path.join(d, "proj", "Memory", "tasks", "t1", "HANDOFF.md")
            os.makedirs(os.path.dirname(hf))
            with open(hf, "w") as f:
                f.write("# HANDOFF\n")
            ts = T.turns([user("go"), assistant({"type": "tool_use", "id": "h1", "name": "Write",
                                                 "input": {"file_path": hf, "content": "x"}})])
            check(T.handoffs(ts) == [hf], "handoffs: the old session's HANDOFF.md found from its Write call")
            # 0.99.0: everyone - the project's open sessions, copies told from originals, and roles nobody has open
            check([T.fork_base(x) for x in ("A (fork)", "A (fork 12)", "A_ (fork)", "A", "A_", "", None, "A (fork) (fork 2)")]
                  == ["A", "A", "A", "", "", "", "", "A"], "fork_base: Claude Code's marks only")
            here, there = os.path.join(d, "one"), os.path.join(d, "two")
            for r in (here, there):
                os.makedirs(os.path.join(r, ".git"))
                os.makedirs(os.path.join(r, "sub"))
            c2 = os.path.join(d, "cfg2")
            os.makedirs(os.path.join(c2, "sessions"))
            now = time.time()

            def opened(sid, title, cwd, name=None, origin=None, pid=None, old=0, **more):
                es = [dict(user("x"), cwd=cwd, **({"forkedFrom": {"sessionId": origin}} if origin else {})),
                      {"type": "custom-title", "customTitle": "Earlier"}, {"type": "custom-title", "customTitle": title}]
                os.utime(write_session(c2, sid, es), (now - old * 86400,) * 2)
                if name:
                    with open(os.path.join(c2, "sessions", sid + ".json"), "w", encoding="utf-8") as f:
                        json.dump(dict({"sessionId": sid, "name": name, "cwd": cwd, "pid": pid or os.getpid(),
                                        "status": "idle"}, **more), f)
            opened("o1", "R-1", here, "R-1")
            opened("c1", "R-1 (fork)", here, "R-1 (fork)", origin="o1")
            opened("c2", "R-2", os.path.join(here, "sub"), "R-2", origin="o2")
            opened("o2", "R-2", here)
            opened("o3", "R-3_", here, "R-3", pid=999999)
            opened("o4", "R-4", here, old=5)
            opened("x1", "X-1", there, "X-1")
            os.makedirs(os.path.join(here, "docs"))
            open(os.path.join(here, "docs", "CLAUDE.md"), "w").close()
            opened("c5", "R-5", os.path.join(here, "docs"), "R-5", origin="o1")      # a copy the owner gave another role
            opened("t1", "R-6", here, "R-6")
            opened("t2", "R-6", here, "R-6 (fork)", origin="gone")
            opened("n1", "", here, 7)
            opened("w1", "watcher", here, "watcher", entrypoint="sdk-cli")
            rows, absent = T.everyone(here, [c2], me="c2")
            check(any(r["sid"] == "n1" for r in rows), "everyone: a name that is no text stops nothing")
            check(sorted((r["role"], r["sid"], r["kind"], r["me"]) for r in rows if r["sid"] != "n1")
                  == [("R-1", "c1", "copy", False), ("R-1", "o1", "original", False), ("R-2", "c2", "copy", True), ("R-5", "c5", "copy", False),
                      ("R-6", "t1", "twice", False), ("R-6", "t2", "twice", False)],
                  "everyone: open sessions of this project only; the copy before its original")
            check([n for n, _t in absent] == ["R-3", "watcher"] or [n for n, _t in absent] == ["watcher", "R-3"],
                  "everyone: a role nobody has open is named; a former name, another project and old ones are not")
            here0 = os.getcwd()
            os.chdir(here)
            try:
                os.environ["CLAUDE_CONFIG_DIR"] = c2
                rc, out = run(["everyone", "--session", "c2"])
            finally:
                os.chdir(here0)
                os.environ["CLAUDE_CONFIG_DIR"] = cfg
            check([r["sid"] for r in rows if r["role"] == "R-1"] == ["c1", "o1"], "everyone: the copy before its original")
            opened("o9", "R-9", here, "R-9")
            opened("c9", "R-10", here, "R-10", origin="o9")
            check(all(r["kind"] != "original" for r in T.everyone(here, [c2])[0] if r["role"] in ("R-9", "R-10")),
                  "everyone: a session whose copy has another role is no old window")
            check(rc == 0 and "OLD WINDOW" in out and "TWO WINDOWS" in out and "<- this session" in out and "R-3 (last" in out, "everyone: the printed list")
            check(any(h[1] == "c1" for h in T.find("R-1", [c2])), "find: a transcript titled `R-1 (fork)` is found as R-1")
            # read-only
            before = open(p, "rb").read()
            run(["show", "s-old", "1-9", "--full"])
            check(open(p, "rb").read() == before, "D3: the transcript is never modified")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    print("")
    if FAILS:
        print("test_takeover: %d FAILED" % len(FAILS))
        return 1
    print("test_takeover: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
