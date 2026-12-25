"use strict";
// Lee el Excel del presupuesto, propone a qué actividad va cada partida y escribe una copia. Solo se tocan las celdas de cantidad aprobadas.

// ---- El .xlsx es un ZIP: lo que no se cambia se copia tal cual, con sus tablas dinámicas, dibujos y formatos ----
const pump = async (bytes, stream) => new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(stream)).arrayBuffer());
function readZip(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength), files = new Map(); let end = bytes.length - 22;
  while (end >= 0 && v.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("El archivo no es un Excel .xlsx. Si es .xls o tiene contraseña, guárdalo como .xlsx sin contraseña.");
  for (let i = 0, at = v.getUint32(end + 16, true); i < v.getUint16(end + 10, true); i++) {
    const n = v.getUint16(at + 28, true), size = v.getUint32(at + 20, true), from = v.getUint32(at + 42, true), name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + n)), start = from + 30 + v.getUint16(from + 26, true) + v.getUint16(from + 28, true);
    files.set(name, { method: v.getUint16(at + 10, true), crc: v.getUint32(at + 16, true), size: v.getUint32(at + 24, true), raw: bytes.subarray(start, start + size) });
    at += 46 + n + v.getUint16(at + 30, true) + v.getUint16(at + 32, true);
  }
  return files;
}
const textOf = async (files, name) => { const f = files.get(name); if (!f) throw new Error(`Al Excel le falta ${name}`); return new TextDecoder().decode(f.method ? await pump(f.raw, new DecompressionStream("deflate-raw")) : f.raw); };
const CRC = Uint32Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ n >>> 1 : n >>> 1; return n; });
async function putText(files, name, text) {
  const data = new TextEncoder().encode(text); let crc = -1;
  for (const b of data) crc = CRC[(crc ^ b) & 255] ^ crc >>> 8;
  files.set(name, { method: 8, crc: ~crc >>> 0, size: data.length, raw: await pump(data, new CompressionStream("deflate-raw")) });
}
function writeZip(files) {
  const parts = [], central = []; let at = 0;
  for (const [name, f] of files) {
    const n = new TextEncoder().encode(name), head = (sig, extra) => { const b = new DataView(new ArrayBuffer(30 + extra)); b.setUint32(0, sig, true); const o = extra ? 6 : 4; if (extra) b.setUint16(4, 20, true); [20, 0x0800, f.method, 0, 0x21].forEach((x, i) => b.setUint16(o + i * 2, x, true)); [f.crc, f.raw.length, f.size].forEach((x, i) => b.setUint32(o + 10 + i * 4, x, true)); b.setUint16(o + 22, n.length, true); return b; };
    const local = head(0x04034b50, 0), dir = head(0x02014b50, 16); dir.setUint32(42, at, true);
    parts.push(new Uint8Array(local.buffer), n, f.raw); central.push(new Uint8Array(dir.buffer), n); at += 30 + n.length + f.raw.length;
  }
  const size = central.reduce((t, c) => t + c.length, 0), end = new DataView(new ArrayBuffer(22));
  end.setUint32(0, 0x06054b50, true); end.setUint16(8, files.size, true); end.setUint16(10, files.size, true); end.setUint32(12, size, true); end.setUint32(16, at, true);
  return new Blob([...parts, ...central, new Uint8Array(end.buffer)], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" });
}

// ---- Hojas ----
const unxml = s => s.replace(/&(?:#x([\da-f]+)|#(\d+)|(\w+));/gi, (_, h, d, n) => h ? String.fromCodePoint(parseInt(h, 16)) : d ? String.fromCodePoint(+d) : { lt: "<", gt: ">", quot: '"', apos: "'", amp: "&" }[n] ?? _);
const toXml = s => String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "").replace(/[<>&"]/g, c => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;" })[c]);
const attr = (tag, name) => { const v = tag.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1]; return v === undefined ? undefined : unxml(v); };
const XCELL = /<c\s([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g, runs = x => [...x.replace(/<rPh[\s\S]*?<\/rPh>/g, "").matchAll(/<t(?:\s[^>]*)?>([\s\S]*?)<\/t>/g)].map(m => unxml(m[1])).join("");

function readRows(xml, strings) {
  return [...xml.matchAll(/<row\s([^>]*?)(?:\/>|>([\s\S]*?)<\/row>)/g)].map(r => {
    const cells = {};
    for (const [, a, body] of (r[2] || "").matchAll(XCELL)) {
      const ref = attr(` ${a}`, "r"), t = attr(` ${a}`, "t"), f = body?.match(/<f(\s[^>]*)?(?:\/>|>([\s\S]*?)<\/f>)/), v = body?.match(/<v>([\s\S]*?)<\/v>/)?.[1];
      if (!body || !ref) continue;
      const own = f && attr(f[1] || "", "ref");
      cells[ref.replace(/\d+/, "")] = { ref, value: t === "s" ? strings[+v] : t === "inlineStr" ? runs(body) : v === undefined ? undefined : t === "str" || t === "e" ? unxml(v) : Number(v), formula: f ? unxml(f[2] || "") : undefined, shared: !!f && attr(f[1] || "", "t") === "shared", master: !!own && own !== ref };
    }
    return { n: Number(attr(` ${r[1]}`, "r")), cells };
  });
}
const HEAD = { item: /^(ITEM|CODIGO|COD|NO|NUMERAL)$/, type: /^TIPO$/, name: /^(NOMBRE|ACTIVIDAD|ACTIVIDADES|DESCRIPCION|CONCEPTO)$/, unit: /^(UND|UN|UNIDAD|UNID|UM)$/, qty: /^(CANTIDAD|CANTIDADES|CANT)$/ };
const unitOf = u => { const s = plain(u).replace(/[\s.]/g, "").replace("²", "2").replace("³", "3"); return /^(M2|MT2|MTS2)$/.test(s) ? "m2" : /^(M|ML|MT|MTS)$/.test(s) ? "m" : /^(M3|MT3|MTS3)$/.test(s) ? "m3" : /^(U|UN|UND|UNID|UNIDAD|UNIDADES)$/.test(s) ? "und" : undefined; };
const OWN = "Cantidades modelo";

async function openBudget(bytes) {
  const files = readZip(bytes), book = await textOf(files, "xl/workbook.xml"), rels = new Map([...(await textOf(files, "xl/_rels/workbook.xml.rels")).matchAll(/<Relationship\s[^>]*>/g)].map(([t]) => [attr(t, "Id"), attr(t, "Target").replace(/^\/?(xl\/)?/, "xl/")]));
  const strings = files.has("xl/sharedStrings.xml") ? [...(await textOf(files, "xl/sharedStrings.xml")).matchAll(/<si(?:\/>|>([\s\S]*?)<\/si>)/g)].map(m => runs(m[1] || "")) : [], sheets = [], activities = new Map();
  for (const [tag] of book.matchAll(/<sheet\s[^>]*>/g)) {
    const name = attr(tag, "name"), path = rels.get(attr(tag, "r:id"));
    if (!path || !files.has(path) || name.startsWith(OWN)) continue;
    const xml = await textOf(files, path), rows = readRows(xml, strings), at = rows.slice(0, 60).findIndex(r => { const h = Object.values(r.cells).map(c => words(c.value)); return HEAD.name && ["name", "unit", "qty"].every(k => h.some(x => HEAD[k].test(x))); });
    if (at < 0) continue;
    const col = {}; for (const [c, { value }] of Object.entries(rows[at].cells)) for (const k in HEAD) if (!col[k] && HEAD[k].test(words(value))) col[k] = c;
    sheets.push({ name, path, xml });
    let chapter = "", sub = "", last;
    for (const r of rows.slice(at + 1)) {
      const get = k => col[k] && r.cells[col[k]]?.value, title = String(get("name") ?? "").replace(/\s+/g, " ").trim(), type = plain(get("type")).trim(), code = String(get("item") ?? "").trim(), unit = String(get("unit") ?? "").trim();
      if (!title) continue;
      if (col.type ? type === "C" : /^\d+\.?$/.test(code) && !unit) { chapter = title; sub = ""; last = undefined; continue; }
      if (col.type ? type === "SC" : code && !unit) { sub = title; last = undefined; continue; }
      if (!(col.type ? type === "A" : /^\d+([.,]\d+)+$/.test(code) && unit)) { if (last) last.inputs.push(title); continue; }
      // La misma actividad en dos hojas gemelas es una sola, con dos celdas por llenar.
      const c = r.cells[col.qty], id = `${code}|${words(title)}`, seen = activities.get(id), cell = { sheet: name, path, ref: `${col.qty}${r.n}`, locked: !!c?.master || !!c?.formula && /[A-Z]{1,3}\$?\d/.test(c.formula) && !c.formula.includes(`${OWN}`) || (!!c?.shared && !c.formula) };
      if (seen && !seen.cells.some(x => x.sheet === name)) { seen.cells.push(cell); last = undefined; continue; }
      last = { id: seen ? `${id}|${r.n}` : id, code, name: title, unit, measure: unitOf(unit), chapter, sub, before: typeof c?.value === "number" ? c.value : undefined, formula: c?.formula, cells: [cell], inputs: [] };
      activities.set(last.id, last);
    }
  }
  if (!activities.size) throw new Error("No encontré actividades. La hoja debe tener columnas de nombre, unidad (Und) y cantidades.");
  return { files, book, sheets, activities: [...activities.values()] };
}

// ---- Correspondencia entre actividades y partidas ----
const TOPIC = [["cielo", /\bCIELO/], ["guardaescoba", /GUARDAESCOBA|ZOCALO|RODAPIE/], ["impermeabilizacion", /IMPERMEAB/], ["revoque", /REVOQUE|PANETE/], ["estuco", /\bESTUCO/], ["mamposteria", /MAMPOSTERIA|LADRILLO|\bBLOQUE/], ["cabina", /CABINA/], ["puerta", /PUERTA/], ["ventana", /VENTAN|FACHADA EN VIDRIO/], ["baranda", /PASAMANO|BARAND/], ["enchape", /ENCHAPE|SALPICADERO|REVESTIMIENTO/], ["meson", /\bMESON/], ["mortero", /^MORTERO|MORTERO DE (NIVEL|PISO)/], ["piso", /^PISOS?\b|\bDECK\b|ADOQUIN|REBANCO/], ["pintura", /PINTURA/], ["mueble", /MUEBLE|ALMACENAMIENTO|\bBANCA|CLOSET/], ["liviano", /SUPERBOARD|SUPERBOIARD|DRYWALL|\bFAJA/], ["concreto", /MURO DE CONCRETO|^LOSETA/], ["jardin", /JARDIN|GRAMA/], ["aparato", /SANITARIO|LAVAMANOS|LAVADERO|LAVAPLATOS|POZUELO|CUBIERTA DE COCINA|NEVERA|HORNO/]];
// Trabajos que no son la partida misma: van a mano o con sus fórmulas.
const HANDMADE = /SELLO|REGATA|RANURA|REGISTRO|TUBERIA|\bSALIDA|EXCAV|RESANE|ANDAMIO|AISLAMIENTO|PROTECCION|LAVADO|HIDROFUGO|CORTINERO|MEDIACANA|REFUERZO|^GRIFERIA|DINTEL|LAMINA/, ELSEWHERE = /PRELIMINAR|EXCAVAC|^RED(ES)?\b|ADMINISTR|HERRAMIENTA|^ASEO|NOMENCLATURA/;
const SPECIAL = [[/ANCLAJES? .*DOVELA/, "mamposteria", "anc"], [/^DOVELAS/, "mamposteria", "dov"], [/DILATACION PERIMETRAL/, "cielo", "per"]];
// Abreviaturas y sinónimos usuales en los nombres de familias y actividades.
const SHORT = [[/IMITACION \w+/g, " "], [/\bMUEBLE ALTO\b/g, "MUEBLE SUPERIOR"], [/MUEBLE LAVAMANOS/g, "MUEBLE BANO"], [/\bPCF\b/g, "CORTAFUEGO"], [/\b(PM|PT|MET|REJ)\b|METALIC[OA]S?/g, "METALICA"], [/\bCOR\b|\bPCORREDIZA/g, "CORREDIZA"], [/\bP BAT\b|\bPMADERA/g, "MADERA BATIENTE"], [/\bLAD\b/g, "LADRILLO"], [/\bCOMUN\b/g, "RAYADO"], [/\bMAMP\b/g, "MAMPOSTERIA"], [/\bHAB\b|HABITACIONE?S?|APARTAMENTOS?/g, "HABITACION"], [/\bEXT\b|EXTERIOR(ES)?/g, "FACHADA"], [/\bINT\b|INTERIOR(ES)?/g, "INTERIOR"], [/\bIMP\b/g, "IMPERMEABILIZACION"], [/\bCER\b|AZULEJO|MOSAICO/g, "CERAMICA"], [/\bPV\b/g, "VIDRIERA"], [/VINIL[OI]?\w*|\bLVT\b/g, "SPC"], [/CRISTAL/g, "VIDRIO"], [/VENTANERIA/g, "VENTANA"], [/PICUZZI|JACUZZI/g, "PISCINA"], [/FREGADERO|POZUELO|\bSINK\b/g, "LAVAPLATOS"], [/ZOCALOS?/g, "GUARDAESCOBA"]];
const EMPTY = /^(DE|EN|LA|EL|LOS|LAS|CON|Y|A|PARA|POR|CM|M|MM|X|E|UN|UNA|INCLUYE|INSTALACION|TIPO|COLOR|MUROS?|PISOS?|PUERTAS?|O|MATERIAL|DEFINIR|BASICO|REFERENCIA|ALGUNOS?|VARIOS|ESPACIOS?|SISTEMA|ELEMENTOS|OTROS|IMITACION)$/;
const tokens = s => new Set(SHORT.reduce((t, [a, b]) => t.replace(a, b), words(String(s).replace(/\d+[.,]?\d*/g, " "))).split(" ").filter(w => w.length > 1 && !EMPTY.test(w)).map(w => w.replace(/E?S$/, "").slice(0, 7)));
const doorSize = s => { const n = plain(s).replace(/,/g, ".").match(/(\d+(?:\.\d+)?)\s*M?\s*X\s*(\d+(?:\.\d+)?)/); return n && +n[1] < 8 && +n[2] < 8 ? [+n[1], +n[2]] : undefined; };
// Espesores que pide la actividad: «de 10 cm», «e=0.15 m», «e=0.12 a 0.15 m».
const askedThickness = s => { const m = plain(s).replace(/,/g, ".").match(/(?:E\s*=\s*|DE\s*)?(\d+(?:\.\d+)?)(?:\s*A\s*(\d+(?:\.\d+)?))?\s*(CM|M)\b/); if (!m) return undefined; const k = m[3] === "CM" ? 0.01 : 1; return [+m[1] * k, +(m[2] ?? m[1]) * k]; };
// Dos cosas de distinto material no son la misma actividad.
const COATINGS = ["PORCELA", "CERAMIC", "MADERA", "SPC", "PIEDRA", "EPOXICA", "GRES", "ADOQUIN", "DECK"], LEAF = ["CORREDI", "CORTAFU", "METALIC", "VIDRIER", "MADERA"], COAT = { mamposteria: ["LADRILL", "BLOQUE"], piso: COATINGS, enchape: COATINGS, guardaescoba: COATINGS, puerta: LEAF };

function topicOf(a) {
  const n = words(a.name);
  if (ELSEWHERE.test(words(a.chapter))) return {};
  const special = SPECIAL.find(([re]) => re.test(n)); if (special) return { clase: special[1], measure: special[2], all: true };
  if (HANDMADE.test(n) || !a.measure) return {};
  return { clase: TOPIC.find(([, re]) => re.test(n))?.[0], measure: a.measure };
}

// concepts: [{ key, clase, type, material, t, w, h }]. learned: lo que el usuario corrigió antes, partida → nombre de la actividad.
function matchBudget(activities, concepts, learned = {}) {
  const targets = activities.map(a => ({ a, ...topicOf(a) })).filter(x => x.clase), out = new Map(), open = targets.filter(x => !x.all);
  for (const x of open) { x.name = tokens(x.a.name); x.near = new Set([x.a.sub, ...x.a.inputs].flatMap(i => [...tokens(i)])); x.size = doorSize(x.a.name); x.thick = askedThickness(x.a.name); }
  for (const c of concepts) {
    if (c.key in learned) { const a = learned[c.key] && activities.find(a => words(a.name) === learned[c.key]); if (a || !learned[c.key]) { out.set(c.key, { id: a?.id, sure: true }); continue; } }
    const rivals = open.filter(x => x.clase === c.clase), own = tokens(`${CL[c.clase][0]} ${c.clase === "puerta" ? c.type.split(":").at(-1) : c.type} ${c.material}`), rare = w => Math.log(1 + rivals.length / rivals.filter(x => x.name.has(w)).length), size = doorSize(c.type.split(":").at(-1)) || [c.w, c.h], coats = COAT[c.clase] || [], strict = /^(puerta|mamposteria)$/.test(c.clase);
    const scored = rivals.map(x => {
      let s = 0, total = 0;
      if (c.clase === "puerta" && x.size) { if (Math.abs(x.size[0] - size[0]) > 0.055 || Math.abs(x.size[1] - size[1]) > 0.055) return { x, s: 0 }; s += 2 - 20 * Math.abs(x.size[0] - size[0]); total += 2; }
      if (/^(mamposteria|concreto)$/.test(c.clase) && x.thick) { if (c.t < x.thick[0] - 0.006 || c.t > x.thick[1] + 0.006) return { x, s: 0 }; s++; total++; }
      const mine = coats.filter(w => own.has(w)), asked = coats.filter(w => x.name.has(w) || (!strict && x.near.has(w)));
      const clash = mine.length && asked.length && !mine.some(w => asked.includes(w));
      if (clash && strict) return { x, s: 0 };
      let named = 0;
      for (const w of x.name) { if (own.has(w)) { s += rare(w); named++; } else if (mine.length && coats.includes(w)) continue; total += rare(w); }
      if (!named) return { x, s: 0 };
      const cover = s / total;
      for (const w of x.near) if (own.has(w) && !x.name.has(w)) s += 0.3;
      return { x, s: s * (0.4 + 0.6 * cover) * (clash ? 0.5 : 1), cover, clash };
    }).filter(r => r.s > 0).sort((a, b) => b.s - a.s), [best, next] = scored;
    out.set(c.key, { id: best?.x.a.id, sure: !!best && !best.clash && best.cover >= 0.5 && (!next || best.s >= 1.25 * next.s) });
  }
  return { links: out, extra: targets.filter(x => x.all).map(x => ({ id: x.a.id, clase: x.clase, measure: x.measure })) };
}

// ---- Escritura ----
const column = n => { let s = ""; for (n++; n; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + (n - 1) % 26) + s; return s; };
// rows: [{ activity, floors: [cantidad por piso], from: texto }], floors: nombres.
async function fillBudget({ files, book, sheets }, rows, floors, note) {
  const out = new Map(files), taken = [...book.matchAll(/<sheet\s[^>]*>/g)].map(([t]) => attr(t, "name")); let name = OWN;
  for (let i = 2; taken.includes(name); i++) name = `${OWN} ${i}`;
  const F = 6, last = column(F + floors.length - 1), xmlOf = new Map(sheets.map(s => [s.path, s.xml]));
  rows.forEach((r, i) => {
    const total = r.floors.reduce((t, v) => t + v, 0);
    for (const c of r.activity.cells) if (!c.locked) {
      let done = false;
      xmlOf.set(c.path, xmlOf.get(c.path).replace(new RegExp(`<c\\s([^>]*?\\br="${c.ref}"[^>]*?)(?:/>|>[\\s\\S]*?</c>)`), (_, a) => { done = true; return `<c ${a.replace(/\s*\bt="[^"]*"/, "").trim()}><f>'${name}'!E${i + 5}</f><v>${total}</v></c>`; }));
      if (!done) throw new Error(`No encontré la celda ${c.ref} de ${c.sheet}`);
    }
  });
  for (const [path, xml] of xmlOf) await putText(out, path, xml);

  // Hoja nueva: de dónde sale cada cantidad, piso a piso.
  let styles = await textOf(out, "xl/styles.xml"); const fonts = +styles.match(/<fonts\s[^>]*?count="(\d+)"/)[1], xfs = [...styles.match(/<cellXfs[\s\S]*?<\/cellXfs>/)[0].matchAll(/<xf\s/g)].length;
  styles = styles.replace(/(<fonts\s[^>]*?count=")\d+/, `$1${fonts + 1}`).replace("</fonts>", `<font><b/><sz val="10"/></font></fonts>`).replace(/<cellXfs count="\d+"/, `<cellXfs count="${xfs + 2}"`).replace("</cellXfs>", `<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="4" fontId="${fonts}" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/></cellXfs>`);
  await putText(out, "xl/styles.xml", styles);
  const text = (c, r, v, s) => `<c r="${column(c)}${r}"${s ? ` s="${xfs + 1}"` : ""} t="inlineStr"><is><t xml:space="preserve">${toXml(v)}</t></is></c>`, num = (c, r, v, f, s = 0) => `<c r="${column(c)}${r}" s="${xfs + s}">${f ? `<f>${f}</f>` : ""}<v>${v}</v></c>`;
  const head = ["Ítem", "Actividad", "Und", "Cantidad anterior", "Cantidad del modelo", "Diferencia", ...floors, "Partidas del modelo que suma"];
  const lines = [`<row r="1">${text(0, 1, "Cantidades tomadas del modelo", 1)}</row>`, `<row r="2">${text(0, 2, note)}</row>`, `<row r="4">${head.map((h, i) => text(i, 4, h, 1)).join("")}</row>`, ...rows.map((r, i) => {
    const n = i + 5, a = r.activity, total = r.floors.reduce((t, v) => t + v, 0), old = a.before;
    return `<row r="${n}">${text(0, n, a.code)}${text(1, n, a.name)}${text(2, n, a.unit)}${old === undefined ? "" : num(3, n, old)}${num(4, n, total, `SUM(G${n}:${last}${n})`, 1)}${num(5, n, total - (old || 0), `E${n}-D${n}`)}${r.floors.map((v, k) => num(F + k, n, v)).join("")}${text(F + floors.length, n, r.from)}</row>`;
  })];
  let k = 1; while (out.has(`xl/worksheets/sheet${k}.xml`)) k++;
  await putText(out, `xl/worksheets/sheet${k}.xml`, `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0"><pane xSplit="2" ySplit="4" topLeftCell="C5" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="10" customWidth="1"/><col min="2" max="2" width="52" customWidth="1"/><col min="3" max="3" width="7" customWidth="1"/><col min="4" max="${F + floors.length}" width="14" customWidth="1"/><col min="${F + floors.length + 1}" max="${F + floors.length + 1}" width="90" customWidth="1"/></cols><sheetData>${lines.join("")}</sheetData></worksheet>`);
  const rel = await textOf(out, "xl/_rels/workbook.xml.rels"), id = `rIdModelo${k}`, sheetId = Math.max(...[...book.matchAll(/sheetId="(\d+)"/g)].map(m => +m[1])) + 1;
  await putText(out, "xl/_rels/workbook.xml.rels", rel.replace(/<Relationship\s[^>]*calcChain[^>]*>/, "").replace("</Relationships>", `<Relationship Id="${id}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${k}.xml"/></Relationships>`));
  await putText(out, "[Content_Types].xml", (await textOf(out, "[Content_Types].xml")).replace(/<Override\s[^>]*calcChain[^>]*>/, "").replace("</Types>", `<Override PartName="/xl/worksheets/sheet${k}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`));
  out.delete("xl/calcChain.xml");
  // Excel recalcula todo al abrir: los valores guardados de las demás fórmulas quedaron viejos.
  let next = book.replace("</sheets>", `<sheet name="${name}" sheetId="${sheetId}" r:id="${id}"/></sheets>`);
  next = /<calcPr\b/.test(next) ? next.replace(/<calcPr\b([^>]*?)\s*(\/?)>/, (_, a, z) => `<calcPr${a.replace(/\s*fullCalcOnLoad="[^"]*"/, "")} fullCalcOnLoad="1"${z}>`) : next.replace(/<\/definedNames>|<\/sheets>(?![\s\S]*<\/definedNames>)/, m => `${m}<calcPr fullCalcOnLoad="1"/>`);
  await putText(out, "xl/workbook.xml", next);
  return { blob: writeZip(out), sheet: name };
}
