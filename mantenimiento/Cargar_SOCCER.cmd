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
%PY% -m sports.soccer.historial
if errorlevel 1 (
  echo.
  echo No se ajusto el modelo porque la carga quedo incompleta. Vuelve a abrir este archivo.
  pause
  exit /b 1
)
echo.
echo SOCCER: ajustando el modelo de goles, tarda unos minutos. No cierres la ventana.
%PY% -m sports.soccer.evaluar --ajustar
echo.
echo SOCCER: ajustando el modelo de esquinas...
%PY% -m sports.soccer.evaluar_esquinas --ajustar
echo.
echo SOCCER: ajustando resultado, mitades y tarjetas, tarda unos minutos...
%PY% -m sports.soccer.evaluar_mercados --ajustar
echo.
echo SOCCER: ajustando proyecciones de jugador...
%PY% -m sports.soccer.jugadores --ajustar
echo.
echo SOCCER: ajustando probabilidades de jugador...
%PY% -m sports.soccer.probabilidad_jugadores --ajustar
pause
