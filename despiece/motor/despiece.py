"""Planos PDF -> memorias en Excel, alertas y cartilla .dli de DL-NET."""
import json
import re
import traceback
from collections import Counter, defaultdict

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

import bordes
import cajas
import cimentacion
import columnas
import dli
import dwg
import dwgcol
import escaleras
import tanques
import ifc
import losas_base
import mamposteria
import modelo
import muros
import pantallas
import pilotes
import tenores
import vigas as mv
from lector import NUM, abrir, interpretar, notacion

FORMA = {('E', None): 'Estribo rectangular', ('G', None): 'Gancho suplementario', ('C', None): 'Estribo circular (diámetro x traslapo)', ('S', None): 'Espiral (medida = diámetro)', ('R', 0): 'Recta',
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
        if pantallas.es_pantallas(T):
            return ['pantallas'], sum(bool(pantallas.ROTULO.search(t['texto'])) for t in T), raros
        for nombre, m in (('escaleras', escaleras.es_escaleras), ('tanques', tanques.es_tanques), ('cajas', cajas.es_cajas), ('zapatas', cajas.es_zapatas), ('columnas', columnas.es_columnas), ('pilotes', pilotes.es_pilotes), ('cabezales', pilotes.es_cabezales), ('pilas', cimentacion.es_pilas), ('cimentacion', cimentacion.es_planta_vf)):
            if m(T):
                return [nombre], sum(bool(re.search(r'\d\s*E?\s*#\d' if nombre != 'tanques' else r'#\d+[-.]', t['texto'])) for t in T), raros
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


LECTORES = {'cajas': cajas.leer_plano, 'zapatas': cajas.leer_zapatas, 'vigas': mv.leer_plano, 'muros': muros.leer_plano, 'pantallas': pantallas.leer_plano, 'columnas': columnas.leer_plano,
            'pilas': cimentacion.leer_pilas, 'cimentacion': cimentacion.leer_vf, 'dwg': dwg.leer_plano, 'escaleras': escaleras.leer_plano, 'tanques': tanques.leer_plano, 'pilotes': pilotes.leer_pilotes, 'cabezales': pilotes.leer_cabezales}


def es_dwg(p):
    return p['nombre'].lower().endswith('.dwg')


def leer_dwg(p, h, nombre, vs, al):
    if p.get('error'):
        raise ValueError(p['error'])
    T = dwg.abrir(p['ruta'])['textos']
    leidos = sum(bool(notacion(t['texto'])) for t in T)
    columnas_dwg, pilas_dwg = dwgcol.titulos(T)
    tipos = [n for n, si in (('dwg', dwg.es_vigas(p['ruta'])), ('dwg_columnas', columnas_dwg), ('dwg_pilas', pilas_dwg)) if si]
    if not tipos:
        al.append((h, nombre, 'ALTA' if leidos else 'MEDIA', 'Alcance', f'DWG NO cuantificado: no se reconoció ningún despiece de vigas (nombre, sección y piso a la izquierda del alzado), columnas ("REFUERZO VERTICAL" y sus ejes) ni pilas ("DETALLE DE PILAS"). Tiene {leidos} rótulos de refuerzo.'))
        return [], leidos
    for n in tipos:
        nuevos = {'dwg': dwg.leer_plano, 'dwg_columnas': dwgcol.leer_columnas, 'dwg_pilas': dwgcol.leer_pilas}[n](p['ruta'], h, al)
        for v in nuevos:
            v['veces'], v['lector'] = p['veces'] * v['son'], n
        vs += nuevos
    return tipos, leidos


AVISAR = [lambda texto: None]  # AVISAR[0] cuenta el avance; el aplicativo la cambia para mostrarlo en pantalla
TRAZAS = []      # errores completos de la ultima corrida, para el diagnostico


def leer(planos, al, con_modelo=False, genericas=None):
    """planos: [{"nombre", "ruta", "veces"}] -> elementos, losas, estado de lectura por plano. Un plano malo no detiene los demas."""
    vs, losas, estado, en_planta, vigas_planta, plantas, esps, piezas, caps, dets, escs = [], [], [], Counter(), {}, [], [], [], defaultdict(list), {}, []
    for i, p in enumerate(planos, 1):
        nombre = re.sub(r'(?i)\.(pdf|dwg)$', '', p['nombre']).lstrip('=+-@ ')
        AVISAR[0](f'Interpretando {i} de {len(planos)}: {nombre}')
        cod = re.findall(r'(?:^|[-_ ])(E-?\d+[A-Z]?)(?=[-_ ]|$)', nombre)
        h = cod[-1] if cod else nombre[:20]
        tipos, leidos, raros = [], 0, ()
        try:
            if es_dwg(p):
                tipos, leidos = leer_dwg(p, h, nombre, vs, al)
                estado.append(dict(plano=h, nombre=nombre, tipo=', '.join(tipos), leidos=leidos, raros=0, veces=p['veces']))
                continue
            with open(p['ruta'], 'rb') as f:
                if b'/Encrypt' in f.read():
                    raise ValueError('el PDF esta protegido; exportarlo sin clave')
            tipos, leidos, raros = tipo_de_plano(p['ruta'])
            for _, _, T in abrir(p['ruta']):
                cols = columnas.localizadas(T)
                en_planta += cols
                for n, medidas in pilotes.en_planta(T).items():
                    caps[n] += medidas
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
                    if (m := re.match(r'(V-(?!F|T\b)[`\w]+) \(\d+x\d+\)', t['texto'])):
                        vigas_planta.setdefault(m[1].replace('`', ''), h)
            elem = re.sub(r'\s+', ' ', nombre.split(h, 1)[-1]).strip(' -_') or nombre
            if not tipos and (barras := bordes.adicional(p['ruta'], h, al)):
                tipos = ['adicional']
                vs.append(dict(hoja=h, nombre=('REF ADICIONAL ' + ('CUBIERTA' if re.search('CUBIERTA', nombre, re.I) else 'PISO TIPO' if re.search('PISO TIPO', nombre, re.I) else elem))[:30], son=1, veces=p['veces'], lector='bordes_losa', barras=barras, tipica=bool(re.search(r'TIPO|T[IÍ]PIC', nombre, re.I)) and p['veces'] == 1))
            for v in bordes.vigas_borde(p['ruta'], h, elem, p['veces'], genericas or {}, al):
                v['veces'], v['lector'] = p['veces'], 'vigas_borde'
                vs.append(v)
                tipos = tipos or ['vigas_borde']
            for clave, d in bordes.detalles(p['ruta'], h).items():
                dets.setdefault(clave, d)
                tipos = tipos or ['detalles']
                leidos += len(d['barras'])
            if not any(T for _, _, T in abrir(p['ruta'])):
                al.append((h, nombre, 'ALTA', 'Lectura', 'El PDF no trae texto (parece escaneado o impreso como imagen). No se cuantifica.'))
            elif not tipos and (not leidos and not raros or re.search(r'(?i)[ií]ndice|especificaciones|notas generales', nombre)):
                tipos = ['informativo']
                al.append((h, nombre, 'BAJA', 'Alcance', 'La hoja no trae despiece: es una planta, un índice o especificaciones. No suma acero.'))
            elif not tipos:
                ej = '; '.join(sorted(raros)[:15])
                al.append((h, nombre, 'ALTA', 'Alcance', 'Plano NO cuantificado: no se reconoció ningún despiece. El aplicativo lee zapatas, pilas, pilotes, cabezales, vigas de fundación, columnas, vigas aéreas, muros, escaleras, refuerzo adicional y mallas de losas.'
                           + (f' Textos de refuerzo sin leer ({len(raros)}): {ej}' if raros else '')))
            if con_modelo:
                esps += modelo.especificaciones(p['ruta'], h, elem, al)
            for tipo in tipos:
                if tipo == 'malla' and con_modelo:
                    continue                                    # se calcula con el área del modelo
                if tipo in LECTORES:
                    nuevos = LECTORES[tipo](p['ruta'], h, al, **({'mixto': True} if tipo == 'vigas' and len(tipos) > 1 else {}))
                    if tipo == 'pantallas':                     # alzado y secciones pueden venir en hojas distintas
                        piezas += nuevos
                        continue
                    if tipo in ('escaleras', 'tanques'):        # se arman al final, con las demás hojas y el modelo
                        for x in nuevos:
                            x.update(tipo=tipo, veces=p['veces'])
                        escs += nuevos
                        continue
                    for v in nuevos:
                        v['veces'], v['lector'] = p['veces'] * v.get('son', 1), tipo
                    vs += nuevos
                elif tipo not in ('localizacion', 'planta', 'informativo', 'adicional', 'detalles', 'vigas_borde'):
                    barras = (losas_base.leer if tipo == 'malla' else leer_losa)(p['ruta'], h, elem, al)
                    losas.append(dict(hoja=h, elemento=elem, veces=p['veces'], barras=barras))
        except Exception as e:
            tipos = []
            TRAZAS.append(traceback.format_exc())
            al.append((h, nombre, 'ALTA', 'Lectura', f'No se pudo leer el archivo: {e}'))
        estado.append(dict(plano=h, nombre=nombre, tipo=', '.join(tipos), leidos=leidos, raros=len(raros), veces=p['veces']))
    for v in pantallas.armar(piezas, al) if piezas else ():
        v['veces'], v['lector'] = v['son'], 'pantallas'
        vs.append(v)
    _cruzar(vs, en_planta, vigas_planta, al)
    pilotes.cruzar(vs, caps, al)
    repetidos = [k for k, n in Counter(e['plano'] for e in estado).items() if n > 1]
    if repetidos and plantas:
        al.append(('-', ', '.join(repetidos), 'ALTA', 'Alcance', 'Hay planos distintos con el mismo número: parecen de varios edificios. No se cruzaron las plantas con los despieces; haz el despiece de un edificio a la vez.'))
    else:
        cajas.cruzar(vs, plantas, al)
    return vs, losas, estado, esps, dets, escs


def _cruzar(vs, en_planta, vigas_planta, al):
    """Lo que un plano define y otro ubica: numero de columnas por tipo y vigas de planta sin despiece."""
    cols = {v['nombre']: v for v in vs if v['nombre'].startswith('COL ') and not v.get('ejes')}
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
        n, resto = (b['cant'], dli.linea(dict(b, cant=0))[1:]) if isinstance(b, dict) else re.match(r'(\d+)(.*)', b).groups()
        c[resto] += int(n)
    return [f'{n}{x}' for x, n in c.items()]


def leer_modelo(rutas, al, sep=None):
    """-> (losas y muros del modelo estructural o None, mampostería del modelo arquitectónico o None). Un modelo malo no detiene los planos."""
    todos = []
    for r in rutas:
        try:
            todos.append(ifc.Modelo.abrir(r))
        except Exception as e:
            TRAZAS.append(traceback.format_exc())
            al.append(('Modelo', '-', 'ALTA', 'Modelo', f'No se pudo leer un modelo IFC: {e}. No se usa.'))
    con_mamp = [M for M in todos if mamposteria.tiene(M)]
    arq = con_mamp[0] if con_mamp else None
    # el arquitectónico puede traer vigas y placas propias: solo hace de estructural si no hay otro
    ests = [M for M in todos if M not in con_mamp] or [M for M in con_mamp if M.ids('IFCBEAM')]
    if len(ests) > 1:                                    # un modelo sin nada llamado estructural o de concreto es de otra disciplina
        con = [M for M in ests if any(re.search('ESTRUC?TU|CONCRETO', tenores._norma(M[e][2] or '')) for e in M.ids('IFCSLAB', 'IFCWALL', 'IFCWALLSTANDARDCASE', 'IFCBEAM', 'IFCCOLUMN'))]
        if len(con) == 1:
            al.append(('Modelo', '-', 'BAJA', 'Modelo', f'{len(ests) - 1} modelo sin elementos estructurales identificados: no se usa para medir concreto ni placas.'))
            ests = con
    est = ests[0] if ests else None
    for varios, clase in ((con_mamp, 'con mampostería'), (ests, 'estructurales')):
        if len(varios) > 1:
            al.append(('Modelo', '-', 'ALTA', 'Modelo', f'Se marcaron varios modelos {clase} y solo se usó el primero; haz el despiece de un edificio a la vez.'))
    mod = mamp = None
    if est:
        try:
            losas, muros_ifc, fallas = ifc.medir(est)
            for f in fallas:
                al.append(('Modelo', f['nivel'], 'ALTA', 'Modelo', f'No se pudo medir "{f["tipo"]}" ({f["motivo"]}).'))
            if losas or muros_ifc:
                mod = dict(losas=losas, muros=muros_ifc, modelo=est)
            else:
                al.append(('Modelo', '-', 'ALTA', 'Modelo', 'El modelo IFC no tiene losas ni muros medibles. No se usa.'))
        except Exception as e:
            TRAZAS.append(traceback.format_exc())
            al.append(('Modelo', '-', 'ALTA', 'Modelo', f'No se pudo leer el modelo IFC: {e}. No se usa.'))
    if arq:
        try:
            tramos, elementos = mamposteria.analizar(arq, [M for M in todos if M is not arq], {**mamposteria.SEPARACION, **(sep or {})}, al)
            if elementos:
                mamp = dict(tramos=tramos, elementos=elementos, modelo=arq)
        except Exception as e:
            TRAZAS.append(traceback.format_exc())
            al.append(('Modelo', '-', 'ALTA', 'Mampostería', f'No se pudieron ubicar las dovelas: {e}.'))
    return mod, mamp


CAB = ['Plano', 'Elemento', 'Rótulo leído', 'Forma', 'Diámetro', 'Cantidad', 'Separación (m)', 'Medidas estribo o gancho (m)', 'Tramo recto medido (m)', 'No. ganchos',
       'Longitud por gancho (m)', 'Longitud de corte (m)', 'Veces que se repite', 'Peso (kg/m)', 'Peso total (kg)', 'Línea DL-NET']
OPUESTAS = 'Z (escuadras opuestas)'


def _numero(f, col, minimo=0.):
    v = f.get(col)
    try:
        v = float(str(v).replace(',', '.')) if isinstance(v, str) else float(v)
    except (TypeError, ValueError):
        raise ValueError(f'"{col}" no tiene un número (dice "{f.get(col)}")') from None
    if not minimo < v < 1e6:
        raise ValueError(f'"{col}" = {v:g} no es válido')
    return v


def _barra(f):
    """Fila de Memorias -> barras del despiece. Manda lo escrito en las columnas; "Línea DL-NET" solo se usa si no hay forma."""
    cant = _numero(f, 'Cantidad')
    if abs(cant - round(cant)) > 1e-6:
        raise ValueError(f'"Cantidad" = {cant:g} no es un número entero')
    forma, texto = str(f.get('Forma') or '').strip(), str(f.get('Línea DL-NET') or '').strip()
    clave = ('R', 2) if forma == OPUESTAS else next((k for k, v in FORMA.items() if v == forma or k[0] == 'S' and forma.startswith('Espiral')), None)
    if not clave:
        if not forma and re.match(r'\d+\s', texto):
            dli.interpretar(texto)
            return [re.sub(r'^\d+', str(round(cant)), texto)]
        raise ValueError(f'forma desconocida: "{forma}"')
    d = str(f.get('Diámetro') or '').strip()
    num = next((n for n, (t, _) in NUM.items() if t == d), None)
    if num == bordes.ALAMBRE:
        return []                                       # no se ha comprobado cómo lo escribe DL-NET
    if not num or clave[0] != 'M' and num not in dli.DIAM:
        raise ValueError(f'diámetro desconocido: "{d}"')
    b = dict(tipo=clave[0], cant=round(cant), num=num)
    if clave[0] == 'R':
        g = clave[1] or 0
        b.update(L=_numero(f, 'Longitud de corte (m)'), ganchos=g, sobra=g and g * _numero(f, 'Longitud por gancho (m)'), opuestos=forma == OPUESTAS)
        if b['sobra'] >= b['L']:
            raise ValueError('las escuadras miden más que la barra')
        largo = b['L']
    else:
        ms = [float(x.replace(',', '.')) for x in re.findall(r'\d*[.,]?\d+', str(f.get('Medidas estribo o gancho (m)') or ''))]
        if len(ms) != (1 if clave[0] in 'GS' else 2) or min(ms) <= 0:
            raise ValueError(f'medidas ilegibles: "{f.get("Medidas estribo o gancho (m)")}"')
        b.update(a=ms[0], b=ms[-1])
        if clave[0] == 'S':
            return [dict(b, cant=b['cant'] * p['cant'], corte=p['corte']) for p in dli.piezas_espiral(num, _numero(f, 'Longitud de corte (m)'))]
        if clave[0] == 'M':
            return [b]
        b['g'] = _numero(f, 'Longitud por gancho (m)')
        if clave[0] == 'G' and (m := re.search(r'F(\d+/\d+)\s*$', texto)):
            b['f'] = m[1]
        largo = {'E': 2 * sum(ms), 'G': ms[0], 'C': 3.1416 * ms[0] + ms[-1]}[clave[0]] + 2 * b['g']
        b['calculado'] = largo
    if largo >= dli.MAXIMO:
        raise ValueError(f'mide {largo:.2f} m y DL-NET solo acepta piezas de menos de {dli.MAXIMO} m')
    return [b]


def desde_excel(ruta, base, salida):
    """Arma el .dli con la hoja Memorias tal como quedó corregida. -> dict(elementos, lineas, errores, avisos)"""
    try:
        wb = load_workbook(ruta, data_only=True, read_only=True)
    except Exception as e:
        raise ValueError(f'no se pudo abrir el Excel ({e})') from None
    if 'Memorias' not in wb.sheetnames:
        raise ValueError('el Excel no tiene la hoja "Memorias" que genera este aplicativo')
    filas = wb['Memorias'].iter_rows(values_only=True)
    cab = [str(c or '').strip() for c in next(filas, ())]
    falta = [c for c in CAB if c not in cab and c not in ('Rótulo leído', 'Separación (m)', 'Tramo recto medido (m)', 'No. ganchos', 'Peso (kg/m)', 'Peso total (kg)', 'Línea DL-NET')]
    if falta:
        raise ValueError('a la hoja Memorias le faltan columnas: ' + ', '.join(falta))
    grupos, errores, avisos, sin_dli = {}, [], [], []
    for i, fila in enumerate(filas, 2):
        f = dict(zip(cab, fila))
        if all(f.get(c) in (None, '') for c in ('Elemento', 'Forma', 'Cantidad')):
            continue
        try:
            nombre = str(f.get('Elemento') or '').strip()
            if not nombre:
                raise ValueError('falta el nombre del elemento')
            veces = _numero(f, 'Veces que se repite')
            if abs(veces - round(veces)) > 1e-6:
                raise ValueError(f'"Veces que se repite" = {veces:g} no es un número entero')
            bs = _barra(f)
        except ValueError as e:
            errores.append(f'Fila {i}: {e}.')
            continue
        if not bs:
            sin_dli.append(i)
            continue
        c = f.get('Longitud de corte (m)')
        if isinstance(bs[0], dict) and 'calculado' in bs[0] and isinstance(c, (int, float)) and abs(c - bs[0]['calculado']) > .06:
            avisos.append(f'Fila {i}: la longitud de corte dice {c:.2f} m y las medidas dan {bs[0]["calculado"]:.2f} m. DL-NET usa las medidas.')
        grupos.setdefault((str(f.get('Plano') or '').strip(), nombre, round(veces)), []).extend(bs)
    if sin_dli:
        avisos.append(f'{len(sin_dli)} filas de grafil de 5,5 mm no van en el archivo DL-NET: digitarlas allá. Filas {", ".join(map(str, sin_dli[:12]))}{"…" * (len(sin_dli) > 12)}.')
    if errores:
        return dict(elementos=0, lineas=0, errores=errores, avisos=avisos)
    if not grupos:
        raise ValueError('la hoja Memorias no tiene filas')
    planos = defaultdict(set)
    for h, n, _ in grupos:
        planos[n].add(h)
    el, usados = [], Counter()
    for (h, n, veces), bs in grupos.items():
        n = (f'{h} {n}' if len(planos[n]) > 1 else n)[:30].strip()
        usados[n] += 1
        el.append((n if usados[n] == 1 else f'{n[:27]}-{usados[n]}', veces, lineas(bs)))
    dli.escribir(salida, dli.con_elementos(dli.leer(base), el))
    if dli.elementos(dli.leer(salida)) != el:
        raise ValueError('el .dli generado no se lee igual al Excel')
    return dict(elementos=len(el), lineas=sum(len(e[2]) for e in el), errores=[], avisos=avisos)


def generar(planos, salida, titulo, cartillas=(), dli_salida=None, modelos=(), separacion=None, ifc_salida=None, genericas=''):
    """Escribe el Excel y, si hay cartillas, el .dli sobre la primera y el contraste con todas. -> resumen para la pantalla."""
    abrir.cache_clear()
    dwg.abrir.cache_clear()
    TRAZAS.clear()
    al, cont = [], []
    gen = bordes.genericas(genericas)
    if modelos:
        AVISAR[0]('Midiendo el modelo…')
    mod, mamp = leer_modelo(modelos, al, separacion)
    vs, losas, estado, esps, dets, escs = leer(planos, al, bool(mod), gen)
    vs += escaleras.armar([x for x in escs if x['tipo'] == 'escaleras'], mod and mod['modelo'], al)
    cajon = tanques.armar([x for x in escs if x['tipo'] == 'tanques'], mod, al)
    vs += cajon
    for v in (v for v in vs if v.get('tipica')):
        pisos = {n for l in mod['losas'] for n in modelo._pisos(l['nivel'])} if mod else ()
        v['veces'] = max(1, len(pisos))
        al.append((v['hoja'], v['nombre'], 'REVISAR' if pisos else 'ALTA', 'Alcance', f'Planta tipo: se repite en los {len(pisos)} pisos que tiene el modelo.' if pisos else 'Es una planta tipo y no se sabe en cuántos pisos va: se cuantifica UNO. Marca el modelo IFC o escribe las veces.'))
    if dets and not mod:
        al.append((next(iter(dets.values()))['hoja'], 'Detalles genéricos', 'ALTA', 'Alcance', 'Hay detalles que valen para todos los bordes de placa o uniones de muros (unión placa-muro, muro-muro o muros con cubierta) y no se cuantifican: marca también el modelo IFC para medir los bordes.'))
    filas_borde = []
    AVISAR[0]('Cruzando los planos con el modelo…' if mod else 'Calculando pesos…')
    if mod:
        if any(e.get('prolonga') for e in esps):
            bordes.limites(mod)
        antes = len(al)
        mod['mallas'] = modelo.mallas(esps, mod['losas'], al)
        if cajon:                                       # sus placas llevan barras, no malla
            al[antes:] = [a for a in al[antes:] if 'sin malla asignada' not in a[4]]
        mod['cruce'] = modelo.muros(vs, mod['muros'], al)
        mod['vigas'] = modelo.vigas(vs, mod['modelo'], al)
        mod['columnas'] = dwgcol.contra_modelo(vs, mod['modelo'], al)
        losas += modelo.como_losas(mod['mallas'])
        nuevos, filas_borde = bordes.en_modelo(dets, vs, mod, al)
        vs += nuevos
    if mamp:
        vs += mamp['elementos']
        if ifc_salida:
            mamposteria.escribir_ifc(ifc_salida, mamp['tramos'], mamp['modelo'])
    base = None
    for c in cartillas:
        try:
            r = dli.leer(c)
            nombres = {re.sub(r'-\d+$', '', n) for n, _, _ in dli.elementos(r)}
        except Exception as e:
            al.append(('Cartilla', '-', 'ALTA', 'Cartilla', f'No se pudo leer un .dli elegido: {e}. No se usa.'))
            continue
        base = base or c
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
    ten = tenores.calcular([v for v in vs if v.get('lector')], losas, mod and mod['modelo'], mod, mamp, al)
    al = sorted(dict.fromkeys(al), key=lambda a: (ORDEN[a[2]], a[0], a[1]))
    if grafil := sum(b['num'] == bordes.ALAMBRE for v in vs for b in v['barras']):
        al.append(('-', 'Grafil 5.5 mm', 'MEDIA', 'Cartilla', f'{grafil} filas de grafil van en el Excel y no en el archivo DL-NET: hay que digitarlas allá.'))
    AVISAR[0]('Escribiendo el Excel…')
    excel(salida, titulo, vs, losas, al, cont, estado, mod, mamp, ten, filas_borde)

    hay = any(x['barras'] for x in vs + losas)
    conv = desde_excel(salida, base, dli_salida) if base and hay else None       # el .dli sale del mismo Excel que recibe la persona
    if conv and conv['errores']:
        al += [('Excel', '-', 'ALTA', 'Cartilla', e + ' No se generó el archivo DL-NET.') for e in conv['errores'][:20]]
    return dict(planos=estado, vigas=len(vs), losas=len(losas), dli=bool(conv and not conv['errores']), barras=hay,
                kilos=[[NUM[n][0], k] for n, k in sorted(kilos.items())],
                alertas=[list(a) for a in al], contraste=[sum(f[5] == f[6] for f in cont), len(cont)],
                modelo=mod and dict(losas=len(mod['losas']), area=sum(l['neta'] for l in mod['losas']), muros=len(mod['muros']), paneles=sum(f['paneles'] for f in mod['mallas'])),
                mamposteria=mamp and mamposteria.resumen(mamp['tramos']), tenores=ten)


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
    'Muros con alzado y secciones por rango de pisos: "PISO 8-PISO 10" son tres pisos (8, 9 y 10). El alzado da las filas de cada piso y la sección, las piezas de cada fila.',
    'Muros: "U + gancho" se cuantifica como una U del largo del muro y un gancho de cierre en cada fila; es una interpretación del rótulo, por confirmar con el diseñador.',
    'Mallas con modelo IFC: el plano da la malla y las capas; el modelo, el área neta de cada placa. Paneles = área x capas / área útil del panel, sin desperdicio adicional de corte. Peso nominal del alambre.',
    'Mallas sin modelo: área del rectángulo de la losa medida en el dibujo, paneles de 2,35 x 6,00 m con 11,6 m2 útiles. Es una estimación hasta tener la modulación.',
    'Espirales: piezas de 12 m con traslapo de 48 db y mínimo 0,30 m (NSR-10 C.7.10.4.5); en DL-NET van por vueltas y diámetro.',
    'Mampostería: el modelo da longitud, altura y vanos; las dovelas van a 10 cm de cada extremo y a no más de la separación escogida. En las esquinas se comparte una dovela.',
    'Mampostería: dovela 1#3 (luz libre - 5 cm), anclajes epóxicos 1#4 L=0,50 arriba y 1#3 L=0,30 abajo; viga intermedia 2#3 con 1#2 cada 0,15 m en muros de más de 2,60 m; antepechos con 1#4, pelo de arranque y viga cinta. Salen de un plano de no estructurales de referencia, no de un cálculo.',
    'Tenores: kg del despiece entre m3 de concreto del mismo tipo. El volumen se mide en el modelo; sin modelo se estima con la sección y el largo que cubren los estribos.',
    'Pilotes: barras de 12 m con el traslapo rotulado hasta cubrir lo que el plano pide armar; espiral según los pasos rotulados, con el desarrollo calculado.',
    'Cabezales: barras en U arriba y abajo de cada corte, con la L de la figura; un cabezal cuadrado con un solo corte lleva lo mismo en los dos sentidos.',
    'Vigas en DWG: los rótulos y las barras se leen del archivo y cada L se comprueba contra la barra dibujada. Los estribos usan la longitud del detalle de su sección o, si falta, una ESTIMADA con 4 cm de recubrimiento.',
    'Vigas en DWG: cada viga se cuenta una vez por piso. Si el archivo trae dos despieces distintos de la misma viga y piso, queda el que coincide con su dibujo y, después, el más pesado; siempre se avisa.',
    'Columnas y pilas en DWG: barras según sus rótulos y estribos según las cotas del alzado. Cada separación lleva un juego completo: el estribo y los ganchos del detalle de su sección. Si un rótulo de estribos no alcanza para su tramo y el dibujo sí, se cuenta lo dibujado y se avisa.',
    'Detalles genéricos: el plano da la barra y la separación de la unión placa-muro, muro-muro y muros con cubierta; el modelo da los metros. Placa-muro va donde la placa toca un solo lado del muro, una L hacia el muro de abajo y otra hacia el de arriba. Muro-muro va en los extremos sin flejes que llegan a otro muro, en toda la altura.',
    'Refuerzo adicional de losa en planta: cantidad y longitud del rótulo, o los trazos medidos en el dibujo cuando el rótulo solo da la separación. La planta tipo se multiplica por los pisos del modelo.',
    'Vigas de borde rotuladas en planta sin despiece (V-T): longitud MEDIDA en la planta y refuerzo ESTIMADO con el detalle genérico que escribe la persona; estribo con 4 cm de recubrimiento.',
    'Las barras se dan rectas: el pequeño quiebre del empalme de columnas no se figura.',
    'Escaleras: las barras y el refuerzo de reparto se leen en los cortes; el número de escuadras y quiebres no se interpreta. Cuántas hay y el ancho de cada tramo salen del modelo. Barras por tramo = (ancho menos recubrimiento) / separación + 1.',
    'Tanques y cajones: cada barra se mide en el corte donde se ve de lado y se reparte en el ancho que muestra el corte perpendicular: ancho / separación + 1, redondeado hacia arriba, con 5 cm de recubrimiento en los extremos de los muros. Mandan los ejes y el dibujo sobre la longitud escrita. Barras de máximo 12 m con el traslapo del plano.',
    'Tanques: las barras horizontales de los muros van de extremo a extremo con escuadra en las puntas (SUPUESTO); los chaflanes "VER DETALLE" se reparten en las aristas medidas en planta. No se descuentan barras en los vanos de la tapa.',
    'No se cuantifican dinteles ni detalles típicos.']


