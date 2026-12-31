"""Se corre una sola vez (Ordenar.cmd): borra lo que ya no se usa o se movió a mantenimiento."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MOVIDOS = ['Cargar_NFL', 'Cargar_NHL', 'Cargar_SOCCER', 'Cargar_historial', 'Calibrar_picks', 'Calibrar_cuartos', 'Modelo_NFL', 'Modelo_NHL', 'Modelo_SOCCER', 'Lineas_NFL', 'Ver_NFL', 'Probar_argumentos', 'Probar_parlays', 'Programar_tarea', 'Pausar_tarea']
BORRAR = ['Cargar_NFL.cmd', 'Cargar_NHL.cmd', 'Cargar_SOCCER.cmd', 'Cargar_historial.cmd', 'Calibrar_picks.cmd', 'Calibrar_cuartos.cmd', 'Modelo_NFL.cmd', 'Modelo_NHL.cmd', 'Modelo_SOCCER.cmd', 'Lineas_NFL.cmd', 'Ver_NFL.cmd', 'Probar_argumentos.cmd', 'Probar_parlays.cmd', 'Programar_tarea.cmd', 'Pausar_tarea.cmd', 'Muestras.cmd', 'herramientas/muestras.py', 'Calibrar_estrellas.cmd', 'herramientas/calibrar_estrellas.py', 'Probar_minutos.cmd', 'herramientas/probar_minutos.py', 'Probar_picks_minutos.cmd', 'herramientas/probar_picks_minutos.py', 'Probar_ligados.cmd', 'herramientas/probar_ligados.py', 'tests/test_minutos.py', 'tests/test_ligados.py', 'AGENTS.md', 'ARQUITECTURA.md', 'EXPANSION.md', 'INFORME.md', 'LEEME_PRIMERO.txt', 'PARA_OTRA_IA.md', 'PLAN.md', 'PLAN_MEJORAS.md', 'PLAN_NHL.md', 'PLAN_RECOMENDACIONES.md', 'PLAN_SOCCER.md', 'REGLAS_HEREDADAS.md', 'sports/EXPANSION.md', 'sports/INFORME.md', 'sports/LEEME_PRIMERO.txt', 'sports/MANUAL.md', 'sports/PROGRESO.md', 'sports/Probar.cmd', 'sports/actualizar.py', 'sports/nfl/PROMPT.md', 'sports/nfl/PLAN_PICKS.md', 'sports/nfl/INVESTIGACION.md', 'sports/nba/README.md', 'sports/nhl/INFORME_MODELO.md', 'sports/nhl/INFORME_JUGADORES.md', 'sports/soccer/INFORME_ESQUINAS.md', 'sports/soccer/INFORME_JUGADORES.md', 'sports/soccer/INFORME_MERCADOS.md', 'sports/soccer/INFORME_MODELO.md', 'sports/soccer/INFORME_PROBABILIDADES_JUGADORES.md']


def main(raiz=RAIZ):
    faltan = [n for n in MOVIDOS if not (raiz / "mantenimiento" / (n + ".cmd")).exists()]
    if faltan:
        print("No borré nada: primero copia todos los archivos del zip (falta la carpeta mantenimiento).")
        return 1
    n = 0
    for ruta in BORRAR:
        archivo = raiz / ruta
        if archivo.is_file():
            archivo.unlink()
            n += 1
    print("Listo: %d archivos borrados. Ahora corre Probar.cmd y luego Actualizar.cmd." % n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
