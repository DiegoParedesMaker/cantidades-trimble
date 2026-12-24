"use strict";
// Volumen, área y formaleta a partir de la geometría del IFC. Coordenadas en metros con Z hacia arriba.
// Todo se apoya en rayos verticales: en cada (x, y) se obtienen los tramos de Z que ocupa un elemento.

// Caras que llevan formaleta: L laterales, B fondo. En pilas y campanas es la superficie contra el terreno, sin el fondo.
const FORMWORK = { pila: "L", campana: "L", columna: "L", muro: "L", viga: "LB", vigueta: "LB", losa: "LB", escalera: "LB", vigacim: "L", dado: "L", zapata: "L", losacim: "L" };
// Cuando dos elementos se cruzan y falta el volumen de alguno, el primero de esta lista conserva el concreto.
const PRIORITY = ["pila", "campana", "columna", "muro", "zapata", "dado", "vigacim", "viga", "vigueta", "losacim", "losa", "escalera"];
// Elementos de forma regular: si su malla viene defectuosa, sirve el sólido convexo que los envuelve.
const REGULAR = new Set(["pila", "columna", "dado", "zapata", "vigacim", "viga", "vigueta"]);
const TOUCH = 0.01;                        // separación máxima, en metros, para considerar que dos caras se tocan

// t: 9 números por triángulo
function makeMesh(t) {
  const n = t.length / 9, min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < t.length; i++) { const k = i % 3; if (t[i] < min[k]) min[k] = t[i]; if (t[i] > max[k]) max[k] = t[i]; }
  const mesh = { t, n, min, max, normals: new Float64Array(n * 3), areas: new Float64Array(n) };
  let volume = 0, total = 0, flat = 0; const sum = [0, 0, 0];
  for (let i = 0; i < n; i++) {
    const o = i * 9, a = [0, 1, 2].map(k => t[o + 3 + k] - t[o + k]), b = [0, 1, 2].map(k => t[o + 6 + k] - t[o + k]);
    const c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], l = Math.hypot(...c);
    mesh.areas[i] = l / 2; total += l / 2; flat += Math.abs(c[2]) / 4;
    for (let k = 0; k < 3; k++) { mesh.normals[i * 3 + k] = l ? c[k] / l : 0; sum[k] += c[k] / 2; volume += (t[o + k] - min[k]) * c[k] / 6; }
  }
  if (volume < 0) { volume = -volume; for (let i = 0; i < mesh.normals.length; i++) mesh.normals[i] *= -1; }
  mesh.volume = volume;
  mesh.flat = flat;                        // área aproximada en planta
  mesh.open = Math.hypot(...sum) > 0.02 * total;
  // Índice en planta para no recorrer todos los triángulos en cada rayo.
  const dx = max[0] - min[0], dy = max[1] - min[1], side = Math.max(1, Math.min(64, Math.round(Math.sqrt(n / 4))));
  mesh.nx = side; mesh.ny = side; mesh.sx = dx / side || 1; mesh.sy = dy / side || 1;
  mesh.cells = Array.from({ length: side * side }, () => []);
  const cell = (v, k, s) => Math.max(0, Math.min(side - 1, Math.floor((v - min[k]) / s)));
  for (let i = 0; i < n; i++) {
    if (Math.abs(mesh.normals[i * 3 + 2]) < 1e-6) continue;
    const o = i * 9, xs = [t[o], t[o + 3], t[o + 6]], ys = [t[o + 1], t[o + 4], t[o + 7]];
    for (let x = cell(Math.min(...xs), 0, mesh.sx); x <= cell(Math.max(...xs), 0, mesh.sx); x++)
      for (let y = cell(Math.min(...ys), 1, mesh.sy); y <= cell(Math.max(...ys), 1, mesh.sy); y++) mesh.cells[y * side + x].push(i);
  }
  return mesh;
}

const NONE = [];
// Tramos [z0, z1, z0, z1…] ocupados en (x, y); null si el rayo delata una malla abierta.
function spans(m, x, y) {
  if (x < m.min[0] || x > m.max[0] || y < m.min[1] || y > m.max[1]) return NONE;
  const cx = Math.min(m.nx - 1, Math.floor((x - m.min[0]) / m.sx)), cy = Math.min(m.ny - 1, Math.floor((y - m.min[1]) / m.sy)), t = m.t, hits = [];
  for (const i of m.cells[cy * m.nx + cx]) {
    const o = i * 9, ax = t[o] - x, ay = t[o + 1] - y, bx = t[o + 3] - x, by = t[o + 4] - y, cx2 = t[o + 6] - x, cy2 = t[o + 7] - y;
    const u = bx * cy2 - by * cx2, v = cx2 * ay - cy2 * ax, w = ax * by - ay * bx;
    if (!((u >= 0 && v >= 0 && w >= 0) || (u <= 0 && v <= 0 && w <= 0))) continue;
    const d = u + v + w;
    if (d) hits.push([(u * t[o + 2] + v * t[o + 5] + w * t[o + 8]) / d, m.normals[i * 3 + 2] < 0 ? 1 : -1]);
  }
  if (!hits.length) return NONE;
  hits.sort((a, b) => a[0] - b[0]);
  const out = []; let wind = 0;
  for (const [z, s] of hits) { const before = wind; wind += s; if (!before) out.push(z); else if (!wind) out.push(z); }
  return wind || out.length % 2 ? null : out;
}

const inside = (m, x, y, z) => z > m.min[2] && z < m.max[2] && (s => { if (s) for (let i = 0; i < s.length; i += 2) if (z > s[i] && z < s[i + 1]) return true; return false; })(spans(m, x, y));

