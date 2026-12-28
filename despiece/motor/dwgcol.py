"""Columnas y pilas dibujadas de pie en un DWG: título debajo del alzado, barras verticales con su rótulo y estribos en cotas apiladas ("13 Ø 3/8" @ 0.08m")."""
import math
import re
from collections import Counter, defaultdict

import dwg
import ifc
from cimentacion import GANCHO_ESTRIBO_PILA
from lector import NUM, notacion

SECCION = re.compile(r'COLUMNA\s*:?\s*\(?(\d?[.,]\d+|\d{2,3})\s*[xX]\s*(\d?[.,]\d+|\d{2,3})\s*(?:m|cm)?\)?$')
EJE = re.compile(r'COLUMNA\s*[:-]?\s*([A-Z]?-?\d+[A-Z]?)$')
SUELTO = re.compile(r'(\d+)?\s*(EST(?:RIBOS?)?|GANCHOS?|GRAPAS?)\.?\s*[Ø∅#]')
CORTE = re.compile(r'(?:L|ARO LONG\.?)\s*=\s*(\d+[.,]\d+)\s*m?$')
ANCHO, SALTO = 5, .35                               # lo que ocupa un alzado a la derecha de su título, y el hueco que separa dos alzados (m)


def _titulos(T, primero, prefijo):
    """Título de varias líneas -> [(t, [ejes], (b, h) o None)]"""
    sal = []
    for t in T:
        if not re.match(primero, t['texto']):
            continue
        bajo = sorted((u for u in T if abs(u['x'] - t['x']) < t['h'] and 0 < t['y'] - u['y'] < 4.2 * t['h']), key=lambda u: -u['y'])
        ejes = next((re.split(r'\s*[-,;Y]\s*', m[1]) for u in bajo if (m := re.match(prefijo + r'\s*:\s*([\w\s,;-]+)$', u['texto']))), None)
        if ejes:
            sal.append((t, [e.strip() for e in ejes if e.strip()], next((tuple(dwg.medida(x) for x in m.groups()) for u in bajo if (m := SECCION.match(u['texto']))), None)))
    return sal


def titulos(T):
    return _titulos(T, r'REFUERZO VERTICAL$', r'EJES?'), _titulos(T, r'DETALLE DE PILAS?$', r'PILAS?')


def _zonas(C, t):
    """Cotas con estribos encima del título, sin huecos entre una y otra -> [(y0, y1, rótulo)]"""
    zs = sorted((min(c[1], c[3]), max(c[1], c[3]), b, s) for c in C if t['x'] - 1 < c[4] < t['x'] + ANCHO and min(c[1], c[3]) > t['y'] - .5
                and (b := notacion(s := re.sub(r'\s+', ' ', c[7]).strip())) and b['sep'] and b['num'] and not b['L'])
    sal = []
    for z in zs:
        if sal and z[0] > sal[-1][1] + SALTO or not sal and z[0] > t['y'] + 4:
            break
        if not sal or z[0] > sal[-1][1] - .1:       # la misma cota repetida no cuenta dos veces
            sal.append(z)
    return sal


def _dibujados(H, t, zs):
    """Alturas de los estribos dibujados: el grupo más numeroso de horizontales del mismo ancho."""
    y0, y1 = zs[0][0], zs[-1][1]
    g = defaultdict(set)
    for x0, x1, y in H:
        if t['x'] - 2 < x0 and x1 < t['x'] + 2 and y0 - .02 < y < y1 + .02:
            g[round(x1 - x0, 2), round(x0, 1)].add(round(y, 3))
    return max(g.values(), key=len, default=set())


