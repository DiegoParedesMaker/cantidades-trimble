"""Despieces en recuadros: cada viga ("Es 1 Viga") o columna ("Son 4 Columnas") trae en su caja las barras,
el total de estribos ("SON 32", "L= 160 cm") y su figura. Incluye el cuadro de zapatas de los mismos juegos de planos."""
import re
from collections import Counter
from itertools import combinations

import dli
from lector import abrir
from vigas import DB, GANCHO_90, PT_M, _norma_dmo

SON = re.compile(r'(?:Es|Son)\s+(\d+)\s+(Viga|Columna)s?$')
BARRA = re.compile(r'(\d+)\s*#(\d+)\s*L\s*=\s*(\d*[.,]?\d+)\s*(?:\(?2[ªa°]?\s*d?a?\s*fila\)?)?$')
ZONA = re.compile(r'(\d+)\.?(T\d+)?\s*@\s*(\.\d+)$')
CANT_COL = re.compile(r'(\d+)\s*(Vueltas)?\s*\(L\s*=\s*(\d*\.?\d+)\)$')
ZAPATA = re.compile(r'#(\d+)\s+(\d{3})-(\.\d+)\s*c/c$')
DIM = re.compile(r'\d*\.?\d+$')
PLANTA = re.compile(r'(V[A-Z]?-\s?\d+)$')
RECUB_ZAP = .075


def es_cajas(T):
    # el plano indice trae una caja de ejemplo, sin totales de estribos
    return any(SON.match(t['texto']) for t in T) and any(re.fullmatch(r'SON \d+', t['texto']) or CANT_COL.match(t['texto']) for t in T)


def es_zapatas(T):
    return sum(bool(ZAPATA.match(t['texto'])) for t in T) > 1


def _f(s):
    return float(s.replace(',', '.'))


class _Eje:
    """Trazos a lo largo de las barras: horizontales en vigas, verticales en columnas (con x e y cambiados)."""
    def __init__(self, pag, girada=False):
        k = ('top', 'bottom', 'x0', 'x1') if girada else ('x0', 'x1', 'top', 'bottom')
        L = [tuple(l[i] for i in k) for l in pag.lines]
        self.largas = [l for l in L if l[3] - l[2] < .3 and l[1] - l[0] > 12]
        self.remates = [l for l in L if .05 < l[3] - l[2] < 4 and l[1] - l[0] < 4]      # arranque del doblez

    def barra(self, x, y, largo, escala):
        """Barra dibujada bajo el rotulo cuya longitud mejor cuadra -> (tramo recto en m, lados con doblez)"""
        cand = []
        for a, b, y0, _ in self.largas:
            if -1 < y0 - y < 9 and a - 5 <= x <= b + 5:
                lados = [next((1 if (r[2] + r[3]) / 2 > y0 else -1 for r in self.remates if (abs(r[1] - p) < .6 if i == 0 else abs(r[0] - p) < .6)
                               and min(abs(r[2] - y0), abs(r[3] - y0)) < .6), 0) for i, p in enumerate((a, b))]
                recto = (b - a) / PT_M * escala
                cand.append((abs(largo - recto - .25 * sum(map(abs, lados))), recto, lados))
        return min(cand)[1:] if cand and min(cand)[0] < .8 else None


def _caja(eje, t, arriba):
    """Limites del recuadro que rodea al rotulo: la pareja mas ajustada de horizontales iguales, una encima y otra debajo."""
    cand = [(q[2] - l[2], l) for l in eje.largas if l[0] < t['x'] < l[1] and 0 < t['y'] - l[2] < arriba
            for q in eje.largas if q[2] - t['y'] > 30 and abs(l[0] - q[0]) < 3 and abs(l[1] - q[1]) < 3]
    if cand:
        alto, (a, b, y, _) = min(cand)
        return [(a - 12, b + 12, y - 15, y + alto + 5)]
    # recuadro en L: el borde de arriba es más largo y las figuras de los estribos siguen por debajo, a la derecha
    cand = [(q[2] - l[2], l, q) for l in eje.largas if l[0] < t['x'] < l[1] and 0 < t['y'] - l[2] < arriba
            for q in eje.largas if q[2] - t['y'] > 30 and abs(l[0] - q[0]) < 7 and 40 < l[1] - q[1] < .1 * (l[1] - l[0])]
    if cand:
        alto, (a, b, y, _), q = min(cand)
        fin = min((l[2] for l in eje.largas if abs(l[0] - q[1]) < 12 and abs(l[1] - b) < 12 and 0 < l[2] - q[2] < 200), default=q[2] + 130)
        return [(a - 12, b + 12, y - 15, q[2] + 5), (q[1] - 5, b + 12, q[2] + 5, fin + 5)]