// Rayos repartidos en la planta de la malla. El pequeño corrimiento evita caer justo sobre las aristas.
function rays(m, count, visit) {
  const dx = m.max[0] - m.min[0], dy = m.max[1] - m.min[1], total = Math.min(60000, count * Math.max(1, dx * dy / Math.max(m.flat, 1e-9)));
  const step = Math.sqrt(dx * dy / total), nx = Math.max(1, Math.ceil(dx / step)), ny = Math.max(1, Math.ceil(dy / step));
  for (let i = 0; i < nx; i++) for (let j = 0; j < ny; j++) visit(m.min[0] + (i + 0.5003) * dx / nx, m.min[1] + (j + 0.4996) * dy / ny);
  return dx * dy / (nx * ny);
}

const healthy = m => {
  if (m.open || !(m.volume > 1e-6)) return false;
  let hit = 0, broken = 0;
  rays(m, 300, (x, y) => { const s = spans(m, x, y); if (s === null) broken++; else if (s.length) hit++; });
  return hit > 0 && broken <= 0.02 * (hit + broken);
};

function hullMesh(m, quickhull) {
  const seen = new Set(), points = [];
  for (let i = 0; i < m.t.length; i += 3) {
    const p = [m.t[i], m.t[i + 1], m.t[i + 2]], id = p.map(v => Math.round(v * 1e4)).join();
    if (!seen.has(id)) { seen.add(id); points.push(p); }
  }
  if (points.length < 4) return null;
  try { return makeMesh(Float64Array.from(quickhull(points).flatMap(f => f.flatMap(i => points[i])))); } catch { return null; }
}

// Suma de tramos comunes entre a y la unión de varias listas b
function common(a, lists) {
  const b = lists.flatMap(l => { const p = []; for (let i = 0; i < l.length; i += 2) p.push([l[i], l[i + 1]]); return p; }).sort((p, q) => p[0] - q[0]);
  let total = 0;
  for (let i = 0; i < a.length; i += 2) {
    let from = a[i];
    for (const [z0, z1] of b) { const lo = Math.max(from, z0), hi = Math.min(a[i + 1], z1); if (hi > lo) { total += hi - lo; from = hi; } }
  }
  return total;
}

const near = (a, b, gap) => [0, 1, 2].every(k => a.min[k] < b.max[k] + gap && b.min[k] < a.max[k] + gap);

// Nombre de la cara según hacia dónde mira, en los ejes del modelo.
function faceName(kind, nx, ny, nz) {
  if (nz < -0.7) return "Fondo";
  if (kind === "pila") return "Superficie del fuste";
  if (kind === "losa" || kind === "losacim") return "Bordes";
  const angle = (Math.round(Math.atan2(ny, nx) * 18 / Math.PI) * 10 + 360) % 360;
  return "Cara " + ({ 0: "+X", 90: "+Y", 180: "−X", 270: "−Y" }[angle] || `a ${angle}°`);
}

// Parte recta de una pila o campana: baja desde el tope hasta la primera cara que se sale del círculo del fuste.
// { x, y, d, from: cota donde ensancha, o undefined si todo es recto }
function shaftShape(m) {
  return m.shaft ??= (() => {
    const t = m.t, steps = [], top = m.max[2];
    for (let i = 0; i < m.n; i++) if (Math.abs(m.normals[i * 3 + 2]) > 0.1 && m.areas[i] > 1e-6) steps.push([Math.max(t[i * 9 + 2], t[i * 9 + 5], t[i * 9 + 8]), i]);
    steps.sort((a, b) => b[0] - a[0]);
    const circleAt = z => {
      const min = [Infinity, Infinity], max = [-Infinity, -Infinity], own = [];
      for (let i = 0; i < t.length; i += 3) if (t[i + 2] >= z - 0.002) { own.push(i); for (const k of [0, 1]) { min[k] = Math.min(min[k], t[i + k]); max[k] = Math.max(max[k], t[i + k]); } }
      const x = (min[0] + max[0]) / 2, y = (min[1] + max[1]) / 2;
      // Radio hasta los vértices: el círculo llega del IFC como un polígono inscrito.
      return { x, y, r: own.reduce((r, i) => Math.max(r, Math.hypot(t[i] - x, t[i + 1] - y)), 0) };
    };
    let last, c;
    for (const [z, i] of steps) {
      if (last === undefined || last - z > 0.001) { c = circleAt(z); last = z; }
      if ([0, 3, 6].some(k => Math.hypot(t[i * 9 + k] - c.x, t[i * 9 + k + 1] - c.y) > c.r + 0.01)) return { x: c.x, y: c.y, d: 2 * c.r, from: z };
    }
    c = circleAt(-Infinity);
    return { x: c.x, y: c.y, d: 2 * c.r, from: undefined };
  })();
}

// Revit a veces exporta el círculo como un polígono de pocos lados, con menos área que la real. Factor para corregir el volumen.
function facet(m) {
  let cap = 0;
  for (let i = 0; i < m.n; i++) if (Math.abs(m.normals[i * 3 + 2]) > 0.98 && m.t[i * 9 + 2] > m.max[2] - 0.02) cap += m.areas[i];
  const share = cap / (Math.PI * shaftShape(m).d ** 2 / 4);
  return share > 0.89 && share < 0.99 ? 1 / share : 1;
}

// Campana que nunca ensancha: es un tramo de fuste.
const isStraight = m => shaftShape(m).from === undefined;

