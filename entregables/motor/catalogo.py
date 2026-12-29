"""Qué busca el aplicativo: carpetas por disciplina, espacios, palabras por entregable y complementos propuestos.
Aquí no va nada del Excel maestro ni de un cliente: el repositorio es público."""

# Hoja del Excel -> carpetas de Trimble que la alimentan (la primera es la que se sugiere)
CARPETAS = {"ARQ": ["ARQ"], "EST": ["EST"], "ESM": ["EST", "ESTM"], "GEO": ["GEO", "TOP"], "SSH": ["SSH"], "HSA": ["HSA", "HID", "HSD", "PIS"], "ELE": ["ELE"],
            "TEL": ["TEL", "COM"], "GAS": ["GAS"], "DET": ["DET"], "SCI": ["RCI", "SCI"], "ILU": ["ILU"], "BIO": ["BIO"], "AAC": ["AAC"],
            "MEC": ["MEC"], "EXT": ["EXT"], "HID": ["HIDROLOGIA"], "AMB": ["AMB"], "VIA": ["VIA"]}
MEP = {"HSA", "ELE", "TEL", "GAS", "DET", "SCI", "ILU", "AAC", "MEC"}
OPCIONALES = {"ESM", "ILU", "HID", "AAC", "BIO", "MEC", "AMB", "VIA"}          # solo se exigen si hay archivos de esa disciplina
DE_URBANISMO = {"EXT", "HID", "AMB", "VIA"}       # no aplican cuando se evalúa solo un edificio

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
    ("piscina", "HSA", "urbanismo", "Diseño hidráulico y de seguridad de la piscina", "Recirculación, filtración, desagües antiatrapamiento, cerramiento y calidad del agua.", "DWG - PDF", "Ley 1209 de 2008 y Resolución 234 de 2026 (calidad del agua)", "piscina", r"PISCINA|\bPIS\b"),
    ("disphid", "EXT", "documentos", "Disponibilidad de acueducto y alcantarillado vigente", "Certificado del prestador con puntos de conexión y vigencia.", "PDF", "Requisito de licencia y conexión", None, r"DISPONIBILIDAD|FACTIBILIDAD DE (?:SERV|ACUED)"),
    ("rayos", "ELE", "documentos", "Análisis de riesgo contra rayos y de riesgos eléctricos", "Evaluación del nivel de riesgo que sustenta el apantallamiento y la puesta a tierra.", "PDF", "RETIE: Resolución 40117 de 2024, modificada por la 40284 de 2026", None, r"RIESGO|RAYOS"),
    ("subest", "ELE", "urbanismo", "Diseño de subestación y cuarto eléctrico", "Celdas, transformador, distancias de seguridad, ventilación, foso, acceso y malla.", "DWG - PDF", "RETIE y norma del operador de red", "subestacion", r"SUBESTACION|TRANSFORMADOR"),
    ("planta", "ELE", "urbanismo", "Diseño del cuarto de planta eléctrica", "Cargas respaldadas, transferencia, ventilación, escape de gases, combustible y ruido.", "DWG - PDF", "RETIE y práctica constructiva", "planta", r"PLANTA ELECTRICA"),
    ("carga", "ELE", "documentos", "Previsión para carga de vehículos eléctricos", "Acometida, capacidad reservada y canalización hacia los cupos privados.", "DWG - PDF", "Resolución 0337 de 2026 de MinVivienda: rige al año de publicada, para licencias radicadas desde entonces; no obliga a VIS ni VIP", "parqueo", r"VEHICULOS? ELECTRIC|CARGADOR"),
    ("servele", "ELE", "documentos", "Condiciones de servicio del operador de red", "Factibilidad, punto de conexión y nivel de tensión aprobados.", "PDF", "Requisito del operador de red", None, r"CONDICIONES DE SERVICIO|FACTIBILIDAD"),
    ("ritel", "TEL", "documentos", "Diseño y memoria RITEL de la red interna", "Cámara de entrada, canalizaciones, salones de equipos, TDT y dos ductos por vivienda.", "DWG - PDF", "RITEL: Título VIII de la Resolución CRC 5050 de 2016, actualizado por la 7930 de 2025 (rige desde el 1 de julio de 2026)", "vivienda", r"RITEL"),
    ("ventgas", "GAS", "torre", "Detalle de ventilación de recintos y evacuación de gases de combustión", "Rejillas, ductos y distancias por tipo de aparato, incluidos los calentadores.", "DWG - PDF", "Normas NTC de recintos interiores y evacuación de productos; el diseñador confirma la edición vigente", "vivienda", r"VENTILACION|EVACUACION DE GASES"),
    ("bbq", "GAS", "torre", "Diseño de gas para BBQ y centros de fuego en terraza", "Trazado, válvulas de corte, ventilación y distancias de seguridad.", "DWG - PDF", "Se detectó el espacio; no aparece como entregable propio en el maestro", "bbq", r"BBQ|TERRAZA|CENTRO DE FUEGO"),
    ("gasdisp", "GAS", "documentos", "Viabilidad o disponibilidad del servicio de gas", "Respuesta del prestador con punto de conexión, presión y vigencia.", "PDF", "Requisito de conexión del prestador", None, r"VIABILIDAD|DISPONIBILIDAD|FACTIBILIDAD"),
    ("soportes", "SCI", "documentos", "Memoria y detalle de soportes sismorresistentes de la red", "Tipo, separación y cálculo de los soportes de tubería, con su anclaje.", "PDF", "NSR-10, capítulo A.9: elementos no estructurales", None, r"SOPORTES? SISM|SISMO ?RESIST"),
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
    ({"ARQ", "EST"}, r"^COORDENADAS", r"COORDENADA|\bCOORD PILA"),
    ({"ARQ"}, r"^CORTES (LONGITUDINALES|TRANSVERSALES)", r"CORTES?.*(?:URBAN|IMPLANT|TERRENO)|PERFIL.*TERRENO"),
    ({"ARQ"}, r"LICENCIA DE CONSTRUCCION", r"#LICENCIA"),
    ({"ARQ"}, r"BORDES? DE LOSA", r"BORDE|\bBDL\b"),
    ({"ARQ"}, r"PLANOS PRELIMINARES|ESPACIOS HABITACIONALES CON COTAS", PISOS),
    ({"ARQ"}, r"PLANTAS DE CUBIERTA", r"CUBIERTA|\bCUB\b|(?<!PISO )\bTECHOS?\b|ROOF ?TOP"),
    ({"ARQ"}, r"DISTRIBUCION DE PARQUEADEROS", r"PARQUEAD|SOTANO"),
    ({"ARQ"}, r"^FACHADAS", r"FACHADA|ALZADO"),
    ({"ARQ"}, r"CORTES DE ESCALERAS", r"ESCALERA|\bESCALAS\b|\bCXE\b"),
    ({"ARQ"}, r"MAMPOSTERIA", r"MAMPOST"),
    ({"ARQ"}, r"CUADRO DE VENTANAS", r"CUADRO.*VENTAN|VENTAN.*CUADRO"),
    ({"ARQ"}, r"CUADRO DE PUERTAS", r"CUADRO.*PUERTA|PUERTA.*CUADRO"),
    ({"ARQ"}, r"DISTRIBUCION DE VENTANERIA", r"^(?!.*CUADRO).*VENTAN"), ({"ARQ"}, r"DISTRIBUCION DE PUERTAS", r"^(?!.*CUADRO).*PUERTA"),
    ({"ARQ"}, r"MATERIALIDADES EN PISOS", r"ACABADOS? (?:DE )?PISOS?\b|ENCHAPE|MODULACION|\bDET\w* PISOS?\b"), ({"ARQ"}, r"DISTRIBUCION DE CIELOS", r"CIELO"),
    ({"ARQ"}, r"DETALLES DE CIELOS", r"\bDET\w*.*CIELO|CORTINERO"), ({"ARQ"}, r"COCINAS", r"COCINA"),
    ({"ARQ"}, r"CLOSET", r"CLOSET|VESTIER|CARPINTERIA"), ({"ARQ"}, r"DETALLES DE BANOS", r"\bBANOS?\b"),
    ({"ARQ"}, r"TALLER DE ASCENSOR", r"ASCENSOR"), ({"ARQ"}, r"PUNTOS FIJOS, ASCENSORES", r"PUNTOS? FIJOS?|\bCXA\b|FRONTIS"),
    ({"ARQ"}, r"ZONAS TECNICAS O ESPACIOS DE SERVICIO", r"\bDET\w*\b.*(?:TECNIC|SHUT|BASURA)"), ({"ARQ"}, r"DETALLES DE ESCALAS", r"DETALLE.*ESCAL|\bCXE\b"), ({"ARQ"}, r"PASAMANOS DE ESCALAS", r"PASAMANO|BARANDA|\bCXE\b"),
    ({"ARQ"}, r"PASAMANOS", r"PASAMANO|BARANDA"), ({"ARQ"}, r"LAGRIMALES", r"LAGRIMAL|CORTAGOTERA|\bCXF\b|\bDET\w* GENERALES"),
    ({"ARQ"}, r"NOMENCLATURAS DE SENALIZACION", r"SENALIZACION|NOMENCLATURA"),
    ({"ARQ"}, r"CUADRO DE AREAS", r"CUADRO.*AREA|\bCDA\b"), ({"ARQ"}, r"CUADRO DE PARQUEADEROS", r"CUADRO.*PARQUEAD|\bPARQ\b|\bCDA\b"),
    ({"ARQ"}, r"CUADRO DE CUARTOS UTILES", r"CUARTOS? UTIL|DEPOSITOS?"), ({"ARQ"}, r"FORMULARIO DE ESPECIFICACIONES", r"\bESPECIF(?:ICACION\w*)?\b|\bACABADOS\b"),

    ({"EST"}, r"PREDIMENSIONAMIENTO", r"\bPREDIM"), ({"EST"}, r"PLANO GENERAL", r"ESPECIFICACION|\bINDICE\b|NOTAS GENERALES"),
    ({"EST"}, r"UBICACION DE COLUMNAS O MUROS", r"LOC\w* ?(?:DE )?(?:MUR|COL)|\bCOLUMNAS\b(?!.*REF)"),
    ({"EST"}, r"PLANO DE DADOS", r"CABEZAL|\bDADOS?\b"),
    ({"EST"}, r"PLANO DE VIGAS DE CIMENTACION", r"VIGAS? ?(?:DE )?(?:CIM|FUND)|\bREF\w* ?VC\b"),
    ({"EST"}, r"PLANO DE FUNDACIONES", r"LOC\w* ?(?:DE )?(?:PILOTE|CABEZAL|PILA|ZAPATA)|MUROS Y ZAPATAS|CIMENTACION ?(?:PROFUNDA|SUPERFICIAL)|PL\w* ?(?:DE ?)?CIMENTACION|\bFUNDACIONES\b|LOC ?(?:PIL|CICLOPEO)"),
    ({"EST"}, r"LOSAS DE CUBIERTA", r"CUBIERTA|\bCUB\b|ROOF ?TOP"),
    ({"EST"}, r"LOSAS AEREAS", r"SECCION (?:DE )?LOSA|PLANTA.*(?:PISO|LOSA)|(?:PL|PLANO) ?(?:PISO|P\d+\b)|PLANTA ?DE ?PISO|\bPISO ?(?:TIPO|\d|MEZANINE|TERRAZA)|(?<!VIGAS )\bNIVEL ?\d"),
    ({"EST"}, r"DISENO ESTRUCTURAL DE ESCALAS|DETALLE DE ESCALERAS", r"ESCALERA|\bESCALAS\b"),
    ({"EST"}, r"MUROS DE CONTENCION", r"CONTENCION"), ({"EST"}, r"DESPIECE DE COLUMNAS", r"(?:DESP|REF)\w*.*(?:COLUMNA|\bCOL\b)"),
    ({"EST"}, r"DESPIECE DE FUNDACIONES", r"DES\w* ?(?:DE )?(?:CABEZAL|PILOTE|ZAPATA|PILA)|(?:DESP|REF)\w*.*(?:CIM|FUND)|REF ?PIL|\bREF\w* ?VC\b"),
    ({"EST"}, r"DESPIECE DE LOSAS", r"REFUERZO (?:INF|SUP)\w*|(?:DESP|REF)\w*(?!.*(?:CIM|FUND)).*(?:VIGA|VIGUETA|LOSA|NERVIO)|REFLOSA|\bREF ?(?:LOS|PISO)|\bREF\w* ?V[GT]\b|\bVIGAS (?:NIVEL|PISO)"),
    ({"EST"}, r"DESPIECE DE MUROS", r"(?:DESP|REF)\w*.*MURO"), ({"EST"}, r"PERGOLA", r"PERGOLA"),
    ({"EST"}, r"ASCENSOR", r"ASCENSOR|\bFOSO"), ({"EST"}, r"NO ESTRUCTURALES", r"(?<!DISE)NO ?EST(?:RUCTURAL\w*)?\b(?!RUCT)|\bMNE\b"),
    ({"EST"}, r"TORRE GRUA", r"GRUA"), ({"EST"}, r"MALACATE", r"MALACATE"), ({"EST"}, r"SILO", r"\bSILO"), ({"EST"}, r"ANCLAJE", r"ANCLAJE"),
    ({"EST"}, r"CERRAMIENTO", r"CERRAMIENTO"), ({"EST"}, r"ESTABILIZACION|PIEL DE CONCRETO|CONTRA IMPACTO", r"ESTABILIZ|TALUD|CONTRA ?IMPACTO"),
    ({"EST", "ESM"}, r"REVISION ESTRUCTURAL", r"REVISION|REVISOR"), ({"EST", "ESM"}, r"CANTIDADES", r"CANTIDAD|DESPIECE"),

    ({"ESM"}, r"PLANO GENERAL", r"(?:PLANO|PLANTA|SECCION) GENERAL|PASARELA|PUENTE"), ({"ESM"}, r"DISTRIBUCION DE ELEMENTOS", r"PLANTA|DISTRIBUCION|PASARELA|PUENTE"), ({"ESM"}, r"^SECCIONES", r"SECCION|\bCORTES?\b|PASARELA|PUENTE"),
    ({"ESM"}, r"RAMPAS", r"\bRAMPA"), ({"ESM"}, r"ESCALERAS", r"ESCALERA|\bESCALAS\b"),

    ({"GEO"}, r"TOPOGRAF", r"TOPOGRAF|LEVANTAMIENTO"), ({"GEO"}, r"SONDEOS", r"SONDEO|PERFORACION|\bLOC\w* ?(?:DE )?EXPLORACI"), ({"GEO"}, r"PLANO DE EXCAVACIONES", r"EXCAVACION"),
    ({"GEO"}, r"CONCEPTO PRELIMINAR|RECOMENDACION PRELIMINAR", r"PRELIMINAR|PREINFORME|CONCEPTO"), ({"GEO"}, r"GEOFISICA", r"GEOFISIC"),
    ({"GEO"}, r"ENSAYOS", r"ENSAYO|LABORATORIO"), ({"GEO"}, r"DESCRIPCION GEOLOGICA", r"GEOLOG"), ({"GEO"}, r"DRENES", r"\bDREN"), ({"GEO"}, r"ANCLAJES", r"ANCLAJE"),
    ({"GEO"}, r"INFORME DE GEOTECNIA", r"SUELOS|GEOTECN|\bIAUS\b|INFORME(?!.*TOPOG)"),

    ({"SSH"}, r"EVACUACION", r"EVACUACION|\bRUTAS?\b|^SENALIZACION|^(?:PLANTA )?NIVEL (?:SOTANO|\d)"), ({"SSH"}, r"EXTINTOR", r"EXTINTOR"), ({"SSH"}, r"PREDIMENSIONAMIENTO", r"PREDIMENS|VALIDACION"),
    ({"SSH"}, r"^INFORME DE SEGURIDAD HUMANA", r"INFORME|SEGURIDAD HUMANA"),

    ({"BIO"}, r"INFORME PARCIAL", r"INFORME|BIOCLIM|\bBI\b"), ({"BIO"}, r"INFORME DEFINITIVO", r"(?:INFORME|BIOCLIM).*(?:FINAL|DEFINITIV)"),
    ({"BIO"}, r"CONFORT TERMICO", r"TERMIC"), ({"BIO"}, r"AUDITIVO|ACUSTIC", r"ACUSTIC|RUIDO"), ({"BIO"}, r"ASOLEAMIENTO", r"ASOLEA|SOLAR"),
    ({"BIO"}, r"VENTILACION", r"VENTILACION"), ({"BIO"}, r"ILUMINACION NATURAL", r"ILUMINACION NATURAL"),

    ({"HSA"}, r"PREDIMENSIONAMIENTO ABASTOS", r"PREDIMENS|DIMENSIONAMIENTO|PREMISA"), ({"HSA"}, r"PREDIMENSIONAMIENTO DESAGUES", r"PREDIMENS.*DESAG|DESAG.*PREDIMENS|PREMISA"),
    ({"HSA"}, r"MEMORIAS.*ABASTOS", r"MEMORIA(?!.*DESAG)"), ({"HSA"}, r"MEMORIAS.*DESAGUES", r"MEMORIA(?!.*ABAST)"),
    ({"HSA"}, r"ISOMETRICO.*ABASTOS", r"ISOMETR(?!.*DESAG)"), ({"HSA"}, r"ISOMETRICO.*DESAGUES", r"ISOMETR(?!.*ABAST)"),
    ({"HSA"}, r"ABASTOS ESPACIOS TECNICOS", r"ABASTO.*(?:CUBIERTA|TERRAZA)|SUMINISTRO.*(?:CUBIERTA|TERRAZA)"), ({"HSA"}, r"ABASTOS ESPACIO DE BOMBAS|EQUIPOS DE BOMBEO Y", r"BOMBA|BOMBEO|EQUIPOS? DE PRESION|TANQUES? Y EQUIPOS"),
    ({"HSA"}, r"ABASTOS POR PISO", r"ABASTO|SUMINISTRO|POTABLE"), ({"HSA"}, r"IMPULSION", r"IMPULSION"), ({"HSA"}, r"DESAGUES CUBIERTA", r"DESAG.*(?:CUBIERTA|TERRAZA)|LLUVIAS.*CUBIERTA"),
    ({"HSA"}, r"DESAGUES DESVIOS", r"DESVIO"), ({"HSA"}, r"DESAGUES POR PISO", r"DESAG|SANITARI"), ({"HSA"}, r"BOMBEO DE DESAGUES", r"EYECTOR|BOMBEO.*DESAG"),
    (RED, r"PERFIL.*(ACUEDUCTO)", r"PERFIL.*ACUED"), (RED, r"PERFIL.*(RESIDUAL|LLUVIA)", r"PERFIL.*(?:ALCANT|RESID|LLUV)"),
    (RED, r"PLANO DE PLANTA RED|DISTRIBUCION EN URBANISMO", r"(?:URBAN|EXTERN).*(?:RED|ACUED|ALCANT|GAS|ABAST|DESAG)|(?:RED|ACUED|ALCANT|GAS|ABAST|DESAG).*(?:URBAN|EXTERN)"),
    (RED, r"UNIFILAR|DIAGRAMA", r"UNIFILAR|DIAGRAMA"), (RED, r"ISOMETRIC", r"ISOMETR"), ({"ELE"}, r"CORTE VERTICAL", r"VERTICAL|MONTANTE|ALIMENTADOR"), ({"TEL"}, r"CORTE VERTICAL", r"VERTICAL|MONTANTE|ACCESO Y DISTRIBUCION|ISOMETRICO RITEL"), ({"GAS"}, r"VERTICAL", r"VERTICAL|MONTANTE|LINEA MATRIZ"), (RED, r"VERTICAL", r"^(?!.*ROCIADOR).*(?:VERTICAL|MONTANTE)"),
    (RED, r"EMERGENCIA", r"EMERGENCIA"), (RED, r"DETALLES COMPLEMENTARIOS", r"DETALLE"), (RED, r"INFORME DE APANTALLAMIENTO", r"INFORME.*APANTALL|MEMORIA.*APANTALL"),
    (RED, r"APANTALLAMIENTO", r"APANTALL|PARARRAYO"), (RED, r"PUESTA A TIERRA", r"PUESTA A TIERRA|\bMALLA\b"), (RED, r"ALUMBRADO PUBLICO", r"ALUMBRADO"),
    (RED, r"PARQUEADERO", r"PARQUEAD|SOTANO"), (RED, r"CUBIERTAS", r"CUBIERTA|TERRAZA|\bCUB\b"), (RED, r"ESPACIO DE BOMBAS", r"BOMBA"),
    ({"ELE"}, r"CON EMPRESA PRESTADORA", r"\bREDES? (?:EPM|ENEL|CODENSA|EXTERN|EXTERIOR|DE MEDIA|MT\b)|MEDIA TENSION|OPERADOR DE RED"), ({"TEL"}, r"PRESTADOR DE SERVICIOS", r"PRESTADOR|CAMARA DE ENTRADA|RED EXTER"),
    (RED, r"ZONAS TECNICAS Y DE SERVICIO", r"PUNTOS? FIJOS?|ZONAS? (?:COMUN|TECNIC|DE SERVICIO)|CUARTOS? TECNIC"), ({"TEL"}, r"HABITACIONALES", PISOS + r"|\bAPTOS?\b|APARTAMENTO|INTERNA DE USUARIO|CITOFON|DISPERSION"),
    (RED, r"POR PISO|POR NIVEL|HABITACIONALES|UBICACION TIPICA|CONFIGURACION TIPICA", PISOS + r"|\bAPTOS?\b|APARTAMENTO|HABITACION(?:ES)?\b"),
    (RED, r"PREDIMENSIONAMIENTO", r"PREDIMENS|PREMISA|DESCRIPTIVA"), (RED, r"RETILAP", r"RETILAP"), (RED, r"PLANTA ELECTRICA", r"PLANTA ELECTRICA"),
    (RED, r"PROVISIONAL", r"PROVISIONAL"), (RED, r"EMPALME", r"EMPALME"), (RED, r"LEGALIZACION|SELLADO", r"LEGALIZ|SELLAD|APROBAD"),
    (None, r"DISENADOR", r"TARJETA|MATRICULA|CEDULA|VIGENCIA"), (None, r"MEMORIA", r"MEMORIA|NARRATIVA|\bCALCULOS?\b|INFORME DE DISENO"), ({"HSA", "GAS"}, r"ESPECIFICACIONES TEC\w+ EQUIPOS", r"FICHA|ESPECIFICACION|SOLICITUD DE (?:TANQUE|EQUIPO)"),
    (None, r"FICHAS|ESPECIFICACION|ESPECCIFICACION", r"FICHA|ESPECIFICACION|\bMATERIALES\b|DATA ?SHEET|CATALOGO"),
    (None, r"PRESUPUESTO", r"PRESUPUESTO|\bPPTO?\b|\bAPUS?\b"), (None, r"CUANTIFICACION|CANTIDADES", r"CANTIDAD|CUANTIFIC|\bMATERIALES\b|\bMAT\b"),
    ({"AMB"}, r"ARBOREO|FORESTAL", r"ARBORE|FORESTAL"), ({"AMB", "HID"}, r"FUENTES HIDRICAS", r"HIDRIC|QUEBRADA"), ({"AMB"}, r"RCD", r"\bRCD\b|ESCOMBRO"),
    ({"AMB"}, r"MANEJO AMBIENTAL", r"MANEJO AMBIENTAL|\bPMA\b"), ({"AMB"}, r"TRANSITO", r"TRANSITO|\bPMT\b"), ({"AMB"}, r"VECINDAD", r"VECINDAD"),
    ({"AMB", "HID"}, r"CAUCE", r"CAUCE"), ({"AMB", "HID"}, r"VERTIMIENTO", r"VERTIMIENTO"), ({"HID"}, r"HIDROLOGICO", r"HIDROLOG"),
    ({"VIA"}, r"PERFIL", r"PERFIL"), ({"VIA"}, r"PLANTA", r"PLANTA|\bVIAS?\b|\bVIAL\b"),
]

