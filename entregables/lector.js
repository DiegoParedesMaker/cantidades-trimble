// Corre el motor (Python) dentro del navegador: ni el Excel ni los planos salen a ningún servidor.
import { loadPyodide } from "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/pyodide.mjs";

const WHL = "https://files.pythonhosted.org/packages/";
const PAQUETES = [
  "c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl",
  "c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl"];

let motor;
async function preparar() {
  const py = await loadPyodide();
  await py.loadPackage(PAQUETES.map(p => WHL + p));
  py.FS.mkdirTree("/motor");
  for (const f of ["catalogo", "contenido", "coordinador", "pesos", "entregables"]) {
    const r = await fetch(new URL(`motor/${f}.py${self.location.search}`, self.location));
    if (!r.ok) throw new Error(`no se pudo cargar ${f}.py`);
    py.FS.writeFile(`/motor/${f}.py`, await r.text());
  }
  py.runPython(`import json, sys\nsys.path.insert(0, "/motor")\nimport entregables`);
  return py;
}

const correr = (py, codigo, entrada) => { py.globals.set("entrada", JSON.stringify(entrada)); return JSON.parse(py.runPython(`e = json.loads(entrada)\njson.dumps(${codigo}, ensure_ascii=False)`)); };

onmessage = async ({ data }) => {
  try {
    const py = await (motor ??= preparar());
    if (data.op === "detectar") return postMessage({ res: correr(py, `entregables.detectar(e["archivos"], e["textos"], e.get("elige"))`, data) });
    if (data.op !== "propio") postMessage({ aviso: data.op === "generar" ? "Armando el Excel del proyecto…" : "Buscando los archivos que cubren cada entregable…" });
    const { excel, coord, ...entrada } = data;
    py.FS.writeFile("/tmp/e.xlsx", excel);
    if (data.op === "propio") return postMessage({ res: correr(py, `entregables.propio("/tmp/e.xlsx")`, entrada) });
    if (data.op === "generar") {
      correr(py, `entregables.configurar("/tmp/e.xlsx", e["cfg"], "/tmp/g.xlsx")`, entrada);
      return postMessage({ xlsx: py.FS.readFile("/tmp/g.xlsx"), lineas: correr(py, `entregables.lineas("/tmp/g.xlsx")`, {}) });
    }
    if (coord) py.FS.writeFile("/tmp/c.xlsx", coord);
    const res = correr(py, `entregables.diligenciar("/tmp/e.xlsx", e["archivos"], "/tmp/s.xlsx", e["manual"], e.get("alias"), ${coord ? '"/tmp/c.xlsx"' : "None"}, e.get("pesos"), e.get("na"))`, entrada);
    postMessage({ res, xlsx: py.FS.readFile("/tmp/s.xlsx") });
  } catch (e) {
    if (!(await Promise.resolve(motor).catch(() => null))) motor = undefined;   // si falló la carga, el próximo intento empieza de nuevo
    postMessage({ error: String(e.message || e).trim().split("\n").pop().replace(/^entregables\.Aviso: /, "") });
  }
};