// Fuste incluido en la pieza de la campana: lo que queda por encima del cambio de sección.
function shaftOf(m) {
  const { from, d } = shaftShape(m), length = m.max[2] - from;
  if (from === undefined || length < 0.05) return undefined;
  let cap = 0, sum = 0;
  for (let i = 0; i < m.n; i++) if (Math.abs(m.normals[i * 3 + 2]) > 0.98 && m.t[i * 9 + 2] > m.max[2] - 0.02) cap += m.areas[i];
  if (Math.abs(cap / (Math.PI * d * d / 4) - 1) < 0.06) return { length, volume: cap * length };
  const cell = rays(m, 4000, (x, y) => { const s = spans(m, x, y) || NONE; for (let i = 0; i < s.length; i += 2) sum += Math.max(0, s[i + 1] - Math.max(s[i], from)); });
  return { length, volume: sum * cell };
}

// Dirección de las caras laterales mayores, en planta.
const sideAxis = m => m.axis === undefined ? m.axis = findAxis(m) : m.axis;
function findAxis(m) {
  let best = 0, axis = null; const sides = new Map();
  for (let i = 0; i < m.n; i++) if (Math.abs(m.normals[i * 3 + 2]) < 0.3) {
    const angle = Math.round(((Math.atan2(m.normals[i * 3 + 1], m.normals[i * 3]) + 2 * Math.PI) % Math.PI) * 180 / Math.PI) % 180, s = sides.get(angle) || { area: 0, i };
    s.area += m.areas[i]; sides.set(angle, s);
    if (s.area > best) { best = s.area; axis = [-m.normals[s.i * 3 + 1], m.normals[s.i * 3]]; }
  }
  const l = axis && Math.hypot(...axis);
  return l ? axis.map(v => v / l) : null;
}

// Largo de una viga: su extensión a lo largo de esas caras.
function beamLength(m) {
  const axis = sideAxis(m);
  if (!axis) return undefined;
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < m.t.length; i += 3) { const d = m.t[i] * axis[0] + m.t[i + 1] * axis[1]; if (d < lo) lo = d; if (d > hi) hi = d; }
  return hi - lo;
}

// Campana: el tramo inclinado va aparte; lo vertical es fuste si queda por encima de él, o borde de la base si queda por debajo.
function bellFaces(m) {
  const middle = i => (m.t[i * 9 + 2] + m.t[i * 9 + 5] + m.t[i * 9 + 8]) / 3, sloped = i => Math.abs(m.normals[i * 3 + 2]) > 0.1;
  let area = 0, z = 0;
  for (let i = 0; i < m.n; i++) if (sloped(i) && Math.abs(m.normals[i * 3 + 2]) < 0.98) { area += m.areas[i]; z += m.areas[i] * middle(i); }
  return i => Math.abs(m.normals[i * 3 + 2]) >= 0.98 ? null : sloped(i) ? "Superficie inclinada" : area && middle(i) < z / area ? "Borde vertical de la base" : "Superficie del fuste";
}

// Área de cada cara y la parte que queda libre de contacto con otro concreto: [{ name, gross, free }]
// Vigas de fundación: las que tocan un dado a su misma altura y las que se conectan con ellas dentro de esa franja.
// También la losa de contrapiso: la que se apoya o se cruza con esos dados y vigas.
function onFoundation(items) {
  const caps = items.filter(i => i.mesh && (i.kind === "dado" || i.kind === "zapata")), found = new Set();
  if (!caps.length) return found;
  const level = (a, b) => Math.min(a.max[2], b.max[2]) - Math.max(a.min[2], b.min[2]) > 0.05;
  const beams = items.filter(i => i.mesh && /^vig/.test(i.kind) && caps.some(c => level(c.mesh, i.mesh)));
  for (let queue = caps; queue.length;) {
    const next = beams.filter(b => !found.has(b) && queue.some(q => level(q.mesh, b.mesh) && near(q.mesh, b.mesh, 0.02)));
    next.forEach(b => found.add(b));
    queue = next;
  }
  const base = [...caps, ...found];
  for (const s of items) if (s.mesh && s.kind === "losa" && base.some(b => near(s.mesh, b.mesh, 0.02) && s.mesh.max[2] < b.mesh.max[2] + 0.5)) found.add(s);
  return found;
}

function formwork(m, kind, neighbours, spacing) {
  const faces = FORMWORK[kind], found = new Map(), bell = kind === "campana" || (kind === "pila" && !isStraight(m)) ? bellFaces(m) : null;
  const t = m.t;
  for (let i = 0; i < m.n; i++) {
    const nx = m.normals[i * 3], ny = m.normals[i * 3 + 1], nz = m.normals[i * 3 + 2];
    if (!m.areas[i] || (bell ? !bell(i) : nz > 0.7 || (nz < -0.7 && !faces.includes("B")))) continue;
    const o = i * 9, e1 = [0, 1, 2].map(k => t[o + 3 + k] - t[o + k]), e2 = [0, 1, 2].map(k => t[o + 6 + k] - t[o + k]);
    const longest = Math.max(Math.hypot(...e1), Math.hypot(...e2), Math.hypot(...[0, 1, 2].map(k => e1[k] - e2[k])));
    const k = Math.max(1, Math.min(120, Math.ceil(longest / spacing)));
    let free = 0;
    for (let a = 0; a < k; a++) for (let b = 0; b < k - a; b++) for (let up = 0; up < (a + b < k - 1 ? 2 : 1); up++) {
      const u = (a + (up ? 0.6667 : 0.3334)) / k, v = (b + (up ? 0.6666 : 0.3332)) / k;
      const x = t[o] + u * e1[0] + v * e2[0] + nx * TOUCH, y = t[o + 1] + u * e1[1] + v * e2[1] + ny * TOUCH, z = t[o + 2] + u * e1[2] + v * e2[2] + nz * TOUCH;
      if (!neighbours.some(q => inside(q, x, y, z))) free++;
    }
    const name = bell ? bell(i) : faceName(kind, nx, ny, nz), f = found.get(name) || { name, gross: 0, free: 0 };
    f.gross += m.areas[i]; f.free += m.areas[i] * free / (k * k);
    found.set(name, f);
  }
  const list = [...found.values()];
  // Una superficie curva da muchas caras pequeñas: se presenta junta.
  return list.filter(f => f.name !== "Fondo").length > 8
    ? [{ name: "Superficie curva", gross: 0, free: 0 }, ...list].reduce((out, f) => { if (f.name === "Fondo" || !out.length) out.push(f); else { out[0].gross += f.gross; out[0].free += f.free; } return out; }, [])
    : list.sort((a, b) => a.name.localeCompare(b.name));
}