# ---------------------------------------------------------------- lectura del contenido
# Renglones que parecen el título de un plano o de un documento
TITULO = (r"^(?:\d+ )*(?:MEDIOS DE EVACUACION|RUTAS? DE EVACUACION|PLANTAS?|PLANOS?|CORTES?|SECCION(?:ES)?|FACHADAS?|ALZADOS?|DETALLES?|CUADROS?|DESPIECES?|INFORME|PREINFORME|MEMORIAS?|ISOMETRICOS?|DIAGRAMAS?|ESQUEMAS?|UNIFILAR|LOCALIZACION|UBICACION|"
          r"REFUERZO|ESTUDIO|CALCULOS?|PISO|NIVEL|PERFIL(?:ES)?|DISENO|REDES|RED|SISTEMA|INDICE|LISTADO|CANTIDADES|PRESUPUESTO|ESPECIFICACION(?:ES)?|COORDENADAS|DISTRIBUCION|SENALIZACION|SALIDAS|ILUMINACION|ALUMBRADO|"
          r"CANALIZACION|CITOFONIA|APANTALLAMIENTO|PUESTA A TIERRA|MALLA|LEVANTAMIENTO|TOPOGRAFIA|CERRAMIENTO|MAMPOSTERIA|MATRIZ|PREMISAS|NARRATIVA|SOLICITUD|VIABILIDAD|DISPONIBILIDAD|CONDICIONES|ANEXO|"
          r"SOTANO|SEMISOTANO|(?:PRIMER|SEGUNDO|TERCER|CUARTO|QUINTO) PISO|RUTAS? DE EVACUACION|EVACUACION|CIELOS?|TECHOS|ROOF ?TOP|AREAS|VENTANERIA|PUERTAS|VENTANAS|SOPORTES|ELEMENTOS NO ESTRUCTURALES)\b")
