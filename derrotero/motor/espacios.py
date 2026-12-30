"""Qué es cada espacio y qué se advierte en él por norma (N) o por buena práctica (P). Todo es advertencia para que el diseñador la confirme."""
import re, unicodedata

DISC = [("EST", "ESTRUCTURA"), ("BIO", "BIOCLIMÁTICA"), ("ELE", "ELÉCTRICOS"), ("TEL", "TELECOMUNICACIONES"), ("HID", "HIDROSANITARIOS"),
        ("RCI", "RED CONTRA INCENDIO"), ("SDI", "RED DETECCIÓN"), ("GAS", "RED GAS")]

# sigla: (norma, qué se tomó de ella, cómo se verificó)
LEIDA, CITADA = "Texto o resumen oficial leído el 30-dic-2026", "Citada por conocimiento general: falta cotejar el numeral con la norma vigente"
NORMAS = {
 "RETIE": ("RETIE, Resolución 40117 de 2024, modificada por la 40284 de 2026", "Marco de la instalación eléctrica e instalaciones básicas de vivienda", "Resolución modificatoria leída el 30-dic-2026; el Libro 3 no se pudo abrir. Los requisitos por ambiente salen de un resumen técnico publicado"),
 "NTC 2050": ("NTC 2050, segunda actualización", "GFCI (210.8), salidas en vivienda (210.52 y 210.70), espacio de trabajo (110.26), jacuzzi (680)", CITADA),
 "RETILAP": ("RETILAP, Resolución 40150 de 2024, modificada por la 40286 de 2026", "Niveles de iluminancia por recinto: no se escriben valores porque las tablas no se pudieron leer", "Resolución modificatoria leída el 30-dic-2026; tablas sin leer"),
 "RA8-014": ("EPM RA8-014, locales de subestación tipo interior", "100 lux, emergencia de 60 min, drenaje, foso, puerta, ventilación, ductos ajenos, extintor", LEIDA),
 "CTS 500": ("Enel CTS 500, local para centros de transformación", "100 lux, acceso de 2,00 m, puerta antipánico hacia afuera, 20 cm²/kVA, sin tuberías ajenas, fuego 3 h con aceite", LEIDA),
 "RITEL": ("RITEL, Resolución CRC 7930 de 2025", "Medidas de salones y gabinetes, puerta, piso, ventilación. Rige para proyectos sin licencia radicada ni preventa al 1 de julio de 2026", LEIDA),
 "NSR-10 J": ("NSR-10, título J", "J.4.3.8: rociadores, tomas fijas y extintores en vivienda multifamiliar; J.4.2: detección", LEIDA),
 "NSR-10 K": ("NSR-10, título K", "K.3.9: 10 lux al piso, 100 lux en escalones y emergencia de 1,5 h; K.3.8.2: puertas de 0,80 m libres", LEIDA),
 "NSR-10 B": ("NSR-10, título B", "Cargas vivas según el uso", CITADA),
 "NTC 1500": ("NTC 1500, código colombiano de instalaciones hidráulicas y sanitarias", "Sifón, ventilación de desagües, desagüe de piso, válvulas de corte", CITADA),
 "D. 1077": ("Decreto 1077 de 2015, artículo 2.3.2.2.2.2.19", "Almacenamiento de residuos: acabado lavable, ventilación, extintor, agua y drenaje", LEIDA),
 "Gas": ("Resolución 90902 de 2013, modificada por la 41385 de 2017", "Ventilación según NTC 3631; nada de circuito abierto en baños ni dormitorios; ducto de evacuación", LEIDA),
 "NTC 3631": ("NTC 3631, ventilación de recintos con gasodomésticos", "Aberturas permanentes o cálculo de ventilación", CITADA),
 "NTC 3833": ("NTC 3833, evacuación de productos de combustión", "Ducto del calentador", CITADA),
 "NTC 5183": ("NTC 5183, ventilación para calidad de aire", "Aire exterior o extracción según ocupación", CITADA),
 "NTC 6047": ("NTC 6047 y NTC 4145, accesibilidad", "Barras, giro, rampas y pasamanos", CITADA),
 "NFPA 13": ("NTC 2301 y NFPA 13", "Rociadores", CITADA), "NFPA 14": ("NTC 1669 y NFPA 14", "Gabinetes y tomas fijas", CITADA), "NFPA 20": ("NFPA 20", "Cuarto de bombas contra incendio", CITADA),
 "NFPA 10": ("NTC 2885 y NFPA 10", "Extintores portátiles", CITADA), "NFPA 72": ("NFPA 72", "Detección, estaciones manuales y notificación", CITADA),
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
LUZ = ("P", "Salida de iluminación con su control. Nivel de iluminancia según la tabla del RETILAP vigente.", "RETILAP")
GFCI = "N", "Tomacorriente con protección GFCI.", "NTC 2050"
EXT = ("N", "Extintor portátil al alcance del recinto.", "NFPA 10")
SIF = ("P", "Desagüe de piso con sifón y pendiente hacia él.", "NTC 1500")
IP = ("P", "Aparatos y luminarias aptos para lugar húmedo o exterior.", "NTC 2050")
AGUA = ("P", "Llave de agua con válvula de corte.", "NTC 1500")

R = {   # tipo: {disciplina: [(clase, requisito, norma)]}
"apto": {
 "EST": [("N", "Carga viva de vivienda. Verificar además la del mezanine si lo hay.", "NSR-10 B")],
 "BIO": [("N", "Ventilación del recinto donde haya gasodomésticos.", "NTC 3631"), ("P", "Ventana operable en el espacio habitable.", "NTC 5183")],
 "ELE": [("N", "Iluminación y tomacorrientes generales; circuito de mínimo 20 A para cocina y otro para lavadora y plancha.", "RETIE"), ("N", "Los tomacorrientes de cocina deben admitir una estufa eléctrica.", "RETIE"), ("N", "GFCI en mesón de cocina, zona de lavadora y baño.", "NTC 2050"), ("P", "Tablero con acceso libre, fuera del baño.", "NTC 2050")],
 "TEL": [("N", "Caja PAU de 300 x 300 x 60 mm y cajas por espacio habitable según la categoría de la vivienda.", "RITEL")],
 "HID": [("P", "Agua y desagüe para lavaplatos y lavadora, con válvula de corte general.", "NTC 1500")],
 "RCI": [("N", "Rociadores en la vivienda: no aparecen exigidos por J.4.3.8.1, que habla de corredores y de parqueaderos. Confirmar con el diseñador.", "NSR-10 J")],
 "SDI": [("N", "Detección en cocina y zonas comunes cuando el edificio supera 7 pisos. Confirmar alcance en la vivienda.", "NSR-10 J")],
 "GAS": [("N", "Si hay calentador: ducto de evacuación, y nunca de circuito abierto dentro de baño o dormitorio.", "Gas"), ("N", "Ventilación del recinto y ducto del calentador.", "NTC 3833")]},
"bano_apto": {
 "BIO": [("P", "Ventana o extracción mecánica con descarga al exterior.", "NTC 5183")],
 "ELE": [("N", "Salida de iluminación, con interruptor fuera de la zona de ducha.", "RETIE"), ("N", "Tomacorriente GFCI junto al lavamanos.", "NTC 2050"), ("N", "Por encima de 1500 msnm, circuito exclusivo para ducha eléctrica si no hay otro medio de calentar el agua.", "RETIE")],
 "HID": [("P", "Puntos de sanitario, lavamanos y ducha con sifón; desagüe de piso en la ducha; válvula de corte.", "NTC 1500")],
 "GAS": [("N", "Prohibido el calentador de circuito abierto dentro del baño.", "Gas")]},
"bano": {
 "BIO": [("P", "Ventana o extracción mecánica con descarga al exterior.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Tomacorriente GFCI junto al lavamanos.", "NTC 2050"), ("P", "Alimentación del extractor si no hay ventana.", "NTC 2050")],
 "HID": [("P", "Puntos con sifón y ventilación de desagüe; válvula de corte por baño.", "NTC 1500"), SIF]},
"ducha": {"BIO": [("P", "Extracción mecánica de vapor si no hay ventana.", "NTC 5183")], "ELE": [LUZ, IP, GFCI], "HID": [("P", "Agua fría y caliente, mezclador y desagüe de piso con sifón.", "NTC 1500")]},
"balcon": {"EST": [("N", "Carga viva de balcón y baranda resistente a empuje.", "NSR-10 B")], "ELE": [("P", "Salida de iluminación exterior; si hay tomacorriente, GFCI y tapa a la intemperie.", "NTC 2050")], "HID": [("P", "Pendiente y desagüe o gárgola.", "NTC 1500")]},
"cocina": {
 "BIO": [("N", "Ventilación del recinto donde haya estufa a gas.", "NTC 3631"), ("P", "Campana o extracción al exterior.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Tomacorrientes GFCI sobre el mesón.", "NTC 2050"), ("P", "Circuitos para nevera, microondas, estufa y campana.", "NTC 2050")],
 "HID": [("P", "Agua y desagüe para lavaplatos. Trampa de grasa si el uso es comercial o comunal intensivo.", "NTC 1500")],
 "RCI": [EXT], "SDI": [("P", "Detector térmico, no de humo, para evitar falsas alarmas.", "NFPA 72")], "GAS": [("N", "Si la estufa es a gas: punto con válvula y ventilación del recinto.", "NTC 3631")]},
"lavanderia": {
 "EST": [("P", "Carga y vibración de equipos.", "NSR-10 B")], "BIO": [("P", "Ducto de secadoras al exterior y reposición de aire.", "NTC 5183")],
 "ELE": [LUZ, ("N", "Circuito de mínimo 20 A por equipo o según ficha; GFCI.", "NTC 2050"), ("P", "Potencia de secadoras según ficha del equipo.", "NTC 2050")],
 "HID": [("P", "Agua, desagüe por lavadora con sifón y ventilación.", "NTC 1500"), SIF], "RCI": [EXT], "SDI": [("P", "Detector térmico por la pelusa y el vapor.", "NFPA 72")], "GAS": [("N", "Si las secadoras son a gas: ventilación y evacuación de productos de combustión.", "NTC 3833")]},
"aseo": {"BIO": [("P", "Extracción o rejilla.", "NTC 5183")], "ELE": [LUZ], "HID": [("P", "Poceta con agua y desagüe con sifón.", "NTC 1500")]},
"basuras": {
 "BIO": [("N", "Ventilación con rejillas o ventanas, protegida contra insectos y roedores.", "D. 1077")],
 "ELE": [LUZ, IP], "HID": [("N", "Suministro de agua cercano y drenaje.", "D. 1077"), SIF],
 "RCI": [("N", "Extintor y medio de control de incendio.", "D. 1077")], "SDI": [("P", "Detector térmico.", "NFPA 72")]},
"tanque": {
 "EST": [("P", "Estanqueidad, empuje de agua y suelo; dilatación con la placa.", "NSR-10 B")], "ELE": [("P", "Sensores de nivel; luminaria apta para lugar húmedo en el acceso.", "NTC 2050")],
 "HID": [("P", "Rebose, ventilación, lavado, escotilla y escalera. Separar agua potable de la reserva de incendio, o proteger el volumen de reserva.", "NTC 1500")], "RCI": [("N", "Volumen de reserva según el cálculo de la red contra incendio.", "NFPA 20")]},
"bombas": {
 "EST": [("P", "Bases de equipos y vibración.", "NSR-10 B")], "BIO": [("N", "Ventilación; con bomba diésel, aire de combustión y salida de gases al exterior.", "NFPA 20")],
 "ELE": [LUZ, ("N", "Alimentación independiente y confiable para la bomba contra incendio.", "NFPA 20"), ("N", "Iluminación de emergencia y espacio de trabajo frente al controlador.", "NFPA 20"), ("P", "Tomacorriente de servicio GFCI.", "NTC 2050")],
 "HID": [("P", "Desagüe de piso o pozo eyector con bomba de respaldo.", "NTC 1500")], "RCI": [("N", "Recinto protegido contra fuego y con acceso directo para bomberos.", "NFPA 20"), EXT], "SDI": [("N", "Supervisión de la bomba y sus válvulas en la central.", "NFPA 72")]},
"subestacion": {
 "RCI": [("P", "Extintor de CO2 o polvo químico, preferiblemente fuera del local y sobre la ruta de salida.", "NFPA 10")], "SDI": [("P", "Detector de humo o térmico, según el criterio del operador.", "NFPA 72")], "GAS": [("N", "No pueden pasar tuberías de gas.", "@OP")]},
"celdas": {},
"planta": {"EST": [("P", "Base con aislamiento de vibración.", "NSR-10 B")], "BIO": [("P", "Entrada y salida de aire de radiador, y salida de gases por encima de cubierta.", "NTC 5183")], "ELE": [LUZ, ("N", "Iluminación con batería y espacio de trabajo.", "NTC 2050"), ("P", "Transferencia y cargador de batería.", "NTC 2050")], "HID": [("P", "Contención de combustible, sin conexión directa al alcantarillado.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detector térmico.", "NFPA 72")]},
"tableros": {"ELE": [LUZ, ("N", "Espacio de trabajo libre al frente de los tableros.", "NTC 2050"), ("P", "Tomacorriente de servicio e iluminación de emergencia.", "NTC 2050")], "HID": [("N", "Sin tuberías de agua sobre los tableros.", "NTC 2050")], "RCI": [("P", "Extintor para fuego eléctrico.", "NFPA 10")], "SDI": [("P", "Detector de humo.", "NFPA 72")], "GAS": [("P", "Medidores de gas en recinto separado y ventilado.", "Gas")]},
"telecom": {
 "EST": [("N", "Piso en concreto pulido o similar, sin empozamiento de agua.", "RITEL")], "BIO": [("N", "Ventilación natural o mecánica.", "RITEL")],
 "ELE": [LUZ, ("P", "Tomacorrientes desde el tablero de servicios comunes, con circuito propio y puesta a tierra.", "RETIE")],
 "TEL": [("N", "SETI o SETS, ancho x fondo x alto: 1,00 x 0,50 x 2,00 m hasta 60 PAU; 1,50 x 0,50 de 61 a 90; 2,00 x 0,50 con más de 90. SETU: 1,50 x 1,00; 2,00 x 1,00 y 2,50 x 1,00 m.", "RITEL"), ("N", "Puerta metálica de 0,90 x 2,00 m hacia afuera, con persiana inferior.", "RITEL"), ("N", "A 2 m o más de transformadores y máquinas de ascensor.", "RITEL")],
 "HID": [("N", "Medio para evacuar agua y humedad. Sin tuberías de agua sobre equipos.", "RITEL")], "RCI": [("P", "Extintor para fuego eléctrico.", "NFPA 10")], "SDI": [("P", "Detector de humo.", "NFPA 72")]},
"parqueadero": {
 "EST": [("N", "Carga viva de garaje.", "NSR-10 B")], "BIO": [("P", "Ventilación natural suficiente, o extracción con control de CO si es cerrado.", "NTC 5183")],
 "ELE": [LUZ, EMERG, ("P", "Previsión para carga de vehículos eléctricos.", "RETIE")], "HID": [("P", "Sifones o cárcamos, con trampa de grasa y arena donde aplique.", "NTC 1500")],
 "RCI": [("N", "Rociadores y tomas fijas si el parqueadero está bajo vivienda multifamiliar.", "NSR-10 J"), EXT], "SDI": [("P", "Estación manual y notificación en salidas.", "NFPA 72")]},
"escalera": {
 "EST": [("N", "Carga viva de escalera.", "NSR-10 B")], "ELE": [("N", "100 lux en los escalones y emergencia por 1,5 h.", "NSR-10 K")], "HID": [("P", "Sin redes ajenas al servicio de la escalera.", "NSR-10 K")],
 "RCI": [("N", "Toma fija para bomberos en edificios de más de cinco pisos o 15 m.", "NSR-10 J")], "SDI": [("P", "Detector en la parte alta y señal de salida.", "NFPA 72")], "GAS": [("P", "Sin tubería ni medidores de gas.", "Gas")]},
"ascensor": {"EST": [("P", "Cargas de gancho, foso y sobrerrecorrido según el fabricante.", "NSR-10 B")], "ELE": [("P", "Alimentación, iluminación de pozo y tomacorriente en foso.", "NTC 2050")], "HID": [("P", "Achique o drenaje del foso, sin conexión directa al desagüe.", "NTC 1500")], "SDI": [("P", "Detector en hall para el llamado de emergencia.", "NFPA 72")]},
"hall": {
 "ELE": [LUZ, EMERG, ("P", "Tomacorrientes para aseo.", "NTC 2050")], "TEL": [("N", "Gabinete de piso con tomacorriente doble de 15 A cuando la red lo requiera.", "RITEL")],
 "RCI": [("N", "Rociadores en corredores si el edificio supera 7 pisos; gabinetes de 38 mm si supera 15 m de altura.", "NSR-10 J"), EXT], "SDI": [("N", "Detectores de humo con alarma si el edificio supera 7 pisos.", "NSR-10 J"), ("P", "Estación manual en cada salida.", "NFPA 72")]},
"lobby": {"ELE": [LUZ, EMERG, ("P", "Tomacorrientes, control de acceso y puertas.", "NTC 2050")], "TEL": [("P", "Citofonía, control de acceso y cámaras.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Central o repetidor de alarma en el puesto atendido.", "NFPA 72")]},
"oficina": {"BIO": [("P", "Ventana operable o ventilación mecánica.", "NTC 5183")], "ELE": [LUZ, ("P", "Tomacorrientes por puesto de trabajo.", "NTC 2050")], "TEL": [("P", "Voz y datos por puesto. Caja PAU de la copropiedad, de preferencia en administración.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Detector de humo.", "NFPA 72")]},
"reunion": {"EST": [("N", "Carga viva de lugar de reunión.", "NSR-10 B")], "BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Tomacorrientes generales y de equipos audiovisuales.", "NTC 2050")], "TEL": [("P", "Datos y televisión.", "RITEL")], "RCI": [EXT], "SDI": [("P", "Detector de humo y notificación audible y visible.", "NFPA 72")]},
"gimnasio": {"EST": [("N", "Carga viva de gimnasio, impacto y vibración sobre pisos vecinos.", "NSR-10 B")], "BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Circuitos para máquinas con motor.", "NTC 2050")], "TEL": [("P", "Datos y televisión.", "RITEL")], "HID": [("P", "Punto de agua para hidratación.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detector de humo y notificación.", "NFPA 72")]},
"jacuzzi": {"EST": [("P", "Carga del agua y del equipo; impermeabilización.", "NSR-10 B")], "BIO": [("P", "Control de humedad y renovación de aire.", "NTC 5183")], "ELE": [("N", "Circuito con GFCI, equipotencialidad y distancias al agua para tomas y luminarias.", "NTC 2050"), IP], "HID": [("P", "Llenado, desagüe, recirculación y rejilla antiatrapamiento.", "NTC 1500"), SIF], "GAS": [("P", "Si el calentamiento es a gas: ventilación y ducto.", "NTC 3833")]},
"sauna": {"BIO": [("P", "Entrada y salida de aire.", "NTC 5183")], "ELE": [("P", "Circuito del calefactor, luminaria para alta temperatura y control fuera del recinto.", "NTC 2050")], "HID": [SIF], "RCI": [("P", "Consultar protección para alta temperatura.", "NFPA 13")], "SDI": [("P", "Sin detector de humo común; usar uno apto para la temperatura.", "NFPA 72")]},
"bbq": {"ELE": [LUZ, IP, GFCI], "HID": [("P", "Lavaplatos con sifón y trampa de grasa; pendiente y sifones de cubierta.", "NTC 1500")], "RCI": [EXT], "GAS": [("N", "Punto con válvula de corte accesible; ubicación exterior y ventilada.", "Gas")]},
"terraza": {"EST": [("N", "Carga viva de terraza y empuje en barandas.", "NSR-10 B")], "ELE": [LUZ, IP, GFCI], "HID": [("P", "Pendientes, sifones y rebose de emergencia.", "NTC 1500"), ("P", "Llave de manguera.", "NTC 1500")]},
"jardin": {"EST": [("P", "Peso del sustrato saturado.", "NSR-10 B")], "ELE": [("P", "Iluminación exterior.", "NTC 2050"), IP], "HID": [("P", "Riego y drenaje con filtro.", "NTC 1500")]},
"gimnasio_ext": {"EST": [("P", "Impacto y anclajes de equipos y mallas.", "NSR-10 B")], "ELE": [LUZ, IP], "HID": [("P", "Pendiente y sifones.", "NTC 1500")]},
"no_transitable": {"EST": [("N", "Carga viva de cubierta y de equipos.", "NSR-10 B")], "HID": [("P", "Pendientes, sifones y rebose de emergencia.", "NTC 1500")], "ELE": [("P", "Protección contra rayos según el estudio de riesgo.", "RETIE")]},
"deposito": {"BIO": [("P", "Rejilla o ventilación.", "NTC 5183")], "ELE": [LUZ, ("P", "Tomacorriente de servicio.", "NTC 2050")], "RCI": [EXT], "SDI": [("P", "Detector de humo; en vivienda alta, exigible en depósitos de más de 50 m².", "NSR-10 J")]},
"muelle": {"EST": [("P", "Impacto de vehículos y defensas.", "NSR-10 B")], "ELE": [LUZ, IP, ("P", "Potencia para niveladora y puertas.", "NTC 2050")], "HID": [("P", "Cárcamo y pendiente.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detección y estación manual.", "NFPA 72")]},
"nave": {"EST": [("N", "Carga según proceso, estantería y montacargas.", "NSR-10 B")], "BIO": [("P", "Renovación de aire según el proceso.", "NTC 5183")], "ELE": [LUZ, EMERG, ("P", "Fuerza según lista de equipos.", "NTC 2050")], "HID": [("P", "Desagües de proceso separados de los domésticos.", "NTC 1500")], "RCI": [("N", "Protección según el riesgo de la carga almacenada.", "NFPA 13"), EXT], "SDI": [("P", "Detección según altura y proceso.", "NFPA 72")]},
"frio": {"ELE": [("P", "Luminaria para baja temperatura, resistencia de puerta y alarma de persona atrapada.", "NTC 2050")], "HID": [("P", "Desagüe de condensados con sifón exterior.", "NTC 1500")], "RCI": [("P", "Rociador seco o anticongelante.", "NFPA 13")]},
"local": {"BIO": [("N", "Aire exterior según ocupación.", "NTC 5183")], "ELE": [EMERG, ("P", "Acometida y medidor por local.", "RETIE")], "TEL": [("N", "Caja PAU por local.", "RITEL")], "HID": [("P", "Punto de agua y desagüe en previsión.", "NTC 1500")], "RCI": [EXT], "SDI": [("P", "Detección conectada a la central.", "NFPA 72")], "GAS": [("P", "Previsión si hay comidas.", "Gas")]},
"alcoba": {"BIO": [("P", "Ventana operable.", "NTC 5183")], "ELE": [("N", "Iluminación y tomacorrientes; en alcobas de 9 m² o menos bastan dos dobles en paredes opuestas.", "RETIE")], "TEL": [("N", "Caja por espacio habitable según la categoría de la vivienda.", "RITEL")], "GAS": [("N", "Prohibido el gasodoméstico de circuito abierto.", "Gas")]},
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
 "Otro": ("RETIE", {"BIO": [("N", "Ventilación según la norma del operador y la potencia.")], "ELE": [("N", "Iluminación del espacio de trabajo y emergencia según la norma del operador.")], "HID": [("P", "Verificar con el operador si exige drenaje o si prohíbe redes hidráulicas en el local.")], "EST": [("N", "Recinto resistente al fuego y foso si el transformador es en aceite.")]}),
}