def _titulo(t, T):
    """Nombre y nivel, centrados sobre el rotulo de cantidad."""
    col = sorted((u for u in T if u['h'] and abs(u['x'] - t['x']) < 4 and 0 < t['y'] - u['y'] < 70), key=lambda u: -u['tam'])
    if not col or not re.match(r'[A-Z]+\s?-?\s?\d', col[0]['texto']):
        return None, ''
    nivel = next((u['texto'] for u in col[1:] if u['tam'] > t['tam']), '')
    return col[0]['texto'].replace('- ', '-'), nivel


def _figura(cant, largo, t, T, unidad):
    """Estribo o gancho segun lo que cuadra con la L y las medidas rotuladas junto a la figura."""
    cerca = [u for u in T if abs(u['x'] - t['x']) < 45 and -5 < u['y'] - t['y'] < 135]
    # "G=" con el valor en el mismo texto o en el renglon de abajo
    gs = []
    for u in cerca:
        if m := re.match(r'G=\s*(\d*\.?\d+)?$', u['texto']):
            v = m[1] or next((w['texto'] for w in cerca if DIM.match(w['texto']) and abs(w['x'] - u['x']) < 5 and 0 < w['y'] - u['y'] < 10), None)
            if v:
                gs.append((abs(u['x'] - t['x']) + abs(u['y'] - t['y']), float(v) * unidad))
    num = min(((u['y'] - t['y'], int(u['texto'][1:])) for u in cerca if re.fullmatch(r'#\d+', u['texto']) and abs(u['x'] - t['x']) < 16), default=None)
    if not gs or not num:
        return None
    g, dims = min(gs)[1], sorted({round(float(u['texto']) * unidad, 3) for u in cerca if DIM.match(u['texto'])})
    base = dict(cant=cant, num=num[1], sep=None, L=None, g=g, corte=largo)
    resto = largo - 2 * g
    if (a := next((d for d in dims if abs(d - resto) < .011), None)):
        return dict(base, tipo='G', a=a, b=None)
    abajo = [u for u in cerca if u['h'] and DIM.match(u['texto']) and abs(u['x'] - t['x']) < 6 and u['y'] - t['y'] > 60]
    for u in abajo:
        a = round(float(u['texto']) * unidad, 3)
        if (b := next((d for d in dims if abs(2 * (a + d) - resto) < .021), None)):
            return dict(base, tipo='E', a=a, b=b)


def _longitudinales(v, suyos, eje, escala, al, girada=False):
    h, n = v['hoja'], v['nombre']
    sin = []
    for t in suyos:
        if t['h'] == girada or not (m := BARRA.match(t['texto'])):
            continue
        b = dict(tipo='R', cant=int(m[1]), num=int(m[2]), sep=None, L=_f(m[3]), texto=t['texto'], corte=_f(m[3]))
        d = escala and eje.barra(*((t['y'], t['x']) if girada else (t['x'], t['y'])), b['L'], escala)
        if d:
            b['recto'], lados = d
            b['ganchos'], b['opuestos'] = sum(map(abs, lados)), lados[0] * lados[1] < 0
            b['sobra'] = b['L'] - b['recto']
            pata, norma = b['sobra'] / (b['ganchos'] or 1), 12 * DB[b['num']]
            if not b['ganchos'] and abs(b['sobra']) > .12 or b['ganchos'] and not norma - .06 < pata < norma + .25:
                al.append((h, n, 'MEDIA', 'Coherencia', f'"{b["texto"]}": el tramo dibujado mide {b["recto"]:.2f} m con {b["ganchos"]} gancho(s) y no cuadra con la L. Se usa la L; confirmar la figura.'))
                if b['ganchos']:
                    b['sobra'] = b['ganchos'] * GANCHO_90.get(b['num'], norma)
        else:
            sin.append(b['texto'])
        if b['L'] > 12:
            al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": supera la barra comercial de 12 m.'))
        v['barras'].append(b)
    if sin:
        al.append((h, n, 'MEDIA', 'Lectura', f'No se identificó la barra dibujada de: {"; ".join(sin)}. Se usa la L y falta confirmar forma y ganchos.'))
    if not any(b['tipo'] == 'R' for b in v['barras']):
        al.append((h, n, 'ALTA', 'Lectura', 'No se leyó ninguna barra longitudinal.'))


