#!/usr/bin/env python3
"""Take over a role from an earlier session on this machine, reading its transcript losslessly (0.92.0).

ADR Memory/tasks/20261216-005500-session-takeover/ (ACCEPTED). Owner 2026-12-16: after a sign-in change a session
"can't continue on your current sign-in"; a new session must take over the same role and continue with nothing lost.
Run it through the launcher: `bash ~/.claude/dispatch-guard/run.sh takeover.py <command>` (Windows: run.cmd).

  find <name|session id> [--days N] [--deep] [--config-dir DIR]   sessions that held the name, newest first
  index <session id> [--org-confirmed]                           one line per turn (prints only, nothing cached)
  show <session id> <from>[-<to>] [--full] [--sidechain] [--org-confirmed]   those turns verbatim
  tail <session id> [N] [--full] [--org-confirmed]               the last N turns (default 5) + how it ended
  org <session id>                                               same / different / unknown (no id printed)
  everyone                                                       the open sessions of this project, and roles nobody has open
  claim-name <name> [--session <this session id>]                name THIS session at its next prompt

⛔ READ-ONLY on every transcript, and the account binding (`session-owner`, `history-suppression`) is never touched:
the new session works under its own sign-in (ADR D3).
⭐ NOTHING OF THE CONVERSATION IS LEFT OUT (owner 2026-12-16: 「不洩漏個人資料 -> 這個處理請不要加，我們工作交接的時候不能遺漏這
些重要資訊」 - overrides ADR R2-2's allowlist): user and assistant text verbatim, `<system-reminder>` blocks included, every
tool call and result, queued prompts, and every attachment the session saw (system context, hook notes, peer messages).
⛔ The one exception: a value under a credential-like key (token, secret, password, api key, authorization, cookie,
credential) is printed as `<redacted>` - a security floor, never needed to continue the work. `api-request*` entries
are not printed: they are copies of the same conversation sent to the server.
"""

import glob
import json
import os
import re
import sys
import time

TEMP = "_"                         # 0.79.0's temporary resume name: `N_`
CUT = 2000                         # tool results are cut here unless --full
EDGE = 512 * 1024                  # find reads this much of each end of a transcript unless --deep
NAME_OK = re.compile(r"^[A-Za-z0-9-]+$")
SECRET_KEY = re.compile(r"token|secret|password|passwd|api[_-]?key|authorization|cookie|credential", re.I)
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")


# ---------------------------------------------------------------------------- where things are

def config_dirs(extra=None, env=None):
    env = os.environ if env is None else env
    home = os.path.expanduser("~")
    out = []
    for d in [env.get("CLAUDE_CONFIG_DIR"), os.path.join(home, ".claude")] + list(extra or []):
        if d and os.path.isdir(d) and os.path.realpath(d) not in [os.path.realpath(x) for x in out]:
            out.append(d)
    return out


def transcripts(dirs):
    """Every main transcript `<config>/projects/*/<sid>.jsonl` (the cwd key is never computed - R2-3)."""
    out = []
    for d in dirs:
        out.extend(glob.glob(os.path.join(d, "projects", "*", "*.jsonl")))
    return out


def locate(sid, dirs):
    for p in transcripts(dirs):
        if os.path.splitext(os.path.basename(p))[0] == sid:
            return p
    return None


def _lines(path, deep=True):
    """(parsed entries, skipped line count). With deep False only both ends of a large file are read."""
    out, bad = [], 0
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            if deep or size <= 2 * EDGE:
                chunks = [f.read()]
            else:
                head = f.read(EDGE)
                f.seek(size - EDGE)
                chunks = [head, f.read()]
    except OSError:
        return out, bad
    for chunk in chunks:
        for raw in chunk.split(b"\n"):
            if not raw.strip():
                continue
            try:
                out.append(json.loads(raw.decode("utf-8")))
            except (ValueError, UnicodeDecodeError):
                bad += 1               # a partial line (a live file, or the edge of a chunk)
    return out, bad


# ---------------------------------------------------------------------------- find

FORKED = re.compile(r"^(.+) \(fork(?: \d{1,15})?\)$")   # Claude Code's own pattern for a copy's title (2.1.358)


