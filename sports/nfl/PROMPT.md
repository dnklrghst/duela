# Plan para construir Duela NFL (para la IA que programe)

## Antes de empezar (cada sesión)
1. Lee AGENTS.md, REGLAS_HEREDADAS.md, PROGRESO.md y sports/nfl/INVESTIGACION.md.
2. El usuario no programa, usa Windows y habla español: respuestas cortas, sin tecnicismos, archivos completos
   con su ruta, pasos sencillos, y di lo que no pudiste probar.
3. **Una fase por sesión.** Al terminar, actualiza PROGRESO.md y detente.

## Reglas que no se rompen
- La NBA ya funciona. No edites sports/nba, core/ ni tests/ salvo necesidad demostrada; si lo haces, explica por qué.
- NFL corre como proceso aparte en Actualizar.cmd. Una falla de NFL nunca detiene la NBA ni su publicación.
- Pruebas NFL en sports/nfl/tests (no en tests/, para que no bloqueen la NBA). Comando:
  `python -m unittest discover -s sports/nfl/tests -t .`
- Solo biblioteca estándar. Para nflverse usa CSV o CSV.GZ, no parquet. Justifica cualquier dependencia nueva.
- Las fotos previas al partido no se modifican ni se borran. Nunca inventes líneas.
- Todo lo ajustado se examina en temporadas que no se usaron para ajustar.
- Antes de cada fase: pruebas NBA y NFL en OK. Al terminar: otra vez.

## Ya existe
- sports/nfl/recolector.py: partidos y líneas en datos/nfl.sqlite (tablas `partidos` y `lineas`).
- sports/nfl/previas.py y ver.py: lesionados, QB y clima; Ver_NFL.cmd los muestra.
- sports/nfl/comprobar.py: recalcula las cifras de la investigación.
- sports/nfl/historial.py: historial en datos/nfl_historial.sqlite (Cargar_NFL.cmd).
- sports/nfl/modelo.py, evaluar.py y parametros.json: modelo y examen (Modelo_NFL.cmd).
- sports/nfl/ajustes.py: quarterback y lesiones.
- sports/nfl/probabilidades.py, vivo.py, lineas.py: momio justo (Lineas_NFL.cmd).
- El usuario pidió no nombrar ninguna casa de apuestas en la página ni comparar entre ellas.

## Fase 1: confirmar el recolector y guardar lo que se pierde (URGENTE)
**Estado: programada** (previas.py, ver.py, Ver_NFL.cmd). Falta confirmar lesionados y clima en vivo y completar una
semana real; lee PROGRESO.md antes de rehacer nada.
- Revisar con el usuario la salida real en Windows: ¿ESPN respondió?, ¿cuántas líneas?, comparar 3 partidos a ojo.
- Guardar también, antes de cada partido y sin poder modificar: lesiones (ESPN; verificar la dirección),
  QB titular esperado y pronóstico de viento, lluvia y temperatura (Open-Meteo, solo estadios abiertos; tabla fija
  de coordenadas por estadio). Cada dato con su hora.
- Proponer (preguntando antes) una tarea cada 30 minutos para tener línea cercana al cierre, o pedir correr
  Actualizar 2 horas y 30 minutos antes de los partidos. Anotar minutos entre la última línea y el inicio.
- Pruebas: nada se guarda después del inicio; no se puede borrar; sin red devuelve aviso y la NBA sigue;
  estadio techado no pide clima.
- Listo cuando: una semana real con línea previa en todos los partidos.

## Fase 2: historial
**Estado: hecha** (historial.py, Cargar_NFL.cmd). Base: datos/nfl_historial.sqlite (tablas `partidos`, `jugadas`,
`cargas`); abreviaturas como ESPN.
- Carga games.csv (1999-hoy) y jugada por jugada desde 2015, con un .cmd propio y reanudable.
- Direcciones y columnas verificadas con descarga real el 25 dic 2026.
- Pruebas: 32 equipos (unificar abreviaturas de equipos que cambiaron de ciudad), marcadores que cuadran entre
  games.csv y jugada por jugada, sin duplicados, correr dos veces no cambia nada.
