#!/usr/bin/env python3
"""0.99.0: codex_clean.py - a project's session deletes its own old Codex sessions and images, and nothing else.

    python Tools/Debug/test_codex_clean.py

ADR Memory/tasks/20261226-092738-codex-log-prune/. Fake homes and a FAKE `codex app-server` (this file with
`app-server` as its argument). No real Codex, no real ~/.codex: HOME, USERPROFILE and CODEXSWITCH_ROOT all point into a
private temp folder OUTSIDE the repository: a scratch_root below Tools/Debug/scratch has a folder named `scratch` in its path and is refused.
"""

import contextlib
import io
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))


def fake_server():
    """thread/delete as measured on the real one: removes the log and its descendants' logs, never the images."""
    home = os.environ["CODEX_HOME"]
    logs, below = {}, {}
    for d, _s, fs in os.walk(os.path.join(home, "sessions")):
        for f in fs:
            logs[f[-42:-6]] = os.path.join(d, f)
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    below.setdefault(json.loads(fh.readline())["payload"].get("parent_thread_id"), []).append(f[-42:-6])
            except (ValueError, KeyError, UnicodeError):
                pass

    def drop(i):
        for c in below.get(i, []):
            drop(c)
        if os.path.exists(logs[i]):
            os.remove(logs[i])

    def flag(name):
        return os.path.exists(os.path.join(home, name))
    with open(os.path.join(home, "asked.txt"), "a", encoding="utf-8") as out:
        for line in sys.stdin:
            m = json.loads(line)
            if "id" not in m:
                continue
            r = {"id": m["id"], "result": {}}
            if m["method"] == "thread/delete":
                i = m["params"]["threadId"]
                pics = os.path.join(home, "generated_images", i)
                out.write("%s images-gone=%s\n" % (i, not os.path.exists(pics)))
                out.flush()
                if flag("hang"):
                    time.sleep(60)
                if flag("die-after"):
                    drop(i)
                if flag("die") or flag("die-after"):
                    return
                if flag("locked-" + i):
                    r = {"id": m["id"], "error": {"code": -1, "message": "thread %s already has an active writer" % i}}
                elif not flag("lie"):
                    drop(i)
            print(json.dumps({"method": "noise"}), flush=True)
            print(json.dumps(r), flush=True)


if __name__ == "__main__" and sys.argv[1:] == ["app-server"]:
    fake_server()
    sys.exit(0)

sys.path.insert(0, HERE)
from _debugpaths import repo_path  # noqa: E402

sys.path.insert(0, repo_path("hooks"))
import codex_clean  # noqa: E402
import codexswitch  # noqa: E402
import scratch_root  # noqa: E402

