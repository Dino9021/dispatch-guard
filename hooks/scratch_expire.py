#!/usr/bin/env python3
"""Keep the machine's scratch disk from filling up (0.97.0).

    bash ~/.claude/dispatch-guard/run.sh scratch_expire.py --status     the last run, the settings, the mode
    bash ~/.claude/dispatch-guard/run.sh scratch_expire.py --dry-run    what would go now, oldest first; deletes nothing
    (--run is what the gate forks; it obeys the modes below)

ADR Memory/tasks/20261225-120541-cache-disk-expiry. Two layers, the owner's design of 2026-12-25:

  1. A session that writes its task's HANDOFF.md or RESULT.md is told what scratch that task left and cleans it
     itself (task_note(), called by the gate). The program deletes nothing here.
  2. Only while the scratch_root's volume stays under 30 GiB free, an hour after the sessions were told, the program
     deletes the units nobody touched for 3 days, least recently touched first, until 50 GiB are free.

It also cleans the temp folders the machine names, entries nobody touched for 7 days.

⛔ EVERY SETTING COMES FROM THE PER-MACHINE <state dir>/config.json ONLY, like scratch_root: a repository's committed
config must never be able to switch deletion on. And both deletions default to `list`, so an update deletes nothing.

    scratch_emergency     "list" (default) | "delete" | "off"
    scratch_low_gib 30    scratch_target_gib 50    scratch_min_age_days 3
    temp_expire           "list" (default) | "delete" | "off"
    temp_expire_dirs []   temp_expire_days 7

A unit is one entry directly under <root>/<repo-key>/<task>/scratch/. An empty file named .dispatch-guard-keep in the
unit, in its `scratch` or in its <task> keeps it. Files: scratch-expire.json (state), scratch-expire.log (every
deletion), scratch-expire-would-delete.txt (what `list` mode would delete), all in the state directory.
"""

import json
import os
import re
import shutil
import stat
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scratch_clean  # noqa: E402
import scratch_root  # noqa: E402

GIB = 2 ** 30
MIB = 2 ** 20
DAY = 86400
WAIT = 3600                 # this long after the first session was TOLD of this low period, before anything is deleted
GAP = 2 * 3600              # a longer gap between two runs starts the wait again: nobody was there to be told
EVERY, EVERY_WAITING = 3600, 600
TEMP_EVERY = DAY
STALL_BYTES, STALL_FREED = 20 * GIB, 1 * GIB
LOCK_STALE = 600
NOTE_MIN, NOTE_GROWN = 100 * MIB, 1 * GIB
NOTE_SECONDS = 2.0

STATE = "scratch-expire.json"
LOG = "scratch-expire.log"
LIST = "scratch-expire-would-delete.txt"
SPAWN = "scratch-expire.spawn"
TOLD = "scratch-expire.told"
LOCK = "scratch-expire.lock"
MODES = ("list", "delete", "off")
NUMBERS = {"scratch_low_gib": 30, "scratch_target_gib": 50, "scratch_min_age_days": 3, "temp_expire_days": 7}
# Claude Code's own temp container, <tmp>/claude-<uid>/<project>/<session>: the one fresh folder that is opened.
_CLAUDE = re.compile(r"^claude(-\d+)?$")


def settings(sdir):
    try:
        with open(os.path.join(sdir, "config.json"), encoding="utf-8") as fh:
            disk = json.load(fh)
    except (OSError, ValueError):
        disk = {}
    disk = disk if isinstance(disk, dict) else {}
    section = disk.get("dispatch") if isinstance(disk.get("dispatch"), dict) else {}

    def get(key, default):
        return disk.get(key, section.get(key, default))

    cfg = {}
    for key, default in NUMBERS.items():
        v = get(key, default)
        ok = isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v < 1e6
        cfg[key] = v if ok else default
    cfg["scratch_target_gib"] = max(cfg["scratch_target_gib"], cfg["scratch_low_gib"])
    for key in ("scratch_emergency", "temp_expire"):
        v = get(key, "list")
        cfg[key] = v if v in MODES else "list"          # a typo never deletes
    dirs = get("temp_expire_dirs", [])
    cfg["temp_expire_dirs"] = [d for d in dirs if isinstance(d, str) and d.strip()] if isinstance(dirs, list) else []
    cfg["scratch_root"] = scratch_root.configured(sdir)
    return cfg