// Dados: perímetro exterior por altura, sin descontar vigas ni contar el hueco de la pila (criterio de presupuesto).
const outer = (m, quickhull) => (quickhull && (m.hull ??= hullMesh(m, quickhull))) || m;
const outerFaces = (m, quickhull) => formwork(outer(m, quickhull), "dado", [], Infinity);

function faceArea(m, kind) {
  if (kind !== "muro") { let up = 0; for (let i = 0; i < m.n; i++) if (m.normals[i * 3 + 2] > 0.7) up += m.areas[i]; return up; }
  const sides = new Map();                 // muro: una cara, la mayor entre las direcciones verticales
  for (let i = 0; i < m.n; i++) if (Math.abs(m.normals[i * 3 + 2]) < 0.3) {
    const angle = Math.round(((Math.atan2(m.normals[i * 3 + 1], m.normals[i * 3]) + 2 * Math.PI) % Math.PI) * 36 / Math.PI) % 36;
    sides.set(angle, (sides.get(angle) || 0) + m.areas[i] / 2);
  }
  return Math.max(0, ...sides.values());
}

// ---- Respaldo sin el IFC: formas simples a partir de la caja que ocupa el elemento en el visor ----
const triangles = (points, faces) => makeMesh(Float64Array.from(faces.flatMap(f => f.flatMap(i => points[i]))));
function prism(ring, z0, z1) {             // ring: contorno convexo, en sentido antihorario
  const n = ring.length, points = [...ring.map(p => [...p, z0]), ...ring.map(p => [...p, z1])], faces = [];
  for (let i = 0; i < n; i++) { const j = (i + 1) % n; faces.push([i, j, n + j], [i, n + j, n + i]); if (i > 1) faces.push([0, i, i - 1], [n, n + i - 1, n + i]); }
  return triangles(points, faces);
}
const boxMesh = b => prism([[b.min.x, b.min.y], [b.max.x, b.min.y], [b.max.x, b.max.y], [b.min.x, b.max.y]], b.min.z, b.max.z);
const cylinder = b => prism(Array.from({ length: 64 }, (_, i) => [(b.min.x + b.max.x + (b.max.x - b.min.x) * Math.cos(i * Math.PI / 32)) / 2, (b.min.y + b.max.y + (b.max.y - b.min.y) * Math.sin(i * Math.PI / 32)) / 2]), b.min.z, b.max.z);