FAILS = []
NOW = time.time()
DAY = 86400


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class World(object):
    """A machine: a home folder, two Codex homes, a scratch root, projects alpha and beta."""

    def __init__(self, base, name):
        self.top = os.path.realpath(os.path.join(base, name))
        shutil.rmtree(self.top, ignore_errors=True)
        self.user = os.path.join(self.top, "user")
        self.sdir = os.path.join(self.top, "state")
        self.home, self.acct = os.path.join(self.user, ".codex"), os.path.join(self.top, "accts", "one")
        self.work, self.sroot = os.path.join(self.user, "work"), os.path.join(self.top, "cache")
        for d in (self.home, self.acct, self.sdir, self.sroot):
            os.makedirs(d)
        for h in (self.home, self.acct):
            self.db(h)
        open(os.path.join(self.sroot, scratch_root.MARKER), "w").close()
        self.write(os.path.join(self.sdir, "config.json"), json.dumps({"scratch_root": self.sroot}))
        self.write(os.path.join(self.top, "accts", "registry.json"),
                   json.dumps({"next_id": 2, "accounts": [{"id": 1, "name": "one", "dir": self.acct}]}))
        self.alpha, self.beta = self.repo("alpha"), self.repo("beta")

    @staticmethod
    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def repo(self, name):
        path = os.path.join(self.work, name)
        os.makedirs(path)
        subprocess.run(["git", "init", "-q", path], check=True, stdin=subprocess.DEVNULL)
        base = os.path.join(self.sroot, scratch_root.repo_key(path))
        self.write(os.path.join(base, scratch_root.OWNER_FILE), os.path.realpath(path))
        return path

    @staticmethod
    def db(home, edges=()):
        con = sqlite3.connect(os.path.join(home, "state_5.sqlite"))
        con.execute("create table if not exists thread_spawn_edges (parent_thread_id text, child_thread_id text, status text)")
        con.executemany("insert into thread_spawn_edges values (?,?,'x')", edges)
        con.commit()
        con.close()

    def scratch(self, repo):
        return os.path.join(self.sroot, scratch_root.repo_key(repo), "t", "scratch", "01")

    def log(self, cwd, days, home=None, source="exec", first=None, touched=None, images=None, body="x", **more):
        """One rollout `days` days old; returns its id. `images`: days since its image folder was touched."""
        home, i = home or self.home, str(uuid.uuid4())
        t = NOW - days * DAY
        path = os.path.join(home, "sessions", *time.strftime("%Y %m %d", time.localtime(t)).split(),
                            "rollout-2026-01-01T00-00-00-%s.jsonl" % i)
        payload = dict({"id": i, "cwd": cwd, "source": source}, **more)
        self.write(path, (json.dumps({"type": "session_meta", "payload": payload}) if first is None else first) + "\n" + body + "\n")
        t = NOW - (days if touched is None else touched) * DAY
        os.utime(path, (t, t))
        if images is not None:
            self.pic(i, images, home)
        return i

    def pic(self, i, days, home=None):
        p = os.path.join(home or self.home, "generated_images", i, "a.png")
        self.write(p, "png" * 1000)
        for q in (p, os.path.dirname(p)):
            os.utime(q, (NOW - days * DAY,) * 2)

    def days(self, home=None):
        """Three recent days with records of another project, so that everything older is old."""
        return [self.log(self.beta, d, home) for d in (0, 1, 2)]

    def has(self, i, home=None):
        return any(i in f for _d, _s, fs in os.walk(os.path.join(home or self.home, "sessions")) for f in fs)

    def pics(self, i, home=None):
        return os.path.isdir(os.path.join(home or self.home, "generated_images", i))

    def asked(self, home=None):
        try:
            with open(os.path.join(home or self.home, "asked.txt"), encoding="utf-8") as fh:
                return fh.read().split("\n")[:-1]
        except OSError:
            return []

    def run(self, *args, **kw):
        """main() inside `cwd` (default: alpha). (exit code or refusal text, output)"""
        env = {"HOME": self.user, "USERPROFILE": self.user, "CLAUDE_DISPATCH_DIR": self.sdir,
               "CODEXSWITCH_ROOT": os.path.join(self.top, "accts")}
        old, here, buf = dict(os.environ), os.getcwd(), io.StringIO()
        real, codexswitch.codex_bin = codexswitch.codex_bin, lambda: os.path.abspath(__file__)
        ctime, codex_clean.scratch_clean.scan = codex_clean.scratch_clean.scan, _scan_by_mtime
        try:
            os.environ.pop("CODEX_HOME", None)
            os.environ.update(env)
            os.environ.update(kw.get("env") or {})
            os.chdir(kw.get("cwd") or self.alpha)
            with contextlib.redirect_stdout(buf):
                try:
                    rc = codex_clean.main(list(args))
                except SystemExit as exc:
                    rc = exc.code
        finally:
            os.chdir(here)
            os.environ.clear()
            os.environ.update(old)
            codexswitch.codex_bin = real
            codex_clean.scratch_clean.scan = ctime
        return rc, buf.getvalue()


_SCAN = codex_clean.scratch_clean.scan


def _scan_by_mtime(path, cutoff=None, deadline=None):
    """A test cannot set a file's ctime, which the real scan also counts: put the mtime in its place."""
    s = _SCAN(path, cutoff, deadline)
    s["newest"] = max(os.lstat(os.path.join(d, n)).st_mtime for d, ds, fs in os.walk(path) for n in ["."] + ds + fs)
    return s


_DELETE = codex_clean.scratch_clean.delete


def _delete_by_mtime(path, dry, tally, cutoff=None):
    """The same for a delete's cutoff: every file here was made a moment ago."""
    if cutoff is None or _scan_by_mtime(path)["newest"] > cutoff:
        raise OSError("%s was written while its folder was being deleted" % path)
    _DELETE(path, dry, tally)


