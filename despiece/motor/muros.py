"""Despiece de muros: barras verticales del alzado y estribos, ganchos y horizontales de cada
sección, multiplicados por los pisos que la sección cubre."""
import re
from collections import Counter
from statistics import median

import vigas
from lector import PARECE_REFUERZO, abrir

RECUB = .02          # .11 en muros de .15: 2 cm por cara, igual que los estribos rotulados
GANCHO_H = .10       # gancho de las horizontales de 1/4" en las cartillas DL-NET revisadas
VERTICAL = re.compile(r'(\d+)\s*cps?\s*(\d+)\s*#(\d+)\s*L\s*=\s*(\d+(?:[.,]\d+)?)$')
TRANSV = re.compile(r'(\d+)(?:x(\d+))?\s*(Ganchos|Estribos)\s*#(\d+)\s*a\s*(\d+[.,]\d+)$')
PISOS = re.compile(r'PISOS?\s+(\d+)(?:\s*(-|AL?|Y|,)\s*(?:PISO\s*)?(\d+))?$')


def _f(s):
    return float(s.replace(',', '.'))


def _cerca(ts, t, dx, arriba, abajo):
    """El texto o trazo más cercano en x a t, con y entre t-arriba y t+abajo."""
    c = [s for s in ts if -arriba <= s['y'] - t['y'] <= abajo and abs(s['x'] - t['x']) <= dx]
    return min(c, key=lambda s: abs(s['x'] - t['x']), default=None)


def es_muros(T):
    return any(re.match(r'MURO \S+$', t['texto']) for t in T) and any(VERTICAL.match(t['texto']) for t in T)


def leer_plano(ruta, hoja, al):
    muros = []
    for _, pag, T in abrir(ruta):
        titulos = [t for t in T if re.match(r'MURO \S+$', t['texto'])]
        dibujo = vigas.barras_dibujadas(pag)
        for d in dibujo:
            d['x'], d['w'] = (d['x0'] + d['x1']) / 2, d['x1'] - d['x0']
        patas = [dict(x=l['x0'], y=(l['top'] + l['bottom']) / 2) for l in pag.lines
                 if l['linewidth'] > 1.5 and abs(l['x1'] - l['x0']) < .2 and 5 < l['bottom'] - l['top'] < 20]
        contornos = [dict(x0=l['x0'], x1=l['x1'], y=l['top']) for l in pag.lines
                     if .9 < l['linewidth'] < 1 and abs(l['bottom'] - l['top']) < .2 and l['x1'] - l['x0'] > 20]
        escala = next((int(m[1]) for t in T if (m := re.fullmatch(r'1 ?: ?(\d+)', t['texto']))), None)
        espesores = [dict(t, v=_f(m[1])) for t in T if (m := re.match(r'Espesor (\d+[.,]\d+)$', t['texto']))]
        filas = sorted({min(e['y'] for e in espesores if abs(e['y'] - t['y']) < 6) for t in espesores})
        muros_hoja = []
        for f, sig in zip(filas, filas[1:] + [pag.height]):
            t = next((t for t in titulos if f < t['y'] < sig), None)
            if not t:
                al.append((hoja, '-', 'ALTA', 'Lectura', f'Hay un alzado de muro sin título (y={f:.0f}). No se cuantifica.'))
                continue
            propios = [s for s in T if f - 40 <= s['y'] < sig - 40]
            muros_hoja.append((t, propios, [e for e in espesores if abs(e['y'] - f) < 6]))
        ptm = _pt_por_metro(T, dibujo)
        for t, propios, esp in muros_hoja:
            muros.append(_muro(t, propios, esp, dibujo, patas, contornos, escala, ptm, hoja, al))
        for t in titulos:
            if not any(t is m[0] for m in muros_hoja):
                al.append((hoja, t['texto'], 'ALTA', 'Lectura', 'Muro con título pero sin alzado legible. No se cuantifica.'))
    return muros


def _estribo_dibujado(t, dibujo):
    c = [d for d in dibujo if abs(d['y'] - t['y']) < 9 and d['w'] > 10]
    return min(c, key=lambda d: max(d['x0'] - t['x1'], t['x0'] - d['x1'], 0), default=None)


