"""Pilas (cuadro de pilas y su localizacion) y vigas de fundacion definidas en planta con un esquema general."""
import math
import re
from collections import Counter, defaultdict

from lector import abrir
from vigas import DB, GANCHO_90, GANCHO_EST, L_COMERCIAL, RECUB

PILA = re.compile(r"P\d+[*']?$")
VF = re.compile(r'(V-F\w*)\s*\((\d+)x(\d+)\)$')
TRASLAPO_ESTRIBO, GANCHO_ESTRIBO_PILA = .40, .20      # estribo circular de las cartillas DL-NET revisadas


def es_pilas(T):
    return any('CUADRO DE PILAS' in t['texto'] for t in T) and any(PILA.match(t['texto']) for t in T)


def es_planta_vf(T):
    return any(VF.match(t['texto']) for t in T) and any(t['texto'].startswith('ESQUEMA GENERAL') for t in T)


def traslapo(num, fc=21):
    """Empalme clase B en traccion, NSR-10 C.12.2.2 y C.12.15, fy 420 MPa, sin factores de ubicacion ni recubrimiento epoxico."""
    return 1.3 * 420 / ((2.1 if num <= 6 else 1.7) * math.sqrt(fc)) * DB[num]


def _num(s):
    return float(s.replace(',', '.'))


def leer_pilas(ruta, hoja, al):
    sal = []
    for _, _, T in abrir(ruta):
        cuadro, planta = {}, Counter()
        for t in T:
            if PILA.match(t['texto']):
                fila = ' '.join(u['texto'] for u in sorted(T, key=lambda u: u['x']) if abs(u['y'] - t['y']) < 4 and 0 < u['x'] - t['x'] < 520)
                if 'L=Total' in fila:
                    cuadro[t['texto']] = fila
                else:
                    planta[t['texto']] += 1
        zonas = [(int(m[1]), int(m[2]), _num(m[3]), t['texto']) for t in T if (m := re.match(r'(\d+)\s*E\s*#(\d+)\s*a\s*(0?[.,]\d+)$', t['texto']))]
        viga = _alto_viga(T)
        for n, son in planta.items():
            fila = cuadro.get(n, '')
            m = re.search(r'((?:\d+\s*#\d+\s*\+\s*)*\d+\s*#\d+)\s*a\s*[\d.,]+\s*L=Total', fila)
            e = re.search(r'E\s*#(\d+)\s*a\s*([\d.,]+)', fila)
            H = re.search(r'([\d.,]+)\s*m\b', fila)
            df = re.match(r'\d[.,]\d+', fila)
            if not (m and e and H and df and zonas):
                al.append((hoja, n, 'ALTA', 'Lectura', f'Hay {son} pilas {n} en planta y su fila del cuadro o el detalle no se leen completos: "{fila}". No se cuantifican.'))
                continue
            largo, diam = _num(H[1]) + viga, _num(df[0]) - 2 * RECUB
            v = dict(hoja=hoja, nombre=n, barras=[], son=son)
            nums = set()
            for c, num in re.findall(r'(\d+)\s*#(\d+)', m[1]):
                nums.add(int(num))
                v['barras'] += _piezas(int(c), int(num), largo, traslapo(int(num)), 1, f'As1 {m[0]}')
            resto = math.ceil((largo - sum(q * s for q, _, s, _ in zonas)) / _num(e[2]) - 1e-9)
            for q, d, sep, txt in zonas + [(resto, int(e[1]), _num(e[2]), f'As2 {e[0]}')]:
                v['barras'].append(dict(tipo='C', cant=q, num=d, sep=sep * 100, L=None, a=diam, b=TRASLAPO_ESTRIBO, g=GANCHO_ESTRIBO_PILA,
                                        texto=txt, corte=math.pi * diam + TRASLAPO_ESTRIBO + 2 * GANCHO_ESTRIBO_PILA))
            sal.append(v)
            al.append((hoja, n, 'MEDIA', 'Alcance', f'Longitud ESTIMADA: {largo:.2f} m con la profundidad aproximada del cuadro; la cota la define el ingeniero de suelos. Gancho en un extremo, barras de {L_COMERCIAL:.0f} m y traslapo de '
                       + ' y '.join(f'{traslapo(k):.2f} m en #{k}' for k in sorted(nums)) + ' (NSR-10 C.12.15, clase B), que el plano no indica. Con barras de 6 m hay más traslapos.'))
    return sal


