"""Refuerzo complementario: detalles genéricos que el plano dibuja una vez y valen para todos los bordes o uniones, refuerzo adicional de losa y vigas de borde (V-T) con un detalle único.
El plano da la barra y la separación; el modelo IFC o la planta dicen en cuántos metros va."""
import math
import re
import unicodedata
from collections import Counter

import ifc
import losas_base
from cimentacion import _piezas, traslapo
from lector import NUM, abrir, notacion
from vigas import GANCHO_90, GANCHO_EST

ROTULO = re.compile(r'(\d*)#(\d+)\.(\d{2,3})\s*[-_.]\s*(\d?\.\d+)\s*c/?c')      # "1#3.070-0.30c/c": cantidad, barra, L en cm, separación
PASO, FUERA, UNION = .05, .10, .30                       # muestreo sobre el muro; distancia a la cara; huecos menores no parten un borde
ALAMBRE = 55                                             # clave de lector.NUM para el grafil de 5,5 mm


def _norma(s):
    return unicodedata.normalize('NFD', s.upper()).encode('ascii', 'ignore').decode()


# --- Lo que piden los planos ---

def detalles(ruta, hoja):
    """Detalles genéricos de una hoja -> {'placa' | 'cubierta' | 'muro': dict(hoja, barras: [(cant, num, L, sep, texto)], ...)}"""
    sal = {}
    for _, _, T in abrir(ruta):
        rot = [(t, m) for t in T if (m := ROTULO.search(t['texto']))]
        for clave, pat in (('placa', r'PLACA\s*-\s*MURO'), ('muro', r'MURO\s*-\s*MURO'), ('cubierta', r'VINCULACION.*MUROS')):
            for tit in (t for t in T if re.search(pat, _norma(t['texto']))):
                # los rótulos del detalle están encima de su título
                cerca = [(t, m) for t, m in rot if 0 < tit['y'] - t['y'] < 140 and abs(t['x'] - tit['x']) < 260
                         and min((s for s in T if s['y'] > t['y'] and s['y'] - t['y'] < 140 and _norma(s['texto']).startswith('DETALLE')), key=lambda s: math.hypot(s['x'] - t['x'], s['y'] - t['y']), default=tit)['y'] >= tit['y'] - 40]
                if clave != 'muro':
                    cerca = sorted(cerca, key=lambda c: abs(c[0]['x'] - tit['x']))[:1]
                if cerca and clave not in sal:
                    sal[clave] = dict(hoja=hoja, barras=[(int(m[1] or 1), int(m[2]), int(m[3]) / 100, float(m[4]), t['texto']) for t, m in cerca])
    return sal


def _colores(p):
    """Trazos de refuerzo: con color propio (ni negro ni gris)."""
    return [l for l in p.lines if isinstance(l['stroking_color'], (tuple, list)) and len(l['stroking_color']) == 3 and max(l['stroking_color']) - min(l['stroking_color']) > .3]


