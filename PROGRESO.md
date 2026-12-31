# Progreso

## Hecho (fases 0 a 4)
- Fase 0: publicación con verificación; las pruebas corren antes de actualizar.
- Fase 1: datos de ESPN, PDF oficial, calendario de respaldo, caché, último dato bueno, correcciones.csv,
  aviso de jugador en dos plantillas.
- Fase 2: modelo en sports/nba/modelo.py. Prueba 2025-26 y 2026-27: 67.0% de acierto, error de margen 11.17
  (Elo 66.3% y 11.58). Estrellas: probado, no requiere cambios.
- Fase 3: cuartos con efecto de equipo ACTIVADO y rotación DESACTIVADA (4.744 vs 4.792 parejo).
- Fase 4: picks. Corregido el reparto de bajas (daba 3.6 min de más por jugador y 2.3 puntos de más).

## Probado y NO incluido (no mejoraba)
- Altitud y viaje: error de margen 11.170 vs 11.175 (IC90 de la mejora incluye cero). Días seguidos ya estaba.

- Cambio de rotación: 3 partidos seguidos con 4+ min de diferencia usan el nivel nuevo (error de minutos en
  esos casos 7.1 -> 5.6).
- Marcador y picks unidos: la suma de puntos de los jugadores se acerca al marcador (ajuste_marcador 0.5).
- Rendimiento: "Duela contra la casa" se llena solo con los partidos que se vayan proyectando.

## Calibración de picks (datos públicos de ESPN, ajustado con 2025-26, examen 2026-27)
- Puntos, banda 80%: antes decía 84% y salía 72%; en el examen dice 83.3% y sale 83.6%.

## Falta correr en la compu del usuario
- Calibrar_picks.cmd (hasta entonces todo sale como "práctica").
- Confirmar que el PDF oficial se lee en día de partidos.

## Pendiente (no hecho)
- Entrenadores: no hay dato; solo se nota por la rotación. Calidad de tiro y paliza no entran al marcador.
- Cuartos: aproximación normal, sin simulación.
- Dudosos, paliza, faltas, límite y tiros por bajas: supuestos en config.json.
- Ventaja contra las casas: sin comprobar; hacen falta cientos de partidos en "Duela contra la casa".

## Fase 5 (en curso, 24 dic 2026)
- Parte 1 hecha: picks en docs/picks/ (uno por partido); datos.json ligero. Probado con pruebas y en navegador
  con datos reales; falta una publicación real.
- Parte 2 hecha: diseño visual (marcador con colores de equipo, regla Duela/casa, barras por cuarto, mapa de
  color, tarjetas de picks) y pestaña Picks con "Todos los partidos". Probado en navegador a 390 y 870 px, claro y
  oscuro; no probado en un celular real.
- Parte 3 hecha: línea del partido a mano (spread, total, ganador; momios Betway y Stake) guardada solo en el
  navegador. Spread y total usan una estimación (error pasado x 1.2533); no está calibrada contra líneas.
- Parte 4 hecha: estadísticas por equipo con lugar en la liga (sports/nba/equipos.py). Probado con una liga
  inventada; falta verlo con los datos reales.
- Parte 5 hecha: simulador en la página (misma fórmula que el modelo; comprobado contra Python con una liga
  inventada). No cambia cuartos ni picks.
- Calibración del ganador visible en Rendimiento. Impresión sin probar.

**Fase 5 programada.** Falta: publicar y revisar con datos reales en el celular.

## Estimado de equipos (24 dic 2026)
- sports/nba/estimado.py: cruza lo que hace un equipo con lo que permite el rival (posesiones, tiros, rebotes,
  asistencias, pérdidas, robos, tapones). Historial de equipos: CSV público de ESPN (sportsdataverse en GitHub).
- Probado en 2026-27 (ajustado solo con 2025-26): gana al promedio propio y al de liga en casi todo, por poco.
- Página: tabla "Estimado del partido" y captura de líneas ordenadas por retorno.
- Pendiente: no descuenta bajas (salvo puntos); probabilidades no probadas contra líneas reales.
  Falta publicar y revisar en el celular.

## Estrellas fuera (24 dic 2026, corrige lo dicho en fase 2)
- La prueba anterior elegía "estrellas" según el propio modelo y no veía a las subestimadas. Definidas por sus
  puntos (20+ y 28+ min): sin ellas el equipo anotaba 1.6 puntos menos de lo proyectado (617 casos).
- Corrección en proyeccion.py (ajustada con 2025-26, examen 2026-27, 160 partidos): error de total baja 0.26 y de
  puntos por equipo 0.15; margen sin cambio medible (-0.05). Calibrar_estrellas no la toma en cuenta: no usar --aplicar.

## Fase 6: medir la ventaja (25 dic 2026)
- sports/nba/ventaja.py: foto de cada proyección antes del partido (no se puede modificar ni borrar), apertura,
  publicación y cierre; movimiento de la línea; aciertos por situación con compuerta (200 casos y prueba fuera de
  muestra); "Qué cambió"; autopsia. Rendimiento y "Mi registro" por tipo.
- Probado con pruebas y con un partido simulado; falta verlo con partidos reales.
- Cierre = última línea vista antes del partido: depende de cuándo se ejecute Actualizar.
- Los datos viven en datos/nba.sqlite (no se sube a GitHub): si se borra, se pierde la medición.
- Sin líneas automáticas de jugador, cuartos ni equipo: solo se miden con "Mi registro".
- No hay ninguna ventaja validada todavía. Sigue: juntar partidos; después fase 7 (cierre).

