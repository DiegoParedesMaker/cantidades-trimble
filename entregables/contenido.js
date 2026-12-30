// Abre cada archivo dentro del navegador y saca lo que dice: textos con su tamaño y página, y objetos si es un modelo.
const CDN = "https://cdn.jsdelivr.net/npm/";
const LIBREDWG = CDN + "@mlightcad/libredwg-web@0.10.2/", PDFJS = CDN + "pdfjs-dist@6.5.438/build/", FFLATE = CDN + "fflate@0.8.4/esm/browser.js";      // LibreDWG es GPL-3.0
const TESSERACT = CDN + "tesseract.js@7.0.0/dist/", NUCLEO = CDN + "tesseract.js-core@7.0.0", IDIOMA = CDN + "@tesseract.js-data/spa@1.0.0/4.0.0_best_int";      // Apache-2.0
const MAX_VISTAS = 12, TIEMPO_VISTAS = 70000;                       // páginas escaneadas que se leen por archivo, y hasta cuándo
const MAX_PAGINAS = 250, MAX_TEXTOS = 2500;

const limpio = t => String(t || "").replace(/\s+/g, " ").trim();
// Junta textos iguales de una misma página: importa qué dice y de qué tamaño, no cuántas veces.
class Bolsa {
  m = new Map(); total = 0;
  pon(texto, alto = 0, pagina = 1) {
    const t = limpio(texto).slice(0, 220);
    if (!/\p{L}{2}/u.test(t)) return;
    this.total++;
    const k = pagina + "|" + t, v = this.m.get(k);
    if (v) { v[1] = Math.max(v[1], alto); v[3]++; } else this.m.set(k, [t, alto, pagina, 1]);
  }
  de(p) { return [...this.m.values()].filter(v => v[2] === p).map(v => v[0]); }
  // Si hay demasiados, se quedan los más grandes, que son los títulos, y luego los primeros.
  lista() {
    let v = [...this.m.values()];
    if (v.length > MAX_TEXTOS) { const corte = v.map(x => x[1]).sort((a, b) => b - a)[MAX_TEXTOS / 2]; v = [...v.filter(x => x[1] > corte), ...v.filter(x => x[1] <= corte)].slice(0, MAX_TEXTOS); }
    return v.map(([t, h, p, n]) => [t, +h.toFixed(3), p, n]);
  }
}

