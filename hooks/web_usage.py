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

⭐ 0.95.1 (ADR Memory/tasks/20261219-102800-web-reader-new-tab/ADR.md): ONE READER BROWSER PER CLAUDE CODE ACCOUNT,
each its own M number and profile, remembered per machine; the current account's reader reads. A reader that answers
for another account, or is signed out, asks the owner to sign in again in M<port>; that browser is restored for it (and brought to the front on macOS).

Files in the state directory:
  web-readers.json   {"readers": {<sha256 of the account uuid>: {port, browser_id, target_id, org_hash, set_at,
                      pending, next_reload, bad_since, last_kind, reloads, signin}}, "reload_key"} (never committed)
  web-readers.lock   O_EXCL, held for each read-change-write of web-readers.json
  web-usage.json     0.94.0's single reader: migrated once, never written again
  web-usage.choice   {"choice": "yes"|"later"|"never", "at"} - the owner's answer to the setup question
  web-usage.asked    {"sid", "at"} - when the question was last asked on this machine
  web-forced.json    {"key", "ok", "at"} - the last `usage.py --fetch-now --force`: no browser before one has failed (0.99.1)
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

STATE = "web-usage.json"     # 0.94.0's single reader: read once to migrate, never written again (0.95.1)
READERS = "web-readers.json"  # 0.95.1: one reader per Claude Code account
READERS_LOCK = "web-readers.lock"
MAP_STALE = 10
SIGNIN_POLL = 30 * 60        # a sign-in request: a read every minute for this long after the owner was told (ADR B4)
CHOICE = "web-usage.choice"
ASKED = "web-usage.asked"
FORCED = "web-forced.json"
CLAIM = "web.claim"
DECIDE_LOCK = "web-decide.lock"
RUN_LOCK = "web-run.lock"
SEEN = "web-usage-asked"  # state/<sid>.web-usage-asked: this session has decided, for good
BAD_KINDS = {"closed", "taken", "replaced"}             # 30 minutes of these -> ask again, reopening THIS reader
SIGNIN_KINDS = {"account", "org", "not-signed-in"}     # -> ask the owner to sign in again in M<port> (0.95.1)
SECOND_WHY = "one usage-reader browser per Claude Code account"   # browsers/second-m.log: generic, never an account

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


# --------------------------------------------------------------------------- the readers, one per account (0.95.1)
# ADR Memory/tasks/20261219-102800-web-reader-new-tab/ADR.md (owner: 「這樣，plugin 必須要記住哪一個帳號用哪一個瀏覽器」).
# web-readers.json = {"readers": {<sha256 of the account uuid>: <reader>}}. ⛔ Every write goes through update_readers():
# one O_EXCL lock, re-read, change, write through a unique temporary file - five writers share this file (ADR B3).
# The 0.94.0 web-usage.json is read once to migrate and never written again, so a downgrade still finds its reader.

def current_key(cfg_json=None):
    ident = identity(cfg_json)
    return _h(ident[0]) if ident else None


def _migrate(sdir, cur):
    old = _read_json(os.path.join(sdir, STATE))
    if not (isinstance(old, dict) and isinstance(old.get("port"), int)):
        return {"readers": {}}
    key = old.get("account_hash") or cur
    if not key:
        return {"readers": {}}
    r = {k: v for k, v in old.items() if k != "account_hash"}
    if key != cur:                                   # not the current account's: no stale silence carried over (N10)
        r["bad_since"] = None
        r["last_kind"] = None
    return {"readers": {key: r}}


def _load_map(sdir, cur=None):
    m = _read_json(os.path.join(sdir, READERS))
    if isinstance(m, dict) and isinstance(m.get("readers"), dict):
        return m
    return _migrate(sdir, cur)


def _write_map(sdir, m):
    path = os.path.join(sdir, READERS)
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), random.randint(0, 1 << 30))
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(m, f)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def update_readers(sdir, fn, cur=None, wait=2.0):
    """fn(map) under the map lock, on a freshly read map, then the map is written. (True, fn's result), or (False,
    None) when the lock could not be had within `wait` seconds."""
    lock = os.path.join(sdir, READERS_LOCK)
    end = time.time() + wait
    while not _excl(lock, MAP_STALE, time.time()):
        if time.time() >= end:
            return False, None
        time.sleep(0.05)
    try:
        m = _load_map(sdir, cur)
        before = json.dumps(m, sort_keys=True)
        got = fn(m)
        if json.dumps(m, sort_keys=True) == before and os.path.exists(os.path.join(sdir, READERS)):
            return True, got                         # nothing changed: no write (tick() runs this on every tick)
        return _write_map(sdir, m), got
    finally:
        _unlock(lock)


