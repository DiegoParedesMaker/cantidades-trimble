// Área aproximada de cada recinto rotulado en una planta. El nombre del espacio es la semilla: se llena hasta los muros
// y las puertas quedan como cuellos angostos donde se parten los vecinos. El resultado se da en m² y como % del piso.
const ESPACIO = /\b(AP(AR)?TO\.?|APARTA|CASA|LOCAL|OFICINA|BODEGA|HABITACI|ALCOBA|DORMITORIO|SALA|SAL[OÓ]N|COMEDOR|ESTAR|ESTUDIO|COCIN|BA[NÑ]O|W\.?C|SANITARIO|VESTI|DUCHA|ROPAS|LAVANDER|ASEO|BASURA|RESIDUO|RECICL|ACOPIO|SHUT|TANQUE|BOMBAS|PLANTA EL|SUBESTACI|TRANSFORMADOR|CELDAS|TABLEROS?|MEDIDORES|CONTADORES|SET[IUS]|TELECOM|RACK|PARQUEAD|CIRCULACI|HALL|PASILLO|CORREDOR|VEST[IÍ]BULO|LOBBY|ACCESO|PORTER|RECEPCI|ADMINISTRACI|PUNTO FIJO|ESCALERA|ASCENSOR(ES)?|FOSO|VAC[IÍ]O|BUITR[OÓ]N|DUCTO|GIMNASIO|SAUNA|TURCO|JACUZZI|PISCINA|TERRAZA|BALC[OÓ]N|ZONA|JARD[IÍ]N|PATIO|DEP[OÓ]SITO|CUARTO|TALLER|MUELLE|NAVE|COWORK|LOUNGE|CANCHA|PISTA|BBQ|FIRE|MATERA|CUBIERTA|MANTENIMIENTO|DOMICILIOS|VEHICULAR)\b/i;
const NOTA = /:|\b(VER|PROY|DET|DETALLE|PLANTA|CORTE|SECCI|FACHADA|CONVENC|CUADRO|PISO|NIVEL|MURO|TUBER|CAJA|TOMA|SALIDA DE|TABLEROS? EL[EÉ]CTRICOS?)\b/i;
const HUECO = /\b(VAC[IÍ]O|BUITR[OÓ]N|DUCTO|FOSO)\b/i;
const MAX_PX = 7e6, TONOS = [110, 150, 190, 215];
export const esRecinto = t => t.length > 2 && t.length < 42 && /^\s*[A-ZÁÉÍÓÚÑ]/.test(t) && ESPACIO.test(t) && !NOTA.test(t);

// La escala del dibujo: la que está junto al título de la planta; si no, la que más se repite.
export function escala(sitio) {
  const v = [];
  for (const [t, x, y, , p] of sitio) { const m = /(?:^|\s|ESC(?:ALA)?\.? ?:? ?)1 ?[:/] ?(\d{2,4})\b/i.exec(t), n = +m?.[1]; if (n >= 20 && n <= 1000) v.push({ n, x, y, p }); }
  const titulo = sitio.filter(o => /\bPLANTA\b/i.test(o[0]) && o[0].length < 70);
  let mejor, d = Infinity;
  for (const e of v) for (const [, x, y, h, p] of titulo) if (p === e.p) { const q = Math.hypot(x - e.x, y - e.y) / (h || 1); if (q < 12 && q < d) { d = q; mejor = e; } }
  const c = {}; v.forEach(e => c[e.n] = (c[e.n] || 0) + 1);
  return mejor?.n ?? (+Object.entries(c).sort((a, b) => b[1] - a[1])[0]?.[0] || 0);
}

