"""Arma el despiece de planos de vigas en alzado: asigna rotulos a cada viga,
mide la barra dibujada y revisa coherencia. Todo lo dudoso sale como alerta."""
import re
from lector import abrir, interpretar, NUM

PT_M = 72 / .0254            # puntos PDF por metro de papel
RECUB = .075                 # nota del plano: recubrimiento en fundaciones 7.5 cm
GANCHO_EST = {3: .13, 4: .18}  # desarrollo por gancho de las cartillas DL-NET revisadas
DB = {2: .00635, 3: .0095, 4: .0127, 5: .0159, 6: .0191, 7: .0222, 8: .0254, 9: .0287, 10: .0323}
GANCHO_90 = {3: .15, 4: .20, 5: .25, 6: .31, 7: .36, 8: .41, 9: .49, 10: .55}  # largo de gancho a 90 en metros, por numero de barra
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


def _norma_dmo(hoja, vigas, al):
    """Vigas de portico DMO, NSR-10 C.21.3.4.6. Una alerta por hoja, con las vigas a las que aplica."""
    sin, finas = [], []
    for v in vigas:
        E = [b for b in v['barras'] if b['tipo'] == 'E']
        R = [b['num'] for b in v['barras'] if b['tipo'] == 'R']
        if not (E and R and v['tramos']):
            continue
        d = min(t[2] for t in v['tramos']) - .04 - DB[E[0]['num']] - DB[min(R)] / 2
        if min(b['sep'] for b in E) / 100 > min(d / 4, 24 * DB[E[0]['num']], .30) + .005:
            sin.append(f'{v["nombre"]} ({min(b["sep"] for b in E):.0f} cm; d/4 = {d * 25:.0f} cm)')
        elif min(b['sep'] for b in E) / 100 > 8 * DB[min(R)] + .005:
            finas.append(v['nombre'])
    if sin:
        al.append((hoja, 'Vigas', 'REVISAR', 'NSR-10', f'Sin estribos de confinamiento más juntos en los extremos: {", ".join(sin)}. Si hacen parte del pórtico sísmico DMO, C.21.3.4.6 los pide en 2h a cada lado.'))
    if finas:
        al.append((hoja, 'Vigas', 'REVISAR', 'NSR-10', f'Estribos de confinamiento separados más de 8 diámetros de la barra longitudinal más delgada (C.21.3.4.6 b): {", ".join(finas)}. Confirmar si esa barra se considera confinada.'))


def _nombre(t, T):
    if t['texto'].startswith('V-F'):
        return t['texto'][2:]
    n = next((n['texto'] for n in T if n['texto'].startswith('Nivel') and 0 < n['y'] - t['y'] < 25 and abs(n['x0'] - t['x0']) < 12), '')
    return t['texto'] + n.replace('Nivel ', ' N').replace(' a ', '-')