def fork_base(title):
    """The name of the session a copy was made from, "" when `title` is no copy's (0.99.0, ADR 20261226-101500). The `_` of an
    original that was copied before its first prompt after a restart goes too."""
    m, name = FORKED.match((title or "").strip()), ""
    while m:
        name = m.group(1).strip()
        m = FORKED.match(name)
    return name[:-len(TEMP)] if name.endswith(TEMP) and len(name) > len(TEMP) else name


def names_of(path, deep=False):
    """Every name the session held: customTitle / agentName values, also with ` (fork)` or one trailing `_` stripped (R2-3),
    plus `<sid>/custom-title.json` when present (F4)."""
    names = set()
    entries, _bad = _lines(path, deep)
    for e in entries:
        for k in ("customTitle", "agentName"):
            v = e.get(k) if isinstance(e, dict) else None
            if isinstance(v, str) and v.strip():
                names.add(v.strip())
    side = os.path.join(os.path.splitext(path)[0], "custom-title.json")
    try:
        with open(side, encoding="utf-8") as f:
            v = json.load(f).get("customTitle")
        if isinstance(v, str) and v.strip():
            names.add(v.strip())
    except (OSError, ValueError, AttributeError):
        pass
    names |= {fork_base(n) for n in names} - {""}
    names |= {n[:-len(TEMP)] for n in names if n.endswith(TEMP) and len(n) > len(TEMP)}
    return names


