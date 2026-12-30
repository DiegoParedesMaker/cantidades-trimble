// Corre el lector de planos (Python) dentro del navegador: los planos no salen a ningún servidor.
import { loadPyodide } from "https://cdn.jsdelivr.net/npm/pyodide@314.0.8/pyodide.mjs";
import { aplanar } from "./dwg.js";

// LibreDWG (GPL-3.0) abre los DWG también dentro del navegador. Solo se descarga cuando se marca uno.
const LIBREDWG = "https://cdn.jsdelivr.net/npm/@mlightcad/libredwg-web@0.10.2/";

const WHL = "https://files.pythonhosted.org/packages/";
const PAQUETES = [
  "20/8b/28c4eaec9d6b036a52cb44720408f26b1a143ca9bce76cc19e8f5de00ab4/pdfminer_six-20260107-py3-none-any.whl",
  "25/27/0b40cb094fe566445fef76ff5c458b63031baf17c246b40b116d472ce2ac/pdfplumber-0.11.11-py3-none-any.whl",
  "c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl",
  "c1/8b/5fe2cc11fee489817272089c4203e679c63b570a5aaeb18d852ae3cbba6a/et_xmlfile-2.0.0-py3-none-any.whl",
  "db/8f/61959034484a4a7c527811f4721e75d02d653a35afb0b6054474d8185d4c/charset_normalizer-3.4.7-py3-none-any.whl"];

let motor;
async function preparar() {
  const py = await loadPyodide();
  await py.loadPackage(PAQUETES.map(p => WHL + p));
  py.FS.mkdirTree("/motor");
  for (const f of ["rapido", "lector", "vigas", "columnas", "cimentacion", "pilotes", "dwg", "dwgcol", "muros", "pantallas", "losas_base", "cajas", "dli", "ifc", "modelo", "bordes", "escaleras", "tanques", "mamposteria", "tenores", "despiece"]) {
    const r = await fetch(new URL(`motor/${f}.py${self.location.search}`, self.location));
    if (!r.ok) throw new Error(`no se pudo cargar ${f}.py`);
    py.FS.writeFile(`/motor/${f}.py`, await r.text());
  }
  // pdfplumber importa módulos de imagen y cifrado que aquí no se usan (los PDF con clave se rechazan antes)
  py.runPython(`
import json, os, sys
from unittest.mock import MagicMock
for m in ("PIL", "PIL.Image", "PIL.ImageDraw", "pypdfium2", "cryptography", "cryptography.hazmat", "cryptography.hazmat.backends",
          "cryptography.hazmat.primitives", "cryptography.hazmat.primitives.ciphers"):
    sys.modules[m] = MagicMock()
sys.path.insert(0, "/motor")
import despiece
`);
  py.globals.set("avisar", aviso => postMessage({ aviso }));
  py.runPython("despiece.AVISAR[0] = avisar");
  return py;
}

let cad;
async function leerDwg(bytes) {
  if (!/^AC10\d\d/.test(String.fromCharCode(...bytes.subarray(0, 6)))) throw new Error("el archivo está dañado o no es un DWG");
  const { LibreDwg, Dwg_File_Type } = await import(LIBREDWG + "dist/libredwg-web.js");
  const lib = await (cad ??= LibreDwg.create(LIBREDWG + "wasm"));
  const dwg = lib.dwg_read_data(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), Dwg_File_Type.DWG);
  if (!dwg) throw new Error("el archivo está dañado o es de una versión de AutoCAD sin soporte");
  try { return JSON.stringify(aplanar(lib.convert(dwg))); } finally { lib.dwg_free(dwg); }
}

