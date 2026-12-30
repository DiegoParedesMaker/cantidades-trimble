// Barras ya ubicadas en su alzado (ubicar.py) -> elementos IFC dentro del concreto de un piso. La posición a lo largo sale del dibujo;
// el reparto a lo ancho de la viga y las capas son supuestos: el alzado no los trae.
import { nudoDe } from "./armar.js";
const caja = p => p.reduce((c, [x, y]) => [Math.min(c[0], x), Math.min(c[1], y), Math.max(c[2], x), Math.max(c[3], y)], [Infinity, Infinity, -Infinity, -Infinity]);
const dentro = ([x, y], p) => { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > y) !== (p[j][1] > y) && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) c = !c; return c; };
const enElemento = (q, e) => e.solidos.some(s => dentro(q, s.p[0]) && !s.p.slice(1).some(h => dentro(q, h)));
const f2 = v => v.toFixed(2), RECUB = .04, DB_PULG = { 2: '1/4"', 3: '3/8"', 4: '1/2"', 5: '5/8"', 6: '3/4"', 7: '7/8"', 8: '1"', 9: '1 1/8"', 10: '1 1/4"' };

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

export function ponerRefuerzo(ub, elementos, ejes, { piso, cota }, pc) {
  const sal = [], alertas = ub.alertas.map(([, q, nivel, , texto]) => ({ nivel, texto: `${q}: ${texto}`, piso })), avisa = (nivel, texto, en) => alertas.push({ nivel, texto, en, piso });
  const mios = elementos.filter(e => e.piso === piso), vigas = mios.filter(e => e.clase === "IFCBEAM"), macizo = mios.filter(e => e.clase === "IFCCOLUMN" || e.clase === "IFCBEAM" || /^Macizo/.test(e.nombre)), cuerpo = macizo.length ? pc.union(...macizo.flatMap(e => e.solidos.map(s => [s.p]))) : [];
  const usadas = new Set(), largos = [];
  for (const v of ub.vigas) for (const nombre of v.nombres) {
    const mia = vigas.filter(e => e.nombre.startsWith(nombre + " (")), en = q => [q[0], q[1]];
    if (!mia.length) { avisa("ALTA", `${nombre}: tiene despiece y no está en la planta de este piso. Su acero no está en el IFC.`); continue; }
    mia.forEach(e => usadas.add(e));
    const K = mia.map(e => caja(e.solidos.flatMap(s => s.p[0]))).sort((a, b) => Math.max(b[2] - b[0], b[3] - b[1]) - Math.max(a[2] - a[0], a[3] - a[1])), G = K[0], vert = G[3] - G[1] > G[2] - G[0], i = vert ? 1 : 0, [b, h] = v.seccion;
    const c = vert ? (G[0] + G[2]) / 2 : (G[1] + G[3]) / 2, P = (s, o = 0) => vert ? [c + o, s] : [s, c + o], hReal = mia[0].medidas.Height;
    if (Math.abs(hReal - h) > .01 || Math.abs(mia[0].medidas.Width - b) > .01) avisa("ALTA", `${nombre}: el despiece es de ${f2(b)} x ${f2(h)} y la planta dice ${f2(mia[0].medidas.Width)} x ${f2(hReal)}.`, P((G[i] + G[i + 2]) / 2));
    // Caras de todo lo que cruza la línea de la viga, para casar los apoyos del alzado con los de la planta.
    const lineaEn = o => { const a = c + o - .002, z = c + o + .002; return vert ? [[a, -1e4], [z, -1e4], [z, 1e4], [a, 1e4]] : [[-1e4, a], [1e4, a], [1e4, z], [-1e4, z]]; }, linea = lineaEn(0);
    const tramos = m => m.map(p => { const k = caja(p[0]); return [k[i], k[i + 2]]; }).sort((x, y) => x[0] - y[0]);
    const caras = macizo.flatMap(e => tramos(pc.intersection([linea], ...[e.solidos.map(s => s.p)])).flat()), concretoEn = o => tramos(pc.intersection([lineaEn(o)], cuerpo)).reduce((l, t) => { const u = l.at(-1); if (u && t[0] < u[1] + .03) u[1] = Math.max(u[1], t[1]); else l.push(t); return l; }, []), concreto = concretoEn(0);
    const Ej = v.ejes.map(([n, s, lejos]) => { const e = ejes.find(e => e.nombre === n && e.v === !vert); return e && [e.c - s, lejos]; }).filter(Boolean);
    let ini = null;
    for (const s of [...Ej.map(e => e[0]), ...v.caras.flatMap(a => caras.map(q => q - a))]) {
      const nota = v.caras.filter(a => caras.some(q => Math.abs(q - s - a) < .035)).length + Ej.filter(e => Math.abs(e[0] - s) < .04).length * 2 - (G[i] < s - .1 ? .5 : 0) - Math.min(1, Math.abs(s + v.largo / 2 - (G[i] + G[i + 2]) / 2) / 20);
      if (!ini || nota > ini[0] + 1e-9) ini = [nota, s];
    }
    if (!ini || ini[0] < 1.5) { avisa("ALTA", `${nombre}: el alzado mide ${f2(v.largo)} m y no coincide con sus apoyos en planta. Su acero no está en el IFC.`, P((G[i] + G[i + 2]) / 2)); continue; }
    const s0 = ini[1], dE = v.estribo?.db || .0095, medio = b / 2 - RECUB - dE, filas = { true: [], false: [] }, cortes = [], alto = { true: [], false: [] };
    v.barras.map(r => ({ ...r, orden: r.orden })).sort((p, q) => p.orden - q.orden).forEach((r, n) => {
      const g = { ...r }, F = filas[r.arriba], u = repartir(g, F, medio); if (!u) { avisa("ALTA", `${nombre}: "${r.texto}" no cabe en ${f2(b)} m de ancho.`, P(s0 + (r.a + r.z) / 2)); return; }
      let A = s0 + r.a, Z = s0 + r.z; const t = concreto.map(t => [Math.min(t[1], Z) - Math.max(t[0], A), t]).sort((x, y) => y[0] - x[0])[0];
      if (!t || t[0] < .2) { avisa("ALTA", `${nombre}: "${r.texto}" queda fuera del concreto dibujado en planta. No está en el IFC.`, P((A + Z) / 2)); return; }
      const corta = Math.max(0, t[1][0] - A) + Math.max(0, Z - t[1][1]); A = Math.max(A, t[1][0] + (A < t[1][0] ? RECUB : 0)); Z = Math.min(Z, t[1][1] - (Z > t[1][1] ? RECUB : 0)); if (corta > .05) cortes.push([corta, r]);
      const sep = .025, base = Array.from({ length: u.f }, (_, k) => Math.max(...F[k].map(o => o.db), 0) + sep).reduce((x, y) => x + y, 0), sg = r.arriba ? -1 : 1, z = (r.arriba ? cota : cota - hReal) + sg * (RECUB + dE + r.db / 2 + base);
      const cabe = hReal - 2 * RECUB - dE - base, [ga, gz] = r.gancho.map(g => Math.min(g, cabe)), pide = Math.max(...r.gancho);
      if (pide > cabe + .02) largos.push([pide - cabe, `${nombre} (${r.texto}, gancho ${f2(pide)} m, caben ${f2(cabe)} m)`]);
      const barras = u.os.map(o => {
        // El borde del concreto puede ser curvo o inclinado: cada barra se ajusta en su propia línea.
        const q = concretoEn(o).find(q => q[0] < (A + Z) / 2 && q[1] > (A + Z) / 2) || t[1], a = Math.max(A, q[0] + .02), y = Math.min(Z, q[1] - .02);
        return [...ga ? [[...P(a, o), z + sg * ga]] : [], [...P(a, o), z], [...P(y, o), z], ...gz ? [[...P(y, o), z + sg * gz]] : []];
      });
      sal.push(pieza(piso, `${nombre}-${n + 1}`, `${nombre} ${r.texto}`, r, barras, { uso: ".MAIN.", elemento: nombre, supuesto: "Posición a lo ancho y capa", nota: corta > .05 ? `En el modelo se recortó ${f2(corta)} m porque sale del concreto; el peso es el del plano` : undefined }));
    });
    if (cortes.length) avisa("ALTA", `${nombre}: el alzado mide ${f2(v.largo)} m y la planta no dibuja concreto en toda esa longitud. ${cortes.length} rótulos se recortaron hasta ${f2(Math.max(...cortes.map(q => q[0])))} m.`, P((G[i] + G[i + 2]) / 2));
    if (v.estribo) {
      const x = b / 2 - RECUB - dE / 2, z1 = cota - RECUB - dE / 2, z0 = cota - hReal + RECUB + dE / 2, d = Math.max(v.estribo.g, .05) * Math.SQRT1_2, ok = v.estribos.map(s => s0 + s).filter(s => concreto.some(t => s > t[0] && s < t[1])), fuera = v.estribos.length - ok.length;
      if (ok.length) sal.push(pieza(piso, `${nombre}-E`, `${nombre} estribos`, v.estribo, ok.map(s => [[...P(s, -x + d), z1 - d], [...P(s, -x), z1], [...P(s, x), z1], [...P(s, x), z0], [...P(s, -x), z0], [...P(s + dE, -x), z1], [...P(s + dE, -x + d), z1 - d]]), { uso: ".LIGATURE.", elemento: nombre, supuesto: v.estribo.estimado ? "Longitud del estribo" : undefined }));
      if (fuera) avisa("MEDIA", `${nombre}: ${fuera} estribos del alzado quedan donde la planta no dibuja concreto. No están en el IFC.`, P((G[i] + G[i + 2]) / 2));
    }
  }
  for (const n of new Set(vigas.filter(e => !usadas.has(e) && !/^Sin rótulo/.test(e.nombre)).map(e => e.nombre))) avisa("ALTA", `${n}: está en la planta y no se encontró su despiece para este piso.`);

  // El recubrimiento es supuesto: solo el caso más grave de cada piso merece el detalle.
  if (largos.length) { largos.sort((a, b) => b[0] - a[0]); avisa("MEDIA", `${largos.length} rótulos de viga tienen ganchos más largos que la altura libre con ${RECUB * 100} cm de recubrimiento, y se modelaron más cortos. Los mayores: ${largos.slice(0, 3).map(l => l[1]).join("; ")}.`); }
  const cols = mios.filter(e => e.clase === "IFCCOLUMN");
  for (const e of cols) {
    const k = caja(e.solidos[0].p[0]), nudo = nudoDe(ejes, [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2]), q = ub.columnas.find(q => q.ejes.includes(nudo));
    if (!q) { avisa("ALTA", `Columna ${nudo}: no se encontró su despiece para este piso.`, [k[0], k[1]]); continue; }
    const [sx, sy] = q.seccion, ancho = k[2] - k[0], largo = k[3] - k[1], gira = Math.abs(ancho - sx) > .02, C = [(k[0] + k[2]) / 2, (k[1] + k[3]) / 2], P = (x, y) => gira ? [C[0] + y, C[1] - x] : [C[0] + x, C[1] + y];
    if (Math.abs((gira ? largo : ancho) - sx) > .02 || Math.abs((gira ? ancho : largo) - sy) > .02) avisa("ALTA", `Columna ${nudo}: el despiece es de ${f2(sx)} x ${f2(sy)} y la planta dibuja ${f2(Math.min(ancho, largo))} x ${f2(Math.max(ancho, largo))}.`, C);
    [...q.barras].sort((a, b) => a.z0 - b.z0).forEach((r, n, B) => {
      // La que empalma con otra del mismo sitio va corrida un diámetro hacia el centro, como la dobla el plano.
      const corre = B.slice(0, n).filter(o => o.z1 > r.z0 && String(o.pos) === String(r.pos)).length * (r.db + .002), pos = r.pos.map(([x, y]) => { const d = Math.hypot(x, y) || 1; return P(x - corre * x / d, y - corre * y / d); });
      sal.push(pieza(piso, `${nudo}-${n + 1}`, `Columna ${nudo} ${r.texto}`, r, pos.map(p => [[...p, r.z0], [...p, r.z1]]), { uso: ".MAIN.", elemento: `Columna ${nudo}`, nota: r.z0 < cota - .02 || r.z1 > cota + e.medidas.Length + .02 ? "Barra completa: también cruza pisos vecinos" : undefined }));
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
  return { elementos: sal, alertas };
}
