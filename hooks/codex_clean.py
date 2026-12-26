#!/usr/bin/env python3
"""Delete YOUR project's old Codex sessions and images (0.99.0). A session runs this on purpose; nothing runs it by itself.

    cd <your project> && bash ~/.claude/dispatch-guard/run.sh codex_clean.py             show what would go
    cd <your project> && bash ~/.claude/dispatch-guard/run.sh codex_clean.py --delete    delete it (cannot be undone)
    --keep <session id>   leave one out (repeatable)

ADR Memory/tasks/20261226-092738-codex-log-prune. Codex keeps a copy of every session and every image it draws, in ~/.codex and
in each account folder of codexswitch. Only the project that made them knows whether it still needs them, so:

  project   the git root of the current folder. Its sessions are those that ran inside it, or inside its own folder under
            `scratch_root`. There is no option to name another project.
  kept      per Codex home, the 3 most recent days THAT HAVE RECORDS (over all projects); an image folder touched in the last
            3 days, and the log beside it; a conversation a PERSON had (only `codex exec` calls and their sub-agents go; a call that
            somebody continued later stays too); one whose folder is gone and that names another project's remote; a
            session with a descendant that stays; an archived one; anything whose owner cannot be read.
  how       images first, then the log through Codex's own app-server (`thread/delete`), which refuses a session that is open.
            Cut off half-way? Run it again.

Everything deleted is also written to codex-clean.log in the state directory.
"""

import glob
import json
import os
import queue
import re
import sqlite3
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codex_usage  # noqa: E402
import codexswitch  # noqa: E402
import scratch_clean  # noqa: E402
import scratch_root  # noqa: E402

GIB = 2.0 ** 30
KEEP_DAYS = 3                   # days THAT HAVE RECORDS (owner, 2026-12-26)
IMAGE_AGE = 3 * 86400
FIRST_LINE = 16 * 2 ** 20       # the first line carries the base instructions; a longer one is not read
REPLY = 120                     # seconds for one reply: a big history database deletes slowly
ENDING = 10                     # seconds for the app-server to end by itself before it is stopped
LOG = "codex-clean.log"
_NAME = re.compile(r"^rollout-.*-([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\.jsonl(\.zst)?$")


def _norm(path):
    return os.path.normcase(scratch_clean._short(os.path.realpath(path)))


def inside(path, folder):
    """`path` is `folder` or below it; both already normalised."""
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:                                   # different drives, or a relative path
        return False


def homes():
    found, seen = [], set()
    for h in ([os.path.join(os.path.expanduser("~"), ".codex"), codex_usage.default_home()]
              + [a.get("dir") for a in codexswitch.load().get("accounts", []) if isinstance(a, dict)]):
        if isinstance(h, str) and os.path.isdir(h) and _norm(h) not in seen:
            seen.add(_norm(h))
            found.append(os.path.realpath(h))
    return found


def _remote(url):
    """`host/path` of a git remote, so that its https, ssh and scp forms are one."""
    url = re.sub(r"^[a-z+]+://", "", url.strip().lower())
    url = re.sub(r"^[^/@]*@", "", url)
    return re.sub(r"(\.git)?/*$", "", re.sub(r"^([^/:]+):(?!\d+/)/*", r"\1/", url))


