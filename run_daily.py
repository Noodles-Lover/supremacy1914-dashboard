# -*- coding: utf-8 -*-
"""
Supremacy 1914 — 每日自動化腳本（由 Windows 工作排程器於排程時間觸發：
追蹤對局 meta.json 的 switchClock + 3 分鐘，由 config.schedule_time_from_meta() 推得）。

流程：
  1. 重試連線遊戲分頁並擷取，直到確認「遊戲日真的推進到新的一天」才提交
     （重試間隔與窗口時長可在 config.json 調整）。
     —— 遊戲分頁必須開著才能經 CDP 讀取資料，關閉時天然無法擷取，
        故採「固定鐘點排程 + 有限重試」而非 24h 全天候輪詢。
     —— 不依賴精確切日鐘點：即使排程早/晚幾小時，只要在窗口內偵測到 day 遞增就提交。
     —— 窗口內皆未成功時「不關閉視窗」，改為等待使用者按 Enter 立即重試
        （供分頁凍結/斷線時手動介入；Ctrl+C 退出）。擷取設有逾時保護，
        分頁卡死不會再無限阻塞本腳本。
     —— 手動（雙擊 run_daily.bat / 終端機）執行時為「互動模式」：只嘗試一次，
        失敗或遊戲日未推進即直接等待 Enter，不再靜默睡滿 1 小時；
        排程（非互動）模式才走「窗口內每 retryMinutes 重試」後才進入 Enter 等待。
  2. 擷取成功且遊戲日遞增後，由 extract_day.py 自動重建儀表盤。
  3. 直接部署到 gh-pages（deploy_ghpages.py 用 git worktree 推送），main 不動、不會每天多 commit。
  4. 若排程時間（switchClock + 3 分，隨追蹤對局變動）與現有工作排程不同，自動重新註冊。

前置：setup_automation.py 已執行過一次（註冊排程 + 設定 git 憑證）。
"""
import os
import sys
import json
import re
import time
import glob
import shutil
import subprocess
import datetime

from config import load_config, schedule_time_from_meta

BASE = os.path.dirname(os.path.abspath(__file__))

# venv 建在專案內（.venv），由 ensure_venv() 以實測可用的系統 python 自動建立並安裝 websockets。
# 排程任務由 setup_automation.py 實測選定的 python 直接啟動本腳本
# （優先全機標準的 py 啟動器，殘留壞標籤時回退 PATH python），
# 不再依賴 .bat 包裝（schtasks 啟動 cmd /c .bat 在排程上下文易瞬間 255 失敗）。
VENV_DIR = os.path.join(BASE, ".venv")
VENV_PY = os.path.join(VENV_DIR, "Scripts", "python.exe")
EXTRACT = os.path.join(BASE, "extract_day.py")

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# 自體寫入日誌（不依賴外部 .bat 的 >> 重定向），確保排程失敗時仍有跡可查。
LOG_PATH = os.path.join(BASE, "automation.log")
try:
    _logf = open(LOG_PATH, "a", encoding="utf-8")
except Exception:
    _logf = None


def day_map_in_games():
    """回傳 {gameID: 基準檔最大遊戲日}。多對局並存時各局獨立追蹤推進，
    避免某一局的高遊戲日（如舊對局 day 5）擋住另一局的推進判定。"""
    best = {}
    for fp in glob.glob(os.path.join(BASE, "games", "*", "data", "day_*.json")):
        if not re.match(r"day_\d+\.json$", os.path.basename(fp)):
            continue  # 排除同日額外報告（加時間戳）
        try:
            with open(fp, encoding="utf-8") as f:
                d = json.load(f)
            day = d.get("day")
            if isinstance(day, int):
                gid = os.path.basename(os.path.dirname(os.path.dirname(fp)))
                best[gid] = max(day, best.get(gid, 0))
        except Exception:
            pass
    return best


def log(m):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {m}"
    print(line, flush=True)
    if _logf:
        try:
            _logf.write(line + "\n")
            _logf.flush()
        except Exception:
            pass


def _python_works(cmd):
    """實測該 python 命令是否可用（含 venv 模組）。
    py 啟動器的註冊標籤可能指向已解除安裝的直譯器（殘留註冊），不可盲信。"""
    try:
        return subprocess.run([*cmd, "-c", "import sys, venv"],
                              capture_output=True, timeout=30).returncode == 0
    except Exception:
        return False


