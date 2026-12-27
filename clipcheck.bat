@echo off
rem ClipCheck launcher for Windows — run from any directory:  clipcheck.bat check --video ...
set HERE=%~dp0
set PYTHONPATH=%HERE%;%PYTHONPATH%
if exist "%HERE%.venv\Scripts\python.exe" (
  "%HERE%.venv\Scripts\python.exe" -m clipcheck %*
) else (
  python -m clipcheck %*
)
