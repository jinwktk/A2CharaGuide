@echo off
chcp 65001 >nul
cd /d "%~dp0app"
echo 公式データを取り直しています（2〜3分）...
python -I -X utf8 fetch.py
if errorlevel 1 (echo.& echo 取得に失敗しました。ガイドは前のままです。& pause & exit /b 1)
echo ガイドを作り直しています（1〜2分）...
python -I -X utf8 planner.py "%~dp0aion2_build_guide.html"
if errorlevel 1 (echo.& echo 作り直しに失敗しました。& pause & exit /b 1)
echo 完了しました。ガイドを開きます。
start "" "%~dp0aion2_build_guide.html"
pause
