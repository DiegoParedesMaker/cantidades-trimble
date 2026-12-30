// Une las plantas leídas de un mismo nivel, las ubica y las convierte en elementos con altura. También contrasta con un modelo ya hecho.
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const areaDe = p => { let s = 0; for (let i = 0; i < p.length; i++) { const [a, b] = p[i], [c, d] = p[(i + 1) % p.length]; s += a * d - c * b; } return s / 2; };
const areaMulti = m => m.reduce((s, pol) => s + pol.reduce((t, r, i) => t + (i ? -1 : 1) * Math.abs(areaDe(r)), 0), 0);
const caja = p => p.reduce((c, [x, y]) => [Math.min(c[0], x), Math.min(c[1], y), Math.max(c[2], x), Math.max(c[3], y)], [Infinity, Infinity, -Infinity, -Infinity]);
const centro = k => [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2];
const circulo = (x, y, r, n = 48) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), y + r * Math.sin(i * 2 * Math.PI / n)]);
const cerrado = m => m.map(p => p.map(r => dist(r[0], r.at(-1)) < 1e-9 ? r.slice(0, -1) : r).filter(r => r.length > 2 && Math.abs(areaDe(r)) > 1e-5)).filter(p => p.length && areaMulti([p]) > .001);
const f2 = v => v.toFixed(2);

// Traslado que hace coincidir más centros de columna. Devuelve null si coinciden menos de 3 o menos de la mitad.
export function encajar(de, a) {
  let m = null;
  for (const p of de) for (const q of a) {
    const t = [q[0] - p[0], q[1] - p[1]], pares = de.flatMap(o => { const c = a.map(b => [dist([o[0] + t[0], o[1] + t[1]], b), b]).sort((x, y) => x[0] - y[0])[0]; return c[0] < .06 ? [[o, c[1], c[0]]] : []; }), err = pares.reduce((s, x) => s + x[2], 0);
    if (!m || pares.length > m.n || pares.length === m.n && err < m.err) m = { n: pares.length, err, t, pares };
  }
  if (!m || m.n < 3 || m.n < Math.min(de.length, a.length) / 2) return null;
  const med = i => { const s = m.pares.map(([o, b]) => b[i] - o[i]).sort((x, y) => x - y); return s[s.length >> 1]; };
  return { t: [med(0), med(1)], n: m.n, de: de.length, a: a.length };
}
const mover = (o, [dx, dy]) => {
  const M = p => [p[0] + dx, p[1] + dy], K = k => [k[0] + dx, k[1] + dy, k[2] + dx, k[3] + dy], T = m => m.map(p => p.map(r => r.map(M)));
  return { ...o, ejes: o.ejes.map(e => ({ ...e, c: e.c + (e.v ? dx : dy) })), columnas: o.columnas.map(c => ({ ...c, m: T(c.m), k: K(c.k) })), vigas: o.vigas.map(v => ({ ...v, m: T(v.m) })), losas: o.losas.map(l => ({ ...l, m: T(l.m) })), vacios: o.vacios.map(K),
    dados: o.dados.map(d => ({ ...d, p: d.p.map(M), k: K(d.k) })), pilas: o.pilas.map(p => ({ ...p, x: p.x + dx, y: p.y + dy, campana: p.campana && { ...p.campana, p: p.campana.p.map(M) } })), contorno: o.contorno?.map(M) || null, alertas: o.alertas.map(a => ({ ...a, en: a.en && M(a.en) })) };
};

