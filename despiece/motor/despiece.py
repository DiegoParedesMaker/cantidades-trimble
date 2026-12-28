"""Planos PDF -> memorias en Excel, alertas y cartilla .dli de DL-NET."""
import re
from collections import Counter, defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import dli
import vigas as mv
from lector import NUM, abrir, interpretar

FORMA = {('E', None): 'Estribo rectangular', ('G', None): 'Gancho suplementario', ('R', 0): 'Recta',
         ('R', 1): 'L (una escuadra)', ('R', 2): 'C (dos escuadras)',
         ('R', None): 'Sin confirmar'}


def leer_losa(ruta, hoja, elem, al):
    barras = []
    for _, _, T in abrir(ruta):
        for t in T:
            bs = interpretar(t)
            if bs is None:
                if re.fullmatch(r'1#3', t['texto']):
                    continue      # detalle tipico de ducto; se avisa una sola vez abajo
                al.append((hoja, elem, 'ALTA', 'Lectura', f'Rótulo sin cantidad legible: "{t["texto"]}" (x={t["x"]:.0f}, y={t["y"]:.0f}). No se cuantifica.'))
                continue
            barras += [dict(b, texto=t['texto'], corte=b['L']) for b in bs]
        if any(t['texto'] == '1#3' for t in T):
            al.append((hoja, elem, 'MEDIA', 'Alcance', 'El detalle de refuerzo en ductos (1#3 por lado) no se cuantifica: el plano no da el número de ductos.'))
    return barras


def contraste_vigas(vs, ruta, al):
    """Compara viga por viga contra la cartilla; repetidas se emparejan en el orden del plano."""
    grupos = defaultdict(list)
    elems = dli.elementos(dli.leer(ruta))
    for n, _, ls in elems:
        grupos[re.sub(r'-\d+$', '', n)].append((n, ls))
    if not any(c for _, c, _ in elems):
        al.append(('Cartilla', 'Vigas de fundación', 'ALTA', 'Cartilla', f'La cartilla tiene cantidad 0 en los {len(elems)} elementos; confirmar en DL-NET que el peso total no de cero.'))
    filas = []
    for v in vs:
        g = grupos[v['nombre']]
        nombre, ls = g.pop(0) if g else (None, [])
        v['id'] = nombre or v['nombre']
        plano, cart = Counter(), Counter()
        for b in v['barras']:
            plano[b['tipo'], b['num'], round(b['L'] if b['tipo'] == 'R' else b.get('a', 0), 2)] += b['cant']
        ganchos = defaultdict(set)
        for x in ls:
            t, c, n, med, gan = dli.interpretar(x)
            cart[t, n, round(med[0], 2)] += c
            if t != 'R':
                ganchos[t, n].add(gan)
        for (t, n), gs in ganchos.items():
            if n in mv.GANCHO_EST and gs != {mv.GANCHO_EST[n]}:
                al.append(('Cartilla', v['id'], 'MEDIA', 'Cartilla', f'{t} de {NUM[n][0]} con gancho {sorted(gs)} m; en el resto de la cartilla ese diámetro usa {mv.GANCHO_EST[n]:.2f} m.'))
        for k in sorted(set(plano) | set(cart)):
            filas.append((v['hoja'], v['id'], k[0], NUM[k[1]][0], k[2], plano[k], cart[k]))
    for g in grupos.values():
        filas += [('-', n, '-', '-', '-', 0, 'solo en cartilla') for n, _ in g]
    return filas


def hoja(wb, titulo, cab, filas, anchos, nota=None):
    ws = wb.create_sheet(titulo)
    if nota:
        ws.append([nota])
        ws['A1'].font = Font(italic=True)
    ws.append(cab)
    f0 = ws.max_row
    for c in ws[f0]:
        c.font, c.fill = Font(bold=True, color='FFFFFF'), PatternFill('solid', fgColor='1F4E5F')
        c.alignment = Alignment(wrap_text=True, vertical='center')
    for f in filas:
        ws.append(f)
    for i, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = a
    ws.freeze_panes = ws.cell(f0 + 1, 1)
    ws.auto_filter.ref = f'A{f0}:{get_column_letter(len(cab))}{max(ws.max_row, f0 + 1)}'
    return ws, f0 + 1


