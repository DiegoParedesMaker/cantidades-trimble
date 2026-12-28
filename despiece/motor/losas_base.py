"""Malla electrosoldada del refuerzo base de losas: capas del recuadro de la planta y área medida en el dibujo."""
import re
from collections import Counter

from lector import NUM, abrir

# Panel comercial en metros; el peso por panel está en lector.NUM
PANEL = (2.35, 6.00)
AREA_UTIL = 11.6                 # m2 por panel descontando traslapos; el mismo valor de las memorias manuales revisadas
MALLA = re.compile(r'MALLA\s+[A-Z]*[- ]?0?(\d+)\s+(SUPERIOR|INFERIOR)$')

COTA = re.compile(r'\d{1,2}\.\d\d')


def capas(T):
    return [(int(m[1]), m[2]) for t in T if (m := MALLA.match(t['texto']))]


def _pt_por_metro(T):
    """Escala real del dibujo: distancia entre cotas vecinas iguales (7.20 | 7.20). No se fía de la escala rotulada."""
    cotas = [t for t in T if t['h'] and COTA.fullmatch(t['texto']) and float(t['texto']) >= 1]
    r = Counter()
    for t in cotas:
        d = [s['x'] - t['x'] for s in cotas if s['texto'] == t['texto'] and abs(s['y'] - t['y']) < 1 and s['x'] - t['x'] > 5]
        if d:
            r[round(min(d) / float(t['texto']), 1)] += 1
    if max(r.values(), default=0) < 2:       # un solo vano por planta: distancia entre los ejes que encierran la cota
        r.clear()
        ejes = [t for t in T if t['h'] and re.fullmatch(r'[A-Z]|\d{1,2}', t['texto'])]
        for t in cotas:
            for a in ejes:
                for b in ejes:
                    if a['x'] < b['x'] and abs(a['y'] - b['y']) < 1 and abs(a['x'] + b['x'] - 2 * t['x']) < 4 and 0 < t['y'] - a['y'] < 100:
                        r[round((b['x'] - a['x']) / float(t['texto']), 1)] += 1
    v, n = r.most_common(1)[0] if r else (None, 0)
    return v if n > 1 else None


def leer(ruta, hoja, elem, al):
    """-> lista de barras tipo M (vacía si no se pudo medir)."""
    sal = []
    for _, pag, T in abrir(ruta):
        cs, k = capas(T), _pt_por_metro(T)
        if not cs:
            continue
        # la extensión de la malla se dibuja con una diagonal, a veces partida por el símbolo
        diag = [l for l in pag.lines if abs(l['x1'] - l['x0']) > 100 and abs(l['bottom'] - l['top']) > 30]
        if not k or not diag:
            al.append((hoja, elem, 'ALTA', 'Lectura', 'Refuerzo base en malla: no se pudo medir el área de la losa en el dibujo. No se cuantifica.'))
            continue
        x0, x1 = min(l['x0'] for l in diag), max(l['x1'] for l in diag)
        y0, y1 = min(l['top'] for l in diag), max(l['bottom'] for l in diag)
        largas = [l['top'] for l in pag.lines if abs(l['top'] - l['bottom']) < .2 and l['x1'] - l['x0'] > .7 * (x1 - x0) and y0 - k < l['top'] < y1 + k
                  and not any(abs(t['y'] - l['top']) < 10 and COTA.fullmatch(t['texto']) for t in T)]      # no confundir la linea de cota con el borde
        if not largas:
            al.append((hoja, elem, 'ALTA', 'Alcance', 'Refuerzo base en malla: la losa no es rectangular y el aplicativo todavía no mide ese contorno. No se cuantifica.'))
            continue
        # si la diagonal no llega al borde de la losa, se extiende hasta el contorno (menos de 1 m)
        y0, y1 = min(largas + [y0]), max(largas + [y1])
        area = (x1 - x0) * (y1 - y0) / k ** 2
        al.append((hoja, elem, 'REVISAR', 'Medición', f'Malla estimada con el rectángulo de la losa: {(x1 - x0) / k:.2f} x {(y1 - y0) / k:.2f} m = {area:.0f} m2, sin descontar escaleras ni ductos, y {AREA_UTIL} m2 útiles por panel. Ajustar con el plano de modulación.'))
        for num, c in cs:
            if num not in NUM or num < 20:
                al.append((hoja, elem, 'ALTA', 'Alcance', f'Malla {num}: no hay peso definido. No se cuantifica.'))
                continue
            sal.append(dict(tipo='M', num=num, cant=-int(-area // AREA_UTIL), sep=None, a=PANEL[0], b=PANEL[1], corte=1, texto=f'MALLA {num} {c}'))
    return sal
