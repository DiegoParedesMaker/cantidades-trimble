"""Qué es cada espacio y qué se advierte en él por norma (N) o por buena práctica (P). Todo es advertencia para que el diseñador la confirme."""
import re, unicodedata

DISC = [("EST", "ESTRUCTURA"), ("BIO", "BIOCLIMÁTICA"), ("ELE", "ELÉCTRICOS"), ("TEL", "TELECOMUNICACIONES"), ("HID", "HIDROSANITARIOS"),
        ("RCI", "RED CONTRA INCENDIO"), ("SDI", "RED DETECCIÓN"), ("GAS", "RED GAS")]

# sigla: (norma, qué se tomó de ella, cómo se verificó)
NFPA = "Leídas en NFPA LiNK el 30-dic-2026 solo las secciones indicadas"
LEIDA, CITADA, RESUMEN = "Texto de la norma leído el 30-dic-2026", "Citada por conocimiento general: falta cotejar el numeral con la norma vigente", "Valores tomados de una transcripción publicada, no del texto oficial: cotejar antes de diseñar"
NORMAS = {
 "RETIE": ("RETIE Libro 3, Resolución 40117 de 2024, modificada por la 40284 de 2026", "3.4 espacios de trabajo; 3.17.4 bóvedas; 3.17.7 carga de vehículos; 3.23.2.1 subestaciones interiores; 3.28.1 vivienda; 3.28.3.3 alta concentración; 3.28.4.2 ascensores; 3.28.4.6 piscinas; 3.28.4.7 bombas contra incendio", LEIDA),
 "NTC 2050": ("NTC 2050, segunda actualización", "210.8 (GFCI), 210.52 (salidas en vivienda) y 210.70 (alumbrado) leídos. 110.26 y artículos de equipos, citados por conocimiento general", "Secciones 210.8, 210.52 y 210.70 leídas el 30-dic-2026; el resto falta cotejarlo"),
 "RETILAP": ("RETILAP Libro 3, tabla 3.2.2.6 a", "Iluminancia media mantenida por recinto", RESUMEN),
 "RA8-014": ("EPM RA8-014, locales de subestación tipo interior", "100 lux, emergencia de 60 min, drenaje, foso, puerta, ventilación, ductos ajenos, extintor", LEIDA),
 "CTS 500": ("Enel CTS 500, local para centros de transformación", "100 lux, acceso de 2,00 m, puerta antipánico hacia afuera, 20 cm²/kVA, sin tuberías ajenas, fuego 3 h con aceite", LEIDA),
 "RITEL": ("RITEL, Resolución CRC 7930 de 2025", "Medidas de salones y gabinetes, puerta, piso, ventilación. Rige para proyectos sin licencia radicada ni preventa al 1 de julio de 2026", LEIDA),
 "NSR-10 J": ("NSR-10, título J, con los Decretos 092 de 2011 y 340 de 2012", "J.2.3 a J.2.5: acceso, propagación y división; J.3.3 y J.3.4: resistencia al fuego; J.4.2: detección; J.4.3: rociadores, tomas fijas, hidrantes y extintores", LEIDA),
 "NSR-10 K": ("NSR-10, título K, con los Decretos 092 de 2011 y 340 de 2012", "K.3.3 a K.3.8: ocupación, salidas, recorridos y escaleras; K.3.9: 10 lux al piso, 100 lux en escalones y emergencia de 1,5 h; K.3.8.2: puertas de 0,80 m libres", LEIDA),
 "NSR-10 B": ("NSR-10, título B", "Cargas vivas según el uso", CITADA),
 "NTC 1500": ("NTC 1500, código colombiano de fontanería, segunda actualización (2004)", "5.11 desagües de piso; 6.6 tanques; 8.10 eyectores; 9.13 condensados; 11.1 sifones; 11.8 a 11.13 trampas", "Leída la versión de 2004. La de 2023 está escaneada y sin texto: cotejar numerales con ella"),
 "NTC 1500-V": ("NTC 1500, práctica general", "Válvulas de corte, puntos previstos y pendientes", CITADA),
 "A. 056": ("Envigado, Acuerdo 056 (lista de chequeo del cuarto de residuos)", "Puerta de 2,00 m por 1,80 m, rampa, señalización. Rige en Envigado; en otros municipios es referencia", LEIDA),
 "D. 1077": ("Decreto 1077 de 2015, artículo 2.3.2.2.2.2.19", "Almacenamiento de residuos: acabado lavable, ventilación, extintor, agua y drenaje", LEIDA),
 "Gas": ("Resolución 90902 de 2013, modificada por la 41385 de 2017", "Ventilación según NTC 3631; nada de circuito abierto en baños ni dormitorios; ducto de evacuación", LEIDA),
 "NTC 3631": ("NTC 3631, ventilación de recintos con gasodomésticos", "Aberturas permanentes o cálculo de ventilación", CITADA),
 "NTC 3833": ("NTC 3833, evacuación de productos de combustión", "Ducto del calentador", CITADA),
 "NTC 5183": ("NTC 5183, ventilación para calidad de aire", "Aire exterior o extracción según ocupación", CITADA),
 "NTC 6047": ("NTC 6047 y NTC 4145, accesibilidad", "Barras, giro, rampas y pasamanos", CITADA),
 "NFPA 101": ("NFPA 101, edición 2024", "Capítulos 7, 11.8, 12, 24, 28, 30, 36, 38, 40 y 42: complemento de la NSR-10 en evacuación", NFPA),
 "NFPA 13": ("NTC 2301 y NFPA 13, edición 2025", "Área por montante (4.4)", NFPA), "NFPA 14": ("NTC 1669 y NFPA 14, edición 2024", "Ubicación de tomas (9.5)", NFPA), "NFPA 20": ("NFPA 20, edición 2025", "Cuarto de bombas contra incendio (4.14)", NFPA),
 "NFPA 10": ("NTC 2885 y NFPA 10", "Extintores portátiles", CITADA), "NFPA 72": ("NFPA 72, edición 2025", "Separación de detectores de humo (17.7.4) y estaciones manuales (17.17.10)", NFPA),
}


