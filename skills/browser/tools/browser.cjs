// Numbered, claimed, labelled browsers for agents (dispatch-guard `browser`, 0.84.0).
// ADR Memory/tasks/20261204-083500-browser-standard/ADR.md (accepted by owner ruling after three review rounds).
//
//   node browser.cjs open --kind M --role <role> (--port <n> | --note <account>) [--note <text>] [--second "<why>"] [--chrome-arg <a>]...
//   node browser.cjs open --kind A --role <role> --scratch <your scratch dir> [--port <n>] [--show] [--chrome-arg <a>]...
//   node browser.cjs claim   <port> --role <role> [--take-over "<why>"] [--second "<why>"]
//   node browser.cjs label   <port> --role <role> [--url-part <text>]
//   node browser.cjs run     <port> --role <role> <script> [args...]
//   node browser.cjs release <port> --role <role>
//   node browser.cjs close   <port> --role <role>          (A only - an M browser stays open)
//   node browser.cjs minimize <port> --role <role>         (every window of it; restore <port> --role <role> undoes it)
//   node browser.cjs list | doctor | unlock
//
// ⛔ This tool never kills a process, never deletes a file or folder, and never closes an M browser (ADR O8, D9; 0.84.5
// closed M browsers on release, and the owner reverted that the same day - 0.84.7). An A browser closes on release.
// Every agent-driven tab carries "[<M|A><port>-<n> <role or 閒置>] ". The 0.81.0 tool (skills/cowork/tools/
// browser_tabs.cjs) keeps every port OUTSIDE the ranges; the two refuse each other's ports, because two different
// title observers on one page hang the whole browser (measured, ADR F7).
'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const net = require('net');
const crypto = require('crypto');
const { spawn, spawnSync } = require('child_process');

const IDLE = '閒置';
// A page with no title of its own shows the tag WITHOUT its trailing space: document.title trims it (measured
// live on about:blank, 0.84.0 labelled it twice). So the tag ends in a space OR the end of the title.
const TAG = /^\[([MA])(\d+)-(\d+) ([^\]]*)\]( |$)/;
const WIN = process.platform === 'win32';
const MAC = process.platform === 'darwin';
const DEFAULT_RANGES = { M: '9400-9449', A: '9450-9499' };
const RESERVED_ARGS = ['--user-data-dir', '--remote-debugging-port', '--remote-debugging-address',
  '--remote-debugging-pipe', '--headless'];
const M_FLAGS = ['--start-maximized', '--disable-background-timer-throttling',
  '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding'];
const STUCK_MS = 60000;   // a pending/closing entry older than this is reported as hung (ADR D3)
const CLOSE_WAIT_MS = 10000;

// Everything lives under the OS home folder; CLAUDE_DISPATCH_DIR does not move it (ADR D2, O5).
const HOME_DIR = () => path.join(os.homedir(), '.claude', 'dispatch-guard');
const BROWSERS = () => path.join(HOME_DIR(), 'browsers');
const REGISTRY = () => path.join(BROWSERS(), 'registry.json');
const LOCK = () => path.join(BROWSERS(), 'registry.lock');
const TAKEOVER_LOG = () => path.join(BROWSERS(), 'take-over.log');
const SECOND_M_LOG = () => path.join(BROWSERS(), 'second-m.log');
const KEEPER_PID = (port) => path.join(BROWSERS(), 'keeper-' + port + '.pid');
const M_PROFILE = (port) => path.join(BROWSERS(), 'profiles', String(port));

class Refusal extends Error {}
const refuse = (msg) => { throw new Refusal(msg); };
const sleepSync = (ms) => Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, ms);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const withTimeout = (p, ms, what) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error(what + ' timed out')), ms))]);
const now = () => Date.now();
const iso = (t) => new Date(t).toISOString().replace('T', ' ').slice(0, 19);
const samePath = (a, b) => (WIN ? a.toLowerCase() === b.toLowerCase() : a === b);
const under = (child, parent) => {
  const rel = path.relative(parent, child);
  return !!rel && !rel.startsWith('..') && !path.isAbsolute(rel);
};

// ---------------------------------------------------------------- config and ranges

function readJson(file, fallback) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return fallback; }
}

function ranges() {
  const cfg = readJson(path.join(HOME_DIR(), 'config.json'), {}) || {};
  const raw = Object.assign({}, DEFAULT_RANGES, cfg.browser_ports || {});
  const out = {};
  for (const k of ['M', 'A']) {
    const m = /^\s*(\d+)\s*-\s*(\d+)\s*$/.exec(String(raw[k]));
    if (!m || +m[1] > +m[2] || +m[1] < 1024 || +m[2] > 65535) refuse('config browser_ports.' + k + ' is not "<low>-<high>": ' + raw[k]);
    out[k] = [+m[1], +m[2]];
  }
  return out;
}

const kindOfPort = (port, r) => (['M', 'A'].find((k) => port >= r[k][0] && port <= r[k][1]) || null);

// Used by skills/cowork/tools/browser_tabs.cjs: a port in the ranges or in the registry belongs to this tool.
function ownedByBrowserTool(port) {
  port = Number(port);
  if (kindOfPort(port, ranges())) return true;
  const reg = readJson(REGISTRY(), {}) || {};
  return !!(reg.entries && reg.entries[String(port)]);
}

// ---------------------------------------------------------------- registry and lock

const pidAlive = (pid) => {
  if (!pid) return false;
  try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
};

function lockRegistry() {
  fs.mkdirSync(BROWSERS(), { recursive: true });
  const deadline = now() + 5000;
  for (;;) {
    try {
      const fd = fs.openSync(LOCK(), 'wx');
      fs.writeSync(fd, String(process.pid));
      fs.closeSync(fd);
      return;
    } catch (e) {
      if (e.code !== 'EEXIST') refuse('cannot create the registry lock ' + LOCK() + ': ' + e.message);
    }
    if (now() > deadline) {
      const pid = parseInt(String(fs.existsSync(LOCK()) ? fs.readFileSync(LOCK(), 'utf8') : ''), 10);
      // ⛔ Never broken automatically: an automatic break lets a third writer in (ADR D3, round 3).
      if (pid && !pidAlive(pid)) refuse('the registry lock is held by pid ' + pid + ', which is no longer running. Run "node browser.cjs unlock" to remove it, then try again.');
      refuse('the registry is busy (lock held by pid ' + (pid || '?') + '); try again in a moment.');
    }
    sleepSync(100);
  }
}

