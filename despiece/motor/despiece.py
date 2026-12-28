"""Planos PDF -> memorias en Excel, alertas y cartilla .dli de DL-NET."""
import re
import traceback
from collections import Counter, defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import cajas
import cimentacion
import columnas
import dli
import ifc
import losas_base
import modelo
import muros
import vigas as mv
from lector import NUM, abrir, interpretar

FORMA = {('E', None): 'Estribo rectangular', ('G', None): 'Gancho suplementario', ('C', None): 'Estribo circular (diámetro x traslapo)', ('S', None): 'Espiral (longitud total)', ('R', 0): 'Recta',
         ('R', 1): 'L (una escuadra)', ('R', 2): 'C (dos escuadras)',
         ('R', None): 'Sin confirmar', ('M', None): 'Panel de malla (cantidad en paneles, peso por panel)'}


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
            barras += [dict(b, texto=t['texto'], corte=b['L']) for b in bs if b['tipo'] == 'R' and b['sep']]
        if any(t['texto'] == '1#3' for t in T):
            al.append((hoja, elem, 'MEDIA', 'Alcance', 'El detalle de refuerzo en ductos (1#3 por lado) no se cuantifica: el plano no da el número de ductos.'))
    return barras


def contraste(vs, ruta, al):
    """Compara elemento por elemento contra la cartilla; repetidos se emparejan en el orden del plano."""
    grupos = defaultdict(list)
    elems = dli.elementos(dli.leer(ruta))
    for n, c, ls in elems:
        grupos[re.sub(r'-\d+$', '', n)].append((n, c, ls))
    if not any(c for _, c, _ in elems):
        al.append(('Cartilla', '-', 'ALTA', 'Cartilla', f'La cartilla tiene cantidad 0 en los {len(elems)} elementos; confirmar en DL-NET que el peso total no de cero.'))
    filas = []
    for v in vs:
        g = grupos[v['nombre']]
        nombre, veces, ls = g.pop(0) if g else (None, None, [])
        v['id'] = nombre or v['nombre']
        if v.get('son') and veces and veces != v['veces']:
            al.append(('Cartilla', v['id'], 'ALTA', 'Cartilla', f'El plano indica {v["veces"]} muros iguales y la cartilla tiene {veces}.'))
        plano, cart = Counter(), Counter()
        for b in v['barras']:
            if 'corte' in b:
                plano[b['tipo'], b['num'], tuple(round(b[k], 2) for k in (('L',) if b['tipo'] == 'R' else ('a', 'b')) if b.get(k))] += b['cant']
        ganchos = defaultdict(set)
        for x in ls:
            t, c, n, med, gan = dli.interpretar(x)
            k = t, n, tuple(round(m, 2) if isinstance(m, float) else m for m in med)
            # 3 cm o menos es redondeo de recubrimiento, no otra barra
            igual = [p for p in plano if p[:2] == k[:2] and len(p[2]) == len(k[2]) and all(isinstance(j, float) and abs(i - j) < .035 for i, j in zip(p[2], k[2]))]
            cart[min(igual, key=lambda p: sum(abs(i - j) for i, j in zip(p[2], k[2]))) if igual else k] += c
            if t != 'R':
                ganchos[t, n].add(gan)
        for (t, n), gs in ganchos.items():
            if n in mv.GANCHO_EST and gs != {mv.GANCHO_EST[n]}:
                al.append(('Cartilla', v['id'], 'MEDIA', 'Cartilla', f'{t} de {NUM[n][0]} con gancho {sorted(gs)} m; en el resto de la cartilla ese diámetro usa {mv.GANCHO_EST[n]:.2f} m.'))
        for k in sorted(set(plano) | set(cart), key=str):
            filas.append((v['hoja'], v['id'], k[0], NUM[k[1]][0], ' x '.join(f'{x:.2f}' if isinstance(x, float) else x for x in k[2]), plano[k], cart[k]))
    for g in grupos.values():
        filas += [('-', n, '-', '-', '-', 0, 'solo en cartilla') for n, _, _ in g]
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
    """-> (tipos de despiece que trae la hoja, rotulos leidos, textos que parecen refuerzo y no se entienden)"""
    leidos, raros, viga, malla, formas = 0, set(), False, False, set()
    for _, _, T in abrir(ruta):
        if muros.es_muros(T):
            return ['muros'], sum(bool(muros.VERTICAL.match(t['texto']) or muros.TRANSV.match(t['texto'])) for t in T), raros
        for nombre, m in (('cajas', cajas.es_cajas), ('zapatas', cajas.es_zapatas), ('columnas', columnas.es_columnas), ('pilas', cimentacion.es_pilas), ('cimentacion', cimentacion.es_planta_vf)):
            if m(T):
                return [nombre], sum(bool(re.search(r'\d\s*E?\s*#\d', t['texto'])) for t in T), raros
        capas = losas_base.capas(T)
        malla |= bool(capas)
        leidos += len(capas)
        viga |= any(t['texto'].startswith('V-F') for t in T) or \
            any(re.fullmatch(r'V-[`\w]+', t['texto']) for t in T) and any(t['texto'].startswith('Nivel') for t in T)
        for t in T:
            bs = interpretar(t)
            if bs is None:
                raros.add(t['texto'])
            elif bs:
                leidos += 1
                formas |= {(b['tipo'], bool(b['sep'])) for b in bs}
    return [n for n, si in (('vigas', viga and ('R', False) in formas), ('malla', malla), ('losa', ('R', True) in formas)) if si], leidos, raros


