#!/usr/bin/env python3
"""Tell sessions about disk space; delete nothing (0.99.0, was scratch_expire.py).

ADR Memory/tasks/20261226-092738-codex-log-prune, the owner's principle of 2026-12-26: this plugin only reminds, because it cannot
know what a project still needs. The project's own sessions delete, with scratch_clean.py and codex_clean.py.

  task_note()   a session that writes its task's HANDOFF.md or RESULT.md is told what scratch that task left.
  low_notice()  every session and sub-agent is told when a disk its project uses has 30 %, 20 % or 10 % free or less: clean your own
                leftovers; nothing left -> warn the owner, and at 10 % write HANDOFF.md and stop. Nothing is refused.

`python3 disk_space.py` prints the disks and what they have free.
"""

import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codex_usage  # noqa: E402
import scratch_clean  # noqa: E402
import scratch_root  # noqa: E402

GIB = 2 ** 30
MIB = 2 ** 20
DAY = 86400
NOTE_MIN, NOTE_GROWN = 100 * MIB, 1 * GIB
NOTE_SECONDS = 2.0
REARM = 2.0                 # percent above a band before the same band is told again: 9.9 / 10.1 % must not repeat it
AGAIN = 3600                # at the stop line, say it again this often
WARN, STOP = [30, 20], 10


def bands(cfg):
    """[highest .. stop] percentages; a value that makes no sense falls back to the default."""
    def num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v < 100
    warn, stop = cfg.get("disk_warn_pct"), cfg.get("disk_stop_pct")
    warn = warn if isinstance(warn, list) and all(num(v) for v in warn) else WARN
    stop = stop if num(stop) else STOP
    return sorted({float(v) for v in warn if v > stop}, reverse=True) + [float(stop)]


def disks(project, sdir, usage=None):
    """[{"paths", "total", "free"}] of the disks this project fills. Two with one total and nearly the same free space are ONE disk:
    the volumes of an APFS container have different device numbers and share their space."""
    usage = usage or shutil.disk_usage
    home = os.path.expanduser("~")
    raw = scratch_root.expanded(scratch_root.configured(sdir))
    found = []
    for path in (project, os.path.join(home, ".claude"), codex_usage.default_home(), raw):
        try:
            if not path or not os.path.isdir(path):
                continue
            u = usage(path)
        except OSError:
            continue
        if u.total <= 0:
            continue
        for d in found:
            if d["total"] == u.total and abs(d["free"] - u.free) < GIB:
                if path not in d["paths"]:
                    d["paths"].append(path)
                break
        else:
            found.append({"paths": [path], "total": u.total, "free": u.free})
    return found


def low_notice(found, told, limits, tools, now=None, agent=False):
    """(text for the model, line for the owner, new `told`), texts None when there is nothing to say.

    `told`: {disk: [how many bands down it was told, when]}. ⛔ A disk is known by its total size, not by a path: the first path is
    the current project, and it changes whenever the shell moves (6 notices in 7 calls, review M2). `tools`: (scratch_clean command, codex_clean command)."""
    now = time.time() if now is None else now
    out, texts, screens = {}, [], []
    for d in found:
        key, pct = str(d["total"]), 100.0 * d["free"] / d["total"]
        if sum(o["total"] == d["total"] for o in found) > 1:
            key += " " + d["paths"][-1]
        level = sum(pct <= b for b in limits)
        try:
            was, at = int(told[key][0]), float(told[key][1])
        except (KeyError, IndexError, TypeError, ValueError):
            was, at = 0, 0.0
        was = min(max(was, 0), len(limits))
        while was > level and pct >= limits[was - 1] + REARM:
            was -= 1
        stop = level == len(limits)
        if level > was or (stop and not 0 <= now - at < AGAIN):
            texts.append(_text(d, pct, limits, stop, tools, agent))
            screens.append(_screen(d, pct, stop))
            was, at = level, now
        if was:
            out[key] = [was, at]
    return "\n\n".join(texts) or None, (None if agent else "\n".join(screens) or None), out


def _text(d, pct, limits, stop, tools, agent):
    where = "dispatch-guard: DISK SPACE - %.1f of %.0f GiB free (%.1f%%) on the disk of %s." % (
        d["free"] / GIB, d["total"] / GIB, pct, ", ".join(d["paths"]))
    if agent:
        return where + (" Write nothing large there. %sPut this line in your report." % (
            "This is at the %g%% stop line: finish your unit, start nothing beyond it. " % limits[-1] if stop else ""))
    scratch, codex = tools
    text = where + (
        " A full disk loses data. This plugin deletes nothing; you clean what is YOUR project's:\n"
        "1. Finished scratch (`%s --unit <path>...`), build output nobody uses now, and your project's old Codex sessions and images (`%s` shows "
        "them, `--delete` deletes). First copy to evidence/ what a report cites. Never another project's or role's files, a running build's or "
        "sub-agent's folder, or anything git tracks.\n" % (scratch, codex))
    if stop:
        return text + (
            "2. ⛔ Nothing left to delete? This is at the %g%% stop line: finish what is in flight, commit, write HANDOFF.md in your task folder, start NO "
            "new task, and ask the owner to make room now, naming the disk and what fills it. Go on when it is above %g%%." % (limits[-1], limits[-1]))
    return text + (
        "2. Nothing left to delete? Warn the owner now: which disk, how much is free, what fills it. At %g%% all work stops." % limits[-1])


def _screen(d, pct, stop):
    line = "dispatch-guard: 磁碟空間不足：%s 所在的磁碟剩 %.1f GiB（%.1f%%）。" % ("、".join(d["paths"]), d["free"] / GIB, pct)
    return line + ("已要求這個 session 先清理自己專案的殘留；清不出來就寫好交接、停止作業。請儘快騰出空間。" if stop else
                   "已提醒這個 session 清理自己專案的殘留。")


def retired(sdir):
    """The owner's line when this machine's config still asks for 0.97.0's automatic deletion, which no longer exists; else None."""
    try:
        with open(os.path.join(sdir, "config.json"), encoding="utf-8") as fh:
            disk = json.load(fh)
    except (OSError, ValueError):
        return None
    disk = disk if isinstance(disk, dict) else {}
    section = disk.get("dispatch") if isinstance(disk.get("dispatch"), dict) else {}
    keys = [k for k in ("scratch_emergency", "temp_expire") if disk.get(k, section.get(k)) == "delete"]
    mark = os.path.join(sdir, "disk-delete-retired.told")
    if not keys or os.path.exists(mark):
        return None
    try:
        with open(mark, "w", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    except OSError:                                      # a full disk: the notice about it matters more than this line
        return None
    return ("dispatch-guard: 0.99.0 起不再自動刪除任何檔案，config.json 裡的 %s 已經沒有作用。磁碟空間不足時只提醒，由各專案的 session 自己清理。"
            % "、".join(keys))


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
        "Nothing is deleted for you." % ("at least " if more else "", _size(total), "\n".join(lines),
                                             scratch_clean.KEEP, cleaner))


def _size(n):
    return "%.1f GiB" % (n / GIB) if n >= GIB else "%.0f MiB" % (n / MIB)


def _marked(folder):
    return os.path.lexists(os.path.join(folder, scratch_clean.KEEP))


if __name__ == "__main__":
    for _d in disks(os.getcwd(), scratch_root.state_dir()):
        print("%6.1f of %.0f GiB free (%.1f%%)  %s" % (_d["free"] / GIB, _d["total"] / GIB, 100.0 * _d["free"] / _d["total"], ", ".join(_d["paths"])))
