"""Lee rotulos de refuerzo de un plano PDF vectorial (texto exportado desde Revit)."""
import re
from functools import lru_cache

import pdfplumber
from pdfminer.psparser import PSBaseParser

NUM = {2: ('1/4"', .249), 3: ('3/8"', .56), 4: ('1/2"', .994), 5: ('5/8"', 1.552), 6: ('3/4"', 2.235),
       7: ('7/8"', 3.042), 8: ('1"', 3.973), 9: ('1 1/8"', 5.06), 10: ('1 1/4"', 6.404),
       84: ('Malla 84', 18.84), 106: ('Malla 106', 23.75),     # mallas: kg por panel de 2.35 x 6.00
       **{n: (f'Malla {n}', round(190 * d * d * .0061654, 2)) for n, d in ((131, 5), (159, 5.5), (188, 6), (221, 6.5), (257, 7), (335, 8))}}     # nominal: 190 m de alambre c/0,15 por panel

N = r'(\d+(?:[.,]\d+)?)'
PATRONES = [
    ('transversal', re.compile(rf'^(\d+)\s*([EG])\s*#(\d+)\s*(?:@|a)\s*{N}$')),
    ('losa', re.compile(rf'^(\d+)\s*#(\d+)\s*(?:@|a)\s*{N}\s*L\s*=\s*{N}$')),
    ('longitudinal', re.compile(rf'^((?:\d+\s*#\d+)(?:\s*\+\s*\d+\s*#\d+)*)\s*L\s*=\s*{N}\s*(?:\((\d)\))?$')),
]
# "#12-34" es una direccion, no una barra
PARECE_REFUERZO = re.compile(r'#\s*\d{1,2}(?![\dA-Z]|-\d\d\b)|\bL\s*=\s*\d|\d\s*[EG]\s*#')


_octal = PSBaseParser._parse_string_1


def _octal_tolerante(self, s, i):
    # Ghostscript escribe rutas de Windows sin escapar en el titulo ("PDF\\445..."). La norma PDF manda
    # ignorar el desborde del octal; pdfminer aborta y se perderia el plano completo.
    if len(self.oct) == 3 and int(self.oct, 8) > 255:
        self.oct = b'%o' % (int(self.oct, 8) & 255)
    return _octal(self, s, i)


PSBaseParser._parse_string_1 = _octal_tolerante


def textos(pagina):
    """Reconstruye cada rotulo siguiendo el orden de escritura del PDF, no la posicion:
    asi dos textos superpuestos en el plano no se mezclan."""
    salida, act = [], []

    def cerrar():
        if act:
            t = ''.join(c['text'] for c in act).strip()
            if t:
                salida.append({'texto': re.sub(r'\s+', ' ', t), 'h': act[0]['upright'], 'tam': act[0]['size'],
                               'x': (min(c['x0'] for c in act) + max(c['x1'] for c in act)) / 2,
                               'y': (min(c['top'] for c in act) + max(c['bottom'] for c in act)) / 2,
                               'x0': min(c['x0'] for c in act), 'x1': max(c['x1'] for c in act),
                               'y0': min(c['top'] for c in act), 'y1': max(c['bottom'] for c in act)})
        act.clear()

    for c in pagina.chars:
        if act:
            a = act[-1]
            s = max(a['size'], c['size']) if c['upright'] else a['x1'] - a['x0']
            if c['upright']:
                junto = abs(c['top'] - a['top']) < s * .3 and -s * .3 < c['x0'] - a['x1'] < s * .9
            else:
                junto = abs(c['x0'] - a['x0']) < s * .3 and -s * .3 < a['top'] - c['bottom'] < s * .9
            # en texto girado pdfplumber reporta como tamano el ancho de cada letra: no sirve para separar
            otro = c['upright'] and abs(a['size'] - c['size']) > .1
            if a['upright'] != c['upright'] or otro or not junto:
                cerrar()
        act.append(c)
    cerrar()
    # el mismo rotulo dibujado dos veces en el mismo punto cuenta una vez
    vistos, unicos = set(), []
    for t in salida:
        k = (t['texto'], round(t['x']), round(t['y']))
        if k not in vistos:
            vistos.add(k)
            unicos.append(t)
    return unicos


def interpretar(t):
    """-> lista de barras; [] si no es rotulo de refuerzo; None si lo parece y no se entiende."""
    s = t['texto']
    for tipo, p in PATRONES:
        m = p.match(s)
        if not m:
            continue
        if tipo == 'transversal':
            return [dict(tipo=m[2], cant=int(m[1]), num=int(m[3]), sep=_f(m[4]), L=None)]
        if tipo == 'losa':
            return [dict(tipo='R', cant=int(m[1]), num=int(m[2]), sep=_f(m[3]), L=_f(m[4]))]
        # el sufijo (1), (2) o (3) de las vigas aereas es la forma: recta, un gancho, dos ganchos
        return [dict(tipo='R', cant=int(a), num=int(b), sep=None, L=_f(m[2]), **({'forma': int(m[3]) - 1} if m[3] else {}))
                for a, b in re.findall(r'(\d+)\s*#(\d+)', m[1])]
    return None if PARECE_REFUERZO.search(s) else []


def _f(s):
    return float(s.replace(',', '.'))


@lru_cache(maxsize=1)      # clasificar y medir usan el mismo plano: se lee una vez
def abrir(ruta):
    with pdfplumber.open(ruta) as pdf:
        return [(i, p, textos(p)) for i, p in enumerate(pdf.pages, 1)]
