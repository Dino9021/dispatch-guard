#!/usr/bin/env python3
"""A third usage source: the claude.ai web usage figure, read by ONE signed-in browser held for good (0.94.0).

ADR Memory/tasks/20261219-032624-usage-web-cookie/ADR.md - ACCEPTED by the owner 2026-12-19 after two review rounds.
Owner's words: 「沒有要放棄」, 「用量改成請瀏覽器代為查詢」, 「不用測，25-35 分鐘隨機等待 refresh 一次」, and on draft 3:
O1 a reading newer than the stored one is stored even when the clock differs by more than 2 minutes; O2 one browser
held by the reader alone, foreground only for the sign-in; O3 minimized otherwise.

⛔ THE PLUGIN'S INVARIANT: a missing number is safe, a wrong one is not. A figure is stored only when the browser's
signed-in ACCOUNT and Claude Code's ORG both match Claude Code's own (checked on EVERY read), the answer carries
`seven_day_breakdown.as_of` and that is newer than the stored record. The plugin copies no cookie: the request runs in
the reader's own tab (hooks/web_usage.cjs), and Chrome's profile holds the sign-in, as for every M browser.

Asked only while the API fails (from usage._cli_fallback, with its OWN 5-minute spacing - not gated on the CLI child,
which slows to hourly in exactly the long-429 case this is for). Set up only after the owner's yes at a prompt.

Files in the state directory:
  web-usage.json     {port, browser_id, target_id, account_hash, org_hash, set_at, pending, next_reload, bad_since,
                      last_kind} - the reader (per machine, never committed)
  web-usage.choice   {"choice": "yes"|"later"|"never", "at"} - the owner's answer to the setup question
  web-usage.asked    {"sid", "at"} - when the question was last asked on this machine
  web.claim          mtime = when the last read child was started (the spacing)
  web-decide.lock    O_EXCL, held for microseconds while deciding
  web-run.lock       held through a whole read or reload, so the two never overlap (ADR N2)
"""

import hashlib
import json
import os
import random
import shutil
import socket
import subprocess
import sys
import time

ROLE = "usage-reader"
NOTE = "claude.ai"
SPACING = 300             # a read at most every 5 minutes (as the CLI fallback)
PENDING_SPACING = 60      # while the owner is signing in
RUN_STALE = 120           # longer than NODE_TIMEOUT
DECIDE_STALE = 10
NODE_TIMEOUT = 90
SKEW = 120                # O1: outside this the figure is still stored, and the log says so
BAD_AFTER = 30 * 60       # a reader silent this long (account, closed, taken) counts as none: ask again
LATER = 24 * 3600         # "Not now" / no answer waits a day
RELOAD = (25 * 60, 35 * 60)
FOCUS_RETRY = 300
ASK_AFTER_MIN = 30

STATE = "web-usage.json"
CHOICE = "web-usage.choice"
ASKED = "web-usage.asked"
CLAIM = "web.claim"
DECIDE_LOCK = "web-decide.lock"
RUN_LOCK = "web-run.lock"
SEEN = "web-usage-asked"  # state/<sid>.web-usage-asked: this session has decided, for good
BAD_KINDS = {"account", "org", "closed", "taken", "replaced"}

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "web_usage.cjs")
BROWSER_TOOL = os.path.join(os.path.dirname(HERE), "skills", "browser", "tools", "browser.cjs")


# --------------------------------------------------------------------------- small helpers

