// Lee los DWG, arma el IFC y lo contrasta, todo dentro del navegador: los planos y el modelo no salen a ningún servidor.
import pc from "./polygon-clipping.js";
import { aplanar } from "./dwg.js";
import { recortar, leerPlanta, buscarPlantas, pisosDe, nivelesDe, cotaDeTitulo, pilasEnDetalles, contradicciones } from "./planta.js";
import { armarEdificio, contrastar, nudoDe } from "./armar.js";
import { escribirIfc } from "./ifc.js";

// LibreDWG (GPL-3.0) y web-ifc (MPL-2.0) se descargan solo cuando hacen falta.
const LIBREDWG = "https://cdn.jsdelivr.net/npm/@mlightcad/libredwg-web@0.10.2/", WEBIFC = "https://cdn.jsdelivr.net/npm/web-ifc@0.0.81/";
const aviso = texto => postMessage({ aviso: texto });

let cad, ifcApi, dibujos = [], detalle = {}, modelo = null;
async function abrirDwg(bytes) {
  if (!/^AC10\d\d/.test(String.fromCharCode(...bytes.subarray(0, 6)))) throw new Error("está dañado o no es un DWG");
  const { LibreDwg, Dwg_File_Type } = await import(LIBREDWG + "dist/libredwg-web.js");
  const lib = await (cad ??= LibreDwg.create(LIBREDWG + "wasm")), dwg = lib.dwg_read_data(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), Dwg_File_Type.DWG);
  if (!dwg) throw new Error("está dañado o es de una versión de AutoCAD sin soporte");
  try { return aplanar(lib.convert(dwg)); } finally { lib.dwg_free(dwg); }
}

async function abrirIfc(bytes) {
  if (!ifcApi) { const W = await import(WEBIFC + "web-ifc-api.js"); const api = new W.IfcAPI(); api.SetWasmPath(WEBIFC, true); await api.Init(undefined, true); ifcApi = { W, api }; }
  const { W, api } = ifcApi, id = api.OpenModel(bytes, { COORDINATE_TO_ORIGIN: false, CIRCLE_SEGMENTS: 48 });
  if (id < 0) throw new Error("no se pudo abrir como IFC");
  try {
    const pisoDe = new Map(), pisos = [], el = [], cada = (t, f) => { const v = api.GetLineIDsWithType(id, t); for (let i = 0; i < v.size(); i++) f(api.GetLine(id, v.get(i)), v.get(i)); };
    cada(W.IFCRELCONTAINEDINSPATIALSTRUCTURE, r => r.RelatedElements.forEach(e => pisoDe.set(e.value, r.RelatingStructure.value)));
    // la cota del piso viene en la unidad del archivo; la geometría siempre en metros
    let k = 1; cada(W.IFCSIUNIT, u => { if (u.UnitType?.value === "LENGTHUNIT") k = { MILLI: .001, CENTI: .01, DECI: .1 }[u.Prefix?.value] || 1; });
    cada(W.IFCBUILDINGSTOREY, (s, n) => pisos.push({ id: n, nombre: s.Name?.value || "", cota: (s.Elevation?.value ?? 0) * k }));
    api.StreamAllMeshes(id, flat => {
      const t = [];
      for (let g = 0; g < flat.geometries.size(); g++) {
        const p = flat.geometries.get(g), f = p.flatTransformation, geo = api.GetGeometry(id, p.geometryExpressID), v = api.GetVertexArray(geo.GetVertexData(), geo.GetVertexDataSize()), ix = api.GetIndexArray(geo.GetIndexData(), geo.GetIndexDataSize());
        for (const i of ix) { const x = v[i * 6], y = v[i * 6 + 1], z = v[i * 6 + 2]; t.push(f[0] * x + f[4] * y + f[8] * z + f[12], -(f[2] * x + f[6] * y + f[10] * z + f[14]), f[1] * x + f[5] * y + f[9] * z + f[13]); }   // web-ifc entrega Y hacia arriba
        geo.delete?.();
      }
      if (t.length) el.push({ clase: api.GetNameFromTypeCode(api.GetLineType(id, flat.expressID)).toUpperCase(), nombre: api.GetLine(id, flat.expressID).Name?.value || "", piso: pisoDe.get(flat.expressID), t });
    });
    return { pisos: pisos.sort((a, b) => a.cota - b.cota), el };
  } finally { api.CloseModel(id); }
}
const cajaDe = t => { const k = [Infinity, Infinity, -Infinity, -Infinity]; for (let i = 0; i < t.length; i += 3) { k[0] = Math.min(k[0], t[i]); k[1] = Math.min(k[1], t[i + 1]); k[2] = Math.max(k[2], t[i]); k[3] = Math.max(k[3], t[i + 1]); } return k; };
const sinTilde = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase();

// Un nivel del plano y un piso del modelo son el mismo si se llaman igual («NIVEL 5», «PISO 5»).
const mismoPiso = (nivel, piso) => { const [a, b] = [nivel, piso].map(s => pisosDe(sinTilde(s))[0]); return !!a && a === b; };

