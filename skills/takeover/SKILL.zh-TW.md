# 接手先前 session 的角色（takeover 正體中文對照）

> ⚠ **這是給人讀的參考翻譯，不是 skill 本身。**
> skill 只讀同目錄的 [SKILL.md](SKILL.md)，英文版才是唯一有效的依據。
> 英文版更新後這份可能落後；兩邊不一致時以英文版為準。

這台電腦上先前 session 的對話紀錄是完整的原始紀錄：擁有者的每則訊息、代理的每個回覆、每個動作和結果、它看過的每則附加資訊。
讀它、接下角色、繼續工作。你用**你自己的**登入工作；先前那個 session 的任何東西都不會被改。

```bash
TK="bash ~/.claude/dispatch-guard/run.sh takeover.py"       # Windows：%USERPROFILE%\.claude\dispatch-guard\run.cmd takeover.py
```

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
6. **用幾行告訴擁有者**：讀了什麼、任務做到哪裡、接下來做什麼 —— 然後繼續。盡早寫一份你自己的 HANDOFF.md。

## 補充

- 登入**沒換**的話，直接繼續先前那個 session 就好；接手是給它無法繼續時用的。
- 只能接手**這台電腦**上的 session（紀錄存在本機）。超過 Claude Code 清理期限（預設約 30 天）的紀錄已經不在：
  `find --days N` 往更早找，`--deep` 讀整個檔案，`--config-dir <資料夾>` 加入另一個 Claude 設定資料夾。
- 對話內容一律不過濾（擁有者 2026-12-16）；只有像 token、secret、password、api key 這類憑證欄位的值會顯示成 `<redacted>`。
- 絕不修改、複製或搬移對話紀錄，也絕不嘗試讓先前那個 session 用另一個登入繼續。

ADR：dispatch-guard repo 的 `Memory/tasks/20261216-005500-session-takeover/`。