function distancia(bar, W, H) {      // distancia al muro más cercano, en tercios de píxel
  const d = new Uint16Array(W * H);
  for (let i = 0; i < d.length; i++) d[i] = bar[i] ? 0 : 60000;
  for (let y = 0, i = 0; y < H; y++) for (let x = 0; x < W; x++, i++) if (d[i]) {
    let m = d[i]; if (x) m = Math.min(m, d[i - 1] + 3); if (y) { m = Math.min(m, d[i - W] + 3); if (x) m = Math.min(m, d[i - W - 1] + 4); if (x < W - 1) m = Math.min(m, d[i - W + 1] + 4); } d[i] = m;
  }
  for (let y = H - 1, i = W * H - 1; y >= 0; y--) for (let x = W - 1; x >= 0; x--, i--) if (d[i]) {
    let m = d[i]; if (x < W - 1) m = Math.min(m, d[i + 1] + 3); if (y < H - 1) { m = Math.min(m, d[i + W] + 3); if (x < W - 1) m = Math.min(m, d[i + W + 1] + 4); if (x) m = Math.min(m, d[i + W - 1] + 4); } d[i] = m;
  }
  return d;
}

// Un vacío se dibuja con dos diagonales que se cruzan: se siguen desde el cruce hasta las cuatro esquinas.
function equis(tinta, W, H, x, y, m) {
  const pinta = (a, b) => { a |= 0; b |= 0; for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const c = a + i, f = b + j; if (c >= 0 && f >= 0 && c < W && f < H && tinta[f * W + c]) return true; } return false; };
  let mejor = null;
  const r = Math.round(2 * m), paso = 2, tope = Math.round(12 * m);
  for (let b = y - r; b <= y + r; b += paso) for (let a = x - r; a <= x + r; a += paso) {
    if (a < 0 || b < 0 || a >= W || b >= H || !tinta[(b | 0) * W + (a | 0)]) continue;
    for (let g = 12; g <= 78; g += .5) {
      const c = Math.cos(g * Math.PI / 180), s = Math.sin(g * Math.PI / 180); let n = 0, salto = 0;
      for (let q = 0; q < tope && salto < 8; q += 1.5) {
        let ok = true, lados = 0;      // línea sola: con tinta a lado y lado ya se llegó al borde o es un achurado
        for (const [u, v] of [[1, 1], [-1, -1], [1, -1], [-1, 1]]) {
          const X = a + u * c * q, Y = b + v * s * q; if (!pinta(X, Y)) { ok = false; break; }
          if (q > 14) for (const z of [-6, 6]) { const A = X - v * s * z | 0, B = Y + u * c * z | 0; if (A >= 0 && B >= 0 && A < W && B < H && tinta[B * W + A]) lados++; }
        }
        if (ok && lados < 4) { n = q; salto = 0; } else salto++;
      }
      if (n > (mejor?.n || .35 * m)) mejor = { n, a, b, w: c * n, h: s * n };
    }
  }
  return mejor && mejor.n < tope ? mejor : null;
}

function llenar(bar, d, W, H, semillas, fuera) {
  const lab = new Int32Array(W * H), cola = Array.from({ length: 1025 }, () => []);
  const pon = (i, q, n) => { lab[i] = q; cola[Math.min(1024, n)].push(i); };
  for (const i of fuera) if (!lab[i] && d[i]) pon(i, -1, d[i]);
  semillas.forEach((i, k) => { if (i >= 0 && !lab[i]) pon(i, k + 1, d[i]); });
  for (let n = 1024; n > 0;) {
    const c = cola[n]; if (!c.length) { n--; continue; }
    const i = c.pop(), x = i % W;
    for (const j of [x ? i - 1 : -1, x < W - 1 ? i + 1 : -1, i - W, i + W]) if (j >= 0 && j < d.length && !lab[j] && d[j]) pon(j, lab[i], Math.min(n, d[j]));
  }
  return lab;
}

