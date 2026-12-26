#!/usr/bin/env python3
"""0.94.0: the claude.ai web usage reader (hooks/web_usage.py + hooks/web_usage.cjs).

ADR Memory/tasks/20261219-032624-usage-web-cookie/ADR.md (accepted 2026-12-19).

Part 1 - the Python half with the browser half stubbed: every guard of "How it reads", the spacing, the keep-alive,
the setup question's conditions, the never-used number rule.
Part 2 - web_usage.cjs end to end against a throwaway HEADLESS Chrome on test port 9376 and a local HTTP server that
plays claude.ai (fake /api/account and /api/organizations/<org>/usage). ⛔ No request ever goes to claude.ai, and no
window appears. A missing Node or Chrome is a FAILURE, never a quiet skip. The test kills the Chrome it started.
"""

import contextlib
import functools
import http.server
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _debugpaths import fresh_scratch, repo_path, scratch_dir as _scratch_cm  # noqa: E402


def scratch_dir(name):
    """The directory itself: _debugpaths.scratch_dir is a context manager that never removes it."""
    with _scratch_cm(name) as d:
        return d

sys.path.insert(0, repo_path("hooks"))
import usage as U          # noqa: E402
import web_usage as W      # noqa: E402

FAILS = []
ACCOUNT, ORG, OTHER = "acc-1111", "org-2222", "acc-9999"
CHROMES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
           os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
           "/usr/bin/google-chrome", "/usr/bin/chromium"]
PORT = 9376
# ⚠ WIN review: the environment as it was BEFORE fresh() points HOME/USERPROFILE at a scratch home. On Windows a
# headless Chrome started with a fake USERPROFILE never opens its debugging port (measured 2026-12-19, 60 s, three
# runs; HOME alone is harmless) - so Chrome gets the real environment.
REAL_ENV = dict(os.environ)


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def iso(epoch):
    # ⚠ WIN review: keep the fraction. With ".000000" the O1 skew came out 599.x and was logged as 599 whenever
    # the clock's fraction was above .5 - the O1 check failed about half the time.
    return "%s.%06d+00:00" % (time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch)),
                             int(round((epoch % 1) * 1e6)) % 1000000)


def usage_body(now, five=36.0, seven=12.0, as_of=None):
    return {"five_hour": {"utilization": five, "resets_at": iso(now + 3 * 3600)},
            "seven_day": {"utilization": seven, "resets_at": iso(now + 4 * 86400)},
            "seven_day_breakdown": {"as_of": iso(now if as_of is None else as_of)}}


def fresh(name):
    d = scratch_dir(name)
    home = os.path.join(d, "home")
    os.makedirs(os.path.join(home, ".claude", "dispatch-guard", "browsers"), exist_ok=True)
    os.environ["HOME"] = os.environ["USERPROFILE"] = home
    sdir = os.path.join(d, "state")
    os.makedirs(sdir, exist_ok=True)
    # 0.95.1: the reader is chosen by Claude Code's CURRENT account, read through CLAUDE_CONFIG_DIR/.claude.json - so
    # the fixture is that file, and identity(None), load_state() and usage._current_account() all read it.
    os.environ["CLAUDE_CONFIG_DIR"] = d
    os.environ.pop(U.CLAUDE_JSON_ENV, None)
    cj = os.path.join(d, ".claude.json")
    sign_in(cj, ACCOUNT)
    return sdir, U.config(sdir), cj


def sign_in(cj, acct, org=ORG, label=None):
    """Claude Code signed in to `acct`; `label` is the usage label (cachedUsageUtilization), absent when None."""
    body = {"oauthAccount": {"accountUuid": acct, "organizationUuid": org}}
    if label:
        body["cachedUsageUtilization"] = {"accountUuid": label}
    with open(cj, "w", encoding="utf-8") as f:
        json.dump(body, f)


def ok_result(now, **kw):
    body = usage_body(now, **kw)
    data = {k: v for k, v in body.items() if k != "seven_day_breakdown"}
    return {"kind": "ok", "as_of": body["seven_day_breakdown"]["as_of"], "data": data,
            "browser_id": "ws://b/1", "target_id": "T1"}


def log_lines(sdir):
    try:
        with open(os.path.join(sdir, "fetch.log"), encoding="utf-8") as f:
            return [l for l in f.read().splitlines() if " WEB " in l]
    except OSError:
        return []


# --------------------------------------------------------------------------- part 1

