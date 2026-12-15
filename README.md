# Supremacy 1914 War Dashboard

> **Language**: **English** (current) · [繁體中文](README.zh-Hant.md)

Reads the live game state of an ongoing Supremacy 1914 match via the Chrome DevTools Protocol (CDP),
dumps it into daily JSON snapshots, and generates a single-page war dashboard with game / game-day
switchers. The dashboard is deployed to GitHub Pages, with daily automation scripts included.

🔗 **Live demo**: [noodles-lover.github.io/supremacy1914-dashboard](https://noodles-lover.github.io/supremacy1914-dashboard/)

## Features

- **Multi-game / multi-day**: one dashboard covers all tracked matches and daily snapshots, switchable on the fly
- **Player perspective**: view the game as any player; personal overview and trend charts are linked
- **Battle stats**: score, kills, losses, K/D, provinces and coalition
- **Trends & changes**: delta leaderboards, per-metric line charts across game days
- **Power / provinces / coalitions**: ranking charts, coalition score share
- **Daily automation**: Windows Task Scheduler-driven extract, rebuild and deploy
- **Bilingual UI**: 繁體中文 / English
- **Name display order**: nation-first or player-first, applied across the whole page, persisted in your browser
- **Search & jump**: search the player list / trend picker; click a highlighted name to jump to its row in the table

## Getting Started

### Requirements

- Python 3.10+
- Chrome
- `websockets` package
- Git (for GitHub Pages deployment)

### Install

```bash
git clone https://github.com/Noodles-Lover/supremacy1914-dashboard.git
cd supremacy1914-dashboard
python -m pip install websockets
```

### Launch Chrome with Remote Debugging

Log into the game first, then launch Chrome in remote-debugging mode (Chrome 136+ requires a dedicated
`user-data-dir`).

cmd / bash:

```
"C:/Program Files/Google/Chrome/Application/chrome.exe" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="C:/Users/<user>/chrome-debug-profile"
```

PowerShell (note the call operator `&`):

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --remote-allow-origins=* --user-data-dir="C:\Users\<user>\chrome-debug-profile"
```

Replace `<user>` with your actual username. The debug profile is a separate data directory: log into the
game inside that window on first launch, and the session will persist afterwards.

### Build the Dashboard

```bash
python scripts/extract_day.py      # Extract the current game day; the day's FIRST extraction auto-rebuilds the dashboard
python scripts/build_dashboard.py  # Manual rebuild (e.g. after data or style changes); --single <json path> builds a standalone page for one snapshot
```

Open the generated `supremacy1914_dashboard.html` in a browser. You can also jump straight to one match
with `?gameID=<gameID>` (the game switcher is hidden in that mode).

### Daily Automation (optional)

While a match is running, the whole pipeline can run itself every day (extract → rebuild → deploy to GitHub Pages):

```bash
python scripts/setup_automation.py   # One-time: registers the Windows scheduled task Supremacy1914Daily
```

From then on the pipeline runs daily at the tracked match's switch clock (`switchClock` in its `meta.json`)
plus 3 minutes (see [Configuration](#configuration) below). Note: extraction reads the game tab via CDP, so
Chrome and the game tab must stay open when the schedule fires; the script retries within a configurable
window. Prefer no scheduler? Double-click `scripts/run_daily.bat` for a one-off manual run.

## Scripts

All scripts live in `scripts/` and are run from the project root.

| Script | Purpose | Common commands |
|---|---|---|
| `scripts/extract_day.py` | Extracts one game day from the game tab via CDP into `games/{gameID}/data/`; the day's first extraction also rebuilds the dashboard | `python scripts/extract_day.py`<br>`python scripts/extract_day.py --no-build` (extract only) |
| `scripts/build_dashboard.py` | Reads all baseline snapshots and generates the single-page HTML with embedded data | `python scripts/build_dashboard.py`<br>`python scripts/build_dashboard.py --single <json path>` (single snapshot) |
| `scripts/run_daily.py` | Daily orchestrator: extract once the game day has advanced, rebuild, then deploy | `python scripts/run_daily.py` |
| `scripts/run_daily.bat` | Double-click entry point for Windows, incl. environment bootstrap | double-click |
| `scripts/deploy_ghpages.py` | Pushes the dashboard and data to the `gh-pages` branch via git worktree | `python scripts/deploy_ghpages.py`<br>`--no-push` (local test)<br>`--force` (redeploy) |
| `scripts/setup_automation.py` | Registers the Windows scheduled task `Supremacy1914Daily` | `python scripts/setup_automation.py` (one-time) |

## Data Layout

```
games/
└── {gameID}/
    ├── meta.json
    └── data/
        ├── day_{N}.json
        └── day_{N}_{timestamp}.json
```

`{gameID}` comes from the game URL and `{N}` is the game-day number. The day's first snapshot is the baseline
file; later snapshots that day are saved separately with a timestamp (the real extraction time is recorded in
the `reportedAt` field).
`meta.json` is maintained by the day's first extraction. `switchClock` (the daily game-day rollover time,
HH:MM) is auto-detected from the game's `nextDayTime` when first creating the entry, and is not overwritten
afterwards. Schedule time = switchClock + 3 minutes; if it is missing, no scheduled task is registered and
the scripts print a warning.
Dashboard data comes from public stats only (score / kills / losses / provinces / coalition score).

## Configuration

`config.json` (the project's single config file, loaded uniformly by `config.py`):

```json
{
  "retryMinutes": 10,
  "retryWindowHours": 1,
  "trackGameID": 10978513
}
```

| Key | Description |
|---|---|
| `retryMinutes` / `retryWindowHours` | Retry interval (minutes) and retry window length (hours) within the schedule window |
| `trackGameID` | The match the dashboard opens by default; `null` falls back to the largest gameID. The schedule time is also derived from this match's `switchClock` |

## License

[MIT](LICENSE) © 2026 Noodles-Lover
