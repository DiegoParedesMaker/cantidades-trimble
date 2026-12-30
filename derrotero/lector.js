// Corre el motor (Python) dentro del navegador: ni la plantilla ni los planos salen a ningún servidor.
import { loadPyodide } from "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/pyodide.mjs";

const WHL = "https://files.pythonhosted.org/packages/";
const PAQUETES = [
  "c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl",
  "c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl"];
const PUENTE = `
import json, sys
sys.path.insert(0, "/motor")
import arquitectura, derrotero, espacios, matrices, norma
archivos, hecho, medido = [], ([], [], [], {}), ({}, [])
def bytes_de(r):
    with open(r, "rb") as f: return f.read()
def guarda(b):
    with open("/tmp/s.xlsx", "wb") as f: f.write(b)
def lecturas(e): archivos[:] = e["archivos"]; return arquitectura.detectar(archivos)
def lista(e):
    global hecho, medido
    hecho = arquitectura.espacios(archivos) if archivos else ([], [], [], {}); medido = arquitectura.evacuacion(archivos) if archivos else ({}, [])
    if hecho[3].get("pisos"): v = hecho[3]["pisos"]; p = max([p for p in v if p[0] != "Piso 01"] or v, key=lambda p: p[1]); medido[0]["area_piso"] = dict(valor=round(p[1] - sum(h[2] for h in hecho[3]["huecos"] if h[0] == p[0])), fuente=f"{p[0]}: contorno medido menos vacíos y fosos", seguro=False)
    return dict(espacios=[dict(i=i, piso=x["piso"], nombre=x["nombre"], tipo=x["tipo"], area=x["area"], acabados=len(x["arq"]), origen=x["origen"]) for i, x in enumerate(hecho[0])], advertencias=[{k: v for k, v in a.items() if k != "aplica"} for a in hecho[1]], bloques=len(hecho[2]), tipos=espacios.NOMBRE, servicios=[s[:2] for s in espacios.SERVICIOS], entregas={k: v[0] for k, v in espacios.ENTREGA.items()}, grupos={k: matrices.TITULO[k] for k in ("madera", "mueble", "zocalo", "cielo", "enchape", "electricos", "especial", "fachada", "luz_ext")}, medidos=sum(x.get("metodo", "").startswith("Medida") for x in hecho[0]), pisos=[p[0] for p in hecho[3].get("pisos", ())], norma=dict(datos=norma.DATOS, grupos=norma.GRUPOS, sugerido=medido[0], pisos=medido[1], alcance=norma.ALCANCE))
def chequeo(e): return norma.evaluar({**e["norma"], "grupo": e["norma"].get("grupo") or norma.grupo(e["norma"].get("tipo"), e["norma"].get("subtipo"))})
def juego(e): f = chequeo(e) if e.get("norma") else []; return (f, medido[1], {k: v for k, v in medido[0].items() if e["norma"].get(k) == v["valor"]}) if f else None
def libro(e):
    filas, antes = [], {}
    for x in e["filas"]:
        o = dict(hecho[0][x["i"]]) if x.get("i") is not None else dict(cod="Nuevo", area=None, arq={}, tec={}, nuevo=True)
        antes[(o.get("piso"), o.get("nombre"))] = (x["piso"], x["nombre"]); o.update(piso=x["piso"], nombre=x["nombre"], tipo=x["tipo"]); filas.append(o)
    vivas = set(antes.values()); adv = [dict(a, aplica={antes[k] for k in a["aplica"] if k in antes} & vivas) for a in hecho[1]]
    avisos = ["Los espacios salen de los textos de las plantas y de los espacios del modelo. Un recinto sin nombre en el dibujo no aparece aquí.", "El área escrita en el plano o en el modelo manda. Si no está, se mide en la planta PDF con la escala que trae, hasta los muros que cierran el recinto. Es aproximada. En DWG no se mide.", "Queda sin área lo que no cierra con muros: zonas abiertas, parqueaderos y circulaciones. Un piso solo aparece en ÁREAS POR PISO si su planta cerró bien.", "Los acabados salen del cuadro de acabados. Lo que la planta contradice queda en ADVERTENCIAS.", "Un número entre paréntesis dice cuántas veces aparece ese nombre en la planta."]
    of = e["oferta"]; quita = [g for g in of["sin"] if g in matrices.GRUPOS]
    dice = [(matrices.TITULO[g], "No, según lo marcado en el aplicativo", "Aparece en " + ", ".join(sorted({x["arq"][g].get("plano") or "" for x in filas if g in x["arq"]})) if any(g in x["arq"] for x in filas) else "No aparece", "Respuesta en el aplicativo", "Por aclarar: el plano lo muestra" if any(g in x["arq"] for x in filas) else "No se ofrece") for g in quita]
    oferta = dict(entrega=of["entrega"], sin=quita, dice=dice) if of["entrega"] != "terminado" or quita else None
    guarda(matrices.libro(e["proyecto"], filas, adv, e["operador"], bytes_de("/tmp/b.xlsx") if e["base"] else None, avisos, oferta, [tuple(p) for p in e["prestadores"]], hecho[3].get("pisos", ()), hecho[3].get("huecos", ()), juego(e))); return dict(filas=len(filas), advertencias=len(adv))
def ruta(e): return derrotero.vista(bytes_de("/tmp/p.xlsx"), e["resp"], e["disc"], e["grupos"], e["pisos"])
def excel(e): guarda(derrotero.diligenciar(bytes_de("/tmp/p.xlsx"), e["resp"], e["disc"], e["grupos"], e["pisos"], e["fuentes"], chequeo=juego(e))); return {}
def plantilla(e): return derrotero.leer(bytes_de("/tmp/p.xlsx"), e.get("tipo"))
`;

let motor;
async function preparar() {
  const py = await loadPyodide();
  await py.loadPackage(PAQUETES.map(p => WHL + p));
  py.FS.mkdirTree("/motor");
  for (const f of ["espacios", "norma", "arquitectura", "matrices", "derrotero"]) {
    const r = await fetch(new URL(`motor/${f}.py${self.location.search}`, self.location));
    if (!r.ok) throw new Error(`no se pudo cargar ${f}.py`);
    py.FS.writeFile(`/motor/${f}.py`, await r.text());
  }
  py.runPython(PUENTE);
  return py;
}
const OPS = new Set(["lecturas", "lista", "libro", "ruta", "excel", "plantilla", "chequeo"]), CON_EXCEL = new Set(["libro", "excel"]);

onmessage = async ({ data: { id, op, excel, base, ...entrada } }) => {
  try {
    if (!OPS.has(op)) throw new Error("operación desconocida");
    const py = await (motor ??= preparar());
    if (excel) py.FS.writeFile("/tmp/p.xlsx", excel);
    if (base) py.FS.writeFile("/tmp/b.xlsx", base);
    py.globals.set("entrada", JSON.stringify({ ...entrada, base: !!base }));
    const res = JSON.parse(py.runPython(`json.dumps(${op}(json.loads(entrada)), ensure_ascii=False)`));
    postMessage({ id, res, xlsx: CON_EXCEL.has(op) ? py.FS.readFile("/tmp/s.xlsx") : undefined });
  } catch (e) {
    if (!(await Promise.resolve(motor).catch(() => null))) motor = undefined;      // si falló la carga, el próximo intento empieza de nuevo
    postMessage({ id, error: String(e.message || e).trim().split("\n").pop().replace(/^[\w.]*(Aviso|ValueError): /, "") });
  }
};