def leer_plano(ruta, hoja, alertas, mixto=False):
    """mixto: la hoja tambien trae losa; sus rotulos los lee y los avisa leer_losa."""
    vigas = []
    for _, pag, T in abrir(ruta):
        escala = next((int(m[1]) for t in T if (m := re.fullmatch(r'1 ?: ?(\d+)', t['texto']))), None)
        if not escala:
            alertas.append((hoja, '-', 'ALTA', 'Lectura', 'No se encontró la escala del plano; no se mide ninguna barra.'))
        dibujo = barras_dibujadas(pag)
        # titulo de viga = rotulo V-F.. con "Nivel" debajo; las vigas que cruzan llevan el mismo
        # rotulo pero arriba, en otra altura. Un titulo sin "Nivel" se acepta si comparte la fila.
        vf = [t for t in T if re.match(r'V-F|V-[`\w]+$', t['texto'])]
        con = [t for t in vf if any(n['texto'].startswith('Nivel') and 0 < n['y'] - t['y'] < 25
                                    and abs(n['x0'] - t['x0']) < 12 for n in T)]
        titulos = [t for t in vf if any(abs(t['y'] - c['y']) < 5 for c in con)]
        for t in titulos:
            if t not in con:
                alertas.append((hoja, t['texto'], 'BAJA', 'Lectura', 'El título de la viga no tiene nivel legible al lado; se tomo por posición.'))
        for t in titulos:
            t['viga'] = dict(hoja=hoja, nombre=_nombre(t, T), x=t['x0'], y=t['y'], barras=[], luces=[], secc=set(),
                             estribos=[], tramos=[], aerea=not t['texto'].startswith('V-F'))
        for t in T:
            fila = [v for v in titulos if abs(v['y'] - t['y']) < 125 and v['x0'] <= t['x']]
            v = max(fila, key=lambda v: (v['x0'], -abs(v['y'] - t['y'])))['viga'] if fila else None
            bs = interpretar(t)
            if mixto and (bs is None or any(b['tipo'] == 'R' and b['sep'] for b in bs)):
                continue
            if bs is None or (bs and not v):
                alertas.append((hoja, v['nombre'] if v else '-', 'ALTA', 'Lectura',
                                f'Rótulo sin interpretar o sin elemento: "{t["texto"]}" (x={t["x"]:.0f}, y={t["y"]:.0f})'))
                continue
            if v and (m := re.fullmatch(r'(\d+)x(\d+)', t['texto'])):
                v['secc'].add((int(m[1]) / 100, int(m[2]) / 100))
                v['tramos'].append((t['x'], int(m[1]) / 100, int(m[2]) / 100))
            if v and (m := re.fullmatch(r'([EG])- ?(\d+)(?:x(\d+))?', t['texto'])):
                v['estribos'].append((t['x'], m[1], [int(k) / 100 for k in m.groups()[1:] if k]))
            if v and re.fullmatch(r'\d+\.\d\d', t['texto']) and t['tam'] > 7:
                v['luces'].append(float(t['texto']))
            for b in bs:
                b.update(texto=t['texto'], x=t['x'], y=t['y'])
                v['barras'].append(b)
        for t in sorted(titulos, key=lambda t: (round(t['y'] / 50), t['x0'])):
            medir(t['viga'], dibujo, escala)
            revisar(t['viga'], alertas)
            vigas.append(t['viga'])
        _norma_dmo(hoja, [t['viga'] for t in titulos if t['viga']['aerea']], alertas)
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
                # con forma rotulada manda la barra cuyo largo mejor cuadra; sin ella, la mas cercana
                g = d['ganchos']
                orden = abs(sobra - g * GANCHO_90.get(b['num'], .25)) if 'forma' in b else abs(d['y'] - b['y'])
                (cand if -.05 < sobra < .1 + 1.15 * g else otras).append((orden, recto, d['ganchos'], sobra, d['opuestos']))
        if cand:
            _, b['recto'], b['ganchos'], b['sobra'], b['opuestos'] = min(cand)
            if v.get('aerea') and b['ganchos']:
                # la L incluye el gancho (nota del plano), pero el tramo dibujado casi nunca deja el gancho completo:
                # se figura con gancho estandar y se conserva la L
                b['corto'] = b['sobra'] / b['ganchos'] < 12 * DB[b['num']] - .02
                b['sobra'] = b['ganchos'] * GANCHO_90[b['num']]
                b['recto'] = b['L'] - b['sobra']
        elif otras and min(otras)[3] < 0 and not ('forma' in b and min(otras)[0] > .8):
            b['larga'] = min(otras)[1]


