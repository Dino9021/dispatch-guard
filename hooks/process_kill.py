#!/usr/bin/env python3
"""guard_process_kill (0.98.0): refuse a `pkill` / `killall` that would hit VS Code, or whose options come after
the pattern. ADR Memory/tasks/20261225-140426-pkill-guard/.

THE INCIDENT (2026-12-25 13:59:38): `pkill -f 'cat$' -u $(id -u) -n`. macOS stops reading options at the first pattern,
so `-u`, `501` and `-n` became three more patterns; `-u` occurs in every VS Code helper's `--user-data-dir`. Every VS
Code window on the machine was killed, and every session in them.

⛔ NOTHING HERE MAY SIGNAL A PROCESS. The question is asked with `pgrep` (which has no signalling path) and `ps`.
`pkill` and `killall` are never executed - not even `killall -s`, which is a dry run on macOS and SENDS on Linux.

⚠ ITS OWN SMALL LEXER, not cmd_guards._shell_segments: that one was written for `rm`/`cd`, where a stray word is
harmless. Here every stray word is one more pattern, so comments, line continuations, redirections and heredoc bodies
must really be gone (review N2-N4, N9). It is still not a shell: what it cannot resolve is "not asked", never a guess.

Standard library only.
"""

import os
import re
import shutil
import subprocess
import sys
import time

PLATFORM = sys.platform
ASK_BUDGET = 3.0            # seconds, for ALL questions of one command (the hook itself has 15)

NAMES = ("pkill", "killall")

_SIGNALS = frozenset((
    "HUP INT QUIT ILL TRAP ABRT IOT EMT FPE KILL BUS SEGV SYS PIPE ALRM TERM URG STOP TSTP CONT CHLD CLD TTIN TTOU IO "
    "POLL XCPU XFSZ VTALRM PROF WINCH INFO USR1 USR2 PWR STKFLT").split())

_KEYWORDS = frozenset(("then", "do", "else", "elif", "if", "while", "until", "!", "{", "}", "time"))
# Wrapper -> its options that take the next word. Every other `-x` of a wrapper stands alone.
_WRAPPERS = {
    "sudo": ("-u", "-g", "-h", "-p", "-C", "-D", "-R", "-T", "-U", "-r", "-t"),
    "doas": ("-u", "-C"), "env": ("-u", "-C", "-P"), "nice": ("-n",), "exec": ("-a",),
    "timeout": ("-s", "-k", "--signal", "--kill-after"), "gtimeout": ("-s", "-k", "--signal", "--kill-after"),
    "nohup": (), "setsid": (), "command": (), "builtin": (), "time": (), "caffeinate": ("-t", "-w"),
}
_DURATION = re.compile(r"^[0-9.]+[smhd]?$")
_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z_0-9]*)=")
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")


# ------------------------------------------------------------------------------------------ lexer

class Word(object):
    """One shell word: `text` its value, `known` False when part of it could not be resolved, `bare` True when it
    is nothing but an unquoted unresolved expansion (`$OPTS`), which may stand for options, patterns or nothing."""
    __slots__ = ("text", "known", "bare")

    def __init__(self, text, known=True, bare=False):
        self.text, self.known, self.bare = text, known, bare


def _whoami():
    try:
        import pwd
        return pwd.getpwuid(os.getuid()).pw_name
    except Exception:
        return os.environ.get("USER") or None


def _builtin_vars():
    out = {"HOME": os.path.expanduser("~")}
    if hasattr(os, "getuid"):
        out["UID"] = out["EUID"] = str(os.getuid())
    me = _whoami()
    if me:
        out["USER"] = out["LOGNAME"] = me
    return out


def _known_substitution(inner):
    words = " ".join(inner.split())
    if words in ("id -u", "id -ru", "id -r -u") and hasattr(os, "getuid"):
        return str(os.getuid())
    if words in ("whoami", "id -un", "id -nu"):
        return _whoami()
    return None


def _closing(text, i):
    """The index of the `)` that closes a `$(` whose content starts at i; len(text) when it never closes."""
    depth, quote, n = 1, None, len(text)
    while i < n:
        c = text[i]
        if quote:
            if c == "\\" and quote == '"':
                i += 1
            elif c == quote:
                quote = None
        elif c == "\\":
            i += 1
        elif c in "'\"":
            quote = c
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return i
        i += 1
    return n