def find_base_python():
    """找一個「不在專案 venv 內」且實測可用的 python，用於建立/重建 venv。
    在 venv 內執行時重建自身會因 Windows 檔案鎖定而失敗，必須用外部 python。
    優先順序：當前執行環境的 python（排程/終端機啟動者）> py 啟動器 > PATH。"""
    cur = os.path.realpath(sys.executable)
    candidates = []
    if os.path.realpath(VENV_PY) != cur and os.path.isfile(sys.executable):
        candidates.append([sys.executable])
    py = shutil.which("py")
    if py:
        candidates.append([py, "-3"])
    p = shutil.which("python")
    if p:
        candidates.append([p])
    for c in candidates:
        if _python_works(c):
            return c
    return None


def ensure_venv():
    """確保專案內 .venv 存在且含 websockets；否則用系統 python 自癒重建。
    這樣排程任務可直接以 py 啟動器啟動本腳本，無須經過 .bat 包裝。"""
    if os.path.exists(VENV_PY):
        try:
            subprocess.run([VENV_PY, "-c", "import websockets"],
                           capture_output=True, check=True)
            return
        except Exception:
            pass
    base = find_base_python()
    if not base:
        log("[ERR] 找不到可用的系統 python（py 啟動器或 PATH），無法重建 .venv，請先安裝 Python。")
        return
    log(f"[WARN] .venv 缺失或缺少 websockets，開始以 {base[0]} 自癒重建…")
    try:
        subprocess.run([*base, "-m", "venv", VENV_DIR], capture_output=True)
        for _ in range(2):
            subprocess.run([VENV_PY, "-m", "pip", "install", "--quiet",
                            "--upgrade", "pip", "--proxy", ""], capture_output=True)
            r = subprocess.run([VENV_PY, "-m", "pip", "install", "--quiet",
                                "websockets", "--proxy", ""], capture_output=True)
            if r.returncode == 0:
                log("[OK] .venv 自癒完成（含 websockets）。")
                return
        log("[ERR] .venv 自癒後仍缺少 websockets，後續擷取/部署可能失敗。")
    except Exception as e:
        log(f"[ERR] .venv 自癒例外：{e}")


# 擷取逾時（秒）：遊戲分頁凍結/斷線時，extract_day.py 可能卡在 WebSocket 握手
# 或 CDP 指令而永久阻塞。此處設硬上限，超時即強制結束並視為失敗，交由上層重試/等待使用者介入。
# （extract_day.py 內部另有 SEND_TIMEOUT 防 CDP 指令層級的無限等待。）
EXTRACT_TIMEOUT = 120


def run_extract():
    """執行 extract_day.py 擷取一次，設有逾時保護。"""
    try:
        r = subprocess.run([VENV_PY, EXTRACT], cwd=BASE,
                           timeout=EXTRACT_TIMEOUT, start_new_session=True)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        log(f"[WARN] 擷取超過 {EXTRACT_TIMEOUT}s 仍未結束（疑似卡死），已強制結束並視為失敗。")
        return False
    except Exception as e:
        log(f"擷取例外：{e}")
        return False


def reregister_if_needed():
    """若排程時間（追蹤對局 switchClock + 3 分）與現有工作排程不同，重新註冊。
    每日成功擷取後檢查一次，對局切換/meta 修正後排程自動跟進。"""
    try:
        st = schedule_time_from_meta()
        out = subprocess.run(["schtasks", "/Query", "/TN", "Supremacy1914Daily", "/FO", "LIST"],
                             capture_output=True, text=True)
        cur = None
        for line in out.stdout.splitlines():
            if "Start Time" in line:
                parts = line.split(":", 1)
                if len(parts) == 2:
                    cur = parts[1].strip()[-5:]  # HH:MM
        if cur and cur != st:
            # 複用 setup_automation 的健壯 XML 註冊，避免重建出脆弱任務
            try:
                import setup_automation
                setup_automation.register_task(st)
                log(f"偵測到排程時間應為 {st}（switchClock+3 分）與現有 {cur} 不同，已用健壯設定重註冊排程。")
            except Exception as e:
                log(f"排程重註冊失敗（可忽略，下次手動跑 setup_automation.py 即可）：{e}")
    except Exception as e:
        log(f"排程重註冊檢查失敗（可忽略）：{e}")


