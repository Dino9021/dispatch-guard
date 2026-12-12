#!/usr/bin/env python3
"""0.88.0: a watcher on a superseded cached copy continues on the installed copy (ADR
Memory/tasks/20261212-100424-launcher-follows-installed, D4).

Builds a fake config base with two copies of this repository's plugin under
plugins/cache/dispatch-guard/dispatch-guard/ (0.0.1 and 0.0.2) and an installed_plugins.json that
names 0.0.2, then:
  1. the decision: _watch_move_target() moves 0.0.1, leaves 0.0.2 alone, refuses a target without
     hooks/usage.py, and fails open with no listing;
  2. the move itself: a real `usage.py --watch` started on 0.0.1 must print the hand-over line, log
     WATCHER-MOVED, and (POSIX) be the SAME pid running 0.0.2's usage.py a few seconds later.
⛔ No HTTP request: the state directory gets a fresh fetch.claim, so the watcher's fetch waits its
interval (fetch_seconds) and the test is over long before.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
HOOKS = os.path.join(REPO, "hooks")


def build(root):
    base = os.path.join(root, "base")
    cache = os.path.join(base, "plugins", "cache", "dispatch-guard", "dispatch-guard")
    copies = {}
    for v in ("0.0.1", "0.0.2"):
        d = os.path.join(cache, v)
        shutil.copytree(HOOKS, os.path.join(d, "hooks"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(d, ".claude-plugin"))
        with io.open(os.path.join(d, ".claude-plugin", "plugin.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "dispatch-guard", "version": v}, f)
        copies[v] = d
    listing = os.path.join(base, "plugins", "installed_plugins.json")
    with io.open(listing, "w", encoding="utf-8") as f:
        json.dump({"version": 2, "plugins": {"dispatch-guard@dispatch-guard": [
            {"scope": "user", "installPath": copies["0.0.2"], "version": "0.0.2"}]}}, f)
    state = os.path.join(root, "state")
    os.makedirs(state)
    io.open(os.path.join(state, "fetch.claim"), "w").close()    # ⛔ no real fetch during the test
    return base, copies, listing, state


def decision(base, copies, listing, state):
    probe = ("import sys, os, json; sys.path.insert(0, sys.argv[1]); import usage; "
             "print(json.dumps(usage._watch_move_target(sys.argv[2], base=sys.argv[3])))")

    def target_from(copy):
        out = subprocess.run([sys.executable, "-c", probe, os.path.join(copy, "hooks"), state, base],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, timeout=120)
        assert out.returncode == 0, out.stderr.decode("utf-8", "replace")[-800:]
        return json.loads(out.stdout.decode("utf-8").strip().splitlines()[-1])

    sys.path.insert(0, HOOKS)
    import shim
    got = target_from(copies["0.0.1"])
    assert got and shim.norm(got) == shim.norm(copies["0.0.2"]), "a stale watcher was not sent on: %r" % got
    assert target_from(copies["0.0.2"]) is None, "the installed watcher wanted to move"
    os.rename(os.path.join(copies["0.0.2"], "hooks", "usage.py"),
              os.path.join(copies["0.0.2"], "hooks", "usage.py.off"))
    try:
        assert target_from(copies["0.0.1"]) is None, "moved to a copy that has no usage.py"
    finally:
        os.rename(os.path.join(copies["0.0.2"], "hooks", "usage.py.off"),
                  os.path.join(copies["0.0.2"], "hooks", "usage.py"))
    os.rename(listing, listing + ".off")
    try:
        assert target_from(copies["0.0.1"]) is None, "moved with no installed_plugins.json (fail open)"
    finally:
        os.rename(listing + ".off", listing)
    print("  decision: stale moves, installed stays, no usage.py -> stays, no listing -> stays")


def stop(p):
    """End the watcher AND what it started (the Windows branch moves onto a child process)."""
    if os.name == "nt":
        subprocess.call(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        p.kill()
    p.wait(timeout=30)


def move(base, copies, state):
    env = dict(os.environ, CLAUDE_CONFIG_DIR=base)
    old = copies["0.0.1"]
    if os.name == "nt":
        cmd = [sys.executable, os.path.join(old, "hooks", "usage.py")]
    else:
        cmd = ["sh", os.path.join(old, "hooks", "run.sh"), os.path.join(old, "hooks", "usage.py")]
    cmd += ["--watch", "--scroll", "--every", "2", "--dir", state]
    out_path = os.path.join(state, "watch.out")
    with io.open(out_path, "wb") as out:
        p = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=out,
                             stderr=subprocess.STDOUT)
        try:
            deadline = time.time() + 60
            text = ""
            while time.time() < deadline:
                time.sleep(1)
                with io.open(out_path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
                if "continuing on the installed" in text and text.count("\n") >= 3:
                    break
            assert "this watcher ran 0.0.1; continuing on the installed 0.0.2" in text, \
                "no hand-over line: %r" % text[-600:]
            with io.open(os.path.join(state, "dispatch_gate.log"), encoding="utf-8") as f:
                log = f.read()
            assert "WATCHER-MOVED" in log and "pid %d" % p.pid in log, "not logged: %r" % log
            if os.name != "nt":
                ps = subprocess.run(["ps", "-o", "command=", "-p", str(p.pid)],
                                    stdout=subprocess.PIPE, timeout=10).stdout.decode("utf-8", "replace")
                assert os.path.join("0.0.2", "hooks", "usage.py") in ps, \
                    "the same pid is not running the installed copy: %r" % ps
            assert log.count("WATCHER-MOVED") == 1, "it moved more than once: %r" % log
        finally:
            stop(p)
        # ⛔ WINDOWS: the moved watcher is a CHILD of p (subprocess.call), and p.kill() ends only p -
        # the child ran on for ever (measured 2026-12-12: one leaked watcher per test_all run). It
        # writes into the same file, so a file that still grows proves a survivor.
        size = os.path.getsize(out_path)
        time.sleep(6)
        assert os.path.getsize(out_path) == size, "a watcher still runs after the test stopped it"
    print("  move: hand-over line, WATCHER-MOVED, %s" % (
        "same pid now on 0.0.2" if os.name != "nt" else "child running (Windows branch)"))


def main():
    root = tempfile.mkdtemp(prefix="dg-watcher-move-")
    try:
        base, copies, listing, state = build(root)
        decision(base, copies, listing, state)
        move(base, copies, state)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    print("watcher move OK")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
