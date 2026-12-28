"""Arma el despiece de planos de vigas en alzado: asigna rotulos a cada viga,
mide la barra dibujada y revisa coherencia. Todo lo dudoso sale como alerta."""
import re
from lector import abrir, interpretar, NUM

PT_M = 72 / .0254            # puntos PDF por metro de papel
RECUB = .075                 # nota del plano: recubrimiento en fundaciones 7.5 cm
GANCHO_EST = {3: .13, 4: .18}  # desarrollo por gancho de las cartillas DL-NET revisadas
DB = {2: .00635, 3: .0095, 4: .0127, 5: .0159, 6: .0191, 7: .0222, 8: .0254, 9: .0287, 10: .0323}
GANCHO_90 = {3: .15, 4: .20, 5: .25, 6: .31, 7: .36, 8: .41, 9: .49, 10: .55}  # libreria DL-NET Ferrasa
L_COMERCIAL = 12.0


def barras_dibujadas(pag):
    """Une los trazos horizontales gruesos colineales y busca remates verticales en sus extremos."""
    gruesas = [l for l in pag.lines if l['linewidth'] > 1.5]
    hs = sorted(((round(l['top'], 1), l['x0'], l['x1']) for l in gruesas
                 if abs(l['bottom'] - l['top']) < .2 and l['x1'] - l['x0'] > 1))
    vs = [l for l in gruesas if abs(l['x1'] - l['x0']) < .2 and 5 < l['bottom'] - l['top'] < 25]
    unidas = []
    for y, a, b in hs:
        if unidas and abs(unidas[-1][0] - y) < .3 and a <= unidas[-1][2] + 1:
            unidas[-1][2] = max(b, unidas[-1][2])
        else:
            unidas.append([y, a, b])
    sal = []
    for y, a, b in unidas:
        lados = [next((1 if abs(v['bottom'] - y) < 1.5 else -1 for v in vs
                       if abs(v['x0'] - x) < 1.5 and min(abs(v['top'] - y), abs(v['bottom'] - y)) < 1.5), 0) for x in (a, b)]
        sal.append(dict(y=y, x0=a, x1=b, ganchos=sum(map(abs, lados)), opuestos=lados[0] * lados[1] < 0))
    return sal


def leer_plano(ruta, hoja, alertas):
    vigas = []
    for _, pag, T in abrir(ruta):
        escala = next((int(m[1]) for t in T if (m := re.fullmatch(r'1 ?: ?(\d+)', t['texto']))), None)
        if not escala:
            alertas.append((hoja, '-', 'ALTA', 'Lectura', 'No se encontró la escala del plano; no se mide ninguna barra.'))
        dibujo = barras_dibujadas(pag)
        # titulo de viga = rotulo V-F.. con "Nivel" debajo; las vigas que cruzan llevan el mismo
        # rotulo pero arriba, en otra altura. Un titulo sin "Nivel" se acepta si comparte la fila.
        vf = [t for t in T if re.match(r'V-F', t['texto'])]
        con = [t for t in vf if any(n['texto'].startswith('Nivel') and 0 < n['y'] - t['y'] < 25
                                    and abs(n['x0'] - t['x0']) < 12 for n in T)]
        titulos = [t for t in vf if any(abs(t['y'] - c['y']) < 5 for c in con)]
        for t in titulos:
            if t not in con:
                alertas.append((hoja, t['texto'][2:], 'BAJA', 'Lectura', 'El título de la viga no tiene nivel legible al lado; se tomo por posición.'))
        for t in titulos:
            t['viga'] = dict(hoja=hoja, nombre=t['texto'][2:], x=t['x0'], y=t['y'], barras=[], luces=[], secc=set())
        for t in T:
            fila = [v for v in titulos if abs(v['y'] - t['y']) < 125 and v['x0'] <= t['x']]
            v = max(fila, key=lambda v: (v['x0'], -abs(v['y'] - t['y'])))['viga'] if fila else None
            bs = interpretar(t)
            if bs is None or (bs and not v):
                alertas.append((hoja, v['nombre'] if v else '-', 'ALTA', 'Lectura',
                                f'Rótulo sin interpretar o sin elemento: "{t["texto"]}" (x={t["x"]:.0f}, y={t["y"]:.0f})'))
                continue
            if v and (m := re.fullmatch(r'(\d+)x(\d+)', t['texto'])):
                v['secc'].add((int(m[1]) / 100, int(m[2]) / 100))
            if v and re.fullmatch(r'\d+\.\d\d', t['texto']) and t['tam'] > 7:
                v['luces'].append(float(t['texto']))
            for b in bs:
                b.update(texto=t['texto'], x=t['x'], y=t['y'])
                v['barras'].append(b)
        for t in sorted(titulos, key=lambda t: (round(t['y'] / 50), t['x0'])):
            medir(t['viga'], dibujo, escala)
            revisar(t['viga'], alertas)
            vigas.append(t['viga'])
    return vigas


