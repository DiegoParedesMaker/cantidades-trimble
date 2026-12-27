"use strict";
// Clasificación, medidas y alertas de arquitectura. Usa las funciones de lectura de ../calculo.js y ../geometria.js.
// Medidas de cada grupo: L longitud, A área, V volumen, T espesor, D ancho y alto.
const AK = {
  muro:           { group: "1. Muros y recubrimientos", name: "Muros y mampostería", measures: "LAVT", unit: "m²" },
  recubrimiento:  { group: "1. Muros y recubrimientos", name: "Recubrimientos de muro", measures: "LAVT", unit: "m²" },
  guardaescoba:   { group: "1. Muros y recubrimientos", name: "Zócalos y guardaescobas", measures: "LA", unit: "m" },
  impermeabilizacion: { group: "1. Muros y recubrimientos", name: "Impermeabilización vertical", measures: "LA", unit: "m²" },
  piso:           { group: "2. Pisos, cielos y cubiertas", name: "Pisos", measures: "AVT", unit: "m²" },
  cielo:          { group: "2. Pisos, cielos y cubiertas", name: "Cielos", measures: "AT", unit: "m²" },
  cubierta:       { group: "2. Pisos, cielos y cubiertas", name: "Cubiertas", measures: "AVT", unit: "m²" },
  ventana:        { group: "3. Ventanería y puertas", name: "Ventanas", measures: "AD", unit: "und" },
  fachada:        { group: "3. Ventanería y puertas", name: "Paneles de fachada y divisiones", measures: "AD", unit: "m²" },
  perfil:         { group: "3. Ventanería y puertas", name: "Perfiles de fachada", measures: "L", unit: "m" },
  puerta:         { group: "3. Ventanería y puertas", name: "Puertas", measures: "AD", unit: "und" },
  baranda:        { group: "4. Barandas y pasamanos", name: "Barandas y pasamanos", measures: "L", unit: "m" },
  cerramiento:    { group: "4. Barandas y pasamanos", name: "Cerramientos y mallas", measures: "L", unit: "m" },
  remate:         { group: "5. Remates, drenajes y demarcación", name: "Lagrimales, dilataciones y remates", measures: "L", unit: "m" },
  drenaje:        { group: "5. Remates, drenajes y demarcación", name: "Cárcamos y canaletas", measures: "L", unit: "m" },
  demarcacion:    { group: "5. Remates, drenajes y demarcación", name: "Demarcación de piso", measures: "L", unit: "m" },
  meson:          { group: "6. Mobiliario y aparatos", name: "Mesones", measures: "LA", unit: "m" },
  mobiliario:     { group: "6. Mobiliario y aparatos", name: "Mobiliario", measures: "", unit: "und" },
  aparato:        { group: "6. Mobiliario y aparatos", name: "Aparatos y equipos", measures: "", unit: "und" },
  espejo:         { group: "6. Mobiliario y aparatos", name: "Espejos", measures: "AD", unit: "m²" },
  accesorio:      { group: "6. Mobiliario y aparatos", name: "Accesorios", measures: "", unit: "und" },
  estructura:     { group: "7. Fuera de arquitectura", name: "Estructura y escaleras dentro del modelo", measures: "V", unit: "m³", out: true },
  otro:           { group: "8. Por clasificar", name: "Por clasificar", measures: "V", unit: "und", out: true }
};
const LIMITS = { thin: 0.08, thick: 0.30 };   // m. Menos de «thin» es recubrimiento; más de «thick» se avisa.