// plantas: [{ archivo, ...leerPlanta }]. refCols: centros de las columnas del modelo de referencia en ese piso, si lo hay.
export function unirPlantas(plantas, refCols) {
  const cols = p => p.columnas.map(c => centro(c.k)), alertas = [];
  const orden = [...plantas].sort((a, b) => (b.ejes.length > 0) - (a.ejes.length > 0) || b.vigas.length - a.vigas.length), base = orden[0];
  const x0 = base.ejes.filter(e => e.v).sort((a, b) => a.nombre.localeCompare(b.nombre, "es", { numeric: true }))[0]?.c, y0 = base.ejes.filter(e => !e.v).sort((a, b) => b.nombre.localeCompare(a.nombre, "es", { numeric: true }))[0]?.c;
  let u = refCols?.length ? encajar(cols(base), refCols) : null, ubicado = "modelo de referencia", ejeCero = "";
  if (u) { if (u.n < Math.min(u.de, u.a)) alertas.push({ nivel: "REVISAR", texto: `Solo ${u.n} de ${u.de} columnas del plano coinciden en posición con las del modelo o las del nivel de abajo.` }); }
  else {
    if (refCols?.length) alertas.push({ nivel: "ALTA", texto: "Las columnas del plano no coinciden con las del modelo de referencia en ese piso: se ubicó por los ejes. Revisa que el piso sea el correcto." });
    const s = base.columnas[0] ? base.columnas.reduce((k, c) => [Math.min(k[0], c.k[0]), Math.min(k[1], c.k[1])], [Infinity, Infinity]) : [0, 0];
    u = { t: [-(x0 ?? s[0]), -(y0 ?? s[1])] }; ubicado = x0 === undefined || y0 === undefined ? "esquina de las columnas" : "ejes";
    const nombre = v => base.ejes.filter(e => e.v === v && e.c === (v ? x0 : y0))[0]?.nombre; if (ubicado === "ejes") ejeCero = `${nombre(true)}-${nombre(false)}`;
  }
  const B = mover(base, u.t), sal = { ...B, alertas: [...alertas, ...B.alertas.map(a => ({ ...a, archivo: base.archivo }))], archivos: orden.map(p => p.archivo), ubicado, ejeCero, traslado: u.t };
  for (const p of orden.slice(1)) {
    const v = encajar(cols(p), cols(B)), q = v && mover(p, v.t);
    if (!q) { sal.alertas.push({ nivel: "ALTA", texto: `${p.archivo}: sus columnas no coinciden con las de ${base.archivo}. No se unió.` }); continue; }
    sal.alertas.push(...q.alertas.filter(a => !(/No se reconocieron ejes/.test(a.texto) && B.ejes.length)).map(a => ({ ...a, archivo: p.archivo })));
    for (const c of q.columnas) if (!sal.columnas.some(o => dist(centro(o.k), centro(c.k)) < .2)) sal.columnas.push(c);
    for (const d of q.dados) if (!sal.dados.some(o => dist(centro(o.k), centro(d.k)) < .2)) sal.dados.push(d); else { const o = sal.dados.find(o => dist(centro(o.k), centro(d.k)) < .2); if (o.nombre === "Dado") o.nombre = d.nombre; }
    for (const n of q.pilas) { const o = sal.pilas.find(o => dist([o.x, o.y], [n.x, n.y]) < .2); if (!o) sal.pilas.push(n); else if (!o.campana) o.campana = n.campana; }
    if (!sal.vigas.length) sal.vigas = q.vigas;
    if (!sal.losas.length) sal.losas = q.losas;
    if (!sal.vacios.length) sal.vacios = q.vacios;
    if (!sal.ejes.length) sal.ejes = q.ejes;
  }
  return sal;
}
export const nudoDe = (ejes, [x, y]) => { const c = (v, s) => ejes.filter(e => e.v === v).sort((a, b) => Math.abs(a.c - s) - Math.abs(b.c - s))[0]?.nombre || ""; return c(false, y) + c(true, x); };

