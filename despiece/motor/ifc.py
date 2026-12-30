"""Lee un modelo IFC (STEP) sin librerias y mide losas y muros: nivel, tipo, espesor y areas netas."""
import math
import re

TOKEN = re.compile(r"'((?:[^']|'')*)'|(#\d+)|([(),])|(\.[A-Z0-9_]+\.)|([A-Z][A-Z0-9_]*)|(\$|\*)|([-+0-9.][-+0-9.E]*)|\s+", re.S)
ENTIDAD = re.compile(r"#(\d+)\s*=\s*([A-Z0-9_]+)\s*\(((?:[^';]|'(?:[^']|'')*')*)\)\s*;", re.S)


def _texto(s):
    s = re.sub(r'\\X2\\([0-9A-F]+)\\X0\\', lambda m: bytes.fromhex(m[1]).decode('utf-16-be', 'replace'), s.replace("''", "'"))
    s = re.sub(r'\\X\\([0-9A-F]{2})', lambda m: chr(int(m[1], 16)), s)
    return re.sub(r'\\S\\(.)', lambda m: chr(ord(m[1]) + 128), s)


def _args(s):
    """Argumentos STEP -> listas de Python. Las referencias quedan como int y las medidas tipadas como su valor."""
    pila, act = [], []
    for m in TOKEN.finditer(s):
        t, ref, sep, enum, tipo, nulo, num = m.groups()
        if t is not None:
            act.append(_texto(t))
        elif ref:
            act.append(int(ref[1:]))
        elif sep == '(':
            pila.append(act)
            act = []
        elif sep == ')':
            v, act = act, pila.pop()
            if act and isinstance(act[-1], _Tipo):
                act[-1] = v[0] if len(v) == 1 else v
            else:
                act.append(v)
        elif enum:
            act.append(enum)
        elif tipo:
            act.append(_Tipo(tipo))
        elif nulo:
            act.append(None)
        elif num:
            act.append(float(num))
    return act


class _Tipo(str):
    pass


class Modelo:
    def __init__(self, texto):
        if 'ISO-10303-21' not in texto[:200]:
            raise ValueError('no es un archivo IFC de texto (.ifc)')
        self.crudo, self.por_tipo = {}, {}
        for m in ENTIDAD.finditer(texto):
            i = int(m[1])
            self.crudo[i] = m[2], m[3]
            self.por_tipo.setdefault(m[2], []).append(i)
        self._memo = {}

    @classmethod
    def abrir(cls, ruta):
        with open(ruta, 'rb') as f:
            b = f.read()
        try:
            return cls(b.decode('utf-8'))
        except UnicodeDecodeError:
            return cls(b.decode('latin1'))

    def tipo(self, i):
        return self.crudo[i][0]

    def __getitem__(self, i):
        if i not in self._memo:
            self._memo[i] = _args(self.crudo[i][1])
        return self._memo[i]

    def ids(self, *tipos):
        return [i for t in tipos for i in self.por_tipo.get(t, ())]


# --- Geometría: el IFC de Revit no trae áreas ni espesores en sus propiedades, se miden en el sólido ---

EJES = (0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)      # origen, x, y, z


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cruz(a, b):
    return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]


def _unit(a):
    n = _dot(a, a) ** .5
    return tuple(c / n for c in a)


def _vec(m, v):
    return tuple(m[1][i] * v[0] + m[2][i] * v[1] + m[3][i] * v[2] for i in range(3))


def _pto(m, p):
    return tuple(o + d for o, d in zip(m[0], _vec(m, p)))


def _por(m, n):
    return _pto(m, n[0]), _vec(m, n[1]), _vec(m, n[2]), _vec(m, n[3])


class NoMedible(Exception):
    pass