def _read(sdir):
    try:
        with open(os.path.join(sdir, STATE), encoding="utf-8") as fh:
            st = json.load(fh)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path, text):
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write(text)
    for wait in (0.05, 0.1, 0.2, 0.4, None):
        try:
            return os.replace(tmp, path)
        except PermissionError:                       # Windows: another process is reading it this very moment
            if wait is None:
                os.remove(tmp)
                raise
            time.sleep(wait)


def _log(sdir, line):
    with open(os.path.join(sdir, LOG), "a", encoding="utf-8", errors="surrogateescape") as fh:
        fh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), line))


def _num(st, key):
    v = st.get(key)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def free_bytes(path):
    return shutil.disk_usage(path).free


# --- the gate's questions: cheap, and safe to ask on every tool call -----------------------------------------------

def due(sdir, now=None):
    """Fork a run now? At most once an hour, every 10 minutes while the one-hour wait is running."""
    now = time.time() if now is None else now
    mark = os.path.join(sdir, SPAWN)
    try:
        age = now - os.path.getmtime(mark)
    except OSError:
        age = None
    if age is not None and age < -60:                   # the clock went back; a second or two is only the disk's rounding
        age = None
    if age is not None and age < EVERY_WAITING:
        return False
    cfg = settings(sdir)
    if cfg["scratch_root"] is None and not cfg["temp_expire_dirs"]:
        return False
    if age is not None and age < EVERY:
        since = _num(_read(sdir), "low_since")
        if since is None or now - (told_at(sdir, since) or now) >= WAIT + EVERY_WAITING:
            return False
    try:
        with open(mark, "w", encoding="utf-8") as fh:
            fh.write(str(now))
    except OSError:
        return False
    return True


def told_at(sdir, since):
    """When a session was first told of the low period that began at `since`, or None. ⛔ The hour counts from HERE: the
    owner's condition is 「通知後沒人清時」, and a period nobody was told of has not started (code review A, S1)."""
    try:
        with open(os.path.join(sdir, TOLD), encoding="utf-8") as fh:
            episode, at = fh.read().split()
        return float(at) if int(episode) == int(since) else None
    except (OSError, ValueError, TypeError):
        return None


def mark_told(sdir, episode, now=None):
    if told_at(sdir, episode) is None:
        try:
            _write(os.path.join(sdir, TOLD), "%d %f" % (episode, time.time() if now is None else now))
        except OSError:
            pass                                       # never costs the notice; without the record nothing is deleted


def low_notice(sdir, cleaner, now=None, free=None):
    """(episode, text for the model, line for the owner, whether deleting was stopped) while the disk is nearly full,
    else None."""
    now = time.time() if now is None else now
    st = _read(sdir)
    since, ran, root = _num(st, "low_since"), _num(st, "run_at"), st.get("root")
    if since is None or ran is None or not isinstance(root, str) or not 0 <= now - ran < GAP:
        return None
    cfg = settings(sdir)
    try:
        left = (free or free_bytes)(root)
    except OSError:
        return None
    if left >= cfg["scratch_low_gib"] * GIB:
        return None
    disk = "%.0f GiB free on the disk of %s (limit %g)" % (left / GIB, root, cfg["scratch_low_gib"])
    stalled = cfg["scratch_emergency"] == "delete" and bool(st.get("stalled"))
    when = time.strftime("%H:%M", time.localtime(max(now, (told_at(sdir, since) or now) + WAIT)))
    if cfg["scratch_emergency"] == "delete" and not stalled:
        then = ("From %s on, if it is still low, this plugin deletes the scratch units untouched for %g days, oldest "
                "first." % (when, cfg["scratch_min_age_days"]))
        screen = "暫存區的硬碟快滿了：剩 %.0f GiB。已通知各 session 清理；%s 起仍不足，會自動刪除 %g 天沒動的暫存。" % (
            left / GIB, when, cfg["scratch_min_age_days"])
    elif stalled:
        then = "Automatic deletion stopped: it freed almost no space, so something else is filling this disk."
        screen = "暫存區的硬碟快滿了：剩 %.0f GiB。自動刪除幾乎沒有騰出空間，已停止；請檢查是什麼佔用了這顆硬碟。" % (left / GIB)
    else:
        then = "Nothing is deleted automatically on this machine."
        screen = "暫存區的硬碟快滿了：剩 %.0f GiB。這台電腦設定為不自動刪除，只通知各 session 清理。" % (left / GIB)
        if cfg["scratch_emergency"] == "list":
            screen += "可以刪的清單（一小時後產生）：%s" % os.path.join(sdir, LIST)
    text = ("dispatch-guard: the scratch disk is nearly full - %s. Now: delete the scratch you have finished with "
            "(`%s --unit '<root>/<repo-key>/<task>/scratch/<NN>'`; copy what must be kept to the task's evidence/ "
            "first, or put an empty %s file in a folder that must stay), never another role's or a running "
            "sub-agent's folder; and start no large generation, download or build until it is back. %s"
            % (disk, cleaner, scratch_clean.KEEP, then))
    return int(since), text, "dispatch-guard: " + screen, stalled