LECTORES = {'cajas': cajas.leer_plano, 'zapatas': cajas.leer_zapatas, 'vigas': mv.leer_plano, 'muros': muros.leer_plano, 'columnas': columnas.leer_plano,
            'pilas': cimentacion.leer_pilas, 'cimentacion': cimentacion.leer_vf}


TRAZAS = []      # errores completos de la ultima corrida, para el diagnostico


def leer(planos, al, con_modelo=False):
    """planos: [{"nombre", "ruta", "veces"}] -> elementos, losas, estado de lectura por plano. Un plano malo no detiene los demas."""
    vs, losas, estado, en_planta, vigas_planta, plantas, esps = [], [], [], Counter(), {}, [], []
    for p in planos:
        nombre = re.sub(r'(?i)\.pdf$', '', p['nombre']).lstrip('=+-@ ')
        cod = re.findall(r'(?:^|[-_ ])(E-?\d+[A-Z]?)(?=[-_ ]|$)', nombre)
        h = cod[-1] if cod else nombre[:20]
        tipos, leidos, raros = [], 0, ()
        try:
            with open(p['ruta'], 'rb') as f:
                if b'/Encrypt' in f.read():
                    raise ValueError('el PDF esta protegido; exportarlo sin clave')
            tipos, leidos, raros = tipo_de_plano(p['ruta'])
            for _, _, T in abrir(p['ruta']):
                cols = columnas.localizadas(T)
                en_planta += cols
                if cols and not tipos:
                    tipos, leidos = ['localizacion'], sum(cols.values())
                ubica = cajas.zapatas_en_planta(T), cajas.columnas_en_planta(T), cajas.vigas_en_planta(T)
                if any(ubica) and 'cajas' not in tipos:
                    plantas.append((h, *ubica))
                    if not tipos:
                        tipos, leidos = ['planta'], sum(ubica[0].values()) + sum(ubica[1].values()) + sum(n for n, _ in ubica[2].values())
                    mallas = sorted({m[0] for t in T if (m := re.search(r'\d+(?:\.\d+)?mm\s*(?:-|c/)\s*\d?\.\d+', t['texto']))})
                    if mallas and not con_modelo:
                        al.append((h, nombre, 'ALTA', 'Alcance', f'La placa lleva malla electrosoldada ({"; ".join(mallas)}) y no se cuantifica: falta el área de cada placa. Marca también el modelo IFC del edificio.'))
                for t in T:
                    if (m := re.match(r'(V-(?!F)[`\w]+) \(\d+x\d+\)', t['texto'])):
                        vigas_planta.setdefault(m[1].replace('`', ''), h)
            elem = re.sub(r'\s+', ' ', nombre.split(h, 1)[-1]).strip(' -_') or nombre
            if not any(T for _, _, T in abrir(p['ruta'])):
                al.append((h, nombre, 'ALTA', 'Lectura', 'El PDF no trae texto (parece escaneado o impreso como imagen). No se cuantifica.'))
            elif not tipos:
                ej = '; '.join(sorted(raros)[:15])
                al.append((h, nombre, 'ALTA', 'Alcance', 'Plano NO cuantificado: no se reconoció ningún despiece. El aplicativo lee zapatas, pilas, vigas de fundación, columnas, vigas aéreas, muros, refuerzo adicional y mallas de losas.'
                           + (f' Textos de refuerzo sin leer ({len(raros)}): {ej}' if raros else '')))
            if con_modelo:
                esps += modelo.especificaciones(p['ruta'], h, elem, al)
            for tipo in tipos:
                if tipo == 'malla' and con_modelo:
                    continue                                    # se calcula con el área del modelo
                if tipo in LECTORES:
                    nuevos = LECTORES[tipo](p['ruta'], h, al, **({'mixto': True} if tipo == 'vigas' and len(tipos) > 1 else {}))
                    for v in nuevos:
                        v['veces'] = p['veces'] * v.get('son', 1)
                    vs += nuevos
                elif tipo not in ('localizacion', 'planta'):
                    barras = (losas_base.leer if tipo == 'malla' else leer_losa)(p['ruta'], h, elem, al)
                    losas.append(dict(hoja=h, elemento=elem, veces=p['veces'], barras=barras))
        except Exception as e:
            tipos = []
            TRAZAS.append(traceback.format_exc())
            al.append((h, nombre, 'ALTA', 'Lectura', f'No se pudo leer el archivo: {e}'))
        estado.append(dict(plano=h, nombre=nombre, tipo=', '.join(tipos), leidos=leidos, raros=len(raros), veces=p['veces']))
    _cruzar(vs, en_planta, vigas_planta, al)
    repetidos = [k for k, n in Counter(e['plano'] for e in estado).items() if n > 1]
    if repetidos and plantas:
        al.append(('-', ', '.join(repetidos), 'ALTA', 'Alcance', 'Hay planos distintos con el mismo número: parecen de varios edificios. No se cruzaron las plantas con los despieces; haz el despiece de un edificio a la vez.'))
    else:
        cajas.cruzar(vs, plantas, al)
    return vs, losas, estado, esps


