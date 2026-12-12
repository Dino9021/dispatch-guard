"""0.89.0: the CLI /usage fallback (hooks/cli_usage.py) - every guard, the spacing, a fake program end to end,
the install prompt. ADR Memory/tasks/20261212-103811-usage-cli-fallback/ADR.md.

Runs no real `claude` and makes no HTTP request: the program is a fake script printing a captured shape, the
API fetch is monkeypatched, and cli_usage.start is replaced wherever a child would be started.
"""

import json
import os
import shutil
import stat
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOOKS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "hooks")
sys.path.insert(0, HOOKS)
import usage as U          # noqa: E402
import cli_usage as C      # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def iso(epoch, micro):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch)) + ".%06d+00:00" % micro


def rows_for(now, s=28, w=46, f=4, micro=936173, s_reset=None):
    s_reset = now + 3 * 3600 if s_reset is None else s_reset
    return [
        {"kind": "session", "group": "session", "percent": s,
         "resets_at": iso(s_reset, micro) if s_reset else None, "scope": None},
        {"kind": "weekly_all", "group": "weekly", "percent": w,
         "resets_at": iso(now + 4 * 86400, micro + 19), "scope": None},
        {"kind": "weekly_scoped", "group": "weekly", "percent": f,
         "resets_at": iso(now + 4 * 86400, micro + 175),
         "scope": {"model": {"display_name": "Fable"}, "surface": None}},
    ]


def stream(rows, ok=True):
    lines = [{"type": "system", "subtype": "init"},
             {"type": "assistant", "usage_report": {"rate_limits": {"limits": rows}}},
             {"type": "result", "subtype": "success" if ok else "error_during_execution",
              "is_error": not ok, "result": "org-name-must-not-be-logged"}]
    return "\n".join(json.dumps(x) for x in lines) + "\n"


def write_cache(path, rows, fetched):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"cachedUsageUtilization": {"fetchedAtMs": int(fetched * 1000),
                                              "accountUuid": "not-read",
                                              "utilization": {"limits": rows}},
                   "oauthAccount": {"must": "not be read"}}, f)


def fresh_dir():
    d = tempfile.mkdtemp(prefix="dg-cli-")
    return d, U.config(d)


# --------------------------------------------------------------------------- parsing

def t_parse():
    now = time.time()
    rows, why = C.parse_stream(stream(rows_for(now)))
    check(why is None and len(rows) == 3, "parse: usage_report rows read from stream-json")
    _, why = C.parse_stream(stream(rows_for(now), ok=False))
    check(why == "result-error_during_execution", "parse: is_error true -> nothing (%s)" % why)
    check("org-name" not in (why or ""), "parse: the program's own text is never the reason")
    _, why = C.parse_stream(json.dumps({"type": "result", "subtype": "success", "is_error": False}))
    check(why == "unparsed", "parse: no usage_report -> unparsed")
    _, why = C.parse_stream("garbage\n")
    check(why == "no-result", "parse: no result message -> no-result")
    rec, why = C.build_record(rows, U)
    check(why is None and rec["five_hour"]["used_percentage"] == 28
          and rec["seven_day"]["used_percentage"] == 46
          and rec["scoped"]["label"] == "Fable", "build: session/weekly_all/scoped -> five_hour/seven_day/scoped")
    rec, why = C.build_record([r for r in rows if r["kind"] != "session"], U)
    check(rec is None and why == "unparsed", "build: no session row -> unparsed")


# --------------------------------------------------------------------------- guards (D5, M1)