def part1():
    now = float(int(time.time()))      # whole seconds: iso() drops the fraction, so skew is exact
    sdir, cfg, cj = fresh("py-read")
    check(W.run(sdir, cfg, U, now=now, runner=lambda m, i: ok_result(now), cfg_json=cj) == "no-reader",
          "no reader set up -> nothing read")

    W.save_state(sdir, {"port": 9400, "pending": True, "browser_id": None, "target_id": "T1"})
    seen = []
    def runner(mode, inp):
        seen.append(inp)
        return ok_result(now)
    r = W.run(sdir, cfg, U, now=now, runner=runner, cfg_json=cj)
    rec = U.read_json(cfg["token_usage_file"]) or {}
    st = W.load_state(sdir)
    check(r == "ok" and rec.get("source") == "web" and round(rec["five_hour"]["used_percentage"]) == 36
          and round(rec["seven_day"]["used_percentage"]) == 12, "a matching reading is stored, marked source web")
    check(seen[0]["account"] == ACCOUNT and seen[0]["org"] == ORG and seen[0]["setup"] is True,
          "Claude Code's current account and org go to the browser half; setup flag while pending")
    check(st["pending"] is False and st["browser_id"] == "ws://b/1" and st["next_reload"] - now >= 25 * 60
          and st["next_reload"] - now <= 35 * 60, "the first good read finishes setup; reload in 25-35 min")
    check(rec["ts"] <= int(now * 1000), "ts = min(as_of, now)")

    st = W.load_state(sdir)
    st["pending"] = True
    W.save_state(sdir, st)
    W.run(sdir, cfg, U, now=now + 0.5, runner=lambda m, i: dict(ok_result(now + 0.5), minimize_refused="no"),
          cfg_json=cj)
    check(any("Chrome refused to minimize it: no" in l for l in log_lines(sdir)),
          "a minimize Chrome refuses during setup is logged, and the read still counts")

    # not newer: the same answer again is refused
    r = W.run(sdir, cfg, U, now=now + 1, runner=lambda m, i: ok_result(now), cfg_json=cj)
    check(r == "not-newer", "an answer not newer than the stored record is refused")

    # O1: as_of 10 minutes AHEAD of the clock - stored anyway (newer), ts clamped to now, WEB skew logged
    r = W.run(sdir, cfg, U, now=now + 60, runner=lambda m, i: ok_result(now + 60, as_of=now + 660), cfg_json=cj)
    rec = U.read_json(cfg["token_usage_file"]) or {}
    check(r == "ok" and rec["ts"] == int((now + 60) * 1000) and any("WEB skew 600" in l for l in log_lines(sdir)),
          "O1: a far-off as_of that is newer is stored, ts clamped to now, skew logged")

    # no as_of -> nothing stored
    res = ok_result(now + 120)
    res["as_of"] = None
    check(W.run(sdir, cfg, U, now=now + 120, runner=lambda m, i: res, cfg_json=cj) == "no-as-of",
          "an answer without as_of is not stored")

    # account mismatch (0.95.1): no write, a sign-in request instead of bad_since, logged once for two failures
    before = open(cfg["token_usage_file"], encoding="utf-8").read()
    n0 = len(log_lines(sdir))
    for k in range(2):
        r = W.run(sdir, cfg, U, now=now + 200 + k, runner=lambda m, i: {"kind": "account"}, cfg_json=cj)
    st = W.load_state(sdir)
    check(r == "account" and open(cfg["token_usage_file"], encoding="utf-8").read() == before
          and st.get("bad_since") is None and st.get("signin") == {"since": now + 200, "kind": "account", "told": None}
          and len(log_lines(sdir)) == n0 + 2,
          "account mismatch: nothing written, one sign-in request, two log lines (request + kind) for two failures")
    check(W.working(st, now + 200 + 31 * 60) and W.should_ask(sdir, None, now + 200 + 31 * 60) == "set-up",
          "a reader waiting for a sign-in is not re-offered as a new setup")
    W.run(sdir, cfg, U, now=now + 400, runner=lambda m, i: ok_result(now + 400), cfg_json=cj)
    check(W.load_state(sdir).get("signin") is None, "a good read clears the sign-in request")
    for k in range(2):
        W.run(sdir, cfg, U, now=now + 450 + k, runner=lambda m, i: {"kind": "closed"}, cfg_json=cj)
    st = W.load_state(sdir)
    check(st.get("bad_since") == now + 450 and st.get("signin") is None
          and W.working(st, now + 450 + 29 * 60) and not W.working(st, now + 450 + 31 * 60),
          "closed: bad_since set once; silent 30 minutes -> no longer working (asked again)")
    W.run(sdir, cfg, U, now=now + 600, runner=lambda m, i: ok_result(now + 600), cfg_json=cj)
    check(W.load_state(sdir).get("bad_since") is None, "a good read clears bad_since")

    # run lock: a read while another holds it
    open(os.path.join(sdir, W.RUN_LOCK), "w").close()
    check(W.run(sdir, cfg, U, now=time.time(), runner=lambda m, i: ok_result(now), cfg_json=cj) == "busy",
          "one run at a time (the run lock)")
    os.remove(os.path.join(sdir, W.RUN_LOCK))

    # mutation guard: the account check is the browser half's; the Python half never stores a non-ok kind
    for kind in ("org", "taken", "closed", "not-signed-in", "shape", "error"):
        before = open(cfg["token_usage_file"], encoding="utf-8").read()
        W.run(sdir, cfg, U, now=now + 500, runner=lambda m, i, k=kind: {"kind": k}, cfg_json=cj)
        check(open(cfg["token_usage_file"], encoding="utf-8").read() == before, "kind %s writes nothing" % kind)