def limpio(t):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().upper()).strip()

# Primera regla que coincide, gana.
TIPOS = [(t, re.compile(p)) for t, p in [
 ("balcon", r"BALCON"), ("bano_apto", r"^(APTO|APARTAMENTO|CASA|HAB).*\b(BANO|WC)"), ("apto", r"^(APTO|APARTAMENTO|APARTAESTUDIO|CASA \d|VIVIENDA)"),
 ("tanque", r"TANQUE"), ("bombas", r"BOMBA|HIDRONEUMAT|EQUIPO DE PRESION"), ("planta", r"PLANTA (ELECTRICA|DE EMERGENCIA)|GENERADOR"),
 ("subestacion", r"SUBESTACION|TRANSFORMADOR"), ("celdas", r"CELDAS"), ("tableros", r"TABLERO|MEDIDORES|CONTADORES|CUARTO ELECTRICO|CTO\.? ELECT"),
 ("telecom", r"\bSET[ISU]\b|SETS|TELECOM|\bRACK|\bCCTV|CUARTO TECNICO DE VOZ"), ("basuras", r"BASURA|RECICLA|RESIDUO|SHUT|ACOPIO"),
 ("sauna", r"SAUNA|TURCO"), ("jacuzzi", r"JACUZZI|PISCINA"), ("ducha", r"^DUCHA|VESTIER|VESTUARIO"), ("bano_pmr", r"BANO.*(PMR|M\.? ?R\b|MOVILIDAD|ACCESIBLE|DISCAP)"), ("bano", r"BANO|WC\b|SANITARIO|UNIDAD SANIT"),
 ("aseo", r"ASEO|LAVAESCOBA|LAVATRAPERO|POCETA"), ("lavanderia", r"LAVANDERIA|ZONA DE ROPAS|^ROPAS"), ("parqueadero", r"PARQUEA|CIRCULACION VEHIC|GARAJE|MOTOS|RAMPA"),
 ("escalera", r"^ESCALERA|PUNTO FIJO"), ("ascensor", r"^ASCENSOR|FOSO"), ("hall", r"HALL|CIRCULACION|PASILLO|CORREDOR|EVACUACION|VESTIBULO"),
 ("cocina", r"COCINA|COCINETA|CAFETIN|RESTAURANTE|COMIDAS"), ("bbq", r"BBQ|FIRE|ASADOR|PARRILLA"), ("gimnasio_ext", r"GIMNASIO EXT|PISTA|CANCHA|PICKLE|PICKE|DESCANSO|JUEGOS INFANTILES"), ("gimnasio", r"GIMNASIO|\bGYM"),
 ("no_transitable", r"NO TRANSITABLE|^CUBIERTA$|TERRAZA NO"), ("jardin", r"JARDIN|MATERA|ZONA VERDE|\bPET\b|MASCOTA"), ("terraza", r"TERRAZA|ASOLEA|PICNIC|MEDITACION|EXTERIOR|PLAZOLETA|COMUN PERSONAL"),
 ("deposito", r"DEPOSITO|BODEGA|CUARTO UTIL|MANTENIMIENTO|TALLER|BICICLET|ALMACEN|ARCHIVO"), ("frio", r"CUARTO FRIO|REFRIGERA"), ("muelle", r"MUELLE|ANDEN DE CARGA|DESCARGUE"), ("nave", r"\bNAVE|PRODUCCION|PROCESO|PLANTA INDUSTRIAL"),
 ("local", r"\bLOCAL\b|\bLOCALES\b|\bANCLAS?\b|SUPERMERCADO"), ("reunion", r"SALA (DE )?(TV|CINE|JUEGOS|JUNTAS|REUNION|MULTIPLE)|COWORK|SALON|LOUNGE|AUDITORIO|LUDOTECA"),
 ("oficina", r"OFICINA|ADMINISTRACION|ADMON|CONTROL|PORTERIA|RECEPCION|DOMICILIO|CORRESPONDENCIA"), ("lobby", r"LOBBY|ACCESO|ZAGUAN"),
 ("alcoba", r"ALCOBA|HABITACION|DORMITORIO"), ("estar", r"SALA|COMEDOR|ESTAR|ESTUDIO"), ("oficina", r"CUARTO"),
]]
def clasificar(nombre):
    n = limpio(nombre)
    return next((t for t, p in TIPOS if p.search(n)), "otro")