// Rótulo: qué valor acompaña a "CONTIENE", "PLANO N°", "VERSIÓN" y "FECHA". Cada texto trae posición, alto y giro.
const CAMPOS = { contiene: /^(?:CONTIENE|CONTENIDO(?: DEL PLANO)?|(?:NOMBRE|T[IÍ]TULO)(?: DEL PLANO)?) ?:?$/i, plano: /^(?:(?:N[UÚ]MERO DE )?PLANO(?: ?N[°ºO]?\.?)?|PLANCHA(?: N[°ºO]?\.?)?|HOJA(?: N[UÚ]MERO)?) ?:?$/i, version: /^(?:VERSI[OÓ]N|REV(?:ISI[OÓ]N)?\.?) ?:?$/i, fecha: /^FECHA ?:?$/i };
const ETIQUETA = /:$|^(?:CONTIENE|CONTENIDO|PLANO( N.{0,2})?|PLANCHA|HOJA|VERSI[OÓ]N|REV\.?|FECHA|ESCALA|ARCHIVO|DIBUJ[OÓ]|DISE[NÑ][OÓ]|REVIS[OÓ]|APROB[OÓ]|PROYECTO|PROPIETARIO|UBICACI.N|DIRECCI[OÓ]N|DESCRIPCI.N|MODIFICACIONES|ACTUALIZACIONES|LAYERS.*|VIEW.*|VoBo.*|N[°º]\.?|OBSERVACIONES|CONVENCIONES|NOTAS.*|ETAPA|FASE|DE|FIRMA|MATR[IÍ]CULA|LOCALIZACI[OÓ]N)$/i;
function rotulos(v) {
  const salida = new Map();
  const cerca = (e, o) => { const dx = o.x - e.x, dy = o.y - e.y, c = Math.cos(e.g), s = Math.sin(e.g); return [dx * c + dy * s, dx * s - dy * c]; };      // cuánto a la derecha y cuánto abajo, según se lee
  const guia = v.filter(o => CAMPOS.contiene.test(o.t)).slice(0, 150);
  for (const e of guia) {
    const par = v.filter(o => o !== e && o.p === e.p && Math.abs(Math.sin(o.g - e.g)) < 0.1 && Math.abs(o.x - e.x) + Math.abs(o.y - e.y) < 260 * e.h);
    const valor = (et, ok, lejos = 1) => {
      const c = par.filter(o => o !== et && !ETIQUETA.test(o.t) && ok(o)).map(o => [o, ...cerca(et, o)]).filter(([o, r, d]) => o.h >= et.h * 0.6 && r > -4 * et.h && r < 40 * et.h && d > -0.9 * Math.max(et.h, o.h) && d < 9 * lejos * et.h && (d > 0.5 * et.h || r > et.h));
      return c.sort((a, b) => Math.abs(a[2]) + 0.15 * Math.abs(a[1]) - Math.abs(b[2]) - 0.15 * Math.abs(b[1]))[0]?.[0];
    };
    const lineas = [];
    for (let o = valor(e, o => /\p{L}{2}/u.test(o.t)); o && lineas.length < 6;) {   // y los renglones que le siguen, del mismo tamaño
      lineas.push(o);
      o = par.filter(q => !lineas.includes(q) && !ETIQUETA.test(q.t) && /\p{L}{2}/u.test(q.t) && Math.abs(q.h - o.h) < 0.15 * o.h).map(q => [q, ...cerca(o, q)]).filter(([, r, d]) => d > 0.4 * o.h && d < 2.6 * o.h && Math.abs(r) < 25 * o.h).sort((a, b) => a[2] - b[2])[0]?.[0];
    }
    if (!lineas.length) continue;
    const campo = k => { const et = par.filter(o => CAMPOS[k].test(o.t)).sort((a, b) => Math.hypot(a.x - e.x, a.y - e.y) - Math.hypot(b.x - e.x, b.y - e.y))[0]; return et && valor(et, o => k === "fecha" ? /\d/.test(o.t) : /\d/.test(o.t) && o.t.length < 40)?.t; };
    const f = { contiene: lineas.map(o => limpio(o.t).slice(0, 120)), plano: campo("plano"), version: campo("version"), fecha: campo("fecha") };
    salida.set(f.contiene.join("|") + f.plano, f);
  }
  return [...salida.values()].slice(0, 80);
}

// Texto dentro de imágenes (OCR en español). Corre en el navegador: la imagen no sale a ningún servidor.
let ocr;
const lienzo = (w, h) => { const c = new OffscreenCanvas(Math.max(1, Math.round(w)), Math.max(1, Math.round(h))), x = c.getContext("2d", { willReadFrequently: true }); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); return [c, x]; };
async function renglones(imagen) {
  ocr ??= import(TESSERACT + "tesseract.esm.min.js").then(m => m.default.createWorker("spa", 1, { workerPath: TESSERACT + "worker.min.js", corePath: NUCLEO, langPath: IDIOMA, errorHandler: () => {} }));
  const lee = async img => {
    const { data } = await (await ocr).recognize(img, {}, { blocks: true, text: false });
    const v = (data.blocks || []).flatMap(b => b.paragraphs.flatMap(p => p.lines)).map(l => ({ ...l, buenas: l.words.filter(w => w.confidence > 60 && /[\p{L}\d]{2}/u.test(w.text)) }));
    // se guarda el renglón si casi todo se leyó bien; una foto sin letras da palabras sueltas de poca confianza
    return v.filter(l => l.buenas.some(w => /\p{L}{3}/u.test(w.text)) && l.buenas.length >= l.words.length * 0.6).map(l => ({ t: limpio(l.text), h: (l.bbox.y1 - l.bbox.y0) / img.height * 800, n: l.buenas.length }));
  };
  const peso = v => v.reduce((s, l) => s + l.n, 0);
  let mejor = await lee(imagen);
  if (peso(mejor) < 15) for (const g of [1, 3]) {                   // casi nada: puede estar escaneada de lado
    const [c, x] = lienzo(imagen.height, imagen.width);
    x.translate(c.width / 2, c.height / 2); x.rotate(g * Math.PI / 2); x.drawImage(imagen, -imagen.width / 2, -imagen.height / 2);
    const v = await lee(c);
    if (peso(v) > peso(mejor) * 2 && peso(v) > 14) { mejor = v; break; }
  }
  return mejor;
}
async function imagen(bytes) {
  const m = await createImageBitmap(new Blob([bytes])).catch(() => { throw new Error("el navegador no abre esta imagen"); });
  const e = Math.min(3, 2600 / Math.max(m.width, m.height)), [c, x] = lienzo(m.width * e, m.height * e), b = new Bolsa();
  x.drawImage(m, 0, 0, c.width, c.height); m.close();
  for (const l of await renglones(c)) b.pon(l.t, l.h, 1);
  return { clase: "imagen", vistas: 1, textos: b.lista(), total: b.total };
}