codex_clean.scratch_clean.delete = _delete_by_mtime


@contextlib.contextmanager
def before_delete(action):
    """Run `action(plan)` between the scan and the delete, as another program would."""
    real = codex_clean.execute

    def late(p, *a):
        action(p)
        return real(p, *a)
    codex_clean.execute = late
    try:
        yield
    finally:
        codex_clean.execute = real


@contextlib.contextmanager
def patched(where, name, value):
    real = getattr(where, name)
    setattr(where, name, value)
    try:
        yield
    finally:
        setattr(where, name, real)


def t_whose(base):
    w = World(base, "whose")
    w.days()
    os.makedirs(os.path.join(w.alpha, "sub", "nested"))
    subprocess.run(["git", "init", "-q", os.path.join(w.alpha, "sub", "nested")], check=True, stdin=subprocess.DEVNULL)
    tree = os.path.join(w.alpha, ".claude", "worktrees", "w1")
    w.write(os.path.join(tree, ".git"), "gitdir: %s\n" % os.path.join(w.alpha, ".git", "worktrees", "w1"))
    module = os.path.join(w.alpha, "lib", "module")
    w.write(os.path.join(module, ".git"), "gitdir: ../../.git/modules/lib/module\n")
    mine = [w.log(w.alpha, 9), w.log(os.path.join(w.alpha, "gone", "dir"), 9), w.log(w.scratch(w.alpha), 9), w.log(tree, 9)]
    other = {"another project": w.log(w.beta, 9, images=9), "another project's scratch": w.log(w.scratch(w.beta), 9, images=9),
             "a name that only starts the same": w.log(w.alpha + "-two", 9), "the folder above": w.log(w.work, 9),
             "a scratch key that only starts the same": w.log(os.path.join(
                 w.sroot, scratch_root.repo_key(w.alpha) + "-two", "t"), 9),
             "a submodule": w.log(module, 9),
             "a nested repository": w.log(os.path.join(w.alpha, "sub", "nested"), 9), "the home folder": w.log(w.user, 9),
             "no cwd": w.log(None, 9), "a relative cwd": w.log("alpha", 9),
             "an unreadable first line": w.log(w.alpha, 9, first="{broken"),
             "a first line with another id": w.log(w.alpha, 9, first=json.dumps(
                 {"payload": {"id": str(uuid.uuid4()), "cwd": w.alpha, "source": "exec"}}))}
    orphan = str(uuid.uuid4())
    w.pic(orphan, 30)
    rc, out = w.run()
    check(rc == 0 and all(w.has(i) for i in mine) and "4 sessions and 0 image folders would go" in out and not w.asked(),
          "list: names 4 sessions, deletes nothing, starts no Codex")
    rc, out = w.run("--delete")
    check(rc == 0 and not any(w.has(i) for i in mine), "delete: the project, a folder that is gone, its scratch, its worktree")
    for what, i in other.items():
        check(w.has(i), "whose: kept - %s" % what)
    check(w.pics(other["another project"]) and w.pics(other["another project's scratch"]), "whose: other projects' images stay")
    check(w.pics(orphan), "whose: images without a session log have no known owner and stay")
    with open(os.path.join(w.sdir, codex_clean.LOG), encoding="utf-8") as fh:
        text = fh.read()
    check(all(i in text for i in mine) and "DONE" in text, "log: every deleted session is written down")


def ev(kind, turn=None, pad=0, **more):
    """One line of a rollout as Codex 0.169 writes it."""
    if kind == "session_meta":
        return json.dumps({"timestamp": "2026-01-01T00:00:00.000Z", "type": kind, "payload": more}, separators=(",", ":"))
    p = dict({"type": kind, "turn_id": turn}, **more)
    return json.dumps({"timestamp": "2026-01-01T00:00:00.000Z", "type": "event_msg", "payload": p, "pad": "p" * pad}, separators=(",", ":"))


