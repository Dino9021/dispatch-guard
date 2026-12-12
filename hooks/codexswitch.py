#!/usr/bin/env python3
"""CodexSwitch: one CODEX_HOME folder per Codex account, selected per call.

Part of dispatch-guard since 0.91.0 (ADR Memory/tasks/20261212-150800-codexswitch-into-plugin/); run it through the
version-free launcher: `bash ~/.claude/dispatch-guard/run.sh codexswitch.py <command>` (Windows: `run.cmd`).
The agents' rules: skills/codexswitch/SKILL.md. Formerly its own repository (CodexSwitch, head a656dba).

With no arguments in a terminal: interactive menu.

Subcommands:
  register NAME [NAME ...]   owner only (needs a terminal): browser login per account
  list                       show accounts and the literal CODEX_HOME prefix to paste
  path NAME|ID               print the account's CODEX_HOME folder
  remove NAME|ID             owner only (needs a terminal): delete an account and its saved login
  run NAME|ID -- CMD ...     run CMD with CODEX_HOME set for that call only
  quota [--json] [--max-age SEC] [--refresh]
                             remaining quota of every account, most remaining first (cached)

Never prints or copies auth.json content. Accounts live outside the repo
(default ~/.codex-acct, override with CODEXSWITCH_ROOT).
"""
import base64
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def root():
    return os.path.realpath(os.path.expanduser(os.environ.get("CODEXSWITCH_ROOT", "~/.codex-acct")))


def reg_path():
    return os.path.join(root(), "registry.json")


def load():
    try:
        with open(reg_path(), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"next_id": 1, "accounts": []}


def save(reg):
    os.makedirs(root(), mode=0o700, exist_ok=True)
    tmp = reg_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, reg_path())


def find(reg, key):
    for a in reg["accounts"]:
        if a["name"] == key or str(a["id"]) == key:
            return a
    return None


def need_account(key):
    a = find(load(), key)
    if a is None:
        sys.exit("error: no account named or numbered %r (try: list)" % key)
    if not os.path.isfile(os.path.join(a["dir"], "auth.json")):
        sys.exit("error: account %r has no auth.json (not logged in); owner must re-register" % a["name"])
    return a


WIN_SECTION_RE = re.compile(r"^\s*\[windows\]\s*$", re.M)
WIN_SANDBOX_RE = re.compile(r"^\s*\[windows\]\s*$(.*?)(?=^\s*\[|\Z)", re.M | re.S)


