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
if exist datos\nfl_historial.sqlite %PY% -m sports.nfl.al_dia
%PY% -m sports.nfl.recolector
set "NFL=%errorlevel%"
%PY% -m sports.nfl.pagina
if errorlevel 1 set "NFL=1"
%PY% -m sports.nhl.recolector
set "NHL=%errorlevel%"
if exist datos\nhl_historial.sqlite %PY% -m sports.nhl.historial
%PY% -m sports.nhl.pagina
set "NHLP=%errorlevel%"
%PY% -m sports.soccer.recolector
set "SOC=%errorlevel%"
if exist datos\soccer_historial.sqlite %PY% -m sports.soccer.historial --al-dia
%PY% -m sports.soccer.pagina
set "SOCP=%errorlevel%"
echo.
%PY% actualizar.py %*
set "COD=%errorlevel%"
if not "%NFL%"=="0" (
  echo.
  echo AVISO NFL: no se guardo todo. Sube en esta ventana, copia las lineas que empiezan con NFL y mandalas.
)
if "%NHL%"=="1" (
  echo.
  echo AVISO NHL: no se pudo guardar. Sube en esta ventana, copia las lineas que empiezan con NHL y mandalas.
)
if not "%NHLP%"=="0" (
  echo.
  echo AVISO NHL: no se actualizo la pestana NHL. Corre Cargar_NHL.cmd y vuelve a correr Actualizar.cmd.
)
if "%SOC%"=="1" (
  echo.
  echo AVISO SOCCER: no se pudo guardar. Sube en esta ventana, copia las lineas que empiezan con SOCCER y mandalas.
)
if not "%SOCP%"=="0" (
  echo.
  echo AVISO SOCCER: no se actualizo la pestana Soccer. Copia las lineas que empiezan con SOCCER y mandalas.
)
if not "%COD%"=="0" (
  echo.
  echo Algo fallo. Copia todo el texto de esta ventana y mandalo para revisarlo.
)
if /i not "%~1"=="--auto" pause
exit /b %COD%