def readers(sdir, cur=None):
    return _load_map(sdir, cur).get("readers") or {}


def load_state(sdir, key=None, cfg_json=None):
    """The reader of `key`, default Claude Code's CURRENT account; None when that account has none."""
    key = key or current_key(cfg_json)
    if not key:
        return None
    st = readers(sdir, key).get(key)
    if isinstance(st, dict) and isinstance(st.get("port"), int):
        return dict(st, _key=key)
    return None


def patch_state(sdir, key, changes, wait=2.0):
    """Change some fields of one reader, under the lock, without touching the others' (or its other) fields."""
    def fn(m):
        r = m["readers"].get(key)
        if not isinstance(r, dict):
            return False
        r.update(changes)
        return True
    ok, got = update_readers(sdir, fn, key, wait)
    return bool(ok and got)


def save_state(sdir, st, cfg_json=None):
    """Whole-reader write (setup and tests). The key is st["_key"], else the current account's."""
    key = st.get("_key") or current_key(cfg_json)
    if not key:
        return False
    body = {k: v for k, v in st.items() if k != "_key"}

    def fn(m):
        m["readers"][key] = body
    return update_readers(sdir, fn, key)[0]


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


def _inp(st, ident, setup=False, signin=False):
    # `signin`: the owner may be signing in in this browser right now - the browser half navigates nothing (ADR B4).
    return {"port": st["port"], "browser_id": st.get("browser_id"), "target_id": st.get("target_id"),
            "account": ident[0], "org": ident[1], "base": base_url(), "registry": registry_path(),
            "role": ROLE, "setup": bool(setup), "signin": bool(signin or setup)}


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
    if U.other_account(prev):
        pts = None                          # another account's figure is no figure for this one (ADR 0.95.1 Design 6)
    if isinstance(pts, (int, float)) and pts >= ts:
        return None, "not-newer"
    rec = {"ts": ts, "five_hour": five, "seven_day": seven, "source": "web"}
    scoped = U._scoped_window(data)
    if scoped:
        rec["scoped"] = scoped
    return rec, as_of - now


def _note(sdir, st, kind, extra="", ch=None):
    """One fetch.log line per CHANGE of outcome - a reader failing every 5 minutes says so once."""
    if kind == "ok" or st.get("last_kind") != kind:
        _log(sdir, ("WEB %s %s" % (kind, extra)).rstrip())
    st["last_kind"] = kind
    if ch is not None:
        ch["last_kind"] = kind


def signin_open(st):
    return bool(st) and isinstance(st.get("signin"), dict)


def _fast(st, now):
    """Read every minute: a pending setup, or a sign-in request the owner was told about under SIGNIN_POLL ago."""
    if st.get("pending"):
        return True
    s = st.get("signin")
    told = s.get("told") if isinstance(s, dict) else None
    return isinstance(told, (int, float)) and now - told < SIGNIN_POLL


