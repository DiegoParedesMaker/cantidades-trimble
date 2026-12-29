"""Cuánto pesa cada entregable. Primero los modelos, después los planos generales, los de detalle y los documentos.
Dentro de cada tipo se respeta la columna ASIGNACIÓN del Excel del coordinador o, si no lo hay, la del maestro."""
import re
from collections import defaultdict

from openpyxl.styles import Font
from openpyxl.utils import get_column_letter as letra

BASE = {"modelo": 40, "general": 30, "detalle": 20, "documento": 10, "complementos": False, "predimensionar": False}
NOMBRES = (("modelo", "Modelos"), ("general", "Planos generales"), ("detalle", "Planos de detalle o complemento"), ("documento", "Documentos"))
DETALLE = (r"^(?:PLANOS? DE )?(?:UBICACION Y )?DETALLES?\b|Y DETALLE (?:DRENES|ANCLAJES)|^DESPIECE|^ISOMETRIC|^CORTE VERTICAL|RED VERTICAL|PREDIMENS|EMERGENCIA|^DISENO .*(?:ESCALAS|ESCALERAS|RAMPAS)|^SECCIONES|"
           r"NO ESTRUCTURALES|^DISENO (?:DE )?EQUIPOS|^CUADRO|TALLER|DESVIOS")
ROTULO = "PESOS DEL AVANCE"


def validar(p):
    """Los cuatro pesos en porcentaje; cualquier valor raro vuelve a la propuesta."""
    p = {**BASE, **(p or {})}
    v = {k: float(p[k]) if isinstance(p[k], (int, float)) and 0 <= p[k] <= 100 else 0.0 for k, _ in NOMBRES}
    return {**(v if sum(v.values()) > 0 else {k: float(BASE[k]) for k, _ in NOMBRES}), "complementos": bool(p["complementos"]), "predimensionar": bool(p["predimensionar"])}


def repartir(wb, items, app, pesos, norma, complementos):
    """Escribe ASIGNACIÓN: cada bloque suma 100 %. Un peso cambiado a mano se conserva en proporción."""
    base, puesto = app.setdefault("base", {}), app.get("puesto", {})
    for i in items:
        k, b = i["clave"], base.get(i["clave"], i["peso"])
        if puesto.get(k) and abs(i["peso"] - puesto[k]) > 1e-4: b *= i["peso"] / puesto[k]
        base[k] = b
        c, i["complemento"] = i.get("coord"), norma(i["nombre"]) in complementos
        i["ref"] = 0 if i.get("na") or i["complemento"] and not pesos["complementos"] and not c else c["peso"] if c and c["peso"] and k not in app.get("mano", {}) else b
        if puesto.get(k) and abs(i["peso"] - puesto[k]) > 1e-4: app.setdefault("mano", {})[k] = True; i["ref"] = 0 if i.get("na") else b
    grupos, bloques = defaultdict(list), defaultdict(list)
    for i in items:
        bloques[(i["hoja"], i["total"] or i["grupo"])].append(i)
        if i["clase"] == "plano": grupos[(i["hoja"], i["grupo"])].append(i)
    for i in items: i["nivel"] = i["clase"]
    for v in grupos.values():
        propios = [i["ref"] for i in v if i["ref"] and not i["complemento"]]
        media, distinto = sum(propios) / len(propios) if propios else 0, propios and max(propios) > 1.5 * min(propios)
        for i in v:                                                 # si el Excel ya distingue, manda su peso; si todos pesan igual, decide el nombre
            i["nivel"] = "detalle" if i["complemento"] or (i["ref"] < media if distinto else re.search(DETALLE, norma(i["nombre"]))) else "general"
    app["puesto"] = {}
    for v in bloques.values():
        suma = defaultdict(float)
        for i in v: suma[i["nivel"]] += i["ref"]
        total = sum(pesos[n] for n, s in suma.items() if s)
        for i in v:
            i["peso"] = round(pesos[i["nivel"]] / total * i["ref"] / suma[i["nivel"]], 6) if total and suma[i["nivel"]] else 0
            cel = wb[i["hoja"]].cell(i["fila"], i["cols"]["peso"])
            cel.value, cel.number_format = i["peso"], "0.0%"
            app["puesto"][i["clave"]] = i["peso"]


def columnas(ws, norma):
    """Columnas de AVANCE por tipo: modelos, planos y documentos."""
    t = {c: norma(ws.cell(2, c).value) for c in range(2, ws.max_column + 1)}
    return {"modelo": [c for c, v in t.items() if v.startswith("MODELA")], "plano": [c for c, v in t.items() if v.startswith("PLANIM")], "documento": [c for c, v in t.items() if v.startswith("DOCUM")],
            "gral": next((c for c, v in t.items() if "PROMEDIO" in v), None)}


def ponderar(celdas, cols, pesos):
    """Estado general de una disciplina. celdas: {columna: valor o None}."""
    suma = den = 0
    for tipo, w in (("modelo", pesos["modelo"]), ("plano", pesos["general"] + pesos["detalle"]), ("documento", pesos["documento"])):
        v = [celdas[c] for c in cols[tipo] if celdas.get(c) is not None]
        if v: suma += w * sum(v) / len(v); den += w
    return suma / den if den else None


def formulas(ws, pesos, norma):
    """Deja en AVANCE la tabla de pesos y el ESTADO GRAL calculado con ella."""
    cols, ini = columnas(ws, norma), next((r for r in range(3, ws.max_row + 1) if ws.cell(r, 1).value == ROTULO), ws.max_row + 2)
    ws.cell(ini, 1).value = ROTULO; ws.cell(ini, 1).font = Font(bold=True)
    for k, (clave, rot) in enumerate(NOMBRES, 1):
        ws.cell(ini + k, 1).value, ws.cell(ini + k, 2).value, ws.cell(ini + k, 2).number_format = rot, pesos[clave] / 100, "0%"
    w = lambda *ks: "+".join(f"$B${ini + k}" for k in ks)
    for r in range(3, ini):
        if not re.search(r"-\s*[A-Z]{3}\s*$", str(ws.cell(r, 1).value or "")): continue
        for c in cols["modelo"] + cols["plano"] + cols["documento"]:
            v = str(ws.cell(r, c).value or "")
            if "!" in v and "IFERROR" not in v: ws.cell(r, c).value = f'=IFERROR({v[1:]},"N/A")'
        arriba, abajo = [], []
        for tipo, p in (("modelo", w(1)), ("plano", w(2, 3)), ("documento", w(4))):
            if not cols[tipo]: continue
            celdas = ",".join(f"{letra(c)}{r}" for c in cols[tipo])
            arriba.append(f"({p})*IFERROR(AVERAGE({celdas}),0)"); abajo.append(f"({p})*(COUNT({celdas})>0)")
        ws.cell(r, cols["gral"]).value = f'=IFERROR(({"+".join(arriba)})/({"+".join(abajo)}),"N/A")'