def _contar(zs, ys, donde, al, hoja, n):
    """Cantidad de estribos por zona. Manda el rótulo; si no alcanza para su tramo y lo dibujado sí, manda el dibujo."""
    sal, ys = [], sorted(ys)
    for y0, y1, b, s in zs:
        sep, largo, c = b['sep'] / 100, y1 - y0, b['cant']
        if abs(c * sep - largo) > max(2 * sep, .15 * largo):
            hay = sum(y0 - .02 < y < y1 - .02 for y in ys)      # el del borde es del tramo siguiente
            pasos = sorted(b - a for a, b in zip(ys, ys[1:]) if y0 - .02 < a and b < y1 + .02)
            if c * sep < largo and pasos and abs(pasos[len(pasos) // 2] - sep) < .01 and abs(hay * sep - largo) < max(2 * sep, .1 * largo):
                al.append((hoja, n, 'ALTA', 'Coherencia', f'"{s}" cubre {c * sep:.2f} m y su tramo mide {largo:.2f} m. El dibujo tiene {hay} con esa separación: se cuantifican {hay}.'))
                c = hay
            else:
                al.append((hoja, n, 'ALTA', 'Coherencia', f'"{s}" cubre {c * sep:.2f} m y su tramo mide {largo:.2f} m. Se cuantifica lo rotulado.'))
        sal.append((c, b['num'], sep, s))
    return sal


def _barras(T, V, t, y0, y1, hoja, n, al):
    """Barras verticales con su rótulo; el gancho y la longitud se comprueban contra el trazo."""
    rot = [(u, b) for u in T if 80 < u['giro'] % 180 < 100 and t['x'] - 1 < u['x'] < t['x'] + ANCHO and y0 - .5 < u['y'] < y1 + .5
           and (b := notacion(u['texto'])) and b['L'] and not b['sep']]
    sal, mal = [], []
    for u, b in rot:
        if not b['num']:
            al.append((hoja, n, 'ALTA', 'Lectura', f'"{u["texto"]}": el diámetro no se entiende. No se cuantifica.'))
            continue
        cand = [(abs(total - b['L']), abs(x - u['x']), recto, pata) for x, a, c, ops in V if abs(x - u['x']) < .6 and a - 1 < u['y'] < c + 1 for total, recto, pata in ops]
        q = dict(tipo='R', cant=b['cant'], num=b['num'], sep=None, L=b['L'], corte=b['L'], texto=u['texto'])
        if cand and min(cand)[0] < .08:
            _, _, recto, pata = min(cand)
            q.update(recto=b['L'] - pata, ganchos=int(pata > 0), sobra=pata, opuestos=False)
        elif pie := [(abs(x - u['x']), b['L'] - total) for x, a, c, ops in V if a < y0 + .4 and abs(x - u['x']) < .6 and a - 1 < u['y'] < c + 1 for total, _, pata in ops if not pata and .15 < b['L'] - total < .7]:
            pata = min(pie)[1]                      # las que nacen en la fundación comparten el trazo de la escuadra: su largo es lo que falta
            q.update(recto=b['L'] - pata, ganchos=1, sobra=pata, opuestos=False)
        else:
            mal.append(u['texto'])
        sal.append(q)
    return sal, mal


def _trazos(L):
    """Verticales de más de 1 m con lo que las continúa: escuadra en una punta y empalme corrido al lado -> [(x, y0, y1, [(total, recto, escuadra)])]"""
    V = [(l[0], min(l[1], l[3]), max(l[1], l[3])) for l in L if abs(l[0] - l[2]) < .003 and abs(l[1] - l[3]) > .3]
    H = [(min(l[0], l[2]), max(l[0], l[2]), l[1]) for l in L if abs(l[1] - l[3]) < .003 and .1 < abs(l[0] - l[2]) < .8]
    porx, sal = defaultdict(list), []
    for v in V:
        porx[round(v[0])].append(v)
    pory = defaultdict(list)
    for h in H:
        pory[round(h[2], 1)].append(h)
    for x, a, b in V:
        if b - a < 1:
            continue
        cerca = [w for k in (-1, 0, 1) for w in porx[round(x) + k]]
        sigue = {round(math.hypot(w[0] - x, w[1] - b) + w[2] - w[1], 3) for w in cerca if .02 < abs(w[0] - x) < .15 and .05 < w[1] - b < .3 and w[2] - w[1] < 2.5}
        patas = {round(h[1] - h[0], 3) for y in (a, b) for k in (-.1, 0, .1) for h in pory[round(y + k, 1)] if abs(h[2] - y) < .01 and min(abs(h[0] - x), abs(h[1] - x)) < .01}
        sal.append((x, a, b, [(b - a + s + p, b - a + s, p) for s in {0, *sigue} for p in {0, *patas}]))
    return sal


def _detalles(T, secciones, hoja, al):
    """Estribo y ganchos por juego, en el detalle de cada sección -> {sección: [(cuántos, clase, num, L)]}; y los diámetros que muestra."""
    tit = [(t, tuple(dwg.medida(x) for x in m.groups())) for t in T if (m := re.match(r'COLUMNA\s*:\s*' + SECCION.pattern[len(r'COLUMNA\s*:?\s*'):], t['texto']))]
    piezas, nums = defaultdict(list), defaultdict(set)
    for t in T:
        m, largo = SUELTO.match(t['texto']), None
        barras = re.match(r'(\d+)\s*BARRAS\s*#\s*(\d+)$', t['texto'])
        if not tit or not (m or barras):
            continue
        q, sec = min(tit, key=lambda k: math.hypot(k[0]['x'] - t['x'], k[0]['y'] - t['y']))
        if math.hypot(q['x'] - t['x'], q['y'] - t['y']) > 8:
            continue
        if barras:
            nums[sec].add((int(barras[1]), int(barras[2])))
            continue
        largo = next((float(k[1].replace(',', '.')) for u in sorted(T, key=lambda u: -u['y']) if abs(u['x'] - t['x']) < .4 and 0 < t['y'] - u['y'] < 3 * t['h'] and (k := CORTE.match(u['texto']))), None)
        b = notacion(('' if m[1] else '1 ') + t['texto'] + ' L=1.00m')
        if largo and b and b['num']:
            piezas[sec, id(q)].append((int(m[1] or 1), 'E' if m[2].startswith('EST') and not m[1] else 'G', b['num'], largo))
    sal = {}
    for s in secciones:
        juegos = Counter(tuple(sorted(p)) for (sec, _), p in piezas.items() if sec == s and any(x[1] == 'E' for x in p))
        if juegos:
            sal[s] = juegos.most_common(1)[0][0]
            if len(juegos) > 1:
                al.append((hoja, f'Columna {s[0]:.2f}x{s[1]:.2f}', 'ALTA', 'Coherencia', 'Los detalles de esta sección no traen los mismos estribos y ganchos. Se usa el juego que más se repite.'))
    return sal, nums


def _juego(s, juego, zonas):
    """Cada separación rotulada lleva un juego: un estribo y sus ganchos."""
    a, b = (round(m - 2 * dwg.RECUB, 3) for m in s)
    for c, num, sep, texto in zonas:
        for k, clase, n, L in juego:
            base = dict(cant=c * k, num=n, sep=sep * 100, L=None, corte=L, texto=f'{texto} ({k} {"estribo" if clase == "E" else "gancho"} L={L:.2f})')
            if clase == 'E':
                yield dict(base, tipo='E', a=a, b=b, g=round(L / 2 - a - b, 3))
            else:
                lado = max((x for x in (a, b) if L - x > .1), default=min(a, b))
                yield dict(base, tipo='G', a=lado, b=None, g=round((L - lado) / 2, 3))


def leer_columnas(ruta, hoja, al):
    D = dwg.abrir(ruta)
    T, tit = D['textos'], titulos(D['textos'])[0]
    V, H = _trazos(D['lineas']), [(min(l[0], l[2]), max(l[0], l[2]), l[1]) for l in D['lineas'] if abs(l[1] - l[3]) < .003 and abs(l[0] - l[2]) > .15]
    juegos, detalle = _detalles(T, {s for _, _, s in tit if s}, hoja, al)
    sal, total, mal, usan = [], 0, [], defaultdict(set)
    for t, ejes, s in tit:
        n = 'COL ' + '-'.join(ejes)
        zs = _zonas(D['cotas'], t)
        if not zs or s not in juegos:
            al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó ' + ('la distribución de estribos del alzado' if not zs else 'el detalle de estribos de su sección') + '. No se cuantifica.'))
            continue
        y0, y1 = zs[0][0], zs[-1][1]
        barras, malas = _barras(T, V, t, y0, y1, hoja, n, al)
        total, mal = total + len(barras), mal + [f'{n}: {x}' for x in malas]
        usan[s] |= {b['num'] for b in barras}
        zonas = _contar(zs, _dibujados(H, t, zs), 'columna', al, hoja, n)
        niveles = [u for u in T if t['x'] - 4 < u['x'] < t['x'] and y0 - 1 < u['y'] < y1 + 1 and (m := re.match(r'N\.?\s*P\.?\s*A\.?\s*([+-]?\d+[.,]\d+)', u['texto'])) and not u.update(cota=float(m[1].replace(',', '.')))]
        cotas = [u['cota'] for u in niveles]
        sal.append(dict(hoja=hoja, nombre=n, ejes=ejes, seccion=s, son=len(ejes), barras=barras + list(_juego(s, juegos[s], zonas)), zonas=[z[:3] for z in zonas],
                        cotas=(min(cotas), max(cotas)) if cotas else None))
        if not barras:
            al.append((hoja, n, 'ALTA', 'Lectura', 'El alzado no tiene rótulos de barras verticales legibles. Solo se cuantifican los estribos.'))
    for s, ns in detalle.items():
        if usan[s] and {k for _, k in ns} != usan[s]:
            al.append((hoja, f'Columna {s[0]:.2f}x{s[1]:.2f}', 'ALTA', 'Coherencia', f'Los detalles muestran barras {", ".join(f"#{k}" for k in sorted({k for _, k in ns}))} y los alzados {", ".join(f"#{k}" for k in sorted(usan[s]))}. Se usan los alzados.'))
    if total:
        al.append((hoja, 'Columnas', 'MEDIA' if mal else 'BAJA', 'Coherencia', f'{total - len(mal)} de {total} barras de columna miden en el dibujo lo que dice su rótulo.' + (f' Estas no: {"; ".join(mal[:20])}. Se usa el rótulo.' if mal else '')))
    _ubicar(sal, T, 'Columnas', hoja, al)
    return sal


def leer_pilas(ruta, hoja, al):
    D = dwg.abrir(ruta)
    T, tit = D['textos'], titulos(D['textos'])[1]
    V, H = _trazos(D['lineas']), [(min(l[0], l[2]), max(l[0], l[2]), l[1]) for l in D['lineas'] if abs(l[1] - l[3]) < .003 and abs(l[0] - l[2]) > .15]
    aro = next((float(m[1].replace(',', '.')) for t in T if t['texto'].startswith('ARO') and (m := CORTE.match(t['texto']))), None)
    resto = next((b for t in T if t['texto'].upper().endswith('EL RESTO') and (b := notacion(re.sub(r'(?i)\s*EL RESTO$', '', t['texto'])))), None)
    sal, total, mal, vistas = [], 0, [], {}
    for t, ejes, _ in sorted(tit, key=lambda k: len(k[1])):
        n, zs = 'PILA ' + '-'.join(ejes), _zonas(D['cotas'], t)
        if not zs or not aro:
            al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó ' + ('la distribución de aros' if not zs else 'la longitud del aro ("ARO LONG.=")') + '. No se cuantifica.'))
            continue
        y0, y1 = zs[0][0], zs[-1][1]
        barras, malas = _barras(T, V, t, y0, y1, hoja, n, al)
        total, mal = total + len(barras), mal + [f'{n}: {x}' for x in malas]
        propias = []
        zonas = _contar(zs, _dibujados(H, t, zs), 'pila', propias, hoja, n)
        medidas = {k: next((c[6] for c in D['cotas'] if re.match(rf'Ø\s*{k}\s*=\s*<>', c[7]) and t['x'] - 3 < c[0] < t['x'] + 2 and abs(c[1] - y0) < 2), None) for k in 'fc'}
        fuste = medidas['f'] or next((c[6] for c in D['cotas'] if re.match(r'Ø\s*f\s*=\s*<>', c[7])), None)
        if not fuste:
            al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó el diámetro del fuste. No se cuantifica.'))
            continue
        diam = fuste - .16
        sobra = aro - math.pi * diam
        g = GANCHO_ESTRIBO_PILA if sobra > 2 * GANCHO_ESTRIBO_PILA else 0
        aros = [dict(tipo='C', cant=c, num=k, sep=sep * 100, L=None, a=diam, b=round(max(sobra - 2 * g, 0), 3), g=g, corte=aro, texto=f'{s} (aro L={aro:.2f})') for c, k, sep, s in zonas]
        firma = sorted((b['tipo'], b['cant'], b['num'], b['corte']) for b in barras + aros)
        nuevos = [e for e in ejes if e not in vistas]
        if any(vistas[e] != firma for e in ejes if e in vistas):
            al.append((hoja, n, 'ALTA', 'Coherencia', f'La pila {", ".join(e for e in ejes if e in vistas)} tiene dos despieces distintos. Se cuenta una vez, con el que la nombra sola.'))
        vistas.update({e: firma for e in nuevos})
        if nuevos:
            sal.append(dict(hoja=hoja, nombre='PILA ' + '-'.join(nuevos), ejes=nuevos, son=len(nuevos), barras=barras + aros, fuste=fuste, avisos=propias, alto=y1 - y0))
    iguales = {}
    for v in sal:                                       # las pilas con el mismo acero van en un solo elemento
        iguales.setdefault(str(vistas[v['ejes'][0]]), []).append(v)
    sal = [dict(g[0], ejes=(e := sorted(x for v in g for x in v['ejes'])), son=len(e), nombre=f'PILA {"-".join(e)}' if len(e) < 5 else f'PILA {e[0]} a {e[-1]} ({len(e)})') for g in iguales.values()]
    al += [(hoja, v['nombre'], *a[2:]) for v in sal for a in v.pop('avisos')]
    if sal and resto and resto['sep'] and (seps := {b['sep'] for v in sal for b in v['barras'] if b['tipo'] == 'C'}) and round(resto['sep'], 1) not in {round(x, 1) for x in seps}:
        al.append((hoja, 'Pilas', 'ALTA', 'Coherencia', f'El detalle pide aros cada {resto["sep"]:.0f} cm en el resto de la pila y los alzados, cada {max(seps):.0f} cm. Se usan los alzados, que llevan menos acero; confirmar con el diseñador.' if resto['sep'] < max(seps) else f'El detalle pide aros cada {resto["sep"]:.0f} cm en el resto de la pila y los alzados, cada {max(seps):.0f} cm. Se usan los alzados.'))
    if total:
        al.append((hoja, 'Pilas', 'MEDIA' if mal else 'BAJA', 'Coherencia', f'{total - len(mal)} de {total} barras de pila miden en el dibujo lo que dice su rótulo.' + (f' Estas no: {"; ".join(mal[:20])}. Se usa el rótulo.' if mal else '')))
    if n := sum(bool(re.match(r'(?:DETALLE DE )?DADO', t['texto'])) for t in T):
        al.append((hoja, 'Dados', 'ALTA', 'Alcance', 'Los dados de las pilas y los anillos de excavación tienen detalle en el DWG y todavía no se cuantifican.'))
    _ubicar(sal, T, 'Pilas', hoja, al)
    return sal


def _ubicar(sal, T, clase, hoja, al):
    """Los ejes del despiece contra los nombres de la planta de columnas: cada columna baja a su pila."""
    planta = Counter(m[1] for t in T if (m := EJE.match(t['texto'])))
    tiene = Counter(e for v in sal for e in v['ejes'])
    if sal and planta:
        if falta := sorted(set(planta) - set(tiene)):
            al.append((hoja, clase, 'ALTA', 'Alcance', f'Están en planta y no tienen despiece: {", ".join(falta)}. No se cuantifican.'))
        if sobra := sorted(set(tiene) - set(planta)):
            al.append((hoja, clase, 'ALTA', 'Coherencia', f'Tienen despiece y no están en planta: {", ".join(sobra)}. Se cuantifican.'))
    if rep := sorted(e for e, k in tiene.items() if k > 1):
        al.append((hoja, clase, 'ALTA', 'Coherencia', f'Figuran en más de un alzado: {", ".join(rep)}. Quedan sumadas las dos veces; revisar.'))


def contra_modelo(vs, M, al):
    """Metros de columna por sección: el despiece da la altura entre su primer y su último nivel; el modelo, volumen / sección."""
    plano, cuantas, mod = Counter(), Counter(), Counter()
    for v in vs:
        if v.get('lector') == 'dwg_columnas' and v['cotas']:
            k = tuple(sorted(v['seccion']))
            plano[k] += (v['cotas'][1] - v['cotas'][0]) * v['son']
            cuantas[k] += v['son']
    if not plano:
        return []
    esc, sin = ifc._escala(M), 0
    for e in M.ids('IFCCOLUMN'):
        nombre = f'{M[e][2] or ""} {M[e][4] or ""}'
        m = re.search(r'(\d?[.,]\d+|\d{2,3})\s*(?:m|cm)?\s*[xX]\s*(\d?[.,]\d+|\d{2,3})', nombre)
        try:
            s = tuple(sorted(dwg.medida(x) for x in m.groups()))
            mod[s] += ifc.volumen(M, e)[0] * esc ** 3 / s[0] / s[1]
        except (ValueError, AttributeError):
            sin += 1
    if sin:
        al.append(('Modelo', 'Columnas', 'MEDIA', 'Modelo', f'{sin} columnas del modelo no dicen su sección o no se pueden medir: no entran en el contraste.'))
    filas = [dict(seccion=s, son=cuantas[s], plano=plano[s], modelo=mod[s], otra=abs(plano[s] - mod[s]) > max(1, .05 * plano[s])) for s in sorted(set(plano) | set(mod))]
    if mal := [f'{f["seccion"][0]:.2f}x{f["seccion"][1]:.2f} ({f["plano"]:.1f} m y {f["modelo"]:.1f} m)' for f in filas if f['otra']]:
        al.append(('Modelo', 'Columnas', 'ALTA', 'Coherencia', f'La altura total de columnas no es la misma en el despiece y en el modelo: {"; ".join(mal)}.'))
    return filas