## Fase 7: cierre (25 dic 2026)
- MANUAL.md, EXPANSION.md, INFORME.md y Probar.cmd. Opcionales no hechos: Telegram y árbitros.
- Plan NBA completo en programación. Falta uso real: corregir lo que salga y juntar partidos.

## NFL paso 1: recolector (25 dic 2026)
- sports/nfl/recolector.py: guarda partidos y líneas antes de empezar en datos/nfl.sqlite (no se modifican ni
  borran). Fuentes: ESPN y, de respaldo, nflverse (GitHub). Lo llama Actualizar.cmd antes de la NBA y aparte: si
  falla, la NBA sigue. Pruebas: sports/nfl/tests (Probar.cmd las corre; no bloquean la NBA).
- Probado: pruebas y nflverse con datos reales. NO probado: ESPN en vivo (bloqueada donde se programó) ni en Windows.
- No se tocó código de la NBA.

## NFL pasos 2 y 3: investigación y plan (25 dic 2026)
- sports/nfl/INVESTIGACION.md y sports/nfl/PROMPT.md listos. Cifras propias: python -m sports.nfl.comprobar.
- Sigue: fase 1 de PROMPT.md (revisar salida real en Windows; guardar lesiones, QB y pronóstico).

## NFL fase 1 (25 dic 2026)
- El recolector ya corrió en la compu del usuario sin avisos (ESPN y nflverse).
- Nuevo: sports/nfl/previas.py guarda lesionados (ESPN), QB esperado (nflverse) y clima (Open-Meteo), sin poder
  modificarse. Actualizar muestra solo un resumen; la lista está en Ver_NFL.cmd.
- Probado con pruebas. NO probado en vivo: lesionados ni clima (falta ver la salida del usuario).
- Falta para cerrar la fase: esa salida y una semana real con línea previa en todos los partidos.
  Programar_tarea.cmd (cada 30 min) es opcional; lo decide el usuario.

## NFL fase 2: historial (25 dic 2026)
- Fase 1 confirmada en la compu del usuario: líneas, lesionados (32 equipos), QB (16) y clima (12) sin avisos. Falta
  solo la semana completa de líneas previas (revisar con Ver_NFL.cmd hacia el 1 ene).
- sports/nfl/historial.py y Cargar_NFL.cmd: partidos 1999-hoy y jugadas 2015-hoy en datos/nfl_historial.sqlite
  (aparte de las líneas, porque esto se puede volver a bajar).
- Probado con descarga real: 7,548 partidos, 571,553 jugadas, 32 equipos, marcadores cuadran, correr dos veces no
  duplica. No probado en Windows.
- Sigue: fase 3 (referencias y modelo de equipo).

## Orden de carpetas (propuesta, nada movido)
- sports/ tiene 7 copias idénticas de archivos de la raíz (EXPANSION.md, INFORME.md, LEEME_PRIMERO.txt,
  MANUAL.md, PROGRESO.md, Probar.cmd, actualizar.py). Propuesta: borrar solo esas. Falta permiso del usuario.


## NFL fase 2 verificada (25 dic 2026)
- Repetida con descarga real: 7,548 partidos y 571,553 jugadas; marcadores cuadran.

## NFL fase 3: modelo de equipo (25 dic 2026)
- sports/nfl/modelo.py, evaluar.py, parametros.json y Modelo_NFL.cmd. Ajuste 2016-2022, examen 2023-2025 (855).
- Margen: Elo 10.23, modelo EPA 10.28, mezcla 10.22, cierre 9.79, local 11.11. No le gana al Elo: se usa Elo.
- Total: modelo EPA 10.45, promedio de liga 10.70, cierre 10.12. Se usa el modelo EPA (peor que el cierre).
- Probado: pruebas (59 NBA, 28 NFL) y examen con datos reales. NO probado en Windows.
- Todavía no muestra pronósticos de la semana. No se tocó la NBA.
- Sigue: fase 4 (quarterback y lesiones).

## NFL intento de mejora antes de fase 4 (25 dic 2026)
- Margen: ninguna combinación superó al Elo en el examen. Total: mejora pequeña no concluyente, no activada.
- Contra la línea de cierre, cerca de 49%: sin ventaja. Detalle en sports/nfl/INVESTIGACION.md, secciones 9 y 10.
- El código del modelo no cambió. Sigue: fase 4 (quarterback y lesiones).

## Sin nombres de casas (25 dic 2026)
- A petición del usuario, ni NBA ni NFL nombran casas ni comparan entre ellas: un solo campo "Momio" en la página
  (docs/index.html). No volver a agregar nombres de casas. Probado en navegador; no en celular.

## NFL fase 4: quarterback y lesiones (25 dic 2026)
- sports/nfl/ajustes.py; Cargar_NFL.cmd ahora también baja lesiones y jugadas en campo. Modelo_NFL.cmd lo examina.
- Margen 2023-2025: 10.08 contra 10.23 del Elo, cierre 9.79. Activado. Total: sin cambio. Sin ventaja contra la línea.
- Probado: descarga real, examen, pruebas (59 NBA, 34 NFL). NO probado en Windows.
- Pendiente: aplicarlo a partidos por jugarse (ESPN y previas.py). Sigue: fase 5.

