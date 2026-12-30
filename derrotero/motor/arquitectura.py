"""Lee la arquitectura del proyecto: propone los datos del derrotero y arma la lista de espacios con lo que dicen plantas, cuadros y modelo. Cada dato lleva su fuente."""
import re
from collections import Counter, defaultdict
import espacios as E

n0 = lambda t: E.limpio(t).upper()      # sin tildes
MUDO = re.compile(r"\b(DETALLE|DT|DETALLES|CORTE|SECCION|SECCIONES|FACHADA|ALZADO|CUADRO|CIELO|CIELOS|EJES|LOCALIZACION|CIMENTACION|ESTRUCTURAL|MOBILIARIO)\b")
ORD = {"PRIMER": 1, "PRIMERA": 1, "SEGUNDO": 2, "SEGUNDA": 2, "TERCER": 3, "CUARTO": 4, "QUINTO": 5, "SEXTO": 6, "SEPTIMO": 7, "OCTAVO": 8, "NOVENO": 9, "DECIMO": 10}
def niveles(texto):
    """Pisos que nombra un título: PISO 2, PISO TIPO (5,6,7), PISOS 5 AL 8, SÓTANO 1, CUBIERTA. Los sótanos son negativos y la cubierta, 'C'."""
    t = re.sub(r"[_]+", " ", n0(texto)); v = set()
    for a, b in re.findall(r"\bPISOS?(?: TIPO)?\s*\(?\s*(\d{1,2})\s*(?:AL?|-)\s*(\d{1,2})\b", t):
        if int(a) < int(b) <= 70 and int(b) - int(a) < 60: v |= set(range(int(a), int(b) + 1))
    for g in re.findall(r"\b(?:PISOS?|NIVEL|PLANTA)(?: TIPO)?\s*[N#º°]*\s*\(?\s*(\d{1,2}(?:\s*(?:,|Y)\s*\d{1,2})*)(?![\d.])", t): v |= {int(x) for x in re.findall(r"\d+", g) if 0 < int(x) <= 70}
    for o, x in ORD.items():
        if re.search(rf"\b{o} (PISO|NIVEL)\b", t): v.add(x)
    for x in re.findall(r"\b(?:SEMI)?SOTANO\s*[N#º°]*\s*(\d?)", t): v.add(-int(x or 1))
    if not v and re.search(r"\b(CUBIERTA|AZOTEA|TERRAZA TECNICA)\b", t): v.add("C")
    if not v and re.search(r"\b(PLANTA TIPO|PISO TIPO)\b", t): v.add("T")
    return v
def rotulo(k): return "Cubierta" if k == "C" else "Piso tipo" if k == "T" else f"Sótano {-k}" if k < 0 else f"Piso {k:02d}"
def orden(k): return (2, 0) if k == "C" else (3, 0) if k == "T" else (0, k) if k < 0 else (1, k)

nombre = lambda r: r.rsplit("/", 1)[-1]
def corto(r):      # código del plano si lo tiene, si no el nombre sin extensión
    m = re.search(r"\b([A-Z]{2,4})[- ]?(\d{3}(?:-\d)?)\b", nombre(r)); return f"{m[1]}-{m[2]}" if m else re.sub(r"\.\w+$", "", nombre(r))[:60]
def disc(r):
    p = n0(r).split("/"); return p[1] if len(p) > 2 and re.match(r"0\d", p[0]) and re.fullmatch(r"[A-Z]{3}", p[1]) else ""
def titulo(a):
    r = a["lectura"].get("rotulo") or []; return [nombre(a["ruta"])] + [" ".join(x["contiene"]) for x in r[:1]]
def es_arq(a): return disc(a["ruta"]) == "ARQ" or (not disc(a["ruta"]) and "ARQ" in n0(a["ruta"]))
def vigentes(archivos):      # la carpeta archivada no cuenta; si hay de arquitectura, solo esos
    v = [a for a in archivos if a.get("lectura") and not a["lectura"].get("error") and "ARCHIVAD" not in n0(a["ruta"])]
    return v, [a for a in v if es_arq(a)] or v

def plantas(arq):
    out = []
    for a in arq:
        l = a["lectura"]
        if l["clase"] not in ("pdf", "dwg", "imagen"): continue
        t = titulo(a)[0]; cuerpo = " ".join(titulo(a))
        if MUDO.search(re.sub(r"[_\-]+", " ", n0(t))): continue
        k = niveles(t) or niveles(cuerpo)
        if k or (l["clase"] == "dwg" and l.get("sitio")): out.append((a, k))
    return out