// Dónde está cada texto, para quien necesite ubicar espacios. La «y» crece hacia abajo.
const lugares = (v, s) => v.filter(o => /\p{L}|\d/u.test(o.t)).slice(0, 12000).map(o => [o.t, Math.round(o.x * 100) / 100, Math.round(o.y * s * 100) / 100, +o.h.toFixed(3), o.p, Math.round((o.g || 0) * 57.3)]);

let pdfjs;
class Lienzos {                                                     // pdf.js pide lienzos de pantalla; aquí no hay pantalla
  create(w, h) { const canvas = new OffscreenCanvas(w, h); return { canvas, context: canvas.getContext("2d", { willReadFrequently: true }) }; }
  reset(o, w, h) { o.canvas.width = w; o.canvas.height = h; }
  destroy(o) { o.canvas.width = o.canvas.height = 0; o.canvas = o.context = null; }
}
class Filtros { addFilter() { return "none"; } addHCMFilter() { return "none"; } addAlphaFilter() { return "none"; } addLuminosityFilter() { return "none"; } addKnockoutFilter() { return "none"; } addHighlightHCMFilter() { return "none"; } addSelectionHCMFilter() { return "none"; } addSelectionFilter() { return "none"; } destroy() {} }
async function pdf(bytes, donde) {
  pdfjs ??= (async () => { globalThis.pdfjsWorker = await import(PDFJS + "pdf.worker.min.mjs"); return import(PDFJS + "pdf.min.mjs"); })();
  const doc = await (await pdfjs).getDocument({ data: bytes, disableFontFace: true, useSystemFonts: false, verbosity: 0, wasmUrl: PDFJS.replace("build/", "wasm/"), CanvasFactory: Lienzos, FilterFactory: Filtros }).promise;
  const b = new Bolsa(), n = doc.numPages, sitio = [], porVer = [];
  let vacias = 0, ancho = 0, vistas = 0, fallo = "";
  try {
    for (let p = 1; p <= Math.min(n, MAX_PAGINAS); p++) {
      const pag = await doc.getPage(p), antes = b.total;
      ancho = Math.max(ancho, ...pag.view.slice(2));
      const { items } = await pag.getTextContent();
      let linea = "", alto = 0, prev, desde;
      const cerrar = () => { b.pon(linea, alto, p); if (linea.trim() && linea.length < 150) sitio.push({ t: limpio(linea), h: alto, p, ...desde }); linea = ""; alto = 0; };
      for (const i of items) {
        if (i.str === undefined) continue;
        const [a, c, , , x, y] = i.transform, h = Math.hypot(i.transform[2], i.transform[3]), u = Math.hypot(a, c) || 1;
        if (prev) {                                                // sigue en el mismo renglón, aunque el texto esté girado
          const dx = x - prev.x, dy = y - prev.y, avance = (dx * a + dy * c) / u - prev.w, salto = Math.abs(dy * a - dx * c) / u;
          if (salto > h * 0.5 || avance > h * 2.5 || avance < -h * 2 || Math.abs(h - prev.h) > h * 0.4) cerrar();
          else if (avance > h * 0.18 && !linea.endsWith(" ")) linea += " ";
        }
        if (!linea.trim()) desde = { x, y, g: Math.atan2(c, a) };
        linea += i.str; alto = Math.max(alto, h);
        prev = { x, y, w: i.width, h };
        if (i.hasEOL) { cerrar(); prev = undefined; }
      }
      cerrar();
      for (const a of await pag.getAnnotations().catch(() => [])) b.pon(a.contentsObj?.str, 0, p);   // AutoCAD guarda ahí las letras de línea (SHX)
      if (b.total === antes) vacias++;
      const hoy = b.de(p), raros = hoy.filter(t => /[\x00-\x1f]|[\u00c0-\u024f&+*\\][A-Z&+*\\]{3}/.test(t)).length;      // letras con la codificación dañada
      if (b.total - antes < (Math.max(...pag.view.slice(2)) > 1000 ? 25 : 4) || raros > hoy.length * 0.25) porVer.push(p);      // un sello, o un plano con las letras dibujadas
      pag.cleanup();
    }
    const tope = Date.now() + TIEMPO_VISTAS;
    for (const p of porVer) {
      if (vistas >= MAX_VISTAS || Date.now() > tope) break;
      try {
        const pag = await doc.getPage(p), uno = pag.getViewport({ scale: 1 }), lado = Math.max(uno.width, uno.height), viewport = pag.getViewport({ scale: Math.min(2.8, (lado > 1000 ? 5000 : 2600) / lado) });
        const [c, x] = lienzo(viewport.width, viewport.height);
        await pag.render({ canvas: null, canvasContext: x, viewport }).promise;
        for (const l of await renglones(c)) b.pon(l.t, l.h, p);
        pag.cleanup(); vistas++;
      } catch (e) { fallo = String(e?.message || e).slice(0, 160); if (!vistas) break; }
    }
  } finally { await doc.loadingTask.destroy(); }
  return { clase: "pdf", paginas: n, leidas: Math.min(n, MAX_PAGINAS), vacias, porVer: porVer.length, vistas, fallo, grande: ancho > 1000, rotulo: ancho > 1000 ? rotulos(sitio) : [], sitio: donde && lugares(sitio, -1), textos: b.lista(), total: b.total };
}

