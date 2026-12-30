"""Escribe las matrices de especificaciones por espacio (arquitectura y técnica) con advertencias. Si llega el Excel base de la empresa conserva su encabezado."""
import io
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L, column_index_from_string as N
from openpyxl.worksheet.datavalidation import DataValidation
import espacios as E

ARQ, TEC = "MatrizEspecificacionesT01", "MatrizTécnicaT01"
CINCO = ["MATERIAL O REFERENCIA", "MODULACION", "ACABADO", "ANOTACIONES", "PLANO"]
# grupo: (columna inicial, título, campos)
GRUPOS = {"piso": ("E", "Suelos y acabados de pisos", 5), "muro": ("J", "Mamposterías", 5), "enchape": ("O", "Enchapes y recubrimientos", 5), "zocalo": ("T", "Zócalos o Guardaescobas", 2), "cielo": ("V", "Acabados en cielos", 5),
 "sanitarios": ("AA", "Aparatos Sanitarios", 2), "electricos": ("AC", "Aparatos Eléctricos", 2), "madera": ("AE", "Carpintería Madera", 2), "metalica": ("AG", "Carpintería Metálica", 2), "pasamanos": ("AI", "Pasamanos", 2), "especial": ("AK", "Carpintería especial", 2),
 "fachada": ("AM", "Fachadas especiales", 2), "luz_int": ("AO", "Iluminación Interior", 2), "luz_ext": ("AQ", "Iluminación Exterior", 2), "cubierta": ("AS", "Cubiertas especiales", 2), "mueble": ("AU", "Amoblamiento", 2)}
CAMPOS = {5: ["material", "modulacion", "acabado", "nota", "plano"], 2: ["nota", "plano"]}
FALTA_COL, ADV_COL = "AX", "AY"
TITULO = {k: v[1] for k, v in GRUPOS.items()} | {"puertas": "Puertas"}

FUENTE, AZUL = "Arial Narrow", "1F3864"
COLOR = {"P": None, "PM": "E2EFDA", "M": "DDEBF7", "C": "F8CBAD", "F": "FFF2CC"}      # estado del dato
ESTADO = [("P", "Sale de un plano o cuadro del proyecto."), ("PM", "Plano y modelo dicen lo mismo."), ("M", "Solo está en el modelo: confirmarlo en plano."), ("C", "Las fuentes se contradicen: ver ADVERTENCIAS antes de comprar."), ("F", "Falta definirlo. Lo escribe el diseñador.")]
lado = Side(style="thin", color="BFBFBF"); BORDE = Border(left=lado, right=lado, top=lado, bottom=lado)
relleno = lambda c: PatternFill("solid", fgColor=c)
def seguro(v):      # un texto leído de un plano nunca debe entrar como fórmula
    if not isinstance(v, str): return v
    v = "".join(c for c in v if c >= " " or c == "\n").strip()
    return "'" + v if v[:1] in "=+@" else v
def pon(ws, ref, v, color=None, negrita=False, centro=False, letra=None, tam=10):
    c = ws[ref]; c.value = v if isinstance(v, str) and v.startswith("=") and letra == "formula" else seguro(v)
    c.font = Font(name=FUENTE, size=tam, bold=negrita, color=letra if letra and letra != "formula" else "000000"); c.border = BORDE
    c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center" if centro else "left")
    if color: c.fill = relleno(color)
    return c

def titulo(ws, ref, v, tam=14):
    c = pon(ws, ref, v, negrita=tam > 10, tam=tam); c.border = Border(); c.alignment = Alignment(wrap_text=False, vertical="center")

def encabezado(ws, grupos, rotulo):      # sin Excel base
    titulo(ws, "A1", rotulo)
    ws.merge_cells("A3:C3"); pon(ws, "A3", "Clasificación de espacios", AZUL, True, True, "FFFFFF")
    for ref, v in zip("ABCD", ["PISO", "ESPACIO", "NOMBRE", "Área (m2)"]): pon(ws, ref + "7", v, AZUL, True, True, "FFFFFF")
    for col, nombre, campos in grupos:
        i = N(col); ws.merge_cells(start_row=3, end_row=3, start_column=i, end_column=i + len(campos) - 1)
        pon(ws, f"{col}3", nombre, AZUL, True, True, "FFFFFF", 12)
        for j, c in enumerate(campos): pon(ws, f"{L(i + j)}7", c, AZUL, True, True, "FFFFFF")

def vaciar(ws, desde=9):
    for m in [m for m in ws.merged_cells.ranges if m.min_row >= desde]: ws.unmerge_cells(str(m))
    ws.delete_rows(desde, ws.max_row)