# Palabras sueltas del rótulo o de las notas, que no dicen de qué es el plano
VACIO = r"VERIFICAR CON|^PLANOS DE DETALLE ELECTRICOS|^(?:PLANOS?|PLANTAS?|DETALLES?|CORTES?|SECCION|DISENO|CALCULO|ESTUDIO|PISO|NIVEL|RED|SISTEMA|REFUERZO|PERFIL|LOCALIZACION|UBICACION|DISTRIBUCION|ANEXO|MALLA|CUADRO|PUERTAS|VENTANAS|FACHADA|CUBIERTA|TERRAZA|SOTANO|AREAS|TECHOS)(?: (?:N|NO|DE|DEL|[B-Z]))*$|^(?:CORTE|FACHADA|PLANTA)\b.*\bCU \d+$|\bXX+\b|^PISO TECHO$"
SUELTO = r"^(?:FACHADA|SOTANO|CUBIERTA|TERRAZA)$"                 # estas sí bastan si son el texto más grande
PISO_SOLO = r"^(?:PISO|NIVEL) (?:\d+|TIPO|TIPICO|TERRAZA\w*|CUBIERTA|MEZZ?ANINE)$"
DE_PISO = r"^(?:PLANTA|PISO|NIVEL(?! DE)|SOTANO|SEMISOTANO|MEZZ?ANINE|TERRAZA|DISTRIBUCION|(?:PRIMER|SEGUNDO|TERCER|CUARTO|QUINTO) PISO)\b(?!.*(?:ELECTRICAS?$|HIDROSANIT|ILUMINACION|CUBIERTA|URBAN|LOCALIZ|CIMENTACION|REFUERZO|GENERAL$))"