def _ejes(M, i):
    """IfcAxis2Placement2D/3D -> ejes."""
    if i is None:
        return EJES
    a = M[i]
    p = (list(M[a[0]][0]) + [0., 0.])[:3]
    if M.tipo(i) == 'IFCAXIS2PLACEMENT2D':
        x = _unit((list(M[a[1]][0]) + [0.])[:3]) if a[1] else EJES[1]
        return tuple(p), x, (-x[1], x[0], 0.), EJES[3]
    z = _unit(M[a[1]][0]) if a[1] else EJES[3]
    x = M[a[2]][0] if a[2] else EJES[1]
    x = _unit([c - _dot(x, z) * d for c, d in zip(x, z)])
    return tuple(p), x, _cruz(z, x), z


def _colocacion(M, i):
    padre, rel = M[i]
    return _por(_colocacion(M, padre), _ejes(M, rel)) if padre else _ejes(M, rel)


def _curva(M, i):
    t, a = M.tipo(i), M[i]
    if t == 'IFCPOLYLINE':
        return [tuple(M[p][0][:2]) for p in a[0]]
    if t == 'IFCINDEXEDPOLYCURVE' and 'IFCARCINDEX' not in M.crudo[i][1]:
        pts = [tuple(p[:2]) for p in M[a[0]][0]]
        return [pts[int(k) - 1] for s in a[1] for k in s] if a[1] else pts
    if t == 'IFCCOMPOSITECURVE':
        return [p for s in a[0] for p in (_curva(M, M[s][2]) if M[s][1] == '.T.' else _curva(M, M[s][2])[::-1])]
    if t == 'IFCTRIMMEDCURVE' and M.tipo(a[0]) == 'IFCCIRCLE' and all(isinstance(x[0], float) for x in a[1:3]):
        e, r = _ejes(M, M[a[0]][0]), M[a[0]][1]
        u0, u1 = a[1][0] * M.angulo, a[2][0] * M.angulo
        if a[3] == '.F.':
            u0, u1 = u1, u0
        u1 += 2 * math.pi * (u1 <= u0)
        pts = [_pto(e, (r * math.cos(u), r * math.sin(u), 0.))[:2] for u in (u0 + (u1 - u0) * k / 24 for k in range(25))]
        return pts if a[3] != '.F.' else pts[::-1]
    raise NoMedible(f'contorno {t}')


def _perfil(M, i):
    """-> (contorno, huecos) en los ejes del perfil."""
    t, a = M.tipo(i), M[i]
    if t == 'IFCRECTANGLEPROFILEDEF':
        e, x, y = _ejes(M, a[2]), a[3] / 2, a[4] / 2
        return [_pto(e, p + (0.,))[:2] for p in ((-x, -y), (x, -y), (x, y), (-x, y))], []
    if t == 'IFCCIRCLEPROFILEDEF':
        e = _ejes(M, a[2])
        return [_pto(e, (a[3] * math.cos(k * math.pi / 36), a[3] * math.sin(k * math.pi / 36), 0.))[:2] for k in range(72)], []
    if t in ('IFCARBITRARYCLOSEDPROFILEDEF', 'IFCARBITRARYPROFILEDEFWITHVOIDS'):
        return _curva(M, a[2]), [_curva(M, c) for c in (a[3] if len(a) > 3 else ())]
    raise NoMedible(f'perfil {t}')


