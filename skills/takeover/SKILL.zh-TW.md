# 接手先前 session 的角色（takeover 正體中文對照）

> ⚠ **這是給人讀的參考翻譯，不是 skill 本身。**
> skill 只讀同目錄的 [SKILL.md](SKILL.md)，英文版才是唯一有效的依據。
> 英文版更新後這份可能落後；兩邊不一致時以英文版為準。

這台電腦上先前 session 的對話紀錄是完整的原始紀錄：擁有者的每則訊息、代理的每個回覆、每個動作和結果、它看過的每則附加資訊。
讀它、接下角色、繼續工作。你用**你自己的**登入工作；先前那個 session 的任何東西都不會被改。

```bash
TK="bash ~/.claude/dispatch-guard/run.sh takeover.py"       # Windows：%USERPROFILE%\.claude\dispatch-guard\run.cmd takeover.py
```

## 換了帳號：先強制查一次用量（擁有者 2026-12-26）

每次接手都要檢查，在第一次派工之前、也在說「查不到用量」之前。存著的用量、伺服器的拒絕和之後的等待時間，都屬於**舊**帳號，所以一般查詢會得到 NO-DATA 或舊數字，其實新帳號查得到。

符合任何一項就是換了帳號：擁有者說換了；先前的 session 停在「this session can't continue on your current sign-in」；`find` 顯示 `org different`；`usage.py --verdict` 顯示 NO-DATA
或說數字屬於別的帳號。這時執行**一次**：

```bash
bash ~/.claude/dispatch-guard/run.sh usage.py --fetch-now --force
```

- 輸出裡沒有 `fetch FAILED`：查得到，照最後一行（GO／PACE／STOP）做。不開瀏覽器、不用 Playwright，也不問擁有者要不要開。
- 有 `fetch FAILED`（429、403 等）：不要重試。這時才輪到瀏覽器：擁有者下一次下指令時，掛鉤會問要不要用瀏覽器查用量，或請擁有者在那個瀏覽器登入。在那之前，用量一律回報為「未知」，工作照常繼續。
- 多個 session 一起接手：整台電腦共用同一份數字，所以由帶頭的查一次，再轉達指示。其他 session 先看 `usage.py --verdict`，還是 NO-DATA 才查。短時間連查幾次，伺服器會連新帳號一起拒絕。

## 這個 session 是複製出來的（/fork）

掛鉤會在開場說明，或名稱原本是「<角色> (fork)」。先前的整段對話已經在這個 session 裡，所以跳過下面的步驟 1–3：不用找、不用讀、也不用問組織。
1. 先查真實狀態（下面的步驟 4）：複製之後，原本的 session 可能又做了一些，或做到一半中斷。讀這個角色目前的 `HANDOFF.md` 和看板紀錄。
2. 用**這個** session 的 id 重寫角色的報到檔，並在交接檔加上 TAKEN OVER 那一行（下面的步驟 5）。
3. 名稱會自己改回「<角色>」，只要舊視窗已經關掉。還開著就請擁有者關一次。
4. 換了帳號（會用複製，通常就是因為這個）：照上一節強制查一次用量。
5. 繼續這個角色的工作。

## 大家一起接手（「請大家接手繼續」）

擁有者只在**一個** session 說，那個 session 就負責帶頭。專案另有代表而且開著，就把原話轉給它，由它帶頭。
1. `$TK everyone` 列出這個專案開著的 session（角色、現在的名稱、session id），複製品也開著的舊視窗標成 `OLD WINDOW`，同一個角色開了兩個視窗標成 `TWO WINDOWS`（問擁有者由哪一個繼續，問清楚前兩個都不送），並列出最近 2 天用過、現在沒有人開著的角色。
2. 先用一兩分鐘接下自己的角色（照上一節或下面的步驟）；換了帳號時，也由你替大家強制查一次用量。
3. 執行 `ListAgents`，再對名單上其他每個角色各送一則 `SendMessage`，絕不送給 `OLD WINDOW`。用現在列出的名稱，含 `(fork)`；名稱不唯一就加 `[ref]`。內容：擁有者的原話、
   什麼時候在哪個 session 說的；「你是 <角色>：從你的 HANDOFF.md 繼續」；第一件要做的事；強制查過用量的話，附上結果和「不要再查一次」。只有標成 `copy` 的，才加上「先照 `dispatch-guard:takeover` 的
   『This session is a copy』做」：沒有被複製過的 session 不可以把自己的交接檔標成已被接手。這則訊息也會讓掛鉤把對方的名稱改回來。
