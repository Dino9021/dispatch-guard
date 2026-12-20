# 代理用的瀏覽器：有編號、有登記、有標籤（browser 正體中文對照）

> ⚠ **這是給人讀的參考翻譯，不是 skill 本身。**
> skill 只讀同目錄的 [SKILL.md](SKILL.md)，英文版才是唯一有效的依據。
> 英文版更新後這份可能落後；兩邊不一致時以英文版為準。

全部用同一支工具：`node <plugin>/skills/browser/tools/browser.cjs <指令>`
（`<plugin>` 是這個外掛的資料夾；Bash 工具可以直接執行）。需要 Node 22 以上。
設計與擁有者的決定：dispatch-guard repository 的 `Memory/tasks/20261204-083500-browser-standard/ADR.md`。

## 兩種瀏覽器

| | **M**：真人互動 | **A**：全自動 |
|---|---|---|
| 用途 | 擁有者要登入的頁面、真人驗證（CAPTCHA、MFA） | 代理自己能做完的事 |
| 視窗 | 看得到，最大化 | 無頭（`--show` 才顯示） |
| Profile | 永久保留，一個編號一份：一個角色要用的所有登入，多個網站放在同一個瀏覽器 | 每次全新，放在**你自己的**暫存資料夾 |
| 預設範圍 | 9400-9449 | 9450-9499 |
| 誰關 | **預設不關**：`release` 把分頁標成 `閒置`，瀏覽器留著給下一個持有者；擁有者想關才關 | `release` 會關 |

範圍是每台機器自己設的：`~/.claude/dispatch-guard/config.json` 的 `browser_ports`，例如 `{"browser_ports": {"M": "9400-9449", "A": "9450-9499"}}`。

## 規則

1. **不要自己開瀏覽器，也不要讓 Playwright 開。** 不用 `chromium.launch()`，不手動加 `--remote-debugging-port`，這類工作也不用 Playwright MCP。一律用 `open`。（已經有自己啟動程式、而且用範圍**外** port 的專案可以照舊；見下方「其他瀏覽器」。）
2. **先登記再碰。** 一個編號同時只屬於一個角色。`open` 和 `claim` 遇到別的角色持有的編號會拒絕，並說出是誰、從什麼時候開始持有。
3. **別人的編號：先傳訊息給那個角色**（cowork：先查角色，再送訊息）。之後真的必要，才用 `claim <port> --role <你> --take-over "<原因>"`。這會留紀錄，而且之後那個瀏覽器的每個分頁都歸你。
4. **開自己的分頁，只關自己的分頁。** 絕不關 M 瀏覽器或它的第一個分頁，絕不關標著別的角色的分頁。自己持有的 A 瀏覽器用 `release` 關。
5. **瀏覽器的工作一做完就 `release`。**
   - **M**：每個分頁變成 `閒置`，瀏覽器**留著不關**、保持登入，等下一個持有者 `claim`。工具絕不關 M 瀏覽器（擁有者 2026-12-04：「改成用完不要關閉吧! 留著，沒用到的改成閒置，不要開開關關的」；0.84.5 曾改成用完就關，0.84.7 撤回）。只有持有者能釋放；其他人會被拒絕。閒置的視窗不用提示擁有者。
   - **A**：會關掉。
6. **一個角色只用一個 M 瀏覽器：其他網站都在裡面開分頁，不要再開瀏覽器**（擁有者 2026-12-12）。一個 profile 可以同時登入好幾個
   網站（Google、Microsoft……），所以下一個網站就在你已經持有的瀏覽器裡登入，在 `run` 的腳本裡用 `newTab(browser)`（見〈操作〉）
   在背景開分頁。要指名編號：`--port <n>` 或 `--note <文字>`，工具絕不替你挑 M 編號；`--note` 記下擁有者在那裡登入了什麼。
   同一個角色已經持有另一個 M 瀏覽器時，`open --kind M` 和 `claim` 會拒絕。只有同一個網站要登入第二個帳號、又不能跟第一個同時登入時，
   才加 `--second "<原因>"`（記在 `browsers/second-m.log`）。
