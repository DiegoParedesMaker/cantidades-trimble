"""Cruza el modelo IFC con los planos: el plano dice qué malla lleva cada placa y el modelo cuánta área tiene."""
import math
import re
import unicodedata
from collections import Counter

import dwg
import ifc
import losas_base
from lector import NUM, abrir

ALAMBRE = re.compile(r'(\d+(?:\.\d+)?)\s*mm\s*-?\s*(?:c/)?\s*0?(\.\d+)')
ZONAS = re.compile(r'TIPIC|TIPO')


def _norma(s):
    return unicodedata.normalize('NFD', s.upper()).encode('ascii', 'ignore').decode()


def _pisos(s):
    """Números de piso de un nombre: "PLANTA N2 A N6" -> {2..6}, "Piso 3" -> {3}."""
    s, r = _norma(s), set()
    for m in re.finditer(r'\b(?:PISOS?|NIVEL|N)\W{0,2}(\d{1,2})\b(?:\s*(?:A|AL)\s*(?:PISO|NIVEL|N)?\W{0,2}(\d{1,2})\b)?', s):
        r |= set(range(int(m[1]), int(m[2] or m[1]) + 1))
    return r


def _malla(diam, sep):
    """Alambre y separación -> malla comercial con la misma área por metro (5.5 mm c/0,15 -> 159)."""
    a = math.pi * diam ** 2 / 4 / sep
    n = min((n for n in NUM if n > 20), key=lambda n: abs(n - a))
    return n if abs(n - a) < 1.5 and abs(sep - .15) < .001 else None


def traslapo(T):
    """Traslapo rotulado junto a "MINIMO" en el detalle de mallas; None si no hay."""
    if not any(re.search(r'TRASLAPOS? .*MALLA', _norma(t['texto'])) for t in T):
        return None
    for m in T:
        if _norma(m['texto']) == 'MINIMO':
            v = [float(t['texto']) for t in T if re.fullmatch(r'0?\.\d\d', t['texto']) and abs(t['x'] - m['x']) < 12 and 0 < m['y'] - t['y'] < 20]
            if v:
                return v[0]
    return None


def especificaciones(ruta, hoja, nombre, al):
    """Mallas que pide una hoja: [{hoja, titulo, pisos, capas: [num], traslapo}]. Una etiqueta del detalle = una capa."""
    sal = []
    for _, _, T in abrir(ruta):
        lap = traslapo(T)
        if cs := losas_base.capas(T):
            sal.append(dict(hoja=hoja, titulo=nombre, pisos=_pisos(nombre), capas=[n for n, _ in cs], traslapo=lap))
        titulos = [t for t in T if re.match(r'(DETALLE|REF).*(PLACA|LOSA)', _norma(t['texto'])) and 'TRASLAPO' not in _norma(t['texto'])]
        de_planta = set().union(*(_pisos(t['texto']) for t in T if _norma(t['texto']).startswith('PLANTA DE PISO')))
        grupos = {}
        for t in T:
            m = ALAMBRE.search(t['texto'])
            if not m or not (_norma(t['texto']).startswith('MALLA') or any(_norma(s['texto']).startswith('MALLA') and abs(s['x'] - t['x']) < 40 and 0 < t['y'] - s['y'] < 14 for s in T)):
                continue
            tit = min((s for s in titulos if 0 < s['y'] - t['y'] < 300 and abs(s['x'] - t['x']) < 400), key=lambda s: abs(s['x'] - t['x']) + s['y'] - t['y'], default=None)
            if tit:
                grupos.setdefault(tit['texto'], []).append((float(m[1]), float(m[2]), t['texto']))
            else:
                al.append((hoja, nombre, 'ALTA', 'Lectura', f'"{t["texto"]}": no se identificó a qué placa pertenece. No se cuantifica.'))
        for tit, ms in grupos.items():
            nums = [_malla(d, s) for d, s, _ in ms]
            esp = re.search(r'E\s*=\s*(\d?\.\d+)', _norma(tit))
            zonas = ZONAS.search(_norma(tit)) or esp
            if None in nums:
                al.append((hoja, tit, 'ALTA', 'Alcance', f'No hay una malla comercial definida para {"; ".join(m[2] for m, n in zip(ms, nums) if n is None)}. No se cuantifica.'))
            else:
                e = dict(esp=esp and float(esp[1]))
                if zonas:                               # el detalle rotula la misma malla en varios puntos: una capa por diámetro
                    t0 = next(t for t in T if t['texto'] == tit)
                    e['prolonga'] = sum(t['texto'] in ('0.50', '.50') and 0 < t0['y'] - t['y'] < 200 and abs(t['x'] - t0['x']) < 300 for t in T) >= 2
                    nums = sorted(set(nums), reverse=True)
                    al.append((hoja, tit, 'REVISAR', 'Alcance', f'Detalle típico: se toma {" y ".join(f"malla {n}" for n in nums)} en toda la placa{f" de {esp[1]} m" if esp else ""} (una capa por cada diámetro rotulado; la que sube sobre los apoyos es la misma malla).'
                               + (' Donde limita con otra placa, la malla superior se prolonga 0,50 m y la inferior lleva un empalme de 1,00 m, como en el detalle.' if e['prolonga'] else '') + ' Área medida en el modelo; no reemplaza la modulación.'))
                sal.append(dict(e, hoja=hoja, titulo=tit, pisos=_pisos(tit) or (de_planta if 'ENTREPISO' in _norma(tit) else set()), capas=nums, traslapo=lap))
    return sal


