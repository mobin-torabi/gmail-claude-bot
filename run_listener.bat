@echo off
REM Double-click this file to start the Gmail auto-reply listener.
REM It keeps running until you close this window (or press Ctrl+C).
title Gmail Claude Auto-Reply Listener
cd /d "%~dp0"
set PYTHONUTF8=1
echo Starting Gmail auto-reply listener...
echo Close this window to stop it.
echo.
py -u main.py
echo.
echo Listener stopped. Press any key to close.
pause >nul
