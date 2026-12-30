"""Dónde va cada barra de los alzados de vigas y columnas del DWG. La lectura es la del aplicativo de despiece (despiece/motor), sin cambiarla:
aquí solo se recupera la posición dibujada. Vigas: s en metros desde el borde izquierdo del alzado. Columnas: x, y en la sección y z en cotas."""
import json
import re
from collections import Counter

import dwg
import dwgcol
from lector import NUM, notacion
from vigas import DB

EJE = re.compile(r"([A-Z]|\d{1,2})['´’]?$")


def _barra(r, **k):
    return dict(cant=r['cant'], num=r['num'], L=r['corte'], db=DB[r['num']], kg_m=NUM[r['num']][1], texto=r['texto'], **k)


def vigas(ruta, piso, al):
    D = dwg.abrir(ruta)
    with open(ruta, encoding='utf-8') as f:
        circulos = json.load(f)['circulos']
    T, L = D['textos'], D['lineas']
    grupos = dwg._titulos(T)
    H = [(*sorted(((l[0], l[1]), (l[2], l[3]))),) for l in L if abs(l[0] - l[2]) > .25 and abs(l[1] - l[3]) < .004 + .003 * abs(l[0] - l[2])]
    V = [(l[0], min(l[1], l[3]), max(l[1], l[3])) for l in L if abs(l[0] - l[2]) < .01 and abs(l[1] - l[3]) > .05]
    sal = []
    for v in dwg.leer_plano(ruta, 'Refuerzo', al):
        if piso not in v['pisos']:
            continue
        g = next(g for g in grupos if (g['x'], g['y']) == (v['x'], v['y']))
        caja = dwg._alzado(g, grupos, V)
        x0, x1, y0, y1, _ = caja
        # el alzado manda: el borde es la vertical dibujada de abajo a arriba del concreto
        ejes = []
        for t in T:
            if EJE.match(t['texto']) and x0 - .5 < t['x'] < x1 + .7 and y0 - 1 < t['y'] < y1 + 5:
                c = next((c for c in circulos if abs(c[0] - t['x']) < c[2] * 1.3 and abs(c[1] - t['y']) < c[2] * 1.3), None)
                if c:
                    ejes.append([t['texto'], round(c[0] - x0, 3), round(abs(t['y'] - y1), 2)])
        dib, usado, barras = [d for d in dwg._dibujadas(H, V, caja) if d[1] > x0 + .01 or d[2] < x1 - .01], set(), []      # sin el contorno del concreto
        rot = {}
        for t in T:
            if t['giro'] < 1 and x0 - 1.5 < t['x'] < x1 + .8 and y0 - t['h'] < t['y'] < y1 + 2 * t['h']:
                rot.setdefault(t['texto'], []).append(t)
        for b in sorted((b for b in v['barras'] if b['tipo'] == 'R'), key=lambda b: 'recto' not in b):
            cand = [(abs(d[2] - d[1] + d[3] - b['L']) * (1 if 'recto' in b else .2) + .5 * abs(d[0] - t['y']) + (0 if d[1] - .5 < t['x'] < d[2] else 5), j, i)
                    for i, t in enumerate(rot.get(b['texto'], [])) for j, d in enumerate(dib) if j not in usado and abs(d[0] - t['y']) < 4 * t['h']]
            if not cand or min(cand)[0] > 2:
                al.append(('Refuerzo', v['nombre'], 'ALTA', 'Ubicación', f'"{b["texto"]}": no se encontró su trazo en el alzado. No está en el IFC.'))
                continue
            _, j, i = min(cand)
            usado.add(j)
            rot[b['texto']].pop(i)
            y, a, c, pata, lados = dib[j]
            n = sum(map(abs, lados))
            largo = c - a
            if b['L'] - pata > x1 - x0 + .1:                       # el rótulo no cabe en su propia viga: ahí manda el dibujo
                al.append(('Refuerzo', v['nombre'], 'ALTA', 'Ubicación', f'"{b["texto"]}": la viga mide {x1 - x0:.2f} m y la barra rotulada no cabe. Se usó el trazo, de {largo + pata:.2f} m.'))
                b = dict(b, L=round(largo + pata, 2), corte=round(largo + pata, 2))
            elif abs(largo + pata - b['L']) > .08:                    # el trazo no mide lo que dice el rótulo: manda el rótulo, desde la punta con gancho
                recto = b['L'] - pata
                a, c = (c - recto, c) if lados[1] and not lados[0] else (a, a + recto)
                al.append(('Refuerzo', v['nombre'], 'MEDIA', 'Ubicación', f'"{b["texto"]}": el trazo mide {largo + pata:.2f} m. Se usó la longitud del rótulo.'))
                largo = recto
            g_ = (b['L'] - largo) / n if n else 0
            arriba = sum(lados) < 0 if n else y > (y0 + y1) / 2
            barras.append(_barra(b, a=round(a - x0, 3), z=round(c - x0, 3), arriba=arriba, orden=round((y1 - y) if arriba else (y - y0), 3), gancho=[round(g_, 3) if k else 0 for k in lados]))
        # estribos: verticales casi de todo el alto; los bordes del concreto y de los apoyos lo ocupan completo
        altas = [w for w in V if x0 - .01 < w[0] < x1 + .01 and abs(w[1] - y0) < .15 and abs(w[2] - y1) < .15]
        y0, y1 = min(w[1] for w in altas), max(w[2] for w in altas)
        s = sorted({round(w[0] - x0, 2) for w in altas if w[1] > y0 + .02 and w[2] < y1 - .01})
        caras = sorted({round(w[0] - x0, 2) for w in altas if w[1] < y0 + .005 and w[2] > y1 - .005})       # puntas y caras de los apoyos
        est = [b for b in v['barras'] if b['tipo'] == 'E']
        pide = sum(b['cant'] for b in est)
        if est and abs(len(s) - pide) > 1:
            al.append(('Refuerzo', v['nombre'], 'MEDIA', 'Ubicación', f'Los rótulos suman {pide} estribos y el alzado dibuja {len(s)}. En el IFC están los dibujados.'))
        sal.append(dict(nombres=v['nombres'], seccion=v['seccion'], largo=round(x1 - x0, 3), ejes=ejes, caras=caras, barras=barras, estribos=s, pide=pide,
                        estribo=_barra(dict(est[0], cant=1), a=est[0]['a'], b=est[0]['b'], g=est[0]['g'], estimado=bool(v.get('estribo_estimado'))) if est else None,
                        kilos=round(sum(b['cant'] * b['corte'] * NUM[b['num']][1] for b in v['barras']), 2)))
    return sal


