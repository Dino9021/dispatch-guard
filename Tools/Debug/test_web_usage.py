#!/usr/bin/env python3
"""0.94.0: the claude.ai web usage reader (hooks/web_usage.py + hooks/web_usage.cjs).

ADR Memory/tasks/20261219-032624-usage-web-cookie/ADR.md (accepted 2026-12-19).

Part 1 - the Python half with the browser half stubbed: every guard of "How it reads", the spacing, the keep-alive,
the setup question's conditions, the never-used number rule.
Part 2 - web_usage.cjs end to end against a throwaway HEADLESS Chrome on test port 9376 and a local HTTP server that
plays claude.ai (fake /api/account and /api/organizations/<org>/usage). ⛔ No request ever goes to claude.ai, and no
window appears. A missing Node or Chrome is a FAILURE, never a quiet skip. The test kills the Chrome it started.
"""

import functools
import http.server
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
    cj = os.path.join(d, "claude.json")
    with open(cj, "w", encoding="utf-8") as f:
        json.dump({"oauthAccount": {"accountUuid": ACCOUNT, "organizationUuid": ORG}}, f)
    return sdir, U.config(sdir), cj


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

    # account mismatch: no write, bad_since set, logged once
    before = open(cfg["token_usage_file"], encoding="utf-8").read()
    n0 = len(log_lines(sdir))
    for k in range(2):
        r = W.run(sdir, cfg, U, now=now + 200 + k, runner=lambda m, i: {"kind": "account"}, cfg_json=cj)
    st = W.load_state(sdir)
    check(r == "account" and open(cfg["token_usage_file"], encoding="utf-8").read() == before
          and st.get("bad_since") == now + 200 and len(log_lines(sdir)) == n0 + 1,
          "account mismatch: nothing written, bad_since set, one log line for two failures")
    check(W.working(st, now + 200 + 29 * 60) and not W.working(st, now + 200 + 31 * 60),
          "a reader silent on account for 30 minutes no longer counts as working")
    W.run(sdir, cfg, U, now=now + 400, runner=lambda m, i: ok_result(now + 400), cfg_json=cj)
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


# --------------------------------------------------------------------------- part 2

class FakeClaude(http.server.BaseHTTPRequestHandler):
    state = {"account": ACCOUNT, "now": time.time()}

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
        r = call("reload", target_id=first)
        time.sleep(0.5)
        check(r.get("kind") == "reloaded" and (title(first) or "").startswith("dispatch-guard 用量 usage"),
              "reload: the tab reloads and keeps its name (%r)" % title(first))
        check(call("reload", target_id="no-such-target").get("kind") == "no-tab",
              "reload never touches another tab")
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
    saved = {k: os.environ.get(k) for k in ("HOME", "USERPROFILE")}
    try:
        part1()
        part1_spacing()
        part1_ask_and_port()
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
