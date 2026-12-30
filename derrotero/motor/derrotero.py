"""Lee la plantilla del derrotero (Excel de la empresa), muestra la ruta con las respuestas y la deja diligenciada. La plantilla no viaja con el aplicativo."""
import datetime as dt, io, re
from openpyxl import load_workbook

HOJAS = {"Parámetros", "Disciplinas", "Niveles BIM", "Derrotero", "Hoja de ruta", "Motor"}
class Aviso(Exception): pass
def abrir(datos):
    try: wb = load_workbook(io.BytesIO(datos))
    except Exception: raise Aviso("Ese archivo no se pudo abrir como Excel .xlsx.")
    if HOJAS - set(wb.sheetnames): raise Aviso("Ese Excel no es una plantilla del derrotero de diseño: le faltan hojas.")
    return wb
def fecha(v): return v.strftime("%Y-%m-%d") if isinstance(v, (dt.date, dt.datetime)) else v

def letras(mo): return {r[1]: r[0] for r in mo.iter_rows(min_row=3, max_row=7, min_col=10, max_col=11, values_only=True) if r[1]}
def sugerida(celda, letra):      # «Sí», «No» o, en la plantilla genérica, las letras de los tipos donde se sugiere
    m = re.search(r'SEARCH\(LETRA,"(\w+)"', str(celda)); return "Sí" if (letra in m[1] if m else celda == "Sí") else "No"

def leer(datos, tipo=None):
    """Preguntas, disciplinas y grupos de la plantilla, tal como están escritos en ella."""
    wb = abrir(datos); ws = wb["Parámetros"]; sec, p = "", []; fijo = ws["F5"].value != "Lista desplegable"; tipo = ws["C5"].value if fijo or not tipo else tipo; letra = letras(wb["Motor"]).get(tipo)
    for f in ws.iter_rows(min_row=5, max_col=6, values_only=True):
        if f[0] and not f[1]: sec = f[0]; continue
        if not f[0] or f[0] == "TIPO" or str(f[2] or "").startswith("=") and f[0] != "CORTE": continue
        op = [x.strip() for x in str(f[5] or "").split(" / ")] if f[5] and "/" in str(f[5]) else []
        v = f[2]; clase = "fecha" if f[0] in ("INICIO", "CORTE") else "lista" if op else "numero" if isinstance(v, (int, float)) or re.match(r"SEM_|SOL_|FACMAN", f[0]) else "texto"
        if clase == "fecha": v = fecha(v) if not isinstance(v, str) else dt.date.today().isoformat()
        p.append(dict(cod=f[0], seccion=re.sub(r"^\d+\.\s*", "", sec), pregunta=f[1], valor=v, afecta=f[3], opciones=op, clase=clase, tipos=f[4]))
    di = [dict(cod=r[0], nombre=r[1], sugerido=sugerida(r[2], letra), responsable=r[4] or "") for r in wb["Disciplinas"].iter_rows(min_row=5, max_col=5, values_only=True) if r[0]]
    return dict(tipo=tipo, tipos=list(letras(wb["Motor"])), letras=letras(wb["Motor"]), fijo=fijo, parametros=[x for x in p if fijo or x["tipos"] == "Todos" or tipo in x["tipos"]], disciplinas=di)

# --- fórmulas de la plantilla: solo comparaciones y estas funciones. Nada más se evalúa.
FUN = {"IF": lambda c, a=True, b=False: a if c else b, "AND": lambda *v: all(v), "OR": lambda *v: any(v), "MAX": max, "MIN": min, "ROUND": lambda x, n=0: int(x + .5) if x >= 0 else -int(-x + .5), "ISNUMBER": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
       "ISBLANK": lambda x: x in (None, "", 0), "CHOOSE": lambda i, *v: v[int(i) - 1]}
