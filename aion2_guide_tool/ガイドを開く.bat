@echo off
chcp 65001 >nul
cd /d "%~dp0app"
echo ガイドを開きます。この窓は開いたままにしてください（閉じるとページからの更新ができなくなります）。
python -I -X utf8 serve.py
if errorlevel 1 pause