let cad;
async function dwg(bytes, donde) {
  if (!/^AC10\d\d/.test(String.fromCharCode(...bytes.subarray(0, 6)))) throw new Error("está dañado o no es un DWG");
  const { LibreDwg, Dwg_File_Type } = await import(LIBREDWG + "dist/libredwg-web.js");
  const lib = await (cad ??= LibreDwg.create(LIBREDWG + "wasm"));
  let db;
  try {
    const d = lib.dwg_read_data(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), Dwg_File_Type.DWG);
    if (!d) throw new Error("está dañado o es de una versión de AutoCAD sin soporte");
    try { db = lib.convert(d); } finally { lib.dwg_free(d); }
  } catch (e) { cad = undefined; throw e; }
  const b = new Bolsa(), sin = t => t.replace(/\\P/g, " ").replace(/\\S([^;\\{}]*);/g, (_, x) => x.replace("^", "")).replace(/\\[ACcFfHLlOoQTWpK][^;\\{}]*;/g, "").replace(/\\[LlOoKk]/g, "").replace(/%%[uUoOcCdDpP]/g, "").replace(/\\U\+([0-9A-Fa-f]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16))).replace(/[{}]/g, "");
  let objetos = 0, pagina = 1;
  const sitio = [], delRotulo = [], puestos = new Map();
  const uso = {}, insertos = {}, suma = (o, k) => { if (k) o[k] = (o[k] || 0) + 1; }, mas = o => Object.fromEntries(Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 150));
  const tomar = e => {
    objetos++; suma(uso, e.layer);
    if (e.type === "INSERT" && !/^(\*|A\$|_)/.test(e.name || "_")) suma(insertos, e.name.replace(/-\d{5,}.*$/, "").slice(0, 80));      // lo dibujado: capas usadas y bloques puestos
    const t = typeof e.text === "string" ? e.text : e.text?.text ?? e.textContent?.text ?? (typeof e.textContent === "string" ? e.textContent : "");
    if (/TEXT|ATTRIB|LEADER|TABLE/.test(e.type) && t) {
      const h = e.textHeight || e.height || e.text?.textHeight || 0, o = e.insertionPoint || e.startPoint || e.text?.startPoint;
      b.pon(sin(t), h, pagina);
      if (o && h && t.length < 150) sitio.push({ t: limpio(sin(t)), h, p: pagina, x: o.x, y: o.y, g: e.rotation || e.text?.rotation || 0 });
    }
    if (e.type === "INSERT" && e.name && e.insertionPoint) (puestos.get(e.name) || puestos.set(e.name, []).get(e.name)).push([e, pagina]);
    const dato = p => (e.attribs || []).filter(a => p.test(a.tag || "")).map(a => limpio(sin(typeof a.text === "string" ? a.text : a.text?.text || ""))).filter(x => /[\p{L}\d]/u.test(x));
    const dice = dato(/^(CONTIENE|CONTENIDO|T[IÍ]TULO|NOMBRE_?(DEL_?)?PLANO)/i);      // el rótulo como bloque con atributos
    if (dice.length) delRotulo.push({ contiene: dice, plano: dato(/^(PLANO|PLANCHA|HOJA|N[UÚ]M)/i)[0], version: dato(/^(VERSI|REV)/i)[0], fecha: dato(/^FECHA/i)[0] });
    for (const a of e.attribs || []) tomar(a);
  };
  const bloques = db.tables?.BLOCK_RECORD?.entries || [];           // cada bloque cuenta como una página: sus alturas solo se comparan entre sí
  bloques.forEach((r, i) => { pagina = i + 1; (r.entities || []).forEach(tomar); });
  if (!b.total) { pagina = 1; db.entities.forEach(tomar); }
  const conRotulo = new Set(sitio.filter(o => CAMPOS.contiene.test(o.t)).map(o => o.p)), enHoja = p => /^\*(Paper|Model)_Space/i.test(bloques[p - 1]?.name || "");
  for (const p of conRotulo) if (!enHoja(p)) {                      // las etiquetas viven en un bloque y los valores en la hoja: se llevan al sitio donde está puesto
    const suyos = sitio.filter(o => o.p === p);
    for (const [e, q] of (puestos.get(bloques[p - 1].name) || []).slice(0, 120)) {
      const k = e.xScale || 1, g = e.rotation || 0, c = Math.cos(g) * k, s = Math.sin(g) * k, { x, y } = e.insertionPoint;
      for (const o of suyos) sitio.push({ ...o, x: x + o.x * c - o.y * s, y: y + o.x * s + o.y * c, h: o.h * Math.abs(k), g: o.g + g, p: q });
    }
  }
  const capas = (db.tables?.LAYER?.entries || []).map(l => l.name).filter(Boolean).slice(0, 300), hojas = Object.values(db.objects?.LAYOUT || {}).map(l => l.layoutName).filter(t => t && !/^(model|layout\d+|presentaci[oó]n\d+)$/i.test(t));
  return { clase: "dwg", paginas: Math.max(1, hojas.length), objetos, capas, hojas, uso: mas(uso), insertos: mas(insertos), rotulo: [...delRotulo.slice(0, 80), ...rotulos(sitio.filter(o => enHoja(o.p)))], externas: bloques.filter(r => r.xrefPath).map(r => r.name).slice(0, 20), sitio: donde && lugares(sitio.filter(o => enHoja(o.p)), -1), textos: b.lista(), total: b.total };
}