def run(sdir, cfg, U, now=None, runner=None, cfg_json=None, tool_runner=None):
    """`usage.py --web-usage --dir <sdir>`, the detached child: one read with the CURRENT account's browser, stored
    only if every guard passes."""
    now = now or time.time()
    lock = os.path.join(sdir, RUN_LOCK)
    if not _excl(lock, RUN_STALE, now):
        return "busy"
    try:
        ident = identity(cfg_json)
        if not ident:
            return "no-identity"
        key = _h(ident[0])
        st = load_state(sdir, key)
        if not st:
            return "no-reader"
        ch = {}
        res = call_node("read", _inp(st, ident, setup=st.get("pending"), signin=signin_open(st)), runner)
        kind = res.get("kind") or "no-answer"
        if res.get("target_id"):
            ch["target_id"] = res["target_id"]
        if kind == "ok" and identity(cfg_json) != ident:
            kind = "switched"                 # Claude Code changed account during the browser call (ADR R2-N2)
        if kind in BAD_KINDS and st.get("bad_since") is None:
            ch["bad_since"] = now
        if kind in SIGNIN_KINDS and not st.get("pending") and not signin_open(st):
            ch["signin"] = {"since": now, "kind": kind, "told": None}
            _log(sdir, "WEB sign-in needed M%d (%s)" % (st["port"], kind))
        if kind != "ok":
            _note(sdir, st, kind, str(res.get("why") or "")[:120], ch)     # our own message, never page content
            patch_state(sdir, key, ch)
            return kind
        # Account and org verified: a relaunched browser (new ws id) becomes the reader's (ADR N5).
        ch.update({"browser_id": res.get("browser_id"), "org_hash": _h(ident[1]), "bad_since": None})
        if st.get("pending"):
            ch["pending"] = False
            ch["next_reload"] = now + random.uniform(*RELOAD)
            _log(sdir, "WEB set up: reader M%d signed in%s" % (st["port"], (
                "; Chrome refused to minimize it: %s" % res["minimize_refused"]) if res.get("minimize_refused")
                else " and minimized"))
        if signin_open(st):
            ch["signin"] = None
            ch["next_reload"] = now + random.uniform(*RELOAD)
            _browser_tool(["minimize", str(st["port"]), "--role", ROLE], tool_runner)
            _log(sdir, "WEB signed in again M%d" % st["port"])
        _label_lag(sdir, ident, U, now)
        prev = U.read_json(cfg["token_usage_file"], None)    # re-read just before writing
        rec, why = evaluate(res, prev, now, U)
        if rec is None:
            _note(sdir, st, why, "", ch)
            patch_state(sdir, key, ch)
            return why
        U._write_record(sdir, cfg, rec, prev)
        if abs(why) > SKEW:
            _log(sdir, "WEB skew %d" % round(why))
        _note(sdir, st, "ok", "5h %s%% 7d %s%%" % (_pct(rec["five_hour"]), _pct(rec["seven_day"])), ch)
        patch_state(sdir, key, ch)
        return "ok"
    finally:
        _unlock(lock)


def _label_lag(sdir, ident, U, now):
    """ADR criterion 4: the two account labels (oauthAccount here, cachedUsageUtilization in usage.py) - compared as
    hashes, never printed. One line when they start to differ, one when they agree again."""
    try:
        cur = U._current_account()
        lag = os.path.join(sdir, "web-label-lag")
        if cur and _h(cur) != _h(ident[0]):
            if not os.path.exists(lag):
                _touch(lag)
                _log(sdir, "ACCOUNT-LABEL-LAG the usage label still names another account")
        elif os.path.exists(lag):
            a = _age(lag, now)
            os.remove(lag)
            _log(sdir, "ACCOUNT-LABEL-AGREE %d" % round((a or 0) / 60.0))
    except Exception:
        pass


def _pct(w):
    v = w.get("used_percentage") if isinstance(w, dict) else None
    return "%d" % round(v) if isinstance(v, (int, float)) else "--"


def reload_run(sdir, now=None, runner=None, cfg_json=None):
    """`usage.py --web-reload --dir <sdir>`: the keep-alive, one reload of the own tab of the reader tick() chose
    (`reload_key`), whichever account it belongs to (ADR Design 5)."""
    now = now or time.time()
    lock = os.path.join(sdir, RUN_LOCK)
    if not _excl(lock, RUN_STALE, now):
        return "busy"
    try:
        ident = identity(cfg_json)
        key = _load_map(sdir, _h(ident[0]) if ident else None).get("reload_key") or (_h(ident[0]) if ident else None)
        st = load_state(sdir, key) if key else None
        if not st or st.get("pending") or signin_open(st) or not ident:
            return "no-reader"
        res = call_node("reload", _inp(st, ident), runner)
        kind = res.get("kind") or "no-answer"
        ch = {}
        if res.get("target_id"):
            ch["target_id"] = res["target_id"]          # 0.95.2: a tab the keep-alive had to open is the reader's own
        if res.get("opened"):
            _log(sdir, "WEB reload M%d: its own tab was gone; opened one" % st["port"])
        if kind == "reloaded":
            ch["last_kind"] = "reloaded"                 # 0.95.2: --status no longer shows an old failure after a reload
            ch["next_reload"] = now + random.uniform(*RELOAD)
            ch["reloads"] = int(st.get("reloads") or 0) + 1
        else:
            ch["next_reload"] = now + FOCUS_RETRY
            if kind != "focused":
                _note(sdir, st, "reload " + kind, "", ch)
        patch_state(sdir, key, ch)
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