def tipo_de_plano(ruta):
    """-> ('vigas' | 'losa' | None, rotulos leidos, textos que parecen refuerzo y no se entienden)"""
    leidos, raros, viga, tipos = 0, set(), False, set()
    for _, _, T in abrir(ruta):
        viga |= any(t['texto'].startswith('V-F') for t in T)
        for t in T:
            bs = interpretar(t)
            if bs is None:
                raros.add(t['texto'])
            elif bs:
                leidos += 1
                tipos |= {(b['tipo'], bool(b['sep'])) for b in bs}
    tipo = 'vigas' if viga and ('R', False) in tipos else 'losa' if ('R', True) in tipos else None
    return tipo, leidos, raros


def leer(planos, al):
    """planos: [{"nombre", "ruta", "veces"}] -> vigas, losas, estado de lectura por plano. Un plano malo no detiene los demas."""
    vs, losas, estado = [], [], []
    for p in planos:
        nombre = re.sub(r'(?i)\.pdf$', '', p['nombre']).lstrip('=+-@ ')
        cod = re.findall(r'(?:^|[-_ ])(E\d+[A-Z]?)(?=[-_ ]|$)', nombre)
        h = cod[-1] if cod else nombre[:20]
        tipo, leidos, raros = None, 0, ()
        try:
            with open(p['ruta'], 'rb') as f:
                if b'/Encrypt' in f.read():
                    raise ValueError('el PDF esta protegido; exportarlo sin clave')
            tipo, leidos, raros = tipo_de_plano(p['ruta'])
            if not any(T for _, _, T in abrir(p['ruta'])):
                al.append((h, nombre, 'ALTA', 'Lectura', 'El PDF no trae texto (parece escaneado o impreso como imagen). No se cuantifica.'))
            elif tipo == 'vigas':
                nuevas = mv.leer_plano(p['ruta'], h, al)
                for v in nuevas:
                    v['veces'] = p['veces']
                vs += nuevas
            elif tipo == 'losa':
                elem = re.sub(r'\s+', ' ', nombre.split(h, 1)[-1]).strip(' -_') or nombre
                losas.append(dict(hoja=h, elemento=elem, veces=p['veces'], barras=leer_losa(p['ruta'], h, elem, al)))
            else:
                ej = '; '.join(sorted(raros)[:15])
                al.append((h, nombre, 'ALTA', 'Alcance', 'Plano NO cuantificado: el aplicativo lee despieces de vigas de fundación y refuerzo adicional de losas.'
                           + (f' Textos de refuerzo sin leer ({len(raros)}): {ej}' if raros else '')))
        except Exception as e:
            tipo = None
            al.append((h, nombre, 'ALTA', 'Lectura', f'No se pudo leer el archivo: {e}'))
        estado.append(dict(plano=h, nombre=nombre, tipo=tipo, leidos=leidos, raros=len(raros), veces=p['veces']))
    return vs, losas, estado


