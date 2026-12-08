Optional Z3 support for Windows

Place the Windows Z3 executable and its matching shared library directly in
this folder before running tests, running the application, or building it:

    bin\z3.exe
    bin\libz3.dll

The analyzer checks this folder directly, so neither the application nor the
test suite depends on a manually configured PATH. The Windows launcher also
adds this folder to PATH for bundled application support. The application still
runs without Z3, but difficult general nonnegativity cases may return
Undetermined and the Z3-dependent tests will be skipped.
