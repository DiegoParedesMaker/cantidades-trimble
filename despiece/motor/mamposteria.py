"""Muros de mampostería no estructural en el IFC: dónde va cada dovela, cuánto mide y su refuerzo."""
import math
import re
from collections import Counter

import ifc
from lector import NUM

# Separaciones máximas en m. Son las del plano de elementos no estructurales con que se probó; la persona las cambia en pantalla.
SEPARACION = dict(normal=2., alto=1.5, antepecho=2.4)
ALTO = 2.6                      # desde esta altura libre van viga intermedia y dovelas más juntas
MURO, BAJO, BORDILLO = 1.8, 1.5, .4     # altura mínima de muro completo, máxima de antepecho y mínima para reforzar
BORDE = .1                      # del extremo del tramo al eje de la dovela
SI = re.compile(r'LADRILLO|BLOQUE|MAMPOST|BRICK|MASONRY|CMU', re.I)
NO = re.compile(r'ENCHAPE|HILADA|PAÑETE|PANETE|ESTRUCT|DECORAT|FACHALETA|CONCRETO|CONCRETE|DRYWALL|VIDRIO|GLASS|CURTAIN', re.I)


def clase(tipo):
    return None if NO.search(tipo) else 'mamposteria' if SI.search(tipo) else 'confirmar'


def tiene(M):
    return any(clase((M[e][2] or '').split(':', 1)[-1]) == 'mamposteria' for e in M.ids('IFCWALLSTANDARDCASE', 'IFCWALL'))


def _piezas(M, i, m):
    """Sólidos del muro como en ifc, pero aceptando los recortes por plano: (se resta, None, (punto, normal, contorno))."""
    t, a = M.tipo(i), M[i]
    if t in ('IFCBOOLEANRESULT', 'IFCBOOLEANCLIPPINGRESULT') and a[0] == '.DIFFERENCE.':
        return _piezas(M, a[1], m) + [(True, *s[1:]) for s in _piezas(M, a[2], m)]
    if t in ('IFCHALFSPACESOLID', 'IFCPOLYGONALBOUNDEDHALFSPACE'):
        e = ifc._por(m, ifc._ejes(M, M[a[0]][0]))
        borde = None
        if t == 'IFCPOLYGONALBOUNDEDHALFSPACE':
            p = ifc._por(m, ifc._ejes(M, a[2]))
            borde = [ifc._pto(p, (*q, 0.)) for q in ifc._curva(M, a[3])]
        return [(False, None, (e[0], e[3] if a[1] == '.T.' else tuple(-c for c in e[3]), borde))]
    return ifc._solidos(M, i, m)


def _menos(tramos, quitar):
    for a, b in quitar:
        tramos = [t for x, y in tramos for t in ((x, min(y, a)), (max(x, b), y)) if t[1] - t[0] > 1e-6]
    return tramos


def _une(tramos, junta=.05):
    sal = []
    for a, b in sorted(tramos):
        if sal and a <= sal[-1][1] + junta:
            sal[-1] = sal[-1][0], max(b, sal[-1][1])
        else:
            sal.append((a, b))
    return sal


def _huecos(M, vanos, o, u):
    """Huella de cada vano en el plano del muro; si viene por caras, el rectángulo que lo encierra."""
    sal = []
    for w in vanos:
        m = ifc._colocacion(M, M[w][5])
        for i in (i for r in M[M[w][6]][2] if M[r][1] == 'Body' for i in M[r][3]):
            if M.tipo(i) == 'IFCFACETEDBREP':
                q = [[c - k for c, k in zip(ifc._pto(m, p), o)] for c in ifc._caras(M, M[i][0]) for b in c for p in b]
                xs, zs = [ifc._dot(p, u) for p in q], [p[2] for p in q]
                sal.append([(min(xs), min(zs)), (max(xs), min(zs)), (max(xs), max(zs)), (min(xs), max(zs))])
            else:
                sal += [ifc._proyecta(s, o, u, ifc.EJES[3])[0] for s in ifc._solidos(M, i, m)]
    return sal