const unicode = s => s.replace(/\\X2\\([0-9A-F]+)\\X0\\/g, (_, h) => h.match(/.{4}/g).map(x => String.fromCharCode(parseInt(x, 16))).join("")).replace(/\\X\\([0-9A-F]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16)));
function ifc(bytes) {
  const tipos = {}, nombres = {}, pisos = [], b = new Bolsa(), dec = new TextDecoder("latin1");
  let resto = "";
  for (let i = 0; i < bytes.length; i += 4e6) {                     // por partes, para no llenar la memoria
    const lineas = (resto + dec.decode(bytes.subarray(i, i + 4e6))).split("\n");
    resto = lineas.pop();
    for (const l of lineas) {
      const m = /^#\d+ ?= ?(IFC[A-Z]+)\('[^']*',[^,]*,(?:'((?:[^']|'')*)'|\$)/.exec(l);
      if (!m) continue;
      const [, t, n = ""] = m;
      if (/REL|PROPERTY|QUANTIT|TYPE$|STYLE$/.test(t)) continue;
      tipos[t] = (tipos[t] || 0) + 1;
      const familia = unicode(n).replace(/:\d+$/, "").slice(0, 120);
      if (t === "IFCBUILDINGSTOREY") pisos.push(familia); else (nombres[t] ??= new Set()).size < 60 && nombres[t].add(familia);
    }
  }
  if (!Object.keys(tipos).length) throw new Error("no trae elementos IFC que se puedan leer");
  for (const s of Object.values(nombres)) for (const n of s) b.pon(n);
  return { clase: "ifc", paginas: 1, tipos, pisos, textos: b.lista(), total: b.total };
}

