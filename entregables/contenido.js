// Abre cada archivo dentro del navegador y saca lo que dice: textos con su tamaño y página, y objetos si es un modelo.
const CDN = "https://cdn.jsdelivr.net/npm/";
const LIBREDWG = CDN + "@mlightcad/libredwg-web@0.10.2/", PDFJS = CDN + "pdfjs-dist@6.5.438/build/", FFLATE = CDN + "fflate@0.8.4/esm/browser.js";      // LibreDWG es GPL-3.0
const MAX_PAGINAS = 80, MAX_TEXTOS = 2500;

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
  // Si hay demasiados, se quedan los más grandes, que son los títulos, y luego los primeros.
  lista() {
    let v = [...this.m.values()];
    if (v.length > MAX_TEXTOS) { const corte = v.map(x => x[1]).sort((a, b) => b - a)[MAX_TEXTOS / 2]; v = [...v.filter(x => x[1] > corte), ...v.filter(x => x[1] <= corte)].slice(0, MAX_TEXTOS); }
    return v.map(([t, h, p, n]) => [t, +h.toFixed(3), p, n]);
  }
}

let pdfjs;
async function pdf(bytes) {
  pdfjs ??= (async () => { globalThis.pdfjsWorker = await import(PDFJS + "pdf.worker.min.mjs"); return import(PDFJS + "pdf.min.mjs"); })();
  const doc = await (await pdfjs).getDocument({ data: bytes, disableFontFace: true, useSystemFonts: false, verbosity: 0 }).promise;
  const b = new Bolsa(), n = doc.numPages;
  let vacias = 0, ancho = 0;
  try {
    for (let p = 1; p <= Math.min(n, MAX_PAGINAS); p++) {
      const pag = await doc.getPage(p), antes = b.total;
      ancho = Math.max(ancho, ...pag.view.slice(2));
      const { items } = await pag.getTextContent();
      let linea = "", alto = 0, prev;
      const cerrar = () => { b.pon(linea, alto, p); linea = ""; alto = 0; };
      for (const i of items) {
        if (i.str === undefined) continue;
        const [a, c, , , x, y] = i.transform, h = Math.hypot(i.transform[2], i.transform[3]), u = Math.hypot(a, c) || 1;
        if (prev) {                                                // sigue en el mismo renglón, aunque el texto esté girado
          const dx = x - prev.x, dy = y - prev.y, avance = (dx * a + dy * c) / u - prev.w, salto = Math.abs(dy * a - dx * c) / u;
          if (salto > h * 0.5 || avance > h * 2.5 || avance < -h * 2 || Math.abs(h - prev.h) > h * 0.4) cerrar();
          else if (avance > h * 0.18 && !linea.endsWith(" ")) linea += " ";
        }
        linea += i.str; alto = Math.max(alto, h);
        prev = { x, y, w: i.width, h };
        if (i.hasEOL) { cerrar(); prev = undefined; }
      }
      cerrar();
      for (const a of await pag.getAnnotations().catch(() => [])) b.pon(a.contentsObj?.str, 0, p);   // AutoCAD guarda ahí las letras de línea (SHX)
      if (b.total === antes) vacias++;
      pag.cleanup();
    }
  } finally { await doc.loadingTask.destroy(); }
  return { clase: "pdf", paginas: n, leidas: Math.min(n, MAX_PAGINAS), vacias, grande: ancho > 1000, textos: b.lista(), total: b.total };
}

