"""Vigas dibujadas en un DWG (ya aplanado por dwg.js): título con nombre, sección y pisos a la izquierda del alzado,
barras a escala con su rótulo y zonas de estribos. Las coordenadas están en metros, con y hacia arriba."""
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache

from lector import NUM, notacion
from vigas import L_COMERCIAL

NOMBRE = re.compile(r"V[A-Z]{0,2}\s?-\s?\w+['´`\"]*$")
SECCION = re.compile(r'\(?(\d?[.,]\d+|\d{2,3})\s*[xX]\s*(\d?[.,]\d+|\d{2,3})\s*(?:m|cm)?\.?\)?$')
EN_PLANTA = re.compile(r"(V[A-Z]{0,2}\s?-\s?\w+['´`\"]*)\s*\(?(\d?[.,]\d+)\s*[xX]\s*(\d?[.,]\d+)\)?$")
RECUB = .04
DOBLE, TERRAZA, CUBIERTA = 1.5, 98, 99
NOMBRE_PISO = {0: 'cimentación', DOBLE: 'doble altura', TERRAZA: 'terraza', CUBIERTA: 'cubierta'}


@lru_cache(maxsize=2)
def abrir(ruta):
    """-> dibujo en metros. La unidad declarada en el DWG suele estar mal: manda la altura de los rótulos de refuerzo."""
    with open(ruta, encoding='utf-8') as f:
        d = json.load(f)
    T = []
    for s, x, y, h, g, capa in d['textos']:
        for i, r in enumerate(re.split(r'\n(?!\s*(?:@|c/|cada))', s)):      # "12 EST 3/8" / "@ 0.10" es un solo rótulo
            if r := re.sub(r'\s+', ' ', r).strip():
                T.append(dict(texto=r, x=x, y=y - i * 1.6 * h, h=h, giro=g))
    k = _escala(T)
    for t in T:
        t.update(x=t['x'] * k, y=t['y'] * k, h=t['h'] * k)
    vistos = {(t['texto'], round(t['x'], 2), round(t['y'], 2)): t for t in reversed(T)}
    return dict(textos=list(vistos.values())[::-1], lineas=[[*(c * k for c in l[:4]), l[4]] for l in d['lineas']],
                cotas=[[*(c * k for c in q[:7]), q[7]] for q in d.get('cotas', ())], sin_leer=d.get('sinLeer') or {})