## NFL fase 5: probabilidades (25 dic 2026)
- Lineas_NFL.cmd: partidos por jugarse con QB y lesionados, momio justo de líneas principales y alternas, y si un
  momio paga lo justo. Archivos: sports/nfl/probabilidades.py, vivo.py, lineas.py.
- Probado: pruebas (59 NBA, 44 NFL), 15 partidos reales con líneas de nflverse. NO probado: Windows ni lesionados
  de ESPN en vivo (bloqueada donde se programó).
- Sin ventaja demostrada. Sigue: fase 6 (pestaña NFL en la página).

## NFL fase 6 parte 1: datos para la página (25 dic 2026)
- sports/nfl/pagina.py escribe docs/nfl.json (usa vivo.proyectar y las cuentas de lineas.py; no usa internet).
  Actualizar.cmd lo corre antes de actualizar.py. core/publicar.py resuelve también conflictos de docs/nfl.json.
- Probado con datos reales de nflverse (15 partidos). NO probado: Windows ni ESPN en vivo (bloqueada).
- Sigue: parte 2 (pestaña NFL).

## NFL fase 6 parte 2: pestaña NFL (25 dic 2026). Fase 6 hecha.
- docs/nfl.js (nuevo) y cambios pequeños en docs/index.html: partidos por semana, Duela contra la línea, quarterbacks
  y avisos, captura de un momio (solo en el navegador) y líneas alternas con momio justo.
- Probado: 59 pruebas NBA y 49 NFL; navegador a 390 px con datos reales de nflverse; las pestañas NBA se ven idénticas;
  sin nfl.json la página funciona. NO probado: Windows, celular real, página publicada ni ESPN en vivo.
- Sigue: fase 7 (medir ventaja). Cada semana: Cargar_NFL.cmd y luego Actualizar.cmd.

## NFL fase 7: medir ventaja (25 dic 2026)
- sports/nfl/ventaja.py: foto de cada pronóstico antes del partido, línea de publicación y de cierre, resultados por
  mercado y compuerta (200 casos). Se ve en la pestaña NFL, "¿Hay ventaja?".
- Probado: pruebas (59 NBA, 56 NFL), datos reales de nflverse y resultados inventados en el navegador (390 px); NBA
  idéntica. NO probado: Windows, celular real, ESPN en vivo ni partidos terminados de verdad.
- No hay ninguna ventaja validada. Para tener línea de cierre: correr Actualizar.cmd en las 3 h previas.

## NBA: calificar los picks (25 dic 2026)
- sports/nba/aprendizaje.py: cada pick recomendado se califica con la caja del partido; error de minutos, puntos,
  rebotes y asistencias; pestaña Rendimiento. Picks guardados ya no se pueden modificar ni borrar.
- Corrección de probabilidades por mercado: solo con 200 casos, 15 fechas y mejora fuera de muestra.
- Probado: pruebas y un caso inventado en navegador (390 px). NO probado: Windows ni con la base real del usuario.

## NFL picks de jugador
- Plan en sports/nfl/PLAN_PICKS.md (P1 a P6; P6 = puntos por equipo, mitades y cuartos). Nada programado todavía.

## NFL picks P1: datos de jugador (25 dic 2026)
- sports/nfl/jugadores.py (tabla `jugadores` en datos/nfl_historial.sqlite); Cargar_NFL.cmd lo corre al final.
- Probado con descarga real: 2016-2026, 66,643 registros; pases completos = recepciones en 5,972 de 5,972
  equipos-partido; faltan 2 partidos recientes. NO probado en Windows.
- P2 hecha (abajo).

## NFL picks P2: proyecciones de jugador (25 dic 2026)
- sports/nfl/proyecciones.py y evaluar_jugadores.py; Modelo_NFL.cmd imprime el informe.
- 2023-2025: gana al promedio reciente del jugador en los 11 mercados (detalle en sports/nfl/INFORME_JUGADORES.md).
  La prueba supone que se sabe quién juega; no mide nada contra casas.
- Probado: descarga real y pruebas. NO probado en Windows. Todavía no proyecta los partidos por jugarse (P4).
- P3 hecha (abajo).

## NFL picks P3: probabilidades (25 dic 2026)
- sports/nfl/probabilidad_jugadores.py; el informe de calibración va en INFORME_JUGADORES.md.
- 2023-2025: la mayoría de las bandas 50-90% salen a menos de 3 puntos. Flojas: yardas de pase 50-59 (dice 55, sale
  47) e intercepciones arriba de 70. Líneas de prueba estimadas, no de casas. NO probado en Windows.
- P4 hecha (abajo).

## NFL picks P4: picks en la página (26 dic 2026)
- sports/nfl/picks.py, docs/nfl.js (NFL > Jugadores): alta probabilidad, diferencias, anotadores, revisar línea.
- Probado: pruebas (63 NBA, 71 NFL) y navegador a 390 px con datos reales de nflverse. NO probado: Windows, celular
  real, página publicada ni lesionados de ESPN en vivo (bloqueada donde se programó).
- P5 hecha (abajo).