class _Lexer(object):
    """Splits a command into segments of Words. `segments` also receives the segments inside `$(…)` and backticks,
    which run too. `background` is True when anything in the command may outlive its parent (review N1)."""

    def __init__(self, text, body_is_code, env=None, depth=0):
        self.t, self.body_is_code, self.depth = text, body_is_code, depth
        self.env = dict(_builtin_vars() if env is None else env)
        self.segments, self.words = [], []
        self.background = False
        self._reset_word()
        self.drop_next = False
        self.heredocs = []

    def _reset_word(self):
        self.buf, self.open, self.known, self.quoted, self.literal = [], False, True, False, False

    def _put(self, s):
        self.buf.append(s)
        self.open = True

    def _end_word(self):
        if not self.open:
            return
        text = "".join(self.buf)
        w = Word(text, self.known, not self.known and not self.quoted and not self.literal)
        if self.drop_next == "heredoc":
            self.heredocs.append(text)
        elif not self.drop_next:
            self.words.append(w)
        self.drop_next = False
        self._reset_word()

    def _end_segment(self):
        self._end_word()
        self.drop_next = False
        ws, self.words = self.words, []
        if ws:
            self.segments.append(ws)
            self._assign(ws)

    def _assign(self, ws):
        """`P='cat$'; pkill -f "$P"`: remember a segment that only assigns; forget what a loop or `read` sets."""
        names = [w.text for w in ws]
        while names and names[0] in ("export", "local", "readonly", "declare", "typeset") or names[:1] == ["do"]:
            names, ws = names[1:], ws[1:]
        if names and names[0] in ("for", "select", "read"):
            for n in names[1:] if names[0] == "read" else names[1:2]:
                self.env.pop(n, None)
            return
        if not names or not all(_ASSIGN.match(n) for n in names):
            return
        for w in ws:
            name, value = w.text.split("=", 1)
            if w.known:
                self.env[name] = value
            else:
                self.env.pop(name, None)

    def _nested(self, inner):
        if self.depth >= 20:                                # bounded: a pathological string must not eat the hook's time
            return
        sub = _Lexer(inner, self.body_is_code, self.env, self.depth + 1).run()
        self.segments.extend(sub.segments)
        self.background = self.background or sub.background

    def _dollar(self, i, in_quotes):
        """An unquoted or double-quoted `$` at i. Returns the index after what it consumed."""
        t, n = self.t, len(self.t)
        nxt = t[i + 1:i + 2]
        if nxt == "(":
            if t[i + 2:i + 3] == "(":                       # $(( arithmetic ))
                end = _closing(t, i + 2)
                value = None
            else:
                end = _closing(t, i + 2)
                value = _known_substitution(t[i + 2:end])
                if value is None:
                    self._nested(t[i + 2:end])
            self._value(value, in_quotes)
            return end + 1
        if nxt == "{":
            end = t.find("}", i)
            end = n if end < 0 else end
            name = t[i + 2:end]
            self._value(self.env.get(name) if _NAME.fullmatch(name) else None, in_quotes)
            return end + 1
        m = _NAME.match(t, i + 1)
        if m:
            self._value(self.env.get(m.group(0)), in_quotes)
            return m.end()
        if nxt and nxt in "0123456789@*#?$!-":
            self._value(None, in_quotes)
            return i + 2
        if nxt == "'" and not in_quotes:                    # $'…': literal but for its escapes
            j = i + 2
            while j < n and t[j] != "'":
                j += 2 if t[j] == "\\" else 1
            text = t[i + 2:j]
            self._put(text)
            self.quoted = True
            self.known = self.known and "\\" not in text
            return j + 1
        self._put("$")                                      # `cat$`: a plain dollar (review N9)
        self.literal = True
        return i + 1

    def _value(self, value, in_quotes):
        if value is None or (not in_quotes and (not value or re.search(r"\s", value))):
            self._put(value or "")                          # empty or split by the shell: not one known word
            self.known = False
        else:
            self._put(value)
            self.literal = True

    def _backtick(self, i, in_quotes):
        t = self.t
        j = i + 1
        while j < len(t) and t[j] != "`":
            j += 2 if t[j] == "\\" else 1
        inner = t[i + 1:j]
        value = _known_substitution(inner)
        if value is None:
            self._nested(inner)
        self._value(value, in_quotes)
        return j + 1

    def _skip_bodies(self, i):
        """At the start of the line after a heredoc: past its body (data), unless a shell reads it."""
        ends, self.heredocs = self.heredocs, []
        if self.body_is_code:
            return i
        for end in ends:
            while i < len(self.t):
                j = self.t.find("\n", i)
                j = len(self.t) if j < 0 else j
                line = self.t[i:j]
                i = j + 1
                if line.strip() == end:
                    break
        return i

    def _redirect(self, i):
        """At an unquoted `<` or `>`: drop the operator, its descriptor and its target."""
        if self.open and not self.quoted and "".join(self.buf).isdigit():
            self._reset_word()
        else:
            self._end_word()
        t = self.t
        if t[i + 1:i + 2] == "(":                           # process substitution
            end = _closing(t, i + 2)
            self._nested(t[i + 2:end])
            self._value(None, False)
            return end + 1
        if t.startswith("<<<", i):
            self.drop_next = True
            return i + 3
        if t.startswith("<<", i):
            self.drop_next = "heredoc"
            return i + (3 if t[i + 2:i + 3] == "-" else 2)
        self.drop_next = True
        i += 1
        while t[i:i + 1] and t[i] in ">&|":
            i += 1
        return i

    def run(self):
        t, n, i = self.t, len(self.t), 0
        while i < n:
            c = t[i]
            if c == "\\":
                if t[i + 1:i + 2] == "\n":                  # line continuation: nothing at all (review N4)
                    i += 2
                    continue
                self._put(t[i + 1:i + 2])
                self.literal = True
                i += 2
            elif c == "'":
                j = t.find("'", i + 1)
                j = n if j < 0 else j
                self._put(t[i + 1:j])
                self.quoted = True
                i = j + 1
            elif c == '"':
                i = self._double(i + 1)
            elif c == "$":
                i = self._dollar(i, False)
            elif c == "`":
                i = self._backtick(i, False)
            elif c == "#" and not self.open:                # a comment, trailing ones too (review N3)
                j = t.find("\n", i)
                i = n if j < 0 else j
            elif c in " \t":
                self._end_word()
                i += 1
            elif c in "\n\r":
                self._end_segment()
                i += 1
                if self.heredocs and c == "\n":
                    i = self._skip_bodies(i)
            elif c == "&" and t[i + 1:i + 2] == ">":        # &> and &>>
                i = self._redirect(i + 1)
            elif c in "<>":
                i = self._redirect(i)
            elif c == "&":
                if t[i + 1:i + 2] == "&":
                    i += 1
                elif t[i - 1:i] != "|":                     # `|&` is a pipe
                    self.background = True
                self._end_segment()
                i += 1
            elif c in ";|()":
                self._end_segment()
                i += 1
            else:
                if c == "~" and not self.open and re.match(r"~(?:/|\s|$)", t[i:i + 2]):
                    self._put(self.env.get("HOME", "~"))
                else:
                    self._put(c)
                self.literal = True
                i += 1
        self._end_segment()
        return self

    def _double(self, i):
        t, n = self.t, len(self.t)
        self.quoted = self.open = True
        while i < n and t[i] != '"':
            c = t[i]
            if c == "\\" and t[i + 1:i + 2] in ('"', "\\", "$", "`"):
                self._put(t[i + 1])
                i += 2
            elif c == "\\" and t[i + 1:i + 2] == "\n":
                i += 2
            elif c == "$":
                i = self._dollar(i, True)
            elif c == "`":
                i = self._backtick(i, True)
            else:
                self._put(c)
                i += 1
        return i + 1