def adicional(ruta, hoja, al):
    """Barras "Ref. Sup. 2#3 L=1.00m" y grafiles sueltos dibujados en la planta de una losa. -> barras de un piso; [] si la hoja no trae."""
    sal = []
    for _, p, T in abrir(ruta):
        marcas = [t for t in T if re.match(r'REF\.? *(ADIC\.? *)?(SUP|INF)', _norma(t['texto']))]
        if not marcas:
            continue
        k = losas_base._pt_por_metro(T)
        trazos = [(math.hypot(l['x1'] - l['x0'], l['bottom'] - l['top']), l) for l in _colores(p)]
        inclinados = [(L, l) for L, l in trazos if abs(l['x1'] - l['x0']) > .2 * L and abs(l['bottom'] - l['top']) > .2 * L]
        usados, faltan, distintas = set(), Counter(), set()
        for m in marcas:
            cara = 'superior' if 'SUP' in _norma(m['texto']) else 'inferior'
            junto = [t for t in T if t is not m and t['h'] == m['h'] and math.hypot(t['x'] - m['x'], t['y'] - m['y']) < 14]
            textos = [m['texto']] + [t['texto'] for t in junto]
            b = next((q for s in textos if (q := notacion(s)) and q['tipo'] == 'R' and q['L'] and q['num']), None)
            if b:
                sal.append(dict(tipo='R', num=b['num'], cant=b['cant'], sep=None, L=b['L'], corte=b['L'], texto=f'Refuerzo {cara} {b["cant"]}#{b["num"]} L={b["L"]:.2f}'))
                if k and not sum(abs(L / k / b['L'] - 1) < .1 for L, l in trazos if math.hypot((l['x0'] + l['x1']) / 2 - m['x'], (l['top'] + l['bottom']) / 2 - m['y']) < 110) >= b['cant']:
                    distintas.add(f'{b["cant"]}#{b["num"]} L={b["L"]:.2f}')
                continue
            s = _norma(' '.join(textos))
            g = re.search(r'5[.,]5\s*MM\s*-?\s*C/\s*(\d?[.,]\d+)', s)
            if not g or 'GRAFIL' not in s or not k:
                faltan[' '.join(textos)] += 1
                continue
            sep, L = float(g[1].replace(',', '.')), re.search(r'L\s*=\s*(\d+[.,]\d+)', s)
            if L:                                       # rótulo a lo largo de una flecha: va de la primera a la última barra dibujada
                L = float(L[1].replace(',', '.'))
                a, c, lo, hi = ('x', 'y', 'top', 'x0') if not m['h'] else ('y', 'x', 'x0', 'top')
                filas = [l[lo] for q, l in trazos if abs(q / k / L - 1) < .06 and abs(l['bottom'] - l['top'] if not m['h'] else l['x1'] - l['x0']) < 1 and 0 <= l[hi] - m[a] < .8 * k]
                antes, despues = [f for f in filas if f < m[c]], [f for f in filas if f > m[c]]
                if not antes or not despues:
                    faltan[' '.join(textos)] += 1
                    continue
                largo = (min(despues) - max(antes)) / k
                sal.append(dict(tipo='R', num=ALAMBRE, cant=math.floor(largo / sep + .01) + 1, sep=sep * 100, L=L, corte=L, texto=f'Grafil {cara} 5.5 mm c/{sep:.2f} L={L:.2f}'))
            else:                                       # abanico de esquina: se miden los trazos delgados que señala el rótulo
                fino = min((l['linewidth'] for _, l in inclinados), default=0)
                cerca = sorted((math.hypot((l['x0'] + l['x1']) / 2 - m['x'], (l['top'] + l['bottom']) / 2 - m['y']), i) for i, (_, l) in enumerate(inclinados) if l['linewidth'] <= fino * 1.2 and i not in usados)
                cerca = [i for d, i in cerca if d < 3 * k]
                if not cerca:
                    faltan[' '.join(textos)] += 1
                usados |= set(cerca)
                for i in cerca:
                    L = round(inclinados[i][0] / k, 2)
                    sal.append(dict(tipo='R', num=ALAMBRE, cant=1, sep=sep * 100, L=L, corte=L, texto=f'Grafil {cara} 5.5 mm c/{sep:.2f}, medido en el dibujo'))
        for s, n in faltan.items() if sal or any('GRAFIL' in s for s in faltan) else ():      # un detalle suelto que dice "REF. SUP." no es refuerzo adicional
            al.append((hoja, 'Refuerzo adicional', 'ALTA', 'Lectura', f'"{s}" ({n}): no se pudo medir en el dibujo. No se cuantifica.'))
        if distintas:
            al.append((hoja, 'Refuerzo adicional', 'MEDIA', 'Coherencia', f'Las barras dibujadas no miden lo que dice el rótulo o son menos: {"; ".join(sorted(distintas))}. Se usa el rótulo.'))
    juntas = {}
    for b in sal:
        juntas.setdefault((b['texto'], b['L']), dict(b, cant=0, ganchos=0, sobra=0, recto=b['L'], opuestos=False))['cant'] += b['cant']
    return list(juntas.values())


# --- Bordes medidos en el modelo ---

def _planta(M, guids):
    """Contornos en planta (m) de los elementos pedidos."""
    esc, vanos, sal = ifc._escala(M), {}, {}
    for r in M.ids('IFCRELVOIDSELEMENT'):
        vanos.setdefault(M[r][4], []).append(M[r][5])
    for e in M.ids('IFCSLAB', 'IFCWALLSTANDARDCASE', 'IFCWALL'):
        if M[e][0] not in guids:
            continue
        S = ifc._cuerpo(M, e)
        f = lambda s: [[(a * esc, b * esc) for a, b in c] for c in ifc._proyecta(s, (0., 0., 0.), (1., 0., 0.), (0., 1., 0.))]
        zs = [p[2] + k * s[2][2] for s in S if not s[0] for p in s[1][0] for k in (0, 1)]
        sal[M[e][0]] = dict(suma=[f(s) for s in S if not s[0]], resta=[f(s) for s in S if s[0]] + ([f(s) for o in vanos.get(e, ()) for s in ifc._cuerpo(M, o)] if M.tipo(e) == 'IFCSLAB' else []),
                            z0=min(zs) * esc, z1=max(zs) * esc)
    return sal


