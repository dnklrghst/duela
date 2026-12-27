"""Las 11 ligas del plan y cómo se llama cada una en cada fuente."""

# clave: (nombre, país, carpeta open-matchday, división en Matches.csv, archivo openfootball, clave ESPN)
LIGAS = {
    "MX": ("Liga MX", "MEX", "MEX_1_liga-mx", "MEX", "mx.1", "mex.1"),
    "ARG": ("Argentina", "ARG", "ARG_1_liga-profesional", "ARG", "ar.1", "arg.1"),
    "ENG1": ("Premier League", "ENG", "ENG_1_premier-league", "E0", "en.1", "eng.1"),
    "ENG2": ("Championship", "ENG", "ENG_2_championship", "E1", "en.2", "eng.2"),
    "ESP": ("LaLiga", "ESP", "ESP_1_la-liga", "SP1", "es.1", "esp.1"),
    "ITA": ("Serie A", "ITA", "ITA_1_serie-a", "I1", "it.1", "ita.1"),
    "GER": ("Bundesliga", "GER", "GER_1_bundesliga", "D1", "de.1", "ger.1"),
    "FRA": ("Ligue 1", "FRA", "FRA_1_ligue-1", "F1", "fr.1", "fra.1"),
    "NED": ("Eredivisie", "NED", "NED_1_eredivisie", "N1", "nl.1", "ned.1"),
    "POR": ("Primeira Liga", "POR", "POR_1_primeira-liga", "P1", "pt.1", "por.1"),
    "BEL": ("Pro League de Bélgica", "BEL", "BEL_1_pro-league", "B1", "be.1", "bel.1"),
}


def temporada(liga, fecha):
    """Año en que EMPIEZA la temporada. 'fecha' = 'AAAA-MM-DD'. Argentina juega por año natural."""
    anio, mes = int(fecha[:4]), int(fecha[5:7])
    if liga == "ARG":
        return anio
    corte = 9 if anio == 2020 else 7  # en 2020 la temporada 2019-20 terminó en agosto
    return anio if mes >= corte else anio - 1