7. **A 瀏覽器需要 `--scratch <你的暫存資料夾>`**，也就是你的 prompt 第 8 條或 SessionStart 提示給的路徑。profile 會在那裡全新建立。`release` 印出 `profile ready for cleanup: <路徑>` 之後，用 `scratch_clean.py` 刪那個路徑；如果印的是 `STILL IN USE`，就不要清。
8. **絕不把瀏覽器視窗或分頁拉到前景**（擁有者 2026-12-04：視窗跳到前面會打斷正在輸入的文字）。不用 `page.bringToFront()`、不用 CDP 的 `Target.activateTarget`／`Page.bringToFront`、不對 Chrome 下 `open -a` 或 `osascript ... activate`。在背景操作；擁有者要看時自己會切過去。在 macOS 上開啟 M 瀏覽器時可能會跳到前面，擁有者接受這點（那正是他要登入的時候）。**另一個例外（擁有者 2026-12-19）**：dispatch-guard 的用量讀取告訴擁有者它的瀏覽器需要重新登入時（`web_usage.py --show <port>`，每個請求一次、在擁有者送出提示時），會把那個瀏覽器還原，並在 macOS 上帶到最前面，讓擁有者找得到。其他情況一律不行。
9. **除非擁有者要操作，瀏覽器視窗一律縮到最小**（擁有者 2026-12-19：「除非需要使用者互動，否則都縮到最小」、「以後 playwright 也都這樣用」）。在 macOS 上，看得見的視窗會消耗 WindowServer 的連接埠，縮到最小幾乎不耗——2026-12-19 另一個專案的工作階段實測同一個帳號、同樣 22 段的 Gemini 工作：視窗正常 +770，縮到最小 -2，答案一樣完整。縮小不會把任何東西拉到前景，網頁仍回報 `visibilityState: visible`，照常運作。`open` 或 `claim` 之後：`$B minimize <埠號> --role <你的角色>`（縮小那個瀏覽器的每個視窗）。`run` 腳本裡另開新視窗時：
   ```js
   const s = await page.context().newCDPSession(page);
   const { windowId } = await s.send('Browser.getWindowForTarget');
   await s.send('Browser.setWindowBounds', { windowId, bounds: { windowState: 'minimized' } });
   ```
   只有擁有者必須操作時（登入、人機驗證）才還原（`$B restore <埠號> --role <你的角色>`），做完再縮回去。Playwright 測試：用無視窗模式（Playwright 的預設）；一定要有視窗的，同樣縮到最小。
   **透過 CDP 操作瀏覽器時，開分頁一律用 `newTab(browser)`（見〈操作〉），絕不用 `newPage()`。** Playwright 的 `newPage()` 會把縮小的視窗還原、顯示在螢幕上；用 CDP 的 `Target.createTarget` 加 `background: true` 開的分頁，視窗維持縮小，網頁照樣載入、照樣能操作。2026-12-20 在 macOS 27.3、Chrome 159 實測（`Memory/tasks/20261220-074500-newtab-unminimize/findings.md`）：`newPage()` 兩次都讓縮小狀態從 `true` 變 `false`；`background: true` 開了五個分頁並各自瀏覽，全程維持 `true`。`newTab` 用 `Target.createTarget` 回傳的分頁編號找自己的分頁，不抓「下一個冒出來的分頁」：同時有另一個分頁在開時，抓下一個 `page` 事件的寫法 10 次有 6 次抓到別人的分頁，比對編號 10 次 0 次抓錯（0.95.5）。
10. **Playwright 啟動 Chromium 一律開沙箱**（擁有者 2026-12-20：「把 Playwright 一律開沙箱寫進 browser skill」）。沒有特別設定時，Playwright 啟動 Chromium 會加上 `--no-sandbox`（playwright-core 1.63.0：`if (options.chromiumSandbox !== true) chromeArguments.push("--no-sandbox")`）。在 macOS 上，沒有沙箱的分頁程序一收到早期的滑鼠事件就會連上 WindowServer，程序結束後那個連接埠不會還回來。每個測試都會開一個新的分頁程序，所以每個測試約漏 1 個。2026-12-19 在 macOS 27.3、無視窗模式、4 個 worker 實測：每個測試從約 1 個降到約 0 個；某個專案的 196 個測試開沙箱後全部通過，每個測試 2.0 → 0.35（`Memory/tasks/20261219-125631-browser-auto-minimize/findings.md`〈Cause found〉）。
    - 測試：在 `playwright.config.*` 寫 `use: { launchOptions: { chromiumSandbox: true } }`。自己寫了 `launchOptions` 的 project 會整份取代最上層那份（Playwright 合併 `use` 只合併一層），所以那個 project 的 `launchOptions` 也要加 `chromiumSandbox: true`。
    - 自己啟動瀏覽器的腳本（只限第 1 條允許的情況）：`chromium.launch({ chromiumSandbox: true })`。
    - 絕不加 `--no-sandbox`，也不設 `chromiumSandbox: false`。如果因為環境不支援沙箱而啟動失敗（某些 Linux 容器；這時 Playwright 自己的錯誤訊息會建議改成 `chromiumSandbox: false`），停下來告訴擁有者。
    - `open` 開的瀏覽器本來就有沙箱：這支工具從不加 `--no-sandbox`。
    - 開沙箱後，每啟動一次瀏覽器仍約漏 2 個，所以一輪測試要重複使用瀏覽器，不要每個測試開一個。

## 指令

```bash
B="node <plugin>/skills/browser/tools/browser.cjs"
$B list                                                      # 誰拿著什麼——先跑這個
$B open --kind M --role G1 --port 9401 --note "owner@corp"  # M：指名編號（新帳號位）……
$B open --kind M --role G1 --note "owner@corp"              # ……或指名帳號（既有的位）
$B open --kind A --role G1 --scratch "<你的暫存資料夾>"      # A：最小的空編號
$B claim 9401 --role G1                                      # 接上已開著、沒人持有的瀏覽器
$B label 9401 --role G1 [--url-part example.com]             # 把閒置分頁（或符合的分頁）標成你的
$B run 9401 --role G1 my-script.cjs [參數]                   # 操作它（見下）
$B release 9401 --role G1
$B close 9455 --role G1                                      # 只限 A
$B minimize 9401 --role G1                                   # 縮小它的每個視窗（第 9 條）
$B restore 9401 --role G1                                    # 回到原本大小，只在擁有者要操作時；視窗可能跳到前面
$B doctor                                                    # Node、Chrome、playwright-core、port、警告
$B unlock                                                    # 只有拒絕訊息叫你跑時才跑
```

## 操作：`run`

`run` 先檢查你的登記，再執行你的腳本，並帶上這些環境變數：
- `BROWSER_ENDPOINT`（`http://127.0.0.1:<port>`）；
- `BROWSER_PORT`；
- `BROWSER_ROLE`；
- `BROWSER_NODE_ROOT`（全域 npm 根目錄）；
- `NODE_PATH`。

```js
// my-script.cjs
const { chromium } = require('playwright-core');

async function newTab(browser) {   // 在背景開你自己的分頁：newPage() 會把縮小的視窗還原（第 9 條）
  const ctx = browser.contexts()[0];
  const s = await browser.newBrowserCDPSession();
  const { targetId } = await s.send('Target.createTarget', { url: 'about:blank', background: true });
  await s.detach();
  for (let i = 0; i < 100; i++) {          // 用分頁編號找，不抓「下一個冒出來的分頁」（第 4 條）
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
  const page = await newTab(browser);                    // 你自己的分頁
  await page.goto('https://example.com');
  // ……工作……
  await page.close();                                    // 只關自己的分頁
  await browser.close();                                 // 只是斷線，瀏覽器還在
})();
```

- `.mjs` 腳本吃不到 `NODE_PATH`。請寫 `.cjs`，或用 `createRequire(process.env.BROWSER_NODE_ROOT + '/')('playwright-core')`。
- `playwright-core` 是全域 npm 套件（`npm i -g playwright-core`），由 dev-workstation 安裝。沒裝時 `run` 會拒絕，並印出這行安裝指令。

## 分頁名稱

- `[M9401-2 GA3] <網頁標題>` 代表 M 瀏覽器、編號 9401、第 2 個分頁、代號 GA3 的角色在用。
- `[A9455-1 閒置] <網頁標題>` 代表 A 瀏覽器、第 1 個分頁、閒置。
- **「誰在用」只顯示三個字元的代號，不顯示完整角色名稱（0.84.3；0.84.6 起為三個字元）**，分頁再窄也看得到（擁有者 2026-12-04）：
  專案的兩個字母縮寫，加上 1–9、再來 A–Z。縮寫取 repo 資料夾名稱前兩個單字的開頭（`dispatch-guard` DG、`dev-workstation` DW），
  只有一個單字就取前兩個字母（`Game` GA）；跟別的專案重複時，第一個字母不變、依序改用名稱裡後面的字母（DG 被用了就試 DI、DS……）。
  每個專案的縮寫、每個角色的代號都固定；`open` 和 `claim` 會印出代號，`list` 會顯示 `GA3 = Game-G3`。同一個專案超過 35 個角色時，
  才回收最久沒用、而且目前沒在用瀏覽器的代號。