def other_account(prev):
    """True when the stored record is stamped with an account other than the current one (both known)."""
    try:
        sys.path.insert(0, HERE)
        import usage as U
        return U.other_account(prev)
    except Exception:
        return False


def due(sdir, cfg, prev, now=None):
    """Start a read child now? Pending setup, or a sign-in request the owner was told about: every minute (for at
    most SIGNIN_POLL after the telling - ADR B4). Otherwise only while the API fails (fetch.failing) and the stored
    figure is older than fetch_seconds, or another account's: at most every 5 minutes, across every process."""
    now = now or time.time()
    st = load_state(sdir)
    if not st or off(sdir):
        return False
    fast = _fast(st, now)
    if not fast:
        if not os.path.exists(os.path.join(sdir, "fetch.failing")):
            return False
        ts = prev.get("ts") if isinstance(prev, dict) else None
        if (isinstance(ts, (int, float)) and now - ts / 1000.0 < cfg.get("fetch_seconds", 150)
                and not other_account(prev)):
            return False
    lock = os.path.join(sdir, DECIDE_LOCK)
    if not _excl(lock, DECIDE_STALE, now):
        return False
    try:
        r = _age(os.path.join(sdir, RUN_LOCK), now)
        if r is not None and r < RUN_STALE:
            return False
        c = _age(os.path.join(sdir, CLAIM), now)
        if c is not None and c < (PENDING_SPACING if fast else SPACING):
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
    """From the watcher loop: finish a pending setup or a told sign-in request, and the keep-alive - one reload every
    25-35 minutes (owner) for EVERY reader, the one due first, one per tick (ADR Design 5, N7). One per machine: the
    choice and the provisional `next_reload` are written under the map lock before the child starts."""
    try:
        now = now or time.time()
        if off(sdir):
            return None
        cur = current_key()
        st = load_state(sdir, cur) if cur else None
        if st and _fast(st, now):
            return "read" if maybe_start(sdir, cfg, read_json_safe(cfg), usage_py) else None

        def choose(m):
            best = None
            for k, r in m["readers"].items():
                if not isinstance(r, dict) or r.get("pending") or isinstance(r.get("signin"), dict):
                    continue
                nr = r.get("next_reload")
                if isinstance(nr, (int, float)) and now < nr:
                    continue
                if best is None or (nr or 0) < (m["readers"][best].get("next_reload") or 0):
                    best = k
            if best:
                m["readers"][best]["next_reload"] = now + FOCUS_RETRY      # provisional; the child sets the real one
                m["reload_key"] = best
            return best
        ok, key = update_readers(sdir, choose, cur, wait=0)
        if not (ok and key):
            return None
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


def pick_port(st=None, skip=()):
    """The stored number first; else the lowest M number NEVER used (ADR R2-B2): no registry entry (a closed one
    is a place the user signed in to something), no profiles/<n> folder, nothing listening, no other reader's."""
    if st and isinstance(st.get("port"), int):
        return st["port"]
    reg = (_read_json(registry_path()) or {}).get("entries") or {}
    lo, hi = m_range()
    for p in range(lo, hi + 1):
        if p in skip or str(p) in reg or os.path.exists(os.path.join(browser_home(), "browsers", "profiles", str(p))):
            continue
        if not _listening(p):
            return p
    return None


def _browser_tool(args, runner=None, timeout=120):
    """browser.cjs <args>: (rc, text)."""
    if runner:
        return runner(args)
    exe = node()
    if not exe:
        return 1, "node is missing"
    try:
        p = subprocess.run([exe, BROWSER_TOOL] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout.decode("utf-8", "replace").strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)[:120]


def _first_tab(port):
    try:
        import urllib.request
        with urllib.request.urlopen("http://127.0.0.1:%d/json/list" % port, timeout=5) as r:
            got = json.loads(r.read().decode("utf-8"))
        return next((x["id"] for x in got if x.get("type") == "page"), None)
    except Exception:
        return None