def part1_spacing():
    now = time.time()
    sdir, cfg, cj = fresh("py-due")
    check(not W.due(sdir, cfg, None, now), "no reader -> no child")
    W.save_state(sdir, {"port": 9400, "pending": False})
    old = {"ts": int((now - 3600) * 1000)}
    check(not W.due(sdir, cfg, old, now), "API healthy (no fetch.failing) -> no child")
    open(os.path.join(sdir, "fetch.failing"), "w").close()
    check(W.due(sdir, cfg, old, now), "API failing, figure old -> a child")
    check(not W.due(sdir, cfg, old, now + 10), "the 5-minute spacing holds")
    os.utime(os.path.join(sdir, W.CLAIM), (now - 301, now - 301))
    check(W.due(sdir, cfg, old, now), "after 5 minutes, another")
    check(not W.due(sdir, cfg, {"ts": int((now + 390) * 1000)}, now + 400), "a fresh figure -> no child")
    os.environ["DISPATCH_GUARD_WEB_USAGE"] = "0"
    os.utime(os.path.join(sdir, W.CLAIM), (now - 999, now - 999))
    check(not W.due(sdir, cfg, old, now), "DISPATCH_GUARD_WEB_USAGE=0 switches it off")
    del os.environ["DISPATCH_GUARD_WEB_USAGE"]
    with open(os.path.join(sdir, "config.json"), "w") as f:
        json.dump({"web_usage": "off"}, f)
    check(not W.due(sdir, cfg, old, now), 'config "web_usage": "off" switches it off')
    os.remove(os.path.join(sdir, "config.json"))

    # keep-alive: one reload per machine
    started = []
    real = W._start
    W._start = lambda s, u, flag: started.append(flag)
    try:
        st = W.load_state(sdir)
        st["next_reload"] = now - 1
        W.save_state(sdir, st)
        a = W.tick(sdir, cfg, "usage.py", now=now)
        b = W.tick(sdir, cfg, "usage.py", now=now + 1)
        check(a == "reload" and b is None and started == ["--web-reload"],
              "keep-alive: due -> one reload child; a second watcher skips it")
        st = W.load_state(sdir)
        st["pending"] = True
        W.save_state(sdir, st)
        os.utime(os.path.join(sdir, W.CLAIM), (now - 61, now - 61))
        check(W.tick(sdir, cfg, "usage.py", now=now) == "read" and started[-1] == "--web-usage",
              "pending setup: the watcher starts a read to finish it, API failing or not")
    finally:
        W._start = real

    # reload outcomes
    st = W.load_state(sdir)
    st["pending"] = False
    W.save_state(sdir, st)
    r = W.reload_run(sdir, now=now, runner=lambda m, i: {"kind": "focused"}, cfg_json=cj)
    check(r == "focused" and abs(W.load_state(sdir)["next_reload"] - (now + 300)) < 1,
          "a focused tab is not reloaded; tried again in 5 minutes")
    r = W.reload_run(sdir, now=now, runner=lambda m, i: {"kind": "reloaded"}, cfg_json=cj)
    nr = W.load_state(sdir)["next_reload"] - now
    check(r == "reloaded" and 25 * 60 <= nr <= 35 * 60, "a reload sets the next one 25-35 minutes out")


def part1_ask_and_port():
    now = time.time()
    sdir, cfg, cj = fresh("py-ask")
    old = int((now - 3600) * 1000)
    check(W.should_ask(sdir, old, now) == "api-ok", "API healthy -> not asked")
    open(os.path.join(sdir, "fetch.failing"), "w").close()
    check(W.should_ask(sdir, int((now - 600) * 1000), now) == "recent", "figure younger than 30 min -> not asked")
    have_env = bool(W.node() and W.chrome())
    check(W.should_ask(sdir, old, now) == (None if have_env else "no-node"), "failing for 30 min -> asked")
    seen = os.path.join(sdir, "s1.seen")
    ctx, screen, line = W.prompt_notice(sdir, "sid-one-1234", seen, old, now)
    check(bool(ctx) == have_env and ("other users'" in ctx if ctx else True) and ("--setup" in ctx if ctx else True),
          "the agent is told to ask, with the full exposure text and the three commands")
    check(W.prompt_notice(sdir, "sid-one-1234", seen, old, now) == ("", "", ""), "never twice in one session")
    check(W.should_ask(sdir, old, now + 60) in ("asked", "no-node"), "no answer = Not now: not asked again within a day")
    W._save_choice(sdir, "never")
    check(W.should_ask(sdir, old, now + 2 * 86400) == "never", "Never is remembered")

    # never-used number: a registry entry (closed included) or a profile folder rules a number out
    reg = os.path.join(W.browser_home(), "browsers", "registry.json")
    lo, _hi = W.m_range()
    with open(reg, "w", encoding="utf-8") as f:
        json.dump({"entries": {str(lo): {"state": "closed", "note": "someone@site"}}}, f)
    os.makedirs(os.path.join(W.browser_home(), "browsers", "profiles", str(lo + 1)), exist_ok=True)
    p = W.pick_port()
    check(p is not None and p >= lo + 2, "a closed or profiled number is never taken (picked %s)" % p)
    check(W.pick_port({"port": 9444}) == 9444, "the stored number is reopened first")


