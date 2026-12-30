"""Entregables mínimos: arma el Excel de un proyecto desde el maestro y lo diligencia con los archivos de Trimble."""
import copy, json, re, unicodedata
from collections import defaultdict
import openpyxl
from openpyxl.formatting.rule import Rule
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter as letra
from openpyxl.worksheet.datavalidation import DataValidation
from catalogo import AJENAS, AJENOS, CARPETAS, COMPLEMENTOS, DE_URBANISMO, CONDICIONADAS, ESPACIOS, MENCIONES, MEP, OPCIONALES, PISOS, PROBABLES, RASGOS, REGLAS, ZONAS, SUSTITUTOS, EQUIVALENTES, RECOMENDABLES, SI_SE_MENCIONA, SIN_ACABADOS, VIS, DENTRO, DOC_NOMBRE
import contenido
import coordinador
import pesos as ponderacion

ESTADOS = ["Abierto", "En curso", "Completado"]
VALOR = {"Abierto": 0, "En curso": 0.6, "Completado": 1}
HOJA_CONFIG, HOJA_ARCHIVOS, HOJA_PROPUESTAS, HOJA_COORD, HOJA_APP, HOJA_SIN = "CONFIGURACIÓN", "ARCHIVOS TRIMBLE", "FILAS PROPUESTAS", "COORDINADOR", "_app", "FILAS SIN ARCHIVO"
MAX_NOMBRES = 8
MODELO, PLANO = r"\.(rvt|ifc|nwc|nwd|skp)$", r"\.(dwg|pdf|dxf|dwf)$"
DOCUMENTO = r"\.(pdf|docx?|xlsx?|xlsm|pptx?)$"


class Aviso(Exception):
    pass


# ---------------------------------------------------------------- textos
def norma(t):
    """Mayúsculas, sin tildes, con separadores como espacios y números aparte: 'COMUNAL1_p2' -> 'COMUNAL 1 P 2'."""
    t = unicodedata.normalize("NFD", str(t or "").upper())
    t = re.sub(r"[_\-./\\#()+]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn"))
    t = re.sub(r"(?<=[A-Z])(?=\d)|(?<=\d)(?=[A-Z])", " ", t)
    t = re.sub(r"\bSECI?C?IO?N(?=ES\b|\b)", "SECCION", t)             # 'SECIÓN', 'SECCIN': se escriben mal con frecuencia
    return re.sub(r"\b0+(?=\d)", "", re.sub(r"\s+", " ", t)).strip()


def numero(v):
    """Peso de la columna ASIGNACIÓN: número, '=0.65/8' o '=65%/5'."""
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or "").lstrip("=+").replace("%", "/100").replace(" ", "")
    if not re.fullmatch(r"[\d.]+(?:[*/][\d.]+)*", s):
        return None
    total = None
    for op, n in re.findall(r"([*/]?)([\d.]+)", s):
        n = float(n)
        total = n if total is None else total * n if op == "*" else total / n if n else 0
    return total


# ---------------------------------------------------------------- lectura de una hoja
def columnas(ws):
    c = {}
    for cel in ws[1]:
        t = norma(cel.value)
        for clave, pat in (("fase", r"^FASE"), ("archivos", r"^ARCHIVOS?\b"), ("codigo", r"^NOMENCLATURA"), ("ubicacion", r"^UBICACION"), ("nombre", r"^ENTREGABLES"),
                           ("detalle", r"^DESCRIPCION"), ("edificio", r"^EDIFICIO"), ("tipo", r"^TIPO"), ("referencia", r"^DOCUMENTO DE REF"), ("prioridad", r"^PRIORIDAD"),
                           ("estado", r"^ESTADO"), ("avance", r"^(?:GRAL|AVANCE)$"), ("peso", r"^ASIGNACION"), ("nota", r"^OBSERVACIONES (?!DISENADOR)"), ("disenador", r"^OBSERVACIONES DISENADOR")):
            if re.search(pat, t) and clave not in c:
                c[clave] = cel.column
    return c


def es_hoja(ws):
    return {"nombre", "estado", "peso", "archivos"} <= set(columnas(ws)) and ws.title in CARPETAS


def clase_titulo(t):
    n = norma(t)
    if re.search(r"DOCUMENT", n): return "documentos"
    if re.search(r"URBAN(?:O|ISMO)", n): return "urbanismo"
    if re.search(r"EDIFICIO TECNICO|TANQUE|PORTERIA|BASURAS|UTAR|COMUNAL|GIMNASIO|SALON|HUMEDAS|MASCOTAS|ZONAS? COMUN", n): return "zonas"
    if "PLATAFORMA" in n: return "plataforma"
    if "TORRE" in n: return "torre"
    return None


def leer(ws):
    """Bloques de la hoja: cada uno con sus secciones (título e ítems) y su fila TOTAL."""
    c, tapadas, extremo = columnas(ws), set(), {}
    for m in ws.merged_cells.ranges:
        if m.min_col <= c["archivos"] <= m.max_col and m.max_row > m.min_row:
            tapadas.update(range(m.min_row + 1, m.max_row + 1))
            extremo[m.min_row] = m.max_row
    bloques, bloque = [], {"secciones": [], "total": None}
    val = lambda r, k: ws.cell(r, c[k]).value if k in c else None
    for r in range(2, ws.max_row + 1):
        nombre, peso, estado = val(r, "nombre"), val(r, "peso"), val(r, "estado")
        if r in tapadas:
            continue
        suma = isinstance(peso, str) and ("SUM(" in peso.upper() or re.fullmatch(r"=\+?[A-Z]+\d+", peso.strip()))
        if suma or re.match(r"\s*TOTAL\b", str(nombre or ""), re.I):
            bloque["total"], bloque["rotulo"] = r, str(nombre or "")
            bloques.append(bloque)
            bloque = {"secciones": [], "total": None}
        elif nombre and numero(peso) is not None and str(estado) in VALOR:
            if not bloque["secciones"]:
                bloque["secciones"].append({"titulo": None, "fila": None, "items": []})
            bloque["secciones"][-1]["items"].append({"fila": r, "fin": extremo.get(r, r), "nombre": str(nombre).strip(), "peso": numero(peso), "estado": estado,
                "tipo": str(val(r, "tipo") or ""), "edificio": str(val(r, "edificio") or ""), "archivos": str(val(r, "archivos") or "")})
        else:
            titulo = nombre or next((x.value for x in ws[r] if isinstance(x.value, str)), None)
            if titulo:
                bloque["secciones"].append({"titulo": str(titulo).strip(), "fila": r, "items": []})
    if any(s["items"] for s in bloque["secciones"]):
        bloques.append(bloque)
    orden = 0
    for b in bloques:
        rot = clase_titulo(b.get("rotulo"))
        clases = {clase_titulo(s["titulo"]) for s in b["secciones"] if s["titulo"] and s["items"]} - {None}
        if not rot and re.search(r"EDIFICIO|EDIFICACION", norma(b.get("rotulo"))): rot = "torre"
        if not rot and re.search(r"PLANOS|PLANIMETR", norma(b.get("rotulo"))): rot = "mixto" if len(clases) > 1 else "planos"
        b["clase"] = rot or (clases.pop() if len(clases) == 1 else "documentos")
        for s in b["secciones"]:
            propia = clase_titulo(s["titulo"])
            s["clase"] = b["clase"] if b["clase"] != "mixto" else propia or "planos"
            for i in s["items"]:
                i["modelo"] = bool(re.search(r"RVT|IFC|NWC", i["tipo"].upper()))
                i["clase"] = "modelo" if i["modelo"] else "documento" if s["clase"] == "documentos" else "plano"
        if b["clase"] in ("torre", "plataforma"):
            orden += 1
            b["orden"] = orden
    return c, [b for b in bloques if any(s["items"] for s in b["secciones"])]


# ---------------------------------------------------------------- espacios del proyecto
def patron_espacio(e):
    """Cómo se reconoce el espacio en un nombre de archivo, por su nombre y por los alias que escriba la persona."""
    pats, n = [], norma(e["nombre"])
    m = re.search(r"\d+$", n)
    for tipo, _, pat, con_num in ESPACIOS:
        if tipo == e["tipo"]:
            pats.append(pat.replace(r"(\d{1,2})?", m[0] if m else "").replace(r"(\d{1,2})", m[0] if m else r"\d") if con_num else pat)
    if not pats or n: pats.append(r"\b" + re.escape(n) + r"\b" if n else "$^")
    pats += [r"\b" + re.escape(norma(a)) + r"\b" for a in re.split(r"[,;]", e.get("alias") or "") if norma(a)]
    return re.compile("|".join(pats))


def ruta_partes(ruta):
    p = [x for x in str(ruta).replace("\\", "/").split("/") if x]
    return p[:-1], p[-1] if p else ""


IGNORAR = r"HOJA DE VIDA|\bRUT\b|FINANCIERO|\bFACT(?:URA)?S?\b|\bPODER\b|CAMARA DE COMERCIO|PLANTILLA|\bPAGOS?\b|COTIZACION|CUENTA DE COBRO|CONTRATO|\bACTAS?\b|ENTREGABLES ?MINIMOS"


def leer_archivo(a, espacios, fuera=(), urbanismo=True):
    """Estado, disciplina, clase y espacio de un archivo según dónde está y cómo se llama."""
    carpetas, nombre = ruta_partes(a["ruta"])
    nn, rutan = norma(re.sub(r"\.\w{2,4}$", "", nombre)), [norma(c) for c in carpetas]
    d = {"ruta": "/".join(carpetas), "nombre": nombre, "ext": nombre.rsplit(".", 1)[-1].lower(), "discs": set(), "motivo": "", "lectura": a.get("lectura")}
    zona = rutan[0] if rutan else ""
    if d["ext"] in ("jpg", "jpeg", "png", "webp", "bmp") and len((a.get("lectura") or {}).get("textos", [])) >= 8: d["foto_doc"] = True      # foto de un documento, no de la obra
    d["estado"] = "Completado" if "PUBLICAD" in zona else None if "ARCHIVAD" in zona else "En curso"
    d["general"], d["coord"] = "GENERAL" in zona, any(re.search(r"\bCRD\b|COORDINACION", c) for c in rutan[1:])
    if d["estado"] is None:
        d["motivo"] = "Está en ARCHIVADA"
    elif not d.get("foto_doc") and not re.search(MODELO + "|" + PLANO + "|" + DOCUMENTO, nombre, re.I):
        d["motivo"] = "No es plano, modelo ni documento"
    elif re.search(IGNORAR, nn) or any(re.search(IGNORAR + r"|PROCESO BIM", c) for c in rutan):
        d["motivo"] = "Plantilla, contrato, acta o soporte administrativo"
    crudas = {c for t in rutan[1:] for c in t.split()} if not d["general"] else set()
    propias = {h for h, cs in CARPETAS.items() if any(c in cs for c in rutan)}
    d["carpeta_disc"] = bool(propias)
    if not propias:                                                # coordinación y carpetas generales: por palabras
        fichas = set(nn.split()) | crudas
        propias = {h for h, cs in CARPETAS.items() if any(c in fichas for c in cs if c != "COM")}
        for h, pat in (("GEO", r"SUELOS|TOPOGRAF|LEVANTAMIENTO"), ("SSH", r"SEGURIDAD HUMANA"), ("ELE", r"CONDICIONES DE SERVICIO|ELECTRIC"), ("EXT", r"DISPONIBILIDAD|FACTIBILIDAD DE (?:SERV|ACUED)"),
                       ("ARQ", r"ARQUITECT|BUITRON|ACABADOS|CUADRO DE AREA|URBANISMO|PLANO URBAN"), ("EST", r"ESTRUCTURAL"), ("VIA", r"MOVILIDAD|SECCION VIAL")):
            if re.search(pat, nn) or any(re.search(pat, c) for c in rutan[1:]): propias.add(h)
        if not propias and a.get("lectura"):                       # ni carpeta ni nombre: lo que diga la primera página
            dice = norma(" ".join(t[0] for t in a["lectura"].get("textos", [])[:40]))
            propias = {h for h, pat in (("EST", r"DISENO ESTRUCTURAL|PLANTA ESTRUCTURAL"), ("GEO", r"ESTUDIO DE SUELOS|GEOTECNI"), ("ELE", r"INSTALACIONES ELECTRICAS|RED ELECTRICA"), ("HSA", r"HIDROSANITARI"), ("SCI", r"RED CONTRA INCENDIO"), ("DET", r"DETECCION DE INCENDIO"),
                                        ("ARQ", r"DISENO ARQUITECTONICO|PLANTA ARQUITECTONICA|LICENCIA DE CONSTRUCCION|LICENCIA URBANISTICA|CURADOR URBANO"), ("AMB", r"APROVECHAMIENTO FORESTAL|OCUPACION DE CAUCE|PERMISO DE VERTIMIENTO|AUTORIDAD AMBIENTAL"), ("EXT", r"DISPONIBILIDAD.{0,80}(?:ACUEDUCTO|ALCANTARILLADO)"), ("GAS", r"RED DE GAS"), ("SSH", r"SEGURIDAD HUMANA")) if re.search(pat, dice)}
            if re.search(r"LICENCIA DE CONSTRUCCION|LICENCIA URBANISTICA", dice): propias = propias & {"EXT", "GAS", "AMB"} or {"ARQ"}
    if propias == {"SSH"}:                                          # redes guardadas en la carpeta de seguridad humana
        propias |= {h for h, pat in (("HSA", r"\bHSGI\b|SUMINISTRO|DESAG"), ("SCI", r"\bRCI\b|\bROC\b|ROCIADOR|CONTRA ?INCENDIO"), ("GAS", r"\bGAS\b")) if re.search(pat, nn)}
    if re.search(r"\bELE\b", nn) and re.search(r"\bTEL\b", nn) or "ELE" in propias and "CITOFON" in nn: propias |= {"ELE", "TEL"}
    if "ELE" in propias and re.search(r"\bE(?:L|LE) T(?:L|EL)\b", nn): propias.add("TEL")      # un solo archivo de cantidades para las dos redes
    d["licencia"] = any(re.search(r"CURADURIA|LICENCIA|LEGALES", c) for c in rutan) or bool(re.search(r"LICENCIA|CURADURIA", nn))
    if d["licencia"]: propias.add("ARQ")
    d["discs"] = propias
    if not d["motivo"] and not propias: d["motivo"] = "No se reconoce la disciplina por carpeta ni por nombre"
    en_planos, en_docs = any("PLANO" in c for c in rutan), any("DOCUMENTO" in c for c in rutan)
    if d["ext"] == "pdf" and re.search(DOC_NOMBRE, nn) and (a.get("lectura") or {}).get("clase") == "pdf" and not (en_planos and a["lectura"].get("grande")): en_docs, en_planos = True, False      # una memoria guardada con los planos sigue siendo un documento
    d["en_planos"], d["paginas"] = en_planos and not en_docs, (a.get("lectura") or {}).get("paginas", 0)
    if re.search(MODELO, nombre, re.I): d["clase"] = {"modelo"}
    elif d["ext"] in ("dwg", "dxf", "dwf"): d["clase"] = {"plano"}
    elif d["ext"] == "pdf": d["clase"] = {"documento"} if en_docs and not en_planos else {"plano"} if en_planos else {"plano", "documento"}
    else: d["clase"] = {"documento"}
    nn_extra = "LEVANTAMIENTO TOPOGRAFICO" if "TOP" in rutan and "plano" in d["clase"] else ""
    utiles = [c for c in rutan[1:] if not re.fullmatch(r"(?:\d+ )?(?:PLANOS|MODELOS?|DOCUMENTOS|CAD|PDF|IFC|NWC|MEP|" + "|".join(sum(CARPETAS.values(), [])) + ")", c)]
    d["texto"], d["contexto"] = nn, " | ".join([nn, nn_extra] + utiles)
    d["espacios"], d["dudosos"], espacios, dentro = set(), set(), [*espacios, *fuera], {e["nombre"] for e in espacios}
    for texto in [nn] + utiles[::-1]:                               # manda el nombre; si no dice, la carpeta más cercana
        d["espacios"] = {e["nombre"] for e in espacios if patron_espacio(e).search(texto)}
        if d["espacios"]: break
        for tipo in ("torre", "comunal"):                           # 'COMUNAL p2' sin número, habiendo varios comunales
            if re.search(rf"\b{tipo.upper()}\b(?! \d)", texto):
                iguales = [e["nombre"] for e in espacios if e["tipo"] == tipo]
                d["dudosos" if len(iguales) > 1 else "espacios"] |= set(iguales)
        if d["dudosos"] or d["espacios"]: break
    d["urbano"] = bool(re.search(r"\bURB(?:AN\w*)?\b|IMPLANTACION|\bEXTERIOR", d["contexto"]))
    otros = (d["espacios"] | d["dudosos"]) - dentro
    d["espacios"] &= dentro; d["dudosos"] &= dentro
    d["fuera"] = ", ".join(sorted(otros)) if otros and not (d["espacios"] or d["dudosos"]) else "urbanismo" if not urbanismo and d["urbano"] and not d["espacios"] and "GEO" not in d["discs"] else ""
    if d["fuera"] and not d["motivo"]: d["motivo"] = f"No es de lo que se evalúa: es de {d['fuera']}"
    return d