function unlockRegistry() { try { fs.unlinkSync(LOCK()); } catch { /* already gone */ } }

function readRegistry() {
  const reg = readJson(REGISTRY(), null);
  return reg && reg.entries ? reg : { entries: {} };
}

function writeRegistry(reg) {
  const tmp = REGISTRY() + '.' + process.pid + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(reg, null, 1), 'utf8');
  fs.renameSync(tmp, REGISTRY());
}

// Run fn(registry) under the lock; fn mutates the registry and the result is written atomically.
function update(fn) {
  lockRegistry();
  try {
    const reg = readRegistry();
    const out = fn(reg);
    writeRegistry(reg);
    return out;
  } finally {
    unlockRegistry();
  }
}

// ---------------------------------------------------------------- who codes (0.84.3, 3 characters since 0.84.6)
// A tab shows a short code, not the full role: narrow tabs cut a long name off (owner 2026-12-04). The code is the
// project's 2-letter abbreviation + 1-9 then A-Z (DG1), fixed per project+role in the registry's `codes` map, so an
// old tab never names a stranger; two projects with the same initial get different abbreviations (owner: 「B」).
// ADR Memory/tasks/20261204-114807-browser-tab-who-code (Amendment 1).
const CODE_CHARS = '123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';

function projectRoot() {
  let d = process.cwd();
  for (;;) {
    if (fs.existsSync(path.join(d, '.git'))) break;
    const up = path.dirname(d);
    if (up === d) { d = process.cwd(); break; }
    d = up;
  }
  let real = d;
  try { real = fs.realpathSync.native(d); } catch { /* keep d */ }
  return WIN ? real.toLowerCase() : real;
}

// The abbreviation candidates of a folder name, best first (ADR E2, E3).
function abbrCandidates(name) {
  const words = (name.match(/[A-Za-z]+/g) || []).flatMap((w) => w.split(/(?<=[a-z])(?=[A-Z])/)).map((w) => w.toUpperCase());
  const letters = words.join('');
  const first = letters[0] || 'X';
  const out = [];
  const add = (c) => { if (!out.includes(c)) out.push(c); };
  add(words.length >= 2 ? words[0][0] + words[1][0] : (letters + 'XX').slice(0, 2));
  for (const c of letters.slice(1)) add(first + c);
  for (const c of LETTERS) add(first + c);
  for (const a of LETTERS) for (const b of LETTERS) add(a + b);
  return out;
}

// Inside update() only: this project's abbreviation, fixed in `projects`; a project whose folder is gone gives its up.
function projectAbbr(g, root) {
  g.projects = g.projects || {};
  if (g.projects[root]) return g.projects[root];
  for (const k of Object.keys(g.projects)) if (!fs.existsSync(k)) delete g.projects[k];
  const taken = new Set(Object.values(g.projects));
  const pick = abbrCandidates(path.basename(root)).find((c) => !taken.has(c));
  if (!pick) refuse('every 2-letter project abbreviation is taken; see the registry.');
  g.projects[root] = pick;
  return pick;
}

// Inside update() only: the role's code in this project, assigning one under the lock when it has none (ADR E4, D2).
function assignWho(g, role) {
  g.codes = g.codes || {};
  const root = projectRoot();
  const prefix = projectAbbr(g, root);
  const key = root + '|' + role;
  const mine = g.codes[key];
  if (mine && mine.who.startsWith(prefix) && mine.who.length === 3) { mine.at = now(); return mine.who; }
  const taken = new Set(Object.values(g.codes).map((c) => c.who));
  let pick = null;
  for (const c of CODE_CHARS) if (!taken.has(prefix + c)) { pick = prefix + c; break; }
  if (!pick) {
    const busy = new Set(Object.values(g.entries).map((e) => e.who).filter(Boolean));
    const old = Object.entries(g.codes).filter(([, c]) => c.who.startsWith(prefix) && !busy.has(c.who))
      .sort((x, y) => x[1].at - y[1].at)[0];
    if (!old) refuse('all 35 codes for ' + prefix + ' belong to roles holding a browser; see "list".');
    delete g.codes[old[0]];
    pick = old[1].who;
  }
  g.codes[key] = { who: pick, at: now(), role };
  return pick;
}

// The label a tab shows for `role`: its code, the role itself for an entry from before 0.84.3, or 閒置.
const whoLabel = (reg, entry, role) => (!role || role === IDLE ? IDLE
  : (entry && entry.role === role && entry.who) || role);

// ---------------------------------------------------------------- processes (never used to kill)

function powershell(command) {
  for (const exe of ['pwsh', 'powershell']) {
    const r = spawnSync(exe, ['-NoProfile', '-NonInteractive', '-Command', command],
      { encoding: 'utf8', windowsHide: true, timeout: 30000 });
    if (r.error && r.error.code === 'ENOENT') continue;
    if (r.status !== 0) throw new Error(exe + ' failed: ' + String(r.stderr || r.error || '').slice(0, 300));
    const s = String(r.stdout || '').trim();
    if (!s) return [];
    const j = JSON.parse(s);
    return Array.isArray(j) ? j : [j];
  }
  throw new Error('no PowerShell found');
}

