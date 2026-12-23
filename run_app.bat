@echo off
setlocal
cd /d "%~dp0"
title CAD Kho Lanh
set "PY=.venv\Scripts\python.exe"
set "PYTHONUTF8=1"
echo Dang mo CAD Kho Lanh...
if exist "%PY%" goto verify
echo Dang tao moi truong Python rieng cho ung dung...
where uv >nul 2>&1
if errorlevel 1 goto create_python
uv venv --python 3.11 .venv
if errorlevel 1 goto failed
goto install

:create_python
where py >nul 2>&1
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto failed
goto install

:verify
"%PY%" -B -c "import server, uvicorn" >nul 2>&1
if not errorlevel 1 goto ready

:install
echo Dang cai thu vien. Lan dau co the can mang Internet.
where uv >nul 2>&1
if errorlevel 1 goto install_pip
uv pip install --python "%PY%" -r requirements.txt
if errorlevel 1 goto failed
goto ready

:install_pip
"%PY%" -m pip --version >nul 2>&1
if errorlevel 1 "%PY%" -m ensurepip --upgrade
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

:ready
if /i "%~1"=="--check" goto check
echo Giu cua so nay trong khi dung. Nhan Ctrl+C de dung.
"%PY%" -B server.py --open
if errorlevel 1 goto failed
exit /b 0

:check
"%PY%" -B -m unittest discover -v
exit /b %errorlevel%

:failed
echo Khong mo duoc ung dung. Kiem tra Python 3.11 hoac uv va xem README.md.
if /i not "%~1"=="--check" pause
exit /b 1
