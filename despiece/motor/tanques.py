"""Tanques y cajones de concreto: cortes con las barras dibujadas y rotuladas por separación (#4-c/.20), más una planta con los muros y los detalles de esquina.
Manda la geometría: cada barra se mide en el corte donde se ve de lado y se reparte en el ancho que muestra el corte perpendicular. El rótulo da diámetro y separación;
la longitud escrita solo se usa para comprobar."""
import math
import re
from collections import Counter, defaultdict

from cimentacion import _piezas, traslapo
from lector import abrir
from vigas import GANCHO_90, L_COMERCIAL

REPARTO = re.compile(r'#(\d{1,2})\s*[-_]?\s*[cC]/\s*(\d?\.\d+)$')
FIGURA = re.compile(r'#(\d{1,2})\.(\d{3,4})\s*[-_]?\s*[cC]/\s*(\d?\.\d+)$')          # #4.530-c/.20: barra #4 de 530 cm cada 0,20 m
ESQUINA = re.compile(r'(\d+)#(\d{1,2})\.(\d{3})\s*[-_]\s*(\d?\.\d+)\s*c/c$', re.I)
ESCALA = re.compile(r'1\s*:\s*(\d+)$')
REC = .05                                                # recubrimiento en los extremos de cada barra repartida


def _titulos(T, pat):
    """Títulos de dibujo con su escala, escrita debajo. -> [(texto, x, y, puntos por metro)]"""
    sal = []
    for t in T:
        if t['h'] and t['tam'] > 14 and re.match(pat, t['texto'], re.I):
            e = [m for s in T if (m := ESCALA.match(s['texto'])) and abs(s['x'] - t['x']) < 40 and 0 < s['y'] - t['y'] < 45]
            if e:
                sal.append((re.sub(r'\s*-\s*', '-', t['texto']), t['x'], t['y'], 72 / .0254 / int(e[0][1])))
    return sal


def es_tanques(T):
    if any('ESCALERA' in t['texto'].upper() for t in T):
        return False
    return len(_titulos(T, 'CORTE|SECCI')) >= 2 and sum(bool(REPARTO.match(t['texto'])) for t in T) >= 8 or \
        bool(_titulos(T, 'PLANTA')) and any(ESQUINA.match(t['texto']) for t in T) and any(re.match(r'DETALLE\s*\d+\s*\(', t['texto']) for t in T)


def _ejes(T, y0, y1):
    return {t['texto']: (t['x'], t['y']) for t in T if t['tam'] >= 14 and re.fullmatch(r'[A-Z]|\d{1,2}', t['texto']) and y0 < t['y'] < y1}


def _trazos(lineas):
    """Une segmentos por sus puntas. -> (barras abiertas: listas de puntos en orden, contornos: segmentos de lo demás)"""
    S = list({tuple(sorted(((round(l['pts'][0][0], 1), round(l['pts'][0][1], 1)), (round(l['pts'][-1][0], 1), round(l['pts'][-1][1], 1))))) for l in lineas})
    nodo, nudos = {}, []

    def de(p):
        if p not in nodo:
            i = next((i for i, q in enumerate(nudos) if math.dist(p, q) < .35), None)
            if i is None:
                nudos.append(p)
                i = len(nudos) - 1
            nodo[p] = i
        return nodo[p]
    vec = defaultdict(set)
    for a, b in S:
        i, j = de(a), de(b)
        if i != j:
            vec[i].add(j)
            vec[j].add(i)
    vistos, abiertas, resto = set(), [], []
    for i in list(vec):
        if i in vistos:
            continue
        comp, pila = {i}, [i]
        while pila:
            for j in vec[pila.pop()] - comp:
                comp.add(j)
                pila.append(j)
        vistos |= comp
        puntas = [n for n in comp if len(vec[n]) == 1]
        if len(puntas) == 2 and all(len(vec[n]) <= 2 for n in comp):
            cam, prev = [puntas[0]], None
            while len(cam) < len(comp):
                sig = next(n for n in vec[cam[-1]] if n != prev)
                prev = cam[-1]
                cam.append(sig)
            abiertas.append([nudos[n] for n in cam])
        else:
            resto += [(nudos[a], nudos[b]) for a in comp for b in vec[a] if a < b]
    return abiertas, resto