def _dentro(p, cs):
    x, y, r = *p, False
    for c in cs:
        for a, b in zip(c, c[1:] + c[:1]):
            if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                r = not r
    return r


def _en(p, e):
    return any(_dentro(p, s) for s in e['suma']) and not any(_dentro(p, s) for s in e['resta'])


def _eje(w):
    """Rectángulo del muro -> (esquina, dirección, largo, normal, espesor)"""
    c = w['suma'][0][0]
    i = max((0, 1), key=lambda k: math.dist(c[k], c[k + 1]))
    a, b, d = c[i], c[i + 1], c[(i + 2) % 4]
    L, e = math.dist(a, b), math.dist(b, d)
    return a, ((b[0] - a[0]) / L, (b[1] - a[1]) / L), L, ((d[0] - b[0]) / e, (d[1] - b[1]) / e), e


def _lados(w, losas, memo):
    """Cuántos lados del muro tocan la placa, cada PASO metros."""
    a, u, L, v, e = _eje(w)
    k = tuple(round(x, 3) for x in (*a, *u, L, e)), tuple(id(l['firma']) for l in losas)
    if k not in memo:
        n = max(1, round(L / PASO))
        memo[k] = L / n, [sum(any(_en((a[0] + u[0] * s + v[0] * h, a[1] + u[1] * s + v[1] * h), l) for l in losas) for h in (-FUERA, e + FUERA)) for s in ((i + .5) * L / n for i in range(n))]
    return memo[k]


def _corridas(paso, lados, cuales):
    """Longitudes de los tramos seguidos donde se cumple la condición, uniendo huecos cortos (otro muro que llega)."""
    ts = []
    for i, x in enumerate(lados):
        if x in cuales:
            if ts and (i - ts[-1][1]) * paso <= UNION:
                ts[-1][1] = i + 1
            else:
                ts.append([i, i + 1])
    return [(j - i) * paso for i, j in ts if (j - i) * paso >= .15]


def _nivel(dets, losas, muros, memo):
    """Metros y barras en un nivel de placa. -> [(clave, posición, metros, cantidad)]"""
    z, zb = max(l['z1'] for l in losas), min(l['z0'] for l in losas)
    abajo = [w for w in muros if zb - .1 <= w['z1'] <= z + .05]
    arriba = [w for w in muros if zb - .05 <= w['z0'] <= z + .1]
    if not abajo:
        return []                                       # placa sobre el terreno
    sal = []
    def suma(clave, pos, ws, cuales, sep):
        c = [x for w in ws for x in _corridas(*_lados(w, losas, memo), cuales)]
        if c:
            sal.append((clave, pos, sum(c), sum(math.ceil(x / sep - .01) for x in c)))
    ultimo = 'cubierta' in dets and len(arriba) < len(abajo) / 2      # los muros terminan en esta placa: vale el detalle de cubierta
    sigue = [w for w in abajo if any(math.dist(_eje(w)[0], _eje(x)[0]) < .5 for x in arriba)] if ultimo else abajo
    if 'placa' in dets:
        sep = dets['placa']['barras'][0][3]
        suma('placa', 'hacia el muro de abajo', sigue, (1,), sep)
        suma('placa', 'hacia el muro de arriba', arriba, (1,), sep)
    if ultimo:
        suma('cubierta', 'muro que termina en la placa', [w for w in abajo if not any(w is x for x in sigue)], (1, 2), dets['cubierta']['barras'][0][3])
    return sal


def _ele(cant, num, L, sep, texto, largo=None):
    """Barra en L; sin otra medida, dos ramas iguales."""
    g = round(L / 2 if largo is None else largo, 2)
    return dict(tipo='R', num=num, cant=cant, sep=sep * 100, L=L, corte=L, ganchos=1, sobra=g, recto=round(L - g, 2), opuestos=False, texto=texto)


