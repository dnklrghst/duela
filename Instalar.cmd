@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python no esta instalado. Instalalo desde https://www.python.org/downloads/ y marca "Add python.exe to PATH".
  pause
  exit /b 1
)
where git >nul 2>&1
if errorlevel 1 (
  echo Git no esta instalado. Instalalo desde https://git-scm.com/download/win y vuelve a abrir este archivo.
  pause
  exit /b 1
)
%PY% herramientas\configurar.py
pause