def checkin_sessions(name, root):
    """Session ids named in `<root>/<cowork_checkin_dir>/<role>.md` when the project configures one."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import dispatch_gate as dg
        import usage
        cfg = dg.gate_config(root, usage.state_dir([]))
        folder, fmt = (cfg.get("cowork_checkin_dir") or "").strip(), (cfg.get("cowork_name_format") or "").strip()
    except Exception:
        return set()
    if not folder:
        return set()
    roles = {name}
    if fmt and "{role}" in fmt:
        pre, post = fmt.split("{role}", 1)
        if name.startswith(pre) and name.endswith(post) and len(name) > len(pre) + len(post):
            roles.add(name[len(pre):len(name) - len(post)])
    found = set()
    for r in roles:
        try:
            with open(os.path.join(root, folder, r + ".md"), encoding="utf-8") as f:
                found |= set(re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", f.read()))
        except OSError:
            pass
    return found


def find(key, dirs, days=30, deep=False, root=None, me=None):
    """[(path, sid, mtime, size, cwd)] newest first."""
    now = time.time()
    ids = checkin_sessions(key, root) if root else set()
    hits = []
    for p in transcripts(dirs):
        sid = os.path.splitext(os.path.basename(p))[0]
        try:
            st = os.stat(p)
        except OSError:
            continue
        if sid == key or sid in ids:
            ok = True
        elif now - st.st_mtime > days * 86400:
            continue
        else:
            ok = key in names_of(p, deep)
        if ok and sid != me:
            hits.append((p, sid, st.st_mtime, st.st_size, _cwd(p)))
    hits.sort(key=lambda h: -h[2])
    return hits


def _cwd(path):
    entries, _ = _lines(path, deep=False)
    for e in reversed(entries):
        if isinstance(e, dict) and isinstance(e.get("cwd"), str):
            return e["cwd"]
    return "?"


# ---------------------------------------------------------------------------- everyone (0.99.0, ADR 20261226-101500 D3)

def _title_and_origin(path):
    """(the last title without ` (fork)` / `_`, the id of the session it was copied from or "")."""
    title, origin = "", ""
    for e in _lines(path, deep=False)[0]:
        if not isinstance(e, dict):
            continue
        if isinstance(e.get("customTitle"), str) and e["customTitle"].strip():
            title = e["customTitle"].strip()
        f = e.get("forkedFrom")
        if not origin and isinstance(f, dict) and isinstance(f.get("sessionId"), str):
            origin = f["sessionId"]
    return role_of(title), origin


def role_of(title):
    title = title.strip() if isinstance(title, str) else ""
    return fork_base(title) or (title[:-len(TEMP)] if len(title) > len(TEMP) and title.endswith(TEMP) else title)


def everyone(root, dirs, me=None, days=2, now=None):
    """({"role", "name", "sid", "state", "kind"} of every open session of the project at `root`, [role names nobody has open]).
    Read-only. `kind`: "copy", "original" (a copy of it with the same role is open too), "twice" (another window has this role) or "".
    The project is the git repository, its linked worktrees included."""
    import codex_clean
    import dispatch_gate as dg
    import role_title
    now = time.time() if now is None else now

    cache = {}

    def owner(path):
        path = codex_clean._norm(path)
        return codex_clean._git_owner(path, cache) or codex_clean._norm(dg.repo_root(path))

    def ours(cwd):
        return isinstance(cwd, str) and os.path.isdir(cwd) and owner(cwd) == owner(root)

    rows, seen = [], set()
    for d in dirs:
        for p in glob.glob(os.path.join(d, "sessions", "*.json")):
            try:
                with open(p, encoding="utf-8") as f:
                    r = json.load(f)
            except (OSError, ValueError):
                continue
            sid = r.get("sessionId") if isinstance(r, dict) else None
            if (not sid or sid in seen or r.get("entrypoint") == "sdk-cli" or not ours(r.get("cwd"))
                    or not role_title._alive(r.get("pid"))):
                continue
            seen.add(sid)
            path = locate(sid, dirs)
            rows.append({"role": role_of(r.get("name")), "name": str(r.get("name") or ""), "sid": sid, "state": r.get("status") or "?",
                         "from": _title_and_origin(path)[1] if path else "", "me": sid == me})
    origins = {(r["from"], r["role"]) for r in rows if r["from"]}      # a copy the owner gave another role is another session
    for r in rows:
        r["kind"] = "original" if (r["sid"], r["role"]) in origins else "copy" if r["from"] else ""
    for r in rows:
        if r["role"] and r["kind"] != "original" and any(o is not r and o["role"] == r["role"] and o["kind"] != "original" for o in rows):
            r["kind"] = "twice"
    absent, open_roles = {}, {r["role"] for r in rows}
    for p in transcripts(dirs):
        try:
            at = os.stat(p).st_mtime
        except OSError:
            continue
        if os.path.splitext(os.path.basename(p))[0] in seen:
            continue
        if now - at <= days * 86400 and ours(_cwd(p)):
            role = _title_and_origin(p)[0]
            if role and role not in open_roles:
                absent[role] = max(at, absent.get(role, 0))
    return sorted(rows, key=lambda r: (r["role"], r["kind"] == "original")), sorted(absent.items(), key=lambda kv: -kv[1])


# ---------------------------------------------------------------------------- organization (R2-5, F1, F2)

def _org_of_profile(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        acc = d.get("oauthAccount") if isinstance(d, dict) else None
        v = acc.get("organizationUuid") if isinstance(acc, dict) else None
        return v if isinstance(v, str) and v else None
    except (OSError, ValueError):
        return None


def current_org(env=None):
    """The current sign-in's organization, or None when unknown or when the two profiles disagree (F1)."""
    env = os.environ if env is None else env
    home = os.path.expanduser("~")
    cands = []
    if env.get("CLAUDE_CONFIG_DIR"):
        cands.append(os.path.join(env["CLAUDE_CONFIG_DIR"], ".claude.json"))
    cands += [os.path.join(home, ".claude.json"), os.path.join(home, ".claude", ".claude.json")]
    seen = {o for o in (_org_of_profile(p) for p in dict.fromkeys(cands)) if o}
    return seen.pop() if len(seen) == 1 else None


def org_status(path, env=None):
    """'same' / 'different' / 'unknown' - never an id (R2-5, F2)."""
    cur = current_org(env)
    olds = set()
    entries, _ = _lines(path, deep=True)
    for e in entries:
        if isinstance(e, dict) and e.get("type") == "session-owner":
            v = e.get("organizationUuid")
            if isinstance(v, str) and v:
                olds.add(v)
    if not cur or not olds:
        return "unknown"
    return "same" if olds == {cur} else "different"


# ---------------------------------------------------------------------------- turns (R2-1, R2-2)

def _text_of(content):
    """The printable text of a user/assistant content (allowlist): text blocks only."""
    if isinstance(content, str):
        return content
    out = []
    for b in content if isinstance(content, list) else []:
        if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str):
            out.append(b["text"])
    return "\n".join(out)


def _kind_of(text, default="human"):
    """A prompt's source by its own wrapper: the harness delivers task notices and peer messages as user text."""
    head = text.lstrip()[:40]
    if head.startswith("<task-notification"):
        return "task"
    if head.startswith("<cross-session-message"):
        return "peer"
    return default