def tabla(ws, fila, cab, filas, anchos, color=None):
    for j, c in enumerate(cab): pon(ws, f"{L(j + 1)}{fila}", c, AZUL, True, True, "FFFFFF")
    for i, f in enumerate(filas, fila + 1):
        for j, v in enumerate(f): pon(ws, f"{L(j + 1)}{i}", v, color(f) if color and j == 0 else None)
    for j, a in enumerate(anchos): ws.column_dimensions[L(j + 1)].width = a
    ws.freeze_panes = f"A{fila + 1}"
    if filas: ws.auto_filter.ref = f"A{fila}:{L(len(cab))}{fila + len(filas)}"

def faltan(e):
    """Qué se espera en este tipo de espacio y nadie ha definido."""
    a = e.get("arq", {})
    hay = lambda g: (g in a and a[g].get("estado") != "F") or (g == "puertas" and ({"madera", "metalica", "especial"} & {k for k in a if a[k].get("estado") != "F"}))
    if e.get("sin_puerta"): hay = (lambda h: lambda g: g == "puertas" or h(g))(hay)
    return [g for g in [*GRUPOS, "puertas"] if g in E.espera(e["tipo"]) and not hay(g)]

PESO = {"Alta": 0, "Media": 1, "Baja": 2}
def libro(proyecto, lista, advertencias, operador="Otro", base=None, avisos=()):
    """lista: [{piso, cod, nombre, area, tipo, arq: {grupo: {material, modulacion, acabado, nota, plano, estado}}, tec: {disc: (nota, plano)}, nuevo}]
    advertencias: [{prioridad, clase, piso, espacio, tema, que, fuentes, accion, responde}]"""
    wb = load_workbook(io.BytesIO(base)) if base else Workbook()
    if base and not {ARQ, TEC} <= set(wb.sheetnames): raise ValueError("El Excel base no trae las hojas de especificaciones esperadas")
    if not base: wb.active.title = ARQ; wb.create_sheet(TEC)
    arq, tec = wb[ARQ], wb[TEC]
    adv = sorted(advertencias, key=lambda a: PESO[a["prioridad"]])
    for i, a in enumerate(adv, 1): a["id"] = f"A{i:02d}"
    if base: vaciar(arq); vaciar(tec)
    else:
        encabezado(arq, [(c, t, CINCO if n == 5 else CINCO[3:]) for c, t, n in GRUPOS.values()], f"ESPECIFICACIONES DE ARQUITECTURA POR ESPACIO · {proyecto}")
        encabezado(tec, [(L(5 + 3 * i), t, ["NORMA", "ANOTACIONES", "PLANO"]) for i, (_, t) in enumerate(E.DISC)], f"REQUERIMIENTOS TÉCNICOS POR ESPACIO · {proyecto}")
        for n, (c, _, k) in GRUPOS.items():
            for j in range(k): arq.column_dimensions[L(N(c) + j)].width = [30, 18, 20, 34, 24][j] if k == 5 else [34, 24][j]
    for ws in (arq, tec):
        ws.freeze_panes = "D8"; ws.row_dimensions[7].height = 30
        for c in list(ws.column_dimensions): ws.column_dimensions[c].width = min(ws.column_dimensions[c].width, 40)
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 12, 12, 34
    pon(arq, FALTA_COL + "7", "FALTA DEFINIR", AZUL, True, True, "FFFFFF"); pon(arq, ADV_COL + "7", "ADVERTENCIAS", AZUL, True, True, "FFFFFF")
    arq.column_dimensions["AW"].width, arq.column_dimensions[FALTA_COL].width, arq.column_dimensions[ADV_COL].width = 3, 34, 24
    for i in range(len(E.DISC)):
        for j, a in enumerate((18, 52, 26)): tec.column_dimensions[L(5 + 3 * i + j)].width = a
    pon(tec, "AD7", "TIPO DE ESPACIO", AZUL, True, True, "FFFFFF"); pon(tec, "AE7", "REVISIÓN DEL DISEÑADOR", AZUL, True, True, "FFFFFF"); pon(tec, "AF7", "OBSERVACIÓN DEL DISEÑADOR", AZUL, True, True, "FFFFFF")
    for c, a in (("AC", 3), ("AD", 24), ("AE", 20), ("AF", 40)): tec.column_dimensions[c].width = a

    f, antes, vacias = 8, None, []
    for e in lista:
        f += 1
        if antes and e["piso"] != antes: arq.row_dimensions[f].height = tec.row_dimensions[f].height = 6; f += 1      # separador entre pisos, como en la matriz original
        antes = e["piso"]; e["fila"] = f
        for ws in (arq, tec):
            for ref, v in zip("ABCD", (e["piso"], e.get("cod", ""), e["nombre"], e.get("area"))): pon(ws, f"{ref}{f}", v, "FCE4D6" if e.get("nuevo") and ref != "D" else None, ref == "A", ref == "A")
            ws[f"D{f}"].number_format = "#,##0.0"; ws.row_dimensions[f].height = 66
        for g, (col, _, n) in GRUPOS.items():
            d = e.get("arq", {}).get(g, {})
            for j, k in enumerate(CAMPOS[n]):
                pon(arq, f"{L(N(col) + j)}{f}", d.get(k), COLOR.get(d.get("estado", "P")) if d.get(k) else None)
        falta = faltan(e); e["falta"] = falta
        for g in falta:
            if g in GRUPOS: arq[f"{GRUPOS[g][0]}{f}"].fill = relleno(COLOR["F"])
        pon(arq, f"{FALTA_COL}{f}", ", ".join(TITULO[g] for g in falta) or None)
        mias = [a["id"] for a in adv if (e["piso"], e["nombre"]) in a.get("aplica", ())]
        pon(arq, f"{ADV_COL}{f}", ", ".join(mias) or None, letra="C00000", negrita=True)
        req = E.tecnica(e["tipo"], operador)
        for i, (d, _) in enumerate(E.DISC):
            r, (nota, plano) = req.get(d, []), e.get("tec", {}).get(d, ("", ""))
            texto = "\n".join(("Mínimo: " if c == "N" else "Recomendado: ") + t for c, t, _ in r)
            if nota: texto += ("\n" if texto else "") + "Proyecto: " + nota
            c = 5 + 3 * i
            pon(tec, f"{L(c)}{f}", "\n".join(dict.fromkeys(n for _, _, n in r)) or None); pon(tec, f"{L(c + 1)}{f}", texto or None, "DDEBF7" if nota else None); pon(tec, f"{L(c + 2)}{f}", plano or None)
        renglones = max([1] + [sum(-(-len(x) // 50) for x in str(tec[f"{L(6 + 3 * i)}{f}"].value or "").split("\n")) for i in range(len(E.DISC))])
        tec.row_dimensions[f].height = min(400, max(30, 13.5 * renglones))
        largo = max([1] + [-(-len(str(arq.cell(f, c).value or "")) // max(8, int((arq.column_dimensions[L(c)].width or 10) * 1.05))) for c in range(3, N(ADV_COL) + 1)])
        arq.row_dimensions[f].height = min(400, max(30, 13.5 * largo))
        pon(tec, f"AD{f}", E.NOMBRE[e["tipo"]], COLOR["F"] if e["tipo"] == "otro" else None); pon(tec, f"AE{f}", "Pendiente", centro=True); pon(tec, f"AF{f}", None)
    if f > 8:
        arq.auto_filter.ref = f"A7:{ADV_COL}{f}"; tec.auto_filter.ref = f"A7:AF{f}"
        dv = DataValidation(type="list", formula1='"Pendiente,Conforme,No aplica,Ajustar"'); tec.add_data_validation(dv); dv.add(f"AE9:AE{f}")
        tec.conditional_formatting.add(f"AE9:AE{f}", FormulaRule(formula=['$AE9="Conforme"'], fill=relleno("C6E0B4"))); tec.conditional_formatting.add(f"AE9:AE{f}", FormulaRule(formula=['$AE9="Ajustar"'], fill=relleno("F8CBAD")))

    ws = wb.create_sheet("ADVERTENCIAS", 0)
    titulo(ws, "A1", f"ADVERTENCIAS · {proyecto}")
    tabla(ws, 3, ["N°", "PRIORIDAD", "CLASE", "PISO", "ESPACIO", "TEMA", "QUÉ SE ENCONTRÓ", "FUENTES", "QUÉ HACER", "RESPONDE", "ESTADO", "RESPUESTA"],
          [[a["id"], a["prioridad"], a["clase"], a["piso"], a["espacio"], a["tema"], a["que"], a["fuentes"], a["accion"], a["responde"], "Abierta", None] for a in adv], [6, 11, 16, 16, 28, 20, 62, 42, 46, 20, 12, 36],
          lambda x: {"Alta": "F8CBAD", "Media": "FFE699", "Baja": "E2EFDA"}[x[1]])
    if adv: dv = DataValidation(type="list", formula1='"Abierta,Respondida,Cerrada,No aplica"'); ws.add_data_validation(dv); dv.add(f"K4:K{3 + len(adv)}")

    ws = wb.create_sheet("RESUMEN PISOS")      # para compras: área por acabado de piso, con fórmula sobre la matriz
    titulo(ws, "A1", "Área por acabado de piso")
    titulo(ws, "A2", "Suma las áreas de la matriz. Sirve para ubicar materiales, no reemplaza las cantidades de obra: no incluye desperdicio, muros ni zócalos.", 10)
    mats = sorted({e["arq"]["piso"]["material"] for e in lista if e.get("arq", {}).get("piso", {}).get("material")})
    R = lambda c: f"'{ARQ}'!${c}$9:${c}${max(f, 9)}"
    tabla(ws, 4, ["ACABADO DE PISO", "ESPACIOS", "ÁREA (m2)"], [[m, None, None] for m in mats], [70, 14, 14])
    for i in range(5, 5 + len(mats)):      # SUMPRODUCT: SUMIF trata * y ? como comodines y falla con textos largos
        pon(ws, f"B{i}", f"=SUMPRODUCT(--({R('E')}=A{i}))", letra="formula"); pon(ws, f"C{i}", f"=SUMPRODUCT(--({R('E')}=A{i}),{R('D')})", letra="formula").number_format = "#,##0.0"
    n = 5 + len(mats)
    pon(ws, f"A{n}", "Total con acabado definido", negrita=True)
    for c in "BC": pon(ws, f"{c}{n}", f"=SUM({c}5:{c}{max(5, n - 1)})", negrita=True, letra="formula").number_format = "#,##0.0" if c == "C" else "0"

    ws = wb.create_sheet("NORMAS")
    titulo(ws, "A1", "Normas citadas y cómo se verificaron")
    tabla(ws, 3, ["SIGLA", "NORMA", "QUÉ SE TOMÓ", "CÓMO SE VERIFICÓ"], [[k, *v] for k, v in E.NORMAS.items()], [14, 60, 80, 60])

    ws = wb.create_sheet("LÉEME", 0); ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 34, 110
    titulo(ws, "A1", f"Especificaciones por espacio · {proyecto}")
    r = 3
    for a, b, color in [("Qué es", "Una fila por espacio con sus acabados (arquitectura) y lo que puede requerir por norma (técnica). Es un prediligenciamiento para revisión profesional, no una especificación aprobada.", None),
        *[(f"Color del dato: {'sin color' if not COLOR[k] else 'este'}", t, COLOR[k]) for k, t in ESTADO], ("Espacio en naranja", "No estaba en la matriz original o no aparece en el plano vigente.", "FCE4D6"),
        ("Matriz técnica", "«Mínimo» viene de una norma citada. «Recomendado» es práctica de diseño. «Proyecto» es lo que dicen los planos o memorias. El diseñador llena REVISIÓN y OBSERVACIÓN.", None),
        ("Operador de red usado", operador + ". Cambia lo que se pide en subestación y celdas.", None), ("Cómo trabajar", "Resuelve primero las ADVERTENCIAS de prioridad alta. Después completa lo amarillo y filtra por la columna FALTA DEFINIR.", None), *[("Límite", t, None) for t in avisos]]:
        pon(ws, f"A{r}", a, color, True); pon(ws, f"B{r}", b); ws.row_dimensions[r].height = 15 * (1 + len(b) // 105); r += 1
    r += 1
    for a, b in [("Espacios", f"=COUNTA('{ARQ}'!C9:C{max(f, 9)})"), ("Espacios con algo por definir", f"=COUNTA('{ARQ}'!{FALTA_COL}9:{FALTA_COL}{max(f, 9)})"), ("Advertencias abiertas", f'=COUNTIF(ADVERTENCIAS!K4:K{max(4, 3 + len(adv))},"Abierta")'), ("De prioridad alta", f'=COUNTIFS(ADVERTENCIAS!K4:K{max(4, 3 + len(adv))},"Abierta",ADVERTENCIAS!B4:B{max(4, 3 + len(adv))},"Alta")'), ("Espacios revisados por el diseñador", f"=COUNTIF('{TEC}'!AE9:AE{max(f, 9)},\"Conforme\")+COUNTIF('{TEC}'!AE9:AE{max(f, 9)},\"No aplica\")")]:
        pon(ws, f"A{r}", a, negrita=True); pon(ws, f"B{r}", b, letra="formula"); r += 1
    wb.active = 0
    for x in wb: x.sheet_view.tabSelected = x.title == "LÉEME"
    s = io.BytesIO(); wb.save(s); return s.getvalue()
