"use strict";
// Nudos columna–losa: hasta dónde llega la columna, qué vigas le llegan y cuánto concreto del entrepiso queda en la zona del nudo.
// Depende de geometria.js. Metros y Z hacia arriba.

if (typeof module !== "undefined") Object.assign(globalThis, require("./geometria.js"));

const REACH = 0.6;                         // NSR-10 C.10.12.2: el concreto de la columna se extiende 600 mm dentro de la losa
const FLOOR_GAP = 1;                       // vigas y losas con caras superiores a menos de esta distancia son del mismo entrepiso
const isDeck = kind => kind === "losa" || kind === "viga" || kind === "vigueta";
const clip = (s, lo, hi) => { let t = 0; for (let i = 0; i < s.length; i += 2) t += Math.max(0, Math.min(s[i + 1], hi) - Math.max(s[i], lo)); return t; };

// Planta de una columna o muro: ejes propios, centro y medidas en cada eje.
function planOf(m) {
  return m.plan ??= (() => {
    const [ux, uy] = sideAxis(m) || [1, 0], lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
    for (let i = 0; i < m.t.length; i += 3) [m.t[i] * ux + m.t[i + 1] * uy, m.t[i + 1] * ux - m.t[i] * uy].forEach((v, k) => { lo[k] = Math.min(lo[k], v); hi[k] = Math.max(hi[k], v); });
    const u = (lo[0] + hi[0]) / 2, v = (lo[1] + hi[1]) / 2;
    return { ux, uy, x: u * ux - v * uy, y: u * uy + v * ux, a: hi[0] - lo[0], b: hi[1] - lo[1] };
  })();
}