def _local(ts):
    """ISO UTC timestamp -> local 'YYYY-MM-DD HH:MM:SS'."""
    try:
        import datetime
        d = datetime.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        return d.astimezone().strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return str(ts)[:19]


def _human_text(e):
    """The owner's text when this `user` entry is a human prompt (not a tool result, meta or summary), else None."""
    if e.get("type") != "user" or e.get("isMeta") or e.get("isCompactSummary"):
        return None
    c = (e.get("message") or {}).get("content")
    if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
        return None
    t = _text_of(c).strip()
    return t or None


def _queued(e):
    """(text, origin) for a prompt typed while the assistant was busy (attachment `queued_command`), else None."""
    if e.get("type") != "attachment":
        return None
    a = e.get("attachment")
    if not isinstance(a, dict) or a.get("type") != "queued_command":
        return None
    p = a.get("prompt")
    if isinstance(p, list):
        p = _text_of(p)
    if not isinstance(p, str) or not p.strip():
        return None
    org = a.get("origin")
    kind = "human"
    if isinstance(org, dict):
        k = str(org.get("kind") or org.get("type") or "")
        kind = "peer" if "session" in k or "peer" in k or "message" in k else ("task" if "task" in k else "human")
    elif isinstance(org, str):
        kind = "peer" if "session" in org or "peer" in org else ("task" if "task" in org else "human")
    return p.strip(), kind


def _scrub(v):
    """A copy with every credential-like key's value replaced (the security floor); everything else kept."""
    if isinstance(v, dict):
        return {k: ("<redacted>" if SECRET_KEY.search(str(k)) and v[k] not in (None, "", [], {}) else _scrub(v[k]))
                for k in v}
    if isinstance(v, list):
        return [_scrub(x) for x in v]
    return v


def turns(entries):
    """[{n, at, kind, text, items:[...]}]; items are (kind, payload) in file order."""
    out, cur = [], None
    for e in entries:
        if not isinstance(e, dict):
            continue
        h = _human_text(e)
        q = None if h else _queued(e)
        if h or q:
            cur = {"n": len(out) + 1, "at": _local(e.get("timestamp") or ""),
                   "kind": _kind_of(h) if h else _kind_of(q[0], q[1]),
                   "text": h or q[0], "items": [], "files": set(), "tools": 0}
            out.append(cur)
            continue
        if cur is None:
            continue
        t = e.get("type")
        if e.get("isCompactSummary"):
            cur["items"].append(("compact", "(the conversation was compacted here) " + _text_of(
                (e.get("message") or {}).get("content"))))
        elif t == "attachment":
            a = e.get("attachment")
            if isinstance(a, dict):
                cur["items"].append(("context", json.dumps(_scrub(a), ensure_ascii=False)))
        elif t == "system":
            keep = {k: e[k] for k in ("subtype", "level", "content", "hookInfos", "hookAdditionalContext",
                                      "stopReason") if e.get(k) not in (None, "", [], {})}
            if keep:
                cur["items"].append(("context", json.dumps(_scrub(keep), ensure_ascii=False)))
        elif t == "assistant":
            c = (e.get("message") or {}).get("content")
            for b in c if isinstance(c, list) else []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "text" and isinstance(b.get("text"), str) and b["text"].strip():
                    cur["items"].append(("assistant", b["text"]))
                elif b.get("type") == "tool_use":
                    cur["tools"] += 1
                    inp = _scrub(b.get("input")) if isinstance(b.get("input"), dict) else {}
                    cur["items"].append(("tool_use", (b.get("id"), b.get("name"), inp)))
                    if b.get("name") in WRITE_TOOLS:
                        fp = inp.get("file_path") or inp.get("notebook_path")
                        if isinstance(fp, str):
                            cur["files"].add(fp)
        elif t == "user":
            c = (e.get("message") or {}).get("content")
            for b in c if isinstance(c, list) else []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    rc = b.get("content")
                    txt = rc if isinstance(rc, str) else _text_of(rc)
                    cur["items"].append(("tool_result", (b.get("tool_use_id"), txt, bool(b.get("is_error")))))
    return out


def _short(v, n=160):
    s = re.sub(r"\s+", " ", v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)).strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def _tool_line(name, inp):
    key = next((k for k in ("command", "file_path", "pattern", "url", "description", "prompt", "query")
                if k in inp), None)
    return "tool: %s %s" % (name, _short(inp.get(key) if key else inp, 200))


