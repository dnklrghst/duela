@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0.."
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (
  echo Python no esta instalado.
  pause
  exit /b 1
)
%PY% -m sports.nfl.evaluar
%PY% -m sports.nfl.evaluar_jugadores
%PY% -m sports.nfl.periodos
%PY% -m sports.nfl.conteos --examen
pause
