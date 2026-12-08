$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "Creating the Python environment..." -ForegroundColor Cyan
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        Write-Host "Python is not installed. Install Python 3.13, reopen VS Code, and try again." -ForegroundColor Red
        Read-Host "Press Enter to close"
        exit 1
    }
    & py -3.13 -m venv .venv
}

& $python -c "import flask, sympy" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing project requirements..." -ForegroundColor Cyan
    & $python -m pip install --upgrade pip
    & $python -m pip install -r requirements.txt
}

$z3Directory = Join-Path $PSScriptRoot "bin"
if (Test-Path (Join-Path $z3Directory "z3.exe")) {
    $env:Path = "$z3Directory;$env:Path"
}

Write-Host "Starting Polynomial Lab at http://127.0.0.1:5000" -ForegroundColor Green
& $python windows_launcher.py

if ($LASTEXITCODE -ne 0) {
    Read-Host "The application stopped with an error. Press Enter to close"
}