def _de_caras(M, m, caras, vanos, esc):
    """Como _muro, para un muro dado por sus caras: en Revit el eje x del muro es su largo, y basta la silueta de una cara."""
    ys = [p[1] for c in caras for q in c for p in q]
    y0, y1 = min(ys), max(ys)
    lado = [q for c in caras if all(abs(p[1] - y1) < 1e-4 / esc for q in c for p in q) for q in c]
    if not lado or (y1 - y0) * esc > .4 or abs(m[3][2]) < .999:
        raise ifc.NoMedible('muro curvo o de planta irregular')
    u, v = m[1], m[2]
    ox, oy, oz = ifc._dot(m[0], u), ifc._dot(m[0], v), m[0][2]
    huecos = _huecos(M, vanos, m[0], u)
    silueta = [[(p[2], p[0]) for p in q] for q in lado]
    xs, celdas = sorted({p[0] for q in lado for p in q} | {p[0] for h in huecos for p in h}), []
    for a, b in zip(xs, xs[1:]):
        if b - a > 1e-6:
            x = (a + b) / 2
            quitar = [t for h in huecos for t in ifc._tramos([[(q, p) for p, q in h]], x)]
            celdas += [((ox + a) * esc, (ox + b) * esc, (oz + p) * esc, (oz + q) * esc) for p, q in _menos(ifc._tramos(silueta, x), quitar)]
    return u, v, (oy + (y0 + y1) / 2) * esc, (y1 - y0) * esc, celdas


def _muro(M, e, vanos, esc):
    """-> eje en planta (origen, dirección), espesor y celdas (x0, x1, z0, z1) macizas, en metros."""
    m = ifc._colocacion(M, M[e][5])
    if M[e][6] and (caras := [c for r in M[M[e][6]][2] if M[r][1] == 'Body' for i in M[r][3] if M.tipo(i) == 'IFCFACETEDBREP' for c in ifc._caras(M, M[i][0])]):
        return _de_caras(M, m, caras, vanos, esc)
    cuerpo = [s for r in M[M[e][6]][2] if M[r][1] == 'Body' for i in M[r][3] for s in _piezas(M, i, m)] if M[e][6] else []
    suma, resta = [s for s in cuerpo if not s[0]], [s for s in cuerpo if s[0]]
    if len(suma) != 1 or abs(ifc._unit(suma[0][2])[2]) < .999:
        raise ifc.NoMedible('muro que no es un prisma vertical')
    base, d = suma[0][1][0], suma[0][2]
    lado = max(zip(base, base[1:] + base[:1]), key=lambda s: math.dist(*s))
    u = ifc._unit([q - p for p, q in zip(*lado)])
    v = (-u[1], u[0], 0.)
    ys = [ifc._dot(p, v) for p in base]
    medio, esp = (min(ys) + max(ys)) / 2, max(ys) - min(ys)
    plano = lambda q: [(ifc._dot(p, u), ifc._dot(p, v)) for p in q]
    huella = ifc._tramos([plano(base)], medio)
    if len(huella) != 1 or esp * esc > .4:
        raise ifc.NoMedible('muro curvo o de planta irregular')
    x0, x1 = huella[0]
    z0, z1 = sorted((base[0][2], base[0][2] + d[2]))
    o = (0., 0., 0.)
    huecos = [ifc._proyecta(s, o, u, ifc.EJES[3])[0] for s in resta if s[1]] + _huecos(M, vanos, o, u)
    planos = []
    for _, solido, corte in resta:
        if solido is None:
            p, n, borde = corte
            xs = ifc._tramos([plano(borde)], medio) if borde else [(-math.inf, math.inf)]
            planos += [(a, b, ifc._dot(n, u), n[2], ifc._dot(n, p) - medio * ifc._dot(n, v)) for a, b in xs]
    # cortes en x: extremos, huecos y, en los recortes inclinados, cada 10 cm
    xs = {x0, x1, *(p[0] for h in huecos for p in h)}
    for a, b, nu, nz, k in planos:
        a, b = max(a, x0), min(b, x1)
        if a < b:
            xs |= {a, b} | ({k / nu} if abs(nz) < 1e-6 < abs(nu) else set())
            if abs(nu) > 1e-6 < abs(nz):
                n = math.ceil((b - a) * esc / .1)
                xs |= {a + (b - a) * i / n for i in range(n)}
    xs = sorted(x for x in xs if x0 <= x <= x1)
    celdas = []
    for a, b in zip(xs, xs[1:]):
        if b - a < 1e-6:
            continue
        x = (a + b) / 2
        quitar = [t for h in huecos for t in ifc._tramos([[(q, p) for p, q in h]], x)]
        for pa, pb, nu, nz, k in planos:
            if pa <= x <= pb:                            # se quita el lado contrario a la normal: n·p <= k
                if abs(nz) < 1e-6:
                    quitar += [(-math.inf, math.inf)] if nu * x <= k else []
                else:
                    z = (k - nu * x) / nz
                    quitar.append((-math.inf, z) if nz > 0 else (z, math.inf))
        celdas += [(a * esc, b * esc, p * esc, q * esc) for p, q in _menos([(z0, z1)], quitar)]
    return u, v, medio * esc, esp * esc, celdas


