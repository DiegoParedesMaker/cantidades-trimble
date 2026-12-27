"use strict";
// Ubica cada elemento en su espacio y cada espacio en su apartamento.
// Los espacios salen del modelo (IfcSpace) y, donde no hay, de las zonas que encierran muros, puertas y ventanas.
const DUCT = "Ducto o vacío", BALCONY = "Balcón o terraza", OUTDOOR = "Patio o exterior", COMMON = "Zonas comunes", OUTSIDE = "Sin espacio", NO_UNIT = "Sin apartamento";
const CELL = 0.05, BAND = [0.3, 1.9], SMALLEST = 0.8, THIN_OWNER = 0.05;

const isBarrier = e => !!e.mesh && /^IFC(WALL|COLUMN)/.test(e.cls), isLeaf = e => !!e.light?.plan.length && (/^IFC(DOOR|WINDOW|PLATE|MEMBER)/.test(e.cls) || /^(baranda|cerramiento)$/.test(e.kind));
const GROUND = /GRAMA|CESPED|TIERRA|\bVEG\b|ADOQUIN|\bANDEN|PARQUEADER|\bVIA\b/;

// Pisos con muros. Dos niveles a menos de 1,5 m son el mismo entrepiso: queda el que tiene más muros.
function deckLevels(elements) {
  const out = [];
  for (const l of levelsOf(elements).filter(l => l.walls)) { const last = out.at(-1); if (last && l.z - last.z < 1.5) { if (l.walls > last.walls) out[out.length - 1] = l; } else out.push(l); }
  return out;
}