// e: { kind, box, volume, length, thickness, pair (dos lados de la sección), sizes (otras medidas), surface (área de toda la superficie), perimeter }.
// Devuelve { rect, fill } si se conoce el rectángulo en planta, { mesh, contactOnly, area, faces } o {}.
function approximate(e) {
  if (!e.box || !PRIORITY.includes(e.kind)) return {};
  const [dx, dy, dz] = ["x", "y", "z"].map(k => e.box.max[k] - e.box.min[k]), v = e.volume, fill = v > 0 ? v / (dx * dy * dz) : undefined;
  if (!(dx > 0 && dy > 0 && dz > 0)) return {};
  const gross = (name, area) => ({ name, gross: area, free: area }), box = { rect: { a: 0, w: dx, d: dy }, fill };
  // En un sólido de altura constante, lo que no es tapa ni fondo es perímetro por altura.
  const around = e.surface > 0 && v > 0 ? e.surface - 2 * v / dz : undefined;
  const round = Math.abs(dx - dy) < 0.02 * dx;
  if (e.kind === "pila") return round ? { mesh: cylinder(e.box) } : {};
  if (e.kind === "losa" || e.kind === "losacim") {
    if (fill > 0.97) return { mesh: boxMesh(e.box) };
    const thick = e.thickness > 0 && e.thickness <= dz ? e.thickness : dz, area = v > 0 ? v / thick : undefined;
    const edge = e.surface > 0 && area ? Math.max(0, e.surface - 2 * area) : e.perimeter > 0 ? e.perimeter * thick : undefined;
    const faces = [...(e.kind === "losa" ? [gross("Fondo", area)] : []), ...(edge ? [gross("Bordes", edge)] : [])];
    // Si la losa tiene desniveles, su caja no dice dónde está el concreto.
    return { mesh: thick > dz / 1.5 ? boxMesh(e.box) : undefined, contactOnly: true, area, faces: area && faces.length ? faces : undefined };
  }
  if (e.kind === "campana" || e.kind === "escalera" || !fill) return {};
  const cap = e.kind === "dado" || e.kind === "zapata", standing = e.kind === "columna" || cap;
  if (e.kind === "columna" && round && Math.abs(fill - Math.PI / 4) < 0.03) return { mesh: cylinder(e.box) };
  const matches = r => !(around > 0) || Math.abs(around / (2 * (r.w + r.d) * dz) - 1) < 0.05;
  const known = [...(e.pair || []), ...(e.sizes || []), ...(!standing && e.length > 0 ? [v / (e.length * dz)] : [])].map(d => rectangles(dx, dy, d)
    .map(rect => ({ rect, fill: v / (rect.w * rect.d * dz) })).filter(r => r.fill > 0.5 && r.fill < 1.03 && (!standing || !e.pair || e.pair.some(s => Math.abs(s - r.rect.w) < 0.03))).sort((a, b) => Math.abs(a.fill - 1) - Math.abs(b.fill - 1))[0]).filter(Boolean);
  if (known.length) return known.find(r => r.fill > 0.9) || known.reduce((a, b) => b.fill > a.fill ? b : a);
  if (cap) return around > 0 && !matches(box.rect) ? { mesh: boxMesh(e.box), contactOnly: true, faces: [gross("Perímetro exterior", around)] } : box;
  if (fill >= 1.02) return {};             // más volumen que caja: las unidades no son confiables
  if (fill >= 0.8 && (e.kind !== "columna" || matches(box.rect))) return box;
  if (e.kind === "columna" || e.kind === "muro") {
    // Rectángulo girado: lados w y d tales que su caja es dx × dy y su sección es v / dz
    const section = v / dz, sides = a => { const c = Math.cos(a), s = Math.sin(a), q = c * c - s * s; return [(dx * c - dy * s) / q, (dy * c - dx * s) / q]; };
    let lo = 0, hi = Math.PI / 4 - 1e-4;
    const product = a => { const [w, d] = sides(a); return w > 0 && d > 0 ? w * d : -1; };
    if (product(hi) <= section) {
      for (let i = 0; i < 50; i++) { const mid = (lo + hi) / 2; if (product(mid) > section) lo = mid; else hi = mid; }
      const [w, d] = sides(lo), rect = { a: lo, w, d };
      if (w > 0 && d > 0 && (e.kind === "muro" || matches(rect))) return { rect, fill: 1 };
    }
    return around > 0 && e.kind === "columna" ? { mesh: boxMesh(e.box), contactOnly: true, faces: [gross("Perímetro", around)] } : {};
  }
  if (!(e.length > 0)) return {};
  const width = v / (e.length * dz), sides = gross("Laterales", 2 * dz * e.length);
  return { faces: e.kind === "vigacim" ? [sides] : [sides, gross("Fondo", width * e.length)] };
}

// Rectángulos con un lado conocido d cuya caja en planta es dx × dy: { a: ángulo del lado w con X, entre 0° y 90° }
function rectangles(dx, dy, d) {
  const out = [], turn = Math.PI / 360, miss = a => dx * Math.sin(a) - dy * Math.cos(a) + d * Math.cos(2 * a);
  if (!(d > 0.02)) return out;
  if (Math.abs(dy - d) < 0.01) out.push({ a: 0, w: dx, d: dy });
  if (Math.abs(dx - d) < 0.01) out.push({ a: Math.PI / 2, w: dy, d: dx });
  for (let i = 1; i < 179; i++) {
    let lo = i * turn, hi = (i + 1) * turn;
    if (miss(lo) * miss(hi) > 0) continue;
    for (let k = 0, up = miss(hi) > miss(lo); k < 40; k++) { const mid = (lo + hi) / 2; if (miss(mid) > 0 === up) hi = mid; else lo = mid; }
    const c = Math.cos(lo), s = Math.sin(lo), w = c > s ? (dx - d * s) / c : (dy - d * c) / s;
    if (w > 0.02) out.push({ a: lo, w, d });
  }
  return out;
}

const flipped = r => ({ ...r, a: Math.PI - r.a });
const within = (r, x, y, gap) => { const c = Math.cos(r.a), s = Math.sin(r.a), u = (x - r.x) * c + (y - r.y) * s, v = (y - r.y) * c - (x - r.x) * s; return Math.abs(u) < r.w / 2 + gap && Math.abs(v) < r.d / 2 + gap; };