let cad;
async function dwg(bytes) {
  if (!/^AC10\d\d/.test(String.fromCharCode(...bytes.subarray(0, 6)))) throw new Error("está dañado o no es un DWG");
  const { LibreDwg, Dwg_File_Type } = await import(LIBREDWG + "dist/libredwg-web.js");
  const lib = await (cad ??= LibreDwg.create(LIBREDWG + "wasm/"));
  let db;
  try {
    const d = lib.dwg_read_data(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), Dwg_File_Type.DWG);
    if (!d) throw new Error("está dañado o es de una versión de AutoCAD sin soporte");
    try { db = lib.convert(d); } finally { lib.dwg_free(d); }
  } catch (e) { cad = undefined; throw e; }
  const b = new Bolsa(), sin = t => t.replace(/\\P/g, " ").replace(/\\S([^;\\{}]*);/g, (_, x) => x.replace("^", "")).replace(/\\[ACcFfHLlOoQTWpK][^;\\{}]*;/g, "").replace(/\\[LlOoKk]/g, "").replace(/%%[uUoOcCdDpP]/g, "").replace(/\\U\+([0-9A-Fa-f]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16))).replace(/[{}]/g, "");
  let objetos = 0, pagina = 1;
  const uso = {}, insertos = {}, suma = (o, k) => { if (k) o[k] = (o[k] || 0) + 1; }, mas = o => Object.fromEntries(Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 150));
  const tomar = e => {
    objetos++; suma(uso, e.layer);
    if (e.type === "INSERT" && !/^(\*|A\$|_)/.test(e.name || "_")) suma(insertos, e.name.replace(/-\d{5,}.*$/, "").slice(0, 80));      // lo dibujado: capas usadas y bloques puestos
    const t = typeof e.text === "string" ? e.text : e.text?.text ?? e.textContent?.text ?? (typeof e.textContent === "string" ? e.textContent : "");
    if (/TEXT|ATTRIB|LEADER|TABLE/.test(e.type) && t) b.pon(sin(t), e.textHeight || e.height || e.text?.textHeight || 0, pagina);
    for (const a of e.attribs || []) tomar(a);
  };
  const bloques = db.tables?.BLOCK_RECORD?.entries || [];           // cada bloque cuenta como una página: sus alturas solo se comparan entre sí
  bloques.forEach((r, i) => { pagina = i + 1; (r.entities || []).forEach(tomar); });
  if (!b.total) { pagina = 1; db.entities.forEach(tomar); }
  const capas = (db.tables?.LAYER?.entries || []).map(l => l.name).filter(Boolean).slice(0, 300), hojas = Object.values(db.objects?.LAYOUT || {}).map(l => l.layoutName).filter(t => t && !/^(model|layout\d+|presentaci[oó]n\d+)$/i.test(t));
  return { clase: "dwg", paginas: Math.max(1, hojas.length), objetos, capas, hojas, uso: mas(uso), insertos: mas(insertos), externas: bloques.filter(r => r.xrefPath).map(r => r.name).slice(0, 20), textos: b.lista(), total: b.total };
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

async function oficina(bytes, ext) {
  const { unzipSync, strFromU8 } = await import(FFLATE), b = new Bolsa();
  const zip = unzipSync(bytes, { filter: f => f.originalSize < 6e7 && /^(word\/document|xl\/sharedStrings|xl\/workbook|xl\/worksheets\/sheet\d+|ppt\/slides\/slide\d+)\.xml$/.test(f.name) });
  const plano = x => x.replace(/<[^>]+>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&amp;/g, "&");
  const partes = Object.entries(zip), nombres = [];
  if (!partes.length) throw new Error("no es un archivo de Office que se pueda abrir");
  for (const [f, d] of partes) {
    const x = strFromU8(d);
    if (f === "xl/workbook.xml") { for (const m of x.matchAll(/<(?:\w+:)?sheet [^>]*name="([^"]+)"/g)) { nombres.push(plano(m[1])); b.pon(plano(m[1]), 1); } continue; }
    if (f.startsWith("xl/worksheets/")) { for (const m of x.matchAll(/<(?:\w+:)?is>(.*?)<\/(?:\w+:)?is>/gs)) b.pon(plano(m[1])); continue; }      // textos escritos en la propia hoja
    for (const p of x.split(/<\/(?:w:p|a:p|(?:\w+:)?si)>/)) b.pon(plano(p), /w:val="(?:Heading|T[ií]tulo|Title)/i.test(p) ? 1 : 0, +(f.match(/slide(\d+)/)?.[1] || 1));
  }
  return { clase: ext, paginas: Math.max(1, nombres.length || partes.length), hojas: nombres, textos: b.lista(), total: b.total };
}

export async function contenido(nombre, bytes) {
  const ext = nombre.split(".").pop().toLowerCase();
  if (ext === "pdf") return pdf(bytes);
  if (ext === "dwg") return dwg(bytes);
  if (ext === "ifc") return ifc(bytes);
  if (/^(docx|xlsx|xlsm|pptx)$/.test(ext)) return oficina(bytes, ext);
  if (ext === "xlsb") return xlsb(bytes);
  if (/^(doc|xls)$/.test(ext)) return antiguo(bytes, ext);
  throw new Error("formato sin lector");
}