TIPO = {"V": r"\b(APTO|APARTAMENTO|APARTAESTUDIO)", "K": r"\b(FINCA|CASA \d|CASA TIPO|PARCELACION|MAYORDOMO|ESTABLO|PESEBRERA)", "C": r"\b(LOCAL \d|LOCALES|PLAZOLETA DE COMIDAS|OFICINA \d{2,}|HABITACION \d{2,}|SUPERMERCADO)", "I": r"\b(BODEGA \d|NAVE \d|MUELLE|ESTANTERIA|PUENTE GRUA|CUARTO FRIO|MONTACARGAS)", "F": r"\b(ABSCISA|K\d\+\d{3}|CALZADA|PUENTE VEHICULAR|BERMA|PERALTE|PONTON)"}
def detectar(archivos):
    """Devuelve {codigo: {valor, fuente, otras}} para lo que se pudo leer. Lo demás se pregunta."""
    todos, arq = vigentes(archivos); d = {}; pl = plantas(arq)
    textos = [(n0(t[0]), t[3] if len(t) > 3 else 1, a) for a in arq for t in a["lectura"].get("textos", []) if len(t[0]) < 160]
    modelos = [a for a in arq if a["lectura"]["clase"] == "ifc"]
    def pon(c, valor, fuente, seguro=True): d[c] = dict(valor=valor, fuente=fuente, seguro=seguro)
    puntos = Counter()
    for t, _, _ in textos:
        for k, p in TIPO.items():
            if re.search(p, t): puntos[k] += 1
    if puntos:
        k, c = puntos.most_common(1)[0]; otros = [f"{x}: {y}" for x, y in puntos.most_common()[1:3]]
        pon("TIPO", k, f"{c} textos de este tipo en los planos" + (f"; también hay de otros tipos" if otros else ""), c >= 5 and c > 2 * (puntos.most_common(2)[1][1] if len(puntos) > 1 else 0))
    # pisos: títulos de plantas contra niveles del modelo
    enplano = {}
    for a, k in pl:
        for x in k: enplano.setdefault(x, corto(a["ruta"]))
    enmodelo = {}
    for m in modelos:
        for n in m["lectura"]["niveles"]:
            for x in niveles(n["nombre"]): enmodelo.setdefault(x, nombre(m["ruta"]))
    for c, ok in (("PISOS", lambda x: isinstance(x, int) and x > 0), ("SOTANOS", lambda x: isinstance(x, int) and x < 0)):
        p, m = max([abs(x) for x in enplano if ok(x)], default=0), max([abs(x) for x in enmodelo if ok(x)], default=0)
        if p or m or (c == "SOTANOS" and (enplano or enmodelo)):
            f = [f"plantas hasta {'piso' if c == 'PISOS' else 'sótano'} {p}"] if p else []; f += [f"modelo hasta {m}"] if m else []
            pon(c, max(p, m), "; ".join(f) or "ningún plano ni modelo tiene sótano", p == m or not (p and m))
    # unidades
    if pl:
        aptos = set()
        for a, k in pl:
            for t in a["lectura"]["textos"]:
                for x in re.findall(r"\b(?:APTO|APARTAMENTO|APTO\.|APT)\s*([X\d]{1,2}\d{2})\b", n0(t[0])):
                    if x.startswith("X") or "T" in k: aptos |= {f"{p}{x[-2:]}" for p in k if isinstance(p, int)}
                    elif len(k) > 1: aptos |= {f"{p}{x[-2:]}" for p in k if isinstance(p, int)}
                    else: aptos.add(x)
        dicho = Counter(int(x) for t, _, _ in [(n0(t[0]), 0, 0) for a in todos for t in a["lectura"].get("textos", [])] for x in re.findall(r"\b(\d{1,4}) (?:APARTAMENTOS|APARTAESTUDIOS|UNIDADES DE VIVIENDA|VIVIENDAS|APTOS)\b", t))
        if len(aptos) > 1: pon("UNID", len(aptos), "apartamentos numerados en las plantas" + (f"; un documento dice {max(dicho)}" if dicho else ""), not dicho or len(aptos) in dicho)
        elif dicho: pon("UNID", dicho.most_common(1)[0][0], "lo dice un documento del proyecto", False)
        locales = {x for t, _, _ in textos for x in re.findall(r"\b(?:LOCAL|OFICINA)\s*N?[º°.]?\s*(\d{1,4})\b", t)}
        if len(locales) > 1: pon("LOCAT", len(locales), "locales u oficinas numerados en los planos")
        muelles = {x for t, _, _ in textos for x in re.findall(r"\bMUELLE\s*N?[º°.]?\s*(\d{1,3})\b", t)}
        if muelles: pon("MUELLE", len(muelles), "muelles numerados en los planos")
    # parqueaderos: el modelo cuenta piezas; si no hay, los números rotulados
    carros = max((sum(c for n in m["lectura"]["niveles"] for x, c in n["elementos"].items() if re.search(r"PARQUEADERO|PARKING", n0(x)) and not re.search(r"MOTO|BICI|TOPE|TEXTO|SENAL", n0(x))) for m in modelos), default=0)
    puestos = {x for t, _, _ in textos for x in re.findall(r"\b(?:PARQUEADERO|PARQ|CELDA)\.?\s*N?[º°.]?\s*(\d{1,4})\b", t)}
    if carros: pon("PARQ", carros, "piezas de parqueadero en el modelo" + (f"; {len(puestos)} numerados en planos" if len(puestos) > 1 else ""), abs(len(puestos) - carros) < 2)
    elif len(puestos) > 1: pon("PARQ", len(puestos), "parqueaderos numerados en los planos")
    areas = [float(re.sub(r"[.,](?=\d{3}\b)", "", x).replace(",", ".")) for a in todos for t in a["lectura"].get("textos", []) for x in re.findall(r"AREA (?:TOTAL )?CONSTRUIDA(?: TOTAL)?[^\d]{0,25}([\d.,]*\d) ?M", n0(t[0]))]
    if areas and max(areas) > 50: pon("AREA", round(max(areas)), "mayor área construida escrita en los documentos: confirmar que sea la total", False)
    et = {int(x) for a in arq for t in titulo(a) for x in re.findall(r"\bETAPA\s*(\d)\b", n0(t))}
    if et: pon("ETAPAS", max(et), "etapas en los nombres de los planos")
    torres = {x for a in arq for t in titulo(a) for x in re.findall(r"\bTORRE\s*(\d{1,2})\b", n0(t))}
    if len(torres) > 1: pon("EDIF", len(torres), "torres en los nombres de los planos: bajar si comparten diseño", False)
    piezas = " ".join(n0(x) for m in modelos for n in m["lectura"]["niveles"] for x in n["elementos"]); todo = [(t, a) for t, _, a in textos]
    for c, p in (("ASC", r"\bASCENSOR"), ("PISC", r"\bPISCINA"), ("SOLAR", r"\bPANEL(ES)? SOLAR|FOTOVOLTAIC"), ("RACK", r"\bESTANTERIA|\bRACK"), ("PGRUA", r"\bPUENTE GRUA"), ("FRIO", r"\bCUARTOS? FRIO")):
        h = next((a for t, a in todo if re.search(p, t)), None)
        if h or re.search(p, piezas): pon(c, "Sí", f"aparece en {corto(h['ruta']) if h else 'el modelo'}")
        elif c == "PISC" and pl: pon(c, "No", "ningún plano leído la menciona", False)
    cuenta = Counter(x for x in (disc(a["ruta"]) for a in archivos if "ARCHIVAD" not in n0(a["ruta"])) if x)
    return dict(datos=d, disciplinas=dict(cuenta), leidos=len(todos), plantas=sorted({rotulo(x) for x in enplano}), hay_modelo=bool(modelos))

