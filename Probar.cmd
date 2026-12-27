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
%PY% -c "import pypdf, numpy" >nul 2>&1 || %PY% -m pip install --quiet pypdf numpy
%PY% -m unittest discover -s tests
set "COD=%errorlevel%"
echo.
echo Pruebas de NFL:
%PY% -m unittest discover -s sports/nfl/tests -t .
if errorlevel 1 set "COD=1"
echo.
echo Pruebas de NHL:
%PY% -m unittest discover -s sports/nhl/tests -t .
if errorlevel 1 set "COD=1"
echo.
echo Pruebas de SOCCER:
%PY% -m unittest discover -s sports/soccer/tests -t .
if errorlevel 1 set "COD=1"
if not "%COD%"=="0" (
  echo.
  echo Algo fallo. Copia todo el texto de esta ventana y mandalo para revisarlo.
)
pause
exit /b %COD%
