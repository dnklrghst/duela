# Prompt de reinicio: Duela NBA

Versión completa del 22 de diciembre de 2026. Sustituye a todos los prompts anteriores de NBA.

**Cómo usarlo:** guardar este documento como `PLAN.md` dentro de `C:\Duela` y escribir a Codex: “Lee PLAN.md, el bloque 0 completo, y ejecuta solo la fase 0”. En las sesiones siguientes: “Lee AGENTS.md y PROGRESO.md y ejecuta solo la fase N de PLAN.md”.

## Bloque 0: objetivo y reglas

Se construye desde cero un sistema de proyección de partidos y jugadores de la NBA con página web pública y gratuita. Un equipo lo ejecuta y los usuarios lo consultan desde el celular. Quien consulta no sabe programar.

Debe entregar por partido: marcador, probabilidad de ganar, spread, total, totales por equipo, cada cuarto y mitad, estadísticas de equipo, proyecciones de jugador y picks, con rango y nivel de confianza. Todas las cifras salen de la misma simulación y deben cuadrar entre sí (puntos con tiros, triples y libres).

### Forma de trabajo

- Antes de cada fase, repetir en máximo 8 líneas qué se entendió, qué se tocará y qué no. Esperar confirmación.
- Una fase por sesión. Al terminar: ejecutar pruebas, mostrar una tabla breve de resultados, hacer commit, actualizar `PROGRESO.md` y detenerse.
- Una sola carpeta (`C:\Duela`, fuera de OneDrive), un solo repositorio y una sola forma de publicar. Rutas relativas. Sin copias ni archivos con número de versión en el nombre.
- No leer completos los archivos grandes; usar muestras y búsquedas.
- Pedir ayuda solo cuando sea indispensable, un paso a la vez y en lenguaje simple.
- Todo peso o umbral va en `config.json` y se justifica con una prueba.
- Las pruebas avanzan por fecha, usan solo lo conocido antes de cada partido y separan ajuste, validación y prueba final. El modelo no cambia por una mala noche.

### Reglas permanentes (copiar a REGLAS\_HEREDADAS.md)

1. Nunca inventar datos, líneas ni momios. Lo estimado se rotula “estimación”.
2. Un rango de momio (“>1.30”) nunca se trata como momio exacto ni se usa su límite inferior.
3. Un pick recomendado exige línea y momio exactos capturados.
4. Las bajas restan producción real: el reemplazo tiene su propio nivel.
5. No castigar dos veces una ausencia que las estadísticas recientes ya reflejan.
6. El total es la suma de los cuartos, nunca el total dividido.
7. Ningún descarte duro por muestra chica: se baja el nivel y se muestra la razón.
8. No usar pesos fijos sin calibrar ni ventanas de solo 10 partidos.
9. No copiar el mercado ni forzar diferencias: se muestran Mercado, Duela base y Duela final, con la causa.
10. Si algo no supera su prueba, se desactiva y la página lo dice. Nunca bloquea el resto del proyecto.
11. No prometer ganancias ni llamar seguro a un pick.
12. Los momios y apuestas reales nunca se suben a GitHub.

## Fase 0: publicación y orden

El proyecto anterior fallaba al publicar, así que esto va primero.

1. Respaldo: renombrar la carpeta vieja a `Duela_viejo` y descargar su repositorio como zip. No borrar nada.
2. Revisar el Programador de tareas de Windows y desactivar cualquier tarea de la copia vieja. Informar lo encontrado.
3. Crear entorno de Python, repositorio nuevo y GitHub Pages desde una sola rama y carpeta (`docs/`).
4. Estructura: `core/`, `sports/nba/`, `docs/`, `datos/` y `privado/` (ambas fuera de Git), `config.json`, `AGENTS.md`, `PROGRESO.md`.
5. Un solo `Actualizar.cmd`: descargar, calcular, probar, generar `docs/datos.json`, commit, `git pull --rebase`, push (nunca force push) y verificar que la página publicada muestra la hora nueva. Si falla, conservar el último dato bueno y mostrar “última actualización correcta: hace X”.
6. La página es estática y lee un archivo de datos pequeño. Una sola tarea programada, que se pueda pausar.