def t_continued(base):
    w = World(base, "continued")
    w.days()
    big = 3 * 2 ** 20                                    # more than the part that is read from the end

    def log(*lines, **kw):
        return w.log(w.alpha, 9, body="\n".join(lines), **kw)
    start, end = ev("task_started", "a"), ev("task_complete", "a")
    again = [ev("task_started", "b"), ev("task_complete", "b")]
    quoted = json.dumps({"type": "response_item", "payload": {"text": again[0] + ev("user_message")}})
    gone = {"one turn": log(start, end), "one turn, long": log(start, ev("other", pad=big), end),
            "one turn, aborted": log(start, ev("turn_aborted", "a")),
            "cut off before its end": log(start, ev("other")), "cut off, long": log(start, ev("other", pad=big), ev("other")),
            "a text that quotes a second turn": log(start, quoted, ev("other"))}
    sub = {"subagent": {}}
    first, second = log(start, end), log(start, end)
    copy = ev("session_meta", id=first)
    called = [copy, start, ev("task_started", "s"), ev("task_complete", "s")]
    gone["a sub-agent, with its parent's turn copied in"] = log(*called, source=sub, parent_thread_id=first)
    gone["and that parent"] = first
    stay = {"a second turn": log(start, end, *again), "a second turn, long": log(start, end, again[0], ev("other", pad=big), again[1]),
            "a second turn that was cut off": log(start, end, again[0]),
            "a second turn cut off, long": log(start, end, again[0], ev("other", pad=big), ev("other")),
            "a typed message": log(start, ev("user_message"), ev("other")),
            "opened again": log(start, ev("session_meta", id="x"), again[0]),
            "a sub-agent with a later turn": log(*(called + again), source=sub, parent_thread_id=second),
            "an end that cannot be read": log(start, end[:-3])}
    rc, out = w.run("--delete")
    for what, i in stay.items():
        check(w.has(i), "continued: kept - %s" % what)
    for what, i in gone.items():
        check(not w.has(i), "continued: goes - %s" % what)
    check("8 - continued later, maybe by a person" in out, "continued: the list says why")


def t_remote(base):
    w = World(base, "remote")
    w.days()

    def git(*args):
        subprocess.run(["git", "-C", w.alpha] + list(args), check=True, stdin=subprocess.DEVNULL)
    git("remote", "add", "origin", "https://Git.example.com/Team/Alpha.git")
    git("remote", "add", "mirror", "git@mirror.example.com:team/alpha.git")
    lost, there = os.path.join(w.alpha, "lost"), os.path.join(w.alpha, "there")
    os.makedirs(there)

    def log(cwd, url):
        return w.log(cwd, 9, git={"repository_url": url, "branch": "main"})
    gone = {u: log(lost, u) for u in ("https://git.example.com/Team/Alpha.git", "https://me:pw@git.example.com/team/alpha/",
                                      "ssh://git@git.example.com/Team/Alpha", "git@git.example.com:Team/Alpha.git",
                                      "https://mirror.example.com/team/alpha")}
    gone["no remote recorded"] = log(lost, None)
    gone["no git entry"] = w.log(lost, 9, git=None)
    gone["the folder is there, and in this repository"] = log(there, "https://git.example.com/old/name.git")
    gone["this project's scratch"] = log(os.path.join(w.scratch(w.alpha), "clone"), "https://git.example.com/other/tool.git")
    stay = {u: log(lost, u) for u in ("https://git.example.com/team/other.git", "https://other.example.com/Team/Alpha.git",
                                      "https://git.example.com/Team/Alpha-two.git")}
    rc, out = w.run("--delete")
    for what, i in gone.items():
        check(not w.has(i), "remote: goes - %s" % what)
    for what, i in stay.items():
        check(w.has(i), "remote: the folder is gone and it was another repository - %s" % what)
    check("3 - its folder is gone, and it names another project's remote" in out, "remote: the list says why")


def t_refused(base):
    w = World(base, "refused")
    w.days()
    i = w.log(w.beta, 9)
    for what, where in (("no repository", w.work), ("the scratch root", w.sroot), ("a Codex home", w.home)):
        rc, _out = w.run("--delete", cwd=where)
        check("REFUSED" in str(rc) and w.has(i), "refused: %s" % what)
    for what, where in (("the scratch root", w.sroot), ("a Codex home", w.home), ("the home folder", w.user)):
        subprocess.run(["git", "init", "-q", where], check=True, stdin=subprocess.DEVNULL)
        rc, _out = w.run("--delete", cwd=where)
        want = "not one project" if what == "the home folder" else "overlaps"
        check("REFUSED" in str(rc) and want in str(rc) and w.has(i), "refused: %s, even as a git repository" % what)
    rc, _out = w.run("--project", w.beta)
    check(rc == 2 and w.has(i), "refused: there is no option to name another project")