def columnas(ruta, z0, z1, al):
    """Barras verticales que cruzan [z0, z1] y estribos que quedan adentro, para cada eje."""
    D = dwg.abrir(ruta)
    with open(ruta, encoding='utf-8') as f:
        circulos = json.load(f)['circulos']
    T, L, tit = D['textos'], D['lineas'], dwgcol.titulos(D['textos'])[0]
    V, H = dwgcol._trazos(L), [(min(l[0], l[2]), max(l[0], l[2]), l[1]) for l in L if abs(l[1] - l[3]) < .003 and abs(l[0] - l[2]) > .15]
    Hc = [h for h in H if .25 < h[1] - h[0] < .6]
    juegos, _ = dwgcol._detalles(T, {s for _, _, s in tit if s}, 'Refuerzo', al)
    sal = []
    for t, ejes, s in tit:
        n, zs = 'COL ' + '-'.join(ejes), dwgcol._zonas(D['cotas'], t)
        if not zs or s not in juegos:
            continue
        ini, fin = zs[0][0], zs[-1][1]
        # el nivel es la horizontal de la placa justo debajo de su rótulo N.P.A
        base = Counter()
        for u in T:
            if t['x'] - 4 < u['x'] < t['x'] and (m := re.match(r'N\.?\s*P\.?\s*A\.?\s*([+-]?\d+[.,]\d+)', u['texto'])):
                y = max((h[2] for h in H if h[0] < t['x'] - .8 and h[1] > t['x'] - 1.8 and h[1] - h[0] > .5 and 0 < u['y'] - h[2] < .6), default=None)
                if y is not None:
                    base[round(y - float(m[1].replace(',', '.')), 2)] += 1
        if not base:
            al.append(('Refuerzo', n, 'ALTA', 'Ubicación', 'No se reconocieron los niveles del alzado. Su acero no está en el IFC.'))
            continue
        o = base.most_common(1)[0][0]
        if z1 <= ini - o or z0 >= fin - o:
            continue
        sec = _seccion_dibujada(T, circulos, L, s)
        if not sec:
            al.append(('Refuerzo', n, 'ALTA', 'Ubicación', 'El detalle de la sección no muestra dónde va cada barra. Su acero no está en el IFC.'))
            continue
        barras = []
        for u in T:
            if not (80 < u['giro'] % 180 < 100 and t['x'] - 1 < u['x'] < t['x'] + dwgcol.ANCHO and ini - .5 < u['y'] < fin + .5):
                continue
            m = re.match(r'\(([A-Z])\)', u['texto'])
            b = notacion(re.sub(r'^\([A-Z]\)\s*', '', u['texto']))
            if not b or not b['L'] or b['sep'] or not b['num']:
                continue
            cand = []
            for x, a, c, ops in V:
                if abs(x - u['x']) < .6 and a - 1 < u['y'] < c + 1:
                    # escuadra en el pie o en la cabeza; el pie se dibuja con la esquina achaflanada
                    pie, cabeza = (max((h[1] - h[0] for h in Hc if abs(h[2] - y) < .08 and min(abs(h[0] - x), abs(h[1] - x)) < .08), default=0) for y in (a, c))
                    cand += [(abs(recto + pie + cabeza - b['L']), abs(x - u['x']), a, c, pie, cabeza) for recto in {r for _, r, _ in ops}]
            cerca = u['y'] - 4 < z1 + o and u['y'] + 4 > z0 + o
            if not cand or min(cand)[0] > 1.1:
                if cerca:
                    al.append(('Refuerzo', n, 'ALTA', 'Ubicación', f'"{u["texto"]}": no se encontró su trazo en el alzado. No está en el IFC.'))
                continue
            if cerca and min(cand)[0] > .08:
                al.append(('Refuerzo', n, 'MEDIA', 'Ubicación', f'"{u["texto"]}": el trazo difiere {min(cand)[0]:.2f} m del rótulo. Se usó la longitud del rótulo.'))
            _, _, a, c, pie, cabeza = min(cand)
            abajo, arriba = a - o, a - o + b['L'] - pie - cabeza
            if arriba <= z0 + .02 or abajo >= z1 - .02:
                continue
            pos = [p[:2] for p in sec if p[2] == (m[1] if m else None)] or [p[:2] for p in sec]
            if len(pos) != b['cant']:
                al.append(('Refuerzo', n, 'ALTA', 'Coherencia', f'"{u["texto"]}": el detalle de la sección muestra {len(pos)} barras {m[1] if m else ""} y el rótulo pide {b["cant"]}. Se ubicaron las del detalle.'))
            barras.append(_barra(dict(b, corte=b['L'], texto=u['texto']), pos=pos, z0=round(abajo, 3), z1=round(arriba, 3), pie=round(pie, 3), cabeza=round(cabeza, 3)))
        ys = sorted(y - o for y in dwgcol._dibujados(H, t, zs) if z0 - .001 <= y - o < z1 - .001)
        pide = sum(b['cant'] for a, c, b, _ in zs if z0 - .05 < (a + c) / 2 - o < z1)
        if abs(len(ys) - pide) > 1:
            al.append(('Refuerzo', n, 'MEDIA', 'Ubicación', f'Los rótulos suman {pide} estribos en este piso y el alzado dibuja {len(ys)}. En el IFC están los dibujados.'))
        piezas = [dict(cant=k, clase=c, num=q, L=x, db=DB[q], kg_m=NUM[q][1]) for k, c, q, x in juegos[s]]
        sal.append(dict(ejes=ejes, seccion=s, barras=barras, estribos=[round(y, 3) for y in ys], pide=pide, piezas=piezas))
    return sal


