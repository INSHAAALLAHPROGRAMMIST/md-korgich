@echo off
rem MD Körgiç'ni bitta EXE qilib yiğadi. Kerak: Python 3.11+ (pip bilan).
setlocal
cd /d "%~dp0"
python -m pip install --quiet -r requirements.txt pyinstaller
if errorlevel 1 exit /b 1
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MdKorgich --icon mdkorgich.ico --version-file versiya.txt --collect-all webview --add-data "vendor;vendor" md_korgich.py
if errorlevel 1 exit /b 1
echo Tayyor: %~dp0dist\MdKorgich.exe
