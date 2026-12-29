"""El Excel de entregables que lleva el coordinador: qué da por entregado y con qué archivos.
Sirve para dos cosas: tomar los archivos que él asignó, si están en Trimble, y mostrar dónde su avance difiere del que tiene respaldo."""
import difflib
import re
from collections import defaultdict

import openpyxl

SIN, ATRAS, DE_MAS, CITA, OTRA = ("Lo da por entregado y no encontré su archivo en Trimble", "Lo da por completado y su archivo sigue en Compartida o General", "Hay archivo en Trimble y no lo ha marcado o lo tiene más atrás",
                                  "Cita archivos que no están en Trimble", "Su Excel no tiene esta fila")
ORDEN = [SIN, ATRAS, CITA, DE_MAS, OTRA]


def declarado(ruta):
    """El promedio general que muestra su hoja AVANCE, tal como quedó guardado."""
    ws = openpyxl.load_workbook(ruta, data_only=True)["AVANCE"]
    for fila in ws.iter_rows(values_only=True):
        for k, v in enumerate(fila):
            if "PROMEDIO GENERAL" in str(v or "").upper(): return next((float(x) for x in fila[k + 1:] if isinstance(x, (int, float))), None)
    return None


def pareja(items, suyos, norma, con_mencion):
    """Une cada fila con la del coordinador: misma disciplina, mismo entregable y mismo espacio."""
    llave = lambda i: "modelo" if i["modelo"] else norma(con_mencion(i["nombre"])[1])
    por, torres = defaultdict(lambda: defaultdict(list)), {norma(c["espacio"]) for c in suyos if c["grupo"] == "torre" and c["espacio"]}
    for c in suyos: por[(c["hoja"], c["clase"])][llave(c)].append(c)
    for i in items:
        grupo, k = por[(i["hoja"], i["clase"])], llave(i)
        lista = grupo.get(k) or next((grupo[x] for x in difflib.get_close_matches(k, list(grupo), 1, 0.88)), [])
        mismo = [c for c in lista if norma(c["espacio"]) == norma(i["espacio"])]
        if not mismo: mismo = [c for c in lista if c["grupo"] == i["grupo"] and (i["grupo"] != "torre" and not (c["espacio"] and i["espacio"]) or i["grupo"] == "torre" and len(torres) < 2)]
        i["coord"] = mismo[0] if mismo else None


def buscador(leidos, norma):
    """Encuentra en Trimble el archivo que el coordinador escribió, aunque le falte la extensión o parte del nombre."""
    tallo = lambda t: norma(re.sub(r"\.\w{2,4}$", "", t.strip()))
    hay = [(tallo(a["nombre"]), norma(a["nombre"]), a) for a in leidos if a["estado"] and not a["fuera"]]
    def buscar(texto):
        si, no = [], []
        for t in re.split(r"[\n;]+", texto):
            t = t.strip(" -•·\t").rsplit("/", 1)[-1]
            if len(norma(t)) < 4 or t.startswith("…"): continue
            con_ext = re.search(r"\.\w{2,4}$", t)
            va = [a for _, n, a in hay if n == norma(t)] or [a for s, _, a in hay if s == tallo(t)] if con_ext else [a for s, _, a in hay if s == tallo(t)]
            if not va and len(tallo(t)) >= 10: va = [a for s, _, a in hay if re.search(r"\b" + re.escape(tallo(t)) + r"\b", s)][:12]
            si += va
            if not va: no.append(t)
        return list({id(a): a for a in si}.values()), no
    return buscar


def aplicar(i, buscar):
    """Lo que el coordinador asignó cuenta si el archivo existe. También confirma lo que el aplicativo solo sugería."""
    c = i.get("coord")
    if not c: return
    suyos, i["cita"] = buscar(c["archivos"]) if c["archivos"] else ([], [])
    ya = {id(a) for a in i["hallados"]}
    nuevos = [a for a in suyos if id(a) not in ya]
    for a in nuevos: a["dice"][i["clave"]] = "Lo asignó el coordinador en su Excel"
    if not ya and not nuevos and c["estado"] != "Abierto":
        nuevos = i["dudas"][:12]
        for a in nuevos: a["dice"][i["clave"]] = f"{a['dice'].get(i['clave']) or 'Era una sugerencia'}. El coordinador da esta fila por {c['estado'].lower()}"
    if nuevos:
        i["por_coord"] = True
        i["hallados"] = i["hallados"] + nuevos
        i["dudas"] = [a for a in i["dudas"] if all(a is not n for n in nuevos)]


def comparar(items, orden):
    """Fila por fila, dónde difieren lo declarado y lo que tiene archivo."""
    salida = []
    for i in items:
        c, tiene = i.get("coord"), max((a["estado"] for a in i["hallados"]), key=orden.index, default="Abierto")
        dif = OTRA if not c else SIN if c["estado"] != "Abierto" and tiene == "Abierto" else ATRAS if orden.index(c["estado"]) > orden.index(tiene) else DE_MAS if orden.index(c["estado"]) < orden.index(tiene) else CITA if i.get("cita") else ""
        if not dif: continue
        salida.append({"clave": i["clave"], "hoja": i["hoja"], "fila": i["fila"], "nombre": (i["seccion"] or "Modelo") if i["modelo"] else i["nombre"], "espacio": i["espacio"] or "", "dif": dif, "suyo": c["estado"] if c else "", "suya": c["fila"] if c else None,
                       "tiene": tiene, "archivos": list(dict.fromkeys(a["nombre"] for a in i["hallados"]))[:6], "faltan": i.get("cita") or []})
    return salida
