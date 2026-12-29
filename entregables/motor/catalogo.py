"""Qué busca el aplicativo: carpetas por disciplina, espacios, palabras por entregable y complementos propuestos.
Aquí no va nada del Excel maestro ni de un cliente: el repositorio es público."""

# Hoja del Excel -> carpetas de Trimble que la alimentan (la primera es la que se sugiere)
CARPETAS = {"ARQ": ["ARQ"], "EST": ["EST"], "ESM": ["EST"], "GEO": ["GEO", "TOP"], "SSH": ["SSH"], "HSA": ["HSA", "HID", "HSD"], "ELE": ["ELE"],
            "TEL": ["TEL", "COM"], "GAS": ["GAS"], "DET": ["DET"], "SCI": ["RCI", "SCI"], "ILU": ["ILU"], "BIO": ["BIO"], "AAC": ["AAC"],
            "MEC": ["MEC"], "EXT": ["EXT"], "HID": ["HIDROLOGIA"], "AMB": ["AMB"], "VIA": ["VIA"]}
MEP = {"HSA", "ELE", "TEL", "GAS", "DET", "SCI", "ILU", "AAC", "MEC"}
OPCIONALES = {"ESM", "ILU", "HID", "AAC"}          # solo se proponen si la carpeta ya tiene archivos

# tipo, nombre, patrón en nombres de archivo, y si lleva número (Torre 1, Comunal 2)
ESPACIOS = [
    ("torre", "Torre", r"\b(?:T|TORRE) (\d{1,2})\b", True),
    ("plataforma", "Plataforma", r"\b(?:PLATAFORMA|PLAT) ?(\d{1,2})?\b", True),
    ("comunal", "Comunal", r"\b(?:COM|COMUNAL) (\d{1,2})\b", True),
    ("tecnico", "Cuartos técnicos", r"\bCUARTOS? TECNICOS?\b|\bEDIFICIO TECNICO\b|\bCT\b|\bCTECNICO\b", False),
    ("tanque", "Tanque", r"\bTANQUES?\b|\bTAN\b", False),
    ("basuras", "Cuarto de basuras", r"\bBASURAS\b|\bCB\b(?! \d)|\bUTAR\b", False),
    ("porteria", "Portería", r"\bPORTERIA\b", False),
    ("salon", "Salón social", r"\bSALON (?:SOCIAL|COMUNAL)\b", False),
    ("gimnasio", "Gimnasio", r"\bGIMNASIO\b", False),
    ("humedas", "Zonas húmedas y piscina", r"\bPISCINA\b|\bZONAS? HUMEDAS?\b|\bWELLNESS\b", False),
    ("mascotas", "Zona de mascotas", r"\bMASCOTAS\b", False),
]
ZONAS = {t for t, *_ in ESPACIOS} - {"torre", "plataforma"} | {"otro"}

# Cómo nombra el maestro cada espacio dentro de un entregable
MENCIONES = [
    ("tecnico", r"edificio t[eé]cnico(?: cuarto de bombas y tanques)?|zona t[eé]cnica"), ("porteria", r"porter[ií]a(?: y lobby)?"),
    ("gimnasio", r"gimnasio"), ("humedas", r"zonas h[uú]medas(?: y piscina)?"), ("mascotas", r"zonas? (?:de )?mascotas"),
    ("salon", r"sal[oó]n social"), ("plataforma", r"plataforma"), ("torre", r"torre(?! gr[uú]a)")]