def _seccion_dibujada(T, circulos, L, s):
    """Detalle «COLUMNA : 0.40x1.00» -> [(x, y, "A"/"B")] desde el centro, en metros reales. El detalle suele estar ampliado."""
    for t in T:
        m = re.match(r'COLUMNA\s*:\s*' + dwgcol.SECCION.pattern[len(r'COLUMNA\s*:?\s*'):], t['texto'])
        if not m or tuple(dwg.medida(x) for x in m.groups()) != tuple(s):
            continue
        cerca = [c for c in circulos if abs(c[0] - t['x']) < 4 and 0 < c[1] - t['y'] < 9 and c[2] < .15]
        # contorno: rectángulo con la proporción de la sección y las barras adentro
        ver = [(l[0], min(l[1], l[3]), max(l[1], l[3])) for l in L if abs(l[0] - l[2]) < .003 and abs(l[0] - t['x']) < 4 and 0 < min(l[1], l[3]) - t['y'] < 5]
        for x0, a, b in ver:
            for x1, a1, b1 in ver:
                k = (x1 - x0) / s[0]
                if k > .5 and abs(a - a1) < .01 and abs(b - b1) < .01 and abs((b - a) / s[1] - k) < .03 * k:
                    dentro = [c for c in cerca if x0 < c[0] < x1 and a < c[1] < b]
                    if len(dentro) < 4:
                        continue
                    cx, cy = (x0 + x1) / 2, (a + b) / 2
                    letras = [u for u in T if re.fullmatch('[A-Z]', u['texto']) and x0 - .5 < u['x'] < x1 + .5 and a - .5 < u['y'] < b + .5]
                    # la letra está afuera, junto a su barra: se compara contra las barras del borde
                    sal = []
                    for c in dentro:
                        u = min(letras, key=lambda u: abs(u['x'] + .06 - c[0]) + abs(u['y'] + .06 - c[1]), default=None)
                        sal.append((round((c[0] - cx) / k, 3), round((c[1] - cy) / k, 3), u['texto'] if u else None))
                    return sal
    return None