## NFL picks P5: calificar y aprender (26 dic 2026)
- sports/nfl/aprendizaje.py; NFL > Jugadores > "¿Aciertan los picks?". Se califica tras Cargar_NFL.cmd + Actualizar.cmd.
- Corrige por mercado solo con 200 casos, 8 semanas y mejora fuera de muestra.
- Simulado 2023-2025: los picks salen 1 a 2 puntos abajo de lo que dicen. Probado: pruebas (63 NBA, 73 NFL), semana
  15 ya jugada como ensayo y navegador a 390 px. NO probado: Windows ni con fotos reales terminadas.
- Sigue: P6 (puntos por equipo, mitades y cuartos).

## NFL picks P6: puntos por equipo, mitad y cuartos (26 dic 2026)
- sports/nfl/periodos.py; NFL > Cuartos, con momio justo y revisión de un momio (no se guarda).
- Examen 2023-2025 en sports/nfl/INFORME_PERIODOS.md: mejor que el promedio de liga salvo el 4º cuarto (mejora no
  concluyente). Varios mercados "sin calibrar". Sin líneas de periodos: todo práctica.
- Interfaz: pestañas NFL con iconos como las de NBA y barra de desplazamiento del color de la página (también NBA).
- Después (26 dic): 2ª mitad, pestaña NFL > Rendimiento (junta ventaja, picks y examen 2023-2025; las cifras del
  examen están fijas en docs/nfl.js) y anotadores con "Paga bien desde".
- Probado: descarga real 2015-2026, pruebas (63 NBA, 81 NFL), navegador a 360, 390 y 895 px. NO probado: Windows,
  celular real, página publicada, ESPN en vivo ni periodos contra partidos nuevos (no se guardan fotos de P6).

## NFL P7: TDs, goles de campo, pérdidas y capturas (26 dic 2026)
- sports/nfl/conteos.py; NFL > Partido. P6 (de otra IA) revisada: pruebas en OK.
- Examen 2023-2025 (INFORME_CONTEOS.md): TDs y capturas mejoran poco al promedio de liga; goles de campo y pérdidas,
  casi nada. La regla "liga + ajuste" se eligió viendo ese examen. Sin líneas históricas: práctica.
- Probado con descarga real, pruebas y navegador. NO probado: Windows, celular real ni página publicada.

## NHL H1: datos y líneas (26 dic 2026)
- Plan en PLAN_NHL.md (H1 a H8). Cargar_NHL.cmd carga 2011-hoy; Actualizar.cmd guarda líneas antes de cada partido.
- Probado: descarga real y pruebas. NO probado: ESPN en vivo ni Windows. La página todavía no muestra NHL.
- Confirmado en la compu del usuario: llegan líneas, porteros probables y lesionados. Sigue: H2 (modelo de partido).

## NHL H2: modelo de partido (26 dic 2026)
- sports/nhl/modelo.py y evaluar.py; Modelo_NHL.cmd. Detalle en sports/nhl/INFORME_MODELO.md.
- 2024-2026: gana a las referencias en goles por equipo y diferencia. Total: no demostrado (se usa promedio del
  equipo). Ganador: no demostrado contra Elo (se usa Elo). Sin ventaja contra el mercado: práctica.
- Hay que correr una vez Cargar_NHL.cmd (baja de nuevo para guardar la portería vacía) y luego Modelo_NHL.cmd.
- Probado: descarga real y pruebas. NO probado en Windows. La página todavía no muestra NHL. Sigue: H3.

## NHL H3: mercados de partido y periodos (26 dic 2026)
- sports/nhl/mercados.py y examen_mercados.py; detalle en sports/nhl/INFORME_MERCADOS.md. Se ve con Modelo_NHL.cmd.
- Poisson corregido por diferencia de goles. 26 de 40 mercados activos; total del partido apagado.
- H1: el usuario da por buenas las líneas y momios guardados en su compu.
- Probado: descarga real y pruebas. NO probado en Windows. La página todavía no muestra NHL. Sigue: H4.

## NHL H4: pestaña NHL (26 dic 2026)
- sports/nhl/pagina.py y docs/nhl.js: Partido, Jugadores (solo porteros y lesionados), Periodos y Rendimiento;
  portero a mano, momio justo y revisar un momio (se guarda solo en el navegador).
- Cada semana o antes de jugar: Cargar_NHL.cmd y luego Actualizar.cmd.
- Probado: pruebas (63 NBA, 85 NFL, 39 NHL) y navegador con datos reales; líneas y porteros de la prueba inventados.
  NO probado: Windows, ESPN en vivo, celular real ni página publicada. Sigue: H5.

## NHL H5: proyecciones de jugador (26 dic 2026)
- sports/nhl/proyecciones.py y evaluar_jugadores.py; detalle en sports/nhl/INFORME_JUGADORES.md (Modelo_NHL.cmd).
- 2023-2026: las 8 ganan al promedio del jugador (10 y 82 partidos). Arena y power play no aportaron.
- Todavía no se ven en la página (H6 y H7).
- Probado: pruebas (63 NBA, 85 NFL, 47 NHL) y examen con datos reales. NO probado en Windows. Sigue: H6.

## NHL H6: probabilidades de jugador (26 dic 2026)
- sports/nhl/probabilidad_jugadores.py; detalle en sports/nhl/INFORME_PROBABILIDADES.md (Modelo_NHL.cmd).
- 2024-2026: los 20 mercados ganan a la frecuencia reciente del jugador; unas pocas bandas sin calibrar. Líneas de
  prueba, sin momios: práctica. Todavía no se ven en la página (H7).