function makeDeck(level, top, elements, extra, spaces) {
  const lo = level.z + BAND[0], hi = level.z + BAND[1], inBand = m => m.min[2] < hi && m.max[2] > lo;
  const solids = [...elements.filter(isBarrier), ...extra].filter(e => inBand(e.mesh)), leaves = elements.filter(e => isLeaf(e) && inBand(e.light)), own = spaces.filter(s => s.mesh.min[2] < level.z + 1 && s.mesh.max[2] > level.z + 1);
  // Pisos y cielos de este nivel: cierran los espacios que no tienen muros por todos los lados. Los cielos van primero para que mande el piso.
  const covers = elements.filter(e => e.mesh && !GROUND.test(words(`${e.type} ${e.material}`)) && (e.kind === "piso" ? Math.abs(e.mesh.max[2] - level.z) < 0.6 : e.kind === "cielo" && e.mesh.min[2] > level.z + 1.8 && e.mesh.min[2] < (top ?? level.z + 4) + 0.3)).sort((a, b) => (a.kind === "piso") - (b.kind === "piso") || b.area - a.area);
  const all = [...covers.map(e => e.mesh), ...solids.map(e => e.mesh), ...leaves.map(e => e.light), ...own.map(s => s.mesh)];
  if (!solids.length && !leaves.length && !own.length) return null;
  const min = [0, 1].map(k => Math.min(...all.map(m => m.min[k])) - 0.5), max = [0, 1].map(k => Math.max(...all.map(m => m.max[k])) + 0.5);
  const cell = Math.max(CELL, Math.sqrt((max[0] - min[0]) * (max[1] - min[1]) / 6e6)), nx = Math.ceil((max[0] - min[0]) / cell), ny = Math.ceil((max[1] - min[1]) / cell);
  const owner = new Int32Array(nx * ny), room = new Int32Array(nx * ny), items = [null], deck = { ...level, top, cell, nx, ny, min, owner, room, items, rooms: [] };
  deck.index = (x, y) => { const i = Math.floor((x - min[0]) / cell), j = Math.floor((y - min[1]) / cell); return i < 0 || j < 0 || i >= nx || j >= ny ? -1 : j * nx + i; };
  const cells = (m, gap, visit) => {
    const from = k => Math.max(0, Math.floor((m.min[k] - gap - min[k]) / cell)), to = (k, n) => Math.min(n - 1, Math.floor((m.max[k] + gap - min[k]) / cell));
    for (let j = from(1); j <= to(1, ny); j++) for (let i = from(0); i <= to(0, nx); i++) visit(j * nx + i, min[0] + (i + 0.5003) * cell, min[1] + (j + 0.4996) * cell);
  };
  // Primero lo delgado, para que el muro mande sobre su enchape.
  const thick = e => (e.thickness ?? 1) >= THIN_OWNER;
  solids.sort((a, b) => thick(a) - thick(b));
  for (const e of solids) {
    const n = items.push({ e, thin: !thick(e) }) - 1;
    cells(e.mesh, 0, (c, x, y) => { const s = spans(e.mesh, x, y); if (s === null) { owner[c] = n; return; } for (let i = 0; i < s.length; i += 2) if (s[i] < hi && s[i + 1] > lo) { owner[c] = n; return; } });
  }
  const walls = solids.filter(e => thick(e));
  for (const e of leaves) {
    const n = items.push({ e, thin: true, leaf: true }) - 1;
    for (const p of e.light.plan) { const c = deck.index(p[0], p[1]); if (c >= 0 && !(owner[c] && !items[owner[c]].thin)) owner[c] = n; }
    // El vano de la puerta se cierra con el dintel del muro que la aloja.
    if (/^IFCDOOR/.test(e.cls)) for (const w of walls) if (near(w.mesh, e.light, 0.02)) cells(e.light, 0.02, (c, x, y) => { if (!owner[c] && spans(w.mesh, x, y)?.length) owner[c] = n; });
  }

  // Espacios que trae el modelo.
  for (const s of own) {
    const r = { deck, space: s, cells: 0 }, n = deck.rooms.push(r);
    cells(s.mesh, 0, (c, x, y) => { if (!room[c] && (!owner[c] || items[owner[c]].thin) && spans(s.mesh, x, y)?.length !== 0) { room[c] = n; r.cells++; } });
  }
  // Lo demás se llena desde afuera y luego zona por zona. Un cierre de una celda tapa rendijas de hasta 10 cm.
  const shut = new Uint8Array(nx * ny), stack = new Int32Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) if (owner[j * nx + i]) for (let b = Math.max(0, j - 1); b <= Math.min(ny - 1, j + 1); b++) for (let a = Math.max(0, i - 1); a <= Math.min(nx - 1, i + 1); a++) shut[b * nx + a] = 1;
  const flood = (start, n, free = d => !room[d]) => {
    let size = 0, last = 0; stack[last++] = start; room[start] = n;
    while (last) { const c = stack[--last], x = c % nx; size++; for (const d of [x ? c - 1 : -1, x < nx - 1 ? c + 1 : -1, c - nx, c + nx]) if (d >= 0 && d < room.length && !shut[d] && free(d)) { room[d] = n; stack[last++] = d; } }
    return size;
  };
  flood(0, -1);
  for (let c = 0; c < room.length; c++) if (!room[c] && !shut[c]) {
    const r = { deck, cells: 0 }, n = deck.rooms.push(r);
    r.cells = flood(c, n);
  }
  // Donde no hay muros que cierren, o cierran una zona enorme, la zona es la huella de su piso o de su cielo.
  if (covers.length) {
    const cover = new Int32Array(nx * ny), k = Math.round(0.3 / cell), wide = new Set([-1]), tried = new Set();
    covers.forEach((e, i) => cells(e.mesh, 0, (c, x, y) => { if (spans(e.mesh, x, y)?.length !== 0) cover[c] = i + 1; }));
    deck.rooms.forEach((r, i) => { if (!r.space && r.cells * cell * cell > 120) wide.add(i + 1); });
    for (let c = 0; c < room.length; c++) if (cover[c] && !shut[c] && wide.has(room[c]) && !tried.has(c)) {
      const from = room[c], id = cover[c], r = { deck, cells: 0, open: from === -1, cover: covers[id - 1] }, n = deck.rooms.push(r);
      r.cells = flood(c, n, d => room[d] === from && cover[d] === id);
      // stack conserva solo lo pendiente: la zona se recorre otra vez para saber si es un espacio o la franja que sobra bajo una fachada.
      const mine = []; for (let j = Math.floor(c / nx), empty = 0; j < ny && !empty; j++) { empty = 1; for (let d = j * nx; d < (j + 1) * nx; d++) if (room[d] === n) { mine.push(d); empty = 0; } }
      const core = mine.filter(d => [d - k, d + k, d - k * nx, d + k * nx].every(q => room[q] === n)).length;
      if (r.cells * cell * cell < SMALLEST || core < 0.05 * r.cells) { for (const d of mine) { room[d] = from; tried.add(d); } deck.rooms.pop(); }
      else if (from > 0) deck.rooms[from - 1].cells -= r.cells;
    }
  }
  // La celda que se cerró de más vuelve al espacio vecino.
  const grown = [];
  for (let c = 0; c < room.length; c++) if (!room[c] && !owner[c]) { const x = c % nx, y = (c - x) / nx, d = [x ? c - 1 : -1, x < nx - 1 ? c + 1 : -1, y ? c - nx : -1, y < ny - 1 ? c + nx : -1, x && y ? c - nx - 1 : -1, x < nx - 1 && y ? c - nx + 1 : -1, x && y < ny - 1 ? c + nx - 1 : -1, x < nx - 1 && y < ny - 1 ? c + nx + 1 : -1].find(d => d >= 0 && room[d]); if (d !== undefined) grown.push([c, room[d]]); }
  for (const [c, n] of grown) { room[c] = n; if (n > 0) deck.rooms[n - 1].cells++; }
  const sums = deck.rooms.map(() => [0, 0]);
  for (let c = 0; c < room.length; c++) if (room[c] > 0) { const s = sums[room[c] - 1]; s[0] += c % nx; s[1] += Math.floor(c / nx); }
  deck.rooms.forEach((r, i) => {
    r.area = r.space ? faceArea(r.space.mesh, "losa") : r.cells * cell * cell; r.x = min[0] + (sums[i][0] / r.cells + 0.5) * cell; r.y = min[1] + (sums[i][1] / r.cells + 0.5) * cell;
    // Una rendija entre muros no es un espacio.
    r.real = r.cells > 0 && (r.space || r.area >= SMALLEST);
    r.floor = level.floor; r.kinds = new Map(); r.elements = []; r.doors = new Set(); r.wallArea = 0; r.floorArea = 0;
    r.key = `${level.floor}|${r.space ? r.space.number || r.space.long : ""}|${Math.round(r.x * 2) / 2}|${Math.round(r.y * 2) / 2}`;
  });
  return deck;
}