def main():
    cfg = load_config()
    ensure_venv()
    retry_min = int(cfg.get("retryMinutes", 10))
    window_h = float(cfg.get("retryWindowHours", 4))
    deadline = time.time() + window_h * 3600
    prev_days = day_map_in_games()

    def try_once():
        """執行一次擷取並判斷是否推進到新的一天。回傳 (advanced, status)。
        status: 'advanced'（成功推進）/ 'same'（擷取成功但遊戲日未推進）/ 'fail'（擷取失敗）。"""
        if not run_extract():
            return False, "fail"
        new_days = day_map_in_games()
        advanced = {g: f"{prev_days.get(g, '新對局')} → {nd}"
                    for g, nd in new_days.items()
                    if g not in prev_days or nd > prev_days[g]}
        if advanced:
            log(f"偵測到遊戲日推進：{advanced}，準備提交。")
            return True, "advanced"
        return False, "same"

    def enter_retry_loop():
        """窗口失敗或手動模式：保留視窗，等待使用者按 Enter 立即重試（Ctrl+C 退出）。"""
        while True:
            try:
                input("▶ 按 Enter 立即重試（Ctrl+C 退出）：")
            except (EOFError, KeyboardInterrupt):
                log("使用者中斷，結束。")
                sys.exit(0)
            log("使用者觸發立即重試…")
            ok, status = try_once()
            if ok:
                return True
            if status == "same":
                log(f"各對局遊戲日無變化（{prev_days or '無資料'}），再按 Enter 重試…")
            else:
                log("遊戲分頁尚未就緒，再按 Enter 重試…")

    # 互動模式（手動雙擊 / 終端機）：先嘗試一次，失敗或遊戲日未推進即直接等待 Enter，
    # 不再靜默睡滿 1 小時。使用者可先開好遊戲分頁，按 Enter 立即重試。
    # 非互動模式（Windows 工作排程）：維持「窗口內每 retryMinutes 重試」後才進入 Enter 等待。
    interactive = sys.stdin.isatty()

    if interactive:
        log(f"[手動模式] 各對局遊戲日 = {prev_days or '未知'}；先嘗試一次擷取…")
        ok, status = try_once()
        advanced = ok
        if not advanced:
            log(f"未取得新的一天（{status}）。請確認遊戲分頁已開啟並登入，"
                f"按 Enter 立即重試（Ctrl+C 退出）。")
            advanced = enter_retry_loop()
    else:
        log(f"各對局遊戲日 = {prev_days or '未知'}；開始擷取（每 {retry_min} 分重試，窗口 {window_h}h）…")
        advanced = False
        while time.time() < deadline:
            ok, status = try_once()
            if ok:
                advanced = True
                break
            if status == "same":
                log(f"各對局遊戲日無變化（{prev_days or '無資料'}），{retry_min} 分後重試…")
            else:
                log(f"遊戲分頁尚未就緒，{retry_min} 分後重試…")
            time.sleep(retry_min * 60)
        if not advanced:
            log("窗口內皆未取得新的一天。保留視窗，按 Enter 可立即重試（Ctrl+C 退出）。")
            advanced = enter_retry_loop()

    if not advanced:
        # enter_retry_loop 成功才會返回 True；僅作保險
        sys.exit(2)

    reregister_if_needed()

    # 重建儀表盤已由 extract_day.py（當日首次報告）完成；直接部署到 gh-pages。
    # 不提交 main，因此 main 不會每天多一個 commit。
    DEPLOY = os.path.join(BASE, "deploy_ghpages.py")
    if not os.path.exists(DEPLOY):
        log("[WARN] 找不到 deploy_ghpages.py，跳過自動部署。")
    else:
        log("[..] 部署到 gh-pages…")
        try:
            r = subprocess.run([VENV_PY, DEPLOY], cwd=BASE)
            if r.returncode != 0:
                log(f"部署失敗（exit {r.returncode}），請檢查 git 憑證/網路。")
                sys.exit(3)
        except Exception as e:
            log(f"部署例外：{e}")
            sys.exit(3)
        log("已推送 gh-pages，站點將更新。main 未因此產生每日 commit。")


if __name__ == "__main__":
    main()
