@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment...
    python -m venv .venv || goto :fail
)
echo [2/3] Installing dependencies...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :fail

echo [3/3] Creating desktop shortcut...
powershell -NoProfile -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'MicSender.lnk')); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='sender.py'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0icon.ico,0'; $s.Save()"

echo.
echo Done. Open "MicSender" on your desktop.
pause
exit /b 0

:fail
echo.
echo Installation failed. See the messages above.
pause
exit /b 1