# Qué partes de un proyecto trae un archivo por dentro: un mismo plano puede tener varias. (componente, patrón del título)
COMPONENTES = [
    ("Plantas", r"^(?:PLANTAS?|PISO|NIVEL|SOTANO|SEMISOTANO|MEZZ?ANINE|TERRAZA|(?:PRIMER|SEGUNDO|TERCER|CUARTO|QUINTO) PISO)\b(?!.*(?:CUBIERTA|ROOF|TECHO|LOCALIZ|REFUERZO|CIMENT|FUNDACI))"), ("Planta de cubierta", r"^PLANTA.*(?:CUBIERTA|TECHO|ROOF)|^(?:CUBIERTA|TECHOS|ROOF ?TOP)"), ("Fachadas", r"^(?:FACHADA|ALZADO)"),
    ("Cortes y secciones", r"^(?:CORTE|SECCION)(?!.*VIAL)"), ("Sección vial", r"SECCION.*VIAL|PERFIL.*VIA"), ("Localización", r"^(?:LOCALIZACION|IMPLANTACION|PLANTA DE LOCALIZ)"), ("Detalles", r"^DETALLES?"), ("Cuadro de áreas", r"^CUADROS? (?:DE )?AREA"),
    ("Cuadro de puertas", r"CUADRO.*PUERTA"), ("Cuadro de ventanas", r"CUADRO.*VENTAN"), ("Pasamanos y barandas", r"PASAMANO|BARANDA"), ("Escaleras", r"ESCALERA|\bESCALAS\b"), ("Cielos", r"\bCIELOS?\b"), ("Acabados", r"ACABADO|ENCHAPE"), ("Carpintería", r"CARPINTER|CLOSET"), ("Baños y cocinas", r"\bBANOS?\b|COCINA"),
    ("Otros cuadros", r"^CUADROS?(?!.*(?:AREA|PUERTA|VENTAN|PASAMAN))"), ("Cimentación", r"CIMENTACI|FUNDACI|PILOTE|\bPILAS?\b|ZAPATA|CABEZAL"), ("Refuerzo y despieces", r"REFUERZO|DESPIECE"), ("Columnas y muros", r"COLUMNA|MUROS"), ("Isométricos", r"ISOMETRIC"), ("Diagramas y esquemas", r"UNIFILAR|DIAGRAMA|ESQUEMA"),
    ("Redes", r"^(?:REDES|RED|SISTEMA|SALIDAS|ILUMINACION|CANALIZACION)\b"), ("Memorias y cálculos", r"MEMORIA|CALCULO"), ("Especificaciones", r"ESPECIFICACI"), ("Cantidades y presupuesto", r"CANTIDAD|PRESUPUESTO"),
]
# Cuadros sin título: (título que se les da, encabezado, renglón que lo prueba, cuántos)
CUADROS = [("CUADRO DE PUERTAS", r"^PUERTAS?$", r"^PUERTAS? .*CANT", 2), ("CUADRO DE VENTANAS", r"^VENTANAS?$|^VENTANERIA$", r"^(?:VENTANA|VENTANERIA|VENTANAL) .*CANT", 1),
           ("CUADRO DE PASAMANOS", r"^(?:PASAMANOS|BARANDAS)\b", r"^(?:PASAMANOS|BARANDA) .*CANT", 1), ("CUADRO DE AREAS", r"^(?:CUADRO (?:DE )?)?AREAS\b", r"\d ?M ?2|\bM S2|\d M\b|AREA (?:NETA|CONSTRUIDA|BRUTA|TOTAL)", 4)]
# Lo que se dibuja en su propia capa o bloque: (entregable, qué es, patrón de capa o bloque, objetos mínimos)
DIBUJADO = [(r"DISTRIBUCION DE PUERTAS", "puertas", r"PUERTA|\bDOOR|FLUSH", 10), (r"DISTRIBUCION DE VENTANERIA", "ventanas", r"VENTAN|\bVENT\b|\bGLAZ|WINDOW", 10)]
# Títulos de otra especialidad dentro de un plano de arquitectura
AJENAS = {"VIA": r"SECCION.*VIAL", "ELE": r"ELECTRIC|ILUMINACION", "HSA": r"HIDROSANITARI|DESAGUE|ABASTO", "GAS": r"\bGAS\b", "SCI": r"CONTRA ?INCENDIO", "TEL": r"TELECOMUNIC|VOZ Y DATOS"}

# Rastros que confirman un entregable aunque el plano no traiga título: (hojas, entregable, patrón, cuántos distintos)
RASTROS = [
    ({"ARQ"}, r"PLANOS PRELIMINARES|ESPACIOS HABITACIONALES CON COTAS", r"ALCOBA|COCINA|\bBANO|\bHALL\b|LOBBY|\bSALA|COMEDOR|ASCENSOR|ESCALERA|HABITACION|ESTUDIO|BALCON|PARQUEADERO", 3),
    ({"ARQ"}, r"PLANTAS DE CUBIERTA", r"CUBIERTA|\bPEND\b|PENDIENTE|TEJA|IMPERMEAB", 2),
    ({"ARQ"}, r"CORTES GENERALES", r"^NIVEL (?:SOTANO )?\d+$", 5), ({"ARQ", "EST"}, r"COORDENADAS DE PILAS", r"\bNORTE\b|\bESTE\b|COORDENADA|^P(?:ILA)? ?\d+$", 4),
    ({"ARQ"}, r"LAGRIMALES", r"LAGRIMAL|CORTAGOTERA", 1), ({"ARQ"}, r"PASAMANOS", r"\bPASAM|BARANDA", 2), ({"ARQ"}, r"DETALLES DE ESCALAS", r"ANTIDESLIZANTE|MORTERO|ENCHAPE|\d+ ?CH\b", 2), ({"ARQ"}, r"PUNTOS FIJOS, ASCENSORES", r"ASCENSOR|FRONTIS|PARADA \d", 2),
    ({"EST"}, r"PLANO GENERAL", r"TRASLAPO|RECUBRIMIENTO|ESPECIFICACIONES|RESISTENCIA DEL? CONCRETO|\bF C\b", 2), ({"ESM"}, r".", r"\bIPE ?\d+|\bPTE ?\d+|\bHEA ?\d+|\bW ?\d+ ?X|PLANTA GENERAL|SECCION GENERAL|ESTRUCTURA METALICA", 2),
    ({"SSH"}, r"EXTINTOR", r"EXTINTOR|\bPQS\b|MULTIPROPOSITO|\bCO2\b", 1), ({"SSH"}, r"EVACUACION", r"EVACUACION|\bSALIDA\b|RECORRIDO|PUNTO DE ENCUENTRO", 2), (RED - {"HSA"}, r"ZONAS TECNICAS", r"\b(?:CTO|CUARTO)S? (?:DE )?(?:TECNICO|ELECTRICO|BASURAS?|TELECOM|BOMBAS)", 2),
    ({"EST"}, r"PLANO DE VIGAS DE CIMENTACION|DESPIECE DE FUNDACIONES", r"^V[CF] ?\d", 3), ({"EST"}, r"PLANO DE FUNDACIONES|PLANO DE DADOS|DESPIECE DE FUNDACIONES", r"^(?:PILAS?|PILOTE|CA|Z|DADO|ZAPATA) ?\d", 2),
    ({"EST"}, r"UBICACION DE COLUMNAS O MUROS|DESPIECE DE MUROS", r"^M \d+", 3), ({"EST"}, r"UBICACION DE COLUMNAS O MUROS|DESPIECE DE COLUMNAS", r"^C(?:OL\w*)? \d+(?! [A-Z]{4})", 3),
    ({"EST"}, r"LOSAS AEREAS|LOSAS DE CUBIERTA|DESPIECE DE LOSAS", r"^V[A-Z]? ?\d|\bLOSA|\bPLACA|VIGUETA|NERVIO|GRAFIL|\bREF (?:INF|SUP)", 3), ({"EST"}, r"ESCALAS|ESCALERAS", r"ESCALERA|HUELLA|CONTRAHUELLA|DESCANSO", 2),
    ({"ELE"}, r".", r"TOMACORRIENTE|LUMINARIA|TABLERO|CIRCUITO|INTERRUPTOR|ACOMETIDA|TRANSFORMADOR|\bAWG\b|\bKVA\b", 3), ({"TEL"}, r".", r"\bTDT\b|CITOFON|\bUTP\b|\bVOZ\b|\bDATOS\b|COAXIAL|FIBRA|\bRACK\b|\bSTRIP\b", 2),
    ({"GAS"}, r".", r"CALENTADOR|REGULADOR|MEDIDOR|ESTUFA|\bGAS\b", 2), ({"SCI"}, r".", r"ROCIADOR|GABINETE|SIAMESA|MONTANTE|HIDRANTE|SPRINKLER", 2), ({"DET"}, r".", r"DETECTOR|SIRENA|ESTACION MANUAL|ESTROB|PANEL DE", 2),
    ({"HSA"}, r".", r"\bPVC\b|\bBAN\b|\bBALL\b|SANITARI|LAVAMANOS|AGUA (?:FRIA|POTABLE|CALIENTE)|\bSIFON|TRAGANTE|CONTADOR", 3), ({"MEC"}, r".", r"\bDUCTO|REJILLA|EXTRACTOR|\bCFM\b|VENTILADOR|DIFUSOR", 2),
]

