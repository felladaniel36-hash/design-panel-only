@echo off
cd /d "%~dp0"
python -m design_editor
if errorlevel 1 (
    echo.
    echo Design could not start. If dependencies are missing, run Install Dependencies.bat.
    pause
)
