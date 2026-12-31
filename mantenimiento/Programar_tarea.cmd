@echo off
setlocal
cd /d "%~dp0.."
echo Se creara UNA tarea que actualiza Duela cada 30 minutos mientras tu sesion de Windows este abierta.
schtasks /Create /SC MINUTE /MO 30 /TN "Duela_Actualizar" /TR "\"%~dp0..\Actualizar.cmd\" --auto" /F
echo.
echo Para pausarla: mantenimiento\Pausar_tarea.cmd
pause
