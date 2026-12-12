#!/usr/bin/env python3
"""0.91.0: CodexSwitch inside dispatch-guard - the program's read-only commands and the gate's refuse-once guard.

    python Tools/Debug/test_codexswitch.py

ADR Memory/tasks/20261212-150800-codexswitch-into-plugin/. Every gate case goes through main() (see test_guards.py).
A FAKE registry in scratch; no login, no real account, no Codex run, no network. The real registry is only READ, by
the privacy check, for its account names (never printed).
"""

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import repo_path, scratch_dir  # noqa: E402
from test_guards import (bash, decision, fixture_repo, load_gate, project_cfg, reason,  # noqa: E402
                         run_gate, stamp_session, statelog)

PROG = repo_path("hooks", "codexswitch.py")
FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def make_registry(root, names):
    os.makedirs(root, exist_ok=True)
    accts = []
    for i, n in enumerate(names, 1):
        d = os.path.join(root, n)
        os.makedirs(d, exist_ok=True)
        accts.append({"id": i, "name": n, "dir": d})
    with open(os.path.join(root, "registry.json"), "w", encoding="utf-8") as f:
        json.dump({"next_id": len(names) + 1, "accounts": accts}, f)


def prog(root, *args):
    return subprocess.run([sys.executable, PROG] + list(args), capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL, env=dict(os.environ, CODEXSWITCH_ROOT=root))


def t_program(d):
    empty = os.path.join(d, "empty-root")
    r = prog(empty, "list")
    check(r.returncode == 0 and "no accounts registered" in r.stdout, "program: list on an empty root")
    r = prog(empty, "quota", "--json")
    check(r.returncode == 0 and r.stdout.strip().startswith(("{", "[")), "program: quota --json on an empty root")
    for args in (["register", "x"], ["remove", "x"]):
        r = prog(empty, *args)
        check(r.returncode != 0 and ("terminal" in r.stderr or "no account" in r.stderr),
              "program: %s refuses without a terminal or account (%s)" % (args[0], r.stderr.strip()[:60]))
    root = os.path.join(d, "root2")
    make_registry(root, ["alpha", "beta"])
    sys.path.insert(0, repo_path("hooks"))
    import codexswitch
    old = os.environ.get("CODEXSWITCH_ROOT")
    try:
        os.environ["CODEXSWITCH_ROOT"] = root
        check(codexswitch.registered_accounts() == 2, "program: registered_accounts counts the registry")
        with open(os.path.join(root, "registry.json"), "w") as f:
            f.write("{not json")
        check(codexswitch.registered_accounts() == 0, "M2: a garbled registry counts as none")
        os.environ["CODEXSWITCH_ROOT"] = empty
        check(codexswitch.registered_accounts() == 0, "M2: no registry counts as none")
    finally:
        if old is None:
            os.environ.pop("CODEXSWITCH_ROOT", None)
        else:
            os.environ["CODEXSWITCH_ROOT"] = old
    src = open(PROG, encoding="utf-8").read()
    methods = set(re.findall(r'"method":\s*"([^"]+)"', src))
    check(methods == {"initialize", "initialized", "account/rateLimits/read"},
          "N8: the probe sends exactly the three allowed methods (%s)" % sorted(methods))


