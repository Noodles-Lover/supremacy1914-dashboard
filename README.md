# Supremacy 1914 戰況面板

透過 Chrome DevTools Protocol（CDP）讀取進行中的 Supremacy 1914 遊戲狀態，落地成每日 JSON 快照，
再產生可切換「對局 / 遊戲日」的單頁戰況面板。面板部署於 GitHub Pages，每日定時更新。

🔗 **線上演示**：[noodles-lover.github.io/supremacy1914-dashboard](https://noodles-lover.github.io/supremacy1914-dashboard/)

## 功能特色

- **多對局 / 多遊戲日**：單一面板收錄所有對局與每日快照，下拉即時切換
- **玩家視角**：可選擇以任一玩家身份觀看，個人概覽與趨勢圖連動
- **戰況統計**：分數、擊殺、損失、KDA、領地與所屬聯盟
- **趨勢與變化**：增量條形圖、指標隨遊戲日變化折線圖
- **戰力 / 領土 / 聯盟**：排行圖表、聯盟分數佔比環形圖
- **每日自動化**：Windows 工作排程定時擷取、重建並部署
- **雙語介面**：繁體中文 / English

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
python extract_day.py      # 擷取目前的遊戲日；當日首次擷取會「自動重建面板」，無須再手動執行下一條
python build_dashboard.py  # 手動重建面板（例如資料或樣式變更後）；--single <json路徑> 可為單一快照生成獨立頁
```

以瀏覽器開啟生成的 `supremacy1914_dashboard.html` 即可查看。

## 腳本說明

| 腳本 | 用途 | 常用指令 |
|---|---|---|
| `extract_day.py` | 透過 CDP 從遊戲分頁擷取單日資料，寫入 `games/{gameID}/data/`；當日首次擷取會順便重建面板 | `python extract_day.py`<br>`python extract_day.py --no-build`（只擷取） |
| `build_dashboard.py` | 讀取所有基準快照，內嵌資料生成單頁 HTML | `python build_dashboard.py`<br>`python build_dashboard.py --single <json路徑>`（單一快照） |
| `run_daily.py` | 每日編排：確認遊戲日遞增後擷取、重建並部署 | `python run_daily.py` |
| `run_daily.bat` | Windows 雙擊入口，含執行環境準備 | 雙擊執行 |
| `deploy_ghpages.py` | 以 git worktree 將面板與資料推送至 `gh-pages` 分支 | `python deploy_ghpages.py`<br>`--no-push`（本機測試）<br>`--force`（重新部署） |
| `setup_automation.py` | 註冊 Windows 工作排程 `Supremacy1914Daily` | `python setup_automation.py`（一次性） |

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
`meta.json` 由當日首次抽取自動寫入：`switchClock` 為推算的每日切日鐘點、`myID` 為自動偵測的「我」的玩家 ID（偵測失敗時為占位值，可手改）。
面板資料取自公開統計（分數 / 擊殺 / 損失 / 領地 / 聯盟分數）。

## 配置設定

`config.json`（全專案唯一配置檔，由 `config.py` 統一載入）：

```json
{
  "scheduleTime": "15:55",
  "retryMinutes": 10,
  "retryWindowHours": 1,
  "trackGameID": null
}
```

| 鍵 | 說明 |
|---|---|
| `scheduleTime` / `retryMinutes` / `retryWindowHours` | 每日排程時間、窗口內重試間隔（分）、重試窗口時長（小時） |
| `trackGameID` | 面板預設開啟的對局；`null` 時取 gameID 最大者。多對局並存時指定目前追蹤的對局 |

「我」的玩家 ID 不在此配置：每場遊戲 ID 不同，故寫在各局的 `games/{gameID}/meta.json` 的 `myID`（抽取時自動偵測寫入，可手改）。

修改排程時間後重跑 `python setup_automation.py` 即生效。部署以遊戲日較上次遞增為條件，時間設定留有緩衝即可。
本機推送使用 HTTPS + Git Credential Manager。
