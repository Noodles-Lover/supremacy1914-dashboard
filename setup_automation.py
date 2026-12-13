# -*- coding: utf-8 -*-
"""
Supremacy 1914 — 一次性自動化設定（僅需執行一次）。

職責：
  1. 確保 games/{gameID}/meta.json 存在並含 switchClock（切日鐘點）。
     若遊戲分頁當下開著 → 即時擷取取得；否則用預設 17:00（遊戲開啟後重跑本腳本會自動校正）。
  2. 用 Windows 工作排程器（schtasks）註冊每日工作 Supremacy1914Daily，
     以系統 py 啟動器（C:\Windows\py.exe，全機標準路徑）執行 run_daily.py
     （run_daily.py 內含 .venv 自癒與自體日誌）。
     排程時間取自 config.json 的 scheduleTime（預設 17:05，可手動編輯）。
  3. 推送認證（本機 git push 用）：優先 SSH——remote 為 git@ / ssh:// 即視為已設定，
     無需任何 PAT；僅當 remote 仍是 HTTPS 且提供 GITHUB_PAT 時，才回退將 PAT 嵌入 remote URL。
     （部署本身由 GitHub Actions 用 GITHUB_TOKEN 完成，與本機推送認證方式無關。）

用法：
  python setup_automation.py
  GITHUB_PAT=ghp_xxx python setup_automation.py     # 僅 HTTPS 舊方案才需要，SSH 方案免設
"""
import os
import sys
import json
import shutil
import subprocess
import datetime
import tempfile

import config

BASE = os.path.dirname(os.path.abspath(__file__))
VENV_PY = os.path.join(BASE, ".venv", "Scripts", "python.exe")
EXTRACT = os.path.join(BASE, "extract_day.py")
DAILY = os.path.join(BASE, "run_daily.py")

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


def log(m):
    print(m, flush=True)


def get_username():
    """取得目前登入使用者（DOMAIN\\user 或 user@domain），用於任務主體。"""
    try:
        out = subprocess.run(["whoami"], capture_output=True, text=True)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    return os.environ.get("USERNAME", "SYSTEM")


def build_task_xml(schedule_time, launcher_py, launcher_args, daily_path, username):
    """產生一個健壯的 Windows 任務計劃器 XML 定義。

    關鍵設定（解決排程靜默失效）：
      - 以系統 py 啟動器啟動 run_daily.py（不再經 cmd /c .bat 包裝，
        避免排程上下文裡 cmd 啟動 .bat 瞬間 255 失敗且零日誌的陷阱）
      - StartWhenAvailable=true      ：錯過排程（如筆電休眠喚醒）後盡快補跑
      - DisallowStartIfOnBatteries=false ：即便用電池也照常執行
      - StopIfGoingOnBatteries=false      ：切到電池不中途中止
      - RestartOnFailure（3 次/間隔 1 分）：啟動失敗自動重試
      （注意：LogonType=InteractiveToken 已隱含「登入後才執行」，故不另加 RunOnlyIfLoggedOn，
       該元素會觸發 schtasks /Create /XML 的 schema 校驗錯誤。）
    """
    today = datetime.date.today().isoformat()
    start = f"{today}T{schedule_time}:00"
    xml = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Date>{today}T00:00:00</Date>
    <Author>{username}</Author>
    <Description>Supremacy 1914 每日擷取與部署（由 run_daily.py 執行）</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>{start}</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay>
        <DaysInterval>1</DaysInterval>
      </ScheduleByDay>
    </CalendarTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{username}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <RestartOnFailure>
      <Interval>PT1M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT1H</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{launcher_py}</Command>
      <Arguments>{launcher_args + " " if launcher_args else ""}"{daily_path}"</Arguments>
    </Exec>
  </Actions>