- Probado: descarga real, examen y pruebas. NO probado en Windows ni con lesionados reales de ESPN. Sigue: H7.

## NHL H7: jugadores en la página (26 dic 2026)
- sports/nhl/picks.py; NHL > Jugadores: candidatos, anotadores, distinto a su promedio y revisar mi línea.
- Sin líneas reales de jugador: nada es pick ni demuestra ventaja. Se guardan fotos antes del partido para H8.
- Probado: pruebas y navegador a 390 px con historial real y partidos inventados. NO probado: Windows, ESPN en vivo,
  celular real ni página publicada. Sigue: H8.

## NHL H8: calificar, aprender y medir (26 dic 2026). Plan NHL completo.
- sports/nhl/ventaja.py; NHL > Rendimiento. Rutina: Cargar_NHL.cmd y luego Actualizar.cmd.
- No hay ventaja validada. Probado: pruebas y ensayo con partidos jugados y momios simulados. NO probado: Windows,
  ESPN en vivo, celular real ni página publicada. Sigue: usarlo, juntar partidos y corregir lo que salga.

- Revisión NHL (26 dic 2026): 63+85+66 pruebas OK y pantalla probada con datos del 26 dic. Cambios: Actualizar.cmd refresca el historial NHL; la tira de partidos muestra el elegido; MANUAL con sección NHL. Sin probar en Windows.

## Soccer: plan escrito (26 dic 2026)
- PLAN_SOCCER.md (fuentes probadas y 11 ligas, prioridad esquinas y goles, fases S1-S9). Sigue: S1.

## Soccer S1: datos y líneas (26 dic 2026)
- sports/soccer/: historial.py (Cargar_SOCCER.cmd, datos/soccer_historial.sqlite) y recolector.py (lo llama
  Actualizar.cmd, datos/soccer.sqlite). Equivalencias de nombres en equipos.py.
- Probado con descarga real de GitHub: 93,034 partidos y 65,792 registros de jugador; correr dos veces no duplica;
  6,821 marcadores comparados, 1 distinto (Union Berlin - Bochum, 14 dic 2024). Argentina sin comparar.
- NO probado: ESPN ni football-data (bloqueadas), Windows. La lectura de ESPN se escribió sin ver una respuesta real.
- Huecos: Liga MX 2025-26 entera y Argentina 2025 casi completa (hay 240 partidos); descanso y esquinas viejas de
  ambas; jugadores de temporadas pasadas (no programado). No se guardan líneas de esquinas.
- Falta para cerrar: que el usuario mande sus líneas SOCCER. Sigue: S2 (modelo de goles).

## Soccer S1: revisión con la salida del usuario (26 dic 2026)
- ESPN daba error 400: desde sep 2026 rechaza rangos de fechas. Ahora se pide por mes (recolector e historial).
  Causa confirmada con reportes públicos; NO probado contra ESPN en vivo. No se habían guardado líneas.
- Matches.csv trae México y Argentina con día y mes volteados (día 12 o menor). Se corrige solo si se nota.
  Contra openfootball 2024-25 (Liga MX) coinciden 101 en vez de 82, 0 marcadores distintos. Eso inflaba los totales.
- "Estudiantes Rio Cuarto" ya se empareja. La base de historial vieja se aparta sola y se arma de nuevo.
- ESPN no guarda partidos con nombres desconocidos (evita duplicados); los reporta.
- 19 pruebas de soccer, 63, 85 y 66 de NBA, NFL y NHL: pasan. Carga real desde GitHub dos veces: sin duplicar.
  NO probado: ESPN, football-data, Windows.
- Falta: que el usuario mande las líneas SOCCER nuevas y datos/soccer_muestra_espn.json. Con football-data, los
  huecos de Liga MX 2025-26 y Argentina 2025 sí se llenan (salida del usuario). Sigue: S2 (modelo de goles).

## Soccer S1: confirmado en la compu del usuario (26 dic 2026)
- ESPN responde: 64 líneas guardadas. football-data responde. Esquinas: Liga MX 2,435 y Argentina 2,680 partidos.
- Tres nombres más emparejados. Tiempo extra de Argentina (open-matchday) se cambia por el marcador de 90 minutos.
- Pendiente: alineaciones aún sin ver (0). Descanso de MX y ARG sigue corto (315 y 206). Vélez - Belgrano
  (20 nov 2026) queda dudoso: ninguna fuente da el 1-1 que sugieren los minutos. Partidos con tiempo extra
  sin diferencia de marcador conservan estadísticas de 120 minutos (revisar en S3 y S6).

## Soccer S2: modelo de goles, revisado e instalado sobre la S1 corregida (26 dic 2026)
- sports/soccer/modelo.py, evaluar.py, parametros.json, INFORME_MODELO.md y Modelo_SOCCER.cmd.
- Europa verificada: 16 mercados le ganan a las tres referencias; el ajuste usa solo hasta 2022-23.
- Liga MX y Argentina: el examen original usó datos malos. Todo apagado hasta correr
  Cargar_SOCCER.cmd (ahora ajusta solo) y revisar datos/soccer_examen.txt que mande el usuario.
- Descanso no mejora: no entra. El mercado histórico sale mejor que el modelo. No pronostica la semana todavía.
- 27 pruebas de soccer pasan. NO probado en Windows. Sigue: cerrar MX y ARG; después S3 (esquinas).

