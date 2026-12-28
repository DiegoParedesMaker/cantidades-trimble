"use strict";
// Forma exacta según las propiedades del visor, conexiones entre tubos y accesorios, y lo que de ellas se deduce. Usa redes.js.

// ---- Forma ---- Trimble escribe las longitudes en mm; aquí todo queda en metros.
function geometryOf(raw) {
  const set = n => (raw.properties || []).find(s => nameKey(s.name) === n), read = (s, n, k = 1000) => { const p = s?.properties?.find(p => nameKey(p.name) === n), v = p && toNumber(p.value); return typeof v === "number" ? v / k : undefined; }, triple = (s, names, k) => { const v = names.map(n => read(s, n, k)); return v.every(Number.isFinite) ? v : undefined; };
  const ex = set("EXTRUSION"), box = set("ORIENTEDBOUNDINGBOX"), disc = read(set("IFCCIRCLEPROFILE"), "RADIUS") || read(set("IFCCIRCLEHOLLOWPROFILE"), "RADIUS"), rect = set("IFCRECTANGLEPROFILE") || set("IFCRECTANGLEHOLLOWPROFILE"), out = {};
  const a = triple(ex, ["ORIGINX", "ORIGINY", "ORIGINZ"]), v = triple(ex, ["EXTRUSIONX", "EXTRUSIONY", "EXTRUSIONZ"]), length = v && Math.hypot(...v);
  if (a && length > 0) {
    const w = read(rect, "XDIM"), h = read(rect, "YDIM");
    if (disc > 0 || (w > 0 && h > 0)) {
      out.shape = { a, b: a.map((q, i) => q + v[i]), length, up: Math.abs(v[2]) / length, options: [length], ...(disc > 0 ? { od: 2 * disc } : { w, h }) };
      const x = triple(ex, ["XDIRX", "XDIRY", "XDIRZ"], 1), u = v.map(q => q / length), side = x && Math.abs(dot3(x, u)) < 0.1 ? x : perpendicular(u);
      out.body = bodyFrom(a.map((q, i) => q + v[i] / 2), [u, side, cross3(u, side)], [length / 2, disc || w / 2, disc || h / 2]);
    }
  }
  const c = triple(box, ["OX", "OY", "OZ"]);
  if (!out.body && c) {
    let half = ["X", "Y", "Z"].map(q => triple(box, ["X", "Y", "Z"].map(r => q + r), 1));
    if (half.every(Boolean)) {
      // Los medios lados llegan sin unidad. Se toman en mm, salvo que la caja del visor diga que están en metros.
      const big = Math.max(...half.map(q => Math.hypot(...q))), seen = raw.box && Math.max(...["x", "y", "z"].map(q => raw.box.max[q] - raw.box.min[q])) / 2;
      if (!(seen > 0 && big < 100 && Math.abs(Math.log(big / seen)) < Math.abs(Math.log(big / 1000 / seen)))) half = half.map(q => q.map(r => r / 1000));
      const l = half.map(q => Math.hypot(...q));
      if (l.every(q => q > 0)) out.body = bodyFrom(c, half.map((q, i) => q.map(r => r / l[i])), l);
    }
  }
  return out;
}
const dot3 = (p, q) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2], cross3 = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]], minus = (p, q) => [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
const perpendicular = u => { const c = cross3(u, Math.abs(u[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0]), l = Math.hypot(...c); return c.map(q => q / l); };
function bodyFrom(c, u, l) { const r = [0, 1, 2].map(k => l[0] * Math.abs(u[0][k]) + l[1] * Math.abs(u[1][k]) + l[2] * Math.abs(u[2][k])); return { c, u, l, min: c.map((q, k) => q - r[k]), max: c.map((q, k) => q + r[k]) }; }
const bodyOfBox = b => bodyFrom(b.min.map((q, k) => (q + b.max[k]) / 2), [[1, 0, 0], [0, 1, 0], [0, 0, 1]], b.min.map((q, k) => Math.max(1e-4, (b.max[k] - q) / 2)));
const gapTo = (body, p) => { const d = minus(p, body.c); return Math.hypot(...body.u.map((u, i) => Math.max(0, Math.abs(dot3(d, u)) - body.l[i]))); };
// Dos cajas giradas se tocan si ningún eje las separa.
function touching(p, q, slack) {
  const d = minus(q.c, p.c), reach = (b, a) => b.l[0] * Math.abs(dot3(b.u[0], a)) + b.l[1] * Math.abs(dot3(b.u[1], a)) + b.l[2] * Math.abs(dot3(b.u[2], a));
  const apart = a => { const n = Math.hypot(...a); return n > 1e-6 && Math.abs(dot3(d, a)) > reach(p, a) + reach(q, a) + slack * n; };
  return !p.u.some(apart) && !q.u.some(apart) && !p.u.some(a => q.u.some(b => apart(cross3(a, b))));
}

// ---- Conexiones ----
const NEAR = 0.015, CELL = 0.25, FAR = 1e5;   // 15 mm de holgura; más lejos de 100 km, la caja del visor pierde precisión
const JOINED = /^(tuberia|conduit|ducto)$/, JOINS = /^(accesorio|valvula)$/;
const cellKey = (x, y, z) => ((x & 0x1ffff) * 0x20000 + (y & 0x1ffff)) * 0x20000 + (z & 0x1ffff);
const portsOf = e => e.kind === "valvula" ? 2 : { "Tapón": 1, Tee: 3, "Tee-yee": 3, Yee: 3, "Derivación": 3, Cruz: 4 }[e.form] || 2;
// 50 mm y 2" son la misma medida al comparar bocas.
const canon = s => s.outer ? s.d : s.d ? (Math.abs(s.d - Math.round(s.d)) < 0.05 && DN[Math.round(s.d)] ? DN[Math.round(s.d)] * INCH : s.d) : 0;
const sameSize = (p, q) => p.d && q.d ? Math.abs(canon(p) - canon(q)) <= 0.05 * Math.max(canon(p), canon(q)) : !p.d && !q.d && sectionName(p.w, p.h) === sectionName(q.w, q.h);
const extentOf = s => s.d || Math.max(s.w, s.h);
const distinct = list => list.reduce((out, s) => out.some(t => sameSize(s, t)) ? out : [...out, s], []).sort((p, q) => extentOf(q) - extentOf(p));

function connectNets(elements) {
  const stats = { extremos: 0, conectados: 0, libres: 0, accesorios: 0, conTubos: 0, deducidos: 0, componentes: 0 }, joints = [], parent = new Map();
  const root = e => { let r = e; while (parent.get(r) !== r) r = parent.get(r); while (parent.get(e) !== r) { const next = parent.get(e); parent.set(e, r); e = next; } return r; }, unite = (p, q) => parent.set(root(p), root(q));
  for (const own of Map.groupBy(elements, e => e.modelId).values()) {
    const pipes = own.filter(e => JOINED.test(e.kind) && e.a), fits = own.filter(e => JOINS.test(e.kind) && e.body);
    for (const e of [...pipes, ...fits]) { parent.set(e, e); e.ports = []; e.links = []; }
    const grid = new Map(), ends = [];
    for (const f of fits) {
      const lo = f.body.min.map(q => Math.floor((q - NEAR) / CELL)), hi = f.body.max.map(q => Math.floor((q + NEAR) / CELL));
      if (hi.some((q, k) => q - lo[k] > 40)) continue;   // más de 10 m no es un accesorio
      for (let x = lo[0]; x <= hi[0]; x++) for (let y = lo[1]; y <= hi[1]; y++) for (let z = lo[2]; z <= hi[2]; z++) { const k = cellKey(x, y, z), at = grid.get(k); at ? at.push(f) : grid.set(k, [f]); }
    }
    // Cada extremo pertenece a la pieza más cercana; si está dentro de varias, a la más pequeña (el buje o el acople, no la tee).
    for (const e of pipes) for (const p of [e.a, e.b]) {
      const end = { e, p }; let best, near = Infinity, size = Infinity; ends.push(end);
      for (const f of grid.get(cellKey(...p.map(q => Math.floor(q / CELL)))) || []) { const gap = gapTo(f.body, p); if (gap > NEAR) continue; const step = Math.round(gap * 500), volume = f.body.l[0] * f.body.l[1] * f.body.l[2]; if (step < near || (step === near && volume < size)) { best = f; near = step; size = volume; } }
      if (best) { end.f = best; best.ports.push({ e, p, size: e.sizes[0] }); unite(e, best); }
    }
    // Tubo con tubo, sin pieza entre los dos.
    const loose = new Map();
    for (const end of ends) if (!end.f) { const c = end.p.map(q => Math.floor(q / CELL)); let other; for (let i = 0; i < 27 && !other; i++) other = (loose.get(cellKey(c[0] + i % 3 - 1, c[1] + (i / 3 | 0) % 3 - 1, c[2] + (i / 9 | 0) - 1)) || []).find(o => !o.f && o.e !== end.e && Math.hypot(...minus(o.p, end.p)) < 0.005); if (other) { end.f = other.f = true; unite(end.e, other.e); joints.push([end.e, other.e, end.p]); } else { const k = cellKey(...c), at = loose.get(k); at ? at.push(end) : loose.set(k, [end]); } }
    stats.extremos += ends.length; stats.libres += ends.filter(x => !x.f).length;
    // Pieza con pieza: una tee con su buje, un codo con su acople.
    const seen = new Set(), number = new Map(fits.map((f, i) => [f, i]));
    for (const at of grid.values()) for (let i = 0; i < at.length; i++) for (let j = i + 1; j < at.length; j++) {
      const [f, g] = number.get(at[i]) < number.get(at[j]) ? [at[i], at[j]] : [at[j], at[i]], id = number.get(f) * fits.length + number.get(g);
      if (seen.has(id)) continue;
      seen.add(id);
      if (f.ports.length + f.links.length < portsOf(f) && g.ports.length + g.links.length < portsOf(g) && touching(f.body, g.body, 0.004)) { f.links.push(g); g.links.push(f); unite(f, g); }
    }
    // Una tee mecánica abraza el tubo principal sin cortarlo.
    for (const f of fits) if (portsOf(f) > 2 && f.ports.length + f.links.length < 3) for (const e of pipes) {
      const v = minus(e.b, e.a), l = dot3(v, v), t = dot3(minus(f.body.c, e.a), v) / l;
      if (l > 0 && t > 0 && t < 1 && !f.ports.some(p => p.e === e) && gapTo(f.body, e.a.map((q, i) => q + t * v[i])) === 0 && Math.hypot(...minus(e.a.map((q, i) => q + t * v[i]), f.body.c)) < Math.max(e.od || 0, 0.05)) { f.ports.push({ e, size: e.sizes[0], through: true }); unite(f, e); break; }
    }
    deduceSizes(fits);
    stats.accesorios += fits.length; stats.conTubos += fits.filter(f => f.ports.length).length; stats.deducidos += fits.filter(f => f.sizeSource === DEDUCED).length;
  }
  stats.conectados = stats.extremos - stats.libres;
  const groups = new Map(); for (const e of parent.keys()) { const r = root(e), at = groups.get(r); at ? at.push(e) : groups.set(r, [e]); }
  let n = 0; for (const list of groups.values()) if (list.length > 1) { n++; for (const e of list) e.group = n; }
  stats.componentes = n;
  return { joints, stats, groups: [...groups.values()].filter(l => l.length > 1) };
}

const DEDUCED = "Deducido por los tubos conectados";
// El accesorio toma la medida de sus tubos. Sin tubos propios, la de la pieza vecina; una reducción ofrece su otra boca.
function deduceSizes(fits) {
  const reducer = f => f.form === "Reducción", told = new Map(fits.map(f => [f, f.sizes])), of = new Map(), fromPipes = new Map(fits.map(f => [f, distinct(f.ports.map(p => p.size).filter(Boolean))]));
  const known = f => of.get(f) || [];
  const offer = (f, to) => {
    const own = known(f);
    if (own.length === 1) return reducer(f) && !told.get(f).length ? undefined : own[0];
    if (reducer(f) && own.length === 2) { const pipes = fromPipes.get(f); if (pipes.length === 1) return own.find(s => !sameSize(s, pipes[0])); const mine = fromPipes.get(to); return mine.length === 1 && own.find(s => sameSize(s, mine[0])) || own[0]; }
    return undefined;
  };
  for (let round = 0; round < 8; round++) {
    let changed = false; const next = new Map();
    for (const f of fits) {
      const near = f.links.map(g => offer(g, f)).filter(Boolean), all = distinct([...(told.get(f).length && (!reducer(f) || told.get(f).length > 1) ? told.get(f) : [...told.get(f), ...fromPipes.get(f), ...near])]), sizes = reducer(f) && all.length > 2 ? [all[0], all.at(-1)] : all;
      if (sizes.length !== known(f).length || sizes.some((s, i) => !sameSize(s, known(f)[i]))) changed = true;
      next.set(f, sizes);
    }
    for (const [f, s] of next) of.set(f, s);
    if (!changed) break;
  }
  for (const f of fits) {
    const sizes = known(f), pipes = fromPipes.get(f), own = told.get(f);
    if (own.length && (!reducer(f) || own.length > 1)) { f.clash = f.kind === "accesorio" && pipes.length > 0 && !pipes.some(p => own.some(s => sameSize(p, s))); continue; }
    if (!sizes.length) continue;
    // Codo, unión o válvula con dos medidas: vale la mayor y falta la reducción.
    if (portsOf(f) === 2 && !reducer(f) && sizes.length > 1) { f.change = [sizes[0], sizes.at(-1)]; f.sizes = [sizes[0]]; } else f.sizes = sizes.slice(0, 4);
    f.sizeSource = DEDUCED; f.size = extentOf(f.sizes[0]);
    f.half = reducer(f) && f.sizes.length === 1;
    f.sizeName = f.sizes.map(partName).join(" x ") + (f.half ? " x ?" : "");
  }
}

// ---- Materialidad y red por lo que tienen conectado ----
function refineByConnections(elements, groups, edits) {
  // Todos los tubos conectados son de otra materialidad: manda lo conectado y queda la alerta.
  for (const f of elements) if (f.kind === "accesorio" && f.ports?.length) {
    const own = [...new Set(f.ports.map(p => p.e.family).filter(x => x !== NO_MATERIAL))];
    if (own.length === 1 && own[0] !== f.family && (f.family === NO_MATERIAL || f.ports.length > 1)) { if (f.family !== NO_MATERIAL) f.familyWas = f.family; f.family = own[0]; f.familySource = DEDUCED; }
  }
  for (const list of groups) {
    for (const [disc, own] of Map.groupBy(list, e => e.disc)) {
      const votes = [...Map.groupBy(own.filter(e => !NET[e.net].vague), e => e.net)].map(([net, l]) => [net, l.length]).sort((p, q) => q[1] - p[1]), all = votes.reduce((t, v) => t + v[1], 0);
      if (disc !== "otra" && votes.length && votes[0][1] >= 0.6 * all) for (const e of own) if (NET[e.net].vague) { e.net = votes[0][0]; e.netSource = "Red a la que está conectado"; }
    }
  }
  for (const e of elements) { e.netKey = `${plain(e.model).replace(/\.\w+$/, "")}|${e.system}|${e.net}`; if (NET[edits.nets[e.netKey]]) Object.assign(e, { net: edits.nets[e.netKey], netSource: "Asignada por ti", disc: NET[edits.nets[e.netKey]].disc }); }
}

// ---- Lo que el modelo no trae y la red pide ----
// Manual de Pavco Colombia para PVC sanitaria: bujes y piezas reducidas que existen.
const inch2 = (p, q) => `${p}x${q}`, SANITARY = { bushing: new Set(["2x1.5", "3x1.5", "3x2", "4x2", "4x3", "6x4", "8x4", "8x6", "10x6", "10x8"]), Tee: new Set(["2x1.5", "3x2", "4x2", "4x3", "6x4"]), Yee: new Set(["3x2", "4x2", "4x3", "6x4"]) };
const listed = (kind, [p, q]) => SANITARY[kind].has(inch2(Math.round(canon(p) / INCH * 100) / 100, Math.round(canon(q) / INCH * 100) / 100));
// Largo comercial en metros; 0 = no se calcula. Pavco Colombia: presión y sanitaria 6 m, conduit 3 m con campana. Los demás son supuestos editables.
const COMMERCIAL = { "PVC presión": 6, "PVC sanitaria": 6, "PVC ventilación y lluvias": 6, "CPVC": 3, "Conduit PVC": 3, "EMT": 3, "IMC": 3, "Acero": 6, "Acero galvanizado": 6, "Cobre": 6, "PE-AL-PE": 0, "Polietileno": 0 };
// Separación máxima entre soportes, en metros: [horizontal, vertical]. NTC 1500:2023, tabla 4.8.5.
const SUPPORT = { "PVC": [1.2, 3], "PVC presión": [1.2, 3], "PVC sanitaria": [1.2, 3], "PVC ventilación y lluvias": [1.2, 3], "CPVC": [1.2, 3, 0.9], "PE-AL-PE": [0.8, 1.2], "Polipropileno": [1.2, 3, 0.8], "Cobre": [3, 3, 1.8], "Acero": [3.7, 4.6], "Acero galvanizado": [3.7, 4.6], "Acero inoxidable": [3, 3], "Hierro fundido": [1.5, 4.6] };
const SMALL = { "CPVC": 1, "Polipropileno": 1, "Cobre": 1.25 };   // hasta este diámetro, en pulgadas, vale la tercera cifra
const rise = e => Math.abs(e.b[2] - e.a[2]) / Math.max(1e-6, Math.hypot(...minus(e.b, e.a)));   // 0: horizontal; 1: vertical
const LEVEL = 0.1, STEEP = 0.95;
function supportStep(e) {
  const s = SUPPORT[e.family]; if (!s) return undefined;
  if (rise(e) > 0.7) return s[1];
  return s[2] && e.sizes[0]?.d && canon(e.sizes[0]) <= SMALL[e.family] * INCH * 1.05 ? s[2] : s[0];
}
function impliedBy(elements, joints, lengths) {
  const out = [], drain = f => /^PVC (sanitaria|ventilación)/.test(f || ""), add = (e, what, sizeName, size, n, why, list) => out.push({ e, floor: e.floor, what, sizeName, size, n, why, elements: list });
  const reduce = (e, pair, why, list) => pair.every(s => s.d) && add(e, e.disc === "elec" || e.disc === "tel" ? "Reducción" : "Buje o reducción", pair.map(partName).join(" x "), pair[0].d, 1, `${why}${drain(e.family) && !listed("bushing", pair) ? " Pavco no lista ese buje en PVC sanitaria: puede necesitar dos." : ""}`, list);
  for (const [p, q] of joints) if (p.sizes[0] && q.sizes[0] && !sameSize(p.sizes[0], q.sizes[0])) reduce(p, distinct([p.sizes[0], q.sizes[0]]), "Dos tubos de distinto diámetro se tocan sin pieza entre ellos.", [p, q]);
  for (const f of elements) {
    if (f.change) reduce(f, f.change, `${f.form ? f.form.replace(/ \d.*/, "") : EK[f.kind].name} con tubos de distinto diámetro.`, [f, ...f.ports.map(p => p.e)]);
    const table = f.sizeSource === DEDUCED && drain(f.family) && f.sizes.length > 1 && SANITARY[f.form === "Tee-yee" ? "Yee" : f.form] && (f.form === "Tee" ? "Tee" : "Yee");
    if (table && f.sizes.every(s => s.d)) for (const s of f.sizes.slice(1)) if (!listed(table, [f.sizes[0], s])) reduce(f, [f.sizes[0], s], `Pavco no lista una ${f.form.toLowerCase()} reducida de esas medidas.`, [f]);
    const long = lengths[f.family] ?? COMMERCIAL[f.family];
    if (JOINED.test(f.kind) && f.kind !== "ducto" && long > 0 && f.length > long + 0.01) add(f, "Empalme por largo comercial", f.sizeName, f.size, Math.ceil((f.length - 0.01) / long) - 1, `Tramo más largo que el tubo comercial de ${mm(long)} m.`, [f]);
    // Fracción de soporte: se redondea hacia arriba por grupo y piso, no por tramo.
    const step = f.kind === "tuberia" && f.disc === "hidro" && f.a && f.length > 0 && supportStep(f);
    if (step) add(f, "Soporte estimado", f.sizeName, f.size, f.length / step, `Uno cada ${mm(step)} m en tramos ${rise(f) > 0.7 ? "verticales" : "horizontales"} (NTC 1500:2023, tabla 4.8.5). Solo aplica a tubería a la vista o colgada, no a la embebida ni a la enterrada.`, [f]);
  }
  return out;
}

// ---- Reglas de norma que se pueden comprobar con la forma ----
// NTC 1500:2023 (8.4.4, 8.6.3, 8.8.1 y 12.1) y ANSI/TIA-568.0-E. all incluye lo oculto, para no cortar las redes.
const CLEANOUT = /REGISTRO|LIMPIEZA|CLEAN ?OUT|INSPECCION/;
function standardsBy(all, joints) {
  const out = { shrink: [], tee: [], elbow: [], turn: [], far: [], telecom: [] }, drain = e => /^(residual|lluvia|desague)$/.test(e.net);
  const next = new Map(), tie = (p, q) => { for (const [x, y] of [[p, q], [q, p]]) { const at = next.get(x); at ? at.push(y) : next.set(x, [y]); } };
  for (const f of all) { for (const p of f.ports || []) tie(f, p.e); if (JOINS.test(f.kind)) for (const g of f.links || []) if (!next.get(f)?.includes(g)) tie(f, g); }
  for (const [p, q] of joints) tie(p, q);
  // Dirección del tubo alejándose del punto p.
  const away = (e, p) => { const far = Math.hypot(...minus(e.a, p)) > Math.hypot(...minus(e.b, p)) ? e.a : e.b, near = far === e.a ? e.b : e.a, d = minus(far, near), l = Math.hypot(...d) || 1; return d.map(q => q / l); };
  // En cada nudo, lo que entra no puede ser mayor que lo que sale. Sale el único tubo que baja desde el nudo.
  const node = ports => {
    const ends = ports.filter(x => x.p && x.e.kind === "tuberia" && drain(x.e) && x.e.sizes[0]?.d).map(x => ({ e: x.e, u: away(x.e, x.p), s: x.e.sizes[0] })), down = ends.filter(x => x.u[2] < -0.002);
    if (down.length !== 1) return;
    const [exit] = down, entry = ends.filter(x => x !== exit && (x.u[2] > 0.002 || exit.u[2] < -STEEP) && canon(x.s) > canon(exit.s) && !sameSize(x.s, exit.s))
      // Pie de inodoro de 4" vertical con salida de 3": la norma lo permite.
      .filter(x => !(x.u[2] > STEEP && x.e.length < 1 && Math.round(canon(x.s) / INCH) === 4 && Math.round(canon(exit.s) / INCH) === 3));
    if (entry.length) out.shrink.push(exit.e, ...entry.map(x => x.e));
  };
  const visited = new Set();
  for (const f of all) if (JOINS.test(f.kind) && f.ports && !visited.has(f)) { const own = [f]; visited.add(f); for (const g of own) for (const h of g.links) if (!visited.has(h)) { visited.add(h); own.push(h); } node(own.flatMap(g => g.ports)); }
  for (const [p, q, at] of joints) node([{ e: p, p: at }, { e: q, p: at }]);

  // Recorrido más largo dentro de una red: de un extremo al más lejano, dos veces.
  const farthest = (start, inside) => { const from = new Map([[start, undefined]]), length = new Map([[start, start.a ? start.length || 0 : 0]]), line = [start]; let best = start; for (const e of line) { if (length.get(e) > length.get(best)) best = e; for (const g of next.get(e) || []) if (!from.has(g) && inside(g)) { from.set(g, e); length.set(g, length.get(e) + (g.a ? g.length || 0 : 0)); line.push(g); } } return { best, from, total: length.get(best), line }; };
  const longest = (start, inside) => { const { best, line } = farthest(start, inside), end = farthest(best, inside), path = []; for (let e = end.best; e; e = end.from.get(e)) path.push(e); return { total: end.total, path, line }; };
  const runs = (inside, visit) => { const done = new Set(); for (const e of all) if (inside(e) && !done.has(e)) { const run = longest(e, inside); for (const x of run.line) done.add(x); visit(run); } };

  const spot = e => e.body?.c || (e.box3 && e.box3.min.map((q, k) => (q + e.box3.max[k]) / 2)), clean = all.filter(e => e.disc === "hidro" && !JOINED.test(e.kind) && (e.form === "Tapón" || CLEANOUT.test(words(`${e.type} ${e.name}`))) && spot(e)), cleanNear = (p, r) => clean.some(e => Math.hypot(...minus(spot(e), p)) <= r);
  const flat = e => drain(e) && (JOINS.test(e.kind) ? e.ports : e.kind === "tuberia" && e.a && rise(e) < LEVEL);
  runs(flat, ({ total, path, line }) => { if (total > 30.5 && !line.some(e => e.a ? cleanNear(e.a, 0.5) || cleanNear(e.b, 0.5) : clean.includes(e))) out.far.push(...path.filter(e => e.a)); });
  runs(e => e.disc === "tel" && (e.kind === "conduit" || (JOINS.test(e.kind) && e.ports)), ({ total, path }) => { if (total > 90) out.telecom.push(...path.filter(e => e.a)); });

  for (const f of all) if (f.kind === "accesorio" && drain(f) && f.ports) {
    const ends = f.ports.filter(x => x.p && x.e.kind === "tuberia").map(x => away(x.e, x.p)), level = ends.filter(u => Math.abs(u[2]) < LEVEL), size = Math.max(0, ...f.sizes.filter(s => s.d).map(canon));
    if (f.form === "Tee" && ends.length === 3 && level.length === 3) out.tee.push(f);
    if (f.form !== "Codo" || ends.length !== 2) continue;
    const turn = 180 - Math.acos(Math.max(-1, Math.min(1, dot3(...ends)))) * 180 / Math.PI, sweep = /RADIO LARGO|CURVA LARGA|ABIERTA|LONG|SWEEP/.test(words(`${f.type} ${f.name}`));
    if (turn > 80 && size > 2.1 * INCH && !sweep && level.length === 2) out.elbow.push(f);
    if (turn > 50 && level.length === 2 && f.body && !cleanNear(f.body.c, 12.2)) out.turn.push(f);
  }
  for (const k in out) out[k] = [...new Set(out[k])].filter(e => !e.hidden);
  return out;
}

// ---- Pisos que se llaman distinto en cada modelo ----
// «Piso 1», «T2 P1» y «PISO 01» son el mismo si además quedan a la misma altura.
const floorNumber = name => { const m = words(name).match(/^(?:T(?:ORRE)? ?\d+ )?(?:PISO|P|NIVEL|LEVEL|PLANTA) ?0*(\d+)$/); return m && Number(m[1]); };
const lowest = e => e.a ? Math.min(e.a[2], e.b[2]) : e.body?.min[2] ?? e.box3?.min[2];
function floorAliases(elements) {
  const found = [], alias = new Map();
  for (const [id, own] of Map.groupBy(elements, e => `${e.modelId}|${e.floor}`)) { const n = floorNumber(own[0].floor), z = own.map(lowest).filter(Number.isFinite); if (n !== null && n !== undefined && z.length) found.push({ id, n, name: own[0].floor, z: median(z), count: own.length }); }
  for (const [n, list] of Map.groupBy(found, f => f.n)) {
    const main = list.reduce((a, b) => b.count > a.count ? b : a);
    if (new Set(list.map(f => f.name)).size > 1) for (const f of list) if (Math.abs(f.z - main.z) < 2.2) alias.set(f.id, `Piso ${n}`);
  }
  return alias;
}
