@echo off
chcp 65001 >nul
setlocal
set "SCRIPTS=%~dp0"
set "ROOT=%SCRIPTS%.."
set "VENV=%ROOT%\.venv"
set "VENV_PY=%VENV%\Scripts\python.exe"

REM 若 venv 缺失則先重建（run_daily.py 內部也會再確認一次，雙重保險）。
REM py 啟動器的 -3 標籤可能指向殘留註冊的壞直譯器，故兩級嘗試：py -3 → python。
set "REBUILT="
if not exist "%VENV_PY%" (
  echo [bootstrap] venv 缺失，開始重建…
  where py >nul 2>nul && py -3 -m venv "%VENV%"
  if not exist "%VENV_PY%" python -m venv "%VENV%"
  if exist "%VENV_PY%" set "REBUILT=1"
)
if not exist "%VENV_PY%" (
  echo [ERR] 無法建立 venv：找不到可用的 Python，請先安裝 Python。
  goto :end
)
if defined REBUILT (
  set "PIP_PROXY="
  set "HTTP_PROXY="
  set "HTTPS_PROXY="
  "%VENV_PY%" -m pip install --quiet --upgrade pip --proxy "" >nul 2>&1
  "%VENV_PY%" -m pip install --quiet websockets --proxy "" >nul 2>&1
)

cd /d "%ROOT%"
echo ============================================================
echo   Supremacy 1914 每日擷取（雙擊執行）
echo   請先確認遊戲分頁已開啟並登入；失敗會等待你按 Enter 重試
echo ============================================================
"%VENV_PY%" "%SCRIPTS%run_daily.py"
echo.
echo [結束] 按任意鍵關閉視窗…
:end
pause >nul