// Tronco entre dos contornos con los mismos ángulos vistos desde el centro del fuste.
function campanaMalla(p, z0, recta, alto) {
  const n = 48, q = p.campana.p, radio = a => {
    const dx = Math.cos(a), dy = Math.sin(a); let m = 0;
    for (let i = 0; i < q.length; i++) { const [ax, ay] = q[i], [bx, by] = q[(i + 1) % q.length], ex = bx - ax, ey = by - ay, k = dx * ey - dy * ex; if (Math.abs(k) < 1e-12) continue; const t = ((ax - p.x) * ey - (ay - p.y) * ex) / k, s = ((ax - p.x) * dy - (ay - p.y) * dx) / k; if (s >= -1e-9 && s <= 1 + 1e-9 && t > m) m = t; }
    return Math.max(m, p.r);                                       // la campana nunca es menor que el fuste
  };
  // a los ángulos iguales se suman los de las esquinas del contorno, para no achaflanarlas
  const ang = [...new Set([...Array.from({ length: n }, (_, i) => i * 2 * Math.PI / n), ...(p.campana.recortada ? q.map(([x, y]) => (Math.atan2(y - p.y, x - p.x) + 2 * Math.PI) % (2 * Math.PI)) : [])].map(a => Math.round(a * 1e5) / 1e5))].sort((a, b) => a - b).filter((a, i, s) => !i || a - s[i - 1] > .004), N = ang.length;
  const anillo = (f, z) => ang.map(a => { const r = f(a); return [p.x + r * Math.cos(a), p.y + r * Math.sin(a), z]; }), v = [...anillo(radio, z0), ...anillo(radio, z0 + recta), ...anillo(() => p.r, z0 + alto)], f = [];
  f.push(ang.map((_, i) => N - 1 - i), ang.map((_, i) => 2 * N + i));
  for (let k = 0; k < 2; k++) for (let i = 0; i < N; i++) { const j = (i + 1) % N, a = k * N + i, b = k * N + j, c = b + N, d = a + N; f.push([a, b, c], [a, c, d]); }
  let vol = 0; for (const c of f) for (let i = 1; i < c.length - 1; i++) { const [a, b, d] = [v[c[0]], v[c[i]], v[c[i + 1]]].map(q => [q[0] - p.x, q[1] - p.y, q[2] - z0]); vol += (a[0] * (b[1] * d[2] - b[2] * d[1]) - a[1] * (b[0] * d[2] - b[2] * d[0]) + a[2] * (b[0] * d[1] - b[1] * d[0])) / 6; }
  return { malla: { v, f }, vol };
}

