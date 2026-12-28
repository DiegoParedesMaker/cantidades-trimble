"""Pilotes con canasta y espiral ("REFUERZO PILOTE P-1 Ø0.70 L=40.30m") y cabezales con cortes ("CORTE 5-5 CABEZAL CA-04")."""
import math
import re
from collections import Counter, defaultdict

import dli
from lector import NUM, abrir

PILOTE = re.compile(r'REFUERZO PILOTE (P-?\d+)\s*Ø\s*=?\s*(\d?\.\d+)\s*m?\s+L\s*=\s*(\d+\.\d+)')
CORTE = re.compile(r'CORTE\s+(\S+)\s+CABEZAL\s+(CA-?\d+)')
FIGURA = re.compile(r'(\d+(?:\+\d+)*)#(\d+)\.(\d{2,3})$')      # 2+13+2#7.155: 17 barras #7 de 155 cm
CALLOUT = re.compile(r'(\d+(?:\+\d+)+)#(\d+)$')
NUMERO = re.compile(r'\d*\.\d+$')


def es_pilotes(T):
    return any(PILOTE.match(t['texto']) for t in T)


def es_cabezales(T):
    return any(CORTE.match(t['texto']) for t in T) and any(FIGURA.match(t['texto']) for t in T)


def _clave(s):
    a, n = re.match(r'(\D+?)-?(\d+)', s).groups()
    return f'{a}-{int(n):02d}'


def en_planta(T):
    """Pilotes y cabezales de la planta: el rótulo lleva debajo su diámetro o sus medidas. -> {nombre: [dato]}"""
    sal = defaultdict(list)
    for t in T:
        if t['h'] and re.fullmatch(r'(?:P|CA)-\d+', t['texto']):
            bajo = [u for u in T if abs(u['x'] - t['x']) < 25 and 0 < u['y'] - t['y'] < 25]
            pat = r'L\s*=\s*(\d+\.\d+)m?$' if t['texto'][0] == 'P' else r'\((\d?\.\d+)x(\d?\.\d+)x\d?\.\d+\)$'
            if m := next((m for u in bajo if (m := re.match(pat, u['texto']))), None):
                sal[_clave(t['texto'])].append(tuple(float(x) for x in m.groups()))
    return sal