def task_note(task_dir, cleaner, told=0, now=None, seconds=NOTE_SECONDS):
    """(total bytes, text) about the scratch a task left, or None. `task_dir` is <root>/<repo-key>/<task>; `told` is
    the total this session was last told for it. Text "" = nothing to say, but it shrank: remember this total."""
    now = time.time() if now is None else now
    top = os.path.join(task_dir, "scratch")
    if _marked(task_dir) or _marked(top) or not os.path.isdir(top) or scratch_clean.is_link(top):
        return None
    deadline = time.monotonic() + seconds
    rows, more = [], False
    with os.scandir(top) as it:
        names = sorted(e.name for e in it)
    for name in names:
        if time.monotonic() > deadline:
            more = True
            break
        path = os.path.join(top, name)
        if _marked(path):
            continue
        s = scratch_clean.scan(path, deadline=deadline)
        more = more or s["partial"]
        if not s["kept"]:
            rows.append((s["bytes"], s["newest"], path))
    total = sum(r[0] for r in rows)
    if total < NOTE_MIN or (told and total < told + NOTE_GROWN):
        return (total, "") if told and total < told and not more else None
    rows.sort(reverse=True)
    lines = ['  "%s"  %s, last touched %.1f days ago' % (p.replace("\\", "/") if os.name == "nt" else p, _size(b), max(0.0, now - t) / DAY) for b, t, p in rows[:12]]
    if len(rows) > 12:
        lines.append("  ... and %d smaller ones in %s" % (len(rows) - 12, top))
    return total, (
        "dispatch-guard: this task has %s%s of scratch on the machine's throwaway disk. You know what it is, so you "
        "clean it:\n%s\n"
        "1. If the task is NOT finished, delete only what is no longer needed. Never the folder of a sub-agent that is "
        "still running.\n"
        "2. Evidence a report cites: copy it to the task's evidence/<NN>/ in the repository first.\n"
        "3. A folder that must stay as it is: put an empty file named %s in it.\n"
        "4. Delete the rest: `%s --unit <path>...` (whole folders; add --dry-run to look first).\n"
        "Nothing is deleted for you now." % ("at least " if more else "", _size(total), "\n".join(lines),
                                             scratch_clean.KEEP, cleaner))


def _size(n):
    return "%.1f GiB" % (n / GIB) if n >= GIB else "%.0f MiB" % (n / MIB)


def _marked(folder):
    return os.path.lexists(os.path.join(folder, scratch_clean.KEEP))


# --- the job -------------------------------------------------------------------------------------------------------

def low_since(st, low, now):
    """When this low period began, or None. ⛔ Only CONSECUTIVE runs count (ADR review B5): runs are started by
    sessions, so after a night with none the first tool call would otherwise find the hour long over and delete at
    once, with nobody told first. A clock that jumped does the same."""
    if not low:
        return None
    since, last = _num(st, "low_since"), _num(st, "run_at")
    if since is None or last is None or not 0 <= now - last <= GAP or since > now:
        return now
    return since


def _real_dirs(path):
    """The sub-folders of `path` that are not links; [] when it cannot be read."""
    try:
        with os.scandir(path) as it:
            entries = [e.path for e in it if e.is_dir(follow_symlinks=False)]
        return sorted(p for p in entries if not scratch_clean.is_link(p))
    except OSError:
        return []


def _old(s, cutoff):
    """May what scan() saw be deleted by a program?"""
    return not (s["partial"] or s["error"] or s["kept"] or s["foreign"] or s["special"]) and 0 < s["newest"] <= cutoff


