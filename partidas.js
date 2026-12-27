"use strict";
// Partidas de estructura para el presupuesto y a qué actividad va cada una. Depende de calculo.js.

if (typeof module !== "undefined") Object.assign(globalThis, require("./calculo.js"));

const UNITS = { m3: "Volumen", m2: "Área", m: "Longitud", kg: "Peso", und: "Unidades", form: "Formaleta" }, SYMBOL = { m3: "m³", m2: "m²", m: "m", kg: "kg", und: "und", form: "m²" };
const amount = (lines, unit) => lines.reduce((t, l) => t + (l[unit] || 0), 0);

// EQUIVALENCIAS: para ajustar una propuesta basta cambiar esta tabla.
// Cada partida prueba sus reglas en orden. Regla: [lo que dice la actividad, lo que no debe decir, unidad si solo sirve en esa].
const BASE = /VIGA.*(FUNDACI|CIMENT|AMARRE)/, ONGRADE = /LOSETA|CONTRAPISO|(LOSA|PLACA).*(CIMENT|FUNDACI|CONTACTO|PISO)/, DECKS = /\bLOSA|\bPLACA|ENTREPISO/, DIG = /\bEXC/, PILE = /\bPILAS?\b|PILOTE|CAISSON/;
const TOPICS = {
  excpila:   { name: "Excavación de pilas", main: "m3", rules: [[/\bEXC\w*.*(PILA|PILOTE|CAISSON|CIMENTACI)/, /VIGA|DADO|ZAPATA/]] },
  excdado:   { name: "Excavación de dados", main: "m3", rules: [[/\bEXC\w*.*(DADO|CABEZAL)/], [/\bEXC\w*.*(VIGA|ZAPATA|FUNDACI)/, PILE]] },
  exczapata: { name: "Excavación de zapatas", main: "m3", rules: [[/\bEXC\w*.*ZAPATA/], [/\bEXC\w*.*(DADO|VIGA|FUNDACI)/, PILE]] },
  excvigacim: { name: "Excavación de vigas de cimentación", main: "m3", rules: [[/\bEXC\w*.*VIGA/], [/\bEXC\w*.*(DADO|ZAPATA|FUNDACI)/, PILE]] },
  exclosacim: { name: "Excavación de losas de cimentación", main: "m3", rules: [[/\bEXC\w*.*(LOSA|PLACA)/]] },
  transporte: { name: "Transporte de toda la excavación, sin expansión", main: "m3", rules: [[/TRANSPORTE/]] },
  botada:    { name: "Botada de toda la excavación, sin expansión", main: "m3", rules: [[/BOTADA|\bRETIRO|DISPOSICION/]] },
  anillo:    { name: "Anillos de pilas", main: "m2", rules: [[/ANILLO/]] },
  solado:    { name: "Solados de fundaciones", main: "m2", rules: [[/SOLADO|CONCRETO (DE )?(LIMPIEZA|POBRE)/]] },
  cabezote:  { name: "Cabezotes de pilas", main: "m3", rules: [[/CABEZOTE/, DIG], [PILE, /ANILLO|\bEXC/]] },
  pila:      { name: "Pilas", main: "m3", rules: [[PILE, /ANILLO|CABEZ|CAMPANA|\bEXC/]] },
  campana:   { name: "Campanas", main: "m3", rules: [[/CAMPANA/, DIG], [PILE, /ANILLO|CABEZ|\bEXC/]] },
  dado:      { name: "Dados y cabezales", main: "m3", rules: [[/\bDADO|CABEZAL|ENCEPADO/, /\bEXC|SOLADO/]] },
  zapata:    { name: "Zapatas", main: "m3", rules: [[/ZAPATA/, /\bEXC|SOLADO/]] },
  vigacim:   { name: "Vigas de cimentación", main: "m3", rules: [[BASE, /\bEXC|SOLADO/]] },
  losacim:   { name: "Contrapiso y losas de cimentación", main: "m2", rules: [[ONGRADE, DIG]] },
  columna:   { name: "Columnas", main: "m3", rules: [[/COLUMNA/]] },
  muro:      { name: "Muros y pantallas", main: "m2", rules: [[/\bMUROS?\b|PANTALLA/]] },
  // Las vigas que hacen parte de la placa van en su área si la placa se paga por m².
  vigalosa:  { name: "Vigas y viguetas de la losa", main: "m2", rules: [[DECKS, ONGRADE, "m2"], [/\bVIGA/, BASE], [DECKS, ONGRADE]] },
  vigaaerea: { name: "Vigas fuera de la losa", main: "m3", rules: [[/\bVIGA/, BASE]] },
  losa:      { name: "Losas", main: "m2", rules: [[DECKS, ONGRADE]] },
  nudo:      { name: "Nudos de columna", main: "m3", rules: [[/\bNUDO/], [DECKS, ONGRADE, "m3"]] },
  escalera:  { name: "Escaleras y rampas", main: "m3", rules: [[/ESCALERA|\bRAMPA/]] },
  metal:     { name: "Complementos metálicos", main: "kg", rules: [[/ESTRUCT\w* METALICA|PERFILERIA METALICA/, undefined, "kg"]] },
  aceropila: { name: "Acero de pilas y campanas", main: "kg", steel: ["pila", "campana"], rules: [[PILE, undefined, "kg"], [/FUNDACI|CIMENT/, undefined, "kg"]] },
  acerobase: { name: "Acero de dados, zapatas y vigas de cimentación", main: "kg", steel: ["dado", "zapata", "vigacim"], rules: [[/FUNDACI|CIMENT|\bDADO|ZAPATA/, undefined, "kg"]] },
  acerocontra: { name: "Acero de contrapiso y losas de cimentación", main: "kg", steel: ["losacim"], rules: [[ONGRADE, undefined, "kg"], [/MALLA/, undefined, "kg"], [/FUNDACI|CIMENT/, undefined, "kg"]] },
  acerocolumna: { name: "Acero de columnas y nudos", main: "kg", steel: ["columna", "nudo"], rules: [[/COLUMNA/, undefined, "kg"]] },
  aceromuro: { name: "Acero de muros", main: "kg", steel: ["muro"], rules: [[/\bMUROS?\b|PANTALLA/, undefined, "kg"]] },
  aceroviga: { name: "Acero de vigas y viguetas", main: "kg", steel: ["viga", "vigueta"], rules: [[/\bVIGA/, BASE, "kg"], [DECKS, /MALLA/, "kg"]] },
  acerolosa: { name: "Acero de losas", main: "kg", steel: ["losa"], rules: [[DECKS, /MALLA/, "kg"], [DECKS, undefined, "kg"]] },
  aceroescalera: { name: "Acero de escaleras", main: "kg", steel: ["escalera"], rules: [[/ESCALERA/, undefined, "kg"]] },
  acerosuave: { name: "Acero de elementos no estructurales", main: "kg", rules: [[/NO ESTRUCTURAL|\bE N E\b/, undefined, "kg"]] }
};
// Trabajos que no son la partida misma, y capítulos donde una palabra igual habla de otra cosa.
const HANDMADE = /PULID|PRUEBA|REEMPLAZO|NIVELACI|SUPERBOARD|RESANE|JUNTA|CURADO|IMPERMEAB|MECANICA|DEMOLICI|DINTEL|ANTEPECHO/;
const OWN_CHAPTER = /EXCAV|LLENO|TIERRA|CIMENT|FUNDACI|ESTRUCTUR|CONCRETO|PLACA|LOSA|ACERO/;
const inStructure = a => !a.chapter || OWN_CHAPTER.test(words(a.chapter));
const numbers = s => plain(s).replace(/(\d),(\d)/g, "$1.$2");
const askedStrip = s => { const m = numbers(s).match(/(\d+(?:\.\d+)?)\s*M?\s*(?:-|–|\bA\b)\s*(\d+(?:\.\d+)?)\s*M\b/); return m && [+m[1], +m[2]]; };
// «e=0.20 m», «e = 10 cm», «e=0.12 a 0.15 m», en metros.
const askedThickness = s => { const m = numbers(s).match(/\bE\s*=\s*(\d+(?:\.\d+)?)(?:\s*A\s*(\d+(?:\.\d+)?))?\s*(CM|M)\b/); if (!m) return undefined; const k = m[3] === "CM" ? 0.01 : 1; return [m[1] * k, (m[2] ?? m[1]) * k]; };
const askedStrength = s => { const m = numbers(s).match(/(\d+(?:\.\d+)?)\s*(PSI|MPA|KG\s*\/\s*CM)/); return m && (m[2] === "PSI" ? m[1] / 145 : m[2] === "MPA" ? +m[1] : m[1] / 10); };
const PLAIN_WORD = /^(DE|EN|LA|EL|LOS|LAS|CON|Y|M|CM|MPA|PSI|FC|CONCRETO|ESTRUCTURAL|MURO|MUROS|LOSA|ESCALERA|ESCALERAS|BASICO|SUELO|IN|SITU|E)$/;
const tokens = s => new Set(words(s).split(" ").filter(w => w.length > 2 && !/\d/.test(w) && !PLAIN_WORD.test(w)).map(w => w.replace(/E?S$/, "").slice(0, 7)));