// Formas de todos los elementos a partir de sus dimensiones. La caja de un rectángulo girado es la misma a un lado y al otro:
// se elige el giro con el que vigas y muros terminan en sus apoyos, y lo demás sigue a lo que lo toca.
function rebuild(items) {
  const shapes = items.map(approximate), all = [];
  shapes.forEach((s, i) => {
    if (!s.rect) return;
    const { min, max } = items[i].box, r = { ...s.rect, x: (min.x + max.x) / 2, y: (min.y + max.y) / 2 };
    const tilt = Math.min(r.a, Math.PI / 2 - r.a) * 180 / Math.PI, long = !["columna", "dado", "zapata"].includes(items[i].kind);
    all.push({ s, r, long, tilt, open: tilt > 0.3, box: { min: [min.x, min.y, min.z], max: [max.x, max.y, max.z] } });
  });
  all.sort((a, b) => a.box.min[0] - b.box.min[0]);
  const touching = new Map(all.map(a => [a, []]));
  for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length && all[j].box.min[0] < all[i].box.max[0] + 0.05; j++)
    if (near(all[i].box, all[j].box, 0.05)) { touching.get(all[i]).push(all[j]); touching.get(all[j]).push(all[i]); }
  const pending = all.filter(a => a.open), settle = (a, r) => { a.r = r; a.open = false; };
  const tip = (r, k, out) => [r.x + k * (r.w / 2 + out) * Math.cos(r.a), r.y + k * (r.w / 2 + out) * Math.sin(r.a)];
  const ends = (a, r) => [1, -1].filter(k => { const [x, y] = tip(r, k, 0.03); return touching.get(a).some(b => within(b.r, x, y, 0.03) || (b.open && within(flipped(b.r), x, y, 0.03))); }).length;
  const chosen = pending.filter(a => a.long).map(a => [a, ends(a, a.r) - ends(a, flipped(a.r))]).filter(c => c[1]);
  for (const [a, d] of chosen) settle(a, d > 0 ? a.r : flipped(a.r));
  // Una columna: el giro con el que las vigas terminan justo en su cara.
  const met = (a, r) => touching.get(a).filter(b => b.long && !b.open).flatMap(b => [1, -1].map(k => within(r, ...tip(b.r, k, 0.03), 0) && !within(r, ...tip(b.r, k, -0.03), 0))).filter(Boolean).length;
  for (const a of pending) if (!a.long) { const d = met(a, a.r) - met(a, flipped(a.r)); if (d) settle(a, d > 0 ? a.r : flipped(a.r)); }
  // Votos a favor del giro actual y en contra del contrario, comparando con la retícula de otros ya definidos (un eje y su perpendicular son lo mismo).
  const apart = (r, q) => { const d = Math.abs(r.a - q.a) % (Math.PI / 2); return Math.min(d, Math.PI / 2 - d); };
  const votes = (a, list) => list.reduce((t, b) => Math.abs(b.tilt - a.tilt) > 1.5 ? t : t + Math.sign(Math.round(1e3 * (apart(flipped(a.r), b.r) - apart(a.r, b.r)))), 0);
  for (let more = true; more;) {
    const next = pending.filter(a => a.open).map(a => [a, votes(a, touching.get(a).filter(b => !b.open))]).filter(c => c[1]);
    for (const [a, d] of next) settle(a, d > 0 ? a.r : flipped(a.r));
    more = next.length > 0;
  }
  const settled = pending.filter(a => !a.open);
  for (const a of pending) if (a.open) settle(a, votes(a, settled) >= 0 ? a.r : flipped(a.r));
  // Si casi todo lo que tiene la misma inclinación sigue una retícula, el resto se decidió mal por una coincidencia.
  for (const a of pending) { const same = pending.filter(b => b !== a && Math.abs(b.tilt - a.tilt) <= 1.5); if (votes(a, same) < -0.6 * same.length) settle(a, flipped(a.r)); }
  for (const { s, r, box } of all) {
    const c = Math.cos(r.a), n = Math.sin(r.a), at = (u, v) => [r.x + u * r.w / 2 * c - v * r.d / 2 * n, r.y + u * r.w / 2 * n + v * r.d / 2 * c];
    s.mesh = prism([at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)], box.min[2], box.max[2]);
  }
  // El fondo de una losa no lleva formaleta donde se apoya en vigas, columnas o muros.
  const slabs = shapes.map((s, i) => ({ s, kind: items[i].kind })).filter(x => x.kind === "losa" && x.s.contactOnly && x.s.mesh);
  shapes.forEach((b, i) => {
    if (!b.mesh || b.contactOnly || !["viga", "vigueta", "columna", "muro"].includes(items[i].kind)) return;
    const under = slabs.filter(({ s: { mesh: m } }) => [0, 1].every(k => (b.mesh.min[k] + b.mesh.max[k]) / 2 > m.min[k] && (b.mesh.min[k] + b.mesh.max[k]) / 2 < m.max[k]) && b.mesh.min[2] < m.min[2] - 0.02 && b.mesh.max[2] > m.min[2] - 0.03);
    const sum = under.reduce((t, u) => t + u.s.area, 0);
    for (const u of under) { const f = u.s.faces[0]; f.free = Math.max(0, f.free - b.mesh.flat * u.s.area / sum); }
  });
  return shapes;
}

// Malla con la que se puede medir: la del IFC o, si viene defectuosa y la forma es regular, el sólido que la envuelve.
function usable(mesh, kind, quickhull) {
  if (!mesh || !PRIORITY.includes(kind)) return null;
  return (mesh.ok ??= healthy(mesh)) ? mesh : REGULAR.has(kind) ? mesh.hull ??= hullMesh(mesh, quickhull) : null;
}

// Triángulos de la malla que quedan dentro o fuera de unos tramos de altura, partidos exactamente en sus bordes.
function slice(m, ranges, within) {
  let list = Array.from({ length: m.n }, (_, i) => [0, 3, 6].map(k => [m.t[i * 9 + k], m.t[i * 9 + k + 1], m.t[i * 9 + k + 2]]));
  for (const z of ranges.flat()) list = list.flatMap(tri => {
    const up = tri.filter(p => p[2] > z + 1e-6).length, down = tri.filter(p => p[2] < z - 1e-6).length;
    if (!up || !down) return [tri];
    return [1, -1].flatMap(side => {
      const poly = tri.flatMap((p, i) => { const q = tri[(i + 1) % 3], a = (p[2] - z) * side, b = (q[2] - z) * side; return [...(a >= 0 ? [p] : []), ...(a * b < 0 ? [p.map((v, k) => v + (q[k] - v) * a / (a - b))] : [])]; });
      return poly.slice(2).map((p, i) => [poly[0], poly[i + 1], p]);
    });
  });
  const inside = tri => { const z = (tri[0][2] + tri[1][2] + tri[2][2]) / 3; return ranges.some(([lo, hi]) => z > lo && z < hi); };
  return makeMesh(Float64Array.from(list.filter(t => inside(t) === within).flat(2)));
}