const APPLIANCE = /SANITARIO|INODORO|TOILET|\bWC\b|LAVAMANOS|LAVABO|LAVAPLATOS|FREGADERO|\bSINK\b|DUCHA|SHOWER|GRIFER|ORINAL|URINAL|LAVADERO|LAVADORA|SECADORA|WASHER|ESTUFA|PLACA (DE )?COCINA|COOKTOP|\bHORNO|\bOVEN|NEVERA|REFRIGER|NEVECON|CALENTADOR|CAMPANA EXTRACTORA|MICROONDAS|\bTINA\b|\bTUB\b|BATHTUB|BANERA|JACUZZI|ASCENSOR|ELEVATOR|LAMPARA|LUMINARIA|\bSHUT\b|CUBIERTA A GAS/;
const FURNITURE = /MUEBLE|MOBILIARIO|CLOSET|ARMARIO|\bCAMA\b|\bBED\b|\bSOFA|\bSILLA|\bMESA\b|ESCRITORIO|GABINETE|CABINET|ENTREPANO|MESON|COUNTERTOP|VANITY|COCINA|BIBLIOTECA|NOCHERO|COMEDOR|TOCADOR|\bCHAIR|\bTABLE\b|\bLOUNGE|ASOLEADORA|CAMILLA|MACETA|MATERA/;
const FINISHED = /PORCELAN|CERAMIC|MADERA|LAMINAD|\bSPC\b|VINIL|ALFOMBRA|GRANITO|MARMOL|PIEDRA|TABLETA|TABLON|GRES|ACABAD|ENCHAPE|\bDECK\b|AFINAD|MORTERO|ALISTAD|IMPERMEAB|ADOQUIN|GRAMA|CESPED|PINTURA|EPOX|BALDOSA|TERRAZO|MICROCEMENTO/;
const SKIRTING = /GUARDAESCOBA|ZOCALO|SKIRT|BASEBOARD|RODAPIE|MEDIACANA/, TRIM = /CORNISA|MOLDURA|\bREMATE|LAGRIMAL|GOTERO|CORTAGOTERA|DILATACION|\bJUNTA|PIRLAN|ALFAJIA|FLANCHE|\bBOCEL|ALBARDILLA/;
const RAIL = /BARAND|PASAMANO|RAILING|HANDRAIL|GUARDRAIL/;
const CEILING = /CIELO|CEILING|FALSO TECHO|PLAFON/;
const COUNTER = /\bMESON|ENCIMERA|COUNTERTOP/, BUILTIN = /ESCRITORIO|\bBANCA|MUEBLE|ENTREPANO|REPISA|CABECERA/;
// Lo que se modela con la herramienta de barandas sin serlo: se busca primero en el nombre y luego en el material.
const LINEAR = [["meson", COUNTER], ["guardaescoba", SKIRTING], ["impermeabilizacion", /\bIMP\b|IMPERMEAB/], ["drenaje", /CARCAMO|CANALETA|SUMIDERO|\bGUTTER|BAJANTE/], ["demarcacion", /DEMARCA|LINEA (DE )?(MARCA|DIVISI)|SENALIZACION/], ["remate", TRIM], ["aparato", /\bSHUT\b/], ["cerramiento", /CERRAMIENTO|\bCER\b|\bCERCA\b|\bMALLA/]];
const ACCESSORY = /LOCERO|TOPELLANTA|TOPE LLANTA|TOALLERO|PAPELERA|JABONERA|PORTARROLLO|PERCHERO|\bGANCHO/;
const COVER = /ENCHAPE|IMPERMEAB|\bFAJA|SALPICADERO|PANETE|REVOQUE|ESTUCO|RECUBR|REVEST|PINTURA|GRAFIADO|GRANIPLAST|PORCELAN|CERAMIC/;

function classifyArq(cls, name, thickness, { parent, limits = LIMITS, materials = "" } = {}) {
  const c = plain(cls), n = words(name), made = words(materials), has = re => re.test(n);
  if (/^IFC(REINFORC|TENDON|STAIR|RAMP|FOOTING|PILE|BEAM|COLUMN)/.test(c)) return has(RAIL) ? "baranda" : "estructura";
  if (c.startsWith("IFCDOOR")) return "puerta";
  if (c.startsWith("IFCWINDOW")) return "ventana";
  if (/^IFC(CURTAINWALL|PLATE)/.test(c)) return "fachada";
  if (c.startsWith("IFCMEMBER")) return parent || has(/MONTANTE|MULLION|PERFIL|TRAVESANO/) ? "perfil" : has(RAIL) ? "baranda" : "estructura";
  if (c.startsWith("IFCRAILING")) return (LINEAR.find(([, re]) => has(re)) || (has(RAIL) && !/^(RAILING|BARANDILLA)\b/.test(n) ? undefined : LINEAR.slice(1, 6).find(([, re]) => re.test(made))))?.[0] || "baranda";
  if (/^(ESPEJO|MIRROR)/.test(n) && !c.startsWith("IFCWALL")) return "espejo";
  if (has(ACCESSORY)) return "accesorio";
  if (/^IFC(COVERING|BUILDINGELEMENTPROXY)/.test(c) && has(TRIM)) return "remate";
  if (/^IFC(FLOW|BUILDINGELEMENTPROXY|DISTRIBUTION)/.test(c) && has(/CARCAMO|CANALETA|\bGUTTER/)) return "drenaje";
  // Un cielo raso modelado como cubierta o losa se reconoce por su material.
  if (/^IFC(SLAB|ROOF|COVERING)/.test(c) && CEILING.test(`${n} ${made}`) && !/TEJA|CUBIERTA|IMPERMEAB|TIERRA/.test(`${n} ${made}`)) return "cielo";
  // Mesones, bancas y escritorios suelen modelarse como suelo.
  if (/^IFC(FURNI|SYSTEMFURNI|SLAB|BUILDINGELEMENTPROXY)/.test(c) && has(COUNTER) && !has(/MUEBLE/)) return "meson";
  if (c.startsWith("IFCSLAB") && has(BUILTIN)) return "mobiliario";
  if (/^IFC(FURNI|SYSTEMFURNI)/.test(c)) return has(APPLIANCE) && !/^MUEBLE/.test(n) ? "aparato" : "mobiliario";
  if (/^IFC(SANITARY|FLOWTERMINAL|WASTETERMINAL|ELECTRICAPPLIANCE|LIGHTFIXTURE|TRANSPORT|FLOWSTORAGE|TANK|FLOWCONTROLLER|ENERGYCONVERSION|OUTLET|AIRTERMINAL)/.test(c)) return "aparato";
  if (has(SKIRTING)) return "guardaescoba";
  if (has(TRIM)) return "remate";
  if (c.startsWith("IFCCOVERING")) return has(CEILING) ? "cielo" : has(/PISO|FLOOR|SUELO/) ? "piso" : has(/CUBIERTA|ROOF/) ? "cubierta" : "recubrimiento";
  if (c.startsWith("IFCROOF")) return "cubierta";
  if (c.startsWith("IFCSLAB")) {
    if (has(CEILING)) return "cielo";
    if (has(/CUBIERTA|\bROOF|\bTEJA|TECHO/)) return "cubierta";
    if (has(FINISHED)) return "piso";
    return has(/\bLOSAS?\b|\bPLACA\b|LANDING|DESCANSO|CONCRETO ESCALERA|CONTRAPISO|ENTREPISO|BASESLAB/) ? "estructura" : "piso";
  }
  if (c.startsWith("IFCWALL")) return thickness ? thickness < limits.thin - 0.0005 ? "recubrimiento" : "muro" : has(COVER) ? "recubrimiento" : "muro";
  if (has(RAIL)) return "baranda";
  if (has(/\bPUERTA|\bDOOR/)) return "puerta";
  if (has(/VENTANA|WINDOW/)) return "ventana";
  if (has(APPLIANCE) && !/^MUEBLE/.test(n)) return "aparato";
  if (has(FURNITURE)) return "mobiliario";
  if (has(CEILING)) return "cielo";
  if (has(COVER)) return "recubrimiento";
  if (has(/\bPISO\b(?! \d)|\bSUELO/)) return "piso";
  return "otro";
}

