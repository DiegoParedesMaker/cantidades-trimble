"use strict";
// Clasificación, lectura de cantidades y alertas. Sin acceso a Trimble ni a la pantalla.

const plain = s => String(s ?? "").normalize("NFD").replace(/\p{M}/gu, "").toUpperCase();
const words = s => plain(s).replace(/[^A-Z0-9]+/g, " ").trim();
const key = s => plain(s).replace(/[^A-Z0-9]/g, "");

// Orden de presentación. «measures» indica qué columnas tienen sentido; noTotal queda fuera de los acumulados superiores.
const KINDS = {
  pila:      { group: "1. Fundaciones", name: "Pilas", measures: "LV", standing: true },
  campana:   { group: "1. Fundaciones", name: "Campanas", measures: "V" },
  dado:      { group: "1. Fundaciones", name: "Dados y cabezales", measures: "V" },
  zapata:    { group: "1. Fundaciones", name: "Zapatas", measures: "V" },
  vigacim:   { group: "1. Fundaciones", name: "Vigas de cimentación", measures: "LV" },
  losacim:   { group: "1. Fundaciones", name: "Contrapiso y losas de cimentación", measures: "AV" },
  columna:   { group: "2. Elementos verticales", name: "Columnas", measures: "LV", standing: true },
  muro:      { group: "2. Elementos verticales", name: "Muros y pantallas", measures: "AV", standing: true },
  viga:      { group: "3. Elementos horizontales", name: "Vigas", measures: "LV" },
  vigueta:   { group: "3. Elementos horizontales", name: "Viguetas", measures: "LV" },
  losa:      { group: "3. Elementos horizontales", name: "Losas", measures: "AV" },
  nudo:      { group: "3. Elementos horizontales", name: "Nudos de columna", measures: "V", derived: true },
  escalera:  { group: "4. Escaleras y rampas", name: "Escaleras y rampas", measures: "V" },
  refuerzo:  { group: "5. Acero de refuerzo", name: "Acero de refuerzo", measures: "W", noTotal: true },
  complemento: { group: "6. Complementos del diseño", name: "Elementos que no son de concreto", measures: "LVW", noTotal: true },
  otro:      { group: "7. Por clasificar", name: "Por clasificar", measures: "V", noTotal: true }
};

const NOT_PHYSICAL = /^IFC(PROJECT|SITE|BUILDING|BUILDINGSTOREY|SPACE|ZONE|GROUP|GRID|GRIDAXIS|ANNOTATION|OPENING\w*|VIRTUALELEMENT|SPATIAL\w*|SYSTEM|STRUCTURAL\w*|REL\w+|\w+TYPE)$/;

// Los descansos llegan como losa, con el nombre de su escalera.
const STAIR_CLASS = /^IFC(STAIR|RAMP)/, STAIR_SLAB = /ESCALERA|STAIR|DESCANSO|LANDING|\bRAMPA?\b/;
const isStair = (cls, product) => STAIR_CLASS.test(plain(cls)) || (plain(cls).startsWith("IFCSLAB") && STAIR_SLAB.test(words(`${product?.name || ""} ${product?.objectType || ""}`)));
// Tramos y descansos que Revit publica además de la escalera completa.
const STAIR_PART = /\b(ARRANQUE|DESCANSO|TRAMO)\b.*(MONOLITIC|ESCALERA)|\b(MONOLITHIC|CAST IN PLACE)\b.*\b(RUN|LANDING|STAIR)\b/;
const FINISH = /RELLENO LIVIANO|PORCEL|CERAMIC|ENCHAPE|BARANDA|PASAMANO|PIEDRA|ACABADOS? (DE )?ESCALERA/;
const NOT_CONCRETE = /ACERO|STEEL|METAL|MADERA|WOOD|ALUMIN|VIDRIO|GLASS/;

