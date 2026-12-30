"""Lectura rápida de PDF: atajos sobre pdfminer y pdfplumber, que en planos con cientos de miles de trazos gastan casi todo el tiempo.
El resultado es el mismo que entregan las bibliotecas; solo se dejan los datos que usan los lectores."""
import os
import pickle
import re

import pdfplumber
from pdfminer.layout import LTChar, LTContainer, LTCurve, LTLine, LTRect
from pdfminer.pdfinterp import PDFContentParser
from pdfminer.psparser import KWD, PSBaseParser

_B = rb'[\x00\t\n\x0c\r ]'
# números seguidos de un operador, que es casi todo el contenido de un plano; lo demás sigue por el camino normal
_ORDEN = re.compile(_B + rb'*((?:[-+]?(?:\d+\.?\d*|\.\d+)' + _B + rb'+)*)([A-Za-z]+\*?)(?=' + _B + rb')')
_APARTE = {b'true', b'false', b'BI', b'ID', b'EI'}
_normal = PDFContentParser.nextobject


def _nextobject(self):
    if not self.results and not self._tokens and not self.context and not self.curstack and self._parse1 == self._parse_main:
        m = _ORDEN.match(self.buf, self.charpos)
        if m and m[2] not in _APARTE:
            pos = self.bufpos + self.charpos
            self.charpos = m.end()
            self.results += [(pos, float(n) if b'.' in n else int(n)) for n in m[1].replace(b'\x00', b' ').split()]
            self.results.append((pos, KWD(m[2])))
    return self.results.pop(0) if self.results else _normal(self)


PDFContentParser.nextobject = _nextobject
PDFContentParser.BUFSIZ = 1 << 20

_octal = PSBaseParser._parse_string_1


def _octal_tolerante(self, s, i):
    # Ghostscript escribe rutas de Windows sin escapar en el titulo ("PDF\\445..."). La norma PDF manda
    # ignorar el desborde del octal; pdfminer aborta y se perderia el plano completo.
    if len(self.oct) == 3 and int(self.oct, 8) > 255:
        self.oct = b'%o' % (int(self.oct, 8) & 255)
    return _octal(self, s, i)


PSBaseParser._parse_string_1 = _octal_tolerante


class Hoja:
    """Lo que usan los lectores de una página, sin depender del PDF abierto: se puede guardar y pasar de un proceso a otro."""

    def __init__(self, p):
        self.width, self.height, self.rotation = p.width, p.height, p.rotation
        self.chars, self.lines, self.rects, self.curves = [], [], [], []
        x0, arriba = p.mediabox[:2]
        alto = p.height + arriba

        def anotar(objetos):
            for o in objetos:
                if isinstance(o, LTContainer):
                    anotar(o._objs)
                    continue
                d = dict(x0=o.x0 + x0, x1=o.x1 + x0, top=p.height - o.y1 + arriba, bottom=p.height - o.y0 + arriba, width=o.width, height=o.height) if isinstance(o, (LTChar, LTCurve)) else None
                if isinstance(o, LTChar):
                    d.update(text=o.get_text(), fontname=str(o.fontname), size=o.size, upright=o.upright, matrix=o.matrix)
                    self.chars.append(d)
                elif d:
                    d.update(linewidth=o.linewidth, stroking_color=o.stroking_color, non_stroking_color=o.non_stroking_color, fill=o.fill,
                             pts=[(x0 + x, alto - y) for x, y in o.pts])
                    (self.lines if isinstance(o, LTLine) else self.rects if isinstance(o, LTRect) else self.curves).append(d)
        anotar(p.layout._objs)


def hojas(ruta):
    """Hojas del PDF. Si otro proceso ya lo leyó, dejó el resultado al lado en .pkl."""
    if os.path.exists(ruta + '.pkl'):
        with open(ruta + '.pkl', 'rb') as f:
            return pickle.load(f)
    with pdfplumber.open(ruta) as pdf:
        return [Hoja(p) for p in pdf.pages]


def guardar(ruta):
    """Lee un PDF y deja sus hojas en .pkl"""
    r = pickle.dumps(hojas(ruta), 5)
    with open(ruta + '.pkl', 'wb') as f:
        f.write(r)
