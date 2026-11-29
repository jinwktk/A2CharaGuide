@echo off
chcp 65001 >nul
cd /d "%~dp0app"
rem Python を探す（PATH の設定によっては python が見つからないので、py ランチャーを先に試す）
set "PY="
py -3 -c "" >nul 2>nul && set "PY=py -3"
if not defined PY python -c "" >nul 2>nul && set "PY=python"
if not defined PY (echo Python が見つかりません。python.org から Python 3 を入れてください。& pause & exit /b 1)
echo 公式データを取り直しています（約10秒）...
%PY% -I -X utf8 fetch.py
if errorlevel 1 (echo.& echo 取得に失敗しました。ガイドは前のままです。& pause & exit /b 1)
echo ガイドを作り直しています（約10秒）...
%PY% -I -X utf8 planner.py "%~dp0aion2_build_guide.html"
if errorlevel 1 (echo.& echo 作り直しに失敗しました。& pause & exit /b 1)
echo 完了しました。ガイドを開きます。
start "" "%~dp0aion2_build_guide.html"
pause