def setup(sdir, runner=None, tool_runner=None, cfg_json=None, port=None):
    """The owner said yes: the CURRENT account's reader browser. That account's own number when it has one (reopened if
    closed), else a never-used number; `port` adopts an open M browser held by the reader role (refused when another
    account's reader has it - ADR N8). It comes forward for the sign-in (O2). (rc, message)."""
    ident = identity(cfg_json)
    if not ident:
        return 1, "Claude Code's sign-in (oauthAccount) was not found; nothing set up."
    if not (node() or runner) or not chrome():
        return 1, "Node or Google Chrome is missing; the web usage source needs both. Nothing set up."
    key = _h(ident[0])
    reg = (_read_json(registry_path()) or {}).get("entries") or {}

    def alloc(m):
        rs = m["readers"]
        mine = rs.get(key) if isinstance(rs.get(key), dict) else None
        if port is not None:
            if any(k != key and isinstance(r, dict) and r.get("port") == port for k, r in rs.items()):
                return "another account's reader is M%d" % port, None
            e = reg.get(str(port)) or {}
            if not (e.get("state") == "open" and e.get("role") == ROLE):
                return "M%d is not an open browser held by %s" % (port, ROLE), None
            p = port
        elif mine:
            p = mine["port"]
        else:
            p = pick_port(None, skip={r.get("port") for r in rs.values() if isinstance(r, dict)})
            if not p:
                return "no never-used browser number is free in the M range %d-%d" % m_range(), None
        rs[key] = {"port": p, "pending": True, "set_at": time.time(), "browser_id": None, "target_id": None,
                   "next_reload": None, "bad_since": None, "last_kind": None, "signin": None}
        return None, p
    ok, got = update_readers(sdir, alloc, key)
    if not ok or not got:
        return 1, "the reader list is busy; nothing set up. Try again."
    err, p = got
    if err:
        return 1, err + "; nothing set up."
    e = reg.get(str(p)) or {}
    adopted = port is not None
    if not (e.get("state") == "open" and e.get("role") == ROLE):
        args = ["open", "--kind", "M", "--port", str(p), "--role", ROLE, "--note", NOTE]
        if any(v.get("role") == ROLE and v.get("state") == "open" and k != str(p) for k, v in reg.items()
               if isinstance(v, dict)):
            args += ["--second", SECOND_WHY]                  # rule 6: one M browser per role, unless a second (N4)
        rc, text = _browser_tool(args, tool_runner)
        if rc != 0:
            patch_state(sdir, key, {"pending": True, "last_kind": "open-failed"})
            return 1, "could not open browser M%d: %s" % (p, text.splitlines()[-1] if text else rc)
    if adopted:
        tid = _first_tab(p)                                   # already signed in: no trip to the sign-in page
    else:
        tid = call_node("signin", _inp({"port": p}, ident), runner).get("target_id")
    patch_state(sdir, key, {"target_id": tid})                # the sign-in tab becomes the reader's own tab, named
    _save_choice(sdir, "yes")
    _log(sdir, "WEB setup: browser M%d %s" % (p, "adopted" if adopted else "opened for the sign-in"))
    if adopted:
        return 0, ("Browser M%d is now the usage browser of the account Claude Code uses. Within a few minutes "
                   "dispatch-guard checks the account and starts reading." % p)
    return 0, ("Browser M%d is open on claude.ai's sign-in page. Sign in there with the SAME account Claude Code "
               "uses. Nothing else is needed: within a few minutes dispatch-guard checks the account, minimizes the "
               "window and starts reading. Keep that browser open; to stop for good, sign out of claude.ai in it "
               "and run: bash ~/.claude/dispatch-guard/run.sh web_usage.py --never" % p)


def working(st, now):
    """A reader that exists and has not been silent on closed/taken/replaced for BAD_AFTER."""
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


NEW_ACCOUNT = ("Claude Code is now signed in to an account that has no usage browser yet. Open a new numbered browser "
               "for it and sign in there? This is an additional browser; the others stay open, signed in and "
               "minimized. ")


