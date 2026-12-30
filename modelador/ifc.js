// Escribe un IFC2X3 a partir de elementos ya ubicados. Cada elemento: { clase, nombre, tipo, material, color, solidos: [{ p: anillos, z, h }] o malla: { v, f }, medidas, datos }.
const num = v => { const s = (Math.round(v * 1e6) / 1e6).toString(); return /[.e]/.test(s) ? s.replace("e", "E") : s + "."; };
const txt = s => s == null ? "$" : `'${[...String(s)].map(c => { const k = c.codePointAt(0); return c === "'" ? "''" : c === "\\" ? "\\\\" : k < 127 && k > 31 ? c : `\\X2\\${[...Array(c.length)].map((_, i) => c.charCodeAt(i).toString(16).toUpperCase().padStart(4, "0")).join("")}\\X0\\`; }).join("")}'`;
// Identificador estable: el mismo elemento del mismo plano conserva su GUID al volver a generar el modelo.
const B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$";
export function guid(clave) {
  let h = [1779033703, 3144134277, 1013904242, 2773480762];
  for (let i = 0; i < clave.length; i++) { const k = clave.charCodeAt(i); h = [h[1] ^ Math.imul(h[0] ^ k, 597399067), h[2] ^ Math.imul(h[1] ^ k, 2869860233), h[3] ^ Math.imul(h[2] ^ k, 951274213), h[0] ^ Math.imul(h[3] ^ k, 2716044179)]; }
  for (let i = 0; i < 4; i++) { let a = h[i] ^ h[(i + 1) % 4] >>> 7; a = Math.imul(a ^ a >>> 16, 2246822507); a = Math.imul(a ^ a >>> 13, 3266489909); h[i] = (a ^ a >>> 16) >>> 0; }
  let n = h.reduce((s, x) => s << 32n | BigInt(x >>> 0), 0n), s = "";
  for (let i = 0; i < 22; i++) { s = B64[Number(n & 63n)] + s; n >>= 6n; }
  return s;
}
const COLOR = { columna: [.45, .5, .56], viga: [.55, .72, .55], losa: [.8, .84, .88], macizo: [.86, .62, .7], dado: [.9, .72, .45], pila: [.62, .55, .48], campana: [.5, .42, .36], refuerzo: [.72, .3, .2], supuesto: [.93, .4, .35] };