// op: { piso, cota, alto, losa, fcLosa, fcColumna, fcFund, fcPila, dado, pila, cabezote, recta, contrapiso, bajoPlaca }
export function levantar(u, op, pc) {
  const E = [], plano = u.archivos.join(" + "), mat = f => `Concreto ${f}MPa`, uno = (e, vol) => E.push({ piso: op.piso, ...e, medidas: { ...e.medidas, NetVolume: vol }, datos: { Plano: plano, "Ubicación": e.nudo, Origen: e.origen || "Leído del plano", "Datos supuestos": e.supuesto, ...e.datos }, vol });
  const A = areaMulti, cota = op.cota, fund = u.dados.length + u.pilas.length > 0, seccion = (a, b) => `${f2(a)} x ${f2(b)}`;
  for (const c of u.columnas) uno({ clase: "IFCCOLUMN", nombre: `Columna ${nudoDe(u.ejes, centro(c.k))} (${seccion(c.b, c.h)})`, tipo: `Col_Est_Rec (${f2(c.b)}mx${f2(c.h)}m) ${op.fcColumna} MPa`, material: mat(op.fcColumna), color: "columna", marca: nudoDe(u.ejes, centro(c.k)), nudo: nudoDe(u.ejes, centro(c.k)), solidos: c.m.map(p => ({ p, z: cota, h: op.alto })), medidas: { Length: op.alto, CrossSectionArea: c.area }, supuesto: "Altura de entrepiso" }, c.area * op.alto);
  const zViga = fund ? cota - op.bajoPlaca : cota, veces = {};
  for (const v of u.vigas) {
    const n = veces[v.nombre] = (veces[v.nombre] || 0) + 1, clase = /^VF/i.test(v.nombre) || fund ? "VF" : "V", vol = v.area * v.h;
    uno({ clase: "IFCBEAM", nombre: `${v.nombre} (${seccion(v.b, v.h)})`, tipo: `${clase} (${seccion(v.b, v.h)})`, material: mat(fund ? op.fcFund : op.fcLosa), color: v.sinRotulo ? "supuesto" : "viga", marca: `${v.nombre}${n > 1 ? "." + n : ""}`, nudo: "", solidos: v.m.map(p => ({ p, z: zViga - v.h, h: v.h })), medidas: { Length: v.largo, Width: v.b, Height: v.h },
      origen: v.sinRotulo ? "Tramo sin rótulo: sección tomada de la viga vecina" : undefined, supuesto: fund ? "Profundidad de la viga de fundación" : undefined }, vol);
  }
  u.losas.forEach((l, i) => { const a = A(l.m); uno({ clase: "IFCSLAB", nombre: l.macizo ? `Macizo en columna ${nudoDe(u.ejes, centro(caja(l.m[0][0])))}` : `Losa ${i + 1}`, tipo: `${l.macizo ? "losa_Est macizo" : "losa_Est"} e=${f2(l.macizo ? l.h : op.losa)}`, material: mat(op.fcLosa), color: l.macizo ? "macizo" : "losa", marca: `L${i + 1}`, nudo: "", solidos: l.m.map(p => ({ p, z: cota - (l.macizo ? l.h : op.losa), h: l.macizo ? l.h : op.losa })), medidas: { NetArea: a, Width: l.macizo ? l.h : op.losa }, supuesto: l.macizo ? "Espesor igual a la altura de la viga" : "Espesor de losa" }, a * (l.macizo ? l.h : op.losa)); });

  const fustes = u.pilas.map(p => circulo(p.x, p.y, p.r));
  for (const d of u.dados) {                                        // el hueco va 2 mm más justo: tangente al borde deja un sólido inválido
    const m = cerrado(pc.difference([d.p], ...u.pilas.map(p => [circulo(p.x, p.y, p.r - .002)]))), a = A(m), n = nudoDe(u.ejes, centro(d.k));
    uno({ clase: "IFCFOOTING", nombre: `${d.nombre} ${n}`, tipo: `Dado (${seccion(d.b, d.l)} x ${f2(op.dado)})`, material: mat(op.fcFund), color: "dado", marca: n, nudo: n, solidos: m.map(p => ({ p, z: cota - op.dado, h: op.dado })), medidas: { Length: d.l, Width: d.b, Height: op.dado, GrossVolume: d.b * d.l * op.dado }, supuesto: "Altura del dado" }, a * op.dado);
  }
  for (const p of u.pilas) {
    const n = nudoDe(u.ejes, [p.x, p.y]), c = p.campana, fondo = cota - op.pila, a = Math.PI * p.r ** 2, D = f2(2 * p.r), poli = areaDe(circulo(p.x, p.y, p.r));
    // La altura inclinada sale del dibujo: dos veces lo que la campana sobresale del fuste, más la parte recta.
    const vuelo = c ? Math.max(c.r - p.r, 0) : 0, hc = c ? 2 * vuelo + op.recta : 0;
    uno({ clase: "IFCPILE", nombre: `Pila ${n} cabezote d=${D}`, tipo: `Pila cabezote d=${D} h=${f2(op.cabezote)}`, material: mat(op.fcFund), color: "pila", marca: `${n}-1`, nudo: n, solidos: [{ p: [circulo(p.x, p.y, p.r)], z: cota - op.cabezote, h: op.cabezote }], medidas: { Length: op.cabezote }, supuesto: "Longitud del cabezote" }, poli * op.cabezote);
    const L = op.pila - op.cabezote - hc;
    uno({ clase: "IFCPILE", nombre: `Pila ${n} fuste d=${D}`, tipo: `Pila fuste d=${D}`, material: mat(op.fcPila), color: "pila", marca: `${n}-2`, nudo: n, solidos: [{ p: [circulo(p.x, p.y, p.r)], z: fondo + hc, h: L }], medidas: { Length: L }, supuesto: "Longitud total de la pila" }, poli * L);
    if (c) { const { malla, vol } = campanaMalla(p, fondo, op.recta, hc); uno({ clase: "IFCPILE", nombre: `Campana ${n} d=${f2(2 * c.r)}`, tipo: `Campana d=${f2(2 * c.r)}${c.recortada ? " recortada" : ""} h=${f2(hc)}`, material: mat(op.fcPila), color: "campana", marca: `${n}-3`, nudo: n, malla, medidas: { Length: hc }, supuesto: "Inclinación 2 a 1 de la campana", datos: c.recortada ? { Nota: "Recortada por el lindero; el diámetro es el del círculo de igual área" } : {} }, vol); }
  }
  if (u.contorno && op.contrapiso > 0) {
    const quita = [...u.dados.map(d => [d.p]), ...fustes.map(c => [c]), ...u.columnas.flatMap(c => c.m), ...u.vacios.map(k => [[[k[0], k[1]], [k[2], k[1]], [k[2], k[3]], [k[0], k[3]]]])], m = cerrado(pc.difference([u.contorno], ...quita)), a = A(m);
    uno({ clase: "IFCSLAB", losa: "BASESLAB", nombre: "Contrapiso", tipo: `Contrapiso e=${f2(op.contrapiso)}`, material: mat(op.fcFund), color: "losa", marca: "CP", nudo: "", solidos: m.map(p => ({ p, z: cota - op.contrapiso, h: op.contrapiso })), medidas: { NetArea: a, Width: op.contrapiso }, supuesto: "Espesor del contrapiso" }, a * op.contrapiso);
  }
  return E;
}