/** img: {data, width, height}; etiquetas: [{i, t, x, y}] en píxeles; cm: centímetros por píxel; tinta: todo lo dibujado, con letras. */
export function medir(img, etiquetas, cm, tinta) {
  const { data: px, width: W, height: H } = img, m = 100 / cm, N = W * H, m2 = (cm / 100) ** 2;
  const xs = etiquetas.map(e => e.x), ys = etiquetas.map(e => e.y), borde = Math.round(4 * m), lim = v => v.reduce((a, b) => [Math.min(a[0], b), Math.max(a[1], b)], [Infinity, -Infinity]);
  const [xa, xb] = lim(xs), [ya, yb] = lim(ys), x0 = Math.max(1, xa - borde | 0), x1 = Math.min(W - 2, xb + borde | 0), y0 = Math.max(1, ya - borde | 0), y1 = Math.min(H - 2, yb + borde | 0), fuera = [];
  for (let x = x0; x <= x1; x++) fuera.push(y0 * W + x, y1 * W + x);
  for (let y = y0; y <= y1; y++) fuera.push(y * W + x0, y * W + x1);
  const vacios = etiquetas.map(e => HUECO.test(e.t) ? equis(tinta, W, H, Math.round(e.x), Math.round(e.y), m) : null);
  let mejor;
  for (const tono of TONOS) {      // el tono más claro solo gana si cierra bastante más recintos: también trae muebles y achurados
    const bar = new Uint8Array(N);      // muro: trazo oscuro sin color. Las cotas y textos de color no parten recintos
    for (let i = 0, k = 0; i < N; i++, k += 4) { const a = Math.max(px[k], px[k + 1], px[k + 2]); if (a < tono && a - Math.min(px[k], px[k + 1], px[k + 2]) < 40) { bar[i] = 1; const x = i % W; if (x) bar[i - 1] = 1; if (x < W - 1) bar[i + 1] = 1; if (i >= W) bar[i - W] = 1; if (i < N - W) bar[i + W] = 1; } }
    for (const v of vacios) if (v) for (let y = Math.max(0, v.b - v.h | 0); y <= Math.min(H - 1, v.b + v.h); y++) for (let x = Math.max(0, v.a - v.w | 0); x <= Math.min(W - 1, v.a + v.w); x++) bar[y * W + x] = 1;
    const d = distancia(bar, W, H), r = Math.round(.3 * m), usado = new Set();
    const juntos = (a, b) => { const q = Math.hypot(a.x - b.x, a.y - b.y); if (q > 1.1 * m) return false; for (let t = 0; t <= 1; t += 1 / (q + 1)) if (bar[Math.round(a.y + (b.y - a.y) * t) * W + Math.round(a.x + (b.x - a.x) * t)]) return false; return true; };
    const jefe = etiquetas.map((e, k) => etiquetas.findIndex((o, j) => !vacios[j] && juntos(o, e)));      // «APTO 501» y «SALA/COMEDOR» juntos son un solo recinto

    const semillas = etiquetas.map((e, k) => { if (vacios[k] || (jefe[k] >= 0 && jefe[k] < k)) return -1; let n = 0, s = -1; for (let y = Math.max(0, e.y - r | 0); y <= Math.min(H - 1, e.y + r); y++) for (let x = Math.max(0, e.x - r | 0); x <= Math.min(W - 1, e.x + r); x++) { const i = y * W + x; if (d[i] > n) { n = d[i]; s = i; } } if (usado.has(s)) return -1; usado.add(s); return s; });
    const lab = llenar(bar, d, W, H, semillas, fuera), n = etiquetas.length;
    // islas: lo que queda encerrado por un solo recinto (muebles, letras) es de ese recinto; lo encerrado entre muros queda sin nombre
    const visto = new Uint8Array(N), pila = new Int32Array(N); let sueltos = 0;
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const i = y * W + x; if (lab[i] || visto[i]) continue;
      let c = 0, f = 0, q = 0, libre = 0; pila[f++] = i; visto[i] = 1;
      while (c < f) { const j = pila[c++], a = j % W; if (!bar[j]) libre++; for (const k of [a ? j - 1 : -1, a < W - 1 ? j + 1 : -1, j - W, j + W]) if (k >= 0 && k < N) { if (lab[k]) q = q === 0 || q === lab[k] ? lab[k] : -2; else if (!visto[k]) { visto[k] = 1; pila[f++] = k; } } }
      if (q > 0) for (let k = 0; k < f; k++) lab[pila[k]] = q; else if (q === -2) sueltos += libre;
    }
    const area = new Float64Array(n + 1), muro = new Float64Array(n + 1), abierto = new Float64Array(n + 1), calle = new Float64Array(n + 1);
    let grueso = 0; const g = Math.round(.3 * m);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const i = y * W + x, q = lab[i];
      if (q > 0) { area[q]++; for (const j of [i - 1, i + 1, i - W, i + W]) if (lab[j] !== q) { if (lab[j] === 0) muro[q]++; else { abierto[q]++; if (lab[j] < 0) calle[q]++; } } }
      else if (bar[i] && (lab[Math.max(0, i - g)] > 0 || lab[i + g] > 0 || lab[Math.max(0, i - g * W)] > 0 || lab[i + g * W] > 0)) grueso++;
    }
    const cierre = etiquetas.map((_, k) => muro[k + 1] / Math.max(1, muro[k + 1] + abierto[k + 1])), dentro = area.reduce((a, b) => a + b, 0), solos = etiquetas.filter((_, k) => vacios[k] || !(jefe[k] >= 0 && jefe[k] < k)).length, buenos = etiquetas.filter((_, k) => vacios[k] || (cierre[k] > .72 && area[k + 1] * m2 > .3 && calle[k + 1] < .04 * (muro[k + 1] + 1))).length;
    const hueco = vacios.reduce((a, v) => a + (v ? 4 * v.w * v.h : 0), 0), piso = dentro + grueso + sueltos, nota = buenos / solos * (dentro / Math.max(1, dentro + sueltos)) ** 2;
    if (!mejor || nota > mejor.nota * 1.08) mejor = { nota, tono, piso: piso * m2, vacio: hueco * m2, sueltos: sueltos * m2, muros: grueso * m2, lista: etiquetas.map((e, k) => ({ i: e.i, m2: Math.round((vacios[k] ? 4 * vacios[k].w * vacios[k].h : area[k + 1]) * m2 * 10) / 10, cierre: vacios[k] ? 1 : Math.round(cierre[k] * 100) / 100, calle: calle[k + 1] > .04 * (muro[k + 1] + 1), vacio: !!vacios[k], ...(!vacios[k] && jefe[k] >= 0 && jefe[k] < k && { con: etiquetas[jefe[k]].i }) })) };
  }
  return mejor;
}