def remotes(root, env):
    try:
        r = subprocess.run(["git", "-C", root, "config", "--get-regexp", r"^remote\..*\.(url|pushurl)$"], capture_output=True, text=True,
                           env=env, encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return set()
    return {_remote(line.split(" ", 1)[1]) for line in r.stdout.splitlines() if " " in line}


def project(cwd, all_homes, sdir):
    """(git root, [folders whose sessions are the project's], {its remotes}) or SystemExit with the reason."""
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}   # GIT_DIR makes any folder a root
    try:
        r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True, env=env,
                           encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL)
        root = r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        root = ""
    if not root or not os.path.lexists(os.path.join(root, ".git")):
        sys.exit("codex_clean: REFUSED - %s is not in a git repository, so there is no project to clean for" % cwd)
    root = os.path.realpath(root)
    me = _norm(root)
    if inside(_norm(os.path.expanduser("~")), me):
        sys.exit("codex_clean: REFUSED - %s is the home folder or above it, not one project" % root)
    raw = scratch_root.configured(sdir)
    scratch = scratch_root.expanded(raw)
    for other in all_homes + ([scratch] if scratch else []):
        o = _norm(other)
        if inside(o, me) or inside(me, o):
            sys.exit("codex_clean: REFUSED - %s overlaps %s, which several projects share. Run it from your project's own "
                     "repository" % (root, other))
    own = [me]
    real, mode, _why = scratch_root.check_root(raw, root)
    if mode == "external":
        base = os.path.join(real, scratch_root.repo_key(root))
        try:
            with open(os.path.join(base, scratch_root.OWNER_FILE), encoding="utf-8") as fh:
                if _norm(fh.read().strip()) == me and not scratch_root.is_link(base):
                    own.append(_norm(base))
        except OSError:
            pass
    return root, own, remotes(root, env)


def of_another(rec, own, urls):
    """Its folder is gone, so no `.git` there tells whose it was, and the record names a remote that is not this project's: a
    repository that once stood inside this one (WIN review F2)."""
    return bool(rec["url"]) and not os.path.isdir(rec["cwd"]) and _remote(rec["url"]) not in urls and not any(
        inside(_norm(rec["cwd"]), base) for base in own[1:])


def _git_owner(path, cache):
    """The repository the nearest existing `.git` at or above `path` belongs to (a linked worktree counts as its main
    repository; a submodule is a repository of its own), normalised; "" when there is none."""
    chain = []
    while path not in cache:
        chain.append(path)
        dot = os.path.join(path, ".git")
        if os.path.isdir(dot):
            cache[path] = path
            break
        if os.path.isfile(dot):
            owner = path
            try:
                with open(dot, encoding="utf-8", errors="replace") as fh:
                    line = fh.readline().strip()
                if line.startswith("gitdir:"):
                    g = _norm(os.path.join(path, line[7:].strip()))
                    trees, dot_git = os.path.split(os.path.dirname(g))[::-1]
                    if trees == "worktrees" and os.path.basename(dot_git) == ".git":
                        owner = os.path.dirname(dot_git)
            except OSError:
                pass
            cache[path] = owner
            break
        up = os.path.dirname(path)
        if up == path:
            cache[path] = ""
            break
        path = up
    owner = cache[path]
    for p in chain:
        cache[p] = owner
    return owner


def is_ours(cwd, own, cache):
    if not isinstance(cwd, str) or not os.path.isabs(cwd):
        return False
    try:
        c = _norm(cwd)
    except (OSError, ValueError):                        # a NUL or half a character in somebody's record
        return False
    if any(inside(c, base) for base in own[1:]):
        return True                                      # the project's own scratch: review clones in it are its work too
    return inside(c, own[0]) and _git_owner(c, cache) in (own[0], _git_owner(own[0], cache))


def _day(folder_day, mtime):
    return max(folder_day, time.strftime("%Y-%m-%d", time.localtime(mtime)))


def scan(home):
    """{key: record} of every rollout in `home`, and [paths that are no rollout]. The key is the session id. A record whose
    owner is unknown has no `cwd`, so it stays; its `day` still counts. An archived one has no `day` and never goes."""
    out, odd = {}, []
    for where in (("sessions", "*", "*", "*"), ("archived_sessions", "**")):
        for path in sorted(glob.glob(os.path.join(glob.escape(home), *(where + ("rollout-*.jsonl*",))), recursive=True)):
            parts = path.replace("\\", "/").split("/")
            m = _NAME.match(parts[-1])
            try:
                st = os.lstat(path)
                if not m:
                    raise ValueError
            except (OSError, ValueError):
                odd.append(path)
                continue
            archived = where[0] != "sessions"
            rec = {"id": m.group(1), "path": path, "mtime": st.st_mtime, "size": st.st_size, "bytes": scratch_clean.used(st),
                   "day": "" if archived else _day("-".join(parts[-4:-1]), st.st_mtime), "archived": archived,
                   "cwd": None, "source": None, "parents": [], "url": ""}
            try:
                if scratch_clean.is_link(path) or m.group(2):
                    raise ValueError                     # a compressed one cannot be read here: owner unknown
                with open(path, "rb") as fh:
                    line = json.loads(fh.readline(FIRST_LINE).decode("utf-8"))
                p = line["payload"]
                if p["id"] == rec["id"]:
                    rec.update(cwd=p.get("cwd"), source=p.get("source"),
                               url=str((p.get("git") or {}).get("repository_url") or "") if isinstance(p.get("git"), dict) else "",
                               parents=[p[k] for k in ("parent_thread_id", "forked_from_id") if isinstance(p.get(k), str)])
            except (OSError, ValueError, KeyError, TypeError):
                pass
            twin = out.get(rec["id"])
            if twin:                                     # one id, two files: which one Codex would delete is not known
                twin["cwd"] = rec["cwd"] = None
                twin["parents"] += rec["parents"]
                out[path] = rec
            else:
                out[rec["id"]] = rec
    return out, odd