# ---------- cuadros de acabados ----------
CAMPO = [("piso", r"PISOS?|SUELO"), ("muro", r"MUROS?|MAMPOSTERIA"), ("enchape", r"MUROS? DUCHA|ENCHAPES?|SALPICADERO|MESON(?: Y SALPICADERO)?|MUROS? ASCENSOR"), ("zocalo", r"ZOCALOS?|GUARDAESCOBAS?"), ("cielo", r"TECHOS?|CIELOS?(?: RASOS?)?"), ("metalica", r"VENTANAS?"), ("puerta", r"PUERTAS?"), ("mueble", r"MUEBLES?(?: IN SITU)?")]
def cuadros(arq):
    """Bloques «título, Piso:, Muro:, Techo:» de los cuadros de acabados. Une por columna los renglones que siguen."""
    out = []
    for a in arq:
        s = a["lectura"].get("sitio") or []
        if not re.search(r"CUADRO|ESPECIFICACI|ACABADO", n0(nombre(a["ruta"]))) and not any("CUADRO DE ACABADOS" in n0(t[0]) for t in s[:4000]): continue
        s = [t for t in s if abs(t[5]) < 5]
        guia = [t for t in s if re.match(r"(PISOS?|MUROS?|TECHOS?) ?:", n0(t[0]))]
        if len(guia) < 3: continue
        k = niveles(" ".join(titulo(a))) or set().union(*[niveles(t[0]) for t in s if "ACABADO" in n0(t[0])] or [set()])
        cols = []
        for t in sorted(guia, key=lambda t: t[1]):
            if not cols or t[4] != cols[-1][1] or t[1] - cols[-1][0] > 4 * t[3]: cols.append((t[1], t[4], t[3]))
        for x, p, h in cols:
            r = sorted((t for t in s if t[4] == p and -2.5 * h < t[1] - x < 2.5 * h and .6 * h < t[3] < 1.6 * h), key=lambda t: t[2]); b = campo = None; antes = None; saltos = sorted(round(j[2] - i[2], 2) for i, j in zip(r, r[1:]) if j[2] - i[2] > .5 * h); tipico = Counter(saltos).most_common(1)[0][0] if saltos else h
            for t in r:
                u = n0(t[0]); m = re.match(r"([A-Z ]{3,28}?) ?: ?(.*)", u); c = m and next((c for c, q in reversed(CAMPO) if re.fullmatch(q, m[1].strip())), None)
                if c == "muro" or (m and re.fullmatch(r"MUROS? (DUCHA|ASCENSOR)", m[1].strip())): c = "enchape" if m[1].strip() not in ("MURO", "MUROS") else "muro"
                paso = t[2] - antes if antes is not None else 9e9; salto = antes is not None and paso > 2.2 * h; antes = t[2]
                if c:
                    if b is None: continue
                    v = t[0].split(":", 1)[1].strip(); b[c] = (b[c] + "; " if c in b else "") + v; campo = c
                elif not re.search(r"\d", t[0]) and _sigue(r, t) and len(t[0]) < 50 and (E.clasificar(t[0]) != "otro" or paso > 1.04 * tipico): i = r.index(t); previo = r[i - 1][0] if i and ":" not in r[i - 1][0] and len(r[i - 1][0]) > 24 and paso <= 1.04 * tipico and (i == 1 or r[i - 1][2] - r[i - 2][2] > 1.04 * tipico) else ""; b = dict(titulo=f"{previo} {t[0]}".strip(), plano=corto(a["ruta"]), niveles=k); campo = None; out.append(b)
                elif b is not None and campo and not salto: b[campo] += " " + t[0].strip()
                elif b is not None and not campo and not salto: b["titulo"] += " " + t[0].strip()
                else: campo = None if salto else campo
    return [b for b in out if len(b) > 3]