// Partidas del modelo: [{ key, topic, name, t, strength, strip, lines: [{ e, floor, m3, m2, m, kg, und, form }] }].
// data: { elements, piles, simple, ring, strip (m, 0 = total), flat: e => m² en planta, counted: piso => construido, steelOf: e => kg o undefined, soft: kg/m² }
function takeoff({ elements, piles, simple, ring, strip, flat, counted, steelOf, soft }) {
  const out = new Map(), sum = (l, f) => l.reduce((t, x) => t + f(x), 0);
  const put = (topic, detail, line, extra = {}) => { const id = `${topic}|${words(detail)}`; if (!out.has(id)) out.set(id, { key: id, topic, name: TOPICS[topic].name + (detail ? ` · ${detail}` : ""), detail, lines: [], ...extra }); out.get(id).lines.push(line); };
  const spoil = (at, m3) => { for (const t of ["transporte", "botada"]) put(t, "", { ...at, m3 }); };
  for (const p of piles) {
    const at = { e: p.main, refs: p.refs, floor: p.main.floor }, cm = n => String(+n.toFixed(2)).replace(".", ",");
    for (const [a, own] of Map.groupBy(p.strips, s => strip ? s.a : 0)) put("excpila", strip ? `de ${cm(a)} a ${cm(own[0].b)} m` : "", { ...at, m3: sum(own, s => s.volume), und: 1 }, { strip: strip ? [a, own[0].b] : undefined });
    spoil(at, p.volume);
    const shaft = p.strips.filter(s => !s.bell);
    if (ring > 0 && shaft.length) put("anillo", "", { ...at, m2: sum(shaft, s => Math.PI * (s.d + ring) * (s.to - s.from)), m3: sum(shaft, s => Math.PI * (s.d + ring) * ring * (s.to - s.from)), m: sum(shaft, s => s.to - s.from), und: 1 }, { t: ring });
  }
  for (const s of simple) { const at = { e: s.ref, floor: s.ref.floor }; put(`exc${s.kind}`, "", { ...at, m3: s.volume, und: 1 }); spoil(at, s.volume); }
  for (const e of elements) {
    const base = { e, floor: e.floor, und: 1, m: e.length, m3: e.volume, form: e.form }, noTotal = KINDS[e.kind].noTotal, mark = { strength: e.strength };
    if (["dado", "zapata", "vigacim"].includes(e.kind) && flat(e) > 0) put("solado", KINDS[e.kind].name, { e, floor: e.floor, m2: flat(e) });
    if (e.kind === "complemento") { if (e.weight > 0) put("metal", e.type, { ...base, kg: e.weight }); continue; }
    if (noTotal) continue;
    const by = e.strength ? e.material : "", deck = counted(e.floor) ? e.built || 0 : 0;
    if (e.kind === "pila" && !e.inner && /CABEZ/.test(plain(e.type))) put("cabezote", by, base, mark);
    else if (e.kind === "viga" || e.kind === "vigueta") put(e.built > 0 ? "vigalosa" : "vigaaerea", by, { ...base, m2: deck }, mark);
    else if (["muro", "losa", "losacim", "escalera"].includes(e.kind)) put(e.kind, [e.type, by].filter(Boolean).join(" · "), { ...base, m2: e.kind === "losa" ? deck : e.area }, { ...mark, t: e.thickness, type: e.type });
    else put(e.kind, by, base, mark);
    const kg = steelOf(e), [steel] = Object.entries(TOPICS).find(([, t]) => t.steel?.includes(e.kind)) || [];
    if (steel && kg > 0) put(steel, "", { e, floor: e.floor, kg });
    if (soft > 0 && deck > 0) put("acerosuave", "", { e, floor: e.floor, kg: deck * soft });
  }
  return [...out.values()].sort((a, b) => Object.keys(TOPICS).indexOf(a.topic) - Object.keys(TOPICS).indexOf(b.topic) || (a.strip?.[0] ?? 0) - (b.strip?.[0] ?? 0) || a.name.localeCompare(b.name, "es", { numeric: true }));
}