def _columnas(M, esc):
    sal = []
    for c in M.ids('IFCCOLUMN'):
        try:
            for s in ifc._cuerpo(M, c):
                if not s[0]:
                    zs = [p[2] + k * s[2][2] for p in s[1][0] for k in (0, 1)]
                    sal.append(([(p[0] * esc, p[1] * esc) for p in s[1][0]], min(zs) * esc, max(zs) * esc))
        except ifc.NoMedible:
            continue
    return sal


def tramos(M, otros, al, todos=False):
    """Tramos rectos de muro por nivel, unidos si son continuos y cortados en las columnas de todos los modelos."""
    esc = ifc._escala(M)
    pisos = {e: M[r][5] for r in M.ids('IFCRELCONTAINEDINSPATIALSTRUCTURE') for e in M[r][4]}
    vanos = {}
    for r in M.ids('IFCRELVOIDSELEMENT'):
        vanos.setdefault(M[r][4], []).append(M[r][5])
    lineas, fuera, malos = [], Counter(), Counter()
    for e in M.ids('IFCWALLSTANDARDCASE', 'IFCWALL'):
        tipo = re.sub(r':\d+$', '', M[e][2] or '').split(':', 1)[-1]
        c, piso = clase(tipo), pisos.get(e)
        if not c or not piso:
            fuera[tipo] += 1
            continue
        nivel, c = M[piso][2], 'mamposteria' if todos else c
        try:
            u, v, y, esp, celdas = _muro(M, e, vanos.get(e, ()), esc)
        except Exception as x:
            malos[tipo, nivel, str(x)] += 1
            continue
        if u[0] < -1e-3 or abs(u[0]) <= 1e-3 and u[1] < 0:      # un solo sentido por dirección, para poder unir tramos
            u, v, y, celdas = tuple(-k for k in u), tuple(-k for k in v), -y, [(-b, -a, p, q) for a, b, p, q in celdas]
        piso_z = ifc._colocacion(M, M[piso][5])[0][2] * esc
        g = next((g for g in lineas if g['nivel'] == nivel and g['clase'] == c and abs(g['u'][0] * u[1] - g['u'][1] * u[0]) < .005
                  and any(abs(a - gb) < .06 or abs(b - ga) < .06 or a < gb and ga < b for a, b, *_ in celdas for ga, gb, *_ in g['celdas'])
                  and abs(sum((g['v'][k] - v[k]) * g['u'][k] for k in (0, 1))) < .01 and abs(g['y'] - y) < .06), None)
        if g:
            g['celdas'] += celdas
            g['tipos'][tipo] += 1
        elif celdas:
            lineas.append(dict(nivel=nivel, z=piso_z, clase=c, u=u, v=v, y=y, espesor=esp, celdas=celdas, tipos=Counter({tipo: 1})))
    for (tipo, nivel, motivo), n in malos.items():
        al.append(('Modelo', nivel, 'ALTA', 'Mampostería', f'{n} muros "{tipo}" sin medir ({motivo}). Sus dovelas NO están en las cantidades.'))
    cols = [c for m in [M, *otros] for c in _columnas(m, ifc._escala(m))]
    sal = []
    for g in lineas:
        quitar = []
        for q, z0, z1 in cols:
            if z0 < g['z'] + 1 < z1:
                p = [(x * g['u'][0] + y * g['u'][1], x * g['v'][0] + y * g['v'][1]) for x, y in q]
                quitar += [t for k in (-.45, 0, .45) for t in ifc._tramos([p], g['y'] + k * g['espesor'])]
        xs = sorted({x for a, b, *_ in g['celdas'] for x in (a, b)} | {x for t in quitar for x in t})
        act = {}
        for a, b in zip(xs, xs[1:]):
            x = (a + b) / 2
            if b - a < .001:
                continue
            tapado = any(p < x < q for p, q in quitar)
            for z0, z1 in [] if tapado else _une([(p, q) for ca, cb, p, q in g['celdas'] if ca < x < cb]):
                h, bajo = z1 - z0, z0 - g['z'] < .6
                f = 'muro' if h >= MURO else 'dintel' if not bajo else 'antepecho' if h >= BORDILLO else 'bordillo'
                t = act.get(f)
                if t and a - t['x1'] < .06 and abs(t['h1'] - h) < .15 and abs(t['z0'] - z0) < .15:
                    t.update(x1=b, h1=h, alto=max(h, t['alto']))
                else:
                    act[f] = t = dict(forma=f, x0=a, x1=b, z0=z0, alto=h, h1=h, **{k: g[k] for k in ('nivel', 'z', 'clase', 'u', 'v', 'y', 'espesor')}, tipo=g['tipos'].most_common(1)[0][0])
                    sal.append(t)
    return [t for t in sal if t['x1'] - t['x0'] >= .2], fuera