def en_modelo(dets, vs, mod, al):
    """Aplica los detalles genéricos a todos los bordes del modelo. -> (elementos para el despiece, filas de la hoja Bordes)"""
    vs_n, filas = [], []
    if not dets or not mod['muros'] or not mod['losas']:
        return vs_n, filas
    P = _planta(mod['modelo'], {x['guid'] for x in mod['muros'] + mod['losas']})
    firmas = {}
    for l in mod['losas']:                              # placas iguales de pisos distintos comparten el muestreo
        q = P[l['guid']]
        q['firma'] = firmas.setdefault(repr([[[(round(x, 2), round(y, 2)) for x, y in c] for c in s] for s in q['suma'] + q['resta']]), [l['guid']])
    muros = [P[m['guid']] for m in mod['muros']]
    niveles, memo = [], {}
    for l in sorted(mod['losas'], key=lambda l: P[l['guid']]['z1']):
        q = P[l['guid']]
        if niveles and q['z1'] - niveles[-1][1][0]['z1'] < .3:
            niveles[-1][1].append(q)
        else:
            niveles.append((l['nivel'], [q]))
    nombre = {'placa': 'PLACA-MURO', 'cubierta': 'MURO-CUBIERTA'}
    for niv, losas in niveles:
        for clave in ('placa', 'cubierta'):
            q = [x for x in _nivel(dets, losas, muros, memo) if x[0] == clave]
            if not q:
                continue
            _, num, L, sep, rot = dets[clave]['barras'][0]
            vs_n.append(dict(hoja=dets[clave]['hoja'], nombre=f'{nombre[clave]} {niv}'[:30], son=1, veces=1, lector='bordes_losa',
                             barras=[_ele(n, num, L, sep, f'{rot} {pos}: {m:.1f} m') for _, pos, m, n in q]))
            filas += [dict(hoja=dets[clave]['hoja'], detalle=nombre[clave], nivel=niv, donde=pos, metros=m, sep=sep, cant=n, num=num, L=L) for _, pos, m, n in q]
    if 'muro' in dets:
        v, f = _muro_muro(dets['muro'], P, vs, mod)
        vs_n += v
        filas += f
        if not v and not any(x.get('largos') for x in vs):
            al.append((dets['muro']['hoja'], 'MURO-MURO', 'ALTA', 'Alcance', 'El detalle de unión entre muros solo va donde no hay flejes en los extremos: falta marcar los planos de muros para saberlo. No se cuantifica.'))
    if filas:
        al.append((filas[0]['hoja'], 'Detalles genéricos', 'REVISAR', 'Alcance', 'El plano dibuja estos detalles una sola vez. Se aplicaron a todos los bordes que cumplen la condición en el modelo: placa a un solo lado del muro (unión placa-muro), muros que terminan en la cubierta y muros sin flejes que llegan a otro. Metros y barras por nivel en la hoja "Bordes".'))
        if any(x['detalle'] == 'MURO-MURO' for x in filas):
            al.append((filas[-1]['hoja'], 'MURO-MURO', 'REVISAR', 'Coherencia', 'La unión entre muros se ubicó emparejando cada muro del plano con el modelo por longitud y espesor; donde hay varios de la misma medida, el reparto es aproximado. No aplica donde haya junta: confirmar en planta.'))
    return vs_n, filas