# Pieza que el maestro pide en un modelo -> objetos IFC que la demuestran, o palabra en el nombre del objeto
PIEZAS = [
    (r"IMPERMEAB", None, r"IMPERMEAB|MANTO"), (r"RECUBRIM|MORTERO|ENCHAPE|ACABADOS? DE PISO", None, r"REVOQUE|ESTUCO|PINTURA|MORTERO|ENCHAPE|ACABADO|CERAMIC|PORCELAN|PANETE|LAMINADO|BALDOSA"),
    (r"TOPOG|TOPOSOLID", r"IFCGEOGRAPHICELEMENT", r"TOPO|TERRENO"), (r"VEGETAC", None, r"ARBOL|VEGETA|TREE|JARDIN"), (r"PLATAFORMA|^VIAS|HUELLAS", r"IFCSLAB", None), (r"CERRAMIENTO", r"IFCRAILING", r"CERRAMIENTO|REJA|MALLA"), (r"LOGISTICA", None, r"GRUA|CAMPAMENTO|MALACATE|SILO"),
    (r"CIELO", r"IFCCOVERING", r"CIELO|CEILING"), (r"TECHO|CUBIERTA", r"IFCROOF", r"CUBIERTA|TECHO|ROOF|TEJA"), (r"ZOCALO", None, r"ZOCALO|GUARDAESCOBA"), (r"VENTANA", r"IFCWINDOW$|IFCCURTAINWALL", None), (r"PUERTA", r"IFCDOOR$", None), (r"DIVISION|MUROS EN CONCRETO|CONTENCION", r"IFCWALL", None),
    (r"PASAMANO", r"IFCRAILING", None), (r"CARPINTERIA", r"IFCFURN", r"CARPINT|CLOSET|MUEBLE"), (r"MOBILIARIO|MUEBLE", r"IFCFURN", r"MUEBLE|MOBILIARIO|BANCA"),
    (r"FUNDACION", r"IFCFOOTING|IFCPILE", r"PILOTE|\bPILA|ZAPATA|CABEZAL|\bDADO|CIMENT|FUNDAC|\bV[CF]\b"), (r"LOSA", r"IFCSLAB", None), (r"VIGA", r"IFCBEAM", None), (r"ESCALERA", r"IFCSTAIR|IFCRAMP", None), (r"COLUMNA|PANTALLA", r"IFCCOLUMN|IFCWALL", None),
    (r"DUCTO", r"IFCDUCT", r"DUCT"), (r"TUBERIA|CABLEADO", r"IFCFLOWSEGMENT|IFCPIPESEGMENT|IFCCABLE\w*SEGMENT", r"TUBER|PIPE|CONDUIT"), (r"ACCESORIO", r"IFC(?:FLOW|PIPE|DUCT|CABLECARRIER)FITTING|IFCVALVE|IFCFLOWCONTROLLER", None),
    (r"BANDEJA", None, r"BANDEJA|CABLE TRAY"), (r"TOMACORRIENTE", r"IFCOUTLET", r"\bTOMA|OUTLET|RECEPTACLE"), (r"^ILUMINACION", r"IFCLIGHTFIXTURE", r"LUMINARIA|LIGHT|LAMPARA"), (r"SUICHE|CONTROL", r"IFCSWITCHINGDEVICE|IFCELECTRICDISTRIBUTION", r"SUICHE|INTERRUPTOR|SWITCH|TABLERO"),
    (r"ROCIADOR", None, r"ROCIADOR|SPRINKLER"), (r"GABINETE", None, r"GABINETE|CABINET"), (r"DETECCION", r"IFCSENSOR", r"DETECTOR|SMOKE|HUMO"), (r"ALARMA|SEGURIDAD", r"IFCALARM", r"ALARMA|SIRENA|ESTROB|CAMARA"), (r"SENALIZ", None, r"\bSENAL|\bSIGN"), (r"HIDRANTE", None, r"HIDRANTE|SIAMESA"),
    (r"CAJAS", None, r"\bCAJA|\bBOX\b"), (r"CUELGA", None, r"SOPORTE|CUELGA|HANGER"), (r"EQUIPO|APARATO", r"IFCFLOWTERMINAL|IFCSANITARYTERMINAL|IFCPUMP|IFCTANK|IFCFLOWMOVINGDEVICE|IFCUNITARYEQUIPMENT", r"BOMBA|TANQUE|EQUIPO"), (r"RED CONTRA", r"IFCFLOWSEGMENT|IFCPIPESEGMENT", None),
]

# ---------------------------------------------------------------- documentos: qué son por lo que traen, no por cómo se llaman
# Fila del maestro -> clase de documento que la cubre
FILA_DOC = [("coordinacion", r"RECOMENDACIONES A RED"), ("predimensionamiento", r"PREDIMENSIONAMIENTO"), ("presupuesto", r"PRESUPUESTO"), ("cantidades", r"CUANTIFICACION|^CANTIDADES"), ("memoria", r"^MEMORIAS?\b(?!.*(?:NO ESTRUCTURAL|SOPORTES|RITEL))")]
# Renglones que solo trae una memoria de cálculo
CALCULO = r"\bCALCULOS?\b|CAUDAL|PERDIDAS|DERIVAS|ESPECTRO|DISENO DE (?:VIGAS|COLUMNAS|CIMENTACI|LOSAS)|ANALISIS DE CARGAS|CARGAS? (?:INSTALADA|TERMICA|MUERTA|VIVA|TOTAL)|FACTOR DE (?:DEMANDA|COINCIDENCIA|SEGURIDAD)|NUMERO DE REYNOLDS|REGULACION DE TENSION|CORTOCIRCUITO|DIMENSIONAMIENTO|HIDROACUMULADOR|POTENCIA"
# De qué trata cada capítulo, para la memoria que reúne varias disciplinas: (hoja, palabra que distingue la fila, patrón)
TEMAS = [("HSA", "ABASTOS", r"AGUA POTABLE|\bABASTOS?\b|ABASTECIMIENTO|HIDROACUMULADOR"), ("HSA", "DESAGUES", r"AGUAS? (?:RESIDUAL|LLUVIA|NEGRA)|DESAGUE|RESIDUALES|POZO EYECTOR|DE LLUVIAS"), ("GAS", "", r"\bRED(?:ES)? DE GAS|SUMINISTRO DE GAS|GAS NATURAL|\bGAS Y\b"), ("SCI", "", r"CONTRA ?INCENDIO|ROCIADOR|\bRCI\b"),
         ("DET", "", r"SISTEMA DE DETECCION"), ("ELE", "", r"INSTALACIONES ELECTRICAS|DISENO ELECTRICO|CUADROS? DE CARGA|CORTOCIRCUITO"), ("TEL", "", r"TELECOMUNICACION|\bRITEL\b"), ("AAC", "", r"AIRE ACONDICIONADO|CARGA TERMICA"), ("EST", "", r"DISENO DE (?:VIGAS|COLUMNAS)|\bDERIVAS\b"), ("GEO", "", r"GEOTECN|CAPACIDAD PORTANTE")]