def detectar(archivos, textos=(), elige=None):
    """Espacios y rasgos que aparecen en los nombres de archivo y en los textos de los planos de arquitectura."""
    cuenta, libres = defaultdict(set), defaultdict(int)
    for a in archivos:
        carpetas, nombre = ruta_partes(a["ruta"])
        zona = norma(carpetas[0]) if carpetas else ""
        if "GENERAL" in zona or "ARCHIVAD" in zona or not re.search(MODELO + "|" + PLANO, nombre, re.I): continue
        if re.search(IGNORAR, norma(nombre)): continue
        for t in {norma(re.sub(r"\.\w{2,4}$", "", nombre)), *([norma(carpetas[-1])] if len(carpetas) > 3 else [])}:
            for tipo, rotulo, pat, _ in ESPACIOS:
                for m in re.finditer(pat, t):
                    num = m[1] if m.groups() and m[1] else ""
                    cuenta[(tipo, f"{rotulo} {num}".strip())].add(nombre)
    orden = [t for t, *_ in ESPACIOS]
    esp = [{"nombre": n, "tipo": t, "etapa": 1, "alias": "", "archivos": len(v)} for (t, n), v in sorted(cuenta.items(), key=lambda x: (orden.index(x[0][0]), x[0][1]))]
    if not any(e["tipo"] == "torre" for e in esp):
        esp.insert(0, {"nombre": "Edificio", "tipo": "torre", "etapa": 1, "alias": "", "archivos": 0})
    elige = elige or {}
    torres = [e for e in esp if e["tipo"] == "torre"]
    mayor = max(torres, key=lambda e: e["archivos"])
    sola = len(torres) > 2 and mayor["archivos"] >= 0.7 * sum(e["archivos"] for e in torres)      # una torre concentra los planos: se propone evaluar solo esa
    for e in esp: e["evaluar"] = e["nombre"] in elige["evaluar"] if elige.get("evaluar") else e is mayor or not sola
    if not any(e["evaluar"] for e in torres) and not elige.get("evaluar"): mayor["evaluar"] = True
    urbanismo = elige["urbanismo"] if elige.get("urbanismo") is not None else not sola
    rasgos = []
    fuentes = [("plano", t["plano"], norma(x)) for t in textos for x in t["textos"]]
    fuentes += [("nombre", ruta_partes(a["ruta"])[1], norma(ruta_partes(a["ruta"])[1])) for a in archivos if "ARCHIVAD" not in norma(a["ruta"].split("/")[0])
                and not re.search(IGNORAR, norma(a["ruta"]))]
    for clave, rotulo, pat in RASGOS:
        if pat is None:
            hallado = [f"{len([e for e in esp if e['tipo'] in ('torre', 'comunal', 'plataforma')])} edificios"] if len([e for e in esp if e["tipo"] in ("torre", "comunal", "plataforma")]) > 1 else []
        else:
            hallado = sorted({f"{f} ({'texto del plano' if o == 'plano' else 'nombre'})" for o, f, t in fuentes if re.search(pat, t)})
        rasgos.append({"id": clave, "nombre": rotulo, "si": bool(hallado), "donde": hallado[:3]})
    dentro, fuera, hay = [e for e in esp if e["evaluar"]], [e for e in esp if not e["evaluar"]], defaultdict(int)
    for a in archivos:
        d = leer_archivo({"ruta": a["ruta"]}, dentro, fuera, urbanismo)
        if d["motivo"]: continue
        for h in d["discs"] - {"ESM"} | ({"ESM"} if re.search(r"METALIC|\bESTM\b", norma(a["ruta"])) else set()): hay[h] += 1
        for h, pat in (("AMB", r"FORESTAL|AMBIENTAL|VERTIMIENTO"), ("VIA", r"\bPMT\b|MANEJO DE TRANSITO|TRANSITO Y")):      # permisos sueltos en la carpeta de legales
            if h not in d["discs"] and re.search(pat, norma(d["nombre"])): hay[h] += 1
    hojas = []
    for h, n in NOMBRES.items():
        si = (hay[h] > 0 or h not in OPCIONALES) and (urbanismo or h not in DE_URBANISMO)
        nota = "no aplica a un edificio solo: es de urbanismo o redes exteriores" if not urbanismo and h in DE_URBANISMO else f"{hay[h]} archivos" if hay[h] else "sin archivos en lo que se evalúa" if not si else "sin archivos: se exige y queda como faltante. Desmárcala si no aplica"
        hojas.append({"id": h, "nombre": n, "archivos": hay[h], "si": (elige.get("hojas") or {}).get(h, si), "nota": nota})
    return {"espacios": esp, "rasgos": rasgos, "codigo": codigo_proyecto(archivos), "complementos": complementos_para(rasgos),
            "tipos": [t for t, *_ in ESPACIOS] + ["otro"], "hojas": hojas, "urbanismo": urbanismo, "sola": mayor["nombre"] if sola else ""}


def codigo_proyecto(archivos):
    c = defaultdict(int)
    for a in archivos:
        m = re.match(r"(?:\d{6,8}_)?([A-Z]{3,6})_(?:ARQ|EST|ELE|TEL|GAS|DET|HSA|HID|RCI|CRD)(?![A-Z])", ruta_partes(a["ruta"])[1].upper())
        if m: c[m[1]] += 1
    return max(c, key=c.get) if c else "PRO"


def complementos_para(rasgos):
    si = {r["id"] for r in rasgos if r["si"]}
    return [{"id": i, "hoja": h, "grupo": g, "nombre": n, "detalle": d, "sustento": s, "rasgo": c, "aplica": c is None or c in si}
            for i, h, g, n, d, _, s, c, _ in COMPLEMENTOS]


# ---------------------------------------------------------------- armado del Excel del proyecto
ORDEN_COLS = ["fase", "archivos", "codigo", "ubicacion", "nombre", "detalle", "edificio", "tipo", "fecha", "referencia", "prioridad", "requerida", "estado", "avance", "peso", "nota", "disenador"]
TITULOS = {"nota": "OBSERVACIONES COORDINACIÓN", "avance": "GRAL"}
E, M, N, O = "E", "M", "N", "O"
AMARILLO = PatternFill("solid", fgColor="FFFFF2CC")


def con_mencion(nombre):
    """(tipo de espacio mencionado, texto con la mención cambiada por {X})."""
    for tipo, pat in MENCIONES:
        m = re.search(r"\b(?:" + pat + r")\b", nombre, re.I)
        if m: return tipo, nombre[:m.start()] + "{X}" + nombre[m.end():]
    return None, nombre


def por_espacio(items, espacios):
    """Reparte los ítems que nombran un espacio: cada espacio del proyecto toma los suyos, o los de un espacio parecido."""
    grupos, fijos, orden = defaultdict(list), [], []
    for i in items:
        tipo, molde = con_mencion(i["nombre"])
        if tipo: grupos[tipo].append((i, molde)); orden.append(tipo)
        else: fijos.append((i, i["nombre"], None))
    if not grupos: return fijos, set()
    reserva = next((g for g in ("salon", "gimnasio", "porteria", "tecnico", "torre", *grupos) if g in grupos))
    salida = []
    for e in espacios:
        fuente = grupos.get(e["tipo"]) or (grupos.get("tecnico") if e["tipo"] == "tanque" else None) or grupos.get(reserva)
        salida += [(i, molde.replace("{X}", e["nombre"]), e) for i, molde in fuente]
    return salida + fijos, set(orden)