def units(root, cutoff):
    """[(newest, bytes, path)] of the units nobody touched since `cutoff` and nobody marked, oldest first."""
    found = []
    for key in _real_dirs(root):
        for task in _real_dirs(key):
            top = os.path.join(task, "scratch")
            if _marked(task) or _marked(top) or top not in _real_dirs(task):
                continue
            try:
                names = os.listdir(top)
            except OSError:
                continue
            for name in names:
                path = os.path.join(top, name)
                s = scratch_clean.scan(path, cutoff=cutoff)
                if _old(s, cutoff):
                    found.append((s["newest"], s["bytes"], path))
    return sorted(found)


def _shown(path):
    """A path on ONE line of a log or list, whatever its name holds."""
    return "".join(c if c.isprintable() else "?" for c in path)


def _delete(sdir, path, cutoff, now, what):
    """Look once more, delete, log. (bytes deleted, whether it is gone), or None when it was left alone. `path` is below
    a realpath'd base, so a parent that resolves elsewhere means a folder on the way became a link meanwhile."""
    name, parent = _shown(path), os.path.dirname(path)
    if os.path.normcase(os.path.realpath(parent)) != os.path.normcase(parent):
        _log(sdir, "SKIPPED %s %s - a folder on the way is a link now" % (what, name))
        return None
    s = scratch_clean.scan(path, cutoff=cutoff)
    if not _old(s, cutoff):
        if os.path.lexists(path):
            _log(sdir, "SKIPPED %s %s - touched, marked, mounted or unreadable since it was listed" % (what, name))
        return None
    tally = {"bytes": 0, "files": 0, "links": 0, "kept": 0, "notes": []}
    try:
        scratch_clean.delete(scratch_clean._long(path), False, tally, cutoff)
    except OSError as exc:
        _log(sdir, "FAILED %s %s after %d files: %s: %s" % (what, name, tally["files"], exc.__class__.__name__,
                                                               _shown(str(exc))))
        return tally["bytes"], False
    _log(sdir, "%s %s %s %d bytes %d files, untouched for %.1f days" % (
        "PARTLY-DELETED" if tally["kept"] else "DELETED", what, name, tally["bytes"], tally["files"],
        (now - s["newest"]) / DAY))
    return tally["bytes"], not tally["kept"]


def emergency(sdir, root, cfg, st, clock, free):
    """Layer 2, `delete` mode: oldest first until the target is free. Sets st["stalled"] when deleting does not help."""
    now, days, target = clock(), cfg["scratch_min_age_days"], cfg["scratch_target_gib"] * GIB
    first = free(root)
    gone = count = 0
    for _newest, _bytes, path in units(root, now - days * DAY):
        left = free(root)
        if left >= target:
            break
        if gone >= STALL_BYTES and left - first < STALL_FREED:
            st["stalled"] = True
            _log(sdir, "STOPPED emergency: %d bytes deleted, but only %d more free - something else fills this disk"
                 % (gone, left - first))
            break
        if settings(sdir)["scratch_emergency"] != "delete":            # switched off while it runs
            _log(sdir, "STOPPED emergency: scratch_emergency is no longer \"delete\"")
            break
        try:                                   # root mounted and marked, links on the way, git, keep: all asked again
            scratch_clean.check(path, unit=True)
        except scratch_clean.Refused as why:
            _log(sdir, "SKIPPED emergency %s - %s" % (_shown(path), _shown(str(why))))
            continue
        now = clock()
        done = _delete(sdir, path, now - days * DAY, now, "emergency")
        if done is not None:
            gone, count = gone + done[0], count + done[1]
    left = free(root)
    _log(sdir, "EMERGENCY done: %d units, %d bytes deleted; %.1f -> %.1f GiB free" % (count, gone, first / GIB, left / GIB))
    st["emergency"] = {"at": clock(), "units": count, "bytes": gone, "free_before": first, "free_after": left}