def _barra(cam, k):
    """Mide una barra dibujada: tramo principal, escuadras y longitud total en metros."""
    segs = [(math.dist(a, b), a, b) for a, b in zip(cam, cam[1:])]
    _, a, b = max(segs)
    h = abs(a[0] - b[0]) > abs(a[1] - b[1])
    e, f = (0, 1) if h else (1, 0)
    a1, a2 = min(p[e] for p in cam), max(p[e] for p in cam)
    dobla = [s for i, s in enumerate(segs) if i in (0, len(segs) - 1) and abs(s[1][f] - s[2][f]) > .08 * k and abs(s[1][e] - s[2][e]) < .01 * k]
    ganchos = len(dobla)
    return dict(h=h, a=a1, b=a2, eje=(a[f] + b[f]) / 2, L=round(sum(s[0] for s in segs) / k, 2), ganchos=ganchos, sobra=round(max((s[0] for s in dobla), default=0) / k, 2),
                opuestos=ganchos == 2 and (cam[0][f] - a[f]) * (cam[-1][f] - b[f]) < 0, cam=cam, num=None, sep=None)


def _cerca(p, b):
    d = 1e9
    for q, r in zip(b['cam'], b['cam'][1:]):
        n = math.dist(q, r) ** 2 or 1.
        s = max(0., min(1., ((p[0] - q[0]) * (r[0] - q[0]) + (p[1] - q[1]) * (r[1] - q[1])) / n))
        d = min(d, math.dist(p, (q[0] + s * (r[0] - q[0]), q[1] + s * (r[1] - q[1]))))
    return d


def _flechas(t, finas):
    """Puntas de las flechas que salen de un rótulo."""
    puntas, vistos = [], set()
    pila = [q for l in finas for q, o in ((l[0], l[1]), (l[1], l[0])) if min(abs(q[0] - t['x0']), abs(q[0] - t['x1'])) < 5 and t['y0'] - 2 < q[1] < t['y1'] + 2 and not t['x0'] + 5 < o[0] < t['x1'] - 5]
    while pila:
        p = pila.pop()
        if any(math.dist(p, q) < .6 for q in vistos):
            continue
        vistos.add(p)
        sig = [l[1] if math.dist(l[0], p) < .6 else l[0] for l in finas if min(math.dist(l[0], p), math.dist(l[1], p)) < .6]
        nuevos = [q for q in sig if not any(math.dist(q, v) < .6 for v in vistos)]
        pila += nuevos
        if not nuevos:
            puntas.append(p)
    return puntas