def _escala_viga(suyos):
    """Con la fila de cotas mas completa: distancia entre textos contra la suma de las luces."""
    cotas = [t for t in suyos if t['h'] and re.fullmatch(r'\d*\.\d+', t['texto'])]
    for f in sorted(([t for t in cotas if abs(t['y'] - base['y']) < 1.5 and abs(t['tam'] - base['tam']) < .3] for base in cotas), key=lambda f: (-len(f), -f[0]['y'])):
        f.sort(key=lambda t: t['x'])
        d = [float(t['texto']) for t in f]
        if len(f) > 1 and sum(d) > .8:
            return PT_M * (sum(d) - (d[0] + d[-1]) / 2) / (f[-1]['x'] - f[0]['x'])


def _viga(v, suyos, eje, al):
    h, n = v['hoja'], v['nombre']
    esc = _escala_viga(suyos)
    if esc:
        esc = min((20, 25, 40, 50, 75, 100, 125), key=lambda e: abs(e - esc)) if min(abs(e - esc) / e for e in (20, 25, 40, 50, 75, 100, 125)) < .04 else esc
    _longitudinales(v, suyos, eje, esc, al)
    zonas = [(int(m[1]), m[2] or 'T1', float(m[3])) for t in suyos if t['h'] and (m := ZONA.match(t['texto']))]
    por_tipo = Counter()
    for c, tipo, _ in zonas:
        por_tipo[tipo] += c
    total = sum(por_tipo.values())
    detalle = ', '.join(f'{c}{"" if len(por_tipo) == 1 else " " + k}@{s * 100:.0f}' for c, k, s in zonas)
    sons = [(t, int(m[1])) for t in suyos if (m := re.fullmatch(r'SON (\d+)', t['texto']))]
    for t, cant in sons:
        largo = next((float(m[1]) / 100 for u in suyos if abs(u['x'] - t['x']) < 8 and 0 < u['y'] - t['y'] < 14 and (m := re.match(r'L=\s*(\d+)(?:\s*cm)?$', u['texto']))), None)
        b = largo and _figura(cant, largo, t, suyos, .01)
        if not b:
            al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}": no se pudo leer la figura o la longitud del estribo. No se cuantifica.'))
            continue
        b['texto'] = f'SON {cant} L={largo * 100:.0f} cm ({detalle})'
        # cada estribo sale en uno o varios tipos de seccion; los ganchos por seccion solo se saben si hay un tipo
        posibles = {sum(c) for k in range(1, len(por_tipo) + 1) for c in combinations(por_tipo.values(), k)}
        if cant not in posibles if b['tipo'] == 'E' else len(por_tipo) == 1 and cant % total:
            al.append((h, n, 'ALTA', 'Coherencia', f'El cuadro pide {cant} {"estribos" if b["tipo"] == "E" else "ganchos"} y la distribución dibujada suma {total} ({detalle}). Se usa el cuadro.'))
        v['barras'].append(b)
    if not sons:
        al.append((h, n, 'ALTA', 'Lectura', 'No se leyó el total de estribos ("SON n"). No se cuantifica el refuerzo transversal.'))
    sec = next((m for t in suyos if (m := re.match(r'B=\s*([\d.]+)\s*H=\s*([\d.]+)$', t['texto']))), None)
    if sec:
        v['seccion'] = float(sec[1]) / 100, float(sec[2]) / 100
        for b in v['barras']:
            if b['tipo'] == 'E' and not (b['a'] < v['seccion'][0] and b['b'] < v['seccion'][1]):
                al.append((h, n, 'ALTA', 'Coherencia', f'El estribo {b["a"] * 100:.0f}x{b["b"] * 100:.0f} no cabe en la sección {sec[1]}x{sec[2]}.'))
    v['zonas'] = zonas