**Para continuar:** tres actualizaciones seguidas verificadas. Si falla, mostrar `git status`, `git remote -v` y el error textual.

## Fase 1: datos sin bloqueos

- Consultar desde la computadora local, no desde la nube. API de la NBA (`nba_api`) con pausas de unos 2 segundos y tiempo de espera de 12.
- Respaldos: calendario del CDN de la NBA y luego ESPN; lesiones del PDF oficial (lector por columnas, detectar “NOT YET SUBMITTED”) y luego ESPN; `correcciones.csv` para ajustes a mano. Leer páginas de NBA.com solo como último recurso y si sus términos lo permiten.
- Una sola función de consulta con caché, pausa y un reintento; sin reintentar ante 403, 404 o 429.
- Cargar al menos tres temporadas: resultados, marcador por cuarto, cajas con minutos, jugada por jugada, estadísticas de equipo por periodo (verificar que respondan), plantillas, lesiones, descanso, viajes y líneas del día de ESPN, con captura manual de respaldo.
- Alerta de datos raros: reporte faltante, jugador en dos equipos o cifras que no cuadran. Se bloquea solo lo afectado.

**Para continuar:** tabla de cobertura y estado de cada fuente visibles en la página.

## Fase 2: partido y bajas

- Ratings de ataque y defensa con temporada completa, peso reciente, ajuste por rival y prior al inicio. Detectar traspasos, cambio de entrenador o rotación.
- Valorar la plantilla completa y restar las bajas de hoy. Repartir minutos y tiros con nivel real de cada sustituto, medido en partidos con y sin el ausente. Incluir ataque, defensa, rebote, ritmo y efecto de varias bajas juntas.
- Quinteto oficial cuando salga; antes, probable (solo si la fuente lo permite) o inferido, con etiqueta y confianza.
- Dudosos: probabilidad de jugar con historial y simulación con y sin él. No asumir 50/50.
- Contexto: descanso, noches seguidas, viajes, altitud, momento de la temporada, calidad de tiro frente a rachas y riesgo de paliza según el margen esperado.
- Panel “Bajas consideradas: jugador, puntos que resta” y aportes de cada factor.
- Comparar contra Elo, promedio, siempre local y línea de cierre histórica (verificar fuente gratuita). Referencias: 66% a 69% de acierto, error de margen 10 a 11.5 y de total 14.5 a 15.
- Alarmas antes de publicar: total sesgado contra el mercado, probabilidades comprimidas o diferencias enormes.

**Para continuar:** un equipo sin su estrella baja de forma medida y visible. Si el modelo no supera a Elo, se avisa, se desactiva la ventaja y se continúa.

## Fase 3: cuartos y mitades

- Partir del promedio real de la liga por cuarto.
- Por equipo y cuarto: ritmo, puntos por 100 posesiones, defensa, rival, local o visita y descanso, con la temporada completa. La contracción hacia la liga se elige por validación, no se fija.
- Rotación por cuarto con los minutos reales de cada jugador, ajustada por bajas y marcador.
- Spread, total y ganador por cuarto y mitad; prórroga calibrada con su frecuencia histórica.
- Comparar el error por cuarto contra el reparto parejo y el promedio de la liga.

**Para continuar:** ningún par de equipos sale idéntico sin justificación. Si el efecto por equipo no mejora, usar el perfil de la liga y decirlo. Las diferencias reales suelen ser pequeñas; no exagerarlas.

## Fase 4: picks de jugador

**Mercados:** puntos, rebotes, asistencias, triples y combinados, en “más de” y “menos de”. Los combinados se simulan juntos.

**Cálculo:** primero los minutos, con escenarios normal, paliza, faltas y regreso con límite; después volumen y eficiencia según quién juega, quién falta y el rival. Mostrar la probabilidad de empate en líneas enteras y lo que el jugador necesita para cumplir (minutos y tiros).