def _asignar(esps, losas, al):
    """[(especificación, losa)] por número de piso o por el nombre (contrapiso, cubierta, puntos fijos, típica)."""
    cotas = sorted({l['cota'] for l in losas if l['cota'] is not None})
    contra = [l for l in losas if 'CONTRAPISO' in _norma(l['tipo']) or l['cota'] == cotas[0]]
    aereas = [l for l in losas if not any(l is c for c in contra)]
    num = {id(l): min(_pisos(l['nivel']), default=None) for l in losas}
    nombrados = set().union(*(e['pisos'] for e in esps))
    alto = max((l['cota'] for l in aereas if num[id(l)] in nombrados), default=None)
    ya, sal = set(), []
    # primero lo que se nombra con número; lo demás ("típica", "cubierta") toma lo que queda
    for e in sorted(esps, key=lambda e: not e['pisos']):
        n = _norma(e['titulo'])
        fijos = re.search(r'PUNTOS? FIJOS?|ESCALERA|ASCENSOR', n)
        if 'CONTRAPISO' in n or 'CIMENTACION' in n:
            g = contra
        elif e['pisos']:
            g = [l for l in aereas if num[id(l)] in e['pisos']]
        elif 'CUBIERTA' in n:
            es_fijo = [l for l in aereas if re.search(r'FIJO|ESC|ASC', _norma(l['nivel']))]
            g = es_fijo if fijos else [l for l in aereas if 'CUB' in _norma(l['nivel']) and l not in es_fijo]
            if not g and alto is not None:
                arriba = sorted({l['cota'] for l in aereas if l['cota'] > alto})
                k = 1 if fijos else 0
                g = [l for l in aereas if len(arriba) > k and l['cota'] == arriba[k]]
                if g:
                    al.append((e['hoja'], e['titulo'], 'REVISAR', 'Modelo', f'El modelo no tiene un nivel con ese nombre; se tomó "{g[0]["nivel"]}" por su altura. Confirmarlo.'))
        elif ZONAS.search(n):
            g = [l for l in aereas if num[id(l)] is not None]
        else:
            g = []
        g = [l for l in g if id(l) not in ya and (not e.get('esp') or abs(l['espesor'] - e['esp']) < .006)]
        ya |= {id(l) for l in g}
        if not g:
            al.append((e['hoja'], e['titulo'], 'ALTA', 'Modelo', 'No se encontró en el modelo la placa que corresponde a esta malla. No se cuantifica.'))
        sal += [(e, l) for l in g]
    sin = {}
    for l in losas:
        if id(l) not in ya:
            sin.setdefault(re.sub(r':\d+$', '', l['tipo']), []).append(l)
    for tipo, ls in sin.items():
        al.append(('Modelo', tipo, 'ALTA', 'Alcance', f'{sum(l["neta"] for l in ls):,.0f} m2 de placa sin malla asignada en {", ".join(dict.fromkeys(l["nivel"] for l in ls))}: ningún plano marcado dice qué malla llevan. No se cuantifica.'))
    return sal


