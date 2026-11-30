@echo off
title Tubely
cd /d "%~dp0"
python -m pip show flask >nul 2>&1 || python -m pip install -r requirements.txt
python app.py
pause
