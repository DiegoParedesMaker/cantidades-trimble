// DWG -> textos, trazos, arcos y círculos en coordenadas del modelo, con los bloques ya expandidos. Parte de ../despiece/dwg.js, que no trae arcos; se copió para no tocar ese aplicativo.
const texto = s => String(s ?? "")
  .replace(/\\U\+([0-9A-Fa-f]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)))
  .replace(/\\S([^;]*?)[#/^]([^;]*);/g, (_, a, b) => b.trim() ? `${a}/${b}` : a)      // fracción apilada
  .replace(/\\P|\\N|\\X|\r?\n/g, "\n").replace(/\\~/g, " ")
  .replace(/\\[ACHWTQfFp][^;]*;|\\[LlOoKk]/g, "").replace(/\\([\\{}])/g, "$1").replace(/[{}]/g, "")
  .replace(/%%[cC]/g, "Ø").replace(/%%[dD]/g, "°").replace(/%%[pP]/g, "±").replace(/%%[uUoOkK]/g, "").trim();

export function aplanar(db) {
  const bloques = new Map(db.tables.BLOCK_RECORD.entries.map(b => [b.name, b]));
  const ocultas = new Set((db.tables.LAYER?.entries || []).filter(l => l.off || l.frozen).map(l => l.name));
  const sal = { textos: [], lineas: [], cotas: [], circulos: [], arcos: [], unidad: db.header?.INSUNITS ?? 0, sinLeer: {} };
  const num = v => Math.round(v * 1e4) / 1e4;

  const recorrer = (ents, m, nivel, capa0) => {
    const [a, b, c, d, e, f] = m, P = p => [num(a * p.x + c * p.y + e), num(b * p.x + d * p.y + f)];
    const esc = Math.hypot(a, b), giro = Math.atan2(b, a), espejo = a * d - b * c < 0;
    const linea = (p, q, capa) => sal.lineas.push([...P(p), ...P(q), capa]);
    const arco = (p, q, capa) => {                                // tramo curvo de una polilínea
      const b = p.bulge / 2, m = { x: (p.x + q.x) / 2 + (q.y - p.y) * b, y: (p.y + q.y) / 2 - (q.x - p.x) * b };
      sal.arcos.push([...P(p), ...P(m), ...P(q), capa]);
    };
    const poli = (v, cerrada, capa) => { v.forEach((p, i) => { const q = v[i + 1] || (cerrada && v[0]); if (p.bulge && q) arco(p, q, capa); }); for (let i = 1; i < v.length; i++) linea(v[i - 1], v[i], capa); if (cerrada && v.length > 2) linea(v[v.length - 1], v[0], capa); };
    const rotulo = (s, p, h, r, capa) => {
      s = texto(s);
      const g = ((espejo ? giro - (r || 0) : giro + (r || 0)) * 180 / Math.PI % 360 + 360) % 360;
      if (s && p) sal.textos.push([s, ...P(p), num(h * esc), num(g), capa]);
    };
    for (const o of ents) {
      const capa = o.layer === "0" && capa0 ? capa0 : o.layer;      // en la capa 0 hereda la del bloque
      if (o.isVisible === false || ocultas.has(o.layer)) continue;
      switch (o.type) {
        case "TEXT": rotulo(o.text, (o.halign || o.valign) && o.endPoint || o.startPoint, o.textHeight, o.rotation, capa); break;
        case "ATTRIB": rotulo(o.text?.text ?? o.text, o.startPoint || o.text?.startPoint, o.textHeight ?? o.text?.textHeight ?? 0, o.rotation ?? o.text?.rotation, capa); break;
        case "MTEXT": rotulo(o.text, o.insertionPoint, o.textHeight, o.direction ? Math.atan2(o.direction.y, o.direction.x) : o.rotation, capa); break;
        case "MULTILEADER": { const t = o.textContent; if (t?.text) rotulo(t.text, t.anchorPoint || t.textAnchor || o.contentBasePosition, o.textHeight || t.height || 0, 0, capa); break; }
        case "LINE": linea(o.startPoint, o.endPoint, capa); break;
        case "LWPOLYLINE": case "POLYLINE2D": case "POLYLINE": poli(o.vertices || [], o.flag & 1 || o.flag & 512 && o.type === "LWPOLYLINE", capa); break;
        case "CIRCLE": sal.circulos.push([...P(o.center), num(o.radius * esc), capa]); break;
        case "DIMENSION":
          if (o.subDefinitionPoint1 && o.subDefinitionPoint2)
            sal.cotas.push([...P(o.subDefinitionPoint1), ...P(o.subDefinitionPoint2), ...P(o.definitionPoint), num(o.measurement * esc), texto(o.text), capa]);
          break;
        case "INSERT": {
          const q = bloques.get(o.name);
          for (const t of o.attribs || []) recorrer([t], m, nivel + 1, capa);
          if (!q || nivel > 6) break;
          const co = Math.cos(o.rotation || 0), s = Math.sin(o.rotation || 0), kx = o.xScale || 1, ky = o.yScale || 1, bp = q.basePoint || { x: 0, y: 0 };
          for (let i = 0; i < Math.min(o.columnCount || 1, 200); i++) for (let j = 0; j < Math.min(o.rowCount || 1, 200); j++) {
            const ix = i * (o.columnSpacing || 0) - 0, jy = j * (o.rowSpacing || 0);
            const x = o.insertionPoint.x + co * ix - s * jy, y = o.insertionPoint.y + s * ix + co * jy;
            const n = [co * kx, s * kx, -s * ky, co * ky, 0, 0];
            n[4] = x - n[0] * bp.x - n[2] * bp.y; n[5] = y - n[1] * bp.x - n[3] * bp.y;
            recorrer(q.entities, [a * n[0] + c * n[1], b * n[0] + d * n[1], a * n[2] + c * n[3], b * n[2] + d * n[3], a * n[4] + c * n[5] + e, b * n[4] + d * n[5] + f], nivel + 1, capa);
          }
          break;
        }
        case "ARC": {                                             // dos extremos y el punto medio: así sirve también en un bloque espejado
          const pt = g => P({ x: o.center.x + o.radius * Math.cos(g), y: o.center.y + o.radius * Math.sin(g) }), paso = ((o.endAngle - o.startAngle) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) || 2 * Math.PI;
          sal.arcos.push([...pt(o.startAngle), ...pt(o.startAngle + paso / 2), ...pt(o.endAngle), capa]); break;
        }
        case "HATCH": case "SOLID": case "POINT": case "VIEWPORT": case "ATTDEF": break;
        default: sal.sinLeer[o.type] = (sal.sinLeer[o.type] || 0) + 1;
      }
    }
  };
  const modelo = db.tables.BLOCK_RECORD.entries.find(b => /^\*model_space$/i.test(b.name));
  recorrer(db.entities.filter(o => !modelo || !o.ownerBlockRecordSoftId || o.ownerBlockRecordSoftId === modelo.handle), [1, 0, 0, 1, 0, 0], 0, "");
  return sal;
}
