"""Escaleras macizas dibujadas en cortes: el corte trae las barras rotuladas (#3.170-C/.15 = 3/8" de 1,70 m cada 0,15) y los puntos del
refuerzo de reparto. El modelo dice cuántas escaleras hay de cada espesor y el ancho de sus tramos."""
import math
import re
from collections import Counter, defaultdict

import ifc
import losas_base
from lector import abrir

BARRA = re.compile(r'#(\d{1,2})\.(\d{3})\s*[-_]?\s*C/\s*0?(\.\d+)$', re.I)
REPARTO = re.compile(r'#(\d{1,2})\s*[-_]?\s*C/\s*0?(\.\d+)$', re.I)
COTA = re.compile(r'\d?\.\d{2,3}$')
REC = .025


def _inclinados(p):
    """Rótulos escritos sobre barras inclinadas: el orden de escritura es el del texto."""
    sal, act = [], []
    for c in p.chars + [None]:
        if c and not (abs(c['matrix'][0]) > .05 < abs(c['matrix'][1])):
            continue
        if act and (not c or any(abs(a - b) > .02 for a, b in zip(c['matrix'][:2], act[-1]['matrix'][:2])) or
                    math.dist((c['x0'] + c['x1'], c['top'] + c['bottom']), (act[-1]['x0'] + act[-1]['x1'], act[-1]['top'] + act[-1]['bottom'])) > 24):
            sal.append(dict(texto=''.join(a['text'] for a in act).strip(), x=sum(a['x0'] + a['x1'] for a in act) / 2 / len(act), y=sum(a['top'] + a['bottom'] for a in act) / 2 / len(act)))
            act = []
        if c:
            act.append(c)
    return sal


def _titulos(T):
    return [t for t in T if t['h'] and t['tam'] > 14 and re.match(r'(CORTE|SECCI[OÓ]N|PLANTA|DETALLE)\b', t['texto'], re.I)]


def es_escaleras(T):
    pasos = {int(t['texto']) for t in T if re.fullmatch(r'\d{1,2}', t['texto'])}
    return any(re.match(r'CORTE|SECCI', t['texto'], re.I) for t in _titulos(T)) and {2, 3, 4} <= pasos and sum(bool(BARRA.match(t['texto'])) for t in T) >= 4 \
        and any('ESCALERA' in t['texto'].upper() for t in T)