class Hoja:
    """Escribe la hoja del proyecto copiando filas del maestro con su formato."""
    def __init__(self, wb, origen, cfg):
        self.src, self.cfg, self.c = origen, cfg, columnas(origen)
        self.titulo, pos = origen.title, wb.index(origen)
        origen.title = "_viejo"
        self.ws = wb.create_sheet(self.titulo, pos)
        # columnas de fecha: van entre las conocidas, por su título
        for cel in origen[1]:
            t = norma(cel.value)
            if t.startswith("FECHA EXIG"): self.c["fecha"] = cel.column
            if t.startswith("FECHA REQ"): self.c["requerida"] = cel.column
        self.r, self.registro = 1, []
        self.copiar(1, {k: TITULOS[k] for k in TITULOS})
        for i, k in enumerate(ORDEN_COLS, 1):
            dim = origen.column_dimensions
            if k in self.c:
                col = self.c[k]
                ancho = next((d.width for d in dim.values() if d.min and d.min <= col <= d.max), None) or dim[letra(col)].width
                self.ws.column_dimensions[letra(i)].width = ancho
        self.ws.freeze_panes = "F2"
        self.ws.sheet_view.zoomScale = origen.sheet_view.zoomScale or 100

    def copiar(self, fila, valores=None):
        for i, k in enumerate(ORDEN_COLS, 1):
            if k not in self.c: continue
            a, b = self.src.cell(fila, self.c[k]), self.ws.cell(self.r, i)
            if a.has_style: b._style = copy.copy(a._style)
            v = (valores or {}).get(k, a.value)
            b.value = v
        alto = self.src.row_dimensions[fila].height
        if alto: self.ws.row_dimensions[self.r].height = alto
        self.r += 1
        return self.r - 1

    def seccion(self, s, titulo=None):
        if s["fila"]:
            vals = {k: None for k in ORDEN_COLS}
            vals["nombre"] = titulo or s["titulo"]
            self.copiar(s["fila"], vals)

    def item(self, i, nombre=None, edificio=None, etapa=1, codigo=None, complemento=None):
        g = lambda k: self.src.cell(i["fila"], self.c[k]).value if k in self.c else None
        cod = str(g("codigo") or "").strip()
        cod = re.sub(r"^PRO\b|(?<=\n)PRO\b", self.cfg["codigo"], cod)
        cod = re.sub(r"-E01\b", f"-E{etapa:02d}", cod)
        if edificio and i["modelo"]:
            cod = re.sub(r"(M3D)(?:-[^\n]*)?", lambda m: f"{m[1]}-{norma(edificio)}", cod)
        ini = self.r
        vals = {"archivos": None, "codigo": cod or None, "estado": "Abierto", "avance": f'=IF({M}{ini}="Abierto",0%,IF({M}{ini}="En curso",{O}{ini}*0.6,{O}{ini}))',
                "peso": i["peso"], "nota": None, "disenador": None, "ubicacion": ubicacion(self.titulo, i["clase"]), "edificio": edificio or g("edificio"), "nombre": nombre or i["nombre"]}
        if re.fullmatch(r"E\d\d|T\d\d", str(vals["edificio"])): vals["edificio"] = f"E{etapa:02d}"
        if complemento:
            vals |= {"nombre": complemento["nombre"], "detalle": complemento["detalle"], "tipo": complemento["tipo"], "referencia": "Complemento propuesto", "prioridad": "Moderada", "nota": "Sustento: " + complemento["sustento"]}
        self.copiar(i["fila"], vals)
        for f in range(i["fila"] + 1, i["fin"] + 1): self.copiar(f)
        if i["fin"] > i["fila"]:
            for k, col in enumerate(ORDEN_COLS, 1):
                if k != 5: self.ws.merge_cells(start_row=ini, end_row=self.r - 1, start_column=k, end_column=k)
        if complemento: self.ws.cell(ini, 5).fill = AMARILLO
        return ini

    def pesos(self, grupos):
        """Cada grupo (modelos, planos) conserva su peso total del maestro aunque cambie el número de filas."""
        for filas, meta in grupos:
            suma = sum(p for _, p in filas)
            for r, p in filas:
                self.ws.cell(r, 15).value = p * meta / suma if suma else 0
                self.ws.cell(r, 15).number_format = "0.0%"

    def total(self, b, rotulo, ini, clave):
        vals = {k: None for k in ORDEN_COLS} | {"nombre": rotulo, "avance": f"=SUM({N}{ini}:{N}{self.r - 1})", "peso": f"=SUM({O}{ini}:{O}{self.r - 1})"}
        if b["total"]:
            self.copiar(b["total"], vals)
            self.ws.cell(self.r - 1, 15).number_format = "0%"
        self.r += 1


def ubicacion(hoja, clase):
    car = CARPETAS[hoja][0]
    sub = {"modelo": "02_Modelos", "plano": "01_Planos", "documento": "03_Documentos"}[clase]
    return f"01_COMPARTIDA o 02_PUBLICADA / {'MEP/' if hoja in MEP else ''}{car} / {sub}"


def armar_hoja(wb, ws, cfg):
    _, bloques = leer(ws)
    h, comp = Hoja(wb, ws, cfg), defaultdict(list)
    for i, hj, g, n, d, t, s, _, _ in COMPLEMENTOS:
        if hj == h.titulo and i in cfg["complementos"]: comp[g].append({"id": i, "nombre": n, "detalle": d, "tipo": t, "sustento": s})
    esp = cfg["espacios"]
    zonas, edif = [e for e in esp if e["tipo"] in ZONAS], [e for e in esp if e["tipo"] not in ZONAS]

    def agregar(grupo, items, planos, edificio=None, etapa=1):
        """Los complementos entran con el peso promedio de su grupo y el formato de la última fila."""
        lista = comp.get(grupo, [])
        if not lista or not items: return
        base = [i for i in items if not i["modelo"]] or items
        molde = dict(base[-1], modelo=False, fin=base[-1]["fila"], clase="documento" if grupo == "documentos" else "plano")
        prom = sum(i["peso"] for i in base) / len(base)
        for c in lista:
            planos.append((h.item(molde, edificio=edificio, etapa=etapa, complemento=c), prom))

    def bloque_simple(b, grupo, edificio=None, etapa=1, rotulo=None, renombrar=None):
        ini, modelos, planos, items = h.r, [], [], []
        for s in b["secciones"]:
            t = s["titulo"] or ""
            if renombrar and clase_titulo(t) in ("torre", "plataforma") or renombrar and re.search(r"EDIFICI|EDIFICACION", norma(t)):
                extra = re.search(r"\([^)]*\)\s*$", t)
                t = f"Modelo {renombrar}" + (f" {extra[0]}" if extra else "")
            h.seccion(s, t)
            filas, _ = por_espacio(s["items"], [e for e in esp]) if grupo == "documentos" else ([(i, i["nombre"], None) for i in s["items"]], None)
            for i, nombre, e in filas:
                r = h.item(i, nombre, e["nombre"] if e else edificio, e["etapa"] if e else etapa)
                (modelos if i["modelo"] else planos).append((r, i["peso"]))
            items += s["items"]
        if not (grupo == "urbanismo" and not items): agregar(grupo, items, planos, edificio, etapa)
        meta = lambda es: sum(i["peso"] for i in items if i["modelo"] == es)
        h.pesos([(modelos, meta(True)), (planos, meta(False))])
        h.total(b, rotulo or b.get("rotulo") or "TOTAL DOCUMENTOS", ini, None)

    def bloque_zonas(b, etapa, grupo):
        ini, modelos, planos, items = h.r, [], [], [i for s in b["secciones"] for i in s["items"]]
        secs = [(s, clave_zona(s["titulo"])) for s in b["secciones"] if any(i["modelo"] for i in s["items"])]
        propias = {k: s for s, k in secs if k}
        if len(propias) > 1 or (propias and "general" not in propias):
            for e in grupo:
                s = propias.get(e["tipo"]) or (propias.get("tecnico") if e["tipo"] == "tanque" else None) or propias.get("porteria") or propias.get("humedas") or next(iter(propias.values()))
                extra = re.search(r"\([^)]*\)\s*$", s["titulo"])
                h.seccion(s, f"Modelo {e['nombre']}" + (f" {extra[0]}" if extra else ""))
                for i in s["items"]:
                    if i["modelo"]: modelos.append((h.item(i, edificio=e["nombre"], etapa=etapa), i["peso"]))
        else:
            for s, _ in secs:
                h.seccion(s, f"Modelo zonas comunes E{etapa:02d}")
                for i in s["items"]:
                    if i["modelo"]: modelos.append((h.item(i, edificio=f"Zonas comunes E{etapa:02d}", etapa=etapa), i["peso"]))
        sueltos = [i for i in items if not i["modelo"]]
        s = next((s for s in b["secciones"] if any(not i["modelo"] for i in s["items"])), None)
        if s:
            h.seccion(s if clase_titulo(s["titulo"]) is None else s, "Planimetría Básica")
            for i, nombre, e in por_espacio(sueltos, grupo)[0]:
                planos.append((h.item(i, nombre, e["nombre"] if e else f"Zonas comunes E{etapa:02d}", etapa), i["peso"]))
        meta = lambda es: sum(i["peso"] for i in items if i["modelo"] == es)
        h.pesos([(modelos, meta(True)), (planos, meta(False))])
        h.total(b, f"TOTAL ZONAS COMUNES Y TÉCNICAS E{etapa:02d}", ini, None)

    etapas = sorted({e["etapa"] for e in zonas})
    for b in bloques:
        k = b["clase"]
        if k == "urbanismo" and not cfg.get("urbanismo", True) and any(x["clase"] == "torre" for x in bloques): continue      # se evalúa solo un edificio
        if k in ("torre", "plataforma") and h.titulo != "ESM":
            for e in [e for e in edif if e["tipo"] == k]:
                bloque_simple(b, "torre", e["nombre"], e["etapa"], f"TOTAL {e['nombre'].upper()}", e["nombre"])
        elif k == "zonas":
            for et in etapas: bloque_zonas(b, et, [e for e in zonas if e["etapa"] == et])
        elif k == "mixto":
            ini, filas, items = h.r, [], [i for s in b["secciones"] for i in s["items"]]
            for s in b["secciones"]:
                cs = s["clase"]
                if cs in ("torre", "plataforma"): destinos = [e for e in edif if e["tipo"] == cs]
                elif cs == "zonas" and clave_zona(s["titulo"]) == "tecnico": destinos = [e for e in zonas if e["tipo"] in ("tecnico", "tanque")]
                elif cs == "zonas": destinos = [{"nombre": f"Zonas comunes E{x:02d}", "etapa": x} for x in etapas]
                else: destinos = [None]
                for e in destinos:
                    h.seccion(s, f"Modelo {e['nombre']}" if e else None)
                    filas += [(h.item(i, edificio=e and e["nombre"], etapa=e["etapa"] if e else 1), i["peso"]) for i in s["items"]]
            h.pesos([(filas, sum(i["peso"] for i in items))])
            h.total(b, b.get("rotulo"), ini, None)
        else:
            bloque_simple(b, k)
    fin = h.r
    formato_condicional(h.ws, ws, h.c, fin)
    del wb["_viejo"]
    return h.ws


def clave_zona(titulo):
    tipo, _ = con_mencion(str(titulo or ""))
    if tipo and tipo not in ("torre", "plataforma"): return tipo
    return "general" if re.search(r"ZONAS? COMUN", norma(titulo)) else None


def formato_condicional(ws, viejo, c, fin):
    vistos = {}
    for rango in viejo.conditional_formatting:
        for regla in rango.rules:
            v = (regla.formula or [""])[0].strip('"')
            if regla.type == "cellIs" and v in ("Alta", "Moderada", "Baja", *ESTADOS) and v not in vistos: vistos[v] = regla
    for v, regla in vistos.items():
        col = "K" if v in ("Alta", "Moderada", "Baja") else "M"
        ws.conditional_formatting.add(f"{col}2:{col}{fin}", Rule(type="cellIs", operator="equal", formula=[f'"{v}"'], dxf=copy.copy(regla.dxf), priority=1))
    for col, lista in (("M", ESTADOS), ("K", ["Baja", "Moderada", "Alta"])):
        dv = DataValidation(type="list", formula1='"' + ",".join(lista) + '"', allow_blank=True)
        dv.add(f"{col}2:{col}{fin}")
        ws.add_data_validation(dv)


NOMBRES = {"ARQ": "Arquitectura", "EST": "Estructura", "ESM": "Estructura Metálica", "GEO": "Geotecnia", "SSH": "Seguridad Humana", "HSA": "Hidrosanitarios", "ELE": "Eléctricos", "TEL": "Telecomunicaciones",
           "GAS": "Gas", "DET": "Detección", "SCI": "Sistema Contra Incendio", "ILU": "Iluminación", "BIO": "Bioclimática o Sostenibilidad", "AAC": "Aires Acondicionados", "MEC": "Redes Mecánicas",
           "EXT": "Redes Externas Hidrosanitarias", "HID": "Hidrología", "AMB": "Ambiental", "VIA": "Vías"}


def armar_avance(wb, cfg):
    """Resumen con una pareja de columnas por torre, plataforma, zonas comunes de cada etapa y urbanismo."""
    old = wb["AVANCE"]
    pos, hojas = wb.index(old), [h for h in NOMBRES if h in wb.sheetnames]
    old.title = "_viejo"
    ws = wb.create_sheet("AVANCE", pos)
    est = lambda a, b: setattr(b, "_style", copy.copy(a._style))
    grupos = [(e["nombre"].upper(), e["nombre"]) for e in cfg["espacios"] if e["tipo"] not in ZONAS]
    grupos += [(f"ZONAS COMUNES E{x:02d}", f"zonas{x}") for x in sorted({e["etapa"] for e in cfg["espacios"] if e["tipo"] in ZONAS})] + ([("URBANISMO", "urbanismo")] if any(("urbanismo", m) in filas_por_grupo(wb[h], cfg) for h in hojas for m in (True, False)) else [])
    col = 2
    est(old["A2"], ws["A2"]); ws["A2"] = "DISCIPLINA"; est(old["A1"], ws["A1"])
    lugares = []
    for rot, clave in grupos:
        for k in (0, 1):
            est(old["B1"], ws.cell(1, col + k)); est(old["B2"], ws.cell(2, col + k))
            lugares.append((col + k, clave, k == 0))
        ws.cell(1, col).value = rot
        ws.cell(2, col).value, ws.cell(2, col + 1).value = "Modelación", "Planimetrías"
        ws.merge_cells(start_row=1, end_row=1, start_column=col, end_column=col + 1)
        col += 2
    doc, gral = col, col + 1
    for r in (1, 2): est(old.cell(r, 10), ws.cell(r, doc)); est(old.cell(r, 11), ws.cell(r, gral))
    ws.cell(1, doc).value, ws.cell(2, doc).value, ws.cell(1, gral).value, ws.cell(2, gral).value = "DOCUMENTOS", "Documentos Técnicos", "ESTADO GRAL", "PROMEDIO AVANCE"
    for r, hoja in enumerate(hojas, 3):
        est(old["A3"], ws.cell(r, 1)); ws.cell(r, 1).value = f"{NOMBRES[hoja]} - {hoja}"
        filas = filas_por_grupo(wb[hoja], cfg)
        for c, clave, modelo in lugares + [(doc, "documentos", None)]:
            est(old["B3"], ws.cell(r, c))
            ws.cell(r, c).value = formula(hoja, filas.get((clave, modelo), []))
        est(old["K3"], ws.cell(r, gral)); ws.cell(r, gral).value = f'=IFERROR(AVERAGE({letra(2)}{r}:{letra(doc)}{r}),"N/A")'
    f = len(hojas) + 4
    for k in (0, 1): est(old["I23"], ws.cell(f, doc - 1 + k))
    est(old["K23"], ws.cell(f, gral))
    ws.cell(f, doc - 1).value, ws.cell(f, gral).value = "PROMEDIO GENERAL DISEÑOS", f"=AVERAGE({letra(gral)}3:{letra(gral)}{f - 2})"
    ws.merge_cells(start_row=f, end_row=f, start_column=doc - 1, end_column=doc)
    ws.column_dimensions["A"].width = old.column_dimensions["A"].width
    for c in range(2, gral + 1): ws.column_dimensions[letra(c)].width = 18
    for r in range(1, f + 1):
        a = old.row_dimensions[min(r, 3)].height
        if a: ws.row_dimensions[r].height = a
    for rango in old.conditional_formatting:
        for regla in rango.rules:
            ws.conditional_formatting.add(f"B3:{letra(gral)}{f}", Rule(type=regla.type, colorScale=copy.copy(regla.colorScale), priority=1) if regla.type == "colorScale" else copy.copy(regla))
    ws.freeze_panes = "B3"
    del wb["_viejo"]