def _cruzar(vs, en_planta, vigas_planta, al):
    """Lo que un plano define y otro ubica: numero de columnas por tipo y vigas de planta sin despiece."""
    cols = {v['nombre']: v for v in vs if v['nombre'].startswith('COL ')}
    for n, v in cols.items():
        if en_planta[n]:
            v['veces'] *= en_planta[n]
        else:
            al.append((v['hoja'], n, 'ALTA', 'Alcance', 'No se conoce cuántas columnas hay de este tipo: falta marcar el plano de localización. Se cuantifica UNA.'))
    for n in en_planta if cols else ():
        if n not in cols:
            al.append(('-', n, 'ALTA', 'Alcance', f'Hay {en_planta[n]} columnas {n} en la localización y ningún plano marcado trae su despiece.'))
    con = {v['nombre'].split(' ')[0].replace('`', '') for v in vs if v.get('aerea')}
    falta = sorted(set(vigas_planta) - con)
    if con and falta:
        al.append((vigas_planta[falta[0]], ', '.join(falta), 'ALTA', 'Alcance', 'Estas vigas aparecen en planta y ningún plano marcado trae su despiece. No se cuantifican.'))


def lineas(barras):
    """Una línea DL-NET por figura distinta, con las cantidades sumadas."""
    c = Counter()
    for b in barras:
        if 'corte' in b and b['tipo'] != 'S':      # la espiral se digita en DL-NET
            c[dli.linea(dict(b, cant=0))[1:]] += b['cant']
    return [f'{n}{x}' for x, n in c.items()]


