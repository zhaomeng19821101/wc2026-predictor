@echo off
echo ========================================================
echo   2026世界超大杯 - 世界杯预测引擎
echo   Flask + Elo + Poisson + Monte Carlo
echo   http://127.0.0.1:5000
echo ========================================================
echo.

cd /d "%~dp0"

:: 检查依赖
python -c "import flask" 2>nul
if %errorlevel% neq 0 (
    echo [安装] Flask...
    pip install flask
)

:: 启动应用
python app.py

pause