const deckAt = (decks, z, slack = 0.3) => decks.findLast(d => d.z <= z + slack) || decks[0];
const roomIn = (deck, c) => { const r = c >= 0 && deck.room[c] > 0 ? deck.rooms[deck.room[c] - 1] : null; return r?.real ? r : null; };

// Camina desde una cara hasta el primer espacio, sin cruzar otro muro.
// Una ventana puede cruzar el muro que la aloja: el primero que encuentra.
function walk(deck, e, x, y, dx, dy, far, host) {
  for (let s = 0; s <= far; s += deck.cell / 2) {
    const c = deck.index(x + dx * s, y + dy * s);
    if (c < 0) return null;
    const o = deck.items[deck.owner[c]];
    if (o && o.e !== e && !o.thin && host && o.leaf !== true) { if (host === true) host = o; if (host === o) continue; }
    if (o && o.e !== e && !o.thin) return null;
    const r = roomIn(deck, c);
    if (r && (!o || o.thin)) return r;
    if (deck.room[c] === -1) return null;
  }
  return null;
}

// Área de las dos caras de un muro frente a cada espacio.
function facing(e, decks) {
  const m = e.mesh, axis = sideAxis(m), sides = [new Map(), new Map()], t = m.t, base = deckAt(decks, m.min[2]);
  for (let i = 0; i < m.n; i++) {
    const nx = m.normals[i * 3], ny = m.normals[i * 3 + 1];
    if (!m.areas[i] || Math.abs(m.normals[i * 3 + 2]) > 0.3 || (axis && Math.abs(nx * axis[0] + ny * axis[1]) > 0.7)) continue;
    const out = sides[axis && ny * axis[0] - nx * axis[1] < 0 ? 1 : 0], o = i * 9, side = (a, b) => Math.hypot(t[o + a] - t[o + b], t[o + a + 1] - t[o + b + 1], t[o + a + 2] - t[o + b + 2]), k = Math.max(1, Math.min(60, Math.ceil(Math.max(side(0, 3), side(3, 6), side(0, 6)) / 0.25)));
    for (let a = 0; a < k; a++) for (let b = 0; b < k - a; b++) for (let up = 0; up < (a + b < k - 1 ? 2 : 1); up++) {
      const u = (a + (up ? 0.6667 : 0.3334)) / k, v = (b + (up ? 0.6666 : 0.3332)) / k, p = [0, 1, 2].map(q => t[o + q] + u * (t[o + 3 + q] - t[o + q]) + v * (t[o + 6 + q] - t[o + q]));
      const at = deckAt(decks, p[2], 0.02), r = walk(at.z < base.z ? base : at, e, p[0] + nx * 0.02, p[1] + ny * 0.02, nx, ny, 0.3);
      if (r) out.set(r, (out.get(r) || 0) + m.areas[i] / (k * k));
    }
  }
  // Un enchape solo se ve por una cara.
  const [a, b] = sides, sum = l => [...l.values()].reduce((x, y) => x + y, 0);
  if (e.kind !== "muro") return sum(a) >= sum(b) ? a : b;
  for (const [r, v] of b) a.set(r, (a.get(r) || 0) + v);
  return a;
}