def should_ask(sdir, record_ts, now=None, record_other=False):
    """Why not to ask, or None to ask. `record_ts` = the stored figure's ts (ms) or None; `record_other` = that figure
    is another account's, so it is no figure for this one (ADR N11)."""
    now = now or time.time()
    if off(sdir):
        return "off"
    c = choice(sdir)
    if c and c.get("choice") == "never":
        return "never"
    if c and c.get("choice") == "later" and now - float(c.get("at") or 0) < LATER:
        return "later"
    st = load_state(sdir)
    if st and (st.get("pending") or signin_open(st) or working(st, now)):
        return "set-up"
    if not os.path.exists(os.path.join(sdir, "fetch.failing")):
        return "api-ok"
    after = settings(sdir)[1] * 60
    if isinstance(record_ts, (int, float)) and now - record_ts / 1000.0 < after and not record_other:
        return "recent"
    if not node() or not chrome():
        return "no-node"
    asked = _read_json(os.path.join(sdir, ASKED))
    if isinstance(asked, dict) and now - float(asked.get("at") or 0) < LATER:
        return "asked"                                   # no answer = Not now
    return None


def failing_since(sdir):
    """When the API's present run of failures began, or None while it answers."""
    try:
        return os.path.getmtime(os.path.join(sdir, "fetch.failing"))
    except OSError:
        return None


def note_forced(sdir, ok):
    """`usage.py --fetch-now --force` just ran, for the account Claude Code uses now."""
    _write_json(os.path.join(sdir, FORCED), {"key": current_key(), "ok": bool(ok), "at": time.time()})


def forced_failed(sdir):
    """A forced read failed for THIS account in this run of failures: only then is a browser the next step (owner
    2026-12-26: 「只有在 usage.py --fetch-now --force 後還是讀不到，被 block，才要開瀏覽器」)."""
    since, f = failing_since(sdir), _read_json(os.path.join(sdir, FORCED))
    return bool(since is not None and isinstance(f, dict) and f.get("ok") is False and f.get("key") == current_key()
                and float(f.get("at") or 0) >= since - 2)        # 2 s: a disk that keeps coarse file times


def force_notice(sdir, seen_path, record_ts, now=None, record_other=False):
    """(context, log line) instead of a browser question or sign-in request, while no forced read has failed (0.99.1).

    Measured on the Mac 2026-12-22 21:13 and 2026-12-24 16:02: the first read after a sign-in change got a 403, and one
    to two minutes later the owner was asked for a browser. The refusal and its waiting time belonged to the old account."""
    if off(sdir) or failing_since(sdir) is None or forced_failed(sdir):
        return "", ""
    st = load_state(sdir)
    signin = signin_open(st) and st["signin"].get("told") is None
    if not signin and (os.path.exists(seen_path) or should_ask(sdir, record_ts, now, record_other) is not None):
        return "", ""
    return (" dispatch-guard: Claude's usage cannot be read now. BEFORE the owner's request, run this ONCE: "
            "`bash ~/.claude/dispatch-guard/run.sh usage.py --fetch-now --force` - after a sign-in change the old account's "
            "refusal and waiting time are still in force, and this reads the new account at once. No `fetch FAILED` in its "
            "output: usage is readable, act on its last line. `fetch FAILED`: go on with the request; the question about a "
            "usage browser then comes by itself at the owner's next prompt. Do not open a browser or use Playwright to look "
            "up usage, and do not ask the owner about one now."), "USAGE-FORCE-FIRST"


