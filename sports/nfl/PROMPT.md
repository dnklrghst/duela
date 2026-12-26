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

## Fase 4: quarterback y lesiones (SIGUE)
- Antes se intentó mejorar la base (INVESTIGACION.md, sección 9): el margen no mejoró. Para el total quedó un
  candidato (EPA + puntos ajustados + techo) sin activar; revísalo al cerrar la temporada 2026.
- La base del margen es el Elo de `modelo.elo`; la del total, `modelo.proyectar` (segundo valor).
- Valor de QB por EPA por jugada de pase (`passer_player_id`), acercado al promedio con pocas jugadas; ajuste =
  titular esperado menos el nivel de QB que ya está dentro del equipo. Solo con partidos anteriores.
- En el pasado, `home_qb_id` de games.csv es quien SÍ jugó; el examen con eso es optimista. Dilo, y en vivo usa el QB
  esperado que guarda previas.py.
- Otras posiciones: no hay historial de lesiones ni snaps cargado; primero verificar que se pueda bajar. Empezar
  pequeño.
- 2023-2025 ya se miró una vez: elegir todo con 2016-2022, fijar la regla antes del examen y correrlo una sola vez.
  La temporada 2026 sirve como segunda comprobación.
- Regla: activar solo si el intervalo de la mejora en el examen es todo positivo.
- Pruebas: cambiar de QB mueve el margen en la dirección correcta; novato sin jugadas recibe el valor base; no usa
  datos del futuro.

## Fase 5: probabilidades
- Incluir líneas alternas: probabilidad y momio justo por línea (tabla base en INVESTIGACION.md, sección 10),
  comparado con el momio que escriba el usuario. Sin ventaja demostrada, decirlo en la pantalla.
- Distribución del margen y del total que respete los números clave (3, 7, 6, 10, 14) y la posibilidad de empate
  con la línea (push). Calculada con historial desde 2015.
- Clima en totales: probar con el pronóstico guardado, no con el viento medido. Queda apagado hasta tener casos.
- Pruebas: probabilidades suman 1; push solo en líneas enteras; calibración en 2023-2025.

## Fase 6: página
- Pestaña NFL que lee docs/nfl.json (archivo aparte; no tocar datos.json de la NBA). Separar partidos por semana.
- Captura manual de momios Betway y Stake, guardada solo en el navegador.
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
La temporada regular 2026 está por terminar. Fases 1 a 3 hechas; 4 a 6 antes de
septiembre de 2027; la ventaja no se podrá juzgar antes de finales de la temporada 2027.