// Espesor escrito en el nombre: «e=0.12», «Muro 12 cm», «Ladrillo_0.15m». No toma formatos como 60x60 cm.
function namedThickness(name) {
  const s = plain(name).replace(/,/g, "."), N = "(\\d+(?:\\.\\d+)?)";
  const m = s.match(new RegExp(`(?:^|[^A-Z])(?:E|ESP|ESPESOR)[\\s=_:.]*${N}\\s*(CM|MM|M)?(?![A-Z0-9])`)) || s.match(new RegExp(`(?:^|[^\\d.X])(?<!X\\s*)${N}\\s*(CM|MM|M)(?![A-Z0-9²]|\\s*X)`));
  if (!m) return undefined;
  const v = Number(m[1]), t = m[2] === "MM" ? v / 1000 : m[2] === "CM" ? v / 100 : m[2] === "M" || v < 1 ? v : v <= 60 ? v / 100 : v / 1000;
  return t >= 0.001 && t <= 1 ? t : undefined;
}

Object.assign(NAMES, {
  thick: ["THICKNESS", "ESPESOR", "GROSOR", "WIDTH", "ANCHURA", "GROSORPREDETERMINADO", "DEFAULTTHICKNESS"],
  wide: ["OVERALLWIDTH", "ANCHO", "ANCHURA", "WIDTH"], tall: ["OVERALLHEIGHT", "ALTO", "ALTURA", "HEIGHT"],
  // La baranda trae su altura; no se puede tomar como longitud.
  run: ["LONGITUDDECORTE", "CUTLENGTH", "LENGTH", "LONGITUD", "LARGO"],
  place: ["UBICACIONESPACIO", "UBICACIONESPACIOS", "UBICACION", "ESPACIO", "ROOM", "HABITACION", "AMBIENTE", "LOCATION"],
  unitOf: ["APARTAMENTO", "APTO", "NUMERODEAPARTAMENTO", "UNIDAD", "VIVIENDA"], unitType: ["TIPODEAPARTAMENTO", "TIPOAPARTAMENTO", "TIPODEAPTO", "TIPOAPTO", "TIPODEUNIDAD", "TIPODEVIVIENDA"],
  code: ["CODIGOPPTO", "CODIGOPRESUPUESTO", "CODIGODEMONTAJE", "ASSEMBLYCODE", "NOTACLAVE", "KEYNOTE"]
});
Object.assign(MEASURE, { thick: 0, wide: 0, tall: 0, run: 0 });
const known = (properties, what) => { const p = find(properties, what); return p?.known && p.value > 0 ? p.value : undefined; };
const said = (properties, what) => { const v = find(properties, what, { text: true })?.value; return v && !/^(<.*>|NINGUN[OA]?|NONE|N\/?A|-+|0)$/.test(plain(v).trim()) ? v : undefined; };

const NO_THICKNESS = "Sin espesor";
const cm = t => `${String(Math.round(t * 1000) / 10).replace(".", ",")} cm`;
const cleanName = s => String(s).replace(/[*?~<>=]/g, " ").replace(/\s+/g, " ").trim().slice(0, 120);
const blank = s => !s || /^<.*>$|POR CATEGORIA|BY CATEGORY|^DEFAULT|SIN ASIGNAR|UNASSIGNED/.test(plain(s));