def leer_modelo(rutas, al):
    """Losas y muros medidos en el primer IFC; un modelo malo no detiene los planos. -> dict o None"""
    if len(rutas) > 1:
        al.append(('Modelo', '-', 'ALTA', 'Modelo', 'Se marcaron varios modelos IFC y solo se usó el primero; haz el despiece de un edificio a la vez.'))
    for r in rutas[:1]:
        try:
            losas, muros_ifc, fallas = ifc.medir(ifc.Modelo.abrir(r))
        except Exception as e:
            TRAZAS.append(traceback.format_exc())
            al.append(('Modelo', '-', 'ALTA', 'Modelo', f'No se pudo leer el modelo IFC: {e}. No se usa.'))
            return None
        for f in fallas:
            al.append(('Modelo', f['nivel'], 'ALTA', 'Modelo', f'No se pudo medir "{f["tipo"]}" ({f["motivo"]}).'))
        if not losas and not muros_ifc:
            al.append(('Modelo', '-', 'ALTA', 'Modelo', 'El modelo IFC no tiene losas ni muros medibles. No se usa.'))
            return None
        return dict(losas=losas, muros=muros_ifc)


def generar(planos, salida, titulo, cartillas=(), dli_salida=None, modelos=()):
    """Escribe el Excel y, si hay cartillas, el .dli sobre la primera y el contraste con todas. -> resumen para la pantalla."""
    abrir.cache_clear()
    TRAZAS.clear()
    al, cont = [], []
    mod = leer_modelo(modelos, al)
    vs, losas, estado, esps = leer(planos, al, bool(mod))
    if mod:
        mod['mallas'] = modelo.mallas(esps, mod['losas'], al)
        mod['cruce'] = modelo.muros(vs, mod['muros'], al)
        losas += modelo.como_losas(mod['mallas'])
    regs = None
    for c in cartillas:
        try:
            r = dli.leer(c)
            nombres = {re.sub(r'-\d+$', '', n) for n, _, _ in dli.elementos(r)}
        except Exception as e:
            al.append(('Cartilla', '-', 'ALTA', 'Cartilla', f'No se pudo leer un .dli elegido: {e}. No se usa.'))
            continue
        regs = regs or r
        suyos = [v for v in vs if v['nombre'] in nombres and 'id' not in v]
        if suyos:
            cont += contraste(suyos, c, al)
    total = Counter(v['nombre'] for v in vs)
    visto = Counter()
    for v in vs:
        visto[v['nombre']] += 1
        v.setdefault('id', v['nombre'] + (f'-{visto[v["nombre"]]}' if total[v['nombre']] > 1 else ''))

    kilos = Counter()
    for x in vs + losas:
        for b in x['barras']:
            kilos[b['num']] += (mv.peso(b) or 0) * x['veces']
    al = sorted(dict.fromkeys(al), key=lambda a: (ORDEN[a[2]], a[0], a[1]))
    excel(salida, titulo, vs, losas, al, cont, estado, mod)

    if regs and (vs or losas):
        el = [(v['id'], v['veces'], lineas(v['barras'])) for v in vs]
        el += [(f'{l["hoja"]} {l["elemento"]}'[:30].strip(), l['veces'], lineas(l['barras'])) for l in losas]
        el = [e for e in el if e[2]]
        dli.escribir(dli_salida, dli.con_elementos(regs, el))
        if dli.elementos(dli.leer(dli_salida)) != el:
            raise ValueError('el .dli generado no se lee igual a lo calculado')
    return dict(planos=estado, vigas=len(vs), losas=len(losas), dli=bool(regs and (vs or losas)),
                kilos=[[NUM[n][0], k] for n, k in sorted(kilos.items())],
                alertas=[list(a) for a in al], contraste=[sum(f[5] == f[6] for f in cont), len(cont)],
                modelo=mod and dict(losas=len(mod['losas']), area=sum(l['neta'] for l in mod['losas']), muros=len(mod['muros']), paneles=sum(f['paneles'] for f in mod['mallas'])))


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
    'Vigas aéreas: el sufijo (1), (2) o (3) del rótulo es recta, un gancho o dos. La L incluye los ganchos; se figuran con gancho estándar de 12 db. Estribos según la medida rotulada en cada tramo.',
    'Columnas: cada juego de estribos se multiplica por los ganchos dibujados en la sección, y el despiece por las columnas de ese tipo en la planta de localización.',
    'Pilas: longitud ESTIMADA con la profundidad aproximada del cuadro; estribo circular con 7,5 cm de recubrimiento, traslapo 0,40 m y ganchos 0,20 m como en las cartillas revisadas.',
    'Vigas de fundación en planta: longitud entre ejes y esquema general, en tramos de 12 m.',
    'Despieces en recuadros: estribos y ganchos salen del total rotulado ("SON n") y de la figura; los ganchos de las barras se deducen de la L y del tramo dibujado.',
    'Zapatas: barras = (lado - 15 cm) / separación + 1 por sentido, con la L del cuadro. Repeticiones según las medidas rotuladas en la planta.',
    'Muros: recubrimiento 2 cm; estribos y ganchos por piso multiplicados por los pisos de cada sección; horizontales por capa dibujada, acortadas en los bordes como muestra el dibujo.',
    'Muros: los ganchos por estribo de borde se cuentan en el dibujo. Los rótulos que se contradicen quedan en Alertas.',
    'Mallas con modelo IFC: el plano da la malla y las capas; el modelo, el área neta de cada placa. Paneles = área x capas / área útil del panel, sin desperdicio adicional de corte. Peso nominal del alambre.',
    'Mallas sin modelo: área del rectángulo de la losa medida en el dibujo, paneles de 2,35 x 6,00 m con 11,6 m2 útiles. Es una estimación hasta tener la modulación.',
    'No se cuantifican escaleras, muros no estructurales ni detalles típicos.']