const resumen = r => ({ columnas: r.columnas.length, vigas: r.vigas.length, losas: r.losas.filter(l => !l.macizo).length, macizos: r.losas.filter(l => l.macizo).length, dados: r.dados.length, pilas: r.pilas.length, ejes: r.ejes.map(e => e.nombre).join(" "), capas: r.capas, alertas: r.alertas.length, giro: r.giro, escala: r.escala, titulo: r.titulo });
async function leer({ planos, ifc }) {
  dibujos = []; detalle = {}; modelo = null; let niveles = []; const fallas = [];
  for (const p of planos) {
    aviso(`Abriendo ${p.nombre}…`);
    let d; try { d = await abrirDwg(p.bytes); } catch (e) { fallas.push(`${p.nombre}: ${e.message}`); continue; }
    if (!d.lineas.length) { fallas.push(`${p.nombre}: no tiene trazos en el espacio modelo.`); continue; }
    const varias = buscarPlantas(d), n = nivelesDe(d); if (n.length > niveles.length) niveles = n;
    for (const [k, v] of Object.entries(pilasEnDetalles(d))) detalle[k] ??= v;
    for (const q of varias.length > 1 ? varias : [{ titulo: "", pisos: [], ventana: null }]) dibujos.push({ archivo: p.nombre, ...q, d: q.ventana ? recortar(d, q.ventana) : d });
  }
  if (ifc) { aviso(`Abriendo el modelo ${ifc.nombre}…`); try { modelo = await abrirIfc(ifc.bytes); } catch (e) { fallas.push(`${ifc.nombre}: ${e.message}`); } }
  const filas = [], cotas = [...niveles, ...(modelo?.pisos || []).filter(p => !niveles.some(n => mismoPiso(n.nombre, p.nombre) || Math.abs(n.cota - p.cota) < .12))];
  // En un plano con todo el edificio, de la última planta no sube ninguna columna.
  const ultimo = (q, n) => q.ventana && !dibujos.some(o => o.archivo === q.archivo && o.pisos.some(p => (cotas.find(c => c.nombre === p || mismoPiso(c.nombre, p))?.cota ?? -Infinity) > n.cota + .5));
  dibujos.forEach((q, i) => {
    aviso(`Leyendo ${q.titulo || q.archivo}…`);
    try { q.r = leerPlanta(q.d, pc); } catch (e) { fallas.push(`${q.titulo || q.archivo}: ${e.message}`); return; }
    if (!q.pisos.length) q.pisos = pisosDe(sinTilde(q.archivo.replace(/\.dwg$/i, "").replace(/([a-z])(\d|[A-Z])/g, "$1 $2").replace(/_/g, " "))); if (!q.pisos.length) q.pisos = pisosDe(sinTilde(q.r.titulo)).slice(0, 1);
    if (!q.pisos.length) q.pisos = [q.archivo.replace(/\.dwg$/i, "")];
    for (const piso of q.pisos) {
      const n = cotas.find(c => c.nombre === piso) || cotas.find(c => mismoPiso(c.nombre, piso)), titulo = cotaDeTitulo(q.titulo), arriba = n && cotas.filter(c => c.cota > n.cota + .5).sort((a, b) => a.cota - b.cota)[0];
      filas.push({ i, archivo: q.archivo, titulo: q.titulo, nivel: piso, cota: n?.cota ?? titulo, alto: n ? arriba && !ultimo(q, n) ? Math.round((arriba.cota - n.cota) * 1000) / 1000 : 0 : null, usar: q.r.vigas.length + q.r.dados.length > 0 && !/TANQUE|ESCALERA|DETALLE/i.test(q.titulo), resumen: resumen(q.r),
        choque: n && titulo !== null && Math.abs(titulo - n.cota) > .05 ? `El título de «${q.titulo}» dice ${titulo.toFixed(2)} m y los alzados de columnas dan ${n.cota.toFixed(2)} m para ${piso}. Se usó la de los alzados.` : "" });
    }
  });
  const largos = Object.values(detalle).map(d => d.cuadro?.largo).filter(v => v > 3 && v < 60);
  return { filas: filas.sort((a, b) => (a.cota ?? 1e9) - (b.cota ?? 1e9)), fallas, niveles, largoPila: largos.length ? Math.max(...largos) : null, modelo: modelo && { pisos: modelo.pisos, elementos: modelo.el.length } };
}