def _sigue(r, t):      # es título si el renglón siguiente abre un campo
    i = r.index(t); return i + 1 < len(r) and bool(re.match(r"[A-Z ]{3,28} ?:", n0(r[i + 1][0])))

# ---------- espacios ----------
NO = re.compile(r":|\bVER\b|\bPROY|\bDET|\bN\.? ?[EF]\.|^PISO |^MURO|\bEJE\b|TUBERIA|BAJANTE|SIFON|^CAJA|GABINETE|MEDIDOR|REJILLA|TOMA |PUERTA|VENTANA|MESON|BARANDA|ESPEJO|^SALIDA|VACIO|FACHADA|^CORTE|SECCION|MATERIAL|ESTANDAR|SENAL|PINTURA|ENCHAPE|CONCRETO|LADRILLO|LAMINA|PROYECCION|ESCALA|^ING|^ARQ|LAVAMANOS|SANITARIO|DUCTO|CUADRO|\d ?[X×] ?\d|CALENTADOR|TABLERO ELECTRICO")
def nombra(t):
    u = n0(t).strip(" .-")
    if re.match(r"\s*[a-záéíóúñ\d]", t) or re.search(r"\b(PISOS|CORRESPONDE|JARDINERA|ANCLAJE|DUCTOS?)\b", u): return False      # frases de notas, no nombres de recintos
    return 2 < len(u) < 42 and not NO.search(u) and len(u.split()) <= 6 and E.clasificar(u) not in ("otro",)
CONJ = re.compile(r"^(APTO|APARTAMENTO|CASA|LOCAL|OFICINA|BODEGA|HABITACION|PARQUEADERO)\.?\s*([A-Z]?-?[X\d]{1,2}\d*)$")
def bonito(t): return re.sub(r"\s+", " ", t).strip(" .-").capitalize() if t.isupper() else re.sub(r"\s+", " ", t).strip()

