#!/usr/bin/env python3
"""0.97.0: hooks/scratch_expire.py - who is told about scratch, and what the program may delete by itself.

    python Tools/Debug/test_scratch_expire.py

ADR Memory/tasks/20261225-120541-cache-disk-expiry. ⛔ A DELETER IS TESTED FOR WHAT IT MUST KEEP FIRST.
⚠ Fixtures live in a private temp folder OUTSIDE the repository: a scratch_root below Tools/Debug/scratch has a folder
named `scratch` in it, which the validation refuses. ⚠ A file's ctime cannot be set back, and the age rule reads it, so
old things are made by moving the CLOCK ten days ahead, and fresh ones by a modification time close to that clock.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _debugpaths import fresh_scratch, repo_path  # noqa: E402
from test_guards import bash, decision, file_tool, load_gate, project_cfg, reason, run_gate, stamp_session  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import scratch_clean  # noqa: E402
import scratch_expire as X  # noqa: E402
import scratch_root  # noqa: E402

WIN = os.name == "nt"
REAL = time.time()
NOW = REAL + 10 * X.DAY
GIB = X.GIB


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

    def low(self, ago=7000, told=None):
        """The disk has been low since `ago` seconds before NOW, and the sessions were told `told` seconds before NOW."""
        X._write(os.path.join(self.sdir, X.STATE), json.dumps({"low_since": NOW - ago, "run_at": NOW - 100}))
        X.mark_told(self.sdir, int(NOW - ago), NOW - (ago if told is None else told))

    def log(self):
        try:
            with open(os.path.join(self.sdir, X.LOG), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def run(self, at, free):
        return X.run(self.sdir, clock=lambda: at, free=free)


def names(rows):
    return [r[2].replace("\\", "/").split("/scratch/")[-1] for r in rows]


def t_what_is_old(tmp):
    b = Box(tmp, "old")
    cut = NOW - 3 * X.DAY
    b.unit("t1", "02-second", REAL + 3600)
    b.unit("t1", "01-first")
    b.unit("t1", "03-fresh", NOW - X.DAY)
    put(os.path.join(b.key, "t1", "scratch", "stray.txt"), mtime=REAL + 7200)
    put(os.path.join(b.key, "t1", "outside.log"))                       # not under scratch/
    b.unit("kept-task", "01"), put(os.path.join(b.key, "kept-task", X.scratch_clean.KEEP), "")
    b.unit("kept-top", "01"), put(os.path.join(b.key, "kept-top", "scratch", X.scratch_clean.KEEP), "")
    put(os.path.join(b.unit("t2", "kept-unit"), X.scratch_clean.KEEP), "")
    put(os.path.join(b.unit("t2", "kept-deep"), "sub", X.scratch_clean.KEEP), "")
    if not WIN:
        s = socket.socket(socket.AF_UNIX)
        here = os.getcwd()
        os.chdir(b.unit("t2", "with-socket"))                           # a socket path has a ~100 character limit
        s.bind("s")
        os.chdir(here)
        s.close()
        victim = b.unit("elsewhere", "01", NOW)                         # fresh, so never listed by itself
        os.symlink(os.path.dirname(os.path.dirname(victim)), os.path.join(b.key, "linked-task"))
        os.symlink(victim, os.path.join(b.key, "t2", "scratch", "a-link"))
    got = names(X.units(b.root, cut))
    want = ["01-first", "02-second", "stray.txt"]
    assert [n for n in got if n != "a-link"] == want, got               # oldest first, and nothing kept or fresh
    if not WIN:
        assert "a-link" in got, got                                     # its own age; removed as a link, below
        X._delete(b.sdir, os.path.join(b.key, "t2", "scratch", "a-link"), cut, NOW, "emergency")
        assert os.path.exists(os.path.join(victim, "a.bin")) and "DELETED" in b.log(), b.log()
    else:                                                               # a junction goes as a link, its target stays
        victim = b.unit("elsewhere", "01", NOW)
        for link in (os.path.join(b.key, "t2", "scratch", "a-link"), os.path.join(b.unit("t2", "holds-link"), "j")):
            subprocess.run(["cmd", "/c", "mklink", "/J", link, victim], check=True, capture_output=True)
        # a volume mounted at a folder is a reparse point too, with the parent's st_dev: skipped, never unmounted
        # (what readlink says of a real one, with and without the long-path prefix: WIN review, probe_vhd.py)
        real_read = os.readlink
        os.readlink = lambda p, **k: "\\\\?\\Volume{c9d43143-0000-0000-0000-010000000000}\\" \
            if str(p).endswith(("a-link", "\\j")) else real_read(p, **k)
        try:
            assert not {"a-link", "holds-link"} & set(names(X.units(b.root, cut))), "a mount point was listed"
            for p in (link, os.path.dirname(link)):
                try:
                    scratch_clean.delete(p, False, {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []})
                    raise AssertionError("the delete unmounted a volume")
                except OSError as exc:
                    assert "another volume" in str(exc) and os.path.lexists(link), exc
        finally:
            os.readlink = real_read
        assert {"a-link", "holds-link"} <= set(names(X.units(b.root, cut)))
        X._delete(b.sdir, os.path.join(b.key, "t2", "scratch", "a-link"), cut, NOW, "emergency")
        X._delete(b.sdir, os.path.dirname(link), cut, NOW, "emergency")
        assert os.path.exists(os.path.join(victim, "a.bin")) and not os.path.lexists(os.path.dirname(link)), b.log()
    # review B1: an old modification time on something copied a second ago is not an old thing
    copied = b.unit("t3", "just-copied", REAL - 20 * X.DAY)
    os.utime(copied, (REAL - 20 * X.DAY,) * 2)
    s = scratch_clean.scan(copied)
    assert REAL - s["newest"] < 600, "age from mtime alone: %r" % s
    # a sparse file counts by what it takes on the disk (a real "37 GiB" folder took 93 MB)
    if not WIN:
        with open(put(os.path.join(b.key, "t3", "scratch", "sparse", "f")), "wb") as f:
            f.truncate(GIB)
        assert scratch_clean.scan(os.path.join(b.key, "t3", "scratch", "sparse"))["bytes"] < GIB / 10
    # review B3: another volume mounted inside is not entered, by the scan or by the delete
    real_lstat, inner = os.lstat, os.path.join(b.unit("t4", "mounted"), "mnt")
    put(os.path.join(inner, "theirs.txt"))

    class Other(object):
        def __init__(self, st):
            self._st = st

        def __getattr__(self, k):
            return -1 if k == "st_dev" else getattr(self._st, k)

    os.lstat = lambda p, *a, **k: Other(real_lstat(p, *a, **k)) if str(p).rstrip("/\\").endswith("mnt") \
        else real_lstat(p, *a, **k)
    try:
        assert scratch_clean.scan(os.path.dirname(inner))["foreign"]
        assert "mounted" not in names(X.units(b.root, cut))
        try:
            scratch_clean.delete(os.path.dirname(inner), False, {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []})
            raise AssertionError("the delete crossed into another volume")
        except OSError as exc:
            assert "another volume" in str(exc), exc
    finally:
        os.lstat = real_lstat
    assert os.path.exists(os.path.join(inner, "theirs.txt"))
    # ... nor when the volume is mounted AT the unit, at `scratch`, or at a temp entry (code review A, A1)
    at_unit = os.path.join(b.key, "t5", "scratch", "mnt")
    put(os.path.join(at_unit, "theirs.txt"))
    session = os.path.join(b.top, "tmp5", "claude-501", "-p", "mnt")
    put(os.path.join(session, "theirs.txt"))
    put(os.path.join(b.top, "tmp5", "claude-501", "mnt", "session", "theirs.txt"))       # and at a project
    os.lstat = lambda p, *a, **k: Other(real_lstat(p, *a, **k)) if "mnt" in str(p) else real_lstat(p, *a, **k)
    try:
        assert "mnt" not in names(X.units(b.root, cut))
        assert X.temp_entries(os.path.join(b.top, "tmp5"), NOW - 7 * X.DAY) == []
        try:
            scratch_clean.delete(at_unit, False, {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []})
            raise AssertionError("the delete emptied a volume mounted at the unit")
        except OSError as exc:
            assert "another volume" in str(exc), exc
        os.lstat = lambda p, *a, **k: Other(real_lstat(p, *a, **k)) if "t5" + os.sep + "scratch" in str(p) \
            else real_lstat(p, *a, **k)
        try:
            scratch_clean.check(at_unit, unit=True)
            raise AssertionError("a volume mounted at `scratch` was accepted")
        except scratch_clean.Refused as why:
            assert "another volume" in str(why), why
    finally:
        os.lstat = real_lstat


def t_wait():
    """Review B5: only consecutive runs count towards the hour."""
    t = 1000000.0
    assert X.low_since({}, False, t) is None
    assert X.low_since({}, True, t) == t
    st = {"low_since": t, "run_at": t + 1800}
    assert X.low_since(st, True, t + 3700) == t
    assert X.low_since(st, True, t + 1800 + X.GAP + 1) == t + 1800 + X.GAP + 1, "a night with no sessions counted"
    assert X.low_since(st, True, t + 1700) == t + 1700, "a clock that went back counted"
    assert X.low_since(st, False, t + 1900) is None


def t_emergency(tmp):
    b = Box(tmp, "emergency", scratch_emergency="delete")
    paths = [b.unit("t", "%02d" % i, REAL + i * 3600) for i in range(6)]
    fresh, kept = b.unit("t", "fresh", NOW), b.unit("t", "kept")
    put(os.path.join(kept, X.scratch_clean.KEEP), "")

    def free(_root):                                                    # every unit frees 10 GiB; starts at 25
        return 25 * GIB + 10 * GIB * sum(not os.path.exists(p) for p in paths)

    since = b.run(NOW, free)["low_since"]
    b.run(NOW + 6000, free)
    assert all(map(os.path.exists, paths)), "deleted although nobody was ever told (code review A, S1)"
    X.mark_told(b.sdir, since, NOW + 6000)
    b.run(NOW + 9500, free)
    assert all(map(os.path.exists, paths)), "deleted before the hour was over"
    st = b.run(NOW + 9700, free)
    assert [os.path.exists(p) for p in paths] == [False] * 3 + [True] * 3, b.log()      # 25 -> 55, over 50: stop
    assert os.path.exists(fresh) and os.path.exists(kept)
    assert st["emergency"]["units"] == 3 and b.log().count(" DELETED emergency") == 3, b.log()
    assert b.run(NOW + 13000, free)["low_since"] is None

    # nothing is deleted where the root is not usable any more, even with the emergency already running
    b = Box(tmp, "unmounted", scratch_emergency="delete")
    p = b.unit("t", "01")
    b.low()
    os.remove(os.path.join(b.root, scratch_root.MARKER))
    b.run(NOW, lambda _r: GIB)
    assert os.path.exists(p), b.log()

    # the marker vanishing MID-RUN stops it too: check() asks again before every unit
    b = Box(tmp, "midrun", scratch_emergency="delete")
    two = [b.unit("t", "01"), b.unit("t", "02", REAL + 3600)]
    b.low()

    def unmount(_root):
        if not os.path.exists(two[0]) and os.path.exists(os.path.join(b.root, scratch_root.MARKER)):
            os.remove(os.path.join(b.root, scratch_root.MARKER))
        return GIB

    b.run(NOW, unmount)
    assert not os.path.exists(two[0]) and os.path.exists(two[1]) and "SKIPPED emergency" in b.log(), b.log()

    # deleting that frees nothing stops, once, and stays stopped for this low period
    real_used, scratch_clean.used = scratch_clean.used, lambda st: st.st_size       # block sizes differ per disk
    b = Box(tmp, "stalled", scratch_emergency="delete")
    three = [b.unit("t", "0%d" % i, REAL + i * 60) for i in range(3)]
    b.low()
    keep_bytes, X.STALL_BYTES = X.STALL_BYTES, 150                      # units of 100 bytes
    try:
        st = b.run(NOW, lambda _r: GIB)
        assert st.get("stalled") and [os.path.exists(p) for p in three] == [False, False, True], b.log()
        b.run(NOW + 3600, lambda _r: GIB)
        late = NOW + 3600 + 5 * X.GAP                                   # a night later: still the same full disk (S8)
        X.mark_told(b.sdir, b.run(late, lambda _r: GIB)["low_since"], late)
        b.run(late + 3700, lambda _r: GIB)
        assert os.path.exists(three[2]) and b.log().count("STOPPED emergency") == 1, b.log()
    finally:
        X.STALL_BYTES, scratch_clean.used = keep_bytes, real_used


    # switched off while it runs: stops before the next unit (S3)
    b = Box(tmp, "switched", scratch_emergency="delete")
    two = [b.unit("t", "01"), b.unit("t", "02", REAL + 3600)]
    b.low()

    def off(_root):
        if not os.path.exists(two[0]):
            b.config(scratch_emergency="off")
        return GIB

    b.run(NOW, off)
    assert not os.path.exists(two[0]) and os.path.exists(two[1]), b.log()


def t_changed_meanwhile(tmp):
    """What happens to a path between the listing and the last byte."""
    b = Box(tmp, "race")
    cut = NOW - 3 * X.DAY
    unit = b.unit("t", "01")
    os.link(os.path.join(unit, "a.bin"), os.path.join(unit, "b.bin"))   # one name deleted renews the other's ctime
    time.sleep(0.05)                                                    # so that the cutoff is later than both ctimes
    gone = X._delete(b.sdir, unit, time.time() - 0.01, NOW, "x")
    assert gone and gone[1] and not os.path.exists(unit), "stopped by its own hard link: " + b.log()
    unit = b.unit("t", "02")
    put(os.path.join(unit, "new.txt"), mtime=NOW)
    tally = {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []}
    try:
        scratch_clean.delete(unit, False, tally, cut)
        raise AssertionError("a file written during the delete was deleted (S2)")
    except OSError as exc:
        assert "was written while" in str(exc) and os.path.exists(os.path.join(unit, "new.txt")), exc
    if not WIN:                                                         # the task became a link after the listing (S5)
        theirs = b.unit("real-task", "03")
        os.symlink(os.path.join(b.key, "real-task"), os.path.join(b.key, "swapped"))
        assert X._delete(b.sdir, os.path.join(b.key, "swapped", "scratch", "03"), cut, NOW, "x") is None
        assert os.path.exists(os.path.join(theirs, "a.bin")), b.log()


def t_other_spelling(tmp):
    """The same folder in another letter case, on a disk that ignores case (A2, S4)."""
    b = Box(tmp, "spelling")
    if not os.path.isdir(b.root.replace("dg-root", "DG-Root")):
        print("     (this disk is case-sensitive: other spellings are other folders)")
        return
    home = os.path.join(b.top, "home")
    os.makedirs(home)
    bad = [os.path.join(b.top, "HOME"), b.root.replace("dg-root", "DG-Root"), os.path.join(b.top, "CACHE")]
    good, refused = X.temp_dirs(dict(X.settings(b.sdir), temp_expire_dirs=bad), home=home)
    assert good == [] and len(refused) == 3, (good, refused)
    kept = b.unit("t", "01")
    put(os.path.join(kept, X.scratch_clean.KEEP), "")
    for p in (kept, os.path.join(kept, "a.bin")):
        try:
            scratch_clean.check(p.replace("dg-root", "DG-Root"), unit=True)
            raise AssertionError("another spelling got past the keep marker: " + p)
        except scratch_clean.Refused as why:
            assert "marker" in str(why), why


def t_modes(tmp):
    for mode in (None, "DELETE", "yes", True, "off"):                   # the default, typos, off: nothing goes
        b = Box(tmp, "mode-%s" % mode, **({} if mode is None else {"scratch_emergency": mode}))
        p = b.unit("t", "01")
        b.low()
        b.run(NOW, lambda _r: GIB)
        assert os.path.exists(p), "mode %r deleted" % (mode,)
        listed = os.path.exists(os.path.join(b.sdir, X.LIST))
        assert listed == (mode != "off"), (mode, listed)
        if listed:
            with open(os.path.join(b.sdir, X.LIST), encoding="utf-8") as f:
                assert p in f.read()
    cfg = X.settings(Box(tmp, "bad", scratch_low_gib="x", scratch_min_age_days=0, scratch_target_gib=5,
                         temp_expire_dirs="notalist").sdir)
    assert (cfg["scratch_low_gib"], cfg["scratch_min_age_days"], cfg["scratch_target_gib"]) == (30, 3, 30), cfg
    assert cfg["temp_expire_dirs"] == [] and cfg["temp_expire"] == "list", cfg


def t_temp(tmp):
    b = Box(tmp, "temp")
    t = os.path.join(b.top, "tmpdir")
    old = [os.path.dirname(put(os.path.join(t, "old-dir", "sub", "a"))), put(os.path.join(t, "old.txt"))]
    old[0] = os.path.join(t, "old-dir")
    live = put(os.path.join(t, "tool-cache", "old-part", "a"))           # a live tool's folder with an old half
    put(os.path.join(t, "tool-cache", "new"), mtime=NOW)
    sess = os.path.join(t, "claude-501", "-proj")
    gone = os.path.join(sess, "session-old")
    put(os.path.join(gone, "scratchpad", "a"))
    pad = os.path.join(sess, "session-live", "scratchpad")               # review B4: old inside a fresh session
    os.makedirs(pad)
    put(os.path.join(sess, "session-live", "tasks", "x.output"), mtime=NOW)
    marked = os.path.dirname(put(os.path.join(t, "marked", X.scratch_clean.KEEP), ""))
    keep = [live, pad, marked, put(os.path.join(t, "tool.lock")), put(os.path.join(t, "daemon.pid"))]
    b.config(temp_expire_dirs=[t])
    b.run(NOW, lambda _r: 100 * GIB)                                     # default mode: a list, nothing else
    assert all(map(os.path.exists, old + [gone] + keep)), b.log()
    with open(os.path.join(b.sdir, "temp-" + X.LIST), encoding="utf-8") as f:
        text = f.read()
    assert "3 entries" in text and gone in text and pad not in text, text
    b.config(temp_expire_dirs=[t], temp_expire="delete")
    b.run(NOW + 60, lambda _r: 100 * GIB)                                # the changed mode does not wait for tomorrow
    assert not any(map(os.path.exists, old + [gone])) and all(map(os.path.exists, keep)), b.log()
    again = put(os.path.join(t, "again.txt"))
    b.run(NOW + 3600, lambda _r: 100 * GIB)
    assert os.path.exists(again), "walked twice in one day"

    home = os.path.join(b.top, "home")
    os.makedirs(os.path.join(home, "repo", ".git"))
    os.makedirs(os.path.join(home, "repo", "tmp"))
    os.makedirs(os.path.join(home, "ok"))
    bad = [os.path.abspath(os.sep), home, b.top, b.root, os.path.dirname(b.root), b.key, "relative/dir",
           os.path.join(home, "missing"), os.path.join(home, "repo"), os.path.join(home, "repo", "tmp"), os.path.join(home, "ok", "..", "ok")]
    if not WIN:
        os.symlink(os.path.join(home, "ok"), os.path.join(home, "link"))
        bad += [os.path.join(home, "link"), os.path.join(home, "link") + "/", os.path.join(home, "link") + "/."]
    good, refused = X.temp_dirs(dict(X.settings(b.sdir), temp_expire_dirs=bad + [os.path.join(home, "ok")]), home=home)
    assert good == [os.path.realpath(os.path.join(home, "ok"))] and [r[0] for r in refused] == bad, (good, refused)


def t_one_at_a_time(tmp):
    b = Box(tmp, "lock")
    lock = put(os.path.join(b.sdir, X.LOCK), "")
    assert b.run(NOW, lambda _r: 100 * GIB) is None, "two runs at once"
    os.utime(lock, (REAL - 2 * X.LOCK_STALE,) * 2)
    assert b.run(NOW, lambda _r: 100 * GIB) is not None and not os.path.exists(lock)
    mine = X._Lock(b.sdir)
    assert mine.take()
    put(lock, "another run took it over")
    mine.drop()
    assert os.path.exists(lock), "a run removed another run's lock"
    os.remove(lock)
    mark = os.path.join(b.sdir, X.SPAWN)

    def due(age, **state):
        os.utime(put(mark, ""), (REAL - age,) * 2)
        X._write(os.path.join(b.sdir, X.STATE), json.dumps(state))
        return X.due(b.sdir, REAL)

    assert not due(X.EVERY_WAITING - 5, low_since=REAL - 60) and due(X.EVERY_WAITING + 5, low_since=REAL - 60)
    assert not due(X.EVERY - 5) and due(X.EVERY + 5) and not X.due(b.sdir, REAL)
    put(os.path.join(b.sdir, "config.json"), "{}")
    assert not due(10 * X.EVERY), "a machine with nothing configured forked the job"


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
    b = Box(tmp, "gate")
    gate = load_gate(b.sdir)
    forks = []
    gate.subprocess = type("S", (), dict(vars(subprocess), Popen=lambda *a, **k: forks.append((a, k))))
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

    # the nearly-full notice: every session and agent once, the owner's line once, a refusal carries it
    forked = [a for a in forks if "scratch_expire.py" in str(a)]
    assert len(forked) == 1 and forked[0][0][0][-1] == "--run", forks       # one fork for all the calls above

    def low(at, **st):
        X._write(os.path.join(b.sdir, X.STATE), json.dumps(dict({"low_since": at, "run_at": time.time(),
                                                                 "root": b.root}, **st)))

    X.free_bytes, real_free = (lambda _p: 12 * GIB), X.free_bytes
    try:
        low(REAL - 60)
        r = run_gate(gate, bash(repo, "ls"))
        assert "nearly full - 12 GiB" in text(r) and "Nothing is deleted automatically" in text(r), r
        assert "剩 12 GiB" in r.get("systemMessage", "") and decision(r) is None, r
        assert X.told_at(b.sdir, REAL - 60) is not None, "the hour before deleting never starts"
        assert "nearly full" not in text(run_gate(gate, bash(repo, "ls")))
        r = run_gate(gate, dict(bash(repo, "ls"), agent_id="sub1"))
        assert "nearly full" in text(r) and "剩" not in (r.get("systemMessage") or ""), r
        low(REAL - 30)                                                      # a new low period
        r = run_gate(gate, bash(repo, "git add -A"))
        assert decision(r) == "deny" and "nearly full" in reason(r), r
        with project_cfg(repo, scratch_emergency="delete"):                 # ⛔ a repository cannot switch it on
            low(REAL - 20)
            assert "Nothing is deleted automatically" in text(run_gate(gate, bash(repo, "ls")))
        b.config(scratch_emergency="delete")
        low(REAL - 10)
        assert "deletes the scratch units untouched for 3 days" in text(run_gate(gate, bash(repo, "ls")))
        low(REAL - 10, stalled=True)                                        # B2: already told, but this is news
        r = run_gate(gate, bash(repo, "ls"))
        assert "Automatic deletion stopped" in text(r) and "已停止" in r["systemMessage"], r
        assert "stopped" not in text(run_gate(gate, bash(repo, "ls")))
        low(REAL - 9)                                                       # B6: the claude-mem branch prints by itself
        real_cm, gate.claude_mem_project = gate.claude_mem_project, lambda *_a, **_k: ("proj", "")
        r = run_gate(gate, {"hook_event_name": "PreToolUse", "tool_name": "mcp__plugin_claude-mem_mcp-search__search",
                            "cwd": repo, "session_id": "s1", "tool_use_id": "u1", "tool_input": {"query": "x"}})
        gate.claude_mem_project = real_cm
        assert "nearly full" in text(r) and "剩 12 GiB" in r.get("systemMessage", ""), r
        low(REAL - 5, run_at=time.time() - 3 * X.GAP)                       # nobody checked for hours: say nothing
        assert "nearly full" not in text(run_gate(gate, bash(repo, "ls")))
        X.free_bytes = lambda _p: 90 * GIB
        low(REAL - 4)
        assert "nearly full" not in text(run_gate(gate, bash(repo, "ls"))), "told although it has recovered"
    finally:
        X.free_bytes = real_free


def main():
    fresh_scratch()
    saved = os.environ.get("CLAUDE_DISPATCH_DIR")
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="dg-exp-"))
    try:
        t_what_is_old(tmp)
        t_wait()
        t_emergency(tmp)
        t_changed_meanwhile(tmp)
        t_other_spelling(tmp)
        t_modes(tmp)
        t_temp(tmp)
        t_one_at_a_time(tmp)
        t_unit_option(tmp)
        t_gate(tmp)
    finally:
        if saved is None:
            os.environ.pop("CLAUDE_DISPATCH_DIR", None)
        else:
            os.environ["CLAUDE_DISPATCH_DIR"] = saved
        shutil.rmtree(tmp, ignore_errors=True)
    print("ok - scratch_expire: only whole units nobody touched or marked, oldest first, only in `delete` mode, only "
          "after an hour of consecutive low runs; temp entries whole or not at all; each session told once")
    return 0


if __name__ == "__main__":
    sys.exit(main())
