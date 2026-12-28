"""Despiece de columnas: alzados "COL n" con estribos por tramo a la izquierda y barras T1, T2, T3 giradas."""
import re
from collections import Counter

from lector import NUM, abrir, interpretar
from vigas import DB, GANCHO_EST, _revisar_barra, barras_dibujadas, medir

TITULO = re.compile(r'COL\s*\w+$')
JUEGO = re.compile(r'(\d+)\s*#(\d+)\s*(?:@|a)\s*(\d+)$')
EN_PLANTA = re.compile(r'Col\s*(\d\w*)$')       # localizacion de columnas


def es_columnas(T):
    return any(TITULO.match(t['texto']) for t in T) and any(JUEGO.match(t['texto']) for t in T)


def localizadas(T):
    return Counter('COL ' + m[1] for t in T if (m := EN_PLANTA.match(t['texto'])))


class _Girada:
    """Vista de la pagina con x e y cambiados, para medir barras verticales con la misma rutina de las vigas."""
    def __init__(self, pag):
        self.lines = [dict(linewidth=l['linewidth'], x0=l['top'], x1=l['bottom'], top=l['x0'], bottom=l['x1']) for l in pag.lines]


def _medidas(T):
    """Detalle "COLUMNAS 30x80" -> (estribo a, estribo b, gancho largo, gancho corto, g)"""
    for t in T:
        if not (m := re.match(r'COLUMNAS (\d+)x(\d+)', t['texto'])):
            continue
        n = sorted({float(u['texto']) for u in T if re.fullmatch(r'0\.\d\d', u['texto']) and 0 < t['y'] - u['y'] < 260 and abs(u['x'] - t['x']) < 200})
        if len(n) == 5 and max(n) < int(m[2]) / 100:      # g < estribo corto < gancho corto < estribo largo < gancho largo
            return n[1], n[3], n[4], n[2], n[0]


def leer_plano(ruta, hoja, al):
    sal = []
    for _, pag, T in abrir(ruta):
        escala = next((int(m[1]) for t in T if (m := re.fullmatch(r'1 ?: ?(\d+)', t['texto']))), None)
        dibujo, med = barras_dibujadas(_Girada(pag)), _medidas(T)
        gruesas = [l for l in pag.lines if l['linewidth'] > 1.5]
        for t in sorted((t for t in T if TITULO.match(t['texto'])), key=lambda t: t['x']):
            v = dict(hoja=hoja, nombre=t['texto'], barras=[], aerea=True, son=1)
            suyos = [u for u in T if -150 < u['x'] - t['x'] < 110 and u['y'] < t['y'] - 25]
            for u in suyos:
                if not u['h']:
                    bs = interpretar(u)
                    if bs is None:
                        al.append((hoja, v['nombre'], 'ALTA', 'Lectura', f'Rótulo sin interpretar: "{u["texto"]}" (x={u["x"]:.0f}, y={u["y"]:.0f}).'))
                    v['barras'] += [dict(b, texto=u['texto'], x=u['y'], y=u['x']) for b in bs or ()]
            medir(v, dibujo, escala)
            for b in v['barras']:
                _revisar_barra(b, v, al)
            _transversal(v, t, suyos, med, gruesas, al)
            _revisar(v, t, T, suyos, al)
            sal.append(v)
    return sal


def _transversal(v, t, suyos, med, gruesas, al):
    h, n = v['hoja'], v['nombre']
    juegos = [(int(m[1]), int(m[2]), int(m[3]), u) for u in suyos if (m := JUEGO.match(u['texto']))]
    v['juegos'] = sorted(juegos, key=lambda j: j[3]['y'])
    # ganchos sueltos del despiece de la seccion, dibujado a la derecha del titulo
    despiece = [l for l in gruesas if 130 < l['x0'] - t['x'] < 300 and -110 < l['top'] - t['y'] < -60]
    cortos = len({round(l['x0']) for l in despiece if l['bottom'] - l['top'] > 20})
    largos = len({round(l['top']) for l in despiece if l['x1'] - l['x0'] > 60})
    if not med or not juegos or not cortos:
        al.append((h, n, 'ALTA', 'Lectura', 'No se leyó la medida de estribos y ganchos o su cantidad por sección. No se cuantifica el refuerzo transversal.'))
        return
    a, b, gl, gc, g = med
    for num, sep in sorted({j[1:3] for j in juegos}):
        cant = sum(j[0] for j in juegos if j[1:3] == (num, sep))
        base = dict(num=num, sep=sep, L=None, g=g, texto=f'#{num} @ {sep} ({cant} juegos)')
        v['barras'].append(dict(base, tipo='E', cant=cant, a=a, b=b, corte=2 * (a + b) + 2 * g))
        for veces, largo in ((cortos, gc), (largos, gl)):
            if veces:
                v['barras'].append(dict(base, tipo='G', cant=cant * veces, a=largo, b=None, corte=largo + 2 * g))