def part1_forced_first():
    """0.99.1: after a sign-in change a forced read comes first; the browser only when that has failed."""
    import cli_usage as C
    import dispatch_gate as G
    now = time.time()
    sdir, cfg, cj = fresh("py-forced")
    env = os.environ.get("DISPATCH_GUARD_CLI_FALLBACK")
    os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = "1"      # note_api() must run; the two children are stubbed below
    starts = C.maybe_start, W.maybe_start
    C.maybe_start = W.maybe_start = lambda *a, **k: False
    sid, root = "sid-forced-1", os.path.dirname(sdir)
    saved = W.node, W.chrome, U.fetch, G.owner_prompt
    W.node = W.chrome = lambda: "here"
    G.owner_prompt = lambda payload, s, i: True

    def record(acct):
        with open(cfg["token_usage_file"], "w", encoding="utf-8") as f:
            json.dump({"ts": int((time.time() - 60) * 1000), "acct": acct, "five_hour": {
                "used_percentage": 95, "resets_at": int(now + 3600)}, "seven_day": None}, f)

    def prompt(i=sid):
        return G.web_usage_prompt({"prompt": "go on"}, root, sdir, i)

    def force(result):
        U.fetch = lambda c, s: dict(result, ts=int(time.time() * 1000)) if isinstance(result, dict) else result
        with contextlib.redirect_stdout(io.StringIO()) as out:
            U.fetch_now(sdir, cfg, force=True)
        return out.getvalue()
    try:
        good = {"five_hour": {"used_percentage": 3, "resets_at": int(now + 9000)}, "seven_day": None}
        sign_in(cj, OTHER, label=OTHER)
        record(ACCOUNT)
        open(os.path.join(sdir, "fetch.failing"), "w").close()
        v = U.verdict(sdir, cfg)
        check(v["verdict"] == "NO-DATA" and "--fetch-now --force" in v["text"], "another account's figure: the verdict names the forced read")
        ctx, screen = prompt()
        check("--fetch-now --force" in ctx and "--setup" not in ctx and not screen, "after a sign-in change: a forced read first, no browser question")
        check(prompt("sid-forced-2")[0] == ctx, "nothing is used up: until somebody ran it, every session hears it")
        check("FAILED" not in force(good) and prompt() == ("", ""), "the forced read worked: no word about a browser")
        record(ACCOUNT)
        out = force("HTTP 429 rate limited (Retry-After 3600 s)")
        check("fetch FAILED" in out, "a refused forced read says so")
        v = U.verdict(sdir, cfg, cheap=True)
        check(v["verdict"] == "NO-DATA" and v.get("other_account") and "--force" not in v["text"] and "--force" not in out,
              "after it failed the verdict no longer asks for another one")
        ctx, screen = prompt("sid-forced-2")
        check("--setup" in ctx and "--fetch-now" not in ctx and screen, "the forced read failed: now the browser question comes")
        sign_in(cj, "acc-3333", label="acc-3333")
        os.remove(os.path.join(sdir, W.ASKED))
        check("--fetch-now --force" in prompt("sid-forced-3")[0], "a failure of another account does not count for this one")
        check("--fetch-now --force" in U.verdict(sdir, cfg)["text"], "and the verdict names the command again for this one")
        force("HTTP 403")
        t = time.time() + 60
        os.utime(os.path.join(sdir, "fetch.failing"), (t, t))
        check("--fetch-now --force" in prompt("sid-forced-3")[0], "nor does one from an earlier run of failures")
        # the reader browser of this account wants a sign-in: its window stays where it is until a forced read failed
        del SPAWNS[:]
        W._write_json(os.path.join(sdir, W.READERS), {"readers": {W.current_key(): {
            "port": 9400, "pending": False, "signin": {"kind": "org", "told": None}}}})
        check("--fetch-now --force" in prompt("sid-forced-4")[0] and not SPAWNS, "a sign-in request waits for it too, and no window is shown")
        os.remove(os.path.join(sdir, "fetch.failing"))
        check(prompt("sid-forced-4") == ("", "") and not SPAWNS, "and is not made while the API answers")
        force("HTTP 403")
        check("M9400" in prompt("sid-forced-4")[0] and SPAWNS == [9400], "after the failed forced read the sign-in request comes, with its window")
        force(good)
        W._write_json(os.path.join(sdir, W.READERS), {"readers": {W.current_key(): {
            "port": 9400, "pending": False, "signin": {"kind": "org", "told": None}}}})
        open(os.path.join(sdir, "fetch.failing"), "w").close()
        check("--fetch-now --force" in prompt("sid-forced-5")[0], "a forced read that WORKED a moment ago is no failed one")
        W._write_json(os.path.join(sdir, "config.json"), {"web_usage": "off"})
        check(prompt("sid-forced-5") == ("", ""), "web_usage off: silent")
    finally:
        W.node, W.chrome, U.fetch, G.owner_prompt = saved
        C.maybe_start, W.maybe_start = starts
        if env is None:
            os.environ.pop("DISPATCH_GUARD_CLI_FALLBACK", None)
        else:
            os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = env


TOOL_CALLS = []      # every browser.cjs call part 1 makes: recorded, NEVER run (a real M9400 may be listening)
SPAWNS = []


