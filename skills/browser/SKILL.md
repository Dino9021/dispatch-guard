---
name: browser
description: "How an agent opens, shares and drives a browser - Playwright, Chrome, a page the owner must sign in to, a human check, or any automated web work. Numbered browsers from a per-machine range, claimed by one role at a time, every tab named like [M9401-2 G1]. Use it BEFORE launching or attaching to any browser, before using Playwright, and whenever another session may be using a browser on this machine."
---

# Browsers for agents: numbered, claimed, labelled

One tool does all of it: `node <plugin>/skills/browser/tools/browser.cjs <command>`
(`<plugin>` is this plugin's folder; the Bash tool can run it as is). Node 22 or later.
Design and the owner's decisions: `Memory/tasks/20261204-083500-browser-standard/ADR.md` in the dispatch-guard repository.

## The two kinds

| | **M** - human-interactive | **A** - automatic |
|---|---|---|
| For | pages the owner signs in to, human checks (CAPTCHA, MFA) | everything an agent can do alone |
| Window | visible, maximized | headless (`--show` to see it) |
| Profile | kept for ever, one per number: the sign-ins one role uses, several sites in one browser | fresh each time, in YOUR scratch folder |
| Default range | 9400-9449 | 9450-9499 |
| Who closes it | **nobody by default**: `release` labels its tabs `閒置` and it stays open for the next holder; the owner closes it if they want | `release` closes it |

Ranges are per machine: `browser_ports` in `~/.claude/dispatch-guard/config.json`, e.g. `{"browser_ports": {"M": "9400-9449", "A": "9450-9499"}}`.

## The rules

1. **Never launch a browser yourself, and never let Playwright launch one.** No `chromium.launch()`, no `--remote-debugging-port` by hand, no Playwright MCP for this work. Use `open`. (A project that already runs its own launcher on ports OUTSIDE the ranges may keep it; see "Other browsers" below.)
2. **Claim before you touch.** One role holds a number at a time. `open` and `claim` refuse a number another role holds, and say who holds it and since when.
3. **Someone else's number: message that role first** (cowork: look the role up, then send). Only after that, and only if you must, use `claim <port> --role <you> --take-over "<why>"`. It is logged, and you then own every tab in that browser.
4. **Open your own tab and close only your own tab.** Never close an M browser or its first tab. Never close a tab labelled with another role. An A browser you hold closes with `release`.
5. **Release as soon as your browser work is done.**
   - **M:** every tab becomes `閒置` and the browser STAYS OPEN, signed in, for its next holder (`claim` it). The tool never closes an M browser (owner 2026-12-04: 「改成用完不要關閉吧! 留著，沒用到的改成閒置，不要開開關關的」; 0.84.5 closed it, 0.84.7 reverted that). Only the holder can release it; anyone else is refused. Do not prompt the owner about idle windows.
   - **A:** it closes.
6. **One role, ONE M browser: every other site is a TAB in it, not another browser** (owner 2026-12-12). One profile holds
   several sites' sign-ins at once (Google, Microsoft, ...), so sign in to the next site in the browser you already hold
   and open it as a background tab with `newTab(browser)` (under "Driving") in your `run` script. Name the number: `--port <n>` or
   `--note <text>`; the tool never picks an M number for you, and `--note` records what the owner signed in there.
   `open --kind M` and `claim` refuse a role that already holds another M browser. Only when the same site needs a
   second account that cannot sign in beside the first, add `--second "<why>"` (logged to `browsers/second-m.log`).
7. **An A browser needs `--scratch <your scratch folder>`.** That is rule 8 of your prompt, or the SessionStart note. Its profile is created there fresh. After `release` prints `profile ready for cleanup: <path>`, delete that path with `scratch_clean.py`. If it prints `STILL IN USE`, do not clean it.
8. **Never bring a browser window or tab to the front** (owner 2026-12-04: a window that jumps forward interrupts what they are typing). No `page.bringToFront()`, no CDP `Target.activateTarget` / `Page.bringToFront`, no `open -a` or `osascript ... activate` on Chrome. Work in the background; the owner switches to the window when they want it. Opening an M browser may come forward on macOS; the owner accepted that (it is when they sign in). **One more exception (owner 2026-12-19):** when dispatch-guard's usage reader tells the owner that its browser needs a sign-in (`web_usage.py --show <port>`, once per request, at the owner's prompt), it restores that browser and on macOS brings it to the front, so the owner can find it. Nothing else may.
9. **Keep every browser window minimized unless the owner has to use it** (owner 2026-12-19: 「除非需要使用者互動，否則都縮到最小」, 「以後 playwright 也都這樣用」). A visible window costs WindowServer mach ports on macOS; a minimized one almost none - measured 2026-12-19 by another project's session on one 22-part Gemini step, same account and work: window normal +770 ports, minimized -2, answers identical. Minimizing does not bring anything forward, and the page still reports `visibilityState: visible`, so it keeps working. After `open` or `claim`: `$B minimize <port> --role <you>` (every window of that browser). Inside a `run` script that opens a new window:
   ```js
   const s = await page.context().newCDPSession(page);
   const { windowId } = await s.send('Browser.getWindowForTarget');
   await s.send('Browser.setWindowBounds', { windowId, bounds: { windowState: 'minimized' } });
   ```
   Restore it (`$B restore <port> --role <you>`) only while the owner must act - a sign-in, a human check - and minimize it again after. Playwright test runs: headless (Playwright's default); a run that must be headed minimizes its windows the same way.
   **Open a tab with `newTab(browser)` (under "Driving"), never `newPage()`, in a browser over CDP.** Playwright's `newPage()` un-minimizes the window and shows it on screen; a tab opened with CDP `Target.createTarget` and `background: true` leaves it minimized, and the page loads and works the same. Measured 2026-12-20 on macOS 27.3, Chrome 159 (`Memory/tasks/20261220-074500-newtab-unminimize/findings.md`): `newPage()` minimized `true -> false` twice; `background: true` stayed `true` through five tabs and their navigations. `newTab` finds its tab by the id `Target.createTarget` returns, not as "the next new tab": with another tab opening at the same moment, taking the next `page` event returned the other tab 6 times in 10, matching the id 0 in 10 (0.95.5).
10. **Playwright always launches Chromium with its sandbox on** (owner 2026-12-20: 「把 Playwright 一律開沙箱寫進 browser skill」). Unless told otherwise, Playwright launches Chromium with `--no-sandbox` (playwright-core 1.63.0: `if (options.chromiumSandbox !== true) chromeArguments.push("--no-sandbox")`). On macOS an unsandboxed renderer that receives an early mouse event connects to WindowServer, and the port is not given back when the renderer exits. Every test gets a new renderer, so that is about one port per test. Measured 2026-12-19 on macOS 27.3, headless, 4 workers: about 1 -> about 0 ports per test; one project's 196 tests all passed with the sandbox on, 2.0 -> 0.35 per test (`Memory/tasks/20261219-125631-browser-auto-minimize/findings.md`, "Cause found").
    - Test runs, in `playwright.config.*`: `use: { launchOptions: { chromiumSandbox: true } }`. A project that sets its own `launchOptions` replaces the top-level one whole (Playwright merges `use` one key deep), so that project's `launchOptions` needs `chromiumSandbox: true` too.
    - A script that launches a browser itself (only where rule 1 allows it): `chromium.launch({ chromiumSandbox: true })`.
    - Never pass `--no-sandbox` or `chromiumSandbox: false`. If a launch fails because the sandbox is unavailable (some Linux containers; Playwright's own error then suggests `chromiumSandbox: false`), stop and tell the owner.
    - Browsers from `open` are already sandboxed: this tool never passes `--no-sandbox`.
    - A launch still costs about 2 ports with the sandbox on, so a run reuses its browser rather than launching one per test.

## Commands

```bash
B="node <plugin>/skills/browser/tools/browser.cjs"
$B list                                                      # who holds what - run this first
$B open --kind M --role G1 --port 9401 --note "owner@corp"  # M: name the number (new slot) ...
$B open --kind M --role G1 --note "owner@corp"              # ... or the account (existing slot)
$B open --kind A --role G1 --scratch "<your scratch dir>"    # A: the lowest free number
$B claim 9401 --role G1                                      # attach to an open, unheld browser
$B label 9401 --role G1 [--url-part example.com]             # take idle tabs (or matching ones) as yours
$B run 9401 --role G1 my-script.cjs [args]                   # drive it (below)
$B release 9401 --role G1
$B close 9455 --role G1                                      # A only
$B minimize 9401 --role G1                                   # every window of it (rule 9)
$B restore 9401 --role G1                                    # its own size, only while the owner must act; may come forward
$B doctor                                                    # Node, Chrome, playwright-core, ports, warnings
$B unlock                                                    # only when a refusal tells you to
```

## Driving: `run`

`run` checks your claim, then runs your script with:
- `BROWSER_ENDPOINT` (`http://127.0.0.1:<port>`);
- `BROWSER_PORT`;
- `BROWSER_ROLE`;
- `BROWSER_NODE_ROOT` (the global npm root);
- `NODE_PATH`.

```js
// my-script.cjs
const { chromium } = require('playwright-core');

async function newTab(browser) {   // your own tab, opened in the background: newPage() un-minimizes the window (rule 9)
  const ctx = browser.contexts()[0];
  const s = await browser.newBrowserCDPSession();
  const { targetId } = await s.send('Target.createTarget', { url: 'about:blank', background: true });
  await s.detach();
  for (let i = 0; i < 100; i++) {          // find the tab by its id, not "the next new tab" (rule 4)
    for (const p of ctx.pages()) {
      const c = await ctx.newCDPSession(p);
      const { targetInfo } = await c.send('Target.getTargetInfo');
      await c.detach();
      if (targetInfo.targetId === targetId) return p;
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('newTab: tab ' + targetId + ' did not appear');
}

(async () => {
  const browser = await chromium.connectOverCDP(process.env.BROWSER_ENDPOINT);
  const page = await newTab(browser);                    // your own tab
  await page.goto('https://example.com');
  // ... work ...
  await page.close();                                    // only your own tab
  await browser.close();                                 // disconnects; the browser stays
})();
```

- An `.mjs` script cannot use `NODE_PATH`. Write `.cjs`, or use `createRequire(process.env.BROWSER_NODE_ROOT + '/')('playwright-core')`.
- `playwright-core` is a global npm package (`npm i -g playwright-core`). dev-workstation installs it. `run` refuses with that command when it is missing.

## Tab names

- `[M9401-2 GA3] <page title>` means an M browser, number 9401, tab 2, used by the role whose code is GA3.
- `[A9455-1 閒置] <page title>` means an A browser, tab 1, idle.
- **The "who" part is a 3-character code, never the full role (0.84.3; 3 characters since 0.84.6)**, so a narrow tab
  still shows it (owner 2026-12-04): the project's 2-letter abbreviation, then 1-9 and A-Z. The abbreviation is the
  initials of the repository folder's first two words (`dispatch-guard` DG, `dev-workstation` DW) or the first two
  letters of a one-word name (`Game` GA); when another project already has it, the first letter stays and the next
  letters of the name are tried (DG taken -> DI, DS, ...). Each project keeps its abbreviation and each role its code;
  `open` and `claim` print the code, and `list` shows `GA3 = Game-G3`. Only past 35 roles in one project is the least
  recently used code not on a browser recycled.
- The first tab is labelled at launch. A keeper labels every new tab with the holder's code (or `閒置`) and puts the label back after a navigation.
- `chrome://` pages, such as a new tab page, cannot be labelled until they navigate to a web page.
- **`閒置` means nobody is using it.** The holder of that browser may reuse or close an idle tab. The owner may close any idle tab or window. An M window with every tab `閒置` is waiting for its next holder: it stays open and signed in; the owner closes it only if they choose.

## Things to know

- **An open M browser's port is a key to every account signed in there.** Any program on this machine can drive it and read its sign-ins, other users' programs included. `doctor` and `open --kind M` warn when more than one user is logged on. The owner accepted this for single-user development hosts.
- **Other browsers are not this tool's business.** A port outside the ranges is for `skills/cowork/tools/browser_tabs.cjs` (format `[<port>-<n> <role>]`). The two tools refuse each other's ports.
  - Never aim `browser_tabs.cjs` from a plugin OLDER than 0.84.0 at a port in the ranges. Two different label scripts on one page hang the whole browser.
- **Hung.** A browser that does not answer, or does not close, is marked `hung` in `list`. The tool never kills anything. An A browser that is hung stays until its Chrome exits. A hung M browser is the owner's to close.
- **macOS: closing the window does not quit Chrome.** It keeps running with no window, and `list` shows the M number `open` with `tabs 0`. The owner ends it with Cmd+Q, with that window in front; then `list` shows `closed`.
- **Refusals are the rule working.** Read the message. It names the holder, the missing argument, or the command that fixes it.
- **macOS: WindowServer has a finite pool of mach ports, and nothing gives them back until a logout.** At the limit macOS logs the whole user out, killing every app and every session. Measured on a clean background (2026-12-18): each browser launch adds about 4, each test about 1.5, and any command-line tool that loads AppKit, PDFKit or Quartz about 1 per run; reusing an open browser and its pages adds nothing measurable. Measured again 2026-12-19 on macOS 27.3 with Playwright: with its default `--no-sandbox`, about 1 per test and about 4 per launch; with the sandbox on (rule 10), about 0 per test and about 2 per launch. So reuse one browser for a whole run rather than launching one per test or per worker. dispatch-guard watches the count (0.93.4, `guard_windowserver_ports`): from 150 000 every session is warned, from 200 000 every session is told to stop the "everyone stop" way. Nothing is refused (0.93.5): browser work was a minority of the growth, so it is told, like everything else. When told to stop: finish what is running, start nothing new, and tell the owner a logout is needed.

## Working in a background tab (measured by ClassExam's CE-1, 2026-12-12)

- **A background tab acts as focused only when told to.** Uploads, typing and Enter can fail in a tab the owner is not
  looking at. In your script: `const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setFocusEmulationEnabled', { enabled: true });` - then it works, and nothing comes to the
  front (rule 8).
- **Two scripts on one browser fight over the download folder.** Every Playwright client that connects over CDP points
  Chrome's downloads at ITS OWN temporary folder, deleted when it disconnects; a second script connecting made a
  long-running downloader's `download.saveAs` fail with ENOENT. Set the folder yourself right before each download and
  collect the file by its id: `const bcdp = await browser.newBrowserCDPSession();
  await bcdp.send('Browser.setDownloadBehavior', { behavior: 'allowAndName', downloadPath: MYDIR, eventsEnabled: true });`
  then wait for a `Browser.downloadProgress` event with `state: 'completed'` and take `MYDIR/<guid>`.
- **Click the element, not a screen position:** `await el.evaluate((e) => e.click())`. A positional click once landed on
  an ad overlay. Stop on an unexpected popup or a navigation to another site.