export function escribirIfc({ proyecto = "Proyecto", archivo = "modelo.ifc", version = "", pisos, ejes = [], elementos, semilla = proyecto }) {
  const L = []; const w = s => (L.push(`#${L.length + 1}=${s};`), `#${L.length}`), G = k => `'${guid(semilla + "|" + k)}'`;
  const punto = new Map(), P = (...c) => { const k = c.map(num).join(","); return punto.get(k) || punto.set(k, w(`IFCCARTESIANPOINT((${k}))`)).get(k); };
  const X = w("IFCDIRECTION((1.,0.,0.))"), Z = w("IFCDIRECTION((0.,0.,1.))"), O = P(0, 0, 0), ejeO = w(`IFCAXIS2PLACEMENT3D(${O},${Z},${X})`);
  const org = w("IFCORGANIZATION($,'Plan Ingenieria',$,$,$)"), per = w("IFCPERSON($,$,'Modelador de planos',$,$,$,$,$)"), pyo = w(`IFCPERSONANDORGANIZATION(${per},${org},$)`), app = w(`IFCAPPLICATION(${org},${txt(version)},'MOD EST - Planos a IFC','MOD-EST')`), dueno = w(`IFCOWNERHISTORY(${pyo},${app},$,.ADDED.,$,$,$,${Math.floor(Date.now() / 1000)})`);
  const rad = w("IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.)"), un = w(`IFCUNITASSIGNMENT((${[w("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)"), w("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)"), w("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)"), w("IFCSIUNIT(*,.MASSUNIT.,.KILO.,.GRAM.)"), rad].join(",")}))`);
  const ctx = w(`IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,${ejeO},$)`);
  const proy = w(`IFCPROJECT(${G("proyecto")},${dueno},${txt(proyecto)},$,$,$,$,(${ctx}),${un})`);
  const lugar = (padre, x = 0, y = 0, z = 0) => w(`IFCLOCALPLACEMENT(${padre || "$"},${x || y || z ? w(`IFCAXIS2PLACEMENT3D(${P(x, y, z)},${Z},${X})`) : ejeO})`);
  const lS = lugar(), sitio = w(`IFCSITE(${G("sitio")},${dueno},'Sitio',$,$,${lS},$,$,.ELEMENT.,$,$,$,$,$)`), lE = lugar(lS), edif = w(`IFCBUILDING(${G("edificio")},${dueno},${txt(proyecto)},$,$,${lE},$,$,.ELEMENT.,$,$,$)`);
  const niveles = pisos.map(p => { const l = lugar(lE, 0, 0, p.cota); return { ...p, l, id: w(`IFCBUILDINGSTOREY(${G("piso " + p.nombre)},${dueno},${txt(p.nombre)},$,$,${l},$,$,.ELEMENT.,${num(p.cota)})`), hijos: [] }; });
  const agrega = (k, a, b) => w(`IFCRELAGGREGATES(${G(k)},${dueno},$,$,${a},(${b.join(",")}))`);
  agrega("r1", proy, [sitio]); agrega("r2", sitio, [edif]); agrega("r3", edif, niveles.map(n => n.id));

  const estilos = new Map(), estilo = c => estilos.get(c) || estilos.set(c, w(`IFCPRESENTATIONSTYLEASSIGNMENT((${w(`IFCSURFACESTYLE(${txt(c)},.BOTH.,(${w(`IFCSURFACESTYLERENDERING(${w(`IFCCOLOURRGB($,${COLOR[c].map(num).join(",")})`)},0.,$,$,$,$,$,$,.NOTDEFINED.)`)}))`)}))`)).get(c);
  const lazo = (r, z) => w(`IFCPOLYLINE((${[...r, r[0]].map(q => z === undefined ? P(...q) : P(...q, z)).join(",")}))`);
  const usos = new Map(), tipos = new Map();
  elementos.forEach((e, i) => {
    const n = niveles.find(n => n.nombre === e.piso), clave = `${e.piso}|${e.clase}|${e.nombre}|${e.marca ?? i}`, items = [];
    for (const s of e.solidos || []) {
      const [ext, ...hue] = s.p, cur = lazo(ext), perfil = w(hue.length ? `IFCARBITRARYPROFILEDEFWITHVOIDS(.AREA.,$,${cur},(${hue.map(h => lazo(h)).join(",")}))` : `IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,$,${cur})`);
      items.push(w(`IFCEXTRUDEDAREASOLID(${perfil},${w(`IFCAXIS2PLACEMENT3D(${P(0, 0, s.z - n.cota)},${Z},${X})`)},${Z},${num(s.h)})`));
    }
    if (e.malla) {
      const v = e.malla.v.map(([x, y, z]) => P(x, y, z - n.cota));
      items.push(w(`IFCFACETEDBREP(${w(`IFCCLOSEDSHELL((${e.malla.f.map(f => w(`IFCFACE((${w(`IFCFACEOUTERBOUND(${w(`IFCPOLYLOOP((${f.map(k => v[k]).join(",")}))`)},.T.)`)}))`)).join(",")}))`)})`));
    }
    for (const b of e.barras || []) items.push(w(`IFCSWEPTDISKSOLID(${w(`IFCPOLYLINE((${b.map(([x, y, z]) => P(x, y, z - n.cota)).join(",")}))`)},${num(e.diametro / 2)},$,0.,${num(b.length - 1)})`));
    const st = estilo(e.color); for (const it of items) w(`IFCSTYLEDITEM(${it},(${st}),$)`);
    const forma = w(`IFCPRODUCTDEFINITIONSHAPE($,$,(${w(`IFCSHAPEREPRESENTATION(${ctx},'Body',${e.malla ? "'Brep'" : e.barras ? "'AdvancedSweptSolid'" : "'SweptSolid'"},(${items.join(",")}))`)}))`), l = lugar(n.l), g = G(clave), base = `${g},${dueno},${txt(e.nombre)},${txt(e.descripcion)},${txt(e.tipo)},${l},${forma},${txt(e.marca ?? "")}`;
    const id = w({ IFCCOLUMN: `IFCCOLUMN(${base})`, IFCBEAM: `IFCBEAM(${base})`, IFCSLAB: `IFCSLAB(${base},${e.losa === "BASESLAB" ? ".BASESLAB." : ".FLOOR."})`, IFCFOOTING: `IFCFOOTING(${base},${e.zapata || ".PILE_CAP."})`, IFCPILE: `IFCPILE(${base},.SUPPORT.,.CAST_IN_PLACE.)`,
      IFCREINFORCINGBAR: `IFCREINFORCINGBAR(${base},${txt(e.grado)},${num(e.diametro || 0)},${num(Math.PI * (e.diametro || 0) ** 2 / 4)},${num(e.largo || 0)},${e.uso || ".MAIN."},.TEXTURED.)` }[e.clase]);
    n.hijos.push(id);
    if (e.material) usos.set(e.material, [...usos.get(e.material) || [], id]);
    const datos = Object.entries(e.datos || {}).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => w(`IFCPROPERTYSINGLEVALUE(${txt(k)},$,${typeof v === "number" ? `IFCREAL(${num(v)})` : typeof v === "boolean" ? `IFCBOOLEAN(.${v ? "T" : "F"}.)` : `IFCTEXT(${txt(v)})`},$)`));
    const def = (d, k) => w(`IFCRELDEFINESBYPROPERTIES(${G(clave + k)},${dueno},$,$,(${id}),${d})`);
    if (datos.length) def(w(`IFCPROPERTYSET(${G(clave + "p")},${dueno},'Plano a IFC',$,(${datos.join(",")}))`), "rp");
    const comun = { IFCCOLUMN: "Pset_ColumnCommon", IFCBEAM: "Pset_BeamCommon", IFCSLAB: "Pset_SlabCommon", IFCPILE: "Pset_PileCommon", IFCFOOTING: "Pset_FootingCommon" }[e.clase];
    if (comun) def(w(`IFCPROPERTYSET(${G(clave + "c")},${dueno},'${comun}',$,(${w(`IFCPROPERTYSINGLEVALUE('Reference',$,IFCIDENTIFIER(${txt(e.tipo)}),$)`)}${/PILE|FOOT/.test(e.clase) ? "" : "," + w("IFCPROPERTYSINGLEVALUE('LoadBearing',$,IFCBOOLEAN(.T.),$)")}))`), "rc");
    const q = Object.entries(e.medidas || {}).filter(([, v]) => v > 0).map(([k, v]) => { const T = /Volume/.test(k) ? "VOLUME" : /Area/.test(k) ? "AREA" : /Weight/.test(k) ? "WEIGHT" : "LENGTH"; return w(`IFCQUANTITY${T}('${k}',$,$,${num(v)})`); });
    if (q.length) def(w(`IFCELEMENTQUANTITY(${G(clave + "q")},${dueno},'BaseQuantities',$,$,(${q.join(",")}))`), "rq");
  });
  for (const [m, ids] of usos) w(`IFCRELASSOCIATESMATERIAL(${G("mat " + m)},${dueno},$,$,(${ids.join(",")}),${w(`IFCMATERIAL(${txt(m)})`)})`);
  for (const n of niveles) {
    const v = ejes.filter(e => e.v), h = ejes.filter(e => !e.v);
    if (v.length && h.length) {
      const y0 = Math.min(...h.map(e => e.c)) - 2, y1 = Math.max(...h.map(e => e.c)) + 2, x0 = Math.min(...v.map(e => e.c)) - 2, x1 = Math.max(...v.map(e => e.c)) + 2, cur = [];
      const eje = e => { const c = w(`IFCPOLYLINE((${e.v ? `${P(e.c, y0)},${P(e.c, y1)}` : `${P(x0, e.c)},${P(x1, e.c)}`}))`); cur.push(c); return w(`IFCGRIDAXIS(${txt(e.nombre)},${c},.T.)`); };
      const U = v.map(eje), V = h.map(eje), f = w(`IFCPRODUCTDEFINITIONSHAPE($,$,(${w(`IFCSHAPEREPRESENTATION(${ctx},'FootPrint','GeometricCurveSet',(${w(`IFCGEOMETRICCURVESET((${cur.join(",")}))`)}))`)}))`);
      n.hijos.push(w(`IFCGRID(${G("ejes " + n.nombre)},${dueno},'Ejes',$,$,${lugar(n.l)},${f},(${U.join(",")}),(${V.join(",")}),$)`));
    }
    if (n.hijos.length) w(`IFCRELCONTAINEDINSPATIALSTRUCTURE(${G("cont " + n.nombre)},${dueno},$,$,(${n.hijos.join(",")}),${n.id})`);
  }
  return `ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [CoordinationView_V2.0]'),'2;1');\nFILE_NAME(${txt(archivo)},'${new Date().toISOString().slice(0, 19)}',(''),('Plan Ingenieria'),'MOD EST ${version}','MOD EST - Planos a IFC','');\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\nDATA;\n${L.join("\n")}\nENDSEC;\nEND-ISO-10303-21;\n`;
}