def _solidos(M, i, m, resta=False):
    """Sólidos extruidos de un ítem: (se resta, base, vector de extrusión) con base = lista de contornos en 3D."""
    t, a = M.tipo(i), M[i]
    if t == 'IFCMAPPEDITEM':
        origen, rep = M[a[0]]
        op = M[a[1]]
        if op[3] not in (None, 1.):
            raise NoMedible('bloque escalado')
        x = _unit(M[op[0]][0]) if op[0] else EJES[1]
        y = _unit(M[op[1]][0]) if op[1] else EJES[2]
        z = _unit(M[op[4]][0]) if len(op) > 4 and op[4] else _cruz(x, y)
        n = _por(m, (tuple(M[op[2]][0]), x, y, z))
        if any(abs(c - d) > 1e-6 for e, f in zip(_ejes(M, origen), EJES) for c, d in zip(e, f)):
            raise NoMedible('bloque con origen girado')
        return [s for r in M[rep][3] for s in _solidos(M, r, n, resta)]
    if t in ('IFCBOOLEANRESULT', 'IFCBOOLEANCLIPPINGRESULT') and a[0] == '.DIFFERENCE.':
        return _solidos(M, a[1], m, resta) + _solidos(M, a[2], m, True)
    if t == 'IFCEXTRUDEDAREASOLID':
        n = _por(m, _ejes(M, a[1]))
        c, hs = _perfil(M, a[0])
        return [(resta, [[_pto(n, (*p, 0.)) for p in q] for q in [c] + hs], tuple(d * a[3] for d in _vec(n, _unit(M[a[2]][0]))))]
    if t == 'IFCPOLYGONALBOUNDEDHALFSPACE' and resta and M.tipo(a[0]) == 'IFCPLANE':
        # recorte con contorno: un prisma que arranca en el plano y se aleja de su normal (o al revés, según el sentido)
        n, z = _por(m, _ejes(M, a[2])), _vec(_por(m, _ejes(M, M[a[0]][0])), (0., 0., 1.))
        p0 = _pto(_por(m, _ejes(M, M[a[0]][0])), (0., 0., 0.))
        if abs(_dot(z, n[3])) > .999:
            base = [_pto(n, (*p, 0.)) for p in _curva(M, a[3])]
            base = [tuple(c - _dot([x - y for x, y in zip(q, p0)], z) * d for c, d in zip(q, z)) for q in base]
            return [(True, [base], tuple(d * (-1e3 if a[1] == '.T.' else 1e3) / _escala(M) for d in z))]
    raise NoMedible(f'sólido {t}')


def _cuerpo(M, e):
    m = _colocacion(M, M[e][5])
    return [s for r in (M[M[e][6]][2] if M[e][6] else ()) if M[r][1] == 'Body' for i in M[r][3] for s in _solidos(M, i, m)]


def _caras(M, i):
    """Caras de una cáscara: cada una, su lista de contornos con los puntos en el sentido que manda el modelo."""
    return [[[tuple(M[p][0]) for p in M[M[b][0]][0]][::1 if M[b][1] == '.T.' else -1] for b in M[f][0]] for f in M[i][0]]


def _orientar(caras):
    """Las superficies sueltas no traen un sentido común: se voltean cara a cara. Solo hay volumen si cada arista la comparten dos caras."""
    if any(len(f) != 1 for f in caras):
        raise NoMedible('superficie con huecos')
    aristas = lambda ps: zip(ps, ps[1:] + ps[:1])
    vecinas = {}
    for k, (ps,) in enumerate(caras):
        for p, q in aristas(ps):
            vecinas.setdefault(frozenset((p, q)), []).append(k)
    if any(len(d) != 2 for d in vecinas.values()):
        raise NoMedible('superficie abierta')
    sal, cola = {0: caras[0][0]}, [0]
    while cola:
        k = cola.pop()
        for p, q in aristas(sal[k]):
            for j in vecinas[frozenset((p, q))]:
                if j not in sal:
                    sal[j] = caras[j][0][::-1] if (p, q) in aristas(caras[j][0]) else caras[j][0]
                    cola.append(j)
    if len(sal) != len(caras):
        raise NoMedible('superficie en varias partes')
    return [[sal[k]] for k in sorted(sal)]