// All browser-ish processes with their command lines. Throws when the listing itself fails (callers fail closed).
function processList() {
  if (WIN) {
    const rows = powershell("Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress");
    return rows.map((r) => ({ pid: r.ProcessId, cmd: r.CommandLine }));
  }
  const r = spawnSync('ps', ['-axo', 'pid=,command='], { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('ps failed: ' + r.stderr);
  return String(r.stdout).split('\n').filter(Boolean).map((l) => {
    const m = /^\s*(\d+)\s+(.*)$/.exec(l);
    return m ? { pid: +m[1], cmd: m[2] } : null;
  }).filter(Boolean);
}

// Does any process have this profile open? A failed listing counts as "held" (fail closed, ADR D3).
// A process whose command line cannot be read (another user's) is not counted; doctor reports how many.
function profileHeld(profile, procs) {
  if (!procs) return true;
  // ⚠ No profile recorded: nothing can be holding it. WIN measured 2026-12-12: Windows lower-cased a null and threw,
  // taking every command that refreshes the registry down with it (POSIX's includes(null) only looked for "null").
  if (!profile) return false;
  const want = WIN ? profile.toLowerCase() : profile;
  return procs.some((p) => p.cmd && (WIN ? p.cmd.toLowerCase() : p.cmd).includes(want));
}

function safeProcs() { try { return processList(); } catch { return null; } }

// The process that LISTENS on the port: its command line must hold this profile, and it must be loopback only
// (ADR D3 listener check, assumption A5).
function listenerCheck(port, profile) {
  let rows = [];
  try {
    if (WIN) {
      rows = powershell('Get-NetTCPConnection -State Listen -LocalPort ' + Number(port) + ' -ErrorAction SilentlyContinue | ForEach-Object { $p = Get-CimInstance Win32_Process -Filter (\'ProcessId=\' + $_.OwningProcess); [pscustomobject]@{ addr = $_.LocalAddress; pid = $_.OwningProcess; cmd = $p.CommandLine } } | ConvertTo-Json -Compress');
    } else {
      const r = spawnSync('lsof', ['-nP', '-iTCP:' + Number(port), '-sTCP:LISTEN', '-Fpn'], { encoding: 'utf8' });
      let pid = null;
      for (const l of String(r.stdout || '').split('\n')) {
        if (l[0] === 'p') pid = +l.slice(1);
        if (l[0] === 'n' && pid) {
          const c = spawnSync('ps', ['-o', 'command=', '-p', String(pid)], { encoding: 'utf8' });
          rows.push({ addr: l.slice(1).replace(/:\d+$/, ''), pid, cmd: String(c.stdout || '').trim() });
        }
      }
    }
  } catch (e) {
    return { ok: false, why: 'cannot read the listener: ' + e.message };
  }
  if (!rows.length) return { ok: false, why: 'nothing listens on port ' + port };
  const want = WIN ? profile.toLowerCase() : profile;
  for (const r of rows) {
    const addr = String(r.addr).replace(/^\[|\]$/g, '');
    if (addr !== '127.0.0.1' && addr !== '::1') return { ok: false, why: 'port ' + port + ' listens on ' + addr + ', not loopback only', pid: r.pid };
    if (!r.cmd || !(WIN ? r.cmd.toLowerCase() : r.cmd).includes(want)) return { ok: false, why: 'the process listening on ' + port + ' (pid ' + r.pid + ') is not the browser of profile ' + profile, pid: r.pid };
  }
  return { ok: true, pid: rows[0].pid };
}

function isListening(port) {
  return new Promise((ok) => {
    const s = net.connect({ host: '127.0.0.1', port: Number(port) });
    const done = (v) => { s.destroy(); ok(v); };
    s.setTimeout(1000, () => done(false));
    s.on('connect', () => done(true));
    s.on('error', () => done(false));
  });
}

function excludedPorts() {
  if (!WIN) return [];
  const r = spawnSync('netsh', ['int', 'ipv4', 'show', 'excludedportrange', 'protocol=tcp'], { encoding: 'utf8', windowsHide: true });
  const out = [];
  for (const l of String(r.stdout || '').split('\n')) {
    const m = /^\s*(\d+)\s+(\d+)/.exec(l);
    if (m) out.push([+m[1], +m[2]]);
  }
  return out;
}

function interactiveUsers() {
  if (WIN) {
    const r = spawnSync('quser', [], { encoding: 'utf8', windowsHide: true });
    const lines = String(r.stdout || '').split('\n').slice(1).filter((l) => l.trim());
    return r.error ? null : lines.length;
  }
  const r = spawnSync('who', [], { encoding: 'utf8' });
  if (r.status !== 0) return null;
  return new Set(String(r.stdout).split('\n').filter(Boolean).map((l) => l.split(/\s+/)[0])).size;
}

// ---------------------------------------------------------------- Chrome and CDP

function findChrome() {
  const cfg = readJson(path.join(HOME_DIR(), 'config.json'), {}) || {};
  const list = [cfg.browser_chrome,
    MAC && '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    WIN && 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    WIN && 'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    WIN && process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, 'Google', 'Chrome', 'Application', 'chrome.exe'),
    !WIN && !MAC && '/usr/bin/google-chrome', !WIN && !MAC && '/usr/bin/chromium'];
  return list.find((c) => c && fs.existsSync(c)) || null;
}

const base = (port) => 'http://127.0.0.1:' + port;
async function getJson(port, p, method) {
  const r = await withTimeout(fetch(base(port) + p, { method: method || 'GET' }), 3000, p);
  return r.json();
}
async function browserWs(port) {
  try { return (await getJson(port, '/json/version')).webSocketDebuggerUrl || null; } catch { return null; }
}

async function cdp(wsUrl, method, params) {
  const ws = new WebSocket(wsUrl);
  try {
    await withTimeout(new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('ws error')); }), 3000, 'connect');
    const reply = new Promise((ok) => { ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id === 1) ok(m); }; });
    ws.send(JSON.stringify({ id: 1, method, params: params || {} }));
    return await withTimeout(reply, 3000, method);
  } finally {
    try { ws.close(); } catch { /* closed */ }
  }
}

// Every page target, oldest first (/json/list is newest first).
async function pages(port) {
  const list = await getJson(port, '/json/list');
  return list.filter((t) => t.type === 'page').reverse();
}

// ⛔ Its own regex and its own globals. It must never meet the 0.81.0 observer on one page (ADR D6).
const OBSERVER = (tag) => `(() => {
  const strip = (t) => t.replace(/^\\[[MA]\\d+-\\d+ [^\\]]*\\]( |$)/, '');
  window.__dgTabTagText = ${JSON.stringify(tag)};
  // Compare trimmed: document.title drops a trailing space, so an untitled page would otherwise loop for ever.
  const fix = () => { const want = window.__dgTabTagText + strip(document.title); if (document.title.trim() !== want.trim()) document.title = want; };
  fix();
  if (!window.__dgTabTag) {
    window.__dgTabTag = new MutationObserver(fix);
    window.__dgTabTag.observe(document.head || document.documentElement, { childList: true, subtree: true, characterData: true });
  }
  return document.title;
})()`;

async function setTag(target, tag) {
  const m = await cdp(target.webSocketDebuggerUrl, 'Runtime.evaluate', { expression: OBSERVER(tag), returnByValue: true });
  return m.result && m.result.result ? m.result.result.value : undefined;
}

const tagText = (kind, port, idx, role) => '[' + kind + port + '-' + idx + ' ' + (role || IDLE) + '] ';
const parseTag = (title) => { const m = TAG.exec(title || ''); return m ? { kind: m[1], port: +m[2], idx: +m[3], role: m[4] } : null; };