// niveles: [{ nombre, cota, alto, plantas }] de abajo hacia arriba. columnasRef(cota): centros de columna del modelo en ese nivel, si hay modelo.
// Cada nivel se ubica con el modelo; si no se puede, con las columnas del nivel anterior; y si no, con sus ejes.
export function armarEdificio(niveles, op, pc, columnasRef = () => []) {
  const alertas = [], elementos = [], us = [], C = u => u.columnas.map(c => centro(c.k));
  for (const n of niveles) {
    const antes = us.at(-1), ref = columnasRef(n.cota), u = unirPlantas(n.plantas, ref.length > 2 ? ref : antes && C(antes));
    if (!antes && u.ubicado !== "modelo de referencia" && (op.x || op.y)) Object.assign(u, mover(u, [op.x || 0, op.y || 0]));
    us.push(u); alertas.push(...u.alertas.map(a => ({ ...a, piso: n.nombre })));
  }
  // Un eje que falta en una planta se toma de las demás: ya están todas en las mismas coordenadas.
  const ejes = []; for (const e of us.flatMap(u => u.ejes)) if (!ejes.some(o => o.nombre === e.nombre && o.v === e.v)) ejes.push(e);
  us.forEach(u => { u.ejes = ejes; });
  niveles.forEach((n, i) => {
    const u = us[i], sig = us[i + 1], seguido = sig && Math.abs(niveles[i + 1].cota - n.cota - n.alto) < .02, arriba = sig ? C(sig) : [];
    // La columna sube si la planta siguiente también la dibuja. Sin planta siguiente se modela con la altura indicada; altura 0 = no sube.
    const columnas = !n.alto ? [] : seguido ? u.columnas.filter(c => arriba.some(q => dist(q, centro(c.k)) < .25)) : u.columnas, quedan = u.columnas.length - columnas.length;
    if (quedan) alertas.push({ nivel: "INFO", piso: n.nombre, texto: `${quedan} columnas llegan a este nivel y no siguen: ${n.alto ? "la planta de arriba no las dibuja" : "es el último nivel"}.` });
    elementos.push(...levantar({ ...u, columnas }, { ...op, piso: n.nombre, cota: n.cota, alto: n.alto }, pc));
  });
  return { elementos, alertas, us, ejes };
}