def _columna(v, suyos, eje, al):
    h, n = v['hoja'], v['nombre']
    esc = next((int(m[1]) for t in suyos if (m := re.match(r'ESC gen\.? ?1:(\d+)', t['texto']))), None)
    _longitudinales(v, suyos, eje, esc, al, girada=True)
    # estribos por altura: enteros girados sobre una misma vertical
    cols = {}
    for t in suyos:
        if not t['h'] and re.fullmatch(r'\d+', t['texto']):
            cols.setdefault(round(t['x'] / 3), []).append(int(t['texto']))
    total = sum(max(cols.values(), key=len)) if cols else 0
    suma = Counter()
    for t in suyos:
        if not (m := CANT_COL.match(t['texto'])):
            continue
        cant, largo = int(m[1]), float(m[3])
        if m[2]:
            d = next((float(k[1]) for u in suyos if (k := re.match(r'Ø\s*(\d*\.\d+)', u['texto'])) and abs(u['x'] - t['x']) < 25), None)
            num = next((int(k[1]) for u in suyos if (k := re.match(r'Espirales? #(\d+)', u['texto']))), None)
            if not d or not num:
                al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}": espiral sin diámetro legible. No se cuantifica.'))
                continue
            piezas = [dict(p, tipo='S', num=num, sep=None, L=None, a=d, b=None) for p in dli.piezas_espiral(num, largo)]
            suma['E'] += cant
            al.append((h, n, 'MEDIA', 'Alcance', f'Espiral de {cant} vueltas y {largo:.2f} m por columna, repartida en {sum(p["cant"] for p in piezas)} piezas de hasta 12 m con traslapo de 48 db. Confirmar el despiece con el figurador.'))
            if abs(cant * 3.1416 * d - largo) > .02 * largo:
                al.append((h, n, 'MEDIA', 'Coherencia', f'{cant} vueltas de {d:.2f} m de diámetro dan {cant * 3.1416 * d:.2f} m y el plano rotula {largo:.2f} m.'))
        else:
            b = _figura(cant, largo, t, suyos, 1)
            if not b:
                al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}": no se pudo leer la figura. No se cuantifica.'))
                continue
            suma[b['tipo']] += cant
            piezas = [b]
        v['barras'] += [dict(b, texto=t['texto']) for b in piezas]
    if not suma['E']:
        al.append((h, n, 'ALTA', 'Lectura', 'No se leyó la cantidad de estribos. No se cuantifica el refuerzo transversal.'))
    elif total != suma['E']:
        al.append((h, n, 'ALTA', 'Coherencia', f'El cuadro pide {suma["E"]} estribos por columna y la distribución en altura suma {total}. Se usa el cuadro.'))


def leer_plano(ruta, hoja, al):
    sal = []
    for _, pag, T in abrir(ruta):
        ejes = {False: _Eje(pag), True: _Eje(pag, True)}
        for t in sorted((t for t in T if SON.match(t['texto'])), key=lambda t: (round(t['y'] / 40), t['x'])):
            veces, clase = SON.match(t['texto']).groups()
            nombre, nivel = _titulo(t, T)
            caja = _caja(ejes[False], t, 160 if clase == 'Viga' else 70)
            if not nombre or not caja:
                al.append((hoja, nombre or '-', 'ALTA', 'Lectura', f'"{t["texto"]}" (x={t["x"]:.0f}, y={t["y"]:.0f}): no se encontró su título o su recuadro. No se cuantifica.'))
                continue
            v = dict(hoja=hoja, nombre=f'{nombre} {nivel}'.strip(), base=nombre, nivel=nivel, barras=[], son=int(veces), clase=clase, y=t['y'])
            suyos = [u for u in T if any(x0 <= u['x'] <= x1 and y0 <= u['y'] <= y1 for x0, x1, y0, y1 in caja)]
            (_viga if clase == 'Viga' else _columna)(v, suyos, ejes[clase == 'Columna'], al)
            if not any(b['tipo'] != 'R' or 'recto' in b for b in v['barras']):
                al.append((hoja, v['nombre'], 'MEDIA', 'Alcance', f'"{t["texto"]}" (x={t["x"]:.0f}, y={t["y"]:.0f}) no trae estribos ni barras medibles: parece un ejemplo de convenciones. No se cuantifica.'))
                continue
            sal.append(v)
        raras = [t['texto'] for t in T if re.search(r'\d\s*#\d+\s*L', t['texto']) and not BARRA.match(t['texto'])]
        if raras:
            al.append((hoja, '-', 'ALTA', 'Lectura', f'Rótulos de barra sin interpretar: {"; ".join(raras[:15])}. No se cuantifican.'))
        # porticos: las viguetas (VT) y la cimentacion no son vigas del portico sismico
        _norma_dmo(hoja, [dict(nombre=v['nombre'], tramos=[(0, *v['seccion'])], barras=[dict(b, sep=min(z[2] for z in v['zonas']) * 100) for b in v['barras']])
                          for v in sal if v['clase'] == 'Viga' and v.get('seccion') and v['zonas'] and not v['nombre'].startswith('VT') and not v['nivel'].startswith('CIM')], al)
    return sal