def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _write_json(path, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        os.replace(tmp, path)
    except OSError:
        pass


def _touch(path):
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    except OSError:
        pass


def _age(path, now):
    try:
        return now - os.path.getmtime(path)
    except OSError:
        return None


def _log(sdir, text):
    try:
        with open(os.path.join(sdir, "fetch.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), text))
    except OSError:
        pass


def _h(s):
    return hashlib.sha256(str(s).strip().lower().encode("utf-8")).hexdigest()


def _excl(path, stale, now):
    """True when this caller now holds the O_EXCL lock at `path`; a lock older than `stale` is broken."""
    for _ in range(2):
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return True
        except (FileExistsError, PermissionError):
            a = _age(path, now)
            if a is not None and a < stale:
                return False
            try:
                os.remove(path)
            except OSError:
                return False
        except OSError:
            return False
    return False


def _unlock(path):
    try:
        os.remove(path)
    except OSError:
        pass


def settings(sdir):
    """`web_usage` ("ask" default, or "off") and `web_usage_ask_after_min` from the machine's config.json. Read
    here because usage.config() copies numbers only."""
    d = _read_json(os.path.join(sdir, "config.json")) or {}
    mode = d.get("web_usage") if d.get("web_usage") in ("ask", "off") else "ask"
    after = d.get("web_usage_ask_after_min")
    after = after if isinstance(after, (int, float)) and not isinstance(after, bool) and after >= 0 else ASK_AFTER_MIN
    return mode, after


def off(sdir):
    return os.environ.get("DISPATCH_GUARD_WEB_USAGE") == "0" or settings(sdir)[0] == "off"


def base_url():
    # The test suite points the reader at a local server; nothing else sets this.
    return (os.environ.get("DISPATCH_GUARD_WEB_BASE_FOR_TEST") or "https://claude.ai").rstrip("/")


def browser_home():
    """browser.cjs's HOME_DIR: ~/.claude/dispatch-guard, whatever --dir says."""
    return os.path.join(os.path.expanduser("~"), ".claude", "dispatch-guard")


def registry_path():
    return os.path.join(browser_home(), "browsers", "registry.json")


def m_range():
    raw = ((_read_json(os.path.join(browser_home(), "config.json")) or {}).get("browser_ports") or {}).get("M")
    try:
        lo, hi = (int(x) for x in str(raw or "9400-9449").split("-"))
        return lo, hi
    except ValueError:
        return 9400, 9449


def node():
    return shutil.which("node")


def chrome():
    """browser.cjs findChrome(), the same list."""
    cfg = _read_json(os.path.join(browser_home(), "config.json")) or {}
    cands = [cfg.get("browser_chrome")]
    if sys.platform == "darwin":
        cands.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    elif os.name == "nt":
        cands += [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                  r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"]
        if os.environ.get("LOCALAPPDATA"):
            cands.append(os.path.join(os.environ["LOCALAPPDATA"], "Google", "Chrome", "Application", "chrome.exe"))
    else:
        cands += ["/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((c for c in cands if c and os.path.exists(c)), None)


def identity(cfg_json=None):
    """(account uuid, org uuid) of Claude Code's CURRENT sign-in, read now (ADR B2), or None. Never logged."""
    if cfg_json is None:
        sys.path.insert(0, HERE)
        import cli_usage
        cfg_json = cli_usage.config_json_path()
    a = (_read_json(cfg_json) or {}).get("oauthAccount")
    if not isinstance(a, dict) or not a.get("accountUuid") or not a.get("organizationUuid"):
        return None
    return str(a["accountUuid"]), str(a["organizationUuid"])


def load_state(sdir):
    st = _read_json(os.path.join(sdir, STATE))
    return st if isinstance(st, dict) and isinstance(st.get("port"), int) else None


def save_state(sdir, st):
    _write_json(os.path.join(sdir, STATE), st)


def choice(sdir):
    c = _read_json(os.path.join(sdir, CHOICE))
    return c if isinstance(c, dict) and c.get("choice") else None


def _save_choice(sdir, what):
    _write_json(os.path.join(sdir, CHOICE), {"choice": what, "at": time.time()})


# --------------------------------------------------------------------------- the browser half

def call_node(mode, inp, runner=None):
    """Run web_usage.cjs; its one JSON line, or {"kind": ...} describing why there is none."""
    if runner:
        return runner(mode, inp)
    exe = node()
    if not exe:
        return {"kind": "no-node"}
    kw = {"input": json.dumps(inp).encode("utf-8"), "stdout": subprocess.PIPE, "stderr": subprocess.DEVNULL,
          "timeout": NODE_TIMEOUT}
    if os.name == "nt":
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        p = subprocess.run([exe, SCRIPT, mode], **kw)
    except subprocess.TimeoutExpired:
        return {"kind": "timeout"}
    except OSError:
        return {"kind": "no-node"}
    for line in reversed(p.stdout.decode("utf-8", "replace").splitlines()):
        try:
            got = json.loads(line)
            if isinstance(got, dict) and got.get("kind"):
                return got
        except ValueError:
            continue
    return {"kind": "no-answer"}


def _inp(st, ident, setup=False):
    return {"port": st["port"], "browser_id": st.get("browser_id"), "target_id": st.get("target_id"),
            "account": ident[0], "org": ident[1], "base": base_url(), "registry": registry_path(),
            "role": ROLE, "setup": bool(setup)}


# --------------------------------------------------------------------------- one reading

def evaluate(res, prev, now, U):
    """(record, skew seconds) to store, or (None, why). Every guard of ADR "How it reads" step 3."""
    data = res.get("data")
    if not isinstance(data, dict):
        return None, "shape"
    as_of = U._iso_epoch(res.get("as_of")) if res.get("as_of") else None
    if as_of is None:
        return None, "no-as-of"
    five = U._api_window(data.get("five_hour"), U._whole_percent(data, "five_hour"))
    seven = U._api_window(data.get("seven_day"), U._whole_percent(data, "seven_day"))
    if not five or not seven:
        return None, "shape"
    ts = int(min(as_of, now) * 1000)        # a slow local clock never writes a future ts (ADR N4)
    pts = prev.get("ts") if isinstance(prev, dict) else None
    if isinstance(pts, (int, float)) and pts >= ts:
        return None, "not-newer"
    rec = {"ts": ts, "five_hour": five, "seven_day": seven, "source": "web"}
    scoped = U._scoped_window(data)
    if scoped:
        rec["scoped"] = scoped
    return rec, as_of - now


def _note(sdir, st, kind, extra=""):
    """One fetch.log line per CHANGE of outcome - a reader failing every 5 minutes says so once."""
    if kind == "ok" or st.get("last_kind") != kind:
        _log(sdir, ("WEB %s %s" % (kind, extra)).rstrip())
    st["last_kind"] = kind


def run(sdir, cfg, U, now=None, runner=None, cfg_json=None):
    """`usage.py --web-usage --dir <sdir>`, the detached child: one read, stored only if every guard passes."""
    now = now or time.time()
    lock = os.path.join(sdir, RUN_LOCK)
    if not _excl(lock, RUN_STALE, now):
        return "busy"
    try:
        st = load_state(sdir)
        if not st:
            return "no-reader"
        ident = identity(cfg_json)
        if not ident:
            _note(sdir, st, "no-identity")
            save_state(sdir, st)
            return "no-identity"
        res = call_node("read", _inp(st, ident, setup=st.get("pending")), runner)
        kind = res.get("kind") or "no-answer"
        if res.get("target_id"):
            st["target_id"] = res["target_id"]
        if kind in BAD_KINDS:
            st.setdefault("bad_since", now)
            if st.get("bad_since") is None:
                st["bad_since"] = now
        if kind != "ok":
            _note(sdir, st, kind)
            save_state(sdir, st)
            return kind
        # Account and org verified: a relaunched browser (new ws id) becomes the reader's (ADR N5).
        st.update({"browser_id": res.get("browser_id"), "account_hash": _h(ident[0]), "org_hash": _h(ident[1]),
                   "bad_since": None})
        if st.get("pending"):
            st["pending"] = False
            st["next_reload"] = now + random.uniform(*RELOAD)
            _log(sdir, "WEB set up: reader M%d signed in%s" % (st["port"], (
                "; Chrome refused to minimize it: %s" % res["minimize_refused"]) if res.get("minimize_refused")
                else " and minimized"))
        prev = U.read_json(cfg["token_usage_file"], None)    # re-read just before writing
        rec, why = evaluate(res, prev, now, U)
        if rec is None:
            _note(sdir, st, why)
            save_state(sdir, st)
            return why
        U._write_record(sdir, cfg, rec, prev)
        if abs(why) > SKEW:
            _log(sdir, "WEB skew %d" % round(why))
        _note(sdir, st, "ok", "5h %s%% 7d %s%%" % (_pct(rec["five_hour"]), _pct(rec["seven_day"])))
        save_state(sdir, st)
        return "ok"
    finally:
        _unlock(lock)


def _pct(w):
    v = w.get("used_percentage") if isinstance(w, dict) else None
    return "%d" % round(v) if isinstance(v, (int, float)) else "--"


def reload_run(sdir, now=None, runner=None, cfg_json=None):
    """`usage.py --web-reload --dir <sdir>`: the keep-alive, one reload of the reader's own tab."""
    now = now or time.time()
    lock = os.path.join(sdir, RUN_LOCK)
    if not _excl(lock, RUN_STALE, now):
        return "busy"
    try:
        st = load_state(sdir)
        ident = identity(cfg_json)
        if not st or st.get("pending") or not ident:
            return "no-reader"
        res = call_node("reload", _inp(st, ident), runner)
        kind = res.get("kind") or "no-answer"
        if kind == "reloaded":
            st["next_reload"] = now + random.uniform(*RELOAD)
            st["reloads"] = int(st.get("reloads") or 0) + 1
        else:
            st["next_reload"] = now + FOCUS_RETRY
            if kind != "focused":
                _note(sdir, st, "reload " + kind)
        save_state(sdir, st)
        return kind
    finally:
        _unlock(lock)


# --------------------------------------------------------------------------- when to start a child

def _start(sdir, usage_py, flag):
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "cwd": sdir}
    if os.name == "nt":
        kw["creationflags"] = (getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                               | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, usage_py, flag, "--dir", sdir], **kw)


def due(sdir, cfg, prev, now=None):
    """Start a read child now? Pending setup: every minute. Otherwise only while the API fails (fetch.failing)
    and the stored figure is older than fetch_seconds: at most every 5 minutes, across every process."""
    now = now or time.time()
    st = load_state(sdir)
    if not st or off(sdir):
        return False
    if not st.get("pending"):
        if not os.path.exists(os.path.join(sdir, "fetch.failing")):
            return False
        ts = prev.get("ts") if isinstance(prev, dict) else None
        if isinstance(ts, (int, float)) and now - ts / 1000.0 < cfg.get("fetch_seconds", 150):
            return False
    lock = os.path.join(sdir, DECIDE_LOCK)
    if not _excl(lock, DECIDE_STALE, now):
        return False
    try:
        r = _age(os.path.join(sdir, RUN_LOCK), now)
        if r is not None and r < RUN_STALE:
            return False
        c = _age(os.path.join(sdir, CLAIM), now)
        if c is not None and c < (PENDING_SPACING if st.get("pending") else SPACING):
            return False
        _touch(os.path.join(sdir, CLAIM))
        return True
    finally:
        _unlock(lock)


def maybe_start(sdir, cfg, prev, usage_py):
    """usage._cli_fallback()'s call. Never raises: a broken web source leaves the other two untouched."""
    try:
        if due(sdir, cfg, prev):
            _start(sdir, usage_py, "--web-usage")
            return True
    except Exception:
        pass
    return False


def tick(sdir, cfg, usage_py, now=None):
    """From the watcher loop: finish a pending setup, and the keep-alive - one reload of the reader's tab every
    25-35 minutes (owner), whenever a watcher runs (ADR N7). One per machine: the decision is taken under the
    decide lock and `next_reload` is pushed forward before the child starts, so other watchers skip it."""
    try:
        now = now or time.time()
        st = load_state(sdir)
        if not st or off(sdir):
            return None
        if st.get("pending"):
            return "read" if maybe_start(sdir, cfg, read_json_safe(cfg), usage_py) else None
        nr = st.get("next_reload")
        if isinstance(nr, (int, float)) and now < nr:
            return None
        lock = os.path.join(sdir, DECIDE_LOCK)
        if not _excl(lock, DECIDE_STALE, now):
            return None
        try:
            st = load_state(sdir) or st
            nr = st.get("next_reload")
            if isinstance(nr, (int, float)) and now < nr:
                return None
            st["next_reload"] = now + FOCUS_RETRY        # provisional; the child sets the real one
            save_state(sdir, st)
        finally:
            _unlock(lock)
        _start(sdir, usage_py, "--web-reload")
        return "reload"
    except Exception:
        return None


def read_json_safe(cfg):
    return _read_json(cfg.get("token_usage_file") or "") if isinstance(cfg, dict) else None


# --------------------------------------------------------------------------- setup

def _listening(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def pick_port(st=None):
    """The stored number first; else the lowest M number NEVER used (ADR R2-B2): no registry entry (a closed one
    is a place the user signed in to something), no profiles/<n> folder, nothing listening."""
    if st and isinstance(st.get("port"), int):
        return st["port"]
    reg = (_read_json(registry_path()) or {}).get("entries") or {}
    lo, hi = m_range()
    for p in range(lo, hi + 1):
        if str(p) in reg or os.path.exists(os.path.join(browser_home(), "browsers", "profiles", str(p))):
            continue
        if not _listening(p):
            return p
    return None


def setup(sdir, runner=None, tool_runner=None, cfg_json=None):
    """The owner said yes: open the reader's browser (it comes forward for the sign-in - O2) on claude.ai's sign-in
    page. Reading - and minimizing - starts by itself once the account matches. (rc, message)."""
    if not identity(cfg_json):
        return 1, "Claude Code's sign-in (oauthAccount) was not found; nothing set up."
    if not (node() or runner) or not chrome():
        return 1, "Node or Google Chrome is missing; the web usage source needs both. Nothing set up."
    st = load_state(sdir)
    port = pick_port(st)
    if not port:
        return 1, "no never-used browser number is free in the M range %d-%d; nothing set up." % m_range()
    e = ((_read_json(registry_path()) or {}).get("entries") or {}).get(str(port)) or {}
    if not (e.get("state") == "open" and e.get("role") == ROLE):
        args = ["open", "--kind", "M", "--port", str(port), "--role", ROLE, "--note", NOTE]
        if tool_runner:
            rc, text = tool_runner(args)
        else:
            p = subprocess.run([node(), BROWSER_TOOL] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=120)
            rc, text = p.returncode, p.stdout.decode("utf-8", "replace").strip()
        if rc != 0:
            return 1, "could not open browser M%d: %s" % (port, text.splitlines()[-1] if text else rc)
    st = {"port": port, "pending": True, "set_at": time.time(), "browser_id": None, "target_id": None,
          "next_reload": None, "bad_since": None, "last_kind": None}
    got = call_node("signin", _inp(st, identity(cfg_json)), runner)
    st["target_id"] = got.get("target_id")      # the sign-in tab becomes the reader's own tab, named
    save_state(sdir, st)
    _save_choice(sdir, "yes")
    _log(sdir, "WEB setup: browser M%d opened for the sign-in" % port)
    return 0, ("Browser M%d is open on claude.ai's sign-in page. Sign in there with the SAME account Claude Code "
               "uses. Nothing else is needed: within a few minutes dispatch-guard checks the account, minimizes the "
               "window and starts reading. Keep that browser open; to stop for good, sign out of claude.ai in it "
               "and run: bash ~/.claude/dispatch-guard/run.sh web_usage.py --never" % port)


def working(st, now):
    """A reader that exists and has not been silent on account/closed/taken for BAD_AFTER."""
    if not st:
        return False
    b = st.get("bad_since")
    return not (isinstance(b, (int, float)) and now - b >= BAD_AFTER)


# --------------------------------------------------------------------------- the question

QUESTION = ("Read your Claude usage from claude.ai in a browser you sign in to? That browser stays open and signed "
            "in. While it is open, ANY program on this computer - other users' included - can use its debugging port "
            "to act as you on claude.ai, and on any other site signed in there. Closing it ends that, but the sign-in "
            "stays in its profile: whoever reopens that browser number is signed in again. To end it fully, sign out "
            "of claude.ai in that browser. Yes / Not now / Never.")


def should_ask(sdir, record_ts, now=None):
    """Why not to ask, or None to ask. `record_ts` = the stored figure's ts (ms) or None."""
    now = now or time.time()
    if off(sdir):
        return "off"
    c = choice(sdir)
    if c and c.get("choice") == "never":
        return "never"
    if c and c.get("choice") == "later" and now - float(c.get("at") or 0) < LATER:
        return "later"
    st = load_state(sdir)
    if st and (st.get("pending") or working(st, now)):
        return "set-up"
    if not os.path.exists(os.path.join(sdir, "fetch.failing")):
        return "api-ok"
    after = settings(sdir)[1] * 60
    if isinstance(record_ts, (int, float)) and now - record_ts / 1000.0 < after:
        return "recent"
    if not node() or not chrome():
        return "no-node"
    asked = _read_json(os.path.join(sdir, ASKED))
    if isinstance(asked, dict) and now - float(asked.get("at") or 0) < LATER:
        return "asked"                                   # no answer = Not now
    return None


def prompt_notice(sdir, sid, seen_path, record_ts, now=None):
    """(context, screen, log line) at an owner's prompt the gate already judged countable."""
    now = now or time.time()
    if not sid or os.path.exists(seen_path):
        return "", "", ""
    why = should_ask(sdir, record_ts, now)
    try:
        os.makedirs(os.path.dirname(seen_path), exist_ok=True)
        with open(seen_path, "w", encoding="utf-8") as f:
            f.write(why or "asked")
    except OSError:
        pass
    if why:
        return "", "", ""
    _write_json(os.path.join(sdir, ASKED), {"sid": sid, "at": now})
    run_sh = "bash ~/.claude/dispatch-guard/run.sh web_usage.py"
    ctx = (" dispatch-guard: ASK THE OWNER NOW, BEFORE doing their request - with AskUserQuestion, in the owner's "
           "language, plain words - whether to set up the web usage source; then do the request. Why: the usage server "
           "has refused this machine for a while, so the usage line and the brake run on an old figure. The question, "
           "with its exposure, to put in full (translated): \"%s\" Answers: Yes -> run `%s --setup` and pass its "
           "message on (a browser opens for the owner to sign in). Not now -> `%s --later` (asked again in a day). "
           "Never -> `%s --never`. No answer counts as Not now." % (QUESTION, run_sh, run_sh, run_sh))
    screen = ("dispatch-guard: 用量伺服器拒絕查詢已經一陣子了。要不要改用一個你登入 claude.ai 的瀏覽器代為讀取用量？助理現在會問你。\n"
              "dispatch-guard: the usage server has refused this machine for a while. Read usage through a browser "
              "you sign in to claude.ai? The agent asks you now.")
    return ctx, screen, "WEB-USAGE-ASKED sid=%s" % sid[:8]


# --------------------------------------------------------------------------- command line

def status(sdir, now=None):
    now = now or time.time()
    st, c = load_state(sdir), choice(sdir)
    lines = ["web usage: %s" % ("off" if off(sdir) else "ask")]
    lines.append("answer: %s" % ("none" if not c else "%s at %s" % (
        c["choice"], time.strftime("%Y-%m-%d %H:%M", time.localtime(float(c.get("at") or 0))))))
    if st:
        nr = st.get("next_reload")
        lines.append("reader: M%d%s, last outcome %s, next reload %s" % (
            st["port"], " (waiting for the sign-in)" if st.get("pending") else "", st.get("last_kind") or "-",
            time.strftime("%H:%M", time.localtime(nr)) if isinstance(nr, (int, float)) else "-"))
    else:
        lines.append("reader: none")
    return "\n".join(lines)


def main(av):
    sys.path.insert(0, HERE)
    import usage
    sdir = usage.state_dir([])
    if "--setup" in av:
        rc, msg = setup(sdir)
    elif "--later" in av:
        _save_choice(sdir, "later")
        rc, msg = 0, "recorded: not now. Asked again in a day at the earliest."
    elif "--never" in av:
        _save_choice(sdir, "never")
        rc, msg = 0, ("recorded: never. Not asked again on this machine. A reader browser already set up stays open "
                      "until you close it; sign out of claude.ai in it to end its sign-in.")
        st = load_state(sdir)
        if st:
            os.remove(os.path.join(sdir, STATE))
    else:
        rc, msg = 0, status(sdir)
    print(msg)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