def _corte(titulo, k, p, T, al, hoja):
    circ = [c for c in p.curves if 1 < c['x1'] - c['x0'] < 4 and abs(c['x1'] - c['x0'] - c['bottom'] + c['top']) < .3 and not c['fill']]
    if not circ:
        return None
    grueso = Counter(round(c['linewidth'], 2) for c in circ).most_common(1)[0][0]
    abiertas, resto = _trazos([l for l in p.lines if abs(l['linewidth'] - grueso) < .02])
    if not abiertas or not resto:
        return None
    x0, x1 = min(q[0] for s in resto for q in s), max(q[0] for s in resto for q in s)
    y0, y1 = min(q[1] for s in resto for q in s), max(q[1] for s in resto for q in s)
    todas = [b for c in abiertas if (b := _barra(c, k))['L'] > .3]
    dentro = [b for b in todas if all(x0 <= q[0] <= x1 and y0 <= q[1] <= y1 for q in b['cam'])]
    fuera = [b for b in todas if b not in dentro]
    # figuras dibujadas al lado del corte: su rótulo es el de la misma dirección que queda más cerca
    for t in T:
        if m := FIGURA.match(t['texto']):
            e, f = ('x', 'y') if t['h'] else ('y', 'x')
            c = [b for b in fuera if b['h'] == t['h'] and b['a'] < t[e] < b['b'] and abs(b['eje'] - t[f]) < 18 and not b['num']]
            if c:
                b = min(c, key=lambda b: (abs(b['eje'] - t[f]), ))
                b.update(num=int(m[1]), sep=float(m[3]), escrita=int(m[2]) / 100, texto=t['texto'])
    for b in fuera:
        if b['num'] and abs(b['escrita'] - b['L']) > .06:
            al.append((hoja, titulo, 'ALTA', 'Coherencia', f'El rótulo "{b["texto"]}" dice {b["escrita"]:.2f} m y la barra dibujada, con sus escuadras, mide {b["L"]:.2f} m. Se usa la medida del dibujo.'))
    # barras dentro del corte: por la flecha de su rótulo
    finas = [((l['x0'], l['pts'][0][1]) if l['pts'][0][0] <= l['pts'][-1][0] else l['pts'][-1], l['pts'][-1] if l['pts'][0][0] <= l['pts'][-1][0] else l['pts'][0]) for l in p.lines if l['linewidth'] < grueso * .8]
    equis = []
    for t in T:
        if not (t['h'] and (m := REPARTO.match(t['texto'])) and x0 - 100 < t['x'] < x1 + 100 and y0 - 60 < t['y'] < y1 + 60):
            continue
        for q in _flechas(t, finas):
            if any(math.dist(q, ((c['x0'] + c['x1']) / 2, (c['top'] + c['bottom']) / 2)) < 2.4 for c in circ):
                continue                                 # señala barras de punta: esas se miden en el otro corte
            b = min(dentro, key=lambda b: _cerca(q, b))
            if _cerca(q, b) < 3.2:
                b.update(num=int(m[1]), sep=float(m[2]))
            elif x0 < q[0] < x1 and y0 < q[1] < y1:
                equis.append((q[0], int(m[1]), float(m[2])))
    for b in dentro:                                     # sin flecha: la figura igual que está al lado, o la barra que la continúa
        if not b['num']:
            g = [f for f in fuera if f['num'] and f['h'] == b['h'] and abs(f['a'] - b['a']) < .03 * k and abs(f['b'] - b['b']) < .03 * k]
            g = g or [f for f in dentro if f['num'] and f['h'] == b['h'] and abs(f['eje'] - b['eje']) < .035 * k and f['a'] < b['b'] and b['a'] < f['b']]
            if g:
                h = max(g, key=lambda f: f['sep'] == b['sep']) if len({(f['num'], f['sep']) for f in g}) == 1 else min(g, key=lambda f: abs(f['eje'] - b['eje']))
                b.update(num=h['num'], sep=h['sep'])
    diag = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in resto if abs(abs(a[0] - b[0]) - abs(a[1] - b[1])) < 1 and .15 * k < abs(a[0] - b[0]) < .4 * k]
    lap = [float(s['texto']) for t in T if t['texto'].upper().startswith('TRASLAPO') for s in T if re.fullmatch(r'\d\.\d+', s['texto']) and abs(s['x'] - t['x']) < 8 and 0 < s['y'] - t['y'] < 16]
    return dict(titulo=titulo, k=k, x0=x0, y0=y0, x1=x1, y1=y1, barras=dentro, equis=equis, diag=diag, bordes=sorted({a[0] for a, b in resto if abs(a[0] - b[0]) < .5 and abs(a[1] - b[1]) > .8 * k}), ejes=_ejes(T, y0 - 250, y0), lap=max(lap, default=None),
                puntos=[((c['x0'] + c['x1']) / 2, (c['top'] + c['bottom']) / 2) for c in circ],
                ver=Counter(re.sub(r'\D', '', t['texto']) for t in T if re.match(r'(VER )?DETALLE\s*\d+$', t['texto'], re.I)))