def generar(planos, salida, titulo, cartilla=None, dli_salida=None):
    """Escribe el Excel y, con una cartilla base, el .dli. -> resumen para la pantalla."""
    abrir.cache_clear()
    al, cont = [], []
    vs, losas, estado = leer(planos, al)
    regs = None
    if cartilla:
        try:
            regs = dli.leer(cartilla)
            nombres = {re.sub(r'-\d+$', '', n) for n, _, _ in dli.elementos(regs)}
        except Exception as e:
            regs = None
            al.append(('Cartilla', '-', 'ALTA', 'Cartilla', f'No se pudo leer el .dli elegido: {e}. No se genera el archivo de DL-NET.'))
        else:
            if nombres & {v['nombre'] for v in vs}:
                cont = contraste_vigas(vs, cartilla, al)
    total = Counter(v['nombre'] for v in vs)
    visto = Counter()
    for v in vs:
        visto[v['nombre']] += 1
        v.setdefault('id', v['nombre'] + (f'-{visto[v["nombre"]]}' if total[v['nombre']] > 1 else ''))

    kilos = Counter()
    for x in vs + losas:
        for b in x['barras']:
            kilos[b['num']] += (mv.peso(b) or 0) * x['veces']
    al.sort(key=lambda a: (ORDEN[a[2]], a[0], a[1]))
    excel(salida, titulo, vs, losas, al, cont, estado)

    if regs and (vs or losas):
        el = [(v['id'], v['veces'], [dli.linea(b) for b in v['barras'] if 'corte' in b]) for v in vs]
        el += [(f'{l["hoja"]} {l["elemento"]}'[:30].strip(), l['veces'], [dli.linea(b) for b in l['barras']]) for l in losas]
        dli.escribir(dli_salida, dli.con_elementos(regs, el))
        if dli.elementos(dli.leer(dli_salida)) != el:
            raise ValueError('el .dli generado no se lee igual a lo calculado')
    return dict(planos=estado, vigas=len(vs), losas=len(losas), dli=bool(regs and (vs or losas)),
                kilos=[[NUM[n][0], k] for n, k in sorted(kilos.items())],
                alertas=[list(a) for a in al], contraste=[sum(f[5] == f[6] for f in cont), len(cont)])


ORDEN = {'ALTA': 0, 'MEDIA': 1, 'REVISAR': 2, 'BAJA': 3}
SUPUESTOS = [
    'Resultado candidato: requiere revisión de un ingeniero antes de comprar o figurar acero.',
    'La longitud de las barras rectas es la L del rótulo; se supone que ya incluye el gancho. Confirmarlo en las notas generales del proyecto.',
    'Tramo recto y número de escuadras se miden en el dibujo con la escala rotulada. Longitud por gancho = (L - tramo recto) / ganchos.',
    'Estribos y ganchos de fundación: sección menos 7,5 cm de recubrimiento por cara. Confirmarlo en las notas generales del proyecto.',
    'Longitud de gancho de estribo: 0,13 m en 3/8" y 0,18 m en 1/2", según cartillas DL-NET revisadas.',
    'Pesos por metro nominales: 1/4" 0,249; 3/8" 0,56; 1/2" 0,994; 5/8" 1,552; 3/4" 2,235; 7/8" 3,042; 1" 3,973 kg/m.',
    'Separación de estribos: NSR-10 C.15.13.4 (vigas de amarre de cimentación). Escuadras: C.7.1.2 (12 db). Confirmar en la publicación oficial.',
    'En el .dli las barras en L y en C llevan la longitud total del rótulo y la medida de cada escuadra, redondeada al centímetro.',
    'No se cuantifican mallas, muros, pilas, columnas, vigas aéreas, escaleras ni detalles típicos.']


