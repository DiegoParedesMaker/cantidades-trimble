"use strict";
// Partidas: lo que se cobra. Cada capa de un elemento es una línea aparte, sin importar si se modeló como muro, suelo o mueble.
const CL = {
  mamposteria: ["Mampostería", "m2"], concreto: ["Muros y losas de concreto", "m2"], liviano: ["Drywall, superboard y livianos", "m2"], revoque: ["Revoques", "m2"], estuco: ["Estuco y masilla", "m2"], pintura: ["Pintura", "m2"],
  enchape: ["Enchapes y revestimientos", "m2"], guardaescoba: ["Zócalos y guardaescobas", "m"], impermeabilizacion: ["Impermeabilización", "m2"], mortero: ["Morteros", "m2"], piso: ["Pisos", "m2"], jardin: ["Jardinería", "m2"], cielo: ["Cielos", "m2"], cubierta: ["Cubiertas", "m2"],
  puerta: ["Puertas", "und"], cabina: ["Cabinas y divisiones de vidrio", "m2"], ventana: ["Ventanería", "m2"], vano: ["Vanos sin puerta", "und"], baranda: ["Barandas y pasamanos", "m"], cerramiento: ["Cerramientos y mallas", "m"],
  remate: ["Lagrimales, dilataciones y remates", "m"], drenaje: ["Cárcamos y canaletas", "m"], demarcacion: ["Demarcación de piso", "m"],
  meson: ["Mesones", "m"], mueble: ["Muebles", "und"], aparato: ["Aparatos y equipos", "und"], espejo: ["Espejos", "m2"], accesorio: ["Accesorios", "und"]
};
const UNITS = { m2: "Área, m²", m: "Longitud, m", per: "Perímetro, m", und: "Unidades", m3: "Volumen, m³", anc: "Anclajes, und", dov: "Dovelas, m" }, SYMBOL = { und: "und", m: "m", m2: "m²", m3: "m³", per: "m", anc: "und", dov: "m" };

// La estructura metálica y la cámara de aire van incluidas en su actividad: no son otra partida.
const FRAME = /ESTRUCTURA MET|ESTRUCTURA PORTANTE|ESTRUCTURAL DW|PERFILES DE|CAMARA DE AIRE|^AIRE?$|OMEGAS|CANAL.*PARAL/;
const LIGHTWALL = /SUPERBOARD|DRYWALL|FIBROCEM|YESO CARTON|DURLOCK|\bDW\b/;
const FACING = /ENCHAPE|PORCELAN|CERAMIC|AZULEJO|MOSAICO|PIEDRA|PIZARRA|MARMOL|GRANITO|\bSTO\b|MELAMINA|MADERA|CHAPILLA|LISTON|ENTABLILLADO|LAMINA|MICROCEMENTO|ESPEJO/;
function classOf(kind, type, material) {
  const n = words(type), m = words(material), both = `${n} ${m}`;
  if (kind === "puerta") return /^VANO\b/.test(n) ? "vano" : /CABINA/.test(n) ? "cabina" : "puerta";
  if (/^(ventana|fachada|perfil)$/.test(kind)) return /CABINA/.test(n) ? "cabina" : /^(PUERTA|P)\b/.test(n) ? "puerta" : "ventana";
  if (kind === "mobiliario") return "mueble";
  if (/^(meson|aparato|baranda|guardaescoba|impermeabilizacion|cerramiento|remate|drenaje|demarcacion|espejo|accesorio)$/.test(kind)) return kind;
  if (/IMPERMEAB|\bMANTO\b|MEMBRANA/.test(m)) return "impermeabilizacion";
  if (/GRAMA|CESPED|TIERRA|VEGETA|SUSTRATO|JARDINERA|PAISAJISMO/.test(m)) return "jardin";
  if (/MASILLA/.test(m)) return "estuco";
  if (kind === "cielo") return "cielo";
  if (LIGHTWALL.test(m)) return "liviano";
  if (/ESTUCO/.test(m)) return "estuco";
  if (/REVOQUE|PANETE|PUENTE ADHER/.test(m)) return "revoque";
  if (/PINTURA|PAINT|EPOX|KORAZA/.test(m)) return kind === "piso" ? "piso" : "pintura";
  if (/MORTERO|ALISTADO/.test(m)) return "mortero";
  if (kind === "cubierta") return "cubierta";
  if (/CONCRET|HORMIGON/.test(m) && !/BLOQUE|LADRILLO/.test(both)) return "concreto";
  if (kind === "piso") return "piso";
  // En un muro de una sola pieza, el enchape es una capa más.
  return !FACING.test(m) && (kind === "muro" || /LADRILLO|BLOQUE/.test(both)) ? "mamposteria" : "enchape";
}