def _vol(M, i):
    """-> (volumen de un ítem en unidades del modelo, si es exacto)"""
    t, a = M.tipo(i), M[i]
    if t == 'IFCMAPPEDITEM':
        if M[a[1]][3] not in (None, 1.):
            raise NoMedible('bloque escalado')
        q = [_vol(M, r) for r in M[M[a[0]][1]][3]]
        return sum(v for v, _ in q), all(e for _, e in q)
    if t in ('IFCBOOLEANRESULT', 'IFCBOOLEANCLIPPINGRESULT') and a[0] == '.DIFFERENCE.':
        return _vol(M, a[1])[0], False
    if t == 'IFCEXTRUDEDAREASOLID':
        c, hs = _perfil(M, a[0])
        area = lambda q: abs(sum(p[0] * r[1] - r[0] * p[1] for p, r in zip(q, q[1:] + q[:1]))) / 2
        return (area(c) - sum(map(area, hs))) * a[3] * abs(_unit(M[a[2]][0])[2]), True
    if t in ('IFCFACETEDBREP', 'IFCFACEBASEDSURFACEMODEL'):
        suelta, v = t == 'IFCFACEBASEDSURFACEMODEL', 0.
        for c in a[0] if suelta else a:
            caras = _caras(M, c)
            v += abs(sum(_dot(ps[0], _cruz(p, q)) for f in (_orientar(caras) if suelta else caras) for ps in f for p, q in zip(ps[1:], ps[2:])))
        return v / 6, True
    raise NoMedible(f'sólido {t}')


def volumen(M, e):
    q = [_vol(M, i) for r in M[M[e][6]][2] if M[r][1] == 'Body' for i in M[r][3]]
    if not q:
        raise NoMedible('elemento sin sólido')
    return sum(v for v, _ in q), all(x for _, x in q)


def _tramos(contornos, y):
    """Intervalos interiores (par-impar) de un juego de contornos en la recta y."""
    xs = sorted(p[0] + (y - p[1]) * (q[0] - p[0]) / (q[1] - p[1]) for c in contornos for p, q in zip(c, c[1:] + c[:1]) if (p[1] <= y) != (q[1] <= y))
    return list(zip(xs[::2], xs[1::2]))


def _largo(tramos):
    s, fin = 0., -math.inf
    for a, b in sorted(tramos):
        s += max(0., b - max(a, fin))
        fin = max(fin, b)
    return s


def _area(suma, resta, paso=.02):
    """Área de la unión de `suma` menos la unión de `resta`, por franjas; exacta en contornos ortogonales."""
    ys = sorted({round(p[1], 6) for g in suma + resta for c in g for p in c})
    total = 0.
    for a, b in zip(ys, ys[1:]):
        n = max(1, math.ceil((b - a) / paso))
        for k in range(n):
            y = a + (b - a) * (k + .5) / n
            r = [t for g in resta for t in _tramos(g, y)]
            total += (b - a) / n * (_largo([t for g in suma for t in _tramos(g, y)] + r) - _largo(r))
    return total


