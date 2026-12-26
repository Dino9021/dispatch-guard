# CodexSwitch：用還有額度的帳號跑 Codex（codexswitch 正體中文對照）

> ⚠ **這是給人讀的參考翻譯，不是 skill 本身。**
> skill 只讀同目錄的 [SKILL.md](SKILL.md)，英文版才是唯一有效的依據。
> 英文版更新後這份可能落後；兩邊不一致時以英文版為準。

一個 Codex 帳號 = 一個存著自己登入的 `CODEX_HOME` 資料夾。**每次呼叫**時在 `codex` 前面寫 `CODEX_HOME=<資料夾>` 來選帳號；
全域的 `~/.codex` 不會被改，其他 session 不受影響。帳號由擁有者登記；代理只讀清單、做選擇。

程式隨 dispatch-guard 一起安裝，經由版本無關的啟動入口執行：

```bash
CS="bash ~/.claude/dispatch-guard/run.sh codexswitch.py"        # Windows：%USERPROFILE%\.claude\dispatch-guard\run.cmd codexswitch.py
```

⭐ **為什麼要照做：** 有登記帳號時，dispatch-guard 會擋下你**第一次**沒指定帳號的 Codex 呼叫（每個代理一次，子代理也算）。
被擋是規則在運作：照下面的步驟選帳號；如果你真的要用預設登入，再送一次同樣的呼叫就會放行。

## 步驟 1. 看哪些帳號還有額度（便宜、有快取）

```bash
$CS quota --json          # 或 `$CS quota` 看好讀的清單
```

帳號依剩餘額度排序，以「5 小時剩餘」和「7 天剩餘」中較小的那個為準。每個帳號有：`id`、`name`、`codex_home`、`ok`、
`five_left`／`week_left`（剩餘百分比）、`five_reset`／`week_reset`（epoch 秒）、`usable_left`（兩者中較小的）、
`age_s`（量測多久了）、`error`（`ok` 為 false 時）。
- `source` 說明是快取還是剛量的。300 秒內的量測會沿用，較舊的會自動重量，不必手動刷新。
- `--refresh` 只用在「上一次呼叫因額度失敗」；絕不放在迴圈裡（60 秒內本來就不會重量）。
- `ok: false`／`UNKNOWN` = 量不到（沒登入、探測失敗）：不能用。
- 任一個窗口剩 0 = 到那個窗口重設前都不能用。
- 在 Windows 上，`quota` 也會把 Codex 需要的 `[windows] sandbox` 設定寫進每個帳號資料夾。

## 步驟 2. 選帳號（建議規則，可自行調整）

選第一個 `ok: true` 且 `usable_left` 大約 10 以上的帳號。長工作優先選 `week_left` 較大的。如果登記的帳號全都不能用，
問 dispatch-guard 預設登入的狀況（`bash ~/.claude/dispatch-guard/run.sh usage.py --codex-verdict`）；也不能用的話，
把最早的重設時間記在進度紀錄、先做別的事，時間到再試。不要問擁有者。

## 步驟 3. 用那個帳號跑 Codex —— 資料夾要照字面寫

```bash
CODEX_HOME=<照 codex_home 印出來的樣子> codex exec --skip-git-repo-check -s read-only -C <工作資料夾> -o <任務資料夾>/codex-NN-out.md - < <任務資料夾>/codex-NN-prompt.md > <任務資料夾>/codex-NN-log.txt 2>&1
```

- 絕對路徑照 `codex_home` 印出來的寫：不用 `~`、不用 `$變數`、不用子 shell、不先 `export`。
  dispatch-guard 從指令的字面文字判斷帳號；其他寫法都算「帳號未知」。
- 優先用這種照字面寫的方式，不要用 `$CS run <名稱> -- codex ...`：`run` 是在程式裡設定資料夾，沒有任何檢查看得到它用哪個帳號。
- 呼叫 Codex 的其他細節（prompt 從 stdin 給、`-C`、`-o`、log、批次）照你專案自己的 Codex 說明和 dispatch-guard 的 Codex 判定
  （`usage.py --codex-verdict --codex-home <資料夾>`）。
- 那次呼叫的對話紀錄、log 和圖片會放在那個帳號的資料夾，不在 `~/.codex`，而且是暫時的：呼叫一結束就把專案需要的複製進專案
  （`dispatch-guard:dispatch-protocol`〈Codex 自己留的那一份是暫時的〉）。

## 步驟 4. 呼叫因額度失敗時

（`Your workspace is out of credits`、`usage_limit_reached`、`usageLimitExceeded`）代表那個帳號暫時用完了：
跑一次 `$CS quota --json --refresh`，照步驟 2 選下一個帳號，重試一次。在進度紀錄寫下離開哪個帳號、換到哪個、為什麼。
不要一直輪換帳號。

## 其他唯讀指令

```bash
$CS list              # id、名稱、是否已登入、照字面的 CODEX_HOME
$CS path <名稱|id>    # 印出資料夾
```

哪個是預設帳號？`~/.codex`（直接打 `codex` 用的那個）可能和某個登記的帳號是同一個登入、共用額度。登記帳號的額度以 `quota`
清單為準，兩邊不要相加。

## 絕不

- 執行 `register`、`remove` 或選單、登入、刪除任何東西 —— 只有擁有者能在終端機做（沒有終端機時程式本來就會拒絕）；
- 印出、複製、搬移或提交任何 `auth.json`，或手動改 `registry.json`／`quota.json`；
- 使用重設額度（dispatch-guard 也會擋）；
- 為了繞過限制而輪換帳號：只照步驟 4 換；
- 用 Codex 做擁有者沒同意交給外部服務的工作。

使用多個帳號是否符合服務條款，由擁有者自行確認。

## 東西放在哪裡

帳號：`<root>/<名稱>/`（它的登入，權限 0600），索引 `<root>/registry.json`，額度快取 `<root>/quota.json`；
`<root>` 是 `$CODEXSWITCH_ROOT`，沒設就是 `~/.codex-acct`。登記與刪除帳號：README 的「多個 Codex 帳號」。
ADR：dispatch-guard repo 的 `Memory/tasks/20261212-150800-codexswitch-into-plugin/`。