# --------------------------------------------------------------------------------- which command runs

def _command(words):
    """(name, argument Words, detached) of the pkill/killall a segment runs, else None."""
    i, n, detached = 0, len(words), False
    while i < n:
        text = words[i].text
        if text in _KEYWORDS and text != "time" or _ASSIGN.match(text):
            i += 1
            continue
        name = os.path.basename(text)
        if name not in _WRAPPERS:
            break
        detached = detached or name in ("nohup", "setsid")
        takes = _WRAPPERS[name]
        i += 1
        while i < n and words[i].text.startswith("-"):
            opt = words[i].text
            if name == "command" and opt in ("-v", "-V"):
                return None                                 # asks where it is; runs nothing
            i += 2 if opt in takes else 1
        if name in ("timeout", "gtimeout") and i < n and _DURATION.match(words[i].text):
            i += 1
    if i >= n:
        return None
    name = os.path.basename(words[i].text)
    return (name, words[i + 1:], detached) if name in NAMES else None


def find(command, body_is_code=False):
    """[(name, argument Words, background)] for every pkill/killall this command runs."""
    lx = _Lexer(command, body_is_code).run()
    hits = [_command(ws) for ws in lx.segments]
    background = lx.background or any(ws[0].text == "disown" for ws in lx.segments)
    return [(h[0], h[1], h[2] or background) for h in hits if h]