def leer_pilotes(ruta, hoja, al):
    sal = []
    for _, _, T in abrir(ruta):
        planta = en_planta(T)
        titulos = [(t, m) for t in T if (m := PILOTE.match(t['texto']))]
        for t0, m in titulos:
            n, D, largo = _clave(m[1]), float(m[2]), float(m[3])
            suyos = [t for t in T if t['x'] < t0['x'] and min(titulos, key=lambda q: abs(q[0]['y'] - t['y']))[0] is t0 and abs(t['y'] - t0['y']) < 180]
            dato = lambda pat: next((k for t in suyos if (k := re.match(pat, t['texto']))), None)
            barra, armado = dato(r'(\d+)#(\d+)-(\d+\.\d+)$'), next((t for t in suyos if re.match(r'ARMADO EN \d', t['texto'])), None)
            pasos = sorted(((t, int(k[1]), float(k[2])) for t in suyos if (k := re.match(r'PASOS #(\d+)\s*-\s*(\.\d+)', t['texto']))), key=lambda p: p[2])
            if not barra or not armado or len(pasos) != 2:
                al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó completo el refuerzo del pilote (barras, "ARMADO EN" y dos pasos de espiral). No se cuantifica.'))
                continue
            cant, num, pieza = int(barra[1]), int(barra[2]), float(barra[3])
            A = float(re.search(r'\d+\.\d+', armado['texto'])[0])
            nums = [t for t in suyos if NUMERO.match(t['texto'])]
            lap = next((float(u['texto']) for t in T if t['texto'] == 'Traslapo' and -200 < t['y'] - t0['y'] < -120 for u in T if NUMERO.match(u['texto']) and abs(u['x'] - t['x']) < 6 and 0 < u['y'] - t['y'] < 14), None)
            gancho = next((float(t['texto']) for t in nums if not t['h'] and t['x'] < 300 and float(t['texto']) < .6), 0)
            cap = next((float(t['texto']) for t in nums if abs(t['y'] - armado['y']) < 3 and float(t['texto']) > .3), 0)
            conf = next((float(t['texto']) for t in nums if abs(t['x'] - pasos[0][0]['x']) < 40 and 0 < t['y'] - pasos[0][0]['y'] < 140 and float(t['texto']) > 1), None)
            if lap is None or conf is None:
                al.append((hoja, n, 'ALTA', 'Lectura', 'No se leyó el traslapo o el largo de la zona confinada del pilote. No se cuantifica.'))
                continue
            v = dict(hoja=hoja, nombre=n, barras=[], son=len(planta.get(n, ())) or 1)
            if n not in planta:
                al.append((hoja, n, 'ALTA', 'Alcance', 'No se conoce cuántos pilotes hay de este tipo. Se cuantifica UNO.'))
            # canasta: piezas de barra completa con traslapo hasta cubrir lo armado
            falta, piezas = round(A + gancho, 2), []
            while falta > .005:
                piezas.append(min(pieza, falta))
                falta = round(falta - pieza + lap, 2) if falta > pieza else 0
            for i, L in enumerate(piezas):
                g = gancho if i == 0 else 0
                v['barras'].append(dict(tipo='R', cant=cant, num=num, sep=None, L=L, corte=L, recto=L - g, ganchos=1 if g else 0, sobra=g, opuestos=False, texto=f'{barra[0]} ({armado["texto"].rstrip(".")})'))
            dib = sum(bool(re.match(r'\d+#\d+-\d+\.\d+$', t['texto'])) for t in suyos)
            if dib and dib != len(piezas):
                al.append((hoja, n, 'ALTA', 'Coherencia', f'El plano pide armar {A:.2f} m y dibuja {dib} barras de {pieza:.2f} m, que cubren {dib * pieza - (dib - 1) * lap - gancho:.2f} m. Se completó con {len(piezas) - dib} pieza(s) más, hasta {A:.2f} m.'))
            fl = next((t for t in T if t['texto'].startswith('fl.#') and abs(t['y'] - t0['y']) < 90), None)
            d = fl and next((float(t['texto']) for t in T if NUMERO.match(t['texto']) and abs(t['x'] - fl['x']) < 15 and 30 < fl['y'] - t['y'] < 110), None) or round(D - .15, 2)
            tramo = min(A, cap + conf)
            for (_, ne, s), largo_z in zip(pasos, (tramo, A - tramo)):
                total = largo_z / s * math.hypot(math.pi * d, s)
                v['barras'] += [dict(p, tipo='S', num=ne, sep=s * 100, L=None, a=d, b=None, texto=f'PASOS #{ne}-{s:g} en {largo_z:.2f} m') for p in dli.piezas_espiral(ne, total)]
            largos = {largo} | {x[0] for x in planta.get(n, ())} | {float(k[1]) for t in suyos if (k := re.match(r'Longitud del pilote\s*=\s*(\d+\.\d+)', t['texto']))}
            if len(largos) > 1:
                al.append((hoja, n, 'ALTA', 'Coherencia', f'La longitud del pilote no es la misma en todo el plano: {", ".join(f"{x:.2f}" for x in sorted(largos))} m. No cambia este acero, que sale de lo armado, pero sí el concreto.'))
            sal.append(v)
        if sal:
            al.append((hoja, 'Pilotes', 'MEDIA', 'Alcance', 'Espiral de los pilotes: vueltas a 7,5 cm en el cabezal y la zona confinada, y al paso abierto hasta el final de lo armado, según los rótulos del alzado. El desarrollo y los traslapos son calculados.'))
        for n in sorted(k for k in planta if k[0] == 'P' and k not in {v['nombre'] for v in sal}) if titulos else ():
            al.append((hoja, n, 'ALTA', 'Alcance', f'Hay {len(planta[n])} pilotes {n} en planta sin despiece. No se cuantifican.'))
    return sal