</Task>'''
    return xml


def _python_works(cmd):
    """實測該 python 命令是否可用（含 venv 模組）。
    py 啟動器的註冊標籤可能指向已解除安裝的直譯器（殘留註冊），不可盲信。"""
    try:
        return subprocess.run([*cmd, "-c", "import sys, venv"],
                              capture_output=True, timeout=30).returncode == 0
    except Exception:
        return False


def find_task_launcher():
    """實測並回傳排程任務可用的 (command, args_prefix)。
    優先全機標準的 py 啟動器（無使用者名與版本號）；其 -3 標籤可能指向
    已解除安裝的直譯器（殘留註冊），故必須實測，失敗時回退 PATH 上的 python。
    回退路徑為註冊當下的快照，換機器重跑 setup 即自動更新。"""
    py = r"C:\Windows\py.exe"
    if os.path.isfile(py):
        if _python_works([py, "-3"]):
            return py, "-3"
        log("[WARN] py -3 指向的直譯器不可用（疑似殘留註冊），改探測 PATH 上的 python。")
    for name in ("python", "python3"):
        exe = shutil.which(name)
        if exe and _python_works([exe]):
            return exe, ""
    return None, None


def register_task(schedule_time):
    """用 XML 定義註冊/覆寫 Supremacy1914Daily 任務；失敗則回退簡易 /Create。"""
    cmd, argpfx = find_task_launcher()
    if not cmd:
        log("[ERR] 找不到實測可用的 python（py 啟動器與 PATH 皆失敗），無法註冊排程。請先安裝 Python。")
        return False
    username = get_username()
    xml = build_task_xml(schedule_time, cmd, argpfx, DAILY, username)
    fd, tmp = tempfile.mkstemp(suffix=".xml", prefix="s1914_task_")
    os.close(fd)
    try:
        # schtasks /Create /XML 需要 UTF-16 LE（含 BOM）
        with open(tmp, "w", encoding="utf-16") as f:
            f.write(xml)
        res = subprocess.run(
            ["schtasks", "/Create", "/TN", "Supremacy1914Daily", "/XML", tmp, "/F"],
            capture_output=True, text=True)
        if res.returncode == 0:
            log(f"[OK] 已用健壯 XML 定義註冊工作排程 Supremacy1914Daily（每日 {schedule_time}）。")
            log("     關鍵設定：直接 python 啟動 / 喚醒補跑 / 允許電池執行 / 啟動失敗自動重試 3 次。")
            return True
        log(f"[WARN] XML 註冊失敗：{res.stderr.strip() or res.stdout.strip()}；回退簡易註冊…")
    finally:
        try:
            os.remove(tmp)
        except Exception:
            pass
    # 回退：簡易註冊（仍可用，但無電池/補跑強化）
    arg = f"{argpfx} " if argpfx else ""
    res = subprocess.run(
        ["schtasks", "/Create", "/TN", "Supremacy1914Daily",
         "/TR", f'"{cmd} {argpfx}" "{DAILY}"' if argpfx else f'"{cmd}" "{DAILY}"',
         "/SC", "DAILY", "/ST", schedule_time, "/F"],
        capture_output=True, text=True)
    if res.returncode == 0:
        log(f"[OK] 已註冊工作排程 Supremacy1914Daily（每日 {schedule_time}，簡易模式）。")
        return True
    log(f"[ERR] 註冊失敗：{res.stderr.strip()}\n可手動執行：schtasks /Create /TN Supremacy1914Daily /TR \"\\\"{cmd} {arg}\\\" \\\"{DAILY}\\\"\" /SC DAILY /ST {schedule_time} /F")
    return False


def main():
    games_dir = os.path.join(BASE, "games")

    # 0) 讀取自動化設定（使用者可手動編輯 config.json 調整排程時間 / 重試參數）
    if not os.path.exists(config.CONFIG_PATH):
        with open(config.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config.DEFAULTS, f, ensure_ascii=False, indent=2)
        log(f"[OK] 已建立 config.json（預設排程 {config.DEFAULTS['scheduleTime']}，可手動編輯後重跑本腳本生效）。")
    cfg = config.load_config()

    # 1) 確保 meta.json 存在（遊戲開著則即時擷取；否則用預設，日後重跑自動校正）
    meta = None
    if os.path.isdir(games_dir):
        for gid in os.listdir(games_dir):
            mp = os.path.join(games_dir, gid, "meta.json")
            if os.path.exists(mp):
                meta = json.load(open(mp, encoding="utf-8"))
                break
    if not meta:
        log("[..] 嘗試即時擷取以建立 meta.json（含 switchClock / 我的 ID）…")
        try:
            subprocess.run([VENV_PY, EXTRACT, "--no-build"], cwd=BASE)
            if os.path.isdir(games_dir):
                for gid in os.listdir(games_dir):
                    mp = os.path.join(games_dir, gid, "meta.json")
                    if os.path.exists(mp):
                        meta = json.load(open(mp, encoding="utf-8"))
                        break
        except Exception as e:
            log(f"[WARN] 即時擷取失敗：{e}")
        if not meta:
            log("[WARN] 無法建立 meta.json（遊戲未開）。排程仍會註冊；開遊戲後重跑本腳本可補建。")

    st = cfg.get("scheduleTime", "17:05")
    log(f"排程時間：每日 {st}（來源：config.json 手動設定）")

    # 2) 註冊 Windows 工作排程器（用健壯 XML 定義，避免靜默失效）
    register_task(st)

    # 3) 推送認證：SSH 優先（推薦，無需 PAT）
    #    remote 已是 SSH（git@ / ssh://）即表示用 SSH key 部署，無需任何憑證設定。
    #    僅當 remote 仍是 HTTPS 且提供 GITHUB_PAT 時，才回退嵌入 PAT（舊方案）。
    try:
        cur = subprocess.run(["git", "remote", "get-url", "origin"], cwd=BASE,
                             capture_output=True, text=True).stdout.strip()
    except Exception:
        cur = ""
    if cur.startswith("git@") or cur.startswith("ssh://"):
        log(f"[OK] remote 為 SSH（{cur.split('@')[-1]}），已用 SSH key 部署，無需 PAT，每日推送免互動。")
    elif os.environ.get("GITHUB_PAT"):
        pat = os.environ["GITHUB_PAT"]
        try:
            url = f"https://__token__:{pat}@github.com/Noodles-Lover/supremacy1914-dashboard.git"
            subprocess.run(["git", "remote", "set-url", "origin", url], cwd=BASE, check=True, capture_output=True, text=True)
            log("[OK] 已將 PAT 嵌入 remote URL（HTTPS 回退方案）。建議改用 SSH 後到 GitHub 撤銷此 PAT。")
        except Exception as e:
            log(f"[WARN] 無法自動設定推送憑證：{e}；請確保 git push origin main 可成功。")
    else:
        log("[INFO] remote 非 SSH 且未設定 GITHUB_PAT；請確保 git push origin main 可成功（或改用 SSH 部署）。")


if __name__ == "__main__":
    main()
