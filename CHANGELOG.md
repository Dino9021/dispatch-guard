<!-- One file, two languages: Traditional Chinese first, English second - the same rule
     README.md follows, and for the same reason: a translation nobody can see beside its
     original is a translation nobody updates. -->

> 🇹🇼 **正體中文（本節）** ｜ 🇬🇧 **[English](#changelog-english)**

# 版本紀錄

⭐ **README 和 PROTOCOL.md 只描述「現在」。** 什麼時候變的、為什麼變，寫在這裡。
完整的理由在每一個 commit 的訊息裡；`git log` 是唯一的權威。

---

## ⛔ 安全公告 — 0.4.0 到 0.6.0 什麼都沒在強制

**受影響：** 0.4.0、0.4.1、0.5.0、0.5.1、0.6.0。**修正於 0.7.0。**

那五個版本裡 `keep_clock_running()` 用到一個沒有被綁定的名字。`NameError` 從 `main()`
**所有事件分支之前**那一行往外拋，最上層處理器以 0 結束而且不印任何東西 ——
⛔ **一個什麼都不印的 hook 等於批准了那次呼叫。**

⇒ session 沒有被蓋章，gate 整段走勸告分支：用量到 STOP 也照樣派工、背景派工不擋、
計畫檢查不做。三個自我檢查全程是綠的，因為它們只測了決策函式、從來沒有呼叫真正的函式。

**怎麼確認自己中招過：** `.claude/dispatch-gate.log` 或 `%TEMP%\dispatch-gate-error.log`
裡有沒有這一行。

```
GATE-ERROR NameError("name 'now' is not defined")
```

**怎麼修：** 更新到 0.7.0 以上，然後開一個新 session。

---

## 0.99.1

- **換帳號後先強制查一次用量，還是查不到才開瀏覽器**（擁有者 2026-12-26：「如果發現更換帳號的時候，要跑一次 usage.py --fetch-now --force…只有在…還是讀不到，被 block，才要開瀏覽器」）。
  原因：換帳號後第一次查詢常被拒（403），存著的數字和等待時間都還是舊帳號的，一兩分鐘內助理就來問要不要開瀏覽器（這台 Mac 在 12-22 和 12-24 各發生一次）。
  - skill `takeover` 三種接手方式都加了這一步；「請大家接手繼續」時由帶頭的 session 查一次，其他的不重複查。
  - 掛鉤在強制查詢失敗之前，不再問要不要開瀏覽器，也不把用量瀏覽器的視窗叫出來。失敗紀錄只對當時的帳號、那一段失敗期間有效。
  - 數字屬於別的帳號時，`--verdict` 會直接寫出該執行的指令；這個帳號已經強制查過而失敗時就不再寫，免得每個 session 各查一次。
- **修正：** `"web_usage": "off"` 時，先前沒完成的瀏覽器登入要求不會再跳出來。

---

## 0.99.0

- **磁碟空間：外掛只提醒，由各專案的 session 自己清理**（擁有者 2026-12-26：「dispatch-guard plugin 本身只做提醒…刪除工作留給個專案 session 做」）。
  - **剩 30%、20% 以下：** 每個 session 各提醒一次，請它清自己專案的殘留；沒東西可清就警告擁有者。
  - **剩 10% 以下：** 要求 session 清不出空間時寫好 `HANDOFF.md` 並停止作業；每小時再提醒一次。不擋任何動作。
  - 看的是專案、`~/.claude`、`~/.codex` 和 `scratch_root` 所在的磁碟。設定：`disk_note`、`disk_warn_pct`、`disk_stop_pct`。
- **新工具 `codex_clean.py`：清掉目前這個專案的 Codex 舊對話和舊圖。** 預設只列出，加 `--delete` 才刪。每個帳號保留最近 3 個有紀錄的日子，圖片 3 天沒動才刪；
  別的專案的、你自己在 Codex 裡的對話、agent 開頭而後來有人接著講的對話、看不出是誰的都不動。
- ⚠ **移除 0.97.0 的自動刪除。** `scratch_emergency`、`temp_expire`、`temp_expire_dirs`、`temp_expire_days`、`scratch_low_gib`、`scratch_target_gib`、`scratch_min_age_days`
  和 `scratch_expire.py` 都沒有了；設定檔裡還留著不會出錯，但不再有作用。設成 `"delete"` 的電腦會在畫面上看到一次說明。
- **`/fork` 複製出來的 session 自動改回原名，並可以一句話請大家接手**（擁有者 2026-12-26：「請讓這種情況讓主控自動找到大家，並且讓大家的 Session Name 自動改回 {SessionName}」）。
  - 「<名稱> (fork)」和「<名稱> (fork 2)」會變回「<名稱>」，前提是沒有其他開著的 session 用這個名稱；舊視窗還開著就先不改，並請你關掉。你自己改的名稱優先。
  - 在一個 session 說「請大家接手繼續」：它用新的 `takeover.py everyone` 找出這個專案開著的 session，逐一轉達，並回報哪些角色沒有開視窗。
  - 名稱含空格、中文或 `.` 的不會自動改回。ADR `Memory/tasks/20261226-101500-fork-takeover/`。
- **規範：** Codex 的回答和圖片，呼叫一結束就要複製到專案裡；不論什麼原因要求 session 停下來，都要同時要求寫 `HANDOFF.md`。
- ADR `Memory/tasks/20261226-092738-codex-log-prune/`。

---

## 0.98.0

- **擋下會殺到 VS Code 的 `pkill`／`killall`（新檢查 `guard_process_kill`）**（擁有者 2026-12-25：「要」）。當天一個 session 為了停掉一個卡住的
  `cat`，執行了 `pkill -f 'cat$' -u $(id -u) -n`。macOS 讀到第一個比對文字後就不再讀選項，所以 `-u`、`501`、`-n` 也被當成比對文字，
  這台 Mac 的 VS Code 視窗全部被關掉，裡面的 session 也一起中斷。
  - **選項寫在比對文字後面：** 一律擋下。
  - **會殺到 VS Code：** 執行前先用 `pgrep`（只查詢、不送訊號）和 `ps` 查會殺到誰，裡面有 VS Code 的程序就擋下。
  - 擋下時會告訴 agent 改用 `pgrep -fl` 列出來確認，再用 `kill <PID>` 只停自己的那一個。
  - 查不出來時（例如比對文字來自無法得知的變數）放行並記在紀錄裡。
  - **沒有涵蓋：** `kill $(pgrep …)`、`pgrep … | xargs kill`、`bash -c '…'`、腳本裡的 `pkill`、Windows 的 `taskkill` 和 `Stop-Process`，以及誤殺 VS Code 以外的程式。
  - 關閉：`guard_process_kill: false`。ADR `Memory/tasks/20261225-140426-pkill-guard/`。

---

## 0.97.0

- **暫存碟不再無限長大：任務結束由 session 自己清，快滿時才由程式刪**（擁有者 2026-12-25：「我的想法是 plugin 有個 hook 或是什麼機制能讓
  session 作業期間自己發現需要清暫存而自己去檢查哪些要留哪些可以刪除，然後執行清理」）。
  - **更新後不會自動刪除任何東西。** 兩種自動刪除預設都是 `"list"`（只寫清單），要在這台電腦自己的 `config.json` 改成 `"delete"` 才會刪；
    專案裡的設定檔不能打開它。
  - **平常：** 設了 `scratch_root` 的電腦，session 寫下任務的 `HANDOFF.md` 或 `RESULT.md` 時，會收到那個任務留下的暫存清單（100 MiB 以上）
    和處理步驟：證據先複製、要留的放標記、其餘刪掉。`scratch_note: false` 關掉。
  - **快滿時：** 每小時檢查一次，暫存碟剩不到 30 GiB 就先通知每個 session，並在擁有者的畫面顯示一行。第一次通知滿一小時還是不足，而且設定為 `"delete"`，才從最久沒動的開始刪
    3 天沒人碰的子任務暫存，直到剩 50 GiB。刪了 20 GiB 卻沒騰出空間時會停手並告訴你。沒有 session 在執行時，不會檢查也不會刪。
  - **保留標記：** 在資料夾裡放一個名為 `.dispatch-guard-keep` 的空檔案就不會被刪，`scratch_clean.py` 也會拒絕刪它。
  - **系統暫存資料夾：** `temp_expire_dirs` 可以列出要清的資料夾（預設沒有），7 天沒人碰的項目才整個刪；還有新檔案的資料夾整個不動。
  - `scratch_clean.py` 新增 `--unit`，可以刪整個子任務資料夾（只限 `scratch_root` 底下）；遇到掛載在裡面的其他磁碟會停下，不會刪進去；
    顯示的大小改成實際佔用的空間。
  - 查看：`scratch_expire.py --status`、`--dry-run`（只列出、不刪）。
  - **修正：** 用一個指令寫出很大的單行檔案（例如 50 KB 的壓縮 HTML）時，hook 會多花 8.7 秒檢查它是不是寫了 `HANDOFF.md`；現在不到 0.01 秒。
  - ADR `Memory/tasks/20261225-120541-cache-disk-expiry/`。

---

## 0.96.0

- **同一時間只讓一個 session 重開 claude-mem（新檢查 `guard_claude_mem_restart`）**（擁有者 2026-12-22：「做一個登記或 flag
  檔，要幫忙重開 claude-mem 的人先去登記或建立那個檔，其他人根據那個檔案的時間估算如果是最近建立的就代表有人在處理了，就不要處理」）。
  2026-12-22 claude-mem 的登入到期後，它的提示叫每個開著的 session 都去執行 `npx claude-mem restart`，兩分鐘內重開了 5 次；最後
  一次強制收尾後 27 毫秒，VS Code 跑 Claude Code 的擴充主機當掉（code 11），那個視窗的 Claude 分頁全部斷線。只發生過一次，原因
  沒有證實，擁有者決定先擋住這種同時重開。
  - 每台電腦一個登記檔 `~/.claude/dispatch-guard/claude-mem-restart.json`。第一個執行 `claude-mem restart` 或 `stop` 的 session
    會被放行，gate 同時替它登記；5 分鐘內其他 session 的 `restart`、`stop` 會被擋下，訊息寫明誰在幾點登記、一分鐘後用
    `npx claude-mem status` 確認、幾點之後還沒好可以自己重開，以及登入過期時重開沒用、要請擁有者 /login。`start`、`status`
    不擋。登記的 session 自己（含它的子代理）不擋。
  - 認得的寫法：`claude-mem`（任何路徑）、`npx`/`bunx`/`pnpx`、`npm|pnpm exec|dlx`（可帶選項與 `@版本`）、`worker restart`
    別名，以及用 `node`/`bun` 執行 `worker-service.cjs`、`claude-mem-launcher.cjs`。只看指令本身，`grep "claude-mem restart"`
    這類只是提到的指令不算。PowerShell 的 `& npx …` 與沒加引號的 `C:\…` 路徑也認得。
  - 登記檔一次寫好內容再放上去（硬連結），兩個 session 同時登記只會有一個成功；取代過期登記時有短暫的鎖。檔案暫時被別人
    占用時最多重試 1 秒，還是不行才放行並記錄。開關關掉時不寫登記檔。0.95.0 的鑰匙圈自動修復也會先登記，別人正在重開時改為延後（記錄 `CLAUDE-MEM-HEAL deferred`）。
  - Windows 審查時實測（NTFS，8 個程序同一瞬間登記，已有過期登記）：原本 300 輪中有 271 輪 8 個全部放行，修正後每輪都只放行 1 個。
  - 沒有涵蓋：`cmd /c` 包起來的指令、`npx --package claude-mem …`、直接呼叫 claude-mem 的 HTTP 管理介面、用 `kill` 結束程式、人在終端機自己打的指令、claude-mem 自己內部的重開。
  - ADR `Memory/tasks/20261222-213623-claude-mem-restart-lock/`。
- **新增 `Tools/ShowClaudeCodePricing.sh`**：價格表腳本的 macOS / Linux 版（POSIX sh）。macOS 的 `/bin/sh` 和 `dash` 實測過，
  真正的 Linux 機器還沒測。

---

## 0.95.5

- **browser skill 的 `newTab` 改用分頁編號找自己的分頁**（DispatchGuard-Win 審 0.95.4 時指出；擁有者 2026-12-20 選「甲 現在修，
  改用分頁編號比對」）。0.95.4 的 `newTab` 抓「下一個冒出來的分頁」，同時有彈出視窗或同一角色另一支程式在開分頁時會抓錯，之後
  `page.close()` 就關到別的分頁（違反第 4 條）。實測 2026-12-20，每次都讓另一個分頁同時開：舊寫法 10 次抓錯 6 次，比對
  `Target.createTarget` 回傳的編號 10 次 0 次抓錯，視窗全程維持縮小。只改文件（英文、中文）。

---

## 0.95.4

- **browser skill：開分頁改用背景分頁 `newTab(browser)`，不再用 `newPage()`**（擁有者 2026-12-20 回報 M9402 一直跳出來，選
  「甲 先驗證再修」）。原本第 6 條和〈操作〉的範例都教 `browser.contexts()[0].newPage()`；2026-12-20 在 macOS 27.3 實測，它會把
  縮小的視窗還原、顯示在螢幕上（兩次都是），違反第 9 條。改用 CDP `Target.createTarget` 加 `background: true`，視窗維持縮小，
  網頁照常載入。第 9 條加一句說明，範例換成 `newTab` 輔助函式，`open` 拒絕第二個 M 瀏覽器時的訊息也改指向它。

---

## 0.95.3

- **browser skill 第 10 條：Playwright 啟動 Chromium 一律開沙箱**（擁有者 2026-12-20：「把 Playwright 一律開沙箱寫進 browser
  skill」）。Playwright 預設用 `--no-sandbox` 啟動 Chromium；在 macOS 上，沒有沙箱的分頁程序一收到滑鼠事件就連上 WindowServer，
  程序結束後連接埠不還，每個測試約漏 1 個。2026-12-19 在 macOS 27.3 實測：設定 `launchOptions: { chromiumSandbox: true }` 後每個
  測試約 0 個，某個專案的 196 個測試全部通過（2.0 → 0.35）；每啟動一次瀏覽器仍約 2 個（關沙箱時約 4 個）。只改文件（英文、中文）。

---

## 0.95.2

- **讀用量瀏覽器的分頁不見時，「重新整理保持登入」會自己補開一個分頁**（擁有者 2026-12-19 選「甲 修程式並清分頁」）。實測
  2026-12-19：M9400 屬於目前沒在用的帳號，所以從來不讀用量；它的分頁早上被關掉後，沒有任何動作會補開，每次保持登入都回報
  `no-tab`，等於沒在保持登入。現在保持登入發現自己的分頁不見時，在背景開一個（只開一個）並記住，下次沿用；其他分頁照舊不碰。

---

## 0.95.1

- **每個 Claude Code 帳號有自己的讀用量瀏覽器**（擁有者 2026-12-19：「我傾向用不同 profile 開不同瀏覽器，這樣不同瀏覽器可以記住
  不同的帳號」、「這樣，plugin 必須要記住哪一個帳號用哪一個瀏覽器」）。外掛記住每個帳號用哪一個編號的瀏覽器
  （`web-readers.json`，只存帳號的雜湊），永遠用 Claude Code 現在登入的那個帳號的瀏覽器讀。換到一個還沒有瀏覽器的帳號時，助理
  會問要不要替它另外開一個；`--setup --port <n>` 可以把一個已經開著、登入好的讀用量瀏覽器指定給現在的帳號。0.94.0 的設定會
  自動搬過來，舊檔不再寫入，所以退回 0.95.0 也還能用。每個帳號的瀏覽器都照常 25-35 分鐘重新整理一次。
- **瀏覽器登入的帳號不對、或登出了，會請你重新登入，並把那個瀏覽器帶到前面**（擁有者 2026-12-19：「如果發現帳號核對失敗(不同
  帳號)，應該要請擁有者在指定編號的瀏覽器登入正確的帳號」、「要把那個號碼的瀏覽器還原，不然擁有者找不到」，以及同意帶到最前面）。
  每個請求只說一次，在你下一次下指令時說，同時把那個瀏覽器還原並（macOS）帶到最前面；訊息裡不出現帳號或 email。之後 30 分鐘內
  每分鐘讀一次，讀成功就自動縮小。你登入的過程中外掛不會讓分頁跳頁。瀏覽器規則第 8 條加了這個唯一的例外。
  Windows 和 Linux 只會還原視窗、不會帶到最前面，所以那裡的訊息說「視窗已還原（可能在其他視窗後面）」，不說它已經在前面
  （Windows 審查補上）。
- **存著的用量屬於另一個帳號時，不再當作現在的用量**。實測 2026-12-19：換帳號後，舊帳號的 95% 讓煞車喊了 5 分鐘 STOP，新帳號其實
  是 0%。現在判斷是 NO-DATA（「存著的數字是另一個帳號的，正在重新讀」），用量列顯示 `--`，並且馬上重新讀。兩邊的帳號都知道而且不同
  才算；任何一邊不知道就照舊。
- **讀用量的分頁被關掉後，不再每次都開一個新分頁**（擁有者 2026-12-19：「讀取用的那個分頁可能被我不小心關掉」）。新分頁一開始是
  空白頁，空白頁本來就算「載入完成」，所以 0.94.0 在頁面還沒到時就開始讀、失敗，又因為失敗時沒有把新分頁記下來，下一次再開一個。
  現在要等 claude.ai 的頁面真的載入完，失敗時也會把新分頁記下來，下次沿用。
- ADR `Memory/tasks/20261219-102800-web-reader-new-tab/`。

---

## 0.95.0

- **claude-mem 讀不到登入時，外掛自動修復（只在 macOS）**（擁有者 2026-12-19：「請你嘗試修復，將修復方式記住，並且將檢查、修復
  claude-mem 的任務放進 plugin 中，只要遇到發生這種情況就要立即修復」）。claude-mem 的背景程式說鑰匙圈裡沒有 Claude Code 的登入、
  其實那一筆還在時，gate 在背景確認那一筆存在（只問有沒有，不讀內容），再用 claude-mem 自己的啟動程式先 stop 再 start。
  `restart` 治不好，所以不用它。最多 30 分鐘一次，連續兩次沒修好就停手並告訴你；那一筆真的不在時只告訴你 `/login`。
  `claude_mem_heal: false` 只提醒不修。ADR `Memory/tasks/20261219-083712-claude-mem-keychain-heal/`。

---

## 0.94.0

- **第三個用量來源：請一個登入 claude.ai 的瀏覽器代為讀取**（擁有者 2026-12-19：「沒有要放棄」、「用量改成請瀏覽器代為查詢」、
  「接受第 4 版，開始寫用量網頁讀取的程式」）。用量伺服器擋住、Claude Code 的 `/usage` 也拿不到數字時，外掛請一個專用的瀏覽器在
  自己的分頁裡查 claude.ai 的用量。每次都確認瀏覽器登入的帳號和組織跟 Claude Code 的一樣，答案的時間（`as_of`）比現有紀錄新才
  存；外掛不複製任何 cookie。這個瀏覽器只給讀取用、平時縮到最小，每 25-35 分鐘隨機重新整理一次；分頁名稱是
  「dispatch-guard 用量 usage」。不會自動設定：伺服器擋了 30 分鐘以上時，助理會在你下指令時問一次，並說清楚風險（瀏覽器開著時，
  這台電腦上任何程式都能透過它的除錯埠以你的身分操作 claude.ai）。`web_usage.py --setup|--later|--never|--status`；
  config `"web_usage": "off"` 關掉。ADR `Memory/tasks/20261219-032624-usage-web-cookie/`。
- **瀏覽器工具 `restore` 只還原成原本的視窗大小，不再放到最大**（擁有者 2026-12-19：「剛剛有還原到視窗尺寸再縮小，你後來把它
  放到最大這樣反而不好」）。0.93.6 會先還原再放到最大；在 macOS 上那一步還會因為視窗狀態稍晚才生效而被 Chrome 拒絕（M9400 實測），
  被拒絕的步驟現在會在 3 秒內重試。

---

## 0.93.6

- **「一次加入所有檔案」的規則不再誤擋 heredoc 內文**（擁有者 2026-12-19：「修掉 add-all 誤擋 heredoc 的問題」）。
  用 heredoc 寫提交說明時，內文只要有一行提到那個旗標就被擋。現在先去掉 heredoc 內文再檢查；但內文本身交給 shell
  執行時（`bash <<EOF`、`… | sh`）照樣檢查。Windows 審查時補上：`bash.exe`、`sh.exe`、完整路徑，以及從標準輸入讀指令的
  `pwsh`、`powershell`、`cmd` 也算 shell（原本這些寫法會被當成資料放行）。這一項原本寫在 0.93.5，但 0.93.5 已先發佈、
  沒有包含它，所以改在 0.93.6 發佈。
- **瀏覽器說明新增第 9 條：除非擁有者要操作，視窗一律縮到最小**（擁有者 2026-12-19：「除非需要使用者互動，否則都縮到最小」、
  「以後 playwright 也都這樣用」）。實測同一段 22 段的 Gemini 工作：視窗正常 +770 個 WindowServer 連接埠，縮到最小 -2。說明附上
  縮小的程式寫法；Playwright 測試用無視窗模式。只改文件。原本也寫在 0.93.5，同樣改在 0.93.6 發佈。
- **瀏覽器工具新增 `minimize` 與 `restore` 指令**（擁有者 2026-12-19：「在瀏覽器工具加一個「縮小視窗」的指令」）：
  `minimize <埠號> --role <角色>` 縮小你持有的瀏覽器的每個視窗；`restore` 在擁有者要登入時還原（M 瀏覽器回到最大化）。只有持有者能用。

## 0.93.5

- **WindowServer 到 20 萬時不再擋瀏覽器指令**（擁有者 2026-12-19：「如果 windowserver 問題的主因不是瀏覽器、playwright,
  我傾向不再限制」、「拿掉擋瀏覽器指令」）。實測：2026-12-18 21:46 到 12-19 03:28 全機漲了 19,721，其中 16 步用瀏覽器的
  Gemini 工作最多只占 2,731（約 14%）；主要來源是載入 AppKit/PDFKit/Quartz 的命令列工具。15 萬的提醒、20 萬的「全部停下」
  通知照舊，現在是唯一的機制；`guard_windowserver_ports` 開關只管提醒。另修一個 0.93.4 的漏洞：同一次呼叫若被別的規則擋下，
  提醒會被吃掉（已記為已告知、卻沒說出去），現在擋下的訊息會帶著提醒。更新時正在跑的工作階段要重開一次。設計記錄：
  `Memory/tasks/20261218-221500-windowserver-port-gate/amendment-2-owner.md`。

## 0.93.4

- **用量行上的「API 429」說明不再停在舊的那一次**（擁有者 2026-12-18：「usage 查詢倍 block, 備用的似乎沒有起作用」）。實測：
  15:33 收到一次 429，18:09 起每次都是 403（憑證被拒），到 20:25 那一行還寫 `API 429 since 15:33, next try 16:03`——錯的
  原因、而且下次重試時間早已過去。現在另存最近一次失敗（`fetch.lasterr`），說明寫最近那一種（403 會寫
  `API 403 (token rejected) since …`），下次重試從最後一次嘗試算起；成功後清掉。沒有 HTTP 狀態碼的失敗寫成
  看得懂的種類（`no token`、`token expired`、`bad response`），不再取原因的第一個字（Windows 審查時看到
  `API OAuth since …`）。調查記錄在
  `Memory/tasks/20261218-202500-usage-blocked-fallback-empty/`。
- **Mac：用量查詢只讀 Claude Code 自己用的那一份憑證**（擁有者 2026-12-18 選「B 准我查外掛用哪份憑證」，選項寫「確認後才能修
  挑選規則」）。Mac 的鑰匙圈可能有兩份 Claude 憑證，以前讀兩份、挑到期最晚的（2026-11-22 擁有者選的規則）。實測 12-18：兩份是
  **不同帳號**，另一個帳號那份到期較晚，外掛就去查了別人的帳號（整晚 403）。現在只讀 Claude Code 依 `CLAUDE_CONFIG_DIR` 用的
  那份（有設就是帶後綴的，沒設就是不帶的），另一份完全不讀；那份不在或被拒，就顯示查不到和原因，不拿別的帳號的數字。代價：
  某個程式的 `CLAUDE_CONFIG_DIR` 和它的 Claude Code 不同時，會讀到另一個名字的那份。ADR 與兩輪審查在同一個資料夾。
- **macOS：WindowServer 的連接埠快用完時，提醒所有工作階段停下，並拒絕啟動瀏覽器的指令**（擁有者 2026-12-18：「快到上限時自動擋住
  瀏覽器測試」「提醒給我沒有用，我可能不在現場」；門檻選「200,000」；修正：到門檻會通知所有代理停，就不要禁止其他工具）。12-18 15:50
  整台 Mac 被強制登出，原因是 WindowServer 的 mach port 用完（約 305 834 個，只有登出能歸零）。新的 `guard_windowserver_ports`：
  每分鐘最多用 `top` 量一次（全機共用快取 `windowserver-ports.json`），15 萬起每個工具呼叫都帶一次提醒（每個工作階段、每個子代理、
  每個 WindowServer 各一次），20 萬起要所有工作階段照「全部停下」收工、每次 prompt 都再說一次，並拒絕 Playwright 測試、`browser.cjs open`、
  headless Chrome 這類指令；其他工具一律不擋。量不到（非 macOS、`top` 失敗）就放行並記錄。⚠ **更新時正在跑的工作階段，要重開一次
  才有這個保護**。ADR 與兩輪審查在 `Memory/tasks/20261218-221500-windowserver-port-gate/`。

## 0.93.3

- **擁有者說「大家停下來」時怎麼停**（擁有者 2026-12-17：「當擁有者說『大家停下來』時：要求每個 Session 等手邊的任務或子代理
  做完才停，不中途打斷，也不開新的工作」）。`dispatch-protocol`「HANDOFF.md after a STOP」新增一段：已經開始的（派出去的
  子代理、在跑的指令、做到一半的修改）等它做完、不打斷；不開新的（一波派工裡還沒派出的提示詞寫進交接的下一步）；然後寫
  HANDOFF.md、用一行告訴擁有者、結束這一輪。要很久的事先說一聲再繼續等，只有擁有者說「立刻停」才不等。
  `unattended-work` §15 加一句指過去。只改文字，沒有改程式。
- **cowork：一位代表、一套基本配置、「大家停下來」**（擁有者 2026-12-17：調查三個多 session 專案的運作方式，把共同的規範
  加進 `cowork`；代表規則見下）。調查了三個多 session 專案的做法
  （回答在 `Memory/tasks/20261217-110746-cowork-unified-rules/evidence/01-replies/`）。
  - 第 4 條改成「由一位代表跟主人對話」：除非主人說不要代表，否則推舉一位代表或請主人開整合角色，不讓主人逐一跟每位代理
    說話（擁有者原話記在 `owner-and-reporting.md` 1.1）。
  - 新段落「一個專案、多個 session 的基本配置」：角色表（專屬路徑、不做什麼）、收到別人的訊息就轉交、每角色一個報到檔、
    共用檔案一個寫入者、一份待辦清單、先落地再傳帶 commit 的訊息、共用硬體一個角色加鎖檔預約、共用工作目錄的 git 陷阱
    （細節在 `ownership-and-production.md` Part 1）、專案不要複製外掛的規則。
  - 新段落「主人說『大家停下來』時」：每個 session 的做法指向 `dispatch-protocol`，多 session 時再加：代表轉達、停好後報到檔
    寫「已停」與交接位置並回覆代表、代表在全部停好時告訴主人、新 session 用 `takeover` 接手。
  - README 的 cowork 摘要同步改。

## 0.93.2

- **claude-mem 的門檻問題改在你第一次開口時問，問題直接顯示在螢幕上**（ADR `Memory/tasks/20261216-020000-claude-mem-threshold-notice/`
  修訂 1；擁有者 2026-12-16 選「改在你第一次開口時問」）。0.93.0 在 session 開始時把問題交給代理，並在交出去的當下就記成「問過了」：
  Apo-A1 那台更新後，收到問題的是擁有者用「請繼續」接上的那個 session，它的代理照著提示裡「無人值守就跳過」這句、憑記憶裡前一天的
  無人值守宣告跳過了（外掛自己的宣告標記在重開時就已結束），其他 session 又因為已記成問過而不問。
  - 現在：每個 session 在**你第一次自己打字**時決定一次——問題顯示在螢幕上（中英文），代理被要求先用選項問你、再做你交代的事。
    同一個 session 不問第二次（壓縮後也一樣）；同時開的幾個 session 只有一個問；還沒回答的話，之後新開的 session 會再問；
    回答過就永遠不再問（不變）。
  - 不算「你開口」的訊息（不問、也不佔掉這次機會）：其他 session 傳來的訊息、背景工作完成通知、外掛自己的喚醒訊息、子代理、
    無人值守的 session（由外掛判斷，提示裡不再有「無人值守就跳過」這句）、還有用量 PACE 第一次警告那一輪與 STOP。
  - gate log 記下問了哪個 session（`CLAUDE-MEM-ASKED`）或為什麼沒問（`CLAUDE-MEM-SKIPPED`）。
  - 也包含 0.93.1（下一節）。
  - 測試：`test_claude_mem_check.py` 改寫；拿掉每個 session 的標記、拿掉整台電腦的紀錄、拿掉「不是你的訊息」的過濾，測試都會失敗。

## 0.93.1

- **開 session 時，安裝程式的提示不再插進 hook 的回覆**（WIN 在 0.93.0 審查時發現的舊問題；擁有者 2026-12-16：「把開 session 時的提示改走
  stderr」）。開 session 時外掛會檢查 VS Code 的使用量監看工作；如果電腦有 VS Code 使用者資料夾但沒有 settings.json，`install.py`
  會印出「找不到 settings.json」，這段文字原本直接寫到 hook 的輸出，排在給 Claude Code 的 JSON 前面。現在這條路徑上
  `install.py` 印的所有內容都改走 stderr；你自己手動執行 `install.py` 時看到的不變。
  - 測試：gate selftest 用一個會印字的假授權函式，確認文字出現在 stderr、不在 stdout；拿掉這個修正測試會失敗。

## 0.93.0

- **claude-mem 的暫停門檻：問你一次、說明原因、教你改，也可以代勞**（擁有者 2026-12-16：「讓我們的 plugin 會主動去檢查 claude-mem 的
  門檻設定，並提醒使用者要去改門檻……要記住使用者選擇，之後就不要再問」、「教使用者怎麼改，同時問使用者要不要幫他改……」；
  ADR `Memory/tasks/20261216-020000-claude-mem-threshold-notice/`，兩輪審查通過）。
  - 新 session 開始時（有人在看、不是子代理），這台電腦裝了 claude-mem、而且門檻還沒設成 1，代理會說明為什麼建議改、教你怎麼改，
    並問要不要代勞；沒回答的話同一台電腦一天最多問一次，同時開很多 session 也只問一次。
  - 你說「幫我改」：`claude_mem_check.py --apply` 只改四個門檻、安全寫入、保留檔案權限、不複製設定檔，`--undo` 可改回。
    付費加購額度的門檻不動。這是 dispatch-guard 唯一寫入 claude-mem 檔案的地方（擁有者同意）。
  - 回答過（好或不用）、或你自己改好了，這台電腦以後都不再問。開關 `claude_mem_notice`。
  - 測試：新的 `Tools/Debug/test_claude_mem_check.py`（假的 claude-mem）；拿掉「記住選擇」測試會失敗。
- **接手工具小修正（WIN 審查）**：Windows 上同一份 HANDOFF.md 路徑只差大小寫時，只列一次。

## 0.92.0

- **新 skill `takeover`：新 session 接手先前 session 的角色和工作**（擁有者 2026-12-16：換帳號後原本的 session 出現「this session can't
  continue on your current sign-in」，Claude Code 的 copy 又常失敗；要「接手相同的角色名稱並繼續原本的任務」，內容不能少；
  ADR `Memory/tasks/20261216-005500-session-takeover/`，兩輪審查通過）。用法：關掉舊分頁，開新 session 說「請接手 <角色>」。
  - 工具 `hooks/takeover.py`（`bash ~/.claude/dispatch-guard/run.sh takeover.py`）：`find` 用角色用過的任何名字找出這台電腦上的舊 session；
    `index` 每一輪一行；`show` / `tail` 原文讀出（你的訊息、代理的完整回覆、每個動作和結果、它看過的附加資訊；代理忙時你插進來的訊息、
    其他代理傳來的訊息也算）；`tail` 最後會說它怎麼結束的（最後一個動作沒有結果、最後一輪沒有回覆）並列出它寫過的每份 HANDOFF.md。
  - 只讀：不改、不搬、不複製任何對話紀錄，也不碰 session 綁定的帳號資料；新 session 用自己的登入工作。
  - 內容不過濾（擁有者指示）；只有 token、密碼、API key 這類憑證欄位顯示成 `<redacted>`。
  - 先比對新舊 session 是否同一個組織：相同就直接讀；不同或查不到，要擁有者在對話裡同意才讀（只顯示相同／不同／不明，不印編號）。
  - 改名：有角色登記檔的專案照舊機制；沒有的用 `takeover.py claim-name <名字>`，擁有者下一句話時、沒有其他開著的 session 用這個名字時改名
    （`role_title.py` 新增這條路徑）。
  - 測試：新的 `Tools/Debug/test_takeover.py`（假造的對話紀錄）；拿掉憑證遮蔽、組織把關、插話訊息讀取，測試都會失敗。

## 0.91.0

- **CodexSwitch 納入外掛：多個 Codex 帳號，每次呼叫用還有額度的那個**（擁有者 2026-12-12：「請把 CodexSwitch skill 及程式納入本 plugin」，
  因為 CE-1 被告知要用 Codex 時直接用了預設登入；ADR `Memory/tasks/20261212-150800-codexswitch-into-plugin/`，兩輪審查通過）。
  - 程式 `hooks/codexswitch.py`（原獨立 repo a656dba 的內容），經由啟動入口執行：`bash ~/.claude/dispatch-guard/run.sh codexswitch.py quota --json`；
    Windows `run.cmd`。找 `codex` 時除了 PATH 也找 VS Code 擴充套件附的那份。帳號資料不搬：還是 `~/.codex-acct`（`CODEXSWITCH_ROOT` 可改），不用重新登記。
  - skill `codexswitch`（`skills/codexswitch/SKILL.md`，中文對照 `SKILL.zh-TW.md`）：查額度、選帳號、用 `CODEX_HOME=<資料夾>` 照字面呼叫、額度用完時怎麼換。
    不含任何人的路徑或帳號名稱。README 加了登記與刪除帳號的說明。
  - **新的檢查 `guard_codex_account`（擁有者選「第一次擋下來」）：** 這台電腦有登記帳號時，代理第一次沒指定帳號就呼叫 Codex 會被擋一次，
    訊息說先查額度、選帳號；要用預設登入就再送一次。每個代理各一次（子代理和主 session 共用 session id，所以用 agent id 區分）。
    不擋：`login`、`logout`、`--help`、`--version`、用 export／變數寫 `CODEX_HOME` 的呼叫、Codex 被關掉、沒有登記帳號、hook 自己的環境已設 `CODEX_HOME`。
  - 依擁有者今天的指示，修改 0.85.0 的規則「外掛只內建 `~/.codex`」：現在也內建 CodexSwitch 自己的 `~/.codex-acct`（PROTOCOL.md 第 8 節已改）。
  - 測試：新的 `Tools/Debug/test_codexswitch.py`（假的登記表，不登入、不用真帳號）；拿掉這個檢查時測試會失敗；並檢查新檔案裡沒有真的帳號名稱和家目錄路徑。
    其他測試一律指向不存在的帳號資料夾，避免讀到這台電腦真的登記表。
  - 舊的 CodexSwitch repo 和使用者層的 `codexswitch` skill 連結，等兩台都裝好這版再停用、拿掉。

## 0.90.2

- **browser skill 加了「在背景分頁操作」一節**（擁有者 2026-12-12：CE-1 分享的 8 點裡寫通用的幾點）：背景分頁要開模擬焦點才能上傳／打字；
  兩個腳本連同一個瀏覽器會搶下載資料夾（附解法）；點網頁元素不點座標。真人驗證那一點擁有者決定不寫。Gemini、Copilot 等特定網站的操作細節
  留在 ClassExam，不放進公開的 skill。只改說明文件。

## 0.90.1

- **用量伺服器擋住時，監看畫面不再把備援讀到的新數字顯示成 `--`**（擁有者 2026-12-12 截圖：13:36 監看畫面全是 `--` 和 🚫，
  但 0.89.0 的 `/usage` 備援 13:33 已經存了 5 小時 62%）。原因：監看程式只要有附註（例如「API 429 since …」）就把整行當成過期。
  現在照數字本身的時間判斷：數字夠新就照常顯示，燈號照判定（例如 🟢），附註保留「API 429 since …, next try …」並加上
  「figures via /usage」；只有數字真的過期時才顯示 `--` 和 🚫。判定和狀態列原本就是照時間判斷，不受影響。
  實測前後對照：`Memory/tasks/20261212-103811-usage-cli-fallback/evidence/06-watcher-429-display/`。`usage.py --selftest` 加了這個案例。

## 0.90.0

- **一個角色只用一個需要人登入（M）的瀏覽器，其他網站在裡面開分頁**（擁有者 2026-12-12：「剛剛代理還是開了多個瀏覽器，而不是開一個瀏覽器用多個 tab」，
  選 A；ADR `Memory/tasks/20261212-124500-browser-one-per-role/`，一輪審查通過）。實測：ClassExam 的 CE-1 用一行指令替 Gemini 和 Copilot
  各開了一個 M 瀏覽器（9402、9411），因為 browser skill 第 6 條寫「M 的編號就是帳號」。其實一個 profile 可以同時登入好幾個網站。
  - skill 第 6 條、表格和 README 改寫：一個編號是一個角色要用的所有登入；同一個角色的下一個網站在原本的瀏覽器登入、開分頁。
  - `open --kind M` 和 `claim`：同一個角色已經持有另一個 M 瀏覽器時會拒絕，訊息直接說怎麼在原本的瀏覽器開分頁、新 session 繼續用原本那個、
    不用的要先 `release`。只有同一個網站要第二個帳號、又不能同時登入時，加 `--second "<原因>"` 才放行（空白原因會被拒），記在
    `browsers/second-m.log`。檢查在登記檔的鎖裡做，同一個角色同時開兩個也不會都過。不同角色仍各用各的瀏覽器。
  - 測試：`test_browser.py` 加了六個案例；拿掉 open 或 claim 的檢查，測試都會失敗。

## 0.89.1

- **查詢用量伺服器的預設間隔改成 150 秒**（擁有者 2026-12-12：「把預設改為基本間隔 150 秒，每次再隨機多等 0 到 30 秒」），
  所以實際是每 150～180 秒查一次（原本 120～150 秒）。最短間隔仍是 120 秒，設更小會被拉回 120。自己在 config.json 設過
  `fetch_seconds` 的照舊。`usage.py --selftest` 加了檢查預設值是 150。
- **測試修正（WIN，5cdc07a）**：Windows 上 `Tools/Debug/test_watcher_move.py` 每跑一次就留下一個背景的監看程式（只結束了父程序）；
  現在連同子程序一起結束，並檢查它真的停了。只影響測試。

## 0.89.0

- **用量伺服器擋住時，改用 Claude Code 自己的 `/usage` 讀用量，每 5 分鐘最多一次**（擁有者 2026-12-12：「A, 5分鐘跑一次」、
  「先找VS Code 擴充套件自己附的那份 claude，不能用才找 cli」；ADR `Memory/tasks/20261212-103811-usage-cli-fallback/`，兩輪審查通過）。
  2026-12-12 05:33 到 10:30 用量伺服器一直回 429，狀態列整個早上是 `--`；同一段時間 `claude -p /usage` 照樣讀得到，而且不花 token。
  - **什麼時候跑**：用量伺服器上一次查詢失敗、存著的數字也過期時，每次檢查都會問一次（包括被退避擋下、沒有真的去查的那幾次），
    所以真的做到每 5 分鐘一次，而不是每 30 分鐘。在背景開一個子程序跑，不等它。伺服器一恢復就停用。設了 `$ANTHROPIC_TOKEN` 時不用
    （那時伺服器讀的是那個 token 的帳號，`/usage` 讀的是 Claude Code 登入的帳號）。連續三次一樣的失敗後，改成一小時一次。
  - **用哪個程式**：先用 VS Code 擴充套件附的那份（版本最新的那份），再用 PATH 上的 `claude`，再用安裝程式的預設位置 `~/.local/bin/claude`。
    跑失敗的程式下次先跳過。執行時關掉所有外掛的 hook、不存對話紀錄、清掉上層 session 的身分變數（登入相關的保留），90 秒逾時連同子程序一起結束。
  - **保護**：讀的是 Claude Code 的結構化輸出，不解析文字。⛔ **紀錄的時間用 Claude Code 實際向伺服器抓這個答案的時間**
    （它自己的快取 `.claude.json` 裡的 `cachedUsageUtilization.fetchedAtMs`；只讀這個時間和重設時間兩個欄位），不是子程序執行的時間——
    實測 `/usage` 在約 90 秒內會原封不動回上一個答案。查證不了的、比已存的還舊的、超過 15 分鐘的、同一時段內比已存數字低的、重設時間不合理的，一律不寫。
    `fetch.log` 每次寫一行（`CLI /usage via bundled ok 5h N% 7d N%`；被擋下寫 `refused: <原因>`，程式失敗寫 `failed: <原因>`，重複的只寫一次），
    不抄程式自己的錯誤訊息。
  - **一個 Claude Code 程式都找不到時**，VS Code 的用量監看程式啟動時會問一次要不要安裝 Claude Code CLI（點一下那個面板、輸入 y 再按 Enter，
    120 秒沒回答就下次再問）。`y` 執行官方安裝指令；其他回答記下來，這台機器不再問。不是終端機就只印一行安裝指令。
  - 測試：新的 `Tools/Debug/test_cli_usage.py`（假程式、不真的執行 `claude`、不發查詢）；突變殺過九種（拿掉 5 分鐘間隔、接受錯誤結果、拿掉「必須比較新」、
    拿掉「同時段不能變低」、查證不了也寫、被退避擋下時不觸發、不清身分變數、`$ANTHROPIC_TOKEN` 不擋、把被擋下當成程式失敗）。macOS 上真的跑過：
    讀到 5h 35%、7d 47%，第二次碰到快取正確地沒有寫。
  - 測試時用 `DISPATCH_GUARD_CLI_FALLBACK=0` 關掉這個功能（自我測試和 `test_all` 都會設），避免測試真的去執行 `claude`。

## 0.88.0

- **啟動入口只跟著「已安裝的那一版」走，監看程式會自己換到新版**（擁有者 2026-12-12 選 A；ADR
  `Memory/tasks/20261212-100424-launcher-follows-installed/`，兩輪審查通過）。以前每個 session 開始時都把版本無關的啟動入口
  （`~/.claude/dispatch-guard/run.sh` / `run.cmd`）指回自己那一版，所以更新前就開著的 session 一重開，就把它拉回舊版。實測
  2026-12-11/12：0.87.1 和 0.86.2 一天內互搶 7 次，VS Code 的用量監看工作 09:48 因此開了一個 0.86.2 的監看程式，擁有者兩次請人把舊的停掉。
  （這也是 `Memory/PENDING.md` 2026-10-05 那一項，擁有者當時說「再發生就決定怎麼修」。）
  - **寫入啟動入口的五個地方都經過 `shim.write()`**（開場、狀態列、VS Code 工作、鬧鐘排程、鬧鐘上膛），所以在這裡把關：
    外掛快取裡、但 Claude Code 的 `installed_plugins.json` 沒列為已安裝的那份（被取代的舊版）不再把入口指向自己，而是指向已安裝的那一版。
    每次真的改動都寫一行 `SHIM-REPOINTED <舊> -> <新> by <誰>`（被取代的舊版代為改時多一段 `(superseded <舊版路徑>)`）；沒有改動就不寫。
    讀不到 `installed_plugins.json`、或是開發用的副本（不在快取裡），照以前的做法（指向自己）。`$CLAUDE_CONFIG_DIR` 有設定時從那裡讀。
  - **用量監看程式每分鐘檢查一次自己是不是已安裝的那一版**（閒置時也檢查）。不是的話，先確認新版能正常載入，再在**同一個終端機分頁**裡
    換成新版繼續跑，畫面印一行「this watcher ran <舊>; continuing on the installed <新>」，紀錄寫 `WATCHER-MOVED`。macOS/Linux 是同一個程序直接換程式；
    Windows 是等待一個子程序（每次更新多一個等待中的 python，關掉分頁就沒了）。換不過去寫 `WATCHER-MOVE-FAILED`，留在原地繼續跑，一小時後再試。
  - ⚠ **只對裝了這一版的 session 有效**：0.87.1 以前的 session 還是舊程式，會繼續把入口拉回自己，**裝好 0.88.0 後，請把更新前開的每個 session 各重開一次**；
    之後再更新就不會互搶。已經在跑的舊版監看程式也要重開一次分頁，之後的監看程式會自己換版。
  - 不是這次「用量被擋（429）」的原因：所有監看程式共用同一把查詢鎖，重複的監看程式不會讓查詢變多。
  - 測試：`shim.py --selftest` 加上被取代副本的案例（假的設定目錄；指向已安裝版、有紀錄、無改動不寫、開發副本照舊、讀不到就照舊、`CLAUDE_CONFIG_DIR`），
    新的 `Tools/Debug/test_watcher_move.py`（真的 exec，同一個 pid 換到已安裝版；不發任何查詢）。突變殺過：判斷永遠回「沒被取代」、
    `write()` 不轉向、監看迴圈拿掉檢查 —— 三個都被抓到。
  - **Windows 審查修正（WIN）**：比對路徑時會先轉成小寫（Windows 的路徑不分大小寫），原本連寫進啟動入口的路徑也變成小寫
    （`c:/users/...`），已安裝的那一版下次又寫回 `C:/Users/...`，兩邊各記一行 `SHIM-REPOINTED`，`install.py --status` 也會誤報
    「入口指向別的版本」。現在寫入時保留 Claude Code 自己記的寫法，只是大小寫不同的同一個資料夾當成沒有改動。兩個突變都被抓到。

## 0.87.1

- **三個模型價格提示都加上 emoji 外框**（擁有者 2026-12-11，看過畫面後說「ok, 就用這樣」）。VS Code 把 hook 的文字畫成灰色斜體，
  不好讀。在 VS Code 量過：只有彩色 emoji 會保留顏色；`**粗體**`、反引號和 HTML 會原樣印出來，ANSI 顏色碼被拿掉、字還是灰的，
  沒有變體選擇符的 ⚠ 是單色的。所以現在三個地方用同一個外框：上下各一條 3 個 💲 + 21 個 🟥 + 3 個 💲，每一行文字前面 3 個 🛑 和一個空格、
  後面 2 個 💸。
  - **退回的那句話**：文字和擁有者在畫面上核准的完全一樣（測試逐字比對）。
  - **第一個工具呼叫的確認框**：同一個外框，價格、Yes、No 各一行。擁有者曾經看到這個小框把最後一行切掉，所以最後一行是外框，
    切掉也不會少字；原本「最多兩個換行、少於 260 字」的測試改成檢查五行的結構，而且每一行不超過 90 個字元。
  - **開場警告**：畫面上的那段改成外框（中英各一行，仍寫著 `starts on <模型>`）；給模型看的那一段維持純文字。開場畫面同時有別的一行說明時，
    說明留在 `dispatch-guard:` 那一行，外框自己佔幾行，不會被黏在一起。只有外框時，訊息以一個換行開頭：終端機會把訊息接在自己的
    `SessionStart:startup says:` 後面，沒有換行時上框會往右偏（Mac 在終端機量到）。

## 0.87.0

- **換成太貴的模型之後，下一句話先退回一次**（擁有者 2026-12-11：「目標是開始對話時不管做什麼都會先檢查模型，超過 Cost 就擋下來用提示窗問」，
  以及先前認可的「退回、再送一次就算同意」）。外掛現在接 Claude Code 的 `PostModelSwitch`：用 `/model` 或模型選單（包括新對話送出第一句之前
  在選單挑模型）換到超過 `max_model_price` 的模型，**下一句話送出時先退回並說明價格**，再送一次就算同意 —— 這時貴的模型還沒回過話，不會照貴的價格計費。
  換回上限內的模型不退；換走再換回來會再退一次。無人職守、背景執行、`dontAsk` 不退（改在第一次工具呼叫時留說明）。
  ⛔ 沒有用「換之前跳確認框」（`PreModelSwitch` 的 ask）：在 VS Code 實測，選單和 `/model fable` 都直接被拒絕、沒有任何可以按允許的地方，等於換不了模型。
- **一開始就是貴模型：開場畫面警告**（擁有者選的做法）。先看 Claude Code 開場時告訴外掛的模型（含 `--model`）；
  沒有的話，啟動時讀 `ANTHROPIC_MODEL` 或設定檔的 `model`，接續時讀舊紀錄的模型。超過上限就在畫面上顯示一行。
  （MAC 實測：設定檔寫 `fable`、用 `--model sonnet` 啟動，原本會誤報「一開始就是 fable」。）
- **第二句話檢查**（擁有者：「好，照你這個邏輯，很讚」）。第一輪只回文字、沒動工具時，第二句話送出時從對話紀錄讀出模型，
  超過上限又還沒確認過，就把這句話退回並說明；再送一次就算同意。確認框按過（任一邊）、`/clear` 沿用、無人職守時都不退。
- 0.86.x 的「第一次工具呼叫時問」保留，當作上面都沒擋到時的備援；**框裡的字改成短的中英雙語**（擁有者 2026-12-11：舊的長英文看起來像一般指令許可，最後一行還被截掉）——標題和按鈕是 Claude Code 畫的，外掛只能改框裡的字。退回訊息的說明也改成雙語。
- 測試：固定檔案的寫入遇到 Windows 暫時鎖檔（`PermissionError`）會重試約 2 秒 —— 之前偶發的 33/34 很可能就是它。
- ⚠ 沒量過：Linux（沒有測試機；程式是同一份 Python，沒有平台專屬的呼叫）。ADR `Memory/tasks/20261211-130500-price-check-at-prompt/`。
- **Windows 的 Codex 帳號資料夾少了 `[windows] sandbox` 設定時，Codex 額度判斷會提醒**（Apo-A2 回報、WIN 實測，2026-12-11）。
  少了這段設定，Codex 每個指令都會被擋（紀錄寫 `blocked by policy`），卻照樣以 0 結束、寫出一份看似完整其實什麼都沒讀的回覆。
  判斷結果的那一行最後會加上 `| windows sandbox: MISSING ...`（判斷字和結束碼不變）。CodexSwitch 的 `quota` 現在會自動補上這段設定；
  每次跑完都要檢查紀錄裡 `blocked by policy` 的次數是 0。

---

## 0.86.2

- **開始或重開 session 時，取消「無人職守」的宣告**（擁有者 2026-12-11）。以前只要某一句 prompt 出現過 無人職守 之類的字，
  這個 session 就一直被當成無人職守，重開也不取消 —— 於是擁有者明明在電腦前，模型太貴的提醒卻只留說明不跳框，
  超價的子代理派工也直接被拒絕。現在 `startup`／`resume` 的 SessionStart 會刪掉這個標記、記 `UNATTENDED-CLEARED`，
  並在畫面上說一聲；壓縮、`/clear`、之後的 prompt 都不會取消，子代理也不會。要再宣告，再說一次那個字就好。
  ⚠ 代價：在無人職守進行中重開 session、沒再說一次就離開，遇到確認框會停在那裡等人。
  ADR `Memory/tasks/20261211-102234-unattended-cleared-at-start/`。
- 測試：`route-A stop` 的時鐘偶發失敗修好了（MAC，c08d0ce；只動測試）。

---

## 0.86.1

- **對話中途用 `/model` 換到太貴的模型，也會提醒**（擁有者 2026-12-11）。0.86.0 只在開始或續接後的第一個工具呼叫檢查一次，
  之後換成更貴的模型不會再問。現在每次一般的工具呼叫都比對目前的模型（約 1 毫秒；派子代理、子代理自己的呼叫、被 gate 擋下的呼叫不比對，換模型會在下一次一般呼叫時被發現）：**每次**換到超過 `max_model_price` 的模型就再問一次
  —— 先前同意過的模型，換走再換回來也會重問（擁有者指定）；換到沒超過的模型不出聲。沒人能回答時一樣只留說明，絕不擋。
  `/clear` 之後沿用當時的模型不問，之後再換才問。

---

## 0.86.0

- **開始或續接時，session 自己的模型太貴就提醒擁有者一次。**（擁有者 2026-12-10：「在 session start 或 restart 的時候觸發檢查，
  超過就停下來問……不是要硬擋，而是在一開始的時候幫忙提醒」。）SessionStart 拿不到模型名稱（實測），所以檢查放在開始或續接後的
  **第一個工具呼叫**：讀對話紀錄最後 256 KiB 裡最新一筆的模型，用同一張公告價格表定價。比上限貴：有人能回答就跳確認框
  （允許＝這次照用，到下次開始前不再問；不允許＝停下來用 `/model` 換）；headless、宣告無人職守或 `dontAsk` 時改成畫面加對話裡的一段說明。
  **絕不拒絕**；不在派工（`Agent`/`Task`）或子代理自己的呼叫上問；同一個呼叫上 gate 的其他決定照舊，而且不會把這次提醒用掉。
  壓縮（compact）和 `/clear` 不算重新開始（`/clear` 換了 session id 也一樣）。這個確認框同時也是那一個工具呼叫的許可提示：
  框裡寫出是哪一個工具，按允許就會執行它。
- **價格上限搬到外掛設定，預設 4，子代理和 session 共用。**`/plugin` → Manage → dispatch-guard 的齒輪裡的 `max_model_price`
  （每百萬輸入 token 美元）。擁有者：「預設 <=4 就不提醒，> 4 就提醒」、「請將現有的『子代理模型上限』改成也依照這個設定值，兩者維持一致」。
  ⚠ `config.json` 裡的 `max_model_price` **不再讀取**，會記一行 `CONFIG-IGNORED`，`install.py --status` 也會指出來（舊的 `model_ceiling` 也是）；空值、0、負數或非數字都當 4；
  設一個很大的數字（例如 1000）＝價格表認得的模型都不設上限（價格表不認得的模型名稱仍會被拒絕；以前 `null` 連這個也放行）。⚠ **預設從 5 變 4：舊版 opus（`claude-opus-5`、`claude-opus-4-5` 到 `4-8`，$5）現在超過上限**，
  派這些會被問或被拒；`opus`（現在是 `claude-opus-5-5`，$4）不受影響。`MODEL-APPROVED` 照舊可用。
- **沒有 `availableModels` 時，上限不再被壓到最貴的現行家族。**以前沒人會設到比 fable 還高，所以沒差；現在「設很大＝不設上限」，
  不修的話更貴的舊版本（例如 `claude-opus-4-1`）仍會被拒。
- 內附價格表（`model_pricing.json`）更新到 2026-12-10 的公告頁。
- ADR `Memory/tasks/20261210-212950-session-model-price-reminder/`（兩輪審查；第二輪 ACCEPT WITH NON-BLOCKING）。

---

## 0.85.1

- **`usage.py --fetch-now --force`：擁有者要時，直接強制查一次 Claude 用量。**不管資料還新不新、也不管 429 退避還剩多久，都花一次 API 呼叫
  （擁有者 2026-12-06：「有需要時我可以下指令就直接強制查詢」）。查完照樣蓋上「剛查過」的記號，其他行程在它之後照常等間隔；
  遇到 429 也照樣算進連續失敗。只在擁有者要求時跑，hook 和背景刷新都不帶這個參數。
- **`--fetch-now` 沒查時會說出來。**資料還新、或在退避中，它以前只印舊的判斷、看起來像剛查到；現在先印一行
  「no call spent ...」並附上退避的時間。

---

## 0.85.0

- **多個 Codex 帳號：每次呼叫依它指定的帳號判斷額度。**用 `CODEX_HOME=<絕對路徑> codex ...` 指定帳號的呼叫，Codex 擋門改看那個帳號的額度，
  每個帳號各自一份快取、各自查詢（查詢時把 `CODEX_HOME` 交給 `codex app-server`）。預設帳號額度用完時，指定別的帳號不再被擋。
  `--codex-verdict --codex-home <資料夾>` 查指定帳號，輸出以 `Codex [<資料夾>]:` 開頭、JSON 帶 `home`。只認同一行前面的絕對路徑寫法；
  其他寫法（先 `export`、`~`、相對路徑、變數、PowerShell、cmd）當作「看不出帳號」，不因額度擋。帳號資料夾不存在或未登入時，只判那個帳號無法使用，
  建議改用別的帳號、不打擾擁有者；給擁有者的通知仍只來自預設帳號。同一個資料夾換了登入，舊的等待紀錄不再採用。紀錄檔不記帳號路徑。
  只用一個帳號的人行為完全不變。外掛不寫死任何人、帳號或路徑，只有 Codex 自己的預設 `~/.codex`（擁有者要求）。
  實測：三個帳號查到三組不同額度。ADR `Memory/tasks/20261205-151454-codex-gate-per-codex-home/`（兩輪審查，擁有者接受兩個殘留風險）。

## 0.84.7

- **撤回 0.84.5：M 瀏覽器用完不關，分頁標成 `閒置` 留著。**擁有者 2026-12-04：「改成用完不要關閉吧! 留著，沒用到的改成閒置，不要開開關關的」。
  `release` 只把分頁標成 `閒置`，瀏覽器保持開著、保持登入，等下一個持有者 `claim`；`close` 對 M 瀏覽器再度拒絕。保留 0.84.5 的鎖內檢查
  （釋放前確認還是同一個瀏覽器、同一個持有者）。實測：M 瀏覽器即使被關掉再開，登入狀態也還在（9448，Google 帳戶頁直接進入）。

## 0.84.6

- **分頁代號改成三個字元：專案兩字母縮寫加編號，兩個同字母開頭的專案也分得出來。**擁有者 2026-12-04：dispatch-guard 和 dev-workstation
  都是 D 開頭，分不出誰是誰；選了「B」（三個字元），重複時的規則交給 Mac 端設計。縮寫取 repo 資料夾前兩個單字的開頭（DG、DW），一個單字取前兩個字母
  （Game → GA）；跟別的專案重複時，第一個字母不變、依序改用名稱裡後面的字母。每個專案的縮寫固定記在登記檔；代號按「專案＋角色」記，同一個角色在兩個
  專案各有代號。舊的兩字元代號在下次開啟或認領時換新，認領時代號變了會把分頁全部重新標。ADR `Memory/tasks/20261204-114807-browser-tab-who-code/`（Amendment 1）。

## 0.84.5

- **M 瀏覽器用完就關：`release` 先把分頁標成 `閒置`，再關掉它。**擁有者 2026-12-04：「先標閒置然後關掉」，取代原本「工具絕不關 M 瀏覽器」
  （O8）。關閉走那個瀏覽器自己的 DevTools 連線（`Browser.close`），跟 A 瀏覽器一樣，從不強制結束；登記、備註和 profile（登入資料）都保留，
  下次開同一個編號還是登入狀態。只有持有者能釋放或關閉，其他角色會被拒絕。鎖內一次確認同一個瀏覽器、同一個持有者，避免關到剛被別人認領的。
  關不掉時標成 `hung`、分頁維持 `閒置`，由擁有者關。ADR `Memory/tasks/20261204-122437-browser-m-close-on-release/`。

## 0.84.4

- **Mac 上的 M 瀏覽器改用 macOS 正規方式開啟，修好「找不到鑰匙圈」。**工具直接執行 Chrome 程式時，Chrome 連不上登入鑰匙圈，跳出
  「Keychain Not Found」（Cancel／Reset To Defaults），同一個環境卻讀得到鑰匙圈。改用 `open -gna` 經由 LaunchServices 開啟後，擁有者
  實測四次都沒有再跳，登入 google.com 也正常。沒有視窗的 Chrome（A 瀏覽器、測試裡的 M）照舊直接執行、用模擬鑰匙圈：它們即使經由 `open` 也連不上鑰匙圈。
- **技能規則第 8 條：AI 絕不把瀏覽器視窗或分頁拉到前景**（擁有者 2026-12-04：會打斷正在輸入的文字）。開啟 M 瀏覽器時在 macOS 上仍會跳到
  前面，擁有者接受（那是要登入的時候）。
- **技能補充：macOS 上關掉視窗不會結束 Chrome**，要 ⌘Q。清單的時間標上 `UTC`。
- macOS 這一半的實測結果寫在 browser ADR 的「macOS result」。

## 0.84.3

- **瀏覽器分頁標題的「誰在用」改成兩個字元的代號。**擁有者 2026-12-04：分頁一窄，完整角色名稱顯示不完，反而看不出是誰在用。現在是專案的
  第一個英文字母加上 1–9、再來 A–Z，例如 `[M9449-1 D1]`。每個角色的代號固定記在登記檔裡；`list` 顯示 `D1 = DispatchGuard-Mac`。
  同一個字母超過 35 個角色時，才回收最久沒用、而且目前沒持有瀏覽器的代號。ADR `Memory/tasks/20261204-114807-browser-tab-who-code/`。

## 0.84.2

- **背景子任務因 API 錯誤死掉時，下一次派工就釋放它的名額。**擁有者交辦（Game-G3 回報，2026-12-04）：一個被 Claude Code 自動放到
  背景的子任務因 `oauth_org_not_allowed` 死掉，Claude Code 沒有發出結束事件、也忘了這個任務，名額要等 30 分鐘沒動靜才收回，期間每次派工都被拒。
  現在派工前會看 Claude Code 自己的紀錄：子任務標記為已結束、最後一筆是 API 錯誤、而且靜止 2 分鐘以上、又沒有自己的背景工作時，立刻釋放並記入
  進度表。審查兩輪後由擁有者裁定接受兩個極端情況的殘留風險。ADR `Memory/tasks/20261204-113240-bg-agent-api-error-release/`。
- **瀏覽器測試會先找全域安裝的 playwright-core。**之前只找 npx 快取，只用 `npm i -g playwright-core` 安裝的 Mac 會顯示 A1 沒量到。

## 0.84.1

- **修正：沒有標題的分頁（about:blank，也就是每個瀏覽器的第一個分頁）被標了兩次**，變成 `[A9450-1 WIN] [A9450-1 WIN]`。
  瀏覽器會把標題最後的空白刪掉，比對標籤的規則因此認不出已經標過。WIN 用已安裝的 0.84.0 實際開一個 A 瀏覽器時發現；
  測試現在會檢查每個分頁只有一個標籤。
- **修正：看守程式（keeper）停掉後沒人重啟。** 它在瀏覽器身分對不上時會結束；現在 `run` 和 `label` 都會把它重新叫起來。
- skill 規則 1 補一句：已經用自己的程式、在範圍**外** port 開瀏覽器的專案可以照舊。
- 實測（跨兩次獨立的指令）：`open` 結束後，Chrome 和看守程式都還活著，新分頁會被標上。

## 0.84.0

- **新功能：`browser` skill —— 代理用的瀏覽器有編號、有登記、有標籤。** 擁有者 2026-12-04 要求：代理要能用互動方式開瀏覽器
  讓擁有者登入、通過真人驗證；不同代理約定好誰用哪個編號、不互搶；分頁名稱寫清楚 M（真人互動）或 A（全自動）、編號和
  第幾個分頁。新工具 `skills/browser/tools/browser.cjs`（Node 22+，不需安裝套件；操作時用全域的 `playwright-core`）：
  `open`、`claim`、`label`、`run`、`release`、`close`、`list`、`doctor`、`unlock`。範圍每台機器自己設
  （`browser_ports`，預設 M 9400-9449、A 9450-9499）。工具從不強制結束程式、從不刪任何東西，也從不關 M 瀏覽器
  （擁有者決定：用完標成 `閒置`，由擁有者自己關）。
- **變更：`skills/cowork/tools/browser_tabs.cjs` 拒絕範圍內或已登記的 port**，執行中的 `keep` 在它的 port 被劃進範圍時會停下。
  同一頁上兩種標籤程式會讓整個瀏覽器卡死（第一輪審查實測），所以兩支工具互相拒絕對方的 port。
  ⚠ 0.84.0 以前的 `browser_tabs.cjs` 沒有這個拒絕：不要手動拿它去標範圍內的 port。
- 設計（ADR）經三輪審查（Claude、Codex、Codex）都被退回，最後由擁有者裁決接受；每個修正都有對應的測試
  （`Tools/Debug/test_browser.py`）。ADR：`Memory/tasks/20261204-083500-browser-standard/`。

## 0.83.2

- **修正：session 開始時的提示把暫存路徑接錯位置。**0.83.0 組這段文字時，填入的值順序錯了：暫存路徑被接到「BEFORE any dispatch」後面，
  「intermediate files under」後面反而是空的。DevWK-Mac 在重開後第一個發現。現在順序正確，組文字的部分抽成 `session_text()`，
  測試會實際組出這段文字並檢查（把順序改回錯的，測試就會失敗）。只影響給 AI 看的提示文字；派工時第 8 條規則裡的路徑一直是對的。

## 0.83.1

- **沒設 `scratch_root` 時，提示擁有者為什麼要設、建議設在哪裡。**擁有者 2026-11-25：「dispatch 也要檢查如果這個設定值是空的就提示
  owner，提供建議給 owner（告知為什麼要設這個，並建議設到什麼路徑）」。每個工作階段第一次真的放行的派工，在畫面上說明原因並給這台機器
  的建議路徑：Windows 上專案所在磁碟不是系統碟時就用 `<那顆碟>:\Cache\dg-scratch`；macOS/Linux 上找另一顆碟上的快取資料夾
  （例如在獨立磁碟上的 `~/.cache`）。只提示、不擋派工；碟只是沒掛上時不提示（那是 0.83.0 的退回）。

## 0.83.0

- **任務的 scratch 可以放到這台機器的暫存碟。**擁有者 2026-11-25：「希望各 task 的 scratch 也放去專門用來放不重要的暫存檔的磁碟」，
  並選定「1 D、2 設定檔、3 退回」，再補一條「在發現問題時在可以停下來的時候就停下來並提示要求處理」。在**這台機器的**
  `~/.claude/dispatch-guard/config.json` 設 `scratch_root`（專案自己的設定檔不讀這個值），並在那個資料夾裡放一個空的
  `.dispatch-guard-scratch-root` 標記檔；之後 scratch 放在 `<scratch_root>/<專案代號>/<任務>/scratch/<編號>/`，完全不在專案資料夾裡。
  資料夾不存在（碟沒掛上）就退回專案裡的 scratch；其他任何問題（沒有標記檔、路徑寫法不對、是連結、指到專案裡、代號被別的專案佔用）
  都會**擋下每一次派工**並在畫面上告訴擁有者。路徑在每次工作階段開始和每次派工時重新判斷，規則第 8 條永遠帶當下有效的路徑。
  清理工具在暫存碟上只刪 `<根目錄>/<代號>/<任務>/scratch/<編號>/` 底下的東西、檢查途中的連結，根目錄不可用時一律拒絕。
  證據改成**複製**到 `evidence/`：先寫成 `.partial`、確認完整、改名後才引用（取代 0.82.0 的「搬」）。新模組 `hooks/scratch_root.py`。
  ADR `Memory/tasks/20261125-203407-scratch-root-on-cache-disk/`（Codex 審查一輪加三次核對；「工作途中碟被卸載」的殘留風險由擁有者接受）。

## 0.82.0

- **任務的 `scratch/` 永遠不進版控，要留的東西搬到 `evidence/`。**擁有者 2026-11-25：「scratch 應該要 ignore,
  需要留的東西歸檔到其他路徑才對」。舊規則一邊說「證據留在 scratch」、一邊說「會 commit 就把 scratch ignore」，
  兩句講的是同一個資料夾，各專案只好各自解讀；有一個專案把 scratch 全部納入版控，加上沒 ignore 的建置產物，
  VS Code 的 git 監看讓 Mac 的 CPU 滿載了將近兩天。現在：每個專案 ignore `Memory/tasks/*/scratch/`；
  要留的東西（範圍跟以前一樣）搬到 `<task>/evidence/<NN>/`，**先搬、確認搬到了，再寫引用**；憑證、機器識別碼不能進
  `evidence/`。改了 `dispatch-protocol` 技能（兩種語言）、每個子任務提示詞前面附加的規則第 8 條、session 開始時的提示、
  續跑時的重建說明。已經把 scratch 納入版控的專案：預設只加 ignore 那一行，已追蹤的不動；要把舊的移出版控是選擇性的，
  需要該專案擁有者同意，步驟寫在技能裡。這個 repo 本身照預設做：加了 ignore，原本追蹤的 5,568 個檔案不動；
  快照檔的 ignore 規則擴大到整個任務資料夾。ADR `Memory/tasks/20261125-201217-scratch-always-ignored/`（Codex 審查一輪）。

## 0.81.2

- **Mac 設了 `CLAUDE_CONFIG_DIR` 之後，用量照樣讀得到。**擁有者 2026-11-22：「claude usage watcher 好像查不到用量了」。
  設了這個環境變數，Claude Code 會把登入憑證改存在鑰匙圈的 `Claude Code-credentials-<設定資料夾路徑 sha256 前 8 碼>`，
  並且只更新這一個；舊的 `Claude Code-credentials` 就放著過期。之前只讀舊名稱，所以 token 過期後每次查詢都說
  `OAuth token expired`，Mac 上的用量停了九個小時。現在兩個名稱都讀，取到期時間比較晚的那個；`.credentials.json`
  也改從 `$CLAUDE_CONFIG_DIR` 讀（沒設就照舊是 `~/.claude`）。

## 0.81.1

- **用量查詢被限速時，照伺服器說的時間再試。**擁有者 2026-11-18：「對方說等 11 分鐘，就等 11 分鐘」。`/api/oauth/usage`
  回 429 時帶的 `Retry-After`（秒）現在記在 `fetch.429`，下一次查詢就排在那個時間之後，取代原本 2、4、8、16 分鐘的倍增等待；
  仍以 30 分鐘為上限、`fetch_seconds` 為下限。沒帶這個標頭的 429 照舊倍增。實測：這個帳號 13:24 起持續 429，`Retry-After 692`；
  換成 Claude CLI 的 User-Agent 結果一樣，Claude Code 自己也呼叫同一個端點，所以沒有別的來源可以讀。
  `fetch.log` 的 429 行現在附上 `(Retry-After N s)`。

## 0.81.0

- **瀏覽器分頁標上「埠-編號 角色」的小工具，放進外掛（從 Game 移植）。**擁有者 2026-11-14：「請你在 tab 頁籤上面標注號碼與使用人的名字」
  「未來不管誰開 Play Wright 都要這樣處理」；2026-11-15：「加進這個 plugin 中」。`skills/cowork/tools/browser_tabs.cjs`：
  `label <埠> <角色> [網址片段]` 標自己的分頁，`keep <埠>` 每秒把換頁後掉了的標籤補回。直接跟 Chrome 的除錯埠溝通，不需要 Playwright、
  不用安裝任何套件（Node 22 以上）。不搶別的角色的分頁；一個瀏覽器只跑一個守門程式；不會關分頁或瀏覽器；頁面裡的程式碼與 Game 版一致，
  兩邊同時跑不會互相打架。協作規則 `coordination.md` 2.10。ADR：`Memory/tasks/20261115-090000-browser-tab-labels/ADR.md`。

## 0.80.0

這一版連同 0.79.0 一起發布（0.79.0 沒有單獨發布過）。

- **log 在結果記錄好之後就刪。**擁有者 2026-11-14：「log 只是為了萬一中斷時能看到進度，所以工作完成、結果寫入報告和數據表後就可以刪」、
  「只刪 log」、「只管以後」、外部模型「保留最終回覆」。某一次執行（子任務、Codex 呼叫、測試）的結果寫進報告、數據表或
  `progress.md` 後，由啟動它的人先把只有 log 才有的東西（數字、出錯那一行、session id）抄過去，再用絕對路徑刪那一個檔案。
  探測、測試資料、量測用的副本、報告引用的檔案照留；git 已追蹤的 log 不動。改在 dispatch-protocol（中英）和子任務規則第 8 條，
  寫法與全域 user-CLAUDE.md（dev-workstation a277b7f）一致。ADR：`Memory/tasks/20261114-105000-delete-logs-after-report/ADR.md`。
- **主 session 自己寫的任務產物也要放進任務資料夾（WIN，74e2546）。**擁有者 2026-11-13「請你處理」：Claude Code 的系統提示叫每個
  session 一律用它的 scratchpad，結果 Apo-E1 把任務產物寫在那裡。SessionStart 的提示和 dispatch-protocol（中英）現在寫明這條規則
  也管主 session、而且優先於系統預設；只提醒，不擋。

## 0.79.0

擁有者 2026-11-12：「不應該有開關，應該直接可以運作才對，只要擁有者命名了就要成功，未來除非擁有者改名，否則就要一直成功自動改名」、
「任何人 update 了 plugin 都要能運作才對」。

- **擁有者取的名字，重開後自動恢復，不用任何設定，每個專案都生效。**有人在的 session 重開（resume）時，如果它有存著的名字 N，
  開始時先變成 `N_`（擁有者選的底線），擁有者傳第一句話時改回 `N`。因為是 hook 在這一輪設的名字，之後才開的遠端控制也會拿到 N
  （FINDINGS 2026-11-11）。同一個名字 Claude Code 會直接忽略，所以要先換再換回來。
- `N_` 期間用 `N` 傳訊息照樣送得到（名字前綴唯一就會送達，2026-11-12 實測）；有別的名字也以 N 開頭時，寄件人會看到候選清單。
- 擁有者在中途改名，以擁有者的為準。別的活 session 已經用了 N，就不搶，留在 `N_` 並請 session 告訴擁有者。
- 不恢復：含空格、中文或 `.` 的名字；全新分頁、內容壓縮、`/clear`、子 agent、無頭 session。在第一句話之前就開的遠端控制會叫 `N_`；
  重開前就叫錯名字、重新連上的遠端控制還是錯的（要手動改一次）。
- 0.77.0 的角色設定還在：兩個鍵都設了，恢復的是角色名字（同樣兩步）。ADR：`Memory/tasks/20261112-144435-owner-name-restore/ADR.md`。

## 0.78.1

擁有者 2026-11-12：主動停掉代理後，名額不該還要空等。

- **用 TaskStop 成功停掉背景代理時，它的派工名額當場收回。**之前要等到它最後一次動作後 30 分鐘
  （`slot_ttl_min`）才回收；今天 Game-Mac5 停掉代理後，下一次派工被擋了兩次，最後是手動改名額檔才派出去。
  只認 `task_type: local_agent`；停掉的是背景 shell 就不理。名額會先核對紀錄，所以別的派工佔著的名額不會被誤放。
  log 記 `RELEASE(background stopped)`。ADR：`Memory/tasks/20261112-1440-taskstop-release/ADR.md`。
- 沒涵蓋：按 Esc 中斷「前景」代理，行為不變。

## 0.78.0

擁有者 2026-11-12：「強制」—— 重開後的 session 讀到「先報到」的提醒卻跳過，今天量到兩次。

- **新的 guard `guard_wake_checkin`。** 有人在的 session 被重開（resume），而 repo 裡有別的活 session 或用過 cowork 時，
  第一次不是報到的寫入（任何檔案工具）或 `git commit` 會被拒絕一次。報到＝寫進協作板、帶有自己 session id 的內容：
  用檔案工具寫進 `cowork_checkin_dir`（沒設就是路徑裡有 `checkin` / `cowork` 資料夾，`skills/` 除外），或提交時工作區
  ／暫存區相對 HEAD 新增的一行帶有這個 id（hook 在串接的 `git add` 之前就執行，所以兩者都看）。已經是最新的就重試，
  一樣放行；之後不再擋。
- 無頭 resume（照協作規則不該報到）、子 agent、`/clear`、內容壓縮、鬧鐘、閒置太久都只有原本的提醒、不擋。
- 推翻 ADR 20261001-085000 D8「只提醒、不拒絕」，用的是 D8 自己寫的重新評估條件。新 ADR：
  `Memory/tasks/20261112-074900-wake-checkin-enforced/ADR.md`；MAC 先審（一個阻擋問題：無頭 resume），Claude 審查員一輪
  判 REJECT（串接提交時板子還沒加入暫存區），已修並有那個形狀的測試，沒有再送審。
- 已知沒擋到的：透過 shell 的寫入要到提交才檢查；第一輪只讀不寫的 session 不會被擋；完全沒人打字時不會動作
  （那要靠之後可選的 `initialUserMessage`）。
- 新測試 `Tools/Debug/test_wake_checkin.py`；README 協作流程圖的「報到」格改成紅色（hook 會擋）。

---

## 0.77.0

擁有者 2026-11-11：「先做本地端改名」、「A」—— 重開後不用再一個一個 /rename，session 自動用角色的名字。ADR：`Memory/tasks/20261111-213912-auto-role-identity/ADR.md`（第 4 版）。

- **新的 hook `hooks/role_title.py`（SessionStart、UserPromptSubmit）。** 專案在 `.claude/dispatch-guard.json` 設
  `cowork_checkin_dir`（報到檔資料夾）和 `cowork_name_format`（例如 `"Game-{role}"`）才會啟用，兩個都要設。
  角色＝報到資料夾裡「唯一一個」寫著這個 session id 的 `*.md` 的檔名。
- **只在名字不一樣時才改。** 重開（resume）時 Claude Code 本來就會恢復舊名字，所以名字已經對就什麼都不做；
  不對（例如手動改過，或全新分頁剛寫好報到檔）就用 hook 的 `sessionTitle` 改回角色名字。不送訊息、不多跑一輪。
- **不會搶別人的名字：** 另一個還開著的 session 已經叫這個名字就不改，並告訴 session；讀不到 session 清單也不改。
  兩個報到檔都寫著同一個 id 也不改。沒人看的 session（`claude -p`）完全不動。
- **遠端（Remote Control）的名字不在範圍內**：hook 改的名字不會推到已經存在的遠端連線，另列待辦（`Memory/PENDING.md`）。
- 測試：`test_role_title.py`（8 組，三個破壞測試都抓得到）。

---

## 0.76.3

擁有者 2026-11-11：「做」—— Game-Mac6 實測產圖有自己的額度，0.76.2 的「產圖扣主額度」是錯的。

- **產生圖片有自己的額度，伺服器的用量查詢不會列出來。** 11-11 05:32 起，121 個 session 的 `image_gen` 回
  `image generation failed: http 429 ... usage_limit_reached ... resets_at 14:46`，同時主額度 5 小時只用了 5%–77%，文字照常可用。
  0.76.2 的錯：只數了「有呼叫產圖」的 session，沒有讀工具回傳的錯誤。
- **`--codex-verdict` 會讀 Codex 最近 24 小時的紀錄**（`$CODEX_HOME/sessions`），找最新一次產圖被拒，在同一行後面加
  `| limit image generation: WAIT until <時間>`，`--json` 的 `limits` 多一筆 `image_generation`。時間過了、或之後產圖又成功
  （只認 `image_gen` 自己的結果，`view_image` 讀圖不算）就不再顯示。只回報、不擋，主額度的結論與離開碼不變。
- 測試：`test_codex_usage.py` 新增產圖額度情境，並讓整組測試改用空的 Codex 紀錄夾，真實紀錄不會混進測試。三個破壞測試都抓得到。

---

## 0.76.2

擁有者 2026-11-11：「修正 plugin 就好」—— 0.76.1 的前提「文字和圖片是分開的額度」實測不成立。

- **產生圖片扣的就是主額度 `codex`。** 這台 Mac 的 Codex 紀錄（`~/.codex/sessions`）裡，11-11 01:00 之後有 150 個
  呼叫 `image_gen` 的 session，全部記在 `limit_id: codex`。
- **`premium` 是主額度用完後的備用扣款（團隊工作區點數）。** 11-10 23:58 主額度 5 小時到 100%（01:06 重設），之後
  23:57–00:01 的 49 次呼叫改扣 `premium`，點數是 0，全部回「Your workspace is out of credits」。那段時間主額度本來就是
  WAIT，所以判斷本身沒錯，**程式不改**。
- PROTOCOL.md「8. Codex verdict」與 README 拿掉「例如圖片額度」，並寫明：看到 `premium` 的點數用完，就是主額度在 WAIT，
  等它重設，不必請人補點數。

---

## 0.76.1

擁有者 2026-11-11：「是，請加入判斷」—— Game-Mac6 回報 Codex 的文字和圖片是分開計算的額度。

- **Codex 用量判斷改成每種額度各給一個字。** 伺服器列出的每一種額度（`rateLimitsByLimitId`）都接在同一行後面：
  `| limit <名稱>: <字>[ until <時間>] - <動作>`，`--json` 多一個 `limits` 清單。名稱用額度自己的 limitName，沒有就用 id；
  不寫死「image」，因為兩台機器目前都只看得到 `codex` 這一種。
- **只有主額度 `codex` 決定結論、離開碼和把關**；其他額度用完只回報、不擋，也不通知你 —— 從指令看不出一次呼叫會用到哪一種額度。
  只有 `codex` 一種額度時，輸出和 0.76.0 一字不差。
- ADR 補充 `Memory/tasks/20261110-164252-codex-usage-gate/ADDENDUM-0.76.1.md`，Codex 審一輪：判 REJECT，理由是「和 0.76.0 完全一樣」
  說得太滿。已修正：拿掉「頂層沒資料就改讀分類表」的備援，主額度的判斷和 0.76.0 完全相同。
- `test_codex_usage.py` 新增兩種額度、只有 codex、只有分類表、名稱缺漏或格式錯誤的情境。

---

## 0.76.0

擁有者 2026-11-10：「你覺得怎麼設計去避免 codex 撞到上限後 agent 還一直叫說不能用，或是默默地再也不用」、
「如果會知道，就不用問，記下下一次哪時候可以用，用量重設後繼續用就好」、「免費重設券不要用就對了」。
四方（DevWK-Win、DevWK-Mac、DispatchGuard-Win、DispatchGuard-Mac）先定案設計，ADR 經兩輪審查（Claude、Codex），
兩輪的阻擋問題都已修正；Codex 複查時最後判定仍是 REJECT，只剩一個多行文字的情況，已修正並有測試涵蓋，沒有再送審
（擁有者授權由 WIN 判斷）：`Memory/tasks/20261110-164252-codex-usage-gate/ADR.md`。

- **新指令 `usage.py --codex-verdict [--json]`**：直接問 Codex 伺服器（`codex app-server` →
  `account/rateLimits/read`，不呼叫模型），回答 GO／PACE／WAIT <時間>／UNAVAILABLE <原因>／OFF，離開碼 0–4。
  整台機器共用一份快取（GO/PACE 60 秒、其他 5 分鐘），同時只有一個程序在查。新模組 `hooks/codex_usage.py`。
- **找 codex**：`config.json` 的 `codex.path` → PATH → 最新版 VS Code ChatGPT 擴充套件裡的 `bin/<平台>/codex`
  （macOS 的 PATH 上沒有 codex）。
- **新把關 `codex_gate`**：Codex 用量到上限（以伺服器數字為準）或 `codex.enabled` 為 false 時，拒絕 agent 的
  Codex 呼叫，寫明重設時間、叫它別問你。只讀快取、不在 hook 裡查詢；快取過期就在背景開一個查詢。查不到用量時一律放行。
  認得註解、引號、多行文字（heredoc）、`$( )` 與反引號，`grep codex`、`echo codex-notes.md` 這類不會被誤擋。
- **新把關 `guard_reset_credit`**：擋下使用免費重設券的請求（shell 與檔案寫入），任何用量狀態下都開著。
- **同一件事每台機器只告訴你一次**：狀態用固定的名稱記，不含時間，重設時間變動不會重複通知；恢復 GO 才清掉。
- **查詢壞掉時照用 Codex**（不會因為查不到而從此不用），Codex 自己的 session 紀錄只當附註，不會判成 WAIT。
- 新檢查 `Tools/Debug/test_codex_usage.py`：用假的 codex 演出每一種伺服器回應，並確認只送出三個讀取用的方法。
  Windows `test_all` 29/29。

---

## 0.75.17

擁有者 2026-11-02：「DispatchGuard-Mac 有在線上，DevWK-Win 會找你討論事情，請你們一起解決」。

- **`unattended-work` 不再要求 agent 自己印一行英文確認句。** dev-workstation 新的 Stop hook 會擋下主要是英文的回覆（擁有者的
  「回覆用正體中文」規則），而這支 skill 規定第一個輸出要照抄 215 個字元的英文橫幅，所以每次載入都會被擋一次，agent 兩條規則
  不可能同時遵守。DevWK-Win 在 150 個真實回合量到：90 次被擋裡有 7 次只是因為這行橫幅；不印之後變 83 次，沒有新增、也沒有放錯。
  「skill 有載入」的證據本來就是 hook 自己顯示的 `⭐ unattended-work ACTIVE — dispatch-guard saw the skill invoked`（0.71.0），
  agent 印的那行早就記載為「宣稱，不是證據」；hook 那行不是模型文字，不會被中文檢查算進去（DevWK-Win 實測）。
  六條規則的摘要和「不打算遵守哪一條就說出來」保留，改成用 owner 的語言說。
- 這是 0.71.0 決定（hook 的提示是證據、agent 的那行是宣稱）的延伸，不是新的架構判斷，所以沒有另寫 ADR。
- 叫 agent「印出 ACTIVE 那一行」的提示一併拿掉：`hooks/unattended.py`、`cmd_guards.py` 的 guard_unattended_first 理由、
  `dispatch_gate.py` 的宣告提示；README 兩張流程圖同步。
- **新的關卡：** `test_skill_frontmatter.py` 檢查任何 `skills/*/SKILL*.md` 都不能要求 agent 照抄印出一行（比對要求的字句，不比對橫幅
  本身）；舊的寫法放回去兩個語言版都會被抓到，cowork 裡「工具輸出第一行寫版本」那句、和 hook 那行的描述不會被誤抓。Windows
  `test_all` 28/28。

---

## 0.75.16

擁有者 2026-11-01：「我需要每個 VSCode 都開 Usage Watch … 請修正 plugin 程式，即使開多個 usage.py 也只打一次查詢，不要各自查詢」，並要求 Win / Mac 通用。

- **現象：** 用量 API 持續回 429（10/14 起 622 筆，10/30、10/31 各約 70 筆）。這台 Mac 同時有 3 個 `usage.py --watch`
  （每個 VS Code 視窗一個），而 10/30 以來出現 429 的 96 個秒數中，有 42 個是同一秒送出 2–3 個請求。
- **原因：** 「上次是誰查的」原本是先讀時間戳、再寫入新的兩個步驟。同一瞬間到達的程序全都讀到舊的時間戳，全都去查。
  原程式註解就寫著「fetch.log 出現成對 429 時要升級成真正的鎖」。
- **修正：** 檢查與登記這兩步改由一個 `O_CREAT|O_EXCL` 鎖檔（狀態資料夾裡的 `fetch.lock`）包住，Windows 與 macOS 通用。
  同時到達的程序只有一個能拿到鎖，其他的直接不查；鎖只持有幾毫秒，持有的程序若當掉，10 秒後鎖檔視為失效並清除。
  0.75.15 的 429 加倍退避也在鎖裡面判斷。每個視窗照樣可以開自己的 watcher，數字都來自同一份紀錄。
- **測試：** 新的 `test_fetch_single_flight.py`（在 `test_all` 裡）：16 個程序在同一瞬間要求，連續 5 輪，每輪只有 1 個被允許查詢；
  拿掉鎖時 16 個全被允許（突變測試，4 個突變全部被抓到）。
- **以機器為單位（擁有者 2026-11-01 確認：「這個查詢應該以機器為單位而不是以帳號為單位」）：** Mac 和 Windows 登入同一個帳號
  （`acct` 雜湊比對相同），兩台機器各自每段時間查一次，不做跨機器協調。
- 證據：`Memory/tasks/20261101-070355-usage-single-flight/`。

## 0.75.15

擁有者 2026-10-29 看到 watcher 整排 `--`、`(43 min old)`，選「加長退避」，並要求「顯示出這種狀態」。

- **用量 API 連續回 429 時，重試間隔加倍。** 原本每次失敗都只等一個 `fetch_seconds`（120 秒）再試，`fetch.log` 記到
  22:04 起每兩分鐘一個 429、連續 21 次。現在連續的 429 記在 `fetch.429`，等待時間 2、4、8、16 分鐘，最多 30 分鐘；成功一次就清掉。
- **watcher 上的圓點換成 🚫**，附註寫 `API 429 since HH:MM, next try HH:MM`；`--verdict` 那行的
  `[data N min old - may understate]` 也加上同一句，讓 session 知道它看到的是被擋住前的舊數字。gate 的判斷方式不變。
- 驗證：`usage.py --selftest` 加上連續兩次 429 後要等 240 秒、上限 30 分鐘、成功清除、🚫 與附註出現；Windows `test_all` 27/27。

---

## 0.75.14

擁有者 2026-10-28 選「只改技能說明」。

- **背景代理佔著名額時，結束這一輪前要先設好自我喚醒。** `dispatch-protocol` 拒絕 #2（中英兩版）加兩條：結束這一輪前用
  ScheduleWakeup 或 CronCreate 設約 30 分鐘的喚醒；收到「waiting on its own background work」先看報告檔在不在、代理在等什麼，
  報告已寫好、等的只是等待或輪詢迴圈就停掉那個工作，把代理當成做完。實測 2026-10-28（Mac，Claude Code 2.1.299）：代理寫完報告後
  卡在一個永遠對不上的 `until grep -q "^real"` 迴圈（zsh 的 `time` 不印 `real`），「finished」通知永遠不來；派工的 session 照舊規則
  等它、沒設喚醒，睡了將近 8 小時。停掉迴圈後一分鐘內就收到「finished」。gate 的行為沒有變：這只是技能說明，代理不照做仍然會停住。

---

## 0.75.13

擁有者 2026-10-22：「scratch 有時候會有非常多層，你的腳本可以加入嗎? agent 會知道他需要刪多少層?」

- **`scratch_clean.py` 不再有層數上限。** 0.75.12 的刪除是遞迴寫法，Python 大約 1000 層就停：實測一棵 1100 層、最深路徑
  2334 字元的樹，0.75.12 直接 `RecursionError`、什麼都沒刪、也沒印最後一行。改成迴圈後同一棵樹整個刪掉；`--build` 往下找
  建置資料夾本來就是迴圈，1100 層底下的 `node_modules` 也找得到。
- Windows 路徑超過 260 字元時改用 `\\?\` 長路徑寫法刪除，沒開 LongPathsEnabled 的電腦也刪得掉（這台有開，那個情況沒實測）。
- agent 不需要知道要刪幾層：給最上層那個資料夾，底下不管幾層都會刪；`--build <子任務資料夾>` 會在任何深度找建置資料夾。
  唯一的限制是給的路徑本身要在 `scratch` 底下至少兩層，太淺時的拒絕訊息會直接說該改給什麼（裡面的東西，或用 `--build`）。
- 驗證：`test_scratch_clean.py` 加 1100 層（Mac 上 300 層，macOS 絕對路徑上限 1024）的整棵刪除與 `--build`；10 個突變仍全被抓到。

## 0.75.12

擁有者 2026-10-22：「能不能先寫好刪除指定 scartch 路徑下那些暫存、不需保留檔按的腳本，然後帶上路徑參數呼叫腳本來處理?」

- **新工具 `hooks/scratch_clean.py`：刪 scratch 的唯一做法。** 用 `bash ~/.claude/dispatch-guard/run.sh scratch_clean.py
  <路徑>...` 呼叫（每個路徑整個刪掉），`--build <資料夾>` 只刪 rule 8 列的建置資料夾，`--dry-run` 只列計畫。呼叫它的指令裡
  沒有 `rm`，Claude Code 的危險刪除檢查（0.75.8、0.75.9、0.75.11 擋的那三種）不會觸發 —— 實測（Windows，2.1.291）：
  用 `$S/$k`、沒指派的變數、先 `cd` 再給 `out/*` 呼叫它，都直接執行。
- **它拒絕刪的：** 不在 `scratch` 資料夾底下至少兩層（`scratch/<子任務>/<東西>`，整個子任務資料夾是它的證據）、
  `scratchpad` 底下至少一層的路徑；含 `..` 的路徑；從最外層 scratch 往下途中經過連結或 junction 的路徑（否則會刪到別處）；
  git 有追蹤的檔案（從 scratch 資料夾本身問 git、不分大小寫）；任何答不出來的檢查一律拒絕。刪除範圍裡遇到連結只拆連結本身；
  唯讀的硬連結檔不改權限（改了會連帶改到原檔）。每個路徑印一行，最後一行 `scratch_clean: <n> deleted, …` 是報告證據，
  沒有最後一行代表沒執行。
- 子代理收到的 rule 8、dispatch-protocol skill（中英）改成指向這支工具；0.75.8、0.75.11 兩種退回訊息也用原本 `rm` 的
  路徑寫法提到它（`scratch_clean.py out/*`、`scratch_clean.py "$S/$k"`），刪的範圍不變；0.75.9 那種（rm 多半只是 sed 字串
  裡的文字）不提。
- 驗證：`Tools/Debug/test_scratch_clean.py`（`test_all` 的 `scratch clean`）：拒絕的情況全用 `--dry-run` 跑，壞掉的檢查只會
  讓測試失敗、不會真的刪；10 個突變全部被抓到。ADR（審一輪，REJECT 的兩個阻擋問題已修）：
  `Memory/tasks/20261022-212421-scratch-clean-script/`。Mac 還沒量；已在跑的 session 要重開才拿到。

## 0.75.11

擁有者 2026-10-22：兩張 Windows Game session 卡在「Allow this bash command?」的截圖（「又有卡住的情況」「又一個」）。

- **第三種 Claude Code 會擋的刪除：兩個它推不出值的變數。** `S=… && for k in …; do D=$S/$k; rm -rf "${D:?}"; done`
  沒有 `cd`、沒有函式，0.75.8、0.75.9 都不擋，但 Claude Code 會停下來等擁有者核准（略過權限模式也放不掉）：「This
  command sets $D from `$S/$k`, which is the filesystem root when the variable in it is empty … A `${D:?}` guard does
  not help」。Windows（Claude Code 2.1.291）實測規則：刪除目標裡有**兩個以上**沒加 `:?` 的變數（經由同一條指令的
  `D=` 也算），而其中任一個在刪除之前沒被這條指令指派過（`for` 迴圈變數、環境變數），或刪除之前已經跑過一個迴圈
  （`done` 在前，連迴圈後才指派的也算）——就會被擋。一個變數（`"$X/a"`）、迴圈前就指派好且刪除在迴圈**裡面**、
  沒有迴圈且都已指派（`k=a && rm -rf "$S/$k"`）、每個變數都加 `:?` 的，都直接執行。
- `guard_held_delete` 加第三種判斷 `_unresolved_rm()`，擋下時給實測會直接執行的改寫：`rm -rf "${S:?}/${k:?}"`
  （或 `D="${S:?}/${k:?}"; rm -rf "$D"`），或迴圈寫死絕對路徑。log 記 `CMD-HELD-DELETE(unresolved)`。
- 驗證：`test_held_delete.py` 加 10 種會被擋（含擁有者第二張截圖原文）、14 種不會擋的實測寫法；6 個突變全被抓到
  （第 7 個只在 `D=x rm "$D"` 這種沒量過的寫法上有差別，已在腳本註明）。補充說明：
  `Memory/tasks/20261021-105230-held-delete-guard/ADDENDUM-0.75.11.md`。Mac 還沒量；已在跑的 session 要重開才拿到。

## 0.75.10

擁有者 2026-10-22：「請你加你提到的小修法」。

- **其他 session 傳來的訊息，不再被當成擁有者宣告無人值守。** 其他 session 的訊息也是以提示文字送進來，
  `note_unattended_declaration()` 會比對裡面的字詞：一個 peer 寫了「so unattended runs never stop」（之後又寫了
  「無人值守」），就把這個 session 那個不會清掉的標記立起來了 —— 之後派工時超過 `max_model_price` 的模型會直接被拒
  （平常會跳窗問），第一次派工也會被擋到載入 `unattended-work` 為止。gate log 實測：
  `2026-10-22 09:43:39 UNATTENDED-DECLARED word='unattended'`。現在比對前會先拿掉 `<cross-session-message …>` 區塊，
  `origin.kind` 是 `peer` 的直接跳過；擁有者自己的話照樣算，跟 peer 訊息貼在一起時也算。
- ⚠ hook 收到的內容究竟帶標籤還是帶 `origin`，沒有量到（session 紀錄兩樣都有）。只出現在 peer 文字裡的字詞會記一行
  `UNATTENDED-IGNORED … (wrapper|origin)`；萬一兩樣都沒有，就還會誤判，下一次誤判時就看得出來。
- 已知、沒改：擁有者自己描述目的的話（「…無人值守持續作業的目的」）也會被比對到 —— 0.70 的設計接受誤判（代價是一次拒絕），
  要不要改比對範圍由擁有者決定。
- 驗證：`test_guards.py` 加三種情況（包著標籤的 peer 訊息、`origin` 是 peer、擁有者的話夾著 peer 訊息）；兩個突變
  （拿掉標籤剝除、拿掉 origin 判斷）都被抓到。Windows `test_all` 全過。0.75.9 的重新解析寫法也在 Windows 量過
  （Claude Code 2.1.291）：J01、K10、L02、L04、C-L4-only 會被擋，F01、F02 不會 —— 跟 Mac 一樣。

## 0.75.9

擁有者 2026-10-22：DevWK-Mac 的一個指令「又要求 Owner 確認 … 應該要由閘門擋下要求改寫，避免作業暫停等待回應」。

- **又一種會被 Claude Code 擋下的形狀，而且完全沒有 `cd`：** 指令裡**定義了 shell 函式**（`name() {`、`function name {`）
  或用了 **`eval`** 時，Claude Code 會把單引號字串**再解析一次**；字串裡分隔符（`&&` `||` `;` `|`，有沒有反斜線都算）
  後面的 `rm`，只要目標在變數為空時會變成 `/`（`"$v"/`、`"$v"/*`、`"${v}"/`、`$v/`、`$v/*`），就要擁有者按確認 ——
  即使那只是文字（DevWK 那次是 sed 的取代字串裡寫著 `rm -rf "$lock"`）。
- **修正：** `guard_held_delete` 多一個分支，先擋下並說明改寫方式：把那段文字用 Write 工具寫進檔案再傳檔案
  （`sed -f <檔案>`、`sh <檔案>`），或把函式放進腳本檔執行；真的要刪就讓目標不可能變成 `/`（`"${VAR:?}"/` 或寫死絕對路徑）。
  log 寫 `CMD-HELD-DELETE(reparsed)`；開關沿用 `guard_held_delete`。
- **界線是實測的：** VS Code 擴充套件自己的 Claude Code 2.1.304、headless、bypassPermissions，約 90 個形狀，每次都核對模型
  執行的是一字不差的指令；28 種被擋、63 種放行，兩份清單都釘在 `test_held_delete.py`（由實測檔案以 `repr()` 產生）。
  15 個突變全部被抓到。Mac `test_all` 26/26。
- 沒有實測、所以不擋的：`sh -c` / `bash -c` 帶會變成 `/` 的目標（模型拒絕執行探測）、Windows 上的同一組形狀。
- 證據與界線：`Memory/tasks/20261021-105230-held-delete-guard/ADDENDUM-0.75.9.md`、`scratch/03-reparse-probes/`。

## 0.75.8

擁有者 2026-10-21：「現在 Agent 要刪除 scratch 的時候會跳視窗問我，可以不要跳視窗問嗎? 這樣會造成任務暫停中斷」；
做法由擁有者選定：「擋下並退回改寫」。

- **跳窗的是 Claude Code 自己的檢查，不是 dispatch-guard，而且略過權限模式關不掉。** Claude Code 2.1.291 實測（無頭模式，
  Windows）：同一條指令裡有切換目錄（相對路徑的 `cd`/`pushd`、`(cd …)` 子 shell、Windows 上的 MSYS `/d/…`），又 `rm`
  一個單獨 `*` 結尾的相對路徑（`dir/*`、`*`、`./dir/*`、`"$D"/*`），它回「Dangerous rm operation detected … This requires
  explicit approval and cannot be auto-allowed by permission rules」；PowerShell 的 `Remove-Item <dir>\*` 被當成受保護路徑擋下。
  兩台 gate log 的詢問都是 0。代價：wii 有一次在 `cd /d/…/Build/Wii/app && … rm -rf contract/*` 上等了 7.3 小時。
- **新守衛 `guard_held_delete`（預設開，有自己的開關，壞掉就放行）。** 在 Claude Code 跳窗之前先擋下這些寫法，退回訊息給一個
  在**同一條**指令裡刪掉**相同**項目、而且實測會直接執行的寫法：絕對路徑、`D=<dir> && rm -rf "${D:?}"/*`，PowerShell 用
  `Get-ChildItem <dir> | Remove-Item -Recurse -Force`；並明說不要拆成兩次呼叫（下一次的工作目錄可能不同）。agent 當場改寫，
  任務不停。`dir/*.log` 這類有樣式的刪除、絕對路徑、`"${D:?}"/*`、加引號的磁碟機路徑 `cd` 都不擋 —— Claude Code 會直接執行。
  heredoc 內容和引號裡的字串當資料，不會被誤擋。排在相對路徑 `cd` 的警告之前。
- 子代理收到的 rule 8 和 dispatch-protocol skill（中英）各加一句同樣的提醒；gate 自檢固定這句話。
- 驗證：`Tools/Debug/test_held_delete.py`（`test_all` 的 `held delete`）透過 `main()` 驗 23 種會被擋、28 種會直接執行的實測
  寫法，加上突變、順序、開關、出錯放行、未蓋章 session；10 個突變全部被抓到。ADR 與量測：
  `Memory/tasks/20261021-105230-held-delete-guard/`（第一輪 REJECT，兩個阻擋問題用新量測回應）。
- ⚠ 已在跑的 session 要重開才會拿到；這個守衛對照的是 Claude Code 的檢查，Claude Code 更新後要重新量測。Mac 由 MAC 實測
  （VS Code 內建的 Claude Code 2.1.304）：相對路徑 `cd` 會被擋，POSIX 絕對路徑的 `cd`（加不加引號都一樣）會直接執行 ——
  守衛同樣不擋後者。

## 0.75.7

擁有者 2026-10-21：「請繼續」—— 修 Reglow-Mac1 回報的問題：子代理被系統放到背景跑時，gate 一啟動就把它當成「已回來」。

- **現象：** Claude Code 2.1.299 / 2.1.304 預設把 `Agent` 呼叫放到背景（它的 Agent 工具根本沒有 `run_in_background`），
  `PostToolUse` 在**啟動當下**就到，回傳 `isAsync: true`、`status: "async_launched"`、`agentId`。0.75.6 在這一刻就
  釋放「一次一個」的名額（第二個派工因此會被放行），還對每一個報告檔誤報「was never created」—— Reglow 9 次全中，
  這個 repo 自己的兩次 ADR 審查也各中一次。
- **修正：** 背景啟動時保留名額、標上代理 id，不檢查報告檔，改告訴模型「它還在跑、完成通知說 finished 之前不要派下一個，
  完成後自己確認 `<報告檔>` 存在」，`progress.md` 記一列 `LAUNCHED IN THE BACKGROUND`。名額在那個代理的
  **`SubagentStop`**（新訂閱的事件）才釋放，同時檢查報告檔（缺檔只顯示在畫面上），記一列 `FINISHED`。
- **「停下」不等於「做完」：** 代理自己啟動的背景工作（Bash 的 `backgroundTaskId`、巢狀背景代理）還在跑時，它的停下只是
  中途停下（實測：工作結束後同一個代理會被叫醒再停一次）—— 名額保留，記一列 `WAITING`。
- **背景代理自己的每個 hook 都會刷新名額時間**，所以 `slot_ttl_min` 量的是「沉默多久」而不是「多老」；跑 40 分鐘的背景代理
  不會被回收，死掉的照樣 30 分鐘後回收。名額已滿時的拒絕訊息會寫明哪個名額是背景代理、要等它的完成通知。
- **核准過期或換任務資料夾時**，編號超出目前核准數的背景代理名額也照算。
- **推翻舊的設計決策 2**（「背景派工結束時沒有任何 hook，所以無法計數」—— 實測是錯的）。要求背景執行（`run_in_background: true`）
  仍然拒絕，理由改成 owner 的規則；系統自己放到背景的照樣計數。代價：在 gate 這邊，已核准的 N 變成「有人做完就補」，
  「一批一批跑」要靠派工的人自己守（dispatch-protocol、README、PROTOCOL.md 都已改寫）。
- 不知道的：代理在等自己長時間的背景工作、超過 30 分鐘完全沒有 hook 時，名額會被回收（log 會寫明是背景代理）；
  `isolation: "remote"` 與被 `TaskStop` 停掉的背景代理沒有實測。
- ADR（兩輪審查：第一輪 REJECT 的兩個 blocker 已處理，第二輪 ACCEPT WITH NON-BLOCKING FINDINGS）與實測：
  `Memory/tasks/20261021-094254-harness-background-agents/`。新測試 `test_background_agent.py`（17 個突變全部被抓到）。

## 0.75.6

擁有者 2026-10-20（由 mac-initial-6c 轉達）：「請你通知他修改不刪 scratch 的提示」—— Game 在這台 Mac 上的子任務
scratch 三天長到 37 GiB（實測 37.30 GiB，多半是 iOS 專案副本與 Xcode 建置產物）。

- **規則改成「證據留著，建置產物刪掉」**（每個子任務 prompt 前面的第 8 條、dispatch-protocol 中英文兩版）：跑了什麼、
  印出什麼（含建置 log）、報告引用或結論依據的東西都留著；能重建的東西（專案副本、`node_modules`、`.build`、
  `DerivedData`、`SourcePackages`、`ModuleCache`、`target`、`dist`、`build`）在寫完報告之後、**只在自己的
  `scratch/<子任務>/` 裡**刪掉，報告寫明建了什麼、多大、已刪；派工的一方回收時量那個子任務的 scratch、清掉漏刪的。
- **絕不透過連結刪除**：Windows 先 `rmdir` 拆 junction，macOS / Linux 先 `unlink`；不用 `find -L`。
- 拿掉「任務資料夾會整包刪除或封存、scratch 不需要清理」—— 從來沒有任何東西做這件事。
- 沒有加 hook 強制：量一次 37 GiB 的 scratch 要 4.7 秒，hook 承受不起。已經存在的 37 GiB 屬於 Game，不在這裡刪。
- ADR（一輪審查，兩個 blocker 已處理）：`Memory/tasks/20261020-140124-scratch-keep-evidence-delete-build/`。
  gate 自我測試釘住新規則、確認舊句不會回來（3 個突變全部被抓到）。Mac `test_all` 24/24。

## 0.75.5

擁有者 2026-10-18：「請進行修正」—— Game-Mac1 在 02:53 被鬧鐘「喚醒」卻什麼都沒做，03:13 排程放棄。

- **原因：** 它的鬧鐘是在回合結束（Stop）時才自動上的。那一刻請 session 自己排 CronCreate 喚醒的那段話只印給人看
  （`for_screen`），模型讀不到，所以它沒排。它只能靠 OS 鬧鐘透過 relay 送跨 session 訊息叫醒，而那則訊息被留在它的
  收件匣「未讀」—— 它跑在 bypassPermissions，relay 是預設模式，這種權限模式不同的訊息會被扣住等擁有者核准（推論，
  擁有者當時的畫面沒有看到）。同一時間另一個有自己排 CronCreate 的 session 02:51 就醒了。
- **修正：** 這一次「回合結束時真的上了鬧鐘」、有人在看這個視窗、而且它還沒排同一個時間的喚醒時，Stop hook 擋一次
  回合結束（`decision: block`），把排 CronCreate 的指示交給模型；排好之後那一輪自然結束。每個鬧鐘最多一次（同一個
  鬧鐘之後的回合結束不會再上鬧鐘，也就不會再擋），接續的回合、子代理、無頭 session、沒有 `session_crons` 的舊版
  Claude Code 都不擋。log 一行 `ROUTE-A-ASKED`。
- **刻意不做：** 讓 relay 用跟對方一樣的權限模式送訊息 —— 那等於替擁有者核准，繞過「跨權限模式要核准」的保護。
- 推翻既有決定「on_stop 永不擋回合結束」（ADR 20260902-142400、20261001-085000 D7）；擁有者做了 PENDING 裡
  2026-10-01 那一項的決定。ADR：`Memory/tasks/20261018-161212-wake-held-and-route-a/ADR.md`（一輪審查，三個
  blocker 都已處理）。
- 測試：新增 `test_route_a_stop.py`（真的 `on_stop`，6 個突變全部被抓到）。Mac `test_all` 24/24。Windows 沒有重跑。

## 0.75.4

- cowork（MAC）：`cross-machine.md` 1.1 與 1.8 改寫為「透過 Remote Control 叫醒閒置的同伴，兩個方向各實測一次」
  （Windows → Mac 約 7 秒、Mac → Windows 約 12 秒，2026-10-15，兩台時鐘沒有互相校對）。只有文件，程式沒變。

## 0.75.3

- **已經裝好、但狀態列沒有 `refreshInterval` 的機器，session 開始時自己補上。** 0.75.2 只修了「全新安裝」那條路；
  在 0.75.1 以前全新安裝過的機器（Windows 開發機和 Mac 都是，2026-10-15 實測 `--status` 顯示 `⛔ NOT SET`）
  指令早就正確，gate 的 repoint / adopt 都在「不必改寫」時直接返回，所以計時器永遠補不回來，數字在兩輪之間凍住、
  而且讀起來偏低。現在 gate 在 session 開始時，對**本外掛的**狀態列補上計時器，並在 log 寫一行
  `STATUSLINE-REFRESH-ADDED`；別人的狀態列不碰，你自己設的秒數不動。⚠ 這台 Windows 機器上計時器是怎麼沒的
  沒有查到 —— 如果同一行在 log 裡一再出現，就是有別的東西在拿掉它。
- cowork（MAC）：透過 Remote Control，`SendMessage` 也叫得醒閒置的同伴 —— 等待的一方寫一行等待後可以結束這一輪；
  做完的一方把結果落地之後**一定要** `SendMessage` 給等待的同伴（push 或寫檔叫不醒任何人）；沒有已讀回條，
  幾分鐘沒回應就改用 watcher 或找擁有者。
- 驗證：新的檢查在 `test_install` 的 gate 自我修復那一段（補上、不重複、有記 log、選過的秒數不動、別人的不碰），
  五個突變（拿掉擁有權檢查、不存檔、蓋掉選過的秒數、不回傳、不記 log）全部被抓到。⚠ 接到 SessionStart 的那一行
  只能在真的開新 session 時驗證：更新後開一個新 session，`--status` 應該顯示 `statusline refresh : every 60s`。

## 0.75.2

擁有者 2026-10-15：「請與他協作完成 Mac 版的 Dispatch-Guard Plugin 讓這個專案可以在 Windows 或 Mac 系統環境運作,
自動辨識作業系統, 安裝並完成相關設定」。Windows（WIN）和 macOS（MAC）兩個 session 分工完成，往來紀錄在 `Memory/cowork/`。
MAC 照 README「安裝 A」從 GitHub 0.75.1 在 macOS 上真的裝一次、移除一次，找到下面的問題。

- **全新安裝的狀態列沒有 `refreshInterval`（兩個平台都一樣）。** `install.py --all` 在狀態列寫進去**之前**就檢查
  refreshInterval，找不到指令所以什麼都沒加；數字只在有互動的回合才會動，要再跑一次才補上。現在寫入狀態列的同一步就設好。
  ⚠ 只修了全新安裝；已經裝好的機器要到 0.75.3 才會自己補上。
- **移除再安裝之後，狀態列和 VS Code 工作不再自動維護。** `--all --uninstall` 把 `auto_statusline`、`auto_vscode_task`
  設成 false 寫進 `config.json`，畫面卻說 `none is created`；之後的 `install.py --all` 也從不改回來。現在移除時在
  `dispatch._switched_off_by_uninstall` 留記號，下一次安裝只打開移除關掉的那幾個（你自己設的 false 不動），
  `config.json` 沒有別的內容就刪掉。⚠ 0.75.1 以前的移除沒有記號，那些 false 要手動刪。
- 拿掉一則過時的警告（從 `cache/` 執行時說「路徑帶版本號，更新後狀態列會安靜失效」）：實際寫入的是不帶版本的啟動器。
- **`Tools/clean-dispatch-guard.ps1` 可以在 macOS 用。** 專案內 `.claude` / `.vscode` 改比對資料夾名稱（`*\.claude`
  樣式在 `/` 路徑上永遠不中）；hook 的備援 log 改從 `GetTempPath()` 找（macOS 沒有 `$env:TEMP`）；會列出並 bootout
  0.75 的 launchd 續跑工作，正在執行的保留。新檢查 `Tools/Debug/test_clean.py`（`test_all` 的 `cleaner`）；
  Windows 上只跑到「列計畫、回答 no」，因為確認那一步會動到真的工作排程器。
- **`Tools/ShowClaudeCodePricing.ps1` 可以在 macOS 用。** 設定目錄用 `$HOME`、路徑用 `/`、python 照 `hooks/run.sh`
  的方式找（python3、python、py，每個都先實際執行過）。
- README：VS Code 使用者設定檔在 Windows / macOS / Linux 的路徑；`watch-folder.ps1` 需要 PowerShell 7；
  `claude plugin install` 印的 `1 userConfig option not yet set` 是什麼；VS Code 已經開著時怎麼裝；移除第 1 步改正為
  使用者層級 `tasks.json`、跑一次就夠；「它不會替你刪的東西」加上啟動器和舊版本資料夾；`claude plugin uninstall`
  會刪掉你設過的外掛選項。cowork skill：`SendMessage` 透過 Remote Control 跨機器雙向可用，也叫得醒閒置的 session（各量一次）。
- 驗證：macOS `test_all` 23/23、Windows `test_all` 23/23；Windows 上 `install.py` 的各種 `--check` 組合對本機真實設定
  執行，相關檔案前後雜湊完全相同。⚠ Windows 上沒有跑真的（非 `--check`）移除：它呼叫 `resume.py --cancel`，會清掉
  狀態目錄裡每個 session 的續跑，而那台機器當時有一個在等的鬧鐘。

## 0.75.1

擁有者 2026-10-15：在 Windows 開發機上跑 0.74.2–0.75.0 之後的 `test_all`，並把 0.75.0 發布出去。

- Windows 上 `test_all` 21/22：唯一失敗的是 0.75.0 新增的 `test_resume_launchd`。它在 Windows 上模擬 macOS，而
  模擬的 launchd 路徑呼叫 `os.getuid()`，Windows 的 Python 沒有這個函式。正式執行時 Windows 只走 `schtasks`，
  碰不到那一行，所以壞的是測試，不是功能。
- 修正只在測試：沒有 `os.getuid` 時用固定的 `gui/501`（假的 launchctl 不看這個值）。`resume.py` 沒改，Mac 上的
  行為不變。修正後 Windows 22/22。

## 0.75.0

擁有者 2026-10-14：「兩個在 mac 上的問題也要修, 請維持同時支援 windows 與 mac 的方式」。

- **macOS 的續跑鬧鐘改用 launchd（以前是 `at`，在 Mac 上從來沒響過）。** macOS 預設沒有載入
  `com.apple.atrun`，`at` 排的工作永遠不會執行（2026-10-14 實測）。現在由 `scheduler_kind()` 在執行時判斷：
  Windows 用 `schtasks`（不變）、macOS 用 launchd、其他 POSIX 用 `at`（不變）。
- **每次上鬧鐘註冊一個使用者 launchd 工作**，label 是
  `com.dispatch-guard.resume.<目錄>.<session>.<觸發時間>.<隨機碼>`；plist 放在狀態資料夾
  `resume/launchd/`，**不放 `~/Library/LaunchAgents`**——那裡每上一次鬧鐘就跳一則「已加入背景項目」通知
  （擁有者選擇）。代價：登出或重開機會讓還沒響的鬧鐘消失，下一個 session 會說出「有鬧鐘沒響」。不需要 sudo。
- **實測決定的幾條規則**：job 在執行中被 `bootout` 會當場被砍（連自己也一樣），所以任何地方都不會卸載
  `launchctl list` 顯示正在執行的 job；label 重複時 launchd 拒絕、回傳碼跟「檔案不存在」一樣，所以 label
  帶隨機碼；觸發過的 job 會一直留著、明年同一天會再觸發，所以紀錄沒記載的觸發一律直接結束
  （`RUN-STALE`），session 開始時依前綴清掉過期的 job（還沒到期的絕不清）；先寫紀錄再註冊。
- **`--cancel`** 在 Mac 上也會清掉這個目錄裡沒在執行的 job（解除安裝不留東西）；帶 `--session` 只清那個
  session 的。`--status` 讀 launchd 自己的狀態；`install.py --status` 也會列出 Mac 上的 job。
- **ADR** `Memory/tasks/20261014-225156-mac-resume-and-tests/ADR.md`：第一輪 REJECT（先註冊後寫紀錄的競爭、
  label 會撞名），修正後第二輪 ACCEPT WITH NON-BLOCKING FINDINGS。
- **測試**：新增 `test_resume_launchd.py`（假的 launchctl，10 個案例，7 個突變全部被抓到）；`test_all` 的
  「沒有留下排程」檢查在 Mac 上改問 launchd。Mac 上 `test_all` 22/22（之前 17/20）。Windows 沒有從 Mac 重跑。
- **端對端（真的 launchd，拋棄式狀態資料夾）**：鬧鐘準時觸發、在 job 裡讀鑰匙圈抓到用量、STOP 時在 job 裡
  重新註冊新 job（rc 0）、在 job 裡取消自己不會被砍、`--cancel` 後什麼都不留。
- `.gitignore` 加上 `.DS_Store`、`Thumbs.db`、`desktop.ini`。

## 0.74.2

擁有者 2026-10-14：「讓這個 plugin 同時支援 windows 與 mac，並且要能自動判斷」——在 Mac 上 Claude Usage Watcher
一個數字都沒有出現過。

- **原因：** `usage.py` 只讀 `~/.claude/.credentials.json` 和 `$ANTHROPIC_TOKEN`。Windows 上 Claude Code 把憑證存在那個
  檔案裡；macOS 上那個檔案不存在，憑證在鑰匙圈的 `Claude Code-credentials` 項目裡。所以 Mac 上每一次抓取都是
  `no OAuth token`，watcher 從來沒有數字。
- **修正：** 新的 `_read_credentials()` 依實際存在的東西自動判斷：先讀檔案（Windows、Linux 行為不變）；讀不到而且是
  macOS，就用 `security find-generic-password` 讀鑰匙圈。只讀、不寫、不 refresh，`$ANTHROPIC_TOKEN` 照舊優先。
  取 token 和取組織 ID（`_account_ids`）兩處都改用它。實測 2026-10-14：登入使用者讀鑰匙圈不會跳出授權視窗，
  內容和檔案是同一份 JSON；改完後在 Mac 上真的抓到一次用量。
- **測試：** `usage.py --selftest` 新增各平台 × 有無檔案 × 鑰匙圈失敗／內容錯誤 × `$ANTHROPIC_TOKEN` 的案例，假的
  `security`，不碰真的鑰匙圈。突變檢查：拿掉 macOS 分支就失敗。
- **`.gitattributes`：** 加上 `* text=auto`（不論各機器的 `core.autocrlf`，換行都由 repo 決定）、`*.bat` 用 CRLF、
  `*.png`／`*.exe` 為二進位，並修正兩個存成 CRLF 的 `.cmd`。以三種設定 clone 驗證：Windows autocrlf=true、
  autocrlf=false、macOS 都是乾淨的 `git status`。
- ⚠ **Mac 上 `test_all` 是 13/20，改之前也是 13/20、失敗的是同樣七項**——那七項在 macOS 上本來就不過，不是這一版造成的。

## 0.74.1

擁有者 2026-10-12：「麻煩請你修」——0.74.0 時發現，跑全套測試會用擁有者的真實憑證打用量 API。

- **原因：** `test_net_zone` 有 5 個案例在同一個行程裡跑真的 gate，而 gate 在快取過期時會另開一個 `usage.py
  --fetch-now` 背景行程去更新用量；那是全新的行程，測試裡的替換管不到它。實測每跑一次打 3 次 API，其中一次
  收到真的 HTTP 429。
- **修正：** `test_net_zone` 開頭把 `dispatch_gate.keep_clock_running` 換成假的，跟 `test_guards` 原本的做法一樣。
- **以後不會再發生：** `test_all` 新增一項事後檢查「no real fetch」：gate 每次另開更新行程前都會寫 `clock.spawn`，
  跑完全套後 scratch 底下只要有一個，就失敗並列出是哪個案例。先只加檢查時它失敗並點名那 5 個資料夾，修正後
  通過（21/21）。

## 0.74.0

擁有者 2026-10-12：「請你修改在叫醒前先真的打一次 API 取得用量」。

- **續跑鬧鐘響起後、決定叫不叫醒之前，先真的打一次用量 API**（`resume.py` `do_run`）。以前只讀
  `token_usage.json` 快取：重置前不久抓的快取按時間看還算新、內容卻是重置前的，判斷只能靠「重置時間已過」的推算。
  現在用 `usage.ensure_fresh(sdir, cfg, force=True)`：`force` 只跳過「快取還新就不打」那道檢查，防止多個行程
  同時打、以及失敗後退避的 `_claim_attempt` 照舊，不會為了這個撞限流。
- **失敗就照快取判斷，並說明：** log 寫 `RUN-FETCHED`、`RUN-FETCH-FAILED <原因>` 或 `RUN-FETCH-SKIPPED`
  （別的行程正在打或正在退避）。打到的數字若仍是 STOP，照舊延後重試、不叫醒。
- 測試：`test_net_zone` 新案例——快取說已重置、即時讀數說 99% 到三小時後 → 延後不叫醒；API 失敗 → 照快取叫醒並
  記錄原因；突變檢查（拿掉這次呼叫，就會在 STOP 時把視窗叫醒）。整支測試開頭把 `usage.fetch` 換成假的，
  測試絕不打真的網路。

## 0.73.1

0.73.0 發布時，旁觀的那次遷移還在等擁有者裁示一次真正的 push；之後的經過補進 skill。

- 擁有者 2026-10-12 回「b」：新機照 repo 自己的規範寫一筆換機記錄、篩檢後 commit 並真正 push 成功；舊機獨立重量後
  無條件結案，新機把專案資料夾歸檔。`cross-machine.md` 1.10 原本寫「歸檔這一步還沒做過」，改成實際量到的做法：
  雙方都貼 CLOSED 才搬、搬前查連結、搬後逐檔比雜湊、舊路徑消失、歸檔看板仍帶 `append-only` 標頭、另一方再量一次、
  沒有擁有者同意不刪 `archive/`。`owner-and-reporting.md` 2.16 補上結局：擁有者選了專案本來就要的那個 commit，
  push 補上缺口，雙方才結案。
- 觀察紀錄補到 E32 並結束（任務資料夾 `Memory/tasks/20261011-161039-observe-workstation-migration/`）。

## 0.73.0

擁有者 2026-10-11：「本機 Migration-New session 即將開始與舊機進行專案遷移，請你旁觀他們的過程，並記錄下 repo
遷移的注意事項、跨機合作的情況，將他們遇到的問題或決定的做法記錄下來，更新本專案的 coworkskill」

旁觀了一次實際的兩機專案遷移（新機一個 session、舊機一個 session，經共用資料夾協作），從開專案到傳輸完成，
逐筆記錄在任務資料夾的 `OBSERVATIONS.md`（約 70 筆），再寫成通用規則（不提任何專案、機器、帳號）。

- **`cross-machine.md` 溝通管道**：每次 session 開始重新量測自己在管道上的帳號（帳號會悄悄換掉，舊檔全部
  寫不進去且不報錯）；本機路徑和網路路徑的權限不同；追加前比對讀到的長度；同機 `notify_when_idle` 對已閒置的
  同伴會立刻觸發（重訂會空轉）；延遲步驟要排成背景工作才會叫醒你；共用消失時監看回報「沒變化」、連線被關時
  監看什麼都看不到；新增 1.9（管道改名或改指後，先用內容確認是管道再寫）、1.10（一個管道重複用於多個工作）。
- **`cross-machine.md` repository 遷移（新增 3.9–3.15）**：clone 帶不走什麼（notes、hooks、`info/exclude`、
  程式需要的空目錄）與能進 repo 的就進 repo（三類）；`.gitignore` 的兩個陷阱與換行；遠端存取先量再產生金鑰
  （forge 金鑰綁帳號、`[host]:port`、Windows 管理員金鑰檔、經 ssh 的引號）；驗收＝舊機每一項遠端操作都在
  新機做過；由對方驗證、等待時在自己機器上預演；agent 記憶搬到新資料夾名；傳輸每一站驗雜湊、小心刪暫存、
  發現的憑證先追查曝光；傳輸加密要逐條連線證明。
- **`cross-machine.md` 量測工具**：掃描找到自己的報告（同一個下午三次）、寫入測試建立了自己要測的檔、沒測過
  的遮罩印出機密、位元組偏移當字元偏移；PowerShell 單一項目 pipeline 的 `[0]` 陷阱。
- **`owner-and-reporting.md`**：請擁有者決定時先講目標、哪些不用決定、為什麼是他的、各選項的結果、一個字的
  回覆（同樣的問題問了五次三小時沒回，改寫後一分鐘回）；依轉達的裁示行動的唯一例外與條件（1.3 (b) 同步修改）；
  新增 2.15（撤回已過時的請求）、2.16（「完成」的定義不是 agent 能豁免的）。
- **`coordination.md` 3.19**（條目交錯時說明並只貼差異）、**`verification.md`**（寫成「大約」的關卡什麼都擋
  不住）。
- **SKILL.md**：第 13 條補「每次 session 開始再證明一次」；失效形狀表加 8 列（49 列，中文副本同步）。README
  原本寫的「31 列」早已過時，改成 49。
- **審查**：派一個審查子代理從反方檢查這批修改：ACCEPT WITH FIXES，11 條必修全改（含一條實測推翻的 PowerShell
  說法、兩處和既有規則方向相反的寫法、幾個時間與次數不符紀錄的句子），17 條建議修大多採用。
  ⚠ 擁有者需決定：使用者層級的 PowerShell 規則（沒有 7 就拒絕）沒有遠端主機的例外；遷移中舊機回報 production
  伺服器（不是新機或舊機——兩台都有 PowerShell 7）是 Windows PowerShell 5.1 且「no pwsh」，但沒寫怎麼量的，
  UNCONFIRMED。skill 目前寫「印出版本、照那個版本寫、在報告說明」。

## 0.72.2

擁有者 2026-10-11：提示請加入顯示目前這個 session 的 name（「現在這個 session 的 name 是 oooo-xx」，用英文）。

- **cowork 的 `/rename` 提示最後多一句：** `This session's name right now is <名字>.` 名字從 Claude Code 自己的
  session 登記檔讀：`<CLAUDE_CONFIG_DIR 或 ~/.claude>/sessions/<pid>.json`，取 `sessionId` 等於這次呼叫的那一筆
  （同一個 id 有好幾筆時取 `updatedAt` 最新的）。只讀 `*.json`、只用四個欄位，旁邊的 `*.key` 從不打開，檔案
  內容不寫進 log。
- **根據（實測，Claude Code 2.1.296）：** 這台機器上每份登記檔的 `name` 都和 ListAgents 顯示的名字一致（本
  session 當下是 `dispatch-guard-09`，四天前還是 `-b6`）；改過名的是 `nameSource: "user"`，沒改過的是 `derived`。
- **讀不到就說讀不到：** 這是沒有文件的內部格式，找不到檔案、格式變了、沒有這個 session 的紀錄，提示都照樣顯示，
  最後一句改成 `This session's current name could not be read.`，不猜。
- test_guards：假的登記檔（本 session 的現行紀錄、同 id 的舊紀錄、別的 session、壞掉的檔案），只顯示最新那筆；
  沒有登記檔時顯示讀不到；突變檢查（拿掉查詢函式，名字必須消失）。

## 0.72.1

擁有者 2026-10-11：「請在 cowork skill 啟動時提示使用者可以用 /rename ooooooo-xx 變更 session 代號方便呼叫」，
佔位符要寫對。

- **cowork 被叫到時，畫面上那行 `⭐ cowork ACTIVE` 後面接一句提示：** `/rename <project>-<role>`（英文字母、
  數字、連字號，不能有空格），讓 session 有一個自己取、同伴能拿來傳訊息的名字，取代預設的 `<project>-<xx>`。
  同一行顯示，另外兩支 skill 的那行不變。`/rename` 只有人能下，所以提示是給人看的。
- **佔位符的根據（這台機器的逐字稿實測）：** 預設名字是「專案資料夾名轉小寫、非英數字換成 `-`」加兩位十六進位
  （例如 `dispatch-guard-b6`；資料夾名裡的點也換成 `-`），後兩碼在 session 睡著期間會換；`/rename` 寫入
  `agent-name`，20 秒內 session 名稱就是新名字；改成一個含空格的名字之後，名稱退回預設的 `<project>-<xx>`。
- test_guards：cowork 的那行（兩種寫法）有提示、另外兩支沒有、全在一行；selftest 釘住完整字串。
- **沒量到的：** 自己取的名字在 session 重開（resume）之後是否還在。

## 0.72.0

擁有者 2026-10-07（經 aiintroduction-95 轉來，原話在它的逐字稿裡核對過）：「plugin 的 hook 是固定的，
會檢查是否有安裝，有安裝就指定專案，沒安裝就跳過」—— 讓 claude-mem 的記憶搜尋自動限定在目前的專案。

- **新開關 `guard_claude_mem_project`（預設開）。** claude-mem 的 `search`、或用 `query` 搜尋的 `timeline`
  沒帶 `project` 時，PreToolUse 用 claude-mem 自己為這個 session 記的專案名補上（唯讀 `mode=ro` 打開它的
  資料庫，以 session id 查 `sdk_sessions`），用 `updatedInput` 交回、**不帶**權限決定。資料庫位置照 claude-mem
  自己的規則找：環境變數 `CLAUDE_MEM_DATA_DIR`、它設定檔裡的同名鍵、否則 `~/.claude-mem`；設定檔只讀那一個鍵，
  從不寫進 log。
- **沒裝 claude-mem 就什麼都不做：** 規則只認 `mcp__plugin_claude-mem_…__search` / `__timeline`（或名為
  `claude-mem` 的 server），不比對就不讀任何東西。
- **保留與放行：** 呼叫自己帶的 `project` 保留；`"*"` 拿掉，變成不限專案 —— 任何 claude-mem 工具都拿掉，因為
  `*` 是 gate 自己教的寫法，claude-mem 會拿它當字面專案名、什麼都查不到；帶 anchor 的 `timeline` 和帶 `projects`
  的呼叫不補專案（anchor 本身也會被專案過濾，跨專案的 anchor 會查不到）。第一次補專案時告訴 agent 這兩種
  寫法，每個 session、每個子代理一次。不確定（沒資料庫、沒紀錄、表結構變了）就不碰，log 寫
  `CLAUDE-MEM-PROJECT-UNKNOWN`。PostToolUse 對照實際送出的輸入，寫 `CLAUDE-MEM-SCOPE-APPLIED` / `-DROPPED`。
- **權限提示實測不變：** 三個探針（SDK host）—— manual 模式下，不帶決定的 `updatedInput` 仍跳權限請求，請求裡就是
  改過的輸入；bypassPermissions 本來就不問，輸入一樣被改；`allow` 會跳過 manual 的提示（等於放寬權限，所以不用）。巢狀 session 載入 repo 版本、對真的 claude-mem
  搜尋一次：請求顯示 `"project": "dispatch-guard"`，log 依序是 `CLAUDE-MEM-SCOPED` 與
  `CLAUDE-MEM-SCOPE-APPLIED expected='dispatch-guard' ran='dispatch-guard'`；下面 refuter 的兩項修正之後重跑一次，結果相同。
- ADR 兩輪審查（第一輪 REJECT、兩個阻擋項修正後，第二輪 ACCEPT WITH NON-BLOCKING）。程式完成後另派 refuter
  攻擊 diff，找到兩個必修：教給 agent 的 `*` 會原封不動流進 anchor 的 `timeline` 和 `get_observations`（已改成
  任何 claude-mem 工具都拿掉）；以及 WAL 資料庫旁沒有 `-wal`/`-shm` 時，`mode=ro` 打開仍會建立這兩個檔案
  （實測；已改成那種情況加 `immutable=1`，什麼都不建立）。test_guards 新案例涵蓋補專案、提示一次、空字串、保留、
  `*`（含 anchor、`projects`、`get_observations`）、沒紀錄、別的工具、沒資料庫、APPLIED/DROPPED 與狀態檔清除、
  收尾提醒同框、關閉開關、每次輸出都不帶權限決定、claude-mem 資料夾前後完全相同；五種突變都被抓到。紀錄在
  `Memory/tasks/20261007-081315-claude-mem-search-project-scope/`。
- **沒做到的**（`PROTOCOL.md` §4）：依賴 claude-mem 的內部表結構；claude-mem 沒紀錄的 session（擁有者機器上近期
  約 3%）、server 模式、Bash 跑的搜尋都不會被限定；agent 自己寫錯的專案名照樣保留；互動介面的權限框沒有量測。

## 0.71.0

擁有者 2026-10-07：「更新過後開 session，一開始的時候還是會顯示 ⭐ unattended-work ACTIVE，但應該已經改成
不強制在開始時載入，改為關鍵詞呼叫」，以及「希望三個 skill 都在被呼叫的時候顯示 ⭐ {skill name} ACTIVE」。

- **診斷：不是 hook。** 追了 dev-workstation 那個 session 的逐字稿：它跑的是 0.70 以後的 hook，開場提醒
  沒有發出（`announce_unattended_work` 已關）；自提醒關掉以來的兩次 ACTIVE 行，前面**都沒有任何 Skill 呼叫**，
  是模型自己印的。推它的有三樣，量不出是哪一樣：擁有者的 `~/.claude/CLAUDE.md` 要求「超過幾步的任務前先叫
  unattended-work」並且「開場沒看到確認行就去讀 SKILL.md 照做」；skill 自己的描述寫「任何超過幾步的任務一開始
  就用」；以及那個恢復的長對話之前已經印過很多次。
- **三支 skill 被叫到時，hook 在畫面上顯示 `⭐ <skill> ACTIVE — dispatch-guard saw the skill invoked`。**
  在 PostToolUse 的 `Skill` 分支、記錄完呼叫之後發出；只認這個外掛的三支（裸名或 `dispatch-guard:` 前綴），
  別的外掛同名的 skill 不算。它證明的是「呼叫發生了」；`unattended-work` 要 agent 自己印的那行是 agent 的說法，
  兩行意思不同。test_guards 新案例：三支兩種寫法都顯示、其他 skill 不顯示、仍有記錄，並做突變檢查（拿掉通知
  函式，畫面訊息必須消失）。
- **`unattended-work` 的描述改成只看關鍵詞：** 無人職守、無人值守、無人模式、自動模式、做完再叫我、unattended，
  或直接指名；拿掉「任何超過幾步的任務一開始就用」，「審查波之前、停下來之前再用一次」限定在已宣告的 run。
  §19 那段「開場沒有 ACTIVE 行就是沒載入、印出的那行就是檢查」改寫成兩行 ACTIVE 各代表什麼（中文副本同步）。
  cowork「怎麼用」第 4 點同樣改成看關鍵詞（中英）。README 的 unattended-work 流程圖觸發節點、三張圖的載入框、
  以及「叫過 vs 照做了」那段同步更新；六張重新渲染通過。
- **沒改的：** 開場提醒 `announce_unattended_work` 的預設仍是開（「沒設定就當開」是記錄過的判斷，擁有者的機器
  已經關掉）。新描述的觸發效果沒有量測：在這台機器上，擁有者的 CLAUDE.md 也會載入到巢狀 session，
  在那兩行改掉之前量不出描述本身的效果。

## 0.70.5

擁有者 2026-10-06：「沒修正的項目請修正」—— 0.70.4 報告裡「沒做的」三項。

- **README 的流程圖現在由 `test_all.py` 檢查**（新檢查 `Tools/Debug/test_readme_charts.py`）：中英兩半各有
  三張、每張對應一個 skill；每個節點都有連線、id 不是保留字也不以 o/x 開頭；紅框剛好就是標籤點名 hook 或 gate
  的那些框；中英每一對的節點、連線與紅框完全一致。它先植入三個缺陷（刪掉一條英文連線、拿掉紅框裡的 hook、
  用保留字當 id），三個都要被抓到才檢查真的 README。它不渲染圖、也判斷不了標籤寫得對不對。
- **README 不再寫死 test_all 有幾項檢查。** 「跑完十一項檢查」實際是 20 項；改成「跑完全部檢查（清單是那支
  檔案裡的 `CHECKS`）」，數字不寫就不會過期。`test_all.py` 自己的 docstring 寫「七個指令」，同樣改掉。
- **PROTOCOL.md §3 補上兩件 gate 有做、表上沒寫的事：** 越過 soft 門檻（PACE、STOP、以及重置前放寬的兩段）
  沒有當前的 HANDOFF.md 就拒絕派工（`require_handoff_past_soft`）；以及 NET 區（STOP 在重置前放寬成 GO）
  自己的工作照做、但拒絕派子代理。README 流程圖上這兩個紅框，現在在 §3 都有對應的列。

## 0.70.4

- **流程圖的紅框改成一條可以檢查的規則。** 0.70.3 依審查意見把幾個「部分由 hook 檢查」的框也塗紅，例如
  「每份提示詞要自己站得住」—— 但 hook 只會在唯讀型別被要求建檔時提醒，其餘都是 agent 自律，紅框因此言過其實。
  現在：紅框裡一定有一句點名 hook 或 gate 的話，那一句就是 hook 會拒絕、提醒或自動完成的事；框裡其餘的字和
  白框都是 skill 的做法。紅框集合由標籤反推，比對腳本也獨立檢查這條規則（套用前先確認它會失敗）。圖例同步改寫。
  六張重新渲染通過。

## 0.70.3

擁有者 2026-10-06：「請在 README.md 中三個 skill 的段落各自加上該 Skill 的運作流程圖，用 mermaid skill」。

- **README 裡三個 skill 各有一張運作流程圖（mermaid），中英兩半各一份。** `dispatch-protocol` 在
  「規則本身只有一份活的」那段後面，`unattended-work` 與 `cowork` 在各自章節的開場段落後面。紅框是 hook
  會檢查的步驟（拒絕、提醒或自動執行），其餘靠 agent 自己遵守；標籤用 skill 的章節號（§N、第 N 條）指回
  原文，不重述規則。只改文件，程式行為不變。
- 驗證：六張都用 mermaid 11.17.2 實際解析並渲染，另加一個故意壞掉的對照區塊確認解析器會報錯；中英每一對的
  節點、連線與紅框由腳本機械比對一致（這支比對腳本也做過突變測試）。一個子代理逐格對照 SKILL.md 與
  PROTOCOL.md §3：0 處錯誤、1 處言過其實、9 處誤導、7 處遺漏，全部修掉（最要緊的一處：NET 區不是「結束這一
  輪」，只是不派子代理）。節點 id 依 mermaid skill 的規範改成有語意的名稱。紀錄在
  `Memory/tasks/20261006-133755-readme-skill-diagrams/`。

## 0.70.2

- **gate 的 `unattended_words` 預設值補上「無人模式」「自動模式」**，跟上擁有者在 3c0f0bb 加進
  `unattended-work` skill 觸發詞的兩個詞。兩份清單必須一致：說「無人模式」會載入 skill 卻不寫宣告標記的話，
  超價派工照樣跳框。test_guards 的 frontmatter 檢查確保 gate 的清單是 skill 描述的子集；selftest 加兩句。

## 0.70.1

擁有者 2026-10-06：「請把 SessionStart 那個『請載入 unattended-work』的提醒關掉」。

- **`announce_unattended_work` 只管開場提醒，不再連帶關掉別的。** 0.70.0 以前這個開關設 false 時，
  派工前的 nag（`guard_unattended_first`）跟著靜音、`require_unattended_work` 也被拿掉 —— 當時的解讀是
  「不要提醒」等於「不要這支 skill」。0.70 之後「要不要這支 skill」由擁有者的觸發詞決定，所以把提醒關掉
  不能順手把觸發詞的效果也關掉：現在宣告過無人職守的 run 照樣在第一次派工前被要求載入，硬閘門照常。
  test_guards 兩個反過來斷言的 case 改成斷言「開關關了仍然會問」。本機已用
  `claude plugin configure --values-stdin` 把這個選項設成 false。

## 0.70.0

擁有者 2026-10-06：「有沒有辦法將這個 plug-in 規範的的"價格上限拒絕"改為: 停下來要求使用者確認?」→
「同意，無人模式要可以繼續執行而不會整輪停下來，如果使用者明確指定模型種類應該也可以直接放行對嗎?」→
執行中：「修改 gate 機制不要強制每個 session 在首次派工前載入 unattended-work，改用觸發詞」。
ADR、探針與兩輪審查在 `Memory/tasks/20261006-105702-over-price-ask/`。

- **超過 `max_model_price` 的派工：有人在就問，沒人在就拒絕，擁有者寫了核准就放行。** 新設定
  `over_price`（預設 `auto`）：hook 回 `permissionDecision: "ask"`，在檢查鏈的「最後」發出（前面每一關照跑，
  規範區塊跟著 `updatedInput` 走），只在有人能回答時 —— session 不是 headless、而且擁有者沒有宣告無人職守；
  否則照舊拒絕。`ask` 忽略宣告；`deny` 是 0.70 以前的行為。gate 定不了價的模型一律拒絕、不問。
  實測（`PROBES.md`，Claude Code 2.1.278，十一次巢狀執行）：hook 的 ask 在沒人能回答的地方（列印模式、任何權限
  模式、子代理內）都被 harness 拒絕、從不自動放行；有 host 能回答時會跳出帶理由的請求，**bypassPermissions 也
  一樣**；按允許後工具用 `updatedInput` 執行。互動式 UI 的對話框本身沒量到（沒辦法從這裡按），第一次真實使用就是
  測試（ADR R1）。
- **「沒人看著」的訊號是擁有者自己的話，不是 skill 有沒有載入。** prompt 含 無人職守／無人值守／做完再叫我／
  `unattended`（整個字、後面不接 `-work`、`.py` 之類）就寫下 session 標記 `unattended-declared`（log
  `UNATTENDED-DECLARED word=…`），並在那一句的 hook 輸出裡請模型載入 `unattended-work`。設定鍵
  `unattended_words`。ADR 第一輪的阻斷發現：gate 自己的首次派工 nag 讓 14 天內 26 個有派工的 session 裡 25 個都
  載入了那支 skill，「載入了」不可能代表「沒人在」。
- **`guard_unattended_first` 只在擁有者宣告過的 run 才問**（擁有者執行中的指示）。沒宣告的 session 不擋也不唸
  （log `CMD-ALLOW(guard_unattended_first no declaration)`）。`require_unattended_work`（選用的硬閘門）與
  SessionStart 提醒不變。
- **`MODEL-APPROVED`：** 任務資料夾裡的核准檔，和 `PARALLEL-APPROVED` 同一形狀（這個 session 內、`approval_ttl_min`
  到期、限該資料夾、每次使用一行 `MODEL-APPROVAL-USED … says=…`）。形式 `model fable`／`MODEL=fable`／
  `模型 fable`；名稱先定價再當上限，所以核准 fable 也涵蓋 agent 退而求其次的 opus；定不了價的名稱（`mythos`、
  打錯字）記 `MODEL-APPROVAL-UNKNOWN` 後忽略，絕不變成所有模型的通行證（ADR 第二輪的阻斷發現）。沒辦法為一個
  全新的 headless run 預先放好（必須比 session 新）。
- **槽位：** 被拒絕、被中斷、被 harness 自動拒絕的 ask 不會觸發任何 Post 事件（實測 P7），所以它的槽位標記
  `asked`，由下一次主層派工（payload 沒有 `agent_id`）在 10 秒窗口之後釋放（`RELEASE(ask unresolved) id=…
  age=…s`）；同一則訊息裡的第二個派工在窗口內照舊被拒。PostToolUse 找不到槽位時現在會記
  `RELEASE-MISS(returned, no slot held) id=…`，這是窗口判斷錯的證據（ADR R2）。
- 文件：PROTOCOL.md §2／§3／§4、README、dispatch-protocol skill（中英）、config.example.json、注入區塊第 7 條、
  開場的模型那一行。測試：gate selftest 新增五組；test_guards 的 `case_model_price_limit` 改成走完整條鏈
  （ask／宣告→拒絕／ask 忽略宣告／deny／突變：拿掉標記 ask 就回來／headless→拒絕／核准檔→放行、$15 仍問、
  打錯字忽略）、`case_unattended_first` 改成先宣告；test_slot_lifecycle 透過真實 hook 程序走 ask→同訊息拒絕→
  釋放→放行。
- 審查：ADR 兩輪（第一輪 REJECT：skill 載入訊號失真；第二輪 REJECT：核准檔名稱 fail open、前言理由寫錯），
  兩輪的阻斷都已吸收；修正後再送一個子代理反駁 diff，它實測抓到一個 fail open：cp950／UTF-16 的核准檔讓
  `UnicodeDecodeError` 把 hook 整個弄掉、什麼都不印、派工沒帶規範區塊也沒佔槽位 —— 現在接住、記
  `MODEL-APPROVAL-UNREADABLE`、視同沒有檔案（`PARALLEL-APPROVED` 同一處讀檔一併補上）；另外
  `unattended.py` 這種檔名曾被當成宣告、一個測試是空測、log 名稱分成 `ASK-ELIGIBLE`／`ASK-EMITTED`。

## 0.69.4

擁有者 2026-10-06：「請你幫我檢查本專案發布出去的工具，其中的 skill、提示詞等是否有重複、矛盾、語意不清之類的
問題」，接著「請你修，開始修之前請派一個 Fable 5.1 幫你再看一次，確認後再修」。

- **只改文字，程式行為不變。** 審查找出六處「文件比程式碼舊」的句子；一個 Fable 5.1 子代理逐項對程式碼反駁後
  全部確認（並修正兩處：`require_handoff_past_soft` 是 0.35.0 不是 0.68.0；uninstall 的「Task only」要三道指令），
  修完再送第二個子代理反駁修正本身（任務資料夾 `Memory/tasks/20261006-092201-stale-skill-text/`）。
- **`dispatch-protocol`：HANDOFF.md 從 PACE 起就要在硬碟上，不是 STOP 才寫。** 舊句子「交接、寫 HANDOFF.md、
  預約續跑只由 STOP 觸發」是 0.35.0 之前的規則；gate 從 0.35.0 起在 PACE／STOP（0.68.0 起含放寬區）沒有當前的
  HANDOFF.md 就拒絕派工。PACE 的定義同時講清 hook 印的 `no new batch` 裡「batch」是什麼（新的一波或新的重工作，
  循序的也算）、「手上的」是什麼（已在跑的，或 PACE 那一行出現前就已落地的那一波剩下的提示詞），以及「交接」不包括
  gate 在 PACE 回合結束時自己上的鬧鐘。第 6 條拒絕的「見上面那張表」改成「見上面的模型段落」（表早就拿掉了）。
  中文副本同步這幾句。
- **`PROTOCOL.md`：** HANDOFF.md 那一列不再說續跑是「全新的 `claude -p`、新 session id」（0.69.0 起鬧鐘叫醒原視窗，
  只有 `resume_headless: 1` 且沒視窗才是）；價格表那一列不再引用已不存在的「skill 四列對 `model_price()`」檢查
  （現在是 `case_skill_price_table`：skill 裡不得有價格字面值）。
- **`/dispatch-guard:install` 與 `/dispatch-guard:uninstall`：** 不再說會把 `.vscode/tasks.json` 寫進本專案 ——
  `--all` 寫的是 VS Code 使用者層級的 `tasks.json`（README 早已這樣寫）。uninstall 的「Task only」原本只跑
  `--vscode-task --remove`，那只移除舊版留下的專案內副本、使用者層級的 task 還在，而且 `auto_vscode_task` 沒關的話
  hook 下個 session 會把它寫回來；現在是三道指令：`--disable-auto-task`、`--vscode-user-task --remove`、
  `--vscode-task --remove`。`install.py` 的 docstring、用法說明與 `--uninstall` 的輸出同步。
- **`hooks/unattended.py`：** 給人看的那一行改成「含有 `unattended-work ACTIVE` 的一行」—— skill 印的那一行開頭是 ⭐，
  「以…開頭」不成立。`hooks/resume.py` 的 handoff 警告改成「無頭續跑才是新 session」。
- **沒做的：** 審查第二、三節（跨檔重複、可精簡處、三份中文副本整體落後英文）未動，等擁有者裁定。

## 0.69.3

擁有者 2026-10-06：「就算眼前只有一個 session 也要啟動的原因 cowork 的情境可能是與另一台工作站協作，不一定是同一台工作站上同一個專案
的多個 session，所以使用者在有必要的時候進行呼叫就要帶出來」。

- **`cowork` 的 description 寫出原因：** 「即使眼前只有一個 session」後面補上「協作的另一方可能在另一台工作站、從這裡看不到」——
  只寫規則不寫原因，模型可能自己判斷「這裡只有我一個」而跳過。為了留在 1024 字元內，拿掉最後一句「有兩條規則由 hook 強制」
  （skill 內文的「What the hook enforces」一節原本就寫了）。1008 字元。README 兩種語言同步。

## 0.69.2

擁有者 2026-10-06：「cowork 幫我加入 session 自己叫的詞，只要看到 cowork、Teamwork、Cooperate、Collaborate、分工合作 就自己叫」、
「unattended-work 幫我加入 session 自己叫的詞: 無人職守、unattended、做完再叫我」。

- **`cowork` 的 description 加上觸發字：** 請求裡出現 cowork、teamwork、cooperate、collaborate 或「分工合作」（不分大小寫與詞形）就載入，
  即使眼前只有一個 session。原本那句「看情境，絕不看字眼」改成「這幾個字之外，看情境，不看字眼」—— 否則兩句互相矛盾。
- **`unattended-work` 的 description 加上觸發字：** unattended、「無人職守」、「無人值守」（常見寫法，一併加上）、「做完再叫我」。
- README 的「什麼時候該載入它」兩種語言同步。description 長度：cowork 1005 字元（上限 1024）、unattended-work 483；frontmatter 檢查通過。

## 0.69.1

擁有者 2026-10-05，看著一場進行中的兩台機器遷移：「兩方一開始都沒有監控子路徑，導致雙方都在各自的子路徑寫資訊給對方，但對方都沒看到」。

- **`watch-folder.ps1` 改看整棵樹。** 0.69.0 以前只列最上層資料夾，偏偏 skill 自己規定報到檔放在 `checkin/` —— 它根本看不到任何報到。
  實測：一方把通道建在子資料夾、只看那裡；另一方建在共用資料夾根目錄、只看根目錄；雙方都在幾分鐘內回了話，卻有十二分鐘誰也沒看到誰，
  其中一方還跟擁有者說「對方還沒回」。任何 `.claude` 資料夾一律略過（在通道裡啟動的 session 每次呼叫工具都會寫 log 進去）；`-Ignore`
  的項目現在是相對路徑或資料夾，不分大小寫、`/` 或 `\` 都行（原本只寫根目錄檔名的用法照舊）；第一行印出版本、「(whole tree)」與檔案數；
  列舉錯誤照印，不吞掉。
- **cowork，找通道：** 建板子前先（整棵樹）找有沒有現成的；建在根目錄、監看根目錄；出現兩塊板子時，離根目錄近的那塊勝出，另一方也要收回
  它留下的指路檔（`cross-machine.md` 1.3、`coordination.md` 3.9）。「讀板子」改成遞迴列出整個通道資料夾（1.1、1.5、`coordination.md`
  3.14）。目的端的 session 改在中立資料夾啟動，不在通道裡（2.3c —— 這行原本建議在通道裡）。新增失敗型態：「通道分裂」。
- **內容沒變的報到檔不要重寫。** `checkin/` 現在會被監看，「每次醒來都重寫報到檔」會讓每次重寫叫醒每個同伴、同伴重寫又叫醒你。
  `coordination.md` 2.8、規則 2、hook 的喚醒提醒與鬧鐘的喚醒提示都改成：先核對，有欄位變了才重寫。⚠ 這縮小了
  ADR 20261001-085000 D8 的範圍，沒有經過 ADR 審查 —— 已在該 ADR 記為 Addendum B。
- **監看工具，經過實際執行的反駁之後：** 磁碟根目錄（`W:\`）被修剪成 `W:` —— 那是 W: 上的**目前目錄** —— 於是無聲地看錯地方
  （第一版草稿的回歸；改用 `GetRelativePath`、不再修剪）；某一輪列不出來的子資料夾，會被報成裡面的檔案被刪了（改成只略過那一輪的
  那個資料夾 —— 實測「整輪跳過」會漏掉真正的變動）；中文檔名變亂碼（改 UTF-8 輸出）；`./x`、`.\x`、`x//y` 與資料夾底下的絕對路徑
  印成「已忽略」卻什麼都沒擋（已正規化）；列不出來的根目錄會盲跑 55 分鐘（改成 exit 2；**空的**根目錄照常啟動）。
- **cowork，來自這次工作其餘的錯誤**（共整理 24 項；擁有者：「整理過程中發生的錯誤」）：時間戳由附加的那條指令產生，因為「承諾讀時鐘」
  失守兩次（1.7）；搬過來的金鑰會繼承資料夾權限（2.1）；物件是自己的，「讀不到」不等於「要提權」（2.5）；停用的排程仍會顯示下次執行
  時間（3.4）；每一筆都要分類，不能只看 `head -60`，大小也不是分類（3.5）；舊路徑的每一種寫法、用中括號樣式、補掃後來加進清單的檔
  （3.6）；新增 3.8「來源要刪之前」—— 整棵重新盤點、看樹外的東西、確認它不是 junction；新增 4.5「工具用錯一點點，數字卻很可信」——
  對照要走同一條指令；觀察者自己的工具也會騙人（`coordination.md` 3.18）；append-only 板子絕不快照進會 commit 的目錄。新增失敗型態：
  「對照另起爐灶」、「抽樣定生死」、「透過連結刪到目標」。
- 測試：新增 `Tools/Debug/test_watch_folder.py`（已加入 `test_all`），`-Folder` 結尾帶分隔符號實際跑監看工具 —— `.claude`、以 `./OWN.md`
  與換了大小寫和反斜線寫法忽略的自己的檔、換了大小寫寫法的被排除資料夾都不能叫醒它；兩層深的**隱藏**檔一定要叫醒、並寫出檔名。八個突變
  全數抓到；反駁者的磁碟根、UNC、前綴、子資料夾拒讀、根目錄拒讀、空根目錄案例都對最終版重跑過。

## 0.69.0

擁有者 2026-10-01：「我希望鬧鐘乙去叫醒沒有以無人職守模式工作的情況下因為用量窗口而停下來的 session 繼續任務」、「我不希望 session
跑到背景去做」。ADR：`Memory/tasks/20261001-110000-wake-stopped-sessions/ADR.md`。

- **OS 鬧鐘改成叫醒原本的視窗，不在背景做事。** 上鬧鐘時，記下這個 session 的本機傳訊地址（`CLAUDE_CODE_MESSAGING_SOCKET`，只在
  環境就是被上鬧鐘的那個 session 時才記）。鬧鐘響時，開一個**只能用 SendMessage** 的 `claude -p`，把「先檢查、沒事就停」的喚醒訊息
  送進那個視窗——它在原本的對話裡醒來接著做，它的輸入 hook 會把鬧鐘取消。先實測過：從真正的工作排程器（沒有任何 session 環境變數）
  送出、用地址送、閒置的視窗會醒；地址失效時回「No running session has registered an inbox」。
- **送出只代表排進佇列，不代表對方動了。** 所以送出後不取消，只記下時間、20 分鐘後再響一次；那時對方還沒動（例如權限模式不同、
  訊息在等你同意），就不再送第二次，改成下次開 session 時告訴你。視窗已關、或這個鬧鐘根本沒有視窗可叫（舊版、背景、純終端機上的），
  也都只告訴你、不在背景跑。要找回 0.68 以前「沒視窗就背景跑」的行為：`resume_headless: 1`。
- **無人職守時被插話：** `unattended-work` 加一條——工作途中擁有者插話，是「加進工作」，不是「換掉工作」：回應完就繼續原本的
  佇列，除非擁有者說停、暫停、等一下，或那句話明顯取代了任務。
- 代價：叫醒原 session 要把它整段對話重新送一次（等過一次重置，暫存早已失效），比背景讀 HANDOFF 貴；擁有者選擇了原視窗。
- **背景 session 不會讀走給你的通知。** 負責傳訊的是背景 session，它開始時本來會把還沒念給你聽的失敗通知讀走；現在只有「有人在用」的
  session（`CLAUDE_CODE_SESSION_ATTENDED` 不是 0）才念。程式審查 B 抓到第一版用一個環境變數讓 gate 整個停擺——任何 session 都能拿來
  關掉 gate——已改掉，沒有任何開關。
- 測試：`test_net_zone` 新增一個案例（送出、沒動、視窗關閉、沒回應、沒有視窗、背景 session、上鬧鐘只記自己的地址、傳訊框架、背景 session
  不讀通知）；20 個突變全數抓到；`test_all` 18/18；ADR 一輪、程式審查兩輪、修正再審一輪；實測 7 項（含真正的工作排程器環境）。

## 0.68.0

擁有者 2026-10-01 的四點：「鬧鐘不是就該叫醒 session，然後 session 醒來後將叫醒該 session 的鬧鐘全部關掉?」、「被鬧鐘叫醒後應該去讀
handoff 或檢查未完成項目，如果真的沒有，就停下來就好」、0.67 沒做的三項「要加」，以及「重新被叫醒的 session（無論是鬧鐘或被使用者
叫醒）不一定會先檢查、登記協力板自己的 session id」。ADR：`Memory/tasks/20261001-085000-wake-the-session-check-then-stop/ADR.md`。

- **鬧鐘叫醒 session 自己。** OS 排程（路線 B）只能另開一個無頭 session，所以上鬧鐘時 session 幾乎從沒被請去排路線 A：工具路徑、寫
  HANDOFF 時上的鬧鐘什麼都沒說，回合結束時上的只有人看得到。現在每一則給模型看的上鬧鐘提示（STOP／NET／放寬 PACE 的提示、上鬧鐘那一行、
  STOP 拒絕派工、手動 `--arm`）都附上一行：請 session 排一個一次性 CronCreate 喚醒，**給確切的 cron**——重置之後、OS 排程之前
  （預設重置 +1 分、取整分鐘，cron 在那一分鐘的 :00 秒觸發也一定在重置之後；避開 :00／:30，因為 CronCreate 在那兩個時刻最多提早 90 秒；帶日期與月份，7d 重置不會被當成今天）——以及喚醒提示。
  它一醒（以 GO 送進來的輸入），gate 就取消這個 session 的 OS 排程；鬧鐘一直是每個 session 各自一個。寫 HANDOFF 時上的鬧鐘，
  也在同一次 PostToolUse 告訴模型和畫面（併進那次唯一的輸出，不提早 return）。
- **醒來先檢查，沒事就停。** 路線 A 的喚醒提示、無頭續跑的兩種提示，都改成先檢查**這個任務**：HANDOFF 的 Next step 對照上鬧鐘後動到
  任務資料夾或它點名的檔案的 commit、資料夾裡的 RESULT.md／progress.md；什麼都沒剩（或 HANDOFF 說剩下的在等擁有者或別的 session），
  就在 Result 寫一行、停下來——不做別的事、不去協力板或待辦清單找事做。2026-10-01 07:03 的無頭續跑就是發現沒事做之後，
  又花了 8 分鐘做自己挑的檢查、還改了一份 README。
- **醒來先報到（cowork）。** 規則 2 說「每次重開都要重寫報到檔」，但「重開」從沒包含「被叫醒」；hook 唯一的 cowork 強制在 skill 載入過
  之後就不再出聲。現在被自己的鬧鐘叫醒、閒置超過 `wake_gap_min`（30）分鐘後收到輸入、resume／`/clear`／內容壓縮之後，只要同一個 repo
  還有活著的 session、或這個 session 用過 cowork，gate 就請它**先**重讀協力板、用這個 session id 重寫自己的報到檔（log：
  `WAKE-CHECKIN-NUDGE`）。只提醒、不拒絕（報到檔路徑是專案自己的，而且醒來後第一筆寫入通常就是報到檔）。無頭續跑只有要繼續做時才報到
  ——要停的不去用一個馬上消失的 id 蓋掉角色的報到檔。cowork 規則 2（中英）與 `reference/coordination.md` 2.8 寫明「被叫醒也算重開」。
- **0.67 沒做的三項：** 放寬 PACE 時派工要先有當前的 HANDOFF.md（拒絕訊息寫出「a PACE relaxed near the reset」，不是只寫 GO）；
  放寬 PACE／NET 區時使用者輸入也上鬧鐘（不要求回覆確認行）；撞牆告知（WALL-HIT）也涵蓋放寬 PACE 那一段。
- **測試不再改到使用者真的 shim。** session 開始時 gate 會修 statusline，而 `install.py` 寫死真正的 state 目錄、把 shim 指向
  「匯入它的那一份程式」——所以每個驅動真 SessionStart 的測試（`test_guards`、`test_net_zone`、`test_slot_lifecycle`）都把
  `~/.claude/dispatch-guard/run.sh`／`run.cmd` 改指到正在測的 repo，本機的排程續跑與 statusline 就跑未提交的程式（2026-10-01 實測）。
  現在 gate 只在自己的 state 目錄就是 install 的那一個時才修 statusline；`test_all` 多一項「real shim kept」（內容加 mtime 比對——
  另一個 session 開始時會把 shim 改回去，只比內容會誤判沒事，第一次突變就是這樣漏掉的）。⚠ 設了 `$CLAUDE_DISPATCH_DIR` 的人不再
  自動修 statusline（`install.py` 本來就不認這個變數）。
- 刻意不做：回合結束的 Stop hook 仍然不擋——在那裡上的鬧鐘只有人看得到，所以那一個不會被請去排路線 A（記在 PENDING）。
- 測試：`test_net_zone` 新增兩個案例、改寫兩個（放寬 PACE 派工改為「沒有 HANDOFF 擋、有就放」，WALL-HIT 記號改為要寫）；
  新的 37 個突變（含三輪審查後補的）全數抓到，0.67 的 30 個在新程式上照樣全數抓到，shim 防護的突變被「real shim kept」抓到；`test_all` 18/18；ADR 與補遺各審一輪、程式審兩輪、修正再審一輪。

## 0.67.1

- 收窄 0.67.0 的「對準別的重置的鬧鐘不算數」：**合併結論是 PACE 時不重新瞄準**。那一格只會是「一個視窗是放寬的 STOP、另一個是遠的
  PACE」，而 `reset_time` 在那裡會指向遠 PACE 的重置（PENDING 裡記著的 N-7）——0.67.0 會把 NET 區對準 5h 的鬧鐘搬到好幾天後的 7d
  重置；0.67.0 以前工具路徑會保留它。0.67.0 那條寫「NET 區也適用」說得太滿，就是這一格。修補審查（F2）抓到；1 個新測試、2 個新突變
  都被抓到；`test_all` 17/17。

## 0.67.0

⛔ **近重置「被放寬的 PACE」沒有鬧鐘。** 2026-10-01：一個 session 在 5h 86%、離 07:00 重置 23 分鐘時寫好 HANDOFF.md；那一段被放寬成
GO、`relaxed_stop` 為假，所以什麼都沒上鬧鐘（GO 還會把已上的鬧鐘取消），之後用量從 89% 跳到 95%。擁有者裁示：「近重置放寬沒問題，
但handoff跟鬧鐘還是要先上。比起重置前就做完停下來不再繼續，萬一撐過了重置、鬧鐘響了，關掉鬧鐘就好。」ADR：
`Memory/tasks/20261001-065500-relaxed-pace-handoff-and-alarm-first/ADR.md`。

- 用量結論多一個 `relaxed_pace`：PACE 在重置前被放寬成 GO 時為真（只在結論是 GO 時成立）。
- 在這一段裡，寫下 HANDOFF.md 的當下、回合結束時、第一次工具呼叫時（每視窗一次）、派工時，gate 都用這個 session 自己寫的
  HANDOFF.md 上鬧鐘；結論是 GO 也**不取消**。重置後（或視窗提早重開）第一次在一般 GO 下輸入或開新 session 時才取消；session 在
  重置後觸發過任何 hook，鬧鐘醒來時也會讓路。
- 每個視窗印一次提示（鬧鐘狀態改變時再一次），明講「這不是收尾：繼續做，也可以派工」，只要求 HANDOFF.md 保持最新，並附上取消
  **這個 session** 鬧鐘的指令。沒有符號、沒有大寫命令句（2026-09-17 與 0.63.2 的教訓）；子代理不會收到；用自己的記號檔，PACE 與
  放寬 PACE 來回跳也不會重複印。
- 鬧鐘對準的重置：只有結論是 GO 時才用被放寬的視窗；5h 與 7d 都是放寬 PACE 時取 5h。原本就有值的組合一個都沒變。
- **對準別的重置的鬧鐘不算數**（程式審查 B 抓到）：7d 放寬 PACE 時上了對準 7d 重置的鬧鐘，之後 5h 到了 STOP（重置更晚），工具
  路徑與寫 HANDOFF 時不再以「已經有鬧鐘」跳過，會改對準 5h 的重置——否則那個鬧鐘醒在 5h 的 STOP 裡、重試到放棄。NET 區也適用。
- 上鬧鐘那一行不再只寫「(GO)」，改寫「GO, a PACE relaxed near the reset」；gate log 的 `AUTO-ARM` 多了 `band=relaxed-pace`／
  `band=net`，方便依 ADR 的重新檢討條件統計。
- 刻意不做：放寬 PACE 時派工不要求 HANDOFF（不新增拒絕）、輸入時的 GO 分支不上鬧鐘、撞牆告知不延伸到這一段。
- 代價（擁有者接受）：重置前做完就離開的 session 會留下一個鬧鐘，重置後會無頭跑一次——帳號範圍內每個有新 HANDOFF 的 session 各一個。
  提示裡的取消指令就是為這個。
- 測試：`test_net_zone` 新增三個案例（含以真實 hook 子行程驗證放寬 PACE 照樣放行派工）；28 個突變全數抓到；`test_all` 17/17；
  兩輪程式審查（一輪抓到放寬 PACE 用掉了 NET 區同一視窗的上鬧鐘機會，另一輪抓到上面那個對準錯重置的退步，都已修正）。

## 0.66.1

- 撞牆告知（WALL-HIT）只給**那個視窗裡真的在 NET 區工作過**的 session。0.66.0 會告訴 6 小時內每一個有輸入的 session——閒置的、
  重置後才開的、無頭續跑也算——同一行字會出現在擁有者開的每個視窗。現在 session 在 NET 區呼叫工具時留一個記號，只有帶記號的會被告知。
  2 個新突變都被抓到；`test_all` 17/17。

## 0.66.0

⛔ **快重置時上的鬧鐘等於沒上，而無人職守的 session 根本沒被上鬧鐘。** 2026-09-29 14:00–14:10：放寬規則在 91、92、94% 都說「撐得到
14:10 重置」，14:07:12 讀到 100%，NET 區 4 個 session 有 3 個被伺服器拒絕；只有有人陪、回合正常結束的那一個有鬧鐘。而就算有，
舊的讓路規則也會把它取消。實地研究與 ADR：`Memory/tasks/20260929-141033-*`、`Memory/tasks/20260929-152000-*`（ADR v3，擁有者
裁示「只做縮小版」）。

- **鬧鐘讓路改成「上鬧鐘的 session 在重置之後還有動作」**（取代 0.60 的「30 分鐘內有動作」）。舊規則讓任何在重置前約 27 分鐘內上的
  鬧鐘都自己讓路：被上限切斷的回合不觸發 Stop hook、心跳還是新的，人卻已經停了。`--at` 鬧鐘用原始觸發時間（重試不會移動它）；
  0.66 以前的舊紀錄沒有門檻 → 一律執行；沒有 session id 時不再退回全機器的心跳。代價：回合剛好橫跨重置時刻的活 session 可能多跑一次。
- **無人職守的 session 也會被上鬧鐘**：在 STOP 或 NET 區第一次收到工具提示時，gate 就用它自己寫的 HANDOFF.md 上鬧鐘（每視窗一次）；
  在那兩種狀態下寫下 HANDOFF.md 的當下也立刻上。以前只有派工、PACE/STOP 時的輸入、回合結束這三個時機——「繼續做」的 session 一個都碰不到。
- **提示照實說**：拿掉三處寫死的「A resume is armed」，改成這個 session 的真實狀態（「你的鬧鐘排在 HH:MM」／「⛔ 你沒有鬧鐘，現在寫
  HANDOFF.md」）。
- **5h 放寬天花板 95 → 92**（擁有者決定）：NET 區剩 90–91%；當天 14:02:34 就會改口 STOP。
- **撞牆紀錄 WALL-HIT**（9/16 ADR 規定、從沒寫進程式的條款）：放寬過的視窗在重置前撞到上限，重置後從用量歷史查出來、記一行 `WALL-HIT`，
  並在每個 session 下一次輸入時告知一次——被切斷的回合在畫面上只是安靜地結束，被切的 3 個 session 有 2 個自己不知道。
- **NET 提示改成一行事實、每視窗只印一次**（重置時間、剩幾分鐘、那之前不派新子代理、鬧鐘狀態；剩不到 15 分鐘時再印一次，HANDOFF 超過
  10 分鐘沒更新才提醒重寫一次）。取代每 10 分鐘重印——4 個受訪 session 都說那是噪音。
- 刻意不做（擁有者裁示）：每個 session 各自的 STOP 判定、訂閱 `StopFailure`／提高最低版本、重新定義「新 HANDOFF」、改 `reset_time`。
- 測試：新檢查 `test_net_zone`（含以真實 hook 子行程驗 NET 區拒絕派工）；`test_all` 17/17；17 個突變全數抓到；兩輪程式審查（其中一輪抓到 NET 區拒絕派工時會當掉、反而放行的錯，另一輪抓到子代理會替父 session 上鬧鐘，都已修正）。

## 0.65.4

0.65.3 的收尾：審查員指出工作單要求「session 啟動時的訊息」也要看得到沒跑成的續跑，那一半沒做；另外實測到續跑會開視窗。

- **沒醒的鬧鐘會被念出來**：session 啟動時，預定時間已過 10 分鐘、`resume.py` 卻從沒醒來過的紀錄（`do_run` 一醒來就先記
  `woke_at`，所以跑好幾個小時的續跑不會被誤判），寫失敗標記讓這個 session 念出來，每個鬧鐘時間只講一次。
  這補上預約當下的檢查看不到的情況：之後 PATH 被改、機器睡著、登出、POSIX 的舊鬧鐘。不需要問排程器，所以 POSIX 也有效。
- **上鬧鐘的 session 下一次輸入就知道失敗了**：UserPromptSubmit 會讀「這個 session 自己」的失敗標記（別的 session 的留給它們）。
  以前自動上鬧鐘的訊息先說「ARMED」，背景程序才發現起不來，當事的 session 要等到下一次開新 session 才會知道。
- **不再跳出主控台視窗**：實測 2026-09-28，「Interactive only」排程跑主控台程式會在使用者桌面開一個 `cmd.EXE` 視窗，
  續跑期間一直開著，按掉就殺掉續跑。改用 `conhost.exe --headless`（實測程式照跑、沒有視窗，build 20348）；
  預約時先探測 headless 版，不行才用一般版；`/TR` 因此超長被拒時也退回一般版。探測改讀 `--launch-check` 寫的標記檔
  （headless conhost 的輸出夾著終端控制碼）。
- 預約改成**先探測、再登記**，起不來的鬧鐘根本不會被登記。
- 第二位審查（以「別人的機器」為角度：bash／WSL 在 PATH 上、只有 `py.exe`、npm 的 `claude.cmd`、帳號名含空白與非 ASCII、不支援 `--headless` 的 conhost）全部判定正確；依它修正：`schedule()` 改用呼叫端給的狀態資料夾；失敗標記的時間是壞值也不會讓每次輸入的 hook 丟例外。
- 測試：`test_resume_launch` 新增 6 個情境，突變驗證 18 個全數抓到。

## 0.65.3

⛔ **排好的續跑從來沒有醒來過 —— 在 PATH 上沒有 `bash` 的 Windows 上。** 2026-09-28 由兩個專案的 session 回報、
這裡重新量過：一台機器上 09-22 到 09-28 的 8 個排程全部準時觸發、全部 `Last Result 0x80070002`（找不到檔案），
`resume.py` 一次都沒被啟動，所以 log 裡一行都沒有，`--status` 也照樣寫「armed」。

- **啟動器**：排程執行的指令原本以 `bash` 開頭（給畫面訊息用的那一條）。Windows 改跑狀態資料夾裡的
  `run.cmd`（只需要 `cmd.exe`），POSIX 改用 `sh`。
- **第二個洞，報告裡沒有**：指令從 0.60 起就沒帶 `--session`，所以就算起得來，醒來也會
  `RUN-ABORT ... refusing to guess` 放棄。現在帶上了。
- **預約當下實跑一次**：用排程器看得到的 PATH（登錄檔的系統＋使用者 PATH，**不是**目前終端機的）執行同一條指令的
  `--launch-check`，要看到 `resume.py` 自己印的標記（不是 exit 0）、而且找得到 `claude`。起不來就**不預約**，
  並留下失敗標記讓下一個 session 念出來 —— 自動上鬧鐘是在背景跑的，畫面上看不到它的輸出。排程器拒絕登記時也一樣。
- `resume.py --status` 多一行 `scheduler:`：工作排程器自己回報的上次執行時間與結果，`0x80070002` 會翻成白話；
  舊版登記的（`bash` 開頭或沒有 `--session`）會被標出來，要重新預約。
- 找 `claude` 改用 `shutil.which`（npm 安裝的 `claude.cmd` 以前找不到；用 `.cmd` 傳長提示字串**未實測**）。
- 自動上鬧鐘的訊息現在會說「這是備援，session 還開著就另外排 CronCreate 喚醒」。
- **升級前就排好的鬧鐘**：Windows 上，session 啟動時把「舊版登記、還沒觸發、排程還在」的鬧鐘用新格式重新登記一次；POSIX 做不到（`at` 沒有名字），這種鬧鐘醒來時會因沒有 `--session` 放棄 —— 現在會留下失敗標記，不再無聲。
- 測試：新檢查 `test_resume_launch`（10 個突變全數抓到）；`test_slot_lifecycle` 改用固定的低用量資料 ——
  以前它會吃到機器的真實用量，在 PACE/STOP 時真的註冊排程（找到 3 個殘留）；`test_all` 前後比對排程數量，多了就失敗。
- 已知未修（記在 PENDING）：「讓路」條件可能讓給一個沒人排的喚醒（F8，要改已核准的 ADR）。

## 0.65.2

0.65.1 漏掉一處：`config.example.json` 的 `dispatch._auto_arm_resume`（中英兩條）仍寫「用 `resume.py --cancel` 撤銷自動上的
鬧鐘」、「有 session 活著時就讓路」。改成 `--cancel --session <id>`（不帶參數會清掉每個 session 的）與「上鬧鐘的那個
session」。0.65.1 的檢查只掃 `.py`；現在也掃 `config.example.json` 的每個字串值，突變驗證會抓到。

## 0.65.1

**一個 session 照著畫面上的指示取消「自己的」鬧鐘，結果取消了所有 session 的。** 2026-09-25 實際發生。

- ⛔ **每一句對「單一 session」說的取消指示都改成 `resume.py --cancel --session <它的 id>`**：gate 自動上鬧鐘的那一行、
  鬧鐘自己取消失敗時的那一行、`--status` 的 `⛔ STALE` 建議、`install.py --status` 的建議。以前印的是不帶參數的
  `--cancel`，而它**本來就會清掉這個狀態目錄裡每一個 session 的鬧鐘**（ADR 20260917-132015 D8，這個行為保留不改）。
- 不帶參數的 `--cancel` 現在**先**印出「要清掉 N 筆、每個 session 的」，再動手。
- 新增 `--cancel --legacy`：只清 0.60 以前、沒有 session id 的舊紀錄 `resume.json`。`--status` 一直把 `--cancel` 當成
  它的修法，但實測不帶參數的 `--cancel` 根本不會清它；現在會了。
- 新檢查 `case_cancel_advice_is_scoped_to_one_session`：行為、STALE 文字，以及掃描所有出貨程式碼裡提到 `--cancel`
  的字串。四個突變全部被抓到。該測試也不再把假的 `RESUME CANCELLED` 寫進真正的機器 log。
- README／PROTOCOL 對齊程式：VS Code 擴充功能的 `/plugins` 面板是第二種安裝方式（**尚未端到端實測**）；
  鬧鐘只在「上鬧鐘的那個 session」30 分鐘內活著（或交接寫了 `TAKEN OVER`）時才撤銷，不是「任一 session」；
  5 小時 STOP 是 **90%**，不是 85%。

## 0.65.0

cowork：第二次跨機搬遷（一個專案從舊機搬到新機，最後共 9 個 session 參與）由觀察者角色逐筆記錄的教訓。
兩項是 **0.64.2 自己出的錯**，其餘是新規則；另附一支監看工具。

- ⛔ **〔修 0.64.2〕唯一穩定的身分是擁有者指派的「角色」。** 0.64.2 說「`[ref]`／session id 是唯一穩定的鍵」、報到檔用
  session id 命名 —— 錯了：runtime 名字幾分鐘就換且會被回收；名字旁的 `[ref]` 也會變（同一個 agent 認領時一個 session id、
  後來清單上是另一個 `[ref]`；傳訊工具自己的說明也寫「不是剛從清單或錯誤讀到的 ref 不會解析」）；接手的 session 會拿到新
  session id。⇒ 報到檔改為 `checkin/<角色>.md`，runtime 名字、`[ref]`、session id 都是持有者每次重開就重寫的欄位；要找某個
  角色：讀它的報到檔 → 在即時清單找到那個名字 → 傳給它（`coordination.md` 2.1／2.8／2.9）。交接期間同一角色兩個人
  （舊機 S3、新機 S3）改用 `S3-old`／`S3-new`，直到舊的正式退役。
- ⛔ **〔修 0.64.2〕代號不用 `@`。** 0.64.2 要代號加 `@` 前綴；但 `@` 是傳訊工具的 team 語法（`name@team`），送往 `@MIG`
  在查找之前就被拒（`to must be a bare teammate name`），錯誤樣式跟「找不到」不同，花了三次嘗試才分辨出來。代號只用英數字，
  而且**永遠不拿來當傳送地址**。
- ⭐ **等同伴不等於停下來（`cross-machine.md` 1.8、規則 13、`unattended-work` §15）。** session 回合之間什麼都不跑、也沒有東西
  會叫醒它：「我在等」寫完就睡著了。實測一方 11:45 說在等，一直睡到 13:31 主人轉達「開始」。⇒ 停下來等同伴之前先設喚醒：
  同機用傳訊工具的 `notify_when_idle`，跨機用新附的 **`skills/cowork/tools/watch-folder.ps1`**（背景執行，資料夾一有變動就結束
  並叫醒你）；板子只貼**一行**等待。採用後實測：一方做完，另一方約 50 秒自己醒來接手，中間沒有人。
  ⛔ 第二半是踩出來的：第一版寫「停下前要貼等待行」，被照字面解讀成每次醒來都貼，9 個 session 互相吵醒（每兩分鐘 4～5 行
  空轉）。⇒ **醒來沒你的事就什麼都不寫**；監看排除自己和觀察者的檔。等「主人」則照舊乾淨停下。
- **權限要在第一次複製「之前」、在目的地「根目錄」處理（`cross-machine.md` 1.6、2.3）。** 同一個缺陷兩天內出現三次，每次只修
  出事的資料夾。經管理共享建立的檔對其他帳號是唯讀的，就算對方能新建檔也一樣 —— 建立者要在建立的同一步用 SID 授權。
- **目的地防毒會在完美複製之後刪檔（2.3b）**：寫入測試 40/40、位元組全對，幾分鐘後防毒開始隔離證據檔，另有 30 個同類檔在風險中。
  搬證據／樣本前先比對排除設定；幾分鐘後再數一次檔。**目的地 agent 不要在目的地樹裡啟動（2.3c）。**
- **雙重編碼的 UTF-8 會通過控制字元掃描（4.2）**：主人原話轉到板子上變成一串帶重音的拉丁字母，沒有任何控制字元。加一道
  雙重編碼特徵檢查；轉述的原話一定讀回核對。
- **通道搬家只在新位置公告**，看舊位置的一方永遠不會醒（`coordination.md` 3.9）⇒ 在舊位置公告、持續監看到大家確認。
- 其他新節：`coordination.md` 3.14 發 WAITING 或說誰在／不在之前先重讀板子（兩小時內三次）；3.15 中途採用的規則立刻寫進
  通道常駐檔（後來加入的三個 session 都沒拿到）；3.16 主人給的規則明顯有害時，各方回報一次、照舊遵守，只有主人或寫規則的人能改；
  3.17 主人在 session 之間手動傳話＝通道少一個檔；3.18 觀察者角色：可貼「FYI」（量到、確定會卡住的阻礙），並記錄誰讀過觀察檔。
  `cross-machine.md` 1.3（只開放目標共用時的通道位置）、1.7（開頭貼一次兩邊時鐘，時間一律取自 `date`）、3.4（凍結要寫明誰顧停掉的監控）。
- 失效形狀多六列（等著等著睡著、喚醒風暴、通道搬了家、後來加入的人、到了又被刪），兩列改寫（名字被回收、名字撞名），
  「無聲的文字損壞」加上雙重編碼。中英同步。
- `watch-folder.ps1`：pwsh 7 版本守衛（5.1 會以序列化參數重新交給 pwsh 7；沒裝 pwsh 7 就拒絕並說明怎麼裝）；
  `-Ignore "a,b"` 逗號分隔；一律建議 `-WindowStyle Hidden`，避免視窗跳出被誤關。實測：觸發、被排除不觸發、5.1 路徑、資料夾不存在。
- 對抗式審查（sonnet）一次：1 個 BLOCKING（「名字被回收」那列仍是舊模型，中英皆然）已修，1 個 NON-BLOCKING 已修。

---

## 0.64.2

cowork：**名字會被回收**，以及主人提的**報到板**（改成一人一檔）。

- ⛔ **名字被回收比名字過期更危險。** 實測：同一個 runtime 名字六天前屬於一個角色、今天屬於另一個；
  有 session 8 分鐘就改名、另一個 20 分鐘改三次。過期的名字送不到、會報錯；**被回收的名字送得到 ——
  送到另一個 session，沒有任何錯誤。** 原本 2.1「去查活的清單」在這種情況下正好送錯。另外清單裡有一個
  不相干、離線的 session 名字就叫 `S4`，用裸代號找人會找到陌生人。
- ⭐ **報到檔（`coordination.md` 2.8）**：固定的共用目錄、**一人一檔、以 session id 命名**、只有本人覆寫。
  記代號、目前 runtime 名稱（僅供人看）、`[ref]`／session id（唯一穩定的鍵）、機器／repo、報到與最後確認
  時間。主人原本提的是單一可修改的報到板；改成一人一檔，是因為實測過兩個 session 幾分鐘內先後改同一份
  名冊、只靠 Edit 的寫入檢查剛好擋住 —— 一人一檔就沒有競爭，跟內容「一人一檔」同一個原則。
- ⭐ **代號由主人給，session 要回報怎麼稱呼它**：「收到，我的代號是 S4，以後請用 @S4 稱呼我」，並寫進報到檔。
  代號一律**加前綴**（`@S4`），不跟 runtime 名字撞。
- **2.9 用 id 定址**：傳訊息用 `[ref]`／session id；重要訊息送出前確認名字仍對應到對方報到檔上的 id。
- 規則 2 改寫為「先報到、只登記自己、用 id 定址」；2.4「幾小時內」改為實測的「幾分鐘內」；失效形狀多兩列
  （名字被回收、名字撞名）。中英同步。
- 未做：hook 閘門（第一次寫入前檢查本 session 有沒有報到檔）—— 記在 PENDING，等主人決定。

---

## 0.64.1

⛔ **0.64.0 的 cowork 在每個 session 裡都不存在。** 它的 description 寫著
`The trigger is the SITUATION, never the wording: use it …` —— YAML 純量值裡的「冒號＋空格」是映射符號，
整段 frontmatter 因此是無效 YAML，Claude Code 就**靜默丟掉這支 skill**：2026-09-23 量到巢狀 session 的
技能清單 127 個，有 `dispatch-protocol` 和 `unattended-work`，**沒有 `cowork`**，`plugin_warnings` 是 null。
模型甚至自己去 Grep／Glob 找 cowork 的檔 —— 它想要，但清單裡沒有。

- 修：`wording: use` → `wording. Use`。
- ⭐ **新閘門 `Tools/Debug/test_skill_frontmatter.py`（`test_all.py` 第 14 項）**：每一支 `skills/*/SKILL.md`
  都要有能被解析的 frontmatter、`name` 等於目錄名、`description` 非空。有 PyYAML 就用它，沒有就用嚴格的
  fallback（純量值含 `: ` 或 ` #`、或以指示字元開頭就拒絕）。陽性對照：0.64.0 那一行必須被拒、修正版必須
  被接受 —— 兩條路徑都驗過，且對已安裝的 0.64.0 副本實跑會紅。
- ⚠ **為什麼 0.64.0 的檢查全綠還是出事**：中英對齊、控制字元、識別碼、整套測試都過了，因為沒有一項用
  載入器讀檔的方式讀它。0.64.0 那節寫的「正例 4/5」量的是合成 skill 旁邊**舊的 0.63.2 cowork**，不是
  0.64.0 —— 那個數字對 0.64.0 不成立。

---

## 0.64.0

cowork 第一次跨機協作（舊機 ↔ 新機搬專案，2026-09-22）留下的教訓，加上主人同日的三個裁決。

- ⭐ **第 13 條規則，與新參考檔 `skills/cowork/reference/cross-machine.md`。** 這支 skill 原本沒有任何
  跨機器內容 —— UNC、SMB、「另一台機器」全文零命中，標題自己寫著「一棵工作樹」。那次協作最貴的一課：
  溝通板由舊機經管理共享建立，權限跟著建立者，新機**讀得到、寫不進去**；協定要它追加一段並改「球在誰
  那邊」，兩件都做不到；舊機每 20 秒輪詢，永遠看到沒變化，讀成「對方還沒開始」。**雙方都沒收到任何錯誤，
  雙方的行為都正確**，最後是主人手動修權限。⇒ 第 13 條：依賴一條管道之前先證明**寫得進去**、兩個方向
  分開量；跨機複製後第一個檢查是「我能不能寫」，不是雜湊 —— 一棵位元正確卻不可寫的樹會讓後面每一步各自
  失敗、讀起來像五個 bug。參考檔四部：管道、送達卻不能用、兩棵活樹、四個在搬家時說謊的儀器（遵守
  gitignore 的搜尋看不見一次性腳本、heredoc 把反斜線減半成看不見的控制字元、陽性對照在印出乾淨結果之後
  才崩、字元清單檢查量到定義它的那一行），加結尾檢查清單。失效形狀表多七列（無聲死鎖、單向管道、到了卻
  不能用、看不見被忽略的那一區、無聲的文字損壞、陽性對照沒跑到……），中英同步。
- ⛔ **兩層，不是一份板子。** 主人指出「各寫各的、不寫同一個板子」是先前另一個專案就有的原則，跨機經驗
  只能「加入」不能「取代」。對照那個專案 agent 們的原始紀錄：他們的 `CLAIMS.md` 就是**一份** append-only
  認領板（＝`coordination.md` 3.1），內容則是**一人一檔** `contrib/<Sn>-…md` —— 而且實測過：共同產物
  `SKILL.md` 遺失，`contrib/` 一字未損。cowork 只寫了認領板那層。現在 3.1 補上內容層與那次教訓；
  `cross-machine.md` 1.1／1.5／1.6／清單改成兩層 —— 板子跨機要先過寫入測試、寫不進板子就用自己的檔說話、
  讀者掃目錄；1:1／1:N／N:1／N:N 不改變本質。第一次搬家那份帶球權欄位的單一板子記為**權宜**，不是協定。
- ⭐ **description 改成「情境觸發」，不看字眼。** 主人：robocopy、交接、context 快用完是症狀，不是觸發
  用語；觸發條件＝同一個 repo 不只一個 session（同時或接續）、不只一台機器、跨 repo、跨專案、主人對多個
  session 轉述同一件事。實測（25 條正體中文查詢、合成 skill、sonnet、依序前景）：正例 4/5 載入 cowork
  —— 基線漏掉的跨機開場與複製後檢查現在會載，新增的跨 repo／跨專案兩題也會；最硬的近似負例（兩台機器設
  ssh、本機 `FETCH_HEAD` 權限錯誤、每晚鏡像腳本）**0 誤觸發**。唯一漏題「兩個 agent 同題草稿、我同時叫了
  它們」走去 `dispatch-protocol` —— 可辯護的讀法。⚠ 量測方法自己兩個坑，記在
  `Memory/tasks/20260922-212000-cowork-trigger-evals/`：巢狀 `claude -p` 載的是**已安裝的 plugin 副本**、
  不是工作樹（第一次重測因此無效）；skill-creator 的 `run_eval.py` 在 Windows 上對 pipe 做 `select()`
  一秒內炸掉並記成未觸發，且只認自己臨時建的名字、真的已安裝 skill 被載入也算未觸發。
- ⚠ **hook 章節補一句：`guard_cowork_first` 只看得到同一台機器的 peer。** 它讀的心跳是本機狀態目錄裡的
  檔，另一台機器的 session 永遠不算 peer。跨機任務**沒有任何東西會提醒你**，站在那裡的只有第 13 條。
  `PROTOCOL.md` §4 同步兩列。
- **`usage.py --selftest` 每天 23:33–00:00 會失敗。** 斷言寫「5h 括號永不帶星期，因為到不了明天」——
  19:00 之後開的視窗都在明天重設。2026-09-22 23:48 量到夾具（now＋1600 秒）渲染成 `(Wed 00:14)`，
  `test_all.py` 11/13。期望改為與渲染器同一種曆日比對，加三個**固定時間**釘住（週二 23:48 ＋26 分 →
  `(Wed 00:14)`；週三 00:20 ＋26 分 → `(00:46)`；週二 23:48 ＋5h → `(Wed 04:48)`），docstring 那句一起改。
  突變檢查在副本上強迫 `same_day=True` → 斷言會叫。渲染器沒動。
- README：cowork 段更新 —— 十三條、31 列失效形狀、六個參考檔、「一棵工作樹，或兩台機器」。

---

## 0.63.2

主人 2026-09-21 對 `Memory/PENDING.md` 五個項目的裁決，其中三個是程式碼：

- ⛔ **`SPENT in ~N min` 那一句的 ⛔ 跟著判定字走，而且年輕的視窗不印。** 到 0.63.1 為止，只要
  `burnout_min` 小於剩餘分鐘，那句就帶著 ⛔ 和「Plan for the gap」印出來 —— 在 **GO** 的那一行、
  「Headroom available」旁邊也一樣。2026-09-14 量到 sessions 在 20–27% 就照它收工；2026-09-19 重量，
  10% 在開窗 10 和 20 分鐘印 `SPENT in ~90 min`、45 和 90 分鐘不印 —— 餘裕最大的時候叫得最響。
  現在：GO 印 `ℹ … would be SPENT in ~N min … That figure only sizes the NEXT block; GO stands`；
  PACE／STOP 才印 ⛔ 和那句命令；視窗開了不到 `burn_note_min_age_min`（新鍵，預設 **30** 分鐘）什麼
  都不印。⚠ selftest 的強制釘子（把 `burnout_min` 強制成 1、47% 仍是 GO 且句子要在）維持 —— 拿掉的是
  符號和命令，不是句子。新增四個釘子：GO 沒有 ⛔、PACE 有、20 分鐘的年輕視窗沉默、鍵設 0 就印。
  ⛔ 審查 01 在初稿抓到兩個錯，都在出貨前修掉：年齡門的變數蓋掉了「資料年齡」的 `age_min`，新鮮資料
  在開了 55 分鐘的視窗印出 `[data 55 min old]`、40 分鐘舊的資料在年輕視窗反而沉默（改名
  `window_age_min`）；符號跟的是 5h 的等級而不是印出來的字，5h 55% + 7d 96% 的 **PACE** 行以
  「GO stands」結尾（句子移到 `level` 選定之後才組）。各加一根釘子，突變殺得掉。
- ⭐ **`guard_agent_report_file` 不再把 shell 範例當成要建立的報告。** 反引號裡的 `.md` 若緊接在
  `>`／`>>`／`| tee` 之後，或所在的反引號段含 `>` 或 `|`（`cat new.md | tee board.md`），就不算。
  2026-09-19 的誤報：審查提示詞裡 `(vi) \`echo x >> board.md\`` 被報成「從未建立」。對 35 份真實工作單
  量前後：58 個路徑一個都沒掉、沒有新增、誤報那一段 OLD 抓到 NEW 不抓（`scratch/B-measure/`）。
  ⛔ 初稿接受光桿的 `|`，審查 01 量到它把 markdown **表格欄**裡的真報告
  （`| write | \`adr-review-01-adversarial.md\` |`）當成管線目標丟掉；現在 `|` 後面一定要有 `tee`，
  `->` 箭頭的 `>` 也不算重導。三根新釘子。
  ⚠ 整檔量測看不到那個誤報，因為 `demanded_files` 每份提示詞最多回 8 個路徑，那份已有 8 個真報告。
- ⭐ **cowork nag 的證據行。** `guard_cowork_first` 拒絕前先記一行 `COWORK-PEERS sid=<sid8> mine=<s>
  <sid8>:alive=<s>,start=<s> …`；`peer_sessions()` 回三元組（多了 peer 的起始年齡）；`SKILL-SEEN` 行
  也帶 `sid=`。新工具 `Tools/Debug/cowork_nag_report.py`（有 `--selftest`，進 `test_all`）從 state log
  讀回每一次觸發，判 GHOST（peer 的心跳比這個 session 還舊 —— 從我開始它就沒動過）和 LOADED（**同一個
  session** 在 300 秒內載入 skill，用 sid 配對）。⛔ 初稿只靠時間配對，審查 01 量到兩個 session 相隔一秒
  觸發、一次載入算成 2/2 —— state log 是整台機器共用的一個檔。沒有 sid 的舊行退回時間配對，該列會標明。
  主人大多在別的專案工作，資料自己累積，要看就跑那支。第一筆：2026-09-21 16:44，peer 是重開前的
  自己（UNCONFIRMED），23 秒後載入。
- **`unattended-work` §11 加一行指標**指向 `skills/cowork/reference/verification.md` Part 3（另外三道
  對照、partition control、門檻校準、折行假 0）。方向：plugin 是正本，user-scope 的
  `VERIFICATION-LESSONS.md` 指進來 —— 主人問「沒裝 dev-workstation 就少三條？」，答案是不能讓 plugin
  依賴 user scope；`~/.claude/CLAUDE.md` 早已宣告 dispatch-guard 是 required dependency。
- **`PROTOCOL.md` 拿掉 `delegated` 狀態**（主人撤回「拿去別的帳號跑」那整個流程；那個狀態從來沒有
  東西會產生它）。dev-workstation 那邊的片段同日修。

---

## 0.63.1

⛔ **第四位審查者（主人核准的第四輪，`code-review-D-fourth.md`）在 0.63.0 出貨後找到一個阻擋。**
`Rename-Item board/BOARD.md -NewName old.md` 和 `Move-Item board/BOARD.md -Destination old.md` ——
這兩個 cmdlet 最常見的寫法，位置路徑加具名參數 —— 被**放行**：`_ps_path` 回「具名值**或**位置參數」，
一旦有任何參數具名，位置來源就被丟掉；而五份規格都寫這兩個 cmdlet 會拒。現在跟 `mv` 分支一樣，
每個非旗標 token 都算。

另外四個非阻擋一起修：（D2）C-c1 只修了一半 —— 錨點原始位元組只出現一次、但那一次是**前面**的一行
（檔尾那行重複了文字卻少了換行），工具會插進檔案中間；現在要求那一次出現必須在檔尾。（D3）只認第一個
`cd`，`cd board && cd .. && echo x > BOARD.md` 對 `board/BOARD.md` 誤拒；現在每個開頭的 cd 依序套用。
（D4）`CD`、`Set-Location`、`sl`、`chdir`、`pushd` 沒被認得；現在不分大小寫、都認。（D7）以 `# 註解`
開頭的 frontmatter 不再被跳過，那行註解變成「第一個標題」—— 兩個方向都錯；現在先跳過空行和註解行再找
`key:`。（D9）C-b1 的「釘住測試」用的是 `cd "board"`（沒有空格），舊正規式本來就抓得到，等於沒釘；
改成 `cd "board/board dir"`。文件：`PROTOCOL.md` §3/§4 三列改寫（D3/D5/D8/D11/D14）、SKILL.md 兩種語言
「放行的 Edit 是最後**一則**不是最後一行」（D12）、「`cd` 取代目錄」（D13）、0.63.0 條目裡殘留的「14 種」
（D15）。`case_append_only` 拒絕形狀 23 → 29，放行加三個 PowerShell 對照。

⛔ **而且 gate 自己在這一輪抓到 D 沒抓到的一個：** 修 D12 時，裝好的 0.63.0 hook **拒絕了**對
`skills/cowork/SKILL.zh-TW.md` 的 Edit —— 它把那個檔判成 append-only，因為第 3 條在前 2 KB 內用反引號
提到 `<!-- append-only -->`。一份**描述**標記的文件不是帶標記的紀錄。現在 HTML 註解要**獨佔一行**才算；
行內引用不算。這正是 ADR R1 寫的觸發條件，第一天就發生了。那兩個 zh-TW 編輯是用 Python 腳本逐位元組
取代完成的（`PROTOCOL.md` §4 記載的缺口，hook 跑的是安裝快取不是工作樹），commit 訊息講明。
⚠ D 的修正沒有第五輪。

---

## 0.63.0

⭐ **第三個 skill：`cowork`** —— 幾個 session 共用一棵工作樹、替同一個主人工作的規則。由四個
session 在 2026-09-19 一個晚上寫成，每一條規則都在寫它的那一小時裡被寫的人違反過至少一次；
整併進這個外掛的 ADR 走了兩輪對抗審查（第一輪 REJECT、四個阻擋；第二輪 ACCEPT、0 阻擋），紀錄在
`Memory/tasks/20260919-204317-cowork-skill-and-hooks/`。

- `skills/cowork/SKILL.md`（入口：十二條規則、24 列失效形狀目錄、hook 強制什麼）、`SKILL.zh-TW.md`
  （給人讀的對照）、`reference/` 五個英文檔。⛔ **一條規則只有一份正本**：已經在 `unattended-work`
  §9／§10／§11／§12 或 `dispatch-protocol` 的，cowork 只指過去、不重述；而且只指向 plugin 裡出貨的
  檔案，絕不指向只有某台機器才有的 user-scope 檔（第一輪抓到兩處指向 `~/.claude/CLAUDE.md`）。
  `test_guards.py` 新增 `case_cowork_restates_nothing`：相似度掃描（門檻 0.25，正負對照同跑）
  加**正規化標題比對** —— 因為第一版合併留下一節與 `unattended-work` §9 標題一字不差、相似度卻只有
  0.167，單靠分數看不到。兩個突變都殺掉。
- ⭐ **兩條規則變成閘門**（`hooks/cmd_guards.py`，`dispatch_gate.py` 的 `main()` 多一個檔案工具分支）：
  - **`guard_append_only`** —— 第一個標題含 `append-only`（或帶 `<!-- append-only -->`）的檔案只能
    變大。`Write` 要以現有內容開頭；`Edit` 的 `old_string` 要在檔尾、`new_string` 要以它開頭、對前面
    也出現過的錨點設 `replace_all` 會被拒；shell 的 `> path`、`sed -i`、無 `-a` 的 `tee`、`rm`、
    `truncate`、`cp`/`mv` 蓋到它、`Set-Content`、無 `-Append` 的 `Out-File`、`Clear-Content`、
    `Remove-Item` 都拒。⛔ **標記看「第一個標題」，不看正文** —— 掃過 21 979 個檔實測，寬鬆規則會
    把 skill 自己的 SKILL.md 和提出它的 ADR 都鎖成只能追加。展不開的 token（`$VAR`、萬用字元）記成
    `CMD-ALLOW(guard_append_only unresolved)` 放行 —— 命名成 CMD-ALLOW 是刻意的，terminal 隔離那個
    檢查只放行這個字首。
  - **`guard_cowork_first`** —— 同一個 repo 裡另一個 session 的 `.alive` 比 `peer_alive_min`（15
    分鐘，新鍵）新，而這個 session 沒叫過 `cowork`，第一次 `Write`／`Edit`／`git commit` 拒絕一次。
    peer 的根用 `normcase` 比 —— 118 個真實 `.start` 檔裡有 3 個磁碟代號大寫，其中兩個在同一個
    repo，不折大小寫它們彼此看不見。子 agent 帶父層 id，永遠不算 peer。六個性質與
    `guard_unattended_first` 相同：一次、有標記、關閉會記 `CMD-DISABLED` 且不花掉那一次、skill 叫過
    就安靜、沒蓋章只提醒。
  - 兩個都 fail open、每個決定進 log、各有開關。`case_append_only`（出貨時 14 種 shell 形狀拒、11 種放行；
    審查後增為 29 種，見 0.63.1、
    LF/CRLF 附加、`replace_all`、MultiEdit、fail-open、關閉、兩表都拆掉的突變）與 `case_cowork_first`
    （別的 repo／過期心跳／skill 已叫都安靜；磁碟代號反大小寫仍算 peer；commit 也觸發；拿掉 peer
    的突變）。
- ⛔ **`g_commit_branch` 的拒絕訊息少了一句。** 到 0.62.0 它結尾寫「each one needs its own
  worktree」—— 跟主人的規則（「no worktree workaround」）和旁邊出貨的 cowork（「不要給每個 session
  自己的一份」）相反。一個 plugin 兩套對的規則，正是 cowork 目錄裡那個失效形狀。刪掉那一句，
  `case_branch` 釘住。`PROTOCOL.md` §4 同一句話的另一份（「give each a worktree」）一併改掉。
- `config.example.json` 三個新鍵（雙語註解）；`PROTOCOL.md` §3 兩列、§4 四列誠實缺口；README 兩種
  語言各一節。
- ⛔ **發佈前的兩位審查者各找到一個阻擋，都在 0.63.0 出貨前修掉**（`code-review-A-guards.md`、
  `code-review-B-content.md`）。A：`_REDIRECT` 對**帶空格的引號路徑**永遠不命中 —— 引號存在的唯一
  理由就是空格，所以 `echo x > "board dir/BOARD.md"` 帶著 CMD-ALLOW 把紀錄截斷了；改成三個交替式。
  順帶修：同一條指令開頭的 `cd x &&` 也納入路徑解析；重複出現的錨點**不論有沒有** `replace_all`
  都拒（工具本來就要求唯一，所以不會多拒任何工具做得到的 Edit）；`Set-Content -Value x file`
  看得到了；`mv` 的**來源**也算移除；讀不到的檔記 `CMD-ALLOW(guard_append_only unreadable)` 而不是
  裝成沒標記；YAML frontmatter 裡的 `# 註解` 不算第一個標題。B：去重時掉了「substring match 不是
  token match」這一句 —— 它唯一的另一份在 user-scope，正是 ADR 說要留在 cowork 的情況；補回。
  順帶修：8.1 指向一個 `dispatch-protocol` 沒寫的規則（改指 `require_handoff_past_soft`）、8.2 少了
  兩項、8.5 重述了 PACE/STOP、verification.md 在指向 §9 的那句裡又重述了 §9。測試補強：拒絕的 shell
  形狀（14 → 23 種）現在連**拒絕理由**一起斷言（只斷言 `deny` 的話別的 guard 也能讓它綠），放行的形狀
  斷言 guard 真的跑過（`checked=`）。
- ⛔ **第三位審查者反駁那批修正，又找到 12 個非阻擋**（`code-review-C-refute.md`），四個發佈前修：
  `cd "board dir" &&` 的引號正規式犯了 F1 同一個錯（改成同樣三個交替式）；`cd x &&` 的目標**取代**
  cwd 而不是兩邊都試（兩邊都試會對指令沒碰到的檔誤拒）；錨點計數改算**原始**位元組（rstrip 過的
  計數會拒掉工具本身找得到一次的 Edit）；frontmatter 跳過只在第二行像 YAML key 時才做（否則第一行的
  `---` 水平線會連同下面的標題一起被吃掉，檔案變成沒標記）。加 `Move-Item`、`Rename-Item`、
  `Copy-Item`。**記下不修的**：A-F9（`"false"` 字串對九個 guard 都算 true，繼承）、B-NB-5（ADR 指定
  的措辭）、B-NB-6（規格在三處，本 plugin 慣例）；C 的其他缺口寫進 `PROTOCOL.md` §4。⚠ C 那批修正
  沒有再被第四位審過 —— 兩輪加一輪反駁是預算。
- ⚠ **沒做、寫下來的：** `~/.claude/docs/VERIFICATION-LESSONS.md` 該吸收哪九條、cowork 該留哪三條，
  是一份給主人的建議（`RECOMMENDATION-verification-lessons.md`），不是改動 —— 那是另一個 repo
  的 user-scope 檔。cowork 在那之前保留全文（先加再刪，否則就是它自己記的「省略遇上重組」）。
  `NewSkill/cowork/` 原件要不要刪是主人的一句話，在 `Memory/PENDING.md`。

---

## 0.62.0

⚠ **又一個預設門檻變了，所以又是次版號。** `soft_pct_7d` **95 → 93**（PACE，由「七天」視窗
觸發）。`hard_pct_7d` 維持 97。

**而「七天」那條長條圖終於有自己的一對顏色門檻。** 在 0.61.0 之前（含）是**一對門檻切兩條
長條圖** —— 所以七天那條是用「五小時」的門檻上色。2026-09-19 量到，在 0.61.0 的預設值下：

```
7d  86% -> 紅    而那一週自己的等級還在 PACE 以下
7d  94% -> 紅
7d  96% -> 紅    那一週的等級是 PACE
7d  98% -> 紅    那一週的等級是 STOP
```

⇒ 那條長條圖在它自己的 PACE 點之前**十四點**就已經叫到最大聲，而且**分不出 86% 和 98%**。

- **新增四個鍵。** `colour_lead_soft_pct_7d`（**3**）、`colour_lead_hard_pct_7d`（**2**），
  以及推導出來的 `colour_warn_pct_7d`（**90**）和 `colour_alarm_pct_7d`（**95**）。
  ⭐ 主人 2026-09-19 的指定：soft 減 3 轉橘、hard 減 2 轉紅。
- ⚠ **兩個提早量彼此不同，也和五小時的 5 不同，那是決定不是疏漏。** 7d 那一對本來就坐得很高
  —— 那一週通常不是限制 —— 所以單一的提早 5 會讓那條幾乎整週都綠、然後直接跳。3 和 2 留下
  一個看得見的警告帶，又不會讓它連叫好幾天。這句話寫在常數旁邊，免得有人「整理」掉它。
- **`colour_lead_pct`（5）沒有被retire。** 它一個版本前才出貨、README 有寫、它就是五小時的
  提早量。加了一個鍵、下一版就把它換掉是純粹的擾動，而 `install.py` 的 `RENAMED` 表就是因為
  那種事很痛才存在的。
- `_state()` / `_colour()` / `_window()` 多一個 `bands` 參數，帶那個窗自己的 `(warn, alarm)`；
  `None` 就是五小時那一對，所以每一個既有呼叫端行為完全不變。
  ⛔ **不是靠嗅 `window_secs` 判斷。** `_window()` 本來就收到它，從 `7 * 86400` 反推今天會對，
  但只要哪天出現第三個同樣七天長度、卻有自己門檻的窗，它就會無聲地錯。呼叫端知道自己在畫哪
  一個窗，就讓呼叫端講出來。⭐ 兩個七天窗都走這條路：`7d` 那條，和帳號有的話那條**模型範圍**
  的週限制。
- **七天那一對也是可以釘住的**：磁碟上填**數字**就優先，只釘一個而順序顛倒兩個都退回推導值，
  `config.example.json` 對兩個推導鍵都寫 `null`，而 `install.py --status` 與 `test_install.py`
  都**要求**它是 `null`。

**七個突變被預期的斷言殺掉。** ⛔ **其中最重要的那一個一開始溜過去了，而它溜過去的方式值得
記下來：** 把 renderer 那一行改回讀 `colour_warn_pct`，**整套 selftest 全綠**。因為我原本的
斷言測的是 **config**，而 config 可以完全正確、同時長條圖還是用預設那一對畫出來的。
⇒ 現在多一個檢查**驅動真正的 `_line_parts()`**，讀七天那一段自己的 escape code。
⚠ 而那個檢查的第一版**也**漏掉同一個突變：它只斷言紅色不出現，但那個突變只改了橘色那一半，
所以 86% 變成橘色 —— 不是紅色，檢查就過了。兩個顏色都要斷言。

⚠ 三個寫這個檢查時踩到的陷阱，都記在程式裡：

- `_line_parts()` **沒有** `now` 參數。第一版在 `"now" in _line_parts.__code__.co_varnames`
  時傳 `now=` —— 但那個 tuple 裝的是**所有區域變數**，不是參數，所以條件永遠成真、呼叫直接
  拋錯。
- `lstrip("\033[0-9;m")` 看起來對，其實不對：`lstrip` 吃的是一個**字元集合**，而 `7` 在裡面，
  所以它會把 `7d` 的 `7` 一起吃掉，那一段永遠找不到。改用 regex。
- `_line_parts()` 回傳的是 `(segments, extras)` **兩元素元組**，不是一個 list。

---

## 0.61.0

⚠ **預設門檻變了，所以這是次版號，不是修訂號。** 0.60.1 到 0.60.4 全都是修 bug，那會訓練讀者
把修訂號當成「沒有要決定的事」。這一版對每一個沒有自己覆寫過的人都會改變行為。

**主人調高了五小時視窗的兩個門檻。** `soft_pct_5h` **75 → 80**（PACE），
`hard_pct_5h` **85 → 90**（STOP）。

**而且顏色門檻改成「推導」，不再是手填的數字。** 問到紅色條（`colour_alarm_pct` 85）要怎麼辦
的時候，主人的裁定是：

> 故意不等於，那個決定什麼會被「拒絕」，而人會希望在任何東西開始被拒絕之前，就先看到警告
> 顏色。這反而讓我認為應該要修改上色條件，colour_warn_pct 的定義應該改成 soft_pct_5h 減 n、
> colour_alarm_pct 的定義應該改成 hard_pct_5h 減 n，而 n 預設應該是 5

⇒ 新增 `colour_lead_pct`（預設 **5**）。`colour_warn_pct` = `soft_pct_5h` − lead，
`colour_alarm_pct` = `hard_pct_5h` − lead。在新預設值下就是橘 75、紅 85 —— 跟改之前**同樣
兩個數字**，但現在是跟著門檻走，不是剛好坐在旁邊。

- ⛔ **這修掉的是一個會無聲發生的錯。** 原本那兩個顏色是手填的，門檻一調高它們就被留在後面：
  紅色於是會說「還沒有東西被拒絕」，而閘門其實已經在拒絕了。這一版之前，把 `hard_pct_5h`
  調到 90 的人，紅色還留在 85。
- ⛔ **而這個檔案裡本來有兩段註解在互相打架。** `DEFAULTS` 開頭寫「顏色刻意**對齊**門檻，
  橘色就是 PACE 開始、紅色就是 STOP 開始」；`_state()` 的 docstring 寫「刻意**不**等於
  soft_pct/hard_pct」。而實際值兩邊都不符：紅 85 = hard 85（對齊），橘 70 ≠ soft 75（早 5）。
  ⇒ 現在只有一條規則，寫在一個地方，而且由算式強制。
- **手動填的數字仍然優先。** 在自己的 `config.json` 裡給那兩個鍵一個**數字**，行為跟以前完全
  一樣 —— 調過顏色的人不會被改掉。⚠ 判斷「有沒有手動設」讀的是**磁碟**上的值，不是合併後的
  `cfg`：合併之後「刻意設成 85」和「預設就是 85」是同一個值。
- ⛔ **只釘住其中一個而導致順序顛倒，兩個都退回推導值**，並在 stderr 說出來。一個永遠到不了
  的紅色頻帶，跟一個從來沒發生過的速度看起來一模一樣。負的 `colour_lead_pct` 也會被拒絕 ——
  那會讓顏色出現在拒絕「之後」，正是這個設計要避免的唯一那件事。
- ⛔ **`config.example.json` 裡那兩個鍵現在是 `null`。** 範例是給人**整份複製**的東西：填一個
  數字進去，複製的人就把自己的顏色永久釘住，推導再也不會對他們生效。`config()` 只採納磁碟上
  的 int/float，所以 `null` 就等於「沒設」。⭐ `install.py --status` 的交叉檢查和
  `test_install.py` 現在都**要求**那兩個鍵是 `null`，所以範例沒辦法悄悄變回數字。
- **`_state()` 的兩個 fallback 改讀 `DEFAULTS`。** 那裡本來是寫死的字面值，而註解就記著它們
  曾經漂移過（一個寫 90，`DEFAULTS` 寫 85）。現在預設值是推導的，寫死的字面值下一次門檻一動
  就會再漂一次，而且是朝著最糟的方向：一個宣稱「還沒有東西被拒絕」的顏色。

⚠ **四個測試檔的 fixture 寫死了舊門檻，一起修成從門檻推導。** 這是這次唯一真正的意外，而且
它自己就是一個教訓：

- `dispatch_gate.py` 的驅動表用 **78** 代表「一個 PACE」（舊 soft 75 加一點餘裕）。在 80 之下
  那是 GO，陽性對照觸發，看起來像 hook 壞了。
- `test_guards.py` 有**四處** `usage_at(75)` —— 剛好等於舊的 `soft_pct_5h`，所以四個 case 都
  以一句沒頭沒尾的 `AssertionError: GO` 失敗在它們根本沒在測的判定上。
- `usage.py` 自己的顏色頻帶斷言寫死 **70/85**，也就是把推導值手抄一份。
- `README.md` 的範例印 `PACE at 78%`，那在新預設值下是**不可能出現**的一行。
- ⇒ 全部改成從 `DEFAULTS` 算出來，而且**落在頻帶內、不落在邊界上**：坐在邊界上的 fixture
  撐不過邊界移動一格。

---

## 0.60.4

**0.60.2 只修了五處中的一處,而漏掉的那一處是畫面上最強的那句話。** 七天窗驅動判定時，
`v["pct"]`（永遠是五小時窗的數字）還在四個地方被直接讀：`USAGE(...)` 那行 log、兩行
`DENY(...)` log，以及 ⛔ **派工被拒絕**那句 `systemMessage` —— 這個外掛做過最強的一件事，
而且 README 有引用它。所以在 5h 3% / 7d 99% 時，畫面上會出現
`sub-task dispatch REFUSED - usage STOP at 3%`。

⇒ **一個共用函式 `driving_pct(v)`，五處全部改用它**，回傳 `("7d ", 99)` 或 `("", 90)`。
五小時窗那一側完全不變。

- ⭐ **檢查釘的是根因,不是那五句話。** `selftest()` 斷言 `on_user_prompt` 和 `on_pre_agent`
  的原始碼裡**不准再出現** `v.get("pct") or 0`。一句一句去比對的檢查，得為每一句寫一次，
  而且一定會漏掉第五句 —— 這次就是這樣漏的。外加三個 `driving_pct()` 自己的單元斷言，
  包含「沒有 driver 也不能炸」。
- **五個突變被預期的斷言殺掉**，其中一個是把拒絕訊息改回讀五小時數字。
- **拒絕那一句是實際驅動出來的，不是只讀原始碼。** 原始碼釘子只證明呼叫寫對了，不證明字串
  出來是對的；`on_pre_agent` 沒有任何驅動列覆蓋。⚠ 探針第一版回報 `decision: 'allow'` ——
  **沒有蓋 `state/<sid>.start` 印記的 session，每個守衛都只是勸告**，所以拒絕分支從來沒跑到，
  而那句要讀的訊息根本不存在。陽性對照（`decision == "deny"`）就是為了這個。
- ⚠ 探針第一版還把環境變數名稱猜成 `CLAUDE_DISPATCH_GUARD_STATE`；實際是
  **`CLAUDE_DISPATCH_DIR`**。猜錯名字會安靜地退回讀**真實**狀態目錄，於是量到的是這台機器
  當下的判定，不是 fixture 的。

---

## 0.60.3

**0.60.2 那個新篩選器會把多行指令的續行誤標成污染。** 換句話說，它把它剛修掉的那個毛病
搬了個位置：⛔ **一個因為無關原因而紅的檢查，還是一個因為無關原因而紅的檢查。**

`log()` 寫的一筆記錄是「時間戳 + 訊息」，而訊息就是指令原文 —— 它是按**字元數**截斷的，
不是按第一個換行截斷。所以 heredoc 或任何多行指令，會在日誌裡留下**沒有時間戳前綴**的續行。
2026-09-18 在真實日誌量到：沒有前綴的 1383 行，對有前綴的 10145 行。⇒ 按**行**判斷的篩選器
會把每一個續行都標起來。

⚠ **0.60.2 那三次全綠沒有涵蓋這一點**，而這正是它為什麼出得去：那三次是同一個 Bash 呼叫，
它的 `CMD-ALLOW` 在視窗**打開之前**就寫好了，所以三個視窗期間都是零新行。篩選器自己的兩個
對照也沒涵蓋 —— 兩個樣本都是帶時間戳的單行。

- **改成按記錄判斷，不按行。** 沒有時間戳前綴的行，算前一筆記錄的續行，繼承前一筆的分類，
  不自己算一筆。
- ⚠ **`_new` 開頭的續行永不標記**：它屬於一筆在視窗**之前**就開始的記錄，所以它不是新的。
  所以 `live` 的初值是 True。
- ⭐ **對照補到五個，而且涵蓋多行記錄**：`CMD-ALLOW` 後面接兩行續行 → 三行都不標；
  `USAGE(...)` 後面接一行續行 → **兩行都標**（一筆可疑的記錄要把它的續行一起帶走）；
  單獨一行沒有記錄開頭的續行 → 不標。
- **五個突變被預期的斷言殺掉。** ⚠ 其中那個「退回按行判斷」的突變，第一版把 `if head:` 改成
  `if True:`，讓 `head.end()` 在 None 上炸掉 —— 紅了，但紅在崩潰而不是受測的斷言上，等於
  什麼都沒證明。突變本身也必須是合法的程式。
- ⛔ **為什麼是 0.60.3 而不是改寫 0.60.2：** 0.60.2 已經發佈出去了。用同一個版號換掉內容，
  就是對那個版號說謊，而且有人可能已經拉過它。

---

## 0.60.2

**七天視窗觸發判定時,那一行印的是五小時視窗的數字。** agent 被要求原封不動印的那一句用
`round(v["pct"] or 0)` 組出來，而 `pct` 永遠是五小時窗的。⇒ 在 5h 3% / 7d 99% 時，判定是
STOP、`v["text"]` 正確地說「這一週快用完了，五小時窗不是限制（5h 3%）」，緊接著的下一句卻
命令 agent 印 `STOP at 3% - winding down` —— 同一個畫面上，一邊說剎車踩下去了，另一邊叫你
去等一行寫著 3% 的字，讀起來像誤報。

⚠ **這是既有缺陷，不是 0.60.1 造成的** —— 同一個運算式在 `550b556` 就在了。它由 0.60.1 的
第二輪審查找到；那一輪報成印 `0%`，實際量測是印**五小時窗**的數字，只有在五小時窗完全沒動
的時候才會是 0。

- **改成印驅動窗的百分比,並且說出是哪一個窗。** 七天窗驅動時那一行變成
  `STOP at 7d 99% - winding down`；五小時窗驅動時**完全不變**，所以任何引用那個形狀的地方
  都不用改。`verdict()` 早就回傳 `driver` 和 `pct_7d`，不需要新的計算。
  ⭐ 主人 2026-09-18 在兩個版本並排之下選了標出窗名，而不是只換數字的 `STOP at 99%`：光看
  數字分不出是哪個窗，而且狀態列在同一時刻顯示的是五小時窗的數字。
- **驅動用的表格多兩列七天窗的。** 七天窗的門檻是 `soft_pct_7d` 95 和 `hard_pct_7d` 97，
  不是 75/85。⭐ 五小時窗那兩列現在多了一個職責：它們釘住五小時窗驅動時**不會**出現 `7d`。

**`test_guards.py` 那個比對日誌檔案大小的檢查,換成比對行。** `case_selftests_never_read_the_terminal`
原本比對真實狀態目錄日誌前後的 `len(f.read())`。但這台機器上每一個活著的 session，每一次
Bash 呼叫都會往那裡追加一行 `CMD-ALLOW` —— 所以只要有另一個 session 在工作，斷言就紅，而
訊息還把責任推給 selftest。

⇒ **它不只是吵而已。** 那個檢查排在散文釘子的前一行，所以它一紅就**中止整個檔案**，後面的
斷言根本沒執行 —— 用整個檔案做的突變檢查會讀成「攔下了」，而受測的斷言從來沒跑到。
2026-09-18 量到：連續三次整檔執行，前兩次都死在它上面（105 和 143 bytes），第三次才過。
修好之後連續三次全綠。

- **比對行,並忽略活 session 的工具流量**（`CMD-ALLOW`、`CMD-DENY` —— PreToolUse 每次呼叫
  就寫的那兩種）。視窗期間出現的其他新行一律算失敗，訊息直接印出那幾行。
- ⚠ **刻意接受的殘餘缺口：** 如果某個 selftest 寫的是 `CMD-ALLOW` 或 `CMD-DENY`，它會溜過
  這個篩選。替代方案是原本的大小比對，而它三次裡兩次因為別人的流量變紅，所以什麼都沒守住。
  **一個因為無關原因而紅的檢查不是更嚴格的檢查。**
- ⭐ **篩選器自己在同一次執行裡有對照**：它必須標記一行 `USAGE(...)`，而且必須**不**標記一行
  `CMD-ALLOW`。少了這個，一個什麼都不匹配的篩選器會永遠回報乾淨通過。
- **前綴比對，附集合退路**：日誌實務上只追加，但視窗期間輪替或被截斷會讓 `len(before)` 失去
  意義，每一行舊的都會被當成新的。

**四個突變被預期的斷言殺掉**，外加一個獨立探針。⛔ **那個探針的故事值得讀** ——
`scratch/06-fix-0.60.2/`：

- 「selftest 污染狀態日誌」**不能**注入 `selftest()` 裡面。把 `usage.state_dir` 導向暫存目錄的
  隔離，是在 `if "--selftest"` 那個分支裝的，也就是在那個函式跑**之前**，所以放在函式裡的寫入
  會進隔離區，突變量到的是空氣。
- 更糟的是，「確認探針那一行有寫進去」的那次 `grep`，**比對到的是它自己的指令文字** —— gate
  會把每一個 Bash 指令記進同一個檔案，所以拿字串去搜日誌，等於把那個字串放進日誌。
- ⇒ 忠實的版本把隔離區和檢查**指到同一個暫存目錄**：出貨 selftest 自己寫了 21 行，全部被
  標記，訊息是新的那一句，而且真實日誌零污染。

⚠ **產生的程式裡不要放反斜線。** 第一版探針把換行寫成轉義序列，注入的那一層把它變成真的
換行，檔案就不能解析了，`--selftest` 結束碼 1 —— 被檢查**舊的** `assert rc == 0` 攔下，對
受測的斷言什麼都沒證明。改用 `chr(10)`。

---

## 0.60.1

**hook 在 PACE 命令 agent 宣告收尾,它不該這樣。** 主人 2026-09-17 裁定：**PACE 的意思是
「不要開新的一批」，STOP 才是收尾那一個。** 技能文字一直就是這樣寫的，程式卻不是：那句要求
agent 原封不動印出的確認行是**一個** format string 餵 `v["verdict"]`，所以在 PACE 時它用大寫
命令 agent 印 `PACE at N% - winding down`，並且「用一句話說你**丟掉了什麼**」—— 每一個 prompt
都來一次。

⇒ 那等於把 PACE 當 STOP 在跑，而且它比它牴觸的技能散文大聲。2026-09-17 量到兩次：規則
已經寫在 `dispatch-protocol`、`unattended-work` §17 和機器的記憶檔裡，session 還是提早收尾。
⛔ **重述規則沒有用，要修的是那一行。**

- **兩個判定各有自己的措辭。** STOP 保留原文（`STOP at N% - winding down`、「你丟掉了什麼」、
  逃生口 `- NOT winding down`）。PACE 改成 `PACE at N% - no new batch`，並且明講「在 PACE 你
  什麼都不丟、也不交接，只是不要開新的一批或新的重工作」，逃生口是
  `- starting a new batch anyway`。⚠ 逃生口刻意不含 "winding down" 四個字：否則檢查會被一個
  仍然在畫面上說收尾的字串滿足。
- **確認行的機制留著,只換字。** 要求一行原封不動的輸出，是「它一直在工作」跟「它從來沒收到」
  唯一分得開的辦法。
- ⭐ **畫面和 transcript 由同一個變數餵。** 兩個欄位（`additionalContext` 給模型、
  `systemMessage` 給人）現在共用一個 `ack_line`，所以「畫面叫你等的那一行」不可能再和
  「transcript 被要求印的那一行」漂開。那種漂移從椅子上看不出來：人會在等一個沒有人要求的字。
- **技能的散文也在說反話,一併修好。** `unattended-work` §17 原本寫「判定說 **PACE** 或
  **STOP** 才交接」—— 和 hook 站在同一邊，兩邊一起叫 session 在 PACE 交接。兩個語言側現在都
  明講「⛔ 而 PACE 不是交接」。⚠ 這一條是審查第一輪的阻擋項：程式修好、`PENDING.md` 卻把
  這一半標成 FIXED，而技能還在說反話。
- ⭐ **散文的回歸被釘住了。** `test_guards.py` 既有的 `case_burn_figure_never_winds_down`
  多兩個 FORBIDDEN 樣式（出貨過的原文，英中各一）和一組必須出現的句子，所以技能文字退回去
  會是紅的，不是只有人讀得出來。
- **「batch」綁到「wave」。** `dispatch-protocol` 給 batch 一個較窄的技術意義（主人核可的
  **併發**群組），所以 `no new batch` 可能被讀成「我這一個循序子任務不算」。確認行後面那一句
  現在明講：新的一批指新的派工波或新的重工作，**循序的也算**。
- **檢查是驅動出來的,不是讀原始碼。** selftest 用 PACE（5h 78%）和 STOP（5h 90%）兩份 payload
  實際跑 `on_user_prompt()`，再讀它產生的兩個欄位。⛔ 原本的 `assert "winding down" in src`
  單獨留著會通過，因為新程式的 STOP 分支照樣滿足它 —— 缺陷本來就是一句服務兩個判定。
- **斷言的是整行,不是那個片語。** 比對 `` `PACE at 78% - no new batch` `` 會連判定字和百分比
  一起釘住；而在**兩個欄位**比對**同一個**字串，是唯一釘住那句標題主張的東西 —— 畫面不可能
  跑去等一行 transcript 沒有被要求印的字。
- ⛔ **收尾的指令本身也必須留在 STOP。** 確認行只是標籤：把 PACE 的尾句改成要求 handoff 和
  END THE TURN，上面每一個斷言都還是綠的，傷害卻一模一樣。所以 `END THE TURN` 和 `dropping`
  在 PACE 斷言為不存在、在 STOP 斷言為存在。
- ⛔ **而且兩列都必須真的跑過。** 驅動用的表格少掉 PACE 那一列，上面所有斷言都會通過 ——
  那是第三條安靜的路，和 `usage._relax`、`warned` 標記並列。現在比對跑過的判定集合，
  表格也補了尾逗號，所以刪掉一列不會讓元組退化成它自己那一列。
  ⚠ 重置時間太近（`usage._relax` 放行成 GO）或 `warned` 標記已經寫過，`on_user_prompt()`
  什麼都不印 —— 那不是安靜通過，是 `json.loads("")` 直接拋錯，訊息會指向 JSON 而不是措辭。
  真正守住那條路的是那個陽性對照：`usage.verdict()` 必須先讀成受測的那個判定。
- ⛔ **而畫面那個欄位要自己一行。** 那個線索檢查一開始只讀 `additionalContext`，第二輪量到把
  `seen_why` 改成在**使用者畫面上**下令交接，整套測試照樣全綠。現在兩個欄位都檢查，而且規則
  不同：線索只准出現在 STOP 的 `additionalContext`，`systemMessage` 在**任何**判定都不准有 ——
  那個欄位是給人的一行預期說明，它不下任何命令。
- **兩個散文樣式是刻意收緊的,那是修正,不是疏漏。** 第一版只要 PACE 出現在
  「hand over when the verdict」附近就命中，第二輪量到它**對正確的規則變紅** —— 用最自然的
  寫法寫出來的那一句（"You hand over when the verdict is STOP, not PACE"）。會擋住正確編輯的
  偵測器，比漏掉一個改寫更糟：刪掉那一句本來就有必要句在守，而一次誤紅會讓下一個踩到的人
  直接把檢查刪了。現在除了兩個陽性對照，還有四個**偽陽性**對照一起出貨。
- **必要句那個迴圈會數自己跑了幾次**，而 PACE 的失敗訊息也不再把原因推給燒率行。篩選條件
  一個都沒中的迴圈，什麼都沒斷言卻回報成功 —— 那正是判定集合檢查堵住的同一條安靜的路。
- `dispatch-protocol` 原本寫交接「只由那個『字』觸發」，沒說是哪一個字。現在兩個語言側都
  指名 **STOP**，並明講 PACE 不是。
- **總共八個突變，每一個都被它針對的那個斷言殺掉**，而且每一個都讀 AssertionError 的**訊息**，
  不看結束碼。其中兩個是對 `3e1ee3b` 手動跑的：把 PACE 的字改回從 `v["verdict"]` 組出來、
  把 "winding down" 塞回 PACE 的逃生口。另外六個寫成可重跑的腳本，在
  `Memory/tasks/20260918-092012-pace-says-winding-down/scratch/04-fix/mutate.py`：表格少掉
  PACE 列、把 END THE TURN 和 dropping 塞進 PACE 尾句、讓技能 §17 說回「PACE 才交接」、
  以及在兩個語言各拿掉那一句。
  ⚠ 那個腳本現在也記下兩個會讓突變**看起來像通過**的陷阱：錨點字串含 `\n` 的話，在這個
  倉庫的 CRLF 檔案裡一個都不會中，那個 case 會被跳過；而整個 `test_guards.py` 會在到達散文
  釘子之前，先中止在那個已知的 state-directory log 檔案大小比對上，所以技能的突變直接呼叫
  `case_burn_figure_never_winds_down`。不過那個釘子還是有用整個檔案證明過 —— 第三次嘗試，
  等到那個鄰居安靜的時候。
- `README.md` 兩個語言側都更新了，順手修掉同一段裡過期的門檻數字：那裡寫「PACE 預設 85%、
  STOP 預設 93%」，實際是 `soft_pct_5h` 75 和 `hard_pct_5h` 85，而且範例用的 90% 其實已經是 STOP。

⚠ **`SPENT in ~N min` 那條燒率行是另一件事,不在這個版本裡。**
見 `Memory/tasks/20260914-124312-burn-line-read-as-a-stop-signal/`。

---

## 0.60.0

**一台機器上只有一個 session 的 resume 活得下來,現在每個 session 各有一份。** 整套機制的每一個
產物都是綁在「機器」上的 —— 一個 `resume.json`、一個 OS 排程名稱、一個 auto-arm 冷卻檔、一個失敗
通知,還有「有人活著嗎」這個判斷 —— 所以第二個 session 武裝的時候,會無聲地蓋掉第一個。
**實測於 2026-09-17:** 同一個欄位在三小時內被三個不同 session 輪流搶走,其中一筆記錄同時帶著
一個 session 的任務資料夾和**另一個** session 的工作目錄 —— 那個排程醒來會在錯的專案裡跑。

- **記錄改成 `<state>/resume/<session>.json`。** ⛔ **故意不放進 `state/`**:`prune_state()` 依
  時間清那個資料夾,而 resume 可以對「七天」那個視窗武裝 —— `state_keep_days` 設小一點,記錄就會
  在 OS 排程還掛著的時候被刪掉,排程醒來只會看到 `RUN-ABORT`。
- **OS 排程改名為 `ClaudeDispatchGuardResume-<dir8>-<session>`。** `dir8` 是
  `normcase(realpath(state_dir))` 的雜湊,所以兩個狀態目錄不會撞同一個名字,同一個目錄用不同大小寫
  拼寫也不會認不得自己的排程。
- **武裝的 session id 用傳的,不是用猜的。** 之前 `do_arm` 退回去取「最新的 `state/*.alive`」,
  而那個函式自己的註解就寫著:兩個 session 同時活著的時候會猜錯 —— 正好就是這個功能存在的場景。
- **冷卻檔(spawn floor)也改成每個 session 一個。** 這是單槽問題的第二半:就算記錄和排程名稱都分開了,
  一個機器共用的 300 秒冷卻仍然會讓第二個 session 的武裝直接被擋掉。
- **醒來的判斷改成只問「武裝我的那個 session 還活著嗎」。** 舊的問法是「**任何** session 活著嗎」,
  而 `heartbeat()` 在任何分支之前就會蓋章,所以只要機器上有任何一個 session 就永遠是「有」——
  包括 resume 自己開出來的那個 `claude -p`,最長三小時。⛔ **這放棄了一項安全性:** 你在另一個
  session 工作的時候,背景 resume 可能會跑起來。這是刻意的,由擁有者核准 —— 保留它等於整個功能在
  單機上不存在。界線是武裝時螢幕上那行字、`resume.py --cancel`,以及 resume 只在自己記錄的
  任務資料夾和工作目錄裡動。
- **交接檔裡的「接手」註解可以讓排程不跑。** 接手別人任務的 session 立刻在那份 `HANDOFF.md` 寫
  `⛔ TAKEN OVER <時間戳記> by ...`;排程醒來讀到比武裝時間新的那一行就站下來。⚠ 時間戳記
  **寫在文字裡,絕不用檔案 mtime** —— `git checkout/pull/stash/merge` 會把每個檔案的 mtime 變成現在,
  用 mtime 的話一次 `git pull` 就能讓整台機器的排程全部不跑。⚠ 解析失敗、沒有時間戳記、比武裝時間舊 ——
  一律**照跑**:重做浪費一個視窗,不跑是把工作整個弄丟。
- **失敗通知改成每個 session 一份,而且會全部念出來。** 之前兩個 resume 同一晚失敗只會留下一則 ——
  第二次寫入蓋掉第一次,讀的人再刪掉。訊息現在也會說是**哪一個任務**停了。
- **清理:** 記錄的鬧鐘時間超過整個重試視窗、而且排程器已經不掛著它,就連記錄帶排程一起清掉。
  ⛔ 只用自己記錄裡的名字逐一問(每次約 115 ms),**不列舉整台機器的排程** —— 實測 489 個排程要
  3.7–6.8 秒,而 SessionStart 的 timeout 是 15 秒,**逾時的 hook 是 fail-open**,等於為了打掃把煞車關掉。
- **解除安裝改成依前綴列舉。** 之前只問一個固定名稱,改名之後會把每一個 per-session 排程留在系統裡 ——
  正是那個檔案自己標題寫的風險。
- **交接檔一律要寫「我是誰」。** resume 醒來是全新的 `claude -p`(新的 session id,**不是**
  `--resume` —— 重送對話記錄是 ~95k token/MB 且 cache 完全不命中),所以繼任者只能沿用這份檔案裡
  給的名字。`handoff_warnings()` 沒看到 session id 也沒看到角色名稱時會提醒。⚠ 是警告不是拒絕。
- **兩個先前就存在的缺陷一併修掉:** POSIX 的 `--cancel` 會執行 `atrm -a`,刪掉使用者**全部**的
  `at` 工作(包括這個外掛從沒建立過的);現在只刪記錄下來的那一個編號,`atrm -a` 移到要明講的
  `resume.py --cancel --all`。以及排程指令沒有帶 `--dir`,所以用 `$CLAUDE_DISPATCH_DIR` 的人,
  排程醒來讀的是**預設**目錄。
- **升級不會弄丟已武裝的排程:** 舊的單槽記錄會依它自己記的 session id 搬家;沒有 session id 的
  ⛔ **原地保留**並由 `--status` 回報 —— 幫別人的鬧鐘亂取名字比說「這個要你自己清」更糟。
- ADR:`Memory/tasks/20260917-132015-parallel-per-session-resume/`(兩輪對抗審查,第一輪 REJECT
  五個致命問題,第二輪判定五個都解決、另外找出四個)。九個突變殺過;一個既有檢查抓到這次改動
  自己引入的缺陷 —— 搬遷曾經放在 `main()` 最上面,害得 `resume.py --selftest` 去搬動真實目錄裡
  一筆活的記錄。

---

## 0.59.1

**state/ 目錄無限累積,現在會清。** 每個 session 在 state/ 留一組 per-session 標記檔(`.start`、
`.branch-*`、`.skill-seen-*`、`.warned*`、`.handoff-written`…),session 一結束就沒用了。
`prune_state()` 本來只清其中幾種,漏掉最大宗 —— 光 `.branch-*` 就佔 322 個檔裡的 179 個。現在改成
「除了例外全掃」:state/ 裡超過 `state_keep_days` 天的檔一律依時間清掉,只留兩個例外 —— `.alive`
改用「數量」上限、`.slot*` 完全不碰(那是活的併發狀態,有自己的分鐘級回收)。以後新增的標記種類會
自動被涵蓋,不會再漏。

- **`state_keep_days` 可在 config 設定,預設 7 天** —— 每個安裝都套用、未來持續清理。
- ⚠ 這是「安全邊際」:一個還在跑的 session 的 `.start` 是讓它煞車保持「開」的開關,所以天數必須超過
  單一 session 可能跑的最長時間。7 天就是那個邊際,不是隨便縮的旋鈕。
- ⚠ 跟 `history_keep_days` 一樣「刪除安全」:填字串、負數、0、null 都代表「全部保留」,用
  `usage._days()` 轉換,不列入 NUMERIC_KEYS。
- selftest 驗證:各種舊標記被掃、近期的留著、`.slot*` 不動、`.alive` 依數量、壞設定不刪任何東西;
  三個突變殺過(時間判斷、`.slot` 例外、刪除安全)。實測真實目錄:170 個 >7 天的會清、132 個近期的留。

---

## 0.59.0

**接近 reset 窗口、剩餘額度撐得過時,不再 PACE/STOP。** 舊規則只看固定門檻,所以一個馬上要重置、又還有餘裕的
視窗照樣被暫停 —— 資料上 89% 的暫停是白費的,接近重置（≤60 分）的暫停 100% 都撐過了。現在多一層「投影放寬」:
接近重置時,若整窗燃燒速度顯示剩餘額度撐得到重置,就把 PACE/STOP 放寬成 GO。它「只放寬、永不收緊」。

- **判斷用「整窗錨定」速度,不是短時間尾段速度**(`pct ÷ 視窗開啟至今分鐘數`)。理由是硬性的:每次工具呼叫的煞車
  走 `level()`＝`verdict(cheap=True)`,顯示走完整 `verdict()`,兩者「必須算出同一個詞」—— 尾段速度要 parse 歷史,
  cheap 路徑付不起。整窗速度不需要歷史、永不為 None、對帳戶天生安全。實測(`ab_rate.py`)它比 max(整窗,尾段) 還
  多救回一次白費暫停,危險數同為 0。這偏離了 ADR 的 max(整窗,尾段);見
  `Memory/tasks/20260916-143157-projection-stop-rule/REVISION-whole-anchored.md`。
- **兩個視窗各自的天花板與 horizon。** 5h:距重置超過 60 分不信投影;95% 以上絕不放寬。7d:沒有 horizon 常數
  (整窗速度自動縮放),99% 以上絕不放寬 —— 99 是讓「7d 剩 98%、接近重置 → GO」這個擁有者核可情況成立的最小防線。
- **STOP 被放寬時的 NET 區。** 主 session 繼續做事,但:自動設好續跑、提示每約 10 分重寫 HANDOFF.md、並「拒絕新派工
  (派子代理)」。主 session 自己把一串循序工作做完不算新派工。派子代理會燒掉放寬所仰賴的額度,而續跑不涵蓋進行中的子
  代理 —— 所以擋掉。
- **預設 `soft_pct_5h` 由 70 改為 75。** 每個安裝的 PACE 起點會跟著上移。
- 退休 `_soften_near_reset` 與 `near_reset_min`(舊的 20 分一級軟化,是這個投影的粗略特例);新增 `SEVEN_DAY_SECONDS`
  常數與 `relax_margin`(1.5)、`relax_horizon_min`(60,只限 5h)、`relax_ceiling_5h`(95)、`relax_ceiling_7d`(99)。
- `usage.py --selftest` 新增「cheap/full 同詞」的網格檢查(`level()` 的 docstring 一直承諾、實際卻不存在的那個),
  外加「投影永不收緊」不變式。五個 fail-open 守衛全部以突變殺過(天花板、horizon、survives、cheap/full 分歧、收緊)。
  gate 的 NET 守衛(續跑會設、不會被撤)另以兩個突變殺過。
- ⚠ 可證偽的重新檢討:放寬後若「撞牆」(視窗在重置前真的到頂)會記 log;有撞牆 → 收緊(調高 margin、調低天花板);
  一段時間乾淨 → 放鬆(調低 margin)。先以保守的 margin 1.5 出貨。ADR(兩輪對抗審查)在
  `Memory/tasks/20260916-143157-projection-stop-rule/`。

---

## 0.58.4

**前景長代理期間，用量會凍住,而煞車會 fail open。** 一個監督者派了「一個」跑很久的子代理然後在等,
在子代理回來之前不會觸發任何我們的 hook、也不會寫 ~/.claude.json。於是 watcher 判斷活跡的兩個來源
（`state/*.alive` 和 ~/.claude.json）都在半途過期,watcher 超過 `idle_after_min`（預設 15 分）就
「暫停撈取」—— 而那正是還在燒 token 的時候。⛔ 凍住的數字會讀成「偏低」,所以煞車剛好在它最該作用的
重載期間 fail open。

⚠ 這不是靠「拉長或縮短 API 間隔」能修的。下限 120 秒是量出來的(60 秒會 429、變瞎),而拉長間隔只會
讓數字更舊、更低。缺的不是頻率,是「還在工作」這個訊號。

- `last_heartbeat_min()` 多了「第三個來源」:一個正在進行的派工佔位（`state/*.slotN`）。gate 在派工
  「開始」時寫這個檔、在它的 PostToolUse 移除,所以一個開著的佔位就是「現在有在工作」的證據,中間不需要
  任何 hook。watcher 因此維持「正常的 120 秒節奏」—— 絕不打得更快,所以不會花掉那支端點大約五次的額度。
- ⛔ 以 `slot_ttl_min` 為上限（跟 `claim_slot()` 回收死佔位用的是同一個時鐘）。一個死在 PostToolUse
  之前的派工過了這個時間就不再算活跡,否則一個死掉的派工會讓 watcher 整晚打 API —— 正是 `idle_after_min`
  當初要防的（`Memory/tasks/20260902-082020-stale-slot-after-a-failed-dispatch/`）。
- ⚠ 回傳 0.0,不是佔位的年齡。一個開著、還沒過期的佔位代表「現在」有在工作;它的年齡是代理跑了多久,
  不是「距離上次有人工作多久」。餵年齡回去會讓一個 20 分鐘的代理讀成「閒置 20 分鐘」而照樣暫停。
- 天花板先說清楚:這只拿掉一個「假暫停」,不會讓數字變即時。長代理期間最好也是 120～150 秒的舊,不是 2 分鐘。
- ⚠ 前提:這只對「有在跑 `usage.py --watch`（VS Code 工作）或狀態列」的 session 有用 —— 那個 watcher
  就是這次被解除暫停的計時器。兩個都沒有的話,唯一的刷新路徑是 `keep_clock_running()`,它從 gate hook
  觸發,而 gate hook 在代理執行期間是靜默的,所以數字照樣凍住。修法是跑 `usage.py --watch`。
- `usage.py --selftest` 用「兩個既有來源都過期、只留佔位當變因」把新來源獨立出來測。兩個突變實測失敗
  （拿掉第三來源 → 開著的佔位讀成閒置;拿掉上限 → 死佔位永遠算活跡）。真背景派工不受影響 —— 它本來就被
  `dispatch-protocol` 第 2 條禁止,因為它逃出計帳。

---

## 0.58.3

**0.58.2 的文字叫人刪掉一段它自己的檢查要求保留的話。** `unattended-work` §17 寫著
「規則的唯一一份正本在 `dispatch-protocol`」，而 `case_burn_figure_never_winds_down`
斷言四個技能檔**全部**都要提到這個數字。照著那句話刪掉 §17 那一段，檢查就會失敗——
一條會把守衛絆倒的指示。

- 改成：完整規則和量測在 `dispatch-protocol`，§17 那一段是它的界線那一句，兩邊都要留著。
  英文與中文同時改。

---

## 0.58.2

**`SPENT in ~N min` 那一行把 agent 嚇停了，而且是在用量只用掉 20% 的時候。** owner 回報：
agent 把那個燃燒數字讀成「用量快沒了」，於是預約續跑、收工——判定明明是 GO。

⛔ **根因在提示詞，不在程式。** 剎車讀的是百分比，永遠不讀這個數字，那是 owner 在
2026-08-29 的決定（`Memory/notes/SHELVED-burn-meter.md`：「GO / PACE / STOP 派工或剎車都
不參考這個值」），`usage.py` 裡有檢查釘住它。但 0.56.2 到 0.58.1 的技能寫著
「N is your budget ... write the handover BEFORE it runs out」和「STOP for a new wave」——
**用散文去執行一條程式本身拒絕執行的規則**，而散文才是真正送到 agent 面前的那一半。

⚠ **而且那一行是在視窗剛開的時候叫，不是快結束的時候。** 燃燒速度的起點錨在視窗自己的開窗
時間，所以視窗越年輕，任何花費看起來都越陡。2026-09-14 實測：**用掉 10%、開窗 10 分鐘**
就印 `SPENT in ~90 min`；**同樣 10%、開窗 45 分鐘**，什麼都不印。⛔ 最大聲的地方，
正好是餘裕最多的地方。

- 兩個技能都改寫：**N 只回答一個問題——我接下來要開的這一塊塞得進 N 嗎？** 交接、寫
  `HANDOFF.md`、預約續跑，只由那個「字」（PACE / STOP）觸發。判定是 GO 就繼續做，不管 N 多小。
- `unattended-work` §17 把用量規則**搬出**「context 快用完時的交接」那一節——它被放在一條交接
  指示底下，光是那個位置就在做事，改字改不掉。規則的唯一一份正本現在在 `dispatch-protocol`。
- ⭐ **中文版從來沒有這條壞規則**，所以搜英文句子在半個 repo 裡看起來是乾淨的。現在兩種語言
  都帶著同一條收緊過的規則，漂移補上。
- `test_guards.py` 新增 `case_burn_figure_never_winds_down`：四個技能檔都不准出現六種已經出貨過
  的壞寫法，而且討論到這個數字的檔案必須寫出那句「GO 就繼續做」。三個突變實測都讓它失敗
  （放回英文壞句、拿掉必要句、中文版放回壞句）。
- ⚠ 沒有動 `usage.py`。那一行仍然在 GO 後面掛一個 ⛔，跟同一行的「Headroom available」互相
  矛盾——已經跟 owner 提出，未處理。

---

## 0.58.1

**0.58.0 的 Bash 判斷把「讀」當成「寫」。** 第二輪程式碼審查透過真正的 hook 行程量到：
「指令裡有 `HANDOFF.md`、也有 `>`」這條規則會把 `cat …/HANDOFF.md 2>&1`、`> /dev/null`、
grep 樣式裡的 `>`、heredoc 裡的一句話全部記成「本 session 寫過那個資料夾」—— 於是一次 PACE 的
`Stop` 又安排了一個已完成的任務（與 mtime 那個洞同一種失敗，門變窄了而已）。連本 session 自己的
`state/<sid>.handoff-written` 也被審查者報告裡的 heredoc 塞進一個假資料夾名。

- Bash 的規則改為：`>` 或 `>>`、可有空白與一個引號、**緊接著**以 `HANDOFF.md` 結尾的路徑。
  `test_guards.py` 對六種「讀 / 提及 / 變數」的形狀斷言不記錄，對引號與 heredoc 的寫入形狀斷言記錄；
  突變（放回舊規則）實測失敗於「a Bash command that does not write HANDOFF.md was recorded」。
- GO 的 prompt 取消鬧鐘時，那行「已取消」現在也送到畫面（`systemMessage`）；0.58.0 只給了模型看。
- `state/<sid>.warned` 與 `state/<sid>.handoff-written` 現在與 `.start` 一樣按時間清理；以前永遠不清。
- 文件：PROTOCOL 缺口列、ADR ⟨R2b⟩、一段過期註解。
- ⚠ 仍然看得到的殘餘：記錄的是資料夾**名稱**，另一棵樹裡同名的資料夾、`HANDOFF.md.bak`，都能
  滿足它；ADR 有點名，未關閉。

---

## 0.58.0

**續跑（resume）改由 hook 在回合結束時安排，不再靠 agent 記得。** 2026-09-02 下午，兩台開發機、
同一版外掛：一個 session 在 PACE 寫好 HANDOFF.md 之後又派了一個審查者 —— 自動 arm 掛在 Agent
派遣的 `PreToolUse` 上，所以它被排了續跑；另一個 session 照 PACE 的規則「不開新一波」，寫好
HANDOFF.md 就結束回合 —— arm 的程式碼一次都沒執行，STOP 提示要它手動跑 `resume.py --arm`，
它沒有跑，事後承認是漏掉。⛔ **一個要靠 agent 記得才會發生的步驟，等於沒有那個步驟。**
ADR：`Memory/tasks/20260902-142400-auto-arm-on-stop/ADR.md`（一輪對抗式審查，owner 已決定）。

- `hooks.json` 訂閱 `Stop`。回合結束時，判定為 PACE 或 STOP、而且 task_root 下有一份
  **這個 session 開始之後寫的** HANDOFF.md（mtime ≥ session 戳記、≥ 200 字），gate 就自己
  安排續跑，並在畫面上印一行「已為 `<資料夾>` 安排續跑，幾點喚醒，取消請跑 `resume.py --cancel`」。
  不會阻擋回合結束；沒有 arm 時什麼都不印。
- `UserPromptSubmit` 在 PACE / STOP 也跑同一段：警告之後才寫的 HANDOFF.md，下一個 prompt 就會被安排。
- ⛔ **「本 session 寫的」是記錄下來的，不是用時間推的。** 第一版用「mtime ≥ session 戳記」，
  程式碼審查實測 `git checkout` 會把每一份已追蹤的 `Memory/tasks/*/HANDOFF.md` 的 mtime 變成現在：
  一次 PACE 的 `Stop` 就安排了一個**已完成任務**的資料夾（`fresh=3`，日期最新的那個 —— 正是
  `maybe_auto_arm()` 拒絕的猜法）。時間是 pull / checkout / merge 可以動的代理證據。gate 在每一次
  `PostToolUse` 本來就看得到 Write / Edit 的 `file_path` 與 Bash 的指令，所以現在直接記下
  「本 session 寫過哪些資料夾的 HANDOFF.md」（`state/<sid>.handoff-written`），候選只有那些資料夾，
  再過 `handoff_state()`（存在、≥ 200 字、mtime ≥ 戳記）。⚠ 路徑藏在 shell 變數裡的 Bash 寫入
  看不到（file tool 是文件上的正途）；看不到就不安排並記 log，是安全的方向。
  幾份可用 → 最新的，log 記 `written=N usable=M session=`；⛔ 沒有 session 戳記 → 不安排並記
  `AUTO-ARM-STOP-SKIPPED no session stamp`（ADR 審查 B-2）；沒有記錄到寫入 → 不安排並記 log。
- ⛔ `stand_down_resume()` 的判定表改了一列：**PACE 的 prompt 現在保留鬧鐘，只有 GO 取消。**
  原本 GO 或 PACE 都取消；配上回合結束就 arm 之後，程式碼審查模擬 20 個回合的 PACE session 量到
  **20 次 arm、19 次取消、每回合三行 log、19 個 prompt 印出「已安排」**。PACE 不是「視窗提早重開」，
  它就是正在關閉的視窗；session 活著時鬧鐘是惰性的（`do_run()` 見到活的 session 就退下）。
  結果：第一次 PACE 的回合結束印一行「已安排」，之後靜默（去重），GO 到來時印一行「已取消」。
  取消成功時仍會移除 300 秒的 spawn floor 標記（GO → PACE 五分鐘內回來時需要它）。
  ⚠ 後果說清楚：在 PACE 做完工作就離開的人，會在重置後被喚醒一次去讀一份描述已完成工作的
  HANDOFF —— 與今天 STOP 的暴露相同；畫面那一行與 `resume.py --cancel` 是邊界。
- 留下的檢查（`test_guards.py::case_arm_on_stop`，用記錄器取代 `subprocess.Popen` 與
  `resume.do_cancel`，不會真的登錄或刪除 OS 排程）：mtime 很新但本 session 沒寫過的 HANDOFF.md →
  靜默、log 記「no HANDOFF.md write observed」；Write 的 PostToolUse 會記錄資料夾，Bash 重導向也會，
  不相關的 Write 不會；GO 靜默；PACE 的 `Stop` → 安排最新的**有記錄**資料夾、畫面提示、
  log 帶 `written=2 usable=2`；同一目標只一次；有記錄但過期 / 太短 → 靜默且 log 說明；沒戳記 → 靜默且 log；
  PACE 的 prompt 也安排；掃描根目錄取 session 開始時的 cwd；PACE 的 prompt 保留鬧鐘；GO 的 prompt
  取消並清 floor；下一次 PACE 回合結束能重新安排。突變檢查（五個）見 progress.md。
- ⚠ 這個改動看不到的事：`Stop` 在使用者中斷時不會發出（下一個 prompt 會補上）；兩個 session 共用
  一棵工作樹時，各自只會安排自己寫過的 HANDOFF.md（記錄是 per session 的）；`Stop` hook 是同步等待的，
  透過 `run.sh` 實測每個回合結束約 **1.0 秒**（與本外掛每一次工具呼叫的 hook 成本相同）。
- 需要 Claude Code 2.0.56 以上（既有的最低版本）；`Stop` 事件在該版執行檔中已存在（實測）。

---

## 0.57.0

**燃燒率的歷史把兩個帳號混在一起，而事後沒有任何東西能把它們分開。** 2026-09-02 實測：
兩個 Claude 帳號的五小時視窗重置時間只差 **0.081830 秒**，歷史篩選的容忍度是一秒
（而且 `stamp()` 本來就四捨五入到秒），一列歷史又沒有記帳號 —— 所以兩個帳號的列落在同一個
桶裡。當天的真實歷史已經混了：同一個五小時視窗裡的十三列，七日值出現三個不同的數字，
這在單一帳號裡不可能發生。那次運氣好，新帳號的百分比比較高，所以速率看起來合理
（畫面 0.600 %/min，切換後的列單獨算是 0.653）；反過來會變負數而安靜地變成 `--`，
高很多則會顯示一個大而假的速率，沒有任何提示。

- **每一列歷史現在多一個欄位 `acct`**：`~/.claude.json` 的 `cachedUsageUtilization.accountUuid`
  —— 它就放在 Claude Code 自己快取的數字旁邊，所以不必問「現在是誰登入」。⚠ 只拿它當標籤，
  永遠不拿它的數字（實測那個區塊的 `fetchedAtMs` 落後二十一分鐘）。讀不到就是 `null`，
  不猜。⛔ `userID` 不是帳號 —— 同一台機器兩個帳號實測 `userID` 相同、`accountUuid` 不同，
  它跟的是機器。
- **`_burn_rate()` 拒絕混算**：一列只有在它的 `acct` 已知、目前帳號已知、而且兩者相等時才保留。
  任一邊未知就丟掉。舊的列沒有 `acct`，所以會被丟掉 —— 這是正確的，不是退化。
  ⚠ **接受空白**：切換帳號後，儀表最多 `burn_window_min`（預設 10 分鐘）顯示 `--`。
  那是誠實的答案，比一個錯的數字好。不要拿沒標籤的列來墊 —— 那個墊法就是這個 bug。
- **切換說一次**：`token_usage.json` 也記 `acct`；前後兩次抓取的帳號都已知且不同時，
  在 state 目錄那份 `dispatch_gate.log` 寫一行 `ACCOUNT-SWITCH <前 8 碼>.. -> <前 8 碼>..`。
  未知→已知不算切換，同一次切換不會寫兩次。否則空白的儀表跟壞掉的儀表在畫面上長得一樣。
- 留下的檢查（`usage.py --selftest`）：那次碰撞本身做成 fixture —— 兩個帳號、重置差 0.08 秒、
  兩邊的列在同一個檔案裡，速率必須只從 A 的列算出（A 單獨 1.000 %/min；混算會是 3.500，
  是一個錯的數字而不是空白，所以突變檢查看得到）；沒標籤的列被丟掉；什麼都不剩時給空白而不是
  錯數；每一列新寫入的都帶標籤；切換只記一次。拆掉帳號過濾後實測失敗於
  `rows from two accounts were mixed into one rate: got 3.500 %/min, expected 1.000`；
  拆掉寫 `acct` 那一行後實測失敗於「每一列新寫入的都帶標籤」那一項。
- 「燒錄數字不進 GO / PACE / STOP」那條釘住的檢查照舊通過。
- ⚠ 「最多空白 `burn_window_min` 分鐘」只對預設的**尾端基線**成立。`burn_window_min` 設 0
  時（或任何視窗的前 `burn_window_min` 分鐘內），基線是視窗自己的起點 `(opened, 0)`，
  不看任何一列，所以切換後照樣有數字 —— 對現在登入的帳號而言那是正確的，但不會空白。
- ⚠ 這個修正看不到的東西：標籤只跟 Claude Code 自己寫入 `cachedUsageUtilization` 的時間一樣新
  —— 在那次寫入之前抓到的數字會被貼上**前一個**帳號的標籤，而且會被保留、拉動前一個帳號的速率，
  最多 `burn_window_min`（審查實測：一列這樣的資料把 B 的速率從 0.249 拉到 0.555 %/min）。
  `$ANTHROPIC_TOKEN` 設定時，數字屬於 token 的主人而 profile 不認識他，所以標籤一律「未知」、
  儀表在尾端基線上空白（與 `_account_ids()` 同一個決定；審查第一輪找到的阻斷項，本版已修）。
  `CLAUDE_CONFIG_DIR` 設定時，標籤跟著它走而憑證檔路徑寫死在 `~/.claude/`，兩者可能來自不同
  profile（既有問題，本版只點名）。舊的歷史列永遠不會有 `acct`，不會被修補（owner 決定）；
  Fable / scoped-window 的邏輯完全沒動（owner 於 2026-09-02 接受目前行為）。
- README（兩種語言）的歷史列範例多了 `acct`。

---

## 0.56.2

**0.56.1 那段「指名佔位者」的拒絕訊息，本身可以讓拒絕消失。** 0.56.1 的審查
（`Memory/tasks/20260902-082020-stale-slot-after-a-failed-dispatch/agent-01-adversarial-review.md`）
量到：`slot_ttl_min` 設得夠大時，`held_slots_note()` 裡的 `time.localtime(started + ttl * 60)`
拋出 `OSError(22)`，而那個呼叫就寫在 `deny()` 的參數列裡 —— `main()` 最外層的處理器吞掉例外、
以 0 結束、stdout 什麼都沒有。⛔ **一個什麼都不印的 hook 等於批准。** log 寫著
`DENY(slots-full)`，派工照樣過。為了讓拒絕更安全而加的那幾行字，正是讓拒絕消失的那幾行。

- 那個 note 現在走 `safe_held_slots_note()`：任何例外都換成空字串，並在 gate log 寫一行
  `HELD-NOTE-FAILED <exception>`。拒絕一定會印出來；note 是選配。note 空白時，拒絕訊息改說
  「佔位者列不出來，gate log 有 HELD-NOTE-FAILED 說明原因；位子仍在 N 分鐘後自行清除」，
  而不是「見上方時間」配三行空白。
- ⛔ **同一類的第二個洞，審查在本版找到、本版修掉：`slot_ttl_min` 填錯型別也會放行。**
  `"abc"`、`null`、`"30"`、`[30]` 都讓 `claim_slot()` 在 `cfg["slot_ttl_min"] * 60` 拋
  `TypeError` —— 比 note 更早、在拒絕之前 —— 行程什麼都不印，派工被放行；`false` 或負數則
  每一次派工都回收所有位子，等於併發上限關掉。`gate_config()` 現在對三個數字鍵
  （`slot_ttl_min`、`approval_ttl_min`、`max_slots`）做型別檢查：
  能解析的字串保留、其他一律回到預設值，並在 gate log 寫 `CONFIG-IGNORED(<key>=<value>)`。
  ⚠ `max_model_price` 刻意不在內：它自己有解析規則（接受模型名稱、`null` 等於關閉、
  打錯字時 fail-open 並記 `MODEL-PRICE-LIMIT-UNKNOWN`），`test_guards.py` 釘住這三件事。
  ⛔ 第二輪審查再量到一個：`max_slots` 是 `1.5` 這種正數但非整數時，`range(1.5)` 在佔位與
  釋放兩條路都拋 `TypeError` —— 有併發核准時派工被放行，而且之後再也沒有位子被釋放。
  `max_slots` 現在必須是整數，否則回預設值並記 log；lifecycle 檢查在 `max_slots: 1.5` 下
  透過真正的行程走一次 `PostToolUseFailure`，位子必須被放掉。
- ⭐ `dispatch-protocol` skill 多一段：`--verdict` 那一行同時說「照目前速度，視窗在 N 分鐘後
  用盡，比重置早 M 分鐘」。N 就是預算 —— 把剩下的工作塞進去，在它用完之前寫好交接；
  不要自己算，照那一行印出來的數字行動。（owner 於 2026-09-02 要求，因為這個判斷在本版的
  開發過程中真的救了一次。）
  `test_slot_lifecycle.py` 用六個壞值逐一透過真正的 hook 行程派工，判定都必須是 `deny`，
  而且活著的位子不能被回收。拆掉型別檢查後實測失敗於 `FAIL-OPEN: ... slot_ttl_min='abc'`。
- `--selftest` 多一項：`slot_ttl_min = 1000000000` 時裸的 `held_slots_note()` 必須拋
  `OSError`（否則這項檢查就沒在注入任何失敗），包過的版本必須回空字串並留下那行 log。
  拆掉 `try` 後實測失敗，失敗訊息是 `OSError: [Errno 22] Invalid argument`，不是 `AssertionError`。
- `Tools/Debug/test_slot_lifecycle.py` 多一段：slot0 被佔住時，把
  `{"slot_ttl_min": 1000000000}` 寫進沙盒的 `config.json`，再透過**真正的 hook 行程**派工一次，
  判定必須仍然是 `deny`，而且 log 裡必須有 `HELD-NOTE-FAILED`。⚠ 這裡 `None` 就是 fail-open，
  所以在讀判定之前先以那個名字斷言它。拆掉 `try` 後實測失敗於
  `FAIL-OPEN: the gate printed nothing with slot_ttl_min huge - the dispatch is allowed`。
- ⛔ **最低 Claude Code 版本：2.0.56。** 那是第一個認識 `PostToolUseFailure` 的版本；
  更舊的版本遇到一個不認識的事件名稱，會把該外掛的**每一個** hook 安靜關掉（審查以
  2.0.30 / 2.0.55 / 2.0.56 做最小對照實測）。寫進 `README.md`（兩種語言）與
  `plugin.json` 的 `description`。`install.py --status`（`/dispatch-guard:status` 跑的就是它）
  現在讀 `claude --version`：低於 2.0.56 印 ⛔ 並把 OVERALL 判成 not live；讀不到或看不懂
  一律「unknown」，不會當機、也不會假裝 OK。`test_install.py` 留下比較的檢查：
  2.0.55 → OLD、2.0.56 → OK、2.1.258 → OK、垃圾 / 空字串 / 找不到 `claude` → UNKNOWN。
- `PROTOCOL.md` 第 95 行那一列改成和第 42 行一致：gate 現在有註冊 `PostToolUseFailure`，
  但那個分支只釋放位子並在 `progress.md` 記 `FAILED:`，wind-down 在那裡仍然不會發出。
- 剩餘缺口寫寬：不只「整個 turn 死掉」—— 一個 `subagent_type` 無效的 `Agent` 呼叫，
  兩個終止事件都不會發出，而 turn 照樣繼續。兩種情況都要等完 `slot_ttl_min`。
- 已知但沒修（另開任務）：`test_resume_cancel.py` 寫 703 bytes 進真正的 state log，
  落在 `test_guards` 的視窗裡，所以 `test_all.py` **第一次**跑可能 11/12、之後乾淨。
  記在 `Memory/tasks/20260902-103321-slot-fail-open-and-account-mixing/progress.md`。

---

## 0.56.1

**「已經有 1 個 sub-task 在跑」現在會說出那是誰、跑多久了、幾點自動放掉。**
2026-09-02 在另一台開發機量到：第一次派工被 API 529 打死，`PostToolUse` 沒發生，
那個位子沒被釋放；之後每一次派工都被拒絕；`ListAgents` 顯示零個 agent 活著；
那個 session 判斷紀錄是假的 —— 判斷正確 —— 然後**手動刪掉本外掛自己的強制狀態檔**。

那個位子本來 30 分鐘後（`slot_ttl_min`）會自己被回收，但拒絕訊息從來沒說過這件事。
⇒ **一個看不到盡頭的等待，讀起來就是一個壞掉的 gate。**

- 拒絕訊息現在逐行列出每一個被佔用的位子：desc、派出去的時間、已經過幾分鐘、
  以及「幾點會自動回收」的實際時鐘時間。
- 訊息明講：如果那個派工已經死了，這裡不是卡住，等到那一分鐘再派一次就好；
  ⛔ **不要為了繞過這個拒絕去刪 slot 檔** —— 刪到一個還活著的，同一個位子會被發兩次。
- ⭐ **而且根因不只是訊息：失敗的工具呼叫發的是 `PostToolUseFailure`，不是 `PostToolUse`。**
  外掛以前只訂閱後者，所以**每一個失敗的派工**都會佔著位子直到 30 分鐘 TTL 到期 ——
  不只是被回報的那個 529。2026-09-02 對 Claude Code 2.1.251 實測：一個會失敗的 Bash 呼叫
  只發出 `PreToolUse` 與 `PostToolUseFailure`，兩者帶同一個 `tool_use_id`，
  `PostToolUse` 完全沒有出現。
  ⇒ `hooks.json` 現在訂閱 `PostToolUseFailure`，gate 在那個事件上釋放位子，
  並在 `progress.md` 記一行 `FAILED: <錯誤訊息>`。
- ⚠ 剩下的缺口寫清楚：如果整個 turn 死掉（API 錯誤打死的是父 session，不是那個工具呼叫），
  沒有任何事件會發出來，那個位子仍然要等 `slot_ttl_min`。這正是上面那段拒絕訊息在講的情況。
  ⚠ **（0.56.2 補充）不只這一種。** 一個 `subagent_type` 無效的 `Agent` 呼叫，**兩個**終止事件
  都不會發出，而 turn 照樣繼續（2026-09-02 實測）。兩種情況都要等完 `slot_ttl_min`。
- 新增檢查 `Tools/Debug/test_slot_lifecycle.py`（進 `test_all.py`，現在 12 項）：
  用真正的子行程跑一遍 allow → 被佔用 → 拒絕時指名 → 失敗時釋放 → 再次 allow。
- 回收機制、TTL、原子佔位都和以前一樣。

---

## 0.56.0

**三輪審查通過的那份 ADR，進實作了。** 中心判斷：提醒是建議，模型可以忽略，
所以對抗用量上限的保證必須是 gate 自己做的事 —— arm 一個 resume ——
而那個 arm 不可以先依賴模型做了什麼。

- ⭐ **提醒現在從「每一次工具呼叫」那條路發出。** 2026-08-31 實測：183 次 Read、
  172 次 Write、36 次 Bash、**Agent 零次**，燃燒期間沒有任何使用者輸入 ——
  而舊的兩個觸發點正好是「派工」和「使用者打字」。gate 收到了那些呼叫的每一個，
  然後提早離開。這台機器上所有 gate log 裡，`USAGE(` 出現零次。
- ⛔ **它是「組合」進去的，不是插在前面。** 一次 hook 只能印一個物件，而上面那些分支
  各自 `return` 自己的 —— 插在前面會跳過 `cmd_guards.after_command`（分支紀錄）
  和 `note_skill`（skill 標記），而那兩個正是別的守衛拒絕派工的依據。
- ⚠ **每個等級、每個 agent 只講一次，而且金鑰是 `agent_id`。** 子 agent 的 payload
  帶的是父層的 `session_id`（`transcript_path` 也是）—— 兩者都分不出來。
  ⭐ harness 自己提供 `agent_id` 就是為了這件事。
- ⭐ **沒有派工也能 arm：gate 自己寫一份 handoff**，寫到
  `<state>/handoffs/<session>/`。⛔ **寫進外掛自己的狀態目錄，不是你的 repo** ——
  沒有 marker 的專案裡 `repo_root()` 會跟著 `cd` 跑，所以「一個檔案」會變成
  N 個目錄裡的 N 個檔案。⚠ 它帶一行橫幅說明「這不是 agent 寫的」：實測過，
  一個 390 位元組的毘背檔會通過所有機械檢查，**那行橫幅是唯一分得出來的東西**。
- ⛔ **round 3 的 blocker：`os.chdir` 以前會把整個 resume 靜悄悄弄不見。**
  它在 `resume.py:610`，而所有失敗處理在 `:687`–`:697` —— 目標不在了就拋
  `FileNotFoundError` 從中間逃走：沒有 `resume_failed.json`、沒有重試、沒有取消。
  ⇒ 現在有護欄，依序退到 session 的 cwd、任務資料夾、handoff 自己的目錄，並且記一行。
- ⭐ **`--arm` 現在記錄 SessionStart 的 cwd，不是 STOP 當下的。** payload 的 cwd 會跟著
  Bash 的 `cd` 跑，拿錯的那個會把工作在錯的樹裡叫醒，而且是靜悄悄地。
  ⭐ `<sdir>/state/<sid>.start` 本來就存在、本來就會被清，而它的內容從來沒有人讀。
- ⭐ **arm 的觸發條件抽成一個函式 `arm_trigger()`** —— 下一個判斷（NO-DATA）如果改它，
  只要改那一個地方。
- ⚠ **誠實的缺口，寫進 PROTOCOL.md**：`PostToolUse` 對「失敗的」工具呼叫不觸發
  （提醒放在 `PreToolUse` 就是為了這個）；而 `<state>/handoffs/` 目前沒有任何東西會清。

---

## 0.55.0

- ⭐ **圓點後面補一個空格,前面維持貼齊。** emoji 佔「兩格」,終端機會把它畫進第二格 ——
  所以 `16:31:41🟢5h` 讓圖示壓在 `5` 上面。⚠ 前面補空格會抵消「貼齊」的用意;
  後面補一格只花一欄就解決碰撞。
- ⛔ **`_bar_col()` 以前數的是「字元」不是「欄」**,所以 head 只要帶了 emoji,它回報的位置
  就比眼睛看到的少一欄 —— 而 `_second_row_indent()` 拿它去跟「數欄」的 `_visible_len()` 比。
  ⇒ 兩者剛好差圖示那一格,所以對齊檢查會對一列**其實對齊**的畫面說「沒對齊」。已改成數欄。
- ⭐ **`SLEEP` 這個「字」換成 💤**,和判定圓點同寬。⭐ 這是**拿掉一個特例**而不是加一個:
  一個「字」需要左右各一個空格才讀得出來,一個兩格寬的圖示就坐在每個判定圖示坐的位置。
  ⚠ 字型疑慮是真的,而且是**用量的解決的**:這個 repo 記錄過 emoji 可能畫不出來
  (`7️⃣` 完全沒東西、`🔥` 變成彩色方塊),所以判定狀態才用幾何符號。
  ⇒ 擁有者把 🟢 ⚪ ⚫ 💤 🌙 並排印在那台要畫它的終端機上,五個都正常。
  ⭐ 那是唯一能了結字型問題的測試,而且它勝過推論。⚫ 留作幾何後備。
- ⭐ **新增 `usage.level()`:只回判定的「字」,而且便宜。** 實測同一台機器:
  `verdict()` **28.99 ms**,`level()` **0.471 ms** —— **便宜 62 倍**,而且回同一個字。
  ⛔ 它是一個**參數,不是第二份實作** —— 門檻、重置算術和 7d 規則夠微妙,兩份就是兩次走鐘的機會。
  ⚠ 第一次改的時候我把整個區塊都關掉了,連門檻計算也一起,那會讓它永遠回 GO;
  只能關那兩個貴的呼叫,而且**要一起關**,因為兩個都會重跑 `_burn_rate`。

---

## 0.54.1

- ⛔ **`resume.py` 的紀錄寫在沒有人找得到的地方。** 0.52.1 給 gate 的 logger 加了第二個
  「不會移動」的目的地,但漏掉了 resume.py 自己那個 —— 而它寫的是 `os.getcwd()`,
  也就是「排程器剛好從哪裡啟動」。⇒ 每一行 `ARMED` 和 `RESUME` 都落在其他紀錄不在的地方。
  由審查發現。
- ⛔ **而且它寫「第一個成功的」,不是「兩個都寫」。** 那個迴圈成功之後就 `return`,
  所以第二個目的地是「備援」而不是「副本」—— ⚠ 而 docstring 寫著「and to a fallback」,
  那個 tuple 卻只有一個元素,所以連備援都沒有。**只在另一個壞掉時才出現的副本不是稽核紀錄。**
- ⚠ **檢查的失敗訊息本身也修了。** 第一版直接 open 檔案,所以變異被抓到的時候丟的是
  `FileNotFoundError` 的堆疊,不是一句話 —— 而我自己用 grep 找 `AssertionError` 就漏看了。
  ⭐ 一個失敗訊息需要解碼的檢查,是一個會被誤讀的檢查。

---

## 0.54.0

三個由擁有者當場發現的量測缺陷,全部是「不知道」和「量出來是零」被混為一談。

- ⛔ **Burn 在安靜的時候變瞎,而那正是它該說話的時候。** `_burn_rate()` 的最後一行是
  `if rate <= 0: return None`。2026-09-01 12:48 實測:基準列(12:37,32%)就在那裡,
  live 值也是 32%,差值 0 ⇒「算不出來」⇒ 畫成虛線。
  ⭐ **零是量出來的結果,不是量不出來。** 現在只有「下降」才回 `None` —— 那才是真的
  未知(視窗在量測中間翻頁,或拿過期讀數比對現值)。安靜的時段畫成**滿格 + `.00%`**,
  而滿格的意思本來就是「視窗會比你的額度先重置」。
- ⚠ **`burn_triple()` 和 `_burn_part()` 各自又把 0 和 None 併回去一次**(`if rate else 0`、
  `if rate:`)。⇒ 兩處都改成 `is not None`,否則修好的區分會在下一個函式被抹掉。
- ⭐ **歷史紀錄多了「心跳列」。** 以前只有「數字有動」才寫一行,所以安靜的時段什麼都不寫,
  而一個空隙有兩個時間戳分不出來的原因:**沒有花掉**,或**沒有人在看**(機器關了、
  客戶端關了)—— 而配額是整個帳號共用的,別的座位可能在那段空隙裡花掉了。
  ⛔ 第二種會**低估**速率,那是危險的方向。⇒ 至少每 `burn_window_min` 寫一行,
  空隙就變成「由時間流逝記錄下來的證據」,而不是「要有人抓到的事件」。
  ⚠ 成本有上限:最壞每 10 分鐘一列,而 `history_keep_days` 本來就會整檔按天數清掉。
  ⭐ 這個修法**是程式碼自己的註解在它存在之前就寫好的**,結尾寫著「Not built」。
- ⛔ **視窗剛重置就轉黃。** WARN 那一層是 `pct > time_pct`,沒有任何餘裕 ——
  剛重置完 `time_pct` 趨近 0,所以**花掉第一個百分點就一定黃**。實測 7d 重置後幾分鐘:
  1% 對上 0.48%。而 7d 的時鐘每分鐘只走 0.0099%,所以 1% 會黃上約一百分鐘。
  ⇒ 新的 `colour_warn_margin_pct`(預設 **5** 個百分點)。⚠ 用「百分點」不用「比例」,
  因為對著趨近 0 的基準算比例正是壞掉的原因。上面兩層門檻負責「單純很高」的情況;
  這一層只負責視窗的前中段。
- ⭐ 三個都做了變異檢查,而且三個都有各自的失敗訊息:`AssertionError(None)`、
  `the heartbeat is not firing`、`4 points ahead is inside the deadband`。

---

## 0.53.2

- ⛔ **裸檔名那條規則誤報了,而且是在擁有者的畫面上。** 一份審查提示詞裡有這句散文:
  「write a `HANDOFF.md` into the owner's repository, unasked」—— 那是在**描述**建檔,
  不是在**指示**建檔,而守衛據此警告子 agent 弄丟了報告。⚠ 誤報花掉的正是這個守衛
  唯一的預算:信任。
- ⭐ **修法是排除清單,不是砍掉整條規則,而這是量出來的:** 拿這個 repo 自己的工作單測,
  裸檔名那條找到 **5 個真的報告檔**（`agent-01-implement.md` 之類）,對上這 1 個誤報。
  砍掉整條規則是拿 5 換 1。
- ⚠ **排除只作用在「裸檔名」那條分支。** `Create Memory/tasks/x/HANDOFF.md` 寫了路徑,
  那是真的指示,照樣算數;一個句子裡的裸 `HANDOFF.md` 沒有任何東西可以消歧義。
  清單:`HANDOFF.md`、`PROTOCOL.md`、`README.md`、`CHANGELOG.md`、`CLAUDE.md`、`AGENTS.md`
  —— 都是這個 repo 一天到晚在散文裡提到的文件,永遠不會是某個子任務的報告。

---

## 0.53.1

- ⛔ **0.52.1 造成的回歸，由擁有者發現：檢查會把資料寫進「真的」狀態目錄。**
  0.52.1 之後 gate 的紀錄同時寫到 `usage.state_dir()`，而 `dispatch_gate.py --selftest`
  跑的是真正的決策路徑 —— 所以**每跑一次測試套件，就有 45 行 `DENY(ultracode)`
  進到擁有者自己的紀錄檔**。擁有者問的是「這個 session 沒有開 ultracode 啊?」——
  他是對的，那些行不是他的 session 產生的。
- ⚠ **一個會污染自己要保護的證據的檢查，比沒有檢查更糟。** `--selftest` 現在在進入點
  把狀態目錄導到一個隔離的暫存目錄。
- ⛔ **導向放在「進入點」，不是放在 `selftest()` 裡面**，而這一點是量出來才知道的：
  那個函式有一半是在它自己的 `try/finally` **之後**才跑的 —— 包含產生那些行的 ultracode
  區段。只包住 try 的導向剛好會漏掉它們。
- ⭐ 新增的檢查會在子行程裡解析「真的」狀態目錄，因為 `load_gate()` 會在模組上換掉
  `usage.state_dir` —— 那正是其他案例需要的，也正是會把這個污染藏起來的東西。
  變異檢查：把隔離拿掉，檢查就以「a shipped --selftest wrote into the REAL state
  directory: 108 bytes」失敗。

---

## 0.53.0

- ⛔ **這個外掛印過最有自信的一句錯話刪掉了：「`7d 89% but it resets before this 5h window
  ends - IGNORE, not a constraint`」。** 它叫擁有者忽略當下唯一擋得住工作的那個視窗。
- ⚠ **那條規則問錯了問題。** 它問「這個視窗會不會比我早重置」，⭐ 該問的是
  「**它的剩餘額度撐不撐得到那個時候**」。2026-09-01 在擁有者自己的帳號上實測：
  7d 89%、剩 11%、距離重置 71 分鐘、每分鐘燒 0.30% —— **37 分鐘就燒完**。
- ⛔ **而且舊規則是另一個既有機制的粗糙翻版。** 「這個數字馬上要被清掉，所以可以原諒」
  正是 `_soften_near_reset()` 在做的事，而且它是按「離重置多近」逐視窗判斷。
  ⇒ 舊規則**刪掉**，不是修：只要還沒翻頁就算約束，高不高由門檻決定，
  快重置了原不原諒由 softening 決定。
- ⭐ **resume 的等待目標也跟著修好了，而且這一項有時間可以量：** 5h 0%、7d 99%、
  7d 三十分鐘後重置的情況，舊行為會把 resume 排在**兩小時後**的 5h 重置 ——
  比真正解除封鎖的時刻晚了 **90 分鐘**。現在排在 7d 重置。
- ⚠ **留下來的邊界，寫出來而不是藏起來：** softening 是一個「時間」門檻
  （`near_reset_min`，20 分鐘），不是算術。所以一個在 20 分鐘內、但還是會先燒完的視窗，
  會被放寬一級。⭐ 舊規則是「整個忽略」，新規則最多「差一級」。
- ⚠ 5h 自己的算術**一個地方都沒有改**。擁有者提出「5h 應該以 7d 的重置時間為準」之後
  自己推翻了它 —— 實測六次 5h 重置，7d 一次都沒有跟著動，兩個視窗互相獨立，
  所以 5h 的投影和標記必須用 5h 自己的時間。

---

## 0.52.1

- ⛔ **gate 的紀錄現在寫兩份，而該讀的是第二份。** `repo_root()` 從 payload 的 `cwd` 往上找
  `CLAUDE.md`、`AGENTS.md` 或 `.git`；三個都沒有的專案會直接落回 cwd 本身 ——
  而 Bash 的工作目錄會被 `cd` 帶著跑。⚠ 2026-09-01 實測：一個 session 的紀錄變成
  **四個資料夾裡的四份殘骸**，每一份旁邊還多一個 `.claude/`，而真正出事的那一小時，
  在所有人會去看的那個位置看起來是空的。
  ⇒ 每一行同時寫進 `<state>/dispatch_gate.log`，那個位置不會動。
- ⭐ **這是後面每一步的前提。** 沒有一份不會移動的紀錄，「守衛沒響」和「守衛響了但寫到別的
  地方」在畫面上一模一樣 —— 而這正是這個外掛存在要防的那種失敗。
- ⚠ 兩個目的地互相獨立：一個寫失敗不會讓另一個也不寫。⭐ 每個 repo 自己那一份留著，
  因為那是人第一個會看的地方。
- ⚠ `usage.state_dir()` 可能什麼都回不出來，而 `os.path.join(None, ...)` 會從 logger 內部
  拋 TypeError —— 那會炸掉這個模組每一條失敗路徑都依賴的呼叫。已經擋掉，模組自己的
  `--selftest` 就走到過那個狀況。
- ⭐ 檢查做了變異：把 state 那個目的地拿掉，檢查就以「the state copy missed the line」失敗；
  另外還斷言「root 跑掉的時候，那份固定的副本照樣收得到」。

---

## 0.52.0

- ⭐ **這一列的五項修改，全部是擁有者指定的（2026-09-01）：**
  1. **圓點移到時間戳記和 `5h` 中間，貼齊、兩邊都不留空格**，取代原本那兩個空格。
     ⚠ 但**閒置時那裡是 `SLEEP` 這個「字」不是一個符號** —— `07:26:12SLEEP5h` 讀不出來，
     所以是字的時候兩邊各留一個空格。這是指令沒有涵蓋、但照做會壞掉的情況。
  2. **每個視窗的重置時間，放在它自己的剩餘時間後面加括號**：`21% 4h11m(16:29)`。
     ⚠ 以前只有一個時間掛在整列最後面 —— 看到兩個剩餘時間、一個時鐘時間，
     讀的人分不出那個時鐘時間屬於哪一個視窗。
  3. **7d 只有在「不是今天重置」的時候才標星期**：今天是 `(13:29)`，明天是 `(Wed 14:11)`。
     ⚠ 5h 永遠不標 —— 它到不了明天。
  4. **Burn 的 `/m` 拿掉**，只顯示 `.30%`。⚠ **單位是「每分鐘」，現在只寫在說明文件裡。**
  5. **結尾那兩個空格保留。** ⛔ 它們不是留白，是擋游標方塊用的，檢查斷言的是位元組。
- ⚠ **順帶說明一件量出來的事：畫面上的重置時間沒有錯。** 擁有者提到 5h 應該顯示 1h12m，
  但 API 自己回的就是兩個不同的時間（5h → 15:59:59，7d → 12:59:59）。
  ⛔ **不過「煞車時機會算錯」是對的** —— 錯的是 7d 那條 `IGNORE` 規則，不是顯示。
  那條規則另外處理。

---

## 0.51.5

- ⭐ **`Ctx` 改名成 `CT`，兩個字母，這樣就結束了。** 擁有者的決定，而且它比前面兩版都對：
  `CT ` 在圖表前面佔 3 欄，和 `5h `、`7d ` 完全一樣，所以這個段落**不管在第幾行**都落在第 3 欄。
  ⇒ 空格永遠留著，不用看行數，也不用算任何東西。
- ⛔ **`_tighten_extras()` 和它的正規表示式整段刪掉。** 0.51.4 那套「有第二行才拿掉空格」
  的邏輯不需要存在了 —— ⚠ **四欄沒有辦法對齊到三欄**，這才是真正的問題，前面兩版都是在
  繞過它，而不是解決它。
- ⚠ **失敗的兩次都留在紀錄裡**（0.51.2 補第一行 → 被 harness 剪掉；0.51.3 一律不留空格 →
  一行的時候標籤黏在自己的圖表上），而且檢查裡也留了斷言，所以不會再走回去。
- ⭐ **狀態列和 VS Code 監看工作是同一段程式**（`_line_parts`），所以兩邊一起改到，
  兩邊都實測過：狀態列兩行都在第 3 欄，監看工作兩行都在第 13 欄（它的時間戳記佔前面）。
- ⚠ README 的兩種語言、範例行、表格欄名都跟著改。`longCtxCost` 沒有動 ——
  那是 harness 自己的識別字，不是這個標籤。

---

## 0.51.4

- ⭐ **`Ctx` 後面那個空格，只在「有第二行」的時候才拿掉。** 0.51.3 一律不留空格，
  結果在「全部塞得進一行」的時候變成 `Burn ... Ctx░░░░` —— 標籤和自己的圖表黏成一團。
  ⚠ 那個空格在一行的情況下是有用的：`Ctx` 在行中間，空格是唯一把標籤和圖表分開的東西。
  ⇒ 現在一行保留、兩行才拿掉，因為只有第二行需要用那一欄去換對齊。
- ⭐ **判斷是純算術的，沒有寫死任何段落名稱**：「這個圖表是不是剛好比上面那個右一欄，
  而且前面有一個空格可以讓？」新的第二行段落不用在這裡加任何東西。
- ⚠ **空格是在「組行」的時候拿掉的，不是在「做段落」的時候** —— 做段落的地方還不知道
  會有幾行。而且拿掉之後才量縮排，因為縮排要從「真的會被畫出來的那個字串」算。
- ⚠ **拿掉之後如果圖表還是對不齊，就不拿掉。** 讓出分隔符卻換不到對齊，是白讓的。
- ⭐ 兩個方向都做了變異檢查：永遠不拿掉 → 兩行那個檢查以欄位 3 和 4 失敗；
  永遠拿掉 → 一行那個檢查以「the one-row form lost the space」失敗。

---

## 0.51.3

- ⛔ **0.51.2 的做法「到不了畫面上」。** 那一版在第一行前面補了一個空格；
  ⚠ **外掛真的有印出來**（安裝的 0.51.2 自己的輸出裡 `lead=1`），但 **Claude Code
  在畫之前把行首空白剪掉了**。「量過的修正」和「有效的修正」是兩件事。
- ⛔ **也沒有任何字元可以替代。** 每一個 Unicode 空白都是 Zs 分類，JavaScript 的
  `trim()` 會全部剪掉；零寬字元不佔欄。⇒ 行首永遠對不了齊。
- ⭐ **所以改成第二行自己變窄：`Ctx` 和它的圖表之間不留空格。**
  `5h ` 的圖表在第 3 欄，`Ctx` 直接接圖表也在第 3 欄 —— 兩行對齊，而且**兩行都不以空格開頭**，
  外掛的剪裁碰不到它。
- ⚠ **watcher 沒變。** 它的時間戳記本來就把第一行的圖表推到 `Ctx` 右邊，所以那裡照舊補第二行
  （實測兩行都在第 13 欄）。
- ⛔ **`_second_row_indent` 恢復成只補第二行，而且註解裡寫明為什麼不能補第一行。**
  留著一個「補第一行」的分支比沒有更糟：它會安靜地被丟掉，卻讓人以為對齊有在處理。
- ⭐ 檢查現在同時斷言「兩行圖表同一欄」和「兩行都不以空格開頭」。變異檢查：把 `Ctx`
  後面的空格放回去，檢查就以欄位 3 和 4 失敗。

---

## 0.51.2

- ⭐ **第二行的 `Ctx` 圖表和第一行對齊了** —— 擁有者指定的做法：`5h` 前面加一個空格。
  ⛔ **留白只能往右推。** `Ctx ` 的圖表前面要 4 欄，`5h ` 只要 3 欄，所以「只補第二行」
  永遠對不齊 —— 那個補的量會是負一，然後被夾成 0。實測 CLI：第一行圖表在第 3 欄、
  第二行在第 4 欄，差一欄。⇒ 現在是「哪一邊的圖表比較左，就補那一邊」。
- ⚠ **第一行的留白從它自己的寬度預算裡扣。** 如果補完才算寬度，那一行會比終端機寬一欄，
  而多一欄就會折行 —— 折行正是這一整塊程式存在要防的唯一一件事。
- ⚠ **只有一行的時候不會多出那個空格**，它沒有東西要對齊；watcher 那邊也沒變 ——
  時間戳記讓第一行的圖表本來就在 `Ctx` 右邊，所以那裡照舊補第二行。
- ⛔ **順手修掉一個真的陷阱：`selftest()` 裡有兩個區域變數叫 `_rows`**，把同名的模組函式
  整個遮住了 —— 新的檢查一呼叫 `_rows(...)` 就是 `TypeError: 'list' object is not callable`。
  改名了。

---

## 0.51.1

- ⛔ **`tools:` 寫成 YAML 條列式的時候，會給出「錯的答案」，不是沉默。**
  `.claude/agents/<name>.md` 裡的 `tools:` 有兩種合法寫法。同一行的
  `tools: Read, Write` 一直都對；但換行之後縮排 `- Write` 的那一種，舊的樣式
  會跨過換行、只抓到 `- Read` —— 於是一個「有 Write」的 agent 被判成「寫不了」，
  對一次完全正常的派工發出**誤報**。⚠ 沉默是可以接受的；錯的答案不行。
  實測：`tools:` → `'- read'` → `False`；修好之後 → `'read, write'` → `True`。
- ⚠ **`tools:` 底下什麼都沒有 → `None`（沉默），不是空字串。** 空字串會被讀成
  「一個什麼工具都沒有的清單」，也就是「寫不了」，然後警告；但那其實是「沒有宣告」。

---

## 0.51.0

- ⭐ **0.49.0 那條寫下來的規則變成 hook 了。** 新開關 `guard_agent_report_file`（預設開），
  兩半、⛔ **兩半都不會拒絕**：
  - **PostToolUse —— 真正守得住的那一半。** 提示詞叫子 agent「建立」的檔案，在派工前就算好、
    存進它的 slot，agent 回來時 stat 一次。少了就對模型送一段說明、並在畫面上印一行。
    ⭐ 它不需要知道任何 agent 的工具清單，所以不會過期；而且它抓得到 PreToolUse 那半永遠
    抓不到的情況 —— **有能力寫、但就是沒有寫**。
  - **PreToolUse —— 便宜的提前警告。** 唯讀的 `subagent_type` 配上一份叫它建立檔案的提示詞
    就警告。⭐ **不認識的型別什麼都不說**：對未知型別而言沉默才是對的答案，猜不是。
- ⛔ **唯讀型別是用「名字表」判斷的，不是從工具清單推出來的，而這是這裡最關鍵的一個選擇。**
  `Explore` 宣告成「除了 Agent、Artifact、ExitPlanMode、Edit、Write、NotebookEdit 以外的全部
  工具」—— 也就是說**它有 `Bash`**。所以「看工具清單」的規則會判定 Explore 寫得了檔案，
  然後**剛好漏掉這個 guard 存在要抓的那一次事故**。那個型別是「被指示成唯讀」的，
  而指示不會出現在工具清單裡。⚠ `codex:codex-rescue` 只有 `Bash`，刻意不在表裡 ——
  它透過 shell 寫檔，標記它就是誤報。
- ⚠ **`Edit` 不算「能建立檔案」。** Edit 改的是已經存在的檔案，變不出一個新的 ——
  而「把 `<path>` 建起來當作你的第一個動作」正是它做不到的那一句。
  這也是 `statusline-setup`（Read, Edit）被列進唯讀表的原因。
- ⭐ **`.claude/agents/<name>.md` 的 `tools:` 勝過內建快照**，因為那是那個 repo 裡的現況，
  快照只是另一天的猜測。
- ⛔ **第一版讀提示詞的方式讀不到它自己那次事故 —— 對抗性審查用它自己的例子把它打掉。**
  它是「一行一行」掃的，而那份事故工作單是 `**Your FIRST action:** create` 在一行、
  路徑在「下一行」。拿這個 repo 自己的 18 份工作單實測：舊版只看得到 2 份。
  ⇒ 改成「動詞往後 200 字元的視窗，跨行」，並且在「句子結束」或「跨過一個換行」兩者
  先到的地方停 —— 那個停止點才是讓跨行不變成誤報機器的東西。另外，只寫檔名不寫路徑的
  （`Create agent-01-implement.md`）會用這次派工自己的任務資料夾去解。
  ⭐ **重新實測：抓到 19 個路徑，每一個都是真正的報告檔，零誤報**，18 份裡有 17 份被看到。
- ⚠ **動詞改成「完整字」比對。** `creat`/`writ`/`append` 當字根也會命中 `creative`、
  `rewritten`、`appendix`，然後把那句話剛好提到的 `.md` 當成「agent 遺失的報告」。
- ⚠ **另外兩個實測出來的錯路徑：** 工作單會把長前綴省略成 `.../Memory/tasks/...`，
  接到 repo 根目錄上會變成一個永遠不存在的路徑 —— 「寫好的報告」於是讀成「不見了」；
  而一個沒有名字的 `.md` 會產生 `<資料夾>\.md`，那個路徑永遠不會存在。兩個都修了，
  而且都有各自的檢查案例。
- ⭐ **沉默是「被斷言」的，不是被假設的。** 檢查裡有四個「不該叫」的案例：只叫它「讀」的
  唯讀型別、只有 Bash 的型別、未知型別、任務資料夾以外的路徑。⚠ 一個什麼都叫的 guard
  沒有人會讀。兩半都做過變異檢查：拿掉 `os.path.exists` 那個判斷，「檔案存在時要安靜」
  那條就失敗；拿掉 PreToolUse 的警告條件，Explore 那個案例就失敗。

---

## 0.50.0

- ⛔ **`fetch_seconds` 的下限改回 120，實驗結束。** 0.44.0 把下限調到 60，是為了實測
  「每個 token 大約五次」那個引用數字。⭐ **它照自己寫好的停止條件結束了** ——
  2026-08-31、`fetch_seconds` 設 60、擁有者回報：十分鐘內三次 HTTP 429
  （08:42:59、08:47:30、08:52:01）。⇒ 下限改回 120，小於 120 的設定會被**往上拉回 120**，
  而且會在 stderr 印一行說明。
- ⭐ **兩次實測合起來才是答案，任何一次單獨看都會誤導。** 120 秒間隔：100 分鐘內至少 26 次
  成功呼叫、沒有任何 429。60 秒間隔：幾分鐘內就 429。⇒ 那個「五次」的數字確實差了一個
  數量級，但上限**不是不存在** —— 它落在這兩個間隔之間，目前仍然不知道是多少。
  ⛔ 不要把「26 次成功」讀成「可以再快一點」，那正是這次實測推翻掉的讀法。
- ⚠ **自我檢查現在把 120 寫成字面值，不是寫 `FETCH_FLOOR_SECONDS`。** 兩邊都寫常數的話，
  這個檢查會同意任何人打進去的下限（包括收到三次 429 的那個 60）—— 它會在它存在要抓的那個
  退步裡保持綠燈。新增的案例：30、60、119 都必須變成 120，而 120 原樣通過。
- ⭐ 下限的夾限做過**變異檢查**：拿掉那一行賦值，檢查就以 `AssertionError((30, 30))` 失敗。
  ⚠ 那行 stderr 警告照樣會印 —— 所以「有看到警告」不是證據，斷言才是。

---

## 0.49.0

- ⛔ **每一份提示詞多了第 4 條：寫出 `subagent_type`，而且寫出這份提示詞需要它具備的能力。**
  2026-08-31 實測的事故：一次 ADR 第二輪審查被派成 `Explore` —— 一個唯讀型別 ——
  它建不出提示詞第一行就要求的報告檔，於是把整份審查當成最後一則訊息回傳，
  而**驗證表格和其中五項發現永久遺失**，因為那些內容在派工端從來沒收到的中間回合裡。
- ⭐ **「邊做邊寫」這條規則，對一個寫不了檔的 agent 從第一個動作就是無效的**，
  而且從派工端看是**無聲**的：摘要照樣回來，而且看起來完全正常。
  ⇒ 那次派工只寫了模型、完全沒寫型別，所以這個不匹配沒有任何地方可以現形；
  「需要 Write」那句話，不先去查那個型別的工具清單就寫不出來。
- ⭐ **agent 回來之後 `ls` 一次它的提示詞指名的檔案** —— 真正守得住的是這一步。
  出問題的那個 agent *有*在第一行說了它寫不了檔，還是被漏掉，因為摘要看起來很正常；
  檔案不存在看起來不正常。
- ⚠ **這裡刻意不寫死唯讀型別的清單** —— 和價格表同一個理由。agent 型別由使用者和 plugin
  自行定義（`.claude/agents/*.md`、SDK `agents`），寫進 skill 的快照會過期然後開始說謊。
- ⛔ **這一版是「寫下來的規則」，不是 hook。** gate 既不讀 `subagent_type`，
  也不檢查提示詞要求的檔案有沒有出現 —— 這一條進了 PROTOCOL.md 的「沒有強制」那張表。

---

## 0.48.0

- ⭐ **watcher 那一行的結尾照擁有者指定的樣子重排：** 圓點前面**一個**空格（原本兩個），
  圓點後面隔一個空格接上 **7d 的重置時間**，最後補**兩個**空格。

  ```
  ... Burn ▓▓▓▓▓▓▓░░░ .55%/m 2h16m 🟢 Tue 13:00␣␣
  ```
- ⭐ **時間不寫欄位名稱。** 讀的人看過一次就知道 `Tue 13:00` 是週視窗的重置，
  而多一個 `7d ` 標籤要花三欄 —— 這一行是從右邊往回丟東西的。
- ⛔ **結尾那兩個空格不是留白，不要「順手清掉」。** 終端機會把游標停在最後一欄並畫一個方塊，
  蓋在圓點或時間上就看不清楚了。⇒ 檢查斷言的是**位元組**不是意圖，因為一個把行尾空白清掉的
  整理動作會弄壞顯示，而且不會有任何東西告訴你。
- ⚠ **沒有 7d 視窗就不顯示時間，畫面上不會出現 `None`** —— 而那兩個結尾空格照樣留著，
  因為它們保護的是游標，不是那個時間。
- ⚠ 時間不上色，也刻意排在顏色重設之後：它是事實，不是狀態，上色只會跟旁邊的圓點吵架。
  ⭐ `%a` 在這裡走的是 C locale（Python 啟動時不會呼叫 setlocale），所以是 `Tue` 不是本地化的
  星期 —— 這是量出來的，不是猜的。

---

## 0.47.0

- ⛔ **watcher 不會再把「我們的 hook 死掉」讀成「你回家了」。** 實測 2026-08-30：`.alive`
  卡在 1225 分鐘、機器一直在用、watcher 睡了 20 小時，而 `install.py --status` 全程說
  「everything is live」。原因是 `installed_plugins.json` 指著一個被刪掉的安裝目錄，
  Claude Code 展開 `${CLAUDE_PLUGIN_ROOT}` 之後每個 hook 都靜靜失效。
- ⭐ **「有沒有人在工作」現在看兩個來源，取比較新的**：gate 自己的 `state/*.alive`，
  以及 `~/.claude.json` 的修改時間 —— 後者是 Claude Code 自己寫的，跟我們的 hook 無關。
  ⭐ **記錄器剛好錄到那次失效**：hook 被修好之前那 22 分鐘裡（`.alive` 已經超過 1000 分鐘、
  確定是死的），`~/.claude.json` 被寫了九次，年齡從沒超過 **3.71 分鐘**。
- ⭐ **兩個來源不一致時，時鐘旁邊會出現 `HOOK?`。** ⛔ 放在 `head` 不是放在判定圓點旁邊，
  這是量出來的：`_cut()` 從右邊裁，而圓點是整行最右邊的東西 —— 25 和 30 欄時它會被丟掉，
  而且整行回傳得比終端機還短，沒有任何痕跡說東西被拿掉了。`head` 裡的東西每個寬度都活著。
- ⛔ **`resume.py` 也修了，而且它的失效方向相反、後果更嚴重。** 訊號死掉時 watcher 只是
  安靜下來；排程 resume 會判定「沒人在」然後**照樣跑**，跑在正在打字的人底下。只接到
  stand-down 那個呼叫點（它不帶 session_id），而且**只可能讓它更容易退場，不會更不容易**。
- ⛔ **兩個被否決的候選訊號，理由都只有量測才給得出來：**
  - `projects/*/*.jsonl`（逐字稿）是「一個 turn 寫一次」，所以一個二十分鐘的 turn 有二十分鐘
    什麼都不寫，而 `idle_after_min` 是 15 —— 同一個 bug 換一件衣服。
  - `~/.claude/backups` 是「五個檔案的輪替、會被裁剪」：活下來最新的那個檔案本身可能就是舊的，
    所以它的年齡不等於最後一次寫入的年齡。一個「清理程式跑過就換意思」的訊號不是訊號。
- ⭐ **`$CLAUDE_USER_CONFIG` / `$CLAUDE_CONFIG_DIR` 可以指定第二個來源的位置。**
  ⛔ 用環境變數不是偏好：`test_usage_watch.py` 用 `subprocess.Popen` 起 watcher，
  monkeypatch 一個模組常數過不了行程邊界。**實測**：在這個接縫存在之前，對著一個空的暫存
  狀態目錄 `last_heartbeat_min()` 回傳 0.68 分鐘（真實 `~/.claude.json` 的年齡），
  於是**沒有任何 fixture 能表達「一台閒置的機器」**，四個測試變成寫不出來或走錯分支。
- ⭐ 新增一個測試：`case_dead_gate_beside_live_person`。它讓兩個來源「不一致」，所以只有新的
  那個能產生結果 —— ⚠ 而原本的對照組 `case_active_keeps_drawing` 把兩個來源都設成 0，
  分不出是誰讓 watcher 醒著（實測：它在第二個來源什麼都沒做的版本上照樣通過）。
  ⭐ 這個新測試自己就抓到一個真的顯示問題：`DRAW` 那個正規表示式只認時鐘開頭，
  所以帶 `HOOK?` 的一行「不算一次繪製」，報成「畫了 0 次」。
- ⭐ 三輪對抗式審查，全部 REJECT，七個 blocking 全部修掉。`Tools/Debug/test_all.py` 11/11，
  六個變異全部被殺。ADR 和三份報告在
  `Memory/tasks/20260830-163713-heartbeat-second-signal/`。

---

## 0.46.0

- ⭐ **Burn 錶的「格數」和「顏色」拆成兩個獨立訊號。** 以前兩個都是同一個 `ratio` 算出來的
  —— 兩個視覺通道講同一件事，其中一個是浪費，而且會出現「滿格但黃色」這種難以解讀的組合。
  - **格數**（不變）：這個額度撐不撐得到重置。
  - **顏色**（新）：現在燒得多快，單位是「時鐘速度」的倍數（100 ÷ 視窗分鐘數 =
    0.333 %/min，也就是「剛好在重置那一刻用完」的速度）。
- ⭐ **預設分段 1.00× / 1.75× / 2.25×，是「算出來的，不是挑的」。** 擁有者要求
  紅 10% / 橘 15% / 黃 25% / 綠 50% 的時間佔比並要我回推倍數；用真實歷史（兩個五小時視窗、
  298 個有速率的分鐘）實測是 **49 / 29 / 14 / 7**，而且在四分之一倍數的搜尋裡是最佳解。
- ⭐ **三個分段可以自己改**：`burn_x_yellow` / `burn_x_orange` / `burn_x_red`。
  ⛔ 三個「獨立數字」而不是一個陣列，這是被既有程式碼逼的：`config()` 只在值是
  `int`／`float` 時才從磁碟複製，陣列會被「安靜忽略」，使用者會拿到預設值卻以為改到了。
  ⚠ 必須遞增，不遞增就印一行並且「三個一起」退回預設 —— 半套是誰都沒選過的校準。
- ⛔ **零格一律紅色，不管速度多少。** 零格是 `ratio < 0.05`：實測 remain=119 分時涵蓋
  burnout 0～5 分，要回到滿格需要減速 **24～119 倍**，或根本不可能。⇒ 任何做得到的減速都
  改變不了結果，所以「要不要降速」沒有有用的答案；而在「空 = 危險」的欄位裡，空長條配綠色
  說的是跟事實相反的話。
- ⚠ **代價，擁有者明確接受了：光看顏色不能下判斷，兩個訊號都要讀。** 滿格配紅 = 燒很兇但
  視窗剛開，不用降速；短格配綠 = 已經龜速但撐不到，降速也救不了。
- ⛔ **`burn_window_min` 和分段是綁在一起的。** 實測：15 以上紅色「永遠不會出現」，5 則有
  15～16% 的時間根本算不出速率。所以校準用 10。改了這個值，`install.py --status` 會提醒你。
- ⭐ 新增 `Tools/Debug/burn_band_fit.py`：讀「你目前設定的」分段，用你自己的歷史算出各色
  佔比並給判定。⚠ 它放在這裡而不是任務資料夾，因為 ADR 的「什麼情況要重新檢討」需要一個
  「跑得起來」的指令 —— 任務資料夾是整包封存的。
- ⭐ 兩輪對抗式審查，兩輪都 REJECT，五個 blocking 全部修掉：空長條變綠色、「不用接新東西」
  是錯的、F5「只有 10 會出四色」是錯的（5 也會）、B1 的理由對六個狀態裡的五個不成立、
  以及漏掉發版機制。ADR 和兩份報告在
  `Memory/tasks/20260829-133237-burn-two-signals/`。
- ⭐ 七個變異全部被殺，對照組通過。⚠ 那四條舊斷言是「改寫」不是刪掉 —— 實測拆開之後
  **只有第一條會失敗**，另外三條會「因為新的理由而繼續通過」，整套測試變綠但一條都沒在守。
  `Tools/Debug/test_all.py` 11/11。

---

## 0.45.0

- ⭐ **多了一個 WARN 狀態，而且它只有顏色。** 只要五小時長條圖的填滿「超過它自己的 ┃」
  —— 也就是你花得比時鐘快 —— 圓點和長條圖一起轉黃。
  🟢 GO、🟡 WARN、🟠 PACE、🔴 STOP、⚪ 還沒有資料。
  ```
  13:20:00  5h ▓▓▓▓▓┃░░░░ 51% 2h29m 7d ▓▓▓▓░┃░░░░ 40% 2d23h Burn ────────── --  🟡
  ```
- ⛔ **WARN 進不到 `verdict()`，這是刻意的。** `dispatch_gate.py` 有「四個地方」拿判定字
  去比字面 tuple（`not in ("GO", "PACE")`、`not in ("PACE", "STOP")`），多一個字會
  **安靜地改變煞車的行為**。擁有者的話是「只變色不做任何處理」，所以 WARN 在
  `_state()` / `display_state()` 這一層產生，跟 `SLEEP` 走同一條路。
  ⚠ 它只把綠變黃，永遠不會把真正的 PACE 或 STOP 變軟。
- ⭐ **長條圖和圓點現在共用同一組配色**，所以看哪一個都是同一個答案。
  上面兩層仍然讀 `colour_warn_pct` / `colour_alarm_pct`（預設 70 / 85，跟判定一致），
  WARN 沒有自己的門檻設定值 —— 那個 ┃ 標記本身就是條件。
- ⭐ **時間格式不再印出 0。** `0h32m` 現在是 `32m`，`3h0m` 是 `3h`，`4d0h` 是 `4d`。
  ⚠ 消失的永遠是「小的那個單位」：把 `3h0m` 的 `3h` 拿掉會被讀成三分鐘。
- ⭐ **API 撈取的強制下限從 120 秒降到 60 秒，預設值仍然是 120。** 下限和預設是兩個不同的
  數字了。⛔ 這不是調校，是為了讓「每個 token 大約只能打五次」那個說法「可以被實測」——
  它一直完全建立在別人的文件上。實測 2026-08-29、120 秒間隔：100 分鐘內至少 26 次成功
  呼叫，`fetch.log` 從來沒被建立過，整個狀態目錄裡找不到 429。⇒ 那個數字大概差了一個
  數量級。⚠ 停止條件寫在 `FETCH_FLOOR_SECONDS` 上面：一小時內出現 429 就改回 120。
  ADR 和一輪對抗式審查在 `Memory/tasks/20260829-124223-fetch-floor-60s/`。
- ⭐ **`burn_window_min` 預設從 30 改成 10。** 讀數是「整數百分比」，所以 10 分鐘基線一階
  是 0.1%/m（30 分鐘是 0.033），錶會靈敏三倍，安靜的時候直接顯示 `--`。
  ⚠ 安全只有一個理由，跟 `_burn_rate()` 本來就寫著的一樣：**任何燃燒率數字都到不了
  GO/PACE/STOP。**
- ⭐ 六個變異全部被殺（`_state()` 的 WARN 層、`>` 變 `>=`、`display_state()` 蓋掉
  PACE/STOP、圓點改用百分比上色、`duration()` 的去零、`verdict()` 吐出 WARN），
  對照組通過。⚠ 其中「圓點顏色」那個第一次是**活下來的** —— 因為旁邊的長條圖剛好也是
  黃的，斷言分不出來；現在改成斷言跳脫碼「緊貼在圖示前面」。
  `Tools/Debug/test_all.py` 11/11。

---

## 0.44.1

- ⛔ **段落標籤的圖示收回來了 —— 在擁有者的終端機上，它們畫不出來。** 螢幕截圖:
  那個 `7️⃣` **什麼都沒有**，`🔥` 變成一個彩色圓點。⇒ 四段裡有兩段直接失去標籤，
  而寬度計算還在替它們各留兩欄。**一個字型可能沒有的字不是節省，是空白。**
  ```
  12:02:02  5h ▓▓▓░░░┃░░░ 34% 1h52m 7d ▓▓▓▓┃▓░░░░ 54% 3d22h Fable ▓▓▓░┃░░░░░ 31% 3d22h Burn ▓▓▓▓▓▓▓▓▓▓ .17%/m 6h36m  🟢
  ```
- ⭐ **只留最後那個判定圓點。** 那四個是幾何符號，字型覆蓋率比表情符號高得多，
  而且截圖裡它們畫得好好的。PACE 照擁有者說的用 🟠。
- ⭐ **這一版沒有把 0.44.0 全部退掉。** 一格間隔、短時間格式（`3d22h`）、
  燒盡尾巴（`.17%/m 6h36m`）都留著 —— 那些是**文字**，不靠字型有沒有某個字。
  整行 119 欄（圖示版 109，原本 141）。
- ⭐ **`_cols()` 那個寬度計算也留著。** 行尾那個圓點就是兩欄寬的字元，還是要算對；
  而且它現在也把 CJK 算對了，那是這個檔案原本就知道自己不會的事。

---

## 0.44.0

- ⭐ **整行改用圖示，擁有者一項一項指定的。**
  ```
  11:23:40  🕒▓▓▓░░┃░░░░ 33% 2h6m 7️⃣▓▓▓▓┃▓░░░░ 54% 3d23h 🚀▓▓▓░┃░░░░░ 31% 3d23h 🔥▓▓▓▓▓▓▓▓▓▓ .30%/m 3h43m  🟢
  ```
  🕒 五小時、7️⃣ 七天、🚀 模型視窗、🔥 燒盡速度；判定字換成 🟢 GO、🟠 PACE、🔴 STOP、⚪ 沒資料。
  段落間隔從兩格改一格，圖示緊貼自己的 bar，燒盡尾巴縮成 `.30%/m 3h43m`
  （開頭的 0 只在它是 0 時省掉 —— `1.20%/m` 那個 1 是有意義的）。
  **整行從 141 欄降到 109 欄。**
- ⛔ **判定圖示只在畫面上。** gate 拿到的還是 `GO`/`PACE`/`STOP` 那個**字** —— 換掉的話，
  派工邏輯會收到一個它不認識的值。轉換發生在組裝那一行的地方，別的地方都沒有，
  跟 `SLEEP` 早就遵守的規則一樣。
- ⛔ **寬度計算重寫了，而這是整批改動裡唯一危險的部分。** 以前是「數碼位」，
  那只有在每個字都一欄寬時才對 —— `BAR_FULL` 的註解本來就寫著「CJK 會歪掉」。
  一個表情符號是**兩欄**，`7️⃣` 更是**三個碼位假裝成一個字**（數字 + 變體選擇符 + 圍框記號）。
  ⇒ `_cols()` 現在分三種：W/F 兩欄、變體選擇符和組合記號零欄、圍框記號一欄。
  ⚠ **`_cut()` 也一起改成照「欄」切**，不然 25 欄的預算會切出 26 欄的行 —— 實測過。
  **算錯一欄就會換行，而換行正是這個 watcher 唯一修不好的事。**
- ⛔ **順手修掉一個會過期的檢查（跟這批改動無關）。** `test_guards.py` 有一句
  「回填 25 小時的本地表要輸給比較新的種子」，而那個種子是 repo 裡的檔案、時間固定 ——
  於是它在種子滿 24 小時的那一刻開始失敗，而且不是因為程式壞了。實測 2026-08-29：
  種子 24.09 小時，整套測試變紅。⇒ 現在那一句的時間點是**從種子本身算出來的**。
  ⚠ 第一次改的時候我直接動 `now`，結果連累下面量 24 小時間隔的兩句 —— 改成只影響那一句。

---

## 0.43.0

- ⛔ **watcher 改回「一行」，而這是終端機決定的。** 擁有者的最後一張截圖是決定性的：
  加了「每次重畫前清整個畫面」之後，VS Code 面板**把三次完整的兩列重畫疊在一起**，
  一份都沒被清掉。⇒ 那個面板**連 `\033[2J` 都不理**。
  對照：在加第二列之前，那一行一直好好地原地更新。

  | 指令 | 那個面板 |
  |---|---|
  | `\r` + `\033[K` | ✅ 有效 |
  | `\033[1A`、`\033[H`、`\033[2J` | ⛔ 全部無效 |

  ⇒ 只有「不用垂直移動」的那一組有效，而那一組只能重畫一行。**兩列在那裡做不到。**
- ⭐ **擁有者選了「回到一行，把時間寫短讓 Burn 塞得下」。** `duration()` 從
  `4d-0h-16m` 變成 `4d0h`（超過一天就不印分鐘 —— 四天後的一分鐘是雜訊，三小時後的不是）。
  整行含 `Burn` 從 **141 欄降到 129 欄**。
- ⭐ **`_redraw()` 現在只送 `\r` + 那一行 + `\033[K`，而且拿到第二列會 assert 失敗。**
  安靜地只畫一半，是「改主意的呼叫者」最容易溜過去的方式。改完後**重新錄一次位元組**確認：
  整條 stream 裡沒有換行、沒有任何 `\033[` 移動指令。
- ⚠ **`Burn` 還是會被丟掉，如果面板窄於 129 欄** —— 一行就是這樣，塞不下就從右邊丟。
- ⛔ **順手修掉我自己弄壞的東西：這個檔案裡有 22 個「真的 ESC 控制字元」。** 前面幾版的編輯
  把 `\033` 這四個字寫成了那個位元組本身，於是 CHANGELOG 變成一個帶控制字元的檔案，
  在畫面上看起來只是少了幾個字。⚠ 這正是「產生完要回頭讀真正被吃下去的成品」那條規則在講的事。

---

## 0.42.1

- ⛔ **`\033[H` 也不夠,而這次是把位元組錄下來才知道的。** 擁有者確認跑的是 `0.42.0`
  (PID 31008),畫面照樣卡一行。⇒ 把 watcher 寫到 stdout 的**每一個位元組**攔下來看:
  ```
  <ESC>[2J<ESC>[H<ESC>[?7l              ← 開場
  <ESC>[H<CR>第一列<ESC>[K<LF><CR>第二列<ESC>[K<ESC>[J   ← 每次重畫
  ```
  **沒有雜訊、沒有任何相對移動、順序完全正確。** ⇒ 程式送出去的是對的,
  是那個終端機把 `\033[H` 放在跟這個行程認知不同的地方。
- ⭐ **所以不再依賴「原點在哪裡」:每一次重畫之前,整個畫面清掉。** 清過的畫面上只剩這一次
  畫的東西,**沒有東西可以被卡住** —— 不管終端機怎麼想。
  ⚠ 代價是每 `--every` 秒整頁重畫一次;兩列、三十秒一次,沒有人看得出來。
  要是哪天 watcher 變成很多列又畫很快,那個小心翼翼的版本才需要回來。
- ⚠ **我仍然不知道那個終端機為什麼不把 `\033[H` 當成第 1 列。** 這一版不是回答那個問題,
  是讓那個問題不再重要 —— 連猜四次之後,這比再猜第五次有用。
  突變殺過:把每次的清畫面拿掉 → `AssertionError('\033[H
a<K>')`。

---

## 0.42.0

- ⛔ **不再「往上爬」。第四次,而且這次是拿到證據才動手的。** 擁有者的截圖配上行程清單:
  跑的是 `0.41.5`(PID 3224,起始 `11:01:18`),而畫面上卡住的那一行**就是 `11:01:18`** ——
  **第一次畫的那一行**。之後每一次重畫都乾乾淨淨。
  ⇒ 在第二次畫之前,游標就已經比算式以為的低一列了。**修算式永遠碰不到這個。**
- ⭐ **改成絕對定位:每次都 `\033[H` 回到左上角重畫整個畫面。** `\033[1A` 是「從**現在**的位置
  往上一列」,只有在沒有別人動過游標時才對 —— 而在 VS Code 面板裡,那不是這個行程管得到的
  (截圖左邊那個 `⊙` 就是它自己加的裝飾)。`\033[H` 是「螢幕的第 1 列第 1 欄」,不是位移,
  所以誰動過游標、行有多寬、上次畫幾列,全部都不影響。
- ⭐ **合法的原因是 watcher 啟動時已經清過畫面,整個畫面是它的。** 跟別人共用終端機的程式
  絕對不可以這樣做 —— 這一點寫在函式的註解裡。
- ⭐ **結尾的 `\033[J` 讓「變少」也不用數。** 從游標清到畫面底部,所以列數變少不可能留下舊的;
  舊的做法是用空白列去補,而那要知道上次有幾列。
- ⛔ **舊的 `_rewrite()` 整個刪掉了**,連同它追蹤的 `rows` 變數 —— 留著一個沒人呼叫的相對移動,
  下次就會有人把它接回去。突變殺過:把 `\033[1A` 放回去 → `AssertionError('\033[1A
a<K>')`。
- ⚠ **前三次(0.41.3 清畫面、0.41.4 固定列數、0.41.5 關折行)都留著,而且都不是白做** ——
  每一個都真的修掉一種殘影,只是都不是擁有者遇到的那一種。

---

## 0.41.5

- ⛔ **殘影撐過了清畫面(0.41.3)也撐過了固定列數(0.41.4)。第三個原因:終端機自己折行。**
  一列跟面板一樣寬、或比它寬,終端機會把它折成**兩個視覺列** —— 這時 `\033[1A` 往上爬的是
  **一個視覺列**,不是一個邏輯列,`
` 就回到錯的那一列的開頭,被折斷的上半永遠留在畫面上。
  ⭐ 這正是 `_watch_line()` 開頭那段註解一直在講的原始缺陷,只是它假設「把行寬修好就不會發生」。
- ⭐ **修法:重繪期間把終端機的自動折行關掉(DECAWM `?7l`)。** 關掉之後,太長的行由**終端機**
  在右邊界截斷,游標**留在原來那一列** —— 於是不管寬度量得對不對,爬幾列都不會錯。
  ⚠ **這是「量寬度」永遠治不好的**:寬度可能量完就被使用者拉過(resize),也可能根本量不到
  (`COLUMNS` 沒設、又拿不到 tty 尺寸)。關掉折行是把這一整類問題移除,不是再猜一次寬度。
- ⛔ **離開時要還回去(`?7h`)。** 折行是**終端機的模式**,不是這個行程的;留著不還,
  下一個在那個終端機跑的東西就會在右邊界被吃掉。用 `atexit` 註冊,正常結束、Ctrl-C、
  沒接到的例外三種出口都會還。
- ⚠ **這是第三次修同一個症狀,而且我沒有證明就是這個原因** —— 我沒辦法從這裡量到你面板的寬度。
  ⭐ 五秒的驗證法:**先不要更新,直接把面板拉寬一大截**。如果殘影立刻不見了,那就是折行;
  如果照樣有,那就是第四個原因,這次的修改也白做。

---

## 0.41.4

- ⛔ **殘影的真正原因:watcher 的「列數會變」。** 0.41.3 清了畫面,擁有者的第二張截圖還是有 ——
  這次看得很清楚:`10:30:24` 畫 **1 列**(那時候還沒有 burn 速率),`10:30:54` 畫 **2 列**,
  中間那一次 1→2 的成長就把舊的那列留在畫面上了。
- ⭐ **修法是「把這個轉換拿掉」,不是把游標算式修對。** 成長時的游標算式本來就是對的,
  而且釘住了 —— 但它假設「中間沒有別人動過游標」,而在 VS Code 面板裡那不是這個行程管得到的事。
  ⇒ 沒有速率的時候就畫 `Burn ────────── --`(狀態列本來就是這樣畫「還不知道」的),
  **列數永遠是 2**,沒有轉換就沒有東西會出錯。
- ⭐ **順帶一個好處:gauge 不會再用「整列消失」來表示沒資料。** 要嘛是速率、要嘛是虛線,
  兩種都看得見。
- ⚠ **推翻了一條舊規則,而且理由已經不成立。** 舊的檢查寫著「塞得下就只畫一列,不然每個
  watcher 都會多長出一列空白」—— 現在第二列永遠有 gauge,不可能空白。
- ⚠ **第二列的順序是 gauge 先、note 後。** gauge 是**有 bar 的**那一段,而第二列就是靠 bar
  對齊的;note 排在前面會讓兩列又看起來不相干。⇒ 窄到塞不下時被丟掉的是 note,
  跟這裡其他每一列的「由右往左丟」是同一條規則。
  突變殺過:沒有 burn 時走回舊的單列路徑 → 檢查立刻失敗。

---

## 0.41.3

- ⭐ **watcher 啟動時清一次畫面,舊行程留下的殘影不再卡在上面。** 擁有者的截圖:一列的舊版
  draw 卡在兩列的新版 draw 上面,看起來像「兩列壞掉」。⛔ **那不是重繪的 bug** ——
  1 列→2 列的成長本來就是原地覆蓋(`
a<K>

b<K>`,而且早就釘住了)。
  問題是那一行是**上一個行程**留下的:會重繪的 watcher 只搆得到自己起始的那一列,
  上面那列一輩子搆不到。
- ⭐ **清畫面只發生在「會重繪」的模式。** 一個一直覆蓋自己那一列的畫面,scrollback 本來就沒意義;
  要保留歷史的人用 `--scroll`,那條路徑**一個位元組都不輸出**。
  ⚠ 代價是連工作的 `Executing task` 標頭也一起清掉 —— 所以它綁在「會重繪」而不是無條件執行。
  突變殺過:讓它回傳空字串 → `AssertionError('')`。

---

## 0.41.2

- ⭐ **兩列的 bar 對齊了。** 擁有者:「可以將圖表對齊嗎?」以前第二列是照**時間戳寬度**縮排的,
  而那對不齊任何東西 —— `5h` 兩個字、`Burn` 四個字,bar 就差兩欄,兩列看起來像不相干的兩行。
  現在縮排是**從字串量出來的**(找第一個 bar 字元在第幾欄),所以以後多一個新標籤也不用改這裡。
- ⭐ **`Burn` 的 bar 也加寬一格,變成 `BAR_WIDTH + 1`** —— 跟 `Ctx` 一樣。另外三條帶著 `┃`
  標記,那個標記卡在格子中間,害它們多佔一欄;窄一格的 bar 不管怎麼縮排都對不齊。
  ⚠ **只比對齊欄位抓不到這個** —— 兩條 bar 起點一樣、終點不一樣。所以是分開釘的。
  兩個都突變殺過:縮排改回照時間戳 → `not in one column: 13 vs 15`;寬度改回 `BAR_WIDTH` →
  `AssertionError((9, 'Burn ...'))`。
- ⛔ **收回一個我在 0.41.0 寫錯的說法。** 那一版的註解、CHANGELOG 和 README 都說
  「CLI 狀態列只有一列,第二列會被丟掉」—— **那是錯的。** 同一個檔案裡的 `line_rows()`
  早就從出貨的 binary 量過:Claude Code 會把輸出照換行切開來數,狀態列**可以**兩列。
  正確的理由是**擁有者要求 CLI 那邊不要動**,不是平台做不到。三處都改了。

---

## 0.41.1

- ⛔ **`--status` 現在會說「你的 watcher 在跑舊版」。** 擁有者更新了外掛,畫面卻還是舊的那一行。
  原因:`claude plugin update` 會把**舊資料夾留在原地**,而 shim 記的是一個確切路徑,
  只有在那個路徑**不見了**才會自己找新的 —— 於是它永遠不會換。
  ⚠ **當時每一項檢查都是綠的**:工作是最新的(它的指令裡沒有版本號)、狀態列是最新的、
  shim 記的路徑確實存在。沒有人問的那一個問題是「它是不是**最新的那一份**」。
- ⭐ **修法是「開一個新的 Claude session」,不是重開 VS Code,也不是重裝。** gate 在 session
  開始時就會把 shim 指回來。⚠ 然後要**重開 watcher 終端機**,跑著的行程不會自己換程式碼。
  這兩句話現在就印在那一行警告底下 —— 沒有動作可做的警告等於沒有警告。
- ⭐ **它只報告,不修。** `--status` 是唯讀指令,在裡面順手修好會讓下一次執行跟這一次不一樣,
  而讀的人看不出為什麼。
- ⚠ **從開發 checkout 跑 `--status` 不會誤報** —— 比對的對象是**已安裝的那一份**,不是這支腳本
  所在的資料夾。那是既有 VS Code 工作檢查早就踩過的同一個坑。
  突變殺過:把那個比對改成永遠相等 → `an older shim was not reported`。

---

## 0.41.0

- ⭐ **`outlasts reset` 改成一律顯示時間。** 擁有者的指示:「文字敘述佔欄寬又不容易理解」。
  現在永遠是 `11h-52m left` —— 照現在速度撞到 100% 還要多久。
  ⚠ **這個時間可以比視窗剩餘時間還長,而那是正確的**:剩 `4h-24m` 就重置、燒完要 `11h-52m`,
  就代表你花不完。「重置先到」這件事**那條滿的 bar 本來就在講**,不需要再用字說一次。
- ⭐ **watcher 現在顯示完最後一條用量條就換行,`Burn` 自己佔一列。** 也是擁有者的指示,
  而且它順便補掉 0.40.7 量到的洞:面板窄於 141 欄時 `Burn` 會被無聲丟掉,於是「沒有 Burn」
  同時代表「沒資料」和「你面板太窄」,畫面上分不出來。給它一列之後,它永遠都在。
  ```
  09:35:01  5h ░┃░░░░░░░░ 5% 4h-24m  7d ▓▓▓▓┃▓░░░░ 51% 4d-1h-24m  Fable ▓▓▓░┃░░░░░ 31% 4d-1h-24m  GO
            Burn ▓▓▓▓▓▓▓▓▓ 0.13%/m · 11h-52m left
  ```
- ⛔ **CLI 狀態列完全沒動,這是擁有者指定的。** Claude Code 只給狀態列一列,第二列會被丟掉。
  換行是 `_watch_line()` 傳 `always_split` 進去的,`_line()` 不傳 —— 檢查兩邊都釘住了。
- ⚠ **原地重繪兩列是本來就支援的。** `_rewrite()` 按**上一次畫了幾列**往上爬(不是這一次),
  那個方向性早就是量出來並且釘住的。實跑 `--watch --every 3` 確認過,兩列穩定更新。
- ⭐ **只在「真的有 Burn 可以搬」的時候才強制換行。** 無條件換行會把 note 和模型名也推到
  第二列,那沒人要求過,而且既有檢查釘住了。突變殺過:把 `always_split=split` 改成 `False`
  → 檢查立刻失敗,錯誤訊息就是那條擠在一起的單列。

---

## 0.40.8

- ⭐ **`outlasts reset` 現在有解釋了。** README 之前把這句話印在範例裡,卻從來沒說它是什麼意思 ——
  擁有者只好開口問,那就是這份文件缺了一塊的量測結果。
  ⇒ 它在**比兩個時鐘誰先到**:「照現在速度燒到 100% 還要多久」對上「這個 5 小時視窗還多久歸零」。
  `outlasts reset` = 重置先到,你花不完;`1h-20m left` = 燒完先到。
- ⭐ **那條 bar 是那個比值,不是存量。** 所以它會**往上跑** —— 慢下來 bar 就變長。
  顏色也是反的:滿是綠、短是紅,跟其他段落的「數字越高越糟」相反。
- ⚠ 順手把 `%/m` 說清楚:那是**最近 30 分鐘**的每分鐘燒掉幾 %,不是整個視窗的平均。

---

## 0.40.7

- ⭐ **「Burn 不見了」有答案了,而且是量出來的:終端機不夠寬。** 擁有者的 watcher 上完全
  沒有 `Burn` 這一段。⛔ 資料是好的 —— 同一時刻 `burn_triple()` 回
  `(579, 282, 0.167)`,`_line_parts()` 也確實把 `Burn ▓▓▓▓▓▓▓▓▓ 0.17%/m · outlasts reset`
  放進第一列。把寬度從 100 掃到 190:**141 欄以下就不畫**。那一行有 Burn 是 141 欄,
  沒有是 100 欄,VS Code 下方面板常常只有 110～130。
- ⚠ **這是刻意的行為,不是 bug。** `Burn` 是四段裡的最後一段,終端機不夠寬時第一個被丟掉,
  丟掉的永遠不會是用量條 —— 煞車看的是那些。selftest 早就釘住這件事了。
  ⛔ **但它被丟掉的時候畫面什麼都不說**,而「沒有 Burn」有兩種完全不同的意思:
  `Burn ───────── --` 是「還沒有資料」,整段不見是「終端機太窄」。README 現在把這兩種
  並排寫出來,因為看畫面分不出來。
- ⭐ **沒有改任何程式碼。** 版面規則是刻意的而且有測試釘著;缺的是一句話,不是一個功能。

---

## 0.40.6

- ⭐ **安裝那一節重寫成兩條路,而且都只有步驟。** 擁有者的指示:最上面先給一段
  「複製貼上就全部做完」的指令,再給介面選單的做法,兩邊都不要解釋,想看的人自己往下翻。
  ⇒ `## 安裝` 現在是 **A. 一段貼完** 和 **B. 用介面選單一步一步做**,底下原本那些長篇
  說明整段保留,改名成 `## 說明區 —— 上面每一步在做什麼`。
- ⭐ **A 那一段包含 `task.allowAutomaticTasks`,而且結尾就是驗收。** 從
  `claude plugin marketplace add` 一路到 `install.py --status`,四件事一次做完:
  外掛、CLI 狀態列、VS Code 工作、自動工作的權限。
  ⛔ 開頭第一行寫的是「**在開 VS Code 之前跑完**」—— 這樣就贏了 0.40.4 量到的那場賽跑。
- ⭐ **貼的那幾行是照著跑過才寫進去的**,不是照抄舊段落:實際執行到
  `resolved installPath = ...0.40.0` 和 `OVERALL : everything is live`。
- ⚠ **B 那一段誠實說「只有第 1 步沒有選單」** —— 外掛只能從 CLI 裝。把它寫出來,
  比讓人在選單裡找一個不存在的東西好。

---

## 0.40.5

- ⭐ **兩台機器的快照都到齊了,「賽跑」這個結論被證實,而且同步和信任兩個嫌疑都排除了。**
  ⛔ 關鍵是**起點一模一樣**:第一次開啟之前,`tasks.json` 在**兩台**都是 `(no such file)`。
  ⇒ 「那台好的是靠 Settings Sync 早就拿到檔案」是錯的 —— 它也沒有。

  | | 視窗開啟 | hook 寫出工作檔 | 差 | 結果 |
  |---|---|---|---|---|
  | 好的那台 | `08:59:19` | `08:59:41` | **22 秒** | ✅ 自己起來(`watch.alive` 08:59:56) |
  | 壞的那台 | `08:43:20` | `08:43:55` | **35 秒** | ⛔ 什麼都沒有 |

  ⇒ 差 **13 秒**。同一個機制、同一個起點,只有 session 啟動快慢不同。
- ⚠ **README 裡那個「8 秒 vs 35 秒」是舉例,不是量出來的,已經換成上面這組真數字。**
  一個看起來像測量值的舉例,就是這個 repo 到處在拒絕的東西。
- ⛔ **`.gitignore` 的快照規則太窄。** 原本只擋 `vscode-snapshots/`,而第二台機器的快照
  是用**自己的名字**進來的(`-working`)—— 第一次比對就會把別人的機器 commit 出去。
  改成 `Tools/Debug/vscode-snapshots*/`,並用 `git check-ignore -v` 驗過。

---

## 0.40.4

- ⛔ **0.40.3 講得太滿,這一版推翻它。** 那一版說「寫出這個工作的那一次開啟,永遠跑不到它」——
  **「永遠」是錯的。** 實驗 D:乾淨的 VS Code,啟動時**故意不放** `tasks.json`,
  等 log 印出 `RunAutomaticTasks: Trying to run tasks.` **之後**才把檔案丟進去:
  ```
  08:58:04.671  Trying to run tasks.
  08:58:04.682  taskNames=[]                                   ← 找不到
  08:58:05.444  updated taskNames=["Claude Usage Watcher"]     ← 跑了
  ```
  ⇒ VS Code 找不到自動工作時會**再等 10 秒**,檔案在那 10 秒內出現就**會**跑。
  ⭐ 正確的說法是「一場**賽跑**」,不是「不可能」。
- ⭐ **這也解釋了為什麼有的機器裝完開起來就好,有的不會** —— 差別只是那個 session
  在視窗開啟後幾秒才啟動。實測一台:視窗 `08:43:20` 開,hook 在 `08:43:55` 才寫檔,
  **35 秒,輸了 25 秒**。另一台贏了,就「沒問題」。
- ⭐ **要必贏,就在開 VS Code 之前先在終端機跑一次安裝腳本。** 檔案先在,就沒有賽跑。
  README 和 `--status` 兩邊的說法都改掉了。

---

## 0.40.3

- ⛔ **真正的原因找到了,而且不是 0.40.2 說的那個。** 擁有者拍了三份快照,差異只有一個:
  **第一次開啟的時候,`tasks.json` 根本還不存在**(`(no such file)`),第一次開完才有它。
  而第一次和第二次之間,那個檔案**一個位元都沒變** —— 差別只是「它已經在了」。
  ⇒ 使用者層級的工作檔一樣是 session 寫出來的,而 session 在視窗開起來**之後**才啟動,
  所以**寫出這個工作的那一次開啟,永遠跑不到它**。第二次就正常,之後每個專案都正常。
- ⚠ **0.40.2 講的 workspace trust 是真的機制,但不是這次的原因。** 那三個隔離實驗沒有錯 ——
  信任關掉的資料夾確實會安靜地不跑 —— 只是擁有者的機器上,擋住的是「檔案還不存在」。
  兩個都留著:`--status` 現在**先講**這個常見的,trace log 那一套留給「不是這個」的時候。
- ⭐ **README 的說法改正了。** 它本來說使用者層級的檔案解決了「第一次開啟」的問題。
  它解決的是**第二個以後的每一個專案**;安裝完的那一次它救不了,原因跟舊版一模一樣。
  現在寫清楚了,並且給了涵蓋那一次的方法:**開 VS Code 之前**先在終端機跑一次安裝腳本。

---

## 0.40.2

- ⭐ **量出來了:擋住自動啟動的是 WORKSPACE TRUST。** 三次隔離實驗,每次只動一個變因,
  用 `--user-data-dir` 開乾淨的 VS Code,`--log trace` 讀它自己的判斷:
  | 實驗 | 信任 | 擴充套件 | log 裡的結果 |
  |---|---|---|---|
  | A | 關閉 | 無 | `taskNames=["Claude Usage Watcher"]` ✔ 跑了 |
  | B | 關閉 | **全部真的擴充套件** | `taskNames=["Claude Usage Watcher"]` ✔ 跑了 |
  | C | **預設(開啟)** | 無 | ⛔ **一行 `RunAutomaticTasks` 都沒有** |
  ⇒ 擴充套件拖慢啟動**不是**原因(B 推翻了它);資料夾沒被信任才是,而且它在
  `RunAutomaticTasks` 印出第一行 trace **之前**就 return,所以連 log 都是空的。
- ⛔ **上一版教的看 log 方法是錯的,改掉了。** `Developer: Set Log Level...` 是**來不及的** ——
  自動工作的判斷發生在視窗啟動當中,事後調等級,log 一樣是空的(實測:`renderer.log` 全是
  `[info]`)。正確作法:**關掉所有 VS Code 視窗**,再用 `code --log trace <資料夾>` 開。
- ⭐ **新工具 `Tools/Debug/vscode_snapshot.py`。** 擁有者問的正是對的問題 ——
  「第一次開不會、第二次開會」是一個**差異**,單看一次讀數答不出來。它把決定這件事的
  五個地方(含三個沒人能用編輯器打開的 SQLite)倒成純文字,`--diff` 比兩份快照。
  ⚠ 快照要在 **VS Code 關掉**的時候拍。⛔ 快照內容是那台機器開過的每一個資料夾路徑,
  所以進了 `.gitignore`,不會被 commit 出去。
- ⭐ **它自己有 selftest,而且進了 `test_all.py`(11/11)。** 因為一個壞掉的比對會印
  `no difference` —— 那也正好是「機器沒變」的正確答案,看不出來。selftest 種一個已知的
  改動,沒被報出來就失敗。

---

## 0.40.1

- ⛔ **`--status` 把「舊名字的工作」報成「沒有工作」。** 改名落地那個小時就發生了:
  畫面上寫 `⛔ NOT in tasks.json / No usage terminal will open`,而那個工作就在那裡,
  一樣是 `runOn: folderOpen`,一樣會開終端機。現在它有自己的一句話 ——
  「在,但是舊名字」,而且說清楚那不是「不會開」,是「移除工作的程式碼搆不到它」。
  ⭐ 突變殺過:把那個分支關掉 → `an old-label task did not report as an old-label task`。
- ⭐ **自動啟動失敗的時候,現在說得出「怎麼看到原因」。** 從 VS Code 1.135.0 出貨的
  workbench bundle 讀出來的:`RunAutomaticTasks` 在**找工作之前**就把自己的
  `_hasRunTasks` 立起來,找不到就等 `onDidChangeTaskConfig` **10 秒**,等不到就
  **整個視窗放棄**;資料夾還沒被信任時則是**安靜地 return**(而 `Tasks: Run Task`
  是會跳信任視窗的)。⛔ 兩種放棄都只寫在 **Trace** 等級的 log 裡,別的地方一個字都沒有 ——
  所以 `--status` 現在直接給那一串:`Developer: Set Log Level...` → Trace → 重開 →
  `window1/renderer.log` 搜 `RunAutomaticTasks`。
- ⚠ **這個版本沒有讓自動啟動變得比較會成功。** 那是 VS Code 那一邊的競態,外掛動不了。
  它只是把「什麼都沒發生」變成「看得到是哪一條分支」。

---

## 0.40.0

- ⭐ **工作改名為 `Claude Usage Watcher`。** 擁有者的指示。VS Code 的 Run Task 清單、
  專用終端機的分頁名稱、通知裡引的那一句,全部跟著改。
- ⛔ **舊名字沒有被忘掉,而這才是重點。** 只教寫入端新名字的改名,會把舊的
  `Claude usage watch` 工作原封不動留在 `tasks.json` 裡 —— 它一樣是 `runOn: folderOpen`,
  於是每次開資料夾就開**兩個** watcher 終端機,而且移除工作的程式碼再也搆不到它。
  `install.py` 的 `LEGACY_TASK_LABELS` 記著每一個用過的名字,寫入、判斷「是不是最新」、
  移除、`Tools/clean-dispatch-guard.ps1` 全部認兩個名字。
- ⭐ **檢查用突變殺過。** 把 `LEGACY_TASK_LABELS` 從 `ours()` 拿掉 →
  `AssertionError: ['Claude usage watch', 'Claude Usage Watcher']`,也就是那兩個終端機。
- ⚠ **已經開著的那個舊終端機不會自己改名,也不會自己關。** 它是上一次開資料夾留下來的;
  重新開啟資料夾,或手動關掉它。

---

## 0.39.2

- ⛔ **「已過期」那一句也拿掉了。** 擁有者的指示:「『已過期』也不顯示」。
  `token_note()` 整個刪除,兩個顯示端 —— CLI 狀態列和 watcher —— 都不再回報 OAuth token。
- ⭐ **到期時間還是會讀,那一半不能跟著刪。** `fetch()` 靠它拒絕在一個「從檔案上就看得出
  已經死掉」的 token 上,花掉端點只允許的五次呼叫其中一次。
- ⚠ **仍然有一句 OAuth 到得了畫面,而且是刻意留的。** 那是 `fetch()` 的失敗理由,走一般的
  失敗回報路徑,而且**只有在存下來的數字也過期之後**才出現 —— 那一刻畫面上的數字就是錯的,
  這時候安靜下來,正好就是這個外掛到處在拒絕的「有自信的錯答案」。要連這一句也不要,說一聲。
- ⭐ **檢查用突變殺過。** 把 `token_note()` 放回去 →
  `token_note() is back - the bar must not report an OAuth token`。
  ⚠ 釘的是「符號」而不是「畫出來的那一行」:狀態列和 watcher 各自組自己的 note,
  對其中一行做文字斷言,看不到另一行。

---

## 0.39.1

- ⛔ **OAuth 倒數那一行不再顯示。** 擁有者的指示:「OAuth 那行不要顯示」。
  它原本在 token 壽命剩下十分鐘時開始警告,而那個警告**會自己好** —— 哪一個 Claude
  用戶端在跑,就會在到期前大約五分鐘換掉 token。所以常態是:一行出現、被讀到、
  什麼都不用做、然後自己消失。一則學會被忽略的訊息,會連旁邊那些訊息的可信度一起賠掉。
- ⭐ **「已過期」那一句留著。** token 死了就不再撈資料,整條線的數字全變成 `--`,
  而那一句是螢幕上唯一說明原因的東西。把它也拿掉,只會剩下一條什麼都不解釋的空長條。
- ⭐ **檢查用突變殺過。** 把倒數放回去 → `a live token warned: the countdown is back`。
  ⚠ 它用「剩 60 秒的**活** token」去測,那在舊警告的每一個門檻之內,所以倒數不管
  從哪條路回來都會被抓到,不會靠一個剛好的門檻矇混過去。
- ⭐ **watcher 現在先講「不用 reload 的那條路」。** F1 → `Tasks: Run Task` →
  `Claude usage watch`,在你人已經在的那個視窗直接開起來。
  ⚠ 自動啟動仍然要等資料夾開啟,而且**外面的程式做不到**:VS Code 1.135.0 的 CLI
  沒有任何選項可以叫一個「已經在跑的視窗」執行工作(實測整份 `code --help`)。
  ⇒ 這個缺口一台機器只會遇到一次 —— 使用者層級的 `tasks.json` 寫過一次之後,
  以後每一次開啟資料夾都自己來。
- ⛔ **`/dispatch-guard:status` 不再被回報成「Shell command failed」。** `--status` 只要
  有東西沒活著就回傳 1,而一個 `!` 指令回傳非零,harness 就會印出失敗、並把整份報告
  丟到 stderr —— 一份完全照設計運作的報告,在人正要靠它除錯的那一刻,看起來像壞掉的
  指令。⚠ 現在後面接一個 `echo`:真正的退出碼原封不動印出來,什麼都沒有被消音。

---

## 0.39.0

- ⭐ **計量條改看最近 30 分鐘，而不是整個 5 小時視窗。** 新參數 **`burn_window_min`**（預設 30）
  讓你自己調。⚠ **0 = 整個視窗**（穩，但要一個多小時才會發現速度變了）。
  ⛔ 小於 5 會被抬到 5 **並且在畫面上說出來** —— 更短的基準線量不出速度，設 2 不會讓計量條變靈敏，
  是會**把它永久關掉**。
- ⛔ **修掉一個 bug：`_burn_rate` 收下 `now` 卻一次都沒讀。** 它的終點是「最後一筆有紀錄的資料」，
  而歷史**只在數字有變化時才寫入** —— ⇒ 閒置時分子和分母**兩端一起凍結**，那個數字根本沒有在重算，
  只是同一個值被重畫。⚠ 實測（真實視窗）：閒置 84 分鐘後速度高報 **39%**、見底時間早報 **78 分鐘**。
  現在終點是 `now` 和當下的 `pct`。
- ⭐ **起點是「`burn_window_min` 分鐘前用掉多少」。** 一筆紀錄的值會一直有效到下一筆為止
  （沒變化就不會寫），所以「切點之前最新的那一筆」可以直接當成「切點當時的值」。
  ⇒ 基準線是**真正的 30 分鐘**，不是「上一筆剛好在多久以前」。
- ⭐ **視窗開頭的錨點留著，在它有效的範圍內。** 視窗開始後的前 30 分鐘，切點會落到視窗開頭以前，
  而視窗開始必定是 0% —— 這時候一筆紀錄都不需要。
- ⛔ **這個數字現在是刻意會抖的。** 端點只給整數百分比，30 分鐘基準線上一階就是 **0.033 %/分**，
  安靜的視窗上這個量化階梯就是訊號的大部分。實測真實歷史：25 分鐘基準線在半小時內
  **0.407 → 0.040 %/分**，而同一段時間整段視窗的數字只從 0.150 動到 0.137。
  ⇒ 之所以可以接受抖，只有一個理由：**沒有任何燃燒數字會進到 GO / PACE / STOP**，這件事有檢查釘住。
- ⚠ **實測本機的差別**：同一刻，最近 30 分鐘 **0.23 %/分**，整段視窗 **0.053 %/分** —— 差 4.4 倍。
- ⚠ **有一個前提寫在程式碼註解裡**：紀錄的空白有兩種原因，時間戳分不出來 —— 沒有花費（讀數正確），
  或**沒有人在記錄**（Claude Code 關了、機器關機）。而額度是**整個帳號共用**的。
  ⇒ 第二種情況會低報速度，方向偏危險。⛔ 「進入睡眠」標記解決不了：真正麻煩的關機正是那個
  **來不及寫任何東西**的關機。解法是**心跳紀錄**，還沒做。

---

## 0.38.2

- ⛔ **`--status` 把自己剛授予的權限報成「沒設定」。** VS Code 的使用者 `settings.json`
  是 JSONC —— 註解和多餘的逗號都合法，`json.load` 兩個都不收。`--status` 用 `load()` 讀它，
  所以整個檔案讀回來是空的，裡面每一個設定都變成「沒設定」。
  ⚠ 這不是邊角情況：`allow_automatic_tasks()` **授予權限的時候就寫了一行 `//` 註解**，
  所以一台被這個外掛授權過的機器，從那一刻起永遠回報「⛔ not set」。
  實測 2026-08-29（另一台開發機）：任務在使用者層級、正確、就位，`--status` 說權限沒開，
  而人直接讀檔案看到的是 `"on"`。⇒ 終端機沒開的時候，那一行是唯一能問的東西。
- ⭐ **改讀原始文字，而且讀的是「值」不是「鍵」。** `automatic_tasks_value()` 用一個行首
  錨定的樣式把值取出來。⛔ 不能用 `allow_automatic_tasks()` 的子字串測試：那個測試在
  「授予」那邊是對的（它的偏誤是絕不覆蓋別人已經選的值），在「回報」這邊會把 `"off"`
  講成允許，也會把一行**被註解掉的**設定算成有設定 —— 而註解掉正是人表達「我不要」的方式。
- ⭐ **檢查用突變殺過。** 換回 `json.load` → `JSONC read as unset`；換成子字串 →
  `off read as allowed`。兩個都在 `dispatch_gate.py --selftest` 裡。
- ⚠ **授予的政策沒有動。** 權限仍然只在「這次呼叫真的安裝了任務」時才寫進使用者設定。
  一個 hook 每個 session 偷改別人的編輯器設定，正是這個外掛到處在避免的驚嚇。

---

## 0.38.1

- ⛔ **煞車不讀燃燒速度，而且這件事現在被釘住了。** 擁有者的指示：
  「GO / PACE / STOP 派工或剎車都不參考這個值，先只畫圖顯示最近的燃燒速度就好。」
  ⚠ 舊的 pin 只守住「推估」，而 `burnout_min` 是**第二條進得去的路** —— 它在 `verdict()` 裡
  算、被回傳、還會寫一句話進文字。多一個 `if` 就會讓它變成煞車。
- ⭐ **這個檢查是用「強迫」做的，不是用「讀」的。** 兩個數字都被推到最壞
  （「1 分鐘後燒完」、「推估 999%」），而百分比離 `soft_pct_5h` 還有二十三點。
  判定必須維持 **GO**。⚠ 檢查也斷言強迫**有到達**那兩個數字，否則它會因為根本沒跑到那條路
  而假通過。
- ⭐ **警告照樣發出**，這正是設計本身：一句話，不是一個決定。
- ⚠ **整個燃燒計量條的研究擱置**，寫進 `Memory/notes/SHELVED-burn-meter.md`：
  量到了什麼、哪兩個先前給出去的數字**被推翻**、哪些想法**已經否決不要再提**、
  還有為什麼「先收 log 再決定」是划算的（歷史存的是原始讀數，換估算法不會讓資料失效）。

---

## 0.38.0

- ⭐ **燃燒速度改從「視窗自己的開頭」算起。** 視窗開始的那一刻必定是 0%，
  所以 `(reset − 5 小時, 0%)` 是一個**不需要任何人紀錄**的資料點。
- ⛔ **不補的話，忙碌的後半段會代表整個視窗。** 紀錄不是從視窗開頭開始的 ——
  重裝、第一次執行、機器關著都會少一段。實測（另一台機器，2026-08-28）：
  視窗 **14:10** 開始，第一筆紀錄是 **16:49，當時已經用掉 35%**。
  只讀有紀錄的部分算出 **0.48 %/分**，而整個視窗的真實平均是 **0.22 %/分**。
- ⚠ **錯的方向也跟著換了，這是要知道的部分。** 以前紀錄開始得晚會**高估**速度（偏安全）；
  補上錨點之後，一個「先閒置很久、然後爆發」的視窗會**低估**速度（偏危險）。
  ⇒ 接受這個代價只有一個理由：**這個數字現在不影響 GO / PACE / STOP**，它只是給人看的儀表。
  如果哪天推估要重新納入判定，這個錨點必須跟著重新檢討。
- ⭐ **只有一筆紀錄也能算了**，因為第二個點是視窗的開頭。以前這種情況回傳「無法得知」。
- ⚠ **實測這不是「一律變寬鬆」**：同一台機器 21:14 那一筆，
  補上前段之後是 **149 分鐘見底**，只看有紀錄的部分是 154 分鐘 ——
  沒紀錄的 11.7 分鐘裡燒掉 7%，比後面有紀錄的那段還快。

---

## 0.37.0

- ⛔ **推估暫時不再影響 GO / PACE / STOP，改成純顯示。** 程式碼是**註解掉的，沒有刪**，
  重新啟用只是把一行的註解拿掉。
  ⚠ 原因是實測的：用另一台機器的真實歷史重播，判定在**十二分鐘內翻了三次**
  （GO→PACE→GO→PACE→GO），而百分比一路平順從 **40% 爬到 52%**，
  從頭到尾離 `soft_pct_5h` 70 還有二十幾個百分點。
  ⇒ 臨界值是 `(100 − pct) ÷ 剩餘分鐘`，所以在 47%、剩 114 分的時候，
  速度差**百分之一**就會跨過去 —— 而一波派工造成的速度變化遠大於此。
- ⛔ **而且 0.35.0 之後 PACE 是有代價的**：它讓「當前的 HANDOFF.md」變成派工的前提。
  ⇒ 一次因為抖動而閃現的 PACE，會擋掉一次本來該放行的派工，
  而這個外掛自己的規則「看那個字，不要看百分比」，被一個**自己在抖的字**架空了。
- ⭐ **重新啟用之前要補的兩件事，寫在程式碼註解裡**：
  ⑴ **遲滯** —— 進 PACE 用 ≥100%，回 GO 要 <90%；單一門檻碰上會抖的輸入只會顫振。
  ⑵ **最少歷史** —— 紀錄不是從視窗開頭開始的。那台機器視窗 14:10 開始、紀錄 16:49 才有，
  當時已經用掉 35%。⇒ 忽略沒紀錄的前段，等於拿「比較忙的後半段」代表整個視窗：
  **0.48 %/分 對上全視窗平均 0.22 %/分**。
- ⭐ **燃燒計量條照常顯示**，會依情況變色 —— 這正是要觀察的東西。
- ⛔ **重置時刻收斂到最近的整分。** 實測：同一個視窗的歷史裡同時有 `19:10:00` 和 `19:09:59`。
  ⚠ 取「最近」而不是「一律進位」：`19:10:00.2` 進位會變成 19:11，整整差一分鐘，
  而且是往「視窗看起來比較長」的方向錯。
- ⭐ **閒置那一行只留需要動手的訊息。** `2 min old` 和 `idle 15m` 都在重複 `SLEEP`
  已經說完的事；⚠ 只有 OAuth 快到期留下來 —— 那是唯一一個「你不在的時候會壞掉」的東西，
  而你不在正是沒有人盯著它的時候。
- ⚠ `/Debug/` 進入 gitignore：那是為了診斷從**別台機器**抓來的真實用量資料，
  不該進入公開儲存庫，也不是這個儲存庫的狀態。

---

## 0.36.0

- ⭐ **燃燒計量條，常駐在用量長條後面**：`Burn ▓▓▓░░░░░░ 1.20%/m · 44m left`。
  ⇒ 它回答一個往前看的問題：**我還可以繼續燒嗎**。長條量的是「預算還能撐多久」相對於
  「這個視窗還剩多久」—— **滿格 = 這個視窗會在你燒乾之前先重置**。
  ⚠ 它是比值不是存量：慢下來會「回升」，因為它量的是兩個時鐘會不會交叉。
- ⛔ **這一段的顏色是反的**，而且**不能**用 `colour_warn_pct` / `colour_alarm_pct`：
  其他地方百分比高是壞事，這裡滿格是好事，共用門檻會把「安全」畫成紅色。
- ⛔ **「算不出來」絕不畫成空長條或 0。** 在一個「空 = 危險」的欄位裡，
  把「沒資料」畫成空的，說的是跟事實相反的話。它顯示 `───────── --`。
- ⚠ **第一版設計是 sparkline，砍掉了**，因為它答錯問題：歷史只在「數字真的動了」才寫一行 ⇒
  安靜一小時**不會**畫成低格，它**根本不會出現**。那個橫軸看起來像時間，其實不是。
- ⚠ 成本實測 **2.47 毫秒**／次渲染，狀態列每 `refresh_seconds` 才畫一次。

---

## 0.35.0

- ⛔ **handoff 從「STOP 時要做的事」變成「派工的前提」。** 舊設計假設 agent 撞到 STOP 時
  還有一個回合可以寫 —— ⚠ 而真正的強制中斷（伺服器直接拒絕）**不給那個回合**，
  於是 resume 醒來時硬碟上沒有任何東西說明剛才在做什麼。
  ⇒ 用量讀到 PACE 或 STOP 之後，任務資料夾裡沒有「當前的」HANDOFF.md 就**拒絕派工**。
- ⭐ **「過期」是獨立的一種狀態，而且是長度檢查看不到的那一種。**
  三個視窗以前寫的 handoff 檔案存在、長度也夠，但描述的是已經不存在的工作 ——
  而一個照著錯誤指示動作的 resume，比一個「知道自己在重建」的還糟。
  ⇒ 三種狀態分開回報（沒有／只是佔位／過期），因為補救方式不同。
- ⭐ **`require_handoff_past_soft`，預設 true。** 兩種失敗並不對稱：拒絕是「大聲的」、
  代價是一次檔案寫入；不拒絕是「安靜的」、代價是一整個視窗。
  ⚠ 它只擋「派工」，而且 soft 門檻以下永遠不觸發。
- ⭐ **設成 false 會改變兩件事**（設定檔註解裡兩件都寫了）：派工放行，而且 `--arm`
  不再因為沒有 handoff 而拒絕 —— resume 改用一份**重建提示詞**醒來。
  ⛔ 那份提示詞把來源**按成本排序**並附**絕對路徑**（progress.md → git → 任務資料夾），
  「禁止」讀 session 逐字稿，「禁止」重做已經 commit 的工作，
  並且把寫 handoff 當成**第一個動作**，這樣下一次中斷才不會一模一樣。
- ⭐ **`auto_arm_resume`，預設 true。** arm 是唯一一個「漏掉就救不回來」的步驟。
  它 arm 給「這次派工的那個資料夾」，排在「正在擋住你的那個視窗」的重置；
  ⛔ 而且**只 arm 一次** —— 除非重置目標移動了（煞車從 5h 翻成 7d），那時候會重新 arm。
- ⚠ `HANDOFF.md` 和 200 字元底線現在只有**一份定義**，在 gate 裡（resume.py 本來就 import 它）。
  兩份門檻就是兩次「gate 拒絕、resume 卻接受」的機會。

---

## 0.34.0

⛔ **從舊版更新請先跑 `Tools/clean-dispatch-guard.ps1` 再重裝**，或者手動把 config 裡的
`soft_pct` / `hard_pct` / `seven_day_binding_pct` 改成下面四個新鍵 —— 舊名一律**不再讀取**。

- ⛔ **煞車以前完全不看七天視窗。** 它只讀五小時的百分比，七天的數字只產生一句**文字**、
  從來不影響判定。⇒ **7d 99% 配 5h 0% 會被判成 `GO`**，然後一直派工到「伺服器」拒絕為止。
  兩個數字都是真的，答案是錯的 —— 這是 owner 回報的。
- ⭐ **一個視窗一對門檻，共四個：**

  | 鍵 | 預設 |
  |---|---|
  | `soft_pct_5h` | 70 |
  | `hard_pct_5h` | 85 |
  | `soft_pct_7d` | 95 |
  | `hard_pct_7d` | 97 |

  ⚠ 7d 那一對故意設得高：那個視窗通常不是限制，在 70% 就 PACE 會白白拖慢一整週的工作。
- ⭐ **兩個視窗取比較嚴的那個，而且判定會講出是哪一個在管。** 看到 `5h 0%` 旁邊寫著 STOP
  又沒被告知原因的人，會認為煞車壞了 —— 而一個被認為壞掉的守衛就是一個會被關掉的守衛。
  ⚠ 平手時算五小時的，因為那是比較近、比較可行動的那一個。
- ⛔ **七天的 STOP 和五小時的 STOP 不是同一個指令。** 續跑要排在「七天」的重置之後，
  那可能是好幾天以後，判定文字會直接這樣寫。
- ⚠ **軟化是「逐視窗」判斷的。** 距離重置很近時門檻會軟化一級 —— 五小時視窗還剩 12 分鐘的
  STOP 值得軟化，七天視窗還剩三天的不值得，而共用一個判斷會把兩個一起軟化。
- ⛔ **順手修掉一個會把整週丟掉的早退。** 五小時視窗「已經重置」時，程式以前會**當場回 GO** ——
  所以一個週額度已經燒光的帳號，在五小時視窗一翻頁的瞬間就被告知 GO。
- ⚠ `seven_day_binding_pct` 移除，那句「BINDING」現在用 `soft_pct_7d` 判斷。一個東西一個名字。

---

## 0.33.0

- ⛔ **`--watch` 的整行比終端機寬，所以每一次重繪都留下一列殘骸。**
  ⚠ 成因不是看起來那樣：`_line()` **本來就會**裁到寬度 —— 是 `watch()` 又在前面加了時間、
  後面加了判定字，**16 欄沒有人扣掉**。實測寬度 150：中間那段 149 字元，送到終端機的是 **165**。
  ⇒ 換行了，而 `\r` 只回到**最後一個視覺列**、`\033[K` 只清那一列，
  所以每次重繪都把自己的第一列永遠留在畫面上。
- ⭐ **閒置時只畫一次，然後停止重繪。** 這一條把缺陷從根上移除，而不是緩解：
  **沒有東西在重繪的行，不管多寬都不可能留下殘骸**，閒置的機器也不會整夜捲出一堆一樣的行。
  ⚠ 醒來之後會重置，所以下一段安靜期一樣會標記自己。
- ⭐ **閒置那一次的內容不變 —— 數字保留、不上色、判定字變成 `SLEEP`。**
  （owner 的規則：凍住的數字在「抓取失敗」時才危險，**沒有人在工作就沒有人在花**。
  風險只在恢復工作那一刻，而 `should_fetch()` 同一刻就恢復抓取。）
  ⚠ `SLEEP` 只在畫面上，**永遠不會進到 `verdict()`** —— gate 讀那個函式判 GO/PACE/STOP。
- ⭐ **資訊太多的時候改用兩列，而不是把東西丟掉。**
  用量長條和判定字留在第一列，Context 長條、模型、說明移到第二列，**兩列各自裁到寬度**
  （兩列各自會換行，就是原本那個缺陷發生兩次）。就地重繪會把游標移回上一列；
  列數只增不減，所以不再使用的那一列會被**清掉**，而不是留著一行沒人會覆蓋的舊字。
- ⭐ **模型限定視窗的圖表**（這個帳號有在跑的話）。⛔ 回應裡**沒有**「能不能用」的欄位，
  這是實測不是假設：兩個帳號的擷取裡那一列**都在**，`is_active` **兩邊都是 false**
  （19% 時也沒翻），而 `nimbus_quill` 在那一列讀 19% 時仍然是 0.0 —— 那是**反對**它是
  Fable 對應欄位的證據。⇒ 所以這一條回答資料回答得了的問題：**有沒有一個限定視窗正在跑**
  （`percent > 0` 或 `resets_at` 有值）。⚠ 有權限但這週沒用過的帳號會看不到，直到第一次使用。
  ⭐ 模型名稱不寫死 —— 那一列自己會報名字。
- ⭐ **這個五小時視窗會在幾分鐘後燒光。** 「照這個速度到重置時是 175%」講了會用完，
  沒講**什麼時候**，而「什麼時候」才決定還有沒有空間再派一波。
  ⛔ 它和推估**共用同一次取樣**：兩次取樣會在邊界不一致，於是同一行上會出現
  「projected 175%」旁邊寫著「重置後才會用完」。
  ⚠ `None` 的意思是**算不出來**，永遠不是「安全」—— 沒有歷史、只有一列、跨度不到五分鐘、
  速率平的或在下降，四種都回 None，而且每一種都有檢查。
- ⚠ 那段 110 字元的說明也縮短了：OAuth 警告拿掉「open a Claude session to refresh it」，
  閒置說明從「no session active for 7h-35m; not fetching」變成「idle 7h-35m」。

---

## 0.32.0

⛔ **從舊版更新請先跑 `Tools/clean-dispatch-guard.ps1` 再重裝。**
這一版把每一個名字統一了，而且**不保留任何舊名相容**。

- ⭐ **一個東西一個名字。** 起因是 owner 發現自己在 config 裡寫的鍵名和文件寫的不一樣，
  於是那個開關一直沒有生效 —— 而**沒有任何東西會說**。

  | 舊 | 新 |
  |---|---|
  | `debug.token_usage_history` | `debug.token_usage` |
  | `limits.json` | `token_usage.json` |
  | 設定鍵 `limits_file` | `token_usage_file` |
  | `token_usage_history-<戳記>.jsonl` | `token_usage_history_<戳記>.jsonl` |
  | `usage-response-<戳記>.jsonl` | `API_response_usage_<戳記>.jsonl` |
  | `model_prices.spawn` | `model_pricing.spawn` |
  | `dispatch-gate.log` | `dispatch_gate.log` |
  | `dispatch-gate-error.log` | `dispatch_gate_error.log` |
  | `resume-failed.json` | `resume_failed.json` |
  | `asked-vscode-task` | `asked_vscode_task` |

- ⭐ **規則寫下來了**：這個外掛自己的東西一律 snake_case，連字號只出現在時戳裡；
  副檔名說明「格式」（`.json` 一份文件、`.jsonl` 一行一筆、`.log` 純文字）；
  標記檔一律 `<主題>.<種類>`。⚠ 唯一的例外是 `API_response_usage_*`，
  它跟設定開關 `debug.API_response_usage` 完全同名，那比規則一致更有用。
- ⛔ **`.jsonl` 沒有改成 `.json`，這是刻意的。** 那兩個檔是一行一個 JSON，
  改副檔名會讓 `json.load()` 直接爆掉、編輯器從第 2 行開始整份標紅。
- ⛔ **舊名一律不再被讀。** `keep_history`、`token_usage_history`、`limits_file` 都不再有效；
  舊檔名的 log 也不再被讀取或清理。⚠ 所以一份還寫著舊名字的 config 拿到的是**預設值**。
- ⭐ **`install.py --status` 會把 config 裡每一個已廢棄的鍵點名並標成 `⛔ IGNORED`。**
  一個「被忽略的設定」天生就是安靜的 —— 這份報告是它唯一會現身的地方，
  所以它是這次拿掉相容性之後的補償控制。

- ⛔ **執行路徑裡不再有版本號。** 外掛裝在
  `~/.claude/plugins/cache/dispatch-guard/dispatch-guard/<版本>/`。hook 不受影響
  （`hooks.json` 用 `${CLAUDE_PLUGIN_ROOT}`），⛔ 但狀態列指令、VS Code 工作、
  以及 gate 給模型的每一個指令，存的都是寫死的絕對路徑。
  `update` 會搬走目錄卻**留著舊的**，所以舊路徑照樣跑得動、跑的是舊程式，而且看起來一切正常。
- ⭐ **改成指向一個永不改變的檔案**：`~/.claude/dispatch-guard/run.sh`（Windows 工作用 `run.cmd`），
  它會轉發到目前這一份外掛。gate 在每個 session 開始時把它對準正在跑的那一份；
  ⛔ 而且**它自己也會找** —— 存的路徑不在了就去找最新安裝的那一份。
  那段「更新之後、下一個 session 之前」的空窗，正是舊的靜默失敗住的地方。
- ⚠ **第一版的檢查是瞎的，這件事值得寫下來。** 它去搜尋 `/<數>.<數>.<數>/`，
  結果**把 bug 放回去也照樣通過** —— 因為在開發用的 checkout 裡，外掛住在
  `C:/WorkSpace/dispatch-guard`，那裡本來就沒有版本號。⇒ 改成斷言「正向性質」：
  每一條對外路徑都必須走 shim。這個版本的突變測試會被殺掉。

---

## 0.31.0

- ⭐ **模型價格改成從 Anthropic 官方定價頁抓，不再手打在原始碼裡。**
  `hooks/model_pricing.py` 解析
  [官方定價頁的 markdown](https://platform.claude.com/docs/en/about-claude/pricing.md)
  產生 `model_pricing.json`，裡面同時有 epoch 和 `YYYY-MM-DD HH:MM:SS`（UTC 與本地各一份）。
- ⛔ **手打的那張表本來就已經錯了，而且沒有任何東西會說。**
  它把 Claude Haiku 3.5 標成每百萬輸入 token $1；公告價是 $0.80。
  那一列不是抄來的，是從 harness 的權重函式推出來的 ——
  ⇒ 這正是「一張沒辦法跟來源對照的表會安靜地飄走」的實例。
- ⛔ **另一條路被否決了，理由是對的。** 先前的做法是去讀已安裝的 Claude Code 執行檔裡的
  `pricing` 欄位。⚠ 沒更新 Claude Code 的機器就會拿到舊目錄的價格 ——
  那不是比較新，只是換一個地方過期。官方頁是唯一不依賴任何本機安裝是否夠新的來源。
- ⛔ **`GET /v1/models` 沒有價格欄位。** 它回傳 `id`、`capabilities`、`created_at`、
  `display_name`、`max_input_tokens`、`max_tokens`、`type`。這不是沒找到，是 API 就沒有。
- ⭐ **背景更新，永遠不阻塞。** 超過 `model_price_hours`（預設 24）gate 會 fork 一個
  detached 子行程；發現過期的那個 session 繼續用手上的表，新數字給下一個 session。
  ⛔ hook 裡絕不做同步 HTTP —— 那會讓每一次工具呼叫都等網路，慢的 proxy 跟當掉的外掛
  從椅子上看起來一模一樣。
- ⛔ **失敗不會清空表。** 抓不到、或抓到 200 但表格改了形狀解析不出來，都保留舊檔。
  最後一次嘗試寫進 `model_pricing.status`，所以「抓了一個月都失敗」不會看起來像
  「本來就不需要抓」—— session 開場的 context 會講。
- ⛔ **`"model_price_update": false` 是「不要連網」的開關。** 這個功能之前，這個外掛從不連網。
  關掉之後用隨儲存庫出貨的種子表，上限照樣執行，只是數字不再變動。
- ⭐ **上限在派工「之前」就告訴 agent。**（owner 的要求：只用 hook 擋，agent 只會想繞過。）
  session 開場的 context 會寫出可以派哪些家族、不可以派哪些、以及目前價格；
  每一份子任務提示詞前面那個區塊的第 7 條帶同一份清單，所以再往下派的 agent 也被綁住。
- ⛔ **skill 和提示詞樣板裡的價格數字全部移除**，只留規則。
  ⚠ 留著就是把飄移換個地方而已：gate 用一個價格拒絕、提示詞卻承諾另一個價格。
  有一項檢查斷言兩邊都沒有再出現價格字面值，而且那個檢查本身有 mutation check。
- ⚠ **讀不到價格表時 fail open 並記 log**（`MODEL-PRICE-TABLE-MISSING`）。
  沒有表的話每個模型都會被判成「不認得」而被拒絕 —— 一個把工作鎖死的成本閘門，
  就是一個會被解除安裝的成本閘門。

---

## 0.30.1

- ⛔ **鏡像會刪掉那個「讓工作紀錄保持私密」的檔案。** 為了不覆蓋 public 的
  `.gitignore`，我把它從鏡像的「來源側」拿掉 —— 而鏡像會刪除「目標有、來源沒有」的東西。
  ⇒ 下一次發佈就會把 public 的 `.gitignore` 刪掉，也就是唯一讓 `Memory/` 不外流的那個檔案。
  是 owner 指出來的（`3acb0fb`）。
- ⛔ **發佈前先確認目標能不能 commit。** 舊版是先複製、先 staged 三十個檔案，
  然後才發現那個儲存庫沒有 git 身分（`44bc4c5`）。
- ⚠ 移除用 `--ignore-unmatch` staged，因為大部分檔案本來就沒被追蹤（`745bb30`）；
  ignore 清單改成涵蓋「一個被整包複製的資料夾實際會帶來的東西」（`aaa6a88`）。
- ⭐ **`Tools/PUBLISHING.md`**：「更新 public repo」變成一行指令，而且寫下來了 ——
  每一條規則都附上「產生它的那一次失敗」（`7d5c8aa`）。
- ⭐ **`history_keep_days`，預設 30。** `history_dir` 裡最後修改時間超過這個天數的檔案會被
  整個刪掉。⛔ 只刪整個檔案，永遠不裁切 —— 裁切會留下一份「看起來完整、其實不是」的紀錄
  （`f24f12f`）。
- ⛔ **「狀態目錄下的 logs/ 資料夾」不是任何人指得出來的地方。** 現在寫出絕對路徑
  `~/.claude/dispatch-guard/logs/`。⚠ 而且 `state_dir()` 自己的 docstring 是錯的 ——
  它寫 `~/.claude/`，實際回傳 `~/.claude/dispatch-guard`（`d018d97`）。
- ⭐ **`config.json` 一個位元組都不寫。** 這是第三種設計，也是第一種沒有陷阱的：
  整個複製 `config.example.json` 會「釘住」每一個值，之後移動的預設值永遠到不了那台機器
  —— 那花了兩次重裝才找出來（`dcae793`）。
- ⚠ **`Tools/Debug/scratch/` 留著的理由被拆成兩半**：它作為「唯一出口」不是選配的
  （「跑完 `git status` 必須乾淨」正是靠它才是真的檢查），但那些留下來的檔案
  只對「已經知道它們存在的人」有用 —— 所以失敗報告現在會指出那個資料夾（`ab563b5`）。

---

## 0.30.0

- ⭐ **一行指令發佈 public 快照**：`python Tools/publish-public.py --push`。
- ⛔ **「差異」會安靜地漏掉刪除。** 「複製 0.24.0 之後改過的檔案」會帶走新增和修改，
  卻讓一個在私有端刪掉的檔案永遠活在 public，而且沒有任何東西會發現。
  ⇒ 腳本改成**鏡像**整棵樹：來源沒有的，目標就移除。
- ⚠ 它第一次跑的時候拒絕了自己 —— 那是設計，不是意外。

---

## 0.29.0

- ⭐ **安裝可以在「沒有模型」的情況下說出它做了什麼。**
  owner 定的前提：假設使用者安裝的時候**已經沒有用量了**，而安裝仍然必須完成。
- ⛔ **沒有預算就沒有模型輪次** —— 所以每一個以「⭐ TELL THE USER:」開頭的 SessionStart 備註，
  都是在對一個不會執行的東西下指令。其中三個描述的是「已經寫進某人設定檔或儲存庫」的改動。
- ⛔ **gate 的 SessionStart 根本沒有通往「人」的管道。** 它印純文字，而那個事件上的純 stdout
  只會變成模型的 context。
- ⇒ `maybe_install_vscode_task`、`maybe_repoint_statusline`、`maybe_adopt_statusline`
  現在回傳 `(context, screen)`：context 那一半給模型（如果有的話），
  screen 那一半用 `systemMessage` 直接到人的螢幕上。

---

## 0.28.0

- ⭐ **watcher 現在會證明自己在跑，不再只是「有被定義」。**
  `--watch` 會去 touch 狀態目錄裡的 `watch.alive`，`--status` 讀它的年齡：
  `usage watcher : RUNNING - last drew 0 min ago`。
- ⛔ **那是兩個不同的問題。** 在提出這件事的那台機器上，工作**一直都在而且正確**，
  終端機還是沒出現。⇒ 一個定義證明的是意圖，不是行程。

---

## 0.27.0

- ⛔ **`--status` 回答不了它自己被造出來要回答的那個問題。**
  它報告狀態列，對 VS Code 的 watcher 工作**一個字都沒說**。
  在提出這件事的那台機器上，工作從頭到尾都在而且正確，而報告講不出這件事 ——
  於是「沒有用量終端機」變成一場四個指令的搜捕，而不是一行答案。
- ⭐ 現在**逐一 VS Code 使用者目錄**回報那個工作在不在、對不對。

---

## 0.26.1

- ⭐ **找不到東西可清的時候，也要告訴人怎麼安裝。**
  跑清理程式然後被告知「這裡什麼都沒有」的人，通常離安裝只差一步 ——
  舊版卻在那個「下一個指令最明顯」的時刻停在死路上。
- ⚠ 兩個結尾都從**同一份定義**取得那段指令；兩份指令會在其中一份改動時分岔，
  而一個印出過期安裝指令的清理程式，就是一個人最後讀到的那句小謊。
- ⛔ 空的那個情況也會講出它**沒辦法告訴你的事**：「資料夾找錯，看起來就跟一台乾淨的機器一模一樣」。
- ⭐ **`debug.API_response_usage`，預設 false。** 打開之後，usage 端點回傳的每一個回應都會被
  **整個** append 到 `<history_dir>/usage-response-<戳記>.jsonl`，一行一個 JSON 陣列。
  ⚠ 理由：解析器只留 `five_hour` 和 `seven_day`，其他全丟。2026-08-27 有一個關於五小時視窗
  邊界的問題能被回答，純粹是因為 `resets_at` 剛好是留下來的兩個欄位之一 —— **是運氣，不是設計**。
  ⛔ 呼叫點在 `if not five: return` **之前**，因為那個提早返回正好發生在
  「解析器看不懂的回應」上，而那正是診斷最需要的形狀。（這一個 feat 沒有自己的版本號，
  它跟著 0.26.1 一起出貨。）

---

## 0.26.0

- ⛔ **清理程式在「還沒有東西可以同意」的時候就要求同意。**
  回報：它印出 `target : C:\Users\...\.claude`，後面接「things will be deleted」——
  合理的讀法就是「它要刪掉整個 Claude Code 目錄」。它從來沒有那樣做（那個路徑是它「看」的地方），
  但在一個破壞性動作的確認提示上，文字說的是另一回事。
- ⛔ **而那個確認把事情弄得更糟**：它要求把路徑的最後一段打回來，也就是 `.claude` ——
  於是讀起來變成「輸入 .claude 以確認刪除 .claude」，正好強化了標題造成的誤讀。
- ⇒ 照 owner 定的形狀重寫：**不用任何參數**，先列出要刪除／要編輯的每一項，
  然後才要求輸入 `confirm`（不分大小寫），預設什麼都不做。

---

## 0.25.0

- ⭐ **`Tools/clean-dispatch-guard.ps1`** —— 清掉舊安裝的每一個痕跡：哪些資料夾、哪些檔案、
  哪些設定檔裡的哪些值。
- ⛔ **外掛會自癒，為什麼還需要清理程式。** 過期的狀態列和過期的 VS Code 工作從 0.13.0 起
  都會自己修好，所以多數升級不用做任何事。**永遠不會自癒的**是每一個「曾經叫這個外掛記住」的東西：
  0.11.0 之前寫下的 `config.json` **釘住了每一個值**，之後的預設值永遠到不了那台機器；
  被改名的鍵是**被忽略、不會警告**的。
- ⛔ **而它在安全之前，先解除安裝了一個正在運作的外掛。**
  一個測試沒有在子 PowerShell 裡改掉 `$HOME`，`-Apply` 就對著真正的 `~/.claude` 跑了。
  ⇒ 四項修正：先印出目標並要求打字確認、路徑改成注入（`-ClaudeHome`）、
  用原始文字偵測 JSONC、每個檔案每次執行只備份一次。

---

## 0.24.1

- ⭐ **安裝步驟前面多了「步驟 0」**：先設定 VS Code 的 **Allow Automatic Tasks**，
  那個通知就不會出現。⚠ 舊的順序有一個「只能靠**錯過**才會遇到」的步驟：
  那個通知會自己淡掉，而拒絕它（或根本沒看到）會讓 watcher 工作**被寫進去、在 Run Task 看得到、
  但開資料夾時永遠不啟動**，任何地方都沒有錯誤訊息。
- ⛔ **而 README 裡那個指令名稱根本不存在。** 它寫 `Tasks: Allow Automatic Tasks`。
  沒有那個指令 —— 對著出貨的 VS Code 1.135.0 實測過。

---

## 0.24.0

- ⭐ **模型的選擇規則搬進 skill 裡，不再只是派工那一刻的拒絕。**
  owner 的理由是對的：**一條 agent 只在「被拒絕」時才遇到的規則，
  就是一條它會想辦法繞過的規則。** 規則要在它決定之前就在它手上。
  ⇒ `dispatch-protocol` 現在有一節「派工之前就選好模型」，帶價格表、
  `best` = fable 這個陷阱、以及「不寫 `model` 永遠放行」這條安全預設。
  「五種會被拒絕的情況」變成六種。
- ⭐ gate 注入到**每一層**子任務提示詞的區塊也加了同一條（第 7 條）。
  三層之下、沒讀過任何 skill 的 agent 也拿得到，而上限的數字是即時代入的。
- ⭐ **`model_ceiling`（模型名稱）換成 `max_model_price`（數字），預設 5。**
  單位是每百萬「輸入」token 的美元。
  ⛔ 為什麼是數字不是名稱：**名稱會過期，數字不會。**
  `opus` 在 2025 年的意思是 $15，現在是 $5 —— 一個用名稱寫的上限，
  會在某個家族被重新定價的時候安靜地改變它允許什麼，
  而那正是一個成本上限絕對不能做的事。
  ⚠ 模型名稱仍然會被接受並換算，因為那是手會順手打出來的東西。
- ⭐ **對照表在哪裡，現在講清楚了：** `hooks/dispatch_gate.py` 的 `MODEL_PRICES`
  （一個模型一列，抄自出貨目錄的 `pricing` 欄位），
  說明在 `config.example.json` 的 `max_model_price`，
  而 skill 裡有四列摘要。⇒ 出新模型的時候，要更新的就是那張表。
- ⛔ **兩份表會分岔，所以有檢查。** `Tools/Debug/test_guards.py` 會拿 skill 那四列
  去問 gate 真正在用的 `model_price()`，包括「每個家族標示的範圍上限要等於
  那個家族最貴的模型」。⚠ 這一項做過變異驗證：把 skill 裡 opus 的價格改成 8，
  檢查會失敗並印出兩邊的數字。這個 repo 一小時前才修過同一類的文件分岔缺陷。
- ⚠ log 的字樣跟著改：`MODEL-PRICE-LIMIT-OFF` / `-UNKNOWN` / `-CLAMPED`。

---

## 0.23.2

- ⛔ **0.23.1 的 commit 訊息寫了「這個性質現在有檢查了」，但那個檢查不存在。**
  它是一次一行式的腳本，跑完就消失，沒有進 repo。
  ⇒ 在這個 repo 裡這不是小事：整份 CHANGELOG 最上面那則安全公告講的就是
  「自我檢查全綠、實際上什麼都沒強制」。
  一則永久紀錄聲稱一個已經不存在的檢查，是同一個形狀的錯。
- ⭐ 所以把檢查補成真的：`Tools/Debug/test_guards.py` 的 `case_skill_copies()`。
  它斷言每個 skill 目錄裡 `SKILL.md` 有 frontmatter（`name` 要等於目錄名）、
  而 `SKILL.zh-TW.md` **沒有** frontmatter 並且還在自稱「不是 skill 本身」。
  ⛔ 理由：對照版有 frontmatter 就會在同一個名字下註冊「第二支 skill」——
  正是 0.23.1 重寫第 19 條要禁止的那個重複。
  順便也斷言沒有任何 live skill 還在指向使用者層級的複本。
- ⭐ 這個檢查本身做過變異驗證：把 frontmatter 加回對照版，檢查會失敗並指名原因。
  檢查從 13 項變成 14 項。

---

## 0.23.1

- ⛔ **`unattended-work` 第 19 條（安裝）講的是「外掛還沒帶這支 skill 之前」的散布方式，
  而且它教使用者去做「現在這個模式明文禁止」的那一件事。**
  2026-08-27 在一台使用中的機器上實測。
  原文要你裝在 `~/.claude/skills/unattended-work/`、
  然後「改版本控制的那一份、部署覆蓋使用者那一份」。
- ⛔ 三句話，三句都已經變成錯的或有害的：
  ⓵ 使用者層級的那一份現在是**重複品** —— 外掛自己就註冊了這支 skill
  （`dispatch-guard:unattended-work`），同一個名字下兩個檔案，
  session 到底載入哪一個從外面看不出來。實測那天兩份除了換行符號以外逐位元組相同，
  而從下一次發布開始就會安靜地分岔。
  ⓶ 「改工作區那一份再 cp 覆蓋」這條路徑**已經不存在**：唯一來源是這個 repo，
  改動透過外掛更新送達，改在任何已安裝複本上都會被安靜覆蓋。
  ⓷ 開場提醒**現在是外掛自己出的**（`hooks/unattended.py`），
  再自己加一個 settings.json hook 只會得到一則逐位元組相同的重複訊息 —— 這也實測過。
- ⭐ 第 19 條重寫：外掛本身就是安裝、禁止第二份複本、改動走上游、
  內建提醒與它的關閉開關（`CLAUDE_PLUGIN_OPTION_ANNOUNCE_UNATTENDED_WORK=false`）。
  ⚠ ACTIVE 確認行那條規則**原封不動保留** —— 沒印出來就等於沒有東西載入它，
  而 hook 有觸發不等於規則有被遵守。沒印出來時的退路也保留：
  去已安裝的外掛路徑讀這個檔案，然後照樣遵守。
- ⭐ 同一個世代的過期文字掃過一遍，而且帶正向對照 ——
  否則「grep 沒中」會被當成「沒問題」。只有這兩份 skill 有問題：
  README 與 CHANGELOG 裡的 `user-level` 講的是 VS Code 的 `tasks.json`，
  跟 skill 散布無關、是正確的，沒有動。
- ⚠ 只改文字。`hooks/*.py` 一行都沒動 —— 提醒機制本來就是對的，過期的只有散文。

---

## 0.23.0

⭐ **兩個修正，兩個都是 owner 指出來的。**

- ⛔ **`unattended-work` 不再是派工的必要條件。** 0.22.0 把它做成必要，owner 推翻了，
  而理由是對的：**skill 存在的目的是給 agent 一套「做事的方式」，不是用來設閘門**，
  而這個外掛的職責是派工紀律，不是無人職守。
  有人盯著螢幕派子任務的時候，他需要的是 `dispatch-protocol`，
  審查輪次、停滯測試、收尾門檻對他沒有用。
- ⭐ `require_skills` 這個清單換成兩個布林值：
  `require_dispatch_protocol`（預設 **true**）、`require_unattended_work`（預設 **false**）。
  ⇒ 兩支要不要綁在一起，變成一個開關、由你決定。
  ⚠ `require_unattended_work` 關著的時候，`guard_unattended_first` 仍然每個 session
  「唸一次」—— 那是提醒，不是閘門。
- ⛔ **模型計價改用「已公布的資料」，而且改成「每個模型」而不是「每個家族」。**
  來源是出貨的模型目錄裡每一筆的 `pricing` 欄位：`tier_<輸入>_<輸出>`，每百萬 token 美元。
  ⇒ 因為一個家族「不是」一個價格：`claude-opus-4-0` 是 tier_15_75、
  `claude-opus-5` 是 tier_5_25 —— 同一個家族，輸入價差三倍 ——
  而 `claude-sonnet-5`（tier_2_10）比 `claude-sonnet-4-6`（tier_3_15）還便宜。
  ⛔ 家族級的數字把它們當成一樣，於是 `claude-opus-4-0` 會毫無阻礙地通過 `opus` 上限。
- ⛔ **而 `mythos = 10` 那個數字是我「推」的，不是我「讀」到的 —— 這是這次修正的重點。**
  我從 `advisor_rank` 推出來，而這個檔案自己的註解就寫著不可以自己編數字。
  目錄的 `pricing` 欄位一直都在，根本不需要推論。
  ⭐ 那個數字後來證明是對的（`claude-mythos-5` 確實是 tier_10_50），
  而「值是對的」正是讓「方法是錯的」這件事更該修，而不是更可以放過。
- ⭐ 光寫家族別名的時候，用「它實際解出來的那個模型」計價：`opus` = claude-opus-5 = $5，
  來源是目錄的 `latest_per_family`。這張表沒見過的版本（例如 `claude-opus-6`）
  會用它的家族計價，⚠ 而那個假設會記一行 `MODEL-PRICE-ASSUMED`，因為它是這個檢查裡
  唯一一個「推論」而不是「讀數」的地方。
- ⚠ **`[1m]` 後綴被去掉，沒有另外計價**，而這是限制不是決定。
  `opus[1m]` 是一個真的變體（執行檔裡顯示成 "Opus 1M"），
  但目錄一個模型只公布一個 `pricing`，沒有為長 context 變體公布第二個；
  harness 自己的帳也只是把那次請求丟進另一個桶子（`longCtxCost`），沒有乘上任何倍數。
  ⇒ 沒有可用的公布數字，所以這裡不編一個。寫進「做不到的事」那一節。

---

## 0.22.1

- ⛔ **這條規則底下有一個「從外面測不到」的假設，所以讓它自己會報案。**
  假設是：harness 真的會為 `Skill` 這個工具觸發 PreToolUse / PostToolUse。
  出貨執行檔裡「沒有」豁免清單、「沒有」對 Skill 的特例，派送也是對工具名稱通用的
  （`preToolUseMatcherCoversTool`），而且參考文件寫 `PostToolUse` 是「成功之後」才跑 ——
  所以記在 PostToolUse 是對的，被拒絕的 Skill 呼叫不算載入。⚠ 但「沒有反證」不是證明，
  而萬一是錯的，這條規則會永遠拒絕每一次派工。⇒ 從同一個 session 的**第三次拒絕**開始，
  訊息不再假設是 agent 的錯，而是直接指出另一種可能，兩個管道都講：
  agent 被告知停下來講出來，而螢幕上那行叫你去 `.claude/dispatch-gate.log` 找 `SKILL-SEEN`，
  找不到就設 `require_skills: []`。⭐ 一個不存在的訊號，絕不可以跟「規則正常運作」長得一樣。

---

## 0.22.0

- ⛔ **兩支 skill 沒有都載入，就一律拒絕派工**（`require_skills`，預設兩支都要）。
  `dispatch-protocol` 講一波派工怎麼規劃、怎麼落到硬碟、怎麼配速；
  `unattended-work` 講它怎麼被審、什麼時候可以不問 owner、什麼時候該停。
  兩支都沒載入就派工的 agent，是在沒有規則的情況下工作。
- ⚠ **這一條每一次都拒絕，不是只拒絕一次。** 這是相對於 `guard_unattended_first`
  刻意的加嚴 —— 那一條唸一次就讓路。⭐ 站得住腳的理由：修法永遠在 agent 手上，
  叫一支 skill 就是一次它做得到的工具呼叫。
  而 SessionStart 那一行現在會先指名這兩支，所以那個拒絕不會是驚喜。
- ⛔ **殘餘風險寫出來，不藏起來：** skill 註冊本身壞掉的話，那個 session 就不能派工。
  `require_skills: []` 是逃生口，而它屬於「你」——
  拒絕訊息刻意不告訴 agent 那個鍵，因為一條會講出自己關閉開關的規則就是一條會被關掉的規則。
- ⚠ **兩個開關衝突，解掉而不是忽略：** `announce_unattended_work=false` 的意思是
  「我不要這支 skill」，所以它會把 `unattended-work` 從必要清單裡移除。
  一個開關一個意思。`dispatch-protocol` 沒有這種開關，所以照樣必要。
- ⭐ 一支 skill 不管用哪一種寫法都算載入：`unattended-work`、
  `dispatch-guard:unattended-work`、`apps/web:unattended-work`。
  否則「載入了」會變成取決於它被怎麼打出來。

---

## 0.21.1

- ⛔ **九條守衛裡有兩條是「安靜關掉」的。** `guard_unattended_first` 原本是在「呼叫端」
  用那個鍵擋住，所以關掉它不會留下任何一行紀錄；`model_ceiling: null` 也一樣。
  ⇒ 一個不留痕跡的關閉開關，跟「守衛跑過而且什麼都沒發現」在 log 裡長得一模一樣，
  而那正是這裡每一個決定都要寫下來的理由。現在兩者都會記一行
  （`CMD-DISABLED(guard_unattended_first)`、`MODEL-CEILING-OFF`）。
- ⚠ 關掉的時候「不會」寫那個 nag 標記：在沒人在聽的時候把唯一一次拒絕用掉，
  等於之後把守衛打開也永遠不會再觸發。這一點有檢查。

- ⛔ **出貨的 `--selftest` 會把終端機掛住。** `unattended.py` 的 `main()` 會把 stdin 讀乾
  —— 這是對的，hook 的 payload 就是從那裡來，不讀完可能讓寫入端拿到 broken pipe ——
  但它的 selftest 直接呼叫 `main()`，於是 stdin 是終端機的時候，它在等一個
  「終端機永遠不會送出」的檔案結尾。實測：`Tools/Debug/test_all.py` 兩次執行卡在這裡
  超過一小時、螢幕上什麼都沒有，而手動打 `python unattended.py --selftest` 也一樣卡住 ——
  ⛔ 那正是文件教人用來診斷安裝的指令，所以這個掛住是在「出貨的產品」裡，不只在檢查裡。
- ⭐ 三道防線，不是一道：selftest 呼叫 `main()` 之前先換掉 stdin；`test_all.py` 每一個子行程
  都用 `stdin=DEVNULL`；每一項檢查加 180 秒上限，讓「掛住」變成一個看得懂的 FAIL。
  ⚠ 一個永遠不回來的檢查比一個失敗的檢查更糟：結束碼永遠不會到，所以沒有人回報任何事。
- ⭐ 新增一項檢查：每一支出貨的 `--selftest` 都在「stdin 是一個開著、永遠不關的管線」
  的情況下跑一次。那就是閒置終端機的樣子。會掛住的子行程會被殺掉，然後這項檢查 FAIL。

---

## 0.21.0

- ⭐ **模型上限現在會被 Claude Code 自己的 `availableModels` 允許清單收窄。**
  它是一個「設定鍵」不是 API：讀 managed settings 檔、這個 checkout 的
  settings.local.json 與 settings.json、然後使用者的 settings.json，成本是一次檔案讀取。
  出貨執行檔裡的原文：「Allowlist of models that users can select. Accepts family aliases
  ("opus" allows any opus version), version prefixes, and full model IDs.
  If undefined, all models are available」。
- ⭐ 一個被限制成只能用 sonnet 的帳號，它的 `opus` 上限**就是** sonnet 上限。
  拒絕訊息現在報「有效上限」而不是「設定值」—— 一邊說上限是 `opus`、
  一邊叫你改用 `sonnet`，讀起來像 gate 壞了，而覺得 gate 壞了的 agent 會去繞過它。
- ⛔ **但「不在允許清單裡」本身不會被拒絕。** 那種情況 Claude Code 是安靜替換
  （`Subagent model "…" is not in the availableModels allowlist; using the newest allowed
  model in its family` / `inheriting the parent model`），而每一種替換都是成本往下走：
  成本守衛在那裡沒有東西要保護，而一條建立在別名與版本前綴比對上的拒絕規則遲早會誤殺。
  ⇒ 可用性「收窄上限」，不是第二條規則。
- ⚠ 也沒有去打 `GET /api/claude_cli/bootstrap` 拿 `model_access`：那是第二個端點、
  第二套認證，而 `availableModels` 已經免費給了同一件事。

---

## 0.20.0

- ⛔ **子代理的模型上限**（`model_ceiling`，預設 `opus`）。gate 在 `PreToolUse` 分支讀
  `tool_input.model`，超過上限就 `permissionDecision: "deny"`，並且指名可以改用哪一個。
- ⭐ **那個排序是從出貨的執行檔裡讀出來的，不是我編的。** Claude Code 自己用
  haiku 1 / sonnet 3 / opus 5 / fable 10 這組權重換算每一筆用量記錄
  （目錄裡的 `advisor_rank` 也同意：haiku-4-5 是 1、sonnet-5 是 3、opus-5 是 4、fable-5 是 5）。
  家族用子字串比對，所以 `claude-sonnet-6` 在它存在那天就會被讀成 sonnet，不用改任何檔案。
- ⛔ **別名先解開，因為 `best` 就是 Fable。** 一個只拒絕 `"fable"` 這個字串的守衛，
  會從 `best` 那裡把 Fable 發出去。`opusplan` → opus，`[1m]` 後綴去掉。
- ⛔ **認不出來的家族是拒絕，不是放行**，而這有實測的理由：目錄裡已經有第五個家族
  `claude-mythos-5`（`advisor_rank` 5，跟 Fable 同級），而 harness 自己那個函式
  把它算成 3 —— Sonnet 的價 —— 所以它會毫無阻礙地通過 `opus` 上限。
- ⚠ **沒寫 model 永遠放行**（繼承你為 session 選的模型），所以這條規則不可能鎖死 session；
  **上限打錯字則 fail open** 並記一行 `MODEL-CEILING-UNKNOWN`。

---

## 0.19.0

⭐ **第二組守衛：擋「安靜失敗」的指令。** 做錯跟做對在螢幕上長得一模一樣的那種。

- ⛔ 拒絕在**這個 session 沒選過的分支**上 `git commit`（`guard_commit_branch`）。
  分支在 SessionStart 記下來，這個 session 自己 checkout/switch 的時候會重新記，
  然後**每一次 commit** 都跟 git 現在的答案比對 —— 共用工作目錄的時候，
  另一個 session 可以在你兩次 commit 之間把它切走。
  ⛔ 複合指令裡的任何位置都算，因為真實發生的那次是
  `git rev-parse --abbrev-ref HEAD && git add -A && git commit …`：
  `&&` 只問前一個指令有沒有「成功」，從來不問它的答案「能不能接受」。
- ⛔ 拒絕 `git add -A` / `.` / `--all`（`guard_add_all`）、
  `git commit -m`（`guard_commit_message_file`）、
  以及**把錯誤訊息吞掉**的搜尋（`guard_silenced_search`）。
- ⭐ 沒載入 `unattended-work` 就派工，**拒絕一次**（`guard_unattended_first`）。
  0.17.0 讓那個提醒顯示在螢幕上，但 2026-08-27 實測：提醒被整個 session 忽略，
  而且沒有任何東西注意到。⚠ 只拒絕一次 —— 載入器壞掉不可以鎖死 session。
  ⛔ `announce_unattended_work=false` 的時候完全安靜。
- ⚠ `cd <相對路徑> && …` 出警告（`guard_relative_cd`），不拒絕：
  gate 不知道 shell 現在的工作目錄，測不了那個路徑，所以不該拒絕。
- ⚠ `git commit` 之後回報還有更舊的 commit 沒推（`guard_unpushed`）。

⭐ **每一條都可以單獨關掉**，預設全開，而且**故意不合併成一個開關** ——
有人會想要派工閘門但不要 git 閘門。關掉的那條照樣會跑，
所以 log 裡看得到「這個開關讓你少擋了什麼」。
⛔ **全部 fail open**，而且每一個決定都寫進 log（`CMD-DENY` / `CMD-WARN` /
`CMD-ALLOW(checked=… off=…)` / `CMD-DISABLED` / `CMD-GUARD-ERROR`）。
⭐ 新增 `Tools/Debug/test_guards.py`：每一條守衛都是**從 `main()` 灌真實 payload 進去**驗的，
而且都做過**變異檢查** —— 把那條守衛從表裡刪掉，同一個 payload 再灌一次，
拒絕必須消失。0.4.0–0.6.0 就是「只測決策函式、沒測接線」而整段死掉的。
檢查從 5 項變成 6 項。

---

## 0.18.0

- ⭐ gate 注入到**每一層**子任務提示詞的那段規則加了第 7 條：暫存檔案放在
  `<task_root>/<task>/scratch/<你的子任務>/`，而且**不要刪**。
  0.17.0 把這件事寫進兩支 skill，但 skill 只約束讀過的 agent；
  這段規則連三層之下、兩支 skill 都沒載入的 agent 也約束得到。
  ⚠ 這是**指令，不是強制**：gate 檔得住工具呼叫，檔不住所有形式的刪除。
- ⛔ `test_resume_cancel.py` 原本斷言 `.claude/dispatch-gate.log`【不存在】，
  但要問的是【這次測試有沒有寫】—— 真的 session 在這個 repo 工作時，
  plugin 本來就會寫進那個檔。現在比對前後大小。

---

## 0.17.0

- ⭐ `dispatch-protocol` 補上**暫存檔案**規範：子任務寫的每一個中間檔案都放在
  `<task_root>/<task>/scratch/<NN-代理或用途>/`，跑完留著，路徑要寫在提示詞裡。
  ⛔ 兩個 agent 被告知「找個暫存的地方」會挑到同一個位置，第二個清掉第一個的證據 ——
  這在這個 repo 自己的檢查程式上實測到過。
- ⛔ `unattended-work` 第 2 條要求「計畫先落到硬碟」卻**沒說放哪裡**。agent 會把正確的計畫
  寫在 gate 看不到的地方，然後派工被拒絕、而拒絕訊息指的是它沒用過的路徑。現在指向
  `dispatch-protocol` 並寫明最低要求。
- ⭐ `unattended-work` 的開場提醒現在也**顯示在使用者畫面上**（`systemMessage`），
  並指名要看的那一行。⚠ 在這之前它只是純文字 stdout，只到得了模型 ——
  「skill 載入了」和「hook 沒跑」從畫面上分不出來。

---

## 0.16.2

- ⭐ 三支檢查程式搬到 `Tools/Debug/`，而且**產生的每一個檔案都關在 `Tools/Debug/scratch/`**
  （相對路徑、已 gitignore、跑完不刪，所以檢查失敗時它寫了什麼還在那裡）。
  ⛔ 跑完之後 `git status` 必須乾淨 —— 那本身就是「測試沒寫到外面」的檢查，
  而這件事有兩次前科：一次寫進工作樹，一次寫進 `~/.claude`。
- ⚠ 每個子行程原本都會清空 scratch，把前一支的證據刪掉。改成由 `test_all.py` 準備一次，
  並依檢查名稱分開命名目錄。

---

## 0.16.1

- ⛔ `test_resume_cancel.py` 用**這個 repo 當工作目錄**呼叫 `do_cancel()`，
  而 `log_line()` 會寫 `<cwd>/.claude/dispatch-gate.log` —— 於是每跑一次測試就在工作樹裡
  留下外掛自己的 log。⚠ 那跟「開發複本正在被執行」長得一模一樣，
  是一個正在確認安裝的人最不能看到的東西。
- ⚠ PROTOCOL.md 瘦身之後，README 兩處還說「規範本身寫在 PROTOCOL.md」，而那個檔案自己說
  規則在 `skills/dispatch-protocol/SKILL.md`。兩處都改成描述這個分工。

---

## 0.16.0

- ⛔ **effort 是 `ultracode` 時，每一個工具呼叫都被拒絕。** `max` 或更低才能繼續。
  ultracode 是「xhigh ＋ 動態 workflow 編排」，而 workflow 一次生出很多 agent —— 這個 gate
  本來就直接拒絕。⚠ 它不是「建議」一次，是**每一輪重新下達**，所以只警告一次的 session
  會持續為一個一定被拒絕的東西燒規劃 token。⭐ effort 只出現在 tool-use 的 payload 裡
  （執行檔 schema 寫的），而 `PreToolUse` 也正好是唯一能拒絕的地方。
- ⛔ `hard_pct`、`colour_alarm_pct` 90 → **85**。90 還在派工，結果撞到 session limit 被終止。
- ⭐ GO / PACE / STOP 那個字跟長條同色，而且後面補兩個空格 —— `--watch` 原地重寫時，
  游標會停在最後一個字上，把 GO 的 O 蓋成一個方框。
- ⚠ `Ctx` 的數字前面從兩個空格改成一個，跟 5h、7d 一致（兩個空格是**段落之間**的分隔）。
  多出來的那一格改由長條吸收，欄位仍然對齊。
- ⭐ 兩個 skill 都補上 `SKILL.zh-TW.md` 正體中文對照。

---

## 0.15.0

- ⭐ **預設值改成 `soft_pct` 70 / `hard_pct` 90**，跟 `colour_warn_pct` 70、`colour_alarm_pct` 90 對齊。
  橘色 = PACE 開始，紅色 = STOP 開始。⚠ 仍然是四個獨立設定值，沒有合併。
- ⛔ 這讓兩句已經寫下的說明變成錯的，兩句都改了：「顏色門檻故意設在拒絕門檻之前」（現在是相等），
  以及今天稍早寫的「90% 落在中間所以是 PACE」（現在 90% 就是 STOP）。
- ⭐ README 寫清楚那則畫面訊息的觸發方式：`UserPromptSubmit` 事件、依 `limits.json` 的百分比、
  每個 session 每個等級**只送一次**（記錄在 `state/<session-id>.warned`），等級改變才重新武裝。

---

## 0.14.0

- ⭐ **煞車現在會說給「人」聽。** hook 的 `systemMessage` 直接顯示在使用者畫面上（出自執行檔的參考文件：
  「Display a message to the user (all hooks)」）。PACE / STOP 各一則，派工被拒絕時也有一則。
  ⛔ 在這之前所有訊息都只進到**模型的 context** —— 於是「它繼續工作」和「它根本沒收到」長得一模一樣。
- ⭐ 進入 PACE / STOP 時，agent 被要求原封不動印出一行 `PACE at 90% - winding down`。
  ⚠ 那不證明它照做（提示詞證明不了任何事），但它分開了「收到卻繼續」和「從來沒收到」。
- ⚠ 文件講明：**90% 預設不是煞車**。`soft_pct` 85 是 PACE，`hard_pct` 93 才是 STOP。

---

## 0.13.2

- ⭐ README 兩半新增：安裝後重開 VS Code 會跳出的 **Allow** 通知（原文照引），以及找回它的三種方法。
  ⚠ 那個通知會自己淡掉，而錯過它的後果是「工作在、Run Task 看得到、但永遠不自動跑」。
- ⭐ 也寫進去：`claude plugin update` 之後那個絕對路徑會自己修好，不用重跑任何東西。實測並加了檢查。

---

## 0.13.1

- ⛔ 「允許自動工作」那個授權沒跟著搬。VS Code 用**通知**問這件事，而通知會自己淡掉 ——
  於是工作寫好了、Run Task 看得到、但永遠不會自動跑。授權現在跟著寫入一起做。
- ⛔ 使用者層級的指令被縮寫成 `${workspaceFolder}/…`。使用者層級的工作**沒有自己的 workspace**，
  那個變數會對著「當下開的專案」解析 —— 在每個專案都是錯的，包括寫出它的那一個。改成永遠用絕對路徑。

---

## 0.13.0

- ⭐ **watcher 工作搬到 VS Code 的「使用者層級」`tasks.json`：寫一次，每個專案都有，零重開循環，
  而且不再往任何人的 repo 寫檔案。**
  ⛔ 每個專案一份的做法在「第一次開」永遠不會成立：檔案是由 session 寫出的，而 session 在資料夾
  開啟**之後**才啟動 —— 所以**每一個新專案**的第一次開啟都沒有工作，不是每台機器一次。
  ⚠ 官方文件只說使用者層級的工作限於 `shell` 和 `process`，沒說 `runOn: folderOpen` 能不能用。
  ⭐ 2026-08-27 實測：可以。終端機在下一次開啟資料夾時自己跳出來，Run Task 也看得到。
- ⭐ 舊版留下的專案內工作會被移除（它是我們的，留著會開出**第二個一模一樣**的終端機）。
  ⛔ 被 git 追蹤時不動它，只告訴你。
- ⛔ selftest 曾經在「測試」時寫到真實的 `%APPDATA%/Code/User/tasks.json`。已隔離，並實測改動前後 md5 相同。

---

## 0.12.0

- ⛔ **種子 config.json 會「釘住」每一個值，所以 0.11.0 的新預設到不了任何已安裝的機器。**
  0.9.0 起 `seed_config()` 照抄範例檔，包含所有值；明確寫下的值永遠贏過程式預設值。
  ⇒ 現在只種**說明**，不種值：每個 `_` 開頭的解釋都留著，真正的 key 一個都不寫。
  ⭐ 加一個 key 變成刻意的決定，不再是「你剛好哪一天安裝」的意外。
- ⭐ `--status` 新增 `pinned settings`：列出你 config.json 裡跟預設值不同的每一個 key。
  ⛔ 在這之前，從外面完全看不出「更新了、預設變了、卻什麼都沒發生」是為什麼。
- ⚠ **已經安裝過的機器不會被改寫**（種子檔從不覆蓋）。跑 `--status` 看自己釘住了什麼。

---

## 0.11.0

- ⭐ `auto_vscode_task` **預設改成開**。⛔ 關著的時候這個功能是找不到的：hook 唯一的管道是
  SessionStart 訊息，而那是進到**模型的 context**、不是你的螢幕 —— 兩次全新安裝實測，工作都沒出現。
  ⇒ 保護改放在**衝突判定**（被 git 追蹤、解析不了）上，不是放在一個把功能藏起來的預設值。
  「問一次」那整套連同它的標記檔一起刪掉了：關掉它是一個決定，不是每個 session 重問一次的問題。
- ⛔ `test_all.py` 印失敗內容時會自己崩潰（cp950）。報告工具在報告時死掉，比沒有報告更糟。

---

## 0.10.0

- ⭐ 多帶一個 skill：`unattended-work` —— 沒人看著的時候怎麼工作。
- ⭐ 新的 `userConfig` 選項 `announce_unattended_work`（預設開）。⛔ 它關不掉 hook —— 外掛的 hook
  一定會觸發 —— 關掉的是那個 hook **印什麼**。⚠ 看不懂的值當作「開」：安靜消失的提醒比多餘的提醒糟。

---

## 0.9.4

- ⛔ 移除會**建立**檔案：從一個本來就沒有 `tasks.json` 的專案移除工作，會寫出一個空的。
  清空一台機器時，每個碰過的 repo 都被留下一個 `.vscode/` 目錄。

---

## 0.9.3

- ⛔ `auto_vscode_task` 的詢問**只問一次就永久消失**，即使沒有人看到那一次。標記是在回答**之前**寫的，
  而那句話是進到模型的 context、不是進到螢幕；session 結束或 agent 沒照做，這個功能就再也發現不了。
  改成記「問過幾次」，最多三次；⭐ 真的回答了（`--enable-auto-task` / `--disable-auto-task`）就立刻停止。

---

## 0.9.2

- `Memory/tasks/` 不再進 git，那裡曾經夾帶 80 KB 的審閱報告出貨。
- 新增 `test_all.py`：一個指令跑完四項檢查。

---

## 0.9.1

- 新增 CHANGELOG.md。README 和 PROTOCOL 不再記錄版本歷史。
- ⛔ 修好 README.md 裡兩個 NUL 位元組，git 原本已經把它當二進位檔。

---

## 0.9.0

- `~/.claude/dispatch-guard/config.json` 會自動建立，內容是 `config.example.json`。已存在絕不覆蓋。
- `config.example.json` 原本把 `dispatch.task_root` 釘成一個路徑，程式預設是 `null`（自動挑）。已改回 `null`。
- README、PROTOCOL 全面對照程式碼校正，包含上面那則公告的版本範圍。

---

## 0.8.0

- `--watch` 在沒有任何 session 活動超過 `idle_after_min`（預設 15 分）之後**停止呼叫 API**，但**繼續重畫**那一行。
- `Ctx` 從 session 第一秒就顯示，讀 0%。payload 裡沒有那個欄位時畫 `--`，永遠不是 `0%`。
- 三段長條共用一個 `BAR_WIDTH`，從 6 加寬到 9。狀態列因此從約 75 欄變成約 87 欄。
- README 的範例行拆成 `--statusline` 和 `--watch` 兩個，加上每一段的來源對照表。

---

## 0.7.2

- 取消預約的 resume 現在分得出三種結果：沒有註冊、刪除成功、排程拒絕。之前後兩種被混在一起。

---

## 0.7.1

- `statusline_install()` 也不再覆蓋一個讀不出來的 `settings.json`。
- `--uninstall` 之後 gate 不再宣稱「不會有東西醒來重做」，除非排程真的答應了。

---

## 0.7.0

- ⛔ 修好上面那則公告的 `NameError`。自我檢查改成呼叫真正的函式。
- 讀不出來的 JSON 檔案（帶註解的 `tasks.json`、多一個逗號的 `settings.json`）不再被覆蓋。
- 狀態列的擁有權判定收緊：要同時有 `usage.py` 和 `--statusline` 才算我們的。
- 移除會把 `auto_statusline` 一起關掉，否則下一個 session 就把狀態列裝回去。

---

## 0.6.0

- 狀態列在那個位置沒人佔的時候自動裝好。
- `auto_vscode_task` 由 hook 主動問一次，並新增 `--enable-auto-task` / `--disable-auto-task`。
- 修好一個已存在的 VS Code 工作**不需要**同意；建立新的才需要。

## 0.5.1 / 0.5.0

- 指向舊版本的狀態列會自己修回來。
- `auto_vscode_task`：hook 可以自己把 watcher 工作寫進專案，預設關閉。

## 0.4.1 / 0.4.0

- gate 自己 fork 一個背景刷新，所以煞車不再需要狀態列或 watcher。⚠ **但見上面的公告：這在 0.7.0 之前是壞的。**
- 用量低於 1% 的視窗不再被丟掉。之前 7d 整段會消失，5h 會凍在 0%。

---

## 0.3.0

- 完整的移除流程，`/dispatch-guard:uninstall`。

## 0.2.2 / 0.2.1 / 0.2.0

- 斜線指令 `/dispatch-guard:install` 和 `/dispatch-guard:status`。
- 重跑安裝會修好指向舊版本的狀態列路徑。
- 安裝步驟改成一段自己找路徑的腳本。

---

## 0.1.0

- 第一版。

---

<a id="changelog-english"></a>

> 🇬🇧 **English (this section)** ｜ 🇹🇼 **[正體中文](#版本紀錄)**

# Changelog

⭐ **README.md and PROTOCOL.md describe the present only.** When something changed, and why,
lives here. The full reasoning is in each commit message; `git log` is the authority.

---

## ⛔ Advisory — 0.4.0 through 0.6.0 enforce nothing

**Affected:** 0.4.0, 0.4.1, 0.5.0, 0.5.1, 0.6.0. **Fixed in 0.7.0.**

In those five, `keep_clock_running()` used an unbound name. The `NameError` escaped from the
line that runs BEFORE every event branch in `main()`, and the top-level handler exits 0 and
prints nothing — ⛔ **a hook that prints nothing has APPROVED the call.**

⇒ The session was never stamped, so the gate spent the rest of it on the advisory branch: a
dispatch at STOP was allowed, a background dispatch was not refused, and the plan check did
not run. All three self-checks stayed green, because they exercised the decision function and
never called the real one.

**To tell whether you were affected**, look for this line in `.claude/dispatch-gate.log` or
`%TEMP%\dispatch-gate-error.log`:

```
GATE-ERROR NameError("name 'now' is not defined")
```

**The fix:** update to 0.7.0 or later, then open a new session.

---

## 0.99.1

- **After a sign-in change the usage is read once by force; a browser only when that fails too** (owner 2026-12-26). The first read after a sign-in change is often
  refused (403), and the stored figure and the waiting time are still the old account's, so within one or two minutes the agent asked for a browser (on the
  Mac on 12-22 and 12-24).
  - The `takeover` skill has this step in all three ways to take over. With 「請大家接手繼續」 the leading session reads once and the others do not repeat it.
  - Until a forced read has failed, the hook neither asks about a usage browser nor shows its window. A failure counts only for that account and that run of failures.
  - When the stored figure is another account's, `--verdict` names the command to run, but not after a forced read of this account has failed: otherwise every session would spend one.
- **Fixed:** with `"web_usage": "off"` an unfinished browser sign-in request no longer comes up.

---

## 0.99.0

- **Disk space: the plugin only reminds, each project's sessions clean** (owner 2026-12-26: 「dispatch-guard plugin 本身只做提醒…刪除工作
  留給個專案 session 做」).
  - **30 % and 20 % free or less:** every session is told once to clean its own project's leftovers and, with nothing left to delete, to
    warn the owner.
  - **10 % free or less:** a session that cannot make room writes `HANDOFF.md` and stops; told again every hour. Nothing is refused.
  - It looks at the disks of the project, `~/.claude`, `~/.codex` and `scratch_root`. Settings: `disk_note`, `disk_warn_pct`, `disk_stop_pct`.
- **New tool `codex_clean.py`: deletes the current project's old Codex sessions and images.** It only lists them unless you add `--delete`.
  Per account it keeps the 3 most recent days that have records, and images touched in the last 3 days. Other projects' sessions, your own
  conversations in Codex, an agent's call that somebody continued later, and anything whose owner is unclear are never touched.
- ⚠ **0.97.0's automatic deletion is removed.** `scratch_emergency`, `temp_expire`, `temp_expire_dirs`, `temp_expire_days`, `scratch_low_gib`,
  `scratch_target_gib`, `scratch_min_age_days` and `scratch_expire.py` are gone. Leaving the keys in a config is harmless but does nothing;
  a machine that had `"delete"` is told once on screen.
- **A session copied with `/fork` gets its name back by itself, and one sentence makes everyone take over** (owner 2026-12-26: 「請讓這種情況讓主控自動找到
  大家，並且讓大家的 Session Name 自動改回 {SessionName}」).
  - "<name> (fork)" and "<name> (fork 2)" become "<name>", as long as no other open session is called that; while the old window is open nothing
    is renamed and you are asked to close it. A name you gave yourself wins.
  - Say 「請大家接手繼續」 ("everyone take over") in one session: it lists the project's open sessions with the new `takeover.py everyone`, passes the order on
    to each, and reports which roles have no open window.
  - Names with spaces, Chinese characters or `.` are not restored. ADR `Memory/tasks/20261226-101500-fork-takeover/`.
- **Rules:** copy a Codex answer or image into the project as soon as the call returns; whoever tells a session to stop, for any reason, asks
  for `HANDOFF.md` too.
- ADR `Memory/tasks/20261226-092738-codex-log-prune/`.

---

## 0.98.0

- **A `pkill` / `killall` that would hit VS Code is refused (new guard `guard_process_kill`)** (owner 2026-12-25: 「要」). That day a
  session ran `pkill -f 'cat$' -u $(id -u) -n` to stop one stuck `cat`. macOS stops reading options at the first pattern, so
  `-u`, `501` and `-n` became patterns too: every VS Code window on the Mac was closed, with the sessions in them.
  - **Options after the pattern:** always refused.
  - **It would hit VS Code:** before the command runs, `pgrep` (which only looks, never signals) and `ps` answer who would be
    hit; if a VS Code process is among them, the command is refused.
  - The refusal tells the agent to list with `pgrep -fl`, then stop only its own process with `kill <PID>`.
  - When the answer cannot be known (a pattern from a variable the gate cannot resolve), the command is allowed and logged.
  - **Not covered:** `kill $(pgrep …)`, `pgrep … | xargs kill`, `bash -c '…'`, a `pkill` inside a script, Windows `taskkill` and
    `Stop-Process`, and killing something other than VS Code by mistake.
  - Off switch: `guard_process_kill: false`. ADR `Memory/tasks/20261225-140426-pkill-guard/`.

---

## 0.97.0

- **The scratch disk no longer grows for ever: the session cleans its own task, and only a nearly full disk is cleaned by
  the program** (owner 2026-12-25: 「我的想法是 plugin 有個 hook 或是什麼機制能讓 session 作業期間自己發現需要清暫存而自己去檢查
  哪些要留哪些可以刪除，然後執行清理」).
  - **Updating deletes nothing.** Both automatic deletions default to `"list"` (write a list only) and delete only after
    you set `"delete"` in this machine's own `config.json`; a project's config file cannot switch it on.
  - **Normally:** on a machine with `scratch_root` set, a session that writes its task's `HANDOFF.md` or `RESULT.md` gets
    the list of scratch that task left (100 MiB or more) and the steps: copy evidence, mark what stays, delete the rest.
    `scratch_note: false` turns it off.
  - **Nearly full:** checked once an hour; under 30 GiB free, every session is told first and the owner sees one line on screen. Still low an
    hour after the first notice, and set to `"delete"`: sub-task scratch nobody touched for 3 days goes, oldest first,
    until 50 GiB are free. If deleting 20 GiB frees no space it stops and tells you. With no session running, nothing is
    checked or deleted.
  - **Keep marker:** an empty file named `.dispatch-guard-keep` in a folder keeps it; `scratch_clean.py` refuses it too.
  - **System temp folders:** `temp_expire_dirs` lists folders to clean (none by default); an entry goes whole, after 7 days
    untouched. A folder with anything newer in it is left alone.
  - `scratch_clean.py --unit` deletes a whole sub-task folder (under `scratch_root` only); it stops at another disk mounted
    inside instead of deleting into it; sizes shown are now the space really used.
  - To look: `scratch_expire.py --status`, `--dry-run` (lists, deletes nothing).
  - **Fixed:** a command that wrote a large one-line file (50 KB of minified HTML, for example) cost the hook 8.7 s of checking
    whether it wrote a `HANDOFF.md`; now under 0.01 s.
  - ADR `Memory/tasks/20261225-120541-cache-disk-expiry/`.

---

## 0.96.0

- **One claude-mem restart at a time (new guard `guard_claude_mem_restart`)** (owner 2026-12-22: 「做一個登記或 flag 檔，
  要幫忙重開 claude-mem 的人先去登記或建立那個檔，其他人根據那個檔案的時間估算如果是最近建立的就代表有人在處理了，就不要處理」).
  On 2026-12-22, with claude-mem's login expired, its notice told every open session to run `npx claude-mem restart`:
  five restarts ran within two minutes, and 27 ms after the last forced shutdown the VS Code extension host running
  Claude Code crashed (code 11), disconnecting every Claude tab of that window. One occurrence, cause not proven; the
  owner chose to stop the pile-up.
  - One registration file per machine, `~/.claude/dispatch-guard/claude-mem-restart.json`. The first session to run
    `claude-mem restart` or `stop` is let through and the gate registers it; for 5 minutes any other session's
    `restart`/`stop` is refused, saying who registered when, to check `npx claude-mem status` after a minute, when it
    may restart itself if the worker is still down, and that an expired login needs /login, not a restart. `start`
    and `status` pass; the registering session itself (and its sub-agents) is never refused.
  - Recognised: `claude-mem` by any path, `npx`/`bunx`/`pnpx` and `npm|pnpm exec|dlx` (options and `@version`
    allowed), the `worker restart` alias, and `node`/`bun` running `worker-service.cjs` or `claude-mem-launcher.cjs`.
    Only the command word counts: `grep "claude-mem restart"` is not a restart. PowerShell's `& npx ...` and an
    unquoted `C:\...` path are recognised too.
  - The record is published whole with a hard link, so of two sessions registering at once exactly one wins; stale
    records are replaced under a short lock. A file somebody else has in use is retried for up to 1 second; only
    then is the command allowed and the failure logged. With the
    switch off nothing is registered. The 0.95.0 keychain repair registers too, and defers while another session is
    restarting (logged `CLAUDE-MEM-HEAL deferred`).
  - Measured in the Windows review (NTFS, 8 processes registering in the same instant over a stale record): all 8
    got through in 271 of 300 rounds before the fix, exactly 1 in every round after it.
  - Not covered: a command wrapped in `cmd /c`, `npx --package claude-mem ...`, claude-mem's HTTP admin endpoints, `kill` of the worker, commands a person types in a terminal,
    claude-mem's own internal restarts.
  - ADR `Memory/tasks/20261222-213623-claude-mem-restart-lock/`.
- **New `Tools/ShowClaudeCodePricing.sh`**: the macOS / Linux version of the pricing-table script (POSIX sh). Tested
  on macOS under `/bin/sh` and `dash`; not yet run on a real Linux machine.

---

## 0.95.5

- **browser skill: `newTab` finds its tab by id** (DispatchGuard-Win's review of 0.95.4; owner 2026-12-20 chose
  「甲 現在修，改用分頁編號比對」). 0.95.4's `newTab` took "the next new tab", so a popup or a second script of the same
  role opening a tab at that moment was returned instead, and `page.close()` then closed a tab that was not ours
  (rule 4). Measured 2026-12-20 with another tab opening at the same moment every time: the old helper returned the
  other tab 6 times in 10; matching the id `Target.createTarget` returns, 0 in 10, the window minimized throughout.
  Docs only (en + zh).

---

## 0.95.4

- **browser skill: open tabs in the background with `newTab(browser)`, not `newPage()`** (owner 2026-12-20 reported M9402
  jumping up, and chose 「甲 先驗證再修」). Rule 6 and the "Driving" example taught `browser.contexts()[0].newPage()`;
  measured 2026-12-20 on macOS 27.3, it un-minimizes the window and shows it on screen (both times), against rule 9.
  CDP `Target.createTarget` with `background: true` leaves the window minimized and the page loads as usual. Rule 9
  gains a sentence, the example uses a `newTab` helper, and `open`'s refusal of a second M browser points at it.

---

## 0.95.3

- **browser skill rule 10: Playwright always launches Chromium with its sandbox on** (owner 2026-12-20: 「把 Playwright
  一律開沙箱寫進 browser skill」). Playwright launches Chromium with `--no-sandbox` by default; on macOS an unsandboxed
  renderer that receives a mouse event connects to WindowServer and keeps the port after it exits - about one per test.
  Measured 2026-12-19 on macOS 27.3: with `launchOptions: { chromiumSandbox: true }` about 0 per test, and one project's
  196 tests all passed (2.0 -> 0.35); a browser launch still costs about 2 (about 4 without the sandbox). Docs
  only (en + zh).

---

## 0.95.2

- **A usage browser whose tab is gone gets one back from the keep-alive** (owner 2026-12-19, answer 「甲 修程式並清分頁」).
  Measured 2026-12-19: M9400 belongs to an account not in use now, so it never reads; once its tab was closed in the
  morning nothing opened another, and every keep-alive answered `no-tab` - no keep-alive at all. Now the keep-alive opens
  ONE background tab when its own is gone and keeps it for the next time; other tabs are still never touched.

---

## 0.95.1

- **One usage browser per Claude Code account** (owner 2026-12-19: 「我傾向用不同 profile 開不同瀏覽器，這樣不同瀏覽器可以
  記住不同的帳號」, 「這樣，plugin 必須要記住哪一個帳號用哪一個瀏覽器」). The plugin remembers which numbered browser each
  account uses (`web-readers.json`, holding only a hash of the account) and always reads with the browser of the account
  Claude Code is signed in to now. On an account with no browser yet, the agent asks whether to open another one for it;
  `--setup --port <n>` hands an already open, signed-in usage browser to the current account. 0.94.0's setting is moved
  over by itself and its file is no longer written, so going back to 0.95.0 still works. Every account's browser keeps
  its 25-35 minute reload.
- **A browser signed in to the wrong account, or signed out, gets you asked to sign in again - and is brought to the
  front** (owner 2026-12-19: 「如果發現帳號核對失敗(不同帳號)，應該要請擁有者在指定編號的瀏覽器登入正確的帳號」,
  「要把那個號碼的瀏覽器還原，不然擁有者找不到」, and the owner's yes to bringing it to the front). Said once per request, at
  your next prompt, while that browser is restored and (macOS) brought to the front; the message names no account and no
  email. For 30 minutes after that it is read every minute, and it minimizes itself once a read succeeds. Nothing
  navigates its tab while you sign in. The browser skill's rule 8 gains this single exception. On Windows and Linux
  the window is only restored, never raised, so the message there says it is restored and may be behind other
  windows, never that it is in front (added in the Windows review).
- **A stored figure that belongs to another account is no longer taken as the current one.** Measured 2026-12-19: after
  an account switch the old account's 95% held the brake at STOP for five minutes while the new account stood at 0%. That
  is now NO-DATA ("the stored figure belongs to another account; a fresh read is pending"), the usage line shows `--`, and
  a fresh read starts at once. Only when both accounts are known and differ; an unknown on either side changes nothing.
- **A closed reader tab no longer means a new tab on every read** (owner 2026-12-19: 「讀取用的那個分頁可能被我不小心關掉」).
  A new tab starts as a blank page, which already counts as "loaded", so 0.94.0 read before the page arrived, failed, and -
  since a failure did not keep the new tab's id - opened yet another tab next time. It now waits for the claude.ai page
  itself, and a failed read still keeps the new tab for the next one.
- ADR `Memory/tasks/20261219-102800-web-reader-new-tab/`.

---

## 0.95.0

- **claude-mem repaired when it loses Claude Code's sign-in (macOS only)** (owner, 2026-12-19: "try to repair it, remember
  how, and put the claude-mem check and repair into the plugin, to repair it at once whenever this happens"). When
  claude-mem's worker says the keychain item is missing while it exists, the gate checks in the background that the item
  exists (existence only, the secret is never read), then stops and starts claude-mem through its own launcher.
  `restart` does not cure it, so it is not used. At most once every 30 minutes; after two uncured repairs in a row it stops
  and tells you; a really missing item only gets you told to `/login`. `claude_mem_heal: false` tells, never repairs. ADR
  `Memory/tasks/20261219-083712-claude-mem-keychain-heal/`.

---

## 0.94.0

- **A third usage source: a browser signed in to claude.ai reads the figure** (owner 2026-12-19: 「沒有要放棄」,
  「用量改成請瀏覽器代為查詢」, 「接受第 4 版，開始寫用量網頁讀取的程式」). When the usage server refuses us and Claude Code's
  `/usage` gives nothing either, one dedicated browser makes the claude.ai usage request in its own tab. Every read checks
  that its signed-in account and org equal Claude Code's, and stores the figure only when its `as_of` is newer than the
  stored record; the plugin copies no cookie. The browser is the reader's alone, kept minimized, reloaded every 25-35
  minutes at random; its tab is named "dispatch-guard 用量 usage". Never set up by itself: after 30 minutes of refusals
  the agent asks once, at an owner's prompt, stating the exposure (while that browser is open, any program on the
  computer can use its debugging port to act as the user on claude.ai). `web_usage.py --setup|--later|--never|--status`;
  config `"web_usage": "off"` turns it off. ADR `Memory/tasks/20261219-032624-usage-web-cookie/`.
- **Browser tool `restore` brings a window back at its own size, never maximized** (owner 2026-12-19: 「剛剛有還原到
  視窗尺寸再縮小，你後來把它放到最大這樣反而不好」). 0.93.6 maximized an M browser after restoring it; on macOS that step was
  also refused because the window state lands a moment later (measured on M9400). A refused step is now retried for 3 s.

---

## 0.93.6

- **The add-all guard no longer refuses a heredoc body** (owner 2026-12-19: 「修掉 add-all 誤擋 heredoc 的問題」). A
  commit message written through a heredoc was refused when one of its lines mentioned the flag. Heredoc bodies are
  now dropped before the check, except when the body is fed to a shell (`bash <<EOF`, `… | sh`), where it is commands.
  Added in the Windows review: `bash.exe`, `sh.exe`, a full path, and `pwsh`, `powershell` and `cmd` reading commands
  from stdin count as shells too (they had slipped through as data). This entry was first written under 0.93.5, which
  was published without it, so it ships in 0.93.6.
- **Browser skill rule 9: keep every window minimized unless the owner has to use it** (owner 2026-12-19: 「除非需要使用者互動，
  否則都縮到最小」, 「以後 playwright 也都這樣用」). Measured on one 22-part Gemini step: window normal +770 WindowServer ports,
  minimized -2. The rule carries the CDP snippet; Playwright test runs stay headless. Documentation only. Also first written under 0.93.5; it ships in 0.93.6.
- **Browser tool: `minimize` and `restore` commands** (owner 2026-12-19: 「在瀏覽器工具加一個「縮小視窗」的指令」).
  `minimize <port> --role <role>` minimizes every window of a browser you hold; `restore` brings it back for a sign-in
  (an M browser maximized again; Chrome refuses minimized -> maximized without the normal step). Holder only.

## 0.93.5

- **Browser commands are no longer refused at the WindowServer stop threshold** (owner 2026-12-19: 「如果 windowserver
  問題的主因不是瀏覽器、playwright, 我傾向不再限制」, 「拿掉擋瀏覽器指令」). Measured: from 2026-12-18 21:46 to 12-19 03:28 the
  machine rose 19 721, of which 16 browser-driven Gemini steps were at most 2 731 (about 14%); the main source is
  command-line tools that load AppKit/PDFKit/Quartz. The notice at 150 000 and the "everyone stop" order at 200 000
  stay and are now the whole mechanism; the `guard_windowserver_ports` switch turns the notice only. Also fixes a
  0.93.4 hole: when another guard refused the same call, the notice was lost (marked as told, never said); the
  refusal now carries it. Sessions running at the update need one restart. Record:
  `Memory/tasks/20261218-221500-windowserver-port-gate/amendment-2-owner.md`.

## 0.93.4

- **The usage line's "API 429" note no longer sticks to the old failure** (owner 2026-12-18: 「usage 查詢倍 block,
  備用的似乎沒有起作用」). Measured: one 429 at 15:33, a 403 (token rejected) on every try from 18:09, and at 20:25 the
  line still said `API 429 since 15:33, next try 16:03` - the wrong cause, and a retry time long past. The latest failure
  is now kept apart (`fetch.lasterr`); the note names that kind (a 403 reads `API 403 (token rejected) since ...`) and
  counts the next try from the last attempt; a success clears it. A failure with no HTTP status gets a readable kind
  (`no token`, `token expired`, `bad response`) instead of the reason's first word (the Windows review saw
  `API OAuth since ...`). Investigation in
  `Memory/tasks/20261218-202500-usage-blocked-fallback-empty/`.
- **Mac: the usage fetch reads only the credential Claude Code itself uses** (owner 2026-12-18 chose "B 准我查外掛用哪份
  憑證", whose option text said the picking rule is fixed after the check). A Mac keychain may hold two Claude items;
  until now both were read and the later expiry won (the rule the owner chose on 2026-11-22). Measured 2026-12-18:
  the two held **different accounts**, the other account's item expired later, and the plugin asked about the wrong
  account (403 all evening). Now only the item Claude Code uses for `CLAUDE_CONFIG_DIR` is read (suffixed when set,
  plain when not), and the other is never read; when it is missing or rejected the line says so, never showing
  another account's figures. Price: a process whose `CLAUDE_CONFIG_DIR` differs from its Claude Code's reads the
  other name. ADR and both review rounds in the same task folder.
- **macOS: when WindowServer's mach ports run low, every session is told to stop and commands that start a browser
  are refused** (owner 2026-12-18: 「快到上限時自動擋住瀏覽器測試」, 「提醒給我沒有用，我可能不在現場」; threshold "200,000";
  amendment: tell every agent at the threshold and ban no other tool). At 15:50 that day the whole Mac session was
  logged out because WindowServer ran out of mach ports (~305 834; only a logout resets them). The new
  `guard_windowserver_ports` measures with `top` at most once a minute machine-wide (`windowserver-ports.json`); from
  150 000 every tool call carries one notice (per session, per sub-agent, per WindowServer pid); from 200 000 every
  session is told to stop the "everyone stop" way, every prompt hears it again, and Playwright tests, `browser.cjs
  open` and headless Chrome are refused; no other tool is. No reading (not macOS, `top` failing) allows and logs.
  ⚠ **A session already running when the update is installed is protected only after it restarts once.** ADR and both
  review rounds in `Memory/tasks/20261218-221500-windowserver-port-gate/`.

## 0.93.3

- **How to stop when the owner says "everyone stop"** (owner 2026-12-17: 「當擁有者說『大家停下來』時：要求每個 Session
  等手邊的任務或子代理做完才停，不中途打斷，也不開新的工作」). New paragraph in `dispatch-protocol`, "HANDOFF.md after a
  STOP": land what is already started (a dispatched sub-agent, a running command, a part-way change) without
  interrupting it; start nothing new (a wave's remaining prompts go into the handoff's Next step); then write
  HANDOFF.md, tell the owner in one line, end the turn. Something long in flight is announced and still waited for;
  only the owner's "stop now" overrides. `unattended-work` section 15 points there. Text only, no code change.
- **cowork: one representative, a standing setup, "everyone stop"** (owner 2026-12-17: survey how three multi-session
  projects work and put the common rules into `cowork`; and the representative rule below). Answers in
  `Memory/tasks/20261217-110746-cowork-unified-rules/evidence/01-replies/`.
  - Rule 4 is now "one representative talks to the owner": unless the owner says otherwise, the sessions elect one
    or ask the owner for an integration role, so the owner does not talk to each agent (owner's words in
    `owner-and-reporting.md` 1.1).
  - New section "The standing setup of one project with several sessions": role table (owned paths, what a role
    does NOT do), forward a message meant for another role, one check-in per role, one writer per shared file, one
    pending list, land then message with the commit, one role per shared device booked by lock file, shared-index
    git hazards (detail in `ownership-and-production.md` Part 1), no project copy of a plugin rule.
  - New section "When the owner says everyone stop": per-session steps point to `dispatch-protocol`; with several
    sessions the representative relays, each stopped session marks its check-in STOPPED with its handoff and tells
    the representative, who tells the owner when all have stopped; `takeover` brings a role back.
  - README's cowork summary updated.

## 0.93.2

- **claude-mem's threshold question is asked at the owner's first prompt, and shown on the screen** (ADR
  `Memory/tasks/20261216-020000-claude-mem-threshold-notice/` Amendment 1; owner 2026-12-16 chose 「改在你第一次開口時問」).
  0.93.0 handed the question to the agent at session start and marked it asked at that moment. On Apo-A1, after the
  update, the session that got it was the one the owner resumed with 「請繼續」; its agent followed the notice's own "skip it
  if the owner has declared this run unattended" from its memory of the previous day's declaration (the gate's marker had
  ended at the restart), and every other session stayed silent because the machine was already marked.
  - Now each session decides once, at the owner's FIRST prompt: the question is on the screen (zh + en) and the agent is
    told to ask with AskUserQuestion before doing the request. Never twice in one session (a compaction included); of
    several sessions started together only one asks; unanswered, a session started later asks again; answered, never
    again (unchanged).
  - Not the owner's prompt (neither asks nor uses up the chance): a peer's message, a task notification, a gate wake
    prompt, a sub-agent, an unattended-declared session (the gate decides - the "skip if unattended" clause is gone), the
    PACE first-warning prompt and STOP.
  - The gate log records the session asked (`CLAUDE-MEM-ASKED`) or why not (`CLAUDE-MEM-SKIPPED`).
  - Includes 0.93.1 (below).
  - Tests: `test_claude_mem_check.py` rewritten; removing the per-session mark, the machine record, or the not-the-owner
    filter each fails it.

## 0.93.1

- **At session start, the installer's messages no longer land in the hook's answer** (pre-existing, found by WIN in the
  0.93.0 review; owner 2026-12-16: 「把開 session 時的提示改走 stderr」). The SessionStart check of the VS Code usage-watcher
  task could reach `install.allow_automatic_tasks()`, which printed "could not find VS Code's user settings.json" to
  stdout - ahead of the hook's JSON - on a machine with a VS Code user folder but no settings.json. Everything `install.py`
  prints on that path now goes to stderr; running `install.py` by hand is unchanged.
  - Test: the gate selftest stubs the grant with one that prints and checks the text reaches stderr, not stdout;
    removing the fix fails it.

## 0.93.0

- **claude-mem's pause thresholds: asked once, with the reason, taught, and done on request** (owner 2026-12-16: check
  claude-mem's thresholds, remind with the reason, remember the answer, never ask again; then 「教使用者怎麼改，同時問使用者要不要
  幫他改」; ADR `Memory/tasks/20261216-020000-claude-mem-threshold-notice/`, two review rounds).
  - At an attended session start (not a sub-agent), with claude-mem installed and its thresholds below 1, the agent says
    why, teaches the change and asks whether to make it; unanswered, at most once a day per machine, once across many
    simultaneous sessions.
  - "Do it": `claude_mem_check.py --apply` sets only the four thresholds, atomically, keeping the file mode, with no copy
    of the file; `--undo` restores them. The paid-overage threshold is never touched. The one place dispatch-guard writes a
    claude-mem file (owner-approved).
  - Answered (yes or no), or changed by the owner, it never asks again on that machine. Switch `claude_mem_notice`.
  - Tests: new `Tools/Debug/test_claude_mem_check.py` (a fake claude-mem); removing the remembered-answer check fails it.
- **takeover nit (WIN review):** a HANDOFF.md whose Windows paths differ only in case is listed once.

## 0.92.0

- **New skill `takeover`: a new session takes over an earlier session's role and work** (owner 2026-12-16: after a sign-in
  change the old session says "this session can't continue on your current sign-in" and Claude Code's copy often fails;
  "take over the same role name and continue the task", with nothing lost; ADR
  `Memory/tasks/20261216-005500-session-takeover/`, two review rounds). Use: close the old tab, open a new session, say
  「請接手 <role>」.
  - Tool `hooks/takeover.py` (`bash ~/.claude/dispatch-guard/run.sh takeover.py`): `find` locates the earlier session on
    this machine by any name the role ever had; `index` is one line per turn; `show` / `tail` print turns verbatim (the
    owner's messages, the assistant's full replies, every tool call and result, the context it saw; prompts typed while it
    was busy and peer messages count too); `tail` ends with how it ended (an unanswered last action, a last turn without a
    reply) and every HANDOFF.md it wrote.
  - Read-only: no transcript is edited, moved or copied, and the session's account binding is not touched; the new
    session works under its own sign-in.
  - Nothing is filtered (owner's instruction); only a credential-like value (token, password, API key) prints as
    `<redacted>`.
  - The organizations are compared first: the same -> read; different or unknown -> only after the owner agrees in the
    conversation (only same/different/unknown is shown, never an id).
  - Naming: projects with role check-ins as before; otherwise `takeover.py claim-name <name>` names the session at the
    owner's next prompt when no other open session holds the name (a new path in `role_title.py`).
  - Tests: new `Tools/Debug/test_takeover.py` (synthetic transcripts); removing the credential floor, the organization
    check or the queued-prompt reading fails it.

## 0.91.0

- **CodexSwitch moves into the plugin: several Codex accounts, each call run as the one that still has quota** (owner
  2026-12-12: 「請把 CodexSwitch skill 及程式納入本 plugin」, after CE-1, told to use Codex, called the default login; ADR
  `Memory/tasks/20261212-150800-codexswitch-into-plugin/`, two review rounds).
  - Program `hooks/codexswitch.py` (the standalone repository's a656dba), run through the launcher:
    `bash ~/.claude/dispatch-guard/run.sh codexswitch.py quota --json`; Windows `run.cmd`. It finds `codex` on PATH or in
    the VS Code extension. Account data does not move: still `~/.codex-acct` (`CODEXSWITCH_ROOT` overrides); nothing to
    re-register.
  - Skill `codexswitch` (`skills/codexswitch/SKILL.md`, zh-TW reference beside it): read the quota, pick an account, call
    with a literal `CODEX_HOME=<folder>`, switch on a quota failure. No person's path or account name. README gains
    registering and deleting accounts.
  - **New guard `guard_codex_account` (owner: 「第一次擋下來」):** while accounts are registered, an agent's first Codex call
    that names no account is refused once with what to do; sent again, it goes through (the default login on purpose).
    Once per agent - a sub-agent shares its parent's session id, so the mark carries the agent id. Not refused: `login`,
    `logout`, `--help`, `--version`, `CODEX_HOME` written as an export or variable, Codex switched off, no registry, or the
    hook's own environment setting `CODEX_HOME`.
  - On the owner's instruction this amends 0.85.0's "only `~/.codex` is built in": CodexSwitch's own `~/.codex-acct` is
    built in too (PROTOCOL.md section 8 updated).
  - Tests: new `Tools/Debug/test_codexswitch.py` (a fake registry; no login, no real account); removing the guard row
    fails it; a check that no real account name or home path is in the new files. Every other test points at a missing
    account root, so a machine's real registry never reaches them.
  - The old CodexSwitch repository and the user-level `codexswitch` skill link are retired once both machines run this.

## 0.90.2

- **The browser skill gains "Working in a background tab"** (owner 2026-12-12: of the eight points ClassExam's CE-1 shared,
  the general ones): focus emulation for uploads and typing in a background tab; two scripts on one browser fight
  over the download folder (with the fix); click the element, not a position. The human-check point was left out by the owner. Site
  recipes (Gemini, Copilot selectors) stay in ClassExam, out of the public skill. Documentation only.

## 0.90.1

- **While the usage endpoint refuses us, the watcher no longer draws the fallback's fresh figure as `--`** (owner
  2026-12-12, screenshot: at 13:36 the watcher showed `--` and 🚫 everywhere although the 0.89.0 `/usage` fallback had stored
  5h 62% at 13:33). Cause: the watcher treated any note - such as "API 429 since ..." - as stale data. It now judges by the
  data's age: a fresh figure is drawn with the verdict's icon (e.g. 🟢), the note keeps "API 429 since ..., next try ..." and
  adds "figures via /usage"; only old data is hidden as `--` with 🚫. The verdict and the statusline already judged by age.
  Before/after, measured: `Memory/tasks/20261212-103811-usage-cli-fallback/evidence/06-watcher-429-display/`; a
  `usage.py --selftest` case added.

## 0.90.0

- **One role, one human-interactive (M) browser: its other sites are tabs in it** (owner 2026-12-12: 「剛剛代理還是開了多個瀏覽器，
  而不是開一個瀏覽器用多個 tab」, option A; ADR `Memory/tasks/20261212-124500-browser-one-per-role/`, one review round). Measured:
  ClassExam's CE-1 opened one M browser for Gemini and another for Copilot (9402, 9411) in one command, because skill rule 6
  said "An M number is an account" - while one profile holds several sites' sign-ins at once.
  - Skill rule 6, its table and the README: a number holds the sign-ins one role uses; the role's next site is signed in and
    opened as a tab in the browser it already holds.
  - `open --kind M` and `claim` refuse a role that already holds another M browser; the message says how to open a tab there,
    that a new session carries on with that browser, and to `release` one no longer needed. Only when the same site needs a
    second account that cannot sign in beside the first does `--second "<why>"` let it through (a blank reason is refused),
    logged to `browsers/second-m.log`. Checked under the registry lock, so two parallel calls of one role cannot both pass.
    Different roles still use their own browsers.
  - Tests: six cases in `test_browser.py`; removing the open or the claim check fails them.

## 0.89.1

- **The usage endpoint's default interval is now 150 s** (owner 2026-12-12: 「把預設改為基本間隔 150 秒，每次再隨機多等 0 到 30 秒」),
  so 150-180 s with the jitter (was 120-150 s). The floor stays 120 s; a smaller value is clamped up to 120. A
  `fetch_seconds` set in config.json is unchanged. `usage.py --selftest` now asserts the default is 150.
- **Test fix (WIN, 5cdc07a):** on Windows `Tools/Debug/test_watcher_move.py` left one background watcher behind per run
  (only the parent was killed); it now ends the whole tree and checks that it stopped. Tests only.

## 0.89.0

- **While the usage endpoint refuses us, read usage from Claude Code's own `/usage`, at most once every 5 minutes** (owner
  2026-12-12: 「A, 5分鐘跑一次」, 「先找VS Code 擴充套件自己附的那份 claude，不能用才找 cli」; ADR
  `Memory/tasks/20261212-103811-usage-cli-fallback/`, two review rounds). On 2026-12-12 the endpoint answered 429 from 05:33
  to 10:30 and the line read `--` all morning, while `claude -p /usage` kept answering, at no token cost.
  - **When:** the API's last attempt failed and the stored figure is stale. It is asked on every check, including the ones
    the backoff refuses, so the cadence really is 5 minutes, not 30. A detached child, never waited for. Off again the moment
    the API answers. Not used while `$ANTHROPIC_TOKEN` is set (the API then reads that token's account, `/usage` the Claude
    Code login). After three identical failures in a row, once an hour.
  - **Which program:** the VS Code extension's bundled one (newest version) first, then `claude` on PATH, then the
    installer's location `~/.local/bin/claude`. A program that failed is skipped next time. It runs with every plugin hook
    disabled, no session saved, the parent session's identity variables removed (login ones kept), and a 90-s timeout that
    ends its whole process group.
  - **Guards:** Claude Code's structured output is read, not its text. ⛔ **The record's time is when Claude Code FETCHED
    that answer** (its own cache, `.claude.json` -> `cachedUsageUtilization.fetchedAtMs`; only that and the reset times are
    read), never when the child ran - measured: `/usage` repeats its last answer unchanged for up to ~90 s. Nothing is stored
    when that cannot be verified, when it is not newer than the stored record, older than 15 minutes, lower than the stored
    figure in the same window, or its reset is implausible. `fetch.log` gets one line per outcome (`CLI /usage via bundled ok
    5h N% 7d N%`, `refused: <guard>`, `failed: <reason>`; a repeat is logged once), never the program's own message.
  - **With no Claude Code program at all,** the VS Code usage watcher asks once at start whether to install the Claude Code
    CLI (click the panel, type y, Enter; no answer in 120 s = asked again next time). `y` runs the official installer; any
    other answer is remembered and never asked again on that machine. Without a terminal it prints one line with the command.
  - Tests: new `Tools/Debug/test_cli_usage.py` (a fake program; no real `claude`, no HTTP). Nine mutations killed (no
    5-minute spacing, an error result accepted, no "must be newer", no "never lower in a window", unverified stored, no
    trigger on a backoff-refused call, identity variables kept, `$ANTHROPIC_TOKEN` ignored, a guard refusal treated as a
    program failure). A real run on macOS read 5h 35%, 7d 47%; the second run hit the cache and correctly wrote nothing.
  - `DISPATCH_GUARD_CLI_FALLBACK=0` turns it off; the self-tests and `test_all` set it so no test runs a real `claude`.

## 0.88.0

- **The launcher follows the INSTALLED copy, and the usage watcher moves itself onto it** (owner, 2026-12-12, option A; ADR
  `Memory/tasks/20261212-100424-launcher-follows-installed/`, two review rounds). Until now every session pointed the version-free
  launcher (`~/.claude/dispatch-guard/run.sh` / `run.cmd`) at the copy IT ran, so a session started before an update pulled it back to
  the old copy whenever it started or resumed. Measured 2026-12-11/12: 0.87.1 <-> 0.86.2 seven times in a day, and the VS Code watcher
  task opened a 0.86.2 watcher at 09:48 because of it (also `Memory/PENDING.md` 2026-10-05).
  - **All five launcher writers go through `shim.write()`** (session start, statusline, VS Code task, resume schedule, resume arm), so
    the rule lives there: a copy in the plugin cache that `installed_plugins.json` does not name (superseded) aims the launcher at the
    installed copy instead of at itself. Every real change logs `SHIM-REPOINTED <from> -> <to> by <who>` (plus `(superseded <dir>)` for
    a redirect); a no-op logs nothing. An unreadable listing, or a development copy outside the cache, keeps the old behaviour. The
    listing is read from `$CLAUDE_CONFIG_DIR` when that is set.
  - **`usage.py --watch` checks once a minute (idle included) whether it is still the installed copy.** If not, it probes that the
    installed copy imports, then continues on it IN THE SAME TERMINAL, printing `this watcher ran <old>; continuing on the installed
    <new>` and logging `WATCHER-MOVED`. POSIX: the same process execs the new code; Windows: it waits on a child (one waiting python
    per update, until the panel closes). A failed move logs `WATCHER-MOVE-FAILED`, keeps running, and retries an hour later.
  - ⚠ **It binds only sessions running this release.** A session on 0.87.1 or older keeps the old code and keeps pulling the launcher
    back: after installing 0.88.0, restart each session started before it ONCE. A watcher already running old code needs its terminal
    restarted once; later watchers move themselves.
  - Not the cause of the 429 "blocked" state: all watchers share one fetch lock, so duplicates do not add requests.
  - Tests: `shim.py --selftest` gains the superseded cases (fake config base), and the new `Tools/Debug/test_watcher_move.py` runs a
    real hand-over (same pid onto the installed copy, no HTTP request). Mutations killed: superseded() always False, write() not
    redirecting, the watcher loop without its check.
  - **Windows review fix (WIN):** paths are compared lowercased (Windows paths ignore case), but the launcher was also WRITTEN
    lowercased (`c:/users/...`); the installed copy then wrote `C:/Users/...` back, each logging `SHIM-REPOINTED`, and
    `install.py --status` would warn that the launcher points elsewhere. The launcher now records Claude Code's own spelling, and
    the same folder spelt in another case counts as no change. Both mutations caught.

## 0.87.1

- **The three model-price texts wear an emoji frame** (owner 2026-12-11, after seeing it on screen: 「ok, 就用這樣」). VS Code draws a
  hook's text grey italic, which is hard to read. Measured there: colour emoji are the only thing that keeps its colour; `**bold**`,
  backticks and HTML print raw, ANSI colour codes are stripped and the text stays grey, and a plain ⚠ without a variation selector is
  monochrome. So all three places share one frame: a bar of 3 💲 + 21 🟥 + 3 💲 above and below, each text line opened by 3 🛑 and a
  space and closed by 2 💸.
  - **The held prompt:** exactly the text the owner approved on screen (the test compares it byte for byte).
  - **The first-tool dialog:** the same frame, one line each for the price, Yes and No. The owner once saw that small box cut its last
    line off, so the last line is a bar - losing it loses no words. The old pin (at most two newlines, under 260 characters) is replaced
    by a structural one: five lines, and none longer than 90 characters.
  - **The start warning:** its on-screen half is framed (one Chinese and one English line, still reading `starts on <model>`); the half
    for the model stays plain text. When the start has another one-line note, that note keeps the `dispatch-guard:` line and the frame
    gets lines of its own, so neither is glued to the other. A message that is only the frame begins with a newline: the terminal CLI
    prints it right after its own `SessionStart:startup says:` label, which pushed the top bar sideways (measured on the Mac).

## 0.87.0

- **After a switch onto a dear model, the next prompt is held once** (owner, 2026-12-11: check the model first, whatever is
  done, and stop when it is over the cost limit; the owner had also accepted "held, send again to keep"). The gate now
  handles Claude Code's `PostModelSwitch`: after a `/model` or model-picker switch (including picking a model in a new
  session before its first message) onto a model above `max_model_price`, the **next prompt is held with the price**,
  and sending it again keeps the model - before that model has answered, so nothing is billed at the dear price yet.
  A switch within the limit is not held; away and back is held again. Unattended, headless and `dontAsk` sessions are
  not held (the note at the first tool call instead).
  ⛔ Not a dialog before the switch (`PreModelSwitch` `ask`): measured in VS Code, both the picker and `/model fable` were
  refused outright with no way to allow - the owner could not switch at all.
- **A session that starts on a dear model is warned on screen** (the owner's choice): the model the SessionStart payload
  names comes first (it includes `--model`); without it, startup reads `ANTHROPIC_MODEL` or the settings `model`, resume
  reads the old transcript. (Measured on the Mac: settings `fable` plus `--model sonnet` used to warn "starts on fable".)
- **The second prompt is checked** (owner: 「好，照你這個邏輯，很讚」). When the first turn was text only, the second prompt
  reads the model from the transcript; over the limit and not yet settled, that prompt is held with an explanation, and
  sending it again keeps the model. Never after a dialog was answered (either way), a `/clear` adoption, or when unattended.
- 0.86.x's first-tool-call check stays as the fallback; **its text is now short and bilingual** (owner, 2026-12-11: the long
  English text read like an ordinary command prompt and its last line was cut off) - Claude Code draws the title and
  buttons, the hook only the text box. The held-prompt text is bilingual too.
- Tests: fixture writes retry a Windows sharing violation (`PermissionError`) for about 2 s - the likely cause of the
  earlier occasional 33/34.
- ⚠ Unmeasured: Linux (no test machine; the same Python, no platform-specific call).
  ADR `Memory/tasks/20261211-130500-price-check-at-prompt/`.
- **The Codex verdict warns when a Windows Codex home lacks `[windows] sandbox`** (reported by Apo-A2, measured by WIN,
  2026-12-11). Without it Codex refuses every command (`blocked by policy` in the log) yet exits 0 with a confident
  reply that read nothing. The verdict line then ends with `| windows sandbox: MISSING ...` (word and exit code
  unchanged). CodexSwitch's `quota` now writes the setting into its homes; after every run, `blocked by policy` must
  count 0 in the log.

---

## 0.86.2

- **A session start or restart ends the "unattended" declaration** (owner, 2026-12-11). Before, one prompt containing a word
  such as 無人職守 marked the session unattended for good, restarts included - so with the owner at the keyboard the
  session-model reminder came as a note instead of a dialog, and an over-price sub-agent dispatch was refused outright.
  Now a `startup` / `resume` SessionStart removes the marker, logs `UNATTENDED-CLEARED` and says so on screen; compaction,
  `/clear` and later prompts do not end it, and neither does a sub-agent. Say the word again to declare the run unattended.
  ⚠ The cost: restart a session in the middle of an unattended run and walk away without saying it again, and a dialog
  waits for you. ADR `Memory/tasks/20261211-102234-unattended-cleared-at-start/`.
- Tests: the `route-A stop` clock flake is fixed (MAC, c08d0ce; test only).

---

## 0.86.1

- **A `/model` switch in the middle of a session is checked too** (owner, 2026-12-11). 0.86.0 checked once, at the first
  tool call after a start or resume, so switching to a dearer model later was never asked about. Now every ordinary tool call
  compares the current model (about 1 ms; a dispatch, a sub-agent's own call and a call the gate refuses do
  not, so a switch just before one of those is caught at the next ordinary call): **every** switch onto a model over `max_model_price` is asked about -
  also back onto one you approved earlier and then left (the owner's choice) - and a switch to a model under the limit
  is silent. Where nobody can answer it is still a note, never a block. After `/clear` the model in use
  is adopted without asking; a later switch is asked about.

---

## 0.86.0

- **At a start or resume, the owner is reminded once when the session's own model costs too much.** (Owner,
  2026-12-10: 「在 session start 或 restart 的時候觸發檢查，超過就停下來問……不是要硬擋，而是在一開始的時候幫忙提醒」.)
  SessionStart cannot see the model (measured), so the check runs at the **first tool call** after a start or resume:
  the newest model in the transcript's last 256 KiB, priced with the same published table. Above the limit it asks
  when a person can answer (Allow = keep it, not asked again until the next start; Deny = stop and switch with
  `/model`); headless, declared unattended or `dontAsk` get a note on screen and in the conversation instead.
  **Never a refusal**; never on a dispatch (`Agent`/`Task`) or a sub-agent's own call; any other decision the gate
  makes on that call stands and does not use the reminder up. A compaction or `/clear` is not a new start (nor is a
  `/clear` that hands out a new session id). The dialog is also that tool call's permission prompt: it names the tool,
  and Allow runs it.
- **The price limit moves to the plugin settings, default 4, shared by sub-agents and the session.**
  `max_model_price` in the gear under `/plugin` → Manage → dispatch-guard ($ per million input tokens). Owner:
  「預設 <=4 就不提醒， > 4 就提醒」, 「請將現有的「子代理模型上限」改成也依照這個設定值，兩者維持一致」.
  ⚠ `max_model_price` in `config.json` is **no longer read**: it is logged `CONFIG-IGNORED` and `install.py --status`
  names it (an old `model_ceiling` too). Empty, 0, negative or non-numeric means 4; a large number (1000, say) lifts the limit for every model the
  price table knows (a model name the table does not know is still refused; `null` used to let even that through).
  ⚠ **The default drops from 5 to 4: the older opus versions (`claude-opus-5`, `claude-opus-4-5` to `4-8`, $5) are
  now over the limit** and are asked about or refused; `opus` (now `claude-opus-5-5`, $4) is unaffected.
  `MODEL-APPROVED` works as before.
- **Without `availableModels`, the ceiling is no longer cut down to the dearest current family.** It never mattered
  while nobody set it above fable; with "a large number lifts the limit" it would still have refused a dearer old
  version such as `claude-opus-4-1`.
- The shipped price table (`model_pricing.json`) is refreshed from the published page as of 2026-12-10.
- ADR `Memory/tasks/20261210-212950-session-model-price-reminder/` (two review rounds; round 2 ACCEPT WITH
  NON-BLOCKING).

---

## 0.85.1

- **`usage.py --fetch-now --force`: one Claude usage call on the owner's word.** It spends the call even when the
  stored number is fresh or a 429 backoff is running (owner, 2026-12-06: 「有需要時我可以下指令就直接強制查詢」). It still
  stamps the claim, so every other process waits its interval after it, and a 429 it meets still extends the streak.
  Run it only when the owner asks; no hook and no background refresh passes the flag.
- **`--fetch-now` now says when it made no call.** With fresh data or a backoff running it used to print the old
  verdict as if just fetched; it now prints a `no call spent ...` line first, with the backoff note.

---

## 0.85.0

- **Several Codex accounts: each call is judged by the account it selects.** A call written
  `CODEX_HOME=<absolute dir> codex ...` is gated on that account's usage, with its own cache and its own probe
  (`codex app-server` started with that CODEX_HOME). A WAIT on the default account no longer refuses calls that name
  another account. `--codex-verdict --codex-home <dir>` reads that account; its line starts `Codex [<dir>]:` and the
  JSON carries `home`. Only that inline absolute form counts; anything else (an earlier `export`, `~`, a relative path,
  a variable, PowerShell, cmd) is "account unknown" and never refused on usage. A named home that is missing or not
  logged in is UNAVAILABLE for that account only (use another account, do not ask the owner); owner notices still come
  only from the default account. A re-login in a home invalidates its old WAIT. Logs never carry the path. Nothing
  changes for a single account. Nothing names a person, account or path except Codex's default `~/.codex` (owner).
  Measured: three homes, three different answers. ADR `Memory/tasks/20261205-151454-codex-gate-per-codex-home/`
  (two review rounds; two residuals accepted by the owner).

## 0.84.7

- **0.84.5 reverted: an M browser is not closed after use; its tabs become `閒置` and it stays.** Owner 2026-12-04:
  "don't close it after use; keep it, mark what is unused idle, no opening and closing". `release` only labels the tabs
  `閒置`; the browser stays open and signed in for its next holder (`claim`). `close` of an M browser is refused again.
  Kept from 0.84.5: the release re-checks the same browser and holder under the lock. Measured: even a closed and
  reopened M browser stays signed in (9448, the Google account page opened with no sign-in).

## 0.84.6

- **The tab code is 3 characters: a 2-letter project abbreviation plus the number, so two projects with one initial
  differ.** Owner 2026-12-04: dispatch-guard and dev-workstation both started with D; chose "B" (3 characters) and left
  the collision rule to MAC. The abbreviation is the initials of the repository folder's first two words (DG, DW), or
  the first two letters of one word (Game -> GA); when taken, the first letter stays and the later letters of the name
  are tried. Abbreviations are fixed in the registry; codes are keyed by project + role. A 2-character code from
  0.84.3-0.84.5 is replaced at the next open/claim, and a claim that changes a code relabels every tab. ADR
  `Memory/tasks/20261204-114807-browser-tab-who-code/` (Amendment 1).

## 0.84.5

- **An M browser closes when its holder is done: `release` labels the tabs `閒置`, then closes it.** Owner 2026-12-04:
  "label idle, then close", replacing "the tool never closes an M browser" (O8). The close goes through that browser's
  own DevTools connection (`Browser.close`), as for A, never a kill; the entry, its note and its profile (sign-ins)
  stay, so the next `open` of that number is still signed in. Only the holder can release or close it. One locked
  write re-checks the browser and the holder first, so a browser claimed meanwhile is never closed. A close that hangs
  leaves it `hung` with its tabs `閒置` for the owner. ADR `Memory/tasks/20261204-122437-browser-m-close-on-release/`.

## 0.84.4

- **macOS: an M browser is launched through LaunchServices, fixing "Keychain Not Found".** Spawned as the bare binary,
  Chrome could not reach the login keychain ("Keychain Not Found", Cancel / Reset To Defaults) while the same shell
  could. Launched with `open -gna`, four owner-observed runs raised no dialog, signing in to google.com included. Anything headless (an A browser,
  the test's headless M) keeps the bare spawn with a mock keychain: headless Chrome cannot reach it even via `open`.
- **Skill rule 8: agents never bring a browser window or tab to the front** (owner 2026-12-04: it interrupts typing).
  Opening an M browser still comes forward on macOS; the owner accepted that (it is when they sign in).
- **Skill note: on macOS closing the window does not quit Chrome** - Cmd+Q does. `list` marks its times `UTC`.
- The macOS half's measurements are in the browser ADR, section "macOS result".

## 0.84.3

- **The "who" in a browser tab tag is a 2-character code.** Owner 2026-12-04: a narrow tab cut the full role off, so
  nobody could tell who held it. It is now the project's first letter plus 1-9 then A-Z, e.g. `[M9449-1 D1]`; each role
  keeps its code in the registry, and `list` shows `D1 = DispatchGuard-Mac`. Only past 35 roles on one letter is the
  least recently used code of a role holding no browser recycled. ADR `Memory/tasks/20261204-114807-browser-tab-who-code/`.

## 0.84.2

- **A background agent that died on an API error frees its slot at the next dispatch.** Owner's request (reported by
  Game-G3, 2026-12-04): a harness-backgrounded agent died on `oauth_org_not_allowed`; no SubagentStop released it, the
  harness forgot the task, and every dispatch was refused until the 30-minute silence TTL. The gate now reads the
  agent's own Claude Code record before refusing: finished, last line an API error, quiet for 2 minutes, no
  background work of its own -> released at once, with a progress row. Two reviews, then the owner accepted two
  edge-case residuals. ADR `Memory/tasks/20261204-113240-bg-agent-api-error-release/`.
- **The browser test looks for a global playwright-core first.** It only searched the npx cache, so a Mac with
  only `npm i -g playwright-core` reported A1 as not measured.

## 0.84.1

- **Fix: a tab with no title of its own (about:blank, every browser's first tab) was labelled twice**,
  `[A9450-1 WIN] [A9450-1 WIN]`. document.title drops the trailing space, so the tag pattern missed the tag already
  there. Found by WIN on a live A browser opened with the installed 0.84.0; the test now asserts one tag per tab.
- **Fix: a keeper that exited was never restarted.** It exits when the browser identity does not match; `run` and
  `label` now start it again.
- Skill rule 1 gains a qualifier: a project that already launches its own browser on ports OUTSIDE the ranges may keep it.
- Measured across two separate tool calls: after `open` returns, Chrome and the keeper live on and label new tabs.

## 0.84.0

- **New: the `browser` skill - numbered, claimed, labelled browsers for agents.** The owner asked on 2026-12-04 for
  an interactive browser that agents open and the owner signs in to (human checks included); for agents to agree
  who uses which number without grabbing each other's; and for tab names that say M (human-interactive) or A
  (automatic), the number and the tab. New tool `skills/browser/tools/browser.cjs` (Node 22+, no package to install;
  driving uses a global `playwright-core`): `open`, `claim`, `label`, `run`, `release`, `close`, `list`, `doctor`,
  `unlock`. The ranges are per machine (`browser_ports`, default M 9400-9449, A 9450-9499). The tool never kills a
  process, never deletes anything, and never closes an M browser: by the owner's decision it is labelled `閒置` when
  done, and the owner closes it.
- **Changed: `skills/cowork/tools/browser_tabs.cjs` refuses a port inside the ranges or in the registry**, and a
  running `keep` stops when its port enters them. Two different label scripts on one page hang the whole browser
  (measured in review round 1), so each tool refuses the other's ports. ⚠ A `browser_tabs.cjs` older than 0.84.0
  has no such refusal: never aim it by hand at a port in the ranges.
- The ADR was rejected in all three review rounds (Claude, Codex, Codex) and accepted by the owner's ruling; every
  fix has a test (`Tools/Debug/test_browser.py`). ADR: `Memory/tasks/20261204-083500-browser-standard/`.

## 0.83.2

- **Fix: the SessionStart note spliced the scratch path into the wrong place.** 0.83.0 filled the note's arguments out
  of order, so the scratch path landed after "BEFORE any dispatch" and the slot after "intermediate files under" was
  empty. Found live by DevWK-Mac after a restart. The order is fixed, the text is built by `session_text()`, and the
  selftest renders it (the 0.83.0 order fails it). Only the model-facing note was wrong; the path in rule 8 of every
  dispatch was always right.

## 0.83.1

- **With `scratch_root` unset, the owner is told why it matters and where to put it.** Owner 2026-11-25: "dispatch
  should also check: if this setting is empty, prompt the owner with advice - why it should be set and what path to set
  it to". The first dispatch that goes through in each session shows the reason and a suggestion for this machine on
  screen: on Windows `<drive>:\Cache\dg-scratch` when the repository's drive is not the system drive; on macOS/Linux a
  cache folder on another disk (such as `~/.cache` on a separate volume). Advice only, never a refusal; not shown when
  the disk is merely unmounted (that is 0.83.0's fallback).

## 0.83.0

- **A task's scratch can live on the machine's throwaway disk.** Owner 2026-11-25: "I want every task's scratch on the
  disk meant for unimportant temp files", then "1 D, 2 config file, 3 fall back", and "when a problem is found, stop at
  the next point where it is safe to and ask for it to be handled". Set `scratch_root` in THIS machine's
  `~/.claude/dispatch-guard/config.json` (a repository's own config is never read for it) and put an empty
  `.dispatch-guard-scratch-root` marker in that folder; scratch then goes to `<scratch_root>/<repo-key>/<task>/scratch/<NN>/`,
  outside the repository. Folder absent (disk not mounted) -> back to the repository's scratch. Any other problem (no
  marker, not a fully qualified path, a link, inside the repository, a key owned by another checkout) **refuses every
  dispatch** and tells the owner on screen. The path is resolved at every SessionStart and every dispatch, and rule 8
  always carries the one in force. On the cache disk the cleaner deletes only below `<root>/<key>/<task>/scratch/<NN>/`,
  checks for links on the way, and refuses everything while the root is not usable. Evidence is now COPIED into
  `evidence/` - written as `.partial`, checked, renamed, then cited (replacing 0.82.0's "move"). New module
  `hooks/scratch_root.py`. ADR `Memory/tasks/20261125-203407-scratch-root-on-cache-disk/` (one Codex round plus three
  checks; the mid-run-unmount residual accepted by the owner).

## 0.82.0

- **A task's `scratch/` is never committed; what is kept moves to `evidence/`.** Owner 2026-11-25: "scratch should be
  ignored; what must be kept is archived to another path". The old rule said both "evidence stays in scratch" and
  "gitignore scratch if the task folder is committed" - the same folder - so projects read it differently; one tracked
  all of scratch, and with untracked build output beside it VS Code's git watcher kept a Mac's CPU near full for about two
  days. Now: every project ignores `Memory/tasks/*/scratch/`; what is kept (the same scope as before) moves to
  `<task>/evidence/<NN>/`, **moved and checked before it is cited**; no credential or machine identifier goes into
  `evidence/`. Changed: the `dispatch-protocol` skill (both languages), rule 8 of the block prepended to every sub-task
  prompt, the SessionStart note, the resume reconstruction text. A project that already tracks scratch: by default add the
  ignore line and change nothing tracked; untracking legacy scratch is optional, needs that project's owner, and the steps
  are in the skill. This repository takes the default: ignore added, its 5,568 tracked scratch files untouched, and the
  snapshot ignore rules widened to the whole task tree. ADR `Memory/tasks/20261125-201217-scratch-always-ignored/` (one
  Codex review round).

## 0.81.2

- **Usage is read on a Mac that sets `CLAUDE_CONFIG_DIR`.** Owner 2026-11-22: "the usage watcher seems unable to read
  usage". With that variable set, Claude Code keeps its credentials in the keychain item
  `Claude Code-credentials-<first 8 hex of sha256 of the config dir>` and refreshes only that one, leaving the plain
  `Claude Code-credentials` to expire. Only the plain name was read, so once its token expired every read said
  `OAuth token expired` and the Mac's usage froze for nine hours. Both names are now read and the later expiry wins;
  `.credentials.json` is read from `$CLAUDE_CONFIG_DIR` too (`~/.claude` when unset, as before).

## 0.81.1

- **A rate-limited usage read now waits as long as the server says.** Owner 2026-11-18: "if it says wait 11 minutes,
  wait 11 minutes". The `Retry-After` (seconds) on a `/api/oauth/usage` 429 is now kept in `fetch.429`, and the next
  read is scheduled after it, in place of the 2/4/8/16-minute doubling; still capped at 30 minutes, floored at
  `fetch_seconds`. A 429 without that header doubles as before. Measured: this account answered 429 from 13:24 on with
  `Retry-After 692`; a Claude CLI User-Agent got the same, and Claude Code itself calls the same endpoint, so there is
  no other source to read. The 429 line in `fetch.log` now carries `(Retry-After N s)`.

## 0.81.0

- **Browser tab labels ("[port-n role]"), ported from Game into the plugin.** Owner 2026-11-14: label every tab with its
  number and user, for anyone who opens Playwright; 2026-11-15: "add it to this plugin". `skills/cowork/tools/browser_tabs.cjs`:
  `label <port> <role> [url-part]` tags your tabs, `keep <port>` puts lost tags back every second. Talks to Chrome's
  DevTools port directly - no Playwright, nothing to install (Node 22+). Never takes another role's tab; one keeper per
  browser; never closes a tab or the browser; the in-page code matches Game's, so both can run on one browser. Cowork
  `coordination.md` 2.10. ADR: `Memory/tasks/20261115-090000-browser-tab-labels/ADR.md`.

## 0.80.0

Released together with 0.79.0 (0.79.0 was never published on its own).

- **A run's log is deleted once its result is recorded.** Owner 2026-11-14: "a log is only there to show progress if a
  run is cut off, so once the work is done and the results are in the report and data tables it can go"; scope "logs
  only"; "from now on only"; keep an external model's final reply. When a run's result (a sub-task, a Codex call, a test
  run) is in its report, data table or `progress.md`, whoever started it copies in what only the log holds (a number,
  the failing line, a session id) and deletes that one file by its absolute path. Probes, fixtures, measured copies and
  anything a report cites stay; a log git already tracks is left alone. In dispatch-protocol (en/zh) and sub-task rule 8,
  worded like the global user-CLAUDE.md (dev-workstation a277b7f). ADR:
  `Memory/tasks/20261114-105000-delete-logs-after-report/ADR.md`.
- **The main session's own task output goes in the task folder too (WIN, 74e2546).** Owner 2026-11-13: Claude Code's
  system prompt tells every session to always use its scratchpad, and Apo-E1 wrote task output there. The SessionStart
  context and dispatch-protocol (en/zh) now say the rule binds the main session as well and overrides that default; a
  reminder, not a refusal.

## 0.79.0

Owner, 2026-11-12: "there should be no switch - it should simply work; once the owner names it, it must succeed, every
time, until the owner renames it" and "it must work for anyone who updates the plugin".

- **The owner's session name comes back after every restart, with no setting, in every project.** An attended resume of
  a session with a stored name N shows `N_` (the owner's underscore) until the owner's first prompt, then `N`. That is a
  title the hook set in this run, so a Remote Control opened after the first prompt takes N too (FINDINGS 2026-11-11).
  An equal title is ignored by Claude Code, hence the two steps.
- During `N_` a message to `N` still arrives (a unique name prefix is delivered, measured 2026-11-12); if another name
  also starts with N the sender is shown the candidates.
- An owner rename in between wins. If another live session holds N, it is not taken: the session keeps `N_` and is told
  to tell the owner.
- Not restored: names with spaces, CJK or `.`; fresh tabs, compaction, `/clear`, sub-agents, headless sessions. A Remote
  Control opened before the first prompt is named `N_`; a bridge that was wrongly named before the restart reattaches
  wrongly named (rename it once by hand).
- The 0.77.0 role keys still work: with both set, the role name is restored (same two steps). ADR:
  `Memory/tasks/20261112-144435-owner-name-restore/ADR.md`.

## 0.78.1

Owner, 2026-11-12: a deliberately stopped agent must not leave the session waiting for its slot.

- **A successful TaskStop of a background agent releases its dispatch slot at once.** It used to wait for
  `slot_ttl_min` (30 min after the agent's last hook); today Game-Mac5's next dispatch was refused twice after a stop,
  until the slot file was renamed by hand. Only `task_type: local_agent` counts; a stopped background shell is
  ignored. The slot record is checked, so a slot another dispatch holds is never freed. Logged as
  `RELEASE(background stopped)`. ADR: `Memory/tasks/20261112-1440-taskstop-release/ADR.md`.
- Not covered: interrupting a FOREGROUND agent with Esc is unchanged.

## 0.78.0

Owner, 2026-11-12: "enforce it" - a resumed session read the "check in first" reminder and skipped it, measured twice today.

- **New guard `guard_wake_checkin`.** After an attended resume, with a live peer in the repository or cowork used, the
  first write (any file tool) or `git commit` that is not a check-in is refused once. A check-in is a board write
  carrying this session's id: a file-tool write inside `cowork_checkin_dir` (else a path with a `checkin` / `cowork`
  directory, `skills/` excluded), or a commit whose working tree or index adds a line with the id against HEAD (the hook
  runs before a chained `git add`, so both are read). A current check-in just retries and passes; it never repeats.
- Headless resumes (which must not check in), sub-agents, `/clear`, compaction, the alarm and idle gaps keep the
  reminder only.
- Overturns ADR 20261001-085000 D8 ("a reminder, not a refusal") through D8's own reconsideration clause. New ADR:
  `Memory/tasks/20261112-074900-wake-checkin-enforced/ADR.md`. MAC pre-reviewed it (one blocker: headless resume); one
  Claude round said REJECT (a chained commit stages the board too late), fixed and covered by a test of that exact shape,
  not re-reviewed.
- Known gaps: shell writes are seen only at the commit; a read-only first turn is not refused; with nobody typing
  nothing runs (an opt-in `initialUserMessage` is for later).
- New check `Tools/Debug/test_wake_checkin.py`; the README cowork chart marks the check-in box as a gate.

---

## 0.77.0

Owner, 2026-11-11: "do the local name first", "A" - no more /rename after every restart; a session takes its role's name. ADR: `Memory/tasks/20261111-213912-auto-role-identity/ADR.md` (revision 4).

- **New hook `hooks/role_title.py` (SessionStart, UserPromptSubmit).** Off unless the project sets both
  `cowork_checkin_dir` (the check-in folder) and `cowork_name_format` (e.g. `"Game-{role}"`) in
  `.claude/dispatch-guard.json`. The role is the stem of the ONE `*.md` in that folder holding this session's id.
- **It renames only when the name differs.** A resume already restores the stored title, so a correct name is left
  alone; a wrong one (renamed by hand, or a fresh tab whose check-in was just written) is set back through the hook's
  `sessionTitle`. No message is sent and no extra turn runs.
- **It never takes another session's name:** a name another live session holds is not set (the session is told), nor
  is one when the session registry cannot be read, nor when two check-ins hold the same id. Headless `claude -p`
  sessions are untouched.
- **The Remote Control name is out of scope:** a hook title does not reach an existing Remote Control bridge; tracked
  in `Memory/PENDING.md`.
- Tests: `test_role_title.py` (8 groups, three mutations killed).

---

## 0.76.3

Owner, 2026-11-11: "do it" - Game-Mac6 measured that images have their own limit; 0.76.2's "charged to the main limit" was wrong.

- **Image generation has its own limit, which the usage read does not list.** From 11-11 05:32, `image_gen` in 121
  sessions failed with `image generation failed: http 429 ... usage_limit_reached ... resets_at 14:46` while the main
  5h limit was at 5-77% and text kept working. 0.76.2's mistake: it counted sessions that called image_gen without
  reading the tool's error.
- **`--codex-verdict` reads Codex's last 24 h of session logs** (`$CODEX_HOME/sessions`), finds the newest image
  refusal, and appends `| limit image generation: WAIT until <time>`; `--json` `limits` gains an `image_generation`
  entry. It disappears once that time passes or image_gen produces an image again (only image_gen's own result
  counts; a view_image output does not). Reported, never refused; the main word and exit code are unchanged.
- Tests: `test_codex_usage.py` gains the image-limit cases, and the whole suite now runs on an empty Codex home so
  real logs never reach a case. Three mutations killed.

---

## 0.76.2

Owner, 2026-11-11: "just fix the plugin" - 0.76.1's premise, "text and images are separate quotas", was measured false.

- **Image generation is charged to the main `codex` limit.** In this Mac's Codex logs (`~/.codex/sessions`), 150
  sessions after 11-11 01:00 called `image_gen`, all recorded under `limit_id: codex`.
- **`premium` is the overflow once the main limit is spent (workspace credits).** The main 5h limit hit 100% at
  11-10 23:58 (reset 01:06); the 49 calls from 23:57 to 00:01 fell over to `premium`, found zero credits, and all
  failed with "Your workspace is out of credits". The main limit was at WAIT throughout, so the verdict was right:
  **no code change**.
- PROTOCOL.md "8. Codex verdict" and the README drop "for example an image quota" and say that a `premium`
  out-of-credits failure is the main limit at WAIT: wait for its reset; nobody needs to refill anything.

---

## 0.76.1

Owner, 2026-11-11: "yes, add it" - Game-Mac6 reported that Codex counts text and image use against separate limits.

- **The Codex verdict gives one word per limit id.** Every limit the server lists in `rateLimitsByLimitId` is
  appended to the same line as `| limit <label>: <WORD>[ until <time>] - <action>`, and `--json` gains a `limits`
  list. The label is the limit's limitName, or its id when it has none. No "image" id is hard-coded, because both
  machines see only `codex` today.
- **Only the main `codex` limit decides the word, the exit code and the gate.** Another limit at WAIT is reported,
  never refused and never announced: a command line cannot show which limit a call will spend. With only the
  `codex` limit, the output is byte-identical to 0.76.0.
- ADR addendum: `Memory/tasks/20261110-164252-codex-usage-gate/ADDENDUM-0.76.1.md`. Its one Codex round said
  REJECT because the "identical to 0.76.0" claim was too broad. The fix drops a fallback to the map when there is no
  top-level snapshot, so the main word now decides exactly as in 0.76.0.
- `test_codex_usage.py` adds these cases: two limits, a map holding only codex, a map with no top-level snapshot,
  and unnamed or malformed limits.

---

## 0.76.0

Owner, 2026-11-10: how to stop agents either complaining about Codex over and over once it hits its limit, or
quietly never using it again - "if it can be known, don't ask; note when it is usable next and carry on after the
reset" - and "just never use the free reset credits". The design was settled by four parties (DevWK-Win, DevWK-Mac,
DispatchGuard-Win, DispatchGuard-Mac); the ADR had two review rounds (Claude, Codex) whose blockers were fixed. The
Codex follow-up's last verdict was still REJECT, on one residual heredoc case; that case is fixed and covered by a
test, and was not re-reviewed (the owner left it to WIN): `Memory/tasks/20261110-164252-codex-usage-gate/ADR.md`.

- **New command `usage.py --codex-verdict [--json]`**: asks the Codex server (`codex app-server` →
  `account/rateLimits/read`, no model call) and answers GO / PACE / WAIT <time> / UNAVAILABLE <reason> / OFF,
  exit codes 0-4. One machine-wide cache (60 s at GO/PACE, 5 min otherwise), one probe at a time. New module
  `hooks/codex_usage.py`.
- **Finding codex**: `codex.path` in `config.json`, then PATH, then the newest VS Code ChatGPT extension's
  `bin/<platform>/codex` (macOS has no codex on PATH).
- **New guard `codex_gate`**: refuses an agent's Codex call while the account is at its limit (server-measured) or
  `codex.enabled` is false, naming the reset time and telling it not to ask the owner. It reads the cache only and
  never probes inside the hook; a stale cache starts a detached refresh. Unmeasurable usage lets the call through.
  It understands comments, quotes, heredocs, `$( )` and backticks, so `grep codex` or `echo codex-notes.md` pass.
- **New guard `guard_reset_credit`**: refuses sending the method that spends a free reset credit, in shell commands
  and file writes, at every verdict.
- **The owner hears each state once per machine**: states are fixed names with no time in them, so a moving reset
  time never re-announces; recovery to GO clears them.
- **A broken probe means use Codex anyway** (it can never retire Codex); Codex's own session log is only a note,
  never a WAIT.
- New check `Tools/Debug/test_codex_usage.py`: a fake codex plays every server behaviour and asserts that only the
  three read methods are sent. Windows `test_all` 29/29.

---

## 0.75.17

Owner, 2026-11-02: "DispatchGuard-Mac is online; DevWK-Win will come to discuss something - solve it together."

- **`unattended-work` no longer asks the agent to print an English confirmation line.** dev-workstation's new Stop hook
  blocks a mostly-English reply (the owner's reply-in-Traditional-Chinese rule), and this skill made the first output a
  verbatim 215-character English banner - so every load was blocked once, and no agent could satisfy both. DevWK-Win
  measured 150 real turns: 7 of 90 blocks were the banner alone; without it, 83, none new and none freed wrongly. The
  evidence that the skill loaded was already dispatch-guard's own `⭐ unattended-work ACTIVE — dispatch-guard saw the skill
  invoked` (0.71.0), and the agent's line was already recorded as a claim; the hook line is not model text, so the
  language check never counts it (measured by DevWK-Win). The six-rule summary and "say which rule you will not follow"
  stay, in the owner's language.
- A follow-on under the 0.71.0 decision (hook notice = evidence, agent line = claim), not a new durable judgement, so no
  ADR.
- The "print its ACTIVE line" requests are gone too: `hooks/unattended.py`, the guard_unattended_first reason in
  `cmd_guards.py`, the declaration notice in `dispatch_gate.py`; both README charts follow.
- **New gate:** `test_skill_frontmatter.py` fails if any `skills/*/SKILL*.md` demands an agent-printed verbatim line
  (matched on the demand, not the banner); the old wording put back is caught in both languages, while cowork's
  "version in the first output line" and the prose describing the hook line are not. Windows `test_all` 28/28.

---

## 0.75.16

Owner, 2026-11-01: "I need a Usage Watch in every VS Code window … fix the plugin so that however many usage.py run,
only one query goes out", the same way on Windows and macOS.

- **Symptom:** the usage API keeps answering 429. fetch.log holds 622 since 10-14, about 70 a day on 10-30 and 10-31.
  The Mac runs 3 `usage.py --watch` (one per VS Code window), and since 10-30, 42 of the 96 seconds that logged a 429
  sent 2-3 requests in the same second.
- **Cause:** "who tried last" was a read of the old claim and a separate write of the new one, so processes arriving
  together all read the old claim and all fetched. The code's own note said to upgrade to a real lock once fetch.log
  showed paired 429s.
- **Fix:** an `O_CREAT|O_EXCL` lock file (`fetch.lock` in the state dir) wraps the check and the claim, on Windows and
  POSIX alike. Of processes arriving together, one gets the lock and the rest do not fetch. The lock is held for
  milliseconds; a lock whose holder died is cleared after 10 s. The 0.75.15 429 backoff is decided inside the lock.
  Every window can keep its own watcher; all read one record.
- **Tests:** new `test_fetch_single_flight.py` (in `test_all`): 16 processes asking at one instant, 5 rounds, exactly
  one granted each time; without the lock all 16 were granted (4 of 4 mutations killed).
- **Per machine, by design.** Owner, 2026-11-01: 「這個查詢應該以機器為單位而不是以帳號為單位」. The Mac and Windows are signed
  in to the same account (the `acct` hash matches); each machine queries once per interval. There is no
  coordination across machines.
- Evidence: `Memory/tasks/20261101-070355-usage-single-flight/`.

## 0.75.15

Owner, 2026-10-29: the watcher showed `--` everywhere and `(43 min old)`; chose "a longer backoff" and asked for
the state to be shown.

- **Consecutive HTTP 429s from the usage API double the wait.** Every failure used to wait one `fetch_seconds` (120 s);
  `fetch.log` recorded a 429 every two minutes from 22:04, 21 in a row. The streak now lives in `fetch.429` and the
  wait is 2, 4, 8, 16 minutes, capped at 30; one success clears it.
- **The watcher's dot becomes 🚫**, with the note `API 429 since HH:MM, next try HH:MM`; the `--verdict` line's
  `[data N min old - may understate]` carries the same words, so a session knows its number predates the block.
  The gate decides exactly as before.
- Verified: `usage.py --selftest` checks that two 429s wait 240 s, the 30-minute cap, the clear on success, and the
  🚫 and the note; Windows `test_all` 27/27.

---

## 0.75.14

Owner, 2026-10-28: chose "skill text only".

- **While a background agent holds its slot, arm a self-wake before ending the turn.** `dispatch-protocol` refusal #2
  (both languages) gains two rules: arm a wake of about 30 minutes (ScheduleWakeup or CronCreate) before ending the
  turn; on a "waiting on its own background work" notice, check whether the report file exists and what the agent is
  waiting on - report written and the job only a wait or poll loop means stop that job and treat the agent as done.
  Measured 2026-10-28 (Mac, Claude Code 2.1.299): an agent wrote its report, then sat in an `until grep -q "^real"`
  loop that could never match (zsh's `time` prints no `real` line), so the "finished" notice never came; the
  dispatcher waited as the old rule said, with no wake, for almost 8 hours. Stopping the loop brought "finished" within
  a minute. The gate is unchanged: this is skill text, and an agent that ignores it still stalls.

---

## 0.75.13

Owner, 2026-10-22: "scratch sometimes has very many levels - can your script handle that? Will the agent know how many
levels it has to delete?"

- **`scratch_clean.py` has no depth limit any more.** 0.75.12 deleted recursively and Python stops near 1000 levels:
  measured on a 1100-level tree whose deepest path is 2334 characters, 0.75.12 raised `RecursionError`, deleted nothing
  and printed no last line. A loop now deletes the same tree; `--build` already walked with a loop and finds a
  `node_modules` 1100 levels down.
- On Windows the walk and the delete use the `\\?\` extended-length form, so a path past 260 characters goes on a
  machine without LongPathsEnabled too (this machine has it on; that case is not measured).
- The agent does not need to know the depth: it names the top folder and everything under it goes; `--build
  <subtask folder>` finds build folders at any depth. The one limit is that the path itself is at least two below
  `scratch`, and the refusal now says what to give instead (the things inside it, or `--build`).
- Verified: `test_scratch_clean.py` deletes an 1100-level tree whole and with `--build` (300 levels on macOS, whose
  absolute paths stop at 1024 characters); 10 mutants still killed.

## 0.75.12

Owner, 2026-10-22: "could you first write a script that deletes the temporary files under a given scratch path that
need not be kept, and then call it with the path as an argument?"

- **New tool `hooks/scratch_clean.py`: the one way to delete scratch.** Called as `bash ~/.claude/dispatch-guard/run.sh
  scratch_clean.py <path>...` (each path whole), `--build <dir>` (only rule 8's build folders), `--dry-run` (the plan
  only). A command that calls it has no `rm`, so Claude Code's dangerous-rm checks (the three shapes 0.75.8, 0.75.9 and
  0.75.11 refuse) do not fire - measured on Windows (2.1.291): called with `$S/$k`, unset variables, or `cd` then
  `out/*`, it ran.
- **What it refuses:** a path not at least two levels below a `scratch` folder (`scratch/<subtask>/<thing>` - a whole
  sub-task folder is its evidence) or one below a `scratchpad`; a `..` path; a path that passes through a link or
  junction below the outermost scratch (the delete would land elsewhere); anything git tracks (asked from the scratch
  folder itself, case-insensitively); any check that cannot be answered. A link inside a deleted tree is removed as a
  link; a read-only hard-linked file keeps its permissions (changing them would change the original too). One line per
  path, and a last line `scratch_clean: <n> deleted, …` that is the report's evidence - no last line means it did not
  run.
- PREPEND rule 8 and the dispatch-protocol skill (both languages) point at the tool; the 0.75.8 and 0.75.11 refusals name
  it with the refused rm's own path words (`scratch_clean.py out/*`, `scratch_clean.py "$S/$k"`), so it deletes the same
  thing; the 0.75.9 one (whose rm is usually text in a sed string) does not.
- Verified: `Tools/Debug/test_scratch_clean.py` (`scratch clean` in `test_all`) runs every refusal with `--dry-run`, so
  a broken check fails the test instead of deleting; 10 mutants killed. ADR (one round; REJECT's two blockers fixed):
  `Memory/tasks/20261022-212421-scratch-clean-script/`. Not measured on the Mac; running sessions get it after a restart.

## 0.75.11

Owner, 2026-10-22: two screenshots of a Windows Game session stopped on "Allow this bash command?".

- **A third delete Claude Code holds: two variables it cannot resolve.** `S=… && for k in …; do D=$S/$k; rm -rf
  "${D:?}"; done` has no `cd` and no function, so neither 0.75.8 nor 0.75.9 matched it, yet Claude Code held it for the
  owner (bypassPermissions does not clear it): "This command sets $D from `$S/$k`, which is the filesystem root when the
  variable in it is empty … A `${D:?}` guard does not help". The rule measured on Windows (Claude Code 2.1.291): an rm
  target with **two or more** unchecked variables (followed through a same-command `D=`) is held when any of them was
  not set by this command before the rm (a `for` variable, an environment variable), or when a loop has already run
  (`done` before the rm - even variables set after it). One variable (`"$X/a"`), both set before a loop with the rm
  INSIDE it, no loop and both set (`k=a && rm -rf "$S/$k"`), and every part `${x:?}`-checked all run.
- `guard_held_delete` gains a third branch, `_unresolved_rm()`, whose reason offers measured rewrites:
  `rm -rf "${S:?}/${k:?}"` (or `D="${S:?}/${k:?}"; rm -rf "$D"`), or a loop over literal absolute paths. Logged
  `CMD-HELD-DELETE(unresolved)`.
- Verified: `test_held_delete.py` pins 10 held shapes (the owner's second screenshot verbatim among them) and 14 running
  ones; 6 mutants killed (a seventh differs only for an unmeasured `D=x rm "$D"` and is documented in the script).
  Addendum: `Memory/tasks/20261021-105230-held-delete-guard/ADDENDUM-0.75.11.md`. Not yet measured on the Mac; running
  sessions get it after a restart.

## 0.75.10

Owner, 2026-10-22: "please add the small fix you mentioned".

- **A peer's message no longer declares a session unattended.** Another session's message arrives as a prompt, and
  `note_unattended_declaration()` matched its words: a peer writing "so unattended runs never stop" (and later
  「無人值守」) set this session's never-cleared marker - after which a dispatch over `max_model_price` is refused
  instead of asked, and the first dispatch is refused until `unattended-work` is loaded. Measured in the gate log
  (`2026-10-22 09:43:39 UNATTENDED-DECLARED word='unattended'`). Now a `<cross-session-message …>` block is dropped
  before matching and a payload whose `origin.kind` is `peer` is skipped; the owner's own words still count, including
  beside a peer block.
- ⚠ Whether the hook payload carries the wrapper or `origin` was not measured (the transcript record carries both). A
  word seen only in a peer's text is logged `UNATTENDED-IGNORED … (wrapper|origin)`; a bare peer body with neither would
  still declare, and the next false match would show it.
- Known and unchanged: the owner's own words that merely describe the purpose (「…無人值守持續作業的目的」) also match - the
  0.70 design accepts a false match (it costs a refusal); changing the match width is the owner's decision.
- Verified: three cases in `test_guards.py` (wrapped peer message, `origin` peer, owner words beside a peer block); two
  mutants (strip removed, origin check removed) killed. Windows `test_all` green. 0.75.9's re-parse shapes measured on
  Windows too (Claude Code 2.1.291): J01, K10, L02, L04, C-L4-only HELD, F01, F02 ran - same as on the Mac.

## 0.75.9

Owner, 2026-10-22: a DevWK-Mac command "asked the owner to confirm again ... the gate should refuse it and ask for a
rewrite, so the work does not pause waiting for an answer".

- **Another shape Claude Code holds, with no `cd` at all:** when a command **defines a shell function** (`name() {`,
  `function name {`) or runs **`eval`**, Claude Code parses single-quoted strings **again**. An `rm` after a separator
  inside one (`&&` `||` `;` `|`, escaped or not) whose target is `/` when its variable is empty (`"$v"/`, `"$v"/*`,
  `"${v}"/`, `$v/`, `$v/*`) waits for the owner's click - even when it is only text (DevWK's was `rm -rf "$lock"` in a
  sed replacement).
- **Fix:** a second branch in `guard_held_delete` refuses it first and says how to rewrite: write the text to a file
  with the Write tool and pass the file (`sed -f <file>`, `sh <file>`), or move the function into a script file; for a
  real delete make the target unable to become `/` (`"${VAR:?}"/` or a literal absolute path). Logged as
  `CMD-HELD-DELETE(reparsed)`; same switch, `guard_held_delete`.
- **The boundary is measured:** the VS Code extension's own Claude Code 2.1.304, headless, bypassPermissions, about
  90 shapes, each checked to be the exact command the model ran; 28 held, 63 ran, both lists pinned in
  `test_held_delete.py` (generated from the measured files with `repr()`). 15 of 15 mutations killed. Mac `test_all`
  26/26.
- Not measured, so not matched: `sh -c` / `bash -c` with a root-expandable target (the model refused to run the probe),
  and the same shapes on Windows.
- Evidence and boundary: `Memory/tasks/20261021-105230-held-delete-guard/ADDENDUM-0.75.9.md`, `scratch/03-reparse-probes/`.

## 0.75.8

Owner, 2026-10-21: "now when an agent deletes scratch a dialog asks me - can it not ask? It pauses and breaks the
task"; approach chosen by the owner: "refuse and send back for a rewrite".

- **The dialog is Claude Code's own check, not dispatch-guard's, and bypassPermissions does not clear it.** Measured
  on Claude Code 2.1.291 (headless, Windows): a command that changes directory (a relative `cd`/`pushd`, a `(cd …)`
  subshell, an MSYS `/d/…` target on Windows) and `rm`s a relative path ending in a bare `*` (`dir/*`, `*`,
  `./dir/*`, `"$D"/*`) gets "Dangerous rm operation detected … This requires explicit approval and cannot be
  auto-allowed by permission rules"; PowerShell `Remove-Item <dir>\*` is blocked as a protected path. 0 asks in the
  gate log on either machine. Cost: one wii session waited 7.3 hours on `cd /d/…/Build/Wii/app && … rm -rf contract/*`.
- **New guard `guard_held_delete`** (on by default, own switch, fail-open). It refuses those shapes before Claude
  Code's dialog, with a rewrite that deletes the SAME entries in ONE command and was measured to run: an absolute
  path, `D=<dir> && rm -rf "${D:?}"/*`, PowerShell `Get-ChildItem <dir> | Remove-Item -Recurse -Force` - and says not
  to split it into two calls (the next one's working directory can differ). The agent rewrites at once; the run does
  not stop. Pattern deletes (`dir/*.log`), absolute paths, `"${D:?}"/*` and a quoted drive-letter `cd` pass - Claude
  Code runs them. Heredoc bodies and quoted strings are data. It sits before the relative-cd warning.
- PREPEND rule 8 and the dispatch-protocol skill (both languages) gain the same sentence; the gate selftest pins it.
- Verified: `Tools/Debug/test_held_delete.py` (`held delete` in `test_all`) drives 23 measured held shapes and 28
  measured running shapes through `main()`, plus mutation, order, switch, fail-open and unstamped; 10 mutants killed.
  ADR and measurements: `Memory/tasks/20261021-105230-held-delete-guard/` (round 1 REJECT, both blockers answered
  with new measurements).
- ⚠ Running sessions get it after a restart. The guard mirrors a Claude Code check: re-probe after a Claude Code
  update. Mac, measured by MAC (the VS Code CLI 2.1.304): a relative `cd` is held, a POSIX-absolute `cd` (quoted or
  not) runs - and the guard does not refuse it either.

## 0.75.7

Owner, 2026-10-21: 「請繼續」 - fix what Reglow-Mac1 reported: when the harness runs a sub-agent in the background, the
gate treated it as "returned" at launch.

- **Symptom:** Claude Code 2.1.299 / 2.1.304 run an `Agent` call in the background by default (its Agent tool has no
  `run_in_background` at all), and `PostToolUse` arrives AT LAUNCH with `isAsync: true`,
  `status: "async_launched"`, `agentId`. 0.75.6 freed the one-at-a-time slot right then (so a second dispatch
  would pass) and reported every report file "was never created" - 9 of 9 in Reglow, and both of this
  repository's own ADR reviews.
- **Fix:** a background launch keeps its slot, marked with the agent id; no file check; the model is told it is
  still running, to dispatch nothing next until its notification says it finished, and to check that
  `<report>` exists then; `progress.md` gets a `LAUNCHED IN THE BACKGROUND` row. The slot is released on that
  agent's **`SubagentStop`** (newly subscribed), where the report check runs (a missing file is shown on screen
  only) and a `FINISHED` row is written.
- **A stop is not a finish:** while background work the agent started itself (a Bash `backgroundTaskId`, a nested
  background agent) is still running, its stop is interim (measured: the same agent is woken when that work
  ends and stops again) - the slot is kept and a `WAITING` row is written.
- **The background agent's own hooks refresh its slot**, so `slot_ttl_min` measures silence, not age: a
  40-minute background agent keeps its slot, a dead one is still reclaimed after 30 minutes. The slots-full
  refusal says which holder runs in the background and to wait for its task-notification.
- **A background holder above the current approval** (an expired approval, another task folder) still counts.
- **Overturns old design decision 2** ("no hook fires when a background dispatch finishes, so counting is
  impossible" - measured false). Asking for `run_in_background: true` is still refused, now on the owner's rule;
  a call the harness backgrounds by itself is counted. Cost: at the gate an approved N becomes a rolling window,
  and batches of N are the dispatcher's to keep (dispatch-protocol, README, PROTOCOL.md rewritten).
- Not known: a background agent waiting on a long background job of its own with no hook for 30 minutes loses its
  slot (logged as a background agent); `isolation: "remote"` and `TaskStop`-stopped agents are not measured.
- ADR (two rounds: round 1 REJECT, both blockers answered; round 2 ACCEPT WITH NON-BLOCKING FINDINGS) and
  measurements: `Memory/tasks/20261021-094254-harness-background-agents/`. New test `test_background_agent.py`
  (17 of 17 mutations killed).

## 0.75.6

Owner, 2026-10-20 (relayed by mac-initial-6c): change the "do not delete scratch" hint - Game's sub-task scratch on
the Mac grew to 37 GiB in three days (measured 37.30 GiB, mostly iOS project copies and Xcode build output).

- **The rule is now "keep the evidence, delete the build"** (PREPEND rule 8 and dispatch-protocol, en + zh): what
  was run and printed (build logs too), and anything a report cites or a finding depends on, stays; what can be
  rebuilt (project copies, `node_modules`, `.build`, `DerivedData`, `SourcePackages`, `ModuleCache`, `target`,
  `dist`, `build`) is deleted AFTER the report is written, ONLY inside the sub-task's own `scratch/<subtask>/`,
  and the report says what was built, how large, and that it was deleted; the dispatcher checks that sub-task's
  scratch on return and removes leftovers.
- **Never delete through a link**: `rmdir` a junction on Windows, `unlink` on macOS/Linux; no `find -L`.
- Removed "the task folder is deleted or archived as a unit; scratch needs no cleanup" - nothing ever did that.
- No hook enforcement: measuring 37 GiB of scratch took 4.7 s, too slow for a hook. The existing 37 GiB is Game's
  and is not deleted here.
- ADR (one round, two blockers answered): `Memory/tasks/20261020-140124-scratch-keep-evidence-delete-build/`. The
  gate selftest pins the new rule and keeps the old sentence out (3 mutants killed). test_all on the Mac 24/24.

## 0.75.5

Owner, 2026-10-18: please fix it - Game-Mac1 was "woken" at 02:53 and did nothing; the alarm gave up at 03:13.

- **Cause:** its alarm was armed at Stop. The request to schedule its own CronCreate wake went to the person only
  (`for_screen`), never to the model, so it scheduled none and depended on the OS alarm's relayed cross-session
  message - which sat in its inbox unread: the receiver ran in bypassPermissions, the relay in default mode, and
  a message across permission modes is held for the owner's approval (inferred; the owner's screen at the time
  was not seen). A sibling session that had its own CronCreate job woke at 02:51.
- **Fix:** when THIS Stop armed an alarm, a person is at the session, and it has no wake job for that time, the
  Stop hook blocks the turn end once (`decision: block`) with the route-A request as the reason; the session
  schedules the job and the turn then ends. At most once per arm (a later Stop for the same alarm does not arm,
  so it cannot block); never for a continued turn, a sub-agent, a headless session, or an older Claude Code
  without `session_crons`. Logged `ROUTE-A-ASKED`.
- **Deliberately not done:** running the relay in the receiver's permission mode - that would approve on the
  owner's behalf and bypass the hold-for-approval boundary.
- Overturns "on_stop never blocks the turn end" (ADRs 20260902-142400, 20261001-085000 D7); the owner decided
  the 2026-10-01 PENDING item. ADR: `Memory/tasks/20261018-161212-wake-held-and-route-a/ADR.md` (one round, its
  three blockers answered).
- Tests: new `test_route_a_stop.py` (the real `on_stop`; 6 mutants killed). test_all on the Mac 24/24. Not
  re-run on Windows.

## 0.75.4

- cowork (MAC): `cross-machine.md` 1.1 and 1.8 now say waking an idle peer over Remote Control was measured in
  both directions, one probe each (Windows -> Mac ~7 s, Mac -> Windows ~12 s, 2026-10-15, clocks not
  cross-checked). Text only; no code changed.

## 0.75.3

- **A machine already installed, whose statusline has no `refreshInterval`, gets it back at session start.**
  0.75.2 fixed only the fresh-install path; a machine installed fresh on 0.75.1 or earlier (the Windows
  development machine and the Mac both, `--status` showing `⛔ NOT SET`, measured 2026-10-15) already had the
  right command, the gate's repoint and adopt both return early when nothing needs rewriting, so the timer never
  came back and the numbers froze between turns, reading LOW. The gate now adds the timer to THIS PLUGIN'S
  statusline at session start and logs `STATUSLINE-REFRESH-ADDED`; a foreign statusline is untouched, a timer you
  chose is kept. ⚠ How the timer went missing on that Windows machine was not found - if the same line keeps
  appearing in the log, something else is removing it.
- cowork (MAC): over Remote Control a `SendMessage` also wakes an idle peer - the waiting side may end its turn
  after one waiting line; the side that finishes MUST `SendMessage` the waiting peer after landing the result (a
  push or a file wakes nobody); there is no read receipt, so no answer within a few minutes means watcher or owner.
- Verified: new cases in `test_install`'s gate self-heal section (added, not repeated, logged, a chosen timer
  kept, a foreign line untouched); five mutants (ownership check removed, save dropped, chosen timer overwritten,
  no return value, not logged) all killed. ⚠ The SessionStart wiring can only be checked by a real new session:
  after updating, open one, and `--status` should say `statusline refresh : every 60s`.

## 0.75.2

Owner, 2026-10-15: "work with [the Mac session] to finish the Mac version of the Dispatch-Guard plugin, so this project runs
on Windows or Mac, detects the operating system, installs and finishes the settings". Split between a Windows
(WIN) and a macOS (MAC) session; the exchange is in `Memory/cowork/`. MAC installed and uninstalled for real on
macOS from GitHub 0.75.1, following README "Install A", and found the following.

- **A fresh install's statusline had no `refreshInterval` (both platforms).** `install.py --all` checked
  refreshInterval BEFORE writing the statusline, found no command and added nothing; numbers then moved only on
  interactive turns until a second run. It is now set in the same step that writes the line. ⚠ Fresh installs
  only; a machine already installed is repaired by 0.75.3.
- **After uninstall and reinstall, the statusline and the VS Code task were no longer maintained.**
  `--all --uninstall` wrote `auto_statusline` and `auto_vscode_task` false into `config.json` while printing
  `none is created`, and no later `install.py --all` turned them back. The uninstall now marks them in
  `dispatch._switched_off_by_uninstall`; the next install turns on exactly those (a false you set yourself is
  left alone) and deletes `config.json` when nothing else is in it. ⚠ An uninstall from 0.75.1 or earlier left
  no mark: delete those falses by hand.
- A stale warning is gone ("a marketplace install, so that path carries the VERSION ... fails SILENTLY" when run
  from `cache/`): the line written names the version-free launcher.
- **`Tools/clean-dispatch-guard.ps1` works on macOS.** Project `.claude` / `.vscode` folders are matched by name
  (the `*\.claude` pattern never matched a `/` path); the hook's fallback log is looked for in `GetTempPath()`
  (macOS has no `$env:TEMP`); the 0.75 launchd resume jobs are listed and booted out, a running one kept. New
  check `Tools/Debug/test_clean.py` (`cleaner` in `test_all`); on Windows it stops at the plan and `no`, since
  the confirm step touches the real Task Scheduler.
- **`Tools/ShowClaudeCodePricing.ps1` works on macOS.** Config root from `$HOME`, `/` paths, and python found
  the way `hooks/run.sh` does (python3, python, py, each RUN before it is trusted).
- README: the VS Code user settings path on Windows / macOS / Linux; `watch-folder.ps1` needs PowerShell 7; what
  `claude plugin install`'s `1 userConfig option not yet set` is; installing with VS Code already open; uninstall
  step 1 corrected to the user-level `tasks.json`, run once; "what it will not delete" gains the launcher and the
  old version folders; `claude plugin uninstall` deletes the plugin options you set. cowork skill: `SendMessage`
  crosses machines both ways over Remote Control and wakes an idle session too (one measurement each).
- Verified: macOS `test_all` 23/23, Windows `test_all` 23/23; on Windows every `install.py` `--check` combination
  ran against the machine's real config with identical file hashes before and after. ⚠ No real (non `--check`)
  uninstall on Windows: it calls `resume.py --cancel`, which clears every session's resume in the state
  directory, and that machine had an alarm waiting.

## 0.75.1

Owner, 2026-10-15: run `test_all` on the Windows development machine after 0.74.2-0.75.0, and publish.

- Windows `test_all` was 21/22: the one failure was 0.75.0's new `test_resume_launchd`, which simulates
  macOS on Windows; the simulated launchd path calls `os.getuid()`, which Windows' Python does not have. In
  real use Windows only takes the `schtasks` path and never reaches that line - the test was broken, not the
  feature.
- Fixed in the test only: without `os.getuid` it uses a fixed `gui/501` (the fake launchctl ignores it).
  `resume.py` unchanged, macOS behaviour unchanged. Windows 22/22 after the fix.

## 0.75.0

Owner, 2026-10-14: fix the two Mac problems too, keeping one code base that supports Windows and Mac.

- **The macOS resume alarm is a launchd job now (it used `at`, which never ran on a Mac).**
  `com.apple.atrun` is not loaded by default, so `at` jobs never run (measured 2026-10-14).
  `scheduler_kind()` decides at run time: Windows `schtasks` (unchanged), macOS launchd, other POSIX
  `at` (unchanged).
- **One per-user launchd job per registration**, labelled
  `com.dispatch-guard.resume.<dir>.<session>.<fire epoch>.<nonce>`; the plist lives in the state
  folder's `resume/launchd/`, **not `~/Library/LaunchAgents`**, where every arm raises a "Background
  item added" notification (the owner's choice). The price: a logout or reboot drops an alarm that has
  not fired, and the next session says so. No sudo.
- **Rules the measurements forced**: a job booted out while it runs is killed on the spot (its own
  process included), so nothing ever unloads a job `launchctl list` shows running; launchd refuses a
  repeated label with the same rc as a missing file, so labels carry a nonce; a fired job stays loaded
  and would fire again next year, so a fire its record does not name exits at once (`RUN-STALE`) and
  session start sweeps spent jobs by prefix (never one still due); the record names the label before it
  is registered.
- **`--cancel`** on a Mac also unloads this directory's jobs that are not running (uninstall leaves
  nothing); `--session` narrows that to the session. `--status` reads launchd's own answer;
  `install.py --status` lists the Mac's jobs.
- **ADR** `Memory/tasks/20261014-225156-mac-resume-and-tests/ADR.md`: round 1 REJECT (register-before-
  record race, colliding labels), round 2 after the fix ACCEPT WITH NON-BLOCKING FINDINGS.
- **Tests**: new `test_resume_launchd.py` (fake launchctl, 10 cases, all 7 mutants killed); test_all's
  "no tasks left" asks launchd on a Mac. test_all on macOS 22/22 (17/20 before). Not re-run on Windows.
- **End to end (real launchd, throwaway state folder)**: the alarm fired on time, read the keychain and
  fetched usage inside the job, re-registered a new job from inside the job at STOP (rc 0), cancelled
  itself from inside without being killed, and `--cancel` left nothing loaded.
- `.gitignore` gains `.DS_Store`, `Thumbs.db`, `desktop.ini`.

## 0.74.2

Owner, 2026-10-14: make the plugin support both Windows and Mac, and detect which on its own - on a Mac
the Claude Usage Watcher had never shown a number.

- **Cause:** `usage.py` read only `~/.claude/.credentials.json` and `$ANTHROPIC_TOKEN`. Claude Code keeps
  its credentials in that file on Windows; on macOS the file does not exist and they live in the keychain
  item `Claude Code-credentials`. Every fetch on a Mac was `no OAuth token`.
- **Fix:** a new `_read_credentials()` decides from what exists: the file first (Windows and Linux
  unchanged); when it gives nothing and this is macOS, the keychain via `security find-generic-password`.
  Read only, never written or refreshed; `$ANTHROPIC_TOKEN` still wins. Both readers - the token and the
  org id (`_account_ids`) - use it. Measured 2026-10-14: the login user reads the item with no prompt, and
  it holds the same JSON as the file; with the fix a Mac fetched real usage.
- **Tests:** `usage.py --selftest` covers each platform x file present or not x keychain refusing or
  answering garbage x `$ANTHROPIC_TOKEN`, against a fake `security` - the real keychain is never touched.
  Mutation check: removing the macOS branch fails it.
- **`.gitattributes`:** `* text=auto` (line endings decided by the repository, whatever a machine's
  `core.autocrlf` says), CRLF for `*.bat`, `*.png`/`*.exe` binary, and two `.cmd` files stored as CRLF
  normalised. Verified by cloning three ways - Windows autocrlf=true, autocrlf=false, macOS - each with a
  clean `git status`.
- ⚠ **`test_all` on a Mac is 13/20, and was 13/20 with the same seven failing before this change** - those
  seven do not pass on macOS at all, independent of this release.

## 0.74.1

Owner, 2026-10-12: please fix it - found during 0.74.0: running the test suite called the usage API with
the owner's real credentials.

- **Cause:** five `test_net_zone` cases run the real gate in-process, and the gate forks a detached
  `usage.py --fetch-now` when the cache is stale - a fresh process no stub reaches. Measured: three real
  calls per run, one answered by a real HTTP 429.
- **Fix:** `test_net_zone` stubs `dispatch_gate.keep_clock_running` first, as `test_guards` already did.
- **Kept from coming back:** a new `test_all` post-run check, "no real fetch": the gate writes `clock.spawn`
  just before every fork, so any such file under the scratch tree after a full run fails the check and names
  the case. With only the check added it failed and named the five folders; after the fix it passes (21/21).

## 0.74.0

Owner, 2026-10-12: before waking a session, really call the API once for the usage.

- **When the resume alarm fires, it calls the usage API once before deciding whether to wake**
  (`resume.py` `do_run`). It used to read only the `token_usage.json` cache, and a file fetched shortly
  before a reset is fresh by age and stale by content, so the decision rested on "the reset time has
  passed" arithmetic. It now uses `usage.ensure_fresh(sdir, cfg, force=True)`: `force` skips only the
  "cache is fresh, spend no call" check; `_claim_attempt`, the pile-on guard and post-failure backoff,
  still applies, so this cannot run into the rate limit on its own.
- **A failure falls back to the cache, and says so:** the log writes `RUN-FETCHED`,
  `RUN-FETCH-FAILED <reason>` or `RUN-FETCH-SKIPPED` (another process is fetching or backing off). A live
  reading that still says STOP defers and retries as before, without waking.
- Tests: a new `test_net_zone` case - the cache says the window reset, the live reading says 99% until a
  reset three hours out → defer, no wake; the API fails → the cache decides, the reason is logged; a
  mutation check (without the call, the window is woken into a STOP). The whole file stubs `usage.fetch`
  first, so no test ever touches the real network.

## 0.73.1

When 0.73.0 shipped, the observed migration was still waiting for the owner's ruling on a real push; what
followed is now in the skill.

- The owner answered "b" on 2026-10-12: the new machine wrote a move note in the repository's own format,
  screened it, committed and pushed for real; the old machine re-measured and closed unconditionally, and the new
  machine archived the project folder. `cross-machine.md` 1.10 said the archive step had not been exercised; it now
  gives the measured procedure: move only after both sides posted CLOSED, check for links first, hash every file
  after, the old path gone, the archived board still carrying its `append-only` heading, re-measured by the other
  side, nothing deleted from `archive/` without the owner. `owner-and-reporting.md` 2.16 gains the outcome: the
  owner chose the commit the project wanted anyway, its push closed the gap, and only then did both sides close.
- The observation log runs to E32 and is closed (task folder
  `Memory/tasks/20261011-161039-observe-workstation-migration/`).

## 0.73.0

Owner, 2026-10-11: watch the local Migration-New session migrate a project with the old machine, record
the cautions for migrating a repository and how the cross-machine cooperation went - the problems they hit
and the methods they settled on - and update this project's cowork skill.

One real two-machine project migration was observed (one session on each machine, coordinating through a
shared folder) from opening the project to the completed transfer, logged entry by entry in the task folder's
`OBSERVATIONS.md` (about 70 entries), then written up as generic rules (no project, machine or account named).

- **`cross-machine.md`, the channel:** re-measure the account you are on the channel at every session start
  (it can change silently, leaving every older file unwritable with no error); the local and network paths to
  one share have different permissions; the append command compares the length you read; a same-machine
  `notify_when_idle` on an already-idle peer fires at once (re-subscribing loops); a delayed step must be armed
  as a background job; a vanished share reads as "no change" and a closed session is invisible to the watcher;
  new 1.9 (after a rename or re-point, confirm the channel by its content before writing) and 1.10 (one channel
  reused for many jobs).
- **`cross-machine.md`, migrating a repository (new 3.9-3.15):** what a clone does not carry (notes, hooks,
  `info/exclude`, required empty directories) and putting in the repository what can go there (three classes);
  two `.gitignore` traps and line endings; remote access measured before any key is generated (forge keys are
  per account, `[host]:port`, the Windows administrators key file, quoting through ssh); acceptance = every
  remote operation of the source exercised from the destination; the other side verifies, the acting side
  rehearses on its own machine; agent memory moves to a new folder name; a hash at every hop, careful deletion
  of the staging copy, a credential found on the way traced before acting; transport encryption proved per
  session.
- **`cross-machine.md`, instruments:** a sweep that finds its own report (three times in one afternoon), a
  write test that creates the thing it tests, an untested redaction that printed the secret, a byte offset read
  as characters; the PowerShell single-item pipeline `[0]` trap.
- **`owner-and-reporting.md`:** a decision request starts from the owner's goal, says which items need no
  decision, why each real one is theirs, the end state of each option, and a one-word reply (the same question
  sent five times over three hours went unanswered; rewritten, it was settled in a minute); the one exception
  for acting on a relayed ruling, with its conditions (1.3 (b) changed in the same edit); new 2.15 (withdraw an
  overtaken request) and 2.16 (the owner's definition of done is not the agents' to waive).
- **`coordination.md` 3.19** (crossed entries: say so, post the delta) and **`verification.md`** (a gate
  written as "about" refuses nothing).
- **SKILL.md:** rule 13 gains "prove it again at every session start"; eight failure-shape rows (49 in all;
  the zh-TW copy in sync). README's "31 rows" was long stale and now says 49.
- **Review:** an adversarial reviewer sub-agent: ACCEPT WITH FIXES; all 11 must-fixes applied (one PowerShell
  claim disproved by execution, two passages that contradicted existing rules, several times and counts the
  record did not support), most of the 17 should-fixes adopted.
  ⚠ For the owner: the user-level PowerShell rule ("no 7, refuse") has no far-host exception; in the
  migration the old side reported the production server (not either workstation - both have PowerShell 7) as
  Windows PowerShell 5.1 with "no pwsh", method not recorded - UNCONFIRMED. The skill currently says "print the
  version, write for it, say so".

## 0.72.2

Owner, 2026-10-11: the tip should also show this session's current name ("this session's name is
now oooo-xx", in English).

- **cowork's `/rename` tip ends with one more sentence:** `This session's name right now is
  <name>.` The name is read from Claude Code's own session registry,
  `<CLAUDE_CONFIG_DIR or ~/.claude>/sessions/<pid>.json`, taking the entry whose `sessionId` is
  this call's (the newest `updatedAt` when one id has several). Only `*.json` is read and only
  four fields are used; the `*.key` files beside them are never opened, and nothing of the file is
  logged.
- **Basis (measured, Claude Code 2.1.296):** on this machine every registry file's `name` matched
  the name ListAgents shows (this session's was `dispatch-guard-09`, four days after `-b6`); a
  renamed session has `nameSource: "user"`, a default one `derived`.
- **Unreadable means it says so:** this is an undocumented internal format, so with no file, a
  changed format or no entry for the session, the tip still shows and ends with
  `This session's current name could not be read.` - never a guess.
- test_guards: a fake registry (this session's current entry, a stale entry for the same id,
  another session, a broken file) shows only the newest entry; no registry shows "could not be
  read"; a mutation check (the lookup removed, the name must disappear).

## 0.72.1

Owner, 2026-10-11: when the cowork skill starts, tell the user they can change the session's
name with `/rename ooooooo-xx` so it is easy to call - with the placeholder written correctly.

- **When cowork is invoked, the `⭐ cowork ACTIVE` line on the screen carries a tip:**
  `/rename <project>-<role>` (letters, digits, hyphens - no spaces), giving the session a name of
  your choosing that peers can message, instead of the default `<project>-<xx>`. Same line; the
  other two skills' lines are unchanged. Only a person can run `/rename`, so the tip is for them.
- **Where the placeholder comes from (measured in this machine's transcripts):** the default name
  is the project folder name lower-cased, non-alphanumerics turned into `-`, plus two hex digits
  (say `dispatch-guard-b6`; a dot in the folder name becomes `-` too), and the last two
  characters changed while sessions slept; `/rename` writes an `agent-name` entry and within 20
  seconds the session's name is the new one; renamed to a name with spaces, it fell back to the
  default `<project>-<xx>`.
- test_guards: cowork's line (both spellings) carries the tip, the other two do not, all on one
  line; the selftest pins the full string.
- **Not measured:** whether a chosen name survives a session resume.

## 0.72.0

Owner, 2026-10-07 (relayed by aiintroduction-95; the original words were checked in its
transcript): "the plugin's hook is fixed; it checks whether claude-mem is installed — if it is,
name the project; if not, skip" — scope claude-mem memory searches to the current project.

- **New switch `guard_claude_mem_project` (default on).** A claude-mem `search`, or a `timeline`
  that searches by `query`, with no `project` gets the project claude-mem itself recorded for
  this session (its database opened read-only, `mode=ro`, `sdk_sessions` looked up by session
  id), returned as `updatedInput` with **no** permission decision. The database is found by
  claude-mem's own rule: the `CLAUDE_MEM_DATA_DIR` environment variable, the same key in its
  settings file, else `~/.claude-mem`; only that one key is read from the settings file, and the
  file is never logged.
- **Without claude-mem installed, nothing happens:** the rule matches only
  `mcp__plugin_claude-mem_…__search` / `__timeline` (or a server named `claude-mem`), and reads
  nothing unless it matches.
- **Kept and let through:** a `project` the call names is kept; `"*"` is removed so the call is
  not limited to any project — on every claude-mem tool, because `*` is the gate's own form and
  claude-mem would take it as a literal project name and find nothing; an anchored `timeline`
  and a call carrying `projects` get no project filled (the anchor itself is filtered by
  project, so a cross-project anchor would not be found). The
  first time a project is filled the agent is told both forms, once per session and sub-agent.
  Anything uncertain (no database, no row, a reshaped table) is left alone and logged
  `CLAUDE-MEM-PROJECT-UNKNOWN`. PostToolUse compares the input that actually ran and logs
  `CLAUDE-MEM-SCOPE-APPLIED` / `-DROPPED`.
- **The permission prompt, measured unchanged:** three probes (SDK host) — in manual mode an
  `updatedInput` with no decision still raised the permission request, showing the changed
  input; bypassPermissions never asks and the input was changed the same way; `allow` skipped
  manual mode's prompt (a widening, so it is not used). A nested session loading the repository
  copy, on one real claude-mem search: the request showed `"project": "dispatch-guard"` and the
  log read `CLAUDE-MEM-SCOPED` then
  `CLAUDE-MEM-SCOPE-APPLIED expected='dispatch-guard' ran='dispatch-guard'`; repeated after the
  refuter's two fixes below, with the same result.
- ADR with two review rounds (round 1 REJECT; its two blockers fixed; round 2 ACCEPT WITH
  NON-BLOCKING). A refuter then attacked the finished diff and found two must-fixes: the `*` the
  agent is taught passed untouched into an anchored `timeline` and `get_observations` (now
  removed on every claude-mem tool); and with no `-wal`/`-shm` beside a WAL database, a
  `mode=ro` open still created both (measured; that case now adds `immutable=1`, which creates
  nothing). A new test_guards case covers the fill, the note once, an empty string, a kept
  project, `*` (anchored, with `projects`, on `get_observations`), no row, other tools, no
  database, APPLIED/DROPPED with the state file removed, the wind-down note in the same object,
  the off switch, no permission decision on any output, and claude-mem's folder identical before
  and after; five mutations are all caught. The record is in
  `Memory/tasks/20261007-081315-claude-mem-search-project-scope/`.
- **Not reached** (`PROTOCOL.md` §4): it depends on claude-mem's internal table; a session
  claude-mem has no row for (about 3% of recent ones on the owner's machine), server mode and
  Bash-run searches stay unscoped; a project name the agent got wrong is kept as given; the
  interactive permission dialog was not measured.

## 0.71.0

Owner, 2026-10-07: after updating, a new session still opens with "⭐ unattended-work ACTIVE", though
it should load on keywords now rather than at the start; and every skill should show
"⭐ {skill name} ACTIVE" when it is invoked.

- **Diagnosis: not the hook.** The dev-workstation session's transcript: it ran a 0.70+ hook, and the
  SessionStart reminder was not emitted (`announce_unattended_work` is off). Both ACTIVE lines since the
  reminder was switched off were printed with **no Skill call at all**. Three things push toward the line
  and nothing measured separates them: the owner's `~/.claude/CLAUDE.md` ("invoke unattended-work before
  any task longer than a few steps"; "if the confirmation line did not print at session start, read
  SKILL.md and follow it"), the skill's own description ("Use at the START of any task that will run
  longer than a few steps"), and a long resumed conversation that had printed it many times.
- **When any of the three skills is invoked, the hook shows `⭐ <skill> ACTIVE — dispatch-guard saw the
  skill invoked`.** Emitted on PostToolUse for `Skill`, after the invocation is recorded; only this
  plugin's three, bare or `dispatch-guard:`-prefixed, never another plugin's skill sharing a bare name. It
  proves the call happened; the line `unattended-work` has the agent print is the agent's claim, and the
  two mean different things. New test_guards case: the three in both spellings get it, others do not,
  the invocation is still recorded, and a mutation (the notice function switched off) makes it vanish.
- **`unattended-work`'s description is keyword-only:** unattended, 無人職守, 無人值守, 無人模式, 自動模式,
  做完再叫我, or the skill named; "at the START of any task longer than a few steps" is gone, and the "use
  it again before a review wave / before stopping" clauses apply once a run has been declared. §19's "no
  ACTIVE line at session start = nothing loaded it; the printed line is the check" now says what each of
  the two ACTIVE lines means (zh-TW copy too). cowork "How to use" item 4 likewise (both languages).
  README: the unattended-work chart's trigger, all three charts' load boxes, and the "invoked vs adopted"
  paragraph; all six re-rendered.
- **Not changed:** the `announce_unattended_work` default stays on ("unset means on" is a recorded
  judgement; the owner's machine has it off). The new description's triggering is unmeasured: on this
  machine the owner's CLAUDE.md loads in nested sessions too, so its effect cannot be isolated until those
  two lines change.

## 0.70.5

Owner, 2026-10-06: fix the items left unfixed — the three "not done" items of the 0.70.4 report.

- **`test_all.py` now checks the README flowcharts** (new `Tools/Debug/test_readme_charts.py`):
  three charts in each half, one per skill; every node has an edge, no id is a reserved word or
  starts with o/x; the red boxes are exactly those whose label names the hook or the gate; each
  zh/en pair has identical nodes, edges and red set. It first plants three defects (an English edge
  dropped, the hook word removed from a red box, a reserved id) and requires each to be reported
  before it judges the real README. It does not render the charts or judge whether a label is true.
- **README no longer states how many checks `test_all.py` runs.** "all eleven checks" was 20; it now
  says "every check (the list is `CHECKS` in that file)" — a count not written cannot go stale.
  `test_all.py`'s own docstring said "seven commands"; fixed the same way.
- **PROTOCOL.md §3 gains two things the gate does that its table did not say:** past the soft
  threshold (PACE, STOP, and both bands relaxed near the reset) a dispatch without a current
  HANDOFF.md is refused (`require_handoff_past_soft`); and in the NET zone (a STOP relaxed to GO near
  the reset) the session keeps working but dispatch is refused. Both are red boxes in the README
  charts, and now both have a §3 row behind them.

## 0.70.4

- **The diagrams' red boxes follow one checkable rule.** 0.70.3, acting on the review, coloured red
  some boxes the hook checks only in part — "each prompt stands alone", for instance, where the hook
  only notes a read-only type told to create a file and the rest is the agent's own discipline — so
  red overclaimed. Now a red box always contains a sentence naming the hook or the gate, and that
  sentence is what the hook refuses, notes or carries out; the rest of the box, and every white box,
  is the skill's practice. The red set is derived from the labels, and the pair-parity script checks
  the rule independently (it was seen to fail before the change). Legends rewritten to match. All six
  re-rendered.

## 0.70.3

Owner, 2026-10-06: add a flowchart of how each skill works to its section in README.md, using
mermaid.

- **Each of the three skills has a mermaid flowchart in README, in both language halves.**
  `dispatch-protocol`'s follows the "one live copy of the rules" paragraph; `unattended-work`'s and
  `cowork`'s follow their sections' opening paragraphs. Red boxes are steps the hook checks (a
  refusal, a note or an automatic action); the rest is kept by the agent. Labels point back at the
  skill by section number (§N, rule N) instead of restating rules. Docs only; no behaviour changed.
- Verified: all six parse and render with mermaid 11.17.2, beside a deliberately broken block that
  must error; each zh/en pair has identical nodes, edges and red set, checked by a script that was
  itself mutation-checked. A sub-agent checked every box against SKILL.md and PROTOCOL.md §3: 0
  wrong, 1 overstated, 9 misleading, 7 omissions, all fixed (the weightiest: the net zone does not
  end the turn, it only refuses dispatch). Node ids are semantic names, per the mermaid skill.
  Record: `Memory/tasks/20261006-133755-readme-skill-diagrams/`.

## 0.70.2

- **The gate's default `unattended_words` gain 無人模式 and 自動模式**, the two words the owner added
  to the `unattended-work` skill's trigger list in 3c0f0bb. The two lists must agree: a prompt that
  loads the skill but writes no declaration marker would still get the over-price dialog. The
  test_guards frontmatter check keeps the gate's list a subset of the skill's; two selftest lines added.

## 0.70.1

Owner, 2026-10-06: switch off the SessionStart "load unattended-work" reminder.

- **`announce_unattended_work` now governs the SessionStart reminder only.** Until 0.70.0 setting
  it false also silenced the first-dispatch nag (`guard_unattended_first`) and removed the skill
  from `require_unattended_work` — "no reminder" was read as "I do not want this skill". Since 0.70
  the owner's trigger words say when the skill is wanted, so switching the reminder off must not
  switch the words off too: a declared run is still asked to load the skill before its first
  dispatch, and the hard gate still applies. The two test_guards cases that asserted the old
  coupling now assert the opposite. The option was set to false on the owner's machine with
  `claude plugin configure --values-stdin`.

## 0.70.0

Owner, 2026-10-06: can the price-ceiling refusal become "stop and ask the user"? → agreed, with
"an unattended run must keep going, never stall", and "if I named the model, let it through" →
mid-run: "stop forcing every session to load unattended-work before its first dispatch; use the
trigger words instead". ADR, probes and two review rounds:
`Memory/tasks/20261006-105702-over-price-ask/`.

- **A dispatch above `max_model_price` is asked about when a person can answer, refused when nobody
  can, and let through on the owner's written approval.** New key `over_price` (default `auto`): the
  hook answers `permissionDecision: "ask"`, emitted at the END of the check chain (every other check
  runs first; the protocol block rides along in `updatedInput`), only when a person can answer - the
  session is not headless and the owner did not declare the run unattended; otherwise refused as
  before. `ask` ignores the declaration; `deny` is the pre-0.70 behaviour. A model the gate cannot
  price is refused, never asked about. Measured (`PROBES.md`, Claude Code 2.1.278, eleven nested
  runs): a hook's ask is DENIED by the harness wherever nobody can answer (print mode, any permission
  mode, inside sub-agents) and never becomes an allow by itself; where a host can answer it prompts
  with the reason, **in bypassPermissions too**; the approved call runs with the updated input. The
  interactive dialog itself is unmeasured (nothing here can click): the first real use is the test
  (ADR R1).
- **"Nobody is watching" is the owner's own words, not whether a skill was loaded.** A prompt
  containing 無人職守 / 無人值守 / 做完再叫我 / `unattended` (whole word; `unattended-work` and
  `unattended.py` do not count) writes
  the session marker `unattended-declared` (log `UNATTENDED-DECLARED word=…`) and that prompt's hook
  output asks the model for `unattended-work`. Key `unattended_words`. Round 1's blocking finding: the
  gate's own first-dispatch nag had loaded that skill in 25 of the 26 sessions that dispatched here in
  14 days, so "loaded" could not mean "absent".
- **`guard_unattended_first` fires only in a run the owner declared** (owner's mid-run instruction).
  An undeclared session is neither refused nor nagged (`CMD-ALLOW(guard_unattended_first no
  declaration)`). `require_unattended_work` (the opt-in hard gate) and the SessionStart reminder are
  unchanged.
- **`MODEL-APPROVED`:** an approval file in the task folder, the same shape as `PARALLEL-APPROVED`
  (this session, `approval_ttl_min`, that folder, one `MODEL-APPROVAL-USED … says=…` line per use).
  Forms `model fable` / `MODEL=fable` / `模型 fable`; the name is priced first and becomes the
  ceiling, so an approved fable also covers the opus the agent falls back to; a name that does not
  price (`mythos`, a typo) is logged `MODEL-APPROVAL-UNKNOWN` and ignored, never a pass for every
  model (round 2's blocking finding). It cannot be pre-staged for a fresh headless run (it must be
  newer than the session).
- **Slots:** a denied, interrupted or auto-denied ask fires no Post event (measured, P7), so its slot
  is marked `asked` and released by the next parent-level dispatch (no `agent_id` in the payload)
  after a 10-second window (`RELEASE(ask unresolved) id=… age=…s`); a second dispatch of the same
  message, inside the window, is refused as always. PostToolUse now logs `RELEASE-MISS(returned, no
  slot held) id=…` when no slot is found - the evidence that the window was wrong (ADR R2).
- Docs: PROTOCOL.md §2/§3/§4, README, the dispatch-protocol skill (both languages),
  config.example.json, rule 7 of the injected block, the opening model line. Tests: five new groups in
  the gate selftest; `case_model_price_limit` now travels the whole chain (ask / declared → deny / ask
  ignores the declaration / deny / mutation: remove the marker and the ask returns / headless → deny /
  approval → allow, $15 still asked, typo ignored); `case_unattended_first` declares first;
  test_slot_lifecycle drives ask → sibling refused → released → allowed through the real hook process.
- Review: two ADR rounds (round 1 REJECT: the skill-loaded signal; round 2 REJECT: an unpriceable
  approval failed open, and the preamble's stated basis was wrong), both blockers absorbed; the diff
  then went to a refuter, which measured a fail-open: a cp950 / UTF-16 approval file raised
  `UnicodeDecodeError`, the hook printed nothing, and the dispatch ran with no protocol block and no
  slot — now caught, logged `MODEL-APPROVAL-UNREADABLE`, treated as absent (the same read in
  `PARALLEL-APPROVED` fixed alongside); also `unattended.py` had declared, one test was vacuous, and
  the log lines are now `ASK-ELIGIBLE` / `ASK-EMITTED`.

## 0.69.4

Owner, 2026-10-06: audit the shipped skills and prompts for duplication, contradiction and unclear
wording; then fix, after a Fable 5.1 sub-agent re-checks each finding.

- **Text only; no behaviour changed.** The audit found six sentences older than the code they describe.
  A Fable 5.1 sub-agent tried to refute each against the code and confirmed all six, with two corrections
  (`require_handoff_past_soft` dates from 0.35.0, not 0.68.0; uninstall's `Task only` needs three
  commands); the fix was then sent to a second sub-agent to refute
  (`Memory/tasks/20261006-092201-stale-skill-text/`).
- **`dispatch-protocol`: HANDOFF.md is required from PACE onward, not written at STOP.** "Handing over,
  writing HANDOFF.md and arming a resume are triggered by STOP and nothing else" predated 0.35.0, since
  when the gate refuses a dispatch at PACE/STOP (relaxed bands since 0.68.0) without a current
  HANDOFF.md. The PACE definition now says what the hook's `no new batch` means by batch (a new wave or
  heavy block, sequential ones included), what "in flight" means (a sub-task already running, or the
  rest of a wave on disk before the PACE line appeared), and that the alarm the gate arms by itself at a
  PACE turn end is not a hand-over. Refusal 6's "see the table above" now says "the model section" (the
  table went long ago). The zh-TW copy carries the same sentences.
- **`PROTOCOL.md`:** the HANDOFF.md row no longer says a resume is a fresh `claude -p` with a new id
  (since 0.69.0 the alarm wakes the window that armed it; only `resume_headless: 1` with no window is
  the fresh run); the price-drift gap row no longer cites a "four rows against `model_price()`" check
  that no longer exists (it is `case_skill_price_table`: no price literal in the skill).
- **`/dispatch-guard:install` and `/dispatch-guard:uninstall`:** no longer say `.vscode/tasks.json` is
  written into the project - `--all` writes VS Code's user-level `tasks.json` (README already said so).
  Uninstall's `Task only` ran only `--vscode-task --remove`, which removes a legacy per-project copy and
  leaves the user-level task, and with `auto_vscode_task` still on the hook writes it back next session;
  it is now three commands: `--disable-auto-task`, `--vscode-user-task --remove`, `--vscode-task
  --remove`. `install.py`'s docstring, usage text and `--uninstall` output say the same.
- **`hooks/unattended.py`:** the on-screen line now says "a line containing `unattended-work ACTIVE`" -
  the skill's line begins with ⭐, so "beginning" was false. `hooks/resume.py`'s handoff warning says a
  headless resume is the one that wakes a new session.
- **Not done:** the audit's sections 2 and 3 (cross-file duplication, concision, the zh-TW copies lagging
  the English as a whole) are untouched, pending the owner's decision.

## 0.69.3

Owner, 2026-10-06: cowork must load even with one session in sight, because the collaboration may be with
another workstation, not several sessions of one project on one machine - so when the user calls for it,
bring it in.

- **`cowork` description states the reason:** "even with one session in sight" now carries "(the other
  party may be on another workstation, out of view)" - a rule without its reason invites a model to decide
  "it is only me here" and skip it. To stay within 1024 characters the closing "Two of its rules are
  enforced by the dispatch-guard hook." was dropped (the skill's *What the hook enforces* section says it).
  1008 characters. README updated in both languages.

## 0.69.2

Owner, 2026-10-06: add words that make a session load `cowork` by itself - cowork, Teamwork, Cooperate,
Collaborate, 分工合作 - and `unattended-work` - 無人職守, unattended, 做完再叫我.

- **`cowork` description: trigger words.** Load it whenever the request says cowork, teamwork, cooperate,
  collaborate or 分工合作 (any case or form), even with one session in sight. "The trigger is the SITUATION,
  never the wording" became "beyond those words, the situation, not the wording" - the two would otherwise
  contradict each other.
- **`unattended-work` description: trigger words.** unattended, 無人職守, 無人值守 (the common spelling,
  added alongside), 做完再叫我.
- README "When to load it" updated in both languages. Description lengths: cowork 1005 characters (limit
  1024), unattended-work 483; the frontmatter check passes.

## 0.69.1

Owner, 2026-10-05, watching a live two-machine migration: both sessions wrote to each other in
subfolders of the shared channel, and neither saw the other.

- **`watch-folder.ps1` watches the whole tree.** Through 0.69.0 it listed only the top folder, while
  the skill's own layout puts check-ins in `checkin/`, so it could never see one. Measured: one side
  built its channel in a subfolder and watched only that; the other built it at the share root and
  watched only the root; each answered within minutes and neither saw the other for twelve; one told
  the owner the other "has not replied". Any `.claude` folder is skipped (a session started in the
  channel logs there on every tool call); an `-Ignore` entry is now a relative path or a folder,
  case-insensitive, `/` or `\` (a bare root file name works as before); the first output line names
  the version, "(whole tree)" and the file count; enumeration errors are printed, not silenced.
- **cowork, finding the channel:** look for a board (whole tree) before creating one; create at the
  root and watch the root; two boards = the one nearer the root wins, and the other side retracts its
  signposts too (`cross-machine.md` 1.3, `coordination.md` 3.9). "Read the board" now says list the
  whole channel folder recursively (1.1, 1.5, `coordination.md` 3.14). The destination agent starts
  in a neutral folder, not in the channel (2.3c - this line used to recommend the channel). New failure
  shape: *Split channel*.
- **A current check-in is left alone.** With `checkin/` now watched, "rewrite your check-in after
  every wake" made every rewrite wake every peer, whose rewrite woke you back. `coordination.md` 2.8,
  rule 2, the hook's wake nudge and the alarm's wake prompt now say: check it, rewrite only when a field
  changed. ⚠ This narrows ADR 20261001-085000 D8 without an ADR review - recorded there as Addendum B.
- **The watcher, after an executing refuter.** A drive-root folder (`W:\`) was trimmed to `W:` - the
  CURRENT directory on W: - so it silently watched the wrong place (regression of the first draft; now
  `GetRelativePath`, no trimming); a subfolder that failed to list in one poll was reported as its files
  being deleted (now dropped for that poll only - skipping the whole poll was measured to miss real
  changes); CJK names came out as mojibake (UTF-8 output); `./x`, `.\x`, `x//y` and an absolute entry under
  the folder were printed as ignored but matched nothing (normalised); a root that cannot be listed ran
  blind for 55 minutes (now exit 2; an EMPTY root still starts).
- **cowork, from the rest of the job's errors** (24 catalogued; owner: "整理過程中發生的錯誤"): stamps
  built by the append command, because a promise to read the clock failed twice (1.7); a key that arrives
  inherits its folder's grants (2.1); "cannot read" is not "needs elevation" when you own the object (2.5);
  a disabled scheduled task still shows a next run time (3.4); classify every entry, never a `head -60`
  sample, and a size is not a class (3.5); every spelling of an old path, a bracket expression, a re-scan of
  late additions (3.6); new 3.8 *before the source is deleted* - re-audit it whole, look outside it, check it
  is not a junction; new 4.5 *a believable number from a tool used slightly wrong* - the control runs
  through the same invocation; an observer's own instruments lie too (`coordination.md` 3.18); never
  snapshot an append-only board into a committed tree. New failure shapes: *Separate control*, *Sampled
  verdict*, *Delete through a link*.
- Tests: new `Tools/Debug/test_watch_folder.py` (in `test_all`) runs the watcher with `-Folder` ending in a
  separator - `.claude`, own files ignored as `./OWN.md` and with another case and a backslash, and an
  ignored folder written in another case must not wake it; a HIDDEN file two folders deep must, by name.
  Eight mutations, all killed; the refuter's drive-root, UNC, prefix, denied-folder, denied-root and
  empty-root cases re-run against the final script.

## 0.69.0

The owner, 2026-10-01: "I want alarm B to wake the session that stopped because of the usage window - when it was not
working unattended - so it carries on with its task", and "I do not want sessions running in the background". ADR:
`Memory/tasks/20261001-110000-wake-stopped-sessions/ADR.md`.

- **The OS alarm wakes the window that armed it and does not work in the background.** Arming records the session's
  local messaging address (`CLAUDE_CODE_MESSAGING_SOCKET`, only when the environment IS the session being armed). When
  the alarm fires, a `claude -p` that has **no tool but SendMessage** sends that window the check-first wake message -
  it wakes in its own conversation and its prompt hook cancels the alarm. Measured first: from the real Task Scheduler
  (no session variables at all), by address, an idle window wakes; a dead address answers "No running session has
  registered an inbox".
- **Sent means queued, not acted on.** So nothing is cancelled on the send: the time is recorded and the alarm fires again
  20 minutes later; if the window still has not acted (another permission mode holds the message for your approval),
  no second message - the next session is told. A closed window, or an alarm with no window at all (armed by an older
  version, a headless run or a plain terminal), is also only told, never run in the background. `resume_headless: 1`
  brings back the pre-0.69 headless run for an alarm with no window.
- **Interrupted while unattended:** `unattended-work` gains one rule - an owner message during a run is ADDED to the
  work, not a new task that replaces it: answer it, then carry on with the queue, unless the owner says stop, pause, wait,
  or the message plainly replaces the task.
- Cost: waking the original session re-reads its whole conversation (after a reset wait the cache is gone) - more than a
  headless run reading only the HANDOFF; the owner chose the window.
- **A headless session does not consume your notices.** The relay is headless, and its start used to read out - and so
  delete - the failure notices meant for you; now only an attended session (`CLAUDE_CODE_SESSION_ATTENDED` not 0) reads
  them. Code review B caught a first version that switched the whole gate off by an environment variable (any session
  could set it for a child); replaced, there is no switch.
- Tests: one new `test_net_zone` case (sent, not acted on, closed window, no reply, no window, a headless session, the arm
  records only its own address, the relay's data framing, a headless session leaves the notices); 20 mutations, all
  killed; `test_all` 18/18; one ADR round, two code reviews and a fix review; 7 probes, one from the real Task Scheduler.

## 0.68.0

The owner's four points of 2026-10-01: "shouldn't the alarm wake the session, and the woken session then turn off the
alarms that woke it?"; "a session woken by its alarm should read its handoff or check what is unfinished, and if there
really is nothing, just stop"; "add them" (the three items 0.67 left out); and "a re-woken session - by the alarm or by
the user - does not always check and re-register its session id on the coordination board". ADR:
`Memory/tasks/20261001-085000-wake-the-session-check-then-stop/ADR.md`.

- **The alarm wakes the session itself.** The OS task (route B) can only start a new headless session, and at arming
  the session was almost never asked for route A: the tool-path and HANDOFF-write arms said nothing, the turn-end arm
  reached only the person. Every arm text the model reads (the STOP / NET / relaxed-PACE notes, the ARMED line, the STOP
  dispatch refusal, a hand-run `--arm`) now asks it to schedule a one-shot CronCreate wake with **the exact cron** -
  after the reset and before the OS task (reset + 1 min by default, whole minutes so its :00 second is after the reset; moved off :00 / :30, where CronCreate fires up to 90 s
  early; day and month pinned, so a 7d reset is not read as today) - and the wake prompt. When it fires (a prompt at GO)
  the gate cancels this session's OS task; alarms are, as since 0.60, one per session. The HANDOFF-write arm is now told
  to the model and the screen on that same PostToolUse, composed into its one print (no early return).
- **A woken run checks first and stops when nothing is left.** The route-A wake prompt and both headless prompts now
  check THIS task first: the HANDOFF's Next step against the commits since arming that touch the task folder or the files
  it names, and that folder's RESULT.md / progress.md; if nothing is left (or the HANDOFF says the rest waits on the
  owner or another session) it writes one line in its Result and stops - no other work, no looking in boards or pending
  lists. The 07:03 headless run of 2026-10-01 found nothing to do and then spent 8 minutes on checks it picked itself and
  edited a README.
- **A woken session checks in first (cowork).** Rule 2 said "rewrite the check-in on every restart", and a wake never
  counted as one; the hook's only cowork enforcement goes quiet once the skill was loaded. Now a wake by its own alarm, a
  prompt after `wake_gap_min` (30) idle minutes, or a resume / `/clear` / compaction - with a live peer in the repository
  or after this session used cowork - gets a line asking it to re-read the board and rewrite its own check-in with this
  session id FIRST (log: `WAKE-CHECKIN-NUDGE`). A reminder, not a refusal (the check-in path is the project's, and the
  first write after a wake is usually the check-in itself). A headless run checks in only when it is going to continue,
  so one that stops does not overwrite the role's check-in with an id about to vanish. Cowork rule 2 (en + zh-TW) and
  `reference/coordination.md` 2.8 now say a wake is a restart.
- **The three items 0.67 left out:** a dispatch at relaxed PACE needs a current HANDOFF.md (the refusal names "a PACE
  relaxed near the reset", not a bare GO); a prompt in the relaxed PACE / NET bands arms too (no acknowledgement line);
  WALL-HIT covers the relaxed-PACE band.
- **Tests no longer rewrite the user's real shim.** The gate's SessionStart statusline repair goes through `install.py`,
  which hard-codes the real state dir and points the shim at the copy that imported it - so every check driving a real
  SessionStart (`test_guards`, `test_net_zone`, `test_slot_lifecycle`) re-pointed `~/.claude/dispatch-guard/run.sh` /
  `run.cmd` at the checkout under test, and the machine's scheduled resumes and statusline ran uncommitted code (measured
  2026-10-01). The gate now repairs the statusline only when its own state dir IS install's; `test_all` gains "real shim
  kept" (bytes AND mtime - another session's start puts the shim back, so bytes alone read clean; the first mutation of
  the guard survived exactly that way). ⚠ With `$CLAUDE_DISPATCH_DIR` set the automatic statusline repair no longer runs
  (install.py never honoured that variable).
- Deliberately not done: the Stop hook still never blocks the turn's end - an alarm armed only there reaches the person,
  not the model, so route A is not requested for it (in PENDING).
- Tests: two new `test_net_zone` cases and two rewritten (a relaxed-PACE dispatch is now refused without a HANDOFF and
  allowed with one; the WALL-HIT markers are now written); 37 new mutations (including those added after the three review rounds) all killed, 0.67's 30
  still all killed on the new code, the shim guard's mutation killed by "real shim kept"; `test_all` 18/18; the ADR and its
  addendum reviewed once each, two code reviews and a fix review.

## 0.67.1

- Narrows 0.67.0's "an alarm aimed at another reset no longer counts": **no re-aim when the combined word is PACE**. That
  cell can only be "one window a relaxed STOP, the other a far PACE", and there `reset_time` names the far PACE's reset (the
  pended N-7 corner) - 0.67.0 moved a net-zone alarm aimed at the 5h reset to a 7d reset days away, where the tool path
  before 0.67.0 kept it. The 0.67.0 bullet's "the net zone too" over-claimed for exactly this cell. Found by the fix review
  (F2); 1 new test and 2 new mutations, both killed; `test_all` 17/17.

## 0.67.0

⛔ **A PACE relaxed near the reset had no alarm.** 2026-10-01: a session wrote its HANDOFF.md at 5h 86%, 23 minutes before
the 07:00 reset. That band was relaxed to GO with `relaxed_stop` false, so nothing armed (and a GO would have cancelled an
alarm that was armed), and the window then jumped from 89% to 95%. Owner's ruling: 「近重置放寬沒問題，但handoff跟鬧鐘還是要
先上。比起重置前就做完停下來不再繼續，萬一撐過了重置、鬧鐘響了，關掉鬧鐘就好。」 ("the near-reset relaxation is fine, but the
handoff and the alarm go on first; if the session survives the reset and the alarm rings, just turn it off"). ADR:
`Memory/tasks/20261001-065500-relaxed-pace-handoff-and-alarm-first/ADR.md`.

- The verdict gains `relaxed_pace`: true when a PACE was relaxed to GO near the reset (only when the combined word is GO).
- In that band the gate arms the session's resume from its OWN HANDOFF.md when the file is written, when the turn ends, on
  the first tool call of the window, and on a dispatch - and a GO does **not** cancel it. The first prompt or session start
  at a plain GO after the reset (or an early reopen) cancels it; a session that fired any hook after the reset also stands
  it down when it wakes.
- One note per window (again when the resume state changes) says plainly "this is not a wind-down: keep working, and
  dispatching is allowed", asks only that HANDOFF.md be current, and carries the cancel command for **this session's**
  alarm. No glyph and no capital imperatives (the 2026-09-17 and 0.63.2 lessons); sub-agents do not get it; it has its own
  marker, so a flicker between PACE and relaxed PACE does not re-print either note.
- The resume's target reset uses the relaxed window only when the word is GO; both windows relaxed PACE -> the 5h. No
  combination that had a value before changes it.
- **An alarm aimed at another reset no longer counts** (found by code review B): armed for the 7d reset at a 7d relaxed
  PACE, then the 5h reaching STOP with a later reset - the tool path and the HANDOFF write no longer skip on "already
  armed" but re-aim it at the 5h reset; otherwise it woke into the 5h STOP and retried until it gave up. The net zone too.
- The ARMED line no longer says a bare "(GO)" but "GO, a PACE relaxed near the reset"; the gate log's `AUTO-ARM` line gains
  `band=relaxed-pace` / `band=net`, so the ADR's reconsideration criterion can be counted.
- Deliberately not done: no handoff precondition on a dispatch at relaxed PACE (no new refusal), no arm on the prompt path's
  GO branch, WALL-HIT not extended to this band.
- The cost (accepted by the owner): a session that finishes before the reset and leaves keeps an alarm that runs once,
  headless, after the reset - one per session with a fresh HANDOFF, account-wide. The cancel command in the note is for that.
- Tests: three new `test_net_zone` cases (including a real hook subprocess proving a relaxed-PACE dispatch is still
  allowed); 28 mutations, all killed; `test_all` 17/17; two code reviews (one found the relaxed-PACE attempt using up the
  net zone's arm in the same window, the other the wrong-reset regression above - both fixed).

## 0.66.1

- The WALL-HIT notice now reaches only sessions that **worked in the net zone of that window**. 0.66.0 told every session
  that prompted within 6 hours - idle ones, ones started after the reset, headless resumes - so the same line appeared in
  every window the owner opened. A session calling tools in the net zone now leaves a marker, and only marked sessions are
  told. 2 new mutations, both killed; `test_all` 17/17.

## 0.66.0

⛔ **An alarm armed near a reset cancelled itself, and an unattended session was never armed at all.** 2026-09-29
14:00-14:10: the relaxation said "it lasts to the 14:10 reset" at 91, 92 and 94%; the meter read 100% at 14:07:12 and three of
the four sessions in the net zone were refused by the provider. Only the attended one, whose turn ended normally, had a
resume - and the old stand-down rule would have cancelled even that. Field study and ADR: `Memory/tasks/20260929-141033-*`,
`Memory/tasks/20260929-152000-*` (ADR v3, owner ruling "the reduced version only").

- **A resume stands down only if the session that armed it was active AFTER the reset** (replaces 0.60's "active in the last
  30 minutes"). The old rule made every alarm armed within ~27 minutes of a reset stand itself down: a turn the cap cuts
  fires no Stop hook and leaves a fresh heartbeat on a session that has stopped. `--at` alarms use the ORIGINAL fire time
  (retries do not move it); a record from before 0.66 has no threshold and runs; no session id never falls back to the
  machine-wide heartbeat. Cost: a live session whose turn spans the reset may get a headless run as well.
- **Unattended sessions get armed too**: the first time a session is told STOP or NET on the tool path, the gate arms its
  resume from its OWN HANDOFF.md (once per window), and a HANDOFF.md written in either state is armed the moment it lands.
  Before, arming happened only on a dispatch, a prompt at PACE/STOP, or a turn's end - none of which a "keep working"
  session reaches.
- **Truthful notes**: the three hard-coded "a resume is armed" are gone; the note states this session's real state ("your
  resume is armed for HH:MM" / "⛔ you have NO resume - write HANDOFF.md now").
- **5h relaxation ceiling 95 → 92** (owner decision): the net zone is 90-91%; on the day it would have said STOP at 14:02:34.
- **WALL-HIT** (the ADR 20260916 clause that was never implemented): a relaxed window that hit the cap before its reset is
  found from the usage history after the reset, logged as `WALL-HIT`, and told once to each session at its next prompt - a
  turn the cap cuts just ends quietly, and two of the three cut sessions did not know.
- **The NET note is one line of facts, printed once per window** (reset clock, minutes left, no new sub-agent until then,
  the resume state; once more inside the last 15 minutes, with one HANDOFF refresh only if it is over 10 minutes old).
  Replaces the 10-minute re-fire - all four sessions interviewed called it noise.
- Deliberately not done (owner ruling): a per-session STOP gate, subscribing to `StopFailure` / raising the version floor,
  redefining a "fresh HANDOFF", changing `reset_time`.
- Tests: new `test_net_zone` (incl. the net-zone dispatch refusal through the real hook process); `test_all` 17/17; 17 mutations, all killed; two code reviews (one caught the net-zone refusal crashing - and therefore allowing - the dispatch, the other a sub-agent arming its parent's resume; both fixed).

## 0.65.4

Finishing 0.65.3: the review pointed out that the work order asked for the SESSION-START message to show a resume that
never ran, and that half was missing; and a resume was measured opening a window.

- **An alarm that never woke is read out**: at session start, a record whose time passed more than 10 minutes ago with
  no wake from `resume.py` (do_run records `woke_at` first thing, so a run lasting hours is not mistaken for one that
  never started) gets a failure marker this session reads out - once per alarm time. It covers what the arm-time check
  cannot see: a PATH changed later, a machine asleep, a logoff, an old POSIX alarm. It asks the scheduler nothing, so it
  works on POSIX too.
- **The session that armed hears of a failed arm on its next prompt**: UserPromptSubmit reads THIS session's own
  failure marker (others' are left for their own). The auto-arm message said "ARMED" before the detached arm found it
  could not start, and that session used to learn otherwise only when a new session opened.
- **No console window any more**: measured 2026-09-28, an "Interactive only" task running a console program opens a
  `cmd.EXE` window on the user's desktop for the whole resume, and closing it kills the resume. It now runs under
  `conhost.exe --headless` (measured: the program runs, no window, build 20348); arming probes that form first and
  falls back to the plain line, also when the longer `/TR` is refused. The probe now reads a marker FILE written by
  `--launch-check` (headless conhost wraps output in terminal codes).
- Arming now **probes before it registers**, so an alarm that cannot start is never registered at all.
- A second review from the angle of OTHER installers' machines (bash or WSL on PATH, only `py.exe`, npm `claude.cmd`, a user name with a space and non-ASCII, a conhost without `--headless`) found every verdict right; fixed from it: `schedule()` uses the caller's state directory, and a malformed failure-marker time can no longer raise in the every-prompt hook.
- Tests: 6 new cases in `test_resume_launch`; 18 mutations, all killed.

## 0.65.3

⛔ **Armed resumes never woke up - on Windows machines with no `bash` on PATH.** Reported 2026-09-28 by sessions in two
projects and re-measured here: on one machine all 8 tasks from 09-22 to 09-28 fired on time and every one ended
`Last Result 0x80070002` (file not found). `resume.py` never started, so nothing was logged and `--status` still said
"armed".

- **Launcher**: the scheduled line began with `bash` (the line meant for on-screen messages). Windows now runs the state
  directory's `run.cmd` (needs only `cmd.exe`); POSIX uses `sh`.
- **A second hole, not in the reports**: since 0.60 the line carried no `--session`, so even a task that started would
  have woken to `RUN-ABORT ... refusing to guess`. It carries it now.
- **Arming runs it once**: the same line with `--launch-check`, under the PATH the scheduler will use (the registry's
  system + user PATH, **not** this terminal's). It must print resume.py's own marker (not merely exit 0) and find
  `claude`. If it cannot, the resume is **not** armed and a failure marker is left for the next session to read out -
  the auto-arm runs detached, so its output is never on screen. Same when the scheduler refuses to register.
- `resume.py --status` adds a `scheduler:` line - Task Scheduler's own last run time and result, with `0x80070002`
  spelled out; a task registered by an older version (`bash ...` or no `--session`) is flagged for re-arming.
- `claude` is resolved with `shutil.which` (an npm `claude.cmd` was not found before; passing the long prompt through a
  `.cmd` is **not measured**).
- The auto-arm message now says it is the backup route and to also schedule a CronCreate wake if the session stays open.
- **Alarms armed before the upgrade**: on Windows, session start re-registers, under the new line, an alarm an older version armed that is still ahead and whose task still exists. POSIX cannot (`at` jobs have no names); such an alarm wakes, finds no `--session` and gives up - it now leaves a failure marker instead of only a log line.
- Tests: new `test_resume_launch` (10 mutations, all killed); `test_slot_lifecycle` uses a fixed low-usage reading - it
  used to read the machine's real usage and, at PACE/STOP, registered real tasks (3 found left over); `test_all` counts
  scheduled tasks before and after and fails if the count grew.
- Known, not fixed (in PENDING): the stand-down can yield to a wake nobody armed (F8; needs a change to an approved ADR).

## 0.65.2

0.65.1 missed one place: `config.example.json` `dispatch._auto_arm_resume` (both the English and the Chinese string)
still said to undo an auto-armed alarm with `resume.py --cancel`, and that the run stands down "when a session is
alive". Now `--cancel --session <id>` (a bare one clears every session's) and "the session that armed it". 0.65.1's
check scanned only `.py`; it now scans every string value in `config.example.json` too, and a mutation proves it.

## 0.65.1

**A session that followed the printed instruction to cancel ITS alarm cancelled every session's.** Happened on
2026-09-25.

- ⛔ **Every cancel instruction aimed at ONE session now reads `resume.py --cancel --session <its id>`**: the gate's
  auto-arm line, the line printed when its own cancel fails, the `--status` `⛔ STALE` advice, and `install.py
  --status`. They used to print a bare `--cancel`, which **clears every session's alarm in the state directory by
  design** (ADR 20260917-132015 D8 - kept as it is).
- A bare `--cancel` now says FIRST that it is clearing N records, every session's, before it does.
- New `--cancel --legacy`: clears only the pre-0.60 record `resume.json`, which has no session id. `--status` always
  named `--cancel` as its repair, but measured, a bare `--cancel` did not clear it; now it does.
- New check `case_cancel_advice_is_scoped_to_one_session`: behaviour, the STALE text, and a scan of every string in the
  shipped code that mentions `--cancel`. Four mutations, all killed. The check also no longer writes fake
  `RESUME CANCELLED` lines into the real machine log.
- README / PROTOCOL now match the code: the VS Code extension's `/plugins` panel is a second install route (**not yet
  tested end to end**); a resume stands down only if the session that ARMED it was active within 30 minutes (or the
  handoff says `TAKEN OVER`), not "any session"; the 5-hour STOP is **90%**, not 85%.

## 0.65.0

cowork: what an observer role recorded, entry by entry, during a second cross-machine move (one project from an
old machine to a new one, nine sessions by the end). Two items are **0.64.2's own mistakes**; the rest are new rules;
plus a watcher tool.

- ⛔ **[fixes 0.64.2] The only stable identity is the ROLE the owner assigned.** 0.64.2 said "`[ref]` / session id is
  the only stable key" and named check-in files by session id - wrong: runtime names change within minutes and are
  recycled; the `[ref]` beside a name changes too (one agent claimed with one session id and was later listed under a
  different `[ref]`; the messaging tool's own description says a ref "you did not just read from a listing or an error
  will not resolve"); a resumed session gets a new session id. ⇒ check-in files are `checkin/<role>.md`; runtime name,
  `[ref]` and session id are fields the holder rewrites on every restart; to reach a role: read its check-in file, find
  that name in the live list, send to it (`coordination.md` 2.1/2.8/2.9). Two holders of one role during a handover get
  `S3-old` / `S3-new` until the old one is retired.
- ⛔ **[fixes 0.64.2] No `@` in code names.** `@` is the messaging tool's team syntax (`name@team`): a send to `@MIG` was
  refused before any lookup ("to must be a bare teammate name"), an error shape unlike "not found", which took three
  attempts to tell apart. Code names are plain alphanumerics and are **never used as a send address**.
- ⭐ **Waiting for a peer is not stopping (`cross-machine.md` 1.8, rule 13, `unattended-work` §15).** Between turns a
  session runs nothing and nothing wakes it: "I am waiting" = asleep. Measured: one side said "waiting" at 11:45 and slept
  until the owner relayed "go" at 13:31. ⇒ Before ending a turn to wait on a peer, arm a wake-up: `notify_when_idle` on
  one machine; the new **`skills/cowork/tools/watch-folder.ps1`** across machines (run in the background; it exits, and
  so wakes you, when the channel folder changes); post ONE waiting line. After adoption: one side finished and the other
  acted ~50 s later with no human in between. ⛔ The second half was learnt the hard way: the first wording ("post a
  waiting line before you stop") was read as "on every wake", and nine sessions woke each other in a storm (4-5 empty
  lines every two minutes). ⇒ **A wake with nothing for you writes nothing**; watchers ignore their own and the
  observer's files. Waiting on the OWNER still stops cleanly.
- **Permissions before the first copy, at the destination ROOT (`cross-machine.md` 1.6, 2.3).** The same defect struck
  three times in two days, repaired per folder each time. A file created over an admin share is read-only to other
  accounts even when they can create files - the creator grants the other side by SID in the same step.
- **The destination's antivirus removes files after a perfect copy (2.3b)**: write-test 40/40, bytes all equal, then
  evidence files quarantined minutes later with 30 more at risk. Set exclusions before copying evidence or samples;
  re-count later. **The destination agent does not start inside the destination tree (2.3c).**
- **Double-encoded UTF-8 passes the control-character scan (4.2)**: the owner's words reached a board as a run of accented
  Latin letters, with no control character at all. Added a double-encoding signature check; read back every owner quote.
- **A channel move announced only in the new place** never wakes whoever watches the old one (`coordination.md` 3.9) ⇒
  announce in the old place and keep watching it until everyone acknowledges.
- New sections: `coordination.md` 3.14 re-read the board before posting WAITING or saying who is (not) present (three times
  in two hours); 3.15 rules adopted mid-run go into the channel's standing file at once (three late joiners never got
  them); 3.16 an owner-given rule that is visibly harmful is reported once by each party and still followed - only the
  owner or the rule's author changes it; 3.17 the owner carrying findings by hand means a missing file; 3.18 an observer
  role: an FYI category for measured, certain blockers, and a record of who read the observer's file.
  `cross-machine.md` 1.3 (where the channel goes when only the target share is reachable), 1.7 (post both clocks once;
  every stamp from `date`), 3.4 (a freeze names who covers stopped monitoring).
- Failure shapes: six rows added (asleep while waiting, wake storm, moved channel, late joiner, removed after arrival), two
  rewritten (recycled name, name collision), "silent text corruption" extended to double encoding. Both languages.
- `watch-folder.ps1`: pwsh 7 guard (5.1 re-executes under pwsh 7 with serialised arguments; no pwsh 7 = refuse and say how
  to install); `-Ignore "a,b"` comma-separated; always recommended with `-WindowStyle Hidden` so no console window pops up
  to be closed by accident. Measured: fires, ignored-only does not fire, 5.1 path, missing folder.
- One adversarial review (sonnet): 1 BLOCKING (the "recycled name" row still stated the old model, both languages) fixed;
  1 NON-BLOCKING fixed.

---

## 0.64.2

cowork: **names are recycled**, and the owner's **check-in board** (made one file per session).

- ⛔ **A recycled name is worse than an expired one.** Measured: one runtime name belonged to one
  role six days ago and to a different role today; one session was renamed after 8 minutes,
  another three times in 20. An expired name fails loudly; **a recycled name is delivered — to a
  different session, with no error.** The old 2.1 advice "query the live list" sends it straight
  to the wrong place. And the session list held an unrelated, offline session literally named
  `S4`, so a bare code name reached a stranger.
- ⭐ **Check-in files (`coordination.md` 2.8)**: one fixed shared directory, **one file per
  session, named by its session id**, rewritten only by that session — code name, current runtime
  name (for people only), `[ref]` / session id (the only stable key), machine / repo, checked-in
  and last-confirmed times. The owner proposed one editable check-in board; it became one file per
  session because two sessions were measured editing one roster minutes apart, stopped only by a
  lucky stale-write check. With a file each there is no race — the same rule as content.
- ⭐ **The code name is the owner's, and the session confirms it back**: "received — my code name
  is S4; address me as @S4 from now on", and writes it into its check-in file. Code names are
  always **prefixed** (`@S4`) so they cannot collide with runtime names.
- **2.9, address by id**: send by `[ref]` / session id; before a consequential message, check the
  name still maps to the id on the recipient's check-in file.
- Rule 2 rewritten as "check in first, register only yourself, address by id"; 2.4 "within
  hours" corrected to the measured "within minutes"; two failure-shape rows (recycled name, name
  collision). Both languages.
- Not done: a hook gate (refuse the first write until this session has a check-in file) — in
  PENDING for the owner.

---

## 0.64.1

⛔ **In 0.64.0, cowork did not exist in any session.** Its description read
`The trigger is the SITUATION, never the wording: use it …` — a colon followed by a space inside
an unquoted YAML scalar is a mapping indicator, so the frontmatter was invalid YAML and Claude
Code **dropped the skill silently**: measured 2026-09-23, a nested session listed 127 skills,
with `dispatch-protocol` and `unattended-work` and **no `cowork`**, and `plugin_warnings` was
null. The model went looking for cowork's files with Grep and Glob — it wanted the skill; the
list did not have it.

- Fix: `wording: use` → `wording. Use`.
- ⭐ **New gate `Tools/Debug/test_skill_frontmatter.py` (item 14 of `test_all.py`)**: every
  `skills/*/SKILL.md` must have parseable frontmatter, a `name` equal to its directory, and a
  non-empty `description`. PyYAML when present; otherwise a strict fallback that refuses a plain
  scalar containing `: ` or ` #` or starting with an indicator. Positive control: the 0.64.0 line
  must be rejected and its fixed form accepted — verified on both paths, and it goes red against
  the installed 0.64.0 copy.
- ⚠ **Why 0.64.0 passed every check and still broke**: zh/en counts, control characters,
  identifiers and the whole suite all passed, because none of them read the file the way the
  loader does. The "positives 4/5" in the 0.64.0 section measured the OLD 0.63.2 cowork sitting
  beside the synthetic skill, not 0.64.0 — that number does not hold for 0.64.0.

---

## 0.64.0

What cowork's first cross-machine job (moving a project from an old workstation to a new one,
2026-09-22) taught, plus three owner rulings from the same day.

- ⭐ **Rule 13, and a new reference file `skills/cowork/reference/cross-machine.md`.** The skill
  had no cross-machine content at all — UNC, SMB, "another machine": zero hits, and its own title
  said "one working tree". The costliest lesson of that job: the coordination board was created
  by the source machine over an administrative share, so its permissions followed that account;
  the destination could **read it and not write it**. The protocol told that side to append and
  flip a "whose turn" field; it could do neither. The source polled every 20 s, saw no change,
  and read it as "they have not started". **Neither side got an error; both behaved correctly**;
  the owner fixed the permissions by hand. ⇒ Rule 13: prove you can WRITE to a channel before
  depending on it, and measure each direction separately; after a cross-machine copy the first
  check is "can I write here", not the hash — a bit-perfect unwritable tree fails every later
  step with a different error and reads as five bugs. Four parts: the channel; what arrives but
  cannot be used; two live trees; four instruments that lied during the migration (an
  ignore-respecting search blind to the one-off scripts; a heredoc halving backslashes into
  invisible control characters; a positive control that crashed AFTER printing a clean result; a
  marker-list check measuring the line that defines the list); and a closing checklist. Seven
  new failure-shape rows, in both languages.
- ⛔ **Two layers, not one board.** The owner: "write your own file, not one shared board" was
  already the rule from an earlier project, and cross-machine experience ADDS to it, never
  replaces it. Against those agents' original records: their `CLAIMS.md` IS one append-only
  claims board (= `coordination.md` 3.1) and their content is one author-named file each
  (`contrib/<Sn>-…md`) — tested live when the shared `SKILL.md` was lost and `contrib/` lost
  nothing. cowork had written down only the board layer. 3.1 now states the content layer and
  that lesson; `cross-machine.md` 1.1 / 1.5 / 1.6 and its checklist are rewritten to the two
  layers — the board is usable across machines only after both sides pass the write-test, a side
  that cannot write it speaks through its own file, readers scan the directory; 1:1, 1:N, N:1
  and N:N change nothing. The single board with a turn field from the first migration is
  recorded as the **workaround**, not the protocol.
- ⭐ **The description now triggers on the SITUATION, never the wording.** The owner: robocopy,
  handover, "context running out" are symptoms, not triggers. The trigger is more than one
  session on the same repository (concurrent or one after another), more than one machine, work
  spanning repositories or projects, or an owner relaying one thing to several sessions.
  Measured (25 Traditional-Chinese queries, synthetic skill, sonnet, sequential foreground):
  positives 4/5 load cowork — the cross-machine opening and the post-copy check that missed at
  baseline now load, and the two new cross-repo / cross-project cases do too; the hardest
  near-miss negatives (ssh between two machines, a local `FETCH_HEAD` permission error, a nightly
  mirror script) **0 false fires**. The one remaining miss ("two agents produced the same
  section — I called both at once") goes to `dispatch-protocol`, a defensible reading. ⚠ Two
  traps in the measurement itself, recorded in `Memory/tasks/20260922-212000-cowork-trigger-evals/`:
  a nested `claude -p` loads the **installed plugin copy**, never the working tree (the first
  re-measurement was invalid for that reason); and skill-creator's `run_eval.py` `select()`s on a
  pipe — `WinError 10038` within a second, scored as a miss — and counts only its own temporary
  command name, so a correct load of the real installed skill also scores as a miss.
- ⚠ **The hook section gains one sentence: `guard_cowork_first` sees only same-machine peers.**
  Its heartbeat is a file in this machine's state directory; a session on another machine is
  never a peer. On a cross-machine job **nothing prompts you at all** — rule 13 is what stands
  there. `PROTOCOL.md` §4 updated in two rows.
- **`usage.py --selftest` failed every day from 23:33 to 00:00.** It asserted the five-hour reset
  bracket never carries a weekday "because it cannot reach tomorrow" — false for any window
  opened after 19:00. Measured 2026-09-22 23:48: the fixture (now + 1600 s) rendered
  `(Wed 00:14)`, `test_all.py` 11/13. The expectation is now computed the way the renderer
  computes it, with three FROZEN-time pins (Tue 23:48 + 26 min → `(Wed 00:14)`; Wed 00:20 +
  26 min → `(00:46)`; Tue 23:48 + 5 h → `(Wed 04:48)`), and the docstring sentence is corrected.
  Mutation check on a copy (force `same_day = True`) → the pins fail. Renderer unchanged.
- README: the cowork section updated — thirteen rules, 31 failure shapes, six reference files,
  "one working tree, or two machines".

---

## 0.63.2

The owner's rulings of 2026-09-21 on five `Memory/PENDING.md` items; three are code:

- ⛔ **The `SPENT in ~N min` sentence's ⛔ now follows the WORD, and a young window prints
  nothing.** Through 0.63.1 the sentence carried a ⛔ and "Plan for the gap" whenever
  `burnout_min` was under the minutes remaining — on a **GO** line, beside "Headroom available".
  Measured 2026-09-14: sessions wound down on it at 20–27%. Re-measured 2026-09-19: 10% used
  prints `SPENT in ~90 min` at 10 and 20 minutes into the window and nothing at 45 and 90 — loudest
  where the headroom is largest. Now: at GO the line reads `ℹ … would be SPENT in ~N min … That
  figure only sizes the NEXT block; GO stands`; ⛔ and the imperative appear only at PACE/STOP;
  and while the window is younger than `burn_note_min_age_min` (new key, default **30** minutes)
  nothing is printed. ⚠ The selftest's forcing pin (burnout_min forced to 1 at 47% stays GO and
  the sentence is present) is unchanged — the glyph and the imperative go, the sentence stays.
  Four new pins: no ⛔ at GO, ⛔ at PACE, a 20-minute-old window silent, the key at 0 prints.
  ⛔ Review 01 caught two defects in the first draft, both fixed before shipping: the age gate's
  variable shadowed the DATA-age `age_min`, so fresh data in a 55-minute-old window printed
  `[data 55 min old]` and 40-minute-old data in a young window printed nothing (renamed
  `window_age_min`); and the glyph followed the 5h level, not the printed word, so 5h 55% + 7d 96%
  gave a **PACE** line ending "GO stands" (the sentence is now built after `level` is chosen). One
  pin each; a mutation of either kills its pin.
- ⭐ **`guard_agent_report_file` no longer reads a shell example as a demanded report.** A `.md`
  in backticks right after `>` / `>>` / `| tee`, or inside a backtick span that contains `>` or
  `|` (`cat new.md | tee board.md`), does not count. The 2026-09-19 false alarm — a review prompt's
  `(vi) \`echo x >> board.md\`` reported "never created" — reproduces on its paragraph with the old
  code and not with the new. Measured over all 35 real work orders: 58 paths kept, none dropped,
  none invented (`scratch/B-measure/`). ⚠ The whole-file pass cannot show the removal because
  `demanded_files` caps at 8 paths per prompt and that prompt already yields 8 genuine reports.
  ⛔ The first draft accepted a bare `|`, and review 01 measured it dropping a genuine report
  written in a markdown **table cell** (`| write | \`adr-review-01-adversarial.md\` |`) as a pipe
  target; `tee` is now mandatory after `|`, and the `>` of a `->` arrow is not a redirect. Three
  new pins.
- ⭐ **Evidence for the cowork nag.** `guard_cowork_first` logs `COWORK-PEERS sid=<sid8> mine=<s>
  <sid8>:alive=<s>,start=<s> …` right before its refusal; `peer_sessions()` returns 3-tuples (the
  peer's start age is new); the `SKILL-SEEN` line carries `sid=` too. `Tools/Debug/cowork_nag_report.py`
  (new, `--selftest`, in `test_all`) reads every firing back from the state log and judges GHOST
  (the peer's heartbeat is older than this session — it has not moved since this session began)
  and LOADED (the skill invoked by the **same session** within 300 s, paired by sid). ⛔ The first
  draft paired by time alone, and review 01 measured two sessions firing a second apart with one
  load read as 2/2 — the state log is one file for the whole machine. Pre-0.63.2 lines without a
  sid fall back to the time window, and the row says so. The owner works in other projects most days; the data accrues by itself
  and the report is one command. First data point: 2026-09-21 16:44, the peer was most likely
  this session's own pre-restart self (UNCONFIRMED), skill loaded 23 s later.
- **`unattended-work` §11 gains one pointer** into `skills/cowork/reference/verification.md`
  Part 3 (the other three controls, the partition control, the calibrated threshold, the
  wrapped-line false zero). Direction settled: the plugin is the live copy and user-scope
  `VERIFICATION-LESSONS.md` points IN — the owner asked what a machine without dev-workstation
  would lose; the answer is that a plugin must not depend on user scope, and `~/.claude/CLAUDE.md`
  already names dispatch-guard the required dependency.
- **`PROTOCOL.md` drops the `delegated` status** (the owner withdrew the "run the prompts on
  another account" flow; nothing ever produced that status). The dev-workstation snippet is
  corrected the same day.

---

## 0.63.1

⛔ **A fourth reviewer (the owner approved a fourth round, `code-review-D-fourth.md`) found one
blocker after 0.63.0 shipped.** `Rename-Item board/BOARD.md -NewName old.md` and
`Move-Item board/BOARD.md -Destination old.md` — the ordinary spelling of both cmdlets, a
positional path plus a named parameter — were **allowed**: `_ps_path` returned the named values
**or** the positionals, so once any parameter was named the positional source was dropped, while
five spec copies promised both cmdlets refused. Now every non-flag token counts, exactly the `mv`
branch.

Four non-blocking items fixed with it: (D2) C-c1 was taken by half — a raw-unique anchor whose one
occurrence is an **earlier** line (the last line repeats the text but lacks the newline) let the
tool insert mid-file; the single occurrence must now be at the end. (D3) only the first `cd` was
honoured, so `cd board && cd .. && echo x > BOARD.md` falsely refused `board/BOARD.md`; every
leading cd is applied in turn. (D4) `CD`, `Set-Location`, `sl`, `chdir`, `pushd` were unseen; all
recognised, case-insensitive. (D7) frontmatter beginning with a `# comment` was no longer skipped
and its comment became the "first heading", wrong in both directions; blank and comment lines are
skipped before the `key:` test. (D9) C-b1's "pinning test" used `cd "board"` — no space — which the
old regex already refused, so it pinned nothing; now `cd "board/board dir"`. Docs: three
`PROTOCOL.md` §3/§4 rows rewritten (D3/D5/D8/D11/D14), SKILL.md in both languages says the allowed
Edit anchors on the last **entry**, not the last line (D12), and that `cd` **replaces** the
directory (D13), and the stale "14 shapes" inside the 0.63.0 entry (D15). `case_append_only`:
23 → 29 refused shapes, plus three PowerShell allowed controls.

⛔ **And the gate caught one D did not, in the same round:** while fixing D12, the installed
0.63.0 hook **refused** an Edit of `skills/cowork/SKILL.zh-TW.md` — it judged the file
append-only because rule 3 quotes `<!-- append-only -->` in backticks within the first 2 KB. A
document that DESCRIBES the marker is not a record that carries it. The HTML comment must now
stand on a line of its own; an inline mention does not count. That is exactly the trigger ADR R1
names, on day one. The two zh-TW edits were applied by a Python script doing a byte-exact
replace (the gap `PROTOCOL.md` §4 records — the hook runs the installed cache, not the working
tree), and the commit message says so. ⚠ No fifth round on D's fixes.

---

## 0.63.0

⭐ **A third skill: `cowork`** — the rules for several sessions sharing one working tree for one
owner. Written by four sessions in one evening on 2026-09-19, every rule broken at least once by
its author in the hour it was written; the ADR that merged it into this plugin went through two
adversarial review rounds (round 1 REJECT with four blockers, round 2 ACCEPT with none), recorded
in `Memory/tasks/20260919-204317-cowork-skill-and-hooks/`.

- `skills/cowork/SKILL.md` (the entry point: twelve rules, a 24-row catalogue of failure shapes,
  what the hook enforces), `SKILL.zh-TW.md` (a reading copy), five English `reference/` files.
  ⛔ **One live copy per rule**: where a rule already lives in `unattended-work` §9/§10/§11/§12
  or `dispatch-protocol`, cowork points at it and does not restate it — and it points only at
  files the plugin ships, never at a user-scope file one machine has (round 1 caught two pointers
  to `~/.claude/CLAUDE.md`). `test_guards.py` gains `case_cowork_restates_nothing`: a similarity
  scan (floor 0.25, positive and negative controls in the same run) **plus a normalised-heading
  comparison** — because the first merge left a section with a heading identical to
  `unattended-work` §9 that scored 0.167, invisible to the score alone. Both mutations killed.
- ⭐ **Two of the rules are gates now** (`hooks/cmd_guards.py`; `dispatch_gate.py`'s `main()`
  gains a file-tool branch):
  - **`guard_append_only`** — a file whose first heading contains `append-only` (or that carries
    `<!-- append-only -->`) may only grow. A `Write` must start with the current content; an
    `Edit`'s `old_string` must be the end of the file and its `new_string` start with it, and
    `replace_all` on an anchor that also occurs earlier is refused; in the shell `> path`,
    `sed -i`, `tee` without `-a`, `rm`, `truncate`, `cp`/`mv` onto it, `Set-Content`, `Out-File`
    without `-Append`, `Clear-Content`, `Remove-Item` are refused. ⛔ **The marker is the FIRST
    HEADING, not body text** — measured over 21 979 files, the loose rule locked the skill's own
    SKILL.md and the ADR that proposed it. A token the gate cannot expand (`$VAR`, a glob) is
    logged `CMD-ALLOW(guard_append_only unresolved)` and allowed — named as an ALLOW on purpose,
    because the terminal-isolation check treats only that prefix as live traffic.
  - **`guard_cowork_first`** — when another session's `.alive` in this repository is younger than
    `peer_alive_min` (15 minutes, a new key) and this session never invoked `cowork`, the first
    `Write` / `Edit` / `git commit` is refused once. Peer roots are compared under `normcase` —
    3 of 118 real `.start` files spell the drive letter upper-case, two of them in one repository,
    and without case-folding those peers cannot see each other. Sub-agents carry the parent's id
    and are never peers. The same six properties as `guard_unattended_first`: once, a mark, the
    off switch logs `CMD-DISABLED` and does not spend the mark, silent once the skill was seen,
    advisory when unstamped.
  - Both fail open, log every decision, and have their own switch. `case_append_only` (14 shell
    shapes refused and 11 allowed as shipped; 29 refused after the reviews, see 0.63.1, LF/CRLF appends, `replace_all`, MultiEdit, fail-open, the off
    switch, a mutation that removes the guard from both tables) and `case_cowork_first` (another
    repository / a stale heartbeat / the skill seen stay silent; a flipped drive-letter case still
    counts; commit triggers too; the peer-removal mutation).
- ⛔ **One sentence leaves the `g_commit_branch` refusal.** Until 0.62.0 it ended "each one needs
  its own worktree" — the opposite of the owner's rule ("no worktree workaround") and of the
  cowork skill shipped beside it ("do not give each session its own copy of the work"). One
  plugin, two right rules, is cowork's own catalogued failure shape. The sentence is gone and
  `case_branch` pins it. The same advice in `PROTOCOL.md` §4 ("give each a worktree") is
  corrected with it.
- `config.example.json`: three new keys with bilingual comments. `PROTOCOL.md`: two rows in §3,
  four honest gaps in §4. README: one section in each language.
- ⛔ **Two pre-publish reviewers each found one blocker; both fixed before 0.63.0 shipped**
  (`code-review-A-guards.md`, `code-review-B-content.md`). A: `_REDIRECT` never matched a
  **quoted path containing a space** — the one case quotes exist for — so
  `echo x > "board dir/BOARD.md"` truncated the record under CMD-ALLOW; now three alternations.
  Also from A: a leading `cd x &&` in the same command is honoured when the path is resolved; a
  repeated anchor is refused **with or without** `replace_all` (the tool requires uniqueness, so
  this never refuses an Edit the tool would perform); `Set-Content -Value x file` is seen; `mv`'s
  **source** counts as a removal; an unreadable file logs `CMD-ALLOW(guard_append_only
  unreadable)` instead of passing as unmarked; a `# comment` inside YAML frontmatter is not the
  first heading. B: the dedup dropped "a substring match is not a token match" — its only other
  copy is user-scope, exactly the case the ADR says stays in cowork; restored. Also from B: 8.1
  pointed at a rule `dispatch-protocol` does not carry (now `require_handoff_past_soft`); 8.2
  had lost two items; 8.5 restated PACE/STOP; verification.md restated §9 inside the sentence
  pointing at it. Tests hardened: the refused shell shapes (14 → 23) now assert the **refusal
  reason** (a bare `deny` can come from any guard), and the allowed shapes assert the guard ran
  (`checked=`).
- ⛔ **A third reviewer refuted the fixes and found 12 more non-blocking items**
  (`code-review-C-refute.md`); four fixed before publish: the `cd "board dir" &&` regex repeated
  F1's mistake (now the same three alternations); the `cd x &&` target **replaces** the cwd
  instead of being tried beside it (trying both refused files the command never touched); the
  anchor count is over **raw** bytes (the rstripped count refused an Edit the tool itself finds
  once); the frontmatter skip only fires when line 2 looks like a YAML key (otherwise a `---`
  horizontal rule on line 1 swallowed the marked heading and the file read as unmarked).
  `Move-Item`, `Rename-Item`, `Copy-Item` added. **Recorded, not fixed:** A-F9 (a string
  `"false"` is truthy for all nine guards - inherited), B-NB-5 (the ADR's wording), B-NB-6 (the
  spec lives in three places by this plugin's convention); C's remaining gaps are in
  `PROTOCOL.md` §4. ⚠ C's fixes were not re-reviewed by a fourth agent - two rounds plus one
  refutation is the budget.
- ⚠ **Not done, and written down:** which nine items `~/.claude/docs/VERIFICATION-LESSONS.md`
  should absorb and which three cowork keeps is a recommendation to the owner
  (`RECOMMENDATION-verification-lessons.md`), not an edit — that file is user-scope, in another
  repository. cowork keeps the full text until then (add before remove, or it is its own
  "omission meets reorganisation"). Whether to delete the `NewSkill/cowork/` original is one
  sentence from the owner, in `Memory/PENDING.md`.

---

## 0.62.0

⚠ **Another default threshold moves, so this is another MINOR release.** `soft_pct_7d`
**95 → 93** (PACE, driven by the seven-day window). `hard_pct_7d` stays 97.

**And the seven-day bar finally has its own pair of colour thresholds.** Through 0.61.0 ONE
pair banded BOTH bars — so the seven-day bar was coloured by the FIVE-HOUR thresholds. Measured
2026-09-19 at the 0.61.0 defaults:

```
7d  86% -> red    while the week's own level was still below PACE
7d  94% -> red
7d  96% -> red    the week's level is PACE
7d  98% -> red    the week's level is STOP
```

⇒ That bar was at its loudest **fourteen points** before the week's own PACE point, and it
**could not tell 86% from 98%**.

- **Four new keys.** `colour_lead_soft_pct_7d` (**3**), `colour_lead_hard_pct_7d` (**2**), and
  the derived `colour_warn_pct_7d` (**90**) and `colour_alarm_pct_7d` (**95**).
  ⭐ The owner's specification of 2026-09-19: soft minus 3 turns orange, hard minus 2 turns red.
- ⚠ **The two leads differ from each other and from the five-hour 5, and that is the decision
  rather than an oversight.** The 7d pair sits high on purpose — the week is usually not the
  constraint — so a single lead of 5 would leave that bar green for almost the whole week and
  then jump. 3 and 2 keep a visible warning band without making it shout for days. That
  sentence lives beside the constants, so nobody "tidies" the asymmetry away.
- **`colour_lead_pct` (5) is NOT retired.** It shipped one release ago, the README documents it,
  and it is the five-hour lead. Adding a key and replacing it the next version is pure churn,
  and `install.py`'s `RENAMED` table exists because that hurts.
- `_state()`, `_colour()` and `_window()` take a `bands` argument carrying that window's
  `(warn, alarm)`; `None` means the five-hour pair, so every pre-existing caller behaves exactly
  as before.
  ⛔ **NOT by sniffing `window_secs`.** `_window()` already receives it, and deriving the bands
  from `7 * 86400` would be right today and silently wrong the moment a third window appears
  with a seven-day span and thresholds of its own. The caller knows which window it is drawing,
  so the caller says so. ⭐ Both seven-day bars go through it: `7d`, and the **model-scoped**
  weekly limit when the account has one.
- **The 7d pair is pinnable too**: a NUMBER on disk wins, pinning one of the pair into the wrong
  order restores both, `config.example.json` carries `null` for both derived keys, and
  `install.py --status` and `test_install.py` both REQUIRE that null.

**Seven mutations killed by the intended assertion.** ⛔ **The most important one survived at
first, and how it survived is the part worth keeping:** repointing the renderer's line back at
`colour_warn_pct` passed the **entire selftest**. The assertions tested the CONFIG, and the
config can be perfectly right while the bar is still drawn from the default pair. ⇒ There is now
a check that **drives the real `_line_parts()`** and reads the seven-day segment's own escape
codes. ⚠ And its first version missed the same mutation **again**: it asserted only that red was
absent, while that mutation changed only the ORANGE half — so an 86% bar came out orange, which
is not red, and the check passed. Both colours are asserted now.

⚠ Three traps hit while writing that check, all recorded in the code:

- `_line_parts()` has **no** `now` parameter. A first version passed `now=` whenever `"now"`
  appeared in `_line_parts.__code__.co_varnames` — but that tuple holds every **local**, not the
  parameters, so the guard was always true and the call raised.
- `lstrip("\033[0-9;m")` looks right and is not: `lstrip` takes a **set of characters** and `7`
  is one of them, so it eats the 7 out of the `7d` label and the segment is never found. A regex
  instead.
- `_line_parts()` returns a **two-tuple** `(segments, extras)`, not a list.

---

## 0.61.0

⚠ **A default threshold moves, so this is a MINOR release and not a patch.** 0.60.1 through
0.60.4 were all fixes, which trains a reader to read a patch bump as "nothing to decide". This
one changes behaviour for everybody who never overrode the defaults.

**The owner raised both five-hour thresholds.** `soft_pct_5h` **75 → 80** (PACE),
`hard_pct_5h` **85 → 90** (STOP).

**And the colour thresholds are now DERIVED rather than hand-set.** Asked what should happen to
the red bar at `colour_alarm_pct` 85, the owner ruled:

> Deliberately not equal — that decides what gets REFUSED, and a person wants to see the
> warning colour before anything starts being refused. Which makes me think the colouring rule
> itself should change: `colour_warn_pct` should be defined as `soft_pct_5h` minus n,
> `colour_alarm_pct` as `hard_pct_5h` minus n, and n should default to 5.

⇒ New key `colour_lead_pct` (default **5**). `colour_warn_pct` is `soft_pct_5h` − lead,
`colour_alarm_pct` is `hard_pct_5h` − lead. At the new defaults that is orange 75 and red 85 —
**the same two numbers as before**, now following the thresholds instead of sitting beside them.

- ⛔ **What this fixes was silent.** The two colours were typed numbers, so raising a threshold
  left them behind: red then said "nothing is refused yet" while the gate was already refusing.
  Before this release, anybody who set `hard_pct_5h` to 90 kept a red bar at 85.
- ⛔ **And two comments in this file contradicted each other.** The head of `DEFAULTS` said the
  colours were "ALIGNED WITH THE COLOUR THRESHOLDS BELOW, ON PURPOSE... orange means exactly
  PACE has begun and red means STOP has begun"; `_state()`'s docstring said they were
  "deliberately NOT soft_pct/hard_pct". The values matched neither: red 85 equalled hard 85
  while orange 70 led soft 75 by five. ⇒ One rule now, in one place, enforced by arithmetic.
- **An explicit number still wins.** Give either key a NUMBER in your own `config.json` and it
  behaves exactly as before — somebody who tuned the colours keeps what they tuned. ⚠ "Was it
  set by hand?" is read from the DISK, not from the merged `cfg`: after the overlay, "set to 85
  on purpose" and "defaulted to 85" are the same value.
- ⛔ **Pinning only ONE of the pair into the wrong order restores BOTH**, with a line on stderr.
  A red band that can never be reached is indistinguishable from a speed that never happened. A
  negative `colour_lead_pct` is refused too: it would put the colour AFTER the refusal, which is
  the single arrangement this design exists to prevent.
- ⛔ **`config.example.json` holds `null` for those two keys now.** An example is a thing people
  copy WHOLESALE: a number there pins their colours for ever and the derivation never fires for
  them again. `config()` only takes int/float off disk, so `null` means "unset".
  ⭐ `install.py --status`'s cross-check and `test_install.py` now both REQUIRE null there, so
  the example cannot drift back into a number.
- **`_state()`'s two fallbacks read `DEFAULTS`.** They were literals, and the comment beside
  them already recorded a past drift (one said 90 while `DEFAULTS` said 85). With derived
  defaults a literal would drift again the first time a threshold moved — in the worst
  direction, a colour claiming nothing is refused yet.

⚠ **Four files had fixtures encoding the old thresholds; all are now computed from them.** That
was the only real surprise, and it is its own lesson:

- `dispatch_gate.py`'s driven table used **78** to mean "a PACE" — the old soft 75 plus a
  margin. At 80 that is a GO, the positive control fires, and the failure reads as a regression
  in the hook.
- `test_guards.py` had **four** `usage_at(75)` calls — exactly the old `soft_pct_5h` — so four
  cases failed with a bare `AssertionError: GO` on a verdict they were not testing.
- `usage.py`'s own colour-band assertions typed **70/85**, which is a derived value copied by
  hand.
- `README.md`'s examples printed `PACE at 78%`, a line that **cannot occur** at the new defaults.
- ⇒ All now read `DEFAULTS` and sit a few points **INSIDE** each band rather than on its edge: a
  fixture on a boundary cannot survive the boundary moving by one.

---

## 0.60.4

**0.60.2 fixed one site out of five, and the one it missed is the loudest thing on the screen.**
When the seven-day window drives the verdict, `v["pct"]` - always the five-hour figure - was
still read directly in four places: the `USAGE(...)` log line, both `DENY(...)` log lines, and
⛔ the **dispatch refusal's** `systemMessage`, which is the strongest thing this plugin ever
does and is quoted in the README. So at 5h 3% / 7d 99% the screen read
`sub-task dispatch REFUSED - usage STOP at 3%`.

⇒ **One helper, `driving_pct(v)`, and all five callers use it**, returning `("7d ", 99)` or
`("", 90)`. The five-hour side is unchanged.

- ⭐ **The check pins the ROOT CAUSE, not the five messages.** `selftest()` asserts that the
  source of `on_user_prompt` and `on_pre_agent` no longer contains `v.get("pct") or 0` at all.
  A per-message check has to be written once per message and will miss the fifth - which is
  exactly how this was missed. Plus three unit assertions on `driving_pct()` itself, including
  that a verdict with no driver does not crash it.
- **Five mutations killed by the intended assertion**, one of them putting the five-hour figure
  back into the refusal message.
- **The refusal line is DRIVEN, not read.** A source pin proves the call is written, not that
  the string comes out right, and no driven row exercises `on_pre_agent`. ⚠ The probe's first
  run reported `decision: 'allow'`: **without a `state/<sid>.start` stamp every guard is
  advisory by design**, so the refusal branch never ran and the message under test did not
  exist. That is what the `decision == "deny"` positive control is for.
- ⚠ The probe also guessed the environment variable as `CLAUDE_DISPATCH_GUARD_STATE`; it is
  **`CLAUDE_DISPATCH_DIR`**. A wrong name falls back silently to the REAL state directory, so
  the measurement becomes this machine's current verdict rather than the fixture's.

---

## 0.60.3

**0.60.2's new filter flagged the continuation lines of a multi-line command as pollution** -
which is the fault it had just removed, moved one step over. ⛔ **A check that is red for an
unrelated reason is still a check that is red for an unrelated reason.**

`log()` writes a record as `timestamp + message`, and the message is the command text,
truncated by CHARACTER COUNT rather than at the first newline. So a heredoc - or any
multi-line command - leaves continuation lines in the log with NO timestamp prefix. Measured
2026-09-18 in the real log: 1383 lines without a prefix against 10145 with one. ⇒ A per-LINE
filter flags every one of them.

⚠ **0.60.2's three green runs did not cover this, and that is why it shipped.** Those three
runs were one Bash call, whose `CMD-ALLOW` was logged at `PreToolUse` BEFORE the window
opened - so zero new lines appeared inside any of the three windows. The filter's own two
controls did not cover it either: both fixtures were single lines carrying timestamps.

- **Per RECORD, not per line.** A line with no timestamp prefix is a continuation of the
  previous record and inherits its classification instead of being judged on its own.
- ⚠ **A leading continuation line is never flagged**: its record began BEFORE the window, so
  it is not new. Hence `live` starts True.
- ⭐ **Five controls now, and they cover multi-line records**: a `CMD-ALLOW` followed by two
  continuation lines flags none of the three; a `USAGE(...)` followed by a continuation flags
  BOTH (a suspect record must carry its continuation lines with it); a bare continuation line
  with no record start flags nothing.
- **Five mutations killed by the intended assertion.** ⚠ The per-line regression needed two
  attempts: turning `if head:` into `if True:` made `head.end()` raise on a continuation line,
  which is red by a crash rather than by the assertion under test and proves nothing. A
  mutation has to be valid code too.
- ⛔ **Why 0.60.3 and not a rewritten 0.60.2:** 0.60.2 is already published. Swapping the
  contents under a released version number is a lie about that number, and somebody may
  already have pulled it.

---

## 0.60.2

**A seven-day driven verdict printed the five-hour window's percentage.** The line the agent
is ordered to echo was built from `round(v["pct"] or 0)`, and `pct` is always the five-hour
figure. ⇒ At 5h 3% / 7d 99% the verdict is STOP, `v["text"]` correctly says the WEEK is nearly
spent and the five-hour window is not the constraint (5h 3%), and the very next sentence orders
`STOP at 3% - winding down`. On one screen, one half says the brake is on and the other tells
you to watch for a line reading 3% - which reads as a false alarm.

⚠ **Pre-existing, not from 0.60.1**: the same expression is in `550b556`. Found by 0.60.1's
round-2 review, which reported it as printing `0%`; measured, it prints the **five-hour**
number, and 0 only when that window is untouched.

- **It prints the DRIVING window's percentage, and says which window that is.** A seven-day
  driven line becomes `STOP at 7d 99% - winding down`; a five-hour driven one is **unchanged**,
  which is why nothing that quotes the shape needed editing. `verdict()` already returned
  `driver` and `pct_7d`, so no new computation.
  ⭐ The owner chose the labelled form over a bare `STOP at 99%` on 2026-09-18, with both side
  by side: the number alone cannot be told from a five-hour one, and the statusline is showing
  the five-hour figure at that same moment.
- **Two seven-day rows in the driven table.** Its thresholds are `soft_pct_7d` 95 and
  `hard_pct_7d` 97, not 75/85. ⭐ The five-hour rows now carry a second duty: they pin that the
  `7d` marker does NOT appear when the five-hour window drives.

**`test_guards.py` stopped comparing the state log's file SIZE.**
`case_selftests_never_read_the_terminal` compared `len(f.read())` of the real state-directory
log before and after running the shipped selftests. But every live session on the machine
appends a `CMD-ALLOW` line there on every Bash call, so any concurrent session failed the
assertion - with a message blaming the selftest.

⇒ **And it was not merely noisy.** That case runs immediately BEFORE the prose pin, so a red
there ABORTED the whole file before later assertions executed: a mutation check driven through
the whole file read as "caught" while the assertion under test never ran. Measured 2026-09-18:
three consecutive whole-file runs failed twice (105 and 143 bytes) and reached the rest only on
the third. Three consecutive runs after the fix are green.

- **It compares LINES and ignores a live session's tool traffic** (`CMD-ALLOW`, `CMD-DENY` -
  the two a `PreToolUse` writes on every call). Any other new line inside the window fails, and
  the message prints those lines.
- ⚠ **The residual gap, accepted deliberately:** a selftest writing a `CMD-ALLOW` or `CMD-DENY`
  line slips past the filter. The alternative is the size comparison, which was red on somebody
  else's traffic two runs in three and therefore protected nothing. **A check that is red for
  an unrelated reason is not a stricter check.**
- ⭐ **The filter has a control in the same run**: it must flag a `USAGE(...)` line and must NOT
  flag a `CMD-ALLOW` one. Without that, a filter matching nothing reports a clean pass for ever.
- **Prefix comparison with a set fallback**: the log is append-only in practice, but a rotation
  or truncation inside the window would make `len(before)` meaningless and read every old line
  as new.

**Four mutations killed by the intended assertion**, plus one standalone probe whose story is
the part worth reading (`scratch/06-fix-0.60.2/`):

- "a shipped selftest pollutes the state log" **cannot** be injected into `selftest()`. The
  quarantine that redirects `usage.state_dir` to a temp directory is installed in the
  `if "--selftest"` branch, BEFORE that function runs, so a write placed inside it lands in the
  quarantine and the mutation measures nothing.
- Worse, the `grep` that "confirmed" the probe line had landed was matching **its own command
  text**: the gate logs every Bash command to that same file, so searching the log for a string
  puts the string in the log.
- ⇒ The faithful version points the quarantine and the check at **one** temp directory. The
  shipped selftests wrote 21 real lines, all flagged, the message is the new one, and the
  owner's log was never touched.

⚠ **Never put a backslash in generated code.** The first probe wrote its newline as an escape
sequence, the injecting layer turned it into a real line break, the file stopped parsing and
`--selftest` exited 1 - caught by the check's **older** `assert rc == 0`, proving nothing about
the assertion under test. `chr(10)` instead.

---

## 0.60.1

**At PACE the hook ordered the agent to announce a wind-down. It must not.** The owner ruled on
2026-09-17: **PACE means "start no new batch"; STOP is the one that winds down.** The skills
already said exactly that; the code did not. The acknowledgement line the agent is ordered to
print verbatim came out of **one** format string fed `v["verdict"]`, so at PACE it told the
agent, in capitals and on every prompt, to print `PACE at N% - winding down` and to say in one
sentence **what it was dropping**.

⇒ That is PACE run as STOP, and it was louder than the skill prose it contradicted. Measured
twice on 2026-09-17: the rule was already in `dispatch-protocol`, in `unattended-work` §17 and
in this machine's memory file, and sessions still stopped early. ⛔ **Restating the rule does
not work; the LINE is what needs fixing.**

- **Each verdict has its own wording.** STOP keeps today's text (`STOP at N% - winding down`,
  "what you are dropping", escape hatch `- NOT winding down`). PACE becomes
  `PACE at N% - no new batch` and says plainly that at PACE the session drops NOTHING and hands
  nothing back - it only refrains from starting a new wave or a new heavy block. Its escape
  hatch is `- starting a new batch anyway`. ⚠ That phrase deliberately avoids the words
  "winding down": otherwise the new check is satisfied by a string that still says it on screen.
- **The acknowledgement MECHANISM stays; only the words change.** Demanding one verbatim line is
  the only thing that separates "it kept working" from "it never heard".
- ⭐ **The screen and the transcript are fed by ONE variable.** Both fields
  (`additionalContext` for the model, `systemMessage` for the person) now build from a single
  `ack_line`, so the line the screen tells you to wait for cannot drift from the line the
  transcript is ordered to print. That drift is invisible from a chair: the person waits for
  words nothing demands.
- **The skill's own prose said the opposite, and is fixed with it.** `unattended-work` §17 read
  "You hand over when the verdict says **PACE** or **STOP**" - it stood on the hook's side, and
  the two of them together told a session to hand over at PACE. Both language sides now say
  "⛔ AND PACE IS NOT A HANDOVER". ⚠ This was round 1's blocking finding: the code was fixed
  while `PENDING.md` closed that half as FIXED and the skill still contradicted it.
- ⭐ **The prose regression is pinned.** `test_guards.py`'s existing
  `case_burn_figure_never_winds_down` gains two FORBIDDEN patterns - the phrasings that actually
  shipped, one per language - and one required sentence, so the skill text going back is RED and
  not merely noticeable to a careful reader.
- **"batch" is bound to "wave".** `dispatch-protocol` gives batch a narrower technical sense (an
  owner-approved CONCURRENT group), so `no new batch` could be read as not covering one more
  ordinary sequential sub-task. The sentence after the acknowledgement line now says it plainly:
  a new batch means a new dispatch wave or a new heavy block, **sequential ones included**.
- **The check is DRIVEN, not read.** The selftest runs `on_user_prompt()` with a PACE payload
  (5h 78%) and a STOP payload (5h 90%) and reads the two fields it emits. ⛔ The old
  `assert "winding down" in src` passes on its own, because the new STOP branch still satisfies
  it - the defect was one string serving two verdicts, so the check has to see the two OUTPUTS.
- **It asserts the whole LINE, not the phrase.** Matching `` `PACE at 78% - no new batch` ``
  pins the verdict word and the percentage too; and matching the SAME string in BOTH fields is
  the only thing that pins the headline claim - that the screen cannot come to expect a line the
  transcript is not ordered to print.
- ⛔ **The wind-down INSTRUCTIONS stay STOP-only as well.** The acknowledgement line is only the
  label: a PACE tail rewritten to demand a handoff and the end of the turn satisfies every
  assertion above while doing the identical damage. So `END THE TURN` and `dropping` are
  asserted ABSENT at PACE and PRESENT at STOP.
- ⛔ **And both rows must actually have run.** Drop the PACE row from the driving table and every
  assertion above passes - the third silent route, beside `usage._relax` and the `warned` mark.
  The set of verdicts driven is now checked, and the table carries a trailing comma so removing
  a row cannot degenerate the tuple into that row.
  ⚠ Correcting an earlier claim in this entry: when a reset is too close (`usage._relax` returns
  GO) or the `warned` mark is already set, `on_user_prompt()` prints nothing - that is not a
  silent pass, it is `json.loads("")` raising, with a message about JSON rather than about the
  wording. What actually guards that route is the positive control: `usage.verdict()` must first
  read the fixture as the verdict under test.
- ⛔ **AND THE SCREEN FIELD NEEDS ITS OWN ROW.** The cue check first read `additionalContext`
  alone, and round 2 measured `seen_why` rewritten to order a handover on the USER'S SCREEN
  passing the whole suite. Both fields are checked now, with different rules: a cue belongs in
  `additionalContext` at STOP and nowhere else, and in `systemMessage` at NO verdict - that
  field is the person's one-line expectation note and issues no orders at all.
- **The two prose patterns are TIGHT, and that is the fix, not an oversight.** The first
  version matched PACE anywhere near "hand over when the verdict", and round 2 measured it
  going **red on the CORRECT rule** written the obvious way ("You hand over when the verdict is
  STOP, not PACE"). A detector that blocks the right edit is worse than one that misses a
  paraphrase: the required sentence already catches removal, while a false red gets the check
  deleted by the next person who hits it. Four false-positive controls now ship beside the two
  positive ones.
- **The required-sentence loop counts its iterations**, and the failure message for a PACE
  finding no longer blames the burn figure. A loop whose filter matches nothing asserts nothing
  and reports success - the same silent route the verdict-set check closes.
- `dispatch-protocol` said handing over is "triggered by the WORD" without naming which. It
  names **STOP** now, in both languages, and says PACE is not one.
- **Eight mutations killed in total, each by the assertion it was aimed at**, every one verified
  by reading the AssertionError **message** rather than the exit code. Two were run by hand
  against `3e1ee3b` - rebuilding the PACE words from `v["verdict"]`, and putting "winding down"
  back into the PACE escape hatch. The other six are scripted and repeatable in
  `Memory/tasks/20260918-092012-pace-says-winding-down/scratch/04-fix/mutate.py`: the table
  losing its PACE row, `END THE TURN` and `dropping` in the PACE tail, skill §17 saying "hand
  over at PACE" again, and that sentence removed in each language.
  ⚠ Two traps that script now documents, both of which make a mutation look like a pass: an
  anchor containing `\n` matches nothing in this repository's CRLF files and the case is
  SKIPPED; and the whole of `test_guards.py` aborts on the known state-directory log-size
  comparison BEFORE reaching the prose pin, so the skill mutations drive
  `case_burn_figure_never_winds_down` directly. The pin was still proven through the whole
  file, on the third attempt, once that neighbour was quiet.
- `README.md` updated on both language sides, and a stale threshold in the same block fixed
  along with it: it said PACE defaults to 85% and STOP to 93%, where the real defaults are
  `soft_pct_5h` 75 and `hard_pct_5h` 85 - and its 90% example is already a STOP.

⚠ **The `SPENT in ~N min` burn line is a SEPARATE issue and is not in this release.**
See `Memory/tasks/20260914-124312-burn-line-read-as-a-stop-signal/`.

---

## 0.60.0

**Only one session's resume survived on a machine; every session now has its own.** Every
artefact of the mechanism was keyed to the MACHINE - one `resume.json`, one OS task name, one
auto-arm spawn mark, one failure marker, and the "is anybody alive?" test - so the second
session to arm silently took the first one's slot. **Measured 2026-09-17:** three different
sessions held that one slot inside three hours, and one record carried one session's task
folder together with **another** session's working directory - that alarm would have run in
the wrong repository.

- **The record is `<state>/resume/<session>.json`.** ⛔ **Deliberately NOT in `state/`:**
  `prune_state()` sweeps that folder by age, and a resume can be armed against the SEVEN-day
  window - so with `state_keep_days` set low the record dies while its OS task is still
  registered, and the alarm wakes to `RUN-ABORT`.
- **The OS task is `ClaudeDispatchGuardResume-<dir8>-<session>`.** `dir8` hashes
  `normcase(realpath(state_dir))`, so two state directories cannot collide on one name, and
  spelling the same directory two ways cannot make it fail to recognise its own tasks.
- **The arming session id is PASSED, not guessed.** `do_arm` fell back to "the newest
  `state/*.alive`", and that function's own docstring says the guess is wrong when two
  sessions are live - precisely the case this feature exists for.
- **The spawn floor is per session too.** This was the second half of the single-slot bug:
  even with a record and a task name each, a machine-wide 300 s floor still blocked a second
  session's arm outright.
- **The fire-time test asks only whether the session that ARMED it is awake.** It used to ask
  whether ANY session was, and `heartbeat()` stamps before any branch - so the answer is yes
  whenever any session exists, including the headless `claude -p` a resume itself spawns, for
  up to three hours. ⛔ **A safety property is given up:** a resume may now start while you
  work in a different session. Deliberate, and approved by the owner - keeping it costs the
  entire feature on a one-machine setup. The bounds are the screen line printed when it arms,
  `resume.py --cancel`, and the fact that a resumed run works in its OWN recorded task folder
  and cwd.
- **A takeover line in the handoff stands a resume down.** A session picking up somebody
  else's task writes `⛔ TAKEN OVER <timestamp> by ...` into that `HANDOFF.md` immediately;
  the alarm reads it and stands down if it is newer than the arm. ⚠ The timestamp is IN THE
  TEXT, never the file's mtime - `git checkout/pull/stash/merge` set mtime=now on every
  tracked file, so an mtime rule would let one `git pull` stop every armed resume on the
  machine. ⚠ Unparsable, missing or older than the arm: it RUNS. Redoing work wastes a
  window; refusing to run loses it.
- **One failure marker per session, and all of them are announced.** Two resumes failing in
  one night left ONE message: the second write overwrote the first and the reader deleted it.
  The message now also names WHICH task stopped.
- **Reaping:** a record and its task go once the alarm time is past the whole retry window AND
  the scheduler no longer holds the job. ⛔ It probes only names it already holds (~115 ms
  each) and **never enumerates the machine's tasks** - measured at 3.7-6.8 s against 489 tasks,
  under a 15 s SessionStart timeout, and **a hook that times out FAILS OPEN**: housekeeping
  would have disabled enforcement.
- **The uninstaller enumerates by prefix.** It queried one fixed name, so after the rename it
  would have left every per-session task registered - the exact hazard its own header names.
- **Every handoff must say WHO the session is.** A resume wakes a fresh `claude -p` with a new
  session id (**never** `--resume`: ~95k tokens/MB at zero cache read), so the successor can
  only keep a name this file gives it. `handoff_warnings()` says so when neither a session id
  nor a role appears. ⚠ A warning, never a refusal.
- **Two pre-existing defects fixed alongside:** a POSIX `--cancel` ran `atrm -a` and deleted
  EVERY `at` job the user had, including jobs this plugin never created - it now removes only
  the recorded job number, and `atrm -a` moved behind an explicit `resume.py --cancel --all`.
  And the scheduled command carried no `--dir`, so anyone using `$CLAUDE_DISPATCH_DIR` had an
  alarm that fired against the DEFAULT directory.
- **An upgrade does not lose an armed alarm:** a pre-0.60 record is moved under the session id
  it already records; one WITHOUT a session id is ⛔ **left alone** and reported by `--status` -
  inventing a name for somebody's armed alarm is worse than saying it is theirs to clear.
- ADR: `Memory/tasks/20260917-132015-parallel-per-session-resume/` (two adversarial review
  rounds; round 1 REJECT with five blockers, round 2 judged all five resolved and found four
  more). Nine mutations killed, and an existing check caught a defect this change introduced -
  the migration sat at the top of `main()`, so `resume.py --selftest` migrated a LIVE record in
  the real state directory.

---

## 0.59.1

**The state/ directory grew unbounded; it is now reaped.** Every session leaves a set of
per-session markers in state/ (`.start`, `.branch-*`, `.skill-seen-*`, `.warned*`,
`.handoff-written`); they are dead the moment the session ends. `prune_state()` reaped only a
few kinds and missed the bulk - `.branch-*` alone was 179 of 322 files. It now sweeps ALL of
state/ by age with only two carve-outs: `.alive` is bounded by count, and `.slot*` is never
touched (live concurrency state with its own minute-scale reclaim). A marker kind added later
is covered automatically instead of being missed the same way.

- **`state_keep_days` is configurable, default 7 days** - shipped so every install applies it
  and keeps cleaning, not just this one machine.
- ⚠ It is a SAFETY margin: a live session's `.start` is the switch that keeps its brake ON, so
  the window must exceed the longest a single session can run. 7 days is that margin.
- ⚠ DELETE-SAFE like `history_keep_days`: a string, a negative, 0 or null keeps EVERYTHING
  (coerced by `usage._days()`, not listed in NUMERIC_KEYS).
- Selftest covers the age sweep across kinds, recent-kept, `.slot*` untouched, the `.alive`
  count bound, and delete-safety; three mutations killed (age check, `.slot` exception,
  delete-safe). Dry-run on the real folder: 170 files >7d swept, 132 recent kept.

---

## 0.59.0

**Near a reset with the budget surviving, the brake no longer PACE/STOPs.** The old rule read
only the fixed thresholds, so a window about to reset with headroom to spare was paused anyway -
in the data, 89% of pauses were wasted, and near the reset (<=60 min) 100% of paused rows
survived. A projection layer now RELAXES a PACE/STOP to GO near a reset when the whole-window
burn rate says the remaining budget survives to the reset. It only ever loosens; it never adds
caution.

- **The rate is WHOLE-ANCHORED (`pct / minutes since the window opened`), not a short trailing
  rate.** The reason is hard: the per-tool-call brake runs `level()` = `verdict(cheap=True)` while
  the display runs the full `verdict()`, and the two MUST produce the same word - a trailing rate
  needs a history parse the cheap path cannot afford. Whole-anchored needs no history, is never
  None, and is account-safe by construction. Measured (`ab_rate.py`) it recovers one MORE wasted
  pause than `max(whole, trailing)` at zero added danger. This deviates from the ADR's
  `max(whole, trailing)`; see `Memory/tasks/20260916-143157-projection-stop-rule/REVISION-whole-anchored.md`.
- **Per-window ceiling and horizon.** 5h: do not trust a projection beyond 60 min from reset;
  never relax at or above 95%. 7d: NO horizon constant (the whole-window rate self-scales); never
  relax at or above 99% - 99 is the minimal backstop that lets the owner's approved case (7d 98%
  left, near reset -> GO) fire.
- **The NET zone when a STOP is relaxed.** The main session keeps working, but: a resume is armed
  automatically, the agent is asked to rewrite HANDOFF.md every ~10 min, and a NEW dispatch (a
  sub-agent) is REFUSED. The main session finishing its own sequential list is not a new dispatch.
  A sub-agent would burn the budget the relaxation counts on and is not covered by the armed
  resume, so it is blocked.
- **Default `soft_pct_5h` changes 70 -> 75.** Every install's PACE point moves up with it.
- Retires `_soften_near_reset` and `near_reset_min` (the old 20-min one-level soften, a cruder
  special case of this projection); adds a `SEVEN_DAY_SECONDS` constant and the keys `relax_margin`
  (1.5), `relax_horizon_min` (60, 5h only), `relax_ceiling_5h` (95), `relax_ceiling_7d` (99).
- `usage.py --selftest` gains a cheap/full word-AGREEMENT grid (the check `level()`'s docstring
  promised but that did not exist) plus a "the projection never TIGHTENS" invariant. All five
  fail-open guards are mutation-killed (ceiling, horizon, survives, cheap/full divergence,
  tighten). The gate's NET guards (resume arms, resume not stood down) are mutation-killed too.
- ⚠ Falsifiable reconsideration: a WALL-HIT (a relaxed window that then reached the cap before
  reset) is logged; any hit -> tighten (raise margin, lower a ceiling); a clean period -> loosen
  (lower margin). Ships at a conservative margin 1.5 first. The ADR (two adversarial review
  rounds) is in `Memory/tasks/20260916-143157-projection-stop-rule/`.

---

## 0.58.4

**Usage froze during a long FOREGROUND agent, and the brake failed open.** A supervisor that
dispatches ONE long sub-agent and waits fires no hook of ours and writes no ~/.claude.json
until the agent returns. Both of the watcher's liveness sources (`state/*.alive` and
~/.claude.json) go stale mid-run, so the watcher crosses `idle_after_min` (default 15) and
PAUSES - during exactly the stretch that is still spending tokens. ⛔ A frozen number reads
LOW, so the brake fails OPEN during the heavy run it exists to govern.

⚠ This is not fixed by lengthening or shortening the API interval. The 120 s floor is measured
(60 s drew 429s and went blind), and a longer interval only makes the number older and lower.
The missing thing is not frequency - it is a signal that says work is still happening.

- `last_heartbeat_min()` gains a THIRD source: an in-flight dispatch slot (`state/*.slotN`).
  The gate writes it when a dispatch STARTS and removes it on that dispatch's PostToolUse, so
  an open slot is proof work is happening NOW with no hook in between. The watcher keeps its
  NORMAL 120 s cadence - it never polls faster, so it cannot spend the endpoint's ~5-call budget.
- ⛔ Capped at `slot_ttl_min` - the same clock `claim_slot()` uses to reclaim a dead slot. A
  dispatch that dies before its PostToolUse stops counting past that age, or one crashed
  dispatch would keep the watcher polling all night, the failure `idle_after_min` exists to
  prevent (`Memory/tasks/20260902-082020-stale-slot-after-a-failed-dispatch/`).
- ⚠ Returns 0.0, not the slot's age. An open, non-stale slot means work is happening NOW; its
  age is how long the agent has run, not how long since anyone worked. Feeding the age back
  would make a 20-minute agent read as 20 minutes idle and pause anyway.
- Ceiling stated up front: this removes a FALSE pause, it does not make the number live. The
  best during a long agent is still 120-150 s stale, not 2 minutes.
- ⚠ PRECONDITION: it only helps a session running `usage.py --watch` (the VS Code task) or the
  statusline - that watcher IS the timer this un-pauses. With neither, the only refresh path is
  `keep_clock_running()`, which fires from the gate hook and is silent during the agent, so the
  number still freezes. `usage.py --watch` is the repair.
- `usage.py --selftest` isolates the new source (both existing sources stale, only the slot as
  variable). Two mutations were measured to fail it (source removed - an open slot reads idle;
  cap removed - a dead slot counts for ever). True BACKGROUND dispatch is unaffected: it is
  already forbidden by `dispatch-protocol` refusal #2, because it escapes accounting.

---

## 0.58.3

**0.58.2's own text told the reader to delete a paragraph its own check requires.**
`unattended-work` §17 said `dispatch-protocol` "holds the one live copy of the rule", while
`case_burn_figure_never_winds_down` asserts that **all four** skill files mention the figure.
Following that sentence and deleting §17's paragraph fails the check - an instruction that
trips the guard.

- Reworded: `dispatch-protocol` carries the full rule with its measurement, §17 carries its
  scope line, and both have to stay. Both languages.

---

## 0.58.2

**The `SPENT in ~N min` line stopped agents at 20% of the five-hour window.** The owner
reported agents reading that burn figure as "usage is nearly gone", arming a resume and
winding down - while the verdict said GO.

⛔ **The defect was in the prompts, not the code.** The brake reads the percentage and never
this figure - the owner's decision of 2026-08-29 (`Memory/notes/SHELVED-burn-meter.md`:
「GO / PACE / STOP 派工或剎車都不參考這個值」), pinned by a check in `usage.py`. But from
0.56.2 to 0.58.1 the skills said "N is your budget ... write the handover BEFORE it runs out"
and "STOP for a new wave" - **prose enforcing exactly the rule the code refuses to enforce**,
and prose is the half that actually reaches the agent.

⚠ **And the line fires at the START of a window, not the end.** The rate is anchored at the
window's own open, so a young window makes any spend look steep. Measured 2026-09-14: at
**10% used, 10 minutes in** it prints `SPENT in ~90 min`; the **same 10% at 45 minutes in**
prints nothing at all. The ⛔ is loudest exactly where the headroom is largest.

- Both skills rewritten: **N answers exactly one question - does the block I am about to START
  fit inside N?** Handing over, writing `HANDOFF.md` and arming a resume are triggered by the
  WORD (PACE / STOP) and by nothing else. At GO you keep working, however small N is.
- `unattended-work` §17 **moves** the usage rule out of "Handover when context runs short". It
  was filed under a handover instruction, and that placement was doing work no rewording could
  undo. `dispatch-protocol` now holds the one live copy.
- ⭐ **The zh-TW files never carried the bad rule**, so a grep for the English phrasing read
  clean across half the repository. Both languages now carry the same tightened rule; the drift
  is closed.
- `test_guards.py` gains `case_burn_figure_never_winds_down`: none of the four skill files may
  contain any of six phrasings that actually shipped, and a file that discusses the figure must
  state the "at GO you keep working" scope. Three mutations were measured to fail it (the
  English phrasing restored, the required sentence removed, the Chinese phrasing restored).
- ⚠ `usage.py` is untouched. The line still hangs a ⛔ off a GO verdict beside "Headroom
  available" on the same line - raised with the owner, not acted on.

---

## 0.58.1

**0.58.0's Bash rule counted a READ as a write.** The round-2 code review measured it through
the real hook process: "the command contains `HANDOFF.md` and a `>` anywhere" recorded a folder
from `cat …/HANDOFF.md 2>&1`, from `> /dev/null`, from a `>` inside a grep pattern and from a
sentence in a heredoc - and one Stop at PACE armed a finished task again (the mtime failure
through a narrower door). The live 0.58.0 gate on the reviewer's own session recorded a fake
folder name from a heredoc in its report.

- The Bash rule is now: `>` or `>>`, optional spaces and one quote, then IMMEDIATELY a path
  ending in `HANDOFF.md`. `test_guards.py` asserts six read / mention / variable shapes record
  nothing and the quoted and heredoc write shapes record; the mutation (old rule restored) fails
  at "a Bash command that does not write HANDOFF.md was recorded".
- When a GO prompt cancels the alarm, the CANCELLED line now reaches the screen
  (`systemMessage`); 0.58.0 gave it to the model only.
- `state/<sid>.warned` and `state/<sid>.handoff-written` are pruned by age like `.start`; they
  never were.
- Docs: the PROTOCOL gaps row, ADR ⟨R2b⟩, one stale comment.
- ⚠ Residual, named and not closed: the record holds a folder NAME, so a same-named folder in
  another tree or `HANDOFF.md.bak` can satisfy it.

---

## 0.58.0

**The resume is now armed by the hook when the turn ends, not by the agent remembering.**
On the afternoon of 2026-09-02, two dev machines, same plugin version: one session wrote its
HANDOFF.md at PACE and then dispatched a reviewer - the auto-arm lived on the Agent `PreToolUse`
path, so it was armed; the other obeyed PACE ("no new wave"), wrote its HANDOFF.md and ended the
turn - the arm code never ran, the STOP text asked it to run `resume.py --arm` by hand, it did
not, and it later confirmed the omission. ⛔ **A step that depends on an agent remembering is
not a step.** ADR: `Memory/tasks/20260902-142400-auto-arm-on-stop/ADR.md` (one adversarial
review round; the owner had decided).

- `hooks.json` subscribes to `Stop`. When a turn ends at PACE or STOP and the task root holds a
  HANDOFF.md **written after this session started** (mtime ≥ the session stamp, ≥ 200 chars), the
  gate arms the resume itself and puts one line on the screen: armed for `<folder>`, wakes after
  the reset, cancel with `resume.py --cancel`. It never blocks the turn; when it does not arm it
  prints nothing.
- `UserPromptSubmit` at PACE / STOP runs the same step, so a handoff written after the warning is
  armed on the next prompt.
- ⛔ **"Written this session" is RECORDED, not inferred from a clock.** The first version used
  "mtime ≥ the session stamp", and the code review measured `git checkout` handing every tracked
  `Memory/tasks/*/HANDOFF.md` mtime=now: one Stop at PACE armed a **finished** task's folder
  (`fresh=3`, the newest-dated one - exactly the guess `maybe_auto_arm()` refuses). Time is a
  proxy that pull / checkout / merge can move. The gate already sees every Write/Edit `file_path`
  and every Bash command on `PostToolUse`, so it now records which task folders' HANDOFF.md this
  session wrote (`state/<sid>.handoff-written`); the candidates are exactly those folders, then
  `handoff_state()` (present, ≥ 200 chars, mtime ≥ stamp). ⚠ A Bash write whose path hides in a
  shell variable is not seen (the file tool is the documented route); unseen means nothing armed
  and a log line - the safe direction. Several usable → the newest, logged as
  `written=N usable=M session=`; ⛔ no session stamp → nothing and `AUTO-ARM-STOP-SKIPPED no
  session stamp` (ADR review B-2); no recorded write → nothing and a log line.
- ⛔ One row of `stand_down_resume()`'s verdict table changed: **a PACE prompt now KEEPS the
  alarm; only GO cancels.** It used to cancel on GO or PACE; with the turn's end arming at PACE
  the code review simulated a 20-turn PACE session and measured **20 arms, 19 cancels, three log
  lines per turn and an "ARMED" line on 19 of 20 prompts**. PACE is not "the window reopened
  early" - it IS the closing window - and the alarm is inert while the session lives (`do_run()`
  stands down on a live session). Result: one ARMED line at the first PACE turn end, silence
  after (de-dup), one CANCELLED line when GO arrives. A successful cancel still clears the 300 s
  spawn-floor file (a GO → PACE return inside five minutes needs it). ⚠ Consequence stated: a
  person who finishes at PACE and leaves gets one wake after the reset that reads a handoff
  describing finished work - the same exposure STOP has today; the screen line and
  `resume.py --cancel` are the bound.
- Checks left behind (`test_guards.py::case_arm_on_stop`; `subprocess.Popen` and
  `resume.do_cancel` are recorders, so no real OS task is created or deleted): a HANDOFF.md fresh
  by mtime that this session never wrote → silent, logged `no HANDOFF.md write observed`; a Write
  `PostToolUse` records the folder, a Bash redirect records too, an unrelated Write does not; GO
  silent; `Stop` at PACE → the newest RECORDED folder, said on screen, logged `written=2
  usable=2`; once per target; recorded-but-stale / thin → silent and logged; no stamp → silent
  and logged; a PACE prompt arms too; the start-time cwd decides the scan root; a PACE prompt
  keeps the alarm; a GO prompt cancels it and clears the floor; the next PACE turn end re-arms.
  Five mutations in progress.md.
- ⚠ What this change cannot see: `Stop` does not fire on a user interrupt (the next prompt
  covers it); two sessions on one working tree each arm only what they themselves wrote (the
  record is per session); the `Stop` hook is awaited - measured through `run.sh` at about
  **1.0 s** per turn end, the same as every other hook call this plugin makes.
- Needs Claude Code 2.0.56 or later, the existing minimum; the `Stop` event is present in that
  build (measured).

---

## 0.57.0

**The burn-rate history mixed two accounts, and nothing afterwards could tell them apart.**
Measured 2026-09-02: two Claude accounts' five-hour windows reset **0.081830 s** apart, the
history filter's tolerance is one second (and `stamp()` rounds to the second anyway), and a
history row recorded no account - so rows from both accounts landed in one bucket. The live
history was already mixed that day: thirteen rows in one five-hour window whose seven-day value
took three different numbers, which one account cannot do. It was lucky: the new account sat
HIGHER, so the rate stayed plausible (0.600 %/min shown, 0.653 from the post-switch rows
alone); lower would have gone negative and silently blanked the gauge, much higher would have
shown a large false rate with nothing saying so.

- **Every history row now carries `acct`**: `cachedUsageUtilization.accountUuid` from
  `~/.claude.json` - it sits beside the numbers Claude Code cached itself, so nothing has to ask
  "who is signed in". ⚠ A label only, never the numbers (that block's `fetchedAtMs` measured
  twenty-one minutes stale). Unreadable is `null`, never a guess. ⛔ `userID` is NOT the
  account - same machine, two accounts: `userID` identical, `accountUuid` different. It tracks
  the machine.
- **`_burn_rate()` refuses to mix**: a row is kept only when its `acct` is known, the current
  account is known, and they are equal. Unknown on either side drops the row. Legacy rows have
  no `acct` and are dropped - correct, not a regression. ⚠ **The blank is accepted**: after a
  switch the gauge reads `--` for up to `burn_window_min` (10 minutes by default). That is the
  honest answer and it beats a wrong number. It is not softened by falling back to unlabelled
  rows - that fallback IS the bug.
- **A switch is said once**: `token_usage.json` carries `acct` too, and when two consecutive
  fetches have KNOWN, DIFFERENT ids one line `ACCOUNT-SWITCH <8>.. -> <8>..` goes to the
  state-directory `dispatch_gate.log`. Unknown → known is not a switch; one switch is one line.
  Otherwise a blank gauge and a broken gauge look the same on screen.
- Checks left behind (`usage.py --selftest`): the collision itself as a fixture - two accounts,
  resets 0.08 s apart, rows from both in one file, the rate computed from A's rows only (A alone
  1.000 %/min; mixed would be 3.500, a wrong NUMBER rather than a blank so the mutation check can
  see it); an unlabelled row is dropped; a blank rather than a wrong rate when nothing usable
  survives; every new row is labelled; a switch is logged once. Mutation-checked: with the
  account filter removed it fails at `rows from two accounts were mixed into one rate: got 3.500
  %/min, expected 1.000`; with the `acct` write removed it fails at "every new row carries the
  label".
- The pinned check "no burn figure reaches GO / PACE / STOP" still passes unchanged.
- ⚠ "`--` for up to `burn_window_min`" holds for the default **trailing baseline** only. With
  `burn_window_min` 0 (or inside the first `burn_window_min` minutes of any window) the baseline
  is the window's own start `(opened, 0)` and no row is consulted, so a switch shows a number:
  correct for the account signed in now, but not a blank.
- ⚠ What this fix cannot see: the label is only as fresh as Claude Code's own write of
  `cachedUsageUtilization` - a fetch made before that write is labelled with the PREVIOUS
  account, is kept, and can move that account's rate for up to `burn_window_min` (the review
  measured one such row moving B's rate 0.249 → 0.555 %/min). With `$ANTHROPIC_TOKEN` set the
  numbers belong to the token's owner, whom the profile does not know, so the label is
  "unknown" and the gauge blank on the trailing baseline (the same decision `_account_ids()` makes; the review's one
  BLOCKING finding, fixed in this version). Under `CLAUDE_CONFIG_DIR` the label follows it while
  the credentials path is fixed at `~/.claude/`, so the two can come from different profiles
  (pre-existing; named here, not changed). Old history rows never gain an `acct` and are not
  repaired (owner's decision); the Fable / scoped-window logic is untouched (owner accepted the
  current behaviour 2026-09-02).
- README (both languages): the example history row shows `acct`.

---

## 0.56.2

**The 0.56.1 refusal that names the slot holder could take the refusal down with it.** The
review of 0.56.1
(`Memory/tasks/20260902-082020-stale-slot-after-a-failed-dispatch/agent-01-adversarial-review.md`)
measured it: with `slot_ttl_min` large enough, `time.localtime(started + ttl * 60)` inside
`held_slots_note()` raises `OSError(22)`, and that call sat inside `deny()`'s argument list -
so `main()`'s outer handler swallowed it, the process exited 0, and stdout was empty.
⛔ **A hook that prints nothing has approved the call.** The log said `DENY(slots-full)`; the
dispatch went through. The words added to make the refusal safer were the words that made it
disappear.

- The note now goes through `safe_held_slots_note()`: any exception becomes an empty string
  plus one gate-log line `HELD-NOTE-FAILED <exception>`. The refusal always prints; the note
  is the optional part. When the note is blank the refusal says so - "the holder could not be
  listed, the gate log has a HELD-NOTE-FAILED line, the slot still clears itself N minutes
  after it was claimed" - instead of "at the time shown above" over three empty lines.
- ⛔ **A second hole of the same class, found by this version's review and closed here: a
  wrong TYPE in `slot_ttl_min` also let the dispatch through.** `"abc"`, `null`, `"30"` and
  `[30]` made `claim_slot()` raise `TypeError` at `cfg["slot_ttl_min"] * 60` - earlier than
  the note, before any refusal - so the process printed nothing and the dispatch was allowed;
  `false` or a negative number reclaimed every slot on every dispatch, which is the
  concurrency limit switched off. `gate_config()` now type-checks the three numeric keys
  (`slot_ttl_min`, `approval_ttl_min`, `max_slots`): a string that parses is kept, anything
  else falls back to the default, and the gate log gets one `CONFIG-IGNORED(<key>=<value>)`
  line per read for as long as it stays wrong. ⚠ `max_model_price` is deliberately NOT in
  that list: it has its own parsing (a model name is accepted, `null` switches the check off,
  a typo fails open with `MODEL-PRICE-LIMIT-UNKNOWN`), and `test_guards.py` pins all three.
  ⛔ Round 2 of the review measured one more: `max_slots` = `1.5` - a positive number that is
  not whole - made `range(1.5)` raise `TypeError` on both the claim and the release path: with
  a concurrency approval in place the dispatch was ALLOWED, and no slot was ever released again.
  `max_slots` must now be a whole number, else the default plus a log line; the lifecycle check
  drives one `PostToolUseFailure` through the real process under `max_slots: 1.5` and requires
  the slot to be released.
- ⭐ The `dispatch-protocol` skill gains a paragraph: the `--verdict` line also says "at the
  current rate the window is SPENT in N min, M min BEFORE it resets". N is the budget - fit
  the remaining work into it and write the handover before it runs out; do not compute it, act
  on the number the line prints. (Asked for by the owner on 2026-09-02, because that reading
  saved this very release once.)
  `test_slot_lifecycle.py` fires six bad values through the real hook process; each must be
  `deny` and the live slot must survive. Mutation-checked: with the type check removed it fails
  at `FAIL-OPEN: ... slot_ttl_min='abc'`.
- `--selftest` gains a case: with `slot_ttl_min = 1000000000` the bare `held_slots_note()`
  must raise `OSError` (or the check injects nothing), and the wrapped one must return blank
  and leave that log line. Mutation-checked: with the `try` removed it fails, and the failure
  text is `OSError: [Errno 22] Invalid argument`, not an `AssertionError`.
- `Tools/Debug/test_slot_lifecycle.py` gains a step: while slot0 is held, write
  `{"slot_ttl_min": 1000000000}` into the sandbox `config.json`, fire one more dispatch
  through the **real hook process**, and require the decision to still be `deny` and the log to
  hold `HELD-NOTE-FAILED`. ⚠ `None` from the process IS the fail-open, so it is asserted by
  that name before the decision is read. Mutation-checked: with the `try` removed it fails at
  `FAIL-OPEN: the gate printed nothing with slot_ttl_min huge - the dispatch is allowed`.
- ⛔ **Minimum Claude Code version: 2.0.56** - the first build that knows
  `PostToolUseFailure`. An earlier build meeting one unknown event name silences **every**
  hook of that plugin (the review measured it with a minimal pair on 2.0.30 / 2.0.55 /
  2.0.56). Declared in `README.md` (both languages) and in `plugin.json`'s `description`.
  `install.py --status` (which is what `/dispatch-guard:status` runs) now reads
  `claude --version`: below 2.0.56 it prints ⛔ and OVERALL reads not live; unreadable or
  missing is "unknown" - never a crash, never a false OK. `test_install.py` keeps the
  comparison honest: 2.0.55 → OLD, 2.0.56 → OK, 2.1.258 → OK, garbage / empty / no `claude`
  on PATH → UNKNOWN.
- `PROTOCOL.md` line 95 now agrees with line 42: the gate does register
  `PostToolUseFailure`, but that branch only releases the slot and records `FAILED:` in
  `progress.md`; the wind-down still does not fire there.
- The residual gap is stated wider: not only "the whole turn dies" - an `Agent` call with an
  invalid `subagent_type` fires **neither** terminal event while the turn carries on. Both
  cases wait out `slot_ttl_min`.
- Known and NOT fixed here (recorded as its own task in
  `Memory/tasks/20260902-103321-slot-fail-open-and-account-mixing/progress.md`):
  `test_resume_cancel.py` writes 703 bytes into the real state log, which lands in
  `test_guards`' window, so the **first** `test_all.py` run can show 11/12 and later runs are
  clean.

---

## 0.56.1

**"1 sub-task is already in flight" now says which one, how old it is, and when it clears.**
Measured 2026-09-02 on another machine: the first dispatch died to an API 529, its
`PostToolUse` never ran, so its slot was never released; every later dispatch was refused;
`ListAgents` showed ZERO agents alive; and the session - reading the record as stale, which
it was - **deleted this plugin's own enforcement state by hand.**

That slot would have been reclaimed on its own after 30 minutes (`slot_ttl_min`), but the
refusal never said so. ⇒ **A wait with no visible end reads as a broken gate.**

- The refusal now lists every held slot: its description, the time it was dispatched, its age
  in minutes, and the wall-clock minute the gate reclaims it.
- It says plainly that a dead dispatch is not stuck - wait for that minute and dispatch again
  - and ⛔ **never delete a slot file to get past the refusal**: deleting a live one hands the
  same slot to two dispatches.
- ⭐ **And the root cause was not only the wording: a FAILED tool call fires
  `PostToolUseFailure`, not `PostToolUse`.** The plugin subscribed only to the latter, so
  **every failed dispatch** held its slot for the full 30-minute TTL - not just the reported
  529. Measured 2026-09-02 against Claude Code 2.1.251 with a probe hook: one failing Bash
  call produced `PreToolUse` and `PostToolUseFailure` carrying the SAME `tool_use_id`, and no
  `PostToolUse` at all.
  ⇒ `hooks.json` now subscribes to `PostToolUseFailure`; the gate releases the slot on it and
  writes one `FAILED: <error>` row to `progress.md`.
- ⚠ The remaining gap, stated: if the whole turn dies (the API error kills the parent session
  rather than the tool call), no event fires and the slot waits out `slot_ttl_min`. That is
  the case the refusal text above is for.
  ⚠ **(Added in 0.56.2) It is not the only such case.** An `Agent` call with an invalid
  `subagent_type` fires **neither** terminal event while the turn carries on (measured
  2026-09-02). Both cases wait out `slot_ttl_min`.
- New check `Tools/Debug/test_slot_lifecycle.py`, wired into `test_all.py` (now 12): it drives
  the gate as real subprocesses through allow → held → refused BY NAME → released on failure →
  allowed again.
- The reclaim, the TTL and the atomic claim are unchanged.

---

## 0.56.0

**The ADR that passed three rounds is implemented.** Its central judgement: a warning is
advice a model can ignore, so the plugin's guarantee against a usage limit must be an action
the gate takes itself - arming a resume - and that arming must never depend on the model
having done something first.

- ⭐ **The wind-down now fires from the path EVERY tool call crosses.** Measured 2026-08-31:
  183 Read, 172 Write, 36 Bash, **zero Agent calls**, and no user prompt in the burn window -
  while the two places it used to fire from were a dispatch and a user prompt. The gate
  received every one of those calls and returned early. `USAGE(` appears **zero** times in
  every gate log on that machine.
- ⛔ **It is COMPOSED with the branches that were already there, not inserted in front.** A
  hook prints ONE object and each branch returns its own, so going first would have skipped
  `cmd_guards.after_command` (which records the branch `guard_commit_branch` enforces
  against) and `note_skill` (which writes the marker `require_skills` refuses dispatches on).
- ⚠ **Once per level per AGENT, keyed by `agent_id`.** A sub-agent's payload carries the
  parent's `session_id` - and so does its `transcript_path`, so neither tells them apart.
  ⭐ The harness supplies `agent_id` for exactly this purpose and says so.
- ⭐ **A resume is armed even with no dispatch: the gate writes its own handoff** into
  `<state>/handoffs/<session>/`. ⛔ **Into the plugin's state directory, never the owner's
  repository** - `repo_root()` follows the shell's `cd` in a marker-less tree, so "one file"
  would have been N files in N directories, none pruned. ⚠ It carries a banner saying no
  agent wrote it, and that banner is load-bearing: measured, a 390-byte stub passes every
  mechanical check, so **nothing else distinguishes a stub from a real handoff**.
- ⛔ **Round 3's blocker: `os.chdir` could lose the whole resume, silently.** It sits at
  `resume.py:610` and every failure handler is at `:687`-`:697`, so a target that no longer
  exists raised `FileNotFoundError` straight past them - no `resume_failed.json`, no retry,
  no cancellation, and the one mechanism whose purpose is to say "it failed at 03:40" never
  ran. ⇒ Guarded, falling back in order to the session's cwd, the task folder, and the
  handoff's own directory, logging which it used.
- ⭐ **`--arm` records the SessionStart cwd, not the one at STOP.** The payload's cwd follows
  the Bash tool's `cd`; the wrong one wakes the work in the wrong tree, silently.
  ⭐ `<sdir>/state/<sid>.start` already existed and is already pruned, and nothing had ever
  read its content.
- ⭐ **The arming trigger is one function, `arm_trigger()`** - so the next judgement (the
  NO-DATA problem) changes one place and nothing else.
- ⚠ **Honest gaps, written into PROTOCOL.md**: `PostToolUse` does not fire for a FAILED tool
  call, which is why the note is on `PreToolUse`; and nothing prunes `<state>/handoffs/`.

---

## 0.55.0

- ⭐ **One space after the verdict icon; the timestamp side stays flush.** An emoji occupies
  TWO cells and the terminal draws it into the second, so `16:31:41🟢5h` put the glyph over
  the `5`. ⚠ A space *before* it would undo what the flush icon was for; a space after costs
  one column and fixes the collision.
- ⛔ **`_bar_col()` counted CHARACTERS, not columns**, so a head carrying the icon reported a
  position one to the left of where the eye sees the bar - while `_second_row_indent()`
  compares it against `_visible_len()`, which counts columns. ⇒ They disagreed by exactly the
  icon's extra cell, and the alignment check said "not aligned" about a row that was.
- ⭐ **The word `SLEEP` becomes 💤**, the same width as the verdict dots. ⭐ That REMOVES a
  special case rather than adding one: a word needed a space on each side to stay readable; a
  two-cell glyph sits exactly where every verdict icon sits.
  ⚠ The font worry was real and is settled by MEASUREMENT. This repository had recorded that
  an emoji can simply fail to draw - `7️⃣` rendered as nothing and `🔥` as a coloured blob -
  which is why the verdict states are geometric. ⇒ The owner printed 🟢 ⚪ ⚫ 💤 🌙 side by
  side in the terminal that has to draw them and all five rendered. That test beats the
  inference; ⚫ stays the geometric fallback.
- ⭐ **New `usage.level()`: the verdict WORD only, and cheap.** Measured on one machine:
  `verdict()` **28.99 ms** against `level()` **0.471 ms** - **62x cheaper**, same word.
  ⛔ It is a PARAMETER, not a second implementation: the thresholds, the reset arithmetic and
  the seven-day rule are subtle enough that two copies would be two chances to disagree.
  ⚠ The first attempt gated the whole block and so skipped the threshold computation too,
  which made it return GO for every input. Only the two expensive calls are skipped, and
  **both together**, because both re-parse the history through `_burn_rate`.

---

## 0.54.1

- ⛔ **`resume.py`'s log landed where nobody could find it.** 0.52.1 gave the gate's logger a
  second, unmovable destination and missed resume.py's own - which writes to `os.getcwd()`,
  meaning wherever the scheduler happened to start it. ⇒ Every `ARMED` and `RESUME` line went
  somewhere the rest of the record is not. Found by review.
- ⛔ **And it wrote to the FIRST destination that worked, not to both.** The loop returned on
  success, so the second destination was a fallback rather than a copy - ⚠ and the docstring
  said "and to a fallback" while the tuple held one element, so there was no fallback either.
  **A copy that only appears when the other fails is not an audit trail.**
- ⚠ **The check's own failure message was fixed too.** The first version opened the file
  directly, so the mutation it caught produced a `FileNotFoundError` traceback rather than a
  sentence - and grepping for `AssertionError` missed it, which is exactly how a caught
  mutation gets recorded as an uncaught one. ⭐ A check whose failure has to be decoded is a
  check somebody misreads.

---

## 0.54.0

Three measurement defects, all found by the owner watching the row, and all the same
mistake: **"I cannot tell" and "I measured zero" were the same answer.**

- ⛔ **The burn gauge went blind during a quiet stretch - exactly when it had something to
  say.** `_burn_rate()` ended with `if rate <= 0: return None`. Measured 2026-09-01 12:48:
  the baseline row (12:37, 32%) was right there, the live value was 32%, the delta was 0 ⇒
  "unknowable" ⇒ dashes. ⭐ **Zero is a measurement, not an absence.** Only a FALLING
  percentage returns `None` now - that is genuinely unknowable (a window turned over inside
  the baseline, or a stale reading compared against a live one). A quiet stretch draws a
  **full bar and `.00%`**, and a full bar already means "the window resets before you run
  dry".
- ⚠ **`burn_triple()` and `_burn_part()` each collapsed 0 and None back together** (`if rate
  else 0`, `if rate:`). ⇒ Both now test `is not None`, or the distinction would be undone one
  function away from where it was made.
- ⭐ **History gains a heartbeat row.** A row used to be written only when a number MOVED, so
  a quiet stretch wrote nothing - and a gap has two causes the timestamps cannot tell apart:
  nothing was spent, or **nothing was watching** (machine off, client closed). The quota is
  account-wide, so another seat may have spent through the gap. ⛔ That case **under-states**
  the rate, which is the dangerous direction. ⇒ A row at least every `burn_window_min`, so a
  gap becomes evidence recorded by the passage of time rather than by an event somebody had
  to catch. ⚠ Bounded: at worst one row per ten minutes, and `history_keep_days` already
  prunes whole files. ⭐ This fix was argued for **by the code's own comment before it
  existed**, which ended "Not built".
- ⛔ **A freshly reset window turned yellow.** The WARN tier was `pct > time_pct` with no
  deadband - and just after a reset `time_pct` is near zero, so the **first percent spent**
  turns the bar and the dot yellow. Measured minutes after the seven-day reset: 1% against
  0.48%, and a seven-day clock advances 0.0099%/min, so one percent stays yellow for about a
  hundred minutes. ⇒ New `colour_warn_margin_pct`, default **5** points. ⚠ Points rather than
  a ratio, because a ratio against a near-zero baseline is what broke. The two tiers above it
  catch a window that is simply high; this one exists only for the early and middle stretch.
- ⭐ All three mutation-checked, each with its own failure message: `AssertionError(None)`,
  `the heartbeat is not firing`, `4 points ahead is inside the deadband`.

---

## 0.53.2

- ⛔ **The bare-filename rule produced a false alarm, on the owner's screen.** A review
  prompt contained the sentence "write a `HANDOFF.md` into the owner's repository, unasked" -
  prose **about** creating a file, not an instruction to create one - and the guard warned
  that the sub-agent had lost its report. ⚠ A false alarm spends the only budget this guard
  has: trust.
- ⭐ **The fix is an exclusion list, not deleting the rule, and that is measured:** across
  this repository's own work orders the bare-filename branch finds **five genuine reports**
  (`agent-01-implement.md` and friends) against this one false positive. Deleting it would
  trade five for one.
- ⚠ **The exclusion applies only to the BARE-filename branch.** `Create
  Memory/tasks/x/HANDOFF.md` names a path and is a real instruction, so it still counts; a
  bare `HANDOFF.md` in a sentence has nothing to disambiguate it. The list is `HANDOFF.md`,
  `PROTOCOL.md`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`, `AGENTS.md` - documents this
  repository talks about constantly, and never a per-sub-task report.

---

## 0.53.1

- ⛔ **A regression from 0.52.1, found by the owner: the checks wrote into the REAL state
  directory.** Since 0.52.1 the gate log also goes to `usage.state_dir()`, and
  `dispatch_gate.py --selftest` runs the real decision paths - so **every suite run filed 45
  `DENY(ultracode)` lines into the owner's own log**. The owner asked "but this session does
  not have ultracode on?" and was right: those lines were never theirs.
- ⚠ **A check that pollutes the evidence it exists to protect is worse than no check.**
  `--selftest` now redirects the state directory to a quarantined temporary one.
- ⛔ **The redirection goes at the ENTRY POINT, not inside `selftest()`**, and that is
  measured rather than assumed: half of that function runs **after** its own `try/finally` -
  including the ultracode block that produced the lines. A redirection scoped to the `try`
  would have missed exactly them.
- ⭐ The new check resolves the real state directory in a SUBPROCESS, because `load_gate()`
  replaces `usage.state_dir` on the imported module - which is what every other case needs,
  and what would have hidden this. Mutation-checked: remove the quarantine and it fails with
  "a shipped --selftest wrote into the REAL state directory: 108 bytes".

---

## 0.53.0

- ⛔ **The most confidently wrong sentence this plugin printed is gone**: `7d 89% but it
  resets before this 5h window ends - IGNORE, not a constraint`. It told the owner to ignore
  the only window that could stop the work.
- ⚠ **That rule asked the wrong question.** It asked whether the window would still be there;
  ⭐ the question is whether its **headroom** would last. Measured 2026-09-01 on the owner's
  own account: 7d at **89%**, 11% left, **71 minutes** to its reset, burning 0.30%/min - so
  the headroom was gone in **37** minutes.
- ⛔ **And the old rule was a cruder copy of something that already existed.** "This number
  is about to be wiped, so forgive it" is exactly `_soften_near_reset()`, which weighs the
  same idea per window and by how close the reset really is. ⇒ Deleted rather than repaired:
  the window binds whenever it has not turned over, the thresholds decide whether it is high
  enough to matter, and softening decides whether an imminent reset forgives it.
- ⭐ **The resume's target is fixed with it, and that half can be measured in minutes:** with
  5h at 0%, 7d at 99% and the 7d resetting in thirty minutes, the old behaviour armed the
  resume for the five-hour reset **two hours** out - **90 minutes** after the thing actually
  blocking the work had cleared. It now waits for the 7d reset.
- ⚠ **The residual edge, stated rather than hidden:** softening is a threshold on TIME
  (`near_reset_min`, 20) and not arithmetic, so a window inside that window which would still
  be exhausted first is softened by one level. ⭐ The old rule erred by ignoring the window
  entirely; this one errs by one level.
- ⚠ **Nothing in the five-hour window's own arithmetic changed.** The owner proposed that 5h
  should adopt the 7d's reset time, then withdrew it on their own reasoning - and the data
  agrees: across **six** measured 5h resets the 7d never moved, so the two windows are
  independent and 5h's projection and marker must use 5h's own reset.

---

## 0.52.1

- ⛔ **The gate log is written twice now, and the second copy is the one to read.**
  `repo_root()` walks up from the payload's `cwd` for `CLAUDE.md`, `AGENTS.md` or `.git`; a
  project carrying none of the three falls through to the cwd itself - which the Bash tool's
  `cd` moves between calls. ⚠ Measured 2026-09-01: one session's log arrived as **four
  fragments in four directories**, each with a stray `.claude/` beside it, and the hour that
  mattered looked empty in the one place anybody would look.
  ⇒ Every line also goes to `<state>/dispatch_gate.log`, which never moves.
- ⭐ **This is the precondition for everything that comes next.** Without one log that cannot
  move, "the guard never fired" and "the guard fired somewhere else" are the same picture -
  and that is precisely the failure this plugin exists to prevent.
- ⚠ The two destinations are independent: one failing does not silence the other. ⭐ The
  per-repository copy stays, because it is where a person looks first.
- ⚠ `usage.state_dir()` can return nothing, and `os.path.join(None, ...)` raises TypeError
  from inside the logger - which would take out the one call every failure path in this
  module relies on. Guarded; the module's own `--selftest` reached that state.
- ⭐ Mutation-checked: drop the state destination and the check fails with "the state copy
  missed the line". It also asserts that a **moved root** does not cost the fixed copy.

---

## 0.52.0

- ⭐ **Five changes to the row, all owner-specified (2026-09-01):**
  1. **The verdict icon moves between the timestamp and `5h`, flush, with no space on either
     side**, replacing the two spaces that used to separate them. ⚠ But **while idle that
     position carries the WORD `SLEEP`, not a glyph** - `07:26:12SLEEP5h` is unreadable, so a
     word keeps one space either side. The instruction did not cover that case and following
     it literally would have broken the idle row.
  2. **Each window's reset time now sits in brackets after its own remaining time**:
     `21% 4h11m(16:29)`. ⚠ There used to be one time at the end of the whole row - two
     remaining times and one clock time, with nothing saying which window it belonged to.
  3. **The seven-day window carries a weekday only when it does not reset today**: `(13:29)`
     today, `(Wed 14:11)` tomorrow. ⚠ The five-hour window never carries one - it cannot
     reach tomorrow.
  4. **The burn rate drops its `/m`** and reads `.30%`. ⚠ **The unit is per minute and now
     lives only in the documentation.**
  5. **The two trailing spaces stay.** ⛔ They are not padding - they keep the terminal's
     cursor block off anything worth reading, and the check asserts the bytes.
- ⚠ **One measured aside: the reset times on screen were never wrong.** The owner expected
  the five-hour window to read 1h12m like the seven-day one; the API itself returns two
  different times (5h → 15:59:59, 7d → 12:59:59). ⛔ **The owner's other point stands** -
  the brake does fire at the wrong time - but the fault is the seven-day `IGNORE` rule, not
  the display. That is handled separately.

---

## 0.51.5

- ⭐ **`Ctx` becomes `CT` - two letters - and that ends it.** The owner's decision, and it is
  better than either of the previous two versions: `CT ` occupies three columns before its
  bar, exactly like `5h ` and `7d `, so the segment lands in column 3 **whichever row it is
  on**. ⇒ The space stays, always, with no row count and no arithmetic.
- ⛔ **`_tighten_extras()` and its regex are deleted.** 0.51.4's "give up the space only on a
  second row" logic no longer needs to exist. ⚠ **Four columns cannot be aligned to three** -
  that was the actual problem, and both earlier versions worked around it instead of solving
  it.
- ⚠ **Both failures stay in the record** (0.51.2 padded the first row and the harness trimmed
  it; 0.51.3 dropped the space and the label touched its own bar on one row) and both are
  still asserted in the checks, so neither can come back.
- ⭐ **The statusline and the VS Code watcher task are the same code** (`_line_parts`), so this
  reaches both, and both were measured: the statusline puts both bars in column 3, the
  watcher both in column 13 (its timestamp owns the columns before that).
- ⚠ README follows in both languages - the example rows and the table's column name.
  `longCtxCost` is untouched: that is a harness identifier, not this label.

---

## 0.51.4

- ⭐ **The space after `Ctx` is given up only when there IS a second row.** 0.51.3 removed it
  unconditionally, so on a terminal wide enough for one row it read `Burn ... Ctx░░░░` - the
  label running into its own bar. ⚠ Mid-line that space is doing real work: it is the only
  thing separating the label from the bar. ⇒ Kept on one row, given up on two, because only
  a second row needs that column to buy alignment.
- ⭐ **The test is arithmetic and names no segment**: "is this bar exactly one column right of
  the one above it, and is there a space to give up?" A new second-row segment needs nothing
  added.
- ⚠ **The space is removed at ROW-ASSEMBLY time, not when the segment is built** - the builder
  does not yet know how many rows there will be. And the indent is measured AFTER tightening,
  because it must be computed from the string that will actually be drawn.
- ⚠ **If removing the space does not land the bar in the column above, it is not removed.** A
  segment that gives up its separator for nothing is worse than one that keeps it.
- ⭐ Mutation-checked in both directions: never tighten and the two-row check fails with
  columns 3 and 4; always tighten and the one-row check fails with "the one-row form lost the
  space".

---

## 0.51.3

- ⛔ **0.51.2's fix never reached the screen.** That version padded the first row by one
  column. ⚠ **The plugin really did emit it** - `lead=1` in the installed 0.51.2's own
  output - and **Claude Code trims leading whitespace off a statusline row before drawing
  it**. A measured fix and a working fix are not the same thing.
- ⛔ **No character can stand in, either.** Every Unicode space is category Zs and a
  JavaScript `trim()` removes all of them; a zero-width character occupies no column.
  ⇒ Nothing leading can ever align anything here.
- ⭐ **So the second row is made narrower instead: no space between `Ctx` and its bar.**
  `5h ` puts its bar in column 3, and `Ctx` running straight into its bar lands in column 3
  too - aligned, and with **neither row starting with a space**, so the trim cannot touch it.
- ⚠ **The watcher is unchanged.** Its timestamp already pushes the first row's bar right of
  `Ctx`, so the pad stays on the second row there (measured: both bars in column 13).
- ⛔ **`_second_row_indent` is back to padding only the second row, with the reason the first
  row cannot be padded written into it.** Keeping that branch would be worse than not having
  it: it is silently discarded while reading as though alignment were handled.
- ⭐ The check now asserts both that the two bars share a column and that neither row starts
  with a space. Mutation-checked: put the space back after `Ctx` and it fails with columns
  3 and 4.

---

## 0.51.2

- ⭐ **The second row's `Ctx` bar lines up with the first row's** — done the way the owner
  specified: one space in front of `5h`. ⛔ **Padding can only push RIGHT.** `Ctx ` needs
  four columns before its bar and `5h ` needs three, so padding only the second row can
  never align them - the pad would have to be minus one, and it was clamped to zero.
  Measured in the CLI: the first row's bar sat at column 3 and the second row's at column 4.
  ⇒ Whichever bar sits further left is now the one that moves.
- ⚠ **The first row's pad comes out of its own width budget.** Added after the fit, it would
  make the row one column wider than the terminal - and one column too many wraps, which is
  the single thing this whole area exists to prevent.
- ⚠ **A one-row line never gains that space** - it has nothing to line up with - and the
  watcher is unchanged: its timestamp already pushes the first row's bar right of `Ctx`, so
  the pad stays on the second row there.
- ⛔ **A real trap fixed on the way past: `selftest()` had two locals named `_rows`**, which
  shadowed the module function of the same name for the whole function - so the new check's
  call raised `TypeError: 'list' object is not callable`. Renamed.

---

## 0.51.1

- ⛔ **A YAML block-list `tools:` produced a WRONG ANSWER, not silence.** `tools:` in
  `.claude/agents/<name>.md` has two legal spellings. The inline `tools: Read, Write` was
  always read correctly; the block list - `tools:` then indented `- Write` lines - was not:
  the old pattern skipped the newline and captured only `- Read`, so an agent **holding
  Write** was reported unable to write, warning about a perfectly good dispatch. ⚠ Silence
  would have been acceptable here; a wrong answer is not. Measured: `tools:` gave `'- read'`
  and `False`; it now gives `'read, write'` and `True`.
- ⚠ **A bare `tools:` with nothing under it returns `None` (silent), not an empty string.**
  An empty string reads as a tool list containing nothing - so, cannot write, so warn - but
  it declares nothing at all, which is unknown.

---

## 0.51.0

- ⭐ **0.49.0's written rule is a hook now.** New switch `guard_agent_report_file` (default
  on), two halves, ⛔ **neither of which ever refuses**:
  - **`PostToolUse` — the load-bearing half.** The files a prompt tells its sub-agent to
    CREATE are resolved before the dispatch and stashed in its slot, then `stat`ed when the
    agent returns. A missing one produces a note to the model and a line on the screen.
    ⭐ It needs no knowledge of any agent's tool list, so it cannot go stale — and it catches
    what the `PreToolUse` half never can: an agent that **could** write and simply did not.
  - **`PreToolUse` — a cheap early warning** when a read-only `subagent_type` is paired with
    a prompt telling it to create a file. ⭐ **An unknown type says nothing at all**: silence
    is the right answer for a type nobody here has seen, and a guess is not.
- ⛔ **Read-only types are matched by NAME, not by a rule derived from tool lists, and that is
  the load-bearing choice.** `Explore` is declared as "all tools except Agent, Artifact,
  ExitPlanMode, Edit, Write, NotebookEdit" — which leaves it holding **`Bash`**. A tool-list
  rule would therefore call Explore able to write and would have **missed the exact incident
  this guard exists for**. The type is read-only by *instruction*, and an instruction is not
  visible in a tool list. ⚠ `codex:codex-rescue` holds only `Bash` and is deliberately absent
  from the table: it writes through the shell, so flagging it would be a false alarm.
- ⚠ **`Edit` does not count as being able to create a file.** Edit changes a file that already
  exists; "create `<path>` as your FIRST action" is precisely the instruction it cannot obey.
  That is why `statusline-setup` (Read, Edit) is in the read-only snapshot.
- ⭐ **A project's `.claude/agents/<name>.md` `tools:` line beats the built-in snapshot**,
  because it is the live truth for that name in that repository and the snapshot is a guess
  from another day.
- ⛔ **The first version's prompt-reading could not see its own incident — the adversarial
  review knocked it down with its own example.** It scanned line by line, and that incident's
  work order writes `**Your FIRST action:** create` on one line with the path on the NEXT.
  Measured against this repository's 18 real work orders, the old rule saw **two**. ⇒ The
  verb now carries forward 200 characters **across a line break**, stopping at the end of the
  sentence or after one line break, whichever comes first — and that stop is what keeps the
  extra reach from becoming a false-alarm machine. A bare filename (`Create agent-01-implement.md`) resolves against the dispatch's own task folder.
  ⭐ **Re-measured: 19 paths, every one a genuine report file, no false positives**, and 17
  of the 18 work orders are now seen.
- ⚠ **Verbs are matched as WHOLE WORDS.** The stems `creat`/`writ`/`append` also fire inside
  `creative`, `rewritten` and `appendix`, and then name whatever `.md` the sentence happened
  to mention as the agent's lost report.
- ⚠ **Two more wrong paths, both measured:** work orders elide a long prefix as
  `.../Memory/tasks/...`, and joining that onto the repository root produced a path that can
  never exist — so a report that WAS written read as missing; and a bare `.md` with no stem
  produced `<task folder>\.md`, which can never exist either. Both fixed, each with its own
  check.
- ⭐ **Silence is asserted, not assumed.** Four no-alarm cases: a read-only type asked only to
  READ, a Bash-only type, an unknown type, and a path outside the task root. ⚠ A guard that
  fires on everything is a guard nobody reads. Both halves are mutation-checked — drop the
  `os.path.exists` test and the "file present stays silent" case fails; drop the `PreToolUse`
  condition and the Explore case fails.

---

## 0.50.0

- ⛔ **The `fetch_seconds` floor is back to 120 — the experiment is over.** 0.44.0 lowered it
  to 60 to measure the cited "~5 requests per token" figure. ⭐ **It ended the way its own
  stop rule said it must:** measured 2026-08-31 at `fetch_seconds` 60, owner-reported — three
  HTTP 429s in ten minutes (08:42:59, 08:47:30, 08:52:01). ⇒ The floor is 120 again, anything
  smaller in a config is clamped **up** to 120, and the clamp says so on stderr.
- ⭐ **The two measurements together are the answer; either one alone misleads.** At 120 s: at
  least 26 successful calls in 100 minutes, no 429 anywhere. At 60 s: a 429 within minutes.
  ⇒ The "five calls" figure really is out by roughly an order of magnitude, but the limit is
  **not absent** — it sits between those two intervals and is still unknown. ⛔ Do not read
  the 26 successful calls as permission to go faster; that is the reading this run refuted.
- ⚠ **The self-check now asserts 120 as a LITERAL, not as `FETCH_FLOOR_SECONDS`.** With the
  constant on both sides the check agrees with whatever floor somebody types in — including
  the 60 that drew the 429s — so it would have stayed green straight through the regression it
  exists to catch. New cases: 30, 60 and 119 must all become 120, and 120 passes through.
- ⭐ The clamp is **mutation-checked**: delete the assignment and the check fails with
  `AssertionError((30, 30))`. ⚠ The stderr warning still prints during that mutation — so
  seeing the warning is not evidence; the assertion is.

---

## 0.49.0

- ⛔ **Every prompt gains a fourth rule: state the `subagent_type`, and the capability that
  prompt needs from it.** Measured 2026-08-31: a round-2 ADR review was dispatched as
  `Explore`, a read-only type. It could not create the report its own first line demanded, so
  it returned the whole review as its final message — and **its verification table and five
  of its findings were permanently lost**, because they sat in an intermediate turn the
  dispatcher never received.
- ⭐ **The write-as-you-go rule is void from the first action for an agent that cannot write**,
  and the failure is **silent** from the dispatcher's side: the summary still arrives and
  still looks normal. ⇒ That dispatch named the model and never the type, so the mismatch had
  nowhere to become visible. The words "needs Write" cannot be written without first reading
  that type's tool list.
- ⭐ **`ls` the file the prompt named when the agent returns** — this is the step that actually
  holds. The failing agent *did* say in its first line that it could not write, and it was
  still missed, because the summary looked normal. A file's absence does not.
- ⚠ **No list of read-only types is written into the skill** — the same reason the prices are
  not. Agent types are user- and plugin-defined (`.claude/agents/*.md`, SDK `agents`), so a
  snapshot shipped in a skill rots and then lies.
- ⛔ **This release is a written rule, not a hook.** The gate reads neither `subagent_type` nor
  whether the demanded file appeared, and PROTOCOL.md's "NOT enforced" table now says so.

---

## 0.48.0

- ⭐ **The end of the watcher row is rearranged as the owner specified:** **one** space before
  the dot (it was two), then a space and the **seven-day reset time**, then **two** spaces.

  ```
  ... Burn ▓▓▓▓▓▓▓░░░ .55%/m 2h16m 🟢 Tue 13:00␣␣
  ```
- ⭐ **No field name on the time.** A reader learns once that `Tue 13:00` is the weekly reset,
  and a `7d ` label would cost three columns on a row that drops parts from the right.
- ⛔ **The two trailing spaces are not padding - do not tidy them away.** The terminal parks
  its cursor on the last column and draws a block there; over the dot or over the time that
  block is unreadable. ⇒ The check asserts the BYTES rather than the intent, because a
  trailing-whitespace cleanup would break the display and nothing else would say so.
- ⚠ **No seven-day window means no time, never the word `None` on screen** - and the two
  trailing spaces survive, because what they protect is the cursor, not the time.
- ⚠ The time is uncoloured and sits outside the colour reset on purpose: it is a fact, not a
  state, and colouring it would make it argue with the dot beside it. ⭐ `%a` runs in the C
  locale here (Python does not call setlocale at startup), so it reads `Tue` rather than a
  localised weekday - measured, not assumed.

---

## 0.47.0

- ⛔ **The watcher no longer reads "our hooks are dead" as "you went home".** Measured
  2026-08-30: `.alive` frozen at 1225 minutes on a machine in continuous use, the watcher
  asleep for 20 hours, and `install.py --status` printing `OVERALL : everything is live`
  throughout. The cause was `installed_plugins.json` pointing at a deleted install directory,
  so `${CLAUDE_PLUGIN_ROOT}` expanded to nothing and every hook silently failed to fire.
- ⭐ **"Is anybody working?" now reads two sources, whichever is newer**: the gate's own
  `state/*.alive`, and the mtime of `~/.claude.json`, which Claude Code writes whether or not
  any hook of ours is wired. ⭐ **The recorder happened to capture the failure itself**: across
  the 22 minutes before the hooks were repaired — `.alive` over 1000 minutes old, so provably
  dead — `~/.claude.json` was written nine times and never got older than **3.71 minutes**.
- ⭐ **When the two disagree, `HOOK?` appears beside the clock.** ⛔ In `head`, not beside the
  verdict dot, and that was measured: `_cut()` trims from the right and the dot is the
  rightmost thing on the line — at 25 and 30 columns it is DROPPED and the row comes back
  shorter than the terminal with nothing saying anything was suppressed. Anything in `head`
  survives every width.
- ⛔ **`resume.py` is fixed too, and its failure direction is the opposite and worse.** When
  the signal dies the watcher merely goes quiet; the scheduled resume decides nobody is
  present and **runs the work anyway**, underneath somebody who is typing. Wired only into the
  stand-down call site (which passes no `session_id`), and it can **only ever make the resume
  MORE likely to stand down, never less**.
- ⛔ **Two candidate signals rejected, both for reasons only measurement could give:**
  - `projects/*/*.jsonl` (the transcript) is written at TURN boundaries, so a twenty-minute
    turn writes nothing for twenty minutes against an `idle_after_min` of 15 — the same defect
    in a new coat.
  - `~/.claude/backups` is a **rotating, pruned ring of five files**: the newest survivor can
    itself be old, so its age is not the age of the last write. A signal whose meaning changes
    when a cleaner runs is not a signal.
- ⭐ **`$CLAUDE_USER_CONFIG` and `$CLAUDE_CONFIG_DIR` point the second source elsewhere.**
  ⛔ An environment variable rather than a constant is not a preference: `test_usage_watch.py`
  starts the watcher through `subprocess.Popen`, where a monkeypatched module constant does
  not cross the process boundary. **Measured** before the seam existed: against an empty
  temporary state directory `last_heartbeat_min()` returned 0.68 minutes — the age of the real
  `~/.claude.json` — so **no fixture could express "an idle machine"** and four assertions
  became unwritable or passed through the wrong branch.
- ⭐ New check `case_dead_gate_beside_live_person`, in which the two sources **disagree**, so
  only the new one can produce the result. ⚠ The existing control `case_active_keeps_drawing`
  ages both sources to zero and therefore cannot tell which kept the watcher awake — measured,
  it passed against a build whose second source did nothing at all. ⭐ The new check
  immediately caught a real display defect of its own: the `DRAW` pattern anchored on the
  clock, so a row carrying `HOOK?` counted as **no draw at all** and reported "drew 0 times".
- ⭐ Three adversarial review rounds, all REJECT, seven blocking findings all fixed.
  `Tools/Debug/test_all.py` 11/11; six mutations, all killed. ADR and all three reports in
  `Memory/tasks/20260830-163713-heartbeat-second-signal/`.

---

## 0.46.0

- ⭐ **The Burn gauge's CELLS and its COLOUR are now two independent signals.** Both used to
  be computed from the same `ratio` — two visual channels carrying one number, one of them
  wasted, and it produced the unreadable "full bar, yellow" combination.
  - **Cells** (unchanged): will the budget outlast this reset?
  - **Colour** (new): how fast am I burning, as a multiple of **clock speed** (100 ÷ window
    minutes = 0.333 %/min, the pace that finishes the window exactly as it resets).
- ⭐ **The default bands 1.00× / 1.75× / 2.25× were FITTED, not picked.** The owner asked for
  red 10% / orange 15% / yellow 25% / green 50% of the time and for the multiples that produce
  it. Measured over real history (two five-hour windows, 298 minutes with a rate) they give
  **49 / 29 / 14 / 7**, and they are the best set a quarter-multiple search finds.
- ⭐ **All three edges are configurable**: `burn_x_yellow` / `burn_x_orange` / `burn_x_red`.
  ⛔ Three separate scalars rather than one list, and that is forced by existing code:
  `config()` copies a value from disk only when it is an `int` or `float`, so a list under a
  known key would be **silently ignored** and the reader would get the defaults while
  believing otherwise. ⚠ They must ascend; a set that does not prints a line and **all three**
  fall back — a half-honoured set is a calibration nobody chose.
- ⛔ **Zero cells is forced to red whatever the rate says.** Zero cells is `ratio < 0.05`:
  measured at remain=119 min it covers burnout 0-5 minutes, and returning to a full bar from
  there needs a **24× to 119×** slowdown, or is impossible. ⇒ No achievable change of pace
  alters the outcome, so "should I slow down?" has no answer that helps — and in a column
  where empty already means DANGER, an empty bar wearing green says the opposite of the truth.
- ⚠ **The price, accepted explicitly by the owner: a glance at the colour alone no longer
  decides anything.** Full bar + red is "burning hard, but the window just opened — no action
  needed"; short bar + green is "already crawling, and slowing further will not save it".
- ⛔ **The bands are coupled to `burn_window_min`.** Measured: at 15 and above red **never**
  fires; at 5, 15-16% of the time has no rate at all. Hence 10. Change that dial and
  `install.py --status` tells you what it cost.
- ⭐ New `Tools/Debug/burn_band_fit.py` reads the **configured** edges and reports their
  achieved shares against your own history, with a verdict. ⚠ It ships here rather than in the
  task folder because the ADR's reconsideration criterion needs a command that can actually be
  run — a task folder is archived as a unit.
- ⭐ Two adversarial review rounds, both REJECT, five blocking findings all fixed: an empty bar
  painted green, a false "no new wiring" claim, F5's false "only 10 produces all four colours"
  (5 does too), B1's reason being untrue for five of six states, and the omitted release
  mechanics. ADR and both reports in `Memory/tasks/20260829-133237-burn-two-signals/`.
- ⭐ Seven mutations, all killed, control passing. ⚠ The four old assertions were **rewritten,
  not deleted** — measured, only the FIRST of them fails after the split; the other three go on
  **passing for a new reason**, so the suite would have gone green while guarding nothing.
  `Tools/Debug/test_all.py` 11/11.

---

## 0.45.0

- ⭐ **A WARN state, and it is colour only.** The dot and the bar turn yellow as soon as the
  five-hour bar's fill passes **its own ┃** — you are spending faster than the clock.
  🟢 GO, 🟡 WARN, 🟠 PACE, 🔴 STOP, ⚪ no data yet.
  ```
  13:20:00  5h ▓▓▓▓▓┃░░░░ 51% 2h29m 7d ▓▓▓▓░┃░░░░ 40% 2d23h Burn ────────── --  🟡
  ```
- ⛔ **WARN never reaches `verdict()`, deliberately.** `dispatch_gate.py` tests the verdict
  word against literal tuples in **four** places (`not in ("GO", "PACE")`, `not in ("PACE",
  "STOP")`), so a fifth word would **silently change what the brake does**. The owner's
  instruction was 只變色不做任何處理 — colour only, no handling — so WARN is derived at the
  display layer by `_state()` / `display_state()`, the same route `SLEEP` already takes.
  ⚠ It can only turn a green dot yellow; it never softens a real PACE or STOP.
- ⭐ **The bars and the dot now share one palette**, so either one answers the same question.
  The two upper tiers still read `colour_warn_pct` / `colour_alarm_pct` (70 / 85 by default,
  matching the verdict); WARN has no threshold key because the ┃ marker IS the condition.
- ⭐ **A zero unit is no longer printed.** `0h32m` is `32m`, `3h0m` is `3h`, `4d0h` is `4d`.
  ⚠ It is always the SMALLER unit that vanishes: dropping the `3h` from `3h0m` would read as
  three minutes.
- ⭐ **The enforced fetch floor drops from 120 s to 60 s; the default is still 120 s.** The
  floor and the default are now different numbers. ⛔ Not a tuning change — it exists so the
  "~5 calls per access token" claim can be MEASURED, having rested entirely on somebody else's
  documentation. Measured 2026-08-29 at a 120 s interval: at least 26 successful calls in 100
  minutes, `fetch.log` never created at all, and no 429 anywhere in the state tree. ⇒ The
  figure is out by roughly an order of magnitude. ⚠ The stop rule sits above
  `FETCH_FLOOR_SECONDS`: a 429 inside the first hour puts it back to 120. The ADR and its
  adversarial review round are in `Memory/tasks/20260829-124223-fetch-floor-60s/`.
- ⭐ **`burn_window_min` default 30 → 10.** Readings arrive in WHOLE percent, so one step over
  a 10-minute baseline is 0.1 %/min against 0.033 at 30 — three times twitchier, and `--` on a
  quiet stretch. ⚠ Safe for one reason only, the same one `_burn_rate()` already states: **no
  burn figure reaches GO/PACE/STOP.**
- ⭐ Six mutations, all killed (the WARN tier in `_state()`, `>` to `>=`, `display_state()`
  overwriting PACE/STOP, the dot coloured by percentage, the `duration()` zero-trim, and
  `verdict()` emitting WARN), with a passing control. ⚠ The dot-colour one **survived the
  first attempt** — the bar beside it happened to be yellow too, so the assertion could not
  tell them apart; it now asserts the escape sits immediately before the icon.
  `Tools/Debug/test_all.py` 11/11.

---

## 0.44.1

- ⛔ **The segment-label icons are withdrawn - they do not draw on the owner's terminal.**
  From the screenshot: the keycap seven rendered as **nothing at all** and the fire came out
  as a coloured dot. ⇒ Two of the four segments lost their label while the width counter went
  on reserving two columns for each. **A glyph a font may not have is not a saving, it is a
  blank.**
  ```
  12:02:02  5h ▓▓▓░░░┃░░░ 34% 1h52m 7d ▓▓▓▓┃▓░░░░ 54% 3d22h Fable ▓▓▓░┃░░░░░ 31% 3d22h Burn ▓▓▓▓▓▓▓▓▓▓ .17%/m 6h36m  🟢
  ```
- ⭐ **Only the verdict dot stays.** Those four are geometric shapes with far wider font
  coverage than an emoji, and the screenshot shows them drawing correctly. PACE keeps 🟠, as
  the owner asked.
- ⭐ **0.44.0 is not withdrawn wholesale.** The one-space separator, the short durations
  (`3d22h`) and the trimmed burn tail (`.17%/m 6h36m`) all stay - those are TEXT, and depend
  on no font having any particular glyph. The row is 119 columns (109 with icons, 141 before).
- ⭐ **`_cols()` stays too.** The dot at the end of the row is itself a two-column character
  and still has to be measured - and it now gets CJK right as well, which this file always
  knew it did not.

---

## 0.44.0

- ⭐ **The whole row is icons now, each one the owner's choice.**
  ```
  11:23:40  🕒▓▓▓░░┃░░░░ 33% 2h6m 7️⃣▓▓▓▓┃▓░░░░ 54% 3d23h 🚀▓▓▓░┃░░░░░ 31% 3d23h 🔥▓▓▓▓▓▓▓▓▓▓ .30%/m 3h43m  🟢
  ```
  🕒 five hours, 7️⃣ seven days, 🚀 the model window, 🔥 the burn rate; the verdict becomes
  🟢 GO, 🟠 PACE, 🔴 STOP, ⚪ no data. The separator goes from two spaces to one, each icon
  sits against its own bar, and the burn tail shrinks to `.30%/m 3h43m` - the leading zero
  dropped only when it IS a zero, since the `1` in `1.20%/m` carries magnitude.
  **The row falls from 141 columns to 109.**
- ⛔ **The verdict icon is display only.** The gate still receives the WORD `GO`/`PACE`/`STOP`;
  a symbol reaching that side would be a value the dispatch logic does not know. The
  substitution happens where the row is assembled and nowhere else - the rule `SLEEP` has
  followed all along.
- ⛔ **The width counter is rewritten, and that is the only dangerous part of this.** It
  counted CODEPOINTS, which is right only while everything is one column wide - `BAR_FULL`'s
  own comment says the blocks were chosen because "CJK would misalign". An emoji is TWO
  columns, and `7️⃣` is three codepoints pretending to be one character (digit + variation
  selector + enclosing keycap). ⇒ `_cols()` now answers three cases: W/F is two, a variation
  selector or combining mark is zero, the keycap mark is one. ⚠ **`_cut()` had to learn
  columns too**, or a 25-column budget produced a 26-column row - measured the moment the
  labels changed. **One column of miscounting wraps the row, and a wrapped row is the one
  thing this watcher cannot repair.**
- ⛔ **And an expiring check is repaired in passing, unrelated to the rest.**
  `test_guards.py` asserted that "a back-dated live table loses to a NEWER seed" - but the
  seed is a file in this repository with a fixed timestamp, so the premise expired 24 hours
  after that capture and the suite then went red on the clock rather than on a defect.
  Measured 2026-08-29: the seed turned 24.09 h old and the suite failed. ⇒ The instant is now
  derived FROM the seed. ⚠ The first attempt moved `now` itself and broke the two assertions
  below it that measure the 24 h interval from it; it is scoped to the one line that needs it.

---

## 0.43.0

- ⛔ **The watcher is back to ONE row, and the terminal decided that.** The owner's last
  screenshot is conclusive: with a full clear before every draw, the VS Code panel **stacked
  three complete two-row draws**, none of them cleared. ⇒ That panel **ignores `\033[2J`
  too**. Against that: before a second row existed, the single line updated in place perfectly.

  | sequence | that panel |
  |---|---|
  | `\r` + `\033[K` | ✅ honoured |
  | `\033[1A`, `\033[H`, `\033[2J` | ⛔ all ignored |

  ⇒ Only the pair that needs no vertical movement works, and that pair rewrites one row.
  **Two rows are not achievable there.**
- ⭐ **The owner chose "one row, with the times shortened so Burn fits".** `duration()` goes
  from `4d-0h-16m` to `4d0h` - past a day the minutes are dropped, because four days out a
  minute is noise and three hours out it is not. The whole line with `Burn` falls from **141
  columns to 129**.
- ⭐ **`_redraw()` now emits `\r` + the row + `\033[K` and nothing else, and asserts on a
  second row** rather than silently drawing half of what it was handed. The byte stream was
  re-captured after the change: no newline and no `\033[` movement anywhere in it.
- ⚠ **`Burn` is still dropped on a panel narrower than 129 columns** - one row means whatever
  does not fit goes from the right.
- ⛔ **And a defect of my own making is repaired: this file held 22 real ESC control bytes.**
  Earlier edits wrote the byte itself where the text meant the four characters `\033`, so
  the CHANGELOG became a file with control characters in it, looking on screen merely like a
  few missing letters. ⚠ Exactly what the rule about reading back the artefact that is
  actually consumed exists to catch.

---

## 0.42.1

- ⛔ **`\033[H` was not enough either, and this time the bytes were CAPTURED to find out.**
  The owner confirmed `0.42.0` was running (PID 31008) and the panel still stranded a row.
  ⇒ Every byte the watcher writes to stdout was recorded:
  ```
  <ESC>[2J<ESC>[H<ESC>[?7l                              opening
  <ESC>[H<CR>row1<ESC>[K<LF><CR>row2<ESC>[K<ESC>[J      each draw
  ```
  **No stray output, no relative move anywhere, order exactly right.** ⇒ What this process
  sends is correct; where that terminal puts `\033[H` is not what it believes.
- ⭐ **So it stops depending on where home is: the screen is cleared before EVERY draw.** A
  cleared screen holds only what this draw put there, so there is nothing left to strand,
  whatever the terminal thinks. ⚠ It costs a full repaint every `--every` seconds - two rows
  on a thirty-second interval, which nobody can see. A watcher redrawing many rows at speed
  would need the careful version back.
- ⚠ **Why that terminal does not treat `\033[H` as row 1 is still unknown.** This release does
  not answer that question; it makes the answer stop mattering - which after four guesses is
  worth more than a fifth. Mutation-checked: drop the per-draw clear and
  `AssertionError('\033[H
a<K>')` fires.

---

## 0.42.0

- ⛔ **No more climbing. Fourth attempt, and the first one made from evidence.** The owner's
  screenshot beside the process list: the running copy is `0.41.5` (PID 3224, started
  `11:01:18`) and the stranded row **is `11:01:18`** — the FIRST draw. Every later redraw is
  clean. ⇒ The cursor was already a row lower than the arithmetic believed before the second
  draw ever ran, and **fixing the arithmetic can never reach that**.
- ⭐ **Absolute positioning instead: `\033[H` and redraw the whole screen, every time.**
  `\033[1A` means "up one row from WHEREVER THE CURSOR IS", which is correct only while
  nothing else has moved it - and inside a VS Code panel that is not this process's to control
  (the `⊙` at the left of the owner's screenshot is the terminal's own decoration). `\033[H`
  is row 1 column 1 of the screen, not a displacement, so it does not matter what moved the
  cursor, how wide the rows were, or how many were drawn last time.
- ⭐ **It is legitimate only because the watcher cleared the screen at startup and owns it.**
  A program sharing a terminal must never do this, and the function says so.
- ⭐ **`\033[J` at the end makes shrinking safe without counting.** It erases from the cursor
  to the bottom of the screen; the old code padded with blank rows, and the padding had to
  know the previous height.
- ⛔ **`_rewrite()` is deleted outright**, along with the `rows` counter it needed. Leaving an
  uncalled relative move in the file is how it comes back. Mutation-checked: put `\033[1A`
  back and `AssertionError('\033[1A
a<K>')` fires.
- ⚠ **The three earlier fixes stay, and none was wasted** — the startup clear (0.41.3), the
  fixed row count (0.41.4) and wrapping off (0.41.5) each remove a real way to strand a row.
  None of them was the owner's.

---

## 0.41.5

- ⛔ **The residue survived the clear (0.41.3) and the fixed row count (0.41.4). Third cause:
  the terminal's own line wrapping.** A row as wide as the panel - or wider - is wrapped by the
  TERMINAL onto two visual rows, and `\033[1A` then climbs one VISUAL row rather than one
  logical one: `
` returns to the start of the wrong row and the top half stays on screen for
  ever. ⭐ This is the original defect the comment at the head of `_watch_line()` describes; it
  simply assumed fitting the row was enough to prevent it.
- ⭐ **The fix: turn the terminal's auto-wrap off (DECAWM `?7l`) while rewriting.** With it off
  an over-long row is truncated by the TERMINAL at the margin and the cursor stays on the row it
  was on - so the climb cannot be wrong however the width measurement turned out.
  ⚠ **Measuring the width can never fix this**: the width can be stale (a resize between
  measuring and writing) or unknowable (`COLUMNS` unset and no tty size). Turning wrapping off
  removes the class instead of guessing better.
- ⛔ **Handed back on exit (`?7h`).** Auto-wrap is the TERMINAL's mode, not this process's; left
  off, the next thing to run there loses its own wrapping. Registered with `atexit`, so a clean
  return, a Ctrl-C and an unhandled error all restore it.
- ⚠ **This is the third attempt at one symptom, and the cause is NOT proved** - the panel's
  width cannot be measured from here. ⭐ A five-second check that settles it: **before updating,
  drag the panel much wider.** If the residue stops, it was wrapping. If it does not, there is a
  fourth cause and this change was wasted.

---

## 0.41.4

- ⛔ **The real cause of the stranded line: the watcher's ROW COUNT changed.** 0.41.3 cleared
  the terminal and the owner's second screenshot still showed it - and showed it clearly:
  `10:30:24` drew **one** row (no burn rate yet), `10:30:54` drew **two**, and that single
  1-to-2 growth left the older row on screen.
- ⭐ **The cure is to remove the transition, not to get the cursor arithmetic right.** That
  arithmetic was already correct and pinned - but it assumes nothing else moved the cursor in
  between, and inside a VS Code panel that is not something this process controls. ⇒ With no
  rate, the gauge is drawn as `Burn ────────── --`, exactly how the statusline already draws
  "not known yet", so there are **always two rows** and no transition to get wrong.
- ⭐ **A second benefit: the gauge no longer says "no data" by vanishing.** It is either a rate
  or dashes; both are visible.
- ⚠ **An old rule is overturned and its reason is gone.** The check used to say a line that
  fits must stay on one row "or every watcher grows a blank second one". Row two is never
  blank now - it always carries the gauge.
- ⚠ **Row two is gauge first, note second.** The gauge is the segment with a BAR, and the bar
  is what row two is aligned by; a note in front of it would leave the rows looking unrelated
  again. ⇒ Too narrow for both and the note is what goes - the same right-to-left rule every
  other row here follows. Mutation-checked: fall back to the old single-row path when there is
  no burn and the check fails at once.

---

## 0.41.3

- ⭐ **The watcher clears the terminal once at startup, so the previous run's line is not
  stranded above the new one.** From the owner's screenshot: a one-row draw from the old
  version sitting above a two-row draw from the new one, which reads as the two-row layout
  being broken. ⛔ **It is not a rewrite bug** — 1-to-2 growth overwrites row one in place
  (`
a<K>

b<K>`, pinned long before this). The stranded line belonged to a DIFFERENT
  PROCESS: a rewriting watcher can only reach the row it starts on, and that line is above it.
- ⭐ **The clear happens only in rewriting mode.** A surface that overwrites its own row has no
  scrollback worth keeping; anyone who wants the history passes `--scroll`, and that path emits
  nothing at all from here. ⚠ The cost is that it takes the task's `Executing task` header with
  it, which is why it is tied to rewriting rather than done unconditionally.
  Mutation-checked: return an empty string and `AssertionError('')` fires.

---

## 0.41.2

- ⭐ **The two rows' bars now sit in one column.** The owner asked for the charts to line up.
  The second row used to be indented by the TIMESTAMP's width, which aligns nothing: `5h` is
  two characters and `Burn` is four, so the bars landed two columns apart and the rows read as
  two unrelated lines. The indent is now MEASURED from the strings (where the first bar glyph
  falls), so a new label needs nothing added here.
- ⭐ **The burn bar is drawn `BAR_WIDTH + 1` wide**, like `Ctx`. The other three carry the `┃`
  marker, which sits between cells and costs them a column; a bar one narrower cannot line up
  beneath them however the row is indented. ⚠ **Column equality does not catch this** — both
  bars start in the same place and end in different ones — so it is pinned separately. Both
  mutation-checked: indent back to the timestamp → `not in one column: 13 vs 15`; width back to
  `BAR_WIDTH` → `AssertionError((9, 'Burn ...'))`.
- ⛔ **A claim from 0.41.0 is withdrawn.** Its comments, CHANGELOG and README all said the CLI
  statusline gets one row and a second would be thrown away. **That is wrong.** `line_rows()`,
  in the same file, had already measured out of the shipped binary that Claude Code splits the
  command's output on newlines and counts them — a statusline MAY be two rows. The real reason
  the statusline does not split is the owner's instruction to leave the CLI side alone. Fixed
  in all three places.

---

## 0.41.1

- ⛔ **`--status` can now say "your watcher is running an older copy".** The owner updated the
  plugin and the display kept drawing the previous version's line. Cause: `claude plugin update`
  **leaves the old directory in place**, and the shim records an exact path and only falls back
  to the newest copy when the recorded one is GONE — so it never falls back.
  ⚠ **Every check was green while that was true**: the task is current (its command carries no
  version), the statusline is current, the recorded path exists. The question nobody asked is
  whether it is the NEWEST one.
- ⭐ **The repair is a NEW Claude session** — not a VS Code restart and not a reinstall. The gate
  repoints the shim at session start. ⚠ Then restart the watcher terminal, because a running
  process does not reload its code. Both sentences are printed under the warning: a warning with
  no move to make is not a warning.
- ⭐ **It reports and never repairs.** `--status` is read-only, and fixing something from inside
  it would make the next run disagree with this one for reasons the reader cannot see.
- ⚠ **Running `--status` from a development checkout does not false-alarm** — the comparison is
  against the INSTALLED copy, not the directory this script sits in. That is the same trap the
  VS Code task check already learned. Mutation-checked: make the comparison always equal and
  `an older shim was not reported` fires.

---

## 0.41.0

- ⭐ **`outlasts reset` is replaced by a time, always.** The owner's instruction: the words cost
  columns and made the reader translate a phrase into a number anyway. It now always reads
  `11h-52m left` — when the burn-out lands at the current rate.
  ⚠ **That time can exceed what the window has left, and that is correct**: resets in `4h-24m`,
  burns out in `11h-52m` means you cannot spend it all. "The reset arrives first" is what the
  full bar was already saying; it did not need saying twice.
- ⭐ **The watcher now breaks after the last usage window and gives `Burn` a row of its own.**
  Also the owner's instruction, and it closes the hole measured in 0.40.7: under 141 columns the
  gauge was silently dropped, so "no Burn" meant either "no data" or "your panel is narrow" with
  nothing on screen to tell them apart. With a row of its own it is always there.
  ```
  09:35:01  5h ░┃░░░░░░░░ 5% 4h-24m  7d ▓▓▓▓┃▓░░░░ 51% 4d-1h-24m  Fable ▓▓▓░┃░░░░░ 31% 4d-1h-24m  GO
            Burn ▓▓▓▓▓▓▓▓▓ 0.13%/m · 11h-52m left
  ```
- ⛔ **The CLI statusline is untouched, as the owner specified.** Claude Code renders one row and
  a second would be thrown away. The break is `always_split`, passed by `_watch_line()` and not
  by `_line()` — both sides are pinned by checks.
- ⚠ **Redrawing two rows in place was already supported.** `_rewrite()` climbs by what the
  PREVIOUS draw put on screen, not by what this one will, and that direction was measured and
  pinned long before this. Confirmed by running `--watch --every 3`: two rows update cleanly.
- ⭐ **The split is forced only when there is a Burn segment to move.** Forcing it always would
  push the note and the model onto a second row on a wide terminal, which nobody asked for and
  which the existing checks pin. Mutation-checked: change `always_split=split` to `False` and the
  new check fails, printing the crammed single row it is there to prevent.

---

## 0.40.8

- ⭐ **`outlasts reset` is explained now.** The README printed those words in an example and
  never said what they meant — the owner had to ask, which is the measurement of a hole in the
  documentation. ⇒ It **races two clocks**: "how long until 100% at this rate" against "how long
  until this five-hour window goes back to zero". `outlasts reset` = the reset arrives first and
  you cannot spend it all; `1h-20m left` = burn-out arrives first.
- ⭐ **The bar is that ratio, not a stock.** Which is why it goes back **up** — slow down and it
  grows. Its colour is inverted too: full is green, short is red, the opposite of every other
  segment where a high number is bad.
- ⚠ And `%/m` is spelled out: percent burned per minute over the **last 30 minutes**, not an
  average of the whole window.

---

## 0.40.7

- ⭐ **"The Burn segment is missing" has an answer, and it was measured: the terminal is too
  narrow.** The owner's watcher showed no `Burn` at all. ⛔ The data was fine — at that same
  moment `burn_triple()` returned `(579, 282, 0.167)` and `_line_parts()` did put
  `Burn ▓▓▓▓▓▓▓▓▓ 0.17%/m · outlasts reset` on the first row. Sweeping the width from 100 to
  190: **below 141 columns it is not drawn.** That line is 141 columns with Burn and 100
  without, and VS Code's bottom panel is often 110–130.
- ⚠ **This is deliberate, not a bug.** `Burn` is the last of the four segments and the first
  sacrificed on a narrow terminal — never a usage bar, because the bars are what the brake acts
  on. The selftest already pins that. ⛔ **But nothing says it was dropped**, and "no Burn" has
  two entirely different meanings: `Burn ───────── --` is "no data yet", an absent segment is
  "too narrow". The README now puts the two side by side, because the screen cannot tell them
  apart.
- ⭐ **No code changed.** The layout rule is deliberate and pinned by a test; what was missing
  was a sentence, not a feature.

---

## 0.40.6

- ⭐ **The install section is rewritten as two routes, both steps only.** The owner's
  instruction: lead with one paste that does everything, then the menu route, and explain
  neither — point at the prose below and let whoever wants it go and read it. ⇒ `## Install`
  is now **A. One paste** and **B. Through the menus**, and every long passage that was there
  is kept below, renamed to `## Reference — what each of those steps does`.
- ⭐ **Route A includes `task.allowAutomaticTasks`, and ends on its own check.** From
  `claude plugin marketplace add` through to `install.py --status`: the plugin, the CLI
  statusline, the VS Code task and the automatic-task permission, in one paste.
  ⛔ Its first line is **run it before opening VS Code** — which wins the race 0.40.4 measured.
- ⭐ **Those lines were RUN before being written down**, not copied from the old section:
  `resolved installPath = ...0.40.0` and `OVERALL : everything is live`.
- ⚠ **Route B says plainly that only step 1 has no menu** — the plugin installs from the CLI.
  Saying so beats sending somebody hunting through menus for something that is not there.

---

## 0.40.5

- ⭐ **Snapshots from BOTH machines confirm the race, and clear Settings Sync and workspace
  trust at the same time.** ⛔ What settles it is the identical starting state: before the
  first open, `tasks.json` read `(no such file)` on **both**. ⇒ "the good machine already had
  the file from sync" is false — it did not have it either.

  | | window opened | hook wrote the task file | gap | outcome |
  |---|---|---|---|---|
  | the one that works | `08:59:19` | `08:59:41` | **22 s** | ✅ started (`watch.alive` 08:59:56) |
  | the one that does not | `08:43:20` | `08:43:55` | **35 s** | ⛔ nothing |

  ⇒ Thirteen seconds. Same mechanism, same starting state, only session-start latency differs.
- ⚠ **The "8 seconds versus 35" in the README was an illustration, not a measurement, and is
  replaced by the pair above.** An illustration that reads as a measurement is exactly what
  this repository refuses everywhere else.
- ⛔ **The `.gitignore` snapshot rule was too narrow.** It matched only `vscode-snapshots/`,
  while a second machine's snapshots arrive under a name of their own (`-working`) — the
  first comparison would have committed somebody else's machine. Now
  `Tools/Debug/vscode-snapshots*/`, verified with `git check-ignore -v`.

---

## 0.40.4

- ⛔ **0.40.3 overstated it, and this release refutes it.** It said the open that creates the
  task "can never run it" — **never is wrong.** Probe D: a clean VS Code launched with
  **no** `tasks.json`, the file dropped in only **after** the log printed
  `RunAutomaticTasks: Trying to run tasks.`:
  ```
  08:58:04.671  Trying to run tasks.
  08:58:04.682  taskNames=[]                                   <- nothing found
  08:58:05.444  updated taskNames=["Claude Usage Watcher"]     <- it ran
  ```
  ⇒ Finding no automatic task, VS Code waits a further **10 seconds**, and a file that
  appears inside them **does** run. ⭐ The honest word is **race**, not impossible.
- ⭐ **That also explains why one machine just works after installing and another does not** —
  the only difference is how many seconds after the window the session starts. Measured on
  one: window at `08:43:20`, the hook wrote at `08:43:55` — **35 seconds, losing by 25**.
  A machine that starts its session in eight wins, and reports no problem at all.
- ⭐ **To win it every time, run the install script from a terminal before opening VS Code.**
  With the file already there no race is run. Both the README and `--status` now say this.

---

## 0.40.3

- ⛔ **The actual cause, and it is not what 0.40.2 said.** The owner took three snapshots and
  the difference is one thing: **on the first open `tasks.json` did not exist yet**
  (`(no such file)`); it is there after that open. And between the first and second open
  **that file does not change at all** — the only difference is that it is already there.
  ⇒ The user-level task file is written by a session too, and a session starts *after* the
  window is up, so **the open that creates the task can never run it**. The second works, and
  every project after that works.
- ⚠ **The workspace-trust finding in 0.40.2 is a real mechanism but not this cause.** Those
  three isolated runs were not wrong — an untrusted folder does silently skip the task — it
  simply was not what bit here. Both are kept: `--status` now leads with the common case and
  keeps the trace-log recipe for when it is *not* that.
- ⭐ **The README claim is corrected.** It said the user-level file solved the FIRST open. It
  solves every project from the second one onward; the launch right after installing it
  cannot cover, for exactly the reason the per-project file could not. That is now stated,
  along with the way to cover it: run the install script from a terminal **before** opening
  VS Code.

---

## 0.40.2

- ⭐ **Measured: what blocks the automatic start is WORKSPACE TRUST.** Three isolated runs,
  one variable each, a clean VS Code via `--user-data-dir` and `--log trace` to read its own
  decision:
  | run | trust | extensions | what the log said |
  |---|---|---|---|
  | A | disabled | none | `taskNames=["Claude Usage Watcher"]` — it ran |
  | B | disabled | **the real extension set** | `taskNames=["Claude Usage Watcher"]` — it ran |
  | C | **default (on)** | none | ⛔ **not one `RunAutomaticTasks` line** |
  ⇒ Extensions slowing startup is **not** the cause — B refutes it. An untrusted folder is,
  and it returns **before** `RunAutomaticTasks` prints its first trace, which is why even
  the log is empty.
- ⛔ **The log recipe shipped in 0.40.1 was wrong and is corrected.** `Developer: Set Log
  Level...` is **too late**: the automatic-task decision is taken while the window starts, so
  raising the level afterwards leaves the log empty (measured — `renderer.log` held nothing
  but `[info]`). The right form is: close EVERY window, then `code --log trace <folder>`.
- ⭐ **New tool, `Tools/Debug/vscode_snapshot.py`.** The owner asked the right question:
  "first open does nothing, second one works" is a claim about a DIFFERENCE, and no single
  reading answers it. It dumps the five places that decide this — three of them SQLite
  databases no editor opens — as plain text, and `--diff` compares two snapshots. ⚠ Take
  them with VS Code CLOSED. ⛔ A snapshot lists every folder that machine has ever opened, so
  it is in `.gitignore` and never committed.
- ⭐ **It carries its own selftest, wired into `test_all.py` (11/11).** A broken comparison
  prints `no difference` — which is also the honest answer on an unchanged machine, and the
  two cannot be told apart by looking. The selftest plants a known change and fails if it is
  not reported.

---

## 0.40.1

- ⛔ **`--status` reported a task under an OLD NAME as no task at all.** It happened the
  hour the rename landed: the screen said `⛔ NOT in tasks.json / No usage terminal will
  open` about a task sitting right there, still `runOn: folderOpen`, still opening a
  terminal. It now gets its own sentence — present, but under the old name — and says what
  is actually wrong with that: nothing which removes tasks by the current name can reach it.
  ⭐ Mutation-checked: disable the branch → `an old-label task did not report as an
  old-label task`.
- ⭐ **When the automatic start fails, it can now say how to SEE why.** Read from VS Code
  1.135.0's shipped workbench bundle: `RunAutomaticTasks` sets its own `_hasRunTasks` flag
  **before** it looks for tasks; finding none it waits **10 seconds** for
  `onDidChangeTaskConfig` and then gives up **for that whole window**; and when the folder
  is not yet trusted it returns **in silence** — while `Tasks: Run Task` asks for trust
  instead. ⛔ Both give-ups are logged at **Trace** and nowhere else, so `--status` now
  hands over the recipe: `Developer: Set Log Level...` → Trace → restart →
  `window1/renderer.log`, search `RunAutomaticTasks`.
- ⚠ **This release does not make the automatic start more likely to work.** That race lives
  inside VS Code and no plugin can reach it. It only turns "nothing happened" into "here is
  the branch it took".

---

## 0.40.0

- ⭐ **The task is now called `Claude Usage Watcher`.** The owner's instruction. VS Code's
  Run Task list, the dedicated terminal's tab, and the quoted notification all follow.
- ⛔ **The old name is not forgotten, and that is the point.** A rename that teaches only the
  writer the new name leaves the old `Claude usage watch` task sitting in `tasks.json` —
  still `runOn: folderOpen`, so every folder open starts **two** watcher terminals, and
  nothing that removes tasks by label can reach the old one again. `LEGACY_TASK_LABELS` in
  `install.py` remembers every name ever written; writing, the is-it-current check, removal
  and `Tools/clean-dispatch-guard.ps1` all match both.
- ⭐ **Mutation-checked.** Drop `LEGACY_TASK_LABELS` from `ours()` →
  `AssertionError: ['Claude usage watch', 'Claude Usage Watcher']` — those two terminals.
- ⚠ **An already-open old terminal does not rename or close itself.** It belongs to the
  previous folder open; reopen the folder, or close it by hand.

---

## 0.39.2

- ⛔ **The EXPIRED sentence is gone too.** The owner's instruction: *"「已過期」也不顯示"*.
  `token_note()` is deleted, so neither display — the CLI statusline nor the watcher —
  reports an OAuth token any more.
- ⭐ **The expiry is still read, and that half must not go with it.** `fetch()` uses it to
  refuse to spend one of the endpoint's five calls on a token the credentials file already
  shows is dead.
- ⚠ **One OAuth sentence can still reach the display, deliberately.** It is `fetch()`'s
  failure reason, arriving by the ordinary failure-reporting route, and **only once the
  stored number has also gone stale** — the moment the figures on screen are wrong. Going
  quiet there is exactly the confident wrong answer this plugin refuses everywhere else.
  Say so if you want that one gone as well.
- ⭐ **The check is mutation-killed.** Put `token_note()` back →
  `token_note() is back - the bar must not report an OAuth token`. ⚠ Pinned by the SYMBOL
  rather than by a rendered line: the statusline and the watcher build their notes
  separately, so a text assertion on one cannot see the other.

---

## 0.39.1

- ⛔ **The OAuth countdown line is gone.** The owner's instruction: *"OAuth 那行不要顯示"*.
  It warned for the last ten minutes of the token's life, and that warning **fixes itself** —
  whichever Claude client is running rotates the token about five minutes before it expires.
  So the ordinary case was a line that appeared, was read, needed nothing, and vanished on its
  own. A note people learn to ignore costs the notes beside it their credibility.
- ⭐ **EXPIRED stays.** A dead token stops the fetch, so every figure on the line reads `--`,
  and that sentence is the only thing on screen that says why. Removing it as well would leave
  an empty bar explaining nothing.
- ⭐ **The check is mutation-killed.** Put the countdown back → `a live token warned: the
  countdown is back`. ⚠ It tests a **live** token with 60 seconds left, which is inside every
  threshold the old warning used, so a countdown returning by any route fails here rather than
  passing on a lucky threshold.
- ⭐ **The watcher names the no-reload route first.** F1 → `Tasks: Run Task` →
  `Claude usage watch` opens it in the window you are already in. ⚠ The automatic start still
  needs a folder open, and **no outside program can trigger it**: the VS Code 1.135.0 CLI has
  no option that runs a task in a window already running (measured against the whole of
  `code --help`). ⇒ The gap is once per MACHINE — after the user-level `tasks.json` is
  written, every later folder open starts it by itself.
- ⛔ **`/dispatch-guard:status` is no longer reported as "Shell command failed".** `--status`
  exits 1 whenever anything is not live, and a `!` command that exits non-zero makes the
  harness print a failure and route the whole report to stderr — a report working exactly as
  designed, reading as a broken command, at the one moment somebody is using it to debug.
  ⚠ An `echo` now follows it: the real exit code is printed and nothing is silenced.

---

## 0.39.0

- ⭐ **The gauge reads the last 30 minutes, not the whole five-hour window.** New key
  **`burn_window_min`** (default 30) sets it. ⚠ **0 = the whole window** - steady, but over an
  hour to notice that the rate changed. ⛔ Below 5 it is raised to 5 **and says so**: a shorter
  baseline cannot resolve a rate from whole-percent readings, so a well-meant `2` would not
  make the gauge twitchy, it would **switch it off for ever**.
- ⛔ **A bug fixed: `_burn_rate` accepted `now` and never read it.** Its end point was the last
  *logged* row, and history rows are written only when a number MOVES - ⇒ an idle stretch froze
  **both** ends and the figure was not being recomputed at all, just redrawn. ⚠ Measured on a
  real window: after 84 quiet minutes the rate read **39% high** and the burn-out time **78
  minutes too soon**. The end point is now `now` and the live `pct`.
- ⭐ **The start point is what was spent `burn_window_min` minutes ago.** A row's value stands
  until the next row (nothing changed, or a row would have been written), so the newest row at
  or before the cut IS the value at the cut. ⇒ The baseline is a true 30 minutes, not "however
  long ago the last row happens to sit".
- ⭐ **The window's own start survives as the anchor where it is valid.** Inside the first
  `burn_window_min` minutes the cut reaches back past the open, and a window opens at 0% by
  definition - so no logged row is needed at all.
- ⛔ **The number is now deliberately twitchy.** `used_percentage` is reported in whole
  percent, so one step over a 30-minute baseline is **0.033 %/min**, and on a quiet window that
  quantum is most of the signal. Measured on real history, a 25-minute baseline swung
  **0.407 → 0.040 %/min** across half an hour in which the whole-window figure moved
  0.150 → 0.137. ⇒ It is safe to be twitchy for exactly one reason: **no burn figure reaches
  GO / PACE / STOP**, and a check pins that.
- ⚠ **Measured live on this machine**: at one instant the last 30 minutes read **0.23 %/min**
  against the whole window's **0.053** - a factor of 4.4.
- ⚠ **One assumption is recorded at the rule itself**: a gap in the history has two causes the
  timestamps cannot separate - nothing was spent (the reading is right), or nothing was
  WATCHING (Claude Code closed, the machine off), and the quota is account-wide. ⇒ The second
  under-states the rate, the dangerous direction. ⛔ A "went to sleep" marker does not fix it:
  the shutdown that matters is the one that does not get to write anything. A **heartbeat row**
  does. Not built.

---

## 0.38.2

- ⛔ **`--status` reported the permission it had just granted as "not set".** A VS Code user
  `settings.json` is JSONC — comments and trailing commas are legal there and `json.load`
  rejects both — and `--status` read it with `load()`, so the whole file came back empty and
  every setting in it read as unset. ⚠ Not a corner case: `allow_automatic_tasks()` **writes
  a `//` comment as it grants**, so from the moment this plugin allowed automatic tasks on a
  machine, that machine reported "⛔ not set" for ever. Measured 2026-08-29 on a second
  development machine: the task was present, current and at user level, `--status` called the
  permission missing, and the file itself said `"on"`. ⇒ That line is the one thing there is
  to consult when the terminal did not open.
- ⭐ **It reads the raw text now, and reads the VALUE rather than the key.**
  `automatic_tasks_value()` extracts it with a line-anchored pattern. ⛔ Not the substring
  test `allow_automatic_tasks()` uses: that test is right THERE — its bias is to never
  overwrite a value somebody already chose — and here it would call `"off"` allowed, and
  would count a commented-OUT line as set, which is exactly how a person says they withheld
  it.
- ⭐ **The check is mutation-killed.** Put back `json.load` → `JSONC read as unset`;
  substitute the substring test → `off read as allowed`. Both live in
  `dispatch_gate.py --selftest`.
- ⚠ **The grant policy is unchanged.** The permission is still written only when that call is
  the one that installed the task. A hook quietly editing somebody's editor settings every
  session is the surprise this plugin avoids everywhere else.

---

## 0.38.1

- ⛔ **The brake does not read the burn rate, and that is now pinned.** The owner's
  instruction: *"GO / PACE / STOP 派工或剎車都不參考這個值, 先只畫圖顯示最近的燃燒速度就好."*
  ⚠ The existing pin guarded the projection only, and `burnout_min` is a **second way in** — it
  is computed inside `verdict()`, returned, and writes a sentence into the text. One `if` would
  silently make it a brake.
- ⭐ **The check FORCES rather than reads.** Both figures are driven to their worst - "spent in
  one minute" and "projected 999%" - at a percentage twenty-three points under `soft_pct_5h`,
  and the verdict must stay **GO**. ⚠ It also asserts the forcing REACHED both figures, or it
  would pass by never running the path at all.
- ⭐ **It still warns**, which is the whole design: a sentence, never a decision.
- ⚠ **The burn-meter work is SHELVED**, written up in `Memory/notes/SHELVED-burn-meter.md`:
  what was measured, which two figures given to the owner are **refuted**, which ideas are
  **rejected and should not be re-proposed**, and why collecting logs first is the good trade
  (history rows are raw readings, so changing the estimator invalidates none of them).

---

## 0.38.0

- ⭐ **The burn rate is measured from the window's OWN START.** A window opens at 0% by
  definition, so `(reset − 5 hours, 0%)` is a reading **nobody had to record**.
- ⛔ **Without it the busy tail stood for the whole window.** Logging does not begin when the
  window does - a reinstall, a first run, a machine that was off. MEASURED on a second
  machine, 2026-08-28: the window opened at **14:10** and the first row is **16:49, with 35%
  already spent**. The logged rows alone gave **0.48 %/min** for a window whose true average
  was **0.22 %/min**.
- ⚠ **The direction of error changes, and that is the part to know.** Before, a late start
  OVER-stated the rate - the safe direction. Anchored, a window that sat idle for hours and
  then burst UNDER-states it. ⇒ That is accepted for one reason: **this figure no longer
  drives GO / PACE / STOP**, it is a gauge to read. If the projection is ever re-enabled as a
  verdict input, the anchor has to be revisited with it.
- ⭐ **One logged row is now enough**, because the window's start is the second point. That
  case used to return "cannot be known".
- ⚠ **Measured: it is not uniformly softer.** On the same machine's 21:14 reading, anchoring
  gives **149 minutes to empty** against 154 from the logged rows alone - 7% went in the 11.7
  unlogged minutes, faster than the logged stretch that followed.

---

## 0.37.0

- ⛔ **The projection no longer sets GO / PACE / STOP - display only, for now.** The code is
  **commented out, not deleted**; re-enabling it is uncommenting one line.
  ⚠ The reason is measured: replaying another machine's real history, the verdict flipped
  **three times in twelve minutes** (GO→PACE→GO→PACE→GO) while the percentage climbed
  smoothly from **40% to 52%**, never within twenty points of `soft_pct_5h`.
  ⇒ The boundary is `(100 − pct) / minutes_left`, so at 47% with 114 minutes left a swing of
  **one hundredth** of a percent per minute crosses it - and a dispatch wave moves the rate
  far more than that.
- ⛔ **And since 0.35.0 a PACE costs something**: it makes a current `HANDOFF.md` a
  precondition of dispatching. ⇒ One flickering sample blocked a dispatch that should have
  gone through, and this plugin's own rule - act on the WORD, never on raw percentages - was
  undermined by a word that was itself twitching.
- ⭐ **Two things to add before re-enabling, recorded in the code**: ⑴ **hysteresis** - enter
  at ≥100%, leave only below 90%; a single threshold on a noisy input can only chatter.
  ⑵ **a minimum history** - logging does not start when the window does. On that machine the
  window opened at 14:10 and the first row is 16:49 with 35% already spent, so ignoring the
  unlogged head made the busier logged stretch stand for the whole window: **0.48 %/min
  against a whole-window average of 0.22**.
- ⭐ **The burn gauge still renders and still changes colour** - that is the thing to watch.
- ⛔ **Reset instants snap to the nearest whole minute.** Measured: one window's history holds
  both `19:10:00` and `19:09:59`. ⚠ Nearest, not always up: rounding `19:10:00.2` up gives
  19:11 - a whole minute wrong, in the direction that makes the window look longer.
- ⭐ **The idle line keeps only what needs acting on.** `2 min old` and `idle 15m` both
  restate what `SLEEP` already says; ⚠ only the OAuth warning survives - it is the one thing
  that breaks while you are away, and being away is when nobody is watching for it.
- ⚠ `/Debug/` is gitignored: real usage figures pulled off ANOTHER machine to diagnose
  something here belong in neither a published repository nor this repo's state.

---

## 0.36.0

- ⭐ **A burn gauge, permanently after the usage bars**: `Burn ▓▓▓░░░░░░ 1.20%/m · 44m left`.
  ⇒ It answers one forward-looking question: **can I keep spending?** The bar measures the
  budget's life against the TIME LEFT IN THE WINDOW — **a full bar means this window resets
  before you run dry**. ⚠ It is a ratio, not a stock: unlike a health bar it goes back UP
  when the burn slows, because what it measures is whether the two clocks cross.
- ⛔ **Colour is inverted here** and must NOT use `colour_warn_pct` / `colour_alarm_pct`:
  everywhere else a high percentage is bad, here a full bar is good, and the shared
  thresholds would paint safety red.
- ⛔ **Unknowable is never drawn as an empty bar or a zero.** In a column where empty means
  DANGER, drawing "no data" as empty says the opposite of the truth. It renders
  `───────── --`.
- ⚠ **The first design was a sparkline and it was cut**, because it answered the wrong
  question: history rows are written only when a number MOVES, so a quiet hour does not draw
  a low bar — it draws nothing at all. The axis looked like time and was not.
- ⚠ Cost, measured: **2.47 ms** per render on real history, against a statusline that draws
  once per `refresh_seconds`.

---

## 0.35.0

- ⛔ **The handoff becomes a PRECONDITION of dispatching, not an action at STOP.** The old
  design assumes the agent still gets a turn when it hits STOP — ⚠ and a real cut-off, the
  server refusing, **gives no turn at all**, so the resume wakes with nothing on disk saying
  what was being done. ⇒ Once usage reads PACE or STOP, a dispatch is REFUSED unless the task
  folder holds a current `HANDOFF.md`.
- ⭐ **"Stale" is a state of its own, and the one a size check cannot see.** A handoff from
  three windows ago passes existence and length while describing work that no longer exists —
  and a resume acting on wrong instructions is worse than one that knows it is
  reconstructing. ⇒ Three states, reported separately (missing / placeholder / stale),
  because the remedies differ.
- ⭐ **`require_handoff_past_soft`, default true.** The two failures are not symmetric:
  refusing is LOUD and costs one file write, while not refusing is SILENT and costs a whole
  window. ⚠ It gates DISPATCH only, and below the soft threshold it never fires.
- ⭐ **Setting it false changes two things** (the config comment says both): the dispatch is
  allowed, and `--arm` stops refusing without a handoff — the resume then wakes with a
  **reconstruction prompt**. ⛔ That prompt names the sources cheapest-first with ABSOLUTE
  paths (progress.md → git → the task folder), forbids the session transcript outright,
  forbids redoing work that is already committed, and makes writing the handoff the FIRST
  action so the next cut-off is not identical.
- ⭐ **`auto_arm_resume`, default true.** Arming is the one step whose omission cannot be
  recovered from. It arms for THIS dispatch's folder, against the reset of the window that is
  BLOCKING; ⛔ and it arms ONCE — unless the target moves (the brake flipping from the
  five-hour window to the seven-day one), which re-arms.
- ⚠ `HANDOFF.md` and the 200-character floor have ONE definition now, in the gate, which
  resume.py already imports. Two copies of that threshold are two chances for the gate to
  refuse what the resume would accept.

---

## 0.34.0

⛔ **Updating: run `Tools/clean-dispatch-guard.ps1` and reinstall**, or replace `soft_pct` /
`hard_pct` / `seven_day_binding_pct` in your config with the four keys below — the old names
are **not read any more**.

- ⛔ **The brake ignored the seven-day window entirely.** It read the five-hour percentage and
  nothing else; the seven-day figure produced a **note** and never a level. ⇒ **7d 99% beside
  5h 0% read as `GO`**, and kept dispatching until the SERVER refused. Both numbers true, the
  answer wrong. Reported by the owner.
- ⭐ **One pair of thresholds per window, four in all:**

  | key | default |
  |---|---|
  | `soft_pct_5h` | 70 |
  | `hard_pct_5h` | 85 |
  | `soft_pct_7d` | 95 |
  | `hard_pct_7d` | 97 |

  ⚠ The 7d pair sits high on purpose: that window is usually not the constraint, and pacing
  on it at 70% would throttle a week of work for nothing.
- ⭐ **The stricter of the two wins, and the verdict says which one is driving it.** A reader
  who sees `5h 0%` beside STOP and is not told why concludes the brake is broken — and a
  guard believed broken is a guard that gets switched off. ⚠ Ties go to the five-hour window,
  the nearer and more actionable one.
- ⛔ **A seven-day STOP is not the same instruction as a five-hour one.** The resume must be
  scheduled after the SEVEN-DAY reset, which can be days away, and the text says so.
- ⚠ **Near-reset softening is per window.** A 5h STOP twelve minutes from its reset is worth
  softening; a 7d STOP three days out is not, and one shared test would have softened both.
- ⛔ **An early return that threw the whole week away, fixed on the way past.** A five-hour
  window that had already turned over returned GO **on the spot** — so an account whose week
  was spent was told GO the moment its five-hour window rolled over.
- ⚠ `seven_day_binding_pct` is gone; the "BINDING" wording reads `soft_pct_7d`. One name per
  thing.

---

## 0.33.0

- ⛔ **The `--watch` line was wider than the terminal, so every render stranded a row.**
  ⚠ The cause is not what it looks like: `_line()` **does** fit itself to the width — and
  `watch()` then prepended a timestamp and appended the verdict word, **sixteen columns
  nobody had subtracted**. Measured at width 150: the body came back 149 characters and the
  line that reached the terminal was **165**. ⇒ It wrapped, and `\r` returns to the start of
  the LAST VISUAL ROW while `\033[K` clears only that row.
- ⭐ **Idle draws once and then stops redrawing.** That removes the defect at its source
  rather than mitigating it: **a row nothing is rewriting cannot be stranded, whatever its
  width**, and an idle machine stops scrolling a terminal full of identical lines all night.
  ⚠ It resets on waking, so the next quiet spell marks itself too.
- ⭐ **That one render keeps its content** — the figures stay, the colour goes, and the
  verdict word becomes `SLEEP`. (The owner's rule: a frozen figure is dangerous when a FETCH
  is failing, but while nobody is working nobody is spending. The exposure is the moment work
  resumes, and `should_fetch()` starts fetching at that same moment.) ⚠ `SLEEP` is
  display-only and **never reaches `verdict()`**, which the gate reads for GO/PACE/STOP.
- ⭐ **Two rows when one will not hold everything, instead of throwing information away.**
  The usage bars and the verdict stay on the first row; the context bar, the model and the
  note move to the second, and **each row is fitted separately** (two rows that can each wrap
  is the original defect twice over). Rewriting moves the cursor back up, and the row count
  never shrinks — so a row that is no longer used is CLEARED rather than left holding an old
  line nothing will overwrite.
- ⭐ **A bar for the model-scoped window**, when the account has one running. ⛔ The response
  carries **no entitlement field**, and that is measured: across two captured accounts the
  scoped row exists on BOTH, `is_active` is false on both — it stayed false at 19% used — and
  `nimbus_quill` read 0.0 while the scoped row read 19%, which is evidence AGAINST that
  codename being Fable's counterpart. ⇒ So the bar answers what the data can answer — **is a
  scoped window RUNNING** (`percent > 0` or a non-null `resets_at`). ⚠ An entitled account
  that spent nothing this week sees nothing until its first use. ⭐ The model is not
  hard-coded: the row names itself.
- ⭐ **When the five-hour window runs out, not only whether.** "Projected 175% by reset" says
  it will be exhausted and leaves the reader to work out whether there is room for another
  wave. ⛔ It shares ONE sampling with the projection: two samplings would disagree at the
  edges and put "projected 175%" beside "runs out after the reset" on one line. ⚠ `None`
  means **unknowable, never safe** — no history, one row, under five minutes of span, or a
  flat-or-falling rate; all four return None and all four are checked.
- ⚠ The 110-character note is shorter too: the OAuth warning drops "open a Claude session to
  refresh it", and "no session active for 7h-35m; not fetching" becomes "idle 7h-35m".

---

## 0.32.0

⛔ **Updating from an older version: run `Tools/clean-dispatch-guard.ps1`, then reinstall.**
This release unifies every name and keeps **no compatibility path** for the old ones.

- ⭐ **One name per thing.** It started with the owner finding that the key they had written
  in their config was not the key the code reads, so the switch had never done anything -
  and **nothing anywhere said so**.

  | old | new |
  |---|---|
  | `debug.token_usage_history` | `debug.token_usage` |
  | `limits.json` | `token_usage.json` |
  | config key `limits_file` | `token_usage_file` |
  | `token_usage_history-<stamp>.jsonl` | `token_usage_history_<stamp>.jsonl` |
  | `usage-response-<stamp>.jsonl` | `API_response_usage_<stamp>.jsonl` |
  | `model_prices.spawn` | `model_pricing.spawn` |
  | `dispatch-gate.log` | `dispatch_gate.log` |
  | `dispatch-gate-error.log` | `dispatch_gate_error.log` |
  | `resume-failed.json` | `resume_failed.json` |
  | `asked-vscode-task` | `asked_vscode_task` |

- ⭐ **The rule is written down now**: snake_case for everything this plugin owns, hyphens
  only inside a timestamp; the extension states the FORMAT (`.json` one document, `.jsonl`
  one value per line, `.log` text); marker files are `<subject>.<kind>`. ⚠ The single
  exception is `API_response_usage_*`, which matches its config switch
  `debug.API_response_usage` exactly - more useful than being consistent with the rule.
- ⛔ **`.jsonl` was NOT changed to `.json`, deliberately.** Both files are one JSON value per
  line; the other extension would make `json.load()` raise and mark the whole file as a
  syntax error from line 2 in every editor.
- ⛔ **No retired name is read any more.** `keep_history`, `token_usage_history` and
  `limits_file` do nothing; logs under the older names are neither read nor pruned. ⚠ So a
  config still carrying one gets the DEFAULT rather than the value somebody wrote.
- ⭐ **`install.py --status` names every retired key it finds and marks it `⛔ IGNORED`.** An
  ignored setting is silent by construction, and that report is the only place it ever shows
  up - so it is the compensating control for dropping compatibility.

- ⛔ **No execution path carries a version number any more.** The plugin installs to
  `~/.claude/plugins/cache/dispatch-guard/dispatch-guard/<VERSION>/`. Hooks are immune
  (`hooks.json` uses `${CLAUDE_PLUGIN_ROOT}`), ⛔ but the statusline command, the VS Code
  task and every command the gate hands to the model all held a literal absolute path.
  `update` moves the directory and **leaves the old one behind**, so a stale path keeps
  working and keeps running old code while everything reports healthy.
- ⭐ **They all point at one file that never changes** — `~/.claude/dispatch-guard/run.sh`
  (`run.cmd` for the VS Code task) — which forwards into whichever copy is current. The gate
  aims it at the running copy at every session start; ⛔ and **it also finds one itself** if
  the recorded path is gone. That window, between an update and the next session, is exactly
  where the silent failure used to live.
- ⚠ **The first version of the check was blind, and that is worth recording.** It searched
  the wired paths for `/<n>.<n>.<n>/` and **passed with the bug put back** — in a development
  checkout the plugin lives at `C:/WorkSpace/dispatch-guard`, which has no version in it
  either. ⇒ It asserts the positive property now: every wired path goes through the shim.
  That version is mutation-killed.

---

## 0.31.0

- ⭐ **Model prices are read from Anthropic's published pricing page instead of being typed
  into the source.** `hooks/model_pricing.py` parses
  [the page's markdown](https://platform.claude.com/docs/en/about-claude/pricing.md) into
  `model_pricing.json`, stamped with both an epoch and a readable
  `YYYY-MM-DD HH:MM:SS` (UTC and local).
- ⛔ **The hand-typed table was already wrong, and nothing said so.** It priced Claude
  Haiku 3.5 at $1 per million input tokens; the published price is $0.80. That row was not
  copied - it was reasoned from the harness's own weight function. ⇒ A table that cannot be
  checked against its source drifts silently, and this one had.
- ⛔ **The other candidate was rejected, correctly.** An earlier attempt read the `pricing`
  field out of the installed Claude Code binary. ⚠ A machine that has not updated Claude
  Code then prices models from an old catalog - not fresher, just stale somewhere else. The
  published page is the only source that does not depend on a local install being current.
- ⛔ **`GET /v1/models` has no pricing field.** It returns `id`, `capabilities`,
  `created_at`, `display_name`, `max_input_tokens`, `max_tokens`, `type`. That is a gap in
  the API, not in the search.
- ⭐ **Refreshed in the background, never blocking.** Past `model_price_hours` (default 24)
  the gate forks a detached child; the session that noticed keeps the table it has and the
  new numbers land for the next one. ⛔ No hook ever makes a synchronous HTTP call - that
  would make every tool call wait on the network, and a slow proxy would be
  indistinguishable from a hung plugin.
- ⛔ **A failure never empties the table.** A failed fetch, or a 200 whose table changed
  shape and parsed to nothing, both keep the previous file. The attempt is recorded in
  `model_pricing.status`, so a fetch that has been failing for a month cannot look like one
  that never needed to run - the session's opening context says which.
- ⛔ **`"model_price_update": false` is the switch that stops this plugin talking to the
  internet.** Before this feature it never did. Off, it uses the seed table that ships in
  the repository; the ceiling is still enforced, the numbers simply stop moving.
- ⭐ **The ceiling reaches the agent BEFORE it dispatches.** (The owner's point: a rule an
  agent only meets as a refusal is a rule it routes around.) The session's opening context
  names the permitted families, the refused ones and their prices; rule 7 of the block
  prepended to every sub-task prompt carries the same list, so an agent that dispatches
  further is bound by it too.
- ⛔ **Every price literal is gone from the skill and the prompt template**, leaving the
  rule. ⚠ Keeping them would have moved the drift rather than ended it: the gate refusing
  at one price while the prompt promised another. A check asserts no literal has crept
  back, and that check is itself mutation-checked.
- ⚠ **An unreadable table fails OPEN and is logged** (`MODEL-PRICE-TABLE-MISSING`). With no
  table every model reads as unrecognised and would be refused - and a cost guard that
  bricks the work is a cost guard people uninstall.

---

## 0.30.1

- ⛔ **The mirror would have deleted the one file keeping the work log private.** To avoid
  overwriting the public `.gitignore` I had dropped it from the mirror's SOURCE side — and a
  mirror deletes whatever is in the target and absent from the source. ⇒ The next publish
  would have removed the public `.gitignore`, the single file keeping `Memory/` out of a
  public repository. Caught by the owner (`3acb0fb`).
- ⛔ **Check the target can commit BEFORE mutating it.** The first version copied and staged
  thirty files, then discovered that repository had no git identity (`44bc4c5`).
- ⚠ Removals are staged with `--ignore-unmatch`, because most were never tracked
  (`745bb30`); the ensured ignore set now covers what a copied folder actually brings
  (`aaa6a88`).
- ⭐ **`Tools/PUBLISHING.md`**: "update the public repo" is one command now, and written
  down — each rule beside the failure that produced it (`7d5c8aa`).
- ⭐ **`history_keep_days`, default 30.** A file in `history_dir` whose last-modified time is
  older than that is removed WHOLE. ⛔ Never trimmed: trimming leaves a record that looks
  complete and is not (`f24f12f`).
- ⛔ **"A logs/ folder under the state directory" is not a place anyone can go and look.**
  The absolute path `~/.claude/dispatch-guard/logs/` is written out now. ⚠ And
  `state_dir()`'s own docstring was wrong — it said `~/.claude/` where the function returns
  `~/.claude/dispatch-guard` (`d018d97`).
- ⭐ **No `config.json` is written, not one byte.** Third design, first with no hazard in it:
  copying `config.example.json` whole PINNED every value, so a machine set up before a
  default moved kept the old one silently — two reinstalls to find (`dcae793`).
- ⚠ **`Tools/Debug/scratch/` earns its place in two halves.** As the single outlet it is not
  optional — it is what makes "after a run, `git status` must be clean" a real test — but the
  kept files were only useful to whoever already knew they existed, so the failure report now
  names the folder (`ab563b5`).

---

## 0.30.0

- ⭐ **One command to publish the public snapshot**: `python Tools/publish-public.py --push`.
- ⛔ **A delta silently misses deletions.** "Copy what changed since 0.24.0" carries additions
  and edits and leaves a privately-deleted file alive in public for ever, with nothing to
  notice it. ⇒ The script MIRRORS the tree instead: what is not in the source is removed from
  the target.
- ⚠ It refused its own first run, by design.

---

## 0.29.0

- ⭐ **The install can now say what it did without a model to say it.** The owner's
  constraint: assume the person has NO USAGE LEFT when they install, and the install must
  still complete.
- ⛔ **With no budget there is no model turn** — so every SessionStart note beginning
  "⭐ TELL THE USER:" was an instruction to something that will not run. Three of them
  described changes written into somebody's settings or repository.
- ⛔ **The gate's SessionStart had no channel to the person at all.** It printed plain text,
  and plain stdout on that event can only ever become model context.
- ⇒ `maybe_install_vscode_task`, `maybe_repoint_statusline` and `maybe_adopt_statusline`
  return `(context, screen)` now: the context half for the model when there is one, the
  screen half straight to the person through `systemMessage`.

---

## 0.28.0

- ⭐ **The watcher now proves it is running, instead of only being defined.** `--watch`
  touches `watch.alive` in the state directory and `--status` reads its age:
  `usage watcher : RUNNING - last drew 0 min ago`.
- ⛔ **They are not the same question.** On the machine this came from, the task was present
  and correct the whole time and the terminal still did not appear. ⇒ A definition proves
  intent; it does not prove a process.

---

## 0.27.0

- ⛔ **`--status` could not answer the question it was built for.** It reported the
  statusline and said NOTHING about the VS Code watcher task. On the machine where this came
  up the task was present and correct the whole time, and the report could not say so — so
  "no usage terminal" became a hunt through four commands instead of one line.
- ⭐ It now reports the task, per VS Code user directory.

---

## 0.26.1

- ⭐ **Finding nothing to clean answered the question asked, not the one they have.**
  Somebody who runs a cleaner and is told "nothing here" is usually one step from installing
  — so the run ended on a dead end at exactly the moment the next command was obvious.
- ⚠ Both endings get the install command from ONE definition. Two copies drift the first time
  one changes, and a cleaner printing a stale install command is a small lie in the last thing
  a person reads.
- ⛔ The empty case also says what it CANNOT tell you: "a wrong folder looks exactly like a
  clean machine".
- ⭐ **`debug.API_response_usage`, default false.** With it on, every response the usage
  endpoint returns is appended WHOLE to `<history_dir>/usage-response-<stamp>.jsonl`, one JSON
  array per line. ⚠ Why: the parser keeps `five_hour` and `seven_day` and discards the rest. A
  question about the five-hour window's boundary was answered on 2026-08-27 only because
  `resets_at` happens to be one of the two fields already stored — **luck, not design**.
  ⛔ The call site is BEFORE `if not five: return`, because that early return fires on exactly
  the response the parser cannot use, which is the shape a diagnostic most needs. (That
  feature shipped under 0.26.1 without a version of its own.)

---

## 0.26.0

- ⛔ **The cleaner asked for consent before it had anything to consent to.** Reported:
  it printed `target : C:\Users\...\.claude` followed by "things will be deleted", and the
  reasonable reading is that it deletes the whole Claude Code directory. It never did — that
  path is where it LOOKS — but the words said otherwise, on a confirmation prompt for a
  destructive action.
- ⛔ **And the confirmation made it worse.** It asked for the last path segment typed back,
  which is `.claude` — so it read as "type .claude to confirm deleting .claude", reinforcing
  the exact misreading the header had created.
- ⇒ Rebuilt to the owner's shape: **no parameters at all**, every item to be deleted or
  edited listed first, and only then a typed `confirm` (case-insensitive), defaulting to
  doing nothing.

---

## 0.25.0

- ⭐ **`Tools/clean-dispatch-guard.ps1`** — removes every trace of an older install: which
  folders, which files, which settings values inside which files.
- ⛔ **Why a cleaner is needed when the plugin self-heals.** A stale statusline and a stale VS
  Code task both repair themselves from 0.13.0 onward, so most upgrades need nothing. What
  never self-heals is everything the plugin was once told to REMEMBER: a `config.json` written
  before 0.11.0 PINNED every value, so a later default never reaches that machine; and renamed
  keys are IGNORED, not warned about.
- ⛔ **And it uninstalled a live plugin before it was safe.** A fixture test failed to
  redirect `$HOME` in a child PowerShell, so `-Apply` ran against the real `~/.claude`.
  ⇒ Four fixes: the target is printed first and confirmation is typed, paths are injected
  (`-ClaudeHome`), JSONC is detected in the raw text, and each file is backed up once per
  run.

---

## 0.24.1

- ⭐ **A step 0 ahead of the install**: set VS Code's **Allow Automatic Tasks** first, so
  the notification never appears. ⚠ The old order had a step you could only meet by MISSING
  it: the notification fades on its own, and declining it — or never seeing it — leaves the
  watcher task written, visible under Run Task, and never starting on folder open, with no
  error anywhere.
- ⛔ **And the command name in the README did not exist.** It said
  `Tasks: Allow Automatic Tasks`. There is no such command — measured against the shipped VS
  Code 1.135.0.

---

## 0.24.0

- ⭐ **The model-choice rule moved INTO the skill, instead of being only a refusal at dispatch
  time.** The owner's reasoning is right: **a rule an agent only ever meets as a refusal is a
  rule it tries to route around.** It has to be in the agent's hands before it decides.
  ⇒ `dispatch-protocol` now opens with "Choose the model BEFORE you dispatch", carrying the
  price table, the `best` = fable trap, and the safe default that omitting `model` is always
  allowed. "The five refusals" became six.
- ⭐ The block the gate injects into **every** sub-task prompt carries the same rule (rule 7),
  so an agent three levels down that read no skill still gets it - with the current limit
  interpolated rather than hardcoded.
- ⭐ **`model_ceiling` (a model name) became `max_model_price` (a number), default 5** - US
  dollars per million INPUT tokens. ⛔ Why a number: **a name goes stale and a number does
  not.** `opus` meant $15 in 2025 and means $5 now, so a limit written as a name silently
  changes what it permits when a family is repriced - the one thing a cost limit must never
  do. ⚠ A model name is still accepted and priced, because it is what a hand reaches for.
- ⭐ **Where the table is, said out loud:** `MODEL_PRICES` in `hooks/dispatch_gate.py` (one row
  per model, copied from the shipped catalog's `pricing` field), documented under
  `max_model_price` in `config.example.json`, with a four-row summary in the skill. ⇒ When a
  new model ships, that table is what gets updated.
- ⛔ **Two copies of a number can drift, so there is a check.** `Tools/Debug/test_guards.py`
  puts the skill's four rows through `model_price()` - the function the gate actually decides
  with - including that each family's stated range tops out at its dearest model. ⚠ It is
  mutation-verified: change opus to $8 in the skill and the check fails, printing both numbers.
  This repository fixed the same class of documentation drift an hour earlier.
- ⚠ The log lines follow: `MODEL-PRICE-LIMIT-OFF` / `-UNKNOWN` / `-CLAMPED`.

---

## 0.23.2

- ⛔ **0.23.1's commit message claimed "that property is now checked rather than assumed", and
  the check did not exist.** It was a one-off inline script: it ran once and evaporated,
  and never entered the repository. ⇒ In this repository that is not a nitpick - the advisory
  at the top of this file is about self-checks staying green while nothing was enforced. A
  permanent record asserting a check that is not there is the same shape.
- ⭐ So the check is now real: `case_skill_copies()` in `Tools/Debug/test_guards.py`. Per skill
  directory it asserts that `SKILL.md` carries frontmatter whose `name` matches its directory,
  and that `SKILL.zh-TW.md` carries NONE and still declares itself a reading copy.
  ⛔ Why: frontmatter in the reading copy would register a SECOND skill under the same base
  name - the exact duplicate 0.23.1 rewrote §19 to forbid. It also asserts that no live skill
  still points at a user-level copy.
- ⭐ The check is mutation-verified: put the frontmatter back into the reading copy and it
  fails, naming the reason. 13 cases became 14.

---

## 0.23.1

- ⛔ **`unattended-work` §19 (Install) described the pre-plugin distribution model, and
  actively instructed the one thing the current model forbids.** Measured 2026-08-27 on a
  consuming machine. It told the reader to install at `~/.claude/skills/unattended-work/` and
  to "edit the version-controlled workshop copy, then deploy it over the user copy".
- ⛔ Three sentences, all three now wrong or harmful:
  ⓵ a user-level copy is now a DUPLICATE - the plugin registers the skill itself
  (`dispatch-guard:unattended-work`), so two files compete under one name and which one a
  session loaded is invisible. The two were byte-identical apart from line endings the day
  they were compared, and would have drifted from the next release onward.
  ⓶ the workshop-copy-then-cp path NO LONGER EXISTS: the single source is this repository,
  edits arrive by plugin update, and an edit to any installed copy is silently overwritten.
  ⓷ the session-start reminder IS the plugin own hook (`hooks/unattended.py`), so a
  hand-added settings.json hook produces a byte-identical double message - also measured.
- ⭐ §19 rewritten: the plugin is the install, no second copy, edits upstream, the built-in
  reminder and its off switch (`CLAUDE_PLUGIN_OPTION_ANNOUNCE_UNATTENDED_WORK=false`).
  ⚠ The ACTIVE confirmation-line rule is kept UNCHANGED - no line printed means nothing
  loaded it, and a hook that fired is not a rule that was followed. So is the fallback: if
  the line did not print, read the file under the installed plugin path and follow it anyway.
- ⭐ Swept for the same era of stale text, with a positive control so an empty grep could not
  pass as a clean bill of health. Only the two skill copies were affected: the `user-level`
  hits in README.md and CHANGELOG.md are VS Code `tasks.json`, which is correct and
  unrelated, and were left alone.
- ⚠ Prose only. No line of `hooks/*.py` changed - the reminder mechanism was already right.

---

## 0.23.0

⭐ **Two corrections, both of them the owner's.**

- ⛔ **`unattended-work` is no longer a precondition for dispatching.** 0.22.0 made it one and
  the owner reversed it, for the right reason: **a skill exists to give an agent a WAY OF
  WORKING, not to gate it**, and this plugin's job is dispatch discipline rather than
  unattended operation. Somebody dispatching sub-tasks while watching the screen needs
  `dispatch-protocol` and has no use for the review rounds, the stall test or the exit bar.
- ⭐ The `require_skills` list becomes two booleans: `require_dispatch_protocol` (default
  **true**) and `require_unattended_work` (default **false**). ⇒ Whether the two must travel
  together is one switch, and it is yours. ⚠ While `require_unattended_work` is off,
  `guard_unattended_first` still asks for the skill once per session - a nag, not a gate.
- ⛔ **Model pricing now uses PUBLISHED DATA, and prices per MODEL rather than per family.**
  The source is the `pricing` field on each entry of the shipped model catalog:
  `tier_<input>_<output>`, US dollars per million tokens. ⇒ Because a family is NOT one price:
  `claude-opus-4-0` is tier_15_75 and `claude-opus-5` is tier_5_25 - same family, three times
  the input price - and `claude-sonnet-5` (tier_2_10) is cheaper than `claude-sonnet-4-6`
  (tier_3_15). ⛔ A family-level number called those equal, so `claude-opus-4-0` passed an
  `opus` ceiling untouched.
- ⛔ **And `mythos = 10` was a number I REASONED to, not one I read - which is the point of
  this correction.** I derived it from `advisor_rank`, in a file whose own comments say not to
  invent numbers. The catalog's `pricing` field was there the whole time and needed no
  reasoning at all. ⭐ The value turned out to be right (`claude-mythos-5` IS tier_10_50), and
  that is exactly what makes the METHOD the thing to fix rather than something to let pass.
- ⭐ A bare family alias is priced as the model it actually resolves to - `opus` =
  claude-opus-5 = $5 - from the catalog's `latest_per_family`. A version this table has never
  seen (`claude-opus-6`) is priced through its family, ⚠ and that assumption is logged as
  `MODEL-PRICE-ASSUMED`, because it is the one place in this check that is an inference rather
  than a reading.
- ⚠ **The `[1m]` suffix is stripped and not charged for**, and that is a limit rather than a
  decision. `opus[1m]` is a real variant - the binary displays it as "Opus 1M" - but the
  catalog publishes one `pricing` tier per model and none for the long-context variant, and
  the harness's own accounting only puts that request in a separate bucket (`longCtxCost`)
  without multiplying its price. ⇒ There is no published number to use, so this gate invents
  none. It is in the honest-gaps table.

---

## 0.22.1

- ⛔ **The one assumption under this rule that cannot be measured from outside now REPORTS
  ITSELF.** The assumption: that the harness fires PreToolUse/PostToolUse for the `Skill`
  tool. The shipped binary has no exemption list, no special case for Skill, and a dispatch
  generic over the tool name (`preToolUseMatcherCoversTool`) - and the reference states
  `PostToolUse` runs after a SUCCESSFUL tool, which confirms that recording on POST is right
  and that a declined Skill call correctly does not count. ⚠ But "no evidence against" is not
  proof, and if it were wrong this rule would refuse every dispatch for ever. ⇒ From the THIRD
  refusal in a session the message stops assuming the agent is at fault and names the other
  possibility, on both channels: the agent is told to stop and say so, and the screen line
  points at `.claude/dispatch-gate.log` for a `SKILL-SEEN` line and at `require_skills: []` if
  there is none. ⭐ An absent signal must never look identical to a working one.

---

## 0.22.0

- ⛔ **Every dispatch is refused until BOTH skills have been invoked** (`require_skills`,
  defaulting to both). `dispatch-protocol` is how a wave is planned, laid out on disk and
  paced; `unattended-work` is how it is reviewed, when to proceed without the owner, and when
  to stop. An agent dispatching with neither loaded is working without the rules.
- ⚠ **This one refuses EVERY time, not once** - a deliberate escalation from
  `guard_unattended_first`, which nags once and stands aside. ⭐ What makes it defensible: the
  fix is always available to the agent, because invoking a skill is a tool call it can make -
  and the SessionStart line now names both skills, so the refusal is never a surprise.
- ⛔ **The residual risk is stated rather than hidden:** if the skill registry itself is
  broken, that session cannot dispatch at all. `require_skills: []` is the escape hatch and it
  belongs to the OWNER - the refusal deliberately does not name that key, because a rule that
  names its own off switch is a rule that gets switched off.
- ⚠ **A conflict between two switches, resolved rather than ignored:**
  `announce_unattended_work=false` means "I do not want this skill", so it REMOVES
  `unattended-work` from the required list. One meaning per switch. `dispatch-protocol` has no
  such switch and stays required.
- ⭐ A skill counts as loaded under any spelling - `unattended-work`,
  `dispatch-guard:unattended-work`, `apps/web:unattended-work` - because otherwise "loaded"
  would depend on how it was typed.

---

## 0.21.1

- ⛔ **Two of the nine guards switched off SILENTLY.** `guard_unattended_first` gated the
  CALL on its key, so turning it off left no log line at all, and `model_ceiling: null` did
  the same. ⇒ An off switch that leaves no trace is indistinguishable from a guard that ran
  and found nothing, which is the whole reason every decision here is written down. Both log
  now (`CMD-DISABLED(guard_unattended_first)`, `MODEL-CEILING-OFF`).
- ⚠ And when it is off the nag mark is NOT written: spending the one refusal while nobody was
  listening would mean switching the guard back on never fires it. Checked.

- ⛔ **A shipped `--selftest` hung the terminal.** `unattended.py`'s `main()` drains stdin -
  correctly, because that is where a hook payload arrives and an unread pipe can break the
  writer - but its selftest called `main()`, so with a terminal on stdin it waited for an end
  of file a terminal never sends. Measured: two runs of `Tools/Debug/test_all.py` sat on it
  for over an hour printing nothing, and `python unattended.py --selftest` typed by hand hung
  the same way. ⛔ That is the documented way to diagnose an install, so the hang was in the
  shipped product and not only in the checks.
- ⭐ Three defences, not one: the selftest replaces stdin before calling `main()`;
  `test_all.py` gives every child `stdin=DEVNULL`; and each check gets a 180 s ceiling so a
  hang becomes a legible FAIL. ⚠ A check that never returns is worse than one that fails - the
  exit code never arrives, so nothing reports anything.
- ⭐ New check: every shipped `--selftest` runs once with an OPEN, never-closed stdin pipe,
  which is what an idle terminal looks like. A child that blocks is killed and the case fails.

---

## 0.21.0

- ⭐ **The model ceiling is now narrowed by Claude Code's own `availableModels` allowlist.**
  It is a SETTINGS key, not an API: the managed settings file, then this checkout's
  settings.local.json and settings.json, then the user's settings.json - one file read.
  Verbatim from the shipped binary: "Allowlist of models that users can select. Accepts family
  aliases (\"opus\" allows any opus version), version prefixes, and full model IDs. If
  undefined, all models are available".
- ⭐ On an account restricted to sonnet, an `opus` ceiling **is** a sonnet ceiling. The
  refusal now reports the EFFECTIVE ceiling rather than the configured one - naming `opus` as
  the ceiling while advising `sonnet` reads as a bug in the gate, and an agent that believes
  the gate is broken works around it instead of complying.
- ⛔ **But being outside the allowlist is not refused by itself.** There Claude Code
  substitutes silently (`Subagent model "…" is not in the availableModels allowlist; using the
  newest allowed model in its family` / `inheriting the parent model`), and every one of those
  substitutions is a step DOWN in cost - nothing for a cost guard to protect, while a refusal
  built on alias-and-version-prefix matching would eventually refuse legal work.
  ⇒ Availability tightens the ceiling; it is not a second rule.
- ⚠ `GET /api/claude_cli/bootstrap` and its `model_access` entitlement are deliberately NOT
  called: a second endpoint with its own auth, for a list `availableModels` already gives away.
- ⭐ The allowlist is read from a REAL settings file in the checks, not injected. The gate's
  own selftest passes `avail=` straight in, which tests the decision and not the wiring - and
  a decision function that is right while nothing calls it is how 0.4.0 shipped.

---

## 0.20.0

- ⛔ **A model ceiling for sub-agents** (`model_ceiling`, default `opus`). The gate reads
  `tool_input.model` in its `PreToolUse` branch and answers
  `permissionDecision: "deny"` above the ceiling, naming what to use instead.
- ⭐ **The ordering was read out of the shipped binary, not invented here.** Claude Code
  prices every usage record with haiku 1 / sonnet 3 / opus 5 / fable 10, and its catalog's
  capability field agrees (`advisor_rank`: 1 for haiku-4-5, 3 for sonnet-5, 4 for opus-5, 5
  for fable-5). Families match as substrings, so `claude-sonnet-6` reads as sonnet on the day
  it exists, with no file to edit.
- ⛔ **Aliases resolve first, because `best` IS Fable.** A guard that refused the literal
  string `"fable"` would hand out Fable through `best`. `opusplan` resolves to opus, and a
  `[1m]` suffix is stripped.
- ⛔ **An unrecognised family is refused rather than allowed**, and the reason is measured:
  the catalog already holds a fifth family, `claude-mythos-5` (`advisor_rank` 5, like Fable),
  and the harness's own weight function scores it 3 — Sonnet's price — so it would pass an
  `opus` ceiling untouched.
- ⚠ **An omitted model is always allowed** (it inherits the model you chose for the session),
  so this can never deadlock a session; **a mistyped ceiling fails OPEN** and logs
  `MODEL-CEILING-UNKNOWN`.

---

## 0.19.0

⭐ **A second family of guards: commands that fail SILENTLY** - where the wrong outcome and
the right one are byte-identical on screen.

- ⛔ A `git commit` on a **branch this session did not select** is refused
  (`guard_commit_branch`). The branch is recorded at SessionStart, re-recorded whenever this
  session itself runs checkout/switch, and compared against git's answer **on every commit** -
  in a shared working tree another session can check out between two of your commits.
  ⛔ Matched anywhere in a compound command, because the measured failure was
  `git rev-parse --abbrev-ref HEAD && git add -A && git commit …`: `&&` asks only whether the
  previous command SUCCEEDED, never whether its answer was ACCEPTABLE.
- ⛔ `git add -A` / `.` / `--all` refused (`guard_add_all`), `git commit -m` refused
  (`guard_commit_message_file`), and a search with its errors silenced refused
  (`guard_silenced_search`).
- ⭐ The **first** dispatch is refused when `unattended-work` was never invoked
  (`guard_unattended_first`). 0.17.0 put that reminder on the screen; measured 2026-08-27, the
  reminder was ignored for an entire session and nothing noticed. ⚠ Once only - a skill loader
  that breaks must not deadlock the session. ⛔ Silent when
  `announce_unattended_work=false`.
- ⚠ `cd <relative> && …` warns rather than refuses (`guard_relative_cd`): the gate does not
  know the shell's persistent working directory, so it cannot test the path - and it does not
  refuse what it cannot test.
- ⚠ Unpushed commits older than the one just made are reported after a `git commit`
  (`guard_unpushed`).

⭐ **Every guard has its own switch**, all default to on, and they are deliberately NOT one
shared switch - somebody will want the dispatch gate without the git gate. A disabled guard
still runs, so the log says what the off switch cost.
⛔ **All of them fail open**, and every decision is logged (`CMD-DENY` / `CMD-WARN` /
`CMD-ALLOW(checked=… off=…)` / `CMD-DISABLED` / `CMD-GUARD-ERROR`).
⭐ New `Tools/Debug/test_guards.py`: every guard is driven **through `main()` with real
payload bytes**, and every one is **mutation-checked** - delete it from the table, drive the
same payload again, and the refusal must disappear. 0.4.0-0.6.0 shipped dead precisely because
the checks exercised the decision functions and never the wiring. 5 checks became 6.

---

## 0.18.0

- ⭐ Rule 7 in the block the gate injects into **every** sub-task prompt, at every depth:
  scratch files go under `<task_root>/<task>/scratch/<your-subtask>/`, and **you do not delete
  them**. 0.17.0 put this in both skills, but a skill only binds an agent that read it; this
  block binds an agent three levels down that loaded neither. ⚠ It is an **instruction, not
  enforcement** - the gate refuses tool calls, and no practical rule refuses every form of
  deletion.
- ⛔ `test_resume_cancel.py` asserted that `.claude/dispatch-gate.log` does not EXIST, when
  the question is whether the TEST wrote it - that file is where the plugin legitimately logs
  when a real session works in this repository. It compares the size before and after now.

---

## 0.17.0

- ⭐ `dispatch-protocol` gained a **scratch files** rule: every intermediate file a sub-task
  writes goes under `<task_root>/<task>/scratch/<NN-agent-or-purpose>/`, stays there after the
  run, and the path belongs in the prompt. ⛔ Two agents told "somewhere temporary" pick the
  same place, and the second wipes the evidence of the first - measured on this repository's
  own check scripts.
- ⛔ `unattended-work` §2 required the plan on disk and never said WHERE. An agent writes a
  perfectly good plan somewhere the gate cannot see, the dispatch is refused, and the refusal
  names a path the agent never used. It defers to `dispatch-protocol` now and states the
  minimum.
- ⭐ The `unattended-work` opening reminder now **reaches the screen of the person**
  (`systemMessage`) and names the line to look for. ⚠ Before this it was plain stdout, which
  only reaches the model - "the skill loaded" and "the hook never ran" looked identical.

---

## 0.16.2

- ⭐ The three check scripts moved to `Tools/Debug/`, and **every file they produce is
  confined to `Tools/Debug/scratch/`** — relative paths, gitignored, and kept after the run so
  a failing check's output is still there. ⛔ A run must leave `git status` clean; that is
  itself the check that the tests stayed in their sandbox, and it has two precedents: once
  into the working tree, once into `~/.claude`.
- ⚠ Each child process used to wipe the scratch directory and take the previous child's
  evidence with it. `test_all.py` prepares it once now, and directories are namespaced by
  check.

---

## 0.16.1

- ⛔ `test_resume_cancel.py` called `do_cancel()` with the REPOSITORY as its working
  directory, and `log_line()` appends to `<cwd>/.claude/dispatch-gate.log` — so every run left
  the plugin's own log in the working tree. ⚠ That is indistinguishable from the development
  copy being executed, which is the one thing somebody checking their install must be able to
  rule out.
- ⚠ After PROTOCOL.md was slimmed down, both README halves still said "the rules themselves
  are in PROTOCOL.md", which that file now contradicts. Both describe the split now.

---

## 0.16.0

- ⛔ **Every tool call is refused while effort is `ultracode`.** max or lower proceeds.
  Ultracode is xhigh PLUS dynamic workflow orchestration, and a workflow spawns many agents
  at once - which this gate refuses outright. ⚠ It does not SUGGEST that once; it re-states
  it every turn, so warning once leaves a session burning planning tokens on something that
  will be denied. ⭐ `effort` appears only on the tool-use payload (per the shipped schema),
  and `PreToolUse` is also the only place a call can be denied.
- ⛔ `hard_pct` and `colour_alarm_pct` 90 → **85**, after a dispatch at 90 hit a session limit
  and was killed.
- ⭐ The GO / PACE / STOP word takes the bar's colour, and ends with two spaces: `--watch`
  rewrites in place, so the cursor sat on the last character and drew a box over the O of GO.
- ⚠ `Ctx` used two spaces before its number; two spaces is the separator BETWEEN segments, so
  it is one now, like 5h and 7d. The bar absorbs the extra cell, so the columns still align.
- ⭐ Both skills gained a `SKILL.zh-TW.md` reading copy.

---

## 0.15.0

- ⭐ **Defaults are now `soft_pct` 70 / `hard_pct` 90**, aligned with `colour_warn_pct` 70 and
  `colour_alarm_pct` 90: orange is where PACE begins, red is where STOP begins. ⚠ Still four
  separate keys, not merged.
- ⛔ That made two written claims false, and both are corrected: "the colour thresholds are
  deliberately before the ones that refuse anything" (they are equal now) and "90% falls
  between them, so it is PACE" (90% IS the STOP now).
- ⭐ The README now says what triggers the on-screen message: the `UserPromptSubmit` event, the
  percentage in `limits.json`, and once per level per session - recorded in
  `state/<session-id>.warned`, re-armed only when the level changes.

---

## 0.14.0

- ⭐ **The brake speaks to the PERSON now.** A hook's `systemMessage` is displayed on the
  user's screen (quoted from the shipped reference: "Display a message to the user (all
  hooks)"). One at PACE, one at STOP, one when a dispatch is refused. ⛔ Everything used to go
  only into the MODEL's context, where "it carried on" and "it never heard" look identical.
- ⭐ Entering PACE or STOP demands one exact line from the agent:
  `PACE at 90% - winding down`. ⚠ Not proof of obedience - nothing in a prompt is - but it
  separates "heard it and continued" from "never received it".
- ⚠ Documented: **90% is not the brake by default.** soft_pct 85 is PACE; hard_pct 93 is STOP.

---

## 0.13.2

- ⭐ Both README halves gained the **Allow** notification VS Code shows after an install,
  quoted verbatim, plus three ways to get it back. ⚠ It fades, and missing it leaves the task
  installed and listed while never starting on folder open.
- ⭐ Documented too: `claude plugin update` repairs the stored absolute path by itself, with
  nothing to re-run. Measured, and pinned by a selftest case.

---

## 0.13.1

- ⛔ The automatic-tasks permission did not travel with the task. VS Code asks for it with a
  NOTIFICATION, which fades - so the task was written, Run Task listed it, and it never ran.
  The grant now happens on the write.
- ⛔ The user-level command was shortened to `${workspaceFolder}/…`. A user-level task has NO
  workspace of its own, so that resolves against whatever project is open - wrong in every
  project, including the one it was written from. Absolute paths always, now.

---

## 0.13.0

- ⭐ **The watcher task moved to VS Code's USER-level `tasks.json`: written once, covers every
  project, no per-project reopen cycle, and nothing is placed in anybody's repository.**
  ⛔ The per-project file could never work on a first open: it is created by a session, and a
  session starts AFTER the folder is open - so the first open of every NEW project had no
  task, not once per machine but once per project.
  ⚠ The documentation says only that user-level tasks are limited to `shell` and `process`,
  and says nothing about `runOn: folderOpen`. ⭐ Measured 2026-08-27: it works. The terminal
  opened on the next folder open and the task appeared in Run Task.
- ⭐ A per-project task left by an earlier version is removed - it is ours, and leaving it
  would open a SECOND identical terminal. ⛔ Not when it is tracked by git; then it is only
  reported.
- ⛔ The selftest wrote to the REAL `%APPDATA%/Code/User/tasks.json` while "testing". Isolated,
  and the md5 is now verified unchanged across a run.

---

## 0.12.0

- ⛔ **The seeded config.json PINNED every value, so 0.11.0's new default could not reach a
  single installed machine.** Since 0.9.0 `seed_config()` copied the example verbatim, values
  included, and an explicit value always beats a code default. ⇒ It seeds the DOCUMENTATION
  only now: every `_`-prefixed explanation is kept and not one real key is written. ⭐ Adding
  a key becomes a deliberate pin rather than an accident of the day you installed.
- ⭐ `--status` gained a `pinned settings` line listing every key in your config.json that
  differs from the default. ⛔ Before it, "the update landed, the default moved, nothing
  happened" was invisible from outside.
- ⚠ Machines already seeded are NOT rewritten - the seed never overwrites. Run `--status` to
  see what you have pinned.

---

## 0.11.0

- ⭐ `auto_vscode_task` now defaults to **on**. ⛔ Off, the feature was undiscoverable: the
  hook's only channel was a SessionStart message, which reaches a MODEL's context rather than
  your screen — measured on two clean installs where the task never appeared and nothing said
  why. ⇒ The protection moved to the CONFLICT tests (tracked by git, unparseable) instead of a
  default that hid the feature. The ask-once machinery and its marker file are gone: switching
  it off is a decision, not a question to re-open every session.
- ⛔ `test_all.py` crashed while PRINTING a failure on a cp950 console. A reporter that dies
  while reporting is worse than none: the exit code says "failed" and the reason is gone.

---

## 0.10.0

- ⭐ A second skill ships with the plugin: `unattended-work`, how to work with nobody watching.
- ⭐ New `userConfig` option `announce_unattended_work` (default on). ⛔ It cannot disable the
  hook — a plugin's hooks always fire — so what it switches off is what the hook PRINTS.
  ⚠ An unrecognised value counts as ON: a reminder that silently stops is worse than a
  redundant one.

---

## 0.9.4

- ⛔ An uninstall CREATED a file: removing the task from a project that never had a
  `tasks.json` wrote a new empty one, so clearing a machine down left a `.vscode/` directory
  in every repository it touched.

---

## 0.9.3

- ⛔ The `auto_vscode_task` offer was spent by a single unseen message. The mark was written
  BEFORE the answer, and the message reaches a model's context rather than a screen — so a
  session that ended, or an agent that did not act on it, retired the feature for good. It
  counts misses now, up to three; ⭐ an actual answer (`--enable-auto-task` /
  `--disable-auto-task`) retires it immediately.

---

## 0.9.2

- `Memory/tasks/` is no longer tracked; it had shipped 80 KB of review reports.
- `test_all.py` runs all four checks with one command.

---

## 0.9.1

- CHANGELOG.md added. README and PROTOCOL no longer carry version history.
- ⛔ Two NUL bytes repaired in README.md; git had begun treating it as a binary file.

---

## 0.9.0

- `~/.claude/dispatch-guard/config.json` is created for you, from `config.example.json`. An
  existing file is never overwritten.
- `config.example.json` pinned `dispatch.task_root` to a path while the code default is
  `null`, meaning "choose automatically". Shipped as `null` now.
- README and PROTOCOL audited against the code, including the version range above.

---

## 0.8.0

- `--watch` **stops calling the API** after `idle_after_min` (default 15) with no session
  activity, and **keeps redrawing** the line.
- `Ctx` is drawn from the first second of a session, reading 0%. A payload with no such field
  draws `--`, never `0%`.
- All three bars share one `BAR_WIDTH`, widened from 6 to 9. The statusline goes from about
  75 to about 87 columns.
- The README example line became two, one per interface, plus a table of where each segment
  comes from.

---

## 0.7.2

- Cancelling an armed resume distinguishes three outcomes: not registered, deleted, and
  refused by the scheduler. The last two used to be merged.

---

## 0.7.1

- `statusline_install()` no longer overwrites a `settings.json` it cannot read either.
- After `--uninstall` the gate no longer claims nothing will wake later unless the scheduler
  actually agreed.

---

## 0.7.0

- ⛔ Fixes the `NameError` in the advisory above. The self-check now calls the real function.
- JSON files that cannot be read — a commented `tasks.json`, a `settings.json` with a
  trailing comma — are no longer overwritten.
- Statusline ownership tightened: it must contain both `usage.py` and `--statusline`.
- Uninstalling also switches `auto_statusline` off, or the next session put the line back.

---

## 0.6.0

- The statusline is adopted when nothing owns that slot.
- `auto_vscode_task` is offered by the hook, once, plus `--enable-auto-task` /
  `--disable-auto-task`.
- Repairing an existing VS Code task needs no agreement; creating one still does.

## 0.5.1 / 0.5.0

- A statusline pointing at an older version repairs itself.
- `auto_vscode_task`: the hook can write the watcher task into a project. Off by default.

## 0.4.1 / 0.4.0

- The gate forks its own background refresh, so the brake needs no statusline and no watcher.
  ⚠ **But see the advisory above: this did not work before 0.7.0.**
- A window below 1% is no longer discarded. The 7d segment used to vanish and 5h used to
  freeze at 0%.

---

## 0.3.0

- A complete uninstall, and `/dispatch-guard:uninstall`.

## 0.2.2 / 0.2.1 / 0.2.0

- The slash commands `/dispatch-guard:install` and `/dispatch-guard:status`.
- Re-running the installer repairs a statusline path left pointing at an older version.
- The install step became a script that finds its own path.

---

## 0.1.0

- First release.