def excel(salida, titulo, vs, losas, al, cont, estado):
    wb = Workbook()
    res = wb.active
    res.title = 'Resumen'
    filas = []
    for v in vs:
        for b in v['barras']:
            g = b.get('ganchos') if b['tipo'] == 'R' else None
            medida = f'{b["a"]:.2f} x {b["b"]:.2f}' if b.get('b') else (f'{b["a"]:.2f}' if 'a' in b else None)
            filas.append([v['hoja'], v['id'], b['texto'], 'Z (escuadras opuestas)' if g == 2 and b['opuestos'] else FORMA[b['tipo'], g], NUM[b['num']][0], b['cant'],
                          b['sep'] and b['sep'] / 100, medida, b.get('recto'), g if b['tipo'] == 'R' else 2,
                          b['sobra'] / g if g else b.get('g'), b.get('corte'), v['veces'], NUM[b['num']][1], None, dli.linea(b) if 'corte' in b else None])
    for l in losas:
        for b in l['barras']:
            filas.append([l['hoja'], l['elemento'], b['texto'], 'Recta', NUM[b['num']][0], b['cant'], b['sep'], None, None,
                          0, None, b['L'], l['veces'], NUM[b['num']][1], None, dli.linea(b)])
    ws, f0 = hoja(wb, 'Memorias', ['Plano', 'Elemento', 'Rótulo leído', 'Forma', 'Diámetro', 'Cantidad', 'Separación (m)',
                                   'Medidas estribo o gancho (m)', 'Tramo recto medido (m)', 'No. ganchos', 'Longitud por gancho (m)',
                                   'Longitud de corte (m)', 'Veces que se repite', 'Peso (kg/m)', 'Peso total (kg)', 'Línea DL-NET'],
                  filas, [9, 26, 22, 34, 10, 10, 12, 18, 14, 10, 13, 13, 12, 10, 13, 36])
    ult = max(ws.max_row, f0)
    for r in range(f0, ws.max_row + 1):
        ws.cell(r, 15, f'=F{r}*L{r}*M{r}*N{r}')
        for c in (7, 9, 11, 12, 15):
            ws.cell(r, c).number_format = '#,##0.00'

    if cont:
        w, f = hoja(wb, 'Contraste vigas', ['Plano', 'Viga (nombre en cartilla)', 'Tipo', 'Diámetro', 'Longitud o lado (m)', 'Cantidad en plano', 'Cantidad en cartilla', 'Diferencia', 'Estado'],
                    cont, [9, 24, 8, 10, 18, 16, 18, 12, 14], 'R = longitudinal, E = estribo (lado corto), G = gancho (largo)')
        for r in range(f, w.max_row + 1):
            w.cell(r, 8, f'=F{r}-G{r}')
            w.cell(r, 9, f'=IF(H{r}=0,"Igual","DIFERENTE")')
    w, f = hoja(wb, 'Alertas', ['Plano', 'Elemento', 'Nivel', 'Tipo', 'Qué se encontró'], al, [10, 28, 10, 13, 120])
    for r in w.iter_rows(min_row=f):
        r[4].alignment = Alignment(wrap_text=True, vertical='top')
    hoja(wb, 'Lectura', ['Plano', 'Archivo', 'Tipo reconocido', 'Rotulos leídos', 'Textos distintos sin leer', 'Veces'],
         [[e['plano'], e['nombre'], e['tipo'] or 'NO CUANTIFICADO', e['leidos'], e['raros'], e['veces']] for e in estado], [10, 60, 18, 12, 14, 8])
    hoja(wb, 'Supuestos', ['Supuestos y límites'], [[s] for s in SUPUESTOS], [140])

    res.append([titulo])
    res['A1'].font = Font(bold=True, size=14)
    res.append(['Resultado candidato, pendiente de revisión por ingeniero'])
    res.append([])
    res.append(['Diámetro', 'Peso (kg)'])
    for c in res[4]:
        c.font = Font(bold=True)
    for d in sorted({b['num'] for x in vs + losas for b in x['barras']}):
        n = NUM[d][0]
        crit = n.replace('"', '""')
        res.append([n, f'=SUMIFS(Memorias!O{f0}:O{ult},Memorias!E{f0}:E{ult},"{crit}")'])
    fin = res.max_row
    res.append(['Total', f'=SUM(B5:B{fin})'])
    for c in res[fin + 1]:
        c.font = Font(bold=True)
    res.append([])
    for k, n in sorted(Counter((a[2], a[3]) for a in al).items(), key=lambda x: ORDEN[x[0][0]]):
        res.append([f'Alertas {k[0].lower()} - {k[1]}', n])
    for r in range(5, fin + 2):
        res.cell(r, 2).number_format = '#,##0'
    res.column_dimensions['A'].width, res.column_dimensions['B'].width = 40, 16
    wb.save(salida)