// Word y Excel anteriores a 2007: no hay lector liviano, se rescatan los textos corridos que trae el archivo.
function antiguo(bytes, ext) {
  if (bytes[0] !== 0xD0 || bytes[1] !== 0xCF) throw new Error(`no es un .${ext} que se pueda abrir`);
  const b = new Bolsa(), letra = c => c >= 32 && c < 127 || c >= 0xC0 && c < 0x100 || c === 0xB0 || c === 0xBA;
  for (const paso of [1, 2]) for (const inicio of paso === 2 ? [0, 1] : [0]) {
    let t = "";
    for (let i = inicio; i < bytes.length; i += paso) {
      if (letra(bytes[i]) && (paso === 1 || bytes[i + 1] === 0)) { t += String.fromCharCode(bytes[i]); continue; }
      if (t.length > 5 && /[A-Za-zÁ-ú]{4}/.test(t) && (t.match(/[A-Za-zÁ-ú0-9 .,:;()-]/g).length / t.length) > 0.9 && !/^(Microsoft|Normal|Root Entry|Times New|Arial|Calibri|bjbj|Word\.|Excel\.)|\.(dll|dotm?|xml|rels)\b|http:/i.test(t)) b.pon(t);
      t = "";
    }
  }
  return { clase: ext, paginas: 1, rescatado: true, textos: b.lista(), total: b.total };
}

// Excel binario: los textos van en una sola tabla, en UTF-16
async function xlsb(bytes) {
  const { unzipSync } = await import(FFLATE), z = unzipSync(bytes, { filter: f => f.originalSize < 6e7 && f.name === "xl/sharedStrings.bin" });
  const d = Object.values(z)[0], b = new Bolsa();
  if (!d) throw new Error("no trae textos que se puedan leer");
  for (const m of new TextDecoder("utf-16le").decode(d).concat("\0", new TextDecoder("utf-16le").decode(d.subarray(1))).matchAll(/[\x20-\x7e\u00a0-\u017f\u2010-\u2030]{4,}/g)) b.pon(m[0]);
  return { clase: "xlsb", paginas: 1, rescatado: true, textos: b.lista(), total: b.total };
}

// De cada hoja de Excel: título, encabezado y cuántos renglones traen cantidades o precios de verdad.
const COLUMNA = { cantidad: /^(CANT|TOTALES|TOTAL$|COUNT|LONGITUD|QUANTITY|N[°º] ?DE )/i, precio: /(V\w*\.? ?UNIT|PRECIO|COSTO|VR\.? ?|VALOR)/i, carga: /CONSUMO|VOLTAJE|AMPERAJE|POTENCIA|\bKVA\b|\bKW\b|CARGA/i, unidad: /^(UND?|UNIDAD|UN)\.?$/i };
function tabla(xml, textos, plano) {
  const filas = [];
  for (const [, f] of xml.matchAll(/<(?:\w+:)?row\b[^>]*>(.*?)<\/(?:\w+:)?row>/gs)) {
    const celdas = {};
    for (const [, at, d] of f.matchAll(/<(?:\w+:)?c\b([^>]*?)(?:\/>|>(.*?)<\/(?:\w+:)?c>)/gs)) {
      if (!d) continue;
      const col = /r="([A-Z]+)/.exec(at)?.[1], v = /<(?:\w+:)?v>(.*?)<\/(?:\w+:)?v>/s.exec(d)?.[1], t = /\bt="s"/.test(at) ? textos[+v] : /inlineStr/.test(at) ? plano(d) : v;
      if (col && t) celdas[col] = limpio(plano(t));
    }
    if (Object.keys(celdas).length) filas.push(celdas);
    if (filas.length > 4000) break;
  }
  const es = (c, k) => Object.entries(c).filter(([, t]) => t.length < 40 && COLUMNA[k].test(t)).map(([col]) => col);
  const n = filas.findIndex(c => Object.keys(c).length > 1 && (es(c, "cantidad").length || es(c, "precio").length || es(c, "carga").length > 1));
  if (n < 0) return null;
  const cuenta = k => { const cs = es(filas[n], k); return filas.slice(n + 1).filter(c => cs.some(x => parseFloat(c[x]) > 0)).length; };
  return { titulo: Object.values(filas[0])[0].slice(0, 100), cabeza: Object.values(filas[n]).map(t => t.slice(0, 40)).slice(0, 12), filas: filas.length - n - 1, cantidades: cuenta("cantidad"), precios: cuenta("precio"), cargas: es(filas[n], "carga").length > 1 ? cuenta("carga") : 0 };
}

