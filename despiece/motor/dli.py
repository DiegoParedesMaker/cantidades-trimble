"""Lee y escribe cartillas .dli de DL-NET (formato deducido de archivos reales).

Registro: [double posicion del siguiente registro, base 1][int16 largo][texto cp1252][2 bytes de relleno]
"""
import math
import re
import struct

FIN = 'FINALDEARCHIVORANDOM'


def leer(ruta):
    b = open(ruta, 'rb').read()
    regs, p = [], 0
    while p + 10 <= len(b):
        sig, n = struct.unpack_from('<dH', b, p)
        regs.append((b[p + 10:p + 10 + n].decode('cp1252', 'surrogateescape'), b[p + 10 + n:p + 12 + n]))
        p += 12 + n
        if regs[-1][0] == FIN:
            break
        if sig != p + 1:
            raise ValueError(f'{ruta}: registro {len(regs)} no sigue la estructura esperada')
    if regs[-1][0] != FIN:
        raise ValueError(f'{ruta}: archivo incompleto')
    return regs


def escribir(ruta, regs):
    sal, p = bytearray(), 0
    for txt, relleno in regs:
        d = txt.encode('cp1252', 'surrogateescape')
        ini, p = p, p + 12 + len(d)
        # el ultimo registro apunta a si mismo y no lleva relleno
        sig, relleno = (ini, b'') if txt == FIN else (p, relleno)
        sal += struct.pack('<dH', sig + 1, len(d)) + d + relleno
    open(ruta, 'wb').write(sal)


def _reg(txt):
    return txt, FIN[len(txt):len(txt) + 2].ljust(2, '\0').encode()


def _tramo(regs):
    """Indices [ini, fin) del bloque de elementos y las filas con las cantidades."""
    ini = max(i for i, (t, _) in enumerate(regs) if t.startswith('"XX-335"')) + 1
    p = ini + 1
    for _ in range(int(regs[ini][0])):
        p += 2 + int(regs[p + 1][0])
    # sigue el numero de columnas de cantidades y, por columna: nombre, marca, cantidades
    if regs[p + 1][0] != 'Total':
        raise ValueError('no se encontro el cierre del bloque de elementos')
    return ini, p, [p + 3 + 3 * k for k in range(int(regs[p][0]))]


def elementos(regs):
    ini, fin, (q, *_) = _tramo(regs)
    cants, sal, p = [int(x) for x in regs[q][0].split()], [], ini + 1
    for c in cants:
        n = int(regs[p + 1][0])
        sal.append((regs[p][0], c, [t for t, _ in regs[p + 2:p + 2 + n]]))
        p += 2 + n
    if p != fin:
        raise ValueError('las cantidades no coinciden con los elementos')
    return sal


def con_elementos(regs, elems):
    """Copia de la cartilla plantilla con otros elementos: [(nombre, cantidad, [lineas])]."""
    ini, fin, filas = _tramo(regs)
    nuevo = [_reg(f' {len(elems)}')]
    for nombre, _, lineas in elems:
        nuevo += [_reg(nombre), _reg(f' {len(lineas)}')] + [_reg(x) for x in lineas]
    cola = list(regs[fin:])
    for f in filas:
        cola[f - fin] = _reg(''.join(f' {c} ' for _, c, _ in elems))
    return regs[:ini] + nuevo + cola


DIAM = {2: '1/4¨', 3: '3/8¨', 4: '1/2¨', 5: '5/8¨', 6: '3/4¨', 7: '7/8¨', 8: '1¨', 9: "11/8''", 10: '11/4¨'}
NUM = {v: k for k, v in DIAM.items()}
MAXIMO = 14      # DL-NET rechaza piezas de 14 m o más


def piezas_espiral(num, largo, barra=12.):
    """Una espiral larga en piezas de una barra, con traslapo de 48 db y mínimo 0,30 m (NSR-10 C.7.10.4.5)."""
    if largo <= barra:
        return [dict(cant=1, corte=largo)]
    t = max(.3, round(48 * num * .0254 / 8, 2))
    n = math.ceil((largo - t) / (barra - t) - 1e-6)
    return [dict(cant=n - 1, corte=barra), dict(cant=1, corte=round(largo + (n - 1) * (t - barra), 2))]


def num(v):
    s = f'{v:.3f}'.rstrip('0').rstrip('.')
    return s[1:] if s.startswith('0.') else s


def linea(b):
    if b['tipo'] == 'M':
        return f'{b["cant"]}  M  "XX-{b["num"]:03d}"  {num(b["a"])}*{b["b"]:.1f}  '
    d = f'"{DIAM[b["num"]]}"'
    if b['tipo'] == 'E':
        return f'{b["cant"]}  E  {d}  {num(b["a"])}*{num(b["b"])}   G{num(b["g"])}   F0/45'
    if b['tipo'] == 'C':      # estribo circular: diametro / traslapo
        return f'{b["cant"]}  C  {d}  {num(b["a"])}/{num(b["b"])}   G{num(b["g"])}   F45/45'
    if b['tipo'] == 'S':      # resorte: vueltas / diametro
        return f'{b["cant"]}  R  {d}  {num(b["corte"] / math.pi / b["a"])}/{num(b["a"])}   G0'
    if b['tipo'] == 'G':
        return f'{b["cant"]}  G  {d}  {num(b["a"])}   G{num(b["g"])}/{num(b["g"])}   F{b.get("f", "0/0")}'
    # sin letra, DL-NET toma la medida como longitud total con ganchos incluidos: igual que la L del plano
    g = b.get('ganchos') or 0
    pata = f'L{num(round(b["sobra"] / g, 2))}' if g else ''
    segunda = ('-' if b['opuestos'] else '') + pata if g == 2 else ''
    return '  '.join(x for x in (str(b['cant']), d, num(b['L']), pata, segunda) if x)


def interpretar(s):
    """Linea DL-NET -> (tipo, cant, num, medidas, gancho)"""
    m = re.match(r'(\d+)\s+(?:([A-Z]+)\s+)?"([^"]+)"\s+(\S+)(?:\s+G([\d.]+))?', s)
    return (m[2] or 'R', int(m[1]), NUM.get(m[3], m[3]), tuple(float(x) if x.replace('.', '', 1).isdigit() else x
            for x in re.split(r'[*/]', m[4])), float(m[5]) if m[5] else 0)
