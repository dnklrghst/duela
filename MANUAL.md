# Manual de Duela NBA

## Cada día
1. En la mañana: doble clic en **Actualizar.cmd** y espera a que diga LISTO.
2. Poco antes del primer partido: otra vez. Así quedan las bajas y la última línea.
3. Abre https://dnklrghst.github.io/duela/ y recarga.

## La página
- **Partidos:** Duela contra la casa, qué cambió, estimado de equipos y cuartos. Ahí capturas tus líneas.
- **Picks:** jugadores a revisar. “Práctica” = todavía sin calibrar.
- **Simulador:** quita o pone jugadores.
- **Rendimiento:** ¿hay ventaja?, autopsia y pruebas. “En sombra” = no apuestes por eso.
- Tus líneas y tu registro viven solo en ese navegador. Usa **Exportar** de vez en cuando.

## Cada cierto tiempo
| Archivo | Cuándo |
|---|---|
| Calibrar_picks.cmd, luego Actualizar.cmd | una vez al mes, o si cambió el cálculo de picks |
| Calibrar_cuartos.cmd, luego Actualizar.cmd | a media temporada |
| Cargar_historial.cmd | si avisa que falta historial |
| Probar.cmd | después de reemplazar archivos; debe terminar en OK |

## Cuidado
- No borres la carpeta `datos`: ahí está todo lo recopilado. Cópiala a una USB cada mes.
- No uses `Calibrar_estrellas.cmd --aplicar`: no toma en cuenta la corrección de anotadores.

## Si algo falla
| Qué pasa | Qué hacer |
|---|---|
| La ventana parece congelada | Presiona Enter (un clic dentro la pausa) |
| “NO SE ACTUALIZÓ: una prueba falló” | Vuelve a descomprimir el último zip; si sigue, copia el texto |
| “NO SE PUBLICÓ” | Revisa tu internet y vuelve a correr; si sigue, copia el texto |
| La página se ve vieja | Espera 3 minutos y recarga |
| “Aún sin entregar reporte oficial” | Normal horas antes del partido; actualiza más tarde |
| “Sin estimado de equipos” o “No se pudo bajar” | Actualiza de nuevo más tarde |
| Cualquier otro error | Copia TODO el texto de la ventana y pásalo a tu IA con PROGRESO.md |

## Soccer
- La primera vez: Cargar_SOCCER.cmd (baja unos 60 MB). Repítelo cada semana para traer los resultados nuevos.
- Actualizar.cmd guarda las líneas y alineaciones. La alineación solo sale poco antes del partido.
- Cargar_SOCCER.cmd carga el historial y después ajusta el modelo de goles (no hace falta correrlo cada día).
  Modelo_SOCCER.cmd repite solo el ajuste.
- La pestaña Soccer tiene Partido, Mitades, Esquinas, Tarjetas, Jugadores y Rendimiento. «Apagado» = no usarlo para decidir.
- Jugadores: promedio esperado si el jugador juega; no es una probabilidad. Los datos se traen una vez al día.
- Rendimiento muestra cómo le fue a los pronósticos ya jugados. Corre Actualizar.cmd antes de los partidos
  (para guardar el pronóstico) y después (para calificarlo).
- Tarjetas: Duela cuenta 1 por amarilla y 1 por roja; revisa cómo las cuenta tu casa.
- Datos: open-matchday (https://github.com/oladeeayo/open-matchday, uso no comercial), football-data.co.uk,
  Club-Football-Match-Data (xgabora), openfootball y ESPN.

## NHL
- La primera vez: Cargar_NHL.cmd (una sola vez). Después, Actualizar.cmd ya trae solo los resultados nuevos.
- Actualiza en las 3 horas antes de los partidos: así quedan el portero confirmado y la línea de cierre.
- La fuente de resultados suele atrasarse unos días; si la página avisa, no hay que hacer nada más que actualizar otro día.