// Elementos del modelo de referencia que corresponden a un nivel; la fundación junta todos los pisos que quedan debajo.
const delNivel = (cota, fund) => { const s = new Set(modelo.pisos.filter(p => Math.abs(p.cota - cota) < .12 || fund && p.cota < cota).map(p => p.id)); return modelo.el.filter(e => s.has(e.piso)); };
async function crear({ filas, op, capas, proyecto, archivo, version }) {
  const alertas = filas.filter(f => f.choque).map(f => ({ nivel: "ALTA", piso: f.nivel, texto: f.choque })), niveles = [];
  if (capas) for (const i of new Set(filas.map(f => f.i))) dibujos[i].r = leerPlanta(dibujos[i].d, pc, capas);
  for (const f of filas) {
    const r = { archivo: f.titulo ? `${f.archivo}: ${f.titulo}` : f.archivo, ...dibujos[f.i].r }, n = niveles.find(n => Math.abs(n.cota - f.cota) < .01);
    if (n) { n.plantas.push(r); n.alto = Math.max(n.alto, f.alto); } else niveles.push({ nombre: f.nivel, cota: f.cota, alto: f.alto, plantas: [r] });
  }
  niveles.sort((a, b) => a.cota - b.cota);
  for (const [i, n] of niveles.entries()) if (niveles.slice(0, i).some(m => m.nombre === n.nombre)) throw new Error(`Hay dos cotas distintas para ${n.nombre}. Corrige el nombre o la cota.`);
  aviso("Armando el modelo…");
  const fund = n => n.plantas.some(p => p.dados.length + p.pilas.length), columnasRef = cota => modelo ? delNivel(cota, cota <= niveles[0].cota && fund(niveles[0])).filter(e => /COLUMN/.test(e.clase)).map(e => { const k = cajaDe(e.t); return [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2]; }) : [];
  const E = armarEdificio(niveles, op, pc, columnasRef);
  if (!E.elementos.length) throw new Error("No se reconoció ningún elemento en las plantas marcadas. Descarga el diagnóstico para revisar la lectura.");
  alertas.push(...E.alertas);
  E.us.forEach((u, i) => { if (u.pilas.length) alertas.push(...contradicciones(u.pilas, E.ejes, detalle, nudoDe).map(({ nivel, texto }) => ({ nivel, texto, piso: niveles[i].nombre }))); });
  const texto = escribirIfc({ proyecto, archivo, version, pisos: niveles, ejes: E.ejes, elementos: E.elementos }), bytes = new TextEncoder().encode(texto);

  // Comprobación propia: se vuelve a abrir el archivo y se compara lo que otro programa vería.
  aviso("Comprobando el IFC…");
  let prueba; try { const m = await abrirIfc(bytes.slice()); prueba = { elementos: m.el.length, esperados: E.elementos.length }; } catch (e) { prueba = { error: e.message }; }
  if (prueba.error || prueba.elementos !== prueba.esperados) alertas.push({ nivel: "ALTA", piso: "", texto: prueba.error ? `No se pudo comprobar el IFC: ${prueba.error}` : `Al reabrir el IFC salen ${prueba.elementos} de ${prueba.esperados} elementos.` });

  const pisos = niveles.map((n, i) => {
    if (modelo) aviso(`Contrastando ${n.nombre} con el modelo…`);
    const suyos = E.elementos.filter(e => e.piso === n.nombre), ref = modelo && delNivel(n.cota, i === 0 && fund(n));
    let contraste = null; if (ref?.length) contraste = contrastar(suyos, ref, E.ejes, pc); else if (modelo) alertas.push({ nivel: "MEDIA", piso: n.nombre, texto: `El modelo no tiene elementos en la cota ${n.cota.toFixed(2)} m: este nivel no se contrastó.` });
    const muros = ref ? ref.filter(e => /WALL/.test(e.clase)).length : 0; if (muros) alertas.push({ nivel: "MEDIA", piso: n.nombre, texto: `El modelo tiene ${muros} muros en este nivel. Los muros todavía no se leen del plano: no están en el IFC ni en el contraste.` });
    return { nombre: n.nombre, cota: n.cota, alto: n.alto, ubicado: E.us[i].ubicado, contraste, ejes: E.ejes, dibujo: suyos.map(e => ({ nombre: e.nombre, color: e.color, vol: e.vol, p: e.malla ? [[e.malla.v.slice(0, e.malla.f[0].length).map(q => q.slice(0, 2))]] : e.solidos.map(s => s.p) })) };
  });
  return { ifc: bytes, prueba, alertas, pisos, elementos: E.elementos.length };
}
// Lo que hace falta para repetir la lectura fuera del navegador: textos y trazos de las plantas marcadas.
const redondo = v => typeof v === "number" ? Math.round(v * 1e4) / 1e4 : v;
const diagnostico = ({ indices }) => ({ detalle, modelo: modelo && { pisos: modelo.pisos, clases: modelo.el.reduce((s, e) => (s[e.clase] = (s[e.clase] || 0) + 1, s), {}) },
  plantas: dibujos.map((q, i) => ({ archivo: q.archivo, titulo: q.titulo, pisos: q.pisos, ventana: q.ventana, resumen: q.r && resumen(q.r), alertas: q.r?.alertas, sinLeer: q.d.sinLeer, dibujo: indices.includes(i) ? { textos: q.d.textos.map(t => t.map(redondo)), lineas: q.d.lineas.map(t => t.map(redondo)), arcos: q.d.arcos.map(t => t.map(redondo)), circulos: q.d.circulos.map(t => t.map(redondo)), unidad: q.d.unidad } : undefined })) });

onmessage = async ({ data }) => {
  try { postMessage({ ok: await { leer, crear, diagnostico }[data.tarea](data) }); }
  catch (e) { postMessage({ error: e.message || String(e), traza: String(e.stack || "").replace(/https?:\S+?(?=[:)\s]|$)/g, u => u.split("?")[0]) }); }
};
