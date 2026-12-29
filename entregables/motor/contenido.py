"""Qué demuestra el contenido de un archivo: títulos de plano, rastros en sus textos u objetos de un modelo IFC."""
import re
from collections import Counter, defaultdict
from catalogo import CARPETA_MANDA, AJENAS, CALCULO, CLASES, COMPONENTES, CONCEDE, CUADROS, DE_PISO, DIBUJADO, FILA_DOC, PIEZAS, PISO_SOLO, PISOS, PROPUESTAS, RASTROS, SUELTO, TEMAS, TIPO_CARPETA, TIPO_EXT, TIPOS, TITULO, TRAMITES, VACIO

SIGUE = r"(?:\b(?:DE|DEL|Y|EN|PARA|LA|LAS|EL|LOS|CON|A)|^(?:PLANTAS?|PLANO|DETALLES?|DESPIECES?|CUADRO)(?: (?:REFUERZO|GENERAL|TIPICA))?)$"
MIN_TEXTOS = 5                                                     # con menos, el archivo casi no trae letras: es un escaneo o un dibujo sin textos


ROTULO = r"^(?:PLANTA|FACHADA|SECCION|CORTE|ALZADO|CUADRO DE|ISOMETRICO|DIAGRAMA)S? \w"


def cuadros(textos, norma):
    """Cuadros reconocidos por sus renglones aunque su título sea una sola palabra: 'PUERTAS' y debajo 'PUERTA BATIENTE (Cantidad 2)'."""
    filas, salida = [(norma(t[0]), t[0], t[2]) for t in textos], []
    for titulo, cabeza, renglon, minimo in CUADROS:
        c = next((f for f in filas if re.search(cabeza, f[0])), None)
        v = list(dict.fromkeys(f[1] for f in filas if re.search(renglon, f[0])))
        if c and len(v) >= minimo: salida.append((titulo, f"{c[1]}: {'; '.join(v[:3])}", c[2], True))
    return salida


def componentes(a, norma):
    """[(parte del proyecto, evidencias)]: qué trae por dentro, para saber cuántos entregables puede respaldar un solo archivo."""
    hay = defaultdict(list)
    for n, t, p, fuerte in a["titulos"]:
        if not fuerte: continue
        for c, pat in COMPONENTES:
            if re.search(pat, n): hay[c].append(t[:90]); break
    for _, que, pat, minimo in DIBUJADO:
        n = dibujado(a, pat, norma)
        if n >= minimo: hay[f"{que.capitalize()} dibujadas"].append(f"{n} objetos en capas o bloques de {que}")
    return [(c, list(dict.fromkeys(v))[:12]) for c, v in hay.items()]


def dibujado(a, pat, norma):
    l = a["lectura"] or {}
    return max((sum(v for k, v in l.get(d, {}).items() if re.search(pat, norma(re.sub(r"[-_]", " ", k)))) for d in ("uso", "insertos")), default=0)