def render(t, full=False):
    out = ["=== turn %d  %s  [%s]" % (t["n"], t["at"], t["kind"]), t["text"], ""]
    for kind, p in t["items"]:
        if kind == "assistant":
            out += ["--- assistant:", p, ""]
        elif kind == "tool_use":
            out.append(_tool_line(p[1], p[2]) if not full else "tool: %s %s" % (p[1], json.dumps(p[2], ensure_ascii=False)))
        elif kind == "tool_result":
            txt = p[1] or ""
            if not full and len(txt) > CUT:
                txt = txt[:CUT] + "\n[... %d more characters cut; --full shows them]" % (len(txt) - CUT)
            out += ["result%s:" % (" (error)" if p[2] else ""), txt, ""]
        elif kind == "compact":
            out += [p, ""]
        elif kind == "context":
            txt = p if full or len(p) <= CUT else p[:CUT] + " [... %d more characters cut; --full shows them]" % (len(p) - CUT)
            out.append("context: " + txt)
    return "\n".join(out)


def handoffs(ts):
    """Every HANDOFF.md the session wrote or edited (absolute paths from its own Write/Edit calls), still on disk,
    newest first. The rule puts HANDOFF.md in the task's own folder, so it moves with the task (owner's question
    2026-12-16); the transcript is what knows WHICH folders - the gate's `state/<sid>.handoff-written` keeps names only."""
    seen = {}
    for t in ts:
        for kind, p in t["items"]:
            if kind == "tool_use" and p[1] in WRITE_TOOLS:
                fp = p[2].get("file_path")
                if isinstance(fp, str) and os.path.basename(fp) == "HANDOFF.md" and os.path.isfile(fp):
                    # one entry per file: Windows paths differ only in case (WIN review nit, 0.92.0)
                    seen.setdefault(os.path.normcase(os.path.abspath(fp)), (fp, os.path.getmtime(fp)))
    return [v[0] for v in sorted(seen.values(), key=lambda v: -v[1])]


def ending(ts):
    """How the session ended (R2-9): an unanswered tool call or a turn with no final reply is said plainly."""
    if not ts:
        return "No turns found."
    last = ts[-1]
    done = {p[0] for k, p in last["items"] if k == "tool_result"}
    pending = [p for k, p in last["items"] if k == "tool_use" and p[0] not in done]
    lines = []
    if pending:
        p = pending[-1]
        lines.append("LAST ACTION HAD NO RESULT: %s - check the real state (did the file change, did the commit "
                     "land, is the process still running) before redoing it or assuming it done." % _tool_line(p[1], p[2]))
    if not last["items"] or last["items"][-1][0] != "assistant":
        lines.append("THE LAST TURN HAS NO FINAL REPLY: the session was cut off while working on turn %d." % last["n"])
    return "\n".join(lines) or "The last turn ended with a reply."


# ---------------------------------------------------------------------------- claim-name (R2-4, F4)

def claim_name(name, sid):
    if not NAME_OK.match(name or ""):
        return 2, "refused: a session name must be letters, digits and hyphens only (the runtime drops others)."
    if not sid:
        return 2, "refused: this session's id is unknown - pass --session <id>."
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dispatch_gate as dg
    import usage
    mark = dg.state_path(usage.state_dir([]), sid, "takeover-name")
    try:
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        with open(mark, "w", encoding="utf-8") as f:
            f.write(name)
    except OSError as exc:
        return 1, "could not write the marker: %s" % exc.__class__.__name__
    return 0, ("this session will be named %s at the owner's NEXT prompt, if no other live session holds the name "
               "(close the old tab first)." % name)


# ---------------------------------------------------------------------------- main

def _arg(av, flag, default=None):
    if flag in av:
        i = av.index(flag)
        if i + 1 < len(av):
            v = av[i + 1]
            del av[i:i + 2]
            return v
    return default


def _flag(av, flag):
    if flag in av:
        av.remove(flag)
        return True
    return False


ORG_REFUSAL = ("refused: the old session's organization is %s compared with the current sign-in. Reading it puts its "
               "content into this session, whose organization's admins may see it. Ask the owner, in plain words, "
               "whether that is all right; only after the owner says yes in this conversation, run the same command "
               "with --org-confirmed.")