NOMBRE = dict(balcon="Balcón", bano_apto="Baño de vivienda", apto="Vivienda", tanque="Tanque", bombas="Cuarto de bombas", planta="Planta de emergencia", subestacion="Subestación", celdas="Celdas de media tensión", tableros="Tableros o medidores", telecom="Cuarto de telecomunicaciones",
 basuras="Residuos", sauna="Sauna o turco", jacuzzi="Jacuzzi o piscina", ducha="Ducha o vestier", bano_pmr="Baño accesible", bano="Baño común", aseo="Aseo", lavanderia="Lavandería", parqueadero="Parqueadero o circulación vehicular", escalera="Escalera", ascensor="Ascensor", hall="Circulación",
 cocina="Cocina", bbq="BBQ o fuego", gimnasio_ext="Deporte exterior", gimnasio="Gimnasio", no_transitable="Cubierta no transitable", jardin="Zona verde o mascotas", terraza="Terraza", deposito="Depósito o taller", frio="Cuarto frío", muelle="Muelle de carga", nave="Nave o proceso",
 local="Local comercial", reunion="Sala de reunión o estar común", oficina="Oficina o control", lobby="Lobby", alcoba="Alcoba", estar="Sala, comedor o estudio", otro="Por clasificar")

EMERG = ("N", "Iluminación de emergencia por 1,5 h y mínimo 10 lux al nivel del piso.", "NSR-10 K")
LUZ = "LUZ"      # se cambia por el nivel de cada tipo
LUX = dict(escalera=100, bano=200, bano_pmr=200, ducha=200, aseo=100, cocina=500, lobby=300, reunion=500, oficina=500, gimnasio=300, parqueadero=75, planta=200, bombas=200, tableros=200, subestacion=200, celdas=200, lavanderia=300, hall=100, deposito=200, muelle=200, local=300)
def luz(tipo): return ("P", "Salida de iluminación con su control. " + (f"Iluminancia media de referencia: {LUX[tipo]} lux." if tipo in LUX else "Nivel según la tabla del RETILAP vigente."), "RETILAP")
GFCI = "N", "Tomacorriente con protección GFCI (210.8).", "NTC 2050"
EXT = ("N", "Extintor portátil al alcance del recinto.", "NFPA 10")
SIF = ("P", "Desagüe de piso con sifón y pendiente hacia él (5.11 y 11.1).", "NTC 1500")
IP = ("P", "Aparatos y luminarias aptos para lugar húmedo o exterior.", "NTC 2050")