# Filas complementarias que se proponen cuando el maestro no tiene dónde poner el archivo: (nombre, patrón en nombre, rótulo o primeros títulos, solo planos)
# Permisos y disponibilidades, casi siempre escaneados: (hoja, parte del nombre de la fila, cómo se reconoce al comienzo del documento)
TRAMITES = [
    ("AMB", "APROVECHAMIENTO FORESTAL", r"APROVECHAMIENTO FORESTAL|TALA DE ARBOLES"), ("AMB", "OCUPACION DE CAUCE", r"OCUPACION DE CAUCE"), ("AMB", "PERMISO DE VERTIMIENTOS", r"VERTIMIENTOS?\b"),
    ("AMB", "AGUAS SUBTERRANEAS", r"AGUAS SUBTERRANEAS"), ("AMB", "CONECTIVIDAD ECOLOGICA", r"CONECTIVIDAD ECOLOGICA"), ("AMB", "AHUYENTAMIENTO", r"AHUYENTAMIENTO|RESCATE DE FAUNA"),
    ("EXT", "DISPONIBILIDAD DE ACUEDUCTO", r"DISPONIBILIDAD.{0,80}(?:ACUEDUCTO|ALCANTARILLADO)"), ("GAS", "DISPONIBILIDAD DEL SERVICIO DE GAS", r"DISPONIBILIDAD.{0,60}\bGAS\b|VIABILIDAD.{0,60}\bGAS\b"),
    ("EXT", "CONEXION PROVISIONAL ACUEDUCTO", r"PROVISIONAL.{0,40}ACUEDUCTO"), ("EXT", "CONEXION PROVISIONAL ALCANTARILLADO", r"PROVISIONAL.{0,60}ALCANTARILLADO"), ("ELE", "PERMISO CONEXIONES PROVISIONALES", r"PROVISIONAL.{0,40}(?:ENERGIA|ELECTRIC)"),
]
CONCEDE = r"\b(?:SE )?(?:OTORG|CONCED|AUTORIZ|APRUEB|APROB|CERTIFIC|EXPID)\w*"
PROPUESTAS = [
    ("Licencia de construcción o urbanismo: acto del curador", r"#LICENCIA", False),
    ("Informe de coordinación BIM e interferencias", r"INFORME DE COORDINACION|INCIDENCIAS?\b|INTERFERENCIAS", False), ("Observaciones y revisiones entre disciplinas", r"OBSERVACIONES (?:A|AL|DE|EST|ARQ|MEP|ELE)\b|^OBSERVACIONES \w", False),
    ("Lineamientos de diseño del operador o del cliente", r"LINEAMIENTOS?\b", False), ("Requerimientos de entrada para el diseño", r"REQUERIMIENTOS? (?:PARA|DE) DISENO", False),
    ("Propuesta de ubicación de equipos", r"UBICACION (?:DE )?(?:UNIDADES|EQUIPOS|CONDENSADOR)", False), ("Cuadros de carga por tablero", r"CUADROS? DE CARGAS?", True),
]

# ---------------------------------------------------------------- qué tipo de información trae un archivo
# (tipo, extensiones que ya lo dicen). Lo que no esté aquí se decide por nombre, contenido y carpeta.
TIPO_EXT = [
    ("Modelo de información (BIM)", r"rvt|ifc|nwc|nwd|skp|3dm|pln|dgn|trb"), ("Modelo de cálculo estructural", r"edb|e2k|ebk|sdb|s2k|fdb|f2k|safe|\$et|\$2k"),
    ("Plantilla o familia", r"rte|rfa|rft|dwt|dyn"), ("Foto o imagen", r"jpe?g|png|heic|tiff?|bmp|gif|webp|svg|psd"), ("Video", r"mp4|mov|avi|mkv"),
    ("Datos topográficos o geográficos", r"gpkg|shp|dbf|prj|kmz|kml|qgz|qgs|tfw|geojson|las|laz|rcp|e57|obs|nav|\d\d[ong]|crd|qmd"), ("Programación o cronograma", r"mpp|mpt|xer|pp"),
    ("Paquete comprimido, sin abrir", r"zip|rar|7z"), ("Correo", r"msg|eml"), ("Archivo del sistema, sin información", r"ini|tmp|log|bak|dwl2?|err|ico|gpkg-(?:journal|wal|shm)|qix|cpg|shx|pcp|ctb|stb|lnk|db"),
]
# (tipo, patrón). Se prueba en este orden contra el nombre; si no dice, contra los títulos y primeros renglones; y por último contra la carpeta.
TIPOS = [
    ("Formato de entregables o seguimiento", r"ENTREGABLES ?MINIMOS|AVANCE ?DE ?PROYECTO|CHECK ?LIST|LISTA DE CHEQUEO|DERROTERO|SEGUIMIENTO ?BIM|\bBEP\b|\bEIR\b|MANUAL DE ESTILO|PLANTILLA|\bTO ?DO\b"),
    ("Pago, factura o anticipo", r"FACTURA|\bPAGOS?\b|ANTICIPO|CUENTA DE COBRO|COMPROBANTE|CORTE DE OBRA|ACTA DE (?:PAGO|LIQUIDACION)"),
    ("Contrato u orden de compra", r"CONTRATO|\bCONT \d+|ORDEN DE (?:COMPRA|SERVICIO|TRABAJO)|\bOTROSI\b|POLIZA|MINUTA"),
    ("Cotización u oferta", r"COTIZACI|OFERTA|PROPUESTA (?:ECONOMICA|COMERCIAL)|CUADRO COMPARATIVO|\bCUAC \d+|LICITACION"),
    ("Acta o bitácora", r"\bACTAS?\b|BITACORA|COMITE|MEMORANDO"),
    ("Ensayo o control de calidad", r"ENSAYO|LABORATORIO|CILINDROS?|RESISTENCIA A LA COMPRESION|ROTURA|DENSIDAD(?:ES)? (?:DE|EN)|CONTROL DE CALIDAD|NO CONFORMIDAD|PRUEBAS? DE|CALIBRACION|LIBERACION|PROTOCOLO"),
    ("Licencia o trámite", r"LICENCIA|RESOLUCION \d|CURADURIA|RADICACION|PERMISO|APROVECHAMIENTO FORESTAL|OCUPACION DE CAUCE|VERTIMIENTOS|MANEJO DE TRANSITO|EXPENSAS|USO DEL? SUELO|CONCEPTO DE NORMA|ESTRATO|NOMENCLATURA PREDIAL"),
    ("Servicios públicos: disponibilidad o aprobación", r"DISPONIBILIDAD|DISPONIB\b|VIABILIDAD|FACTIBILIDAD|CONDICIONES DE SERVICIO|PUNTO DE CONEXION|CARTA APROBACION|APROBACION DEL? (?:PRESTADOR|OPERADOR)"),
    ("Documento legal o de la empresa", r"\bRUT\b|CAMARA DE COMERCIO|CEDULA|MEMORIAL|COPNIA|CURRICULUM|HOJA (?:DE )?VIDA|IMPUESTO|\bCTL\b|CERTIFICACION|TARJETA PROFESIONAL|MATRICULA|\bPODER(?:ES)?\b|ESCRITURA|CERTIFICADO DE TRADICION|TRADICION Y LIBERTAD|CERTIFICADO|DECLARO CONOCER|\bDC \w+ V|NOMINA|SEGURIDAD SOCIAL"),
    ("Revisión, observaciones o incidencias", r"INCIDENCIA|OBSERVACIONES|INFORME (?:\w+ ){0,3}DE REVISION|INFORME REVISION|RESPUESTA|INTERFERENCIA|ACLARACION|INFORME V \d|INFORME FINAL DE REVISION|REVISION ESTRUCTURAL|RECOMENDACION"),
    ("Programación o cronograma", r"CRONOGRAMA|PROGRAMACION|PROGRAMA DE OBRA|PLANEACION|GANTT"),
    ("Cuadro de áreas", r"AREAS?(?! COMUNES? \w+ DETALLE)(?: \w+){0,3} (?:GENERAL|GRAL|CONSTRUIDA|VENDIBLE)|CUADROS? (?:DE )?AREAS?|\bAREAS\b|^CA [A-Z]+ ?\d* V \d"),
    ("Índice o listado de planos", r"LISTADO DE PLANOS|INDICE DE PLANOS|\bLP \w+ V|\bINDICE\b"),
    ("Memoria de cálculo", r"MEMORIAS?\b|\bMEM\b|CAUDALES|\bMEM ?CALC\w*|CALCULOS?|CARGAS? (?:DE CIMENTACION|ELECTRICAS)|PROYECCION DE CARGAS|PREDIMENS|POTENCIAS|NARRATIVA|PARAMETROS DE DISENO"),
    ("Presupuesto o costos", r"PRESUPUESTO|\bPPTO\b|\bAPUS?\b|PARETO|COSTOS?|UNITARIOS|\bV UNITARIO\b|VALOR UNITARIO"),
    ("Cantidades de obra", r"CANTIDAD(?:ES)?|CUANTIFIC|\bMATERIALES\b|\bMAT\b|ACCESORIOS RED|DESPIECE"),
    ("Especificación o ficha técnica", r"ESPECIFICACI|FICHA|\bE T\b|SUBMITTAL|CATALOGO|MANUAL|LINEAMIENTOS|REQUERIMIENTOS?|PREMISAS|ACABADOS|\bSUBCJ\b|\bFT\b|TECHNICAL|SPECIFICATIONS?|DATA ?SHEET|SOLICITUD DE (?:TANQUE|EQUIPO)|SOL(?:I|ICI)? ?(?:TANQUE|EQUIPO)"),
    ("Estudio de suelos o geotecnia", r"ESTUDIO DE SUELOS|ESTUDIO SUELOS|GEOTECN|\bI?AUS\b|SONDEO|EXPLORACION (?:DEL SUBSUELO|INDIRECTA)"),
    ("Topografía", r"TOPOGRAF|ALTIMETR|LEVANTAMIENTO|RINEX|GEODES|POLIGONAL|NIVELACION"),
    ("Informe o estudio técnico", r"INFORMES?|ESTUDIO|DIAGNOSTICO|ANALISIS|BIOCLIMATIC|REPORTE|SEGURIDAD HUMANA|\bRI \d+ \d+"),
    ("Comunicación, carta o remisión", r"REMISION|\bCARTA\b|OFICIO|COMUNICADO|\bENVIO\b|CIRCULAR|SENORES|ESTIMADOS|APRECIADOS|\bASUNTO\b|\bREF\b(?=.*PROYECTO)|\bCE \d\d \d+"),
    ("Material comercial o de referencia", r"BROCHURE|REFERENTE|RENDER|COMERCIAL|PRESENTACION|MOODBOARD"),
]
# No son entregables de diseño: se dice qué son, no se piden clasificar y sus títulos no prueban nada
AJENOS = {"Pago, factura o anticipo", "Contrato u orden de compra", "Cotización u oferta", "Acta o bitácora", "Documento legal o de la empresa", "Programación o cronograma", "Comunicación, carta o remisión",
          "Foto o imagen", "Correo", "Material comercial o de referencia", "Formato de entregables o seguimiento", "Plantilla o familia"}
