@echo off
chcp 65001 >nul
echo ========================================
echo   A股量化智能体 - 影子交易启动器
echo ========================================
echo.

python main.py shadow --loop 300

pause
