# Soccer S4: resultado, mitades y tarjetas

## Cómo se hizo
- Ganador a 3 vías, doble oportunidad, empate no apuesta, hándicap y ambos anotan salen de la misma tabla de
  marcadores del modelo de goles. No se ajustó nada nuevo para ellos.
- Mitades: el modelo de goles aprende cada mitad por separado, solo con marcador al descanso.
- Tarjetas: modelo de conteo como el de esquinas. Cada amarilla y cada roja cuentan 1.
- Ajuste con temporadas hasta 2022-23; examen 2023-24 a 2025-26. Activo = le gana a TODAS las comparaciones
  (promedio de liga, del equipo y, en resultado y mitades, Elo) con todo el intervalo de 90%.

## Resultado (con el historial que se pudo bajar aquí)
| Grupo | Activos | Examinados |
|---|---|---|
| Resultado del partido | 22 | 55 |
| 1ª y 2ª mitad | 0 | 220 |
| Tarjetas | 23 | 81 |

- Mitades: contra liga y equipo varias parecían ganar; al agregar el Elo (la comparación más fuerte) no quedó
  ninguna. Por eso todo lo de mitades sale apagado.
- Tarjetas: solo hay datos en las 9 ligas europeas. Liga MX y Argentina no tienen historia suficiente.
- En partidos nuevos de 2026: de los 22 activos de resultado, 9 siguen ganando a todas las comparaciones; de los
  23 de tarjetas, 17. Son pocos partidos, pero la ventaja de resultado es frágil.
- Son muchos mercados a la vez: alguno puede estar activo por suerte.
- El detalle por liga queda en datos\soccer_examen_mercados.txt.

## Lo que no hay
- Champions League: no hay datos para comparar ligas de forma honesta, así que no se hizo.
- Momios de estos mercados: no se sabe si algo de esto le gana a las casas. Todo es práctica.
- Árbitro (tarjetas), líneas de cuarto (hándicap asiático .25/.75).
- Hándicap: solo se examinó ±1 y ±1.5 (±0.5 es 3 vías o doble oportunidad). Otros salen apagados.