def _punto(t, x):
    return tuple(x * t['u'][k] + t['y'] * t['v'][k] for k in (0, 1))


def ubicar(ts, sep):
    """Dovelas de cada tramo: a 10 cm de los extremos y a no más de la separación. En una esquina se comparte la dovela."""
    puestas = []
    for t in sorted(ts, key=lambda t: t['x0'] - t['x1']):
        t['dovelas'], t['compartidas'] = [], 0
        t['largo'] = L = t['x1'] - t['x0']
        if t['forma'] not in ('muro', 'antepecho'):
            continue
        t['sep'] = s = sep['antepecho' if t['forma'] == 'antepecho' else 'alto' if t['alto'] > ALTO else 'normal']
        n = math.ceil((L - 2 * BORDE) / s - 1e-6)
        xs = [L / 2] if L <= .4 else [BORDE + (L - 2 * BORDE) * i / n for i in range(n + 1)]
        for x in xs:
            p = _punto(t, t['x0'] + x)
            if any(q['nivel'] == t['nivel'] and q['forma'] == t['forma'] and q['clase'] == t['clase'] and abs(q['u'][0] * t['u'][1] - q['u'][1] * t['u'][0]) > .2
                   and math.dist(p, r) < .25 for q, r in puestas):
                t['compartidas'] += 1
            else:
                t['dovelas'].append(p)
                puestas.append((t, p))
    return ts


def _recta(cant, num, largo, texto, gancho=0):
    return dict(tipo='R', cant=cant, num=num, sep=None, L=largo, corte=largo, recto=round(largo - gancho, 2), ganchos=int(bool(gancho)), sobra=gancho, opuestos=False, texto=texto)


def _corrida(L, traslapo, texto):
    """2#3 corridas a lo largo de una viga, en barras de máximo 12 m."""
    n = max(1, math.ceil((L - traslapo) / (12 - traslapo)))
    return _recta(2 * n, 3, round((L + (n - 1) * traslapo) / n, 2), texto)