def _muro_muro(det, P, vs, mod):
    """Extremos de muros sin flejes que llegan a otro muro: esquina o T. Las barras van en toda la altura del piso."""
    flejes = {v['nombre']: v.get('flejes', set()) for v in vs}
    por_piso = {}
    for f in mod.get('cruce') or ():
        for g in f.get('guids', ()):
            por_piso.setdefault(f['piso'], {})[g] = f['piso'] not in flejes.get(f['muro'], set())
    alto = {m['guid']: m['alto'] for m in mod['muros']}
    nivel = {m['guid']: m['nivel'] for m in mod['muros']}
    sencillas = {round(L, 2): (n, sep, t) for c, n, L, sep, t in det['barras'] if c == 1}
    if not sencillas:
        return [], []
    vs_n, filas = [], []
    for p, sin in sorted(por_piso.items()):
        z = {P[g]['z0'] for g in sin}
        todos = [g for g in alto if min(abs(P[g]['z0'] - x) for x in z) < .05]
        cuenta, hechas = Counter(), []
        for g in (g for g in sin if sin[g]):
            a, u, L, v, e = _eje(P[g])
            for s, d in ((0, -1), (L, 1)):
                q = tuple(a[i] + u[i] * (s + d * .05) + v[i] * e / 2 for i in (0, 1))
                otro = next((x for x in todos if x != g and _en(q, P[x])), None)
                if not otro:
                    continue
                b, w, Lo, _, _ = _eje(P[otro])
                if abs(u[0] * w[0] + u[1] * w[1]) > .5 or any(math.dist(q, h) < .3 for h in hechas):
                    continue                            # continuación del mismo muro, o esquina ya contada
                hechas.append(q)
                pos = (q[0] - b[0]) * w[0] + (q[1] - b[1]) * w[1]
                filas_v = math.ceil(alto[g] / next(iter(sencillas.values()))[1] - .01)
                cuenta['T' if e < pos < Lo - e else 'esquina'] += filas_v
        niv = nivel[next(iter(sin))]
        if not cuenta:
            continue
        barras = []
        for forma, veces in (('esquina', 1), ('T', 2)):
            for L, (n, sep, t) in sorted(sencillas.items()):
                if cuenta[forma]:
                    c = cuenta[forma] * veces
                    barras.append(_ele(c, n, L, sep, f'{t} en {forma}', .30))
                    filas.append(dict(hoja=det['hoja'], detalle='MURO-MURO', nivel=niv, donde=f'unión en {forma}', metros=cuenta[forma] * sep, sep=sep, cant=c, num=n, L=L))
        vs_n.append(dict(hoja=det['hoja'], nombre=f'MURO-MURO {niv}'[:30], son=1, veces=1, lector='bordes_muro', barras=barras))
    return vs_n, filas



def limites(mod):
    """Deja en cada losa los metros en que limita con otra de distinto espesor en su mismo nivel, con o sin muro en medio."""
    P = _planta(mod['modelo'], {l['guid'] for l in mod['losas']})
    for l in mod['losas']:
        otras = [P[x['guid']] for x in mod['losas'] if x['nivel'] == l['nivel'] and abs(x['espesor'] - l['espesor']) > .006 and abs(P[x['guid']]['z1'] - P[l['guid']]['z1']) < .03]
        q, l['limite'] = P[l['guid']], 0.
        for c in (s[0] for s in q['suma'] if otras):
            for a, b in zip(c, c[1:] + c[:1]):
                L = math.dist(a, b)
                n = max(1, round(L / .1))
                for i in range(n) if L > .01 else ():
                    x, y = (a[j] + (b[j] - a[j]) * (i + .5) / n for j in (0, 1))
                    v = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
                    if any(not _en((x + d * .3 * v[0], y + d * .3 * v[1]), q) and any(_en((x + d * .3 * v[0], y + d * .3 * v[1]), o) for o in otras) for d in (-1, 1)):
                        l['limite'] += L / n


# --- Vigas de borde rotuladas en planta (V-T) cuyo detalle es único y no está en los planos ---

VT = re.compile(r'([VBN]-?T)\s*\((\d+)x(\d+)\)')


def genericas(texto):
    """"V-T: 4#5 + E#3 c/0.22" por línea -> {'V-T': (cant, num, num del estribo, separación en m)}"""
    sal = {}
    for linea in filter(None, (s.strip() for s in (texto or '').upper().replace(',', '.').splitlines())):
        m = re.fullmatch(r'([A-Z][A-Z0-9-]*)\s*:\s*(\d+)\s*#\s*(\d+)\s*\+\s*1?\s*E\s*#\s*(\d+)\s*(?:C/|@|A)\s*(\d*\.?\d+)\s*M?', linea)
        if not m or int(m[3]) not in GANCHO_90 or int(m[4]) not in GANCHO_EST or not .03 <= (s := float(m[5]) / (100 if float(m[5]) > 1 else 1)) <= .6 or not 0 < int(m[2]) < 60:
            raise ValueError(f'no se entiende el detalle genérico "{linea}". Escríbelo como V-T: 4#5 + E#3 c/0.20')
        sal[m[1].replace('-', '')] = int(m[2]), int(m[3]), int(m[4]), s
    return sal