def _revisar(v, t, T, suyos, al):
    h, n = v['hoja'], v['nombre']
    R = [b for b in v['barras'] if b['tipo'] == 'R']
    cortas = dict.fromkeys(b['texto'] for b in R if b.get('corto'))
    if cortas:
        al.append((h, n, 'MEDIA', 'Coherencia', f'La L rotulada no alcanza para el tramo dibujado más un gancho estándar de 12 db: {"; ".join(cortas)}. Se respeta la L y se figura con gancho estándar.'))
    if len({b['num'] for b in R}) > 1:
        al.append((h, n, 'MEDIA', 'Coherencia', f'La columna cambia de diámetro en altura: {", ".join(f"{b["texto"]}" for b in sorted(R, key=lambda b: -b["x"]))}. Se cuantifica como está en el plano; confirmar que no sea un error de rótulo.'))
    alturas = sum(float(u['texto']) for u in T if re.fullmatch(r'\d\.\d\d', u['texto']) and 70 < u['x'] - t['x'] < 110 and u['y'] < t['y'] - 25)
    cub = sum(c * s / 100 for c, _, s, _ in v['juegos'])
    v['cobertura'] = cub / alturas if alturas else None
    if alturas and not .9 <= cub / alturas <= 1.1:
        al.append((h, n, 'MEDIA', 'Coherencia', f'Los estribos cubren {cub:.2f} m de {alturas:.2f} m de altura ({cub / alturas:.0%}).'))
    # seccion bajo el titulo: refuerzo dibujado contra rotulado, y cuantia
    planta = ''.join(u['texto'] for u in T if re.fullmatch(r'(T[1-9])+', u['texto']) and abs(u['x'] - t['x']) < 100 and 30 < u['y'] - t['y'] < 130)
    en_seccion = Counter(re.findall(r'T\d', planta))
    # la capa se reconoce por el rotulo T al pie, debajo de la barra mas cercana
    pies = [u for u in T if re.fullmatch(r'T\d', u['texto']) and abs(u['x'] - t['x']) < 90 and -50 < u['y'] - t['y'] < -20]
    capas = {}
    for b in R:
        if pies:
            capas.setdefault(min(pies, key=lambda p: abs(p['x'] - b['y']))['texto'], set()).add(b['cant'])
    for k, cants in capas.items():
        if en_seccion[k] and cants != {en_seccion[k]}:
            al.append((h, n, 'ALTA', 'Coherencia', f'{k}: el alzado rotula {sorted(cants)} barras y la sección dibuja {en_seccion[k]}.'))
    sec = next((m for u in T if abs(u['x'] - t['x']) < 260 and u['y'] < t['y'] and (m := re.fullmatch(r'(\d\d+)x(\d\d+)', u['texto']))), None)
    seps = [s for *_, s, _ in v['juegos']]
    if sec and seps and R:
        lado = min(int(sec[1]), int(sec[2]))
        area = sum(c * DB[min(b['num'] for b in R)] ** 2 * .7854 * 1e4 for c in en_seccion.values()) / (int(sec[1]) * int(sec[2]))
        if en_seccion and not .01 <= area <= .04:
            al.append((h, n, 'REVISAR', 'NSR-10', f'Cuantía longitudinal {area:.2%}, fuera de 1 % a 4 % (C.21.3.5.2, DMO).'))
        tope = min(8 * DB[min(b['num'] for b in R)], 16 * DB[v['juegos'][0][1]], lado / 300, .15) * 100
        if min(seps) > tope + .5:
            al.append((h, n, 'REVISAR', 'NSR-10', f'Estribos de confinamiento cada {min(seps)} cm; el máximo es {tope:.0f} cm (C.21.3.5.6, DMO).'))
        if max(seps) > 2 * min(seps):
            al.append((h, n, 'REVISAR', 'NSR-10', f'Fuera del confinamiento hay estribos cada {max(seps)} cm, más del doble de {min(seps)} cm (C.21.3.5.11, DMO).'))