def refuerzo(ts):
    """Barras por nivel, en el mismo formato de los demás elementos del despiece."""
    sal = {}
    for t in ts:
        n, h, L = len(t['dovelas']), t['alto'], t['largo']
        if t['forma'] == 'muro':
            b = [_recta(n, 3, round(h - .05, 2), 'Dovela 1#3, luz libre - 5 cm'), _recta(n, 4, .5, 'Anclaje superior 1#4 L=50, epóxico 12 cm'), _recta(n, 3, .3, 'Anclaje inferior 1#3 L=30, epóxico 10 cm')]
            if h > ALTO:
                b += [_corrida(L, .6, 'Viga intermedia 2#3 corridas'), dict(tipo='G', cant=math.ceil(L / .15) + 1, num=2, sep=15, L=None, a=.15, b=None, g=.075, corte=.3, texto='Viga intermedia 1#2 L=30 c/15')]
        elif t['forma'] == 'antepecho':
            b = [_recta(n, 4, round(h + .15, 2), 'Dovela de antepecho 1#4 con gancho', .2), _recta(n, 4, 1., 'Pelo de arranque 1#4 L=100', .2),
                 _corrida(L, .5, 'Viga cinta 2#3 corridas'), dict(tipo='G', cant=math.ceil(L / .15) + 1, num=2, sep=15, L=None, a=.1, b=None, g=.07, corte=.24, texto='Viga cinta 1#2 L=24 c/15')]
        else:
            continue
        t['barras'] = b = [x for x in b if x['cant']]
        t['kilos'] = sum(x['cant'] * x['corte'] * NUM[x['num']][1] for x in b)
        # grafil de 4 mm: 2 cada 8 hiladas de ladrillo (10 cm) o cada 4 de bloque (24 cm)
        t['grafil'] = 2 * L * int(h / (.96 if re.search('BLOQUE', t['tipo'], re.I) else .8))
        if t['clase'] == 'mamposteria':
            sal.setdefault((t['z'], t['nivel'], t['forma']), Counter()).update({tuple(sorted((k, v) for k, v in x.items() if k != 'cant')): x['cant'] for x in _juntar(b)})
    return [dict(hoja='IFC', nombre=(n := f'{"MUROS" if f == "muro" else "ANTEPECHOS"} {nivel}'[:30]), id=n, veces=1, barras=[dict(k, cant=c) for k, c in g.items()]) for (_, nivel, f), g in sorted(sal.items())]


def _juntar(barras):
    c = Counter()
    for x in barras:
        c[tuple(sorted((k, v) for k, v in x.items() if k != 'cant'))] += x['cant']
    return [dict(k, cant=n) for k, n in c.items()]


def analizar(M, otros, sep, al):
    """-> (tramos con sus dovelas, elementos para el despiece)"""
    ts, fuera = tramos(M, otros, al, sep.get('todos'))
    ubicar(ts, sep)
    elems = refuerzo(ts)
    suma = lambda f, c='mamposteria': [t for t in ts if t['forma'] == f and t['clase'] == c]
    duda = suma('muro', 'confirmar') + suma('antepecho', 'confirmar')
    if duda:
        al.append(('Modelo', ', '.join(sorted({t['tipo'] for t in duda})), 'ALTA', 'Mampostería', f'El nombre de estos muros no dice si son de mampostería. NO están en las cantidades: son {sum(t["largo"] for t in duda):.0f} m y llevarían {sum(len(t["dovelas"]) for t in duda)} dovelas ({sum(t["kilos"] for t in duda):.0f} kg). Si son de mampostería, marca la casilla para incluirlos.'))
    if d := suma('dintel'):
        al.append(('Modelo', 'Dinteles', 'MEDIA', 'Mampostería', f'{len(d)} tramos sobre puertas y ventanas ({sum(t["largo"] for t in d):.0f} m) sin refuerzo calculado: depende del detalle de dintel del proyecto.'))
    if alto := [t for t in suma('antepecho') if t['alto'] > BAJO]:
        al.append(('Modelo', 'Antepechos', 'MEDIA', 'Mampostería', f'{len(alto)} muros bajos miden entre {BAJO:.2f} y {MURO:.2f} m. Se tratan como antepechos: confirmar el detalle.'))
    if elems:
        al.append(('Modelo', 'Mampostería', 'ALTA', 'Mampostería', f'Dovelas propuestas según la geometría, con separación máxima de {sep["normal"]:.2f} m ({sep["alto"]:.2f} m en muros de más de {ALTO:.2f} m y {sep["antepecho"]:.2f} m en antepechos). '
                   'El diámetro, los anclajes y las vigas son los de un plano de no estructurales de referencia: confirmar contra el del proyecto y NSR-10 A.9.'))
    if fuera:
        al.append(('Modelo', 'Mampostería', 'BAJA', 'Mampostería', 'Tipos de muro que no se tomaron como mampostería: ' + ', '.join(f'{k} ({n})' for k, n in sorted(fuera.items())) + '.'))
    return ts, elems