def _puntos(lineas):
    """Barras vistas de punta: circulitos hechos con trazos muy cortos. -> [(x, y)]"""
    celdas = defaultdict(list)
    for l in lineas:
        if max(l['x1'] - l['x0'], l['bottom'] - l['top']) < 2.5:
            x, y = (l['x0'] + l['x1']) / 2, (l['top'] + l['bottom']) / 2
            cerca = [g for i in (-1, 0, 1) for j in (-1, 0, 1) for g in celdas[int(x // 4) + i, int(y // 4) + j] if math.dist((x, y), g[:2]) < 2.7]
            if cerca:
                cerca[0][2] += 1
            else:
                celdas[int(x // 4), int(y // 4)].append([x, y, 1])
    return [(x, y) for gs in celdas.values() for x, y, n in gs if n >= 6]


def leer_plano(ruta, hoja, al):
    """-> lo que dice cada hoja de escaleras; se arma al final, con el modelo."""
    sal = []
    for _, p, T in abrir(ruta):
        tit, k = _titulos(T), losas_base._pt_por_metro(T)
        if not tit:
            continue
        if not k:
            al.append((hoja, 'Escaleras', 'ALTA', 'Medición', 'No se pudo establecer la escala del dibujo: las escaleras de esta hoja no se cuantifican.'))
            continue
        # cada cosa es del corte cuyo título queda debajo y más cerca
        def de(x, y):
            return min(((math.dist((x, y), (t['x'], t['y'])), i) for i, t in enumerate(tit) if t['y'] > y), default=(0, None))[1]
        cortes = [dict(titulo=re.sub(r'\s*-\s*', '-', t['texto']), rot=[], rep=[], puntos=[], cotas=[], pasos=set(), espesor=[]) for t in tit]
        for t in T + _inclinados(p):
            i = de(t['x'], t['y'])
            if i is None:
                continue
            c, s = cortes[i], t['texto']
            if m := BARRA.match(s):
                c['rot'].append(dict(num=int(m[1]), L=int(m[2]) / 100, sep=float(m[3]), x=t['x'], y=t['y']))
            elif m := REPARTO.match(s):
                c['rep'].append(int(m[1]))
            elif COTA.fullmatch(s):
                if t.get('h'):
                    c['cotas'].append((float(s), t['x'], t['y']))
                elif s[0] == '0':                               # las cotas llevan el cero; los tramos de barra (.15), no
                    c['espesor'].append(float(s))
            elif re.fullmatch(r'\d{1,2}', s):
                c['pasos'].add(int(s))
        for q in _puntos(p.lines):
            if (i := de(*q)) is not None:
                cortes[i]['puntos'].append(q)
        cortes = [c for c in cortes if c['rot'] and not re.match('PLANTA', c['titulo'], re.I)]
        for c in cortes:
            c['largo'] = any({n, n + 1, n + 2} <= c['pasos'] for n in c['pasos'])      # corta la escalera a lo largo: muestra los pasos
        sal.append(dict(hoja=hoja, k=k, cortes=cortes))
    return sal


def _zonas(c, k):
    """Puntos de un corte: los descansos (hileras horizontales) y los del tramo inclinado. -> ([puntos de cada descanso], n del tramo)"""
    filas = Counter(round(q[1]) for q in c['puntos'])
    plano = lambda q: sum(filas[round(q[1]) + d] for d in (-1, 0, 1)) >= 3
    zonas = []
    for q in sorted(filter(plano, c['puntos'])):
        if zonas and q[0] - zonas[-1][-1][0] < .35 * k and abs(q[1] - zonas[-1][-1][1]) < .3 * k:
            zonas[-1].append(q)
        else:
            zonas.append([q])
    return zonas, sum(not plano(q) for q in c['puntos'])


def en_modelo(M):
    """Escaleras del modelo por espesor. -> {espesor: [{nivel, cota, anchos}]}"""
    esc = ifc._escala(M)
    nivel = {e: M[M[r][5]] for r in M.ids('IFCRELCONTAINEDINSPATIALSTRUCTURE') for e in M[r][4]}
    padre = {h: M[r][4] for r in M.ids('IFCRELAGGREGATES') for h in M[r][5]}
    tipo = {h: M[M[r][5]][2] or '' for r in M.ids('IFCRELDEFINESBYTYPE') for h in M[r][4]}
    G = defaultdict(lambda: dict(anchos=[], esp=Counter(), nivel='-', cota=0.))
    for e in M.ids('IFCSTAIRFLIGHT'):
        g = G[padre.get(e, e)]
        if n := nivel.get(padre.get(e, e)) or nivel.get(e):
            g['nivel'], g['cota'] = n[2], (n[9] or 0.) * esc
        if m := re.search(r'(\d[.,]\d+)\s*m\b', tipo.get(e, '')):
            g['esp'][float(m[1].replace(',', '.'))] += 1
        ps = [q for r in (M[M[e][6]][2] if M[e][6] else ()) if M[r][1] == 'Body' for i in M[r][3] if M.tipo(i) in ('IFCFACETEDBREP', 'IFCFACEBASEDSURFACEMODEL')
              for c in (M[i][0] if M.tipo(i) == 'IFCFACEBASEDSURFACEMODEL' else M[i]) for f in ifc._caras(M, c) for cont in f for q in cont]
        if ps:
            dx, dy = ((max(q[j] for q in ps) - min(q[j] for q in ps)) * esc for j in (0, 1))
            g['anchos'].append((dx, dy))
    sal = defaultdict(list)
    for g in G.values():
        if g['esp']:
            sal[g['esp'].most_common(1)[0][0]].append(g)
    return sal


def armar(hojas, M, al):
    """Barras de cada escalera, por cada una de las que tiene el modelo."""
    if not hojas:
        return []
    h0 = hojas[0]['hoja']
    if not M:
        al.append((h0, 'Escaleras', 'ALTA', 'Alcance', 'Las escaleras no se cuantifican: marca también el modelo IFC estructural, que dice cuántas hay y qué ancho tienen sus tramos.'))
        return []
    mod, sal, usados = en_modelo(M), [], set()
    for h in hojas:
        caben = [e for e in mod if any(abs(v - e) < .001 for c in h['cortes'] for v in c['espesor'])]
        if len(caben) != 1:
            al.append((h['hoja'], 'Escaleras', 'ALTA', 'Coherencia', f'No se sabe qué escaleras del modelo son las de esta hoja (espesores en el modelo: {", ".join(f"{e:.2f}" for e in mod) or "ninguno"}). No se cuantifican.'))
            continue
        usados.add(caben[0])
        E = mod[caben[0]]
        largos = [c for c in h['cortes'] if c['largo']]
        arranque = [c for c in largos if 'ARRANQUE' in c['titulo'].upper()]
        largos = [c for c in largos if c not in arranque]
        cruce = [c for c in h['cortes'] if not c['largo']]
        # ancho de cada tramo, medido en el modelo: el lado que no cambia con el número de pasos
        anchos = sorted(round(a, 2) for a, _ in E[0]['anchos'])[:len(largos)] if E[0]['anchos'] else []
        if not largos or len(anchos) < len(largos):
            al.append((h['hoja'], 'Escaleras', 'ALTA', 'Medición', 'No se pudo medir en el modelo el ancho de cada tramo: no se cuantifican.'))
            continue
        fondos = [min((v for v, x, y in c['cotas'] if v >= .8 and y < min(q[1] for q in z) and abs(x - (z[0][0] + z[-1][0]) / 2) < .35 * h['k']), default=None) for c in largos for z in _zonas(c, h['k'])[0]]
        fondo = min((f for f in fondos if f), default=None)
        if not fondo:
            al.append((h['hoja'], 'Escaleras', 'ALTA', 'Medición', 'No se encontró la cota de los descansos: no se cuantifican.'))
            continue
        barras, sin = [], []

        def poner(num, L, sep, ancho, texto, veces=1):
            n = math.ceil((ancho - 2 * REC) / sep - .01) + 1
            barras.append((veces, dict(tipo='R', num=num, cant=n, sep=sep * 100, L=L, corte=L, texto=texto)))

        def rotuladas(c, ancho, donde, veces=1):
            for b in c['rot']:
                poner(b['num'], b['L'], b['sep'], ancho, f'#{b["num"]}.{round(b["L"] * 100):03d}-C/{b["sep"]:.2f} {donde}', veces)
            if c['largo']:
                return
            # una longitud escrita entre las barras rotuladas que no tiene su rótulo de diámetro debajo
            (num, sep), _ = Counter((b['num'], b['sep']) for b in c['rot']).most_common(1)[0]
            y0, y1 = min(b['y'] for b in c['rot']) - 25, max(b['y'] for b in c['rot']) + 25
            for L, x, y in c['cotas']:
                if L >= .6 and y0 < y < y1 and not any(abs(b['x'] - x) < 40 and -3 < b['y'] - y < 25 for b in c['rot']):
                    poner(num, L, sep, ancho, f'Sin rótulo, L={L:.2f} {donde}', veces)
                    sin.append(f'{L:.2f} m')

        def tramo(c, ancho, veces=1):
            rotuladas(c, ancho, c['titulo'], veces)
            zonas, n = _zonas(c, h['k'])
            num = Counter(c['rep']).most_common(1)[0][0] if c['rep'] else 3
            alto = min(zonas, key=lambda z: z[0][1], default=None)
            for z in zonas:
                fuera = z is zonas[0] and z is not zonas[-1]
                if len(cruce) > 1 or cruce and z is alto:      # su refuerzo transversal sale del corte que lo atraviesa
                    n += sum((q[0] - z[0][0] if fuera else z[-1][0] - q[0]) > (fondo - .02) * h['k'] for q in z)
                else:
                    n += len(z)
            if n:
                L = round(ancho - 2 * REC, 2)
                barras.append((veces, dict(tipo='R', num=num, cant=n, sep=None, L=L, corte=L, ganchos=0, sobra=0, recto=L, opuestos=False, texto=f'Reparto #{num}, {n} puntos dibujados en {c["titulo"]}')))

        N = len(E)
        for c, a in zip(largos, anchos):
            tramo(c, a, N)
        for c in cruce:
            rotuladas(c, fondo, c['titulo'], N)
        for c in arranque:
            tramo(c, anchos[0], 1)
        nombre = f'ESCALERA E={caben[0]:.2f}'
        for veces, quien in ((N, nombre), (1, nombre + ' ARRANQUE')):
            bs = [b for v, b in barras if v == veces] if veces == N or arranque else []
            if bs and (veces == N or N > 1):
                sal.append(dict(hoja=h['hoja'], nombre=quien, son=1, veces=veces, lector='escaleras', barras=bs))
        al.append((h['hoja'], nombre, 'REVISAR', 'Alcance', f'{N} escaleras de este espesor en el modelo, con tramos de {" y ".join(f"{a:.2f}" for a in anchos)} m. '
                   f'Cada una lleva las barras de {", ".join(c["titulo"] for c in largos + cruce)}{" y el arranque se suma una vez" if arranque else ""}. '
                   'Las barras con quiebres van con su longitud total: la figura se completa en DL-NET.'))
        if sin:
            al.append((h['hoja'], nombre, 'ALTA', 'Lectura', f'Barras con longitud escrita ({", ".join(sin)}) y sin rótulo de diámetro. Se tomó el diámetro y la separación de sus vecinas; puede haber otras dibujadas sin ningún texto. Confirmar con el diseñador.'))
        for c in cruce:
            otro = sorted(set(c['rep']) - {b['num'] for b in c['rot']})
            if otro:
                al.append((h['hoja'], nombre, 'ALTA', 'Coherencia', f'{c["titulo"]}: las barras rotuladas con longitud son #{", #".join(str(n) for n in sorted({b["num"] for b in c["rot"]}))} y las flechas del corte piden #{", #".join(map(str, otro))}. Se usan las rotuladas.'))
    falta = {e: len(g) for e, g in mod.items() if e not in usados}
    if falta:
        al.append(('Modelo', 'Escaleras', 'ALTA', 'Alcance', f'Escaleras del modelo sin despiece en los planos marcados: {", ".join(f"{n} de {e:.2f} m" for e, n in falta.items())}. No se cuantifican.'))
    return sal