def part1_readers():
    """0.95.1, ADR Memory/tasks/20261219-102800-web-reader-new-tab/ADR.md: one reader per Claude Code account."""
    now = float(int(time.time()))
    sdir, cfg, cj = fresh("py-readers")
    ka, kb = W._h(ACCOUNT), W._h(OTHER)

    # migration: 0.94.0's single reader becomes the current account's; web-usage.json is never written again
    old = os.path.join(sdir, W.STATE)
    with open(old, "w", encoding="utf-8") as f:
        json.dump({"port": 9400, "pending": False, "target_id": "T0", "bad_since": now - 99, "last_kind": "account"}, f)
    before = open(old, encoding="utf-8").read()
    st = W.load_state(sdir)
    check(st and st["port"] == 9400 and st["_key"] == ka and st["bad_since"] == now - 99,
          "migration: the 0.94.0 reader becomes the current account's, as it was")
    W.run(sdir, cfg, U, now=now, runner=lambda m, i: ok_result(now), cfg_json=cj, tool_runner=TOOL_CALLS.append)
    m = json.load(open(os.path.join(sdir, W.READERS), encoding="utf-8"))
    check(list(m["readers"]) == [ka] and open(old, encoding="utf-8").read() == before,
          "migration: web-readers.json written, keyed by a hash; web-usage.json untouched (downgrade-safe)")
    check(ACCOUNT not in json.dumps(m) and ORG not in json.dumps(m), "the map holds hashes, never an account id")
    s2, _c2, cj2 = fresh("py-migrate-other")
    with open(os.path.join(s2, W.STATE), "w", encoding="utf-8") as f:
        json.dump({"port": 9400, "account_hash": kb, "bad_since": now - 99, "last_kind": "account"}, f)
    r_other = W.readers(s2, ka).get(kb) or {}
    check(r_other.get("port") == 9400 and r_other.get("bad_since") is None and r_other.get("last_kind") is None
          and W.load_state(s2) is None,
          "migration: a reader of another account keeps its number, its old silence cleared; not the current one's")
    os.environ["CLAUDE_CONFIG_DIR"] = os.path.dirname(cj)          # back to this case's Claude Code

    # the lock: held -> refused within the wait; stale (older than MAP_STALE) -> taken over
    lock = os.path.join(sdir, W.READERS_LOCK)
    open(lock, "w").close()
    t0 = time.time()
    ok, _ = W.update_readers(sdir, lambda mm: mm.update(x=1), ka, wait=0.3)
    check(not ok and 0.25 <= time.time() - t0 < 2 and "x" not in json.load(open(os.path.join(sdir, W.READERS))),
          "the map lock: a held lock refuses the write after the wait, and nothing is written")
    os.utime(lock, (time.time() - W.MAP_STALE - 5,) * 2)
    ok, _ = W.update_readers(sdir, lambda mm: None, ka, wait=0.3)
    check(ok and not os.path.exists(lock), "the map lock: a stale lock is taken over and released")

    # per-account selection
    W.save_state(sdir, {"_key": kb, "port": 9401, "pending": False, "target_id": "TB"})
    seen = []
    W.run(sdir, cfg, U, now=now + 10, runner=lambda md, i: seen.append(i) or ok_result(now + 10), cfg_json=cj,
          tool_runner=TOOL_CALLS.append)
    sign_in(cj, OTHER)
    W.run(sdir, cfg, U, now=now + 20, runner=lambda md, i: seen.append(i) or ok_result(now + 20), cfg_json=cj,
          tool_runner=TOOL_CALLS.append)
    check([i["port"] for i in seen] == [9400, 9401] and seen[1]["target_id"] == "TB" and seen[1]["account"] == OTHER,
          "each account reads with its own browser (A -> M9400, then B -> M9401 with B's tab)")
    check(W.load_state(sdir)["port"] == 9401 and W.load_state(sdir, ka)["port"] == 9400,
          "load_state follows Claude Code's current account; the other reader stays")

    # Claude Code switches account DURING the browser call: nothing stored
    rec0 = open(cfg["token_usage_file"], encoding="utf-8").read()

    def switching(md, i):
        sign_in(cj, ACCOUNT)
        return ok_result(now + 30)
    check(W.run(sdir, cfg, U, now=now + 30, runner=switching, cfg_json=cj, tool_runner=TOOL_CALLS.append) == "switched"
          and open(cfg["token_usage_file"], encoding="utf-8").read() == rec0,
          "an account switch during the browser call -> kind switched, nothing stored")

    # a sign-in request: opened by account/org/not-signed-in, told ONCE with the browser shown, fast for 30 min
    sign_in(cj, ACCOUNT)
    W.run(sdir, cfg, U, now=now + 40, runner=lambda md, i: {"kind": "org"}, cfg_json=cj, tool_runner=TOOL_CALLS.append)
    st = W.load_state(sdir)
    check(W.signin_open(st) and st["signin"]["kind"] == "org" and st["signin"]["told"] is None,
          "kind org opens a sign-in request, not yet told")
    seen = []
    W.run(sdir, cfg, U, now=now + 41, runner=lambda md, i: seen.append(i) or {"kind": "signing-in"}, cfg_json=cj,
          tool_runner=TOOL_CALLS.append)
    check(seen and seen[0]["signin"] is True, "while a sign-in is open the browser half is told: navigate nothing")
    del SPAWNS[:]
    ctx, screen, line = W.signin_notice(sdir, now=now + 50, spawn=lambda s, p: SPAWNS.append(p))
    check("M9400" in ctx and "M9400" in screen and line == "WEB-SIGNIN-ASKED M9400" and SPAWNS == [9400],
          "the owner is told which browser (M9400), and that browser is shown at the same moment")
    check(ACCOUNT not in ctx + screen + line and ORG not in ctx + screen + line and "@" not in ctx + screen,
          "the sign-in request names no account, org or email")
    # WIN review of 0.95.1: only macOS raises the window (osascript); elsewhere it is only restored, so the owner
    # must not be told it is in front.
    if sys.platform == "darwin":
        check("brought to the front" in ctx and "in front now" in screen,
              "macOS: the owner is told the browser is in front")
    else:
        check("brought to the front" not in ctx and "in front now" not in screen
              and "behind" in ctx and "behind" in screen,
              "not macOS: the owner is told the window is restored, never that it is in front")
    check(W.signin_notice(sdir, now=now + 60, spawn=lambda s, p: SPAWNS.append(p)) == ("", "", "")
          and SPAWNS == [9400], "told once per request: a second prompt says nothing and shows nothing")
    st = W.load_state(sdir)
    check(W._fast(st, now + 50 + 29 * 60) and not W._fast(st, now + 50 + 31 * 60),
          "reads every minute for 30 minutes after the telling, then the normal rule")
    if os.path.exists(os.path.join(sdir, W.CLAIM)):
        os.remove(os.path.join(sdir, W.CLAIM))
    t1 = time.time()          # the claim is stamped with the real clock, so these two use it
    fresh_rec = {"ts": int(t1 * 1000)}                    # a fresh figure, and no fetch.failing: the API is healthy
    check(W.due(sdir, cfg, fresh_rec, t1 + 1) and not W.due(sdir, cfg, fresh_rec, t1 + 2),
          "a told sign-in request reads even with the API healthy, still spaced one a minute")
    os.utime(os.path.join(sdir, W.CLAIM), (now - 999,) * 2)
    check(not W.due(sdir, cfg, {"ts": int((now + 50 + 31 * 60) * 1000)}, now + 50 + 31 * 60),
          "past 30 minutes a sign-in request no longer forces reads")
    del TOOL_CALLS[:]
    for kind in ("account", "not-signed-in", "shape", "signing-in", "closed"):
        W.run(sdir, cfg, U, now=now + 200, runner=lambda md, i, k=kind: {"kind": k}, cfg_json=cj,
              tool_runner=TOOL_CALLS.append)
    st = W.load_state(sdir)
    check(W.signin_open(st) and st["signin"]["kind"] == "org" and TOOL_CALLS == [],
          "only ok clears a sign-in request (account, not-signed-in, shape, signing-in, closed do not)")
    W.run(sdir, cfg, U, now=now + 300, runner=lambda md, i: ok_result(now + 300), cfg_json=cj,
          tool_runner=TOOL_CALLS.append)
    st = W.load_state(sdir)
    check(not W.signin_open(st) and TOOL_CALLS == [["minimize", "9400", "--role", W.ROLE]]
          and any("WEB signed in again M9400" in l for l in log_lines(sdir)),
          "ok clears it, minimizes that browser and says so in the log")

    # show(): restore, then the raise; a refused raise is logged
    del TOOL_CALLS[:]
    msg = W.show(sdir, 9400, tool_runner=lambda a: TOOL_CALLS.append(a) or (0, ""), raiser=lambda p: None)
    check(TOOL_CALLS == [["restore", "9400", "--role", W.ROLE]] and msg == "WEB show M9400",
          "show: the browser tool restores M9400, then it is raised")
    msg = W.show(sdir, 9400, tool_runner=lambda a: (0, ""), raiser=lambda p: "not allowed")
    check(msg == "WEB show M9400 raise-failed: not allowed" and any(msg in l for l in log_lines(sdir)),
          "show: a refused raise is logged, not hidden")

    # the new-account question: another account has a reader, this one has none
    s3, c3, cj3 = fresh("py-newacct")
    W.save_state(s3, {"_key": kb, "port": 9401, "pending": False})
    open(os.path.join(s3, "fetch.failing"), "w").close()
    have_env = bool(W.node() and W.chrome())
    recent = int((now - 60) * 1000)
    check(W.should_ask(s3, recent, now) == "recent" and W.should_ask(s3, recent, now, record_other=True)
          == (None if have_env else "no-node"),
          "a fresh figure of ANOTHER account does not stop the question for this one")
    ctx, screen, _l = W.prompt_notice(s3, "sid-new-acct-1", os.path.join(s3, "n.seen"), recent, now, record_other=True)
    check((not have_env) or (W.NEW_ACCOUNT in ctx and W.QUESTION in ctx and "other users'" in ctx
                             and "還沒有讀用量的瀏覽器" in screen),
          "the new-account question carries the NEW_ACCOUNT text and the full exposure question")

    # setup: a never-used number skipping every mapped one; --port adopts, and refuses another account's
    lo, _hi = W.m_range()
    with open(W.registry_path(), "w", encoding="utf-8") as f:
        json.dump({"entries": {"9441": {"state": "open", "role": W.ROLE}, "9442": {"state": "open", "role": W.ROLE},
                               "9443": {"state": "open", "role": "someone"}}}, f)
    W.save_state(s3, {"_key": W._h("acc-third"), "port": lo + 5, "pending": False})
    p = W.pick_port(None, skip={lo + 5})
    check(p is not None and p != lo + 5, "pick_port skips a number another reader has (picked %s)" % p)
    W.save_state(s3, {"_key": kb, "port": 9441, "pending": False})
    rc, msg = W.setup(s3, runner=lambda md, i: {"kind": "ok"}, tool_runner=lambda a: (0, ""), cfg_json=cj3, port=9441)
    check(rc == 1 and "another account's reader" in msg and W.load_state(s3) is None,
          "--setup --port refuses a browser another account's reader has")
    rc, msg = W.setup(s3, runner=lambda md, i: {"kind": "ok"}, tool_runner=lambda a: (0, ""), cfg_json=cj3, port=9443)
    check(rc == 1 and "not an open browser held by" in msg, "--setup --port refuses a browser of another role")
    if have_env:
        rc, msg = W.setup(s3, runner=lambda md, i: {"kind": "ok"}, tool_runner=lambda a: (0, ""), cfg_json=cj3,
                          port=9442)
        st = W.load_state(s3)
        check(rc == 0 and "M9442" in msg and st["port"] == 9442 and st["pending"] is True,
              "--setup --port adopts an open usage-reader browser for the current account")
        calls = []
        W.save_state(s3, {"_key": W._h(ACCOUNT), "port": 9442, "pending": False})
        sign_in(cj3, "acc-fourth")
        rc, msg = W.setup(s3, runner=lambda md, i: {"kind": "ok", "target_id": "TN"},
                          tool_runner=lambda a: calls.append(a) or (0, ""), cfg_json=cj3)
        st = W.load_state(s3)
        check(rc == 0 and calls and calls[0][:2] == ["open", "--kind"] and "--second" in calls[0]
              and W.SECOND_WHY in calls[0] and st["port"] not in (9441, 9442, lo + 5),
              "a new account opens a never-used number as a declared second usage-reader browser (%s)" % calls[:1])

    # keep-alive: every reader, not only the current account's
    s4, c4, cj4 = fresh("py-reload-all")
    W.save_state(s4, {"_key": kb, "port": 9401, "pending": False, "next_reload": now - 5})
    W.save_state(s4, {"_key": ka, "port": 9400, "pending": False, "next_reload": now + 900})
    started = []
    real = W._start
    W._start = lambda s, u, flag: started.append(flag)
    try:
        r = W.tick(s4, c4, "usage.py", now=now)
    finally:
        W._start = real
    m4 = json.load(open(os.path.join(s4, W.READERS), encoding="utf-8"))
    check(r == "reload" and started == ["--web-reload"] and m4.get("reload_key") == kb,
          "keep-alive picks the reader that is due, another account's included")
    seen = []
    W.reload_run(s4, now=now, runner=lambda md, i: seen.append(i) or {"kind": "reloaded", "target_id": "TNEW",
                                                                        "opened": True}, cfg_json=cj4)
    check(seen and seen[0]["port"] == 9401 and W.load_state(s4, kb)["next_reload"] - now >= 25 * 60,
          "the reload child reloads THAT reader (M9401) and sets its next reload")
    check(W.load_state(s4, kb).get("target_id") == "TNEW" and any("its own tab was gone; opened one" in l
                                                               for l in log_lines(s4)),
          "a tab the keep-alive had to open becomes that reader's own tab, and the log says so")
    check(W.load_state(s4, kb).get("last_kind") == "reloaded", "after a good reload --status no longer shows an old failure")

    # verdict: the stored figure of another account is no figure
    s5, c5, cj5 = fresh("py-verdict")
    sign_in(cj5, OTHER, label=OTHER)
    rec = {"ts": int(now * 1000), "acct": ACCOUNT,
           "five_hour": {"used_percentage": 95, "resets_at": int(now + 3600)}}
    with open(c5["token_usage_file"], "w", encoding="utf-8") as f:
        json.dump(rec, f)
    v = U.verdict(s5, c5, now=now)
    check(v["verdict"] == "NO-DATA" and "another account" in v["text"] and W.other_account(rec),
          "verdict: another account's 95% is NO-DATA, not STOP")
    sign_in(cj5, ACCOUNT, label=ACCOUNT)
    check(U.verdict(s5, c5, now=now)["verdict"] == "STOP" and not W.other_account(rec),
          "verdict: the same record under its own account is STOP")


