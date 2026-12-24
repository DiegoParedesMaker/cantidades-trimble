"use strict";
// Límites de cuantía de la NSR-10 (Título C) pasados a kg/m³, y revisión geométrica preliminar. No es diseño ni lo reemplaza.
// Depende de calculo.js, geometria.js y nudos.js. fy = 420 MPa.

if (typeof module !== "undefined") Object.assign(globalThis, require("./calculo.js"), require("./geometria.js"), require("./nudos.js"));

const STEEL = 7850, FY = 420, COVER = 0.04;                    // kg/m³, MPa, m
const BAR3 = 71e-6;                                            // m², barra N.º 3
const LEVELS = { DMI: "Mínima (DMI)", DMO: "Moderada (DMO)", DES: "Especial (DES)" };

const beamSize = m => { const L = beamLength(m), h = m.max[2] - m.min[2]; return L > 0 && h > 0 ? { L, h, b: m.volume / (L * h) } : null; };

// kg mínimos (y máximos, si la norma los limita) de un elemento. null si el Título C no da una cuantía aplicable.
function steelLimits(e, mesh, duty) {
  const V = e.volume, fc = e.strength || 21, both = r => ({ min: r * V * STEEL });
  if (!(V > 0)) return null;
  if (["losa", "escalera", "zapata", "dado"].includes(e.kind)) return both(2 * 0.0018);
  if (e.kind === "muro") return both(0.0012 + 0.0020);
  if (!mesh) return null;
  const H = mesh.max[2] - mesh.min[2];
  if (e.kind === "columna") {
    const { a, b } = planOf(mesh), long = 0.01 * V * STEEL, factor = { DMI: 0, DMO: 0.06, DES: 0.09 }[duty];
    // Estribos: C.21-3 o C.21-8 en las zonas de confinamiento; entre ellas, la mitad.
    const ends = Math.min(1, 2 * Math.max(H / 6, a, b, 0.5) / H), core = Math.max(0, a - 2 * COVER) * Math.max(0, b - 2 * COVER) / (a * b);
    const ties = 2 * factor * fc / FY * core * (ends + (1 - ends) / 2) * V * STEEL;
    return { min: long + ties, max: 4 * long + ties };
  }
  if (e.kind === "pila") {
    const [part, least, ratio] = duty === "DMI" ? [1 / 3, 4, 0.0025] : [1 / 2, 6, 0.005];
    return { min: ratio * Math.min(1, Math.max(part * H, least) / H) * V * STEEL };
  }
  if (!["viga", "vigueta", "vigacim"].includes(e.kind)) return null;
  const s = beamSize(mesh);
  if (!s) return null;
  const ratio = Math.max(0.25 * Math.sqrt(fc), 1.4) / FY, d = Math.max(0.5 * s.h, s.h - 0.06), long = ratio * d / s.h * V * STEEL;
  if (e.kind === "vigueta") return { min: long };
  // Estribos N.º 3 de dos ramas: confinados en 2h junto a cada apoyo y a d/2 en el resto.
  const ring = Math.max(0.2, 2 * (s.b + s.h) - 8 * COVER), ends = duty === "DMI" || e.kind === "vigacim" ? 0 : Math.min(s.L, 4 * s.h), rest = e.kind === "vigacim" ? Math.min(s.b / 2, 0.3) : d / 2;
  return { min: 2 * long + BAR3 * ring * (ends / Math.min(d / 4, 0.228, 0.3) + (s.L - ends) / rest) * STEEL * V / (s.b * s.h * s.L) };
}

const BASIS = {
  columna: "Longitudinal de 1 % a 4 % (C.10.9.1, C.21.3.5.2) más estribos de confinamiento (C.21-3 o C.21-8).",
  muro: "Vertical 0,0012 y horizontal 0,0020 (C.14.3). Si el cortante lo exige sube a 0,0025 en cada dirección, 39 kg/m³ (C.21.9.2.1), sin contar elementos de borde.",
  viga: "Mínimo a flexión arriba y abajo (C.10.5.1) más estribos N.º 3 (C.21.3.4.6).", vigueta: "Mínimo a flexión en una cara (C.10.5.1).",
  vigacim: "Mínimo a flexión arriba y abajo (C.10.5.1) más estribos N.º 3 (C.15.13.4).", losa: "0,0018 en dos direcciones, una sola malla (C.7.12.2.1).", escalera: "0,0018 en dos direcciones (C.7.12.2.1).",
  zapata: "0,0018 en dos direcciones (C.7.12.2.1).", dado: "0,0018 en dos direcciones (C.7.12.2.1).", pila: "Solo longitudinal (Tabla C.15.11-1), en la longitud mínima armada y sin estribos."
};

// Rango por tipo de elemento, en kg por unidad: Map(tipo → { min, max, basis }). base: e => m³ o m² con que se mide el tenor.
function steelRanges(elements, meshOf, duty, base) {
  const out = new Map();
  for (const [kind, own] of Map.groupBy(elements.filter(e => BASIS[e.kind]), e => e.kind)) {
    const all = own.map(e => ({ e, l: steelLimits(e, meshOf(e), duty) })).filter(x => x.l), unit = all.reduce((t, x) => t + (base(x.e) || 0), 0);
    if (unit > 0) out.set(kind, { min: all.reduce((t, x) => t + x.l.min, 0) / unit, max: all[0].l.max && all.reduce((t, x) => t + x.l.max, 0) / unit, basis: BASIS[kind] });
  }
  return out;
}

// Centro de volumen de una malla cerrada.
function centroid(m) {
  let v = 0, x = 0, y = 0; const t = m.t, [ox, oy, oz] = m.min;
  for (let i = 0; i < t.length; i += 9) {
    const a = [t[i] - ox, t[i + 1] - oy, t[i + 2] - oz], b = [t[i + 3] - ox, t[i + 4] - oy, t[i + 5] - oz], c = [t[i + 6] - ox, t[i + 7] - oy, t[i + 8] - oz];
    const w = a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]);
    v += w; x += w * (a[0] + b[0] + c[0]) / 4; y += w * (a[1] + b[1] + c[1]) / 4;
  }
  return v ? [ox + x / v, oy + y / v] : [(m.min[0] + m.max[0]) / 2, (m.min[1] + m.max[1]) / 2];
}

// Inercia en planta de una columna o muro a media altura: { kx: ∫x², ky: ∫y² } sobre su propio centro.
function inertia(m) {
  return m.inertia ??= (() => {
    const z = (m.min[2] + m.max[2]) / 2, points = [], cell = rays(m, 1500, (x, y) => { const s = spans(m, x, y) || NONE; if (clip(s, z - 0.01, z + 0.01) > 0) points.push([x, y]); });
    const n = points.length || 1, cx = points.reduce((t, p) => t + p[0], 0) / n, cy = points.reduce((t, p) => t + p[1], 0) / n;
    return { x: points.length ? cx : (m.min[0] + m.max[0]) / 2, y: points.length ? cy : (m.min[1] + m.max[1]) / 2, kx: cell * points.reduce((t, p) => t + (p[0] - cx) ** 2, 0), ky: cell * points.reduce((t, p) => t + (p[1] - cy) ** 2, 0) };
  })();
}

// Distancia entre el centro de masa de cada entrepiso y el centro de rigidez aproximado de los verticales que lo sostienen.
// items: [{ e, mesh }]. Rigidez ∝ inercia / altura³, sin vigas, cortante ni fisuración.
function eccentricities(items) {
  const standing = items.filter(i => (i.e.kind === "columna" || i.e.kind === "muro") && i.mesh), out = [];
  for (const [floor, deck] of Map.groupBy(items.filter(i => isDeck(i.e.kind) && i.mesh), i => i.e.floor)) {
    if (!deck.some(i => i.e.kind === "losa")) continue;
    const tops = deck.filter(i => i.e.kind === "losa").map(i => i.mesh.max[2]).sort((a, b) => a - b), z = tops[tops.length >> 1];
    const own = standing.filter(i => i.mesh.max[2] > z - 1 && i.mesh.min[2] < z - 1.2 && i.mesh.min[2] > z - 12);
    if (own.length < 3) continue;
    let w = 0, mx = 0, my = 0, sx = 0, sy = 0, rx = 0, ry = 0; const lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
    for (const { mesh } of deck) { const [x, y] = centroid(mesh); w += mesh.volume; mx += mesh.volume * x; my += mesh.volume * y; for (const k of [0, 1]) { lo[k] = Math.min(lo[k], mesh.min[k]); hi[k] = Math.max(hi[k], mesh.max[k]); } }
    for (const { mesh } of own) { const i = inertia(mesh), h3 = Math.min(z, mesh.max[2]) - mesh.min[2]; const kx = i.kx / h3 ** 3, ky = i.ky / h3 ** 3; sx += kx; sy += ky; ry += kx * i.y; rx += ky * i.x; }
    const ex = Math.abs(mx / w - rx / sy), ey = Math.abs(my / w - ry / sx), bx = hi[0] - lo[0], by = hi[1] - lo[1];
    out.push({ floor, ex, ey, bx, by, ratio: Math.max(ex / bx, ey / by), elements: own.map(i => i.e) });
  }
  return out;
}

const ECCENTRIC = 0.1;                                         // criterio del panel, no de la norma
// Señales para comentar con el diseñador: [{ level, title, help, elements }]
function review(items, nodes, duty) {
  const out = [], add = (level, title, help, list) => { const own = [...new Set(list)]; if (own.length) out.push({ level, title, help, elements: own }); };
  const of = (...kinds) => items.filter(i => i.mesh && kinds.includes(i.e.kind)), at = i => items[i].e, cm = v => (v * 100).toFixed(0), m2 = v => v.toFixed(2).replace(".", ",");
  for (const f of eccentricities(items)) if (f.ratio > ECCENTRIC) add("media", `${f.floor}: rigidez lejos del centro de masa`, `Están separados ${m2(f.ex)} m en X y ${m2(f.ey)} m en Y, ${cm(f.ratio)} % del lado de la planta. Puede traer torsión y más acero en los elementos extremos. Es una aproximación con la forma de columnas y muros; el aviso sale desde 10 %, criterio del panel.`, f.elements);
  add("media", "Vigas que llegan descentradas a la columna", "El eje de la viga se separa del eje de la columna más del 25 % del ancho del apoyo, el límite para DMO (C.21.3.4.2). Centrarla evita torsión en el nudo.", nodes.flatMap(n => n.faces.filter(f => f.off > 0.25 * f.width).flatMap(f => f.beams.map(at))));
  const standing = of("columna", "muro"), below = of("columna", "muro", "pila", "dado", "zapata", "vigacim", "losacim", "campana"), ground = Math.min(...standing.map(i => i.mesh.min[2]));
  add("alta", "Columnas o muros sin apoyo vertical debajo", "Nacen por encima de la base y no se encontró columna, muro ni fundación debajo. Si cargan sobre una viga o losa, esa transferencia pide más sección y más acero. Comprueba primero que no falte un modelo o un elemento apagado.", standing.filter(i => {
    const z = i.mesh.min[2], p = planOf(i.mesh);
    if (z < ground + 1) return false;
    return !below.some(o => o !== i && o.mesh.min[2] < z - (KINDS[o.e.kind].group === KINDS.dado.group ? 0.05 : 0.5) && o.mesh.max[2] > z - 1.3 && near({ min: [...i.mesh.min.slice(0, 2), 0], max: [...i.mesh.max.slice(0, 2), 1] }, { min: [...o.mesh.min.slice(0, 2), 0], max: [...o.mesh.max.slice(0, 2), 1] }, -0.02)
      && [0, 0.25, -0.25, 0.45, -0.45].some(k => [0, 0.45, -0.45].some(q => { const x = p.x + k * p.a * p.ux - q * p.b * p.uy, y = p.y + k * p.a * p.uy + q * p.b * p.ux; return clip(spans(o.mesh, x, y) || NONE, z - 1.3, z) > 0; })));
  }).map(i => i.e));
  if (duty !== "DMI") {
    const side = duty === "DES" ? 0.3 : 0.25;
    add("media", `Columnas con un lado menor de ${m2(side)} m`, `Es el mínimo para ${duty} (${duty === "DES" ? "C.21.6.1.1" : "C.21.3.5.1"}). Las que tienen forma de T, C o I tienen otro límite.`, of("columna").filter(i => { const p = planOf(i.mesh); return Math.min(p.a, p.b) < side - 0.005; }).map(i => i.e));
    if (duty === "DMO") add("media", "Vigas con menos de 0,20 m de ancho", "Es el mínimo para DMO (C.21.3.4.1).", of("viga").filter(i => beamSize(i.mesh)?.b < 0.195).map(i => i.e));
  }
  const walls = of("muro").filter(i => { const p = planOf(i.mesh), t = Math.min(p.a, p.b); return t < 0.1 - 0.002 || t < Math.min(i.mesh.max[2] - i.mesh.min[2], Math.max(p.a, p.b)) / 25 - 0.002; });
  add("media", "Muros delgados para su altura", "Tienen menos de 0,10 m, o menos de 1/25 de su altura o longitud, el mínimo del método empírico (C.14.5.3.1). La norma admite menos si el análisis lo demuestra (C.14.2.7).", walls.map(i => i.e));
  // Luz entre apoyos en columnas o muros, medida sobre el eje de la viga.
  add("media", "Vigas bajas para su luz", "Su altura es menor que luz/21, el valor más favorable de la Tabla C.9.5(a). Hay que verificar deflexiones. Si se apoya en otra viga, la luz real es menor.", of("viga").filter(i => {
    const s = beamSize(i.mesh), axis = sideAxis(i.mesh);
    if (!s) return false;
    const along = p => p[0] * axis[0] + p[1] * axis[1], ends = [Infinity, -Infinity];
    for (let k = 0; k < i.mesh.t.length; k += 3) { const v = along([i.mesh.t[k], i.mesh.t[k + 1]]); ends[0] = Math.min(ends[0], v); ends[1] = Math.max(ends[1], v); }
    const stops = [...ends, ...standing.filter(c => near(c.mesh, i.mesh, 0.03)).map(c => along([planOf(c.mesh).x, planOf(c.mesh).y]))].sort((a, b) => a - b);
    return Math.max(...stops.slice(1).map((v, k) => v - stops[k])) / s.h > 21;
  }).map(i => i.e));
  const few = [...Map.groupBy(of("columna", "viga").map(i => i.e), e => `${e.kind}|${e.type}`).values()].filter(l => l.length <= 2);
  if (few.length > 2) add("baja", `${few.length} secciones de columna o viga casi no se repiten`, "Cada una aparece una o dos veces. Unificarlas reduce formaletas y figuración distintas. Criterio constructivo, no de la norma.", few.flat());
  return out;
}

if (typeof module !== "undefined") module.exports = { steelLimits, steelRanges, eccentricities, review, LEVELS };