def excel(salida, titulo, vs, losas, al, cont, estado, mod=None):
    wb = Workbook()
    res = wb.active
    res.title = 'Resumen'
    filas = []
    for v in vs:
        for b in v['barras']:
            g = b.get('ganchos') if b['tipo'] == 'R' else None
            medida = f'{b["a"]:.2f} x {b["b"]:.2f}' if b.get('b') else (f'{b["a"]:.2f}' if 'a' in b else None)
            filas.append([v['hoja'], v['id'], b['texto'], 'Z (escuadras opuestas)' if g == 2 and b['opuestos'] else FORMA[b['tipo'], g], NUM[b['num']][0], b['cant'],
                          b['sep'] and b['sep'] / 100, medida, b.get('recto'), g if b['tipo'] == 'R' else 0 if b['tipo'] == 'S' else 2,
                          b['sobra'] / g if g else b.get('g'), b.get('corte'), v['veces'], NUM[b['num']][1], None, dli.linea(b) if 'corte' in b and b['tipo'] != 'S' else None])
    for l in losas:
        for b in l['barras']:
            malla = b['tipo'] == 'M'
            filas.append([l['hoja'], l['elemento'], b['texto'], FORMA['M', None] if malla else 'Recta', NUM[b['num']][0], b['cant'], b['sep'],
                          f'{b["a"]:.2f} x {b["b"]:.2f}' if malla else None, None, 0, None, b['corte'], l['veces'], NUM[b['num']][1], None, dli.linea(b)])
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
        w, f = hoja(wb, 'Contraste', ['Plano', 'Elemento (nombre en cartilla)', 'Tipo', 'Diámetro', 'Medida (m)', 'Cantidad en plano', 'Cantidad en cartilla', 'Diferencia', 'Estado'],
                    cont, [9, 24, 8, 10, 18, 16, 18, 12, 14], 'R = barra longitudinal (longitud total), E = estribo (lados), G = gancho u horizontal con ganchos (tramo recto)')
        for r in range(f, w.max_row + 1):
            w.cell(r, 8, f'=F{r}-G{r}')
            w.cell(r, 9, f'=IF(H{r}=0,"Igual","DIFERENTE")')
    if mod:
        hojas_modelo(wb, mod)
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