# --------------------------------------------------------------------------- part 2

class FakeClaude(http.server.BaseHTTPRequestHandler):
    state = {"account": ACCOUNT, "now": time.time(), "slow_page": 0.0}

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        raw = body.encode("utf-8") if isinstance(body, str) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/account":
            return self._send(200, {"uuid": self.state["account"], "email_address": "x@example.invalid",
                                    "memberships": [{"organization": {"uuid": ORG}}]})
        if p == "/api/organizations/%s/usage" % ORG:
            return self._send(200, usage_body(time.time()))
        if self.state["slow_page"]:         # claude.ai's page takes seconds to arrive; the API answers at once
            time.sleep(self.state["slow_page"])
        return self._send(200, "<html><head><title>Usage settings</title></head><body>usage</body></html>",
                          "text/html")


def get(port, path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def part2():
    node = shutil.which("node")
    chrome = next((c for c in CHROMES if c and os.path.exists(c)), None)
    check(bool(node), "node is installed (needed for part 2)")
    check(bool(chrome), "Chrome is installed (needed for part 2)")
    if not (node and chrome):
        return
    d = scratch_dir("cjs")
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeClaude)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    with socket.socket() as s:
        s.settimeout(0.5)
        check(s.connect_ex(("127.0.0.1", PORT)) != 0, "test port %d is free" % PORT)
    prof = os.path.join(d, "profile")
    proc = subprocess.Popen([chrome, "--headless=new", "--use-mock-keychain", "--no-first-run",
                             "--remote-debugging-port=%d" % PORT, "--user-data-dir=" + prof, base + "/start"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=REAL_ENV)
    try:
        live = None
        for _ in range(180):            # 45 s: a cold start took 11.5 s on the Windows machine
            try:
                live = get(PORT, "/json/version")["webSocketDebuggerUrl"]
                break
            except Exception:
                time.sleep(0.25)
        check(bool(live), "headless Chrome answers on the test port")
        reg = os.path.join(d, "registry.json")

        def registry(role="usage-reader", ws=None, state="open"):
            with open(reg, "w", encoding="utf-8") as f:
                json.dump({"entries": {str(PORT): {"port": PORT, "kind": "M", "state": state, "role": role,
                                                   "ws": ws or live}}}, f)

        def call(mode, **kw):
            inp = {"port": PORT, "browser_id": live, "target_id": None, "account": ACCOUNT, "org": ORG,
                   "base": base, "registry": reg, "role": "usage-reader", "setup": False}
            inp.update(kw)
            p = subprocess.run([node, W.SCRIPT, mode], input=json.dumps(inp).encode("utf-8"),
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=90)
            return json.loads(p.stdout.decode("utf-8").strip().splitlines()[-1])

        def title(tid):
            t = next((t for t in get(PORT, "/json/list") if t["id"] == tid), None)
            return t["title"] if t else None

        registry()
        r = call("signin")
        first = r.get("target_id")
        check(r.get("kind") == "ok" and bool(first), "signin: the first tab goes to the sign-in page and is named")
        r = call("read", target_id=first, setup=True)
        check(r.get("kind") == "ok" and r.get("target_id") == first and r["data"]["five_hour"]["utilization"] == 36.0
              and r.get("as_of") and "seven_day_breakdown" not in r["data"],
              "read: in the reader's own tab, account and org match, figures and as_of returned")
        out_text = json.dumps(r)
        check(ACCOUNT not in out_text and ORG not in out_text and "example.invalid" not in out_text,
              "the output carries no account id, org id or email")
        time.sleep(0.5)
        check((title(first) or "").startswith("dispatch-guard 用量 usage"),
              "the reader's tab is named (title: %r)" % title(first))
        # the browser tool's tag stays first, the name follows it, and nothing loops
        tid = first
        target = next(t for t in get(PORT, "/json/list") if t["id"] == tid)
        evalc = ("const [u, e] = process.argv.slice(2); (async () => { const ws = new WebSocket(u);"
                 " await new Promise((ok) => ws.onopen = ok); ws.onmessage = (m) => { console.log(JSON.parse(m.data)"
                 ".result.result.value); process.exit(0); }; ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate',"
                 " params: { expression: e, returnByValue: true } })); })();")
        ev = os.path.join(d, "ev.cjs")
        with open(ev, "w", encoding="utf-8") as f:
            f.write(evalc)
        subprocess.run([node, ev, target["webSocketDebuggerUrl"], "document.title = '[M%d-1 DG7] Settings'" % PORT],
                       capture_output=True, timeout=15)
        time.sleep(0.5)
        check(title(first) == "[M%d-1 DG7] dispatch-guard 用量 usage · Settings" % PORT,
              "after the browser tool's tag: %r" % title(first))

        r = call("read", target_id=first, account=OTHER)
        check(r.get("kind") == "account", "another signed-in account -> kind account, no figures")
        r = call("read", target_id=first, org="org-not-a-member")
        check(r.get("kind") == "org", "Claude Code's org not among the memberships -> kind org")
        registry(role="someone-else")
        check(call("read", target_id=first).get("kind") == "taken", "held by another role -> taken")
        registry(state="closed")
        check(call("read", target_id=first).get("kind") == "closed", "registry says closed -> closed")
        registry(ws="ws://127.0.0.1:1/devtools/browser/other")
        check(call("read", target_id=first).get("kind") == "replaced", "a different browser on the port -> replaced")
        registry()
        r = call("read", target_id="no-such-target")
        check(r.get("kind") == "ok" and r.get("target_id") not in (None, "no-such-target", first),
              "own tab gone -> a new background tab, never another tab of the browser")
        # 0.95.1: a NEW tab is about:blank first, and about:blank is already "complete" - measured on M9400
        # 2026-12-19 10:13 after the owner closed the reader's tab: every read failed with "page exception" and opened
        # another tab, because the failure did not carry the new tab's id back.
        FakeClaude.state["slow_page"] = 3.0
        try:
            n0 = len([x for x in get(PORT, "/json/list") if x["type"] == "page"])
            r = call("read", target_id="gone-again")
            n1 = len([x for x in get(PORT, "/json/list") if x["type"] == "page"])
            check(r.get("kind") == "ok", "own tab gone, slow page -> waits for the page itself, then reads (%r)" % r)
            check(n1 == n0 + 1 and r.get("target_id") not in (None, "gone-again"),
                  "exactly one new tab, and its id comes back")
            again = call("read", target_id=r.get("target_id"))
            n2 = len([x for x in get(PORT, "/json/list") if x["type"] == "page"])
            check(again.get("kind") == "ok" and again.get("target_id") == r.get("target_id") and n2 == n1,
                  "the next read uses that tab - no further tab")
            FakeClaude.state["slow_page"] = 30.0        # longer than the load wait: a failure, still with the id
            r = call("read", target_id="gone-a-third-time")
            check(r.get("kind") != "ok" and r.get("target_id") not in (None, "gone-a-third-time"),
                  "a read that fails after opening a tab still returns that tab's id (%r)" % r.get("kind"))
        finally:
            FakeClaude.state["slow_page"] = 0.0

        # 0.95.1 (ADR B4): while the owner may be signing in, NOTHING is navigated. "localhost" is another origin than
        # the base's 127.0.0.1, so it plays an identity provider's page.
        def new_tab(url):
            req = urllib.request.Request("http://127.0.0.1:%d/json/new?%s" % (PORT, url), method="PUT")
            with urllib.request.urlopen(req, timeout=10) as rr:
                return json.loads(rr.read().decode("utf-8"))["id"]

        def url_of(tid):
            t = next((t for t in get(PORT, "/json/list") if t["id"] == tid), None)
            return t["url"] if t else None
        idp = "http://localhost:%d/idp-sign-in" % srv.server_address[1]
        off = new_tab(idp)
        time.sleep(1.0)
        r = call("read", target_id=off, signin=True)
        time.sleep(1.0)
        check(r.get("kind") == "signing-in" and url_of(off) == idp and r.get("target_id") == off,
              "signing in: a tab on another site is left where it is (%r, %r)" % (r.get("kind"), url_of(off)))
        r = call("read", target_id=off)
        check(r.get("kind") == "ok" and (url_of(off) or "").startswith(base + "/settings/usage"),
              "control: the same tab with no sign-in under way is taken to claude.ai and read (%r)" % url_of(off))
        login = new_tab(base + "/login")
        time.sleep(1.0)
        r = call("read", target_id=login, signin=True)
        time.sleep(0.5)
        check(r.get("kind") == "ok" and url_of(login) == base + "/login",
              "R2-N10: a claude.ai /login page is read where it is - not navigated away (%r)" % url_of(login))
        r = call("reload", target_id=first)
        time.sleep(0.5)
        check(r.get("kind") == "reloaded" and (title(first) or "").startswith("dispatch-guard 用量 usage"),
              "reload: the tab reloads and keeps its name (%r)" % title(first))
        # 0.95.2: the keep-alive of a reader whose tab is gone opens ONE own tab (a non-current account's reader never
        # reads, so nothing else would) - and still never touches another tab.
        pages0 = {x["id"]: x["url"] for x in get(PORT, "/json/list") if x["type"] == "page"}
        r = call("reload", target_id="no-such-target")
        pages1 = {x["id"]: x["url"] for x in get(PORT, "/json/list") if x["type"] == "page"}
        new_ids = set(pages1) - set(pages0)
        check(r.get("kind") == "reloaded" and r.get("opened") is True and new_ids == {r.get("target_id")}
              and all(pages1.get(k) == v for k, v in pages0.items()),
              "reload with its own tab gone: exactly one new tab, its id returned, every other tab untouched (%r)"
              % r.get("kind"))
        r2 = call("reload", target_id=r.get("target_id"))
        n3 = len([x for x in get(PORT, "/json/list") if x["type"] == "page"])
        check(r2.get("kind") == "reloaded" and not r2.get("opened") and r2.get("target_id") == r.get("target_id")
              and n3 == len(pages1), "the next keep-alive reloads that tab - no further tab")
    finally:
        if os.name == "nt":             # kill() ends chrome.exe alone; its children must go too
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.kill()
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
        srv.shutdown()


def main():
    fresh_scratch()
    saved = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE", "CLAUDE_CONFIG_DIR", U.CLAUDE_JSON_ENV)}
    try:
        real_tool, real_spawn = W._browser_tool, W._spawn_show
        W._browser_tool = lambda args, runner=None, timeout=120: (runner or (lambda a: TOOL_CALLS.append(a) or (
            0, "")))(args)                                  # part 1 never drives a real browser
        W._spawn_show = lambda s, p: SPAWNS.append(p)
        try:
            part1()
            part1_spacing()
            part1_ask_and_port()
            part1_forced_first()
            part1_readers()
        finally:
            W._browser_tool, W._spawn_show = real_tool, real_spawn
        part2()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("web usage %s (%d failed)" % ("OK" if not FAILS else "FAILED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