def _proyecta(solido, o, u, v):
    """Huella de un sólido en el plano (u, v): su base si se extruye perpendicular; si no, el rectángulo que lo encierra."""
    base, d = solido[1], solido[2]
    q = [[(_dot([c - e for c, e in zip(p, o)], u), _dot([c - e for c, e in zip(p, o)], v)) for p in c] for c in base]
    du, dv = _dot(d, u), _dot(d, v)
    if abs(du) + abs(dv) < 1e-6:
        return q
    ps = [r for p in q[0] for r in (p, (p[0] + du, p[1] + dv))]
    x0, x1, y0, y1 = min(p[0] for p in ps), max(p[0] for p in ps), min(p[1] for p in ps), max(p[1] for p in ps)
    return [[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]


def medir(M):
    """-> (losas, muros, sin medir). Áreas netas y brutas en m2, espesores y cotas en m; todo medido en el sólido."""
    esc = _escala(M)
    nivel = {e: M[M[r][5]] for r in M.ids('IFCRELCONTAINEDINSPATIALSTRUCTURE') for e in M[r][4]}
    vanos = {}
    for r in M.ids('IFCRELVOIDSELEMENT'):
        vanos.setdefault(M[r][4], []).append(M[r][5])
    losas, muros, fallas = [], [], []
    for e in M.ids('IFCSLAB', 'IFCWALLSTANDARDCASE', 'IFCWALL'):
        a, losa = M[e], M.tipo(e) == 'IFCSLAB'
        if losa and a[8] not in ('.FLOOR.', '.ROOF.'):
            continue                                    # zapatas, cabezales y descansos de escalera
        piso = nivel.get(e)
        d = dict(guid=a[0], tipo=re.sub(r':\d+$', '', a[2] or '').split(':', 1)[-1], nivel=piso[2] if piso else '-', cota=(piso[9] or 0.) * esc if piso else None)
        try:
            cuerpo = _cuerpo(M, e)
            huecos = [s for o in vanos.get(e, ()) for s in _cuerpo(M, o)]
            suma = [s for s in cuerpo if not s[0]]
            if not suma:
                raise NoMedible('elemento sin sólido')
            resta = [s for s in cuerpo if s[0]] + huecos
            o, h = suma[0][1][0][0], _dot(suma[0][2], suma[0][2]) ** .5
            n = _unit(suma[0][2])
            if losa:
                if any(abs(_dot(_unit(s[2]), n)) < .999 for s in suma):
                    raise NoMedible('losa formada por sólidos en varias direcciones')
                u = _unit([c - f for c, f in zip(suma[0][1][0][1], o)])
                v = _cruz(n, u)
                bruta = _area([_proyecta(s, o, u, v)[:1] for s in suma], [], .02 / esc)
                neta = _area([_proyecta(s, o, u, v) for s in suma], [_proyecta(s, o, u, v) for s in resta], .02 / esc)
                zs = [p[2] + k * s[2][2] for s in suma for p in s[1][0] for k in (0, 1)]
                losas.append(dict(d, espesor=h * esc, bruta=bruta * esc ** 2, neta=neta * esc ** 2, arriba=max(zs) * esc, inclinada=abs(n[2]) < .999))
                continue
            c = suma[0][1][0]
            lados = [[q - p for p, q in zip(c[k], c[k + 1])] for k in range(2)]
            if len(suma) > 1 or len(c) != 4 or abs(n[2]) < .999:
                raise NoMedible('muro que no es un prisma recto')
            lados.sort(key=lambda x: -_dot(x, x))
            u, v = _unit(lados[0]), (0., 0., 1.)
            q = [_proyecta(s, o, u, v) for s in resta]
            largo, esp = (_dot(x, x) ** .5 for x in lados)
            bruta = largo * h
            muros.append(dict(d, espesor=esp * esc, largo=largo * esc, alto=h * esc, bruta=bruta * esc ** 2,
                              neta=_area([_proyecta(suma[0], o, u, v)], q, .02 / esc) * esc ** 2 if q else bruta * esc ** 2,
                              base=min(o[2], o[2] + suma[0][2][2]) * esc))
        except NoMedible as x:
            fallas.append(dict(d, motivo=str(x)))
        except Exception as x:                          # un elemento raro no detiene el modelo
            fallas.append(dict(d, motivo=f'{type(x).__name__}: {x}'))
    return losas, muros, fallas


def _escala(M):
    """Metros por unidad del modelo; de paso deja en M.angulo los radianes por unidad de ángulo."""
    M.angulo, esc = 1., None
    for i in M.ids('IFCUNITASSIGNMENT'):
        for u in M[i][0]:
            t, a = M.tipo(u), M[u]
            if t == 'IFCSIUNIT' and a[1] == '.LENGTHUNIT.':
                esc = {None: 1., '.MILLI.': .001, '.CENTI.': .01}.get(a[2])
            elif t == 'IFCCONVERSIONBASEDUNIT':
                f = M[a[3]][0]
                f = f[-1] if isinstance(f, list) else f
                if a[1] == '.PLANEANGLEUNIT.':
                    M.angulo = f
                elif a[1] == '.LENGTHUNIT.':
                    s = M[M[a[3]][1]]
                    esc = f * {None: 1., '.MILLI.': .001, '.CENTI.': .01}.get(s[2], 1.)
    if esc is None:
        raise ValueError('el modelo no dice en qué unidad de longitud está')
    return esc