- Listo cuando: el conteo de partidos por temporada coincide con games.csv.

## Fase 3: referencias y modelo de equipo
**Estado: hecha** (25 dic 2026). No la rehagas.
- Referencias: "local por N", Elo con margen, línea de cierre y, en total, promedio de liga.
- Modelo: EPA por jugada (pase y carrera, sin rodillas ni spikes) ajustado por rival, con más peso a lo reciente;
  localía de los 800 partidos previos. Quitar jugadas con el partido decidido se probó y no mejoraba.
- Cada semana se proyecta solo con fechas anteriores (hay prueba). Ajuste 2016-2022, examen 2023-2025.
- Resultado: **margen = Elo** (10.23; EPA 10.28; mezcla 10.22; cierre 9.79). **Total = modelo EPA** (10.45; liga
  10.70; cierre 10.12).
- `python -m sports.nfl.evaluar` repite el examen; con `--ajustar` vuelve a elegir ajustes (unos 10 minutos).

## Fase 4: quarterback y lesiones
**Estado: hecha** (25 dic 2026). No la rehagas.
- ajustes.py: margen = Elo + QB titular + bajas "Out"/"Doubtful" (según cuánto jugaban). Parámetros en
  parametros.json, clave "bajas". Cargar_NFL.cmd baja lesiones y jugadas en campo de nflverse.
- Examen 2023-2025: 10.08 contra 10.23 del Elo (mejora entre 0.04 y 0.27). En total de puntos no pasó la regla: se
  queda el modelo EPA sin ajuste.
- **Falta conectarlo en vivo** (hazlo en la fase 5): usar el QB esperado y los lesionados de ESPN que guarda
  previas.py. Ojo: nombres y estados de ESPN pueden venir distintos; normaliza con `ajustes.nombre`, convierte el QB
  al identificador de nflverse y avisa de lo que no se reconozca.
- El total para el candidato sin activar (INVESTIGACION.md, sección 9) se revisa al cerrar 2026.

## Fase 5: probabilidades
**Estado: hecha** (25 dic 2026). No la rehagas.
- probabilidades.py (campana con números clave; parametros.json clave "prob"), vivo.py (aplica Elo + QB + bajas a los
  partidos por jugarse) y lineas.py (Lineas_NFL.cmd: momio justo según la línea y según Duela). No guarda nada.
- Revisión 2023-2025: `python -m sports.nfl.probabilidades` (INVESTIGACION.md, sección 12).
- Falta: ver una corrida real en Windows con ESPN (lesionados en vivo). Clima: sigue apagado.

## Fase 6: página (SIGUE)
- Reutiliza vivo.proyectar y las funciones de lineas.py; la página no debe recalcular el modelo.
- Muestra los quarterbacks supuestos y los avisos de cada partido.
- Pestaña NFL que lee docs/nfl.json (archivo aparte; no tocar datos.json de la NBA). Separar partidos por semana.
- Captura manual de un momio (sin nombrar ninguna casa), guardada solo en el navegador.
- Publicación: la NFL escribe su archivo antes de que actualizar.py haga `git add`. Si publica la NFL y falla,
  la NBA sube igual. Revisar la resolución de conflictos de core/publicar.py (hoy solo resuelve datos.json y picks).
- Pruebas: la pestaña NBA se ve igual que antes; sin nfl.json la página funciona; vista a 390 px.

## Fase 7: medir ventaja
- Fotos de cada proyección, apertura y cierre; cuánto se movió la línea a favor (CLV); resultados por mercado.
- Misma compuerta que la NBA (200 casos y prueba fuera de muestra). Mientras tanto, todo dice "práctica".
- Reutilizar la lógica de sports/nba/ventaja.py solo copiando lo necesario o moviéndola a core/ con las pruebas
  de la NBA en OK y permiso del usuario.

## Después (solo si lo anterior funciona)
Props de jugador, mitades y cuartos. Requieren líneas propias guardadas durante muchas semanas.

## Calendario
La temporada regular 2026 está por terminar. Fases 1 a 5 hechas; la 6 antes de
septiembre de 2027; la ventaja no se podrá juzgar antes de finales de la temporada 2027.