def hojas_modelo(wb, mod):
    if mod['mallas']:
        w, f0 = hoja(wb, 'Mallas', ['Plano', 'Nivel en el modelo', 'Malla', 'Capas (del plano)', 'Área neta de la placa (m2, medida en el modelo)', 'Traslapo (m)', 'Área útil por panel (m2)', 'Paneles', 'Peso por panel (kg)', 'Peso (kg)', 'kg/m2 de placa'],
                     [[f['hoja'], f['nivel'], NUM[f['num']][0], f['capas'], f['neta'], f['traslapo'], None, None, NUM[f['num']][1]] for f in mod['mallas']], [9, 26, 12, 10, 20, 11, 12, 10, 12, 12, 12],
                     f'MEDIDO: el área. ESTIMADO: los paneles, repartiendo el área entre el panel de {losas_base.PANEL[0]:.2f} x {losas_base.PANEL[1]:.2f} m menos el traslapo en los dos sentidos; no reemplaza el plano de modulación.')
        for r in range(f0, w.max_row + 1):
            w.cell(r, 7, f'=({losas_base.PANEL[0]}-F{r})*({losas_base.PANEL[1]}-F{r})')
            w.cell(r, 8, f'=ROUNDUP(ROUND(E{r}*D{r}/G{r},6),0)')
            w.cell(r, 10, f'=H{r}*I{r}')
            w.cell(r, 11, f'=J{r}/E{r}')
            for c in (5, 6, 7, 9, 10, 11):
                w.cell(r, c).number_format = '#,##0.00'
    g = {}
    for m in mod['muros']:
        d = g.setdefault((m['cota'] or 0, m['nivel'], m['tipo'], round(m['espesor'], 3)), [0, 0, 0, 0])
        for i, v in enumerate((1, m['largo'], m['bruta'], m['neta'])):
            d[i] += v
    filas = [['Losa', l['nivel'], l['tipo'], round(l['espesor'], 3), 1, None, l['bruta'], l['neta']] for l in sorted(mod['losas'], key=lambda l: l['cota'] or 0)]
    filas += [['Muro', n, t, e, *d] for (_, n, t, e), d in sorted(g.items())]
    w, f0 = hoja(wb, 'Modelo IFC', ['Elemento', 'Nivel', 'Tipo en el modelo', 'Espesor (m)', 'Cantidad', 'Longitud total (m)', 'Área bruta (m2)', 'Área neta (m2)', 'Concreto (m3)'], filas, [10, 26, 40, 11, 10, 14, 14, 14, 14],
                 'Medido en la geometría del modelo. Área neta = menos vanos y huecos. En los muros es el área de una cara; el modelo recorta un muro donde lo cruza otro.')
    for r in range(f0, w.max_row + 1):
        w.cell(r, 9, f'=D{r}*H{r}')
        for c in (4, 6, 7, 8, 9):
            w.cell(r, c).number_format = '#,##0.00'
    if mod['cruce']:
        w, f0 = hoja(wb, 'Muros plano-modelo', ['Piso', 'Muro', 'Cantidad en plano', 'Cantidad en modelo', 'Longitud en plano (m)', 'Espesor en plano (m)', 'Espesor en modelo (m)', 'Área neta en modelo (m2, una cara)', 'Estado'],
                     [[f['piso'], f['muro'], f['veces'], f['modelo'], f['largo'], f['espesor'], f['espesor_modelo'], f['neta'],
                       'REVISAR CANTIDAD' if f['modelo'] < f['veces'] else 'REVISAR ESPESOR' if f['otro'] else 'Igual'] for f in mod['cruce']], [8, 12, 11, 11, 13, 13, 13, 16, 20],
                     'Se emparejan por longitud: el modelo puede medir hasta dos espesores menos, porque recorta el muro en los cruces.')
        for r in range(f0, w.max_row + 1):
            w.cell(r, 8).number_format = '#,##0.00'


