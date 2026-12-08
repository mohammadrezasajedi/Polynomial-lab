@echo off
cd /d "%~dp0"

if exist "dist\PolynomialLab\PolynomialLab.exe" (
    start "" "dist\PolynomialLab\PolynomialLab.exe"
    exit /b 0
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0run_windows.ps1"
