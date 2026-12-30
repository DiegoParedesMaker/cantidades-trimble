// Lee un archivo por mensaje, fuera de la pantalla. PDF, DWG y Office con el lector de Entregables; el IFC con uno propio, piso por piso.
const lector = import("../entregables/contenido.js" + self.location.search), medidor = import("./areas.js" + self.location.search);

const unicode = s => s.replace(/\\X2\\([0-9A-F]+)\\X0\\/g, (_, h) => h.match(/.{4}/g).map(x => String.fromCharCode(parseInt(x, 16))).join("")).replace(/\\X\\([0-9A-F]{2})/g, (_, h) => String.fromCharCode(parseInt(h, 16))).replace(/''/g, "'");
const refs = t => (t.match(/#\d+/g) || []);
// Separa los atributos de una línea IFC sin partir los textos ni las listas.
function partes(t) {
  const v = []; let nivel = 0, texto = false, ini = 0;
  for (let i = 0; i < t.length; i++) {
    const c = t[i];
    if (c === "'") texto = !texto;
    else if (!texto) { if (c === "(") nivel++; else if (c === ")") nivel--; else if (c === "," && !nivel) { v.push(t.slice(ini, i)); ini = i + 1; } }
  }
  v.push(t.slice(ini));
  return v;
}
const cadena = t => t?.startsWith("'") ? unicode(t.slice(1, -1)).replace(/\s+/g, " ").trim() : "";

// Qué hay en cada piso del modelo: elementos por nombre de tipo, y espacios con su área si vienen modelados.
function ifc(bytes) {
  const pisos = new Map(), nombres = new Map(), dentro = [], espacios = new Map(), grupos = [], areas = new Map(), juegos = new Map(), define = [], dec = new TextDecoder("latin1");
  let resto = "", total = 0;
  const linea = l => {
    const m = /^(#\d+) ?= ?(IFC[A-Z0-9]+) ?\((.*)\);\s*$/.exec(l);
    if (!m) return;
    const [, id, t, a] = m;
    if (t === "IFCBUILDINGSTOREY") { const p = partes(a); pisos.set(id, { nombre: cadena(p[2]), nivel: parseFloat(p[9]) || 0 }); }
    else if (t === "IFCSPACE") { const p = partes(a); espacios.set(id, { numero: cadena(p[2]), nombre: cadena(p[7]) || cadena(p[2]) }); }
    else if (t === "IFCRELCONTAINEDINSPATIALSTRUCTURE") { const p = partes(a); dentro.push([refs(p[4]), p[5]]); }
    else if (t === "IFCRELAGGREGATES") { const p = partes(a); grupos.push([p[4], p[5]]); }
    else if (t === "IFCQUANTITYAREA") { const p = partes(a); areas.set(id, [cadena(p[0]), parseFloat(p[3])]); }
    else if (t === "IFCELEMENTQUANTITY") juegos.set(id, refs(partes(a)[5] || ""));
    else if (t === "IFCRELDEFINESBYPROPERTIES") { const p = partes(a); define.push([p[4], p[5]]); }
    else if (/^IFC(REL|PROPERTY|QUANTITY)|(TYPE|STYLE)$/.test(t)) return;
    else if (/^'[^']{22}'/.test(a)) { const n = /^'[^']{22}',[^,]*,'((?:[^']|'')*)'/.exec(a)?.[1]; if (n) { total++; nombres.set(id, unicode(n).replace(/:\d+$/, "").slice(0, 120)); } }
  };
  for (let i = 0; i < bytes.length; i += 4e6) {                     // por partes, para no llenar la memoria
    const v = (resto + dec.decode(bytes.subarray(i, i + 4e6))).split("\n");
    resto = v.pop(); v.forEach(linea);
  }
  linea(resto);
  if (!total) throw new Error("no trae elementos IFC que se puedan leer");
  const cuenta = new Map([...pisos.keys()].map(k => [k, {}]));
  for (const [ids, p] of dentro) { const c = cuenta.get(p); if (c) for (const i of ids) { const n = nombres.get(i); if (n) c[n] = (c[n] || 0) + 1; } }
  const suyo = new Map(), valor = new Map();
  for (const [padre, hijos] of grupos) if (pisos.has(padre)) refs(hijos).forEach(h => suyo.set(h, padre));
  if (espacios.size) for (const [objs, juego] of define) if (juegos.has(juego)) for (const o of refs(objs)) if (espacios.has(o)) {
    const v = juegos.get(juego).map(q => areas.get(q)).filter(Boolean), neta = v.find(q => /net.*floor|^area$|^[áa]rea/i.test(q[0])) || v.find(q => /floor/i.test(q[0]));
    if (neta) valor.set(o, neta[1]);
  }
  const lista = [...pisos].sort((a, b) => a[1].nivel - b[1].nivel).map(([id, p]) => ({ ...p, elementos: Object.fromEntries(Object.entries(cuenta.get(id)).sort((a, b) => b[1] - a[1]).slice(0, 400)), espacios: [...espacios].filter(([e]) => suyo.get(e) === id).map(([e, s]) => [s.numero, s.nombre, valor.get(e) ?? null]) }));
  return { clase: "ifc", elementos: total, niveles: lista, textos: [], total };
}

// Mide los recintos rotulados de una planta en PDF. Si algo falla, la lectura sigue sin áreas y lo dice.
async function areas(l, bytes) {
  const { escala, esRecinto, plano } = await medidor;
  if (!l.grande || !l.sitio || l.sitio.filter(s => esRecinto(s[0])).length < 3) return;
  const e = escala(l.sitio);
  if (!e) { l.sinAreas = "el plano no dice la escala"; return; }
  l.escala = e; l.areas = [];
  await (await lector).dibujos(bytes, async (doc, lienzo) => {
    for (let p = 1; p <= Math.min(doc.numPages, 4); p++) {
      const pag = await doc.getPage(p), uno = pag.getViewport({ scale: 1 });
      const r = await plano(l.sitio, p, 2.54 / 72 * e, [uno.width, uno.height], async k => {
        const v = pag.getViewport({ scale: k }), [, x] = lienzo(v.width, v.height);
        await pag.render({ canvas: null, canvasContext: x, viewport: v }).promise;
        return { x, a: (X, Y) => v.convertToViewportPoint(X, -Y) };
      });
      if (r) l.areas.push(r);
      pag.cleanup();
    }
  });
}

onmessage = async ({ data: { turno, nombre, bytes } }) => {
  if (!turno) return;
  let lectura;
  try {
    if (/\.ifc$/i.test(nombre)) lectura = ifc(bytes);
    else {
      const copia = /\.pdf$/i.test(nombre) ? bytes.slice() : null;      // pdf.js se queda con los datos que recibe
      lectura = await (await lector).contenido(nombre, bytes, true);
      if (copia) try { await areas(lectura, copia); } catch (e) { lectura.sinAreas = String(e?.message || e).slice(0, 160); }
    }
  } catch (e) { lectura = { error: String(e?.message || e || "no se pudo abrir").slice(0, 200) }; }
  postMessage({ turno, lectura });
};