// items: [{ kind, mesh, floor, loose (losa de la que solo se conoce la caja) }]. Un nudo por cada entrepiso que toca una columna:
// { column, decks, top, soffit, lo, hi (tramo de la columna dentro del entrepiso), floor, core, faces: [{ beams, near, spill, off }], ring, sides }
function joints(items) {
  const decks = items.map((it, index) => ({ ...it, index })).filter(i => i.mesh && isDeck(i.kind)), out = [];
  items.forEach((col, column) => {
    if (col.kind !== "columna" || !col.mesh) return;
    const m = col.mesh, p = planOf(m), [bottom, top] = [m.min[2], m.max[2]];
    const at = (s, t) => [p.x + s * p.ux - t * p.uy, p.y + s * p.uy + t * p.ux];
    // Contacto real: la caja de una viga diagonal puede tocar la columna sin que la viga llegue.
    const touching = decks.filter(d => near(m, d.mesh, 0.03)).map(d => {
      const zs = [];
      for (let i = 0; i <= 12; i++) for (let j = 0; j <= 12; j++) { const s = spans(d.mesh, ...at((i / 12 - 0.5) * (p.a + 0.05), (j / 12 - 0.5) * (p.b + 0.05))) || NONE; if (s.length) zs.push(s[0], s.at(-1)); }
      return zs.length && { ...d, low: Math.min(...zs), high: Math.max(...zs) };
    }).filter(Boolean).sort((a, b) => b.high - a.high)
      // De una losa sin forma exacta solo se conoce la caja: cuenta donde alguna viga confirma que llega hasta la columna.
      .filter((d, _, all) => !d.loose || all.some(b => !b.loose && Math.abs(b.high - d.high) < FLOOR_GAP));
    const levels = [];
    for (const d of touching) { const l = levels.at(-1); if (l && l[0].high - d.high < FLOOR_GAP) l.push(d); else levels.push([d]); }
    for (const own of levels) {
      const level = own[0].high, slab = own.find(d => d.kind === "losa"), soffit = Math.min(...own.map(d => d.low));
      // El entrepiso donde nace la columna es el nudo de la columna de abajo. Una viga suelta a media altura no es entrepiso.
      if (level < bottom + Math.min(1.5, (top - bottom) / 2) || (!slab && Math.abs(level - top) > FLOOR_GAP)) continue;
      const height = level - soffit, faces = [], reached = [], beams = own.filter(d => d.kind !== "losa");
      for (const [dx, dy, half, wide] of [[1, 0, p.a / 2, p.b / 2], [-1, 0, p.a / 2, p.b / 2], [0, 1, p.b / 2, p.a / 2], [0, -1, p.b / 2, p.a / 2]]) {
        // Cada viga se asigna a las caras hacia las que corre.
        const mine = beams.filter(d => { const axis = sideAxis(d.mesh), n = [dx * p.ux - dy * p.uy, dx * p.uy + dy * p.ux]; return axis && Math.abs(axis[0] * n[0] + axis[1] * n[1]) > 0.71; });
        const step = 0.05, thin = 0.01, face = { beams: new Set(), near: 0, spill: 0, off: 0 };
        let weight = 0, shift = 0;
        if (mine.length) for (let s = step / 2; s < REACH + height; s += step) for (let t = -wide - REACH + thin / 2; t < wide + REACH; t += thin) {
          const q = at(dx * (half + s) - dy * t, dy * (half + s) + dx * t), lists = mine.map(d => { const z = spans(d.mesh, ...q) || NONE; if (z.length) face.beams.add(d); return z; }).filter(z => z.length);
          if (!lists.length) continue;
          // Más allá de 60 cm el concreto se riega a 45°: a cada distancia solo ocupa lo que queda bajo esa pendiente.
          const v = common([soffit, Math.min(level, level - (s - REACH))], lists) * step * thin;
          if (s < REACH) { face.near += v; weight += v; shift += v * t; } else face.spill += v;
        }
        if (face.near > 0.002) reached.push([dx, dy]);
        if (face.near > 0.002) faces.push({ ...face, beams: [...face.beams].map(d => d.index), off: Math.abs(shift / weight), width: 2 * wide });
      }
      // Todo el entrepiso a menos de 60 cm de la columna. Lo que no es de las vigas que le llegan es la loseta.
      let ring = 0; const cell = 0.025, sides = [0, 0, 0, 0], lines = [0, 0, 0, 0], nx = Math.ceil((p.a + 2 * REACH) / cell), ny = Math.ceil((p.b + 2 * REACH) / cell), cx = (p.a + 2 * REACH) / nx, cy = (p.b + 2 * REACH) / ny;
      for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) {
        const s = (i + 0.5003) * cx - p.a / 2 - REACH, t = (j + 0.4996) * cy - p.b / 2 - REACH;
        if (Math.abs(s) < p.a / 2 && Math.abs(t) < p.b / 2) continue;
        // Con una losa sin forma exacta, la loseta existe entre las caras a las que llegan vigas.
        const has = (dx, dy) => reached.some(r => r[0] === dx && r[1] === dy), solid = !slab?.loose || ((Math.abs(s) < p.a / 2 || has(Math.sign(s), 0)) && (Math.abs(t) < p.b / 2 || has(0, Math.sign(t))));
        const v = common([soffit, level], own.filter(d => solid || !d.loose).map(d => spans(d.mesh, ...at(s, t)) || NONE).filter(z => z.length));
        ring += v * cx * cy;
        const k = Math.abs(t) < p.b / 2 ? (s > 0 ? 0 : 1) : Math.abs(s) < p.a / 2 ? (t > 0 ? 2 : 3) : -1;
        if (k >= 0) { lines[k]++; if (v > 0) sides[k]++; }
      }
      const lo = Math.max(bottom, soffit), hi = Math.min(top, level), section = m.volume / (top - bottom);
      out.push({ column, decks: own.map(d => d.index), top: level, soffit, lo, hi, floor: (slab || own[0]).floor, core: section * height, faces, near: faces.reduce((t, f) => t + f.near, 0), spill: faces.reduce((t, f) => t + f.spill, 0),
        ring: Math.max(0, ring - faces.reduce((t, f) => t + f.near, 0)), sides: sides.filter((n, k) => n > lines[k] * 0.6).length });
    }
  });
  return out;
}

const POSITION = n => n >= 4 ? "Interior" : n === 3 ? "De borde" : "Esquinera";
// NSR-10 C.10.12: hay que tratar el nudo si f'c de la columna supera 1,4 veces el del entrepiso (1,2 en columnas esquineras).
function jointCheck(joint, column, deck) {
  const limit = joint.sides >= 3 ? 1.4 : 1.2, ratio = column && deck ? column / deck : undefined;
  return { position: POSITION(joint.sides), limit, ratio, applies: ratio === undefined ? undefined : ratio > limit + 1e-9 };
}

if (typeof module !== "undefined") module.exports = { isDeck, joints, jointCheck, planOf, clip };