PULG = re.compile(r"(\d+)\s*(?:Barras\s*)?[Ø∅]\s*(\d+(?:/\d+)?)\s*['\"]+")


def _num(p):
    n = {'1/4': 2, '3/8': 3, '1/2': 4, '5/8': 5, '3/4': 6, '7/8': 7, '1': 8}.get(p)
    return n and dict(num=n, db=DB[n], kg_m=NUM[n][1])


def cimientos(ruta, al):
    """Pilas: barras y aros del detalle de cada una, con z medida hacia abajo desde la cara superior del dado. Dado: sus dos parrillas."""
    D = dwg.abrir(ruta)
    with open(ruta, encoding='utf-8') as f:
        crudo = json.load(f)
    T, L = crudo['textos'], D['lineas']
    H = [(min(l[0], l[2]), max(l[0], l[2]), l[1]) for l in L if abs(l[1] - l[3]) < .004 and abs(l[0] - l[2]) > .05]
    V = [(l[0], min(l[1], l[3]), max(l[1], l[3])) for l in L if abs(l[0] - l[2]) < .004 and abs(l[1] - l[3]) > 1]
    aro = next((float(m[1]) for t in T if (m := re.match(r'ARO\s*LONG\.?\s*=\s*([\d.]+)', t[0]))), None)
    rec = next((float(m[1]) / 100 for t in T if (m := re.match(r'RECUBRIMIENTO\s*([\d.]+)\s*cm', t[0]))), .075)
    pilas = {}
    for t in T:
        m = re.match(r'DETALLE DE PILAS\s+PILAS:\s*([\w-]+)', t[0])
        if not m:
            continue
        n, x, y = m[1], t[1], t[2]
        cab = max((h for h in H if x - 3 < h[0] < x + 1 and 1.6 < h[1] - h[0] < 2.6 and y + 12 < h[2] < y + 18), key=lambda h: h[2], default=None)
        if not cab:
            al.append(('Refuerzo', f'Pila {n}', 'ALTA', 'Ubicación', 'No se reconoció su alzado. Su acero no está en el IFC.'))
            continue
        tapa, cx = cab[2], (cab[0] + cab[1]) / 2
        aros = sorted({round(tapa - h[2], 3) for h in H if .9 < h[1] - h[0] < 1.16 and abs((h[0] + h[1]) / 2 - cx) < .06 and tapa - 17 < h[2] < tapa - .05})
        barras, usado = [], set()
        for u in T:
            q = PULG.match(u[0])
            b = re.search(r'L\s*=\s*([\d.]+)', u[0])
            if not q or not b or 'Barras' not in u[0] or not cx + 1.5 < u[1] < cx + 6 or not tapa - 17 < u[2] < tapa:
                continue
            corte = float(b[1])
            cand = []
            for j, v in enumerate(V):
                if j in usado or abs(v[0] - u[1]) > .5 or not v[1] - .5 < u[2] < v[2] + .5:
                    continue
                pata = max((h[1] - h[0] for h in H if abs(h[2] - v[2]) < .01 and (abs(h[0] - v[0]) < .01 or abs(h[1] - v[0]) < .01) and h[1] - h[0] < .8), default=0)
                cand.append((abs(v[2] - v[1] + pata - corte), j, v, pata))
            if not cand or min(cand)[0] > .1:
                al.append(('Refuerzo', f'Pila {n}', 'ALTA', 'Ubicación', f'"{u[0]}": no se encontró su trazo. No está en el IFC.'))
                continue
            _, j, v, pata = min(cand)
            usado.add(j)
            barras.append(dict(_num(q[2]), cant=int(q[1]), L=corte, texto=u[0], y0=v[1], y1=v[2], gancho=round(pata, 3)))
        if not barras:
            continue
        # el despiece se dibuja al lado, corrido en vertical: su punta superior es la de la barra más alta del alzado
        alto = max(b['y1'] for b in barras)
        punta = max((v[2] for v in V if cx - .55 < v[0] < cx + .55 and tapa - .3 < v[2] < tapa - .02), default=tapa - .1)
        for b in barras:
            b['z0'], b['z1'] = round(b.pop('y1') - alto + punta - tapa, 3), round(b.pop('y0') - alto + punta - tapa, 3)
        for e in n.split('-'):
            nueva = dict(barras=barras, aros=aros, rec=rec, aro=dict(_num('1/2'), L=aro, cant=1, texto='1 Ø 1/2"') if aro else None)
            if e in pilas:
                al.append(('Refuerzo', f'Pila {e}', 'MEDIA', 'Ubicación', 'Tiene dos detalles en el plano' + ('' if len(pilas[e]['aros']) == len(aros) else ' con distinta cantidad de aros') + '. Se usó el que la nombra sola.'))
            if e not in pilas or n == e:
                pilas[e] = nueva
    dado = {}
    for t in T:
        m = re.match(r'Ref:\s*(\d+)\s*[Ø∅]\s*(\d+(?:/\d+)?)\s*"\s*(SUP|INF)\.?\s*L:\s*([\d.]+)', t[0])
        if m:
            dado[m[3]] = dict(_num(m[2]), cant=int(m[1]), L=float(m[4]), texto=t[0].replace('\n', ' '))
    resto = next((t[0] for t in T if re.search(r'1\s*[Ø∅]\s*1/2"\s*@\s*0\.20m\s*EL RESTO', t[0])), None)
    if resto and pilas:
        q = next(iter(pilas.values()))['aros']
        paso = Counter(round(b - a, 2) for a, b in zip(q, q[1:])).most_common(1)[0][0]
        if paso != .2:
            al.append(('Refuerzo', 'Pilas', 'ALTA', 'Ubicación', f'El detalle pide aros cada 0.20 m bajo la zona de confinamiento y los alzados los dibujan y rotulan cada {paso:.2f} m. Se usó el alzado.'))
    return dict(pilas=pilas, dado=dado)


