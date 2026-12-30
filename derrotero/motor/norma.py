"""Chequeo normativo del proyecto básico. Primero la NSR-10 (títulos J y K con los Decretos 092 de 2011 y 340 de 2012) y las actas de la Comisión Asesora; después NFPA como complemento.
Solo guarda numerales, cifras y reglas con palabras propias. Es una alerta temprana: la decisión es del diseñador y de quien revisa la licencia."""
import math

GRUPOS = {"R-1": "Casa de una o dos familias", "R-2": "Edificio de apartamentos", "R-3": "Hotel o alojamiento turístico", "C-1": "Oficinas y servicios", "C-2": "Comercio de bienes", "F-1": "Industria de riesgo moderado", "F-2": "Industria de riesgo bajo",
 "A-1": "Bodega de riesgo moderado", "A-2": "Bodega de riesgo bajo", "I-2": "Salud", "I-3": "Educación", "L-2": "Reunión cultural", "L-3": "Reunión social, restaurante o salón comunal"}
def grupo(tipo, sub=""):
    if tipo == "C": return "C-1" if "Oficina" in (sub or "") else "R-3" if "Hotel" in (sub or "") else "I-2" if "Salud" in (sub or "") else "C-2"
    return {"V": "R-2", "K": "R-1", "I": "F-1" if "lanta" in (sub or "") else "A-1"}.get(tipo, "")

# Lo que se pregunta. (código, pregunta, unidad u opciones)
DATOS = [("grupo", "Grupo de ocupación según la NSR-10", list(GRUPOS)), ("rociadores", "¿Todo el edificio lleva rociadores automáticos?", ["Sí", "No"]), ("protegidas", "¿Las escaleras son protegidas (muros y puertas cortafuego)?", ["Sí", "No"]),
 ("altura", "Altura del último piso habitable o cubierta usada, desde la calle", "m"), ("area_piso", "Área del piso más grande", "m2"), ("salidas", "Escaleras de evacuación en ese piso", ""), ("separacion", "Distancia entre las dos escaleras más alejadas", "m"), ("diagonal", "Diagonal mayor del piso", "m"),
 ("recorrido", "Recorrido desde el punto más lejano hasta la escalera más cercana", "m"), ("muerto", "Corredor sin salida más largo", "m"), ("huella", "Huella menor", "m"), ("contrahuella", "Contrahuella mayor", "m"), ("ancho", "Ancho libre de escalera", "m"), ("tramo", "Altura mayor entre descansos", "m"), ("puerta", "Ancho libre de la puerta de salida", "m"), ("corredor", "Ancho libre del corredor de evacuación", "m")]

# m² por persona (K.3.3-1); mm por persona en corredor o puerta y en escalera (K.3.3-2)
CARGA = {"A": 28, "C-1": 10, "C-2": 2, "F": 9, "I-2": 9, "I-3": 1.8, "L-2": .7, "L-3": 1.4, "R": 18}
MM = {"A": (5, 8), "C": (5, 10), "F": (6, 10), "I": (13, 15), "L": (5, 10), "R": (5, 10)}
# recorrido máximo sin y con rociadores (K.3.6-1)
TRAMO = {"A-1": (60, 75), "A-2": (90, 120), "C-1": (60, 90), "C-2": (60, 75), "F-1": (60, 75), "F-2": (90, 120), "I": (45, 60), "L": (60, 75), "R": (60, 75)}
# NFPA 101 (2024): capítulo, recorrido, corredor sin salida, recorrido común; cada uno sin y con rociadores
NFPA = {"R-2": ("30.2", (30, 61), (10.7, 15), (10.7, 15)), "R-3": ("28.2", (30, 61), (10.7, 15), (10.7, 15)), "C-1": ("38.2", (61, 91), (6.1, 15), (23, 30)), "C-2": ("36.2", None, (6.1, 15), (23, 30)), "F": ("40.2", (61, 76), (15, 15), (15, 30)), "A-1": ("42.2", (61, 122), (15, 30), (15, 30)), "L": ("12.2", (61, 76), None, None)}
# categoría de riesgo (J.3.3-1): [(área mínima, pisos 1 a 7 o más)]
CAT = {"C-1": [(1500, "3322211"), (0, "3332221")], "C-2": [(500, "2111111"), (0, "2221111")], "I-2": [(1000, "3221111"), (500, "3322111"), (0, "3332221")], "I-3": [(1000, "2211111"), (0, "3322111")], "L": [(1000, "2111111"), (0, "2211111")], "R-3": [(5000, "3211111"), (0, "3222111")]}
ROMANO = {1: "I", 2: "II", 3: "III"}
de = lambda t, g: t.get(g, t.get(g[0]))
f = lambda x, n=1: (f"{x:.{n}f}".rstrip("0").rstrip(".") if n else f"{x:.0f}").replace(".", ",")