# ------------------------------------------------------------------------------------ option parsing

def _signal(word):
    """The signal a `-9` / `-KILL` / `-sighup` word names ('0' for none sent), or None. Case-insensitive (review N5)."""
    if not word.startswith("-") or len(word) < 2:
        return None
    s = word[1:].upper()
    if s.isdigit():
        return str(int(s))
    s = s[3:] if s.startswith("SIG") else s
    return s if s in _SIGNALS or re.match(r"^RTM(?:IN|AX)(?:[+-]\d+)?$", s) else None


class Parsed(object):
    """What one pkill/killall would do. `late` = the first option after the pattern; `ask` = pgrep's arguments;
    `unknown` = why the VS Code question cannot be asked; `sends` False when it signals nothing."""

    def __init__(self):
        self.late, self.ask, self.unknown, self.sends = None, [], None, True
        self.names, self.regex, self.uid, self.tty, self.prefix = [], False, None, None, None


_LONG_TAKES = frozenset(("--euid", "--uid", "--group", "--parent", "--pgroup", "--session", "--terminal", "--pidfile",
                         "--ns", "--nslist", "--runstates", "--older", "--cgroup", "--env"))


def _patterns(p, words, dashdash):
    """The words after the options. An option among them is the incident (ADR D2)."""
    out = []
    for w in words:
        if out and not dashdash and w.text.startswith("-") and len(w.text) > 1 and not p.late:
            p.late = w.text
        if not w.known:
            p.unknown = p.unknown or "a pattern the gate cannot resolve"
        out.append(w.text)
    return out


def parse_pkill(args):
    p = Parsed()
    darwin = PLATFORM == "darwin"
    takes = "FGPUdgtu" if darwin else "FGPUdgtusOr"
    i, n, dashdash = 0, len(args), False
    while i < n:
        w = args[i]
        text = w.text
        if w.bare:                                          # `$OPTS`: options, patterns, or nothing
            p.unknown = "an argument the gate cannot resolve"
            i += 1
            continue
        if not text.startswith("-") or (len(text) == 1 and w.known):
            break
        i += 1
        if text == "--":
            dashdash = True
            break
        sig = _signal(text)
        if sig or (not w.known and text == "-"):            # `-$SIG`
            p.sends = p.sends and sig != "0"
            continue
        if text.startswith("--"):
            name, eq, value = text.partition("=")
            if name == "--signal":
                if not eq and i < n:
                    value = args[i].text
                    i += 1
                p.sends = p.sends and value != "0"
                continue
            if name in ("--echo", "--count", "--help", "--version", "--list-name", "--list-full"):
                continue
            p.ask.append(text)
            if name in _LONG_TAKES and not eq and i < n:
                p.ask.append(args[i].text)
                w = args[i] if w.known else w
                i += 1
            if not w.known:
                p.unknown = "an option value the gate cannot resolve"
            continue
        keep, j = "", 1
        while j < len(text):
            c = text[j]
            j += 1
            if c not in takes:
                # Never asked: I (confirm), l (pkill's own output; with -f it prints whole argument lists, review
                # N10), e/c/q (output only). `a` lists ancestors on macOS and prints arguments on Linux.
                if c not in "Ilecq" and (c != "a" or darwin):
                    keep += c
                continue
            value = text[j:]
            j = len(text)
            if not value and i < n:
                value = args[i].text
                w = args[i] if w.known else w
                i += 1
            if not w.known:
                p.unknown = "an option value the gate cannot resolve"
            if c in "gs" and "0" in value.split(","):
                p.unknown = "`-%s 0` means pkill's own group, which is not the gate's" % c      # review N7
            if c != "d":
                p.ask += ["-" + c, value]
        if keep:
            p.ask.append("-" + keep)
    pats = _patterns(p, args[i:], dashdash)
    if pats:
        p.ask += ["--"] + pats
    return p


