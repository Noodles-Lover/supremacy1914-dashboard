@echo off
chcp 65001 >nul
setlocal
set "BASE=%~dp0"
set "MGR_PY=C:\Users\acer\.workbuddy\binaries\python\versions\3.13.12\python.exe"
set "VENV=C:\Users\acer\.workbuddy\binaries\python\envs\default"
set "VENV_PY=%VENV%\Scripts\python.exe"

REM 若 venv 缺失則先重建（run_daily.py 內部也會再確認一次，雙重保險）
if not exist "%VENV_PY%" (
  if exist "%MGR_PY%" (
    echo [bootstrap] venv 缺失，開始重建…
    "%MGR_PY%" -m venv "%VENV%"
    set "PIP_PROXY="
    set "HTTP_PROXY="
    set "HTTPS_PROXY="
    "%VENV_PY%" -m pip install --quiet --upgrade pip --proxy "" >nul 2>&1
    "%VENV_PY%" -m pip install --quiet websockets --proxy "" >nul 2>&1
  ) else (
    echo [ERR] 找不到受管 python：%MGR_PY%
    goto :end
  )
)

cd /d "%BASE%"
echo ============================================================
echo   Supremacy 1914 每日擷取（雙擊執行）
echo   請先確認遊戲分頁已開啟並登入；失敗會等待你按 Enter 重試
echo ============================================================
"%VENV_PY%" "%BASE%run_daily.py"
echo.
echo [結束] 按任意鍵關閉視窗…
:end
pause >nul