// modelo: [{ clase, nombre, piso, t: triángulos }]. Compara en planta lo que hay del mismo tipo y, donde coinciden, sección y cota.
const GRUPOS = { Columnas: /^IFCCOLUMN/, Vigas: /^IFCBEAM/, Losas: /^IFCSLAB/, Pilas: /^IFCPILE/, Dados: /^IFCFOOTING/ };
const grupoDe = (clase, n) => /\bPILAS?\b|PILOTE|CAMPANA/i.test(n) || /PILE/.test(clase) ? "Pilas" : /DADO/i.test(n) ? "Dados" : /VIGA|\bVF?T? ?[-(]/i.test(n) ? "Vigas" : Object.keys(GRUPOS).find(g => GRUPOS[g].test(clase));
export function huella(t, pc) {                                    // caras que miran hacia arriba, vistas en planta
  const tr = []; let z0 = Infinity, z1 = -Infinity, vol = 0;
  for (let i = 0; i < t.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = t.slice(i, i + 9), k = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    z0 = Math.min(z0, az, bz, cz); z1 = Math.max(z1, az, bz, cz); vol += ((ax - t[0]) * ((by - t[1]) * (cz - t[2]) - (bz - t[2]) * (cy - t[1])) - (ay - t[1]) * ((bx - t[0]) * (cz - t[2]) - (bz - t[2]) * (cx - t[0])) + (az - t[2]) * ((bx - t[0]) * (cy - t[1]) - (by - t[1]) * (cx - t[0]))) / 6;
    if (k > 2e-6) tr.push([[[ax, ay], [bx, by], [cx, cy]].map(q => q.map(v => Math.round(v * 1e4) / 1e4))]);
  }
  let m = []; try { m = tr.length ? pc.union(...tr) : []; } catch { /* queda sin huella: se avisa como no comparable */ }
  // Una malla abierta da un volumen imposible: más que su planta por su altura.
  const tope = areaMulti(m) * (z1 - z0) * 1.02, mala = Math.abs(vol) > tope && tope > 0;
  return { m, z0, z1, vol: mala ? tope / 1.02 : Math.abs(vol), mala };
}
export function contrastar(elementos, modelo, ejes, pc) {
  const mio = elementos.filter(e => e.clase !== "IFCREINFORCINGBAR").map(e => ({ e, g: grupoDe(e.clase, `${e.nombre} ${e.tipo}`), v: e.clase === "IFCBEAM" ? caja(e.solidos[0].p[0]) : null, m: e.malla ? [[e.malla.v.slice(0, e.malla.f[0].length).map(q => [q[0], q[1]])]] : e.solidos.map(s => s.p), z1: e.solidos ? Math.max(...e.solidos.map(s => s.z + s.h)) : 0, z0: e.solidos ? Math.min(...e.solidos.map(s => s.z)) : 0, vol: e.vol }));
  const suyo = modelo.map(e => ({ e, g: grupoDe(e.clase, e.nombre), ...huella(e.t, pc) })).filter(o => o.g), filas = [], diferencias = [];
  const suma = l => l.length ? pc.union(...l) : [], flaca = p => { const per = p[0].reduce((s, q, i) => s + dist(q, p[0][(i + 1) % p[0].length]), 0); return 2 * areaMulti([p]) / per < .03; };
  const donde = p => { const c = centro(caja(p[0])); return nudoDe(ejes, c); };
  for (const g of Object.keys(GRUPOS)) {
    const a = mio.filter(o => o.g === g), b = suyo.filter(o => o.g === g && o.m.length); if (!a.length && !b.length) continue;
    const vol = l => l.reduce((s, o) => s + o.vol, 0), A = suma(a.flatMap(o => o.m.map(p => [p]))), B = suma(b.map(o => o.m));
    filas.push({ grupo: g, plano: a.length, modelo: b.length, areaPlano: areaMulti(A), areaModelo: areaMulti(B), volPlano: vol(a), volModelo: vol(suyo.filter(o => o.g === g)) });
    const corridas = new Set();
    for (const o of g === "Pilas" ? [] : a) {
      const q = b.map(s => [areaMulti(pc.intersection(o.m, s.m)), s]).sort((x, y) => y[0] - x[0])[0]; if (!q || q[0] < .3 * areaMulti(o.m)) continue;
      const h = o.z1 - o.z0, H = q[1].z1 - q[1].z0, base = { grupo: g, elemento: o.e.nombre, area: q[0], cerca: donde(o.m[0]), en: centro(caja(o.m[0][0])) };
      if (Math.abs(h - H) > .015) diferencias.push({ ...base, tipo: "Altura distinta", medida: `plano ${f2(h)} m, modelo ${f2(H)} m` });
      else if (Math.abs(o.z1 - q[1].z1) > .015) diferencias.push({ ...base, tipo: "Cota distinta", medida: `tope supuesto en ${f2(o.z1)} m; en el modelo ${f2(q[1].z1)} m` });
      const [s1, s2] = [o, q[1]].map(x => caja(x.m.flatMap(p => p[0]))), i = o.v && s1[3] - s1[1] > s1[2] - s1[0] ? 0 : 1, d = (s1[i] + s1[i + 2] - s2[i] - s2[i + 2]) / 2;
      if (o.v && Math.abs(d) > .02 && Math.abs(d) < .3 && Math.abs(s1[i + 2] - s1[i] - s2[i + 2] + s2[i]) < .03) { corridas.add(o).add(q[1]); diferencias.push({ ...base, tipo: "Corrida respecto al modelo", medida: `${Math.round(Math.abs(d) * 100)} cm hacia ${i ? d > 0 ? "arriba" : "abajo" : d > 0 ? "la derecha" : "la izquierda"} en planta` }); }
    }
    const otros = suma(mio.filter(o => o.g !== g).flatMap(o => o.m.map(p => [p])));
    for (const [de, menos, tipo, dueños] of [[A, B, "Está en el plano y no en el modelo", a], [B, A, "Está en el modelo y no en el plano", b]]) for (const p of de.length ? menos.length ? pc.difference(de, menos) : de : []) {
      const ar = areaMulti([p]); if (ar < .02 || flaca(p)) continue;
      const d = dueños.map(o => [areaMulti(pc.intersection([p], o.m)), o]).sort((x, y) => y[0] - x[0])[0], k = caja(p[0]); if (corridas.has(d?.[1])) continue;
      const base = { grupo: g, elemento: d?.[1].e.nombre || "", area: ar, medida: `${f2(k[2] - k[0])} x ${f2(k[3] - k[1])} m`, cerca: donde(p), en: centro(k) };
      if (de === B && g === "Losas" && otros.length && areaMulti(pc.intersection([p], otros)) > .9 * ar) diferencias.push({ ...base, tipo: "En el modelo se cruza con dados, pilas o vigas" });
      else diferencias.push({ ...base, tipo: g === "Pilas" ? tipo.replace("Está", "Campana o fuste: está") : tipo });
    }
  }
  for (const o of suyo) if (o.mala) diferencias.push({ grupo: o.g, tipo: "Sólido abierto en el modelo", elemento: o.e.nombre, area: areaMulti(o.m), medida: "su volumen se calculó como planta por altura", cerca: o.m.length ? donde(o.m[0]) : "", en: o.m.length ? centro(caja(o.m[0][0])) : [0, 0] });
  // Lo que se repite igual en varios elementos se cuenta en una sola línea.
  const juntas = new Map(); for (const d of diferencias) { const k = [d.grupo, d.tipo, /distinta|Corrida/.test(d.tipo) ? d.medida : /cruza|abierto/.test(d.tipo) ? "" : Math.random()].join("|"), j = juntas.get(k); if (j) { j.n++; j.area += d.area; j.elementos.push(d.elemento); } else juntas.set(k, { ...d, n: 1, elementos: [d.elemento] }); }
  return { filas, diferencias: [...juntas.values()].sort((a, b) => b.area - a.area) };
}
