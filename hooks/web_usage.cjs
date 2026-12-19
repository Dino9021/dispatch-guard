// The claude.ai web usage reader's browser half (0.94.0). Node built-ins only (Node 22+: fetch, WebSocket).
// ADR Memory/tasks/20261219-032624-usage-web-cookie/ADR.md (accepted 2026-12-19). Called by hooks/web_usage.py:
//
//   node web_usage.cjs read|reload|signin   < one JSON object on stdin
//     {port, browser_id, target_id, account, org, base, registry, role, setup}
//
// Prints ONE JSON line: {kind, ...}. ⛔ Never an account id, an email, an org id or a cookie: identities are
// compared here, in memory, and only the verdict leaves. The request runs INSIDE the reader's own tab, so the
// browser sends its own cookies - nothing is copied out of it (ADR F5/F6).
'use strict';

const fs = require('fs');
const crypto = require('crypto');

const STEP_MS = 8000;      // one CDP call or HTTP probe
const LOAD_MS = 20000;     // a tab finishing its load
const h = (s) => crypto.createHash('sha256').update(String(s).trim().toLowerCase()).digest('hex');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function withTimeout(p, ms, what) {
  let t;
  return Promise.race([p, new Promise((_, no) => { t = setTimeout(() => no(new Error('timeout ' + what)), ms); })])
    .finally(() => clearTimeout(t));
}

async function getJson(port, p) {
  const r = await withTimeout(fetch('http://127.0.0.1:' + port + p), STEP_MS, p);
  return r.json();
}

function session(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const waiting = new Map();
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
  };
  const ready = withTimeout(new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('ws error')); }), STEP_MS, 'connect');
  const send = (method, params, ms) => withTimeout(new Promise((ok) => {
    const i = ++id;
    waiting.set(i, ok);
    ws.send(JSON.stringify({ id: i, method, params: params || {} }));
  }), ms || STEP_MS, method);
  return { ready, send, close: () => { try { ws.close(); } catch { /* closed */ } } };
}

async function evaluate(s, expr) {
  const r = await s.send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }, LOAD_MS);
  if (r.error) throw new Error('evaluate: ' + r.error.message);
  if (r.result.exceptionDetails) throw new Error('evaluate: page exception');
  return r.result.result.value;
}

// Loaded means THE SITE's page is complete - not merely "complete". ⚠ A new tab starts as about:blank, which is already
// "complete": measured on M9400 2026-12-19 10:13, after the reader's tab was closed, every read ran its fetch on
// about:blank and failed with "page exception" (0.95.1).
async function loaded(s, base) {
  const origin = new URL(base).origin;
  const end = Date.now() + LOAD_MS;
  while (Date.now() < end) {
    try {
      if (await evaluate(s, "location.origin + ' ' + document.readyState") === origin + ' complete') return true;
    } catch { /* navigating */ }
    await sleep(500);
  }
  return false;
}

// The reader's tab says what it is (owner 2026-12-19: 「查詢用的那個瀏覽器分頁名稱有沒有設定容易辨認的名字」), kept by an
// observer that only ADDS the name when it is missing, after the browser tool's own [M<port>-<n> <code>] tag - so the
// two never fight (each acts only on what the other leaves alone; ADR F7 of the browser standard: two observers that
// rewrite each other's title hang a browser). The page sets its own title on every navigation; the name comes back.
const TITLE = 'dispatch-guard 用量 usage';
function titleFix(name) {
  const tag = /^\[[MA]\d+-\d+ [^\]]*\]( |$)/;
  const fix = () => {
    const t = document.title;
    if (t.includes(name)) return;
    const m = t.match(tag);
    const head = m ? (m[0].endsWith(' ') ? m[0] : m[0] + ' ') : '';
    const rest = t.slice(m ? m[0].length : 0);
    document.title = head + name + (rest ? ' · ' + rest : '');
  };
  fix();
  if (!window.__dgUsageTitle) {
    window.__dgUsageTitle = new MutationObserver(fix);
    window.__dgUsageTitle.observe(document.head || document.documentElement, { childList: true, subtree: true, characterData: true });
  }
  return document.title;
}
const nameTab = (s) => evaluate(s, '(' + titleFix.toString() + ')(' + JSON.stringify(TITLE) + ')').catch(() => null);

const out = (o) => { process.stdout.write(JSON.stringify(o) + '\n'); };