def parse_killall(args):
    p = Parsed()
    darwin = PLATFORM == "darwin"
    takes = "utc" if darwin else "usoynZ"
    i, n, dashdash = 0, len(args), False
    while i < n:
        w = args[i]
        text = w.text
        if w.bare:
            p.unknown = "an argument the gate cannot resolve"
            i += 1
            continue
        if not text.startswith("-") or len(text) == 1:
            break
        i += 1
        if text == "--":
            dashdash = True
            break
        sig = _signal(text)
        if sig:
            p.sends = p.sends and sig != "0"
            continue
        if text in ("-help", "--help", "--version", "--list", "-V") or (not darwin and text == "-l"):
            p.sends = False
            continue
        if text.startswith("--"):
            name, eq, value = text.partition("=")
            if name in ("--user", "--signal", "--older-than", "--younger-than", "--ns", "--context") and not eq and i < n:
                value = args[i].text
                w = args[i] if w.known else w
                i += 1
            if name == "--user":
                p.uid = value
            elif name == "--signal":
                p.sends = p.sends and value != "0"
            elif name == "--regexp":
                p.regex = True
            continue
        for j, c in enumerate(text[1:], 2):
            if c in takes:
                value = text[j:]
                if not value and i < n:
                    value = args[i].text
                    w = args[i] if w.known else w
                    i += 1
                if not w.known:
                    p.unknown = "an option value the gate cannot resolve"
                if c == "u":
                    p.uid = value
                elif c == "t":
                    p.tty = value
                elif c == "c":
                    p.prefix = value
                elif c == "s" and value == "0":
                    p.sends = False
                break
            if darwin and c in "dsl":                       # macOS only: these send nothing
                p.sends = False
            if c == ("m" if darwin else "r"):
                p.regex = True
    p.names = _patterns(p, args[i:], dashdash)
    return p


# --------------------------------------------------------------------------------- the process table

def _run(argv, timeout, cwd=None):
    """(return code, stdout). Raises on a timeout or a missing program; the caller treats that as "not asked"."""
    r = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       timeout=max(0.05, timeout), cwd=cwd)
    return r.returncode, r.stdout.decode("utf-8", "replace")


def _table(timeout):
    """{pid: (uid, tty, executable)}."""
    rc, out = _run(["ps", "-axo", "pid=,uid=,tty=,comm="], timeout)
    if rc:                                                  # Git for Windows has a `ps` that knows none of this
        raise OSError("ps answered rc=%s" % rc)
    rows = {}
    for line in out.splitlines():
        f = line.split(None, 3)
        if len(f) == 4 and f[0].isdigit():
            exe = f[3].strip()
            if PLATFORM != "darwin":                        # Linux `comm` is a 15-character name
                try:
                    exe = os.readlink("/proc/%s/exe" % f[0])
                except OSError:
                    pass
            rows[int(f[0])] = (f[1], f[2], exe)
    return rows


_VSCODE = re.compile(r"/Visual Studio Code[^/]*\.app/|/\.vscode[^/]*/(?:extensions|bin|cli)/")


def is_vscode(exe):
    return bool(_VSCODE.search(exe)
                or (PLATFORM != "darwin" and os.path.basename(exe) in ("code", "code-insiders")))


def _tty(name):
    name = name.rsplit("/", 1)[-1]
    return name[3:] if name.startswith("tty") else name


def _uid(user):
    if user.isdigit():
        return user
    try:
        import pwd
        return str(pwd.getpwnam(user).pw_uid)
    except Exception:
        return None