// Label tabs. pick(target, current) returns the role to set, or undefined to leave the tab alone.
async function relabel(entry, pick) {
  const list = await pages(entry.port);
  const used = new Set(list.map((t) => parseTag(t.title)).filter((p) => p && p.port === entry.port).map((p) => p.idx));
  const out = [];
  for (const t of list) {
    const cur = parseTag(t.title);
    const mine = cur && cur.port === entry.port ? cur : null;
    const role = pick(t, mine);
    if (role === undefined) continue;
    let idx = mine ? mine.idx : 0;
    if (!idx) { idx = 1; while (used.has(idx)) idx++; used.add(idx); }
    const tag = tagText(entry.kind, entry.port, idx, whoLabel(readRegistry(), entry, role));
    try { await setTag(t, tag); out.push(tag + t.url); } catch (e) { out.push('skip (' + e.message + '): ' + t.url); }
  }
  return out;
}

// ---------------------------------------------------------------- keeper (one per browser)

function ensureKeeper(port) {
  const pidFile = KEEPER_PID(port);
  const pid = parseInt(readText(pidFile), 10);
  if (pid && pidAlive(pid)) return;
  const k = spawn(process.execPath, [__filename, '_keep', String(port)],
    { detached: true, stdio: 'ignore', windowsHide: true, env: process.env });
  k.unref();
}

function readText(f) { try { return fs.readFileSync(f, 'utf8'); } catch { return ''; } }

async function keep(port) {
  port = Number(port);
  const pidFile = KEEPER_PID(port);
  try {
    const fd = fs.openSync(pidFile, 'wx'); fs.writeSync(fd, String(process.pid)); fs.closeSync(fd);
  } catch (e) {
    const other = parseInt(readText(pidFile), 10);
    if (other && other !== process.pid && pidAlive(other)) return;
    fs.writeFileSync(pidFile, String(process.pid)); // its keeper died; same observer code, so two converge
  }
  const seen = new Map(); // target id -> idx
  let misses = 0;
  try {
    for (;;) {
      const reg = readRegistry();
      const entry = reg.entries[String(port)];
      if (!entry || entry.state !== 'open') return;
      const ws = await browserWs(port);
      if (!ws) { if (++misses >= 5) return; await sleep(1000); continue; }
      misses = 0;
      if (ws !== entry.ws) return; // a different browser answers here
      let list = [];
      try { list = await pages(port); } catch { /* next pass */ }
      const used = new Set();
      for (const t of list) { const p = parseTag(t.title); if (p && p.port === port) { used.add(p.idx); seen.set(t.id, p.idx); } }
      for (const t of list) {
        const p = parseTag(t.title);
        if (p && p.port === port) continue;
        let idx = seen.get(t.id);
        if (!idx) { idx = 1; while (used.has(idx)) idx++; }
        used.add(idx);
        seen.set(t.id, idx);
        try { await setTag(t, tagText(entry.kind, port, idx, whoLabel(reg, entry, entry.role))); } catch { /* chrome:// page, a dialog, loading */ }
      }
      await sleep(1000);
    }
  } finally {
    if (parseInt(readText(pidFile), 10) === process.pid) { try { fs.unlinkSync(pidFile); } catch { /* gone */ } }
  }
}

// ---------------------------------------------------------------- state refresh

// Re-derive hung / closed from the live system. Probes first, then one short locked write (ADR D3).
async function refresh() {
  const reg = readRegistry();
  const procs = safeProcs();
  const plan = {};
  for (const [k, e] of Object.entries(reg.entries)) {
    const ws = await browserWs(e.port);
    const held = profileHeld(e.profile, procs);
    let next = e.state;
    if ((e.state === 'pending' || e.state === 'closing') && now() - e.since > STUCK_MS) next = 'hung';
    if (e.state === 'open' || e.state === 'hung') {
      if (!ws && !held) next = 'closed';
      else if (!ws && held) next = 'hung';
      else if (ws && ws === e.ws && e.state === 'hung' && held) next = 'open';
    }
    if (next !== e.state) plan[k] = { from: e.state, since: e.since, to: next };
  }
  if (Object.keys(plan).length) {
    update((r) => {
      for (const [k, p] of Object.entries(plan)) {
        const e = r.entries[k];
        if (!e || e.state !== p.from || e.since !== p.since) continue; // changed meanwhile: leave it
        if (p.to === 'closed' && e.kind === 'A') { delete r.entries[k]; continue; }
        e.state = p.to;
        if (p.to === 'closed') { e.role = null; e.who = null; e.session = null; e.ws = null; }
        e.since = now();
      }
    });
  }
  return { reg: readRegistry(), procs };
}

// ---------------------------------------------------------------- commands