// items: [{ kind, declared (tiene volumen en el IFC), mesh, contactOnly, cuts (tramos de altura que pasan a otro grupo) }]. Devuelve, en el mismo orden, { own, net, area, faces, hulled } o undefined, y los cruces.
async function analyse(items, quickhull, progress = async () => {}) {
  const work = items.map((it, index) => {
    const mesh = usable(it.mesh, it.kind, quickhull);
    return mesh && { ...it, index, mesh, hulled: mesh !== it.mesh, rank: PRIORITY.indexOf(it.kind) };
  }).filter(Boolean).sort((a, b) => a.mesh.min[0] - b.mesh.min[0]);
  const neighbours = new Map(work.map(w => [w, []]));
  for (let i = 0; i < work.length; i++) for (let j = i + 1; j < work.length && work[j].mesh.min[0] < work[i].mesh.max[0] + TOUCH; j++)
    if (near(work[i].mesh, work[j].mesh, TOUCH)) { neighbours.get(work[i]).push(work[j]); neighbours.get(work[j]).push(work[i]); }

  const results = new Array(items.length), pairs = new Map();
  let done = 0;
  for (const a of work) {
    if (done++ % 10 === 0) await progress(done, work.length);
    if (a.contactOnly) continue;
    const around = neighbours.get(a), crossing = around.filter(b => !b.contactOnly && near(a.mesh, b.mesh, -0.002));
    const keeps = b => b.declared || b.rank < a.rank || (b.rank === a.rank && b.index < a.index);
    const parts = (a.cuts || []).map(() => 0);
    let removed = 0, measured = 0; const each = crossing.map(() => 0);
    const cell = rays(a.mesh, 4000, (x, y) => {
      const own = spans(a.mesh, x, y);
      if (!own?.length) return;
      for (let i = 0; i < own.length; i += 2) measured += own[i + 1] - own[i];
      a.cuts?.forEach(([lo, hi], k) => { for (let i = 0; i < own.length; i += 2) parts[k] += Math.max(0, Math.min(own[i + 1], hi) - Math.max(own[i], lo)); });
      const lists = crossing.map(b => spans(b.mesh, x, y) || NONE), taken = lists.filter((l, i) => l.length && keeps(crossing[i]));
      lists.forEach((l, i) => { if (l.length) each[i] += common(own, [l]); });
      if (taken.length) removed += common(own, taken);
    });
    measured *= cell;
    // El volumen exacto de la malla, salvo que tenga cuerpos internos superpuestos.
    const own = Math.abs(a.mesh.volume - measured) < 0.02 * measured ? a.mesh.volume : measured;
    crossing.forEach((b, i) => {
      const id = [Math.min(a.index, b.index), Math.max(a.index, b.index)].join(), old = pairs.get(id);
      if (!old || cell < old.cell) pairs.set(id, { cell, volume: each[i] * cell, a, b });
    });
    const round = a.kind === "pila" && !a.hulled ? facet(a.mesh) : 1, shaft = a.kind === "campana" || (a.kind === "pila" && !isStraight(a.mesh)) ? shaftOf(a.mesh) : undefined;
    const faces = m => formwork(m, a.kind, around.map(b => b.mesh), a.kind === "losa" || a.kind === "losacim" ? 0.15 : 0.1);
    results[a.index] = {
      own: own * round, net: Math.max(0, own - removed * cell) * round, round, hulled: a.hulled, area: faceArea(a.mesh, a.kind), shaft: shaft && { ...shaft, volume: shaft.volume * round },
      block: a.kind === "dado" ? outer(a.mesh, quickhull).volume : undefined,
      length: /^vig/.test(a.kind) ? beamLength(a.mesh) : a.kind === "pila" || a.kind === "columna" ? a.mesh.max[2] - a.mesh.min[2] : undefined,
      faces: a.kind === "dado" ? outerFaces(a.mesh, quickhull) : FORMWORK[a.kind] ? faces(a.mesh) : undefined,
      cut: a.cuts?.length ? { faces: faces(slice(a.mesh, a.cuts, false)), parts: a.cuts.map((c, k) => ({ volume: parts[k] * cell * own / measured, height: c[1] - c[0], faces: faces(slice(a.mesh, [c], true)) })) } : undefined
    };
  }
  // Solo es doble conteo si los dos volúmenes vienen del IFC: los calculados ya están descontados.
  const DEEP = ["pila", "campana"], CAPS = ["dado", "zapata", "vigacim"], settled = (a, b) => DEEP.includes(a.kind) && CAPS.includes(b.kind);   // ver «embedded»
  const overlaps = [...pairs.values()].filter(p => !settled(p.a, p.b) && !settled(p.b, p.a) && p.a.declared && p.b.declared && !p.a.hulled && !p.b.hulled && p.volume > 0.005).map(p => ({ volume: p.volume, indexes: [p.a.index, p.b.index] }));
  return { results, overlaps };
}