// El nombre manda en fundaciones, porque Revit suele exportar pilas y campanas como columna, zapata o genérico.
function classify(cls, name) {
  const c = plain(cls), n = words(name), has = re => re.test(n);
  if (/^IFC(REINFORC|TENDON)/.test(c)) return "refuerzo";
  // «PILA + CAMPANA» y «PILA SIN CAMPANA» son pilas; «Campana Pila 2A» es la campana suelta, aunque Revit repita el nombre en familia y tipo.
  if (has(/CAMPANA|ACAMPANAD|\bBELL\b/)) return has(/^(?:(?!CAMPANA).)*(SIN CAMPANA|\bPILA\b.*\bCAMPANA)/) ? "pila" : "campana";
  if (has(/\b(DADO|DADOS|CABEZAL|CABEZALES|ENCEPADO|PILE CAP)\b/)) return "dado";
  const foundation = has(/CIMENTA|FUNDACI|FOUNDATION|GRADE BEAM|\bAMARRE\b|\bVC ?\d*\b|\bVF\b/);
  if (foundation && (c.startsWith("IFCBEAM") || has(/\bVIGA|\bVF\b/))) return "vigacim";
  if (c === "IFCPILE" || has(/\bPILAS?(?=\b|\d)|PILOTE|CAISSON|\bPILES?\b/)) return "pila";
  if (c.startsWith("IFCFOOTING")) return has(/LOSA|PLACA|SLAB|RAFT/) ? "losacim" : has(/VIGA|BEAM/) ? "vigacim" : "zapata";
  if (has(/\bZAPATA/)) return "zapata";
  if (STAIR_CLASS.test(c) || has(STAIR_PART) || (c.startsWith("IFCSLAB") && has(STAIR_SLAB))) return "escalera";
  if (c.startsWith("IFCSLAB") && has(/\bVIGA/) && !has(/LOSA|PLACA/)) return foundation || has(/BASESLAB/) ? "vigacim" : "viga";   // viga modelada como suelo
  if (c.startsWith("IFCSLAB")) return foundation || has(/CONTRAPISO|BASESLAB/) ? "losacim" : "losa";
  if (c.startsWith("IFCCOLUMN")) return "columna";
  if (c.startsWith("IFCWALL")) return "muro";
  if (c.startsWith("IFCBEAM")) return has(/VIGUETA|NERVIO|NERVADURA|JOIST/) ? "vigueta" : "viga";
  if (has(/\bCOLUMNA/)) return "columna";
  if (has(/\bMURO|PANTALLA/)) return "muro";
  if (has(/VIGUETA/)) return "vigueta";
  if (has(/\bVIGA|\bSOBREANCHO/)) return "viga";
  if (has(/\bLOSA|ENTREPISO/)) return foundation ? "losacim" : "losa";
  return "otro";
}

// «Familia:Tipo:123456» de Revit, a veces con «:parte» al final → «Familia:Tipo». Revit deja en objectType solo BEAM, FLOOR o BASESLAB.
const typeName = product => {
  const name = String(product?.name || "").trim(), short = name.replace(/(:\d+)+$/, "").replace(/:\d{5,}(?= )/, "");   // «…:Escalera:1483992 Run 3» → «…:Escalera Run 3»
  // Los modelos publicados desde Revit repiten la clase IFC en objectType: ahí el tipo está en el nombre.
  const given = /^IFC/i.test(product?.objectType || "") ? "" : product?.objectType;
  return (short !== name ? short : given || name) || "Sin nombre";
};

