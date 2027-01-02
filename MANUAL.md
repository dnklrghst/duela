# Manual de Duela

Tu página: https://dnklrghst.github.io/duela/

## Cada día
1. En la mañana: doble clic en **Actualizar.cmd** y espera a que termine.
2. Antes de los partidos: otra vez. Así quedan las bajas, las líneas y los parlays del día.
3. Abre la página y presiona Ctrl+F5.

## En la carpeta principal
| Archivo | Para qué |
|---|---|
| Actualizar.cmd | actualizar y publicar |
| Probar.cmd | después de reemplazar archivos; debe terminar en OK |
| Instalar.cmd | solo en una computadora nueva o si GitHub no reconoce tu sesión |

## En la carpeta mantenimiento
Si la página o una ventana te pide correr uno de estos, búscalo aquí.

| Cuándo | Archivo (y después Actualizar.cmd) |
|---|---|
| NFL en temporada | nada: Actualizar.cmd baja lo nuevo solo |
| Cada semana | Cargar_SOCCER.cmd |
| Una vez al mes | Calibrar_picks.cmd |
| A media temporada NBA (enero) | Calibrar_cuartos.cmd |
| Si avisa que falta historial | Cargar_historial.cmd, Cargar_NHL.cmd |
| Solo si tu IA lo pide | Modelo_*.cmd, Probar_argumentos.cmd, Probar_parlays.cmd, Lineas_NFL.cmd, Ver_NFL.cmd |
| Opcional | Programar_tarea.cmd (actualiza cada 30 min) y Pausar_tarea.cmd |

## Cuidado
- No borres la carpeta `datos`: ahí está todo lo recopilado. Cópiala a una USB cada mes.

## Si algo falla
| Qué pasa | Qué hacer |
|---|---|
| La ventana parece congelada | Presiona Enter (un clic dentro la pausa) |
| "NO SE ACTUALIZÓ: una prueba falló" | Vuelve a copiar el último zip; si sigue, copia el texto |
| "NO SE PUBLICÓ" | Revisa tu internet y vuelve a correr |
| La página se ve vieja | Espera 3 minutos y presiona Ctrl+F5 |
| Cualquier otro error | Copia TODO el texto de la ventana y pásalo a tu IA con LEEME_IA.md y PROGRESO.md |

## Datos
open-matchday (https://github.com/oladeeayo/open-matchday, uso no comercial), football-data.co.uk,
Club-Football-Match-Data (xgabora), openfootball, nflverse y ESPN. Tarjetas: Duela cuenta 1 por amarilla y 1 por roja.
