"""Muros con alzado por pisos y secciones por rango ("M-07 PISO 8-PISO 10"), aunque el alzado y las secciones estén en
hojas distintas. El alzado dice cuántas filas de refuerzo lleva cada piso; la sección, qué piezas trae cada fila."""
import re
from collections import Counter

from lector import NUM, abrir, notacion

MURO = re.compile(r'[A-Z]{1,3}-?\d+[A-Z]?$')
SON = re.compile(r'(?i)(?:Son|Es|Cant\w*\.?:?) ?(\d+) (?:Muros?|Pantallas?)$')
NIVEL = r'(?:CIM\w*|TERRAZA|CUB\w*|SOTANO ?\d*|PISOS? ?\d+|\d+)'
SECCION = re.compile(rf'([A-Z]{{1,3}}-?\d+[A-Z]?) ({NIVEL}(?: ?(?:-|,|A|AL|Y|E) ?{NIVEL})*)$')
COTA = re.compile(r'\+ ?(\d*\.\d\d)$')
FILAS = re.compile(r'(\d+) ?(e?) ?#(\d+)$')
CADA = re.compile(r'(?i)(?:c/|@|a cada|cada|a) ?(\d*\.\d+) ?m?$')
COLUMNAS = (('agrupado', 'AGRUPADO'), ('alma', 'EN EL ALMA'), ('cara', 'UNA CARA'), ('horizontal', 'HORIZONTAL'), ('estribos', 'ESTRIBOS'))
ORDEN = ['agrupado', 'alma', 'cara', 'horizontal', 'estribos', 'agrupado J', 'estribos J']
TAMANO = re.compile(r'(\d*\.\d+)x(\d*\.\d+)$')
ENTERA = re.compile(r'\d*\.\d\d$')
GRAPA = '45/90'          # grapas y ganchos de muro
ROTULO = re.compile(r'#\d')
COMERCIAL = 12.


def es_pantallas(T):
    return any(SON.match(t['texto']) for t in T) and any(t['texto'].upper() == 'HORIZONTAL' for t in T) or \
        any(SECCION.match(t['texto']) for t in T) and any(t['texto'].startswith('Refuerzo vertical') or t['texto'] == 'Estribo' for t in T)


def _orden(s):
    """Nombre de nivel -> clave que se puede ordenar y comparar: CIM < 1 < 2 ... < TERRAZA < CUB."""
    n = re.search(r'\d+', s)
    return -99 if s.startswith('CIM') else -int(n[0]) if s.startswith('SOTANO') and n else 900 if s.startswith('TERRAZA') else 901 if s.startswith('CUB') else int(n[0])


def niveles(rango, todos):
    """"PISO 8-PISO 10" -> los niveles de `todos` entre los dos, ambos incluidos. Acepta listas: "PISOS 3 Y 4", "PISO 2-6"."""
    sal = []
    for parte in re.split(r' ?(?:,| Y | E ) ?', rango):
        e = [_orden(x) for x in re.findall(NIVEL, parte)]
        sal += [n for n in todos if min(e) <= _orden(n) <= max(e) and n not in sal]
    return sal


def leer_plano(ruta, hoja, al):
    """-> piezas sueltas de la hoja: alzados y secciones. `armar` las une cuando ya se leyeron todas las hojas."""
    sal = []
    for _, pag, T in abrir(ruta):
        sal += _alzados(pag, T, hoja, al) + _secciones(T, hoja, al)
    return sal


