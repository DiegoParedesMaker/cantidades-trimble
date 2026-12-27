"use strict";
// Lee del IFC lo que el visor no entrega: sistema, clase del tipo, material, niveles y forma de cada tramo. Usa ../arquitectura/lector.js.
const RUN = /^IFC(FLOWSEGMENT|PIPESEGMENT|DUCTSEGMENT|CABLE\w*SEGMENT|BUILDINGELEMENTPROXY|COVERING)/, MOST_TRIANGLES = 20000;

// wanted: Map(GUID largo o «tag:id» → clave del elemento). classOf: clave → clase IFC.
function readNets(api, bytes, wanted, classOf, codes) {
  const id = api.OpenModel(bytes, { COORDINATE_TO_ORIGIN: false, CIRCLE_SEGMENTS: 24 });
  if (id < 0) throw new Error("no se pudo abrir como IFC");
  const info = new Map(), keyOf = new Map(), line = n => api.GetLine(id, n), lines = code => { const v = code ? api.GetLineIDsWithType(id, code) : null; return v ? Array.from({ length: v.size() }, (_, i) => line(v.get(i))) : []; };
  const keyAt = n => { if (!keyOf.has(n)) { const l = line(n); keyOf.set(n, wanted.get(longGuid(val(l?.GlobalId) ?? "")) ?? wanted.get(`tag:${val(l?.Tag)}`)); } return keyOf.get(n); };
  const at = key => { if (!info.has(key)) info.set(key, {}); return info.get(key); };
  const classAt = l => plain(api.GetNameFromTypeCode(l.type));
  try {
    const unit = lengthFactor(api, id, codes);
    api.StreamAllMeshes(id, flat => {
      const key = keyAt(flat.expressID);
      if (!key) return;
      const run = RUN.test(plain(classOf(key))), t = [], min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
      placed(api, id, flat, (...p) => { for (const q of p) for (let k = 0; k < 3; k++) { if (q[k] < min[k]) min[k] = q[k]; if (q[k] > max[k]) max[k] = q[k]; } if (run && t.length <= MOST_TRIANGLES * 9) t.push(...p[0], ...p[1], ...p[2]); });
      if (max[0] < min[0]) return;
      at(key).box = { min, max };
      if (run && t.length <= MOST_TRIANGLES * 9) at(key).shape = segmentShape(t);
    });

    const materials = new Map();
    for (const r of lines(codes.IFCRELASSOCIATESMATERIAL)) { const names = [...new Set(materialNames(api, id, r.RelatingMaterial?.value && line(r.RelatingMaterial.value)))]; for (const o of r.RelatedObjects || []) materials.set(o.value, names); }
    for (const r of lines(codes.IFCRELDEFINESBYTYPE)) {
      const type = r.RelatingType?.value && line(r.RelatingType.value);
      if (!type) continue;
      const cls = classAt(type).replace(/TYPE$/, ""), code = val(type.PredefinedType) || "", name = val(type.Name) || "", made = materials.get(type.expressID);
      for (const o of r.RelatedObjects || []) { const key = keyAt(o.value); if (key) Object.assign(at(key), { cls, code: plain(code), typeName: name }, made && { names: made }); }
    }
    for (const [n, names] of materials) { const key = keyAt(n); if (key) at(key).names = names; }

    // Sistemas de tuberías, ductos y circuitos. Lo asignado al puerto no se busca.
    const systems = new Map();
    for (const code of ["IFCSYSTEM", "IFCDISTRIBUTIONSYSTEM", "IFCDISTRIBUTIONCIRCUIT", "IFCELECTRICALCIRCUIT"].map(c => codes[c])) for (const l of lines(code)) systems.set(l.expressID, { name: val(l.LongName) || val(l.Name) || "", type: [val(l.ObjectType), val(l.PredefinedType)].find(s => s && !/^(NOTDEFINED|USERDEFINED)$/.test(s)) || "" });
    if (systems.size) for (const r of lines(codes.IFCRELASSIGNSTOGROUP)) { const s = systems.get(r.RelatingGroup?.value); if (s) for (const o of r.RelatedObjects || []) { const key = keyAt(o.value); if (key) (at(key).systems ||= []).push(s); } }
    for (const r of lines(codes.IFCRELAGGREGATES)) { const whole = keyAt(r.RelatingObject?.value); if (whole && (r.RelatedObjects || []).some(o => keyAt(o.value))) at(whole).container = true; }

    // Cota de cada nivel: suma de sus ubicaciones hasta el origen, igual que la forma.
    const height = h => { const p = h?.value && line(h.value); if (!p) return 0; const own = p.RelativePlacement?.value && line(p.RelativePlacement.value), point = own?.Location?.value && line(own.Location.value); return (Number(val(point?.Coordinates?.[2])) || 0) + height(p.PlacementRelTo); };
    const levels = lines(codes.IFCBUILDINGSTOREY).filter(l => isFloor(val(l.Name))).map(l => ({ name: val(l.Name), z: (l.ObjectPlacement ? height(l.ObjectPlacement) : Number(val(l.Elevation)) || 0) * unit }));
    return { info, levels, systems: systems.size };
  } finally { api.CloseModel(id); }
}