# Lo que no cubre un entregable también queda clasificado. Lo que no esté aquí es plano (esencial), modelo (parte integral) o documento (complemento).
CLASES = {"Administrativo": {"Pago, factura o anticipo", "Contrato u orden de compra", "Cotización u oferta", "Acta o bitácora", "Documento legal o de la empresa", "Comunicación, carta o remisión", "Correo"},
          "Documento de obra": {"Ensayo o control de calidad", "Programación o cronograma"}, "Licencia o trámite": {"Licencia o trámite", "Servicios públicos: disponibilidad o aprobación"},
          "Referencia": {"Foto o imagen", "Video", "Material comercial o de referencia"},
          "Gestión del proyecto": {"Formato de entregables o seguimiento", "Plantilla o familia", "Índice o listado de planos", "Paquete comprimido, sin abrir", "Archivo del sistema, sin información"}}
TIPO_CARPETA = [("Acta o bitácora", r"\bACTAS?\b"), ("Contrato u orden de compra", r"CONTRATOS?"), ("Presupuesto o costos", r"PRESUPUESTO|\bPPTO\b|CONTROL DE COSTOS"), ("Cotización u oferta", r"COTIZACION"), ("Programación o cronograma", r"CRONOGRAMA|PROGRAMACION"),
    ("Ensayo o control de calidad", r"\bCALIDAD\b"), ("Memoria de cálculo", r"MEMORIAS?"), ("Cantidades de obra", r"CANTIDADES"), ("Especificación o ficha técnica", r"ESPECIFICACION|FICHAS? TECNICA|RETILAP"), ("Comunicación, carta o remisión", r"REMISION"),
    ("Cuadro de áreas", r"\bAREAS\b"), ("Estudio de suelos o geotecnia", r"SUELOS|\bGEO\b"), ("Topografía", r"\bTOP\b|TOPOGRAF"), ("Licencia o trámite", r"LICENCIA|CURADURIA"), ("Documento legal o de la empresa", r"LEGALES"), ("Material comercial o de referencia", r"REFERENTES|RENDERS|IMAGENES")]