def _bordes(T):
    return [dict(t, cm=int(m[1])) for t in T if (m := re.search(r'borde de (\d+) ?cm$', t['texto']))]


def _pt_por_metro(T, dibujo):
    """Escala de las secciones: ancho dibujado de los estribos de borde contra su medida rotulada."""
    r = []
    for t in T:
        m = TRANSV.match(t['texto'])
        b = m and m[3] == 'Estribos' and _cerca(_bordes(T), t, 220, 60, 0)
        d = b and _estribo_dibujado(t, dibujo)
        if d:
            r.append((d['w'] + 1.4) / b['cm'] * 100)     # el trazo pierde 1.4 pt en las esquinas curvas
    return median(r) if r else None


def _muro(tit, T, esp, dibujo, patas, contornos, escala, ptm, hoja, al):
    n = tit['texto']
    son = next((int(m[1]) for t in T if (m := re.match(r'(?:Son|Es) (\d+)$', t['texto'])) and abs(t['x'] - tit['x']) < 40), None)
    if son is None:
        al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó cuántas veces se repite el muro; se toma 1.'))
    grueso = max((e['v'] for e in esp), default=0)
    largos = [_f(t['texto']) for t in sorted(T, key=lambda t: t['x'])
              if re.fullmatch(r'\d+,\d\d', t['texto']) and 50 < t['x'] - tit['x'] < 115 and _f(t['texto']) > grueso]
    # dos siluetas: la segunda es la del tramo de menor espesor
    esps = sorted({e['v'] for e in esp}, reverse=True)
    if len(largos) == 2 and len(esps) == 2:
        largo = dict(zip(esps, largos))
        al.append((hoja, n, 'MEDIA', 'Lectura', f'El muro tiene dos longitudes: {largos[0]:.2f} m donde el espesor es {esps[0]:.2f} y {largos[1]:.2f} m donde es {esps[1]:.2f}. Confirmar en qué piso cambia.'))
    else:
        largo = dict.fromkeys(esps, max(largos, default=None))
        if len(set(largos)) > 1:
            al.append((hoja, n, 'ALTA', 'Lectura', f'El muro tiene varias longitudes ({", ".join(f"{x:.2f}" for x in largos)} m) y no se sabe en qué pisos; las horizontales usan la mayor.'))
    v = dict(hoja=hoja, nombre=n, barras=[], son=son or 1)
    niveles = {}
    for e in esp:
        p = min((t for t in T if re.fullmatch(r'PISO \d+', t['texto']) and 0 < e['y'] - t['y'] < 40),
                key=lambda t: abs(t['x'] - e['x']), default=None)
        if p:
            niveles[int(p['texto'].split()[1])] = e
    v['largos'] = {p: (largo[e['v']], e['v']) for p, e in niveles.items() if largo[e['v']]}
    secc = []
    for t in T:
        m = PISOS.match(t['texto'])
        if m and esp and t['y'] - esp[0]['y'] > 40:
            secc.append(dict(x=t['x'], y=t['y'], pisos=[int(m[1]), int(m[3])] if m[2] in ('Y', ',') else range(int(m[1]), int(m[3] or m[1]) + 1), rot=t['texto'], items=[]))
    cubiertos = Counter(p for s in secc for p in s['pisos'])
    malos = [p for p in niveles if cubiertos[p] != 1]
    if malos:
        al.append((hoja, n, 'ALTA', 'Coherencia', f'Pisos sin sección o en más de una sección: {", ".join(map(str, sorted(malos)))}.'))

    raros = []
    for t in T:
        s = t['texto']
        if m := VERTICAL.match(s):
            L = _f(m[4])
            if L > vigas.L_COMERCIAL and '.' not in m[4]:
                L /= 100
                al.append((hoja, n, 'MEDIA', 'Lectura', f'"{s}": la longitud no tiene punto decimal; se toma {L:.2f} m.'))
            v['barras'].append(dict(tipo='R', cant=int(m[1]) * int(m[2]), porcapa=int(m[2]), num=int(m[3]), sep=None, L=L, corte=L, texto=s, x=t['x'], y=t['y']))
        elif TRANSV.match(s):
            c = [z for z in secc if 0 < z['y'] - t['y'] < 170]
            if c:
                min(c, key=lambda z: abs(z['x'] - t['x']))['items'].append(t)
            else:
                al.append((hoja, n, 'ALTA', 'Lectura', f'"{s}": no se identificó su sección. No se cuantifica.'))
        elif PARECE_REFUERZO.search(s):
            raros.append(s)
    if raros:
        al.append((hoja, n, 'ALTA', 'Lectura', f'Rótulos sin interpretar, no se cuantifican: {"; ".join(dict.fromkeys(raros))}. Si son de un detalle o corte, comprobar que ese refuerzo ya esté en el alzado.'))
    vigas.medir(v, dibujo, escala)
    sin, corta = [], []
    for b in v['barras']:
        if 'recto' not in b:
            d = min((d for d in dibujo if escala and abs(d['y'] - b['y']) < 12 and d['x0'] < b['x'] < d['x1']), key=lambda d: abs(d['y'] - b['y']), default=None)
            recto = d and d['w'] / vigas.PT_M * escala
            if d and not d['ganchos'] and abs(b['L'] - recto) < .3:
                b.update(recto=recto, ganchos=0, sobra=0)
                corta.append(f'"{b["texto"]}" (dibujada {recto:.2f} m)')
            else:
                sin.append(f'"{b["texto"]}"')
    if corta:
        al.append((hoja, n, 'MEDIA', 'Coherencia', f'Barras rectas cuya longitud no coincide con el dibujo; se usa la L del rótulo: {", ".join(corta)}.'))
    if sin:
        al.append((hoja, n, 'MEDIA', 'Lectura', f'Barras sin identificar en el dibujo; falta confirmar si llevan escuadra: {", ".join(sin)}.'))
    for z in secc:
        if not z['items']:
            al.append((hoja, n, 'ALTA', 'Lectura', f'La sección {z["rot"]} no tiene refuerzo transversal legible.'))
        _seccion(v, z, T, niveles, dibujo, patas, contornos, ptm, largo, al)
    return v