PIEZA = re.compile(r'\s*("(?:[^"]|"")*"|\d+(?:\.\d+)?|<>|<=|>=|[-+*/(),=<>&]|[A-Za-z_$][\w$.]*)')
def evalua(f, valor):
    """Evalúa una fórmula sencilla de Excel. «valor» da el dato de cada nombre o celda."""
    f = f.lstrip("="); piezas, i = [], 0
    while i < len(f):
        m = PIEZA.match(f, i)
        if not m: raise Aviso(f"La plantilla trae una fórmula que no se puede leer: {f[:60]}")
        piezas.append(m[1]); i = m.end()
    pos = 0
    def mira(): return piezas[pos] if pos < len(piezas) else None
    def toma():
        nonlocal pos; pos += 1; return piezas[pos - 1]
    def atomo():
        t = toma()
        if t == "(": v = comp(); toma(); return v
        if t == "-": return -atomo()
        if t[0] == '"': return t[1:-1].replace('""', '"')
        if t[0].isdigit(): return float(t) if "." in t else int(t)
        if t in ("TRUE", "FALSE"): return t == "TRUE"
        if mira() == "(":
            if t not in FUN: raise Aviso(f"La plantilla usa la función {t}, que el aplicativo no conoce.")
            toma(); a = []
            while mira() != ")":
                a.append(comp())
                if mira() == ",": toma()
            toma(); return FUN[t](*a)
        return valor(t.replace("$", ""))
    def binario(sub, ops):
        def g():
            v = sub()
            while mira() in ops: o = toma(); v = ops[o](v, sub())
            return v
        return g
    num = lambda x: x if isinstance(x, (int, float)) else 0
    def orden(o): return lambda a, b: o(num(a), num(b)) if isinstance(a, (int, float, type(None))) and isinstance(b, (int, float)) else False
    prod = binario(atomo, {"*": lambda a, b: num(a) * num(b), "/": lambda a, b: num(a) / num(b)}); suma = binario(prod, {"+": lambda a, b: num(a) + num(b), "-": lambda a, b: num(a) - num(b)}); une = binario(suma, {"&": lambda a, b: f"{a}{b}"})
    igual = lambda a, b: (num(a) == num(b) if isinstance(b, (int, float)) and not isinstance(a, str) else str(a or "").lower() == str(b or "").lower())
    comp = binario(une, {"=": igual, "<>": lambda a, b: not igual(a, b), "<": orden(lambda a, b: a < b), ">": orden(lambda a, b: a > b), "<=": orden(lambda a, b: a <= b), ">=": orden(lambda a, b: a >= b)})
    return comp()

def pasa(d, n, fiestas):
    """Igual que DIA.LAB de Excel."""
    s = 1 if n >= 0 else -1; n = abs(n)
    while n: d += dt.timedelta(s); n -= d.weekday() < 5 and d not in fiestas
    return d

