# Running and building Polynomial Lab on Windows

## Easiest way to run

Keep the complete project folder together and double-click:

```text
run_windows.bat
```

On the first run, the launcher creates `.venv` and installs the packages from
`requirements.txt`. Python 3.13 must already be installed. The browser opens at
`http://127.0.0.1:5000` automatically.

For optional Z3 support, place the matching files from the same Windows Z3
release in the project before running or building:

```text
bin\z3.exe
bin\libz3.dll
```

The analyzer checks this directory directly, including when tests are launched
without the Windows launcher. The launcher also adds it to `PATH` for the
application.

## Build the Windows executable

Open PowerShell inside the project folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\build_windows.ps1
```

The build output is:

```text
dist\PolynomialLab\PolynomialLab.exe
```

Distribute the complete `dist\PolynomialLab` folder. The executable creates a
`data` folder beside itself for the SQLite database and session secret.
Keep the console window open while using the application. Press `Ctrl+C` in
that window to stop the local server.

The executable must be built on Windows. PyInstaller does not create a reliable
Windows executable when it is run on macOS.