## Soccer S2 cerrada (27 dic 2026)
- Examen en la compu del usuario con datos corregidos: 16 de 77 mercados activos (Europa). Liga MX (1017 partidos) y
  Argentina (1673): ninguno gana con claridad a las tres referencias.
- parametros.json bueno es el de la compu del usuario (lo escribió Cargar_SOCCER.cmd): no reemplazarlo.
- Sigue: S3 (esquinas), que ya tiene datos de Liga MX y Argentina.

## Soccer S3: modelo de esquinas (27 dic 2026)
- sports/soccer/esquinas.py, evaluar_esquinas.py, parametros_esquinas.json, INFORME_ESQUINAS.md.
- Europa: 53 de 121 mercados activos (41 por equipo, 12 totales). Los totales casi no mejoran al promedio.
- Examen en la compu del usuario: 58 de 121 activos (MX 1, ARG 4). Liga MX se queda corta en esquinas
  (dijo 53.8% / pasó 64.7% en más de 9.5, 2026). Ver INFORME_ESQUINAS.md.
- 32 pruebas de soccer, 63 NBA, 85 NFL, 66 NHL pasan. NO probado en Windows. Sigue: S4 (o adelantar S5).

## Soccer S5 y corrección de nivel de esquinas (27 dic 2026)
- docs/soccer.js, sports/soccer/pagina.py (docs/soccer.json + fotos inmutables en datos/soccer.sqlite).
- Actualizar.cmd trae resultados recientes (historial --al-dia) y arma la pestaña.
- Esquinas: parámetro 'nivel' por liga. Europa 56/121. Verificado en la compu del usuario: 61/121; Liga MX casi no mejora (ver informe).
- 36 pruebas de soccer. NO probado en Windows. Sigue: S4, y S9 para calificar las fotos.

## Soccer S4: resultado, mitades y tarjetas (27 dic 2026)
- sports/soccer/mercados.py, evaluar_mercados.py, parametros_mercados.json, INFORME_MERCADOS.md; página con Mitades y Tarjetas.
- Activos: resultado 22 de 55, mitades 0 de 220, tarjetas 23 de 81. Champions no se hizo.
- Cargar_SOCCER.cmd y Modelo_SOCCER.cmd ahora corren también evaluar_mercados.
- Falta confirmar en la compu del usuario (Liga MX 3 vías y doble salieron activos aquí con historial incompleto).
- 42 pruebas de soccer, 63 NBA, 85 NFL, 66 NHL pasan. NO probado en Windows. Sigue: S6, y S9 para calificar las fotos.

## Soccer S9: calificar, aprender y medir (27 dic 2026)
- sports/soccer/ventaja.py; panel en Rendimiento. Califica la última foto antes del inicio; ventaja simulada contra líneas guardadas.
- Probado solo con fotos de ejemplo. Falta ver partidos reales calificados en la compu del usuario.
- El usuario nota que casi todo sale ~10 esquinas y ~2-3 goles: probado un modelo con mucho más contexto; en esquinas
  no mejora y en goles apenas. No se cambió. Lo que podría aportar (alineaciones, árbitro) no tiene historia.
- 47 pruebas de soccer, 63 NBA, 85 NFL, 66 NHL pasan. NO probado en Windows. Sigue: S6.

## Arreglo NBA: apellido cortado en el reporte oficial (27 dic 2026)
- "Gilgeous-Alexander" se leyó como "Shai Alexander" y Duela lo contó como si jugara (OKC en HOU, 27 dic).
- oficial.py une el guion partido; datos.py iguala cada baja con la plantilla y avisa si no puede.
- La proyección y los picks guardados de ese partido están mal: tomarlo en cuenta al calificar.
- 65 pruebas NBA pasan. No se pudo abrir el PDF desde aquí; confirmar en la compu del usuario.

## Soccer S6: proyecciones de jugador (27 dic 2026)
- sports/soccer/jugadores.py, parametros_jugadores.json, INFORME_JUGADORES.md; sección Jugadores en la página.
- Solo hay datos de jugadores 2026-27: ajuste antes de noviembre, examen después. Los 6 datos ganan a los promedios,
  por poco. historial.py trae jugadores una vez al día.
- Sin ver alineaciones reales de ESPN: falta confirmar que los nombres coinciden. NO probado en Windows. Sigue: S7.

## Soccer S7: probabilidades de jugador (27 dic 2026)
- sports/soccer/probabilidad_jugadores.py, parametros_probabilidades_jugadores.json e
  INFORME_PROBABILIDADES_JUGADORES.md; Cargar_SOCCER.cmd y Modelo_SOCCER.cmd ya lo corren. config.json: "soccer".
- Examen nov-dic 2026: 22 de 22 mercados ganan a las tres referencias; se podría mostrar 63% de los porcentajes (69%
  con alineación), el resto «sin calibrar». Las bandas se eligieron mirando ese examen. Sin momios: práctica.
- No se ve aún en la página. Probado: descarga real de GitHub y pruebas. NO probado: Windows ni ESPN. Sigue: S8.

## Soccer S8: candidatos en la página (27 dic 2026)
- sports/soccer/picks.py; soccer.js: candidatos de esquinas y goles (Partido y Esquinas), candidatos de jugador,
  anotadores y revisar mi línea (Jugadores). Sin línea ni momio real: no son picks.
