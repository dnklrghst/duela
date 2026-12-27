# Soccer S3: modelo de tiros de esquina (27 dic 2026)

## Qué hace
- Esquinas esperadas por equipo: lo que saca, lo que concede el rival, local o visitante, liga por liga.
- Cruza dos datos más: qué tan favorito es cada equipo (del modelo de goles) y los tiros totales.
- Probabilidad de cada número de esquinas (binomial negativa); el total tiene su propia dispersión.
- `esquinas.pronosticar()` sirve cualquier línea; es lo que usará la página (S5).

## Resultado (ajuste hasta 2022-23; examen 2023-24 a 2025-26)
"Falla" = diferencia media entre el total esperado y el real, en esquinas.

| Liga | Partidos | Falla modelo | Falla prom. liga | Falla prom. equipo | Totales activos (de 6) | Por equipo activos (de 5) |
|---|---|---|---|---|---|---|
| Premier League | 1140 | 2.71 | 2.75 | 2.74 | 4 | 5 |
| Championship | 1654 | 2.76 | 2.76 | 2.75 | 0 | 4 |
| LaLiga | 1140 | 2.57 | 2.62 | 2.59 | 2 | 5 |
| Serie A | 1140 | 2.66 | 2.72 | 2.69 | 6 | 5 |
| Bundesliga | 918 | 2.70 | 2.71 | 2.71 | 0 | 5 |
| Ligue 1 | 917 | 2.70 | 2.70 | 2.70 | 0 | 5 |
| Eredivisie | 918 | 2.66 | 2.69 | 2.68 | 0 | 5 |
| Primeira Liga | 918 | 2.73 | 2.79 | 2.72 | 0 | 5 |
| Pro League de Bélgica | 934 | 2.65 | 2.65 | 2.64 | 0 | 2 |

- **Por equipo: aquí sí mejora.** 41 de 45 mercados europeos le ganan a las dos referencias con intervalo del 90%.
- **Totales: mejora muy poca.** 12 de 54 en Europa. El total falla por unas 2.7 esquinas, casi igual que un promedio.
  En los partidos nuevos de 2026 el modelo va prácticamente empatado con el promedio de liga.
- Calibración de los activos: diferencia media entre "dijo" y "pasó" de 0.9 puntos (máxima 2.9).

## Liga MX y Argentina (examen en la compu del usuario, 27 dic)
En total: **58 de 121 mercados activos** (53 de Europa, igual que arriba; 1 de Liga MX y 4 de Argentina).

| Liga | Partidos | Falla modelo | Falla prom. liga | Falla prom. equipo | Activos |
|---|---|---|---|---|---|
| Liga MX | 1011 | 2.96 | 2.99 | 2.92 | por equipo 2.5 |
| Argentina | 1259 | 2.60 | 2.62 | 2.60 | total 10.5 y 11.5; por equipo 4.5 y 5.5 |

- **Liga MX se queda corta.** Más de 9.5 totales: dijo 42.9% y pasó 47.5% en el examen; en 2026 (167 partidos)
  dijo 53.8% y pasó 64.7%. El mercado activo (equipo 2.5) dijo 72.3% y pasó 76.9%: tomarlo con cuidado.
  Causa sin investigar. Antes de mostrarla en la página (S5), corregirlo o avisarlo.
- Argentina bien calibrada en lo activo; la ventaja es pequeña y en 2026 los totales no la repiten.
- En las 11 ligas, favorito mejora +0.0304 y tiros +0.0077; descanso no.

## Corrección de nivel (27 dic, después de ver el examen)
- El modelo ahora puede subir o bajar según cuántas esquinas hubo en los últimos 100 partidos de la liga. Cuánto
  pesa se ajusta por liga con temporadas hasta 2022-23 (0 = no corrige).
- En Europa, con la corrección: 56 de 121 activos (antes 53). La pusieron Championship, Bundesliga, Eredivisie y
  Primeira Liga. Las tablas de arriba son de ANTES de la corrección.
- Verificado en la compu del usuario: 61 de 121 activos. **Liga MX casi no mejora** (sigue solo equipo 2.5). En
  2026, más de 9.5 totales: dijo 55.7% y pasó 64.7% (antes dijo 53.8%). En el examen queda igual.
  Como se diseñó después de ver ese examen, el examen ya no es del todo ciego para este cambio.
- Sospecha sin probar: en Liga MX el historial viene de ESPN y 2026 de open-matchday; podrían contar las esquinas
  distinto. No explica todo: con datos de ESPN también se quedaba corto, aunque menos.
- La página avisa sola si en los últimos 100 partidos hubo 0.5 esquinas o más de diferencia con lo esperado, y
  en esa liga no da veredicto favorable de esquinas.

## Qué datos entran
| Dato | Mejora en el examen (positivo = ayuda) | Entra |
|---|---|---|
| Qué tan favorito es el equipo | +0.0369 (0.0311 a 0.0425) | sí, es lo que más aporta |
| Tiros totales | +0.0045 (0.0031 a 0.0060) | sí |
| Descanso corto | +0.0003 (-0.0002 a 0.0007) | no |

No se probaron árbitro, alineaciones, bajas, técnico, altitud ni liguilla: no hay datos guardados para medirlos.

## Límites
- No hay momios viejos de esquinas: no se sabe si le gana a las casas.
- No se guardan líneas de esquinas (ESPN no las da). Eso limita S9.
- El tiempo extra de liguillas o finales puede venir sumado en algunas estadísticas.
- No probado en Windows.