# Rasgos que cambian lo que hay que pedir. Se buscan en los textos de los planos y en los nombres de archivo.
RASGOS = [
    ("vivienda", "Vivienda", r"\bALCOBA|\bAPTO|\bAPARTAMENTO|\bVIVIENDA"),
    ("altura", "Edificio de gran altura (última planta a más de 28 m)", r"\bPISO (?:1[1-9]|[2-5]\d)\b|\bN(?:IVEL)? (?:1[1-9]|[2-5]\d)\b"),
    ("ascensor", "Ascensores", r"ASCENSOR"),
    ("sotano", "Sótano", r"\b(?:SEMI)?SOTANOS?\b"),
    ("parqueo", "Parqueaderos", r"PARQUEADERO|\bPARQ\b"),
    ("pilotes", "Pilotes, pilas o cimentación profunda", r"PILOTE|\bPILAS?\b|CIMENTACION ?PROFUNDA|CAISSON"),
    ("subestacion", "Subestación o transformador", r"SUBESTACION|TRANSFORMADOR"),
    ("planta", "Planta eléctrica", r"PLANTA ELECTRICA"),
    ("lluvia", "Tanque de aguas lluvias o reúso", r"TANQUES? (?:DE )?(?:AGUAS? )?LLUVIA|REUSO|REUTILIZ"),
    ("bbq", "BBQ o centro de fuego", r"\bBBQ\b|CENTRO DE FUEGO|\bASADOR|CHIMENEA"),
    ("piscina", "Piscina o zonas húmedas", r"\bPISCINA|\bJACUZZI|ZONAS? HUMEDAS?|\bTURCO\b|WELLNESS"),
    ("guarderia", "Guardería", r"\bGUARDERIA"),
    ("infantil", "Parque infantil o juegos", r"PARQUE INFANTIL|\bJUEGOS\b"),
    ("comercio", "Local comercial", r"\bLOCAL(?:ES)? ?\d|\bCOMERCIO"),
    ("coworking", "Coworking", r"\bCO ?WORKING"),
    ("gimnasio", "Gimnasio", r"\bGIMNASIO"),
    ("salon", "Salón social", r"SALON (?:SOCIAL|COMUNAL)"),
    ("porteria", "Portería o recepción", r"\bPORTERIA|\bRECEPCION|\bLOBBY"),
    ("mascotas", "Zona de mascotas", r"\bMASCOTA"),
    ("bicicletas", "Bicicletero", r"\bBICI"),
    ("basuras", "Cuarto de basuras", r"\bBASURAS\b|\bUTAR\b|\bSHUT\b"),
    ("varios", "Dos o más edificios vecinos", None),            # se calcula con los espacios
    ("sello", "Certificación EDGE, LEED o CASA", r"\bEDGE\b|\bLEED\b"),
]

