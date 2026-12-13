# -*- coding: utf-8 -*-
"""config.json 載入器 — 全專案唯一配置來源。

消費者：run_daily.py / setup_automation.py（排程參數）、
build_dashboard.py（預設對局）、extract_day.py。
各局「我」的 ID 不在此配置，寫在 games/{gid}/meta.json。
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "config.json")

DEFAULTS = {
    "scheduleTime": "17:05",      # 每日排程時間（HH:MM）
    "retryMinutes": 10,           # 窗口內重試間隔（分）
    "retryWindowHours": 4,        # 重試窗口時長（小時）
    "trackGameID": None,          # 面板預設開啟的對局；None = 取 gameID 最大者
}


def load_config():
    cfg = dict(DEFAULTS)
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg
