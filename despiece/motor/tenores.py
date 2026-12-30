"""Tenores: kg de acero del despiece por m3 de concreto, con los mismos tipos del aplicativo QTO EST."""
import math
import re
import unicodedata

import ifc
import vigas as mv

# clave y nombre de cada tipo: iguales a KINDS en calculo.js, para poder pasar los tenores de un aplicativo al otro
TIPOS = dict(pila='Pilas', campana='Campanas', dado='Dados y cabezales', zapata='Zapatas', vigacim='Vigas de cimentación', losacim='Contrapiso y losas de cimentación',
             columna='Columnas', muro='Muros y pantallas', viga='Vigas', vigueta='Viguetas', losa='Losas', escalera='Escaleras y rampas')


def _norma(s):
    return re.sub(r'[_\W]+', ' ', unicodedata.normalize('NFD', s.upper()).encode('ascii', 'ignore').decode())


def clase(tipo_ifc, nombre):
    """Tipo de un elemento del modelo; sigue el orden de classify() en calculo.js."""
    n, c = _norma(nombre), tipo_ifc
    hay = lambda p: re.search(p, n)
    if hay('CAMPANA'):
        return 'pila' if hay(r'^(?:(?!CAMPANA).)*(SIN CAMPANA|\bPILA\b.*\bCAMPANA)') else 'campana'
    if hay(r'\b(DADO|DADOS|CABEZAL|CABEZALES|CABEZOTE|ENCEPADO|PILE CAP)\b'):
        return 'dado'
    fund = hay(r'CIMENTA|FUNDACI|FOUNDATION|GRADE BEAM|\bAMARRE\b|\bVC ?\d*\b|\bVF\b')
    if fund and (c == 'IFCBEAM' or hay(r'\bVIGA|\bVF\b')):
        return 'vigacim'
    if c == 'IFCPILE' or hay(r'\bPILAS?(?=\b|\d)|PILOTE|CAISSON|\bPILES?\b'):
        return 'pila'
    if hay(r'\bZAPATA') or c == 'IFCFOOTING':
        return 'losacim' if hay('LOSA|PLACA|SLAB|RAFT') and not hay('ZAPATA') else 'zapata'
    if c.startswith(('IFCSTAIR', 'IFCRAMP')) or hay(r'ESCALERA|STAIR|DESCANSO|LANDING|\bRAMPA?\b') and c == 'IFCSLAB':
        return 'escalera'
    if c == 'IFCSLAB':
        return 'losacim' if fund or hay('CONTRAPISO') else 'losa'
    if c == 'IFCCOLUMN':
        return 'columna'
    if c.startswith('IFCWALL'):
        return 'muro'
    return 'vigueta' if hay('VIGUETA|NERVIO|NERVADURA|JOIST') else 'viga'


def concreto(M, mod, al):
    """{tipo: m3} medidos en la geometría del modelo, y el área de placas aéreas."""
    esc = ifc._escala(M)
    niveles = {e: M[r][5] for r in M.ids('IFCRELCONTAINEDINSPATIALSTRUCTURE') for e in M[r][4]}
    partes, malos, raros = [], {}, 0                    # partes: (tipo, nivel, cota, m3)
    for clave, lista in (('IFCSLAB', mod['losas']), ('IFCWALL', mod['muros'])):
        for d in lista:
            partes.append((clase(clave, f'{d["tipo"]} {d["nivel"]}' if clave == 'IFCSLAB' else d['tipo']), d['nivel'], d['cota'] or 0., d['neta'] * d['espesor']))
    medidos = {d['guid'] for d in mod['losas'] + mod['muros']}
    for e in M.ids('IFCBEAM', 'IFCCOLUMN', 'IFCFOOTING', 'IFCPILE', 'IFCSLAB', 'IFCWALL', 'IFCWALLSTANDARDCASE', 'IFCSTAIR', 'IFCSTAIRFLIGHT', 'IFCRAMP', 'IFCRAMPFLIGHT'):
        a = M[e]
        if a[0] in medidos:
            continue
        t = clase(M.tipo(e), (a[2] or '') + ' ' + (a[4] or ''))
        if re.search(r'ACERO|STEEL|METAL|MADERA|WOOD|ALUMIN|VIDRIO|GLASS', _norma(a[2] or '')) or not a[6]:
            continue                                    # la escalera completa llega sin sólido: se miden sus tramos
        try:
            v, exacto = ifc.volumen(M, e)
            n = M[niveles[e]] if e in niveles else None
            partes.append((t, n[2] if n else '-', (n[9] or 0.) * esc if n else 0., v * esc ** 3))
            raros += not exacto
        except Exception as x:
            malos.setdefault((t, str(x)), []).append(a[2])
    for (t, x), ns in malos.items():
        al.append(('Modelo', TIPOS[t], 'ALTA', 'Tenores', f'{len(ns)} elementos sin volumen medible ({x}): el concreto queda corto y el tenor, alto.'))
    if raros:
        al.append(('Modelo', '-', 'BAJA', 'Tenores', f'{raros} elementos tienen recortes que no se descuentan del volumen.'))
    # Muchos modelos no dicen "fundación" en el nombre: se reconoce por el nivel más bajo que tiene pilas, campanas o zapatas
    hay = {t for t, *_ in partes}
    base = min((c for t, _, c, _ in partes if t in ('pila', 'campana', 'dado', 'zapata')), default=None)
    vol, movidos = {}, set()
    for t, n, c, v in partes:
        q = t
        if t in ('viga', 'vigueta') and (re.search('CIMENT|FUNDAC', _norma(n)) or 'vigacim' not in hay and c == base):
            q = 'vigacim'
        elif t == 'columna' and 'campana' in hay and 'pila' not in hay and c == base:
            q = 'pila'
        if q != t:
            movidos.add((n, TIPOS[t].lower(), TIPOS[q].lower()))
        vol[q] = vol.get(q, 0.) + v
    for n, de, a in sorted(movidos):
        al.append(('Modelo', n, 'REVISAR', 'Tenores', f'Las {de} de este nivel se tomaron como {a}: están al nivel de la fundación y su nombre no lo aclara. Confirmarlo.'))
    area = sum(l['neta'] for l in mod['losas'] if clase('IFCSLAB', f'{l["tipo"]} {l["nivel"]}') == 'losa')
    return vol, area


def de_despiece(v):
    lector, n = v.get('lector'), v['nombre']
    if v.get('concreto'):
        return v['concreto']
    if lector == 'cajas':
        return 'columna' if v.get('clase') == 'Columna' else 'vigacim' if v.get('nivel', '').startswith('CIM') else 'vigueta' if n.startswith('VT') else 'viga'
    if lector in ('vigas', 'dwg'):
        return 'viga' if v.get('aerea') else 'vigacim'
    return dict(escaleras='escalera', bordes_losa='losa', bordes_muro='muro', vigas_borde='viga', zapatas='zapata', columnas='columna', pilas='pila', cimentacion='vigacim', muros='muro', pantallas='muro', pilotes='pila', cabezales='dado', dwg_columnas='columna', dwg_pilas='pila').get(lector)


def _estimado(v, t):
    """m3 de un elemento con las medidas del plano: sección por el largo que cubren los estribos. None si no alcanzan."""
    if z := v.get('zapata'):
        return z[0] * z[1] * z[2]
    if v.get('zonas') and v.get('seccion'):
        return v['seccion'][0] * v['seccion'][1] * sum(c * s for c, _, s in v['zonas'])
    r = .15 if t in ('vigacim', 'pila') else .08
    q = [(math.pi / 4 * (b['a'] + r) ** 2 if b['tipo'] == 'C' else (b['a'] + r) * (b['b'] + r)) * b['cant'] * b['sep'] / 100
         for b in v['barras'] if b['tipo'] in 'EC' and b.get('sep') and 'corte' in b] if t != 'muro' else []
    return sum(q) or None


def calcular(vs, losas, M, mod, mamp, al):
    """-> dict(filas=[{tipo, nombre, kg, m3, fuente}], area, soft)"""
    kg, est, falta = {}, {}, set()
    for v in vs:
        if t := de_despiece(v):
            kg[t] = kg.get(t, 0.) + v['veces'] * sum(mv.peso(b) or 0 for b in v['barras'])
            q = _estimado(v, t)
            if q:
                est[t] = est.get(t, 0.) + q * v['veces']
            else:
                falta.add(t)
    for l in losas:
        t = clase('IFCSLAB', l['elemento'])
        kg[t] = kg.get(t, 0.) + l['veces'] * sum(mv.peso(b) or 0 for b in l['barras'])
        falta.add(t)
    vol, area = concreto(M, mod, al) if M and mod else ({}, None)
    if vol and 'vigueta' in kg and 'vigueta' not in vol and 'viga' in vol:
        kg['viga'] = kg.get('viga', 0.) + kg.pop('vigueta')
        al.append(('Modelo', 'Viguetas', 'BAJA', 'Tenores', 'El modelo no distingue las viguetas de las vigas: van juntas en un solo tenor.'))
    if 'zapata' in vol and 'zapata' in est and 'zapata' not in falta and abs(vol['zapata'] / est['zapata'] - 1) > .05:
        al.append(('Modelo', 'Zapatas', 'ALTA', 'Coherencia', f'El modelo tiene {vol["zapata"]:.2f} m³ de zapatas y el cuadro del plano da {est["zapata"]:.2f} m³. Uno de los dos no está al día, o faltan planos por marcar: confirmar medidas y acero.'))
    filas = []
    for t, nombre in TIPOS.items():
        if t not in kg and t not in vol:
            continue
        m3, fuente = (vol[t], 'Medido en el modelo IFC') if t in vol else (est[t], 'ESTIMADO con el plano') if t in est and t not in falta else (None, 'Falta el volumen: marca el modelo IFC estructural')
        filas.append(dict(tipo=t, nombre=nombre, kg=kg.get(t, 0.) or None, m3=m3, fuente=fuente if t in kg else 'Hay concreto y ningún plano marcado trae su acero', estimado=t not in falta and est.get(t) or None))
    soft = sum(v['veces'] * sum(mv.peso(b) or 0 for b in v['barras']) for v in mamp['elementos']) if mamp else None
    return dict(filas=filas, area=area, soft=soft) if filas or soft else None