def _escala(T):
    hs = sorted(t['h'] for t in T if notacion(t['texto']))
    h = hs[len(hs) // 2] if hs else .1
    k = next((k for k in (1., .01, .001) if .04 <= h * k <= .7), None)
    if not k:
        raise ValueError(f'no se reconoce la unidad del dibujo: los rótulos de refuerzo miden {h:g}. El despiece debe estar en el espacio modelo')
    return k


def medida(s):
    v = float(s.replace(',', '.'))
    return v / 100 if v > 5 else v


def _seccion(m):
    return round(medida(m[1]), 3), round(medida(m[2]), 3)


def pisos(rotulos, ultimo):
    """["NIVEL 5 A 12"] -> [5..12]; ["PISO 5", "PISO 6"] -> [5, 6]; ["NIVEL 5 A", "TERRAZA"] -> 5 al último y terraza."""
    s = ' '.join(rotulos).upper()
    sal = set()
    abierto = re.search(r'(\d+)\s*(?:A|-)\s*(TERRAZA|CUBIERTA)', s)
    if abierto:
        sal |= set(range(int(abierto[1]), ultimo + 1))
        s = s.replace(abierto[0], abierto[2])
    for m in re.finditer(r'(?:PISOS?|NIVEL(?:ES)?)\s*(\d+)(?:\s*(A|-|AL|Y|,)\s*(?:(?:PISO|NIVEL)\s*)?(\d+))?', s):
        a, b = int(m[1]), int(m[3] or m[1])
        sal |= {a, b} if m[2] in ('Y', ',') else set(range(a, b + 1))
    if 'TERRAZA' in s:
        sal.add(TERRAZA)
    if 'CUBIERTA' in s:
        sal.add(CUBIERTA)
    if 'DOBLE ALTURA' in s:
        sal.add(DOBLE)
    if re.search('CIMENTA|FUNDACI|SOTANO', s):
        sal.add(0)
    return sorted(sal)


def _titulos(T):
    """Nombres apilados que comparten la sección escrita debajo -> un solo despiece para varias vigas."""
    cand = sorted((t for t in T if NOMBRE.match(t['texto']) and t['giro'] < 1), key=lambda t: (-t['y'], t['x']))
    grupos, usados = [], set()
    for t in cand:
        if id(t) in usados:
            continue
        g = [t]
        while (s := next((u for u in cand if abs(u['x'] - t['x']) < t['h'] and 0 < g[-1]['y'] - u['y'] < 2.2 * t['h']), None)):
            g.append(s)
        h, y = t['h'], g[-1]['y']
        bajo = sorted((u for u in T if u['giro'] < 1 and abs(u['x'] - t['x']) < 2 * h and 0 < y - u['y'] < 7.5 * h), key=lambda u: -u['y'])
        if bajo and (m := SECCION.match(bajo[0]['texto'])):
            usados |= {id(u) for u in g}
            grupos.append(dict(nombres=[re.sub(r'\s', '', u['texto']) for u in g], x=t['x'], y=y, h=h, seccion=_seccion(m), piso=[u['texto'] for u in bajo[1:]]))
    return grupos


def es_vigas(ruta):
    return len(_titulos(abrir(ruta)['textos'])) > 0


def _estribos_tipo(T):
    """Longitud del estribo en los detalles de sección ("VIGA : 0.40x0.45m", "EST 3/8"", "L=1.53m") -> {(sección, num): L}"""
    votos = defaultdict(Counter)
    for t in T:
        m = re.match(r'VIGA\s*:?\s*(\d.+)', t['texto'])
        s = m and SECCION.match(m[1])
        if not s:
            continue
        cand = []
        for u in T:
            if abs(u['x'] - t['x']) < 14 * t['h'] and -1 < (u['y'] - t['y']) / t['h'] < 14 and re.match(r'EST\w*\.?\s*[Ø∅Φφ#]', u['texto']):
                largo = next((w['texto'] for w in T if w is not u and abs(w['x'] - u['x']) < 3 * u['h'] and 0 <= u['y'] - w['y'] < 2.5 * u['h'] and re.match(r'L\s*=', w['texto'])), '')
                b = notacion(f'1 {u["texto"]} {largo}')
                if b and b['L'] and b['num']:
                    cand.append((abs(u['x'] - t['x']) + abs(u['y'] - t['y']), b['num'], b['L']))
        if cand:
            _, num, L = min(cand)
            if .05 <= _gancho(_seccion(s), L) <= .2:      # un detalle copiado de otra sección no sirve
                votos[_seccion(s), num][L] += 1
    return {k: c.most_common(1)[0][0] for k, c in votos.items()}


def vigas_en_planta(T):
    """{(piso, viga): [secciones]} con los rótulos "V-1 (0.40x0.45)"; el piso sale del título "PLANTA ..." de abajo."""
    tit = []
    for t in T:
        if t['texto'].upper().startswith('PLANTA') and t['giro'] < 1:
            debajo = [u['texto'] for u in T if u is not t and abs(u['x'] - t['x']) < 2 * t['h'] and 0 < t['y'] - u['y'] < 2.5 * t['h'] and not u['texto'].upper().startswith('ESC')]
            if ps := pisos([t['texto'], *debajo], 0):
                tit.append((t, ps))
    sal = defaultdict(list)
    for t in T:
        if m := EN_PLANTA.match(t['texto']):
            cand = [q for q in tit if 0 < t['y'] - q[0]['y'] < 300 * t['h'] and abs(q[0]['x'] - t['x']) < 150 * t['h']]
            if cand:
                for p in min(cand, key=lambda q: abs(q[0]['x'] - t['x']))[1]:
                    sal[p, re.sub(r'\s', '', m[1])].append((round(medida(m[2]), 3), round(medida(m[3]), 3)))
    return sal


def _alzado(g, grupos, V):
    """Franja del alzado: los estribos son muchos verticales iguales a la derecha del título. -> (x0, x1, y0, y1) o None"""
    x, y, h = g['x'], g['y'], g['h']
    tope = min((o['x'] for o in grupos if o['x'] > x + 5 * h and abs(o['y'] - y) < 5 * h), default=x + 200 * h)
    cerca = [v for v in V if x < v[0] < tope and v[1] < y - h < v[2] and .4 < v[2] - v[1] < 3]
    c = Counter((round(v[1], 1), round(v[2], 1)) for v in cerca if v[0] < x + 40 * h)
    if not c or max(c.values()) < 5:
        return None
    k = max(c, key=c.get)
    xs = sorted(v[0] for v in cerca if abs(v[1] - k[0]) < .11 and abs(v[2] - k[1]) < .11)
    x1 = xs[0]
    for q in xs:
        if q - x1 > 2:      # hasta dos metros sin estribos es el ancho de un apoyo
            break
        x1 = q
    return xs[0], x1, k[0], k[1], tope


def _dibujadas(H, V, c):
    """Barras del alzado: trazo horizontal con los remates verticales cortos en sus puntas -> [(y, a, b, largo de escuadras, lados)]"""
    x0, x1, y0, y1, tope = c
    vs = [v for v in V if x0 - 2 < v[0] < x1 + 2 and y0 - .3 < v[1] and v[2] < y1 + .3 and .05 < v[2] - v[1] < .75]
    sal = {}
    for (a, ya), (b, yb) in H:
        y = (ya + yb) / 2
        if not (y0 - .15 < y < y1 + .15 and a < x1 and b > x0 and a > x0 - 2 and b < x1 + 2):
            continue
        lados, pata = [0, 0], [0., 0.]
        for i, (p, q) in enumerate(((a, ya), (b, yb))):
            for x, v0, v1 in vs:
                if abs(x - p) < .006 and min(abs(v0 - q), abs(v1 - q)) < .006:
                    lados[i], pata[i] = (1 if abs(v0 - q) < .006 else -1), v1 - v0
        sal[round(y, 3), round(a, 2), round(b, 2)] = (y, a, b, sum(pata), lados)
    return list(sal.values())


def leer_plano(ruta, hoja, al):
    D = abrir(ruta)
    T, grupos = D['textos'], _titulos(D['textos'])
    tipo, usados, sal = _estribos_tipo(T), set(), []
    ultimo = max((p for g in grupos for p in pisos(g['piso'], 0) if p < TERRAZA), default=0)
    rotulos = [(t, b) for t in T if t['giro'] < 1 and (b := notacion(t['texto']))]
    H = [(*sorted(((l[0], l[1]), (l[2], l[3]))),) for l in D['lineas'] if abs(l[0] - l[2]) > .25 and abs(l[1] - l[3]) < .004 + .003 * abs(l[0] - l[2])]      # hay vigas dibujadas con un leve giro
    V = [(l[0], min(l[1], l[3]), max(l[1], l[3])) for l in D['lineas'] if abs(l[0] - l[2]) < .01 and abs(l[1] - l[3]) > .05]
    cajas = [(g, c) for g in grupos if (c := _alzado(g, grupos, V))]
    por_grupo = defaultdict(list)
    for t, b in rotulos:
        h, cand = t['h'], []
        for g, (x0, x1, y0, y1, tope) in cajas:
            if max(g['x'], x0 - 1.5) < t['x'] < min(x1 + .8, tope):
                if b['tipo'] == 'E' and y0 - 6 * h < t['y'] < y0 + 2 * h:
                    cand.append((abs(y0 - t['y']), id(g)))
                elif b['tipo'] != 'E' and y0 - h < t['y'] < y1 + 2 * h:
                    cand.append((0, id(g)))
        if cand:
            por_grupo[min(cand)[1]].append((t, b))
    for g, caja in cajas:
        suyos = por_grupo[id(g)]
        if not suyos:
            continue
        h, (x0, x1, *_) = g['h'], caja
        nivel = pisos(g['piso'], ultimo)
        n = ' / '.join(g['nombres'])
        v = dict(hoja=hoja, nombre=n, nombres=g['nombres'], seccion=g['seccion'], pisos=nivel, rotulo_piso=' '.join(g['piso']), largo=x1 - x0, barras=[], zonas=[], x=g['x'], y=g['y'], son=1)
        dib = _dibujadas(H, V, caja)
        pares = sorted(((abs(d[2] - d[1] + d[3] - b['L']) + .1 * abs(d[0] - t['y']) + (0 if d[1] - .5 < t['x'] < d[2] else 5), i, j)
                        for i, (t, b) in enumerate(suyos) if b['tipo'] == 'R' and b['L'] for j, d in enumerate(dib) if abs(d[0] - t['y']) < 3 * h), key=lambda p: p[0])
        de, ocup = {}, set()
        for c, i, j in pares:
            if i not in de and j not in ocup and c < .3 and abs(dib[j][2] - dib[j][1] + dib[j][3] - suyos[i][1]['L']) < .08:
                de[i] = dib[j]
                ocup.add(j)
        for i, (t, b) in enumerate(suyos):
            usados.add(id(t))
            if b['tipo'] == 'R' and b['L'] and b['num']:
                q = dict(tipo='R', cant=b['cant'], num=b['num'], sep=None, L=b['L'], corte=b['L'], texto=t['texto'])
                if i in de:
                    _, a, c, pata, lados = de[i]
                    q.update(recto=c - a, ganchos=sum(map(abs, lados)), sobra=b['L'] - (c - a), opuestos=lados[0] * lados[1] < 0)
                    if q['ganchos'] == 0:
                        q['sobra'] = 0
                v['barras'].append(q)
            elif b['tipo'] == 'E' and b['sep'] and b['num']:
                v['zonas'].append((b['cant'], b['num'], b['sep'] / 100, t['x'], t['texto']))
            else:
                al.append((hoja, n, 'ALTA', 'Lectura', f'"{t["texto"]}" ({v["rotulo_piso"]}): no se entiende. No se cuantifica.'))
        v['zonas'].sort(key=lambda z: z[3])
        _estribos(v, tipo)
        sal.append(v)
    sueltos = Counter(t['texto'] for t, _ in rotulos if id(t) not in usados)
    if sueltos:
        al.append((hoja, 'Detalles', 'MEDIA', 'Alcance', f'{sum(sueltos.values())} rótulos de refuerzo están fuera de los alzados de vigas y no se cuantifican: {"; ".join(k for k, _ in sueltos.most_common(12))}.'))
    if n := D['sin_leer'].get('ACAD_TABLE'):
        al.append((hoja, 'Tablas', 'MEDIA', 'Lectura', f'El DWG tiene {n} tablas que no se leen.'))
    return _repartir(sal, vigas_en_planta(T), hoja, al)


def _gancho(seccion, L):
    return round(L / 2 - sum(seccion) + 4 * RECUB, 3)


def _estribos(v, tipo):
    """Zonas "11 EST 3/8 @ 0.10" -> estribos de la sección, con la longitud del detalle o, si falta, estimada."""
    a, b = (round(m - 2 * RECUB, 3) for m in v['seccion'])
    for cant, num, sep, _, texto in v['zonas']:
        L = tipo.get((v['seccion'], num))
        g = _gancho(v['seccion'], L) if L else .08
        if not L:
            v['estribo_estimado'] = True
        v['barras'].append(dict(tipo='E', cant=cant, num=num, sep=sep * 100, L=None, a=a, b=b, g=g, corte=round(2 * (a + b + g), 3), texto=texto))
    v['zonas'] = [z[:3] for z in v['zonas']]


def nombra(ps):
    """[5, 6, 7, 98] -> "pisos 5 a 7, terraza"."""
    n, sal, i = [p for p in ps if p not in NOMBRE_PISO], [], 0
    while i < len(n):
        j = i
        while j + 1 < len(n) and n[j + 1] == n[j] + 1:
            j += 1
        sal.append(str(n[i]) if i == j else f'{n[i]} a {n[j]}')
        i = j + 1
    return ', '.join((['piso ' + sal[0] if len(n) == 1 else 'pisos ' + ', '.join(sal)] if n else []) + [NOMBRE_PISO[p] for p in ps if p in NOMBRE_PISO])


def _firma(v):
    return sorted((b['tipo'], b['num'], b['cant'], b['corte']) for b in v['barras'])


def _kilos(v):
    return sum(b['cant'] * b['corte'] * NUM[b['num']][1] for b in v['barras'])


def _coinciden(v):
    """Parte de las barras rotuladas que mide lo mismo en el dibujo."""
    R = [b for b in v['barras'] if b['tipo'] == 'R']
    return round(sum('recto' in b for b in R) / len(R), 1) if R else 0


def _repartir(vs, planta, hoja, al):
    """Cada viga se cuenta una vez por piso, aunque el DWG repita su despiece en varias planchas, y se cruza con las plantas."""
    # "NIVEL 5-10" junto a "NIVEL 6-9" de la misma viga: son los pisos 5 y 10, no del 5 al 10
    for v in vs:
        if (m := re.search(r'(?:PISOS?|NIVEL(?:ES)?)\s*(\d+)\s*-\s*(\d+)', v['rotulo_piso'].upper())) and int(m[2]) - int(m[1]) > 1:
            dentro = list(range(int(m[1]) + 1, int(m[2])))
            if any(w is not v and set(w['nombres']) & set(v['nombres']) and w['seccion'] == v['seccion'] and dentro == w['pisos'] for w in vs):
                v['pisos'] = [int(m[1]), int(m[2])]
                al.append((hoja, v['nombre'], 'REVISAR', 'Coherencia', f'"{v["rotulo_piso"]}" se tomó como los pisos {m[1]} y {m[2]}, porque otro despiece cubre los del medio.'))
    veces, dup = defaultdict(list), {}
    for v in vs:
        for n in v['nombres']:
            for p in v['pisos']:
                veces[n, v['seccion'], p].append(v)
    cuenta = defaultdict(list)
    for (n, sec, p), l in veces.items():
        w = max(l, key=lambda v: (_coinciden(v), _kilos(v)))      # manda el que coincide con su dibujo y, después, el más pesado
        cuenta[id(w)].append((n, p))
        if any(_firma(v) != _firma(w) for v in l):
            dup.setdefault((n, sec, tuple(sorted(round(_kilos(v)) for v in l)), round(_kilos(w))), []).append(p)
    for (n, sec, ks, k), ps in dup.items():
        al.append((hoja, n, 'ALTA', 'Coherencia', f'Tiene {len(ks)} despieces distintos para {nombra(sorted(ps))} ({", ".join(map(str, ks))} kg por viga). Se cuenta una sola vez, con el de {k} kg; confirmar cuál está vigente.'))
    for v in vs:
        if v['pisos']:
            continue
        for n in v['nombres']:      # "VIGUETA TIPICA": va donde la planta la muestra y ningún otro despiece la cubre
            cuenta[id(v)] += [(n, p) for (p, m), secs in planta.items() if m in (n, n.replace('VT-', 'V-')) and v['seccion'] in secs and (n, v['seccion'], p) not in veces]
        ps = sorted({p for _, p in cuenta[id(v)]})
        al.append((hoja, v['nombre'], 'MEDIA' if ps else 'ALTA', 'Alcance', f'El despiece no dice en qué piso va ("{v["rotulo_piso"] or "sin rótulo"}"). ' + (f'Se contó donde la planta la muestra: {nombra(ps)}.' if ps else 'Tampoco aparece en las plantas; se cuantifica UNA.')))
    sal = []
    for v in vs:
        c = cuenta[id(v)]
        if not c and v['pisos']:
            continue                                    # repetida: ya se contó en otra plancha
        v['son'], v['pisos'] = len(c) or 1, [p for _, p in c]      # un piso por viga contada
        v['nombre'] = f'{v["nombre"].replace(" ", "")} {nombra(sorted({p for _, p in c}))}'.strip()
        v['aerea'] = 0 not in v['pisos']
        sal.append(v)
        _revisar(v, hoja, al)
    sal.sort(key=lambda v: (min((p for _, p in cuenta[id(v)]), default=100), [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', v['nombre'])]))
    if mal := [f'{v["nombre"]}: {", ".join(b["texto"] for b in v["barras"] if b["tipo"] == "R" and "recto" not in b)}' for v in sal if any(b['tipo'] == 'R' and 'recto' not in b for b in v['barras'])]:
        R = [b for v in sal for b in v['barras'] if b['tipo'] == 'R']
        al.append((hoja, 'Vigas', 'MEDIA', 'Coherencia', f'{sum("recto" in b for b in R)} de {len(R)} barras miden en el dibujo lo que dice su rótulo. Estas no: {"; ".join(mal)}. Se usa la L; falta confirmar forma y ganchos.'))
    if est := sorted({'{:.2f}x{:.2f}'.format(*v['seccion']) for v in sal if v.get('estribo_estimado')}):
        al.append((hoja, ', '.join(est), 'MEDIA', 'Alcance', 'El DWG no trae el detalle del estribo de esta sección: su longitud se ESTIMA con 4 cm de recubrimiento y ganchos de 8 cm.'))
    _contra_planta({(p, n, v['seccion']) for v in vs for n, p in cuenta[id(v)]}, planta, hoja, al)
    return sal


def _contra_planta(tiene, planta, hoja, al):
    """tiene: {(piso, viga, sección)} con despiece. La planta suele llamar V-B' o V-7' a la que el despiece llama V-B o VT-7'."""
    if not planta:
        al.append((hoja, 'Vigas', 'MEDIA', 'Alcance', 'No se encontraron las vigas en planta: cada despiece se cuenta una vez por piso rotulado, sin comprobarlo.'))
        return
    pide = {(p, n, s) for (p, n), secs in planta.items() for s in secs}
    sin, sobra = pide - tiene, {k for k in tiene - pide if any(p == k[0] for p, _ in planta)}
    falta, secc = defaultdict(set), defaultdict(set)
    for p, n, s in sorted(sin):
        alias = {re.sub(r"['´`\"]+$", '', n), n.replace('V-', 'VT-')}
        if k := next((k for k in sobra if k[0] == p and k[1] in alias and k[2] == s), None):
            sobra.discard(k)
        elif k := next((k for k in sobra if k[:2] == (p, n)), None):
            sobra.discard(k)
            secc[n, k[2], s].add(p)
        else:
            falta[n].add(p)
    lista = lambda d: '; '.join(f'{n} {nombra(sorted(ps))}' for n, ps in sorted(d.items()))
    if secc:
        al.append((hoja, 'Vigas', 'ALTA', 'Coherencia', 'Sección distinta entre despiece y planta: ' + '; '.join(
            '{} {} (despiece {:.2f}x{:.2f}, planta {:.2f}x{:.2f})'.format(n, nombra(sorted(ps)), *a, *b) for (n, a, b), ps in sorted(secc.items())) + '. Se usa la del despiece.'))
    if falta:
        al.append((hoja, 'Vigas', 'ALTA', 'Alcance', f'Aparecen en planta y no tienen despiece: {lista(falta)}. No se cuantifican.'))
    if sobra:
        d = defaultdict(set)
        for p, n, _ in sobra:
            d[n].add(p)
        al.append((hoja, 'Vigas', 'MEDIA', 'Coherencia', f'Tienen despiece y no aparecen en la planta de ese piso: {lista(d)}. Se cuantifican.'))


def _revisar(v, hoja, al):
    n, R = v['nombre'], [b for b in v['barras'] if b['tipo'] == 'R']
    if not R:
        al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó ninguna barra longitudinal.'))
    if not v['zonas']:
        al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó la cantidad de estribos. No se cuantifica el refuerzo transversal.'))
    for b in R:
        if b['L'] > L_COMERCIAL:
            al.append((hoja, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": supera la barra comercial de 12 m.'))
        if (g := b.get('ganchos')) and not .05 < b['sobra'] / g < .8:
            b.update(ganchos=0, sobra=0)
            al.append((hoja, n, 'MEDIA', 'Coherencia', f'"{b["texto"]}": las escuadras dibujadas no cuadran con la L. Se toma recta.'))
    cubre = sum(c * s for c, _, s in v['zonas'])
    if v['zonas'] and cubre > v['largo'] + .6:
        al.append((hoja, n, 'ALTA', 'Coherencia', f'Los estribos rotulados cubren {cubre:.2f} m y el tramo dibujado mide {v["largo"]:.2f} m. Se usa lo rotulado.'))