function parseArgs(argv) {
  const out = { _: [], chromeArgs: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--chrome-arg') { out.chromeArgs.push(argv[++i]); continue; }
    if (a === '--show') { out.show = true; continue; }
    if (a.startsWith('--')) { out[a.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = argv[++i]; continue; }
    out._.push(a);
    if (out._.length >= 3 && out._[0] === 'run') { out.rest = argv.slice(i + 1); break; }
  }
  return out;
}

function needRole(a) {
  if (!a.role || /[\[\]]/.test(a.role) || a.role === IDLE) refuse('--role <your role> is required (no brackets, not ' + IDLE + ').');
  return a.role;
}

function findPython() {
  for (const c of ['python3', 'python', 'py']) {
    const r = spawnSync(c, ['-c', 'import sys'], { windowsHide: true });
    if (!r.error && r.status === 0) return c;
  }
  return null;
}

function repoRoot() {
  const r = spawnSync('git', ['rev-parse', '--show-toplevel'], { encoding: 'utf8', windowsHide: true });
  return r.status === 0 ? path.resolve(String(r.stdout).trim()) : process.cwd();
}

function noLinkBetween(top, dir) {
  let cur = dir;
  while (under(cur, top)) {
    if (fs.lstatSync(cur).isSymbolicLink()) refuse(cur + ' is a link; an A profile never goes through a link.');
    cur = path.dirname(cur);
  }
}

// --scratch must be the caller's own scratch folder, judged by the existing resolver (ADR D5).
function checkScratch(dir) {
  if (!dir) refuse('open --kind A needs --scratch <your scratch folder> (rule 8 of your prompt, or the SessionStart note). There is no temp fallback.');
  dir = path.resolve(dir);
  if (!fs.existsSync(dir) || !fs.statSync(dir).isDirectory()) refuse('--scratch ' + dir + ' does not exist.');
  const py = findPython();
  if (!py) refuse('no working Python found to run scratch_root.py.');
  const resolver = path.join(__dirname, '..', '..', '..', 'hooks', 'scratch_root.py');
  const root = repoRoot();
  const r = spawnSync(py, [resolver], { cwd: root, encoding: 'utf8', windowsHide: true, env: Object.assign({}, process.env, { PYTHONIOENCODING: 'utf-8' }) });
  let res;
  try { res = JSON.parse(r.stdout); } catch { refuse('scratch_root.py gave no answer: ' + String(r.stderr).slice(0, 300)); }
  if (res.mode === 'stop') refuse('scratch_root is in stop mode: ' + res.reason);
  const top = res.mode === 'external' ? res.base : root;
  if (!top || !under(dir, top)) refuse('--scratch ' + dir + ' is not under ' + (res.mode === 'external' ? 'the scratch base ' : 'the repository ') + top + '.');
  if (path.basename(path.dirname(dir)) !== 'scratch') refuse('--scratch ' + dir + ' is not a scratch/<NN> folder.');
  noLinkBetween(top, dir);
  return dir;
}

// ⭐ ONE ROLE, ONE M BROWSER (0.90.0, owner 2026-12-12 option A; ADR Memory/tasks/20261212-124500-browser-one-per-role/).
// A role keeps every site it drives as TABS of the one M browser it holds: one profile holds several sites' sign-ins
// (M9410 held six Google accounts; ClassExam's 9402 ran Gemini and Copilot as two tabs). Measured 2026-12-12: CE-1 opened
// M9402 for Gemini and M9411 for Copilot in one command, because rule 6 said "an M number is an account".
// ⇒ `open --kind M` and `claim` of an M refuse a role that already holds ANOTHER live M (open or pending), unless
// --second "<why>" says why the same browser cannot do it; that is logged to second-m.log. Checked under the registry
// lock, in the same write that reserves or claims, so two parallel calls of one role cannot both pass. A cooperative
// guard keyed on the role string, not a security control. Roles still keep separate browsers (requirement 2, D3).
function guardSecondM(g, role, port, a, verb) {
  const held = Object.values(g.entries).filter((x) => x.kind === 'M' && x.role === role && String(x.port) !== String(port)
    && (x.state === 'open' || x.state === 'pending'));
  if (!held.length) return;
  const h = held[0];
  if (h.state === 'pending') refuse(role + ' is opening M' + h.port + ' right now. Wait 60 s, run "list", and use that browser.');
  if (a.second === undefined) {
    refuse(role + ' already holds M' + h.port + (h.note ? ' (' + h.note + ')' : '') + '. One role keeps ALL its sites as TABS of its '
      + 'one M browser: sign in to this site there too, and open it from your script with '
      + '"run ' + h.port + ' --role ' + role + ' <script>" and a background tab (`newTab(browser)`, browser skill "Driving"; not newPage(), which un-minimizes the window). A new session of ' + role
      + ' simply carries on with M' + h.port + '. If you are done with M' + h.port + ', "release ' + h.port + ' --role ' + role
      + '" it first. A second M browser only when the same site needs another account that cannot sign in beside the '
      + 'first: add --second "<why>".');
  }
  if (!String(a.second).trim()) refuse('--second needs a reason: why M' + h.port + ' cannot do it.');
  fs.appendFileSync(SECOND_M_LOG(), JSON.stringify({ time: iso(now()), verb, port: Number(port), role, session: a.session || null,
    holds: held.map((x) => x.port), why: a.second, note: a.note || null }) + '\n');
}

async function cmdOpen(a) {
  const role = needRole(a);
  const kind = a.kind;
  if (kind !== 'M' && kind !== 'A') refuse('--kind M or --kind A is required.');
  for (const c of a.chromeArgs) {
    if (RESERVED_ARGS.some((r) => c === r || c.startsWith(r + '='))) refuse('--chrome-arg ' + c + ' is reserved: the tool sets the profile, port, binding and visibility.');
  }
  const r = ranges();
  const chrome = findChrome();
  if (!chrome) refuse('Google Chrome not found. Install it (dev-workstation does), or set "browser_chrome" in ' + path.join(HOME_DIR(), 'config.json') + '.');
  let reg = (await refresh()).reg;
  let port = a.port ? Number(a.port) : null;
  let profile;
  let relaunch = false;
  if (kind === 'M') {
    if (!port && a.note) {
      const hit = Object.values(reg.entries).filter((e) => e.kind === 'M' && e.note && e.note.toLowerCase().includes(a.note.toLowerCase()));
      if (hit.length !== 1) refuse(hit.length ? 'several M numbers match --note ' + a.note + ': ' + hit.map((e) => e.port).join(', ') + '. Name --port.' : 'no M number has the note "' + a.note + '". Name --port for a new account slot.');
      port = hit[0].port;
    }
    if (!port) refuse('open --kind M must name --port <n> or --note <account>: an M number is a profile of sign-ins the owner made, so the tool never picks one.');
    if (kindOfPort(port, r) !== 'M') refuse('port ' + port + ' is not in the M range ' + r.M.join('-') + '.');
    profile = M_PROFILE(port);
  } else {
    a.scratch = checkScratch(a.scratch);
    const excl = excludedPorts();
    const free = async (p) => {
      const e = reg.entries[String(p)];
      if (e && e.state !== 'closed') return false;
      if (excl.some(([lo, hi]) => p >= lo && p <= hi)) return false;
      return !(await isListening(p));
    };
    if (port) {
      if (kindOfPort(port, r) !== 'A') refuse('port ' + port + ' is not in the A range ' + r.A.join('-') + '.');
    } else {
      for (let p = r.A[0]; p <= r.A[1] && !port; p++) if (await free(p)) port = p;
      if (!port) refuse('no free A number in ' + r.A.join('-') + '.');
    }
  }
  const prev = reg.entries[String(port)];
  if (prev && prev.state !== 'closed') {
    refuse('number ' + port + ' is ' + prev.state + (prev.role ? ', held by ' + prev.role + ' (session ' + (prev.session || '?') + ') since ' + iso(prev.since) : ', unheld') + '. ' + (prev.state === 'open' ? 'Use "claim".' : 'See "list".'));
  }
  if (await isListening(port)) refuse('port ' + port + ' is already in use by another program.');
  if (kind === 'M') {
    const procs = safeProcs();
    if (profileHeld(profile, procs)) refuse('the profile of M' + port + ' is still open in a running Chrome (or the process list could not be read). Wait until it has closed.');
    relaunch = !!prev;
  }
  // Reserve before spawning (pending), re-checking under the lock.
  update((g) => {
    const e = g.entries[String(port)];
    if (e && e.state !== 'closed') refuse('number ' + port + ' was taken meanwhile by ' + (e.role || '?') + '.');
    if (kind === 'M') guardSecondM(g, role, port, a, 'open');
    g.entries[String(port)] = { port, kind, state: 'pending', role, who: assignWho(g, role), session: a.session || null, ws: null,
      profile: profile || null, note: a.note || (e && e.note) || null, since: now() };
  });
  const fail = (msg) => {
    update((g) => { const e = g.entries[String(port)]; if (e) { e.state = 'hung'; e.since = now(); e.why = msg; } });
    refuse(msg + ' Number ' + port + ' is marked hung; see "list".');
  };
  if (kind === 'A') {
    profile = path.join(a.scratch, 'chrome-a-' + port + '-' + crypto.randomBytes(4).toString('hex'));
    try { fs.mkdirSync(profile); } catch (e) {
      update((g) => { delete g.entries[String(port)]; });
      refuse('cannot create a fresh profile ' + profile + ': ' + e.message);
    }
    update((g) => { g.entries[String(port)].profile = profile; });
  } else {
    fs.mkdirSync(profile, { recursive: true });
    if (relaunch) await sleep(3000); // a relaunch right after a close once exited silently (MWii-Lab)
  }
  const headless = kind === 'A' ? !a.show : process.env.DG_BROWSER_TEST_HEADLESS_M === '1';
  const args = ['--remote-debugging-port=' + port, '--user-data-dir=' + profile, '--no-first-run', '--no-default-browser-check']
    .concat(kind === 'M' ? M_FLAGS : [])
    .concat(headless ? ['--headless=new'] : [])
    .concat(MAC && (kind === 'A' || headless) ? ['--use-mock-keychain'] : [])
    .concat(a.chromeArgs, ['about:blank']);
  // ⭐ macOS M: through LaunchServices (`open -gna <app> --args ...`), in the background (0.84.4). Spawned as the bare
  // binary from an agent's shell, Chrome could not reach the login keychain: "Keychain Not Found - A keychain cannot be
  // found to store Chrome" (Cancel / Reset To Defaults), while the same shell read the keychain fine; launched with
  // `open` it raised no dialog (measured 2026-12-04, Chrome 158). `-g` keeps the window from stealing the owner's
  // focus while they type (owner 2026-12-04). Anything headless (an A browser, the test's headless M) keeps the bare
  // spawn with a MOCK keychain: a headless Chrome cannot reach the login keychain even through `open`, and raised the
  // same dialog on the owner's screen during test_browser (measured 2026-12-04).
  const app = MAC && kind === 'M' && !headless ? (/^(.*?\.app)\/Contents\/MacOS\//.exec(chrome) || [])[1] : null;
  const child = app ? spawn('open', ['-gna', app, '--args'].concat(args), { detached: true, stdio: 'ignore' })
    : spawn(chrome, args, { detached: true, stdio: 'ignore', windowsHide: headless });
  child.unref();
  let ws = null;
  for (let i = 0; i < 100 && !ws; i++) { await sleep(200); ws = await browserWs(port); }
  if (!ws) fail('Chrome did not answer on port ' + port + ' within 20 s.');
  const lc = listenerCheck(port, profile);
  if (!lc.ok) fail('listener check failed: ' + lc.why + '.');
  const entry = update((g) => {
    const e = g.entries[String(port)];
    Object.assign(e, { state: 'open', ws, since: now() });
    return Object.assign({}, e);
  });
  const done = await relabel(entry, () => role);
  ensureKeeper(port);
  console.log('opened ' + kind + port + (entry.note ? ' (' + entry.note + ')' : '') + ' for ' + role + ' (tabs show ' + entry.who + '): ' + base(port));
  for (const l of done) console.log('  ' + l);
  if (kind === 'M') {
    const n = interactiveUsers();
    if (n && n > 1) console.log('⚠ ' + n + ' interactive user sessions on this machine: any of them can drive this browser and read its sign-ins through port ' + port + '.');
  }
}

async function liveEntry(port, role, opts) {
  port = Number(port);
  if (!port) refuse('a port number is required.');
  const r = ranges();
  if (!kindOfPort(port, r)) refuse('port ' + port + ' is outside the ranges (M ' + r.M.join('-') + ', A ' + r.A.join('-') + '); use skills/cowork/tools/browser_tabs.cjs for other browsers.');
  const e = readRegistry().entries[String(port)];
  if (!e) refuse('number ' + port + ' is not registered. Use "open".');
  if (e.state !== 'open') refuse('number ' + port + ' is ' + e.state + '. See "list".');
  const ws = await browserWs(port);
  if (!ws || ws !== e.ws) refuse('a different browser (or none) answers on port ' + port + ' than the one registered; refusing to act on it.');
  if (!(opts && opts.anyHolder) && e.role && e.role !== role) refuse('number ' + port + ' is held by ' + e.role + ' (session ' + (e.session || '?') + ') since ' + iso(e.since) + '. Message that role first; "claim --take-over" is the only way past this.');
  return e;
}

async function cmdClaim(port, a) {
  const role = needRole(a);
  const e = await liveEntry(port, role, { anyHolder: true });
  const take = e.role && e.role !== role;
  if (take && !a.takeOver) refuse('number ' + e.port + ' is held by ' + e.role + ' (session ' + (e.session || '?') + ') since ' + iso(e.since) + '. Message that role first; then "claim --take-over \\"<why>\\"" if you must.');
  const prevWho = e.who;
  update((g) => {
    const x = g.entries[String(e.port)];
    if (!x || x.state !== 'open' || x.ws !== e.ws || (x.role && x.role !== role && !take)) refuse('number ' + e.port + ' changed meanwhile; try again.');
    if (x.kind === 'M' && x.role !== role) guardSecondM(g, role, e.port, a, take ? 'take-over' : 'claim');
    if (take) fs.appendFileSync(TAKEOVER_LOG(), JSON.stringify({ time: iso(now()), port: e.port, from: x.role, fromSession: x.session, to: role, toSession: a.session || null, why: a.takeOver }) + '\n');
    Object.assign(x, { role, who: assignWho(g, role), session: a.session || x.session, since: now() });
    e.who = x.who;
  });
  // the taker owns every tab (ADR D3); a holder whose code changed (a 2-character code from 0.84.3-0.84.5) relabels too
  if (take || (prevWho && prevWho !== e.who)) await relabel(Object.assign({}, e, { role }), () => role);
  ensureKeeper(e.port);
  console.log((take ? 'took over ' : 'claimed ') + e.kind + e.port + ' for ' + role + ' (tabs show ' + e.who + '): ' + base(e.port));
}

async function cmdLabel(port, a) {
  const role = needRole(a);
  const e = await liveEntry(port, role);
  if (e.role !== role) refuse('claim number ' + e.port + ' first.');
  ensureKeeper(e.port);
  const out = await relabel(e, (t, cur) => {
    if (a.urlPart) return t.url.includes(a.urlPart) ? role : undefined;
    return !cur || cur.role === IDLE ? role : undefined;
  });
  for (const l of out) console.log(l);
}

// Close an A browser for `role` - through its OWN DevTools connection (Browser.close), never a kill. One locked write
// first: still the same browser, still this holder (or unheld) -> `closing`, holder cleared, so nobody can claim it
// mid-close and the keeper stops. ⛔ An M browser is never closed by the tool: 0.84.5 closed it on release, and the
// owner reverted that the same day (「改成用完不要關閉吧! 留著，沒用到的改成閒置，不要開開關關的」).
async function closeA(e, role) {
  update((g) => {
    const x = g.entries[String(e.port)];
    if (!x || x.state !== 'open' || x.ws !== e.ws || (x.role && x.role !== role)) refuse('number ' + e.port + ' changed meanwhile; try again.');
    Object.assign(x, { state: 'closing', role: null, who: null, session: null, since: now() });
  });
  try { await cdp(e.ws, 'Browser.close'); } catch { /* the socket drops as it closes */ }
  const deadline = now() + CLOSE_WAIT_MS;
  const mine = (x) => x && x.state === 'closing' && x.ws === e.ws;
  for (;;) {
    const gone = !(await browserWs(e.port)) && !profileHeld(e.profile, safeProcs());
    if (gone) {
      update((g) => { if (mine(g.entries[String(e.port)])) delete g.entries[String(e.port)]; });
      console.log('closed A' + e.port + '.');
      console.log('profile ready for cleanup: ' + e.profile);
      return;
    }
    if (now() > deadline) break;
    await sleep(500);
  }
  update((g) => { const x = g.entries[String(e.port)]; if (mine(x)) Object.assign(x, { state: 'hung', since: now(), why: 'did not close within 10 s' }); });
  console.log('A' + e.port + ' did not close within 10 s; it is marked hung.');
  console.log('profile STILL IN USE - do not clean until closed: ' + e.profile);
  process.exitCode = 3;
}

async function cmdRelease(port, a) {
  const role = needRole(a);
  const e = await liveEntry(port, role);
  if (e.role !== role) refuse('number ' + e.port + ' is not held by ' + role + '.');
  if (e.kind === 'A') return closeA(e, role);
  // ⛔ An M browser stays open for its next holder (ADR O8, restored 0.84.7): its tabs become 閒置, nothing closes.
  update((g) => {
    const x = g.entries[String(e.port)];
    if (!x || x.state !== 'open' || x.ws !== e.ws || x.role !== role) refuse('number ' + e.port + ' changed meanwhile; try again.');
    Object.assign(x, { role: null, who: null, session: null, since: now() });
  });
  for (const l of await relabel(Object.assign({}, e, { role: null }), () => IDLE)) console.log(l);
  console.log('released M' + e.port + ': every tab is ' + IDLE + '; the browser stays open for its next holder.');
}

async function cmdClose(port, a) {
  const role = needRole(a);
  const e = await liveEntry(port, role);
  if (e.kind === 'M') refuse('the tool never closes an M browser; it stays open for its next holder. Use "release".');
  if (e.role && e.role !== role) refuse('number ' + e.port + ' is held by ' + e.role + '.');
  return closeA(e, role);
}

// 0.93.5: minimize every window of a browser you hold, or restore it while the owner must act (a sign-in, a human
// check). Owner 2026-12-19: 「除非需要使用者互動，否則都縮到最小」, 「在瀏覽器工具加一個「縮小視窗」的指令」. A visible window
// costs WindowServer ports on macOS, a minimized one almost none (another project's session: +770 vs -2 on one Gemini step), and the
// page keeps working (visibilityState stays visible). Through the browser's own DevTools connection; nothing is
// activated or brought to the front by minimizing (rule 8).
async function cmdWindow(port, a, minimize) {
  const role = needRole(a);
  const e = await liveEntry(port, role);
  if (e.role !== role) refuse('claim number ' + e.port + ' first.');
  const ids = new Set();
  for (const t of await pages(e.port)) {
    const r = await cdp(e.ws, 'Browser.getWindowForTarget', { targetId: t.id });
    if (r.result) ids.add(r.result.windowId);
  }
  if (!ids.size) refuse(e.kind + e.port + ' has no window with a page in it.');
  // Restore = back to its own window size, never maximized: owner 2026-12-19 「剛剛有還原到視窗尺寸再縮小，你後來把它放到最大
  // 這樣反而不好」 (0.93.6 maximized an M browser after "normal").
  const steps = minimize ? ['minimized'] : ['normal'];
  for (const windowId of ids) {
    for (const windowState of steps) {
      // A refused step is retried for up to 3 s before it counts: on macOS a window state lands a moment later
      // (measured 2026-12-19, M9400: a step sent right after "normal" was refused as still minimized).
      let r;
      for (let i = 0; i < 10; i++) {
        r = await cdp(e.ws, 'Browser.setWindowBounds', { windowId, bounds: { windowState } });
        if (!r.error) break;
        await sleep(300);
      }
      if (r.error) refuse('Chrome refused ' + windowState + ' for window ' + windowId + ': ' + r.error.message);
    }
  }
  console.log((minimize ? 'minimized ' : 'restored ') + ids.size + ' window(s) of ' + e.kind + e.port + '.');
}

function nodeRoot() {
  if (process.env.DG_BROWSER_NODE_ROOT) return process.env.DG_BROWSER_NODE_ROOT;
  const r = WIN ? spawnSync('npm root -g', { encoding: 'utf8', windowsHide: true, shell: true })
    : spawnSync('npm', ['root', '-g'], { encoding: 'utf8' });
  return r.status === 0 ? String(r.stdout).trim() : null;
}

function playwrightVersion(root) {
  if (!root) return null;
  const pj = readJson(path.join(root, 'playwright-core', 'package.json'), null);
  return pj ? pj.version : null;
}

async function cmdRun(port, a) {
  const role = needRole(a);
  const e = await liveEntry(port, role);
  if (e.role !== role) refuse('claim number ' + e.port + ' first.');
  const script = a._[2];
  if (!script) refuse('run <port> --role <role> <script> [args...]');
  ensureKeeper(e.port); // a keeper that exited (a browser hiccup, an identity change) is restarted by any use
  const root = nodeRoot();
  if (!playwrightVersion(root)) refuse('playwright-core is not installed globally (npm root: ' + (root || '?') + '). Install it: npm i -g playwright-core');
  const env = Object.assign({}, process.env, {
    BROWSER_ENDPOINT: base(e.port), BROWSER_PORT: String(e.port), BROWSER_ROLE: role,
    BROWSER_NODE_ROOT: root, NODE_PATH: root + (process.env.NODE_PATH ? path.delimiter + process.env.NODE_PATH : ''),
  });
  const r = spawnSync(process.execPath, [script].concat(a.rest || []), { stdio: 'inherit', env });
  process.exitCode = r.status === null ? 1 : r.status;
}

async function cmdList() {
  const { reg } = await refresh();
  const rows = Object.values(reg.entries).sort((x, y) => x.port - y.port);
  if (!rows.length) { console.log('no registered browsers.'); return; }
  for (const e of rows) {
    let tabs = '-';
    if (e.state === 'open') { try { tabs = String((await pages(e.port)).length); } catch { tabs = '?'; } }
    const age = Math.round((now() - e.since) / 60000);
    console.log([e.kind + e.port, e.state, e.role ? whoLabel(reg, e, e.role) + ' = ' + e.role : IDLE, 'session ' + (e.session || '-'), 'since ' + iso(e.since) + ' UTC (' + age + ' min)',
      'tabs ' + tabs, e.note ? 'note: ' + e.note : '', e.why ? 'why: ' + e.why : ''].filter(Boolean).join(' | '));
  }
}

async function cmdDoctor() {
  console.log('node ' + process.version + (+process.versions.node.split('.')[0] >= 22 ? '' : '  ⚠ Node 22 or later is required'));
  const chrome = findChrome();
  console.log('chrome: ' + (chrome || 'NOT FOUND (install Google Chrome; Edge-only machines are not supported in this version)'));
  const root = nodeRoot();
  console.log('playwright-core: ' + (playwrightVersion(root) || 'NOT INSTALLED - npm i -g playwright-core') + ' (npm root ' + (root || '?') + ')');
  const r = ranges();
  console.log('ranges: M ' + r.M.join('-') + ', A ' + r.A.join('-'));
  const excl = excludedPorts();
  for (const k of ['M', 'A']) {
    const busy = [];
    for (let p = r[k][0]; p <= r[k][1]; p++) {
      const e = readRegistry().entries[String(p)];
      if (e && e.state === 'open') continue;
      if (excl.some(([lo, hi]) => p >= lo && p <= hi)) busy.push(p + '(excluded)');
      else if (await isListening(p)) busy.push(p + '(in use)');
    }
    if (busy.length) console.log('  ' + k + ' ports not available: ' + busy.join(', '));
  }
  if (WIN) {
    for (const hive of ['HKLM', 'HKCU']) {
      const q = spawnSync('reg', ['query', hive + '\\SOFTWARE\\Policies\\Google\\Chrome', '/v', 'RemoteDebuggingAllowed'], { encoding: 'utf8', windowsHide: true });
      if (q.status === 0 && /0x0\b/.test(q.stdout)) console.log('⚠ Chrome policy RemoteDebuggingAllowed=0 in ' + hive + ': the debug port is disabled on this machine.');
    }
  }
  const n = interactiveUsers();
  console.log('interactive user sessions: ' + (n === null ? 'unknown' : n) + (n > 1 ? '  ⚠ every one of them can drive an open M browser and read its sign-ins' : ''));
  const procs = safeProcs();
  if (!procs) console.log('⚠ the process list could not be read: every profile counts as in use.');
  else { const blind = procs.filter((p) => !p.cmd).length; if (blind) console.log('note: ' + blind + ' Chrome processes have a command line this user cannot read (another user\'s).'); }
  const { reg } = await refresh();
  for (const e of Object.values(reg.entries)) {
    if (e.state === 'hung') console.log('⚠ ' + e.kind + e.port + ' is hung since ' + iso(e.since) + (e.why ? ': ' + e.why : '') + (e.kind === 'M' ? ' - the owner closes it.' : ''));
  }
}

function cmdUnlock() {
  if (!fs.existsSync(LOCK())) { console.log('no registry lock.'); return; }
  const pid = parseInt(readText(LOCK()), 10);
  if (pid && pidAlive(pid)) refuse('the registry lock belongs to pid ' + pid + ', which is still running; not removed.');
  fs.unlinkSync(LOCK());
  console.log('removed the registry lock of pid ' + (pid || '?') + '.');
}

async function main(argv) {
  if (typeof WebSocket !== 'function' || typeof fetch !== 'function') refuse('this Node has no built-in WebSocket/fetch (Node 22 or later has both).');
  const a = parseArgs(argv);
  const [cmd, port] = a._;
  switch (cmd) {
    case 'open': return cmdOpen(a);
    case 'claim': return cmdClaim(port, a);
    case 'label': return cmdLabel(port, a);
    case 'run': return cmdRun(port, a);
    case 'release': return cmdRelease(port, a);
    case 'close': return cmdClose(port, a);
    case 'minimize': return cmdWindow(port, a, true);
    case 'restore': return cmdWindow(port, a, false);
    case 'list': return cmdList();
    case 'doctor': return cmdDoctor();
    case 'unlock': return cmdUnlock();
    case '_keep': return keep(port);
    case '_listener': { const c = listenerCheck(port, path.resolve(a._[2] || '')); console.log(JSON.stringify(c)); return; }
    default: refuse('usage: see the header of ' + __filename);
  }
}

module.exports = { ownedByBrowserTool, ranges, assignWho, abbrCandidates, projectAbbr, projectRoot };

if (require.main === module) {
  main(process.argv.slice(2)).catch((e) => {
    if (e instanceof Refusal) { console.error('browser: REFUSED - ' + e.message); process.exit(2); }
    console.error('browser: ' + (e && e.stack || e));
    process.exit(1);
  });
}
