@echo off
set PYTHONIOENCODING=utf-8
set PYTHONPATH=%~dp0;%PYTHONPATH%
"%LOCALAPPDATA%\morsm_ai\venv\Scripts\python.exe" -m aetheria %*