def _alto_viga(T):
    """Si la pila remata bajo la viga (detalle con "Columna"), sus barras suben el alto de esa viga: primera cota del detalle."""
    col = next((t for t in T if t['texto'] == 'Columna'), None)
    n = [t for t in T if col and re.fullmatch(r'\d\.\d\d', t['texto']) and 150 < t['x'] - col['x'] < 280 and 0 < t['y'] - col['y'] < 200]
    return _num(min(n, key=lambda t: t['y'])['texto']) if n else 0


def _piezas(cant, num, total, trasl, ganchos, texto):
    """Reparte una barra continua en tramos de maximo 12 m; los ganchos van en los extremos."""
    g = GANCHO_90[num]
    total += ganchos * g
    n = 1 if total <= L_COMERCIAL else math.ceil((total - trasl) / (L_COMERCIAL - trasl) - 1e-9)
    largos = [L_COMERCIAL] * (n - 1) + [total + (n - 1) * trasl - (n - 1) * L_COMERCIAL]
    sal = Counter((round(x, 2), ganchos if n == 1 else int(i == 0 or i == n - 1 and ganchos > 1) if ganchos else 0) for i, x in enumerate(largos))
    return [dict(tipo='R', cant=cant * q, num=num, sep=None, L=x, corte=x, ganchos=k, sobra=k * g, recto=x - k * g, opuestos=False, texto=texto)
            for (x, k), q in sal.items()]


def leer_vf(ruta, hoja, al):
    sal = []
    for _, _, T in abrir(ruta):
        todo = ' '.join(t['texto'] for t in T)
        rot = [(t, m) for t in T if (m := VF.match(t['texto']))]
        barras = Counter(m[0] for t in T if (m := re.fullmatch(r'(\d+)\s*#(\d+)', t['texto'])))
        est = Counter(m[0] for t in T if (m := re.fullmatch(r'E\s*#(\d+)\s*@\s*(\d+)', t['texto'])))
        tr = re.search(r'traslapos de ([\d.]+) m', todo)
        if len(barras) != 1 or len(est) != 1 or not tr or len({m.groups() for _, m in rot}) != 1:
            al.append((hoja, '-', 'ALTA', 'Lectura', 'Las vigas de fundación en planta no tienen un único esquema general de despiece legible. No se cuantifican.'))
            continue
        cant, num = map(int, re.findall(r'\d+', next(iter(barras))))
        numE, sep = map(int, re.findall(r'\d+', next(iter(est))))
        _, a, b = rot[0][1].groups()
        a, b = int(a) / 100 - 2 * RECUB, int(b) / 100 - 2 * RECUB
        # cada viga es la fila (o columna) de rotulos; su luz es la cota entre ejes que queda en la misma posicion
        cotas = [t for t in T if re.fullmatch(r'\d+\.\d\d', t['texto']) and (t['tam'] > 7 or not t['h'])]
        filas = defaultdict(list)
        for t, _ in rot:
            eje, pos = ('y', 'x') if t['h'] else ('x', 'y')
            luz = [c for c in cotas if c['h'] == t['h'] and abs(c[pos] - t[pos]) < 12]
            k = next((k for k in filas if k[0] == eje and abs(k[1] - t[eje]) < 8), (eje, t[eje]))
            filas[k].append((t[pos], _num(min(luz, key=lambda c: abs(c[eje] - t[eje]))['texto']) if luz else None))
        grupos = Counter()
        for (eje, _), luces in filas.items():
            luces = [l for _, l in sorted(luces, key=lambda p: p[0])]
            if None in luces:
                al.append((hoja, 'V-F', 'ALTA', 'Lectura', f'Una viga de fundación {"horizontal" if eje == "y" else "vertical"} no tiene todas las luces legibles. No se cuantifica.'))
            else:
                grupos[eje, tuple(luces)] += 1
        for (eje, luces), son in grupos.items():
            L = sum(luces)
            g = GANCHO_EST[numE]
            v = dict(hoja=hoja, nombre=f'V-Fu {hoja} L={L:.2f}', son=son, barras=_piezas(2 * cant, num, L, _num(tr[1]), 2, f'{cant}#{num} arriba y abajo'))
            v['barras'].append(dict(tipo='E', cant=math.ceil(L / sep * 100 - 1e-9) + 1, num=numE, sep=sep, L=None, a=a, b=b, g=g, corte=2 * (a + b) + 2 * g, texto=f'E#{numE} @ {sep}'))
            sal.append(v)
        if sal:
            al.append((hoja, 'V-F', 'MEDIA', 'Alcance', f'El plano solo trae un esquema general: las barras se reparten en tramos de 12 m con traslapo de {tr[1]} m sobre la longitud entre ejes. La posición de los empalmes la define obra.'))
    return sal