def zapatas_en_planta(T):
    """Medidas "(2.35x2.35x0.40)" bajo un rotulo Z- de la planta de localizacion."""
    c = Counter()
    for t in T:
        if (m := re.match(r'\((\d\.\d+)x(\d\.\d+)x(\d?\.\d+)\)', t['texto'])) and any(u['texto'].startswith('Z') and abs(u['x'] - t['x']) < 8 and 0 < t['y'] - u['y'] < 20 for u in T):
            c[tuple(sorted((float(m[1]), float(m[2])))) + (float(m[3]),)] += 1
    return c


def leer_zapatas(ruta, hoja, al):
    """Cuadro de zapatas: L1, L2, h y las parrillas "#4 260-.15 c/c" (diametro, largo en cm, separacion)."""
    sal = []
    for _, _, T in abrir(ruta):
        filas = []
        for t in sorted((t for t in T if ZAPATA.match(t['texto'])), key=lambda t: (t['y'], t['x'])):
            if filas and abs(filas[-1][0]['y'] - t['y']) < 4:
                filas[-1].append(t)
            else:
                filas.append([t])
        for i, f in enumerate(filas, 1):
            izq = sorted((u for u in T if abs(u['y'] - f[0]['y']) < 5 and f[0]['x'] - 320 < u['x'] < f[0]['x'] - 20), key=lambda u: u['x'])
            dims = [float(u['texto']) for u in izq if DIM.match(u['texto']) and '.' in u['texto']]
            z = next((u for u in izq if u['texto'].startswith('Z')), None)
            num = z and next((u['texto'] for u in izq if u is not z and re.fullmatch(r'\d+', u['texto']) and 0 < u['x'] - z['x'] < 20), None)
            nombre = f'{z["texto"].strip()}{num or ""}' if z else f'Zapata fila {i}'
            if len(f) != 2 or len(dims) != 3:
                al.append((hoja, nombre, 'ALTA', 'Lectura', 'Fila del cuadro de zapatas incompleta. No se cuantifica.'))
                continue
            v = dict(hoja=hoja, nombre=nombre if num or not z else f'Z-{i}', barras=[], son=1, zapata=tuple(sorted(dims[:2])) + (dims[2],))
            for t, largo, otro in ((f[0], dims[0], dims[1]), (f[1], dims[1], dims[0])):
                num_b, L, sep = ZAPATA.match(t['texto']).groups()
                num_b, L, sep = int(num_b), int(L) / 100, float(sep)
                recto = largo - 2 * RECUB_ZAP
                b = dict(tipo='R', cant=int((otro - 2 * RECUB_ZAP) / sep + .999) + 1, num=num_b, sep=sep * 100, L=L, corte=L, texto=t['texto'],
                         recto=recto, ganchos=2, sobra=L - recto, opuestos=False)
                if not .05 < b['sobra'] / 2 < .6:
                    al.append((hoja, v['nombre'], 'ALTA', 'Coherencia', f'"{t["texto"]}": en {largo:.2f} m de zapata quedan {b["sobra"] / 2:.2f} m por gancho. Revisar la L.'))
                    b.update(ganchos=0)
                v['barras'].append(b)
            sal.append(v)
        if sal:
            al.append((hoja, 'Zapatas', 'MEDIA', 'Alcance', 'La cantidad de barras por zapata se calcula con la separación y 7,5 cm de recubrimiento lateral: el plano no la rotula.'))
    return sal