def _alzados(pag, T, hoja, al):
    tits = sorted((dict(t, son=int(SON.match(s['texto'])[1])) for t in T if t['h'] and MURO.match(t['texto']) for s in T
                   if SON.match(s['texto']) and abs(s['x'] - t['x']) < 15 and 0 < s['y'] - t['y'] < 20), key=lambda t: t['x'])
    sal, grupos = [], []
    cabs = {}
    for t in T:
        if t['h'] and any(20 < t['y'] - q['y'] < 60 for q in tits):
            k = next((k for k in cabs if abs(k - t['x']) < 5), t['x'])
            cabs.setdefault(k, []).append(t)
    for x, ts in sorted(cabs.items()):
        s = ' '.join(t['texto'] for t in sorted(ts, key=lambda t: t['y'])).upper()
        c = next((c for c, p in COLUMNAS if p in s), None)
        if not c:
            continue
        c += ' J' if 'EXTREMO J' in s else ''
        if not grupos or ORDEN.index(c) <= ORDEN.index(ultima):         # empieza el alzado de otro muro
            grupos.append({})
        grupos[-1][c] = x
        ultima = c
    if len(grupos) != len(tits):
        al.append((hoja, ', '.join(t['texto'] for t in tits) or '-', 'ALTA', 'Lectura', f'Hay {len(tits)} alzados de muro y se reconocieron las columnas de {len(grupos)}. No se cuantifican.'))
        return []
    verticales = [l for l in pag.lines if abs(l['x1'] - l['x0']) < .1 and l['bottom'] - l['top'] > 3]
    patas = [l for l in pag.lines if abs(l['top'] - l['bottom']) < .1 and 1.5 < l['x1'] - l['x0'] < 25]
    for tit, cols in zip(tits, grupos):
        if not {'alma', 'cara', 'horizontal'} <= set(cols):
            al.append((hoja, tit['texto'], 'ALTA', 'Lectura', f'El alzado no trae todas las columnas (se leyó {", ".join(cols)}). No se cuantifica.'))
            continue
        xs = sorted(cols.values())
        bajo = [t for t in T if t['y'] > tit['y'] + 60]

        def en(c):
            i, x = xs.index(cols[c]), cols[c]
            a = (xs[i - 1] + x) / 2 if i else x - 75
            b = (x + xs[i + 1]) / 2 if i + 1 < len(xs) else x + 60
            if c in ('agrupado', 'alma', 'agrupado J'):       # estas columnas van entre la sección del muro y la resistencia del concreto
                a = max((t['x'] for t in bajo if TAMANO.match(t['texto']) and t['x'] < x), default=a)
                b = min((t['x'] for t in bajo if t['texto'].startswith('Fpc') and t['x'] > x), default=b)
            return [t for t in bajo if a < t['x'] < b]

        nivs = []
        for t in T:
            if t['h'] and COTA.match(t['texto']) and cols['cara'] < t['x'] < cols['horizontal'] and t['y'] > tit['y'] + 40:
                nom = ' '.join(s['texto'] for s in sorted((s for s in T if s['h'] and abs(s['x'] - t['x']) < 12 and 4 < t['y'] - s['y'] < 22 and re.match(r'[A-Z]', s['texto'])), key=lambda s: s['y']))
                nivs.append(dict(nombre=nom, y=t['y'], cota=float(COTA.match(t['texto'])[1])))
        nivs.sort(key=lambda n: n['cota'])
        if len(nivs) < 2 or any(not re.match(NIVEL, n['nombre']) for n in nivs):
            al.append((hoja, tit['texto'], 'ALTA', 'Lectura', 'No se leyeron los pisos del alzado. No se cuantifica.'))
            continue
        esc = (nivs[0]['y'] - nivs[-1]['y']) / (nivs[-1]['cota'] - nivs[0]['cota'])      # puntos por metro en vertical
        d = dict(alzado=True, hoja=hoja, nombre=tit['texto'], son=tit['son'], barras=[], pisos=[])
        def piso(y):
            return next((i for i, n in enumerate(nivs) if y > n['y']), len(nivs)) - 1          # -1: bajo el primer nivel
        for i, (a, b) in enumerate(zip(nivs, nivs[1:])):
            d['pisos'].append(dict(nombre=a['nombre'], alto=b['cota'] - a['cota'], y=(a['y'] + b['y']) / 2, filas={}))
        d['fund'] = dict(filas={})
        for c in ('agrupado', 'alma', 'agrupado J'):
            for t in en(c) if c in cols else ():
                q = notacion(t['texto'])
                if not q or q['tipo'] != 'R' or not q['L']:
                    continue
                if not q['num']:
                    al.append((hoja, tit['texto'], 'ALTA', 'Lectura', f'"{t["texto"]}": el diámetro no es una barra comercial en octavos de pulgada. No se cuantifica.'))
                    continue
                b = dict(tipo='R', cant=q['cant'], num=q['num'], sep=None, L=q['L'], corte=q['L'], texto=t['texto'], columna=c)
                l = min((l for l in verticales if 2 < l['x0'] - t['x'] < 7 and l['top'] - 2 < t['y'] < l['bottom'] + 2 and l['bottom'] - l['top'] > .5 * b['L'] * esc), key=lambda l: abs((l['bottom'] - l['top']) / esc - b['L']), default=None)
                if l:
                    recto = (l['bottom'] - l['top']) / esc
                    ps = [p for y in (l['top'], l['bottom']) for p in patas if abs(p['x1'] - l['x0']) < 3 and p['x1'] <= l['x0'] and abs(p['top'] - y) < 3]
                    n = len({round(p['top'] / 6) for p in ps})
                    sobra = b['L'] - recto
                    b.update(y0=l['top'], y1=l['bottom'], ganchos=n, recto=recto, sobra=sobra, opuestos=False, casa=-.06 < sobra < .1 + .6 * n)
                    if n:
                        b['sobra'] = round(sobra / n, 2) * n
                        b['recto'] = b['L'] - b['sobra']
                d['barras'].append(b)
        for c in ('horizontal', 'estribos', 'estribos J'):
            ts = en(c) if c in cols else []
            for t in ts:
                s, i = t['texto'], piso(t['y'])
                if m := FILAS.match(s):
                    sep = min((q for q in ts if CADA.match(q['texto']) and abs(q['y'] - t['y']) < 12), key=lambda q: abs(q['y'] - t['y']), default=None)
                    p = d['pisos'][i]['filas'] if 0 <= i < len(d['pisos']) else d['fund']['filas']
                    p.setdefault(c, dict(n=0, losa=0)).update(n=int(m[1]), e=bool(m[2]), num=int(m[3]), sep=float(CADA.match(sep['texto'])[1]) if sep else None)
                elif re.fullmatch(r'\d+', s):
                    if t['y'] > nivs[0]['y'] + 6:
                        d['fund']['filas'][c] = dict(n=int(s), losa=0)
                    else:                                  # filas dentro de la placa: van con el piso de abajo
                        i = min(range(len(nivs)), key=lambda k: abs(nivs[k]['y'] - t['y'])) - 1
                        if 0 <= i < len(d['pisos']):
                            d['pisos'][i]['filas'].setdefault(c, dict(n=0, losa=0))['losa'] += int(s)
        sal.append(d)
    return sal