def t_days(base):
    w = World(base, "days")
    old = [w.log(w.alpha, d) for d in (20, 12, 9)]
    kept = [w.log(w.alpha, d) for d in (8, 4, 0)]
    late = w.log(w.alpha, 15, touched=4)
    a = [w.log(w.alpha, d, w.acct) for d in (40, 30, 25)]
    rc, _out = w.run("--delete")
    check(rc == 0 and not any(w.has(i) for i in old), "days: older than the 3 days with records goes")
    check(all(w.has(i) for i in kept), "days: the 3 most recent days WITH RECORDS stay, not the last 3 calendar days")
    check(w.has(late), "days: an old session written to on a kept day stays")
    check(all(w.has(i, w.acct) for i in a), "days: counted per Codex home")


def t_images(base):
    w = World(base, "images")
    kept = w.days()
    w.log(w.alpha, 0)
    old_both, old_log = w.log(w.alpha, 9, images=9), w.log(w.alpha, 9, images=1)
    old_pic = w.log(w.alpha, 2, images=4)
    link = w.log(w.alpha, 9)
    target = os.path.join(w.top, "precious")
    w.write(os.path.join(target, "p.png"), "x")
    try:
        there = os.path.join(w.home, "generated_images", link)
        os.symlink(target, there)
        for q in (os.path.join(target, "p.png"), target):
            os.utime(q, (NOW - 9 * DAY,) * 2)
        if os.utime in os.supports_follow_symlinks:
            os.utime(there, (NOW - 9 * DAY,) * 2, follow_symlinks=False)
    except OSError:
        link = None
    rc, _out = w.run("--delete")
    check(rc == 0, "images: fresh ones are planned to stay, not stopped half-way")
    check(not w.has(old_both) and not w.pics(old_both), "images: an old session goes with its old images")
    check(any(l == old_both + " images-gone=True" for l in w.asked()), "images: they go BEFORE the log that names their owner")
    check(w.has(old_log) and w.pics(old_log), "images: touched in the last 3 days - they stay, and so does the log")
    check(w.has(old_pic) and not w.pics(old_pic), "images: 4 days old go though their log is kept")
    check(all(w.has(i) for i in kept), "images: nothing else went")
    if link:
        check(w.has(link) and os.path.isfile(os.path.join(target, "p.png")), "images: a link is never followed")


def t_people(base):
    w = World(base, "people")
    w.days()
    sub = {"subagent": {"thread_spawn": {}}}
    human = {s: w.log(w.alpha, 9, source=s, images=9) for s in ("vscode", "cli", "appServer", "unknown")}
    hsub = w.log(w.alpha, 9, source=sub, parent_thread_id=human["cli"])
    orphan = w.log(w.alpha, 9, source=sub, parent_thread_id=str(uuid.uuid4()))
    parent = w.log(w.alpha, 10)                          # older, so that the order by day alone would take it first
    child = w.log(w.alpha, 9, source=sub, parent_thread_id=parent)
    rc, _out = w.run("--delete")
    for s, i in human.items():
        check(w.has(i) and w.pics(i), "people: a %s conversation and its images stay" % s)
    check(w.has(hsub) and w.has(orphan), "people: a sub-agent of a person's session, or of an unknown one, stays")
    check(rc == 0 and not w.has(parent) and not w.has(child), "people: codex exec and its sub-agent go")
    asked = [l.split()[0] for l in w.asked()]
    check(asked == [child, parent], "people: the sub-agent goes first")