/** Prepara una página: centro de cada nombre en píxeles y dibujo sin letras. «pinta» recibe los píxeles por punto y devuelve {x: contexto 2D, a: función de coordenadas}. */
export async function plano(sitio, pagina, cmPunto, lado, pinta) {
  const suyos = sitio.map((s, i) => ({ i, t: s[0], X: s[1], Y: s[2], h: s[3], p: s[4], g: s[5] })).filter(s => s.p === pagina), esp = suyos.filter(s => esRecinto(s.t));
  if (esp.length < 3) return null;
  const cm = Math.max(2, Math.sqrt(lado[0] * lado[1] / MAX_PX) * cmPunto), k = cmPunto / cm, { x, a } = await pinta(k), { width: W, height: H } = x.canvas;
  const caja = s => { const g = -s.g * Math.PI / 180, w = .55 * s.h * s.t.length * k, h = s.h * k, [u, v] = a(s.X, s.Y); return { u, v, g, w, h, cx: u + Math.cos(g) * w / 2 + Math.sin(g) * h * .35, cy: v + Math.sin(g) * w / 2 - Math.cos(g) * h * .35 }; };
  const todo = x.getImageData(0, 0, W, H).data, tinta = new Uint8Array(W * H);
  for (let i = 0; i < tinta.length; i++) tinta[i] = Math.min(todo[4 * i], todo[4 * i + 1], todo[4 * i + 2]) < 253 ? 1 : 0;
  x.fillStyle = "#fff";
  for (const s of suyos) if (!/^[\d.,\s]+$/.test(s.t) && s.h * k < 60) { const c = caja(s); x.save(); x.translate(c.u, c.v); x.rotate(c.g); x.fillRect(-1, -c.h, c.w, c.h * 1.25); x.restore(); }
  const r = medir(x.getImageData(0, 0, W, H), esp.map(s => { const c = caja(s); return { i: s.i, t: s.t, x: Math.min(W - 1, Math.max(0, c.cx)), y: Math.min(H - 1, Math.max(0, c.cy)) }; }), cm, tinta);
  return { pagina, cm, ...r };
}
