@echo off
echo 🔄 NeuraNote Auto-Pull Started...
echo Press Ctrl+C to stop.
echo.

:loop
git pull
echo [%time%] Checked for updates. Next check in 30 seconds...
timeout /t 30 /nobreak > nul
goto loop
