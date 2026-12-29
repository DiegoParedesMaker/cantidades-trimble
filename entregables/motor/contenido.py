"""Qué demuestra el contenido de un archivo: títulos de plano, rastros en sus textos u objetos de un modelo IFC."""
import re
from collections import Counter, defaultdict
from catalogo import AJENAS, CLASES, COMPONENTES, CUADROS, DE_PISO, DIBUJADO, PIEZAS, PISO_SOLO, PISOS, RASTROS, SUELTO, TIPO_CARPETA, TIPO_EXT, TIPOS, TITULO, VACIO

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


def preparar(leidos, norma):
    """Agrega a cada archivo lo que dice su contenido. a['lee']: 'si', 'poco' (casi sin textos), 'no'."""
    grupos = defaultdict(list)
    for a in leidos:
        l = a["lectura"] or {}
        a |= {"titulos": [], "textos": [], "lee": "no", "memo": {}, "norma": norma, "falla": l.get("error", "")}
        if "clase" not in l: continue
        if l["clase"] == "ifc":
            a["lee"], a["tipos"], a["textos"] = "si", l.get("tipos", {}), [norma(t[0]) for t in l["textos"]]
            continue
        doc = "plano" not in a["clase"] or l["clase"] in ("docx", "xlsx", "xlsm", "xlsb", "pptx", "doc", "xls") or l["clase"] == "pdf" and not l.get("grande") and not (a["clase"] == {"plano"} and l["paginas"] < 3)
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
        a["componentes"] = componentes(a, norma)
        a["ajenas"] = {h for h, pat in AJENAS.items() if a["discs"] == {"ARQ"} and "plano" in a["clase"] and any(t[3] and re.search(pat, t[0]) for t in a["titulos"])}


def prueba(i, a, pat, nombre):
    """(fuerza, evidencia): 2 lo titula, 1 lo insinúa, 0 no dice nada. nombre: el entregable sin tildes."""
    llave = (pat, i["hoja"], nombre)
    if llave in a["memo"]: return a["memo"][llave]
    res = (0, "")
    if pat and pat[0] != "#":
        de_piso = pat.startswith(PISOS)
        sirve = [t for t in a["titulos"] if re.search(pat, t[0]) and (not de_piso or re.search(DE_PISO, t[0]) or re.search(pat[len(PISOS) + 1:] or "$^", t[0]))]
        if sirve:
            t = max(sirve, key=lambda t: t[3])
            pag = f", página {t[2]}" if a["ext"] == "pdf" and t[2] > 1 else ""
            res = (2 if t[3] else 1, f"Título: «{t[1][:90]}»{pag}" + (f" y {len(sirve) - 1} más" if len(sirve) > 1 else ""))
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
        if re.fullmatch(ext, a["ext"]): return n, "formato"
    nombre, l = a["texto"], a.get("lectura") or {}
    carpetas = [norma(c) for c in a["ruta"].split("/")][::-1]
    if a["ext"] in ("dwg", "dxf", "dwf") or l.get("grande") or a["ext"] == "pdf" and l.get("paginas", 1) < 3 and any("PLANO" in c for c in carpetas):
        return "Plano", "formato" if a["ext"] != "pdf" else "tamaño de la hoja" if l.get("grande") else "carpeta"
    hallado = por(nombre)
    if hallado: return hallado, "nombre"
    primeros = [norma(t[0]) for t in l.get("textos", []) if t[2] == 1]
    for t in [x[0] for x in a["titulos"] if x[3]] + primeros[:25]:     # el primer renglón que lo diga
        if len(t) < 90 and (hallado := por(t)): return hallado, "contenido"
    for c in carpetas:
        hallado = next((n for n, pat in TIPO_CARPETA if re.search(pat, c)), None)
        if hallado: return hallado, "carpeta"
    if any("PLANO" in c for c in carpetas) and a["ext"] == "pdf": return "Plano", "carpeta"
    return ("Documento general" if a["motivo"] else "Documento técnico"), "descarte"


def clasificar(a, cubre, sugiere, norma):
    """(clasificación, confianza, disciplina, de dónde sale). Siempre hay una: la carpeta es la base y el contenido afina.
    Lo que no cubre una fila: plano = esencial, modelo = parte integral, documento = complemento."""
    discs = a["discs"] - ({"ESM"} if {"EST", "ESM"} <= a["discs"] else set())
    disc = ", ".join(sorted(discs)) or "General"
    ruta, tipo, leido = norma(a["ruta"]), a["tipo_info"], a["lee"] == "si"
    por = [f"Disciplina {disc} por {'la carpeta' if a['carpeta_disc'] else 'el nombre o el contenido'}" if discs else "Sin carpeta de disciplina", f"estado por la carpeta {a['ruta'].split('/')[0] or 'raíz'}"]
    if cubre:
        por.append("entregable confirmado por el contenido" if leido else "entregable asignado por una persona" if any(i.get("manual") for i in cubre) else "entregable por el nombre")
        return "Entregable", "Alta" if leido or any(i.get("manual") for i in cubre) else "Media", disc, "; ".join(por)
    clase = next((c for c, tipos in CLASES.items() if tipo in tipos), None)
    if not clase and re.search(r"\bOBRA\b", ruta): clase = "Documento de obra"
    if not clase and "administrativo" in a["motivo"]: clase = "Administrativo"
    en_planos = re.search(r"\bPLANOS\b", ruta) and a["ext"] == "pdf"
    if a["clase"] == {"modelo"} or tipo.startswith("Modelo"): clase, dice = "Modelo: parte integral del diseño", "por el formato"
    elif not clase and (tipo == "Plano" or en_planos): clase, dice = "Plano: esencial de diseño", "por la carpeta de planos" if en_planos else "por el formato"
    else: dice = f"por {'la carpeta' if a['tipo_por'] in ('carpeta', 'descarte') else 'el ' + a['tipo_por'] if a['tipo_por'] != 'tamaño de la hoja' else 'el tamaño de la hoja'}"
    por.append(f"tipo {dice}" + ("; contenido leído" if leido else ""))
    if sugiere: por.append("hay una fila probable por confirmar")
    confianza = "Baja" if not discs and not a["tipo_por"] == "formato" or a["tipo_por"] == "descarte" else "Alta" if leido or a["tipo_por"] == "formato" and a["carpeta_disc"] else "Media"
    return clase or "Documento: complemento de diseño", confianza, disc, "; ".join(por)