def titulos(textos, norma, documento, pdf):
    """[(título, original, página, fuerte)]: fuerte si está entre los textos grandes de su página."""
    filas = [(norma(t), t, h, p) for t, h, p in ((re.sub(r"\s*[.…]{4,}.*$", "", t), h, p) for t, h, p, _ in textos)]
    hallados = []
    for k, (n, t, h, p) in enumerate(filas):
        j = k + 1
        while j < len(filas) and j < k + 4 and re.search(SIGUE, n) and filas[j][3] == p and abs(filas[j][2] - h) <= 0.1 * max(h, 1e-9) and len(n) < 60:
            n, t, j = f"{n} {filas[j][0]}", f"{t} {filas[j][1]}", j + 1      # 'PLANTA DE' / 'LOCALIZACION DE' / 'PILOTES' en renglones aparte
        if len(n) <= (110 if documento else 75) and (re.search(TITULO + "|" + SUELTO, n) or documento and p == 1 and k < 12 and re.match(r"[^a-z]", t) and "@" not in t): hallados.append((n, t, h, p))
    tope = defaultdict(float)
    for n, _, h, p in hallados: tope[p] = max(tope[p], h)
    alturas = defaultdict(list)
    if not pdf and not documento:                                  # en un DWG con todo el proyecto conviven escalas: el título se compara con el texto corriente de su bloque
        for _, _, h, p in filas: alturas[p].append(h)
    corriente = {p: sorted(v)[len(v) // 2] for p, v in alturas.items()}
    rotulos = {(p, round(h, 2)) for n, _, h, p in hallados if re.search(ROTULO, n)}
    pisos = {n for n, *_ in hallados if re.search(PISO_SOLO, n)}
    salida = {}
    for n, t, h, p in hallados:
        grande = h >= 0.4 * tope[p] or bool(re.search(r"\bESC(?:ALA)?\b", n)) or p in corriente and h > 1.5 * corriente[p] and bool(re.search(ROTULO, n))
        if re.search(PISO_SOLO, n) and (len(pisos) > 3 or h < 0.9 * tope[p]) and (p, round(h, 2)) not in rotulos: continue      # cotas de nivel de un corte o una fachada
        if re.search(VACIO, n) and not (re.search(SUELTO, n) and pdf and h >= 0.9 * tope[p]): continue
        fuerte = grande and (not documento or p == 1)
        if n not in salida or fuerte and not salida[n][3]: salida[n] = (n, t, p, fuerte)
    if any(re.search(r"^INDICE DE PLANOS|^LISTADO DE PLANOS", n) and f for n, _, _, f in salida.values()):
        return [v for v in salida.values() if re.search(r"INDICE|LISTADO DE PLANOS|NOTAS|ESPECIFICACION", v[0])]          # nombra los demás planos, no los contiene
    return list(salida.values())


NO_CONTIENE = r"^(?:HOTEL|EDIFICIO|PROYECTO|ESCALA|INDICAD|ING\b|ARQ\b|CARRERA|CALLE|TRANSVERSAL)|\bS ?A ?S?\b$|\bLTDA\b|^(?:ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|SEPTIEMBRE|OCTUBRE|NOVIEMBRE|DICIEMBRE)\b"
DICE_PLANO = TITULO[1:] + r"|CIMENTACION|LOSA|VIGAS|COLUMNAS|MUROS|FUNDACIONES|HABITACIONES|ALIMENTADORES|PREDISENO|SENALIZACION|ESCALERAS?|TERRAZA|CUBIERTA|ACABADOS|DESAGUES|ABASTOS"


def del_rotulo(l, norma):
    """[(título, original, 1, True)]: lo que el rótulo dice que contiene el plano; descarta cuando el valor es el proyecto, la empresa o una persona."""
    salida = {}
    for r in l.get("rotulo", []):
        t = re.sub(r"\s+", " ", " ".join(r["contiene"])).strip(" -")
        for parte in [t] + [p for p in re.split(r" - (?=[A-Z])", t) if len(p) > 5]:
            n = norma(parte)
            if 5 < len(n) < 140 and not re.search(NO_CONTIENE, n) and re.search(r"\b" + DICE_PLANO.replace("^", ""), n) and len(n.split()) + bool(re.search(r"^[A-Z]{8,}$", n)) > 1: salida.setdefault(n, (n, parte, 1, True))
    return list(salida.values())


def documento_es(a, norma):
    """{clase de documento: evidencia} según tablas, capítulos y títulos; y a['temas'], los capítulos por disciplina."""
    l, es, a["temas"] = a["lectura"] or {}, {}, {}
    if a["lee"] != "si" or "documento" not in a["clase"]: return es
    tablas = l.get("tablas", [])
    suma = lambda k: sum(t[k] for t in tablas)
    if suma("precios") > 2: es["presupuesto"] = f"Tabla con {suma('precios')} renglones con precio" + ("" if any(re.search(r"\bAPUS?\b|PRECIOS? UNITARIOS?\b.*ANALISIS|ANALISIS.*UNITARIO", t) for t in a["textos"]) else "; no trae los APU")
    if suma("cargas") > 2: es["predimensionamiento"] = f"Tabla de cargas con {suma('cargas')} renglones: {tablas[0]['titulo'][:60]}"
    elif suma("cantidades") > 2: es["cantidades"] = f"{len(tablas)} {'tabla' if len(tablas) == 1 else 'tablas'} con {suma('cantidades')} renglones de cantidad: {tablas[0]['titulo'][:60]}"
    if tablas: return es
    lineas = [t for t in a["textos"] if len(t) < 110]
    capitulos = [t for t in lineas if re.match(r"(?:\d+ ){1,4}[A-Z]{3}|ANEXO \d", t)] + [t[0] for t in a["titulos"] if t[3]]
    calculos = [t for t in capitulos + a["textos"][:60] if re.search(CALCULO, t)]
    if len(set(calculos)) >= 4 and l.get("paginas", 1) > 5: es["memoria"] = f"Capítulos de cálculo: {'; '.join(re.sub(r'^[0-9 ]+', '', t).capitalize()[:50] for t in dict.fromkeys(calculos[:3]))}"
    elif len({t for t in a["textos"] if re.search(r"CARGA INSTALADA|FACTOR DE (?:DEMANDA|COINCIDENCIA)|POTENCIA TOTAL", t)}) > 1: es["predimensionamiento"] = "Trae carga instalada, factores y potencia total"
    if es.get("memoria"):
        for hoja, fila, pat in TEMAS:
            v = list(dict.fromkeys(t for t in capitulos + a["textos"][:12] if re.search(pat, t)))
            if v: a["temas"].setdefault(hoja, {})[fila] = f"Es la memoria de esta carpeta: «{v[0].capitalize()[:60]}»" if not fila and a["carpeta_disc"] and hoja in a["discs"] and re.search(r"MEMORIA|CALCULO", a["texto"]) else f"Capítulos: {'; '.join(re.sub(r'^[0-9 ]+', '', t).capitalize()[:55] for t in v[:3])}" if any(re.match(r"\d|ANEXO", t) for t in v) else f"?Lo nombra en la portada («{v[0].capitalize()[:60]}»), pero no hallé su capítulo ni su anexo de cálculo"
    return es


def comienzo(a, norma, largo=1500): return norma(" ".join(t[0] for t in (a["lectura"] or {}).get("textos", []) if t[2] == 1))[:largo]


def tramites(a, norma):
    """Permisos y disponibilidades: cubren su fila si el documento lo concede; si solo lo menciona o lo pide, se sugiere."""
    if a["lee"] != "si" or "documento" not in a["clase"] or not a["tipo_info"].startswith(("Licencia", "Servicios", "Comunicación", "Documento")): return
    texto = comienzo(a, norma)
    for hoja, fila, pat in TRAMITES:
        if m := re.search(pat, texto):
            da = re.search(CONCEDE, texto) and (re.search(r"POR (?:MEDIO DE )?LA CUAL|RESUELVE|\bCERTIFICA", texto) or "SOLICITUD" not in texto) and not re.search(r"CONDICIONAD|\bNIEG", texto)
            a["tramites"].setdefault(hoja, {})[fila] = ("" if da else "?") + f"El documento dice «{m[0].capitalize()[:80]}»" + ("" if da else ", pero no confirmo que lo conceda")
    if a["tramites"] and not a["carpeta_disc"]: a["discs"] = set(a["tramites"])


MES = r"(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"
DATOS = [
    ("número", r"(?:resoluci[oó]n|licencia|radicaci[oó]n|certificado) (?:n\S{0,3}|no\.?) ?(\d[\w-]*)|n[uú]mero ?: ?([\w-]*\d[\w-]*)"),
    ("fecha", r"(\d{1,2} de " + MES + r" del? \d{4})|(" + MES + r" (?:\w+ )?\(?\d{1,2}\)? del? \d{4})|fecha de (?:emisi[oó]n|expedici[oó]n) ?:? ?(\d{4}-\d\d-\d\d|\d\d[/-]\d\d[/-]\d{4})"),
    ("entidad", r"(curadur[ií]a urbana(?: n\S{0,3} ?\d+)?|curador urbano n\S{0,3} ?\d+(?: de \w+)?|corporaci[oó]n aut[oó]noma(?: (?!resoluci|auto\b)[^\s,.]+){0,7}|secretar[ií]a (?:distrital|municipal)[^,.]{0,35}|alcald[ií]a[^,.]{0,30}|\b(?:epm|vanti|veolia|enel|codensa|afinia|triple a|essmar)\b)"),
    ("modalidad", r"modalidad(?:\(es\))? de ([^.;]{4,60}?)(?= para| del?\b| el curador|[.;])"),
    ("vigencia", r"vigencia (?=(?:de|por|hasta)\b)(?!de la|de los|de el)([^.;]{4,130})|(v[aá]lid[oa] (?:hasta|por)[^.;]{0,60})"),
    ("matrícula inmobiliaria", r"matr[ií]cula(?:\(s\))? inmobiliaria(?:\(s\))?(?: n\S{0,3})? ?(\d[\w-]{4,})"),
]
def datos(a):
    """Número, fecha, entidad, modalidad y vigencia de un trámite, como aparecen. No saca nombres ni cédulas."""
    r = []
    for campo, pat in DATOS:
        for m in re.finditer(pat, " ".join(t[0] for t in a["lectura"]["textos"]), re.I):
            v = next(x for x in m.groups() if x)
            if campo == "fecha" and (re.search(r"(?:ley|leyes|decreto|acuerdo" + ("|resoluci[oó]n" if m.start() > 300 else "") + r")\b[^()]{0,40}$", m.string[max(0, m.start() - 45):m.start()], re.I) or re.match(r"\)? del (?:ministerio|congreso)", m.string[m.end():], re.I)): continue      # fecha de una norma citada
            if campo == "vigencia" and not re.search(r"\d", v): continue
            r.append(f"{campo} {v.strip()}")
            break
    return r


def propuesta(a, norma):
    """Fila complementaria para lo que el maestro no pide."""
    if a["lee"] == "si" and "documento" in a["clase"] and re.search(CONCEDE + r".{0,60}\bLICENCIA (?:DE CONSTRUCCION|URBANISTICA|DE URBANI)", comienzo(a, norma)): return PROPUESTAS[0][0]
    primeros = [a["texto"]] + [t[0] for t in a["titulos"] if t[3] and t[2] == 1][:8] + (a["textos"][:4] if "plano" not in a["clase"] else [])
    return next((n for n, pat, plano in PROPUESTAS if plano == (a["clase"] == {"plano"}) and any(re.search(pat, t) for t in primeros)), "")


def ficha(a):
    """Todo lo que se encontró en un archivo, en renglones cortos para leer."""
    l, r = a["lectura"] or {}, []
    if a["lee"] == "no": return r
    n = lambda k, uno, varios: f"{k} {uno if k == 1 else varios}"
    medidas = [n(l["paginas"], "página", "páginas")] if l.get("clase") in ("pdf", "pptx") else [n(len(l["hojas"]), "presentación", "presentaciones")] if l.get("clase") == "dwg" and l.get("hojas") else [n(len(l["hojas"]), "hoja", "hojas")] if l.get("hojas") else []
    if l.get("leidas", 0) < l.get("paginas", 0) and "leidas" in l: medidas.append(f"leí las primeras {l['leidas']}")
    if l.get("porVer"): medidas.append(f"{n(l['porVer'], 'página escaneada o sin letras', 'páginas escaneadas o sin letras')}, leí {l.get('vistas', 0)} como imagen")
    if l.get("objetos"): medidas.append(f"{l['objetos']} objetos")
    if medidas: r.append("Tamaño: " + ", ".join(medidas))
    rot = [" · ".join(x for x in [" ".join(x["contiene"])[:110], x.get("plano") and f"plano {x['plano']}", x.get("version") and f"versión {x['version']}", re.search(r"\d.*\d", x.get("fecha") or "") and f"fecha {x['fecha']}"] if x) for x in l.get("rotulo", []) if a["norma"](" ".join(x["contiene"])) in {t[0] for t in a["rotulo"]}]
    if rot: r.append("Rótulo: " + "; ".join(dict.fromkeys(rot[:12])) + (f"; y {len(rot) - 12} más" if len(rot) > 12 else ""))
    if l.get("tablas"): r.append("Tablas: " + "; ".join(f"{t['titulo']} ({t['filas']} renglones, columnas {', '.join(t['cabeza'][:6])})" for t in l["tablas"][:8]))
    elif l.get("clase") == "xlsx" and l.get("hojas"): r.append("Hojas: " + ", ".join(l["hojas"][:12]))
    if a["es"]: r.append("Es: " + "; ".join(f"{k} ({v})" for k, v in a["es"].items()))
    delicado = a["tipo_info"].startswith(("Licencia", "Servicios", "Documento legal"))      # trae nombres y cédulas: solo van los datos del trámite
    if delicado or l.get("vistas") and "documento" in a["clase"]:
        if d := datos(a): r.append("Datos del documento: " + "; ".join(d) + (". Leído de una imagen: confirma números y fechas" if l.get("vistas") else ""))
    if delicado: return r
    if a["temas"]: r.append("Disciplinas que reúne: " + ", ".join(sorted(a["temas"])))
    if a["componentes"]: r.append("Trae: " + "; ".join(f"{c} ({len(v)})" for c, v in a["componentes"]))
    t = [t[1][:80] for t in sorted(a["titulos"], key=lambda t: not t[3]) if t not in a["rotulo"]][:10]
    if t: r.append("Títulos: " + "; ".join(t))
    elif a["textos"] and not l.get("tablas"): r.append("Primeros textos: " + "; ".join(x[0][:80] for x in l.get("textos", [])[:8]))
    if l.get("tipos"): r.append("Objetos del modelo: " + ", ".join(f"{k.replace('IFC', '').capitalize()} {v}" for k, v in sorted(l["tipos"].items(), key=lambda x: -x[1])[:12]))
    if l.get("externas"): r.append("Depende de archivos externos que no están dentro: " + ", ".join(l["externas"][:6]))
    return r


def fila_doc(nombre): return next((k for k, pat in FILA_DOC if re.search(pat, nombre)), "")


def preparar(leidos, norma):
    """Agrega a cada archivo lo que dice su contenido. a['lee']: 'si', 'poco' (casi sin textos), 'no'."""
    grupos = defaultdict(list)
    for a in leidos:
        l = a["lectura"] or {}
        a |= {"titulos": [], "textos": [], "lee": "no", "memo": {}, "norma": norma, "rotulo": [], "es": {}, "temas": {}, "tramites": {}, "propuesta": "", "falla": l.get("error", "")}
        if "clase" not in l: continue
        if l["clase"] == "ifc":
            a["lee"], a["tipos"], a["textos"] = "si", l.get("tipos", {}), [norma(t[0]) for t in l["textos"]]
            continue
        doc = "plano" not in a["clase"] or l["clase"] in ("imagen", "docx", "xlsx", "xlsm", "xlsb", "pptx", "doc", "xls") or l["clase"] == "pdf" and not l.get("grande") and not (a["clase"] == {"plano"} and l["paginas"] < 3)
        if len(a["clase"]) > 1 and l["clase"] == "pdf": a["clase"] = {"documento"} if doc else {"plano"}      # el tamaño de la hoja dice si es plano o informe
        a["textos"] = list(dict.fromkeys(norma(t[0]) for t in l["textos"]))
        a["lee"] = "si" if len(a["textos"]) >= MIN_TEXTOS else "poco"
        hojas = [[h, 0, 1, 1] for h in l.get("hojas", []) if re.search(TITULO, norma(h))]
        a["titulos"] = titulos(l["textos"], norma, doc, l["clase"] == "pdf") + [(norma(h[0]), h[0], 1, True) for h in hojas if not re.search(VACIO, norma(h[0]))]
        if l["clase"] == "dwg": a["titulos"] += [c for c in cuadros(l["textos"], norma) if not any(t[0].startswith(c[0]) and t[3] for t in a["titulos"])]
        grupos[a["ruta"]].append(a)
    # Lo que se repite en casi todos los planos de una carpeta es el rótulo o el cuadro de hojas, no el contenido de cada uno.
    for g in grupos.values():
        if len(g) < 5: continue
        veces = Counter(n for a in g for n in {t[0] for t in a["titulos"]})
        for a in g: a["titulos"] = [t for t in a["titulos"] if veces[t[0]] < max(4, 0.4 * len(g))]
    for a in leidos:
        if "clase" in (a["lectura"] or {}):
            a["rotulo"] = del_rotulo(a["lectura"], norma)
            a["titulos"] = a["rotulo"] + [t for t in a["titulos"] if t[0] not in {r[0] for r in a["rotulo"]}]
        a["es"], a["propuesta"] = documento_es(a, norma), propuesta(a, norma)
        a["componentes"] = componentes(a, norma)
        a["ajenas"] = {h for h, pat in AJENAS.items() if a["discs"] == {"ARQ"} and "plano" in a["clase"] and any(t[3] and re.search(pat, t[0]) for t in a["titulos"])}


def prueba(i, a, pat, nombre):
    """(fuerza, evidencia): 2 lo titula, 1 lo insinúa, 0 no dice nada. nombre: el entregable sin tildes."""
    llave = (pat, i["hoja"], nombre)
    if llave in a["memo"]: return a["memo"][llave]
    res = (0, "")
    if pat and pat[0] != "#":
        de_piso = pat.startswith(PISOS)
        red = i["hoja"] not in ("ARQ", "EST", "GEO")                # 'RED DE AIRE - NIVEL 1' también es la planta de ese piso
        sirve = [t for t in a["titulos"] if re.search(pat, t[0]) and (not de_piso or red and t[3] and not re.search(r"CORTE|DETALLE|SECCION|ISOMETR|CUADRO|DIAGRAMA|RUTA", t[0]) or re.search(DE_PISO, t[0]) or re.search(pat[len(PISOS) + 1:] or "$^", t[0]))]
        if sirve:
            t = max(sirve, key=lambda t: t[3])
            pag = f", página {t[2]}" if a["ext"] == "pdf" and t[2] > 1 else ""
            res = (2 if t[3] else 1, f"{'Rótulo' if t in a['rotulo'] else 'Título'}: «{t[1][:90]}»{pag}" + (f" y {len(sirve) - 1} más" if len(sirve) > 1 else ""))
            if "PARQUEADEROS" in nombre and "PARQUEAD" not in t[0] and not any(re.search(r"PARQUEAD|\bCELDAS?\b|MOTOS|VEHICUL", x) for x in a["textos"]): res = (1, res[1] + ", pero no menciona parqueaderos")
    if res[0] < 2:
        for hojas, ent, rastro, minimo in RASTROS:
            if i["hoja"] in hojas and re.search(ent, nombre):
                v = [t for t in a["textos"] if len(t) < 90 and re.search(rastro, t)]
                if len({re.search(rastro, t)[0] if not rastro.startswith("^") else t for t in v}) >= minimo:
                    res = (1 if ent != "." else 0.7, f"Textos: {', '.join(v[:4])[:120]}")
                    break
        for ent, que, capa, minimo in DIBUJADO:
            if res[0] < 1 and re.search(ent, nombre) and i["hoja"] == "ARQ" and (n := dibujado(a, capa, a["norma"])) >= minimo:
                res = (1, f"Tiene {que} dibujadas ({n} objetos), sin confirmar su nomenclatura")
    if not res[0] and pat and pat[0] != "#" and not pat.startswith(PISOS):
        t = next((t for t in a["textos"] if re.search(pat, t)), None)
        if t: res = (0.5, f"Lo menciona: «{t[:90]}»")
    a["memo"][llave] = res
    return res


def piezas(a, pedidas, norma):
    """De lo que el maestro pide en un modelo, qué trae el IFC: (halladas con cantidad, faltantes)."""
    si, no = [], []
    for p in pedidas:
        n = norma(p)
        regla = next(((t, w) for q, t, w in PIEZAS if re.search(q, n)), None)
        if not regla: continue
        tipos, palabras = regla
        cuantos = sum(v for k, v in a["tipos"].items() if tipos and re.search(tipos, k) and not re.search(r"PROPERTIES|OPENING", k))
        cita = "" if cuantos or not palabras else next((t for t in a["textos"] if re.search(palabras, t)), "")
        if cuantos: si.append(f"{p} ({cuantos})")
        elif cita: si.append(p)
        else: no.append(p)
    return si, no


def tipo(a, norma):
    """(qué tipo de información es, cómo se supo). Es para saber qué hay disponible; no juzga si está bien."""
    por = lambda t: next((n for n, pat in TIPOS if re.search(pat, t)), None)
    for n, ext in TIPO_EXT:
        if re.fullmatch(ext, a["ext"]) and not a.get("foto_doc"): return n, "formato"
    nombre, l = a["texto"], a.get("lectura") or {}
    carpetas = [norma(c) for c in a["ruta"].split("/")][::-1]
    if a["ext"] in ("dwg", "dxf", "dwf"): return "Plano", "formato"
    hallado, en_planos = por(nombre), any("PLANO" in c for c in carpetas)
    if a["ext"] == "pdf" and a["clase"] != {"documento"} and (l.get("grande") or l.get("paginas", 1) < 3 and en_planos): return "Plano", "tamaño de la hoja" if l.get("grande") else "carpeta"
    if a["ext"] == "pdf" and l.get("grande") and not hallado and l.get("paginas", 1) < 3 and not l.get("porVer"): return "Plano", "tamaño de la hoja"      # una lámina guardada con los documentos; un escaneo no: su tamaño engaña
    if hallado: return hallado, "nombre"
    for n, pat in CARPETA_MANDA:
        if any(re.search(pat, c) for c in carpetas): return n, "carpeta"
    primeros = [norma(t[0]) for t in l.get("textos", []) if t[2] == 1]
    for t in [x[0] for x in a["titulos"] if x[3]] + primeros[:25]:     # el primer renglón que lo diga
        if len(t) < 90 and (hallado := por(t)): return hallado, "contenido"
    for c in carpetas:
        hallado = next((n for n, pat in TIPO_CARPETA if re.search(pat, c)), None)
        if hallado: return hallado, "carpeta"
    if en_planos and a["ext"] == "pdf" and a["clase"] != {"documento"}: return "Plano", "carpeta"
    return ("Documento general" if a["motivo"] else "Documento técnico"), "descarte"


def clasificar(a, cubre, sugiere, norma):
    """(clasificación, confianza, disciplina, de dónde sale). Siempre hay una: la carpeta es la base y el contenido afina.
    Lo que no cubre una fila: plano = esencial, modelo = parte integral, documento = complemento."""
    discs = a["discs"] - ({"ESM"} if {"EST", "ESM"} <= a["discs"] else set())
    disc = ", ".join(sorted(discs)) or "General"
    ruta, tipo, leido = norma(a["ruta"]), a["tipo_info"], a["lee"] == "si"
    por = [f"Disciplina {disc} por {'la carpeta' if a['carpeta_disc'] else 'el nombre o el contenido'}" if discs else "Sin carpeta de disciplina", f"estado por la carpeta {a['ruta'].split('/')[0] or 'raíz'}"]
    if a.get("fuera"): return "Complemento: fuera de lo que se evalúa" if a["fuera"] in ("urbanismo", "disciplina") else "Complemento: otro edificio", "Alta", disc, "; ".join(por + [a["motivo"]])
    if cubre:
        por.append("entregable confirmado por el contenido" if leido else "entregable asignado por una persona" if any(i.get("manual") for i in cubre) else "entregable por el nombre")
        return "Entregable", "Alta" if leido and not (a["lectura"] or {}).get("vistas") or any(i.get("manual") for i in cubre) else "Media", disc, "; ".join(por)
    if a["general"]: return "Referencia", "Alta", disc, "; ".join(por + ["lo que está en GENERAL es solo de referencia"])
    if a["coord"]: return "Complemento: coordinación", "Alta", disc, "; ".join(por + ["lo que está en coordinación es complementario"])
    if a["propuesta"] and leido: return "Fila complementaria propuesta", "Media" if (a["lectura"] or {}).get("vistas") else "Alta", disc, "; ".join(por + [f"por el contenido: {a['propuesta']}"])
    clase = next((c for c, tipos in CLASES.items() if tipo in tipos), None)
    if not clase and re.search(r"\bOBRA\b", ruta): clase = "Documento de obra"
    if not clase and "administrativo" in a["motivo"]: clase = "Administrativo"
    en_planos = re.search(r"\bPLANOS\b", ruta) and a["ext"] == "pdf"
    if a["clase"] == {"modelo"} or tipo.startswith("Modelo"): clase, dice = "Modelo: parte integral del diseño", "por el formato"
    elif not clase and (tipo == "Plano" or en_planos): clase, dice = "Plano: esencial de diseño", "por la carpeta de planos" if en_planos else "por el formato"
    else: dice = f"por {'la carpeta' if a['tipo_por'] in ('carpeta', 'descarte') else 'el ' + a['tipo_por'] if a['tipo_por'] != 'tamaño de la hoja' else 'el tamaño de la hoja'}"
    por.append(f"tipo {dice}" + ("; contenido leído" if leido else ""))
    if sugiere: por.append("hay una fila probable por confirmar")
    confianza = "Baja" if not discs and not a["tipo_por"] == "formato" or a["tipo_por"] == "descarte" else "Alta" if leido and not (a["lectura"] or {}).get("vistas") or a["tipo_por"] == "formato" and a["carpeta_disc"] else "Media"
    return clase or "Documento: complemento de diseño", confianza, disc, "; ".join(por)
