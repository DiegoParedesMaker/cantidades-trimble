"use strict";
// Excavación de fundaciones. Depende de geometria.js. Metros y Z hacia arriba.

if (typeof module !== "undefined") Object.assign(globalThis, require("./geometria.js"));

const circle = d => Math.PI * d * d / 4;

// Parte recta y campana de una pieza de pila: { x, y, d, top, bottom, bell (m³ por debajo del cambio de sección) }
function pileShape(mesh, own) {
  const { x, y, d, from } = shaftShape(mesh), bottom = from ?? mesh.min[2];
  return { x, y, d: Math.round(d * 100) / 100, top: mesh.max[2], bottom, mesh, bell: from === undefined ? 0 : Math.max(0, own - (shaftOf(mesh)?.volume || 0) * facet(mesh)) };
}

// Reparte un volumen de campana entre franjas según lo que la forma 3D ocupa en cada una. from: cota donde empieza la campana.
function sliceBell(mesh, volume, from, zero, step, total) {
  const bottom = mesh.min[2], first = total ? 0 : Math.max(0, Math.floor((zero - from) / step + 1e-3)), last = total ? 1 : Math.max(first + 1, Math.ceil((zero - bottom) / step - 1e-3)), sums = new Array(last - first).fill(0);
  const edge = i => total ? [-Infinity, Infinity][i] : i === first ? -Infinity : i === last ? Infinity : i * step;      // profundidades
  rays(mesh, 4000, (x, y) => { const s = spans(mesh, x, y) || []; for (let i = 0; i < s.length; i += 2) for (let k = first; k < last; k++)
    sums[k - first] += Math.max(0, Math.min(s[i + 1], from, zero - edge(k)) - Math.max(s[i], zero - edge(k + 1))); });
  const all = sums.reduce((a, b) => a + b, 0);
  return sums.map((s, i) => {
    const k = first + i, a = total ? 0 : k * step, b = total ? zero - bottom : (k + 1) * step, lo = k === first ? zero - from : a, hi = k === last - 1 ? zero - bottom : b;
    const share = volume * (all > 0 ? s / all : (hi - lo) / (from - bottom));
    return { a, b, from: lo, to: hi, bell: true, concrete: share, volume: share };
  }).filter(s => s.volume > 1e-6);
}

const covers = (mesh, x, y, gap = 0) => x > mesh.min[0] - gap && x < mesh.max[0] + gap && y > mesh.min[1] - gap && y < mesh.max[1] + gap;

// items: [{ ref, kind, mesh, own, net, block }]. options: { ring (m), strip (m, 0 = total), extra (%), zero: (tope, x, y) => cota desde la que se mide cada pila; sin ella, su tope }
function excavation(items, options) {
  const { ring, strip, extra } = options, total = !(strip > 0);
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
    const start = Math.max(...p.parts.map(q => q.top)), zero = options.zero?.(start, main.x, main.y) ?? start, top = Math.min(zero, start);
    let bottom = Math.min(...p.parts.map(q => q.bottom));
    // El fuste llega hasta donde empieza la campana, se crucen un poco o quede una separación pequeña en el modelo.
    if (p.bells.length) bottom = Math.max(...p.bells.map(b => b.mesh.max[2]));
    const cuts = [...new Set([top, bottom, ...p.parts.flatMap(q => [q.top, q.bottom])])].filter(z => z <= top && z >= bottom).sort((a, b) => b - a);
    const runs = []; let d = main.d;       // tramos de un mismo diámetro, de arriba hacia abajo
    for (let i = 0; i + 1 < cuts.length; i++) {
      const z = (cuts[i] + cuts[i + 1]) / 2, here = p.parts.filter(q => q.top > z && q.bottom < z);
      if (here.length) d = Math.max(...here.map(q => q.d));
      runs.push({ from: zero - cuts[i], to: zero - cuts[i + 1], d });
    }
    const depth = Math.max(0, zero - bottom), strips = [];
    const step = total ? depth || 1 : strip;
    for (let k = 0; k * step < depth - 0.005; k++) {
      const a = k * step, b = a + step;
      for (const r of runs) {
        const lo = Math.max(a, r.from), hi = Math.min(b, r.to, depth);
        if (hi - lo < 0.0005) continue;
        const last = strips.at(-1), piece = { a, b, from: lo, to: hi, d: r.d, concrete: circle(r.d) * (hi - lo), volume: circle(r.d + 2 * ring) * (hi - lo) };
        if (last && last.a === a && Math.abs(last.d - r.d) < 0.005) { last.to = hi; last.concrete += piece.concrete; last.volume += piece.volume; } else strips.push(piece);
      }
    }
    for (const q of p.parts) if (q.bell > 0) strips.push(...sliceBell(q.mesh, q.bell, q.bottom, zero, strip, total));
    for (const b of p.bells) strips.push(...sliceBell(b.mesh, b.own || b.net || 0, b.mesh.max[2], zero, strip, total));
    const deepest = Math.min(bottom, ...p.parts.map(q => q.mesh.min[2]), ...p.bells.map(b => b.mesh.min[2]));
    // Criterio de presupuesto: pila y dado se cuentan completos; el cruce solo se informa.
    const capHeight = cap ? Math.max(0, Math.min(top, cap.mesh.max[2]) - cap.mesh.min[2]) : 0;
    return { refs: [...p.parts.map(q => q.ref), ...p.bells.map(b => b.ref)], main: main.ref, at: main, d: main.d, start, zero, depth: zero - deepest, strips, inCap: circle(main.d + 2 * ring) * capHeight,
      volume: strips.reduce((t, s) => t + s.volume, 0) };
  });

  const simple = items.filter(i => ["dado", "zapata", "vigacim", "losacim"].includes(i.kind) && (i.block || i.net) > 0).map(i => ({ ref: i.ref, kind: i.kind, element: i.block || i.net, volume: (i.block || i.net) * (1 + extra / 100) }));
  // Campanas que no quedaron bajo ninguna pila: también van, netas y en su profundidad, medida desde el tope de la pila más cercana.
  for (const l of loose) {
    const volume = l.own || l.net || 0, away = p => { const s = shaftShape(l.mesh), q = p.at; return Math.hypot(q.x - s.x, q.y - s.y); };
    const zero = l.mesh && [...result].sort((a, b) => away(a) - away(b))[0]?.zero;
    if (l.mesh && zero !== undefined) result.push({ refs: [l.ref], main: l.ref, loose: true, zero, depth: zero - l.mesh.min[2], strips: sliceBell(l.mesh, volume, l.mesh.max[2], zero, strip, total), inCap: 0, volume, at: shaftShape(l.mesh) });
    else simple.push({ ref: l.ref, kind: "campana", element: volume, volume });
  }
  return { piles: result, simple, loose: loose.length, unread: items.filter(i => i.kind === "pila" && !i.mesh).length };
}

if (typeof module !== "undefined") module.exports = { excavation };