function toNumber(value) {
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  let s = String(value ?? "").trim().match(/^-?[\d.,]+/)?.[0];
  if (!s) return null;
  if (s.includes(",") && s.includes(".")) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
  else s = s.replace(",", ".");
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

const NAMES = {
  volume: ["NETVOLUME", "VOLUMENNETO", "VOLUME", "VOLUMEN", "GROSSVOLUME", "VOLUMENBRUTO"],
  length: ["LONGITUDDECORTE", "CUTLENGTH", "LENGTH", "LONGITUD", "LARGO", "UNCONNECTEDHEIGHT", "HEIGHT", "ALTURA", "SPAN"],
  thickness: ["THICKNESS", "ESPESOR", "GROSOR", "WIDTH"],
  slab:   ["NETAREA", "AREA", "SUPERFICIE", "GROSSAREA", "NETFLOORAREA", "GROSSFOOTPRINTAREA"],
  wall:   ["NETSIDEAREA", "AREA", "GROSSSIDEAREA"],
  surface: ["NETSURFACEAREA"],
  perimeter: ["PERIMETRO", "PERIMETER"],
  weight: ["NETWEIGHT", "PESO", "WEIGHT", "MASS", "MASA", "GROSSWEIGHT"],
  level:  ["BUILDINGSTOREY", "BASECONSTRAINT", "RESTRICCIONDEBASE", "RESTRICCIONBASE", "RESTRICCIONINFERIOR", "NIVELINFERIOR", "BASELEVEL", "NIVELBASE", "NIVELDEBASE", "REFERENCELEVEL", "NIVELDEREFERENCIA", "LEVEL", "NIVEL", "PISO", "SCHEDULELEVEL", "NIVELDETABLADEPLANIFICACION"],
  material: ["STRUCTURALMATERIAL", "MATERIALESTRUCTURAL", "MATERIAL", "LAYER1MATERIAL", "TIPODECONCRETO", "TIPOCONCRETO", "CONCRETO"],
  strength: ["RESISTENCIADELCONCRETO", "RESISTENCIACONCRETO", "RESISTENCIA", "FC", "CONCRETESTRENGTH", "STRENGTHCLASS", "COMPRESSIVESTRENGTH", "RESISTENCIAALACOMPRESION"]
};
const CALCULATED = /CALCULATEDGEOMETRY/;
// PropertyType de la API: 0 longitud en mm, 1 m², 2 m³, 3 kg. Con cualquier otro tipo no se conoce la unidad.
const MEASURE = { length: 0, thickness: 0, perimeter: 0, surface: 1, slab: 1, wall: 1, volume: 2, weight: 3 };

function find(properties, what, { calculated = false, text = false } = {}) {
  for (const wanted of NAMES[what])
    for (const set of properties || []) {
      if (CALCULATED.test(key(set.name)) !== calculated) continue;
      for (const p of set.properties || []) {
        if (key(p.name) !== wanted) continue;
        const source = `${set.name || "?"}.${p.name}`;
        if (text) { if (String(p.value ?? "").trim()) return { value: String(p.value).trim(), source }; continue; }
        const n = toNumber(p.value);
        if (n === null || n < 0) continue;
        const known = p.type === MEASURE[what];
        return { value: MEASURE[what] === 0 && known ? n / 1000 : n, source, known, gross: /GROSS|BRUTO/.test(wanted) };
      }
    }
  return null;
}

// Lo que declara el IFC se respeta. Donde falta, manda la geometría ya descontada, antes que el volumen informativo de Trimble.
function applyGeometry(e, geo, k) {
  if (!geo.hulled && !geo.rough && geo.own) e.measured = geo.own / (geo.round || 1);
  e.rounded = geo.round > 1 && !(e.declared > 0) ? geo.net * (1 - 1 / geo.round) : 0;
  if (k.measures.includes("V") && !(e.declared > 0) && geo.net > 0)
    Object.assign(e, { volume: geo.net, volumeSource: geo.rough ? "Aproximado: dimensiones, neto" : geo.hulled ? "Calculado: forma envolvente, neto" : "Calculado: geometría 3D, neto", gross: false, fromGeometry: false, unitUnknown: false, computed: true, discounted: geo.own - geo.net });
  if (k.measures.includes("A") && !(e.area > 0) && geo.area > 0) { e.area = geo.area; e.areaComputed = true; }
  if (k.measures.includes("L") && geo.length > 0 && (e.length === undefined || e.lengthFromBox || e.lengthFromSpan)) { e.length = geo.length; e.lengthFromBox = false; e.lengthFromSpan = false; e.lengthFromShape = true; }
  e.shaft = geo.shaft;
  e.built = geo.built;
  e.faces = geo.faces;
  e.form = geo.faces?.reduce((t, f) => t + f.free, 0);
  // Presupuesto: la columna llega hasta debajo de la viga más profunda; lo de más arriba se carga al entrepiso.
  if (geo.trim) {
    e.trimmed = geo.trim.parts.map(p => ({ ...p, volume: Math.min(p.volume, e.volume || 0) }));
    e.volume -= e.trimmed.reduce((t, p) => t + p.volume, 0);
    if (e.length > 0) e.length = Math.max(0, e.length - geo.trim.parts.reduce((t, p) => t + p.height, 0));
    e.faces = geo.trim.faces;
    e.form = e.faces.reduce((t, f) => t + f.free, 0);
  }
  e.rough = geo.rough;
  e.rebuilt = geo.rebuilt;
  e.hulled = geo.hulled;
}

const NO_MATERIAL = "Sin material";
const STRENGTHS = [14, 17.5, 21, 24.5, 28, 31.5, 35, 42, 49, 56];
const strengthLabel = mpa => `Concreto f'c ${String(mpa).replace(".", ",")} MPa`;

// Resistencia en MPa con la equivalencia usual en Colombia: 3000 psi = 210 kg/cm² = 21 MPa. null si el texto no la dice.
// Sin unidad se deduce por la magnitud, pero solo tras «f'c», «concreto» o en una propiedad que ya es de resistencia (bare).
function strengthOf(text, { bare = false, named = false } = {}) {
  const s = plain(text).replace(/[´`’′]/g, "'"), NUMBER = "(\\d{1,3}(?:[.,]\\d{3})+|\\d+(?:[.,]\\d+)?)";
  const grab = re => { const m = s.match(re); return m && (/^\d{1,2}[.,]\d{3}$/.test(m[1]) ? Number(m[1].replace(/[.,]/, "")) : toNumber(m[1])); };
  const psi = grab(new RegExp(NUMBER + "\\s*(?:PSI|LB/IN2)")), kg = grab(new RegExp(NUMBER + "\\s*KGF?\\s*/\\s*CM")), mpa = grab(new RegExp(NUMBER + "\\s*MPA"));
  let value = mpa ?? (kg ? kg / 10 : null) ?? (psi ? psi * 0.00703 : null);
  if (value === null) {
    const n = grab(new RegExp("(?:^|[^A-Z])F ?'? ?C\\s*[=:_-]?\\s*" + NUMBER)) ?? (named ? grab(new RegExp("(?:CONCRETO|CONCRETE|HORMIGON)[^0-9]{0,12}" + NUMBER + "(?![0-9A-Z.,])")) : null) ?? (bare ? grab(new RegExp("^\\D{0,3}" + NUMBER)) : null);
    if (n === null || n === undefined) return null;
    value = n < 100 ? n : n < 1000 ? n / 10 : n < 20000 ? n * 0.00703 : n / 1e6;
  }
  value = Math.round(value * 2) / 2;
  return value >= 10 && value <= 100 ? value : null;
}

// ifc: nombres de material asociados en el IFC. manual: resistencia en MPa elegida en la tabla.
function materialOf(raw, type, kind, ifc = [], manual) {
  const property = find(raw.properties, "material", { text: true })?.value, given = find(raw.properties, "strength", { text: true });
  const empty = s => !s || /^<.*>$|POR CATEGORIA|BY CATEGORY|^DEFAULT|SIN ASIGNAR|UNASSIGNED/.test(plain(s));
  const names = [...new Set([...ifc, property].filter(s => !empty(s)).map(s => String(s).trim()))], original = names.join(" + ");
  const label = names.find(n => /CONCRET|HORMIGON/.test(plain(n))) || names[0];
  if (manual) return { material: strengthLabel(manual), strength: manual, original, source: "Asignado a mano" };
  const steel = kind === "refuerzo" || (label && /ACERO|STEEL/.test(plain(label)) && !/CONCRET|HORMIGON/.test(plain(label)));
  if (!steel) {
    const tries = [[given && strengthOf(given.value, { bare: true }), `Propiedad ${given?.source}`], ...names.map(n => [strengthOf(n, { named: true }), "Material del IFC"]), [strengthOf(`${type} ${raw.product?.name || ""} ${raw.product?.description || ""}`), "Nombre del tipo"]];
    const hit = tries.find(t => t[0]);
    const inName = names.map(n => strengthOf(n, { named: true })).find(Boolean);
    if (hit) return { material: strengthLabel(hit[0]), strength: hit[0], original, source: hit[1], conflict: !!inName && inName !== hit[0] };
  }
  // Los símbolos que Excel usa como comodines romperían las sumas por material.
  return { material: label ? label.replace(/[*?~<>=]/g, " ").trim().slice(0, 120) || NO_MATERIAL : NO_MATERIAL, original, source: label ? "Material del IFC" : "", steel };
}

// Medidas de la sección según las propiedades de Revit o el nombre («0.40x1.20m», «30X50», «0.35m»): pair son los dos lados y sizes, las demás.
function sectionOf(raw, thickness) {
  const props = (raw.properties || []).flatMap(s => s.properties || []), side = names => { const p = props.find(q => names.includes(key(q.name)) && q.type === 0 && q.value > 0); return p && p.value / 1000; };
  const meters = n => n >= 100 ? n / 1000 : n >= 5 ? n / 100 : n, text = plain(`${raw.product?.name || ""} ${raw.product?.objectType || ""}`), N = "(\\d+(?:[.,]\\d+)?)";
  const named = text.match(new RegExp(`${N}\\s*M?\\s*X\\s*${N}`)), given = [side(["B", "ANCHO", "ANCHURA", "WIDTH"]), side(["H", "D", "ALTO", "PROFUNDIDAD", "DEPTH"])];
  const single = text.match(new RegExp(`${N}\\s*M\\b`));
  return { pair: named ? named.slice(1).map(n => meters(toNumber(n))) : given.every(Boolean) ? given : undefined, sizes: [thickness, ...given, single && meters(toNumber(single[1]))].filter(Boolean) };
}

const size = box => box && ["x", "y", "z"].map(k => box.max[k] - box.min[k]);

const STEEL_DENSITY = 7850;                // kg/m³

// raw: { modelId, model, id, cls, product, properties, box, floor }
function measure(raw, overrides = {}, geo, ifcMaterials, manual = {}) {
  const type = typeName(raw.product), cls = plain(raw.cls) || "SIN CLASE";
  const typeKey = `${cls}|${raw.product?.objectType || ""}|${type}`;
  let kind = KINDS[overrides[typeKey]] ? overrides[typeKey] : classify(cls, `${raw.product?.name || ""} ${raw.product?.objectType || ""} ${raw.product?.description || ""}`);
  if (kind === "campana" && raw.straight && !overrides[typeKey]) kind = "pila";   // su forma 3D es un fuste recto
  if (/^vig/.test(kind) && raw.foundation && !overrides[typeKey]) kind = "vigacim";   // se apoya en los dados
  const slab = kind === "losa" && raw.foundation && !overrides[typeKey];
  if (slab) kind = "losacim";              // contrapiso
  const material = materialOf(raw, type, kind, ifcMaterials, manual[`${typeKey}|${raw.floor}`]);
  // Fuera del total: lo que no es concreto, los tramos de una escalera que ya se cuenta completa y las escaleras repetidas en otro modelo.
  const chosen = !!overrides[typeKey], notConcrete = material.steel || FINISH.test(words(`${type} ${raw.product?.name || ""}`)) || (!material.strength && NOT_CONCRETE.test(plain(material.material)) && !/CONCRET|HORMIGON/.test(plain(material.material)));
  const excluded = chosen || kind === "refuerzo" ? undefined : raw.part ? "part" : raw.repeated ? "repeated" : notConcrete ? "material" : undefined;
  if (excluded) kind = excluded === "material" ? "complemento" : "otro";
  const k = KINDS[kind], dims = size(raw.box);
  const e = { ...raw, properties: undefined, cls, type, typeKey, kind, name: raw.product?.name || type, excluded, onGrade: kind === "losacim" && (slab || /CONTRAPISO|BASESLAB/.test(plain(`${type} ${raw.product?.objectType || ""}`))) };
  e.materialKey = `${typeKey}|${raw.floor}`;
  Object.assign(e, material);
  const declared = find(raw.properties, "volume"), calculated = find(raw.properties, "volume", { calculated: true });
  e.declared = declared?.value ?? null;
  e.calculated = calculated?.value ?? null;
  const volume = declared?.value > 0 ? declared : calculated?.value > 0 ? calculated : null;
  if (k.measures.includes("V") && volume) Object.assign(e, { volume: volume.value, volumeSource: volume.source, gross: !!volume.gross, fromGeometry: volume === calculated, unitUnknown: !volume.known });
  e.thickness = find(raw.properties, "thickness");
  e.thickness = e.thickness?.known ? e.thickness.value : undefined;
  if (k.measures.includes("L")) {
    const length = find(raw.properties, "length");
    let value = length?.value;
    if (length && !length.known && dims) value = [value, value / 1000].find(v => v <= Math.hypot(...dims) * 1.05);
    if (value > 0) { e.length = value; e.lengthFromSpan = /SPAN$/.test(key(length.source)); }
    else if (k.standing && dims) { e.length = dims[2]; e.lengthFromBox = true; }
  }
  Object.assign(e, sectionOf(raw, e.thickness), { surface: find(raw.properties, "surface")?.value, perimeter: find(raw.properties, "perimeter")?.value });
  if (k.measures.includes("A")) e.area = find(raw.properties, kind === "muro" ? "wall" : "slab")?.value || undefined;
  if (geo) applyGeometry(e, geo, k);
  if (k.measures.includes("W")) e.weight = find(raw.properties, "weight")?.value || (kind === "complemento" && /ACERO|STEEL|METAL/.test(plain(e.material)) && e.volume ? e.volume * STEEL_DENSITY : undefined);
  return e;
}

const median = list => { const s = [...list].sort((a, b) => a - b); return s.length ? s[s.length >> 1] : undefined; };
const NO_FLOOR = "Sin piso asignado";
// Nombres que no son un piso: «Building ()», «<Undefined>» o vacío.
const isFloor = name => { const s = plain(name).trim(); return !!s && !/^<.*>$|^&LT;|UNDEFINED|^(IFC)?(BUILDING|EDIFICIO|BUILDINGSTOREY)?\s*(\(\s*\))?$/.test(s); };

// Piso por altura para lo que el modelo no relaciona con un nivel. Si no hay ningún piso con nombre, cada grupo de losas a la misma cota es uno.
// elements: con kind, box y floor. Devuelve Map(elemento → piso).
function inferFloors(elements) {
  const out = new Map(), lost = elements.filter(e => e.floor === NO_FLOOR && e.box);
  if (!lost.length) return out;
  let levels = [...floorLevels(elements.filter(e => e.floor !== NO_FLOOR))].sort((a, b) => a[1] - b[1]);
  if (!levels.length) {
    for (const z of elements.filter(e => e.kind === "losa" || e.kind === "losacim").map(e => e.box?.max.z).filter(Number.isFinite).sort((a, b) => a - b)) {
      const last = levels.at(-1);
      if (last && z - last[2] < 1) last[2] = z; else levels.push([`Cota ${z < 0 ? "−" : "+"}${Math.abs(z).toFixed(2).replace(".", ",")} m`, z, z]);
    }
  }
  if (!levels.length) return out;
  for (const e of lost) {
    const flat = KINDS[e.kind].group.startsWith("3"), z = flat ? e.box.max.z : e.box.min.z;
    out.set(e, (flat ? levels.reduce((a, b) => Math.abs(b[1] - z) < Math.abs(a[1] - z) ? b : a) : levels.findLast(l => l[1] <= z + 0.5) || levels[0])[0]);
  }
  return out;
}

const shared = (a, b) => ["x", "y", "z"].reduce((t, k) => t * Math.max(0, Math.min(a.max[k], b.max[k]) - Math.max(a.min[k], b.min[k])), 1), room = box => size(box).reduce((a, b) => a * b, 1);
const NEARBY = 0.3;                        // el descanso de arquitectura puede ir un poco más arriba o abajo que el de estructura
// Marca los tramos ya incluidos en una escalera completa del mismo modelo y las escaleras de arquitectura que también están en estructura: se cuenta la de estructura.
// En las de estructura, «twin» indica que arquitectura también la tiene: sirve para comparar los volúmenes.
function markStairs(raws) {
  const text = r => words(`${r.product?.name || ""} ${r.product?.objectType || ""}`), own = raws.filter(r => r.box && (r.stairs || isStair(r.cls, r.product) || STAIR_PART.test(text(r))) && !FINISH.test(text(r)));
  const full = own.filter(r => STAIR_CLASS.test(plain(r.cls)));
  for (const r of own) if (!STAIR_CLASS.test(plain(r.cls)) && STAIR_PART.test(text(r))) r.part = full.some(s => s.modelId === r.modelId && shared(s.box, r.box) > 0.8 * room(r.box));
  // Los tramos y descansos de una escalera se deciden juntos: cada modelo la parte distinto y uno solo puede no coincidir.
  const stairOf = r => `${r.modelId}|${r.product?.name?.match(/:(\d{5,})\b/)?.[1] || r.id}`, grown = b => ({ min: { x: b.min.x - NEARBY, y: b.min.y - NEARBY, z: b.min.z - NEARBY }, max: { x: b.max.x + NEARBY, y: b.max.y + NEARBY, z: b.max.z + NEARBY } });
  const mark = (list, others, flag) => {
    const boxes = others.map(s => grown(s.box));
    for (const pieces of Map.groupBy(list, stairOf).values()) {
      const covered = pieces.reduce((t, r) => t + Math.min(room(r.box), boxes.reduce((u, b) => u + shared(b, r.box), 0)), 0);
      if (covered > pieces.reduce((t, r) => t + room(r.box), 0) / 3) for (const r of pieces) r[flag] = true;
    }
  };
  const drawn = own.filter(r => r.stairs), built = own.filter(r => !r.stairs);
  mark(drawn, built, "repeated");
  mark(built, drawn, "twin");
}

// Las mismas escaleras en los dos modelos, antes de descuentos: { built, drawn (m³), text, elements } o undefined.
function compareStairs(elements) {
  const whole = e => (e.declared > 0 ? e.declared : e.calculated ?? e.measured ?? e.volume) || 0, sum = l => l.reduce((t, e) => t + whole(e), 0), n = v => v.toFixed(2).replace(".", ",");
  const drawn = elements.filter(e => e.excluded === "repeated"), own = elements.filter(e => e.twin && e.kind === "escalera");
  if (!drawn.length) return undefined;
  const a = sum(own), b = sum(drawn);
  return { built: a, drawn: b, elements: [...own, ...drawn], text: `Las mismas escaleras suman ${n(a)} m³ en estructura y ${n(b)} m³ en arquitectura: ${n(Math.abs(a - b))} m³ de diferencia${a > 0 ? ` (${n(100 * Math.abs(a - b) / a)} %)` : ""}. En el total van las de estructura.` };
}

// Cota de cada piso, deducida del modelo: base de verticales, o cara superior de horizontales, o base de lo que haya.
function floorLevels(elements) {
  const levels = new Map();
  for (const [floor, own] of Map.groupBy(elements.filter(e => e.box), e => e.floor)) {
    const standing = own.filter(e => e.kind === "columna" || e.kind === "muro"), flat = own.filter(e => KINDS[e.kind].group.startsWith("3"));
    levels.set(floor, standing.length ? median(standing.map(e => e.box.min.z)) : flat.length ? median(flat.map(e => e.box.max.z)) : median(own.map(e => e.box.min.z)));
  }
  return levels;
}
function floorOrder(elements) {
  const levels = floorLevels(elements), z = f => f === NO_FLOOR ? Infinity : levels.get(f) ?? 1e9;
  return (a, b) => (z(a) - z(b)) || a.localeCompare(b, "es", { numeric: true });
}

function totals(elements) {
  const all = elements.every(e => KINDS[e.kind].noTotal), own = all ? elements : elements.filter(e => !KINDS[e.kind].noTotal);
  const single = new Set(own.map(e => e.kind)).size === 1, sum = f => own.some(e => e[f] !== undefined) ? own.reduce((t, e) => t + (e[f] || 0), 0) : undefined;
  return { count: own.filter(e => !e.inner).length, volume: sum("volume"), form: sum("form"), rough: own.some(e => e.rough), computed: own.some(e => e.computed), areaComputed: own.some(e => e.areaComputed), length: single ? sum("length") : undefined, area: single ? sum("area") : undefined, weight: single ? sum("weight") : undefined };
}

// Parte de una columna que queda dentro del entrepiso, como elemento propio del piso de esa losa.
function jointElement(column, part, index, joint, material) {
  const { modelId, model, id, ifcId } = column, type = `Nudo de ${column.type}`;
  return { modelId, model, id, ifcId, key: `${column.key}|nudo${index}`, cls: "NUDO", type, typeKey: `NUDO|${type}`, name: type, kind: "nudo", derived: true, floor: joint.floor, column, joint, volume: part.volume, volumeSource: "Parte de la columna dentro del entrepiso", computed: true,
    faces: part.faces, form: part.faces.reduce((t, f) => t + f.free, 0), ...material };
}

// La pila va completa y ese concreto se descuenta del dado. Si el dado es más resistente, el tramo de pila que queda dentro lleva su resistencia.
// links: [{ pile, cap, volume, block }] con las claves de los elementos. Devuelve los tramos como elementos propios.
function settleCaps(elements, links) {
  const byKey = new Map(elements.map(e => [e.key, e])), pieces = [], live = links.map(l => ({ ...l, pile: byKey.get(l.pile), cap: byKey.get(l.cap) })).filter(l => KINDS[l.cap.kind].group === KINDS.dado.group && KINDS[l.pile.kind].group === KINDS.dado.group);
  for (const [cap, own] of Map.groupBy(live, l => l.cap)) {
    const inside = own.reduce((t, l) => t + l.volume, 0), before = cap.volume;
    if (!(before > 0)) continue;
    // Si el modelo ya traía el hueco de la pila, no se descuenta otra vez.
    cap.volume = Math.max(0, own[0].block ? Math.min(before, own[0].block - inside) : before - inside);
    cap.discounted = (cap.discounted || 0) + before - cap.volume;
    cap.whole = before;                    // la excavación lo cuenta completo
    cap.assumed = !own[0].block;
  }
  live.forEach(({ pile, cap, volume }, i) => {
    if (!(cap.strength > pile.strength) || !(pile.volume > volume)) return;
    pile.volume -= volume;
    const type = `Tramo dentro del dado, ${pile.type}`, { modelId, model, id, ifcId, floor, kind } = pile, { material, strength, original, source } = cap;
    pieces.push({ modelId, model, id, ifcId, floor, kind, key: `${pile.key}|dado${i}`, cls: "TRAMO", type, typeKey: `TRAMO|${type}`, name: type, derived: true, inner: true, volume, volumeSource: "Parte de la pila dentro del dado", computed: true, material, strength, original, source });
  });
  return pieces;
}

const contrast = e => e.measured ?? e.calculated;

function alerts(elements, overlaps = [], noGeometry = []) {
  const out = [], add = (level, title, help, list) => { if (list.length) out.push({ level, title, help, elements: list }); };
  const concrete = elements.filter(e => KINDS[e.kind].measures.includes("V"));
  const boxVolume = e => e.box ? size(e.box).reduce((a, b) => a * b, 1) : undefined;
  const levels = [...floorLevels(elements.filter(e => e.floor !== NO_FLOOR)).values()];
  const same = new Map();
  for (const e of elements) if (e.box && e.kind !== "refuerzo") {
    const id = [e.kind, ...["x", "y", "z"].flatMap(k => [e.box.min[k], e.box.max[k]].map(v => Math.round(v * 100)))].join();
    same.set(id, [...(same.get(id) || []), e]);
  }
  add("alta", "Sin volumen", "No suman en el total. El IFC no trae volumen y no se pudo calcular con la geometría.", concrete.filter(e => e.volume === undefined));
  add("alta", "Volumen mayor que el espacio que ocupa el elemento", "Es imposible geométricamente: casi siempre es un problema de unidades al exportar.", concrete.filter(e => e.volume > boxVolume(e) * 1.02 + 0.001));
  add("alta", "Posibles duplicados", "Elementos de la misma clase que ocupan exactamente el mismo espacio. Se están sumando todos.", [...same.values()].filter(l => l.length > 1).flat());
  add("alta", "Por clasificar", "No se reconoció qué son y no suman en el total. Asígnales un grupo en la tabla.", elements.filter(e => e.kind === "otro" && !e.excluded));
  const out_ = "Quedaron en «Por clasificar» y no suman. Si alguno sí debe contar, cámbialo de grupo.";
  add("baja", "Elementos que no son de concreto", "Su material o su nombre es de acero, madera, relleno o acabado. Van aparte, por material, y no suman en el concreto. El peso de los de acero es volumen por 7.850 kg/m³.", elements.filter(e => e.excluded === "material"));
  add("media", "Tramos y descansos de escaleras ya contadas", `Revit publica la escalera completa y también sus partes. Se cuenta solo la completa. ${out_}`, elements.filter(e => e.excluded === "part"));
  const stairPair = compareStairs(elements);
  if (stairPair) add(Math.abs(stairPair.built - stairPair.drawn) > 0.05 * stairPair.built ? "alta" : "media", "Revisar escaleras: estructura y arquitectura", `${stairPair.text} Comprueba cuál de los dos modelos está completo, por ejemplo en los descansos.`, stairPair.elements);
  const stairs = elements.filter(e => e.kind === "escalera");
  add("media", "Escaleras en más de un modelo", "No ocupan el mismo sitio, así que se suman todas. Comprueba que no sean las mismas en modelos con distinta ubicación.", new Set(stairs.map(e => e.modelId)).size > 1 ? stairs : []);
  add("media", "Escaleras sin concreto confirmado", "El IFC no dice que sean de concreto y se están sumando. Si no lo son, pásalas a «Por clasificar».", stairs.filter(e => !e.strength && !/CONCRET|HORMIGON/.test(plain(e.material))));
  add("media", "El volumen del IFC no coincide con la geometría", "Difieren más de 2 % entre lo que declara el IFC y lo que se mide en la forma 3D. Revisa vacíos, uniones o parámetros editados.", concrete.filter(e => e.declared > 0 && contrast(e) > 0 && Math.abs(e.declared - contrast(e)) > Math.max(0.02 * e.declared, 0.005)));
  const twice = overlaps.reduce((t, o) => t + o.volume, 0);
  add("alta", "Concreto contado dos veces", `Estos elementos se cruzan y el IFC cuenta el cruce en los dos. Son unos ${twice.toFixed(2).replace(".", ",")} m³ que no se han descontado del total.`, [...new Set(overlaps.flatMap(o => o.pair))]);
  add("baja", "Reconstruido con sus dimensiones", "No se leyó la geometría exacta. La forma se armó con la sección, el volumen y la posición que trae el modelo, y con ella se calcularon la formaleta y los contactos.", elements.filter(e => e.rough && e.rebuilt));
  add("media", "Calculado sin conocer la forma", "Ni la sección ni el volumen permiten armar su forma. El área y la formaleta salen de su superficie, su volumen o su longitud. En losas se descuenta el apoyo en vigas, columnas y muros; en lo demás no se descuentan contactos.", elements.filter(e => e.rough && !e.rebuilt));
  add("media", "Pila descontada del dado sin confirmar", "No se conoce la forma del dado. Se supuso que su volumen incluía el de las pilas.", elements.filter(e => e.assumed));
  add("media", "Volumen calculado con la geometría", "El IFC no lo traía. Se midió la forma 3D y se descontó lo que ya cuentan las pilas, columnas y demás elementos que la atraviesan.", concrete.filter(e => e.computed && !e.hulled && !e.rough));
  add("media", "Volumen calculado con la forma envolvente", "La geometría del IFC viene abierta o defectuosa. Se tomó el sólido regular que la envuelve y se descontó lo que lo atraviesa. Conviene revisar uno a mano.", concrete.filter(e => e.computed && e.hulled));
  const rounded = concrete.filter(e => e.rounded > 0);
  add("baja", "Pilas con el círculo simplificado", `El IFC trae el círculo como un polígono de pocos lados, con menos volumen que el real. Se corrigió con el diámetro: ${rounded.reduce((t, e) => t + e.rounded, 0).toFixed(2).replace(".", ",")} m³ más.`, rounded);
  add("media", "Sin geometría utilizable", "No tienen formaleta, y las caras de otros elementos que los tocan se cuentan como libres.", noGeometry);
  add("media", "Columnas o muros que atraviesan varios pisos", "Todo su volumen quedó en el piso de su base. Conviene partirlos por nivel al exportar.", elements.filter(e => (e.kind === "columna" || e.kind === "muro") && e.box && levels.filter(z => z > e.box.min.z + 1 && z < e.box.max.z - 1).length));
  add("media", NO_MATERIAL, "El IFC no les asocia material. Asígnales la resistencia en la tabla.", concrete.filter(e => e.material === NO_MATERIAL));
  add("media", "Material sin resistencia", "El IFC trae el material, pero no dice el f'c. Asígnalo en la tabla.", concrete.filter(e => e.material !== NO_MATERIAL && !e.strength && !e.steel));
  add("baja", "Resistencia tomada del nombre del tipo", "El material del IFC no la dice. Comprueba que el nombre esté al día.", concrete.filter(e => e.source === "Nombre del tipo"));
  add("baja", "Resistencia asignada a mano", "No viene del IFC.", concrete.filter(e => e.source === "Asignado a mano"));
  add("alta", "La resistencia y el material no coinciden", "La propiedad de resistencia dice un f'c y el nombre del material otro. Se usó la propiedad. Corrígelo en el modelo o asígnalo en la tabla.", concrete.filter(e => e.conflict));
  add("baja", "Piso deducido por la altura", "El modelo no dice a qué piso pertenecen. Se asignaron al nivel más cercano por su cota.", elements.filter(e => e.inferred));
  add("media", NO_FLOOR, "El IFC no los relaciona con un nivel.", elements.filter(e => e.floor === NO_FLOOR));
  add("media", "Pila y campana en un solo elemento", "La pieza se modeló completa y todo su volumen está en un solo grupo. Al abrirla se indica cuánto es fuste; la excavación sí los separa.", elements.filter(e => e.shaft));
  add("media", "Volumen medido por Trimble", "El IFC no traía volumen. Se usó el que Trimble calcula con la forma 3D, que Trimble advierte como informativo.", concrete.filter(e => e.fromGeometry));
  add("media", "Volumen bruto", "No descuenta vacíos ni recortes.", concrete.filter(e => e.gross));
  add("media", "Unidad del volumen sin confirmar", "La propiedad llegó sin unidad; se leyó como m³.", concrete.filter(e => e.unitUnknown && !e.fromGeometry && e.volume !== undefined));
  add("baja", "Longitud medida en el modelo", "El modelo no trae longitud; se midió en su forma.", elements.filter(e => e.lengthFromBox || e.lengthFromShape));
  return out;
}

if (typeof module !== "undefined") module.exports = { plain, words, isFloor, inferFloors, markStairs, compareStairs, jointElement, settleCaps, sectionOf, isStair, floorLevels, strengthOf, materialOf, contrast, classify, measure, totals, alerts, floorOrder, KINDS, NO_FLOOR, NOT_PHYSICAL, toNumber };