# Complementos: id, hoja, grupo, entregable, qué debe mostrar, tipo, sustento, rasgo que lo activa (None = siempre), palabras del archivo
#   grupo: torre | urbanismo | documentos | planos (planimetría general de la hoja)
COMPLEMENTOS = [
    ("indice", "ARQ", "documentos", "Índice de planos con versión y fecha", "Listado de todos los planos vigentes por disciplina, con número, nombre, versión, fecha y escala.", "PDF", "Práctica de control de información", None, r"INDICE|LISTADO DE PLANOS"),
    ("cortes", "ARQ", "torre", "Cortes generales de la edificación, longitudinal y transversal", "Cortes por punto fijo y por zona típica con niveles, alturas libres, placas y perfil del terreno.", "DWG - PDF", "Resolución 462 de 2017, art. 5 (modificada por la 1025 de 2021): localización, plantas, alzados o cortes, fachadas, cubiertas y áreas", None, r"\bCORTES?\b|\bSECCION"),
    ("accesible", "ARQ", "torre", "Plano de accesibilidad para personas con movilidad reducida", "Recorridos accesibles, rampas con pendiente, baños accesibles, ascensores y parqueaderos reservados.", "DWG - PDF", "Ley 361 de 1997 y Decreto 1538 de 2005 (compilado en el Decreto 1077 de 2015)", None, r"ACCESIB|MOVILIDAD REDUCIDA"),
    ("impermeab", "ARQ", "torre", "Plano de impermeabilizaciones, juntas y remates", "Zonas por impermeabilizar, sistema, mediacañas, tragantes, juntas y pruebas de inundación.", "DWG - PDF", "Práctica constructiva: origen frecuente de reclamos de posventa", None, r"IMPERMEAB"),
    ("fuego", "ARQ", "torre", "Plano de sectorización y resistencia al fuego", "Muros y puertas cortafuego, escaleras protegidas, ductos y sellos de pases con sus horas de resistencia.", "DWG - PDF", "NSR-10, capítulo J.3", None, r"SECTORIZ|RESISTENCIA AL FUEGO|CORTAFUEGO|COMPARTIMENT"),
    ("junta", "EST", "torre", "Detalle de separación sísmica entre edificaciones vecinas", "Ancho de la junta por nivel, tapajuntas y pasos de redes a través de la junta.", "DWG - PDF", "NSR-10, A.6.5", "varios", r"JUNTA|SEPARACION SISMICA"),
    ("ph", "ARQ", "documentos", "Planos y cuadro de áreas para propiedad horizontal", "Alinderamiento de bienes privados y comunes, áreas privadas y coeficientes.", "DWG - PDF", "Ley 675 de 2001", "vivienda", r"PROPIEDAD HORIZONTAL|ALINDERA|\bPH\b"),
    ("infantil", "ARQ", "urbanismo", "Detalle de parque infantil y zonas de juego", "Equipos, áreas de seguridad, piso amortiguante, cerramiento y drenaje.", "DWG - PDF", "Práctica constructiva; la norma de los equipos la confirma el fabricante", "infantil", r"INFANTIL|JUEGOS"),
    ("bici", "ARQ", "urbanismo", "Detalle de bicicleteros", "Cupos por nivel, soporte, área por cupo y control de acceso, contra la exigencia de la norma urbana.", "DWG - PDF", "Norma urbana del municipio: cupos mínimos", "bicicletas", r"BICI"),
    ("pilotes", "EST", "torre", "Plan de pruebas de carga e integridad de pilotes o pilas", "Cantidad, tipo y localización de los ensayos, criterios de aceptación y registro.", "PDF", "NSR-10, H.4.7.3 y H.8.4.2.3", "pilotes", r"PRUEBA.*(?:CARGA|INTEGRIDAD)|\bPIT\b|\bPDA\b"),
    ("pases", "EST", "torre", "Plano de pases de redes en vigas, muros y losas, con aval estructural", "Ubicación, tamaño y refuerzo de cada pase, conciliado con las redes.", "DWG - PDF", "Práctica constructiva: evita perforar estructura ya fundida", None, r"\bPASES?\b"),
    ("nomem", "EST", "documentos", "Memoria de diseño de elementos no estructurales", "Fuerzas sísmicas, anclajes y grado de desempeño de fachadas, divisiones y equipos.", "PDF", "NSR-10, capítulo A.9, y Resolución 462 de 2017, art. 5, num. 2", None, r"MEMORIA.*NO ESTRUCTURAL|NO ESTRUCTURAL.*MEMORIA"),
    ("topo", "GEO", "planos", "Levantamiento topográfico georreferenciado", "Linderos, niveles, redes existentes, construcciones vecinas y vértices de amarre.", "DWG - PDF", "Insumo de implantación, excavación y redes externas", None, r"TOPOGRAF|LEVANTAMIENTO|LINDERO"),
    ("excav", "GEO", "documentos", "Plan de contingencia de excavación, instrumentación y actas de vecindad", "Etapas de excavación, control de asentamientos, umbrales de alerta y estado previo de vecinos.", "PDF", "NSR-10, H.2.2.3 y H.8.2.6", None, r"CONTINGENCIA|INSTRUMENTACION|MONITOREO"),
    ("sectores", "SSH", "documentos", "Cálculo de carga de ocupación y capacidad de evacuación", "Ocupación por piso, ancho y número de salidas, distancias de recorrido.", "PDF", "NSR-10, capítulo K.3", None, r"OCUPACION|SEGURIDAD HUMANA"),
    ("lluvia", "HSA", "urbanismo", "Diseño de captación y reúso de aguas lluvias", "Área de captación, tanque, tratamiento, bombeo y red separada con señalización.", "DWG - PDF", "Se detectó el tanque en los planos; aporta al ahorro de la Resolución 0194 de 2025", "lluvia", r"REUSO|TANQUES? ?LLUVIA|CAPTACION"),
    ("piscina", "HSA", "documentos", "Diseño hidráulico y de seguridad de la piscina", "Recirculación, filtración, desagües antiatrapamiento, cerramiento y calidad del agua.", "PDF", "Ley 1209 de 2008 y Resolución 234 de 2026 (calidad del agua)", "piscina", r"PISCINA"),
    ("disphid", "EXT", "documentos", "Disponibilidad de acueducto y alcantarillado vigente", "Certificado del prestador con puntos de conexión y vigencia.", "PDF", "Requisito de licencia y conexión", None, r"DISPONIBILIDAD|FACTIBILIDAD DE (?:SERV|ACUED)"),
    ("rayos", "ELE", "documentos", "Análisis de riesgo contra rayos y de riesgos eléctricos", "Evaluación del nivel de riesgo que sustenta el apantallamiento y la puesta a tierra.", "PDF", "RETIE: Resolución 40117 de 2024, modificada por la 40284 de 2026", None, r"RIESGO|RAYOS"),
    ("subest", "ELE", "urbanismo", "Diseño de subestación y cuarto eléctrico", "Celdas, transformador, distancias de seguridad, ventilación, foso, acceso y malla.", "DWG - PDF", "RETIE y norma del operador de red", "subestacion", r"SUBESTACION|TRANSFORMADOR"),
    ("planta", "ELE", "urbanismo", "Diseño del cuarto de planta eléctrica", "Cargas respaldadas, transferencia, ventilación, escape de gases, combustible y ruido.", "DWG - PDF", "RETIE y práctica constructiva", "planta", r"PLANTA ELECTRICA"),
    ("carga", "ELE", "documentos", "Previsión para carga de vehículos eléctricos", "Acometida, capacidad reservada y canalización hacia los cupos privados.", "DWG - PDF", "Resolución 0337 de 2026 de MinVivienda: rige al año de publicada, para licencias radicadas desde entonces; no obliga a VIS ni VIP", "parqueo", r"VEHICULOS? ELECTRIC|CARGADOR"),
    ("servele", "ELE", "documentos", "Condiciones de servicio del operador de red", "Factibilidad, punto de conexión y nivel de tensión aprobados.", "PDF", "Requisito del operador de red", None, r"CONDICIONES DE SERVICIO|FACTIBILIDAD"),
    ("ritel", "TEL", "documentos", "Diseño y memoria RITEL de la red interna", "Cámara de entrada, canalizaciones, salones de equipos, TDT y dos ductos por vivienda.", "DWG - PDF", "RITEL: Título VIII de la Resolución CRC 5050 de 2016, actualizado por la 7930 de 2025 (rige desde el 1 de julio de 2026)", "vivienda", r"RITEL"),
    ("ventgas", "GAS", "torre", "Detalle de ventilación de recintos y evacuación de gases de combustión", "Rejillas, ductos y distancias por tipo de aparato, incluidos los calentadores.", "DWG - PDF", "Normas NTC de recintos interiores y evacuación de productos; el diseñador confirma la edición vigente", "vivienda", r"VENTILACION|EVACUACION DE GASES"),
    ("bbq", "GAS", "torre", "Diseño de gas para BBQ y centros de fuego en terraza", "Trazado, válvulas de corte, ventilación y distancias de seguridad.", "DWG - PDF", "Se detectó el espacio; no aparece como entregable propio en el maestro", "bbq", r"BBQ|TERRAZA|CENTRO DE FUEGO"),
    ("matriz", "DET", "documentos", "Matriz de causa y efecto del sistema de detección", "Qué activa cada señal: alarma, ascensores, puertas, ventilación y bombas.", "PDF", "NFPA 72 y NSR-10, J.4.2", None, r"MATRIZ|CAUSA"),
    ("hidraulico", "SCI", "documentos", "Cálculo hidráulico, reserva de agua y bomba contra incendio", "Caudal, presión, volumen del tanque, curva de la bomba y demanda más exigente.", "PDF", "NSR-10, J.4.3; NTC 2301 y NTC 1669. En vivienda multifamiliar: rociadores en zonas comunes con más de 7 pisos y tomas fijas con más de 5 pisos o 15 m", None, r"CALCULO|HIDRAULIC"),
    ("presur", "MEC", "torre", "Diseño de presurización de escaleras o justificación de por qué no aplica", "Caudal, inyección, alivio, suministro de emergencia e integración con detección.", "DWG - PDF", "Lo define el informe de seguridad humana (NSR-10, título K)", "altura", r"PRESURIZ"),
    ("ventsot", "MEC", "torre", "Diseño de ventilación de sótanos", "Renovaciones de aire, control de CO y extracción de humos.", "DWG - PDF", "Práctica de diseño y norma mecánica aplicable", "sotano", r"VENTILACION.*SOTANO|SOTANO.*VENTILACION|EXTRACCION"),
    ("ahorro", "BIO", "documentos", "Soporte de ahorro de agua y energía", "Medidas pasivas y activas, línea base, porcentaje de ahorro y autodeclaración.", "PDF", "Resolución 0194 de 2025 de MinVivienda (reemplaza la 0549 de 2015); el porcentaje depende de uso, área y municipio", None, r"AHORRO|0194|0549"),
    ("sello", "BIO", "documentos", "Expediente de certificación EDGE, LEED o CASA", "Medidas escogidas, modelo de cálculo y soportes por fase.", "PDF", "Meta de sostenibilidad del proyecto", "sello", r"\bEDGE\b|\bLEED\b"),
]