- Equipos: solo mercados activos (no tienen calibración por banda). Jugadores: solo bandas calibradas y "más de".
- Fotos antes del partido en la tabla fotos_candidatos.
- Calificación (ventaja.py): Rendimiento > "¿Aciertan los candidatos?". Quien no jugó no cuenta. Sin momios: no
  mide ventaja. Probado con pruebas; falta verlo con partidos reales.
- Probado: pruebas y navegador a 390 px con historial real y partidos inventados. NO probado: ESPN en vivo,
  alineaciones ni bajas reales, Windows ni celular real.
- S7 confirmada en la compu del usuario: examen idéntico y 57 pruebas sin fallas.

## Detalles tras la revisión final (27 dic 2026)
- NBA: ya no se guarda el nombre de la casa en datos.json.
- Soccer: en Jugadores se marcan a mano las bajas (solo en el navegador; no reparte minutos).
- Soccer: la ventana avisa si una alineación trae más de 2 titulares sin reconocer. Aún no se ha visto ninguna real.

## Recomendaciones NBA y aviso en NFL (28 dic 2026)
- sports/nba/recomendar.py: por partido (total, spread, puntos por equipo, un pick de alta y uno de oportunidad) con
  argumentos, y top 5 de la jornada. Base: la línea; la proyección pesa 0.3 (config.json -> "recomendar").
  Los pesos de los argumentos son supuestos sin probar. Se guardan antes del partido y se califican en Rendimiento.
- NFL: se avisa que la línea manda y que los totales de Duela no se usen. Se probaron variables nuevas para totales
  (2016-2022 ajuste, 2023-2026 examen): error 10.62 -> 10.50, sin más aciertos; no se activó.
- Sigue: momios estimados por casa con las capturas del usuario (PLAN_RECOMENDACIONES.md, R4).
- NO probado en Windows ni con un Actualizar.cmd real.

## Interfaz NBA (28 dic 2026)
- Partido en 4 secciones, recomendaciones compactas y resumen en Rendimiento. Probado en navegador a 390 px.
- Lo que sigue esta en PLAN_MEJORAS.md (empezar por A1).

## Interfaz NFL, NHL y Soccer (28-dic-2026)
- Rendimiento: resumen 🟢🟡🔴 arriba y lo técnico plegado (piezas compartidas en docs/index.html).
- NHL y Soccer: mercados apagados ocultos con botón; apuestas agrupadas. NHL: cuadro "Lo más claro". Soccer: ligas con partidos primero.
- Probado: pruebas de los 4 deportes y navegador a 390px con datos de prueba. Falta verlo publicado.
- Sigue: PLAN_MEJORAS.md, A1.

## A1: prueba de argumentos (28-dic-2026)
- Hecho: Probar_argumentos.cmd (herramientas/probar_argumentos.py). Escribe datos/resultado_argumentos.txt.
- Probado solo con temporadas inventadas; falta correrlo con los datos reales del usuario.
- Sigue: ver PARA_OTRA_IA.md.
- Alta probabilidad en la tarjeta muestra "Momio aprox." = 1/(p+0.095) (7 capturas reales; afinar con más).

## A1: resultado aplicado (28-dic-2026)
- NO SUMA: ataque propio (puntos de equipo, 47.2%) y mejor equipo en la temporada (spread, 49.5%). Ya no pesan.
- AYUDA (jugadores): historial reciente, coincide con la probabilidad y minutos estables. Sin cambios; líneas estimadas.
- Lo demás NO SE SABE: sin cambios. Sin argumentos, el lado lo decide Duela contra la línea.
- Probado: pruebas de NBA. NO probado: Windows ni un Actualizar.cmd real. Sigue: A2.

## A2: prueba de minutos preparada (28-dic-2026)
- Probar_minutos.cmd (herramientas/probar_minutos.py) escribe datos/resultado_minutos.txt. No cambia la proyección.
- Probado solo con datos inventados. Sigue: el usuario manda el archivo; activar en picks.simular solo lo que diga
  SIRVE (y revisar que no empeoren los aciertos de picks).
- Resultado: "Todo junto" SIRVE (4.972 -> 4.586 min). Está en picks.py, APAGADA (ajuste_minutos).
  Probar_picks_minutos.cmd compara los picks. Activar (config.json -> picks) solo si no empeoran; al activar,
  subir VERSION_CAL y correr Calibrar_picks.cmd.
- A2 ENCENDIDA: fallo de probabilidad 230.4 -> 228.2 (73220 casos, líneas estimadas); minutos 4.94 -> 4.59.
  Alta probabilidad: decía 83.5%, pasó 87.7%. VERSION_CAL 5: correr Calibrar_picks.cmd. Sigue: A3.

## A3: prueba de picks ligados preparada (28-dic-2026)
- Probar_ligados.cmd (herramientas/probar_ligados.py) escribe datos/resultado_ligados.txt. No cambia la página.
- Sigue: con el archivo, avisar en la página solo las parejas VAN JUNTOS / SE ESTORBAN. No mide total ni spread.
- Resultado: solo el mismo jugador va ligado; compañeros y rivales casi sueltos (total y spread sin medir).
  A3 hecha: aviso en la página. No se muestra probabilidad conjunta. NO visto en navegador. Sigue: A4.

## A4: contra la línea final (28-dic-2026)
- NFL, NHL y Soccer ya lo hacían (línea vista <=180 min antes). NBA ahora igual (tabla linea_final) y también para
  las recomendaciones de total, spread y equipo. Picks de jugador: sin línea real, no se comparan.