def temp_dirs(cfg, home=None):
    """([usable folders], [(folder, why refused)]) of temp_expire_dirs."""
    home = os.path.realpath(home or os.path.expanduser("~"))
    good, bad = [], []

    def parents(a):
        while True:
            yield a
            if os.path.dirname(a) == a:
                return
            a = os.path.dirname(a)

    def inside(a, b):
        """⛔ By identity, not by spelling: on a case-insensitive disk `/users/me` IS the home folder (code review A, A2)."""
        for p in parents(a):
            try:
                if os.path.samefile(p, b):
                    return True
            except OSError:
                pass
        return False

    raw = cfg.get("scratch_root")
    scratch = os.path.realpath(scratch_root.expanded(raw)) if isinstance(raw, str) and raw.strip() else None
    for given in cfg["temp_expire_dirs"]:
        path = os.path.expanduser(given)
        dots = ".." in re.split(r"[\\/]+", path)
        path = path if dots else os.path.normpath(path)
        try:
            if not scratch_root.qualified(path) or dots:
                why = "not a fully qualified path"
            elif not os.path.isdir(path):
                why = "not an existing folder"
            elif scratch_clean.is_link(path):
                why = "a link"
            else:
                path = os.path.realpath(path)
                why = ("a disk or its mount point" if os.path.ismount(path) else
                       "the home folder or above it" if inside(home, path) else
                       "it overlaps scratch_root" if scratch and (inside(path, scratch) or inside(scratch, path)) else
                       "in a git repository" if any(os.path.lexists(os.path.join(p, ".git")) for p in parents(path)) else "")
        except OSError as exc:
            why = "could not be checked (%s)" % exc.__class__.__name__
        if why:
            bad.append((given, why))
        elif path not in good:
            good.append(path)
    return good, bad


def temp_entries(folder, cutoff):
    """[(newest, bytes, path)] in a temp folder nobody touched since `cutoff`, oldest first.

    ⛔ An entry goes WHOLE or not at all. A fresh folder is not opened - deleting the old half of a live tool's folder
    breaks the tool - except Claude Code's claude-<uid>/<project>/<session>, down to the session folder (review B4).
    """
    found = []

    def judge(path, opens):
        try:
            if os.lstat(path).st_dev != dev:           # a volume mounted right here
                return
        except OSError:
            return
        s = scratch_clean.scan(path, cutoff=cutoff)
        if _old(s, cutoff):
            found.append((s["newest"], s["bytes"], path))
        elif opens and not _marked(path):
            for sub in _real_dirs(path):
                judge(sub, opens - 1)

    try:
        with os.scandir(folder) as it:
            entries = [(e.name, e.path) for e in it]
        dev = os.lstat(folder).st_dev
    except OSError:
        return []
    for name, path in entries:
        try:
            st = os.lstat(path)
        except OSError:
            continue
        if stat.S_ISREG(st.st_mode) and name.lower().endswith((".lock", ".lck", ".pid")):
            continue                                   # held or read for weeks without ever being written
        judge(path, 2 if _CLAUDE.match(name) and stat.S_ISDIR(st.st_mode) and not scratch_clean.is_link(path) else 0)
    return sorted(found)


def _listing(title, rows, now, upto=None):
    out, total = [], 0
    for newest, size, path in rows:
        if upto is not None and total >= upto:
            break
        total += size
        out.append("  %9s  %6.1f days  %s" % (_size(size), (now - newest) / DAY, _shown(path)))
    return total, "%s: %d entries, at most %s\n%s\n" % (title, len(out), _size(total), "\n".join(out))


class _Lock(object):
    """One run per machine. A thread refreshes it, so a long delete never looks abandoned (review N7)."""

    def __init__(self, sdir):
        self.path, self.stop = os.path.join(sdir, LOCK), threading.Event()
        self.me = "%d %f" % (os.getpid(), time.time())

    def take(self):
        for _ in (0, 1):
            try:
                with os.fdopen(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY), "w") as fh:
                    fh.write(self.me)
                threading.Thread(target=self._beat, daemon=True).start()
                return True
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(self.path) < LOCK_STALE:
                        return False
                    os.remove(self.path)
                except OSError:
                    return False
        return False

    def _beat(self):
        while not self.stop.wait(LOCK_STALE / 10):
            try:
                os.utime(self.path)
            except OSError:
                return

    def drop(self):
        self.stop.set()
        try:
            with open(self.path) as fh:
                if fh.read() != self.me:               # taken over while this one slept: not ours to remove
                    return
            os.remove(self.path)
        except OSError:
            pass


