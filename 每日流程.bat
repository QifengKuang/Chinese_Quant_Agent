@echo off
chcp 65001 >nul
echo ========================================
echo   A股量化智能体 - 每日流程
echo ========================================
echo.

python main.py daily 5

pause