def resumen(ts):
    ts = [t for t in ts if t['clase'] == 'mamposteria' and t.get('barras')]
    return dict(muros=len(ts), largo=sum(t['largo'] for t in ts), dovelas=sum(len(t['dovelas']) for t in ts), kilos=sum(t['kilos'] for t in ts))


def escribir_ifc(ruta, ts, M):
    """Modelo IFC solo con las dovelas y vigas propuestas, en las coordenadas del modelo de origen, para verlo encima."""
    esc = ifc._escala(M)
    o = [c * esc for c in ifc._colocacion(M, M[M.ids('IFCSITE')[0]][5])[0]] if M.ids('IFCSITE') else [0., 0., 0.]
    L = []
    abc = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$'

    def e(t, *a):
        L.append(f'#{len(L) + 1}={t}({",".join(a)});')
        return f'#{len(L)}'

    def guid():
        n = len(L) + 1 + (1 << 90)
        return "'" + ''.join(abc[n >> 6 * k & 63] for k in range(21, -1, -1)) + "'"

    def s(x):
        return "'" + ''.join(c if ' ' <= c < '\x7f' and c not in "'\\" else f'\\X2\\{ord(c):04X}\\X0\\' for c in x) + "'"

    def pto(*p):
        return e('IFCCARTESIANPOINT', '(' + ','.join(f'{c:.4f}' for c in p) + ')')

    def eje(p, x=None):
        d = (e('IFCDIRECTION', '(0.,0.,1.)'), e('IFCDIRECTION', f'({x[0]:.7f},{x[1]:.7f},0.)')) if x else ('$', '$')
        return e('IFCAXIS2PLACEMENT3D', pto(*p), *d)

    per = e('IFCPERSONANDORGANIZATION', e('IFCPERSON', '$', '$', s('-'), '$', '$', '$', '$', '$'), e('IFCORGANIZATION', '$', s('-'), '$', '$', '$'), '$')
    app = e('IFCAPPLICATION', e('IFCORGANIZATION', '$', s('-'), '$', '$', '$'), s('1'), s('Despiece de refuerzo'), s('despiece'))
    dueno = e('IFCOWNERHISTORY', per, app, '$', '.ADDED.', '$', '$', '$', '0')
    ctx = e('IFCGEOMETRICREPRESENTATIONCONTEXT', '$', s('Model'), '3', '1.E-05', eje((0, 0, 0)), '$')
    uni = e('IFCUNITASSIGNMENT', '(' + ','.join([e('IFCSIUNIT', '*', '.LENGTHUNIT.', '$', '.METRE.'), e('IFCSIUNIT', '*', '.PLANEANGLEUNIT.', '$', '.RADIAN.')]) + ')')
    proy = e('IFCPROJECT', guid(), dueno, s('Dovelas propuestas'), '$', '$', '$', '$', f'({ctx})', uni)
    lug = e('IFCLOCALPLACEMENT', '$', eje(o))
    sitio = e('IFCSITE', guid(), dueno, s('Sitio'), '$', '$', lug, '$', '$', '.ELEMENT.', '$', '$', '$', '$', '$')
    edif = e('IFCBUILDING', guid(), dueno, s('Edificio'), '$', '$', e('IFCLOCALPLACEMENT', lug, eje((0, 0, 0))), '$', '$', '.ELEMENT.', '$', '$', '$')
    e('IFCRELAGGREGATES', guid(), dueno, '$', '$', proy, f'({sitio})')
    e('IFCRELAGGREGATES', guid(), dueno, '$', '$', sitio, f'({edif})')
    arriba, plano = e('IFCDIRECTION', '(0.,0.,1.)'), e('IFCAXIS2PLACEMENT2D', pto(0, 0), '$')
    tubo = e('IFCCIRCLEPROFILEDEF', '.AREA.', '$', plano, '0.03')          # la celda rellena, no el diámetro de la barra
    pisos = {}

    def pieza(t, nombre, desc, p, x, perfil, alto):
        sol = e('IFCEXTRUDEDAREASOLID', perfil, eje((0, 0, 0)), arriba, f'{alto:.4f}')
        rep = e('IFCPRODUCTDEFINITIONSHAPE', '$', '$', '(' + e('IFCSHAPEREPRESENTATION', ctx, s('Body'), s('SweptSolid'), f'({sol})') + ')')
        pos = e('IFCLOCALPLACEMENT', lug, eje([a - b for a, b in zip(p, o)], x))
        pisos.setdefault((t['z'], t['nivel']), []).append(e('IFCBUILDINGELEMENTPROXY', guid(), dueno, s(nombre), s(desc), s(nombre), pos, rep, '$', '$'))

    for t in ts:
        if t['clase'] != 'mamposteria' or t['forma'] not in ('muro', 'antepecho'):
            continue
        muro = t['forma'] == 'muro'
        for x, y in t['dovelas']:
            pieza(t, 'Dovela #3' if muro else 'Dovela #4 antepecho', f'{t["tipo"]}, altura {t["alto"]:.2f} m', (x, y, t['z0']), t['u'], tubo, t['alto'])
        if muro and t['alto'] <= ALTO:
            continue
        alto = .2 if muro else .1
        z = t['z0'] + (t['alto'] - alto) / 2 if muro else t['z0'] + t['alto'] - alto
        per_v = e('IFCRECTANGLEPROFILEDEF', '.AREA.', '$', plano, f'{t["largo"]:.4f}', f'{t["espesor"]:.4f}')
        pieza(t, 'Viga intermedia' if muro else 'Viga cinta', f'{t["tipo"]}, L={t["largo"]:.2f} m', (*_punto(t, (t['x0'] + t['x1']) / 2), z), t['u'], per_v, alto)
    ids = []
    for (z, nivel), ps in sorted(pisos.items()):
        ids.append(e('IFCBUILDINGSTOREY', guid(), dueno, s(nivel), '$', '$', e('IFCLOCALPLACEMENT', lug, eje((0, 0, z - o[2]))), '$', '$', '.ELEMENT.', f'{z - o[2]:.4f}'))
        e('IFCRELCONTAINEDINSPATIALSTRUCTURE', guid(), dueno, '$', '$', '(' + ','.join(ps) + ')', ids[-1])
    if ids:
        e('IFCRELAGGREGATES', guid(), dueno, '$', '$', edif, '(' + ','.join(ids) + ')')
    with open(ruta, 'w', encoding='ascii') as f:
        f.write("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [CoordinationView_V2.0]'),'2;1');\nFILE_NAME('dovelas.ifc','2000-01-01T00:00:00',('-'),('-'),'-','Despiece de refuerzo','-');\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\nDATA;\n"
                + '\n'.join(L) + '\nENDSEC;\nEND-ISO-10303-21;\n')