def tecnica(tipo, operador="Otro"):
    """{disciplina: [(clase, requisito, norma)]} del espacio."""
    base = {d: list(v) for d, v in R.get(tipo, R["otro"]).items()}
    if tipo in ("subestacion", "celdas"):
        sigla, extra = OPERADOR.get(operador, OPERADOR["Otro"])
        for d, v in extra.items(): base[d] = [(c, t, sigla) for c, t in v] + base.get(d, [])
        base = {d: [(c, t, sigla if n == "@OP" else n) for c, t, n in v] for d, v in base.items()}
        if tipo == "celdas": base.pop("EST", None)
    return base

# Qué columnas de arquitectura se esperan en cada tipo de espacio. Si faltan, se advierte.
SECOS = {"piso", "muro", "zocalo", "cielo", "electricos", "puertas"}
MOJADOS = SECOS | {"sanitarios", "enchape"}
ESPERA = {**{t: SECOS for t in "alcoba estar oficina reunion lobby hall gimnasio local".split()}, **{t: MOJADOS for t in "bano bano_pmr bano_apto ducha cocina lavanderia aseo apto".split()},
 "basuras": MOJADOS, "jacuzzi": MOJADOS, "sauna": SECOS, "balcon": {"piso", "muro", "zocalo", "cielo", "pasamanos"}, "terraza": {"piso", "muro", "zocalo", "pasamanos"}, "escalera": {"piso", "muro", "zocalo", "cielo", "pasamanos"},
 **{t: {"piso", "muro", "cielo", "metalica", "electricos"} for t in "subestacion celdas tableros telecom bombas planta deposito muelle nave frio".split()},
 "tanque": {"piso", "muro", "cielo"}, "parqueadero": {"piso", "muro", "cielo"}}
def espera(tipo): return ESPERA.get(tipo, {"piso", "muro"})
