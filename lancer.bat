@echo off
rem Double-cliquez pour ouvrir RouteAssist. Les verifications sont dans lancer.ps1.
rem Ce fichier reste sans accents : cmd.exe les lit mal.
title RouteAssist
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0lancer.ps1"
if errorlevel 1 (
    pause
    exit /b 1
)
