@echo off
setlocal
cd /d "%~dp0"

echo [1/2] Generazione icona...
python scripts\generate_icon.py || exit /b 1

echo [2/2] Compilazione VRAM-Pulse.exe con PyInstaller...
python -m PyInstaller --noconfirm --clean vram-pulse.spec || exit /b 1

echo.
echo Build completata: dist\VRAM-Pulse.exe
endlocal