R = {   # tipo: {disciplina: [(clase, requisito, norma)]}
"apto": {
 "EST": [("N", "Carga viva de vivienda. Verificar además la del mezanine si lo hay.", "NSR-10 B")],
 "BIO": [("N", "Ventilación del recinto donde haya gasodomésticos.", "NTC 3631"), ("P", "Ventana operable en el espacio habitable.", "NTC 5183")],
 "ELE": [("N", "Hasta 50 m² y 7 kVA, mínimo tres circuitos de 20 A: cocina (puede incluir baño), plancha y lavadora, y alumbrado con tomas generales (3.28.1).", "RETIE"), ("N", "Los circuitos de cocina se dimensionan para al menos una estufa eléctrica, aunque se entregue a gas (3.28.1).", "RETIE"), ("N", "Tomas a máximo 1,80 m medidos sobre el muro; en mesón, a máximo 0,60 m y hasta 0,50 m por encima (210.52).", "NTC 2050"), ("N", "GFCI en mesón, lavadora, baño y a menos de 1,80 m de un lavaplatos (210.8).", "NTC 2050"), ("P", "Tablero con acceso libre, fuera del baño.", "NTC 2050")],
 "TEL": [("N", "Caja PAU de 300 x 300 x 60 mm y cajas por espacio habitable según la categoría de la vivienda.", "RITEL")],
 "HID": [("P", "Agua y desagüe para lavaplatos y lavadora, con válvula de corte general.", "NTC 1500")],
 "RCI": [("N", "La vivienda multifamiliar está exenta de rociadores (J.4.3.8.1, Decreto 340 de 2012). NFPA 101 sí los pide.", "NSR-10 J")],
 "SDI": [("N", "Al menos un detector con sirena en cada vivienda (J.4.2).", "NSR-10 J")],
 "GAS": [("N", "Si hay calentador: ducto de evacuación, y nunca de circuito abierto dentro de baño o dormitorio.", "Gas"), ("N", "Ventilación del recinto y ducto del calentador.", "NTC 3833")]},
"bano_apto": {
 "BIO": [("P", "Ventana o extracción mecánica con descarga al exterior.", "NTC 5183")],
 "ELE": [("N", "Salida de iluminación con interruptor de pared (210.70), fuera de la ducha y a más de 0,80 m de su puerta (3.28.1).", "RETIE"), ("N", "Tomacorriente GFCI a máximo 0,90 m del lavamanos (210.52 D y 210.8). Un baño social puede no llevarlo si los demás lo tienen (RETIE 3.28.1).", "NTC 2050"), ("N", "Por encima de 1500 msnm, circuito exclusivo para ducha eléctrica si no hay otro medio de calentar el agua (3.28.1).", "RETIE")],
 "HID": [("P", "Puntos de sanitario, lavamanos y ducha con sifón; desagüe de piso en la ducha; válvula de corte.", "NTC 1500")],
 "GAS": [("N", "Prohibido el calentador de circuito abierto dentro del baño.", "Gas")]},
"bano": {
 "BIO": [("P", "Ventana o extracción mecánica con descarga al exterior.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Todo tomacorriente del baño lleva GFCI (210.8 B).", "NTC 2050"), ("P", "Alimentación del extractor si no hay ventana.", "NTC 2050")],
 "HID": [("N", "Desagüe de piso si hay dos o más sanitarios, o sanitario con orinal (5.11.2.1). Cada aparato con su sifón (11.1).", "NTC 1500"), ("P", "Válvula de corte por baño.", "NTC 1500-V")]},
"ducha": {"BIO": [("P", "Extracción mecánica de vapor si no hay ventana.", "NTC 5183")], "ELE": [LUZ, IP, GFCI], "HID": [("P", "Agua fría y caliente, mezclador. En duchas comunes, piso antideslizante y pendiente mínima de 2 % en cunetas (5.11.5).", "NTC 1500")]},
"balcon": {"EST": [("N", "Carga viva de balcón y baranda resistente a empuje.", "NSR-10 B")], "ELE": [("P", "Salida de iluminación exterior; si hay tomacorriente, GFCI y tapa a la intemperie.", "NTC 2050")], "HID": [("P", "Pendiente y desagüe o gárgola.", "NTC 1500")]},
"cocina": {
 "BIO": [("N", "Ventilación del recinto donde haya estufa a gas.", "NTC 3631"), ("P", "Campana o extracción al exterior.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Tomacorrientes GFCI sobre el mesón.", "NTC 2050"), ("P", "Circuitos para nevera, microondas, estufa y campana.", "NTC 2050")],
 "HID": [("N", "En cocina comercial, desagüe de piso (5.11.2.2) y trampa de grasa accesible, fuera de donde se manipulan alimentos (11.13.7).", "NTC 1500"), ("P", "Agua y desagüe para lavaplatos; en cocina comunal, definir si requiere trampa de grasa.", "NTC 1500")],
 "RCI": [EXT], "SDI": [("P", "Detector térmico, no de humo, para evitar falsas alarmas.", "NFPA 72")], "GAS": [("N", "Si la estufa es a gas: punto con válvula y ventilación del recinto.", "NTC 3631")]},
"lavanderia": {
 "EST": [("P", "Carga y vibración de equipos.", "NSR-10 B")], "BIO": [("P", "Ducto de secadoras al exterior y reposición de aire.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Circuito de mínimo 20 A por equipo o según ficha; GFCI.", "NTC 2050"), ("P", "Potencia de secadoras según ficha del equipo.", "NTC 2050")],
 "HID": [("N", "Desagüe de piso en lavandería comunal (5.11.2.3) y rejilla que retenga motas, de máximo 6 mm (11.11).", "NTC 1500"), ("P", "Agua y desagüe por lavadora con sifón y ventilación.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detector térmico por la pelusa y el vapor.", "NFPA 72")], "GAS": [("N", "Si las secadoras son a gas: ventilación y evacuación de productos de combustión.", "NTC 3833")]},
"aseo": {"BIO": [("P", "Extracción o rejilla.", "NTC 5183")], "ELE": [LUZ], "HID": [("P", "Poceta con agua y desagüe con sifón.", "NTC 1500")]},
"basuras": {
 "BIO": [("N", "Ventilación con rejillas o ventanas, protegida contra insectos y roedores.", "D. 1077")],
 "EST": [("P", "Puerta de 2,00 m de ancho por 1,80 m de alto o más, y rampa si hay desnivel.", "A. 056")], "ELE": [LUZ, IP], "HID": [("N", "Suministro de agua cercano y drenaje.", "D. 1077"), SIF],
 "RCI": [("N", "Extintor y medio de control de incendio.", "D. 1077")], "SDI": [("P", "Detector térmico.", "NFPA 72")]},
"tanque": {
 "EST": [("P", "Estanqueidad, empuje de agua y suelo; dilatación con la placa.", "NSR-10 B")], "ELE": [("P", "Sensores de nivel; luminaria apta para lugar húmedo en el acceso.", "NTC 2050")],
 "HID": [("N", "Ventilación, rebose protegido a 15 cm sobre el nivel máximo, borde libre de 20 cm, sistema de limpieza y ventana de inspección (6.6.5 a 6.6.8).", "NTC 1500"), ("N", "Interior esmaltado y con media caña. No se admite enchape de baldosín (6.6.9).", "NTC 1500"), ("P", "Separar el agua potable de la reserva de incendio, o proteger ese volumen.", "NTC 1500-V")], "RCI": [("N", "Volumen de reserva según el cálculo de la red contra incendio.", "NFPA 20")]},
"bombas": {
 "EST": [("P", "Bases de equipos y vibración.", "NSR-10 B")], "BIO": [("N", "Ventilación; con bomba diésel, aire de combustión y salida de gases al exterior.", "NFPA 20")],
 "ELE": [LUZ, ("N", "Bomba contra incendio con alimentación propia o planta, conductores protegidos por 2 h y sin protección de falla a tierra (3.28.4.7).", "RETIE"), ("N", "Iluminación de emergencia y espacio de trabajo frente al controlador.", "NFPA 20"), ("P", "Tomacorriente de servicio GFCI.", "NTC 2050")],
 "HID": [("N", "Si no desagua por gravedad, pozo eyector con mínimo dos bombas (8.10.4).", "NTC 1500"), SIF], "RCI": [("N", "Muros de 2 h, o 1 h si todo el edificio lleva rociadores. Acceso desde el exterior o por corredor protegido, y sin usos ajenos (4.14).", "NFPA 20"), EXT], "SDI": [("N", "Supervisión de la bomba y sus válvulas en la central.", "NFPA 72")]},
"subestacion": {
 "RCI": [("P", "Extintor de CO2 o polvo químico, preferiblemente fuera del local y sobre la ruta de salida.", "NFPA 10")], "SDI": [("P", "Detector de humo o térmico, según el criterio del operador.", "NFPA 72")], "GAS": [("N", "No pueden pasar tuberías de gas.", "@OP")]},
"celdas": {},
"planta": {"EST": [("P", "Base con aislamiento de vibración.", "NSR-10 B")], "BIO": [("P", "Entrada y salida de aire de radiador, y salida de gases por encima de cubierta.", "NTC 5183")], "ELE": [LUZ, ("N", "Tomacorrientes para precalentador y cargador de batería en edificios de alta concentración (3.28.3.3). Muro que la separe de la subestación (3.23.2.1).", "RETIE"), ("P", "Transferencia y alumbrado con batería.", "NTC 2050")], "HID": [("P", "Contención de combustible, sin conexión directa al alcantarillado.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detector térmico.", "NFPA 72")]},
"tableros": {"ELE": [LUZ, ("N", "Frente a tableros: 0,90 m de fondo, 0,76 m de ancho y 2,00 m de alto libres (3.4). Puerta de 0,90 m; antipánico hacia afuera si pasa de 800 A.", "RETIE"), ("P", "Tomacorriente de servicio e iluminación de emergencia.", "NTC 2050")], "HID": [("N", "Sin tuberías de agua sobre los tableros.", "NTC 2050")], "RCI": [("P", "Extintor para fuego eléctrico.", "NFPA 10")], "SDI": [("P", "Detector de humo.", "NFPA 72")], "GAS": [("P", "Medidores de gas en recinto separado y ventilado.", "Gas")]},
"telecom": {
 "EST": [("N", "Piso en concreto pulido o similar, sin empozamiento de agua.", "RITEL")], "BIO": [("N", "Ventilación natural o mecánica.", "RITEL")],
 "ELE": [LUZ, ("P", "Tomacorrientes desde el tablero de servicios comunes, con circuito propio y puesta a tierra.", "RETIE")],
 "TEL": [("N", "SETI o SETS, ancho x fondo x alto: 1,00 x 0,50 x 2,00 m hasta 60 PAU; 1,50 x 0,50 de 61 a 90; 2,00 x 0,50 con más de 90. SETU: 1,50 x 1,00; 2,00 x 1,00 y 2,50 x 1,00 m.", "RITEL"), ("N", "Puerta metálica de 0,90 x 2,00 m hacia afuera, con persiana inferior.", "RITEL"), ("N", "A 2 m o más de transformadores y máquinas de ascensor.", "RITEL")],
 "HID": [("N", "Medio para evacuar agua y humedad. Sin tuberías de agua sobre equipos.", "RITEL")], "RCI": [("P", "Extintor para fuego eléctrico.", "NFPA 10")], "SDI": [("P", "Detector de humo.", "NFPA 72")]},
"parqueadero": {
 "EST": [("N", "Carga viva de garaje.", "NSR-10 B")], "BIO": [("P", "Ventilación natural suficiente, o extracción con control de CO si es cerrado.", "NTC 5183")],
 "ELE": [LUZ, EMERG, ("N", "Si hay carga de vehículos: circuito dedicado de mínimo 20 A y salida entre 0,45 y 1,20 m de altura (3.17.7).", "RETIE")], "HID": [("P", "Sifones o cárcamos, con trampa de grasa y arena donde se laven vehículos (11.10).", "NTC 1500")],
 "RCI": [("N", "Tomas fijas y mangueras si está enterrado bajo vivienda. Con más de 1000 m², división con muros cortafuego o rociadores (J.2.5.1).", "NSR-10 J"), EXT], "SDI": [("P", "Estación manual y notificación en salidas.", "NFPA 72")]},
"escalera": {
 "EST": [("N", "Huella desde 0,28 m, contrahuella de 0,10 a 0,18 m y ancho de 1,20 m con más de 50 personas (K.3.8.3).", "NSR-10 K"), ("N", "Carga viva de escalera.", "NSR-10 B")], "ELE": [("N", "100 lux en los escalones y emergencia por 1,5 h.", "NSR-10 K")], "HID": [("P", "Sin redes ajenas al servicio de la escalera.", "NSR-10 K")],
 "RCI": [("N", "Salida interior encerrada y con puerta cortafuego. Sin ductos ajenos adentro.", "NSR-10 K"), ("P", "Toma de 65 mm en el descanso de cada piso, entre 0,90 y 1,50 m de altura (9.5).", "NFPA 14")], "SDI": [("P", "Detector en la parte alta y señal de salida.", "NFPA 72")], "GAS": [("P", "Sin tubería ni medidores de gas.", "Gas")]},
"ascensor": {"EST": [("P", "Cargas de gancho, foso y sobrerrecorrido según el fabricante.", "NSR-10 B")], "ELE": [("N", "Alumbrado de cabina en circuito propio. En foso, interruptor al alcance de la puerta y toma de 20 A con GFCI. En cuarto de máquinas, toma doble de 20 A (3.28.4.2).", "RETIE"), ("N", "Los alimentadores generales van fuera del pozo (3.28.4.2).", "RETIE")], "HID": [("P", "Achique o drenaje del foso, sin conexión directa al desagüe.", "NTC 1500")], "SDI": [("P", "Detector en hall para el llamado de emergencia.", "NFPA 72")]},
"hall": {
 "ELE": [LUZ, EMERG, ("P", "Tomacorrientes para aseo.", "NTC 2050")], "TEL": [("N", "Gabinete de piso con tomacorriente doble de 15 A cuando la red lo requiera.", "RITEL")],
 "RCI": [("N", "Gabinetes y tomas fijas según el uso; en vivienda multifamiliar, en todos los pisos (J.4.3.8.2).", "NSR-10 J"), EXT], "SDI": [("N", "En vivienda, detección automática con más de 24 apartamentos o gran altura, con sensor cada 30 m de recorrido (J.4.2).", "NSR-10 J"), ("P", "Detectores cada 9,1 m como referencia (17.7.4) y estación manual a 1,5 m o menos de cada salida (17.17.10).", "NFPA 72")]},
"lobby": {"ELE": [LUZ, EMERG, ("P", "Tomacorrientes, control de acceso y puertas.", "NTC 2050")], "TEL": [("P", "Citofonía, control de acceso y cámaras.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Central o repetidor de alarma en el puesto atendido.", "NFPA 72")]},
"oficina": {"BIO": [("P", "Ventana operable o ventilación mecánica.", "NTC 5183")], "ELE": [LUZ, ("P", "Tomacorrientes por puesto de trabajo.", "NTC 2050")], "TEL": [("P", "Voz y datos por puesto. Caja PAU de la copropiedad, de preferencia en administración.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Detector de humo.", "NFPA 72")]},
"reunion": {"EST": [("N", "Carga viva de lugar de reunión.", "NSR-10 B")], "BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Tomacorrientes generales y de equipos audiovisuales.", "NTC 2050")], "TEL": [("P", "Datos y televisión.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Detector de humo y notificación audible y visible.", "NFPA 72")]},
"gimnasio": {"EST": [("N", "Carga viva de gimnasio, impacto y vibración sobre pisos vecinos.", "NSR-10 B")], "BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Circuitos para máquinas con motor.", "NTC 2050")], "TEL": [("P", "Datos y televisión.", "RITEL")], "HID": [("P", "Punto de agua para hidratación.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detector de humo y notificación.", "NFPA 72")]},
"jacuzzi": {"EST": [("P", "Carga del agua y del equipo; impermeabilización.", "NSR-10 B")], "BIO": [("P", "Control de humedad y renovación de aire.", "NTC 5183")], "ELE": [("N", "GFCI en tomas a menos de 3 m del jacuzzi o 6 m de la piscina, equipotencialidad y desconexión a la vista a más de 1,50 m del agua (3.28.4.6).", "RETIE"), IP], "HID": [("N", "El cuarto de equipos debe tener drenaje (3.28.4.6).", "RETIE"), ("P", "Llenado, recirculación y rejilla antiatrapamiento.", "NTC 1500-V"), SIF], "GAS": [("P", "Si el calentamiento es a gas: ventilación y ducto.", "NTC 3833")]},
"sauna": {"BIO": [("P", "Entrada y salida de aire.", "NTC 5183")], "ELE": [("P", "Circuito del calefactor, luminaria para alta temperatura y control fuera del recinto.", "NTC 2050")], "HID": [SIF], "RCI": [("P", "Consultar protección para alta temperatura.", "NFPA 13")], "SDI": [("P", "Sin detector de humo común; usar uno apto para la temperatura.", "NFPA 72")]},
"bbq": {"ELE": [LUZ, IP, GFCI], "HID": [("P", "Lavaplatos con sifón y trampa de grasa; pendiente y sifones de cubierta.", "NTC 1500")], "RCI": [EXT], "GAS": [("N", "Punto con válvula de corte accesible; ubicación exterior y ventilada.", "Gas")]},
"terraza": {"EST": [("N", "Carga viva de terraza y empuje en barandas.", "NSR-10 B")], "ELE": [LUZ, IP, GFCI], "HID": [("P", "Pendientes, sifones y rebose de emergencia.", "NTC 1500"), ("P", "Llave de manguera.", "NTC 1500")]},
"jardin": {"EST": [("P", "Peso del sustrato saturado.", "NSR-10 B")], "ELE": [("P", "Iluminación exterior.", "NTC 2050"), IP], "HID": [("P", "Riego y drenaje con filtro.", "NTC 1500")]},
"gimnasio_ext": {"EST": [("P", "Impacto y anclajes de equipos y mallas.", "NSR-10 B")], "ELE": [LUZ, IP], "HID": [("P", "Pendiente y sifones.", "NTC 1500")]},
"no_transitable": {"EST": [("N", "Carga viva de cubierta y de equipos.", "NSR-10 B")], "HID": [("P", "Pendientes, sifones y rebose de emergencia.", "NTC 1500")], "ELE": [("P", "Protección contra rayos según el estudio de riesgo.", "RETIE")]},
"deposito": {"BIO": [("P", "Rejilla o ventilación.", "NTC 5183")], "ELE": [LUZ, ("P", "Tomacorriente de servicio.", "NTC 2050")], "RCI": [EXT], "SDI": [("P", "Detector de humo.", "NFPA 72")]},
"muelle": {"EST": [("P", "Impacto de vehículos y defensas.", "NSR-10 B")], "ELE": [LUZ, IP, ("P", "Potencia para niveladora y puertas.", "NTC 2050")], "HID": [("P", "Cárcamo y pendiente.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detección y estación manual.", "NFPA 72")]},
"nave": {"EST": [("N", "Carga según proceso, estantería y montacargas.", "NSR-10 B")], "BIO": [("P", "Renovación de aire según el proceso.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Fuerza según lista de equipos.", "NTC 2050")], "HID": [("N", "Interceptor si el proceso bota grasa, arena, combustible o químicos (11.8).", "NTC 1500")], "RCI": [("N", "Protección según el riesgo de la carga almacenada.", "NFPA 13"), EXT], "SDI": [("P", "Detección según altura y proceso.", "NFPA 72")]},
"frio": {"ELE": [("P", "Luminaria para baja temperatura, resistencia de puerta y alarma de persona atrapada.", "NTC 2050")], "HID": [("N", "Desagüe indirecto, con sifón y ventilación (5.11.3 y 9.13).", "NTC 1500")], "RCI": [("P", "Rociador seco o anticongelante.", "NFPA 13")]},
"local": {"BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [EMERG, ("P", "Acometida y medidor por local.", "RETIE")], "TEL": [("N", "Caja PAU por local.", "RITEL")], "HID": [("P", "Punto de agua y desagüe en previsión.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detección conectada a la central.", "NFPA 72")], "GAS": [("P", "Previsión si hay comidas.", "Gas")]},
"alcoba": {"BIO": [("P", "Ventana operable.", "NTC 5183")], "ELE": [("N", "Iluminación y tomacorrientes; en alcobas de 9 m² o menos bastan dos dobles en paredes opuestas (3.28.1).", "RETIE")], "TEL": [("N", "Caja por espacio habitable según la categoría de la vivienda.", "RITEL")], "GAS": [("N", "Prohibido el gasodoméstico de circuito abierto.", "Gas")]},
"estar": {"BIO": [("P", "Ventana operable.", "NTC 5183")], "ELE": [("N", "Iluminación y tomacorrientes generales.", "RETIE")], "TEL": [("N", "Cajas por espacio habitable según la categoría de la vivienda.", "RITEL")]},
"otro": {"ELE": [LUZ]},
}
R["bano_pmr"] = {**R["bano"], "EST": [("P", "Muro capaz de recibir las barras de apoyo.", "NTC 6047")], "SDI": [("P", "Timbre de auxilio.", "NTC 6047")]}