def _revisar_barra(b, v, al):
    h, n = v['hoja'], v['nombre']
    b['corte'] = b['L']
    pata = 12 * DB[b['num']]
    if 'larga' in b:
        al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": el tramo recto dibujado mide {b["larga"]:.2f} m, mas que la L rotulada. L parece corta.'))
    elif 'recto' not in b:
        al.append((h, n, 'MEDIA', 'Lectura', f'"{b["texto"]}": no se identificó la barra dibujada; se usa L del rótulo y falta confirmar forma y ganchos.'))
    elif not v['aerea'] and b['ganchos'] and b['sobra'] / b['ganchos'] < pata - .02:
        al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": descontado el tramo recto quedan {b["sobra"] / b["ganchos"]:.2f} m por gancho, menos que 12 db = {pata:.2f} m. L parece corta.'))
    if 'recto' in b and b.get('forma', b['ganchos']) != b['ganchos']:
        al.append((h, n, 'MEDIA', 'Coherencia', f'"{b["texto"]}": el sufijo indica {b["forma"]} gancho(s) y el dibujo muestra {b["ganchos"]}. Se usa el dibujo.'))
    if b['L'] > L_COMERCIAL:
        al.append((h, n, 'ALTA', 'Coherencia', f'"{b["texto"]}": supera la barra comercial de {L_COMERCIAL:.0f} m.'))


def revisar(v, al):
    h, n = v['hoja'], v['nombre']
    unica = len(v['secc']) == 1
    if not v['secc'] or not (unica or v['aerea']):
        al.append((h, n, 'ALTA', 'Lectura', f'Sección no única o no leída: {sorted(v["secc"])}. No se calculan estribos.'))
    if not v['barras']:
        al.append((h, n, 'ALTA', 'Lectura', 'La viga no tiene ningún refuerzo leído.'))
    secc = next(iter(v['secc'])) if unica else None
    for b in v['barras']:
        if b['tipo'] == 'R':
            _revisar_barra(b, v, al)
            continue
        if b['num'] not in GANCHO_EST:
            al.append((h, n, 'ALTA', 'Alcance', f'"{b["texto"]}": no hay longitud de gancho definida para {NUM[b["num"]][0]}. No se cuantifica.'))
            continue
        if v['aerea']:      # la medida viene rotulada al comienzo de cada tramo: "E- 32x42", "G- 42"
            # el gancho sin medida propia va de cara a cara: toma el alto del estribo del mismo tramo
            med = max((e for e in v['estribos'] if e[1] in ('E', b['tipo']) and e[0] <= b['x'] + 30), default=None, key=lambda e: (e[0], e[1] == b['tipo']))
            if not med:
                al.append((h, n, 'ALTA', 'Lectura', f'"{b["texto"]}": no se encontró la medida del estribo o gancho. No se cuantifica.'))
                continue
            a, c = med[2][0], med[2][-1]
        elif secc:
            a, c = secc[0] - 2 * RECUB, secc[1] - 2 * RECUB
        else:
            continue
        b['g'] = GANCHO_EST[b['num']]
        b['a'], b['b'] = (a, c) if b['tipo'] == 'E' else (c, None)
        b['corte'] = (2 * (a + c) if b['tipo'] == 'E' else c) + 2 * b['g']
    cortas = dict.fromkeys(b['texto'] for b in v['barras'] if b.get('corto'))
    if cortas:
        al.append((h, n, 'MEDIA', 'Coherencia', f'La L rotulada no alcanza para el tramo dibujado más un gancho estándar de 12 db: {"; ".join(cortas)}. Se respeta la L y se figura con gancho estándar; el tramo recto queda más corto que en el dibujo. Confirmar con el diseñador.'))
    for x, tipo, med in v['estribos']:
        tramo = min((t for t in v['tramos'] if t[0] > x), default=None)
        if tipo == 'E' and tramo and med[0] > tramo[1] - .05:
            al.append((h, n, 'ALTA', 'Coherencia', f'El estribo rotulado {med[0] * 100:.0f}x{med[1] * 100:.0f} no cabe en el tramo de {tramo[1] * 100:.0f}x{tramo[2] * 100:.0f}. Se cuantifica como está en el plano; corregir antes de figurar.'))
    if secc and not v['aerea']:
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
