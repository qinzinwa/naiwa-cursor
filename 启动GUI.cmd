@echo off
chcp 65001 >nul
title 奶蛙指针安装器
cd /d "%~dp0"
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0naiwa_cursor_gui.py"
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        start "" py -3 "%~dp0naiwa_cursor_gui.py"
    ) else (
        echo 未检测到 Python，请先安装 Python 3.9+ 并确保勾选 "Add python.exe to PATH"。
        pause
    )
)
