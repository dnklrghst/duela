"""Un nombre por club. Cada renglón: nombre oficial aquí | como lo escriben las otras fuentes.

Se comparan sin acentos, mayúsculas ni puntuación. Un nombre que no esté aquí se deja como llegó y el programa
lo dice en pantalla ("sin emparejar"): nunca se empareja adivinando.
Los nombres de ESPN no se han podido comprobar (bloqueada donde se programó).
"""
import re
import unicodedata

TABLA = {
    "MEX": """
América|Club America|CF América
Atlante
Atlas|Atlas Guadalajara
Atlético de San Luis|Atl. San Luis|Atlético San Luis
Cruz Azul
FC Juárez|Juarez
Guadalajara|Guadalajara Chivas|Deportivo Guadalajara|Chivas
León|Club Leon
Mazatlán FC|Mazatlan
Monterrey|CF Monterrey
Necaxa|Club Necaxa
Pachuca|CF Pachuca
Puebla|Puebla FC
Pumas UNAM|U.N.A.M.- Pumas
Querétaro|Gallos Blancos|Querétaro FC
Santos|Santos Laguna
Tigres UANL|U.A.N.L.- Tigres|UANL Tigres|Tigres
Tijuana|Club Tijuana
Toluca|Deportivo Toluca
Chiapas
Dorados de Sinaloa
Leones Negros
Lobos BUAP
Monarcas|Club Atlético Morelia
Veracruz
""",
    "ARG": """
Aldosivi
Argentinos Juniors|Argentinos Jrs
Arsenal Sarandí|Arsenal Sarandi
Atlético Tucumán|Atl. Tucuman
Banfield
Barracas Central
Belgrano (Córdoba)|Belgrano|Belgrano de Córdoba
Boca Juniors
Central Córdoba (Santiago del Estero)|Central Cordoba|Central Córdoba SdE|Central Córdoba (SdE)
Colón|Colon Santa Fe
Defensa y Justicia
Deportivo Riestra|Dep. Riestra
Estudiantes de La Plata|Estudiantes L.P.|Estudiantes
Estudiantes de Río Cuarto|Estudiantes Rio Cuarto
Gimnasia (Mendoza)|Gimnasia y Esgrima (Mendoza)
Gimnasia La Plata|Gimnasia L.P.|Gimnasia de La Plata
Godoy Cruz|Godoy Cruz Antonio Tomba
Huracán
Independiente
Independiente Rivadavia|Ind. Rivadavia
Instituto (Córdoba)|Instituto|Instituto de Córdoba
Lanús
Newell's Old Boys|Newells Old Boys
Platense
Racing Club
River Plate
Rosario Central
San Lorenzo
San Martín de San Juan|San Martin S.J.|San Martín (San Juan)
Sarmiento (Junín)|Sarmiento Junin|Sarmiento de Junín|Sarmiento
Talleres (Córdoba)|Talleres Cordoba|Talleres de Córdoba|Talleres
Tigre
Unión (Santa Fe)|Union de Santa Fe|Unión
Vélez Sarsfield
All Boys
Atl. Rafaela
Chacarita Juniors
Crucero del Norte
Nueva Chicago
Olimpo Bahia Blanca
Patronato
Quilmes
San Martin T.
Temperley
""",
    "ENG": """
Arsenal|Arsenal FC
Aston Villa|Aston Villa FC
Birmingham City|Birmingham|Birmingham City FC
Blackburn Rovers|Blackburn|Blackburn Rovers FC
Bolton Wanderers|Bolton|Bolton Wanderers FC
Bournemouth|AFC Bournemouth
Brentford|Brentford FC
Brighton|Brighton & Hove Albion FC|Brighton & Hove Albion
Bristol City|Bristol City FC
Burnley|Burnley FC
Cardiff City|Cardiff|Cardiff City FC
Charlton Athletic|Charlton|Charlton Athletic FC
Chelsea|Chelsea FC
Coventry|Coventry City FC|Coventry City
Crystal Palace|Crystal Palace FC
Derby County|Derby|Derby County FC
Everton|Everton FC
Fulham|Fulham FC
Huddersfield|Huddersfield Town
Hull|Hull City AFC|Hull City
Ipswich|Ipswich Town FC|Ipswich Town
Leeds|Leeds United FC|Leeds United
Leicester|Leicester City FC|Leicester City
Lincoln City|Lincoln|Lincoln City FC
Liverpool|Liverpool FC
Luton|Luton Town FC|Luton Town
Man City|Manchester City FC|Manchester City
Man Utd|Man United|Manchester United FC|Manchester United
Middlesbrough|Middlesbrough FC
Millwall|Millwall FC
Newcastle|Newcastle United FC|Newcastle United
Norwich City|Norwich|Norwich City FC
Nott'm Forest|Nottm Forest|Nottingham Forest FC|Nottingham Forest
Oxford United|Oxford|Oxford United FC
Plymouth Argyle|Plymouth|Plymouth Argyle FC
Portsmouth|Portsmouth FC
Preston North End|Preston|Preston North End FC
Queens Park Rangers|QPR|Queens Park Rangers FC
Rotherham|Rotherham United
Sheffield United|Sheffield United FC
Sheffield Wednesday|Sheffield Weds|Sheffield Wednesday FC
Southampton|Southampton FC
Spurs|Tottenham|Tottenham Hotspur FC|Tottenham Hotspur
Stoke City|Stoke|Stoke City FC
Sunderland|Sunderland AFC
Swansea City|Swansea|Swansea City AFC
Watford|Watford FC
West Bromwich Albion|West Brom|West Bromwich Albion FC
West Ham United|West Ham|West Ham United FC
Wolverhampton Wanderers|Wolves|Wolverhampton Wanderers FC
Wrexham|Wrexham AFC
Barnsley
Blackpool
Bradford
Burton
Colchester
Crewe
Doncaster
Gillingham
Grimsby
Milton Keynes Dons
Peterboro
Reading
Scunthorpe
Southend
Stockport
Tranmere
Walsall
Wigan
Wimbledon
Wycombe
Yeovil
""",
    "ESP": """
Athletic Club|Ath Bilbao
Atlético de Madrid|Ath Madrid|Club Atlético de Madrid|Atlético Madrid
CA Osasuna|Osasuna
Celta|RC Celta de Vigo|Celta Vigo
Deportivo Alavés|Alaves
Elche CF|Elche
FC Barcelona|Barcelona
Getafe CF|Getafe
Girona|Girona FC
Las Palmas|UD Las Palmas
Leganés|CD Leganés
Levante UD|Levante
Mallorca|RCD Mallorca
Málaga CF|Malaga
R. Racing Club|Santander|Real Racing Club de Santander|Racing Santander
RC Deportivo|La Coruna|RC Deportivo La Coruña|Deportivo La Coruña|Deportivo
RCD Espanyol de Barcelona|Espanol|Espanyol
Rayo Vallecano|Vallecano|Rayo Vallecano de Madrid
Real Betis|Betis|Real Betis Balompié
Real Madrid|Real Madrid CF
Real Oviedo|Oviedo
Real Sociedad|Sociedad|Real Sociedad de Fútbol
Real Valladolid|Valladolid|Real Valladolid CF
Sevilla FC|Sevilla
Valencia CF|Valencia
Villarreal CF|Villarreal
Albacete
Almeria
Cadiz
Cordoba
Eibar
Granada
Hercules
Huesca
Murcia
Numancia
Recreativo
Sp Gijon
Tenerife
Xerez
Zaragoza
""",
    "ITA": """
Atalanta|Atalanta BC
Bologna|Bologna FC 1909
Cagliari|Cagliari Calcio
Como|Como 1907
Cremonese|US Cremonese
Empoli|Empoli FC
Fiorentina|ACF Fiorentina
Frosinone|Frosinone Calcio
Genoa|Genoa CFC
Internazionale|Inter|FC Internazionale Milano|Inter Milan
Juventus|Juventus FC
Lazio|SS Lazio
Lecce|US Lecce
Milan|AC Milan
Monza|AC Monza
Napoli|SSC Napoli
Parma|Parma Calcio 1913
Pisa|AC Pisa 1909
Roma|AS Roma
Salernitana
Sassuolo|US Sassuolo Calcio
Torino|Torino FC
Udinese|Udinese Calcio
Venezia|Venezia FC
Verona|Hellas Verona FC|Hellas Verona
Ancona
Ascoli
Bari
Benevento
Brescia
Carpi
Catania
Cesena
Chievo
Crotone
Livorno
Messina
Modena
Novara
Palermo
Perugia
Pescara
Piacenza
Reggina
Sampdoria
Siena
Spal
Spezia
Treviso
Vicenza
""",
    "GER": """
1. FC Köln|FC Koln|FC Cologne
1. FC Union Berlin|Union Berlin
1. FSV Mainz 05|Mainz
Bayer 04 Leverkusen|Leverkusen|Bayer Leverkusen
Borussia Dortmund|Dortmund
Borussia Mönchengladbach|M'gladbach|MGladbach
Eintracht Frankfurt|Ein Frankfurt
FC Augsburg|Augsburg
FC Bayern München|Bayern Munich
FC Heidenheim|Heidenheim|1. FC Heidenheim 1846
FC Schalke 04|Schalke 04
FC St. Pauli|St Pauli|FC St. Pauli 1910
Hamburger SV|Hamburg|Hamburg SV
Holstein Kiel
RB Leipzig
SC Freiburg|Freiburg
SC Paderborn 07|Paderborn
SV 07 Elversberg|Elversberg|SV Elversberg
SV Darmstadt 98|Darmstadt
SV Werder Bremen|Werder Bremen
TSG Hoffenheim|Hoffenheim|TSG 1899 Hoffenheim
VfB Stuttgart|Stuttgart
VfL Bochum|Bochum|VfL Bochum 1848
VfL Wolfsburg|Wolfsburg
Aachen
Bielefeld
Braunschweig
Cottbus
Duisburg
Fortuna Dusseldorf
Greuther Furth
Hannover
Hansa Rostock
Hertha
Ingolstadt
Kaiserslautern
Karlsruhe
Munich 1860
Nurnberg
Unterhaching
""",
    "FRA": """
AJ Auxerre|Auxerre
AS Monaco|Monaco|AS Monaco FC
AS Saint-Étienne|St Etienne|Saint-Etienne
Angers SCO|Angers
Clermont|Clermont Foot
ESTAC Troyes|Troyes|ES Troyes AC
FC Lorient|Lorient
FC Metz|Metz
FC Nantes|Nantes
Havre Athletic Club|Le Havre|Le Havre AC
LOSC Lille|Lille|Lille OSC
Le Mans FC|Le Mans
Montpellier HSC|Montpellier
OGC Nice|Nice
Olympique Lyonnais|Lyon
Olympique de Marseille|Marseille
Paris FC
Paris Saint-Germain|Paris SG|Paris Saint-Germain FC
RC Lens|Lens|Racing Club de Lens
RC Strasbourg Alsace|Strasbourg
Stade Brestois 29|Brest
Stade Rennais FC|Rennes|Stade Rennais FC 1901|Stade Rennais
Stade de Reims|Reims
Toulouse FC|Toulouse
Ajaccio
Ajaccio GFCO
Amiens
Arles
Bastia
Bordeaux
Boulogne
Caen
Dijon
Evian Thonon Gaillard
Grenoble
Guingamp
Istres
Nancy
Nimes
Sedan
Sochaux
Valenciennes
""",
    "NED": """
ADO Den Haag|Den Haag
AZ|AZ Alkmaar
Ajax|AFC Ajax|Ajax Amsterdam
Almere City|Almere City FC
Excelsior Rotterdam|Excelsior|SBV Excelsior
FC Groningen|Groningen
FC Twente|Twente|FC Twente '65
FC Utrecht|Utrecht
FC Volendam|Volendam
Feyenoord|Feyenoord Rotterdam
Fortuna Sittard|For Sittard
Go Ahead Eagles
Heracles|Heracles Almelo
N.E.C. Nijmegen|Nijmegen|NEC
NAC Breda
PEC Zwolle|Zwolle
PSV|PSV Eindhoven
RKC Waalwijk|Waalwijk
SC Cambuur|Cambuur|SC Cambuur-Leeuwarden
Sparta Rotterdam|Sparta
Telstar|Telstar 1963
Vitesse
Willem II|Willem II Tilburg
sc Heerenveen|Heerenveen
Den Bosch
Dordrecht
FC Emmen
Graafschap
Roda JC|Roda
Roosendaal
VVV Venlo
""",
    "POR": """
AVS
Académico|Academico Viseu|Académico de Viseu FC|Académico de Viseu
Boavista|Boavista FC
CD Nacional|Nacional
CD Tondela|Tondela
Casa Pia AC|Casa Pia
Chaves
Estoril Praia|Estoril|GD Estoril Praia|Estoril
Estrela Amadora|Estrela|CF Estrela da Amadora
FC Alverca|Alverca
FC Arouca|Arouca
FC Famalicão|Famalicao
FC Porto|Porto
Gil Vicente FC|Gil Vicente
Marítimo M.|Maritimo|CS Marítimo
Moreirense FC|Moreirense
Portimonense
Rio Ave FC|Rio Ave
SC Braga|Sp Braga|Sporting Clube de Braga|Braga
SC Farense|Farense
SL Benfica|Benfica|Sport Lisboa e Benfica
Santa Clara|CD Santa Clara
Sporting CP|Sp Lisbon|Sporting Clube de Portugal
Vitória SC|Guimaraes|Vitória Guimarães|Vitória de Guimaraes
Vizela
Academica
Aves
Beira Mar
Belenenses
Campomaiorense
Est Amadora
Feirense
Leiria
Leixoes
Naval
Olhanense
Pacos Ferreira
Penafiel
Salgueiros
Setubal
Trofense
Uniao Madeira
Varzim
""",
    "BEL": """
Anderlecht|RSC Anderlecht
Antwerp|Royal Antwerp FC
Beerschot VA|K Beerschot VA
Cercle Brugge KSV|Cercle Brugge
Club Brugge|Club Brugge KV
Dender|FCV Dender EH
Eupen
KAA Gent|Gent
KV Kortrijk|Kortrijk
KV Mechelen|Mechelen
KVC Westerlo|Westerlo
Lommel SK
OH Leuven|Oud-Heverlee Leuven
RAAL La Louvière
RWD Molenbeek
Racing Genk|Genk|KRC Genk
Royal Charleroi SC|Charleroi|Sporting Charleroi
Sint-Truidense|St Truiden|Sint-Truidense VV
Standard Liege|Standard
Union St.-Gilloise|St. Gilloise|Union Saint-Gilloise
Waasland-Beveren|Beveren
Zulte-Waregem|Waregem|SV Zulte Waregem
Aalst
Bergen
FC Brussels
Germinal
Harelbeke
Heusden Zolder
Lierse
Lokeren
Lommel
Louvieroise
Molenbeek
Mouscron
Mouscron-Peruwelz
Oostende
Roeselare
Seraing
Tubize
""",
}


def llano(nombre):
    t = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)


def _indice():
    salida = {}
    for pais, texto in TABLA.items():
        nombres = salida[pais] = {}
        for renglon in texto.strip().split("\n"):
            partes = [x.strip() for x in renglon.split("|")]
            for alias in partes:
                if nombres.setdefault(llano(alias), partes[0]) != partes[0]:
                    raise ValueError("alias repetido en %s: %s" % (pais, alias))
    return salida


INDICE = _indice()


def canonico(pais, nombre):
    """(nombre único, True) si el club está en la tabla; (nombre tal cual, False) si no."""
    encontrado = INDICE.get(pais, {}).get(llano(nombre))
    return (encontrado, True) if encontrado else (str(nombre).strip(), False)
