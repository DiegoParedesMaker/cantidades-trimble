"use strict";
// Acero por tenores y m² construidos. Depende de calculo.js y geometria.js.

if (typeof module !== "undefined") Object.assign(globalThis, require("./calculo.js"), require("./geometria.js"));

const DECK = ["losa", "vigueta", "viga"];  // la losa manda: lo que queda debajo de ella no suma área
const SAME_LEVEL = 0.3;                    // diferencia máxima entre caras superiores de una viga y una losa del mismo nivel
const OTHER_LEVEL = 1.5;                   // con más diferencia son placas distintas aunque coincidan en planta

// items: [{ kind, mesh, area }]. m² en planta que aporta cada losa o viga, sin repetir lo que ya cubre otra del mismo nivel.
function builtAreas(items) {
  const work = items.map((it, index) => ({ ...it, index, rank: DECK.indexOf(it.kind) })).filter(i => i.rank >= 0), out = new Array(items.length);
  const slabs = work.filter(i => i.rank === 0 && i.mesh), top = i => i.mesh.max[2];
  for (const a of work) {
    if (!a.mesh) { out[a.index] = a.rank === 0 ? a.area || 0 : 0; continue; }
    if (a.rank > 0 && !slabs.some(s => Math.abs(top(s) - top(a)) <= SAME_LEVEL)) { out[a.index] = 0; continue; }
    const over = work.filter(b => b.mesh && b !== a && (b.rank < a.rank || (b.rank === a.rank && b.index < a.index)) && out[b.index] !== 0 && Math.abs(top(a) - top(b)) < OTHER_LEVEL
      && [0, 1].every(k => a.mesh.min[k] < b.mesh.max[k] && b.mesh.min[k] < a.mesh.max[k]));
    const hit = (m, x, y) => { const s = spans(m, x, y); return s === null || s.length > 0; };
    let own = 0, free = 0;
    const cell = rays(a.mesh, 4000, (x, y) => { if (hit(a.mesh, x, y)) { own++; if (!over.some(b => hit(b.mesh, x, y))) free++; } });
    // El área exacta de la malla, salvo que venga por capas superpuestas o abierta.
    const area = Math.abs(a.mesh.flat - own * cell) < 0.02 * own * cell ? a.mesh.flat : own * cell;
    out[a.index] = own ? area * free / own : 0;
  }
  return out;
}

// La losa y todo lo que se le carga en el tenor de concreto del piso.
const FLOOR_CONCRETE = [...DECK, "nudo"];

// Nivel base: donde hay fundaciones. No cuenta como construido, salvo que el usuario lo marque.
const baseFloors = elements => new Set(elements.filter(e => KINDS[e.kind].group === KINDS.dado.group).map(e => e.floor));

// Medida a la que se aplica el tenor: m³, o m² de una cara en muros si así lo eligió el usuario. Los nudos llevan el tenor de columnas si no tienen uno.
const steelBase = byArea => e => e.kind === "muro" && byArea ? e.area : e.volume;
const rateOf = (rates, kind) => rates[kind] ?? (kind === "nudo" ? rates.columna : undefined);

// rates: { tipo: kg/m³ }, soft: kg/m² de no estructurales, counted: piso => true si es construido
function steel(elements, rates, soft, counted, byArea) {
  const own = elements.filter(e => !KINDS[e.kind].noTotal && KINDS[e.kind].measures.includes("V")), sum = (l, f) => l.reduce((t, e) => t + (f(e) || 0), 0);
  const base = steelBase(byArea), kg = e => (base(e) || 0) * (rateOf(rates, e.kind) || 0);
  const kinds = Object.keys(KINDS).map(kind => ({ kind, elements: own.filter(e => e.kind === kind) })).filter(k => k.elements.length)
    .map(k => ({ ...k, base: sum(k.elements, base), unit: k.kind === "muro" && byArea ? "m²" : "m³", rate: rateOf(rates, k.kind), kg: sum(k.elements, kg) }));
  const floors = [...Map.groupBy(own, e => e.floor)].sort((a, b) => floorOrder(elements)(a[0], b[0])).map(([floor, list]) => {
    const deck = list.filter(e => FLOOR_CONCRETE.includes(e.kind)), slab = sum(deck.filter(e => e.kind === "losa"), e => e.built), beam = sum(deck.filter(e => e.kind !== "losa" && e.kind !== "nudo"), e => e.built), area = slab + beam, isBuilt = area > 0 && counted(floor);
    return { floor, deck, slab, beam, area, counted: isBuilt, volume: sum(deck, e => e.volume), kg: sum(list, kg), soft: isBuilt ? area * (soft || 0) : 0 };
  });
  const area = sum(floors.filter(f => f.counted), f => f.area), structural = sum(kinds, k => k.kg), softKg = sum(floors, f => f.soft), foundation = sum(kinds.filter(k => KINDS[k.kind].group === KINDS.dado.group), k => k.kg);
  return { kinds, floors, area, volume: sum(floors.filter(f => f.counted), f => f.volume), structural, soft: softKg, foundation, total: structural + softKg };
}

if (typeof module !== "undefined") module.exports = { steelBase, rateOf, FLOOR_CONCRETE, builtAreas, baseFloors, steel };
