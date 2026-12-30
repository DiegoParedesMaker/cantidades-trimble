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

def espacios(archivos):
    """Lista de espacios por piso para las matrices, con advertencias automáticas."""
    todos, arq = vigentes(archivos); pl = plantas(arq); cq = cuadros(arq); modelos = [a for a in arq if a["lectura"]["clase"] == "ifc"]; adv = []; filas = {}
    def avisa(pri, clase, piso, esp, tema, que, fu, acc, resp="Arquitectura", aplica=()): adv.append(dict(prioridad=pri, clase=clase, piso=piso, espacio=esp, tema=tema, que=que, fuentes=fu, accion=acc, responde=resp, aplica=set(aplica)))
    def suma(k, nom, tipo, fuente, area=None, n=1, estado="P"):
        f = filas.setdefault((k, "ASCENSOR" if tipo == "ascensor" else re.sub(r"[_ ]+", " ", re.sub(r"S\b", "", n0(nom)))), dict(nivel=k, nombre=nom, tipo=tipo, area=None, n=0, planos=[], estados=set()))
        f["n"] = max(f["n"], n); f["estados"].add(estado); f["area"] = f["area"] or area
        if fuente not in f["planos"]: f["planos"].append(fuente)
    pisos_plano = defaultdict(set)      # acabados de piso rotulados en cada planta
    for a, ks in pl:
        l = a["lectura"]; s = l.get("sitio") or [[t[0], None, None, t[1], t[2], 0] for t in l["textos"]]; ref = corto(a["ruta"])
        titulos = [(t, niveles(t[0])) for t in s if re.search(r"\b(PLANTA|PISO|NIVEL|SOTANO|CUBIERTA)\b", n0(t[0])) and len(t[0]) < 60 and not MUDO.search(n0(t[0]))] if l["clase"] == "dwg" else []
        alto = max((t[3] for t, k in titulos if k), default=0); titulos = [(t, k) for t, k in titulos if k and t[3] >= alto * .6]
        varios = len({tuple(sorted(map(str, k))) for _, k in titulos}) > 1
        if not ks and not titulos: avisa("Media", "Falta información", "Varios", nombre(a["ruta"]), "Piso sin identificar", "El dibujo no trae un título que diga a qué piso corresponde.", ref, "Escribir el título de cada planta."); continue
        if l["clase"] == "dwg": avisa("Media", "Por aclarar", "Varios", nombre(a["ruta"]), "Dibujo sin plano publicado", "Los espacios salen de un DWG, que puede ser preliminar." + (" Como tiene varias plantas en el mismo dibujo, cada texto se asignó al título más cercano." if varios else ""), ref, "Confirmar la asignación de espacios y cargar el PDF vigente.")
        cuenta = Counter()
        for t in s:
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
                cuenta[k, nom] += 1; suma(k, nom, E.clasificar(u), ref, area, cuenta[k, nom])
    for m in modelos:
        for nv in m["lectura"]["niveles"]:
            for k in niveles(nv["nombre"]):
                for num, nom, area in nv["espacios"]:
                    if len(nom) > 2: suma(k, bonito(nom), E.clasificar(nom), "Modelo", area, 1, "M")
    # lo que se repite sin número se deja en una sola fila, con la cantidad
    con_aptos = {f["nivel"] for f in filas.values() if f["tipo"] == "apto"}
    for f in filas.values():
        if f["nivel"] in con_aptos and f["n"] >= 3 and f["tipo"] in ("bano", "bano_pmr", "lavanderia", "estar", "cocina", "alcoba", "balcon"):
            f["nombre"] += " de apartamentos"; f["interior"] = True
            if f["tipo"] == "bano": f["tipo"] = "bano_apto"
    lista = []
    for f in sorted(filas.values(), key=lambda f: (orden(f["nivel"]), f["tipo"] in ("apto", "bano_apto"), f["nombre"])):
        k = f["nivel"]; nom = f["nombre"] + (f" ({f['n']})" if f["n"] > 1 else "")
        e = dict(piso=rotulo(k), cod="", nombre=nom, area=round(f["area"], 1) if f["area"] else None, tipo=f["tipo"], arq={}, tec={}, _k=k, _n=n0(f["nombre"]), _p=", ".join(f["planos"][:3]))
        q = emparejar(e, cq)
        if q:
            for g in ("piso", "muro", "enchape", "cielo"):
                if g in q: e["arq"][g] = dict(material=q[g], nota=None, plano=q["plano"], estado="P")
            for g in ("zocalo", "metalica", "mueble"):
                if g in q: e["arq"][g] = dict(nota=q[g], plano=q["plano"], estado="P")
            if "puerta" in q: e["arq"]["metalica" if re.search("METAL|LAMINA|GALVAN|ALUMIN", n0(q["puerta"])) else "madera"] = dict(nota=q["puerta"], plano=q["plano"], estado="P")
        lista.append(e)
    for i, e in enumerate(lista): e["cod"] = f"{'S' if e['piso'][0] == 'S' else 'P'}{'cub' if e['_k'] == 'C' else 'tipo' if e['_k'] == 'T' else f'{abs(e["_k"]):02d}'}-{1 + sum(x['piso'] == e['piso'] for x in lista[:i]):02d}"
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
    return lista, adv, cq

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
