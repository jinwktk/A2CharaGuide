@echo off
chcp 65001 >nul
cd /d "%~dp0app"
rem Python を探す（PATH の設定によっては python が見つからないので、py ランチャーを先に試す）
set "PY="
py -3 -c "" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "" >nul 2>nul && set "PY=python"
if not defined PY (echo Python が見つかりません。python.org から Python 3 を入れてください。& pause & exit /b 1)
echo ガイドを開きます。この窓は開いたままにしてください（閉じるとページからの更新ができなくなります）。
%PY% -I -X utf8 serve.py
if errorlevel 1 pause