def _killall_hits(p, rows):
    uid = _uid(p.uid) if p.uid else None
    out = []
    if not (p.names or p.uid or p.tty or p.prefix):
        return out                                          # a bare `killall` prints its usage
    for pid, (owner, tty, exe) in rows.items():
        base = os.path.basename(exe)
        if (uid and owner != uid) or (p.tty and _tty(p.tty) != _tty(tty)):
            continue
        if p.prefix and not base.startswith(p.prefix):
            continue
        # The kernel's own name is cut to 16 characters (15 on Linux); which one is compared is unmeasured, so
        # either counts (review N11).
        if p.names and not any((re.search(x, base) if p.regex else x in (base, base[:16], base[:15])) for x in p.names):
            continue
        out.append(pid)
    return out


def vscode_hits(name, p, background, deadline, cwd=None):
    """([executable names of VS Code's that it would hit], None), or ([], why the question was not answered)."""
    if p.unknown:
        return [], p.unknown
    try:
        if name == "killall":
            rows = _table(deadline - time.monotonic())
            pids = _killall_hits(p, rows)
        else:
            pgrep = shutil.which("pgrep")
            if not pgrep:
                return [], "no pgrep on this machine"
            # macOS pkill skips its own ancestors - VS Code among them. In the background it can lose its parent and
            # with it that protection, so then the ancestors are asked about too (review N1, measured).
            extra = ["-a"] if background and PLATFORM == "darwin" else []
            rc, out = _run([pgrep] + extra + p.ask, deadline - time.monotonic(), cwd)
            if rc not in (0, 1):
                return [], "pgrep answered rc=%s" % rc
            pids = [int(x) for x in out.split() if x.isdigit()]
            if not pids:
                return [], None
            rows = _table(deadline - time.monotonic())
    except Exception as exc:
        return [], "%s: %s" % (type(exc).__name__, str(exc)[:80])
    return [os.path.basename(rows[x][2]) for x in pids if x in rows and is_vscode(rows[x][2])], None


# ------------------------------------------------------------------------------------------ the guard

_PS_DATA = re.compile(r"<#.*?#>|@(['\"])[ \t]*\r?\n(?:.*?\r?\n)?\1@", re.S)


def from_powershell(command):
    """A PowerShell command as the lexer above can read it (WIN review of 0.98.0). A here-string or a block comment is
    data: an apostrophe in a commit message there ended the "quote", and a line of it naming pkill was refused. A
    backslash does not escape a quote (`"C:\\dir\\"`), and a backtick at the end of a line continues it."""
    command = _PS_DATA.sub(lambda m: "''" if m.group(1) else " ", command)
    command = re.sub(r"`\r?\n", " ", command)
    return re.sub(r'\\+(?=")', lambda m: m.group(0) * 2, command)


def judge(command, body_is_code=False, cwd=None, log=lambda s: None):
    """The refusal text for this command, or None."""
    deadline = time.monotonic() + ASK_BUDGET
    cwd = cwd if cwd and os.path.isdir(cwd) else None
    for name, args, background in find(command, body_is_code):
        shown = " ".join([name] + [w.text for w in args])[:300]
        p = parse_pkill(args) if name == "pkill" else parse_killall(args)
        if p.late:
            log("PROCESS-KILL order late=%s: %s" % (p.late, shown))
            return ("dispatch gate: REFUSED - `%s` has `%s` AFTER the pattern. macOS stops reading options at the first "
                    "pattern, so every later word (`-u`, `501`, `-n` ...) becomes one more pattern and each kills what "
                    "it matches. That once killed every VS Code window on a Mac, and every session in "
                    "them. %s" % (name, p.late, _way_on("Put every option BEFORE the pattern, or better: ")))
        if not p.sends:
            continue
        hits, why = vscode_hits(name, p, background, deadline, cwd)
        if why:
            log("PROCESS-KILL not-asked (%s) - allowed: %s" % (why, shown))
        elif hits:
            kinds = ", ".join(sorted(set(hits)))[:200]
            log("PROCESS-KILL vscode hits=%d [%s]: %s" % (len(hits), kinds, shown))
            return ("dispatch gate: REFUSED - this `%s` would also hit %d process(es) of VS Code (%s). That ends other "
                    "sessions, and possibly this one. %s" % (name, len(hits), kinds, _way_on("")))
        else:
            log("PROCESS-KILL ok: %s" % shown)
    return None


def _way_on(first):
    return (first + "list first with `pgrep -fl '<pattern>'`, read the list, then stop only your own process with "
            "`kill <PID>`.").replace("  ", " ")