**La lista se genera sola, para todos los partidos y sin depender de Stake.** No debe exigir que el usuario escriba una línea para ver candidatos.

- **Referencia:** probabilidad por umbral y momio mínimo (1 ÷ probabilidad, más 5%). Sin umbrales absurdos que ninguna casa ofrece.
- **Candidato:** contra una línea probable estimada con la mediana reciente, rotulada como estimación.
- **Recomendado:** línea y momio exactos capturados, calibración cumplida y ventaja frente al momio.

Dos secciones visibles:

- **Alta probabilidad** (momio de 1.10 a 1.30), con el filtro más estricto.
- **Oportunidades** (momio mayor a 1.30), solo con causa medida: baja, minutos, rol, rival o ritmo. Incluir segundos y terceros beneficiarios y líneas alternas.

Sin momio capturado, los candidatos se ubican según su momio mínimo y se rotulan como estimación.

- Calidad A, B o C con razón visible. Muestra chica, pocos minutos o pocas coincidencias bajan a C.
- Contrastar modelo e historial de forma estadística. Si la probabilidad difiere más de unos 20 puntos de la implícita en el momio, marcar como posible error y no recomendar.
- Dudosos y reportes incompletos: mostrar como “preliminar” y recalcular.
- Embudo por partido: evaluados, descartados con motivo y candidatos. Ningún partido queda vacío sin explicación.
- Calibración con partidos pasados por estadística y banda. “Recomendado” exige al menos 200 casos y diferencia menor a 3 puntos; hasta entonces, “práctica”. No exigir precios históricos.
- Avisar que los picks del mismo partido están relacionados y que combinar baja mucho la probabilidad.

**Captura desde el celular:** escribir línea y momio de Betway y de Stake en la página, ver al instante si conviene y cuál paga mejor. Se guarda solo en ese navegador, con exportación. “Mi registro” anota lo tomado, el resultado y el retorno real.

Stake automático es opcional, apagado por defecto, nunca bloquea y se avisa que puede incumplir sus términos o diferir de Stake.mx.

**Para continuar:** hay candidatos en los partidos con datos o una explicación clara.

## Fase 5: interfaz

Cinco pestañas, primero celular, modo claro y oscuro, buen contraste y color por equipo sin logos.

- **Partidos:** Mercado, Duela y diferencia, con la causa en una línea; cuartos y detalle desplegables.
- **Picks:** “¿qué jugadores reviso hoy?”: Alta probabilidad y Oportunidades, con línea, probabilidad, momio mínimo y razón.
- **Rendimiento:** tabla corta contra mercado y Elo, calibración y aciertos. Sin tarjetas repetidas.
- **Simulador:** activar o quitar jugadores y ver el cambio en puntos.
- **Guía:** una pantalla.

No repetir cifras, esconder líneas vencidas, evitar párrafos técnicos e imprimir en pocas páginas.

## Fase 6: medir la ventaja

- Guardar proyecciones y candidatos sin poder modificarlos (no cada línea leída).
- Guardar línea de apertura, de publicación y de cierre, y medir si se mueve hacia Duela.
- Estudiar cuándo falla el mercado (bajas, descanso, ritmo, quinteto) y marcar ventaja solo si se valida fuera de muestra. Empezar en modo sombra.
- Priorizar donde puede haber más margen, sin suponerlo: líneas de jugador, cuartos, mitades y totales por equipo.
- Avisar qué cambió tras cada noticia y hace cuánto salió.
- Autopsia diaria: minutos, puntería, paliza, lesión durante el partido o varianza.

## Fase 7: cierre

Todas las pruebas pasan con un comando. Entregar manual corto de uso y solución de problemas, `EXPANSION.md` para agregar NFL, NHL y soccer, e informe de qué mejoró, qué no y qué quedó desactivado. Opcional: alertas gratuitas por Telegram y prueba del efecto de los árbitros.
