// Corre el motor (Python) dentro del navegador: ni el Excel ni los planos salen a ningún servidor.
import { loadPyodide } from "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/pyodide.mjs";

const LIBREDWG = "https://cdn.jsdelivr.net/npm/@mlightcad/libredwg-web@0.10.2/";      // GPL-3.0; solo se descarga al leer planos
const WHL = "https://files.pythonhosted.org/packages/";
const PAQUETES = [
  "c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl",
  "c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl"];

let motor;
async function preparar() {
  const py = await loadPyodide();
  await py.loadPackage(PAQUETES.map(p => WHL + p));
  py.FS.mkdirTree("/motor");
  for (const f of ["catalogo", "entregables"]) {
    const r = await fetch(new URL(`motor/${f}.py${self.location.search}`, self.location));
    if (!r.ok) throw new Error(`no se pudo cargar ${f}.py`);
    py.FS.writeFile(`/motor/${f}.py`, await r.text());
  }
  py.runPython(`import json, sys\nsys.path.insert(0, "/motor")\nimport entregables`);
  return py;
}

let cad;
async function textosDwg(bytes) {
  if (!/^AC10\d\d/.test(String.fromCharCode(...bytes.subarray(0, 6)))) throw new Error("está dañado o no es un DWG");
  const { LibreDwg, Dwg_File_Type } = await import(LIBREDWG + "dist/libredwg-web.js");
  const lib = await (cad ??= LibreDwg.create(LIBREDWG + "wasm/"));
  const dwg = lib.dwg_read_data(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), Dwg_File_Type.DWG);
  if (!dwg) throw new Error("está dañado o es de una versión de AutoCAD sin soporte");
  let db;
  try { db = lib.convert(dwg); } finally { lib.dwg_free(dwg); }
  const textos = new Set();
  const tomar = e => {
    const t = /TEXT|ATTRIB/.test(e.type) && (typeof e.text === "string" ? e.text : e.text?.text);
    if (t) textos.add(t.replace(/\\P/g, " ").replace(/\\[A-Za-z][^;\\]*;/g, "").replace(/[{}]/g, "").trim().slice(0, 200));
  };
  db.entities.forEach(tomar);
  (db.tables?.BLOCK_RECORD?.entries || []).forEach(b => (b.entities || []).forEach(tomar));
  return [...textos].filter(t => /\p{L}{3}/u.test(t));
}

const correr = (py, codigo, entrada) => { py.globals.set("entrada", JSON.stringify(entrada)); return JSON.parse(py.runPython(`e = json.loads(entrada)\njson.dumps(${codigo}, ensure_ascii=False)`)); };

onmessage = async ({ data }) => {
  try {
    if (data.op === "textos") {                                    // un plano a la vez; si no abre, la página sigue con los demás
      try { return postMessage({ textos: await textosDwg(data.bytes) }); } catch (e) { cad = undefined; return postMessage({ textos: [], falla: String(e.message || e) }); }
    }
    const py = await (motor ??= preparar());
    if (data.op === "detectar") return postMessage({ res: correr(py, `entregables.detectar(e["archivos"], e["textos"])`, data) });
    postMessage({ aviso: data.op === "generar" ? "Armando el Excel del proyecto…" : "Buscando los archivos que cubren cada entregable…" });
    const { excel, ...entrada } = data;
    py.FS.writeFile("/tmp/e.xlsx", excel);
    if (data.op === "generar") {
      correr(py, `entregables.configurar("/tmp/e.xlsx", e["cfg"], "/tmp/g.xlsx")`, entrada);
      return postMessage({ xlsx: py.FS.readFile("/tmp/g.xlsx") });
    }
    const res = correr(py, `entregables.diligenciar("/tmp/e.xlsx", e["archivos"], "/tmp/s.xlsx", e["manual"], e.get("alias"))`, entrada);
    postMessage({ res, xlsx: py.FS.readFile("/tmp/s.xlsx") });
  } catch (e) {
    if (!(await Promise.resolve(motor).catch(() => null))) motor = undefined;   // si falló la carga, el próximo intento empieza de nuevo
    postMessage({ error: String(e.message || e).trim().split("\n").pop().replace(/^entregables\.Aviso: /, "") });
  }
};