// Concreto de cada pila dentro de los dados, zapatas y vigas de fundación que la rodean: [{ pile, cap, volume, block (volumen exterior del dado) }]
function embedded(items, quickhull) {
  const at = kinds => items.map((it, index) => ({ kind: it.kind, index, mesh: usable(it.mesh, it.kind, quickhull) })).filter(i => i.mesh && kinds.includes(i.kind)), out = [], caps = at(["dado", "zapata", "vigacim"]);
  for (const p of at(["pila", "campana"])) for (const c of caps) {
    const block = outer(c.mesh, quickhull);
    if (!near(p.mesh, block, -0.002)) continue;
    let volume = 0;
    const cell = rays(p.mesh, 2000, (x, y) => { volume += common(spans(p.mesh, x, y) || NONE, [spans(block, x, y) || NONE]); });
    if (volume * cell > 0.005) out.push({ pile: p.index, cap: c.index, volume: volume * cell * (p.kind === "pila" ? facet(p.mesh) : 1), block: items[c.index].contactOnly ? undefined : block.volume });
  }
  return out;
}

// GUID de IFC (22 caracteres) a su forma larga, para comparar los dos formatos que usa Trimble.
function longGuid(id) {
  const chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$";
  if (!/^[0-3][0-9A-Za-z_$]{21}$/.test(id)) return String(id).toLowerCase();
  const hex = [...id].reduce((n, c) => n * 64n + BigInt(chars.indexOf(c)), 0n).toString(16).padStart(32, "0");
  return hex.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5");
}

// Un material simple, o las capas, perfiles o componentes que lo forman.
function materialNames(api, id, line, depth = 0) {
  if (!line || depth > 6) return [];
  const nested = ["ForLayerSet", "ForProfileSet", "MaterialLayers", "MaterialProfiles", "MaterialConstituents", "Materials", "Material"].flatMap(k => line[k] ? [line[k]].flat() : []);
  if (nested.length) return nested.flatMap(h => materialNames(api, id, h.value ? api.GetLine(id, h.value) : null, depth + 1));
  return line.Name?.value ? [line.Name.value] : [];
}

function readMaterials(api, id, wanted, materials, codes) {
  const lines = code => { const v = code ? api.GetLineIDsWithType(id, code) : null; return v ? Array.from({ length: v.size() }, (_, i) => api.GetLine(id, v.get(i))) : []; };
  const byId = new Map();
  for (const rel of lines(codes.IFCRELASSOCIATESMATERIAL)) {
    const names = [...new Set(materialNames(api, id, rel.RelatingMaterial?.value ? api.GetLine(id, rel.RelatingMaterial.value) : null))];
    for (const o of rel.RelatedObjects || []) byId.set(o.value, names);
  }
  for (const rel of lines(codes.IFCRELDEFINESBYTYPE)) {
    const names = byId.get(rel.RelatingType?.value);
    if (names) for (const o of rel.RelatedObjects || []) if (!byId.has(o.value)) byId.set(o.value, names);
  }
  for (const [express, names] of byId) {
    const line = api.GetLine(id, express), key = wanted.get(longGuid(line?.GlobalId?.value ?? "")) ?? wanted.get(`tag:${line?.Tag?.value}`);
    if (key && names.length) materials.set(key, names);
  }
}

// Lee los sólidos del IFC con web-ifc. «wanted» lleva de GUID, o de «tag:» + identificador de Revit, a la clave del elemento.
// «types» limita la lectura a esas clases. «materials» recibe, por elemento, los nombres de material que le asocia el IFC, propios o de su tipo.
function readIfc(api, bytes, wanted, into, materials = new Map(), codes = {}, types) {
  const id = api.OpenModel(bytes, { COORDINATE_TO_ORIGIN: false, CIRCLE_SEGMENTS: 64 });
  if (id < 0) throw new Error("no se pudo abrir como IFC");
  try {
    const each = flat => {
      const line = api.GetLine(id, flat.expressID), key = wanted.get(longGuid(line?.GlobalId?.value ?? "")) ?? wanted.get(`tag:${line?.Tag?.value}`);
      if (!key) return;
      const out = [];
      for (let g = 0; g < flat.geometries.size(); g++) {
        const placed = flat.geometries.get(g), f = placed.flatTransformation, geometry = api.GetGeometry(id, placed.geometryExpressID);
        const v = api.GetVertexArray(geometry.GetVertexData(), geometry.GetVertexDataSize()), index = api.GetIndexArray(geometry.GetIndexData(), geometry.GetIndexDataSize());
        const mirrored = f[0] * (f[5] * f[10] - f[6] * f[9]) - f[4] * (f[1] * f[10] - f[2] * f[9]) + f[8] * (f[1] * f[6] - f[2] * f[5]) < 0;
        for (let i = 0; i < index.length; i += 3) for (const c of mirrored ? [0, 2, 1] : [0, 1, 2]) {
          const p = index[i + c] * 6, x = v[p], y = v[p + 1], z = v[p + 2];
          // web-ifc entrega Y hacia arriba
          out.push(f[0] * x + f[4] * y + f[8] * z + f[12], -(f[2] * x + f[6] * y + f[10] * z + f[14]), f[1] * x + f[5] * y + f[9] * z + f[13]);
        }
        geometry.delete?.();
      }
      if (out.length) into.set(key, makeMesh(Float64Array.from(out)));
    };
    if (types) api.StreamAllMeshesWithTypes(id, types, each); else api.StreamAllMeshes(id, each);
    readMaterials(api, id, wanted, materials, codes);
  } finally { api.CloseModel(id); }
}

if (typeof module !== "undefined") module.exports = { embedded, common, near, sideAxis, slice, usable, NONE, beamLength, facet, shaftShape, spans, rays, isStraight, shaftOf, onFoundation, rebuild, makeMesh, analyse, readIfc, longGuid, healthy, hullMesh };