def t_gate(d):
    root_acc = os.path.join(d, "acc-root")
    make_registry(root_acc, ["alpha", "beta"])
    old = os.environ.get("CODEXSWITCH_ROOT")
    os.environ["CODEXSWITCH_ROOT"] = root_acc
    saved_home = os.environ.pop("CODEX_HOME", None)
    try:
        with scratch_dir("cs-state") as sdir, scratch_dir("cs-repo") as root:
            fixture_repo(root)
            gate = load_gate(sdir)
            import cmd_guards

            def call(cmd, sid, agent=None):
                stamp_session(gate, sdir, sid)
                p = bash(root, cmd, sid=sid)
                if agent:
                    p["agent_id"] = agent
                return run_gate(gate, p)

            r = call("codex exec - < p", "s1")
            check(decision(r) == "deny" and "names no account" in reason(r) and "codexswitch.py quota" in reason(r),
                  "D4: the first account-less call is refused with what to do")
            check(decision(call("codex exec - < p", "s1")) is None, "D4: sent again, it goes through")
            r = call("codex exec - < p", "s1", agent="sub-1")
            check(decision(r) == "deny", "R2-2: a sub-agent of the same session is refused once too")
            check(decision(call("codex exec - < p", "s1", agent="sub-1")) is None, "R2-2: ... then allowed")
            check("CODEX-ACCOUNT refused once agent=sub-1" in statelog(sdir), "R2-2: the log names the agent")
            check(decision(call("CODEX_HOME=%s codex exec -" % os.path.join(root_acc, "alpha"), "s2")) is None,
                  "D4: a call naming an account is not refused")
            check(decision(call("export CODEX_HOME=/x; codex exec -", "s3")) is None,
                  "D4: an UNKNOWN home (export) is not refused here")
            for i, cmd in enumerate(("codex login", "codex logout", "codex exec --help", "codex --version",
                                     "codex login status")):
                check(decision(call(cmd, "s4-%d" % i)) is None, "M3: `%s` is not refused" % cmd)
            os.environ["CODEXSWITCH_ROOT"] = os.path.join(d, "no-such-root")
            check(decision(call("codex exec -", "s5")) is None, "D4: no registry -> not refused")
            os.environ["CODEXSWITCH_ROOT"] = root_acc
            with project_cfg(root, guard_codex_account=False):
                check(decision(call("codex exec -", "s6")) is None, "switch off: allowed")
            check("CMD-DISABLED(guard_codex_account)" in statelog(sdir), "switch off: logged as disabled")
            check(decision(call("codex exec -", "s6")) == "deny", "M1: an off switch did not spend the mark")
            os.environ["CODEX_HOME"] = os.path.join(root_acc, "beta")
            check(decision(call("codex exec -", "s7")) is None, "R2-5: the hook's own CODEX_HOME -> not refused")
            os.environ.pop("CODEX_HOME")
            with open(os.path.join(sdir, "config.json"), "w", encoding="utf-8") as f:
                json.dump({"codex": {"enabled": False}}, f)
            r = call("codex exec -", "s8")
            check("names no account" not in reason(r), "R2-3: Codex switched off -> no account question")
            os.remove(os.path.join(sdir, "config.json"))
            # ⛔ MUTATION: without the guard row the same first call is not refused.
            saved = cmd_guards.GUARDS
            cmd_guards.GUARDS = tuple(g for g in saved if g[0] != "guard_codex_account")
            try:
                check(decision(call("codex exec -", "s9")) is None, "mutation: no guard row -> not refused")
            finally:
                cmd_guards.GUARDS = saved
            check(decision(call("codex exec -", "s9")) == "deny", "mutation control: with the row -> refused")
    finally:
        if old is None:
            os.environ.pop("CODEXSWITCH_ROOT", None)
        else:
            os.environ["CODEXSWITCH_ROOT"] = old
        if saved_home is not None:
            os.environ["CODEX_HOME"] = saved_home


def t_privacy():
    """N6: no registered account name and no home path in the shipped CodexSwitch files (counts only)."""
    files = [PROG, repo_path("skills", "codexswitch", "SKILL.md"), repo_path("skills", "codexswitch", "SKILL.zh-TW.md")]
    text = ""
    for f in files:
        with open(f, encoding="utf-8") as fh:
            text += fh.read()
    check("registered_accounts" in text, "privacy: positive control (a known word is found)")
    home = os.path.expanduser("~")
    check(home not in text, "privacy: the home path is absent")
    real = os.path.join(home, ".codex-acct", "registry.json")
    names = []
    try:
        with open(real, encoding="utf-8") as f:
            names = [a.get("name") for a in json.load(f).get("accounts", []) if isinstance(a, dict)]
    except (OSError, ValueError, AttributeError):
        pass
    hits = sum(1 for n in names if n and len(n) > 2 and n in text)
    check(hits == 0, "privacy: %d of %d real account names present" % (hits, len(names)))


def main():
    with scratch_dir("codexswitch") as d:
        t_program(d)
        t_gate(d)
    t_privacy()
    print("")
    if FAILS:
        print("test_codexswitch: %d FAILED" % len(FAILS))
        return 1
    print("test_codexswitch: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
