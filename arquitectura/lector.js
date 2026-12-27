"use strict";
// Lee del IFC lo que el visor no entrega: capas con espesor, medidas de puertas, vanos, espacios, zonas y formas.
const LIGHT = /^IFC(DOOR|WINDOW|PLATE|MEMBER|CURTAINWALL|RAILING)/, BOXED = /^IFC(FURNI|SYSTEMFURNI|SANITARY|FLOW|ELECTRIC|LIGHT|TRANSPORT|WASTE)/;

function placed(api, id, flat, triangle) {
  for (let g = 0; g < flat.geometries.size(); g++) {
    const part = flat.geometries.get(g), f = part.flatTransformation, geometry = api.GetGeometry(id, part.geometryExpressID);
    const v = api.GetVertexArray(geometry.GetVertexData(), geometry.GetVertexDataSize()), index = api.GetIndexArray(geometry.GetIndexData(), geometry.GetIndexDataSize());
    const mirrored = f[0] * (f[5] * f[10] - f[6] * f[9]) - f[4] * (f[1] * f[10] - f[2] * f[9]) + f[8] * (f[1] * f[6] - f[2] * f[5]) < 0;
    const at = i => { const p = index[i] * 6, x = v[p], y = v[p + 1], z = v[p + 2]; return [f[0] * x + f[4] * y + f[8] * z + f[12], -(f[2] * x + f[6] * y + f[10] * z + f[14]), f[1] * x + f[5] * y + f[9] * z + f[13]]; };
    for (let i = 0; i < index.length; i += 3) triangle(at(i), at(i + (mirrored ? 2 : 1)), at(i + (mirrored ? 1 : 2)), index.length / 3);
    geometry.delete?.();
  }
}

// Huella en planta: un punto cada 4 cm con su cota más alta.
const STEP = 0.04;
function lightShape(boxed) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity], plan = new Map();
  const dot = (x, y, z) => { const id = Math.round(x / STEP) * 4194304 + Math.round(y / STEP), old = plan.get(id); if (!old || z > old[2]) plan.set(id, [x, y, z]); };
  return {
    add(...t) {
      for (const p of t) for (let k = 0; k < 3; k++) { if (p[k] < min[k]) min[k] = p[k]; if (p[k] > max[k]) max[k] = p[k]; }
      if (boxed) return;
      const [a, b, c] = t, long = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]), n = Math.min(400, Math.max(1, Math.ceil(Math.max(long(a, b), long(b, c), long(a, c)) / STEP)));
      // Triángulo angosto en planta: basta recorrer sus lados.
      for (const [p, q] of [[a, b], [b, c], [a, c]]) for (let i = 0; i <= n; i++) { const s = i / n; dot(p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1]), p[2] + s * (q[2] - p[2])); }
    },
    done: () => max[0] >= min[0] ? { min, max, plan: [...plan.values()] } : undefined
  };
}

// «Model Group:APTO TIPO 1:12345» → «APTO TIPO 1».
const groupName = s => String(s || "Grupo sin nombre").replace(/^(model group|grupos? de modelo|grupo modelo|attached detail group)\s*:\s*/i, "").replace(/:\d+$/, "").replace(/\s*\((members excluded|miembros excluidos)\)/i, "").trim();
const val = v => v && typeof v === "object" && "value" in v ? v.value : v;

function lengthFactor(api, id, codes) {
  const lines = api.GetLineIDsWithType(id, codes.IFCUNITASSIGNMENT);
  for (let i = 0; i < lines.size(); i++) for (const h of api.GetLine(id, lines.get(i)).Units || []) {
    const u = h.value && api.GetLine(id, h.value);
    if (val(u?.UnitType) !== "LENGTHUNIT") continue;
    if (u.ConversionFactor) { const c = api.GetLine(id, u.ConversionFactor.value); return Number(val(c.ValueComponent)) || 1; }
    return { MILLI: 0.001, CENTI: 0.01, DECI: 0.1 }[val(u.Prefix)] || 1;
  }
  return 1;
}

