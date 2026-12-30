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
  const pisos = new Map(), nombres = new Map(), dentro = [], espacios = new Map(), grupos = [], areas = new Map(), juegos = new Map(), define = [], tramos = new Map(), sitios = new Map(), dec = new TextDecoder("latin1");
  let resto = "", total = 0, metro = 1;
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
    else if (t === "IFCLOCALPLACEMENT") { sitios.set(id, refs(a)); return; }
    else if (t === "IFCSIUNIT") { if (a.includes(".LENGTHUNIT.")) metro = a.includes(".MILLI.") ? .001 : a.includes(".CENTI.") ? .01 : 1; return; }
    else if (/^IFC(REL|PROPERTY|QUANTITY)|(TYPE|STYLE)$/.test(t)) return;
    else if (/^'[^']{22}'/.test(a)) { const n = /^'[^']{22}',[^,]*,'((?:[^']|'')*)'/.exec(a)?.[1]; if (n) { total++; if (t === "IFCSTAIRFLIGHT") tramos.set(id, partes(a)); nombres.set(id, unicode(n).replace(/:\d+$/, "").slice(0, 120)); } }
  };
  const recorre = f => {                                            // por partes, para no llenar la memoria
    resto = "";
    for (let i = 0; i < bytes.length; i += 4e6) { const v = (resto + dec.decode(bytes.subarray(i, i + 4e6))).split("\n"); resto = v.pop(); v.forEach(f); }
    f(resto);
  };
  recorre(linea);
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
  const escaleras = tramos.size ? gradas(tramos, sitios, metro, recorre) : [], padre = new Map(), en = new Map();
  for (const [p, h] of grupos) refs(h).forEach(i => padre.set(i, p));
  for (const [ids, p] of dentro) ids.forEach(i => en.set(i, p));
  for (const e of escaleras) e.piso = pisos.get(en.get(e.id) || en.get(padre.get(e.id)))?.nombre || "";
  return { clase: "ifc", elementos: total, niveles: lista, metro, escaleras: escaleras.map(({ id, ...e }) => e), textos: [], total };
}

// Peldaños y posición de cada tramo de escalera. Revit exporta huella y contrahuella en pies aunque el modelo esté en metros.
function gradas(tramos, sitios, metro, recorre) {
  const cadena = id => { const v = []; for (let p = id; sitios.has(p) && v.length < 20;) { const r = sitios.get(p); v.unshift(r.at(-1)); p = r.length > 1 ? r[0] : ""; } return v; };
  const ejes = new Map([...tramos.values()].flatMap(p => cadena(p[5])).map(i => [i, null])), datos = new Map();
  const busca = (faltan, pon) => recorre(l => { const i = l.indexOf("="); if (i > 0 && l[0] === "#") { const id = l.slice(0, i).trim(); if (faltan.has(id)) pon(id, l.slice(i + 1)); } });
  busca(ejes, (id, l) => ejes.set(id, partes(l.slice(l.indexOf("(") + 1, l.lastIndexOf(")")))));
  for (const v of ejes.values()) for (const i of refs((v || []).join())) datos.set(i, null);
  busca(datos, (id, l) => datos.set(id, (/\(\(([^)]*)\)/.exec(l)?.[1] || "").split(",").map(Number)));
  const sitio = id => cadena(id).reduce(([x, y, g], e) => {             // giros solo en planta
    const v = ejes.get(e); if (!v) return [x, y, g];
    const o = datos.get(refs(v[0] || "")[0]) || [0, 0], d = datos.get(refs(v[2] || "")[0]);
    return [x + Math.cos(g) * o[0] - Math.sin(g) * o[1], y + Math.sin(g) * o[0] + Math.cos(g) * o[1], g + (d ? Math.atan2(d[1], d[0]) : 0)];
  }, [0, 0, 0]);
  return [...tramos].map(([id, p]) => {
    const [n, , c, h] = p.slice(8).map(parseFloat), u = [1, .3048, .001, .01].find(k => h * k >= .2 && h * k <= .5 && c * k >= .08 && c * k <= .25), [x, y] = sitio(p[5]);
    return { id, n: n || 0, contra: u ? c * u : null, huella: u ? h * u : null, x: Number.isFinite(x) ? x * metro : null, y: Number.isFinite(y) ? y * metro : null };
  });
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