def _med(s):
    return {k: float(v) for k, v in re.findall(r'(b|h|g) ?= ?(\d*\.\d+)', s)}


def _secciones(T, hoja, al):
    """Los rótulos de una sección se escriben seguidos, después de su título. Si Revit los escribió antes o en otro
    lado de la hoja, se reconocen porque el bloque trae dos veces espesor y largo, y van con el título vacío más cercano."""
    sal, act = [], None
    for t in T:
        s = t['texto']
        if m := SECCION.match(s):
            act = dict(seccion=m[2], hoja=hoja, nombre=m[1], tit=t, textos=[])
            sal.append(act)
        elif SON.match(s) or MURO.match(s) and t['tam'] > 12:
            act = None
        elif act:
            act['textos'].append(t)
    sueltos = []
    for d in sal:
        ts = d['textos']
        ini = [i for i in range(len(ts) - 2) if ENTERA.match(ts[i]['texto']) and ENTERA.match(ts[i + 1]['texto']) and ts[i + 2]['texto'].startswith(('Refuerzo horizontal', 'U + gancho'))]
        if ini:
            sueltos += [ts[a:b] for a, b in zip(ini[1:], ini[2:] + [None])]
            d['textos'] = ts[ini[0]:ini[1] if len(ini) > 1 else None]
        else:
            d['textos'] = []
    for g in sueltos:
        x, y = (sum(t[k] for t in g[:20]) / len(g[:20]) for k in 'xy')
        d = min((d for d in sal if not d['textos']), key=lambda d: abs(d['tit']['x'] - x) + abs(d['tit']['y'] - y), default=None)
        if d:
            d['textos'] = g
        else:
            al.append((hoja, '-', 'ALTA', 'Lectura', f'Hay una sección de muro sin título (x={x:.0f}, y={y:.0f}). No se cuantifica.'))
    for d in sal:
        del d['tit']
        s = re.sub(r'\s+', ' ', ' '.join(t['texto'] for t in d.pop('textos')))
        n = r'(\d*\.\d+)'
        q = re.match(rf'{n} {n} ', s)
        d['medidas'] = sorted(map(float, q.groups())) if q else None                       # espesor, largo
        d['horizontal'] = [(int(a), int(b), float(L)) for a, b, L in re.findall(rf'Refuerzo horizontal alma (\d+)#(\d+) ?L= ?{n}', s)]
        d['u'] = [(int(a), int(b), _med(m)) for a, b, m in re.findall(r'U \+ gancho (\d+)#(\d+) ?(b=\S+ h=\S+ g= ?\S+)', s)]
        d['alma'] = [(int(a), int(b)) for a, b in re.findall(r'Refuerzo vertical alma (\d+) \(\d+\*\d+\) ?#(\d+)', s)]
        d['estribos'] = [(int(a), int(b), _med(m)) for a, b, m in re.findall(r'Estribo (\d+)#(\d+) ?(b=\S+ h=\S+ g= ?\S+)', s)]
        d['ganchos'] = [(int(a), int(b), _med(m)) for a, b, m in re.findall(r'Gancho (\d+)#(\d+) (h=\S+ g= ?\S+)', s)]
        d['grapas'] = [(int(a), int(b), _med(m), int(c) / 1000) for a, b, m, c in re.findall(r'grapas en el alma (\d+)#(\d+) (h=\S+ g= ?\S+) \(Cada (\d+) en altura\)', s)]
        d['borde'] = [sum(int(a) + int(b) for a, b in re.findall(r'(\d+)\+(\d+) #\d+', g)) for g in re.findall(r'Refuerzo borde ((?:\d+\+\d+ #\d+ ?)+)', s)]
        d['crudo'] = s
    return sal