// wanted: Map(GUID largo o «tag:id» → clave del elemento). classOf: clave → clase IFC.
function readArq(api, bytes, wanted, classOf, codes) {
  const id = api.OpenModel(bytes, { COORDINATE_TO_ORIGIN: false, CIRCLE_SEGMENTS: 32 });
  if (id < 0) throw new Error("no se pudo abrir como IFC");
  const info = new Map(), spaces = [], groups = [], keyOf = new Map();
  const line = n => api.GetLine(id, n), lines = code => { const v = code ? api.GetLineIDsWithType(id, code) : null; return v ? Array.from({ length: v.size() }, (_, i) => line(v.get(i))) : []; };
  const keyAt = n => { if (!keyOf.has(n)) { const l = line(n); keyOf.set(n, wanted.get(longGuid(val(l?.GlobalId) ?? "")) ?? wanted.get(`tag:${val(l?.Tag)}`)); } return keyOf.get(n); };
  const at = key => { if (!info.has(key)) info.set(key, {}); return info.get(key); };
  try {
    const unit = lengthFactor(api, id, codes);
    api.StreamAllMeshes(id, flat => {
      const key = keyAt(flat.expressID);
      if (!key) return;
      const cls = plain(classOf(key));
      if (cls.startsWith("IFCRAILING")) {   // zócalos, cárcamos y mesones se modelan como baranda y necesitan su cara superior
        const s = lightShape(false), t = []; placed(api, id, flat, (a, b, c, size) => { s.add(a, b, c); if (size <= 5000 && t.length < 180000) t.push(...a, ...b, ...c); });   // las piezas muy detalladas, como un lavaplatos, no forman el mesón
        at(key).light = s.done(); if (t.length && t.length < 180000) at(key).mesh = makeMesh(Float64Array.from(t)); return;
      }
      if (LIGHT.test(cls) || BOXED.test(cls)) { const s = lightShape(BOXED.test(cls)); placed(api, id, flat, s.add); at(key).light = s.done(); return; }
      const t = []; placed(api, id, flat, (a, b, c) => t.push(...a, ...b, ...c));
      if (t.length) at(key).mesh = makeMesh(Float64Array.from(t));
    });
    const byId = new Map();
    if (codes.IFCSPACE) api.StreamAllMeshesWithTypes(id, [codes.IFCSPACE], flat => {
      const t = [], l = line(flat.expressID); placed(api, id, flat, (a, b, c) => t.push(...a, ...b, ...c));
      if (t.length) { const s = { id: flat.expressID, number: val(l.Name) || "", long: val(l.LongName) || "", type: val(l.ObjectType) || "", mesh: makeMesh(Float64Array.from(t)), properties: [], zones: [] }; spaces.push(s); byId.set(s.id, s); }
    });
    const count = codes.IFCSPACE ? api.GetLineIDsWithType(id, codes.IFCSPACE).size() : 0;

    // Materiales: capas con espesor donde las hay; si no, solo los nombres. Lo propio del elemento manda sobre lo de su tipo.
    const materials = new Map();
    const layersAt = m => { const set = m?.ForLayerSet ? line(m.ForLayerSet.value) : m; return set?.MaterialLayers?.map(h => { const l = line(h.value), own = l.Material?.value && line(l.Material.value); return { name: val(own?.Name) || "", t: (Number(val(l.LayerThickness)) || 0) * unit }; }); };
    for (const rel of lines(codes.IFCRELASSOCIATESMATERIAL)) {
      const m = rel.RelatingMaterial?.value && line(rel.RelatingMaterial.value), own = { layers: layersAt(m), names: [...new Set(materialNames(api, id, m))] };
      for (const o of rel.RelatedObjects || []) materials.set(o.value, own);
    }
    for (const rel of lines(codes.IFCRELDEFINESBYTYPE)) { const own = materials.get(rel.RelatingType?.value); if (own) for (const o of rel.RelatedObjects || []) if (!materials.has(o.value)) materials.set(o.value, own); }
    for (const [n, own] of materials) { const key = keyAt(n); if (key) Object.assign(at(key), own); }

    for (const [n, key] of keyOf) if (key) at(key).line = n;   // para poder corregir el archivo

    const sizeAt = n => { const l = line(n), w = Number(val(l.OverallWidth)) * unit, h = Number(val(l.OverallHeight)) * unit; return w > 0 && h > 0 ? { w, h } : undefined; };
    for (const code of [codes.IFCDOOR, codes.IFCDOORSTANDARDCASE, codes.IFCWINDOW, codes.IFCWINDOWSTANDARDCASE]) for (const l of lines(code)) { const key = keyAt(l.expressID); if (key) at(key).size = sizeAt(l.expressID); }
    const host = new Map(lines(codes.IFCRELVOIDSELEMENT).map(r => [r.RelatedOpeningElement?.value, r.RelatingBuildingElement?.value]));
    for (const r of lines(codes.IFCRELFILLSELEMENT)) {
      const wall = host.get(r.RelatingOpeningElement?.value), key = wall && keyAt(wall), s = key && sizeAt(r.RelatedBuildingElement.value);
      if (s) at(key).openings = (at(key).openings || 0) + s.w * s.h;
    }
    // Conjuntos: la fachada flotante, la escalera o la cubierta se cuentan por sus piezas.
    for (const r of lines(codes.IFCRELAGGREGATES)) {
      const whole = keyAt(r.RelatingObject?.value);
      if (!whole) continue;
      const parts = (r.RelatedObjects || []).map(o => keyAt(o.value)).filter(Boolean);
      if (parts.length) at(whole).container = true;
      for (const p of parts) at(p).parent = val(line(r.RelatingObject.value).Name) || "Conjunto";
    }
    // Grupos de modelo de Revit: llegan como IfcGroup, con sus elementos y sus subgrupos.
    if (codes.IFCGROUP) {
      const parents = new Map(), byLine = new Map(), read = codes.IFCRELASSIGNSTOGROUP ? lines(codes.IFCRELASSIGNSTOGROUP) : [];
      for (const l of lines(codes.IFCGROUP)) { const name = groupName(val(l.Name) || val(l.ObjectType)); byLine.set(l.expressID, { id: `${val(l.GlobalId)}`, name, count: 0 }); }
      for (const r of read) { const g = byLine.get(r.RelatingGroup?.value); if (g) for (const o of r.RelatedObjects || []) { if (!parents.has(o.value)) parents.set(o.value, new Set()); parents.get(o.value).add(r.RelatingGroup.value); } }
      const above = (n, seen = new Set()) => { for (const p of parents.get(n) || []) if (!seen.has(p)) { seen.add(p); above(p, seen); } return seen; };
      for (const n of parents.keys()) { const key = !byLine.has(n) && keyAt(n); if (key) { at(key).groups = [...above(n)].map(p => byLine.get(p)); for (const g of at(key).groups) g.count++; } }
      groups.push(...byLine.values());
    }
    if (spaces.length) {
      for (const r of lines(codes.IFCRELASSIGNSTOGROUP)) { const own = (r.RelatedObjects || []).map(o => byId.get(o.value)).filter(Boolean); if (own.length) { const g = line(r.RelatingGroup.value); own.forEach(s => s.zones.push([val(g.Name), val(g.LongName)].filter(Boolean).join(" "))); } }
      for (const r of lines(codes.IFCRELDEFINESBYPROPERTIES)) {
        const own = (r.RelatedObjects || []).map(o => byId.get(o.value)).filter(Boolean);
        if (!own.length) continue;
        const set = line([r.RelatingPropertyDefinition].flat()[0].value);
        const properties = (set.HasProperties || []).map(h => line(h.value)).map(p => ({ name: val(p.Name), value: val(p.NominalValue) }));
        own.forEach(s => s.properties.push({ name: val(set.Name), properties }));
      }
    }
    return { info, spaces, groups, spaceCount: count };
  } finally { api.CloseModel(id); }
}