def formula(hoja, filas):
    if not filas: return "N/A"
    tramos, ini = [], None
    for f in sorted(filas):
        if ini and f == fin + 1: fin = f
        else:
            if ini: tramos.append((ini, fin))
            ini = fin = f
    tramos.append((ini, fin))
    s = lambda c: "SUM(" + ",".join(f"{hoja}!{c}{a}:{c}{b}" if a != b else f"{hoja}!{c}{a}" for a, b in tramos) + ")"
    return f"={s('N')}/{s('O')}"


def filas_por_grupo(ws, cfg):
    _, bloques = leer(ws)
    tipo = {e["nombre"]: e for e in cfg["espacios"]}
    g = defaultdict(list)
    for b in bloques:
        for s in b["secciones"]:
            for i in s["items"]:
                e, m = i["edificio"], re.fullmatch(r"Zonas comunes E(\d\d)", i["edificio"])
                if s["clase"] == "documentos" or b["clase"] == "documentos": clave = ("documentos", None)
                elif e in tipo and tipo[e]["tipo"] not in ZONAS: clave = (e, i["modelo"])
                elif e in tipo: clave = (f"zonas{tipo[e]['etapa']}", i["modelo"])
                elif m: clave = (f"zonas{int(m[1])}", i["modelo"])
                elif b["clase"] == "torre": clave = (next((n for n in tipo if tipo[n]["tipo"] == "torre"), next(iter(tipo))), i["modelo"])
                else: clave = ("urbanismo", i["modelo"])
                g[clave].append(i["fila"])
    return g


def configurar(maestro, cfg, salida):
    """Maestro + configuración -> Excel específico del proyecto, con todo en Abierto."""
    wb = abrir(maestro)
    if not {"AVANCE", "ARQ"} <= set(wb.sheetnames) or HOJA_APP in wb.sheetnames:
        raise Aviso("Ese Excel no es el maestro de entregables mínimos: falta la hoja AVANCE o ARQ, o ya es un archivo de proyecto.")
    if not any(re.match(r"PRO-", str(c.value or "")) for f in wb["ARQ"].iter_rows(max_col=6) for c in f):
        raise Aviso("Ese Excel parece el de un proyecto y no el maestro: su nomenclatura no empieza por PRO-.")
    nombres = [e["nombre"] for e in cfg["espacios"]]
    if len(set(map(norma, nombres))) < len(nombres) or not all(nombres): raise Aviso("Hay espacios sin nombre o con el nombre repetido.")
    if not cfg["espacios"]: raise Aviso("Escoge al menos un espacio para evaluar.")
    if not re.fullmatch(r"[A-Z0-9]{2,8}", cfg["codigo"]): raise Aviso("El código del proyecto va en mayúsculas, sin espacios, de 2 a 8 caracteres.")
    for h in [h for h in wb.sheetnames if h in CARPETAS]:
        if h in cfg["hojas"]: armar_hoja(wb, wb[h], cfg)
        else: del wb[h]
    armar_avance(wb, cfg)
    ws = wb.create_sheet(HOJA_CONFIG)
    ws.append(["CONFIGURACIÓN DEL PROYECTO", None, None, None]); ws.append(["Código", cfg["codigo"]]); ws.append([])
    ws.append(["Espacio", "Tipo", "Etapa", "Otros nombres en los archivos"])
    for e in cfg["espacios"]: ws.append([e["nombre"], e["tipo"], e["etapa"], e.get("alias") or None])
    ws.append([]); ws.append(["Complemento propuesto", "Hoja", "Sustento", "Estado"])
    for i, h, _, n, _, _, s, _, _ in COMPLEMENTOS:
        if i in cfg["complementos"] and h in cfg["hojas"]: ws.append([n, h, s, "Propuesto: lo confirma el profesional responsable"])
    titulos = {1, 4, 6 + len(nombres)}
    if cfg.get("fuera") or not cfg.get("urbanismo", True) or cfg.get("descontadas"):
        ws.append([]); ws.append(["No se evalúa", "Clase", "Motivo", None]); titulos.add(ws.max_row)
        for e in cfg.get("fuera", []): ws.append([e["nombre"], "Espacio", "Fuera del alcance escogido", None])
        if not cfg.get("urbanismo", True): ws.append(["Urbanismo", "Espacio", "Fuera del alcance escogido", None])
        for h in cfg.get("descontadas", []): ws.append([f"{h['nombre']} ({h['id']})", "Disciplina", f"Descontada: {h['motivo']}", None])
    vestir(ws, {"A": 60, "B": 16, "C": 80, "D": 50}, titulos)
    escribir_app(wb, {"cfg": cfg, "auto": {}})
    guardar(wb, salida)


def vestir(ws, anchos, titulos):
    for k, v in anchos.items(): ws.column_dimensions[k].width = v
    for fila in ws.iter_rows():
        for c in fila:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row in titulos and c.value: c.font, c.fill = Font(bold=True, color="FFFFFFFF"), PatternFill("solid", fgColor="FF0063A3")


def abrir(ruta):
    try: return openpyxl.load_workbook(ruta)
    except Exception: raise Aviso("No se pudo abrir el Excel: está dañado, tiene clave o no es .xlsx.") from None


def guardar(wb, salida):
    wb.active = 0
    for ws in wb: ws.sheet_view.tabSelected = ws.title == wb.worksheets[0].title
    wb.calculation.fullCalcOnLoad = True
    wb.save(salida)


# ---------------------------------------------------------------- diligenciamiento
def leer_app(wb):
    """Memoria del aplicativo, partida en celdas porque Excel admite 32.767 caracteres por celda."""
    if HOJA_APP not in wb.sheetnames: return None
    return json.loads("".join(str(c.value)[1:] for (c,) in wb[HOJA_APP].iter_rows(max_col=1) if c.value))


def propio(excel):
    """Si el Excel lo hizo este aplicativo. Uno dañado o ajeno no se toca solo: queda para que la persona lo escoja."""
    try: return HOJA_APP in openpyxl.load_workbook(excel, read_only=True).sheetnames
    except Exception: return False