// Largo de un recorrido (barandas, guardaescobas). Toma puntos separados 25 cm, empezando por los extremos, y los une con el árbol más corto.
function pathLength(points) {
  if (!(points?.length > 1)) return undefined;
  const zs = points.map(p => p[2]), top = zs.reduce((a, b) => Math.max(a, b)), start = points.reduce((m, p) => p[0] + p[1] * 1e-3 < m[0] + m[1] * 1e-3 ? p : m), away = points.map(p => Math.hypot(p[0] - start[0], p[1] - start[1])), picks = [];
  for (let i = away.indexOf(away.reduce((a, b) => Math.max(a, b))); away[i] > 0.25 || !picks.length;) {
    const q = points[i]; picks.push(q);
    if (picks.length === 1) away.fill(Infinity);
    let next = 0;
    points.forEach((p, k) => { away[k] = Math.min(away[k], Math.hypot(p[0] - q[0], p[1] - q[1])); if (away[k] > away[next]) next = k; });
    i = next;
  }
  // La altura del pasamanos junto a cada punto. Si casi no cambia, la baranda es horizontal.
  const list = picks.map(q => [q[0], q[1], points.reduce((z, p) => Math.abs(p[0] - q[0]) < 0.12 && Math.abs(p[1] - q[1]) < 0.12 ? Math.max(z, p[2]) : z, -Infinity)]), flat = top - Math.min(...list.map(p => p[2])) < 0.35;
  const best = list.map(() => Infinity), used = list.map(() => false); best[0] = 0;
  let total = 0;
  for (let n = 0; n < list.length; n++) {
    let i = -1; for (let k = 0; k < list.length; k++) if (!used[k] && (i < 0 || best[k] < best[i])) i = k;
    used[i] = true; total += best[i];
    for (let k = 0; k < list.length; k++) if (!used[k]) best[k] = Math.min(best[k], Math.hypot(list[k][0] - list[i][0], list[k][1] - list[i][1], flat ? 0 : list[k][2] - list[i][2]));
  }
  return total;
}

// Alto escrito en el nombre: «H=10CM», «h=0.90», «(1.10 m)».
function namedHeight(name) {
  const m = plain(name).replace(/,/g, ".").match(/H\s*=\s*(\d+(?:\.\d+)?)|\((\d\.\d+)\s*M\)/), v = m && Number(m[1] || m[2]);
  return v > 0 ? v > 3 ? v / 100 : v : undefined;
}
// Longitud de una pieza larga y angosta. El recorrido salta los tramos cortados en puertas y zigzaguea en las piezas anchas; el área y el perímetro de su cara superior, no.
function stripLength(mesh, plan) {
  if (!plan && mesh) { const s = lightShape(false); for (let i = 0; i < mesh.n; i++) s.add(...[0, 3, 6].map(o => [0, 1, 2].map(k => mesh.t[i * 9 + o + k]))); plan = s.done()?.plan; }
  const path = pathLength(plan);
  if (!mesh || !path) return path;
  let top = 0; for (let i = 0; i < mesh.n; i++) if (mesh.normals[i * 3 + 2] > 0.7) top += mesh.areas[i];
  const strip = longSide(top, outline(mesh));
  return strip < path && strip >= 0.6 * path && top / strip >= 0.003 ? strip : path;
}

// Ancho y alto de un panel, puerta o ventana según la caja que ocupa. Girado en planta, manda la diagonal.
function panelSize(min, max) {
  const dx = max[0] - min[0], dy = max[1] - min[1];
  return { w: Math.min(dx, dy) < 0.35 ? Math.max(dx, dy) : Math.hypot(dx, dy), h: max[2] - min[2] };
}

// Borde de la cara superior de un piso o cielo: los lados que pertenecen a un solo triángulo.
function outline(m) {
  const sides = new Map();
  for (let i = 0; i < m.n; i++) if (m.normals[i * 3 + 2] > 0.7) {
    const p = [0, 3, 6].map(o => [0, 1, 2].map(k => m.t[i * 9 + o + k])), id = p.map(q => q.map(v => Math.round(v * 1000)).join());
    for (let a = 0; a < 3; a++) { const b = (a + 1) % 3, k = [id[a], id[b]].sort().join("|"); sides.has(k) ? sides.set(k, 0) : sides.set(k, Math.hypot(...p[a].map((v, c) => v - p[b][c]))); }
  }
  return [...sides.values()].reduce((t, v) => t + v, 0);
}
// Ancho de un muro de cara a cara, aunque sus puntas estén cortadas en la esquina.
function across(m) {
  const axis = sideAxis(m); if (!axis) return undefined;
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < m.t.length; i += 3) { const d = m.t[i + 1] * axis[0] - m.t[i] * axis[1]; if (d < lo) lo = d; if (d > hi) hi = d; }
  return hi - lo;
}
// Medidas escritas en el nombre: «0.80x2.60», «(1.20 m x 2.40 m)».
const namedSize = name => { const m = plain(name).replace(/,/g, ".").match(/(\d+\.\d+)\s*M?\s*X\s*(\d+\.\d+)/); return m ? { w: +m[1], h: +m[2] } : undefined; };
// Lado largo de un rectángulo a partir de su área y su perímetro, sin importar cómo esté girado.
function longSide(area, perimeter) {
  const half = perimeter / 2, d = half * half - 4 * area;
  return half > 0 && d > -1e-3 ? (half + Math.sqrt(Math.max(0, d))) / 2 : undefined;
}

// Compara el dato del modelo con lo medido en la forma 3D: igual, difiere, dato (sin forma para comparar), calculada o estimada con la caja que ocupa.
function verify(e, unit, declared, shape, slack, share) {
  const used = { m2: e.area, m: e.length, per: e.perimeter }[unit];
  if (!(used > 0)) return;
  const status = declared > 0 ? !(shape > 0) ? "dato" : Math.abs(declared - shape) > Math.max(slack, share * declared) ? "difiere" : "igual" : shape > 0 ? "calculada" : "estimada";
  e.checks[unit] = { status, declared, shape: shape > 0 ? shape : used };
}

