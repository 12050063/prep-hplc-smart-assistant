@echo off
cd /d "%~dp0"
start "" "..\rphplc-rt-predictor\.venv\Scripts\pythonw.exe" -m idlelib "prep_engine.py"