// Regla de Diego: un anclaje en tramos de menos de 1,20 m; en los demás, uno cada 1,20 m redondeando hacia arriba.
const dowels = length => length > 0 ? Math.max(1, Math.ceil(length / 1.2 - 1e-6)) : 0;
const FAMILY = /^(MURO BASICO|BASIC WALL|MURO CORTINA|CURTAIN WALL|SUELO|FLOOR|TECHO COMPUESTO|COMPOUND CEILING|BARANDILLA|RAILING|CUBIERTA BASICA|BASIC ROOF)\s*:/;
const bare = s => { const m = plain(s).match(FAMILY); return m && s.length > m[0].length ? s.slice(m[0].length).trim() : s; };
const shortType = e => bare(named(e)), named = e => { const s = typeName({ name: e.parent }) || ""; return e.parent && /^(fachada|perfil)$/.test(e.kind) && s ? s : e.type; };

// Una línea por capa. f: parte del elemento que corresponde a ese piso o espacio.
function linesOf(portions) {
  return portions.filter(p => !AK[p.e.kind].out).flatMap(p => {
    const { e, f } = p, type = shortType(e), listed = !e.layers.length && e.names?.length > 1 && /^(muro|recubrimiento|piso|cielo|cubierta)$/.test(e.kind),   // un piso con pendiente trae sus materiales sin espesor
      every = listed ? e.names.map(name => ({ name, t: 0 })) : [...e.layers, ...e.membranes || []], shown = every.filter(l => !FRAME.test(plain(l.name))), coats = shown.length ? shown : every, list = coats.length > 1 ? coats.map(l => ({ name: blank(l.name) ? NO_MATERIAL : cleanName(l.name), t: l.t })) : [{ name: coats.length === 1 && !blank(coats[0].name) ? cleanName(coats[0].name) : e.material, t: e.thickness || 0 }];
    const per = e.perimeter ?? (e.kind === "puerta" ? 2 * e.height + e.width : e.kind === "ventana" ? 2 * (e.height + e.width) : undefined), of = v => v > 0 ? v * f : 0;
    return list.map(l => {
      const clase = classOf(e.kind, type, l.name), wall = clase === "mamposteria", n = wall ? dowels(e.length) : 0;
      return { ...p, clase, type, material: l.name, t: l.t, m: of(e.kind === "mobiliario" ? e.width : e.length), m2: of(/^(baranda|cerramiento)$/.test(e.kind) ? e.length * e.height : e.area), m3: coats.length > 1 ? of(e.area * l.t) : of(e.volume), per: of(per), anc: n * f, dov: n * (e.height || 0) * f };
    });
  });
}
const amount = (lines, unit) => unit === "und" ? new Set(lines.map(l => l.e.parent && /^(fachada|perfil)$/.test(l.e.kind) ? l.e.parent : l.e.key)).size : lines.reduce((t, l) => t + (l[unit] || 0), 0);
// Metros lineales de una clase: su longitud o, en pisos, cielos, puertas y ventanas, su perímetro.
const linear = lines => amount(lines, "m") > 0 ? "m" : "per";
const checkOf = (l, unit) => !(l[unit] > 0) ? "sin medida" : l.e.checks[unit]?.status ?? "calculada";
// Qué tan confiable es el área y la longitud de un grupo. odd: los elementos que hay que mirar.
function verdict(lines, wanted) {
  const odd = new Set(), has = wanted.filter(u => amount(lines, u) > 0), short = { m2: "área", m: "longitud", per: "perímetro" };
  if (!has.length) return { text: "", odd: [] };
  const parts = has.map(u => {
    const at = new Map(); for (const l of lines) { const s = checkOf(l, u); if (!at.has(s)) at.set(s, new Set()); at.get(s).add(l.e); if (/^(difiere|estimada|sin medida)$/.test(s)) odd.add(l.e); }
    const n = s => at.get(s)?.size || 0, out = [];
    if (n("difiere")) out.push(`${n("difiere")} no ${n("difiere") === 1 ? "cuadra" : "cuadran"}: el modelo suma ${lines.reduce((t, l) => t + (checkOf(l, u) === "difiere" ? l.e.checks[u].declared * l.f : 0), 0).toFixed(2).replace(".", ",")} y la forma ${lines.reduce((t, l) => t + (checkOf(l, u) === "difiere" ? l.e.checks[u].shape * l.f : 0), 0).toFixed(2).replace(".", ",")} ${SYMBOL[u]}`);
    if (n("sin medida")) out.push(`${n("sin medida")} sin medida`);
    if (n("estimada")) out.push(`${n("estimada")} ${n("estimada") === 1 ? "estimada" : "estimadas"}`);
    if (n("calculada")) out.push(at.size === 1 ? "calculada" : `${n("calculada")} ${n("calculada") === 1 ? "calculada" : "calculadas"}`);
    if (!out.length) out.push(n("dato") ? n("igual") ? `verificada en ${n("igual")}, solo dato en ${n("dato")}` : "solo dato del modelo" : "verificada");
    return [short[u], out.join("; ")];
  });
  if (parts.length === 2 && parts[0][1] === parts[1][1] && !/\d/.test(parts[0][1])) return { text: `Área y ${parts[1][0]}: ${parts[0][1]}`, odd: [...odd] };
  return { text: parts.map(([u, t]) => `${u[0].toUpperCase()}${u.slice(1)}: ${t}`).join(". "), odd: [...odd] };
}
const conceptKey = l => `${l.clase}|${words(l.type)}|${words(l.material)}`;