// raw: lo que entrega el visor. ifc: { mesh, light, layers, names, size, openings, parent } leído del archivo, si se pudo.
// materials: «tipo|material actual» → el que asignó la persona. Sin material actual, la clave termina en «|».
function assign(typeKey, ifc, property, materials) {
  const get = name => materials[`${typeKey}|${blank(name) ? "" : cleanName(name)}`], layers = ifc.layers || [], names = layers.length ? [] : [...(ifc.names || []), property].filter(n => !blank(n));
  const has = layers.some(l => get(l.name)) || names.some(get) || (!layers.length && !names.length && get(""));
  if (!has) return { layers, names: [...(ifc.names || []), property], assigned: false };
  return { layers: layers.map(l => ({ ...l, name: get(l.name) || l.name })), names: names.length ? names.map(n => get(n) || n) : [get("")], assigned: true };
}
function measureArq(raw, ifc = {}, overrides = {}, limits = LIMITS, materials = {}) {
  const type = typeName(raw.product), cls = plain(raw.cls) || "SIN CLASE", typeKey = `${cls}|${type}`, { mesh, light } = ifc;
  const label = `${raw.product?.name || ""} ${/^IFC/i.test(raw.product?.objectType || "") ? "" : raw.product?.objectType || ""}`;
  const b = mesh || light, box = b ? { min: b.min, max: b.max } : raw.box && { min: ["x", "y", "z"].map(k => raw.box.min[k]), max: ["x", "y", "z"].map(k => raw.box.max[k]) };
  const solid = mesh && !mesh.open && mesh.volume > 1e-6 ? mesh.volume : undefined, wallish = /^IFC(WALL|CURTAIN)/.test(cls);
  const calculated = find(raw.properties, "volume", { calculated: true })?.value, declaredVolume = known(raw.properties, "volume");
  const property = find(raw.properties, "material", { text: true })?.value, fixed = assign(typeKey, ifc, property, materials);
  const layers = fixed.layers.filter(l => l.t > 0), membranes = fixed.layers.filter(l => !(l.t > 0) && !blank(l.name)), layered = layers.reduce((t, l) => t + l.t, 0);
  const side = mesh && faceArea(mesh, wallish ? "muro" : "losa"), measured = solid && side > 0 ? solid / side : undefined;
  const nominal = [[layered, "Capas del modelo"], [known(raw.properties, "thick"), "Propiedad del modelo"], [namedThickness(`${type} ${raw.product?.name || ""}`), "Nombre del tipo"]].find(t => t[0] > 0);
  const [thickness, thicknessSource] = nominal || (measured ? [measured, "Forma 3D"] : [undefined, ""]);
  const kind = AK[overrides[typeKey]] ? overrides[typeKey] : classifyArq(cls, label, thickness, { parent: ifc.parent, limits, materials: fixed.names.concat(fixed.layers.map(l => l.name)).filter(n => !blank(n)).join(" ") });
  const k = AK[kind], e = { ...raw, properties: undefined, box, cls, type, typeKey, kind, name: raw.product?.name || type, mesh, light, parent: ifc.parent, groups: ifc.groups || [], layers, membranes };

  e.assigned = fixed.assigned; e.found = ifc.layers?.length ? ifc.layers.map(l => l.name) : [...(ifc.names || []), property].filter(n => !blank(n));   // lo que trae el modelo
  e.checks = {};
  const names = [...new Set((layers.length ? layers.map(l => l.name) : fixed.names).filter(n => !blank(n)).map(cleanName))];
  e.names = names; e.material = names.join(" + ") || NO_MATERIAL;
  e.code = said(raw.properties, "code"); e.place = said(raw.properties, "place"); e.unitSaid = said(raw.properties, "unitOf"); e.unitTypeSaid = said(raw.properties, "unitType");

  if (k.measures.includes("T") && thickness) {
    // Un muro se modela por milímetros: se redondea para poder agrupar y filtrar.
    const off = v => Math.abs(v - thickness) > Math.max(0.01, 0.1 * thickness);   // un muro corto o cortado en la esquina engaña al promedio
    e.thickness = Math.round(thickness * 1000) / 1000; e.thicknessSource = thicknessSource;
    if (nominal && measured && off(measured) && !(wallish && [across(mesh), beamLength(mesh)].some(v => v && !off(v)))) e.thicknessReal = measured;
  }
  const strip = /^(guardaescoba|impermeabilizacion|remate|drenaje|demarcacion|cerramiento)$/.test(kind);
  e.volume = k.measures.includes("V") ? declaredVolume ?? solid ?? (calculated > 0 ? calculated : undefined) : undefined;
  if (k.measures.includes("D")) {
    const props = { w: known(raw.properties, "wide"), h: known(raw.properties, "tall") }, told = ifc.size?.w > 0 && ifc.size?.h > 0 ? ifc.size : props.w && props.h ? props : undefined, around = box && panelSize(box.min, box.max);
    // Hay familias que exportan mal el alto. Si no se parece a la forma, vale el del nombre o, si tampoco, el de la forma.
    const fits = z => z && (!around || Math.abs(z.h - around.h) <= 0.15 * around.h + 0.05), wrong = told && !fits(told), named = wrong && namedSize(type), given = wrong ? fits(named) && named : told, s = kind !== "fachada" && given || around;
    if (s?.w > 0 && s?.h > 0) { e.width = s.w; e.height = s.h; e.area = s.w * s.h; e.approx = s !== given; verify(e, "m2", wrong ? told.w * told.h : s === given ? e.area : 0, s === given && !wrong ? 0 : e.area, 0, 0); }
  } else if ((k.measures.includes("A") && !(strip && cls.startsWith("IFCRAILING"))) || (kind === "remate" && !cls.startsWith("IFCRAILING"))) {
    const upright = /^(muro|recubrimiento|guardaescoba|impermeabilizacion|remate)$/.test(kind);
    const declared = known(raw.properties, upright ? "wall" : "slab");
    // Recubrimiento o muro modelado como suelo, o piso modelado como muro: vale su cara mayor.
    const flat = mesh && Math.max(faceArea(mesh, "losa"), upright ? faceArea(mesh, "muro") : 0);
    let shape = flat || undefined;
    // En un muro curvo las caras miran a muchos lados: el área sale del volumen y el espesor.
    if (wallish && nominal && solid && solid / thickness > 1.05 * (shape || 0) && !(across(mesh) <= 1.05 * solid / shape)) { shape = solid / thickness; e.curved = true; delete e.thicknessReal; }
    e.area = declared ?? shape ?? (e.volume > 0 && thickness ? e.volume / thickness : undefined);
    e.approx = declared === undefined && !(shape > 0);
    if (declared && shape && Math.abs(declared - shape) > Math.max(0.05, 0.03 * declared)) e.areaReal = shape;
    // Último recurso en un muro: largo por alto de la caja que ocupa. No descuenta vanos.
    if (!e.area && wallish && box) { const s = panelSize(box.min, box.max); e.area = s.w * s.h || undefined; e.approx = true; }
    verify(e, "m2", declared, shape, 0.05, 0.03);
  }
  if (/^(piso|cielo|cubierta|meson)$/.test(kind)) {
    const declared = known(raw.properties, "perimeter"), shape = mesh && outline(mesh) || undefined;
    e.perimeter = declared ?? shape; verify(e, "per", declared, shape, 0.1, 0.03);
  }
  if (k.measures.includes("L")) {
    const declared = known(raw.properties, "run"), run = kind === "baranda" ? light && pathLength(light.plan) : strip && (light || !wallish) ? stripLength(mesh, light?.plan) : kind === "perfil" ? box && Math.hypot(...box.max.map((v, i) => v - box.min[i])) : kind === "meson" ? longSide(e.area, e.perimeter) : mesh ? Math.max(beamLength(mesh) || 0, e.curved ? e.area / (mesh.max[2] - mesh.min[2]) : 0) || undefined : undefined;   // en un muro curvo, el largo del arco
    e.length = kind === "perfil" || kind === "muro" || kind === "recubrimiento" ? run ?? declared : declared ?? run;
    if (!e.length && box) e.length = panelSize(box.min, box.max).w;
    if ((kind === "baranda" || (strip && light) || (kind === "meson" && light)) && declared === undefined) e.approx = true;
    // Revit mide el muro por su eje y la forma llega hasta la esquina: hasta 30 cm es lo mismo.
    verify(e, "m", declared, run, 0.3, 0.05);
  }
  if (kind === "baranda" || strip) { const z = box && box.max[2] - box.min[2]; e.height = namedHeight(type) ?? (z < 1.6 || kind === "cerramiento" ? z : undefined); }
  // Un zócalo o una impermeabilización hechos como baranda: longitud por el alto del nombre.
  if (strip && !e.area && k.measures.includes("A") && e.height) { e.area = e.length * e.height || undefined; verify(e, "m2", 0, e.area, 0, 0); }
  if (/^(muro|recubrimiento)$/.test(kind)) { e.height = box && box.max[2] - box.min[2]; e.openings = ifc.openings || 0; }
  if (/^(mobiliario|aparato|accesorio)$/.test(kind) && box) {
    if (mesh && cls.startsWith("IFCSLAB")) { e.area = faceArea(mesh, "losa") || undefined; verify(e, "m2", 0, e.area, 0, 0); }
    const [x, y, z] = box.max.map((v, i) => v - box.min[i]); e.width = Math.max(x, y); e.depth = Math.min(x, y); e.height = z; }
  e.thicknessName = e.thickness ? cm(e.thickness) : k.measures.includes("T") ? NO_THICKNESS : "No aplica";
  return e;
}