def main(av):
    av = list(av)
    extra = []
    while "--config-dir" in av:
        extra.append(_arg(av, "--config-dir"))
    full, side, confirmed, deep = (_flag(av, "--full"), _flag(av, "--sidechain"), _flag(av, "--org-confirmed"),
                                   _flag(av, "--deep"))
    days = int(_arg(av, "--days", "30"))
    me = _arg(av, "--session", os.environ.get("CLAUDE_CODE_SESSION_ID"))
    dirs = config_dirs(extra)
    if not av or av[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = av[0], av[1:]
    if cmd == "find" and rest:
        root = os.getcwd()
        hits = find(rest[0], dirs, days=days, deep=deep, root=root, me=me)
        if not hits:
            print("no session on this machine held %r in the last %d days (transcripts older than Claude Code's "
                  "cleanup period, about 30 days by default, are gone; --deep reads whole files, --days N looks "
                  "further back)." % (rest[0], days))
            return 1
        for p, sid, mt, size, cwd in hits:
            live = " LIVE? (written in the last 5 minutes - close its tab first)" if time.time() - mt < 300 else ""
            print("%s  last %s  %.1f MB  cwd %s  org %s%s" % (sid, time.strftime("%Y-%m-%d %H:%M", time.localtime(mt)),
                                                               size / 1e6, cwd, org_status(p), live))
        return 0
    if cmd == "everyone":
        import dispatch_gate as dg
        root = dg.repo_root(os.getcwd())
        rows, absent = everyone(root, dirs, me)
        print("open sessions of %s:" % root)
        for r in rows:
            note = ("  <- this session" if r["me"] else "  OLD WINDOW: a copy of it is open - send it nothing; the owner can close it"
                    if r["kind"] == "original" else "  TWO WINDOWS have this role: ask the owner which one goes on"
                    if r["kind"] == "twice" else "")
            print("  %-24s name now: %-32s %-6s %s%s%s" % (r["role"] or "(no name)", r["name"], r["state"], r["sid"],
                                                        "  copy" if r["kind"] == "copy" else "", note))
        print("used here in the last 2 days, open nowhere now: %s"
              % (", ".join("%s (last %s)" % (n, time.strftime("%m-%d %H:%M", time.localtime(t))) for n, t in absent) or "none"))
        return 0
    if cmd == "claim-name" and rest:
        rc, msg = claim_name(rest[0], me)
        print(msg)
        return rc
    if cmd in ("index", "show", "tail", "org") and rest:
        path = locate(rest[0], dirs)
        if not path:
            print("no transcript for session %s in %s" % (rest[0], ", ".join(dirs)))
            return 1
        st = org_status(path)
        if cmd == "org":
            print(st)
            return 0
        if st != "same" and not confirmed:
            print(ORG_REFUSAL % st)
            return 3
        entries, bad = _lines(path, deep=True)
        if side:
            for sp in sorted(glob.glob(os.path.join(os.path.splitext(path)[0], "subagents", "*.jsonl"))):
                se, sb = _lines(sp, deep=True)
                entries += se
                bad += sb
        ts = turns(entries)
        note = "(read %d entries%s)" % (len(entries), ", %d partial line(s) skipped" % bad if bad else "")
        if cmd == "index":
            for t in ts:
                print("%4d  %s  [%s] %s%s  tools %d%s" % (
                    t["n"], t["at"][:16], t["kind"], _short(t["text"]),
                    "", t["tools"], ("  wrote " + ", ".join(sorted(t["files"]))[:200]) if t["files"] else ""))
                if any(k == "compact" for k, _p in t["items"]):
                    print("      (compacted during this turn)")
            print(note)
            return 0
        if cmd == "tail":
            n = int(rest[1]) if len(rest) > 1 and rest[1].isdigit() else 5
            pick = ts[-n:]
        else:
            if len(rest) < 2:
                print("show needs <from>[-<to>]")
                return 2
            a, _, b = rest[1].partition("-")
            lo, hi = int(a), int(b or a)
            pick = [t for t in ts if lo <= t["n"] <= hi]
        for t in pick:
            print(render(t, full))
            print("")
        if cmd == "tail":
            print("=== how it ended")
            print(ending(ts))
            hs = handoffs(ts)
            print("=== HANDOFF.md files this session wrote (newest first; read the first, add the TAKEN OVER line to each)")
            print("\n".join(hs) if hs else "none - the transcript above is the only record")
        print(note)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