# ---------------------------------------------------------------- lo que se sugiere aunque ni el nombre ni los títulos basten
# (disciplina del archivo, hoja y entregable, patrón del nombre o de la ruta, por qué)
PROBABLES = [
    ("SSH", "ELE", r"ILUMINACION DE EMERGENCIA", r"\b(?:SHS|SSH)\b", "Las luces de emergencia suelen ir en el plano de seguridad humana; crúzalo con el plano eléctrico"),
    ("EST", "EST", r"FOSO|DADOS", r"FUNDACI|CIMENTACI", "Suele venir en el plano de fundaciones; confirma que traiga el detalle"),
]
# Cuando la fila no tiene archivo propio, qué otro archivo la cubre: (hojas, entregable, clase, disciplinas del archivo, nombre del archivo, por qué, si se suma aunque la fila ya tenga archivo)
SUSTITUTOS = [
    ({"SSH"}, r"EVACUACION|EXTINTOR", "plano", {"SSH"}, r"^(?!.*(?:ISOMETR|DETALLE|\bRCI\b|\bGAS\b|SUMINISTRO|DESAG)).*\b(?:SHS|SSH)\b", "El plano general de seguridad humana trae rutas, señalización y extintores", False),
    ({"SSH"}, r"EVACUACION", "plano", {"ARQ"}, r"\bSH NIVEL", "SH en el nombre es seguridad humana", False),
    ({"DET", "SCI"}, r"CORTE VERTICAL", "plano", None, r"ISOMETR", "El isométrico sirve de referente. Recomendación: pedir también el corte vertical", False),
    ({"ELE"}, r"CORTE VERTICAL", "plano", None, r"UNIFILAR", "El unifilar sirve de referente. Recomendación: pedir también el corte vertical", False),
    ({"HSA"}, r"IMPULSION", "plano", None, r"TANQUES? Y EQUIPOS", "El detalle de tanques y equipos trae la red de impulsión", False),
    ({"HSA"}, r"DESAGUES DESVIOS", "plano", None, r"DESAG.*(?:PISO|NIVEL) 0?1\b", "Los desvíos van en la planta de desagües de los primeros pisos", False),
    ({"HSA"}, r"ESPECIFICACIONES TEC\w+ EQUIPOS", "documento", None, r"\bSOLI?(?:CITUD)? ?(?:EQUIPO|TANQUE)", "La solicitud de equipos o tanques describe lo que se especifica", True),
    ({"HSA"}, r"PREDIMENSIONAMIENTO", "documento", None, r"\bBOD\b|BASES DE DISENO", "Son las bases de diseño (BOD)", True),
    ({"EST"}, r"^PLANO GENERAL", "plano", None, r"NO ESTRUCTURAL|NOTAS GENERALES|\bINDICE\b", "El plano general es el índice o el plano final de elementos no estructurales", False),
    ({"ARQ"}, r"BUITRONES", "plano", {"ARQ"}, r"BUITRON", "Muestra la asignación de buitrones", True),
    ({"GAS"}, r"DISTRIBUCION DE GAS", "plano", None, r"\bURBANISMO\b", "Muestra la red de gas que llega a la torre desde el urbanismo", True),
]
# Filas que se dan por cubiertas con los archivos de otra fila de la misma hoja: (hojas, entregable, fila de la que toma, por qué)
EQUIVALENTES = [
    (None, r"^PRESUPUESTO", r"^(?:CUANTIFICACION|CANTIDADES)", "Hay cantidades, que valen como presupuesto. Lo ideal es el presupuesto con APU"),
    (None, r"^(?:CUANTIFICACION|CANTIDADES)", r"^PRESUPUESTO", "El presupuesto trae las cantidades"),
    ({"GEO"}, r"^(?:DESCRIPCION GEOLOGICA|CONCEPTO PRELIMINAR|RECOMENDACION PRELIMINAR)", r"^INFORME DE GEOTECNIA", "Va dentro del informe de geotecnia; no exige un archivo aparte"),
    ({"ARQ"}, r"LICENCIA DE CONSTRUCCION", r"^PLANTA|FACHADA|^CORTE|^SECCION", "Se toman los planos arquitectónicos mientras se separan los de licencia"),
]
# Filas que no restan si no hay archivo. Una persona puede volver a exigirlas.
RECOMENDABLES = [
    (None, r"DETALLES COMPLEMENTARIOS PARA INSTALACION", "Recomendable: puede venir en los planos generales"),
    (None, r"^DOCUMENT\w+ DE(?:L)? DISENADOR", "Recomendable: documentos del diseñador"),
    (None, r"^FICHAS Y ESPECIFICACION|^ESPECIFICACIONES TEC\w+ EQUIPOS", "Recomendable: fichas y especificaciones"),
    ({"ELE"}, r"ESPECIFICACION DE PLANTA ELECTRICA", "Recomendable: no siempre hay planta eléctrica"),
    ({"ELE", "SSH"}, r"^PRESUPUESTO", "Recomendable en esta disciplina"),
    ({"ARQ"}, r"TALLER DE ASCENSOR", "Lo entrega el proveedor del ascensor"),
    ({"SCI"}, r"UNIFILAR", "El diagrama unifilar no aplica a la red contra incendios"),
    ({"ELE"}, r"EMERGENCIA ESPACIOS HABITACIONALES", "La iluminación de emergencia no aplica dentro de los espacios habitacionales"),
]
# Filas que solo se exigen si el proyecto las pide: (hoja, entregable, clase de archivo donde se busca, si basta un texto o debe ser un título, qué lo delata, cómo se dice)
SI_SE_MENCIONA = [
    ("GEO", r"DRENES", "documento", "texto", r"(?:RECOMIEND|REQUIER|NECESARI|DEBE|DEBERA|REALIZAR|INSTALAR|CONSTRUIR|COLOCAR|PREVER|DISPONER|IMPLEMENTAR|PROYECTA)\w*\b.{0,80}\b(?:DREN(?:ES)?|LLORADEROS?)\b|\bDREN(?:ES)? (?:SUB)?HORIZONTAL|\b(?:DREN(?:ES)?|LLORADEROS?)\b.{0,60}(?:RECOMIEND|REQUIER|NECESARI|DEBE|DEBERA|REALIZAR|INSTALAR|CONSTRUIR|COLOCAR|PREVER|DISPONER|IMPLEMENTAR|PROYECTA)", "que el estudio de suelos pida drenes"),
    ("GEO", r"GEOFISICA", "documento", "texto", r"(?:RECOMIEND|REQUIER|NECESARI|DEBE|DEBERA|REALIZAR|INSTALAR|CONSTRUIR|COLOCAR|PREVER|DISPONER|IMPLEMENTAR|PROYECTA)\w*\b.{0,80}(?:GEOFISIC|REFRACCION SISMICA|\bMASW\b)|(?:GEOFISIC|REFRACCION SISMICA|\bMASW\b).{0,60}(?:RECOMIEND|REQUIER|NECESARI|DEBE|DEBERA|REALIZAR|INSTALAR|CONSTRUIR|COLOCAR|PREVER|DISPONER|IMPLEMENTAR|PROYECTA)", "que el estudio de suelos pida geofísica"),
    ("EST", r"^PLANO DE DADOS", "plano", "título", r"\bDADOS?\b|CABEZAL", "dados en los títulos de los planos estructurales"),
    ("EST", r"MUROS DE CONTENCION", "plano", "título", r"CONTENCION", "muros de contención en los títulos de los planos estructurales"),
    ("EST", r"DESPIECE DE COLUMNAS", "plano", "título", r"(?:DESPIECE|CUADRO|REFUERZO|LOCALIZACION|PLANTA|SECCION\w*|DETALLES?)(?: \w+){0,2} COLUMNAS?\b(?! O MURO)|^COLUMNAS?\b(?! (?:O|Y) MURO)", "planos de columnas: la torre parece ser de muros"),
    ("ARQ", r"CUARTOS UTILES", "plano", "texto", r"CUARTOS? UTIL|\bUTILES\b|\bDEPOSITOS?\b", "cuartos útiles en los planos de arquitectura"),
]
# Filas de detalle que se cumplen si el contenido de otro archivo lo trae: (hojas, entregable, nombre o tipo del archivo, textos que deben estar todos, cómo se dice)
DENTRO = [
    ({"ELE"}, r"INFORME DE APANTALLAMIENTO", r"MEMORIA|INFORME", (r"(?:CALCULO|DISENO).{0,30}PUESTA A TIERRA", r"RAYOS|APANTALLAMIENTO"), "La memoria trae puesta a tierra y protección contra rayos"),
    ({"ELE"}, r"INFORME DE RETILAP", r"MEMORIA|INFORME", (r"(?:CALCULOS?|DISENO|ESTUDIO|INFORME)(?: \w+){0,3} (?:ILUMINACION|LUMINOTECNIC\w*|FOTOMETRIC\w*|RETILAP)",), "La memoria trae el cálculo de iluminación"),
    ({"ELE"}, r"INFORME DE ALUMBRADO PUBLICO", r"MEMORIA|INFORME", (r"(?:CALCULOS?|DISENO|ESTUDIO|INFORME)(?: \w+){0,3} ALUMBRADO PUBLICO",), "La memoria trae el diseño de alumbrado público"),
    ({"ELE"}, r"ANALISIS DE RIESGO CONTRA RAYOS", r"MEMORIA|INFORME", (r"RIESGO.{0,20}RAYOS", r"RIESGOS?.{0,20}ELECTRICO"), "La memoria trae los dos análisis de riesgo"),
    ({"ELE"}, r"EMERGENCIA DE CUBIERTAS", r"CUBIERTA", (r"(?:LUMINARIA|LAMPARA|LUZ|ILUMINACION)\w*.{0,15}EMERGENCIA",), "El plano eléctrico de cubierta muestra luminarias de emergencia"),
    ({"HSA"}, r"BOMBEO DE DESAGUES", r"MEMORIA|INFORME", (r"(?:BOMB|EYECTOR|EYECCION).{0,50}(?:RESIDUAL|DESAG|LLUVIA)|(?:RESIDUAL|DESAG|LLUVIA).{0,50}(?:BOMB|EYECTOR)",), "La memoria sustenta el bombeo de desagües"),
]
# Un PDF con uno de estos nombres es un documento, aunque la hoja sea grande
DOC_NOMBRE = r"MEMORIA|INFORME|ESPECIFICACION|PRESUPUESTO|\bCANTIDADES\b|CATALOGO|FICHAS? TECNICA|\bCARTA\b|OFICIO|\bACTA\b|COTIZACION|CERTIFICA|MANUAL|DATA ?SHEET|BROCHURE"
# La carpeta de fichas o ensayos manda sobre lo que se lea adentro
CARPETA_MANDA = [("Especificación o ficha técnica", r"FICHAS? TECNICA|CATALOGO"), ("Ensayo o control de calidad", r"\bENSAYOS?\b|LABORATORIO")]
SIN_ACABADOS = r"^DETALLES (?:DE COCINAS|DE ACABADOS DE CARPINTERIA|DE PASAMANOS.*HABITACIONAL|O RECOMENDACIONES DE NOMENCLATURAS.*HABITACIONAL)"
VIS = r"RESIDENCIAL VI[SP]\b|(?:PROYECTO|VIVIENDA) VI[SP]\b|INTERES SOCIAL|OBRA GRIS|SIN ACABADOS"
# Filas que dependen de que el proyecto tenga ese espacio: (hojas o None, entregable, qué lo delata en plantas y títulos, cómo se dice)
CONDICIONADAS = [(None, r"PARQUEADERO", r"PARQUEAD|\bCELDAS?\b|\bPARQ\b|\bMOTOS?\b", "parqueaderos"), ({"ESM"}, r"RAMPAS", r"\bRAMPA", "rampas metálicas"), ({"ESM"}, r"ESCALERAS", r"ESCALERA|\bGRADAS\b", "escaleras metálicas")]