def macizo(ruta):
    with open(ruta, encoding='utf-8') as f:
        m = next((m for t in json.load(f)['textos'] if (m := re.match(r"(\d+)\s*[Ø∅]\s*(\d/\d)\s*['\"]+\s*CADA\s*([\d.]+)", t[0]))), None)
    return m and dict(_num(m[2]), capas=int(m[1]), paso=float(m[3]), texto=m[0])


def malla(ruta, piso, al):
    """Malla de losas por su nombre: XX-188 = 188 mm2 por metro en cada sentido, cada 15 cm."""
    with open(ruta, encoding='utf-8') as f:
        T = [t[0] for t in json.load(f)['textos']]
    usos = Counter(m[1] for t in T if (m := re.search(r'MALLA\s+ELECTROSOLDADA\s+XX-(\d+)', t)))
    if not usos:
        return None
    area = int(usos.most_common(1)[0][0])
    otras = {m[1] for t in T if (m := re.search(r'XX-(\d+)', t))} - {str(area)}
    if otras and piso == 0:
        al.append(('Refuerzo', 'Mallas de losa', 'ALTA', 'Ubicación', f'Los detalles piden malla XX-{area} y la tabla de traslapos nombra XX-{", XX-".join(sorted(otras))}. Se usó XX-{area}.'))
    return dict(nombre=f'XX-{area}', area=area, paso=.15, db=round((4 * area * 1e-6 * .15 / 3.14159265) ** .5, 4), kg_m=round(area * 1e-6 * .15 * 7850, 4))


def ubicar(ruta, piso, z0, z1):
    al = []
    v, c = vigas(ruta, piso, al), columnas(ruta, z0, z1, al)
    f = cimientos(ruta, al) if piso == 0 else None
    m = malla(ruta, piso, al)
    return json.dumps(dict(vigas=v, columnas=c, cimientos=f, malla=m, macizo=macizo(ruta), alertas=[a for a in al if a[3] == 'Ubicación' or a[3] == 'Coherencia' and a[1].startswith('COL ')]), ensure_ascii=False)