# Área máxima creíble por tipo. Si el recinto da más, es un corredor o zona sin nombre que quedó pegada: se deja en blanco.
TOPE = dict(tableros=30, lavanderia=60, bano=12, bano_apto=10, bano_pmr=12, aseo=12, ascensor=12, telecom=25, celdas=30, escalera=60, balcon=40, basuras=80)
SECTOR = lambda r: " ".join(sorted(" ".join(x) for x in re.findall(r"\b(ETAPA|TORRE|BLOQUE|SECTOR|ZONA)[ _-]*(\d{1,2}|[A-Z])\b", n0(nombre(r)))))
def medidas(l):
    """{texto: (m², cierre)} de los recintos que el lector midió en la planta, sin los que no cierran, y la lista de huecos."""
    s, out, huecos = l.get("sitio") or [], {}, []
    for pag in l.get("areas") or []:
        juntos = defaultdict(list)
        for x in pag["lista"]: juntos[x.get("con", x["i"])].append(x)
        for i, v in juntos.items():
            j = next((x for x in v if x["i"] == i), None)
            if not j or j["m2"] < .5: continue
            if j["vacio"] or E.clasificar(s[i][0]) == "ascensor":
                if j["vacio"] or j["cierre"] >= .72: huecos.append((bonito(s[i][0]), j["m2"], "Dos diagonales cruzadas en la planta" if j["vacio"] else "Recinto cerrado con ese nombre"))
                continue
            if j["cierre"] < (.85 if j["calle"] else .72): continue
            suyos = [x["i"] for x in v if nombra(s[x["i"]][0])]; dueno = next((x for x in suyos if CONJ.match(n0(s[x][0]).strip(" .-"))), suyos[0] if suyos else None)      # «Apto 501» manda sobre «Sala/comedor»
            if dueno is not None and j["m2"] < .5 * pag["piso"] and j["m2"] <= TOPE.get(E.clasificar(s[dueno][0]), 9e9): out[dueno] = (j["m2"], j["cierre"])
    return out, huecos