// Cota de cada piso: la base más repetida de sus muros, o lo que haya.
function levelsOf(elements) {
  const out = [];
  for (const [floor, own] of Map.groupBy(elements.filter(e => e.box && e.floor !== NO_FLOOR), e => e.floor)) {
    const walls = own.filter(e => e.kind === "muro"), doors = own.filter(e => e.kind === "puerta"), base = l => median(l.map(e => e.box.min[2]));
    out.push({ floor, z: base(walls.length ? walls : doors.length ? doors : own), walls: walls.length });
  }
  return out.sort((a, b) => a.z - b.z);
}
function floorOrderArq(elements) {
  const z = new Map(levelsOf(elements).map(l => [l.floor, l.z])), at = f => f === NO_FLOOR ? Infinity : z.get(f) ?? 1e9;
  return (a, b) => (at(a) - at(b)) || a.localeCompare(b, "es", { numeric: true });
}

// portions: [{ e, f, … }], f = parte del elemento que corresponde a la fila.
function totalsArq(portions) {
  const every = portions.every(p => AK[p.e.kind].out), own = every ? portions : portions.filter(p => !AK[p.e.kind].out), kinds = new Set(own.map(p => p.e.kind));
  const sum = f => kinds.size === 1 && own.some(p => p.e[f] !== undefined) ? own.reduce((t, p) => t + (p.e[f] || 0) * p.f, 0) : undefined;
  return { count: new Set(own.map(p => p.e.key)).size, length: sum("length"), area: sum("area"), volume: sum("volume"), approx: own.some(p => p.e.approx) };
}

