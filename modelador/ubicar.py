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
            if abs(largo + pata - b['L']) > .08:                    # el trazo no mide lo que dice el rótulo: manda el rótulo, desde la punta con gancho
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
            cand = [(abs(total - b['L']), abs(x - u['x']), a, c, pata) for x, a, c, ops in V if abs(x - u['x']) < .6 and a - 1 < u['y'] < c + 1 for total, _, pata in ops]
            cerca = u['y'] - 4 < z1 + o and u['y'] + 4 > z0 + o
            if not cand or min(cand)[0] > .5:
                if cerca:
                    al.append(('Refuerzo', n, 'ALTA', 'Ubicación', f'"{u["texto"]}": no se encontró su trazo en el alzado. No está en el IFC.'))
                continue
            if cerca and min(cand)[0] > .08:
                al.append(('Refuerzo', n, 'MEDIA', 'Ubicación', f'"{u["texto"]}": el trazo difiere {min(cand)[0]:.2f} m del rótulo. Se usó la longitud del rótulo.'))
            _, _, a, c, pata = min(cand)
            abajo, arriba = a - o, a - o + b['L'] - pata
            if arriba <= z0 + .02 or abajo >= z1 - .02:
                continue
            pos = [p[:2] for p in sec if p[2] == (m[1] if m else None)] or [p[:2] for p in sec]
            if len(pos) != b['cant']:
                al.append(('Refuerzo', n, 'ALTA', 'Coherencia', f'"{u["texto"]}": el detalle de la sección muestra {len(pos)} barras {m[1] if m else ""} y el rótulo pide {b["cant"]}. Se ubicaron las del detalle.'))
            barras.append(_barra(dict(b, corte=b['L'], texto=u['texto']), pos=pos, z0=round(abajo, 3), z1=round(arriba, 3), gancho=round(pata, 3)))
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


def ubicar(ruta, piso, z0, z1):
    al = []
    v, c = vigas(ruta, piso, al), columnas(ruta, z0, z1, al)
    return json.dumps(dict(vigas=v, columnas=c, alertas=[a for a in al if a[3] == 'Ubicación' or a[3] == 'Coherencia' and a[1].startswith('COL ')]), ensure_ascii=False)