def t_family(base):
    w = World(base, "family")
    w.days()
    a = w.log(w.alpha, 9)
    b = w.log(w.alpha, 9, forked_from_id=a)
    c = w.log(w.alpha, 0, parent_thread_id=b)
    d = w.log(w.alpha, 9)
    e = w.log(w.beta, 9)
    w.db(w.home, [(d, e), (str(uuid.uuid4()), a)])
    lone, keep = w.log(w.alpha, 9), w.log(w.alpha, 9)
    rc, _out = w.run("--delete", "--keep", keep.upper())
    check(w.has(a) and w.has(b) and w.has(c), "family: a session whose grandchild stays is kept, and so is the child")
    check(w.has(d) and w.has(e), "family: a link only the state database knows counts too")
    check(rc == 0 and not w.has(lone) and w.has(keep), "keep: --keep leaves one out")
    w.write(os.path.join(w.acct, "state_5.sqlite"), "this is no database" * 100)
    [w.log(w.beta, n, w.acct) for n in (0, 1, 2)]
    i = w.log(w.alpha, 9, w.acct, images=9)
    rc, out = w.run("--delete")
    check(rc == 1 and w.has(i, w.acct) and w.pics(i, w.acct) and "SKIPPED" in out,
          "family: an unreadable state database - that home is skipped")
    os.remove(os.path.join(w.acct, "state_5.sqlite"))
    rc, out = w.run("--delete")
    check(rc == 1 and w.has(i, w.acct) and "SKIPPED" in out, "family: and so is a home without one")
    w = World(base, "parents")
    w.days()
    sub = {"subagent": {"thread_spawn": {}}}
    named, today, theirs = w.log(w.alpha, 9), w.log(w.alpha, 9, touched=0), w.log(w.beta, 9)
    kids = [w.log(w.alpha, 9, source=sub, parent_thread_id=p) for p in (named, today, theirs)]
    fork = w.log(w.alpha, 9, forked_from_id=named)
    rc, out = w.run("--delete", "--keep", named)
    check(rc == 0 and all(w.has(i) for i in kids + [named, today, theirs]) and "kept: 3 - the session that started it stays" in out,
          "family: a sub-agent stays while the session that started it stays, another project's too")
    check(not w.has(fork), "family: a call of its own that was only forked from a kept one goes")


def t_trouble(base):
    w = World(base, "trouble")
    w.days()
    busy, free = w.log(w.alpha, 9), w.log(w.alpha, 8)
    open(os.path.join(w.home, "locked-" + busy), "w").close()
    rc, out = w.run("--delete")
    check(rc == 1 and w.has(busy) and not w.has(free) and "active writer" in out and "1 sessions" in out,
          "trouble: an open session is kept and reported, the next one still goes")
    open(os.path.join(w.home, "lie"), "w").close()
    i = w.log(w.alpha, 7)
    rc, out = w.run("--delete")
    check(rc == 1 and w.has(i) and "0 sessions" in out, "trouble: a log that is still there is not counted as deleted")
    os.remove(os.path.join(w.home, "lie"))
    open(os.path.join(w.home, "die"), "w").close()
    rc, out = w.run("--delete")
    check(rc == 1 and w.has(i) and "stopped here" in out, "trouble: Codex ending is reported; the log is not unlinked by hand")
    os.remove(os.path.join(w.home, "die"))

    w.pic(i, 9)
    with before_delete(lambda p: [os.utime(r["path"]) for r in p["go"] if r["id"] == i]):
        rc, out = w.run("--delete")
    check(rc == 1 and w.has(i) and w.pics(i) and "it was used while this ran" in out,
          "trouble: used between the scan and the delete - it stays, images included")


def t_together(base):
    """A child that stays during the run holds its parent: Codex deletes a session's descendants with it."""
    sub = {"subagent": {"thread_spawn": {}}}
    for what in ("used", "locked", "with images that stay"):
        w = World(base, "together-" + what.split()[0])
        w.days()
        parent = w.log(w.alpha, 9, images=9)
        child = w.log(w.alpha, 9, source=sub, parent_thread_id=parent, images=9)
        act = lambda p: None                             # noqa: E731
        if what == "used":
            act = lambda p: [os.utime(r["path"]) for r in p["go"] if r["id"] == child]   # noqa: E731
        elif what == "locked":
            open(os.path.join(w.home, "locked-" + child), "w").close()
        else:
            act = lambda p: w.pic(child, 0)              # noqa: E731
        with before_delete(act):
            rc, out = w.run("--delete")
        check(rc == 1 and w.has(child) and w.has(parent) and w.pics(parent) and "2 stayed" in out,
              "together: a child %s stays, and so does its parent" % what)
        if what.startswith("with"):
            check(w.pics(child), "together: images touched after the scan stay (their age is read again)")
    w = World(base, "grown")
    w.days()
    i = w.log(w.alpha, 1, images=9)
    begun = []
    with before_delete(lambda p: w.write(os.path.join(w.home, "generated_images", i, "z.png"), "new")), patched(
            codex_clean.scratch_clean, "delete", lambda *a, **k: begun.append(a)):
        rc, out = w.run("--delete")
    check(rc == 1 and not begun and sorted(os.listdir(os.path.join(w.home, "generated_images", i))) == ["a.png", "z.png"],
          "together: an image folder that got a new image after the scan loses none of its old ones")
    w = World(base, "stuck")
    w.days()
    i = w.log(w.alpha, 9, images=9)
    with patched(codex_clean.scratch_clean, "_remove_file", lambda path, note: note.append("%s is held" % path)):
        rc, out = w.run("--delete")
    check(rc == 1 and w.has(i) and w.pics(i) and "is held" in out and "0 image folders deleted, 0.00 GiB" in out,
          "together: images that could not be deleted are not counted, and the log that names their owner stays")