OPERADOR = {   # lo que cambia con el operador de red
 "EPM": ("RA8-014", {"EST": [("N", "Muros, piso y techo con resistencia de 3 h si el transformador es en aceite. Foso para el 100 % del aceite, con reja y 10 cm de triturado.")],
   "BIO": [("N", "Ventilación natural de mínimo 1936 mm² por kVA, con rejas cortafuego en bóveda de aceite.")],
   "ELE": [("N", "100 lux en el espacio de trabajo, control junto a la puerta y emergencia con batería por 60 min en media tensión."), ("P", "Tomacorriente de servicio. La RA8-014 leída no lo exige; confirmar.")],
   "HID": [("N", "Drenaje para evacuar aceite o agua si el transformador es en aceite, con pendiente del piso hacia él. Ningún otro ducto ajeno puede entrar.")],
   "RCI": [("N", "Extintor de CO2 o polvo de mínimo 15 lb en media tensión, a máximo 10 m.")]}),
 "Enel": ("CTS 500", {"EST": [("N", "Muros, piso y techo con resistencia de 3 h si el transformador es en aceite; foso y brocal según CTS 513.")],
   "BIO": [("N", "Ventilación de mínimo 20 cm² por kVA, mitad abajo y mitad arriba en paredes opuestas.")],
   "ELE": [("N", "100 lux sobre el piso, con interruptor junto a la puerta."), ("P", "Tomacorriente de servicio e iluminación de emergencia. La CTS 500 leída no los menciona; confirmar.")],
   "HID": [("N", "No pueden pasar tuberías de agua ni de alcantarillado. Si se quiere un desagüe para el foso, consultarlo antes con el operador.")],
   "RCI": [("N", "Se admiten solo las tuberías del sistema de extinción de incendios.")]}),
 "Otro": ("RETIE", {"EST": [("N", "Con aceite mineral, bóveda de 3 h sin importar la potencia; 1 h con líquido de alto punto de combustión (3.17.4). Muro que la separe de parqueaderos y de la planta eléctrica.")],
   "BIO": [("N", "Ventilación al exterior con rejillas, lejos de puertas y ventanas, y cierre automático si es bóveda (3.23.2.1 y 3.17.4).")],
   "ELE": [("N", "Acceso fácil desde el exterior por zona común; puerta de mínimo 0,90 m, hacia afuera y antipánico; frente de trabajo de 0,92 m o más en media tensión (3.4 y 3.23.2.1).")],
   "HID": [("N", "En sótanos o recintos inundables, drenaje o bombeo (3.23.2.1 g). Sin medidores ni redes de agua, gas o combustible dentro del local (3.23.2.1 i)."), ("P", "Este prestador puede pedir más: solicitar su norma de subestaciones antes de cerrar muros.")]}),
}
# Prestadores: el nombre se escribe libre o sale del registro oficial (RUPS). Solo dos tienen aquí su norma leída.
REGLA = [("EPM", re.compile(r"\bEPM\b|EMPRESAS PUBLICAS DE MEDELLIN")), ("Enel", re.compile(r"\bENEL\b|\bCODENSA\b"))]
def regla(prestador): return next((k for k, p in REGLA if p.search(limpio(prestador))), "Otro")
SERVICIOS = [("energia", "Energía eléctrica", "Punto de conexión, nivel de tensión, tipo de medida y norma de subestaciones y acometidas"), ("gas", "Gas combustible", "Factibilidad, presión de entrega, ubicación de regulación y centro de medición"),
 ("acueducto", "Acueducto", "Disponibilidad inmediata, presión, diámetro de acometida y norma de cajas o gabinetes de medidores"), ("alcantarillado", "Alcantarillado", "Punto y cota de descarga, separación de aguas lluvias y retención exigida"), ("aseo", "Aseo", "Frecuencia de recolección, acceso del vehículo y presentación de residuos")]

