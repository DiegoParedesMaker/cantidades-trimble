// Barras ya ubicadas en su alzado (ubicar.py) -> elementos IFC dentro del concreto de un piso. La posición a lo largo sale del dibujo;
// el reparto a lo ancho de la viga y las capas son supuestos: el alzado no los trae.
import { nudoDe } from "./armar.js";
const caja = p => p.reduce((c, [x, y]) => [Math.min(c[0], x), Math.min(c[1], y), Math.max(c[2], x), Math.max(c[3], y)], [Infinity, Infinity, -Infinity, -Infinity]);
const dentro = ([x, y], p) => { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > y) !== (p[j][1] > y) && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) c = !c; return c; };
const enElemento = (q, e) => e.solidos.some(s => dentro(q, s.p[0]) && !s.p.slice(1).some(h => dentro(q, h)));
const f2 = v => v.toFixed(2), RECUB = .04, RECUB_FUND = .075, DB_PULG = { 2: '1/4"', 3: '3/8"', 4: '1/2"', 5: '5/8"', 6: '3/4"', 7: '7/8"', 8: '1"', 9: '1 1/8"', 10: '1 1/4"' };

// Reparte n barras en una fila: las primeras van parejas entre las esquinas; las demás, en el sitio más libre, o pegadas a la que empalman.
function repartir(g, filas, medio) {
  for (let f = 0; f < 6; f++) {
    const fila = filas[f] ||= [], cruza = fila.filter(o => Math.min(o.z, g.z) - Math.max(o.a, g.a) > .02), m = medio - g.db / 2, pon = os => { fila.push(...os.map(o => ({ o, db: g.db, a: g.a, z: g.z, orden: g.orden }))); return { f, os }; };
    if (!cruza.length) return pon(g.cant === 1 ? [0] : Array.from({ length: g.cant }, (_, i) => -m + 2 * m * i / (g.cant - 1)));
    const empalma = cruza.filter(o => Math.min(o.z, g.z) - Math.max(o.a, g.a) < 1.7 && Math.abs(o.orden - g.orden) < .08);
    const libre = (o, l) => Math.min(...l.map(q => Math.abs(q.o - o) - (q.db + g.db) / 2)), otras = cruza.filter(o => !empalma.includes(o));
    const os = []; let cabe = true;
    for (let i = 0; i < g.cant && cabe; i++) {
      const puestas = os.map(o => ({ o, db: g.db })), junto = empalma[i];
      let mejor = null;
      if (junto) for (const s of [Math.sign(-junto.o) || 1, -(Math.sign(-junto.o) || 1)]) { const o = junto.o + s * ((junto.db + g.db) / 2 + .001); if (!mejor && Math.abs(o) <= m + 1e-6 && libre(o, [...otras, ...puestas, ...empalma, { o: 9, db: 0 }]) >= 0) mejor = [1, o]; }
      if (!mejor) for (let o = -m; o <= m + 1e-9; o += .005) { const l = libre(o, [...cruza, ...puestas]); if (l >= Math.max(.025, g.db) - 1e-9 && (!mejor || l > mejor[0] + 1e-9)) mejor = [l, o]; }
      if (mejor) os.push(mejor[1]); else cabe = false;
    }
    if (cabe) return pon(os);
  }
  return null;
}
const pieza = (piso, clave, nombre, r, barras, extra) => ({ clase: "IFCREINFORCINGBAR", piso, nombre, marca: clave, tipo: `#${r.num} (${DB_PULG[r.num]})`, color: "refuerzo", material: "Acero de refuerzo 420 MPa", grado: "fy 420 MPa", diametro: r.db, largo: r.L, uso: extra.uso, barras, medidas: { NetWeight: r.kg_m * r.L * barras.length },
  datos: { Elemento: extra.elemento, "Rótulo del plano": r.texto, Cantidad: barras.length, "Longitud de corte (m)": r.L, "Peso (kg)": Math.round(r.kg_m * r.L * barras.length * 100) / 100, "Datos supuestos": extra.supuesto, Nota: extra.nota }, vol: Math.PI * r.db ** 2 / 4 * r.L * barras.length });