def t_guards():
    d, cfg = fresh_dir()
    cache = os.path.join(d, "claude.json")
    now = time.time()
    rows = rows_for(now)
    try:
        got, why = C.evaluate(rows, d, cfg, U, now, cache)
        check(got is None and why == "unverified", "M1: no cache file -> unverified, nothing written")
        write_cache(cache, rows_for(now, micro=111111), now - 30)
        got, why = C.evaluate(rows, d, cfg, U, now, cache)
        check(got is None and why == "cache-mismatch", "M1: cache holds another answer -> cache-mismatch")
        write_cache(cache, rows, now - 20 * 60)
        got, why = C.evaluate(rows, d, cfg, U, now, cache)
        check(got is None and why == "old-answer", "M1: answer older than stale_min -> old-answer")
        write_cache(cache, rows, now - 30)
        got, why = C.evaluate(rows, d, cfg, U, now, cache)
        check(why is None and got[0]["ts"] == int((now - 30) * 1000) and got[0]["source"] == "cli",
              "M1: ts is the answer's own fetch time, source cli")
        U._write_record(d, cfg, got[0], got[1])
        got2, why2 = C.evaluate(rows, d, cfg, U, now + 300, cache)
        check(got2 is None and why2 == "not-newer", "M1/(d): the same answer again -> not-newer")
        # (c): the API answered meanwhile with a newer ts
        rec = U.read_json(cfg["token_usage_file"])
        rec["ts"] = int((now + 10) * 1000)
        U._write_record(d, cfg, rec, rec)
        write_cache(cache, rows_for(now, micro=222222), now)
        got, why = C.evaluate(rows_for(now, micro=222222), d, cfg, U, now + 5, cache)
        check(got is None and why == "not-newer", "(c): a newer API figure is never overwritten")
        # (b): lower in the same window
        low = rows_for(now, s=10, micro=333333)
        write_cache(cache, low, now + 60)
        got, why = C.evaluate(low, d, cfg, U, now + 60, cache)
        check(got is None and why == "lower-in-window", "(b): a lower figure in the same window is refused")
        # (a): reset in the past / too far ahead; a row with no resets_at is accepted
        past = rows_for(now, s_reset=now - 60, micro=444444)
        write_cache(cache, past, now + 60)
        got, why = C.evaluate(past, d, cfg, U, now + 60, cache)
        check(why == "bad-reset", "(a): a reset in the past -> bad-reset")
        far = rows_for(now, s_reset=now + 6 * 3600, micro=555555)
        write_cache(cache, far, now + 60)
        got, why = C.evaluate(far, d, cfg, U, now + 60, cache)
        check(why == "bad-reset", "(a): a reset further ahead than 5 h -> bad-reset")
        d2, cfg2 = fresh_dir()
        try:
            nul = rows_for(now, s=0, s_reset=0, micro=666666)
            write_cache(cache, nul, now)
            got, why = C.evaluate(nul, d2, cfg2, U, now, cache)
            check(why is None, "(a): a session row with no resets_at is accepted (%s)" % why)
        finally:
            shutil.rmtree(d2, ignore_errors=True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------------------------------- trigger (D1)

def t_due():
    d, cfg = fresh_dir()
    saved = os.environ.pop("ANTHROPIC_TOKEN", None)
    try:
        now = time.time()
        check(C.due(d, cfg, None, now) is False, "D1: no fetch.failing -> not due")
        C.note_api(d, False)
        check(C.due(d, cfg, None, now) is True, "D1: API failing, no record -> due")
        check(C.due(d, cfg, None, now) is False, "D1: a second ask within 300 s -> not due")
        claim = os.path.join(d, C.CLAIM)
        os.utime(claim, (now - 301, now - 301))
        check(C.due(d, cfg, None, now) is True, "D1: 301 s later -> due again")
        os.utime(claim, (now - 301, now - 301))
        fresh = {"ts": int(now * 1000)}
        check(C.due(d, cfg, fresh, now) is False, "D1: a fresh stored figure -> not due")
        with open(os.path.join(d, C.STATUS), "w") as f:
            json.dump({"outcome": "no-program", "repeat": 3}, f)
        check(C.due(d, cfg, None, now) is False, "R3: three identical failures -> 300 s is not enough")
        os.utime(claim, (now - 3601, now - 3601))
        check(C.due(d, cfg, None, now) is True, "R3: ... but 3600 s is")
        os.utime(claim, (now - 301, now - 301))
        os.remove(os.path.join(d, C.STATUS))
        open(os.path.join(d, C.RUN_LOCK), "w").close()
        check(C.due(d, cfg, None, time.time()) is False, "M4: a running child (fresh cli-run.lock) -> not due")
        os.remove(os.path.join(d, C.RUN_LOCK))
        os.environ["ANTHROPIC_TOKEN"] = "dummy-not-a-token"
        check(C.due(d, cfg, None, now) is False, "M2: $ANTHROPIC_TOKEN set -> never")
        os.environ.pop("ANTHROPIC_TOKEN")
        C.note_api(d, True)
        check(not os.path.exists(os.path.join(d, C.FAILING)), "D1: an API success removes fetch.failing")
    finally:
        if saved is not None:
            os.environ["ANTHROPIC_TOKEN"] = saved
        shutil.rmtree(d, ignore_errors=True)


def t_ensure_fresh():
    """The real ensure_fresh(): a failed fetch starts a child; a claim-REFUSED stale call starts one
    after 300 s (the B1 path); an API success starts none."""
    d, cfg = fresh_dir()
    started = []
    real_fetch, real_start = U.fetch, C.start
    saved = os.environ.get("DISPATCH_GUARD_CLI_FALLBACK")
    saved_tok = os.environ.pop("ANTHROPIC_TOKEN", None)
    os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = "1"
    try:
        U.fetch = lambda cfg=None, sdir=None: "HTTP 429 rate limited (Retry-After 3600 s) - backing off"
        C.start = lambda sdir, usage_py: started.append(usage_py)
        U.ensure_fresh(d, cfg)
        check(len(started) == 1 and started[0].endswith("usage.py"), "D1: a failed fetch starts one child")
        U.ensure_fresh(d, cfg)
        check(len(started) == 1, "D1: claim refused, within 300 s -> no second child")
        now = time.time()
        os.utime(os.path.join(d, C.CLAIM), (now - 301, now - 301))
        U.ensure_fresh(d, cfg)
        check(len(started) == 2, "B1: claim refused, 301 s later -> a child (every 5 min, not every 30)")
        os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = "0"
        os.utime(os.path.join(d, C.CLAIM), (now - 301, now - 301))
        U.ensure_fresh(d, cfg)
        check(len(started) == 2, "switch: DISPATCH_GUARD_CLI_FALLBACK=0 starts nothing")
        os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = "1"
        U.fetch = lambda cfg=None, sdir=None: {"ts": int(time.time() * 1000),
                                               "five_hour": {"used_percentage": 5.0}}
        os.utime(os.path.join(d, "fetch.claim"), (now - 7200, now - 7200))
        os.remove(os.path.join(d, "fetch.429"))
        U.ensure_fresh(d, cfg)
        check(len(started) == 2 and not os.path.exists(os.path.join(d, C.FAILING)),
              "D1: an API success starts nothing and clears fetch.failing")
    finally:
        U.fetch, C.start = real_fetch, real_start
        if saved is None:
            os.environ.pop("DISPATCH_GUARD_CLI_FALLBACK", None)
        else:
            os.environ["DISPATCH_GUARD_CLI_FALLBACK"] = saved
        if saved_tok is not None:
            os.environ["ANTHROPIC_TOKEN"] = saved_tok
        shutil.rmtree(d, ignore_errors=True)


# --------------------------------------------------------------------------- the child, end to end

FAKE = r'''
import json, os, sys, time
mode = os.environ.get("FAKE_MODE", "ok")
seen = sorted(k for k in os.environ if k.startswith("CLAUDE"))
with open(os.environ["FAKE_SEEN"], "w") as f:
    json.dump({"env": seen, "argv": sys.argv[1:], "cwd": os.getcwd()}, f)
if mode == "sleep":
    time.sleep(30)
with open(os.environ["FAKE_OUT"]) as f:
    out = f.read()
if os.environ.get("FAKE_CACHE_SRC"):
    with open(os.environ["FAKE_CACHE_SRC"]) as f:
        data = f.read()
    with open(os.environ["FAKE_CACHE"], "w") as f:
        f.write(data)
sys.stdout.write(out)
'''


def make_fake(d):
    py = os.path.join(d, "fake_claude.py")
    with open(py, "w") as f:
        f.write(FAKE)
    if os.name == "nt":
        prog = os.path.join(d, "claude.cmd")
        with open(prog, "w") as f:
            f.write('@"%s" "%s" %%*\r\n' % (sys.executable, py))
    else:
        prog = os.path.join(d, "claude")
        with open(prog, "w") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, py))
        os.chmod(prog, os.stat(prog).st_mode | stat.S_IXUSR)
    return prog