def t_records(base):
    w = World(base, "records")
    w.days()
    ahead = w.log(w.alpha, -5)
    third = w.log(w.alpha, 2)
    odd, half = w.log(w.alpha + "\0x", 9), w.log(w.alpha + "/\ud800", 9)
    twin = w.log(w.alpha, 9)
    path = next(os.path.join(d, f) for d, _s, fs in os.walk(w.home) for f in fs if twin in f)
    two = os.path.join(w.home, "sessions", *time.strftime("%Y %m %d", time.localtime(NOW - 8 * DAY)).split())
    os.makedirs(two)
    shutil.copy2(path, os.path.join(two, os.path.basename(path)))
    holder = w.log(w.alpha, 9)
    kid = w.log(w.alpha, 9, parent_thread_id=holder)
    arch = os.path.join(w.home, "archived_sessions")
    os.makedirs(arch)
    path = next(os.path.join(d, f) for d, _s, fs in os.walk(w.home) for f in fs if kid in f)
    os.replace(path, os.path.join(arch, os.path.basename(path)))
    real = w.log(w.alpha, 9)
    path = next(os.path.join(d, f) for d, _s, fs in os.walk(w.home) for f in fs if real in f)
    link, outside = real, os.path.join(w.top, "elsewhere.jsonl")
    os.replace(path, outside)
    try:
        os.symlink(outside, path)
        if os.utime in os.supports_follow_symlinks:
            os.utime(path, (NOW - 9 * DAY,) * 2, follow_symlinks=False)
    except OSError:
        link = None
    above = w.log(w.alpha, 9)
    packed = w.log(w.alpha, 9)
    w.db(w.home, [(above, packed)])
    path = next(os.path.join(d, f) for d, _s, fs in os.walk(w.home) for f in fs if packed in f)
    os.replace(path, path + ".zst")
    go = w.log(w.alpha, 9)
    rc, out = w.run("--delete")
    check(w.has(above) and w.has(packed), "records: a compressed session file stays and holds its parent")
    check(rc == 0 and not w.has(go) and w.has(odd), "records: an odd path in a record stops nobody's cleaning")
    check(w.has(half) == (os.name != "nt"), "records: half a character is no path here; on Windows it is a folder of the project")
    check(w.has(ahead) and w.has(third), "records: a day still to come stays and takes no place among the 3 days")
    check(sum(twin in f for _d, _s, fs in os.walk(w.home) for f in fs) == 2, "records: one id in two files - both stay")
    check(w.has(holder) and os.listdir(arch) and "archived in Codex" in out, "records: an archived child stays and holds its parent")
    check(link is None or (w.has(link) and os.path.exists(outside)), "records: a session file that is a link stays")
    with patched(codex_clean.os.path, "realpath", lambda p, **_k: "\\\\?\\" + p):
        check(codex_clean._norm("D:\\x") == os.path.normcase("D:\\x"), "records: Windows' long form of a path is the same path")