def tecnica(tipo, operador="Otro"):
    """{disciplina: [(clase, requisito, norma)]} del espacio."""
    base = {d: list(v) for d, v in R.get(tipo, R["otro"]).items()}
    if tipo in ("subestacion", "celdas"):
        sigla, extra = OPERADOR[regla(operador)]
        for d, v in extra.items(): base[d] = [(c, t, sigla) for c, t in v] + base.get(d, [])
        base = {d: [(c, t, sigla if n == "@OP" else n) for c, t, n in v] for d, v in base.items()}
        if tipo == "celdas": base.pop("EST", None)
    return {d: [luz(tipo) if x == LUZ else x for x in v] for d, v in base.items()}

# Qué columnas de arquitectura se esperan en cada tipo de espacio. Si faltan, se advierte.
SECOS = {"piso", "muro", "zocalo", "cielo", "electricos", "puertas"}
MOJADOS = SECOS | {"sanitarios", "enchape"}
ESPERA = {**{t: SECOS for t in "alcoba estar oficina reunion lobby hall gimnasio local".split()}, **{t: MOJADOS for t in "bano bano_pmr bano_apto ducha cocina lavanderia aseo apto".split()},
 "basuras": MOJADOS, "jacuzzi": MOJADOS, "sauna": SECOS, "balcon": {"piso", "muro", "zocalo", "cielo", "pasamanos"}, "terraza": {"piso", "muro", "zocalo", "pasamanos"}, "escalera": {"piso", "muro", "zocalo", "cielo", "pasamanos"},
 **{t: {"piso", "muro", "cielo", "metalica", "electricos"} for t in "subestacion celdas tableros telecom bombas planta deposito muelle nave frio".split()},
 "tanque": {"piso", "muro", "cielo"}, "parqueadero": {"piso", "muro", "cielo"}}
# Qué se entrega dentro de la unidad privada. Lo que no se ofrece no se reclama como faltante.
PRIVADOS = {"apto", "bano_apto", "balcon", "alcoba", "estar"}
ENTREGA = {"terminado": ("Terminada", None), "gris": ("Obra gris", {"apto": {"puertas"}, "bano_apto": {"sanitarios", "piso", "enchape"}, "balcon": {"pasamanos"}}),
 "vis": ("Habitable mínima (VIS)", {"apto": {"puertas", "sanitarios"}, "bano_apto": {"piso", "enchape", "sanitarios", "puertas"}, "balcon": {"pasamanos"}})}
def espera(tipo, entrega="terminado", sin=()):
    """entrega: clave de ENTREGA; sin: grupos que el proyecto no ofrece (maderas, mobiliario...)."""
    v = ESPERA.get(tipo, {"piso", "muro"}); minimo = ENTREGA.get(entrega, ENTREGA["terminado"])[1]
    if minimo is not None and tipo in PRIVADOS: v = minimo.get(tipo, set())
    return v - set(sin)
