# -*- coding: utf-8 -*-
"""config.json 載入器 + 全專案路徑真相源。

消費者：所有 scripts/*.py。
路徑分兩層：ROOT = 專案根目錄（數據/配置/產出），SCRIPTS = 本檔所在目錄（腳本）。
排程時間不入配置：一律由追蹤對局 meta.json 的 switchClock + 3 分鐘推得。
"""
import glob
import json
import os
from datetime import datetime, timedelta

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPTS)

# 根目錄資源
CONFIG_PATH = os.path.join(ROOT, "config.json")
GAMES_DIR = os.path.join(ROOT, "games")
HTML_PATH = os.path.join(ROOT, "supremacy1914_dashboard.html")
VENV_DIR = os.path.join(ROOT, ".venv")
VENV_PY = os.path.join(VENV_DIR, "Scripts", "python.exe")
LOG_PATH = os.path.join(ROOT, "automation.log")

# 腳本路徑
def script(name):
    return os.path.join(SCRIPTS, name)

DEFAULTS = {
    "retryMinutes": 10,           # 窗口內重試間隔（分）
    "retryWindowHours": 4,        # 重試窗口時長（小時）
    "trackGameID": None,          # 面板預設開啟的對局；None = 取 gameID 最大者
}

SCHEDULE_OFFSET_MIN = 3        # 排程時間 = switchClock + 此偏移（分鐘）
SCHEDULE_FALLBACK = "17:03"    # 尚無任何 meta.json 時的回退排程時間


def load_config():
    cfg = dict(DEFAULTS)
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def schedule_time_from_meta():
    """回傳排程時間（HH:MM）= 追蹤對局的 switchClock + SCHEDULE_OFFSET_MIN 分鐘。

    對局選擇：trackGameID 指定者優先；未指定時取 meta 最新（updatedAt 最大）的對局。
    無任何 meta.json 時回退 SCHEDULE_FALLBACK（此時先開遊戲擷取一次即可校正）。
    """
    metas = []
    for mp in glob.glob(os.path.join(GAMES_DIR, "*", "meta.json")):
        try:
            with open(mp, encoding="utf-8") as f:
                m = json.load(f)
        except Exception:
            continue
        gid = str(m.get("gameID") or os.path.basename(os.path.dirname(mp)))
        metas.append((gid, m))
    chosen = None
    track = load_config().get("trackGameID")
    if track:
        chosen = next((m for gid, m in metas if gid == str(track)), None)
    if chosen is None and metas:
        chosen = max(metas, key=lambda gm: str(gm[1].get("updatedAt") or ""))[1]
    sc = (chosen or {}).get("switchClock") or "17:00"
    try:
        h, mi = (int(x) for x in str(sc).split(":"))
        dt = datetime(2000, 1, 1, h, mi) + timedelta(minutes=SCHEDULE_OFFSET_MIN)
        return dt.strftime("%H:%M")
    except Exception:
        return SCHEDULE_FALLBACK