- 第一個分頁在啟動時就標好。之後有個看守程式會把每個新分頁標成持有者的代號（或 `閒置`），換頁後也會把標籤補回來。
- `chrome://` 頁面（例如新分頁）要等它換到一般網頁才標得上。
- **`閒置` 代表沒人在用。** 持有那個瀏覽器的人可以拿閒置分頁來用或關掉；擁有者可以關任何閒置的分頁或視窗。分頁全部是 `閒置` 的 M 視窗是在等下一個持有者：留著、保持登入；擁有者想關才關。

## 要知道的事

- **開著的 M 瀏覽器，它的 port 等於那裡所有已登入帳號的鑰匙。** 這台電腦上的任何程式（包括其他使用者的程式）都能操作它、讀到它的登入資料。有不只一個使用者登入時，`doctor` 和 `open --kind M` 會警告。擁有者已同意這個做法，前提是開發主機只有一個人用。
- **其他瀏覽器不歸這支工具管。** 範圍外的 port 歸 `skills/cowork/tools/browser_tabs.cjs` 管（格式 `[<port>-<n> <角色>]`），兩支工具互相拒絕對方的 port。
  - 絕不要用 0.84.0 **以前**的 `browser_tabs.cjs` 去標範圍內的 port：同一頁上兩種不同的標籤程式會讓整個瀏覽器卡死。
- **hung（卡住）。** 沒回應或關不掉的瀏覽器，在 `list` 裡標成 `hung`。工具什麼都不會強制結束。卡住的 A 瀏覽器會留到它的 Chrome 自己結束；卡住的 M 瀏覽器由擁有者去關。
- **macOS：關掉視窗不會結束 Chrome。** 它會在背景繼續執行、沒有視窗，`list` 會顯示那個 M 編號 `open`、`tabs 0`。擁有者要先讓那個視窗在最前面，再按 ⌘Q 才會結束；之後 `list` 才顯示 `closed`。
- **被拒絕代表規則在運作。** 讀拒絕訊息：它會說是誰持有、缺了哪個參數，或該跑哪個指令。
- **macOS：系統視窗程式 WindowServer 的連接埠（mach port）是有限的，用掉的要登出才會還回來。** 用完時 macOS 會把整個使用者強制登出，所有程式和工作階段都會被關掉。在沒有其他工作的背景下實測（2026-12-18）：每開一個瀏覽器約加 4 個，每個測試約 1.5 個，任何載入 AppKit、PDFKit 或 Quartz 的命令列工具每跑一次約 1 個；重複使用已開的瀏覽器和分頁量不到增加。2026-12-19 在 macOS 27.3 用 Playwright 再量一次：照預設加 `--no-sandbox` 時，每個測試約 1 個、每啟動一次約 4 個；開沙箱（第 10 條）後，每個測試約 0 個、每啟動一次約 2 個。所以整個 run 重複用同一個瀏覽器，不要每個測試或每個 worker 開一個。dispatch-guard 會看這個數字（0.93.4，`guard_windowserver_ports`）：15 萬起提醒所有工作階段，20 萬起要所有工作階段照「全部停下」的做法收工。不擋任何指令（0.93.5）：瀏覽器只占增加量的一小部分，所以跟其他工作一樣只通知。被要求停下時：跑到一半的做完、不開新的，並告訴擁有者需要登出一次。

## 在背景分頁操作（ClassExam 的 CE-1 實測，2026-12-12）

- **背景分頁要明確設定才會當成有焦點。** 擁有者沒在看的分頁裡，上傳、打字、按 Enter 可能沒反應。在腳本裡加：
  `const cdp = await page.context().newCDPSession(page);
  await cdp.send('Emulation.setFocusEmulationEnabled', { enabled: true });`，就能正常操作，視窗也不會跳到前面（規則 8）。
- **兩個腳本連同一個瀏覽器時，會搶下載資料夾。** 每個用 CDP 連上的 Playwright 都會把 Chrome 的下載位置改成它**自己的**暫存資料夾，
  斷線時刪掉；第二個腳本一連上，另一個長時間下載的腳本 `download.saveAs` 就出現 ENOENT。每次下載前自己指定資料夾，再用 id 取檔：
  `const bcdp = await browser.newBrowserCDPSession();
  await bcdp.send('Browser.setDownloadBehavior', { behavior: 'allowAndName', downloadPath: MYDIR, eventsEnabled: true });`，
  等到 `Browser.downloadProgress` 事件的 `state` 是 `'completed'`，取 `MYDIR/<guid>`。
- **點網頁元素，不要點螢幕座標：** `await el.evaluate((e) => e.click())`。用座標點曾經點到廣告。跳出預期外的視窗、或被導到別的網站時就停下來。