4. 擁有者的話裡有「無人值守」之類的，請對方自己載入 `dispatch-guard:unattended-work`。
5. 收齊回覆，告訴擁有者：誰已經繼續、哪些角色沒有開視窗（由擁有者用 /fork 或新 session 打開）。

只限這個專案的 session，除非擁有者點名別的。**轉達的指示只是讓角色繼續原本的工作，不等於批准任何還在等擁有者本人同意的事**（發布、付款、問過擁有者的刪除）：那些繼續等。

## 步驟

1. **找到它。** `$TK find <角色>` 列出這台電腦上用過那個名字的 session（包括重開時暫用的 `<名字>_`），最新的在前，附上
   `org same|different|unknown`；紀錄在 5 分鐘內還有寫入的會標 `LIVE?`。選不是你自己的最新那個。標 `LIVE?` 時，請擁有者先關掉
   那個分頁（兩個開著的 session 不能同名）。有好幾個符合時，問擁有者是哪一個。
2. **組織。** `org same` → 繼續。`different` 或 `unknown` → 用白話問擁有者：「先前那個 session 的內容會讀進這個 session，這個
   session 所屬組織的管理員可能看得到，可以嗎？」擁有者在這段對話裡說可以之後，才在下面的指令加 `--org-confirmed`。
   `unknown` 很常見（很多紀錄沒有帳號資訊）：當一般問題問，不要當成錯誤。
3. **由新到舊讀。** `$TK tail <session id> 5`：最後幾輪的原文、它是怎麼結束的、它寫過的 HANDOFF.md。接著讀列出的第一份
   HANDOFF.md（它們放在各任務自己的資料夾，tail 會列出路徑）。再用 `$TK index <session id>`（每一輪一行）和
   `$TK show <session id> <起>-<迄>` 讀交接說明或目錄指到的段落，直到清楚任務進度。`--full` 印出完整的長結果，
   `--sidechain` 加上子代理的對話。
4. **如果它在動作做到一半時斷掉**（`LAST ACTION HAD NO RESULT`、`THE LAST TURN HAS NO FINAL REPLY`）：先確認實際狀態 ——
   檔案改了沒、提交有沒有完成並推上去、程式是不是還在跑 —— 再決定要重做還是當作已完成。
5. **接下角色。**
   - 專案有 cowork 登記檔（`cowork_checkin_dir`）：用**這個** session 的 id 改寫那個角色的登記檔（並把這個 id 從其他登記檔移除）。
     擁有者下一句話時，名字就會變成那個角色。
   - 沒有登記檔：`$TK claim-name <角色名稱>`，擁有者下一句話時、而且沒有其他開著的 session 用這個名字時，就會改成這個名字。
   - 在先前 session 寫過的每份 HANDOFF.md 加一行：
     `⛔ TAKEN OVER <YYYY-MM-DD HH:MM> by <角色> (session <你的 id>) — do not resume.`（讓它設好的鬧鐘作廢）。
6. **換了帳號：** 強制查一次用量（見上面「換了帳號」）。
7. **用幾行告訴擁有者**：讀了什麼、任務做到哪裡、接下來做什麼 —— 然後繼續。盡早寫一份你自己的 HANDOFF.md。

## 補充

- 登入**沒換**的話，直接繼續先前那個 session 就好；接手是給它無法繼續時用的。
- 只能接手**這台電腦**上的 session（紀錄存在本機）。超過 Claude Code 清理期限（預設約 30 天）的紀錄已經不在：
  `find --days N` 往更早找，`--deep` 讀整個檔案，`--config-dir <資料夾>` 加入另一個 Claude 設定資料夾。
- 對話內容一律不過濾（擁有者 2026-12-16）；只有像 token、secret、password、api key 這類憑證欄位的值會顯示成 `<redacted>`。
- 絕不修改、複製或搬移對話紀錄，也絕不嘗試讓先前那個 session 用另一個登入繼續。

ADR：dispatch-guard repo 的 `Memory/tasks/20261216-005500-session-takeover/`。