def diagnostico(planos, modelos=()):
    """Todo lo que hace falta para saber por que un plano no se lee, sin tener el PDF. No sale del navegador."""
    abrir.cache_clear()
    TRAZAS.clear()
    al, sal = [], []
    for p in planos:
        d = dict(nombre=p['nombre'], veces=p['veces'])
        sal.append(d)
        try:
            with open(p['ruta'], 'rb') as f:
                b = f.read()
            d.update(bytes=len(b), cabecera=b[:8].decode('latin1'), cifrado=b'/Encrypt' in b, paginas=[])
            for _, pag, T in abrir(p['ruta']):
                lineas_pag = [[round(l[k], 1) for k in ('x0', 'top', 'x1', 'bottom')] for l in pag.lines]
                pruebas = {}
                for n, f in (('muros', muros.es_muros), ('cajas', cajas.es_cajas), ('zapatas', cajas.es_zapatas), ('columnas', columnas.es_columnas),
                             ('pilas', cimentacion.es_pilas), ('cimentacion', cimentacion.es_planta_vf), ('malla', losas_base.capas),
                             ('localizacion', columnas.localizadas), ('zapatas_planta', cajas.zapatas_en_planta), ('columnas_planta', cajas.columnas_en_planta), ('vigas_planta', cajas.vigas_en_planta)):
                    try:
                        pruebas[n] = str(f(T))[:300]
                    except Exception:
                        pruebas[n] = traceback.format_exc()
                d['paginas'].append(dict(
                    ancho=pag.width, alto=pag.height, giro=pag.rotation, imagenes=len(pag.images), curvas=len(pag.curves), rectangulos=len(pag.rects),
                    fuentes=Counter(c['fontname'] for c in pag.chars).most_common(10), grosores=Counter(round(l['linewidth'], 2) for l in pag.lines).most_common(12),
                    reconocedores=pruebas, leidos=sum(bool(interpretar(t)) for t in T), sin_leer=sorted({t['texto'] for t in T if interpretar(t) is None}),
                    textos=[[t['texto'], round(t['x'], 1), round(t['y'], 1), round(t['tam'], 1), int(t['h'])] for t in T],
                    total_lineas=len(lineas_pag), lineas=[l for l in lineas_pag if l[2] - l[0] > 5 or l[3] - l[1] > 5][:8000]))
        except Exception:
            d['error'] = traceback.format_exc()
    vs, losas, estado, _ = leer(planos, al)
    ms = []
    for r in modelos:
        mod = leer_modelo([r], al)
        ms.append(mod and dict(losas=mod['losas'], muros=[[m['nivel'], m['tipo'], *(round(m[k], 3) for k in ('espesor', 'largo', 'alto', 'neta'))] for m in mod['muros']]))
    return dict(planos=sal, modelos=ms, lectura=estado, alertas=al, trazas=TRAZAS,
                elementos=[dict(hoja=v['hoja'], nombre=v['nombre'], veces=v['veces'], barras=[lineas([b])[0] if lineas([b]) else b['texto'] for b in v['barras']]) for v in vs])