def mallas(esps, losas, al):
    """-> filas de cálculo: área medida en el modelo por capas, entre el área útil del panel."""
    filas = []
    if not losas:
        return filas
    for e, l in _asignar(esps, losas, al):
        lap = e['traslapo'] or .3
        if not e['traslapo']:
            al.append((e['hoja'], e['titulo'], 'REVISAR', 'Medición', 'No se leyó el traslapo de las mallas; se toma 0,30 m.'))
        a, b = losas_base.PANEL
        util = round((a - lap) * (b - lap), 3)
        for n in sorted(set(e['capas'])):
            c = e['capas'].count(n)
            neta = round(l['neta'], 2)
            extra = round((l.get('limite') or 0) * (.5 if n == max(e['capas']) else 1.), 2) if e.get('prolonga') else 0.
            filas.append(dict(hoja=e['hoja'], nivel=l['nivel'], espesor=l['espesor'], num=n, capas=c, neta=neta, extra=extra, traslapo=lap, util=util, paneles=math.ceil(round((neta * c + extra) / util, 6))))
    return filas


def como_losas(filas):
    """Las filas de malla con la forma de los demás despieces de losa, una por placa."""
    g = {}
    for f in filas:
        d = g.setdefault((f['hoja'], f['nivel']), dict(hoja=f['hoja'], elemento=f'MALLA {f["nivel"]}', veces=1, barras=[]))
        d['barras'].append(dict(tipo='M', num=f['num'], cant=f['paneles'], sep=None, a=losas_base.PANEL[0], b=losas_base.PANEL[1], corte=1,
                                texto=f'{f["capas"]} capa{"s" * (f["capas"] > 1)} de malla {f["num"]}'))
    return list(g.values())


def nombre_piso(p):
    return {0: 'cimentación', 99: 'terraza'}.get(p, str(p))


def muros(vs, muros_ifc, al):
    """Compara por piso los muros del plano (tipo, cantidad, longitud, espesor) con los del modelo. -> filas."""
    def pisos_de(nivel):
        n = _norma(nivel)
        return _pisos(nivel) or ({0} if 'CIMENT' in n else {99} if re.search('TERRAZA|CUBIERTA', n) else set())      # claves de pantallas._clave

    plano = [v for v in vs if v.get('largos')]
    filas = []
    for p in sorted({p for v in plano for p in v['largos']}):
        libres = [m for m in muros_ifc if p in pisos_de(m['nivel'])]
        if not libres:
            continue
        # el modelo recorta el muro donde lo cruza otro: puede medir hasta dos espesores menos
        for v in sorted((v for v in plano if p in v['largos']), key=lambda v: -v['largos'][p][0]):
            L, esp = v['largos'][p]
            cabe = sorted((m for m in libres if L - 2 * esp - .03 <= m['largo'] <= L + .06), key=lambda m: (abs(m['espesor'] - esp) > .005, abs(m['largo'] - L)))[:v['veces']]
            libres = [m for m in libres if not any(m is c for c in cabe)]
            filas.append(dict(piso=p, muro=v['nombre'], veces=v['veces'], largo=L, espesor=esp, modelo=len(cabe), otro=sum(abs(m['espesor'] - esp) > .005 for m in cabe),
                              espesor_modelo=', '.join(sorted({f'{m["espesor"]:.2f}' for m in cabe})), neta=sum(m['neta'] for m in cabe), guids=[m['guid'] for m in cabe],
                              alto=cabe[0]['alto'] if cabe else None, filas=v.get('filas', {}).get(p)))
    for n in dict.fromkeys(f['muro'] for f in filas):
        faltan = [f for f in filas if f['muro'] == n and f['modelo'] < f['veces']]
        esp = [f for f in filas if f['muro'] == n and f['otro']]
        if faltan:
            al.append(('Modelo', n, 'MEDIA', 'Modelo', f'El plano tiene {faltan[0]["veces"]} muros de {faltan[0]["largo"]:.2f} m y el modelo menos en los pisos {", ".join(nombre_piso(f["piso"]) for f in faltan)} (encontrados {min(f["modelo"] for f in faltan)}). Puede estar partido o medir distinto en el modelo.'))
        if esp:
            al.append(('Modelo', n, 'MEDIA', 'Modelo', f'Espesor distinto en los pisos {", ".join(nombre_piso(f["piso"]) for f in esp)}: el plano dice {esp[0]["espesor"]:.2f} m y el modelo {esp[0]["espesor_modelo"]} m.'))
        bajas = [f for f in filas if f['muro'] == n and f['alto'] and f['filas'] and abs(f['filas'][0] - f['alto'] / f['filas'][1]) > 1.5]
        if bajas:
            f = bajas[0]
            al.append(('Modelo', n, 'MEDIA', 'Modelo', f'Las filas horizontales no corresponden a la altura del modelo en {", ".join(nombre_piso(f["piso"]) for f in bajas)}: el plano dibuja {f["filas"][0]} cada {f["filas"][1]:.2f} m y en {f["alto"]:.2f} m caben {f["alto"] / f["filas"][1]:.0f}. Se usan las del plano.'))
    return filas


