#!/usr/bin/env python3
"""The `browser` skill tool (skills/browser/tools/browser.cjs), against real throwaway Chrome instances.

    python Tools/Debug/test_browser.py

ADR Memory/tasks/20261204-083500-browser-standard (accepted by owner ruling). Every test name in the ADR's
"Final ruling" table is a case here, printed as it passes.

Isolation: a temporary home folder (USERPROFILE/HOME) under Tools/Debug/scratch, holding a config whose ranges
are the TEST ports M 9380-9384 and A 9385-9389, plus 9379 for a browser outside the ranges. ⛔ Never 9333-9341
(other sessions), 9350-9359 (test_browser_tabs.py) or 9400-9499 (the real ranges). M browsers run headless here
through DG_BROWSER_TEST_HEADLESS_M=1, so no window appears on the owner's screen. A missing Node or Chrome is a
FAILURE, never a quiet skip. The TEST itself kills the Chrome processes it caused at the end; the tool never kills.
"""

import functools
import glob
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
from _debugpaths import fresh_scratch, repo_path, scratch_dir  # noqa: E402

TOOL = repo_path("skills", "browser", "tools", "browser.cjs")
TABS = repo_path("skills", "cowork", "tools", "browser_tabs.cjs")
CHROMES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
           r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
           os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
           "/usr/bin/google-chrome", "/usr/bin/chromium"]
TEST_PORTS = list(range(9379, 9390))
WIN = os.name == "nt"
EVAL = r"""
const [port, id, expr] = process.argv.slice(2);
(async () => {
  const t = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((x) => x.id === id);
  const ws = new WebSocket(t.webSocketDebuggerUrl);
  await new Promise((ok) => ws.onopen = ok);
  ws.send(JSON.stringify({ id: 1, method: 'Runtime.evaluate', params: { expression: expr, returnByValue: true } }));
  const m = await Promise.race([new Promise((ok) => ws.onmessage = (e) => ok(JSON.parse(e.data))),
                                new Promise((ok) => setTimeout(() => ok(null), 3000))]);
  console.log(m ? JSON.stringify(m.result.result.value) : 'TIMEOUT');
  process.exit(0);
})();
"""
DRIVE = r"""
const { chromium } = require('playwright-core');
(async () => {
  const b = await chromium.connectOverCDP(process.env.BROWSER_ENDPOINT);
  const ctx = b.contexts()[0];
  const p = await ctx.newPage();
  await p.goto(process.argv[2]);
  await p.waitForFunction(() => document.title.startsWith('['), null, { timeout: 8000 }); // the keeper labels it
  console.log('DROVE ' + process.env.BROWSER_ROLE + ' ' + (await p.title()));
  await p.close();
  await b.close(); // over CDP this disconnects; it does not close the browser
})().catch((e) => { console.error(e); process.exit(1); });
"""


def get(port, path, method="GET"):
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), method=method)
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def listening(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait(pred, secs, what):
    end = time.time() + secs
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(0.25)
    raise AssertionError("timed out waiting for " + what)


def kill_test_processes(marker):
    """Test-only cleanup: kill the Chrome and keeper processes this run caused (marked by a path or port)."""
    if WIN:
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and ($_.CommandLine.Contains('%s') "
              "-or $_.CommandLine -match 'browser.cjs.? _keep 93[78][0-9]') } | ForEach-Object { $_.ProcessId }"
              % marker.replace("'", "''"))
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True,
                             text=True, timeout=60).stdout.split()
        for pid in out:
            subprocess.run(["taskkill", "/T", "/F", "/PID", pid], capture_output=True)
    else:
        subprocess.run(["pkill", "-f", marker], capture_output=True)
        subprocess.run(["pkill", "-f", "browser.cjs _keep 93[78]"], capture_output=True)