def t_run():
    d, cfg = fresh_dir()
    work = tempfile.mkdtemp(prefix="dg-cli-fake-")
    env_keep = {k: os.environ.get(k) for k in ("FAKE_MODE", "FAKE_SEEN", "FAKE_OUT", "FAKE_CACHE",
                                               "FAKE_CACHE_SRC", "CLAUDECODE",
                                               "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_OAUTH_TOKEN")}
    try:
        prog = make_fake(work)
        now = time.time()
        rows = rows_for(now)
        out = os.path.join(work, "out.jsonl")
        with open(out, "w") as f:
            f.write(stream(rows))
        cache_src = os.path.join(work, "cache-src.json")
        write_cache(cache_src, rows, now - 5)
        cache = os.path.join(work, "claude.json")
        seen = os.path.join(work, "seen.json")
        os.environ.update(FAKE_MODE="ok", FAKE_SEEN=seen, FAKE_OUT=out, FAKE_CACHE=cache,
                          FAKE_CACHE_SRC=cache_src, CLAUDECODE="1", CLAUDE_CODE_SESSION_ID="parent",
                          CLAUDE_CODE_OAUTH_TOKEN="dummy-not-a-token")
        res = C.run(d, cfg, U, cfg_json=cache, programs=[(prog, "bundled")])
        rec = U.read_json(cfg["token_usage_file"]) or {}
        check(res == "ok" and rec.get("source") == "cli" and rec.get("ts") == int((now - 5) * 1000),
              "run: a fake program's reading is stored with source cli and the cache's time (%s)" % res)
        s = json.load(open(seen))
        check("CLAUDECODE" not in s["env"] and "CLAUDE_CODE_SESSION_ID" not in s["env"]
              and "CLAUDE_CODE_OAUTH_TOKEN" in s["env"], "M3: session identity stripped, login kept")
        check(s["argv"][:2] == ["-p", "/usage"] and "--no-session-persistence" in s["argv"]
              and "--settings" in s["argv"], "D3: the command line")
        sfile = s["argv"][s["argv"].index("--settings") + 1]
        check(json.load(open(sfile)) == {"disableAllHooks": True}, "D3: hooks disabled through a settings FILE")
        log = open(os.path.join(d, "fetch.log")).read()
        check("CLI /usage via bundled ok 5h 28% 7d 46%" in log, "D5: fetch.log names the run")
        before = open(cfg["token_usage_file"]).read()
        res = C.run(d, cfg, U, cfg_json=cache, programs=[(prog, "bundled")])
        check(res == "not-newer" and open(cfg["token_usage_file"]).read() == before,
              "run: the same answer twice -> the second writes nothing")
        st = json.load(open(os.path.join(d, C.STATUS)))
        check(st.get("skip") is None and "refused: not-newer" in open(os.path.join(d, "fetch.log")).read(),
              "D2: a guard refusal is 'refused' and never makes the next run skip this program")
        with open(out, "w") as f:
            f.write(stream(rows, ok=False))
        res = C.run(d, cfg, U, cfg_json=cache, programs=[(prog, "bundled")])
        res2 = C.run(d, cfg, U, cfg_json=cache, programs=[(prog, "bundled")])
        log = open(os.path.join(d, "fetch.log")).read()
        st = json.load(open(os.path.join(d, C.STATUS)))
        check(st.get("skip") == prog, "D2: a program that FAILED is skipped next time")
        check(res == "result-error_during_execution" and st["repeat"] == 2
              and log.count("failed: result-error_during_execution") == 1
              and "org-name" not in log, "M5: failure classified, logged once, no program text")
        res = C.run(d, cfg, U, cfg_json=cache, programs=[])
        check(res == "no-program", "run: no program -> no-program")
        os.environ["FAKE_MODE"] = "sleep"
        real = C.RUN_TIMEOUT
        C.RUN_TIMEOUT = 2
        t0 = time.time()
        try:
            res = C.run(d, cfg, U, cfg_json=cache, programs=[(prog, "bundled")])
        finally:
            C.RUN_TIMEOUT = real
        check(res == "timeout" and time.time() - t0 < 20, "M4: timeout kills the program group (%s)" % res)
        check(not os.path.exists(os.path.join(d, C.RUN_LOCK)), "M4: cli-run.lock released")
    finally:
        for k, v in env_keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)