def vista(datos, resp, disc, grupos=None, pisos=None):
    """La ruta con estas respuestas, sin abrir Excel. Usa las mismas fórmulas de la plantilla."""
    wb = abrir(datos); mo, nb = wb["Motor"], wb["Niveles BIM"]; grupos, pisos = grupos or {}, pisos or {}; tipo = resp.get("TIPO") or wb["Parámetros"]["C5"].value
    letra = letras(mo).get(tipo)
    if not letra: raise Aviso("Escoge el tipo de proyecto.")
    calc = {r[0]: r[2] for r in wb["Parámetros"].iter_rows(min_row=5, max_col=3, values_only=True) if r[0] and str(r[2] or "").startswith("=") and r[0] != "CORTE"}
    base = {r[0]: r[2] for r in wb["Parámetros"].iter_rows(min_row=5, max_col=3, values_only=True) if r[0]}
    def P(n):
        if n == "LETRA": return letra
        if n == "Motor.M3": return letra
        c = n[2:]
        if n == "P_TIPO": return tipo
        if c in calc: return evalua(calc[c], P)
        v = resp.get(c, base.get(c)); return None if v in ("", None) else v
    apl = {r[0]: (disc.get(r[0]) or sugerida(r[2], letra)) == "Sí" for r in wb["Disciplinas"].iter_rows(min_row=5, max_col=3, values_only=True) if r[0]}
    regla = {}
    for f in range(3, 60):
        k, x = mo.cell(f, 1).value, mo.cell(f, 3).value
        if k: regla[f] = apl.get("GAS", False) if "MATCH(\"GAS\"" in x else bool(evalua(x, P))
    # pisos
    lista, usados = [], {}
    niv = P("P_SOTANOS") or 0, P("P_PISOS") or 0
    if isinstance(nb["A26"].value, int) and letra != "F":
        for f in range(26, 96):
            i = nb.cell(f, 1).value
            if i is None or i > sum(niv): break
            nom = f"Sótano {niv[0] - i + 1}" if i <= niv[0] else f"Piso {i - niv[0]}"; v = lambda t: i if re.fullmatch(r"A\d+", t) else nom if re.fullmatch(r"B\d+", t) else P(t)
            sug = evalua(nb.cell(f, 4).value, v); suyo = pisos.get(str(i), {}); g = suyo.get("grupo") or sug
            copia = nb.cell(f, 7).value; cp = re.search(r'="G1",(.*),COUNTIF', copia); rep = g == "G1" and usados.get("G1", 0) > 0 and bool(evalua(cp[1], P))
            m = suyo.get("modelar") or ("Copia del tipo" if rep else "Modelar"); usados[g] = usados.get(g, 0) + 1; lista.append(dict(n=i, piso=nom, grupo=g, sugerido=sug, modelar=m))
    G = {}
    for f in range(5, 12):
        g = nb.cell(f, 1).value; n = nb.cell(f, 2).value
        if str(n).startswith("="): n = re.findall(r'"([^"]+)"', n)[[r[0] for r in mo.iter_rows(min_row=3, max_row=7, min_col=10, max_col=10, values_only=True)].index(letra)]
        zo = nb.cell(f, 4).value.replace("MATCH(LETRA,Motor!$J$3:$J$7,0)", str("VKCIF".index(letra) + 1)); z = evalua(zo, P); por = sum(x["grupo"] == g and x["modelar"] == "Modelar" for x in lista) + z; si = grupos.get(g, nb.cell(f, 7).value) == "Sí"
        fila = {"F": por, "K": nb.cell(f, 11).value, "L": nb.cell(f, 12).value, "N": "Sí" if si and por > 0 else "No"}
        dias = evalua(nb.cell(f, 13).value, lambda t: fila[t[0]] if re.fullmatch(r"[FKLN]\d+", t) else P(t)); G[f] = dict(grupo=g, nombre=n, pisos=sum(x["grupo"] == g for x in lista), zonas=z, modelar=por, si=si, dias=dias if fila["N"] == "Sí" else 0)
    # actividades
    pasos, act, factor = {}, 0, P("P_FACTOR"); por_fase, por_disc = {}, {}
    for r in wb["Derrotero"].iter_rows(min_row=5, max_col=19, values_only=True):
        if not r[7] or r[1] is None: continue
        ok = apl.get(r[3], False) and ("SEARCH(LETRA" not in r[7] or letra in str(r[18])) and all(regla[int(x)] for x in re.findall(r"Motor!\$C\$(\d+)", r[7]))
        for c, x in re.findall(r"'Niveles BIM'!\$([A-Z]+)\$(\d+)=", r[7]): x = int(x); ok = ok and (G[x]["si"] and G[x]["modelar"] > 0 if x < 12 else nb[f"{c}{x}"].value == "Sí")
        if not ok: continue
        d = G[int(re.search(r"\$M\$(\d+)", r[15])[1])]["dias"] if isinstance(r[15], str) else max(1, FUN["ROUND"]((r[15] or 0) * factor))
        act += 1; pasos.setdefault((r[1], r[2]), []).append(d); por_fase[r[1]] = por_fase.get(r[1], 0) + 1; por_disc[r[3]] = por_disc.get(r[3], 0) + 1
    fiestas = {x.date() if isinstance(x, dt.datetime) else x for (x,) in mo.iter_rows(min_row=3, min_col=15, max_col=15, values_only=True) if x}
    try: ini = dt.date.fromisoformat(str(P("P_INICIO"))[:10])
    except ValueError: raise Aviso("Falta la fecha de inicio del diseño.")
    fases, fin = [], None
    for r in wb["Hoja de ruta"].iter_rows(min_row=5, max_col=3, values_only=True):
        if r[1] is None and r[0]:
            f = r[0]; nat = sum(max(v) for (a, _), v in pasos.items() if a == f); sem = P(f"P_SEM_{f}"); aj = sem * 5 / nat if isinstance(sem, (int, float)) and sem > 0 and nat else 1
            a = pasa(ini - dt.timedelta(1), 1, fiestas) if fin is None else pasa(fin, int(1 - 5 * (P(f"P_SOL_{f}") or 0)), fiestas) if 1 - 5 * (P(f"P_SOL_{f}") or 0) else fin
            fin = pasa(a, max(FUN["ROUND"](nat * aj), 1) - 1, fiestas); fases.append(dict(fase=f, nombre=r[2], actividades=por_fase.get(f, 0), dias=FUN["ROUND"](nat * aj), natural=nat, inicio=a.isoformat(), fin=fin.isoformat()))
    return dict(actividades=act, fases=fases, disciplinas=por_disc, grupos=list(G.values()), pisos=lista, factor=factor)

