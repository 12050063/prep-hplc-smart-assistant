@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==========================================================
echo  Running prep_engine.py (Waters 2489 / Gilson Assistant)
echo ==========================================================
..\rphplc-rt-predictor\.venv\Scripts\python.exe prep_engine.py
if errorlevel 1 (
    echo [ERROR] prep_engine.py failed!
    pause
    exit /b 1
)
echo.
echo ==========================================================
echo  Rebuilding interactive dashboard.html ...
echo ==========================================================
..\rphplc-rt-predictor\.venv\Scripts\python.exe build_dashboard.py
if errorlevel 1 (
    echo [ERROR] build_dashboard.py failed!
    pause
    exit /b 1
)
echo.
echo [OK] Done! Opening outputs\dashboard.html ...
start "" "%~dp0outputs\dashboard.html"
pause
