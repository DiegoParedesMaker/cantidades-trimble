// Planta estructural (dibujo ya aplanado por dwg.js) -> ejes, columnas, vigas, losas, vacíos, dados y pilas. Todo en metros.
// Idea: el trazo del plano se convierte en regiones cerradas. Donde un rótulo «V-2 (0.40x0.45)» cae entre dos líneas a esa distancia hay viga;
// las regiones que quedan entre vigas son losa, o vacío si están tachadas con una diagonal.
const TOL = .015;
const VIGA = /^([A-Z]{1,3}\s?-?\s?[\dA-Z]*['´`’*]*)\s*\(?\s*(\d?[.,]\d+|\d{2,3})\s*[xX×]\s*(\d?[.,]\d+|\d{2,3})\s*(?:m|cm)?\.?\s*\)?$/;
const NO_TRAZO = /COTA|DIM|EJES?$|GRID|TEXT|ROTUL|^T\d$/i;
const medida = s => { const v = parseFloat(s.replace(",", ".")); return v > 5 ? v / 100 : v; };
const area = p => { let s = 0; for (let i = 0; i < p.length; i++) { const [a, b] = p[i], [c, d] = p[(i + 1) % p.length]; s += a * d - c * b; } return s / 2; };
const caja = p => p.reduce((c, [x, y]) => [Math.min(c[0], x), Math.min(c[1], y), Math.max(c[2], x), Math.max(c[3], y)], [Infinity, Infinity, -Infinity, -Infinity]);
const rect = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const areaMulti = m => m.reduce((s, pol) => s + pol.reduce((t, r, i) => t + (i ? -1 : 1) * Math.abs(area(r)), 0), 0);
const dentro = ([x, y], p) => { let c = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > y) !== (p[j][1] > y) && x < (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) c = !c; return c; };
const unir = (tramos, hueco = TOL) => { const s = []; for (const [a, b] of [...tramos].sort((p, q) => p[0] - q[0])) { const u = s.at(-1); if (u && a <= u[1] + hueco) u[1] = Math.max(u[1], b); else s.push([a, b]); } return s; };
const circulo = (x, y, r, n = 48) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), y + r * Math.sin(i * 2 * Math.PI / n)]);
const perimetro = p => p.reduce((s, q, i) => { const o = p[(i + 1) % p.length]; return s + Math.hypot(o[0] - q[0], o[1] - q[1]); }, 0);
const redondo = v => Math.round(v * 1e4) / 1e4;

// Arco por tres puntos -> puntos intermedios cada 10 grados.
export function puntosArco([x0, y0, xm, ym, x1, y1]) {
  const d = 2 * (x0 * (ym - y1) + xm * (y1 - y0) + x1 * (y0 - ym));
  if (Math.abs(d) < 1e-9) return [[x0, y0], [x1, y1]];
  const a = x0 * x0 + y0 * y0, b = xm * xm + ym * ym, c = x1 * x1 + y1 * y1, cx = (a * (ym - y1) + b * (y1 - y0) + c * (y0 - ym)) / d, cy = (a * (x1 - xm) + b * (x0 - x1) + c * (xm - x0)) / d;
  const r = Math.hypot(x0 - cx, y0 - cy), g = (x, y) => Math.atan2(y - cy, x - cx), T = 2 * Math.PI, m = v => (v % T + T) % T;
  const g0 = g(x0, y0), total = m(g(x1, y1) - g0), giro = m(g(xm, ym) - g0) <= total ? total : total - T, n = Math.max(2, Math.ceil(Math.abs(giro) / (Math.PI / 18)));
  return Array.from({ length: n + 1 }, (_, i) => i === 0 ? [x0, y0] : i === n ? [x1, y1] : [cx + r * Math.cos(g0 + giro * i / n), cy + r * Math.sin(g0 + giro * i / n)]);
}

const escalar = (d, k) => k === 1 ? d : { ...d, textos: d.textos.map(([s, x, y, h, g, c]) => [s, x * k, y * k, h * k, g, c]), lineas: d.lineas.map(l => [...l.slice(0, 4).map(v => v * k), l[4]]),
  arcos: d.arcos.map(l => [...l.slice(0, 6).map(v => v * k), l[6]]), circulos: d.circulos.map(([x, y, r, c]) => [x * k, y * k, r * k, c]) };
const girar = (d, g) => {
  const c = Math.cos(g), s = Math.sin(g), P = (x, y) => [c * x - s * y, s * x + c * y];
  return { ...d, textos: d.textos.map(([t, x, y, h, a, l]) => [t, ...P(x, y), h, ((a + g * 180 / Math.PI) % 360 + 360) % 360, l]), lineas: d.lineas.map(l => [...P(l[0], l[1]), ...P(l[2], l[3]), l[4]]),
    arcos: d.arcos.map(l => [...P(l[0], l[1]), ...P(l[2], l[3]), ...P(l[4], l[5]), l[6]]), circulos: d.circulos.map(([x, y, r, l]) => [...P(x, y), r, l]) };
};
export function recortar(d, [x0, y0, x1, y1]) {
  const en = (x, y) => x >= x0 && x <= x1 && y >= y0 && y <= y1;
  return { ...d, textos: d.textos.filter(t => en(t[1], t[2])), lineas: d.lineas.filter(l => en(l[0], l[1]) && en(l[2], l[3])), arcos: d.arcos.filter(l => en(l[0], l[1]) && en(l[4], l[5])), circulos: d.circulos.filter(c => en(c[0], c[1])) };
}

