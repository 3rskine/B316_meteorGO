@echo off
setlocal
cd /d "%~dp0"
title B316 流星標註

set "APP_PY=%~dp0.venv\Scripts\python.exe"
set "PY_COMMAND="

echo ============================================
echo   B316 流星標註
echo ============================================
echo.
echo 正在檢查 Python 和需要的套件...

rem 先找 py 啟動器；套件都裝好了就直接開
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        py -3 -c "import PySide6, cv2, numpy, ultralytics" >nul 2>nul
        if not errorlevel 1 goto :run_system_py
        set "PY_COMMAND=py"
    )
)

rem 再找 PATH 上的 python
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        python -c "import PySide6, cv2, numpy, ultralytics" >nul 2>nul
        if not errorlevel 1 goto :run_system_python
        set "PY_COMMAND=python"
    )
)

if not defined PY_COMMAND goto :python_missing

if not exist "%APP_PY%" (
    echo.
    echo 第一次使用，正在建立程式專用的 Python 環境...
    if "%PY_COMMAND%"=="py" (
        py -3 -m venv --system-site-packages "%~dp0.venv"
    ) else (
        python -m venv --system-site-packages "%~dp0.venv"
    )
    if errorlevel 1 goto :venv_failed
)

"%APP_PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto :python_version

"%APP_PY%" -c "import PySide6, cv2, numpy, ultralytics" >nul 2>nul
if errorlevel 1 (
    echo.
    echo ============================================
    echo   正在安裝需要的套件，請稍等 30 秒左右。
    echo   網路比較慢時會更久，請不要關閉這個視窗。
    echo ============================================
    echo.
    "%APP_PY%" -m pip install -r "%~dp0requirements.txt"
    if errorlevel 1 goto :install_failed
    echo.
    echo 套件安裝完成！
)

echo 正在開啟 B316 流星標註...
"%APP_PY%" "%~dp0xml2label.py"
goto :app_finished

:run_system_py
echo 套件都已經裝好，直接開啟程式...
py -3 "%~dp0xml2label.py"
goto :app_finished

:run_system_python
echo 套件都已經裝好，直接開啟程式...
python "%~dp0xml2label.py"
goto :app_finished

:python_missing
echo.
echo [找不到 Python]
echo 請先安裝 Python 3.10 或更新的版本：https://www.python.org/downloads/
echo 安裝時記得勾選「Add Python to PATH」，裝好後再雙擊這個檔案一次。
goto :failed

:python_version
echo.
echo [Python 版本太舊]
echo 請刪掉這個資料夾裡的 .venv 資料夾，再雙擊這個檔案一次。
goto :failed

:venv_failed
echo.
echo [無法建立 Python 環境]
echo 請確認 Python 有裝好，而且這個資料夾可以寫入（不要放在唯讀的位置）。
goto :failed

:install_failed
echo.
echo [套件安裝失敗]
echo 請確認網路連線正常，再雙擊這個檔案一次。
echo 還是不行的話，請看 README.md 裡的「BAT 卡住？手動開也可以」。
goto :failed

:app_finished
echo.
echo 程式已經關閉，按任意鍵關閉這個視窗。
pause >nul
exit /b 0

:failed
echo.
echo 按任意鍵關閉這個視窗。
pause >nul
exit /b 1