def escribir_app(wb, datos):
    if HOJA_APP in wb.sheetnames: del wb[HOJA_APP]
    ws, t = wb.create_sheet(HOJA_APP), json.dumps(datos, ensure_ascii=False)
    ws.sheet_state = "hidden"
    for k in range(0, len(t), 30000): ws.cell(k // 30000 + 1, 1).value = "~" + t[k:k + 30000]


def config_heredada(wb):
    """Un Excel hecho a mano no trae configuración: los espacios se toman de sus propios títulos."""
    esp, av = [], wb["AVANCE"]
    for c in av[1]:
        t = norma(c.value)
        if re.match(r"TORRE|PLATAFORMA|EDIFICIO", t): esp.append({"nombre": str(c.value).strip().capitalize(), "tipo": "plataforma" if "PLATAF" in t else "torre", "etapa": 1, "alias": "", "col": c.column})
    vistos = set()
    for h in wb.sheetnames:
        if h not in CARPETAS or not es_hoja(wb[h]): continue
        for b in leer(wb[h])[1]:
            for s in b["secciones"]:
                if s["clase"] != "zonas": continue
                m = re.match(r"\s*Modelo\s+(.+?)\s*(?:\([^)]*\)\s*)*$", s["titulo"] or "")
                if m and not re.search(r"ZONAS? COMUN", norma(m[1])) and norma(m[1]) not in vistos:
                    vistos.add(norma(m[1]))
                    n = norma(m[1])
                    tipo = next((t for t, _, p, _ in ESPACIOS if re.search(p, n)), "comunal" if "COMUNAL" in n else "otro")
                    alias = "COMUNAL 2" if re.fullmatch(r"COMUNAL E 2", n) else "COMUNAL 1" if re.fullmatch(r"COMUNAL E 1", n) else ""
                    esp.append({"nombre": m[1], "tipo": tipo, "etapa": 1, "alias": alias})
    return {"codigo": "", "espacios": esp, "complementos": [], "heredada": True}


def items_de(ws, cfg):
    """Ítems de una hoja con el espacio al que pertenecen."""
    c, bloques = leer(ws)
    nombres = {norma(e["nombre"]): e["nombre"] for e in cfg["espacios"]}
    edif = [e["nombre"] for e in cfg["espacios"] if e["tipo"] not in ZONAS]
    zonas = [e["nombre"] for e in cfg["espacios"] if e["tipo"] in ZONAS]
    usados, salida = defaultdict(int), []
    for b in bloques:
        for s in b["secciones"]:
            for i in s["items"]:
                esp = nombres.get(norma(i["edificio"]))
                m = re.match(r"\s*Modelo\s+(.+?)\s*(?:\([^)]*\)\s*)*$", s["titulo"] or "")
                if not esp and m: esp = nombres.get(norma(m[1]))
                if not esp and s["clase"] in ("torre", "plataforma") and edif and ws.title != "ESM":
                    esp = edif[min(b.get("orden", 1), len(edif)) - 1]
                if not esp and s["clase"] in ("zonas", "documentos"):
                    esp = next((nombres[n] for n in sorted(nombres, key=len, reverse=True) if re.search(r"\b" + re.escape(n) + r"\b", norma(i["nombre"]))), None)
                    if not esp and re.search(r"ZONA TECNICA", norma(i["nombre"])): esp = next((e["nombre"] for e in cfg["espacios"] if e["tipo"] == "tecnico"), None)
                i |= {"hoja": ws.title, "espacio": esp, "grupo": s["clase"], "seccion": s["titulo"] or "", "cols": c, "total": b["total"],
                      "alcance": [esp] if esp else zonas if s["clase"] == "zonas" else None}
                k = f"{ws.title}|{esp or s['clase']}|{norma(s['titulo']) if i['modelo'] else ''}|{norma(i['nombre'])}"
                usados[k] += 1
                i["clave"] = k + (f"|{usados[k]}" if usados[k] > 1 else "")
                salida.append(i)
    return salida


COMP_FILE = {norma(n): (h, p) for _, h, _, n, _, _, _, _, p in COMPLEMENTOS}


def regla_de(i):
    n = norma(i["nombre"])
    if n in COMP_FILE: return COMP_FILE[n][1]
    n = re.sub(r"\s+", " ", unicodedata.normalize("NFD", i["nombre"].upper()).encode("ascii", "ignore").decode())
    return next((f for hojas, pat, f in REGLAS if (hojas is None or i["hoja"] in hojas) and re.search(pat, n)), None)


def metalico(a):
    return bool(re.search(r"METALIC|\bMET\b|ACERO", a["contexto"])) or "ESTM" in a["ruta"].split("/")


def cubre(i, a, edificios):
    """'si', 'duda' o None: si el archivo a cubre el entregable i."""
    if a["motivo"]: return None
    if a["tramites"]:                                               # un permiso o una disponibilidad solo respalda su propia fila
        dice = next((v for k, v in a["tramites"].get(i["hoja"], {}).items() if k in norma(i["nombre"])), None)
        if dice: a["dice"][i["clave"]] = dice.lstrip("?")
        return None if not dice else "duda" if dice[0] == "?" else "si"
    if a["general"] and not a["licencia"]: return None              # lo de GENERAL es solo referencia; allí solo cuentan permisos y licencias
    clase_doc = contenido.fila_doc(norma(i["nombre"])) if i["clase"] == "documento" else ""
    if clase_doc == "memoria" and a["temas"] and len(a["temas"]) + len(a["temas"].get("HSA", {})) > 1 or clase_doc == "memoria" and i["hoja"] in a["temas"] and "" not in a["temas"][i["hoja"]]:
        dice = next((v for k, v in a["temas"].get(i["hoja"], {}).items() if k in norma(i["nombre"])), None) if a["discs"] & MEP or i["hoja"] in a["discs"] else None      # una memoria puede reunir varias disciplinas
        if dice and (not i["alcance"] or not a["espacios"] or a["espacios"] & set(i["alcance"])):
            a["dice"][i["clave"]] = dice.lstrip("?")
            return "duda" if dice[0] == "?" else "si"
        return None
    if i["hoja"] not in a["discs"]:                                 # un plano de arquitectura con, por ejemplo, la planta eléctrica: se sugiere
        pat = regla_de(i) if i["hoja"] in a["ajenas"] and i["clase"] == "plano" and i["grupo"] not in ("zonas",) else None
        t = next((t for t in a["titulos"] if pat and pat[0] != "#" and t[3] and re.search(AJENAS[i["hoja"]], t[0]) and re.search(pat, t[0])), None)
        if t: a["dice"][i["clave"]] = f"Título: «{t[1][:90]}»"
        return None if not t else "si" if re.search(r"^PLANTEAMIENTO", norma(i["nombre"])) and any(re.search(AJENAS[i["hoja"]], r[0]) for r in a["rotulo"]) else "duda"
    n = norma(i["nombre"])
    if i["clase"] == "plano" and re.search(r"^PREDIMENSIONAMIENTO", n) and a["clase"] == {"modelo"} and re.search(regla_de(i) or "$^", a["texto"]) and (not i["alcance"] or a["espacios"] & set(i["alcance"])):
        a["dice"][i["clave"]] = "El predimensionamiento está como modelo"
        return "si"
    if "LEGALIZACION" in n and a["clase"] == {"plano"} and "APROBAD" in a["texto"] and (not a["espacios"] or not i["alcance"] or a["espacios"] & set(i["alcance"])):
        a["dice"][i["clave"]] = "El nombre dice que es el plano aprobado; confirma el sello de la entidad"
        return "si"
    if i["clase"] not in a["clase"]:                                # un PDF guardado en 03_Documentos puede ser el plano: se sugiere, no se cuenta
        pat = regla_de(i) if i["clase"] == "documento" and a["clase"] == {"plano"} else None
        if pat and pat.startswith("CUADRO") and a["lee"] == "si":   # el cuadro de áreas suele venir dentro del plano
            fuerza, dice = contenido.prueba(i, a, pat, norma(i["nombre"]))
            if fuerza == 2:
                a["dice"][i["clave"]] = dice
                return "si"
        pat = regla_de(i) if i["clase"] == "plano" and a["ext"] == "pdf" else None
        if a["tipo_info"].startswith("Especificación") or not pat or pat[0] == "#" or not re.search(pat, a["texto"]) or i["alcance"] and a["espacios"] and not a["espacios"] & set(i["alcance"]): return None
        if a["paginas"] == 1 and a["tipo_info"] != "Plano" and a["lee"] != "no": return None
        if a["paginas"] == 1 and not pat.startswith(PISOS):         # una figura de una sola hoja es el plano, aunque esté guardada con los documentos
            a["dice"][i["clave"]] = "Es un plano de una sola hoja, guardado con los documentos"
            return "si"
        return "duda"
    zonas = i["grupo"] == "zonas"
    if i["hoja"] == "ESM" and not metalico(a): return None
    # espacio
    duda = False
    if i["alcance"]:
        if a["espacios"]:
            if not a["espacios"] & set(i["alcance"]): return None
        elif a["dudosos"]:
            if not a["dudosos"] & set(i["alcance"]): return None
            duda = True
        elif zonas or a["urbano"]: return None
        elif i["grupo"] == "documentos": duda = len(edificios) > 1 or i["alcance"] != [edificios[0]["nombre"]]
        elif i["modelo"] and len(edificios) > 1: duda = True        # un modelo sin nombre de torre, habiendo varias
    elif i["grupo"] == "urbanismo" and i["modelo"]:
        if a["espacios"] or not (a["urbano"] or i["hoja"] == "GEO"): return None
    elif i["grupo"] == "urbanismo" and (a["espacios"] or a["dudosos"]) and not a["urbano"] and not norma(i["nombre"]) in COMP_FILE: return None
    if i["modelo"]:
        t = norma(i["seccion"])
        if i["hoja"] == "HSA" and ("ABASTOS" in t) != ("DESAG" in t):
            es_des = bool(re.search(r"DESAG|RESIDUAL|LLUVIA|\bHS?D\b", a["texto"]))
            if es_des != ("DESAG" in t): return None
        if a["ext"] == "ifc" and a["lee"] == "si" and i["piezas"]:
            si, no = contenido.piezas(a, i["piezas"], norma)
            a["dice"][i["clave"]] = f"El modelo trae: {', '.join(si) or 'nada de lo pedido'}." + (f" No encontré: {', '.join(no)}." if no else "")
            if no and not si: return "duda"
        return "duda" if duda else "si"
    if clase_doc and a["lee"] == "si" and (a["es"] or a["propuesta"]):         # manda lo que el documento trae
        dice = a["es"].get(clase_doc) or (clase_doc == "coordinacion" and a["propuesta"].startswith("Informe de coordinación") and "Informe con hallazgos y recomendaciones sobre la red")
        if dice:
            a["dice"][i["clave"]] = dice
            return "duda" if duda else "si"
        if a["propuesta"] or not re.search(regla_de(i) or "$^", a["contexto"]): return None
    if a["propuesta"] and a["lee"] == "si": return None                       # tiene su propia fila complementaria
    pat = regla_de(i)
    if pat == "#LICENCIA":
        ok = a["licencia"] and "plano" in a["clase"] and any(re.search(r"CURADURIA|PLANOS", norma(c)) for c in a["ruta"].split("/")) and re.search(r"PISO|NIVEL|FACHADA|CORTE|SECCION|SOTANO|CUB", a["texto"])
        return ("duda" if duda else "si") if ok else None
    if a["licencia"] and "LICENCIA" not in n: return None            # los pliegos de curaduría solo respaldan la licencia
    if zonas and i["espacio"] and a["espacios"]:
        if a["titulos"]: a["dice"][i["clave"]] = f"Títulos: {'; '.join(t[1][:60] for t in a['titulos'][:3])}"
        return "si"         # el detalle de un espacio lo cubre cualquier plano de ese espacio
    if zonas and duda: return "duda"
    if pat:
        por_nombre, (fuerza, dice) = bool(re.search(pat, a["contexto"])), contenido.prueba(i, a, pat, n) if a["lee"] == "si" else (0, "")
        if a["lee"] != "si": return ("duda" if duda else "si") if por_nombre else None
        if not por_nombre and (fuerza < 1 or a["tipo_info"] in AJENOS and not (fuerza >= 1 and a["tipo_info"].startswith("Formato de entregables")) or i["grupo"] == "urbanismo" and not a["urbano"] and n not in COMP_FILE): return None
        if por_nombre and not fuerza and not duda and "plano" in a["clase"] and a["en_planos"] and re.search(pat, a["texto"]) and not any(t[3] for t in a["titulos"]):
            a["dice"][i["clave"]] = "El nombre del plano lo dice; adentro no hay un título que lo confirme ni que lo contradiga"
            return "si"
        if not fuerza and not duda and clase_doc in ("cantidades", "presupuesto") and a["ext"] in ("xlsx", "xlsm", "xls", "xlsb") and re.search(pat, a["texto"]):
            a["dice"][i["clave"]] = "Es una hoja de cálculo y su nombre lo dice"
            return "si"
        a["dice"][i["clave"]] = dice or "El nombre lo sugiere, pero el contenido del archivo no lo confirma"
        return "si" if not duda and (fuerza == 2 or por_nombre and fuerza) else "duda"
    raiz = lambda t: {w[:7] for w in re.findall(r"[A-Z]{6,}", t)} - {"DISENO", "DETALLE", "PLANOS", "PROYECT", "ESPACIO", "GENERAL", "INFORME"}
    return "duda" if len(raiz(n) & raiz(a["texto"])) >= 2 else None


def probable(i, a):
    """Sugerencias por el tipo de plano: la persona las acepta o las deja."""
    if a["motivo"] or i["clase"] != "plano" or "plano" not in a["clase"] or i["alcance"] and a["espacios"] and not a["espacios"] & set(i["alcance"]): return False
    por = next((p for d, h, ent, pat, p in PROBABLES if d in a["discs"] and h == i["hoja"] and re.search(ent, norma(i["nombre"])) and re.search(pat, a["texto"])), None)
    if por: a["dice"][i["clave"]] = por
    return bool(por)


def juntar_hojas(items, leidos):
    """El PDF con todas las hojas de un plano cubre lo mismo que sus DWG, cuando cada DWG se llama igual más el nombre de la hoja."""
    for p in leidos:
        if p["ext"] != "pdf" or p["motivo"] or "plano" not in p["clase"] or not p["estado"]: continue
        hojas = {a["texto"] for a in leidos if a["ext"] == "dwg" and not a["motivo"] and a["texto"].startswith(p["texto"] + " ")}
        if len(hojas) < 2 or p["paginas"] and p["paginas"] != len(hojas): continue
        for i in items:
            suyo = next((a for a in i["hallados"] if a["ext"] == "dwg" and a["texto"] in hojas), None)
            if suyo and p not in i["hallados"]:
                i["hallados"].append(p); i["dudas"] = [d for d in i["dudas"] if d is not p]
                p["dice"][i["clave"]] = f"Reúne las {len(hojas)} hojas que están en DWG; esta es «{suyo['nombre'][:80]}»"


def suplir(items, leidos):
    """Filas sin archivo propio que cubre otro archivo, o los archivos de otra fila de la misma hoja."""
    def poner(i, archivos, por):
        i["hallados"] = i["hallados"] + [a for a in archivos if a not in i["hallados"]]
        i["dudas"] = [d for d in i["dudas"] if d not in i["hallados"]] if len(i["hallados"]) > len(archivos) else []
        for a in archivos: a["dice"].setdefault(i["clave"], por)
    for i in (x for x in items if not x["modelo"]):
        n = norma(i["nombre"])
        for hojas, ent, clase, discs, pat, por, siempre in SUSTITUTOS:
            if i["hallados"] and not siempre or i["hoja"] not in hojas or i["clase"] != clase or not re.search(ent, n): continue
            v = [a for a in leidos if not a["motivo"] and not a["general"] and clase in a["clase"] and a["discs"] & (discs or {i["hoja"]}) and re.search(pat, a["texto"])
                 and (not i["alcance"] or not a["espacios"] or a["espacios"] & set(i["alcance"]))]
            if v: poner(i, v, por); break
        if i["hallados"]: continue
        for hojas, ent, nombre, pats, por in DENTRO:
            if i["hoja"] not in hojas or not re.search(ent, n): continue
            for a in leidos:
                if a["motivo"] or a["general"] or a["lee"] != "si" or i["hoja"] not in a["discs"] or not re.search(nombre, a["texto"]) or i["clase"] not in a["clase"] and "documento" not in a["clase"]: continue
                citas = [next((t for t in a["textos"] if re.search(p, t)), "") for p in pats]
                if all(citas): poner(i, [a], f"{por}: «{'» y «'.join(c[:70].capitalize() for c in citas)}»")
    propias = {id(i): i["hallados"] for i in items}
    for i in (x for x in items if not x["modelo"]):
        for hojas, ent, de, por in EQUIVALENTES:
            if hojas and i["hoja"] not in hojas or not re.search(ent, norma(i["nombre"])): continue
            if i["hallados"] and not all(a["general"] for a in i["hallados"]): break
            v = [a for x in items if x["hoja"] == i["hoja"] and not x["modelo"] and x is not i and re.search(de, norma(x["nombre"])) and (not i["espacio"] or x["espacio"] in (None, i["espacio"])) for a in propias[id(x)]]
            if v: poner(i, {id(a): a for a in v}.values(), por); break


def no_exigida(i, leidos, cfg, pesos, items):
    """Por qué una fila sin archivo no resta, o ''. Son reglas del equipo: recomendables, y las que dependen del proyecto."""
    n = norma(i["nombre"])
    por = next((p for hs, ent, p in RECOMENDABLES if (hs is None or i["hoja"] in hs) and re.search(ent, n)), "")
    if por: return por
    if not pesos["predimensionar"] and re.search(r"^INFORME DE PREDIMENSIONAMIENTO", n):
        red = re.search(r"ABASTOS|DESAGUES", n)                      # la memoria de una red no reemplaza el informe de la otra
        ya = [a for x in items if x["hoja"] == i["hoja"] and x["clase"] == "documento" and re.search(r"^MEMORIA|^INFORME DE (?:DISENO|SEGURIDAD)", norma(x["nombre"])) and (not red or red[0] in norma(x["nombre"]))
              for a in x["hallados"] if not re.search(r"PRELIMINAR|PREDIMENSION|DIAGNOSTICO|PISCINA|\bPIS\b", a["texto"])]
        if ya: return f"El diseño definitivo ya está en «{min(ya, key=lambda a: a['estado'] != 'Completado')['nombre'][:60]}», así que el predimensionamiento ya no hace falta"
    edificios, varias = [e for e in cfg["espacios"] if e["tipo"] not in ZONAS], any(e["tipo"] == "torre" for e in cfg.get("fuera", []))
    if len(edificios) == 1 and len(cfg["espacios"]) == 1 and varias and i["hoja"] in MEP and re.search(r"ZONAS TECNICAS Y DE SERVICIO", n) and "CUBIERTA" not in n: return "Se evalúa una sola torre: las zonas técnicas y de servicio son del conjunto"
    vivos = [a for a in leidos if not a["motivo"] and not a["general"] and a["lee"] == "si"]
    if varias and len(cfg["espacios"]) == 1 and i["clase"] == "plano" and "PARQUEADERO" in n and not any("ARQ" in a["discs"] and "plano" in a["clase"] and re.search(PISOS, a["texto"]) and not re.search(r"\bDET", a["texto"])
            and any(re.search(CONDICIONADAS[0][2], t) and not re.search(r"LIMITE|COLINDA|\bTORRE \d", t) for t in [a["texto"], *(x[0] for x in a["titulos"])]) for a in vivos): return "Se evalúa una sola torre y ninguna de sus plantas es de parqueaderos"
    for h, ent, clase, donde, pat, que in SI_SE_MENCIONA:
        if h != i["hoja"] or not re.search(ent, n): continue
        base = [a for a in leidos if not a["motivo"] and not a["general"] and h in a["discs"] and clase in a["clase"]]
        vistos, todos = {a["nombre"] for a in base if a["lee"] == "si"}, {a["nombre"] for a in base}
        cita = next(((a, t) for a in base for t in [a["texto"], *(a["textos"] if donde == "texto" else [x[0] for x in a["titulos"]])] if re.search(pat, t)), None)
        if cita: i["exige"] = f"Se exige porque «{cita[0]['nombre'][:60]}» dice: «{cita[1][:110].capitalize()}»."
        elif vistos or clase == "plano" and len(todos) >= 5:        # con muchos planos basta su nombre
            return f"Solo se exige si el proyecto lo pide: revisé {len(todos)} {"archivo" if len(todos) == 1 else "archivos"} ({len(vistos)} por dentro) y no encontré {que}"
    if i["hoja"] == "ARQ" and re.search(SIN_ACABADOS, n):
        vis = next((a for a in vivos if "ARQ" in a["discs"] and any(re.search(VIS, t) for t in a["textos"])), None)
        if vis: return f"Es vivienda de interés social o se entrega sin acabados, según «{vis['nombre'][:60]}»"
    return ""


def no_aplican(items, leidos, dicho, cfg, pesos):
    """Filas que no suman ni restan: {clave: motivo}. Manda lo que diga la persona."""
    res = {}
    for i in items:
        if i["clave"] in dicho:
            if dicho[i["clave"]]: res[i["clave"]] = "Lo marcó la persona"
            continue
        if not i["modelo"] and not i["hallados"] and (por := no_exigida(i, leidos, cfg, pesos, items)): res[i["clave"]] = por; continue
        regla = next(((hs, pat, que) for hs, ent, pat, que in CONDICIONADAS if (hs is None or i["hoja"] in hs) and i["clase"] == "plano" and re.search(ent, norma(i["nombre"]))), None)
        if not regla or i["hallados"]: continue
        hs, pat, que = regla
        base = [a for a in leidos if not a["motivo"] and "plano" in a["clase"] and (a["discs"] & hs and metalico(a) if hs else "ARQ" in a["discs"] and re.search(PISOS, a["texto"]) and not re.search(r"\bDET", a["texto"]))
                and (not i["alcance"] or not a["espacios"] or a["espacios"] & set(i["alcance"]))]
        if len({a["texto"] for a in base if a["lee"] == "si"}) < (1 if hs else 2) or any(a["lee"] != "si" for a in base if a["ext"] == "pdf"): continue      # sin leerlas todas no se descuenta nada
        if not any(re.search(pat, t) for a in base for t in [a["texto"], *a["textos"]]):
            res[i["clave"]] = f"Leí {len({a['nombre'] for a in base})} planos y ninguno menciona {que}"
    return res


# Los grupos de filas sin archivo: (clave, cómo se llama, si resta, qué significa)
CASOS = [("falta", "Falta el archivo", True, "El proyecto lo necesita y no encontré un archivo que lo cubra. Resta avance."),
         ("confirmar", "Hay un archivo probable", True, "Encontré un archivo que podría cubrirla, pero no estoy seguro. Resta hasta que lo aceptes."),
         ("no_aplica", "Descartada: no aplica", False, "El proyecto no la necesita. No suma ni resta."),
         ("recomendable", "Descartada: solo es recomendable", False, "Es bueno tenerla, pero no es obligatoria. No suma ni resta."),
         ("propuesta", "Propuesta complementaria", False, "No está en el maestro: la propuse por norma o por práctica. No suma ni resta, salvo que marques que los complementos cuentan.")]


def razonar(i, leidos, disciplina):
    """Por qué una fila está sin archivo, en palabras sencillas: caso, explicación y qué hacer."""
    if i["hallados"]: return
    if i["na"]:
        i["caso"], i["porque"] = "recomendable" if i["na"].startswith("Recomendable") else "no_aplica", i["na"].rstrip(".") + "."
        i["hacer"] = "Nada. Si en este proyecto sí hace falta, pulsa «Volver a exigir»."
        return
    clase = {"modelo": "modelos", "plano": "planos", "documento": "documentos"}[i["clase"]]
    base = {a["nombre"]: a["lee"] == "si" for a in leidos if not a["motivo"] and not a["general"] and i["hoja"] in a["discs"] and i["clase"] in a["clase"]}
    busque = f"No hay {clase} de {disciplina} en lo que se evalúa." if not base else f"Revisé {len(base)} {clase} de {disciplina}" + (f" ({sum(base.values())} por dentro)" if i["clase"] != "modelo" else "") + " y ninguno trae esto en su nombre, su rótulo ni sus títulos."
    if i["estado"] != "Abierto": busque = f"Alguien la marcó «{i['estado']}» en el Excel, pero no tiene archivo. " + busque
    if i.get("complemento") and not i["peso"]: i["caso"], i["porque"], i["hacer"] = "propuesta", "No está en el maestro. " + busque, "Decide con el especialista si el proyecto la necesita."
    elif i["dudas"]:
        a = i["dudas"][0]
        i["caso"], i["porque"] = "confirmar", f"Podría ser «{a['nombre'][:90]}». {a['dice'].get(i['clave'], '') or 'El nombre lo sugiere'}".rstrip(".") + "."
        i["hacer"] = "Abre el archivo. Si la cubre, pulsa «Aceptar»; si no, pide el que falta."
    else:
        i["caso"], i["porque"] = "falta", " ".join(x for x in (busque, i.get("exige", "")) if x)
        i["hacer"] = f"Pídelo al diseñador de {disciplina}. Si ya está con otro nombre, asígnalo; si no hace falta, pulsa «No aplica a este proyecto»."


def hoja_sin_archivo(wb, items):
    """La hoja FILAS SIN ARCHIVO: todas, agrupadas por caso y con lo que restan."""
    if HOJA_SIN in wb.sheetnames: del wb[HOJA_SIN]
    ws, orden = wb.create_sheet(HOJA_SIN, 1), [c[0] for c in CASOS]
    ws.append(["GRUPO", "FILAS", "PUNTOS QUE RESTAN", "QUÉ SIGNIFICA"])
    for clave, nombre, _, dice in CASOS:
        v = [i for i in items if i.get("caso") == clave]
        ws.append([nombre, len(v), round(sum(i["puntos"] for i in v), 1), dice])
    ws.append([]); ws.append(["GRUPO", "DISCIPLINA", "FILA", "ENTREGABLE", "POR QUÉ ESTÁ SIN ARCHIVO", "QUÉ HACER", "PUNTOS QUE RESTA", "ARCHIVO PROBABLE"])
    cabeza, nombres = ws.max_row, {c[0]: c[1] for c in CASOS}
    for i in sorted((i for i in items if i.get("caso")), key=lambda i: (orden.index(i["caso"]), -i["puntos"], i["hoja"], i["fila"])):
        ws.append([nombres[i["caso"]], i["hoja"], i["fila"], seguro((f"Modelo: {i['seccion']}" if i["modelo"] else i["nombre"])), seguro(i["porque"]), i["hacer"], round(i["puntos"], 2), seguro("\n".join(dict.fromkeys(a["nombre"] for a in i["dudas"][:4]))) or None])
    vestir(ws, {"A": 34, "B": 14, "C": 20, "D": 70, "E": 80, "F": 60, "G": 18, "H": 60}, {1, cabeza})
    if ws.max_row > cabeza: ws.auto_filter.ref = f"A{cabeza}:H{ws.max_row}"


def refs(texto, hoja, totales):
    """Filas que suma una fórmula de AVANCE arriba y abajo; None si apunta a otra hoja. Una fila TOTAL vale por sus ítems."""
    filas, ajenas, den = set(), False, set()
    for hj, c, a, _, b in re.findall(r"([A-Z]{3})!([A-Z])(\d+)(:[A-Z](\d+))?", str(texto)):
        if hj != hoja: ajenas = True
        (filas if c == "N" else den).update(range(int(a), int(b or a) + 1))
    abrir_total = lambda fs: {x for f in fs for x in totales.get((hoja, f), [f])}
    return None if ajenas else (abrir_total(filas), abrir_total(den))


def totales_de(items):
    t = defaultdict(list)
    for i in items:
        if i["total"]: t[(i["hoja"], i["total"])].append(i["fila"])
    return t


def revisar_totales(wb, items):
    """Las filas TOTAL deben sumar todos los ítems de su bloque."""
    cambios = []
    por = {(i["hoja"], i["fila"]): i for i in items}
    for (h, f), filas in totales_de(items).items():
        c = por[(h, filas[0])]["cols"]
        for k in ("avance", "peso"):
            L, cel = letra(c[k]), wb[h].cell(f, c[k])
            m = re.fullmatch(r"=\+?(?:SUM\()?[A-Z]+(\d+)(?::[A-Z]+(\d+))?\)?", str(cel.value or ""))
            if m and set(filas) <= set(range(int(m[1]), int(m[2] or m[1]) + 1)): continue
            if k == "avance" and cel.value is None: continue
            cambios.append(f"{h} {L}{f}: el TOTAL no sumaba todos los entregables de su bloque")
            cel.value = f"=SUM({L}{min(filas)}:{L}{max(filas)})"
    return cambios


def revisar_avance(wb, items, cfg):
    """Corrige en AVANCE las fórmulas que suman otra hoja o filas distintas arriba y abajo. Solo en archivos hechos a mano."""
    ws, cambios, tot = wb["AVANCE"], [], totales_de(items)
    col_peso = {i["hoja"]: letra(i["cols"]["peso"]) for i in items}
    rot, actual = {}, None
    for c in range(2, ws.max_column + 1):
        actual = ws.cell(1, c).value or actual
        rot[c] = (norma(actual), norma(ws.cell(2, c).value))
    edif = {norma(e["nombre"]): e["nombre"] for e in cfg["espacios"] if e["tipo"] not in ZONAS}
    ult = 2
    for r in range(3, ws.max_row + 1):
        m = re.search(r"-\s*([A-Z]{3})\s*$", str(ws.cell(r, 1).value or ""))
        if not m or m[1] not in col_peso: continue
        ult, hoja, usadas = r, m[1], set()
        for c, (arriba, abajo) in rot.items():
            v = ws.cell(r, c).value
            if not isinstance(v, str) or "!" not in v: continue
            f = refs(v, hoja, tot)
            if f and f[0] == f[1]: usadas |= f[0]; continue
            if f: filas = [i["fila"] for i in items if i["hoja"] == hoja and i["fila"] in f[0]]
            else:
                clave = edif.get(arriba)
                modelo = "MODELA" in abajo
                filas = [i["fila"] for i in items if i["hoja"] == hoja and i["modelo"] == modelo and i["fila"] not in usadas and
                         (i["espacio"] == clave if clave else i["grupo"] == "zonas" if "ZONAS" in arriba else i["grupo"] == "urbanismo")]
            usadas.update(filas)
            nueva = formula(hoja, filas).replace(f"{hoja}!O", f"{hoja}!{col_peso[hoja]}")
            nueva = re.sub(rf":O(\d)", rf":{col_peso[hoja]}\1", nueva)
            ws.cell(r, c).value = nueva
            cambios.append(f"AVANCE {letra(c)}{r} ({hoja}, {rot[c][0].lower()}): " + ("sumaba otra hoja" if not f else "numerador y denominador sumaban filas distintas"))
    fin = max((c for c in rot if ws.cell(2, c).value), default=2)
    for r in range(ult + 1, ws.max_row + 1):
        for c in range(1, ws.max_column + 1):
            if isinstance(ws.cell(r, c).value, (int, float)) and "PROMEDIO" in " ".join(norma(ws.cell(r, k).value) for k in range(1, c)):
                ws.cell(r, c).value = f"=AVERAGE({letra(c)}3:{letra(c)}{ult})"
                cambios.append(f"AVANCE {letra(c)}{r}: el promedio general era un número escrito a mano y ahora se calcula")
    return cambios


def resumen(wb, items, pesos=None):
    """Los porcentajes de AVANCE calculados con sus propias fórmulas, para mostrarlos sin abrir Excel."""
    ws, por = wb["AVANCE"], {(i["hoja"], i["fila"]): i for i in items}
    cab, actual, filas, tot = [], None, [], totales_de(items)
    cols = [c for c in range(2, ws.max_column + 1) if ws.cell(2, c).value and "PROMEDIO" not in norma(ws.cell(2, c).value)]
    for c in range(2, ws.max_column + 1):
        actual = ws.cell(1, c).value or actual
        if c in cols: cab.append([str(actual), str(ws.cell(2, c).value)])
    for r in range(3, ws.max_row + 1):
        m = re.search(r"-\s*([A-Z]{3})\s*$", str(ws.cell(r, 1).value or ""))
        if not m or m[1] not in wb.sheetnames: continue
        vals = []
        for c in cols:
            f = refs(ws.cell(r, c).value, m[1], tot) if "!" in str(ws.cell(r, c).value) else None
            its = [por[(m[1], x)] for x in (f[0] if f else ()) if (m[1], x) in por]
            den = sum(i["peso"] for i in its)
            vals.append(sum(i["peso"] * VALOR[i["estado"]] for i in its) / den if den else None)
        reales = [v for v in vals if v is not None]
        total = sum(reales) / len(reales) if reales else None
        if pesos: total = ponderacion.ponderar(dict(zip(cols, vals)), ponderacion.columnas(ws, norma), pesos)
        filas.append({"hoja": m[1], "nombre": str(ws.cell(r, 1).value), "celdas": vals, "total": total})
    con = [f["total"] for f in filas if f["total"] is not None]
    return {"columnas": cab, "filas": filas, "total": sum(con) / len(con) if con else 0}


def linea(i):
    """Lo que la pantalla necesita para ubicar una fila en la matriz."""
    return {"clave": i["clave"], "hoja": i["hoja"], "fila": i["fila"], "nombre": (i["seccion"] or "Modelo") if i["modelo"] else i["nombre"], "seccion": i["seccion"],
            "espacio": i["espacio"] or {"urbanismo": "Urbanismo", "documentos": "Documentos"}.get(i["grupo"], "General"), "clase": i["clase"], "tipo": i["tipo"], "complemento": norma(i["nombre"]) in COMP_FILE}


def lineas(excel):
    """Las filas que tendría el Excel con la selección actual, antes de buscar los archivos."""
    wb = abrir(excel)
    cfg = leer_app(wb)["cfg"]
    return [linea(i) for h in wb.sheetnames if h in CARPETAS and es_hoja(wb[h]) for i in items_de(wb[h], cfg)]


def leer_coordinador(ruta, items):
    """Avance que declara el coordinador y su fila para cada entregable."""
    wb = abrir(ruta)
    if "AVANCE" not in wb.sheetnames or not any(h in CARPETAS and es_hoja(wb[h]) for h in wb.sheetnames):
        raise Aviso("El Excel del coordinador no tiene el formato de entregables mínimos: faltan la hoja AVANCE o las hojas por disciplina.")
    cfg = (leer_app(wb) or {}).get("cfg") or config_heredada(wb)
    suyos = [i for h in wb.sheetnames if h in CARPETAS and es_hoja(wb[h]) for i in items_de(wb[h], cfg)]
    coordinador.pareja(items, suyos, norma, con_mencion)
    return {"omitidas": [h for h in wb.sheetnames if h in CARPETAS and not es_hoja(wb[h])], "declarado": coordinador.declarado(ruta), "recalculado": resumen(wb, suyos)["total"], "filas": len(suyos), "marcadas": sum(i["estado"] != "Abierto" for i in suyos), "unidas": sum(bool(i["coord"]) for i in items)}


def hoja_coordinador(wb, suyo, items, pesos):
    """Compara y deja la hoja COORDINADOR. Los estados del Excel no cambian por lo declarado."""
    difs = suyo["diferencias"] = coordinador.comparar(items, ESTADOS)
    juntas = [i for i in items if i["coord"]]
    guard = [(i, i["estado"]) for i in items]
    for i in items: i["estado"] = max((a["estado"] for a in i["hallados"]), key=ESTADOS.index, default="Abierto")
    suyo["mismas_archivos"] = resumen(wb, juntas, pesos)["total"]           # las dos cifras sobre las mismas filas: las que él maneja
    for i in juntas: i["estado"] = i["coord"]["estado"]
    suyo["mismas_coordinador"] = resumen(wb, juntas, pesos)["total"]
    for i, e in guard: i["estado"] = e
    suyo["por_coord"] = sum(bool(i.get("por_coord")) for i in items)
    ws = wb.create_sheet(HOJA_COORD)
    por = lambda v: None if v is None else round(v, 4)
    ws.append(["COMPARACIÓN CON EL EXCEL DEL COORDINADOR"])
    for t, v in (("Avance que muestra su Excel", suyo["declarado"]), ("Lo que declara el coordinador, en las filas que tienen los dos", suyo["mismas_coordinador"]), ("Lo que tiene archivo en Trimble, en esas mismas filas", suyo["mismas_archivos"])):
        ws.append([t, por(v)]); ws.cell(ws.max_row, 2).number_format = "0.0%"
    ws.append(["Entregables que tomaron archivos de su Excel", suyo["por_coord"]]); ws.append([])
    ws.append(["DIFERENCIA", "HOJA", "FILA", "ENTREGABLE", "ESPACIO", "ESTADO SEGÚN EL COORDINADOR", "ESTADO SEGÚN LOS ARCHIVOS", "ARCHIVOS EN TRIMBLE", "ARCHIVOS QUE CITA Y NO ENCONTRÉ", "RESPUESTA"])
    cab = ws.max_row
    for d in sorted(difs, key=lambda d: coordinador.ORDEN.index(d["dif"])):
        ws.append([d["dif"], d["hoja"], d["fila"], seguro(d["nombre"]), d["espacio"], d["suyo"] or None, d["tiene"], *(seguro("\n".join(d[k])) or None for k in ("archivos", "faltan"))])
    vestir(ws, {"A": 50, "B": 14, "C": 8, "D": 70, "E": 18, "F": 20, "G": 20, "H": 60, "I": 50, "J": 40}, {1, cab})
    if difs: ws.auto_filter.ref = f"A{cab}:J{ws.max_row}"


def diligenciar(excel, archivos, salida, manual=None, alias=None, coord=None, pesos=None, na=None):
    """Asigna a cada entregable los archivos que lo cubren, pone el estado y recalcula el avance."""
    wb, manual = abrir(excel), manual or {}
    if "AVANCE" not in wb.sheetnames or not any(h in CARPETAS and es_hoja(wb[h]) for h in wb.sheetnames):
        raise Aviso("Ese Excel no tiene el formato de entregables mínimos: faltan la hoja AVANCE o las hojas por disciplina.")
    app = leer_app(wb) or {"cfg": config_heredada(wb), "auto": {}}
    cfg, auto, cambios = app["cfg"], app["auto"], []
    manual = {**app.get("manual", {}), **manual}
    for e in cfg["espacios"]: e["alias"] = (alias or {}).get(e["nombre"], e.get("alias", ""))
    items = [i for h in wb.sheetnames if h in CARPETAS and es_hoja(wb[h]) for i in items_de(wb[h], cfg)]
    if cfg.get("heredada"):
        for h in {i["hoja"]: 1 for i in items}:
            malas = 0
            for i in (x for x in items if x["hoja"] == h):
                m, p = (letra(i["cols"][k]) for k in ("estado", "peso"))
                cel = wb[h].cell(i["fila"], i["cols"]["avance"])
                if f"{p}{i['fila']}*0.6" not in str(cel.value).replace(" ", ""): malas += 1
                cel.value = f'=IF({m}{i["fila"]}="Abierto",0%,IF({m}{i["fila"]}="En curso",{p}{i["fila"]}*0.6,{p}{i["fila"]}))'
            if malas: cambios.append(f"{h}: {malas} fórmulas de la columna GRAL no usaban la columna ASIGNACIÓN")
        cambios += revisar_totales(wb, items) + revisar_avance(wb, items, cfg)
    leidos = [leer_archivo(a, cfg["espacios"], cfg.get("fuera", []), cfg.get("urbanismo", True)) | {"dice": {}} for a in archivos]
    contenido.preparar(leidos, norma)
    for a in leidos:
        if cfg.get("fuera") and not a["motivo"] and not a["espacios"] and a["titulos"]:      # el nombre no dice el edificio, pero el rótulo o los títulos sí
            t = " | ".join(x[0] for x in a["titulos"][:20])
            otros = [e["nombre"] for e in cfg["fuera"] if e["tipo"] in ("torre", "plataforma") and patron_espacio(e).search(t)]
            if otros and not any(patron_espacio(e).search(t) for e in cfg["espacios"]): a["fuera"] = ", ".join(otros); a["motivo"] = f"No es de lo que se evalúa: su contenido es de {a['fuera']}"
        faltan = a["discs"] and "descontadas" in cfg and not a["discs"] & set(wb.sheetnames)
        if faltan and not a["motivo"]: a["fuera"], a["motivo"] = "disciplina", f"Su disciplina ({', '.join(sorted(a['discs']))}) se descontó de la evaluación"
    torres = [e["nombre"] for e in cfg["espacios"] if e["tipo"] == "torre"]
    for a in leidos:                                                # el proyecto completo en un archivo: cubre la torre aunque el nombre solo mencione una zona
        if len(torres) == 1 and a["espacios"] and {"Plantas", "Fachadas", "Cortes y secciones"} <= {c for c, _ in a["componentes"]}: a["espacios"].add(torres[0])
    for a in leidos: a["tipo_info"], a["tipo_por"] = contenido.tipo(a, norma)
    for a in leidos:
        if a["tipo_por"] == "carpeta" and a["tipo_info"].startswith(("Especif", "Ensayo")): a["es"] = {}      # la tabla de una ficha no es el presupuesto del proyecto
    for a in leidos: contenido.tramites(a, norma)
    hubo_lectura = any(a["lectura"] for a in leidos)
    for i in items: i["piezas"] = [str(v) for f in range(i["fila"], i["fin"] + 1) if (v := wb[i["hoja"]].cell(f, i["cols"]["nombre"]).value)] if i["modelo"] else []
    por_nombre = {a["nombre"]: a for a in leidos if a["estado"]}      # si el archivo cambió de carpeta, se sigue por el nombre
    por_ruta = {f"{a['ruta']}/{a['nombre']}": a for a in leidos}
    edificios = [e for e in cfg["espacios"] if e["tipo"] not in ZONAS]
    destinos, sin_respaldo = defaultdict(list), []
    suyo = leer_coordinador(coord, items) if coord else None
    buscar = coordinador.buscador(leidos, norma) if suyo else None
    if cfg.get("heredada"): pesos = None                            # un Excel hecho a mano conserva sus pesos y su promedio
    else: pesos = cfg["pesos"] = ponderacion.validar(pesos or cfg.get("pesos"))
    for i in items:
        juicio = [(cubre(i, a, edificios), a) for a in leidos]
        i["dudas"] = [a for j, a in juicio if j == "duda"]
        i["hallados"] = [a for j, a in juicio if j == "si"]
        if not i["hallados"]: i["dudas"] += [a for j, a in juicio if not j and probable(i, a)]
        if i["modelo"] and i["dudas"] and any(a["ext"] == "ifc" and "nada de lo pedido" in a["dice"].get(i["clave"], "") for a in i["dudas"]) and not any(a["ext"] == "ifc" for a in i["hallados"]):
            i["dudas"], i["hallados"] = i["dudas"] + i["hallados"], []   # si el IFC no trae las piezas, el RVT que no se puede abrir tampoco se da por bueno
        if i["clave"] in manual:                                    # lo que decida la persona manda sobre la búsqueda
            dicho = [por_ruta.get(x) or por_nombre.get(x.rsplit("/", 1)[-1]) for x in manual[i["clave"]]]
            dicho = [a for a in dicho if a and a["estado"]]
            if dicho or not manual[i["clave"]]: i["hallados"], i["dudas"], i["manual"] = dicho, [], True
        if suyo and not i.get("manual"): coordinador.aplicar(i, buscar)
    juntar_hojas([i for i in items if not i.get("manual")], leidos)
    if not cfg.get("heredada"): suplir([i for i in items if not i.get("manual")], leidos)
    dicho_na = {k: v for k, v in {**app.get("na", {}), **(na or {})}.items() if v is not None}      # None: vuelve a lo que propongan las reglas
    fuera_na = {} if cfg.get("heredada") else no_aplican(items, leidos, dicho_na, cfg, pesos)
    for i in items: i["na"] = fuera_na.get(i["clave"], "")
    if pesos:
        ponderacion.repartir(wb, items, app, pesos, norma, COMP_FILE)
        ponderacion.formulas(wb["AVANCE"], pesos, norma)
    nombres_hoja = {m[2]: m[1].strip() for r in wb["AVANCE"].iter_rows(max_col=1, values_only=True) if (m := re.match(r"(.+?)-\s*([A-Z]{3})\s*$", str(r[0] or "")))}
    for i in items:
        ws, c, f = wb[i["hoja"]], i["cols"], i["fila"]
        previo = auto.get(i["clave"], {})
        mano = i["estado"] != previo.get("estado", "Abierto" if not cfg.get("heredada") else i["estado"])
        if cfg.get("heredada") and not previo: mano = i["estado"] != "Abierto"
        celda = lambda k: ws.cell(f, c[k])
        texto_auto = not i["archivos"] or i["archivos"] == previo.get("archivos")
        hall = sorted(i["hallados"], key=lambda a: (a["estado"] != "Completado", a["nombre"]))
        nuevo = max((a["estado"] for a in hall), key=ESTADOS.index, default="Abierto")
        antes = i["estado"]
        if mano: nuevo = antes                                      # estado escrito por una persona: se respeta
        texto, nota = previo.get("archivos") if not texto_auto else None, None
        if hall:
            nombres = list(dict.fromkeys(a["nombre"] for a in hall))
            texto = "\n".join(nombres[:MAX_NOMBRES]) + (f"\n… y {len(nombres) - MAX_NOMBRES} más (hoja {HOJA_ARCHIVOS})" if len(nombres) > MAX_NOMBRES else "")
            texto = seguro(texto)
            carpetas = list(dict.fromkeys(a["ruta"] for a in hall))
            exts = {a["ext"] for a in hall}
            if i["clase"] == "plano" and "DWG" in i["tipo"] and "PDF" in i["tipo"]:
                nota = "Está en DWG; falta el PDF." if "pdf" not in exts else "Está en PDF; falta el DWG." if "dwg" not in exts else None
            elif i["modelo"] and "RVT" in i["tipo"] and "rvt" not in exts: nota = "Está el modelo de intercambio; falta el RVT."
            if hubo_lectura and i["clase"] != "modelo" and not any(a["lee"] == "si" for a in hall): nota = f"{nota or ''} Asignado por el nombre: no se pudo leer el contenido.".strip()
            if i["modelo"] and (faltan := next((a["dice"][i["clave"]].split(" No encontré: ")[1] for a in hall if " No encontré: " in a["dice"].get(i["clave"], "")), None)): nota = f"{nota or ''} En el IFC no encontré: {faltan}".strip()
            if i.get("por_coord"): nota = f"{nota or ''} Archivos tomados del Excel del coordinador.".strip()
            for a in hall: destinos[id(a)].append(i)
        elif mano and antes != "Abierto" and not i["archivos"]: sin_respaldo.append(i)
        i["estado"] = nuevo
        razonar(i, leidos, nombres_hoja.get(i["hoja"], i["hoja"]))
        if i.get("caso") in ("falta", "confirmar", "propuesta") and not cfg.get("heredada"): nota = f"{ {'falta': 'FALTA EL ARCHIVO', 'confirmar': 'POR CONFIRMAR', 'propuesta': 'PROPUESTA COMPLEMENTARIA, no suma ni resta'}[i['caso']] }. {i['porque']}"
        if i["na"]: nota = f"{'NO OBLIGATORIO' if i['na'].startswith('Recomendable') else 'NO APLICA'}, no suma ni resta. {i['na']}."
        if texto_auto:
            celda("archivos").value = texto
            if texto: celda("archivos").alignment = Alignment(wrap_text=True, vertical="center", horizontal="left")
        if hall and "ubicacion" in c: celda("ubicacion").value = "\n".join(carpetas[:4])
        elif previo.get("archivos") and "ubicacion" in c: celda("ubicacion").value = ubicacion(i["hoja"], i["clase"])
        celda("estado").value = nuevo
        if "nota" in c and (not celda("nota").value or celda("nota").value == previo.get("nota")): celda("nota").value = nota
        if i["fin"] == f:                                           # que la fila deje ver todos los nombres
            lineas = max(sum(len(x) // 38 + 1 for x in str(celda("archivos").value or "").split("\n")), len(str(celda("nota").value or "")) // 50 + 1 if "nota" in c else 1)
            ws.row_dimensions[f].height = min(max(ws.row_dimensions[f].height or 15, 15 * lineas), 400)
        auto[i["clave"]] = {"estado": nuevo if not mano else previo.get("estado", "Abierto"), "archivos": texto if hall else None, "nota": nota}
        i |= {"estado": nuevo, "antes": antes, "nota": nota}
    if HOJA_ARCHIVOS in wb.sheetnames: del wb[HOJA_ARCHIVOS]
    ws = wb.create_sheet(HOJA_ARCHIVOS)
    ws.append(["ARCHIVO", "CARPETA EN TRIMBLE", "ESTADO SEGÚN CARPETA", "ESPACIO", "ENTREGABLES QUE CUBRE", "OBSERVACIÓN", "CÓMO SE LEYÓ", "QUÉ DICE EL ARCHIVO", "TIPO DE INFORMACIÓN", "CLASIFICACIÓN", "CONFIANZA", "DISCIPLINA", "DE DÓNDE SALE", "QUÉ TRAE POR DENTRO", "FICHA: TODO LO ENCONTRADO"])
    sueltos, sugeridos = [], defaultdict(list)
    for i in items:
        for a in i["dudas"]: sugeridos[id(a)].append(i)
    for a in sorted(leidos, key=lambda a: (a["ruta"], a["nombre"])):
        ds = destinos.get(id(a), [])
        obs = a["motivo"] if not ds else ""
        if not ds and not a["motivo"]:
            obs = "Con sugerencias por aceptar" if sugeridos[id(a)] else "Ni el nombre ni sus títulos corresponden a una fila de la lista" if a["lee"] == "si" else "El nombre no corresponde a una fila de la lista"
            if a["tipo_info"] in AJENOS and not sugeridos[id(a)]: obs = f"{a['tipo_info']}: no es un entregable de diseño"
            elif not a["general"] and not a["coord"]: sueltos.append(a)
        a["obs"] = obs
        a["clasif"], a["confianza"], a["disc"], a["base"] = contenido.clasificar(a, ds, sugeridos[id(a)], norma)
        if a["clasif"] == "Fila complementaria propuesta": a["obs"] = obs = f"El maestro no tiene fila para esto. Propongo: {a['propuesta']}"
        if a["tipo_info"].startswith("Archivo del sistema"): continue
        ws.append([seguro(a["nombre"]), seguro(a["ruta"]), a["estado"] or "Archivado", ", ".join(sorted(a["espacios"])) or None, "\n".join(f"{i['hoja']} fila {i['fila']}: {i['nombre'][:90]}" for i in ds[:12]) or None, obs or None,
                   como(a, hubo_lectura), seguro("\n".join(t[1][:100] for t in sorted(a["titulos"], key=lambda t: not t[3])[:6])) or None, a["tipo_info"], a["clasif"], a["confianza"], a["disc"], a["base"], seguro("\n".join(f"{c}: {'; '.join(v[:4])}" for c, v in a["componentes"])) or None, seguro("\n".join(contenido.ficha(a)))[:8000] or None])
    vestir(ws, {"A": 60, "B": 60, "C": 22, "D": 26, "E": 80, "F": 50, "G": 34, "H": 60, "I": 34, "J": 28, "K": 14, "L": 18, "M": 60, "N": 70, "O": 110}, {1})
    ws.auto_filter.ref, ws.freeze_panes = f"A1:O{ws.max_row}", "A2"
    respuestas = {}                                                 # lo que la persona respondió se conserva
    if HOJA_PROPUESTAS in wb.sheetnames:
        respuestas = {(f[0], f[1]): f[5] for f in wb[HOJA_PROPUESTAS].iter_rows(min_row=2, max_col=6, values_only=True) if f[5]}
        del wb[HOJA_PROPUESTAS]
    grupos = defaultdict(list)
    for a in leidos:
        if a["clasif"] == "Fila complementaria propuesta" and a["estado"]: grupos[(a["disc"], a["propuesta"])].append(a)
    if grupos:
        ws = wb.create_sheet(HOJA_PROPUESTAS)
        ws.append(["DISCIPLINA", "FILA COMPLEMENTARIA PROPUESTA", "ESTADO SEGÚN CARPETA", "ARCHIVOS QUE LA SUSTENTAN", "CARPETA EN TRIMBLE", "¿SE INCLUYE EN EL MAESTRO?"])
        for (d, n), v in sorted(grupos.items()):
            ws.append([d, n, max((a["estado"] for a in v), key=ESTADOS.index), seguro("\n".join(dict.fromkeys(a["nombre"] for a in v))), seguro("\n".join(dict.fromkeys(a["ruta"] for a in v))), respuestas.get((d, n))])
        vestir(ws, {"A": 18, "B": 50, "C": 24, "D": 80, "E": 60, "F": 34}, {1})
    if HOJA_COORD in wb.sheetnames: del wb[HOJA_COORD]
    if suyo: hoja_coordinador(wb, suyo, items, pesos)
    escribir_app(wb, {**{k: app[k] for k in ("base", "puesto", "mano") if k in app}, "cfg": cfg, "auto": auto, "manual": manual, "na": dicho_na})
    res = resumen(wb, items, pesos)
    guard = [(i, i["estado"]) for i in items]
    for i in items:                                                 # cuánto subiría el avance si esa fila estuviera completa
        i["puntos"] = 0
        if i.get("caso") in ("falta", "confirmar") and i["peso"] and i["estado"] != "Completado":
            antes, i["estado"] = i["estado"], "Completado"
            i["puntos"], i["estado"] = 100 * (resumen(wb, items, pesos)["total"] - res["total"]), antes
    if not cfg.get("heredada"): hoja_sin_archivo(wb, items)
    guardar(wb, salida)
    for i in items: i["estado"] = max((a["estado"] for a in i["hallados"]), key=ESTADOS.index, default="Abierto")
    respaldo = resumen(wb, items, pesos)["total"]
    for i in items: i["estado"] = max((a["estado"] for a in i["hallados"] or i["dudas"] if a["estado"]), key=ESTADOS.index, default="Abierto")
    posible = resumen(wb, items, pesos)["total"]
    for i, e in guard: i["estado"] = e
    ver = lambda a: {"ruta": f"{a['ruta']}/{a['nombre']}", "nombre": a["nombre"]}
    titulos = lambda a: "Títulos: " + "; ".join(t[1][:60] for t in a["titulos"][:3]) if a["titulos"] else ""
    con = lambda a, i: ver(a) | {"dice": a["dice"].get(i["clave"], "") or titulos(a) or ("" if a["lee"] == "si" or not hubo_lectura else como(a, True))}
    return {"casos": [] if cfg.get("heredada") else [{"clave": c, "nombre": n, "resta": r, "dice": d} for c, n, r, d in CASOS], "coordinador": suyo, "pesos": pesos, "resumen": res, "respaldo": respaldo, "posible": posible, "cambios": cambios, "heredada": bool(cfg.get("heredada")), "espacios": cfg["espacios"],
            "decidido": {"na": dicho_na, "manual": manual},
            "items": [{**linea(i),
                       "estado": i["estado"], "antes": i["antes"], "nota": i["nota"], "peso": i["peso"], "nivel": i.get("nivel"), "na": i["na"], "caso": i.get("caso", ""), "porque": i.get("porque", ""), "hacer": i.get("hacer", ""), "puntos": i["puntos"], "manual": bool(i.get("manual")),
                       "archivos": [con(a, i) for a in i["hallados"]], "dudas": [con(a, i) for a in i["dudas"][:12]]} for i in items],
            "sin_respaldo": [f"{i['hoja']} fila {i['fila']}: {i['nombre']} ({i['estado']})" for i in sin_respaldo],
            "sueltos": [{**ver(a), "clasif": a["clasif"], "confianza": a["confianza"], "disc": a["disc"], "discs": sorted(a["discs"]), "sugerido": bool(sugeridos[id(a)]), "dice": "; ".join(t[1][:60] for t in a["titulos"][:3]), "como": como(a, hubo_lectura) or ""} for a in sueltos],
            "lecturas": [{**ver(a), "discs": sorted(a["discs"]), "clasif": a["clasif"], "confianza": a["confianza"], "disc": a["disc"], "base": a["base"], "tipo": a["tipo_info"], "tipo_por": a["tipo_por"], "clase": sorted(a["clase"]), "espacios": sorted(a["espacios"]), "lee": a["lee"], "como": como(a, True), "motivo": a["motivo"] or a["obs"], "componentes": a["componentes"], "propuesta": a["propuesta"], "ficha": contenido.ficha(a), "titulos": [[t[1][:100], t[2], t[3]] for t in sorted(a["titulos"], key=lambda t: not t[3])[:30]],
                          "cubre": [[f"{i['hoja']} fila {i['fila']}", i["nombre"][:90], a["dice"].get(i["clave"], "")] for i in destinos.get(id(a), [])[:40]],
                          "sugiere": [[f"{i['hoja']} fila {i['fila']}", i["nombre"][:90], a["dice"].get(i["clave"], "")] for i in sugeridos[id(a)][:15]]} for a in leidos if not a["tipo_info"].startswith("Archivo del sistema")],
            "propuestas": [{"disc": d, "nombre": n, "archivos": sorted({a["nombre"] for a in v})} for (d, n), v in sorted(grupos.items())],
            "sin_archivos": [h for h in dict.fromkeys(i["hoja"] for i in items) if not any(h in a["discs"] and not a["motivo"] for a in leidos)],
            "conteo": {"archivos": len(leidos), "usados": len(destinos), "sueltos": len(sueltos), "fuera": sum(bool(a["fuera"]) for a in leidos)},
            "alcance": {"espacios": [e["nombre"] for e in cfg["espacios"]], "fuera": [e["nombre"] for e in cfg.get("fuera", [])], "urbanismo": cfg.get("urbanismo", True), "descontadas": cfg.get("descontadas", [])}}


def como(a, hubo):
    if not hubo or a["motivo"]: return None
    if a["lee"] == "si": return "Contenido leído" + (" de la imagen escaneada" if (a["lectura"] or {}).get("vistas") else "")
    if a["lee"] == "poco": return "Abierto, casi sin textos legibles: puede ser una foto, un dibujo o un escaneo borroso. Se usa el nombre"
    return f"Solo por el nombre: {a['falla'] or 'no se leyó'}"


def seguro(t):
    """Un nombre que empieza por = se escribiría como fórmula, y Excel no admite caracteres de control."""
    t = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", t)
    return "'" + t if t.startswith(("=", "+", "@")) else t