// Un plano queda en el disco del lector; si un DWG no abre, va su error y los demás siguen.
async function guardar(py, p, i) {
  const plano = { nombre: p.nombre, veces: p.veces };
  if (!/\.dwg$/i.test(p.nombre)) {
    plano.ruta = `/tmp/${i}.pdf`; py.FS.writeFile(plano.ruta, p.bytes);
    if (p.hojas) py.FS.writeFile(plano.ruta + ".pkl", p.hojas);     // ya lo leyó otro proceso
    return plano;
  }
  plano.ruta = `/tmp/${i}.json`;
  postMessage({ aviso: `Abriendo ${p.nombre}…` });
  try { py.FS.writeFile(plano.ruta, await leerDwg(p.bytes)); }
  catch (e) { cad = undefined; plano.error = `no se pudo abrir el DWG: ${e.message || e}`; }
  return plano;
}

onmessage = async ({ data: { planos, cartillas = [], modelos = [], titulo, separacion, genericas, diagnostico, excel, hojas } }) => {
  try {
    const py = await (motor ??= preparar());
    if (hojas) {                                   // solo abre un PDF: es lo más lento y se reparte entre varios procesos
      py.FS.writeFile("/tmp/h.pdf", hojas);
      try { py.runPython(`import rapido; rapido.guardar("/tmp/h.pdf")`); return postMessage({ hojas: py.FS.readFile("/tmp/h.pdf.pkl") }); }
      finally { for (const f of ["/tmp/h.pdf", "/tmp/h.pdf.pkl"]) try { py.FS.unlink(f); } catch { } }
    }
    if (excel) {
      postMessage({ aviso: "Pasando el Excel a DL-NET…" });
      py.FS.writeFile("/tmp/e.xlsx", excel);
      py.FS.writeFile("/tmp/base.dli", cartillas[0]);
      const res = JSON.parse(py.runPython(`json.dumps(despiece.desde_excel("/tmp/e.xlsx", "/tmp/base.dli", "/tmp/e.dli"))`));
      return postMessage({ res, dli: res.errores.length ? undefined : py.FS.readFile("/tmp/e.dli") });
    }
    const limpiar = py => py.FS.readdir("/tmp").filter(f => /^\d+\.(pdf|pdf\.pkl|ifc|json)$/.test(f)).forEach(f => py.FS.unlink("/tmp/" + f));
    const datos = { titulo, separacion, genericas, planos: [] };
    for (const [i, p] of planos.entries()) datos.planos.push(await guardar(py, p, i));
    datos.cartillas = cartillas.map((b, i) => { py.FS.writeFile(`/tmp/${i}.dli`, b); return `/tmp/${i}.dli`; });
    datos.modelos = modelos.map((b, i) => { py.FS.writeFile(`/tmp/${i}.ifc`, b); return `/tmp/${i}.ifc`; });
    postMessage({ aviso: "Leyendo los planos…" });
    py.globals.set("entrada", JSON.stringify(datos));
    if (diagnostico) {
      const texto = py.runPython(`json.dumps(despiece.diagnostico(json.loads(entrada)["planos"], json.loads(entrada)["modelos"], json.loads(entrada).get("separacion")), default=str, ensure_ascii=False)`);
      limpiar(py);
      return postMessage({ diagnostico: texto });
    }
    const res = JSON.parse(py.runPython(`
e = json.loads(entrada)
if os.path.exists("/tmp/s.ifc"): os.remove("/tmp/s.ifc")
json.dumps(despiece.generar(e["planos"], "/tmp/s.xlsx", e["titulo"], e["cartillas"], "/tmp/s.dli", e["modelos"], e.get("separacion"), "/tmp/s.ifc", e.get("genericas") or ""))`));
    limpiar(py);
    postMessage({ res, xlsx: py.FS.readFile("/tmp/s.xlsx"), dli: res.dli ? py.FS.readFile("/tmp/s.dli") : undefined, ifc: res.mamposteria ? py.FS.readFile("/tmp/s.ifc") : undefined });
  } catch (e) {
    if (!(await Promise.resolve(motor).catch(() => null))) motor = undefined;   // si falló la carga, el próximo intento empieza de nuevo
    const traza = String(e.message || e).trim();
    postMessage({ error: traza.split("\n").pop(), traza });
  }
};