async function oficina(bytes, ext) {
  const { unzipSync, strFromU8 } = await import(FFLATE), b = new Bolsa();
  const zip = unzipSync(bytes, { filter: f => f.originalSize < 6e7 && /^(word\/document|xl\/sharedStrings|xl\/workbook|xl\/worksheets\/sheet\d+|ppt\/slides\/slide\d+)\.xml$/.test(f.name) });
  const plano = x => x.replace(/<[^>]+>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&amp;/g, "&");
  const partes = Object.entries(zip), nombres = [], tablas = [];
  const comunes = zip["xl/sharedStrings.xml"] ? [...strFromU8(zip["xl/sharedStrings.xml"]).matchAll(/<(?:\w+:)?si>(.*?)<\/(?:\w+:)?si>/gs)].map(m => plano(m[1])) : [];
  if (!partes.length) throw new Error("no es un archivo de Office que se pueda abrir");
  for (const [f, d] of partes) {
    const x = strFromU8(d);
    if (f === "xl/workbook.xml") { for (const m of x.matchAll(/<(?:\w+:)?sheet [^>]*name="([^"]+)"/g)) { nombres.push(plano(m[1])); b.pon(plano(m[1]), 1); } continue; }
    if (f.startsWith("xl/worksheets/")) {
      const hoja = tabla(x, comunes, plano); if (hoja) tablas.push(hoja);
      for (const m of x.matchAll(/<(?:\w+:)?is>(.*?)<\/(?:\w+:)?is>/gs)) b.pon(plano(m[1])); continue; }      // textos escritos en la propia hoja
    for (const p of x.split(/<\/(?:w:p|a:p|(?:\w+:)?si)>/)) b.pon(plano(p), /w:val="(?:Heading|T[ií]tulo|Title)/i.test(p) ? 1 : 0, +(f.match(/slide(\d+)/)?.[1] || 1));
  }
  return { clase: ext, paginas: Math.max(1, nombres.length || partes.length), hojas: nombres, tablas, textos: b.lista(), total: b.total };
}

// Un plano puede traer caracteres de control escondidos y Excel no los admite.
// Abre el PDF para dibujar sus páginas; lo usa Derrotero para medir recintos.
export async function dibujos(bytes, uso) {
  const doc = await (await pdfjs).getDocument({ data: bytes, disableFontFace: true, useSystemFonts: false, verbosity: 0, wasmUrl: PDFJS.replace("build/", "wasm/"), CanvasFactory: Lienzos, FilterFactory: Filtros }).promise;
  try { await uso(doc, lienzo); } finally { await doc.loadingTask.destroy(); }
}

export const contenido = async (nombre, bytes, donde) => JSON.parse(JSON.stringify(await abrir(nombre, bytes, donde)), (k, v) => typeof v === "string" ? v.replace(/[\x00-\x1f\x7f\ufffe\uffff]/g, " ") : v);
async function abrir(nombre, bytes, donde) {
  const ext = nombre.split(".").pop().toLowerCase();
  if (ext === "pdf") return pdf(bytes, donde);
  if (/^(jpe?g|png|webp|bmp)$/.test(ext)) return imagen(bytes);
  if (ext === "dwg") return dwg(bytes, donde);
  if (ext === "ifc") return ifc(bytes);
  if (/^(docx|xlsx|xlsm|pptx)$/.test(ext)) return oficina(bytes, ext);
  if (ext === "xlsb") return xlsb(bytes);
  if (/^(doc|xls)$/.test(ext)) return antiguo(bytes, ext);
  throw new Error("formato sin lector");
}