def prompt_notice(sdir, sid, seen_path, record_ts, now=None, record_other=False):
    """(context, screen, log line) at an owner's prompt the gate already judged countable."""
    now = now or time.time()
    if not sid or os.path.exists(seen_path):
        return "", "", ""
    why = should_ask(sdir, record_ts, now, record_other)
    try:
        os.makedirs(os.path.dirname(seen_path), exist_ok=True)
        with open(seen_path, "w", encoding="utf-8") as f:
            f.write(why or "asked")
    except OSError:
        pass
    if why:
        return "", "", ""
    _write_json(os.path.join(sdir, ASKED), {"sid": sid, "at": now})
    others = bool(readers(sdir))           # some account already has a browser: this one is an additional one
    q = (NEW_ACCOUNT if others else "") + QUESTION
    run_sh = "bash ~/.claude/dispatch-guard/run.sh web_usage.py"
    ctx = (" dispatch-guard: ASK THE OWNER NOW, BEFORE doing their request - with AskUserQuestion, in the owner's "
           "language, plain words - whether to set up the web usage source%s; then do the request. Why: the usage "
           "server has refused this machine for a while, so the usage line and the brake run on an old figure. The "
           "question, with its exposure, to put in full (translated): \"%s\" Answers: Yes -> run `%s --setup` and "
           "pass its message on (a browser opens for the owner to sign in). Not now -> `%s --later` (asked again in "
           "a day). Never -> `%s --never`. No answer counts as Not now." % (
               " for the account Claude Code now uses" if others else "", q, run_sh, run_sh, run_sh))
    if others:
        screen = ("dispatch-guard: Claude Code 現在用的帳號還沒有讀用量的瀏覽器。要不要替它另外開一個編號的瀏覽器讓你登入？助理現在會問你。\n"
                  "dispatch-guard: the account Claude Code now uses has no usage browser yet. Open another numbered "
                  "browser for it? The agent asks you now.")
    else:
        screen = ("dispatch-guard: 用量伺服器拒絕查詢已經一陣子了。要不要改用一個你登入 claude.ai 的瀏覽器代為讀取用量？助理現在會問你。\n"
                  "dispatch-guard: the usage server has refused this machine for a while. Read usage through a browser "
                  "you sign in to claude.ai? The agent asks you now.")
    return ctx, screen, "WEB-USAGE-ASKED sid=%s" % sid[:8]


def signin_notice(sdir, now=None, spawn=None):
    """(context, screen, log line): the current account's browser needs the owner to sign in (ADR Design 4). Said
    once per request; at the same moment that browser is restored and, on macOS, brought to the front (owner, answer
    6). No email and no account id anywhere (ADR B1)."""
    now = now or time.time()
    key = current_key()
    st = load_state(sdir, key) if key else None
    if not (st and signin_open(st)) or st["signin"].get("told") is not None:
        return "", "", ""
    port = st["port"]

    def mark(m):
        r = m["readers"].get(key)
        if isinstance(r, dict) and isinstance(r.get("signin"), dict) and r["signin"].get("told") is None:
            r["signin"]["told"] = now
            return True
        return False
    ok, got = update_readers(sdir, mark, key, wait=2.0)
    if not ok:
        _log(sdir, "WEB sign-in request M%d: could not mark it told (the reader list was busy)" % port)
    elif not got:
        return "", "", ""                                    # another prompt told it a moment ago
    try:
        (spawn or _spawn_show)(sdir, port)
    except Exception:
        pass
    # Only macOS brings the window to the front (show(): osascript); elsewhere it is restored, maybe behind others
    # (WIN review of 0.95.1) - so the owner is never told it is in front when it may not be.
    mac = sys.platform == "darwin"
    front_en = " and brought to the front" if mac else " (it may be behind other windows)"
    front_zh = "已經把它叫到前面，" if mac else "已經把它的視窗還原（可能在其他視窗後面），"
    front_screen = "It is in front now" if mac else "Its window is restored (maybe behind others)"
    ctx = (" dispatch-guard: TELL THE OWNER NOW, BEFORE doing their request, in their language and plain words: the "
           "usage browser M%d is signed in to another account or organization than Claude Code, or is signed out, so "
           "usage cannot be read from it. It has just been restored%s. Ask them to sign in "
           "there with the account they use in Claude Code; nothing else is needed - it minimizes itself once a read "
           "succeeds. Then do the request." % (port, front_en))
    screen = ("dispatch-guard: 讀用量的瀏覽器 M%d 登入的不是 Claude Code 現在用的帳號（或已登出）。%s請在那裡用你 Claude Code 的帳號登入。\n"
              "dispatch-guard: usage browser M%d is not signed in to the account Claude Code uses. %s: "
              "sign in there with your Claude Code account." % (port, front_zh, port, front_screen))
    return ctx, screen, "WEB-SIGNIN-ASKED M%d" % port


def _spawn_show(sdir, port):
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "cwd": sdir}
    if os.name == "nt":
        kw["creationflags"] = (getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                               | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200))
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, os.path.join(HERE, "web_usage.py"), "--show", str(port), "--dir", sdir], **kw)


