$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python is not installed. Install Python 3.13 and reopen this terminal."
}

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    & py -3.13 -m venv .venv
}

Write-Host "Installing build requirements..." -ForegroundColor Cyan
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
& $python -m pip install --upgrade pyinstaller

$arguments = @(
    "--noconfirm",
    "--clean",
    "--onedir",
    "--console",
    "--name", "PolynomialLab",
    "--add-data", "app\ui\templates;app\ui\templates",
    "--add-data", "app\ui\static;app\ui\static",
    "--collect-all", "sympy"
)

if (Test-Path (Join-Path $PSScriptRoot "bin")) {
    $arguments += @("--add-data", "bin;bin")
}

$arguments += "windows_launcher.py"
& $python -m PyInstaller @arguments

if ($LASTEXITCODE -ne 0) {
    throw "The Windows build failed. Review the messages above."
}

Write-Host "" 
Write-Host "Build complete." -ForegroundColor Green
Write-Host "Executable: dist\PolynomialLab\PolynomialLab.exe"
Write-Host "Send the complete dist\PolynomialLab folder, not only the EXE file."
Read-Host "Press Enter to close"