const rotulosDeViga = d => d.textos.flatMap(([s, x, y, h, g, capa]) => {
  const m = s.replace(/\s+/g, " ").trim().match(VIGA);
  if (!m) return [];
  const b = medida(m[2]), hv = medida(m[3]);
  return b >= .08 && b <= 1.5 && hv >= .1 && hv <= 3 ? [{ nombre: m[1].replace(/\s/g, "").replace(/[´`’]/g, "'"), b, h: hv, x, y, alto: h, largo: s.length * h * .75, giro: g, vertical: Math.abs(Math.sin(g * Math.PI / 180)) > .7, capa }] : [];
});

// Par de líneas paralelas a la distancia b más cercanas al rótulo. s corre a lo largo de la viga y c es la coordenada transversal.
function parDe(r, rectas) {
  const v = r.vertical, s0 = v ? r.y : r.x, c0 = (v ? r.x : r.y) + (v ? -1 : 1) * r.alto / 2, cerca = rectas.filter(l => l.v === v && Math.abs(l.c - c0) < r.b + 4 * r.alto && l.a < s0 + r.largo + 1 && l.z > s0 - 1);
  let mejor;
  for (const p of cerca) for (const q of cerca) {
    const e = Math.abs(q.c - p.c - r.b), lejos = Math.abs((p.c + q.c) / 2 - c0);
    if (q.c > p.c && e < .012 && lejos < r.b / 2 + 3 * r.alto && (!mejor || lejos + 5 * e < mejor.nota)) mejor = { c0: p.c, c1: q.c, nota: lejos + 5 * e, capas: [p.capa, q.capa] };
  }
  return mejor;
}
const rectasDe = lineas => lineas.flatMap(([x0, y0, x1, y1, capa]) => {
  const dx = Math.abs(x1 - x0), dy = Math.abs(y1 - y0);
  return Math.max(dx, dy) < .02 ? [] : dy < dx * .01 ? [{ v: false, c: (y0 + y1) / 2, a: Math.min(x0, x1), z: Math.max(x0, x1), capa }] : dx < dy * .01 ? [{ v: true, c: (x0 + x1) / 2, a: Math.min(y0, y1), z: Math.max(y0, y1), capa }] : [];
});

// Coordenadas casi iguales (hasta 1,2 cm) pasan a ser la misma: el dibujo a mano deja esas diferencias.
function imantar(valores) {
  const s = [...valores].sort((a, b) => a.v - b.v), g = [];
  for (const o of s) { const u = g.at(-1); if (u && o.v - u.v0 < .012) { u.s += o.v * o.p; u.p += o.p; } else g.push({ v0: o.v, s: o.v * o.p, p: o.p }); }
  const c = g.map(u => u.s / u.p);
  return v => { let m = v, d = TOL; for (const k of c) if (Math.abs(k - v) < d) { d = Math.abs(k - v); m = k; } return m; };
}

// Trazos -> regiones cerradas mínimas, con las regiones que tienen adentro descontadas.
export function regiones(trazos, recortador) {
  const rectos = rectasDe(trazos.map(t => [...t, ""]));
  const X = imantar(rectos.filter(r => r.v).map(r => ({ v: r.c, p: r.z - r.a }))), Y = imantar(rectos.filter(r => !r.v).map(r => ({ v: r.c, p: r.z - r.a })));
  let S = trazos.map(([a, b, c, d]) => {
    let p = [X(a), Y(b), X(c), Y(d)];
    if (Math.abs(a - c) < Math.abs(b - d) * .01) p[2] = p[0]; else if (Math.abs(b - d) < Math.abs(a - c) * .01) p[3] = p[1];
    return p;
  }).filter(p => Math.hypot(p[2] - p[0], p[3] - p[1]) > .005);
  // Una línea que se queda corta hasta 12 cm se alarga; si sobra, la punta suelta se borra después.
  S = S.map(([a, b, c, d]) => a === c ? (b < d ? [a, b - .12, c, d + .12] : [a, b + .12, c, d - .12]) : b === d ? (a < c ? [a - .12, b, c + .12, d] : [a + .12, b, c - .12, d]) : [a, b, c, d]);
  const cortes = S.map(() => [0, 1]);
  for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length; j++) {
    const [ax, ay, bx, by] = S[i], [cx, cy, dx, dy] = S[j];
    if (Math.max(ax, bx) < Math.min(cx, dx) - .02 || Math.max(cx, dx) < Math.min(ax, bx) - .02 || Math.max(ay, by) < Math.min(cy, dy) - .02 || Math.max(cy, dy) < Math.min(ay, by) - .02) continue;
    const ux = bx - ax, uy = by - ay, vx = dx - cx, vy = dy - cy, k = ux * vy - uy * vx, lu = Math.hypot(ux, uy), lv = Math.hypot(vx, vy);
    if (Math.abs(k) > 1e-6 * lu * lv) {
      const t = ((cx - ax) * vy - (cy - ay) * vx) / k, w = ((cx - ax) * uy - (cy - ay) * ux) / k, et = .02 / lu, ew = .02 / lv;
      if (t >= -et && t <= 1 + et && w >= -ew && w <= 1 + ew) { cortes[i].push(t); cortes[j].push(w); }
    } else if (Math.abs((cx - ax) * uy - (cy - ay) * ux) / lu < .002) {
      for (const [x, y] of [[cx, cy], [dx, dy]]) { const t = ((x - ax) * ux + (y - ay) * uy) / lu / lu; if (t > 0 && t < 1) cortes[i].push(t); }
      for (const [x, y] of [[ax, ay], [bx, by]]) { const t = ((x - cx) * vx + (y - cy) * vy) / lv / lv; if (t > 0 && t < 1) cortes[j].push(t); }
    }
  }
  const nudos = [], celdas = new Map();
  const nudo = (x, y) => {
    const i = Math.floor(x / .02), j = Math.floor(y / .02);
    for (let a = i - 1; a <= i + 1; a++) for (let b = j - 1; b <= j + 1; b++) for (const n of celdas.get(a + "," + b) || []) if (Math.hypot(nudos[n][0] - x, nudos[n][1] - y) < .008) return n;
    nudos.push([x, y]); const k = i + "," + j; celdas.set(k, [...celdas.get(k) || [], nudos.length - 1]); return nudos.length - 1;
  };
  const vec = new Map(), une = (a, b) => { if (a !== b) { (vec.get(a) || vec.set(a, new Set()).get(a)).add(b); (vec.get(b) || vec.set(b, new Set()).get(b)).add(a); } };
  S.forEach(([ax, ay, bx, by], i) => { const n = [...new Set(cortes[i])].sort((a, b) => a - b).map(t => nudo(ax + (bx - ax) * t, ay + (by - ay) * t)); for (let k = 1; k < n.length; k++) une(n[k - 1], n[k]); });
  const cola = [...vec.keys()];
  while (cola.length) { const n = cola.pop(), v = vec.get(n); if (v?.size === 1) { const [m] = v; vec.delete(n); vec.get(m).delete(n); cola.push(m); } else if (v && !v.size) vec.delete(n); }
  const orden = new Map([...vec].map(([n, v]) => [n, [...v].sort((a, b) => Math.atan2(nudos[a][1] - nudos[n][1], nudos[a][0] - nudos[n][0]) - Math.atan2(nudos[b][1] - nudos[n][1], nudos[b][0] - nudos[n][0]))]));
  const visto = new Set(), caras = [], bordes = [];
  for (const [n, v] of orden) for (const m of v) {
    if (visto.has(n + ">" + m)) continue;
    const c = []; let a = n, b = m;
    do { visto.add(a + ">" + b); c.push(nudos[a]); const o = orden.get(b), k = o[(o.indexOf(a) - 1 + o.length) % o.length]; a = b; b = k; } while (!(a === n && b === m) && c.length < 20000);
    const A = area(c);
    if (A > .002) caras.push(c); else if (A < -.002) bordes.push(c.reverse());
  }
  // Quita vértices alineados y descuenta lo que flota adentro.
  const limpio = c => c.filter((p, i) => { const a = c.at(i - 1), b = c[(i + 1) % c.length]; return Math.abs((p[0] - a[0]) * (b[1] - a[1]) - (p[1] - a[1]) * (b[0] - a[0])) > 1e-6; });
  const C = caras.map(limpio).filter(c => c.length > 2), B = bordes.map(limpio).filter(c => c.length > 2).map(c => ({ c, A: area(c), k: caja(c) }));
  return C.map(c => {
    const A = area(c), k = caja(c), hijos = B.filter(b => b.A < A - .001 && b.k[0] >= k[0] - .001 && b.k[1] >= k[1] - .001 && b.k[2] <= k[2] + .001 && b.k[3] <= k[3] + .001 && dentro([(b.c[0][0] + b.c[1][0]) / 2, (b.c[0][1] + b.c[1][1]) / 2], c));
    return hijos.length ? recortador.difference([c], ...hijos.map(b => [b.c])) : [[c]];
  }).filter(m => m.length);
}

// Una diagonal tacha un vacío cuando su caja está dibujada por los cuatro lados.
function vacios(lineas) {
  const R = rectasDe(lineas), sal = [];
  for (const [x0, y0, x1, y1, capa] of lineas) {
    const k = [Math.min(x0, x1), Math.min(y0, y1), Math.max(x0, x1), Math.max(y0, y1)], w = k[2] - k[0], h = k[3] - k[1];
    if (w < .04 || h < .04) continue;
    // La diagonal puede no llegar justo a la esquina: cada lado se busca hasta 8 cm y se toma la recta más completa.
    const lado = (v, i, a, z) => {
      let m = [0, k[i]];
      for (const c of new Set(R.filter(r => r.v === v && Math.abs(r.c - k[i]) < .08).map(r => r.c))) {
        const t = unir(R.filter(r => r.v === v && Math.abs(r.c - c) < .01).map(r => [Math.max(r.a, a), Math.min(r.z, z)]).filter(t => t[1] > t[0])).reduce((s, t) => s + t[1] - t[0], 0) / (z - a) - Math.abs(c - k[i]);
        if (t > m[0]) m = [t, c];
      }
      return m;
    };
    const L = [lado(true, 0, k[1], k[3]), lado(false, 1, k[0], k[2]), lado(true, 2, k[1], k[3]), lado(false, 3, k[0], k[2])];
    // una X se acepta con tres lados: el cuarto suele quedar sin dibujar contra otra viga
    const equis = lineas.some(m => Math.sign((m[2] - m[0]) * (m[3] - m[1])) === -Math.sign((x1 - x0) * (y1 - y0)) && Math.abs(Math.min(m[0], m[2]) - k[0]) + Math.abs(Math.max(m[0], m[2]) - k[2]) + Math.abs(Math.min(m[1], m[3]) - k[1]) + Math.abs(Math.max(m[1], m[3]) - k[3]) < .1);
    if (L.filter(t => t[0] > .7).length >= (equis ? 3 : 4)) sal.push({ k: L.map(t => t[1]), capa });
  }
  return sal.filter((a, i) => !sal.slice(0, i).some(b => a.k.every((v, j) => Math.abs(v - b.k[j]) < .09)));
}

export function leerEjes(d) {
  const sal = [];
  for (const [s, x, y, h] of d.textos) {
    if (!/^([A-Z]|\d{1,2})['´’]?$/.test(s.trim())) continue;
    const c = d.circulos.filter(c => c[2] > h * .8 && c[2] < h * 4 && Math.hypot(c[0] - x, c[1] - y) < c[2] * 1.2).sort((a, b) => a[2] - b[2])[0];
    if (!c) continue;
    const l = d.lineas.filter(l => [[0, 1], [2, 3]].some(([i, j]) => Math.abs(Math.hypot(l[i] - c[0], l[j] - c[1]) - c[2]) < .15 * c[2] + .02)).sort((a, b) => Math.hypot(b[2] - b[0], b[3] - b[1]) - Math.hypot(a[2] - a[0], a[3] - a[1]))[0];
    if (!l || Math.hypot(l[2] - l[0], l[3] - l[1]) < 1) continue;
    const v = Math.abs(l[3] - l[1]) > Math.abs(l[2] - l[0]);
    if (!sal.some(e => e.nombre === s.trim() && e.v === v)) sal.push({ nombre: s.trim(), v, c: v ? c[0] : c[1] });
  }
  return sal.sort((a, b) => b.v - a.v || a.c - b.c);
}

// Título más cercano por debajo de la planta, en cualquiera de las formas usuales.
const tituloDe = d => d.textos.filter(t => /PLANTA|NIVEL\s*\d|PISO\s*\d|CUBIERTA|TERRAZA/i.test(t[0])).map(t => t[0].replace(/\s+/g, " ").trim()).join(" · ").slice(0, 160);

export function leerPlanta(dibujo, recortador, op = {}) {
  const alertas = [], avisa = (nivel, texto, en) => alertas.push({ nivel, texto, en });
  const ignorar = new Set(op.ignorar || []);
  // La unidad declarada en el DWG no es confiable: vale la escala con la que más rótulos encuentran su par de líneas.
  let mejor;
  for (const k of [1, .01, .001]) {
    let d = escalar(dibujo, k); const rot = rotulosDeViga(d), rectas = rectasDe(d.lineas.filter(l => !NO_TRAZO.test(l[4])));
    const n = rot.filter(r => parDe(r, rectas)).length;
    if (!mejor || n > mejor.n) mejor = { k, d, n, total: rot.length };
  }
  if (mejor.total && !mejor.n) avisa("ALTA", "Hay rótulos de viga, pero ninguno queda entre dos líneas separadas por su ancho. Revisa si la planta está a escala en el espacio modelo.");
  let d = mejor.d;
  const angulos = new Map(); for (const l of d.lineas) { if (NO_TRAZO.test(l[4])) continue; const L = Math.hypot(l[2] - l[0], l[3] - l[1]), g = ((Math.atan2(l[3] - l[1], l[2] - l[0]) * 180 / Math.PI % 90) + 90) % 90, r = Math.round(g * 5) / 5 % 90; angulos.set(r, (angulos.get(r) || 0) + L); }
  let giro = [...angulos].sort((a, b) => b[1] - a[1])[0]?.[0] || 0; if (giro > 45) giro -= 90;
  if (Math.abs(giro) > .5) { d = girar(d, -giro * Math.PI / 180); avisa("INFO", `La planta está girada ${giro.toFixed(1)}°: se modela alineada con sus ejes.`); } else giro = 0;

  const ejes = leerEjes(d), rot = rotulosDeViga(d), lineas = d.lineas.filter(l => !NO_TRAZO.test(l[4]) && !ignorar.has(l[4])), rectas = rectasDe(lineas);
  const deColumna = l => op.columnas ? op.columnas.includes(l) : /COLUM/i.test(l);
  const cerradas = ls => regiones(ls.map(l => l.slice(0, 4)), recortador).map(m => m[0][0]);
  let columnas = cerradas(lineas.filter(l => deColumna(l[4]))).filter(p => { const A = area(p); return A > .03 && A < 6; }).map(p => ({ p, k: caja(p), A: area(p) }));
  columnas = columnas.filter(a => !columnas.some(b => b !== a && b.A > a.A && a.k[0] >= b.k[0] - .01 && a.k[1] >= b.k[1] - .01 && a.k[2] <= b.k[2] + .01 && a.k[3] <= b.k[3] + .01));
  if (!columnas.length) avisa("MEDIA", "No se encontraron columnas: ninguna capa visible tiene «COLUM» en el nombre. Escoge la capa de columnas.");

  // Fundación: dados (cuadrados junto a su rótulo) y círculos de pilas.
  const dados = d.textos.filter(t => /^DADO/i.test(t[0])).length || /PILA|CIMENTA|FUNDACI/i.test(tituloDe(d)) ? leerDados(d, lineas, cerradas, columnas) : [];
  const pilas = leerPilas(d, dados, columnas);

  const pares = [], sinPar = [];
  for (const r of rot) { const p = parDe(r, rectas); if (p) pares.push({ ...r, ...p }); else sinPar.push(r); }
  for (const r of sinPar) avisa("ALTA", `${r.nombre} (${r.b} x ${r.h}): no hay dos líneas separadas ${r.b} m junto al rótulo. No se modeló.`, [r.x, r.y]);

  const huecos = vacios(lineas), tacha = l => { const w = Math.abs(l[2] - l[0]), h = Math.abs(l[3] - l[1]); return w > .04 && h > .04 && huecos.some(({ k }) => Math.min(l[0], l[2]) > k[0] - .06 && Math.max(l[0], l[2]) < k[2] + .06 && Math.min(l[1], l[3]) > k[1] - .06 && Math.max(l[1], l[3]) < k[3] + .06); };
  const arcos = d.arcos.filter(a => !NO_TRAZO.test(a[6]) && !ignorar.has(a[6])).flatMap(a => { const p = puntosArco(a); return p.slice(1).map((q, i) => [...p[i], ...q]); });
  const trazos = [...lineas.filter(l => !tacha(l)).map(l => l.slice(0, 4)), ...arcos, ...huecos.flatMap(({ k }) => rect(...k).map((p, i, r) => [...p, ...r[(i + 1) % 4]]))], esFund = dados.length > 0;
  if (esFund) for (const [x, y, r, c] of d.circulos) if (r >= .25 && r <= 1.2 && !NO_TRAZO.test(c) && pilas.some(p => Math.hypot(p.x - x, p.y - y) < .1)) circulo(x, y, r).forEach((p, i, a) => trazos.push([...p, ...a[(i + 1) % a.length]]));
  let caras = regiones(trazos, recortador).flat().map(p => ({ p, k: caja(p[0]), A: areaMulti([p]) }));

  // Red de vigas: regiones donde cae un rótulo, o que caben justo en la franja de una viga rotulada.
  const punto = r => { const c = (r.c0 + r.c1) / 2; return Array.from({ length: 9 }, (_, i) => { const s = (r.vertical ? r.y : r.x) + r.largo * (.2 + .06 * i); return r.vertical ? [c, s] : [s, c]; }); };
  const enCara = (q, p) => dentro(q, p[0]) && !p.slice(1).some(h => dentro(q, h));
  const col = columnas.map(c => [c.p]), macizos = [...col, ...dados.map(o => [o.p]), ...pilas.filter(p => !dados.some(o => dentro([p.x, p.y], o.p))).map(p => [circulo(p.x, p.y, p.r)])];
  const franjas = k => { const f = pares.map(r => r.vertical ? rect(r.c0 - .01, k[1] - 1, r.c1 + .01, k[3] + 1) : rect(k[0] - 1, r.c0 - .01, k[2] + 1, r.c1 + .01)).filter(f => { const q = caja(f); return q[0] < k[2] && q[2] > k[0] && q[1] < k[3] && q[3] > k[1]; }); return f.length ? recortador.union([f[0]], ...f.slice(1).map(p => [p])) : [[rect(0, 0, 1e-6, 1e-6)]]; };
  for (const c of caras) {
    c.col = areaMulti(col.length ? recortador.intersection([c.p], col) : []) > .9 * c.A;
    c.hueco = !c.col && huecos.some(h => c.k[0] > h.k[0] - .11 && c.k[1] > h.k[1] - .11 && c.k[2] < h.k[2] + .11 && c.k[3] < h.k[3] + .11);
    c.red = !c.hueco && (c.col || pares.some(r => punto(r).some(q => enCara(q, c.p))) || areaMulti(recortador.intersection([c.p], ...[franjas(c.k)])) > .96 * c.A);
  }
  // Esquinas curvas y tramos cortos: región sin rótulo, tan ancha como la viga que toca.
  for (let vuelta = 0; vuelta < 3; vuelta++) for (const c of caras) {
    if (c.red || c.hueco || c.p.length > 1) continue;
    const ancho = 2 * c.A / perimetro(c.p[0]), w = c.k[2] - c.k[0], h = c.k[3] - c.k[1], v = h > w, rojo = (x, y) => caras.some(o => o.red && enCara([x, y], o.p)), mx = (c.k[0] + c.k[2]) / 2, my = (c.k[1] + c.k[3]) / 2, e = .03;
    if (c.A > .95 * w * h) {                                      // recto: se apoya en vigas por las dos puntas y no por los lados
      const puntas = v ? [rojo(mx, c.k[1] - e), rojo(mx, c.k[3] + e)] : [rojo(c.k[0] - e, my), rojo(c.k[2] + e, my)], lados = v ? [rojo(c.k[0] - e, my), rojo(c.k[2] + e, my)] : [rojo(mx, c.k[1] - e), rojo(mx, c.k[3] + e)];
      c.red = pares.some(r => Math.abs(r.b - Math.min(w, h)) < .02) && puntas.every(Boolean) && !lados.every(Boolean);
    } else c.red = c.p[0].length > 6 && pares.some(r => ancho > .72 * r.b && ancho <= r.b * 1.02) && losaDeBorde(c, caras.filter(o => o.red && !o.col));
  }
  const red = caras.filter(c => c.red), redU = red.length ? recortador.union([red[0].p], ...red.slice(1).map(c => c.p)) : [], soltas = pilas.filter(p => !dados.some(o => dentro([p.x, p.y], o.p))).map(p => [circulo(p.x, p.y, p.r + .11)]), cuerpo = macizos.length ? recortador.union(redU, ...macizos, ...soltas) : redU;

  // Cada viga ocupa su franja completa dentro de la red, sin pasar por donde el plano ya no la dibuja.
  const vigas = pares.map(r => {
    const v = r.vertical, F = (a, z, m = .01) => v ? rect(r.c0 + m, a, r.c1 - m, z) : rect(a, r.c0 + m, z, r.c1 - m), s = (v ? r.y : r.x) + r.largo / 2;
    const K = cuerpo.flat().reduce((k, p) => { const c = caja(p); return [Math.min(k[0], c[0]), Math.min(k[1], c[1]), Math.max(k[2], c[2]), Math.max(k[3], c[3])]; }, [Infinity, Infinity, -Infinity, -Infinity]);
    const a = v ? K[1] : K[0], z = v ? K[3] : K[2];
    if (!(z > a)) return { ...r, a: s, z: s };
    const fuera = recortador.difference([F(a, z)], cuerpo).flatMap(p => { const k = caja(p[0]); const t = v ? [k[1], k[3]] : [k[0], k[2]]; return t[1] - t[0] > .02 ? [t] : []; });
    const libres = [], F2 = unir(fuera, .001); let u = a; for (const [p, q] of [...F2, [z, z]]) { if (p - u > .05) libres.push([u, p]); u = Math.max(u, q); }
    const t = libres.map(t => ({ t, d: Math.max(t[0] - s, s - t[1], 0) })).sort((p, q) => p.d - q.d)[0];
    return t && t.d < 1 ? { ...r, a: t.t[0], z: t.t[1] } : { ...r, a: s, z: s };
  }).filter(r => r.z - r.a > .05 || (avisa("ALTA", `${r.nombre}: sus líneas no cierran una región. No se modeló.`, [r.x, r.y]), false));
  // El mismo nombre rotulado dos veces en la misma franja es una sola viga.
  const unicas = vigas.filter((r, i) => !vigas.slice(0, i).some(q => q.nombre === r.nombre && q.vertical === r.vertical && Math.abs(q.c0 - r.c0) < .02 && Math.abs(q.a - r.a) < .05 && Math.abs(q.z - r.z) < .05));
  // Dos vigas de distinto ancho seguidas en la misma franja (V-B de 0,40 y V-B' de 0,30): la angosta cabe dentro de la ancha y no debe invadirla.
  for (const r of unicas) for (const w of unicas) if (w.vertical === r.vertical && w.b > r.b + .02 && r.c0 > w.c0 - .02 && r.c1 < w.c1 + .02) {
    const s = (r.vertical ? r.y : r.x) + r.largo / 2;
    if (s > w.z) r.a = Math.max(r.a, w.z); else if (s < w.a) r.z = Math.min(r.z, w.a);
  }
  // En los cruces el concreto queda en la viga más alta; si empatan, en la más ancha y luego en la más larga.
  unicas.sort((p, q) => q.h - p.h || q.b - p.b || (q.z - q.a) - (p.z - p.a));
  let ocupado = macizos.length ? recortador.union(...macizos) : [];
  const cuerpos = [];
  for (const r of unicas) {
    const f = r.vertical ? rect(r.c0, r.a, r.c1, r.z) : rect(r.a, r.c0, r.z, r.c1), m = limpiar(recortador.difference([f], ocupado));
    ocupado = ocupado.length ? recortador.union(ocupado, [f]) : [[f]];
    // Dos vigas distintas en la misma franja (VT-10 y VT-12): cada tramo es de la que tenga el rótulo más cerca.
    const hermanas = unicas.filter(q => q !== r && q.nombre !== r.nombre && q.vertical === r.vertical && Math.abs(q.c0 - r.c0) < .02 && Math.abs(q.a - r.a) < .05), i = r.vertical ? 1 : 0;
    const grupos = new Map(), lejos = (q, p) => { const k = caja(p[0]), s = (q.vertical ? q.y : q.x) + q.largo / 2; return Math.max(k[i] - s, s - k[i + 2], 0); };
    for (const p of m) { const de = [r, ...hermanas].sort((a, b) => lejos(a, p) - lejos(b, p))[0]; grupos.set(de, [...grupos.get(de) || [], p]); }
    // Los bordes de la viga quedan rectos: sin esto, un cruce corrido décimas de milímetro deja hilos entre los tramos.
    const pega = v => Math.abs(v - r.c0) < .003 ? r.c0 : Math.abs(v - r.c1) < .003 ? r.c1 : v, recta = m => limpiar(recortador.union(...m.map(p => p.map(a => a.map(([x, y]) => (r.vertical ? [pega(x), y] : [x, pega(y)]).map(redondo))))));
    for (const [q, tramos] of grupos) { const m = recta(tramos), A = areaMulti(m); if (A > .002) cuerpos.push({ nombre: q.nombre, b: q.b, h: q.h, v: q.vertical, m, largo: A / q.b, area: A }); }
  }
  const sobras = [];
  // Lo que queda de la red sin viga rotulada: tramos sin rótulo y esquinas curvas. Toma la sección de la viga que toca.
  for (const p of redU.length ? limpiar(recortador.difference(redU, ocupado.length ? ocupado : [[rect(0, 0, 0, 0)]]), .015) : []) {
    const k = caja(p[0]), w = k[2] - k[0], h = k[3] - k[1], A = areaMulti([p]), recto = A > .85 * w * h, per = perimetro(p[0]), ancho = recto ? Math.min(w, h) : 2 * A / per;
    // Más ancha que cualquier viga rotulada, o de un ancho que ninguna tiene: es losa entre vigas.
    const anchos = pares.map(r => r.b);
    if (2 * A / per > Math.max(...anchos) * 1.02 || recto && ancho > .3 && !anchos.some(b => Math.abs(b - ancho) < .02)) { sobras.push({ p: [p], k, A }); continue; }
    const crece = rect(k[0] - .03, k[1] - .03, k[2] + .03, k[3] + .03), toca = cuerpos.filter(c => !c.sinRotulo && areaMulti(recortador.intersection([crece], c.m)) > 1e-4).sort((a, b) => Math.abs(a.b - ancho) - Math.abs(b.b - ancho))[0];
    const alto = toca?.h ?? op.altoViga ?? .4, b = recto ? Math.round(ancho * 100) / 100 : toca?.b ?? Math.round(ancho * 20) / 20;
    cuerpos.push({ nombre: "Sin rótulo", sinRotulo: true, b, h: alto, v: h > w, m: [p], largo: A / b, area: A });
    avisa("REVISAR", `Tramo de viga sin rótulo de ${b.toFixed(2)} m de ancho y ${(A / b).toFixed(2)} m de largo: se le puso la altura de ${toca ? `${toca.nombre} (${alto} m)` : `${alto} m, supuesta`}.`, [k[0], k[1]]);
  }

  const cajas = huecos.filter(h => (h.k[2] - h.k[0]) * (h.k[3] - h.k[1]) > .005), losas = [], dibujoHuecos = cajas.map(h => rect(...h.k));
  for (const s of esFund ? [] : sobras) { const m = dibujoHuecos.length ? limpiar(recortador.difference(s.p, ...dibujoHuecos.map(h => [h]))) : s.p; if (areaMulti(m) > .03) losas.push({ m, h: op.losa || .1, area: areaMulti(m) }); }
  for (const c of caras.filter(c => !c.red && !c.hueco)) {
    if (esFund) continue;
    const triangulo = c.p[0].length === 3 && c.A < 1.5 && col.length && areaMulti(recortador.intersection([rect(c.k[0] - .03, c.k[1] - .03, c.k[2] + .03, c.k[3] + .03)], col)) > 1e-4;
    const toca = triangulo && cuerpos.filter(v => areaMulti(recortador.intersection([rect(c.k[0] - .03, c.k[1] - .03, c.k[2] + .03, c.k[3] + .03)], v.m)) > 1e-4);
    if (triangulo) { losas.push({ macizo: true, m: [c.p], h: Math.max(...toca.map(v => v.h), op.losa || .1), area: c.A }); continue; }
    if (cajas.some(h => c.k[0] >= h.k[0] - .02 && c.k[1] >= h.k[1] - .02 && c.k[2] <= h.k[2] + .02 && c.k[3] <= h.k[3] + .02)) continue;      // pedazo de un vacío
    const borde = losaDeBorde(c, red); if (!borde) { if (c.A > .02) avisa("REVISAR", `Recuadro de ${(c.k[2] - c.k[0]).toFixed(2)} x ${(c.k[3] - c.k[1]).toFixed(2)} m dentro de la losa, sin diagonal: se dejó como losa.`, [c.k[0], c.k[1]]); }
    let m = [c.p]; if (dibujoHuecos.length) m = limpiar(recortador.difference(m, ...dibujoHuecos.map(h => [h])));
    if (areaMulti(m) > .03) losas.push({ m, h: op.losa || .1, area: areaMulti(m) });
  }
  if (!ejes.length) avisa("ALTA", "No se reconocieron ejes con su círculo y su nombre. El modelo no se puede ubicar solo respecto a los demás pisos.");
  const usadas = {}; for (const l of d.lineas) (usadas[l[4]] ||= { capa: l[4], trazos: 0, uso: NO_TRAZO.test(l[4]) || ignorar.has(l[4]) ? "no se usa" : deColumna(l[4]) ? "columnas" : pares.some(p => p.capas.includes(l[4])) ? "vigas" : "contorno" }).trazos++;
  return { titulo: tituloDe(d), escala: mejor.k, giro, ejes, columnas: columnas.map(c => ({ m: [[c.p]], k: c.k, b: Math.min(c.k[2] - c.k[0], c.k[3] - c.k[1]), h: Math.max(c.k[2] - c.k[0], c.k[3] - c.k[1]), area: c.A })),
    vigas: cuerpos, losas, vacios: cajas.map(h => h.k), dados, pilas, contorno: esFund ? contornoFundacion(d, lineas, cerradas, dados) : null, capas: Object.values(usadas), rotulos: rot.length, alertas };
}

const limpiar = (m, minimo = .002) => m.map(p => p.map(r => r.slice(0, -1).map(q => q.map(redondo))).filter((r, i) => r.length > 2 && Math.abs(area(r)) > (i ? 1e-4 : 0))).filter(p => p.length && areaMulti([p]) > minimo);
// Un recuadro interior no toca la red de vigas; una placa sí.
const losaDeBorde = (c, red) => red.some(r => r.k[0] <= c.k[2] + .02 && r.k[2] >= c.k[0] - .02 && r.k[1] <= c.k[3] + .02 && r.k[3] >= c.k[1] - .02 && r.p.some(a => a.some((q, i) => { const o = a[(i + 1) % a.length]; return c.p[0].some((s, j) => { const t = c.p[0][(j + 1) % c.p[0].length]; const L = Math.hypot(t[0] - s[0], t[1] - s[1]), mx = (s[0] + t[0]) / 2, my = (s[1] + t[1]) / 2, l2 = (o[0] - q[0]) ** 2 + (o[1] - q[1]) ** 2, u = l2 ? Math.max(0, Math.min(1, ((mx - q[0]) * (o[0] - q[0]) + (my - q[1]) * (o[1] - q[1])) / l2)) : 0; return L > .05 && Math.hypot(q[0] + u * (o[0] - q[0]) - mx, q[1] + u * (o[1] - q[1]) - my) < .01; }); })));

function leerDados(d, lineas, cerradas, columnas) {
  const rot = d.textos.filter(t => /^DADO/i.test(t[0])), sal = [];
  const cuadros = [...new Set(lineas.map(l => l[4]))].filter(c => !/COLUM/i.test(c)).flatMap(c => { const ls = lineas.filter(l => l[4] === c); return ls.length > 600 ? [] : cerradas(ls).map(p => ({ p, k: caja(p), capa: c })); });
  for (const q of cuadros) {
    const w = q.k[2] - q.k[0], h = q.k[3] - q.k[1];
    if (q.p.length !== 4 || w < .6 || h < .6 || w > 5 || h > 5 || area(q.p) < .95 * w * h) continue;
    if (!d.circulos.some(c => c[2] >= .2 && c[2] <= 1.5 && c[0] > q.k[0] && c[0] < q.k[2] && c[1] > q.k[1] && c[1] < q.k[3])) continue;       // un dado cubre su pila
    if (sal.some(s => Math.abs(s.k[0] - q.k[0]) < .05 && Math.abs(s.k[1] - q.k[1]) < .05)) continue;
    const t = rot.map(t => ({ t, d: Math.hypot(t[1] - (q.k[0] + q.k[2]) / 2, t[2] - (q.k[1] + q.k[3]) / 2) })).sort((a, b) => a.d - b.d)[0];
    sal.push({ p: q.p, k: q.k, nombre: t && t.d < 2.5 ? t.t[0].trim() : "Dado", b: w, l: h });
  }
  return sal;
}

// Fustes: el círculo que se repite. Campanas: círculos mayores que lo contienen, o contornos cerrados con arco en las esquinas del lote.
function leerPilas(d, dados, columnas) {
  if (!dados.length) return [];
  const radios = new Map(); for (const c of d.circulos) if (c[2] >= .25 && c[2] <= 1.5 && !NO_TRAZO.test(c[3]) && (dados.some(o => c[0] > o.k[0] && c[0] < o.k[2] && c[1] > o.k[1] && c[1] < o.k[3]))) { const r = c[2].toFixed(2); radios.set(r, (radios.get(r) || 0) + 1); }
  const rf = +([...radios].sort((a, b) => b[1] - a[1])[0]?.[0] || 0), sal = [];
  if (!rf) return [];
  for (const c of d.circulos) if (Math.abs(c[2] - rf) < .01 && !sal.some(p => Math.hypot(p.x - c[0], p.y - c[1]) < .1)) sal.push({ x: c[0], y: c[1], r: c[2] });
  const curvas = d.arcos.map(a => ({ p: puntosArco(a), capa: a[6] })), usadas = new Set();
  for (const p of sal) {
    const grandes = d.circulos.filter(c => c[2] > p.r + .11 && c[2] < 4 && Math.hypot(c[0] - p.x, c[1] - p.y) < c[2]).sort((a, b) => Math.hypot(a[0] - p.x, a[1] - p.y) - Math.hypot(b[0] - p.x, b[1] - p.y));
    const g = grandes.sort((a, b) => b[2] - a[2])[0];
    if (g) { p.campana = { r: g[2], x: g[0], y: g[1], p: circulo(g[0], g[1], g[2]) }; continue; }
    // contorno recortado por el lindero: arco cuyos extremos se cierran con líneas de su misma capa
    for (const [i, a] of curvas.entries()) {
      if (usadas.has(i)) continue;
      const [q0, q1] = [a.p[0], a.p.at(-1)], cuerda = Math.hypot(q1[0] - q0[0], q1[1] - q0[1]); if (cuerda < p.r) continue;
      const cadena = cerrarArco(a, d.lineas.filter(l => l[4] === a.capa));
      if (cadena && dentro([p.x, p.y], cadena)) { p.campana = { p: area(cadena) < 0 ? cadena.reverse() : cadena, recortada: true }; p.campana.r = Math.sqrt(area(p.campana.p) / Math.PI); usadas.add(i); break; }
    }
  }
  return sal;
}
function cerrarArco(a, lineas) {
  const c = [...a.p], ini = c[0], usado = new Set(), cerca = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < .02;
  for (let n = 0; n < 8; n++) {
    const u = c.at(-1);
    if (n && cerca(u, ini)) { c.pop(); return c; }
    // la cuerda del propio arco no cierra el contorno
    const i = lineas.findIndex((l, i) => !usado.has(i) && !(cerca([l[0], l[1]], ini) && cerca([l[2], l[3]], a.p.at(-1)) || cerca([l[2], l[3]], ini) && cerca([l[0], l[1]], a.p.at(-1))) && (cerca([l[0], l[1]], u) || cerca([l[2], l[3]], u)));
    if (i < 0) return null;
    usado.add(i); const l = lineas[i]; c.push(cerca([l[0], l[1]], u) ? [l[2], l[3]] : [l[0], l[1]]);
  }
  return null;
}
// Placa de contrapiso: el rectángulo dibujado que abarca todos los dados.
function contornoFundacion(d, lineas, cerradas, dados) {
  const k = dados.reduce((k, o) => [Math.min(k[0], o.k[0]), Math.min(k[1], o.k[1]), Math.max(k[2], o.k[2]), Math.max(k[3], o.k[3])], [Infinity, Infinity, -Infinity, -Infinity]);
  for (const c of new Set(lineas.map(l => l[4]))) { const ls = lineas.filter(l => l[4] === c); if (ls.length > 60) continue; const p = cerradas(ls).find(p => { const q = caja(p); return q.every((v, i) => Math.abs(v - k[i]) < .25); }); if (p) return p; }
  return rect(...k);
}

// Un DWG con todo el edificio: cada planta es su título más las filas de ejes que tiene encima y a la izquierda.
export function buscarPlantas(d) {
  const globos = d.textos.filter(t => /^([A-Z]|\d{1,2})['´’]?$/.test(t[0].trim())).filter(t => d.circulos.some(c => c[2] > t[3] * .8 && c[2] < t[3] * 4 && Math.hypot(c[0] - t[1], c[1] - t[2]) < c[2] * 1.2));
  const sal = [];
  for (const t of d.textos.filter(t => /PLANTA\s+ESTRUCTURAL/i.test(t[0]) && !/CONTIENE|DESPIECE/i.test(t[0]))) {
    const filas = globos.filter(g => /[A-Z]/.test(g[0]) && g[2] > t[2] + 3 && g[2] < t[2] + 60 && Math.abs(g[1] - t[1]) < 60).reduce((f, g) => { const q = f.find(q => Math.abs(q.y - g[2]) < .4 && Math.abs(q.g.at(-1)[1] - g[1]) < 25); if (q) q.g.push(g); else f.push({ y: g[2], g: [g] }); return f; }, []);
    // en una misma fila puede haber varias plantas: se corta cuando el nombre del eje vuelve a empezar
    const grupos = filas.flatMap(f => { const s = [...f.g].sort((a, b) => a[1] - b[1]), r = []; for (const g of s) { const u = r.at(-1); if (u && g[0] > u.at(-1)[0]) u.push(g); else r.push([g]); } return r; }).filter(g => g.length > 1);
    const g = grupos.map(g => ({ g, x0: g[0][1], x1: g.at(-1)[1], y: Math.max(...g.map(q => q[2])) })).filter(q => t[1] > q.x0 - 4 && t[1] < q.x1 + 4).sort((a, b) => b.y - b.x0 * 0 - a.y || a.x0 - b.x0);
    const cerca = g.sort((a, b) => Math.abs((a.x0 + a.x1) / 2 - t[1]) - Math.abs((b.x0 + b.x1) / 2 - t[1]))[0]; if (!cerca) continue;
    const num = globos.filter(q => /\d/.test(q[0]) && q[2] > t[2] - 2 && q[2] < cerca.y && q[1] < cerca.x0 && q[1] > cerca.x0 - 5), izq = num.length ? Math.min(...num.map(q => q[1])) - .5 : cerca.x0 - 2.5;
    sal.push({ titulo: t[0].replace(/\s+/g, " ").trim(), pisos: pisosDe(t[0]), ventana: [izq, t[2] - 1, cerca.x1 + 1, cerca.y + .8] });
  }
  return sal;
}
export function pisosDe(s) {
  s = s.toUpperCase().replace(/\s+/g, " ").replace(/NIVEL\s*[-+±]+\s*[\d.,]+/g, "");
  const n = [...s.matchAll(/(?:NIVEL|PISO)\s*(\d+)/g)].map(m => +m[1]), sal = n.length > 1 && /-|\bA\b/.test(s) ? Array.from({ length: Math.max(...n) - Math.min(...n) + 1 }, (_, i) => `NIVEL ${Math.min(...n) + i}`) : n.map(v => `NIVEL ${v}`);
  for (const k of ["DOBLE ALTURA", "TERRAZA", "CUBIERTA", "SOTANO", "MEZANINE"]) if (s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").includes(k)) sal.push(k);
  if (/^PISO DOBLE/.test(s)) sal.push("DOBLE ALTURA"); if (/^PISO -\s*\d/.test(s)) sal.push("SOTANO");
  if (!sal.length && /CIMENTA|FUNDACI|PILAS/.test(s)) sal.push("SOTANO");
  return sal;
}
// Cota escrita en el título («PISO 2 NIVEL +6.80»), para compararla con la de los alzados.
export const cotaDeTitulo = s => { const m = s.match(/NIVEL\s*([-+±]+)\s*(\d+[.,]\d+)/i); return m ? (m[1].includes("-") && !m[1].includes("+") ? -1 : 1) * parseFloat(m[2].replace(",", ".")) : null; };
// «NIVEL 5 / N.P.A +16.15m» de los alzados de columnas -> cota de cada piso.
export function nivelesDe(d) {
  const sal = new Map();
  for (const t of d.textos) { const m = t[0].replace(/\s+/g, " ").match(/^(NIVEL \d+|DOBLE ALTURA|TERRAZA|CUBIERTA|S[OÓ]TANO|MEZANINE)\s*N\.?\s?P\.?\s?A\.?\s*([-+±]*)\s*([\d.,]+)/i); if (m) sal.set(m[1].toUpperCase().replace("Ó", "O"), (m[2].includes("-") && !m[2].includes("+") ? -1 : 1) * parseFloat(m[3].replace(",", "."))); }
  return [...sal].map(([nombre, cota]) => ({ nombre, cota })).sort((a, b) => a.cota - b.cota);
}
// Cuadro de pilas y alzados «DETALLE DE PILAS / PILAS:4C»: sirven para advertir, no para modelar.
export function pilasEnDetalles(d) {
  const sal = {}, pon = (n, k, v, de) => ((sal[n] ||= {})[de] ||= {})[k] = Math.round(v * 100) / 100;
  const cab = d.textos.filter(t => /^FUSTE/i.test(t[0].trim())).map(f => ({ f, c: d.textos.find(t => /^CAMPANA/i.test(t[0].trim()) && Math.abs(t[2] - f[2]) < .5 && Math.abs(t[1] - f[1]) < 6), h: d.textos.find(t => /^h\s*PILA/i.test(t[0].trim()) && Math.abs(t[2] - f[2]) < .5 && Math.abs(t[1] - f[1]) < 6) })).find(c => c.c);
  if (cab) for (const t of d.textos) if (/^\d[A-Z]$/.test(t[0].trim()) && t[2] < cab.f[2] && t[2] > cab.f[2] - 25 && t[1] < cab.f[1] && t[1] > cab.f[1] - 20) {
    const en = c => c && d.textos.filter(u => /^\d+[.,]\d+$/.test(u[0].trim()) && Math.abs(u[2] - t[2]) < .35 && Math.abs(u[1] - c[1]) < .9)[0], f = en(cab.f), c = en(cab.c), h = en(cab.h);
    if (f && c) { pon(t[0].trim(), "fuste", medida(f[0]), "cuadro"); pon(t[0].trim(), "campana", medida(c[0]), "cuadro"); if (h) pon(t[0].trim(), "largo", parseFloat(h[0].replace(",", ".")), "cuadro"); }
  }
  for (const t of d.textos) { const m = t[0].replace(/\s+/g, " ").match(/PILAS?:\s*([\dA-Z]+(?:\s*-\s*[\dA-Z]+)*)/i); if (!m) continue;
    for (const [re, k] of [[/Ø\s*f\s*=/i, "fuste"], [/Ø\s*c\s*=/i, "campana"]]) { const q = d.cotas.filter(q => re.test(q[7]) && Math.abs(q[0] - t[1]) < 5 && q[1] > t[2] - 1 && q[1] < t[2] + 6).sort((a, b) => Math.hypot(a[0] - t[1], a[1] - t[2]) - Math.hypot(b[0] - t[1], b[1] - t[2]))[0]; if (q) for (const n of m[1].split("-")) pon(n.trim(), k, q[6], "alzado"); } }
  return sal;
}
export function contradicciones(pilas, ejes, detalle, nudo) {
  const sal = [], f = v => v.toFixed(2);
  for (const p of pilas) { const n = nudo(ejes, [p.x, p.y]), q = detalle[n]; if (!q) continue;
    for (const [k, v] of [["fuste", 2 * p.r], ["campana", p.campana && 2 * p.campana.r]]) for (const [de, t] of [["el cuadro de pilas", q.cuadro], ["su alzado", q.alzado]]) if (v && t?.[k] && Math.abs(t[k] - v) > .06) sal.push({ nivel: "ALTA", k: `${k} ${de}`, pila: n, texto: `Pila ${n}: ${de} dice ${k} de ${f(t[k])} m y la planta dibuja ${f(v)} m.` }); }
  // Si es el mismo error en casi todas, una sola advertencia.
  const g = Object.groupBy(sal, a => a.k);
  return Object.values(g).flatMap(l => l.length < 4 ? l : [{ nivel: "ALTA", texto: `${l.length} pilas (${l.map(a => a.pila).join(", ")}) se contradicen. Por ejemplo, ${l[0].texto.charAt(0).toLowerCase()}${l[0].texto.slice(1)}` }]).map(a => ({ ...a, texto: a.texto + " Se modeló lo dibujado en planta." }));
}