// learned: lo que el usuario corrigió antes, partida → nombre de la actividad. Devuelve partida → { id, sure }.
function matchActivities(activities, concepts, learned = {}) {
  const out = new Map(), pool = activities.filter(a => a.measure && inStructure(a) && !HANDMADE.test(words(a.name)));
  for (const c of concepts) {
    if (Object.hasOwn(learned, c.key)) { const a = activities.find(a => words(a.name) === learned[c.key]); if (a || !learned[c.key]) { out.set(c.key, { id: a?.id, sure: true }); continue; } }
    const steel = TOPICS[c.topic].main === "kg";
    let rivals = [];
    for (const [yes, no, unit] of TOPICS[c.topic].rules) {
      rivals = pool.filter(a => (a.measure === "kg") === steel && (!unit || a.measure === unit) && yes.test(words(a.name)) && !no?.test(words(a.name)));
      if (c.topic === "excpila") rivals = rivals.filter(a => { const r = askedStrip(a.name); return !r || (!!c.strip && Math.abs(r[0] - c.strip[0]) < 0.01 && Math.abs(r[1] - c.strip[1]) < 0.01); });
      if (rivals.length) break;
    }
    const mine = tokens(c.type || ""), all = rivals.map(a => {
      const t = askedThickness(a.name), f = askedStrength(a.name), named = [...tokens(a.name)].filter(w => mine.has(w)).length, thin = t && c.t > 0 && c.topic !== "anillo";
      const off = !!thin && (c.t < t[0] - 0.006 || c.t > t[1] + 0.006), weak = !!f && c.strength > 0 && Math.abs(f - c.strength) > 1.5;
      return { a, off, s: named + (thin ? off ? -2 : 1 : 0) + (f && c.strength > 0 ? weak ? -0.5 : 0.5 : 0) - (/EXTERIOR/.test(words(a.name)) && !mine.has("EXTERIO") ? 0.4 : 0) };
    }).sort((x, y) => y.s - x.s), [best, next] = all;
    // Si el espesor no coincide con ninguna, no se inventa: la persona escoge.
    const lost = !best || (best.off && ["muro", "losacim"].includes(c.topic));
    out.set(c.key, lost ? { sure: false } : { id: best.a.id, sure: !best.off && c.topic !== "vigaaerea" && (!next || best.s > next.s) });
  }
  return out;
}

if (typeof module !== "undefined") module.exports = { takeoff, matchActivities, amount, askedStrength, inStructure, TOPICS, UNITS, SYMBOL };
