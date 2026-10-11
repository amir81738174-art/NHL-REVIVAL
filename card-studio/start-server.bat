@echo off
title Card Studio server
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1"
pause
