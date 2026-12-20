# Supremacy 1914 戰況面板

> **語言切換**：[English](README.md) · **繁體中文**（當前）

透過 Chrome DevTools Protocol（CDP）讀取進行中的 Supremacy 1914 遊戲狀態，落地成每日 JSON 快照，
再產生可切換「對局 / 遊戲日」的單頁戰況面板。面板部署於 GitHub Pages，提供每日定時更新脚本。

🔗 **線上演示**：[noodles-lover.github.io/supremacy1914-dashboard](https://noodles-lover.github.io/supremacy1914-dashboard/)

## 功能特色

- **多對局 / 多遊戲日**：單一面板收錄所有對局與每日快照，下拉即時切換
- **玩家觀測**：可選擇任一玩家進行觀測，英雄卡、敵情、趨勢圖與高亮條目皆跟隨該選擇
- **統計數據**：分數、擊殺比、擊殺、陣亡、領地、佔領、被佔領
- **當前值與變化並列**：各類數值的排行圖搭配增幅榜（分數 / 擊殺 / 陣亡 / 領地 / 聯盟）；還有亡國名單
- **趨勢圖**：查看特定玩家的游戲數值折線圖，可切換累計值 / 每日增量
- **聯盟**：圓餅圖，顯示各聯盟分數占比、玩家組成
- **每日自動化**：Windows 工作排程定時擷取、重建並部署
- **雙語介面**：繁體中文 / English
- **搜尋與跳轉**：玩家表可搜尋；點擊可點擊的名稱即跳至該玩家在表中的位置

## 快速開始

### 需求

- Python 3.10+
- Chrome 瀏覽器
- `websockets` 套件
- Git（部署到 GitHub Pages 時）

### 安裝

```bash
git clone https://github.com/Noodles-Lover/supremacy1914-dashboard.git
cd supremacy1914-dashboard
python -m pip install websockets
```

### 啟動 Chrome 遠端除錯

先登入遊戲，再以遠端除錯模式啟動 Chrome（Chrome 136+ 需指定獨立的 `user-data-dir`）。

cmd / bash：

```
"C:/Program Files/Google/Chrome/Application/chrome.exe" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="C:/Users/<user>/chrome-debug-profile"
```

PowerShell（須加呼叫操作符 `&`）：

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="C:\Users\<user>\chrome-debug-profile"
```

`<user>` 換成實際使用者名稱。debug profile 是獨立的資料目錄，首次啟動後須在該視窗登入遊戲，之後會保持登入態。

### 生成面板

```bash
python scripts/extract_day.py      # 擷取目前的遊戲日；當日首次擷取會「自動重建面板」，無須再手動執行下一條
python scripts/build_dashboard.py  # 手動重建面板（例如資料或樣式變更後）；--single <json路徑> 可為單一快照生成獨立頁
```

以瀏覽器開啟生成的 `supremacy1914_dashboard.html` 即可查看；亦可用 `?gameID=<對局編號>` 直達單一對局（此時頁面不顯示對局切換器）。

### 每日自動化（可選）

遊戲進行中時，可讓整個流程每天自動跑（擷取 → 重建面板 → 部署到 GitHub Pages）：

```bash
python scripts/setup_automation.py   # 一次性：註冊 Windows 工作排程 Supremacy1914Daily
```

之後每天會於追蹤對局的切日鐘點（meta.json 的 `switchClock`）+ 3 分鐘自動執行並註冊排程（詳見下方「配置設定」）。注意：擷取依賴 CDP 讀取遊戲分頁，排程觸發時 Chrome 與遊戲分頁須保持開啟，窗口內會自動重試。不想用排程時，雙擊 `scripts/run_daily.bat` 也可手動跑一次完整流程。

### 發佈程式碼變更

push 到 `main` 只更新原始碼，線上頁面不會自動更新，須手動部署更新：

```bash
python scripts/deploy_ghpages.py
```

部署腳本會以 `main` 的模板／腳本搭配本機最新的 `games/` 資料重建頁面，並推送至 `gh-pages`。

## 腳本說明

所有腳本位於 `scripts/`，並從專案根目錄執行。

| 腳本 | 用途 | 常用指令 |
|---|---|---|
| `scripts/extract_day.py` | 透過 CDP 從遊戲分頁擷取單日資料，寫入 `games/{gameID}/data/`；當日首次擷取會順便重建面板 | `python scripts/extract_day.py`<br>`python scripts/extract_day.py --no-build`（只擷取） |
| `scripts/build_dashboard.py` | 讀取所有基準快照，內嵌資料生成單頁 HTML | `python scripts/build_dashboard.py`<br>`python scripts/build_dashboard.py --single <json路徑>`（單一快照） |
| `scripts/run_daily.py` | 每日編排：確認遊戲日遞增後擷取、重建並部署 | `python scripts/run_daily.py` |
| `scripts/run_daily.bat` | Windows 雙擊入口，含執行環境準備 | 雙擊執行 |
| `scripts/deploy_ghpages.py` | 以 `main` 的程式碼搭配本機最新 `games/` 資料重建頁面，再以 git worktree 推送面板與資料至 `gh-pages` 分支 | `python scripts/deploy_ghpages.py`<br>`--no-push`（本機測試）<br>`--force`（重新部署） |
| `scripts/setup_automation.py` | 註冊 Windows 工作排程 `Supremacy1914Daily` | `python scripts/setup_automation.py`（一次性） |

## 資料結構

```
games/
└── {gameID}/
    ├── meta.json
    └── data/
        ├── day_{N}.json
        └── day_{N}_{timestamp}.json
```

`{gameID}` 取自遊戲網址，`{N}` 為遊戲日天數。當日首次快照為基準檔，後續快照加時間戳獨立存檔（真實擷取時刻記錄在 `reportedAt` 欄位）。
`meta.json` 由當日首次抽取維護：`switchClock`（每日切日鐘點，HH:MM）在首次建立時由遊戲的 `nextDayTime` 自動偵測填入，之後不會覆蓋。排程時間 = switchClock + 3 分鐘；若缺失則不註冊每日排程，腳本會印出警告。
面板資料取自公開統計（分數 / 擊殺 / 損失 / 領地 / 聯盟分數）。

## 配置設定

`config.json`（全專案唯一配置檔，由 `config.py` 統一載入）：

```json
{
  "retryMinutes": 10,
  "retryWindowHours": 1,
  "trackGameID": 10978513
}
```

| 鍵 | 說明 |
|---|---|
| `retryMinutes` / `retryWindowHours` | 窗口內重試間隔（分）、重試窗口時長（小時） |
| `trackGameID` | 面板預設開啟的對局；`null` 時取 gameID 最大者。排程時間也依此對局的 `switchClock` 推算 |

## 授權

[MIT](LICENSE) © 2026 Noodles-Lover