def _medida(*v):
    """Hasta milímetros, sin perder nada de lo que va a DL-NET."""
    return ' x '.join(f'{x:.3f}'[:-1] if f'{x:.3f}'.endswith('0') else f'{x:.3f}' for x in v)


def excel(salida, titulo, vs, losas, al, cont, estado, mod=None, mamp=None, ten=None, filas_borde=()):
    wb = Workbook()
    res = wb.active
    res.title = 'Resumen'
    filas = []
    for v in vs:
        for b in v['barras']:
            g = b.get('ganchos') if b['tipo'] == 'R' else None
            medida = _medida(b['a'], b['b']) if b.get('b') else _medida(b['a']) if 'a' in b else None
            filas.append([v['hoja'], v['id'], b['texto'], OPUESTAS if g == 2 and b['opuestos'] else FORMA[b['tipo'], g], NUM[b['num']][0], b['cant'],
                          b['sep'] and b['sep'] / 100, medida, b.get('recto'), g if b['tipo'] == 'R' else 0 if b['tipo'] == 'S' else 2,
                          b['sobra'] / g if g else b.get('g'), b.get('corte'), v['veces'], NUM[b['num']][1], None, dli.linea(b) if 'corte' in b and b['num'] in dli.DIAM else None])
    for l in losas:
        for b in l['barras']:
            malla = b['tipo'] == 'M'
            filas.append([l['hoja'], l['elemento'], b['texto'], FORMA['M', None] if malla else 'Recta', NUM[b['num']][0], b['cant'], b['sep'],
                          f'{b["a"]:.2f} x {b["b"]:.2f}' if malla else None, None, 0, None, b['corte'], l['veces'], NUM[b['num']][1], None, dli.linea(b)])
    ws, f0 = hoja(wb, 'Memorias', CAB,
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
    if filas_borde:
        w, f = hoja(wb, 'Bordes', ['Plano del detalle', 'Detalle', 'Nivel', 'Dónde se aplicó', 'Metros (medidos en el modelo)', 'Separación (m)', 'Barras', 'Diámetro', 'Longitud de cada barra (m)', 'Peso (kg)'],
                    [[x['hoja'], x['detalle'], x['nivel'], x['donde'], x['metros'], x['sep'], x['cant'], NUM[x['num']][0], x['L'], x['cant'] * x['L'] * NUM[x['num']][1]] for x in filas_borde], [11, 18, 24, 30, 16, 12, 10, 10, 14, 12],
                    'LEÍDO del plano: barra, longitud y separación. MEDIDO en el modelo: metros de borde; en uniones entre muros, metros de altura. Este peso ya está en Memorias.')
        for r in w.iter_rows(min_row=f):
            for c in (4, 5, 8, 9):
                r[c].number_format = '#,##0.00'
    if mod:
        hojas_modelo(wb, mod)
    if ten:
        hoja_tenores(wb, ten)
    if mamp:
        hojas_mamposteria(wb, mamp['tramos'])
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


def hoja_tenores(wb, ten):
    w, f0 = hoja(wb, 'Tenores', ['Elemento', 'Acero del despiece (kg)', 'Concreto (m3)', 'Tenor (kg/m3)', 'De dónde sale el concreto', 'Concreto estimado con el plano (m3)'],
                 [[f['nombre'], f['kg'], f['m3'], None, f['fuente'], f['estimado']] for f in ten['filas']], [40, 18, 14, 14, 52, 20],
                 'Dato base para presupuesto, con los tipos de QTO EST. Solo vale para un tipo si se marcaron todos los planos con su despiece. No incluye desperdicio; el concreto es el modelado, sin descontar cruces entre elementos.')
    ult = f0 + len(ten['filas']) - 1
    for r in range(f0, ult + 1):
        w.cell(r, 4, f'=IF(AND(N(B{r})>0,N(C{r})>0),B{r}/C{r},"falta")')
    # el total solo junta los tipos que tienen acero y concreto
    r = ult + 2
    if ten['filas']:
        w.cell(r, 1, 'Total de los tipos con tenor')
        for c in 'BC':
            w[f'{c}{r}'] = f'=SUMIFS({c}{f0}:{c}{ult},B{f0}:B{ult},">0",C{f0}:C{ult},">0")'
        w[f'D{r}'] = f'=IF(C{r}>0,B{r}/C{r},"falta")'
    if ten['soft']:
        w.cell(r + 1, 1, 'Elementos no estructurales (kg/m2 de placa aérea)')
        w.cell(r + 1, 2, ten['soft'])
        w.cell(r + 1, 3, ten['area'])
        w.cell(r + 1, 4, f'=IF(N(C{r + 1})>0,B{r + 1}/C{r + 1},"falta")')
        w.cell(r + 1, 5, 'Área neta de placas aéreas en m2, medida en el modelo estructural' if ten['area'] else 'Falta el área: marca el modelo IFC estructural')
    if ten['area'] and ten['filas']:
        w.cell(r + 2, 1, 'Acero estructural por m2 de placa aérea (kg/m2)')
        w.cell(r + 2, 2, f'=SUM(B{f0}:B{ult})')
        w.cell(r + 2, 3, ten['area'])
        w.cell(r + 2, 4, f'=B{r + 2}/C{r + 2}')
    for fila in w.iter_rows(min_row=f0):
        for c in fila[1:4] + fila[5:6]:
            c.number_format = '#,##0.0'
    w.auto_filter.ref = None


def hojas_mamposteria(wb, tramos):
    ts = sorted(tramos, key=lambda t: (t['z'], t['clase'] != 'mamposteria', t['forma'], -t['largo']))
    nombre = dict(muro='Muro completo', antepecho='Antepecho', dintel='Dintel', bordillo='Bordillo')
    w, f0 = hoja(wb, 'Mampostería', ['Nivel', 'Tipo en el modelo', 'Tramo', 'Longitud (m)', 'Altura (m)', 'Espesor (m)', 'Separación máxima (m)', 'Dovelas', 'Compartidas en esquina', 'Peso (kg)', 'Grafil 4 mm (m)', 'Estado'],
                 [[t['nivel'], t['tipo'], nombre[t['forma']], t['largo'], t['alto'], t['espesor'], t.get('sep'), len(t['dovelas']), t['compartidas'], t.get('kilos'), t.get('grafil'),
                   'POR CONFIRMAR: no está en las cantidades' if t['clase'] != 'mamposteria' else 'Cuantificado' if t.get('barras') else 'Sin refuerzo calculado'] for t in ts], [14, 32, 16, 11, 10, 10, 12, 10, 12, 10, 12, 40],
                 'MEDIDO en el modelo: longitud, altura y espesor, sin vanos y cortado en las columnas. PROPUESTO: dovelas y peso. El grafil de 4 mm se informa aquí y no está en Memorias ni en el archivo DL-NET.')
    for r in range(f0, w.max_row + 1):
        for c in (4, 5, 6, 7, 10, 11):
            w.cell(r, c).number_format = '#,##0.00'
    hoja(wb, 'Dovelas', ['Nivel', 'Tramo', 'Tipo en el modelo', 'Altura del muro (m)', 'X en el modelo (m)', 'Y en el modelo (m)', 'Barra'],
         [[t['nivel'], nombre[t['forma']], t['tipo'], round(t['alto'], 2), round(x, 3), round(y, 3), '1#3' if t['forma'] == 'muro' else '1#4'] for t in ts if t['clase'] == 'mamposteria' for x, y in t['dovelas']], [14, 16, 32, 14, 18, 18, 8])


def hojas_modelo(wb, mod):
    if mod['mallas']:
        w, f0 = hoja(wb, 'Mallas', ['Plano', 'Nivel en el modelo', 'Malla', 'Capas (del plano)', 'Área neta de la placa (m2, medida en el modelo)', 'Traslapo (m)', 'Área útil por panel (m2)', 'Paneles', 'Peso por panel (kg)', 'Peso (kg)', 'kg/m2 de placa', 'Prolongación en límites (m2)', 'Espesor de la placa (m)'],
                     [[f['hoja'], f['nivel'], NUM[f['num']][0], f['capas'], f['neta'], f['traslapo'], None, None, NUM[f['num']][1], None, None, f['extra'], f['espesor']] for f in mod['mallas']], [9, 26, 12, 10, 20, 11, 12, 10, 12, 12, 12, 14, 12],
                     f'MEDIDO: el área. ESTIMADO: los paneles, repartiendo el área entre el panel de {losas_base.PANEL[0]:.2f} x {losas_base.PANEL[1]:.2f} m menos el traslapo en los dos sentidos; no reemplaza el plano de modulación.')
        for r in range(f0, w.max_row + 1):
            w.cell(r, 7, f'=({losas_base.PANEL[0]}-F{r})*({losas_base.PANEL[1]}-F{r})')
            w.cell(r, 8, f'=ROUNDUP(ROUND((E{r}*D{r}+L{r})/G{r},6),0)')
            w.cell(r, 10, f'=H{r}*I{r}')
            w.cell(r, 11, f'=J{r}/E{r}')
            for c in (5, 6, 7, 9, 10, 11, 12, 13):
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
    if mod['columnas']:
        ws, f = hoja(wb, 'Columnas plano-modelo', ['Sección (m)', 'Columnas', 'Altura total en despiece (m)', 'Altura total en modelo (m)', 'Estado'],
                     [['{:.2f} x {:.2f}'.format(*c['seccion']), c['son'], c['plano'], c['modelo'], 'REVISAR' if c['otra'] else 'Igual'] for c in mod['columnas']], [14, 12, 16, 16, 12],
                     'Despiece: del primer al último nivel acotado (N.P.A). Modelo: volumen / sección. Se marca lo que difiere más de 1 m y del 5 %.')
        for r in range(f, ws.max_row + 1):
            ws.cell(r, 3).number_format = ws.cell(r, 4).number_format = '#,##0.00'
    if mod['vigas']:
        w, f0 = hoja(wb, 'Vigas plano-modelo', ['Piso', 'Sección (m)', 'Vigas en despiece', 'Longitud en despiece (m)', 'Longitud en modelo (m)', 'Diferencia (m)', 'Estado'],
                     [[dwg.nombra([f['piso']]), '{:.2f} x {:.2f}'.format(*f['seccion']), f['vigas'], f['plano'], f['modelo'], None, 'REVISAR' if f['otra'] else 'Igual'] for f in mod['vigas']], [16, 14, 12, 14, 14, 13, 12],
                     'Longitud entre apoyos. Despiece: lo que cubren los estribos rotulados. Modelo: volumen / sección. Se marca lo que difiere más de 1 m y del 10 %.')
        for r in range(f0, w.max_row + 1):
            w.cell(r, 6, f'=D{r}-E{r}')
            for c in (4, 5, 6):
                w.cell(r, c).number_format = '#,##0.00'
    if mod['cruce']:
        w, f0 = hoja(wb, 'Muros plano-modelo', ['Piso', 'Muro', 'Cantidad en plano', 'Cantidad en modelo', 'Longitud en plano (m)', 'Espesor en plano (m)', 'Espesor en modelo (m)', 'Área neta en modelo (m2, una cara)', 'Altura libre en modelo (m)', 'Filas horizontales del plano', 'Separación (m)', 'Filas que caben en esa altura', 'Estado'],
                     [[f['piso'] if 0 < f['piso'] < 99 else modelo.nombre_piso(f['piso']), f['muro'], f['veces'], f['modelo'], f['largo'], f['espesor'], f['espesor_modelo'], f['neta'], f['alto'], *(f['filas'] or (None, None)), f['alto'] and f['filas'] and round(f['alto'] / f['filas'][1], 1),
                       'REVISAR CANTIDAD' if f['modelo'] < f['veces'] else 'REVISAR ESPESOR' if f['otro'] else 'Igual'] for f in mod['cruce']], [12, 12, 11, 11, 13, 13, 13, 16, 12, 13, 12, 13, 20],
                     'Se emparejan por longitud: el modelo puede medir hasta dos espesores menos, porque recorta el muro en los cruces.')
        for r in range(f0, w.max_row + 1):
            for c in (8, 9, 11):
                w.cell(r, c).number_format = '#,##0.00'


def diagnostico(planos, modelos=(), separacion=None):
    """Todo lo que hace falta para saber por que un plano no se lee, sin tener el PDF. No sale del navegador."""
    abrir.cache_clear()
    dwg.abrir.cache_clear()
    TRAZAS.clear()
    al, sal = [], []
    for p in planos:
        d = dict(nombre=p['nombre'], veces=p['veces'])
        sal.append(d)
        try:
            if es_dwg(p):
                if p.get('error'):
                    raise ValueError(p['error'])
                with open(p['ruta'], encoding='utf-8') as f:
                    d['dibujo'] = json.load(f)
                d['dibujo'].update(total_lineas=len(d['dibujo']['lineas']), lineas=d['dibujo']['lineas'][:150000])
                T = dwg.abrir(p['ruta'])['textos']
                d.update(vigas=dwg.es_vigas(p['ruta']), columnas_pilas=[[e for _, e, _ in g] for g in dwgcol.titulos(T)], notaciones=Counter(b['variante'] for t in T if (b := notacion(t['texto']))).most_common())
                continue
            with open(p['ruta'], 'rb') as f:
                b = f.read()
            d.update(bytes=len(b), cabecera=b[:8].decode('latin1'), cifrado=b'/Encrypt' in b, paginas=[])
            for _, pag, T in abrir(p['ruta']):
                lineas_pag = [[round(l[k], 1) for k in ('x0', 'top', 'x1', 'bottom')] for l in pag.lines]
                pruebas = {}
                for n, f in (('muros', muros.es_muros), ('pantallas', pantallas.es_pantallas), ('cajas', cajas.es_cajas), ('zapatas', cajas.es_zapatas), ('columnas', columnas.es_columnas),
                             ('pilotes', pilotes.es_pilotes), ('cabezales', pilotes.es_cabezales), ('pilas', cimentacion.es_pilas), ('cimentacion', cimentacion.es_planta_vf), ('malla', losas_base.capas),
                             ('localizacion', columnas.localizadas), ('zapatas_planta', cajas.zapatas_en_planta), ('columnas_planta', cajas.columnas_en_planta), ('vigas_planta', cajas.vigas_en_planta)):
                    try:
                        pruebas[n] = str(f(T))[:300]
                    except Exception:
                        pruebas[n] = traceback.format_exc()
                d['paginas'].append(dict(
                    ancho=pag.width, alto=pag.height, giro=pag.rotation, curvas=len(pag.curves), rectangulos=len(pag.rects),
                    fuentes=Counter(c['fontname'] for c in pag.chars).most_common(10), grosores=Counter(round(l['linewidth'], 2) for l in pag.lines).most_common(12),
                    reconocedores=pruebas, leidos=sum(bool(interpretar(t)) for t in T), sin_leer=sorted({t['texto'] for t in T if interpretar(t) is None}),
                    notaciones=Counter(b['variante'] for t in T if (b := notacion(t['texto']))).most_common(),
                    textos=[[t['texto'], round(t['x'], 1), round(t['y'], 1), round(t['tam'], 1), int(t['h'])] for t in T],
                    total_lineas=len(lineas_pag), lineas=[l for l in lineas_pag if l[2] - l[0] > 5 or l[3] - l[1] > 5][:8000]))
        except Exception:
            d['error'] = traceback.format_exc()
    ms, con = [], False
    for r in modelos:
        mod, mamp = leer_modelo([r], al, separacion)
        con |= bool(mod)
        ms.append(mamp and dict(mamposteria=[[t[k] if isinstance(t[k], str) else round(t[k], 3) for k in ('nivel', 'tipo', 'clase', 'forma', 'largo', 'alto', 'espesor')] for t in mamp['tramos']]) or mod and dict(losas=mod['losas'], muros=[[m['nivel'], m['tipo'], *(round(m[k], 3) for k in ('espesor', 'largo', 'alto', 'neta'))] for m in mod['muros']]))
    vs, losas, estado, _, dets, escs = leer(planos, al, con)
    return dict(detalles_genericos=dets, escaleras=escs, planos=sal, modelos=ms, lectura=estado, alertas=al, trazas=TRAZAS,
                elementos=[dict(hoja=v['hoja'], nombre=v['nombre'], veces=v['veces'], barras=[lineas([b])[0] if 'corte' in b and b['num'] != bordes.ALAMBRE else b['texto'] for b in v['barras']]) for v in vs])