# (hojas, patrón en el entregable, patrón en el archivo). Gana la primera que coincida; los textos van sin tildes y en mayúsculas.
PISOS = r"\bPISOS?\b(?<!\d PISOS)|\bPLANTA|\bNIVEL|\bN \d|\bP \d|MEZZANINE|MEZANINE|TERRAZA|DISTRIBUCION|SOTANO|\bTIPO\b"
RED = {"HSA", "ELE", "TEL", "GAS", "DET", "SCI", "ILU", "AAC", "MEC", "EXT"}
REGLAS = [
    ({"ARQ"}, r"PLANTA DE URBANISMO", r"PLANO URBAN|PLANTA URBAN|URBANISMO|IMPLANTACION"),
    ({"ARQ"}, r"LICENCIA DE URBANISMO", r"REURBANIZ|LICENCIA.*URBAN|URBANO.*\bCU \d|\bCU \d"),
    ({"ARQ"}, r"AMARRE GEODESICO", r"GEODES|AMARRE|COORDENADAS"),
    ({"ARQ"}, r"CERRAMIENTOS, MOBILIARIO", r"CERRAMIENTO|MOBILIARIO"),
    ({"ARQ"}, r"SENALIZACION EN PISO", r"SENAL.*PARQUEAD|PARQUEAD.*SENAL"),
    ({"ARQ", "EST"}, r"^COORDENADAS", r"COORDENADA"),
    ({"ARQ"}, r"^CORTES (LONGITUDINALES|TRANSVERSALES)", r"CORTES?.*(?:URBAN|IMPLANT|TERRENO)|PERFIL.*TERRENO"),
    ({"ARQ"}, r"LICENCIA DE CONSTRUCCION", r"#LICENCIA"),
    ({"ARQ"}, r"BORDES? DE LOSA", r"BORDE"),
    ({"ARQ"}, r"PLANOS PRELIMINARES|ESPACIOS HABITACIONALES CON COTAS", PISOS),
    ({"ARQ"}, r"PLANTAS DE CUBIERTA", r"CUBIERTA|\bCUB\b|TECHO"),
    ({"ARQ"}, r"DISTRIBUCION DE PARQUEADEROS", r"PARQUEAD|SOTANO"),
    ({"ARQ"}, r"^FACHADAS", r"FACHADA|ALZADO"),
    ({"ARQ"}, r"CORTES DE ESCALERAS", r"ESCALERA|\bESCALAS\b"),
    ({"ARQ"}, r"MAMPOSTERIA", r"MAMPOST"),
    ({"ARQ"}, r"CUADRO DE VENTANAS", r"CUADRO.*VENTAN|VENTAN.*CUADRO"),
    ({"ARQ"}, r"CUADRO DE PUERTAS", r"CUADRO.*PUERTA|PUERTA.*CUADRO"),
    ({"ARQ"}, r"DISTRIBUCION DE VENTANERIA", r"VENTAN"), ({"ARQ"}, r"DISTRIBUCION DE PUERTAS", r"PUERTA"),
    ({"ARQ"}, r"MATERIALIDADES EN PISOS", r"ACABADOS? DE PISO|ENCHAPE|MODULACION"), ({"ARQ"}, r"DISTRIBUCION DE CIELOS", r"CIELO"),
    ({"ARQ"}, r"DETALLES DE CIELOS", r"DETALLE.*CIELO|CORTINERO"), ({"ARQ"}, r"COCINAS", r"COCINA"),
    ({"ARQ"}, r"CLOSET", r"CLOSET|VESTIER|CARPINTERIA"), ({"ARQ"}, r"DETALLES DE BANOS", r"\bBANOS?\b"),
    ({"ARQ"}, r"TALLER DE ASCENSOR", r"ASCENSOR"), ({"ARQ"}, r"PUNTOS FIJOS, ASCENSORES", r"PUNTOS? FIJOS?"),
    ({"ARQ"}, r"ZONAS TECNICAS O ESPACIOS DE SERVICIO", r"DETALLE.*(?:TECNIC|SHUT|BASURA)"), ({"ARQ"}, r"DETALLES DE ESCALAS", r"DETALLE.*ESCAL"),
    ({"ARQ"}, r"PASAMANOS", r"PASAMANO|BARANDA"), ({"ARQ"}, r"LAGRIMALES", r"LAGRIMAL|CORTAGOTERA"),
    ({"ARQ"}, r"NOMENCLATURAS DE SENALIZACION", r"SENALIZACION|NOMENCLATURA"),
    ({"ARQ"}, r"CUADRO DE AREAS", r"CUADRO.*AREA"), ({"ARQ"}, r"CUADRO DE PARQUEADEROS", r"CUADRO.*PARQUEAD"),
    ({"ARQ"}, r"CUADRO DE CUARTOS UTILES", r"CUARTOS? UTIL|DEPOSITOS?"), ({"ARQ"}, r"FORMULARIO DE ESPECIFICACIONES", r"ESPECIFICACION|\bACABADOS\b"),

    ({"EST"}, r"PREDIMENSIONAMIENTO", r"PREDIMENS"), ({"EST"}, r"PLANO GENERAL", r"ESPECIFICACION|\bINDICE\b|NOTAS GENERALES"),
    ({"EST"}, r"UBICACION DE COLUMNAS O MUROS", r"LOC\w* ?(?:DE )?(?:MURO|COLUMNA)"),
    ({"EST"}, r"PLANO DE DADOS", r"CABEZAL|\bDADOS?\b"),
    ({"EST"}, r"PLANO DE VIGAS DE CIMENTACION", r"VIGAS? ?(?:DE )?(?:CIM|FUND)"),
    ({"EST"}, r"PLANO DE FUNDACIONES", r"LOC\w* ?(?:DE )?(?:PILOTE|CABEZAL|PILA|ZAPATA)|MUROS Y ZAPATAS|CIMENTACION ?(?:PROFUNDA|SUPERFICIAL)|PLANTA ?DE ?CIMENTACION"),
    ({"EST"}, r"LOSAS DE CUBIERTA", r"CUBIERTA"),
    ({"EST"}, r"LOSAS AEREAS", r"PLANTA.*(?:PISO|LOSA)|PLANTA ?DE ?PISO|\bPISO ?(?:TIPO|\d|MEZANINE|TERRAZA)"),
    ({"EST"}, r"DISENO ESTRUCTURAL DE ESCALAS|DETALLE DE ESCALERAS", r"ESCALERA|\bESCALAS\b"),
    ({"EST"}, r"MUROS DE CONTENCION", r"CONTENCION"), ({"EST"}, r"DESPIECE DE COLUMNAS", r"(?:DESP|REF)\w*.*COLUMNA"),
    ({"EST"}, r"DESPIECE DE FUNDACIONES", r"DES\w* ?(?:DE )?(?:CABEZAL|PILOTE|ZAPATA|PILA)|(?:DESP|REF)\w*.*(?:CIM|FUND)"),
    ({"EST"}, r"DESPIECE DE LOSAS", r"(?:DESP|REF)\w*(?!.*(?:CIM|FUND)).*(?:VIGA|VIGUETA|LOSA|NERVIO)|REFLOSA"),
    ({"EST"}, r"DESPIECE DE MUROS", r"(?:DESP|REF)\w*.*MURO"), ({"EST"}, r"PERGOLA", r"PERGOLA"),
    ({"EST"}, r"ASCENSOR", r"ASCENSOR|\bFOSO"), ({"EST"}, r"NO ESTRUCTURALES", r"NO ESTRUCTURAL|\bMNE\b"),
    ({"EST"}, r"TORRE GRUA", r"GRUA"), ({"EST"}, r"MALACATE", r"MALACATE"), ({"EST"}, r"SILO", r"\bSILO"), ({"EST"}, r"ANCLAJE", r"ANCLAJE"),
    ({"EST"}, r"CERRAMIENTO", r"CERRAMIENTO"), ({"EST"}, r"ESTABILIZACION|PIEL DE CONCRETO|CONTRA IMPACTO", r"ESTABILIZ|TALUD|CONTRA ?IMPACTO"),
    ({"EST", "ESM"}, r"REVISION ESTRUCTURAL", r"REVISION|REVISOR"), ({"EST", "ESM"}, r"CANTIDADES", r"CANTIDAD|DESPIECE"),

    ({"GEO"}, r"TOPOGRAF", r"TOPOGRAF|LEVANTAMIENTO"), ({"GEO"}, r"SONDEOS", r"SONDEO|PERFORACION"), ({"GEO"}, r"PLANO DE EXCAVACIONES", r"EXCAVACION"),
    ({"GEO"}, r"CONCEPTO PRELIMINAR|RECOMENDACION PRELIMINAR", r"PRELIMINAR|PREINFORME|CONCEPTO"), ({"GEO"}, r"GEOFISICA", r"GEOFISIC"),
    ({"GEO"}, r"ENSAYOS", r"ENSAYO|LABORATORIO"), ({"GEO"}, r"DESCRIPCION GEOLOGICA", r"GEOLOG"),
    ({"GEO"}, r"INFORME DE GEOTECNIA", r"SUELOS|GEOTECN|\bIAUS\b|INFORME(?!.*TOPOG)"),

    ({"SSH"}, r"EVACUACION", r"EVACUACION|\bRUTAS?\b"), ({"SSH"}, r"EXTINTOR", r"EXTINTOR"), ({"SSH"}, r"PREDIMENSIONAMIENTO", r"PREDIMENS|VALIDACION"),
    ({"SSH"}, r"^INFORME DE SEGURIDAD HUMANA", r"INFORME|SEGURIDAD HUMANA"),

    ({"BIO"}, r"INFORME PARCIAL", r"INFORME|BIOCLIM|\bBI\b"), ({"BIO"}, r"INFORME DEFINITIVO", r"(?:INFORME|BIOCLIM).*(?:FINAL|DEFINITIV)"),
    ({"BIO"}, r"CONFORT TERMICO", r"TERMIC"), ({"BIO"}, r"AUDITIVO|ACUSTIC", r"ACUSTIC|RUIDO"), ({"BIO"}, r"ASOLEAMIENTO", r"ASOLEA|SOLAR"),
    ({"BIO"}, r"VENTILACION", r"VENTILACION"), ({"BIO"}, r"ILUMINACION NATURAL", r"ILUMINACION NATURAL"),

    ({"HSA"}, r"PREDIMENSIONAMIENTO ABASTOS", r"PREDIMENS|DIMENSIONAMIENTO|PREMISA"), ({"HSA"}, r"PREDIMENSIONAMIENTO DESAGUES", r"PREDIMENS.*DESAG|DESAG.*PREDIMENS|PREMISA"),
    ({"HSA"}, r"MEMORIAS.*ABASTOS", r"MEMORIA(?!.*DESAG)"), ({"HSA"}, r"MEMORIAS.*DESAGUES", r"MEMORIA(?!.*ABAST)"),
    ({"HSA"}, r"ISOMETRICO.*ABASTOS", r"ISOMETR(?!.*DESAG)"), ({"HSA"}, r"ISOMETRICO.*DESAGUES", r"ISOMETR(?!.*ABAST)"),
    ({"HSA"}, r"ABASTOS ESPACIOS TECNICOS", r"ABASTO.*(?:CUBIERTA|TERRAZA)|SUMINISTRO.*(?:CUBIERTA|TERRAZA)"), ({"HSA"}, r"ABASTOS ESPACIO DE BOMBAS|EQUIPOS DE BOMBEO Y", r"BOMBA|BOMBEO|EQUIPOS? DE PRESION"),
    ({"HSA"}, r"ABASTOS POR PISO", r"ABASTO|SUMINISTRO|POTABLE"), ({"HSA"}, r"IMPULSION", r"IMPULSION"), ({"HSA"}, r"DESAGUES CUBIERTA", r"DESAG.*(?:CUBIERTA|TERRAZA)|LLUVIAS.*CUBIERTA"),
    ({"HSA"}, r"DESAGUES DESVIOS", r"DESVIO"), ({"HSA"}, r"DESAGUES POR PISO", r"DESAG|SANITARI"), ({"HSA"}, r"BOMBEO DE DESAGUES", r"EYECTOR|BOMBEO.*DESAG"),
    (RED, r"PERFIL.*(ACUEDUCTO)", r"PERFIL.*ACUED"), (RED, r"PERFIL.*(RESIDUAL|LLUVIA)", r"PERFIL.*(?:ALCANT|RESID|LLUV)"),
    (RED, r"PLANO DE PLANTA RED|DISTRIBUCION EN URBANISMO", r"(?:URBAN|EXTERN).*(?:RED|ACUED|ALCANT|GAS|ABAST|DESAG)|(?:RED|ACUED|ALCANT|GAS|ABAST|DESAG).*(?:URBAN|EXTERN)"),
    (RED, r"UNIFILAR|DIAGRAMA", r"UNIFILAR|DIAGRAMA"), (RED, r"ISOMETRIC", r"ISOMETR"), (RED, r"VERTICAL", r"VERTICAL|MONTANTE"),
    (RED, r"EMERGENCIA", r"EMERGENCIA"), (RED, r"DETALLES COMPLEMENTARIOS", r"DETALLE"), (RED, r"INFORME DE APANTALLAMIENTO", r"INFORME.*APANTALL|MEMORIA.*APANTALL"),
    (RED, r"APANTALLAMIENTO", r"APANTALL|PARARRAYO"), (RED, r"PUESTA A TIERRA", r"PUESTA A TIERRA|\bMALLA\b"), (RED, r"ALUMBRADO PUBLICO", r"ALUMBRADO"),
    (RED, r"PARQUEADERO", r"PARQUEAD|SOTANO"), (RED, r"CUBIERTAS", r"CUBIERTA|TERRAZA|\bCUB\b"), (RED, r"ESPACIO DE BOMBAS", r"BOMBA"),
    (RED, r"POR PISO|POR NIVEL|HABITACIONALES|UBICACION TIPICA|CONFIGURACION TIPICA", PISOS + r"|\bAPTOS?\b|APARTAMENTO"),
    (RED, r"PREDIMENSIONAMIENTO", r"PREDIMENS|PREMISA|DESCRIPTIVA"), (RED, r"RETILAP", r"RETILAP"), (RED, r"PLANTA ELECTRICA", r"PLANTA ELECTRICA"),
    (RED, r"PROVISIONAL", r"PROVISIONAL"), (RED, r"EMPALME", r"EMPALME"), (RED, r"LEGALIZACION|SELLADO", r"LEGALIZ|SELLAD|APROBAD"),
    (None, r"DISENADOR", r"TARJETA|MATRICULA|CEDULA|VIGENCIA"), (None, r"MEMORIA", r"MEMORIA|NARRATIVA"), (None, r"FICHAS|ESPECIFICACION", r"FICHA|ESPECIFICACION"),
    (None, r"PRESUPUESTO", r"PRESUPUESTO|\bPPTO\b|\bAPUS?\b"), (None, r"CUANTIFICACION|CANTIDADES", r"CANTIDAD|CUANTIFIC"),
    ({"AMB"}, r"ARBOREO|FORESTAL", r"ARBORE|FORESTAL"), ({"AMB", "HID"}, r"FUENTES HIDRICAS", r"HIDRIC|QUEBRADA"), ({"AMB"}, r"RCD", r"\bRCD\b|ESCOMBRO"),
    ({"AMB"}, r"MANEJO AMBIENTAL", r"MANEJO AMBIENTAL|\bPMA\b"), ({"AMB"}, r"TRANSITO", r"TRANSITO|\bPMT\b"), ({"AMB"}, r"VECINDAD", r"VECINDAD"),
    ({"AMB", "HID"}, r"CAUCE", r"CAUCE"), ({"AMB", "HID"}, r"VERTIMIENTO", r"VERTIMIENTO"), ({"HID"}, r"HIDROLOGICO", r"HIDROLOG"),
    ({"VIA"}, r"PERFIL", r"PERFIL"), ({"VIA"}, r"PLANTA", r"PLANTA|\bVIAS?\b"),
]