// The registry entry and the live browser. null when fine, else the failure kind.
async function checkBrowser(inp) {
  let reg;
  try { reg = JSON.parse(fs.readFileSync(inp.registry, 'utf8')); } catch { return { kind: 'closed' }; }
  const e = reg && reg.entries && reg.entries[String(inp.port)];
  if (!e || e.state !== 'open') return { kind: 'closed' };
  if (e.role !== inp.role) return { kind: 'taken' };
  let live = null;
  try { live = (await getJson(inp.port, '/json/version')).webSocketDebuggerUrl || null; } catch { live = null; }
  if (!live) return { kind: 'closed' };
  if (live !== e.ws) return { kind: 'replaced' };
  return { live };
}

async function pages(port) {
  return (await getJson(port, '/json/list')).filter((t) => t.type === 'page');
}

// The reader's OWN tab (ADR N1): by its id - the browser's first tab, where the owner signed in, since the browser
// is the reader's alone (O2) - else a new background tab; never another tab of the browser.
async function ownTab(inp, live, create) {
  let t = inp.target_id ? (await pages(inp.port)).find((x) => x.id === inp.target_id) : null;
  if (t || !create) return t || null;
  const b = session(live);
  try {
    await b.ready;
    const r = await b.send('Target.createTarget', { url: inp.base + '/settings/usage', background: true });
    if (r.error) throw new Error('createTarget: ' + r.error.message);
    const id = r.result.targetId;
    const end = Date.now() + LOAD_MS;
    while (!t && Date.now() < end) { t = (await pages(inp.port)).find((x) => x.id === id); if (!t) await sleep(300); }
    // Not listed yet: its id still goes back, so the next read finds it instead of opening another (0.95.1).
    if (!t) t = { id, url: '', webSocketDebuggerUrl: null };
  } finally { b.close(); }
  return t;
}

async function minimize(inp, live) {
  const b = session(live);
  try {
    await b.ready;
    const ids = new Set();
    for (const t of await pages(inp.port)) {
      const r = await b.send('Browser.getWindowForTarget', { targetId: t.id });
      if (r.result) ids.add(r.result.windowId);
    }
    // ⚠ Chrome's REPORTED window state is not evidence: measured 2026-12-19 on M9400 (headed, macOS), the window sat
    // in the Dock while getWindowBounds kept answering "maximized" (headless Chrome does the same). So only a refusal
    // Chrome states is reported; the state is not read back.
    let refused = null;
    for (const windowId of ids) {
      const r = await b.send('Browser.setWindowBounds', { windowId, bounds: { windowState: 'minimized' } });
      if (r.error) refused = String(r.error.message).slice(0, 80);
    }
    return refused;
  } finally { b.close(); }
}

async function read(inp) {
  const c = await checkBrowser(inp);
  if (c.kind) return c;
  const t = await ownTab(inp, c.live, true);
  if (!t) return { kind: 'no-tab', browser_id: c.live };
  // ⛔ Every answer from here on carries the tab's id, failures included: a failure without it made the next read
  // open yet another tab - four in ten minutes on M9400, 2026-12-19 (0.95.1).
  const base = { browser_id: c.live, target_id: t.id };
  if (!t.webSocketDebuggerUrl) return Object.assign({ kind: 'not-loaded' }, base);
  try {
    return await readIn(inp, c, t, base);
  } catch (e) {
    return Object.assign({ kind: 'error', why: String(e && e.message || e).slice(0, 120) }, base);
  }
}