def leer_cabezales(ruta, hoja, al):
    """Barras en U arriba y abajo de cada corte. Un cabezal con un solo corte es cuadrado: lleva lo mismo en los dos sentidos."""
    caps = defaultdict(dict)
    for _, _, T in abrir(ruta):
        tit = [(t, m) for t in T if (m := CORTE.match(t['texto']))]
        otros = [(t, None) for t in T if t['texto'].startswith('PLANTA') and 'REFUERZO' in t['texto']]
        for t, m in tit:
            caps[_clave(m[2])][m[1]] = dict(figs=[], callouts=set())
        for t in T:
            f, c = FIGURA.match(t['texto']), CALLOUT.match(t['texto'])
            if not (f or c):
                continue
            q, m = min((k for k in tit + (otros if c else []) if k[0]['y'] > t['y']), key=lambda k: abs(k[0]['x'] - t['x']) + k[0]['y'] - t['y'], default=(None, None))
            if not m:
                continue
            corte = caps[_clave(m[2])][m[1]]
            cant = sum(map(int, (f or c)[1].split('+')))
            if c:
                corte['callouts'].add((cant, c[0]))
                continue
            L = int(f[3]) / 100
            recto = next((float(u['texto']) for u in T if NUMERO.match(u['texto']) and abs(u['x'] - t['x']) < 8 and 5 < u['y'] - t['y'] < 18), None)
            corte['figs'].append(dict(tipo='R', cant=cant, num=int(f[2]), sep=None, L=L, corte=L, texto=t['texto'], **({'recto': recto, 'ganchos': 2, 'sobra': L - recto, 'opuestos': False} if recto and .1 < (L - recto) / 2 < .8 else {})))
    sal = []
    for n, cortes in sorted(caps.items()):
        v = dict(hoja=hoja, nombre=n, barras=[], son=1, cabezal=set())
        for k, c in cortes.items():
            if not c['figs']:
                al.append((hoja, n, 'ALTA', 'Lectura', f'El corte {k} no tiene figuras de barras legibles. No se cuantifica ese sentido.'))
                continue
            cants = {b['cant'] for b in c['figs']}
            if c['callouts'] and not cants & {x for x, _ in c['callouts']}:
                al.append((hoja, n, 'ALTA', 'Coherencia', f'En el corte {k} la figura pide {c["figs"][0]["texto"]} y el corte rotula {", ".join(sorted(x for _, x in c["callouts"]))}. Se usa la figura, que lleva más acero; confirmar con el diseñador.' if max(cants) > max(x for x, _ in c['callouts']) else f'En el corte {k} la figura pide {c["figs"][0]["texto"]} y el corte rotula {", ".join(sorted(x for _, x in c["callouts"]))}. Se usa la figura; confirmar con el diseñador.'))
            v['cabezal'] |= {round(b['recto'] + .15, 2) for b in c['figs'] if 'recto' in b}
            v['barras'] += [dict(b, cant=b['cant'] * (2 if len(cortes) == 1 else 1)) for b in c['figs']]
        if v['barras']:
            sal.append(v)
    return sal


def cruzar(vs, planta, al):
    """Repeticiones de cada cabezal según la planta de localización."""
    caps = {v['nombre']: v for v in vs if 'cabezal' in v}
    if not caps:
        return
    for n, v in caps.items():
        medidas = Counter(planta.get(n, ()))
        if not medidas:
            al.append((v['hoja'], n, 'ALTA', 'Alcance', 'No se conoce cuántos cabezales hay de este tipo: falta marcar la planta de localización. Se cuantifica UNO.'))
            continue
        v['veces'] *= sum(medidas.values())
        mal = [m for m in medidas if v['cabezal'] and any(min(abs(x - y) for y in v['cabezal']) > .06 for x in m) or any(min(abs(x - y) for x in m) > .06 for y in v['cabezal'])]
        if mal:
            al.append((v['hoja'], n, 'ALTA', 'Coherencia', f'La planta lo rotula de {mal[0][0]:.2f}x{mal[0][1]:.2f} y sus barras son para {" y ".join(f"{x:.2f}" for x in sorted(v["cabezal"]))} m. Se usa el despiece.'))
    if falta := sorted(n for n in planta if n.startswith('CA') and n not in caps):
        al.append(('-', ', '.join(falta), 'ALTA', 'Alcance', 'Estos cabezales están en planta y ningún plano marcado trae su despiece.'))
