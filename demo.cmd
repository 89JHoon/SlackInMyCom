@echo off
cd /d "%~dp0"
python archive.py --demo
if errorlevel 1 pause