def _listener_pid(port):
    try:
        p = subprocess.run(["lsof", "-nP", "-iTCP:%d" % port, "-sTCP:LISTEN", "-t"], stdout=subprocess.PIPE,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=10)
        pids = [int(x) for x in p.stdout.decode("ascii", "replace").split() if x.isdigit()]
        return pids[0] if pids else None
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def show(sdir, port, tool_runner=None, raiser=None):
    """`web_usage.py --show <port>`: restore that browser (normal size) and, on macOS, bring it to the front - ONLY
    for a sign-in request (owner answer 6; skills/browser rule 8's exception). A refused raise is logged, not hidden."""
    rc, text = _browser_tool(["restore", str(port), "--role", ROLE], tool_runner)
    err = None if rc == 0 else "restore: %s" % (text.splitlines()[-1][:80] if text else rc)
    raised = None
    if sys.platform == "darwin" or raiser:
        try:
            raised = (raiser or _raise_mac)(port)
        except Exception as exc:
            raised = str(exc)[:80] or "error"
    msg = "WEB show M%d" % port
    if err:
        msg += " %s" % err
    if raised:
        msg += " raise-failed: %s" % raised
    _log(sdir, msg)
    return msg


def _raise_mac(port):
    """None when the browser listening on `port` is now the front app; else why not. 10 s at most (ADR R2-N5)."""
    pid = _listener_pid(port)
    if not pid:
        return "no process listens on the port"
    try:
        p = subprocess.run(["osascript", "-e", "tell application \"System Events\" to set frontmost of (first "
                            "process whose unix id is %d) to true" % pid], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, timeout=10)
    except subprocess.TimeoutExpired:
        return "timeout (a permission dialog?)"
    except OSError as exc:
        return str(exc)[:80]
    if p.returncode != 0:
        return (p.stderr.decode("utf-8", "replace").strip().splitlines() or ["rc %d" % p.returncode])[-1][:80]
    return None


# --------------------------------------------------------------------------- command line

def status(sdir, now=None):
    now = now or time.time()
    c = choice(sdir)
    lines = ["web usage: %s" % ("off" if off(sdir) else "ask")]
    lines.append("answer: %s" % ("none" if not c else "%s at %s" % (
        c["choice"], time.strftime("%Y-%m-%d %H:%M", time.localtime(float(c.get("at") or 0))))))
    cur = current_key()
    rs = readers(sdir, cur)
    for k, st in sorted(rs.items(), key=lambda kv: (kv[1] or {}).get("port") or 0):
        if not isinstance(st, dict):
            continue
        nr = st.get("next_reload")
        s = st.get("signin")
        lines.append("reader: M%d (%s account)%s%s, last outcome %s, next reload %s" % (
            st.get("port") or 0, "current" if k == cur else "other",
            " (waiting for the sign-in)" if st.get("pending") else "",
            " (sign-in requested%s)" % (", owner told" if isinstance(s, dict) and s.get("told") else "")
            if isinstance(s, dict) else "",
            st.get("last_kind") or "-",
            time.strftime("%H:%M", time.localtime(nr)) if isinstance(nr, (int, float)) else "-"))
    if not rs:
        lines.append("reader: none")
    elif cur not in rs:
        lines.append("the account Claude Code uses now has no usage browser")
    return "\n".join(lines)


def main(av):
    sys.path.insert(0, HERE)
    import usage
    sdir = usage.state_dir(av)
    if "--show" in av:
        try:
            port = int(av[av.index("--show") + 1])
        except (IndexError, ValueError):
            print("usage: web_usage.py --show <port>")
            return 2
        print(show(sdir, port))
        return 0
    if "--setup" in av:
        port = None
        if "--port" in av:
            try:
                port = int(av[av.index("--port") + 1])
            except (IndexError, ValueError):
                print("usage: web_usage.py --setup [--port <n>]")
                return 2
        rc, msg = setup(sdir, port=port)
    elif "--later" in av:
        _save_choice(sdir, "later")
        rc, msg = 0, "recorded: not now. Asked again in a day at the earliest."
    elif "--never" in av:
        _save_choice(sdir, "never")
        rc, msg = 0, ("recorded: never. Not asked again on this machine. The reader browsers already set up stay open "
                      "until you close them; sign out of claude.ai in them to end their sign-in.")
        for f in (READERS, STATE):
            try:
                os.remove(os.path.join(sdir, f))
            except OSError:
                pass
    else:
        rc, msg = 0, status(sdir)
    print(msg)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
