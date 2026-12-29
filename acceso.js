"use strict";
// Control de acceso de QTO EST, ARQ y MEP, y de los dos CRD de choques-trimble. Despiece y entregables quedan libres (decisión de Diego).
// Es una barrera de uso, no seguridad: el código es público y alguien técnico puede saltarla.
// acceso.json: «activo» enciende el bloqueo; «usuarios» son las huellas SHA-256 de los correos en minúsculas,
// para no publicarlos: printf %s correo@empresa.com | sha256sum
const permisos = fetch(new URL("acceso.json?t=" + Date.now(), document.currentScript.src), { cache: "no-store" })
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });

const estilo = document.createElement("style");
estilo.textContent = `html[data-acceso=espera] body>:not(h1):not(#status),html[data-acceso=no] body>:not(h1):not(#acceso){display:none!important}`;
document.head.append(estilo);

const ADMINISTRADOR = "diegoparedes@planinge.com";       // a donde llegan las solicitudes; es visible en el aviso
function sinAcceso(text, correo) {
  document.documentElement.dataset.acceso = "no";
  const make = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
  const app = document.querySelector("h1").textContent;
  document.getElementById("acceso")?.remove();
  const box = make("div", { id: "acceso" }, make("p", {}, text));
  box.setAttribute("role", "alert");
  if (correo) {
    const link = make("a", { target: "_blank", rel: "noopener", href: `mailto:${ADMINISTRADOR}?subject=${encodeURIComponent(`Solicitud de acceso: ${app}`)}&body=${encodeURIComponent(`Hola, solicito acceso al aplicativo «${app}» de Trimble Connect.\r\n\r\nMi usuario de Trimble es: ${correo}\r\n`)}` }, "Solicitar acceso");
    link.style.cssText = "display:inline-block;padding:7px 12px;border-radius:3px;background:#0063a3;color:#fff;text-decoration:none";
    box.append(link, make("p", {}, "Se abre un correo ya redactado; solo falta enviarlo. Si no se abre, escribe a ", make("strong", {}, ADMINISTRADOR), " e indica tu usuario y el nombre del aplicativo."));
  } else box.append(make("p", {}, "Administrador: ", make("strong", {}, ADMINISTRADOR)));
  document.body.append(box);
  return false;
}

const NO_LISTA = "No se pudo comprobar tu permiso. Recarga la página; si sigue igual, avisa al administrador.";
// Mientras se comprueba, solo se ven el título y el estado. Fuera de Trimble no hay usuario que comprobar.
permisos.then(({ activo }) => {
  if (!activo) return;
  if (window.parent === window) sinAcceso("Este aplicativo solo se puede usar dentro de Trimble Connect, con un usuario autorizado.");
  else document.documentElement.dataset.acceso ||= "espera";
}, () => sinAcceso(NO_LISTA));

async function correoDe(ws) {
  const late = new Promise((_, fail) => setTimeout(() => fail(new Error("sin respuesta")), 15000));
  try { return (await Promise.race([ws.user.getUser(), late]))?.email?.trim().toLowerCase(); } catch { return undefined; }
}

function mostrarUsuario(correo) {
  const p = document.createElement("p");
  p.style.cssText = "color:#585c65;font-size:12px"; p.textContent = `Usuario de Trimble: ${correo || "no identificado"}`;
  document.body.append(p);
}

// Cada página lo llama apenas se conecta: if (!await autorizado(ws)) return;
async function autorizado(ws) {
  let lista;
  try { lista = await permisos; } catch { return sinAcceso(NO_LISTA); }
  if (!lista.activo) { correoDe(ws).then(mostrarUsuario); return true; }
  const correo = await correoDe(ws);
  if (!correo) return sinAcceso("Trimble Connect no informó cuál es tu usuario. Recarga la página; si sigue igual, avisa al administrador.");
  const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(correo)));
  const huella = [...bytes].map(b => b.toString(16).padStart(2, "0")).join("");
  if (!lista.usuarios.includes(huella)) return sinAcceso(`Sin permiso. El usuario ${correo} no está autorizado para usar este aplicativo.`, correo);
  delete document.documentElement.dataset.acceso;
  mostrarUsuario(correo);
  return true;
}