- Partidos NBA anteriores a esto quedan sin línea final. NO probado en Windows. Sigue: A5.

## A5: revisión de Soccer y NHL (28-dic-2026)
- Error corregido (afecta lo dicho en A4): en NHL y Soccer la línea "publicada" para el movimiento era la última foto,
  o sea casi la final, y salía 0. Ahora se mide desde la primera foto. Retorno y compuerta sin cambios.
- NHL: "no jugó" contaba a todos los proyectados; ahora solo candidatos.
- Modelos sin cambios: pocos casos. Soccer: 0 de 83 candidatos calificados; si sigue así tras el 30-dic, revisar.

## Peticiones del usuario (28-dic-2026, noche)
- Recomendaciones de 1ª mitad y 1er cuarto (ganador, spread, total). Líneas de la casa estimadas; SIN probar.
- Líneas alternas de partido limitadas cerca de la principal (CFG alt_*; ajustable en config.json "recomendar").
  Faltan capturas de las alternas que sí ofrece la casa.
- Picks: filtro por tipo y botón "Forzar pick". Mejores de la jornada: parlay de alta y de oportunidad (4).
- Probado: pruebas NBA y navegador 390px con los datos del 28-dic. NO probado en Windows.
- Aparte: el usuario pidió a otra IA investigar modelos; llegará un .md.

29-dic: recomendaciones en tarjetas, "Mi ticket" (solo en el navegador), buscador de jugador y autopsia de fallos de picks (aprendizaje.autopsia_picks, se ve en Rendimiento).
29-dic: generador de parlays (Picks → Generador) y parlays recomendados calificados en Rendimiento (tabla parlays, recomendar.historial_parlays).
29-dic: sin emojis, navegación abajo en celular, Picks en tres modos (Lo mejor / Todos los picks / Generador), Fútbol y Córners.
29-dic: el generador calcula su momio aparte (PAGA_PROMO=.82, medido con 10 líneas reales); el resto de la página no cambia.
29-dic: gráfica de últimos 10 en picks, vistazo por partido, resumen de la última jornada, momio no-alta = .94/p, autopsia compara más/menos y menos con minutos estables (solo medición; decidir en la siguiente calibración).
29-dic: NFL: aviso de titulares (sem 17+), mercados en observación (20+ casos y 12 pts abajo), tarjetas con gráfica y ticket; NHL: tarjetas con ticket; ticket compartido entre deportes. Fútbol sí califica (10 de 90 fotografiados).
29-dic: NFL acarreos 'más' ajustado por rol (suplente -0.46, titular +0.28 en log-odds); medido 2023-2025 y examinado en 2026. Carrera+recepción está bien en 8 mil casos: su mala racha en vivo no justifica tocarlo.
- 29-dic: se quitaron Mi ticket y Mi registro; tarjetas con menos etiquetas (detalle en "Por qué"), encabezado fijo, transiciones y menos avisos.
- 29-dic: Lo mejor y parlays sugeridos: piso de momio (alta ~1.08, oportunidad ~1.34) sin tope; compiten todas las líneas y decide contexto + probabilidad (recomendar.py).
- 29-dic: Lo mejor agrupado (Jugadores/Partido/Mitades), un solo cuadro de parlay, cuenta regresiva en partidos y color de equipo en tarjetas.
- 29-dic: NHL, parlay de goles por equipo (2 a 4, uno por partido, momio desde ~1.25; total de partido fuera por apagado). Rechazado: ledger/registro/tickets o app de seguimiento personal.
- 30-dic: Probar_argumentos.cmd ahora también mide "rival por posición" y triples (dijo/pasó). Falta correrlo con datos reales; sin cambios en la página hasta ver datos\resultado_argumentos.txt.
- 30-dic: "Con él / Sin él" (sports/nba/sin_el.py): en Partidos > Equipos y en "Por qué" del heredero. Solo informa.
- 30-dic: con el resultado real de Probar_argumentos, en "Lo mejor" solo pesan bajas, historial reciente y rival a su posición (sports/nba/posicion.py); el resto es "solo dato". Triples "más" 55-75%: -3.7 puntos.
- Soccer (30-dic): panel "¿Más o menos?" (goles y córners, línea a elegir) con lectura solo en mercados activos y últimos 10 partidos como contexto.
- Soccer (30-dic): el panel siempre escoge lado. Prueba 2023-26 en la línea pareja: goles 55% (equipo 60%), córners 53-54%; contexto extra (forma, rival, descanso, etc.) no mejora (±0.2), no entra.
- Parlay del día en NHL y soccer (core/parlay.py): máx 4, uno por partido, se guarda antes y se califica en Rendimiento. NHL: goles por equipo; soccer: goles y córners activos.
- Parlay: piso NHL 1.30, soccer 1.25; córners en la mejor línea (no miserias) con nota de hacia dónde ir en la pareja.
- Soccer (30-dic): pestaña "Lo mejor" del día. Parlay simulado 2023-26 (734 días): picks dijo 74 / pasó 72.5, parlay 33/32; córners "más" -3 puntos. Córners de Championship fuera del parlay (la casa no los abre).
- Generador NBA ya no usa partidos empezados. Nuevo Probar_parlays.cmd (herramientas/probar_parlays.py): arma los parlays NBA/NHL de días pasados. Falta correrlo con datos reales.