def vigas_en_planta(T):
    """(nivel, viga) -> (veces, secciones). El nivel sale del titulo "PLANTA DE ..." mas cercano debajo."""
    tit = [(t, m[1].strip()) for t in T if (m := re.match(r'PLANTA DE (.+)', t['texto'])) and t['tam'] > 12 and t['x'] < 2250]
    sal = {}
    for t in T:
        if not (m := PLANTA.match(t['texto'])) or not (abajo := [k for k in tit if k[0]['y'] > t['y']]):
            continue
        nivel = min(abajo, key=lambda k: abs(k[0]['x'] - t['x']))[1]
        nivel = 'CIM' if nivel.startswith('CIM') else 'CUB' if nivel.startswith('CUB') else 'SOBRE CUB' if 'PUNTOS' in nivel else nivel
        d = sal.setdefault((nivel, m[1].replace(' ', '')), [0, set()])
        d[0] += 1
        for u in T:
            if (s := re.fullmatch(r'\((\d?\.\d+)x(\d?\.\d+)\)', u['texto'])) and (abs(u['x'] - t['x']) < 6 and 0 < u['y'] - t['y'] < 16 if t['h'] else abs(u['y'] - t['y']) < 6 and 0 < u['x'] - t['x'] < 16):
                d[1].add((float(s[1]), float(s[2])))
    return sal


def columnas_en_planta(T):
    """Rotulos C-01 con la seccion debajo; la circular no la lleva, y se acepta en una planta que ya tiene de las otras."""
    con = [t for t in T if t['h'] and re.fullmatch(r'C-\d+\w?', t['texto']) and t['x'] < 2250]
    if any(re.match(r'\(\d?\.\d+x\d?\.\d+\)$', u['texto']) and abs(u['x'] - t['x']) < 8 and 0 < u['y'] - t['y'] < 20 for t in con for u in T):
        return Counter(t['texto'] for t in con)
    return Counter()


