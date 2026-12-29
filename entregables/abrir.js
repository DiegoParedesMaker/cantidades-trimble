// Lee un archivo por mensaje, fuera de la pantalla. Lo que falle queda dicho en la lectura.
const lector = import("./contenido.js" + self.location.search);      // misma versión que la pantalla

onmessage = async ({ data: { turno, nombre, bytes } }) => {
  if (!turno) return;
  let lectura;
  try { lectura = await (await lector).contenido(nombre, bytes); } catch (e) { lectura = { error: String(e?.message || e || "no se pudo abrir").slice(0, 200) }; }
  postMessage({ turno, lectura });
};