def espacios(archivos):
    """Lista de espacios por piso para las matrices, con advertencias automáticas y el reparto del área de cada piso."""
    todos, arq = vigentes(archivos); pl = plantas(arq); cq = cuadros(arq); modelos = [a for a in arq if a["lectura"]["clase"] == "ifc"]; adv = []; filas = {}
    def avisa(pri, clase, piso, esp, tema, que, fu, acc, resp="Arquitectura", aplica=()): adv.append(dict(prioridad=pri, clase=clase, piso=piso, espacio=esp, tema=tema, que=que, fuentes=fu, accion=acc, responde=resp, aplica=set(aplica)))
    def suma(k, nom, tipo, fuente, area=None, n=1, estado="P"):
        f = filas.setdefault((k, "ASCENSOR" if tipo == "ascensor" else re.sub(r"[_ ]+", " ", re.sub(r"S\b", "", n0(nom)))), dict(nivel=k, nombre=nom, tipo=tipo, area=None, n=0, planos=[], estados=set(), med={}, sec={}))
        f["n"] = max(f["n"], n); f["estados"].add(estado); f["area"] = f["area"] or area
        if fuente not in f["planos"]: f["planos"].append(fuente)
    pisos_plano = defaultdict(set)      # acabados de piso rotulados en cada planta
    contorno, tajos = defaultdict(dict), defaultdict(dict)      # piso: {sector: (m², muros, cierra)} y sus huecos
    for a, ks in pl:
        l = a["lectura"]; med, hue = medidas(l); sec = SECTOR(a["ruta"]); s = l.get("sitio") or [[t[0], None, None, t[1], t[2], 0] for t in l["textos"]]; ref = corto(a["ruta"])
        titulos = [(t, niveles(t[0])) for t in s if re.search(r"\b(PLANTA|PISO|NIVEL|SOTANO|CUBIERTA)\b", n0(t[0])) and len(t[0]) < 60 and not MUDO.search(n0(t[0]))] if l["clase"] == "dwg" else []
        alto = max((t[3] for t, k in titulos if k), default=0); titulos = [(t, k) for t, k in titulos if k and t[3] >= alto * .6]
        varios = len({tuple(sorted(map(str, k))) for _, k in titulos}) > 1
        if not ks and not titulos: avisa("Media", "Falta información", "Varios", nombre(a["ruta"]), "Piso sin identificar", "El dibujo no trae un título que diga a qué piso corresponde.", ref, "Escribir el título de cada planta."); continue
        if l["clase"] == "dwg": avisa("Media", "Por aclarar", "Varios", nombre(a["ruta"]), "Dibujo sin plano publicado", "Los espacios salen de un DWG, que puede ser preliminar." + (" Como tiene varias plantas en el mismo dibujo, cada texto se asignó al título más cercano." if varios else ""), ref, "Confirmar la asignación de espacios y cargar el PDF vigente.")
        cuenta = Counter(); parcial = defaultdict(list)
        if l.get("areas"):
            for k in ks:
                c = sum(p["piso"] + p["vacio"] for p in l["areas"])
                if c > contorno[k].get(sec, (0,))[0]: contorno[k][sec] = (c, sum(p["muros"] for p in l["areas"]), min(p["nota"] for p in l["areas"]) >= .75, ref, l["escala"]); tajos[k][sec] = hue
        for it, t in enumerate(s):
            u = n0(t[0]); m = re.match(r"PISO (?!TIPO|\d)(?:EN |DE )?(.{4,50})", u)
            kk = min(titulos, key=lambda q: abs(q[0][1] - t[1]) + abs(q[0][2] - t[2]))[1] if varios and t[1] is not None else ks or (titulos[0][1] if titulos else set())
            if m and not re.search(r"FINO|TERMINAD", u):
                for k in kk: pisos_plano[k].add(t[0].strip())
            if not nombra(t[0]): continue
            area = next((float(x[1].replace(",", ".")) for q in s if t[1] is not None and q[1] is not None and q[4] == t[4] and abs(q[1] - t[1]) < 12 * t[3] and 0 < q[2] - t[2] < 4 * t[3] for x in [re.search(r"(\d{1,4}[.,]\d{1,2}) ?M(?:2|²|TS)", n0(q[0]))] if x), None)
            c = CONJ.match(u)
            for k in kk:
                nom = bonito(t[0])
                if c: nom = f"{c[1].capitalize()} {(str(k) + c[2][-2:]) if isinstance(k, int) and k > 0 and c[1] in ('APTO', 'APARTAMENTO') and (c[2].startswith('X') or len(kk) > 1) else c[2]}"
                cuenta[k, nom] += 1; suma(k, nom, E.clasificar(u), ref, area, cuenta[k, nom]); parcial[k, nom].append(med.get(it))
        for (k, nom), v in parcial.items():      # el total solo vale si se midieron todos los que llevan ese nombre
            g = next((f for f in filas.values() if f["nivel"] == k and f["nombre"] == nom), None)
            if g: g["sec"][sec] = max(g["sec"].get(sec, 0), len(v))
            f = g if all(v) else None
            m = sorted(x[0] for x in v if x)
            if f and len(m) > 2 and m[-1] > 2 * m[len(m) // 2]: f = None      # uno se desbordó: el total no sirve
            if f and sum(x[0] for x in v) > f["med"].get(sec, (0,))[0]: f["med"][sec] = (round(sum(x[0] for x in v), 1), min(x[1] for x in v))
    for m in modelos:
        for nv in m["lectura"]["niveles"]:
            for k in niveles(nv["nombre"]):
                for num, nom, area in nv["espacios"]:
                    if len(nom) > 2: suma(k, bonito(nom), E.clasificar(nom), "Modelo", area, 1, "M")
    for f in filas.values():      # etapas o torres en planos distintos se suman; el plano general, si además existe, no
        if len(f["sec"]) > 1: f["sec"].pop("", None); f["med"].pop("", None)
        if f["sec"] and not CONJ.match(n0(f["nombre"])): f["n"] = sum(f["sec"].values())
    # lo que se repite sin número se deja en una sola fila, con la cantidad
    con_aptos = {f["nivel"] for f in filas.values() if f["tipo"] == "apto"}
    for f in filas.values():
        if f["nivel"] in con_aptos and f["n"] >= 3 and f["tipo"] in ("bano", "bano_pmr", "lavanderia", "estar", "cocina", "alcoba", "balcon"):
            f["nombre"] += " de apartamentos"; f["interior"] = True
            if f["tipo"] == "bano": f["tipo"] = "bano_apto"
    lista = []
    for f in sorted(filas.values(), key=lambda f: (orden(f["nivel"]), f["tipo"] in ("apto", "bano_apto"), f["nombre"])):
        k = f["nivel"]; nom = f["nombre"] + (f" ({f['n']})" if f["n"] > 1 else "")
        e = dict(piso=rotulo(k), cod="", nombre=nom, **superficie(f), tipo=f["tipo"], arq={}, tec={}, _k=k, _n=n0(f["nombre"]), _p=", ".join(f["planos"][:3]))
        q = emparejar(e, cq)
        if q:
            for g in ("piso", "muro", "enchape", "cielo"):
                if g in q: e["arq"][g] = dict(material=q[g], nota=None, plano=q["plano"], estado="P")
            for g in ("zocalo", "metalica", "mueble"):
                if g in q: e["arq"][g] = dict(nota=q[g], plano=q["plano"], estado="P")
            if "puerta" in q: e["arq"]["metalica" if re.search("METAL|LAMINA|GALVAN|ALUMIN", n0(q["puerta"])) else "madera"] = dict(nota=q["puerta"], plano=q["plano"], estado="P")
        lista.append(e)
    for i, e in enumerate(lista): e["cod"] = f"{'S' if e['piso'][0] == 'S' else 'P'}{'cub' if e['_k'] == 'C' else 'tipo' if e['_k'] == 'T' else f'{abs(e["_k"]):02d}'}-{1 + sum(x['piso'] == e['piso'] for x in lista[:i]):02d}"
    # los apartamentos que se repiten en altura deben medir lo mismo
    pilas = defaultdict(list)
    for e in lista:
        m = re.search(r"\d(\d\d)$", e["_n"])
        if e["tipo"] == "apto" and e["area"] and m: pilas[m[1]].append(e)
    raros = []
    for v in pilas.values():
        if len(v) < 3: continue
        md = sorted(e["area"] for e in v)[len(v) // 2]
        for e in v:
            if abs(e["area"] / md - 1) > .15: e["confianza"] = "Baja"; raros.append((e, md))
            elif e["metodo"].startswith("Medida"): e["confianza"] = "Alta"
    pisos, huecos = [], []
    for k, v in sorted(contorno.items(), key=lambda x: orden(x[0])):
        v = {q: x for q, x in v.items() if q or len(v) == 1}      # con planos por etapa o torre no se suma el general
        if not all(x[2] for x in v.values()): continue             # si una parte no cierra, el total del piso engaña
        pisos.append((rotulo(k), round(sum(x[0] for x in v.values()), 1), round(sum(x[1] for x in v.values()), 1), "Medido en " + ", ".join(f"{x[3]} (1:{x[4]})" for x in v.values()))); huecos += [(rotulo(k), *h) for q in v for h in tajos[k].get(q, ())]
    de = lambda f: [(e["piso"], e["nombre"]) for e in lista if f(e)]
    # advertencias que se pueden sacar sin criterio de diseño
    if not cq: avisa("Alta", "Falta información", "Todos", "Todos", "Cuadro de acabados", "No se encontró un cuadro de acabados que se pueda leer.", "Planos de arquitectura leídos", "Cargar el cuadro o diligenciar la matriz a mano.")
    elif de(lambda e: not e["arq"]): v = de(lambda e: not e["arq"]); avisa("Media", "Falta información", "Varios", f"{len(v)} espacios", "Espacios sin acabados", "Están en las plantas o en el modelo y no se encontraron en los cuadros de acabados.", ", ".join(dict.fromkeys(q["plano"] for q in cq)), "Agregarlos al cuadro. La matriz los marca en la columna de advertencias.", aplica=v)
    if cq and not any("zocalo" in q for q in cq): avisa("Media", "Falta información", "Todos", "Todos", "Zócalos", "Ningún cuadro de acabados menciona zócalo o guardaescobas.", ", ".join(dict.fromkeys(q["plano"] for q in cq)), "Definir material y altura, o decir que no lleva.")
    for k, v in sorted(pisos_plano.items(), key=lambda x: orden(x[0])):
        dicho = " ".join(n0(q.get("piso", "")) for q in cq if k in q["niveles"]); clave = lambda t: [w for w in re.findall(r"[A-Z]{5,}", n0(t)) if w not in ("PISOS", "COLOR", "TIPO", "PLACA", "GRANO", "ENCHAPE", "TABLETA")]
        fuera = [t for t in sorted(v) if dicho and clave(t) and not any(w[:6] in dicho for w in clave(t))]
        if fuera: avisa("Alta", "Inconsistencia", rotulo(k), "Acabado de piso", "Planta contra cuadro", "La planta rotula acabados de piso que el cuadro de ese nivel no menciona: " + "; ".join(fuera[:8]) + ".", ", ".join(dict.fromkeys(q["plano"] for q in cq if k in q["niveles"])) + "; planta del nivel", "Definir cuál rige y corregir el otro.")
    for m in modelos:
        for nv in m["lectura"]["niveles"]:
            for k in niveles(nv["nombre"]):
                if isinstance(k, int) and pl and not any(k in q for _, q in pl): avisa("Media", "Inconsistencia", rotulo(k), "Todo el piso", "Nivel solo en el modelo", f"El modelo tiene {nv['nombre']} y no se encontró su planta.", nombre(m["ruta"]), "Cargar la planta o confirmar el nivel.")
    if raros: avisa("Media", "Por aclarar", "Varios", f"{len(raros)} apartamentos", "Área atípica", "Miden distinto a los que tienen encima o debajo: " + "; ".join(f"{e['nombre']} ({e['area']} contra {m} m2)" for e, m in raros[:12]) + ".", "Medición sobre las plantas", "Revisar si el plano cambia o si la medición falló por un muro sin cerrar.", aplica=[(e["piso"], e["nombre"]) for e, _ in raros])
    mudas = [(corto(a["ruta"]), a["lectura"]["sinAreas"]) for a, _ in pl if a["lectura"].get("sinAreas")]
    if mudas: avisa("Baja", "Por aclarar", "Varios", "Áreas", "Plantas sin medir", "; ".join(f"{r}: {q}" for r, q in mudas[:10]) + ".", "Plantas de arquitectura", "Escribir la escala junto al título o el área junto al nombre.")
    # planos citados que no están, solo para códigos con la misma forma que los nombres de archivo
    tengo = {f"{a}-{b}" for x in archivos for a, b in re.findall(r"\b([A-Z]{2,3})[- ]?(\d{3})\b", n0(nombre(x["ruta"])))}; series = {t.split("-")[0] for t in tengo}; cita = defaultdict(set)
    for a, _ in pl:
        for t in a["lectura"]["textos"]:
            for x, y in re.findall(r"\b([A-Z]{2,3}) ?- ?(\d{3})\b", n0(t[0])):
                if x in series and sum(t2.startswith(x + "-") for t2 in tengo) > 2 and f"{x}-{y}" not in tengo: cita[f"{x}-{y}"].add(corto(a["ruta"]))
    if cita: avisa("Alta", "Falta información", "Varios", "Detalles", "Planos citados que no están", f"Las plantas remiten a {len(cita)} planos que no se encontraron: " + ", ".join(sorted(cita)[:60]) + (f" y {len(cita) - 60} más" if len(cita) > 60 else "") + ".", ", ".join(sorted(set().union(*cita.values()))[:8]), "Cargarlos o corregir la remisión.")
    for e in lista:
        if not e["arq"]: e["arq"] = {}
        e["origen"] = e.pop("_p"); e.pop("_k"); e.pop("_n")
    return lista, adv, cq, dict(pisos=pisos, huecos=huecos)

def superficie(f):
    """Lo escrito en plano o modelo manda; si no, lo medido, sumando etapas o torres del mismo piso."""
    med = f["med"] if len(f["med"]) == len(f["sec"]) else {}; c = min((x[1] for x in med.values()), default=0); m = round(sum(x[0] for x in med.values()), 1) if med else None
    if med and CONJ.match(n0(f["nombre"])): m = max(x[0] for x in med.values())
    if f["area"]: return dict(area=round(f["area"], 1), metodo="Escrita en el plano o en el modelo", confianza="Alta", area_plano=m)
    if not m: return dict(area=None)
    return dict(area=m, metodo="Medida en la planta: recinto cerrado por muros, a la escala del plano", confianza="Media" if c >= .85 else "Baja")

def emparejar(e, cq):
    """El bloque del cuadro que describe este espacio: mismo piso si lo dice, y mismo nombre o mismo tipo."""
    k = e["_k"]; suyo = [q for q in cq if k in q["niveles"]]
    v = suyo or [q for q in cq if not q["niveles"] or ("T" in q["niveles"] and isinstance(k, int) and k > 1)]
    pal = lambda t: {w.rstrip("S") for w in re.findall(r"[A-Z]{2,}", n0(t))} - {"ZONA", "CUARTO", "COMUN", "COMUNE", "SALA", "DE", "DEL", "LA", "LO", "EL", "EN", "APARTAMENTO"}
    mias = pal(e["_n"]); mejor, nota = None, 0
    for q in v:
        t = re.sub(r"\bOTROS\b", "", n0(q["titulo"])); suyas = pal(t); p = 3 * len(mias & suyas) - .5 * len(suyas - mias) - .5 * len(mias - suyas)
        if e["tipo"] == "apto" and re.search(r"\bSALA\b.*COMEDOR", t): p = 4
        elif E.clasificar(q["titulo"]) == e["tipo"] and e["tipo"] not in ("otro", "terraza", "reunion", "oficina", "deposito", "jardin", "gimnasio_ext"): p += 2
        elif E.clasificar(q["titulo"]) != e["tipo"] and "otro" not in (e["tipo"], E.clasificar(q["titulo"])) and not (e["tipo"] == "bano_apto" and t.startswith("BANO")): p -= 2.5
        if e["tipo"] == "bano_apto" and t == "BANO": p += 3
        if p > nota: mejor, nota = q, p
    return mejor if nota >= 1.5 else None