def medir(v, dibujo, escala):
    for b in v['barras']:
        if b['tipo'] != 'R' or not escala:
            continue
        cand, otras = [], []
        for d in dibujo:
            recto = (d['x1'] - d['x0']) / PT_M * escala
            sobra = b['L'] - recto
            if abs(d['y'] - b['y']) < 25 and d['x0'] - 5 <= b['x'] <= d['x1'] + 5:
                (cand if -.05 < sobra < .1 + 1.15 * d['ganchos'] else otras).append((abs(d['y'] - b['y']), recto, d['ganchos'], sobra, d['opuestos']))
        if cand:
            _, b['recto'], b['ganchos'], b['sobra'], b['opuestos'] = min(cand)
        elif otras and min(otras)[3] < 0:
            b['larga'] = min(otras)[1]


def revisar(v, al):
    h, n = v['hoja'], v['nombre']
    if len(v['secc']) != 1:
        al.append((h, n, 'ALTA', 'Lectura', f'Sección no única o no leída: {sorted(v["secc"])}. No se calculan estribos.'))
    if not v['barras']:
        al.append((h, n, 'ALTA', 'Lectura', 'La viga no tiene ningún refuerzo leído.'))
    secc = next(iter(v['secc'])) if len(v['secc']) == 1 else None
    for b in v['barras']:
        if b['tipo'] == 'R':
            b['corte'] = b['L']
            pata = 12 * DB[b['num']]
            if 'larga' in b:
                al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": el tramo recto dibujado mide {b["larga"]:.2f} m, mas que la L rotulada. L parece corta.'))
            elif 'recto' not in b:
                al.append((h, n, 'MEDIA', 'Lectura', f'"{b["texto"]}": no se identificó la barra dibujada; se usa L del rótulo y falta confirmar forma y ganchos.'))
            elif b['ganchos'] and b['sobra'] / b['ganchos'] < pata - .02:
                al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": descontado el tramo recto quedan {b["sobra"] / b["ganchos"]:.2f} m por gancho, menos que 12 db = {pata:.2f} m. L parece corta.'))
            if b['L'] > L_COMERCIAL:
                al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": supera la barra comercial de {L_COMERCIAL:.0f} m.'))
        elif secc:
            if b['num'] not in GANCHO_EST:
                al.append((h, n, 'ALTA', 'Alcance', f'"{b["texto"]}": no hay longitud de gancho definida para {NUM[b["num"]][0]}. No se cuantifica.'))
                continue
            a, c = secc[0] - 2 * RECUB, secc[1] - 2 * RECUB
            b['g'] = GANCHO_EST[b['num']]
            b['a'], b['b'] = (a, c) if b['tipo'] == 'E' else (c, None)
            b['corte'] = (2 * (a + c) if b['tipo'] == 'E' else c) + 2 * b['g']
    if secc:
        tope = min(secc[0] / 2, .30) * 100
        exc = sorted({(b['sep'], b['texto']) for b in v['barras'] if b['tipo'] == 'E' and b['sep'] > tope})
        if exc:
            al.append((h, n, 'REVISAR', 'NSR-10', f'Estribos {", ".join(t for _, t in exc)} en {secc[0]*100:.0f}x{secc[1]*100:.0f}: separación mayor que {tope:.0f} cm (menor entre la mitad de la menor dimensión y 30 cm, NSR-10 C.15.13.4 para vigas de amarre de cimentación). Confirmar con el diseñador si aplica a esta viga.'))
    cub = sum(b['cant'] * b['sep'] / 100 for b in v['barras'] if b['tipo'] == 'E')
    luz = sum(v['luces'])
    v['cobertura'] = cub / luz if luz else None
    if luz and not .55 <= cub / luz <= 1.02:
        al.append((h, n, 'MEDIA', 'Coherencia', f'Los estribos cubren {cub:.2f} m de {luz:.2f} m entre ejes ({cub/luz:.0%}).'))
    un = [b for b in v['barras'] if b['tipo'] == 'R']
    tot = {}
    for b in un:
        lado = 'superior' if b['y'] < v['y'] else 'inferior'
        tot[lado] = max(tot.get(lado, 0), b['L'])
    if len(un) == 2 and len(tot) == 2 and abs(tot['superior'] - tot['inferior']) > .005:
        al.append((h, n, 'MEDIA', 'Coherencia', f'La barra superior mide {tot["superior"]:.2f} m y la inferior {tot["inferior"]:.2f} m en el mismo tramo; revisar cuál es la correcta.'))


def peso(b):
    return b['cant'] * b['corte'] * NUM[b['num']][1] if 'corte' in b else None
