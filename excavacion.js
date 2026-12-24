"use strict";
// Excavación de fundaciones. Depende de geometria.js. Metros y Z hacia arriba.

if (typeof module !== "undefined") Object.assign(globalThis, require("./geometria.js"));

const circle = d => Math.PI * d * d / 4;

// Parte recta y campana de una pieza de pila: { x, y, d, top, bottom, bell (m³ por debajo del cambio de sección) }
function pileShape(mesh, own) {
  const { x, y, d, from } = shaftShape(mesh), bottom = from ?? mesh.min[2];
  return { x, y, d: Math.round(d * 100) / 100, top: mesh.max[2], bottom, bell: from === undefined ? 0 : Math.max(0, own - (shaftOf(mesh)?.volume || 0)) };
}

const covers = (mesh, x, y, gap = 0) => x > mesh.min[0] - gap && x < mesh.max[0] + gap && y > mesh.min[1] - gap && y < mesh.max[1] + gap;

// items: [{ ref, kind, mesh, own, net, block }]. options: { ring (m), strip (m, 0 = total), extra (%) }
function excavation(items, options) {
  const { ring, strip, extra } = options;
  // Cabezote y fuste sobre el mismo eje forman una sola pila.
  const piles = [];
  for (const it of items.filter(i => i.kind === "pila" && i.mesh)) {
    const s = pileShape(it.mesh, it.own), same = piles.filter(p => p.parts.some(q => Math.hypot(q.x - s.x, q.y - s.y) < 0.3 * Math.max(q.d, s.d)));
    const pile = { parts: [{ ...s, ref: it.ref }], bells: [] };
    for (const p of same) { pile.parts.push(...p.parts); piles.splice(piles.indexOf(p), 1); }
    piles.push(pile);
  }
  const loose = [];
  for (const it of items.filter(i => i.kind === "campana")) {
    // La boca de la campana va bajo su fuste, aunque la base sea excéntrica y quede debajo de otra pila.
    const mouth = it.mesh && shaftShape(it.mesh);
    const near = it.mesh && piles.map(p => ({ p, gap: Math.min(...p.parts.map(q => q.bottom)) - it.mesh.max[2], away: Math.min(...p.parts.map(q => Math.hypot(q.x - mouth.x, q.y - mouth.y))) }))
      .filter(c => Math.abs(c.gap) < 1 && (c.away < mouth.d / 2 || c.p.parts.some(q => covers(it.mesh, q.x, q.y)))).sort((a, b) => a.away - b.away)[0];
    if (near) near.p.bells.push(it); else loose.push(it);
  }
  const caps = items.filter(i => i.kind === "dado" && i.mesh);

  const result = piles.map(p => {
    const main = p.parts.reduce((a, b) => b.top - b.bottom > a.top - a.bottom ? b : a);
    const cap = caps.find(c => covers(c.mesh, main.x, main.y) && c.mesh.min[2] < Math.max(...p.parts.map(q => q.top)) + 0.05 && c.mesh.max[2] > Math.min(...p.parts.map(q => q.bottom)));
    const top = Math.max(...p.parts.map(q => q.top));
    let bottom = Math.min(...p.parts.map(q => q.bottom));
    // El fuste llega hasta donde empieza la campana, se crucen un poco o quede una separación pequeña en el modelo.
    if (p.bells.length) bottom = Math.max(...p.bells.map(b => b.mesh.max[2]));
    const cuts = [...new Set([top, bottom, ...p.parts.flatMap(q => [q.top, q.bottom])])].filter(z => z <= top && z >= bottom).sort((a, b) => b - a);
    const runs = []; let d = main.d;       // tramos de un mismo diámetro, de arriba hacia abajo
    for (let i = 0; i + 1 < cuts.length; i++) {
      const z = (cuts[i] + cuts[i + 1]) / 2, here = p.parts.filter(q => q.top > z && q.bottom < z);
      if (here.length) d = Math.max(...here.map(q => q.d));
      runs.push({ from: top - cuts[i], to: top - cuts[i + 1], d });
    }
    const depth = Math.max(0, top - bottom), strips = [];
    const step = strip > 0 ? strip : depth || 1;
    for (let a = 0; a < depth - 0.005; a += step) {
      const b = strip > 0 ? a + step : depth;
      for (const r of runs) {
        const lo = Math.max(a, r.from), hi = Math.min(b, r.to, depth);
        if (hi - lo < 0.0005) continue;
        const last = strips.at(-1), piece = { a, b, from: lo, to: hi, d: r.d, concrete: circle(r.d) * (hi - lo), volume: circle(r.d + 2 * ring) * (hi - lo) };
        if (last && last.a === a && Math.abs(last.d - r.d) < 0.005) { last.to = hi; last.concrete += piece.concrete; last.volume += piece.volume; } else strips.push(piece);
      }
    }
    const bell = p.parts.reduce((t, q) => t + q.bell, 0) + p.bells.reduce((t, b) => t + (b.own || b.net || 0), 0);
    // Criterio de presupuesto: pila y dado se cuentan completos; el cruce solo se informa.
    const capHeight = cap ? Math.max(0, Math.min(top, cap.mesh.max[2]) - cap.mesh.min[2]) : 0;
    return { refs: [...p.parts.map(q => q.ref), ...p.bells.map(b => b.ref)], main: main.ref, d: main.d, depth, strips, bell, inCap: circle(main.d + 2 * ring) * capHeight,
      volume: strips.reduce((t, s) => t + s.volume, 0) + bell };
  });

  const simple = items.filter(i => ["dado", "zapata", "vigacim", "losacim"].includes(i.kind) && (i.block || i.net) > 0).map(i => ({ ref: i.ref, kind: i.kind, element: i.block || i.net, volume: (i.block || i.net) * (1 + extra / 100) }));
  // Campanas que no quedaron bajo ninguna pila: también van, netas.
  for (const l of loose) simple.push({ ref: l.ref, kind: "campana", element: l.own || l.net || 0, volume: l.own || l.net || 0 });
  return { piles: result, simple, loose: loose.length, unread: items.filter(i => i.kind === "pila" && !i.mesh).length };
}

if (typeof module !== "undefined") module.exports = { excavation };