// Parte de una losa, piso o cielo que cae en cada espacio. Lo que queda bajo un muro se reparte con lo demás.
function covering(e, decks) {
  const m = e.mesh, out = new Map(), deck = e.kind === "cielo" || e.kind === "cubierta" ? decks.findLast(d => d.z < m.min[2] - 1) : decks.reduce((a, b) => Math.abs(b.z - m.max[2]) < Math.abs(a.z - m.max[2]) ? b : a);
  if (!deck || (e.kind === "piso" && Math.abs(deck.z - m.max[2]) > 1)) return out;
  const cell = rays(m, 3000, (x, y) => {
    if (spans(m, x, y)?.length === 0) return;
    const c = deck.index(x, y), r = roomIn(deck, c);
    if (r) out.set(r, (out.get(r) || 0) + 1); else if (c < 0 || deck.room[c] === -1) out.set(null, (out.get(null) || 0) + 1);
  });
  for (const [r, n] of out) out.set(r, n * cell);
  return out;
}

const AROUND = Array.from({ length: 16 }, (_, i) => [Math.cos(i * Math.PI / 8), Math.sin(i * Math.PI / 8)]);
// Espacios que rodean una puerta, ventana, panel o baranda.
function beside(e, decks) {
  const b = e.light, out = new Map(), deck = deckAt(decks, b.min[2] + 0.1), middle = [(b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2];
  const from = /^(baranda|cerramiento|guardaescoba|impermeabilizacion|remate|drenaje|demarcacion)$/.test(e.kind) ? b.plan.filter((_, i) => i % Math.ceil(b.plan.length / 40) === 0) : [middle];
  for (const [x, y] of from) { const seen = new Set(AROUND.map(d => walk(deck, e, x, y, ...d, 0.45, e.kind !== "baranda")).filter(Boolean)); for (const r of seen) out.set(r, (out.get(r) || 0) + 1); }
  return out;
}

function inside3(e, decks) {
  const { min, max } = e.box, deck = deckAt(decks, min[2] + 0.1), x = (min[0] + max[0]) / 2, y = (min[1] + max[1]) / 2, votes = new Map();
  const here = roomIn(deck, deck.index(x, y));
  if (here) return here;
  for (let i = 0; i <= 8; i++) for (let j = 0; j <= 8; j++) { const r = roomIn(deck, deck.index(min[0] - 0.05 + i * (max[0] - min[0] + 0.1) / 8, min[1] - 0.05 + j * (max[1] - min[1] + 0.1) / 8)); if (r) votes.set(r, (votes.get(r) || 0) + 1); }
  return [...votes].sort((a, b) => b[1] - a[1])[0]?.[0];
}

const USES = [["Sala comedor", /\bSOFA|COMEDOR|DINING|\bSALA\b|COUCH/], ["Baño", /ONE PIECE|TWO PIECE|LAVAMANOS|SANITARIO|INODORO|TOILET|\bWC\b|DUCHA|SHOWER|\bTINA\b|ORINAL/], ["Cocina", /ESTUFA|CUBIERTA A GAS|COOKTOP|\bHORNO|LAVAPLATOS|FREGADERO|KITCHEN|NEVERA|REFRIGER|NEVECON|COCINA|CAMPANA EXTRACTORA/], ["Ropas", /LAVADERO|LAVADORA|SECADORA|WASHER/], ["Alcoba", /\bCAMA\b|\bBED\b|NOCHERO/]];
const UNIT_NAME = /\b(APARTAMENTO|APARTAESTUDIO|APTO|APT|UNIDAD|VIVIENDA|LOFT)\b[ .#:-]*(?!TIPO)([A-Z]{0,2}-?\d+[A-Z]?|[A-Z]\b)/, UNIT_TYPE = /\bTIPO[ .:-]*([A-Z0-9]+(?:-\d+)?)\b/;
const SHARED = /\bHALL\b(?! (DE )?(ALCOBA|HABITAC))|PUNTO FIJO|PASILLO COMUN|CIRCULACION|ESCALERA|ASCENSOR|LOBBY|PORTERIA|PARQUEADER|GARAJE|SALON SOCIAL|GIMNASIO|CUARTO (TECNICO|DE BASURA|ELECTRICO)|SHUT|TERRAZA COMUN|\bCOMUN/;
const ENTRY = /PRINCIPAL|ENTRADA|ACCESO|CORTAFUEGO|CORTA FUEGO|\bRF\b|SEGURIDAD|ASCENSOR|ELEVATOR|\bENTRY\b|MAIN DOOR/;
const labelOf = e => words(`${e.name} ${e.type}`);

// elements ya medidos. extra: muros y columnas del modelo de estructura, que solo cierran espacios.
// edits: { rooms: { clave: { name, unit } }, units: { nombre: { type } } }. Deja en cada elemento «shares»: [{ room, f }].
async function locate(elements, spaces, extra = [], edits = {}, progress = async () => {}) {
  const levels = deckLevels(elements), decks = [], notes = [];
  for (const [i, l] of levels.entries()) { await progress(`Buscando los espacios de ${l.floor}…`); const d = makeDeck(l, levels[i + 1]?.z, elements, extra, spaces); if (d) decks.push(d); }
  for (const d of decks) if (d.walls >= 8 && !d.rooms.some(r => r.real && r.area < 400)) notes.push(`En ${d.floor} los muros, puertas y ventanas no alcanzan a cerrar ningún espacio. Si los muros estructurales están en otro modelo, elígelo como «Estructura: solo para cerrar espacios».`);
  const surrounded = (e, found) => { e.around = [...found.keys()].filter(Boolean); };   // su espacio se decide cuando se conocen los apartamentos
  let n = 0;
  for (const e of elements) {
    if (n++ % 100 === 0) await progress(`Ubicando elementos en su espacio: ${n} de ${elements.length}…`);
    e.shares = []; e.around = undefined;
    if (!decks.length) continue;
    if (/^(muro|recubrimiento|guardaescoba|impermeabilizacion)$/.test(e.kind) && e.mesh) {
      const found = facing(e, decks), sum = [...found.values()].reduce((a, b) => a + b, 0);
      e.shares = [...found].map(([room, a]) => ({ room, f: a / sum }));
      if (e.kind === "muro" && !e.hidden) for (const [r, a] of found) r.wallArea += a;
    } else if (/^(piso|cielo|cubierta)$/.test(e.kind) && e.mesh) {
      const found = covering(e, decks), sum = [...found.values()].reduce((a, b) => a + b, 0);
      e.shares = sum ? [...found].filter(([, a]) => a > 0.005 * sum).map(([room, a]) => ({ room, f: a / sum })) : [];
      const f = e.shares.reduce((t, s) => t + s.f, 0); e.shares.forEach(s => { s.f /= f; });
      for (const s of e.shares) if (s.room) { (s.room.covers ??= []).push({ e, area: (e.area || 0) * s.f }); if (e.kind === "piso" && !e.hidden) s.room.floorArea += (e.area || 0) * s.f; }
    } else if (e.light?.plan.length && e.kind !== "meson") surrounded(e, beside(e, decks));
    else if (e.box && e.kind !== "estructura") { const r = inside3(e, decks); if (r) e.shares = [{ room: r, f: 1 }]; }
  }

  const rooms = decks.flatMap(d => d.rooms).filter(r => r.real);
  for (const e of elements) {
    if (e.kind === "puerta") e.around?.forEach(r => r.doors.add(e));
    if (e.kind === "baranda") e.around?.forEach(r => { r.rail = true; });
    if (/^(mobiliario|aparato|meson)$/.test(e.kind)) e.shares.forEach(s => (s.room.contents ??= []).push(e));
    if (e.kind === "estructura" && /^IFC(STAIR|RAMP)/.test(e.cls) && e.box && decks.length) { const r = inside3(e, decks); if (r) r.stair = true; }
  }
  nameRooms(rooms, edits);
  const units = nameUnits(rooms, elements, edits, notes);

  for (const e of elements) {
    if (e.around?.length) {
      const last = r => r.common || r.use === DUCT || r.use === BALCONY ? 1 : 0, best = [...e.around].sort((a, b) => last(a) - last(b) || (/^(baranda|cerramiento|fachada|perfil)$/.test(e.kind) ? 0 : a.area - b.area))[0];
      e.shares = [{ room: best, f: 1 }];
    }
    // Sin espacios con forma, vale lo que diga la propiedad del elemento.
    if (!e.shares.length) e.shares = [{ room: said3(e), f: 1 }];
    for (const { room, f } of e.shares) if (room?.kinds && !e.hidden) {
      room.elements.push(e);
      const s = room.kinds.get(e.kind) || { count: 0, area: 0, length: 0, volume: 0 }; s.count += f === 1 ? 1 : 0; for (const m of ["area", "length", "volume"]) s[m] += (e[m] || 0) * f; room.kinds.set(e.kind, s);
    }
  }
  for (const u of units) { u.sums = new Map(); for (const r of u.rooms) for (const [k, s] of r.kinds) { const t = u.sums.get(k) || { count: 0, area: 0, length: 0, volume: 0 }; for (const m in t) t[m] += s[m]; u.sums.set(k, t); } }
  return { rooms, units, notes, decks: decks.map(({ floor, z, cell }) => ({ floor, z, cell })) };
}

// Espacio que solo se conoce por la propiedad del elemento.
const saidRooms = new Map();
function said3(e) {
  if (!e.place && !e.unitSaid) return null;
  const id = `${e.floor}|${e.unitSaid || ""}|${e.place || ""}|${e.unitTypeSaid || ""}`;
  if (!saidRooms.has(id)) saidRooms.set(id, { name: e.place || OUTSIDE, unit: e.unitSaid ? `Apto ${e.unitSaid.replace(/^(APTO|APARTAMENTO)\.?\s*/i, "")}` : undefined, type: e.unitTypeSaid, floor: e.floor, source: "Propiedad" });
  return saidRooms.get(id);
}

const spaceProperty = (s, what) => { const v = find(s.properties, what, { text: true })?.value; return blank(v) ? undefined : v; };
function nameRooms(rooms, edits) {
  for (const r of rooms) {
    const inside = (r.contents || []).map(labelOf), use = USES.filter(([, re]) => inside.some(t => re.test(t))).map(u => u[0]);
    r.uses = use; r.source = r.space ? "Modelo" : "Deducido";
    const given = r.space && [r.space.long, r.space.number].find(s => s && !/^[\d.\-]+$/.test(s));
    // El piso y el cielo también dicen qué es: «impermeabilización duchas», «cielo balcones».
    const tells = re => (r.covers || []).reduce((t, c) => t + (re.test(words(`${c.e.type} ${c.e.material}`)) ? c.area : 0), 0) >= 0.5 * r.area, closet = inside.some(t => /CLOSET|VESTIER/.test(t));
    r.use = given ? cleanName(given) : use.length ? use.map((u, i) => i ? u.toLowerCase() : u).join(" y ") : r.stair ? "Escaleras" : tells(/DUCHA|SHOWER/) ? "Ducha" : tells(/CUBIERTA|\bCB\b/) ? "Cubierta" : tells(/BALCON|TERRAZA/) || r.rail || r.open ? BALCONY : closet ? r.area < 6 ? "Vestier" : "Alcoba" : !r.space && !r.doors.size && r.area < 6 ? DUCT : "";
    r.name = edits.rooms?.[r.key]?.name || r.use || `Espacio de ${r.area.toFixed(1).replace(".", ",")} m²`;
  }
}

// Apartamento de cada espacio: lo que diga el modelo; si no, los espacios unidos por puertas interiores.
function nameUnits(rooms, elements, edits, notes) {
  for (const r of rooms) {
    const s = r.space, text = s && plain([...s.zones, s.type, s.long, s.number].join(" | ")), said = s && spaceProperty(s, "unitOf"), hit = text?.match(UNIT_NAME);
    r.unit = said ? `Apto ${said.replace(/^(APTO|APARTAMENTO)\.?\s*/i, "")}` : hit ? `Apto ${hit[2]}` : s?.zones.length ? cleanName(s.zones[0]) : undefined;
    r.type = s && (spaceProperty(s, "unitType") || (text.match(UNIT_TYPE) && `Tipo ${text.match(UNIT_TYPE)[1]}`)) || undefined;
    r.told = !!r.unit;
    const home = r.uses.some(u => u !== "Ropas");
    r.common = !r.unit && !home && (SHARED.test(plain(r.name)) || !!r.stair);
  }
  const doors = elements.filter(e => e.kind === "puerta" && e.around?.length >= 2), entry = e => ENTRY.test(labelOf(e)) && !/ALCOBA|HABITAC|BANO|CLOSET|VESTIER/.test(labelOf(e));
  // El hall común es el que reúne varias puertas de entrada, o al que da la puerta de la escalera o del ascensor.
  const entries = new Map();
  for (const d of doors) if (entry(d)) for (const r of d.around) entries.set(r, (entries.get(r) || 0) + 1);
  for (const [r, n] of entries) if (n >= 2 && !r.unit && !r.uses.includes("Alcoba") && !r.uses.includes("Cocina") && !r.uses.includes("Baño")) r.common = true;
  // Un mismo piso o cielo que pasa por varios espacios, o un grupo de Revit, los reúne en un apartamento si entre todos hay una sola cocina.
  const cooks = r => r.uses.includes("Cocina") || /COCINA/.test(plain(r.name)), links = [];
  const link = (own, type) => { const list = [...own].filter(r => !r.common && r.use !== DUCT); if (list.filter(cooks).length === 1) { links.push(list); if (type) for (const r of list) r.groupType ??= type; return true; } };
  const inGroup = new Map();
  for (const e of elements) if (e.groups?.length && /^(piso|cielo|mobiliario|aparato|meson|recubrimiento)$/.test(e.kind)) for (const g of e.groups) for (const { room: r, f } of e.shares) if (r?.kinds && (f >= 0.5 || (/^(piso|cielo)$/.test(e.kind) && (e.area || 0) * f >= 0.5 * r.area))) { if (!inGroup.has(g)) inGroup.set(g, new Map()); inGroup.get(g).set(r, (inGroup.get(g).get(r) || 0) + 1); }
  // De los grupos anidados manda el mayor que aún tiene una sola cocina. Un espacio es del grupo que más elementos le pone.
  const best = new Map(); for (const [g, own] of inGroup) if ([...own.keys()].filter(cooks).length === 1) for (const [r, n] of own) if (!(best.get(r)?.n > n) && !(best.get(r)?.n === n && best.get(r).size >= own.size)) best.set(r, { g, n, size: own.size });
  for (const [g, own] of Map.groupBy([...best], ([, b]) => b.g)) if (link(own.map(([r]) => r), g.name)) for (const r of links.at(-1)) r.groupRef = g;
  for (const e of elements) if (/^(piso|cielo)$/.test(e.kind) && e.shares.length > 1) link(e.shares.filter(s => s.room?.kinds && !s.room.told && (e.area || 0) * s.f >= Math.max(0.5, 0.3 * s.room.area)).map(s => s.room));
  // Una circulación con puertas hacia varios de esos apartamentos es zona común.
  const kitchenOf = new Map(); for (const own of links) { const k = own.find(cooks); for (const r of own) kitchenOf.set(r, k); }
  for (const r of rooms) if (!kitchenOf.has(r) && !r.unit && !r.uses.length) { const near = new Set([...r.doors].flatMap(d => d.around).map(x => kitchenOf.get(x)).filter(Boolean)); if (near.size > 1) r.common = true; }
  let parent; const top = r => { while (parent.get(r) !== r) r = parent.get(r); return r; };
  // Dos grupos de Revit distintos nunca son el mismo apartamento. Lo que está fuera del grupo solo se le une si es pequeño (un ducto, un clóset) o si comparte su piso.
  const side = new Map(), bind = (a, b, sure) => {
    const x = top(a), y = top(b), g = side.get(x), h = side.get(y);
    if (x === y || (g && h && g !== h) || (!sure && !!g !== !!h && (g ? b : a).area >= 6)) return;
    parent.set(x, y); if (g) side.set(y, g);
  };
  const join = () => {
    parent = new Map(rooms.map(r => [r, r]));
    side.clear(); for (const r of rooms) if (r.groupRef) side.set(r, r.groupRef);
    for (const own of links) { const list = own.filter(r => !r.common); for (const r of list) bind(r, list[0], true); }
    for (const d of doors) if (!entry(d)) for (const [a, b] of d.around.flatMap((a, i) => d.around.slice(i + 1).map(b => [a, b]))) if (!a.common && !b.common && !(a.told && b.told) && a.use !== DUCT && b.use !== DUCT) bind(a, b);
    return Map.groupBy(rooms.filter(r => !r.common && r.use !== DUCT), top);
  };
  // Varias cocinas unidas por puertas son varios apartamentos: el hall es el espacio que, al quitarlo, las separa.
  const kitchens = own => own.filter(cooks).length;
  for (const own of [...join().values()].filter(own => kitchens(own) > 1)) for (const r of own.filter(r => !r.told && !r.uses.length && r.doors.size > 1).sort((a, b) => b.doors.size - a.doors.size)) {
    if (kitchens(join().get(top(own.find(x => kitchens([x])))) || []) < 2) break;
    r.common = true;
    const groups = join(), rest = new Set(own.filter(x => !x.common).map(top));
    if ([...rest].filter(t => kitchens(groups.get(t))).length < 2) r.common = false;
  }
  join();
  // Un balcón o patio se une por su ventana corrediza.
  const alone = r => !r.told && !r.common && r.use !== DUCT && !doors.some(d => d.around.includes(r));
  for (const w of elements) if (/^(ventana|fachada)$/.test(w.kind) && w.around?.length === 2) { const [a, b] = w.around; if (alone(a) !== alone(b) && !a.common && !b.common && a.use !== DUCT && b.use !== DUCT) {
    bind(a, b);
    const out = alone(a) ? a : b; if (!out.space && !out.use) { out.use = /CABINA|DUCHA/.test(labelOf(w)) ? "Ducha" : BALCONY; if (/^Espacio de /.test(out.name)) out.name = out.use; }
  } }

  // Un apartamento de un grupo de Revit con varios balcones conserva los que cubren los pisos o cielos de su grupo. El resto es exterior encerrado por la fachada.
  const covered = new Map();
  for (const e of elements) if (/^(piso|cielo)$/.test(e.kind) && e.groups?.length) for (const { room: r, f } of e.shares) if (e.groups.includes(side.get(parent.has(r) && top(r)))) covered.set(r, (covered.get(r) || 0) + (e.area || 0) * f);
  for (const [t, own] of Map.groupBy(rooms.filter(r => !r.common && r.use === BALCONY && !r.told), top)) if (side.has(t) && own.length > 1) {
    const mine = own.filter(r => (covered.get(r) || 0) >= 0.3 * r.area), keep = mine.length ? mine : [own.reduce((a, b) => b.area < a.area ? b : a)];
    for (const r of own) if (!keep.includes(r)) { r.common = true; r.use = r.name = OUTDOOR; }
    for (const r of own) r.cover = { type: side.get(t).name, share: (covered.get(r) || 0) / r.area };
  }

  const groups = [...Map.groupBy(rooms.filter(r => !r.common && r.use !== DUCT), top).values()], order = new Map();
  // Donde las viviendas tienen su cama, un grupo con baño o cocina pero sin cama es un salón, un local o un servicio común.
  const lived = groups.filter(own => own.some(r => r.uses.includes("Alcoba"))), beds = lived.length >= 3 && lived.length >= groups.filter(own => own.some(r => r.uses.length)).length / 2;
  for (const own of groups.sort((a, b) => a[0].x - b[0].x || a[0].y - b[0].y)) {
    const told = own.find(r => r.unit), home = own.some(r => r.uses.some(u => u === "Baño" || u === "Cocina" || u === "Alcoba") || /BANO|COCINA|ALCOBA|HABITACION|DORMITORIO/.test(plain(r.name)));
    if (told) { for (const r of own) { r.unit ??= told.unit; r.type ??= own.find(x => x.type)?.type; } continue; }
    // Sin baño, cocina ni alcoba y dando a una zona común, es un depósito, un cuarto técnico u otra zona común.
    if (!home || (beds && !lived.includes(own))) { for (const r of own) r.common = true; continue; }
    const f = own[0].floor, n = (order.get(f) || 0) + 1; order.set(f, n);
    for (const r of own) { r.unit = `${f} · Apto ${n}`; r.guessed = true; }
  }
  for (const r of rooms) {
    const fixed = edits.rooms?.[r.key]?.unit;
    if (fixed) { r.unit = fixed; r.common = plain(fixed) === plain(COMMON); r.guessed = false; }
    if (r.common) { r.unit = COMMON; if (!r.use && !edits.rooms?.[r.key]?.name) r.name = `Hall o circulación de ${r.area.toFixed(1).replace(".", ",")} m²`; }
    r.unit ??= r.use === DUCT ? DUCT : NO_UNIT;
  }
  // Un modelo sin camas: los espacios habitables que quedan sin nombre son sus alcobas.
  if (!rooms.some(r => r.uses.includes("Alcoba"))) for (const r of rooms) if (r.unit && r.guessed && !r.common && !r.use && !r.space && r.area >= 5 && !edits.rooms?.[r.key]?.name) r.name = r.use = "Alcoba o estudio";
  for (const [name, own] of Map.groupBy(rooms.filter(r => r.unit && !r.common && r.guessed), r => r.unit)) if (kitchens(own) > 1) notes.push(`${name} reúne ${kitchens(own)} cocinas: probablemente son varios apartamentos. Sepáralos en la tabla de espacios.`);
  const units = [...Map.groupBy(rooms, r => r.unit)].map(([name, own]) => ({ name, rooms: own, area: own.reduce((t, r) => t + r.area, 0), common: [COMMON, DUCT, NO_UNIT].includes(name), type: own.find(r => r.type)?.type || own.find(r => r.groupType && !r.common)?.groupType, guessed: own.some(r => r.guessed), floor: own[0].floor }));
  // Mismo tipo: los mismos usos y los mismos espacios interiores, con hasta 4 % o 25 dm² de diferencia. El balcón y el espejo no cambian el tipo.
  const sign = u => ["Baño", "Cocina", "Alcoba"].map(k => u.rooms.filter(r => r.uses.includes(k) || plain(r.name).startsWith(plain(k))).length).join(), found = [];
  for (const u of units.filter(u => !u.common && !u.type).map(u => [u, u.rooms.filter(r => r.use !== BALCONY).map(r => r.area).sort((a, b) => b - a)]).map(([u, inner]) => Object.assign(u, { inner, indoor: inner.reduce((t, a) => t + a, 0) })).sort((a, b) => b.indoor - a.indoor)) {
    let t = found.find(t => t.sign === sign(u) && t.inner.length === u.inner.length && t.inner.every((a, i) => Math.abs(a - u.inner[i]) <= Math.max(0.25, 0.04 * a)));
    if (!t) { t = { sign: sign(u), inner: u.inner, name: `Tipo ${letter(found.length)} (${Math.round(u.indoor)} m²)` }; found.push(t); }
    u.type = t.name; u.typeGuessed = true;
  }
  for (const u of units) { if (edits.units?.[u.name]?.type) { u.type = edits.units[u.name].type; u.typeGuessed = false; } if (u.common) u.type = u.name; for (const r of u.rooms) r.type = u.type; }
  return units.sort((a, b) => a.common - b.common || a.name.localeCompare(b.name, "es", { numeric: true }));
}
const letter = n => (n >= 26 ? String.fromCharCode(64 + Math.floor(n / 26)) : "") + String.fromCharCode(65 + n % 26);