def _clave(piso):
    """Clave del piso para cruzarlo con el modelo: 0 es el tramo que arranca en la cimentación y 99 el de la terraza o cubierta."""
    n = _orden(piso)
    return 0 if n == -99 else 99 if n >= 900 else n


def armar(piezas, al):
    """Une alzados y secciones de todas las hojas marcadas -> un elemento por muro."""
    sal, secs = [], {}
    for p in piezas:
        if 'seccion' in p:
            secs.setdefault(p['nombre'], []).append(p)
    vistos = set()
    for a in (p for p in piezas if p.get('alzado')):
        n = a['nombre']
        if n in vistos:
            al.append((a['hoja'], n, 'ALTA', 'Coherencia', 'El alzado de este muro está en más de una hoja marcada. Se cuantifica el primero.'))
            continue
        vistos.add(n)
        if n not in secs:
            al.append((a['hoja'], n, 'ALTA', 'Alcance', 'Falta marcar la hoja con las secciones de este muro. Solo se cuantifican sus barras verticales.'))
        sal.append(_muro(a, secs.get(n, []), al))
    if len(sal) > 1:
        kg = sum(NUM[b['num']][1] * b['cant'] * b['corte'] * v['son'] for v in sal for b in v['barras'] if b.get('columna', '').startswith('agrupado'))
        al.append(('-', 'Muros', 'MEDIA', 'Alcance', f'Cada muro se cuantifica completo. Donde los extremos de dos muros se cruzan, las especificaciones suelen pedir solo las barras de mayor diámetro: el refuerzo de borde ({kg:,.0f} kg en total) puede bajar algo. Confirmarlo con el diseñador.'))
    for n in secs:
        if n not in vistos:
            al.append((secs[n][0]['hoja'], n, 'ALTA', 'Alcance', 'Falta marcar la hoja con el alzado de este muro: sin él no se sabe cuántas filas de refuerzo lleva cada piso. No se cuantifica.'))
    return sal


