"use strict";
// Partidas: lo que se cobra. Cada capa de un elemento es una línea aparte, sin importar si se modeló como muro, suelo o mueble.
const CL = {
  mamposteria: ["Mampostería", "m2"], concreto: ["Muros y losas de concreto", "m2"], liviano: ["Drywall, superboard y livianos", "m2"], revoque: ["Revoques", "m2"], estuco: ["Estuco", "m2"], pintura: ["Pintura", "m2"],
  enchape: ["Enchapes y revestimientos", "m2"], guardaescoba: ["Guardaescobas", "m"], impermeabilizacion: ["Impermeabilización", "m2"], mortero: ["Morteros", "m2"], piso: ["Pisos", "m2"], jardin: ["Jardinería", "m2"], cielo: ["Cielos", "m2"], cubierta: ["Cubiertas", "m2"],
  puerta: ["Puertas", "und"], cabina: ["Cabinas y divisiones de vidrio", "m2"], ventana: ["Ventanería", "m2"], vano: ["Vanos sin puerta", "und"], baranda: ["Barandas y pasamanos", "m"],
  meson: ["Mesones", "m"], mueble: ["Muebles", "und"], aparato: ["Aparatos y equipos", "und"]
};
const UNITS = { und: "Unidades", m: "Longitud, m", m2: "Área, m²", m3: "Volumen, m³", per: "Perímetro, m", anc: "Anclajes, und", dov: "Dovelas, m" }, SYMBOL = { und: "und", m: "m", m2: "m²", m3: "m³", per: "m", anc: "und", dov: "m" };

const LIGHTWALL = /SUPERBOARD|DRYWALL|FIBROCEM|YESO CARTON|DURLOCK|\bDW\b/;
const FACING = /ENCHAPE|PORCELAN|CERAMIC|AZULEJO|MOSAICO|PIEDRA|PIZARRA|MARMOL|GRANITO|\bSTO\b|MELAMINA|MADERA|CHAPILLA|LISTON|ENTABLILLADO|LAMINA|MICROCEMENTO|ESPEJO/;
function classOf(kind, type, material) {
  const n = words(type), m = words(material), both = `${n} ${m}`;
  if (kind === "puerta") return /^VANO\b/.test(n) ? "vano" : /CABINA/.test(n) ? "cabina" : "puerta";
  if (/^(ventana|fachada|perfil)$/.test(kind)) return /CABINA/.test(n) ? "cabina" : /^(PUERTA|P)\b/.test(n) ? "puerta" : "ventana";
  if (kind === "mobiliario") return "mueble";
  if (/^(meson|aparato|baranda|guardaescoba)$/.test(kind)) return kind;
  if (/IMPERMEAB|\bMANTO\b|MEMBRANA/.test(m)) return "impermeabilizacion";
  if (/GRAMA|CESPED|TIERRA|VEGETA|SUSTRATO|JARDINERA|PAISAJISMO/.test(m)) return "jardin";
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
const shortType = e => { const s = typeName({ name: e.parent }) || ""; return e.parent && /^(fachada|perfil)$/.test(e.kind) && s ? s : e.type; };

// Una línea por capa. f: parte del elemento que corresponde a ese piso o espacio.
function linesOf(portions) {
  return portions.filter(p => !AK[p.e.kind].out).flatMap(p => {
    const { e, f } = p, type = shortType(e), coats = [...e.layers, ...e.membranes || []], list = coats.length > 1 ? coats.map(l => ({ name: blank(l.name) ? NO_MATERIAL : cleanName(l.name), t: l.t })) : [{ name: e.material, t: e.thickness || 0 }];
    const per = e.perimeter ?? (e.kind === "puerta" ? 2 * e.height + e.width : e.kind === "ventana" ? 2 * (e.height + e.width) : undefined), of = v => v > 0 ? v * f : 0;
    return list.map(l => {
      const clase = classOf(e.kind, type, l.name), wall = clase === "mamposteria", n = wall ? dowels(e.length) : 0;
      return { ...p, clase, type, material: l.name, t: l.t, m: of(e.kind === "mobiliario" ? e.width : e.length), m2: of(e.kind === "baranda" ? e.length * e.height : e.area), m3: coats.length > 1 ? of(e.area * l.t) : of(e.volume), per: of(per), anc: n * f, dov: n * (e.height || 0) * f };
    });
  });
}
const amount = (lines, unit) => unit === "und" ? new Set(lines.map(l => l.e.parent && /^(fachada|perfil)$/.test(l.e.kind) ? l.e.parent : l.e.key)).size : lines.reduce((t, l) => t + (l[unit] || 0), 0);
const conceptKey = l => `${l.clase}|${words(l.type)}|${words(l.material)}`;