// Capas de muros, pisos y demás: material y espesor con su área y volumen.
function layersOf(portions) {
  const rows = new Map();
  for (const { e, f } of portions) if (!AK[e.kind].out && e.area > 0) for (const l of e.layers) {
    const name = blank(l.name) ? NO_MATERIAL : cleanName(l.name), id = `${name}|${Math.round(l.t * 1e4)}|${e.kind}`, r = rows.get(id) || { name, t: l.t, kind: e.kind, area: 0, volume: 0, elements: new Set() };
    r.area += e.area * f; r.volume += e.area * f * l.t; r.elements.add(e); rows.set(id, r);
  }
  return [...rows.values()].sort((a, b) => a.name.localeCompare(b.name, "es") || a.t - b.t);
}

// Datos que faltan en un elemento, para el filtro «con información faltante».
function missing(e) {
  const k = AK[e.kind], out = [];
  if (k.out && e.kind !== "otro") return out;
  if (e.kind === "otro") out.push("grupo");
  if (e.material === NO_MATERIAL) out.push("material");
  if (k.measures.includes("T") && !e.thickness) out.push("espesor");
  if (k.measures.includes("A") && !(e.area > 0)) out.push("área");
  if (k.measures.includes("L") && !(e.length > 0)) out.push("longitud");
  if (e.floor === NO_FLOOR) out.push("piso");
  if (!e.shares?.some(s => s.room)) out.push("espacio");
  return out;
}