def diligenciar(datos, resp, disc, grupos=None, pisos=None, fuentes=None, responsables=None, chequeo=None):
    """La plantilla con las respuestas escritas. Las fórmulas quedan intactas y Excel las calcula al abrir."""
    wb = abrir(datos); ws = wb["Parámetros"]; fuentes = fuentes or {}
    for f in range(5, ws.max_row + 1):
        c = ws.cell(f, 1).value; x = ws.cell(f, 3)
        if c not in resp or (isinstance(x.value, str) and x.value.startswith("=") and c != "CORTE") or (c == "TIPO" and ws["F5"].value != "Lista desplegable"): continue
        v = resp[c]
        if c in ("INICIO", "CORTE"): v = dt.date.fromisoformat(v) if v else None
        elif isinstance(v, str) and v[:1] in "=+-@": v = " " + v
        x.value = v if v != "" else None
        if fuentes.get(c): ws.cell(f, 7).value = "Tomado de: " + fuentes[c]
    if fuentes: ws["G4"] = "De dónde sale la respuesta"; ws["G4"]._style = ws["F4"]._style; ws.column_dimensions["G"].width = 60
    ws = wb["Disciplinas"]
    for f in range(5, ws.max_row + 1):
        c = ws.cell(f, 1).value
        if c in disc and disc[c] != ws.cell(f, 3).value: ws.cell(f, 4).value = disc[c]
        if (responsables or {}).get(c): r = responsables[c]; ws.cell(f, 5).value = " " + r if r[:1] in "=+-@" else r
    ws = wb["Niveles BIM"]
    for f in range(5, 12):
        if ws.cell(f, 1).value in (grupos or {}): ws.cell(f, 7).value = grupos[ws.cell(f, 1).value]
    for k, v in (pisos or {}).items():
        if v.get("grupo"): ws.cell(25 + int(k), 5).value = v["grupo"]
        if v.get("modelar"): ws.cell(25 + int(k), 8).value = v["modelar"]
    if chequeo and chequeo[0]: import matrices; matrices.hoja_norma(wb, *chequeo)
    wb.calculation.fullCalcOnLoad = True
    s = io.BytesIO(); wb.save(s); return s.getvalue()