def npx_playwright_root():
    """A node_modules folder holding playwright-core, for A1: the global install (`npm root -g`, what the tool itself
    uses), else the npx cache. The global one was never looked at before 0.84.2, so a Mac with only a global install
    reported A1 as not measured."""
    r = subprocess.run("npm root -g", shell=True, capture_output=True, text=True)
    root = r.stdout.strip()
    if root and os.path.isfile(os.path.join(root, "playwright-core", "package.json")):
        return root
    base =os.path.join(os.environ.get("LOCALAPPDATA", ""), "npm-cache", "_npx") if WIN else \
        os.path.expanduser("~/.npm/_npx")
    hits = sorted(glob.glob(os.path.join(base, "*", "node_modules", "playwright-core", "package.json")))
    stable = [h for h in hits if "alpha" not in open(h, encoding="utf-8").read()[:400]]
    pick = (stable or hits or [None])[-1]
    return os.path.dirname(os.path.dirname(pick)) if pick else None


def main():
    fresh_scratch()
    node = shutil.which("node")
    assert node, "node is not installed - browser.cjs needs Node 22+"
    chrome = next((c for c in CHROMES if os.path.exists(c)), None)
    assert chrome, "Google Chrome not found in %s" % CHROMES
    busy = [p for p in TEST_PORTS if listening(p)]
    assert not busy, "test ports already in use: %s" % busy
    with scratch_dir("browser-std") as d:
        d = os.path.abspath(d)
        home = os.path.join(d, "home")
        sdir = os.path.join(home, ".claude", "dispatch-guard")
        os.makedirs(sdir)
        cfg_path = os.path.join(sdir, "config.json")
        reg_path = os.path.join(sdir, "browsers", "registry.json")

        def set_ranges(m, a):
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"browser_ports": {"M": m, "A": a}}, f)
        set_ranges("9380-9384", "9385-9389")
        repo = os.path.join(d, "repo")
        scratch = os.path.join(repo, "Memory", "tasks", "T", "scratch", "01")
        os.makedirs(scratch)
        os.makedirs(os.path.join(d, "elsewhere"))
        subprocess.run(["git", "init", "-q", repo], check=True)
        for name, title in (("one", "One"), ("two", "Two")):
            with open(os.path.join(d, name + ".html"), "w", encoding="utf-8") as f:
                f.write("<title>%s</title>%s" % (title, name))
        for fname, body in (("eval.cjs", EVAL), ("drive.cjs", DRIVE)):
            with open(os.path.join(d, fname), "w", encoding="utf-8") as f:
                f.write(body)

        class Quiet(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *a):
                pass
        class QuietServer(http.server.ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                pass  # Chrome drops keep-alive sockets on close; that is not a failure
        httpd = QuietServer(("127.0.0.1", 0), functools.partial(Quiet, directory=d))
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        web = "http://127.0.0.1:%d/" % httpd.server_address[1]
        env = dict(os.environ, USERPROFILE=home, HOME=home, DG_BROWSER_TEST_HEADLESS_M="1")
        env.pop("CLAUDE_DISPATCH_DIR", None)

        def tool(*args, timeout=90, extra=None):
            e = dict(env, **(extra or {}))
            return subprocess.run([node, TOOL] + [str(a) for a in args], capture_output=True, text=True,
                                  encoding="utf-8", timeout=timeout, cwd=repo, env=e)

        def tabs(*args, timeout=30):
            return subprocess.run([node, TABS] + [str(a) for a in args], capture_output=True, text=True,
                                  encoding="utf-8", timeout=timeout, env=env)

        def registry():
            with open(reg_path, encoding="utf-8") as f:
                return json.load(f)["entries"]

        def titles(port):
            return [t["title"] for t in get(port, "/json/list") if t["type"] == "page"]

        def page_alive(port):
            t = next(t for t in get(port, "/json/list") if t["type"] == "page")
            out = subprocess.run([node, os.path.join(d, "eval.cjs"), str(port), t["id"], "document.title"],
                                 capture_output=True, text=True, encoding="utf-8", timeout=15).stdout.strip()
            return out != "TIMEOUT" and out != ""

        def refused(r, words):
            assert r.returncode == 2 and "REFUSED" in r.stderr and words in r.stderr, \
                "expected a refusal naming %r, got rc=%s out=%r err=%r" % (words, r.returncode, r.stdout, r.stderr)

        def ok(name):
            print("  ok", name)

        outside = None
        try:
            # --- refusals that need no browser
            refused(tool("open", "--kind", "A", "--role", "T1", "--scratch", scratch, "--port", 9359), "not in the A range")
            refused(tool("claim", 9359, "--role", "T1"), "outside the ranges")
            ok("test_browser_tool_refuses_outside_range")
            refused(tabs("label", 9385, "X"), "belongs to the browser skill")
            ok("test_tabs_tool_refuses_range_port")
            refused(tool("open", "--kind", "A", "--role", "T1"), "--scratch")
            ok("test_open_a_requires_scratch")
            refused(tool("open", "--kind", "A", "--role", "T1", "--scratch", os.path.join(d, "elsewhere")), "not under")
            refused(tool("open", "--kind", "A", "--role", "T1", "--scratch", os.path.join(repo, "Memory")),
                    "not a scratch/<NN> folder")
            ok("test_open_a_refuses_scratch_outside_base")
            refused(tool("open", "--kind", "A", "--role", "T1", "--scratch", scratch, "--chrome-arg",
                         "--user-data-dir=x"), "reserved")
            refused(tool("open", "--kind", "A", "--role", "T1", "--scratch", scratch, "--chrome-arg",
                         "--remote-debugging-address=0.0.0.0"), "reserved")
            ok("test_chrome_arg_reserved_refused")

            # --- an A browser
            r = tool("open", "--kind", "A", "--role", "T1", "--scratch", scratch)
            assert r.returncode == 0 and "opened A9385" in r.stdout, (r.stdout, r.stderr)
            e = registry()["9385"]
            assert e["state"] == "open" and e["role"] == "T1" and e["ws"], e
            prof = e["profile"]
            assert os.path.isdir(prof) and os.path.dirname(prof) == scratch and \
                os.path.basename(prof).startswith("chrome-a-9385-"), prof
            # about:blank has no title of its own: exactly ONE tag (0.84.0 put two there, measured live).
            # ⭐ 0.84.6: tabs show a 3-character code (2-letter project abbreviation + 1-9/A-Z), fixed per project and
            # role; the test repository folder is "repo", so its abbreviation is RE and T1 is RE1 (ADR
            # Memory/tasks/20261204-114807-browser-tab-who-code, Amendment 1).
            assert "[A9385-1 RE1]" in titles(9385), titles(9385)
            assert [c["who"] for c in json.load(open(reg_path, encoding="utf-8"))["codes"].values()
                    if c.get("role") == "T1"] == ["RE1"]
            assert not any(t.count("[A9385-") > 1 for t in titles(9385)), "a tab carries two tags: %r" % titles(9385)
            ok("test_open_a_fresh_profile_exclusive (+ first tab labelled at launch)")
            good = json.loads(tool("_listener", 9385, prof).stdout)
            bad = json.loads(tool("_listener", 9385, os.path.join(d, "not-this-profile")).stdout)
            assert good["ok"] is True and bad["ok"] is False, (good, bad)
            ok("test_listener_check_profile_and_loopback (A5 measured: the listener holds the profile)")
            get(9385, "/json/new?" + web + "one.html", "PUT")
            wait(lambda: any(t == "[A9385-2 RE1] One" for t in titles(9385)), 10, "the keeper to label a new tab")
            ok("keeper labels a new tab with the holder's role")
            r = tabs("keep", 9385, timeout=20)
            assert r.returncode == 2 and "REFUSED" in r.stderr, (r.stdout, r.stderr)
            assert page_alive(9385), "the page stopped answering"
            ok("test_mixed_keep_refused_page_alive")

            # --- identity, run, take-over
            reg = json.load(open(reg_path, encoding="utf-8"))
            real_ws = reg["entries"]["9385"]["ws"]
            reg["entries"]["9385"]["ws"] = "ws://127.0.0.1:9385/devtools/browser/not-this-one"
            json.dump(reg, open(reg_path, "w", encoding="utf-8"))
            refused(tool("run", 9385, "--role", "T1", os.path.join(d, "drive.cjs"), web + "two.html"), "different browser")
            refused(tool("release", 9385, "--role", "T1"), "different browser")
            reg["entries"]["9385"]["ws"] = real_ws
            json.dump(reg, open(reg_path, "w", encoding="utf-8"))
            ok("test_ws_mismatch_refused")
            pw = npx_playwright_root()
            r = tool("run", 9385, "--role", "T1", os.path.join(d, "drive.cjs"), web + "two.html",
                     extra={"DG_BROWSER_NODE_ROOT": os.path.join(d, "no-node-root")})
            refused(r, "npm i -g playwright-core")
            if pw:
                r = tool("run", 9385, "--role", "T1", os.path.join(d, "drive.cjs"), web + "two.html",
                         extra={"DG_BROWSER_NODE_ROOT": pw})
                assert r.returncode == 0 and "DROVE T1" in r.stdout, (r.stdout, r.stderr)
                assert "[A9385-" in r.stdout, "the driven tab was not labelled: %r" % r.stdout
                ok("run drives the browser through connectOverCDP (A1 measured with %s)" % pw)
            else:
                print("  NOTE A1 not measured: no playwright-core found (global or npx cache)")
            refused(tool("claim", 9385, "--role", "T2"), "held by T1")
            r = tool("claim", 9385, "--role", "T2", "--take-over", "test take-over")
            assert r.returncode == 0 and "took over" in r.stdout, (r.stdout, r.stderr)
            log = open(os.path.join(sdir, "browsers", "take-over.log"), encoding="utf-8").read()
            assert '"from": "T1"' in log.replace('":"', '": "') or '"from":"T1"' in log, log
            assert all(" RE2]" in t for t in titles(9385) if t.startswith("[A9385-")), titles(9385)
            lst = tool("list").stdout
            assert "RE2 = T2" in lst, lst
            # the abbreviation rule and the code sequence, in-process (ADR Amendment 1 E2-E4): initials of two words, the
            # first two letters of one word; a collision keeps the first letter and walks the later letters; codes run
            # 1-9 then A-Z per project; a role keeps its code; past 35 the LRU code not on a browser is recycled
            js = (
                "const b=require(process.argv[1]);const C='123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';"
                "const ab=(n)=>b.abbrCandidates(n)[0];const root=b.projectRoot();"
                "const clash={entries:{},codes:{},projects:{[process.argv[2]]:'RE'}};"
                "const fresh={entries:{},codes:{},projects:{}};const seq=[];for(let i=0;i<11;i++)seq.push(b.assignWho(fresh,'Y'+i));"
                "const g={entries:{9:{role:'X1',who:'RE1'}},codes:{},projects:{[root]:'RE'}};"
                "for(let i=0;i<35;i++)g.codes[root+'|X'+(i+1)]={who:'RE'+C[i],at:1000+i,role:'X'+(i+1)};"
                "console.log(JSON.stringify({dg:ab('dispatch-guard'),dw:ab('dev-workstation'),cc:ab('DevWorkstation'),"
                "ga:ab('Game'),pt:ab('PTCG-1'),xx:ab('123'),clash:b.projectAbbr(clash,root),"
                "seq:seq.join(','),again:b.assignWho(fresh,'Y0'),recycled:b.assignWho(g,'NEW')}));")
            r = subprocess.run([node, "-e", js, TOOL, sdir], capture_output=True, text=True, cwd=repo)
            got = json.loads(r.stdout or "{}")
            assert (got.get("dg"), got.get("dw"), got.get("cc"), got.get("ga"), got.get("pt"), got.get("xx")) == \
                ("DG", "DW", "DW", "GA", "PT", "XX"), (r.stdout, r.stderr)
            assert got.get("clash") == "RP", "a taken RE did not move on to RP: %r" % got
            assert got.get("seq") == "RE1,RE2,RE3,RE4,RE5,RE6,RE7,RE8,RE9,REA,REB", got
            assert got.get("again") == "RE1" and got.get("recycled") == "RE2", got
            ok("test_who_code_sequence_and_recycling (+ project abbreviation and collision)")
            ok("take-over is logged and the taker owns every tab")

            # --- lock: never broken automatically
            dead = subprocess.Popen([sys.executable, "-c", "pass"])
            dead.wait()
            with open(os.path.join(sdir, "browsers", "registry.lock"), "w") as f:
                f.write(str(dead.pid))
            refused(tool("claim", 9385, "--role", "T2"), "unlock")
            r = tool("unlock")
            assert r.returncode == 0 and "removed" in r.stdout, (r.stdout, r.stderr)
            assert not os.path.exists(os.path.join(sdir, "browsers", "registry.lock"))
            ok("test_lock_held_refuses_and_names_unlock")

            # --- an abandoned transition is reported as hung
            reg = json.load(open(reg_path, encoding="utf-8"))
            reg["entries"]["9386"] = {"port": 9386, "kind": "A", "state": "pending", "role": "X", "session": None,
                                      "ws": None, "profile": os.path.join(scratch, "nothing"), "note": None,
                                      "since": int(time.time() * 1000) - 120000}
            json.dump(reg, open(reg_path, "w", encoding="utf-8"))
            r = tool("list")
            assert "A9386 | hung" in r.stdout, r.stdout
            reg = json.load(open(reg_path, encoding="utf-8"))
            del reg["entries"]["9386"]
            json.dump(reg, open(reg_path, "w", encoding="utf-8"))
            ok("test_stale_pending_reported_hung")

            # --- releasing an A browser closes it; the profile is "ready" only after Chrome has exited
            r = tool("release", 9385, "--role", "T2")
            assert r.returncode == 0 and ("profile ready for cleanup: " + prof) in r.stdout, (r.stdout, r.stderr)
            assert "9385" not in registry() and not listening(9385), registry()
            assert os.path.isdir(prof), "the tool deleted the profile - it must never delete"
            ok("test_release_a_ready_only_after_exit (and nothing deleted)")

            # --- an M browser: a number is never picked; release labels 閒置 and the browser STAYS OPEN for its next
            # holder - never closed by the tool (ADR O8; 0.84.5 closed it, the owner reverted that, 0.84.7)
            refused(tool("open", "--kind", "M", "--role", "G1"), "must name --port")
            r = tool("open", "--kind", "M", "--role", "G1", "--port", 9380, "--note", "test-account")
            assert r.returncode == 0 and "opened M9380 (test-account)" in r.stdout, (r.stdout, r.stderr)
            mprof = registry()["9380"]["profile"]
            assert os.path.normcase(mprof) == os.path.normcase(os.path.join(sdir, "browsers", "profiles", "9380")), mprof
            assert "[M9380-1 RE3]" in titles(9380), titles(9380)
            refused(tool("close", 9380, "--role", "G1"), "never closes an M browser")
            refused(tool("release", 9380, "--role", "G2"), "held by G1")
            r = tool("release", 9380, "--role", "G1")
            assert r.returncode == 0 and "stays open" in r.stdout, (r.stdout, r.stderr)
            e = registry()["9380"]
            assert e["state"] == "open" and e["role"] is None and listening(9380), e
            assert all(" 閒置]" in t and t.count("[M9380-") == 1 for t in titles(9380) if t.startswith("[M9380-")), \
                titles(9380)
            refused(tool("open", "--kind", "M", "--role", "G2", "--note", "test-account"), "claim")
            r = tool("claim", 9380, "--role", "G2")
            assert r.returncode == 0 and "claimed M9380" in r.stdout, (r.stdout, r.stderr)
            ok("test_release_m_labels_idle_not_closed (+ M number named, not picked; close of M refused)")

            # --- 0.93.5: minimize / restore every window of a browser you hold (owner 2026-12-19)
            refused(tool("minimize", 9380, "--role", "G1"), "held by G2")
            r = tool("minimize", 9380, "--role", "G2")
            assert r.returncode == 0 and "minimized 1 window(s) of M9380" in r.stdout, (r.stdout, r.stderr)
            assert page_alive(9380)
            # Headless Chrome takes "minimized" but keeps REPORTING maximized (measured 2026-12-19), so the state is not
            # read back here; it is enforced the other way: a minimized window refuses "maximized" ("restore it to
            # normal state first"), so a restore without the normal step is refused and fails this check.
            r = tool("restore", 9380, "--role", "G2")
            assert r.returncode == 0 and "restored 1 window(s) of M9380" in r.stdout, (r.stdout, r.stderr)
            assert tool("minimize", 9380, "--role", "G2").returncode == 0
            ok("test_minimize_and_restore_windows (holder only; restore puts an M browser back to maximized)")

            # --- 0.90.0: one role, one M browser - its other sites are tabs (owner 2026-12-12, option A)
            r = tool("open", "--kind", "M", "--role", "G2", "--port", 9381, "--note", "other-site")
            refused(r, "already holds M9380")
            assert "--second" in r.stderr and "newPage()" in r.stderr, r.stderr
            assert "9381" not in registry(), registry().keys()
            r = tool("open", "--kind", "M", "--role", "G3", "--port", 9381, "--note", "g3-site")
            assert r.returncode == 0 and "opened M9381" in r.stdout, (r.stdout, r.stderr)
            ok("test_second_m_refused_for_the_same_role_only (another role opens its own)")
            r = tool("release", 9381, "--role", "G3")
            assert r.returncode == 0, (r.stdout, r.stderr)
            refused(tool("claim", 9381, "--role", "G2"), "already holds M9380")
            ok("test_second_m_refused_on_claim_too")
            refused(tool("claim", 9381, "--role", "G2", "--second", "  "), "needs a reason")
            r = tool("claim", 9381, "--role", "G2", "--second", "a second account of the same site")
            assert r.returncode == 0 and "claimed M9381" in r.stdout, (r.stdout, r.stderr)
            with open(os.path.join(sdir, "browsers", "second-m.log"), encoding="utf-8") as f:
                log = [json.loads(x) for x in f]
            assert log[-1]["role"] == "G2" and log[-1]["holds"] == [9380] and log[-1]["port"] == 9381 \
                and log[-1]["verb"] == "claim" and log[-1]["why"], log
            ok("test_second_m_with_reason_allowed_and_logged (empty reason refused)")
            # a pending M of the role (an open in flight) is refused with the wait advice
            with open(reg_path, encoding="utf-8") as f:
                g = json.load(f)
            g["entries"]["9383"] = {"port": 9383, "kind": "M", "state": "pending", "role": "G4", "who": None,
                                    "session": None, "ws": None, "profile": None, "note": None,
                                    "since": int(time.time() * 1000)}
            with open(reg_path, "w", encoding="utf-8") as f:
                json.dump(g, f)
            refused(tool("open", "--kind", "M", "--role", "G4", "--port", 9384, "--note", "x"), "Wait 60 s")
            with open(reg_path, encoding="utf-8") as f:
                g = json.load(f)
            del g["entries"]["9383"]
            with open(reg_path, "w", encoding="utf-8") as f:
                json.dump(g, f)
            ok("test_second_m_pending_refused_with_wait_advice")
            for p in (9380, 9381):
                assert tool("release", p, "--role", "G2").returncode == 0
            r = tool("claim", 9381, "--role", "G2")
            assert r.returncode == 0 and "claimed M9381" in r.stdout, (r.stdout, r.stderr)
            ok("test_released_role_may_take_another_m")

            # --- the 0.81.0 keeper stops when its port enters the ranges
            outside = subprocess.Popen([chrome, "--headless=new", "--remote-debugging-port=9379",
                                        "--user-data-dir=" + os.path.join(d, "p9379"), "--no-first-run",
                                        web + "one.html"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            wait(lambda: listening(9379), 20, "the outside Chrome on 9379")
            k = subprocess.Popen([node, TABS, "keep", "9379"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 text=True, encoding="utf-8", env=env)
            time.sleep(2)
            assert k.poll() is None, "browser_tabs keep refused a port outside the ranges: %s" % k.stdout.read()
            set_ranges("9380-9384", "9379-9379")
            k.wait(timeout=10)
            assert "belongs to the browser skill" in k.stdout.read(), "the old keeper did not stop on a range edit"
            set_ranges("9380-9384", "9385-9389")
            ok("test_keep_stops_when_range_added")

            r = tool("doctor")
            assert r.returncode == 0 and "interactive user sessions:" in r.stdout, (r.stdout, r.stderr)
            ok("test_multi_user_warning (doctor reports the interactive sessions)")
        finally:
            if outside and outside.poll() is None:
                outside.kill()
            kill_test_processes(d)
            httpd.shutdown()
        wait(lambda: not any(listening(p) for p in TEST_PORTS), 20, "test ports to be free after cleanup")
    print("browser OK")


if __name__ == "__main__":
    main()