def leer_plano(ruta, hoja, al):
    sal = dict(hoja=hoja, cortes=[], plantas=[], esquinas={})
    for _, p, T in abrir(ruta):
        tit = _titulos(T, 'CORTE|SECCI|PLANTA')
        arriba = 0
        for nombre, x, y, k in sorted(tit, key=lambda t: t[2]):
            # los dibujos van uno debajo del otro, cada uno con su título al pie
            q = type('Zona', (), dict(lines=[l for l in p.lines if arriba < l['top'] and l['bottom'] < y], curves=[c for c in p.curves if arriba < c['top'] and c['bottom'] < y]))
            t = [t for t in T if arriba < t['y'] < y]
            if nombre.upper().startswith('PLANTA'):
                sal['plantas'].append(dict(titulo=nombre, k=k, ejes={c: v for c, v in _ejes(t, arriba, y).items()}, lineas=[l for l in q.lines if l['linewidth'] > .6],
                                           ver=Counter(re.sub(r'\D', '', s['texto']) for s in t if re.match(r'(VER )?DETALLE\s*\d+$', s['texto'], re.I))))
            elif c := _corte(nombre, k, q, t, al, hoja):
                sal['cortes'].append(c)
            arriba = y + 20
        dets = [(re.match(r'DETALLE\s*(\d+)\s*\((\w+)', t['texto'], re.I), t) for t in T]
        dets = [(m, t) for m, t in dets if m]
        figs = defaultdict(list)
        for t in T:
            if (m := ESQUINA.match(t['texto'])) and (c := [(math.dist((t['x'], t['y']), (d['x'], d['y'])), n) for n, d in dets if 0 < d['y'] - t['y'] < 130 and abs(d['x'] - t['x']) < 260]):
                figs[min(c, key=lambda c: c[0])[1]].append((t, m))
        for n, fs in figs.items():
            # la figura suelta trae sus tramos escritos (.20 + .75 + .20); el rótulo de la flecha puede decir otra cosa
            largos = Counter(int(m[3]) / 100 for _, m in fs)
            abajo = max(t['y'] for t, _ in fs)
            fig = [(t, m) for t, m in fs if t['y'] > abajo - 20]
            m = fig[0][1]
            sal['esquinas'][n[1]] = dict(clase=n[2].upper(), barras=len(fig) * int(m[1]), num=int(m[2]), L=int(m[3]) / 100, sep=float(m[4]), texto=fig[0][0]['texto'])
            if len(largos) > 1:
                al.append((hoja, f'DETALLE {n[1]}', 'MEDIA', 'Coherencia', f'El detalle rotula la misma barra con {" y ".join(f"{v:.2f}" for v in sorted(largos))} m. Se usa {int(m[3]) / 100:.2f} m, la de la figura con sus tramos acotados.'))
    return [sal]


def _caras(c):
    """Barras horizontales del corte juntas por nivel. -> [{z, tramos: [(a, b, barras)]}] en metros desde la esquina superior izquierda"""
    k, sal = c['k'], []
    for b in sorted((b for b in c['barras'] if b['h']), key=lambda b: b['eje']):
        z = (b['eje'] - c['y0']) / k
        if not sal or z - sal[-1]['z'] > .035:
            sal.append(dict(z=z, barras=[]))
        sal[-1]['barras'].append(b)
    for f in sal:
        f['tramos'] = []
        for b in sorted(f['barras'], key=lambda b: b['a']):
            a, d = (b['a'] - c['x0']) / k, (b['b'] - c['x0']) / k
            if f['tramos'] and a < f['tramos'][-1][1] - .05:
                f['tramos'][-1] = (f['tramos'][-1][0], max(d, f['tramos'][-1][1]), f['tramos'][-1][2] + [b])
            else:
                f['tramos'].append((a, d, [b]))
    return sal


def _muros(c):
    """Pares de barras verticales altas: los muros que atraviesa el corte."""
    k, sal = c['k'], []
    for b in sorted((b for b in c['barras'] if not b['h'] and b['b'] - b['a'] > 1.2 * k), key=lambda b: b['eje']):
        x = (b['eje'] - c['x0']) / k
        if sal and x - sal[-1]['xs'][-1] < .4:
            sal[-1]['xs'].append(x)
            sal[-1]['barras'].append(b)
        else:
            sal.append(dict(xs=[x], barras=[b]))
    for m in sal:
        m['x'] = (m['xs'][0] + m['xs'][-1]) / 2
    return sal


def _n(ancho, sep):
    return math.ceil(ancho / sep - .05) + 1