def spawn_edges(home):
    """[(parent, child)] from Codex's state database, read only. Raises sqlite3.Error when it cannot be read, or
    is not here (Codex can keep it elsewhere): without it a link between two sessions could be missed."""
    found, there = [], glob.glob(os.path.join(glob.escape(home), "state_*.sqlite"))
    if not there:
        raise sqlite3.OperationalError("there is no state_*.sqlite in this folder")
    for db in there:
        con = sqlite3.connect("file:%s?mode=ro" % db.replace("\\", "/").replace("%", "%25").replace("?", "%3f")
                              .replace("#", "%23"), uri=True, timeout=10)
        try:
            if con.execute("select 1 from sqlite_master where type='table' and name='thread_spawn_edges'").fetchone():
                found += con.execute("select parent_thread_id, child_thread_id from thread_spawn_edges").fetchall()
        finally:
            con.close()
    return found


_EVENT = re.compile(br'"type": ?"(task_started|task_complete|turn_aborted|session_meta|user_message)"')


def _events(lines):
    for line in lines:
        m = _EVENT.search(line, 0, 200)                  # the type stands at the start; inside a text its quotes are escaped
        if m:
            yield m.group(1).decode(), line


def continued(path):
    """Somebody went on with this session after its first call: maybe a person, so it stays (WIN review F1). One `codex exec` is
    exactly one turn (6,464 of 6,469 records on the Mac), and nothing in a later turn says who typed it: `approval_policy` is
    "on-request" for half of all agents' calls. A record is up to 100s of MB, so the first turn is compared with the last MiB, and
    only when that does not settle it is the whole file read. A sub-agent's record starts with a copy of its parent's turn, behind a
    `session_meta` of its own. Unreadable = True."""
    def turn(line):
        return json.loads(line.decode("utf-8", "replace"))["payload"].get("turn_id")
    try:
        with open(path, "rb") as fh:
            first = next((turn(line) for kind, line in _events(line for _n, line in zip(range(50), fh)) if kind == "task_started"), None)
            fh.seek(max(0, os.fstat(fh.fileno()).st_size - 2 ** 20))
            last = [e for e in _events(fh.read().split(b"\n"))][-1:]
            if first and last and turn(last[0][1]) == first:
                return False
            fh.seek(0)
            kinds = [kind for kind, _line in _events(fh)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return True
    metas = kinds.count("session_meta")
    copied = kinds[:metas] == ["session_meta"] * metas   # all at the top: a sub-agent's copy, not a later opening
    return "user_message" in kinds or not copied or kinds.count("task_started") > max(1, metas)


def by_agent(rec, recs):
    """`codex exec`, or a sub-agent whose top ancestor is: a person's own conversation is never a candidate (ADR B1)."""
    seen = set()
    while rec is not None and rec["id"] not in seen:
        if rec["source"] == "exec":
            return True
        if not (isinstance(rec["source"], dict) and "subagent" in rec["source"]):
            return False
        seen.add(rec["id"])
        rec = next((recs[p] for p in rec["parents"] if p in recs), None)
    return False


def plan(home, own, urls, keep, now, cache):
    """What this project may delete in one home. {"go", "images", "kept": {reason: count}, "days", "others", "problem"}"""
    recs, odd = scan(home)
    today = time.strftime("%Y-%m-%d", time.localtime(now))   # a day still to come takes no place among the 3
    children = {}
    out = {"home": home, "go": [], "images": [], "kept": {}, "others": 0, "problem": "", "recs": recs, "children": children,
           "days": sorted({r["day"] for r in recs.values() if r["day"] and r["day"] <= today})[-KEEP_DAYS:]}

    def stays(why):
        out["kept"][why] = out["kept"].get(why, 0) + 1

    if odd:
        out["kept"]["not a readable session file"] = len(odd)
    try:
        edges = spawn_edges(home) if recs else []
    except sqlite3.Error as exc:
        out["problem"] = "its state database could not be read (%s), so nothing is deleted here" % exc
        return out
    for rec in recs.values():
        for p in rec["parents"]:
            children.setdefault(p, set()).add(rec["id"])
    for parent, child in edges:
        if parent in recs and child in recs:
            children.setdefault(parent, set()).add(child)
            if parent not in recs[child]["parents"]:
                recs[child]["parents"].append(parent)

    go = {}
    for rec in recs.values():
        if not is_ours(rec["cwd"], own, cache):
            out["others"] += 1
            continue
        if of_another(rec, own, urls):
            stays("its folder is gone, and it names another project's remote")
            continue
        if not by_agent(rec, recs):
            stays("a person's own conversation")
            continue
        if rec["id"] in keep:
            stays("named with --keep")
            continue
        if rec["archived"]:
            stays("archived in Codex")
            continue
        if continued(rec["path"]):
            stays("continued later, maybe by a person")
            continue
        pics = os.path.join(home, "generated_images", rec["id"])
        with_images = ""
        if os.path.lexists(pics):
            s = scratch_clean.scan(pics) if not scratch_clean.is_link(pics) else None
            if s is None or s["error"] or s["foreign"] or s["special"] or s["kept"]:
                with_images = "an image folder that cannot be judged, with its log"
            elif s["newest"] > now - IMAGE_AGE:
                with_images = "images from the last 3 days, with their log"
            else:
                out["images"].append((rec["id"], pics, s["bytes"]))
        if not out["days"] or rec["day"] >= out["days"][0]:
            stays("one of the %d kept days" % KEEP_DAYS)
        elif with_images:
            stays(with_images)
        else:
            go[rec["id"]] = rec
    while True:                                          # Codex deletes a session's descendants with it: all of them, or none
        held = {i: "a descendant stays" for i in go if any(c not in go for c in children.get(i, ()))}
        for i, rec in go.items():                        # and a sub-agent is a part of the run that started it, whoever's that is
            if isinstance(rec["source"], dict) and any(p in recs and p not in go for p in rec["parents"]):
                held.setdefault(i, "the session that started it stays")
        if not held:
            break
        for i, why in held.items():
            del go[i]
            stays(why)
    order, done = [], set()
    for start in sorted(go, key=lambda i: go[i]["day"]):  # children first
        stack = [(start, False)]
        while stack:
            i, ready = stack.pop()
            if ready:
                order.append(go[i])
            elif i not in done:
                done.add(i)
                stack.append((i, True))
                stack.extend((c, False) for c in children.get(i, ()) if c not in done)
    out["go"] = order
    return out


class Server(object):
    """One home's own `codex app-server`."""

    def __init__(self, path, home):
        cmd = [sys.executable, path] if path.lower().endswith(".py") else [path]
        kw = {"stdin": subprocess.PIPE, "stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL,
              "env": dict(os.environ, CODEX_HOME=home)}
        if os.name == "nt":
            kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        else:
            kw["start_new_session"] = True
        self.n, self.lines = 0, queue.Queue()
        self.proc = subprocess.Popen(cmd + ["app-server"], **kw)
        threading.Thread(target=self._read, daemon=True).start()
        try:
            err = self.ask("initialize", {"clientInfo": {"name": "dispatch-guard", "version": "0"}})
            if err:
                raise RuntimeError(err)
            self._send({"method": "initialized"})
        except BaseException:
            self.close()
            raise

    def _read(self):
        try:
            for line in self.proc.stdout:
                self.lines.put(line)
        except (OSError, ValueError):
            pass
        self.lines.put(None)

    def _send(self, obj):
        self.proc.stdin.write((json.dumps(obj) + "\n").encode("utf-8"))
        self.proc.stdin.flush()

    def ask(self, method, params):
        """"" when it worked, else Codex's own words. Raises RuntimeError when there is no answer to wait for."""
        self.n += 1
        self._send({"id": self.n, "method": method, "params": params})
        end = time.monotonic() + REPLY
        while True:
            try:
                line = self.lines.get(timeout=max(0.0, end - time.monotonic()))
            except queue.Empty:
                raise RuntimeError("no answer from codex app-server within %d s" % REPLY)
            if line is None:
                raise RuntimeError("codex app-server ended")
            try:
                msg = json.loads(line.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(msg, dict) and msg.get("id") == self.n and "method" not in msg:
                err = msg.get("error")
                if err is None:
                    return ""
                return str(err.get("message") if isinstance(err, dict) else err) or "error without a message"

    def close(self):
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(ENDING)
        except subprocess.TimeoutExpired:
            codex_usage._kill_tree(self.proc)


def execute(p, codex, now, say, log):
    """Delete one home's plan. (sessions, images, bytes, [(what, why it stayed)])"""
    sessions = images = freed = 0
    failed, pics = [], {i: (path, size) for i, path, size in p["images"]}

    def drop_images(i):
        nonlocal images, freed
        path, _size = pics.pop(i)
        tally = {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []}
        s = scratch_clean.scan(path)                     # looked at whole before the first file goes: minutes may have passed
        if s["error"] or s["foreign"] or s["special"] or s["kept"] or s["newest"] > now - IMAGE_AGE:
            failed.append((path, "it was used while this ran"))
            return False
        try:
            scratch_clean.delete(path, False, tally, cutoff=now - IMAGE_AGE)
        except OSError as exc:
            freed += tally["bytes"]
            if os.path.lexists(path):
                failed.append((path, str(exc)))
                return False
        else:
            freed += tally["bytes"]
            if tally["kept"]:                            # it could not be removed, and that raises nothing
                freed -= scratch_clean.scan(path)["bytes"]
                failed.append((path, "; ".join(tally["notes"]) or "a file in it could not be deleted"))
                return False
        images += 1
        log("DELETED images %s %d bytes" % (path, tally["bytes"]))
        return True

    def still_there():
        """The sessions of the plan that were not reached: every one is reported, none is only counted."""
        said = {what for what, _why in failed}
        return [r["path"] for r in p["go"] if r["path"] not in said and os.path.lexists(r["path"])]

    server, told = None, time.monotonic()
    try:
        for n, rec in enumerate(p["go"], 1):
            if time.monotonic() - told > 10:
                told = time.monotonic()
                say("  ... %d of %d sessions, %.1f GiB so far" % (n - 1, len(p["go"]), freed / GIB))
            try:
                st = os.lstat(rec["path"])
            except FileNotFoundError:
                continue                                 # went with its parent, or another run took it
            if (st.st_mtime, st.st_size) != (rec["mtime"], rec["size"]):
                failed.append((rec["path"], "it was used while this ran"))
                pics.pop(rec["id"], None)
                continue
            if any(os.path.lexists(p["recs"][c]["path"]) for c in p["children"].get(rec["id"], ())):
                failed.append((rec["path"], "a session it started stays, and Codex would delete that one with it"))
                pics.pop(rec["id"], None)
                continue
            if rec["id"] in pics and not drop_images(rec["id"]):
                continue
            if server is None:
                server = Server(codex, p["home"])
            err, stop = "", None
            try:
                err = server.ask("thread/delete", {"threadId": rec["id"]})
            except (OSError, RuntimeError) as exc:
                stop = exc                               # it may have deleted the session before it ended
            if not os.path.lexists(rec["path"]):
                sessions += 1
                freed += rec["bytes"]
                log("DELETED session %s %s cwd=%s %d bytes" % (rec["day"], rec["path"], rec["cwd"], rec["bytes"]))
            elif stop is None:
                failed.append((rec["path"], err or "codex said it was deleted, but the file is still there"))
            if stop is not None:
                raise stop
        for i in list(pics):                             # old images of a session whose log stays
            drop_images(i)
    except (OSError, RuntimeError) as exc:
        left = still_there()
        failed.append((p["home"], "stopped here: %s. Run it again" % exc))
        failed += [(path, "not reached") for path in left]
    finally:
        if server is not None:
            server.close()
    return sessions, images, freed, failed


def main(argv):
    keep, delete, args = set(), False, list(argv)
    while args:
        a = args.pop(0)
        if a == "--delete":
            delete = True
        elif a == "--keep" and args:
            keep.add(args.pop(0).lower())
        elif a != "--list":
            print(__doc__.split("\n\n")[1])
            return 2
    sdir, now, cache, unwritten = scratch_root.state_dir(), time.time(), {}, []
    all_homes = homes()
    root, own, urls = project(os.getcwd(), all_homes, sdir)
    say = lambda text: print(text, flush=True)          # noqa: E731

    def log(text):
        """⛔ Never raises: on a full disk this cannot be written, and that is when the cleaning is needed most."""
        try:
            with open(os.path.join(sdir, LOG), "a", encoding="utf-8", errors="backslashreplace") as fh:
                fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
        except OSError as exc:
            if not unwritten:
                say("  (%s cannot be written: %s. The cleaning goes on; what it deletes is only counted here)" % (LOG, exc))
            unwritten.append(text)

    say("project: %s%s" % (root, "".join("\n     and: %s" % o for o in own[1:])))
    say("Only for the project you work for: what goes cannot be brought back.\n")
    plans = [plan(home, own, urls, keep, now, cache) for home in all_homes]
    unknown = sorted(keep - {r["id"] for p in plans for r in p["recs"].values()})
    if unknown:
        sys.exit("codex_clean: REFUSED - --keep %s: no session has this id. Give the whole id (the last 36 characters of the "
                 "file name). Nothing was deleted" % ", ".join(unknown))
    codex = codexswitch.codex_bin() if delete else None
    if delete:
        log("RUN for %s" % root)
    total, count, pics, bad = 0, 0, 0, []
    for home, p in zip(all_homes, plans):
        size, isize = sum(r["bytes"] for r in p["go"]), sum(s for _i, _p, s in p["images"])
        say("%s   keeps %s" % (home, ", ".join(p["days"]) or "nothing yet"))
        if p["problem"]:
            say("  SKIPPED: %s" % p["problem"])
            bad.append((home, p["problem"]))
            continue
        say("  yours, old: %d sessions %.2f GiB, %d image folders %.2f GiB" % (len(p["go"]), size / GIB, len(p["images"]), isize / GIB))
        for why, n in sorted(p["kept"].items()):
            say("  kept: %d - %s" % (n, why))
        say("  not yours: %d sessions, not touched" % p["others"])
        if delete and (p["go"] or p["images"]):
            s, i, freed, failed = execute(p, codex, now, say, log)
            say("  DELETED %d sessions, %d image folders, %.2f GiB" % (s, i, freed / GIB))
            bad += failed
            count, pics, total = count + s, pics + i, total + freed
        elif not delete:
            count, pics, total = count + len(p["go"]), pics + len(p["images"]), total + size + isize
    for what, why in bad[:20]:
        say("STAYED %s - %s" % (what, why))
    if len(bad) > 20:
        say("STAYED: %d more%s" % (len(bad) - 20, ", all in " + os.path.join(sdir, LOG) if delete and not unwritten else ""))
    if delete:
        for what, why in bad:
            log("STAYED %s - %s" % (what, why))
        log("DONE %s: %d sessions, %d image folders, %d bytes, %d stayed" % (root, count, pics, total, len(bad)))
    say("\ncodex_clean: %d sessions and %d image folders %s, %.2f GiB%s"
        % (count, pics, "deleted" if delete else "would go", total / GIB,
           "; %d stayed" % len(bad) if bad else "" if delete else ". Nothing was deleted; add --delete to do it"))
    return 1 if bad else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    sys.exit(main(sys.argv[1:]))