export function ponerRefuerzo(ub, elementos, ejes, { piso, cota, tramo }, pc) {
  // tramo: [desde, hasta] para que, al sumar pisos, cada barra de columna quede solo en el piso donde arranca.
  const sal = [], alertas = ub.alertas.map(([, q, nivel, , texto]) => ({ nivel, texto: `${q}: ${texto}`, piso })), avisa = (nivel, texto, en) => alertas.push({ nivel, texto, en, piso });
  const mios = elementos.filter(e => e.piso === piso), vigas = mios.filter(e => e.clase === "IFCBEAM"), llegan = elementos.filter(e => e.clase === "IFCCOLUMN" && e.piso !== piso && Math.abs(e.solidos[0].z + e.solidos[0].h - cota) < .02), macizo = [...llegan, ...mios].filter(e => e.clase === "IFCCOLUMN" || e.clase === "IFCBEAM" || e.clase === "IFCFOOTING" || /^Macizo|^Pila .* cabezote/.test(e.nombre)), cuerpo = macizo.length ? pc.union(...macizo.flatMap(e => e.solidos.map(s => [s.p]))) : [];
  const usadas = new Set(), largos = [];
  // Primero el rótulo con su sección; si la planta lo escribe distinto (V-B', V-7' por VT-7'), vale una viga sin despiece propio con la misma sección.
  const llano = n => n.replace(/['´’]/g, "").replace(/^VT/, "V"), de = e => e.nombre.replace(/ \(.*/, ""), mide = (e, v) => Math.abs(e.medidas.Width - v.seccion[0]) < .01 && Math.abs(e.medidas.Height - v.seccion[1]) < .01, conDespiece = new Set(ub.vigas.flatMap(v => v.nombres));
  const buscar = (v, nombre) => {
    const iguales = vigas.filter(e => de(e) === nombre), justas = iguales.filter(e => mide(e, v));
    const cabe = e => { const d = v.largo - e.medidas.Length; return d > -.3 && d < 1.3; }, libre = vigas.filter(e => !conDespiece.has(de(e)) && !/^Sin/.test(de(e)) && de(e).slice(0, 2) === nombre.slice(0, 2) && mide(e, v) && cabe(e));
    if (justas.length && !justas.some(cabe) && libre.length === 1 && v.largo - Math.max(...justas.map(e => e.medidas.Length)) > 1.3) { avisa("ALTA", `${nombre}: su despiece mide ${f2(v.largo)} m y no corresponde a la viga con ese nombre en planta, sino a ${de(libre[0])}, que no tiene despiece. Ahí se puso.`); return libre; }
    if (justas.length) return justas;
    const otras = vigas.filter(e => !conDespiece.has(de(e)) && llano(de(e)) === llano(nombre) && mide(e, v));
    if (otras.length) { avisa("MEDIA", `${nombre}: la planta la rotula ${de(otras[0])}. Se usó este despiece porque la sección coincide.`); return otras; }
    return iguales.filter(e => !ub.vigas.some(w => w !== v && w.nombres.includes(nombre) && mide(e, w)));
  };
  for (const v of ub.vigas) for (const nombre of v.nombres) {
    const rec = /^VF/.test(nombre) ? RECUB_FUND : RECUB, mia = buscar(v, nombre);
    if (!mia.length) { avisa("ALTA", `${nombre} (${f2(v.seccion[0])} x ${f2(v.seccion[1])}): tiene despiece y no está en la planta de este piso. Su acero no está en el IFC.`); continue; }
    mia.forEach(e => usadas.add(e));
    const K = mia.map(e => caja(e.solidos.flatMap(s => s.p[0]))).sort((a, b) => Math.max(b[2] - b[0], b[3] - b[1]) - Math.max(a[2] - a[0], a[3] - a[1])), G = K[0], vert = G[3] - G[1] > G[2] - G[0], i = vert ? 1 : 0, [b, h] = v.seccion;
    const id = ub.vigas.filter(w => w.nombres.includes(nombre)).length > 1 ? `${nombre} (${f2(b)}x${f2(h)})` : nombre;
    const c = vert ? (G[0] + G[2]) / 2 : (G[1] + G[3]) / 2, P = (s, o = 0) => vert ? [c + o, s] : [s, c + o], hReal = mia[0].medidas.Height, tapa = mia[0].solidos[0].z + mia[0].solidos[0].h;
    if (K.some(k => Math.abs((vert ? k[0] + k[2] : k[1] + k[3]) / 2 - c) > .1)) avisa("MEDIA", `${nombre}: la planta la dibuja en más de un sitio. El acero está solo en el tramo más largo.`, P((G[i] + G[i + 2]) / 2));
    if (Math.abs(hReal - h) > .01 || Math.abs(mia[0].medidas.Width - b) > .01) avisa("ALTA", `${nombre}: el despiece es de ${f2(b)} x ${f2(h)} y la planta dice ${f2(mia[0].medidas.Width)} x ${f2(hReal)}.`, P((G[i] + G[i + 2]) / 2));
    // Caras de todo lo que cruza la línea de la viga, para casar los apoyos del alzado con los de la planta.
    const lineaEn = o => { const a = c + o - .002, z = c + o + .002; return vert ? [[a, -1e4], [z, -1e4], [z, 1e4], [a, 1e4]] : [[-1e4, a], [1e4, a], [1e4, z], [-1e4, z]]; }, linea = lineaEn(0);
    const tramos = m => m.map(p => { const k = caja(p[0]); return [k[i], k[i + 2]]; }).sort((x, y) => x[0] - y[0]);
    const caras = macizo.flatMap(e => tramos(pc.intersection([linea], ...[e.solidos.map(s => s.p)])).flat()), concretoEn = o => tramos(pc.intersection([lineaEn(o)], cuerpo)).reduce((l, t) => { const u = l.at(-1); if (u && t[0] < u[1] + .03) u[1] = Math.max(u[1], t[1]); else l.push(t); return l; }, []), concreto = concretoEn(0);
    const Ej = v.ejes.map(([n, s, lejos]) => { const e = ejes.find(e => e.nombre === n && e.v === !vert); return e && [e.c - s, lejos]; }).filter(Boolean);
    let ini = null;
    for (const tol of [.035, .15]) if (!ini || ini[0] < 1.5)     for (const s of [...Ej.map(e => e[0]), ...v.caras.flatMap(a => caras.map(q => q - a))]) {
      const nota = v.caras.filter(a => caras.some(q => Math.abs(q - s - a) < tol)).length + Ej.filter(e => Math.abs(e[0] - s) < .04).length * 2 - (G[i] < s - .1 ? .5 : 0) - Math.min(1, Math.abs(s + v.largo / 2 - (G[i] + G[i + 2]) / 2) / 20);
      if (!ini || nota > ini[0] + 1e-9) ini = [nota, s];
    }
    if (!ini || ini[0] < 1.5) { avisa("ALTA", `${nombre}: el alzado mide ${f2(v.largo)} m y no coincide con sus apoyos en planta. Su acero no está en el IFC.`, P((G[i] + G[i + 2]) / 2)); continue; }
    const s0 = ini[1], dE = v.estribo?.db || .0095, medio = b / 2 - rec - dE, filas = { true: [], false: [] }, cortes = [], alto = { true: [], false: [] };
    v.barras.map(r => ({ ...r, orden: r.orden })).sort((p, q) => p.orden - q.orden).forEach((r, n) => {
      const g = { ...r }, F = filas[r.arriba], u = repartir(g, F, medio); if (!u) { avisa("ALTA", `${nombre}: "${r.texto}" no cabe en ${f2(b)} m de ancho.`, P(s0 + (r.a + r.z) / 2)); return; }
      let A = s0 + r.a, Z = s0 + r.z; const t = concreto.map(t => [Math.min(t[1], Z) - Math.max(t[0], A), t]).sort((x, y) => y[0] - x[0])[0];
      if (!t || t[0] < .2) { avisa("ALTA", `${nombre}: "${r.texto}" queda fuera del concreto dibujado en planta. No está en el IFC.`, P((A + Z) / 2)); return; }
      const corta = Math.max(0, t[1][0] - A) + Math.max(0, Z - t[1][1]); A = Math.max(A, t[1][0] + (A < t[1][0] ? rec : 0)); Z = Math.min(Z, t[1][1] - (Z > t[1][1] ? rec : 0)); if (corta > .05) cortes.push([corta, r]);
      const sep = .025, base = Array.from({ length: u.f }, (_, k) => Math.max(...F[k].map(o => o.db), 0) + sep).reduce((x, y) => x + y, 0), sg = r.arriba ? -1 : 1, z = (r.arriba ? tapa : tapa - hReal) + sg * (rec + dE + r.db / 2 + base);
      const cabe = hReal - 2 * rec - dE - base, [ga, gz] = r.gancho.map(g => Math.min(g, cabe)), pide = Math.max(...r.gancho);
      if (pide > cabe + .02) largos.push([pide - cabe, `${nombre} (${r.texto}, gancho ${f2(pide)} m, caben ${f2(cabe)} m)`]);
      const barras = u.os.map(o => {
        // El borde del concreto puede ser curvo o inclinado: cada barra se ajusta en su propia línea.
        const q = concretoEn(o).find(q => q[0] < (A + Z) / 2 && q[1] > (A + Z) / 2) || t[1], a = Math.max(A, q[0] + .02), y = Math.min(Z, q[1] - .02);
        return [...ga ? [[...P(a, o), z + sg * ga]] : [], [...P(a, o), z], [...P(y, o), z], ...gz ? [[...P(y, o), z + sg * gz]] : []];
      });
      sal.push(pieza(piso, `${id}-${n + 1}`, `${nombre} ${r.texto}`, r, barras, { uso: ".MAIN.", elemento: id, supuesto: "Posición a lo ancho y capa", nota: corta > .05 ? `En el modelo se recortó ${f2(corta)} m porque sale del concreto; el peso es el del plano` : undefined }));
    });
    if (cortes.length) avisa("ALTA", `${nombre}: el alzado mide ${f2(v.largo)} m y la planta no dibuja concreto en toda esa longitud. ${cortes.length} rótulos se recortaron hasta ${f2(Math.max(...cortes.map(q => q[0])))} m.`, P((G[i] + G[i + 2]) / 2));
    if (v.estribo && sal.some(e => e.piso === piso && e.datos.Elemento === id)) {
      const x = b / 2 - rec - dE / 2, z1 = tapa - rec - dE / 2, z0 = tapa - hReal + rec + dE / 2, d = Math.max(v.estribo.g, .05) * Math.SQRT1_2, ok = v.estribos.map(s => s0 + s).filter(s => concreto.some(t => s > t[0] && s < t[1])), fuera = v.estribos.length - ok.length;
      if (ok.length) sal.push(pieza(piso, `${id}-E`, `${nombre} estribos`, v.estribo, ok.map(s => [[...P(s, -x + d), z1 - d], [...P(s, -x), z1], [...P(s, x), z1], [...P(s, x), z0], [...P(s, -x), z0], [...P(s + dE, -x), z1], [...P(s + dE, -x + d), z1 - d]]), { uso: ".LIGATURE.", elemento: id, supuesto: v.estribo.estimado ? "Longitud del estribo" : undefined }));
      if (fuera) avisa("MEDIA", `${nombre}: ${fuera} estribos del alzado quedan donde la planta no dibuja concreto. No están en el IFC.`, P((G[i] + G[i + 2]) / 2));
    }
  }
  for (const n of new Set(vigas.filter(e => !usadas.has(e) && !/^Sin rótulo/.test(e.nombre)).map(e => e.nombre))) avisa("ALTA", `${n}: ${conDespiece.has(n.replace(/ \(.*/, "")) ? "el despiece con ese nombre no corresponde a esta viga. Queda sin acero." : "está en la planta y no se encontró su despiece para este piso."}`);

  if (largos.length) { largos.sort((a, b) => b[0] - a[0]); avisa("MEDIA", `${largos.length} rótulos de viga tienen ganchos más largos que la altura libre con el recubrimiento del plano, y se modelaron más cortos. Los mayores: ${largos.slice(0, 3).map(l => l[1]).join("; ")}.`); }
  const cols = mios.filter(e => e.clase === "IFCCOLUMN");
  for (const e of cols) {
    const k = caja(e.solidos[0].p[0]), nudo = nudoDe(ejes, [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2]), q = ub.columnas.find(q => q.ejes.includes(nudo));
    if (!q) { avisa("ALTA", `Columna ${nudo}: no se encontró su despiece para este piso.`, [k[0], k[1]]); continue; }
    const [sx, sy] = q.seccion, ancho = k[2] - k[0], largo = k[3] - k[1], gira = Math.abs(ancho - sx) > .02, C = [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2], P = (x, y) => gira ? [C[0] + y, C[1] - x] : [C[0] + x, C[1] + y];
    if (Math.abs((gira ? largo : ancho) - sx) > .02 || Math.abs((gira ? ancho : largo) - sy) > .02) avisa("ALTA", `Columna ${nudo}: el despiece es de ${f2(sx)} x ${f2(sy)} y la planta dibuja ${f2(Math.min(ancho, largo))} x ${f2(Math.max(ancho, largo))}.`, C);
    [...q.barras].sort((a, b) => a.z0 - b.z0).forEach((r, n, B) => {
      if (tramo && !(r.z0 >= tramo[0] && r.z0 < tramo[1])) return;
      // La que empalma con otra del mismo sitio va corrida un diámetro hacia el centro, como la dobla el plano.
      const corre = B.slice(0, n).filter(o => o.z1 > r.z0 && String(o.pos) === String(r.pos)).length * (r.db + .002), pos = r.pos.map(([x, y]) => { const d = Math.hypot(x, y) || 1; return P(x - corre * x / d, y - corre * y / d); });
      sal.push(pieza(piso, `${nudo}-${n + 1}`, `Columna ${nudo} ${r.texto}`, r, pos.map((p, i) => { const [x, y] = r.pos[i], D = P(0, 0), pata = l => { const q = sy >= sx ? P(0, y > 0 ? -l : l) : P(x > 0 ? -l : l, 0); return [p[0] + q[0] - D[0], p[1] + q[1] - D[1]]; }; return [...r.pie ? [[...pata(r.pie), r.z0]] : [], [...p, r.z0], [...p, r.z1], ...r.cabeza ? [[...pata(r.cabeza), r.z1]] : []]; }), { uso: ".MAIN.", elemento: `Columna ${nudo}`, nota: r.z0 < cota - .02 || r.z1 > cota + e.medidas.Length + .02 ? "Barra completa: también cruza pisos vecinos" : undefined }));
    });
    for (const [j, w] of q.piezas.entries()) {
      const o = RECUB + w.db / 2, x = sx / 2 - o, y = sy / 2 - o, bar = [];
      if (w.clase === "E") { const g = Math.max(w.L / 2 - (sx + sy - 4 * RECUB), .05) * Math.SQRT1_2; for (const z of q.estribos) bar.push([[...P(-x + g, y - g), z], [...P(-x, y), z], [...P(x, y), z], [...P(x, -y), z], [...P(-x, -y), z], [...P(-x, y), z + w.db], [...P(-x + g, y - g), z + w.db]]); }
      else {
        const largoG = w.L > sx + .3, m = largoG ? y : x, g = Math.max((w.L - 2 * m) / 2, .03), filas = [...new Set(q.barras.flatMap(r => r.pos.map(p => largoG ? p[0] : p[1])).map(v => Math.round(v * 50) / 50))].sort((a, b) => a - b).slice(1, -1), sitios = Array.from({ length: w.cant }, (_, i) => filas[w.cant === 1 ? filas.length >> 1 : Math.round(i * (filas.length - 1) / (w.cant - 1))] ?? 0);
        for (const z of q.estribos) for (const f of sitios) { const u = f + .016, R = largoG ? (a, b) => P(b, a) : (a, b) => P(a, b); bar.push([[...R(-m + 0, u + g), z - w.db], [...R(-m, u), z - w.db], [...R(m, u), z - w.db], [...R(m, u + g), z - w.db]]); }
      }
      if (bar.length) sal.push(pieza(piso, `${nudo}-${w.clase}${j}`, `Columna ${nudo} ${w.clase === "E" ? "estribos" : `ganchos L=${f2(w.L)}`}`, { ...w, texto: `${w.cant} por juego` }, bar, { uso: ".LIGATURE.", elemento: `Columna ${nudo}`, supuesto: w.clase === "G" ? "Barra que abraza el gancho" : undefined }));
    }
  }
  if (ub.cimientos) ponerCimientos(ub.cimientos, mios, { piso }, sal, avisa);
  if (ub.macizo) ponerMacizos(ub.macizo, mios, cuerpo, { piso }, sal, pc);
  if (ub.malla) sal.push(...ponerMallas(ub.malla, mios, piso, pc));
  return { elementos: sal, alertas };
}

const anillo = (x, y, r, z, l) => { const a = Math.max(2 * Math.PI, l / r), n = Math.ceil(a / (Math.PI / 12)); return Array.from({ length: n + 1 }, (_, i) => { const t = a * i / n, k = i / n * a > 2 * Math.PI ? .013 : 0; return [x + (r - k) * Math.cos(t), y + (r - k) * Math.sin(t), z]; }); };
function ponerCimientos(c, mios, { piso }, sal, avisa) {
  for (const e of mios.filter(e => /^Pila .* cabezote/.test(e.nombre))) {
    const p = c.pilas[e.nudo], k = caja(e.solidos[0].p[0]), x = (k[0] + k[2]) / 2, y = (k[1] + k[3]) / 2, R = (k[2] - k[0]) / 2, tapa = e.solidos[0].z + e.solidos[0].h, q = `Pila ${e.nudo}`;
    if (!p) { avisa("ALTA", `${q}: no se encontró el detalle de su refuerzo.`, [x, y]); continue; }
    const da = p.aro?.db || .0127, N = p.barras.reduce((m, b) => Math.max(m, b.cant), 0) * 2, altas = p.barras.filter(b => b.gancho).sort((a, b) => a.L - b.L), bajas = p.barras.filter(b => !b.gancho).sort((a, b) => b.L - a.L);
    // Dos juegos alternados; cada barra baja empalma con la alta que termina más arriba, para no empalmar todo en el mismo sitio.
    [altas, bajas].forEach((g, bajo) => g.forEach((b, juego) => {
      const r = R - p.rec - da - b.db / 2 - (bajo ? b.db + .002 : 0), barras = Array.from({ length: b.cant }, (_, i) => { const t = 2 * Math.PI * (2 * i + juego) / N, s = [x + r * Math.cos(t), y + r * Math.sin(t)], h = [x + (r - b.gancho) * Math.cos(t), y + (r - b.gancho) * Math.sin(t)], z = tapa + b.z1 - b.db * juego * 1.1 * (b.gancho ? 1 : 0); return [[...s, tapa + b.z0], [...s, z], ...b.gancho ? [[...h, z]] : []]; });
      sal.push(pieza(piso, `${e.nudo}-P${bajo * 2 + juego + 1}`, `${q} ${b.texto}`, b, barras, { uso: ".MAIN.", elemento: q }));
    }));
    if (p.aro) { const r = R - p.rec - da / 2; sal.push(pieza(piso, `${e.nudo}-PA`, `${q} aros`, p.aro, p.aros.map(z => anillo(x, y, r, tapa - z, p.aro.L)), { uso: ".LIGATURE.", elemento: q })); }
  }
  for (const e of mios.filter(e => e.clase === "IFCFOOTING")) {
    const k = caja(e.solidos.flatMap(s => s.p[0])), z0 = e.solidos[0].z, z1 = z0 + e.solidos[0].h, q = `Dado ${e.nudo}`, rec = RECUB_FUND;
    for (const [cual, arriba] of [["SUP", true], ["INF", false]]) {
      const b = c.dado[cual]; if (!b) { avisa("ALTA", `${q}: no se encontró el refuerzo ${arriba ? "superior" : "inferior"}.`, [k[0], k[1]]); continue; }
      const barras = [], corre = arriba ? 0 : .025;
      for (const v of [0, 1]) {
        const a = k[v] + rec, w = k[v + 2] - rec, o0 = k[1 - v] + rec + .05 + corre, o1 = k[3 - v] - rec - .05 + corre - .025, pata = (b.L - (w - a)) / 2, z = arriba ? z1 - rec - b.db * (.5 + v) : z0 + rec + b.db * (.5 + v), P = (s, o) => v ? [o, s] : [s, o], d = b.db / 2;
        for (let i = 0; i < b.cant; i++) { const o = o0 + (o1 - o0) * i / (b.cant - 1), zp = z + (arriba ? -pata : pata); barras.push([[...P(a + d, o), zp], [...P(a + d, o), z], [...P(w - d, o), z], [...P(w - d, o), zp]]); }
      }
      sal.push(pieza(piso, `${e.nudo}-D${cual[0]}`, `${q} ${b.texto}`, b, barras, { uso: ".MAIN.", elemento: q, nota: "10 barras en cada dirección" }));
    }
  }
  // La columna baja más que el dado: lo que quede por debajo tiene que caber en la pila.
  const salen = [];
  for (const e of mios.filter(e => /^Pila .* cabezote/.test(e.nombre))) {
    const k = caja(e.solidos[0].p[0]), x = (k[0] + k[2]) / 2, y = (k[1] + k[3]) / 2, R = (k[2] - k[0]) / 2, dado = mios.find(d => d.clase === "IFCFOOTING" && d.nudo === e.nudo), piso0 = dado ? dado.solidos[0].z : e.solidos[0].z + e.solidos[0].h;
    const V = sal.filter(r => r.datos.Elemento === `Columna ${e.nudo}` && r.uso === ".MAIN.").flatMap(r => r.barras.map(b => b.reduce((p, q) => q[2] <= p[2] ? q : p))).filter(q => q[2] < piso0 - .1), n = V.filter(q => Math.hypot(q[0] - x, q[1] - y) > R).length;
    if (n) salen.push([e.nudo, n, V.length, piso0 - Math.min(...V.map(q => q[2]))]);
  }
  if (salen.length) avisa("ALTA", `El acero de columna baja hasta ${f2(Math.max(...salen.map(q => q[3])))} m por debajo del dado y ahí parte de las barras queda por fuera de la pila: ${salen.map(q => `${q[0]} (${q[1]} de ${q[2]})`).join(", ")}.`);
  if (mios.some(e => e.clase === "IFCFOOTING")) avisa("MEDIA", "Dados: el plano dibuja refuerzo de piel de 1/2\" y ganchos de 3/8\" sin decir cuántos ni su longitud. No están en el IFC.");
}

// Macizos: diagonales paralelas al borde libre, cada una hasta las caras de afuera de las vigas, como las dibuja el detalle.
function ponerMacizos(b, mios, cuerpo, { piso }, sal, pc) {
  const PATA = .22, LINEAS = 4;
  for (const e of mios.filter(e => /^Macizo/.test(e.nombre))) {
    const p = e.solidos[0].p[0], z1 = e.solidos[0].z + e.solidos[0].h, z0 = e.solidos[0].z, lados = p.map((a, i) => [a, p[(i + 1) % p.length]]).filter(([a, c]) => Math.hypot(c[0] - a[0], c[1] - a[1]) > .05).sort((x, y) => Math.hypot(y[1][0] - y[0][0], y[1][1] - y[0][1]) - Math.hypot(x[1][0] - x[0][0], x[1][1] - x[0][1]));
    if (lados.length !== 3) continue;
    const [A, C] = lados[0], l = Math.hypot(C[0] - A[0], C[1] - A[1]), u = [(C[0] - A[0]) / l, (C[1] - A[1]) / l], M = [(A[0] + C[0]) / 2, (A[1] + C[1]) / 2], V = p.reduce((q, v) => { const d = Math.abs((v[0] - M[0]) * u[1] - (v[1] - M[1]) * u[0]); return d > q[0] ? [d, v] : q; }, [0, M])[1];
    const s = Math.sign((V[0] - M[0]) * -u[1] + (V[1] - M[1]) * u[0]), n = [-u[1] * s, u[0] * s], barras = [];
    for (let i = 0; i < LINEAS; i++) {
      const o = [M[0] + n[0] * (.05 + i * b.paso), M[1] + n[1] * (.05 + i * b.paso)], q = (t, w) => [o[0] + u[0] * t + n[0] * w, o[1] + u[1] * t + n[1] * w];
      const T = pc.intersection([[q(-3, -.001), q(3, -.001), q(3, .001), q(-3, .001)]], cuerpo).map(r => { const t = r[0].map(v => (v[0] - o[0]) * u[0] + (v[1] - o[1]) * u[1]); return [Math.min(...t), Math.max(...t)]; }).sort((x, y) => x[0] - y[0]).reduce((l, t) => { const w = l.at(-1); if (w && t[0] < w[1] + .03) w[1] = Math.max(w[1], t[1]); else l.push(t); return l; }, []);
      // La diagonal puede seguir por dentro de otra viga: no pasa del ancho de una viga más allá del macizo.
      const t = T.find(t => t[0] < 0 && t[1] > 0); if (!t) continue;
      const tope = l / 2 + .6, a = q(Math.max(t[0], -tope) + .07, 0), c = q(Math.min(t[1], tope) - .07, 0);
      for (const sg of b.capas > 1 ? [-1, 1] : [-1]) { const z = sg < 0 ? z1 - .09 : z0 + .09; barras.push([[...a, z + sg * PATA], [...a, z], [...c, z], [...c, z + sg * PATA]]); }
    }
    if (!barras.length) continue;
    const L = barras.reduce((t, r) => t + Math.hypot(r[2][0] - r[1][0], r[2][1] - r[1][1]) + 2 * PATA, 0) / barras.length;
    sal.push(pieza(piso, `${e.nombre.slice(18)}-MZ`, `${e.nombre} ${b.texto}`, { ...b, L }, barras, { uso: ".MAIN.", elemento: e.nombre, supuesto: "Longitud, ganchos y cantidad, medidos del detalle" }));
  }
}

// Mallas de losa y contrapiso: dos capas, recortadas al borde de cada paño. Los traslapos no se modelan.
function ponerMallas(MALLA, mios, piso, pc) {
  const sal = [];
  for (const e of mios.filter(e => e.clase === "IFCSLAB" && !/^Macizo/.test(e.nombre))) {
    const z0 = e.solidos[0].z, h = e.solidos[0].h, k = caja(e.solidos.flatMap(s => s.p[0])), m = e.solidos.map(s => s.p), r = .02, d = MALLA.db;
    for (const [capa, base, s] of [["superior", z0 + h - r - d / 2, -1], ["inferior", z0 + r + d / 2, 1]]) {
      const barras = [];
      for (const v of [0, 1]) for (let o = k[1 - v] + MALLA.paso / 2; o < k[3 - v]; o += MALLA.paso) {
        const t = .0005, faja = v ? [[o - t, k[1] - 1], [o + t, k[1] - 1], [o + t, k[3] + 1], [o - t, k[3] + 1]] : [[k[0] - 1, o - t], [k[2] + 1, o - t], [k[2] + 1, o + t], [k[0] - 1, o + t]];
        for (const q of pc.intersection([faja], m)) { const c = caja(q[0]), a = c[v] + r, w = c[v + 2] - r; if (w - a > .1) barras.push(v ? [[o, a, base + s * d], [o, w, base + s * d]] : [[a, o, base], [w, o, base]]); }
      }
      if (!barras.length) continue;
      const L = barras.reduce((t, b) => t + Math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1]), 0);
      sal.push({ clase: "IFCREINFORCINGBAR", piso, nombre: `${e.nombre} malla ${capa} ${MALLA.nombre}`, marca: `${e.marca}-M${capa[0].toUpperCase()}`, tipo: `Malla electrosoldada ${MALLA.nombre}`, color: "refuerzo", material: "Malla electrosoldada 490 MPa", grado: "fy 490 MPa", diametro: d, largo: L / barras.length, uso: ".NOTDEFINED.", barras, medidas: { NetWeight: MALLA.kg_m * L },
        datos: { Elemento: e.nombre, Alambres: barras.length, "Peso (kg)": Math.round(MALLA.kg_m * L * 100) / 100, Nota: "Sin traslapos ni desperdicio", "Datos supuestos": `Alambre de ${(d * 1000).toFixed(1)} mm cada 15 cm, por el nombre de la malla` }, vol: Math.PI * d * d / 4 * L });
    }
  }
  return sal;
}