const GENERIC = /^(BASIC WALL|MURO BASICO|FLOOR|SUELO)?[ :]*(GENERIC|GENERICO|POR DEFECTO|DEFAULT|TIPO \d+|SIN NOMBRE|FAMILY\d*|FAMILIA\d*)\b/;
function alertsArq(elements, rooms = [], units = [], limits = LIMITS, spaceNotes = []) {
  const out = [], add = (level, title, help, list, count) => { if (list.length) out.push({ level, title, help, elements: list, count: count ?? list.length }); };
  const own = elements.filter(e => !AK[e.kind].out), is = (...k) => own.filter(e => k.includes(e.kind)), lacks = what => own.filter(e => missing(e).includes(what));
  const n = v => v.toFixed(2).replace(".", ",");
  add("alta", "Por clasificar", "No se reconoció qué son y no suman. Asígnales un grupo en la tabla.", elements.filter(e => e.kind === "otro"));
  add("alta", "Sin material", "El modelo no les asocia ningún material, así que no se pueden presupuestar por material.", lacks("material"));
  add("alta", "Sin espesor", "Ni las capas, ni las propiedades, ni el nombre, ni la forma dicen el espesor.", lacks("espesor"));
  add("alta", "Sin área o sin longitud", "No suman en su medida principal. La forma 3D no se pudo leer y el modelo no trae el dato.", [...new Set([...lacks("área"), ...lacks("longitud")])]);
  const same = Map.groupBy(own.filter(e => e.box), e => [e.typeKey, ...e.box.min, ...e.box.max].map(v => typeof v === "number" ? Math.round(v * 100) : v).join());
  add("alta", "Posibles duplicados", "Elementos del mismo tipo que ocupan exactamente el mismo espacio. Se están sumando todos.", [...same.values()].filter(l => l.length > 1).flat());
  add("alta", "El espesor del nombre o las capas no coincide con la forma", "Difieren más de 1 cm y de 10 %. Se usó el declarado; revisa cuál es el correcto.", own.filter(e => e.thicknessReal));
  add("alta", "El área declarada no coincide con la forma", "Difieren más de 3 %. Se usó la declarada; puede faltar descontar un vano.", own.filter(e => e.areaReal));
  add("media", `Muros de más de ${cm(limits.thick)}`, "Se salen del rango usual de mampostería. Comprueba que no sean estructura o muros compuestos.", is("muro").filter(e => e.thickness > limits.thick + 0.0005 && !/REBANCO|\bPOYO/.test(plain(e.type))));
  add("media", "Muros de concreto en arquitectura", "Su material o su nombre dice concreto. Si también están en el modelo de estructura, se contarían dos veces.", is("muro").filter(e => /CONCRET|HORMIGON/.test(plain(`${e.material} ${e.type}`)) && !/BLOQUE|BLOCK/.test(plain(`${e.material} ${e.type}`))));
  add("media", "Muros que atraviesan varios pisos", "Toda su área quedó en el piso de su base. En la vista por espacio sí se reparte.", is("muro", "recubrimiento").filter(e => e.height > 4.5));
  add("media", "Puertas o ventanas con medidas dudosas", "Miden menos de 0,40 m o más de 6 m de ancho, o menos de 0,30 m o más de 5 m de alto.", is("puerta", "ventana").filter(e => e.width < 0.4 || e.width > 6 || e.height < 0.3 || e.height > 5));
  add("alta", "La longitud declarada no coincide con la forma", "Difieren más de 5 % y de 30 cm. En muros y recubrimientos se usó la forma; en lo demás, la declarada.", own.filter(e => e.checks.m?.status === "difiere"));
  add("media", "Áreas o longitudes estimadas", "No hay dato ni forma 3D: se midió la caja que ocupa el elemento, sin descontar vanos.", own.filter(e => Object.values(e.checks).some(c => c.status === "estimada")));
  add("media", "Puertas o ventanas con el alto mal exportado", "El dato del modelo no se parece a la forma. Se usó la medida del nombre o, si no la trae, la de la forma.", is("puerta", "ventana").filter(e => e.checks.m2?.status === "difiere"));
  add("media", "Puertas o ventanas sin ancho y alto en el modelo", "La medida sale de la caja que ocupa la forma, que incluye marco y herrajes.", is("puerta", "ventana").filter(e => e.approx));
  add("media", "Nombres genéricos", "El nombre del tipo no dice qué es. Conviene corregirlo en el modelo.", own.filter(e => GENERIC.test(words(e.type)) || e.type === "Sin nombre"));
  add("media", NO_FLOOR, "El modelo no los relaciona con un nivel.", lacks("piso"));
  add("media", "Sin espacio", "No quedaron frente a ningún espacio, así que no entran en ningún apartamento. No incluye fachadas, impermeabilizaciones ni cubiertas, donde es normal.", lacks("espacio").filter(e => e.kind !== "cubierta" && !/\bEXT|FACHADA|IMPERMEAB|EXTERIOR/.test(words(`${e.type} ${e.material}`))));
  const coded = own.filter(e => e.code);
  if (coded.length) add("baja", "Sin código de presupuesto", "Otros elementos del modelo sí lo traen.", own.filter(e => !e.code));
  add("baja", "Estructura y escaleras dentro del modelo", "Van aparte y no suman aquí. Las escaleras ya se cuantifican en el panel de estructura.", elements.filter(e => e.kind === "estructura"));
  add("baja", "Barandas medidas en su forma", "El modelo no trae su longitud. Se midió el recorrido del pasamanos.", is("baranda").filter(e => e.approx));
  const at = r => r.elements || [], list = l => l.slice(0, 12).map(r => `${r.unit?.startsWith(r.floor) ? "" : `${r.floor} `}${r.unit ? `${r.unit} ` : ""}${r.name}`).join("; ") + (l.length > 12 ? "…" : ""), real = rooms.filter(r => r.use !== DUCT && r.use !== BALCONY && !r.stair);
  const bare = real.filter(r => r.floorArea < 0.8 * r.area);
  add("media", "Espacios sin piso completo", `Los pisos modelados cubren menos de 80 % del espacio: ${list(bare)}.`, bare.flatMap(at), bare.length);
  if (is("cielo").length) { const roofed = new Set(real.filter(r => r.kinds.has("cielo")).map(r => r.floor)), open = real.filter(r => roofed.has(r.floor) && !r.kinds.has("cielo")); add("baja", "Espacios sin cielo", `Otros espacios del mismo piso sí lo tienen: ${list(open)}.`, open.flatMap(at), open.length); }
  if (is("recubrimiento").length) { const wet = real.filter(r => /BANO|COCINA|DUCHA|ROPAS/.test(plain(r.name)) && !r.kinds.has("recubrimiento")); add("media", "Baños, cocinas o ropas sin recubrimiento de muro", `No hay enchape modelado en: ${list(wet)}.`, wet.flatMap(at), wet.length); }
  // Apartamentos del mismo tipo deberían traer lo mismo.
  for (const [type, group] of Map.groupBy(units.filter(u => u.type && !u.common), u => u.type)) for (const kind of ["puerta", "ventana", "aparato", "muro", "piso", "recubrimiento"]) {
    if (group.length < 3) break;
    const by = AK[kind].unit === "und" ? "count" : "area", value = u => u.sums.get(kind)?.[by] || 0, mid = median(group.map(value)), odd = group.filter(u => Math.abs(value(u) - mid) > (by === "count" ? 0.5 : Math.max(0.5, 0.05 * mid)));
    if (odd.length && odd.length < group.length / 2) add("media", `${type}: ${AK[kind].name.toLowerCase()} distintas entre apartamentos iguales`, `Lo usual en este tipo es ${by === "count" ? mid : `${n(mid)} m²`}. Se salen: ${odd.map(u => `${u.name} (${by === "count" ? value(u) : n(value(u))})`).join(", ")}.`, odd.flatMap(u => u.rooms.flatMap(at)).filter(e => e.kind === kind), odd.length);
  }
  for (const note of spaceNotes) out.push({ level: "alta", title: "Revisar espacios y apartamentos", help: note, elements: [], count: 1 });
  return out.sort((a, b) => ["alta", "media", "baja"].indexOf(a.level) - ["alta", "media", "baja"].indexOf(b.level));
}
