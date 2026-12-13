@echo off
title Video Fabrikasi
cd /d "%~dp0"
where py >nul 2>nul && (py -w VideoFabrikasi.py & exit /b)
where pythonw >nul 2>nul && (pythonw VideoFabrikasi.py & exit /b)
echo Python bulunamadi. Once Python 3 kurun: https://www.python.org/downloads/
pause