def vigas_borde(ruta, hoja, elem, veces, gen, al):
    """Mide en la planta las vigas rotuladas V-T, B-T o N-T (dos trazos paralelos separados el ancho de la viga) y les aplica el detalle genérico."""
    sal = []
    for _, p, T in abrir(ruta):
        rot = [(t, m) for t in T if (m := VT.match(t['texto']))]
        if not rot:
            continue
        nombre, k = rot[0][1][1], losas_base._pt_por_metro(T)
        ancho, alto = int(rot[0][1][2]) / 100, int(rot[0][1][3]) / 100
        if not k:
            al.append((hoja, nombre, 'ALTA', 'Medición', f'{len(rot)} vigas {nombre} en planta: no se pudo establecer la escala del dibujo. No se cuantifican.'))
            continue
        tramos, sin = _paralelas(p, k, ancho, rot)
        total = sum(tramos)
        d = gen.get(nombre.replace('-', ''))
        medida = f'{total:.1f} m por piso de {nombre} ({ancho * 100:.0f}x{alto * 100:.0f}) medidos en planta, con {len(rot)} rótulos'
        if sin:
            al.append((hoja, nombre, 'MEDIA', 'Medición', f'{sin} de {len(rot)} rótulos {nombre} sin una viga dibujada que se pueda medir: la longitud puede quedar corta.'))
        if not d:
            al.append((hoja, nombre, 'ALTA', 'Alcance', f'{medida}{f", por {veces} pisos" * (veces > 1)}, y ningún plano marcado trae su detalle. NO están en las cantidades. Escribe su detalle genérico en el aplicativo (por ejemplo {nombre}: 4#5 + E#3 c/0.20) y se aplica a todo el borde.'))
            continue
        n, num, ne, sep = d
        barras = []
        for L in tramos:
            barras += _piezas(n, num, L + 2 * GANCHO_90[num] - .08, traslapo(num), 2, f'{n}#{num} genérico')
        g, a, b = GANCHO_EST[ne], round(ancho - .08, 2), round(alto - .08, 2)
        barras.append(dict(tipo='E', cant=sum(math.ceil(L / sep) + 1 for L in tramos), num=ne, sep=sep * 100, L=None, a=a, b=b, g=g, corte=2 * (a + b) + 2 * g, texto=f'E#{ne} c/{sep:.2f} genérico'))
        sal.append(dict(hoja=hoja, nombre=f'{nombre} {elem}'[:30], son=1, barras=barras, aerea=True))
        al.append((hoja, nombre, 'REVISAR', 'Alcance', f'{medida}. El refuerzo es el detalle genérico escrito en el aplicativo ({n}#{num} + E#{ne} c/{sep:.2f}), no está en los planos: confirmarlo con el diseñador.'))
    return sal


def _paralelas(p, k, ancho, rot):
    """-> (largo de cada viga distinta señalada por un rótulo, rótulos sin viga)"""
    q = [(l['x0'], l['top'], l['x1'], l['bottom']) for l in p.lines]
    for r in p.rects:
        a, b, c, d = r['x0'], r['top'], r['x1'], r['bottom']
        q += [(a, b, c, b), (a, d, c, d), (a, b, a, d), (c, b, c, d)]
    for c in p.curves:
        q += [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in zip(c['pts'], c['pts'][1:] + c['pts'][:1])]
    pares = {}
    for h in (True, False):
        S = sorted({(round(y0, 1), round(x0, 1), round(x1, 1)) if h else (round(x0, 1), round(y0, 1), round(y1, 1)) for x0, y0, x1, y1 in q if ((y1 - y0 if h else x1 - x0) < .5 and (x1 - x0 if h else y1 - y0) > .1 * k)})
        g = {}
        for i, (a, s, e) in enumerate(S):
            for b, s2, e2 in S[i + 1:]:
                if b - a > ancho * k + .6:
                    break
                if b - a > ancho * k - .6 and min(e, e2) - max(s, s2) > .2 * k:
                    g.setdefault((round(a), round(b)), []).append((max(s, s2), min(e, e2)))
        for (a, b), ts in g.items():                    # la viga sigue aunque otra la cruce
            act = []
            for s, e in sorted(ts):
                if act and s - act[-1][1] <= .45 * k:
                    act[-1][1] = max(e, act[-1][1])
                else:
                    act.append([s, e])
            pares.setdefault(h, []).extend(((a + b) / 2, s, e) for s, e in act)
    halladas, sin = set(), 0
    for t, _ in rot:
        a, c = (t['x'], t['y']) if t['h'] else (t['y'], t['x'])
        d, par = min(((abs(m - c) + max(0, s - a, a - e), (t['h'], m, s, e)) for m, s, e in pares.get(t['h'], ())), default=(99, None))
        if d > 1.1 * k:
            sin += 1
        else:
            halladas.add(par)
    return [(e - s) / k for _, _, s, e in sorted(halladas)], sin