def t_places(base):
    w = World(base, "places")
    w.days()
    mine = w.log(w.scratch(w.alpha), 9)
    w.write(os.path.join(w.sroot, scratch_root.repo_key(w.alpha), scratch_root.OWNER_FILE), w.beta)
    third = os.path.join(w.top, "third")
    os.makedirs(third)
    w.db(third)
    w.days(third)
    i = w.log(w.alpha, 9, third)
    rc, _out = w.run("--delete", env={"CODEX_HOME": third})
    check(rc == 0 and w.has(mine), "places: a scratch folder whose owner file names another project is not ours")
    check(not w.has(i, third), "places: this session's own CODEX_HOME is cleaned too")
    gone = w.log(os.path.join(w.work, "gone"), 9)
    rc, _out = w.run("--delete", cwd=w.work, env={"GIT_DIR": os.path.join(w.alpha, ".git")})
    check("REFUSED" in str(rc) and w.has(gone), "places: GIT_DIR does not turn the folder above into the project")
    sub = os.path.join(w.alpha, "sub")
    os.makedirs(sub)
    i = w.log(w.alpha, 9)
    rc, _out = w.run("--delete", cwd=sub, env={"GIT_DIR": os.path.join(w.alpha, ".git")})
    check(rc == 0 and not w.has(i), "places: from a folder of the project it cleans the project, GIT_DIR or not")
    pics = {k: w.log(w.alpha, 9, images=9) for k in ("kept", "foreign", "error", "special")}

    inner = _scan_by_mtime
    with patched(sys.modules[__name__], "_scan_by_mtime", lambda path, cutoff=None, deadline=None: dict(
            inner(path), **{k: "x" for k, v in pics.items() if v == os.path.basename(path)})):
        rc, out = w.run("--delete")
    for k, v in pics.items():
        check(w.has(v) and w.pics(v), "places: an image folder that scans as `%s` stays, with its log" % k)
    check("kept: 4 - an image folder" in out and "images from the last 3 days" not in out, "places: and has one reason, not two")


def t_cut_off(base):
    w = World(base, "cutoff")
    w.days()
    ids = [w.log(w.alpha, 9) for _n in range(3)]
    for bad in ("nothing", ids[0][:8], ids[0][:-1]):
        rc, _out = w.run("--delete", "--keep", bad)
        check("REFUSED" in str(rc) and all(w.has(i) for i in ids), "keep: `%s` names no session - nothing is deleted" % bad[:8])
    open(os.path.join(w.home, "die-after"), "w").close()
    rc, out = w.run("--delete")
    with open(os.path.join(w.sdir, codex_clean.LOG), encoding="utf-8") as fh:
        text = fh.read()
    check(rc == 1 and sum(w.has(i) for i in ids) == 2 and text.count("DELETED session") == 1 and "1 sessions" in out,
          "cut off: a session that went as Codex ended is counted and written down")
    check(text.count("not reached") == 2 and "3 stayed" in out, "cut off: every session that was not reached is reported")
    os.remove(os.path.join(w.home, "die-after"))
    open(os.path.join(w.home, "hang"), "w").close()
    t = time.monotonic()
    with patched(codex_clean, "REPLY", 1), patched(codex_clean, "ENDING", 1):
        rc, out = w.run("--delete")
    check(rc == 1 and "no answer" in out and time.monotonic() - t < 20 and sum(w.has(i) for i in ids) == 2,
          "cut off: a Codex that never answers is given up")
    os.remove(os.path.join(w.home, "hang"))
    os.remove(os.path.join(w.sdir, codex_clean.LOG))
    os.makedirs(os.path.join(w.sdir, codex_clean.LOG))   # it cannot be written: a full disk
    rc, out = w.run("--delete")
    check(rc == 0 and not any(w.has(i) for i in ids) and out.count("cannot be written") == 1 and "2 sessions" in out,
          "cut off: run again it finishes, and a log that cannot be written (full disk) stops nothing")


def _writable(func, path, _exc):                        # git's object files are read-only, which stops Windows
    os.chmod(path, stat.S_IWRITE)
    func(path)


def main():
    base = os.path.realpath(tempfile.mkdtemp(prefix="dg-cc-"))
    try:
        for t in (t_whose, t_continued, t_remote, t_refused, t_days, t_images, t_people, t_family, t_trouble, t_together,
                  t_records, t_places, t_cut_off):
            print("== " + t.__name__)
            t(base)
    finally:
        shutil.rmtree(base, onerror=_writable)
    print("%d failed" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
