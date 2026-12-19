@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment...
    python -m venv .venv || goto :fail
)
echo [2/4] Installing dependencies...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto :fail

if not exist "models\sensevoice\model.onnx" (
    echo [3/4] Downloading the speech model, about 900 MB...
    ".venv\Scripts\python.exe" setup_models.py || goto :fail
) else (
    echo [3/4] Speech model already present.
)

echo [4/4] Creating desktop shortcut...
powershell -NoProfile -Command "$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Voice Chat Translator.lnk')); $s.TargetPath='%~dp0.venv\Scripts\pythonw.exe'; $s.Arguments='gui_web.py'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0icon.ico,0'; $s.Save()"

echo.
echo Done. Open "Voice Chat Translator" on your desktop.
pause
exit /b 0

:fail
echo.
echo Installation failed. See the messages above.
pause
exit /b 1