# --------------------------------------------------------------------------- which program (D2)

def t_find():
    home = tempfile.mkdtemp(prefix="dg-cli-home-")
    exe = "claude.exe" if os.name == "nt" else "claude"
    try:
        def mk(*parts):
            p = os.path.join(home, *parts)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").close()
            return p
        old = mk(".vscode", "extensions", "anthropic.claude-code-2.1.9-darwin-arm64",
                 "resources", "native-binary", exe)
        new = mk(".vscode-insiders", "extensions", "anthropic.claude-code-2.1.10-darwin-arm64",
                 "resources", "native-binary", exe)
        local = mk(".local", "bin", exe)
        other = mk("elsewhere", exe)
        got = C.find_programs(home=home, which=lambda n: other)
        check([p for p, _ in got] == [new, other, local] and got[0][1] == "bundled",
              "D2: newest bundled (numeric 2.1.10 > 2.1.9), then PATH, then ~/.local/bin")
        check(old not in [p for p, _ in got], "D2: only the newest bundled copy")
        got = C.find_programs(home=home, which=lambda n: local)
        check([p for p, _ in got] == [new, local], "D2: the same file found twice is listed once")
        check(C.find_programs(home=tempfile.gettempdir() + "/dg-no-such-home",
                              which=lambda n: None) == [], "D2: nothing -> empty")
    finally:
        shutil.rmtree(home, ignore_errors=True)