def evaluar(d):
    """d: respuestas de DATOS más pisos, sotanos, unidades y area_total. Devuelve [{tema, fase, exige, tiene, estado, estrategia, nsr, actas, nfpa}]."""
    d = {k: v for k, v in d.items() if v not in (None, "")}; g = d.get("grupo"); out = []
    if g not in GRUPOS: return out
    v = lambda k: float(d[k]) if k in d else None
    P, S, U, H, A, N = int(v("pisos") or 1), int(v("sotanos") or 0), int(v("unidades") or 0), v("altura"), v("area_piso"), v("salidas"); At = v("area_total") or (A or 0) * P
    roc = d.get("rociadores") == "Sí"; sinroc = d.get("rociadores") == "No"; i = 1 if roc else 0; prot = d.get("protegidas"); L = v("recorrido"); alto = H is not None and H > 28; nf = de(NFPA, g)
    def fila(tema, fase, exige, tiene, estado, nsr, estrategia="", actas="", nfpa=""): out.append(dict(tema=tema, fase=fase, exige=exige, tiene=tiene, estado=estado, estrategia=estrategia, nsr=nsr, actas=actas, nfpa=nfpa))
    def mide(tema, fase, k, ok, exige, nsr, estrategia, actas="", nfpa="", unidad=" m", n=2):
        x = v(k); fila(tema, fase, exige, f(x, n) + unidad if x is not None else "Sin dato", "Por verificar" if x is None else "Cumple" if ok(x) else "No cumple", nsr, "" if x is not None and ok(x) else estrategia, actas, nfpa)
    PD, DC, DE, DD = "Prediseño", "Diseño conceptual", "Diseño esquemático", "Diseño detallado"
    con = " con rociadores" if roc else " sin rociadores"

    # --- altura
    if H is not None:
        cerca = next((x for x in ((28, 15) if g == "R-2" else (28,)) if abs(H - x) <= .5), None)
        fila("Altura y gran altura", PD, "Más de 28 m sobre la calle es edificio de gran altura: dos escaleras protegidas, rociadores según el uso, red clase III y detección automática.", f"{f(H, 2)} m" + (f", a {f(abs(H - cerca), 2)} m del límite de {cerca} m" if cerca else ""), "Por verificar" if cerca else "Cumple" if not alto else "Exigencia",
             "K.3.1.3 (D. 340 de 2012)", "Medir desde el nivel real de la calle o del acceso de bomberos. Si el terreno baja, el edificio puede cambiar de categoría." if cerca else "Diseñar desde el inicio como gran altura." if alto else "", "Actas 108 y 126: la cubierta usada por personas cuenta como piso habitable" , "NFPA 101, 11.8: en gran altura pide rociadores en todo el edificio, red clase I y voz de emergencia.")
    else: fila("Altura y gran altura", PD, "Definir si algún piso habitable o cubierta usada queda a más de 28 m sobre la calle.", "Sin dato", "Por verificar", "K.3.1.3 (D. 340 de 2012)", "Escribir la altura.", "Actas 108 y 126", "NFPA 101, 11.8")

    # --- ocupación y número de salidas
    m2 = de(CARGA, g); q = math.ceil(A / m2) if A else None
    if q: fila("Carga de ocupación", PD, f"Un ocupante por cada {f(m2)} m2 de área neta. Se usa la mayor entre la calculada y la real.", f"{q} personas en {f(A, 0)} m2 del piso más grande", "Dato", "Tabla K.3.3-1", "Si el uso real supera ese número, manda el real.", "Acta 159", "NFPA 101, tabla 7.3.1.2: usa factores parecidos sobre área bruta.")
    else: fila("Carga de ocupación", PD, f"Un ocupante por cada {f(m2)} m2 de área neta.", "Sin dato", "Por verificar", "Tabla K.3.3-1", "Escribir el área del piso más grande.", "Acta 159")
    n = 1 if not q or q <= 100 else 2 if q <= 500 else 3 if q <= 1000 else 4; por = "según la tabla general"; pide = ""
    una = None      # si el grupo permite una sola salida
    if g == "R-2":
        if H is not None and H > 28: una, por = False, "por ser gran altura"; pide = "protegidas"
        elif H is not None and H > 15: una, por = (L <= 15 if L is not None else None) if (q or 0) <= 100 else False, "vivienda entre 15 y 28 m: una sola si es protegida, está a 15 m o menos de cada puerta y hay 100 personas o menos por piso"; pide = "protegidas"
        elif H is not None: una, por = (L <= TRAMO["R"][i] if L is not None else None) if (q or 0) * max(P - 1, 0) < 100 else False, "vivienda hasta 15 m: una sola sin proteger si los pisos altos suman menos de 100 personas y el recorrido total hasta la calle cabe en el límite"
        else: por = "depende de la altura"
    elif g == "R-1": una, por = H is not None and H < 9 and (not A or A <= 200), "casa de menos de 9 m y hasta 200 m2 por piso: una"
    elif g == "R-3": una, por = P < 4 and roc and (L or 99) <= 24 and prot == "Sí", "hotel: una solo con menos de 4 pisos, rociadores, escalera protegida y 24 m de recorrido"
    elif g == "C-1": una, por = (q or 999) <= 100 and (L or 99) <= 30, "oficinas: una hasta 100 personas y 30 m de recorrido total, incluida la escalera"
    elif g == "C-2": una, por = At and At < 270 and (q or 999) <= 100 and (L or 99) <= 15, "comercio: una solo si el área total que depende de ella es menor de 270 m2, con 15 m de recorrido y 100 personas o menos"
    elif g[0] == "F": una, por = (q or 999) <= 25 and (L or 99) <= 15, "industria: una hasta 25 personas y 15 m"
    elif g[0] == "A": una, por = (A or 9e9) <= 900 and (q or 999) <= 100 and (L or 99) <= (30 if roc else 15), "bodega: una hasta 900 m2, 100 personas y 15 m (30 m con rociadores)"
    elif g == "I-3": una, por = False, "educación: siempre dos o más"
    if una is False: n = max(n, 2)
    acta = {"R-2": "Actas 106, 115 y 203: una sola salida solo en casos contados; los rociadores no amplían los 15 m. Acta 120: las escaleras en tijera o contiguas no cuentan como dos", "C-2": "Acta 108", "I-3": "Acta 157", "R-3": "Acta 157: apartamento turístico es R-3"}.get(g, "Acta 106: casos de salida única")
    nfn = {"R-2": "NFPA 101, 30.2.4: dos salidas; una sola hasta 4 pisos y 4 apartamentos por piso, con rociadores y 10,7 m.", "R-3": "NFPA 101, 28.2.4: dos salidas; una sola hasta 4 pisos y 4 habitaciones por piso, con rociadores.", "R-1": "NFPA 101, 24.2.2: alcobas y estares con un segundo medio de escape, que puede ser una ventana de 0,53 m2 libres."}.get(g, f"NFPA 101, 7.4.1{f' y {nf[0]}.4' if nf else ''}: dos por piso como regla general; tres con más de 500 personas y cuatro con más de 1000.")
    fila("Número de escaleras o salidas", DC, f"{n}{' o más' if una is None and g == 'R-2' else ''} por piso; {por}.", f"{f(N, 0)}" if N is not None else "Sin dato", "Por verificar" if N is None or not q and N < 2 or (una is None and g == "R-2" and N < 2) else "Cumple" if N >= n else "No cumple", "K.3.4 y requisitos del grupo en K.3.11 a K.3.18", "" if N and N >= max(n, 2) else "Agregar una escalera alejada de la primera, dividir el piso o bajar la carga de ocupación.", acta, nfn)
    if pide or g in ("R-3",) or (g != "R-1" and P > 1): fila("Escaleras protegidas", DC, "Escalera encerrada en muros resistentes al fuego, con puerta cortafuego que cierra sola, sin ductos ajenos adentro." if pide else "Si la escalera no es protegida, su longitud se suma al recorrido hasta la calle.", prot or "Sin dato", "Por verificar" if not prot else "Cumple" if prot == "Sí" or not pide else "No cumple", "K.3.8.3.1 y K.3.8.7 (D. 340 de 2012), tabla J.3.4-3", "" if prot == "Sí" else "Encerrar cada punto fijo con puerta cortafuego. Puertas de apartamentos que abren al mismo vestíbulo de la escalera no la hacen protegida.", "Acta 115", "NFPA 101, 7.1.3.2.1: 1 h hasta tres pisos y 2 h desde cuatro.")
    if g != "R-1":
        D, E_ = v("diagonal"), v("separacion"); m = D / (3 if roc else 2) if D else None
        if n > 1 or (N or 0) > 1: fila("Separación entre salidas", DC, f"Al menos {'un tercio' if roc else 'la mitad'} de la diagonal mayor{con}" + (f": {f(m)} m" if m else "") + ".", f(E_) + " m" if E_ else "Sin dato", "Por verificar" if not (m and E_) else "Cumple" if E_ >= m else "No cumple", "K.3.4.1.1", "" if m and E_ and E_ >= m else "Llevar los puntos fijos a extremos opuestos, o poner rociadores en todo el edificio para bajar a un tercio.", "Actas 126 y 163", "NFPA 101, 7.5.1.3: mismas fracciones, en línea recta entre bordes.")
        t = de(TRAMO, g)[i]; nt = nf and nf[1] and nf[1][i]
        r = "Por verificar" if L is None else "No cumple" if L > t else "Cumple"; compl = f"NFPA 101, {nf[0]}.6: {f(nt)} m{con}" + (" desde la puerta del apartamento o habitación" if g in ("R-2", "R-3") else "") + "." if nt else "NFPA 101, 7.6: medir por el eje del recorrido, a 0,30 m de las esquinas."
        if nt and L and L > nt and r == "Cumple": compl += " El recorrido actual lo supera: conviene acortarlo aunque la NSR-10 lo permita."
        fila("Recorrido hasta la salida", DC, f"Hasta {t} m{con}.", f(L) + " m" if L is not None else "Sin dato", r, "Tabla K.3.6-1", "" if r == "Cumple" else "Acercar o agregar escaleras; con rociadores el límite sube.", "", compl)
        lim = 15 if roc else 6; nd = nf and nf[2] and nf[2][i]
        mide("Corredor sin salida", DC, "muerto", lambda x: x <= lim, f"Hasta {lim} m{con}.", "K.3.5.1.4", "Mover la escalera hacia el extremo del corredor o conectar los dos lados.", "Acta 169: la excepción con rociadores aplica a todos los usos", f"NFPA 101, {nf[0]}.5: {f(nd)} m." if nd else "", n=1)
    # --- escaleras
    casa = g == "R-1"
    mide("Huella", DE, "huella", lambda x: x >= .28, "Mínimo 0,28 m, sin contar proyecciones.", "K.3.8.3.4", "Alargar el tramo: cada peldaño necesita 0,28 m. Revisar si el foso de la escalera lo permite antes de fijar la estructura.", "", "NFPA 101, 7.2.2.2.1.1: 0,28 m.", n=3)
    mide("Contrahuella", DE, "contrahuella", lambda x: .1 <= x <= .1805, "Entre 0,10 y 0,18 m, con diferencia menor de 2 cm entre peldaños.", "K.3.8.3.4", "Agregar un peldaño o ajustar la altura de entrepiso. Revisar el primer peldaño con el acabado de piso.", "", "NFPA 101, 7.2.2.2.1.1: entre 0,10 y 0,18 m.", n=3)
    c, h = v("contrahuella"), v("huella")
    if c and h: x = round(2 * c + h, 3); fila("Relación huella y contrahuella", DE, "Dos contrahuellas más una huella, entre 0,60 y 0,64 m.", f"{f(x, 3)} m", "Cumple" if .6 <= x <= .64 else "No cumple", "K.3.8.3.4 (D. 340 de 2012)", "" if .6 <= x <= .64 else "Con contrahuella de 0,17 a 0,18 m sirve una huella de 0,28 m.", "", "NFPA 101 no fija esta suma.")
    mm = de(MM, g); k = .5 if roc else 1; pub = (q or 99) > 50 or g[0] in "ICL"; w = max(.9 if casa or not pub else 1.2, (q or 0) / max(n, 1) * mm[1] * k / 1000)
    mide("Ancho de escalera", DE, "ancho", lambda x: x >= w - .001, f"Mínimo {f(w, 2)} m libres" + ("; 0,75 m en la escalera interior de una vivienda." if g[0] == "R" else "."), "K.3.8.3.3 (D. 340 de 2012) y tabla K.3.3-2", "Ensanchar los tramos o agregar una escalera. Los descansos no pueden ser más angostos que el tramo.", "Acta 111: prever espacio de refugio para movilidad reducida", "NFPA 101, 7.2.2.2.1.2: 0,915 m hasta 50 personas, 1,12 m desde 50.")
    mide("Altura entre descansos", DE, "tramo", lambda x: x <= 3.6, "Hasta 3,60 m sin descanso.", "K.3.8.3.8 (D. 340 de 2012)", "Poner un descanso intermedio.", "", "NFPA 101, 7.2.2.2.1.1: 3,66 m.")
    fila("Baranda, pasamanos y altura libre", DD, "Pasamanos entre 0,85 y 0,95 m; altura libre de 2,05 m sobre los peldaños; piso antideslizante.", "Sin dato", "Por verificar", "K.3.8.3.9 a K.3.8.3.11 (D. 340 de 2012)", "Acotar en el detalle de escalera.", "", "NFPA 101, 7.2.2.4: baranda de 1,065 m y vacíos que no dejen pasar una esfera de 10 cm.")
    if not casa:
        pw = max(.8, (q or 0) / max(n, 1) * mm[0] * k / 1000); cw = max(.9, (q or 0) / max(n, 1) * mm[0] * k / 1000)
        mide("Puertas de salida", DE, "puerta", lambda x: x >= pw - .001, f"Mínimo {f(pw, 2)} m libres" + (", abriendo hacia la salida por pasar de 50 personas." if (q or 0) > 50 else "."), "K.3.8.2", "Cambiar la hoja. La puerta abierta no debe tapar más de la mitad del paso.", "Acta 187", "NFPA 101, 7.2.1.2: 0,81 m libres.")
        mide("Ancho de corredor", DE, "corredor", lambda x: x >= cw - .001, f"Mínimo {f(cw, 2)} m libres.", "K.3.3.4 y tabla K.3.3-2", "Ensanchar o sacar gabinetes y medidores del ancho libre.", "", "")
        fila("Rampas de evacuación", DE, "Pendiente hasta 8 %, ancho desde 1,10 m y descansos.", "Sin dato", "Por verificar", "K.3.8.6", "Si no hay rampas, marcar que no aplica.", "Acta 108: se aceptó hasta 12 % según la NTC 4143", "NFPA 101, 7.2.5: 1,12 m de ancho, 1:12 y 0,76 m de desnivel por tramo.")
        fila("Salida a la calle", DC, "Cada escalera descarga a la calle o a un espacio seguro." + (" Por lobby, hasta 6 m y con acabados clase 1." if g == "R-2" else ""), "Sin dato", "Por verificar", "K.3.5.2", "Revisar en planta baja que el camino no pase por parqueaderos, cuartos técnicos ni locales.", "", "NFPA 101, 7.7: hasta la mitad de las salidas puede pasar por el interior.")

    # --- protección contra incendio
    c1000 = At > 1000; gal = {"R-1": False, "R-2": False, "R-3": P > 3, "C-1": P > 6 or (H or 0) > 18 or alto, "C-2": P > 3 or (H or 0) > 9 or At > 1100 or alto, "F-1": P > 3 or (H or 0) > 9 or c1000 or alto, "F-2": At > 2200 or alto, "A-1": P > 3 or (H or 0) > 9 or c1000 or alto, "A-2": alto, "I-2": At >= 2000 or alto, "I-3": At >= 2000 or P > 4 or (H or 0) > 12 or alto, "L-2": (q or 0) > 300 or alto, "L-3": True}[g]
    fila("Rociadores automáticos", PD, "Obligatorios por área, altura, pisos o uso." if gal else "La NSR-10 no los exige con estos datos." + (" La vivienda multifamiliar está exenta." if g == "R-2" else ""), d.get("rociadores", "Sin dato"), "No cumple" if gal and sinroc else "Cumple" if gal and roc or not gal else "Por verificar", "J.4.3 (D. 092 de 2011 y 340 de 2012)", "Prever red, tanque y cuarto de bombas desde el prediseño." if gal and not roc else "" if roc else "Aun sin obligación, amplían recorridos y acercan escaleras. Compararlo con el costo de otra escalera.", "Actas 108 y 126" if g == "R-2" else "",
         {"R": "NFPA 101, 30.3.5 y 24.3.5: los pide en toda vivienda nueva." if g != "R-3" else "NFPA 101, 28.3.5: en todo hotel nuevo.", "C": "NFPA 101, 36.3.5: comercio de tres o más pisos o más de 1115 m2." if g == "C-2" else "NFPA 101, 38.3.5: no los pide por el uso; sí en gran altura.", "L": "NFPA 101, 12.3.5: restaurantes, bares y discotecas, y toda reunión de más de 300 personas."}.get(g[0], "NFPA 13 (2025), 4.4.1: un montante cubre hasta 4830 m2 por piso, o 3720 m2 en almacenamiento alto."))
    if S or g == "R-2": fila("Parqueadero bajo el edificio", PD, "Áreas de más de 1000 m2 se dividen con muros cortafuego o llevan rociadores y extintores. Un extintor de 5 kg por cada 10 vehículos.", f"{S} sótanos" if S else "Sin sótanos", "Por verificar" if S else "Dato", "J.2.5.1 y J.4.3", "Definir la división o los rociadores antes de fijar rampas y columnas." if S else "Aplica también si el parqueadero está en piso 1.", "Actas 108 y 126", "NFPA 101, 42.8.2: dos salidas, 15 m sin salida y 46 m de recorrido si es cerrado (61 m con rociadores).")
    red = {"A": True, "C": True, "F": True, "R-1": False, "R-2": True, "R-3": (H or 0) > 9 or S > 0, "I": P > 3 or (H or 0) > 9 or S > 0, "L": P > 4 or (H or 0) > 12 or S > 1}; red = red.get(g, red.get(g[0]))
    if red: fila("Red y gabinetes contra incendio", DC, "Tomas fijas para bomberos y mangueras en todos los pisos" + (" y en el parqueadero enterrado" if g[0] == "R" else "") + (". Clase III automática por gran altura." if alto else "."), "Sin dato", "Exigencia", "J.4.3", "Reservar ductos, gabinete junto a la escalera, tanque y cuarto de bombas." + (" Entre 15 y 28 m, la red manual necesita aval escrito de bomberos." if g == "R-2" and H and 15 < H <= 28 else ""), "Actas 115 y 130" if g == "R-2" else "", "NFPA 14 (2024), 9.5: toma en el descanso de cada escalera exigida, entre 0,90 y 1,50 m del piso; tomas adicionales si algún punto queda a más de 45 m (61 m con rociadores).")
    if red or gal: fila("Cuarto de bombas contra incendio", DC, "Bomba, tanque y alimentación propios de la red.", "Sin dato", "Exigencia", "J.4.3 y J.3.4", "Ubicarlo con salida directa al exterior o por corredor protegido.", "", "NFPA 20 (2025), 4.14: muros de 2 h, o 1 h si todo lleva rociadores; acceso protegido y sin usos ajenos.")
    alarma = {"R-1": "Detector en cada nivel, interconectados si la casa pasa de 100 m2.", "R-2": "Un detector con sirena en cada apartamento. Alarma manual si hay viviendas a más de cuatro pisos sobre la salida." + (" Detección automática en zonas comunes por tener más de 24 apartamentos o gran altura, con sensor cada 30 m de recorrido." if U > 24 or alto else ""), "R-3": "Alarma manual y detección automática.", "F": "Alarma manual con dos o más pisos o 500 personas.", "I-3": "Alarma manual, salvo menos de 50 personas.", "L": "Alarma con más de 50 personas.", "C": "Alarma manual con más de 500 personas, o más de 100 por encima o por debajo de la salida. Centro comercial cubierto de más de 5000 m2, con voz."}
    fila("Detección y alarma", DE, alarma.get(g, alarma.get(g[0], "Según el riesgo del contenido.")), "Sin dato", "Exigencia", "J.4.2 (D. 092 de 2011)", "Incluir la central en el lobby y la canalización en el diseño eléctrico.", "", "NFPA 72 (2025), 17.7.4 y 17.17.10: detectores de humo cada 9,1 m; estación manual a 1,5 m de cada salida y a 61 m de recorrido como máximo.")
    if g != "R-1":
        cat = 1 if P >= 7 else None
        if g == "R-2" and not cat: au = v("area_unidad") or (A * P / U * .75 if A and U else None); cat = None if au is None or P < 4 else (1 if P == 6 else 2) if au > 140 and P > 4 else 2 if au > 140 or P > 4 else 3
        elif not cat and de(CAT, g) and At: cat = int(next(s for a, s in de(CAT, g) if At > a or not a)[P - 1])
        tr = {1: "estructura 2 h, muros cortafuego 3 h y encierro de escaleras y ductos 2 h", 2: "estructura 1 h, muros cortafuego 2 h y encierro de escaleras y ductos 2 h", 3: "estructura, muros cortafuego y encierros 1 h"}
        fila("Resistencia al fuego", DE, f"Categoría de riesgo {ROMANO[cat]}: {tr[cat]}. Entre unidades, 1 h." if cat else "Definir la categoría de riesgo por uso, área y pisos.", "Sin dato", "Exigencia" if cat else "Por verificar", "Tablas J.3.3-1 y J.3.4-3", "Pasar estos tiempos al ingeniero estructural y a los detalles de muros y puertas.", "", "")
        if At > 1000 and g != "R-2": fila("División en áreas", DC, "Áreas de más de 1000 m2 se dividen con muros cortafuego o llevan rociadores y extintores.", f"{f(At, 0)} m2 en total", "Cumple" if roc else "Por verificar", "J.2.5.1", "" if roc else "Ubicar los muros cortafuego en la modulación.")
    fila("Ductos y buitrones", DE, "Cerrados con 1 h o más y nunca dentro de la escalera de evacuación.", "Sin dato", "Por verificar", "J.2.5.1.10", "Sellar pasos de placa y revisar el shut de basuras.")
    fila("Fachada y acceso de bomberos", DC, "Aberturas de 1,20 x 0,80 m cada 25 m o menos, con antepecho hasta 0,90 m, en los pisos bajo 28 m. Entre ventanas de pisos seguidos, 1 m de muro o alero de 0,60 m, salvo con rociadores (oficinas, comercio, industria y bodegas de más de tres pisos)." if g != "R-1" else "Frente accesible para bomberos.", "Sin dato", "Por verificar", "J.2.3.1 y J.2.4", "Revisar los alzados con la reja y el paisajismo puestos.", "Actas 187 y 194: patios interiores y ventanas" if g[0] == "R" else "")
    if g != "R-1": fila("Hidrante", PD, "Uno a 100 m o menos del acceso, sobre la vía pública.", "Sin dato", "Por verificar", "J.2.4.5", "Pedir al acueducto el plano de hidrantes con la factibilidad de servicios.", "Acta 127")
    fila("Iluminación de emergencia y señales", DE, "10 lux al piso y 100 lux en escalones, con 1,5 h de respaldo." if g != "R-1" else "Aplica en zonas comunes del conjunto.", "Sin dato", "Exigencia" if g != "R-1" else "Dato", "K.3.9 y K.3.10", "Pasarla al diseño eléctrico con los circuitos de emergencia." if g != "R-1" else "", "", "NFPA 101, 7.8 a 7.10: valores similares; señal visible a 30 m o menos en corredores." if g != "R-1" else "")
    return out