def _cruzan(barras, p, alto):
    """Barras verticales que atraviesan el piso, fuera de la zona de traslapo."""
    return min(sum(b['cant'] for b in barras if b['y0'] < y < b['y1']) for y in (p['y'] + alto * k / 40 for k in range(-16, 17)))


def _muro(a, secs, al):
    h, n, pisos = a['hoja'], a['nombre'], a['pisos']
    v = dict(hoja=h, nombre=n, son=a['son'], barras=list(a['barras']), largos={}, filas={}, flejes=set())
    nombres = [p['nombre'] for p in pisos]
    alto = abs(pisos[0]['y'] - pisos[1]['y'])
    medibles = all('y0' in b for b in a['barras'])
    raras = [b['texto'] for b in a['barras'] if not b.get('casa')]
    if raras:
        al.append((h, n, 'MEDIA', 'Coherencia', f'La L rotulada no coincide con la barra dibujada; se usa el rótulo: {"; ".join(dict.fromkeys(raras))}.'))
    usos = {x: [] for x in nombres}
    malos = {k: [] for k in ('verticales', 'filas', 'diametro', 'medidas')}
    largas = set()
    for s in secs:
        suyos = niveles(s['seccion'], nombres)
        for x in suyos:
            usos[x].append(s)
        rango = f'{s["seccion"]}: {len(suyos)} piso{"s" * (len(suyos) > 1)}'
        if not s['medidas'] or not (s['horizontal'] or s['u']):
            malos['medidas'].append(s['seccion'])
            continue
        cant = {}

        def poner(tipo, por_fila, filas, num, sep, rotulo, **k):
            if por_fila * filas:
                b = cant.setdefault((tipo, num, rotulo, tuple(sorted(k.items()))), dict(k, tipo=tipo, cant=0, num=num, sep=sep and sep * 100, texto=f'{rotulo} ({rango})'))
                b['cant'] += por_fila * filas
                if b['corte'] > COMERCIAL:
                    largas.add(f'{rotulo} de {b["corte"]:.2f} m')

        entero = bool(s['u'] and len(s['estribos']) == 1 and abs(s['estribos'][0][2]['h'] - s['u'][0][2]['h']) < .02)      # un estribo del largo del muro: es la misma pieza que "U + gancho"
        niveles_s = [(p, p['filas']) for p in pisos if p['nombre'] in suyos]
        if 'CIM' in s['seccion'] and a['fund']['filas']:
            niveles_s.append((None, a['fund']['filas']))
        for p, f in niveles_s:
            fh = f.get('horizontal') or (f.get('estribos') if entero else None) or dict(n=0, losa=0)
            nh, sh = fh['n'] + fh['losa'], fh.get('sep')
            for k, num, L in s['horizontal']:
                g = round((L - (s['medidas'][1] - .05)) / 2, 2)
                g = g if g > .04 else 0
                poner('R', k, nh, num, sh, f'{k}#{num} L={L:.2f}', L=L, corte=L, ganchos=2 if g else 0, sobra=2 * g, recto=round(L - 2 * g, 2), opuestos=False)
            for k, num, m in s['u']:
                L = round(2 * m['h'] + m['b'] + 2 * m['g'], 2)
                poner('R', k, nh, num, sh, f'U {k}#{num} b={m["b"]:.2f} h={m["h"]:.2f} g={m["g"]:.2f}', L=L, corte=L, ganchos=2, sobra=round(L - m['b'], 2), recto=m['b'], opuestos=False)
                poner('G', k, nh, num, sh, f'Gancho de cierre de la U #{num}', a=m['b'], g=m['g'], corte=m['b'] + 2 * m['g'], f=GRAPA)
            for k, num, m, paso in s['grapas']:      # una fila por horizontal, o las que quepan con la separación propia
                ng = nh if not sh or abs(paso - sh) < .006 else round(fh['n'] * sh / paso)
                poner('G', k, ng, num, paso, f'Grapas {k}#{num} cada {paso:.2f}', a=m['h'], g=m['g'], corte=m['h'] + 2 * m['g'], f=GRAPA)
            for i, (k, num, m) in enumerate(s['estribos']):
                fe = fh if entero else f.get('estribos J' if i else 'estribos') or f.get('estribos') or dict(n=0, losa=0)
                ne, se = fe['n'] + fe['losa'], fe.get('sep')
                if not entero:
                    poner('E', k, ne, num, se, f'Estribo {k}#{num} {m["b"]:.2f}x{m["h"]:.2f}', a=m['b'], b=m['h'], g=m['g'], corte=2 * (m['b'] + m['h']) + 2 * m['g'])
                if i < len(s['ganchos']):
                    kg, ng, mg = s['ganchos'][i]
                    poner('G', kg, ne, ng, se, f'Gancho {kg}#{ng}', a=mg['h'], g=mg['g'], corte=mg['h'] + 2 * mg['g'], f=GRAPA)
            if p is None:
                continue
            clave = _clave(p['nombre'])
            v['largos'][clave] = s['medidas'][1], s['medidas'][0]
            if s['estribos'] or s['u']:                 # la U también cierra el extremo
                v['flejes'].add(clave)
            if sh:
                v['filas'][clave] = fh['n'], sh
            if not nh or s['estribos'] and not entero and not f.get('estribos'):
                malos['filas'].append(p['nombre'])
            if any(q and f.get(c, {}).get('num') not in (None, q[0][1]) for c, q in (('horizontal', s['u'] or s['horizontal']), ('estribos', s['estribos']))):
                malos['diametro'].append(p['nombre'])
            if medibles and _cruzan(a['barras'], p, alto) != sum(x for x, _ in s['alma']) + sum(s['borde']):
                malos['verticales'].append(p['nombre'])
        v['barras'] += cant.values()
    if secs:
        for x, txt in (([p for p, u in usos.items() if not u], 'Pisos sin sección: {}. No se cuantifica su refuerzo horizontal ni sus estribos.'),
                       ([p for p, u in usos.items() if len(u) > 1], 'Pisos en más de una sección: {}. Su refuerzo horizontal queda sumado dos veces; confirmar.'),
                       (malos['medidas'], 'Secciones sin medidas o sin refuerzo horizontal legible: {}. No se cuantifican.'),
                       (malos['filas'], 'No se leyó el número de filas en: {}. Falta su refuerzo horizontal o sus estribos.'),
                       (malos['diametro'], 'El diámetro del alzado y el de la sección son distintos en: {}. Se usa el de la sección.'),
                       (malos['verticales'], 'Las barras verticales del alzado no suman lo mismo que la sección en: {}. Se usa el alzado.')):
            if x:
                al.append((h, n, 'ALTA', 'Coherencia', txt.format(', '.join(x))))
    if not medibles:
        al.append((h, n, 'MEDIA', 'Lectura', 'Hay barras verticales sin su trazo en el dibujo; no se pudo comprobar su cantidad contra las secciones.'))
    if largas:
        al.append((h, n, 'MEDIA', 'Figuración', f'Piezas más largas que una barra comercial de {COMERCIAL:.0f} m: {"; ".join(sorted(largas))}. Hay que partirlas y sumar el traslapo.'))
    return v