# --------------------------------------------------------------------------- install prompt (D6, M6)

def t_install():
    d = tempfile.mkdtemp(prefix="dg-cli-ask-")
    try:
        declined = os.path.join(d, C.DECLINED)
        check(C.install_prompt(d, programs=[("x", "path")]) is None, "D6: a program exists -> nothing")
        line = C.install_prompt(d, programs=[], isatty=False)
        check(line and "Install the CLI" in line and not os.path.exists(declined),
              "D6: no terminal -> one line, nothing recorded")
        line = C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: None)
        check(line and "ask again" in line and not os.path.exists(declined), "D6: no answer -> asked again later")
        ran = []
        line = C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: "y\n",
                                runner=lambda cmd: ran.append(cmd) or 0)
        want = "irm https://claude.ai/install.ps1 | iex" if os.name == "nt" else \
            "curl -fsSL https://claude.ai/install.sh | bash"
        check(ran and ran[0][-1] == want and "finished" in line, "D6: y -> the official installer")
        line = C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: "n\n")
        check(os.path.exists(declined), "D6: n -> cli-install.declined")
        check(C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: "y\n") is None,
              "D6: declined -> never asked again")
        os.remove(declined)
        open(os.path.join(d, C.ASKING), "w").close()
        check(C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: "y\n",
                               runner=lambda c: 0) is None, "D6: another watcher is asking -> nothing")
        old = time.time() - C.ASK_LOCK_STALE - 5
        os.utime(os.path.join(d, C.ASKING), (old, old))
        line = C.install_prompt(d, programs=[], isatty=True, ask=lambda p, t: None)
        check(line is not None, "M6: a stale cli-install.asking (watcher killed while asking) is taken over")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    for t in (t_parse, t_guards, t_due, t_ensure_fresh, t_run, t_find, t_install):
        t()
    print("")
    if FAILS:
        print("test_cli_usage: %d FAILED" % len(FAILS))
        return 1
    print("test_cli_usage: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
