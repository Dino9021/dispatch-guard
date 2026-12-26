#!/usr/bin/env python3
"""0.99.0: hooks/disk_space.py - who is told about disk space, when, and that the plugin itself deletes nothing.

    python Tools/Debug/test_disk_space.py

ADR Memory/tasks/20261226-092738-codex-log-prune (D1, D3); the task note is from ADR 20261225-120541.
⚠ Fixtures live in a private temp folder OUTSIDE the repository: a scratch_root below Tools/Debug/scratch has a folder
named `scratch` in it, which the validation refuses.
"""

import collections
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import fresh_scratch, repo_path  # noqa: E402
from test_guards import bash, decision, file_tool, load_gate, project_cfg, reason, run_gate, stamp_session  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import disk_space as X  # noqa: E402
import scratch_clean  # noqa: E402
import scratch_root  # noqa: E402

GIB = X.GIB
Use = collections.namedtuple("Use", "total used free")


def put(path, text="x", mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


class Box(object):
    """A machine: a state directory, a valid scratch root, one repository key."""

    def __init__(self, tmp, name, **config):
        self.top = os.path.join(tmp, name)
        self.sdir, self.root = os.path.join(self.top, "state"), os.path.join(self.top, "cache", "dg-root")
        self.key = os.path.join(self.root, "proj-0123456789abcdef")
        os.makedirs(self.sdir)
        os.makedirs(self.key)
        put(os.path.join(self.root, scratch_root.MARKER), "")
        self.config(**config)
        os.environ["CLAUDE_DISPATCH_DIR"] = self.sdir

    def config(self, **config):
        put(os.path.join(self.sdir, "config.json"), json.dumps(dict({"scratch_root": self.root}, **config)))

    def unit(self, task, nn, mtime=None):
        put(os.path.join(self.key, task, "scratch", nn, "a.bin"), "x" * 100, mtime)
        return os.path.join(self.key, task, "scratch", nn)


def t_bands():
    assert X.bands({}) == [30, 20, 10] and X.bands({"disk_warn_pct": [15, 40], "disk_stop_pct": 5}) == [40, 15, 5]
    assert X.bands({"disk_warn_pct": [30, 8], "disk_stop_pct": 12}) == [30, 12]          # a warning below the stop line is none
    for bad in ("30", [30, "x"], [True], [0], [200], None):
        assert X.bands({"disk_warn_pct": bad, "disk_stop_pct": bad}) == [30, 20, 10], bad


def t_notice():
    tools = ("CLEAN", "CODEX")

    def at(pct, told, now, agent=False, paths=("/p", "/h")):
        return X.low_notice([{"paths": list(paths), "total": 1000 * GIB, "free": pct * 10 * GIB}], told, [30, 20, 10], tools, now, agent)

    text, screen, told = at(31, {}, 0)
    assert (text, screen, told) == (None, None, {})
    text, screen, told = at(30, told, 0)                                       # the line itself counts
    assert "300.0 of 1000 GiB free (30.0%)" in text and "/p, /h" in text and "CLEAN --unit" in text and "`CODEX`" in text, text
    assert "Warn the owner" in text and "HANDOFF" not in text and "30.0%" in screen, (text, screen)
    assert at(25, told, 9e5)[:2] == (None, None), "the same band twice"
    text, _s, told = at(20, told, 10)
    assert "Warn the owner" in text and "stop line" not in text
    text, screen, told = at(10, told, 20)
    for want in ("stop line", "HANDOFF.md", "NO new task", "ask the owner", "commit"):
        assert want in text, want
    assert "寫好交接" in screen
    assert at(5, told, 20 + X.AGAIN - 1)[0] is None and "stop line" in at(5, told, 20 + X.AGAIN)[0], "hourly at the stop line"
    assert at(5, told, 10)[0], "a clock that went back must not silence it"
    _t, _s, told = at(11, told, 30)                                            # 9.9 / 10.1 %: not news every time
    assert at(10, told, 40)[0] is None, "flapping around the line repeats it"
    text, _s, told = at(12, told, 50)
    assert text is None and at(10, told, 60)[0], "2 points up re-arms it"
    text, _s, told = at(60, told, 70)
    assert text is None and told == {}, told
    text, _s, told = at(9, {}, 0)                                              # straight to the bottom: one notice, the worst
    assert text.count("DISK SPACE") == 1 and "stop line" in text
    text, screen, _x = at(9, {}, 0, agent=True)
    assert screen is None and "report" in text and "finish your unit" in text and "HANDOFF" not in text, text
    k = str(1000 * GIB)
    for junk in ({k: None}, {k: ["x", 1]}, {k: [99, 0]}, {k: []}):
        at(25, junk, 0)
    told, said = {}, 0
    for where in ("/one", "/one", "/two", "/one", "/one/docs"):                 # the shell moves; it is one disk
        text, _s, told = at(25, told, 0, paths=(where, "/h"))
        said += bool(text)
    assert said == 1, "told %d times for one disk" % said
    two = [{"paths": ["/a"], "total": 100 * GIB, "free": 15 * GIB}, {"paths": ["/b"], "total": 100 * GIB, "free": 90 * GIB}]
    text, _s, told = X.low_notice(two, {}, [30, 20, 10], tools, 0)
    assert "/a" in text and "/b" not in text and len(told) == 1 and X.low_notice(two, told, [30, 20, 10], tools, 1)[0] is None
    two[1]["free"] = 25 * GIB                                                  # two disks of one size, each in its own band
    told = X.low_notice(two, {}, [30, 20, 10], tools, 0)[2]
    assert X.low_notice(two, told, [30, 20, 10], tools, 1)[0] is None, "two disks of one size are taken for one"


def t_disks(tmp):
    b = Box(tmp, "disks")
    home = os.path.join(b.top, "user")
    for d in (".claude", ".codex"):
        os.makedirs(os.path.join(home, d))
    old = dict(os.environ)
    os.environ.update(HOME=home, USERPROFILE=home)
    os.environ.pop("CODEX_HOME", None)
    free = {b.top: 50 * GIB, os.path.join(home, ".claude"): 50 * GIB + 4096, os.path.join(home, ".codex"): 80 * GIB, b.root: 50 * GIB}
    try:
        got = X.disks(b.top, b.sdir, lambda p: Use((200 if p != b.root else 300) * GIB, 0, free[p]))
        assert [d["paths"] for d in got] == [[b.top, os.path.join(home, ".claude")], [os.path.join(home, ".codex")], [b.root]], got

        def broken(p):
            if p == b.top:
                raise OSError("gone")
            return Use(0, 0, 0)
        assert X.disks(b.top, b.sdir, broken) == []
        b.config(scratch_root=None)
        assert all(b.root not in d["paths"] for d in X.disks(b.top, b.sdir))
    finally:
        os.environ.clear()
        os.environ.update(old)


def t_unit_option(tmp):
    b = Box(tmp, "cli")
    unit, kept = b.unit("t", "01"), b.unit("t", "02")
    put(os.path.join(kept, "deep", X.scratch_clean.KEEP), "")

    def go(*args):
        r = subprocess.run([sys.executable, repo_path("hooks", "scratch_clean.py")] + list(args), capture_output=True,
                           text=True, encoding="utf-8", env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        return r.returncode, r.stdout

    rc, out = go(unit)
    assert rc == 1 and "--unit" in out and os.path.exists(unit), out                # the default depth is unchanged
    for bad, why in ((os.path.dirname(unit), "at least 1"), (os.path.join(b.key, "t"), "only a task's scratch"),
                     (kept, "marker"), (os.path.join(kept, "deep"), "marker"),
                     (repo_path("Tools", "Debug", "scratch", "x"), "--unit works only")):
        rc, out = go("--unit", bad)
        assert rc == 1 and why in out and "0 deleted" in out, (bad, out)
    marked = b.unit("t", "03")
    put(os.path.join(marked, X.scratch_clean.KEEP), "")
    rc, out = go(os.path.join(marked, "a.bin"))                                     # no --unit: the marker still holds
    assert rc == 1 and "marker" in out and os.path.exists(os.path.join(marked, "a.bin")), out
    rc, out = go("--unit", "")
    assert rc == 1 and "an empty path" in out, out
    rc, out = go("--unit", "--build", unit)
    assert rc == 1 and os.path.exists(unit), out
    rc, out = go("--unit", unit)
    assert rc == 0 and not os.path.exists(unit) and os.path.exists(kept), out


def t_gate(tmp):
    real, X.disks = X.disks, lambda *_a: []                                        # this machine's own disks say nothing here
    try:
        _gate(tmp)
    finally:
        X.disks = real


def _gate(tmp):
    b = Box(tmp, "gate")
    gate = load_gate(b.sdir)
    repo = os.path.join(b.top, "repo")
    os.makedirs(os.path.join(repo, ".git"))
    stamp_session(gate, b.sdir)
    base = scratch_root.resolve(b.sdir, repo)["base"]
    put(os.path.join(base, "T1", "scratch", "01-a", "big"), "x" * 5000)
    put(os.path.join(base, "T1", "scratch", "02-kept", "big"), "x" * 5000)
    put(os.path.join(base, "T1", "scratch", "02-kept", X.scratch_clean.KEEP), "")
    X.NOTE_MIN, X.NOTE_GROWN = 1000, 3000
    scratch_clean.used = lambda st: st.st_size                                      # block sizes differ per disk

    def text(r):
        return ((r or {}).get("hookSpecificOutput") or {}).get("additionalContext") or "" if isinstance(r, dict) else ""

    def wrote(name, task="T1", **extra):
        path = os.path.join(repo, "Memory", "tasks", task, name)
        return text(run_gate(gate, dict(file_tool(repo, "Write", path, event="PostToolUse"), **extra)))

    assert "01-a" not in wrote("progress.md")
    assert "01-a" not in wrote("HANDOFF.md", agent_id="sub1"), "a sub-agent was told"
    said = wrote("HANDOFF.md")
    assert "01-a" in said and "02-kept" not in said and "--unit" in said and X.scratch_clean.KEEP in said, said
    assert "01-a" not in wrote("RESULT.md"), "told twice"
    put(os.path.join(base, "T1", "scratch", "03-new", "big"), "x" * 5000)
    assert "03-new" in wrote("RESULT.md"), "grown, and not told again"
    put(os.path.join(base, "T2", "scratch", "01-b", "big"), "x" * 5000)
    said = text(run_gate(gate, bash(repo, "echo x > Memory/tasks/T2/RESULT.md", event="PostToolUse", response={})))
    assert "01-b" in said, said
    put(os.path.join(base, "T4", "scratch", "01-d", "big"), "x" * 5000)      # review B, B1: the commonest real form
    r = run_gate(gate, bash(repo, "R=Memory/tasks; T=\"$R/T4\"\necho x > ${T}/HANDOFF.md", event="PostToolUse", response={}))
    assert "01-d" in text(r), r
    assert gate.handoffs_written(b.sdir, "s1") == ["T1"], "the resume's stricter rule changed"
    t = time.time()                                                          # one-line HTML: 8.7 s before the fix
    gate.task_file_written(gate.DEFAULTS, "Bash", {"command": "cat > p.html <<'E'\n" + "<p>ab</p>" * 5700 + "\nE"}, "RESULT.md")
    assert time.time() - t < 2, "the redirect pattern is quadratic again: %.1f s" % (time.time() - t)
    shutil.rmtree(os.path.join(base, "T4", "scratch", "01-d"))                # cleaned as asked ...
    assert "scratch" not in wrote("HANDOFF.md", task="T4")
    put(os.path.join(base, "T4", "scratch", "02-e", "big"), "x" * 5000)       # ... so new scratch is news again (B3)
    assert "02-e" in wrote("HANDOFF.md", task="T4")
    put(os.path.join(base, "T3", "scratch", "01-c", "big"), "x" * 5000)
    with project_cfg(repo, scratch_note=False):
        assert "01-c" not in wrote("HANDOFF.md", task="T3")

    # the disk notice: every session and agent once per band, the owner's line once, a refusal carries it
    def low(pct):
        X.disks = lambda *_a: [{"paths": [repo], "total": 1000 * GIB, "free": pct * 10 * GIB}]

    low(31)
    assert "DISK SPACE" not in text(run_gate(gate, bash(repo, "ls")))
    low(28)
    r = run_gate(gate, bash(repo, "ls"))
    assert "DISK SPACE" in text(r) and "codex_clean.py" in text(r) and "scratch_clean.py" in text(r), r
    assert "磁碟空間不足" in r.get("systemMessage", "") and decision(r) is None, r
    assert "DISK SPACE" not in text(run_gate(gate, bash(repo, "ls")))
    r = run_gate(gate, dict(bash(repo, "ls"), agent_id="sub1"))
    assert "DISK SPACE" in text(r) and "磁碟" not in (r.get("systemMessage") or ""), r
    low(15)
    r = run_gate(gate, bash(repo, "git add -A"))
    assert decision(r) == "deny" and "DISK SPACE" in reason(r), r
    with project_cfg(repo, disk_note=False):
        low(5)
        assert "DISK SPACE" not in text(run_gate(gate, bash(repo, "ls")))
    real_cm, gate.claude_mem_project = gate.claude_mem_project, lambda *_a, **_k: ("proj", "")     # that branch prints by itself
    r = run_gate(gate, {"hook_event_name": "PreToolUse", "tool_name": "mcp__plugin_claude-mem_mcp-search__search",
                        "cwd": repo, "session_id": "s1", "tool_use_id": "u1", "tool_input": {"query": "x"}})
    gate.claude_mem_project = real_cm
    assert "stop line" in text(r) and "停止作業" in r.get("systemMessage", "") and decision(r) != "deny", r
    with project_cfg(repo, disk_stop_pct=3, disk_warn_pct=[4]):
        assert "DISK SPACE" not in text(run_gate(gate, dict(bash(repo, "ls"), session_id="s1")))

    # 0.97.0's deletion is gone: whoever had switched it on hears it once, and nothing is started
    low(90)
    b.config(scratch_emergency="list")
    assert "不再自動刪除" not in (run_gate(gate, bash(repo, "ls")) or {}).get("systemMessage", "")
    b.config(scratch_emergency="delete", temp_expire="delete")
    r = run_gate(gate, bash(repo, "ls"))
    assert "不再自動刪除" in r.get("systemMessage", "") and "scratch_emergency、temp_expire" in r["systemMessage"], r
    assert "不再自動刪除" not in ((run_gate(gate, bash(repo, "ls")) or {}).get("systemMessage") or "")
    os.remove(os.path.join(b.sdir, "disk-delete-retired.told"))
    real_open, X.open = open, lambda p, *a, **k: (_ for _ in ()).throw(OSError(28, "full")) if str(p).endswith(".told") else real_open(p, *a, **k)
    try:
        assert X.retired(b.sdir) is None, "a full disk made the old-config line raise"
    finally:
        del X.open
    with open(repo_path("hooks", "disk_space.py"), encoding="utf-8") as f:
        source = f.read()
    for word in ("scratch_clean.delete", "os.remove", "unlink", "rmtree", "rmdir", "Popen", "subprocess"):
        assert word not in source, "the reminder module can delete or start something: " + word


def main():
    fresh_scratch()
    saved = os.environ.get("CLAUDE_DISPATCH_DIR")
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="dg-disk-"))
    try:
        t_bands()
        t_notice()
        t_disks(tmp)
        t_unit_option(tmp)
        t_gate(tmp)
    finally:
        if saved is None:
            os.environ.pop("CLAUDE_DISPATCH_DIR", None)
        else:
            os.environ["CLAUDE_DISPATCH_DIR"] = saved
        shutil.rmtree(tmp, ignore_errors=True)
    print("ok - disk_space: every session and agent told once per band (30/20/10 % free), hourly at the stop line, with HANDOFF.md before "
          "stopping; nothing is refused, started or deleted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
