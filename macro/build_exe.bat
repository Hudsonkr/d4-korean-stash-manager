@echo off
cd /d "%~dp0"

echo [BUILD] Building D4_TalRasha_Macro.exe ...
python -m PyInstaller --noconfirm --clean --onefile --noconsole --uac-admin --name "D4_TalRasha_Macro" main.py

if %errorlevel% neq 0 (
    echo [ERROR] Build failed.
    exit /b %errorlevel%
)

echo [DONE] Build succeeded: "%~dp0dist\D4_TalRasha_Macro.exe"
exit /b 0