async function readIn(inp, c, t, base) {
  const s = session(t.webSocketDebuggerUrl);
  try {
    await s.ready;
    const onSite = String(t.url).startsWith(inp.base + '/');
    // ⛔ 0.95.1 (ADR B4): while the owner may be signing in here (a pending setup or a sign-in request), nothing is
    // navigated - a page on another site (an identity provider's) is left alone, and a claude.ai page is read where it
    // is: the account and usage requests work from any claude.ai page. 0.94.0 sent a pending tab to /settings/usage,
    // away from /login.
    if (inp.signin && !onSite) return Object.assign({ kind: 'signing-in' }, base);
    if (!onSite) {
      await s.send('Page.navigate', { url: inp.base + '/settings/usage' });
      await sleep(500);
    }
    if (!(await loaded(s, inp.base))) return Object.assign({ kind: 'not-loaded' }, base);
    await nameTab(s);
    const acct = await evaluate(s, "fetch('/api/account',{credentials:'include',cache:'no-store'}).then(async (r) => {"
      + " let d = null; try { d = await r.json(); } catch (e) {}"
      + " const a = d && (d.account || d);"
      + " return { status: r.status, uuid: (a && a.uuid) || null,"
      + " orgs: a && Array.isArray(a.memberships) ? a.memberships.map((m) => m && m.organization && m.organization.uuid) : [] }; })");
    if (!acct || acct.status === 401 || acct.status === 403) return Object.assign({ kind: 'not-signed-in' }, base);
    if (acct.status !== 200) return Object.assign({ kind: 'account-http-' + acct.status }, base);
    if (!acct.uuid || h(acct.uuid) !== h(inp.account)) return Object.assign({ kind: 'account' }, base);
    if (!acct.orgs.filter(Boolean).map(h).includes(h(inp.org))) return Object.assign({ kind: 'org' }, base);
    const u = await evaluate(s, "fetch('/api/organizations/' + encodeURIComponent(" + JSON.stringify(String(inp.org))
      + ") + '/usage',{credentials:'include',cache:'no-store'}).then(async (r) => {"
      + " let d = null; try { d = await r.json(); } catch (e) {} return { status: r.status, data: d }; })");
    // A window that will not minimize is not a failed read; it is reported beside the result.
    let minimizeRefused = null;
    if (inp.setup) { try { minimizeRefused = await minimize(inp, c.live); } catch (e) { minimizeRefused = String(e.message).slice(0, 80); } }
    if (!u || u.status !== 200) return Object.assign({ kind: 'usage-http-' + (u && u.status) }, base);
    const d = u.data;
    if (!d || typeof d !== 'object' || !d.five_hour || !d.seven_day) return Object.assign({ kind: 'shape' }, base);
    const asOf = d.seven_day_breakdown && d.seven_day_breakdown.as_of;
    const data = {};
    for (const k of Object.keys(d)) if (k !== 'seven_day_breakdown') data[k] = d[k];
    return Object.assign({ kind: 'ok', as_of: asOf || null, data }, base, minimizeRefused ? { minimize_refused: minimizeRefused } : {});
  } finally { s.close(); }
}

async function reload(inp) {
  const c = await checkBrowser(inp);
  if (c.kind) return c;
  // 0.95.2: its own tab gone -> ONE new background tab, and its id goes back (as a read does). Measured 2026-12-19 on
  // M9400: a reader whose account was not the current one never read, so nothing ever replaced its closed tab and
  // every keep-alive answered no-tab. Its first load is the keep-alive. Another tab is still never touched.
  const t = await ownTab(inp, c.live, true);
  if (!t) return { kind: 'no-tab', browser_id: c.live };
  const base = { browser_id: c.live, target_id: t.id };
  if (!t.webSocketDebuggerUrl) return Object.assign({ kind: 'not-loaded' }, base);
  const s = session(t.webSocketDebuggerUrl);
  try {
    await s.ready;
    if (t.id !== inp.target_id) {
      if (!(await loaded(s, inp.base))) return Object.assign({ kind: 'not-loaded' }, base);
      await nameTab(s);
      return Object.assign({ kind: 'reloaded', opened: true }, base);
    }
    if (await evaluate(s, 'document.hasFocus()') === true) return { kind: 'focused', browser_id: c.live, target_id: t.id };
    await s.send('Page.reload', { ignoreCache: false });
    await sleep(500);
    await loaded(s, inp.base);
    await nameTab(s);
    return { kind: 'reloaded', browser_id: c.live, target_id: t.id };
  } finally { s.close(); }
}

async function signin(inp) {
  const c = await checkBrowser(inp);
  if (c.kind) return c;
  const t = (await pages(inp.port))[0];
  if (!t) return { kind: 'no-tab', browser_id: c.live };
  const s = session(t.webSocketDebuggerUrl);
  try {
    await s.ready;
    await s.send('Page.navigate', { url: inp.base + '/login' });
    await sleep(500);
    await loaded(s, inp.base);
    await nameTab(s);
    return { kind: 'ok', browser_id: c.live, target_id: t.id };
  } finally { s.close(); }
}

(async () => {
  const mode = process.argv[2];
  const inp = JSON.parse(fs.readFileSync(0, 'utf8'));
  inp.base = String(inp.base || 'https://claude.ai').replace(/\/+$/, '');
  const fn = { read, reload, signin }[mode];
  if (!fn) { out({ kind: 'usage' }); process.exit(2); }
  out(await fn(inp));
})().catch((e) => {
  // The message is ours (a timeout, a CDP error), never page content.
  out({ kind: 'error', why: String(e && e.message || e).slice(0, 120) });
});