def advertencias(filas):
    """Lo que no cumple, uno por uno; lo que falta por revisar, en una sola advertencia."""
    adv = lambda p, c, t, q, x, a: dict(prioridad=p, clase=c, piso="Todos", espacio="Edificio", tema=t, que=q, fuentes=x, accion=a, responde="Arquitectura", aplica=set())
    out = [adv("Alta", "Riesgo normativo", x["tema"], f"Tiene {x['tiene']}. {x['exige']}", x["nsr"], x["estrategia"]) for x in filas if x["estado"] == "No cumple" or "del límite de" in x["tiene"]]
    v = [x["tema"].lower() for x in filas if x["estado"] == "Por verificar" and "del límite de" not in x["tiene"]]
    return out + ([adv("Media", "Riesgo normativo", "Por verificar en el proyecto básico", "Falta comprobar: " + ", ".join(v) + ".", "Hoja CHEQUEO NORMATIVO", "Completar los datos en el aplicativo o marcarlos en la hoja.")] if v else [])

LEIDO = [("NSR-10, títulos J y K", "Texto de 2010 con los cambios de los Decretos 092 de 2011 y 340 de 2012", "Leído. El Decreto 340 se leyó por reconocimiento de texto."), ("Actas de la Comisión Asesora", "106, 108, 111, 113, 115, 120, 126, 127, 130, 157, 159, 163, 169, 187, 194, 197 y 203", "Se descargaron 212 y se buscó en ellas lo que toca los títulos J y K. Solo la 108 se leyó completa. Sin leer: 081, 082, 089, 090 y 102 (escaneadas) y 181 (no abre)."),
 ("NFPA 101, edición 2024", "Capítulos 7, 11.8, 12, 24, 28, 30, 36, 38, 40 y 42", "Leídas en NFPA LiNK las secciones de evacuación, rociadores y alarma. No se leyó completa."), ("NFPA 13 y 20 (2025), 14 (2024) y 72 (2025)", "13: 4.4; 14: capítulo 9; 20: 4.14; 72: capítulo 17", "Leídas solo esas secciones en NFPA LiNK."), ("NFPA 24 y 25 y las demás de la colección", "Nada", "No se leyeron.")]
ALCANCE = "En Colombia manda la NSR-10. NFPA orienta donde la NSR-10 calla o como diseño alternativo, con memorial de responsabilidad (Ley 400 de 1997, artículos 10 y 11; actas 108, 171 y 197)."