def armar(hojas, mod, al):
    if not hojas:
        return []
    veces = max(h.get('veces', 1) for h in hojas)
    cortes = [dict(c, hoja=h['hoja']) for h in hojas for c in h['cortes']]
    plantas = [p for h in hojas for p in h['plantas']]
    esquinas = {n: d for h in hojas for n, d in h['esquinas'].items()}
    h0 = cortes[0]['hoja'] if cortes else hojas[0]['hoja']
    letra = [c for c in cortes if any(e.isalpha() for e in c['ejes'])]
    numero = [c for c in cortes if any(e.isdigit() for e in c['ejes'])]
    if len(letra) != 1 or len(numero) != 1:
        al.append((h0, 'Tanque', 'ALTA', 'Alcance', f'Se necesitan dos cortes perpendiculares, uno entre ejes con letra y otro entre ejes con número, y se leyeron {len(letra)} y {len(numero)}. Marca juntas la hoja de cortes y la de plantas. No se cuantifica.'))
        return []
    A, B = letra[0], numero[0]
    lap = A['lap'] or B['lap']
    MA, MB, CA, CB = _muros(A), _muros(B), _caras(A), _caras(B)
    LA, LB = ((c['x1'] - c['x0']) / c['k'] for c in (A, B))
    if len(MA) < 2 or len(MB) < 2 or not CA or not CB:
        al.append((h0, 'Tanque', 'ALTA', 'Lectura', 'No se reconocieron los muros o las losas en los cortes. No se cuantifica.'))
        return []
    sal, sin = [], 0

    def nueva(nombre, concreto):
        v = next((v for v in sal if v['nombre'] == nombre), None)
        if not v:
            v = dict(hoja=h0, nombre=nombre, son=1, veces=veces, lector='tanques', concreto=concreto, barras=[])
            sal.append(v)
        return v['barras']

    def fig(b, n, texto, sep=None):
        sep = sep or b['sep']
        if L_COMERCIAL < b['L'] < L_COMERCIAL + .05:
            b = dict(b, L=L_COMERCIAL)
        return dict(tipo='R', num=b['num'], cant=n, sep=sep * 100, L=b['L'], corte=b['L'], ganchos=b['ganchos'], sobra=round(b['ganchos'] * b['sobra'], 2), recto=round(b['L'] - b['ganchos'] * b['sobra'], 2), opuestos=b['opuestos'], texto=texto)

    # --- Losas: cada barra de un corte se reparte en el ancho de la misma cara que muestra el otro ---
    fondo = max((f['z'] for f in CA), default=0)
    losa = lambda z: ('TAPA', 'losa') if z < fondo / 2 else ('FONDO', 'losacim') if z < fondo + .1 else ('CARCAMO', 'losacim')
    cara = lambda z: 'superior' if z - min(f['z'] for f in CA + CB if losa(f['z']) == losa(z)) < .05 else 'inferior'
    largas = []
    for f in CA:
        g = next((g for g in CB if abs(g['z'] - f['z']) < .035), None)
        for b in f['barras']:
            if not b['num'] or not g:
                sin += 1
                continue
            for a, d, _ in g['tramos']:
                nueva(*losa(f['z'])).append(fig(b, _n(d - a, b['sep']), f'#{b["num"]} c/{b["sep"]:.2f} transversal {cara(f["z"])}, en {d - a:.2f} m'))
    ancho = max(d - a for f in CA for a, d, _ in f['tramos'])
    for g in CB:
        f = next((f for f in CA if abs(g['z'] - f['z']) < .035), None)
        for a, d, bs in g['tramos']:
            ok = [b for b in bs if b['num']]
            if not ok:
                sin += len(bs)
                continue
            q = Counter((b['num'], b['sep']) for b in ok).most_common(1)[0][0]
            for b in bs:
                b.update(num=q[0], sep=q[1])
            D = max(e - c for c, e, _ in f['tramos']) if f else ancho
            n, texto = _n(D, q[1]), f'#{q[0]} c/{q[1]:.2f} longitudinal {cara(g["z"])}, en {D:.2f} m'
            if max(b['L'] for b in bs) > L_COMERCIAL + .05:
                largas.append(max(b['L'] for b in bs))
                # mismos traslapos del dibujo: barras completas en el centro y las dos puntas iguales
                g0, total = GANCHO_90[q[0]], sum(b['L'] for b in bs)
                punta = (total - (len(bs) - 2) * L_COMERCIAL) / 2 if len(bs) > 2 else 99
                if punta <= L_COMERCIAL and sum(b['ganchos'] for b in bs) == 2:
                    base = dict(bs[0], ganchos=0, sobra=0, opuestos=False)
                    nueva(*losa(g['z'])).extend([fig(dict(base, L=L_COMERCIAL), n * (len(bs) - 2), texto), fig(dict(base, L=round(punta, 2), ganchos=1, sobra=g0), n * 2, texto)])
                else:
                    nueva(*losa(g['z'])).extend(_piezas(n, q[0], d - a, lap or traslapo(q[0]), sum(b['ganchos'] for b in bs), texto))
            else:
                nueva(*losa(g['z'])).extend(fig(b, n, texto) for b in bs)
            if not f:                                    # losa de un foso: el otro corte no pasa por ella; lleva la transversal de la losa vecina
                t = min((b for x in CA for b in x['barras'] if b['num']), key=lambda b: abs((b['eje'] - A['y0']) / A['k'] - g['z']))
                nueva(*losa(g['z'])).append(fig(dict(t, num=q[0]), _n(d - a, q[1]), f'#{q[0]} c/{q[1]:.2f} transversal {cara(g["z"])}, en {d - a:.2f} m', q[1]))

    # --- Planta: qué muros hay entre cada par de cruces ---
    planta, eje = None, {}
    for P in plantas:
        q = []
        for c, i in ((B, 0), (A, 1)):
            e = [n for n in c['ejes'] if n in P['ejes']]
            if len(e) < 2:
                break
            e.sort(key=lambda n: c['ejes'][n][0])
            u, w = [(c['ejes'][n][0] - c['x0']) / c['k'] for n in (e[0], e[-1])], [P['ejes'][n][i] / P['k'] for n in (e[0], e[-1])]
            if abs(abs(w[1] - w[0]) - (u[1] - u[0])) > .03:
                al.append((h0, 'Tanque', 'ALTA', 'Coherencia', f'Entre los ejes {e[0]} y {e[-1]} la planta mide {abs(w[1] - w[0]):.2f} m y el corte {u[1] - u[0]:.2f} m. Se usa el corte.'))
            s = 1 if w[1] > w[0] else -1
            q.append(lambda v, u=u, w=w, s=s: w[0] + s * (v - u[0]))
        if len(q) == 2:
            planta = (P, *q)
            break
    for m, c in [(m, A) for m in MA] + [(m, B) for m in MB]:
        xs = [(x - c['x0']) / c['k'] for x in c['bordes']]
        m['caras'] = max((x for x in xs if x < m['xs'][0]), default=0.), min((x for x in xs if x > m['xs'][-1]), default=m['xs'][-1] + REC)
        m['x'] = sum(m['caras']) / 2

    def hay(largo, i, j):
        """¿Existe el muro largo i (del corte A) entre los cruces j y j+1? o al revés"""
        if not planta:
            return True
        P, fx, fy = planta
        m, (o1, o2) = (MA[i], (MB[j]['x'], MB[j + 1]['x'])) if largo else (MB[i], (MA[j]['x'], MA[j + 1]['x']))
        medio = (o1 + o2) / 2
        fl, ft = (fx, fy) if largo else (fy, fx)
        q = fl(medio) * P['k']
        ok = 0
        for x in m['caras']:
            y = ft(x) * P['k']
            a, b, c, d = ('x0', 'x1', 'top', 'bottom') if largo else ('top', 'bottom', 'x0', 'x1')
            ok += any(l[a] <= q <= l[b] and l[d] - l[c] < 1 and abs(l[c] - y) < .08 * P['k'] for l in P['lineas'])
        return ok == 2
    if not planta:
        al.append((h0, 'Tanque', 'ALTA', 'Alcance', 'No se encontró la planta con los mismos ejes de los cortes: se supone que todos los muros van de lado a lado. Marca también la hoja de plantas.'))
    malla = {True: [[hay(True, i, j) for j in range(len(MB) - 1)] for i in range(len(MA))], False: [[hay(False, i, j) for j in range(len(MA) - 1)] for i in range(len(MB))]}

    def corridas(largo, i):
        """Tramos continuos de un muro, de cara exterior a cara exterior de los muros en que termina."""
        otros, sal, j, fila = MB if largo else MA, [], 0, malla[largo][i]
        while j < len(fila):
            if fila[j]:
                a = j
                while j < len(fila) and fila[j]:
                    j += 1
                sal.append((otros[a]['caras'][0], otros[j]['caras'][1]))
            j += 1
        return sal

    def libres(largo, i, lado):
        """Largos libres de una cara del muro entre los muros que llegan a ella."""
        fila, otros = malla[largo][i], MB if largo else MA
        vecino = i if lado > 0 else i - 1                # celda de los muros perpendiculares que tocaría esta cara
        n = len(MA if largo else MB)
        if not 0 <= vecino < n - 1:
            return []
        llega = [malla[not largo][j][vecino] for j in range(len(otros))]
        sal, a = [], None
        for j in range(len(otros)):
            if llega[j]:
                if a is not None and all(fila[a:j]):
                    sal.append((otros[a]['caras'][1], otros[j]['caras'][0]))
                a = j
        return sal

    # --- Muros: verticales medidas en su corte; horizontales en toda la longitud de la planta ---
    tapa = max(f['z'] for f in CA if f['z'] < fondo / 2)
    piso = min(f['z'] for f in CA if f['z'] > fondo / 2)
    alto = piso - tapa
    ejes_de = lambda c, m: next((n for n, q in c['ejes'].items() if abs((q[0] - c['x0']) / c['k'] - m['x']) < .1), None)
    tipico = Counter(round((b['b'] - b['a']) / c['k'], 2) for c, ms in ((A, MA), (B, MB)) for m in ms for b in m['barras']).most_common(1)[0][0]
    for largo, c, ms in ((True, A, MA), (False, B, MB)):
        for i, m in enumerate(ms):
            nombre = f'MURO EJE {ejes_de(c, m)}' if ejes_de(c, m) else 'MURO INTERMEDIO'
            x = [q for q in c['equis'] if m['caras'][0] - .05 < (q[0] - c['x0']) / c['k'] < m['caras'][1] + .05]
            for a, d in corridas(largo, i):
                D, bs = d - a - 2 * REC, nueva(nombre, 'muro')
                for b in m['barras']:
                    if b['num']:
                        bs.append(fig(b, _n(D, b['sep']), f'#{b["num"]} c/{b["sep"]:.2f} vertical, en {D:.2f} m'))
                    else:
                        sin += 1
                if not x:
                    sin += 1
                    continue
                _, num, sep = x[0]
                for b in m['barras']:
                    filas = math.ceil(alto / sep - .05) - 1
                    if (extra := (b['b'] - b['a']) / c['k'] - tipico) > .1:
                        filas += math.ceil(extra / sep - .05) - 1       # el muro baja hasta el foso
                    bs += _piezas(filas, num, D, lap or traslapo(num), 2, f'#{num} c/{sep:.2f} horizontal, {filas} filas por cara en {alto:.2f} m')
    # paredes cortas de un foso: verticales del corte y las horizontales que se ven de punta
    for c, otro in ((A, CB), (B, CA)):
        cortas = [b for b in c['barras'] if not b['h'] and b['b'] - b['a'] <= 1.2 * c['k']]
        niveles = [f['z'] for f in _caras(c)]
        for b in cortas:
            if not b['num']:
                sin += 1
                continue
            bs = nueva('CARCAMO', 'losacim')
            bs.append(fig(b, _n(ancho, b['sep']), f'#{b["num"]} c/{b["sep"]:.2f} vertical del cárcamo, en {ancho:.2f} m'))
            n = len({round(y) for x, y in c['puntos'] if abs(x - b['eje']) < .04 * c['k'] and b['a'] < y < b['b'] and not any(abs((y - c['y0']) / c['k'] - z) < .045 for z in niveles)})
            t = next((q for f in reversed(CA) for q in f['barras'] if q['num']), None)
            if n and t:
                bs.append(fig(dict(t, num=b['num'], sep=b['sep']), n, f'#{b["num"]} horizontal del cárcamo, {n} puntos dibujados'))

    # --- Chaflanes: los detalles "VER DETALLE n" se reparten en las aristas interiores ---
    corte_d = {n: d for n, d in esquinas.items() if d['clase'].startswith('CORTE')}
    planta_d = {n: d for n, d in esquinas.items() if d['clase'].startswith('PLANTA')}
    foso = next((g for g in CB if abs(g['z'] - piso) < .035), None)
    if corte_d:
        d, metros, cuenta = next(iter(corte_d.values())), Counter(), 0
        for largo, c, ms in ((True, A, MA), (False, B, MB)):
            pedidos = sum(corte_d[n]['barras'] * q for n, q in c['ver'].items() if n in corte_d)
            if pedidos != len(c['diag']):
                al.append((c['hoja'], c['titulo'], 'ALTA', 'Coherencia', f'Los llamados "VER DETALLE" piden {pedidos} chaflanes y el corte dibuja {len(c["diag"])}. Se cuantifican los dibujados.'))
            for x, _ in c['diag']:
                x = (x - c['x0']) / c['k']
                i = min(range(len(ms)), key=lambda i: abs(ms[i]['x'] - x))
                for a, b in libres(largo, i, 1 if x > ms[i]['x'] else -1):
                    for t0, t1, _ in (foso['tramos'] if largo and foso else [(a, b, 0)]):
                        L = min(b, t1) - max(a, t0)
                        if L > .3:
                            metros[round(L, 2)] += 1
        for L, q in sorted(metros.items()):
            nueva('CHAFLANES', 'muro').append(dict(tipo='R', num=d['num'], cant=q * _n(L, d['sep']), sep=d['sep'] * 100, L=d['L'], corte=d['L'], ganchos=0, sobra=0, recto=d['L'], opuestos=False, texto=f'{d["texto"]} muro con fondo, {q} aristas de {L:.2f} m'))
    if planta_d:
        d = next(iter(planta_d.values()))
        esq = sum(len(libres(largo, i, s)) for largo, ms in ((True, MA), (False, MB)) for i in range(len(ms)) for s in (1, -1))
        pedidos = max((sum(planta_d[n]['barras'] * q for n, q in P['ver'].items() if n in planta_d) for P in plantas), default=0)
        if pedidos and pedidos != esq:
            al.append((h0, 'Chaflanes', 'ALTA', 'Coherencia', f'La planta pide {pedidos} esquinas con chaflán ("VER DETALLE") y se midieron {esq}. Se usa {pedidos}.'))
        n = pedidos or esq
        if n:
            q = _n(alto, d['sep'])
            nueva('CHAFLANES', 'muro').append(dict(tipo='R', num=d['num'], cant=n * q, sep=d['sep'] * 100, L=d['L'], corte=d['L'], ganchos=0, sobra=0, recto=d['L'], opuestos=False, texto=f'{d["texto"]} esquinas de muros, {n} de {alto:.2f} m'))
    if not esquinas and any(c['diag'] for c in (A, B)):
        al.append((h0, 'Chaflanes', 'ALTA', 'Alcance', 'Los cortes dibujan chaflanes y no se encontró su detalle: no se cuantifican. Marca la hoja que trae los detalles.'))

    # --- Avisos ---
    al.append((h0, 'Tanque', 'REVISAR', 'Medición', f'Medidas exteriores leídas en los cortes: {LB:.2f} x {LA:.2f} m. Traslapo {f"{lap:.2f} m, del plano" if lap else "calculado con la NSR-10"}; escuadras medidas en el dibujo; barras de máximo {L_COMERCIAL:.0f} m.'))
    if largas:
        al.append((h0, 'Losas', 'MEDIA', 'Coherencia', f'El corte dibuja una barra de {max(largas):.2f} m entre traslapos, más que los {L_COMERCIAL:.0f} m comerciales. Se repartió en barras de {L_COMERCIAL:.0f} m con los mismos traslapos.'))
    if sin:
        al.append((h0, 'Tanque', 'ALTA', 'Lectura', f'{sin} barras dibujadas quedaron sin diámetro o sin su corte perpendicular: no se cuantifican.'))
    al.append((h0, 'Muros', 'REVISAR', 'Alcance', 'Las barras horizontales de los muros no tienen figura en el plano: se suponen de extremo a extremo, con escuadra en las dos puntas.'))
    if mod:
        for l in mod['losas']:
            if (q := l['bruta'] - l['neta']) > .3 and l['bruta'] > .5 * LA * LB and (l['cota'] or 0) == max(x['cota'] or 0 for x in mod['losas']):
                al.append((h0, 'TAPA', 'REVISAR', 'Alcance', f'La tapa tiene {q:.1f} m2 de vanos en el modelo. No se descontaron barras y el plano no trae refuerzo de borde para esos vanos.'))
            if abs(l['bruta'] - LA * LB) > .03 * LA * LB and l['bruta'] > .5 * LA * LB:
                al.append(('Modelo', l['tipo'], 'ALTA', 'Coherencia', f'La placa del modelo tiene {l["bruta"]:.1f} m2 y la de los planos {LA * LB:.1f} m2 ({LB:.2f} x {LA:.2f} m). El despiece usa los planos; los tenores usan el concreto del modelo.'))
    return [v for v in sal if v['barras']]