def default_windows_sandbox():
    """The `[windows] sandbox` value of the default ~/.codex/config.toml, or "elevated"."""
    try:
        with open(os.path.join(os.path.expanduser("~"), ".codex", "config.toml"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return "elevated"
    m = WIN_SANDBOX_RE.search(text)
    if m:
        v = re.search(r'^\s*sandbox\s*=\s*"([A-Za-z_-]+)"\s*$', m.group(1), re.M)
        if v:
            return v.group(1)
    return "elevated"


def ensure_windows_sandbox(home):
    """Windows only: give an account home a `[windows] sandbox` setting when it has none.

    Measured 2026-12-11 (codex-cli 0.172.0, Windows Server 2022): an account home with no
    config.toml runs with "Windows sandbox selection: disabled", and with approval `never` Codex
    then refuses EVERY command ("rejected: blocked by policy") - yet exits 0 and writes a
    confident reply that read nothing. The default ~/.codex/config.toml had
    `[windows] sandbox = "elevated"`; the same value in the account home fixes it.
    A home whose config.toml already has a [windows] section is left alone. Returns True when
    it wrote.
    """
    if os.name != "nt" or not os.path.isdir(home):
        return False
    cfg = os.path.join(home, "config.toml")
    try:
        with open(cfg, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    except OSError:
        return False
    if WIN_SECTION_RE.search(text):
        return False
    add = '[windows]\nsandbox = "%s"\n' % default_windows_sandbox()
    if text and not text.endswith("\n"):
        add = "\n" + add
    if text:
        add = "\n" + add
    try:
        with open(cfg, "a", encoding="utf-8") as f:
            f.write(add)
    except OSError:
        return False
    sys.stderr.write("note: wrote [windows] sandbox to %s (Codex refuses every command without it)\n" % cfg)
    return True


def codex_bin():
    """codex.path, PATH, then the newest VS Code extension - dispatch-guard's one resolver (0.91.0, review N7)."""
    c = shutil.which("codex")
    if not c:
        try:
            import codex_usage
            sdir = os.environ.get("CLAUDE_DISPATCH_DIR") or os.path.join(
                os.path.expanduser("~"), ".claude", "dispatch-guard")
            c = codex_usage.locate(codex_usage.codex_config(sdir))
        except Exception:
            c = None
    if not c:
        sys.exit("error: codex not found (not on PATH, not in a VS Code extension)")
    return c


def registered_accounts():
    """How many accounts the registry lists; 0 when it is missing or unreadable. For the gate (ADR D4, M2)."""
    try:
        with open(reg_path(), encoding="utf-8") as f:
            reg = json.load(f)
        acc = reg.get("accounts") if isinstance(reg, dict) else None
        return len([a for a in acc if isinstance(a, dict)]) if isinstance(acc, list) else 0
    except (OSError, ValueError):
        return 0


def identity(auth_path):
    """Hash of (user id, workspace id) inside auth.json (None if unreadable). Never prints tokens."""
    try:
        with open(auth_path, encoding="utf-8") as f:
            idt = json.load(f)["tokens"]["id_token"]
        pl = json.loads(base64.urlsafe_b64decode(idt.split(".")[1] + "=="))
        auth = pl.get("https://api.openai.com/auth", {})
        uid = auth.get("chatgpt_user_id") or pl.get("sub")
        with open(auth_path, encoding="utf-8") as f:
            acct = json.load(f)["tokens"].get("account_id") or auth.get("chatgpt_account_id") or ""
        # one person can belong to several workspaces, each with its own quota: user AND workspace
        return hashlib.sha256((uid + "|" + acct).encode()).hexdigest() if uid else None
    except (OSError, ValueError, KeyError, IndexError, AttributeError, TypeError):
        return None


def same_login_as(auth_path, skip_name=None):
    """Names of already-known logins (registered accounts + default ~/.codex) with the same user AND workspace."""
    me = identity(auth_path)
    if me is None:
        return []
    hits = []
    for a in load()["accounts"]:
        if a["name"] != skip_name and identity(os.path.join(a["dir"], "auth.json")) == me:
            hits.append(a["name"])
    if identity(os.path.expanduser("~/.codex/auth.json")) == me:
        hits.append("(default ~/.codex)")
    return hits


BROWSERS = ["Google Chrome", "Safari", "Firefox", "Microsoft Edge", "Brave Browser",
            "Arc", "Vivaldi", "Opera"]
URL_RE = re.compile(r"https://\S+")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def running_browsers():
    """Known browsers that are currently running (macOS)."""
    try:
        out = subprocess.run(["osascript", "-e",
                              'tell application "System Events" to get name of every process whose background only is false'],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    names = [n.strip() for n in out.split(",")]
    return [b for b in BROWSERS if b in names]


def login_open(codex, env, browser, device):
    """Run codex login (standard or --device-auth) and open its URL in `browser`.
    Standard flow: codex also opens the system default browser itself (unavoidable)."""
    args = [codex, "login"] + (["--device-auth"] if device else [])
    p = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    opened = False
    for line in p.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        m = URL_RE.search(ANSI_RE.sub("", line))
        if m and not opened and "auth.openai.com" in m.group(0):
            opened = True
            subprocess.run(["open", "-a", browser, m.group(0).rstrip(".,)")])
    return p.wait()


def register_one(name, codex, login=None, overwrite=False):
    """Log in one account. Returns (ok, message). Owner's terminal only.
    login=None: plain `codex login` (codex opens the system default browser).
    login=(APP, device): URL also opened in APP; device=True uses the device-code flow."""
    reg = load()
    if not NAME_RE.match(name) or name.isdigit():
        return False, "name must be letters/digits/_/- and not all digits"
    old_acct = find(reg, name)
    d = os.path.join(root(), name)
    if (old_acct or os.path.exists(d)) and not overwrite:
        return False, "already exists: %s" % d
    if os.path.realpath(d) != d or os.path.dirname(d) != root():
        return False, "refusing unexpected folder path: %s" % d
    if os.path.lexists(d):
        shutil.rmtree(d)
    os.makedirs(root(), mode=0o700, exist_ok=True)
    os.mkdir(d, 0o700)
    env = dict(os.environ, CODEX_HOME=d)
    print("\n== %s: complete the browser login for THIS account ==" % name)
    try:
        rc = login_open(codex, env, login[0], login[1]) if login else subprocess.call([codex, "login"], env=env)
        st = subprocess.run([codex, "login", "status"], env=env, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True)
    except KeyboardInterrupt:
        shutil.rmtree(d, ignore_errors=True)
        if old_acct:
            reg["accounts"] = [a for a in reg["accounts"] if a["name"] != name]
            save(reg)
        return False, "cancelled; folder removed"
    if rc == 0 and st.returncode == 0 and os.path.isfile(os.path.join(d, "auth.json")):
        os.chmod(os.path.join(d, "auth.json"), 0o600)
        dup = same_login_as(os.path.join(d, "auth.json"), skip_name=name)
        if dup:
            print("\nWARNING: this login is the SAME user and workspace as: %s" % ", ".join(dup))
            print("It is probably the wrong browser session/account (same quota, no point registering twice).")
            if (ask("Keep it anyway? [y/N]: ") or "n").lower() != "y":
                shutil.rmtree(d, ignore_errors=True)
                if old_acct:
                    reg = load()
                    reg["accounts"] = [a for a in reg["accounts"] if a["name"] != name]
                    save(reg)
                return False, "discarded: duplicate of %s" % ", ".join(dup)
        reg = load()
        if old_acct:
            new_id = old_acct["id"]
            reg["accounts"] = [a for a in reg["accounts"] if a["name"] != name]
        else:
            new_id = reg["next_id"]
            reg["next_id"] += 1
        reg["accounts"].append({"id": new_id, "name": name, "dir": d,
                                "created": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        reg["accounts"].sort(key=lambda a: a["id"])
        save(reg)
        ensure_windows_sandbox(d)
        return True, "saved as number %s" % new_id
    shutil.rmtree(d, ignore_errors=True)
    if old_acct:
        reg["accounts"] = [a for a in reg["accounts"] if a["name"] != name]
        save(reg)
    return False, "login failed or not verified (login rc=%s, status rc=%s)" % (rc, st.returncode)


def need_tty():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("error: this needs an interactive terminal; login must be done by the owner, not an agent")


def cmd_register(names):
    if not names:
        sys.exit("usage: register NAME [NAME ...]")
    need_tty()
    codex = codex_bin()
    ok, bad = [], []
    for name in names:
        good, msg = register_one(name, codex)
        (ok if good else bad).append(name if good else (name, msg))
    print("\nregistered: %s" % (", ".join(ok) or "-"))
    for n, why in bad:
        print("failed: %s: %s" % (n, why))
    sys.exit(1 if bad else 0)


def ask(prompt):
    try:
        return input(prompt).strip()
    except EOFError:
        print()
        return None


def pick_running(run, what):
    for i, b in enumerate(run, 1):
        print("  %d) %s" % (i, b))
    while True:
        c = ask("%s [1]: " % what) or "1"
        if c.isdigit() and 1 <= int(c) <= len(run):
            return run[int(c) - 1]
        print("  unknown choice.")


def choose_browser():
    """Ask how to log in. Returns None (plain codex login) or (browser app, device flag)."""
    run = running_browsers()
    print("How should the login page be opened?")
    if run:
        print("  1) Standard login, page opened in a browser you pick (recommended; codex also")
        print("     pops a tab in the system default browser, just ignore/close that one)")
        print("  2) Device-code login in a browser you pick (you type a code; no extra tab;")
        print("     the account must allow device-code login)")
    print("  d) Plain codex login, system default browser only (may be Safari)")
    while True:
        c = (ask("Choose [%s]: " % ("1" if run else "d")) or ("1" if run else "d")).lower()
        if c == "d":
            return None
        if run and c in ("1", "2"):
            return pick_running(run, "Which browser"), c == "2"
        print("  unknown choice.")


def menu_register():
    codex = codex_bin()
    while True:
        name = ask("Account label (letters/digits/_/-, your own way to recognise it; empty = back): ")
        if not name:
            return
        if not NAME_RE.match(name) or name.isdigit():
            print("  invalid label, try another.")
            continue
        overwrite = False
        d = os.path.join(root(), name)
        if find(load(), name) or os.path.lexists(d):
            kind = "a registered account" if find(load(), name) else "a leftover folder (not registered)"
            print("  %r already exists as %s: %s" % (name, kind, d))
            if (ask("  Overwrite it (its saved login is deleted and you log in again)? [y/N]: ") or "n").lower() != "y":
                continue
            overwrite = True
        if (ask("Open the browser to log in account %r now? [Y/n]: " % name) or "y").lower() != "y":
            continue
        browser = choose_browser()
        good, msg = register_one(name, codex, browser, overwrite)
        print(("OK: " if good else "FAILED: ") + msg)
        if (ask("Register another account? [y/N]: ") or "n").lower() != "y":
            return


def remove_account(a):
    """Delete the registry entry, the account folder (its saved login) and the quota cache entry."""
    d = a["dir"]
    if os.path.dirname(d) != root() or os.path.realpath(d) != d or os.path.basename(d) != a["name"]:
        return False, "refusing to delete unexpected folder path: %s" % d
    if os.path.islink(d):
        return False, "refusing to delete a symlink: %s" % d
    if os.path.lexists(d):
        shutil.rmtree(d)
    reg = load()
    reg["accounts"] = [x for x in reg["accounts"] if x["name"] != a["name"]]
    save(reg)
    q = load_quota()
    if q.pop(a["name"], None) is not None:
        save_quota(q)
    return True, "deleted %s (number %s is not reused)" % (a["name"], a["id"])


def menu_delete():
    while True:
        if not load()["accounts"]:
            print("no accounts registered")
            return
        cmd_list()
        k = ask("Account to DELETE, name or number (empty = back): ")
        if not k:
            return
        a = find(load(), k)
        if not a:
            print("  no such account.")
            continue
        print("This deletes account %r: its saved login (auth.json) and folder %s." % (a["name"], a["dir"]))
        print("It cannot be undone; to use the account again you must register and log in again.")
        if ask("Type the account name %r to confirm (anything else cancels): " % a["name"]) != a["name"]:
            print("  cancelled.")
            continue
        good, msg = remove_account(a)
        print(("OK: " if good else "FAILED: ") + msg)


def cmd_remove(key):
    need_tty()
    a = find(load(), key)
    if not a:
        sys.exit("error: no account named or numbered %r (try: list)" % key)
    if ask("Delete account %r and its saved login? Type its name to confirm: " % a["name"]) != a["name"]:
        sys.exit("cancelled")
    good, msg = remove_account(a)
    print(("OK: " if good else "FAILED: ") + msg)
    sys.exit(0 if good else 1)


def menu():
    need_tty()
    while True:
        print("\n=== CodexSwitch ===")
        print("1) Register Account")
        print("2) List accounts (with quota)")
        print("3) Show CODEX_HOME for an account")
        print("4) Delete Account")
        print("0) Quit")
        c = ask("Choose: ")
        if c in (None, "0", "q"):
            return
        if c == "1":
            menu_register()
        elif c == "2":
            print("Checking quota (cached up to %d s; accounts older than that are measured now)..." % QUOTA_TTL)
            cmd_quota([])
        elif c == "3":
            cmd_list()
            k = ask("Account name or number (empty = back): ")
            if k:
                a = find(load(), k)
                print(("CODEX_HOME=" + a["dir"]) if a else "  no such account.")
        elif c == "4":
            menu_delete()
        else:
            print("  unknown choice.")


# ----------------------------------------------------------------------- quota
# Same three app-server calls dispatch-guard uses (initialize, initialized,
# account/rateLimits/read): no model call, no quota spent, token never leaves the machine.
# No official polling interval is documented; defaults follow dispatch-guard
# (fresh for 60 s when OK) but are more conservative: 300 s, never below 60 s per account.
QUOTA_TTL = 300
QUOTA_MIN_GAP = 60
PROBE_DEADLINE = 20


def quota_path():
    return os.path.join(root(), "quota.json")


def load_quota():
    try:
        with open(quota_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_quota(q):
    tmp = quota_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False, indent=2)
    os.replace(tmp, quota_path())


def probe_home(codex, home):
    """Return {'ok': True, 'five_used', 'five_reset', 'week_used', 'week_reset', 'plan'} or {'ok': False, 'error'}."""
    p = subprocess.Popen([codex, "app-server"], env=dict(os.environ, CODEX_HOME=home), stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
    q = queue.Queue()

    def reader():
        for line in p.stdout:
            q.put(line)
        q.put(None)

    threading.Thread(target=reader, daemon=True).start()
    end = time.time() + PROBE_DEADLINE

    def send(o):
        p.stdin.write((json.dumps(o) + "\n").encode())
        p.stdin.flush()

    def wait(i):
        while True:
            try:
                line = q.get(timeout=max(0.1, end - time.time()))
            except queue.Empty:
                return None
            if line is None:
                return None
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if isinstance(m, dict) and m.get("id") == i and "method" not in m:
                return m
    try:
        send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codexswitch", "version": "0"}}})
        if wait(1) is None:
            return {"ok": False, "error": "no reply to initialize"}
        send({"method": "initialized"})
        send({"id": 2, "method": "account/rateLimits/read"})
        m = wait(2)
        if m is None:
            return {"ok": False, "error": "no reply to rateLimits/read"}
        if m.get("error"):
            e = m["error"]
            text = ("%s (code %s)" % (e.get("message"), e.get("code"))) if isinstance(e, dict) else str(e)
            return {"ok": False, "error": text[:600]}
        rl = m["result"]["rateLimits"]
        pr, se = rl.get("primary") or {}, rl.get("secondary") or {}
        return {"ok": True, "five_used": pr.get("usedPercent"), "five_reset": pr.get("resetsAt"),
                "week_used": se.get("usedPercent"), "week_reset": se.get("resetsAt"),
                "plan": rl.get("planType"), "reached": rl.get("rateLimitReachedType")}
    except (KeyError, TypeError, OSError) as e:
        return {"ok": False, "error": "unexpected reply (%s)" % e.__class__.__name__}
    finally:
        try:
            p.kill()
            p.wait(2)
        except Exception:
            pass


def take_lock(path, stale=90):
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(path) > stale:
                    os.unlink(path)
                    continue
            except OSError:
                pass
            time.sleep(0.5)
    return False


def gather_quota(max_age, force):
    """Return (rows, source_note). Probes only accounts whose cache entry is older than max_age."""
    accounts = load()["accounts"]
    # Windows: every home gets the sandbox setting Codex needs to run commands at all (cheap,
    # idempotent; agents call `quota` before every Codex call, so existing homes are repaired).
    for a in accounts:
        ensure_windows_sandbox(a["dir"])
    now = time.time()
    cache = load_quota()

    def stale(a):
        e = cache.get(a["name"])
        if not e:
            return True
        age = now - e.get("fetched_at", 0)
        if age < QUOTA_MIN_GAP:
            return False
        return force or age >= max_age

    todo = [a for a in accounts if stale(a)]
    note = "from cache"
    if todo:
        lock = quota_path() + ".lock"
        got = take_lock(lock)
        try:
            cache = load_quota()  # another process may have refreshed meanwhile
            now = time.time()
            todo = [a for a in accounts if stale(a)] if got else []
            codex = codex_bin() if todo else None
            for a in todo:
                if not os.path.isfile(os.path.join(a["dir"], "auth.json")):
                    r = {"ok": False, "error": "not logged in"}
                else:
                    r = probe_home(codex, a["dir"])
                r["fetched_at"] = int(time.time())
                cache[a["name"]] = r
            if todo:
                cache = {k: v for k, v in cache.items() if any(a["name"] == k for a in accounts)}
                save_quota(cache)
                note = "probed now: %s" % ", ".join(a["name"] for a in todo)
        finally:
            if got:
                try:
                    os.unlink(lock)
                except OSError:
                    pass
    rows = []
    for a in accounts:
        e = cache.get(a["name"], {"ok": False, "error": "no data"})
        row = {"id": a["id"], "name": a["name"], "codex_home": a["dir"], "ok": bool(e.get("ok")),
               "age_s": int(time.time() - e.get("fetched_at", 0))}
        if e.get("ok") and e.get("five_used") is not None and e.get("week_used") is not None:
            row.update({"five_left": 100 - e["five_used"], "five_reset": e.get("five_reset"),
                        "week_left": 100 - e["week_used"], "week_reset": e.get("week_reset"),
                        "plan": e.get("plan")})
            row["usable_left"] = min(row["five_left"], row["week_left"])
        else:
            row["ok"] = False
            row["error"] = e.get("error", "no usable data")
        rows.append(row)
    rows.sort(key=lambda r: (r["ok"], r.get("usable_left", -1), r.get("week_left", -1), r.get("five_left", -1)),
              reverse=True)
    return rows, note


def fmt_t(ts):
    return time.strftime("%m-%d %H:%M", time.localtime(ts)) if ts else "-"


def cmd_quota(args):
    max_age, force, as_json = QUOTA_TTL, False, False
    i = 0
    while i < len(args):
        if args[i] == "--json":
            as_json = True
        elif args[i] == "--refresh":
            force = True
        elif args[i] == "--max-age" and i + 1 < len(args) and args[i + 1].isdigit():
            max_age = max(QUOTA_MIN_GAP, int(args[i + 1]))
            i += 1
        else:
            sys.exit("usage: quota [--json] [--max-age SEC] [--refresh]")
        i += 1
    rows, note = gather_quota(max_age, force)
    if as_json:
        print(json.dumps({"source": note, "max_age_s": max_age, "accounts": rows}, ensure_ascii=False, indent=2))
        return
    print("quota (%s; cache max-age %ds, ordered by min(5h left, 7d left), most first)" % (note, max_age))
    if not rows:
        print("no accounts registered")
    for n, r in enumerate(rows, 1):
        if r["ok"]:
            print("%d. [%s] %s  5h left %d%% (resets %s)  7d left %d%% (resets %s)  age %ds\n   CODEX_HOME=%s" % (
                n, r["id"], r["name"], r["five_left"], fmt_t(r["five_reset"]), r["week_left"],
                fmt_t(r["week_reset"]), r["age_s"], r["codex_home"]))
        else:
            print("%d. [%s] %s  UNKNOWN: %s\n   CODEX_HOME=%s" % (n, r["id"], r["name"], r["error"], r["codex_home"]))
    print("Only reports quota; choosing an account is up to the caller. 0% left in either window = blocked until its reset.")


def cmd_list():
    reg = load()
    if not reg["accounts"]:
        print("no accounts registered")
        return
    for a in reg["accounts"]:
        li = os.path.isfile(os.path.join(a["dir"], "auth.json"))
        print("%s\t%s\t%s\tCODEX_HOME=%s" % (a["id"], a["name"], "logged-in" if li else "NOT-LOGGED-IN", a["dir"]))


def cmd_path(key):
    print(need_account(key)["dir"])


def cmd_run(key, argv):
    a = need_account(key)
    if not argv:
        sys.exit("usage: run NAME|ID -- CMD ...")
    sys.stderr.write("note: dispatch-guard cannot see the account through `run`; "
                     "prefer a literal CODEX_HOME=%s prefix\n" % a["dir"])
    env = dict(os.environ, CODEX_HOME=a["dir"])
    try:
        os.execvpe(argv[0], argv, env)
    except OSError as e:
        sys.exit("error: cannot run %r: %s" % (argv[0], e))


def main(av):
    if not av:
        if sys.stdin.isatty():
            return menu()
        print(__doc__)
        return
    if av[0] in ("-h", "--help"):
        print(__doc__)
        return
    c, rest = av[0], av[1:]
    if c == "register":
        cmd_register(rest)
    elif c == "list":
        cmd_list()
    elif c == "quota":
        cmd_quota(rest)
    elif c == "remove" and len(rest) == 1:
        cmd_remove(rest[0])
    elif c == "path" and len(rest) == 1:
        cmd_path(rest[0])
    elif c == "run" and len(rest) >= 2 and "--" in rest[1:2]:
        cmd_run(rest[0], rest[2:])
    else:
        sys.exit("usage: see --help")


if __name__ == "__main__":
    main(sys.argv[1:])