def vigas(vs, M, al):
    """Vigas de un DWG contra las del modelo: metros entre apoyos por piso y sección. El modelo da volumen / sección; el despiece, lo que cubren los estribos."""
    plano, mod = Counter(), Counter()
    cuantas = Counter()
    for v in vs:
        for p in v['pisos'] if v.get('lector') == 'dwg' else ():
            k = p, tuple(sorted(v['seccion']))
            plano[k] += sum(c * s for c, _, s in v['zonas'])
            cuantas[k] += 1
    if not plano:
        return []
    esc = ifc._escala(M)
    niveles = {e: M[r][5] for r in M.ids('IFCRELCONTAINEDINSPATIALSTRUCTURE') for e in M[r][4]}
    ultimo, sin = max((p for p, _ in plano if p < dwg.TERRAZA), default=0), 0
    for e in M.ids('IFCBEAM'):
        m = re.search(r'(\d?[.,]\d+|\d{2,3})\s*[xX]\s*(\d?[.,]\d+|\d{2,3})', f'{M[e][2] or ""} {M[e][4] or ""}')
        n = M[niveles[e]][2] if e in niveles else ''
        k = re.search(r'-?\d+', n)
        p = 0 if k and int(k[0]) < 1 or re.search('CIMENT|FUND|SOTANO|SÓTANO', n.upper()) else dwg.DOBLE if 'DOBLE' in n.upper() else dwg.CUBIERTA if 'CUBIERTA' in n.upper() else dwg.TERRAZA if 'TERRAZA' in n.upper() or k and int(k[0]) == ultimo + 1 else int(k[0]) if k else None
        if not m or p is None:
            sin += 1
            continue
        sec = tuple(sorted(dwg.medida(x) for x in m.groups()))
        try:
            mod[p, sec] += ifc.volumen(M, e)[0] * esc ** 3 / sec[0] / sec[1]
        except ValueError:
            sin += 1
    if sin:
        al.append(('Modelo', 'Vigas', 'MEDIA', 'Modelo', f'{sin} vigas del modelo no dicen su sección o su piso, o no se pueden medir: no entran en el contraste.'))
    filas = [dict(piso=p, seccion=s, vigas=cuantas[p, s], plano=plano[p, s], modelo=mod[p, s], otra=abs(plano[p, s] - mod[p, s]) > max(1, .1 * mod[p, s])) for p, s in sorted(set(plano) | set(mod))]
    if mal := [f'{dwg.nombra([f["piso"]])} {f["seccion"][0]:.2f}x{f["seccion"][1]:.2f} ({f["plano"]:.1f} m y {f["modelo"]:.1f} m)' for f in filas if f['otra']]:
        al.append(('Modelo', 'Vigas', 'ALTA', 'Coherencia', f'{len(mal)} de {len(filas)} grupos de vigas miden distinto en el despiece y en el modelo: {"; ".join(mal)}.'))
    return filas
