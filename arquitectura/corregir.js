"use strict";
// Copia de un IFC con los materiales que asignó la persona. Solo cambia las relaciones de material de esos elementos: lo demás queda byte por byte.
const MATERIALS = /^IFCMATERIAL(LAYERSETUSAGE|LAYERSET|LAYER|LIST|CONSTITUENTSET|CONSTITUENT|PROFILESETUSAGE|PROFILESET|PROFILE)?$/;
const latin = new TextDecoder("latin1"), bytesOf = s => Uint8Array.from(s, c => c.charCodeAt(0));

// Texto de STEP: comilla y barra dobles, y lo que no es ASCII como \X2\…\X0\.
const stepText = s => `'${s.replace(/\\/g, "\\\\").replace(/'/g, "''").replace(/[^ -~]+/g, t => `\\X2\\${Array.from({ length: t.length }, (_, i) => t.charCodeAt(i).toString(16).toUpperCase().padStart(4, "0")).join("")}\\X0\\`)}'`;
function stepValue(s) {
  let t = s.slice(1, -1).replace(/''/g, "'");
  if (/[\x80-\xff]/.test(t)) try { t = new TextDecoder("utf-8", { fatal: true }).decode(bytesOf(t)); } catch { /* ya era latin1 */ }
  const units = (hex, n) => hex.match(new RegExp(`.{${n}}`, "g")).map(h => String.fromCodePoint(parseInt(h, 16))).join("");
  return t.replace(/\\X2\\((?:[0-9A-F]{4})+)\\X0\\|\\X4\\((?:[0-9A-F]{8})+)\\X0\\|\\X\\([0-9A-F]{2})|\\S\\(.)|\\P[A-I]\\|\\\\/gi, (m, two, four, one, high) => two ? units(two, 4) : four ? units(four, 8) : one ? units(one, 2) : high ? String.fromCharCode(high.charCodeAt(0) + 128) : m === "\\\\" ? "\\" : "");
}
// Separa los argumentos de una instrucción sin partir textos ni listas.
function stepArgs(body) {
  const out = []; let depth = 0, from = 0;
  for (let i = 0; i < body.length; i++) {
    const c = body[i];
    if (c === "'") { i++; while (i < body.length && body[i] !== "'") i++; }
    else if (c === "(") depth++; else if (c === ")") depth--;
    else if (c === "," && !depth) { out.push(body.slice(from, i).trim()); from = i + 1; }
  }
  return [...out, body.slice(from).trim()];
}
const refsIn = s => [...s.replace(/'[^']*'/g, "").matchAll(/#(\d+)/g)].map(m => +m[1]);

// Recorre las instrucciones del archivo y entrega el número y los límites de cada una.
function scanStep(bytes, visit) {
  const n = bytes.length, HASH = 35, QUOTE = 39, SEMI = 59, SLASH = 47, STAR = 42;
  let i = 0, last = 0, end = -1;
  while (i < n) {
    while (i < n && bytes[i] <= 32) i++;
    if (bytes[i] === SLASH && bytes[i + 1] === STAR) { i += 2; while (i < n && !(bytes[i] === STAR && bytes[i + 1] === SLASH)) i++; i += 2; continue; }
    const start = i; let id = 0;
    if (bytes[i] === HASH) { i++; while (bytes[i] >= 48 && bytes[i] <= 57) id = id * 10 + bytes[i++] - 48; }
    while (i < n && bytes[i] !== SEMI) {
      if (bytes[i] === QUOTE) { i++; while (i < n && bytes[i] !== QUOTE) i++; }
      else if (bytes[i] === SLASH && bytes[i + 1] === STAR) { i += 2; while (i < n && !(bytes[i] === STAR && bytes[i + 1] === SLASH)) i++; i++; }
      i++;
    }
    if (i >= n) break;
    i++;
    if (id) { if (id > last) last = id; visit(id, start, i); }
    else if (last && end < 0 && /^ENDSEC/i.test(latin.decode(bytes.subarray(start, Math.min(i, start + 8))))) end = start;
  }
  return { last, end };
}

const GUID = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$";
const newGuid = () => { const r = crypto.getRandomValues(new Uint8Array(22)); return [...r].map((v, i) => GUID[v & (i ? 63 : 3)]).join(""); };

// targets: Map(número o GUID largo del elemento → Map(material actual, "" si no trae → material nuevo)).
function correctIfc(bytes, targets) {
  const family = new Map(), rels = [], found = new Map(), guided = [...targets.keys()].some(k => typeof k === "string"); const ifc4 = !/FILE_SCHEMA[^;]*IFC2X/i.test(latin.decode(bytes.subarray(0, 8192))); let owner = "$";
  const { last, end } = scanStep(bytes, (id, start, stop) => {
    if (targets.has(id)) found.set(id, targets.get(id));
    if (owner === "$" && found.has(id)) { const text = latin.decode(bytes.subarray(start, stop)); owner = stepArgs(text.slice(text.indexOf("(") + 1, text.lastIndexOf(")")))[1]; }
    // «=IFC» y las letras que siguen, sin convertir a texto cada línea.
    let p = start; while (bytes[p] !== 61) p++; p++; while (bytes[p] <= 32) p++;
    const m = bytes[p + 3] | 32, o = bytes[p + 4] | 32;
    if (guided && !found.has(id)) { let q = p; while (bytes[q] !== 40) q++; q++; while (bytes[q] <= 32) q++; if (bytes[q] === 39 && bytes[q + 23] === 39) { const t = targets.get(longGuid(latin.decode(bytes.subarray(q + 1, q + 23)))); if (t) found.set(id, t); } }
    if (!(m === 109 && o === 97) && !(m === 114 && o === 101)) return;   // MA… o RE…
    const head = latin.decode(bytes.subarray(p, Math.min(stop, p + 40))).toUpperCase().match(/^\w+/)[0];
    if (head !== "IFCRELASSOCIATESMATERIAL" && !MATERIALS.test(head)) return;
    const text = latin.decode(bytes.subarray(p, stop)), args = stepArgs(text.slice(text.indexOf("(") + 1, text.lastIndexOf(")")));
    if (head === "IFCRELASSOCIATESMATERIAL") { rels.push({ id, start, stop, args, list: refsIn(args[4]) }); owner = args[1]; } else { family.set(id, { head, args, start, stop }); }
  });
  if (end < 0) throw new Error("el IFC está incompleto y no se puede corregir");
  let next = last; const added = [], add = text => { added.push(`#${++next}=${text};`); return next; }, made = new Map();
  const material = name => { if (!made.has(name)) made.set(name, add(`IFCMATERIAL(${stepText(name)}${ifc4 ? ",$,$" : ""})`)); return made.get(name); };
  // Copia la composición (capas, uso, lista) cambiando solo el material pedido; si nada cambia, devuelve la misma.
  const copy = (id, swap, memo) => {
    if (memo.has(id)) return memo.get(id);
    const f = family.get(id); let out = id;
    if (f?.head === "IFCMATERIAL") { const name = f.args[0] === "$" ? "" : stepValue(f.args[0]), to = swap.get(blank(name) ? "" : cleanName(name)); if (to) out = material(to); }
    else if (f) {
      const args = f.args.map(a => a[0] === "'" ? a : a.replace(/#(\d+)/g, (r, n) => family.has(+n) ? `#${copy(+n, swap, memo)}` : r));
      if (f.head === "IFCMATERIALLAYER" && args[0] === "$" && swap.get("")) args[0] = `#${material(swap.get(""))}`;
      if (args.some((a, i) => a !== f.args[i])) {
        // Una capa pertenece a una sola composición: las que no cambian también se duplican.
        if (/SET$/.test(f.head)) for (const [i, a] of args.entries()) if (a[0] === "(") args[i] = a.replace(/#(\d+)/g, (r, n) => { const l = family.get(+n); return l ? `#${add(`${l.head}(${l.args.join(",")})`)}` : r; });
        out = add(`${f.head}(${args.join(",")})`);
      }
    }
    memo.set(id, out); return out;
  };
  const cuts = [], memos = new Map(), done = new Set(), seen = new Set(), relate = (list, to) => add(`IFCRELASSOCIATESMATERIAL('${newGuid()}',${owner},${stepText("Material asignado en el panel de cantidades")},$,(${list.map(n => `#${n}`).join(",")}),#${to})`);
  const memoOf = swap => { const k = JSON.stringify([...swap].sort()); if (!memos.has(k)) memos.set(k, new Map()); return memos.get(k); };
  for (const r of rels) {
    const from = refsIn(r.args[5])[0], groups = new Map(), stay = [];
    for (const n of r.list) {
      const swap = found.get(n), to = swap ? copy(from, swap, memoOf(swap)) : from;
      if (swap) seen.add(n);
      if (to === from) stay.push(n); else { groups.set(to, [...groups.get(to) || [], n]); done.add(n); }
    }
    if (!groups.size) continue;
    cuts.push({ start: r.start, stop: r.stop, text: stay.length ? `#${r.id}=IFCRELASSOCIATESMATERIAL(${[...r.args.slice(0, 4), `(${stay.map(n => `#${n}`).join(",")})`, r.args[5]].join(",")});` : "" });
    for (const [to, list] of groups) relate(list, to);
  }
  // Un «uso» de capas que ya nadie tiene no es válido: sale del archivo.
  const used = new Set(rels.filter(r => r.list.some(n => !done.has(n))).map(r => refsIn(r.args[5])[0]));
  for (const id of new Set(rels.map(r => refsIn(r.args[5])[0]))) { const f = family.get(id); if (f && /USAGE$/.test(f.head) && !used.has(id)) cuts.push({ start: f.start, stop: f.stop, text: "" }); }
  // Los que no tenían ninguna relación de material.
  const orphans = Map.groupBy([...found].filter(([n]) => !seen.has(n)), ([, swap]) => swap.get("") || [...swap.values()][0]);
  for (const [name, list] of orphans) { relate(list.map(([n]) => n), material(name)); for (const [n] of list) done.add(n); }
  const parts = []; let at = 0;
  for (const c of cuts.sort((a, b) => a.start - b.start)) { parts.push(bytes.subarray(at, c.start), bytesOf(c.text)); at = c.stop; }
  parts.push(bytes.subarray(at, end), bytesOf(added.map(l => `${l}\n`).join("")), bytes.subarray(end));
  return { parts, changed: done.size, missed: targets.size - done.size };
}