def run(sdir=None, clock=time.time, free=free_bytes, home=None):
    """One pass. Returns the state it stored, or None when another run holds the lock."""
    sdir = sdir or scratch_root.state_dir()
    lock = _Lock(sdir)
    if not lock.take():
        return None
    try:
        cfg, st, now = settings(sdir), _read(sdir), clock()
        root, usable, why = scratch_root.check_root(cfg["scratch_root"], None)
        if usable == "external":
            left = free(root)
            since = low_since(st, left < cfg["scratch_low_gib"] * GIB, now)
            if since is None:                          # only a disk that recovered ends "deleting does not help" (S8)
                st.pop("stalled", None)
                st.pop("listed", None)
            st.update(root=root, free=left, low_since=since)
        else:
            st.update(root=None, free=None, low_since=None)
        st.update(run_at=now, root_problem=why)
        save = lambda: _write(os.path.join(sdir, STATE), json.dumps(st, ensure_ascii=False, indent=1))  # noqa: E731
        save()                                          # first, so every session is told while this one works
        since = st["low_since"]
        told = told_at(sdir, since) if since is not None else None
        if told is not None and now - told >= WAIT:
            if cfg["scratch_emergency"] == "delete" and not st.get("stalled"):
                emergency(sdir, root, cfg, st, clock, free)
            elif cfg["scratch_emergency"] == "list" and not st.get("listed"):
                total, text = _listing("scratch, oldest first", units(root, now - cfg["scratch_min_age_days"] * DAY),
                                       now, upto=cfg["scratch_target_gib"] * GIB - st["free"])
                _write(os.path.join(sdir, LIST), text)
                _log(sdir, "LIST-ONLY emergency: would delete at most %d bytes - see %s" % (total, LIST))
                st["listed"] = True
            save()
        _temp(sdir, cfg, st, clock, home)
        save()
        return st
    finally:
        lock.drop()


def _temp(sdir, cfg, st, clock, home):
    now, mode, last = clock(), cfg["temp_expire"], _num(st, "temp_at")
    if mode == "off" or not cfg["temp_expire_dirs"]:
        return
    if st.get("temp_mode") == mode and last is not None and 0 <= now - last < TEMP_EVERY:
        return
    good, bad = temp_dirs(cfg, home)
    for given, why in bad:
        _log(sdir, "REFUSED temp_expire_dirs %s - %s" % (given, why))
    cutoff, count, total, texts = now - cfg["temp_expire_days"] * DAY, 0, 0, []
    for folder in good:
        rows = temp_entries(folder, cutoff)
        if mode == "list":
            size, text = _listing("temp " + folder, rows, now)
            count, total = count + len(rows), total + size
            texts.append(text)
            continue
        for _newest, _size_, path in rows:
            if settings(sdir)["temp_expire"] != "delete":              # switched off while it runs
                break
            done = _delete(sdir, path, cutoff, clock(), "temp")
            if done is not None:
                count, total = count + done[1], total + done[0]
    if mode == "list":
        _write(os.path.join(sdir, "temp-" + LIST), "\n".join(texts))
    _log(sdir, "TEMP %s: %d entries, %d bytes" % ("LIST-ONLY" if mode == "list" else "deleted", count, total))
    st.update(temp_at=now, temp_mode=mode, temp={"entries": count, "bytes": total})


def dry_run(sdir):
    cfg, now = settings(sdir), time.time()
    root, usable, why = scratch_root.check_root(cfg["scratch_root"], None)
    if usable == "external":
        print("scratch %s: %.1f GiB free; the emergency starts under %g GiB (mode %s)"
              % (root, free_bytes(root) / GIB, cfg["scratch_low_gib"], cfg["scratch_emergency"]))
        print(_listing("untouched for %g days, oldest first" % cfg["scratch_min_age_days"],
                       units(root, now - cfg["scratch_min_age_days"] * DAY), now)[1])
    else:
        print("scratch_root: %s" % (why or "not set"))
    good, bad = temp_dirs(cfg)
    for given, why in bad:
        print("temp folder REFUSED %s - %s" % (given, why))
    for folder in good:
        print(_listing("temp %s, untouched for %g days (mode %s)" % (folder, cfg["temp_expire_days"], cfg["temp_expire"]),
                       temp_entries(folder, now - cfg["temp_expire_days"] * DAY), now)[1])
    print("scratch_expire: nothing was deleted (dry run)")
    return 0


def main(argv):
    sdir = scratch_root.state_dir()
    if "--dry-run" in argv:
        return dry_run(sdir)
    if "--status" in argv:
        print(json.dumps({"settings": settings(sdir), "last_run": _read(sdir), "log": os.path.join(sdir, LOG)},
                         ensure_ascii=False, indent=1))
        return 0
    if "--run" in argv:
        try:
            run(sdir)
        except Exception as exc:                        # detached: the log is the only place anybody can see it
            _log(sdir, "RUN-FAILED %s: %s" % (exc.__class__.__name__, exc))
            return 1
        return 0
    print(__doc__.split("\n\n")[1])
    return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    sys.exit(main(sys.argv[1:]))