def _seccion(v, z, T, niveles, dibujo, patas, contornos, ptm, largo, al):
    h, n = v['hoja'], v['nombre']
    np = len(z['pisos'])
    e = niveles.get(z['pisos'][0])
    if not e or not largo[e['v']]:
        al.append((h, n, 'ALTA', 'Lectura', f'{z["rot"]}: falta el espesor o la longitud del muro. No se calcula el refuerzo transversal.'))
        return
    a = round(e['v'] - 2 * RECUB, 3)
    # barras verticales por capa del piso, para revisar cuántos ganchos caben
    pc = [b['porcapa'] for b in v['barras'] if b.get('recto') and any(b['x'] - 150 < niveles[p]['x'] < b['x'] + 150 for p in z['pisos'] if p in niveles)]
    vistos = set()

    def poner(t, m, tipo, cant, **k):
        v['barras'].append(dict(tipo=tipo, cant=cant * np, num=int(m[4]), sep=_f(m[5]) * 100, texto=f'{t["texto"]} ({z["rot"]})', **k))

    medidas = {t['texto'] for t in T if re.match(r'Estribo \d+x\d+ ?cm$', t['texto']) and 0 < z['y'] - t['y'] < 170 and abs(t['x'] - z['x']) < 400}
    grandes = [(m, t) for t in z['items'] if (m := TRANSV.match(t['texto'])) and m[2]]
    if grandes:
        ms = {int(m[2]) for m, _ in grandes}
        ms_txt = {int(m[1]) for t in T if (m := re.match(r'(\d+) Ganchos$', t['texto'])) and 0 < z['y'] - t['y'] < 170 and abs(t['x'] - z['x']) < 100}
        debe = max(pc, default=0) - 2
        por = min(ms | ms_txt, key=lambda x: abs(x - debe))
        m, t = grandes[0]
        if len(ms | ms_txt) > 1 or (debe > 0 and por != debe):
            al.append((h, n, 'ALTA', 'Coherencia', f'{z["rot"]}: el plano rotula {" y ".join(map(str, sorted(ms | ms_txt)))} ganchos por estribo y con {debe + 2} barras por cara caben {debe}. Se usan {por}; confirmar con el diseñador.'))
        g = vigas.GANCHO_EST[int(m[4])]
        poner(t, m, 'G', int(m[1]) * por, a=a, g=g, corte=a + 2 * g, f='45/90')
    for t in sorted(z['items'], key=lambda t: t['x']):
        m = TRANSV.match(t['texto'])
        num, g = int(m[4]), vigas.GANCHO_EST.get(int(m[4]))
        if m[2]:
            continue
        if num == 2:                                         # horizontales del muro
            lin = [d for d in dibujo if 4 < d['y'] - t['y'] < 20 and d['x0'] < t['x'] < d['x1']]
            capas = len(lin)
            if capas not in (1, 2):
                al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}" en {z["rot"]}: no se reconocieron las capas dibujadas; se toma 1.'))
                capas = 1
            # la barra va hasta el contorno salvo donde hay estribo de borde: ahí el dibujo muestra cuánto se acorta
            marco = next((c for c in contornos if 20 < c['y'] - t['y'] < 45 and c['x0'] < t['x'] < c['x1']), None)
            corta = marco['x1'] - marco['x0'] - 7 - lin[0]['w'] if marco and lin else 0
            if not marco or (corta > 6 and not ptm):
                al.append((h, n, 'MEDIA', 'Lectura', f'"{t["texto"]}" en {z["rot"]}: no se pudo medir la barra dibujada; se toma el largo completo del muro.'))
            corta = round(corta / ptm / .15) * .15 if ptm and corta > 6 else 0
            med = round(largo[e['v']] - 2 * RECUB - corta, 2)
            poner(t, m, 'G', int(m[1]) * capas, a=med, g=GANCHO_H, corte=med + 2 * GANCHO_H)
        elif g is None:
            al.append((h, n, 'ALTA', 'Alcance', f'"{t["texto"]}": no hay longitud de gancho definida para ese diámetro. No se cuantifica.'))
        elif medidas:                                        # un estribo para todo el muro, rotulado en ambos extremos
            if m[3] == 'Estribos' and 'E' not in vistos:
                vistos.add('E')
                x, y = map(int, re.findall(r'\d+', min(medidas)))
                poner(t, m, 'E', int(m[1]), a=x / 100, b=y / 100, g=g, corte=2 * (x + y) / 100 + 2 * g)
        elif m[3] == 'Estribos':                             # estribo de borde, uno por extremo
            rot, d = _cerca(_bordes(T), t, 220, 60, 0), _estribo_dibujado(t, dibujo)
            dib = round((d['w'] + 1.4) / ptm / .05) * .05 if d and ptm else None
            b = rot['cm'] / 100 if rot else dib
            if b is None:
                al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}" en {z["rot"]}: no se conoce el ancho del estribo de borde. No se cuantifica.'))
                continue
            if dib and abs(dib - b) > .03:
                al.append((h, n, 'ALTA', 'Coherencia', f'{z["rot"]}: el rótulo dice borde de {b * 100:.0f} cm y el estribo está dibujado de {dib * 100:.0f} cm. Se usa el rótulo; confirmar con el diseñador.'))
            poner(t, m, 'E', int(m[1]), a=a, b=b, g=g, corte=2 * (a + b) + 2 * g)
            por = len({round(q['x'] / 4) for q in patas if d and d['x0'] + 2 < q['x'] < d['x1'] - 2 and 5 < d['y'] - q['y'] < 25})
            gt = _cerca([q for q in z['items'] if (k := TRANSV.match(q['texto'])) and k[3] == 'Ganchos' and k[4] != '2'], t, 30, 25, 0)
            if gt and por:
                mg = TRANSV.match(gt['texto'])
                poner(gt, mg, 'G', int(mg[1]) * por, a=a, g=g, corte=a + 2 * g, f='45/90')
            else:
                al.append((h, n, 'ALTA', 'Lectura', f'"{t["texto"]}" en {z["rot"]}: no se pudieron contar los ganchos del borde. No se cuantifican los ganchos.'))