def cruzar(vs, plantas, al):
    """Despieces contra plantas de los planos marcados. plantas: [(hoja, zapatas, columnas, vigas)]"""
    suyos = [v for v in vs if v.get('zapata') or v.get('clase')]
    if not suyos:
        return
    zap, cols, vig = Counter(), Counter(), {}
    for _, z, c, vp in plantas:
        zap += z
        cols += c
        for k, (n, secs) in vp.items():
            d = vig.setdefault(k, [0, set()])
            d[0] += n
            d[1] |= secs
    for v in suyos:
        if v.get('zapata'):
            if n := zap.pop(v['zapata'], 0):
                v['veces'] *= n
            else:
                al.append((v['hoja'], v['nombre'], 'ALTA', 'Alcance', 'No se conoce cuántas zapatas hay de este tipo: falta marcar la planta de localización o ninguna tiene estas medidas. Se cuantifica UNA.'))
    if any(v.get('zapata') for v in suyos):
        for (a, b, h), n in zap.items():
            al.append(('-', 'Zapatas', 'ALTA', 'Coherencia', f'Hay {n} zapata(s) de {a:.2f}x{b:.2f}x{h:.2f} en planta que no están en el cuadro. No se cuantifican.'))
    con = {v['nombre']: v for v in suyos if v.get('clase') == 'Columna'}
    for k in sorted(set(con) | set(cols)) if con and cols else ():
        n = con[k]['son'] if k in con else 0
        if n != cols[k]:
            al.append((con[k]['hoja'] if k in con else '-', k, 'ALTA', 'Coherencia', f'El despiece dice {n} columna(s) y la planta de localización muestra {cols[k]}. Se cuantifica lo que dice el despiece; confirmar antes de pedir acero.'))
    vigas = [v for v in suyos if v.get('clase') == 'Viga']
    rotulo = []
    for v in vigas:      # la planta repite el nombre de otra viga y solo la sección delata cuál es
        niv = 'CIM' if v['nivel'].startswith('CIM') else v['nivel']
        if (niv, v['base']) in vig or not v.get('seccion'):
            continue
        es = lambda q, w: abs(q[0] - w['seccion'][0]) < .006 and abs(q[1] - w['seccion'][1]) < .006
        for k, (n, secs) in list(vig.items()):
            w = next((w for w in vigas if w is not v and w['base'] == k[1] and w.get('seccion') and ('CIM' if w['nivel'].startswith('CIM') else w['nivel']) == niv == k[0]), None)
            mal = [q for q in secs if es(q, v)]
            if w and len(secs) == 2 and mal and any(es(q, w) for q in secs) and not es(mal[0], w) and n == v['son'] + w['son']:
                vig[k], vig[niv, v['base']] = [w['son'], secs - set(mal)], [v['son'], set(mal)]
                rotulo.append(f'{v["son"]} vigas {v["nombre"]} figuran como {k[1]} ({mal[0][0] * 100:.0f}x{mal[0][1] * 100:.0f})')
                break
    if rotulo:
        al.append(('-', 'Vigas', 'REVISAR', 'Coherencia', f'Rótulo repetido en la planta: {"; ".join(rotulo)}. Por sección y cantidad coinciden con el despiece; confirmar el nombre con el diseñador.'))
    niveles, secc, cant, sin, usadas = {k[0] for k in vig}, {}, [], [], set()
    otro, tipo = set(), {}
    for v in vigas:
        niv = 'CIM' if v['nivel'].startswith('CIM') else v['nivel']
        if niv not in niveles:
            continue
        k = (niv, v['base'])
        if k not in vig:      # en cimentacion la planta puede usar otro prefijo con el mismo numero (VC-01 y VG-01)
            k = next((q for q in vig if q[0] == niv == 'CIM' and q[1].split('-')[1] == v['base'].split('-')[1]), None)
            if not k:
                sin.append(v['nombre'])
                continue
            otro.add((v['hoja'], v['base'].split('-')[0], k[1].split('-')[0]))
        usadas.add(k)
        n, medidas = vig[k]
        if n != v['son'] and 'TIPO' in v['nivel'] and v['son'] % n == 0:
            tipo.setdefault(v['son'] // n, []).append(v['nombre'])      # el despiece ya suma los pisos iguales y la planta muestra uno
        elif n != v['son']:
            cant.append(f'{v["nombre"]} (despiece {v["son"]}, planta {n})')
        if medidas and v.get('seccion') and not any(abs(a - v['seccion'][0]) < .006 and abs(b - v['seccion'][1]) < .006 for a, b in medidas):
            a, b = min(medidas)
            secc.setdefault((v['hoja'], '{:.0f}x{:.0f}'.format(*(100 * x for x in v['seccion'])), f'{a * 100:.0f}x{b * 100:.0f}'), []).append(v['nombre'])
    for h, a, b in sorted(otro):
        al.append((h, 'Vigas de cimentación', 'MEDIA', 'Coherencia', f'El despiece las nombra {a}-n y la planta {b}-n. Se cruzaron por número.'))
    for (h, a, b), ns in secc.items():
        al.append((h, ', '.join(ns), 'ALTA', 'Coherencia', f'El despiece usa sección {a} y la planta rotula {b}. Cambian los estribos; confirmar con el diseñador antes de figurar.'))
    if tipo:
        k = max(tipo, key=lambda k: len(tipo[k]))
        al.append(('-', 'Vigas', 'REVISAR', 'Coherencia', f'El despiece de {", ".join(tipo.pop(k))} trae {k} veces las vigas de la planta tipo: se entiende que ya suma {k} pisos iguales. No marcar el plano como repetido.'))
        cant += [f'{n} (el despiece alcanza para {j} pisos iguales y las demás vigas, para {k})' for j, ns in tipo.items() for n in ns]
    if cant:
        al.append(('-', 'Vigas', 'ALTA', 'Coherencia', f'Cantidad distinta entre despiece y planta: {"; ".join(cant)}. Se cuantifica lo que dice el despiece.'))
    if sin:
        al.append(('-', 'Vigas', 'MEDIA', 'Coherencia', f'Tienen despiece y no aparecen en la planta de su nivel: {", ".join(sin)}.'))
    # solo se reclama el despiece faltante en niveles y familias que si tienen algun despiece marcado
    hay = {(k[0], k[1].split('-')[0]) for k in usadas}
    falta = [f'{b} {a}' for a, b in sorted(vig) if (a, b) not in usadas and (a, b.split('-')[0]) in hay]
    if falta:
        al.append(('-', 'Vigas', 'ALTA', 'Alcance', f'Aparecen en planta y ningún plano marcado trae su despiece: {", ".join(falta)}. No se cuantifican.'))
