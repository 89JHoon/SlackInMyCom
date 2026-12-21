@echo off
cd /d "%~dp0"
python archive.py
if errorlevel 1 pause
